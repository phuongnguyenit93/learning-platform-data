# Why Authentication Is Needed

> **Chapter:** The Big Picture  
> **Scope:** SECURITY_AUTHENTICATION_FUNDAMENTALS — exploring how identity is verified with credentials, passwords, MFA, passkeys, and certificates; how authentication results are maintained using tokens and sessions; how identity linking, account recovery, and login flows are protected against phishing, replay, and abuse.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why a system needs authentication even when it already has account names, email addresses, or a login interface.
2. Distinguish between **identification**, **authentication**, **authorization**, and **initial identity verification (identity proofing)**; recognize that each step answers a different question.
3. Describe trust boundaries from the user's device to servers, identity providers, and APIs.
4. Identify risks such as impersonation, credential stuffing, phishing, replay, session hijacking, and recovery flow abuse.
5. Explain why authentication assurance must match the sensitivity of the action, while also protecting sessions after login.

## 1. The Root Problem: A Self-Claim Is Not Proof

Suppose a banking app receives a request: "I am the owner of account A; let me see the balance." If the system relies solely on a username or customer ID supplied by the sender, anyone who knows those details can claim to be A.

On the Internet, many identifying details are easy to learn or copy: emails may appear publicly; usernames can be guessed; user IDs can appear in URLs or response payloads; IP addresses can change or be shared. **Knowing an identifier does not mean having the right to represent that identifier.**

**Authentication** is the process of checking evidence that the communicating subject has the right to use the identity they claim, at an appropriate level of assurance. The subject can be a user, device, application, service, or server. Evidence can be control over a password, cryptographic key, registered device, or other authentication factors.

Without authentication, a system struggles to answer essential questions:

- Who is requesting access to personal information, assets, or internal resources?
- Does the sender actually control the factor registered to that account?
- Does this sensitive action require additional verification before proceeding?
- Does a follow-up request still belong to the same authenticated session?
- When credentials are lost, how can access be recovered without handing the account to an impersonator?

Authentication provides a substantiated starting point for downstream security decisions. It does not by itself prove the user is honest, does not guarantee the device is free of malware, and does not replace per-resource permission checks.

## 2. Four Easily Confused Concepts

| Concept | Question to Answer | Example |
| --- | --- | --- |
| **Identification** | Who does the subject **claim to be**? | Entering a username or selecting an organization account. |
| **Identity proofing** | What basis exists to tie a real person/organization to the issued record? | Verifying ID documents and relevant details when opening an account per business rules. |
| **Authentication** | Does the interacting party **control evidence bound to that identity**? | Verifying a password, responding to a challenge with a passkey, proving possession of a certificate's key. |
| **Authorization** | What is the authenticated subject **allowed to do**? | Staff only view records belonging to their group; users cannot transfer money from someone else's account. |

For example, logging into a company system successfully proves the request satisfied the account's authentication method; it does not automatically grant permission to read payroll or administer servers. Authorization must still be enforced on the trusted side of the system, on every operation.

You must also distinguish **account authentication** from **real-world human identity verification**. A self-registered email account does not necessarily represent a verified legal identity. Conversely, a software service can be strongly authenticated using a certificate without being tied to any specific human being.

## 3. What Happens When Authentication Is Missing or Weak?

Consider three scenarios:

**Scenario A — Viewing private data.** A student records app allows access via a URL containing a student ID. If the server trusts the ID in the URL and does not verify who is making the request, anyone who knows or guesses the ID can view the record. Even when the user is logged in, the server must still check whether they are allowed to view **that specific record**.

**Scenario B — Transferring money.** A user is logged in, but an attacker steals their session cookie. If the server treats the cookie as the sole proof for every action, the attacker can continue the session. For adding a beneficiary or making a high-risk transfer, the system can require **re-authentication or step-up authentication**, along with transaction checks and anomaly detection.

**Scenario C — Service-to-service calls.** A payment-processing API receives data from the "order service." If it merely trusts a service name in a self-asserted HTTP header from the caller, any client that can reach the API can impersonate it. The API needs to verify the service's identity via mechanisms like appropriately scoped tokens or mTLS, and then enforce that service's own permission policy.

In all three scenarios, the goal is to establish trust **based on verifiable evidence**, rather than self-claimed caller data.

### Common Consequences

| Weakness | Potential Consequence | Design Lesson |
| --- | --- | --- |
| Relying only on email, account code, or user ID | Impersonation, data exposure | An identifier is not authentication evidence. |
| Weak or reused passwords | Password guessing, credential stuffing from leaked data | Protect passwords, rate-limit guesses, detect anomalous behavior, and add strong factors. |
| Users entering secrets into fake sites | Phishing and account takeover | Prefer phishing-resistant methods like passkeys/FIDO2 where appropriate. |
| Accepting old evidence again | Replay, unauthorized reuse of captured requests | Use fresh challenges, expiration, context binding, and appropriate anti-replay mechanisms. |
| Exposed tokens or session cookies | Others use a valid session | Protect, limit lifetime/scope, monitor, and revoke sessions when needed. |
| Account recovery easier than login | Bypassing MFA via the recovery channel | Design recovery as a separate, controlled security flow. |

**Note:** Adding a login screen is not enough to prevent the issues above. Security depends on how authentication evidence is created, verified, stored, transmitted, and revoked across the entire account lifecycle.

## 4. What Does the System Actually Verify?

A simple five-step model:

1. **Claim identity:** the client requests to log into an account or redirects to an identity provider.
2. **Present evidence:** the client supplies a password, responds to a cryptographic challenge, provides a verification code, or submits appropriate evidence.
3. **Verify on a trusted component:** the server validates the evidence, policy, account status, and related conditions.
4. **Establish authenticated context:** the server creates a session or issues a token with appropriate subject info, timestamp, authentication level, and usage scope.
5. **Control subsequent access:** every request must carry a valid session/token; the system continues checking permissions and may require step-up authentication.

```mermaid
flowchart LR
    A["User / device / service"] -->|"Claim identity and present evidence"| B["Authentication component"]
    B -->|"Check credentials, challenge, policy"| C{"Valid evidence?"}
    C -->|"No"| D["Deny / handle safely"]
    C -->|"Yes"| E["Establish session or token"]
    E --> F["API / resource"]
    F --> G{"Permitted to perform?"}
    G -->|"Yes"| H["Execute operation"]
    G -->|"No"| I["Deny access"]
```

**A trust boundary** is where data crosses from a less-trusted component to a component authorized to make decisions. Browsers, mobile apps, and requests crossing the network can be modified or forged; the server must not trust a client just because it sends **isAuthenticated = true** or a **userId**. The API must independently verify accepted evidence by design, even if the UI already hid the access button.

Descriptive server-side logic example:

```text
request -> read session/token evidence
        -> verify validity, expiration, issuer, and usage context
        -> determine authenticated subject
        -> check permissions on the specific object and action
        -> allow or deny; log required events
```

Key takeaway: **authentication answers "who/which entity is present according to verified evidence"; authorization answers "what are they allowed to do"**. Both must be enforced at the appropriate trust boundaries.

## 5. Why Are Multiple Credential Types Needed?

One type of evidence does not fit every subject and every risk level.

| Method | Basis of Verification | Benefits | Limitations to Remember |
| --- | --- | --- | --- |
| **Password** | Secret known by the user | Ubiquitous, easy to deploy | Can be leaked, reused, guessed, or entered on phishing sites. |
| **App-based OTP / TOTP** | Access to a device or code-generating secret | Adds a factor beyond a password | Codes can still be stolen in real time via phishing; must rate-limit guesses. |
| **SMS OTP** | Ability to receive messages on a phone number | Convenient in some cases | Risks of SIM swap, number takeover, forwarding, or phishing; not a strong anti-phishing choice. |
| **MFA approval notifications** | Registered device/app | Convenient for users | Can be abused via repeated prompts; should include context confirmation or number matching. |
| **Passkey / FIDO2** | Protected private key signing a challenge bound to the legitimate service | Strong phishing resistance via domain/origin binding and public-key cryptography | Must plan for enrollment, syncing or device loss, recovery, and platform account protection. |
| **Digital certificate / mTLS** | Proving possession of the private key matching a certificate | Useful for devices, servers, and service-to-service communication | Must manage issuance, CA trust, expiration, private keys, and revocation/rotation. |

Factor categories are commonly called **something you know** (passwords), **something you have** (devices/keys), and **something you are** (biometrics). **MFA** requires at least two independent authentication factors by design; entering a password followed by a PIN from the same "something you know" category does not automatically become MFA. With passkeys, biometrics or a PIN are typically used **locally to unlock the credential**; the server receives cryptographic proof rather than fingerprint or facial images.

A stronger authentication method does not automatically make all actions safe. For example, a session established via passkey can still be abused if the application has an XSS vulnerability or the user's machine is compromised. Permission checks, session protection, and risk monitoring remain essential.

### Passwords Must Be Treated as Secrets

When supporting password login, the system must transmit over secure connections, avoid logging plaintext passwords, and store **a dedicated password hash with a unique salt** using an appropriate algorithm such as Argon2id. Do not store plaintext passwords or use ordinary fast hash functions like bare SHA-256 in place of password-hashing algorithms. During verification, the server compares safely and limits attempt rates.

### Why Do Fresh Challenges Prevent Replay?

With a challenge-response mechanism, the server generates a new random value and requires the client to prove key possession through a response bound to the challenge and context. An eavesdropper capturing an old response cannot simply reuse it for a new challenge. The system must still verify freshness, origin, expiration, and required bindings; simply "having a signature" is not enough if the signature can be replayed in the wrong context.

## 6. Why Care About Tokens and Sessions After Login?

Users cannot enter a password or use a passkey for every image load, order view, or API call. After a successful authentication, systems typically maintain state using a **session** or **token**.

- **Server-side session:** the client holds an unpredictable session ID; the server maps that ID to the session context and can terminate the session server-side.
- **Access token:** the client presents proof to an API; the API checks the specified verification method, **audience**, **issuer**, expiration, scopes/permissions, and applicable bindings. A JWT is not inherently safe simply because its claims can be read; the signature and all acceptance conditions must be verified.
- **Refresh token:** when used, it can obtain new access tokens without forcing constant re-logins. Because it lives longer, it must be stored, rotated, and revoked according to an appropriate policy.

Tokens and session cookies must be treated as **information that can grant access**. If someone else obtains a valid bearer token, they can use it as the legitimate subject within the scope the token allows. MFA at login time does not automatically stop the use of a stolen session.

For web applications, session cookies should be configured according to security needs such as **Secure**, **HttpOnly**, **SameSite**, and appropriate domain/path scope; simultaneously handle CSRF if the app relies on cookies and defend against XSS. The HttpOnly flag prevents JavaScript from directly reading the cookie, but it does not render XSS harmless. The system also needs session expiration, logout, session ID rotation after appropriate milestones, invalidation after sensitive events, and the ability to inspect active sessions when needed.

A valid session proves that **an authentication event took place and the session has not been denied under current policy**; it does not guarantee that the person currently using the device is still the original person. Therefore, actions like changing a password, replacing an MFA device, exporting sensitive data, or transferring funds may require re-authentication.

## 7. Why Must Identity Linking and Single Sign-On Still Be Verified?

Many organizations use an **Identity Provider (IdP)** to enable single sign-on (SSO) across multiple applications. Applications rely on authentication results provided by the IdP instead of managing passwords for every user themselves.

The benefits are centralized identity governance, fewer passwords to remember, and consistent MFA policies. In return, trusting an IdP is a critical boundary: the application must verify the proper issuer, audience, expiration, nonce/state, or bindings corresponding to the flow used, and then map the external identity to an internal account under clear rules.

With **OpenID Connect (OIDC)**, the ID token conveys information about the authentication event and user to the intended client application; an **OAuth 2.0 access token** is primarily used to grant API access. You should not arbitrarily treat an access token issued for another API as login evidence. Seeing the same email address in two systems is also insufficient to automatically merge two accounts: emails can change, be reassigned, or lack verification in the manner the application requires.

This explains why authentication does not live solely on the login screen. Every account link, new token issuance, or inter-service delegation is a decision about **evidence sources and trusted scope**.

## 8. Why Is Account Recovery Part of Authentication?

Users can forget passwords, lose phones, switch devices, or lose passkey hardware. Without recovery, legitimate accounts could be locked out permanently. Yet if recovery is too easy, attackers will pick "forgot password" to bypass every protection on the main login flow.

A secure recovery process must balance restoring access against preventing impersonation. Depending on risk, the system can use **single-use, short-lived** codes or links, verified contact channels, multiple independent signals, delays, or review workflows for privileged accounts. Notifying the account owner when credentials or MFA change, rate-limiting guesses, and invalidating untrusted sessions/credentials all help reduce impact.

Security questions like "name of your first pet" should not be assumed to be strong factors, since many answers can be guessed, found, or leaked. Controlling a recovery email should also not be treated as sufficient proof for every account tier in every circumstance. **The protection level of the recovery process must match the impact of an account compromise.**

## 9. Designing Authentication from Risk Level and Trust Boundaries

Not every page or API requires user login. For example, a public product overview page can allow anonymous viewing. However, APIs holding personal profiles, infrastructure administration, or payment controls require subject identification and proper access control. Public endpoints may still need abuse controls; CAPTCHAs, rate limiting, or bot protection **are not identity proof of a specific user**.

When choosing an authentication approach, answer:

1. **What assets need protection?** Personal profiles, funds, admin privileges, API secrets, or public data?
2. **Who is the subject?** Human user, server, application, device, or automated job?
3. **Who might impersonate and how?** Leaked passwords, phishing, forged requests, compromised devices, stolen tokens, recovery abuse?
4. **Where is evidence verified?** Which server, IdP, or API is the decision point? What data from browsers/mobile apps must be treated as untrusted?
5. **What level of assurance is required per operation?** Reading news differs from changing a password, adding a beneficiary, or granting admin roles.
6. **What happens after authentication?** How are sessions protected, bounded, monitored, revoked, and re-authenticated?

Reference table for initial decisions:

| Case | Typical Need | Key Considerations |
| --- | --- | --- |
| Reading public content | May not require login | Still prevent resource abuse when needed. |
| Viewing personal profile | Authenticate user and check profile permissions | Prevent data exposure via IDOR; protect session cookies/tokens. |
| Changing email, password, MFA | Re-authentication or step-up depending on risk | Protect recovery channels, notify of changes, handle old sessions. |
| Transferring funds or sensitive approvals | Higher assurance, context and transaction risk checks | Prevent phishing, session hijacking, transaction fraud. |
| Internal service-to-service API | Authenticate service with suitable credentials | Manage keys/certificates/tokens, enforce correct audience and least privilege. |

**Contextual continuous authentication** does not necessarily mean constantly prompting for a password. The system can evaluate session age, device, operation sensitivity, and anomaly signals to decide when an additional challenge is needed. Avoid blocking legitimate users unnecessarily and ensure a safe recovery path exists.

## 10. End-to-End Example: From Login to Transaction

Consider an account management application with features to view details, change an MFA device, and perform a sensitive transaction:

1. **Registration:** the system creates an account, sets up an authentication method, and verifies required contact channels. Registering with an email does not by itself prove legal identity.
2. **Login:** the user presents a passkey or password plus a second factor per policy. The server/IdP verifies the evidence and policy before creating a session.
3. **Reading profile:** each request uses a valid session/token; the API still checks that the subject has permission to view the exact profile requested.
4. **Changing MFA method:** the system requires additional verification commensurate with sensitivity, notifies of the change, applies appropriate limits, and logs the security event.
5. **Executing a sensitive transaction:** the system may step up, check for anomaly signals, and confirm transaction details as needed; a successful login from hours earlier is not automatically enough.
6. **Lost device:** the user goes through a controlled recovery process. Untrusted credentials and sessions are revoked/adjusted per policy.

Through this example, authentication is clearly not just a "Log In" button. It is a **chain of trust decisions** across the identity lifecycle: enrollment, login, session maintenance, assurance step-up, service linking, credential rotation, and recovery.

## 11. Self-Check Questions

**Question 1.** A request sends **userId = 42** and the app allows viewing user 42's profile. Can we conclude the request is authenticated?

**Answer:** No. userId is a claim or identifier data. The API must verify session/token evidence or an accepted mechanism, then check permission to view profile 42.

**Question 2.** After logging in with a password and MFA, a user's valid bearer access token is leaked. Does MFA keep the API secure?

**Answer:** No. Whoever holds a bearer token can present it within its permitted scope if the system lacks additional bindings. Tokens must be protected, scoped/time-bounded, and backed by detection and revocation mechanisms.

**Question 3.** Why does requiring a password plus an additional PIN not automatically qualify as MFA?

**Answer:** Both belong to the category of something the user knows. MFA requires factors from independent categories by design.

**Question 4.** What property makes passkeys phishing-resistant?

**Answer:** Public-key cryptography and challenge-response bound to the legitimate service/origin prevent the key from acting like a password that can be re-entered on a fake website. Devices, sessions, and recovery still need protection.

**Question 5.** If an app uses SSO, can permission checks inside the API be skipped?

**Answer:** No. SSO supplies authentication information based on a trust relationship with the IdP; each API must still verify evidence intended for itself and permissions for the action/resource.

**Question 6.** Why can a "forgot password" flow undermine an entire MFA setup?

**Answer:** If an attacker can replace credentials or remove MFA factors through a weak recovery channel, they can take over the account without bypassing the well-protected login flow.

## Key Takeaways

Authentication is necessary because **networks and clients cannot prove on their own that the sender is who they claim to be**. A secure system must verify appropriate evidence, establish trust boundaries, maintain and protect authentication results via sessions/tokens, check permissions on every resource, and secure login, identity linking, and account recovery flows. Specific methods should match the subject, assets, threats, and consequences of impersonation.
