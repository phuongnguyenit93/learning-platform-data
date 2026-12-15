# Online guessing

## 1. What is online guessing?

**Online guessing** is an attack type in which an attacker sends multiple authentication attempts to a live service with the goal of finding a valid password, PIN, OTP, or login secret. Unlike offline guessing against a stolen database copy, online guessing interacts directly with the login endpoint and must confront controls such as rate limits, MFA, bot detection, and risk monitoring.

Example: an enterprise portal permits login with email and password. An attacker tries thousands of common passwords against one account, or tries one common password across thousands of accounts. Without proper controls, the attacker can find accounts with weak passwords or overload the authentication system.

Online guessing is not merely sending many requests from one IP. Attackers can distribute requests across many network addresses, devices, proxies, or accounts; vary pacing and user agents; or combine leaked passwords with common guessing patterns. Therefore, defense must combine multiple signals and place limits at multiple levels.

In the `SECURITY_AUTHENTICATION_FUNDAMENTALS` module, online guessing is a direct threat to passwords, MFA, and account recovery. The defensive goal is to make online guessing difficult to scale, detect anomalous behavior, limit impact on legitimate users, and avoid creating a weaker bypass via OTP or recovery.

## 2. Distinguishing credential guessing attack types

Terms are often used interchangeably, yet tactics and defensive signals differ:

| Attack type | How it is carried out | Typical signals |
| --- | --- | --- |
| **Brute-force guessing** | Tries many different passwords for one account or a small set of accounts. | Many failures concentrated on a single principal or endpoint. |
| **Password spraying** | Tries a few common passwords across many accounts to avoid per-account lockout thresholds. | One password or small group of passwords tested across many principals. |
| **Credential stuffing** | Uses username/password pairs leaked from other services to log in elsewhere. | Many credential pairs, high failure rates, distributed devices/IPs, and some anomalous successes. |
| **Dictionary attack** | Uses wordlists or common passwords to guess. | Password patterns exhibiting popularity or predictable mutations. |
| **PIN/OTP guessing** | Tries short numeric codes or one-time codes within their validity window. | Multiple attempts within the same challenge or across consecutive challenges. |

Credential stuffing uses pre-existing credentials; password spraying and brute force primarily attempt to guess secrets. In practice, attackers may combine multiple types within one campaign.

### 2.1. Online guessing vs. offline guessing

**Online guessing** sends trials through the live authentication service. The server can count attempts, limit velocity, require MFA, or reject risky sources.

**Offline guessing** occurs when an attacker obtains password hashes or verifiers and tests guesses on their own machines. Login-endpoint rate limits cannot stop offline guessing. The primary defenses against offline guessing are slow password hashing with unique salts, properly tuned cost parameters, database protection, and a secret pepper if used by the architecture.

Do not confuse these two defense layers: rate limiting protects live online endpoints; properly configured Argon2id, scrypt, or bcrypt slows down password checks when verifiers are exposed.

## 3. Threat model and defense goals

An attacker may:

- Know the victim's email, username, or employee ID.
- Possess lists of common passwords, leaked passwords, or variants from personal data.
- Send requests from many IPs, ASNs, proxies, devices, or browser profiles.
- Pace attempt rates to stay beneath simple thresholds.
- Probe whether an account exists, is locked, or has MFA enabled.
- Pivot to OTP, password reset, recovery, or alternative login APIs when primary login is throttled.
- Use error messages, response times, and HTTP statuses to infer outcomes.

Defenses must achieve these goals:

1. Limit how many guesses can be made against a single principal and system-wide.
2. Identify distributed campaigns such as password spraying and credential stuffing.
3. Prevent attackers from easily locking out victim accounts.
4. Reduce guess success likelihood with MFA, passkeys, and breached-password screening.
5. Avoid revealing whether accounts exist or which factors are enrolled.
6. Protect auxiliary endpoints that could bypass login policies.
7. Preserve legitimate login experience and provide recovery processes when users are mistakenly limited.

No single control stops all variants. An IP blocklist can block a specific source but fails against botnets; hard lockouts stop guessing but enable denial of service; CAPTCHA raises automation costs but does not replace credential verification.

## 4. Surfaces that need protection

Rate limiting only the login form is not enough. Attackers can probe other endpoints or call APIs directly:

| Endpoint/flow | Risk |
| --- | --- |
| Password login | Brute force, spraying, stuffing, and account enumeration. |
| MFA challenge/TOTP | Guessing short codes, replay, or retrying across multiple challenges. |
| Push approval | MFA fatigue and flooding confusing prompts. |
| Password reset | Account probing, email/SMS sending abuse, and recovery channel hijacking. |
| Account recovery | Guessing recovery codes or exploiting weak support workflows. |
| Passkey fallback | Attackers forcing users onto weaker methods. |
| API/token endpoint | Testing credentials or client secrets via other protocols. |
| Enrollment endpoint | Adding attacker-controlled factors after bypassing a weak auth step. |

Endpoints can share a unified risk engine or quota policy. If the login endpoint is limited while password reset and MFA endpoints are unlimited, attackers can shift their attack load onto those paths.

## 5. Multi-dimensional rate limiting

**Rate limiting** restricts the number of attempts within a time interval. For online guessing, combine multiple dimensions rather than limiting solely by IP:

- **Per account/principal:** total failures or challenges within a window.
- **Per source IP/network:** limit velocity from a single source or network range.
- **Per device/session:** identify one device probing many accounts.
- **Per tenant/client:** protect an organization or application from resource exhaustion by a campaign.
- **Global service limit:** protect authentication systems and dependencies from overload.
- **Per challenge/factor:** limit attempts on specific OTPs, recovery codes, or challenges.

Each dimension counters a specific attack pattern. Per-account limits counter focused brute force; per-source limits slow down a single source; per-device and cross-account signals detect spraying; global limits protect the service against anomalous traffic spikes.

### 5.1. Windows and limiting algorithms

Common approaches:

| Approach | Characteristics | Notes |
| --- | --- | --- |
| Fixed window | Counts requests in fixed intervals. | Simple but can permit bursts at window boundaries. |
| Sliding window | Counts requests over a rolling interval. | Reflects velocity better but requires storing/estimating state. |
| Token bucket | Requests consume tokens; tokens refill at a steady rate. | Allows bounded bursts while controlling average rate. |
| Leaky bucket | Processes requests at a steady rate. | Useful for smoothing load; requires deciding whether to queue or reject. |

Choose algorithms based on latency requirements, scale, and operability. For authentication endpoints, failing fast when thresholds are exceeded is usually better than long queuing that lets attackers tie up resources.

### 5.2. Keying or hashing principal identifiers

To count per account before knowing whether a username is valid, the system can normalize the account identifier and derive a counting key using an HMAC with a server-side secret. That way, the rate-limit store does not need to hold raw emails/usernames.

Do not treat a client-supplied value as a trusted identifier if it can alter normalization. Ensure consistency in Unicode normalization, case handling, aliases, and tenant scope matching actual login rules.

## 6. Avoiding account lockout becoming denial of service

Locking an account after several wrong attempts can slow brute force, but it also allows attackers to intentionally enter wrong attempts to lock others' accounts. This is a form of denial of service.

Alternatives or complements:

- Progressive throttling based on failure counts.
- Short, bounded, self-expiring cooldowns.
- Per-account limits combined with source/device/global signals.
- Step-up or CAPTCHA per risk policy.
- Requiring phishing-resistant methods when signals are strong enough.
- Keeping accounts in normal login state while temporarily restricting sensitive actions when risk signals appear.
- Providing verified recovery support flows when legitimate users are mistakenly blocked.

If an account must be locked due to high risk, there must be a clear reason, duration, appropriate notification, and verified unlock path. Avoid indefinite lockouts driven solely by request counts from untrusted sources.

### 6.1. Progressive throttling

Conceptual policy example:

~~~text
After a few failures:
  apply a short cooldown for the principal

If failures continue:
  increase wait time up to a capped maximum
  evaluate source, device, and cross-account patterns

If high-risk signals appear:
  require step-up or escalate to review

Once cooldown expires:
  allow retries under normal quota
~~~

This is an example of logic, not fixed thresholds. Avoid exposing exact internal quotas externally, as attackers can pace themselves just beneath thresholds.

## 7. Detecting password spraying and stuffing

Counting failures on a single account is insufficient. Password spraying intentionally keeps attempts per account low while probing many accounts.

Signals to combine:

- One source or source cluster probing many principals in a short time.
- A password pattern appearing across many accounts (without storing raw passwords for analysis).
- Many accounts failing while sharing device, automation, or network traits.
- Failure rate spiking unusually above a tenant's or application's baseline.
- Some successful logins interspersed among large failure volumes.
- Many requests sharing unusually similar user agents, TLS/client fingerprints, or browser behaviors.
- Login attempts spanning multiple tenants or applications in the same timeframe.

Do not treat a single IP, ASN, user agent, or device as definitive proof of attack. Corporate networks, NAT, VPNs, and shared devices can make many legitimate users appear identical. The risk engine must combine signals, apply thresholds, and evaluate false positives.

### 7.1. Checking for exposed passwords

When users set or change passwords, the system can check whether the password appears on common password lists or in known breaches. The goal is to stop users from choosing secrets already known to attackers.

Checks must protect the password itself:

- Do not send plaintext passwords arbitrarily to third-party services.
- When using a breach-check service, evaluate its query-protection protocol, data policy, and provider.
- Do not log passwords or hashes capable of identifying passwords.
- Do not reject based solely on a small or outdated list; combine blocklists, length, and password guidance.

Checking breached passwords on set/change helps reduce future credential stuffing; it does not replace MFA, rate limiting, or detecting ongoing attacks.

## 8. MFA and passkeys reduce the value of password guessing

MFA adds an extra factor beyond passwords, making a correct password insufficient to complete login. However, effectiveness depends on factor type:

- **TOTP:** adds a possession factor, though codes can be phished/relayed within their validity window; requires attempt limits and replay protection.
- **Push approval:** vulnerable to MFA fatigue; display context, number matching, or explicit confirmation controls.
- **Security key/WebAuthn:** binds credentials to RP ID/origin, offering strong phishing resistance when properly implemented.
- **Passkey:** uses public-key credentials and user verification per policy; shares no password for attackers to replay across services.

MFA must not be deployed as an easily bypassed step. If an attacker only has to click "Use another method" to drop back to password-only, the fallback path becomes the primary target.

### 8.1. Protecting OTP endpoints

OTPs typically have much smaller value spaces than passwords. Therefore:

- Limit attempt counts per challenge and per account.
- Bind OTPs to the exact flow, purpose, and expiration.
- Consume successful codes once; reject replays.
- Issue new challenges per policy and prevent attackers from generating unlimited challenges for extra guesses.
- Do not leak whether a code was right or wrong in ways that aid account probing.
- Rate-limit SMS/email dispatches to prevent spam and cost abuse.

### 8.2. Do not skip passkeys when password fails

If an account has a registered passkey, the application may offer passkey sign-in per policy. However, do not reveal whether an account has a passkey before the user is verified at an appropriate level. For accounts requiring phishing-resistant authentication, never silently downgrade to password-only merely because a passkey is unavailable.

## 9. Preventing account enumeration

Account enumeration occurs when attackers can distinguish whether an account exists, does not exist, is locked, or has specific factors from system responses.

Controls:

- Use generic messages for unauthenticated failures before verifying identity.
- Avoid pronounced response time differences between existing and nonexistent accounts.
- Do not display "this email is not registered" on sensitive endpoints if doing so creates an oracle.
- Do not disclose factor counts, remaining recovery codes, or account lockout status.
- Apply rate limits even for nonexistent account hints.
- Keep detailed reason codes in access-controlled internal logs.

Generic messages do not mean refusing to help users. After verifying through an appropriate channel, the application can guide them through account recovery or contacting an administrator.

## 10. Rate limiting architecture in distributed systems

If the login service runs across multiple instances, in-memory counters on individual instances do not enforce system-wide limits. Attackers can spread requests so each instance sees only a small fraction.

A reference architecture:

~~~mermaid
flowchart TD
    C["Login request"] --> E["Edge / WAF"]
    E --> R["Shared rate-limit service"]
    R --> P["Risk and abuse signals"]
    P --> A["Authentication service"]
    A --> V["Credential verifier"]
    A --> S["Session service"]
    R --> L["Security telemetry"]
    P --> L
    A --> L
~~~

Implementation principles:

- Use a shared counter store or distributed quota mechanism with appropriate consistency.
- Update counters atomically so concurrent instances do not exceed quotas together.
- Set TTLs on counters so stale data expires automatically.
- Namespace keys to separate tenants, endpoints, principals, and sources.
- Bound input sizes before normalizing or computing HMACs.
- Include a global circuit breaker to protect the system when dependencies overload.
- Monitor latency and errors of the rate-limit service; define explicit behavior when unavailable.

For sensitive logins, if the rate-limit service fails, do not default to bypassing all limits. Conservative edge quotas or temporary rejection of some requests until state recovers can be used depending on availability requirements and threat model.

## 11. Rate limit decision pseudocode example

Conceptual snippet:

~~~ts
async function evaluateLoginAttempt(input) {
  const principalKey = hmacAccountKey(
    normalizeAccountIdentifier(input.account, input.tenantId)
  );
  const sourceKey = classifySource(input.ip, input.deviceSignals);

  const limits = await rateLimiter.consumeAtomically([
    { key: "principal:" + principalKey, policy: "login-principal" },
    { key: "source:" + sourceKey, policy: "login-source" },
    { key: "tenant:" + input.tenantId, policy: "login-tenant" },
    { key: "global:login", policy: "login-global" }
  ]);

  if (!limits.allowed) {
    await securityEvents.record("login.throttled", {
      tenantId: input.tenantId,
      requestId: input.requestId
    });
    return { allowed: false, reason: "throttled" };
  }

  return riskEngine.evaluate(input);
}
~~~

This is illustrative pseudocode. Production must avoid logging raw account identifiers into telemetry, validate inputs and tenants, protect the HMAC key, extract proxy IPs strictly from headers set by trusted edges, and ensure consistent counter updates. Never trust client-sent `X-Forwarded-For` if requests do not traverse a trusted proxy.

## 12. Monitoring and alerting

Systems should track:

- Login failure/success rates over time, by tenant, application, and method.
- Number of principals probed from a source or source cluster.
- Number of sources probing one principal.
- Password spraying or credential stuffing patterns across accounts.
- Wrong OTP attempts, newly generated challenges, and denied pushes.
- Throttling, cooldown, lockout, and false-positive counts.
- Unusual login success rates following a failure sequence.
- Traffic increases on password reset/recovery when primary login is blocked.
- Errors, latency, and saturation of the rate-limit service.

Alerts must distinguish broad incidents from a user mistyping a password a few times. Baselines per tenant, business hours, and authentication method can help; avoid overly sensitive thresholds causing alert fatigue.

When a campaign is detected, responses can include tightening throttling, requiring step-up, blocking sources with strong evidence, revoking suspicious sessions, requiring exposed password resets, and notifying affected users. Every action needs scope, duration, and rollback procedures to minimize impact on legitimate users.

## 13. User experience and handling false positives

Credential guessing controls can impact legitimate users, especially when many employees share NAT, users travel, or password managers autofill old secrets.

User experience should:

- Explain when users need to wait and keep wait times reasonable.
- Avoid disclosing exact internal thresholds or specific risk signals.
- Allow retries after cooldown without forcing account recreation.
- Provide verified recovery methods when mistakenly blocked.
- Support diverse accessibility needs; avoid relying solely on visual CAPTCHAs.
- Avoid forcing constant password changes without reason; overly frequent rotation drives predictable passwords.
- Provide a reporting channel if users receive login notifications they did not initiate.

Never automatically lock an entire tenant simply because one IP source records many failures; it may be a large NAT or a distributed attack campaign. Decisions must combine multiple signals and cap blast radius.

## 14. Common implementation mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Rate limiting only by IP | Attackers distribute sources to bypass limits. | Combine principal, source, device, tenant, and global quotas. |
| Counting only per account | Password spraying keeps attempts per account low. | Analyze cross-account and source/password patterns. |
| Hard-locking accounts after a few wrong attempts | Attackers can cause denial of service against victims. | Progressive throttling, cooldowns, and risk-based controls. |
| Storing rate limits in per-instance RAM | Multiple instances allow exceeding aggregate quotas. | Use shared counters or distributed quotas. |
| Leaving MFA/recovery endpoints unprotected | Attackers pivot to weaker secondary paths. | Enforce quotas and risk policies across all auth flows. |
| Non-one-time OTPs | Used codes can be replayed. | Atomic consumption and binding to challenge/purpose. |
| Trusting client-supplied IP headers | Attackers spoof sources to evade or trigger blocks. | Only use forwarding headers from trusted proxies/edges. |
| Error messages distinguishing account existence | Account enumeration. | Generic responses and detailed internal audits. |
| Treating CAPTCHA as the sole control | Upgraded bots or solver services can bypass it. | Use as an additional signal alongside rate limits, MFA, and a risk engine. |
| Arbitrary plaintext password breach checks | Creates another password leak surface. | Use evaluated protocols and providers; never log secrets. |
| MFA fallback allowing password-only | Attackers downgrade when strong factors are blocked. | Enforce assurance policy server-side. |
| Not tracking false positives | Legitimate users get blocked and try to bypass controls. | Monitor, tune quotas, and provide safe recovery. |

## 15. Example: detecting password spraying on an employee portal

An employee portal records many failed logins. Each account sees only two attempts within a few minutes, yet the same group of sources probed hundreds of accounts using a small set of password patterns.

**Handling approach:**

1. Edge enforces quotas by source/network and global login traffic.
2. Risk engine aggregates distinct principals probed per source/device cluster within a time window.
3. Per-account throttling further limits attempts on individual principals.
4. The system does not permanently lock all accounts based solely on failure counts.
5. Accounts with anomalous login signals are required to use passkeys/security keys or MFA per policy.
6. Password reset, TOTP, and recovery endpoints are also monitored to prevent attack redirection.
7. Security team receives a contextual alert, scopes the incident, blocks sources with evidence, and inspects interspersed successful logins.
8. Affected users receive appropriate notifications and can report unrecognized activity.

**Key takeaway:** low attempts per account does not mean the system is safe. Behavior across multiple accounts and multiple sources must be observed together.

## 16. Online guessing defense checklist

Before shipping a login flow to production, verify:

1. Are brute force, password spraying, credential stuffing, and offline guessing distinguished in the threat model?
2. Are rate limits in place per principal, source, device/session, tenant, challenge, and global service?
3. Are counters updated atomically and shared across instances?
4. Are lockout controls designed to prevent attackers from locking victim accounts?
5. Is cross-account and multi-source analysis in place to detect spraying/stuffing?
6. Are leaked/common passwords blocked on set or change using privacy-preserving processes?
7. Do MFA, TOTP, push, passkey, password reset, and recovery endpoints have corresponding quota/risk policies?
8. Do OTPs/recovery codes have challenge binding, expiry, one-time use, and replay protection?
9. Do fallbacks preserve assurance policy and prevent arbitrary downgrades?
10. Do login responses avoid account enumeration and timing oracles?
11. Are proxy/IP headers trusted only from configured edges/proxies?
12. Does a rate-limit service failure have defined and monitored fail-safe behavior?
13. Are dashboards/alerts configured for failure rates, spraying, stuffing, throttling, and false positives?
14. Are incident response, user notification, session revocation, and exposed-credential rotation workflows in place?
15. Have shared NAT, distributed bots, multi-instance concurrency, cooldowns, race conditions, MFA fallback, and recovery abuse been tested?

**Conclusion:** Online guessing is attempting credentials directly against a live authentication service, encompassing brute force, password spraying, and credential stuffing. Defense requires multi-dimensional rate limiting, cross-account behavioral detection, progressive throttling, MFA/passkeys, OTP and recovery protection, anti-enumeration, and continuous monitoring. Hard account lockouts or single-IP blocking are insufficient and can disrupt legitimate users. Systems must coordinate controls across edge, authentication services, and auxiliary flows while clearly distinguishing online guessing from offline password cracking.
