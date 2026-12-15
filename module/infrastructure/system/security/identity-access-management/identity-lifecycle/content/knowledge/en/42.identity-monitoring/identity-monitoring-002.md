# Account Anomaly in Identity Monitoring and IAM Identity Lifecycle

An **account anomaly** is an event, behavior, or state of an account that **deviates significantly from policy, lifecycle, approved permissions, or trusted activity patterns**. In identity management, an anomaly may be a sign-in showing indicators of account compromise, an account granted permissions without approval, a service account used outside its intended purpose, or a Leaver account still able to access an application.

Crucially: **an anomaly does not equate to a confirmed incident**. A login from a new IP address may result from a VPN, business travel, or network service; meanwhile, an apparently normal request executed using residual admin permissions after a Mover event may be a clear violation. A monitoring system must combine **behavioral baselines, lifecycle data, and actual authorization evidence**, and then triage before drawing conclusions and taking proportional action.

For example, an employee transfers from Finance to Analytics, yet their ERP account still approves invoices using an old session. The IdP may log a successful login and not consider the IP address unusual, but correlating with the **Mover** event shows `invoice.approve` is no longer valid. This is an important **lifecycle entitlement anomaly**, often warranting higher priority than an isolated geolocation alert.

This lesson belongs to the **Identity monitoring** chapter, within module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE**. The module's goal is controlling the **Joiner–Mover–Leaver (JML)** lifecycle from verification, account and permission provisioning to review and revocation. Account anomaly monitoring connects **IdP, SSO, SCIM, RBAC/ABAC, service accounts, sessions/tokens, auditing, and account reconciliation** to detect residual access.

## 1. Distinguishing Anomaly, Violation, Alert, and Incident

| Concept | Meaning | Example |
|---|---|---|
| **Anomaly** | Deviates from expected pattern or state | Service account calling an API at an unusual hour |
| **Policy violation** | Action/state contrary to verifiable rules | Leaver account still holds admin role |
| **Detection** | Rule or model recognizing a signal | Correlating Leaver with API Permit |
| **Alert** | Notification requiring triage and priority level | Permit-after-Leaver alert |
| **Finding** | Substantiated deviation | Direct grant in SaaS lacking approval |
| **Incident** | Confirmed/managed security event per procedure | Stolen credential used to export data |
| **False positive** | Alert without the assumed violation/risk | VPN causes geo-IP shift |
| **False negative** | Actual risky behavior goes undetected | Local API key logs not collected |

**Do not automatically lock all accounts just because of a high anomaly score**, unless response policy clearly defines conditions and safeguards. Conversely, **do not ignore hard violations** such as post-Leaver access merely because behavior looks familiar.

## 2. Common Account Anomaly Categories

| Category | Signals | Risk to Investigate |
|---|---|---|
| **Authentication** | Multiple failed logins, anomalous MFA challenges | Brute force, password spray, MFA fatigue |
| **Session/token** | Refresh token reuse, post-revoke token use | Session theft, stale session |
| **Authorization** | Permit across tenant, role, or resource boundaries | Broken access control |
| **Privilege escalation** | Admin role added unusually | Unapproved provisioning, takeover |
| **Lifecycle** | Leaver account active or Mover retains old role | Residual access |
| **Provisioning** | Account created outside IAM workflow | Shadow account, orphan |
| **Account ownership** | Owner departed, sponsor/contract expired | Lack of accountability |
| **Non-human identity** | API key used after retirement, workload calls new target | Credential leak or drift |
| **Recovery/break-glass** | Emergency login without an incident | Abuse of emergency path |
| **Data access** | Large-volume reads of sensitive resources | Exfiltration, broken automation |
| **Policy/configuration** | MFA removed, conditional access edited, trust changed | Widening access paths |

An account can exhibit multiple anomaly types simultaneously. Correlation helps separate **symptoms** from **activity chains with real impact**.

## 3. Data Required for Monitoring

Accurate detection requires data from multiple layers:

- **HRIS/contract source**: Joiner/Mover/Leaver status, effective timestamps, manager, partner expiry.
- **IdP/directory**: logins, MFA, account status, groups, sessions, and authentication risk.
- **SSO/OIDC/SAML**: links between IdP sessions, RP sessions, token grants, and clients.
- **SCIM/provisioning connector**: account/group creates, updates, disables, and processing results.
- **Application/ERP/SaaS**: local accounts, entitlements, Permit/Deny authorization, and business actions.
- **PAM/cloud IAM**: privileged role assignments, activations, policy changes, and emergency access.
- **Secrets manager/PKI**: key retrieval, credential rotation/revocation, certificate metadata.
- **CI/CD/Kubernetes**: principals, workload subjects, runners, deployments, and service identities.
- **Resource server/API gateway**: actor, tenant, resource, action, access result.
- **CMDB/workload/partner register**: owner, purpose, contract, environment, and dependencies.

**Do not treat IdP login logs as complete evidence of all access.** APIs can accept previously issued access tokens, SaaS apps have local sessions, and technical apps have API keys independent of SSO.

## 4. Designing an Event Schema for Account Anomalies

A normalized event can use the following metadata:

| Field | Meaning |
|---|---|
| `eventId` | Unique event ID for deduplication |
| `eventTime`, `ingestedAt` | Distinguishes occurrence time from log ingestion time |
| `subjectId`, `accountId` | Links identity to target account |
| `subjectType` | Human, partner, service, machine |
| `clientId`, `workloadId` | Executing application or workload |
| `sourceSystem`, `tenantId` | Source and resource boundary |
| `action`, `resourceRef` | Related action/resource |
| `decision`, `outcome` | Permit/Deny and execution result if available |
| `sessionRef`, `tokenRef` | Protected references, not actual tokens |
| `policyId`, `policyVersion` | Applied rule |
| `lifecycleEventId` | Related JML event |
| `reasonCode`, `riskTier` | Reason/priority level |
| `correlationId` | Connects events across systems |
| `ownerId` | Responsible person/team, enrichable |
| `confidence` | Detector confidence level if applicable |

This is an **illustrative schema**, not a mandatory standard. Do not log passwords, access/refresh tokens, session cookies, private keys, or API keys in plaintext. Even IP addresses, user IDs, and resource IDs require purpose limitation, viewing access controls, and retention limits.

## 5. Behavioral Baselines and Expected State

A baseline can describe a subject's or workload's **normal behavioral pattern**: request frequency, active hours, API types, device posture, or familiar tenants. However, IAM also needs **normative baselines**: should the account exist, who owns it, which permissions are approved, and is the relationship still valid?

| Baseline | Question | Example |
|---|---|---|
| **Behavioral** | How does the account normally operate? | Reporting job runs Monday mornings |
| **Lifecycle** | Is the account eligible to operate? | Contractor contract has not expired |
| **Entitlement** | Which permissions are approved for the account? | Role `invoice.read` |
| **Resource** | Which tenants is the account allowed to access? | Tenant A only |
| **Credential** | Which key/token types are valid? | Non-revoked client certificate |
| **Ownership** | Who certifies and manages the account? | Data Platform team |
| **Operational** | Is there maintenance, disaster recovery, or migration? | Scheduled on-call runbook |

**A familiar behavior can still violate policy**, such as a service account habitually using an overly broad admin role. Conversely, a rare recovery run can be legitimate even if absent from the behavioral baseline.

## 6. Detection Engine: Rules, Correlation, and Analytics

These can be combined:

1. **Deterministic rules:** detect clear violations such as `Leaver AND API Permit`.
2. **Threshold rules:** spikes in login failures or credential retrievals.
3. **Sequence detection:** anomalous login → admin role grant → data export.
4. **Entity correlation:** linking HR identities with secondary accounts and service principals.
5. **Behavioral analytics:** assessing deviations per actor, peer group, and application.
6. **Graph analysis:** finding privilege paths through inherited groups, federated trust, and principals.
7. **Risk scoring:** combining signals by impact, confidence, and freshness.
8. **Threat intelligence:** enriching with indicators once source and context are verified.

An anomaly model should never be the sole final decision source. Model outputs must be **explainable, tested on representative data, and monitored for false positives/negatives**.

## 7. End-to-End Monitoring Diagram

```mermaid
flowchart TD
    H[HRIS / Partner / Workload registry] --> E[Event ingestion]
    I[IdP / SSO / SCIM] --> E
    A[App / API / Cloud / PAM] --> E
    V[Vault / CI-CD / PKI] --> E
    E --> N[Normalize + identity correlation]
    N --> B[Behavioral baseline + desired access]
    B --> D[Rules / anomaly detection]
    D --> Q{Triage and verify}
    Q -->|Legitimate| F[Record false positive / tune]
    Q -->|Violation| R[Contain, revoke, reconcile]
    Q -->|Uncertain| X[Investigate with owner and SLA]
    R --> T[Readback + API negative test]
    T --> S[Audit evidence and closure]
    F --> S
    X --> S
```

**Pipelines can drop logs or delay events**, so coverage and freshness must be measured. A dashboard showing no post-Leaver access **does not prove access is blocked** if no requests were made or logs are missing.

## 8. Authentication Anomalies

Commonly observed signals:

- **Password spray:** multiple identities tried with similar passwords; analyze by source, application, and time window.
- **Credential stuffing:** automated failed/successful logins, potentially IP-distributed.
- **MFA push fatigue:** repeated challenges, especially after successful password login.
- **Impossible travel:** two geographic points in a short interval, factoring in geo-IP confidence.
- **Unfamiliar sign-in:** device, browser, or ASN differing from prior patterns.
- **Authentication method downgrade:** unusual switch from passkey/FIDO2 to a weaker mechanism.
- **Recovery anomaly:** changing MFA/password/recovery methods unlinked to a valid process.
- **Privileged login anomaly:** admin account signing in off-schedule from a new environment.

**Impossible travel is a signal, not absolute proof**, because VPNs, cellular carriers, proxies, and IP geolocation have error margins. Blocking decisions require evaluating context and safe recovery support.

## 9. Authorization Anomalies

Authorization anomalies are especially critical because valid logins can still accompany permissions that are no longer appropriate.

| Signal | What to Check |
|---|---|
| API Permit after Leaver | Which account/token/session is still accepted? |
| Old action Permit after Mover | Stale role, local grant, or JWT claim? |
| Cross-tenant request | Did enforcement Deny, or only the UI? |
| SoD conflict | Is there self-approval or conflicting role combination? |
| Privileged role grant outside change | Who granted it, policy source, and approval? |
| Unexpected inherited role | Nested groups, cloud project parent |
| API Permit after credential revoke | Token TTL, cache, revocation mechanism |
| Local SaaS grant missing in IAM | Provisioning bypass, direct grant |
| Large data export via admin | Business purpose, incident, and authorization |

**Authorization logs must distinguish PDP decisions from PEP enforcement outcomes.** If the policy engine logs `DENY` yet the API still processes the request due to middleware bypass, that is a critical enforcement failure.

## 10. Account Anomalies in Joiner

In the Joiner stage, risks include creating an account for the wrong person, activating too early, or granting permissions beyond birthright.

Checks:

1. Does the new account have valid identity proofing/registration?
2. Has the HR start date or relationship status taken effect?
3. Is the account in the right application, tenant, and environment?
4. Is the account ID duplicated or bound to the wrong employee/partner identity?
5. Are birthright roles computed from trusted HR data?
6. Do privileged entitlements have appropriate requests, approvals, and SoD?
7. Was there a login before the effective date or before mandatory MFA enrollment?
8. Is there a direct grant outside the provisioning workflow?
9. Was a session/token issued while the identity was not yet eligible?
10. Are there target permissions outside the desired state?

A `SCIM_CREATE_SUCCESS` does not prove roles are correct. Target readback and, where risk requires, **positive/negative authorization tests** are needed.

## 11. Account Anomalies in Mover

Mover changes responsibilities. The most useful alert is **old permissions remaining usable after the change timestamp**.

Example:

```text
T0: User holds Finance role
T1: HRIS emits MOVER event to Analytics
T2: IAM requests removing Finance role
T3: SCIM connector completes
T4: ERP API still returns PERMIT for invoice.approve
T5: Detector raises alert STALE_MOVER_ENTITLEMENT
```

An approved propagation delay may exist, but **time-to-deny** must be measured and compared against SLA. Investigation must determine:

- Is the Finance role still directly assigned at the ERP?
- Do sessions/JWTs carry old claims, and are caches refreshing?
- Do inherited groups still grant the entitlement?
- Did the revoke request fail or is the queue delayed?
- Was the old grant retried after revocation?
- Is there an approved, unexpired exception?

**Mover is not just about adding new permissions.** Monitoring must search for both residual permissions and SoD conflicts post-change.

## 12. Account Anomalies in Leaver

Leaver requires clear **hard invariants**: accounts whose relationship has terminated must no longer grant out-of-policy access.

| Access Path | Anomalous Signal |
|---|---|
| IdP login | Login Success after Leaver effective time |
| Refresh token | New tokens still issued for blocked subject |
| RP session | Old cookie still performs business actions |
| Access token | API Permits old permission past SLA |
| Local SaaS account | Account still Active outside exceptions |
| Privileged account | Admin login/activation post-Leaver |
| Personal API key | Key still accesses resources |
| Partner identity | Access after contract expiration |
| Credential custody | Leaver can still read vault or edit pipelines |
| Re-provisioning | Old grant resurrects after revoke event |

**SCIM `active=false` does not guarantee all sessions, tokens, and local roles are invalidated immediately.** Enforcement layers must be tracked. Also, distinguish **Leaver of an employee owning a service account** from **Leaver of a workload**: do not blindly delete production services; transfer ownership, revoke the former employee's custody, and assess credentials.

## 13. Service, Machine, and Non-Human Account Anomalies

Workloads are typically non-interactive, so monitoring must differ from user logins.

| Anomaly | Possible Cause | How to Investigate |
|---|---|---|
| OAuth client uses new audience | Config drift or credential theft | Check issuer, client ID, API scope |
| API key used from unfamiliar workload | Key copied or deployment changed | Correlate runner/host/secret reference |
| Service principal lacks owner | Workload changed teams or orphaned | Check CMDB, approvals, consumers |
| Token issuance spikes sharply | Error loop or abuse | Check traffic and deployments |
| Service account requests new admin role | Privilege escalation | Check IaC/changes/approvals |
| Workload federation subject changes | Repo/branch/env changed or broad trust | Check issuer-subject-audience |
| Old key used after rotation | Consumer did not cut over or attacker | Revoke at issuer, locate copies |
| Retired job still calls API | Old pipeline or residual principal | Check desired state, roles, and tokens |
| Certificate nearing expiry | Missing rotation owner | Notify and schedule replacement |
| Account runs job off-schedule | Maintenance or out-of-purpose activity | Compare against workload schedule |

**Do not send MFA pushes to bots as a general solution.** For machine identities, appropriate measures are managing issuer/trust, certificates, managed identities, workload scope, and resource-server enforcement.

## 14. Orphan and Dormant Accounts

An **orphan account** lacks a verifiable owner or workload/purpose; a **dormant account** has little or no activity over the observation window. The two states are not synonymous.

A disaster recovery account may not log in for months yet still be needed. For suspected abandoned accounts:

1. Identify issuer, account ID, tenant, and effective entitlements.
2. Check workload register, owner, and contract.
3. Check batch schedules, DR runbooks, backup, or emergency access.
4. Cross-reference credential references and actual usage paths.
5. Classify as Keep, Reduce, Transfer, Rotate, Investigate, or Revoke.
6. Do not automatically delete production accounts based solely on `lastUsed`.
7. If credential compromise exists, prioritize blocking per incident runbook.
8. Read back permissions after remediation and mark handling status.

**Finding more orphans may stem from better discovery**, not necessarily worse security. Evaluate alongside inventory coverage.

## 15. Risk Scoring and Handling Prioritization

An alert should be prioritized by **impact, confidence, privilege level, resource sensitivity, and whether permissions are actively usable**.

| Criterion | Increase Priority When |
|---|---|
| Identity status | Leaver/inactive still returns Permit |
| Privilege | Global admin, IAM policy, vault, audit delete |
| Data | Sensitive data or bulk export |
| Credential | Exposed key or token reuse |
| Reachability | API reachable from external environments |
| Source confidence | Events come from trusted target/resource server |
| Cross-system evidence | Multiple sources confirm the same anomaly |
| Activity | Permit and side effects occurred, not just attempts |
| Blast radius | Multiple tenants, projects, or services |
| Time since detection | Residual access exceeds SLA |

Do not sum scores mechanically if signals depend on one another—for example, unfamiliar IP and unfamiliar geography both derived from the same IP. Avoid **double counting**, record reason codes, and maintain a severity adjustment process.

## 16. Alert Triage Workflow

```mermaid
flowchart TD
    A[Account anomaly alert] --> B[Verify source data and correlation]
    B --> C[Check lifecycle, owner, entitlement, incident/change]
    C --> D{Is dangerous behavior ongoing?}
    D -->|Yes| E[Contain per runbook and authority]
    D -->|Unclear| F[Investigate signals, logs, and dependencies]
    E --> G[Revoke / isolate / reduce access]
    F --> H{Legitimate activity?}
    H -->|Yes| I[Close with evidence / tune detector]
    H -->|No| G
    H -->|Uncertain| J[Escalate with owner and SLA]
    G --> K[Readback + negative authorization test]
    K --> L[Post-incident audit and reconciliation]
    I --> L
    J --> L
```

Triage steps:

- Confirm **identity/account mapping** via stable IDs, not just username/email.
- Cross-check request/authorization logs and application business outcomes.
- Look for valid policy changes, JML events, maintenance windows, deployments, or incidents.
- Assess whether active tokens/sessions/credentials remain effective.
- Analyze **resource scope, tenants, inherited roles, and other trust paths**.
- Contact the owner or incident commander per severity; never send secrets over chat.
- Select appropriate containment, avoiding incident expansion through uncontrolled actions.
- Record conclusions and evidence rather than merely flipping alert status to Closed.

## 17. Responding to Account Compromise

When evidence shows compromised credentials or hijacked sessions:

1. Identify affected accounts, principals, clients, tenants, and credential sources.
2. Block access appropriately per incident runbook with pre-authorized authority.
3. Revoke/rotate credentials at the **issuer**, not just by deleting the stored copy in vault.
4. Handle refresh tokens, issued access tokens, and RP sessions per platform capabilities.
5. Inspect roles, policies, groups, and trust bindings modified by the attacker.
6. Trace API Permits, data access, grants, and credential changes.
7. Preserve investigative logs and traces without storing raw tokens in tickets.
8. Provision new protected access paths for legitimate workloads/users when needed.
9. Verify the resource server **Denies old credentials/permissions**.
10. Check secondary accounts, service accounts, and created persistence paths.
11. Record remediation owner, SLA, and post-review results.

**A password reset does not guarantee all self-contained JWTs or app sessions are invalidated.** Response closure must rest on actual blocking and defined residual token windows.

## 18. Time-to-Detect, Time-to-Contain, and Time-to-Deny

Three distinct metrics:

```text
T0: Anomalous event or permission expiration
T1: Detector creates alert
T2: Incident team decides containment
T3: IAM/issuer performs revocation or policy change
T4: Resource server no longer Permits unauthorized actions

Time to detect  = T1 - T0
Time to contain = T3 - T1
Time to deny    = T4 - T0
```

**Time-to-deny cannot be calculated solely from the absence of new logs**: no one may have called the API or the log pipeline may have failed. Negative authorization tests or equivalent enforcement verification are needed, noting verification limits.

For Mover/Leaver, start measuring from **policy/JML effective time** rather than when a report was opened. For temporary/JIT grants, define expiration and termination conditions clearly.

## 19. SIEM Correlation and Example Queries

Assume a centralized system has state tables `lifecycle_events` and `authorization_events`. **API Permit after Leaver** can be detected with an illustrative query:

```sql
-- Illustrative SQL; adjust to actual data and lifecycle versioning.
SELECT
    a.subject_id,
    a.account_id,
    a.source_system,
    a.action,
    a.resource_id,
    a.event_time
FROM authorization_events AS a
JOIN lifecycle_events AS l
  ON a.subject_id = l.identity_id
WHERE l.event_type = 'LEAVER'
  AND a.decision = 'PERMIT'
  AND a.event_time >= l.effective_at;
```

The query yields **investigation candidates**; rehires, multiple lifecycle events, post-termination permitted entitlements, and enforcement outcomes must be handled. If an API log only records PDP `PERMIT` while the request failed before execution, do not assume a business side effect occurred.

Another query to find **new privileged accounts**:

```sql
SELECT subject_id, target_system, role_id, actor_id, event_time
FROM privilege_change_events
WHERE role_classification = 'PRIVILEGED'
  AND approval_reference IS NULL;
```

Missing an approval reference in an event **does not prove lack of approval**; correlation may have failed or a valid emergency workflow may store evidence elsewhere. Cross-check and distinguish missing evidence from policy violations.

## 20. Drift Signals Across IdP, SSO, SCIM, and RBAC/ABAC

| Technology | What to Monitor | Limitations |
|---|---|---|
| **IdP** | Login risk, account disabled, group changes | Does not always control local app sessions |
| **SSO** | Federation, RP logins, logout events | IdP logout may not revoke all RPs |
| **SCIM** | Create/Update/Deactivate, retries, errors | Does not revoke all tokens/keys |
| **RBAC** | Role grant/revoke, inherited permissions | Role names do not capture full effective access |
| **ABAC/PBAC** | Attribute drift, policy version, context | Decisions vary by resource/environment |
| **PAM/JIT** | Elevation, activation, expiry, privileged sessions | Must verify post-expiry revocation |
| **Resource server** | Permit/Deny actions, tenant, scope | May lack actor correlation |
| **Audit/reconciliation** | Desired vs observed, evidence integrity | Does not block access by itself |
| **Secret/PKI** | Credential issuance/rotation/revoke | Deleting a record does not equal revoking tokens |

A system monitoring only "rising login failures" will miss **residual privileges after Mover**, **bots running outside purpose**, and **emergency logins without incidents**.

## 21. Preventing False Positives and Alert Fatigue

Monitoring should not trigger constant erroneous lockouts:

- **Context enrichment:** maintenance schedules, VPNs, NAT addresses, shift changes, and batch calendars.
- **Entity-specific baselines:** differentiate admins, office employees, bots, and DR accounts.
- **Risk-based thresholds:** sensitive privileged actions should not wait for high repetition.
- **Deduplication:** group alerts sharing the same incident, token, or principal.
- **Time-bound suppression:** only for approved use cases, never masking hard violations.
- **Feedback loop:** store false-positive conclusions and root causes.
- **Confidence annotation:** show analysts data sources and freshness.
- **Periodic review:** audit miss rates, analyst feedback, and stale signals.
- **Audited manual overrides:** never turn exceptions into permanent monitoring bypasses.

For example, a corporate VPN may make IP addresses look like another country. Do not discard all unfamiliar IP alerts; improve accuracy using **device trust, session history, and actual actions**.

## 22. Protecting Privacy and Data Quality

Account monitoring may contain IPs, device info, work schedules, and HR relationships. Design principles:

1. **Purpose limitation:** collect for IAM security with clear objectives.
2. **Data minimization:** avoid copying full resource payloads unnecessarily.
3. **Access control:** restrict who views events and queries accounts.
4. **Retention:** durations matching obligations, avoiding indefinite retention.
5. **Integrity:** protect logs against unauthorized alteration/deletion.
6. **Separation of Duties:** audited individuals cannot alter/delete their own evidence.
7. **Secret redaction:** mask tokens, cookies, passwords, keys, OTPs.
8. **Timestamp quality:** separate event time from ingestion time.
9. **Correlation quality:** avoid mislinking identities via recycled emails.
10. **Transparency and review:** mechanisms to verify valid false positives.

A `LoginFailed` event may contain a non-existent username, someone else's typed name, or an old alias; avoid attributing it automatically to a specific employee when correlation is uncertain.

## 23. Audit Evidence for an Anomaly

An investigation record should store:

| Field | Role |
|---|---|
| `caseId`, `alertId` | Links detector and investigation |
| `detectionRuleVersion` | Explains rule at detection time |
| `subjectId/accountId` | Related identity/account |
| `sourceEventRefs` | Protected log references |
| `lifecycleContext` | Joiner/Mover/Leaver and timestamps |
| `expectedEntitlements` | Approved desired permissions |
| `observedEntitlements` | Actual permissions at target |
| `authorizationEvidence` | Permit/Deny and enforcement outcome |
| `triageDecision` | Legitimate, suspicious, confirmed violation |
| `containmentActions` | Disable/revoke/isolate and outcomes |
| `verification` | Readback and negative authorization tests |
| `owner`, `deadline` | Remediation accountability |
| `closedAt`, `reviewer` | Closure certification |

Record only **non-sensitive token references/fingerprints** when needed. Putting raw bearer tokens into reports creates a credential theft path from the audit system itself.

## 24. End-to-End Detection Testing

| Scenario | Expected Outcome |
|---|---|
| Joiner account exists before effective date | Alert or hard deny per policy |
| User Login Success from valid new IP | Risk evaluation, no automatic compromise verdict |
| Login failures across multiple accounts | Correlation identifies password-spray pattern |
| Repeated MFA pushes | Alert/response against MFA fatigue |
| Mover removes Finance role | Finance API Denies within SLA |
| Leaver retains RP session | Detect Permit if API genuinely still grants access |
| SCIM disable yet local SaaS role stays | Reconciliation creates finding |
| Retired OAuth client still requests tokens | Lifecycle-violating issuance alert |
| Old service key used post-rotation | Credential residue alert |
| Workload from tenant A calls resource B | API Denies and logs proper scope |
| Break-glass used outside an incident | Alert requiring post-review |
| Account granted admin outside workflow | Alert and approval cross-check |
| Risk engine/collector stops sending logs | Health alert for missing coverage |
| Duplicate/out-of-order events | No false findings or dropped revocations |
| Log contains raw access token | Redaction/quality test fails |
| Incident remediation executed | API negative test proves deny |
| Compromised credential whose owner departed | Escalate to backup owner/security |
| Rarely active emergency identity | Do not auto-delete merely for dormancy |

Tests should use **test identities, test resources, and labeled synthetic events** to avoid risky activity or unintended production impact.

## 25. Operational Metrics for Account Monitoring

| Metric | Meaning |
|---|---|
| **Detection coverage** | In-scope systems/account types with data sources |
| **Event freshness** | Log collection latency |
| **Time to detect** | From event to alert |
| **Time to contain** | From detection to blocking measures |
| **Time to deny** | From revocation effective time to API denial |
| **True-positive rate** | Share of alerts confirmed valuable |
| **False-positive rate** | Share of false alerts per definition |
| **Missed detection rate** | Misses in labeled test sets |
| **High-risk residual access** | Sensitive permissions remaining post-Mover/Leaver |
| **Unowned active NHA** | Active ownerless machine/service accounts |
| **Uninvestigated high-severity alerts** | Unassigned high-risk alerts |
| **Overdue remediation** | Findings past SLA |
| **Privileged activity coverage** | Logging coverage for admin/break-glass |
| **Re-provision incidents** | Old grants resurrecting after revoke |
| **Verified closure rate** | Cases with readback/negative test and audit |

**Rising alert counts** do not prove conditions worsened: they may reflect newly expanded log coverage. Evaluation must examine test samples, detection quality, and actual risk reduction.

## 26. Common Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Treating any new IP as compromise | Locks out legitimate users | Multi-signal triage |
| Viewing authentication logs only | Misses local API rights and residual tokens | Target authorization logs |
| Not correlating HR/JML | Misses Permits after Leaver | Stable identity IDs |
| Monitoring human identities only | Misses OAuth clients/API keys | Machine identity telemetry |
| Deleting accounts by old last-used | Breaks DR or periodic batches | Owner/purpose verification |
| Not distinguishing PDP/PEP | Logs Deny while API still executes | Enforcement verification |
| Ownerless alerts | Findings go unaddressed | Ownership/escalation |
| Optimizing alert count over risk | Misses privilege anomalies | Risk-based metrics |
| Ignoring policy versions | Difficult to reconstruct decisions | Versioned rules |
| Not observing log loss | Silent false negatives | Pipeline health checks |
| Resetting password and closing incident | Tokens/sessions still Permit | Session/token revoke tests |
| Trusting SCIM responses only | Local roles remain active | Target readback |
| Allowing old grants to retry | Privilege resurrection | Lifecycle fencing + reconciliation |
| Logging plaintext tokens to SIEM | Exposes credentials | Secret redaction |
| Failing to recognize SoD | Self-approvals persist | Transaction authorization logs |

## 27. Account Anomaly Monitoring Implementation Checklist

- [ ] Clearly define account anomalies, hard violations, and incident criteria.
- [ ] Inventory IdP, HRIS, SCIM, app, cloud IAM, vault, and CI/CD sources.
- [ ] Correlate identities/accounts/workloads using stable IDs.
- [ ] Track human, partner, privileged, and non-human accounts.
- [ ] Maintain both behavioral baselines and desired-state/entitlement baselines.
- [ ] Implement detection rules for post-Leaver Permit and post-Mover residual roles.
- [ ] Monitor OAuth token issuance, refresh reuse, and session anomalies.
- [ ] Monitor admin roles, SoD, break-glass, and privileged activations.
- [ ] Alert on credentials/keys used after retirement or rotation.
- [ ] Distinguish confidence from impact in risk scoring.
- [ ] Support triage with owners, SLAs, exceptions, and escalations.
- [ ] Never treat geolocation alone as proof of compromise.
- [ ] Maintain response runbooks and operational impact controls.
- [ ] Perform target readback after remediation.
- [ ] Run negative API tests when concluding permissions are revoked.
- [ ] Measure event freshness, coverage, and log pipeline health.
- [ ] Enforce schema/versioning, deduplication, and event ordering.
- [ ] Protect PII, tokens/secrets, and audit integrity.
- [ ] Conduct periodic false-positive/negative testing.
- [ ] Never close cases merely because alerts disappeared from a dashboard.

## 28. Self-Check Questions

**Scenario A:** An employee logs in from a new IP after enabling a VPN. Can account compromise be concluded? **No.** Source, device, MFA, session, and behavior must be verified, not location alone.

**Scenario B:** IdP disabled a Leaver, yet the ERP still logs `invoice.approve=PERMIT`. What is this? **A high-risk residual access anomaly**, requiring investigation of the RP session, target roles, and tokens.

**Scenario C:** A backup job has not logged in for six months. Should the service account be automatically deleted? **No** if the workload still has a DR purpose; verify the owner and runbook.

**Scenario D:** SCIM returned success for a role revoke, yet the old access token is still accepted by the API. Can the case be closed? **Not yet**; measure time-to-deny and verify API authorization.

**Scenario E:** An alert contains a full credential bearer token. What is the issue? **Monitoring itself caused secret leakage**; restrict access, handle the exposure incident, and implement redaction.

**Scenario F:** The PDP logs Deny, but the backend bypasses the PEP so the transaction still executes. Conclusion? **Policy enforcement failure**; logging Deny alone is insufficient.

**Scenario G:** The engineer owning a service account leaves the company, while the job keeps running. What should be done? **Transfer ownership and revoke the former employee's custody**, rather than blindly deleting a valid account.

**Scenario H:** The detector recorded no Permits after Leaver. Is that proof all access is invalidated? **No.** There may have been no requests or missing logs; negative testing is needed if proving deny is the goal.

## Key Takeaways

**Account anomaly monitoring** must detect not only unusual login behavior but also **account or permission states that violate lifecycle and current policy**. A reliable system requires **multi-source data, identity correlation, behavioral baselines and desired state, risk-based triage, controlled response, readback, and negative authorization testing**. Combine **Joiner–Mover–Leaver, IdP/SSO, SCIM, RBAC/ABAC, service/machine identities, sessions/tokens, auditing, and reconciliation** to identify **residual access**, reduce false positives, and **prove revocation measures have taken effect at target systems**.
