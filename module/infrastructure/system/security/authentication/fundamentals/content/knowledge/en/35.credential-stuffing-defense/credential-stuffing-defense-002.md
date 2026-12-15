# Password spraying — Detecting and defending against password spraying attacks

An organization has several thousand employee accounts. An attacker knows a public email list and tries the same common password or a seasonal variant across many accounts. Rather than trying hundreds of passwords on one account, the attacker tries only one or two passwords per account and then rotates IPs, devices, or time intervals. This approach can evade simple per-account lockout thresholds, yet still produces an anomalous failure pattern when viewed across the entire system.

**Password spraying** is a password guessing attack in which an attacker tries a small number of passwords across many different accounts. The goal is to find an account with a weak or default password while keeping the attempt count per account low. This is a distributed form of password guessing; it differs from brute force focused on one account and from credential stuffing that uses username/password pairs leaked from other services.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, this lesson helps learners understand password spraying behavior, distinguish it from other credential attacks, design multi-dimensional telemetry and detection, mitigate without causing widespread false lockouts, and handle incidents after signs of compromise appear. The focus is coordinating password policies, rate limiting, phishing-resistant MFA, passkeys, legacy protocol controls, session protection, and response procedures.

## 1. What is password spraying?

In password spraying, the attacker typically has an account list and a small set of guessed passwords. They test each password across many accounts before moving to the next password. Illustrative example:

~~~text
Account A: password candidate 1 -> fail
Account B: password candidate 1 -> fail
Account C: password candidate 1 -> success
Account D: password candidate 1 -> fail
...
After a pause:
Account A: password candidate 2 -> fail
Account B: password candidate 2 -> fail
...
~~~

The attacker tries to keep attempts per account low to evade rules such as "lock after 5 wrong attempts." However, total failures across the tenant, domain, application, or system can be very large. A few accounts may be logged into successfully if users chose common passwords, default passwords, or reused passwords.

### 1.1. Distinguishing attack types

| Attack type | Data the attacker uses | Typical behavior pattern | Primary controls |
| --- | --- | --- | --- |
| **Brute force** | Many passwords for one account or a small set of accounts | Many consecutive attempts against the same identifier | Per-account throttling, delay, MFA, strong password verifier |
| **Password spraying** | A few passwords across many accounts | Few failures per account, but many accounts probed together | Tenant/global detection, candidate and distributed-source analysis |
| **Credential stuffing** | Username/password pairs leaked from elsewhere | Many distinct credential pairs tested against the target service | MFA, credential reuse detection, bot controls, risk-based authentication |
| **Password guessing** | Passwords predicted from user info or rules | May target one person or many people | Long passwords, blocklists, MFA, reducing public exposure |
| **Default credential abuse** | Default passwords or unchanged credentials | Focuses on newly installed devices, apps, or accounts | Mandatory default changes, unique secrets, inventory, and hardening |

Techniques can be combined. A campaign may start with password spraying, then use newly found valid credentials to access email, VPN, or cloud consoles. Therefore, detecting a successful login after a failure sequence can be more critical than merely counting failures.

### 1.2. Why is password spraying effective?

- Many users choose short, guessable passwords or seasonal variants.
- Passwords are reused between personal accounts and work accounts.
- Old accounts or service accounts are not properly managed.
- Some legacy protocols do not support MFA or bypass modern login policies.
- Account lockout rules look only at individual accounts rather than the whole tenant.
- Attackers distribute requests across many IPs, proxies, devices, or time intervals.
- Organizations have many applications and login portals with inconsistent policies.

Never assume every campaign uses a single password or the same IP. Real-world patterns can be slow, distributed, and altered to evade detection.

## 2. Attack model and surfaces to protect

Password spraying usually targets endpoints accepting passwords or protocols capable of password authentication:

- Web logins, mobile logins, and API authentication.
- VPNs, remote access gateways, and virtual desktops.
- Email, webmail, legacy mail protocols, and collaboration tools.
- Identity providers, federation gateways, and enterprise SSO.
- SSH, bastions, remote administration, and management systems.
- Internal applications with local accounts or separate password databases.
- Service accounts, automation accounts, and default credentials.

### 2.1. Impact chain

~~~mermaid
flowchart TD
    A[Collect account list] --> B[Select a few password candidates]
    B --> C[Distribute requests across accounts / sources / time]
    C --> D{Any account authenticated?}
    D -->|No| E[Change candidate or continue campaign]
    E --> C
    D -->|Yes| F[Take over login session]
    F --> G[Attempt access to email / VPN / other apps]
    G --> H[Steal data or escalate privileges]
    H --> I[Persistence / abuse / lateral movement]
~~~

Every step creates a detection opportunity:

1. Many accounts probed within the same timeframe.
2. Failure rates spiking abnormally by application or tenant.
3. Several accounts receiving failures from multiple networks or devices.
4. One account succeeding after many other accounts failed from the same signal cluster.
5. Successful login from a new source, unfamiliar device, or anomalous location.
6. Post-login activity such as creating forwarding rules, adding MFA factors, bulk data access, or minting tokens.

### 2.2. Password spraying is not just a login form problem

A system may have multiple parallel authentication paths. If web SSO requires MFA but a legacy protocol or admin endpoint still accepts password-only login, attackers can choose the weakest path. Inventory all authentication methods, accounts, tenants, applications, and protocols; every password endpoint must be covered by policy and telemetry.

## 3. Detection: looking across multiple dimensions

A per-account failure counter is insufficient. Password spraying is better identified by correlating events across account, source, tenant, application, time, and outcome.

### 3.1. Key signals

| Signal | Why it helps | Limitations to keep in mind |
| --- | --- | --- |
| Many distinct accounts with login failures in a short window | Shows broad probing behavior | Internal events like password change waves can also cause spikes |
| Low attempts per account but high total account count | Matches spraying model | Attackers may slow down or split the campaign |
| One IP/ASN/device probing many accounts | May indicate automation or a shared source | NAT, corporate proxies, and carriers can be shared |
| Many IPs probing accounts in one tenant | Suggests a distributed campaign | Could be roaming users or testing systems |
| Within one window, many accounts receive the same failure type | Indicates shared candidate or automation | Do not infer attempted passwords from logs without secure data |
| One account succeeds after a failure sequence | Potentially a guessed credential | Legitimate users can also mistype and then succeed |
| Login success from a new device/ASN after many failures | Increases suspicion when combined with other signals | A new IP/device alone does not prove compromise |
| Legacy authentication failure spike | Reveals weak or MFA-less password paths | Must be separated by application and protocol |
| Unusual MFA pushes after password success | Attacker may know the password and be probing MFA | Legitimate users may also sign in on new devices |
| Many accounts probed from a structured list | Suggests account enumeration/spraying | Staff lists or batch jobs can produce similar patterns |

### 3.2. Time windows and aggregation

Analyze multiple windows simultaneously:

- Short: a few minutes to detect bursts.
- Medium: one to several hours to detect slow-paced spraying.
- Long: one or multiple days to spot low-and-slow campaigns.

Do not merely count requests. Track:

- Distinct accounts probed.
- Failures per account.
- Distinct network sources, ASNs, devices, or clients.
- Failure/success ratios per tenant and endpoint.
- Temporal dispersion between requests.
- Share of new or privileged accounts targeted.
- Login success outcomes and post-login actions.

An illustrative heuristic might be: within 10 minutes, one tenant has many distinct accounts receiving failures, most accounts have only one or two attempts, and requests arrive from one or more sources with similar traits. This is a signal to investigate or apply adaptive controls, not a universal threshold for every organization.

### 3.3. Separating per-account and per-source signals

**Per account:**

- Password failure counts across multiple windows.
- Number of distinct IPs/ASNs/devices that probed the account.
- Login successes after failures.
- Account privilege, status, MFA methods, and device history.
- Recent password, recovery, or MFA changes.

**Per source:**

- Number of distinct accounts probed.
- Error ratio over total requests.
- Frequency of account/identifier rotation.
- User-agent/client fingerprints and automation indicators.
- ASN, hosting provider, proxy reputation, and network ranges.
- Consistency across requests and across multiple tenants.

**Per tenant/application:**

- Total distinct accounts targeted.
- Failure spikes by login endpoint or protocol.
- Legacy authentication events.
- MFA challenge and denial rates.
- Anomalous login successes and post-login actions.

Never use a single dimension alone to make decisions. Poor IP reputation is not enough to lock an account; one account with multiple failures is not enough to conclude spraying without context.

## 4. Telemetry and login data

Detection is only reliable when events are logged consistently across authentication points. An event may contain:

| Field | Meaning |
| --- | --- |
| `event_id` | Unique event identifier |
| `timestamp` | Server-side UTC timestamp |
| `tenant_ref` | Tenant/realm in reference form |
| `application_id` | Application or resource receiving authentication |
| `auth_protocol` | Web, OAuth/OIDC, VPN, legacy protocol, SSH, etc. |
| `method` | Password, passkey, MFA, certificate, etc. |
| `account_ref` | Pseudonymized account reference |
| `source_ref` | Network/device reference per policy |
| `outcome` | Success, failure, throttled, challenged |
| `reason_code` | Invalid credential, disabled, policy, timeout, etc. |
| `risk_policy_version` | Version of rules/model applied |
| `correlation_id` | Links requests and sessions without exposing secrets |

Do not log passwords, password hashes, OTPs, recovery codes, raw access tokens, session cookies, or full Authorization headers. Do not store password candidates in telemetry to prove multiple requests tried the same password. Event metadata and behavioral patterns can enable detection without storing secrets.

### 4.1. Pseudonymization

Emails and usernames are PII. When correlating accounts in a SIEM or data lake, use a stable pseudonymous identifier such as an HMAC of the normalized identifier with a server-managed key. Do not use a plain hash of an email as a pseudonym if it can be reversed via dictionary lookup.

Pseudonymization keys must be managed, access-restricted, and have a rotation plan. When rotating keys, the detection pipeline must know how to correlate data across key versions without losing investigation capability.

### 4.2. Trusting IPs and forwarded headers

If the application sits behind a reverse proxy/load balancer, do not accept X-Forwarded-For directly from internet requests as the real IP. Only trust forwarded headers from configured trusted proxies; strip client-injected values and normalize the chain to match the infrastructure. Otherwise, attackers can spoof IPs to evade rate limits or skew detection.

### 4.3. Aggregation query example

Illustrative SQL to find tenants experiencing password failures across many distinct accounts within a window:

~~~sql
SELECT
    tenant_ref,
    application_id,
    COUNT(*) AS failure_count,
    COUNT(DISTINCT account_ref) AS distinct_accounts,
    COUNT(DISTINCT source_ref) AS distinct_sources
FROM authentication_event
WHERE timestamp >= CURRENT_TIMESTAMP - INTERVAL '10 minutes'
  AND method = 'password'
  AND outcome = 'failure'
GROUP BY tenant_ref, application_id
HAVING COUNT(DISTINCT account_ref) >= :minimum_accounts
   AND COUNT(*) >= :minimum_failures;
~~~

This query is only an initial aggregation step. Production detection needs per-tenant baselines, multi-length windows, test-account exclusions, duplicate/retry handling, success-after-failure analysis, and dispersion scoring. Do not apply a fixed `minimum_accounts` across tenants of vastly different sizes.

## 5. Building detection logic and alerts

Good detection typically combines deterministic rules with baselines and behavioral analysis. Layers can start with:

1. **Burst rule:** many distinct accounts with password failures in a short period.
2. **Low-per-account rule:** low failures per account but high total accounts probed.
3. **Distributed-source rule:** many sources probing many accounts within the same tenant or application.
4. **Success-after-failure rule:** an account logging in successfully after a suspicious failure sequence.
5. **Privileged-target rule:** admin accounts, service accounts, or sensitive accounts being probed.
6. **Legacy-protocol rule:** anomalous failures or successes over MFA-less protocols.
7. **Post-auth rule:** after login success, unusual MFA factor additions, forwarding rules, tokens, consents, or data access.

### 5.1. Alerts should include context

A useful alert should answer:

- Which tenant and application are affected?
- How many distinct accounts were probed?
- How many requests, how many sources, and over what window?
- Did any accounts log in successfully?
- Are privileged or service accounts in the list?
- Which authentication methods and protocols were used?
- Were there MFA challenges, push denials, or factor changes?
- What automated actions were already applied?
- Who owns the investigation and what is the response SLA?

Alerts should not include passwords, OTPs, raw tokens, or full email lists unnecessarily. Use account references, masking, and controlled access paths for analysts.

### 5.2. Severity

| Level | Suggested situation | Response |
| --- | --- | --- |
| Informational | Single source with a few failures, no signs of spread | Record and monitor against baseline |
| Low/Medium | Multiple accounts probed but no successes or sensitive targets | Increase telemetry, apply throttle/risk challenges |
| High | Many accounts probed, suspicious success, or privileged targets | Incident triage, protect involved accounts, inspect sessions |
| Critical | Confirmed compromise, privileged account, or lateral movement behavior | Trigger incident response, containment, and coordinate SOC/IT/identity owners |

Severity must be based on impact and signal confidence. Do not turn every spike into a critical incident; alert fatigue causes analysts to miss real campaigns.

## 6. Rate limiting: multi-dimensional controls

Rate limiting is an important layer, yet IP-only rate limiting or locking accounts after a few wrong attempts both have weaknesses. Password spraying is specifically designed to evade simple thresholds.

| Control dimension | Measure | Risk if used alone |
| --- | --- | --- |
| Account | Progressive delay, temporary throttling, risk challenges | Attackers can deliberately lock/block victims |
| Source IP/network | Token bucket, concurrency cap, reputation | NAT/VPN/proxies cause legitimate users to share |
| Device/browser session | Track velocity and consistency | Fingerprints can be spoofed or reset |
| Tenant/application | Thresholds scaled to size and baseline | One tenant must not starve other tenants |
| Global service | Protect CPU, database, password hash verifiers, and IdP dependencies | Overly low threshold causes widespread DoS |
| Account cluster | Detect many accounts probed by the same source or source cluster | Requires correlation data and pseudonymization |

### 6.1. Progressive throttling

Instead of permanently locking an account after a number of failures:

- Increase delay after consecutive failed attempts.
- Limit concurrent requests for the same account.
- Apply temporary throttles with TTL and self-recovery.
- Require additional verification when risk is high.
- Allow legitimate users to proceed through a secure support channel.
- Monitor so attackers cannot exhaust resources by generating millions of throttle keys.

Delays must be enforced server-side and distributed consistently. Do not let one node hold an in-memory counter while attackers rotate requests across multiple instances.

### 6.2. Avoiding account lockout DoS

If every wrong password locks an account, an attacker only needs employee emails to disrupt work. Prefer temporary throttling, step-up, safe notifications, and campaign detection. For high-risk accounts, stricter policies may be used, but unlock/recovery processes must resist social engineering.

### 6.3. Per-tenant rate limiting

A large tenant and a small tenant should not share the same absolute threshold. Baselines can be based on:

- Number of active accounts.
- Normal login rate by hour/day.
- Number of enabled applications and protocols.
- Peak seasons or legitimate login events.
- Historical password failure rate.

Thresholds need global guardrails so a misconfigured tenant cannot affect shared infrastructure.

## 7. Password policies and credential hygiene

Rate limits only slow down password attempts. Password policies reduce the probability that a common candidate succeeds.

- Require sufficiently long passwords and allow passphrases; do not force hard-to-remember complexity rules that push users toward predictable variants.
- Block common passwords, default passwords, and known compromised passwords using an appropriate blocklist.
- Do not mandate unconditional periodic password rotation without signs of compromise or specific policy requirements; overly frequent forced changes produce predictable password patterns.
- Force default password changes upon account provisioning or system deployment.
- Disallow passwords matching the username, organization name, or easily guessable default strings.
- Use dedicated password hashing such as Argon2id, scrypt, or bcrypt with benchmarked and updated parameters.
- Use a unique salt per password; protect the pepper if used.
- Never store or transmit plaintext passwords outside the verification moment over a TLS channel.
- Discourage work passwords from being reused on personal services through guidance, SSO, and passkeys.

### 7.1. Credential reuse and breach screening

Credential stuffing uses passwords leaked from other services; password spraying typically guesses a handful of common candidates. The two attack types can overlap. Screening new passwords against compromised password lists reduces risk, but never send user passwords to external services unprotected. Choose privacy-preserving mechanisms such as k-anonymity or an updated internal list, and evaluate false positives.

Never log passwords to analyze campaigns. To study credential abuse, use event outcomes, account pseudonyms, sources, and timestamps; keep password verifiers secret.

## 8. MFA, passkeys, and reducing the value of guessed passwords

If an attacker guesses a password but the account has properly configured MFA, the password alone is usually insufficient to establish a session. However, MFA quality and recovery determine real-world effectiveness.

### 8.1. MFA by phishing resistance

| Method | Effect | Limitations |
| --- | --- | --- |
| SMS/voice OTP | Adds a factor via phone number | SIM swap, interception, phishing, and code forwarding |
| TOTP app | Independent of SMS; useful across many apps | Codes can be phished/replayed within validity window |
| Push approval | Adds confirmation on device | Push fatigue and habitual approval |
| Number matching / context-rich push | Reduces accidental approvals and push fatigue | Can still be tricked if users ignore context |
| Security key / WebAuthn passkey | Phishing-resistant via origin/RP binding | Requires enrollment, recovery, and compatible devices |
| Certificate-based authentication | Binds identity to keys and devices/workloads | Complex PKI, private key, revocation, and enrollment management |

Prefer phishing-resistant MFA such as passkeys/WebAuthn or security keys for privileged accounts and high-consequence systems. SMS or TOTP can still be useful as supplementary layers in appropriate contexts, but should not be labeled phishing-resistant.

### 8.2. Passkeys do not make password policy disappear overnight

If an account still has password fallback, attackers can continue spraying the password endpoint. You must:

- Disable password authentication when no longer needed and secure alternative recovery exists.
- If keeping fallback, enforce equivalent rate limits, risk detection, and MFA policies.
- Never allow weaker password fallback on APIs, VPNs, or legacy endpoints.
- Notify on new passkey registrations and require reauthentication to add/remove credentials.

### 8.3. MFA fatigue after guessing a password

Attackers can try passwords across many accounts; if one password succeeds and triggers push notifications, they may flood approval requests. Systems should:

- Limit the number of pushes within a time period.
- Display clear context: application, approximate location, device, and timestamp.
- Use number matching or challenge binding.
- Provide a report/deny suspicious request button.
- Automatically pause pushes on spam and direct users to support channels.
- Record push denied/reported events as detection signals.

Never send unlimited pushes after a correct password; doing so turns MFA into a DoS and social engineering channel.

## 9. Blocking weak authentication paths and legacy protocols

A strong SSO policy does not protect accounts if another endpoint still accepts passwords without MFA or complete logging.

Perform an inventory and remediate:

- Disable legacy authentication no longer needed by the business.
- Block basic authentication or protocols lacking MFA support whenever possible.
- Route VPN/remote access through the identity provider and modern policies.
- Use certificates or workload identities for services rather than shared static passwords.
- Remove default, unowned, and unused accounts.
- Restrict privileges and network access for service accounts.
- Do not let internal endpoints skip rate limits just because requests come from a private network.
- Audit every application with a local password store or standalone login.

If an old protocol cannot yet be turned off, isolate it via network policies, source allowlists, dedicated credentials, heightened monitoring, and a migration plan with a deadline. "Internal network" is not a sufficient trust boundary for password requests.

## 10. Conditional access and risk-based authentication

Risk-based authentication combines multiple signals to decide whether to allow, throttle, step-up, or block. A policy can evaluate:

- Account privilege and resource sensitivity.
- Managed device status, device posture, and session integrity.
- Location/ASN as a signal, not identity proof.
- Historical login behavior.
- Password failure patterns per account/tenant/source.
- MFA strength and authentication age.
- Legacy protocols or non-compliant clients.
- Post-login actions and transaction risk.

### Policy examples

| Situation | Appropriate action |
| --- | --- |
| One account mistypes once on a familiar device | Allow bounded retry |
| Multiple accounts in a tenant probed from a source cluster | Throttle source/campaign, alert SOC |
| Distributed sources probing many accounts | Apply tenant/global detection and adaptive challenge |
| Admin account logs in with password from unfamiliar device after campaign | Block or require phishing-resistant step-up and extra checks |
| Account succeeds after many failures, then enrolls a new MFA factor | Treat as high risk, hold privileges restricted, and investigate |
| Legacy protocol receives burst failures | Block/disable per policy and inspect probed accounts |

Do not let an opaque risk score silently replace transparent policy. Document features, thresholds, actions, versions, and analyst overrides. A traveling user or VPN user should not be denied based solely on a single geolocation signal.

## 11. Handling detected password spraying

When an alert fires, determine whether it is a real campaign or a legitimate event such as a batch migration, internal test, or user errors. If signs of compromise exist, prioritize scoped containment.

### 11.1. Triage

1. Identify tenant, application, protocol, and start time.
2. Count distinct accounts probed and classify regular, admin, and service accounts.
3. Identify sources, ASNs, devices, clients, and dispersion.
4. Check for login successes during or after the campaign.
5. For successes, inspect MFA outcomes, session issuance, devices, tokens, and post-login activity.
6. Identify any password endpoints lacking MFA/rate limits/telemetry.
7. Compare against operational changes, tests, or legitimate login surges.

### 11.2. Containment

- Throttle or block sources/clusters once sufficient evidence exists; avoid broad blocks impacting legitimate users.
- Escalate challenges or require phishing-resistant MFA for targeted accounts.
- Temporarily restrict accounts with suspicious login successes, especially privileged accounts.
- Revoke sessions and refresh tokens of compromised accounts.
- Reset passwords for confirmed or evidenced compromised accounts; do not mandate bulk resets solely due to failures.
- Inspect and remove attacker-added MFA factors, app passwords, forwarding rules, OAuth grants, or recovery channels.
- Disable the exploited legacy protocol or credential path if possible.
- Preserve audits, events, and evidence for investigation.

### 11.3. Eradication and recovery

- Determine which accounts had exposed passwords and whether passwords might be reused elsewhere.
- Require new passwords not present in blocklists/breach lists per policy.
- Re-enroll or re-verify passkeys/security keys for high-risk accounts.
- Revoke old credentials and sessions; rotate service account secrets if affected.
- Review privileges, mailbox rules, delegated access, API tokens, and persistence mechanisms.
- Notify users via trusted channels and provide reporting instructions.
- Monitor for recurrence across multiple time windows after containment.

### 11.4. Do not overreact

A wave of password failures does not prove every account was compromised. Unwarranted bulk password resets cause disruption, spike help desk load, and push users toward unsafe habits. Categorize accounts:

- Accounts only probed with no successes.
- Accounts with suspicious successes but unconfirmed compromise.
- Accounts with confirmed signs of compromise.
- Privileged or service accounts with high impact risk.

Apply proportionate measures and document the rationale.

## 12. Java/Spring: coordinating rate limits and campaign detection

The example below illustrates the processing structure. Services such as `DistributedRateLimiter`, `SprayDetector`, and `RiskPolicy` are abstractions; they must be implemented with distributed state stores, synchronized clocks, and pseudonymized telemetry.

~~~java
record LoginAttempt(
    String tenantId,
    String applicationId,
    String accountReference,
    String sourceReference,
    String deviceReference,
    Instant occurredAt
) {}

AuthenticationResult authenticatePassword(
        String tenantId,
        String applicationId,
        String identifier,
        char[] password,
        RequestContext context) {

    String accountRef = accountReferences.pseudonymize(
        tenantId, normalizeIdentifier(identifier)
    );
    String sourceRef = sourceReferences.fromTrustedProxyChain(context);
    String deviceRef = deviceReferences.fromValidatedSignals(context);

    LoginAttempt attempt = new LoginAttempt(
        tenantId, applicationId, accountRef, sourceRef,
        deviceRef, clock.instant()
    );

    // Apply multiple buckets; do not rely solely on IP.
    rateLimiter.checkGlobal(applicationId);
    rateLimiter.checkTenant(tenantId, applicationId);
    rateLimiter.checkSource(sourceRef);
    rateLimiter.checkAccount(accountRef);

    Account account = accountLookup.find(tenantId, identifier);
    PasswordVerification result =
        passwordVerifier.verifyOrRunDummy(account, password);

    AuthenticationOutcome outcome =
        result.matches() && accountPolicy.canSignIn(account)
            ? AuthenticationOutcome.SUCCESS
            : AuthenticationOutcome.FAILURE;

    eventPublisher.publish(attempt, outcome);
    SpraySignal signal = sprayDetector.observe(attempt, outcome);

    if (signal.isCampaignLikely()) {
        riskResponse.applyCampaignControls(signal);
    }

    if (outcome == AuthenticationOutcome.FAILURE) {
        return AuthenticationResult.genericFailure();
    }

    RiskDecision decision = riskPolicy.evaluate(account, context, signal);
    if (decision.requiresPhishingResistantStepUp()) {
        return AuthenticationResult.stepUpRequired();
    }
    if (decision.blocksAuthentication()) {
        return AuthenticationResult.denied();
    }

    return sessionIssuer.issueFreshSession(account, decision.assurance());
}
~~~

This is illustrative pseudocode; note the following:

- Account pseudonyms must use HMAC/securely managed keys; do not use plain email hashes.
- Only extract IPs from a configured trusted proxy chain.
- Nonexistent accounts must be handled so they do not leak account enumeration via response or noticeable timing.
- Rate limiters must be atomic/distributed; do not use a single instance's local counter as the sole control.
- Never publish passwords, hashes, OTPs, or raw assertions into events.
- Do not let synchronous detection time out logins; an event pipeline can be used alongside synchronous guardrails for critical throttles.
- When campaign detection is unavailable, apply a defined safe fallback—do not drop all rate limits.
- Only create a session after risk policy and MFA/step-up complete.

### 12.1. Event aggregation pseudocode example

~~~java
SpraySignal observe(LoginAttempt attempt, AuthenticationOutcome outcome) {
    WindowKey key = new WindowKey(
        attempt.tenantId(),
        attempt.applicationId(),
        clock.instant().truncatedTo(ChronoUnit.MINUTES)
    );

    counters.incrementFailuresIfNeeded(key, attempt, outcome);
    counters.addDistinctAccountIfNeeded(key, attempt, outcome);
    counters.addDistinctSourceIfNeeded(key, attempt, outcome);

    WindowStats stats = counters.readWindow(key);
    return baselineDetector.evaluate(
        stats,
        tenantBaseline.forTenant(attempt.tenantId()),
        detectionPolicy.currentVersion()
    );
}
~~~

A real implementation must handle sliding windows, duplicate events, late-arriving events, multiple regions, cardinality, retention, and privacy. Do not use raw identifiers as publicly queryable keys.

## 13. Common defense mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Locking only after N failures on one account | Password spraying keeps attempts per account low | Analyze distinct accounts per tenant/globally |
| Rate limiting only by IP | Attackers distribute across proxies; NAT causes false positives | Combine account, source, device, tenant, and global |
| Automatic permanent account lockout | Attackers can cause DoS against users | Progressive delay, temporary throttling, and recovery |
| Monitoring only web SSO | VPNs, legacy paths, or standalone apps still accept passwords | Inventory all authentication paths |
| Labeling SMS/OTP MFA as phishing-resistant | Attackers can still phish codes | Classify assurance accurately; prefer WebAuthn/security keys |
| Push without context/number matching | Push fatigue and accidental approvals | Number matching, rate limits, and report controls |
| Password policy only forcing character complexity | Users pick predictable patterns | Length, blocklists, password managers, and passkeys |
| Alerts counting only total failures | Misses distinct account counts and low-per-account patterns | Correlate by account/source/tenant/time |
| Alerts relying solely on IP reputation | Easily blocks VPN/NAT or misses distributed spray | Combine multiple signals and baselines |
| Trusting client-sent X-Forwarded-For | Attackers spoof sources to evade throttling | Only trust configured proxy chains |
| Resetting passwords organization-wide on failures alone | Disruption and increased help desk abuse | Separate failures, suspicious successes, and confirmed compromise |
| Not revoking sessions after compromise | Attackers keep using issued sessions | Revoke sessions/refresh tokens and inspect persistence |
| Not inspecting post-login activity | Misses suspicious mailbox rules, MFA factors, or OAuth grants | Post-auth monitoring and incident review |
| Service accounts sharing passwords | One guessed credential impacts many systems | Workload identities, certificates, or unique secrets |
| Logging identifiers/passwords | Creates another credential leak source | Pseudonymization and redaction |

## 14. Password spraying defense testing matrix

| Scenario | Expected outcome |
| --- | --- |
| One IP tries one password across many accounts | Tenant-level detector identifies distinct account count |
| Many IPs probe the same tenant at a slow pace | Long windows and correlation detect the distributed campaign |
| One account has many password failures | Account throttle engages without creating permanent lockout by default |
| Many accounts behind a corporate IP fail due to password change | Baselines/change windows reduce false positives; appropriate challenge may be required |
| One account succeeds after many suspicious failures | Emits high-risk signal and inspects session/post-auth |
| Admin account is sprayed | Stricter policy applied, high-priority alert |
| Legacy protocol receives failure burst | Alert and block/disable per policy |
| Attacker spoofs X-Forwarded-For | Proxy trust configuration strips untrusted values |
| Attacker distributes across many ASNs | Detection does not rely solely on IP |
| NAT puts many legitimate users on one IP | Does not lock all accounts based solely on IP |
| Campaign detector times out | Baseline rate limits remain active; fallback defined |
| Redis/rate-limit store loses connectivity | Service-protecting fallback applies; does not fail-open entirely |
| Nonexistent account is probed | Response and timing do not clearly leak account existence |
| Correct password but account requires MFA | No session created before step-up |
| MFA push spam after password success | Push limits, number matching, and denial/report logging |
| Passkey registered but password fallback still enabled | Password endpoint retains equivalent throttle/detection |
| Service account probed for password | Separate alert; source and privilege limits; evaluate migrating to workload identity |
| Credential compromise confirmed | Revoke sessions/tokens, remediate factors, and reset per scope |
| Legitimate user hits false positive | Safe review/unblock process with audited reason |
| Logs/events audited | Contain no passwords, OTPs, raw tokens, or session cookies |

### Practical scenario

An organization has 4,000 employees. Within 12 minutes, 1,100 accounts record at least one password failure; each account has only one or two wrong attempts. Requests come from multiple IPs and several hosting ASNs. Afterward, three accounts log in successfully from never-before-seen devices; one privileged account receives multiple MFA pushes and the user clicks Deny.

The system currently only locks accounts after 10 wrong attempts and limits 20 requests per IP per 5 minutes. Web SSO has MFA, but an older VPN gateway still permits password authentication.

**Task:** assess the campaign and design a response.

**Analysis guide:**

1. The pattern of many distinct accounts with few failures per account in a short window matches password spraying; multiple ASNs/IPs indicate likely distribution.
2. Inspect request sources, applications/protocols, and timestamps; verify forwarded headers come only from trusted proxies.
3. Prioritize investigating the three login successes: devices, sessions, MFA, tokens, mailbox rules, OAuth grants, and post-login activity.
4. For the admin account with denied MFA pushes, treat this as a high-risk signal; contact the user via a trusted channel and protect the account.
5. Throttle the campaign across tenant/account/source/global dimensions; do not lock all 1,100 accounts en masse based solely on failures.
6. Isolate or disable the legacy VPN password path and migrate to IdP/MFA or a stronger mechanism.
7. Revoke sessions/tokens and reset credentials for accounts with confirmed compromise; inspect unauthorized factors and recovery channels.
8. Monitor the campaign post-containment and review password policies, passkey adoption, and alert baselines.

## 15. Self-check questions

1. **How does password spraying differ from brute force?** Spraying tries a few passwords across many accounts; brute force typically tries many passwords on one account or a small set of accounts.
2. **How does password spraying differ from credential stuffing?** Spraying relies on a few password candidates; stuffing uses username/password pairs leaked from other services.
3. **Why is locking an account after N wrong attempts insufficient?** Attackers keep attempts per account low and distribute across many accounts.
4. **Why is tenant/global detection needed?** The overall campaign can be anomalous even if individual accounts or individual IPs have not crossed thresholds.
5. **Why does IP-only rate limiting cause problems?** Attackers can distribute sources; legitimate users may share NAT/VPNs.
6. **Which MFA offers stronger phishing resistance?** Passkeys/WebAuthn and security keys when configured with proper origin/RP binding; SMS/TOTP lack the same guarantee.
7. **What should be inspected after a suspicious login success?** Sessions/tokens, MFA factors, mailbox rules, OAuth grants, accessed data, and persistence behavior.
8. **Should an organization-wide password reset follow every spray alert?** No. Distinguish probed accounts, suspicious successes, and confirmed compromises; respond according to scope.

**Takeaway:** Password spraying tries to evade per-account counters by testing a few passwords across many users. Detect it via distinct accounts, source counts, tenants, applications, and time windows; coordinate multi-dimensional rate limits, password hygiene, phishing-resistant MFA, passkeys, and elimination of legacy authentication. When suspicious login successes occur, inspect sessions and post-login activity, revoke affected credentials, and respond based on evidence rather than bulk lockouts.
