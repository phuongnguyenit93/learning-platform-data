# Brute force — Defending against password guessing attacks

> **Chapter:** Credential guessing defense  
> **Topic:** Brute force  
> **Scope:** Security Authentication Fundamentals — understand how attackers test multiple credential values, distinguish between online and offline attacks, design login controls, store passwords securely, detect anomalies, and respond when credentials are exposed.

## Learning Objectives

After this lesson, you can:

1. Explain brute force and distinguish brute force, dictionary attack, password spraying, and credential stuffing.
2. Analyze the difference between online password guessing against a live service and offline password hash cracking.
3. Evaluate the impact of password length, randomness, password reuse, and attempt rate.
4. Design rate limiting, progressive delay, and account protection without enabling denial of service.
5. Choose how to store passwords using dedicated password hashing, appropriate salt, and pepper.
6. Combine MFA, passkeys, breached-password screening, and secure recovery.
7. Build detection for distributed password guessing, password spraying, and suspicious login successes.
8. Design incident response when brute force is detected or when a password database is exposed.
9. Test the effectiveness of protections, recoverability, and login availability.

## 1. What is brute force?

A **brute force attack** is a method of trying multiple credential values until finding a value accepted by the system. For password-based login, an attacker submits multiple password candidates for one or more accounts, relying on the possibility that a password is sufficiently weak or guessable.

Example: A login endpoint allows unlimited password attempts. An attacker automatically submits many password candidates for an account. If one candidate matches the real password and there are no additional controls, the attacker can sign in.

Brute force exploits one or more weaknesses:

- Passwords that are short, common, or guessable from personal information;
- An endpoint that allows too many attempts;
- Lack of throttling or multi-dimensional controls;
- Lack of MFA or phishing-resistant methods;
- Password hashes that are fast to compute if the database is stolen;
- Recovery or password reset flows that are weaker than primary login;
- Detection that inspects only a single IP and therefore misses distributed attacks.

Brute force does not always try every possible character sequence. In practice, attackers often combine dictionaries, common patterns, mutations, public information, and automation to reduce the number of attempts needed.

## 2. Distinguishing credential guessing attack types

The terms are often used interchangeably, but they describe different attack methods.

| Attack type | How it works | Common indicators |
| --- | --- | --- |
| **Brute force** | Tries many password candidates against one account or a group of accounts | Many attempts on the same account or following a guessing strategy |
| **Dictionary attack** | Tries lists of words, phrases, common passwords, and mutations | Candidates concentrated on common passwords |
| **Password spraying** | Tries a small number of common passwords across very many accounts | One password or pattern targeting many subjects |
| **Credential stuffing** | Uses username/password pairs leaked from other services | Many pre-existing credential pairs, often from distributed attempt sources |
| **Offline password cracking** | Tests candidates directly against stolen password hashes | Does not need to call the service's login endpoint |

**Key distinction:** Credential stuffing uses known or leaked credentials; brute force/dictionary attacks attempt to guess passwords. Password spraying is a strategy of trying few passwords across many accounts to evade per-account lockout thresholds.

Attack types can be combined. An attacker may use spraying to find weak accounts, then use targeted brute force or credential stuffing to expand access.

## 3. Online brute force vs. offline cracking

These two models require different layers of defense.

### Online brute force

The attacker sends requests to a live service:

- Website login form;
- Authentication API;
- VPN or remote access gateway;
- SSH or administrative service;
- OIDC/identity provider login;
- Recovery/password reset endpoint.

The service can observe requests and apply rate limits, throttling, risk evaluation, MFA, contextual CAPTCHA, and account protection.

### Offline password cracking

The attacker obtains password hashes from a database backup, SQL injection, compromised server, insider misuse, or exposed snapshot. They test password candidates on their own hardware and compare hash outputs without calling the login service.

In this situation:

- Rate limits at the login endpoint have no effect;
- CAPTCHA has no effect;
- Account lockout has no effect;
- MFA does not make password hashes harder to crack;
- The quality of password hashing, salt, pepper, and password strength determines cracking resistance.

| Control | Online brute force | Offline cracking |
| --- | --- | --- |
| Rate limit/throttling | Directly effective | No |
| Account protection | Directly effective | No |
| CAPTCHA/risk challenge | Can raise attack cost | No |
| MFA/passkey | Prevents a password alone from being enough to log in | Does not protect stolen hashes from cracking |
| Appropriate Argon2id/scrypt/bcrypt/PBKDF2 | Does not directly limit requests | Primary protection layer for hashes |
| Unique per-password salt | Does not directly limit requests | Prevents rainbow tables and sharing hash work across accounts |
| Separately protected pepper | Does not directly limit requests | Can make hashes harder to exploit when only the DB is exposed |

Complete defense must address both models. Online rate limits cannot substitute for secure password storage.

## 4. Why are weak passwords easy to guess?

Resistance to guessing depends on length, unpredictability, and how users create/store passwords.

If a password is generated randomly from an alphabet of N characters and has length L characters, the possible search space is:

\[
N^L
\]

This formula only reflects passwords truly chosen uniformly at random from that character set. Human-chosen passwords often contain structure, familiar words, keyboard patterns, birth years, or common substitutions. Strength should not be evaluated solely by how many character classes appear.

A long passphrase made of several unrelated words can be easier to remember and harder to guess than a short password with uppercase, lowercase, digits, and symbols following a familiar pattern.

### Easily guessable passwords

- Default passwords or shared passwords;
- Service name + current year;
- User's name, company name, or public information;
- Keyboard walks or common digit sequences;
- A single password reused across multiple services;
- Short passwords with predictable mutation rules.

### User guidance

- Use a password manager to generate and store unique passwords;
- Prefer long, unpredictable passphrases and do not reuse them;
- Do not use personal information or common password patterns;
- Enable MFA/passkeys when supported by the service;
- Do not share passwords via chat/email;
- Change passwords when there is evidence of exposure or compromise, rather than forcing arbitrary periodic rotation without cause.

## 5. Rate limiting and throttling for login

For online brute force, the service must limit attempt rates. An IP-only limiter is usually insufficient because attackers can distribute requests across many sources; an account-only limiter can be abused to lock out a victim's account.

### Combining multiple dimensions

- **Per account:** limit attempts against a single subject within a time window;
- **Per IP/network:** limit sources sending excessive requests;
- **Per device/session:** identify a repeated client or device;
- **Per tenant/application:** detect a targeted tenant or client;
- **Global/service:** protect the capacity of the entire authentication service;
- **Risk-based:** adjust controls based on request behavior and trust level.

Do not use an unverified username as the sole rate-limit key. Normalize the account identifier using the same rules the system uses for lookup, while avoiding differences that can be exploited for enumeration.

### Progressive delay

Instead of locking permanently immediately after a number of failures, the system can progressively increase delay or require additional verification steps:

1. A few failures: record and apply baseline limits;
2. Repeated failures: increase delay or require a risk challenge;
3. Suspicious pattern: restrict the source, require MFA, or require additional verification;
4. Clear takeover signal: temporarily restrict the login flow and escalate to an incident workflow.

Delay durations, counting windows, and thresholds must be tuned to real traffic. Do not reveal exact internal protection thresholds to attackers via public messages.

### Illustrative policy pseudocode

`````````
evaluateLoginAttempt(accountRef, source, device):
    accountRate = accountLimiter.check(accountRef)
    sourceRate = sourceLimiter.check(source.network)
    deviceRate = deviceLimiter.check(device.reference)
    globalRate = serviceLimiter.check()

    risk = assessLoginRisk(accountRef, source, device)

    if globalRate.exceeded:
        return SERVICE_THROTTLED
    if accountRate.exceeded or sourceRate.exceeded or deviceRate.exceeded:
        return APPLY_PROGRESSIVE_DELAY
    if risk.requiresAdditionalProof:
        return REQUIRE_ADAPTIVE_CHALLENGE
    return CONTINUE_TO_CREDENTIAL_VERIFICATION
`````````

This is conceptual pseudocode. Limiters must operate consistently across multiple instances, handle concurrent requests, and avoid making the authentication service fragile against a cache that can lose state.

## 6. Account lockout and denial-of-service risk

Locking an account after multiple login failures can slow down brute force, but it also creates an opportunity for an attacker to intentionally lock other users' accounts.

If knowing only the username is enough to increment the failure counter, an attacker can submit multiple wrong passwords to prevent the victim from logging in. This is a form of denial of service.

### Balanced design

- Prefer throttling and progressive delay before permanent lockout;
- Use multiple signals rather than a single per-account counter;
- Rate-limit per account without letting an arbitrary source lock an account indefinitely;
- Maintain a secure unlock/recovery process that does not rely on weak email checks;
- Keep public messages consistent to avoid account enumeration;
- Monitor unusual lockouts and the sources causing them;
- For privileged accounts, stricter policies may apply, but controlled break-glass access must exist.

An attacker can distribute requests, rotate IPs, or try once across many accounts. Account-only lockout misses spraying; IP-only lockout can affect legitimate users behind NAT. Combine rate limiting, MFA, risk detection, password storage, and monitoring.

## 7. CAPTCHA and adaptive challenges

CAPTCHA can raise the cost of automation, but it is not a standalone defense against brute force.

Limitations:

- Can be solved by external solver services or automated models;
- Reduces accessibility for some users;
- Creates friction for legitimate users;
- Does not protect stolen password hashes;
- Does not stop an attacker who already has valid credentials or a hijacked session.

Challenges can be required when signs of automation or elevated risk appear, rather than shown to every user. Challenges must have an expiry, be bound to the login transaction, and be verified server-side. Never accept a browser-submitted flag claiming CAPTCHA was completed.

For users unable to complete a CAPTCHA, provide an accessible alternative that still satisfies the risk policy.

## 8. MFA and passkeys reduce the impact of password guessing

MFA adds a layer of protection if a password is guessed or leaked. However, its effectiveness depends on the method and how recovery works.

| Method | Role when a password is guessed | Limitations |
| --- | --- | --- |
| **Passkey/WebAuthn** | Requires cryptographic proof from an authenticator bound to RP/origin | Requires credential lifecycle and recovery management |
| **Security key** | Protects via possession and user verification per policy | Can be lost; requires backup keys |
| **TOTP** | Adds another factor beyond password | Codes can be phished/relayed |
| **Push approval** | Adds confirmation on a device | Risk of MFA fatigue if prompts repeat |
| **SMS OTP** | Raises the bar compared to password alone | SIM swap, port-out, phishing, and forwarding |

For sensitive accounts, prefer phishing-resistant methods. MFA does not make password hashes safer if the database is exposed; it primarily reduces the likelihood that a guessed password can be used to sign in.

### Passkeys and passwordless

If a system moves to passkeys/passwordless for a login flow, password brute force may no longer be the primary attack vector on that flow. Nevertheless, it is still necessary to protect credential registration, account recovery, password fallback, sessions/tokens, device enrollment, and federation.

A weak password fallback can become a bypass path around passkeys.

## 9. Storing passwords to resist offline cracking

Do not store passwords in plaintext or reversible encryption merely for verification convenience. The server must store a **password hash** generated by a dedicated password hashing function.

### Required properties

- Slow hash function with configurable cost;
- Random salt, unique per password;
- Ability to increase cost over time as hardware becomes faster;
- Storage format containing algorithm and parameters to support upgrades;
- A mechanism to check and rehash when a user logs in successfully.

### Algorithm selection

| Algorithm | Characteristics | Usage guidance |
| --- | --- | --- |
| **Argon2id** | Memory-hard, combines protection against certain side-channel attacks and GPU cracking | Preferred choice when supported by the platform |
| **scrypt** | Memory-hard, configurable memory cost | Suitable choice when Argon2id is unavailable |
| **bcrypt** | Slow password hash, configurable cost factor | Suitable for legacy systems or standardized platforms |
| **PBKDF2** | Iterated key derivation function with configurable iteration count | May be needed for compatibility or specific compliance requirements |
| **Standalone SHA-256/SHA-1** | Fast hash function, not designed for password storage | Do not use standalone for password storage |

Cost parameters must be benchmarked on real infrastructure, balancing cracking resistance against latency and CPU/memory exhaustion risks. Do not copy old parameters without re-evaluating.

### Salt

A salt is a random value unique to each password hash. A salt does not need to be secret. It prevents attackers from using a single precomputed table for all accounts and ensures two users with the same password still have different hashes.

### Pepper

A pepper is an additional secret kept separate from the password database, for example in a secret manager or HSM. If using a pepper:

- Do not store the pepper in the same database as the hashes;
- Maintain a rotation and versioning process;
- Restrict which services may access it;
- Have a recovery plan if the secret is lost;
- Evaluate the impact on login if the pepper service is unavailable.

Pepper is an additional defense layer; it does not replace salt, dedicated password hashing, or database protection.

### Example storage format

`````````text
$argon2id$v=19$m=...,t=...,p=...$<salt>$<derived-hash>
`````````

This is an illustrative format, not recommended parameters. Standard libraries usually manage encoding, salt, and parameters inside the hash string; do not hand-assemble or roll your own cryptographic algorithms.

## 10. Password policies that reduce guessability

Policies should help users create strong, unique passwords rather than merely forcing multiple character types in predictable patterns.

### Good practices

- Allow sufficiently long passwords/passphrases;
- Accept spaces and memorable phrases;
- Block common, default, or known-breached passwords;
- Do not impose mechanical character-substitution rules without reason;
- Do not force arbitrary periodic rotation when there is no sign of compromise;
- Allow pasting and password manager usage;
- Do not silently truncate passwords;
- Set a sufficiently large maximum length limit to prevent DoS from overly long passwords;
- Normalize Unicode under a consistent policy before verification;
- Notify users when a new password appears in a breach list.

### Breached-password screening

When a user creates or changes a password, the service can check the password candidate against lists of common/breached passwords. The check must protect the password from being sent to third parties in plaintext. Privacy-preserving lookup mechanisms or an internally managed list can be used.

Do not write password candidates to logs or analytics during screening.

## 11. Protecting login endpoints and response information

Brute force often exploits login endpoints and differences in responses.

### Endpoint controls

- Server/gateway rate limiting and progressive delay;
- Request flood protection and payload size limits;
- Mandatory TLS for credentials;
- CSRF protection appropriate to browser session architecture;
- Content-type validation and safe input parsing;
- Never allow upstream errors to bypass password verification;
- Do not create a session before all required steps complete;
- Regenerate session ID after login;
- Do not place credentials or tokens in URLs.

### Avoiding account enumeration

Login failure messages should be consistent across nonexistent accounts, wrong passwords, and restricted account states, where appropriate. Avoid returning overly detailed information to unauthenticated callers.

Beyond messages, pay attention to processing time differences, HTTP status codes, response sizes, redirect paths, and challenges appearing only for existing accounts. Branches do not strictly have to take identical time, but easily exploitable and measurable side channels must be avoided.

## 12. Password reset and recovery must also resist brute force

Attackers can bypass the login endpoint and attack email/phone verification OTPs, recovery codes, password reset tokens, helpdesk verification, or account-existence lookup endpoints.

### Reset tokens

- Generated with a CSPRNG with sufficient entropy;
- Stored as a suitable server-side verifier/hash;
- Bound to account, purpose, and transaction;
- Short expiry per policy;
- Single-use and consumed atomically;
- Keep secrets out of referrers or analytics;
- After reset, revoke sessions/tokens per policy;
- Notify via previously registered channels.

### OTP/recovery codes

- Do not allow unlimited attempts;
- Rate-limit per account and per transaction;
- Enforce expiration and single-use;
- Do not log codes;
- Control resends to prevent spam;
- Do not let recovery become a weaker bypass around MFA/passkeys.

## 13. Detecting brute force and distributed attacks

Detection must observe multiple dimensions, not just count requests from a single IP.

### Key signals

- Many login failures on the same subject;
- One source/network trying many subjects;
- Many sources trying a single subject within a short window;
- Failure rate spiking sharply above baseline;
- Many requests sharing the same client fingerprint or user-agent pattern;
- Failures concentrated on privileged accounts;
- A login success occurring after an unusual failure sequence;
- Login success from a new device/network following a guessing pattern;
- Password reset or MFA factor change immediately after login success.

### Distinguishing patterns

| Pattern | Detection hint |
| --- | --- |
| Brute force targeting one account | High failure count on a subject within a time window |
| Spraying | One source or campaign targeting many subjects with few attempts per subject |
| Credential stuffing | Many subjects and sources, credential reuse patterns; interspersed successes |
| Distributed brute force | One subject probed from many different networks/devices |
| Offline cracking | Cannot be detected via login audits; requires monitoring access to databases, backups, and secret stores |

### Illustrative SQL: one source targeting many accounts

`````````sql
SELECT
    source_network,
    COUNT(*) AS failed_attempts,
    COUNT(DISTINCT subject_ref) AS targeted_accounts
FROM auth_audit
WHERE event_name = 'auth.login.failed'
  AND occurred_at >= CURRENT_TIMESTAMP - INTERVAL '10 minutes'
GROUP BY source_network
HAVING COUNT(*) >= 50
   AND COUNT(DISTINCT subject_ref) >= 20;
`````````

### Illustrative SQL: one account probed from many sources

`````````sql
SELECT
    subject_ref,
    COUNT(*) AS failed_attempts,
    COUNT(DISTINCT source_network) AS source_count
FROM auth_audit
WHERE event_name = 'auth.login.failed'
  AND occurred_at >= CURRENT_TIMESTAMP - INTERVAL '15 minutes'
GROUP BY subject_ref
HAVING COUNT(*) >= 20
   AND COUNT(DISTINCT source_network) >= 8;
`````````

The SQL only illustrates how to group data. Interval syntax, window functions, and column names depend on the database engine. Thresholds like 50/20 and 20/8 are not universal standards; they must be tuned to traffic, NAT, VPNs, mobile networks, and normal behavior.

## 14. Responding when brute force is detected

An alert does not mean an account has been compromised. Verify scope and apply proportionate measures.

1. Identify targeted accounts/tenants/clients and the time window.
2. Analyze failure patterns by subject, source, device, and user agent.
3. Check whether any login successes occurred in between.
4. Correlate login successes with session creation and post-login activity.
5. If signs of compromise exist, revoke associated sessions and refresh tokens.
6. Require password changes through a secure channel if passwords may have been exposed.
7. Review and revoke unusually added credentials/factors.
8. Strengthen protection for targeted accounts/tenants.
9. If database hash exposure is suspected, treat it as a credential store incident: isolate the source, investigate access, evaluate hash parameters, and prepare reset/rehash.
10. Monitor for recurrence and document decisions/impact.

Avoid locking large numbers of accounts solely for sharing an IP if it could be NAT. Do not force everyone to rotate passwords without first determining scope. Do not send temporary passwords or recovery codes over unprotected channels. Do not delete logs before preserving evidence. Do not rely solely on IP blocking if the campaign is already distributed across many sources.

## 15. When a password database is exposed

This is an offline cracking scenario. Rate limits, CAPTCHA, and account lockout do not protect hashes that have already been copied.

### Priority steps

1. Stop further access to the affected database, backup, or snapshot.
2. Determine what data was exposed: plaintext, hashes, salts, pepper references, reset tokens, or sessions.
3. Identify the algorithm, parameters, and version of password hashes.
4. Check whether the pepper was exposed alongside the database.
5. Identify privileged accounts and accounts with weak/reused passwords.
6. Revoke sessions/refresh tokens if there is takeover risk.
7. Require password resets based on risk and affected scope.
8. When users sign in with new passwords, store hashes using current parameters.
9. If old hashes are weak, rehash after successful password verification or mandate resets based on risk.
10. Notify users, monitor for credential reuse, and investigate the root cause of database access.

If attackers already have old hashes, changing salts in the database does not invalidate the copies attackers took. Passwords must be changed or users required to establish new credentials, while also upgrading algorithms/parameters and securing the data source.

## 16. Passwordless and reducing the brute force surface

Passkeys/WebAuthn replace sending a shared-secret password with a cryptographic proof bound to the RP/origin. This eliminates password guessing from pure passkey flows and reduces credential phishing risk.

However, the system must still protect any remaining password fallback, recovery and helpdesk flows, new passkey registration, recovery channel changes, sessions/tokens, federation, and other API keys/service credentials.

An application with passkeys that still allows weak email-based resets can still be taken over through recovery. Audit every entry path into an account, not only the primary login screen.

## 17. Threat model: easily overlooked areas

| Risk | How it occurs | Control |
| --- | --- | --- |
| **Distributed guessing** | Splitting requests across many IPs/devices | Multi-dimensional rate limits, correlation, and risk scoring |
| **Account lockout DoS** | Attacker intentionally increments a victim's failure counter | Progressive delay, secure unlock, avoid easily triggered hard lockouts |
| **Username enumeration** | Responses reveal whether an account exists | Consistent messages/statuses/timing |
| **Offline cracking** | Password hashes are stolen | Appropriate Argon2id/scrypt/bcrypt/PBKDF2, salt, pepper, DB protection |
| **Password reuse** | Password guessed or obtained from another service | Password manager, breached-password screening, MFA |
| **MFA bypass** | Correct password but weak factor or weak recovery | Phishing-resistant MFA and recovery policy |
| **CAPTCHA bypass** | Automation solves challenges via external services | Secondary layer only, combined with throttling and risk |
| **Reset endpoint brute force** | Guessing OTPs or reset tokens | Entropy, expiry, rate limits, single-use |
| **Timing side channel** | Response differences expose account or status | Normalize responses and measure timing |
| **Credential store exfiltration** | Unauthorized reading of DB/backups | Least privilege, encryption, monitoring, secret separation |
| **Hash parameter downgrade** | System writes new passwords with weak cost | Central policy, hash metadata validation, and migration |
| **Recovery abuse** | Attacker uses helpdesk/email to swap factors | Re-verification, dual control, notification |

## 18. Design scenario: employee portal under password guessing

An employee portal uses password login and TOTP MFA. Over 15 minutes, the system receives thousands of login failures. Some accounts show login successes from new networks. Operations only configured account lockout after five wrong attempts.

### Problems in the initial design

1. Attackers can lock accounts by sending five wrong passwords for each employee.
2. Rate limiting is IP-only, so distributed requests evade the limit.
3. Login failures return different errors for nonexistent accounts vs. wrong passwords.
4. Some passwords are stored using standalone SHA-256.
5. Login successes after failure sequences do not trigger risk review.
6. Password resets only require an SMS OTP to the current phone number.

### Redesign

1. Apply multi-dimensional rate limiting per account, source, device, tenant, and global service.
2. Use progressive delay/adaptive challenges; do not let external sources lock accounts indefinitely.
3. Normalize login responses to reduce account enumeration.
4. Migrate password storage to Argon2id or an appropriate password hashing function, with unique per-password salts and a pepper if safely manageable.
5. Rehash after successful login or require resets for weak hashes based on risk.
6. Enable breached-password screening on password creation/change and encourage password managers.
7. Require MFA; prefer passkeys/security keys for privileged accounts and sensitive actions.
8. Correlate failures, successes, devices, recovery, and session events in detection.
9. On suspicious login successes, assess risk, step-up, or block the session; revoke if evidence of compromise exists.
10. Protect reset/recovery with high-entropy tokens, expiry, single-use, and re-verification.

### Expected outcomes

- A single source cannot easily lock out large numbers of accounts;
- Distributed attacks are still detected across multiple dimensions;
- Exposed password hashes are significantly harder to crack;
- Unusual login successes are investigated before sensitive privileges are granted;
- Recovery does not become a bypass around MFA;
- Audit data is sufficient to reconstruct the attack chain.

## 19. Acceptance test suite

| Case | How to test | Expected result |
| --- | --- | --- |
| **Repeated attempts on one account** | Send multiple wrong passwords to the same account | Throttling/progressive delay is applied |
| **One IP targeting many accounts** | Simulate spraying from one source | Detection by source and subject |
| **One account from many sources** | Simulate distributed guessing | Detection by subject and network diversity |
| **Account lockout DoS** | Send failures against a victim account | Not locked indefinitely solely by external sources |
| **Account enumeration** | Compare responses for existing/nonexistent usernames | Status not leaked through obvious messages/statuses |
| **Rate limit bypass** | Split requests across multiple instances/sources | Multi-dimensional limits still hold |
| **Global service flood** | Increase concurrent requests across many accounts | Capacity is protected; service still serves valid requests |
| **MFA absent** | Correct password on an account requiring MFA | No session created before MFA passes |
| **MFA fatigue** | Send repeated challenges | Rate limit, alert, and user context |
| **Passkey path** | Sign in with a valid passkey | No password required under passwordless policy |
| **Weak fallback** | Try single-factor email/SMS recovery on high-risk account | Does not bypass assurance policy |
| **Reset token guessing** | Submit wrong token/OTP multiple times | Rate limit, expiry, and per-transaction block |
| **Reset token replay** | Reuse an already-consumed token | Rejected |
| **Password hash algorithm** | Inspect newly stored hashes | Uses approved password hashing algorithm and proper parameters |
| **Unique salt** | Create the same password for two accounts | Different hashes due to unique salts |
| **Pepper isolation** | Check DB and secret store read permissions | DB reader cannot retrieve the pepper on its own |
| **Hash migration** | Successfully log in with a legacy hash | Rehashed per policy or reset required |
| **Password length** | Use a valid long passphrase | Not silently truncated |
| **Unicode normalization** | Register and verify Unicode passwords | Consistent processing rules |
| **Password logging** | Inspect application/APM/audit logs | No raw passwords or candidates |
| **Timing enumeration** | Compare existing/nonexistent account branches | No pronounced timing side channel |
| **Success after failures** | Trigger a login success after an unusual pattern | Risk alert and session review |
| **Session fixation** | Keep a session ID prior to login | Session ID is regenerated |
| **Revoked session** | Use a session after incident response revocation | Rejected within SLA |
| **Offline breach drill** | Simulate password hash exposure in a test environment | Triggers database incident and credential reset workflow |

Testing must cover login endpoints, MFA, recovery, password storage, session services, and the audit pipeline. Proving rate limiting works on a single IP is not enough to conclude brute force defense is effective.

## 20. Audit and operational metrics

Login audits must record structured events to detect brute force and investigate without exposing passwords.

| Event | Suggested fields |
| --- | --- |
| auth.login.started | Interaction ID, subject reference, client, source context |
| auth.login.failed | Reason code, subject reference, source/device reference |
| auth.login.succeeded | Subject, method, device, session reference |
| auth.rate_limited | Dimension, policy version, reason code |
| auth.challenge.required | Challenge type, action/context reference |
| auth.mfa.failed/succeeded | Factor reference, outcome, transaction reference |
| auth.password.changed/reset | Subject, actor, recovery transaction, result |
| auth.account.throttled/locked | Policy, duration, trigger reference |
| auth.session.revoked | Session reference, reason, actor |
| auth.password_hash.migrated | Algorithm/version/parameter profile, no hash or password |

Do not log passwords, password hashes, OTPs, TOTP seeds, recovery codes, authorization headers, bearer tokens, session cookies, or private keys. IP/device context must be collected according to purpose, access control, and retention policies.

### Metrics to track

- Login failure rate by account, tenant, client, source, and method;
- Number of targeted subjects per source/network;
- Number of sources/networks targeting each subject;
- Rate-limit and progressive-delay activations;
- Lockout/throttle rate and duration impacting legitimate users;
- MFA challenge failure and approval rates;
- Login successes after failure sequences;
- New-device logins following guessing patterns;
- Password resets/recoveries following unusual logins;
- Password hash algorithm/parameter coverage;
- Session revocation propagation latency;
- Audit event delivery lag and dropped event count.

Alert thresholds must be tuned to baselines. NAT, VPNs, mobile carriers, proxies, and peak hours can produce false positives. Do not use a single metric alone to automatically lock accounts in bulk.

## 21. Brute force defense implementation checklist

- **Threat model:** Have online guessing, offline cracking, spraying, and credential stuffing been distinguished?
- **Password policy:** Are long, unique passwords/passphrases allowed and common/breached passwords blocked?
- **Password storage:** Are dedicated password hashing, unique salts, and benchmarked parameters used?
- **Pepper:** If present, is the secret separated from the database with rotation/recovery?
- **Rate limiting:** Are limits enforced per account, source, device, tenant, and globally?
- **Lockout:** Is it prevented for attackers to easily lock victim accounts; are progressive delay and secure unlock in place?
- **Enumeration:** Do messages, statuses, redirects, and timing avoid leaking accounts?
- **MFA/passkey:** Do sensitive accounts use appropriate phishing-resistant methods?
- **CAPTCHA:** Used only as a risk-based supplementary layer with accessibility fallbacks?
- **Recovery/reset:** High-entropy tokens, expiry, single-use, rate limiting, and re-verification?
- **Session:** Is no session created before credential/MFA completion; is ID regenerated after login?
- **Detection:** Are there patterns for brute force, spraying, distributed guessing, and success after failures?
- **Incident response:** Are procedures ready for login abuse or password database exposure?
- **Audit:** No passwords/hashes/OTPs/tokens/cookies logged; reason codes and correlation present?
- **Testing:** Have distributed attempts, lockout DoS, hash migration, replay, and recovery bypass been tested?

### Self-check questions

1. How does brute force differ from credential stuffing and password spraying?
2. Why don't online rate limits help once an attacker has obtained password hashes?
3. What problem does a salt solve and why doesn't a salt need to be secret?
4. How does a pepper differ from a salt and how must it be protected?
5. Why is standalone SHA-256 unsuitable for storing passwords?
6. How can account lockout be abused to cause denial of service?
7. Why is rate limiting needed per account, source, device, and globally?
8. How do MFA/passkeys reduce the impact of password guessing?
9. Which events help detect a login success after multiple failures?
10. When a password database is exposed, why is changing salts alone not enough?

## Conclusion

**Brute force is the effort to guess credentials through repeated attempts, and it must be defended against at both the online login layer and the password hash store.** Online guessing requires multi-dimensional rate limiting, progressive delay, account protection, MFA/passkeys, and contextual detection; offline cracking requires dedicated password hashing such as Argon2id or an appropriate alternative, unique salts, protected peppers, and incident procedures for database exposure. Password spraying, credential stuffing, and brute force have distinct patterns requiring tailored detection, yet all can lead to account takeover. Recovery, password resets, and sessions must also be protected on par with primary login. Defense effectiveness is only verified when the system curbs guessing, avoids locking out legitimate users, detects distributed attacks, and revokes access when credentials have been compromised.
