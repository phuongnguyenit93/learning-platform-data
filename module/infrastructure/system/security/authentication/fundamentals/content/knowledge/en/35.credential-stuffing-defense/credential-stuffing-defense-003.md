# Credential stuffing

> **Chapter:** Credential guessing defense  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS — learn identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. Learners know how to model trust boundaries, prevent phishing, replay, and login abuse, and design secure authentication flows.
>
> **Focus:** Understand how attackers automatically test username/password pairs leaked from other services on a system; design multi-layered defenses to reduce account takeover likelihood, detect anomalous logins, protect recovery, and respond to incidents without mistakenly locking out legitimate users.

## Learning Objectives

After this lesson, learners can:

1. Explain credential stuffing and distinguish it from brute force, password spraying, phishing, and credential replay.
2. Describe the attack lifecycle from leaked credential data and automated login attempts to session hijacking and account exploitation.
3. Identify indicators at the account, IP/ASN, device, endpoint, tenant, and event-sequence levels.
4. Design multi-dimensional rate limits, bot mitigation, challenges, and secure login responses.
5. Evaluate the roles and limitations of MFA, passkeys, password screening, and risk-based authentication.
6. Protect password reset, account recovery, sessions, refresh tokens, and alternative login paths.
7. Build response procedures when credential stuffing is detected or accounts show signs of takeover.
8. Design effectiveness testing, measure false positives/negatives, and protect telemetry data.

## 1. What is credential stuffing?

**Credential stuffing** is an attack type in which an attacker uses username/password pairs leaked or stolen from one service to attempt logins on another service.

The attack relies on password reuse habits. If a user uses the same password across a forum, an online store, and a learning portal, an exposure in one place can allow an attacker to access the remaining accounts.

Example:

1. An external service suffers an account data breach.
2. An attacker collects email/password pairs from that data.
3. Bots test those pairs on the Learning Platform login page.
4. A small fraction of credentials are still valid because users reused passwords.
5. The attacker signs in successfully, exfiltrates data, changes recovery details, or establishes sessions to maintain access.

The danger is that many attempts may use **valid credentials**. Therefore, simply checking whether a password is correct is insufficient to detect that an account is being accessed by someone else.

### Impact

- Account takeover.
- Access to personal data, learning records, or payment information.
- Changing recovery email/phone and locking out the legitimate account owner.
- Registering a new authenticator or passkey to maintain access.
- Abusing the account to send spam, phishing, or attack others.
- Using one compromised account as a stepping stone to access federated services.

Credential stuffing can cause damage even if the target system hashes passwords properly. Hashing protects stored passwords when the database is exposed; it does not stop an attacker from submitting a valid password that the user reused.

## 2. Distinguishing credential guessing and reuse attacks

The terms are related but describe different behaviors:

| Attack type | How it is carried out | Common indicators |
| --- | --- | --- |
| **Credential stuffing** | Tries many existing username/password pairs from leaked sources. | Many accounts, many credential pairs, automation, and distributed IPs. |
| **Brute force** | Tries many passwords against one account or a small group of accounts. | Many attempts on the same username, possibly following dictionary patterns. |
| **Password spraying** | Tries a small number of common passwords across many accounts. | One password or password group tried across many usernames. |
| **Phishing** | Tricks users into entering credentials or approving a login themselves. | Spoofed pages, lure emails/messages with links, credentials sent to attacker. |
| **Credential replay** | Replays captured credentials, tokens, or proofs. | Reuse of old authentication data; may require nonces, timestamps, or proof-of-possession to prevent. |

A campaign can combine multiple techniques. For example, an attacker uses credential stuffing to find accounts with matching passwords, then uses phishing or MFA fatigue to bypass additional authentication layers.

### Why does the distinction matter?

- Brute force typically requires reducing guesses per account.
- Password spraying requires tracking how many distinct accounts are probed from the same source.
- Credential stuffing requires detecting distributed login patterns and unusual success rates.
- Phishing requires protecting users and preferring phishing-resistant methods.
- Credential replay requires binding proof to the request, session, or transaction.

A single failure counter per IP will miss distributed campaigns and can mistakenly lock out legitimate users sharing NAT.

## 3. Lifecycle of a credential stuffing attack

~~~mermaid
flowchart TD
    A["Credentials leaked at another service"] --> B["Collect and normalize list"]
    B --> C["Split username/password pairs"]
    C --> D["Bot attempts login on target service"]
    D --> E{"Login outcome"}
    E -->|"Wrong"| F["Try next pair or rotate source"]
    F --> D
    E -->|"Correct"| G["Mark account as takeable"]
    G --> H["Maintain session and probe account"]
    H --> I["Change recovery, enroll authenticator, or exploit data"]
    I --> J["Long-term takeover or account abuse"]
~~~

These stages help identify intervention points:

1. **Credential source:** data may come from breach dumps, malware, phishing, or data markets.
2. **Preparation:** attackers normalize usernames, deduplicate records, and test multiple formats.
3. **Automation:** bots send login requests through proxies, residential IPs, or multiple devices.
4. **Authentication:** the target system returns right/wrong results and may inadvertently leak account status.
5. **Post-login:** attackers inspect data and alter profiles, recovery channels, or authenticators.
6. **Persistence and expansion:** create sessions/tokens, connect linked apps, or use the account as a launchpad for further attacks.

Defense must protect both before and after login. Blocking only wrong-password requests misses cases where the attacker has already found a valid credential pair.

## 4. Why can a service be attacked even without suffering a password leak?

Credential stuffing typically exploits password reuse by users, not necessarily a password storage flaw at the target service.

Example:

- A user sets the same password for personal email and a learning account.
- The external service is breached and leaks email/password pairs.
- An attacker tries that pair at Learning Platform.
- If the password is still reused, login can succeed.

Even when Learning Platform uses Argon2id or a strong password hashing algorithm, an attacker can still send the plaintext password over TLS to the login endpoint. The server must compare it against the password hash and authenticate if it matches. A hash algorithm cannot know that the password was exposed at another service.

### Hashing still matters greatly

Passwords must be stored using a dedicated password hashing function with a unique salt and appropriate cost, such as Argon2id per current policy. Do not store plaintext or reversible encryption instead of hashes. A pepper can add a layer of protection if managed separately.

However, this protects the database if exposed. Defending against credential stuffing additionally requires controls at login, MFA/passkeys, breached-password screening, telemetry, and response.

## 5. Defense in depth

No single measure eliminates credential stuffing. A practical design combines:

| Layer | Controls | Goal |
| --- | --- | --- |
| Credential | Unique passwords, password screening, strong hashing. | Reduce reused credentials and protect stored data. |
| Authentication | MFA, passkey/WebAuthn, step-up. | Prevent a password alone from being sufficient to take over an account. |
| Abuse prevention | Rate limits, bot detection, challenges. | Slow down automation and credential attempt velocity. |
| Risk evaluation | Device/network/velocity/account signals. | Detect anomalous patterns and choose appropriate actions. |
| Session/token | Session rotation, revocation, token lifecycle. | Limit persistent access after credential abuse. |
| Recovery | Recovery proof, notifications, cooling-off. | Prevent attackers from using recovery to retain control. |
| Monitoring/response | Alerts, investigation, incident playbooks. | Detect and remediate accounts accessed without authorization. |

Layers reinforce each other. For example, MFA reduces the chance of logging in with a leaked password, but if recovery is weak or a legacy login path bypasses MFA, attackers can still get around it.

## 6. Multi-dimensional rate limiting

Rate limiting restricts request rates to slow automation and reduce credential attempt volume. Multiple dimensions must be tracked because attackers can distribute traffic.

### Dimensions to monitor

| Dimension | Example metric | Risk to detect |
| --- | --- | --- |
| Account | Failures per subject/email within a time window. | Brute force, targeting a single account. |
| IP | Login attempts and distinct usernames from an IP. | Concentrated bots, password spraying. |
| ASN/network | Account counts and failure ratios per ASN. | Traffic concentrated from cloud or low-reputation networks. |
| Device | Accounts probed from a device/browser signal. | Automation or device farms. |
| Endpoint | Login, password reset, OTP send, recovery requests. | Abuse on related flows. |
| Tenant | Failure rate and number of targeted subjects. | Campaigns focused on an organization. |
| System-wide | Total requests, success ratio, concurrency. | Distributed attacks or widespread spikes. |

### Combining time windows

- Fixed window is easy to aggregate but can allow bursts across window boundaries.
- Sliding window reflects continuous rates better.
- Token bucket allows small bursts within an average limit.
- Progressive delay increases wait time as suspicious behavior continues.
- Challenges can be required when signals cross thresholds.

Thresholds must be tuned to real traffic, account types, and endpoints. Overly low thresholds can disrupt classrooms or onboarding waves where many users sign in simultaneously.

### Avoiding lockout denial of service

If every failed attempt locks an account for a long period, an attacker can intentionally send wrong passwords to lock out thousands of users. Combine source-based rate limits, progressive delays, challenges, and per-account controls.

Login requests can be temporarily throttled without moving the account into a long-term suspended state. Messages should avoid revealing too much about whether an account exists or is being targeted.

## 7. Bot mitigation and challenges

Bot mitigation helps distinguish automated behavior from legitimate user interaction. Signals may include request velocity, browser behavior, cookie continuity, TLS/network fingerprints, and supported challenges.

### Common measures

- WAF or bot management at the edge.
- Rate limits and concurrency limits.
- Interactive challenges or proof per policy.
- Request sequence analysis and anomaly detection.
- IP/ASN/device reputation with clear TTLs and provenance.
- Automation detection via traffic patterns rather than relying solely on User-Agent.

### Challenges are not identity proof

Passing a CAPTCHA or challenge only shows the request cleared a specific anti-bot check. It does not prove the sender is the account owner and does not replace passwords/MFA/passkeys.

Challenges can create barriers for users with disabilities, users of assistive technologies, or low-quality networks. Accessible alternatives must be provided, and challenge failure/abandonment rates monitored.

Never rely on a single challenge as the final security barrier. Attackers can hire human solvers or use automated solving services.

## 8. MFA and passkeys reduce the impact of exposed passwords

Credential stuffing succeeding at the password step does not have to succeed at the subsequent authentication step.

### MFA

MFA requires multiple independent factors per policy. When a password is exposed, the attacker still needs the additional factor.

However, protection varies by method:

- TOTP can be phished or relayed in real time.
- SMS OTP carries risks of SIM swap, interception, and phishing.
- Push approval can be abused via MFA fatigue if users are repeatedly pressured to approve.
- Security keys or WebAuthn passkeys provide phishing resistance by binding to the RP ID/origin when implemented properly.

MFA must be enforced across all critical login paths, including web, mobile, admin APIs, legacy protocols, and recovery. A secondary endpoint that skips MFA can become a bypass for attackers.

### Passkeys and WebAuthn

Passkeys rely on public/private key pairs. The private key is protected by the authenticator; the server stores the public key and verifies challenge signatures. WebAuthn binds assertions to the RP ID and origin, making credential use on a different phishing site much harder than passwords/OTPs.

To reduce credential stuffing:

- Prefer passkeys as the primary login method when supported by the product.
- Require user verification per policy for sensitive operations.
- Protect passkey registration, replacement, and deletion with step-up authentication.
- Do not let a weaker password fallback undermine anti-phishing policy.
- Maintain secure lost-device and recovery processes.

Passkeys do not mean an account cannot be taken over: attackers can still abuse recovery, compromised devices, stolen session cookies, or compromised support accounts.

## 9. Checking for already-exposed passwords

One preventive measure is rejecting new passwords if they appear in lists of common passwords or known breach data.

### When to check?

- When a user creates an account.
- When setting or changing a password.
- During password reset after an incident.
- During policy-driven credential review campaigns, using privacy-preserving processes.

### How to implement

- Prefer a managed internal corpus or a checking service with data-protection mechanisms.
- A k-anonymity protocol can be used: the client sends a partial hash prefix to the service, then compares suffixes client-side. Do not send plaintext passwords to third parties.
- Use TLS, restrict logging, and do not store passwords or full hashes in telemetry.
- Evaluate the source, freshness, and coverage of the breach corpus.
- If an external check service is unavailable, apply a defined fallback; never silently treat every password as safe.

### What not to do

- Send plaintext passwords to analytics or logs.
- Send intact passwords to an unapproved service.
- Automatically force users to rotate passwords periodically without evidence or policy requirements.
- Reject a password solely because it is on a common list without explaining how to choose a stronger one.
- Treat presence in a breach corpus as proof that a specific account was definitely taken over.

Password screening helps reduce selection of known-weak or leaked passwords. It does not replace MFA, rate limits, and monitoring.

## 10. Protecting login endpoints and error responses

Login endpoints are where attackers test large batches of credential pairs. Responses must limit account enumeration and avoid leaking internal details.

### Consistent responses

For invalid credentials, avoid clearly distinguishing between:

- Username does not exist.
- Username exists but password is wrong.
- Account is locked.
- Account is suspended.
- Account is not yet activated.

Messages can use a generic phrase such as "Invalid login credentials or the account cannot currently sign in." However, legitimate users need a support channel after verifying identity.

### Timing and side channels

- Avoid pronounced response time differences between existing and nonexistent usernames.
- Do not return stack traces, SQL errors, or credential policy details.
- Do not place intact usernames/emails into unprotected logs.
- Limit response sizes and request concurrency.
- Use TLS and protect cookies/sessions.
- Implement CSRF protection appropriate to the application architecture.

Consistent responses do not mean every case must share the exact same HTTP status if doing so breaks protocols; balance security, operability, and user experience.

### Do not lock accounts based on a single source

Combine multiple dimensions and avoid long-term lockouts caused by failed attempts. Challenges or temporary delays can be escalated before requiring recovery flows.

## 11. Detecting credential stuffing through telemetry

A campaign typically leaves system-wide patterns rather than appearing on just one account.

### Key metrics

| Metric | Meaning | Anomaly signal |
| --- | --- | --- |
| Failed login rate | Rate of failed logins. | Sharp increase over baseline. |
| Success-after-failure | Successful login after multiple attempts. | Potentially a valid credential found. |
| Distinct accounts per source | Distinct accounts from an IP/ASN/device. | One source probing many usernames. |
| Sources per account | Number of IPs/ASNs/devices trying the same account. | Distributed attack against one subject. |
| Credential reuse signal | Credential pair attempted or detected in breach corpus. | Potentially related to leaked data. |
| Post-login changes | Recovery change, authenticator added, API key created. | Suspicious post-login behavior. |
| Session anomalies | Multiple new sessions, location/device shifts. | Possible account takeover or token theft. |
| MFA challenge outcomes | Challenges sent, denied, timed out, or approved. | MFA fatigue or fallback abuse. |

### Correlating pre- and post-login events

An account logging in successfully after many attempts from multiple sources can be more noteworthy than a normal successful login. After login, monitor sensitive changes such as recovery email, phone number, passkeys, MFA, API keys, permissions, and trusted devices.

Do not monitor failures alone. Credential stuffing aims for successes; anomalous success events are a critical part of detection.

### Secure telemetry

- Use pseudonymized account identifiers or keyed hashes for analytics.
- Do not log passwords, OTPs, recovery codes, cookies, or tokens.
- Restrict access to IP/device signals and set appropriate retention.
- Record policy/model versions to explain decisions.
- Protect audit logs against unauthorized modification/deletion.
- Synchronize clocks to correlate events across services.

## 12. Risk-based authentication and adaptive response

Risk-based authentication (RBA) combines signals about device, network, location, behavior, velocity, and authentication context to adjust verification levels.

Examples:

- Login from a registered device with a valid passkey and no abuse signals: allow per policy.
- Many usernames tried from the same source at high velocity: rate-limit or challenge.
- An account has an unusual successful login and then requests changing the recovery email: step-up or hold the action.
- An old session is used to change an authenticator: require fresh authentication, potentially with a phishing-resistant method.

### Do not confuse risk score with assurance

- **Risk score** evaluates whether a request is anomalous or poses abuse risk.
- **Authentication assurance** describes the level of authentication evidence achieved.
- **Authorization** decides what a subject may do on a specific resource.

A low risk score cannot make an invalidly signed token valid. A strong passkey assertion does not automatically grant administrative privileges. Policy must check each layer in order.

### Appropriate actions

| Situation | Candidate actions |
| --- | --- |
| A few scattered failures, no other signals | Monitor without causing excessive disruption. |
| High attempt velocity from one source | Rate-limit or challenge. |
| Many accounts probed from many sources | Analyze by ASN/device/tenant, bot mitigation, and adaptive challenge. |
| Correct password but unusual device/context | Phishing-resistant step-up and post-login monitoring. |
| Invalid or revoked token/session | Deny. |
| Strong indicators of account takeover | Revoke sessions/tokens, protect recovery, and open incident workflow. |

## 13. Protecting password reset and account recovery

After a password is exposed, attackers may attempt to reset the password or hijack the recovery channel. A strong login endpoint with weak recovery is still easy to bypass.

### Required controls

- Responses do not reveal whether an email/username exists.
- Recovery tokens are random, have sufficient entropy, short expiry, and single-use.
- Tokens are bound to the exact account and purpose; do not reuse them for login or email changes.
- Changing recovery channels requires re-authentication or an appropriate proof-of-control flow.
- Notify previously registered channels before changes take effect if policy requires.
- Separate rate limits for reset requests, OTP sends, and verification attempts.
- Do not allow recovery to bypass an active suspension or account hold.
- After recovery, revoke old sessions/tokens per policy and re-evaluate authenticators.

### Once a password is confirmed compromised

Users can be required to change passwords, but verify before forcing a reset so attackers cannot use this flow to lock out account owners. Upon successful reset:

1. Record the credential change event.
2. Revoke or rotate sessions/refresh tokens per policy.
3. Inspect recently changed authenticators and recovery channels.
4. Send a security notification over a trusted channel.
5. Require step-up before sensitive actions if residual risk remains.

Never send new passwords over email or chat. Users must create new secrets themselves over a secure channel.

## 14. Responding after detecting a potentially compromised login

Detecting a successfully used credential pair requires a clear response process.

### Suggested response workflow

1. **Triage:** identify accounts, tenants, timestamps, sources, endpoints, and related events.
2. **Contain:** restrict risky actions, revoke suspicious sessions or refresh tokens, and block automation by appropriate sources.
3. **Verify:** verify with the account owner via previously registered channels, not relying on recently altered email/phone details.
4. **Recover:** require changing exposed credentials, revoke unrecognized authenticators, and restore recovery channels.
5. **Revoke:** terminate related sessions, tokens, and grants per incident scope.
6. **Review:** inspect changes to data, permissions, API keys, passkeys, devices, and post-login activity.
7. **Notify:** clearly communicate the event, required user steps, and support channels.
8. **Learn:** update rules, thresholds, breach screening, and test cases based on investigation findings.

### Do not overreact

Do not automatically suspend in bulk every account that experienced a failed login. Credential stuffing can test a victim's credentials without proving the account was taken over. Distinguish:

- Account targeted: account appeared in the tested list.
- Authentication failed: no evidence the attacker successfully logged in.
- Authentication succeeded under suspicious context: requires further investigation.
- Confirmed takeover: evidence of unauthorized access or attacker-initiated changes.

Response levels must match evidence and impact.

## 15. Defense architecture for a login service

~~~mermaid
flowchart TD
    R["Login request"] --> E["Edge / WAF / bot controls"]
    E --> L["Login service"]
    L --> V["Validate input and account policy"]
    V --> C["Credential verifier"]
    C --> S["Signal collector"]
    S --> D["Device / network / velocity / history"]
    S --> A["Authentication context"]
    D --> P["Risk and policy engine"]
    A --> P
    C --> P
    P --> Q{"Decision"}
    Q -->|"Deny"| X["Reject safely"]
    Q -->|"Rate limit / challenge"| H["Throttle or challenge"]
    Q -->|"Step-up"| U["MFA / passkey verification"]
    Q -->|"Allow"| T["Create rotated session"]
    U --> W["Verify new evidence"]
    W --> P
    T --> M["Session and token controls"]
    M --> O["Audit and monitoring"]
    H --> O
    X --> O
~~~

### Reference processing sequence

1. Edge checks TLS, request size, bot signals, and aggregate limits.
2. Login service normalizes the identifier and applies multi-dimensional rate limits.
3. Credential verifier checks the password hash or registered method.
4. System evaluates account status, credential state, and authentication context.
5. Risk engine combines signals by source/freshness/provenance.
6. Policy selects allow, challenge, step-up, hold, or deny.
7. On success, server rotates the session ID and issues session/tokens per policy.
8. Record secret-redacted audit events and trigger post-login monitoring.

Do not let the risk engine override credential errors, signature failures, or account status. Challenges also do not replace credential verification.

## 16. Practical example: Learning Platform

Learning Platform serves learners, instructors, and support staff. An external e-commerce service suffers a data breach containing some emails also used on the learning platform.

### Attack wave

- Bots send many login requests with leaked emails/passwords.
- Traffic is distributed across many IPs.
- Some requests fail; some password pairs still match due to reuse.
- Successfully logged-in accounts begin accessing profiles, changing recovery emails, and adding devices.

### Defense

1. Edge detects velocity and distinct account counts per IP/ASN/device.
2. Login service applies rate limits per account and across other dimensions.
3. Accounts with valid passwords but unusual context must step up.
4. Passkeys are preferred for sensitive operations; password fallback cannot bypass policy.
5. Recovery changes or adding authenticators require fresh authentication and notification over old channels.
6. Monitoring detects success-after-failure and post-login account changes.
7. Security team revokes sessions/tokens for accounts with evidence of takeover, assists credential resets, and investigates accessed data.

### Expected outcomes

- Bot traffic is slowed or challenged.
- Exposed passwords are insufficient to bypass strong authentication.
- Recovery does not become a bypass path.
- Taken-over accounts are isolated and recovered.
- Legitimate users changing networks or devices are not automatically locked out solely due to a single unfamiliar signal.

## 17. Testing credential stuffing defense

| Scenario | How to test | Expected result |
| --- | --- | --- |
| One account tried with many passwords | Send multiple failures in a short window. | Per-account rate limit/progressive delay; no easily DoS-able long-term lockout. |
| One IP trying many accounts | Use multiple usernames in a test environment. | Detect distinct-account velocity and apply bot controls. |
| Distributed credential stuffing | Distribute requests across many IPs/ASNs. | Detected via account/device/tenant/global patterns, not IP alone. |
| Valid credentials from unfamiliar device | Use a valid password with a new device/context. | Step-up or policy challenge before issuing a session. |
| Incomplete MFA | Valid password but OTP/passkey challenge fails. | Do not create an authenticated session. |
| Passkey assertion wrong origin | Use an assertion mismatching RP ID/origin. | Rejected. |
| Legacy login bypass | Try secondary protocol/endpoint without MFA. | All access paths protected by the same policy or disabled. |
| Breached password at registration | Choose a password present in the test corpus. | Rejected or user required to choose another secret per policy. |
| Breach-check provider unavailable | Trigger provider timeout in test. | Defined fallback applies; no logging or sending plaintext passwords. |
| Account enumeration | Compare responses for nonexistent username vs. wrong password. | Account state not revealed through obvious responses/timing. |
| Reset enumeration | Attempt reset for existing and nonexistent emails. | Consistent external response. |
| Recovery token replay | Use an already-used reset token. | Reject reuse. |
| Recovery bypass suspension | Attempt recovery while account is suspended. | Does not bypass suspension state. |
| MFA fatigue | Send multiple push requests. | Rate limits, context, and notifications apply; repeated approvals are not blindly treated as safe. |
| Success-after-failure | Generate a failure sequence followed by an anomalous successful login. | Emits signal and checks post-login behavior. |
| Post-login account change | Attempt email change, passkey addition, or API key creation right after risky login. | Step-up, hold, or review per policy. |
| Session fixation | Retain a session ID before login. | Session ID is rotated upon successful authentication. |
| Token/session revocation | Revoke session/token after confirming takeover. | Subsequent requests rejected within SLA. |
| Trusted proxy headers | Send forged X-Forwarded-For from client. | Only trust headers from configured proxies. |
| Shared NAT | Multiple legitimate users behind the same IP. | No bulk lockouts; policy combines multiple dimensions. |
| Monitoring privacy | Inspect logs and telemetry. | Does not store passwords, OTPs, cookies, tokens, or recovery secrets. |

## 18. Implementation checklist

- [ ] Credential stuffing distinguished from brute force, password spraying, phishing, and replay.
- [ ] Passwords stored using a dedicated password hashing function, unique salts, and appropriate cost.
- [ ] Password screening enabled at password creation/change with data-protection safeguards.
- [ ] No plaintext passwords or secrets sent to logs/analytics.
- [ ] Rate limiting per account, IP, ASN, device, endpoint, tenant, and system-wide as appropriate.
- [ ] Progressive delay/challenges implemented and lockout denial of service mitigated.
- [ ] Bot mitigation not treated as proof of identity.
- [ ] MFA enforced across all critical login paths.
- [ ] Passkeys/WebAuthn preferred and password fallback protected.
- [ ] Controls in place for legacy protocols, mobile/API, and service accounts.
- [ ] Login/reset/recovery responses limit account enumeration.
- [ ] Recovery tokens have entropy, expiry, single-use, and purpose binding.
- [ ] Recovery/authenticator changes require proper authentication and notifications.
- [ ] Session IDs rotated; sessions/refresh tokens have revocation mechanisms.
- [ ] Telemetry tracks failed attempts, success-after-failure, and post-login changes.
- [ ] Risk score distinguished from authentication assurance and authorization.
- [ ] Incident playbook exists to triage, contain, verify, recover, revoke, and notify.
- [ ] False positives/negatives, challenge rates, and user impact measured.
- [ ] Logs, retention, and access controls protect privacy.
- [ ] Tests cover distributed traffic, shared NAT, recovery, legacy bypass, and token revocation.

## 19. Self-check

**Question 1.** How does credential stuffing differ from brute force?

**Answer:** Credential stuffing uses username/password pairs leaked elsewhere; brute force tries many passwords to find the right one. Credential stuffing typically has a low valid-request rate, yet a portion can log in immediately.

**Question 2.** Why doesn't strong password hashing stop credential stuffing?

**Answer:** Attackers submit the leaked password to the login endpoint. The server hashes and compares it just like a normal login; a matching password is still accepted without additional controls.

**Question 3.** Is IP-only rate limiting enough?

**Answer:** No. Attackers can distribute IPs, while legitimate users may share NAT. Account, IP/ASN, device, endpoint, tenant, and system-wide controls must be combined.

**Question 4.** Why can long-term lockout after a few wrong attempts be dangerous?

**Answer:** Attackers can deliberately enter wrong attempts to lock victims' accounts, creating a denial of service. Rate limits, delays, challenges, and controlled recovery should be combined.

**Question 5.** Does CAPTCHA prove the request sender is the account owner?

**Answer:** No. Challenges only help assess or slow automation; credential and authentication context verification are still required.

**Question 6.** Does MFA completely eliminate credential stuffing?

**Answer:** No. MFA reduces the chance that a leaked password alone suffices to sign in, but phishing, MFA fatigue, weak recovery, legacy endpoints, and session theft can still be exploited.

**Question 7.** Why do passkeys have an advantage against phishing?

**Answer:** WebAuthn binds assertions to the RP ID/origin and private keys are protected by the authenticator. A spoofed site on a different origin cannot easily request a signature usable at the real RP.

**Question 8.** Should password screening send plaintext passwords to external services?

**Answer:** No. Use an internal corpus or privacy-preserving mechanisms such as k-anonymity, and do not log passwords/full hashes into telemetry.

**Question 9.** Should a successful login after multiple failures automatically prove account takeover?

**Answer:** No. It is a signal requiring investigation alongside device, network, authentication context, and post-login behavior. Accounts should not be automatically locked solely on a single pattern.

**Question 10.** After confirming account takeover, is requiring a password change alone sufficient?

**Answer:** Not yet. Associated sessions/tokens must be revoked, altered authenticators/recovery channels inspected and revoked, post-login activity reviewed, the user notified, and fresh sessions issued after recovery.

## Takeaways

**Credential stuffing** exploits reuse of username/password pairs leaked from another service. Password hashing protects stored data but does not stop attackers from testing a valid credential pair at the login endpoint. Defense requires combining multi-dimensional rate limiting, bot mitigation, password screening, MFA/passkeys, risk-based authentication, recovery protection, and monitoring both pre- and post-login.

Do not lock accounts long-term solely on failure counts, do not treat CAPTCHA/IP/device fingerprints as proof of identity, and do not allow recovery or legacy endpoints to bypass MFA. When signs of takeover appear, verify, revoke sessions/tokens, remediate credentials and authenticators, protect recovery channels, investigate post-login changes, and notify via trusted channels. **The goal is to ensure exposed credentials are not enough to take over an account, while keeping login and recovery safe for legitimate users.**
