# Acceptance Criteria and Change Risk Classification

## 1. Why are acceptance criteria and risk classification needed?

A change can pass technical tests and still not be ready for production. The artifact may build cleanly, unit tests may pass, and the deployment manifest may be valid, yet the change could still affect data, access permissions, rollback feasibility, dependencies, or operational procedures. If release decisions rely solely on a green pipeline status, teams can overlook untested risks.

Acceptance criteria define the evidence and conditions required for a change to be considered complete at each stage. Change risk classification evaluates the likelihood and severity of potential impact, blast radius, and controllability if the change fails. These two practices complement each other: acceptance criteria answer "what must be proven?", while risk classification answers "what level of control is needed before permitting the change?".

For example, upgrading a logging library in an internal service may have a narrow blast radius and an easy rollback. Changing a shared authentication mechanism across all APIs can impact multiple services, clients, and tenants; it requires contract testing, a compatibility plan, staged rollout, clear ownership, and tighter post-release monitoring.

A sound change governance process needs to determine:

- What problem does the change solve and what is the expected outcome?
- Which components, environments, users, and dependencies are affected?
- Which technical, business, security, and operational criteria must be met?
- What are the risk levels before and after mitigations?
- What evidence proves that the conditions have been satisfied?
- Who is responsible for execution, review, risk acceptance, and the go/no-go decision?
- When conditions fail, will the change be held, fixed forward, rolled back, or switched to an alternative plan?
- Post-release, what conditions confirm that the release is accepted and handed over?

Acceptance criteria must be specific enough to verify, have an owner, and bind to the exact release. Risk classification must be grounded in context and evidence; a composite score cannot substitute for examining individual critical risks.

## 2. Distinguishing change request, acceptance criteria, and release decision

These concepts frequently appear together but serve different purposes.

| Element | Role | Example |
|---|---|---|
| Change request | Describes the proposed change, rationale, and scope | Upgrade orders-api to 4.8 to support delivery window |
| Change impact assessment | Identifies affected components, users, data, and dependencies | API, database schema, worker, and mobile client |
| Risk classification | Determines risk tier and required controls | High risk due to schema and consumer compatibility |
| Acceptance criteria | Measurable conditions to accept the change | p95 below threshold, compatible migration, business tests pass |
| Evidence | Results proving criteria were met | Test report, scan report, metric snapshot, approval |
| Go/no-go decision | Decision on whether to execute or continue a rollout | Allow 5% canary, do not expand yet |
| Release acceptance | Confirms the release outcome is ready for handover | Verification passed, known risks have owners, on-call accepts handover |

The change request is the input. Impact assessment and risk classification determine how to handle it. Acceptance criteria specify what must be proven. Evidence records actual results. Go/no-go is a decision at a checkpoint. Release acceptance confirms the final outcome against the agreed scope.

Do not collapse everything into a single "approved" checkbox. A change may be design-approved while failing pre-deployment checks; a rollout may be cleared to start without being cleared for traffic expansion; a release may finish deploying yet still require follow-ups before closing the change.

## 3. Writing verifiable acceptance criteria

Acceptance criteria should describe an observable state or measurable outcome. Statements like "application works well", "adequately secure", or "no critical errors" are not clear enough without specific verification methods and thresholds.

A solid criterion typically includes:

- **Subject:** the component or flow under check.
- **Condition:** the state that must hold true.
- **Measurement:** how it is measured or the evidence source.
- **Threshold:** the acceptable limit.
- **Scope:** applicable environment, endpoint, cohort, or version.
- **Time window:** observation duration or sample count required.
- **Owner:** the person or system responsible for confirmation.
- **Failure action:** what happens if the condition is not met.

Examples:

| Vague criterion | Verifiable criterion |
|---|---|
| API must be fast | p95 latency of `POST /orders` does not exceed 250 ms over a 15-minute window at the defined test load |
| Must have no errors | HTTP 5xx rate is under 0.2% and order creation success rate does not drop below baseline beyond the allowed tolerance |
| Database must be compatible | Both versions N and N+1 can read/write the schema after the expand migration within the rollback window |
| Security must pass | Zero unresolved Critical/High findings per policy; exceptions have an owner and expiry |
| Rollback must be ready | Prior artifact remains accessible, rollback principal has sufficient permissions, and rollback test passed |
| Complete handover | Release report, dashboard, runbook, and known risks delivered to service owner; acknowledgement recorded per policy |

### Criteria must fit the change type

Not every change needs the same set of criteria. A UI change may focus on rendering, accessibility, browser compatibility, and conversion. A database change requires schema compatibility, migration duration, lock impact, data invariants, and a restore plan. An identity change requires authentication, authorization, token lifetime, revocation, and client compatibility checks.

Criteria can be divided into general and risk-specific groups:

- **Build/artifact:** artifact built cleanly, immutable digest, provenance, and SBOM available per policy.
- **Functional:** business flows and API contracts pass.
- **Compatibility:** old/new versions and dependencies remain compatible during transition.
- **Security:** vulnerabilities, permissions, secrets, encryption, and policies pass.
- **Data:** migrations, invariants, backups, and recoverability pass.
- **Performance/capacity:** latency, throughput, saturation, and quotas within thresholds.
- **Operational:** dashboards, alerts, runbooks, ownership, and rollback paths ready.
- **Post-release:** observation window, verification, and handoff completed.

### Required vs. advisory criteria

Distinguish required criteria from advisory criteria. If a required criterion fails, progression is blocked under policy. Advisory criteria provide context for decision-makers; they may lead to follow-up items or rollout limits.

Never downgrade a required criterion to advisory solely because it is blocking a release. Changing classification requires an owner, rationale, evidence, and approval per policy.

## 4. Acceptance criteria across the deployment lifecycle

Acceptance criteria should be placed at multiple checkpoints because each stage produces different evidence.

| Stage | Example criteria | Evidence |
|---|---|---|
| Change intake | Goal, scope, owner, and impact are clear | Change record |
| Design/review | Architecture, dependencies, data flow, and risks reviewed | Design review, threat model |
| Build | Reproducible build, artifact matches source revision | Build report, digest, provenance |
| Test | Unit, integration, contract, and regression tests pass | Test report |
| Security/compliance | Scans, SBOM, licenses, and policies pass | Scan report, SBOM, exception record |
| Pre-deployment | Config, secrets, permissions, capacity, and rollback preconditions met | Preflight report |
| Deployment | Workload, version, routing, and rollout state correct | Deployment status, release marker |
| Post-deployment | Smoke, synthetic, SLI/SLO, and business checks pass | Verification report, metric snapshot |
| Handoff | Owner receives status, risks, and follow-ups | Handoff record, acknowledgement |

An acceptance criterion must be attached to the checkpoint where it can be verified. For example, build provenance is checked before deploy; error rates can only be confirmed during the observation window after traffic shifts.

### Failing gates and unknown states

Distinguish three outcomes:

- **FAIL:** the check ran and detected an unmet condition.
- **BLOCKED:** a prerequisite, approval, or input needed to run the check is missing.
- **UNKNOWN:** the system cannot conclude because telemetry, a scanner, or a test runner is unavailable.

Never interpret BLOCKED or UNKNOWN as PASS. Determine the next action and who is responsible for restoring evaluation capability.

## 5. Change risk classification

Risk classification is a structured assessment of the likelihood a change will cause impact and the severity of that impact. Risk does not depend only on lines of code or number of changed files. A tiny configuration tweak in an authentication gateway can impact the entire system; a large change in an internal tool may have a very narrow scope.

A practical model can classify risk into:

| Tier | Characteristics | Typical controls |
|---|---|---|
| Low | Narrow scope, limited impact, repeatable deployment pattern, simple rollback | Standard pipeline, normal review, basic checks |
| Medium | Involves dependencies or related workloads, needs extra checks, rollback possible under known conditions | Impact assessment, extended testing, observed rollout, owner approval |
| High | Impacts multiple services/tenants, critical data or permissions, high uncertainty, complex rollback | Cross-functional review, staged rollout, explicit go/no-go, rollback/recovery rehearsal |
| Critical | Could cause widespread disruption, data loss, data exposure, trust boundary change, or major regulatory impact | Special controls, authorized approval, incident/recovery plan, live monitoring, and strict stop criteria |

Tier names and specific thresholds must be defined by the organization. Three or four tiers can be used; what matters is that each tier maps to a clear set of controls.

### Inherent risk vs. residual risk

- **Inherent risk:** risk before controls are applied.
- **Mitigation/control:** measures reducing likelihood or impact severity.
- **Residual risk:** risk remaining after controls are applied.
- **Risk acceptance:** an authorized decision accepting residual risk within a specific scope and time period.

Do not lower a risk tier merely because a rollback plan has been written. A mitigation only counts when there is evidence it works—such as a rehearsed rollback, a canary capable of halting traffic, and verified data compatibility.

## 6. Risk assessment dimensions

Risk assessment requires a multi-dimensional view. Not every dimension carries equal weight in every organization, but the categories below typically need examination.

| Dimension | Question | Signals increasing risk |
|---|---|---|
| Blast radius | How many services, regions, tenants, or users are affected? | Shared platform, global config, multi-tenant |
| Business criticality | Is the capability vital to revenue or operations? | Payments, identity, order processing |
| Data impact | Does it write, delete, transform, or alter schemas? | Irreversible migration, backfill, data loss |
| Security/privacy | Does it alter trust boundaries, secrets, permissions, or sensitive data? | Privilege expansion, key rotation, auth change |
| Dependency coupling | Do many services or vendors depend on it? | Shared database, API contract, event schema |
| Reversibility | Can it roll back within the allowed time? | Destructive schema, revoked credentials |
| Change novelty | Has the solution or platform been operated before? | New runtime, new cluster, unfamiliar tool |
| Operational readiness | Are owners, dashboards, runbooks, and recovery paths ready? | Missing on-call, no telemetry |
| Performance/capacity | Does it change workload, resources, or traffic patterns? | Higher fan-out, higher memory/CPU, low quota |
| Timing/exposure | Are the timing and environment appropriate? | Peak traffic, freeze window, campaign |
| Compliance/legal | Does it affect retention obligations or controls? | Regulated data, audit boundary |
| Third-party impact | Are partners involved or changing? | API deprecation, quotas, allowlists |

### Blast radius

Blast radius describes the maximum scope of impact if a change fails. A change affecting a single canary instance has a smaller blast radius than one applied immediately across all regions. However, a canary does not automatically reduce blast radius if the change has global side effects such as a database migration or shared secret change.

Indirect impacts must also be counted: service A may have few direct users yet sit on the critical path of many other services. Shared gateways, DNS, identity providers, KMS, and databases often carry a larger blast radius than a workload name implies.

### Reversibility and recovery time

Evaluate the ability to return to a safe operating state, not just the time to run a rollback command. Account for detection time, decision time, execution, restarts, cache warming, data reconciliation, and service verification. If projected recovery time exceeds tolerable outage duration, operational risk is high.

### Uncertainty

Risk rises when data is missing, testing has not occurred under production-like conditions, dependencies are unclear, or new behavior is unobserved. "Never failed before" does not mean "low risk" if the system has not been exercised under representative conditions.

## 7. Likelihood and impact matrix

A simple way to structure discussion is rating likelihood and impact on a qualitative scale.

| Level | Likelihood | Impact |
|---|---|---|
| 1 - Very low | Unlikely under current conditions with solid control evidence | Minor impact, easy workaround |
| 2 - Low | Possible but infrequent | Impact confined to one feature or small group |
| 3 - Medium | Plausible scenario could trigger it | Noticeable degradation or partial disruption |
| 4 - High | Clear probability or warning signals already present | Critical service disruption affecting many users |
| 5 - Very high | Has occurred, is occurring, or trigger conditions are near certain | Data loss, data breach, widespread outage, or severe consequences |

Multiplying likelihood × impact can aid prioritization, but do not treat the numerical product as a precise measurement. For instance, a low-likelihood risk with catastrophic impact may still require strict controls. Certain security, privacy, or data integrity risks must act as hard gates regardless of a moderate total score.

### Do not let a total score mask individual risks

Reports should preserve individual dimensions and rationale, not just a single number. If data-loss risk is very high, do not average it away with low scores in other dimensions. Use the risk matrix to guide discussion and prioritization; final decisions must respect hard constraints and policies.

### Assessment confidence

In addition to risk level, record assessment confidence:

- **High confidence:** solid tests, telemetry, history, and dependency maps.
- **Medium confidence:** some assumptions remain unverified.
- **Low confidence:** missing data, new system, or unclear impact.

A risk rated Medium with low confidence may need additional discovery or a pilot before being treated as a routine Medium change.

## 8. Change types and control levels

Changes can be grouped by operational nature to select the appropriate workflow.

### Standard change

A standard change is repeatable, low risk, follows an approved procedure, and has predictable results. Examples include updating a non-sensitive configuration from a tested template or shipping a minor patch through a standard pipeline.

Standard changes still require acceptance criteria and automated evidence. Being classified as standard does not mean skipping checks. If scope, dependencies, or conditions deviate from the approved template, re-evaluate.

### Normal change

Normal changes require impact/risk assessment and policy-based approval prior to deployment. Examples include API contract modifications, runtime upgrades, schema migrations, routing changes, or service permission updates.

Review and rollout depth should match the risk; not every normal change needs the same approval board.

### Emergency change

An emergency change restores service or mitigates an urgent threat requiring immediate action. The workflow may streamline some pre-approvals, but still requires an authorized approver, minimal scope, documented rationale, and post-stabilization review.

Emergency does not mean exempt from controls. Auditing, minimum verification, notifying the proper owners, and a retrospective review are required. Do not abuse the emergency label to bypass normal processes.

## 9. Risk scores must drive concrete actions

Classification is only useful when it dictates controls. A control profile can be established:

| Risk tier | Review | Test/evidence | Rollout | Approval/monitoring |
|---|---|---|---|---|
| Low | Owner and peer review | Standard pipeline, smoke check | Automated rollout allowed | Owner accountable |
| Medium | Service owner and affected dependency teams | Integration/contract, capacity, or security checks per impact | Observed canary or batch | Policy approval, post-deploy observation |
| High | Cross-functional review and system owner | Extended testing, rollback rehearsal, threat/data review as relevant | Staged rollout, checkpoints, and stop conditions | Explicit go/no-go, on-call monitoring |
| Critical | Authorized decision-maker and relevant specialists | Independent evidence, recovery exercise, and incident plan | Smallest scope, directly controlled deployment | Special approval, heightened monitoring |

This is a template for organizations to adapt. If a High-risk change has strong evidence and a bounded blast radius, the team may streamline certain procedures per policy. If a Low-risk change exhibits signs of compromise or a data integrity issue, escalate controls immediately.

### Risk-based controls, not paperwork-based controls

Do not add approvals simply to have more steps. Each control must mitigate a specific risk: contract tests reduce incompatibility risk; canaries limit blast radius; backup/restore rehearsals lower recovery risk; independent approvals curb conflicts of interest; telemetry gates prevent advancing rollouts blind.

## 10. Impact assessment and dependency mapping

A change impact assessment should describe affected systems and teams. The dependency map should reflect both synchronous and asynchronous relationships.

Identify:

- Services, APIs, workers, jobs, and data stores directly modified.
- Consumers or producers relying on changing contracts.
- Shared infrastructure such as gateways, DNS, identity, secret managers, KMS, and networks.
- External providers, quotas, certificates, and allowlists.
- Tenants, regions, customer segments, and business workflows.
- Dashboards, alerts, runbooks, and on-call ownership.
- Backup, restore, replication, and disaster recovery paths.

### Classifying dependencies

- **Critical dependency:** failure prevents the service from serving core flows.
- **Important dependency:** may trigger degraded mode or partial feature loss.
- **Optional dependency:** has a fallback or can be toggled off.
- **Operational dependency:** tooling needed to deploy, observe, or recover.

Operational dependencies are especially vital. If a deployment succeeds while the observability backend or secret manager is unavailable, the team may lose the ability to verify or recover.

### Shared-scope changes

Changes to shared libraries, base images, cluster policies, or API gateways require identifying all consumers. Do not evaluate only the repository receiving the commit. Use dependency inventories, SBOMs, service catalogs, API catalogs, and deployment inventories to map scope.

If the dependency map is incomplete, state the unknown scope explicitly and lower assessment confidence. Never assume "no visible consumers" means "no consumers".

## 11. Data impact and reversibility

Data changes increase risk because rolling back an application binary does not automatically undo written data. Identify the change type:

- Additive schema: adding tables, columns, or indexes.
- Destructive schema: dropping or redefining columns, tables, or constraints.
- Data transformation: backfilling or converting existing data.
- Data deletion/retention: purging or shortening retention periods.
- Event/message schema: changing payload structure or ordering.
- Encryption format/key: changing encryption or decryption mechanisms.

### Expand-and-contract

The expand-and-contract strategy reduces risk while multiple versions coexist:

1. Expand the schema or contract to support both old and new formats.
2. Deploy application code capable of handling both formats.
3. Switch traffic and writers to the new format.
4. Backfill and verify data.
5. Wait until the compatibility/rollback window expires.
6. Remove old structures in a separate change.

Acceptance criteria must verify that the older version continues working during transition, migrations do not cause unacceptable locks or latency, and data invariants hold.

### Data recovery and backups

Do not accept "we have backups" without knowing the timestamp, scope, RPO/RTO, and restore capability. For destructive changes, verify a restore test or point-in-time recovery path. Backups do not replace compatibility testing and do not guarantee fast rollbacks.

## 12. Security, privacy, and compliance risks

Security changes can introduce major risks even with small diffs. Scenarios requiring thorough evaluation:

- Authentication, authorization, and session handling.
- Secrets, certificates, signing keys, and KMS keys.
- IAM/RBAC, service identities, and privilege boundaries.
- Network exposure, firewalls, ingress, and trust relationships.
- Encryption in transit and at rest.
- Logs, telemetry, and personal data.
- Retention, deletion, and data residency.
- Vulnerability remediation and dependency sources.

Acceptance criteria need scan results, permission reviews, threat models, or targeted tests. If a finding is accepted, record the owner, scope, mitigation, and expiry. Never treat "the scanner found nothing" as comprehensive proof that a change is secure.

### Security hard gates

Certain conditions should be hard gates under policy—such as exposed secrets, invalid artifact signatures, prohibited privilege escalation, or regulatory data violations. Never offset a severe violation with low scores on other risk dimensions.

## 13. Performance, capacity, and timing risks

Changes can increase resource usage or shift traffic patterns without altering visible functionality—for instance, adding a query per request, increasing retries, enabling simultaneous cache warm-ups, or raising worker concurrency.

Assess:

- CPU, memory, disk, network, and ephemeral storage.
- Connection pools, thread pools, and worker concurrency.
- Database QPS, lock waits, and replication lag.
- Queue arrival/service rates and oldest message age.
- API quotas, rate limits, and cloud resource quotas.
- Rolling surge and capacity needed for two versions running concurrently.
- Scale-up and warm-up durations.
- Peak traffic, batch windows, and business events.

### Timing and change windows

A change may be Low risk during off-peak hours yet High risk during a peak campaign, close-of-business, or heavy batch window. Evaluate deployment timing as a risk dimension, not just the code diff.

Change freezes or maintenance windows are coordination tools, not safety guarantees. Emergency changes may still be needed during a freeze if the risk-reduction benefit outweighs waiting; that decision requires an owner and evidence.

## 14. Defining go/no-go decisions

Go/no-go is a checkpoint decision grounded in criteria, evidence, and residual risk. The decision must record the accountable decision-maker and any attached conditions.

Possible outcomes include:

- **GO:** required criteria pass and residual risk is within acceptable thresholds.
- **GO WITH CONDITIONS:** permits limited scope or conditional rollout with an owner and time bound.
- **HOLD:** paused due to missing evidence, unready dependencies, or needed investigation.
- **NO-GO:** a hard gate failed or residual risk exceeds permitted limits.
- **ROLLBACK/RECOVERY:** post-deployment state breached stop conditions; execute the planned recovery.

GO WITH CONDITIONS must not be used to rubber-stamp a failed required criterion. It applies only to policy-permitted exceptions with explicit scope, owner, deadline, and risk acceptance.

### Staged go/no-go

Multiple decisions may occur:

1. Approve change design.
2. Authorize production deployment.
3. Allow canary traffic.
4. Increase traffic to the next stage.
5. Accept release and hand off.

Clearing a change for deployment does not mean clearing it for 100% traffic. Each checkpoint may require distinct evidence.

## 15. Approval, ownership, and separation of duties

Change governance must distinguish the requester, implementer, reviewer, and risk acceptor. For high-risk changes, the same person should not author, validate, and approve all exceptions if policy requires independent control.

Common roles:

- **Change requester:** describes the goal, scope, and rationale.
- **Implementer/release engineer:** prepares artifacts and executes the rollout.
- **Service owner:** accountable for service behavior and readiness.
- **Dependency owner:** confirms impact on dependent systems.
- **Security/data owner:** reviews permission, data, or trust boundary changes.
- **Change approver:** renders decisions per policy.
- **Incident commander/on-call:** coordinates if rollout triggers an incident.
- **Risk owner:** tracks residual risks and expirations.

Not every change needs all roles. Select roles based on the risk profile and clear decision authority.

### Approvals must bind to a specific scope

Approvals must reference the Change ID, artifact digest or release candidate, environment, scope, and timeframe. If the artifact, configuration, or scope changes substantially after approval, re-evaluate. Never reuse an approval for a different digest solely because the version string matches.

### Approval does not replace evidence

An authorized person may accept residual risk under policy, but approval does not turn a failed test into a passing test. Reports must preserve actual results and explicitly note any accepted exceptions.

## 16. Risk acceptance and exception management

Risk acceptance is a deliberate decision to accept residual risk within authorized limits. It differs from ignoring a finding or leaving an alert unowned.

An exception record requires at minimum:

- Risk/finding ID and description.
- Artifact, service, environment, and scope.
- Inherent and residual risk.
- Reason remediation is not immediately possible.
- Active compensating mitigations.
- Accountable owner.
- Approver per policy.
- Creation date and expiration date.
- Review or revocation conditions.
- Supporting evidence.

### Time-bound exceptions

Exceptions should never be permanent. Upon expiration, the system should require review, closure, justified renewal, or blocking subsequent releases per policy. If the artifact or environment changes, verify whether the exception still applies.

Avoid broad service-wide exceptions if a risk applies only to a single package or release. Tighter scope yields better control.

## 17. Rollout strategy by risk profile

Risk classification should shape how a change is deployed.

| Strategy | Best suited when | What to verify |
|---|---|---|
| Recreate | Service tolerates downtime or cannot run concurrently | Downtime, startup, and routing |
| Rolling update | Workload supports version coexistence | Compatibility, surge capacity, and readiness |
| Blue-green | Fast traffic cutover between two environments is needed | Environment parity, data compatibility, and switchback |
| Canary | Limiting exposure and measuring impact on a small cohort is desired | Traffic attribution, sample size, and stop conditions |
| Feature flag | Code can deploy first and capabilities enable later | Flag compatibility, propagation, and side effects |
| Shadow traffic | Behavior needs evaluation on copied requests without affecting user responses | No live data writes, privacy, and dependency load |
| Maintenance window | Change requires coordinated downtime or data operations | Notifications, backups, owner, and recovery |

A complex strategy does not automatically lower risk. Blue-green can speed switchback yet still share databases and secrets. Canary limits traffic blast radius yet does not reduce the impact of a global migration. Shadow traffic can double load on downstream dependencies.

### Choosing rollout by risk and observability

If traffic cannot be attributed by version, canary may not yield reliable evidence. If a service has low traffic, use synthetic tests or longer observation windows. If a data change is irreversible, resolve compatibility before choosing a rollout strategy.

## 18. Stop conditions and rollback triggers

Stop conditions define when a change must not expand further. Rollback triggers define when to revert or transition to recovery.

Example stop conditions:

- Error rate or business failure exceeds threshold.
- p95/p99 latency breaches SLO or regression threshold.
- Sustained CPU/memory/connection pool/queue saturation.
- Database lock wait, replication lag, or migration duration exceeds limits.
- Spike in authentication/authorization failures.
- Security scan or runtime policy detects violations.
- Stale metrics, insufficient sample size, or unavailable verification runner.
- Dependency errors or quota rejections.

Each trigger needs:

- Metric/test and data source.
- Threshold, sustained duration, and sample requirement.
- Scope: service, region, endpoint, or cohort.
- Automated action vs. human decision-maker.
- Owner and runbook.
- Conditions to resume after remediation.

### Stopping rollout vs. rolling back

If a canary shows degraded signals while the old version still serves traffic cleanly, holding traffic at its current share can be the first step. Rollback should only execute after confirming data, secret, permission, and dependency compatibility. In a security compromise, prioritize containment and credential revocation; do not attempt a rollback that restores an insecure state.

## 19. Evidence and audit trails for decisions

An acceptance decision must be auditable later. Evidence must bind to the exact change, artifact, environment, and checkpoint.

Evidence typically includes:

- Change request and impact assessment.
- Risk assessment, assumptions, and residual risk.
- Design/security/data reviews.
- Build report, artifact digest, and provenance.
- Unit/integration/contract/performance test reports.
- SBOM, vulnerability scan, license report, and exceptions.
- Config/secret/policy revision references.
- Pre-deployment checks and capacity reports.
- Deployment events, rollout markers, and traffic weights.
- Post-deployment verification and metric snapshots.
- Approvals, go/no-go decisions, and handoff acknowledgements.
- Rollback/recovery tests and incident records if applicable.

### Evidence integrity

Do not store only isolated screenshots or ad-hoc log snippets. Store reports with stable IDs, timestamps, source tools, versions, and links to artifact digests. If checks are re-run or superseded, retain attempt history and final state per clear rules.

Do not record secrets, tokens, private keys, or unnecessary personal data in evidence. Access controls and retention must comply with audit policy.

### Missing evidence

If a required check lacks evidence, its status is BLOCKED or UNKNOWN depending on the cause. Decision-makers may request additional tests, narrow scope, or invoke an exception workflow if policy permits; never infer a pass.

## 20. Change evaluation and acceptance workflow

A practical workflow can follow these steps:

1. **Intake:** create Change ID, state goal, rationale, and owner.
2. **Scope:** identify services, environments, regions, tenants, data, and dependencies.
3. **Impact:** build dependency map, blast radius, and affected user groups.
4. **Risk:** evaluate likelihood, impact, reversibility, uncertainty, and residual risk.
5. **Criteria:** define required/advisory acceptance criteria, thresholds, and evidence sources.
6. **Controls:** select reviews, tests, rollout strategy, approvals, and rollback/recovery plans.
7. **Preflight:** verify artifact, config, secrets, permissions, capacity, and readiness.
8. **Go/no-go:** authorized decision-maker decides based on evidence.
9. **Progressive execution:** roll out by checkpoints while monitoring stop conditions.
10. **Acceptance:** verify outcomes, log residual risks, and hand off.
11. **Review:** gather feedback, incidents, and refine policy.

### Scope changes mid-execution

If rollout reveals a need to alter the artifact, config, database plan, or target environment, assess whether the change falls within the original approval scope. A minor edit can alter risk or invalidate test evidence. When necessary, create a new revision of the change record and re-run affected gates.

## 21. Example: evaluating and accepting an orders-api change

A team proposes releasing `orders-api` 4.8.0. The change adds a `delivery_window` field, updates the API response, and emits an `OrderUpdated` v2 event. A column is added to the database; downstream workers will consume the new event schema.

### Impact and risk assessment

- Existing API clients may ignore the new field, though strict-schema consumers could reject the response.
- Older workers could fail to parse v2 events if the producer switches formats immediately.
- An additive migration is generally safe, though backfilling could increase database load.
- Rolling back the application is only safe if the old schema remains intact and new events do not break older consumers.
- The change touches the critical order creation flow, giving it high business criticality.
- Traffic can be canaried, but the shared schema migration requires separate control.

The team classifies the change as High risk due to API/event compatibility, data migration, and critical business flow impact. Confidence is Medium because production traffic with the new event mix has not yet been observed.

### Acceptance criteria

| Category | Criterion | Evidence |
|---|---|---|
| Artifact | Image digest matches reviewed source revision | Build/provenance report |
| API | Old and new clients parse responses cleanly | Contract tests |
| Event | Old/new consumers handle events during compatibility window | Consumer contract/replay tests |
| Data | Additive migration, old fields intact, invariants preserved | Migration report and data checks |
| Capacity | Backfill keeps query latency within thresholds | Load test and database metrics |
| Security | No permissions added beyond approved scope | IAM diff and security review |
| Rollback | Version 4.7 reads schema and data within rollback window | Rollback rehearsal |
| Operations | Dashboards, alerts, runbooks, and owner ready | Readiness checklist |

### Go/no-go and rollout

Before deployment, the team requires all required criteria to pass. They then deploy the schema expansion and compatible workers, followed by a 5% canary for `orders-api` 4.8.0. The pipeline tracks create-order success, p95 latency, database load, event publish errors, and consumer lag.

If old-consumer contract tests fail, the decision is HOLD or NO-GO for switching the producer, even if application smoke tests pass. If the canary passes yet consumer lag rises into the warning zone, GO WITH CONDITIONS may proceed with capped traffic and active owner monitoring. If data invariants fail or error rates breach stop thresholds, halt the rollout and execute the approved recovery plan.

After rollout completion, the release report records the digest, migration revision, metric snapshot, residual risks, and follow-ups. The service owner/on-call receives handover and logs acknowledgement per policy.

## 22. Common mistakes in change acceptance

| Mistake | Consequence | Improvement |
|---|---|---|
| Criteria like "works well" | Cannot verify consistently | Specify metrics, thresholds, scope, and time windows |
| Judging risk solely by lines of code | Overlooks config changes or shared dependencies | Assess blast radius and data/security impact |
| Relying on a single risk score | Masks critical hard gates | Preserve individual dimensions, residual risk, and confidence |
| Assuming a rollback plan means low risk | Plan may be untested or dependencies changed | Rehearse and check preconditions |
| Approvals not bound to artifacts | Might deploy a different digest than reviewed | Bind approvals to Change ID and immutable digest |
| Using canary for every type of change | Migrations or shared state still carry global blast radius | Evaluate side effects beyond traffic |
| Turning required checks into advisory | Release advances when mandatory conditions fail | Govern policy changes and exceptions |
| Failing to record UNKNOWN | Missing telemetry mistaken for zero errors | Use UNKNOWN/BLOCKED states |
| Exceptions without expiry | Risks persist unreviewed | Assign owner, deadline, and closure conditions |
| Ignoring deployment timing | Rollout collides with peak traffic or batch windows | Include timing in impact assessment |
| Handoff sends only a success notice | Owner lacks limits and follow-up context | Hand over evidence, known risks, and acknowledgement |

## 23. Change governance and acceptance checklist

**Intake and impact:**

- [ ] Change ID, goal, rationale, and owner are clear.
- [ ] Service, environment, region, tenant, and user impact are identified.
- [ ] Dependency map covers shared platforms and external providers.
- [ ] Blast radius and business criticality are evaluated.
- [ ] Data, security, privacy, and compliance impacts are reviewed.
- [ ] Timing, peak traffic, and change freezes are considered.

**Risk classification:**

- [ ] Inherent risk and residual risk are recorded separately.
- [ ] Likelihood, impact, reversibility, and uncertainty are assessed.
- [ ] Hard gates are not masked by composite scores.
- [ ] Assessment confidence is documented.
- [ ] Risk tier maps to a specific control profile.
- [ ] Exceptions have owner, approval, scope, and expiry.

**Acceptance criteria and evidence:**

- [ ] Required and advisory criteria are distinguished.
- [ ] Every criterion defines scope, threshold, time window, and evidence source.
- [ ] Build, test, security, data, capacity, and operational criteria fit the change.
- [ ] Evidence binds to Change ID, artifact digest, and environment.
- [ ] FAIL, BLOCKED, and UNKNOWN are handled distinctly.
- [ ] Approvals match the exact artifact and scope.

**Go/no-go and operations:**

- [ ] Rollout strategy matches blast radius and observability.
- [ ] Stop conditions and rollback/recovery triggers are defined.
- [ ] Owner, approver, implementer, and on-call are clear.
- [ ] Preflight and rollback preconditions are verified.
- [ ] Go/no-go is recorded at each required checkpoint.
- [ ] Post-deployment verification and observation window pass.
- [ ] Handoff includes dashboards, runbooks, known risks, and follow-up owners.
- [ ] Feedback and incidents feed back into policy improvements.

## 24. Connecting acceptance criteria and risk classification to release governance

Acceptance criteria turn change expectations into verifiable conditions. Risk classification determines the required depth of review, testing, rollout, approval, and monitoring. When linked together, release decisions rely on evidence and impact scope rather than build status alone or subjective impressions.

A valuable change record preserves the goal, impact, dependencies, risk dimensions, residual risk, acceptance criteria, evidence, owners, and go/no-go decisions. Every checkpoint must use evidence from the actual artifact, environment, and release being executed. Scope or artifact changes must trigger re-evaluation of affected gates.

No single risk score suits every system. Blast radius, data integrity, security, reversibility, and uncertainty must be examined individually; a severe hard gate cannot be offset by low scores in other dimensions. Exceptions require proper authority, scope, mitigations, and time bounds.

When criteria are measurable, risks are classified on sound grounds, rollouts carry stop conditions, and handoffs have clear owners, organizations can make consistent go/no-go decisions, bound failure impact, and strengthen governance with every release.
