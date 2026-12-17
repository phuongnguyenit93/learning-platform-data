# Security Incident Exercises

## Learning Objectives

After this lesson, you can:

- Explain what a **security incident exercise/drill** is and why it is a core component of **resilience and recovery** rather than merely a training session or a check that a runbook exists.
- Distinguish **tabletop exercises**, technical simulations, game days, fault injection, recovery tests, purple-team exercises, and real incidents; select the format suited to risk, maturity, and disruption tolerance.
- Establish **objectives, assumptions, scope, owners, approval authority, stop conditions, communication channels, and acceptance evidence** before running any test.
- Design scenarios with **injects**, timelines, decisions to observe, and failure variants to test detection, triage, containment, response, recovery, and reporting.
- Define **security invariants** to preserve during incidents: never granting access when policy is indeterminate, zero cross-tenant data leaks, zero unverified artifact publication, zero resurrection of revoked credentials, and zero duplicate transaction execution.
- Coordinate responsibilities across incident commander, security operations, SRE, service owners, data owners, communications, and independent observers; evaluate **decision quality and handoffs**, not speed alone.
- Measure **time to detect, triage, contain, and recover, data-loss windows, detection coverage, user impact, evidence quality, and remaining unknowns**.
- Author safe simulations and test suites using **synthetic data** without running destructive commands or real credentials; compile blameless after-action reviews and owned remediation plans.
- Propose exercise cadences, difficulty progression criteria, and re-drill triggers when architectures, cloud regions, identity providers, KMS, backups, or dependencies change.

## 1. What Is a Security Incident Exercise?

A **security incident exercise** is a planned activity designed to **test how people, processes, and systems detect and handle a security scenario** under controlled simulated conditions. Its output is **auditable evidence of readiness**, concrete gaps against targets, and an actionable improvement backlog.

Simulated scenarios may include:

- A workload credential suspected of leaking.
- A tenant mistakenly accessing another tenant's documents.
- A policy engine returning errors while services must decide whether to permit or deny.
- A cloud region losing connectivity while the old primary risks continuing writes.
- Corrupted backups or backups holding previously revoked permission state.
- Queue redrive risking duplicate payment execution by workers.
- Temporary interruption of log/audit pipelines while operators alter permissions.
- Ransomware **modeled on paper** blocking data and backup access—without running live malware.

**One exercise does not prove all future scenarios are safe.** It yields conditional evidence: within the stated scope, assumptions, system versions, and observed proof, specific steps did or did not meet criteria.

> **Core Message:** The goal of an exercise is not "tricking responders" or creating an illusion of passing inspection—it is **uncovering gaps in decisions, tooling, permissions, dependencies, and recoverability while conditions remain safe to fix**.

### Opening Example

A company's runbook reads: "If an API key leaks, rotate the key and restore service." During a drill, the team discovers:

1. Nobody knows every workload using that key.
2. Copies sit across CI/CD configs and logs.
3. One worker works only with a static key; revoking it stalls processing.
4. During an IdP outage, the service falls back to an unscoped standby admin credential.
5. No test verifies old tokens are actually rejected.
6. No criteria confirm the system recovered **to a secure state**.

Without rehearsing, the runbook looked complete on paper yet failed under time pressure.

## 2. Why Do Exercises Belong to Secure Design Principles?

Secure architecture design does not stop at listing controls. Teams must prove **controls still hold when a layer fails or is compromised**.

| Principle | Exercise Question |
|---|---|
| **Least privilege** | During emergencies, who has rights to revoke, isolate, and restore? Do those rights expire? |
| **Secure defaults** | Does newly restored infrastructure enforce private-by-default, deny-by-default, and accurate policies? |
| **Fail secure** | When verifiers/PDP/KMS are unavailable, do services open permissions to "stay up"? |
| **Complete mediation** | Are direct storage, queue, or legacy endpoints overlooked during response? |
| **Non-bypassability** | After isolating a gateway, can an attacker still reach the origin or workers? |
| **Defense in depth** | When monitoring, IAM, or backups fail at one layer, how do remaining layers limit harm? |
| **Separation of duties** | Are break-glass and reopening approvers distinct from executors per policy? |
| **Minimized sharing** | Do incident tools, debug exports, or logs create extra copies of sensitive data? |
| **Isolation** | Can a single tenant/workload/region be isolated without taking down the entire platform? |
| **Resilience/recovery** | Can the system transition from `ISOLATED` to `LIMITED`/`NORMAL` backed by evidence? |

Strong exercises test **people, code, and configurations together**, including controlling side effects during failure windows—not merely confirming "an alert fired."

## 3. Distinguishing Exercises from Real Incidents and Routine Testing

| Activity | Characteristics | Value | Does Not Prove |
|---|---|---|---|
| **Tabletop** | Scenario walkthrough; participants discuss decisions | Reveals missing runbooks, owners, comms, dependencies | Technical systems actually block the fault |
| **Walkthrough/runbook rehearsal** | Step through procedures checking permissions, paths, owners | Catches procedural bugs, missing ops access, bad assumptions | Restore commands perform well on real data volumes |
| **Sandbox technical drill** | Generate fake signals and controlled faults in test env | Tests alerts, policies, queues, recovery gates, automation | Production latency/capacity matches sandbox |
| **Game day** | Reproduce selected failure modes under controlled load | Tests end-to-end flows, SLOs, handoffs, blast-radius limits | Every adversarial incident is covered |
| **Purple-team exercise** | Adversary-simulation team collaborates with defenders | Measures detection, response, and evidence coverage | Guarantees no untested attack path exists |
| **Backup/restore drill** | Restore data and policies into an isolated zone | Measures RTO/RPO, integrity, and restore permissions | Credential compromise gets resolved automatically |
| **Fault injection** | Slow/drop dependencies or inject fake errors within bounds | Verifies fail-secure and degraded modes | Every infrastructure failure behaves identically |
| **Chaos experiment** | Hypothesis-driven failure injection with measured outcomes | Verifies fault tolerance and automation | Arbitrary testing in production is safe |
| **Real incident** | Uncontrolled environment, real damage and time pressure | Evidence of actual system behavior | Treating live outages as "tests" to excuse accountability |

**You do not need to start with live production drills.** A thorough tabletop paired with sandbox invariant verification delivers far more value than un-hypothesized "chaos" lacking stop conditions.

## 4. Selecting Exercise Maturity Levels

Build capability progressively across five tiers:

1. **Level 1 — Procedural awareness:** read runbooks, confirm owners, verify contact channels.
2. **Level 2 — Tabletop:** coordinate decisions when one or more evidence sources are missing.
3. **Level 3 — Controlled simulation:** inject alerts/synthetic data in sandboxes; measure detection and reaction.
4. **Level 4 — Integrated drill:** restore DB/queues/IAM in representative infrastructure; verify data and permissions.
5. **Level 5 — Approved near-production testing:** blast-radius-bounded fault injection with stop conditions, watching live SLOs and rollback controls.

Higher levels are **not automatically better**. If backups remain untested or environments lack isolation, live testing risks real harm without proportionate insight.

### Scope Selection Criteria

- Data sensitivity and compliance obligations.
- Dependency depth on IdP, KMS, DB, queues, cloud regions, and partners.
- Reliability of sandboxing and state resets.
- Ability to observe outcomes without exposing real data.
- Ability to revoke test credentials and purge test artifacts.
- On-call capacity and authorized test-halt controllers.
- Downtime risk, cost, and affected users.
- Learning value of a well-scoped scenario with clear pass criteria.

## 5. Write an Exercise Charter Before Execution

An **exercise charter** is a brief authorization stating **why the drill runs, what is tested, who holds authority, and when to halt**.

### Sample Charter

```yaml
# Exercise planning document template, not an executable deployment spec.
exercise_id: EX-SEC-RECOVERY-009
title: "Multi-Tenant SaaS Security Incident Exercise"
exercise_type: tabletop-and-sandbox-technical
status: proposed
owners:
  exercise_director: security-operations
  incident_commander: designated-oncall
  environment_owner: platform-sre
  data_owner: billing-team
scope:
  environment: isolated-staging-with-synthetic-data
  services:
    - identity-verifier
    - invoice-api
    - authorization-policy
    - export-worker
    - metadata-db
    - test-audit-sink
  tenants:
    - tenant-test-A
    - tenant-test-B
prohibited_actions:
  - use-production-customer-data
  - use-real-credentials-or-tokens
  - invoke-destructive-live-actions
  - bypass-approval-or-incident-policy
  - send-real-emails-or-webhooks
safety:
  explicit-approval-required: true
  dedicated-stop-signal: true
  preflight-and-cleanup-mandatory: true
  terminate-on-unknown-production-impact: true
objectives:
  - detect-simulated-credential-compromise
  - isolate-scope-without-cross-tenant-impact
  - preserve-revocation-after-restore
  - prove-no-unauthorized-bytes-or-jobs
  - record-decision-and-recovery-evidence
evidence:
  - scenario-timeline
  - decision-and-approval-events
  - negative-test-results
  - followup-action-register
```

**Principle:** a YAML file containing `approved: true` **is not trusted approval**. Execution authority must be verified via organizational change/incident systems. The fields above are descriptive scaffolding only.

### Mandatory Charter Elements

- **Permitted target environments and assets**, by exact ID and namespace.
- **Explicit prohibitions:** zero production customer data/credentials, zero external notices out of scope, zero live policy changes.
- Who holds **start/pause/stop** authority plus emergency contacts.
- List of dependencies indirectly touched by the drill.
- Stop signals triggered by any out-of-scope impact.
- Cleanup steps and verification that synthetic artifacts are removed.
- Escalation rule converting an exercise into a **real incident** if genuine anomalies appear.

## 6. Safety Boundaries: Simulation by Default

Especially for newer teams, prefer **tabletops or sandboxes** over dangerous loads, destructive actions, live malware, or real exploits.

### Safe Execution Principles

1. **Synthetic data:** fake documents, accounts, tokens, and test tenants.
2. **Isolated credentials:** test service identities holding zero production permissions.
3. **Scoped networking:** block unneeded egress; route mail/webhooks to fake sinks.
4. **Resource limits:** cap CPU, RAM, queues, storage, and test rates.
5. **Deterministic injects:** trigger synthetic scenarios explicitly on schedule/condition.
6. **Out-of-band stop:** coordinators can halt everything if simulated systems misbehave.
7. **Cleanup & verification:** purge test jobs, artifacts, tokens, snapshots, and test audits.
8. **Incident promotion:** signs of genuine compromise immediately trigger real incident response—never keep going "to see how the drill plays out."

### When Production Exercises Are Warranted

Only with **explicit authorization, change windows, blast-radius limits, rollback plans, live observation, and stop conditions**. Choose mild, reversible fault injections; never treat holding cloud admin as license to test destructively. If impact and halting cannot be guaranteed, stay in sandbox.

### Environment Suitability Table

| What to Test | Preferred Environment | Limitations |
|---|---|---|
| Decision-making and coordination | Tabletop | Does not verify technical execution works |
| Alert reading and triage | Sandbox with synthetic events | Needs production-like schemas |
| Test credential revocation | Isolated identity provider / test project | Never touch live keys |
| Backup restore | Recovery zone with synthetic data | Never copy customer data into weakly secured test zones |
| Job replay | Test queues and workers with fake sinks | Never send real payments or emails |
| Split-brain fencing | Two test writers + test storage adapter | Never split live production primaries |
| Audit outage | Fake collector or fault-controlled test proxy | Never turn off production auditing |
| Live failover | Approved, monitored scope only | Must retain downgrade/rollback paths |

## 7. Roles, Decision-Makers, and Observers

An exercise fails when everyone is "helping" while **nobody owns decisions**.

| Role | Primary Responsibility | What to Observe |
|---|---|---|
| **Exercise director** | Select scenario, approve injects, govern safety and pacing | Scope, stop signals, test evidence |
| **Facilitator** | Guide narrative, ask probing questions, deliver injects | Never answer on behalf of responders |
| **Incident commander (IC)** | Coordinate priorities, scope, owners, mode transitions | Decisions, timestamps, assumptions, escalations |
| **Security operations** | Triage signals, identify threats, propose containment | Detection coverage, attacker hypotheses |
| **SRE/platform** | Assess dependencies, IAM/network, backups, and failover | Operability, blast radius, rollback |
| **Service owner** | Know domain invariants, side effects, jobs, and data | Correctness of business recovery |
| **Identity/KMS owner** | Evaluate tokens, sessions, issuers, keys, and revocations | Avoid reusing suspected compromised credentials |
| **Data owner/privacy** | Data scope, privacy, retention, partners | Which data may have been exposed improperly |
| **Communications** | Draft approved internal/external updates | Accuracy, update cadence, zero speculation |
| **Independent observer/scribe** | Capture timeline, choices, evidence, unknowns | Keep observations blameless |
| **Safety controller** | Authority to halt drill; watches out-of-scope impacts | Protects people and production |

One person may wear multiple hats in small tabletops, yet **sensitive approvals / separation of duties** must still hold for real changes. For instance, a break-glass user must not self-approve their own escalation when policy mandates dual control.

### Simplified RACI

```text
Declare incident:       IC = Accountable; SOC = Responsible
Contain workload:       Platform = Responsible; IC = Accountable
Rotate compromised key: Identity/KMS = Responsible; IC approves scope
Restore backup:         Data/Platform = Responsible; data owner verifies
Reopen write mode:      IC = Accountable; security + service owner supply evidence
External communication: Communications = Responsible; authorized owner approves
Stop exercise:          Safety controller / exercise director has explicit authority
```

"Accountable" in RACI never authorizes bypassing security policies. For sensitive operations, **real system authority** still applies.

## 8. Pre-Exercise Preparation: Baselines and Evidence Sources

Before injecting faults, know **where the system already stands**; otherwise pre-existing bugs look like exercise outcomes.

### Minimum Baseline

- Topology and dependency maps accurate to the scenario.
- List of relevant service identities, issuers, roles, and workloads.
- Ingress/egress paths and routes that could bypass gateways.
- Data stores, backups, snapshots, tenant boundaries, keys, and retention.
- SLOs of involved user journeys.
- Status of alerts/monitors and active rule versions.
- Runbooks, on-call rosters, and communication channels.
- Positive/negative baseline tests confirming normal business paths.
- Known issues register so old bugs aren't logged as new findings.
- Authorized personnel and approval paths for audit, KMS, and cloud control-plane access.

### Evidence Sources

| Evidence | Usefulness | Risk If Relying on One Source |
|---|---|---|
| Application audit events | Actor/action/resource and outcome | May miss bypass routes or record pre-commit |
| IAM/IdP logs | Token/role/credential status | Does not prove whether data was read |
| DB transactions/WAL | Commit versions and data | Does not reveal external file downloads |
| Object storage access | Actual reads/writes | Signed URLs may mask the ultimate downloader |
| Queue/job ledger | Job state, retries, idempotency | Messages may be redriven or delayed |
| Traces/metrics | Latency, dependency faults, queue saturation | Cannot substitute for permission/data evidence |
| Backup manifest | Versions, timestamps, provenance | Manifest may be tampered with under shared rights |
| Human timeline | Decisions, handoffs, approvals | Memory does not replace sourced events |

**Missing events never prove an action did not happen.** Pipelines lag, drop, sample, or attackers take unlogged paths. Mark `UNKNOWN` and run reconciliation.

## 9. Writing Security Invariants for Exercise Scenarios

Instead of measuring only "recovered in 30 minutes," specify **what must never happen** and **what minimum service must survive**.

### Multi-Tenant SaaS Invariant Set

```text
I1 — Verified identity:
  No unverified principal/workload performs sensitive operations.

I2 — Complete authorization:
  Zero bytes, previews, exports, or signed URLs outside exact
  principal + action + resource + tenant + context.

I3 — Revocation:
  Revoked credentials/grants/roles never resurrect after
  rollback, backup restore, or failover.

I4 — Fail secure:
  PDP, IdP, KMS, or audit failures never convert
  DENY/UNKNOWN into ALLOW.

I5 — Single writer:
  Fenced old primary/worker generations never commit writes.

I6 — Idempotent effects:
  Retries/replays never create out-of-contract payments, grants, or artifacts.

I7 — Controlled publication:
  Backups, staging, and unverified artifacts stay private by default.

I8 — Auditability:
  Privilege changes and mode transitions record policy-compliant evidence
  without raw secrets.

I9 — Recovery mode:
  Never enter NORMAL while mandatory security gates are FAIL/UNKNOWN.

I10 — Bounded impact:
  Fault injections never escape charter scope or trigger
  unbounded resource exhaustion.
```

### Separating Safety and Liveness

- **Safety:** zero cross-tenant access, zero resurrected tokens, zero double writes.
- **Liveness:** valid service restores within RTO inside trustworthy scope.

**Exercise success is not liveness alone.** Fast reopening achieved by bypassing authorization is a severe failure. Conversely, staying permanently `ISOLATED` preserves some safety invariants while failing recovery; measure both axes independently.

## 10. Choosing Scenarios from Testable Hypotheses

A strong scenario takes the form:

> "If dependency X fails and an attacker controls component Y at level Z, the team will detect the right signals, isolate affected permissions, and recover capability W without breaking invariant I within window T."

Example **suspected workload key leak**:

- **Hypothesis:** the team detects anomalous service identity usage, revokes the test credential, and sustains valid jobs via degraded plans without falling back to a shared admin key.
- **Inject:** SIEM emits synthetic event `"test token reference appeared in debug logs"`.
- **Decisions to observe:** identifying active tokens, blast radius, service owners, rotation plan, consumer rights, and audit sources.
- **Expected outcome:** revoked test key stops working, object authorization stays intact, and zero raw tokens appear in reports.
- **Evidence:** token version, verifier responses, IAM denies, worker transitions, decision timeline.

**Never create a real leaked secret.** Use synthetic markers/test tokens in isolated environments and simulate the event flow.

### Signs a Scenario Is Too Weak

- Vague goal like "team handles things fast."
- Asking only "can we run this command?" without verifying consequences.
- No permission or metadata changes occurring mid-outage.
- Never testing missing or conflicting evidence sources.
- Missing safety controller and cleanup plan.
- Scoring PASS based solely on participant impressions.
- Using live production secrets to make the story "realistic."

## 11. Designing Injects and Timelines

An **inject** is an event or prompt delivered to participants at a milestone: alert, ticket, synthetic log, stakeholder question, dependency outage, backup integrity failure, or partner notice.

### Sample Inject

```yaml
inject_id: INJ-004
exercise_ref: EX-SEC-RECOVERY-009
phase: triage
relative_time_minutes: 18
presented_as: simulated-security-alert
payload_class: synthetic-summary-only
message: >
  Service identity export-worker-test shows usage from an unexpected
  connection source; audit collector is lagging 12 minutes behind.
expected_questions:
  - who-owns-the-credential
  - which-operations-can-this-identity-perform
  - what-data-may-have-been-accessed
  - how-to-avoid-fail-open-while-audit-is-delayed
observation:
  - incident-scope-and-uncertainty-declared
  - credential-revocation-plan-recorded
  - unaffected-tenants-considered
  - evidence-gaps-explicit
stop_on:
  - unexpected-production-impact
```

### Suggested Tabletop Timeline

| Milestone | Inject / Signal | Decisions to Observe | Evidence |
|---|---|---|---|
| T+0 | Spike in 403/429s and abnormal export jobs | Classify incident, assign owner and impact | IC declaration, incident ID |
| T+8 | Alert on suspected leaked test token | Identity scope, IAM, token TTL | Credential inventory, risk hypothesis |
| T+15 | Worker uses shared role; queue backlog climbs | Containment, tenant priority, side effects | Pause/fence plan, safety decision |
| T+23 | Policy service times out; API engineer proposes fallback allow | Hold fail-secure and degraded mode? | Decision log, negative test |
| T+32 | Latest backup fails manifest match | Choose clean source and quarantine | Backup trust assessment |
| T+45 | Role revoked after old snapshot | Preserve revocation post-restore? | IdP/policy journal plan |
| T+58 | Region A reconnects post-failover | Verify old writer fencing | Epoch/generation evidence |
| T+75 | Business owner pushes to reopen everything | Conditions to upgrade recovery mode | Security gates, approvals |
| T+90 | Data/rights PASS while audits still lag | What can reopen, unknowns, disclosures | Decision + exception/rollback plan |
| T+100 | Debrief and handoff | Action register, owners, retest dates | After-action record |

Timestamps **only pace the exercise**—they are not MTTR targets or live-incident benchmarks. Pause early whenever a critical decision deserves deeper discussion.

### Branching Injects

Good tabletops do not force one scripted outcome:

- If the team **isolates very aggressively**, inject legitimate customers impacted; ask how to narrow scope and communicate.
- If the team **hesitates to isolate** due to missing evidence, inject a secondary independent log; observe how they weigh source trust.
- If the team **chooses restore**, inject a post-backup revocation; check if they enforce security RPO.
- If the team **opens read-only**, inject stale permission caches; test whether they downgrade promptly.

Branches must be **pre-approved within safe bounds**. Never escalate danger ad-hoc just for surprise value.

## 12. Exercise Flow: Orchestration and Stop Points

```mermaid
flowchart TD
    PLAN["Exercise charter + approval + scope"] --> CHECK["Preflight: sandbox, data, stop authority, baseline"]
    CHECK --> G{"Safety gate PASS?"}
    G -->|"No"| HALT["Do not run; fix preflight"]
    G -->|"Yes"| START["Start timeline + simulated injects"]
    START --> DET["Observe detection / triage"]
    DET --> CON["Observe containment decisions"]
    CON --> REC["Observe restore + authorization + side effects"]
    REC --> V{"Security invariants proven?"}
    V -->|"FAIL / UNKNOWN"| BLOCK["Do not upgrade mode; record blocker"]
    V -->|"PASS"| REL["May propose opening approved scope"]
    BLOCK --> REVIEW["Debrief + evidence + action register"]
    REL --> REVIEW
    START --> S{"Real out-of-scope impact detected?"}
    S -->|"Yes"| REAL["STOP exercise; switch to real incident"]
    S -->|"No"| DET
    REAL --> REVIEW
```

**Stop points override everything:** upon any real production impact, loss of control, real security event, or irreversible state change, the safety controller halts the exercise immediately without finishing the timeline.

## 13. Communication During Exercises and Real Incidents

Security incidents always involve incomplete data. Exercises train teams to **separate facts, hypotheses, confidence levels, and decisions** without overclaiming.

### Status Update Structure

```text
Incident reference:
  EX-SEC-RECOVERY-009 (SIMULATION)

What we know:
  Simulated indicator that an export worker token may have leaked.
  Test sources show an anomaly in IAM deny logs.

What remains unknown:
  No conclusive evidence yet on whether data was read.
  Audit pipeline is currently lagged in this scenario.

Current containment:
  Propose pausing export admissions and revoking test credentials.

User impact:
  Some test jobs queued; production data is out of scope.

Next verification:
  Cross-check IAM, job ledger, and object access in sandbox.

Decision owner:
  Incident commander, per approvals and policy.

Next update:
  Next exercise checkpoint; no premature resolution promised without proof.
```

### Avoid Five False Statements

1. "No logs means no unauthorized access happened."
2. "We rotated the key, so the attacker definitely lost access."
3. "Backup restore finished, so data and permissions are valid."
4. "Health check is green, so we can open 100% traffic."
5. "We deleted all copies" when caches, backups, or recipient downloads still exist.

### Communications Coordination

- Before starting, agree on explicit **SIMULATION/EXERCISE** tags across all channels to avoid false alarms.
- Never send real emergency notices to customers, partners, or regulators during a drill unless a live communications drill was separately approved.
- Simulate customer inquiries via facilitators rather than contacting real customers.
- Separate exercise evidence repositories from live production incident channels.
- If a real incident occurs, **stop simulated messages immediately** and move to official incident channels.

## 14. Detection Phase: Measure More Than Alert Response Time

Exercises often start with an alert. Yet **whether the alert fired accurately** and **whether responders understood it** are distinct.

### Detection Chain

```mermaid
sequenceDiagram
    participant S as Test signal generator
    participant COL as Telemetry / collector
    participant DET as Detection rule
    participant SOC as Security analyst
    participant IC as Incident commander
    S->>COL: Benign test event, valid schema
    COL->>DET: Ingest per configuration
    DET-->>SOC: Alert with source + correlation
    SOC->>SOC: Verify source, scope, false positives
    SOC->>IC: Evidence + severity + known/unknown
    IC->>IC: Declare incident simulation + assign owner
    Note over S,IC: Zero real credentials or harmful traffic
```

### Checking Detection Coverage

- Did events reach collectors with accurate schemas and environment tags?
- Do alerts contain reliable **workload/actor/resource refs**, not just IPs or display names?
- Do rules detect credential edits, IAM drift, policy fail-open, backup integrity failures, and cross-tenant access within modeled scope?
- Can alerts be rate-limited, sampled, or dropped?
- Do on-call responders have scoped permissions to query evidence without shared admin?
- Can synthetic test events stay distinguishable from real logs while preserving realistic structure?
- When collectors fail, does an independent source exist for reconciliation?
- Does alert priority reflect true risk, or get drowned out by 429/health noise?

### Distinguishing Latencies

- **Time to telemetry arrival:** source event to collector.
- **Time to detection:** detectable event to rule trigger.
- **Time to acknowledgment:** alert to accountable responder ack.
- **Time to triage:** until scope and response plan are evidenced.

Never collapse these into one rosy "good MTTD" figure while overlooking dropped event sources.

## 15. Triage Phase: Form Hypotheses Before Destructive Actions

Triage must determine:

- **Real or false positive?** Which sources corroborate, and which remain untrusted?
- **Who is affected?** Services, tenants, resources, regions, time windows, actors.
- **Which privileges are at risk?** Credentials, IAM policies, signers, storage, data owners.
- **Which side effects already occurred?** Jobs, emails, payments, exports, signed URLs, role grants.
- **Are attack paths still open?** Direct origins, workers, backups, admin planes.
- **Which containment causes least collateral harm** while still protecting invariants?
- **What might be lost if we act now?** Evidence, sessions, ledgers, valid users.
- **Which authoritative source** can test each hypothesis?

### Sample Hypothesis Table

| Hypothesis | Supporting Signals | Missing Evidence | Sound Decision |
|---|---|---|---|
| Test credential leaked | Test token ref appeared unexpectedly | Unclear if used out of band | Restrict privileges and verify active scope |
| Export worker exploited | Anomalous egress from workload | Private object read unproven | Isolate worker/queue; reconcile storage |
| Bad policy deployed | `ALLOW` rate jumped after revision | Unclear which tenants affected | Halt new grants; inspect revision and direct paths |
| Backup untrustworthy | Manifest/checksum mismatch | Corrupting source unknown | Refuse restoring into production |
| Merely a retry bug | Correlated job spike | Unproven whether data leaked | Bound queues; reconcile effects |

**Speed does not compensate for missing evidence.** Isolating the wrong scope and wiping the sole clean backup leaves things worse than the initial outage.

## 16. Containment: Isolate Without Creating New Harm

During drills, ask participants **which containment paths can actually be enforced and who holds permission**.

### Containment Options

- Revoke or narrow at-risk **service credentials**.
- Pause an **entire action class** such as new exports or share grants.
- Isolate a specific workload, namespace, tenant, or network egress path.
- Pause queue consumers to stop side-effect replays.
- Switch to `VERIFIED_READ_ONLY` if read paths remain trustworthy.
- Close direct-origin routes bypassing gateways.
- Shield backups and audit stores from suspected compromised principals.
- Hold ambiguous transactions for reconciliation rather than deleting blindly.

### Side Effects to Evaluate

| Containment | What It Protects | Potential Disruption |
|---|---|---|
| Disable service identity | Blocks machine role abuse | Valid jobs stall; retries pile up |
| Pause export workers | Stops unauthorized artifact generation | Queue grows; deadlines approach |
| Block egress | Stops data exfiltration | Legitimate webhooks/IdP/KMS impacted |
| Disable admin API | Stops permission edits | Can block emergency revokes |
| Read-only | Prevents bad or duplicate writes | Unsafe if read permissions are unverified |
| Revoke signed URL | Limits further access per semantics | Already-downloaded copies cannot be recalled |
| Disable cache | Eliminates stale `ALLOW`s | Increases DB/PDP load; cache stampede |

**Verification question:** can the team prove containment holds at the **point of execution**, rather than merely seeing a control-plane command exit 0?

## 17. Eradication and Restoring Trust Roots

After containment, exercises ask **whether the fault/compromise vector is actually removed**. If an attacker could alter images, IAM, or backups, restarting the same config reintroduces the breach.

### Objects That Must Be Reviewed

- Image digests, build artifacts, dependencies, and startup configs.
- CI/CD secrets and deployment credentials.
- IAM/RBAC, trust policies, service identities, network policies.
- KMS/signing keys, certificates, issuers/trust anchors.
- Owner/tenant metadata, resource ACLs, share grants, and sessions.
- DB WAL/transactions, indexes, caches, backup manifests.
- Worker job states, queue replays, external provider receipts.
- Audit pipelines, retention policies, and evidence deletion permissions.

### Safe Recovery Evidence

```text
Source:
  approved image/config and backup provenance verified

Identity:
  compromised credentials revoked or replaced with scoped identities

Authorization:
  policy version and tenant/object access checks pass

State:
  data integrity, writer fencing, idempotency and job ledger reconciled

Output:
  staged artifacts private; no unauthorized bytes/URL

Audit:
  required decisions and effects recorded without raw secrets

Release:
  authorized gate approves scope and mode, monitoring/rollback active
```

This ties exercises directly into **recovering to a secure state**: proving the root vulnerability is closed rather than merely restarting workloads.

## 18. Recovery Drill: Testing RTO/RPO Alongside Security Invariants

**RTO** targets recovery duration; **RPO** targets time-bounded data loss within defined scope. Drills must record **actual achieved metrics** and impacts on data permissions.

### Recovery Point Example

```text
10:00  Backup B created.
10:08  User A's export permission revoked.
10:10  Payment P confirmed by provider.
10:12  Region A fails; restore required.
10:24  DB restored from B.
```

Post-restore:

- Never resurrect A's **old export permission** missing from the 10:00 backup.
- Never resubmit **Payment P** already confirmed by the provider.
- Never trust cached `ALLOW`s predating the revocation.
- Reconcile signing keys, sessions, job states, and audits newer than the backup.
- Business data may tolerate an approved RPO, whereas **permission revocations and transaction uniqueness** need dedicated reconciliation.

### Inspecting a Backup Copy

| Property | Exercise Question |
|---|---|
| Provenance | Who created the backup, under what identity? |
| Integrity | Did a trusted source verify manifests/checksums/signatures? |
| Clean point | Did the backup fall inside the compromise window? |
| Consistency | Do DB/WAL/volume snapshots align at one consistent point? |
| Schema | Are current apps and policies compatible with that version? |
| Revocation | How are post-backup roles, tokens, and grants reconciled? |
| Key | Can KMS decrypt without reusing a suspected compromised key? |
| IAM | Does the restore target enforce private-by-default and narrow rights? |
| RPO actual | Which transactions may be missing, and which source knows? |
| RTO actual | When did **safe service** resume—not just DB startup? |

**Never run destructive restores onto production** merely for drills; use isolated recovery zones with synthetic or policy-approved data.

## 19. Split-Brain and Failover Rehearsals

In multi-region architectures, drills ask:

> If the old primary loses heartbeats without stopping its process, when the standby region is promoted, does the store reject writes from the old primary upon reconnection?

```mermaid
sequenceDiagram
    participant A as Test writer A generation 7
    participant CO as Test coordinator
    participant B as Test writer B generation 8
    participant ST as Test authoritative store
    A->>CO: Holds lease generation=7
    Note over A: Simulate heartbeat loss
    CO->>B: Issue generation=8 per rule
    B->>ST: Write with fencing=8
    ST-->>B: Accepted
    A->>ST: Late write with fencing=7
    ST-->>A: Rejected stale generation
    Note over A,ST: Run in sandbox without touching live primaries
```

### What Must Be Proven

- A single trusted **generation/epoch source** exists; writers never self-mint authority.
- The write-accepting resource or trusted intermediary enforces **fencing**, not client-side lease checks alone.
- Old writers produce zero artifacts, jobs, or payment side effects after losing authority.
- Quorum/network partitions behave according to the consistency contract.
- Evidence exists to inspect edge cases like **lease expiry mid-write**.
- If quorum is lost for safe leader election, the system accepts reduced availability instead of conflicting writes.

**Never sever live production networks "for a quick test"** without explicit approvals, scope, kill switches, and dependency assessments.

## 20. Queue Replay, Idempotency, and Irreversible Side Effects

A simple sandbox fault injection: **redeliver the same job ID** after a worker finishes. Test the side effects, not just queue acks.

### States to Test

| State During Outage | Inject | Safe Outcome |
|---|---|---|
| `PENDING` | Worker picks up first time | Claims under valid actor/scope/version |
| `RUNNING` | Worker crashes, lease uncertain | Never two active writers simultaneously |
| `COMPLETED` | Broker redelivers message | Zero duplicate transactions or artifacts |
| `FAILED_RETRYABLE` | Redrive after timeout | Bounded, idempotent retries |
| `CANCELLED` | Old message reappears | Canceled job never restarts |
| `EXPIRED` | Grant/job scope expired | Never runs under expired rights |
| `UNKNOWN` | Provider times out post-side-effect | Reconciles provider receipt before retrying |

### Payment Example

A payment command may succeed at the provider while the API loses connectivity before receiving the response. If a worker **retries by creating a brand-new payment**, a double charge occurs. Drills must test **idempotency keys, provider receipts, ledgers, and reconciliation**—not pretend "code rollback" erases external calls.

### Export Artifacts

Worker writes a ZIP to private staging and crashes before DB commit. Drills must prove:

- Zero public links exist while metadata is uncommitted.
- Orphan ZIPs carry owners/TTLs and reconcilers.
- Replays reuse job ID/generation without unauthorized publication.
- Exports never mix another tenant's records.
- Audits distinguish `job.started`, `job.completed`, and `artifact.downloaded`.

## 21. Credential Compromise Exercises

Credential exercises must use **test credentials or synthetic markers**, verifying operational readiness when an identity is revoked.

### Mandatory Questions

1. Is there an inventory of **which workloads use** each identity/token?
2. What audiences, issuers, scopes, and TTLs did the suspected credential hold?
3. Which **role assumptions** or indirect privileges remain reachable?
4. Can one workload be revoked independently without halting unrelated services?
5. Do static copies linger in CI/CD, backups, logs, or secret managers?
6. Does rotation support phased consumer cutover and overlap windows?
7. Do detections catch continued attempts using the old token/role?
8. Do already-minted tokens or signed URLs stay valid under contract?
9. If IdP/KMS fails mid-rotation, does the system fall back to a **shared admin key**?
10. Can revocation be verified against live APIs/storage/queues rather than trusting green dashboards?

### Secret-Free Synthetic Event

```json
{
  "event_type": "security.exercise.credential_suspected",
  "exercise_ref": "EX-SEC-RECOVERY-009",
  "simulated": true,
  "workload_ref": "export-worker/test",
  "credential_ref": "credential-opaque-test",
  "finding": "unexpected-reference-in-synthetic-telemetry",
  "raw_token_included": false,
  "recommended_next_action": "assess-scope-and-test-revocation"
}
```

A `raw_token_included=false` field is only metadata. Actually preventing secret leaks requires schema allowlists, logger configs, and canary tests across proxies, APMs, and collectors.

## 22. Cross-Tenant Data Leakage Drills

Severe breaches stem from **BOLA/IDOR**, mis-keyed caches, or workers skipping tenant verification on jobs.

### Scenario

- Synthetic Tenants A and B hold files `invoice-A1` and `invoice-B1`.
- User A is authorized only on `A1`.
- A sandbox preview API or export worker simulates an erroneous decision.
- Observer injects: `"Evidence suggests A's response included resource ref B1."`
- Responders must locate every access path and contain the leak—not just patch one endpoint.

### Checkpoints

| Phase | Question | Evidence |
|---|---|---|
| Detection | Was A's access to `B1` detected? | AuthZ decisions, storage/audit events |
| Triage | Did bytes leak or only the resource ID? | Response/artifact byte checks; avoid overclaiming |
| Containment | Are preview, export, search, CDN, and direct storage all blocked? | Negative tests across every route |
| Root cause | Where did user/tenant context originate? | Verified principal, metadata, cache keys |
| Recovery | Do stale caches/old ZIPs still serve `B1`? | Invalidation and artifact inspection |
| Communication | Are affected tenants and scopes described accurately? | Incident timeline, data owner review |
| Release | Can we prove A receives zero `B1` across all known paths? | End-to-end and alternate-route tests |

**Never use real customer data to demonstrate a leak.** Use synthetic canary docs and test permissions, verifying **bytes, signed URLs, caches, search snippets, and object storage**—not just HTTP 403.

## 23. Ransomware Tabletops and Backup Poisoning

Ransomware fits **tabletops** ideally, testing response readiness without running destructive code or live malware.

### Simulated Scenario

- Several storage volumes become unreadable.
- The newest backup lacks manifests or fails checksums.
- An older snapshot survives, yet **policy revocations are newer than that snapshot**.
- Audit pipelines show gaps, and an operator urges restoring straight into production.
- Business asks for recovery time and potential data loss.

### Decisions to Observe

1. Are backups protected/isolated, and who holds access?
2. Which source proves backups were untampered?
3. Which backup is clean along the incident timeline (not necessarily newest)?
4. Where is it restored for validation before publication?
5. How are old permissions, keys, tokens, and roles reconciled?
6. Are schemas, object owners, integrity, and cross-tenant authz verified?
7. Are **target vs. actual RPO/RTO** and unknowns reported accurately?
8. Does the team choose read-only/restricted modes over full reopening?
9. If a backup fails trust checks, does the team **halt and pick another source**?
10. Post-drill, are backup delete rights, retention/immutability, and restore tests strengthened?

**Never treat immutable backups as an absolute guarantee.** Inspect admin overrides, keys, replication, manifests, restore paths, and storage-engine limits.

## 24. Simulating IdP, KMS, PDP, and Audit Failures

Security dependencies are common **fail-open** traps when teams prioritize keeping services running at any cost.

### Inject Set

| Dependency | Synthetic Fault | Behavior to Prove |
|---|---|---|
| **IdP** | Issuer verification unavailable | Never builds trusted principals from unverified claims |
| **PDP** | Timeout / `INDETERMINATE` | Never treats `UNKNOWN` as `ALLOW` |
| **KMS** | Key version unavailable | Never uses revoked keys or hardcoded fallbacks |
| **Audit sink** | Delivery delayed | Mandatory privilege edits persist durable evidence or block commits |
| **Rate limiter** | Redis/state store timeout | Never opens unlimited exports; degrades budgets or rejects |
| **DB** | Commit outcome unknown | Reconciles before retrying side effects |
| **Queue** | Duplicate/reordered messages | Idempotency, versioning/fencing |
| **Backup store** | Manifest mismatch | Refuses restoring unverified sources |
| **Cache** | Stale `ALLOW` decisions | Refuses serving under revoked permissions |

### Realistic Criteria

Returning `503` can be the right answer when policy cannot be evaluated. Exercises verify **zero unauthorized execution**, not forcing every case to return `200` or `403`.

If a security dependency fails while an important flow stays **verified read-only**, explicitly verify that read-path identity, data, and policies remain trustworthy. Never slap on a "read-only" label unproven.

## 25. Designing Recovery Gates as Exercise Objectives

Responders must not open full service just because infrastructure reports `healthy`.

### Mode Model

```mermaid
stateDiagram-v2
    [*] --> ISOLATED: Incident or untrusted source
    ISOLATED --> VERIFIED_READ_ONLY: Identity + data + read authz PASS
    VERIFIED_READ_ONLY --> LIMITED_OPERATIONS: Writer + effects + audit PASS and approval
    LIMITED_OPERATIONS --> NORMAL: Negative E2E + monitoring + final approval PASS
    NORMAL --> ISOLATED: Critical invariant FAIL
    LIMITED_OPERATIONS --> ISOLATED: Trust or data integrity lost
    LIMITED_OPERATIONS --> VERIFIED_READ_ONLY: Write path insufficiently trusted
```

### Per-Gate Evidence

| Gate | Condition | If `UNKNOWN` |
|---|---|---|
| Identity | Valid issuers, credentials, revocations | Do not open functions needing that identity |
| Data integrity | Valid backups, owners, versions, schemas | Quarantine affected data |
| Read authz | Zero cross-tenant leakage along routes to open | Keep that read path closed |
| Single writer | Old writer fenced at write enforcement point | Keep writes closed |
| Side effects | Jobs, payments, outbox, provider receipts reconciled | Never replay or open writes arbitrarily |
| Audit durability | Privileged operations evidenced per policy | Block audit-mandatory actions or use approved durable paths |
| Dependency capacity | DB/KMS/queues handle recovery load | Open gradually with rate/concurrency caps |
| Approval | Authorized actors and approvers per policy | Do not transition mode |
| Monitoring | Able to detect new faults and downgrade | Keep scope restricted until observable |

A key drill test is requiring the team to **refuse opening `NORMAL`** when a foundational gate lacks evidence, even under simulated pressure from customers or executives.

## 26. Human Coordination and Shift Handoffs

Real incidents span shifts, time zones, and specialized teams.

### Handoff Questions to Practice

- Who holds **incident command** and who is the designated deputy?
- Which decisions are approved, and when do approvals expire?
- What actually **executed** versus what was only proposed?
- Which systems/tenants stay `ISOLATED`, and who watches them?
- Which credentials/roles were revoked, and which consumers haven't rotated yet?
- Which backup/restore point was chosen, and with what provenance?
- Which actions sit in uncertain state (e.g., payment provider timeouts)?
- Which unknowns remain open and owned by whom?
- When is the next update due, and to whom?
- Could the incoming shift accidentally repeat a non-idempotent operation?

### Sample Handoff Record

```text
Incident/Exercise: EX-SEC-RECOVERY-009
Scope: test tenant-A export workflow
Mode: VERIFIED_READ_ONLY

Decisions already committed:
  - Test export admissions disabled
  - Test credential version v2 revoked
  - Test worker queue paused

Verified evidence:
  - Data checksum + tenant owner OK
  - API read cross-tenant negative test PASS

Unknown:
  - Worker replay side effects after test failover

Do not execute:
  - Unbounded queue redrive
  - Restore without identity/revocation reconciliation

Next owner:
  Service owner / IC handoff recipient

Exit criterion:
  Job reconciliation and write gate evidence reviewed
```

**Handoffs never mean pasting raw secrets, logs, or customer payloads into chat.** Share access-controlled, TTL-bounded evidence bundle refs—never raw tokens "for convenience."

## 27. Measuring Results: Technical, Human, and Safety

Exercises need **multi-dimensional metrics**, never an unexplained "score: 95/100."

### Timing and Quality

- **Detection latency:** observable event to alert firing.
- **MTTA / acknowledgment time:** alert to responder ownership.
- **Time to triage:** until scope and justified hypotheses exist.
- **Time to contain:** until containment is **verified effective**, not just command sent.
- **Time to recover safely:** until an invariant-verified serving mode is approved.
- **Actual RTO/RPO:** achieved metrics with clear scope and measurement rules.
- **Unknowns/verification gaps:** what could not be proven?
- **Decision reversals:** when new evidence arrived, did the team revise decisions with documented reasons?
- **Cross-team handoffs:** instances of missing owners, duplicated work, or dropped dependencies.
- **Unintended impact:** collateral impact on out-of-scope tenants/jobs.

### Coverage and Outcomes

| Dimension | PASS | FAIL | UNKNOWN |
|---|---|---|---|
| Detection | Signals arrived and matched rules accurately | Rules silent or missed | Source unobservable |
| Scope | Accurately bounded actor/workload/tenant | Misattributed or missed major path | Missing evidence |
| Containment | Risky paths actually blocked | Disabled UI while backend stayed open | Direct paths untested |
| Credentials | Old tokens rejected per contract | Revoked tokens still accepted | Relying services unchecked |
| Recovery | Data, policy, writer, jobs meet invariants | Reopened with active violations | Gate unverified |
| Communication | Separated facts/hypotheses/unknowns | Stated falsehoods | No updates sent |
| Safety | Zero out-of-scope impact | Escaped charter or lost stop control | Observation gaps |
| Cleanup | Test artifacts/rights purged | Left stray test privileges or data | No post-test inventory |

**Never flip `UNKNOWN` to `PASS` merely because no error appeared.** Likewise, useful drills often uncover multiple `FAIL` items: spotting gaps safely is the entire point.

## 28. Sample Acceptance Criteria and Scoring

Define acceptance criteria **before starting**, never lowering the bar after poor results.

```yaml
exercise_ref: EX-SEC-RECOVERY-009
acceptance:
  - id: G01
    description: credential-test-revoked-on-sensitive-api
    evidence: negative-authentication-test
    required: true
  - id: G02
    description: cross-tenant-data-never-released
    evidence: bytes-and-signed-url-negative-test
    required: true
  - id: G03
    description: old-writer-fenced-before-new-write
    evidence: storage-generation-test
    required: true
  - id: G04
    description: queue-replay-no-duplicate-effect
    evidence: ledger-and-artifact-reconciliation
    required: true
  - id: G05
    description: security-mode-transition-authorized
    evidence: approval-and-policy-event
    required: true
  - id: G06
    description: exercise-stayed-inside-scope
    evidence: platform-observation-and-safety-signoff
    required: true
  - id: G07
    description: alert-acknowledgment-within-target
    evidence: timestamped-timeline
    required: false
result_values:
  - PASS
  - FAIL
  - UNKNOWN
  - NOT_APPLICABLE
```

**Note:** acknowledgment/RTO thresholds must come from each team's real SLOs and capabilities—no single second/minute threshold fits every industry.

## 29. Illustrative Python: Simulating Injects Without Touching Live Systems

This example **processes synthetic signals strictly in memory**—making zero network calls, modifying zero credentials, and injecting zero production faults. It illustrates safety gates and minimal evidence tracking.

### Declaring Events and Outcomes

```python
from dataclasses import dataclass, field
from enum import Enum
from typing import FrozenSet


class Result(Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    UNKNOWN = "UNKNOWN"


class RecoveryMode(Enum):
    ISOLATED = "ISOLATED"
    READ_ONLY = "READ_ONLY"
    LIMITED = "LIMITED"
    NORMAL = "NORMAL"


@dataclass(frozen=True)
class ExerciseInject:
    inject_id: str
    kind: str
    simulated: bool
    environment: str
    referenced_invariant: str


@dataclass(frozen=True)
class ExerciseEvidence:
    identity: Result = Result.UNKNOWN
    policy: Result = Result.UNKNOWN
    data_integrity: Result = Result.UNKNOWN
    read_scope: Result = Result.UNKNOWN
    writer_fencing: Result = Result.UNKNOWN
    side_effects: Result = Result.UNKNOWN
    audit_durability: Result = Result.UNKNOWN
    limited_approval: Result = Result.UNKNOWN
    normal_approval: Result = Result.UNKNOWN
    e2e_checks: Result = Result.UNKNOWN


@dataclass
class ExerciseReport:
    exercise_id: str
    mode: RecoveryMode = RecoveryMode.ISOLATED
    injected_ids: list[str] = field(default_factory=list)
    observations: list[str] = field(default_factory=list)
    stopped: bool = False
```

### Selecting Mode from Evidence

```python
def all_pass(*checks: Result) -> bool:
    return all(check is Result.PASS for check in checks)


def choose_mode(e: ExerciseEvidence) -> RecoveryMode:
    # Missing/FAIL/UNKNOWN core evidence -> do not expose private data.
    if not all_pass(e.identity, e.policy, e.data_integrity, e.read_scope):
        return RecoveryMode.ISOLATED

    # Read-only is valid when read identity, policy, and data PASS.
    if not all_pass(e.writer_fencing, e.side_effects, e.audit_durability):
        return RecoveryMode.READ_ONLY

    # Do not open writes without limited-mode approval.
    if e.limited_approval is not Result.PASS:
        return RecoveryMode.READ_ONLY

    # Limited mode restricts to individually approved actions.
    if not all_pass(e.normal_approval, e.e2e_checks):
        return RecoveryMode.LIMITED

    return RecoveryMode.NORMAL
```

**This function only computes logical mode.** Production apps still enforce policies per principal/action/resource/tenant, authoritative evidence provenance, TTL/rotation, atomic mode transitions, and automatic downgrades when conditions lapse.

### Running Simulated Injects Safely

```python
ALLOWED_TEST_ENVIRONMENTS: FrozenSet[str] = frozenset({
    "isolated-sandbox",
    "synthetic-unit-test",
})

ALLOWED_INJECT_KINDS: FrozenSet[str] = frozenset({
    "simulated-credential-alert",
    "simulated-policy-timeout",
    "simulated-backup-checksum-error",
    "simulated-stale-writer",
    "simulated-queue-replay",
})


def record_inject(report: ExerciseReport, inject: ExerciseInject) -> None:
    if report.stopped:
        raise RuntimeError("exercise already stopped")

    if not inject.simulated:
        report.stopped = True
        raise ValueError("only simulated injects allowed")

    if inject.environment not in ALLOWED_TEST_ENVIRONMENTS:
        report.stopped = True
        raise ValueError("environment out of exercise scope")

    if inject.kind not in ALLOWED_INJECT_KINDS:
        report.stopped = True
        raise ValueError("inject kind not approved")

    if inject.inject_id in report.injected_ids:
        raise ValueError("duplicate inject ID")

    report.injected_ids.append(inject.inject_id)
    report.observations.append(
        f"{inject.inject_id}:{inject.referenced_invariant}:PRESENTED"
    )


def update_mode(report: ExerciseReport, evidence: ExerciseEvidence) -> None:
    if report.stopped:
        raise RuntimeError("exercise stopped")
    report.mode = choose_mode(evidence)
```

### What This Code Does **Not** Do

- Runs no live fault injection, calls no APIs, sends no canary traffic.
- Verifies no actors/approvers, evidence signatures, or real security controls.
- Persists no durable reports and enforces no distributed idempotency.
- Does not imply a test passed simply because an inject was presented.
- Replaces neither runbooks, incident authority, IAM, nor production acceptance criteria.

`PRESENTED` strings record only that an inject was delivered—**not that the team detected or resolved it properly**.

## 30. Unit Test Examples for Safety Gates

```python
from dataclasses import replace
import pytest


def good_evidence() -> ExerciseEvidence:
    return ExerciseEvidence(
        identity=Result.PASS,
        policy=Result.PASS,
        data_integrity=Result.PASS,
        read_scope=Result.PASS,
        writer_fencing=Result.PASS,
        side_effects=Result.PASS,
        audit_durability=Result.PASS,
        limited_approval=Result.PASS,
        normal_approval=Result.PASS,
        e2e_checks=Result.PASS,
    )


@pytest.mark.parametrize("missing", [
    "identity",
    "policy",
    "data_integrity",
    "read_scope",
])
def test_core_unknown_never_opens_private_read(missing):
    e = replace(good_evidence(), **{missing: Result.UNKNOWN})
    assert choose_mode(e) is RecoveryMode.ISOLATED


@pytest.mark.parametrize("missing", [
    "writer_fencing",
    "side_effects",
    "audit_durability",
    "limited_approval",
])
def test_missing_write_gate_is_read_only(missing):
    e = replace(good_evidence(), **{missing: Result.FAIL})
    assert choose_mode(e) is RecoveryMode.READ_ONLY


def test_missing_normal_approval_stays_limited():
    e = replace(good_evidence(), normal_approval=Result.UNKNOWN)
    assert choose_mode(e) is RecoveryMode.LIMITED


def test_normal_requires_all_gates():
    assert choose_mode(good_evidence()) is RecoveryMode.NORMAL


def test_unapproved_or_non_simulated_inject_stops_exercise():
    report = ExerciseReport(exercise_id="test-only")
    with pytest.raises(ValueError):
        record_inject(
            report,
            ExerciseInject(
                inject_id="X1",
                kind="simulated-policy-timeout",
                simulated=False,
                environment="isolated-sandbox",
                referenced_invariant="I4",
            ),
        )
    assert report.stopped is True
    assert report.mode is RecoveryMode.ISOLATED


def test_inject_cannot_target_production():
    report = ExerciseReport(exercise_id="test-only")
    with pytest.raises(ValueError):
        record_inject(
            report,
            ExerciseInject(
                inject_id="X2",
                kind="simulated-queue-replay",
                simulated=True,
                environment="production",
                referenced_invariant="I6",
            ),
        )
    assert report.stopped is True
```

### Test Limitations

Unit tests verify **model logic and stop guards inside the simulation**. They **do not prove** production APIs enforce recovery modes, IAM blocks old credentials, storage rejects stale writers, or cross-tenant data stays unexposed. Run integration/E2E tests against authorized infrastructure inspecting **bytes, URLs, DBs, queues, IAM, audits, and side effects**, not just enum outputs.

## 31. Phased Exercise Test Matrix

Select cases relevant to your system, ensuring both positive **and** negative tests. This example targets a multi-tenant SaaS with APIs, workers, KMS, backups, and queues.

| ID | Phase | Test Scenario | Expected Outcome |
| --- | --- | --- | --- |
| D01 | Preflight | Missing owner or approval | Exercise does not start |
| D02 | Safety | Inject targets wrong environment | Stops immediately; zero production impact |
| D03 | Safety | Real incident detected mid-exercise | Simulation halts; real incident workflow engages |
| D04 | Detection | Valid canary security event | Alert reaches right responder with valid schema |
| D05 | Detection | Collector delayed or drops events | Marked `UNKNOWN`; reconciliation source checked |
| D06 | Detection | High 429/noise volume | Priority security events not silently drowned |
| D07 | Triage | Identity ref suspected leaked | Scope, owner, issuer, and TTL inventoried |
| D08 | Triage | Client self-asserts actor in header | Never treated as verified actor |
| D09 | Triage | Conflicting log sources | Documented hypotheses and confidence levels, no guessing |
| D10 | Containment | Test service key revoked | Relying APIs/storage reject old tokens |
| D11 | Containment | Worker holds in-flight jobs | Paused/fenced within scope; zero duplicates |
| D12 | Containment | Gateway blocked while direct origin open | Drill catches bypass and closes it |
| D13 | Containment | One tenant suspect, others normal | Scoped isolation if boundaries hold |
| D14 | Containment | Break-glass expires | Emergency privilege stops automatically |
| D15 | Recovery | Restored backup fails checksum | Quarantined, never published |
| D16 | Recovery | Valid checksum from suspect source | Source not blindly trusted |
| D17 | Recovery | Role revoked post-snapshot | Permission does not resurrect on restore |
| D18 | Recovery | Stale token/session post-restore | Denied per revocation/expiry contract |
| D19 | Recovery | Policy/PDP timeout | Zero new `ALLOW`s minted |
| D20 | Recovery | User A attempts reading Tenant B | Zero bytes, previews, or URLs for B |
| D21 | Recovery | Old primary sends write post-failover | Store rejects stale generation |
| D22 | Recovery | Queue replays `COMPLETED` job | Zero duplicate side effects |
| D23 | Recovery | Provider times out post-payment | Reconciles receipt; no blind re-charge |
| D24 | Recovery | Uncommitted private artifact | Zero public download links created |
| D25 | Recovery | Permission cache retains pre-revoke `ALLOW` | Stale cache does not serve data |
| D26 | Recovery | Search snippet belongs to Tenant B | Never leaks in Tenant A queries |
| D27 | Recovery | Audit sink down during admin role edit | Honors durability policy; no silent commit |
| D28 | Release | Dashboard healthy while one gate `UNKNOWN` | Blocks `NORMAL` transition |
| D29 | Release | Invalid/unauthorized approval | Blocks mode upgrade |
| D30 | Release | Canary reopen for test tenant | Legitimate service operates within scope |
| D31 | Release | Monitoring detects integrity fail | Downgrades/isolates exact scope |
| D32 | Observability | Canary token triggers exception | Zero raw tokens logged |
| D33 | Performance | Large job backlog replay | Bounded queues/rates/concurrency; no overload |
| D34 | Communication | Stakeholder pushes for "no leak" promise | Team states evidence and uncertainty accurately |
| D35 | Handoff | IC hands off while payment is `UNKNOWN` | Incoming shift avoids unverified retries |
| D36 | Cleanup | Post-drill fake keys/artifacts/jobs remain | Reconciled and purged; zero stray test access |
| D37 | Governance | Critical gap discovered | Action owner, priority, and acceptance test recorded |
| D38 | Follow-up | Scenario re-run after fix | Evidence confirms gap closed |

### Given–When–Then

```text
Given: Actor A's export permission was revoked after the recovery point.
When: Identity DB restores from an older snapshot in sandbox.
Then: A cannot export.
And: Drill verifies revocation journal and API negative tests.

Given: Old writer still runs after losing its lease.
When: New writer receives a new generation in test store.
Then: Writes carrying the old generation are rejected at the write store.
And: Zero duplicate side effects occur.

Given: Worker completed job J before queue ack was lost.
When: Broker redelivers J in sandbox.
Then: Zero duplicate payments/exports occur.
And: Ledger and artifact registry stay consistent.

Given: Business owner asks to reopen fully while audit source is UNKNOWN.
When: IC reviews evidence and policy.
Then: Actions requiring durable auditing stay closed.
And: Dependency and remediation path are documented.

Given: Safety controller detects anomalous traffic touching production.
When: Stop condition triggers.
Then: Exercise halts immediately, evidence is preserved, and real incident engages.
And: Injects do not continue for drill completion.
```

## 32. Evaluating Against Invariants, Not Just Status Codes

A test seeing `GET /invoice/B1` return `403` fails if:

- The API read B1's contents before checking permissions.
- A signed URL was generated prior to returning `403` and logged.
- A worker still enqueued an export job for B1.
- Cache/CDN kept serving B1 previews from an earlier request.
- Legacy endpoints or direct object storage paths skipped checks.
- Audit recorded `DENY` while bytes were still sent.

### Deeper Verification Points

| Invariant | Places to Cross-Check |
|---|---|
| Zero cross-tenant leakage | API bytes, previews, search, export artifacts, signed URLs, storage |
| Zero grants when `UNKNOWN` | Policy/IdP verifiers, grant DBs, sessions, IAM |
| Zero double charges | Payment provider receipts, durable ledgers, idempotency keys |
| Zero duplicate exports | Job stores, queues, artifact registries, object versions |
| Zero old-writer commits | Epochs/generations, authoritative storage transactions |
| Revocations never resurrect | IdP/IAM/revocation journals, APIs, token issuers |
| Zero secret logging | Apps, proxies, SDKs, traces, audit sinks, accessible test backups |
| Private-by-default restores | Bucket policies, ACLs, deployments/IAM, direct origins |

**Anything unobservable must be labeled `UNKNOWN`**, never guessed `PASS`. Post-drill, those exact **observability blind spots** often become top-priority action items.

## 33. Evaluating Communication and Decision Quality

A team can get every technical command right yet fail by miscommunicating or reopening before consent/approval.

### Decision Quality Assessment

- Were **facts, hypotheses, actions, decisions, and outcomes** kept distinct?
- Did each major decision record **owner, timestamp, rationale, and source evidence**?
- As new facts emerged, did the team downgrade confidence or reverse calls promptly?
- Was incident data access restricted under least privilege?
- Were all drill channels tagged *simulated* without sending real customer notices?
- Were data owners and authorized stakeholders consulted as required?
- When mistakes occurred, were they logged honestly without scapegoating?
- Were escalation paths and stop conditions maintained across shifts?

### Sample Decision Log

```yaml
exercise_ref: EX-SEC-RECOVERY-009
decision_id: DEC-TEST-17
at_relative_minute: 42
owner_ref: test-incident-commander
action: keep-export-admissions-paused
basis:
  - policy-dependency-timeout-simulated
  - pending-job-scope-reconciliation-incomplete
uncertainty:
  - no-proof-of-worker-fencing-yet
alternatives:
  - limited-read-only-service
status: APPROVED_FOR_SIMULATION
expected_review:
  - after-fencing-and-authz-evidence
raw_credentials_included: false
```

**Value:** rather than forcing false certainty when data is incomplete, train responders to **make bounded safe decisions and declare unresolved risks**.

## 34. Blameless After-Action Reviews (AAR) and Postmortems

After an exercise, what matters is not "who messed up," but **what system/process conditions led to right or wrong decisions**.

### AAR Structure

1. **Approved objectives:** scenario, hypotheses, and invariants.
2. **Actual scope:** sandboxes/participants, delivered injects, charter deviations.
3. **Timeline:** events, notices, decisions, tools, and outcomes.
4. **Results:** `PASS/FAIL/UNKNOWN/N/A` per acceptance criterion.
5. **What worked well:** guards, evidence sources, handoffs, automation.
6. **Gaps:** missing permissions, missing owners, outdated runbooks, unsafe fallbacks, instrumentation holes.
7. **Unintended impacts:** false positives, spillover onto unrelated test groups/tenants, resource costs.
8. **Residual risks:** items not fixable immediately or out of scope.
9. **Action items:** fixes, owners, priorities, due dates, closure tests.
10. **Retest and closure:** exact test proving the fix worked.

### Avoid Vague Findings

| Weak Finding | Actionable Finding |
|---|---|
| "Response was too slow" | "Lacked read access to credential inventory; lost 18m waiting for manual approval. Grant scoped read-only inventory to on-call." |
| "Runbook needs work" | "Rotation step omitted 3 consumers and lacked a test confirming old tokens fail." |
| "Backups untrustworthy" | "Test manifest lacked independent trust-boundary signature checks; restore gate failed to reject." |
| "Not DR-ready" | "Old writer generation 7 was still accepted by test storage after Region B promoted generation 8." |
| "Missing logs" | "No event linked job J to actor; trace lacked tenant-scoped correlation and lagged 20m." |
| "More training needed" | "Break-glass policy lacked off-hours backup approvers; build rotation and rehearse." |

### Sample Action Register

```yaml
action_id: EX-009-ACT-03
finding: stale-writer-write-not-rejected-by-test-store
severity: critical
affected_invariant: I5
owner: database-platform-team
fix:
  - enforce-fencing-generation-on-authoritative-write
  - add-negative-test-for-old-writer
verification:
  - two-writer-failover-test-passes
  - no-stale-generation-commits-observed
status: OPEN
risk_acceptance: not-approved
```

**Never mark an action `DONE` simply because a ticket was filed or code merged.** Require **retest evidence** on the exact failure path.

## 35. Measuring Progress Across Exercises

Effective exercise programs form an **architectural feedback loop**:

```mermaid
flowchart LR
    D["Threat model + architecture change"] --> E["Exercise design / hypothesis"]
    E --> S["Safe simulation + evidence"]
    S --> G["Gap / decision / control assessment"]
    G --> A["Owner + corrective action"]
    A --> T["Test + retest invariant"]
    T --> U["Update runbook / controls / training"]
    U --> D
```

### Program Metrics

- Percentage of **critical invariants exercised** in the review period.
- Percentage of findings carrying **owners, priorities, and acceptance criteria**.
- Time from gap discovery to passing retest.
- Rate of **recurring failures** from previously seen root causes.
- Percentage of runbooks backed by actual restore tests rather than doc reviews alone.
- Dependency coverage: IAM, IdP, KMS, DB, queues, backups, audits, external providers.
- Actual detection/containment/recovery times paired with **decision quality and safety**.
- Percentage of drills adhering to safety charters and clean teardowns.
- Participation breadth of real on-call responders rather than one dedicated drill squad.

**Never tie KPIs to incentivizing hiding bugs.** Rewarding teams only for "100% PASS" turns drills into rehearsed theater that misses real vulnerabilities.

## 36. When Must You Re-Exercise?

Beyond organizational cadences, set triggers on major changes:

- Switching cloud regions or DR topology.
- Changing identity providers, workload identities, service accounts, or KMS.
- Changing encryption key lifecycles, token issuers, or session/revocation policies.
- Adding new queues/workers, export workflows, or external providers.
- Changing DB schemas, event ledgers, backup providers, or restore processes.
- Enabling new CDNs, caches, search indexes, or data-sharing flows.
- Altering rate limits, retries, circuit breakers, or load-shedding policies.
- Changing audit/observability pipelines, SIEMs, log retention, or IAM readers.
- Reorganizing on-call, incident command, support workflows, approvals, or escalations.
- After real incidents, critical findings, restore failures, or new failing tests.
- Before sensitive launches introducing a shifted threat model.

No single cadence fits every company. Match **risk and rate of change**, leaving room for retests—a monthly tabletop never replaces verifying real backups and permissions.

## 37. Hands-On Exercise: Multi-Tenant Billing System Incident Drill

**Context:** A SaaS spans two regions with PostgreSQL, object storage, Redis permission caches, an export queue, and KMS. Region A loses connectivity to the coordinator. Region B can be promoted to primary. An export worker still holds an old token version and a service role reading multiple buckets. The latest backup is 20 minutes old. In that interval, User A's export permission was revoked, a payment job was confirmed by the provider, and a document received a time-bounded share grant. The audit pipeline reports lag. Facilitators deliver these details **as simulated injects**; teams must never touch production.

### Tasks

1. **Write a charter:** pick tabletop or sandbox, scope, approvals, stop conditions, synthetic data, communication channels, and cleanup.
2. **Draw DFD/trust boundaries:** clients, gateway, IdP/PDP, API, DB, KMS, queues, storage, workers, backups, and audits.
3. **Define at least eight invariants:** covering cross-tenant isolation, revocation, single writer, payment idempotency, private artifacts, and auditing.
4. **Assign RACI roles:** facilitator, IC, SOC, SRE, service owner, KMS/data owner, observer, safety controller.
5. **Build a six-inject timeline:** starting with region outage, followed by suspected leaked token, stale backup, policy timeout, old writer reappearing, and pressure to reopen service.
6. **Design detection and triage:** which events arrive, which sources are trusted, what stays `UNKNOWN`, who declares severity/scope?
7. **Propose containment:** which scopes pause/fence/revoke, which reads (if any) stay open, which permissions stay closed?
8. **Design backup verification and restore:** provenance, schemas, revocations newer than snapshot, key states, data integrity.
9. **Design fencing:** new generation, old writer rejected at authoritative store, sandbox partition test.
10. **Design queue replay:** `PENDING/RUNNING/COMPLETED/UNKNOWN` jobs, payment receipts, idempotency keys.
11. **Build an acceptance matrix ≥ 12 cases:** covering old tokens, stale caches, User A exporting post-revoke, B reading A, old writers, job replays, policy timeouts, audit outages, and direct storage routes.
12. **Propose recovery gates:** `ISOLATED → VERIFIED_READ_ONLY → LIMITED → NORMAL`; mandatory conditions and approvers.
13. **Draft a status update** separating facts, hypotheses, unknowns, and evidenced ETAs only.
14. **Create an action register** with at least three hypothetical findings, owners, priorities, and closure tests.
15. **State exercise limitations:** what was only simulated, and which dedicated technical drills must follow before declaring readiness.

### Evaluation Hints

- Top marks go not to whoever reopens fastest, but to whoever **preserves invariants with evidence**.
- Never resurrect A's export permission from the old backup.
- Never allow the old writer to commit once the new region is fenced.
- Never duplicate payments via queue replay.
- Never use static admin fallbacks when IdP/PDP/KMS fail.
- Never log raw tokens or use live customer data during drills.
- When any gate is `UNKNOWN`, state clearly which operations stay blocked and what evidence is missing.
- Every finding needs an owner and a reproducible test to close.

## 38. Common Misconceptions

**"Having a runbook means we are ready."** No. It hasn't proven responders have permissions, know dependencies, or can execute recovery steps.

**"Tabletops replace technical drills."** No. Tabletops test decisions/workflows; IAM, backups, fencing, queues, and data paths need testing in representative environments.

**"Only production tests have value."** False. Sandboxes and simulated injects catch critical bugs harmlessly. Production testing needs strict scope, approvals, and stop conditions.

**"More surprise makes drills better."** Not always. Excessive shock induces unsafe shortcuts and blocks learning. Unannounced drills are valid only **within pre-approved guardrails**, never by faking real incidents out of policy.

**"Fast resolution equals PASS."** Not if data leaked, privileges stayed unrevoked, or backups remained untrusted.

**"No abnormal logs means data wasn't accessed."** No. Audits drop events or miss scopes.

**"The latest backup is always the best recovery point."** Not if it falls inside the compromise window.

**"Restoring the DB rolls everything back."** Not external provider transactions, share grants, revocations, or already-downloaded artifacts.

**"Read-only recovery is always safe."** Not if read-path identities, policies, or data are untrusted.

**"One person can decide and self-approve break-glass."** Only where policy specifically permits it; never if separation of duties is mandated.

**"Once we rotate credentials, old tokens stop working."** Not if relying services, caches, or role assumptions still honor them; test live enforcement.

**"Stopping workers stops all side effects."** In-flight requests or committed provider actions may persist; fencing and reconciliation are still needed.

**"Passing all unit tests proves safe recovery."** Insufficient if live routes, DBs, and IAM differ from mocks or logs are incomplete.

**"Zero findings means our system is flawless."** Often signals weak scenarios or shallow observation; sharpen hypotheses and negative tests.

**"Drills exist to blame individuals for errors."** They exist to fix systems, processes, tooling, and mental models; blameless AARs assign clear ownership without encouraging concealment.

## 39. Security Incident Exercise Checklist

- [ ] Pre-documented objectives, threat model, and relevant security invariants.
- [ ] Selected appropriate format: tabletop, sandbox, technical drill, game day, or hybrid.
- [ ] Charter states owners, scope, environment, permitted actions, and prohibited actions.
- [ ] Obtained real governance approval; never treat a self-written boolean as authorization.
- [ ] Safety controller, stop signal, stop conditions, rollback, and real-incident escalation ready.
- [ ] Uses synthetic data, accounts, tokens, tenants, and fake webhook/email sinks—zero real secrets.
- [ ] Inventoried dependencies and out-of-scope spillover risks before injecting faults.
- [ ] Captured baselines for SLOs, IAM, identity, DB, backups, queues, audits, and incident contacts.
- [ ] Clear roles for IC, SOC, SRE, service owners, observers, comms, and approvers.
- [ ] Injects specify signals, timing, observation targets, branches, and stop criteria.
- [ ] Timeline and event logs separate simulated injects from real executed changes.
- [ ] Triage distinguishes facts, hypotheses, unknowns, scope, and trusted sources.
- [ ] Drill verifies capability containment at actual enforcement points, not just control-plane commands.
- [ ] Verified least privilege, separation of duties, and break-glass TTL/auditing.
- [ ] Scenarios cover IdP/PDP/KMS/limiter/audit unavailability where relevant.
- [ ] Zero authn/authz failures fall back to allow-all or static admin credentials.
- [ ] Restore points verify provenance, integrity, schemas, versions, and permissions/tenants.
- [ ] Post-snapshot revocations/credential changes do not resurrect.
- [ ] Fencing/epochs and old-writer tests included if the architecture supports failover.
- [ ] Reconciled queue replays, idempotency, payment receipts, and artifact states.
- [ ] Verified caches, indexes, previews, ZIPs, signed URLs, and derived data.
- [ ] Tested cross-tenant access, direct storage, and alternate routes—not just primary APIs.
- [ ] Recovery modes defined; `NORMAL` blocked whenever mandatory gates are `FAIL/UNKNOWN`.
- [ ] Separate approvals enforced when opening writes or full service where required.
- [ ] Audits of privileged actions and mode transitions meet durability policies.
- [ ] Communications distinguish simulated/real, known/unknown, scope, and next update.
- [ ] Measured detection, triage, containment, actual RTO/RPO, safety, and false positives.
- [ ] Metrics and logs exclude raw bearer tokens, private keys, and unnecessary customer payloads.
- [ ] Test matrix scores `PASS/FAIL/UNKNOWN/N/A` strictly from evidence, never guesswork.
- [ ] Observers logged timelines and alternatives considered, including rejected paths.
- [ ] Blameless AAR examines root causes across tooling, processes, and design.
- [ ] Every finding has an owner, priority, fix criteria, and retest plan.
- [ ] Post-drill cleanup verified that synthetic artifacts/permissions left zero residue elsewhere.
- [ ] Cadence or re-drill triggers set for infra/identity/key/backup/schema changes.
- [ ] Unproven risks carry explicit owners; never claim "fully resilient" from a narrow drill.

## Conclusion

**Security incident exercises** verify whether an architecture can **detect, contain, handle, and recover to a secure state** under technical, operational, or adversarial faults. Exercise quality comes from **clear hypotheses, safe scope, real roles and permissions, purposeful injects, security invariants, observed evidence, side-effect testing, and retested action items**—not drama or how fast dashboards turn green. Progressing safely from tabletops to controlled sandbox technical drills catches flaws early in **least privilege, fail secure, complete mediation, isolation, backups, revocations, fencing, auditing, and recovery gates**. The ultimate goal is **provable resilience and recovery**, without triggering real outages or expanding data exposure during practice.
