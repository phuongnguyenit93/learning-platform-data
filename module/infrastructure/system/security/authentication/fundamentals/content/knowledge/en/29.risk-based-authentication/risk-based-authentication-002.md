# Signals in Risk-Based Auth

> **Chapter:** Risk-based authentication  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS — explores identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. Learners learn to model trust boundaries, prevent phishing, replay, and login abuse, and design secure authentication flows.
>
> **Focus:** Identify, evaluate, and combine risk signals in a sign-in or sensitive operation; understand the provenance, confidence, freshness, and limitations of each signal to choose appropriate actions such as allow, monitor, limit, step-up, or deny.

## Learning Objectives

After this lesson, learners can:

1. Explain what a risk signal is and distinguish signals from authentication evidence or authorization decisions.
2. Classify signals into device, network, location, behavior, velocity, account history, threat intelligence, and authentication context categories.
3. Evaluate the provenance, confidence, freshness, integrity, and spoofability of a signal.
4. Combine multiple signals to estimate risk without treating a single signal as a definitive conclusion.
5. Distinguish a risk score from an assurance level and understand why a risk score is not a probability by default.
6. Design adaptive authentication policies based on action and impact, including allow, monitor, rate limit, step-up, and deny.
7. Reduce false positives, avoid bias, and protect privacy when collecting device, location, and behavioral data.
8. Build tests for missing, stale, conflicting, spoofed, replayed, or unavailable signals.

## 1. What is a risk signal in risk-based authentication?

**Risk-based authentication (RBA)** is an approach that adjusts authentication verification levels based on the context and risk of a request. The system examines signals related to the account, device, network, location, behavior, and current authentication event to decide whether additional verification is needed.

A **risk signal** is a piece of data or an event that can alter the assessment of whether a request is legitimate, anomalous, or abusive.

Examples:

- A user signs in from a regularly used device on a familiar network and completes a passkey assertion properly.
- An account fails to sign in multiple times, followed by a request from an ASN with a history of distributing credential stuffing.
- An active session suddenly requests changing the recovery email from a new device and a network showing signs of an anonymous proxy.
- A workload calls an API at many times its baseline rate from a previously unseen network location.

Signals can increase or decrease suspicion, but **they do not prove identity on their own**. A familiar IP does not prove the user is the account owner; a new device does not prove an attacker; an unusual location does not automatically prove fraud.

### What questions does RBA answer?

- Does the current request differ significantly from known legitimate behavior?
- Are there indicators of credential stuffing, account takeover, automation, or replay?
- Is the current authentication evidence sufficient for this action?
- Should an additional factor or phishing-resistant authentication be required?
- Should the action be rate-limited, held, or routed to review?

RBA adds context to authentication decisions. It does not replace credential verification, token checks, session validation, or resource authorization.

## 2. Distinguishing signals, evidence, and decisions

A secure system must separate three layers:

| Layer | Question | Example |
| --- | --- | --- |
| **Signal** | What did the system observe? | IP in a new ASN; unseen device; 8 failures in 2 minutes. |
| **Evidence / verified context** | What authentication evidence has been verified? | Valid passkey signature, valid issuer, valid nonce, MFA satisfies policy. |
| **Decision** | How is the request handled? | Allow, require step-up, rate limit, hold, or deny. |

A signal may be unverified or have low confidence. For example, the `User-Agent` header is sent by the client and can be easily modified. A verified context must come from a trusted source, such as a verified ID token or a server-recorded authentication event.

The final decision must consider both signals and policy. A request with a low risk score must still be denied if the token signature is invalid or the account is locked. Conversely, a request with unusual signals does not necessarily get denied if the user completes step-up properly and policy allows it.

## 3. Classifying risk signals

Signals are typically grouped by source and meaning. A signal may belong to multiple categories; what matters is identifying where it was collected and how an attacker can influence it.

| Category | Examples | Evaluation questions |
| --- | --- | --- |
| **Device** | Device registration, device cookie, platform, browser, attestation. | Is the device linked to the account? Is the evidence verifiable? |
| **Network** | IP, ASN, proxy/VPN/Tor, reputation, TLS/client certificate. | Which network did the request come from? Is network data trustworthy and fresh? |
| **Location** | Country, region, location change, impossible travel. | Is the location plausible given timing and source quality? |
| **Behavior** | Typing rhythm, navigation patterns, usage patterns, common actions. | How far does behavior deviate from baseline? Are there privacy risks? |
| **Velocity / frequency** | Login attempts, OTP requests, password resets, API calls. | Is there automation, brute force, enumeration, or abuse? |
| **Account history** | Successful/failed logins, recovery, credential changes, prior alerts. | Has the account had recent security events? |
| **Authentication context** | Method, MFA, `auth_time`, assurance, recovery used. | Is current evidence strong and fresh enough? |
| **Threat intelligence** | IP/domain/device indicators, leaked credential signals. | What are the indicator's source, freshness, and accuracy? |
| **Application / transaction** | Action type, transaction value, resource, tenant. | What is the impact if the request is unauthorized? |

Do not collect every signal just because it is possible. Only use data with a clear purpose, explainable within policy, and backed by an appropriate legal/privacy basis.

## 4. Device signals

Devices can help the system recognize an environment previously used with an account. However, we must distinguish **device identifier**, **device fingerprint**, **device registration**, and **device attestation**.

### 4.1 Device identifier and device cookie

An application may issue a random identifier to a browser after successful login and store it in a protected cookie. When a later request sends that identifier, the system knows this browser was previously recorded.

Limitations:

- Cookies can be cleared, copied, or stolen.
- Users may switch browser profiles or reinstall the application.
- A shared device may serve multiple people.
- An identifier is only a continuity signal, not proof that the user physically holds the device.

Do not use a device cookie as a standalone authentication factor without a mechanism proving key possession.

### 4.2 Device fingerprint

A fingerprint can combine attributes such as browser version, operating system, screen resolution, locale, timezone, or runtime characteristics. These attributes can change, collide across users, and be spoofed.

Risks:

- Using fingerprints to track users beyond disclosed purposes.
- Misidentifying a device after a browser or OS update.
- Creating a stable tracking trail capable of linking activity across services.
- Attackers can simulate or alter client attributes.

Therefore, fingerprints should be used as probabilistic signals with expiration and purpose limits; do not use them as absolute identifiers.

### 4.3 Device registration and attestation

A device can register a public key or certificate with an account. Subsequent requests prove control of the corresponding private key. This is stronger evidence than a pure fingerprint, but still requires checking:

- Is the key bound to the right account and device?
- Is the key still active, unrevoked, and used for its intended purpose?
- Is attestation verified against the appropriate chain, policy, and metadata?
- Did the device perform user verification if required by policy?
- Are lost-device and recovery procedures secure?

Attestation can provide signals about device origin or state, but it is not a guarantee that the device is currently free of malware or operated by the legitimate user.

## 5. Network signals

Network signals are often easy to collect and useful for anomaly detection, but should not be used alone to decide identity.

### 5.1 IP address and ASN

An IP can indicate the specific address or network a request originated from. ASN helps group IPs by carrier, cloud provider, or network owner.

Can detect:

- An account that normally accesses from a residential network suddenly appearing from cloud hosting.
- Multiple accounts attempting to sign in from the same IP range.
- An IP address with a history of credential stuffing or bot traffic.
- A workload calling an API from outside its expected deployment region.

Limitations:

- NAT causes multiple users to share the same IP.
- Mobile networks and ISPs rotate IPs frequently.
- Corporate VPNs may route users through a centralized egress point.
- Cloud egress may be legitimate for workloads.
- Proxies and reverse proxies make the observed IP differ from the device IP.
- IP reputation can be stale or misclassified.

If the application sits behind a proxy, trust forwarded IP headers only from explicitly configured trusted proxies. Do not trust **`X-Forwarded-For`** sent directly by clients.

### 5.2 VPN, proxy, and Tor

VPNs or proxies can be an anomalous signal in some contexts, but are not inherently malicious. Remote employees, privacy-conscious users, or corporate networks may use VPNs legitimately.

Policy should consider action type, account history, assurance, and other signals. Avoid blocking all users simply because an IP belongs to a VPN/Tor network without an impact assessment and clear justification.

### 5.3 TLS and client certificates

Some workloads use mTLS to prove the client holds the private key corresponding to a certificate. This can serve as evidence binding the request to a workload identity. However, expired certificates, revoked certificates, wrong audiences, or compromised private keys alter the assessment.

For browser users, a TLS session or IP does not replace authentication. TLS protects the channel and authenticates the server; an mTLS client certificate is only meaningful based on how the application enrolls, verifies, and binds certificates to subjects.

## 6. Location signals and impossible travel

Location can be inferred from IP geolocation, GPS, or authorized device data. These sources have different accuracy and privacy profiles.

### 6.1 IP geolocation

IP geolocation usually provides only an estimated region, not an exact location. Databases can lag behind updates, especially for mobile networks, VPNs, proxies, and cloud providers.

Do not display or record an IP location as though it were the user's actual physical address.

### 6.2 GPS or device location

GPS can be more accurate under suitable conditions, but:

- Is available only when the app is granted permission.
- Can be spoofed on a compromised device.
- Should not be collected continuously if only login evaluation is needed.
- Can reveal sensitive data about daily habits and home address.

If exact coordinates are unnecessary, reduce granularity to a region or geographic area.

### 6.3 Impossible travel

Impossible travel is a signal raised when two events for the same account appear in distant regions within a timeframe too short for plausible physical travel.

Example:

- 09:00, IP inferred in Hanoi.
- 09:12, another request inferred in a country thousands of kilometers away.

This can indicate a shared or hijacked session/token, but can also result from a VPN, proxy, mobile network, routing, or inaccurate geolocation data.

Good handling:

1. Determine the quality and source of both locations.
2. Account for time, distance, and margin of error.
3. Check session/device continuity, authentication method, and other activity.
4. Use as a risk-increasing signal, not a fraud verdict.
5. For sensitive actions, require step-up or additional verification.

## 7. Behavioral signals

Behavioral signals describe how an account or user interacts with the application over time.

Examples:

- Typing cadence and pauses when entering information.
- Page navigation or endpoint call speed.
- Common sequences of operations.
- Historical active hours.
- Feature usage patterns or action ordering.
- Interaction patterns of a workload or automation.

### Limitations and risks

Behavior changes naturally when a user:

- Uses a new device or assistive technology.
- Is injured, fatigued, or changes work environment.
- Learns a new workflow.
- Uses a slow network or a different browser.
- Is legitimately assisted by another person.

Behavioral biometrics can constitute sensitive data. Do not collect detailed keystrokes, mouse movements, or biometric characteristics without a clear purpose, notice, lawful basis, and appropriate safeguards.

Behavioral signals should be used to detect unusual changes or support step-up; do not use them to definitively prove identity or as the sole mechanism to deny access.

## 8. Velocity and frequency signals

Velocity signals measure the count or rate of events within a time window.

Examples:

- 20 failed sign-ins for a single account in 5 minutes.
- One IP trying 100 distinct usernames in 1 minute.
- One account requesting 15 OTPs in 3 minutes.
- One API key calling an export endpoint continuously above baseline.
- One device creating many new sessions in a short span.

### Dimensions to measure

| Dimension | Example | Detects |
| --- | --- | --- |
| By account | Failed logins/user/minute | Brute force or credential stuffing. |
| By IP/ASN | Distinct accounts/IP/window | Password spraying, bot traffic. |
| By device | Accounts/device/window | Device farms or automation. |
| By endpoint | OTP/reset requests/window | Abuse of recovery functions. |
| By tenant | Requests/tenant/window | Integration bugs or widespread attacks. |
| By credential | Failed token/API key validations | Credential guessing or key misuse. |

### Choosing windows and thresholds

Windows that are too short may miss slow attacks; windows that are too long may increase false positives during legitimate bursts of user activity.

You can combine:

- Fixed windows for simple aggregation.
- Sliding windows to reduce boundary effects.
- Token bucket/leaky bucket for rate limiting.
- Counting distinct subjects to detect password spraying.
- Differentiated thresholds by account, IP, tenant, and endpoint.

Do not limit solely by IP because attackers can distribute across many addresses while legitimate users may share NAT.

## 9. Account history and credential lifecycle signals

Account history can help detect risky changes:

- Recent password or passkey change.
- Recent authenticator addition or removal.
- Recent account recovery or password reset.
- Multiple failed attempts or account lockout.
- New session from an unknown device.
- Recovery email/phone change.
- Login alert or token compromise alert.
- Account recently unlocked or status changed from provisioning.

These events must be stored with timestamp, source, and outcome. Do not merely store a `recently changed` flag; policy needs to know what changed, who requested it, by which method, and whether re-authentication occurred.

### Example

An account recently recovered via support email, then within minutes requests adding a passkey and changing the recovery email. Each action may be valid individually, but the sequence creates account takeover risk. The system can apply a cooling-off period, require stronger step-up, or trigger review before allowing further changes.

Do not use a recovery event to conclude the account is compromised; it is a signal requiring appropriate policy and a support path for legitimate users.

## 10. Authentication context as a signal group

Authentication context describes verified authentication evidence, for example:

- Issuer and subject.
- Authentication time.
- Method and factors.
- ACR/AMR or SAML AuthnContext according to an agreed mapping.
- User verification, phishing resistance, and transaction binding.
- Whether recovery/fallback was used.
- Session and credential reference.

Context generally carries higher value than a client-self-asserted signal, but only when the issuing source is trusted and validation succeeds.

Examples:

- A valid passkey assertion with the correct RP ID/origin is different evidence from a device fingerprint cookie.
- An ID token with a stale `auth_time` does not prove the user just re-authenticated, even if `iat` is recent.
- An MFA result from an un-onboarded issuer should not be automatically mapped to high assurance.
- A session recovered via a support workflow must preserve its recovery state clearly.

RBA should use context to evaluate **existing evidence strength**, while using remaining signals to evaluate **request risk level**.

## 11. Signal provenance, confidence, and freshness

Not all signals have equal quality. Every signal should carry minimal metadata so the policy engine understands where it came from and whether it remains trustworthy.

### Attributes to manage

| Attribute | Meaning | Example |
| --- | --- | --- |
| Source | Issuing source or collecting component. | Server authentication service, trusted proxy, device SDK. |
| ObservedAt | Time of observation. | IP recorded at request time. |
| ValidUntil / TTL | Duration for which the signal remains useful. | Reputation snapshot valid only for a set window. |
| Integrity | Is the data verified or tamper-protected? | Signed attestation, validated token claim. |
| Confidence | Internally defined trustworthiness or data quality level. | High/medium/low with clear criteria. |
| Scope | Which account, device, session, or tenant the signal applies to. | Device signal bound to one credential. |
| Version | Version of the source or signal-generation algorithm. | GeoIP database version, model version. |
| Limitations | Known limitations. | IP may be NAT/VPN; fingerprint can change. |

Confidence should not be an arbitrary undefined number. If confidence scores are used, it must be clear how they are calibrated, what data measures them, and across which sources they are comparable.

### Stale or missing signals

- Stale signals should be down-weighted or ignored per policy.
- Missing signals do not equate to high risk.
- A failed provider must not automatically become "safe".
- A failed provider also does not necessarily mean locking out all users; apply a fallback based on sensitivity.
- Explicitly record `unavailable`, `stale`, `invalid`, or `not-applicable` states.

Do not replace unknown values with a default `trusted` value. Missing data needs explicit semantics.

## 12. Combining signals and risk scoring

A risk engine can combine multiple signals into a score or classification such as low, medium, or high. The score is only an input to policy.

### Example evaluation table

| Signal | Example direction of impact | Notes |
| --- | --- | --- |
| Valid passkey assertion, user verification passed | Reduces suspicion of credential spoofing. | Does not eliminate malware or account recovery abuse. |
| Registered device, valid key proof | May reduce unfamiliar-device risk. | Must check that the key is not revoked. |
| Bad IP reputation | Increases suspicion. | Reputation can have false positives or be stale. |
| Multiple failed logins | Increases suspicion. | Could be a user who forgot their password. |
| Unusual location | Increases suspicion appropriately. | VPN, roaming, and GeoIP can be inaccurate. |
| Recent recovery | Increases scrutiny for sensitive changes. | Legitimate users still need an access path. |
| Authentication context too old | Insufficient freshness for sensitive actions. | May require step-up. |
| Network signal unavailable | Unknown. | Do not automatically assign low risk or high risk. |

### A score is not a probability unless calibrated

A system may calculate a 0–100 score, but a score of 80 does not mean an 80% probability of fraud. Unless calibrated on appropriate data and evaluated periodically, a score is only an internal ranking scale.

When using machine learning:

- Training data must represent the real operating environment.
- Avoid wrong labels or labels reflecting past operational bias.
- Evaluate precision, recall, false positives, false negatives, and calibration.
- Check performance across relevant user/device/network cohorts.
- Monitor model drift and shifts in signal distributions.
- Maintain sufficient explainability so operations teams understand why a request was stepped up or blocked.
- Have rollback procedures and human review for high-impact cases.

Do not let a model automatically lock accounts permanently based solely on an unexplainable score.

## 13. From risk score to authentication action

The policy engine turns evaluation results into actions. Action levels should have clear semantics aligned with request impact.

| Action | When used | Example |
| --- | --- | --- |
| **Allow** | Signals and context satisfy policy; no blocking conditions. | Reading content with a valid session. |
| **Monitor** | Minor anomaly not sufficient to impede the user. | Enhanced audit logging or watching subsequent requests. |
| **Rate limit** | Signs of automation or overly rapid credential attempts. | Throttle OTP/reset/login attempts. |
| **Step-up** | Context is not strong/fresh enough or risk signals require additional verification. | Require passkey or MFA before changing email. |
| **Hold / Review** | High-consequence action where signals require human or secondary verification. | Hold payout or administrative privilege changes. |
| **Deny** | Authentication evidence is invalid or policy prohibits the request. | Invalid token signature, locked account, confirmed replay. |

Do not turn every unfamiliar signal into a deny. Step-up helps legitimate users proceed, while rate limiting and monitoring suit abuse traffic. However, if a credential/token is invalid or the account is revoked, step-up must never be used to bypass foundational verification failures.

### Example policy by risk and action

~~~text
if credential_or_token_invalid:
    DENY

else if account_disabled_or_session_revoked:
    DENY

else if velocity_abuse_confirmed:
    RATE_LIMIT_OR_DENY

else if sensitive_action and context_not_fresh:
    STEP_UP

else if high_risk_signals and step_up_available:
    STEP_UP

else if medium_risk_signals:
    MONITOR

else:
    ALLOW
~~~

This is conceptual pseudocode. Real policies must specify precedence, exceptions, retry limits, handling of unavailable providers, and downgrade protection.

## 14. Architecture for signal collection and evaluation

An architecture typically separates signal collection from policy decisions:

~~~mermaid
flowchart TD
    R["Login or sensitive request"] --> C["Context collector"]
    C --> D["Device signals"]
    C --> N["Network signals"]
    C --> L["Location signals"]
    C --> B["Behavior / velocity"]
    C --> H["Account history"]
    C --> A["Verified authentication context"]
    D --> S["Signal normalization"]
    N --> S
    L --> S
    B --> S
    H --> S
    A --> S
    S --> Q["Quality, freshness, provenance"]
    Q --> E["Risk engine / policy evaluation"]
    E --> P{"Action"}
    P -->|"Allow"| AL["Continue authorization"]
    P -->|"Monitor"| M["Audit / observe"]
    P -->|"Rate limit"| RL["Throttle"]
    P -->|"Step-up"| U["Additional authentication"]
    P -->|"Hold / deny"| X["Review or reject"]
    U --> V["Verify new context"]
    V --> E
~~~

### Suggested processing sequence

1. Verify basic credential/token/session.
2. Identify subject, tenant, action, and resource.
3. Collect available signals per policy.
4. Normalize format, source, timestamp, and quality.
5. Ignore or down-weight stale/invalid/unavailable signals.
6. Compute risk classification/score.
7. Apply policy based on impact and required assurance.
8. If step-up, verify the new result and re-evaluate.
9. Enforce authorization on the resource/action.
10. Write audit logs with reasons and minimized signal references.

The risk engine must not be allowed to override authentication failures. The system must fail closed on invalid signatures/tokens, subject mismatches, or revoked credentials; for unavailable auxiliary signals, fall back according to risk policy.

## 15. Privacy, fairness, and decision explainability

Risk-based authentication may process personal and sensitive data. A sound design limits collection and reduces the impact of wrong decisions.

### Data protection principles

- Define a purpose for each signal before collection.
- Collect the minimum data necessary.
- Limit retention periods and access permissions.
- Encrypt sensitive data at rest and in transit.
- Do not put raw IP, GPS, detailed fingerprints, or behavioral traces into public/general logs.
- Provide appropriate notice about data processing and choices under applicable law/policy.
- Provide workflows to delete, correct, or restrict data upon valid request.
- Do not reuse signals for advertising or profiling outside disclosed purposes.

### False positives and fairness

A person traveling for work, using a mobile network, VPN, assistive device, or privacy-focused browser may deviate from baselines. If the system repeatedly blocks these cases, it causes friction and can disproportionately impact specific user groups.

Requirements:

- Measure false positives by signal type and relevant cohorts.
- Provide accessible step-up options.
- Do not rely on a single signal that disadvantages users with atypical networks or devices.
- Allow support review when necessary, backed by account-protection procedures.
- Track challenge, abandonment, lockout, and appeal rates.
- Periodically check for model/policy drift.

### Appropriate explainability

When requesting step-up, the system can notify the user that the sign-in activity differs from usual patterns and requires additional verification. It is not necessary to expose detection thresholds, internal indicators, or logic that could help attackers evade controls.

Internal audits should record policy version, action, categorized reason, signal source/reference, timestamp, and step-up result; do not log authentication secrets or unnecessary raw data.

## 16. Practical example: learning platform sign-in

Learning Platform wants to detect account takeover while still allowing students to sign in when studying from different locations.

### Scenario A: familiar request

- Device has a registered key and valid proof.
- Passkey assertion is valid with matching RP ID/origin.
- Authentication context satisfies policy.
- No velocity anomalies.
- IP belongs to a mobile network that may change, with no malicious indicators.

Policy can allow access after checking account status and permissions.

### Scenario B: new device, unfamiliar network

- Browser has no device registration.
- IP is in a different country from recent history.
- No evidence of compromised credentials.
- User can complete passkey step-up.

The system can require additional verification, send a security notification, and record the device after the user authenticates per policy. It should not automatically lock the account merely because of a different country.

### Scenario C: credential stuffing indicators

- One IP/ASN tries many usernames.
- Many password failures in a short span.
- Unusual reset/OTP requests.
- Multiple accounts show identical request patterns.

Policy can apply multi-dimensional rate limiting, block confirmed automation, and require step-up for at-risk requests. Avoid mass-locking victim accounts just because an attacker tested their passwords.

### Scenario D: older session requesting recovery email change

- Session is still active, but `auth_time` is old.
- Request comes from a never-before-seen device.
- Account recently underwent recovery.
- Action affects the recovery channel.

Policy should require phishing-resistant step-up, bind confirmation to the transaction, apply a cooling-off period if needed, and notify via the old channel. If context fails requirements, deny the change even though the session cookie is still valid.

## 17. Testing signals and policy

| Scenario | How to test | Expected result |
| --- | --- | --- |
| New device identifier | Sign in from a previously unrecorded browser. | New signal generated; policy evaluates based on context and action. |
| Copied device cookie | Use cookie from another device in a test environment. | Do not treat the cookie alone as authentication proof. |
| Fingerprint changes after update | Change browser/OS version. | Do not automatically conclude account takeover. |
| IP via trusted proxy | Send request through configured proxy. | Use only the forwarded address from the trusted proxy. |
| Client spoofs `X-Forwarded-For` | Send spoofed header from the Internet. | Header is untrusted if request does not arrive from a trusted proxy. |
| Legitimate VPN | Sign in through corporate VPN. | Evaluate in combination; do not auto-deny solely for VPN. |
| Impossible travel | Generate two distant events in a short span. | Raise risk signal; verify additional sources and context. |
| Stale GeoIP | Use outdated/unclear location data. | Lower confidence or mark stale. |
| Velocity burst | Send many login/OTP requests in a short window. | Rate limit/challenge along appropriate dimensions. |
| Distributed credential stuffing | Distribute requests across multiple IPs. | Monitor account/device/ASN/tenant, not just IP. |
| Legitimate behavior drift | User switches devices or assistive technology. | No automatic lock; provide step-up fallback. |
| Stale auth context | Active session with overly old `auth_time`. | Step-up for actions requiring freshness. |
| Signal provider unavailable | GeoIP/reputation API times out. | Record `unavailable`; apply clear fallback policy. |
| Signal replay | Reuse old device proof or event. | Check nonce, timestamp, transaction, and replay cache if required by protocol. |
| Contradictory signals | Familiar IP but invalid device/key proof. | Failed authentication evidence is still rejected; do not let a low score bypass it. |
| Low risk score but invalid token signature | Forge token while other signals look familiar. | Deny because token is invalid. |
| High risk score but step-up passes | Legitimate user verifies with policy-accepted method. | Re-evaluate; allow only if other conditions pass. |
| Policy/model version change | Run the same test suite against new version. | Compare false positives/negatives and explainability before rollout. |

## 18. Risk signals design checklist

- [ ] Defined the goals and actions protected by RBA.
- [ ] Each signal has a clear source, observed time, scope, freshness, and known limitations.
- [ ] Distinguish client-self-asserted signals from verified server-side evidence.
- [ ] Device fingerprints are not treated as absolute identifiers or authentication factors.
- [ ] Device registration/attestation is verified per policy and supports revocation.
- [ ] Network signals properly handle trusted proxies, NAT, VPNs, mobile networks, and cloud egress.
- [ ] GeoIP/GPS accuracy and privacy boundaries are clearly defined.
- [ ] Impossible travel is only a signal, not an automatic verdict.
- [ ] Velocity is measured across account, IP, device, endpoint, tenant, and credential as appropriate.
- [ ] Authentication context is checked for issuer, subject, method, assurance, and freshness.
- [ ] Risk score is distinguished from assurance and not labeled a probability unless calibrated.
- [ ] Action policy covers allow, monitor, rate limit, step-up, hold, and deny.
- [ ] Foundational authentication failures are not bypassed by a low risk score.
- [ ] Fallbacks exist when signal providers are unavailable or stale.
- [ ] False positives/negatives, model drift, and cohort impact are measured.
- [ ] Data minimization, retention, access control, and redaction are enforced.
- [ ] Decision reasons are audited without storing raw secrets or excess data.
- [ ] Review, rollback, and support workflows exist for wrongly challenged users.

## 19. Self-check

**Question 1.** Does a risk signal prove the request sender is the account owner?

**Answer:** No. Signals only provide contextual information to assess risk. Identity must be verified using credentials or trusted evidence.

**Question 2.** Does a new device mean account takeover?

**Answer:** No. Users may switch phones, reinstall browsers, or use another computer. A new device is a signal that must be combined with context and action.

**Question 3.** Why is a familiar IP insufficient to allow sign-in?

**Answer:** Many users may share NAT/VPN, IPs can be shared, or an attacker may access from a familiar network. Credentials and policy must still be verified.

**Question 4.** For what reasons can impossible travel create false positives?

**Answer:** VPNs, proxies, mobile networks, routing, and inaccurate GeoIP data can cause observed locations to misrepresent actual locations.

**Question 5.** Why should `X-Forwarded-For` not be trusted from every request?

**Answer:** Clients can set the header themselves. Only trust forwarded IPs written or normalized by explicitly configured trusted proxies.

**Question 6.** Does a risk score of 90 mean a 90% probability of fraud?

**Answer:** No, unless the score is calibrated and has proven probabilistic meaning. Normally it is only an internal ranking scale.

**Question 7.** If the GeoIP provider fails, should the system assign low risk or high risk?

**Answer:** Do not automatically assign either. Record the signal as unavailable and apply fallback policy based on sensitivity, remaining signals, and availability requirements.

**Question 8.** Why is `auth_time` more important than token `iat` when checking freshness?

**Answer:** `iat` is when the token was issued; `auth_time` is when the user actually authenticated according to the issuer's semantics. A new token can be issued via refresh without fresh authentication.

**Question 9.** When an unfamiliar signal appears, should deny be the only action?

**Answer:** No. You can monitor, rate limit, step-up, or hold depending on signal quality, risk level, impact, and ability to verify further. Invalid tokens/credentials must still be denied.

**Question 10.** Why is it necessary to measure false positives and impact across user cohorts?

**Answer:** A policy can disproportionately affect users with different networks, devices, or interaction patterns. Measurement helps detect wrongful blocks, reduce unfairness, and improve accessibility.

## Key Takeaways

A **risk signal** is contextual data that helps the system assess whether a request is anomalous or carries abuse risk. Common categories include device, network, location, behavior, velocity, account history, threat intelligence, and authentication context. Each signal needs clear provenance, freshness, scope, quality, and limitations.

Never treat IP, fingerprint, location, or behavior as absolute proof of identity. Combine multiple signals with verified context, evaluate by action and impact, and choose allow, monitor, rate limit, step-up, hold, or deny. Protect privacy, measure false positives/negatives, explain decisions, and maintain fallbacks when data is missing or providers fail. **RBA adjusts verification levels to risk; it must never replace credential verification and authorization.**
