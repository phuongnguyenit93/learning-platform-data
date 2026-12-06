# When to evaluate readiness from design through release and post-handover

Operational Readiness is the process of confirming a service can be deployed, operated, supported, and recovered safely in production. Evaluation must begin during design, continue through build and testing, intensify before release, and repeat after handover as the service enters steady-state operations.

An Operational Readiness Review (ORR) right before release day cannot compensate for flawed design decisions made months earlier. Conversely, assessing only during design is not enough: commitments around alerting, capacity, recovery, or incident procedures must be verified against the running system and real evidence. Each lifecycle milestone therefore needs goals, evidence, and decisions suited to the service's risk level.

## Principles for timing evaluations

**Evaluate early, verify progressively.** Early in the lifecycle, the team defines operational requirements and key assumptions. Once a runnable build exists, the team verifies those assumptions through testing. Before release, the team confirms critical controls work in a production-like environment. After handover, the team checks whether the service continues meeting targets as real load and conditions evolve.

**Evaluate by risk and magnitude of change.** Services handling critical transactions, sensitive data, or high availability requirements require deeper evidence and more rehearsals than a low-impact internal tool. A minor UI tweak may not require a full ORR; changing deployment regions, databases, authentication models, critical providers, or recovery mechanisms can invalidate prior evaluation results.

**Use verifiable evidence.** A checked box on a checklist does not prove the system is ready. Evidence can be dashboards, telemetry queries, load test results, recovery drill logs, alert configs, on-call schedules, practiced runbooks, or dry-run deployment outcomes. Every piece of evidence must identify version, timestamp, accountable owner, and remaining limitations.

**Decisions must have accountable owners.** ORR outcomes must clarify who accepts residual risks, who handles each open item, completion deadlines, and halt or rollback conditions. Never use an aggregate score to mask a severe gap such as lacking on-call coverage, inability to restore data, or inability to detect user-impacting errors.

## Evaluation milestones across the service lifecycle

| Milestone | Core question | What to evaluate | Expected outcome |
|---|---|---|---|
| Concept and requirements | Who will operate the service and how critical is it? | Owner, users and critical journeys, data classification, outage impact, support hours, external dependencies, recovery requirements | Initial operational scope, criticality tier, SLI/SLO needs, and support requirements clarified |
| Architecture design | Can the design be operated and tolerate faults as required? | Proposed SLIs/SLOs, dependency model, capacity limits, failure domains, security, backup, disaster recovery, observability, deployment and rollback | Design decisions recording risks, assumptions, owners, and verification methods |
| Build and integration | Have operational mechanisms been implemented? | Instrumentation, logs/metrics/traces, dashboards, alerts, authorization, secret management, automated tests, runbooks, fault and load tests | Initial evidence showing mechanisms are integrated and testable |
| Pre-production testing | Does the system behave properly under near-production conditions? | Load and resource limits, dependency failure behavior, backup/restore, failover, security, alerts and notification routing, deploy/rollback procedures | Repeatable test results; severe bugs fixed or covered by clear risk acceptance decisions |
| Pre-release | Are conditions met to bring a specific version into production? | ORR on release candidate, on-call schedule, emergency contacts, SLOs and dashboards, verified runbooks, release plan, rollback, user support, residual risks | Grounded go/no-go decision, clear release scope, and halt conditions |
| Post-release and handover | Does the service operate as expected under real traffic? | Service health, SLO/error budget, live alerts, incidents, capacity, support feedback, access permissions, and open items | Handover confirmed; hypercare phase concludes once stability criteria are met |
| Steady-state operations | Does the service remain ready as the system and organization evolve? | SLI/SLO trends, alert quality, capacity, costs, vulnerabilities, runbook freshness, recovery drill results, staffing and dependency changes | Improvement plan and next review schedule grounded in real risk |

### 1. Concept and requirements phase

This is the time to establish operational accountability before the team commits to an architecture or release schedule. Identify the service owner, development team, operations or SRE team, user support contact, and owner for each critical dependency. If no team is ready to take post-release ownership, that is a gap to resolve immediately.

The team must also describe whom the service matters to, which features cannot tolerate long outages, consequences of data loss or corruption, and acceptable recovery times. Only from there can appropriate criticality tiers, support requirements, SLO targets, RTO (Recovery Time Objective), and RPO (Recovery Point Objective) be defined. Do not adopt an SLO or RTO/RPO figure simply because it is popular; targets must derive from user needs, business impact, technical capability, and cost.

**Phase gate:** service scope, owner, criticality, user groups, data, and primary dependencies are identified. Unanswered questions are logged as assumptions or decisions to close during design.

### 2. Architecture design phase

While architecture can still be adjusted, the team conducts an operability review. Examine what happens when an instance, deployment zone, database, queue, or third-party service goes down; which signals detect the failure; who receives the alert; and how the service recovers.

Topics to clarify include:

- **SLIs/SLOs:** choose metrics reflecting user experience, such as successful request rate, latency, or ability to complete a business flow. Define calculation, measurement window, target, and data source.
- **Capacity:** document assumptions about traffic, growth, data volume, connection limits, dependency throughput, and scaling strategy. Note bottlenecks likely to appear as load grows.
- **Fault tolerance:** define failure domains, timeout/retry behavior, retry limits, circuit breakers where appropriate, queue handling, and risk of failure cascading across components.
- **Observability:** specify required logs, metrics, traces, correlation IDs, and dashboards to answer where the service is failing, whom it affects, and when it started.
- **Security and data:** define trust boundaries, service identities, least-privilege permissions, secret storage and rotation, data retention, auditing, and relevant compliance rules.
- **Backup and recovery:** define which data needs backup, frequency, storage location, access controls, integrity checks, and how to recover within RTO/RPO limits.
- **Release:** describe deployment strategy, version compatibility, data migrations, canary or phased rollout capability, and how to roll back when a new version causes errors.

At this milestone, some evidence remains designs, diagrams, or test plans. What matters is that every assumption has a verification method and an accountable owner before release. For example, if the architecture depends on backup recoverability, the plan must specify when an actual restore test will take place.

### 3. Build and integration phase

Once components are deployed in development or integration environments, evaluation shifts from "has it been designed?" to "has it been implemented and made observable?" The team checks whether the application emits committed signals, whether dashboards distinguish application errors from dependency errors, and whether alerts carry enough context for on-call responders to start troubleshooting.

Runbooks should be authored alongside operational features rather than waiting until release day. For each common scenario, runbooks need symptoms, impact severity, diagnostic steps, mitigation actions, rollback or escalation conditions, and recovery verification steps. Operational commands must match granted permissions; high-impact actions require verification steps and approval mechanisms per organizational policy.

During integration, teams can test alert routing in a test environment, confirm logs do not leak secrets, simulate timeout or disconnection scenarios, and test automated deployment pipelines. Having dashboards without alerts reaching the right people, or alerts without remediation instructions, means the operational mechanism remains incomplete.

### 4. Pre-production testing phase

This milestone verifies critical assumptions using an environment and configuration as close to production as possible. Test scope depends on risk, typically covering normal load, expected peak load, overload behavior, dependency failures, restarts, disconnections, failover, and data recovery.

High-value checks include:

- Running load tests long enough to surface resource limits, memory growth, connection bottlenecks, or degradation over time; comparing outcomes against design assumptions and traffic forecasts.
- Intentionally breaking a dependency or instance in a controlled way to verify timeouts, retries, traffic shifting, and alerts behave as expected.
- Performing a restore from backup following the real procedure; measuring recovery time and verifying restored data, rather than merely checking that the backup job ran successfully.
- Testing new-version deployment and rollback; checking schema compatibility, migrations, and data written during deployment.
- Firing test alerts to verify the right person or on-call shift receives notifications, has sufficient details, and knows where to find runbooks.
- Verifying access permissions, configurations, secrets, and security controls in a production-equivalent environment.

Not every test needs to run in production. Tests causing disruption or altering data require appropriate environments, scope, supervision, and halt conditions. Results must document differences between test and production environments so decision-makers understand evidence limits.

### 5. Pre-release: Operational Readiness Review and go/no-go

Before releasing a specific release candidate, the team holds an ORR to inspect the real status of operational requirements. This confirms evidence belongs to the exact version slated for release, support contacts are ready, and all residual risks are presented to authorized decision-makers.

A practical ORR typically involves the service owner, technical lead, SRE/operations representative, security, support, and release manager where those roles exist. Presenters supply evidence and explain exceptions; reviewers probe failure scenarios; authorized decision-makers determine the outcome and conditions.

Core questions before go/no-go:

1. Who is responsible for the service during business hours and after hours? Are on-call schedules, escalations, and contact channels confirmed?
2. Can SLIs/SLOs be measured in production? Can dashboards show impact severity and error budget burn trends?
3. Do critical alerts have sensible thresholds, recipients, and next actions? Are any alerts noisy or missing for severe scenarios?
4. Have runbooks for likely incidents been verified or rehearsed by someone other than the author?
5. Do load, security, backup/restore, and failover test results meet agreed requirements? Have exceptions been accepted with proper authority?
6. Does the release plan state deployment sequence, monitoring approach, halt criteria, decision-maker, and rollback method?
7. Does support know what change is coming, how it affects users, and where to escalate incidents?

Outcomes must be recorded as a traceable decision. Three statuses can be used:

| Status | Meaning | Action |
|---|---|---|
| Ready | Critical requirements have passing evidence; ownership, support, monitoring, and recovery are ready | Approve release within reviewed scope; continue monitoring operational conditions |
| Conditionally ready | Risks or open items remain, yet are assessed with an accepter, mitigations, deadlines, and control conditions | Release only within agreed limits, such as phased rollout or heightened monitoring; halt if conditions stop holding |
| Not ready | Essential controls are missing, evidence fails, or severe risks lack an owner | Defer release until remediated and re-evaluated |

Release-blocking criteria typically include lacking a service owner or on-call contact, inability to detect severe errors, inability to mitigate or roll back a failed release, inability to recover critical data as required, or unresolved critical vulnerabilities without accepted controls. Specific lists must align with service criticality and organizational policy.

Conditional readiness must not become a way to rubber-stamp all omissions. Every exception needs a risk accepter, impact scope, compensating controls, expiration date, and closure criteria. If risk exceeds the release team's authority, escalate the decision to the proper authority. A go decision does not cancel the obligation to finish committed actions.

### 6. Post-release and during handover

Immediately after release, teams must monitor production behavior to verify prior assumptions hold under real conditions. During this period, a hypercare window with heightened monitoring and faster response capacity than steady-state operations can be maintained. Duration is not fixed; it depends on risk, traffic, complexity, and observed stability.

Monitor error rates, latency, traffic, saturation, dependency errors, queues, SLOs, and error budgets; verify alerts reach the right people and trigger useful action. Watch feedback from support and users as well, since a system with normal technical metrics can still experience business-logic failures not yet reflected in telemetry.

Handover is complete only when the receiving team confirms access permissions, on-call schedules, escalation channels, dashboards, alerts, runbooks, maintenance schedules, dependency lists, and remaining risks. The handing-over team must clarify what changed, special operations, known limits, and open items. Recipients must know how to perform essential tasks or whom to contact for help.

Hypercare exit criteria may include: no unresolved severe release bugs; key metrics stable over the agreed observation window; active alerting and on-call coverage; open issues assigned owners and deadlines; service owner and operations team confirming acceptance. If conditions deteriorate, extend monitoring, narrow rollout scope, or trigger the planned rollback.

### 7. Periodic reviews once the service is in operation

Readiness changes over time. Traffic grows, architecture changes, vendors deprecate support, on-call staff rotate, or runbooks grow outdated—all of which can render a once-ready service difficult to operate. Therefore, ORR or an equivalent check must repeat at a cadence suited to the service's criticality and rate of change.

During periodic reviews, examine SLI/SLO and error budget trends, incidents and near misses, alert volume and quality, resource utilization, capacity forecasts, vulnerabilities and patches, access permissions, dependency health, backup/restore results, and runbook currency. Findings should become improvement actions with owners, priorities, and deadlines.

Do not wait for the next scheduled cycle if an event alters risk. Trigger re-evaluation whenever any of these occur:

- Major changes to architecture, deployment platform, geographic regions, databases, or data flows.
- Significant shifts in traffic, usage patterns, SLOs, RTO/RPO, or service criticality.
- Adding, replacing, or removing a critical dependency or external vendor.
- Changes to authentication, authorization, encryption, data retention, or compliance requirements.
- Changes to on-call models, support teams, service owners, or escalation procedures.
- Severe incidents, recurring errors, failed drills, or findings showing current controls are ineffective.

Re-evaluation does not necessarily mean repeating the entire ORR. Scope should match the changed parts and affected risks. However, if a change invalidates substantial prior evidence, teams must re-verify relevant items before expanding release scope further.

## Example: scheduling evaluations for a new API service

Suppose a team is preparing to release an API serving a critical business flow. The schedule below illustrates how evaluations can be distributed; exact timelines must adjust to actual release scale and processes.

| Illustrative timing | Activity | Evidence or decision |
|---|---|---|
| During requirements definition | Designate service owner, support team, criticality, SLIs/SLOs, and recovery requirements | Operational requirements doc and dependency list with owners |
| During architecture review | Review failure domains, capacity, telemetry, security, backup/restore, and release strategy | Architecture decisions, assumptions to verify, and test plan |
| During integration | Check metrics, logs, traces, alerts, dashboards, and runbooks | Evidence signals emit, alerts route properly, and runbooks are followable |
| One to two weeks pre-release | Run load, dependency-failure, restore, failover, and rollback tests in a suitable environment | Test results, differences vs. production, and risks to resolve |
| Prior to release day | Hold ORR for release candidate; verify on-call schedules, support, and go/no-go criteria | ORR record, decision, exception accepters, and halt conditions |
| During and right after rollout | Deploy in phases if appropriate; watch errors, latency, SLOs, and support feedback | Decisions to continue, pause, or roll back based on agreed signals |
| After hypercare | Confirm handover and move open items into the operational backlog | Acceptance confirmation, open-item owners, and next review schedule |

For instance, if latency rises after the initial rollout phase and the error budget burns faster than agreed thresholds, the team must not continue expanding simply because the pre-release checklist passed. The release manager coordinates with the service owner and on-call responder to pause rollout, identify root causes, mitigate, or roll back per plan. These real-world outcomes feed into the next evaluation.

## How to run an actionable ORR session

An ORR session should start by confirming the version, release scope, environment, criticality, and changes since the prior evaluation. Domain leads then present evidence and exceptions. Reviewers focus on high-impact scenarios, verifying that controls work and on-call responders can use them.

Records should stay concise enough to maintain easily while holding enough detail to trace decisions. The following structure works well:

| Field | Content to record |
|---|---|
| Service and version | Service name, release candidate, environment, and deployment scope |
| Review timestamp | Evaluation date, participants, and decision roles |
| Requirement | Operational requirement or risk being reviewed |
| Evidence | Links to dashboards, test results, runbooks, on-call schedules, or docs; note version and timestamp |
| Outcome | Pass, fail, or insufficient evidence; note limitations if any |
| Action items | Specific action, one accountable owner, and due date |
| Exceptions | Risk, impact scope, mitigations, accepter, and expiration date |
| Decision | Ready, Conditionally ready, or Not ready; conditions to continue, halt, and re-evaluate |

After the meeting, the service owner tracks committed actions and ensures significant changes are reflected in runbooks, dashboards, alerts, and handover docs. If a release condition stops holding before rollout, the decision must be revisited. ORR is a checkpoint in the service lifecycle; accountability for sustaining operability remains with the service-owning team after the meeting ends.

## Common mistakes regarding evaluation timing

- **Holding ORR only right before release day:** architectural, ownership, or recovery problems surface too late, making fixes costly and easily delaying releases. Bring operational questions into requirements and design reviews.
- **Evaluating once and calling it done:** evidence grows stale after changes in architecture, staffing, traffic, or dependencies. Maintain periodic and change-triggered reviews.
- **Equating documentation with practical capability:** having runbooks or backup plans proves neither that on-call engineers can handle incidents nor that data can be restored. Practice, drill, and record outcomes.
- **Using the exact same checklist for every service:** this burdens low-risk services with bureaucracy while potentially missing unique demands of critical services. Tailor depth by impact, data, and complexity.
- **Accepting exceptions without expiration:** risks lacking owners or expiration dates are routinely forgotten post-release. Every exception needs an owner, compensating control, and closure criteria.
- **Ending evaluation upon successful deployment:** a successful deploy proves neither service stability nor completed handover. Monitor production and confirm operational acceptance.

Evaluating at the right times helps teams catch issues while they are still easy to fix, verify capability with real evidence, and make responsible release decisions. The cycle closes only when post-handover operational outcomes feed back into improving requirements, design, testing, and subsequent evaluations.
