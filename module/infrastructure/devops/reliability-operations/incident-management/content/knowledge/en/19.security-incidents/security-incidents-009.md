# Defining Handoff, Recovery, and Post-Incident Monitoring Criteria

> **Chapter:** Security Incidents  
> **Module:** `DEVOPS_INCIDENT_MANAGEMENT`  
> **Focus:** A security incident does not end simply because alerts went quiet or services started returning HTTP 200 again. Organizations must verify risk is controlled, safely restore services and data, hand off remaining tasks to the right owners, maintain heightened monitoring, and close out improvement actions. This lesson establishes handoff criteria between Security Incident Response and operations, recovery gates, risk acceptance, post-incident monitoring, and blameless post-incident reviews.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish states **contained, eradicated, service restored, stabilized, residual risk accepted, and incident closed**, specifying required evidence for each.
2. Define emergency response *exit criteria* covering security risk, user impact, data accuracy, and observability.
3. Design handoff workflows from Security Incident Lead/Incident Commander to Service Owners, SRE, Data Owners, and long-term monitoring teams.
4. Assemble handoff packages with timelines, scope, decisions, evidence references, control status, investigative limits, residual risks, owners, and deadlines.
5. Build trustworthy eradication and recovery plans covering identities/credentials, configs, artifacts, persistence, backups, dependencies, and equivalent access paths.
6. Verify recovery via synthetics, SLIs/SLOs, domain outcomes, data reconciliation, audit freshness, and security validation.
7. Establish heightened monitoring/hypercare with thresholds, on-call owners, durations, escalation conditions, and exit criteria.
8. Govern exceptions, risk acceptance, temporary controls, and break-glass grants with expiries, approvals, and audits.
9. Conduct post-incident reviews, action tracking, runbook updates, tabletop exercises, and effectiveness checks.
10. Evaluate incidents based on conditions and information available at decision time, avoiding hindsight bias and individual blame.

## 2. Handoff Is an Evidence-Backed Operational Decision

Upon detection, Incident Command focuses on curbing harm and controlling active risk. Once stabilized, teams transition from emergency cadence to planned recovery and monitoring.

Handing off too early can leave unauthorized access, persistence, old sessions, or corrupted data intact. Handing off too late turns the incident team into a bottleneck, obscuring long-term ownership and tying up response capacity.

A solid handoff answers:

- **What happened?** Verified events and impacts, timeframes, and scope.
- **What is controlled?** Which containment controls hold, where, and backed by what evidence.
- **What remains unknown?** Telemetry blind spots, unreconciled sources, unclear actors/sessions/tenants.
- **How far has service recovered?** User journeys, data, backlogs, SLIs, and residuals.
- **Who takes remaining work?** Authorized owners, deadlines, acceptance criteria, and escalation paths.
- **What triggers reopening?** Thresholds, signals, and decision-makers.

Handoff is not tossing a ticket over the wall. It transfers **accountability, context, decision authority, and monitoring duties** without dropping residual risks.

## 3. States That Must Be Kept Separate

| State | Meaning | Typical Evidence |
| --- | --- | --- |
| **Detected / Declared** | Signals sufficient to trigger workflow | Alerts, reports, triage, and incident declaration |
| **Contained** | Harmful paths sufficiently curbed per containment goals | Effective deny, isolation, access restriction, matching telemetry |
| **Eradicated** | Root causes/persistence addressed within defined scope | Artifact/config/identity remediation, scans, re-entry path checks |
| **Service restored** | Features and user journeys pass operational criteria | Synthetics, SLIs, domain outcomes, service owner confirmation |
| **Stabilized** | Service stays healthy over an adequate observation window | Stable error/latency/queue/correctness with zero recurrence signs |
| **Transferred** | Receiving owners explicitly accept responsibility and residuals | Accepted handoff with clear owners/deadlines/escalation |
| **Closed** | Policy closure criteria met or residuals governed under authority | Closure decision, residual register, approvals, follow-up owners |

States can overlap depending on architecture and incident type. For instance, service may recover before investigation pinpoints full origin. Record **service restored** while **security investigation remains open/under follow-up**. Never force everything into one "resolved" tag.

## 4. Three Parallel Workstreams Post-Containment

```mermaid
flowchart TD
    A[Security incident detected] --> B[Incident Command + containment]
    B --> C[Security assurance]
    B --> D[Service and data recovery]
    B --> E[Evidence and investigation]
    C --> F[Eradication and access validation]
    D --> G[Restore, reconcile and stabilize]
    E --> H[Scope, timeline and unknowns]
    F --> I[Joint exit review]
    G --> I
    H --> I
    I --> J{Handoff criteria met?}
    J -- No --> K[Keep incident command / assign focused response]
    K --> C
    K --> D
    K --> E
    J -- Yes --> L[Accepted handoff + heightened monitoring]
    L --> M[Follow-up, review and improvements]
    M --> N[Close by policy]
```

These three tracks run in parallel yet stay aligned via evidence references and a unified timeline. Security assurance validates risk; service/data recovery validates user experience and correctness; evidence/investigation maintains provenance and open questions.

## 5. Exit Criteria: Conditions to Leave Emergency Response

No single gate set fits every incident. Before handoff, the Incident Commander and Security Incident Lead define gates tailored to severity, data types, blast radius, source reliability, and residual risk.

### 5.1. Minimum Gate Set

| Gate | Question to Answer | Confirming Owner |
| --- | --- | --- |
| **G1 — Threat control** | Has harmful behavior been blocked within verified scope? | Security Incident Lead |
| **G2 — Identity and access** | Have related credentials, sessions, roles, keys, and access paths been handled? | IAM/Security Owner |
| **G3 — Eradication** | Have persistence, vulnerable paths, and malicious artifacts/configs been removed or controlled? | Security + Platform/Service |
| **G4 — Service recovery** | Do critical journeys operate accurately and meet thresholds? | Service Owner/SRE |
| **G5 — Data integrity** | Do data, transactions, queues, and reconciliation have results/owners? | Data/Domain Owner |
| **G6 — Observability** | Are logs, alerts, audits, notifications, and independent sources fresh with full coverage? | Security/Observability |
| **G7 — Evidence** | Is evidence preserved with limitations and access controls documented? | Evidence/Forensics Lead |
| **G8 — Residual risk** | Do unresolved risks have owners, controls, deadlines, and approvers? | Risk Owner/IC |
| **G9 — Handoff** | Does the receiving team understand status, accept duty, and hold capability? | Receiving Owner |
| **G10 — Communications** | Have stakeholders received approved updates/guidance? | Communications/IC |

Failing one gate does not necessarily keep every service offline. It may mean keeping partial containment, restricting one feature, raising monitoring, or holding the incident in investigative status. Decisions must specify **permitted scope and accepted risk**, never rubber-stamping the whole system as safe.

### 5.2. Exit Criteria Must Be Measurable

Avoid vague criteria like "no more weird activity." Specify:

- Which audit sources must run and their maximum freshness lag.
- Which identities/resources/regions/tenants fall inside verification scope.
- Which probes must deny and which valid checks must pass.
- Which SLIs/domain journeys must pass, for how long, and at what sample size.
- Which backlogs/transactions need reconciliation, who signs off, and which cutoff applies.
- Which residual risks may transition, who can accept them, and when they review.

Example: "Zero old-key usage across fresh audits in all three checked accounts" beats "no more strange activity"—while still noting any accounts/regions lacking audits.

## 6. Containment Does Not Equal Eradication

Containment limits harm capability. It does not inherently remove causes or all persistence.

| Containment Measure | Next Eradication Questions |
| --- | --- |
| Disable an API key | Are there other keys, issued tokens, sessions, or equivalent role paths? |
| Isolate a host | Is there persistence, malicious images, identities, or lateral movement to other hosts? |
| Block an IP/domain | Are there other endpoints, DNS aliases, alternate routes, or credential-based access? |
| Temporarily lock an account | Are there live sessions, service principals, recovery factors, or delegated rights? |
| Block an API route | Do other routes/versions/regions share the same authorization bug? |
| Halt CI/CD pipeline | Are released artifacts, runner identities, and signing keys still trustworthy? |
| Disable an integration | How are queues, retries, webhook secrets, and pending data handled? |

At handoff, clearly mark which controls are **temporary containment** versus **permanent remediation**, plus owners and conditions to retire temporary blocks.

## 7. Eradication: Verifying Causes and Recurrence Paths

Eradication must match the incident's threat model, not just its initial symptom.

### 7.1. Layers to Review

1. **Identity:** users, service principals, workload identities, roles, delegated access.
2. **Credentials:** keys, passwords, tokens, certificates, SSH keys, recovery factors.
3. **Sessions:** access/refresh tokens, active sessions, connection pools, cached credentials.
4. **Persistence:** scheduled tasks, startup configs, webhooks, OAuth grants, services, runners, backdoors.
5. **Artifacts:** images, packages, build outputs, scripts, plugins, deployment bundles.
6. **Configuration:** IAM policies, network rules, trust relationships, admission policies, feature flags.
7. **Data plane:** database access, object permissions, queue subscriptions, replication, exports.
8. **Control plane:** audit settings, log forwarding, retention, admin roles, management APIs.
9. **Third parties:** partner credentials, integration apps, support accounts, vendor access.
10. **Recovery systems:** backups, snapshots, golden images, DR environments, restore automation.

### 7.2. Never Claim "Completely Eradicated" While Scope Is Incomplete

If regions, accounts, endpoints, or partner sources remain unverified, log explicitly:

- Reviewed scope.
- Unreviewable scope.
- Reasons and impact of gaps.
- Active compensating controls.
- Accountable owners and completion deadlines.

An open finding whose origin remains unknown may still hand off once threats are controlled per criteria, provided it is tracked as a **managed unknown**, not a closed root cause.

## 8. Identity, Credentials, and Access Rights Post-Incident

A frequent cause of recurrence is emergency grants or legacy credentials lingering after teams return to routine work.

### 8.1. Identity/Access Checklist

- Confirm suspect compromised credentials are revoked/disabled per issuer semantics.
- Verify live tokens/sessions/refresh tokens and connections are handled.
- Check alternate keys/roles/trust paths offering equivalent harm capability.
- Audit privileges granted during incident response.
- Revoke break-glass and temporary grants once unneeded.
- Inspect service accounts, CI runners, support/vendor accounts, and automations.
- Confirm new permissions enforce least privilege with owners.
- Ensure access/revocation audits remain fresh with full coverage.
- Verify legitimate consumers switched to new credentials.
- Record remaining exceptions and expiries.

### 8.2. Temporary Grant Tracking Table

| Access Grant | Reason | Approver | Owner | Expiry/Review | Status |
| --- | --- | --- | --- | --- | --- |
| Break-glass role A | Restore audit collector | Security + Platform | Platform on-call | Ends on verification | Revocation pending check |
| Vendor support access | Reconcile provider requests | Partner/Security | Partner Owner | Contractual milestone | Under review |
| Temporary admin policy | Emergency containment | IC/Security per policy | IAM Owner | Short window review | Pending revocation |
| Elevated read access | Data reconciliation | Data Owner | Data Ops | Task completion | Needs access audit |

Never leave "temporary" grants open indefinitely due to forgotten tickets. Enforce expiries, owners, and alerts; renewals require explicit rationale and fresh approval.

## 9. Recovering Services From Trusted Sources

Post-containment, operations must ensure services rebuild from **trusted artifacts, identities, configs, and data**.

### 9.1. Pre-Restore Questions

- Do deployed images/packages have verified provenance and digests?
- Did build pipelines/runners/signing keys fall inside the blast radius?
- Could golden images or backups harbor persistence?
- Were IAM roles and secret references re-provisioned per policy?
- Do network/DNS/service-mesh/trust configs retain legacy access paths?
- Which feature flags or emergency blocks must remain enabled?
- Will restoring overwrite valid data generated after the cutoff?
- Do capacity and dependencies handle the backlog?
- Do synthetics verify critical journeys?
- Do owners verify domain correctness?

### 9.2. Controlled Recovery Steps

1. Identify recovery sources and trust assumptions.
2. Create deployment/restore plans with clear scope and change authority.
3. Verify artifacts, configs, identities, and secret versions.
4. Recover into an observable cohort/region where appropriate.
5. Run health, auth, authorization, and synthetic tests.
6. Expand traffic by gates and failure domains.
7. Reconcile transactions, queues, replays, and data.
8. Maintain heightened monitoring and clear halt/rollback triggers.
9. Retire temporary controls once cleared.
10. Record timestamps, owners, results, and unverified portions.

### 9.3. Rollback Must Never Reintroduce the Compromise Vector

If legacy images, credentials, accounts, or policies are suspect, rolling back to them can reopen the attack path. Roll back only when Security/Service Owners confirm it **does not reintroduce suspect components** into production. Absent safe rollback, use an alternate recovery path and manage service impact openly.

## 10. Data Recovery and Business Reconciliation

Services returning to life is insufficient if data is missing, duplicated, mis-authorized, or stuck pending.

### 10.1. States to Inspect

- **Pending:** received without final outcome.
- **Committed:** outcome recorded in authoritative source.
- **Failed:** confirmed failure with handling path.
- **Unknown:** insufficient evidence to confirm outcome.
- **Duplicate:** identical operation executed multiple times.
- **Replayed:** event reprocessed under control.
- **Reconciled:** outcomes matched against authoritative source.

### 10.2. Reconciliation Workflow

1. Lock cutoff/time window and authoritative data source.
2. Compile affected operation/event IDs.
3. Classify pending/committed/failed/unknown.
4. Verify idempotency before retries/replays.
5. Cross-check against providers/ledgers/partners where business logic requires.
6. Remediate failed records under approved workflows.
7. Log results, counts, discrepancies, and exceptions.
8. Data Owner signs off on correctness and residuals.
9. Never flush queues/DLQs or rewrite history just to clean dashboards.
10. Track scheduled jobs that have not yet executed.

### 10.3. Reconciliation Table Example

| Cohort | Total Ops | Confirmed Success | Confirmed Failure | Pending/Unknown | Confirmed Duplicates |
| --- | ---: | ---: | ---: | ---: | ---: |
| Region A, 09:00–09:30 | 1,200 | 1,110 | 30 | 60 | 0 |
| Region B, 09:00–09:30 | 850 | 820 | 10 | 20 | 0 |
| Batch reconciliation | 400 | 392 | 3 | 5 | 0 |

Figures are illustrative. Automated sums do not prove correctness; check definitions, sources, idempotency, and final states. "Zero duplicates logged" differs from "zero duplicates proven" if audit coverage is incomplete.

## 11. Verifying Service Restored via End-to-End Outcomes

A green health endpoint may prove only that a process is alive. A 2xx API gateway response may fire before transactions settle.

| Verification Layer | Examples | Owner |
| --- | --- | --- |
| **Infrastructure** | Pods/VMs, CPU, memory, disk, network | Platform/SRE |
| **Application** | Error rates, latency, readiness, dependency health | Service Owner |
| **Authentication/authorization** | Permitted users/workloads succeed; unauthorized actions fail | IAM/Security + Service |
| **Synthetic journeys** | Login, create booking, callback, confirm outcome | SRE/QA/Domain |
| **Data correctness** | Ledgers, event counts, idempotency, tenant boundaries | Data/Domain Owner |
| **Customer outcome** | Ticket trends, failed transactions, support reports | Support/Business Owner |
| **Security outcome** | Old credentials denied, suspect paths contained, audits fresh | Security Incident Lead |

### 11.1. Defining Recovery SLIs

For payment transactions:

\[
\text{Completion success rate} =
\frac{\text{valid transactions completed on time}}
{\text{valid transactions due}}.
\]

Define "due," retries, cancellations, duplicates, and cohorts. Never substitute total 2xx requests when business confirmation finishes asynchronously.

### 11.2. Test Both Allow and Deny

Healthy recovery proves:

- Valid users/workloads execute permitted actions accurately.
- Invalid or out-of-scope principals are denied.
- Cross-tenant access stays blocked.
- Suspect legacy credentials or sessions have zero working paths in verified scope.
- Audits log both allows and denies with active ingestion.

Testing only "new key works" misses overly broad permissions. Testing only "old key fails" misses valid services locked out.

## 12. Restoring Observability and Telemetry Trust

An incident cannot be declared stable while systems remain blind to related risks.

### 12.1. Sources Requiring Confirmation

- Application logs and metrics.
- Identity provider and cloud audits.
- Kubernetes/control-plane audits.
- EDR/host/runtime telemetry.
- Database access/audits.
- CI/CD, artifact provenance, and deploy events.
- Network/DNS/proxies/egress.
- Queues, DLQs, and event streams.
- Provider/partner logs.
- Alert routing, paging, on-call ACKs, and status integrations.

### 12.2. Three Properties to Monitor

| Property | Question | How to Verify |
| --- | --- | --- |
| **Presence** | Do expected sources send data? | Inventory, heartbeats, source counts |
| **Freshness** | Does data arrive promptly? | Last event time, ingest lag, queue age |
| **Completeness** | Are all accounts/regions/event classes present? | Expected partitions, drop counters, reconciliation |

Never read "no alerts" as "no anomalies" before collectors, rules, and notifications are verified healthy.

### 12.3. Illustrative PromQL for Audit Freshness

Suppose `security_audit_last_event_timestamp_seconds` records the latest event timestamp:

```promql
time() -
security_audit_last_event_timestamp_seconds{
  environment="production",
  source="identity-provider"
} > 300
```

This comparison illustrates stale-source detection only. Handle absent metrics, per-region/account drops, scrape failures, and low-volume sources. Pair expected-source inventories with absence alerts; never treat 300 seconds as a universal rule.

## 13. Heightened Monitoring and Hypercare

After reopening traffic, run a heightened monitoring phase with clear objectives and exit rules. Hypercare is never an indefinite vague state.

### 13.1. Plan Contents

| Field | Questions |
| --- | --- |
| **Scope** | Which services, regions, tenants, identities, providers, or data flows? |
| **Duration** | Observation window grounded in what traffic, batch cycles, and threat behaviors? |
| **Signals** | SLIs, auth errors, audits, queues, data correctness, EDR, access attempts? |
| **Thresholds** | Alert, escalation, and expansion-halt thresholds? |
| **Owners** | Who is on-call, who decides, and who steps in on handoff? |
| **Cadence** | How often are dashboards, audits, and residual registers reviewed? |
| **Exit criteria** | Conditions to end hypercare and who approves? |
| **Reopen triggers** | Signals reopening the incident or launching a new one? |

### 13.2. Observation Window Example

A service runs 4-hour batches and a daily reconciliation job. A 30-minute window cannot confirm every flow recovered. Plans should cover at least one controlled run or an equivalent verification approved by the Data Owner; rarer batches can remain owned follow-ups if not yet due. Base durations on architecture and risk, never a fixed number for all incidents.

### 13.3. Avoid Creating Infinite Alerts

Heightened monitoring should raise targeted sensitivity, add independent sources, or schedule manual reviews where needed. Alerts need owners, actions, and expiries/reviews; otherwise alert fatigue dulls real signal detection.

## 14. Hypercare Exit Criteria

Exit heightened monitoring when:

- Critical SLIs meet thresholds across windows matching load/batch cycles.
- Synthetic journeys and business outcomes pass.
- Queues/backlogs and pending transactions are cleared or have accepted owners/ETAs.
- Audits/telemetry meet presence, freshness, and coverage in required scope.
- Zero recurrence signs appear under agreed detection criteria.
- Temporary access, credentials, and containment controls are resolved or transferred with expiries.
- Residual risks carry risk owners and review dates.
- Service Owner/SRE and Security sign off within authority.
- On-call and support teams hold handoffs/runbooks.

If a critical monitoring source remains missing, log risk acceptance and compensating controls per policy—never simply mute alerts or close hypercare.

## 15. Residual Risk Register: Managing What Cannot Close Yet

Not every investigative question finishes during the incident shift. A residual risk may hand off if accurately described and governed.

### 15.1. Required Fields

| Field | Content |
| --- | --- |
| **Risk ID** | Unique ID linked to incident |
| **Description** | Unresolved issue without vague wording |
| **Scope** | Accounts/regions/services/data/identities/time windows |
| **Evidence** | References, confidence, and sources |
| **Impact** | What could happen and severity |
| **Existing controls** | Active risk-reducing measures |
| **Gap/uncertainty** | Unknowns and why |
| **Owner** | Accountable person/team |
| **Due/review date** | Remediation deadline and review date |
| **Escalation trigger** | When to reopen or raise severity |
| **Risk approver** | Authorized person accepting unresolved risk |
| **Closure evidence** | Proof required to close the risk |

### 15.2. Residual Register Example

| ID | Residual | Interim Control | Owner | Due/Review | Trigger |
| --- | --- | --- | --- | --- | --- |
| R-01 | `region-b` audits missing 12 minutes of data | Provider audit cross-check and heightened alerts | Security Observability | 2 days | Independent source shows activity |
| R-02 | End-of-day batch hasn't run post-rotation | Verify next scheduled run, keep manual reconciliation | Data Ops | Before batch | Auth failure or mismatch |
| R-03 | Vendor support grant still needed for investigation | Read-only scope, audits, and expiry | Partner Owner | 24-hour review | Scope expansion/weird usage |

Examples illustrate governance only. Live timelines follow policy and risk. **Never use risk registers to legitimize skipping mandatory remediation.**

## 16. Risk Acceptance and Temporary Exceptions

Risk acceptance is an authorized decision that a remaining risk is tolerable within defined scope, duration, and conditions. It does not make the risk safe or override mandatory obligations.

### 16.1. Risk Acceptance Record

```yaml
risk_id: "R-SEC-2026-014"
incident_id: "SEC-2026-018"
description: "Audit coverage for one region remains incomplete"
scope:
  services: ["orders-api"]
  regions: ["region-b"]
  time_window: "2026-12-01T02:00:00Z/2026-12-01T02:20:00Z"
known_impact: "No confirmed impact from available evidence"
unknowns:
  - "Source events during collector gap"
compensating_controls:
  - "Independent provider audit review"
  - "Heightened access monitoring"
owner_role: "security-observability-owner"
risk_approver_role: "authorized-risk-owner"
accepted_until_utc: "2026-12-03T02:00:00Z"
review_at_utc: "2026-12-02T02:00:00Z"
reopen_triggers:
  - "New evidence of access in the affected window"
  - "Audit coverage fails again"
closure_evidence: "Pending"
```

Keep sensitive details or legal conclusions out of broad forms. Store approvals in official systems tied to authorized approvers and policy versions.

### 16.2. Do Not Accept All Risks via IC Alone

Incident Commanders coordinate and may hold authority over certain operational trade-offs per charter. Yet other risks require Security, Data Owners, Privacy/Legal, executive risk owners, or regulatory/contractual workflows. Know **who holds authority per risk class**.

## 17. Handoff Package: What the Receiving Team Must Get

### 17.1. Handoff Structure

1. **Incident identity:** ID, severity, declaration timestamp, current states.
2. **Executive summary:** what happened, verified impact, key decisions.
3. **Scope:** services, accounts, regions, tenants, identities, data classes, time windows.
4. **Timeline:** detection, containment, recovery, comms, evidence milestones.
5. **Threat status:** indicators, containment, eradication, confidence.
6. **Actions completed:** changes, owners, change references, outcomes.
7. **Service status:** SLIs/SLOs, synthetics, user journeys, backlogs, residuals.
8. **Data status:** reconciliation, pending/unknowns, source of truth, cutoffs.
9. **Observability:** active audit sources, freshness, completeness, gaps.
10. **Evidence references:** manifests, custody, access policies, limitations.
11. **Residual risks:** risk IDs, controls, owners, deadlines, approvers.
12. **Next actions:** priorities, acceptance criteria, dependencies, escalation.
13. **Communications:** audiences notified, content/versions, next updates.
14. **Contacts:** IC/SIL/Service/Data/Partner owners and on-call escalation.
15. **Acceptance:** sender, receiver, timestamp, scope of responsibility.

### 17.2. Handoffs Never Carry Raw Secrets

Handoff packages reference secrets and evidence. Recipients request access through formal workflows; never copy credentials, private keys, PII, or forensic dumps into summary docs.

## 18. RACI for Handoff and Recovery

| Activity | IC | Security Lead | SRE/Service | IAM/Platform | Data Owner | Risk Owner |
| --- | --- | --- | --- | --- | --- | --- |
| Assess containment | A/C | **A/R** in security scope | C | R | I | I |
| Eradication | C | A/C | R | R | C | I |
| Service recovery | C | C | **A/R** | R | C | I |
| Data reconciliation | I | C | R | I | **A/R** | I |
| Evidence/unknowns | C | A | C | R/C | C | I |
| Residual risk acceptance | C | C | C | C | C | **A** per authority |
| Handoff package | A/C | R | R | C | R | I |
| Accept operational duty | I | C | **A** receiving service owner | R | A in data scope | I |
| End hypercare | C | A/C | A/R | C | C | I |
| Incident closure | **A** per policy | Security sign-off | Service sign-off | C | Data sign-off | C/A per charter |

R = Responsible, A = Accountable, C = Consulted, I = Informed. Tailor to real org structure; every decision needs one clear authorized approver.

## 19. Handoff Meeting: 20–30 Minute Agenda

Focus handoffs on open decisions and remaining tasks, not re-reading the entire chat log.

1. **5 min — States:** incident, service, security, and evidence states.
2. **5 min — Scope and evidence:** verified scope, missing sources, confidence.
3. **5 min — Recovery:** SLIs, data reconciliation, backlogs, active controls.
4. **5 min — Residuals:** risk IDs, temporary grants, deadlines, escalation triggers.
5. **5 min — Acceptance:** receiving owner confirms tasks, permissions, capacity, and cadence.
6. **Close — Decision:** handoff accepted, accepted with conditions, or rejected with rationale.

### 19.1. Conditions for Receiving Owner Acceptance

The receiving team must hold:

- Needed permissions and tools.
- Named on-call/owners and backups.
- Context and evidence references.
- Deadlines and acceptance criteria.
- Path to re-engage Security/IC.
- Agreement on risks and temporary controls.

If the receiving team lacks capability or permissions, handoff is incomplete. IC must find another owner, add support, or hold that stream in incident mode.

## 20. Handoff Record Template

```yaml
handoff_id: "HO-SEC-2026-018-01"
incident_id: "SEC-2026-018"
handoff_type: "security_to_service_followup"
created_at_utc: "2026-12-01T04:00:00Z"
current_state:
  security: "contained_with_followup"
  service: "restored_under_hypercare"
  investigation: "ongoing"
scope:
  services: ["checkout-callback", "refund-status"]
  regions: ["region-a", "region-b"]
completed:
  - "Old integration credential revoked and denial verified for tested paths"
  - "New credential deployed to identified active consumers"
open_items:
  - id: "R-01"
    owner_role: "security-observability-owner"
    due_utc: "2026-12-03T02:00:00Z"
  - id: "R-02"
    owner_role: "payments-data-owner"
    due_utc: "2026-12-01T18:00:00Z"
evidence_refs:
  - "EVD-2026-042"
  - "EVD-2026-043"
receiving_owner_role: "payments-service-owner"
acceptance:
  status: "pending"
  accepted_at_utc: null
  conditions: []
reopen_triggers:
  - "Old credential usage observed"
  - "Cross-tenant access signal"
  - "Completion SLI breaches agreed threshold"
```

Illustrative template; keep raw secrets and personal data out. Mark `accepted` only after the receiving owner confirms.

## 21. Multi-Tiered Handoffs

Not every workstream must transfer simultaneously.

### 21.1. Service Recovery Handoff

To SRE/Service Owner when functionality stabilizes. Covers scope, mitigations, trusted artifacts/configs, SLIs, data backlogs, temporary controls, and rollback guards.

### 21.2. Security Investigation Handoff

To Security/Forensics when actors, scope, evidence gaps, persistence, or obligations remain under review. Covers chain of custody, access policies, timeline, hypotheses, and open questions.

### 21.3. Business/Data Handoff

To Data/Domain/Support for reconciliation, customer remediation, refunds, account actions, or support guidance. Covers authorized cohort/operation reference lists, cutoffs, sources of truth, and completion criteria.

### 21.4. Risk Ownership Handoff

To risk-acceptance/mitigation authorities. Covers risk descriptions, impact, uncertainty, controls, expiries, reviews, triggers, and approvers.

An incident may hand off service recovery to SRE while keeping the security investigation open. Link streams via incident ID and risk IDs rather than lumping them into one ownerless task.

## 22. Communications During State Transitions

Keep stakeholders aligned proportionally at handoff:

- Internal incident channel: who took ownership, what remains open, next review.
- On-call/service team: mitigations, monitoring, rollback guards, escalation.
- Security: scope, evidence gaps, access controls, investigation owner.
- Data/Support: pending transactions, user guidance, deadlines.
- Executive: service state, security state, residual risks, needed decisions.
- Customers/partners: verified facts, workarounds, updates, remaining impacts.

### 22.1. Post-Containment Update Template

```text
Incident: SEC-2026-018
As of: [UTC]
Security: Containment verified within [scope].
Service: [restored/degraded] per SLI and synthetic [reference].
Data: [reconciled/pending/unknown] with owner [role].
Evidence: [preserved/limited]; missing sources [scope].
Handoff: [receiving owner] accepted [workstream] at [time].
Residual: [risk IDs], controls [summary], review [time].
Reopen trigger: [conditions].
Next update: [time + channel].
```

Never announce "everything is safe" when only one workstream passes criteria.

## 23. Post-Incident Tracking: Follow-Up Register

Major incidents leave cross-team work. Never leave items scattered in chat or buried solely inside postmortem prose.

### 23.1. Follow-Up Categories

- **Security:** scoping, credential cleanup, persistence, detections, access reviews.
- **Reliability:** SLIs, capacity, failover, queues, retries, error handling.
- **Data:** reconciliation, correctness, retention, restore validation.
- **Platform:** IAM, secret delivery, clusters, networking, backups, artifact provenance.
- **Observability:** source coverage, alert routing, audit freshness, dashboards.
- **People/process:** escalation, role clarity, training, handoffs, vendor contacts.
- **Customer/business:** notifications, support backlogs, account remediation.
- **Governance:** risk acceptance, legal/privacy actions, contract follow-ups.

### 23.2. Action Register

| ID | Action | Owner | Priority | Due | Acceptance Test | Status |
| --- | --- | --- | --- | --- | --- | --- |
| A-01 | Split shared credentials per service | IAM/Service Owner | High | Date agreed | Each consumer has distinct identity/scope | Open |
| A-02 | Alert per account when audit sources go dark | Observability | High | Date agreed | Tabletop kills one partition and page hits on-call | Open |
| A-03 | Add E2E synthetic callback check | SRE | High | Date agreed | Test catches 202 with failed callback | Open |
| A-04 | Auto-expire break-glass grants | Platform | Medium | Date agreed | Grants expire, log audits, and alert reviews | Open |

Every action needs a specific owner, deadline, acceptance test, and tracker. "Security will improve monitoring" is not verifiable.

## 24. Blameless Post-Incident Review

Reviews examine the technical, organizational, and informational conditions behind an incident to improve systems. Never judge decisions solely by final outcomes unavailable to decision-makers at action time.

### 24.1. Review Questions

1. What happened according to the verified timeline?
2. What was the first signal, who received it, and when?
3. What conditions prolonged the incident or widened blast radius?
4. Which containment controls worked, backed by what evidence?
5. Which decisions traded off availability, security, or correctness?
6. Did audit/monitoring sources maintain presence, freshness, and completeness?
7. Did responders have needed permissions, runbooks, and information?
8. Did handoffs clarify owners, scope, residuals, and acceptance?
9. How thoroughly were service and data recovery verified?
10. What improvements can prevent, detect, or reduce impact next time?

### 24.2. Blameless Language

Avoid: "Engineer forgot to revoke key, prolonging the incident."

Write instead: "The rotation procedure lacked per-consumer old-key usage verification; the inventory omitted a scheduled batch, and integration ownership was unclear. As a result, the old key stayed in use after primary workers migrated."

The second phrasing exposes mechanisms and concrete fixes.

### 24.3. Postmortem Structure

- Summary and impact.
- Timeline covering events/detection/decisions/actions/recovery.
- Detection and response.
- Root causes/contributing factors backed by evidence.
- Containment, eradication, and recovery outcomes.
- Evidence limitations and unknowns.
- Handoffs/residual risks.
- Customer/partner communications.
- What went well / what made work harder.
- Action items, owners, due dates, and acceptance tests.
- Review date and effectiveness validation plan.

## 25. Verifying Action Items After Assignment

Closing a ticket does not guarantee reduced risk.

| Action Type | Effectiveness Check |
| --- | --- |
| Add alert | Inject test signal and confirm page hits right on-call |
| Split credential | Inspect scope, consumer inventory, and old-credential denial |
| Fix authorization | Run allow/deny, cross-tenant, and regression tests |
| Add logs | Verify secret/PII absence, freshness, and expected-source coverage |
| Improve runbook | Drill in safe environment with measurable results |
| Modify permissions | Audit effective permissions and expiries |
| Backups/restore | Run restore test and data integrity verification |
| Improve handoff | Receiving team accepts package and executes a follow-up task |

Link actions to risk IDs or failure modes. When verification fails, reopen the action and re-prioritize; never mark done merely because code merged.

## 26. When Must an Incident Be Reopened?

An incident reopens—or spawns a linked incident—when evidence shows containment/recovery failed, scope expanded, or consequences remain uncontrolled.

### 26.1. Reopen Triggers

- Revoked credentials/sessions show verified new usage.
- Signs of persistence or matching TTPs reappear in related scope.
- A newly discovered account/region/tenant enters the blast radius.
- Critical audits/telemetry drop again or show tampering.
- Cross-tenant/authorization regression recurs.
- SLIs/domain completion breach defined thresholds.
- Data reconciliation uncovers significant missing/duplicate/corrupt transactions.
- Temporary access expires while a service still depends on it.
- Partner confirms new suspicious activity.
- Risk acceptance expires before remediation finishes.

### 26.2. Reopen vs. New Incident?

Keep the original incident ID when it represents the same ongoing event/response per policy. Open a new incident for independent events or distinct causes, linking back via references. IC/Security decide so timelines neither fragment needlessly nor conflate unrelated events.

## 27. Common Handoff and Recovery Mistakes

| Anti-Pattern | Consequence | Improvement |
| --- | --- | --- |
| Close incident when alerts go quiet | Telemetry may be dead or actor shifted | Check source health and independent evidence |
| Equate service restored with security closed | Investigative/residual tasks lose owners | Separate states and workstreams |
| Send only chat transcript to receiving team | Lacks scope, decisions, risks, acceptance | Structured handoff package |
| Unexpiring temporary admin grants | Elevated permissions linger post-incident | Grant register, auto-expiry, access reviews |
| Roll back to suspect old images/credentials | Reopens attack vector | Trusted recovery paths and security clearance |
| Check only health endpoints | Domain journeys or data stay broken | E2E synthetics and reconciliation |
| Turn off hypercare too early | Misses recurrence or batch failures | Exit criteria matched to traffic/cycles |
| Risk acceptance without deadlines | Risks get forgotten | Approvers, expiries, reviews, reopen triggers |
| Action items lacking tests | Unknown whether control works | Acceptance tests and owners |
| Blame on-call responders | Suppresses reporting and skips fixes | Analyze systemic conditions and design |
| Forget updating Support/partners | Stale guidance causes user errors | Audience matrix and comms owner |
| Ignore DR/low-frequency consumers | Failures resurface days later | Inventory and scheduled verification |

## 28. Case Study A: Service Green While End-of-Day Batch Uses Old Credential

### 28.1. Hypothetical Background

A provider API key is suspected exposed. Security mandates immediate revocation. Checkout workers migrate to a new key and synthetics pass. API dashboards stay green. Yet the daily reconciliation batch still points to the old key in a separate config.

| UTC Milestone | Observation | Decision/Evidence |
| --- | --- | --- |
| **08:00** | Security alerted to potential credential leak | Open incident and assign roles |
| **08:12** | SIL approves emergency revoke | Log authority and evidence refs |
| **08:15** | Provider confirms old key blocked in test scope | Not all consumers verified yet |
| **08:30** | Checkout workers use new key; synthetics pass | Primary service cohort recovered |
| **08:45** | API SLIs return to target | Insufficient to close |
| **09:00** | SRE audits consumers and finds separate batch | Open residual R-01 |
| **12:00** | Batch tested with new key in safe environment | Confirm auth and output |
| **23:00** | Production batch runs and reconciles cleanly | Data Owner signs off |
| **Next day** | Audits show zero old-key usage in covered scope | Security confirms gate within scope |

### 28.2. Lessons

- "All pods migrated" does not mean all consumers migrated.
- Handoffs must cover low-frequency jobs and DR.
- Service SLIs can look green while critical workflows wait unrun.
- Exit criteria must reflect real job schedules and business deadlines.
- Risk registers preserve ownership for items untestable immediately.

## 29. Case Study B: Containment Complete While Telemetry Remains Untrustworthy

### 29.1. Hypothetical Background

A privileged principal is suspected misused. Security restricts the role and rotates credentials. However, one account's audit collector lost 18 minutes of data. SRE confirms service recovery, yet activity during that gap cannot be concluded from dashboards alone.

### 29.2. Conditional Handoff

- **Security:** confirms access path restricted, keeping investigation open on the gapped account.
- **Observability Owner:** restores collector, checks configs/audits, cross-checks provider sources, and tests absence alerts.
- **Service Owner:** confirms service restored with no new domain errors.
- **Data Owner:** inspects access/data outcomes across reconcilable intervals.
- **Risk Owner:** accepts residual if policy permits, with compensating controls and review deadlines.
- **IC:** transfers ownership only once receiving owners accept packages and reopen triggers.

### 29.3. Lessons

Never claim "zero unauthorized access during the 18 minutes" when primary logs are missing. Service recovery can hand off while keeping the security investigation open, provided scope, uncertainty, and owners are explicitly documented.

## 30. Case Study C: Restoring From Backup When Recovery Artifacts Are Untrusted

### 30.1. Hypothetical Background

Configs were altered and workloads are suspected running unauthorized artifacts. Operations wants fast recovery from the newest snapshot. Security discovers the snapshot postdates estimated compromise onset; the build pipeline also lies inside suspect scope.

### 30.2. Pre-Restore Questions

- Does the snapshot contain suspect configs or persistence?
- Do registry artifacts carry trusted provenance and digests?
- Were build runners/signing keys affected?
- Were backups altered/deleted or inside the same trust boundary?
- Do clean sources and verified build/restore paths exist?
- Will data cutoffs drop valid post-snapshot transactions?
- Can data restore separately from code/config?

### 30.3. Handling Approach

Security and Platform select evidence-backed trusted artifact sources. Data Owner sets cutoffs, event replays, and reconciliation. SRE recovers cohort by cohort, checking auth/authorization, synthetics, and data correctness. Without sufficiently trusted backups, never claim eradication; maintain containment, build approved recovery paths, and manage service impact.

## 31. Exercise: Handoff Decision After a Security Incident

### 31.1. Scenario

A ticketing platform suffers a cross-tenant authorization flaw. Security blocked the suspect route. SRE deployed a fix and service SLIs normalized. However:

- `region-b` audits miss 12 minutes of data.
- One scheduled export batch has not run since the fix.
- Two break-glass grants remain active.
- Partner has not confirmed old credential revocation took effect in every region.
- Data Owner confirmed test records are accurate, yet has not reconciled the full cohort.
- Support still receives tickets from some customers.
- Leadership wants the incident closed today.

**Tasks:**

1. Determine separate states for security, service, evidence, and data.
2. Score gates G1–G10 (pass, conditional, or fail) with evidence.
3. Identify workstreams ready for handoff versus needing Incident Command.
4. Build a residual risk register for the audit gap, export batch, break-glass grants, and partner revoke.
5. Define heightened monitoring and exit criteria covering the batch.
6. Draft handoff packages for the Service Owner and Security follow-up owner.
7. Identify who revokes temporary grants and who confirms data correctness.
8. Define reopen triggers and risk-acceptance terms.
9. Write an executive update explaining why service restored does not mean incident closed.
10. Propose action items with acceptance tests and one tabletop drill.

### 31.2. Suggested Solutions

**States:** service may be restored per tested SLIs/synthetics; security containment may be partial while partner revoke lacks global confirmation; evidence is limited by `region-b` gap; data correctness fails while cohorts and batch remain open. Never tag "fully resolved."

**Gates:** G1 conditional by scope; G2 fails while partner revoke/session semantics remain incomplete; G3 needs persistence/route coverage check; G4 passes for tested journeys; G5 fails due to batch/cohort; G6 fails/conditional due to audit gap; G7 conditional if available evidence is preserved; G8 needs owners/approvals; G9 passes only when receiving owners accept; G10 depends on audience/cadence.

**Handoff:** Service Owner takes service recovery/hypercare provided batch and support tickets have owners; Security keeps investigation of audit gap and partner revoke; Data Owner keeps reconciliation; Platform/IAM revokes break-glass. IC may step down cadence or move to follow-up governance per policy, never abandoning unowned workstreams.

**Residuals:** each risk carries scope, controls, owner, due/review, approver, and triggers. Check whether break-glass is still needed; if not, revoke immediately under authority. Partner revoke requires provider proof or approved verification.

**Monitoring:** watch cross-tenant allow/deny, regional access-audit freshness, multi-tenant synthetics, SLIs, support tickets, batch outcomes, credential usage, and temporary grants. Windows must span batch cycles or use Data-Owner-approved alternate checks.

**Sample Executive Update:**

```text
Service state: lookup features restored per verified synthetics and SLIs.
Security state: suspect route blocked; partner credential verification
and a region-b audit gap remain actively tracked.
Data state: test records verified; export batch and cohort reconciliation owned.
Decision: hand off service recovery to Service Owner under hypercare;
keep Security/Data follow-up under residual register.
Closure: full incident closure criteria not met until remaining gates
and approvals pass or receive authorized risk acceptance.
Next review: [UTC] — [IC/owners].
```

## 32. Runbook: Handoff, Recovery, and Post-Incident Monitoring

```text
TRIGGER
- Threat contained and ready to transition to recovery/follow-up.
- Service partially restored while security investigation stays open.
- Incident Command ready to transfer ownership or step down cadence.
- Residual risks, temporary grants, or batch/data tasks remain unfinished.

ASSESS STATE
1. Record security, service, evidence, and data states separately.
2. Confirm scope, severity, timeline, and confidence.
3. Verify containment effectiveness and equivalent access paths.
4. Check eradication, credentials/sessions, artifacts, and configs.
5. Check evidence preservation and audit presence/freshness/completeness.

RECOVER
6. Pick trusted artifacts, configs, identities, and backup/restore sources.
7. Approve change/recovery plans and rollback guards.
8. Deploy per observable cohort/failure domain.
9. Test auth, authorization, synthetics, and SLIs.
10. Reconcile queues, transactions, replays, duplicates, and pending work.
11. Confirm with Data/Domain Owner.
12. Retire temporary controls once cleared; keep needed protections.

HANDOFF
13. Assemble package: scope, timeline, decisions, evidence refs, actions.
14. Log unknowns, limitations, residual risks, compensating controls.
15. Assign owners, deadlines, acceptance tests, escalation triggers.
16. Receiving owner confirms permissions, capacity, and accountability.
17. Log acceptance or reasons/conditions if declined.
18. Notify required audiences with approved wording.

HYPERCARE
19. Set scope, duration, signals, thresholds, owners, and cadence.
20. Track SLIs, synthetics, audits, access, queues, data correctness.
21. Cover low-frequency jobs or approved alternate checks.
22. Review residual register and risk acceptances on schedule.
23. Escalate/reopen if triggers fire.

CLOSE & LEARN
24. Confirm exit gates per policy and workstream.
25. Security, Service, and Data owners sign off within scope.
26. Revoke temporary grants and review access/credentials.
27. Transfer remaining investigation/residuals to formal owners.
28. Archive communications, approvals, evidence, and handoff records.
29. Hold blameless post-incident review.
30. Track action items until acceptance tests pass.
31. Update runbooks, alerts, inventories, and training.
32. Re-drill failure modes and verify recurrence detection.
```

## 33. Operational Readiness Checklist

- [ ] Distinct definitions for contained, eradicated, service restored, stabilized, transferred, and closed.
- [ ] Measurable exit criteria cover threat, identity, service, data, observability, and evidence.
- [ ] Methods verify containment effectiveness and check persistence/alternate paths.
- [ ] Inventories track identities, credentials, sessions, roles, keys, service accounts, and vendor access.
- [ ] Temporary/break-glass grants carry owners, expiries, approvals, and audits.
- [ ] Trusted recovery artifacts/configs/backups carry provenance and integrity checks.
- [ ] Rollback guards prevent reintroducing suspect compromised components.
- [ ] E2E synthetics and allow/deny security tests exist.
- [ ] SLIs measure business outcomes, not just health endpoints or 2xx gateways.
- [ ] Data reconciliation handles pending, unknown, duplicate, and replayed operations.
- [ ] Expected-source inventories and audit freshness/completeness checks run continuously.
- [ ] Residual risk registers enforce owners, due/review dates, controls, and reopen triggers.
- [ ] Risk acceptance authority is defined per risk category.
- [ ] Handoff packages include timelines, scope, decisions, evidence refs, and workstreams.
- [ ] Receiving owners confirm duties, permissions, on-call, and acceptance criteria.
- [ ] Heightened monitoring sets scope, thresholds, cadence, duration, and exit rules.
- [ ] Hypercare spans batches, DR, partners, and low-frequency consumers.
- [ ] Separate states distinguish service restored from ongoing security investigations.
- [ ] Templates support ownership transfer and residual-risk updates.
- [ ] Clear triggers reopen/redeclare incidents upon credential reuse, audit drops, or data bugs.
- [ ] Blameless post-incident reviews judge decisions by information available at the time.
- [ ] Action items carry owners, deadlines, risk links, and acceptance tests.
- [ ] Runbooks, detections, inventories, support scripts, and training stay updated.
- [ ] Drilled conditional handoffs, unrun batches, telemetry gaps, and untrusted-backup recovery.

## 34. Key Takeaways

**Post-security-incident handoff completes only when accountability, evidence, service state, and remaining risks each have clear owners.** Containment proves harm capability was curbed in scope; eradication addresses causes and persistence; service recovery restores user journeys; stabilization proves sustained health; handoff transfers remaining work; closure follows policy and approvals. None of these states replace one another. Rely on verifiable exit gates, trusted recovery paths, data reconciliation, audit freshness, residual risk registers, and explicit receiving-owner acceptance. Heightened monitoring requires scope, thresholds, cadence, owners, and clear exit terms; temporary permissions must be reviewed and revoked. Where blind spots, unrun batches, or unconfirmed partner checks persist, document unknowns, compensating controls, and reopen triggers rather than claiming absolute safety. Blameless post-incident reviews turn lessons into owned actions backed by acceptance tests, ensuring services recover reliably without dropping unresolved security risks when incident channels close.
