# Credential guessing — Modeling and preventing credential guessing

> **Chapter:** Threat model  
> **Topic:** Credential guessing

**Credential guessing** is the class of behaviors that attempt to guess or retry authentication information to gain access to an account, device, service, or workload. Most commonly this targets passwords, but the same risk model applies to OTP codes, recovery codes, PINs, low-entropy tokens, and shared service secrets.

Not every failed login is an attack. Users may mistype, forget their password, or use the wrong account. A threat model must distinguish normal usage errors from intentional behavior, assessing **which assets are threatened, which entry points accept credentials, the attacker's capabilities, the limits of each defensive measure, and the impact on legitimate users**.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, learners need to understand credentials from passwords, MFA, passkeys, and certificates to tokens, sessions, identity linking, and account recovery. This lesson focuses on how to model and mitigate credential guessing risks across the entire login lifecycle, including scenarios where an attacker obtains a copy of the verifier store for offline guessing.

## 1. Learning outcomes

After this lesson, learners can:

1. Distinguish **brute force, dictionary attack, password spraying, credential stuffing, targeted guessing**, and offline credential guessing.
2. Identify assets, subjects, entry points, trust boundaries, and impacts in a login threat model.
3. Analyze why rate limiting on a single IP or hard account lockouts can be insufficient or even cause denial of service.
4. Design multi-layered defenses: secure password verifiers, attempt limits, anomaly detection, phishing-resistant MFA, time-limited challenges, and trustworthy recovery workflows.
5. Configure useful logging/monitoring without storing passwords, OTPs, tokens, or raw secret data.
6. Build test cases for credential guessing scenarios and evaluate residual risk after applying controls.

## 2. What is credential guessing?

An authentication system accepts proof when the verifier determines that the proof matches the registered credential and satisfies policy. An attacker tries to find an accepted value by testing many possibilities, using leaked data, or exploiting weak verification workflows.

### 2.1. Common attack types

| Type | General mechanism | Common indicators |
| --- | --- | --- |
| **Brute force** | Trying many possible combinations of a secret | Many attempts on one account or a set of accounts |
| **Dictionary attack** | Trying common passwords, dictionaries, or predictable variants | Common values repeatedly attempted |
| **Password spraying** | Trying one or a few common passwords across many accounts | One password/small set appearing across many subjects |
| **Credential stuffing** | Using username/password pairs leaked from another service | Distributed failed logins, sometimes with successes on accounts reusing passwords |
| **Targeted guessing** | Relying on public info or context about a person/organization to guess | Attempts focused on specific accounts, potentially using names, seasons, events, or organizational patterns |
| **Offline password cracking** | Having a copy of password hashes and guessing directly against the copy | Generates no login requests to the live service |
| **OTP/PIN guessing** | Trying a short code space or backup codes | Many attempts within one challenge or across multiple challenges |
| **Recovery token guessing** | Guessing reset or recovery codes with insufficient entropy | Requests concentrated on recovery/verification endpoints |

These names describe **behavioral patterns** and are not always mutually exclusive. For instance, an attacker may use password spraying to find an account, then try credential stuffing or exploit recovery.

### 2.2. How do online and offline guessing differ?

| Attribute | Online guessing | Offline guessing |
| --- | --- | --- |
| Where attempts happen | Service's login/MFA/recovery endpoints | Obtained copy of verifier data |
| Service network dependency | Yes | No requests need to be sent to the service |
| Server-side rate limit | Can slow down or block | Does not apply to attempts on a local copy |
| Prerequisites | Accessible endpoint accepting credential attempts | Attacker obtained hashes/verifiers or enough data for simulated verification |
| Core controls | Rate limits, behavioral detection, MFA, challenges, endpoint protection | Slow password hashing, salt, pepper, data store and backup protection |

Rate limits are very useful for online guessing, but cannot save a weak password hash store that has already been stolen. Conversely, Argon2id increases the cost of offline guessing, but does not stop a bot from trying passwords directly via the login endpoint. The two scenarios must be modeled separately.

## 3. Login threat model scope

A threat model begins by identifying **what needs protection** and **which paths can be abused**. Do not start by picking CAPTCHA or account lockout and assuming the risk is solved.

### 3.1. Assets to protect

- **Accounts and identities:** internal user IDs, IdP links, tenant memberships, and account status.
- **Credentials:** password verifiers, TOTP secrets, recovery codes, passkey public keys/credential metadata, client keys/certificates, API secrets.
- **Recovery channels:** email, phone number, recovery tokens, support workflows, and support staff privileges.
- **Sessions and tokens:** session cookies, refresh tokens, access tokens, and revocation state.
- **Data/business operations:** personal profiles, learning records, billing info, admin privileges, and tenant data.
- **Service availability:** login, MFA, recovery, and credential management systems must continue serving legitimate users.

### 3.2. Actors and adversarial capabilities

Attackers may be outsiders, botnets, malicious insiders abusing privileges, or someone holding partial information about the victim. When building scenarios, explicitly state assumed capabilities:

- Knows public emails/usernames or leaked account lists;
- Holds passwords from another breach and knows some users reuse passwords;
- Can send many requests from multiple network addresses/devices;
- Can read public information about users/organizations;
- Can retry multiple times on login, MFA, or recovery endpoints;
- In more severe scenarios, has obtained a copy of password hashes or backup data;
- Can leverage valid accounts, proxies, compromised devices, or weak support channels.

Do not assume every attacker has a botnet, database access, or the ability to bypass MFA. Document assumptions and impact levels so controls are prioritized effectively.

### 3.3. Entry points and trust boundaries

Points accepting credentials usually go beyond a single login form:

| Entry point | Proof/input | Risks to model |
| --- | --- | --- |
| Web/mobile login | Identifier + password, passkey assertion | Brute force, stuffing, phishing, enumeration |
| MFA verification | TOTP, SMS/email OTP, push response | Code guessing, replay, push fatigue, transaction mismatch |
| Password reset | Recovery token or contact channel proof | Token guessing, email/phone compromise, MFA bypass |
| Account recovery | Recovery code, support workflow | Short guessable codes, social engineering, staff abuse |
| Credential enrollment | Current password, MFA, passkey registration challenge | Attacker adds their own credential to a compromised account |
| SSO callback | State, authorization code, token/assertion | Login CSRF, code interception, issuer/audience confusion |
| API/service authentication | API key, client secret, certificate proof, token | Weak/reused secrets, token replay, shared credentials |

~~~mermaid
flowchart LR
    C["Browser / Mobile / Service"] -->|"Login / MFA / Recovery"| E["Gateway / Auth endpoints"]
    E --> A["Authentication service"]
    A --> V[("Credential verifier store")]
    A --> S[("Session / token state")]
    I["IdP / External identity"] -->|"OIDC / SAML result"| A
    R["Recovery channel / Support"] -->|"Reset / recovery proof"| A
    A --> P["Policy / Authorization"]
    P --> D["Protected APIs and data"]
    M["Monitoring / Security operations"] -.-> E
    M -.-> A
~~~

Every entry point must be controlled individually. If web login has rate limiting but password reset or MFA verification lacks equivalent limits, attackers can pivot to the weaker path. If an external IdP is trusted, understand the IdP's retry and recovery policies since they may form part of the security boundary.

## 4. How attackers find credentials

### 4.1. Weak and predictable passwords

Short, common passwords based on personal info or organizational conventions often have lower strength than users think. Patterns like organization name plus current year, team name plus an exclamation mark, or a common string with only the last character changed can be guessed far more easily than a long, independent passphrase.

Do not evaluate strength solely by a formal rule like "contains uppercase, lowercase, numbers, and special characters." A predictable pattern password can still be weak despite satisfying multiple character classes. Encourage long, unique passwords per service and password managers; block common/breached passwords upon creation or change.

### 4.2. Credential reuse

When another service is breached, username/password pairs can be tried against your system. This is why unique passwords per service matter more than forcing users to rotate one character periodically. A system cannot assume that a correct password at login has never been exposed elsewhere.

### 4.3. Public information and targeting

Names, birth dates, departments, course names, job titles, email addresses, and event schedules can help attackers craft targeted guesses. This information does not need to be secret, but should never be used as security questions or predictable components of default passwords.

### 4.4. Verifier store exposure

If an attacker reads password hashes, they can guess offline without endpoint rate limits. Guessing speed depends on the algorithm, cost parameters, and hardware capability. Fast hashes without unique salts make attacking many accounts much more efficient.

A random, unique **salt** per password eliminates the advantage of precomputed lookup tables and ensures identical passwords do not produce identical hashes. A slow **password hashing function** increases the cost per guess. A separately kept **pepper** can add another layer of protection if the hash store is stolen, but does not replace salts, proper algorithms, or database protection.

## 5. Threat scenarios: describing attack chains and impacts

A useful threat model expresses a cause-and-effect chain rather than merely listing attack names.

| Scenario | Event chain | Potential impact |
| --- | --- | --- |
| **Password spraying** | Attacker tries a few common passwords across many accounts; system only limits per account | Some accounts may be compromised without any single account hitting the lockout threshold |
| **Credential stuffing** | Credential pairs from elsewhere are tried; system fails to detect anomalous devices/behavior | Takeover of accounts with reused passwords |
| **Enumeration before guessing** | Endpoint responds differently for existing and non-existing accounts | Harvesting a list of subjects for targeting |
| **OTP guessing** | Short code is tried repeatedly; challenges can be regenerated without limit | Bypassing MFA or exhausting verification resources |
| **Recovery guessing** | Reset code has low entropy or neither expires nor is single-use | Changing credentials and taking over the account |
| **Lockout DoS** | Hard lockout policy after a few failed attempts; attacker intentionally triggers failures | Legitimate users cannot log in |
| **Offline cracking** | Backup containing hashes is exposed; hash algorithm is too fast | Recovering passwords that may be reused across multiple services |
| **MFA enrollment takeover** | Weak session is hijacked; attacker adds their own authenticator | Maintaining control even if the victim changes their password |

### 5.1. Example: IP-only rate limiting

Suppose a system allows one IP address a maximum number of attempts within a time window. This may slow down a single source sending rapid requests, but still has gaps if:

- One account is targeted from multiple sources;
- Many accounts are targeted from the same network or different networks;
- A proxy/gateway fails to determine the true client IP and the app trusts client-supplied headers;
- A source shares a school or corporate NAT, causing legitimate users to be throttled together;
- An attacker distributes requests so each address looks like normal traffic.

Therefore, rate limiting must combine multiple dimensions and assess impact on legitimate users. There is no single threshold suited for every tenant, method, and risk level.

### 5.2. Example: hard account lockout

Locking an account after a few failed attempts can stop continuous guessing, but an attacker can also deliberately lock out a victim's account. For critical accounts, unlocking via helpdesk can become another attack vector.

Progressive delays, per-account and per-source limits, step-up verification, alerts, and verified support workflows can be used. If lockout is used, define its duration, unlock method, support staff privileges, and how to prevent attackers from causing repeated DoS.

## 6. Multi-layered defense against online guessing

No single measure solves every type of guessing. Effective defense combines **preventing excessive attempts, reducing the value of guessed credentials, behavioral detection, protecting recovery, and responding to signs of intrusion**.

### 6.1. Multi-dimensional rate limiting

Apply limits across multiple measurement keys:

- **Account/subject:** failure counts on the internal subject ID; handle non-existent identifiers with appropriate buckets so accounts are not leaked.
- **IP and network:** limit by address, subnet, or source group when justified; derive IP from trusted proxies, never trust arbitrary headers.
- **Device/session:** device signals, anonymous cookies, or automation indicators can assist but should not be the sole identifier.
- **Tenant/application:** prevent one tenant or client from consuming total authentication capacity.
- **Global/service:** protect CPU, databases, SMS/email providers, and MFA systems from request storms.
- **Challenge/method:** OTP, recovery codes, and WebAuthn challenges require per-transaction/per-method limits.

Rate limits should be applied at the gateway and appropriate application layers. The gateway helps block early; the authentication service has context about the subject, challenge, and credential state to make finer-grained decisions.

### 6.2. Risk-based delays and challenges

Several options:

- Progressive backoff delays after a sequence of failures;
- Requiring step-up or additional challenges upon signs of automation;
- Using CAPTCHA as an auxiliary signal/measure, not as the sole layer of defense;
- Limiting OTP attempts and challenge issuance counts;
- Denying or requiring re-verification under high risk, while providing a support path for legitimate users.

Challenges must be designed so users can complete them using accessible methods and supported devices. Anti-bot measures must not leak account identity or turn login into an easily denied service.

### 6.3. Uniform responses and anti-enumeration

If an endpoint returns "no such account" differently from "wrong password," an attacker can enumerate accounts. Public responses should be generic for authentication failures. Internally, the system can still log secret-redacted reason codes to aid monitoring.

Evaluate **HTTP status codes, response bodies, response lengths, response times, redirect flows, and notification triggers**. For example, returning identical wording while non-existent accounts take 5 ms and existing accounts take 300 ms can still create an enumeration channel. Control timing appropriately without promising complete elimination of every side channel.

## 7. Defending passwords and verifier stores

### 7.1. Storing passwords properly

- Use a dedicated password hashing function, preferring **Argon2id** where the platform supports it; choose cost parameters suited to server capacity and real-world load.
- Generate a **random, unique salt per password** and store it alongside the hash in the library's standard format.
- Consider a **pepper** kept outside the database in a secret manager/HSM; plan for rotation and recovery if the pepper is exposed or unavailable.
- Do not store plaintext, reversible encryption, or plain fast hashes as password verifiers.
- Restrict read access to the verifier store; encrypt backups, protect operational environments, and monitor unusual access.
- Upgrade hash parameters along a roadmap; rehash when users successfully log in with a valid password, or require resets by risk level if needed.

**Salt does not make a weak password strong.** It makes precomputed hash tables and sharing results across accounts harder. Slow algorithms raise the cost per guess, while password length and unpredictability determine the probability of guessing correctly.

### 7.2. User-oriented password policies

Encourage long, unique passphrases; support password managers, copy/paste, and autofill; block common or known breached passwords at creation/change; do not force periodic rotation without signs of compromise or applicable policy requirements. Avoid rigid composition rules that push users toward predictable pattern passwords.

When a password is exposed, require changing it and evaluate revoking sessions/refresh tokens based on risk. Changing the password alone may be insufficient if an attacker already added a passkey, changed the recovery channel, or hijacked an active session.

### 7.3. If password hashes are stolen

A response plan should include:

1. Identify affected data stores, backups, timeframe, and scope of subjects.
2. Block further access, preserve forensic logs/evidence, and assess potential exposure of peppers or related secrets.
3. Evaluate the algorithm, hash parameters, salts, and offline cracking risk; prioritize privileged accounts and passwords showing reuse indicators.
4. Require credential resets or upgrades based on risk level; consider forcing re-authentication and revoking sessions.
5. Check unusual login activity on other services if the same credentials might be reused.
6. Remediate access permissions, backups, operational procedures, and testing to prevent recurrence.

## 8. MFA, passkeys, and factor limitations

MFA reduces the likelihood that a single guessed password leads to account takeover, though not all second factors share the same resistance to phishing or guessing.

| Method | Effect against guessing | Limitations/risks |
| --- | --- | --- |
| **SMS OTP** | Adds a factor beyond password | SIM swap, phishing, recycled numbers, and short codes |
| **Email OTP** | Adds mailbox control step | Depends on email security; may share the recovery channel |
| **TOTP** | Second secret and time-varying code | Can be guessed within the window if limits are weak; real-time phishing |
| **Push approval** | Requires approval from registered device | Push fatigue, accidental approval |
| **Passkey/WebAuthn** | Signed challenge bound to RP ID/origin; phishing-resistant credential | Recovery/enrollment and device security remain critical |
| **Client certificate/mTLS** | Proof of possession of private key, suited for services/devices | Key protection, CA, SAN, and certificate issuance rights |

### 8.1. MFA must be bound to the right transaction

The server must know which account passed the first factor, what next factor is required, whether the transaction is still valid, and whether the result has been used. Never accept a client boolean field like **mfa_passed** to skip the verifier.

Each OTP needs attempt limits per account/challenge and a time limit. Recovery codes should have high entropy, be single-use, stored as secure verifiers, and consumed atomically. Never reuse the same code or authentication result for multiple purposes.

### 8.2. Passkeys do not eliminate the entire threat model

Passkeys resist phishing and reduce password guessing, but attackers can still:

- Abuse the **add passkey** flow if a weak session is hijacked;
- Steal session cookies after login;
- Attack the email account or recovery channel;
- Exploit support workflows to swap credentials;
- Cause denial of service by spamming challenges or locking accounts.

Therefore, passkeys must be paired with credential management, add/remove notifications, appropriate re-authentication, recovery, and session management.

## 9. Credential guessing in MFA and recovery

Do not focus solely on password login. Short codes or recovery paths can become weaker links.

### 9.1. TOTP and OTP

OTP codes generally have a smaller space than long passwords. Attempt limits must apply per challenge and account with expiration, avoiding unlimited parallel challenges. Systems should control re-accepting a code within the same window per policy, and avoid leaking account existence via responses.

If a TOTP verification endpoint allows concurrent requests, two requests could check before the consumed state is updated. Use atomic updates or proper locking so two unintended successes cannot occur.

### 9.2. Recovery tokens and reset links

Recovery tokens should:

- Be generated by a cryptographic random number generator with sufficient entropy;
- Be bound to a specific subject, purpose, and expiration;
- Be single-use, with consumed and invalidated states;
- Store a token verifier/hash instead of the raw token when design permits;
- Not appear in logs, analytics, referrers, or third-party pages;
- Have rate limits and anti-enumeration responses.

Reset links should not permit changing passwords merely from a GET request opened by an email scanner or preview bot. Use an explicit confirmation step and server-side transaction to avoid unintended token consumption. Upon successful reset, evaluate revoking existing sessions, refresh tokens, and suspect credentials.

### 9.3. Helpdesk and manual recovery workflows

Support staff are part of the trust boundary. Never ask customers to read passwords/OTPs to staff. Verification workflows need clear criteria, audit logging, access control, and oversight on high-risk actions. Avoid relying on guessable or public data like birth date, school name, or corporate email.

For privileged accounts, consider two-person approval, independent verification channels, or waiting periods with notifications. The goal is ensuring attackers cannot turn recovery into an MFA bypass.

## 10. Detecting credential guessing

Monitoring should combine data by account, source, method, challenge, tenant, and outcome. No single signal suffices to conclude an attack with certainty.

### 10.1. Notable signals

- Failure rates spiking abnormally above service/tenant baselines;
- Many different subjects tried in a short period;
- One account receiving failures from many unfamiliar networks or devices;
- Many accounts tried with the same pattern or a small set of common values;
- Rising volume of MFA/recovery challenges issued without completion;
- Successful login following an unusual burst of failures;
- Adding passkeys, changing recovery channels, or changing passwords right after a risky login;
- High-privilege accounts being probed continuously or accessed from unfamiliar contexts;
- Verification errors concentrated on one issuer, app, or tenant.

### 10.2. Safe event schema

An event might record:

~~~json
{
  "event_type": "authentication_failed",
  "timestamp": "2026-11-22T03:00:00Z",
  "subject_ref": "internal-pseudonymous-reference",
  "tenant_ref": "tenant-a",
  "method": "password",
  "result": "failure",
  "reason_group": "invalid_credential",
  "source_context": "redacted-network-and-device-signals",
  "correlation_id": "opaque-event-id"
}
~~~

This is an illustrative schema. Never log raw passwords, password hashes, OTPs, recovery codes, session IDs, access/refresh tokens, or secrets. IP/device data may be personal data; control read permissions, retention periods, and usage purposes.

### 10.3. Distinguishing attack signals from legitimate users

A classroom may share a NAT; an enterprise may have a proxy; users travel or switch devices. Seeing many accounts on one IP should not automatically classify everything as an attack. Combine multiple signals, evaluate risk, and track false positives. Legitimate users need a login recovery path that does not require handing secrets to support.

## 11. Responding when credential guessing is detected

Response should match severity and evidence:

1. **Confirm scope:** endpoint types, tenants, accounts, methods, and timeframe; determine whether there were successful logins or only failures.
2. **Reduce harmful traffic:** adjust rate limits, challenges, or targeted blocks; avoid mass-locking accounts and turning the attack into DoS.
3. **Protect affected accounts:** step-up, force resets when credential exposure is evidenced, revoke sessions/tokens, and inspect newly added authenticators.
4. **Preserve evidence:** save redacted events, correlation IDs, and details needed for investigation; do not copy secrets into tickets.
5. **Notify and support:** alert users upon suspicious logins/credential changes, guide session review and safe recovery.
6. **Remediate root cause:** fix rate limits, verifiers, recovery, enumeration, proxy configs, or support workflows.
7. **Post-incident review:** identify which controls failed, false positives/negatives, update the threat model, and add regression tests.

If there is evidence the verifier store was stolen, treat it as a separate **offline guessing** incident: login endpoint rate limits cannot address this risk.

## 12. End-to-end example: multi-tenant learning platform

A platform serves multiple schools with learners, instructors, and administrators. It supports password + TOTP, passkeys, and school SSO. Tenants share an authentication service cluster while maintaining separate data and policies.

### 12.1. Assets, boundaries, and risks

| Component | Asset/trust point | Primary risks |
| --- | --- | --- |
| Login endpoint | Accepts password or starts WebAuthn/SSO | Brute force, stuffing, enumeration |
| MFA endpoint | TOTP challenges and transaction state | OTP guessing, replay, cross-account binding |
| Recovery service | Email, recovery tokens, and support | Recovery channel compromise, reset token guessing |
| Credential store | Password verifiers, TOTP secrets, passkey metadata | Offline cracking, secret leakage |
| Session/token service | Sessions and refresh tokens | Session hijacking after successful guessing |
| Tenant policy | Membership and roles | Tenant confusion, out-of-scope privileges |
| Monitoring | Auth events and device signals | Missing distributed attacks or over-collecting data |

### 12.2. A password spraying scenario

The system detects many accounts in school A's tenant experiencing one failed login within a short timeframe from various sources. Individual accounts have not hit their own thresholds, so per-account rate limits do not trigger.

Possible responses:

- Compute failure rates per tenant and source group, comparing against baselines;
- Increase risk-based challenges or delays for the password flow;
- Alert operations if the pattern spreads, protecting privileged accounts;
- Avoid automatically locking out all students at the school;
- Monitor successful logins after failure bursts and require step-up when appropriate.

### 12.3. A credential stuffing scenario

Some learners reuse passwords across services. Following an external breach, the platform observes a cluster of successful logins from unfamiliar devices despite prior failures.

Measures:

1. Evaluate risk signals and require step-up/stronger methods;
2. Check for breached passwords using privacy-preserving methods upon password change;
3. Require resets for accounts showing compromise evidence;
4. Revoke suspicious sessions and refresh tokens;
5. Warn users, encouraging password managers and unique passwords;
6. Review recovery/enrollment flows so attackers cannot retain access after password changes.

### 12.4. Differentiated policies by impact level

| Group | Recommended controls |
| --- | --- |
| Learners | Rate limits, long/unique passwords, MFA/passkeys encouraged or risk-based, clear recovery |
| Instructors | Stronger MFA for class data, step-up when exporting data or modifying critical info |
| Administrators | Phishing-resistant methods, tightly controlled recovery, anomalous login alerts, least privilege |
| Service/workload | Certificates or workload identity, short-lived/rotated secrets, API permissions scoped by service and tenant |

Do not treat every subject as having identical impact. Admin accounts carry broad privileges and require higher assurance and response, without letting recovery become the weakest link.

## 13. Building a test plan for credential guessing

Tests must use dummy accounts and data in authorized environments. The goal is verifying **the system blocks, detects, and recovers properly**, not optimizing password guessing.

| Category | Test | Expected result |
| --- | --- | --- |
| Account rate limit | Repeated failures on the same subject | Policy-based delay/challenge/limit; state not leaked |
| Distributed rate limit | A group of sources tries the same account | Combined account and source controls |
| Password spraying | One failure pattern across many accounts | Detected at tenant/global level, not only per account |
| Credential stuffing | Simulated leaked credentials used in test | Anomaly signal and policy-driven MFA/step-up |
| Enumeration | Existing and non-existing accounts | Public responses do not easily reveal existence |
| Offline storage | Inspect password verifier and backup config | Unique salts, proper KDF, off-DB secrets, tight read access |
| TOTP guessing | Multiple failures within one challenge | Attempt limit enforced; challenge expires/locks per policy |
| TOTP replay | Reuse an already-accepted code in the same window | Rejected per policy |
| Recovery token | Expired, wrong account, wrong purpose, or used token | Password reset disallowed |
| Concurrent recovery | Two requests consuming the same token | Only one request succeeds |
| MFA enrollment | Low-assurance session attempts to add authenticator | Re-authentication required or denied |
| Session invalidation | Password reset after suspicious session exists | Sessions/tokens revoked per policy |
| Monitoring | Simulate elevated failure patterns | Events/alerts with enough context and zero secrets |
| False positive | Many legitimate users sharing a NAT | No mass lockouts based on a single signal |

### 13.1. Result matrix to record

For each test, record:

- **Precondition:** account, tenant, credential, and session state;
- **Input category:** wrong password, wrong OTP, stale challenge, expired token... Do not log real secrets;
- **Expected decision:** accept, deny, delay, step-up, or require recovery;
- **Rate-limit state:** which buckets increment, reset time, enforcement scope;
- **Audit event:** proper event emitted, redacted, with correlation ID;
- **User impact:** safe path for legitimate users to proceed;
- **Residual risk:** what remains untested or relies on external providers.

## 14. Risk prioritization and residual risk

When multiple weaknesses exist, prioritize by **exploitability, impact, account count, privilege level, exposure, and detection/recovery difficulty**.

| Common priority | Issue | Reason |
| --- | --- | --- |
| Very high | Plaintext passwords or weak hashes, broadly accessible verifier/backup stores | Can create widespread offline risk |
| Very high | Recovery allows changing credentials without strong proof | Can bypass the entire login/MFA layer |
| High | Missing OTP/recovery rate limits or reusable challenges | Short code spaces or single-use tokens get abused |
| High | Missing stuffing/spraying controls and no monitoring for anomalous successes | Many accounts can be compromised without a standout single request source |
| High | Admins using password-only or weak recovery | Large blast radius if one account is compromised |
| Medium–high | Enumeration via responses or timing | Helps build target lists and focus guessing |
| Medium | Relying solely on CAPTCHA or hard per-account lockouts | Easily bypassed or causes DoS for legitimate users |

This order is suggestive, not a substitute for concrete evaluation. An internal app with few accounts but access to highly sensitive data may require different priorities than a public service with millions of users.

Residual risk typically persists in reused credentials, compromised email accounts, malware-infected user devices, compromised external IdPs, and human support workflows. Clearly document what the system controls itself versus what depends on partners or users.

## 15. Threat modeling checklist

Before shipping login/recovery to production, check:

1. **Assets:** are accounts, credentials, verifiers, recovery, sessions/tokens, and post-login data listed?
2. **Adversaries:** are online, offline, distributed, public-info, and insider capabilities explicitly stated?
3. **Entry points:** are login, MFA, recovery, reset, enrollment, SSO, and API/service auth all covered?
4. **Online/offline:** are rate limits and password KDFs designed specifically for their respective threats?
5. **Rate limits:** are account, IP/network, tenant, global, and challenge dimensions covered; do proxies identify sources reliably?
6. **Enumeration:** do bodies, status codes, timing, redirects, and notifications leak account existence?
7. **Verifiers:** is password hashing slow with unique salts, separate peppers if used, and secure backups/read permissions?
8. **MFA:** do OTPs have TTLs, attempt limits, transaction binding, and replay protection; do passkeys verify challenge/origin/RP ID?
9. **Recovery:** are tokens random, single-use, purpose/subject-bound, time-limited, and free of MFA bypasses?
10. **Sessions:** upon password reset or suspected takeover, how are sessions/tokens handled?
11. **Monitoring:** are spraying/stuffing, success-after-failures, credential changes, and unusual enrollments detected?
12. **User impact:** do anti-bot controls cause false lockouts, DoS, or accessibility barriers?
13. **Incident response:** are account protection, session revocation, notification, and investigation workflows in place?
14. **Testing:** are distributed attacks, concurrent requests, false positives, and recovery all tested?

## 16. Scenario exercise

A learning platform implements email and password login. The system has these characteristics:

- Rate limiting is by IP only, and the proxy trusts the client-sent X-Forwarded-For header;
- Locks accounts after three failed login attempts;
- Distinct messages for "email does not exist" and "wrong password";
- Password verifier uses unsalted SHA-256;
- TOTP has six digits, but the endpoint allows unlimited attempts;
- Users can reset passwords with a six-digit email code that never expires and is not marked as used;
- Changing the password does not revoke existing sessions.

**Tasks:**

1. Identify at least **eight weaknesses** and classify them as online guessing, offline guessing, enumeration, recovery, or DoS.
2. Draw trust boundaries for the browser, proxy, authentication service, verifier store, and recovery service.
3. Propose a prioritized remediation plan; explain why certain changes must happen first.
4. Redesign rate limiting to reduce spraying/stuffing without locking out masses of users behind shared NAT.
5. Propose suitable password verifiers, MFA, and recovery tokens.
6. Write test cases proving expired/used reset tokens are rejected, TOTP is rate-limited, and password resets handle sessions per policy.

**Comparison hints:** trust IP sources from configured proxies; multi-dimensional limits; anti-enumeration responses; use Argon2id with unique salts; limit OTP per account/challenge; recovery tokens with high entropy, purpose binding, TTL, and single-use; password reset evaluates revoking sessions/refresh tokens; monitor anomalous successes and avoid lockout DoS.

## 17. Takeaways

- **Credential guessing takes many forms:** brute force, dictionary, spraying, stuffing, targeted guessing, and offline cracking. One IP counter cannot block them all.
- **Online and offline are two distinct threat models:** rate limits protect endpoints; slow password hashing, salts, and verifier store protection reduce risk when data is stolen.
- **MFA reduces the impact of guessed passwords**, yet OTP/recovery still needs limits, expirations, transaction binding, and replay protection; passkeys offer phishing resistance via RP binding.
- **Hard account lockouts can become DoS.** Balance abuse reduction with legitimate user accessibility.
- **Recovery is an authentication entry point**, and must be threat-modeled like login and protected commensurately.
- **Monitoring must see patterns without collecting secrets.** Log redacted events, control access, and maintain response workflows.

A strong anti-credential-guessing system does not just make guessing harder for attackers. It also limits fallout when passwords leak, secures MFA/recovery paths, detects anomalous behavior, and keeps access safe for legitimate users.
