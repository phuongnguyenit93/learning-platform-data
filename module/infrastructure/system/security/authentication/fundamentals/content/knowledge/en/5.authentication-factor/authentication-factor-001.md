# Knowledge Factor in Authentication

## 1. What Is a Knowledge Factor?

A **knowledge factor** (*something you know*) is a category of authentication evidence based on **a secret that the user knows** and can provide when prompted. Typical examples include a password, a passphrase, and a PIN used to verify a previously established secret.

In the **Authentication factor** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, the knowledge factor is the starting point for understanding credential-based authentication: the system must determine what evidence is bound to the claimed identity, how that evidence can be guessed or stolen, and then select appropriate layers of protection. This knowledge also connects directly to MFA, passkeys, certificates, tokens, sessions, identity federation, and account recovery. The goal is to design sign-in flows with clear trust boundaries that defend against phishing, replay, and login abuse.

For example, a user enters:

~~~text
Account:   lan@example.org
Password:  <a secret only the account owner and the verifier need to check>
~~~

The account name is an **identifier**, not an authentication factor. The password is a piece of evidence supporting that identity claim. If the password is correct, the system only knows that the sender **supplied the matching secret**; it does not prove with certainty that the sender is the legitimate owner. Someone who knows the password because it was leaked or shared can still pass the check.

Distinguish three concepts:

| Concept | Question | Role in the example |
| --- | --- | --- |
| **Identification** | Who is requesting to sign in? | Entering an account name or employee ID. |
| **Authentication** | Is there valid evidence for the claimed identity? | Checking the password, or the password combined with another factor. |
| **Authorization** | What is the authenticated identity allowed to do? | Checking whether the user has permission to view a given document. |

The knowledge factor primarily addresses the **authentication** step. Even after successful authentication, resources must still be authorized on the server.

## 2. Forms of Knowledge Factors and Use Cases

| Form of secret | Characteristics | Examples / notes |
| --- | --- | --- |
| **Password** | A secret string memorized by the user or stored on their behalf by a password manager. | Login password for a web service or internal system. |
| **Passphrase** | Multiple words or a long string, often easier to remember while remaining strong when chosen randomly. | A long phrase unique to the account; avoid common quotes. |
| **PIN** | A typically short secret, usually numeric; its security depends heavily on attempt limits and where verification occurs. | PIN to unlock a device or authenticator; a four- to six-digit PIN is unsuitable if unlimited online guessing is allowed. |
| **Security questions** | Answers treated as memorized secrets. | "Name of your elementary school?" is easy to look up, guess, or subject to change, so it must not be used as a reliable authentication or recovery method. |
| **Pre-shared memorized code** | An agreed secret, potentially issued by an administrator. | A temporary activation code must be changed or expire properly, and should not be kept as a shared group password. |

**Two passwords do not make two-factor authentication.** Both belong to the "something you know" category: if a phishing scenario captures both, the system has still verified only one **type** of evidence. True MFA combines appropriate independent categories of evidence, such as a password with a security key or an authenticator.

Some examples appear to be knowledge factors, but you must look at **where the secret resides and which party actually proves what**:

- **PIN unlocking a passkey or phone:** the user enters a PIN so the **local** authenticator permits use of the private key. The RP/server typically does not receive the PIN. In a WebAuthn flow, the evidence sent back is the cryptographic output of the authenticator; the PIN is a local user verification mechanism on the device and should not be counted as a second independent server-side password.
- **Six-digit TOTP code:** the user reads and enters the code, but the underlying factor relies on **possession of the authenticator holding the secret key**, not a long-lived fact the user must memorize. Short, time-based codes should not be classified as an independent "knowledge factor" merely because the user types them.
- **Email or SMS OTP:** the ability to receive a code over a channel does not mean the user possesses an additional memorized secret. The assurance level of the channel, SIM swap/phishing risks, and recovery mechanisms must be evaluated separately.
- **One-time recovery codes:** carried secrets used when an authenticator is lost, which can be copied; their usage and expiration policies differ from ordinary memorized passwords.

## 3. How Is a Secret Verified Across Trust Boundaries?

For web password sign-in, the simplified model is:

~~~mermaid
flowchart LR
    U["User<br/>knows password"]
    C["Browser / app<br/>must not self-assert login"]
    E["Server entry point<br/>TLS, anti-abuse"]
    V["Authentication service<br/>verifies password"]
    D[("Verifier store<br/>password hash")]
    S[("Session / token store")]
    A["Resource API<br/>checks permissions"]
    U -->|"Provides secret"| C
    C -->|"Login request over TLS"| E
    E --> V
    V <-->|"Compares hash"| D
    V -->|"Success: creates new session"| S
    C -->|"Sends session on API calls"| A
    A -->|"Validates session + authorization"| S
~~~

Points that must be upheld:

1. **The device and browser are untrusted.** Never accept client-supplied flags such as `authenticated=true`, `isAdmin=true`, or client-side password comparison results as proof of login.
2. **The transport channel must be protected.** Use valid HTTPS/TLS when sending credentials; never transmit passwords over plain HTTP or place them in query strings.
3. **The server verifies the secret.** Typically, the server stores a verifier derived using a dedicated password hashing algorithm rather than storing the plaintext password for string comparison.
4. **Upon success, the server issues separate login state.** Session cookies, session IDs, or tokens have their own lifetimes, scopes, and revocation mechanisms; the password should not be resent on every API request.
5. **Every API must check authorization on the target resource.** Being logged in does not mean being allowed to access another user's data.

This is a conceptual model; production deployments may colocate components in one service or split them across multiple services. The critical boundary is **who is trusted to create and verify evidence**, not the number of servers.

### Why Not Store Readable Passwords?

If a database stores plaintext passwords or easily decryptable ciphertext, a leak of the database or decryption key immediately exposes passwords for many accounts. **Password hashing** performs verification by running an intentionally computationally expensive one-way derivation algorithm, instead of needing to recover the original password.

For each account, the system uses a **unique random salt** and a suitable password hashing algorithm such as **Argon2id**, **scrypt**, or **bcrypt** tuned to operational requirements; some standardized environments use **PBKDF2** with sufficiently strong parameters. The salt **does not need to be secret**, but it must be unique/collision-resistant so accounts sharing the same password do not produce identical verifiers. A **pepper** managed outside the database may be used as an added layer, but it does not replace a salt, a proper algorithm, or key protection.

Do not use general-purpose hashes such as `SHA-256(password)` or `MD5(password)` for direct password storage: they are far too fast to resist offline guessing when data is breached.

~~~text
On registration / password change:
    salt = secureRandom()
    verifier = passwordKDF(password, salt, tunedParameters)
    store {algorithm, parameters, salt, verifier}

On login:
    fetch matching verification record
    passwordKDF.verify(submitted_password, record)
    create session only if valid and other authentication steps have passed
~~~

This is **responsibility pseudocode**, not direct implementation code. Use vetted password library APIs, manage parameters/versions for gradual upgrades, and handle errors consistently. Passwords can still be guessed if weak or common, even when hashed properly: hashing only makes guessing **harder and more expensive**, not weak secrets strong.

## 4. Threats Characteristic of Knowledge Factors

A knowledge factor has a fundamental weakness: **a secret can be disclosed, guessed, or copied** without the owner knowing. There is no physical proof of who is typing the secret.

| Threat | How it happens in practice | Why knowledge factors are vulnerable |
| --- | --- | --- |
| **Phishing** | Fake sites or impersonation calls ask the user to enter their password. | Users can disclose a reusable secret. |
| **Credential stuffing** | Attackers use email/password lists leaked from other services. | Passwords are reused across multiple accounts. |
| **Password spraying** | Trying a few common passwords across a large number of accounts. | Evades per-account guessing lockouts. |
| **Online brute force** | Sending massive volumes of secret attempts to the login endpoint. | The server must enforce attempt limits. |
| **Offline guessing after hash leak** | Attackers obtain the hash database and test candidates on their own hardware. | Login endpoint rate limits do not apply offline. |
| **Keyloggers / malware** | Recording keystrokes or reading clipboards/passwords on the device. | The secret is stolen before the server ever checks it. |
| **Shoulder surfing / sharing** | Someone sees a PIN, reads a note, or overhears a password. | Impossible to distinguish the owner from someone told the secret. |
| **Replay on weak protocols** | Static evidence is captured and replayed over an insecure channel or custom protocol. | Static evidence does not change and is not bound to the transaction. |
| **Weak account recovery** | Attackers answer security questions or compromise the recovery inbox. | The recovery path can bypass the original password. |

### Three Distinct Attack Contexts

**Online guessing:** every attempt must pass through the server. Rate limiting, monitoring, and conditional blocking policies reduce how many guesses an attacker can make.

**Offline guessing:** the attacker already possesses verification data such as password hashes. They test locally without being constrained by the login endpoint; password quality, salts, and KDF configuration are the primary defenses.

**Phishing:** the user willingly submits the correct password to the attacker. Strong server-side hashing/KDFs cannot prevent this incident. MFA can reduce the risk of a leaked password being used, though OTPs can also be relayed; passkeys/WebAuthn bound to origin/RP ID provide stronger phishing resistance when properly implemented.

**Do not treat HTTPS as a complete anti-phishing control.** A fake site can have valid HTTPS for the *fake domain*. Users must be protected by login designs capable of binding to the authentication origin, alongside abuse detection mechanisms.

## 5. Setting Up and Managing Passwords Safely

### 5.1. Guiding Users to Create Secrets

- **Prefer long, unique passwords for each account.** A strong password used on one service but repeated elsewhere still invites credential stuffing when another site is breached.
- **Allow password managers and paste/autofill.** They help users generate and use distinct random passwords without having to memorize all of them.
- **Allow sufficiently long passphrases.** Length and unpredictability generally matter more than forcing predictable character substitutions like `Password1!`.
- **Avoid overly low length caps or silent input truncation.** Enforce a reasonable maximum to prevent resource abuse, while handling Unicode and whitespace consistently with the chosen verification mechanism.
- **Avoid forcing arbitrary periodic password rotation** when there is no evidence of compromise or specific operational reason. Frequent forced rotation can push users toward predictable strings.
- **Do not use password hints that leak the secret** or recovery questions based on public data.

Illustrative mindset examples (never use these literal strings as real passwords):

~~~text
Predictable:         Welcome123!
Exposed via reuse:   a password previously used for personal email
Better:              a long, service-unique random string generated by a password manager
Or:                  a long passphrase of randomly chosen words, not a familiar phrase
~~~

**Note on length:** minimum length, maximum length, and screening policies depend on applicable standards and assurance levels. Good design supports long secrets and checks against common or breached password lists, rather than relying solely on mandatory uppercase/lowercase/digit/special-character rules.

### 5.2. Server-Side Policies

1. **Screen against breached or common passwords** at creation/change, using trusted data or services and lookup methods that minimize password exposure. Reject overly predictable secrets.
2. **Hash with a dedicated KDF** using a per-password salt and parameters tuned to system capacity; design algorithm or parameter upgrades upon user login or password change.
3. **Throttle login attempts** by account, IP/network, and other signals across multiple layers, balancing the risk of accidental lockouts and denial of service.
4. **Minimize account enumeration:** return generic errors for "unknown account" and "wrong password," and avoid leaks via APIs, UI, or timing differences where feasible.
5. **Protect credentials during entry and transit:** use HTTPS/TLS, and avoid putting passwords in URLs, logs, analytics, error events, telemetry, or unprotected caches.
6. **Support MFA and passkeys:** especially for privileged accounts or sensitive operations; progressively migrate from passwords to stronger phishing-resistant methods.
7. **Revoke/evaluate sessions on password change or suspected compromise:** a new password does not automatically invalidate previously issued sessions or refresh tokens.

Not every account needs identical attempt limits, lockout durations, or MFA levels. **Calibrate to the threat model and impact of compromise**, while ensuring legitimate users have a safe recovery path.

## 6. Limiting Login Attempts While Stopping Abuse

A login endpoint must account for both honest user typos and coordinated attacks:

~~~mermaid
flowchart TD
    A["Receive login request"]
    B{"Abuse exceeds<br/>policy threshold?"}
    C["Throttle / increase delay<br/>and record event"]
    D["Verify password hash<br/>on server"]
    E{"Evidence valid?"}
    F["Return generic error, update<br/>failure signals"]
    G{"Additional factor<br/>or step-up required?"}
    H["Verify valid additional<br/>evidence"]
    I["Create new secure session<br/>and record success event"]
    A --> B
    B -->|"Yes"| C
    B -->|"No"| D
    D --> E
    E -->|"No"| F
    E -->|"Yes"| G
    G -->|"Yes"| H
    G -->|"No"| I
    H -->|"Pass"| I
    H -->|"Fail"| F
~~~

In multi-server systems, **rate limits must share state or coordinate across nodes**. If each machine counts independently, attackers can distribute attempts to bypass thresholds. Per-IP controls alone are also insufficient: many users may share an office NAT, while attackers can rotate across many IPs to evade blocks.

Three goals must be balanced:

- **Anti-automation:** raise the cost of testing many secrets, watch for credential stuffing/password spraying waves, and add challenges as risk rises.
- **Availability:** prevent attackers from permanently locking out other users' accounts merely via failed guesses; provide protected self-recovery mechanisms.
- **Minimizing information disclosure:** do not return "this account does not exist" on endpoints that permit per-email probing; watch for subtle differences across code paths.

**Example:** a user mistyping their password three times in a few minutes differs from hundreds of distinct accounts being tested with the same password from many sources. The system must observe both **account-level** and **campaign-level** patterns, not just a single simple counter.

## 7. Where Does the Knowledge Factor Fit in MFA?

**Multi-Factor Authentication (MFA)** relies on evidence from **at least two independent factor categories** properly implemented:

| Category | Nature | Examples |
| --- | --- | --- |
| **Knowledge** | A secret the user knows. | Password, passphrase, remotely verified PIN. |
| **Possession** | Proof of control over an object/device or secret key. | TOTP authenticator, security key, device holding a private key. |
| **Inherence** | Biometric trait or equivalent verification mechanism. | Fingerprint, facial recognition in a suitable authenticator. |

Pairing scenarios:

1. **Password + another password:** both remain in the *knowledge* category and do not form MFA.
2. **Password + TOTP code from an independent authenticator:** typically combines *knowledge + possession*, though TOTP can still be phished/relayed within its validity window.
3. **Password + email OTP:** adds a control layer, but the independence of the email channel and its recovery paths must be examined. Do not assume every emailed code provides the same assurance as a dedicated authenticator.
4. **Passkey with PIN/biometric user verification on the authenticator:** cryptographic evidence proves control of the key while user verification occurs locally according to authenticator capability and policy. The application must verify the WebAuthn signature, challenge, origin/RP ID, and the user verification flag when required.

Do not merely ask "are there two steps?". Ask **whether the two pieces of evidence are independent, how phishing-resistant they are, and whether an attacker who compromises one step can also compromise the other**.

### Strong Authentication Does Not Stop at Login

After MFA, the server creates a **session or token**. If the session is stolen, an attacker can bypass both the password and the OTP. Therefore, you must still protect cookies/tokens, enforce lifetimes, support revocation, mitigate CSRF where needed, and re-authenticate before sensitive operations. With OAuth/OIDC federation, the relying application must verify protocol assertions and assurance levels from the IdP rather than trusting a browser-submitted "MFA done" flag.

## 8. Changing, Forgetting, and Recovering Secrets

**Account recovery is an alternative authentication flow**, and it often becomes the weakest link if designed to be far easier than normal sign-in.

For a **forgot password** flow, a baseline process is:

1. The user submits a request; the UI returns a message that does not reveal whether the email/account exists.
2. The server applies anti-abuse controls to the request, then sends a recovery link or code to a **registered and protected channel**.
3. The code/link must have sufficient entropy, a short lifetime, binding to the account and purpose, and single-use enforcement. Never expose recovery tokens in logs or third-party URLs.
4. The server verifies the recovery evidence, allows setting a new policy-compliant password, and invalidates the used code.
5. Log the event, notify via an appropriate channel, and evaluate and revoke old sessions/refresh tokens according to risk or policy.

**Changing a password while logged in** differs from "forgot password": changing credentials should require appropriate re-authentication, especially if the session is old or shows anomalies. Someone holding a stolen cookie should not be allowed by default to replace all authentication evidence.

Guessable security questions and profile details such as date of birth, hometown, or relatives' names **are not reliable recovery methods**. If an MFA device or passkey is lost, provide protected backup codes, fallback authenticators, or a controlled support process; never automatically waive verification simply because the user claims to have lost their device.

## 9. Real-World Scenario: Signing In to an HR Portal

Suppose a company operates an HR portal using email and password sign-in. An employee reuses the same password on this portal and on an external forum. After the forum suffers a data breach, attackers test the leaked credentials against the HR portal.

### Analysis of Four Failure Points

| Failure point | Consequence | Layer-appropriate fix |
| --- | --- | --- |
| User reuses passwords. | Credential stuffing can succeed on the first try. | Unique passwords; password manager; passkey/MFA support. |
| Endpoint throttles only per IP. | Attackers distribute attempts across many sources. | Add account, device, and campaign signals while avoiding false lockouts. |
| Server stores unsalted `SHA-256(password)`. | Once the database leaks, attackers guess offline very fast. | Dedicated KDF with per-password salt and reviewed parameters. |
| Old sessions live forever on password change. | Attackers with a stolen session retain access. | Reasonable session TTLs, post-incident revocation, step-up for sensitive actions. |

Each control addresses **a different point in the attack chain**. A strong password does not prevent session theft. MFA cannot replace a KDF. Rate limiting does not fix a leaked hash database. Layers must be designed so that a single failure does not grant full access.

### Pseudocode: Password Authentication Decision

~~~text
authenticate(identifier, password, context):
    signals = collectRiskSignals(identifier, context)
    if rateLimiter.denies(signals):
        audit("login_restricted", safeMetadataOnly)
        return genericFailureOrRetryLater()

    record = lookupPasswordVerifier(identifier)
    // Implementation must minimize revealing whether the account exists.
    valid = verifyPasswordUsingApprovedKDF(record, password)
    if not valid:
        audit("login_failed", safeMetadataOnly)
        return genericLoginFailure()

    if policy.requiresAdditionalFactor(record.accountId, signals):
        if not verifyFreshIndependentFactor(context):
            audit("login_failed", safeMetadataOnly)
            return genericLoginFailure()

    session = createFreshSession(record.accountId)
    audit("login_succeeded", safeMetadataOnly)
    return issueProtectedSession(session)
~~~

This pseudocode teaches control ordering, not production code. Handle missing `record` safely to avoid timing or response side channels; use vetted library KDF and comparison APIs; prevent race conditions in rate limiting and session handling; protect session IDs/tokens; and never log passwords or OTPs.

## 10. Self-Check and Key Takeaways

### Self-Check Questions

1. If a user must enter **two different PINs** on the same screen, is that MFA? Why or why not?
2. If a database storing salted password hashes is leaked, does **rate limiting on the login endpoint** stop offline password guessing?
3. Why does a **local PIN unlocking a passkey** differ from a PIN sent to the server for login?
4. When an employee changes their password after a phishing incident, what else must be handled besides updating the password hash record?
5. In account recovery design, what happens if answering "hometown" is treated as sufficient to reset a password?

### Answer Key

- **Question 1:** No; both remain *knowledge* evidence. MFA requires independent factors from different categories.
- **Question 2:** No; offline guessing happens outside the server. Defense relies on strong secrets, a KDF, salts, and data protection.
- **Question 3:** A local PIN unlocks the authenticator; the RP verifies cryptographic evidence and does not receive that PIN. A remotely sent PIN is a secret the server must verify.
- **Question 4:** Consider revoking sessions and refresh tokens, investigating compromised devices/channels, notifying the user, and strengthening protections—not just changing the password.
- **Question 5:** Attackers can use easily discoverable data to seize password reset capability; recovery becomes weaker than primary sign-in.

### Key Takeaways

**A knowledge factor authenticates via a secret the user can supply.** It is easy to deploy but can be guessed, shared, phished, or leaked from other services. Reducing unauthorized access requires combining **long unique passwords, safe secret management, salted KDFs, throttling and abuse detection, suitable MFA/passkeys, secure sessions, and controlled account recovery**. More importantly, define the boundaries clearly: the server verifies secrets, an authenticator may verify a local PIN, and each API remains responsible for enforcing authorization.
