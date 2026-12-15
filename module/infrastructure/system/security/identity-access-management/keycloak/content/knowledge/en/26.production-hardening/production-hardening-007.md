# Brute-Force Protection, Rate Limiting, and Abuse Prevention

## Goal and Scope

An identity server must allow users to log in, applications to refresh tokens, and automated services to authenticate. Those exact same endpoints can be abused to guess passwords, test leaked credentials, create spam accounts, send bulk emails, or exhaust resources.

In the **Production Hardening** chapter, this lesson helps you:

- Distinguish brute force, password spraying, credential stuffing, and service overload.
- Configure realm brute-force protection balancing security and legitimate user access.
- Design limits by source, endpoint, and system budget, while understanding the limitations of each classification key.
- Use load shedding to prevent unbounded queue growth.
- Test, monitor, and respond to abusive automation while maintaining legitimate OIDC/SAML flows.

Examples use Keycloak for a learning portal, APIs, and reporting services. The content applies to general security infrastructure, independent of application language or framework. Numeric thresholds in examples are figures for analysis, not defaults or recommendations to apply verbatim.

## 1. Identify the Behavior to Prevent

### 1.1. Attack Patterns Are Not All the Same

| Behavior | Typical observed pattern | Why a single threshold is insufficient |
|---|---|---|
| Single-account brute force | Many failed attempts against the same identity | Account lockout can curb guessing, yet can be abused to lock out legitimate owners |
| Password spraying | Trying a few common passwords across many accounts | Individual accounts may never reach the lockout threshold |
| Credential stuffing | Trying username/password pairs leaked elsewhere | Some attempts succeed rather than merely increasing login failures |
| OTP or recovery code guessing | Trying many short codes during an auth step | Can occur after the password is already correct |
| Automated registration/recovery | Creating spam accounts or triggering continuous emails | Does not necessarily generate password errors for detectors to see |
| Endpoint flooding | High request volume causing high CPU, I/O, or queue depth | May not be tied to real accounts at all |
| Legitimate client abuse | An app generating excessive token/refresh calls | Carries valid credentials yet still consumes excessive resources |

Credential stuffing is not a problem solved solely by limiting wrong passwords. When attackers hold valid credentials, MFA/phishing-resistant methods, session controls, and appropriate anomaly detection are required.

### 1.2. A Request Does Not Equal One Login

A single browser login may involve discovery, page loads, UI assets, form submission, IdP redirects, and callbacks. A machine job may call the token endpoint repeatedly without opening a login page.

Therefore, "allow 10 requests per minute" is not specific enough to evaluate user experience or protection level. You must specify:

```text
Which endpoint or operation type?
Counted per IP, account, client, realm, or whole system?
What are the time window and burst allowance?
Where are rejections enforced, and what response is returned?
Where is state stored, and is it shared across nodes?
```

## 2. Separate Four Control Layers

| Layer | Primary objective | Example | Cannot replace |
|---|---|---|---|
| Brute-force protection | Limit credential guessing against an identity | Temporary lockout after failed auth sequence | Overall traffic throttling or distributed bot defense |
| Rate limiting | Limit operation rate/volume by a classification key | Budget per source or endpoint group | Identity verification and detecting stolen valid credentials |
| Load shedding | Reject early when the system cannot process on time | Queue bounds | Fair resource allocation or human-vs-bot distinction |
| Abuse prevention | Raise abuse cost, assess risk, and shrink surface | Challenges, anti-spam accounts, MFA, behavioral observability | Baseline capacity and protocol controls |

```mermaid
flowchart LR
    C[Client / User] --> E[Network edge: source and endpoint limits]
    E --> K[Keycloak: authentication and brute-force protection]
    K --> R[Session, MFA, and authorization policies]
    E --> O[Centralized observability]
    K --> O
    R --> O
```

Load shedding can exist at both the edge and Keycloak nodes. It protects resilience when traffic exceeds projections, even when the cause is real users or a misbehaving client.

## 3. Keycloak Brute-Force Protection

### 3.1. Enable and Verify Per Realm

In the Admin Console, go to **Realm settings → Security defenses → Brute force detection** and select an appropriate mode. Keycloak documentation describes temporary lockouts, permanent lockouts, or escalating from temporary to permanent. Protections target guessable credentials such as passwords, OTPs, and recovery codes; exact scope must be verified against the version and flows in use. Refer to [Keycloak: Brute force attacks](https://www.keycloak.org/docs/latest/server_admin/#_brute_force_attacks).

Do not assume realms are enabled just because a sample realm is configured. Inventory user realms, admin realms, and actually permitted flows separately. With external IdPs or LDAP, understand which side verifies credentials and which side enforces failure policies.

### 3.2. Interpreting Parameter Meanings

Common parameter names must be cross-checked against the deployed version's UI:

| Parameter group | Operational question |
|---|---|
| Max Login Failures | How many failures trigger the action? |
| Strategy to increase wait time | By what strategy does wait time grow? |
| Wait Increment, Max Wait | What are the increment step and wait ceiling? |
| Failure Reset Time | When is the failure streak reset? |
| Quick Login Check, Minimum Quick Login Wait | How are overly rapid consecutive attempts handled? |
| Maximum temporary Lockouts | When using combined mode, when does it switch to permanent lockout? |

This is not a generic HTTP request counter. Do not infer exact call counts or lockout durations from an older version's formula; check the matching algorithm in the [Keycloak Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/#_brute_force_attacks) and test actual behavior.

Distinguish seconds, milliseconds, and time intervals in the UI. A wrong unit can lock users out unexpectedly or render the defense practically ineffective.

### 3.3. Policy Selection Example

Suppose a learning portal serves many less-experienced users. They frequently mistype passwords, while the support team has limited capacity to handle locked accounts. The design team might start testing **temporary lockout with escalating wait times and an upper cap**, rather than permanent lockout after just a few mistakes.

In a test environment, create a dedicated test account and measure:

1. Can a user with occasional mistypes still complete login?
2. Does a continuous failure streak produce the designed wait times?
3. What happens when trying the right password while locked?
4. After the wait window expires, how do login and failure state behave?
5. Can support staff verify the account owner and restore access safely?

Final thresholds must reflect legitimate user typo rates, credential strength, MFA, abuse levels, and support cost. "Fewer allowed failures is always safer" ignores the availability impact.

### 3.4. Account Lockout Can Become a DoS Tool

If an attacker knows an instructor's username and submits enough failed attempts, they can lock out that instructor. Permanent lockouts prolong the impact until human intervention occurs.

Mitigations include:

- Throttling attempts from suspicious sources before requests reach expensive authentication layers.
- Choosing wait durations and recovery policies tailored to each user group.
- Monitoring how many distinct accounts are targeted from one source and whether one account is targeted from many sources.
- Protecting admin accounts with MFA/strong authentication and restricted access paths.
- Preparing support workflows that neither leak account status nor unlock accounts based solely on an unverified email claim.

Locking login does not automatically revoke all access tokens or terminate all previously issued sessions. If compromise is suspected, handle sessions, credentials, and tokens according to incident scope.

## 4. Edge Rate Limiting: Classification Keys Must Be Trustworthy

### 4.1. Do Not Rely Only on IP Addresses

IP is a useful signal for blocking a noisy source, but it has limitations:

- Many students may share a campus or corporate NAT.
- Mobile networks can rotate IPs and share addresses across many subscribers.
- Botnets can distribute traffic across many IPs.
- A machine client can legitimately open many connections from one address.

Therefore, policies typically combine budgets by source, endpoint, realm, and overall system. For account or client signals, understand what data is actually authenticated at the moment the decision is made.

An unauthenticated `client_id` in a request is insufficient to grant an unlimited exception. Attackers can supply the name of a privileged client. Likewise, never trust a self-asserted `X-Trusted-Client: true` header from the Internet.

### 4.2. IPs Behind a Reverse Proxy

If Keycloak or a limiter sees only the load balancer's IP, all users may collapse into one bucket. If it trusts every `X-Forwarded-For`, attackers can alter the value to evade limits or frame others.

Design a clear proxy chain:

1. Allow backend access only from managed sources.
2. The proxy sets or sanitizes forwarded headers per policy rather than passing arbitrary data through.
3. Keycloak accepts only the required header type and proxy sources.
4. Limiters and logs share the same interpretation of the effective source address.
5. Test requests carrying forged headers from outside as well as direct backend access paths.

Proxy options and trusted sources must match the deployed version; see [Keycloak: Configuring a reverse proxy](https://www.keycloak.org/server/reverseproxy). Enabling TLS between the proxy and Keycloak does not make a forged header truthful.

### 4.3. Group Endpoints by Behavior

| Operation group | Characteristics | Limiting considerations |
|---|---|---|
| Login pages and forms | One flow involves multiple requests, potentially expensive credential checks | Separate UI assets from sensitive actions; track errors and distinct identities |
| Token endpoint | Multiple grant types, legitimate token exchange/refresh | Size to real client needs and cost; avoid one overly low threshold for all grants |
| Registration | Can create users and send emails | Account creation budget, appropriate challenges, email limits |
| Forgot password / resend email | Easily abused for harassment or cost spikes | Control sources, account/destination targets per design, and sending budgets |
| Discovery / JWKS | Public, polled automatically by many clients | Allow safe caching; avoid limits that break key updates |
| Admin API | High privilege and high-impact changes | Network and identity constraints; do not rely solely on rate limits |
| Callback / logout / backchannel | Bound to protocol and sessions | Test full flows before applying challenges or modifying responses |

Actual paths depend on context path, realm, and protocol type. Never write a rule for one login URL seen in a browser and assume every authentication path is protected.

Do not cache stateful forms, token responses, or pages containing personal data just to shed load. If caching discovery/JWKS at the edge, preserve proper cache policies and update mechanisms during key rotation.

## 5. Rate Limit Models and Distributed State

### 5.1. Illustrative Token Bucket

A bucket of capacity `B` refilling at rate `r` permits short bursts while bounding the sustained rate. Educational example:

```text
B = 20 units
r = 1 unit/second
One operation costs 1 unit
```

When full, up to 20 units can execute immediately in this model. Afterward, budget recovers gradually. This is a conceptual model, not a default configuration of Keycloak or a specific proxy.

If keyed by IP, a classroom behind NAT shares 20 units. If keyed by unverified username, an attacker can attempt to drain a victim's budget. If keyed only globally, one noisy source can consume everyone else's budget.

Choose an appropriate combination of dimensions and precedence. No single bucket key solves every abuse pattern.

### 5.2. Local Limiters Differ from Shared Limiters

Suppose three proxies each run a local limiter at rate `r`. When requests spread across all three, the total allowed rate can exceed the cluster-wide target. Conversely, sticky routing can cause one group of users to be blocked while other nodes sit idle.

If cluster-wide limits are required, you need a shared state mechanism or a justified budget-partitioning design. Shared state introduces dependencies on latency, availability, and atomicity.

Decide behavior when the limiter state store fails:

- Fail-open preserves access while opening an abuse window.
- Fail-closed protects resources while risking broad outage.
- Falling back to local limits can be an option if designed and tested beforehand.

Never let that decision happen by accident due to a component timeout. Document which endpoints are affected and monitor whenever the system enters fallback mode.

### 5.3. Avoid Creating Unbounded State Storage

If every arbitrary username creates a permanent record, bots can exhaust the limiter's own memory. Bound TTLs, key counts, payload sizes, and computation cost.

Never put plaintext passwords, OTPs, tokens, or client secrets into bucket keys, logs, or metric labels. Account identifiers used for correlation must be normalized, protected, and subject to appropriate retention. Avoid turning unverified input into unbounded-cardinality labels.

## 6. Load Shedding: Keep Queues Bounded

### 6.1. Long Queues Cause Cascading Failures

When arrival rate exceeds processing rate, queues grow. Requests waiting too long may time out on the client while server work continues. Immediate client retries amplify load, slowing databases or LDAP further and taking multiple nodes down together.

Keycloak provides `http-max-queued-requests` to cap queued HTTP requests. Excess requests fail fast with HTTP 503. Choose the threshold per environment; this is load shedding, not a password-guessing threshold or per-user rate limit. See [Keycloak: Configuring Keycloak for production](https://www.keycloak.org/server/configuration-production).

Environment configuration snippet:

```ini
# Illustrative value for load testing; measure before real use.
KC_HTTP_MAX_QUEUED_REQUESTS=120
```

This option applies to the configured node; do not treat it as a fair per-realm or per-client budget. Implement overload protection at other layers such as load balancers and dependencies as appropriate.

### 6.2. Size from Latency Targets and Measured Capacity

Suppose a node steadily handles roughly 120 operations/second under a representative load mix. If the queue holds 60 equivalent operations, the simple calculation `60 / 120 = 0.5 seconds` gives a rough sense of wait time if service rate stays constant.

This is not a guaranteed upper bound. Costs for login, refresh, LDAP queries, and admin requests differ; throughput can drop when the database slows. Load-test with realistic traffic mixes, tail latencies, and slow-dependency scenarios.

Never raise queue limits indefinitely just to make 503s disappear. You may merely convert fast failures into late timeouts, inflate memory, and prolong recovery. Similarly, adding more threads does not create more CPU, database connections, or password-hashing capacity.

### 6.3. Client Behavior

Edge limiters may return 429 by design; node load shedding may return 503. Check actual responses rather than assuming every error carries `Retry-After`.

Clients should:

- Honor provided retry intervals when appropriate.
- Use backoff, jitter, and finite retry counts for retryable errors.
- Avoid retrying wrong credentials or locked accounts as if they were network errors.
- Avoid synchronized schedules where all clients refresh tokens simultaneously.
- Know which operations are safe to retry and which require protocol-state handling.

An infinitely retrying library at the token endpoint can turn a minor blip into a technically valid flood. Observing clients and fixing retry loops is often more effective than just scaling server capacity.

## 7. Preventing Abusive Automation

### 7.1. Use Challenges on the Right Flows

CAPTCHAs or bot assessments can raise the cost of automated signups, yet do not replace strong passwords, MFA, or resource limits. Keycloak integrates reCAPTCHA for registration flows; exact scope and supported types depend on version. Refer to [Keycloak Server Administration Guide: user registration](https://www.keycloak.org/docs/latest/server_admin/).

Do not infer from registration integration that every login page, token endpoint, and machine flow has CAPTCHA. If using an edge WAF/challenge, verify it does not break callbacks, token exchanges, native apps, or machine clients.

For external challenge services, evaluate accessibility, latency, privacy, network dependencies, and behavior when the provider is unreachable. Public site keys and server-side secret/API credentials serve different roles; server credentials must be managed as secrets.

### 7.2. MFA and Phishing-Resistant Methods

MFA reduces the likelihood of logging in with just a leaked password. However:

- OTPs and recovery codes still require attempt limits and lifecycle management.
- Push challenges can suffer fatigue abuse if flows allow rapid repeated prompts.
- Weak recovery flows can negate the benefits of a strong primary factor.
- Passwordless or WebAuthn does not eliminate overload or spam-registration risks on every endpoint.

Design policies around user and task risk. Admin accounts require high protection, along with audited emergency-access procedures when dependent services fail.

### 7.3. Reduce the Abusable Surface

Enable only genuinely needed flows. For example, if an application does not need a specific grant or public registration, do not leave it active merely because an initial template had it. Evaluate changes against existing protocols and clients so active flows are not abruptly broken.

Protect recovery and registration emails with appropriate sending budgets. Keep responses from overly disclosing account existence; messages, timing, and status codes must be examined together. Never return a distinct "account is locked" message to untrusted callers if doing so leaks sensitive state.

Do not rely on hiding login URLs. OIDC/SAML endpoints are used by apps and often appear in public metadata; the security boundary must live in authentication, authorization, and traffic controls.

## 8. Observability to Detect Distributed Behavior

### 8.1. Collect Multi-Dimensional Signals

Useful signals include:

| Signal | Question to answer |
|---|---|
| Failures per account | Is a single identity being targeted continuously? |
| Distinct accounts per source | Is password spraying occurring? |
| Distinct sources per account | Is there a distributed attack or user roaming across networks? |
| Success after failure streak | Might credential stuffing have succeeded? |
| Temporary/permanent locks and support tickets | Is the policy causing DoS for real users? |
| 429, 503, and latency per endpoint group | Rate-limited by policy or genuinely overloaded? |
| CPU, memory, queue, DB/LDAP pools | Where is the bottleneck? |
| Emails sent, accounts created, refreshes per client | Is there abusive automation or a buggy client? |

Do not draw conclusions from one IP or one error spike. Semester orientation can produce many valid logins from the same campus network. A password-spraying campaign can generate very few failures per username while touching thousands of identities.

### 8.2. Protect Logs and Event Pipelines

Configure security events, logging, and retention suitable for the environment. Do not assume all needed events are enabled or retained long enough by default. Verify end-to-end that test events reach observability systems with accurate timestamps and source addresses.

Logs must never contain passwords, OTPs, recovery codes, client secrets, authorization codes, or full bearer tokens. Usernames, emails, and IPs must also be handled with proper purpose and read permissions.

Detection pipelines need their own load limits. An attack must not fill disks with logs or spawn millions of metric series. Use aggregation and appropriate sampling for operational telemetry while retaining security evidence as designed.

## 9. Controlled Rollout and Testing

### 9.1. Measure a Baseline

Before picking thresholds, measure:

- Normal traffic and legitimate peaks, including semester starts or application restarts.
- Real user mistyped-password rates and support overhead.
- Actual mix of Browser/OIDC/SAML/refresh/client credentials in use.
- Effects of NAT, proxies, multiple realms, and distinct user populations.
- Service capacity when one node or dependency slows down.

A threshold copied from another system may be too low for a large university or too high for admin accounts.

### 9.2. Test Matrix

Use test accounts, authorized environments, and bounded load. Never test random passwords against real user accounts.

| Test | What to verify |
|---|---|
| Continuous failures on one account | Wait time/lockout matches policy without excessive status disclosure |
| Scattered failures then valid login | Reset behavior and UX match design |
| Attempts during lockout and after expiry | Counters do not drift wrongly; legitimate users recover |
| Many accounts tried with few failures each | Spraying pattern is observable/detected without relying solely on per-account lockouts |
| Many real users behind shared NAT | No unintended broad blocking |
| Forged IP headers or proxy bypass | Designed source boundaries cannot be evaded |
| Rotating requests across multiple nodes/proxies | Understand real local vs. cluster-wide thresholds and state |
| Legitimate token refresh burst | Clients do not enter a retry storm |
| Bounded short overload | Early rejections, bounded queues, clean recovery |
| Limiter state store failure | Fallback mode matches policy and triggers alerts |
| Automated signup / password reset | Account creation and mail-sending caps take effect |
| Machine client through WAF | Browser challenges do not break protocol flows |
| Support-assisted unlock | Account owner verification, auditing, and no bypass paths |

For clusters, never test a single node and assume counters or quotas coordinate automatically. Verify cache configuration, routing paths, and node-restart behavior under the supported architecture.

### 9.3. Phased Rollout

Observe in log-only/shadow mode where supported, identify traffic that would be impacted, then enforce on a controlled scope. Realm brute-force protection does not necessarily have the same shadow mode as a WAF; each layer must be rolled out according to its own capabilities.

Document rollback criteria: false-positive block rate for real users, callback failures, refresh breakage, or latency exceeding targets. Rolling back a flawed rule does not mean disabling every protective layer. Aim to narrow scope/thresholds while keeping effective controls active.

## 10. Runbook When Attack Signs Appear

1. **Identify the pattern:** single account, many accounts, many IPs, endpoint flood, or buggy legitimate client.
2. **Verify data trustworthiness:** are IPs collapsed to the proxy, are clocks off, or are events missing?
3. **Shed load early:** block or throttle offending sources/operation groups with evidence, preserving network boundaries and load shedding.
4. **Protect victims:** evaluate locks, MFA, sessions, and credentials; do not bulk-unlock while the attack continues.
5. **Coordinate dependencies:** LDAP, external IdPs, SMTP, and client apps may be the failure source or also under load.
6. **Monitor legitimate users:** login success rates, refreshes, support queues, and large NAT cohorts.
7. **Close the change:** preserve evidence safely, set expirations on emergency rules, and tune policies based on findings.

Never consider an incident over simply because one IP was blocked. Bots can rotate sources, and valid credentials may already have been used earlier. If account takeover is suspected, handle sessions and permissions through a separate incident-response track.

## 11. Case Study

A learning platform runs three Keycloak nodes behind two proxies. Operations set a very low per-IP limit and enabled permanent lockout after a few failures. At the start of the semester, students in dormitories sharing NAT were blocked. Simultaneously, a distributed bot tried one common password across many accounts so almost no account hit the threshold. A reporting service also retried refreshes immediately upon receiving 503s.

**Task:** Distinguish the three causes and propose verifiable changes.

**Analysis approach:**

- Students getting blocked shows IP buckets did not reflect real user counts. Measure legitimate bursts, split endpoint groups, combine additional budgets, and confirm IPs are not collapsed to proxy addresses.
- Password spraying requires cross-identity, cross-source analysis and stronger authentication policies; lowering permanent lockout thresholds can just help bots lock out victims en masse.
- The reporting service is amplifying overload. Add backoff/jitter, finite retries, and staggered refresh schedules; the token endpoint needs policies suited to machine clients.
- Two proxies using local limiters may yield a different effective quota than designed. Clarify whether limits apply per proxy or cluster-wide.
- Node-level load shedding keeps queues bounded but does not distinguish students from bots. It must pair with edge controls, observability, and account defenses.

The updated policy record might contain:

```text
Realm and user groups:
Protected flows/endpoints:
Brute-force mode and recovery method:
Rate-limit keys, windows, bursts, and rationale:
Local vs. cluster-wide scope and state storage:
Trusted source addresses across proxy chain:
Queue budget and latency targets:
Client policy upon 429/503:
Challenges/MFA and related recovery paths:
Test evidence for NAT, spraying, multi-node, and overload:
Owner, rollback criteria, and review date:
```

An acceptable design must reduce credential guessing and resource abuse while keeping legitimate access working for users and applications. Effectiveness comes from clearly targeted layers, measured thresholds, trustworthy telemetry sources, and tested recovery procedures.