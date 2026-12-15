# Credential Stuffing Attacks

## 1. Identifying the Problem

**Credential stuffing** is the practice of using large numbers of **leaked identifier-and-password pairs** (typically from another service) to attempt logins on a target system. Attackers exploit the fact that users **reuse passwords** across multiple services. Unlike guessing an unknown password, each attempt in credential stuffing may already contain a victim's real password; the attacker's question is whether that password still works on the target system.

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, this topic places password hashing within its proper protective boundary: Argon2id, bcrypt, scrypt, and PBKDF2 help reduce the likelihood of recovering passwords from a **stolen hash database**; they **do not automatically block** an online login request when the attacker already knows the exact password the user is using. Therefore, password security must be designed simultaneously at the **hash storage**, **login verification**, and **account takeover prevention** layers.

After this lesson, the reader will be able to:

- Distinguish credential stuffing from brute force, password spraying, and offline hash cracking.
- Identify the assets, actors, entry points, and trust boundaries of the attack.
- Design multi-layered defenses for the login flow without causing unintended mass account lockouts.
- Propose detection signals, incident response procedures, and effectiveness verification criteria.

## 2. A Typical Scenario

Suppose a user has accounts on **Service A** and **Service B**, using the same password. After login data from A is exposed and the password is leaked or recovered, an attacker uses that email/password pair to try logging in to B. If the password still matches and B only requires a password, the attacker can log in legitimately even though B has never suffered a database breach.

```mermaid
flowchart LR
    L["Leaked email / password pair from Service A"]
    R["Automated login request to Service B"]
    V["B verifies password against stored hash"]
    M{"Does the password match?"}
    F["Failure: log and limit risk"]
    S["Correct password: proceed to MFA / risk checks"]
    T["Issue session only after all authentication steps complete"]

    L --> R --> V --> M
    M -- "No" --> F
    M -- "Yes" --> S --> T
```

The key point: `verify(password, storedHash)` may be completely accurate and the hashing algorithm still strong. The problem is that **the input secret is no longer secret to the attacker**. Raising Argon2id parameters, changing salts, or encrypting the database does not make an already-exposed password invalid.

### Distinguishing Easily Confused Threats

| Technique | What does the attacker have? | Primary testing method | Key defensive layer |
|---|---|---|---|
| **Credential stuffing** | Many username/password pairs from external sources | Testing known pairs through the **online** login interface | Blocking breached passwords, MFA/passkeys, rate limiting, and anomaly detection |
| **Online brute force** | May know the identifier, does not know the password | Trying many passwords against one or more accounts | Rate limiting, risk controls, MFA, appropriate password policy |
| **Password spraying** | A list of many accounts, a few common passwords | Trying the same password across many accounts, often spread over time | Cross-account pattern detection, blocking common passwords, MFA |
| **Offline hash cracking** | A copy of hashes/salts from stolen data | Testing guesses on the attacker's machine without sending logins | Properly configured Argon2id/scrypt/bcrypt/PBKDF2, independent salts, and data protection |

These techniques can be interconnected: an offline hash cracking incident at A can produce a password list to stuff into B. However, the **defensive surface and observable traces** at each stage are different.

## 3. Threat Model for the Authentication System

### Assets and Protection Goals

| Asset | Impact if compromised |
|---|---|
| User accounts and identities | Unauthorized login, impersonation, profile modification, or actions taken under the victim's identity |
| Sessions, refresh tokens, and trusted devices | Maintaining access after the initial login |
| Private data and functionality | Information disclosure, fraud, privilege changes, or unauthorized transactions |
| Login mechanism and hash verification infrastructure | Resource exhaustion, degraded availability for legitimate users |
| Logs and anti-abuse signals | Loss of ability to detect, investigate, or recover after an incident |

**Threat actor:** someone holding credential lists from leaked sources; may use automation, multiple networks, or multiple devices to distribute traffic. The actor does not need to have compromised the target system's database.

**Entry points:** password login pages or APIs, mobile app login endpoints, legacy authentication flows, or any other interface that accepts passwords. **Trust boundaries** lie between client-controlled external requests, anti-abuse controls, the authentication service, the hash store, and the session management system. Every path capable of issuing a session must enforce equivalent policies.

**Conditions increasing likelihood of success:** users reusing passwords; lack of additional factors; poorly controlled endpoints; IP-only rate limits; responses that disclose whether an account exists; unmonitored attack indicators.

### Sequence of Events

1. Credentials are exposed from another source; they may already be plaintext or recovered from weak hashes.
2. The attacker submits login attempts for many identifiers. Some attempts may route through different IP addresses.
3. The system verifies the password; cases where passwords were reused pass the password verification step.
4. Without additional authentication steps or risk checks, the system may issue a session/token to the attacker.
5. The attacker can read data, change email/recovery keys, create long-lived sessions, or perform transactions, depending on the compromised account's permissions.

This model emphasizes **account takeover (ATO)** as the objective, while abnormal login volume is merely one symptom. A distributed, low-rate attack can still cause significant harm.

## 4. Scenarios to Include in the Design

| Scenario | Notable indicator | Risk if defense has only one layer |
|---|---|---|
| One source tests many accounts | Many failed identifiers from the same IP/device/channel | Per-account limits miss broad scanning |
| One account tested from many sources | Many failures or unusual attempts targeting one identifier | Per-IP limits are evaded by distributed traffic |
| Many sources test slowly over a long period | Abnormal failure rates, identifier patterns, and risk sources over long windows | Short-window thresholds of a few seconds fail to detect |
| Correct password but login from an unusual context | Device, prior session, network location, or post-login behavior changes | Successful hash verification is mistaken for sufficient trust |
| Secondary interface or legacy API has a different policy | Same account but different attempt rates and MFA rules across endpoints | Attacker chooses the weakest login path |
| Sending many wrong passwords to exhaust CPU/RAM | Spike in concurrent Argon2id/scrypt/bcrypt verifications | The strong hash cost itself can be exploited for denial of service |

**Note on signals:** an IP may be a corporate NAT, mobile carrier network, or legitimate VPN; a device fingerprint can change or be spoofed. Neither an IP nor a device fingerprint should be treated as definitive identity, nor should an unfamiliar country or network automatically be treated as fraud.

## 5. Multi-Layered Defense: Prevent, Detect, Mitigate

### 5.1. Reduce the Value of Leaked Passwords

**Passkeys/WebAuthn** authenticate using keys bound to the website's origin, thereby eliminating or greatly reducing reliance on reused passwords. For systems that still require passwords, support strong **MFA**, preferring phishing-resistant factors for critical accounts. MFA is only effective when required and verified before issuing a full-privilege session; fallback paths, account recovery, and trusted devices must also be protected.

When users **register or change passwords**, check the new password against sets of known breached or overly common passwords using an appropriate privacy-preserving method/service. Never send or store raw passwords in logs, analytics systems, URLs, or untrusted services. Encourage unique passwords per service, password managers, and useful notifications when exposure risk is detected.

### 5.2. Control Login Attempts Before Calling Expensive Verify Functions

Apply **multi-dimensional rate limiting and anti-abuse controls**, such as:

- **By normalized account/identifier:** detect when a single user is targeted from multiple networks.
- **By IP/network range/traffic source:** detect sources testing large numbers of accounts; provide appropriate exceptions or thresholds for shared networks.
- **By device, session, and behavioral signals:** supplement detection signals without treating them as sole proof.
- **By total service resource budget:** limit concurrent hash verifications and queue depth to prevent RAM/CPU exhaustion.
- **Across multiple time windows:** short windows for rapid response and long windows to detect slow-and-low campaigns.

Counters must be shared appropriately across service instances and session-issuing endpoints. Identifier keys should be normalized consistently to avoid creating multiple counters for the same account, while minimizing unnecessary storage of raw identifiers in anti-abuse stores.

As risk rises, apply **bounded progressive delays**, **appropriate challenges**, **step-up MFA**, **temporary limits**, or additional checks. Thresholds should be tuned from real traffic metrics and the capacity of the hash verification layer; there is no universal number that fits every application.

**Avoid hard account lockouts after just a few wrong attempts**, because attackers can intentionally lock out large numbers of legitimate users' accounts. If temporary restrictions are applied, they must have an expiration, a secure recovery path, and a way to assist legitimate users. CAPTCHA alone is not a sufficiently reliable defensive layer and can impact accessibility.

### 5.3. Designing Responses and Authentication Steps

- Return failure messages that **do not distinguish non-existent accounts from wrong passwords** on public surfaces; also check response times and differences across endpoints to reduce account enumeration.
- Look up accounts and verify hashes using a reputable library. For non-existent accounts, consider verifying against a **dummy hash** of the same algorithm family/cost to reduce timing differences; still enforce volume limits because verification has a cost.
- Issue full sessions or tokens **only after** MFA policies, risk step-up, and account status checks all pass. Rotate the session identifier upon login and protect cookies/tokens according to application requirements.
- Protect password change, email change, trusted device registration, and account recovery flows: they can be abused to maintain access after bypassing the login step.

### 5.4. Password Hashing Remains Mandatory

Anti-credential-stuffing controls **do not replace** secure password storage. If the system's own database is stolen, a password hashing algorithm with independent per-password salts and calibrated cost increases the attacker's **offline** guessing cost.

| Algorithm | Role in the system | Operational notes |
|---|---|---|
| **Argon2id** | Preferred choice when supported by the system and libraries | Calibrate memory cost, time cost, and parallelism to infrastructure; test resources during peak login load |
| **scrypt** | Memory-hard KDF suitable when Argon2id is unavailable | Choose sufficiently strong parameters; monitor RAM/CPU and per-verification cost |
| **bcrypt** | Widely used algorithm in existing systems | Choose a sufficiently strong work factor; pay attention to input length limits and library handling conventions |
| **PBKDF2** | Often used when specific compatibility/compliance requirements must be met | Needs an appropriate iteration count and evaluation against memory-hard KDFs |

Salts must be random and unique per password; modern libraries typically generate and store the salt and parameters inside the hash string. A **pepper** stored outside the database can be considered if the threat model warrants it, though managing, scoping access to, and rotating the pepper adds complexity. **Do not** use bare SHA-256/MD5, decryptable encryption, or a shared salt in place of dedicated password hashing.

**Hash upgrades:** after a successful login and completion of all authentication requirements, if the old hash uses a weak algorithm or parameters, compute a new hash from the just-verified password and update safely. For accounts that have not logged in for a long time, plan for a password change when they return. Migrating hashes **does not stop credential stuffing** from already-leaked real password pairs; if password exposure is suspected, require a new password or move to phishing-resistant authentication.

## 6. Reference Login Flow

Pseudocode illustrating where control layers sit, independent of any specific language or anti-bot vendor:

```text
signIn(identifier, password, requestContext):
    accountKey = normalizeIdentifier(identifier)

    # Early checks to protect password verification resources.
    gate = antiAbuse.preCheck(accountKey, requestContext)
    if gate.requiresChallenge and not challengePassed(requestContext):
        return challengeResponse()
    if gate.denied:
        audit("login_denied_by_risk", accountKey, requestContext)
        return genericLoginFailure()

    account = users.findByNormalizedIdentifier(accountKey)
    hashToVerify = account?.passwordHash ?? configuredDummyHash
    passwordMatches = passwordHasher.verify(password, hashToVerify)

    antiAbuse.recordAttempt(accountKey, requestContext, passwordMatches)
    if account is null or not passwordMatches or not account.isEligible:
        audit("login_failed", accountKey, requestContext)
        return genericLoginFailure()

    risk = antiAbuse.evaluateAfterPassword(account, requestContext)
    if risk.denied:
        audit("login_risk_denied", accountKey, requestContext)
        return genericLoginFailure()
    if risk.requiresAdditionalFactor:
        if not verifyRequiredFactor(account, requestContext):
            return additionalFactorPendingOrFailed()

    if passwordHasher.needsUpgrade(account.passwordHash):
        users.replacePasswordHashSafely(
            account.id, account.passwordHash, passwordHasher.hash(password)
        )

    session = sessions.issueAfterCompletedAuthentication(account, requestContext)
    audit("login_succeeded", accountKey, requestContext)
    return session
```

This is a **logic diagram**, not complete production code: a real system must safely handle exceptions, timeouts, distributed counters, concurrent retries, challenge and MFA protections, account status policies, cookies/tokens, and observability. The audit logging function should only receive **identifiers protected under data policy** and necessary metadata; never log `password`, MFA codes, session tokens, or credential strings.

Two operational constraints must be tested explicitly: (1) concurrent verifications must fit within the RAM/CPU budget of the KDF parameters; (2) early blocking, dummy hashes, and generic responses must not create an avenue for attackers to determine account existence via HTTP status codes, response sizes, or easily distinguishable latency.

## 7. Observability and Detection

No single metric proves credential stuffing. Signals before login, authentication outcomes, and post-login activity must be combined:

| Signal | Suggested interpretation | What to check to avoid false alarms |
|---|---|---|
| Spike in failure count or failure rate by source and account set | Possible bulk credential testing | App deployment bugs, identity system outages, users forgetting passwords |
| Many accounts from one source or one account from many sources | Distributed or broad-scanning pattern | Corporate NATs, legitimate proxies, mobile network changes |
| Low success rate across a large set but notable number of ATOs | Likely credential stuffing: even very few successes cause damage | Scheduled legitimate login campaigns, permitted bot traffic |
| Success after suspicious failure streaks; unusual login context | Raise priority for session risk evaluation | Travel, new device, carrier change |
| Immediate post-login changes to email, MFA, password, or unusual data access | Possible post-takeover activity | User-confirmed recovery or device-change activity |
| Surge in KDF CPU/RAM and login latency | Risk of password verification overload | Legitimate traffic spike or hash cost configuration change |

Observe across **multiple time windows** and track **absolute counts, ratios, and user impact**. Useful operational metrics include: confirmed ATO detection probability, time to detect/contain, false challenge rate on legitimate users, legitimate login success rate, percentage of sessions stepped up, rate-limit trigger count, and hash-layer resource cost. Do not optimize a single metric like block rate while ignoring a drop in legitimate login success.

**Minimum log fields:** timestamp, endpoint, challenge and MFA outcome/status, risk reason code, controlled internal identifier, necessary source signals, request/correlation ID, and policy version. Maintain appropriate retention periods, access controls, and deletion procedures; avoid putting credentials and tokens into observability systems.

## 8. Handling a Detected Credential Stuffing Campaign

1. **Verify signals:** correlate login failures, sources, affected accounts, and post-success behavior; rule out deployment bugs or widespread outages.
2. **Shed load and narrow surface:** tune anti-abuse controls across corresponding layers and endpoints; prefer temporary, reversible measures and measure impact on real users.
3. **Protect accounts showing takeover signs:** require additional MFA or a secure password reset; revoke suspicious sessions/refresh tokens, and review trusted devices and sensitive data changes.
4. **Contact users via trusted channels:** communicate concrete actions without including passwords or sensitive links; assist recovery without creating new takeover avenues.
5. **Investigate and improve:** assess credential leak sources, suspicious successful logins, overlooked endpoints, detection latency, and false-positive blocks; update thresholds and monitoring based on evidence.

If a user's password was exposed on **another service**, changing the salt or raising the hash cost in your own system **does not revoke** that password. The direct action is to **replace the password with a new, unique password**, move to passkeys/MFA, inspect issued sessions, and patch weaknesses in the authentication flow.

## 9. Architecture Review Example

An application has a `POST /login` flow, uses Argon2id with per-record salts, but only enforces a rate limit of **10 attempts per minute per IP**. The application has no MFA and still allows an older mobile app to call a separate legacy login endpoint.

**Assessment:** the hash store has solid protection against offline guessing, yet the system remains vulnerable to credential stuffing distributed across many IPs. A single account tested from different sources may never trip any threshold. The legacy endpoint can become a bypass around new login policies.

**Improved design:** unify policy enforcement across endpoints; add per-account and aggregate traffic limits along with time-distributed signals; bound the Argon2id verification budget; support passkeys/MFA and enforce step-up in risky contexts; monitor suspicious successes alongside post-login actions. Test with controlled simulations including legitimate users behind NAT, one account targeted by many sources, low-and-slow campaigns, and traffic spikes.

Here **10 attempts per minute** is only an illustrative assumption, **not a recommended standard threshold**. Analysis must be based on actual traffic, product requirements, load capacity, and ATO risk for each service.

## 10. System Completion Criteria

A design can be considered to cover this threat model when verifiable evidence exists for the following:

- Every password-based session-issuing path passes through equivalent anti-abuse controls and additional-factor policies.
- Multi-dimensional protections exist (identifier, source, time, and KDF budget); distributed and slow-rate traffic can still be detected.
- Account existence is not predictably leaked via error messages or response differences; logs contain no passwords, tokens, or OTPs.
- Lockouts/challenges/step-up are measured for both ATO effectiveness and impact on legitimate users; secure recovery paths exist.
- Password storage uses a dedicated KDF, per-record salts, and parameters benchmarked on production-like infrastructure; a hash upgrade process is in place.
- Alerts exist for anomalous logins, failed additional verification, and sensitive post-login actions, paired with session revocation and affected-user support workflows.

**Conclusion:** strong password hashing handles a crucial part of the threat model—resisting guessing from exposed hash data. Credential stuffing goes through the **online login interface using already-known passwords**, so defense requires linking password quality, anti-automation, MFA/passkeys, behavioral monitoring, and session management. Only by treating this entire chain as a single system can practical account takeover risk be reduced.
