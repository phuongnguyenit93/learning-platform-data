# IAM RTO and RPO: Restoring Access Without Restoring Revoked Permissions

## 1. Objectives and Context

An incident in an **Identity and Access Management (IAM)** system can stop employees from logging into applications, block workloads from fetching tokens, stall provisioning requests, or prevent permission revocations from taking effect. Yet logins working again **is not enough** to declare IAM safely recovered: the system must also ensure identities, groups, permissions, and revocation states are accurately restored.

In the **IAM resilience** chapter of module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`, two core disaster recovery (*DR*) objectives are:

- **RTO — Recovery Time Objective:** maximum acceptable outage duration under agreed recovery targets.
- **RPO — Recovery Point Objective:** maximum acceptable data loss upon recovery, typically expressed as the time gap between restored data state and the incident point.

This lesson links **Joiner–Mover–Leaver (JML)** with identity sources, **Identity Providers (IdPs)**, **Single Sign-On (SSO)**, **SCIM**, **RBAC/ABAC**, service accounts, privileged access, and auditing. The goal is knowing **how to set RTO/RPO per IAM capability, measure actual values, choose architectures, test, and catch cases where technical recovery completes while residual access lingers**.

> **Core Principle:** IAM is considered safely recovered only when it both meets required service availability and preserves the integrity of access decisions and revocation obligations. Never restore an old copy and blindly allow all accounts to operate as before.

## 2. What Is RTO?

**Recovery Time Objective (RTO)** is the target **maximum duration from a defined disruption point until the required service capability is restored per acceptance criteria**. It is a **target**, not a measured recovery time.

For example, an organization mandates restoring centralized login within **60 minutes** of disruption onset. During an incident:

- Login loss is confirmed at **10:00**.
- Operations detects the outage at **10:07**.
- IdP infrastructure comes back online at **10:38**.
- Critical SSO/OIDC/SAML flows and application-level permission checks complete at **10:52**.

If acceptance criteria require accurate logins and invalid-permission blocking at critical apps, **actual recovery time is 52 minutes**, not 38 minutes. Thus:

\[
\mathrm{Actual\ Recovery\ Time}=10{:}52-10{:}00=52\text{ minutes}
\]

Against a 60-minute target, **RTO is met** in this example.

**Never use detection time as the starting point** if the commitment counts from actual service disruption. Detection latency is part of recovery time and must be measured separately to improve monitoring.

### 2.1. How Does RTO Differ from MTTR and SLO?

| Concept | Question | Notes |
|---|---|---|
| **RTO** | How long at most is allowed to restore a capability? | Business/technical target by incident type and service |
| **Actual Recovery Time / RTA** | How long did a specific incident actually take to recover? | Measured from disruption start until acceptance criteria pass |
| **MTTR** | On average, how long does a class of incidents take to restore/repair? | MTTR definition must be published; some measure fix time, others recovery time |
| **Availability SLO** | Over a long window, what percentage of time/requests succeed? | Does not replace RTO for a specific major disaster |
| **MTPD/MAO** | Maximum tolerable disruption before business impact becomes unacceptable | Business impact analysis parameter; typically guides RTO |

An IdP can meet its monthly availability SLO while violating RTO during a major outage. Conversely, hitting RTO once does not prove long-term availability meets expectations.

### 2.2. "Recovery" Criteria Must Be Expressed as Behaviors

For IAM, criteria must never be just "process running" or "HTTP 200." Depending on RTO scope, criteria may include:

1. **Valid** users authenticate and receive sessions/tokens per policy.
2. Critical applications verify signatures, metadata, audiences, and access conditions from the new IdP.
3. **Leavers**, revoked permissions, and disabled accounts **cannot** reuse old rights.
4. **Movers** are not mistakenly re-granted prior-role permissions.
5. Workloads access APIs via valid machine identities and credentials; decommissioned workloads do not regain credentials.
6. The system records audit logs, maintains traceability, and detects drift; if logging is not yet fully restored, approved operational restrictions apply per policy.
7. Disrupted flows have a plan to drain event queues, approvals, and grants/revocations.

If only **minimal login** is restored in a controlled degraded mode, name that capability and its RTO explicitly; do not report that all IAM components are back to normal.

## 3. What Is RPO?

**Recovery Point Objective (RPO)** is the **maximum acceptable data loss when recovering from an incident**, usually expressed in minutes or hours of data at risk of not being restored. For IAM databases, RPO covers identities, account links, groups, roles, policies, disabled states, exceptions, Joiner–Mover–Leaver events, and configurations needed to reconstruct access decisions.

For instance, RPO is set to **5 minutes**. If an incident strikes at **10:00**, an option recovering consistent state only up to **09:54** leaves a **6-minute** unprotected window up to the incident time, **missing the RPO target under recovery-point-age measurement**. An option recovering state up to **09:58** has a **2-minute** gap and meets the target **on time**, yet must still check whether critical events between 09:58 and 10:00 were lost or reapplied.

Notation:

- \(t_0\): time of disruption/incident requiring recovery.
- \(t_r\): **latest consistent recoverable state** timestamp.
- \(RPA\): gap to actual recovery point (*Recovery Point Actual*, under recovery-point-age convention).

\[
\mathrm{RPA}=t_0-t_r
\]

Evaluate per this rule: \(RPA \le RPO\).

**Distinguish time gaps from actually lost records.** If the latest record committed at 09:55 and all logs up to that point restore, zero records may be lost even though \(t_0-t_r\) is 5 minutes. Conversely, losing a single critical revocation event inside a tiny window can render recovery **unsafe**. Therefore, also reconcile **committed vs. replayed event watermarks/sequences**, not just backup clocks.

### 3.1. RPO Is Not Backup Frequency

Backing up every 5 minutes **does not guarantee a 5-minute RPO**. Backups can fail, lack consistency, lack decryption keys, omit federation config, or miss post-snapshot events. RPO holds meaning only when you can **actually restore** a consistent dataset to the required point.

- **Snapshot/backup:** captures point-in-time state; usually straightforward to restore, but creates gaps between backups.
- **Point-in-time recovery (PITR):** combines snapshots with change logs/WAL to restore to a consistent timestamp.
- **Synchronous replication:** reduces data-loss windows for durably acknowledged writes across fault domains, at latency cost and network-partition trade-offs.
- **Asynchronous replication:** boosts availability, yet commits on the primary site may not have reached the secondary site.
- **Durable event sourcing/event logs:** supports replaying JML and entitlement states, while requiring checks on ordering, idempotency, completeness, and log security.

**Zero RPO (RPO = 0)** is a strong commitment: zero committed changes within scope may be lost. Never claim RPO 0 merely because you have multiple regions or a message queue; prove commit semantics, durable acknowledgements, quorum/consensus, and matching site-loss scenarios.

### 3.2. Sensitive IAM Data Cannot Arbitrarily Be "Temporarily Lost"

Suppose a **09:59 Leaver event** requires locking an account, while the IdP recovery point holds data only up to **09:58**. After a 10:00 outage, the old copy may show that user as **active** again.

Even if general configuration RPO is 5 minutes, letting a departed employee log back in is a severe control breach. Events such as **account locks, privileged-role revocations, exposed tokens/secrets, and mandatory policy edits** require stronger safeguards, such as:

- **Independent, durable** JML/revocation event journals.
- Reconciliation against authoritative **HRIS**, service registries, or entitlement systems.
- Temporarily blocking subjects whose latest state is unverifiable under **fail-closed** principles where risk demands.
- Ordered, deduplicated event replay verifying state at the IdP **and target applications** before permitting access.
- Authoritative emergency controls to block sessions, tokens, and credentials if state resurrection is detected.

Never interpret "5-minute RPO" as permission to reactivate banned accounts for 5 minutes. **Permitted technical data loss** and **mandatory security invariants** are related constraints, not identical ones.

## 4. How Do RTO and RPO Differ?

| Attribute | RTO | RPO |
|---|---|---|
| What it bounds | **Service outage duration** | **Data interval at risk of loss or needing reconstruction** |
| Common units | Minutes/hours until capability returns | Minutes/hours of recovery-point age |
| Question | "When do auth/grant/revoke flows return?" | "How fresh is the state we can restore?" |
| Key dependencies | Failover, DNS, routing, IdP, apps, operations, testing | Backups, replication, WAL/event logs, consistency, replay |
| IAM acceptance condition | Policy-compliant access flows resume | Identities, permissions, and change events are not mis-restored |
| Practical measurement | Verified recovery timestamp minus disruption onset | Incident timestamp minus consistent recovery point, plus commit/event checks |
| Risk of optimizing only one side | Fast recovery while stale permissions resurrect | Fresh data while auth service remains unusable |

A design can have **great RPO** via replication yet **poor RTO** because SAML, DNS, or signing keys need manual reconfiguration. Conversely, spinning up a standby IdP in minutes from an old snapshot delivers **good RTO, poor RPO**, risking unauthorized privilege restoration.

## 5. Classifying IAM Capabilities to Set RTO/RPO

IAM is **a chain of capabilities**, not a single server. Define RTO/RPO per component and per **end-to-end journey**.

| Capability | Consequence of Failure | Data Needing Accurate Recovery |
|---|---|---|
| **IdP / authentication & token issuance** | Users/workloads cannot newly authenticate | Identity status, MFA, policies, disabled state, keys, and metadata |
| **SSO / OIDC, OAuth 2.0, SAML federation** | Apps reject identities or tokens | Client configs, redirect URIs, SAML metadata, signing keys, trusts, session policies |
| **Directory / groups / roles** | Wrong permission mappings, policies unevaluated | Group memberships, RBAC roles, ABAC attributes, policy versions |
| **Provisioning / SCIM / connectors** | Joiners/Movers miss accounts or new roles | Requests, approvals, workflow state, mappings, event queues |
| **Deprovisioning / revocation** | Leavers/Movers retain invalid access | Revocation events, deadlines, accounts/credentials, token/session state |
| **PAM / break-glass** | Loss of incident response capability or abused admin rights | Privileged identities, vaults, temp grant mechanisms, auditing |
| **Service/workload identity** | APIs and pipelines fail or reuse stale credentials | Service owners, policies, key/cert lifecycles, workload federation |
| **Access review / governance** | Reviews or certifications miss schedules | Review decisions, campaign scopes, remediation status |
| **Audit / security telemetry** | Hard to prove actions and detect abuse | Immutable logs, security events, correlation, time integrity |

One system's RTO does not automatically equal the **business journey's** RTO. For instance, the IdP may be running while a critical app still rejects tokens due to mismatched metadata or signing keys: the "valid user signs into app" journey has not recovered.

### Illustrative Tiered Target Table — Examples Only, Not Universal Standards

| Capability | Illustrative RTO | Illustrative RPO | Additional Conditions |
|---|---:|---:|---|
| SSO login for critical apps | 60 minutes | 5 minutes for routine config/identity | Never reactivate disabled identities; verify both sign-in and deny |
| Offboarding / sensitive privilege revocation | 15 minutes for emergency blocking | Zero loss of committed revocation decisions | Fail-closed, durable journals, and target reconciliation |
| Standard SCIM provisioning | 4 hours | 15 minutes, with replay of approved requests | Queue processing and idempotency; never over-provision |
| Access review campaigns | 24 hours | 1 hour | Preserve approvals, revoke decisions, and historical evidence |
| Service account registry | 2 hours | 15 minutes | Never resurrect revoked secrets/roles; owners verified |

These numbers serve only to practice **tiered prioritization**. Real deployments require Business Impact Analysis (*BIA*), regulatory requirements, security risk, app dependencies, infrastructure capability, vendor terms, and cost analysis.

**A single RTO/RPO for "all of IAM" lacks necessary granularity**: central login may be mission-critical needing fast recovery, while review reports tolerate slower restoration. Yet emergency revocation may matter more for security than creating new accounts.

## 6. Relationship to Joiner–Mover–Leaver

### 6.1. Joiner: Never Lose Approved Provisioning Requests

When a new hire arrives, HRIS or an authoritative HR source verifies details, the IdP creates the identity, SSO enables login, SCIM/APIs create accounts, and **RBAC/ABAC** assigns roles or attributes. If provisioning fails:

- **RTO:** how soon are creation/grant flows restored to acceptance criteria?
- **RPO:** are any approved requests, identity–account mappings, workflow states, or provisioning events lost?
- **Safety:** does replay create duplicate accounts, grant rights twice, skip approvals, or apply overly broad default roles?

For example, a workflow receives a Joiner approval at 09:55, crashes at 10:00, and restores from a 09:50 snapshot. Without event logs/reconciliation, the approved request vanishes. Letting staff resubmit without idempotency keys can spawn two accounts or dual grant paths. Sound designs **replay valid requests using immutable IDs** and reconcile target accounts before creating new ones.

### 6.2. Mover: Recovery Must Never Bring Old Permissions Back

A Mover event can simultaneously **grant new permissions and strip old ones**. RPO protects not only new grant records, but also **revocation decisions** and RBAC/ABAC attribute updates.

For example, an employee changes departments at 09:58 and loses sensitive data-export rights. Restoring a 09:50 directory copy and replaying old roles to apps can resurrect invalid permissions. Recovery must apply latest state from authoritative sources, reconcile grant paths, and **never replay obsolete commands**.

### 6.3. Leaver: Revocation State Is Critical Security Data

For Leavers, missing a termination event can let unauthorized individuals log in or keep using active tokens. Prioritize:

1. Identify Leaver events by **effective time**, not merely when IAM received notice.
2. Persist disable/revoke decisions in durable channels; define clear precedence if multiple sources exist.
3. Control sign-ins and sessions/tokens even when the primary site is lost.
4. Reconcile state across **IdP, SSO, and target applications** post-restore.
5. Track unproven revocation obligations; maintain access blocks or restrictions per policy.

**Fast login RTO that lets Leavers log back in is a security integrity failure.** A fallback path allowing every previously active account through without checking current state is not a safe IAM recovery strategy.

### 6.4. Non-Human Identities (NHI): Protecting Credentials and Owners

Service accounts, bots, workload identities, service principals, and API clients also need owners, purposes, least privilege, credential lifetimes, and revocation policies. Incidents can disrupt workload federation, token signing, secrets management, or certificate validation.

During recovery, never reload API keys or secrets **revoked due to leaks**, even if they sit inside old backups. Separate **restoring configuration metadata** from **reactivating credentials**, check rotation/revocation histories, and audit service dependencies.

## 7. Recovery Architecture and Commonly Overlooked Dependencies

IAM components can recover across different layers:

```mermaid
flowchart TD
    A[HRIS / partners / service owners] --> B[Verified JML events]
    B --> C[IdP / directory / RBAC-ABAC]
    C --> D[SSO / OIDC / SAML / tokens]
    D --> E[Critical apps and APIs]
    C --> F[SCIM / provisioning / deprovisioning]
    F --> E
    G[(Snapshots, WAL, and immutable event logs)] --> H[Restore standby region/site]
    H --> C
    H --> F
    I[Controlled backups of configs, signing keys, and vaults] --> H
    B --> J[Reconcile latest JML events]
    H --> J
    J --> K{Permissions and security state consistent?}
    K -->|No| L[Keep blocked / replay / reconcile]
    L --> J
    K -->|Yes| M[Test valid logins and invalid denies]
    M --> N[Restore traffic and write audit]
```

The diagram shows logical flow and does not imply every component restores strictly linearly. Document these dependencies in the **DR runbook**:

| Dependency | What to Protect and Test |
|---|---|
| **DNS, load balancers, network, firewalls** | New login endpoints route to the right site; no loops or broken return paths |
| **KMS/HSM and signing keys** | IdP/token signer uses valid accessible keys with safe protection, rotation, and rollback |
| **OIDC clients and SAML trusts** | Redirect URIs, issuers, audiences, metadata, signing certs, and lifetimes |
| **MFA/conditional access** | Not accidentally bypassed during failover; valid logins still meet rules |
| **Databases and directories** | Consistency of identities, groups, disabled states, policy versions |
| **SCIM connectors** | Credentials, endpoints, queues, retries, API rate limits, deduplication |
| **Time synchronization** | Clocks govern token expiry, certificates, audit timestamps, and access decisions |
| **Secrets/vaults** | Keys/secrets recovered under control; revoked values never resurrected |
| **Audit pipelines** | Trails writable, retrievable, integrity-protected, and continuous pre/post-incident |
| **Emergency procedures** | Who can trigger DR, break-glass, approve traffic cutover, execute failback |

For **SaaS-operated IAM**, customers do not always control standby sites, backup frequency, or internal RPO. Investigate vendor SLAs, config export/restore capabilities, alternate/emergency admin plans, and customer responsibilities. Never assume "multi-region SaaS IdP" automatically equals RPO 0.

## 8. Strategies to Shrink RTO and RPO

### 8.1. Distinguishing High Availability from Disaster Recovery

**High availability (HA)** strives to sustain service when a component fails, usually via multiple instances, zones, or automated failover. **Disaster recovery (DR)** focuses on recovering from faults beyond routine fault tolerance, such as region loss, data corruption, compromised credentials, or bad cluster-wide configurations.

Replication can **propagate logical mistakes**: accidental disablements, bulk group deletions, or bad configs quickly spread to all replicas. Therefore, maintain point-in-time/immutable backups and **controlled restoration paths**, not just hot replicas.

### 8.2. Architectural Options

| Option | Benefits | Trade-offs / Risks |
|---|---|---|
| **Warm standby** | Pre-staged secondary site cuts provisioning time | Sync lag; must verify config/keys and routing |
| **Active-active** | Sustains service if one site drops | Hard to sync policies, user states, revocations, conflicts, and split-brain |
| **Synchronous commit for critical state** | Shrinks loss window for committed writes | Higher write latency; partitions can hurt availability |
| **Asynchronous replication + WAL/event replay** | Cost/performance flexibility, point-in-time recovery | Must manage lag, event gaps, ordering, and idempotency |
| **Immutable backups / PITR** | Recovers prior to logical errors or wiping attacks | Slower restore; requires integrity checks and decryption keys |
| **Controlled degraded mode** | Preserves essential business capabilities | Must cap scope and avoid auth/policy bypass |
| **Break-glass** | Enables emergency remediation when primary IdP fails | Requires MFA/credential hardening, scope caps, dual control, and audits |

**Never use system-wide "fail-open" to hit RTO.** For example, letting cached users access resources regardless of disabled states shrinks downtime while creating unauthorized access exposure.

### 8.3. Fail-Closed Without Infinite Paralysis

**Fail-closed** means denying access when required permission state cannot be verified. It is the safe choice for sensitive privileges and unconfirmed identities. Yet blind fail-closed without backup plans can cause severe business disruption.

Designs should **tier access**:

- Admin rights, sensitive data, Leavers, or revoked credentials: enforce strict state verification; never grant without policy-required proof.
- Lower-risk actions: may permit authenticated caches/sessions for bounded intervals **only if pre-designed, risk-assessed, and approved**.
- Break-glass: assigned owners, approvals/compensating controls, expirations, logging, and post-recovery revocation.

Not every app can instantly revoke **self-contained access tokens**. If consumers check only signatures/expirations, issued tokens persist until expiry absent introspection/denylists/target blocks. Thus, IAM RTO/RPO must account for **application authorization behavior**, not just IdP status.

## 9. Comprehensive DR Example: Checking RTO and RPO

Suppose a self-hosted IdP/SCIM system has illustrative targets:

- **RTO for critical logins:** at most **60 minutes**.
- **RPO for routine identity/role state:** at most **5 minutes** by recovery-point age.
- **Security invariant:** all **committed Leaver locks / sensitive privilege revocations** must be reconciled before reopening sensitive access paths.
- **Boundary:** recovery counts only once authentication **and** baseline access decisions pass verification at critical apps.

The incident unfolds as follows:

| Timestamp | Event |
|---|---|
| **09:50** | Latest database snapshot |
| **09:58** | Secondary site event log confirmed consistent up to this mark |
| **09:59** | HRIS emits Leaver event; primary IdP processes it, event not yet replicated to secondary |
| **10:00** | Primary site goes down — RTO/RPO clock starts |
| **10:40** | Secondary site restores config and state up to 09:58 |
| **10:46** | HRIS reconciliation catches missing 09:59 Leaver on secondary; account kept blocked |
| **10:50** | Leaver event verified, durably applied, and reconciled with targets |
| **10:55** | Valid login and Leaver denial tests pass; critical traffic reopens under monitoring |

Conclusions:

1. **Actual recovery time = 55 minutes** from 10:00 to 10:55; meets the 60-minute RTO.
2. At 10:40, the 09:58 consistent recovery point yields **preliminary RPA = 2 minutes** against 10:00; by time gap alone, it appears to meet the 5-minute RPO.
3. **Cannot be declared safe at 10:40**, because the 09:59 Leaver event was missing. Security constraints required handling it before reopening access.
4. After reconciliation/replay at 10:50, the Leaver event is restored and verified. Record **actual RPO by truly recovered data** and **access-block evidence** separately; never claim "zero data loss" across all record types if any sources remain unreconciled.

Had revocation restoration missed 10:55 and the system reopened Leaver access at 10:41, **technical RTO might have passed on paper while security recovery failed**.

### 9.1. RTO Met, RPO Missed

Suppose the secondary site opens logins in 20 minutes using a **09:40** backup for a 10:00 outage; recovery-point age is **20 minutes**, exceeding the 5-minute RPO. If recent role edits/revocations cannot be reconstructed, keep access restricted or apply data from trusted sources before declaring proper recovery.

### 9.2. RPO Met, RTO Missed

Suppose data replicates synchronously right up to the pre-incident commit, yet restoring signing keys, DNS, and SAML trusts on the secondary takes **90 minutes**. Zero lost changes are confirmed, yet the **60-minute RTO is violated**.

## 10. Sample IAM Recovery Procedure

A DR runbook should include at least these steps:

### Step 1 — Declare Incident and Define Scope

Identify affected capabilities: new logins, token refreshes, MFA, SCIM, deprovisioning, permission groups, PAM, vaults, or logging. Record **incident_started_at**, detection source, severity, and assigned owner. Never substitute `detected_at` for outage start time if they differ.

### Step 2 — Safeguard Before Switching Sites

Contain spread: prevent split-brain, preserve evidence, lock risky grant paths via approved emergency controls, protect backups and decryption keys. If signing key/secret compromise is suspected, trigger key rotation; never restore and reuse untrusted secrets.

### Step 3 — Select a Consistent Recovery Point

Inspect backups/snapshots/WAL and event watermarks, compute **recovery point age**, verify integrity and KMS access. Identify potentially missing events: Leavers, Movers, admin revocations, policies, grant approvals, NHI rotations. Never pick an untested snapshot merely for having a recent timestamp.

### Step 4 — Restore Infrastructure and Trust Relationships

Start required components; verify directory/database, issuers, token signing, OIDC clients, SAML metadata, DNS, critical apps, MFA, and audit pipelines. Where feasible, test in isolation before taking live traffic.

### Step 5 — Replay and Reconcile JML State

Reconcile events from HRIS, partner registries, and service owners. Replay events in order with idempotency; resolve conflicts between stale events and newer policies. Verify **no duplicate Joiners**, **no resurrected Mover rights**, **no reactivated Leavers**, and **no revived revoked NHI credentials**.

### Step 6 — Functional and Security Testing

Run both **allow** and **deny** tests (positive/negative): valid users log in; departed users denied; disabled accounts cannot get new tokens; revoked Mover roles fail; target apps reflect state; authorized workloads run while expired credentials fail.

### Step 7 — Open Traffic Safely, Monitor, and Record RTA

Shift traffic only once criteria pass. Log `recovered_at`, remaining degraded capabilities, event queue health, failing connectors, and authoritative sign-off. For partial recovery, specify which service tiers met RTO and which did not.

### Step 8 — Failback, Postmortem, and Proving RPO

When the primary is safe, execute failback without creating state conflicts. Compare event sequences, account/entitlement counts, policy changes, audits, and revocation obligations. Review measured RTO/RPO, residual risks, and action items before the next drill.

## 11. Measuring Actual RTO/RPO from Drills and Incidents

A DR tracking table may include:

| Field | Explanation |
|---|---|
| `exercise_id` / `incident_id` | Drill or incident ID for auditing |
| `service_tier`, `capability` | Measured IAM capability, e.g., auth or SCIM |
| `incident_started_at`, `detected_at` | Disruption onset and detection timestamp |
| `recovered_verified_at` | Timestamp meeting functional and control criteria |
| `rto_target_minutes`, `rto_actual_minutes` | RTO target and measured duration |
| `recovery_point_at`, `rpo_target_minutes` | Consistent recoverable data point and RPO target |
| `last_committed_event_id`, `last_replayed_event_id` | Event chain verification, gap detection |
| `security_checks_passed` | Results for valid identities and blocked Leavers/Movers/credentials |
| `log_integrity_checked`, `source_coverage` | Audit reliability and reconciliation scope |
| `exceptions`, `owner`, `approved_degraded_mode` | Exceptions, decision maker, and degraded-mode terms |

Illustrative PostgreSQL calculation using a **hypothetical** table `iam_dr_exercise_result` storing one row per `exercise_id`/capability:

```sql
WITH measured AS (
    SELECT
        exercise_id,
        capability,
        incident_started_at,
        recovery_point_at,
        recovered_verified_at,
        rto_target_minutes,
        rpo_target_minutes,
        security_checks_passed,
        ROUND(
            (EXTRACT(EPOCH FROM (
                recovered_verified_at - incident_started_at
            )) / 60.0)::numeric, 2
        ) AS rto_actual_minutes,
        ROUND(
            (EXTRACT(EPOCH FROM (
                incident_started_at - recovery_point_at
            )) / 60.0)::numeric, 2
        ) AS rpa_minutes
    FROM iam_dr_exercise_result
    WHERE incident_started_at IS NOT NULL
      AND recovered_verified_at IS NOT NULL
      AND recovery_point_at IS NOT NULL
)
SELECT
    exercise_id,
    capability,
    rto_target_minutes,
    rto_actual_minutes,
    rto_actual_minutes <= rto_target_minutes
        AS rto_time_target_met,
    rpo_target_minutes,
    rpa_minutes,
    rpa_minutes <= rpo_target_minutes
        AS rpo_time_target_met,
    security_checks_passed,
    (
        rto_actual_minutes <= rto_target_minutes
        AND rpa_minutes <= rpo_target_minutes
        AND security_checks_passed = TRUE
    ) AS basic_recovery_acceptance_met
FROM measured
ORDER BY exercise_id, capability;
```

**Intentional limitation of the example:** `basic_recovery_acceptance_met` aggregates only **three hypothetical checks**; it does not fully prove zero lost committed records, zero event log gaps, complete target inventory, or absence of lingering old tokens. Before audit use, add checks for **event watermarks, revocation recovery, source completeness, log integrity, and per-service acceptance criteria**.

If `recovery_point_at` falls after `incident_started_at` due to replaying events created during recovery, recovery-point age turns negative; track the **RPO mark at incident time** separately, sanitize data, and never report negative numbers as "better than zero RPO." A single RPO across sources with unsynchronized snapshots is also misleading: compute per **critical dataset**.

### 11.1. Supporting Metrics to Track

- **Detection latency:** detection time minus disruption onset.
- **Failover start latency:** time to decide and initiate failover.
- **Recovery verification time:** time between infrastructure startup and verified journeys/security state.
- **Replication lag:** replica delay, recording lag near the incident.
- **Backlog age:** count and age of un-replayed SCIM/JML events.
- **Rejected/duplicate event count:** signs of lost or mis-replayed events.
- **Unreconciled critical revocations:** critical revocation duties unverified post-DR.
- **Drill coverage:** percentage of components, flows, and failure modes drilled.

Publish **target RTO/RPO** and **measured values** separately. Never report "RPO = 5 minutes" as an achievement if that is merely a number written in policy docs.

## 12. Designing Realistic Resilience Tests

Drills should test **capacity loss**, **data loss**, **integrity loss**, and **external-IdP dependencies**. Suggested test matrix:

| Scenario | What to Prove | Conditions Never to Omit |
|---|---|---|
| Loss of one IdP instance/zone | Valid auth continues or recovers on target | MFA and deny policies stay enforced |
| Site/region loss | DNS/network/token issuance failover succeeds | SAML/OIDC issuers, keys, and target apps align |
| Corrupted database or accidental group delete | PITR/backups recover consistently | No revoked roles/entitlements resurrect post-backup |
| Disrupted SCIM events | Queues/retries work and replay safely | No duplicate accounts, no inverted Mover–Leaver order |
| Leaver near site-loss time | Disable/revoke decisions preserved or reconciled | Leaver identity stays blocked post-restore |
| Mover transfers during DR | Old role removal and new grant reconciled | Prevent privilege creep, SoD conflicts |
| Pre-incident revoked tokens/secrets | Access is not reactivated | Inspect issued tokens, secret/cert rotation |
| NHI owner changes or workload retires | Old credentials and roles remain invalid | Never pull untrusted secrets from backups |
| Audit system loss | Reconstruct and protect critical evidence | Never run sensitive ops indefinitely beyond allowed logging bounds |
| Failback to primary site | No loss of newer secondary-site state | Check split-brain, sequencing, and conflicts |

For drills, use **test accounts, non-sensitive data, or approved environments** whenever possible. If testing production, enforce impact limits, rollback, technical owners, and risk controls. Never randomly cut live IdP infrastructure outside change management.

### Acceptance Criteria Must Include Negative Testing

"Logins work" is insufficient. Include at minimum:

1. **Positive authentication:** valid identity logs in and receives tokens with accurate issuer/audience/claims.
2. **Negative authentication:** disabled/Leaver identity is rejected.
3. **Authorization:** valid new rights apply; removed Mover rights no longer work.
4. **Sessions/credentials:** sessions or tokens slated for revocation are rejected within system capabilities and policy requirements.
5. **Provisioning/revocation correctness:** all critical JML events take effect effectively once.
6. **Auditability:** failover steps, logins, denials, role edits, and revocations hold matching traces/evidence.
7. **Service restoration:** representative apps work via real SSO, not just IdP health checks.

If any critical safety check fails, record the drill as **recovery not accepted**, even if infrastructure came up under RTO.

## 13. Common Design Mistakes

1. **Setting RTO to container startup time:** fails to measure real users logging into applications.
2. **Defining RPO as "backup every 5 minutes":** omits checking whether backups restore and whether events are missing.
3. **Failing to tier IAM services:** using identical targets for auth, SCIM, audits, reviews, and privileged revocations.
4. **Testing only successful logins:** omitting checks that Leavers/disabled accounts are denied.
5. **Restoring old snapshots and replaying stale rights blindly:** re-grants Mover roles and revives revoked credentials.
6. **Treating logical replication as independent backup:** bad configs and accidental deletions replicate to every site.
7. **Overlooking OIDC/SAML signing keys and metadata:** IdP comes up while apps reject tokens/assertions.
8. **Failing to make KMS/vault/DNS/time sync redundant:** secondary site lacks key dependencies, stretching real RTO.
9. **Failing open to hit RTO:** allowing unverified access or expired caches.
10. **Leaving break-glass unprotected:** overly broad emergency credentials, missing audits, or unrevoked access.
11. **Assuming IdP disable voids every session:** standalone tokens and local accounts may keep working.
12. **Ignoring duplicate and out-of-order SCIM events:** replay spawns duplicate accounts or reapplies removed permissions.
13. **Skipping HRIS/NHI registry reconciliation post-restore:** loses Leavers, Movers, or service owner changes.
14. **Claiming RPO 0 without checking durable writes/quorum:** pretty replication lag graphs do not prove zero lost commits.
15. **Failing to save drill audit evidence:** cannot prove recovery timestamps, drift, or safety decisions.
16. **Forgetting failback:** returning primary with stale data overwrites newer state.
17. **Ignoring target app behavior:** IAM recovers while SaaS app permissions remain unsynced.
18. **Keeping RTO/RPO on paper without regular testing:** commitments remain operationally unproven.

## 14. Self-Check Questions

**Question 1.** SSO drops at 10:00, the IdP server restarts at 10:30, yet apps take until 10:48 to accept tokens and verify deny policies. Target RTO is 45 minutes. Outcome?

**Answer:** Actual recovery time is **48 minutes**, not 30. **RTO of 45 minutes was missed** if criteria require accurate logins and app-level access enforcement.

**Question 2.** An incident hits at 12:00, latest consistent recoverable backup is at 11:56, and RPO target is 5 minutes. What is recovery-point age? Is it enough to declare safety?

**Answer:** **4 minutes**, meeting RPO by recovery-point age. However, committed changes between 11:56 and 12:00—especially revocation decisions—must be reconciled before declaring recovery **safe**.

**Question 3.** Directory backup is from 09:50; outage hits at 10:00. A Leaver was disabled at 09:58. Should a secondary site restoring the 09:50 snapshot permit logins for that identity?

**Answer:** **No.** Reconcile the Leaver event from authoritative sources, preserve the disabled state, and verify zero access remains. Fast recovery must never resurrect revoked rights.

**Question 4.** A secondary site replicates databases near real time, yet mismatched SAML metadata and signing keys break app logins for 90 minutes. Is this an RTO or RPO failure?

**Answer:** Primarily a **service-journey RTO** and trust-configuration dependency issue. Data RPO may be strong, yet SSO capability has not properly recovered.

**Question 5.** Post-DR, replaying an old SCIM command creates an extra account instead of updating the existing one. What needs fixing?

**Answer:** Identity–account binding keys, idempotency, event ordering, target-state reconciliation, and workflow acceptance criteria—not just tuning RTO/RPO times.

**Question 6.** Two admin rights were revoked pre-incident, yet restoring an old backup brings admin group memberships back. If login works and RTO was met, can the drill close as a pass?

**Answer:** **No.** Authorization integrity was violated. Remove stale permissions, check all grant paths, and prove revocations hold.

**Question 7.** An organization sets auth RTO to 30 minutes and general config RPO to 10 minutes. Can a 10-minute RPO apply by default to an API key just revoked for secret exposure?

**Answer:** **No.** Revoking compromised credentials is a critical security control; protect it from data loss, block access at target systems, and follow secure credential recovery/reissuance workflows.

**Question 8.** During an IdP outage, an app auto-allows every previously logged-in user into sensitive data to "hit RTO." Is this appropriate?

**Answer:** **No.** That is overly broad fail-open, risking access by Leavers or revoked identities. Use risk-assessed, scope-limited degraded modes, fail-closed for sensitive permissions, and controlled break-glass.

## 15. Organizational Implementation Checklist

- [ ] Identified critical IAM journeys: authentication, SSO, target permissions, provisioning, deprovisioning, PAM/NHI.
- [ ] Run BIA and chosen **per-capability RTO/RPO** with explicit acceptance criteria.
- [ ] Documented RTO start triggers, target recovery states, and confirming owners.
- [ ] Identified datasets needing **tighter RPO** and revocation events that must never be lost.
- [ ] Verified backups, WAL/PITR, replication, event logs, and KMS/vault reachability during DR.
- [ ] Reconciled HRIS/IdP/SCIM/target apps to prevent reactivating Leavers or stale Mover roles.
- [ ] Prepared break-glass, MFA, logging, and approved degraded-mode handling.
- [ ] Tested both **allow** and **deny** flows, tokens/sessions, app federation, and service accounts.
- [ ] Measured **RTA, RPA, event gaps, backlogs, and security checks**, not just server uptime.
- [ ] Conducted regular failover/failback drills, preserved evidence, and updated runbooks and action owners.

## Key Takeaways

**RTO bounds outage duration**, while **RPO bounds acceptable data loss during recovery**. For IAM, hitting both numbers matters only when **identities, RBAC/ABAC, grant/revoke states, SSO trusts, sessions/tokens, and target-app credentials** are restored accurately. Break RTO/RPO down by capability, protect Joiner–Mover–Leaver events, test both valid logins and mandatory denials, preserve audit trails, and verify revoked rights **never resurrect** post-incident. The ultimate goal is rapidly restoring **legitimate permitted access**, not restoring every old permission at all costs.
