# Behavior Signals in Risk-based Access: Detecting Anomalous Behavior and Making Risk-Driven Access Decisions

A **behavior signal** is an **observation with clear provenance, timestamp, and context regarding how a subject is interacting or has interacted with systems**. In **risk-based access**, signals such as **sign-in patterns, failure-then-success sequences, API call rate shifts, sensitive resource accesses, or privileged action patterns** can be used to estimate risk and adjust authentication/authorization decisions.

For example, a Support employee usually logs in from a registered device, reads assigned tickets, and rarely bulk-exports data. During one session, the system records **multiple failed authentications**, followed by **a successful sign-in from a new client**, and then **requests to download large numbers of records outside job scope**. Each indicator alone may have a legitimate explanation. Combined into an **ordered sequence tied to the right identity, session, resource, and baseline**, they can form a risk signal strong enough to require **phishing-resistant MFA, session re-verification, action restriction, review queuing, or denial of the specific action**, depending on policy.

This lesson belongs to the **Risk-based access** chapter of the **Security — Identity and Access Management (IAM) — Identity Lifecycle** module. Its scope covers **Joiner–Mover–Leaver (JML)** identity lifecycle management: verification, account creation, entitlement provisioning, review, role transitions, and revocation; linking **HRIS, IdP, SSO, OAuth/OIDC, SCIM, RBAC/ABAC, PAM/JIT, non-human identities, auditing, and reducing residual access**. This topic explains **how behavior signals are generated, normalized, combined, evaluated, and used in IAM**, alongside technical limits, privacy, and false-alert risks.

> **Key principle:** **A behavior signal is neither proof of identity, a conclusion of malicious intent, nor an authorization grant.** It is an **observational input** for risk assessment. Distinguish **anomaly detection**, **probability/risk estimation**, **policy decisions**, and **actual enforcement at apps/APIs**. An anomalous event alone does not confirm account takeover; conversely, a "normal-looking" session is not guaranteed safe.

## 1. Why does the Identity Lifecycle need behavior signals?

Static provisioning models assume that once a user logs in successfully with valid roles, they may keep using those permissions until roles or sessions change. In practice, **risk fluctuates faster than provisioning cycles**:

- Credentials are stolen after a session was already created.
- An OAuth client token is copied to an unfamiliar runtime.
- A Mover still holds an old SaaS role.
- A user with valid read rights begins bulk-exporting abnormally.
- A privileged account activates JIT and then alters audit policies.
- A low-activity service account suddenly spawns hundreds of credentials.
- A Leaver retains an app-local session or long-lived token.
- An account undergoes credential stuffing before a successful login.

**Behavior signals help determine when access decisions must be re-checked** throughout an account/role/session's lifetime, rather than looking solely at initial login.

### 1.1. Questions to answer

1. **Which subject?** Person ID, privileged account, OAuth client, workload identity, or service account?
2. **What did it do?** Authentication, API action, role change, export, session elevation?
3. **Where is the evidence from?** IdP, resource server, PAM, EDR, SCIM connector, network gateway?
4. **What is anomalous?** Compared to personal history, peer groups, workload contracts, or policies?
5. **Signal confidence level?** Clock accuracy, completeness, source attestation, false-positive rate?
6. **Impact level?** Is the action viewing a public record or deleting a production role?
7. **Which decision fits?** Allow, step-up, restrict, deny, monitor, queue for review?
8. **Can it actually be blocked?** Does the API/target PEP enforce resource/action policies?
9. **Is there post-decision evidence?** Audits, appeals, controlled overrides, target readback?

### 1.2. Do not replace foundational controls

Behavior signals only **supplement**:
- Identity proofing, device/workload registration, and account governance.
- MFA, passkeys, and credential protection.
- Session/token validation.
- RBAC/ABAC and least privilege.
- SoD/approvals and PAM/JIT for privileges.
- SCIM/target deprovisioning.
- Log integrity, incident response, and access recertification.

A system must never treat a "low risk score" as license to skip **mandatory denies** from Leaver status, expired grants, missing resource permissions, or non-waivable policy violations.

## 2. Distinguishing signal, feature, anomaly, risk score, and policy decision

Conflating these concepts leads to unfounded automatic denials.

| Component | Meaning | Example |
|---|---|---|
| **Raw event** | Source evidence of an action or context. | IdP event: login failed at 09:01. |
| **Behavior signal** | Behavioral observation interpreted with context and provenance. | 8 failures on the same account within 10 minutes. |
| **Feature** | Computed value fed into rules/models. | `failedLoginCount10m=8`. |
| **Baseline** | Expected behavior distribution/traits in context. | Normally 0–1 failures/10 minutes. |
| **Anomaly** | Deviation from baseline. | Unusual failure burst. |
| **Threat indicator** | Marker tied to attack techniques, possibly non-behavioral. | Source IP listed in high-confidence botnet feed. |
| **Risk score** | Aggregation of signals + confidence + impact. | `risk=72/100` under illustrative model. |
| **Policy decision** | Output of authorization rules. | `STEP_UP` for export operations. |
| **Enforcement** | Actual action at PEP/target. | API demands re-auth or returns deny. |
| **Outcome feedback** | Verification outcome used to improve detection. | User confirms valid travel; analyst closes case. |

**A high risk signal does not empower a security system to do anything indiscriminately**. Decisions need policy owners, bounded impact, logging, expiries, and recovery paths.

### 2.1. Behavior signals are not every risk attribute

- `loginCountLastHour` is a **behavioral feature**.
- `deviceCompliant=false` is a **device posture/context signal**.
- `sourceIpReputation=highRisk` is **threat intelligence/context**.
- `resourceSensitivity=critical` is **impact/context**.
- `userDepartment=Finance` is an **identity attribute** from HRIS.
- `employeeIsLeaver=true` is a **lifecycle state** and can be a hard deny.
- `impossibleTravelFlag` is a **derived anomaly**, requiring geo and timing reliability checks.

All may participate in **risk assessment**, yet mislabeling them makes data evaluation and decision explainability harder.

### 2.2. Do not use "AI anomaly" as ground truth

Statistical/ML models can flag anomalies, yet:
- Legitimate behavior can also be new/unusual.
- Attackers can mimic baselines.
- Training data may be flawed, incomplete, or poisoned.
- Teams working night shifts have different baselines.
- Models cannot establish legal/HR/business entitlements.

Require **explainable reason codes, calibration, human review, and hard policy constraints**.

## 3. Catalog of behavior signals in IAM

| Group | Example signal | Primary sources | Suggested risk |
|---|---|---|---|
| **Authentication sequence** | Consecutive password failures followed by success. | IdP, SSO, AD, VPN. | Password spraying, compromised credentials, typos. |
| **MFA interaction** | Multiple rejected/timed-out prompts followed by acceptance. | IdP MFA events. | MFA fatigue, device glitch, or workflow issue. |
| **Session behavior** | Spawning unusual parallel sessions. | IdP, gateway, target apps. | Session misuse, shared credentials. |
| **API usage** | Abnormal spike in API call frequency. | API gateway, resource servers. | Automation abuse, token theft, legitimate batch. |
| **Sensitive action** | Exporting many records or altering policies. | Application/PEP audits. | Data exfiltration or emergency work. |
| **Privileged elevation** | JIT activation outside normal habits/purpose. | PAM, IGA, cloud IAM. | Privilege misuse, legitimate incident. |
| **Role/grant change** | Self-creating roles, adding admin group members. | IAM, SCIM, SaaS/cloud targets. | Escalation/persistence. |
| **Cross-resource access** | Accessing many new tenants/projects. | API/DB/cloud logs. | Lateral movement, expanded assignments. |
| **Workflow deviation** | Skipping approvals or acting pre-approval. | IGA, PAM, business apps. | SoD bypass or orchestration bug. |
| **Non-human identity** | Service principal used from unfamiliar host/runner. | AS, CI, cloud, workload issuers. | Client secret/token copied. |
| **Temporal pattern** | Sharp activity outside usual schedules. | Auth/API/PAM events. | Misuse or on-call incident. |
| **Geographic/network transition** | Session from a markedly different network source. | IdP/VPN/network telemetry. | Proxy/travel/VPN/credential theft. |

**Some columns are behavior signals; others include network and device context.** Always ground signals alongside **identity, session, time window, target, and business context**.

### 3.1. Data ensuring decision quality

Signals should include at minimum:
- `signalId` and `signalType`.
- `subjectIdentityId`, `subjectKind`.
- `sourceSystem` and trust level.
- `eventTime` and `receivedAt`.
- `observedValue`, `baselineRef`, `featureWindow` if an anomaly.
- `confidence` or reliability estimate, not severity alone.
- `targetResourceRef`, `sessionRef`, `correlationId`.
- `modelVersion`, `ruleVersion`, and evidence references.
- Privacy classification and retention policy.

### 3.2. Avoid labeling sensitive personal traits as "risky"

Never rely on race, gender, religion, health status, political views, or sensitive personal traits to decide trustworthiness. Evaluate access behavior strictly from **duty- and resource-related security activity**, with minimal data and fairness/privacy processes.

## 4. Architecture for collecting signals from IAM sources

~~~mermaid
flowchart TD
    HR["HRIS / contractor registry / JML"] --> N["Identity context service"]
    IDP["IdP/SSO/MFA login events"] --> ING["Authenticated event ingestion"]
    API["API gateway / resource PEP events"] --> ING
    PAM["PAM / privileged session"] --> ING
    SCIM["SCIM + target access changes"] --> ING
    END["EDR/device posture + network"] --> ING
    N --> JOIN["Identity binding and time-window join"]
    ING --> JOIN
    JOIN --> F["Signal normalization + feature windows"]
    F --> B["Behavior baselines / rule or model"]
    B --> R["Risk assessment + policy constraints"]
    R --> D["PDP decision: permit/step-up/restrict/deny"]
    D --> P["Target IdP/API/PAM PEP enforcement"]
    P --> A["Decision audit + outcomes / feedback"]
    A --> B
~~~

### 4.1. Do not aggregate all events by email

One person may have:
- An HR person ID.
- An IdP subject ID.
- A privileged/admin account.
- A SaaS-local account.
- An OAuth client or delegated workload.
- Session IDs across multiple apps.

Emails can change or be recycled; accounts can transfer owners. Perform **identity correlation** via authoritative stable IDs and validity histories, rather than merging two people over matching emails or display names.

### 4.2. Machine identities differ from human identities

An OAuth client executing `client_credentials` may have no end user. Never attribute API client behavior to the person who created the secret solely because they are listed as creator. Bind **service catalog owner, logical workload identity, clientId, issuer, runtime/runner, and target**.

### 4.3. Signal sources can lag or be compromised

A detector might receive IdP events in 20 seconds, target SaaS logs after 10 minutes, and PAM near real time. **Timestamp joining** must account for data freshness, clock skew, out-of-order arrivals, and delivery semantics. Never claim a signal is "real-time" when the source exports hourly batches.

## 5. Login behavior: sign-ins, failed passwords, and MFA

### 5.1. Credential failure sequences

Example sequence:

~~~text
09:01  USER_LOGIN_FAILED (source A)
09:02  USER_LOGIN_FAILED (source A)
09:02  USER_LOGIN_FAILED (source A)
09:03  USER_LOGIN_FAILED (source A)
09:04  USER_LOGIN_SUCCESS (source A)
~~~

A feature might be `failureThenSuccessIn5m=true`. However:
- A user may mistype after changing passwords.
- A password manager might submit an old credential.
- An account may face password spraying from multiple sources.
- An SSO gateway may batch retries.
- MFA failures differ from primary credential failures.

Cross-check **failure type, source binding, device registration, session, and multi-account attack detection**.

### 5.2. MFA behavior

Indicators:
- Repeated MFA pushes when the user reports not initiating them.
- MFA requests from unfamiliar login flows.
- User accepts one prompt after several rejections.
- New authenticator enrolled right after an odd sign-in.
- Old authentication factor removed in the same sequence.
- Unusual recovery code/authenticator resets.

Responses may include **step-up via phishing-resistant MFA or helpdesk identity verification** per policy, session containment, and alerting. Never force rapid repeated push prompts because **MFA fatigue** increases risk.

### 5.3. "Success after failures" is not always account compromise

Detectors should distinguish:
- `wrong_password`, `invalid_client`, `session_expired`, `mfa_cancelled`, `network_timeout`.
- Username enumeration or false positives from device swaps.
- Timing of user password resets.
- Automation jobs attempting old secrets.
- Failures from sources unrelated to the successful session.

Reports should label a **candidate suspicious chain** rather than definitively concluding "an attacker logged in."

## 6. Session behavior: shifts within an authenticated session

Risk can still change after login succeeds.

### 6.1. Indicators to inspect

- Session starts from an unrecognized device.
- New operations appear after an abnormally long idle period.
- Abrupt jumping across unrelated resource groups.
- Session crawls/enumerates rather than following normal workflows.
- Cookie/token used from hosts/networks inconsistent with trust context.
- Sharp rise in calls to sensitive endpoints.
- Session pivots from reading data to altering IAM roles or bulk-exporting.
- Token audience or scope used outside intended use cases.

Indicators like **IP/host changes** are context; real risk assessment needs **session binding, proxy/VPN context, token proof-of-possession, and target actions**.

### 6.2. Continuous assessment

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant APP as Application / PEP
    participant R as Risk assessment
    participant IDP as IdP / MFA
    U->>APP: Access app with existing session
    APP->>R: Subject/session + requested action/resource
    R-->>APP: Normal risk -> Permit
    U->>APP: Request sensitive export
    APP->>R: Updated behavior + target sensitivity
    R-->>APP: Elevated risk -> Step-up required
    APP->>IDP: Re-authenticate / phishing-resistant MFA
    IDP-->>APP: Assurance result tied to session
    APP->>R: Re-evaluate current policy
    R-->>APP: Permit scoped action or Deny
~~~

**Successful step-up does not automatically authorize all resources.** The PEP must still enforce **RBAC/ABAC and object/tenant authorization**.

### 6.3. "Continuous" does not necessarily mean every millisecond

Risk can be evaluated:
- At sign-in.
- At token refresh/session renewal.
- Before a high-impact action.
- When new threat/identity lifecycle events arrive.
- When IdP/targets support event-driven claims/session evaluation.

Evaluation frequency must balance performance, signal lag, and risk. Never promise **instant revocation** for an offline JWT PEP if it is not designed for it.

## 7. APIs and data: separating legitimate workloads from exfiltration

### 7.1. Rate spikes are not automatically attacks

A month-end batch service might:
- Make 100,000 requests in an hour.
- Read many records sequentially.
- Start at midnight.
- Run concurrently across multiple nodes.

For a human support account, similar behavior would be anomalous. Therefore evaluate:
- Subject type: human or workload.
- Business schedule: batch/incident/maintenance.
- Resource sensitivity and granted scope.
- Expected throughput and service SLOs.
- Historical/peer baselines by use case.
- Actions: read, export, delete, or IAM policy update.

### 7.2. Representative features

| Feature | Interpretation | Notes |
|---|---|---|
| `apiRequests5m` | Request count over 5 minutes. | Legitimate traffic spikes, retries. |
| `uniqueResources15m` | Distinct objects/resources accessed. | Bulk reports may require this. |
| `sensitiveReads1h` | Read actions on sensitive resources in 1 hour. | Must rest on true classifications. |
| `exportBytes15m` | Total data volume exported. | Size estimates, compression, missing telemetry. |
| `failedAuthorizationRate` | Share of Denies due to missing rights. | App bugs can cause retries. |
| `newEndpointCount24h` | API types not seen in baseline. | New deployments are valid changes. |
| `distinctTenants1h` | Distinct tenants accessed. | Legitimate multi-tenant services. |
| `roleChanges10m` | Grant/role/policy modifications. | Planned admin change windows. |

Never apply a universal "more than N requests = attacker" threshold. Baselines and **allowed business operations** define risk meaning.

### 7.3. Block via target authorization; never use scores to grant new rights

If an API demands `reports:export` yet the subject holds only `reports:read`, **DENY for missing entitlement** regardless of low score. Risk-based access can only **tighten or add conditions** within valid permissions; it must never mint new grants to "reward trusted users."

## 8. Behavior signals for privileged access, PAM, and JIT

Privileged operations carry major impact and require tailored signals:

- JIT activation outside approved change/incident windows.
- Requesting unusually broad roles for the duty.
- Checking out privileged credentials repeatedly in short bursts.
- Opening sessions from unregistered jump hosts.
- Running commands modifying IAM policies, logging, encryption keys, or credential stores.
- Session actions diverging from ticket purpose.
- Creating new privileged accounts, API keys, or SSH keys.
- Repeatedly extending to maintain continuous privileged activation.
- Logout/PAM session closed while target session remains active.

### 8.1. High impact is a risk context distinct from behavior

A command deleting logs is highly sensitive even if the user has never shown an anomaly. Policies may demand **independent approval/JIT/step-up** purely because action impact is high; behavioral anomalies **are not a prerequisite** for applying security controls.

### 8.2. SoD is a hard constraint when mandated

A user both creating and approving a payment violates SoD even if the behavior looks "just like yesterday." The risk engine must never override a **hard SoD deny** because "the user does this often so risk is low." Valid exceptions need **risk owner/approver, scope/time, compensating controls, and auditing**, never scores alone.

### 8.3. Session recording and intent

PAM recordings help inspect executed commands, yet **video/command logs do not prove intent by themselves**. Pair tickets, commands, target config diffs, change windows, and post-use reviews. Avoid capturing excessive sensitive content when metadata suffices and protect privacy.

## 9. Human Joiners: cold baselines and new identities

**Cold start** happens when a new user lacks sufficient history.

### 9.1. Do not penalize Joiners simply for "never logging in before"

A new employee may:
- Use a brand-new device for the first time.
- Sign in from a location for the first time.
- Open many applications during onboarding.
- Enroll MFA/passkeys for the first time.
- Request team baseline permissions.

If detectors score every unprecedented activity as high risk, Joiners get blocked repeatedly. Rely on:
- HRIS-verified start date and role/department.
- Onboarding workflows/approved app assignments.
- Registered devices and compliance states.
- Selective peer baselines (same job function, excluding sensitive demographics).
- Initial monitoring and step-up for sensitive actions rather than blanket denials.
- Raising personal baseline weight once enough data accumulates.

### 9.2. Eligibility still requires verification

A Joiner who has not passed identity proofing or reached their effective start date must not be granted rights merely for "acting like a full-time employee." Behavior signals **never replace employment/contract authorization**.

### 9.3. Never reuse historical email baselines for newcomers

If an email address belonged to a former employee, reusing its baseline can:
- Corrupt account context.
- Merge two individuals' activities.
- Cause privacy leaks.
- Mask anomalies or trigger false alerts.

Bindings must follow **person IDs, immutable subjects, and employment episodes** per policy.

## 10. Human Movers: behavior models must shift with duties

When Lan moves from Operations to Finance, previously normal activities—logging into production hosts, editing clusters, running `kubectl`—may **no longer have a business basis**.

### 10.1. Why raw historical baselines fail

A detector might say:
> "Lan has run production admin weekly for six months, so doing it today is not anomalous."

Yet HRIS confirms Mover `effectiveAt` today and OpsAdmin is no longer valid. **Lifecycle policy overrides baseline**: targets must revoke/deny old rights even when actions look statistically "normal."

### 10.2. Refreshing baselines after Mover

- Pull new authoritative roles/assignments.
- Mark a **baseline epoch** change or split pre-/post-`effectiveAt`.
- Use temporary peer baselines for the new team if appropriate.
- Do not carry trust from old-role activity onto new resources.
- Monitor attempts against old resources or lingering direct grants.
- Check SCIM/PAM/target provisioning drift.
- Update owner/approver/SoD contexts.

### 10.3. Handover with exceptions

If a mover needs a short handover window, create an **approved temporary entitlement/exception** with scope and expiry. Never use low scores to legitimize unassigned permissions. Logs must capture **reason, approver, validUntil, and target readback**.

## 11. Human Leavers: hard deny regardless of "normality"

An employee with an effective Leaver per authoritative source cannot keep using standard IAM rights just because they log in from a familiar device.

### 11.1. Layers to revoke

- Human IdP/SSO sessions and MFA factors per policy.
- SCIM/target accounts and group memberships.
- Direct grants, RBAC roles, and ABAC attribute-derived permissions.
- PAM/JIT eligibility, privileged sessions, and emergency entitlements.
- OAuth refresh tokens, application sessions, and PATs/SSH keys where relevant.
- Vault/CI/CD/credential management roles.
- Administrative rights over machine identities and known secrets.

**Low risk scores must never restore or prolong rights after effective Leaver**. If legal hold/investigation requires preserving records, separate evidence retention from active access rights.

### 11.2. Behavior signals help spot residual access

A detector can flag:
- API tokens still used after disable.
- App-local sign-ins after offboarding.
- Service secrets used from a departed employee's workstation.
- Unclosed privileged sessions.
- Old roles reappearing via dynamic group re-provisioning.

Never wait for detectors to spot anomalies before revoking. **JML events are the execution triggers**; behavior signals are the **verification, monitoring, and bypass-detection** layer.

### 11.3. Rehire

Rehired staff must be evaluated under their current role/identity episode. Never automatically bring back **risk trust, role grants, or active sessions** from prior employment. Historical data may be kept for auditing per policy, never unconditionally used to grant permissions.

## 12. Device, network, and location: supporting contextual signals

**Device posture**, **IP reputation**, **ASN/network**, and **location estimates** often feed risk scoring. They are not always **behavior signals** and carry limitations.

| Context | Utility | Limitation |
|---|---|---|
| Device managed/compliant | Increases endpoint trust per policy. | Device compliance does not prove who is operating it. |
| Phishing-resistant MFA | Increases authentication assurance. | Does not replace resource authorization. |
| IP reputation | Hints at abuse/automation sources. | NAT/VPN/shared IPs and feeds can be inaccurate. |
| ASN/network transition | Detects unusual connection paths. | Mobile carriers/proxies switch frequently. |
| Geolocation estimate | Aids login journey analysis. | IP position is not exact physical location. |
| Device fingerprint | Compares client environments. | Easily altered/spoofed; privacy risks. |
| Time of day | Context for work/on-call schedules. | Night shifts, travel, flexible hours are legitimate. |
| Resource classification | Raises impact if action succeeds. | Not evidence of a malicious actor. |

### 12.1. "Impossible travel" requires strict explanation

Example:
- 09:00 login from IP geolocated in Singapore.
- 09:10 login from IP geolocated in Hanoi.
- Both logins share the same identity.

The detector may emit a **travel-speed anomaly**, yet:
- The user may use a VPN or secure web gateway.
- GeoIP lacks device-level precision.
- One session may refresh via a token from a cloud proxy.
- The two events may not represent two physical human locations.
- Log times/clock skew can reorder events.

The proper conclusion is a **signal requiring verification**; step-up or investigate depending on sensitivity, never claiming the user physically teleported.

### 12.2. Device trust does not equal permission

A managed laptop with `compliant=true` still does not let a user view payroll without permissions. In ABAC, device posture is an **additional condition**, never a permission-creating source.

## 13. UEBA, baselines, and anomaly detection

**UEBA (User and Entity Behavior Analytics)** encompasses techniques analyzing **user and entity** (including service account) behavior to help spot activities inconsistent with context/baselines. Not every enterprise needs complex ML; well-evidenced, high-precision rules can deliver more value.

### 13.1. Types of baselines

1. **Self baseline:** history of the identity/time cohort itself.
2. **Peer baseline:** groups sharing similar job functions and resource scopes.
3. **Entity contract baseline:** expected workflow norms for a service/bot/job.
4. **Absolute policy boundary:** mandatory thresholds for sensitive data, independent of statistics.
5. **Seasonal baseline:** weekly, monthly, closing-period, and on-call cycles.
6. **Post-change baseline:** after Mover, deployment, or policy changes.

### 13.2. Choose peer groups on business grounds

Lumping all "employees" into one baseline usually fails: night-shift SREs, finance closers, and support desks behave differently. Peer groups should reflect **job role/function, system purpose, permissions, and operational schedules**, with fairness/coverage checks. Never build baselines on sensitive personal attributes unnecessary for security.

### 13.3. Baselines can be "poisoned" by attackers

If an attacker controls an account long-term and ramps up exports gradually, self-learning baselines may normalize bad behavior. Mitigate by:
- Avoiding auto-learning from every unreviewed event.
- Excluding known incidents/suspicious windows from training per policy.
- Bounding how fast baselines can shift.
- Enforcing absolute hard rules for never-valid actions.
- Requiring human review of anomaly drift.
- Keeping independent policy/context features.

### 13.4. Quality baselines must be versioned

Record `baselineVersion`, dataset timeframe, sample count, population, and quality. If models update, yesterday's signal must remain **explainable under the model/baseline version active at decision time**, never recomputed to alter history.

## 14. Feature engineering: turning events into inspectable signals

Features can be computed over rolling windows:

~~~text
failedLoginCount(subject, 10m)
distinctSourceNetworks(subject, 1h)
sensitiveResourceReads(subject, 15m)
newPrivilegedActions(subject, 7d)
exportedBytes(subject, 1h)
newOAuthClientCredentials(subject, 24h)
pimActivationCount(subject, 30d)
servicePrincipalNewRunner(subject, 7d)
~~~

### 14.1. Time windows must be explicit

`15m` could mean:
- 15 minutes by **eventTime**.
- 15 minutes by **receivedAt**.
- Tumbling or sliding windows.
- Event-time windows with watermarks for out-of-order arrivals.

Never mix semantics. Late-arriving events may update analytics yet **must not retroactively alter an already-enforced decision** unless policy explicitly defines that; instead emit a **late evidence/reassessment event**.

### 14.2. Counts and rates can mislead

A service calling 1,000 times/hour may simply be retrying downstream errors. Without separating unique business actions from retry attempts, detectors misreport exfiltration. Consider:
- Distinct correlation IDs.
- Response status, latency, retry metadata.
- Pagination/bulk export endpoints.
- Actual bytes returned, not request count alone.
- Data classification and tenant.
- Expected batch windows.

### 14.3. Percentiles and robust statistics

A feature like `apiRequests5m=300` matters only against an appropriate baseline. Useful approaches:
- Medians and interquartile ranges (IQR) over mean/std when data is skewed.
- Percentiles (p95/p99) by identity/workload cohort.
- Cumulative rate changes.
- Distinct resources/actions vs total events.
- Expiring allowlisted **business schedules**, never disabling detectors forever.

**A high percentile alone does not prove an attack**; combine with action sensitivity, current entitlements, and credential sources.

### 14.4. Feature freshness and confidence

An EDR signal missing data for 30 minutes should not be treated as `healthy=true`. Maintain three states:
- Healthy/valid recently.
- Unhealthy/risky.
- **Unknown/stale/unavailable**.

Setting `missing=false` for unseen values artificially suppresses risk.

## 15. Computing risk scores: bounded quantitative example

An illustrative formula:

\[
R = \operatorname{clip}_{[0,100]}\left(B + \sum_{i=1}^{n}w_i s_i\right)
\]

Where:
- \(B\): base risk per policy and permitted context.
- \(s_i\): normalized feature/signal, not merely a "high" label.
- \(w_i\): weight grounded in empirical validation/risk analysis.
- `clip` bounds the output to 0–100.

**This is neither a universal standard nor a probability-calibrated model.** A score of 70/100 does not automatically mean "70% of the account is compromised."

### 15.1. Point-addition example to understand logic

| Signal/context | Illustrative points | Rationale |
|---|---:|---|
| 6 failed credentials before a successful login. | +20 | Authentication sequence anomaly. |
| Login from client/device lacking trust binding. | +15 | Unfamiliar access context. |
| Session suddenly requests sensitive export. | +25 | High-impact behavioral deviation. |
| Verified phishing-resistant MFA in session. | -15 | Policy authentication assurance control. |
| Significant identity/context data missing. | +10 or require review | Missing evidence is not safe. |
| **Example clipped total** | **55** | For study only; not a production model. |

**Never add correlated signals as though independent**. One proxy quirk can trigger "odd geo," "odd device," and "odd network"; adding all three unchecked exaggerates risk.

### 15.2. Hard denies stand outside scoring

~~~text
if identity.lifecycleState == LEAVER:
    DENY
else if not RBAC_ABAC_entitlement_allows(action, resource):
    DENY
else if applicable_SoD_hard_violation:
    DENY
else:
    evaluate_behavior_and_context_risk()
~~~

When permissions are lacking, a low risk score **must never** turn into Permit. When risk scores are high, policies can **tighten** otherwise permitted actions.

### 15.3. Risk thresholds must rely on measurement

Illustrative example:
- `0–29`: normal policy, audit logged.
- `30–59`: step-up for sensitive actions.
- `60–79`: restrict action/require re-verification.
- `80–100`: deny action and open investigation.

**Do not treat these thresholds as universal advice**. Calibrate against labeled outcomes, action impacts, false positives, recovery procedures, regulatory/privacy constraints, and organizational risk appetite.

## 16. PDP/PEP: how do signals become access decisions?

**Risk assessment** is not a PEP. APIs must **enforce** explicit policies.

| Component | Role |
|---|---|
| **PIP** | Supplies authoritative identity, JML, device, threat/behavior features, and resource context. |
| **PDP** | Evaluates policy combining entitlements + conditions/risk and returns decisions. |
| **PEP** | Enforces at IdP, API gateway, application, cloud, or DB/PAM targets. |
| **PAP** | Manages policy versions, thresholds, approvals, and exceptions. |
| **Audit/feedback** | Stores decision evidence, actual outcomes, and false-positive feedback. |

### 16.1. A decision chain

~~~mermaid
flowchart TD
    A["Subject + requested action/resource"] --> B["Authentication and token validity"]
    B --> C{"Identity ACTIVE, assignment valid?"}
    C -->|No| D["DENY: hard lifecycle policy"]
    C -->|Yes| E{"Entitlement RBAC/ABAC + SoD valid?"}
    E -->|No| D
    E -->|Yes| F["Obtain behavior/context features + freshness"]
    F --> G["Risk evaluation with policy version"]
    G --> H{"Risk/action threshold"}
    H -->|Low| I["PERMIT within existing scope"]
    H -->|Elevated| J["STEP_UP / RESTRICT / REVIEW"]
    H -->|Critical| D
    I --> L["Target PEP action + audit"]
    J --> L
    D --> L
~~~

### 16.2. How to explain reason codes

Avoid logging just `decision=DENY, score=88`. Include metadata:
- `reasonCodes=["FAILED_LOGIN_BURST","UNFAMILIAR_DEVICE","SENSITIVE_EXPORT"]`.
- Evidence time windows/source freshness.
- Policy/model versions.
- Resource sensitivity.
- Required next action (MFA, appeal, SOC review).
- Decision expiry/re-evaluation triggers.
- Target enforcement outcomes.

**Never leak detection secrets to attackers**; user-facing errors should aid recovery without enabling threshold/rule probing, while internal audits retain full explainability.

### 16.3. No standing privileges via low scores

Never define "low risk ⇒ auto-grant GlobalAdmin/ProductionWrite." **Granting entitlements** remains governed by IGA/approvals and authority. Behavior-driven trust only tunes **conditions/assurance** within already-granted permissions.

## 17. Adaptive controls: step-up, restrict, revoke, and monitor

| Decision | Meaning | Appropriate cases |
|---|---|---|
| **PERMIT** | Allow operation within current permission scope. | Risk/context satisfies policy. |
| **STEP_UP** | Require higher assurance before action. | Access from unfamiliar device to sensitive resource. |
| **RESTRICT** | Reduce capability: read-only, block export, or narrow scope. | Anomalous session not warranting full denial. |
| **DENY** | Reject action/session. | Missing entitlement, Leaver, high-confidence compromise. |
| **REVOKE_SESSION** | Terminate session/token per target capability. | Reliable session hijack/compromise signal. |
| **QUARANTINE** | Isolate credential/device/workload per playbook. | Clearly scoped, high-risk compromise. |
| **MONITOR/REVIEW** | Allow with auditing and human investigation. | Low-confidence anomaly, high false-positive cost. |
| **TEMPORARY_EXCEPTION** | Allow valid use case per approved policy. | On-call/travel/DR with controls and expiry. |

### 17.1. Step-up should not be overused

Forcing MFA on every request causes users to dismiss prompts or suffer push fatigue. Best practices:
- Use phishing-resistant methods where suitable.
- Cache assurance levels within reasonable **time/session/action bounds**.
- Never trust `mfa=true` from client headers.
- Limit challenge retries and provide account recovery paths.
- Re-evaluate after session binding/token changes or risk triggers.
- Never waive hard denies after passing step-up.

### 17.2. Action-level Restrict can be gentler than locking entire accounts

If an export anomaly fires while the user still needs to read tickets:
- Block `export:bulk` first.
- Keep `ticket:read` if policy permits and risk lacks high confidence.
- Require security review for sensitive rights.
- Notify the user how to verify.
- Log decision and recovery path.

**Never promise action-level restrictions** if the application supports only coarse roles. Lacking granular PEPs, document the limitation and select appropriate safeguards.

### 17.3. Validity period of risk decisions

Risk evaluations carry a **validity window/TTL**. A "trusted device 09:00" result must not persist until 17:00 if the device was marked compromised at 10:00. Require event-driven invalidation or policy-based rechecks.

## 18. Tokens and sessions: risk changes after access token issuance

An access token can be issued when risk is low, yet the user/token may be compromised afterward.

### 18.1. Self-contained JWTs and residual access

~~~text
09:00  Client receives access token, exp=10:00
09:10  Behavior engine detects high risk
09:12  IdP marks session revoked
09:15  Resource API checks only signature/audience/exp
09:20  API still accepts old token

If API does not check current authorization/revocation:
  Actions may continue until 10:00.
~~~

Accurately document **revocation latency**. A high-risk signal at the IdP does not automatically stop every offline resource server.

### 18.2. Control options

- Short access token TTLs where appropriate.
- Token introspection with opaque tokens or supported mechanisms.
- Request-time authorization querying policy/session state.
- Revoking refresh tokens and application sessions.
- Token/session versioning or revocation lists matching the threat model.
- Event-driven notifications to supporting targets.
- Step-up before privileged actions.
- Target-side deny/containment when tokens cannot be revoked immediately.
- Monitoring post-revocation API activity.

### 18.3. ID tokens, access tokens, and refresh tokens differ

**OIDC ID tokens** serve user authentication at relying parties; **OAuth access tokens** authorize resource servers per grant; **refresh tokens** obtain new tokens. Behavior signals can trigger **step-up/re-login** or token revocation, acting on the **right credential and session type**. Never use ID tokens as API bearer tokens.

### 18.4. Continuous access evaluation depends on platform

Some ecosystems support **event/claim challenges or continuous access evaluation**. Support varies across IdP/SaaS/APIs and does not guarantee instant revocation of every self-contained JWT. Measure **signal → decision → target denial** rather than just reading IdP state.

## 19. Behavior signals for non-human accounts and workload identities

**Non-human identities (NHIs)** include service accounts, OAuth clients, machine/workload identities, CI/CD principals, bots, RPA, and certain device identities. They run continuously, burst in batches, autoscale, and **do not behave like humans**.

### 19.1. Baselines by workload contract

For `billing-etl-prod`:
- Valid job: runs nightly on schedule.
- Source: registered runner/cluster.
- Token issuer: trusted IdP/workload federation.
- Audience: `finance-api`.
- Scope: `finance:summary.write`.
- Target: specific dataset/tenant.
- Owner team: Finance Data Platform.

Critical signals are **deviations from this contract**:
- Token requests from unfamiliar workstations/runners.
- Client Credentials tokens issued for unapproved resources.
- Access outside business schedules lacking valid incidents/changes.
- Requesting new app-only admin roles or minting new secrets.
- Accessing different tenants or unfamiliar cloud regions.
- Token exchanges from issuers/subjects outside trust bindings.
- Machine identities staying active after service catalog retirement.
- Using credentials from runtimes mismatched with deployment inventory.

### 19.2. Do not use IP or frequency as definitive identity

Cloud autoscaling and NAT shift IPs constantly. Shared egress makes many workloads share one IP. Prefer:
- Logical workload identity.
- Issuer and signed subject/audience.
- Cluster/project/namespace/serviceAccount bindings.
- Runtime/job ID and deployment provenance.
- Scoped token claims from trusted issuers.
- Cloud resource/principal IDs.
- Owner/business service metadata.

**A shared OAuth client ID/secret** cannot pinpoint which runner used the secret. Workload-level attribution requires proper issuer trust and telemetry.

### 19.3. RPA is a distinct subgroup

Unattended robots may log into GUIs, click rapidly, run off-hours, and repeat actions like automation. Do not use human user baselines to auto-block RPA. Instead:
- Track job schedules, runners, and orchestrator identities.
- Monitor transaction types and business limits.
- Watch for shared credential exposure.
- Enforce **maker/checker SoD** on financial transactions.
- Separate human owners from robot execution actors.
- Monitor time-bounded interactive login exceptions.

### 19.4. Machine lifecycle and owner Leaver

When a human owner leaves, machine identities may still need to run. The behavior engine should:
1. Revoke human control over vault/CI/CD/cloud IAM.
2. Inspect secrets previously read/copied by that person.
3. Transfer owner and approvers.
4. Keep legitimate workloads running under least privilege.
5. Monitor access from human-origin workstations or old tokens.
6. When the service truly retires, block app-only grants and token/session access.

**Never auto-disable production workloads merely because an owner left**, nor neglect rotating shared secrets.

## 20. Behavior signals and permission changes via SCIM, RBAC/ABAC

### 20.1. SCIM is provisioning, not a risk protocol

**SCIM 2.0** syncs Users/Groups on some targets. SCIM provides neither a universal `behaviorRiskScore` nor **continuous session revocation** across all SaaS apps. Depending on the app, runtime risk decisions may require IdP conditional access, API gateways, PAM, or target enforcement points.

Behavior may prompt IAM to:
- Flag accounts for security review.
- Revoke temporary group entitlements.
- Downgrade sessions to read-only.
- Trigger deprovisioning if defined by authoritative sources/business processes.
- Require step-up where targets support it.

However, **never write `active=false` via SCIM over a weak anomaly** if doing so disables workloads or locks out users without authority/policy.

### 20.2. Distinguishing risk responses from entitlement lifecycles

| Event | Appropriate action | Basis |
|---|---|---|
| User signs in from new network, valid role remains. | Step-up/monitor sensitive actions. | Risk context; does not alter role. |
| Mover loses OpsAdmin duty. | Revoke old entitlement, readback. | HRIS/role policy; **independent of score**. |
| Suspicious PAM session showing takeover signs. | Contain session, revoke/rotate per playbook. | High-confidence security response. |
| Service retired, OAuth client stays active. | Disable client, revoke app grants/tokens. | Service lifecycle source. |
| Missing SCIM target membership post-grant. | Reconcile provisioning mismatch. | Desired vs actual state. |
| Dynamic group re-grants revoked access. | Fix authoritative group rule/attribute. | Provisioning governance. |

### 20.3. RBAC defines what is allowed

Roles like `SupportReader` allow reading tickets; the risk engine must never add `BulkExporter` if the score drops. **RBAC/ABAC = maximum allowed permissions**; behavior conditions can only make access **stricter**.

### 20.4. ABAC should use provenance-tracked attributes

ABAC policies can inspect:
- `subject.role`/assignments from HRIS/IGA.
- `subject.lifecycleState`.
- `session.authnAssurance` from IdP.
- `device.posture` from device management.
- `environment.riskLevel` from risk engine.
- `resource.classification` and tenant at resource server.
- Specific `action`/resource.

Never trust `risk=low` or `deviceTrusted=true` self-declared by HTTP requests. PEPs must fetch decisions from **trusted sources** with TTL/claims binding, while enforcing object-level authorization.

### 20.5. Beware dynamic attributes and stale caches

A PDP might cache `riskLow=true` for 15 minutes. After 3 minutes, the user becomes a Leaver or security spots token theft. Without cache invalidation, the PEP may still Permit requests. Cache TTLs must **match action sensitivity, freshness, and hard-lifecycle events**, never extending access past grant/session limits.

## 21. Risk-based access and Approvals / SoD / Access reviews

### 21.1. Behavior signals prioritize reviews, never replace approvers

An access recertification campaign can prioritize:
- Privileged users accessing resources unrelated to duties.
- Long-unused service accounts holding broad app-only roles.
- Entitlements rejected repeatedly yet currently assigned.
- Accounts showing token/privileged session activity post-Leaver `effectiveAt`.
- Users racking up repeated access denies on out-of-scope resources.
- Continuous JIT activations with abnormal expiries/extensions.

**Signals serve as evidence for reviewers**, never turning into automated **REVOKE/KEEP** decisions when workflows demand owner/risk approver review.

### 21.2. No-self-approval

A user might create approval records inside an app they administer; the behavior engine must not treat approvals by the same person via another account as independent. Verify:
- **Person identity bindings** across human, privileged, and service accounts.
- Delegation authority and effective windows.
- Independent resource/role owners when SoD is required.
- Approval request version/scope.
- Target grant outcomes and audit trails.

### 21.3. Behavior signals can expose abused exceptions

For example, an exception for `ProductionReader` until 17:00, yet the beneficiary:
- Renews daily without new incidents.
- Pivots from read to admin.
- Uses outside resource scope.
- Uses the same credential from unusual networks.

This warrants **investigation and exception re-evaluation**. Out-of-scope actions must be **Denied by policy** even before detectors compute anomalies.

### 21.4. Do not obstruct emergency recovery wrongly

A rarely used break-glass account inherently has a rare behavioral pattern. If a "rare login ⇒ lock account" rule fires unconditionally, the organization can lose primary IdP/PAM recovery. Design needs:
- Pre-authorized, independently tested recovery paths.
- Custody and actor attribution.
- Strong monitoring/alerting upon use.
- Risk-based action constraints and post-use reviews.
- Independence from failing PDPs/IdPs.

**Alerting and accountability** may be mandatory, yet avoid locking recovery accounts mid-crisis unless policy and threat models demand it.

## 22. Data quality: a risk engine is no stronger than its signal sources

### 22.1. Completeness and latency

Real decisions must know:
- Is the IdP sign-in feed still alive?
- Do target API audits cover the endpoint in question?
- How delayed is the event pipeline?
- Are events dropped/retried/out-of-order?
- When did EDR posture last update?
- Do HRIS role changes carry `effectiveAt` or only ingestion timestamps?
- Are signals missing due to privacy/retention limits?

`failedLogins5m=0` may mean **zero failures observed**, not **proven zero failures**.

### 22.2. Missingness is a distinct state

~~~text
devicePosture =
    COMPLIANT
    NON_COMPLIANT
    UNKNOWN
    STALE
    UNAVAILABLE

Avoid:
    null -> COMPLIANT
    missing failedLoginCount -> guaranteed 0
~~~

When sources are unavailable, policy must choose by action impact:
- Monitor or require step-up.
- Deny privileged/sensitive operations lacking sufficient verification.
- Route to manual review queues.
- Provide tailored recovery paths if critical availability requires it.

**Never open all APIs on risk engine timeout**. Nor bring down production by blocking every low-impact action over a slow dashboard; tier risks and define explicit degraded-mode policies.

### 22.3. Clock skew and ordering

~~~text
IdP eventTime:          09:01:00
Target receivedAt:      09:00:58
PAM eventTime:          09:00:55
Collector receivedAt:   09:01:10

Cross-source timestamps do not establish a reliable total order.
~~~

Use stable correlation IDs, per-source sequences, trusted receive times, and event-time watermarks. For JML, **`effectiveAt` from the authoritative HR source** outweighs whether SIEM saw the event early or late.

### 22.4. Log integrity directly affects risk quality

If attackers can edit behavior logs or kill collectors:
- They can artificially lower risk scores.
- They can trigger false positives targeting specific users.
- They can erase post-compromise evidence.
- They can poison baselines.

Require **authenticated transport, source identities, append-only/tamper-evident audits, gap detection, out-of-band alerts, and SoD-restricted log access**. Never assume a data pipeline is trustworthy just because it runs internally.

### 22.5. Identity linking failures are critical errors

When three jobs share one service user, events under `accountId` blur together. Record:
- Account/principal identity.
- Logical workload identity if verifiable.
- Runtime/job ID.
- Owner team.
- Target resource and token issuer.
- Attribution confidence.

Never claim a specific human performed an action just because a service principal's creator matches an employee record.

## 23. Privacy, fairness, and transparency in behavior analytics

Behavior analytics can generate granular records of employee activity; deployments must rest on **legitimate security purposes, data minimization, authority, and applicable legal obligations**.

### 23.1. Collect only access-control-relevant data

Typically sufficient for risk detection:
- Controlled identity/account IDs.
- Action/endpoint/resource classifications.
- Timestamps and allow/deny outcomes.
- Necessary device/network context.
- Session/correlation IDs.
- Feature counts and anomaly reason codes.
- Credential/token references, **never storing full secrets/tokens**.

Unnecessary by default:
- Continuous keystroke logging.
- Full contents of emails, chats, or documents.
- Health data or sensitive personal traits.
- High-resolution location tracking beyond security aims.
- Indefinite retention of employee action histories.

### 23.2. Keystroke dynamics and behavioral biometrics

Some technologies use **typing cadence, mouse dynamics, or behavioral biometrics** for session continuity. They generate sensitive data and false positives from accessibility needs, hardware, or usage contexts. If adopted, require:
- Legal basis and disclosures per rules.
- Privacy/security impact assessments.
- Minimizing raw collection; protecting derived features.
- Precision/recall and user-cohort impact reviews.
- Alternatives when users cannot satisfy biometrics.
- Never treating biometric anomalies as proof of guilt or malicious intent.

### 23.3. Fairness and bias controls

A rule like "night login = dangerous" can disproportionately affect shift workers, remote staff, or other time zones. Reduce bias via:
- On-call rosters and approved schedules.
- Per-role/workload baselines.
- Tracking false positives across legitimate use cases.
- Reviews from Security, Privacy, and HR/Legal as applicable.
- Avoiding sensitive attributes as unjustified proxies.
- Providing challenge/review/appeal paths for misblocked users.

### 23.4. Explain decisions without leaking detectors

A stepped-up user might see: "Current activity requires additional verification to protect your account." SOC/auditors see **reason codes, source/event refs, model version, policy owner, and timestamps**. Never expose exact detection thresholds or secret threat intel to arbitrary clients.

### 23.5. Retention and access rights

Signals/features/baselines require:
- Retention periods matching investigative and legal needs.
- Role-based access for analysts/SOC.
- Separation of duties between engine operators and policy approvers.
- Encryption and export auditing.
- Data minimization across cross-border flows.
- Deletion/anonymization once basis ends, subject to valid legal holds/retention.

## 24. Adversarial behavior: attackers can manipulate signals

### 24.1. Evasion via "very normal" behavior

Attackers can:
- Use the already-compromised device/session.
- Operate during normal work hours.
- Ramp request rates slowly.
- Call only APIs the user historically called.
- Blend into batch jobs.
- Abuse accounts with long-standing overprivileged baselines.

Therefore **absence of anomaly does not mean absence of compromise**. Hard policies, least privilege, credential/session bindings, and independent detections remain essential.

### 24.2. Model poisoning

If a risk engine auto-learns from all events:
1. Attacker gradually exports more.
2. Data goes unflagged as suspicious.
3. Baseline creeps upward.
4. Eventually a huge export stops looking anomalous.

Mitigate via:
- Data lineage and model training approvals.
- Excluding known compromise windows.
- Absolute policy thresholds for high-impact actions.
- Bounding baseline drift rates.
- Separating production evaluation from training pipelines.
- Canary/challenger models and periodic human reviews.

### 24.3. Alert flooding and feedback abuse

Attackers may flood anomalous events to overwhelm SOC, or spoof signals to lock others out. Counter with:
- Rate limits and event deduplication.
- Alert correlation by campaign/session/identity.
- Confidence scoring and evidence validation.
- Distinguishing DoS/risk-engine attacks from account compromise.
- Authorized manual overrides when necessary.
- Logging analyst/risk-admin actions.

### 24.4. Manipulating source metadata

If endpoints trust `X-Forwarded-For` or client-supplied `deviceId` outside trusted proxies, attackers spoof sources/locations. Accept only headers from **trusted ingress chains** and IdP/MDM-issued bindings, never self-asserted inputs.

### 24.5. Defenders must protect the risk policy itself

A compromised cloud admin might try to:
- Alter score thresholds.
- Delete signal rules.
- Disable the model runtime.
- Alter historical audits.
- Permanently allowlist an account.
- Edit source-to-identity mappings.

**Policy/model/allowlist changes** require proportionate **independent approvals, immutable audits, JIT/PAM, and integrity monitoring**.

## 25. Failure modes and handling signal unavailability

### 25.1. Risk of fail-open

An API with logic:

~~~text
try:
    risk = riskService.score(request)
except Timeout:
    return PERMIT
~~~

If an attacker forces `riskService` timeouts, every sensitive action passes via **fail-open**. This is a dangerous flaw wherever risk checks are mandatory.

### 25.2. Fail-safe does not mean blocking all work

An impact-tiered policy:

| Action/context | Risk service unavailable | Suggested handling |
|---|---|---|
| Read already-permitted public content. | Low impact. | Continue under baseline policy and log degraded mode. |
| Read internal tickets. | Medium impact. | Step-up/monitor or restrict per policy. |
| Export sensitive data. | High impact. | Deny/review/step-up if mandatory signal missing. |
| Grant GlobalAdmin or mint privileged secret. | Critical impact. | Never skip hard authorization; require approval/JIT. |
| Recover failing IdP/PAM. | Recovery path has dependency failure. | Use dedicated **pre-designed break-glass** with custody and post-review. |
| Critical service-to-service job. | Availability critical. | Scoped/time-bounded grace/degraded policy, monitor and reconcile. |

**These are directional examples, not universal policies.** Enterprises must define mandatory vs optional signals, degraded-mode bounds, and incident responses.

### 25.3. Never default all missing signals to a single number

~~~text
Bad:
  missing riskScore -> 0 (low)
  missing device posture -> trusted

Better:
  riskEvaluation.status = UNAVAILABLE
  devicePosture.status = UNKNOWN
  evaluateDegradedPolicy(action, resourceSensitivity, subjectType)
~~~

### 25.4. Recovery without breaking SoD/availability

Break-glass accounts built to fix the IdP cannot depend entirely on the failing IdP. Yet never auto-Permit all admin APIs when the risk engine drops. Prepare **separate recovery authority, scoped access, credential custody, offline alerts/evidence, and post-use rotation/verification**.

## 26. Signal taxonomy and sample JSON event

A normalized event might look like:

~~~json
{
  "signalId": "sig-2026-11588",
  "signalType": "FAILED_LOGIN_THEN_SUCCESS",
  "subject": {
    "identityId": "person-2048",
    "identityType": "HUMAN",
    "accountRef": "idp-user-9008"
  },
  "context": {
    "sessionRef": "session-882",
    "sourceSystem": "idp-prod",
    "resourceRef": "finance-portal",
    "tenantRef": "tenant-vn"
  },
  "observation": {
    "windowStart": "2026-11-23T09:00:00+07:00",
    "windowEnd": "2026-11-23T09:10:00+07:00",
    "failedLoginCount": 7,
    "successCount": 1,
    "baselineVersion": "auth-baseline-v5",
    "confidence": "MEDIUM"
  },
  "provenance": {
    "eventRefs": ["evt-1001", "evt-1002", "evt-1008"],
    "eventTime": "2026-11-23T09:08:00+07:00",
    "receivedAt": "2026-11-23T02:08:04Z",
    "schemaVersion": "behavior-signal-v2"
  },
  "lifecycle": {
    "subjectState": "ACTIVE",
    "assignmentRef": "finance-analyst-2026"
  },
  "privacy": {
    "classification": "SECURITY_TELEMETRY",
    "retentionPolicyRef": "security-signals-policy"
  }
}
~~~

**This is internal illustrative JSON**, not a standard OAuth/SCIM/IdP schema or universal risk-score exchange protocol. `confidence` values must be defined/measured; do not infer `MEDIUM` equals a specific probability.

### 26.1. Risk decision events must be separate

~~~json
{
  "decisionId": "risk-dec-2026-992",
  "subjectIdentityId": "person-2048",
  "sessionRef": "session-882",
  "requestedAction": "finance:report.export",
  "targetResourceRef": "finance-reports-vn",
  "decision": "STEP_UP",
  "reasonCodes": [
    "AUTH_FAILURE_BURST",
    "UNFAMILIAR_CLIENT_CONTEXT",
    "SENSITIVE_EXPORT_REQUEST"
  ],
  "risk": {
    "score": 67,
    "scale": "EXAMPLE_0_100",
    "modelVersion": "risk-engine-v4",
    "featureFreshness": "CURRENT"
  },
  "policy": {
    "policyVersion": "iam-conditional-access-v9",
    "entitlementCheck": "PASSED",
    "soDCheck": "PASSED",
    "requiredAssurance": "PHISHING_RESISTANT_MFA"
  },
  "enforcement": {
    "status": "PENDING",
    "targetRef": "finance-portal"
  },
  "audit": {
    "evaluatedAt": "2026-11-23T09:08:10+07:00",
    "correlationId": "request-2026-9192"
  }
}
~~~

`STEP_UP` is a **decision**; `enforcement.status=PENDING` reminds us the target app has not necessarily succeeded yet. Require **challenge succeeded/failed, action permitted/denied, session revoked** events and target evidence before closing cases.

### 26.2. Avoid storing sensitive content

Never log raw passwords, OTPs, full access tokens, refresh tokens, client secrets, private keys, or full session cookies. For exports, use **bytes/count/classification/resource references** instead of data payloads. Audit pipelines need integrity, access controls, and retention.

## 27. Pseudocode: signal generation and scoring pipeline

~~~text
function evaluateBehaviorRisk(request, trustedNow):
    identity = resolveAuthoritativeIdentity(request.subject)
    if identity missing or identity.state != ACTIVE:
        return DENY(reason="IDENTITY_INACTIVE")

    if not entitlementAllows(identity, request.action, request.resource):
        return DENY(reason="MISSING_ENTITLEMENT")

    if mandatorySoDConstraintViolated(identity, request):
        return DENY(reason="SOD_POLICY")

    eventWindow = loadNormalizedEvents(
        identity.id,
        request.sessionRef,
        requiredWindowFor(request.action)
    )

    quality = evaluateSourceFreshnessAndCompleteness(eventWindow)
    if quality.missingMandatorySignals:
        return degradedModeDecision(request, quality, trustedNow)

    features = computeFeaturesWithCorrectEventTimeSemantics(
        eventWindow,
        identity,
        request.resource,
        trustedNow
    )

    baseline = loadVersionedBaseline(
        identity.id,
        identity.currentAssignment,
        identity.kind
    )

    anomalies = compareFeaturesToBaseline(features, baseline)
    context = loadTrustedRiskContext(request, identity)

    risk = calibratedRiskModel(
        anomalies,
        context,
        request.action,
        request.resource
    )

    decision = policyEvaluate(
        identity,
        request.action,
        request.resource,
        risk,
        quality
    )

    auditDecisionWithSourceRefsAndPolicyVersion(decision)
    return decision
~~~

This is **conceptual pseudocode**, not a standard IAM API. Production systems must handle transaction boundaries, idempotency, model drift, async updates, signed trust contexts, and target-side resource authorization.

### 27.1. Never persist scores as permanent HRIS attributes

`riskScore` varies by **time, session, action, and resource**. Never sync a point-in-time score into HRIS as `departmentRisk` to act as a long-term role. HRIS is authoritative for employment/assignments; the risk engine provides TTL- and condition-bounded evaluations.

### 27.2. Decisions must bind to targets and requests

"Lan passed step-up to view ticket 123" must not let "Lan export payroll for another tenant." If using **risk decision tokens/capabilities**, bind subject, audience, action, resource, session, issuedAt/expiry, and replay controls.

## 28. Illustrative Java: policy prioritizing hard constraints

The Java snippet below illustrates **enforcing business/authorization hard-deny precedence before risk outcomes**. It omits network/IdP integration and **is not a production risk scoring engine**.

~~~java
import java.util.Objects;

public final class RiskGate {
    public enum Decision {
        PERMIT, STEP_UP, RESTRICT, DENY, REVIEW
    }

    public record Input(
            boolean identityActive,
            boolean entitlementValid,
            boolean soDAllows,
            boolean mandatorySignalsAvailable,
            int riskScore,
            boolean sensitiveAction
    ) {}

    public static Decision decide(Input in) {
        Objects.requireNonNull(in, "input");

        // Hard lifecycle, entitlement and non-waivable SoD checks first.
        if (!in.identityActive()
                || !in.entitlementValid()
                || !in.soDAllows()) {
            return Decision.DENY;
        }

        // Missing mandatory signals: no silent "risk=0" fallback.
        if (!in.mandatorySignalsAvailable()) {
            return in.sensitiveAction() ? Decision.DENY : Decision.REVIEW;
        }

        if (in.riskScore() < 0 || in.riskScore() > 100) {
            return Decision.REVIEW; // Invalid model output, not Permit.
        }

        // Training-only thresholds; NOT universal production policy.
        if (in.riskScore() >= 80) {
            return Decision.DENY;
        }
        if (in.riskScore() >= 60) {
            return Decision.RESTRICT;
        }
        if (in.riskScore() >= 30 && in.sensitiveAction()) {
            return Decision.STEP_UP;
        }
        return Decision.PERMIT;
    }
}
~~~

### 28.1. Limitations of the Java demo

- `record` requires a Java version supporting records (e.g., Java 17); this is not automatic Spring Security code.
- Scales/thresholds are illustrative, **uncalibrated, and must not go straight into production**.
- Omits identity binding, signature validation, model calibration, session binding, or full resource-level RBAC.
- `mandatorySignalsAvailable=false` needs **real degraded-mode policies** and recovery paths; the example only demonstrates avoiding fail-open.
- `RESTRICT` must be enforced per action by the PEP; if the PEP cannot enforce it, choose another policy.
- `STEP_UP` must lead to real authentication assurance followed by **re-evaluation** before Permitting.
- Lacks human oversight/appeals and audit code; real systems must add them.

### 28.2. Minimum unit tests

~~~text
Input: active=false, score=0             -> DENY
Input: role missing, score=0             -> DENY
Input: SoD violation, score=0            -> DENY
Input: sensitive=true, missingSignals    -> DENY in demo
Input: score=70, sensitive=true          -> RESTRICT in demo
Input: score=40, sensitive=true          -> STEP_UP in demo
Input: score=20, role valid              -> PERMIT in demo
Input: score=-1                          -> REVIEW
~~~

**Unit tests of decision logic do not prove target enforcement.** Integration tests covering PEPs, token/session lifecycles, and target resource scopes are required.

## 29. Streaming/event processing: at-least-once, duplicates, and time windows

### 29.1. A realistic pipeline

~~~mermaid
flowchart LR
    SRC["IdP / PAM / API / SCIM events"] --> Q["Authenticated event bus"]
    Q --> VAL["Schema + provenance validation"]
    VAL --> DED["Idempotent dedup + identity binding"]
    DED --> WIN["Event-time windows + watermark"]
    WIN --> FEAT["Feature store with TTL"]
    FEAT --> BASE["Versioned baselines"]
    BASE --> RISK["Risk evaluator / policy service"]
    RISK --> PEP["PDP/PEP response"]
    PEP --> AUD["Immutable audit + analyst feedback"]
    AUD --> BASE
~~~

### 29.2. At-least-once delivery and duplicate feature counts

An event retry can produce two messages. Incrementing `failedLoginCount10m` twice inflates risk. Require:
- Unique Event IDs per source/stream.
- Dedup keys and replay tolerance.
- Per-source sequences or ingestion identifiers.
- Watermarks handling late-arriving events.
- Idempotent feature updates.
- Explicit TTLs for the feature store.

Never assume "exactly once" at the broker guarantees **end-to-end exactly-once** across differing producers, consumers, and retries.

### 29.3. Out-of-order arrivals and late evidence

A target API event arriving 10 minutes late might reveal a session already exported sensitive data **prior** to an allow decision. Never rewrite decision history to pretend the detector knew beforehand. Record a **reassessment/correction event**:
- Decision at time T using signals available then.
- Late signal received at T+10.
- Current new decision/remediation.
- Incident scope and reason codes.
- Audit chain preserving both.

### 29.4. Feedback loops must be governed

SOC closing an alert as false positive does not mean all future similar events are safe. Analyst feedback can:
- Label data for training/threshold reviews.
- Suggest scoped/time-bounded exceptions.
- Improve baseline quality.
- Deduplicate alerts within a single incident.

Yet **never permanently auto-allowlist an identity** upon closing a case. Model/policy edits must go through owners/versioned approvals, especially for privileged access.

## 30. Case study A — Login from new device and export request

**Context:** An is a Finance employee holding `FinanceReportsReader` at `finance-portal`. At 08:30, An logs in from an unregistered device over an unusual network. An then requests downloading all reports holding sensitive data.

### 30.1. Classifying each signal

| Observation | Type | Verification needed |
|---|---|---|
| First-seen client/device. | Device context + novelty behavior. | Device registration and trust. |
| IP in unfamiliar region/ASN. | Network context. | VPN/proxy, IP geo reliability. |
| User just failed MFA twice. | Authentication behavior. | MFA method, attempt chain, user report. |
| Bulk export request exceeding baseline. | Application behavior. | Business deadline, report/task authorization. |
| Resource classification = restricted. | Impact context. | Data owner policy. |
| Current role only reads reports, not bulk export. | Entitlement check. | This is a **hard deny** if permission is missing. |

### 30.2. Correct decision

If An **lacks export entitlement**, the API returns **DENY** regardless of risk score. If An holds export rights:
- IdP/API may require phishing-resistant step-up.
- PEP checks user, tenant, scope, report IDs, and policy.
- High anomalies may cap data volume or route exports for review.
- SOC can cross-check incident/change calendars and user verification.
- Audits store sources, decisions, enforcement, and follow-up.

### 30.3. What not to conclude

"An is abroad so definitely hacked" is an overreach: the IP could sit behind a VPN. "An passed MFA so every export is valid" is also wrong: MFA is **authentication assurance**, not data authorization.

### 30.4. If it is a false positive

An was assigned to export reports ahead of an audit deadline. Security verifies approval, grants scoped time-bounded `export` entitlement, logs a valid exception if needed, and updates context/baselines under control. **Never allowlist all future behavior** or disable MFA for the entire Finance group.

## 31. Case study B — Mover retains production access via direct grant

**Context:** Binh used to be an SRE, using `ProductionOperator` regularly. HRIS moves Binh to Support at 09:00. IAM removes the Ops group at the IdP, yet a **direct role assignment** in the cloud remains unremoved.

### 31.1. Signals

- HRIS `MOVER_EFFECTIVE` at 09:00.
- IdP group `SRE-Production` removed.
- Cloud API `service:restart` invoked at 09:20 by Binh's principal.
- Behavior engine sees the action as **very familiar** per old baseline.
- SCIM/connector target readback still shows the direct permission.

### 31.2. Analysis

A detector relying purely on **historical statistics** can miss the risk. Yet **HRIS assignment `effectiveAt`** eliminates the basis for Ops rights. Actions needed:
1. Hard lifecycle/role policy blocks no-longer-permitted actions.
2. IAM/IGA reconciles **direct grants, nested roles, and resource policies**.
3. Revoke active PAM/JIT eligibility/sessions/tokens where relevant.
4. Assess actions executed after cutoff.
5. Reset baseline for the Support role.
6. Log exact event sources, readbacks, and remediation.

### 31.3. Lesson

**Behavior signals cannot replace desired-state entitlement reconciliation.** For Movers, what used to be normal can become unauthorized the instant the change takes effect.

## 32. Case study C — Exposed OAuth client secret, shifting workload behavior

**Context:** `billing-etl-prod` is a valid job using OAuth Client Credentials to update summary tables nightly. A client secret leaks into CI logs; afterward the AS records token requests from an unapproved runner source.

### 32.1. Machine identity behavioral signals

- Client starts requesting tokens off-schedule.
- Token endpoint observes a new source network/runner.
- Valid `grant_type=client_credentials` yet call pattern breaks contract.
- API requests spike and hit a different resource.
- A request asks for a more sensitive scope.
- Vault secret read event coincides with the CI incident.

### 32.2. Response procedure

- Identify client ID, owner, secret version, allowed grants/scopes.
- Cross-check AS logs, runner trust, workload ID, and target API actions.
- Contain: revoke/rotate secret, restrict token issuance and permissions per incident playbook.
- If the attacker compromised a runner, remediate compromised runtime/issuer trust; rotation alone is insufficient.
- Inspect issued tokens, refresh/access sessions, and resource authorization.
- Keep the valid job running via new credentials/safe cutover where feasible.
- Read back confirming the old secret is rejected and target rights match desired state.
- Notify owner, Security, and log audit evidence.

### 32.3. Do not confuse human creator with runtime actor

Whoever created the OAuth client may have already departed. Token requests still represent the **machine principal**, not proof that person sent them. Attribution requires runtime/CI/cloud telemetry and actual evidence. However, that person having read access to the secret is an **exposure investigation lead**, not proof of personal culpability.

## 33. Case study D — Unusual PAM JIT during a valid incident

**Context:** An on-call SRE activates privileged JIT at 02:00 to recover a cluster. Detectors alert "off-hours" and "rare GlobalAdmin use."

### 33.1. Why not simply auto-lock?

- Night shift is a valid schedule.
- Incident severity is high.
- Break-glass/JIT may be the only path to resolve the outage.
- Locking the account prolongs recovery time.
- Yet GlobalAdmin still carries major impact and needs strict auditing.

### 33.2. Appropriate procedure

1. Verify incident ID, on-call roster, and owner.
2. Verify approved emergency authority/approval route.
3. Activate only minimal roles/actions with explicit bounds.
4. Enforce PAM/JIT session logging and source/device trust.
5. Monitor anomalous commands/role modifications.
6. Upon incident closure, revoke sessions/grants/tokens/credentials per policy.
7. Run independent post-use review and target readback.
8. If anomalies exceed even incident scope, open investigation/containment.

### 33.3. Resolving the conflict

**Risk-based access must not sacrifice availability by locking designed emergency paths**, nor assume "open incident ⇒ all actions safe." Combine **business context, least privilege, time-bounded authority, and independent auditing**.

## 34. Case study E — Leaver retains an active SaaS session

**Context:** HRIS emits Leaver for Cuong at 17:00. IdP disables at 17:02, SCIM target returns HTTP 204 at 17:03; yet a pre-existing SaaS local session executes an action at 17:15.

### 34.1. Two common mistakes

1. IAM reports offboarding complete based solely on IdP/SCIM responses.
2. The behavior engine watches only new sign-in events; the old session never re-authenticates, so **no auth anomaly fires**.

### 34.2. What must be checked?

~~~text
HRIS:         LEAVER effectiveAt 17:00
IdP:          DISABLED at 17:02
SCIM:         HTTP 204 at 17:03
SaaS app:     ACTIVE_SESSION at 17:15
Target API:   SENSITIVE_ACTION PERMITTED at 17:15
IAM closure:  REMEDIATION_REQUIRED
~~~

- Disable app-local sessions and revoke refresh/access tokens as supported.
- Remove direct grants/nested group memberships.
- Reconcile source-of-authority and dynamic re-provisioning.
- Negative-test a safe action within authorized bounds.
- Investigate post-cutoff actions and open an incident if needed.
- Mark `VERIFIED_CLOSED` only once actual access is blocked per policy.

### 34.3. What role do behavior signals play?

An **"activity after Leaver effectiveAt"** signal is a valuable detection, yet **never wait for it** before revoking. Hard JML triggers must operate independently; signals help measure residual access, uncover bypass paths, and catch post-cutoff usage.

## 35. Case study F — Burst of failures due to application bug, not attack

**Context:** A new release causes an app to send refresh-token requests with old credentials. The AS logs massive `invalid_client` errors, and the risk engine alerts brute force against `orders-service-prod`.

### 35.1. Common misdiagnosis

"10,000 failures must mean a credential attack" ignores retry loops. Check:
- Deployment/change timeline.
- Client ID and credential version reference.
- Error category `invalid_client` vs network retries.
- Source runner and workload identity.
- Token requests per unique business operation.
- Recent rotations/expirations.
- AS logs and health metrics.

### 35.2. Proper response

If it is a deployment bug, fix credential propagation/retry policies and ensure the old secret stays revoked as planned. Never turn off the entire detector or allowlist all `invalid_client` errors for the service. Retain rules detecting **requests from outside valid runtimes** and alert on high-privilege app-only grants.

### 35.3. Lesson

**Quality of context** matters as much as feature count. Low-precision signals create **alert fatigue**, making it harder for SOC to spot real incidents.

## 36. Test matrix for behavior signals and risk-based access

| Test | Scenario | Expected outcome |
|---|---|---|
| **T1 — Known activity** | Active user, matching role, normal session. | Permit within scope; minimal decision logged. |
| **T2 — Missing entitlement** | Low score, yet lacks export permission. | Deny via AuthZ; no new role granted. |
| **T3 — Leaver** | Effective HRIS Leaver, score 0. | Hard deny/revoke per JML. |
| **T4 — Mover** | User was OpsAdmin, now different role. | Baseline epoch updated; old grant revoked. |
| **T5 — Joiner cold start** | First-time device/app, valid onboarding. | No blanket deny; use peer/business context. |
| **T6 — MFA fatigue** | Multiple prompts then one approval. | Step-up/incident assessment per risk. |
| **T7 — Failed-success sequence** | Login failures then success from same source. | Signal emitted properly; no auto-conclusion of compromise. |
| **T8 — Unreliable geo** | VPN shifts location in minutes. | Contextual uncertainty; avoid auto-convicting. |
| **T9 — Token replay** | Old JWT used after risk revocation. | Measure target enforcement/revocation lag, remediate. |
| **T10 — Missing signal** | EDR offline, high-impact export requested. | Degraded policy; never missing→trusted. |
| **T11 — PDP timeout** | Risk service unavailable. | Never fail-open privileged actions. |
| **T12 — Recovery** | IdP/PAM outage requiring break-glass. | Independent emergency path with scope/custody/audit. |
| **T13 — Dynamic baseline poisoning** | Exports creep upward over weeks. | Hard rules/drift monitoring still catch misuse. |
| **T14 — Peer mismatch** | SRE compared to administrative staff. | Avoid unsuitable cohorts. |
| **T15 — Duplicate events** | Broker replays a login failure. | Idempotent feature counts. |
| **T16 — Late event** | SCIM audit arrives late. | Reassessment event; never rewrite history. |
| **T17 — Clock skew** | Event time skewed from collector. | Time provenance and sequence preserved. |
| **T18 — OAuth workload** | Client credentials from untrusted runner. | Alert/contain with issuer/subject/runner context. |
| **T19 — RPA batch** | Robot clicks fast on valid schedule. | Baseline by bot contract; avoid human anomaly false positives. |
| **T20 — Shared credential** | Two jobs share one key. | Do not attribute specific actor lacking sufficient attribution. |
| **T21 — API tenant change** | User/service calls unauthorized tenant. | Resource-level deny despite low score. |
| **T22 — Sensitive PAM action** | Privileged role edits audit policy. | JIT/approval/SoD; high-impact monitoring. |
| **T23 — JIT extension** | Repeated renewals without incident. | Risk/expiry review; no standing privilege. |
| **T24 — Risk rule modified** | Admin lowers threshold without approval. | Policy change audit + independent approval alert. |
| **T25 — Feedback abuse** | Analyst closes alert to create perpetual allowlist. | Feedback review, scoped exceptions/expiries. |
| **T26 — False positive appeal** | Legitimate user blocked. | Recovery/appeal path, outcome feedback. |
| **T27 — Resource classification** | Same request to restricted vs public data. | Impact-aware policy/decision. |
| **T28 — Low-confidence signal** | Lone geo anomaly without corroboration. | Step-up/review per risk; never auto-conclude hack. |
| **T29 — Source integrity** | Attacker alters logs to hide requests. | Tamper/gap detection, cross-source reconciliation. |
| **T30 — Session binding** | Step-up completed for action A, reused for different action B. | Re-evaluate action/resource policy. |
| **T31 — Post-deprovision activity** | Leaver token still calls API. | Residual access incident, target readback. |
| **T32 — Privacy** | Signal pipeline logs plaintext OTP/token. | Validation fails; redaction/containment. |
| **T33 — Model score invalid** | Risk model returns NaN/negative/missing. | Error/degraded policy; never default Permit. |
| **T34 — Target lacks restriction** | PDP returns RESTRICT yet API only knows Permit/Deny. | Explicit fallback policy; never claim enforced. |
| **T35 — Rotated machine secret** | API still 200 via cached token after V2 rotation. | Token acquisition/old-secret rejection tested separately. |
| **T36 — Archived event** | Risk score recomputed after model update. | Preserve original decision + model/rule version; never rewrite audits. |

### 36.1. Testing across three layers

- **Detection tests:** signals/baselines match event inputs, duplicates, and late arrivals.
- **Policy tests:** hard constraints un-bypassable, sensible thresholds/step-up/restrict.
- **Enforcement tests:** targets actually block/reduce rights; old tokens/sessions handled.

A unit test on a risk model **does not prove effective application access** is protected.

### 36.2. Use synthetic tests instead of real private data

In integration testing, generate authorized synthetic identities, sessions, and events. Never download real customer datasets or replay production tokens to "test exfiltration detectors." Production testing requires scope/runbooks/approvals using non-destructive negative tests where appropriate.

## 37. Evaluating effectiveness: precision, recall, calibration, and drift

### 37.1. Detection metrics

| Metric | Meaning | Limitations |
|---|---|---|
| **Precision** | Among positive-flagged alerts, how many are confirmed per labels? | Labels may be missing/unrepresentative. |
| **Recall** | Among known real incidents, how many did the detector catch? | Cannot observe all unseen attacks. |
| **False-positive rate** | Share of legitimate cases flagged. | Define population and action context. |
| **False-negative rate** | Share of missed incidents in evaluation set. | Full reality rarely known. |
| **Alert volume per analyst** | Operational/triage capacity. | Few alerts does not guarantee good security. |
| **Time-to-detect** | From activity to reliable signal/alert. | Clock skew and ingestion lag. |
| **Time-to-enforce** | From risk decision to actual target block. | IdP state can differ from API sessions. |
| **Calibration** | Do risk scores correlate properly with outcomes/risk bands? | Scores are not automatically probabilities. |
| **Coverage by identity type** | Do human/service/privileged/RPA have telemetry and policy? | 100% IdP users omits app-local/cloud NHIs. |
| **Concept/model drift** | Valid behavior and detector performance shift over time. | Schedule changes, releases, attack adaptation. |
| **Challenge success rate** | Share of step-ups succeeded/failed. | Frequent forced MFA degrades experience. |
| **User friction** | Time/challenges disrupting legitimate tasks. | Must weigh alongside security outcomes. |
| **JML residual access** | Activity post-Mover/Leaver `effectiveAt`. | Never wait for signals to revoke. |
| **Reviewer overturn rate** | Auto-decisions reversed by SOC/owners. | Overturns do not always prove model bugs; may reflect missing context. |

### 37.2. Illustrative classification formulas

Given an appropriately labeled evaluation set:

\[
\text{Precision}=\frac{TP}{TP+FP},\qquad
\text{Recall}=\frac{TP}{TP+FN}
\]

Where `TP` is true positives, `FP` false positives, `FN` false negatives. If the denominator is 0, mark the metric **not defined**, never silently filling in 100%.

### 37.3. Do not optimize a single metric alone

Boosting recall by locking every "unusual" activity can cause:
- Helpdesk overload.
- SREs unable to fix incidents.
- Unnecessary RPA/ETL halts.
- Users hunting for security workarounds.
- Analysts ignoring alerts from excessive false positives.

Trade off by **resource impact, workflow criticality, risk tolerance, and human-review capacity**.

### 37.4. Model drift when applications change features

A new release adds an approved bulk-report endpoint. Older detectors may treat every new usage as anomalous. Steps:
1. Tag service deployment/version in telemetry.
2. Track distribution shifts and cohorts.
3. Verify approvals/business tasks.
4. Tune baselines/thresholds under change governance.
5. Replay synthetic cases and regression tests.
6. Retain old model versions for historical audits.

### 37.5. Evaluate NHI/privileged groups separately

Machine clients, PAM sessions, and human web sessions have **distinct base rates and behaviors**. A single blended metric can hide high false negatives in one group. Report precision/coverage separately by identity type, action sensitivity, and target platform.

## 38. Common anti-patterns in behavior-driven access

| Mistake | Consequence | Improvement |
|---|---|---|
| "Login from odd IP ⇒ definite hack." | False positives from VPN/NAT/geo. | Combine session/device/action and confidence. |
| Using low risk scores to bypass missing roles. | Privilege escalation. | Hard RBAC/ABAC/SoD/JML denies before scoring. |
| Leaver User Permitted via familiar device. | Post-offboarding access. | Lifecycle `effectiveAt` overrides baseline. |
| Mover keeps old-role baseline. | Unfounded rights legitimized. | Baseline epochs + entitlement reconciliation. |
| Treating every nightly batch job as suspicious. | NHI/RPA false positives. | Workload contracts, schedules, and owners. |
| Triple-counting correlated "odd IP, odd geo, odd ASN." | Inflated scores. | Feature dependence/correlation control. |
| Failing to monitor missing event sources. | Silent false-low risk. | Freshness/completeness and degraded policies. |
| Allowing all admin actions on PDP timeout. | Fail-open bypass. | Risk-tiered fail-safes + dedicated recovery routes. |
| Marking account "trusted forever" after one MFA. | Stale trust/session hijack. | Assurance TTLs, continuous re-evaluation. |
| Assuming old JWTs revoke immediately on IdP alerts. | Residual API access. | Target enforcement/revocation-lag tests. |
| Using email as cross-system identity key. | Conflating people, especially rehires. | Stable IDs and effective identity bindings. |
| Using client-provided `risk=0`. | Client spoofs trust. | Trusted PDP/context, signed/bound claims. |
| Logging only score without reasons/sources. | Unexplainable and unauditable. | Reason codes, policy/model versions, evidence refs. |
| Treating anomalies as moral judgments. | Unfairness and severe mistakes. | Human review, privacy/fairness controls. |
| Collecting raw keystrokes forever "for better ML." | Privacy/data exposure. | Purpose-limited data minimization. |
| Any analyst freely editing thresholds/allowlists. | Insider bypass/detection tampering. | SoD, approvals, integrity logs. |
| Auto-training on incident activity too. | Baseline poisoning. | Labeled data governance, drift limits. |
| Prompting MFA constantly for every anomaly. | MFA fatigue, disruption. | Risk/action-aware step-up and recovery. |
| Risk dashboard PASS instead of target readback. | False assurance. | Enforce + verify actual access. |
| One score for all actions/resources. | Fails to distinguish public vs sensitive. | Resource-impact-aware policy. |
| Only IdP logs, ignoring app-local sessions and OAuth clients. | Blind spots. | Multi-source target/NHI telemetry. |
| Granting permanent exceptions for all on-call. | Standing privileges. | Scoped/time-bounded exceptions, JIT, and audits. |
| Alert feedback creating global allowlists. | Detector exploitable. | Controlled model/policy changes. |
| Omitting decision version when model updates. | Corrupted historical audits. | Immutable decision history and versioned models. |

## 39. Behavior signal implementation checklist for IAM

### 39.1. Preparing sources and targets

- [ ] Define boundaries: behavior signals vs device/network context vs lifecycle state.
- [ ] Inventory IdP/SSO/PAM/SCIM/API/EDR/HRIS/CI and target audit coverage.
- [ ] Define use cases: credential theft, session hijack, privileged misuse, residual access.
- [ ] Classify human, privileged, service/workload, RPA, and emergency identities.
- [ ] Stable identity bindings and source-of-authority per attribute.
- [ ] Standardize log source/time/receivedAt/schema/correlation IDs.
- [ ] Reject client-provided claims as trusted risk evidence.
- [ ] Implement freshness/heartbeat/gap/duplicate/out-of-order controls.
- [ ] Minimize collected data with privacy/retention reviews.
- [ ] Assign business/risk owners to policies.

### 39.2. Baselines, scores, and policies

- [ ] Justify per-subject/peer/workload contract baselines.
- [ ] Handle Joiner cold-starts and Mover baseline resets.
- [ ] Exclude historical activity no longer valid post-role change.
- [ ] Store baseline/model/feature versions and training provenance.
- [ ] Maintain calibration, false-positive/negative, and drift monitoring.
- [ ] Prevent unchecked double-counting of correlated signals.
- [ ] Enforce hard denies for Leaver, missing entitlements, and mandatory SoD.
- [ ] Align policy to action/resource sensitivity and available controls.
- [ ] Give missing signals UNKNOWN/STALE states, never auto-low-risk.
- [ ] Gate threshold/allowlist edits with approvals/SoD and audits.
- [ ] Define degraded-mode policies for IdP/PDP/risk-service outages.

### 39.3. Enforcement and operations

- [ ] Verify PEPs enforce Permit/Step-up/Restrict/Deny on the exact resource/action.
- [ ] Measure token/session lifetimes and revocation lag at targets.
- [ ] Recheck API/object/tenant permissions when needed.
- [ ] Give PAM/JIT/emergency flows owners, bounds, and independent logs.
- [ ] Link service credentials/owner changes to JML.
- [ ] Trigger Mover/Leaver revocations immediately on effective state, never waiting for anomalies.
- [ ] Run readback/negative tests on revoked target permissions.
- [ ] Ensure risk decision audits include reason/source/model/policy/target/outcome.
- [ ] Operate user step-up/appeal and SOC investigation workflows.
- [ ] Feed security incidents and feedback into governed model improvements.
- [ ] Never mark `VERIFIED_CLOSED` while app sessions/tokens/grants still permit unauthorized access.
- [ ] Periodically test positive, negative, outage, latency, race, and false-positive cases.

## 40. Self-check exercises

### 40.1. Exercise A — Behavior or context?

Classify `failedLoginCount=7`, `deviceCompliant=false`, `resourceSensitivity=critical`, `geoIpCountry=SG`, `department=Finance`, and `employeeState=Leaver` as behavior, context, identity attribute, or hard lifecycle state. Which items must never be treated as "bad behavior" risk solely for having unusual values?

### 40.2. Exercise B — Low risk yet insufficient permissions

A user has a risk score of 9/100 yet lacks `payments:refund`. Can refund permission be granted because the device is verified? State the ordering of hard authorization, risk evaluation, and PEP enforcement.

### 40.3. Exercise C — Joiner cold start

A new employee opens 15 apps during two hours of onboarding on a first-time device. The detector flags 15 new apps as an anomaly. Design onboarding context/peer baselines, MFA, and conditions that should still hard-block.

### 40.4. Exercise D — Mover and old baseline

An SRE moves to Finance yet keeps using a direct production grant. Why is "they have always done this" no basis to Permit? Sketch the JML event, target reconciliation, and baseline epoch.

### 40.5. Exercise E — Leaver still holding access token

IdP disables at 17:00, yet an old access token still calls an API at 17:25. The risk engine detects an anomaly at 17:30. Identify which trigger is mandatory versus which is post-hoc detection, plus the evidence needed to close offboarding.

### 40.6. Exercise F — Impossible travel

A user logs in from two IPs in two countries within 7 minutes. What causes besides account takeover could produce this signal? How would you apply step-up or deny across public, internal, and restricted resources?

### 40.7. Exercise G — OAuth Client Credentials

`billing-etl` normally runs at 01:00, then suddenly requests a token from an unfamiliar runner at 15:00. Why should this not be attributed to the secret's original creator? Design source bindings, token logs, owner handovers, and incident response.

### 40.8. Exercise H — RPA and false positives

Monthly invoice-processing RPA sends 50,000 UI actions per run. How do you separate workload contracts from human behavior baselines while retaining transaction SoD/security monitoring?

### 40.9. Exercise I — Feedback poisoning

An attacker gradually increases request rates daily so the system learns the new level. Propose hard policy boundaries, training data governance, drift monitoring, and independent target audits.

### 40.10. Exercise J — PDP outage

The risk service loses connectivity when a user requests exporting 2 million records, while a service reading only public metadata still runs. Design distinct degraded policies and explain why blanket fail-open or fail-closed are both problematic.

### 40.11. Exercise K — One score, two actions

The same user holds a score of 55/100. They want to view an assigned ticket and want to create a GlobalAdmin credential. Should both receive the same decision? Examine action impact, hard permissions, SoD/PAM/JIT, step-up, and auditing.

### 40.12. Exercise L — Token revocation lag

The AS reports a session revoked at 09:10, yet the API locally verifies a JWT with `exp=10:00`. Explain why an IdP "blocked" dashboard is insufficient, and which request-time authorization/deny/token-TTL mechanisms must be evaluated.

### 40.13. Exercise M — Data minimization

A proposal collects all keystrokes, email contents, and long-term GPS history to find anomalies. Draft a risk/privacy assessment and design a minimal alternative feature set.

### 40.14. Exercise N — SIEM integrity

A detector reports a low score because the IdP feed has been silent for 60 minutes. Distinguish "no failed logins" from "no logs," and propose heartbeats, gap detection, and UNKNOWN handling.

### 40.15. Exercise O — Measuring quality

A new model raises recall from 70% to 85%, yet false positives overwhelm SOC and block emergency workflows. How do you evaluate trade-offs across actions, precision, user friction, recovery availability, and model drift?

### 40.16. Exercise P — Audit case

A user is denied export and Security overrides to meet a deadline. Which fields are required across decision logs, approvals/exceptions, `modelVersion`, reason codes, target enforcement, and post-incident access reviews to ensure traceability?

**Key takeaway:** **Behavior signals** in **Risk-based access** are **observational signals about human or machine identity behavior over time and context**, never standalone verdicts that a subject is trustworthy or dangerous. Separate **raw events → features/baselines → anomalies → risk assessment → policy decision → PEP enforcement**, backed by **identity binding, confidence, freshness, privacy, auditing, and reviews**. In IAM **Joiner–Mover–Leaver**, **employment/assignment/entitlement and SoD hard rules always outrank scores**; risk-based checks only improve detection, step-up, restriction, and response to risky behavior within valid permissions. Across **IdP/SSO, OAuth tokens, SCIM, RBAC/ABAC, PAM/JIT, and service/workload identities**, verify **actual target sessions/tokens/grants** and measure **decision-to-enforcement latency**, avoiding **pretty risk scores while residual access remains usable**.
