# MFA Enrollment, Success, Failure, and Recovery Metrics

**Operating Multi-Factor Authentication (MFA)** is not merely turning on a feature and checking whether users can sign in. A solid MFA system must answer four questions:

1. **Enrollment:** How many in-scope accounts have an appropriate, usable authenticator?
2. **Success:** How many transactions actually complete MFA and receive an authentication outcome compliant with policy?
3. **Failure:** What errors do users encounter, how is the system being attacked, and are there any paths bypassing MFA?
4. **Recovery:** When an authentication factor is lost, can users regain access safely without creating an avenue for impersonation?

These questions are related, yet **they cannot be collapsed into a single "MFA success rate."** For example, the count of valid OTP codes does not tell you how many **login sessions** succeeded; the count of registered authenticators does not tell you how many **accounts** are protected; and the count of successful recoveries does not prove the recovery workflow is secure.

This lesson belongs to the **Operations and Incident Response** chapter of the **Multi-Factor Authentication** security module. The knowledge applies broadly across IdPs, applications, services, and organizations, **independent of programming language or MFA vendor**.

The goal is to build a **metrics dictionary**, collect meaningful events, select the right denominators, separate technical errors from attack indicators, configure alerts, and investigate incidents **without exposing authentication secrets**.

## 1. What to Measure: Coverage, Authentication Flow, and Security Posture

Four metric groups serve different decisions:

| Group | Governance Question | Representative Metrics |
| --- | --- | --- |
| **Coverage / Enrollment** | Who is supposed to use MFA, and who already has a valid method? | Enrollment coverage, permitted methods, backup coverage, activation rate. |
| **Usage / Authentication** | Do transactions requiring MFA finish according to policy? | Transaction success rate, challenge acceptance rate, abandon/timeout rate, p95 latency. |
| **Errors and Attacks** | Which failures are user mistakes, system errors, or intrusion indicators? | Invalid proof, replay, push fatigue, policy denial, verifier errors, bypass attempts. |
| **Recovery and Incidents** | Is recovery sufficiently secure, available, and handled when fraud occurs? | Recovery completion, contested recovery, time to resolve, unauthorized authenticator activation. |

**Do not optimize one metric by degrading another.** For example:

- Allowing MFA bypass when push notifications fail to arrive in order to raise login rates creates a **bypass path**.
- Infinitely widening TOTP/HOTP acceptance windows to reduce failures increases code-guessing risk.
- Allowing MFA resets via an easily compromised email to increase "successful recoveries" weakens security.
- Suppressing blocked requests from logs to reduce rejection counts blinds reporting to **attack detection**.

Operational quality is a balance among **coverage, authentication effectiveness, resilience, abuse resistance, and legitimate user experience**.

## 2. Choosing the Right Unit of Measurement: Account, Credential, Challenge, or Session?

One account may have multiple authenticators; one sign-in may generate multiple challenges; one challenge may receive multiple attempts; one MFA completion might not yet establish an application session.

| Unit | Definition | Must Not Substitute For |
| --- | --- | --- |
| **Account** | A user account within policy scope, identified on the trusted side. | Number of devices or challenges. |
| **Authenticator / Credential** | A registered factor/credential with an active/revoked status. | Number of protected users. |
| **Enrollment transaction** | A workflow to add, replace, or register a specific credential. | Number of activated credentials. |
| **Authentication transaction** | A sign-in, reauthentication, or step-up transaction bound to an account and context. | Number of OTP submissions. |
| **MFA challenge** | A request to prove a specific factor within a transaction. | The entire sign-in flow or a session. |
| **Proof attempt** | A single submission of a code, signature, or push response to the verifier. | A single challenge. |
| **Session established** | A session created or elevated after satisfying authentication and policy. | The verifier merely accepting a proof. |
| **Recovery case** | An access recovery request record with status and policy. | Number of recovery emails or codes sent. |

### Example of Miscounting

A user tries entering TOTP **three times** within the same challenge; the third attempt succeeds, and a session is then issued.

- **3 proof attempts**: two mismatched, one valid.
- **1 challenge**: completed successfully.
- **1 authentication transaction**: succeeded if all factors and policies are met.
- **1 session**: issued for that transaction.

If "MFA success rate" is reported as `1/3` based on code-entry attempts, leadership may mistakenly conclude two-thirds of users cannot sign in. Conversely, counting only challenges while ignoring failed attempts can cause the security team to miss code-guessing activity.

**Rule:** every metric must specify its **unit of observation, numerator, denominator, time window, and terminal states**.

## 3. The Metrics Dictionary Must Be Defined Before the Dashboard

A sufficiently clear metric should include these attributes:

| Attribute | Question to Answer |
| --- | --- |
| **Metric name and objective** | What phenomenon does it measure, and what decision does it inform? |
| **Unit** | Are we counting accounts, credentials, transactions, attempts, or cases? |
| **Numerator / Denominator** | Which states are included, and what is excluded? |
| **Time window** | Daily, weekly, monthly, point-in-time snapshot, or creation cohort? |
| **Authoritative source** | Registry, IdP, verifier, RP, or recovery service? |
| **Dimensions** | Method, application, policy, role, device, client, and risk tier. |
| **Duplicate / Error handling** | Are retries, re-delivered events, and incomplete transactions deduplicated or separated? |
| **Metric owner** | Who investigates when numbers shift or data sources go missing? |
| **Data reliability** | Ingestion lag, data loss, clock skew, definition changes. |

### Snapshot Rates vs. Cohort Rates Differ

- **Snapshot coverage:** at the end of the day, how many active accounts **have at least one policy-compliant method**.
- **Cohort conversion:** among enrollment requests **started within a given period**, how many completed after an adequate observation window.

A cohort created yesterday afternoon will still have many `PENDING` requests. Comparing it against last month's fully settled cohort makes completion appear to drop even though nothing is broken. Display **pending** counts or use a cohort that has had enough time to settle.

### A Duplicate Record Is Not a New Event

Logging/queuing systems may retransmit events after network errors. During aggregation, use **event ID** and **transaction ID** to deduplicate appropriately. Never let a retry be counted as a new enrollment or multiple successful authentications.

## 4. MFA Enrollment Metrics: From Eligibility to Operational Readiness

### 4.1. Account Coverage

\[
\text{Enrollment coverage} =
\frac{\text{Eligible accounts with ≥1 active, policy-accepted authenticator}}
{\text{Total active accounts within policy scope}} \times 100\%
\]

**Example:** an organization has 1,000 active accounts subject to mandatory MFA; 820 accounts have at least one active authenticator **permitted** by policy. Coverage is **82%**.

Important caveats:

- Count **unique accounts**, not total passkeys/tokens.
- Revoked, suspended, or unverified credentials **must not be counted as completely enrolled**.
- Admin accounts required to use **phishing-resistant MFA** must not count as compliant merely because SMS OTP is enabled.
- Explicitly document whether **service accounts, emergency accounts, inactive users, or external guests** are included in the denominator.
- If different applications have different policies, you may need **per-policy / per-resource coverage**, not just an organization-wide figure.

### 4.2. Policy-Compliant Coverage Differs from "MFA Enabled"

| Metric | Meaning |
| --- | --- |
| **Registered coverage** | How many accounts have at least one active MFA credential. |
| **Policy-compliant coverage** | How many accounts have a method **permitted** for the measured policy scope. |
| **Phishing-resistant coverage** | How many accounts have a WebAuthn/FIDO2 authenticator or appropriate equivalent. |
| **Enforced coverage** | How many access paths/accounts are **actually enforced** to use the required method. |
| **Backup readiness** | How many accounts have a policy-compliant backup/recovery option. |

**Enrolled but unenforced** can still leave an account vulnerable. A user with a passkey remains inadequately protected on a legacy API path that still permits password-only sign-in.

### 4.3. Enrollment Funnel

```mermaid
flowchart TD
    A["Account within MFA policy scope"] --> B["Start enrollment transaction"]
    B --> C["Provision / initialize authenticator"]
    C --> D["Submit proof of possession"]
    D --> E{"Verifier accepts?"}
    E -->|Yes| F["Credential activated"]
    E -->|No| G["Failed / retry / expired"]
    F --> H["Policy-compliant backup method exists"]
```

Recommended metrics:

- **Enrollment started:** count of valid initiated transactions.
- **Enrollment activation rate:** transactions activating a credential divided by total initiated transactions in the **same cohort**, alongside incomplete states.
- **Method-specific completion:** success rate across TOTP, WebAuthn/passkey, security key, and push; distinguish which step fails during enrollment.
- **Time to activate:** elapsed time from start to active credential, measured at p50/p95/p99 and segmented by method.
- **Enrollment error rate:** provisioning errors, invalid challenge, timeouts, incompatible credentials, user cancellations, system errors.
- **Duplicate / multi-credential distribution:** counts of accounts with 0, 1, 2, or more compliant authenticators, instead of reporting only an average.
- **Backup readiness:** valid backup method, recovery workflow, and verified contact channels as appropriate.

**Do not evaluate using only newly created credential counts.** One account could register three methods while 100 other accounts still lack MFA.

## 5. Authentication Success Metrics: Counting at the Right Boundaries

An MFA flow can be broken down into:

```mermaid
sequenceDiagram
    actor U as User
    participant RP as Application / RP
    participant I as IdP / Authentication Service
    participant V as MFA Verifier
    U->>RP: Sign-in request
    RP->>I: Start authentication transaction
    I->>V: Issue MFA challenge
    V-->>U: Request proof
    U->>V: Submit OTP / assertion / approval
    V->>V: Check proof + challenge + replay + policy
    V-->>I: Accepted / Rejected / Error
    I->>I: Verify required factors and assurance
    I-->>RP: Trusted federation result
    RP->>RP: Validate assertion and authorization
    RP-->>U: Establish session or deny
```

### Three Rates with Different Denominators

**1. Challenge acceptance rate**

\[
\text{Challenge acceptance rate} =
\frac{\text{Challenges ending in accepted/verified state}}
{\text{Concluded challenges within measurement scope}} \times 100\%
\]

Explicitly state whether the denominator includes `REJECTED`, `EXPIRED`, `CANCELLED`, and system errors. If you want the **acceptance rate when the verifier actually received a proof**, use a distinct name and state that only challenges with submitted proof are counted.

**2. Authentication transaction MFA completion rate**

\[
\text{MFA transaction completion rate} =
\frac{\text{Authentication transactions satisfying MFA policy}}
{\text{Started authentication transactions requiring MFA}} \times 100\%
\]

This metric is usually more useful for user experience. However, distinguish **satisfying MFA** from **having authorization to access the resource**; a transaction may pass MFA yet be rejected by the RP for lacking authorization.

**3. Post-MFA application session establishment rate**

\[
\text{Session establishment rate} =
\frac{\text{Transactions satisfying MFA and establishing an RP session}}
{\text{RP sign-in transactions requiring MFA}} \times 100\%
\]

If the IdP completes MFA but the OIDC callback or audience check at the RP fails, the challenge rate may be high while the session establishment rate is low. Comparing by **transaction/correlation ID** pinpoints integration bugs instead of blaming broken authenticators.

### Terminal State Definitions

| State | Meaning | Reporting Category |
| --- | --- | --- |
| **VERIFIED/ACCEPTED** | Proof is valid; challenge consumed exactly once. | Challenge-level success. |
| **MFA_COMPLETED** | All MFA requirements of the authentication transaction succeeded. | Transaction-level success. |
| **REJECTED** | Proof or policy was not accepted. | Verification/policy failure. |
| **DENIED_BY_USER** | User rejected a push request or equivalent. | Potentially successful defense; track separately. |
| **EXPIRED** | Challenge/transaction timed out. | Distinguish UX issues, push delays, and abuse. |
| **CANCELLED/ABANDONED** | User or context cancelled or abandoned the flow. | Do not default to blaming verifier failure. |
| **SYSTEM_ERROR** | Verifier, IdP, dependency, or data store failed. | System reliability. |
| **POLICY_BLOCKED** | Insufficient assurance, disallowed method, or blocked by anti-abuse. | May represent correct security enforcement. |

**Do not treat "denying an unauthorized login" as a security failure.** Quality metrics must separate legitimate user experience from **attack detection/blocking**.

## 6. Classifying Failures to Avoid Fixing the Wrong Root Cause

| Failure Category | Examples | Investigative Action |
| --- | --- | --- |
| **Invalid proof** | Wrong TOTP/HOTP, invalid WebAuthn assertion. | Check rate limits, drift/counter, UI flow, and guessing indicators. |
| **Expiry / replay** | Expired challenge, reused code, late response. | Check TTL, queues, verifier clocks, concurrency, and credential state. |
| **Unauthorized or policy mismatch** | IdP returned weak method, `acr` unmet, credential revoked. | Check IdP–RP configuration and enforcement; do not lower requirements. |
| **Intentional denial** | User clicked "Not me," unrecognized push. | Determine whether anomalous sign-in or push bombing occurred. |
| **Device / accessibility failure** | Broken device, missing NFC, screen-lock issue, unclear UX. | Support another permitted authenticator; do not silently bypass MFA. |
| **Channel failure** | Delayed SMS/email, undelivered push, provider timeout. | Measure delivery/latency by channel; design bounded retries. |
| **System error** | Verifier 5xx, state-store locking failure, broken IdP callback, timeouts. | Monitor availability and dependencies; detect fail-open behavior. |
| **Abuse** | OTP guessing, bulk push generation, anomalous recovery requests. | Investigate by account/credential/context and protect the victim. |

### Common Misinterpretations

- **Many wrong TOTPs** do not automatically prove brute force: devices may have clock drift, users may enter an old code, or an attacker may be guessing. Context and behavior patterns are needed.
- **Push Denied** may mean **a user prevented a takeover**, not a bad UX.
- **WebAuthn failure** may result from an incorrect origin/RP ID; never "fix" it by disabling security checks.
- **A sudden spike in login rate** after a configuration change warrants checking whether a path **bypassed MFA**.
- **No logs from the verifier** does not mean no unauthorized access occurred; telemetry may be lost or sign-ins may be bypassing the verifier.

Dashboards should therefore show **totals, rates, denominators, error types, and changes over time**, rather than a single percentage line.

## 7. Anti-Abuse and Policy Enforcement Quality Metrics

Security metrics must capture requests blocked **before session issuance**.

| Metric | Meaning | Alert When |
| --- | --- | --- |
| **Invalid proof rate** | Invalid proofs / total submitted proofs. | Spikes abruptly by account, method, or source. |
| **Replay / duplicate attempts** | Already-consumed codes/challenges resubmitted. | Rises anomalously, especially concurrently across nodes. |
| **Push requests per account/window** | Push challenges issued to an account within a window. | Patterns indicate push fatigue or harassment. |
| **User-reported suspicious prompts** | Count of user "Not me" reports. | Multiple reports tied to the same account/source. |
| **Rate-limit activations** | Verifier blocks due to exceeded thresholds. | Abuse spikes or false positives rise. |
| **Policy downgrade attempts** | Requests for OTP or weak fallback when resource requires phishing-resistant MFA. | Bypass paths or IdP–RP misconfigurations exist. |
| **MFA bypass exposure** | Session/resource issuance paths not enforcing expected policy. | Any unprotected privileged path requires top priority. |
| **Credential changes during suspicious sessions** | Adding/removing factors after anomalous login or recovery. | Indicators of account takeover / persistence. |
| **Authentication context mismatch** | `acr`/`amr`/`auth_time` fails RP requirements. | Potential IdP/RP misconfiguration or downgrade. |

**A higher block rate does not necessarily mean a worse system.** If a previously unmonitored weak access path is now properly blocked, `POLICY_BLOCKED` may rise at the same time security improves. Analyze the root cause rather than optimizing to minimize blocks at all costs.

## 8. MFA Recovery Metrics: Measuring Both Availability and Fraud

Recovery is a flow with a **different risk profile than sign-in**. Each recovery case must be tracked from initiation until completion, rejection, or pending status.

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> PROOF_VERIFIED: Sufficient recovery proof
    REQUESTED --> REJECTED: Insufficient proof / abuse
    PROOF_VERIFIED --> WAITING: Per hold/notification policy
    PROOF_VERIFIED --> READY: Policy requires no hold
    WAITING --> DISPUTED: Account owner reports anomaly
    WAITING --> READY: Hold elapsed and still eligible
    DISPUTED --> CANCELLED: Fraud confirmed
    DISPUTED --> PROOF_VERIFIED: Dispute legitimately resolved
    READY --> COMPLETED: Credential activated with proper authorization
    READY --> REJECTED: Final check failed
    REQUESTED --> EXPIRED: Expired
    WAITING --> EXPIRED: Expired
    COMPLETED --> [*]
    CANCELLED --> [*]
    REJECTED --> [*]
    EXPIRED --> [*]
```

These states are a **reference model**. Real implementations may differ, but they must distinguish pending, completed, and blocked cases.

### Essential Metrics

- **Recovery started:** count of validly initiated recovery cases, not counting each email sent.
- **Proof verification pass rate:** cases passing identity/recovery authorization verification divided by cases reaching the check step.
- **Recovery completion rate:** eligible completed cases divided by the initiated cohort, **separating pending cases** and observation windows.
- **Median / p95 time to recovery:** time from initiation to active new credential; distinguish **policy hold**, manual processing time, and system-error delays.
- **Recovery abandonment / expiry:** abandoned or expired cases; may reflect UX friction or blocked attacks.
- **Unauthorized / suspicious recovery reports:** requests disputed by users or under investigation; **not synonymous with confirmed attacks**.
- **Confirmed fraudulent recovery attempts:** investigated cases with fraud evidence per classification criteria.
- **Unauthorized credential activations:** confirmed events where a credential was activated without authorization; a severe incident metric requiring investigation even at low counts.
- **Recovery-related account takeover:** confirmed takeovers whose entry vector was the recovery workflow.
- **Time to detect / contain / restore:** time to detect, block, and restore legitimate access after an incident.

### Do Not Ask Only "What Percentage of Recoveries Succeeded?"

Suppose out of 100 recovery cases, 95 complete immediately by sending a code to a compromised email address. **95% completion** looks great for UX but can be a security disaster.

Conversely, rejecting an impersonator's case is a **successful protective outcome**. Always pair completion rates with **recovery proof strength, fraud signals, support turnaround time, and legitimate users falsely blocked**.

### Recovery Signals to Monitor Together

- Requests to add a new credential right after changing contact email/phone number.
- Claiming loss of all factors while demanding immediate admin privileges.
- Helpdesk bypassing procedure or approving cases without adequate evidence.
- Multiple recovery requests for the same account or across multiple accounts in a short span.
- Account owner selecting "Not me," yet the system still activates an authenticator.
- Old factor revoked while suspicious sessions/tokens remain active.

**Registering a new authenticator via recovery must be treated as a security event with its own lifecycle**, not silently merged into "successful enrollment" without retaining origin and policy context.

## 9. Rates Must Be Stratified by Method, Policy, and Risk

Do not mix all MFA methods into one data series if their user experience and assurance differ.

| Dimension | Typical Values | Significance |
| --- | --- | --- |
| **Method family** | TOTP, HOTP, push, WebAuthn/passkey, security key. | Isolate method-specific errors. |
| **Assurance / policy** | Baseline MFA, mandatory phishing-resistant, privileged step-up. | Measure against the resource's actual standard. |
| **Client / application** | Website A, App B, API, SSO client. | Detect bypass paths or integration errors. |
| **Authentication stage** | Enrollment, challenge, verifier, federation callback, session. | Separate MFA failure from RP failure. |
| **Risk group** | Standard accounts, sensitive-access accounts, privileged accounts. | Prioritize based on potential impact. |
| **Authenticator state** | Active, revoked, pending, lost, backup-eligible. | Avoid miscounting credentials in the wrong state. |
| **Client environment** | Browser, OS, managed/unmanaged device. | Spot compatibility issues. |
| **Event time / cohort** | Hour/day/week, transaction start time. | Separate trends from rollout effects. |

Collect enough data to **compare rates** without over-collecting personal information. Disability status, biometrics, precise geolocation, or transaction contents should not be collected solely for MFA analytics unless genuinely necessary and grounded in an appropriate basis.

### Comparison Pitfalls

- **Simpson's paradox:** overall success may rise even while every high-risk group declines if traffic shifts toward an easier group.
- **Tiny denominators:** 1 failure out of 2 logins is 50%, which is insufficient to prove system degradation. Display counts and corresponding uncertainty.
- **High-frequency accounts:** transaction-based counts can be skewed by a few heavy users; supplement with **percentage of affected users**.
- **Policy changes:** enforcing mandatory FIDO2 may temporarily lower completion because many accounts have not enrolled; annotate policy change dates clearly.
- **Telemetry loss:** missing IdP or RP logs can make rates look artificially "clean."

For low-volume privileged account groups, monitor **absolute counts of severe events** and access-path coverage alongside percentages.

## 10. Event Design and Reliable Data Collection

An analytics pipeline should connect the **enrollment service, MFA verifier, IdP, RP, and recovery service** using properly governed transaction identifiers.

```mermaid
flowchart LR
    E["Enrollment service"] --> L["Security event pipeline"]
    V["MFA verifier"] --> L
    I["IdP / Authentication service"] --> L
    R["RP / Application"] --> L
    C["Recovery service"] --> L
    L --> D["Schema check, deduplicate,<br/>correlate, strip secrets"]
    D --> M["Metric definitions / aggregation"]
    M --> S["Dashboard & SLO"]
    M --> A["Alerts / investigation"]
```

### Reference Event Types

| Event Name | Emitted When? | Linked Units |
| --- | --- | --- |
| `mfa.enrollment.started` | A valid enrollment transaction starts. | Enrollment ID and account reference. |
| `mfa.enrollment.activated` | New credential is verified and active. | Enrollment ID, credential ID. |
| `mfa.challenge.issued` | Verifier creates a challenge. | Challenge ID, authentication transaction. |
| `mfa.proof.rejected` | A submitted proof is rejected. | Attempt ID, challenge/credential. |
| `mfa.challenge.verified` | Proof accepted and challenge consumed. | Challenge ID, credential. |
| `auth.transaction.completed` | Authentication transaction satisfies policy. | Authentication transaction. |
| `auth.session.established` | RP creates or elevates a session. | RP session reference. |
| `mfa.recovery.requested` | Recovery case is initiated. | Recovery case ID. |
| `mfa.recovery.disputed` | Suspicious / "Not me" report received. | Recovery case ID. |
| `mfa.recovery.completed` | Recovery completes; new credential active. | Recovery case ID and credential. |
| `mfa.policy.blocked` | An access path is blocked due to insufficient assurance. | Authentication transaction/policy. |

Event names are **illustrative design conventions**, not mandatory protocol terms.

### Minimum Event Schema

```text
SecurityEvent:
  event_id             # Unique ID for deduplication
  event_type           # Event name from shared dictionary
  occurred_at          # Timestamp generated at authoritative source
  observed_at          # Timestamp received by telemetry pipeline
  source_service       # IdP / verifier / RP / recovery
  account_ref          # Internal ID or appropriate pseudonym
  transaction_ref      # Transaction identifier, no secrets
  challenge_ref        # When relevant; not the raw challenge
  credential_ref       # When relevant; contains no key/seed
  method_family        # WebAuthn / TOTP / push / ...
  policy_id            # Applicable policy
  result               # accepted / denied / expired / error / ...
  reason_class         # Controlled reason category
  event_version        # Schema version
  duration_ms          # When reliably measurable by the source

NEVER log: passwords, OTPs, seeds, private keys, cookies,
refresh/access tokens, recovery codes, raw biometrics.
```

**Reference IDs are not automatically harmless.** They can link a user's activities together. Enforce access controls, data minimization, pseudonymization where appropriate, and retention/deletion policies.

### Telemetry Quality Rules

1. Emit `verified` events **only after the verifier commits the success state**, not immediately upon seeing a code match before anti-replay updates.
2. `session.established` events must come from the RP/session issuer, never inferred from `challenge.verified`.
3. Emit `enrollment.activated` only after the credential is **active**, not when the QR code is displayed.
4. Use `event_id` to **deduplicate** when pipelines redeliver events.
5. Use `transaction_ref` to link steps, but **do not merge distinct requests** from the same account into one.
6. Distinguish **event time** from **ingestion time** to handle late or out-of-order events.
7. Include a **schema version** when event definitions change; avoid silently breaking historical series.
8. Monitor **event volume and latency per source**; dashboards must clearly indicate when a source stops sending telemetry.

## 11. Monthly Reporting Example with Hypothetical Data

Assume an organization has the following **illustrative** figures, not representing industry benchmarks:

### End-of-Period Account Snapshot

| Metric | Value | Interpretation |
| --- | ---: | --- |
| Active accounts subject to mandatory MFA | 1,000 | Coverage denominator. |
| Accounts with ≥1 active policy-compliant authenticator | 820 | **82% coverage**. |
| Of those 820 accounts, accounts with an eligible backup method | 620 | **75.6% backup readiness among enrolled accounts**. |
| Accounts without a policy-compliant authenticator | 180 | Requires analysis of enrollment, exceptions, and blocked paths. |

### Enrollment Transactions Started During the Period

| Status at Report Cutoff | Count |
| --- | ---: |
| Credential activated | 240 |
| Ended unsuccessfully / cancelled / expired | 40 |
| Still pending | 20 |
| **Total initiated** | **300** |

- Completion rate **across the entire cohort at cutoff**: `240/300 = 80%`.
- Completion rate **among concluded transactions**: `240/280 ≈ 85.7%`.
- These two rates **do not replace each other**. If the 20 pending transactions were created recently, track them through completion to measure final conversion.

### 2,000 Authentication Transactions Requiring MFA

| Final Outcome | Count | Share of Initiated Total |
| --- | ---: | ---: |
| Satisfied MFA policy | 1,720 | 86% |
| Rejected due to proof/policy | 120 | 6% |
| User cancelled / abandoned | 80 | 4% |
| Expired | 50 | 2.5% |
| System error | 30 | 1.5% |
| **Total** | **2,000** | **100%** |

**86% is only the completion rate at the authentication-transaction level.** It is **not** the legitimate user sign-in rate and does not tell you how many of the 120 rejected transactions were blocked attacks. To know how many sessions were issued, separate **RP session establishment metrics** are required.

### 80 Recovery Cases Created During the Period

| Outcome | Count |
| --- | ---: |
| Completed after meeting policy | 50 |
| Rejected due to insufficient proof or anomaly | 10 |
| Cancelled or expired by user/policy | 10 |
| Still in progress | 10 |
| **Total** | **80** |

The cohort completion rate at cutoff is `50/80 = 62.5%`. What must be added, however, is **how many of the 10 rejected/cancelled cases were confirmed fraud**, whether legitimate owners were wrongly denied, processing times, and whether any unauthorized credential activations occurred.

**A valuable operational report pairs rates with interpretation, observation scope, data sources, and confidence levels.**

## 12. Setting Alert Thresholds and Targeted SLOs

A **Service Level Objective (SLO)** is an operational target chosen by the organization, not a universal standard number applicable to every MFA deployment.

At least three types should be separated:

- **Availability / reliability SLO:** rate at which the verifier/IdP correctly processes valid requests, system errors, and latency.
- **Security control SLO:** mandatory policies are consistently enforced on critical authorization paths.
- **Recovery / support SLO:** legitimate requests are resolved within acceptable turnaround and verification rigor, without trading security for speed.

### Suggested Alert Table

| Signal | Trigger Worth Considering | First Response |
| --- | --- | --- |
| **Rising verifier errors** | `SYSTEM_ERROR` rate spikes above baseline across multiple windows with sufficient sample size. | Check service, upstreams, clocks/state store; verify no fail-open. |
| **Rising invalid TOTPs** | Concentrated in one cohort or following a rollout. | Separate clock drift/UX from brute force; verify rate limiting. |
| **Rising push denials / prompts** | Multiple challenges not initiated by the user. | Investigate push fatigue / primary credential compromise; throttle spam. |
| **Falling phishing-resistant coverage** | Privileged accounts lose permitted methods or policy changes. | Check enrollments, revocations, device replacements, and fallback paths. |
| **Unusual drop in policy-blocked** | Follows a config change or traffic shift. | Check whether guardrails were disabled; do not assume this is good news. |
| **Rising disputed recoveries** | `DISPUTED` / "Not me" reports rise above baseline. | Hold related requests, verify, and investigate. |
| **Unauthorized activation** | Evidence of an unauthorized credential bound. | Trigger high-priority incident response. |
| **Telemetry source loss** | IdP/verifier events stop arriving while RP logins continue. | Investigate log pipeline loss or authentication bypass paths. |

**Do not set thresholds by intuition without examining traffic volume.** In a small system, one event may warrant investigation; in a large system, combine baselines, rate of change, account tier, resource value, and independent signals. Specific thresholds must be validated against organizational data and threat models.

## 13. From Metrics to Incident Response Runbooks

Metrics are **signals**, not automatic forensic conclusions. When an anomaly appears, ask: *is this a UX issue, a system outage, a policy change, or an active attack?*

### Runbook A — Authentication Success Rate Drops After a Change

1. Confirm **data sources are complete**, not a dashboard missing events.
2. Compare before/after by `method`, `client`, `policy`, device, and rollout timestamp.
3. Separate `REJECTED`, `EXPIRED`, `SYSTEM_ERROR`, and `POLICY_BLOCKED`.
4. Check changes to WebAuthn RP ID/origin, IdP configuration, TOTP clock drift, push provider, or RP callbacks.
5. Verify **mandatory protective controls are not bypassed** during remediation.
6. Restore service or perform controlled rollback **without lowering assurance** on high-risk accounts.
7. Document user impact, root cause, and preventive actions.

### Runbook B — Indicators of Push Bombing / Credential Stuffing

1. Identify the request sequence by account, credential, timestamps, and source at the necessary granularity.
2. Distinguish legitimate user logins from unexpected prompts; cross-check "Not me" reports.
3. Apply rate limits and anti-spam controls while avoiding mass false lockouts.
4. Check for indicators that passwords/first factors were compromised; consider revoking suspicious sessions.
5. Instruct users **never to approve prompts they did not initiate** and never to disclose codes to callers claiming to be support.
6. Evaluate migrating sensitive cohorts to **phishing-resistant MFA**.
7. Monitor that anomalous challenges drop while legitimate logins continue working.

### Runbook C — Suspected Unauthorized Recovery or Authenticator Addition

1. Identify the **recovery case ID**, account, added credential, status, and timestamps.
2. Hold/cancel pending requests when warranted; prevent unauthorized activation.
3. Verify reports via a **trusted channel**; do not trust new contact details entered by the requester.
4. Audit credential addition/removal history, contact changes, helpdesk approvals, and active sessions/tokens.
5. **Revoke suspected compromised credentials/sessions** per policy, securing the account before re-issuing.
6. Restore access to the rightful owner via an appropriate identity verification/recovery process.
7. Preserve evidence, issue required notifications, classify incident severity, and conduct root-cause analysis.

### Runbook D — Infrastructure Failure Making MFA Unavailable

1. Isolate the IdP/verifier/state store/push gateway and check challenge state integrity.
2. If proofs or replay cannot be verified, **do not fail-open** for high-risk resources.
3. Use an **approved** backup method with commensurate assurance; do not default to SMS/email.
4. Ensure HOTP/TOTP/WebAuthn state is not rolled back after failover.
5. Restore service and audit tokens/sessions issued during the incident.
6. Record the post-incident review, SLO impact, and preventive test cases.

## 14. Security Assessments Must Not Ignore Human Factors

Technical metrics may fail to capture the full user experience:

- Users without an appropriate smartphone still need **alternative authenticators** such as organization-supported security keys.
- Local biometrics are a UX option, not the sole path if a user cannot use them.
- Older devices or browsers vary in WebAuthn compatibility; track errors **by environment** rather than assuming users "don't know how to operate it."
- Prolonged recovery caused by support bottlenecks can block employees from working; monitor **time to resolve and false-lockout rates**.
- Mandatory MFA campaigns can condition users to tap Approve out of habit; measure **prompt frequency** and alert on fatigue.

User feedback can be gathered via support channels without storing unrelated sensitive data. **Do not optimize UX by removing mandatory protective steps.**

## 15. Metrics and Telemetry Test Matrix

| Test Scenario | Expected Outcome |
| --- | --- |
| One account registers three authenticators | Account coverage increases by at most **one**. |
| Pending credential without proven possession | Not counted as an active enrollment. |
| Revoked credential still in registry | Not counted toward policy-compliant coverage. |
| Admin has only TOTP under a FIDO2-required policy | Not counted toward policy-compliant coverage. |
| User opens QR code and abandons | `enrollment started` recorded, no `activated`. |
| Enrollment request retried over network | Not double-counted as two valid initiations for the same transaction. |
| One challenge has three proof attempts, last succeeds | Three attempts, one challenge accepted, one transaction per actual outcome. |
| Challenge accepted but RP callback fails | Must not infer `session established`. |
| RP creates session with no MFA event when policy requires it | Telemetry gap/bypass detected; not marked as valid authentication. |
| Valid OTP submitted after challenge expired | Not counted as accepted; appropriate state/reason group recorded. |
| Push gateway returns delivered, user has not approved | Do not emit `verified`/`accepted`. |
| WebAuthn assertion with wrong origin/RP ID | Rejected; do not skip origin checks to boost success. |
| TOTP code resubmitted after consumption | Recorded as replay/duplicate; does not count as another success. |
| Two verifiers process the same challenge concurrently | At most one `verified` event after commit. |
| User cancels a transaction | Classified as cancelled; not lumped into system failure. |
| User clicks "Not me" on push | Recorded as deny/suspicious prompt; not defaulted to UX failure. |
| IdP requires phishing-resistant but RP receives weak result | Recorded as policy blocked; no privileged session created. |
| Legacy API bypasses policy when enabled | Detected by enforcement tests and RP–IdP reconciliation. |
| Recovery case still pending at month end | Shown as pending; not defaulted to final success or failure. |
| Recovery rejected due to suspected impersonation | Recorded as rejected with investigation category; not classified as system error. |
| Recovery completes but credential not yet active | Do not emit `recovery completed`. |
| Unauthorized credential added | Incident alert triggered with correlation preserved for investigation. |
| Event pipeline delivers duplicate `verified` event | Aggregation deduplicates by event ID/transaction. |
| Event arrives late after cutoff | Dashboard adjusts/flags late data per published rule. |
| A verifier source stops sending logs | Missing-telemetry alert fires; do not conclude no attacks occurred. |
| Metric definition changes | Versioned/changelogged; two different definitions are not directly compared. |

Execute tests using **authorized accounts and environments**; never send real OTPs belonging to others or generate push spam against unauthorized production accounts.

## 16. Checklist for Building an Incident-Response MFA Dashboard

- [ ] Every metric has a **name, unit, numerator, denominator, time window, and owner**.
- [ ] Accounts, credentials, enrollment transactions, authentication transactions, challenges, attempts, sessions, and recovery cases are distinguished.
- [ ] Coverage is calculated by **active accounts with policy-permitted authenticators**, not counting devices as accounts.
- [ ] **Phishing-resistant and enforced coverage** rates exist for high-risk cohorts.
- [ ] Enrollment funnel separates `started`, `activated`, `failed`, `cancelled`, and `pending`.
- [ ] MFA challenge acceptance is separated from MFA transaction completion and RP session establishment.
- [ ] Failure outcomes are clearly categorized: invalid proof, timeout, user deny/cancel, policy block, and system error.
- [ ] Monitoring covers brute force, replay, push fatigue, weak fallbacks, and anomalous credential changes.
- [ ] Recovery measures completion **alongside identity verification, fraud, turnaround time, and false lockouts**.
- [ ] Metrics exist for authenticator approvals/revocations and responses to "Not me" reports.
- [ ] Data is stratified by method, policy, application, role/risk, and time.
- [ ] Every percentage displays its **denominator/counts**, not just a percentage.
- [ ] Pending cohorts are handled explicitly; immature cohorts are not compared against settled cohorts.
- [ ] Event/transaction IDs exist for deduplication and IdP–verifier–RP–recovery correlation.
- [ ] `verified` events emit **only after commit**, not merely when a proof looks valid.
- [ ] Telemetry loss, event lag, clock skew, schema versions, and policy changes are tracked.
- [ ] Logs contain no OTPs, seeds, private keys, cookies/tokens, recovery codes, or raw biometrics.
- [ ] Dashboard/log access controls, retention periods, and personal data protections are in place.
- [ ] SLOs/alerts are derived from baselines, risk, and real traffic rather than one default threshold for all systems.
- [ ] Runbooks exist for success drops, verifier outages, push bombing, and fraudulent recovery.
- [ ] Metrics are never "fixed" by disabling MFA, infinitely extending OTP windows, or enabling weak fallbacks.
- [ ] You can prove **login/API paths actually enforce MFA** for protected resources.
- [ ] Duplicate, missing, late, retried, multi-instance, and failed RP callback scenarios are tested.
- [ ] Executive reporting covers **residual risk and remediation actions**, not just login counts.

**Conclusion:** a valuable MFA dashboard must tell you **who is protected, whether authentication completes in compliance with policy, which errors hinder legitimate users, and which paths are being abused**. Measure enrollment by **active accounts and credentials**, measure success separately across **challenges, transactions, and sessions**, categorize failures by **security, technical, and UX causes**, and measure recovery by both **access restoration and impersonation risk**. When metrics have clear definitions, are correlated across IdP, verifier, and RP, are protected from secret leakage, and are tied to runbooks, they become genuine operational and incident-response instruments—not just pretty charts.

### References

- [NIST SP 800-63B-4 – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html)
- [NIST SP 800-63C-4 – Federation and Assertions](https://pages.nist.gov/800-63-4/sp800-63c.html)
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html)
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- [OWASP – Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [OWASP – Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [OWASP – Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)
- [W3C WebAuthn Level 3](https://www.w3.org/TR/webauthn-3/)
- [RFC 6238 – TOTP: Time-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc6238)
- [RFC 4226 – HOTP: An HMAC-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc4226)
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)
