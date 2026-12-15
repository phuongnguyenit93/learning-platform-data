# Adaptive Risk Assessment

## 1. What is risk-based authentication?

**Risk-based authentication (RBA)** is an approach where a system evaluates the context of a sign-in or operation to choose an appropriate level of verification. The system combines multiple signals such as device, approximate location, network, behavior, account history, and action sensitivity. Based on the evaluation result, policy can allow the request to proceed, require additional authentication, restrict the operation, or deny it.

Example: An usually signs in to the HR application from a company laptop in Vietnam during working hours using a passkey. Today, there is a password sign-in from a never-before-seen device over a network with risk indicators, followed by a request to change the recovery email. The system can require a passkey or phishing-resistant MFA before allowing account information changes. If signals indicate that the credential may have been stolen, the system can temporarily block the operation and require a secure recovery workflow.

RBA helps tailor protection to context and reduce friction in familiar, low-risk situations. However, **a risk score is not proof of identity and does not replace a strong authenticator**. The system must still verify credentials, manage sessions, and enforce authorization separately.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, adaptive risk assessment connects passwords, MFA, passkeys, devices, sessions, tokens, federation, and account recovery. It helps the system respond to anomalous sign-ins, phishing, replay, credential stuffing, session hijacking, and abuse under controllable policy.

### Learning Objectives

After this lesson, learners can:

- Explain RBA and distinguish risk assessment from authentication assurance and authorization.
- Classify risk signals by account, device, network, behavior, and transaction.
- Design a pipeline for collection, normalization, scoring, and decision-making.
- Distinguish trustworthy signals, uncertain signals, and client-self-asserted data.
- Select adaptive actions such as allow, monitor, step-up, restrict, or deny.
- Apply RBA to sign-ins, active sessions, and sensitive operations.
- Reduce false positives, false negatives, privacy risks, and attacker signal manipulation.
- Monitor, calibrate, and test policy using operational data.

## 2. Why do we need adaptive risk assessment?

A sign-in policy relying on only a single factor or a fixed threshold may not fit every situation. If every sign-in requires the same heavy process, user experience suffers and users may look for ways to bypass controls. If every sign-in requires only a password, the system is vulnerable when passwords are exposed.

RBA helps the system evaluate **request context**:

- A familiar sign-in with a device holding a trusted credential and consistent behavior can proceed under standard policy.
- A new sign-in without negative indicators may need light step-up or additional verification depending on sensitivity.
- A request with multiple independent suspicious indicators may require phishing-resistant authentication, restricted permissions, or denial.
- A high-risk operation such as adding a passkey, changing a recovery email, creating an API key, or transferring funds may require fresh authentication even if the current session is valid.

RBA is not limited to the login screen. A valid session can become risky after the device changes, a token is used from an anomalous environment, or the account shows signs of compromise. Therefore, the system can re-evaluate risk throughout the session lifecycle.

## 3. Distinguishing risk, authentication, and authorization

These three questions are related but distinct:

| Concept | Question | Example |
|---|---|---|
| Authentication | Did the subject prove control over the authenticator? | Verifying a passkey assertion or password and MFA |
| Risk assessment | To what extent does the current request/session show anomalous or dangerous indicators? | New device, risky IP, high login attempt rate |
| Authorization | Is the authenticated subject permitted to perform the action on this resource? | The user is allowed to view their own department's records |

A low-risk request does not mean the user has admin privileges. A high-risk request also does not prove the sender is an attacker; it only increases the need for verification or restriction. The final decision must combine authentication results, risk, assurance, and authorization.

### A risk score is not an assurance level

- **Assurance** describes the level of confidence in the authentication process and identity evidence according to a standard/policy.
- **Risk** describes the likelihood and impact of the current request being fraudulent or hijacked in a specific context.

For example, a user who just authenticated with a phishing-resistant passkey may have high assurance. However, if that session appears on a device controlled by malware or performs an anomalous operation, risk can still be high. Conversely, a sign-in from a new location does not automatically weaken the cryptographic strength of a passkey.

Do not infer a specific AAL level from a risk score, or treat an MFA claim as proof that all session risks have disappeared.

## 4. Risk assessment model

An RBA pipeline can be divided into four parts:

1. **Signal collection:** gather signals from the request, account, device, session, threat intelligence, and history.
2. **Risk assessment:** check signal quality, freshness, confidence, and relationships; compute risk or classify risk.
3. **Policy decision:** combine risk with assurance, action type, tenant, and policy to choose an action.
4. **Enforcement and feedback:** enforce the action, record audit logs, collect outcomes, and calibrate policy.

```mermaid
flowchart TD
    A["Login / request / sensitive action"] --> B["Collect signals"]
    B --> C["Normalize and assess quality"]
    C --> D["Risk assessment"]
    D --> E["Policy decision"]
    E --> F{"Action"}
    F -->|Low risk| G["Allow under existing permissions"]
    F -->|Medium risk| H["Step-up / additional verification"]
    F -->|High risk| I["Restrict / hold / deny"]
    G --> J["Audit and monitor"]
    H --> J
    I --> J
    J --> K["Feedback, calibration, review"]
```

A model or a single rule should not directly grant permissions. The risk engine provides an assessment; the policy engine decides the action within approved boundaries.

## 5. Risk signal categories

No single signal is sufficient to definitively determine whether a user is legitimate or an attacker. Combine independent signal groups, evaluate quality, and do not trust client-self-asserted data unless verified.

### 5.1. Account and authentication history signals

- Frequency of failed sign-ins within a short time window.
- Credential stuffing or password spraying from multiple sources.
- Newly created accounts, long-dormant accounts, or recently unlocked accounts.
- Recently reset passwords, recently completed recovery, or recently changed authenticators.
- Credential compromise alerts or credentials appearing in known breach incidents.
- Multiple new sessions in a short time or concurrent account sign-ins in an anomalous pattern.

These signals are often useful when evaluated over time and against the baseline of each account or account group. A single wrong password attempt may be a user typo; a wave of attempts across hundreds of accounts with a similar pattern means something different.

### 5.2. Device and authenticator signals

- Whether the device or browser profile has been used before.
- Whether the device cookie/binding or registered device key is still valid.
- Unusual changes in browser, operating system, or device characteristics.
- Device management, encryption, or policy compliance status if the organization has a trusted data source.
- An authenticator was recently added, removed, reset, or replaced.
- Whether the authentication result includes user verification, and whether the method is phishing-resistant.

User-Agent and browser fingerprints can be spoofed or change after updates. They are only supporting signals, not cryptographically proven device identities. If using device-bound keys or attestation, verify the protocol properly and understand the limitations of the attestation source.

### 5.3. Network and location signals

- IP address, ASN, network provider, and address range reputation.
- VPN, proxy, Tor exit nodes, or risky hosting infrastructure according to threat intelligence data.
- Approximate country/region and location changes within a short time.
- Sudden transitions between corporate networks and public networks.
- Rate and volume of requests from the same IP, subnet, or ASN.

IP geolocation is not completely accurate. VPNs, NAT, mobile networks, corporate proxies, roaming, and routing can cause the inferred location to differ from the real location. "Impossible travel" is only a signal to examine, not standalone proof to lock an account.

### 5.4. Behavioral signals

- Typing cadence or interaction rhythm, if there is a legitimate reason and legal basis to collect it.
- Sequence of actions differing from normal history.
- Page browsing speed, API call rate, or probing multiple features.
- Sudden changes in timing and usage patterns.
- Automated behavior or bot-like interaction.

Behavioral signals can intrude on privacy and easily create false positives for users with disabilities, assistive devices, shift work, or changing habits. Use only necessary signals, evaluate impact, and do not turn one common behavioral pattern into the sole standard.

### 5.5. Action and transaction signals

- High-sensitivity actions: changing password, email, MFA, passkey, recovery factor, or payment details.
- Creating API keys, adding OAuth apps, granting admin privileges, or changing policy.
- Transactions with unusual amount, frequency, or recipient.
- Accessing sensitive data or performing bulk data downloads.
- Requests to perform actions immediately after recovery or credential changes.

Action sensitivity is part of policy, even when device and network signals appear normal. For example, changing a recovery email requires step-up because it can alter the path to regaining account control.

### 5.6. Threat intelligence and system signals

- IP/domain/device indicators associated with attack campaigns.
- Credential compromise feeds from evaluated sources.
- Internal incidents such as alerts on the IdP, token issuer, or session store.
- Indicators of ongoing abuse in the same tenant or application.

Threat intelligence can be outdated, inaccurate, or have uneven coverage. Each source needs provenance, update timestamps, confidence levels, and a mechanism to expire stale indicators.

## 6. Signal quality and trustworthiness

Signals can be missing, stale, inaccurate, or manipulated by an attacker. The risk engine needs to store not only the value, but also the source, timestamp, and confidence.

| Attribute | Question |
|---|---|
| Provenance | Did the signal come from the browser, server, IdP, device management, or an external source? |
| Freshness | When was the signal generated and is it still relevant? |
| Confidence | What is the accuracy and verification level of the source? |
| Integrity | Can an attacker modify or forge this data? |
| Coverage | Do all users/devices have equivalent signals? |
| Privacy | Is it truly necessary to collect and store this signal? |

Absence of a signal does not mean risk equals 0. For example, if the system does not know device posture because the client does not support device management, the result should be "unknown", not automatically treated as a clean or malicious device.

### Separating observed signals from conclusions

Store the necessary raw events alongside explainable assessment outcomes:

- Observation: The IP belongs to a new ASN for the account.
- Context: The user is traveling for work and using a mobile network.
- Assessment: The location signal has low confidence and minor impact.
- Decision: Do not step-up solely on this signal; continue checking other factors.

Do not record a "fraud" label as ground truth simply because a request has a new IP or an unfamiliar user-agent.

## 7. Risk scores and risk bands

An implementation may use rule-based scoring, statistical models, or machine learning. Whichever approach is used, the direction and meaning of the score must be clearly defined.

Illustrative example in this lesson: scores from 0 to 100, where **a higher score means higher risk**. The following thresholds are only to explain the model, not default production thresholds:

| Example score | Level | Interpretation |
|---:|---|---|
| 0–24 | Low | No significant signals observed; normal authentication and authorization still required |
| 25–54 | Medium | New or unusual signals present; consider additional verification |
| 55–79 | High | Multiple suspicious signals or one signal with high confidence/impact |
| 80–100 | Critical | Strong evidence of abuse/compromise or policy requires blocking |

### Scoring approach

A rule-based model can add/subtract points based on signals, but must:

- Define weights based on data and the threat model.
- Cap contributions so a single weak signal does not dominate the entire decision.
- Avoid summing multiple correlated signals such as new IP, new ASN, and new country as three independent pieces of evidence.
- Account for freshness and confidence; stale signals should have reduced impact or expire.
- Handle strong signals separately, such as verified credential compromise.
- Preserve the reasons why the score increased for auditing and explainability.

Example: A new IP and new browser appearing together might simply be a user switching devices while traveling for work. If password spraying, session cookie usage from two incompatible regions, and a request to change the recovery email occur at the same time, risk rises significantly. The model needs to examine relationships, not just count signals.

### Do not treat a score as a probability without calibration

A score of 70/100 does not automatically mean a 70% probability of fraud. Only call it a probability when the model has been calibrated on representative data, evaluated for calibration, and monitored over time. Otherwise, call it a score or risk band.

## 8. From risk assessment to action

The policy engine translates the risk assessment into an action. Actions should be clearly defined with safe fallbacks.

| Action | When to consider | Example |
|---|---|---|
| Allow | Low risk and all authentication/authorization conditions are met | Continue session under existing permissions |
| Monitor | Signals warrant tracking but not enough reason to add friction | Log events, increase session monitoring |
| Step-up | Newer or stronger evidence is needed | Require passkey, security key, or appropriate MFA |
| Restrict | Low-risk functions can be allowed | Allow read-only access, temporarily block recovery changes |
| Hold / review | Further evaluation needed before high-consequence actions | Hold transaction for additional verification |
| Deny / revoke | Strong evidence or mandatory policy violation | Deny sign-in, revoke suspected compromised session/token |

Not every medium risk requires a challenge, and not every high risk can be solved with an OTP. If an attacker already controls the email or SIM, sending an OTP to that same channel may add no assurance. Choose independent, phishing-resistant step-up when the risk involves credential theft.

### Decision rules should consider multiple dimensions

A decision may depend on:

- Risk band and assessment confidence.
- Action type (sign-in, reading data, changing credentials, transaction).
- Current assurance and time of most recent authentication.
- Available and enrolled step-up methods.
- Account/session/credential state.
- Tenant policy, role, managed device status, and legal requirements.

For example, the same risk score of 40 might be allowed to read normal pages but require step-up before adding a passkey or creating a long-lived token.

For changing credentials, recovery factors, API keys, or executing transactions, policy can require fresh authentication as a baseline condition even when risk is low. Adaptive risk decides whether additional controls such as restrictions, holds, or stronger verification are needed; it must not lower mandatory protection requirements for an operation.

## 9. Adaptive step-up authentication

Step-up means requesting additional or refreshed authentication evidence when policy requires higher assurance or more recent authentication.

### Choosing a step-up factor

Prioritize factors aligned with the threat:

- **Passkey/WebAuthn:** phishing-resistant via origin/RP ID binding and proof-of-possession.
- **Security key:** suitable for privileged accounts or environments with device policies.
- **MFA app/TOTP:** can increase protection over password-only, but remains vulnerable to phishing and relay.
- **Push approval:** requires number matching/context and fatigue controls; do not rely solely on an Approve button.
- **SMS/voice OTP:** has limitations against SIM swap, phishing, and interception; should not be the strongest choice for privileged operations.

If the user lacks an appropriate step-up method, policy can restrict the operation and direct them to controlled recovery. Do not automatically downgrade authentication strength just to complete a transaction.

### Step-up must bind to the right transaction

For sensitive operations, the challenge should be bound to the session, user, action, and context to be confirmed. For financial transactions, displaying or signing key details such as recipient and amount reduces the risk of users approving something other than what they intended.

After step-up, the server verifies the evidence and updates the authentication context. Do not rely solely on a browser-submitted flag claiming "MFA completed".

## 10. Assessing risk throughout the session

Risk does not stop at login time. An authenticated session can change context:

- Unusual change in IP/ASN or device.
- Token used concurrently from multiple locations.
- Refresh token reuse or signs of replay.
- User recently changed password, recovery factor, or passkey.
- Compromise alert from the IdP or threat intelligence.
- A sensitive action invoked after a long period of inactivity.

The system can implement continuous/risk-adaptive session management:

1. Record initial session context: authentication time, authenticator, assurance, and device.
2. Monitor security-relevant events within the session.
3. Re-evaluate upon significant events or before sensitive operations.
4. Require step-up, restrict, revoke, or force re-authentication per policy.
5. Synchronize revocation state across instances and resource servers within SLA.

Do not re-evaluate via continuous fingerprinting to the point of creating unnecessary friction or over-collecting data. Choose events and frequency based on risk, processing capacity, and privacy.

### Tokens and sessions

If the application uses self-contained JWTs, increased risk or logout does not automatically make the token disappear. Architecture may require short token lifetimes, introspection, a denylist, token version, session lookup, or sender-constrained tokens. Refresh token rotation and reuse detection help detect certain token-copying scenarios.

## 11. Example risk assessment scenarios

### Scenario A — New device with valid passkey

The user signs in from a new laptop and verifies with a passkey matching the RP ID/origin. The new device is a new signal, but the passkey's proof-of-possession is valid and there are no other abuse indicators.

**Handling:** can allow per policy, record the new device, and send a notification. No need to lock the account solely because of a previously unseen device.

### Scenario B — Credential stuffing

A network source tries many usernames with common or leaked passwords. Many accounts see a rapid spike in failed attempts.

**Handling:** apply multi-dimensional rate limiting, detect cross-account patterns, apply appropriate bot defense, and require additional authentication when needed. Avoid permanently locking victim accounts simply because an attacker tried wrong passwords.

### Scenario C — Anomalous sign-in and recovery change

A new session appears from an unfamiliar environment, then requests changing the recovery email and adding an authenticator. These operations could give an attacker persistent account takeover capability.

**Handling:** require step-up using an existing authenticator, notify via an independent channel, optionally delay recovery changes per policy, and revoke the suspicious session.

### Scenario D — Impossible travel

An account appears in two countries within a very short time window. However, the user is using a corporate VPN and mobile network, causing IP geolocation to differ.

**Handling:** treat this as a signal needing additional context. Check session/device binding, authenticator, timestamps, ASN, and independent indicators. Do not deny based solely on two IP locations.

### Scenario E — Replayed session

A valid session token is used from two clients with incompatible behavior, or an old refresh token is used after rotation.

**Handling:** evaluate indicators of token theft, revoke the token family/session per policy, require re-authentication, and investigate the source of leakage.

### Scenario F — High-risk transaction in a familiar session

The user has been signed in for hours on a familiar device but is about to transfer a large sum to a new recipient.

**Handling:** transaction risk can be high even though login risk is low. Require appropriate transaction confirmation/step-up and apply limits or holds per policy.

## 12. Attacks attempting to evade RBA

| Attack | Attacker's goal | Countermeasure |
|---|---|---|
| IP rotation / proxy hopping | Evade IP-based rate limits or reputation | Limit by account, device, ASN, subnet, session, and velocity; avoid relying solely on IP |
| Device fingerprint spoofing | Impersonate a familiar device | Treat fingerprints as weak signals; use verified keys/device binding when appropriate |
| Low-and-slow attack | Keep each attempt below thresholds | Monitor long windows, cross-account activity, and distributed patterns |
| Account warming | Use an account gradually to build a fake baseline | Do not let recent history automatically become a trusted signal; require strong credentials and change controls |
| MFA fatigue | Trick users into approving repeated push prompts | Number matching, rate limiting, displaying context, canceling old requests, and alerts |
| Signal poisoning | Generate fake behavior or devices to skew baselines/models | Control label quality, provenance, feedback, and cap influence of self-reported data |
| Session theft | Use valid cookies/tokens to bypass login checks | Protect sessions, use sender constraints where appropriate, continuous monitoring, and revocation |
| Recovery abuse | Exploit recovery flows to change credentials | Dedicated risk assessment for recovery, independent verification, delay/notification |
| Model evasion | Tune behavior to stay under detection thresholds | Defense in depth, adversarial testing, threshold review, and layered controls |

RBA is one layer of defense. It does not replace rate limiting, bot protection, password screening, phishing-resistant MFA, session security, fraud controls, or authorization.

## 13. Risk engine architecture design

A reference architecture may include:

- **Event collector:** receives events from the authentication gateway, IdP, session service, APIs, and device systems.
- **Signal store:** stores signals with TTL, provenance, tenant, and controlled access permissions.
- **Feature service:** normalizes and builds required features from events.
- **Risk engine:** applies rules/models and returns risk band, confidence, and reasons.
- **Policy engine:** decides allow, monitor, step-up, restrict, hold, or deny.
- **Enforcement point:** enforces the decision at the login gateway, session service, or API.
- **Audit/analytics:** stores decisions and outcomes for investigation, measuring false positives/negatives, and calibration.

### Trust boundaries

- Browser-submitted data is untrusted until verified.
- Device management/attestation is only trustworthy within the scope of configured sources, keys, and workflows.
- The risk service must not create or elevate roles on its own.
- The policy engine needs to verify request identity, tenant, and action from server-side sources.
- Resource servers must still validate tokens/sessions and check authorization.
- A risk engine error or timeout must have a defined fallback; do not fail-open for all sensitive operations.

```mermaid
flowchart LR
    E["Auth / session / API events"] --> C["Event collector"]
    C --> F["Feature & signal service"]
    F --> R["Risk engine"]
    R --> P["Policy engine"]
    P --> X["Enforcement point"]
    X --> A["Allow / step-up / restrict / deny"]
    R --> L["Audit & metrics"]
    P --> L
    A --> L
    L --> M["Calibration and policy review"]
    M --> R
```

### Separating risk assessment from policy

The risk engine should return a structured result, for example:

- Risk band: medium.
- Score: value on a defined internal scale.
- Confidence: medium.
- Reasons: new device, newly created session.
- Signal freshness: observation timestamp.
- Model/rule version: evaluated version.

The policy engine then combines action type, current assurance, tenant, and account state to choose step-up or restrict. This separation lets you update policy without rewriting signal collection logic.

## 14. Java example illustrating risk policy

The following Java snippet illustrates a simple rule-based model. Higher scores mean higher risk. Weights and thresholds are illustrative only; production systems must calibrate against organizational data and policy.

```java
enum RiskBand {
    LOW, MEDIUM, HIGH, CRITICAL
}

enum ActionType {
    READ_PROFILE,
    CHANGE_RECOVERY_EMAIL,
    ADD_PASSKEY,
    CREATE_API_KEY,
    TRANSFER_FUNDS
}

enum Decision {
    ALLOW,
    MONITOR,
    STEP_UP,
    RESTRICT,
    HOLD,
    DENY
}

record RiskSignals(
    boolean newDevice,
    boolean suspiciousNetwork,
    boolean credentialCompromiseConfirmed,
    boolean abnormalVelocity,
    boolean recentRecovery,
    boolean unusualSessionUse
) {}

record RiskAssessment(
    int score,
    RiskBand band,
    String reason
) {}

final class RiskAssessmentService {

    RiskAssessment assess(RiskSignals signals) {
        if (signals == null) {
            throw new IllegalArgumentException("signals is required");
        }
        int score = 0;
        StringBuilder reasons = new StringBuilder();

        if (signals.newDevice()) {
            score += 10;
            reasons.append("new-device;");
        }
        if (signals.suspiciousNetwork()) {
            score += 15;
            reasons.append("suspicious-network;");
        }
        if (signals.abnormalVelocity()) {
            score += 20;
            reasons.append("abnormal-velocity;");
        }
        if (signals.recentRecovery()) {
            score += 15;
            reasons.append("recent-recovery;");
        }
        if (signals.unusualSessionUse()) {
            score += 20;
            reasons.append("unusual-session-use;");
        }
        if (signals.credentialCompromiseConfirmed()) {
            score = 100;
            reasons.append("credential-compromise-confirmed;");
        }

        score = Math.min(score, 100);
        RiskBand band = score < 25 ? RiskBand.LOW
                : score < 55 ? RiskBand.MEDIUM
                : score < 80 ? RiskBand.HIGH
                : RiskBand.CRITICAL;

        return new RiskAssessment(score, band, reasons.toString());
    }
}

final class AdaptivePolicy {

    Decision decide(RiskAssessment risk,
                    ActionType action,
                    boolean strongRecentAuthentication) {
        if (risk == null || risk.band() == null || action == null) {
            return Decision.DENY;
        }
        if (risk.band() == RiskBand.CRITICAL) {
            return Decision.DENY;
        }
        boolean sensitiveAction =
                action == ActionType.CHANGE_RECOVERY_EMAIL
                || action == ActionType.ADD_PASSKEY
                || action == ActionType.CREATE_API_KEY
                || action == ActionType.TRANSFER_FUNDS;
        if (sensitiveAction && !strongRecentAuthentication) {
            return Decision.STEP_UP;
        }
        if (risk.band() == RiskBand.HIGH) {
            return action == ActionType.READ_PROFILE
                    ? Decision.RESTRICT
                    : Decision.STEP_UP;
        }
        if (risk.band() == RiskBand.MEDIUM) {
            return Decision.MONITOR;
        }
        return sensitiveAction ? Decision.MONITOR : Decision.ALLOW;
    }
}
```

Limitations of the example:

- Boolean signals cannot express provenance, freshness, confidence, or unknown state; real systems need a richer data model.
- The weights are not general recommendations and should not be copied straight into production.
- `credentialCompromiseConfirmed` should only be set when a high-confidence source has been verified; do not use a single IP alert for this signal.
- The illustrative policy needs to incorporate authorization, tenant, assurance, authenticator type, account state, and risk service error handling.
- `DENY` decisions require a strong basis, audit logging, and support/recovery paths to reduce accidentally locking out legitimate users.

## 15. Calibrating and operating RBA

RBA must be operated as a policy/model system with a lifecycle, not a set-and-forget number.

### Start with clear rules

A controlled rollout approach:

1. Define the threat model and actions to protect.
2. Select a few signals with clear sources, sufficient quality, and valid purposes.
3. Build rules with understandable reasons, limited scope, and effective durations.
4. Run in shadow/observe mode to calculate risk without yet impacting users.
5. Compare results against verified incidents and user impact.
6. Pilot step-up for a small group with monitoring and rollback.
7. Expand gradually once false positives/negatives are at acceptable levels.

### Metrics to track

| Metric | Meaning |
|---|---|
| Account takeover rate | Rate of compromised accounts based on verified definitions/incidents |
| False positive rate | Legitimate users assessed as high risk or wrongly blocked |
| False negative rate | Fraud incidents not detected or not scored high enough |
| Step-up rate | Percentage of requests prompted for additional authentication |
| Step-up success/failure | Users completing or failing the additional step |
| Abandonment rate | Users dropping out of the flow due to friction |
| Challenge latency | Additional time spent on evaluation and authentication |
| Recovery/contact rate | Cases needing support intervention due to overly strict policy blocks |
| Calibration/drift | Whether scores still reflect risk and whether data distributions have shifted |

Do not optimize solely for the amount of blocked fraud. A policy can reduce fraud while creating excessive false positives, locking out users or driving them to bypass controls.

### Labels and feedback

"Fraud" labels must be based on sufficiently reliable outcomes such as investigations, account owner confirmations, or fraud-process conclusions. A failed login or a support call is not automatically fraud. Data is biased by prior policy: if a user group is always challenged, the system collects more data on that group.

When using machine learning:

- Split training, validation, and test sets chronologically.
- Check for leakage from outcomes occurring after the decision.
- Measure calibration and performance across legally permissible user groups/devices/regions.
- Monitor drift, platform changes, and attacker tactics.
- Maintain explainability, versioning, approvals, and rollback.
- Do not automatically train on every model decision or unverified feedback.

## 16. Privacy, fairness, and user experience

RBA may use sensitive data or infer habits. Collection and usage must be constrained:

- Collect only signals necessary for the defined security purpose.
- Prefer aggregated/less-identifying data when sufficient.
- Set retention periods and enforce access controls.
- Do not infer race, religion, health, political orientation, or sensitive attributes for risk scoring.
- Do not use location/IP as a direct proxy for a person's trustworthiness.
- Audit false positives across user groups with differing devices, networks, accessibility needs, and working conditions.
- Explain actions to users with helpful information without revealing details that help attackers evade detection.

### Do not penalize users for their circumstances

Users traveling for work, on mobile networks, using corporate VPNs, assistive devices, or changing work shifts may differ from baselines. The system should provide accessible step-up methods, clear recovery, and support for handling false positives. Do not use a single geographic or behavioral characteristic as the sole basis to lock an account.

### Notifications and explanations

Notifications can say "We need additional verification before changing recovery information" rather than exposing "IP in ASN X scored 37 points". Users need to know the next step, how to verify, and how to report if they did not perform the action.

## 17. Testing RBA

Test both normal outcomes and edge-case behaviors:

| Test case | Expected outcome |
|---|---|
| Familiar device, valid passkey, low-sensitivity action | Proceed if authentication and authorization pass |
| New device with no other negative signals | Do not lock automatically; apply appropriate policy |
| Multiple password attempts across multiple accounts | Detect velocity/pattern and apply rate limiting |
| New IP while user is roaming/VPN | Do not deny based on IP alone |
| Verified credential compromise | Block/step-up/revoke per incident policy |
| Adding a passkey on an older session | Require reauthentication/step-up |
| Changing recovery email after anomalous login | Independent step-up or hold per policy |
| High-risk transaction in a familiar session | Evaluate transaction risk and verify separately |
| Risk service timeout | Apply defined fallback; do not fail-open for sensitive actions |
| Missing or stale signal | Mark unknown/low confidence, do not treat as zero risk |
| One weak signal repeated multiple times | Do not double-count correlated signals |
| Attacker rotates IP or device fingerprint | Combine multi-dimensional signals and rate limits |
| New model/policy version | Shadow comparison, approval, and rollback available |
| Legitimate user hits false positive | Support/recovery workflow and audited reason available |
| Session revoked on one instance | Other instances/resource servers synchronize within SLA |

### Adversarial testing

Test scenarios where an attacker tries to evade the system:

- Splitting attempt rates across multiple IPs.
- Using residential proxies or VPNs.
- Building activity history to warm up a device.
- Sending spoofed user-agents/fingerprints.
- Exploiting newly created or long-dormant accounts.
- Replaying a session/token after risk has increased.
- Attacking recovery or adding an authenticator immediately after hijacking a session.

Test results must be recorded alongside the policy/model version and input conditions so they are reproducible and impact can be evaluated.

## 18. Design and operations checklist

- [ ] Define the threat model, assets, and actions requiring risk assessment.
- [ ] Distinguish risk assessment, authentication assurance, and authorization.
- [ ] Collect signals with clear provenance, freshness, confidence, and integrity.
- [ ] Do not treat IP, geolocation, User-Agent, or fingerprints as proof of identity.
- [ ] Separate account risk, session risk, and transaction risk where needed.
- [ ] Define score direction, risk bands, and thresholds based on real data and policy.
- [ ] Do not treat a score as a probability unless calibrated.
- [ ] Policy clearly defines allow, monitor, step-up, restrict, hold, and deny.
- [ ] Select step-up aligned with the threat; prioritize phishing-resistant methods for sensitive actions.
- [ ] Bind step-up to the correct user, session, and transaction.
- [ ] Re-evaluate sessions/tokens upon major risk events.
- [ ] Have fallbacks when the risk engine fails; do not fail-open for critical actions.
- [ ] Enforce data minimization, retention, and access control; check fairness/privacy.
- [ ] Maintain shadow mode, phased rollout, metrics, and rollback.
- [ ] Verify fraud labels and feedback before using them for training.
- [ ] Test false positives, false negatives, and detection-evasion tactics.
- [ ] Audit decisions, reason codes, and policy/model versions without exposing secrets.

## 19. Summary

Adaptive risk assessment helps a system choose protection levels according to the context of a sign-in, session, or action. It combines account, device, network, behavior, transaction, and threat intelligence signals; evaluates signal quality; and uses policy to decide allow, monitor, step-up, restrict, hold, or deny.

A risk score is only one input to a decision. It does not verify identity, does not replace assurance, and does not grant access. A sound implementation combines strong authenticators, session/token security, authorization, privacy, explainability, monitoring, and support workflows for legitimate users. When calibrated on reliable data and tested against evasion tactics, RBA increases protection while preserving an experience commensurate with risk.
