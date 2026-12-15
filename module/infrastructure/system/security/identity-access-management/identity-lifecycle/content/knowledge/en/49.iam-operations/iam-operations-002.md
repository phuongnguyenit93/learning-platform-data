# Handling Account Lockout in IAM: Investigation, Recovery, and Prevention

## 1. Objectives of the Account Lockout Procedure

**Account lockout** is a state where an account is temporarily prevented from authenticating after violating a system's lock condition, typically exceeding failed sign-in attempts within a time window. Depending on the platform, locks may expire automatically or require an authorized operator to unlock. Lockout is a control against consecutive password guessing; it can also signal a misconfigured application or an ongoing attack.

In **IAM operations**, handling a lockout is not as simple as clicking **Unlock**. The operator must determine **which system denied access, the root cause of failure, the validity status of the identity, and whether signs of an attack exist**. Mistakenly unlocking a suspended or terminated account can defeat controls in the **Joiner–Mover–Leaver (JML)** model.

This lesson focuses on handling account lockouts across **IdP, SSO, SCIM, RBAC/ABAC, service accounts, and audit**, aiming to restore legitimate access, reduce residual access, and prevent repeat lockouts.

**After this lesson, you will be able to:**

1. Distinguish authentication-failure lockouts from account disablement, policy blocks, and missing application permissions.
2. Accurately interpret signals from the IdP, directory, SSO, and target applications to identify the lockout source.
3. Apply a runbook for identity verification, risk assessment, root-cause remediation, controlled unlocking, and verification.
4. Handle special cases: Joiner, Mover, Leaver, privileged accounts, service accounts, and mass lockouts.
5. Establish auditing, monitoring, and post-incident preventive lessons.

> **Scope limitations:** Button labels, error codes, failed attempt thresholds, auto-unlock durations, and administrative procedures vary across providers. The steps below form a reference runbook; any changes in a real system must follow operator permissions, security policies, and organizational response procedures.

## 2. Recognizing the Actual State: Not Every Sign-In Error Is a Lockout

| State | Typical Symptom | Primary Direction |
|---|---|---|
| **Account lockout** | Repeated wrong passwords, platform records temporary lock | Investigate retries, verify subject, then unlock per policy |
| **Disabled / deactivated** | Account turned off by admin, HR/JML, or SCIM sync | Check disablement decision; do not unlock arbitrarily |
| **Suspended** | Temporarily suspended due to HR, legal, or security | Wait for authorized owner to confirm reactivation conditions |
| **Risk/Conditional Access block** | Location, device, risk level, or login condition not met | Identify blocking policy, resolve condition; Unlock alone won't help |
| **MFA failure** | Lost device, MFA method failure, MFA prompt denied | Recover method using strengthened verification |
| **Password expired / reset required** | User must change password | Perform valid change/reset; Unlock may not be required |
| **SSO protocol failure** | OIDC/SAML misconfiguration, token, trust, clock skew, or claims error | Investigate IdP and Service Provider |
| **Authorization denied** | IdP sign-in succeeded but app lacks RBAC role or fails ABAC | Check permissions and approvals; do not reset password |
| **Local app lockout** | Application's local account locked even though SSO works | Resolve at application and inspect local login path |
| **Throttling / rate limit** | API or client receives rate limiting | Reduce retries, wait out quota, inspect request source |

**Authentication** answers "did the subject authenticate successfully?", whereas **authorization** answers "what actions is the subject permitted to perform?". A person may authenticate successfully yet lack permission to view data; that situation is not fixed by unlocking or re-granting old roles.

An **Active** status in the IdP also does not prove the account is valid across every application: SCIM may have deprovisioned it at the app, active sessions may not have been revoked, or local accounts may bypass SSO. Conversely, locking the IdP does not automatically revoke all refresh tokens, API keys, and independent sessions in applications.

## 3. Account Lockouts Can Occur Across Multiple Layers

~~~mermaid
flowchart LR
    U[User or workload] --> APP[Application]
    APP -->|OIDC / SAML SSO| IDP[Identity Provider]
    IDP --> DIR[Directory / Credential Store]
    IDP --> POLICY[MFA / Risk / Access Policy]
    APP --> LOCAL[Local Authentication]
    HR[HRIS / Contractor Source] --> JML[JML Orchestration]
    JML --> IDP
    JML -->|SCIM / API| APP
    IDP --> LOG[Audit / SIEM]
    DIR --> LOG
    APP --> LOG
    POLICY --> LOG
~~~

In the flow above, identify the **failure decision point** rather than looking solely at the UI error banner:

- **IdP or directory:** maintains lockout state, failure counters, and password policy; can impact multiple applications sharing SSO.
- **MFA/risk engine:** blocks based on context, behavior, or security conditions, not necessarily tied to password counters.
- **Target application:** may retain its own local login mechanism, tokens, sessions, or policies.
- **SCIM/provisioning:** updates accounts from JML; an inactive status may be intentional Leaver behavior.
- **Auxiliary channels:** VPN, SSH, enterprise Wi-Fi, mobile apps, service agents, and legacy protocols may keep sending stale passwords and cause repeated lockouts.

**Rule:** check logs from the system generating the lock state. Do not assume the application displaying the error message is where the problem originated.

## 4. Input Data and Operational Responsibilities

### 4.1. Minimum Profile for a Lockout Request

| Field | Purpose |
|---|---|
| Ticket ID and correlation ID | Link the request, sign-in events, and administrative actions |
| Immutable Subject ID | Match the same subject across HR, IdP, and applications; avoid relying solely on email |
| Application, client, and login method | Identify IdP SSO, VPN, API, or local authentication |
| Occurrence timestamp, timezone | Correlate events accurately and detect simultaneous failures |
| Error code / error category | Distinguish lockout, MFA, federation, provisioning, and authorization |
| Identity lifecycle state | Active, Pending, Suspended, Terminated, or Mover in progress |
| Attack indicators and impact | Single user, multiple users, admin account, production service |
| Approver and outcome | Trace decisions and post-remediation verification |

**Never** request or store passwords, OTP codes, recovery codes, access tokens, or raw secrets in tickets/logs. Record only reference IDs and necessary facts, adhering to PII access controls.

### 4.2. Who Handles It?

| Role | Responsibility |
|---|---|
| Service Desk / L1 | Intake, verify requester per approved workflow, collect symptoms |
| IAM Operations / L2 | Investigate IdP/directory, pinpoint lockout source, execute Unlock, and verify |
| Security Operations (SOC) | Investigate credential stuffing, password spraying, account compromise, direct containment |
| HR or sponsor | Confirm employment/contractor status, effective date, reactivation authority |
| Application Owner | Investigate local accounts, connector retries, and application permissions |
| PAM/Security Owner | Approve operations on privileged and break-glass accounts |

**Safety conditions:** requester is reliably verified; JML source confirms the subject is allowed to sign in; no active security/HR hold exists; lock cause has been classified; operator holds valid administrative permissions.

## 5. Decision Tree Upon Receiving an Account Lockout Ticket

~~~mermaid
flowchart TD
    A[Receive ticket / alert] --> B{Right subject verified?}
    B -->|No| C[Hold request, verify via standard channel]
    B -->|Yes| D{JML permits access?}
    D -->|Pending / Suspended / Leaver| E[Do not Unlock; consult HR / Security]
    D -->|Active| F{Signs of compromise / attack?}
    F -->|Yes or not ruled out| G[Escalate to SOC and containment]
    F -->|No| H{Denial source?}
    H -->|IdP / Directory / App local| I[Analyze logs and retry source]
    H -->|MFA / Risk| J[Security recovery workflow]
    H -->|RBAC / ABAC| K[Permission workflow, do not Unlock]
    H -->|SSO / SCIM| L[Investigate config / provisioning]
    I --> M[Fix cause of lockout]
    M --> N{Approved and conditions met?}
    N -->|No| O[Keep state and record exception]
    N -->|Yes| P[Unlock at authoritative source]
    P --> Q[Valid test sign-in and verify permissions]
    Q --> R[Audit, monitor repeat lock, close ticket]
~~~

The SOC branch may require keeping the account locked, revoking sessions, rotating credentials, or inspecting unusual successful logins. Do not automatically transition from a security alert to Unlock.

## 6. SOP-AL01 — Intake, Identity Verification, and JML Conditions

**Trigger:** user reports login failure or system alerts on account lockout. **Owner:** Service Desk in coordination with IAM.

1. Create a ticket with source, timestamp, application, error code, and contact channel. Reuse an existing ticket for the same incident to avoid duplicate actions.
2. Match the subject via **immutable subject ID** in IAM/HR. If emails collide, names changed, or mappings are ambiguous, pause processing and verify manually.
3. Verify the requester using an **approved identity proofing process**; do not rely solely on email when the email or account is at risk of compromise. Do not ask for passwords or MFA codes.
4. Check the HR/contractor source to determine **Active, Pending Joiner, Mover, Suspended, or Terminated Leaver**. Record effective times and any holds.
5. Check whether the account holds high privileges, affects production, or has SOC alerts; escalate priority accordingly if so.
6. Collect symptoms with minimal attempts: application, login method, device, time, error appearance, and event/correlation ID. Instruct the user to **stop retrying repeatedly** during investigation.

**Pass criteria:** requester is verified, identity and JML state are accurate, and the ticket has target systems and sufficient facts to inspect logs. If the subject is Leaver/Suspended, **do not unlock**; route the request to authorized HR/Security/owners.

## 7. SOP-AL02 — Investigating the Lockout Source and Sign-In Trail

### 7.1. Lookup Procedure

1. Search **sign-in events** at the IdP by subject ID, application, and time window, noting log latency and timezone.
2. Inspect authentication outcome, failure reason, client type, MFA status, device context, location/risk signals, and evaluating policy.
3. If authentication is delegated to a directory or hybrid architecture, check the lockout decision point inside the directory; avoid unlocking at the wrong source only to be overwritten by sync.
4. Inspect target application logs: local lockout, session, token, SAML/OIDC validation, user inactive, missing role, or access policy errors.
5. Check recent events from JML, SCIM, and RBAC/ABAC. A policy-compliant permission change or deactivation may explain the error.
6. Analyze scope: single subject, single client, multiple users sharing an IP, or multiple apps failing simultaneously after a deploy.

### 7.2. Illustrative Log

~~~json
{
  "event_id": "signin-example-081",
  "timestamp": "2026-11-23T09:12:05+07:00",
  "subject_id": "person-1042",
  "application_id": "portal-web",
  "authentication_source": "corporate-idp",
  "outcome": "DENIED",
  "reason_category": "ACCOUNT_LOCKED",
  "client_type": "browser",
  "source_network_ref": "network-context-42",
  "device_ref": "device-014",
  "correlation_id": "corr-example-310"
}
~~~

This is **mock data**; actual field names and error codes depend on the platform. In production, do not place raw tokens, passwords, or sensitive PII into tickets.

### 7.3. Reading Error Patterns

| Symptom | Hypothesis | Investigation Path |
|---|---|---|
| Repeated failures from one device after password change | Credential cache, VPN, or old client | Identify retrying client, update credentials safely |
| Multiple accounts probed from one or more IPs | Password spraying / credential stuffing | Escalate to SOC, check for anomalous successes interspersed |
| IdP reports success, app reports denied | Role, claim, SCIM, session, local app | Compare actual state against expected RBAC/ABAC permissions |
| Errors after device/location change | Conditional Access/MFA | Review policy and device status |
| Multiple apps fail after config change | Federation, cert, routing, clock skew, outage | Check recent changes |
| Regular lockouts even when user is idle | Scheduled task, agent, script, legacy auth | Trace source client and retry schedule |
| Account disabled by JML | Leaver/Suspend or bad source data | Verify decision with HR/sponsor before reactivation |

Do not treat an unfamiliar IP as definitive proof of an attack, nor a familiar IP as proof of safety. Combine multiple signals and Security assessment.

## 8. SOP-AL03 — Handling by Root-Cause Category

### A. Legitimate User Entered Wrong Password

Once the user is verified, identity is Active, and logs match legitimate attempts, instruct them to stop retrying. If policy provides **self-service unlock/timeout**, follow that mechanism; if forgotten, use **Self-Service Password Reset (SSPR)** or an approved admin reset process. Confirm the user updated credentials on their other devices before unlocking. Never ask them to send their password, disable MFA, or create shared passwords.

### B. Application or Device Holding Stale Credentials

Sources can include VPN, mail clients, enterprise Wi-Fi, phones, old laptops, scheduled tasks, or scripts. Identify the **client ID/device/time window**, coordinate with the owner to stop retries safely, clear or update credentials via appropriate tools, and only then unlock. If a production service depends on it, follow change/incident processes to prevent cascading outages.

**Common phenomenon:** Unlock succeeds, then locks again minutes later because a job keeps sending the old password. Repeatedly unlocking treats only the symptom. Fix the retry source and monitor for at least one relevant execution cycle.

### C. Suspected Brute Force, Spraying, Credential Stuffing, or Compromise

Signals may include multiple accounts locked close together, anomalous access origins, targeted admin accounts, or suspicious successful logins. The primary actions are **preserve evidence and escalate to SOC**, inspect successful sign-in events, impact scope, MFA status, active sessions/tokens, and potentially exposed credentials.

SOC may direct containment such as blocking clients per policy, revoking sessions, resetting/rotating credentials, and keeping the account locked. Reopening must await approved recovery conditions; user confirmation alone does not rule out an ongoing attack.

### D. MFA, Risk Policy, or Conditional Access

If sign-in is blocked due to non-compliant device, lost MFA, or elevated risk, identify the **specific policy** and follow device remediation, identity proofing, and MFA recovery workflows. Do not relax org-wide policies or bypass authentication factors to resolve a single ticket. If compromise is indicated, Security must review before resetting MFA methods.

### E. SSO, Provisioning, or Authorization

If the IdP authenticates successfully but the application denies access, check OIDC/SAML, audience/issuer, claims, provisioning status, RBAC roles, and ABAC conditions. If the user was not SCIM-created or is inactive due to Leaver, handle at the **JML source and connector**. If permissions are unapproved, route to the access request workflow; never re-assign old groups just to bypass the error.

## 9. SOP-AL04 — Controlled Unlock and Outcome Verification

**Trigger:** genuine lockout confirmed, JML permits access, root cause resolved or controlled, no active security hold, and authorized operator available.

1. Verify ticket, subject ID, exact lockout source, identity proofing evidence, Security assessment, and approvals matching account sensitivity.
2. Choose a platform-supported action: **wait for auto-unlock expiration**, self-service recovery, or admin unlock at the **system owning the lockout state**. Do not guess commands meant for another platform.
3. If credential issues were found, perform secure password reset/rotation; consider revoking sessions/tokens when compromise is suspected. Restore MFA via a separate workflow.
4. Limit repeated sign-in tests; let the **user sign in themselves** via an authorized channel, avoiding support staff knowing passwords. Verify MFA/Conditional Access flows genuinely pass.
5. Reconcile the account and entitlements at the target application against **desired state**. IdP login success does not guarantee correct data permissions; do not open broad permissions for testing.
6. Monitor new lockout events and retry sources over a window matching task schedules; if the account re-locks, return to root-cause investigation.
7. Record the audit event, operator, timestamp, valid sign-in result, permission state, and open exceptions. Close the ticket only when acceptance criteria are met.

### Pre-Unlock Conditions

| Check | Decision |
|---|---|
| Subject and requester verified? | No → hold ticket, continue proofing |
| HR/JML state allows login? | No → do not Unlock |
| Unresolved hold or attack? | Yes → escalate to SOC/owner |
| Lockout source and reason known? | No → continue checking logs |
| Retries from failing client? | Yes → fix source first or apply controls |
| Appropriate approval/authorization obtained? | No → take no action |

### Three-Layer Verification

| Layer | Confirmation Signal | Limitation |
|---|---|---|
| **IdP/directory** | Lockout state cleared, valid sign-in succeeds | Does not prove target account and roles are right |
| **Application** | Session created and permitted actions succeed | Does not prove old sessions/tokens were revoked after incident |
| **Monitoring** | No new lockouts from failing source in reasonable window | Still needs checking if jobs run on long schedules |

## 10. Impact of Joiner–Mover–Leaver on Unlock Decisions

### 10.1. Joiner

New hires before their start date, without identity verification, MFA enrollment, or account provisioning may receive a generic "Account blocked" message. The proper action is tracing **HR/sponsor source → effective date → IdP active → MFA → SCIM user → RBAC/ABAC roles**. Do not activate prior to the authorized time. If the IdP is active but SCIM has not provisioned, fix the connector and verify the app rather than resetting passwords.

### 10.2. Mover

When changing departments, users may lose old roles, receive new ones, or face different ABAC/MFA conditions. An "Access denied" message after a role change may reflect **policy-compliant permission revocation**, not a lockout. Evaluate the old-permission removal delta and approved new permissions, while checking SoD and old sessions. Never re-grant old groups just to make an error disappear: doing so creates **residual access**.

### 10.3. Leaver and Suspended

For departed personnel, expired contractors, or suspended accounts, denied sign-in is usually the intended security goal. Do not flip IdP/SCIM status from inactive to active based merely on a support request. If a leaver needs to hand over data, use an appropriate recipient delegation workflow rather than reactivating the Leaver identity. If HR recorded the status by mistake, the authoritative source must fix the data and emit an **approved reactivation event**, followed by a current-permissions review instead of restoring all historical grants.

### 10.4. SCIM and Application-Level Locks

SCIM can update user state at target applications, e.g., **active = false** during deprovisioning. If manually edited in the app while desired state at the IAM source remains inactive, the connector may sync it back. Therefore, resolve the **authoritative source and actual–desired drift**, then verify in both the IdP and the application. SCIM deactivation must not be defaulted into a password-based account lockout classification.

## 11. Special Cases: Privileged Accounts and Service Accounts

### 11.1. Admin / PAM Accounts

Sign-in failures on cloud admins, directory administrators, PAM accounts, or production systems are high-risk signals. Perform strong identity verification and inspect sign-in history, unusual origins, privileges, and recent activity. If compromise is suspected, coordinate with SOC, preserve logs, revoke sessions/rotate credentials appropriately, and unlock only with approval.

**Break-glass** is used solely under predefined emergency procedures: authorized personnel, secure authentication, logging, time limits, post-review, and rotation when needed. Never use emergency accounts to bypass standard user verification.

### 11.2. Service Accounts and Workload Identities

Service accounts can lock out due to scheduled jobs, multiple instances sharing a secret, unsynchronized rotation, or scripts storing old passwords. Blindly unlocking causes repeated failures and potential service outages.

1. Identify **technical and business owners**, dependencies, job schedules, failing sign-in origins, and impact scope.
2. Check secret versions/rotation in the vault, client configuration, and credential caches; never print secrets to logs/tickets.
3. Coordinate with the owner to pause or adjust retries under change/incident processes, updating the secret across all instances.
4. Unlock per approval, verify the workload runs with **least privilege**, and do not elevate IAM permissions just to get past errors.
5. Monitor across job cycles and consider migrating to **managed identities**, workload federation, or short-lived credentials where feasible.

When an employee who was the former owner of a service account leaves, transfer ownership and re-evaluate grants/secrets. Do not arbitrarily delete a service account with production dependencies; equally, do not retain a Leaver's personal permissions or keys.

## 12. Lockout Storm: Multiple Accounts Locked Simultaneously

A **lockout storm** can result from password spraying, bad password sync, faulty clients, policy changes, misconfigured connectors, or directory outages. The runbook must address this at incident scale:

1. Count distinct **affected subjects** by time window, client, IP/network, application, privileged users, and recent deployments.
2. Classify as a security or operational incident; both teams may need to coordinate. Assign an incident commander and accountable owners based on impact.
3. Maintain brute-force protections; isolate retrying clients safely or deploy containment per SOC direction.
4. Avoid bulk unlocking before fixing the root cause, especially when Active and Leaver accounts are mixed together.
5. Recover in priority order of critical systems, observing sign-in successes, new lockouts, MFA failures, sessions, and app errors.
6. Record root cause, impact scope, remediation time, monitoring/rule updates, and owners to prevent recurrence.

### Scenario: Job Using Stale Secret Across Multiple Servers

The vault rotated a service account secret, yet three servers still run old configurations and retry authentication every 15 minutes. If the operator merely unlocks, the account will quickly re-lock. The sensible workflow is **identify failing source via logs → update secret version on instances → stop bad retries → verify job/privileges → Unlock → monitor across more than one job cycle**.

### Scenario: Password Spraying

Hundreds of employees lock out simultaneously, with logs showing wrong password attempts across many accounts in a short span from multiple origins. This may be a password spraying campaign. Prioritize SOC scoping, checking for suspicious successful logins, preserving logs, and containment before controlled recovery.

## 13. Pseudocode for Ticket Orchestration

This is **pseudocode**, not executable IdP APIs or commands. Each platform has different lockout mechanisms, permissions, and event semantics.

~~~text
handle_lockout(ticket):
    subject = resolve_immutable_subject_id(ticket)
    verify_requester_identity(subject, ticket)

    lifecycle = read_authoritative_lifecycle(subject)
    if lifecycle not in ["ACTIVE", "APPROVED_REACTIVATION"]:
        record(ticket, "BLOCKED_BY_LIFECYCLE")
        route_to_hr_or_security_owner(ticket)
        return

    evidence = read_auth_events(subject, ticket.time_window)
    cause = classify_failure(evidence)

    if cause.suspicious or has_security_hold(subject):
        escalate_to_soc(ticket, evidence.references_only)
        record(ticket, "SECURITY_REVIEW_REQUIRED")
        return

    if cause.category in ["AUTHORIZATION", "PROVISIONING", "SSO"]:
        route_to_owner(ticket, cause.category)
        return

    if cause.category != "ACCOUNT_LOCKOUT":
        follow_matching_recovery_policy(ticket, cause)
        return

    remediate_bad_retry_source(subject, cause)
    confirm_unlock_authorization(subject, ticket)
    unlock_at_authoritative_source(subject, cause.source)

    verify_user_sign_in_without_collecting_secrets()
    verify_required_application_entitlements()
    monitor_for_repeat_lockout()
    record_audit_and_close_or_escalate(ticket)
~~~

When multiple events occur concurrently, guard against race conditions. An old Unlock request must not reactivate an account that just became a Leaver; the workflow must check the JML version/state **immediately before acting** and ensure deprovisioning takes priority per policy. An API timeout also does not prove an operation failed: read target state before idempotent retries.

## 14. Common Diagnosis and Recovery Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Unlock immediately when user messages "I'm locked out" | May re-enable a Leaver or security-held account | Check identity proofing, JML, and Security |
| Check only IdP, ignore apps | User remains locally locked or lacks roles | Reconcile both auth source and applications |
| Reset password when IdP already reports sign-in success | Fails to fix SSO/authorization errors | Investigate claims, SCIM, RBAC/ABAC, policies |
| Raise lockout threshold / disable MFA to cut tickets | Weakens anti-attack controls | Fix root cause, appropriate rate-limiting, recovery workflows |
| Repeatedly unlock service accounts | Causes periodic lockouts and outage risk | Trace retries, update secrets, monitor jobs |
| Rely solely on IP for assessment | Easy to misclassify legitimate traffic vs attacks | Aggregate multiple risk signals and history |
| Unlock and immediately close ticket | Misses repeat lockouts or wrong entitlements | Verify sign-in, actual access, and monitoring window |
| Re-grant old roles for a Mover | Creates residual access | Respect desired state and permission approvals |

In **hybrid directory** environments, the actual lockout source may reside in a different directory than the cloud UI visible to the operator. Identify the authentication source, inspect replication/propagation and logs at the decision-making system, and avoid random actions across multiple consoles.

## 15. Monitoring, Metrics, and Audit Evidence

### 15.1. Metrics to Track

| Metric | Meaning |
|---|---|
| **Lockout rate** | Distinct locked accounts per time window, segmented by user/service/admin |
| **Repeat lockout rate** | Re-lockout rate within monitoring window post-remediation; reveals unresolved root causes |
| **Time to diagnose / restore** | Elapsed time from ticket to cause identification and policy-compliant restoration |
| **Security escalation ratio** | Share of tickets involving suspected attacks or sensitive accounts requiring SOC |
| **Client/source distribution** | Common lockout sources: browser, VPN, directory, agent, job, local app |
| **JML conflict incidents** | Unlock requests conflicting with Pending, Suspended, or Leaver states |
| **Unresolved retry backlog** | Clients/connectors generating auth errors and their persistence duration |

SLOs/SLAs must be defined by the organization based on risk levels. For example, **P0** when attacks target privileged accounts or many users, **P1** when a service identity disrupts critical systems, and **P2/P3** for single-user cases by impact. These are illustrative classifications, not universal thresholds or standard SLAs.

### 15.2. Sample Audit Record

~~~yaml
ticket_id: IAM-LOCKOUT-EXAMPLE-042
correlation_id: corr-example-310
subject_id: person-1042
event_type: ACCOUNT_LOCKOUT
source_system: corporate-idp
lifecycle_state_at_check: ACTIVE
identity_verification_ref: verification-112
sign_in_evidence_refs:
  - signin-081
  - signin-082
root_cause_category: STALE_CLIENT_CREDENTIAL
remediation:
  action: update-client-credential-and-unlock
  operator_ref: iam-operator-07
  approval_ref: approval-19
  executed_at: "2026-11-23T09:23:00+07:00"
verification:
  sign_in: SUCCESS
  expected_application_access: VERIFIED
  repeat_lockout_observed: false
  evidence_ref: signin-085
case_status: CLOSED
~~~

Values are **mock data**. Evidence must link **ticket → subject/identity proofing → JML state → log events and diagnosis → approval → action → verification → closure or SOC escalation**. Restrict audit access, retention periods, and personal data per policy. Never include passwords, OTPs, tokens, or secrets in records.

## 16. Acceptance Checklist for Service Desk and IAM

| Stage | Criteria to Meet |
|---|---|
| **Intake** | Ticket, subject ID, application, timestamp, and error description complete |
| **Verification** | Requester identity-proofed per policy |
| **JML** | Account permitted to log in, no unresolved holds |
| **Investigation** | Correctly classified authentication/authorization/provisioning; lockout source identified |
| **Security** | Compromise/spraying assessed, escalated to SOC when needed |
| **Root cause** | Failing retry source fixed or controlled |
| **Approval** | Authorized operator, recorded |
| **Recovery** | Operated at the authoritative source for the exact subject |
| **Verification** | Valid sign-in and target app RBAC/ABAC permissions accurate |
| **Closure** | No repeat lockout within appropriate monitoring window; complete audit |

Never mark **Resolved** solely from a console "Unlocked" message while the user still fails or a job continues sending wrong credentials.

## 17. Practice Scenarios

### Scenario A — Joiner Blocked Before Start Date

An employee starting tomorrow receives an app invite today and gets an "Account blocked" notice. HRIS is in Pending state. **Approach:** verify effective date and activation workflow. Do not Unlock before the authorized time; if HR data is wrong, fix it at the authoritative source and rerun JML.

### Scenario B — Mover Lost Application Access

An employee transfers from Support to Finance. IdP sign-in succeeds, Finance portal reports "Access denied" because the new role is not yet approved. **Approach:** route through access request, verify SoD and Finance permissions. Do not reset passwords or restore old Support permissions.

### Scenario C — Leaver Requests Login to Retrieve Documents

A contractor whose contract expired claims their account is locked and needs to download files. SCIM already set the app account inactive. **Approach:** maintain Leaver state; route the request to an authorized data handover workflow.

### Scenario D — Service Account Locks Every 15 Minutes

Logs show a server still using an old secret in a scheduled task. **Approach:** update credentials in vault and client config, stop failing retries, check dependencies, then Unlock; close only after observing multiple job cycles.

### Scenario E — Spraying Alert Alongside Simultaneous Employee Lockouts

Multiple accounts face bad attempts from unusual sources; one employee insists they simply forgot their password. **Approach:** SOC assesses scope and containment first, verifies each subject individually, addresses at-risk credentials/sessions, and then performs controlled unlocks.

## 18. Operational Conclusions

Proper account lockout handling must **verify the requester, respect JML state, pinpoint the exact error source, eliminate retry causes, assess attack indicators, recover per policy, and verify effective access**. The Unlock button is just one action inside that control chain. Auditing and post-remediation monitoring ensure legitimate users regain access while invalid accounts and residual access remain blocked.
