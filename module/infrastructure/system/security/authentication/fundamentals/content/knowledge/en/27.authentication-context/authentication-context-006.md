# Risk Signals

> **Chapter:** Authentication context  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS  
> **Focus:** Collecting and evaluating risk signals during authentication, understanding the limits of IP, device, location, and behavior, and choosing proportionate responses such as allow, step-up, hold, or deny.

## 1. What Are Risk Signals in Authentication Context?

A **risk signal** is a piece of data or an event that helps a system estimate whether an authentication request is anomalous or likely abusive. Signals can come from the current request, device, network, account history, login behavior, or threat intelligence.

For example, an employee normally logs in from a company laptop in the city where they work. A new login appears from an unseen device and an anonymizing network, followed immediately by multiple wrong password attempts. These indicators may prompt the system to require a passkey or additional MFA, restrict sensitive operations, or route to manual review.

Risk signals are not definitive proof that a user is an attacker. A new IP may result from business travel; a new device may be a replacement machine; network-inferred location can be inaccurate. A single signal is typically just one part of the context to evaluate.

In the `SECURITY_AUTHENTICATION_FUNDAMENTALS` module, risk signals help learners understand how systems adapt authentication workflows to context, protect credentials and sessions, and avoid turning speculative data into identity conclusions.

### Learning Outcomes

After this lesson, learners will be able to:

- Classify network, device, location, behavioral, account, and credential signals.
- Evaluate the provenance, reliability, freshness, and limits of each signal.
- Distinguish risk signals from authentication evidence and authorization decisions.
- Design risk-based authentication and step-up policies.
- Handle false positives, false negatives, missing signals, and conflicting signals.
- Protect privacy, reduce bias, and test evasion resistance.

## 2. Where Do Risk Signals Sit in the Authentication Flow?

Systems typically gather signals before, during, and after the user presents credentials. Signals can influence authentication decisions, yet must never bypass credential verification.

~~~mermaid
flowchart TD
    R["Login request"] --> S["Collect signals"]
    S --> Q["Assess quality and freshness"]
    Q --> E["Evaluate risk per policy"]
    E --> D{"Risk level / requirement"}
    D -->|"Low, eligible"| A["Proceed to verify credentials"]
    D -->|"Medium"| U["Step-up / additional verification"]
    D -->|"High or clear indicators"| B["Restrict / deny / review"]
    A --> V["Verify credentials"]
    U --> V
    V --> C{"Authentication succeeded?"}
    C -->|"No"| X["Deny and record"]
    C -->|"Yes"| Z["Authorization per resource"]
~~~

Real workflows may assess risk before selecting an authentication method, then re-evaluate after receiving the MFA/passkey result. For example, a new device might trigger step-up; a valid passkey with user verification can reduce certain risks, yet does not eliminate account and permission checks.

### Separating Three Decisions

1. **Risk evaluation:** How anomalous or prone to abuse is the request?
2. **Authentication:** Did the subject prove control over credentials per policy?
3. **Authorization:** What is the authenticated subject permitted to do on a specific resource?

Never substitute a risk score for a WebAuthn signature, password, MFA, or token validation. Nor should a successful authentication result automatically permit every action.

## 3. Common Signal Categories

### Network and Access Source Signals

- IP address and ASN.
- Corporate network, mobile network, public Wi-Fi, or hosting provider.
- VPN, proxy, Tor exit node, or anonymization service.
- Country/region inferred from IP.
- IP reputation and intelligence on botnets, scanners, or attack sources.
- Request velocity, login attempt frequency, and number of accounts targeted from the same source.

IPs can be shared behind NAT, change rapidly on mobile networks, or be geolocated inaccurately. VPNs and proxies can be legitimate; using them does not automatically prove malicious intent. Reputation feeds can also be stale, lack context, or misclassify an address range.

### Device and Client Signals

- Previously registered/recognized device or browser.
- Operating system, application version, and browser version.
- Patch level or security configuration if the platform supplies trustworthy evidence.
- Application-managed cookies or device identifiers.
- Attestation results when an appropriate, trusted mechanism exists.
- Indicators of automated clients, emulators, or anomalous environments.

User-agents and fingerprints can be spoofed, shift after updates, and cause misidentification. Do not treat a fingerprint as a durable identifier or proof that a specific person is operating the device. If using device binding/attestation, determine the exact issuer and scope of guarantees.

### Location and Time Signals

- Approximate location from IP.
- Timezone or time of activity.
- Distance and elapsed time between two logins.
- Impossible travel patterns under the chosen data model.
- Logins at unusual hours compared to account history.

IP location is only an estimate, not a user's exact coordinates. VPNs, roaming, centralized gateways, and faulty geolocation data can generate false impossible travel alerts. Never ask users for precise location without a clear requirement.

### Behavioral Signals

- Frequency and cadence of credential entry.
- Failure counts and patterns of testing multiple usernames or passwords.
- Unusual navigation and interaction patterns.
- Time from login to sensitive action.
- Sudden shifts in usage patterns or transaction sizes.
- Indicators of automation or unnaturally rapid repeated operations.

Human behavior varies widely. Users may rely on assistive technology, different keyboards, shift work, or changing habits. Do not equate fast, slow, or atypical interaction with fraud.

### Account and Credential Signals

- Account age and login history.
- Recent password resets or signs of credential stuffing.
- Recent MFA changes, new passkey additions, or backup factor removals.
- Multiple account recovery attempts within a short window.
- New sessions/tokens created from anomalous contexts.
- Credentials reported lost, revoked, or present in verified breach feeds.
- Changes to recovery email/phone, payment methods, or privileges.

Authentication factor change signals are particularly critical because attackers often seek to swap credentials or recovery methods after hijacking a weak session.

## 4. Evaluating Signal Quality

Not all signals are equally trustworthy. Before feeding them into decisions, evaluate at least these dimensions:

| Dimension | Question | Example |
|---|---|---|
| **Provenance** | Who generated the signal and via which channel? | IP from a trusted proxy versus a client-sent header? |
| **Integrity** | Can the client tamper with or spoof the signal? | User-agent is easily forged; attestation requires source verification |
| **Freshness** | When was the data produced? | Threat feed updated minutes ago or months ago? |
| **Confidence** | How certain is the measurement? | Approximate IP location versus a verified device? |
| **Relevance** | Does the signal pertain to the risk under evaluation? | A VPN may be irrelevant for a traveling employee |
| **Coverage** | Is the signal available across all user cohorts? | Some devices do not supply attestation |
| **Manipulability** | How easily can an attacker alter the signal? | IP changes via proxy; device cookies can be copied |

### Missing Data Does Not Imply High Risk

A browser omitting device details may be due to privacy protections or platform policy. An unresponsive threat intelligence feed may be a service outage. Never default to treating "unknown" as suspicious.

Distinguish among:

- **Known benign:** trustworthy evidence indicates normal conditions.
- **Known risky:** suitable evidence indicates elevated risk.
- **Unknown/unavailable:** insufficient data to conclude.
- **Conflicting:** multiple sources report contradictory signals.

Policy must specify how to handle each state. Do not turn a signal provider outage into mass account lockouts.

### Do Not Trust Self-Asserted Client Headers

Headers such as `X-Forwarded-For`, `X-Device-Trust`, or fields like `trusted=true` can be trusted only when added by a proxy/gateway within trusted infrastructure over a controlled path. If an Internet client can inject that header directly, an attacker can spoof a trusted IP or device.

Proxy chains must explicitly configure trusted hops; never take the first element of a forwarding header without verifying its source. Similarly, attestation signals must be verified per protocol and trust store rather than blindly reading app-submitted flags.

## 5. From Signals to a Risk Score

Systems can use rules, statistical models, or machine learning models to combine signals into a risk assessment. A score is a policy aid, not an absolute truth about the user.

### Simple Rule Model

Examples:

- Multiple failed logins within a short window: elevate risk.
- New device combined with recent recovery method change: elevate risk significantly.
- Valid passkey with user verification: can reduce risks associated with phishing/credential theft.
- IP from a verified corporate VPN: do not automatically elevate risk.
- Signal source unavailable: mark as `unknown` and apply fallback.

Do not mechanically sum scores when signals are correlated. For example, an unfamiliar country IP, unfamiliar ASN, and VPN may all stem from the same network characteristic; adding all three as independent evidence exaggerates risk.

### Illustrative Risk Score Example

~~~text
risk_score = evaluate(
    network_context,
    device_context,
    account_history,
    credential_events,
    request_behavior
)

if risk_score >= HIGH_THRESHOLD:
    decision = "deny_or_manual_review"
elif risk_score >= STEP_UP_THRESHOLD:
    decision = "step_up"
else:
    decision = "continue"
~~~

This is a conceptual model, not a scoring algorithm for direct use. Thresholds must be calibrated using appropriate data, validated against false positives/false negatives, monitored for drift, and approved by policy owners.

### Models Must Be Explainable

When a request triggers step-up or is blocked, operations teams need to know which signal groups contributed to the decision. You do not need to expose detailed rules to attackers, yet audit records must suffice for investigation, user support, and debugging.

Do not retain full raw inputs solely to explain the model. Store reason codes, policy versions, confidence levels, timestamps, and minimal source metadata.

## 6. Risk-Based Authentication and Adaptive Authentication

**Risk-based authentication (RBA)** adjusts verification intensity based on request risk. **Adaptive authentication** typically refers to how a system varies authentication methods or steps dynamically based on context.

Examples:

| Context | Appropriate Response |
|---|---|
| Familiar device, valid credential, no anomalous signals | Continue standard authentication flow |
| New device, yet account and request show no other indicators | Require passkey or MFA per policy |
| Multiple wrong attempts and automation indicators | Rate limit, appropriate challenge, or temporarily block source |
| Recovery method changed followed by high-value action request | Step-up with previously registered factor or review |
| Strong evidence of session/token theft | Revoke sessions/tokens and require re-verification |
| Location data unavailable | Rely on other signals or fallback; do not deny automatically |

RBA can reduce friction for legitimate users while increasing scrutiny when anomalies arise. However, the system must guarantee every request still satisfies mandatory baseline authentication; a low risk score must never bypass policy-mandated MFA or strong authentication.

## 7. Step-Up Authentication

**Step-up authentication** requires the user to re-verify or use a stronger method prior to a high-risk request.

Examples:

- A user logged in with a valid session wants to change their recovery email.
- An already logged-in employee needs to export an entire dataset.
- An account just logged in from a new device and attempts to create an API key.
- A user initiates a transaction exceeding a value threshold.

### Choosing the Step-Up Factor

Prefer a factor with appropriate assurance that is independent of any potentially compromised factor. If the threat is phishing, requesting another OTP over a similarly phishable channel may fail to address the root risk. Passkeys/WebAuthn bound to the RP ID/origin resist phishing better than passwords and manually entered OTPs.

### Binding Step-Up to the Action

Do not merely ask whether the user recently re-authenticated. Bind the result to:

- The subject and session executing the action.
- The authentication method and level completed.
- The authentication timestamp and freshness window.
- The specific resource/action if required by the workflow.
- A nonce/challenge or transaction context to prevent reusing the result for another action.

A successful step-up to view a profile is not automatically sufficient to transfer account ownership or wire funds. High-value operations may require separate transaction confirmation or independent approval.

## 8. Signals and Credentials/Sessions

The risk engine should understand credential lifecycle events:

- A new credential is enrolled.
- A passkey or security key is revoked.
- MFA is reset or backup methods are altered.
- A password is changed following a suspicious event.
- Refresh token reuse occurs or a session appears concurrently in incompatible contexts.
- A user requests recovery or support override.

### Do Not Use a Familiar Device as the Sole Factor

A remember-this-device cookie can be copied alongside a session or stolen by malware. Device fingerprints can also shift after updates or be spoofed. A familiar device is only an auxiliary signal; it does not replace credentials and does not by itself prove the current user owns the account.

### Authentication Factor Changes Require Controls

When adding a new passkey, resetting MFA, or changing a recovery phone number:

1. Re-authenticate using an appropriate already-registered method.
2. Evaluate risk context and event history.
3. Notify via verified contact channels.
4. Enforce a waiting period or restrict sensitive actions where appropriate.
5. Audit the change and allow revocation if the user does not recognize it.

Never allow a weak session to simultaneously replace all authentication methods, silence alerts, and execute high-value transactions.

## 9. False Positives, False Negatives, and Proportionate Responses

**False positives** occur when legitimate requests are flagged as risky. **False negatives** occur when malicious requests are assessed as normal.

| Error | Impact | Mitigation |
|---|---|---|
| False positive | Erroneous lockouts, disruption, loss of user access | Prefer step-up over denial where appropriate; fallbacks and appeals |
| False negative | Attackers bypass controls | Combine independent signals, post-login monitoring, action limits |
| Missing signals | Insufficient data to evaluate | Explicit `unknown` policy and baseline mandatory authentication |
| Stale signals | Misjudgment from outdated data | TTLs, freshness, and current data sources |
| Model drift | Model accuracy degrades over time | Quality monitoring, recalibration, and rollback |

### Tiered Responses

Not every anomalous request warrants locking the account. Options include:

- **Allow:** proceed if all authentication and policy requirements pass.
- **Observe:** permit while heightening monitoring with minimal data.
- **Rate limit:** throttle login attempts or repeated operations.
- **Step-up:** require passkey/MFA or re-authentication.
- **Restrict:** block specific sensitive actions.
- **Hold/manual review:** pause the transaction or route to an authorized reviewer.
- **Deny/revoke:** reject and revoke sessions when evidence is sufficiently strong.

Responses must be proportionate to risk and impact. Blocked requests should have a legitimate recovery path, while user-facing error messages should not reveal detailed detection logic to attackers.

## 10. How Attackers Evade Risk Signals

Risk signals observe what clients and environments present. Attackers can alter easily manipulated traits:

- Using VPNs/proxies or compromised devices to change IP addresses.
- Copying cookies or tokens to replay sessions.
- Spoofing user-agents and selected browser properties.
- Throttling automation speeds to mimic human pacing.
- Leveraging residential proxies or distributed infrastructure.
- Compromising a familiar device or stealing trusted-device cookies.
- Poisoning data sources/integrations to inject false signals.

Therefore, never build policy on a single attribute such as country, ASN, browser fingerprint, or typing cadence. Combine signals from independent sources, protect credentials, apply rate limits, and enforce strong step-up for sensitive actions.

### Post-Login Signals

Risk evaluation does not end once the user successfully logs in. Systems can continue detecting:

- Device or network changes mid-session.
- Requests accessing data far outside typical roles.
- Addition of new credentials or tokens.
- Bulk export behavior.
- Refresh token reuse.
- Concurrent sessions across implausible contexts.

When post-login risk arises, the system can trigger step-up, constrain the session, or revoke access. Avoid drawing conclusions from a single IP shift alone.

## 11. Privacy and Fairness

Risk engines may process personal or sensitive data such as approximate location, activity history, device details, and usage patterns. This requires clear purpose, collection limits, and access controls.

### Data Principles

- Collect only the minimum signals necessary to protect accounts.
- Define retention periods and delete data once no longer needed.
- Never retain raw fingerprints, precise coordinates, or granular behavioral logs without justification.
- Separate essential audit data from raw user-identifying telemetry.
- Restrict which personnel and services can access risk profiles.
- Protect data in transit, at rest, and when shared with vendors.
- Disclose data categories and processing purposes transparently per applicable policy.

### Avoiding Bias

Models can unfairly penalize users who:

- Regularly use VPNs for personal safety or corporate policy.
- Use mobile networks with frequently rotating IPs.
- Rely on assistive technologies or older devices.
- Work shifts or across different timezones.
- Travel frequently or live in regions with poor geolocation accuracy.

Measure false-positive and step-up/denial rates across relevant device/network conditions and user groups within legal boundaries. When disparities appear, investigate root causes and provide fair fallbacks. Never infer sensitive personal attributes from location or behavior to enforce discriminatory policies.

## 12. Risk Engine Architecture and Signal Sources

A conceptual architecture may consist of:

~~~mermaid
flowchart LR
    REQ["Authentication request"] --> COL["Signal collector"]
    NET["Network / IP intelligence"] --> COL
    DEV["Device / client context"] --> COL
    ACC["Account / credential events"] --> COL
    BEH["Behavior / session events"] --> COL
    COL --> NORM["Normalize, provenance, freshness"]
    NORM --> RISK["Policy / risk engine"]
    RISK --> DEC["Decision + reason codes"]
    DEC --> AUTH["Authentication service"]
    AUTH --> AUD["Audit / monitoring"]
~~~

### Separating Collectors from the Policy Engine

Signal collectors gather and normalize data. The policy engine evaluates normalized inputs against rules and policy versions. Separating these two layers enables swapping signal sources without rewriting login flows and allows testing policies independently.

### Signal Normalization

Each signal may carry metadata:

| Field | Meaning |
|---|---|
| `signal_type` | Signal category, e.g., `network.reputation` |
| `value` | Normalized or categorized value |
| `source` | Producing source |
| `observed_at` | Observation timestamp |
| `expires_at` / `ttl` | Expiration timestamp or validity window |
| `confidence` | Confidence level supplied by source/evaluator |
| `integrity` | Integrity verification status |
| `reason_code` | Controlled explanation code |

Not every field must be stored for every signal type. Schemas must restrict personal data and never place secrets, cookies, access tokens, or raw credentials into risk events.

## 13. Example Risk Evaluation Policy

**Context:** An employee logs into a data management system. Policy requires phishing-resistant MFA for all accounts with data-export privileges.

### Illustrative Rules

| Condition | Response |
|---|---|
| Multiple wrong passwords from the same source | Rate limit and monitor for credential stuffing |
| New device, yet valid passkey with UV satisfied | Continue if device policy permits; register the new device |
| New device combined with recent MFA change | Step-up with previously registered factor or manual review |
| Impossible travel signal yet low-confidence IP geolocation | Do not deny automatically; inspect other signals |
| Confirmed refresh token reuse | Revoke token family and evaluate related sessions |
| Large data export request | Require freshness/step-up and check data permissions |

### Pseudocode

~~~typescript
async function evaluateAuthenticationContext(request, account) {
  const signals = await collectSignals(request, account);
  const usableSignals = signals.filter((signal) =>
    signal.integrity === "verified" &&
    !isExpired(signal, serverNow())
  );

  const assessment = riskPolicy.evaluate({
    accountState: account.securityState,
    signals: usableSignals,
    unknownSignalTypes: findUnavailableSignals(signals),
    policyVersion: CURRENT_POLICY_VERSION,
  });

  if (assessment.confirmedCompromise) {
    return { action: "deny_and_revoke", reasons: assessment.reasonCodes };
  }
  if (assessment.requiresStepUp) {
    return { action: "step_up", methods: assessment.allowedMethods };
  }
  if (assessment.requiresRestriction) {
    return { action: "restrict", limits: assessment.limits };
  }
  return { action: "continue", reasons: assessment.reasonCodes };
}
~~~

This is illustrative pseudocode. `collectSignals` must verify sources and reject arbitrary headers; `riskPolicy` must be calibrated, tested, and versioned. Never filter out all `unknown` signals and assume low risk; policy must explicitly account for missing data and mandatory assurance requirements.

### After Successful Authentication

The system can record credential outcomes, method, authentication level, device, and risk decision context into session metadata. Store only necessary data; never store biometric templates or authentication secrets. Subsequent decisions must rely on bounded, up-to-date data rather than treating stale risk assessments as permanent guarantees.

## 14. Practical Scenario: Logging In from a New Device

**Context:** An employee normally accesses the system from a company laptop. Today they log in from a personal laptop while traveling on business. The IP belongs to a mobile carrier, and inferred location differs from their usual city.

### Evaluation

1. Unusual IP and location are signals, but carry limited confidence.
2. The new device is a signal to examine, not proof of account compromise.
3. The account has no recent password reset or MFA change history.
4. The user holds a registered passkey and authenticates with user verification.
5. The current action is only viewing the dashboard, not exporting data.

Under an appropriate policy, the system can allow access after verifying the passkey, flag the new device, and heighten session monitoring. When the user later requests a data export, the system can require step-up/fresh authentication and run separate authorization checks.

### Alternate Scenario: Indicators of Account Takeover

If the same request coincides with multiple failed password attempts, a recently altered recovery method, and an immediate request to create an API key, risk rises sharply. The system can temporarily block key creation, require authentication with a previously registered credential, notify the account owner, and escalate to review if corroborating evidence appears.

### Lessons

- An unfamiliar IP does not automatically indicate an attack.
- A valid passkey mitigates certain phishing risks yet does not resolve all account risks.
- Recovery/MFA changes must be treated as high-severity security events.
- Sensitive operations require dedicated authorization and freshness checks.

## 15. Testing Risk Signals

Test in authorized environments using synthetic accounts and simulated data:

| Case | Expected Result |
|---|---|
| New IP yet valid credentials | Not automatically treated as fraud |
| Broken or stale IP reputation feed | Marked `unknown`/`stale` and fallback applied |
| Client sends `trusted=true` header | Not treated as a trusted signal |
| Forwarded IP from proxy outside trust chain | Ignored or flagged unverified |
| Device fingerprint shifts after browser update | Account is not automatically locked |
| High-rate repeated failed attempts | Rate limit/challenge enforced per policy |
| Low-confidence location signal | Not used as the sole basis for denial |
| Conflicting device and network signals | Conflicting-signals resolution rules applied |
| Missing data | Neither defaulted to low risk nor automatically high risk |
| MFA changed followed by API key creation | Step-up or restriction per policy |
| Refresh token reuse | Token family revoked and audited |
| Model updated | Versioned, regression-tested, and rollback-ready |
| Legitimate user wrongly prompted for step-up | Fallback and support workflow available |
| Cohort experiencing elevated false positives | Detected via metrics and investigated for bias |
| Risk engine timeout | Safe fallback applied without bypassing mandatory authentication |
| Post-login request exhibits anomalous behavior | Session/action re-evaluated per policy |

### Operational Metrics

- Step-up, denial, and manual review rates by application/signal group.
- False positives and false negatives confirmed via investigation.
- User step-up completion rates and abandonment rates.
- Latency, availability, and freshness of each signal source.
- Percentage of `unknown`/`conflicting` signals.
- Incidents of credential stuffing, session theft, and recovery abuse.
- Outcome disparities across device/network conditions and appropriate user cohorts.
- Frequency and reasons for policy overrides.

Do not optimize solely for block rates or detected attacks. Balance security, user experience, accessibility, and privacy.

## 16. Risk Signal Design Checklist

- [ ] Separate risk evaluation from authentication and authorization.
- [ ] Every signal has documented provenance, freshness, confidence, and limits.
- [ ] Never trust client-asserted headers or device attributes without source verification.
- [ ] Treat IP, VPN, location, and fingerprints as potentially inaccurate or manipulable signals.
- [ ] Handle missing, stale, and conflicting signals explicitly.
- [ ] Do not sum correlated signals as independent evidence.
- [ ] Version risk scores/policies, calibrate thresholds, and record audit reasons.
- [ ] Low risk must never bypass mandatory minimum authentication requirements.
- [ ] Step-up uses methods suited to the attack vector and required assurance level.
- [ ] Step-up outcomes bind to the appropriate subject, session, time, and action.
- [ ] Credential/recovery method changes are evaluated and notified.
- [ ] Action limits, rate limits, revocation, and manual review are available when needed.
- [ ] Safe fallbacks exist when signal sources or the risk engine are unavailable.
- [ ] Data collection is minimized with defined retention, access control, and redaction.
- [ ] Measure false positives/negatives, fairness, and model drift.
- [ ] Test signal evasion, replay, session theft, and concurrent requests.

## Key Takeaways

Risk signals provide context to assess whether an authentication request is anomalous. IP, device, location, behavior, account history, and credential events can all be valuable, yet each carries distinct provenance, freshness, confidence, and manipulability properties.

Combine signals under explainable policies, handle `unknown` states and false positives fairly, and select proportionate responses such as observe, rate limit, step-up, restrict, or deny. Risk signals do not prove identity, do not replace credentials, and do not grant access permissions; authentication and authorization must still be verified independently.
