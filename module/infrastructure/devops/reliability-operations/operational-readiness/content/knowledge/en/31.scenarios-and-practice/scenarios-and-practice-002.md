# Tailoring Criteria for Legacy Applications Lacking Documentation and Tests

A legacy application may process critical transactions every day yet have almost no architecture documentation, automated tests, or standardized release procedures. Those who understood the system may have left the team; deployments may rely on manual scripts; batch jobs may run outside release schedules; database schemas may have evolved over years; and only a few generic dashboards may exist. When preparing to move the application to a new production environment, hand it over to another operations team, or execute a major change, standard readiness checklists may demand evidence the system has never produced.

In this situation, tailoring criteria does not mean lowering safety standards to hit a go-live date. It means shifting from formal paperwork demands to provable operational outcomes: knowing scope and owners, understanding critical business flows, detecting failures, limiting blast radius, protecting data, recovering within agreed limits, and ensuring people have sufficient permissions to handle incidents. When standard evidence cannot be obtained immediately, the team must determine what alternative evidence is sufficiently reliable, which compensating controls are active, and what risks must be accepted by an authorized party.

In the DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS module, the Operational Readiness Review (ORR) evaluates whether a service can enter production and be handed over safely based on ownership, SLIs/SLOs, capacity, alerting, runbooks, incident response, and continuity. For legacy applications lacking documentation and tests, the ORR must clarify what is known, what is only assumed, what cannot yet be verified, and what minimum evidence is mandatory before deployment. The goal is an evidence-backed, bounded, and reviewable decision.

## 1. Scenario and Decisions Required

### 1.1. Application Context

Suppose an internal order management system has run for many years:

- The application is a monolith deployed across two virtual machines.
- Source code is in a repository, but component and dependency diagrams are missing.
- Some production configurations live in files on the servers.
- The database has many historical tables, some with columns lacking clear owners.
- Automated tests cover only a few helpers; the order placement flow has no end-to-end tests.
- An order synchronization batch job runs via the OS scheduler.
- Dashboards show only CPU, memory, and request counts; no business SLIs exist.
- Runbooks list a few restart commands without describing conditions, impact, or rollback.
- The previous operator knows how to handle issues, but there is no backup owner.

The team needs to migrate the service to new infrastructure and bring Operations on-call. The go-live plan requires artifacts, configuration, data, access, alerts, runbooks, and recovery evidence.

### 1.2. Why a Standard Checklist Is Insufficient

A checklist might demand architecture diagrams, integration tests, load tests, restore tests, access reviews, and incident exercises. The current application lacks some inputs needed to execute these immediately. Simply marking these items Not Applicable or accepting verbal assurances gives the ORR no basis to conclude readiness.

Conversely, demanding a complete application rewrite and full test suite before changing infrastructure may be infeasible and does not automatically reduce risk during the transition. Scope must be broken down by criticality, producing sufficiently strong evidence for each claim.

### 1.3. Decisions That Must Be Answered

1. What does the application actually do, and which business flows must not break?
2. Which components, data, schedulers, and dependencies can affect go-live?
3. Which behaviors have been verified, and which are merely inferred?
4. Can safe release be proven using smoke tests, characterization tests, or controlled manual tests?
5. Can failures be detected and rollouts halted before impact spreads?
6. Can restore or rollback succeed under realistic conditions?
7. Does the receiving team have the access, tools, and runbooks to handle incidents?
8. Are remaining gaps within risk appetite and accepted by the proper authority?

## 2. Principles for Tailoring Criteria

Readiness criteria should match the risk level, yet core safety outcomes must still be proven.

### 2.1. Tailor the Proof Method, Not Control Objectives

For example:

| Standard requirement | Legacy application challenge | Alternative evidence to consider |
|---|---|---|
| Maintained architecture diagram | No current diagram exists | Build a minimum dependency map from configs, network flows, processes, and owner confirmation |
| Automated end-to-end suite | No test harness | Characterization tests for critical journeys, synthetic transactions, and witnessed manual tests |
| Load test matching production profile | No equivalent environment | Measure production baseline, check component capacity, and run bounded tests in a representative environment |
| Rehearsed runbooks | Runbook has only restart commands | Reverse walkthrough, read-only operations, controlled game days, and recorded results |
| Recent restore test | Never fully restored | Execute an isolated restore rehearsal, verify data, and measure RTO/RPO before accepting risk |
| Access review | Permissions granted manually via legacy groups | Export current permissions, reconcile roles, run positive/negative tests, and confirm with owners |

Alternative evidence must support the same claim. For instance, a dashboard screenshot does not replace a restore test if the claim is that data is recoverable.

### 2.2. Do Not Relax Mandatory Requirements

Do not bypass or waive via routine decision:

- Mandatory legal, contractual, or regulatory controls.
- High-impact safety or data protection controls.
- Clear identification of accountable owners and authority.
- Protection of secrets, credentials, and production access.
- Ability to halt or contain impact when failures are detected.
- Recovery mechanisms for critical data per committed requirements.

If a mandatory condition cannot be proven, the result is a blocker or must follow a formal exception process if policy permits. Do not rename a blocker to "technical debt" to pass a gate.

### 2.3. Distinguish Missing Documentation from Missing Controls

Lack of documentation does not necessarily mean lack of controls. Permissions may be managed through IAM despite lacking an access matrix; backups may run automatically despite lacking a runbook. However, if the source and effectiveness cannot be verified, the organization lacks sufficient evidence to rely on that control.

Conversely, having documentation does not prove a control works. An untested runbook, a diagram out of sync with production, or an unenforced policy is merely a description.

### 2.4. Separate Current Baseline from Future Targets

Explicitly record:

- **Current state:** what is running and has been observed.
- **Target state:** the desired state after improvements.
- **Go-live minimum:** minimum conditions required for the current deployment.
- **Follow-up action:** items to complete post-go-live, if accepted.

Do not record planned features or scheduled tests as if they already exist.

## 3. First Step: Discovering the Application and Shrinking Unknowns

Before setting test criteria, understand how the system actually operates. Discovery can draw from repositories, deployments, processes, networks, databases, logs, schedulers, and business subject-matter experts.

### 3.1. Build a Component Inventory

Record:

- Application processes, services, workers, and runtime versions.
- Hosts/VMs/containers, operating systems, and deployment units.
- Databases, schemas, key tables, and database accounts.
- Queues, file shares, object storage, and batch inputs/outputs.
- Schedulers, cron jobs, Windows Task Scheduler, or job runners.
- DNS, load balancers, firewalls, certificates, and network routes.
- External APIs, vendors, identity providers, and secrets managers.
- Monitoring, log collectors, backup agents, and deployment tooling.
- Manual scripts, scheduled tasks, and service accounts.

Do not assume every dependency lives in the repository. A job running outside the application may be a mandatory part of a business flow.

### 3.2. Gather Runtime Evidence

Start with read-only operations:

- List running processes, services, and listening ports.
- Inspect deployment manifests and service configurations.
- Check scheduler/job history.
- Read application logs and audit logs across a representative time window.
- Inspect database connections, query history, and schema metadata as authorized.
- Check DNS, network flows, and dependency endpoints.
- Review alert, incident, and change history.

All queries must comply with access policy and avoid collecting secrets or unnecessary personal data. Record timestamps, sources, and observation limits.

### 3.3. Interview Operators and Business Owners

Ask operators:

- What tasks are performed daily, weekly, and monthly?
- Are there steps known by only one person?
- When the application is slow or stops accepting orders, what do they check first?
- Which jobs need manual reruns?
- Which operations must never be repeated?
- When do they have to call DBAs, network engineers, or vendors?

Ask business owners:

- Which flows generate revenue or critical obligations?
- What states can an order be in?
- How much delay is acceptable?
- What are the consequences of lost or duplicated data?
- Which times of day experience peak load or heavy batch activity?

Interviews generate hypotheses and context. Key statements must be verified with logs, configurations, data samples, or exercises.

### 3.4. Build a Minimum Dependency Map

~~~mermaid
flowchart LR
    U[Staff / API callers] --> W[Web / application monolith]
    W --> D[(Order database)]
    W --> Q[Queue or file exchange]
    J[Scheduled sync job] --> D
    J --> V[External partner API]
    W --> I[Identity / secrets]
    W --> O[Logs and monitoring]
    J --> O
~~~

The initial diagram may be incomplete. Tag each dependency as Confirmed, Inferred, or Unknown. Do not present inferred dependencies as verified facts.

### 3.5. Create an Unknown Register

| ID | Unknown | Impact if wrong | Verification method | Owner |
|---|---|---|---|---|
| U-01 | Does the batch job run before the API opens? | Orders sync late or duplicate | Check scheduler and historical logs | Operations |
| U-02 | Do other consumers write to order tables? | Migration breaks hidden consumers | DB metadata, query history, owner interviews | DBA |
| U-03 | Which credential calls the vendor API? | Job fails after cutover | Audit secret references and identities | Integration Owner |
| U-04 | Can the database be restored within RTO? | Data cannot be recovered | Restore rehearsal | DBA |
| U-05 | Is rollback safe after schema changes? | Legacy app becomes incompatible | Migration review and rehearsal | Engineering |

The unknown register separates knowledge gaps from confirmed defects. Prioritize verifying high-impact unknowns first.

## 4. Classifying Risk and Scoping Readiness

Not every legacy function has the same criticality. Classify by user impact, data impact, security, and recoverability.

### 4.1. Categorize Flows by Criticality

Example for an order system:

| Journey | Impact if broken | Priority |
|---|---|---|
| Create order | Cannot accept transactions | Critical |
| Update payment status | Wrong state, possible duplicate recording | Critical |
| Sync orders to partner | Delayed fulfillment or lost orders | High |
| Look up history | Limited support capability | Medium |
| Internal reporting | Can be delayed for a period | Low/Medium |

Specific levels must be confirmed by the Business Owner and Service Owner. Do not infer criticality solely from usage frequency.

### 4.2. Assess Risk Across Dimensions

Evaluate:

- Availability: can users complete the journey?
- Data integrity: can data be lost, duplicated, corrupted, or reordered?
- Security/privacy: could data leak or unauthorized access occur?
- Capacity: will peak load or concurrent batch jobs overload the system?
- Recovery: can restore/rollback complete within RTO/RPO?
- Detectability: will failures be known before users report them?
- Operability: do on-call staff have tools, access, and knowledge to respond?

### 4.3. Matrix for Selecting Verification Depth

| Risk level | Minimum evidence to consider | Implementation approach |
|---|---|---|
| Critical | Journey characterization/acceptance tests, data integrity, backup/restore, access, alert, and rollback evidence | Mandatory gate; witnessed tests with saved results |
| High | Integration/contract tests, dependency health, runbook walkthrough, capacity evidence | Targeted tests and staged rollout |
| Medium | Smoke tests, log/metric review, owner confirmation | Verified within scope of change |
| Low | Config/document review and basic health checks | Reviewed per policy |

This is a reference framework. Use organizational risk policies and service tiers where defined. High-impact failures must not be downgraded just because likelihood is unknown.

### 4.4. Define the Go-Live Minimum

The go-live minimum is the set of conditions that must pass for safe deployment within a specific scope. For legacy applications, methods may differ from greenfield apps, but these outcomes must still be proven:

- Correct artifacts and configurations.
- Known critical business flows and dependencies.
- Minimum functional verification for critical journeys.
- Safe data and migration handling.
- Managed and audited access permissions.
- Failure detection signals and alert recipients.
- Mechanisms to halt rollouts and limit blast radius.
- Recovery paths tested commensurate with criticality.
- Owners and runbooks for incidents.

## 5. Building Functional Evidence Without a Test Suite

Without automated tests, teams can build narrow tests grounded in confirmed behaviors. First learn what the system currently does, then establish which behaviors must be preserved.

### 5.1. Characterization Tests

Characterization tests record current application behavior using observed inputs and outputs. They are useful when specifications are incomplete.

For example:

- Input: a valid order with one item.
- Action: invoke the create-order API.
- Observations: HTTP status, order ID, database state, emitted events.
- Expected behavior: one order created, correct initial status, no duplicate events.

Current behavior is not guaranteed to be business-correct. The Business Owner must confirm expected outcomes; do not freeze historical bugs into acceptance criteria.

### 5.2. Select High-Value Journeys

Prioritize:

1. Creating transactions/orders.
2. Confirming or updating state.
3. Sending/receiving data with critical dependencies.
4. Canceling or reversing transactions where supported.
5. Querying status to support incidents.
6. Running essential batch/jobs.

You do not need tests for every screen before go-live if risk is low and gates are unaffected. However, critical flows require concrete evidence.

### 5.3. Controlled Manual Testing

A manual test can serve as evidence if it includes:

- Test case ID and objective.
- Environment and version.
- Approved test accounts/data.
- Preconditions.
- Clear steps.
- Expected result.
- Actual result.
- Sanitized screenshots/logs/references.
- Executor and witness/reviewer.
- Defects or limitations.

Do not use "tested manually and looked fine" as a result. Record enough detail for another person to repeat it.

### 5.4. Contract Tests for Dependencies

If the application calls vendors or other systems, verify:

- Endpoints and authentication.
- Request/response schemas.
- Error codes and timeouts.
- Rate limits and retry semantics.
- Idempotency and duplicate handling.
- Version compatibility.
- Behavior when a dependency is unavailable.

Build a small test harness strictly for critical contracts rather than waiting to build a large framework before gathering evidence.

### 5.5. Post-Deploy Smoke Tests

Smoke tests verify the application starts and handles basic operations. They should:

- Use test accounts and data that avoid real side effects.
- Check health endpoints and basic dependencies.
- Safely verify a critical journey.
- Include timeouts and stop conditions.
- Store results tied to the release ID.

Smoke tests do not replace regression, load, security, or recovery tests.

## 6. Establishing a Baseline Without SLIs/SLOs

Reliable SLOs cannot be set by picking attractive numbers. For legacy applications, start with user journeys and actual data, then build a bounded baseline.

### 6.1. Select Business SLIs

For example:

| Journey | Measurable SLI | Source |
|---|---|---|
| Order creation | Ratio of valid order creations succeeding | Application logs/transaction records |
| Payment | Ratio of transactions reaching deterministic state on time | Payment records and reconciliation |
| Sync | Ratio of orders sent/acknowledged on time | Job logs, partner responses |
| Lookup | Query success rate and latency | Access logs/APM |

Without direct metrics, start with log queries or controlled synthetic checks. Document measurement limits and calculation methods.

### 6.2. Collect the Baseline

Pick a representative period covering:

- Weekdays and peak hours.
- Batch windows.
- Weekends or special business cycles if applicable.
- Known errors and maintenance events.

Record availability, latency, error rates, throughput, queue age, job duration, and data reconciliation. One week does not represent peak season if workloads are seasonal.

### 6.3. Separate Baseline from SLO

A baseline describes what is observed. An SLO is an owner-approved target. If the baseline shows 98.5% availability, do not automatically set the SLO to 98.5% or 99.9%; examine user needs, service tier, cost, and improvement feasibility.

Initially, an approved temporary operational threshold and error budget policy with a review date may be used. Do not claim formal SLOs exist without owners and measurement definitions.

### 6.4. Actionable Alerting

For each alert, record:

- Signal and firing condition.
- User impact or risk detected.
- Severity and routing.
- Runbook.
- Owner and escalation.
- Expected response.

High CPU alerts alone may not reflect user errors. Combine business SLIs with resource metrics to avoid blind spots and reduce noise.

## 7. Data and Migration Checks for Long-Lived Systems

Legacy databases often hold complex schemas, historical data, and undocumented consumers. This area demands the greatest care during changes.

### 7.1. Identify Data Ownership

Record:

- Database/schema and owner.
- Key tables or aggregates.
- Data classification and retention.
- Applications/jobs that read or write.
- External consumers and reporting dependencies.
- Keys, constraints, triggers, stored procedures, and scheduled maintenance.
- Backup, replication, and restore locations.

If consumers of a table are unknown, do not drop or alter schemas assuming the table is unused.

### 7.2. Pre-Cutover Data Checks

Select checks:

- Row counts by partition or business date.
- Nulls/duplicates and uniqueness.
- Referential integrity.
- Monetary or quantity control totals.
- Invalid transaction states.
- Data freshness and batch completeness.
- Sample reconciliation between source and target systems.

Define tolerances and verifiers. Equal row counts alone do not prove all values are accurate.

### 7.3. Migration Rehearsal

Run rehearsals on a suitable data copy or sanitized dataset:

1. Confirm source snapshot and schema version.
2. Measure duration and resource usage before migration.
3. Run exact versioned scripts.
4. Check locks, errors, and partial completion.
5. Reconcile data against business rules.
6. Check old/new application compatibility during transition.
7. Test stop/resume or recovery semantics.
8. Save output, duration, owner, and findings.

### 7.4. Backups and Restores Cannot Be Replaced by Assurances

For critical data, restore evidence on an isolated target with representative volume is required. Verify:

- Backups cover the right database and point in time.
- Keys/permissions can decrypt them.
- Restore duration fits within RTO.
- Data loss fits within RPO.
- The application can read data post-restore.
- Reconciliation finds no variances outside tolerance.

If a restore test cannot run before go-live, evaluate whether this is a mandatory gate. For critical data, missing recovery capability is typically a blocker; do not accept green backup job logs as proof.

## 8. Tailoring Observability, Runbooks, and Incident Response Criteria

An undocumented application must prioritize signals that help on-call staff detect and isolate faults rapidly.

### 8.1. Observability Minimum

The go-live minimum may include:

- Meaningful health/readiness signals.
- Logs with timestamps, severity, service/version, and correlation IDs where feasible.
- Metrics for traffic, errors, latency, and saturation.
- Business signals for critical journeys.
- Dashboards for on-call use.
- Critical alerts with tested routing and acknowledgement.
- Retention sufficient for investigation windows.

If distributed tracing is absent, start with correlation IDs and structured logs. Document traceability limitations.

### 8.2. Minimum Runbooks

At minimum, runbooks are needed for:

- Service startup or health check failures.
- Elevated error rates or latency.
- Database connection exhaustion.
- Queue/job backlogs or missed jobs.
- External dependency timeouts.
- Data inconsistency or duplicate transactions.
- Rollback/recovery.
- Incident owner and vendor contacts.

Each runbook records triggers, scope, preconditions, commands or actions, expected results, stop conditions, rollback, escalation, and evidence to save.

### 8.3. Replacing Complete Runbooks with Witnessed Walkthroughs

When existing runbooks lack detail:

1. Someone familiar with the system performs a walkthrough.
2. New operators document each step and question.
3. Owners confirm commands and conditions.
4. Test read-only steps or simulate them in a suitable environment.
5. Record timing, errors, and dependencies needing support.
6. Update the runbook.
7. Another person executes it to verify.

Watching a veteran operator perform tasks is not enough. Receiving staff must be able to locate and execute the core steps themselves.

### 8.4. Incident Response

Define:

- Who can declare an incident and designate an Incident Commander.
- Severity levels and escalation criteria.
- Primary/secondary on-call.
- Incident channels and status update templates.
- Service Owner, DBA, network, security, and vendor contacts.
- Procedures to preserve timelines, decisions, and evidence.
- Post-incident review procedures.

Contact lists must be tested via controlled notifications. Do not expose phone numbers or personal data beyond necessary scope.

## 9. Access and Tooling for Legacy Applications

Legacy apps may rely on long-lived service accounts, static passwords, or manually granted admin privileges. Map access before changing teams or infrastructure.

### 9.1. Identity Inventory

Distinguish between:

- Human operators.
- Application service accounts.
- Batch/scheduler identities.
- Database users.
- Deployment identities.
- Vendor integration credentials.
- Break-glass accounts.

Record owner, purpose, resource scope, permissions, secret storage location, rotation date, and revocation method. Never write plaintext credentials into documentation.

### 9.2. Access Assessment

- Which permissions are needed at runtime?
- Which are needed only during deployment or migration?
- Are there admin or wildcard permissions?
- Are there unowned or unused accounts?
- Can they migrate to named/workload identities?
- Are privileged actions audited?
- Is there an emergency access path if primary SSO fails?

If legacy permissions cannot be removed immediately, document risks, add network/resource restrictions, monitor usage, and set a replacement deadline. Do not leave unowned exceptions.

### 9.3. Verify Tooling from the Receiver's Perspective

Operations must confirm they can:

- Access hosts/consoles using individual accounts.
- View dashboards and logs.
- Check service/job status.
- Create incidents/tickets.
- Receive alerts.
- Locate backups and runbooks.
- Request privileged access.

If actions work only under a departing engineer's or handover lead's account, tool access is not ready.

## 10. Release, Rollback, and Blast-Radius Containment

For legacy apps with sparse tests, releases must be more cautious and broken into smaller changes for early observation and stopping.

### 10.1. Choosing a Deployment Strategy

Depending on architecture, consider:

- Blue/green if parallel execution and traffic shifting are supported.
- Canary if users or traffic percentages can be scoped.
- Rolling update if versions are compatible.
- Maintenance window if migrations or state do not support coexistence.
- Dark launch/feature flags if new capabilities can be toggled off.

Do not pick canary simply because it is a popular best practice. Assess first if the app holds local session/state or versions are schema-incompatible.

### 10.2. Defining Stop Conditions

For example:

- Business success rate drops below threshold.
- Error rate or latency breaches guardrails.
- Data reconciliation detects duplicate/missing records.
- Queue age grows continuously.
- Batch job misses its window.
- Dependency timeouts or quotas are breached.
- Health cannot be verified after a set interval.

Thresholds must come from baselines and risk decisions, not arbitrary guesses on deployment day.

### 10.3. Rollback Is Not Always Deploying the Old Version

If a database migration altered schemas or data, rolling back the app may be unsafe. The plan must state:

- Which changes are reversible.
- Which changes are roll-forward only.
- Whether snapshots/backups exist before hard-to-reverse steps.
- Whether old versions can remain compatible.
- Whether jobs or queues must pause before rollback.
- How to reconcile transactions created during rollout.
- Who decides rollback and who executes it.

### 10.4. Limiting Blast Radius

Limit by:

- A single region or node pool.
- A tenant group or internal users.
- A percentage of traffic.
- A small batch.
- A specific transaction type.
- An integration flag.

After each step, verify SLIs, data consistency, and dependencies. Expand only when acceptance criteria pass.

## 11. Alternative Evidence and Compensating Controls

When standard evidence cannot be supplied, clearly explain which claims are supported by alternative methods and what remains unproven.

### 11.1. Examples of Alternative Evidence

| Gap | Usable alternative evidence | Limitations to record |
|---|---|---|
| No architecture doc | Dependency discovery, network flows, process inventory, and owner walkthrough | Rarely used dependencies may still be undiscovered |
| No automated E2E | Characterization tests, manual witnessed tests, synthetic journeys | Hard to cover broad input combinations and regressions |
| No performance test | Production baseline, capacity model, and bounded load test | Does not prove load beyond test envelope |
| No rehearsed runbooks | Reverse walkthrough, read-only exercise, and tabletop | Not all recovery actions proven end to end |
| No access matrix | IAM export, role review, and positive/negative tests | Snapshots can go stale quickly |
| No restore history | Restore rehearsal on isolated target | Only proves tested scope, volume, and point in time |
| No recent vendor assurance | Contracts, vendor statements, incident history, and integration-specific tests | Not equivalent to an independent assurance report |

### 11.2. Compensating Controls

Compensating controls may include:

- Limiting traffic or features.
- Increasing monitoring and on-call staffing during support windows.
- Manual approval for high-risk actions.
- Read-only mode when dependencies destabilize.
- Feature flags to disable specific flows.
- Small batches and checkpoints.
- Backups/snapshots before hard-to-reverse actions.
- Network restrictions or temporary access reviews.
- Secondary contacts and escalation paths.

Compensating controls must have an owner, measurement method, duration, and test evidence. "Close monitoring by staff" is not a concrete control without naming who, when, which signals, and what actions.

### 11.3. When Alternative Evidence Is Insufficient

Do not use alternative evidence if it fails to support a critical claim. Examples:

- Backup logs do not prove restore.
- An operator saying "we rolled back once before" does not prove rollback with the current schema.
- Logging in successfully does not prove least privilege.
- Green CPU dashboards do not prove business transactions succeed.
- Vendor SLAs do not prove your integration has a fallback.

When no reliable method exists, mark it unproven and treat it as a blocker or residual risk under proper authority.

## 12. Practical Example: Go-Live Preparation for an Order Management App

### 12.1. Initial Findings

The discovery team finds:

- A monolith with two instances.
- A database shared by the API and a batch job.
- The batch job runs every 15 minutes and sometimes takes 20 minutes.
- No alert exists when the job fails to run.
- A deploy script copies config files onto servers.
- No tests exist for order creation or cancellation.
- Automated backups log success, but there is no recent restore evidence.

### 12.2. Prioritization

| Finding | Risk | Remediation priority |
|---|---|---|
| Unknown if batch runs overlap | Duplicate or desynchronized orders | Critical |
| No restore evidence | Data recoverability unknown | Critical |
| Config copied manually | Wrong endpoint/secret or drift | High |
| No job failure alert | Slow detection | High |
| No tests for reporting UI | Reporting bugs have low transaction impact | Medium |

### 12.3. Tailored Go-Live Criteria

| Gate | Criteria for this migration | Evidence |
|---|---|---|
| Artifact | Identify immutable build/package, source, and checksum | Build record, digest/checksum |
| Config | Production config versioned, diffs reviewed, no plaintext secrets | Config export and review |
| Order journey | Create, update, and cancel order pass acceptance tests | Manual witnessed tests and DB reconciliation |
| Batch | No overlapping runs; detection for missed/overrun jobs | Job history, lock/checkpoint test, and alert test |
| Data recovery | Restore meets approved RTO/RPO | Restore rehearsal and reconciliation |
| Access | Operations has read/triage access; privileged actions require approval | Access matrix and positive/negative tests |
| Monitoring | Minimum business SLIs and pages route to on-call | Dashboards, synthetics, and paging evidence |
| Rollback | Appropriate app rollback and data recovery plan | Rehearsal, compatibility review |
| Ownership | Service Owner, Operations Lead, DBA, and backup contacts assigned | Owners/RACI and handover sign-off |

These criteria are tailored to the system while still protecting essential outcomes. If the restore test fails or the batch job risks duplicate transactions without containment, do not go live simply because other items passed.

### 12.4. Phased Plan

1. **Discovery:** build inventory, dependency map, and unknown register.
2. **Baseline:** measure traffic, job duration, error rates, and business success.
3. **Safety controls:** version configs, restrict access, and add critical alerts.
4. **Characterization:** test order create/update/cancel journeys.
5. **Recovery:** rehearse restores and validate migration/rollback.
6. **Handover:** reverse walkthroughs, access tests, and runbooks.
7. **Canary/cutover:** shift small scope, monitor stop conditions.
8. **Stabilization:** heighten monitoring, resolve findings, and review readiness.

## 13. Decision Record Template for Tailored Criteria

Every exception or alternative criterion must be documented clearly so reviewers understand why it was accepted.

~~~yaml
readiness_exception:
  id: ORR-LEGACY-EX-004
  service: order-management
  claim: "Critical order journeys are safe for the planned migration"
  standard_evidence:
    - "Automated end-to-end regression suite"
  constraint:
    - "Legacy application has no maintained E2E test harness"
  alternative_evidence:
    - "Witnessed characterization tests for create/update/cancel order"
    - "Database reconciliation against expected business outcomes"
    - "Canary synthetic transaction during cutover"
  limitations:
    - "Does not cover every historical data combination"
  compensating_controls:
    - "Limit initial traffic to approved cohort"
    - "Monitor order success and duplicate rate"
    - "Keep previous application version available"
  owner: "service-owner"
  approver: "approved-authority-from-policy"
  expiry: "REPLACE_WITH_APPROVED_DATE"
  reassessment_triggers:
    - "Schema or order workflow changes"
    - "Data reconciliation mismatch"
    - "Canary stop condition breached"
  status: "pending-approval"
~~~

This is a structural template, not an approved exception. Owners and approvers must be real people per governance; do not copy placeholders into production packages.

### 13.1. Decision Record Contents

The decision record should answer:

- Which standard criterion cannot be met and why?
- Which claim or control needs proof?
- What is the alternative evidence and what are its limitations?
- Which compensating controls reduce impact?
- What residual risk remains?
- Who is responsible for tracking?
- Who holds authority to accept?
- What are the expiry and reassessment triggers?
- What conditions require halting go-live?

### 13.2. Do Not Let Exceptions Become Permanent

Exceptions must have an expiry or review date. If the application will remain in long-term operation, establish a roadmap to close gaps such as building automated tests for critical journeys, completing runbooks, replacing static credentials, or standardizing deployments.

## 14. Deciding GO, CONDITIONAL GO, or NO-GO

Decisions must rely on gates, evidence, and risk authority rather than checkbox counts.

### 14.1. GO

Choose GO when:

- Mandatory gates pass.
- Evidence is reliable and matches scope.
- Owners, access, monitoring, and recovery are ready.
- No blockers exceed risk appetite.
- The receiving team has confirmed operational capability.

### 14.2. CONDITIONAL GO

Consider only when policy permits and:

- Gaps do not violate mandatory controls.
- Deployment scope is explicitly bounded.
- Verified compensating controls exist.
- Risk authority accepts in writing.
- Owners, deadlines, expiry, and reassessment triggers exist.
- Stop/rollback conditions are clear.

Conditional GO is not a way to legitimize a system that cannot protect data or respond to incidents.

### 14.3. NO-GO

NO-GO when:

- Exact artifacts or configs to deploy are unknown.
- There is no owner or incident responder with authority.
- Production access or secrets cannot be controlled.
- Serious data loss risk exists without recovery evidence.
- Critical failures cannot be detected or contained.
- Migration could corrupt data without a recovery path.
- Mandatory controls or regulatory requirements are unmet.
- Risk exceeds appetite or lacks authorized acceptance.

### 14.4. Decision Table

| Condition | GO | Conditional GO | NO-GO |
|---|---|---|---|
| Artifact/config identity | Correct and verifiable | Not applicable for identity changes | Unknown or incorrect |
| Critical journeys | Passing evidence | Approved limits and compensating controls | Unproven or failing |
| Data/recovery | Restore and integrity pass | Only if policy permits and risk is acceptable | Uncontrolled data loss risk |
| Access/security | Least privilege and audit pass | Narrow exception with expiry and authority | Uncontrolled credentials/permissions |
| Monitoring/incident | Detection and on-call work | Limited coverage with compensating plan | Unable to detect/respond to critical failures |
| Ownership | Clear and confirmed by receiving team | Conditional support window | No owner/authority |

## 15. Practice Exercises for Review Teams

### Exercise 1 — Classifying Unknowns

A legacy application has three scripts running on a server. Nobody is sure which script generates the partner export file.

Requirements:

1. List unknowns to verify.
2. Choose read-only evidence sources.
3. Determine business impact if the script fails to run or runs twice.
4. Assign an owner and verification method.

Passing criteria: distinguishes facts, inferences, and unknowns; does not run scripts in production just to "see what happens."

### Exercise 2 — Selecting Alternative Evidence

The application has no automated E2E tests, yet the payment flow is critical.

Requirements:

1. Write the claim requiring proof.
2. Select characterization/manual witnessed tests.
3. Define test data and side effects to avoid.
4. Choose reconciliation evidence.
5. Record method limitations.

Passing criteria: evidence directly supports transaction claims; UI screenshots are not used as sole proof.

### Exercise 3 — Backup Decision

Nightly backup jobs succeed, but no restore test has run in a year. The database doubled in size and the KMS key recently changed.

Requirements:

1. Identify invalidated assumptions.
2. Define restore scope and RTO/RPO.
3. Build a rehearsal plan.
4. Define PASS/FAIL criteria.
5. Propose a decision if restore fails.

Passing criteria: does not treat backup success as restore proof; includes decryption, integrity, and application-level validation.

### Exercise 4 — Evaluating Conditional GO

Business metric alerts are incomplete, though synthetic checks and manual on-call watch are planned for week one.

Requirements:

1. Identify unsupported claims.
2. Evaluate whether synthetic/manual watch provides sufficient coverage.
3. Set traffic limits and stop conditions.
4. Assign on-call staff, schedule, and escalation.
5. Record authority, expiry, and triggers for the exception.

Passing criteria: compensating conditions are measurable, have assigned executors, and do not replace mandatory gates.

## 16. Common Mistakes When Tailoring Criteria

- **Lowering all criteria because the app is legacy:** defeats readiness. Tailor proof methods to claims and risks.
- **Marking hard items Not Applicable:** creates unmanaged gaps. Use Blocked, Gap, or Exception accurately.
- **Using verbal assurances as sole evidence:** cannot be reproduced or reviewed. Collect records, tests, and owner confirmations.
- **Assuming current behavior is correct:** may freeze business bugs. Have the Business Owner confirm expected outcomes.
- **Testing too broadly without prioritization:** wastes time while missing critical journeys. Start from impact and dependencies.
- **Testing only happy paths:** misses duplicates, timeouts, retries, and partial failures. Add negative/failure cases for critical flows.
- **Ignoring batch jobs outside the app:** can miss vital dependencies. Inventory schedulers, scripts, and service accounts.
- **Treating backup jobs as recovery proof:** restore functionality remains unknown. Run a restore rehearsal.
- **Granting admin rights to compensate for poor understanding:** expands blast radius. Define tasks and minimal roles.
- **Lacking stop conditions:** faults spread before the team reacts. Set stop thresholds and authority.
- **Accepting risk without expiry:** exceptions become permanent defaults. Set review dates and triggers.
- **No plan to reduce technical debt:** gaps persist after go-live. Attach actions, owners, and milestones.

## 17. Evidence Required in the ORR

For legacy applications lacking docs and tests, the ORR must focus on argument quality and alternative evidence.

| Item | Evidence | Review question |
|---|---|---|
| Service scope | Service overview, business journeys, owners | Are exact scope and criticality known? |
| Discovery | Inventory, runtime observations, unknown register | How were hidden dependencies and jobs searched for? |
| Architecture | Dependency map with confirmed/inferred/unknown tags | Does the receiver understand failure paths and limits? |
| Functional behavior | Characterization/manual/contract/synthetic tests | Do critical journeys have owner-confirmed expected results? |
| Data | Schema inventory, migration rehearsal, reconciliation | Can integrity and compatibility be proven? |
| Recovery | Restore tests, backup evidence, RTO/RPO | Can data recover within limits? |
| Capacity | Baseline, workload profile, quotas, and tests | Are current limits and blast radius known? |
| Access | Identity inventory, role review, positive/negative tests | Is production access controlled and audited? |
| Observability | Business SLIs, dashboards, alert delivery tests | Will user-impacting faults be detected? |
| Runbooks | Walkthrough/reverse-shadowing and exercise results | Can the receiving team operate safely? |
| Rollout safety | Canary plan, stop conditions, rollback/recovery | Can rollout stop before faults spread? |
| Exceptions | Decision records, authority, guardrails, expiry | Are gaps accepted under proper authority? |
| Handover | RACI, access/tool verification, sign-off | Can operations genuinely take over? |
| Improvement plan | Action register, owners, due dates, milestones | Is there a path to resolve debt and gaps? |

### Readiness Checklist for Legacy Applications

- [ ] Service scope, business owner, and critical journeys confirmed.
- [ ] Inventory covers processes, schedulers, scripts, databases, and external dependencies.
- [ ] Facts, inferences, and unknowns are distinguished.
- [ ] Dependency map has owners and failure modes.
- [ ] Artifacts and production configs are identified/versioned.
- [ ] Critical journeys have appropriate characterization or test evidence.
- [ ] Expected business outcomes confirmed by Business Owner.
- [ ] Migrations have rehearsals, compatibility checks, and reconciliation.
- [ ] Backup/restore evidence meets criticality and RTO/RPO.
- [ ] Human/workload/service identities have owners and reviewed permissions.
- [ ] Secrets and privileged access are controlled.
- [ ] Business signals, dashboards, and tested alert routes exist.
- [ ] Critical runbooks have walkthroughs or exercises.
- [ ] Incident owners, on-call, and escalation paths are clear.
- [ ] Rollouts have blast-radius limits, stop conditions, and recovery paths.
- [ ] Alternative evidence states claims and limitations clearly.
- [ ] Exceptions have authority, rationale, owner, guardrails, and expiry.
- [ ] Technical debt reduction actions have deadlines and accountable owners.
- [ ] Receiving team confirms operational readiness.

If a critical gate lacks evidence, status must reflect reality: not tested, blocked, failed, or conditionally accepted under policy. The ORR must never turn ignorance into a safe conclusion.

## 18. Scenario Conclusion

Legacy applications do not need the same level of documentation and automation as greenfield systems to start readiness, yet they must still prove essential operational outcomes. Teams can use discovery, characterization tests, witnessed manual tests, runtime evidence, restore rehearsals, and reverse walkthroughs to bridge initial gaps. Each method must state its scope and limits, while unremovable risks require owners, authority, guardrails, and expiry dates.

Well-tailored criteria show clearly what is ready for go-live, what can deploy only under constraints, and what must stop for remediation. When evidence maps to claims, unknowns are managed, rollouts have stop conditions, and the receiving team can operate independently, the ORR can make an informed decision while establishing a roadmap to improve the legacy application post-handover.
