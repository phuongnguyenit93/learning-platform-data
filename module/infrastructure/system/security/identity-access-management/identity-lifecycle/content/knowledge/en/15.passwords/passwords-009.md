# Password Spraying: Detecting and Defending Against Multi-Account Password Attacks

In an **Identity and Access Management (IAM)** system, every login account is a point the organization must protect. One common attack pattern is **password spraying**: an attacker tries a small number of likely passwords across many different accounts, rather than concentrating many password guesses against a single account. This distributed approach can evade mechanisms that monitor only per-account failure counts.

This lesson belongs to the **Passwords** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module. The module focuses on identity lifecycle management across **Joiner–Mover–Leaver (JML)**, from user proofing, account creation, and provisioning to review and revocation on role changes. Alongside detecting password spraying, this content connects **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and reducing lingering accounts and residual access.

The objective of this lesson is understanding **risk mechanisms and defensive controls**, not practicing password guessing or testing logins on unauthorized accounts.

After this lesson, learners will be able to:

- Explain password spraying and distinguish it from brute-force password guessing, credential stuffing, and ordinary mistyped logins.
- Read IdP/SSO authentication logs and spot signals of **multiple identities targeted**, even when request sources rotate.
- Design defense-in-depth using phishing-resistant MFA, passwordless methods, password policy, request throttling, risk management, and stale-account controls.
- Build workflows for alerting, severity triage, investigation, session/token handling, and safe account recovery.
- Assess how password spraying affects Joiner, Mover, Leaver, privileged accounts, and service accounts.

## 1. What Is Password Spraying?

**Password spraying** is a form of unauthorized authentication probing where an attacker tests **one or a few predictable passwords** across **many account names** to find accounts with weak or commonly shared passwords. Its defining signature is a **pattern of failures spread broadly across many identities**, rather than a high failure count on a single account.

Analytical example: an IAM system observes wrong-password events across many employee accounts over a period; later, one account logs an anomalous success and is prompted for an additional authentication factor. This signal **could** indicate password spraying, or it could result from a misconfigured app, a shared NAT source, or a coordinated password change. Investigation is required rather than jumping to conclusions from a single statistic.

### 1.1. Comparing Attack Types and Incidents

| Phenomenon | How Failures Typically Appear | Defensive Distinction |
|---|---|---|
| **Password spraying** | Many accounts log wrong-password errors, each with perhaps only a few attempts. | Detect by **breadth of identities**, campaign patterns, and involved sources/apps. |
| **Brute-force password guessing** | One or a few accounts receive many consecutive attempts. | Throttle by account, session, and source; track attempt counts and automation behavior. |
| **Credential stuffing** | Leaked username/password pairs are replayed on another service. | Prevent password reuse, detect leaked credentials, and require MFA. |
| **Legitimate login failure** | Users mistype, changed passwords, or an app caches old credentials. | Distinguish using device context, source, identity count, change history, and app. |
| **Integration error** | Many accounts fail from one misconfigured app or connector. | Correlate with deployment events, service accounts, and IdP status. |

These categories are not mutually exclusive. An incident may begin by testing passwords across many accounts and then shift into unauthorized access on a specific account. Classification guides control selection and investigation, not rigid labeling of every log entry.

### 1.2. Why Does This Attack Matter?

A policy that locks an account only after many wrong attempts may miss **many accounts each failing only a couple of times**. Furthermore, logins may flow through the IdP, VPN, legacy apps, email portals, and other protocols. If each system observes independently without aggregating signals, the organization's risk visibility fragments.

Password spraying can also cause harm beyond account takeover: mass employee lockouts under rigid lockout policies, helpdesk overload, false alerts, and work disruption. Responses must therefore balance **security** and **service availability**.

## 2. From Identity to Access: Which Layer Does the Attack Touch?

To understand the impact, distinguish:

1. **Identity/Subject:** the person or workload IAM manages, typically with a stable subject ID.
2. **Account:** the sign-in object at an IdP or application.
3. **Credential:** authentication proof such as password, passkey, certificate, or API key.
4. **Authentication:** the process of proving control over an identity.
5. **Session/Token:** state or bearer artifact issued after an authentication/authorization flow.
6. **Authorization:** deciding what a user may do under **RBAC**, **ABAC**, groups, or direct grants.

Password spraying targets **password credential verification**. If a password matches and no other barrier exists, the adversary may clear the authentication step. Ultimately, however, impact depends on account status, MFA, conditional access, issued tokens, and application permissions.

**One successful password check does not necessarily mean a completed login:** the IdP may still prompt for MFA or deny due to device/risk policies. Conversely, if a legacy app allows password-only access without IdP MFA, modern SSO protections may not cover that path.

### 2.1. Login Paths to Inventory

| Access Path | Log/Control Source | Characteristic Risk |
|---|---|---|
| **Apps via IdP/SSO** | Sign-in logs, MFA, and Conditional Access at IdP; app logs. | Device, session, and policies can affect final outcome. |
| **VPN / remote access** | VPN/RADIUS gateways; IdP if integrated. | Different authentication path from web apps; verify MFA separately. |
| **Apps with local passwords** | Application's own logs, account admin APIs. | May bypass central MFA or lockout policies. |
| **Directory / on-premises** | Directory authentication, federation, and gateway logs. | Older protocols or linked systems lacking centralized visibility. |
| **Email and legacy sync services** | Protocol logs and associated app logs. | Some paths use authentication mechanisms distinct from interactive sign-in. |
| **APIs using passwords or basic authentication** | API gateway, resource server. | Evaluate replacing with appropriate application authentication. |

Never assume all password spraying flows through the IdP. Target systems may retain separate accounts, and **blocking at SSO** does not prove all password-probing paths are closed.

## 3. Detection Signals in Authentication Logs

Password spraying does not emit a single log line labeled "attack." It is normally detected via **event combinations, cross-account relationships, and operational context**.

### 3.1. Log Fields to Collect

| Log Field | Defensive Use |
|---|---|
| **eventId**, **correlationId**, **requestId** | Trace an authentication session or tie back to application logs. |
| **occurredAt**, **ingestedAt** | Know when authentication occurred and when SIEM ingested it; spot delayed logs. |
| **subjectId/accountId** | Count targeted accounts accurately; avoid relying on mutable emails. |
| **result / reasonCode** | Distinguish wrong password, non-existent account, MFA failure, lockout, or policy denial. |
| **authenticationProtocol / applicationId** | See which auth paths and apps receive high request volume. |
| **sourceIp**, network/ASN info where permitted | Correlate by source while accounting for NAT, proxies, and VPNs. |
| **deviceId / clientApp / userAgent** | Add device, client app, and automation context; never treat user agent as hard proof. |
| **MFA / conditional access outcome** | Know how far the password progressed and whether extra protections held. |
| **sessionId / token issuance metadata** | Trace created sessions and post-auth actions if any. |
| **accountLifecycleState** | Distinguish active Employee, pending-activation, Leaver, or orphaned accounts. |

**Never log tried passwords**, token values, cookies, or MFA codes. Defense does not require collecting raw credentials; outcomes and metadata suffice for correlation.

### 3.2. Prominent Signals

- **Many accounts experience wrong-password errors** within the same timeframe, sharing source, protocol, client, or campaign traits.
- **One source interacts with many identities**, departing from a normal device/user baseline.
- **Non-existent or departed accounts** are also probed, suggesting stale or externally harvested identity lists.
- **Successful sign-in or MFA completion following failures across many accounts**, warranting priority user and session verification.
- **Same campaign appearing across multiple apps** or protocols, particularly paths lacking modern auth controls.
- **Timing outside organizational norms**, unmatched by onboarding, sync, or maintenance activity.

Any single signal is a **suspicious indicator**, not proof of takeover. Confirmation requires combining device status, MFA events, IP history, actual account usage, and recent configuration changes.

### 3.3. Desired Alert Output

Rather than merely stating "20 failed logins," a useful alert should state:

> Within an observation window, multiple accounts in the same IdP scope logged wrong-password failures linked by source or client traits. Inspect subsequent successful sessions, non-MFA authentication paths, and departed accounts.

Output should list account IDs, timestamps, outcomes, sources, and confidence levels under proper access controls. Explain **why this pattern deviates from baseline**, not just a standalone number.

## 4. Detecting by Breadth Rather Than Per-Account Failure Counts

### 4.1. A Consolidated Log Example

The table below shows **simplified data for defensive training**:

| Time | Account ID | Source | Outcome | Notes |
|---|---|---|---|---|
| 08:10 | user-A | source-X | Wrong password | Shared app auth flow. |
| 08:11 | user-B | source-X | Wrong password | Different account, same source context. |
| 08:12 | user-C | source-X | Wrong password | Insufficient on its own. |
| 08:15 | user-D | source-X | Wrong password | Multiple identities impacted. |
| 08:17 | user-E | source-X | Wrong password | Needs correlation with system events. |
| 08:20 | user-C | source-X | MFA prompted | Must verify final authentication result. |

The example is not meant to prescribe probing cadences; timestamps and accounts are hypothetical to illustrate **reading logs across multiple subjects**. Analysts must check whether `source-X` is an office NAT or an authorized application.

### 4.2. Defensive Analytical Query Pattern

An analysis typically groups **wrong-password** events by source and time window, then counts **distinct identities**. The SQL pseudocode below is vendor-neutral across SIEM products:

~~~sql
-- Illustrative defensive query on normalized authentication events.
-- window_start and window_end are supplied by the detection pipeline.
SELECT
    source_group,
    application_id,
    COUNT(*) AS wrong_password_events,
    COUNT(DISTINCT subject_id) AS distinct_subjects,
    MIN(event_time) AS first_seen,
    MAX(event_time) AS last_seen
FROM normalized_authentication_events
WHERE event_time >= window_start
  AND event_time < window_end
  AND result_code = 'INVALID_PASSWORD'
GROUP BY source_group, application_id
HAVING COUNT(DISTINCT subject_id) >= configured_unique_subject_threshold;
~~~

This is **defensive analytical logic**, not a copy-paste query for every SIEM. In practice:

- **source_group** must be carefully defined: a single IP may represent an entire office behind NAT; multiple IPs may belong to one campaign.
- **configured_unique_subject_threshold** must be tuned to baseline, tenant size, network, and sensitivity; no universal threshold fits every system.
- Ensure **result_code** genuinely means wrong password. IdPs use distinct codes, and "authentication failed" might mean MFA, policy, or network errors.
- Join logs on **stable subject IDs**, account mapping versions, and accurate time semantics.
- Workflows must continue tracing **anomalous successes and issued sessions**, never stopping at failure counts.

### 4.3. Limits of Grouping by a Single IP

An IP is not a human identity. One IP can represent:

- Many employees behind corporate NAT or VPN.
- A legitimate proxy/gateway for a centralized app.
- An Internet access source whose address changes over time.

Thus, **high failed accounts from one IP** is not automatically an attack. Conversely, tracking only one IP can miss related events distributed across many sources. Combine **timing, tenant, application, protocol, device, behavioral consistency, and access history**.

### 4.4. Distributed and Slow-Moving Activity

Some suspicious activity spreads across many sources or occurs sparsely over long periods. Detectors should use **multiple observation windows**, maintain campaign correlation, compare against organizational baselines, and weight post-anomaly successes more heavily.

Avoid relying on a single rigid threshold or one fixed cadence description. Event correlation must be validated so legitimate users aren't falsely merged into one alert or personal data overexposed.

## 5. Common Sources of False Alarms

| Legitimate Phenomenon | Resemblance to Password Spraying | How to Distinguish |
|---|---|---|
| **Bulk password changes** | Many users type their old password. | Cross-check announced rollouts, devices, and subsequent successes. |
| **App caching stale credentials** | Many accounts retried from one connector or app. | Check owner, integration service accounts, deploy logs, and connector logs. |
| **Office behind NAT/VPN** | One IP emits failures from many users. | Compare device/user behavior, internal networks, and normal work patterns. |
| **IdP or MFA policy outage** | Auth errors spike broadly. | Classify exact error codes and check service health. |
| **Delayed directory sync** | New or renamed users fail to sign in. | Correlate with Joiner/Mover and account states in IdP/SCIM. |
| **Authorized security testing** | Multiple accounts show unusual auth events. | Confirm authorized scope/team; never ignore blindly if abuse signs appear. |

Investigations must use **verifiable evidence** rather than automatically whitelisting all internal IPs or familiar app names. Legitimate accounts can still be compromised and abused from trusted environments.

## 6. Layer-One Defense: Reducing the Value of Predictable Passwords

### 6.1. Secure, Usable Password Policy

Policies should aim for **sufficiently long, unpredictable, uncompromised passwords**, rather than enforcing superficial patterns like alternating uppercase, symbols, or arbitrary periodic rotation regardless of risk.

Valuable controls typically include:

1. Encourage **long, unique passwords per service**, supporting password managers to prevent reuse.
2. Check new passwords against **common, predictable, or breached** lists using approved, data-protecting methods.
3. Never use **shared default passwords** for batches of Joiner accounts.
4. Never let helpdesk reveal original passwords or rely on easily guessed security questions.
5. Protect password verifiers with a salted password hashing algorithm and appropriate cost parameters, such as Argon2id if supported.
6. Provide change/reset mechanisms upon signs of exposure or takeover, with verified recovery workflows.

**Proper password hashing protects the credential database**, yet does not directly stop password spraying at the login screen. They are two separate layers: one limits database-breach fallout, the other curbs online password guessing.

### 6.2. Blocking Known-Weak Passwords at Setup and Reset

Password spraying exploits the likelihood that multiple users choose the same predictable passwords. Setup/recovery steps should reject candidates in common or breached sets per policy and safe lookup mechanisms.

Never log rejected passwords to "analyze trends," as that creates another exposable secret store. Store **rejection reason codes** and aggregate counts without keeping password values.

## 7. Layer-Two Defense: MFA, Passkeys, and Phishing-Resistant Authentication

**MFA** stops someone who guessed a password from using the account unless they can prove the remaining factor. However, protection levels differ by method:

| Method | Effect Against Password Spraying | Caveats |
|---|---|---|
| **Password-only (single factor)** | Relies entirely on password strength and auth protection. | High risk if a password is guessable. |
| **Password + SMS/TOTP OTP** | Adds a factor if the password is guessed. | Codes can be phished in real time; protect recovery and OTP channels. |
| **Password + push** | Can stop completion if the user denies it. | Risk of MFA fatigue; use context, number matching, or appropriate mitigations. |
| **Passkey/WebAuthn** | Public-key authentication bound to relying party/origin; does not rely on guessable passwords. | Control enrollment, recovery, devices, and user-verification policies. |
| **Hardware security key** | Provides strong phishing-resistant auth for sensitive cases. | Manage backup keys, lost devices, and recovery procedures. |

**Passwordless**, especially properly deployed phishing-resistant methods, drastically shrinks the password-spraying surface on paths that no longer accept passwords. Ensure **older login paths, legacy protocols, and recovery flows** do not inadvertently allow fallback to weak passwords.

### Step-Up Authentication for High-Risk Actions

When users sign in from risky contexts or request privileged operations, applications can require **step-up authentication** via an appropriate method. Policies should weigh device signals, risk level, roles, permissions, and access origin. This is supplementary, not a substitute for fixing a vulnerable password-only authentication path.

## 8. Layer-Three Defense: Request Throttling and Adaptive Response

Systems should limit invalid password attempts, yet **must not think solely in terms of hard-locking individual accounts**. An adversary generating failures can cause denial of service to legitimate users if lockouts trigger too easily.

Combined controls:

- **Rate limiting/throttling:** controlled throttling by account, source, session, application, and other risk signals.
- **Smart lockout/adaptive protection:** consider history and context to reduce false lockouts of legitimate users, per IdP capability.
- **Risk-based access:** require extra verification or restrict sessions on corroborated risk signals.
- **Policy centralization:** favor IdP and MFA paths; retire legacy methods lacking commensurate protection when feasible.
- **Campaign-based monitoring:** detect many accounts targeted even when each account sees few failures.
- **Protecting sensitive accounts:** admins, break-glass, and high-privilege services need special controls, avoiding single-factor password reliance.

### Avoid Turning Lockout Policies into Outages

A policy that auto-locks every account appearing in an alert can lock out swathes of employees. Steps:

1. Assess confidence and affected systems.
2. Prioritize **blocking suspicious sources/behaviors** or stepping up authentication per permitted architecture before mass lockouts.
3. Lock accounts only with solid grounds and procedures, especially for privileged, executive, and service accounts.
4. Maintain recovery support without lowering identity-proofing standards.
5. Monitor operational impact and false positives after applying controls.

No single lockout/rate-limit threshold fits every organization. Settings must be tested against baselines, IdP capabilities, account types, and service availability goals.

## 9. Layer-Four Defense: Consolidating IdP, SSO, and Legacy Apps

An organization might require MFA on SSO while still leaving a local-password app or gateway with weaker policies. To shrink the password-spraying surface:

1. **Inventory all authentication paths**: IdP, VPN, email, internal apps, SaaS, directories, APIs, and legacy protocols.
2. **Consolidate policies at the IdP where suitable**, favoring SSO and phishing-resistant methods.
3. **Disable or replace legacy authentication** incapable of MFA and risk controls, on a schedule keeping operations running.
4. **Collect logs from non-SSO systems** and feed them into the same detection/correlation engine.
5. **Reconcile accounts and status from SCIM/APIs**, never assuming disabling at the IdP locks all local accounts.
6. **Verify policies at resource servers** so stale sessions/tokens retain no access after account or entitlement changes.

**SCIM** primarily manages Users and Groups between systems; it **does not inherently provide MFA** and is not a password-spraying detector. SCIM helps curb orphaned accounts by propagating disabled states, yet authentication and login controls must be assessed separately.

## 10. Password Spraying in Joiner–Mover–Leaver

### 10.1. Joiner: Avoid Making New Accounts Predictable Targets

New accounts may be provisioned before the start date, and usernames/emails can often be guessed from naming conventions. Using shared temporary passwords or weak activation flows exposes accounts even before employees start work.

Joiner flows should:

- Pull identities from HRIS or authoritative sources, verifying the right person and effective date.
- Create accounts in an appropriate state; never enable business permissions early simply because an account was pre-provisioned.
- Avoid shared default passwords; let users enroll credentials through verified channels.
- Enforce MFA/phishing-resistant methods per policy from the first valid activation.
- Monitor unusual login attempts on accounts before their start date.
- Reconcile IdP and target apps to detect accounts activated prematurely.

### 10.2. Mover: Role Changes Can Shift Risk Levels

When employees switch departments, change managers, or take privileged duties, existing accounts may keep valid credentials. Still, policy must:

- Review MFA or step-up requirements for new duties.
- Revoke unnecessary entitlements per RBAC/ABAC, especially admin rights and sensitive data.
- Check secondary accounts, credentials saved in automation tools, and apps with local passwords.
- Review already issued sessions/tokens carrying old permissions; never swap directory groups and assume all rights disappeared.
- Monitor anomalous logins around role transitions without forcing password resets on every manager change.

**A valid password does not legitimize obsolete permissions.** Post-Mover, users may authenticate normally yet be denied resources outside their current scope.

### 10.3. Leaver: Prevent Stale Accounts from Being Exploited

Departed employees' accounts may remain in login lists at local apps, permission groups, or poorly governed services. Such identities are easily missed in inventories, especially when SCIM/API sync fails.

Leaver requires:

1. Receiving termination events from HRIS/contracts with stable IDs and effective timestamps.
2. Locking IdP accounts and application accounts per policy.
3. Revoking/controlling local app passwords, sessions, refresh tokens, API keys, PATs, and relevant credentials.
4. Revoking groups, roles, direct grants, delegations, and residual privileged rights.
5. Checking outcomes per app; recording commands sent, responses, and verified actual states.
6. Monitoring login attempts on terminated accounts as security signals, without drawing conclusions solely from failure counts.

**Identity deactivation must be verified on actual access paths**, not merely in HRIS record states.

### 10.4. Rehire and Relationship Conversions

When workers return or Contractors convert to Employees, organizations may link history to the same Person after verification. However, **never auto-restore passwords, credentials, sessions, or permissions revoked** from the prior relationship. Re-evaluate source, effective date, MFA, applications, and permissions for the current relationship.

## 11. Privileged Accounts and Service Accounts

### 11.1. Administrative Accounts

A compromised admin account can cause far greater impact than an ordinary account. Measures:

- Enforce phishing-resistant authentication, step-up, or PAM controls based on risk.
- Separate admin accounts and sessions from regular daily activity where policy demands.
- Scope permissions, usage windows, and audit privileged actions.
- Alert with high priority on repeated failed or anomalous logins targeting high-privilege identities.
- Protect recovery workflows and break-glass accounts with approved controls; never weaken settings just because an account rarely signs in.

### 11.2. Service Accounts and Workload Identities

Service accounts are **non-human identities** that may persist outside Employee lifecycles. Some legacy systems still use long-lived passwords for jobs or tasks. Sharing weak passwords or failing to rotate secrets when owners leave also exposes attack surfaces.

Sound practices:

1. Attach clear **principal ID**, **owner team**, **workload**, **environment**, and purpose.
2. Prefer workload identities, certificates, or short-lived credentials where supported; avoid long-lived shared passwords.
3. Store secrets in a secrets manager; never place them in source code, logs, or tickets.
4. Restrict allowed applications, permitted sources, permission scopes, and authentication conditions.
5. Detect anomalous authentications deviating from normal job behavior.
6. When an owner leaves, transfer ownership and review secrets/permissions; never arbitrarily disable valid production workloads.

**Do not exempt service accounts from monitoring merely because they are non-human.** At the same time, throttling and controls for workloads must be tailored to avoid disrupting legitimate services.

## 12. Investigating and Responding to Suspected Password Spraying

A response workflow can be structured in six steps:

### Step 1. Validate the Signal and Scope

Receive alerts from SIEM/IdP, inspect failure types, unique account count, apps, observation window, and nearby operational events. Check log completeness and whether IPs/sources represent many legitimate users.

### Step 2. Prioritize High-Risk Accounts

Identify privileged identities, accounts lacking strong MFA, legacy apps, departing personnel, or accounts showing successful password checks. Factor in data sensitivity and effective permissions rather than sorting solely by failure counts.

### Step 3. Determine Whether Unauthorized Access Succeeded

Check **final authentication outcomes**, MFA outcomes, issued sessions, devices, target apps, and post-login actions. A "password accepted" event does not automatically mean a completed session; yet a valid session with anomalous activity requires incident response.

### Step 4. Contain and Isolate Risk

Apply risk policies: throttle/block suspicious behavior, enforce step-up authentication, revoke sessions/tokens, reset credentials if compromise indicators exist, or lock accounts proportionately. Do not delete logs and avoid unconditional mass lockouts that risk outages.

### Step 5. Recover and Eliminate Root Causes

Fix weak or reused passwords, migrate to MFA/phishing-resistant methods, close legacy auth paths, clean up orphaned accounts, and review roles/entitlements and non-IdP credentials. For compromised accounts, inspect related changes like new MFA devices, recovery methods, OAuth grants, or unusual email forwarding rules where applicable.

### Step 6. Verify, Preserve Evidence, and Improve Detection

Reconcile IdP/SSO, target apps, and APIs, confirming unauthorized sessions were blocked within technical reach. Record timelines, decisions, and visibility limits; capture lessons learned, tune rules, and tighten account creation controls.

### Illustrative Response Flow

~~~mermaid
flowchart TD
    A["SIEM / IdP detects failed logins<br/>across many identities"] --> B["Check log quality and baseline"]
    B --> C{"Credible evidence<br/>of anomaly?"}
    C -->|Not yet| D["Monitor / tune rules<br/>correlate operational events"]
    C -->|Yes| E["Scope accounts,<br/>apps, MFA, privileged rights"]
    E --> F{"Successful sessions<br/>or takeover signs?"}
    F -->|Yes| G["Incident response<br/>revoke sessions/tokens, verify & recover"]
    F -->|Unclear| H["Proportionate mitigation<br/>throttling, MFA, monitoring"]
    G --> I["Reconcile target states<br/>and preserve evidence"]
    H --> I
    D --> I
    I --> J["Refine detections and IAM lifecycle"]
~~~

## 13. Consolidated Defense Scenario

**Context:** An organization uses SSO via an IdP for most apps yet keeps an internal app with local passwords. On the same day, SIEM logs numerous wrong-password errors across accounts on the internal app; a few identities fail at the IdP, and a terminated employee's account still appears in the app's logs.

| Finding | Interpretation to Verify | Defensive Action |
|---|---|---|
| Multiple accounts failing on the internal app. | Could be password spraying or a central configuration bug. | Check unique identity count, source/client, deploy schedule, and login outcomes. |
| One account logs a valid password check but MFA denied at IdP. | Password may have leaked or been guessed, though a valid session wasn't necessarily issued. | Verify user, inspect device, replace credential, and handle MFA per policy. |
| A terminated account still logs errors on the internal app. | Could be an undeprovisioned local account or historical log artifact. | Check actual state in the app; disable and revoke permissions if active. |
| A group of users fails from the same internal IP. | Could be NAT, VPN, or a misconfigured password manager/app. | Never conclude from IP alone; correlate devices, apps, and operational events. |
| A post-login session shows unusual activity on sensitive data. | Risk of account takeover and entitlement abuse. | Trigger incident response, reconcile permissions, sessions, and business actions. |

**Desired outcome:** IAM and SOC teams not only halt the password probing campaign but also uncover **ungoverned authentication paths**, unlocked Leaver accounts, and residual permissions/sessions. Successful detection must pair with verification at both the IdP and local applications.

## 14. Auditing and Protecting Authentication Data

### 14.1. Evidence Chain to Maintain

A security event needs traceability:

| Evidence | Meaning |
|---|---|
| **Event source** | Which IdP, app, directory, or API gateway emitted the log. |
| **Identity** | Subject/account ID, JML state, account sensitivity. |
| **Timing** | Occurrence time, SIEM ingestion time, and response time. |
| **Authentication outcome** | Wrong/valid password, MFA prompted/passed/failed, policy denial. |
| **Context** | Application, protocol, IP/device per collection policy. |
| **Analysis** | Rule/baseline, alert rationale, false-positive assessment. |
| **Decision and execution** | Who approved, throttling/lock/reset actions, session and token status. |
| **Target outcome** | Accounts/permissions actually restricted or revoked, which apps still have errors. |
| **Exceptions** | Systems lacking logs, unverified permissions, owner, and remediation deadline. |

### 14.2. Keeping Logs Without Creating a Secret Store

Defensive logs can contain sensitive account, IP, location, and service-usage details. Apply **read access controls**, justified retention limits, encryption, access auditing, and field minimization.

Never collect submitted passwords, "suspected tried" passwords, OTP codes, passkey private keys, access tokens, refresh tokens, or session cookies to investigate password spraying. Knowing **login rejected due to wrong password** suffices to detect failures; password values must never enter SIEM.

Absence of logs **does not prove absence of activity** if a connector stopped forwarding or an app fails to log adequately. Monitor ingestion latency, log-source coverage, and classification accuracy.

## 15. Metrics Measuring Defensive Effectiveness

| Metric | Suggested Measurement | Governance Question |
|---|---|---|
| **Phishing-resistant MFA coverage** | In-policy accounts enrolled and using suitable methods / total accounts in scope. | Have sensitive paths reduced password reliance? |
| **Authentication path coverage** | Critical apps/gateways with auth logs and commensurate controls / total managed targets. | Are there local/legacy paths outside the IdP? |
| **Login event classification accuracy** | Events with standardized outcome and error codes / total events. | Do rules confuse wrong passwords with MFA/policy errors? |
| **Unique accounts impacted by suspicious campaigns** | Count distinct subject IDs across correlated events. | What is the scale of exposure? |
| **Alert triage rate** | Alerts investigated and classified / total alerts in scope. | What are investigation quality and false-positive rates? |
| **Mean time to detect and contain** | From first identifiable event to alert and effective containment. | Are we reducing risk quickly enough? |
| **Anomalous completed logins after failure bursts** | Count of successful auth events needing investigation and their outcomes. | Are there signs of account takeover? |
| **Leaver accounts retaining active auth paths** | Accounts/apps verified still able to authenticate past cutoff time. | Did deprovisioning miss any systems? |
| **Weak or compromised password rate** | Accounts violating setup/change password policies / total evaluated accounts. | Is the password policy effective? |
| **Disruptive false-lockout incidents** | Incidents/tickets caused by mistaken lockouts or automated rules. | Are controls hurting legitimate users? |
| **Service account coverage** | Service accounts with owners, auth methods, and current policy / total inventoried accounts. | Are machine accounts left unmonitored? |

Never set an implicit threshold like "few enough errors means safe." Suitability depends on risk, tenant scale, IdP product, work patterns, and telemetry completeness. Publish measurement scopes and uncovered systems.

## 16. Self-Assessment Checklist

1. Have **password spraying**, brute-force, credential stuffing, and integration misconfigurations been distinguished?
2. Does SIEM count **unique accounts** in a campaign rather than only per-account failure counts?
3. Are error codes standardized to distinguish **wrong password**, MFA error, policy denial, and non-existent account?
4. Do you monitor **IdP/SSO, VPN, local apps, directories, and legacy authentication** paths?
5. Can detections account for NAT/VPNs, proxies, distributed sources, and varied windows to curb false alarms?
6. Do you monitor **password accepted but MFA incomplete**, alongside actually issued sessions?
7. Does password policy block common/breached values and support unique passwords and password managers?
8. Do critical login paths enforce **phishing-resistant MFA/passkeys** without unmanaged weak fallback paths?
9. Do rate limits/risk-based controls avoid automatically locking out large numbers of legitimate users?
10. Do **Joiners** activate credentials for the right person on the right date; **Movers** review old permissions/credentials; and **Leavers** lock target accounts?
11. Do admin, break-glass, and service accounts have risk-appropriate protections, owners, and separate logs?
12. Upon suspected takeover, are sessions/tokens revoked, MFA/recovery checked, and app permissions and target states verified?
13. Do logs cover the full chain from detection to verification **without storing raw passwords/tokens/OTPs**?
14. Are coverage, false positives, response times, residual accounts, and lockout impacts measured for continuous improvement?

**Key takeaway:** **Password spraying** targets **many accounts with few password attempts per account**, so defense cannot rely solely on counting failures and locking individual accounts. Multi-system visibility, **identity-breadth** detection, verifying successful-login signals, strong unique passwords, **phishing-resistant MFA/passkeys**, restricting legacy authentication paths, and verified incident handling are required. Tying these controls to **Joiner–Mover–Leaver** ensures accounts are created safely, permissions transition cleanly, and departed users' auth paths are revoked, reducing residual access risk.
