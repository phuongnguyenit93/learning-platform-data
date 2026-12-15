# Password reuse — Password reuse and account takeover risk

## 1. What is password reuse?

**Password reuse** is using the same password across multiple accounts or multiple services. A common variant is changing a few characters in a predictable pattern, such as using the same base phrase and appending the service name or current year. Even when strings are not strictly identical, patterned variations can still be guessed once another password is leaked.

For example: a person uses the same password for a personal forum, an email inbox, and an HR portal. The forum is breached and the email/password list is leaked. Attackers test those exact credentials against the inbox and the HR portal. If the user reused the password, an incident at a low-priority service can open a path into accounts holding sensitive data.

In the **Password authentication** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, password reuse is a critical risk because it weakens isolation between accounts. Learners must understand how credentials exposed in one place can be used elsewhere, how systems detect and block credential stuffing, and how to combine unique passwords, MFA, passkeys, session protection, and account recovery.

### Common forms of reuse

| Form | Conceptual example | Risk |
| --- | --- | --- |
| **Exact reuse** | Same password for personal email and corporate portal. | A single password leak can unlock multiple accounts. |
| **Patterned variations** | Same base phrase with the website name or year appended. | Attackers can test systematic variations. |
| **Default/shared passwords** | Multiple employees share an initial password for a device or service. | No individual accountability; someone leaving the team still knows the secret. |
| **Cross-environment reuse** | Same password for development, staging, and production. | A weaker environment becomes an entry point into critical production systems. |
| **Administrative secret reuse** | Same password across multiple admin accounts or servers. | Compromising one machine enables lateral escalation across systems. |

**Principle:** every account or service with its own trust boundary needs its own credential. When one place is compromised, secrets elsewhere should not automatically be affected.

## 2. Why is password reuse dangerous?

A password is a **something you know** factor. When one service exposes passwords, attackers can test those credentials on other services without needing to crack the target service's hashing mechanism.

A typical attack chain:

~~~mermaid
flowchart TD
    A["User reuses a password"] --> B["Service A is breached"]
    B --> C["Email + password leaked"]
    C --> D["Attacker normalizes credential list"]
    D --> E["Automated attempts on services B, C, D"]
    E --> F{"Any account uses the same password?"}
    F -->|"Yes"| G["Login succeeds"]
    F -->|"No"| H["Try variations / other targets"]
    G --> I["Take over email, data, or sessions"]
    I --> J["Reset passwords / expand access"]
~~~

Attackers typically do not need to know how the target service hashes passwords. They simply submit the leaked username/password pair to the target service's login endpoint. If the pair matches, the target server verifies it itself and issues a session.

### Cascading impact

- **Multi-account takeover:** one password used across multiple services increases the number of affected targets.
- **Email compromise first:** an inbox is often the password reset channel for other services. Once email is compromised, an attacker can reset many accounts even if those services originally had different passwords.
- **Defeating security questions or weak recovery:** personal data and linked accounts can help an attacker complete recovery workflows.
- **Maintaining persistence:** after logging in, an attacker can create API keys, add passkeys, change recovery emails, or steal refresh tokens.
- **Organizational impact:** passwords reused across employee accounts, VPNs, servers, and staging environments can turn a minor incident into a widespread breach.

Password reuse **amplifies blast radius**. A breach at one service does not inherently expose all other accounts; the risk emerges when users or organizations reuse the same secret or predictable variations.

## 3. Distinguishing credential stuffing, password spraying, and brute force

These three attack patterns may occur simultaneously, yet differ in input data and attempt patterns:

| Attack type | Attempt pattern | Relationship to password reuse |
| --- | --- | --- |
| **Credential stuffing** | Uses leaked username/password lists to test against other services. | Directly exploits password reuse. |
| **Password spraying** | Tests a small set of common passwords across many accounts. | Does not strictly require leaked passwords; targets weak or common passwords. |
| **Brute force** | Tests many candidates against one account or a small set of accounts. | Can exploit weak passwords; distinct from reusing known credentials. |

Credential stuffing typically distributes requests across many IPs, devices, or intervals to evade naive thresholds. Password spraying keeps attempts low per account to avoid account lockouts. Therefore, limiting solely by a single IP address or a per-username counter may be insufficient.

**Credential stuffing is not offline hash cracking.** Attackers take credentials leaked from one place and attempt online logins elsewhere. If Service A's hash database is leaked, slow KDFs and unique salts make guessing passwords from hashes harder; however, they cannot stop an already-known plaintext password from being submitted directly to Service B.

## 4. Strong password hashing does not solve password reuse

Servers must store password verifiers securely: use dedicated algorithms such as **Argon2id**, **scrypt**, **bcrypt**, or **PBKDF2** with properly configured parameters and a unique salt per account. Never store plaintext passwords and never use fast general-purpose hashes like direct SHA-256 as password hashes.

These measures protect against part of the risk when a **verifier database is leaked**:

- Unique salts ensure the same password does not produce identical verifiers across accounts.
- Slow/resource-intensive KDFs make testing many candidates offline more expensive.
- A separately managed pepper can add a defense layer where architecturally appropriate.

However, if a user sets the same password on Service A and Service B, then:

1. The attacker knows the plaintext password from A or has cracked it.
2. The attacker sends that password to B.
3. Server B runs its KDF on the input and compares against B's own verifier.
4. Because it matches, B accepts the login.

B's KDF is working as designed: it correctly verifies the password the user set. **The flaw lies in reusing the same secret across multiple places**, not in a broken hash algorithm.

## 5. Managing unique passwords per account

### 5.1. Password managers

A password manager generates and stores long, unique random strings for each website. Users only need to protect one master password or vault unlock mechanism rather than memorizing dozens of passwords.

Benefits:

- Generates distinct random passwords for every service.
- Reduces writing passwords on paper, text files, emails, or unprotected notes.
- Domain-bound autofill helps users spot spoofed login pages or lookalike domains.
- Supports credential auditing and detecting duplicate or breached passwords.

What to protect:

- The master password, recovery key, and devices unlocking the vault.
- MFA on the password manager account.
- Vault recovery workflows and trusted devices.
- Team password sharing permissions; share only through managed features with restricted recipients.

Do not use an easily guessed master password or one reused on email. If the vault is compromised, many individual credentials may be affected at once. For password manager accounts, use a strong master password, phishing-resistant MFA if available, and device controls.

### 5.2. Avoid predictable variations

Changing one character, appending the service name, updating the year, or adding an exclamation mark at the end does not create reliable independence. Once one base password is leaked, attackers can test common variation rules.

Do not instruct users to follow rules like:

~~~text
<base password> + website name
<base password> + current year
<base password> + special character
~~~

Instead, use a password manager to generate unique strings or choose a long randomly selected passphrase per account. If a service restricts characters or lacks password manager compatibility, pick a separate secret meeting that service's policy and store it in the vault.

### 5.3. Prefer passkeys where appropriate

**Passkeys/WebAuthn** create cryptographic credentials bound to the service's RP ID/origin. Users do not enter a shared password across websites, so credential stuffing built from leaked password lists does not apply in the same way.

Passkeys reduce phishing and password reuse risks, yet still require:

- Passkey enrollment restricted to verified legitimate account owners.
- Securing devices and platform accounts that sync passkeys.
- Managing multiple passkeys, backup devices, and revoking lost credentials.
- Protecting sessions/tokens after passkey authentication.
- Account recovery workflows no weaker than primary login.

Adopting passkeys does not mean all legacy passwords vanish. If an account still allows login via a weak or reused password, that endpoint remains vulnerable to credential stuffing. Define clearly when passwords can be disabled and how recovery works.

## 6. Detecting and preventing credential stuffing

A service should combine multiple layers of control:

1. **Detect common/breached passwords at creation or change.** Reject passwords appearing in breach lists or overly guessable strings per policy.
2. **Multi-dimensional rate limiting.** Observe by account, source, network, device, and campaign patterns; coordinate across servers.
3. **Login behavior analysis.** Look for attempts across many accounts, many passwords from one source, or the same credential pair tested across accounts.
4. **MFA/passkeys.** Require additional factors per policy; prefer phishing-resistant methods for sensitive accounts.
5. **Non-enumerating responses.** Limit username enumeration via messages, status codes, response times, and forgot-password flows.
6. **Post-login session controls.** Detect anomalous new sessions, revoke tokens, and require reauthentication for sensitive actions.

~~~mermaid
flowchart TD
    A["Receive login request"] --> B["Collect safe signals<br/>account, source, attempt rate"]
    B --> C{"Stuffing indicators<br/>or threshold exceeded?"}
    C -->|"Yes"| D["Throttle / extra challenge<br/>log event"]
    C -->|"No"| E["Check password verifier"]
    E --> F{"Password correct?"}
    F -->|"No"| G["Generic response<br/>update failure signals"]
    F -->|"Yes"| H{"MFA / step-up<br/>required?"}
    H -->|"Yes"| I["Verify additional factor"]
    H -->|"No"| J["Create new session"]
    I -->|"Pass"| J
    I -->|"Fail"| G
    J --> K["Monitor session and API authorization"]
~~~

### Rate limiting should avoid handing attackers a successful account lockout

If five failed attempts permanently lock an account, attackers can deliberately lock out every user. Instead, consider:

- Bounded progressive delays.
- Multi-dimensional throttling rather than relying solely on username or IP.
- Additional challenges when risk increases.
- Allowing legitimate users to self-recover via trusted channels.
- Monitoring false positives and impact on users sharing networks.

CAPTCHA can raise automation costs in certain cases, yet does not replace MFA, credential stuffing detection, or server-side rate limiting. Avoid forcing every user through CAPTCHAs continuously without risk signals.

## 7. Checking breached passwords at registration or change

A preventive control is checking new passwords against lists of common, guessable, or previously breached passwords. The objective is to **block setting an already high-risk secret**, not to prove a password has never been leaked anywhere.

Design requirements:

- Check at registration and password change; consider re-checking per policy when an incident or credential leak is detected.
- Never send plaintext passwords to external lookup services.
- If using a k-prefix/hash-range lookup service, follow the provider's protocol and documentation, minimize exposed data, and assess privacy risk.
- Maintain updated lists combining common password dictionaries and safely processed internal data.
- Return guidance to choose a different password without disclosing which password appeared in sensitive datasets.

Logic example:

~~~text
setNewPassword(account, candidate):
    require authorizedPasswordChange(account)
    require candidateMeetsLengthAndInputPolicy(candidate)

    if breachedPasswordCheck(candidate) == "known_compromised":
        return rejectWithGuidance()

    verifier = approvedPasswordKdf(candidate, uniqueSalt())
    storeVerifierAtomically(account.id, verifier)
    revokeOrReviewExistingSessionsAccordingToPolicy(account.id)
    notifyAccountOwner()
    return success()
~~~

This is pseudocode. The breached-password checker must be designed to protect secrets; never log candidates, full hashes, or requests containing passwords. Changing a password requires verifying authorization, enforcing CSRF protection if cookie-based, and handling active sessions/tokens per policy.

## 8. MFA, passkeys, and limits of each layer

| Control | What risk does it reduce? | What does it not solve? |
| --- | --- | --- |
| **Unique passwords** | A leak at Service A does not directly supply the password for B. | Phishing, malware, weak-password guessing, or session hijacking. |
| **Password manager** | Generates/stores distinct passwords; reduces reuse and wrong-domain entry. | Compromised vault or password manager device. |
| **TOTP MFA** | A leaked password alone is usually insufficient to log in. | OTPs can be phished/relayed while valid. |
| **Push MFA** | Adds a device possession confirmation step. | MFA fatigue without intent verification and request limits. |
| **Passkeys/WebAuthn** | Reduces password reuse and phishing via origin/RP ID binding. | Compromised device/platform account, stolen post-login sessions, weak recovery. |
| **Session monitoring** | Detects/revokes some anomalous post-login activity. | Cannot guarantee catching every hijacked session; must pair with preventive controls. |

MFA must use appropriate independent factor categories. Two passwords, or a password plus a variation of itself, remain **the same knowledge factor**. Passkeys with user verification at the authenticator can deliver strong authentication; RPs must properly validate WebAuthn responses, challenges, origins, RP IDs, and UV policies.

Never treat MFA as an excuse to allow password reuse. MFA is an additional layer; unique passwords still limit blast radius when another service is breached and reduce the chance an attacker immediately obtains the first credential.

## 9. Special case: SSO and intentional shared authentication

**Single Sign-On (SSO)** allows users to authenticate once at an Identity Provider (IdP) and access multiple applications that trust the IdP. This is not password reuse in the sense of entering the same password across independent websites:

- In SSO, applications rely on verified **federation assertions** from the IdP; they do not necessarily receive or store the user's password.
- User credentials are managed centrally at the IdP with unified authentication, MFA, lockout, and identity lifecycle policies.
- SSO reduces the number of places users enter passwords, yet increases the criticality of the IdP: if the IdP account is compromised, many applications may be affected.

Consequently, the IdP needs strong protection: phishing-resistant passkeys/MFA where appropriate, session protection, key and device management, strict recovery workflows, login monitoring, and cross-application session revocation capability.

A system may also use **service accounts** or service-to-service secrets. These are not user passwords, yet also require separation by workload, environment, and least privilege. Avoid sharing the same API key or secret across development, staging, and production whenever possible; use secret managers, rotation, and revocation.

## 10. When password reuse or exposure is detected

Response should focus on **the scope of affected credentials and sessions**, not merely asking the user to change one password:

1. Identify potentially affected accounts and services; look for anomalous successful logins or credential stuffing indicators.
2. Force a password change on the affected service when exposure or reuse is substantiated; the new password must be unique and not on breached lists.
3. If the password was reused elsewhere, instruct users to change it on **each individual service** with separate credentials. One service cannot revoke passwords on another website.
4. Revoke exposed or unauthorized sessions, refresh tokens, API keys, or secondary credentials per incident scope.
5. Check for changes to recovery emails, passkeys, MFA, trusted devices, and IdP links.
6. Enable or enforce MFA/passkeys per policy; give priority protection to email and administrative accounts.
7. Notify via trusted channels and instruct users to beware of phishing impersonating incident notices.
8. Monitor anomalous logins after password changes; retain investigative logs without recording raw passwords/tokens.

**Do not force everyone to rotate passwords on an arbitrary schedule** merely because password reuse is a risk. Password changes help when there is evidence of exposure, weak/common passwords, or policy violations. Overly frequent forced changes drive users to pick predictable variations and keep reusing passwords.

## 11. Example: a leaked password leads to corporate email takeover

An employee uses the same password on an external forum and their corporate mailbox. The forum is breached and credentials leak. Attackers test the email/password pair on the corporate webmail portal. The mailbox is taken over, and attackers then use password reset functions on other applications.

### Impact chain

| Stage | Event | Required controls |
| --- | --- | --- |
| 1 | Forum leaks credentials. | User chooses unique passwords; breached-password checks at creation/change. |
| 2 | Credential stuffing against corporate email. | MFA/passkeys, anomalous login detection, multi-dimensional rate limiting. |
| 3 | Mailbox compromised. | Strong email protection, login alerts, session revocation, and recovery change controls. |
| 4 | Resetting other accounts via email. | Recovery checks, change notifications, additional verification for sensitive accounts. |
| 5 | Attacker registers passkeys/tokens or forwarding rules. | Alerts on sensitive actions, credential inventory, auditing, and revocation. |

### Design questions

**If email already has TOTP enabled, is password reuse still dangerous?** Yes. It still generates massive failed login traffic and can lead to phishing or MFA fatigue. If an attacker captures an OTP via phishing or compromises a recovery channel, the reused password becomes the first step in the attack chain. MFA lowers risk but does not make password reuse safe.

**If the user changes their email password, are the other applications automatically safe?** No. They must change passwords everywhere it was reused, and also inspect sessions, tokens, and recovery methods that attackers may have altered.

## 12. Pseudocode: detecting credential stuffing signals

The following snippet illustrates conceptual logic, not a production detection system:

~~~text
handleLogin(identifier, password, requestContext):
    signals = collectSignals(
        account = normalizeIdentifier(identifier),
        source = requestContext.networkSignals,
        device = requestContext.deviceSignals,
        recentAttempts = sharedAttemptStore
    )

    if abusePolicy.requiresThrottle(signals):
        recordEvent("login_throttled", safeMetadata(signals))
        return genericRetryResponse()

    account = findAccount(identifier)
    verifier = account.exists ? account.passwordVerifier : dummyVerifier()
    passwordOk = verifyWithApprovedKdf(verifier, password)

    if not account.exists or not passwordOk:
        sharedAttemptStore.recordFailure(signals)
        recordEvent("login_failed", safeMetadata(signals))
        return genericAuthenticationFailure()

    if account.disabled:
        recordEvent("login_denied", safeMetadata(signals))
        return genericAuthenticationFailure()

    if policy.requiresMfaOrPasskey(account, signals):
        return beginAdditionalVerification(account, signals)

    session = createFreshProtectedSession(account.id)
    sharedAttemptStore.recordSuccess(signals)
    recordEvent("login_succeeded", safeMetadata(signals))
    return issueSession(session)
~~~

Key points:

- Counters/signals must be coordinated across instances; if each server counts independently, attackers can distribute requests.
- `dummyVerifier` is a technique to narrow timing gaps for nonexistent accounts; it must be implemented alongside an appropriate KDF and resource policy.
- Never log plaintext passwords or send them to analytics systems.
- Never lock an account indefinitely based on a single counter; policy must balance abuse prevention with legitimate user availability.
- Create sessions only after all mandatory authentication steps pass; `MFA pending` must never be treated as a completed login.

## 13. Organizational checklist

- [ ] Every user account has a distinct password; secrets are never shared across staff, services, or environments.
- [ ] Users are supported with password managers, autofill, and long passwords/passphrases.
- [ ] Password variations based on website name, year, or predictable patterns are discouraged.
- [ ] Breached/common passwords are checked at creation and change in a privacy-preserving way.
- [ ] Servers store password verifiers using a dedicated KDF, unique salts, and evaluated parameters.
- [ ] Login endpoints enforce multi-dimensional rate limits, detect credential stuffing/password spraying, and return anti-enumeration responses.
- [ ] MFA/passkeys are deployed per risk level; admin and email accounts receive strong protection.
- [ ] SSO/IdP maintains strong authentication, session, recovery, and revocation policies because it centralizes access.
- [ ] Sessions/refresh tokens are protected, rotated, revoked, and monitored after login.
- [ ] Leaked-password incident playbooks cover changing reused credentials elsewhere, revoking sessions/tokens, and auditing account changes.
- [ ] Passwords, OTPs, reset tokens, cookies, and raw bearer tokens are never written to logs.

## 14. Self-check questions

**Question 1.** Why can password reuse turn a breach at a low-priority service into a corporate email takeover?

**Question 2.** How does credential stuffing differ from password spraying?

**Question 3.** Does Argon2id with a unique salt stop an attacker from testing an already-known password on another website?

**Question 4.** Why is appending the website name to the end of a base password not a good way to avoid reuse?

**Question 5.** Password managers reduce password reuse, yet introduce which new assets that must be protected?

**Question 6.** Why does SSO not mean users are reusing the same password across every application?

### Answer hints

1. Attackers try the leaked email/password pair on corporate email; if it matches, the inbox can serve as the reset channel for many other accounts.
2. Credential stuffing uses leaked credential pairs; password spraying tests a few common passwords across many accounts.
3. No. A KDF resists offline guessing against leaked verifiers; if attackers already know the password, they can submit it directly to another website.
4. Variation patterns can be inferred from the base password; each service needs a random, unique password.
5. The vault, master password/unlock key, trusted devices, and password manager recovery process.
6. In SSO, applications rely on federation assertions issued by the IdP; they do not necessarily receive or store the user's password.

## 15. Key takeaways

**Password reuse turns one exposed credential into a risk for many accounts.** Credential stuffing directly exploits this weakness; a good KDF, unique salts, and TLS cannot prevent an already-known plaintext password from being tried on another service. Sustainable risk reduction comes from using a random, unique password per account via a password manager or adopting passkeys where appropriate; combined with breached-password checks, phishing-resistant MFA, multi-dimensional rate limits, session/token protection, and secure recovery flows. When an incident occurs, credentials must be changed everywhere they were reused and potentially compromised sessions/tokens must be revoked.
