# Confirming Identity

> **Chapter:** Authentication Goals  
> **Topic:** Confirming Identity  
> **Scope:** Authentication principles in software systems, from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity linking, and account recovery.

## 1. What question does confirming identity answer?

In an application, a user might claim: “I am the owner of account an@example.com”. **Authentication** is the process by which a system collects and verifies evidence to decide whether to trust that claim at a level commensurate with the risk. The output is typically an **authenticated principal**, such as an immutable internal account ID, along with the timestamp, method, and confidence level of the authentication event.

Crucially, a successful login **does not automatically prove the legal identity** of the user, nor does it guarantee that the person currently holding the device is the same person who created the account. Typically, the system only verifies that the interacting party **controls one or more credentials** linked to the account. Establishing who a person is in the physical world requires an **initial identity proofing** step, such as verifying valid records under a separate process.

Three related yet distinct questions:

| Question | Activity | Example |
| --- | --- | --- |
| “Who does this person/actor claim to be?” | **Identification** | Entering a username, selecting an account, or an identity provider returning a subject identifier. |
| “Is the evidence sufficient to accept that claim?” | **Authentication** | Verifying a password, passkey signature, OTP, or certificate bound to the subject. |
| “What is the authenticated principal allowed to do?” | **Authorization** | Account A can view A's invoices but cannot view B's invoices. |

**Example:** An employee logs in successfully using a passkey. The application knows this session is tied to employee account ID 1742, but it must still check permissions before allowing expense approval. Changing roles or accessing sensitive data may require **re-authentication** even if the previous session has not expired.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish between claimed identity, authentication evidence, authenticated principal, and access permissions.
2. Explain accurately what a credential type proves and what it **does not** prove.
3. Draw trust boundaries in internal login flows or flows through an identity provider.
4. Recognize risks of phishing, message replay, session hijacking, and login abuse.
5. Describe how to bind authentication results to accounts, tokens, sessions, and secure recovery flows.

## 2. Concepts to Separate Clearly

- **Identity:** a set of attributes and identifiers used to represent an entity within a system's scope. A person may have multiple identities/accounts across different organizations.
- **Subject/Principal:** the entity to which the system assigns the authentication result, usually identified by a stable ID. A subject can also be a service, device, or workload, not just a human.
- **Credential:** a secret or cryptographic material registered/linked to a subject, such as a password verifier, passkey public key, security key, or a certificate with a trust relationship. A credential and a username are not the same thing.
- **Authenticator:** a means controlled by the user to generate evidence, such as an OTP generator app, hardware token, or a passkey on a device.
- **Authentication evidence:** information verified during **a single** authentication attempt, such as an entered password, a signature over a random challenge, or a currently valid OTP code. Codes sent repeatedly should not be treated as fresh evidence.
- **Verifier:** a component capable of checking evidence according to policy.
- **Relying party (RP):** an application that relies on the authentication result to establish a session or allow an operation to proceed.
- **Session:** state that maintains the authenticated status across multiple requests. A session cookie or access token is a carrier of access rights under specific conditions, not always evidence that the user just authenticated.

A valid chain is:

~~~text
Claimed identity
        |
        v
Credential registered to subject --(verify evidence)--> Authentication result
                                                            |
                                                            v
                                                  Principal / assurance level
                                                            |
                                                            v
                                                       Login session
                                                            |
                                                            v
                                            Authorization for each operation
~~~

**Design principle:** use a stable internal account ID as the business key; treat email/phone number as mutable attributes. Do not turn possession of an email address into automatic authority to take over an account originally created by another method.

## 3. Authentication Evidence Has Limits

When selecting a method, explicitly document **what control** it verifies, where the binding to the account is created, and what residual risks remain.

| Method | What the verifier actually checks | Notable limitations |
| --- | --- | --- |
| Password | The logging-in party knows a secret matching the verifier stored for the account. | Can be leaked, guessed, reused, or phished on a fake site. |
| One-time login email / confirmation link | The logging-in party can access a message or still-valid link in the bound mailbox. | If the mailbox is compromised or the link is forwarded, the account can be taken over. |
| SMS OTP | The logging-in party receives a code at the registered phone number. | Risks of SIM swap, call/SMS forwarding, code phishing; access to a number does not equate to personal identity. |
| TOTP | The logging-in party possesses the shared secret to generate time-based codes. | Codes can still be phished and replayed within their validity window if usage is not controlled. |
| Push MFA | The logging-in party approves a request on a registered device. | Vulnerable to “MFA fatigue” and accidental approval; requires displaying context and transaction binding. |
| Passkey / WebAuthn | The authenticator controls the private key and signs a challenge for the exact RP ID/origin. | Must verify challenge, origin, RP ID, signature, and appropriate flags; device/account recovery remains a risk. |
| Certificates and mTLS | The connecting party controls the private key corresponding to a certificate trusted by the system. | Trustworthy only when verifying the chain, purpose, matching identity, and revocation policy; does not by itself prove the human operator. |
| Identity provider (OIDC) | The application validates an identity assertion issued by a trusted provider for the right application. | Must properly validate signature, issuer, audience, timestamps, nonce when applicable, and subject linking. |

**Multi-factor authentication (MFA)** requires evidence from independent categories such as **something you know** (password/PIN), **something you have** (authenticator/key), and **biometric characteristics** (fingerprint/face). Two passwords or a password plus a security question are still the same factor category. On-device biometrics are typically used to unlock the authenticator; the remote application receives cryptographic proof, not necessarily receiving or storing biometric data. The assurance level depends on how registration and verification are implemented, not just the method name.

**Phishing resistance:** Conventional OTPs can be captured by a spoofed site and relayed in real time; WebAuthn/passkeys bind the signature to the RP ID/origin and thus provide stronger phishing-resistant properties when properly implemented. However, if the account recovery flow is too weak, an attacker can still bypass strong login methods.

## 4. Trust Boundaries: Who Is Trusted for What?

Browsers, mobile apps, networks, and any client-submitted fields can all be forged. The server only accepts an identity after checking evidence or verifying a message issued by **a party with which the system has an established trust relationship**. Never treat a “logged in” flag in local storage, a self-asserted header, or an email in a request body as an authentication conclusion.

~~~mermaid
flowchart LR
    U["User / authenticator"] --> B["Browser or application"]
    B -- "Request + evidence" --> V["Trusted verifier"]
    V -- "Verified result" --> S["Session creation service"]
    S -- "Session ID / token" --> B
    B -- "Business request" --> A["Resource API"]
    A -- "Check session + permissions" --> D[("Data")]
~~~

In this model, there are at least four boundaries to define:

1. **From user/device to client:** an attacker may possess the device, unlock the authenticator, or deceive the user. The UI is not a trusted source of authentication.
2. **From client over the network to verifier:** requests require TLS; inputs must be validated, login attempts rate-limited, and evidence reuse prevented according to protocol semantics.
3. **From verifier to application:** only signed/trusted results or results over a secure internal channel may be converted into a principal. Never trust an “X-User-Id” header sent directly from the Internet.
4. **From session to each API:** the API must validate the cookie/token, check validity, and make resource-level authorization decisions, even if a gateway already checked login status.

When using federated login, the Identity Provider (IdP) authenticates the user and returns a protocol message; the RP application remains responsible for **validating the message, mapping the account, and managing its own session**.

## 5. A Complete Identity Verification Flow

Consider a record management service with internal account ID 1742. Policy allows signing in with a password plus a second factor, or with a registered passkey.

1. **Start with the right account and context.** The user enters an identifier or selects a passkey. The server treats input as untrusted data; if the account does not exist, the response does not leak unnecessary information.
2. **Generate a challenge or request evidence.** For passkeys, the server generates a cryptographically strong, short-lived random challenge bound to a transaction; for passwords, the server receives it over TLS and verifies it against the password verifier. Never store plaintext passwords or log secrets.
3. **Verify evidence on the trusted side.** For passwords, use a salted password-hashing algorithm with appropriate cost, such as Argon2id, according to current configuration. For WebAuthn, verify the signature, challenge, origin, RP ID, user presence, and user verification per policy; confirm the credential ID belongs to the right subject.
4. **Apply risk policy.** Check account status, defend against brute-force/bulk guessing, require MFA or additional verification for sensitive actions, and consider device/login context. Do not use weak risk signals as a substitute for authentication.
5. **Create an explicit principal.** Once required checks succeed, record ID 1742, authentication method, timestamp, and necessary assurance details; avoid deriving the principal directly from a client-supplied email field.
6. **Create a secure session.** Generate an unpredictable session ID, rotating the ID when transitioning from unauthenticated to authenticated state to prevent session fixation; bind the session to the principal and appropriate permissions/policies. If using cookies, configure `Secure`, `HttpOnly`, and `SameSite` according to the application model.
7. **Maintain, monitor, and terminate.** Every request must undergo session verification and authorization. Enforce expiration, appropriate revocation mechanisms, logout, and session invalidation upon anomalous events.

~~~text
POST /login
  identifier = "an@example.com"
  evidence   = <evidence from registered method>

Server:
  account = find_account_by_identifier(identifier)
  enforce_login_abuse_controls(account, request_context)
  result  = verify_registered_credential(account, evidence)
  if result is not acceptable:
      return generic_authentication_failure
  principal = { account_id: 1742, method: result.method, auth_time: now }
  session   = create_fresh_session(principal)
  return secure_session_cookie(session)

GET /records/982
  principal = require_valid_session(request)
  require_permission(principal, "read", record_982)
  return record_982
~~~

This is **pseudocode illustrating responsibilities**; actual credential checks and session creation must use vetted libraries and protocols. In particular, never roll your own cryptographic algorithms from an example.

### Why is a successful login not enough?

Suppose the API receives a `GET /records/982` request from account 1742. The API must still check whether record 982 belongs to that person or whether they have permission to access it. Skipping this step leaves the system with an access control vulnerability, even if password and MFA authentication were completely correct.

## 6. How Do Tokens, Sessions, and Identity Verification Relate?

A single authentication cannot require re-entering credentials on every click. Systems therefore issue **sessions** or tokens with usage conditions. This is the step of **maintaining the authentication result**, which carries its own risks because someone who steals a token/cookie can impersonate the session without knowing the password.

| Carrier | Primary purpose | What must be verified and protected |
| --- | --- | --- |
| Session cookie containing random ID | Look up the authenticated session on the server. | Appropriate `Secure`, `HttpOnly`, `SameSite`, CSRF protection where needed, expiration, revocation, ID rotation after login. |
| Access token | Tell the API what the caller is permitted to do within a defined scope and timeframe. | Signature or introspection, issuer, audience, expiry, scope/permissions, and token-type constraints; protect in transit/storage. |
| ID token in OpenID Connect | Convey authentication event/subject information from the IdP to the client application. | Verify issuer, audience, signature, timestamps, and nonce per flow; **never use an ID token in place of an access token to call an API**. |
| Refresh token | Obtain a new access token without forcing the user to log in again immediately. | Store securely, rotate or sender-constrain by design, detect reuse, and support revocation. |

**Rule:** a token with a valid signature can still be **unacceptable here** if it has the wrong audience, wrong issuer, is expired, revoked, or lacks permissions. The `sub` field in a token is meaningful only within the issuer's scope; never assume two identical `sub` values from two IdPs represent the same person.

For example, for a federated OIDC account, a mapping key may be stored as:

~~~text
External identity key = (issuer = "https://id.example.org", subject = "00u7...")
Internal account ID   = 1742
~~~

Do not rely solely on email to automatically link accounts across two providers. Email addresses can change, be recycled, remain unverified, or be verified under different policies. Linking an additional identity to an existing account should require the user to **authenticate both the existing account and the new identity** through a controlled process, and send security change notifications.

### Sessions can be hijacked even when the login method is strong

A user logs in with a passkey, but their device is later infected with malware that steals the session cookie. The attacker can use the cookie as a bearer credential within the session's limits. Countermeasures include protecting cookies, reducing XSS surface, controlling CSRF, limiting session lifetime, revoking sessions, and requiring re-authentication for high-risk actions. **`SameSite` does not replace all CSRF defenses**, and `HttpOnly` alone cannot stop all abuse from malicious scripts running inside the page.

## 7. Attacks That Falsify the “Right Person” Conclusion

| Scenario | How the authentication goal is defeated | Typical countermeasures |
| --- | --- | --- |
| Credential stuffing | Trying username/password pairs leaked from other systems. | Unique passwords, breached-credential alerts, multi-dimensional rate limiting, appropriate MFA. |
| OTP-relay phishing | A fake site captures password and OTP and logs in in real time. | Phishing-resistant passkeys/WebAuthn, origin checks, awareness training, and anomaly monitoring. |
| Replay | Resending a captured OTP, challenge response, or token while still valid. | One-time random challenges, nonces, short lifetimes, OTP reuse prevention, token/sender binding where needed. |
| MFA fatigue | Sending repeated push prompts until the user taps approve. | Push rate limits, number matching/context, phishing-resistant authentication, and alerts. |
| Session fixation / hijacking | Forcing the victim to use a known session ID or stealing a cookie after login. | Rotate session ID after authentication, secure cookies, session limits, revocation, XSS/CSRF prevention. |
| Account enumeration | Inferring whether an account exists from error messages or response times. | Consistent error responses, avoid leaking account state; rate limiting and monitoring. |
| Account recovery takeover | Attackers abuse weak support/email-change/reset flows to replace strong credentials. | Recovery processes with commensurate assurance, out-of-band notifications, delays/reviews for risky changes. |

A simple “code matches” check is not enough to stop replay. In challenge protocols, the verifier must bind the response to **a challenge it just generated**, for the right transaction, the right subject, still valid, and not yet used. For bearer tokens, not every token is single-use; the design must limit the impact of token leakage through lifetime, scope, secure storage, and sender-constraining when needed.

### Common bug example: trusting client-supplied email

~~~text
Client sends: { "email": "director@example.com", "otp": "583012" }
Server only checks if the OTP is valid for some arbitrary request
Server creates a session for director@example.com
~~~

If the server does not bind the OTP to **the exact account, exact purpose, and exact transaction**, a code obtained for another account can be used to impersonate. A secure version must store the verification transaction on the server, bind the code to the subject/purpose, limit attempts and time, and mark it as used.

## 8. Federated Authentication, Credential Enrollment, and Account Recovery

Any authentication method is only as trustworthy as its **enrollment, modification, and recovery** processes. If an attacker can add their own passkey to someone else's account via a weak reset email, strong passkeys no longer protect the account's full lifecycle.

**New registration:** define how an account is initially created, which attributes were verified (such as mailbox access), and what level of real-person verification is needed, if applicable. Avoid using display names as security keys.

**Adding/removing credentials:** require a current session at an appropriate assurance level, consider re-authentication, enforce CSRF protection, and send independent notifications when login methods change. Guard against users accidentally removing all valid access paths.

**Logging in via an IdP:** the application must trust a pre-configured specific IdP; validate the full protocol output—especially issuer, audience, signature, timestamps, and anti-forgery/cross-site values like `state`, `nonce`, and PKCE at the appropriate points in the flow. When the IdP returns a subject, the RP maps it by the **(issuer, subject)** pair before establishing the internal account. IdP authentication protocols do not replace the application's own authorization decisions.

**Recovery:** ask “what evidence is sufficient to allow replacing old credentials?”. Password reset links require strong, short-lived, single-use tokens bound to the specific account and action. Resets must rate-limit abuse, avoid disclosing account existence, and consider revoking old sessions/credentials. For critical accounts, add verification via a trusted channel, waiting periods, or vetted support workflows; do not rely on easily guessable security questions.

**Changing contact information:** new email addresses/phone numbers must be verified before being used for recovery; sensitive changes should generate audit events and notify the old channel if still trusted. Do not let changing contact information automatically prove ownership of a third-party identity.

## 9. Designing by Assurance Level and Risk

No single method fits every operation. Logging in to view low-sensitivity content and approving a bank account change have different consequences; the system needs **commensurate authentication assurance**. You can reference the NIST AAL framework to discuss strength, but never self-assign an AAL solely by labels like “MFA”, “passkey”, or “OTP” without checking all standard requirements.

When defining policy, specify:

- **Assets and impact:** customer accounts, administrative privileges, personal data, financial transfers.
- **Actors and context:** general users, administrators, service-to-service; untrusted devices and environments.
- **Evidence and channels:** which credentials are registered, how resistant they are to phishing/replay, and whether MFA or re-authentication is required.
- **Age of authentication result:** is a session created yesterday sufficient for changing a password today? Should the most recent authentication timestamp be checked?
- **Exception lifecycle:** lost devices, password resets, IdP changes, adding linked accounts, customer support, and revocation.

Anomaly signals such as location, new IP, or unseen device can trigger risk controls or step-up authentication; they **are not standalone evidence sufficient to conclude identity**. These signals can be inaccurate and need policies that minimize friction on legitimate users.

## 10. Practical Scenario: One Person, Two External Identities

A learner already has internal account 1742 using password login. Later, the learner wants to use a corporate account from IdP A and a personal account from IdP B to access the same data.

**Error-prone design:** take the email returned by both IdPs and immediately merge the accounts if they match. This is a dangerous inference because email may be unverified, reassigned, or not represent the same subject under both IdPs' policies.

**Controlled design:**

1. The learner authenticates into **internal account 1742** and performs re-authentication if required by policy.
2. The learner explicitly initiates the “link IdP A account” action.
3. The RP completes the OIDC flow per protocol, validates the tokens, and maps the external identity by **issuer + subject**.
4. The RP checks that the external identity is not already improperly linked to another account; requires appropriate confirmation on conflicts.
5. The RP stores the external link → ID 1742, writes an audit log, and sends a security notification. On subsequent logins via IdP A, map using the stored pair rather than relying solely on email.
6. If IdP A goes offline or the learner loses access, the recovery process still verifies control of account 1742 at a commensurate level.

Result: multiple login paths can lead to **one internal account**, but each login path requires clear evidence and linking rules.

## 11. Design Review Checklist

Use the following questions when reviewing an identity verification flow:

- [ ] Does the application distinguish **who is claimed**, **what evidence is checked**, **what principal is created**, and **what permissions are granted**?
- [ ] Are credentials registered to the right subject; do changes and recovery require an appropriate authentication level?
- [ ] Does the verifier validate challenges/OTPs/tokens for the right subject, transaction, trusted source, timestamp, and replay protection?
- [ ] Does the login flow defend against phishing, credential stuffing, account enumeration, and MFA abuse commensurate with risk?
- [ ] After login, does the session get a fresh ID, proper cookie/token attributes, expiration, revocation, and necessary security event logging?
- [ ] Does every API perform resource-level authorization rather than merely trusting “logged in”?
- [ ] If using OIDC, does the system validate protocol messages, map by `issuer + subject`, and control account linking?
- [ ] Does the system require re-authentication for sensitive actions and have a process for lost authenticators?

### Self-Assessment Questions

1. Why does a successful password login not prove real-world legal identity?
2. If an API validates a JWT's signature correctly but skips checking the `audience`, what is the risk?
3. Why do TOTP codes and passkeys differ in phishing resistance?
4. Why must the session ID be rotated after login?
5. Why must two OIDC accounts never be automatically merged solely based on matching email addresses?
6. In a password reset flow, what evidence allows replacing the old credential, and why must this process be protected commensurately with login?

**Answer hints:** (1) passwords prove knowledge of a bound secret, not legal records; (2) the token may have been issued for a different application; (3) TOTP can be relayed whereas WebAuthn binds the key to the RP/origin; (4) prevents session fixation; (5) email is not a stable, trustworthy subject key across IdPs; (6) reset is a path to grant new account control, so tokens/processes must limit time, purpose, single use, and abuse.

## 12. Key Takeaways

**Confirming identity is a conditional conclusion based on evidence, trust boundaries, and risk policy.** It begins with a credential registered to a subject, verified through an appropriate protocol, and only then becomes a principal and session. Real-world security depends on the entire lifecycle: enrollment, login, tokens/sessions, authorization, identity linking, re-authentication, and recovery. When designing or reviewing, always ask: **“What control did we just prove, for which subject, for how long, and who is allowed to trust that conclusion?”**
