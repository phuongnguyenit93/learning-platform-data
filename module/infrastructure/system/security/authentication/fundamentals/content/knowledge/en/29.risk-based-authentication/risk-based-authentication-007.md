# Behavior Anomaly

A **behavior anomaly** is an authentication or session usage activity whose characteristics differ significantly from observed legitimate behavior of a user, device, client, or workload. Examples include signing in at a rare hour, trying many passwords across multiple accounts, rapidly switching devices, refreshing tokens at an unusual cadence, or bulk-accessing resources the subject rarely touches.

Anomaly detection helps systems identify indicators potentially tied to credential stuffing, account takeover, session hijacking, MFA fatigue, bots, or token abuse. However, **an anomaly does not equate to an attack**. Users may travel for work, switch devices, work night shifts, or start a new role. Systems must combine behavioral signals with authentication evidence, account state, device/network context, and action sensitivity before deciding.

This lesson belongs to the **Risk-based authentication** chapter of **SECURITY_AUTHENTICATION_FUNDAMENTALS**. Learners will learn how to choose appropriate behavioral signals, build baselines, apply rule/statistical/ML detection, evaluate risk and false positives, handle data drift/evasion, protect privacy, and connect detection results to step-up, rate limiting, review, or session revocation.

## 1. What is a behavior anomaly?

Behavior is considered anomalous when it deviates from a meaningful reference model in a specific context. The reference model may be the subject's own history, a peer group with similar roles, characteristics of a client type, or a fixed organizational policy.

Examples:

- An account that normally signs in from a managed laptop during business hours suddenly shows multiple failed logins across many ASNs and countries.
- A session that previously only read profiles begins changing the recovery email, adding a new passkey, and creating an API key within minutes.
- A workload that normally calls an endpoint every 10 minutes suddenly sends thousands of requests in a short window.
- A user successfully signs in with a passkey, yet immediately afterward a refresh token is used from a different device.
- Multiple distinct accounts are probed with the same password or identical user-agent string from a cluster of IPs.

These signs may indicate an attack, or they may stem from legitimate changes, application bugs, automation, or misconfiguration. The detection system should output **signals and confidence levels**, while the policy engine decides how to respond.

### 1.1. Distinguishing anomaly, risk, and compromise

| Concept | Meaning | Example |
| --- | --- | --- |
| **Anomaly** | Observation differing from baseline or expected rules. | User signs in at an unprecedented hour. |
| **Risk signal** | Data that increases or decreases risk assessment. | IP belongs to a high-risk proxy; token reuse detected. |
| **Risk score/level** | Aggregated signal output under a model/policy. | Request classified as medium or high risk. |
| **Compromise** | Sufficiently strong evidence that an account, credential, or session was taken over. | Account owner confirms they did not make a transaction; stolen token used illicitly. |
| **Security decision** | Action chosen by policy based on risk and protection requirements. | Step-up, restrict, deny, revoke, or review. |

A single anomaly does not prove account compromise. Conversely, a sophisticated attack can mimic normal behavior and produce no obvious anomaly. Never use an anomaly score as a forensic conclusion or as the sole basis to discipline a user.

### 1.2. Behavior anomaly is not an authentication factor

Typing cadence, mouse movement speed, location, IP, login hour, or device fingerprints are analytical signals. They do not automatically become knowledge, possession, or inherence factors.

Behavioral biometrics may be used in specialized products, but require separate evaluation for accuracy, spoofability, privacy, consent, and applicable standards. Never assume "keystroke cadence matches past sessions" proves identity like a passkey or security key.

## 2. Behavioral signal sources in authentication

Signals must attach to a concrete subject and event: account, authenticator, device, session, client, tenant, request, and timestamp. Collect only data with a clear security purpose.

### 2.1. Login behavior

Commonly used signals:

- Count of successful/failed logins within a time window.
- Failure ratio preceding a successful login.
- Username/password attempt frequency and distribution across accounts.
- Sign-in timing compared to legitimate history.
- Number of IPs, ASNs, devices, or user-agents observed recently.
- Frequency of password resets, MFA challenges, passkey enrollments, and recovery.
- Elapsed time between sign-in, step-up, and sensitive actions.

For example, 30 failures on one account could be a user who forgot their password; the same source trying one password across 500 accounts could be credential stuffing or password spraying. Distribution context matters more than an isolated number.

### 2.2. Session and token behavior

After sign-in, signals may include:

- Session used across incompatible contexts within a short span.
- Refresh token rotation triggering reuse or unexpected branching.
- Access token used for unusual audiences/resources.
- A session transitioning from reads to credential or privilege modifications.
- Cookie/session identifier appearing concurrently across multiple devices without explanation.
- Refresh count, intervals between refreshes, and unusual retry patterns.
- Session continuing activity after account disablement or credential revocation.

Anomalous behavior must be distinguished from valid client designs. Multiple browser tabs, mobile background refreshes, retries after timeouts, or multiple services sharing a token can create overlapping request patterns. Understand the architecture before drawing conclusions.

### 2.3. Account and authenticator modification behavior

A sequence of events can be far more revealing than individual events:

1. Sign-in from a new device.
2. Request to reset password or MFA.
3. Adding a new recovery email/phone.
4. Enrolling a new passkey or authenticator.
5. Revoking old methods.
6. Creating tokens/API keys or adding permissions.
7. Downloading sensitive data.

This can indicate post-session-hijack account takeover. Systems should analyze event sequences and order, applying delays, notifications, or step-up for high-consequence modifications.

### 2.4. Workload and client behavior

For machine-to-machine authentication, baselines can be built per client identity, workload, environment, and API route:

- Request rate and burst size.
- Endpoints/methods invoked.
- Tenants/resources accessed.
- Response code distribution.
- Active hours, batch schedules, and refresh cycles.
- Credential rotation and approved network sources.
- Sudden changes in scope usage or data volume.

Do not lump all workloads into one baseline. A nightly export job and a real-time interactive API have different behaviors; comparing them creates noisy false alerts.

## 3. Building behavioral baselines

A baseline models legitimate activity used as a reference point. Baselines must reflect the right subject and workload, have expiration bounds, update under controlled conditions, and resist easy poisoning by attackers.

### 3.1. Multi-level baselines

| Baseline level | Reference data | Strengths | Limitations |
| --- | --- | --- | --- |
| **Per-user** | History of a single account. | Detects user-specific deviations. | New users lack history; history can be poisoned. |
| **Per-device** | Behavior of a device/workstation. | Detects session usage on unfamiliar devices. | Shared devices or resets can confuse signals. |
| **Per-role/peer group** | Users sharing a role, job function, or tenant. | Provides data for new users and task-based comparison. | Heterogeneous groups produce noisy baselines. |
| **Per-client/workload** | Integration or service identity. | Suits machine-to-machine and batch schedules. | Requires accurate inventory and ownership. |
| **Global/system** | System-wide attack patterns and limits. | Spots distributed campaigns. | Easily overlooks tenant and role differences. |

In practice, levels are often combined. For example, a login may be compared against user history, current device, employees in the same role, and global password-spraying signals.

### 3.2. Time windows and seasonality

Behavior varies by day of week, season, academic term, deployment cycle, or work shifts. A baseline with too short a window overreacts; one with too long a window is slow to notice a compromised account.

You can maintain:
- Short windows to detect bursts and immediate sequences.
- Medium windows to capture trends over days/weeks.
- Longer windows to understand seasonality and rare operations.

Never use future data or post-incident data to build a baseline for historical evaluation. During investigations, preserve the baseline/model version and observation timestamps.

### 3.3. Cold start and new users

New users, new accounts, new devices, or new workloads lack sufficient history. Do not treat them as high risk solely for lacking a baseline, nor assume they are automatically safe.

Options include:
- Baseline policy by role, tenant, and account type.
- Evidence from authoritative identity sources.
- Device posture and enrolled authentication methods.
- Initial privilege/rate limits.
- Step-up for sensitive actions during initial onboarding.
- Peer group baselines when groups are sufficiently homogeneous.

Missing history must be represented as `unknown` or `insufficient history`, never converted to `normal`.

### 3.4. Do not let baselines learn every new activity unconditionally

If all new activity automatically becomes normal behavior, attackers can gradually poison the baseline. For example, an attacker compromises an account and slowly ramps up data access, adds devices, and alters history so the system adapts to the intrusion.

Controls:
- Exclude or down-weight events flagged as risky.
- Update baselines only after sufficient time and trustworthy signals.
- Retain prior baseline/model versions for comparison and rollback.
- Separate analyst feedback from automated learning data.
- Review sudden baseline shifts on privileged accounts and critical workloads.

## 4. Anomaly detection methods

No single algorithm fits every type of behavior. Start with simple, explainable approaches; adopt complex models only when data, operational capacity, and clear benefits justify them.

### 4.1. Rule-based detection

Rules evaluate explicit conditions, such as:
- Multiple failed logins within a short timeframe.
- One IP trying one password across many accounts.
- A session adding a new authenticator and immediately changing the recovery method.
- A consumed refresh token being reused.
- A workload calling an administrative endpoint outside its allowlist.

Pros: easy to explain, test, and execute quickly. Cons: rigid rules easily cause false positives and can be evaded by slowing down or distributing sources.

Rules should have scope, thresholds, time windows, time-bounded exceptions, owners, and versions. Never create permanent allowlists merely to silence alerts without review.

### 4.2. Statistical detection

Statistical methods compare a value against historical or peer distributions, such as:
- Z-scores for failed login counts when data approximates a normal distribution.
- Median and median absolute deviation (MAD) when data is skewed or has outliers.
- Percentiles for request rates or data volume.
- Frequency and inter-arrival times between events.
- Entropy or count of distinct accounts/ASNs/devices in a window.

For instance, if an account normally logs in 1–3 times per day, 80 logins in 10 minutes warrants inspection. Yet for a service account, 80 logins may be normal. Choose baselines matching the subject type.

### 4.3. Sequence and graph analysis

An individual event may look normal while a sequence is anomalous. Sequence analysis examines order, timing, and relationships across events. Graph analysis finds clusters of accounts, IPs, devices, tokens, or clients with notable connections.

Examples:
- Multiple accounts sharing a single new device fingerprint.
- One IP probing many usernames, then successfully logging into a few accounts.
- One token used across distinct clients/sessions.
- A new account linking to many tenants within a short span.

Graph/sequence analysis requires accurate entity resolution. If NAT, proxies, or shared devices are conflated incorrectly, the system creates spurious links.

### 4.4. Machine learning

Model categories may include:

- **Unsupervised:** finds outliers or clusters deviating from learned distributions when attack labels are scarce.
- **Supervised:** learns from events labeled legitimate or malicious.
- **Semi-supervised:** learns primarily from presumed-normal data, then flags deviations.
- **Sequence models:** learn event sequences and inter-event timing.
- **Graph models:** detect anomalous relationships among accounts, devices, IPs, tokens, and clients.

ML does not create ground truth. Incident labels may be missing, biased, or delayed; training data may contain undetected attacker activity; complex models can be hard to explain and operate. Use ML as one risk signal source with versioning, validation, and monitoring—never let a model grant permissions on its own.

### 4.5. Hybrid detection

A practical architecture can combine:
- Mandatory rules for deterministic conditions, such as revoked credentials or wrong token audience.
- Statistical/ML scores to surface unknown patterns.
- A policy engine deciding based on action/resource sensitivity.
- Human review for ambiguous yet high-impact cases.

Mandatory failures like invalid signatures, untrusted issuers, locked accounts, or revoked credentials must never be offset by a low behavior score.

## 5. From anomaly to authentication decision

The anomaly detector should return features, reason codes, scores, or confidence levels along with timestamps and data sources. The policy engine decides the action based on the complete context.

### 5.1. Applicable responses

| Response | When appropriate | Example |
| --- | --- | --- |
| **Allow** | Low or explained anomaly; all mandatory checks pass. | User changes IP due to switching to a mobile network. |
| **Monitor** | Minor indicators warranting observation. | Login at an unusual hour using a valid passkey and familiar device. |
| **Rate limit / throttle** | Attempt rate or count exceeds reasonable bounds. | Multiple password failures from one source. |
| **Step-up** | Additional evidence needed before a sensitive action. | New device attempting to change recovery method. |
| **Limit scope** | Partial low-risk access can be permitted. | Read-only access while temporarily blocking exports or account edits. |
| **Deny** | Mandatory condition fails or risk exceeds threshold. | Revoked token, disabled account, invalid credential. |
| **Revoke / contain** | Strong evidence of session/credential compromise. | Refresh token reuse per policy or confirmed stolen session. |
| **Human review** | Conflicting signals with high consequences. | Granting admin privileges or modifying tenant IdP. |

Not every alert needs an MFA prompt. If a request has a bad signature or the account is suspended, step-up cannot fix that condition. If there is only an ambiguous anomaly, step-up with a suitable authenticator helps distinguish legitimate users from attackers.

### 5.2. Never let scores override mandatory policy

A low risk score cannot make an invalid token signature valid. A compliant device cannot grant access to another tenant. A successful step-up does not add roles or skip approvals.

Clearly separate:
- **Hard deny conditions:** invalid token/credential, wrong issuer/audience, disabled account, revoked status.
- **Risk conditions:** anomalous behavior, new context, stale/missing device posture.
- **Required assurance:** mandatory authentication strength for the action.
- **Authorization:** permissions of the subject/client on the specific resource.
- **Workflow approval:** separate sign-off if required by the action.

### 5.3. Bind decisions to specific requests

Risk results should bind to subject, session, device, tenant, action/resource, timestamp, model/policy version, and expiration. Do not create a long-lived "low-risk flag" on an account exempting future requests from evaluation.

If the action or resource changes after step-up, re-evaluate or require fresh confirmation. For sensitive operations, re-check state immediately prior to commit to avoid race conditions between evaluation and execution.

## 6. Common anomaly scenarios

### 6.1. Credential stuffing

Attackers use username/password lists leaked from other services to attempt mass logins. Indicators:
- One IP or source cluster probing many accounts.
- Many failures across a small set of common passwords.
- Low success rate distributed widely.
- Repeated user-agents, TLS/client fingerprints, or request cadences.

Controls: multi-dimensional rate limiting (account, IP, ASN, device, client), distributed pattern detection, password screening, MFA/passkeys, and alerts for unusual logins. Do not block solely by IP since attackers distribute sources and NAT groups legitimate users.

### 6.2. Password spraying

Attackers try one or a few common passwords across many accounts to stay below per-account lockout thresholds. Detection requires observing source, tenant, time window, and account sets—not just per-user failure counts.

### 6.3. Post-login account takeover

Attackers may use valid credentials or stolen sessions. Post-login indicators:
- Adding a new authenticator/recovery method.
- Changing email, password, or phone number.
- Creating an API key or OAuth grant.
- Changing roles, tenant membership, or payout details.
- Large data exports or accessing unusual resources.

Countermeasures: step-up with a previously enrolled method, controlled delays on sensitive changes, notifications to the prior channel, auditing, and revoking sessions/tokens upon compromise evidence.

### 6.4. MFA fatigue and push bombing

An attacker repeatedly sends push approvals hoping the user tires and approves by mistake. Signals include unusual challenge counts, repeated denials/timeouts, rapid bursts of requests, or challenges unlinked to any user-initiated action.

Countermeasures: number matching or transaction context where supported, capping challenge counts, clear display of client/location/action, push bombing detection, and preferring phishing-resistant methods like passkeys/security keys.

### 6.5. Session hijacking and token replay

A stolen token or cookie can be used from another context. Detection can rely on concurrent usage, device/session changes, refresh token reuse, request patterns, and resource access. Keep in mind a different IP alone does not prove token theft; users switch networks.

Countermeasures: protecting cookies/tokens, sender-constrained tokens where appropriate, refresh rotation, replay detection, session revocation, and step-up for sensitive actions.

### 6.6. Workload compromise

Service accounts can be abused after secret exposure. Indicators include new scope usage, API calls from unexpected environments, spikes in data volume, accessing different tenants, or off-schedule activity. Controls require per-workload keys, short-lived credentials/workload identities, least privilege, quotas, egress policies, and rotation/revocation.

## 7. Detection pipeline architecture

A pipeline can separate event collection, normalization, context enrichment, feature generation, detection, policy, and response.

```mermaid
flowchart LR
    A["Auth events<br/>Login, MFA, token, session"] --> B["Ingestion"]
    C["Context sources<br/>Device, network, account"] --> B
    B --> D["Normalize & validate"]
    D --> E["Entity resolution<br/>User, device, client, tenant"]
    E --> F["Feature windows & baseline"]
    F --> G["Rules / statistics / ML"]
    G --> H["Risk signal + reasons"]
    H --> I["Policy engine"]
    I --> J["Allow / monitor / limit"]
    I --> K["Step-up / deny"]
    I --> L["Revoke / review"]
    J --> M["Audit & feedback"]
    K --> M
    L --> M
    M --> F
```

### 7.1. Event schema

Every event should minimally include:
- Unique event ID and event type.
- Event time, ingestion time, and clock/source metadata.
- Stable subject/account/client/workload IDs.
- Safe references for session ID or credential ID.
- Tenant, action, resource, and outcome.
- Necessary network/device details with provenance.
- Correlation/transaction ID linking related events.

Never use email or display name as the sole entity key if mutable. Never include raw passwords, OTPs, private keys, session cookies, access tokens, or refresh tokens in events.

### 7.2. Normalization and entity resolution

Systems may record timestamps, IPs, device IDs, and account IDs in different formats. Normalization must preserve provenance without losing meaningful information. For instance, proxies may add IP headers; the pipeline trusts headers only from configured proxies and preserves trusted-hop metadata.

Entity resolution must avoid erroneous merges:
- A shared NAT IP does not mean the same person.
- Identical user-agents do not mean the same device.
- A device may be legitimately shared under policy.
- An account may change email or link multiple identity providers.
- A service client may run across multiple valid instances.

Flawed entity resolution corrupts baselines and graph analysis alike.

### 7.3. Risk signal computation pseudocode

```text
evaluateAuthenticationEvent(event):
    require event.subjectId exists
    require event.eventId is unique
    require event.source is trustedForItsFields

    context = loadCurrentContext(
        subject = event.subjectId,
        session = event.sessionId,
        device = event.deviceId,
        tenant = event.tenantId
    )

    features = buildFeatures(
        recentLoginFailures(event.subjectId),
        distinctAccountsFromSource(event.sourceId),
        sessionContextChanges(event.sessionId),
        authenticatorChanges(event.subjectId),
        tokenRefreshPattern(event.sessionId),
        resourceActionSequence(event.subjectId)
    )

    ruleSignals = evaluateSecurityRules(event, features)
    anomalySignals = scoreAgainstVersionedBaseline(event, features, context)

    decisionInput = {
        hardConditions: evaluateHardSecurityConditions(event, context),
        ruleSignals: ruleSignals,
        anomalySignals: anomalySignals,
        actionSensitivity: classifyAction(event.action, event.resource),
        assurance: context.authenticationAssurance,
        policyVersion: currentPolicy.version
    }

    decision = policyEngine.evaluate(decisionInput)
    auditDecision(event.eventId, decision, decisionInput)
    executeAllowedResponse(decision)
```

This is illustrative pseudocode. Signature, issuer, audience, credential validity, and authorization checks must be handled by dedicated components; anomaly scores never replace mandatory verification. The pipeline needs timeouts, resource caps, duplicate/out-of-order event handling, and safe degradation if a context source fails.

## 8. False positives, false negatives, and handling

- **False positive:** legitimate activity flagged as anomalous.
- **False negative:** malicious behavior undetected.
- **True positive:** malicious activity correctly detected.
- **True negative:** legitimate activity assessed as normal.

In authentication, false positives can lock out users, cut off access, or force unnecessary recovery. False negatives can allow attackers to maintain account takeover. The goal is not maximizing a single aggregate accuracy metric, but balancing risk by action, asset, and consequence.

### 8.1. Metrics to monitor

| Metric | Meaning | Usage |
| --- | --- | --- |
| **Precision** | Among flagged alerts, the proportion that are truly anomalous/malicious. | Evaluates alert quality and analyst load. |
| **Recall** | Among known incidents, the proportion detected. | Evaluates ability to catch attack scenarios. |
| **False positive rate** | Proportion of legitimate activity flagged. | Tracks user and operational impact. |
| **Detection latency** | Time from event to alert/decision. | Measures containment speed. |
| **Step-up completion/abandonment** | Whether users complete or drop out of step-up. | Spots friction and potential attacker abuse. |
| **Account lockout rate** | Proportion of accounts locked by policy. | Detects overly sensitive thresholds or lockout abuse. |
| **Analyst disposition** | Proportion of alerts confirmed, dismissed, or inconclusive. | Improves rules/models and categorizes causes. |

Do not compare models solely on accuracy when attacks are rare. A model predicting "normal" for everything can achieve high accuracy while missing nearly every attack. Track precision/recall, per-cohort false positives, detection latency, and handling costs.

### 8.2. Handling challenged legitimate users

Provide workflows when users cannot complete step-up:
- Offer an enrolled alternative method meeting policy.
- Guide recovery through official channels.
- Never allow helpdesk staff to bypass checks simply because a user is in a hurry.
- Explain appropriately that additional verification is required without leaking rule thresholds to attackers.
- Provide an appeal/review mechanism when false positives disrupt work.
- Record handling outcomes to improve policy, without automatically labeling every MFA completion as `normal`.

### 8.3. Avoid lockouts as the sole brute-force defense

Locking accounts after a fixed failure count can be weaponized by attackers for denial of service. Combine rate limits across account/source/device, progressive delays, bot detection, breached-password screening, and MFA; send safe notifications on suspicious activity.

## 9. Evasion, poisoning, and model drift

Attackers can adapt behavior to stay below detection thresholds or poison baselines.

### 9.1. Low-and-slow and distributed attacks

Instead of sending hundreds of requests from one IP, attackers can send few requests across many IPs, devices, or time. Simple per-IP rules miss this.

Analyze across multiple dimensions: account, source cluster, ASN, client, tenant, device, password reuse patterns, and action sequences. Inferred links must have sufficient confidence and avoid conflating users sharing a network.

### 9.2. Baseline poisoning

An attacker compromises an account and acts gradually so models treat the behavior as normal. Systems must:
- Never auto-learn from unevaluated events or events carrying high risk signals.
- Anchor against peer-group baselines and independent policies.
- Monitor sudden baseline shifts.
- Maintain model versions, training data provenance, and rollback capability.
- Separate verified analyst feedback from raw event streams.

### 9.3. Model drift

Legitimate behavior shifts when organizations change schedules, launch new apps, migrate to cloud, or update work policies. Stale models generate noisy alerts or miss new patterns.

Monitor feature distributions, scores, alert rates, false positives by role/tenant, drift over time, and product-change impacts. When retraining, use vetted data, version the model, run shadow/canary tests, and keep rollback ready. Never push a new model into strict enforcement solely because offline metrics improved.

### 9.4. Adversarial adaptation

Attackers can probe thresholds via system responses, varying cadence, user-agent, or action ordering. Never expose detailed rules/thresholds to clients. Still, communicate enough so users understand why verification is needed and how to proceed legitimately.

## 10. Privacy and behavioral data governance

Behavioral data can reveal working hours, locations, habits, relationships, and personal activities. Over-collection creates privacy, legal, and trust risks.

Principles:
- Define a specific security purpose before collecting.
- Minimize collection; prefer aggregates/features over raw telemetry where possible.
- Do not monitor private content, out-of-scope actions, or exact locations unnecessarily.
- Communicate transparently with users per organizational policy.
- Enforce retention limits; purge or aggregate data once its purpose ends.
- Enforce role-based access control; audit queries and exports of behavioral data.
- Protect data with encryption, access controls, and tenant isolation.
- Check bias across cohorts, roles, locations, and device types; avoid proxy features causing unjustified disparities.

Never use anomaly scores to evaluate employee performance or make HR decisions if the stated collection purpose was solely authentication protection without separate approved governance.

## 11. Detection operations and human review

A strong detection system requires owners, runbooks, monitoring, and response workflows. Alerts must not simply sit in a dashboard.

### 11.1. Useful alert contents

An alert should include:
- Involved subject/client/session via internal IDs.
- Affected action and resource.
- Timestamp, tenant, and event source.
- Primary anomalous signals and comparison baseline.
- Model/rule version, score/confidence, and reason codes.
- Mandatory checks passed/failed.
- Automated actions already taken.
- Missing evidence and next investigation steps.

Never put passwords, OTPs, tokens, cookies, private keys, or unnecessary personal data into alerts.

### 11.2. Clearly bounded human review

Analysts can classify cases as:
- Confirmed malicious.
- Expected/legitimate change.
- Benign automation/configuration issue.
- Insufficient evidence.
- Duplicate/related incident.

Analyst permissions must be bounded; dismissing an alert must not automatically create a permanent allowlist. For privileged events, require a second reviewer or security approval before restoring access.

### 11.3. Feedback loop

Investigation outcomes can improve detection, provided label quality is checked. An alert closed because "the user completed MFA" does not prove the initial event was legitimate; an attacker may have bypassed or tricked the user.

Record reason codes, verification source, certainty, and feedback timestamps. When preparing training data, deduplicate records, remove mislabeled samples, and strip unnecessary details.

## 12. Testing behavior anomaly detection

Testing must cover both attack scenarios and legitimate changes so the system does not simply excel at blocking normal users.

| Scenario | Expected outcome |
| --- | --- |
| Multiple accounts tried with same password rapidly | Detect spraying at source/tenant level; rate limit or challenge per policy. |
| Account logs in from new mobile IP with valid passkey | Do not auto-conclude compromise; monitor or allow. |
| Session adds recovery method then exports data | Detect event sequence; step-up/limit/review per policy. |
| Old refresh token reused after rotation | Handle per token family policy; revoke or require re-authentication. |
| Multiple browser tabs generate parallel requests | Do not treat valid requests as bots solely for bursts; baseline client behavior. |
| New user lacks history | Apply policy/peer group; mark insufficient history. |
| Risk engine loses connectivity | Fall back by resource sensitivity; never skip mandatory token/account checks. |
| Attacker sends slow, distributed requests | Detect multi-dimensional correlations where data reliability suffices. |
| New model spikes alert rate | Run shadow/canary, investigate drift, and rollback if needed. |
| Client sends spoofed `trusted-device` header | Ignore untrusted headers and use server-side sources. |

Test end-to-end with realistic events through the gateway, IdP, session service, APIs, and SIEM. Unit tests for a model or rule do not prove the full pipeline operates correctly.

## 13. Practice scenario: student account with anomalous sequence

**Context:** Student An normally signs in with a passkey from her personal laptop to view schedules and progress. Within 12 minutes, the system observes:

1. Multiple failed logins from a new source cluster.
2. One successful password login from an unseen browser.
3. Session requests an MFA reset.
4. A new recovery email is added.
5. Client creates an OAuth grant with permission to read profile and certificates.
6. Account downloads a large volume of personal data.

**Analysis:**

- A new IP or odd hour alone is inconclusive.
- The sequence of MFA reset, adding a recovery channel, creating a grant, and exporting data within minutes sharply raises risk.
- Signing in with a weaker method than the usual passkey requires examining context and policy; do not assume a password login is legitimate merely because the password was right.
- The new OAuth grant could persist access after the web session ends.
- Verify via an independent channel whether An initiated these changes.

**Appropriate response:**

- Hold the data export and recovery method change.
- Require step-up with the previously enrolled passkey if still trusted and policy allows.
- Notify via the previously verified channel.
- If compromise is confirmed, revoke sessions, refresh tokens, and the new grant; remediate added authenticators/recovery methods.
- Audit logs by session/client/grant ID and determine what data was accessed.
- Initiate an appropriately proofed recovery flow if An lost control of her prior authenticator.
- Record decisions and investigation outcomes to improve detection.

**Question:** If An confirms she is traveling and switched networks, should all alerts be dismissed? No. Travel explains some network/location signals, but does not explain the MFA reset, new recovery email, OAuth grant, and data export. Each event and independent proof must be evaluated.

## 14. Behavior anomaly detection implementation checklist

- [ ] Define detection objectives: credential stuffing, spraying, account takeover, session/token abuse, or workload compromise.
- [ ] Distinguish anomaly, risk signal, risk score, compromise, and security decision.
- [ ] Select events with provenance; attach subject, device, session, client, tenant, action, and timestamp.
- [ ] Never collect raw passwords, OTPs, private keys, cookies, or tokens to build baselines.
- [ ] Build baselines appropriately across user, role, device, workload, and global campaigns.
- [ ] Handle cold start; missing history means neither normal nor malicious.
- [ ] Combine rules, statistics, sequence/graph, and ML matching real data and operational capacity.
- [ ] Version rules/models, features, baselines, and policies; retain rollback capability.
- [ ] Never let anomaly scores override hard security checks or authorization.
- [ ] Bind risk decisions to specific requests/actions/resources with short lifetimes.
- [ ] Choose allow, monitor, throttle, step-up, limit, deny, revoke, or review by risk level.
- [ ] Maintain false positive handling and safe recovery workflows.
- [ ] Track precision, recall, false positive rate, detection latency, and analyst disposition.
- [ ] Detect low-and-slow, distributed attacks, baseline poisoning, and model drift.
- [ ] Run shadow/canary before enabling new models for enforcement.
- [ ] Minimize collection, bound retention, and audit access to behavioral data.
- [ ] Test attacks alongside legitimate changes, multiple tabs, NAT, VPN, and outages.
- [ ] Maintain alert owners, runbooks, incident response, and verified feedback loops.

## 15. Self-check questions

**1. What is a behavior anomaly?**  
Behavior deviating from a baseline or expected rules in a specific context; it can signal risk, but does not prove an attack on its own.

**2. Is a new IP enough to lock an account?**  
No. IPs can change due to VPN, NAT, mobile networks, or travel. Combine signals and action sensitivity.

**3. Should baselines be built per user or per group?**  
Usually across multiple levels: user history, device, role/peer group, workload, and global signals. New users require fallback baselines per policy.

**4. What are the advantages of rule-based detection?**  
Easy to explain, test, and execute quickly; however, it can be rigid, produce false positives, or be evaded through distribution or slowing down.

**5. Can an ML anomaly score decide to allow a request on its own?**  
No. A score is one risk signal; policy must still verify mandatory credentials, tokens, account state, assurance, and authorization.

**6. How do false positives and false negatives differ?**  
False positives wrongly flag legitimate activity as anomalous; false negatives miss malicious behavior.

**7. Why must we defend against baseline poisoning?**  
Attackers can gradually perform takeover activity so the system learns it as normal, degrading future detection.

**8. When the risk engine is unavailable, can authentication checks be skipped?**  
No. Defined fallbacks may be used according to sensitivity, while mandatory checks such as signatures, issuer, audience, expiry, and account state must remain enforced.

**9. Why analyze event sequences instead of isolated events?**  
A single IP change may be benign, whereas changing MFA, adding recovery methods, creating grants, and exporting data within minutes forms a clearer account takeover pattern.

**10. How do we prevent behavior analytics from becoming excessive surveillance?**  
Collect only signals needed for security purposes, minimize raw telemetry details, limit retention/access, be transparent about purposes, and audit for bias.

**Key Takeaways:** Behavior anomaly detection surfaces notable shifts in login, session, token, and account usage behavior. Build baselines for the right subject, combine controlled rules/statistics/ML, evaluate false positives and drift, protect behavioral data, and let policy choose the appropriate response. An anomaly is a signal to investigate and tune verification—it never proves identity compromise on its own and never replaces authentication or authorization.
