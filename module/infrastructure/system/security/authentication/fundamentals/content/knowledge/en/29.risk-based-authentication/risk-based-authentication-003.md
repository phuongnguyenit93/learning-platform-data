# Risk Score — Building and Using Risk Scores in Authentication

A user signs in with the correct password, but from a new device, via an unfamiliar proxy network, immediately after multiple failed password attempts on the same account. The system might let them sign in right away, require additional authentication, or pause sensitive operations. That decision should not rely on a single signal. A **risk score** is a way of aggregating multiple signals about an access attempt, account, device, network, and behavior to support selecting appropriate controls.

A risk score is not an identity trust score, not an authentication assurance level, and not an access permission. It is an input to a policy engine to assess the likelihood or severity of an unwanted event, such as account takeover, credential stuffing, token theft, or session abuse. A high score does not by itself prove the user is an attacker; a low score does not guarantee the request is safe.

This lesson belongs to the **Risk-based authentication** chapter of **SECURITY_AUTHENTICATION_FUNDAMENTALS**. It connects risk scores with credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity federation, and account recovery. Learners will learn to classify signals, build rules/models, calibrate thresholds, explain decisions, and prevent abuse while limiting false positives, bias, and excessive data collection.

## 1. Learning Outcomes

After this lesson, learners can:

- Explain risk scores and distinguish risk score, confidence score, identity assurance, authentication assurance, and authorization.
- Classify signals across credential, device, network/location, behavior, session/token, and business context.
- Evaluate signal quality by source, freshness, confidence, spoofability, and missingness.
- Design rule-based scoring or statistical/machine learning models suited to the data and risk.
- Select thresholds based on the costs of false accepts, false rejects, step-up, and review.
- Design tiered policies: allow, step-up, limit, hold/review, and block/revoke.
- Understand calibration, drift, feedback loops, adversarial adaptation, and model limitations.
- Explain decisions to users/operations without revealing rules sufficient for attackers to evade.
- Protect privacy, evaluate fairness, and provide appeal/alternative authentication mechanisms.
- Write test criteria for scoring, missing data, spoofing, replay, concurrency, and post-compromise response.

## 2. What is a risk score?

A risk score is a value computed by the system from signals associated with an event—for example, a sign-in attempt, a token refresh, a recovery detail change, or a transaction requiring re-authentication. The value can be:

- **Ordinal score:** low/medium/high levels or an internal scale such as 0–100.
- **Model score:** output of a classification/ranking model, not necessarily a probability.
- **Calibrated probability:** estimated probability of a specific outcome within a defined timeframe/context.

Do not call a 0-to-100 number a "probability of being hacked" if the model has not been calibrated and the outcome, population, and time horizon are not clearly defined. A score of 80 may simply represent a relatively high risk tier under internal policy; it does not mean 80% of such users are attackers.

### 2.1. Defining the right outcome

Before scoring, define what the system is predicting or assessing:

- Likelihood that a sign-in attempt is credential stuffing.
- Likelihood that the current session has been hijacked.
- Risk that a token is being replayed or a refresh token is being reused.
- Risk of an operation such as changing an email, adding a passkey, or transferring funds.
- Need for step-up to protect a high-value resource.

These outcomes are not the same. A sign-in from a new device may carry low risk for an account reading public news, yet high risk if it can add an administrative credential or change a payout account.

### 2.2. Unit of evaluation

A risk score must be tied to a clear entity and point in time:

| Unit | Example | What to define |
| --- | --- | --- |
| Login attempt | A password/passkey entry | Which signals exist before and at authentication time? |
| Session | Active web session | Does risk change over time or across devices? |
| Token use | Request using access/refresh token | What are the audience, sender binding, replay status, and token age? |
| Account change | Adding passkey, changing email, resetting MFA | What is the risk and impact if an attacker succeeds? |
| Transaction | Transferring funds, exporting data, changing permissions | What specific resource and impact need protection? |

Do not reuse an old login score to decide every subsequent action. Risk context can change by request, device, token, resource, and time.

## 3. Distinguishing risk scores from other concepts

| Concept | Question answered | Example |
| --- | --- | --- |
| Risk score | What risk level does this event pose under the threat model? | Login from unfamiliar device with token reuse indicators |
| Confidence score | How much does the system trust a result/signal? | IP geolocation has low confidence |
| Identity proofing assurance | To what extent has the claimed identity been verified? | Document/eID evidence verified |
| Authentication assurance | Which method and assurance level did the session use? | Passkey/WebAuthn, MFA, certificate |
| Authorization | What is the principal permitted to do on which resource? | User only has read permission for workspace A |
| Fraud score | Likelihood or severity of fraud under a business definition | Transaction shows mule/fraud indicators |

A new device can raise the risk score without weakening the validity of a passkey. Conversely, a valid passkey does not automatically make every transaction low risk. The system must keep authentication results, assurance level, risk context, and authorization decisions separate.

## 4. Input signal categories

A risk engine can aggregate multiple signal groups. Each group has different limitations and trust levels.

### 4.1. Credential and authentication

- Number of wrong password attempts, attempt velocity, and distribution across accounts/IPs/devices.
- Recently reset passwords, credentials reported leaked, or credentials appearing in compromise lists from trusted sources.
- Failed/denied MFA challenges or signs of MFA fatigue.
- Authentication method: password, OTP, passkey/WebAuthn, security key, certificate.
- Timestamp and assurance level of the most recent authentication.
- Whether a passkey had user verification, authenticator/device context, and phishing-resistance policy.
- Expired or revoked certificates, invalid chains, or changed client identity.

Do not treat a correct password as sufficient to ignore all other signals. Likewise, do not treat a correctly entered OTP as proof against phishing or real-time relay.

### 4.2. Device and application

- New/familiar device, device binding, or managed status.
- OS/browser/app version, integrity signals, and patch level where justified.
- Signs of emulators, automation, tampering, or malware based on observable capabilities.
- Unusual changes in cookie/session, browser profile, or device key.
- Devices reported lost by the user or revoked by an administrator.

Device fingerprints can be inaccurate, spoofed, and carry privacy impacts. Do not treat a stable fingerprint as definitive hardware identity; use managed devices or cryptographic keys when high assurance is required.

### 4.3. Network and location

- IP reputation, ASN/ISP, network type, and hosting provider.
- VPN, proxy, Tor, corporate egress, and egress point changes.
- IP geolocation, estimated country/region, and impossible travel.
- Rate, number of accounts tried from the same source, and network distribution.
- Trustworthiness of forwarded headers and proxy chains.

IP/location signals have finite accuracy. Corporate VPNs, mobile networks, NAT, and roaming can cause legitimate changes. Do not use a new country as the sole evidence to lock an account.

### 4.4. Behavior and history

- Access timing, frequency, and interaction cadence relative to baseline.
- Application navigation paths, sensitive actions, and automated behavior.
- Count of login attempts, password resets, email changes, or authenticator additions.
- Unusual post-login activity, such as large data downloads or creating many tokens.
- History of disputes, chargebacks, fraud cases, or confirmed incidents.

Behavioral signals can reflect legitimate changes such as business travel, job changes, or using assistive devices. Check false positives and do not infer sensitive personal traits from behavior.

### 4.5. Session and token

- Session age, idle time, absolute lifetime, and revocation status.
- Token issuer, audience, scope, expiry, `jti`/reference, and sender constraints.
- Refresh token rotation/reuse, token family, and device/client.
- Session ID rotation, cookie anomalies, and concurrent session behavior.
- Signs of an access token being used across incompatible contexts.

A token with a valid signature can still be stolen. A session properly authenticated initially can become risky when the device is compromised or a refresh token is replayed.

### 4.6. Resource and business context

- Value/sensitivity of requested data.
- Standard account versus privileged account.
- Read-only action versus irreversible state change.
- Tenant, role, amount, recipient, and transaction state.
- Timing, limits, velocity, and anomalies compared to resource history.

Risk scoring must consider the impact of an erroneous request. The same login context may be acceptable for viewing an informational page while requiring step-up before changing recovery details or transferring funds.

## 5. Signal quality, provenance, and freshness

Not all signals are equally trustworthy. Each feature needs metadata to prevent a wrong or stale value from dominating decisions.

| Attribute | Question | Example |
| --- | --- | --- |
| Source/provenance | Where did the signal come from? | Socket IP, trusted proxy, authenticator, vendor |
| Freshness | When was the signal observed? | GPS from 30 minutes ago is not current location |
| Confidence/quality | How accurate is the source? | IP city estimates have high error margins |
| Coverage | Is the signal present across all clients? | Mobile has device posture while desktop browser does not |
| Spoofability | Can an attacker easily modify/forge it? | Client-sent headers can be spoofed |
| Stability | Does the signal legitimately change often? | Mobile network IPs change continuously |
| Privacy impact | Does collection intrude on privacy? | Precise GPS and detailed behavioral telemetry |

### Missing data does not mean high risk

A device not supporting a signal or a user declining GPS should not automatically receive a high risk score. Distinguish:

- Signal absent: no data available.
- Signal unknown: data exists but cannot be classified.
- Signal invalid: malformed or invalid data.
- Signal stale: data is too old.
- Signal suspicious: concrete evidence of anomaly.

Each state requires separate handling. For example, missing GPS has no impact if the system does not require GPS; a forwarded IP header not arriving from a trusted proxy must be ignored rather than used to determine client IP.

## 6. How to build a risk score

There is no universal formula for every product. Start with the threat model and policy; choose a method only as complex as justified by the data, scale, and explainability requirements.

### 6.1. Rule-based scoring

Rule-based scoring adds/subtracts points or assigns tiers based on explicit conditions. It is easy to explain and fits situations with limited data, relatively clear threat models, or a need for manual control.

Illustrative example:

| Signal | Illustrative risk points |
| --- | ---: |
| Previously unseen device | +15 |
| Unknown hosting ASN | +10 |
| Multiple recent failed logins | +20 |
| Confirmed refresh token reuse | +50 or block rule |
| Valid passkey/WebAuthn on registered device | May partially reduce risk per policy |
| Missing/low-confidence IP geolocation | Do not add points by default |

These numbers only illustrate point addition, not production recommendations. A positive signal should not be allowed to completely erase an explicit compromise event. Certain conditions should be independent hard rules—for instance, a revoked token or invalid signature must deny regardless of total score.

### 6.2. Weighted score

A simple model may use:

~~~text
raw_score = Σ(weight_i × normalized_feature_i)
~~~ 

Where:

- Features are normalized according to clear definitions.
- Weights reflect relevance to the outcome, calibrated with data/evaluation.
- Raw sensitive data is not fed directly into the formula unless needed.
- Highly correlated features are handled to avoid counting the same event multiple times.

Weighted scores can still fail if weights are chosen purely by intuition, data is biased, or features can be manipulated by attackers. Test against real scenarios and outcomes.

### 6.3. Statistical/ML model

Statistical or machine learning models can learn relationships between features and outcomes from historical data, such as logistic regression, tree-based models, or anomaly detection. Selection depends on:

- Are outcome labels sufficiently reliable and representative?
- Does the data include legitimate cases that were wrongly blocked?
- Is the model explainable and operable?
- Can drift, calibration, bias, and adversarial manipulation be monitored?
- Are versioning, rollback, and pre-deployment checks in place?

Do not use a complex model just because you can. Rule-based policies can be easier to control for mandatory conditions like revoked tokens, invalid signatures, or disabled accounts.

### 6.4. Combining hard rules and risk models

An architecture often separates:

1. **Protocol/security validation:** check signature, issuer, audience, expiry, CSRF, PKCE, nonce, and token state. Deny immediately if invalid.
2. **Hard policy:** disabled account, revoked credential, known compromise, legal restriction, or revoked permissions.
3. **Risk scoring:** aggregate soft signals to assess anomaly level.
4. **Decision policy:** choose allow, step-up, hold/review, or block.

A risk score must never override cryptographic verification failures or restore revoked permissions.

## 7. Feature normalization and score calibration

### 7.1. Feature normalization

Features need clear definitions:

- Valid values, value ranges, and outlier handling.
- Time windows (e.g., failed attempts in 10 minutes).
- Grouping keys by account, device, IP, ASN, or tenant.
- Handling bot traffic, NAT, and shared networks.
- Whether the signal depends on client type, country, or device.

Do not let the same feature carry different meanings between web and mobile without metadata. For instance, "new device" needs a definition covering device registration and baseline retention period.

### 7.2. Calibration

If a model claims its output is a probability, check calibration: in the group predicted at 10%, is the actual outcome rate close to 10% within the defined population and time horizon? Calibration can vary across user cohorts, regions, client types, and time.

If using only an ordinal score, explicitly call it a score/risk band rather than presenting it as a probability. Historical validation, holdout sets, reliability curves, and cohort analysis can check stability.

### 7.3. Cost-based threshold selection

Thresholds should not depend solely on overall accuracy. Consider:

- False accept: attacker is allowed to proceed.
- False reject: legitimate user is blocked.
- Step-up cost: extra interaction, time lost, or needing another device.
- Review cost: staffing and handling time.
- Delay/hold cost: business impact.
- Missed detection: undetected incident.

Admin accounts, high-value transactions, and recovery changes can use different thresholds from normal data viewing. Thresholds must be measured using data and business evaluation; there is no universal number.

## 8. From risk score to decision

A risk score is only useful when tied to a clear policy. An illustrative tiering:

| Risk band | Decision | Example control |
| --- | --- | --- |
| Low | Allow | Continue session under existing permissions |
| Medium | Step-up | Require passkey, security key, or appropriate MFA |
| High | Limit / hold | Pause sensitive action, additional verification, or human review |
| Critical/confirmed compromise | Block / revoke | Deny request, revoke session/token, lock compromised credential, and respond to incident |

### 8.1. Step-up authentication

Step-up demands stronger or fresher authentication evidence as risk rises. Method selection depends on:

- Required assurance level for the action.
- Enrolled methods and phishing resistance.
- Risk that recovery/MFA channels are compromised simultaneously.
- Whether the current device can use the authenticator.
- Accessibility requirements and alternative methods.

Passkey/WebAuthn or security keys are usually suited when phishing resistance is required. OTP can be useful in some cases but is vulnerable to phishing/real-time relay; SMS carries SIM swap and carrier risks. Never step-up using the very channel suspected of being compromised.

### 8.2. Hold and human review

When risk is high but evidence is insufficient for a permanent block, sensitive operations can be held and routed for review. Reviews require:

- Explainable reasons and signals.
- Reviewers with appropriate permissions and audit logging.
- Defined processing SLAs.
- A method for the user to prove account control.
- An appeal and remediation mechanism when the system errs.

### 8.3. Block and revoke

Use hard blocks only with strong evidence or mandatory policy. When compromise is confirmed, blocking the current request is not enough: revoke related sessions, refresh tokens, and compromised token bindings/credentials, inspect account changes, and monitor re-authentication.

## 9. Impact of risk scores on sessions and tokens

Risk scores can change throughout the session lifecycle:

- At login, the score helps decide whether to issue a session or require step-up.
- During an active session, new signals can raise risk and trigger re-authentication.
- When a refresh token is used, reuse detection or client/device mismatch can trigger revocation.
- When an access token calls a sensitive API, risk policy can require step-up or transaction confirmation.
- On logout, password reset, or account disablement, revocation status must take effect independently of the risk score.

Do not embed a long-lived risk score inside a JWT and treat it as an immutable decision. If scores need updating, store state server-side or use policy decisions with explicit version/timestamps. Resource servers must still validate tokens and authorization.

### Continuous authentication

Continuous/risk-adaptive authentication evaluates signals throughout a session rather than only at login. It can detect session hijacking or post-login anomalies. However, continuous collection impacts privacy, performance, and UX; monitor only necessary signals, set retention limits, and do not require continuous GPS or behavioral biometrics without justification.

## 10. Trust boundaries and risk engine architecture

~~~mermaid
flowchart TD
    A[Login / API / sensitive action] --> B[Signal collectors]
    B --> C[Credential and auth signals]
    B --> D[Device, network and location signals]
    B --> E[Session, token and behavior signals]
    B --> F[Resource/business context]
    C --> G[Feature validation and freshness]
    D --> G
    E --> G
    F --> G
    G --> H[Risk scorer]
    H --> I[Policy decision engine]
    I --> J[Allow]
    I --> K[Step-up]
    I --> L[Hold / review]
    I --> M[Block / revoke / incident]
    I --> N[Audit and feedback]
~~~

### Components

- **Signal collectors:** collect data from authenticators, session stores, gateways, device management, and threat intelligence feeds.
- **Feature validation:** verify source, freshness, schema, confidence, and handle missing data.
- **Risk scorer:** compute scores using versioned rules or models.
- **Policy engine:** enforce hard rules, action-based thresholds, and compliance requirements.
- **Enforcement points:** login service, token endpoint, API gateway, application backend, and transaction service.
- **Audit/feedback:** log decisions, reason codes, model/policy versions, and subsequent outcomes.

### Trust boundaries

- Do not trust client-self-asserted location/device metadata without verification.
- Do not trust forwarded IP headers unless the request arrives from a trusted proxy with a configured chain.
- Do not allow vendors/models to grant permissions directly; the policy engine and backend hold final authority.
- Do not let clients alter scores, risk bands, or step-up results.
- Do not let risk service failures automatically turn into `allow` for sensitive resources.
- Restrict access to biometric, IP, behavioral, and token data from teams that do not need it.

## 11. Decision explainability and anti-evasion

Users need to know what action to take next, but do not necessarily need to see every detail of the model. Exposing exact rules like "only block ASN X" or "velocity threshold Y" lets attackers adjust behavior to evade detection.

### Reason codes

Internal reason codes can be recorded, such as:

- `NEW_DEVICE_CONTEXT`
- `CREDENTIAL_FAILURE_BURST`
- `UNUSUAL_NETWORK_CONTEXT`
- `TOKEN_REUSE_DETECTED`
- `SESSION_AGE_EXCEEDED`
- `HIGH_VALUE_ACTION_REQUIRES_STEP_UP`

Reason codes need stable definitions, versions, and feature sources. The user interface can display safe messages like "We need additional verification before continuing" rather than exposing detailed detection signals.

### Explainability for operations

Security personnel need to know:

- Score/risk band and the outcome being evaluated.
- Top contributing features and their freshness.
- Model/policy version.
- Final decision and any rule overrides that fired.
- Enforced action (step-up, hold, revoke).
- Subsequent outcome to evaluate false positives/negatives.

Never log tokens, passwords, OTPs, private keys, or raw biometric data. Use IDs/references and pseudonymized data.

## 12. Fairness, privacy, and model governance

Risk scoring can produce disparate impact if features or training data reflect disparities across geography, devices, accessibility, or user groups.

### 12.1. Fairness and false positives

- Evaluate false reject/step-up rates across appropriate and permissible cohorts.
- Do not use sensitive attributes or proxies for sensitive attributes without clear legal/policy justification.
- Check impacts on users in regions with poor geolocation, shared networks, or older devices.
- Provide alternative authentication methods and appeals.
- Evaluate whether a signal creates an adverse loop: blocked → forced onto weaker recovery → continually scored high risk.

Do not optimize solely for detection rate. A model that blocks many legitimate users can cause major harm and push users to circumvent policies.

### 12.2. Data minimization

- Collect features necessary for the defined outcome.
- Prefer de-identified categories/metadata over exact coordinates, content, or raw data.
- Do not retain location/behavioral history indefinitely.
- Restrict access, audit queries, and set purpose-bound retention.
- Separate operational data, fraud investigation, and analytics.
- Provide notices on usage purposes according to applicable laws and policies.

### 12.3. Model governance

For statistical/ML models:

- Version datasets, feature definitions, models, thresholds, and policies.
- Check bias, calibration, precision/recall, and drift before rollout.
- Use shadow mode or canary testing to compare before enforcement.
- Maintain approved rollback and fallback policies.
- Monitor data/vendor source changes and feature distributions.
- Record overrides/reviews for improvement without treating every reviewer decision as ground truth.

## 13. Adversarial adaptation and feedback loops

Attackers can observe system responses, distribute requests, or rotate proxies/devices to lower scores. Therefore:

- Do not publish full weights, thresholds, or sensitive signal lists.
- Combine independent signals rather than relying on a single IP/device fingerprint.
- Rate limit across multiple dimensions (account, device, IP/ASN, token, endpoint) with global caps.
- Detect distributed behavior across multiple accounts and multiple sources.
- Keep hard rules for verifiable events such as revoked credentials, invalid signatures, or confirmed token reuse.
- Monitor feature drift and indicators of model evasion.
- Conduct adversarial testing in controlled environments; do not alter thresholds merely because of an unverified traffic spike.

### Dangerous feedback loops

If a model is trained only on allowed requests, it lacks data on blocked requests and can reinforce existing biases. If every blocked request is labeled an attacker, the model mistakenly learns false positives as fraud. Independent outcome labels are needed—such as confirmed incidents, resolved appeals, investigations, and transaction outcomes—recording label certainty.

## 14. Practical scenario: signing in to an admin account

An administrator normally signs in from a company laptop with a passkey. Today a request uses the correct password from a new device via a hosting ASN, then attempts to create a new passkey and export customer data.

### Analysis

1. A correct password only proves credential knowledge; it does not prove the sender is the legitimate administrator.
2. A new device and hosting ASN are signals to inspect, though each alone might have a benign explanation.
3. Adding a passkey is a credential change with long-term impact; it requires strong step-up and may require confirmation with an existing authenticator.
4. Exporting customer data is a sensitive action; policy may require re-authentication, separate permissions, and approval.
5. If there is a credential stuffing burst, token reuse, or evidence of endpoint compromise, block and revoke related sessions/tokens.

### Appropriate decision

- Do not allow adding a passkey based solely on a password.
- Require an enrolled passkey/security key or an appropriately assured recovery process.
- Hold data export until verification is complete.
- Record reason codes and audit logs; notify the user via a verified channel.
- If compromise is confirmed, revoke sessions/tokens, audit credential changes, and investigate accessed data.

The score helps select the action; admin permissions are still checked at the authorization layer. Never skip export approval requirements just because of a low risk score.

## 15. Pseudocode: risk scoring and policy decision

The following code illustrates separating mandatory security checks, risk scoring, and policy decisions. Scores/thresholds are not values for direct production use.

~~~ts
type RiskDecision =
  | { action: "ALLOW"; score: number; reasons: string[] }
  | { action: "STEP_UP"; score: number; method: string; reasons: string[] }
  | { action: "HOLD"; score: number; reasons: string[] }
  | { action: "BLOCK"; score: number; reasons: string[] };

async function evaluateAuthentication(event): Promise<RiskDecision> {
  // Protocol validation is mandatory and independent of risk score.
  const protocol = await validateCredentialAndProtocol(event);
  if (!protocol.valid) {
    return { action: "BLOCK", score: 100, reasons: ["INVALID_CREDENTIAL_OR_PROTOCOL"] };
  }

  const signals = await collectValidatedSignals(event);
  const features = normalizeFeatures(signals, {
    includeFreshness: true,
    preserveUnknown: true,
    discardUntrustedClientClaims: true
  });

  const modelResult = await riskModel.score(features);
  const policy = policyForAction(event.requestedAction);

  if (await hardCompromiseRuleMatches(event, signals)) {
    return { action: "BLOCK", score: modelResult.score, reasons: ["CONFIRMED_COMPROMISE"] };
  }
  if (modelResult.score >= policy.holdThreshold) {
    return { action: "HOLD", score: modelResult.score, reasons: modelResult.reasons };
  }
  if (modelResult.score >= policy.stepUpThreshold) {
    return {
      action: "STEP_UP",
      score: modelResult.score,
      method: policy.phishingResistantMethod,
      reasons: modelResult.reasons
    };
  }
  return { action: "ALLOW", score: modelResult.score, reasons: modelResult.reasons };
}
~~~

This is pseudocode, not a concrete API. In a real system:

- Never allow a failed protocol validation to pass because a risk model returned a low score.
- Hard rules must be defined separately with explicit precedence.
- Policy thresholds must align with the action/resource and be calibrated with data.
- Store model/policy version, feature provenance, timestamp, and reason codes.
- Do not return full internal scores to clients if doing so helps attackers evade detection.
- Handle risk service errors with fail-safe policies; do not default to `allow` for sensitive actions.

## 16. Acceptance criteria and testing

| Scenario | Expected result |
| --- | --- |
| Valid credential, familiar device, no anomalous signals | Allow per active authorization and policy |
| Correct password but with credential stuffing burst and new device | Risk increases; step-up/hold per policy, no automatic privilege grant |
| Revoked token or invalid signature | Deny regardless of risk score |
| Confirmed refresh token reuse | Revoke related token family/session and trigger response |
| Missing or low-confidence IP geolocation | Do not automatically add high risk merely for missing data |
| User on corporate VPN | Evaluate network context by source; avoid IP-only false positives |
| Spoofed GPS/device location | Do not use as sole evidence; verify provenance and other signals |
| Valid passkey but action is adding a new authenticator | Apply step-up/confirmation policy per sensitivity |
| Low risk score but user lacks resource permission | Authorization denies |
| High risk score without clear compromise evidence | Appropriate step-up/hold/review; appeal path available |
| Risk service timeout | Apply approved fallback; sensitive actions do not automatically allow |
| Stale feature or untrusted source | Mark stale/invalid and handle per policy |
| Model version change | Canary/shadow and metric checks before full enforcement |
| Increased false reject rate in a cohort | Alert, investigate bias/quality, and mitigate impact |
| Sudden shift in model output | Drift alert, rollback, or switch to fallback policy |
| Attacker distributes requests across many IPs | Multi-dimensional rate limit/aggregation; do not rely on a single IP |
| Logout/credential revoke after confirmed compromise | Sessions/tokens/credentials revoked within SLA and audited |

### Operational metrics

Monitor:

- Precision, recall, and false positives/false negatives for defined outcomes.
- Rates of allow, step-up, hold, block, and step-up completion.
- Appeal rates and review outcomes.
- Calibration and drift over time/across cohorts.
- Risk engine latency, missing/stale feature rates, and vendor errors.
- Detected incidents, time from detection to revocation, and residual loss.
- Decision override rates and reasons.

Do not use overall accuracy as the sole metric, especially when fraud outcomes are rare. Examine precision/recall, cost matrices, and user impact.

## 17. Self-check exercise

An enterprise platform has a web app, mobile app, and APIs. Employee accounts use passkeys; admin accounts have permission to export data and add authenticators. The current risk engine uses IP country, new device, failed password count, and login time.

Tasks:

1. Define the outcomes the risk score should predict for login and for adding an authenticator.
2. Add features covering session/token, credential, device posture, and resource; explain the source and limitations of each feature.
3. Distinguish absent, unknown, stale, and suspicious signals; propose how to handle each.
4. Design an initial rule-based score and list hard rules that must not be overridden by the score.
5. Define risk bands and allow/step-up/hold/block actions for each action type.
6. Explain how to calibrate thresholds and evaluate false accepts/false rejects.
7. Describe how to test fairness, privacy, drift, and adversarial adaptation.
8. Write test cases for token revocation, VPN, spoofed location, refresh reuse, risk service outage, and false positives.

**Evaluation guide:** a strong solution defines outcomes, evaluation units, and feature quality; separates authentication from risk scoring and authorization; selects impact-based thresholds; includes step-up/review/appeal; and specifies post-deployment model monitoring.

---

**Key Takeaways:** a risk score aggregates signals to estimate the risk level of a sign-in, session, token, or action. Define outcomes clearly, evaluate feature provenance and freshness, combine hard rules with scoring, calibrate thresholds by mistake costs, and translate scores into auditable policies. **A low score never replaces credential verification or authorization; a high score does not by itself prove a user is an attacker.** Protect privacy, monitor drift/fairness, and provide step-up/review/appeal so the system is both secure and fair.
