# False Positives in Risk-Based Authentication

**False positives (FPs)** occur when a risk-based authentication system flags a legitimate user's valid activity as suspicious. For example, a student signs in from a new phone while traveling, yet the system treats the unfamiliar location or device as an account takeover indicator and blocks access. Legitimate users may face repeated MFA prompts, temporary lockouts, denied transactions, or have to contact support.

In **risk-based authentication (RBA)**, the system evaluates signals for a sign-in or action to select an appropriate level of control. The goal is to detect attacks while preserving usability for legitimate users. False positives are a critical error metric because they reduce accessibility, drive up support costs, erode trust, and can incentivize users to circumvent security controls.

Not every additional challenge is a false positive. If policy intentionally requires step-up for a sensitive operation even when the user is legitimate, that can be a correct control decision. Distinguish **incorrect risk predictions** from **deliberate policy requirements for higher assurance**. Accurate classification helps teams improve models, thresholds, and workflows without inadvertently weakening security.

This lesson belongs to **SECURITY_AUTHENTICATION_FUNDAMENTALS**, where learners study credentials, MFA, passkeys, tokens, sessions, trust boundaries, and login abuse prevention. The focus is on understanding false positive errors, measuring impact, tuning thresholds, and designing risk-proportionate responses that are explainable, auditable, and appealable.

## 1. Learning Objectives

After this lesson, learners can:

1. Define false positives in RBA and distinguish them from false negatives, true positives, and true negatives.
2. Distinguish prediction errors from intentional policy-driven step-ups.
3. Read a confusion matrix and compute false positive rate, precision, recall, and related metrics.
4. Explain the impact of base rate when actual attack rates are low.
5. Analyze FP sources from new devices, locations, networks, behavior, missing data, and system changes.
6. Select thresholds and actions tailored to each resource type instead of applying one global threshold.
7. Use challenges, step-up, rate limits, holds, or reviews to reduce the impact of uncertain predictions.
8. Design processes for feedback collection, appeals, labeling, and model calibration.
9. Track FPs across user cohorts, devices, regions, time, and action types to detect disparities.
10. Write test suites verifying that reducing FPs does not raise false negatives past acceptable risk limits.

## 2. What is a false positive in risk-based authentication?

An RBA system collects signals such as device, IP address, approximate location, login history, request velocity, bot indicators, session state, and action sensitivity. From these signals, it estimates risk or selects a policy response.

Examples:
- A user normally logs in from a home laptop, but today uses a new phone.
- A legitimate user connects via a corporate VPN, causing their IP to appear in another country.
- A browser update alters the fingerprint.
- A user travels for work, changing active hours and geographic region.
- Mobile networks rotate IPs continuously.
- The system observes multiple failed logins from a user forgetting their password, then flags the subsequent correct login as suspicious.

If the activity is actually legitimate while the system predicts an attack, that is a false positive under the chosen labels and definitions. Consequences can include:
- Denying legitimate logins or actions.
- Forcing unnecessary MFA/step-up prompts.
- Temporarily locking accounts or devices.
- Generating support tickets and increasing handling time.
- Lowering transaction completion or onboarding rates.
- Conditioning users to blindly approve challenges, enabling MFA fatigue.
- Disproportionately disadvantaging users in certain regions, devices, or network conditions.

### 2.1. Distinguishing the four outcomes

Suppose the system predicts a request is high-risk or requires blocking. Predictions are compared against verified ground-truth labels:

| System prediction | Actually an attack | Actually legitimate |
| --- | --- | --- |
| **High risk / block** | True positive (TP): correctly detected | False positive (FP): false alarm |
| **Low risk / allow** | False negative (FN): missed attack | True negative (TN): correctly recognized legitimate activity |

"Ground truth" labels must come from sufficiently reliable evidence—such as investigations, independent user confirmations, verified chargebacks, or confirmed compromise indicators. Never label every blocked request as an actual attack; doing so trains future models to reinforce existing FPs.

### 2.2. Not every step-up is a false positive

A legitimate sign-in may require step-up because:
- The user is accessing sensitive data.
- Policy requires fresher authentication.
- The session has lower assurance than required.
- The action requires explicit transaction confirmation.
- Regulations mandate additional verification.

If the system knows an action requires high assurance and requests passkey/MFA per policy, that is a correct step-up, not necessarily an FP. An FP occurs when the system or policy misclassifies an activity as anomalous/untrusted relative to defined signals and ground-truth labels.

## 3. Confusion matrix and essential metrics

A confusion matrix clarifies how many cases the system classified rightly and wrongly.

~~~text
                         Actual
                    Attack       Legitimate
Predicted high risk   TP             FP
Predicted low risk    FN             TN
~~~

Common metrics:

\[
\text{FPR} = \frac{FP}{FP + TN}
\]

FPR (false positive rate) is the proportion of legitimate activities misclassified as high risk out of all legitimate activities.

\[
\text{Precision} = \frac{TP}{TP + FP}
\]

Precision tells you what fraction of cases flagged as high risk are genuinely attacks.

\[
\text{Recall / TPR} = \frac{TP}{TP + FN}
\]

Recall (true positive rate) tells you how many of all actual attacks the system detected.

\[
\text{FNR} = \frac{FN}{FN + TP} = 1 - \text{Recall}
\]

FNR is the rate of missed attacks.

No single metric suffices to evaluate RBA. Low FPR can accompany low recall; high recall can create massive FPs. Precision also depends heavily on the actual attack rate (base rate). Also track challenge rate, abandonment rate, support time, step-ups per user, and FN loss.

### 3.1. Base rate example

Suppose there are 100,000 logins:
- 1,000 are actual attacks (1%).
- The system detects 90% of attacks: TP = 900, FN = 100.
- Out of 99,000 legitimate logins, the system wrongly flags 2%: FP = 1,980, TN = 97,020.

Then:

\[
\text{Precision} = \frac{900}{900 + 1980} = 31.25\%
\]

Even with only a 2% FPR and 90% recall, only about 31.25% of high-risk flags are real attacks. The rest are legitimate users. This can create a huge volume of challenges/reviews.

| Outcome | Login count |
| --- | ---: |
| True positive (TP) | 900 |
| False positive (FP) | 1,980 |
| False negative (FN) | 100 |
| True negative (TN) | 97,020 |

Key point: when attacks are rare, even a relatively low FPR can generate many false alarms. Teams must evaluate absolute FP volume and operational impact, not just percentages.

## 4. Sources of false positives

FPs can originate from models, data, policies, or integrations. Identify the root cause before shifting thresholds.

| Signal source | Why it can cause FPs | Example |
| --- | --- | --- |
| **New device** | Users switch phones, reinstall browsers, or clear cookies | Legitimate user treated as an unfamiliar device. |
| **IP and network** | VPNs, NAT, corporate proxies, mobile networks, or reassigned IPs | Many people share an IP or IP geolocation shifts. |
| **Geo-velocity** | Inaccurate IP geolocation or proxied requests | User appears to travel impossibly fast between two countries. |
| **Browser fingerprint** | Browser updates, privacy settings, extensions, or anti-tracking change markers | Familiar device recognized as new. |
| **Behavior** | Users change work schedules, workflows, or accessibility tools | Model flags valid activity as anomalous. |
| **Request velocity** | Syncing, preloading, or app retries | Legitimate batch traffic resembles automation. |
| **Missing/bad data** | Broken telemetry, clock skew, stale IP DB, or delayed events | Risk score increases due to missing context. |
| **Stale model** | User behavior or environment shifts | Model drift after a new app release. |
| **Overly broad policy** | One rule applied across all users/actions | Reading a document treated the same as changing recovery email. |
| **Integration bug** | Risk engine receives wrong user/device/session or stale data | Legitimate user evaluated against another session. |

### 4.1. Unstable signals should not decide alone

IP geolocation, device fingerprints, and approximate locations are useful secondary signals, but should not be treated as conclusive proof of identity or fraud. A "new" IP does not prove an attacker; a "familiar" device does not prove the current operator is the account owner.

Combine multiple independent signals, evaluate each source's confidence, and support an `unknown` state. Never convert missing telemetry into high risk by default if doing so blocks legitimate users; nor convert missing data into low risk by default for sensitive operations.

## 5. Risk thresholds and the FP vs. FN trade-off

The risk engine can return a score or risk band. Policy maps the result to actions such as allow, monitor, step-up, hold, manual review, or deny.

~~~mermaid
flowchart TD
    A["Login / action request"] --> B["Collect sourced signals"]
    B --> C["Evaluate risk + assurance + action"]
    C --> D{"Risk band"}
    D -->|Low| E["Allow per session policy"]
    D -->|Medium| F["Appropriate step-up"]
    D -->|High| G["Hold / review / deny by impact"]
    E --> H["Audit and monitor"]
    F --> H
    G --> H
    H --> I["Feedback and policy calibration"]
~~~

When lowering the high-risk threshold:
- More attacks may be detected (recall increases).
- More legitimate activity is also flagged (FP increases).
- Challenges, support tickets, and abandonment may rise.

When raising the threshold:
- FPs may drop.
- Some attacks may slip through (FN increases).
- Fraud or account takeover losses may rise.

Do not pick thresholds solely to "reduce ticket count". Balance expected loss:

\[
\text{Expected loss} =
C_{FP}\times FP + C_{FN}\times FN + C_{friction}\times \text{friction}
\]

Where FP cost can include lost valid transactions, support load, churn, and fairness impacts; FN cost can include account takeover, data exposure, and financial loss. Friction cost must be measured separately because even a policy-valid challenge degrades user experience.

### 5.1. Thresholds should depend on the action

A threshold suitable for viewing content does not necessarily fit changing a recovery email or granting admin privileges. Design policies per action/resource:

- **Low risk:** allow with monitoring when session and authorization are valid.
- **Medium risk:** require step-up with an enrolled method.
- **High risk:** hold transaction, require additional verification, or route to review.
- **Very high risk / compromise evidence:** deny, revoke sessions/credentials per incident policy, and escalate to incident response.

Responses must be proportional. A single unfamiliar IP should not automatically lock the entire account; you can require a passkey or extra checks. Yet with evidence of stolen credentials, do not merely prompt a weak challenge and let the request through.

## 6. Designing tiered responses to reduce FP impact

A system with only binary "allow" or "block" choices inflicts high damage when predictions are uncertain. Use tiered responses:

| Response | When appropriate | What to ensure |
| --- | --- | --- |
| **Allow + monitor** | Low risk and valid session/authorization | Auditing and downstream anomaly detection. |
| **Step-up** | Moderate suspicion or policy requires freshness/assurance | Use enrolled authenticators; never auto-downgrade. |
| **Rate limit** | Unusual velocity without enough takeover evidence | Limit by account/device/network; avoid mass-locking users behind shared NAT. |
| **Hold / delay** | Action can be delayed for verification | Clear status display and defined SLA. |
| **Manual review** | Conflicting signals or major impact | Reviewer guidelines, audit trail, and appeal process. |
| **Deny / revoke** | Strong evidence or mandatory policy | Safe notification, recovery, and incident response. |

Step-up also carries a cost and can become an FP burden if triggered too often. Measure challenge rates by cohort, re-authentication frequency, and challenge failures caused by usability issues rather than fraud.

### 6.1. Avoid creating MFA fatigue

If every minor signal triggers a push approval, users get conditioned to tap "Approve" to move on. This weakens protection and can be exploited by attackers.

- Cap challenge counts within a time window.
- Clearly display action, device, and context.
- Use number matching or transaction binding where appropriate.
- Do not send infinite repeated prompts.
- Allow users to deny and report unfamiliar requests.
- Never treat an approval tap on an ambiguous prompt as sufficient evidence for a sensitive transaction.

## 7. Analyzing FPs by cohort and fairness

A low average FPR can mask user groups experiencing severe impact. For instance, users on mobile networks, VPNs, low-cost devices, accessibility tools, or high-privacy browsers may be flagged disproportionately.

Monitor, within legal and privacy boundaries:
- Device types and OS/browser versions.
- Network types (mobile, corporate VPN, residential) at appropriate aggregate levels.
- Region or country only if genuinely needed and justified.
- Action categories and sensitivity levels.
- Rates of challenges, blocks, appeals, and overturns.
- Completion rates of alternative authentication methods.
- False positive rate disparities across permissible evaluation cohorts.

Never infer sensitive user attributes to form cohorts without clear legal basis and purpose. Never use location, language, or device type as proxies for sensitive attributes without impact assessment. Fairness analysis must protect data, minimize identifiers, and enforce access control.

### 7.1. Checking bias in thresholds

If a cohort exhibits a significantly higher FPR:
1. Inspect data quality and coverage.
2. Identify which signals contribute most to decisions.
3. Check for inappropriate proxies or rules.
4. Compare effectiveness by action and loss severity.
5. Check the cohort's access to authenticators and fallbacks.
6. Test policy adjustments in a controlled evaluation environment.
7. Re-measure both FP and FN before rollout.

Never resolve disparities simply by disabling all controls for an affected group. Find the root cause and pick controls offering equal protection with less friction.

## 8. Proper labeling: how do we know it was a false positive?

FP measurement depends on ground truth. A challenged request that succeeds is not automatically an FP: a legitimate user may have passed the challenge, or an attacker may have compromised the second factor too. A blocked request with no appeal is not automatically an attack either.

Labeling sources can include:
- User confirming activity via an independently verified channel.
- Account takeover investigation findings.
- Verified fraud reports.
- Evidence of compromised or revoked credentials/devices.
- Reviewed support and appeal outcomes.
- Confirmed chargeback or loss data, where applicable.

Use multi-state labels rather than forcing binary labels:
- Confirmed attack.
- Confirmed legitimate.
- Inconclusive/unknown.
- Policy-required challenge.
- User abandoned/no evidence.

Never use "no fraud observed" as a `legitimate` label without sufficient evidence. Avoid using the risk engine's own outputs as ground truth for new models, as that creates a feedback loop.

### 8.1. Appeals and overturns

When a user is wrongly blocked:
- Provide a safe, discoverable support channel.
- Verify the requester using appropriate methods; never ask them to send passwords/OTPs.
- Record decision ID, policy/model version, timestamp, and high-level reason.
- Let reviewers inspect necessary signals under least privilege.
- Record the overturn outcome and rationale.
- Update labels once evidence is verified; never retrain models automatically from a single appeal.
- Guide the user on restoring access without exposing details that help attackers evade detection.

Do not expose full risk scores or internal rules in denial messages. Explain enough for the user to resolve the issue while protecting anti-fraud signals.

## 9. Model calibration and validation

A risk score is only useful when validated on representative data aligned with its intended use. Before changing thresholds:
- Split train, validation, and test sets chronologically or by account/session to avoid leakage.
- Evaluate on recent traffic and rare scenarios.
- Check calibration: does the score align with observed risk frequencies?
- Measure precision/recall/FPR by threshold and action.
- Evaluate across cohorts and device types.
- Check for drift after app, browser, vendor, or threat-landscape changes.
- Run shadow evaluations or canaries before broad rollout.
- Maintain rollback capability and designated threshold/policy approvers.

### 9.1. ROC and Precision-Recall

An ROC curve plots TPR against FPR across thresholds. A Precision-Recall curve plots precision against recall. When the base rate is low, PR curves usually clarify the impact of false alarms on generated alerts better. Do not rely solely on AUC; choose operating points matching the FP/FN costs of each action.

~~~text
for threshold in candidate_thresholds:
    predictions = score >= threshold
    calculate TP, FP, TN, FN
    calculate FPR, precision, recall
    calculate challenge_rate and user_friction
    calculate expected_security_loss
    compare results by action and cohort
select threshold under approved risk constraints
validate on holdout and recent traffic
~~~

Never optimize thresholds on the exact same dataset used to report final metrics. Document data timeframes, attack/legitimate definitions, `unknown` handling, and model versions.

### 9.2. Rule-based vs. model-based RBA

FPs can stem from rigid rules or machine learning models:
- Rules like "new IP country = block" are easy to understand but can cause massive FPs.
- Models combining multiple signals can be more flexible, yet harder to explain and prone to learning unwanted proxies.
- Hybrid policies can use models for risk ranking, then enforce mandatory rules and per-resource actions.

Do not assume a complex model is always better. A simple, transparent rule with good fallbacks can suit sensitive actions better. Whichever method is used, enforce versioning, auditing, validation, and monitoring.

## 10. Pseudocode for risk-based decisions

Illustrative example separating risk scoring from action policy:

~~~text
evaluateRequest(request, session, account):
    context = collectTrustedSignals(request, session, account)
    risk = riskEngine.score(context)
    actionPolicy = policyFor(request.action, request.resource)

    if account.isDisabled or session.isRevoked:
        return DENY

    if actionPolicy.requiresFreshAuthentication:
        if not authenticationIsFresh(session, actionPolicy):
            return STEP_UP

    if context.hasConfirmedCompromise:
        recordSecurityEvent(context, risk)
        return DENY_AND_START_INCIDENT

    if risk >= actionPolicy.highRiskThreshold:
        if actionPolicy.supportsReview:
            return HOLD_FOR_REVIEW
        return STEP_UP_OR_DENY(actionPolicy)

    if risk >= actionPolicy.mediumRiskThreshold:
        return STEP_UP_WITH_ALLOWED_AUTHENTICATOR

    return ALLOW_AND_MONITOR
~~~

In real implementations, never let risk scores replace authorization. Even after passing RBA, the API must still verify permissions, tenant, scope, account status, and business rules. If signals are missing or fail, apply an explicit `unknown` policy; never default all telemetry errors to low risk or high risk.

### 10.1. Logging decisions for investigation

A decision record can include:
- Decision ID and correlation ID.
- Protected account/session reference.
- Action/resource and timestamp.
- Risk score/band and model version.
- Policy version, threshold, and chosen action.
- Necessary signal/rule reason codes.
- Subsequent step-up, review, appeal, or incident outcome.

Do not store raw sensitive data or full fingerprints unless necessary. Never log passwords, OTPs, cookies, access tokens, refresh tokens, or private keys. Restrict who can view detailed reason codes, as those details can help attackers tune evasion.

## 11. Practice exercise: reducing false positives for StudyHub

**Context:** StudyHub has students and instructors signing in from web and mobile. The current risk engine flags high risk whenever the IP country changes, the device is new, or many requests arrive in a short span. Traveling users and mobile network users frequently get challenged; some accounts are temporarily locked despite no signs of compromise. Instructor accounts can edit grades, and admin accounts can assign roles.

### 11.1. Data analysis

Collect an independently labeled evaluation set:
- Confirmed legitimate logins.
- Confirmed takeover incidents.
- Inconclusive or insufficient-evidence cases.
- Challenge/block decisions and subsequent outcomes.
- Action, device, network, and policy/model version.

Compute the confusion matrix, FPR, precision, recall, and challenge rate. Break down by action, platform, and device category. Do not treat every MFA pass as an attack or every unappealed block as legitimate.

### 11.2. Designing policy changes

Proposals:
1. Do not block solely on a single unstable IP or geo-velocity signal.
2. Combine device, session, behavior, and action sensitivity.
3. For medium risk, prompt passkey/MFA step-up instead of locking immediately.
4. For changing recovery email or granting roles, enforce freshness and assurance regardless of a low risk score.
5. For strong compromise evidence, revoke/deny and trigger incident response.
6. Establish a review/appeal workflow for conflicting signals.
7. Measure FPR, FN, challenge completion, support load, and fraud loss in shadow/canary.
8. Monitor impacts across mobile networks, VPNs, browser privacy modes, and assistive devices.

### 11.3. Acceptance test suite

| Case | Expected outcome |
| --- | --- |
| Legitimate user logs in from new device | Can step-up per policy; never auto-lock solely for a new device. |
| Legitimate user on corporate VPN | Unfamiliar IP is secondary; combine additional evidence before denying. |
| Inaccurate IP geolocation or stale database | Signal marked uncertain; not treated as compromise evidence. |
| Mobile user rotating IPs continuously | No mass FPs or account lockouts from IP churn alone. |
| Browser update changes fingerprint | Re-evaluate across multiple signals; step-up path available. |
| Legitimate background requests create burst | Distinguish app patterns from attack automation. |
| Confirmed credential compromise | Deny/revoke per incident policy even if other signals look familiar. |
| Action changes recovery email | Enforce freshness/assurance policy independently of low risk score. |
| Risk score near threshold | Decision stays stable per policy without erratic flipping between allow/block. |
| Missing telemetry or provider outage | Apply `unknown` state and defined fallback; never auto-fail-open on sensitive actions. |
| User appeals block decision | Decision ID, verification workflow, and audited overturn available. |
| One cohort shows unusually high FPR | Alert, root-cause analysis, and validation before altering thresholds. |
| New threshold lowers FP | Concurrently verify FN, fraud loss, and friction on holdout/canary. |
| Attacker mimics familiar device | Never rely solely on fingerprints; check credential, session, and behavior. |
| Decision retried | Idempotency/auditing prevents duplicate locks or out-of-policy challenges. |
| Reviewer updates label | Record actor, rationale, evidence, and model/policy version. |
| User lacks primary authenticator | Use only approved fallback; never silently downgrade assurance. |

### 11.4. Self-evaluation questions

1. How do false positives and false negatives differ?
2. Why is a step-up not necessarily a false positive?
3. What different things do FPR and precision measure?
4. Why can a low base rate yield low precision despite a small FPR?
5. How can VPNs, mobile networks, and browser updates cause FPs?
6. Why should you not block solely based on a single IP signal?
7. When should you step-up, hold, review, or deny?
8. How should ground truth be labeled to prevent feedback loops?
9. Why measure FPs by cohort and action type?
10. How do you reduce FPs without raising FNs beyond acceptable risk limits?

**Completion criteria:** Learners can read a confusion matrix, calculate and interpret FPR/precision/recall, diagnose FP root causes, design tiered action policies, describe appeal/labeling workflows, and demonstrate via testing that threshold changes do not degrade protection past limits.

## 12. Operations, monitoring, and continuous improvement

Metrics to track:
- FPR and absolute FP count by action, platform, region, and time.
- Precision/recall and confirmed incident rate.
- Challenge rate, challenge success/failure, and challenges per user.
- Rates of deny, hold, manual review, and appeal.
- Appeal overturn rate.
- Support handling time and operational cost.
- Abandonment rate or disrupted valid transactions.
- Fraud loss tied to FNs.
- Metric disparities across permissible device/network cohorts.
- Missing signal rate, provider errors, and model drift.

Set alert thresholds for FP spikes, a cohort receiving unusually high challenges, rising appeal overturn rates, or score shifts after releases. Monitor both technical metrics and business outcomes; lowering FPR while sharply increasing fraud loss is not an improvement.

Every change to models, thresholds, rules, or risk providers requires:
1. An owner and rationale.
2. Evaluation on holdout data with reliable labels.
3. Analysis of FP/FN, cohort impact, and friction cost.
4. Shadow/canary execution where appropriate.
5. Rollback, auditing, and versioning.
6. Post-deployment review on live traffic.

Never use data generated from past decisions as ground truth without verification. If the old system blocked legitimate users, observed data lacks their post-login behavior; this selection bias must be accounted for when training or evaluating new models.

## 13. Further reading

- **NIST SP 800-63B — Authentication and Authenticator Management**: session management, re-authentication, and risk-based authentication controls; check current edition.
- **NIST AI Risk Management Framework (AI RMF)**: risk governance, measurement, monitoring, and managing model-based systems.
- **NIST SP 800-30**: information system risk assessment and control selection.
- **OWASP Automated Threats to Web Applications**: taxonomy and mitigation of automation abuse.
- **OWASP Authentication Cheat Sheet**: login controls, lockouts, re-authentication, and messaging.
- **OWASP ASVS**: testing criteria for authentication, sessions, and access control.
- **Organizational statistical/ML model evaluation guides**: calibration, ROC/PR, drift, data quality, and fairness for authorized purposes.

In real deployments, clearly define attack/legitimate criteria, FP/FN costs, base rates, protected actions, and user support capabilities. **Reducing false positives does not mean arbitrarily relaxing security; it means making signals, thresholds, and responses more accurate so legitimate users face minimal obstruction while attacks are still detected and handled proportionally.**
