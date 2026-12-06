# Assessing IaC Maturity Through Verifiability and Recoverability

Mature Infrastructure as Code (IaC) is not merely about having many resources described in code. An organization can have hundreds of Terraform modules yet still struggle to tell what a change will impact, be unable to prove configurations meet policy, or fail to restore services when state or data suffers an incident.

Maturity should be assessed through the ability to **verify desired state prior to deployment, detect divergence post-deployment, trace decisions, and recover under control when changes fail**. These capabilities reflect the real-world quality of an IaC workflow: teams can explain what will change, who approved it, which resources are affected, and how to bring the system back to an operational state.

This article establishes an evidence-based maturity assessment model. The model covers configuration quality, testing and policy, state management, ownership, runtime observability, backups, and recoverability. Weights can be adjusted according to system scale and criticality; levels are used to determine next improvement steps rather than serving as automatic compliance certification.

## 1. What Does IaC Maturity Mean?

Maturity is the stability, repeatability, and verifiability of how an organization manages infrastructure via code. A mature workflow should be able to answer:

- **Reproducible?** Can an environment be rebuilt from repositories, module versions, providers, and controlled inputs?
- **Verifiable?** Can syntax errors, policy violations, drift, and destructive impacts be caught before apply?
- **Traceable?** Can we identify who changed what, who reviewed, which plan was approved, and which artifact was applied?
- **Recoverable?** Can state, data, and services be restored within agreed RPO/RTO targets?
- **Improvable?** Are there metrics showing which failures recur, how recovery times perform, and which controls are missing?

A system with high IaC coverage that still applies with shared accounts, skips plan reviews, and has never tested restores remains at low maturity in critical dimensions.

## 2. Assessing with Evidence, Not Just Claims

Maturity must not be scored solely on claims like "we have CI," "backups are enabled," or "we use Terraform." Evidence must be collected demonstrating that controls operate and are used consistently.

Examples:

| Claim | Stronger Evidence |
|---|---|
| Every change is reviewed | Pull requests containing plans, policy results, reviewers, and approvals tied to commits |
| State is protected | Backend with access controls, encryption, locking, and version history; permissions audited |
| Backups exist | Backup jobs with successful runs, clear retention, and accessible copies |
| Databases are recoverable | Restore drill records logging duration, restored data, and discovered issues |
| Drift is detected | Periodic scan results, alerts with owners, and remediation tickets |
| Policy controls exist | Versioned policy bundles, passing tests, and execution logs |
| Environments are reproducible | A rebuild executed from versioned code and artifacts |

Evidence needs timestamps, scopes, owners, and links to relevant systems or deployments. An old screenshot does not prove a control still works today.

## 3. Five-Level Maturity Model

Five levels from 1 to 5 can describe progression:

| Level | Name | Characteristics |
|---|---|---|
| 1 | Manual | Changes primarily via console or ad-hoc scripts; configs and state hard to trace |
| 2 | Structured | Portions of infrastructure managed in code; repositories, modules, and basic workflows exist |
| 3 | Controlled | Plans, reviews, tests, policies, and access controls integrated into pipelines |
| 4 | Measurable and Recoverable | Drift, failures, and recovery are tracked; backups and restores are tested periodically |
| 5 | Continuously Improving | Risk-based automated controls; continuous evidence, recovery drills, and metric-driven improvement |

These levels are a reference model. An organization may be at level 4 in state management yet only level 2 in observability. Therefore, score each capability dimension individually before forming an overall assessment.

## 4. Six Capability Dimensions to Assess

A useful scorecard can include six dimensions:

1. **Configuration and reproducibility:** controllable source code, modules, versions, variables, and dependencies.
2. **Change verification:** traceable plans, tests, policies, approvals, and artifacts.
3. **Governance and ownership:** clearly defined owners, state boundaries, access controls, and accountabilities.
4. **Actual state detection:** drift, compliance, health, and costs are observed.
5. **Protection and recovery:** state, data, keys, and services have backups, restores, and runbooks.
6. **Measurement and improvement:** incidents, lead time, change failures, recovery times, and compliance are tracked.

Never let a high score in one dimension mask a severe risk in another. For instance, strong deployment automation does not compensate for an inability to restore a production database.

## 5. Dimension 1: Reproducible Configuration

Assess whether the repository fully describes the resources and dependencies required to recreate an environment.

Questions:

- Is critical infrastructure managed in code?
- Are configurations modularized by responsibility and lifecycle?
- Are providers, modules, and toolchains version-pinned?
- Do inputs have clear validations, defaults, and data types?
- Are secrets retrieved from appropriate secret management mechanisms?
- Can an environment be provisioned from code into a clean workspace or account?
- Are there undocumented manual resources or exceptions outside IaC?

Evidence may include repositories, provider lock files, module versions, dependency graphs, resource inventories, and results from rebuilding a representative environment.

### Indicators by Level

- Level 1: console operations dominate; scripts and configs are unversioned.
- Level 2: core resources are coded, yet many manual steps or untraceable input variables remain.
- Level 3: modules, versions, and inputs are standardized; changes go through reviews.
- Level 4: periodic environment rebuild checks exist and success rates are measured.
- Level 5: environments rebuild automatically from trusted artifacts; divergence is detected and handled per workflow.

## 6. Dimension 2: Pre-Change Verification

A mature workflow requires multi-layered checks before permitting an apply:

- Configuration formatting and validation.
- Static analysis and module checks.
- Unit or contract tests for module logic.
- Integration tests in appropriate environments.
- Plan/preview showing create, update, replace, and destroy actions.
- Policy-as-code for regions, tags, networking, encryption, and permissions.
- Manual reviews scaled to risk level.
- Approvals tied to specific commits and plans.

A successful plan does not guarantee apply will succeed. Provider APIs, quotas, permissions, networking, and service state can change. Strong verification reduces uncertainty and catches unintended actions before execution.

Evidence to collect:

- Validation and test logs.
- Plan artifacts and plan summaries.
- Policy bundle versions and outcomes.
- Reviewer and approver identities.
- Commit SHAs and target environments.
- Apply outcomes matching approved plans.

### Assessing Verification Depth

| Level | Practice |
|---|---|
| 1 | Changes applied directly; little or no plan review |
| 2 | Basic validation and manual review exist, though inconsistent |
| 3 | Plans, policies, and approvals are mandatory gates for critical changes |
| 4 | Tests and policies have coverage, artifacts have provenance, errors are measured |
| 5 | Continuous risk-based controls, failure-mode testing, and automated blocking of unsafe changes |

## 7. Dimension 3: State, Ownership, and Governance

State is vital for reproducibility. If state is lost, diverged, or managed by multiple tools for the same resource, teams lose track of which resource address maps to which live object.

Assess:

- Does every resource or attribute scope have an authoritative management source?
- Does the state backend enforce encryption, access controls, and locking?
- Are state backups or versioning enabled?
- Are state read and write permissions separated by pipeline or team?
- Are procedures defined for importing, moving, and transferring resources?
- Is there an ownership map for shared resources?
- Are manual changes controlled and reconciled back to the source of truth?
- Do audit logs trace which users and pipelines wrote to state?

State backends must be protected like sensitive data because they can contain configuration details, IDs, and secrets. Do not grant full state read access to every consumer simply to retrieve a few outputs.

High maturity shows when teams can immediately answer who owns a resource, where state lives, who is authorized to apply, and how to recover state if the backend fails.

## 8. Dimension 4: Observing Drift and Runtime State

IaC describes desired state, but actual state can shift after deployment. Operators need visibility into whether resources still conform to configurations, policies, and service requirements.

Capabilities to assess:

- Do refreshes or drift detection run on a schedule?
- Is intentional drift distinguished from uncontrolled changes?
- Do alerts have owners and remediation deadlines?
- Are health, availability, capacity, and application errors monitored?
- Are unexpected public resources, missing tags, or disabled encryption detected?
- Do audit logs identify the source of changes?
- Are costs and utilization tracked to spot idle resources or abnormal spikes?

Not every runtime difference needs automatic reversion. HPAs scaling replicas, controllers updating status fields, or cloud services assigning endpoints may be normal behavior. Teams must know which fields are owned by IaC and which are owned by controllers or runtime systems.

A mature drift process does not just generate reports. It classifies severity, assigns owners, determines remediation paths, and verifies state after resolution.

## 9. Dimension 5: Protecting and Recovering State, Data, and Services

Recoverability must be assessed separately across three layers:

1. **State recovery:** restoring management records so Terraform or the IaC tool continues tracking existing resources.
2. **Data recovery:** restoring business data from backups, snapshots, or replication.
3. **Service recovery:** returning applications, networking, identity, and dependencies to serving state.

Restoring state does not restore a database. Restoring a database does not restore DNS, IAM, networking, or applications. Runbooks must document ordering and dependencies across layers.

### State Recovery

Determine:

- Does the backend support versioning or snapshots?
- Are independent, protected state backups maintained?
- Who is authorized to restore state?
- How is the right state version identified?
- Post-restore, how are remote resources reconciled without unintended create/destroy actions?
- Is state recovery rehearsed in test environments?

A state recovery workflow must halt writers, identify the proper backup, restore per backend guidance, inspect `state list` and remote identities, and run a plan to verify. Never edit state JSON manually as routine practice.

### Data Recovery

Backups must meet business objectives. Define RPO (maximum acceptable data loss) and RTO (maximum acceptable time to restore services or data).

Critical evidence is not just successful backup jobs, but restore tests:

- Backups are accessible and decryptable.
- Restored data retains integrity.
- Applications can read restored data.
- Restore duration meets RTO.
- Recovery points meet RPO.
- Required permissions, keys, and dependencies are available.

### Service Recovery

Services may require restoration in sequence: identity and keys, networking, data foundation, compute/platform, applications, DNS/traffic, and observability. Actual ordering depends on architecture and must be verified via drills rather than just documented.

## 10. Distinguishing Backup, Replication, and High Availability

These three mechanisms serve distinct roles:

| Mechanism | Primary Objective | Limitations |
|---|---|---|
| Backup | Restore to an earlier point in time | May require restore time; backups can fail or be inconsistent |
| Replication | Maintain copies of data elsewhere | Logical errors or accidental deletions can be replicated |
| High availability | Maintain availability when a component fails | Does not necessarily protect against data loss or bad operations |

A database with synchronous replicas still requires backups to recover from logical corruption or accidental deletion. A snapshot may exist yet fail RTO if restoration takes hours. An HA cluster can keep running while serving corrupted data.

High maturity shows in selecting mechanisms based on failure modes, RPO/RTO, and test results.

## 11. Building a Verifiable Scorecard

Each dimension can be scored on a 1–5 scale. Every score must have corresponding evidence.

Example scorecard:

| Capability Dimension | Score | Required Evidence |
|---|---:|---|
| Configuration and reproducibility | 1–5 | Repositories, version pinning, rebuild tests |
| Change verification | 1–5 | CI logs, plans, tests, policies, approvals |
| State and governance | 1–5 | Backend controls, ownership maps, audit logs |
| Drift and runtime | 1–5 | Drift reports, alerts, tickets, health metrics |
| Backup and recovery | 1–5 | Backup history, restore drills, RPO/RTO |
| Measurement and improvement | 1–5 | Trend metrics, postmortems, action tracking |

Do not award a 4 or 5 solely because a workflow is written in documentation. High scores require repeatable evidence across multiple deployments and drills.

Weights can reflect risk. For example, systems handling critical data may weight state/data recovery and access governance higher. No single weighting scheme fits every organization; it must be agreed upon by service owners, the platform team, and security.

### Example Composite Formula

If a composite score is needed to track trends, a weighted average can be calculated:

\[
M = \frac{\sum_{i=1}^{n} w_i s_i}{\sum_{i=1}^{n} w_i}
\]

Where:

- \(s_i\) is the score of capability dimension \(i\).
- \(w_i\) is the agreed weight for that dimension.
- \(M\) is the reference composite score.

A composite score must never mask a critical gap. Blocking conditions can be enforced: if data recovery or access control falls below a minimum threshold, the system cannot be rated at high overall maturity regardless of strong scores elsewhere.

## 12. Example Assessment of a System

Suppose a team manages a web platform with Terraform:

- Networking, VMs, and databases reside in the repository.
- Pull requests run `fmt`, `validate`, and `plan`.
- An engineer can apply to production using personal credentials.
- State resides on a remote backend, though no restore drill has occurred.
- Database backups run daily, never tested for restoration.
- Drift is noticed only when someone runs a plan manually.
- No cost dashboards exist per service.

An illustrative assessment:

| Dimension | Hypothetical Score | Notes |
|---|---:|---|
| Configuration and reproducibility | 3 | Core resources are coded and under version control |
| Change verification | 3 | Plans and reviews exist, but approvals/identities are weak |
| State and governance | 2 | Backend exists, yet apply rights are concentrated on individuals |
| Drift and runtime | 2 | No scheduled drift detection |
| Backup and recovery | 2 | Backups exist, though restores are untested |
| Measurement and improvement | 1 | Lacks cost/quality/recovery metrics |

The lowest scores highlight priority improvements: separating apply identities, enforcing approvals, testing restores, and automating drift detection. Writing more modules might help, but would not fix the highest-impact gaps in this scenario.

## 13. Selecting Metrics to Track Progress

Maturity must be tracked via a balanced set of metrics. Avoid relying on a single metric such as percentage of resources in code.

Sample metrics:

| Metric | Interpretation |
|---|---|
| IaC coverage | Percentage of in-scope resources managed in code |
| Plan review coverage | Percentage of changes with reviewed plans |
| Policy pass rate | Percentage of plans passing policy on the first attempt |
| Drift age | Time from drift detection to resolution |
| Change failure rate | Percentage of changes causing rollbacks, incidents, or hotfixes |
| Mean time to recovery | Average time to recover after an incident |
| Restore test success | Percentage of restore drills meeting criteria |
| RPO/RTO attainment | Percentage of drills or incidents meeting targets |
| Rebuild success rate | Percentage of successful environment rebuilds |
| Cost variance | Difference between estimated and actual costs |

Each metric needs a definition, scope, data source, measurement cadence, and owner. For example, drift age is meaningful only if detection and resolution timestamps are recorded consistently.

Discourage gaming metrics by suppressing incident logging or ignoring minor drift. Metrics must reflect real control effectiveness, not incentivize hiding problems.

## 14. Assessing Recovery Through Drills

An unexecuted runbook is weak evidence of recoverability. Drills should be scheduled based on scope and risk.

Scenarios to test:

- State backend becomes unreachable.
- State is overwritten or needs restoration to an earlier version.
- Database is accidentally deleted or suffers logical data corruption.
- Encryption keys are disabled or decryption permissions are lost.
- Region or availability zone experiences an outage.
- An apply fails mid-way.
- Severe drift occurs from out-of-band operations.
- Pipeline or deployment credentials are compromised and must be revoked.

Each drill must define:

1. Objective and scope.
2. Coordinator and decision-makers.
3. Test data or isolated environment.
4. Entry conditions and success criteria.
5. Detection, recovery, and verification times.
6. Unintended impacts.
7. Lessons learned and improvement actions with owners/deadlines.

Do not start by intentionally breaking production. Use isolated environments, data copies, or fault simulations to validate runbooks. Live-impact drills require dedicated approvals and custom design.

## 15. From Assessment Results to an Improvement Roadmap

An assessment is valuable only when it drives action. Prioritize by risk, frequency, and incident reduction impact.

Sample roadmap:

| Phase | Priority | Expected Outcome |
|---|---|---|
| Step 1 | Inventory resources, owners, and state | Know scope, accountability, and management sources |
| Step 2 | Standardize versions, modules, backends, and secrets | Increase reproducibility, reduce discrepancies |
| Step 3 | Enforce plans, policies, and approvals | Verify changes prior to apply |
| Step 4 | Drift detection and audit trails | Detect and trace changes |
| Step 5 | State/data backups and restore drills | Prove recoverability |
| Step 6 | Metric dashboards and postmortem actions | Track trends and continuously improve |

Everything need not be implemented simultaneously. For systems holding critical data, backups and restore tests may take priority over increasing module coverage. In multi-team environments, ownership and apply permissions may be the most urgent gap.

## 16. Governance: Who Is Accountable for Maturity?

Maturity is a shared responsibility, not solely the duty of the team writing Terraform.

| Role | Typical Responsibility |
|---|---|
| Service owner | Define criticality, SLA/SLO, RPO/RTO, and accept risk |
| Platform/IaC team | Modules, backends, pipelines, policies, and deployment standards |
| Security | Identity, secrets, encryption, policies, and auditing |
| Operations/SRE | Monitoring, incident response, runbooks, and recovery drills |
| Data owner | Backups, retention, restores, and data integrity |
| FinOps | Budgets, allocation, cost variance, and unit costs |
| Reviewer/approver | Evaluate plans and approve changes within authority |

One person may hold several roles in a small team, but accountabilities must be explicit. High-risk changes require appropriate independent checks; change authors should not self-approve actions capable of deleting data or disrupting production.

## 17. Tying Maturity to System Criticality

Not every environment requires the same control depth. A test environment may tolerate longer recovery times and reproducible test data. A payment platform or system storing critical data requires higher verification, protection, and recovery standards.

Classifications can include:

- **Sandbox/dev:** prioritizes speed, cost caps, and cleanup; data is typically reproducible.
- **Staging/pre-production:** mirrors production configuration; used to test migrations, policies, and restores.
- **Standard production:** plan reviews, approvals, backups, monitoring, and runbooks are mandatory.
- **Critical production:** strict access isolation, independent change controls, periodic recovery drills, and stringent RPO/RTO targets.

Maturity expectations should match blast radius and business impact. Avoid applying heavyweight workflows to every resource equally, while always preserving core data protection and identity controls.

## 18. Signs of False Maturity

Certain positive-looking indicators do not prove a mature process:

- Thousands of lines of Terraform without knowing which resources are managed.
- Green pipelines lacking policies or plan reviews.
- Backup jobs succeeding without ever running a restore.
- Dashboards where alerts lack owners or go unhandled.
- Approvals clicked without approvers inspecting actual plans.
- State backends where everyone shares credentials.
- Standardized modules while the console is still used for direct edits.
- Runbooks stored somewhere nobody knows or never tested.
- Cost estimates never compared against actual billing.

Assessments should ask "How can this be proven?" rather than simply "Do we have this?"

## 19. Periodic Assessment Workflow

An assessment cycle can follow this sequence:

1. Select the system and define the resource scope.
2. Identify owners, criticality, and recovery requirements.
3. Gather repository, pipeline, state backend, policy, and monitoring evidence.
4. Score each dimension against the agreed rubric.
5. Record unverified areas as gaps rather than assuming compliance.
6. Identify high-impact failure modes.
7. Select targeted improvement actions with owners and deadlines.
8. Establish baseline metrics and the next review date.
9. Re-examine results after changes or drills.

Assessment outputs should include per-dimension scores, evidence, risks, exceptions, actions, and the next review date. Never record only a composite number without explanation.

## 20. Common Mistakes

**Measuring maturity by IaC coverage percentage.** Coded resources are not necessarily well-verified, access-controlled, or recoverable. Use multiple capability dimensions.

**Scoring based on documentation.** Processes can exist on paper without running in practice. Require logs, artifacts, tests, and restore evidence.

**Equating successful backups with successful recovery.** Only restore drills prove data can be read, decrypted, and used.

**Lumping state, data, and service recovery together.** Three layers have distinct dependencies and recovery procedures. Build separate runbooks and verify sequence.

**Using composite scores to hide critical gaps.** A high-scoring system might still fail to restore a database. Enforce minimum thresholds for critical capabilities.

**Tracking too many metrics without owners.** Big dashboards that drive no decisions add noise. Pick metrics tied to concrete risks and actions.

**Assessing only once.** Maturity shifts with architecture, teams, policies, and usage. Reassess periodically and after major incidents.

**Running drills without tracking action items.** Discovered flaws will repeat without owners, deadlines, and remediation verification.

**Applying identical standards to every environment.** Control rigor should match blast radius, data sensitivity, and service goals. Use environment and criticality tiers.

## 21. Key Takeaways

IaC maturity is demonstrated through reproducibility, verifiability, governance, observability, and recoverability. Assessments must rely on operational evidence: plan and policy outcomes, commit-bound approvals, state controls, drift records, audit logs, backup histories, and restore drills.

Score each capability dimension individually, enforce minimum thresholds for critical risks, and use metrics to track trends. Above all, prove three distinct capabilities: state recovery to maintain resource control, data recovery to protect business continuity, and service recovery to restore operations. From verified gaps, build a roadmap with owners and deadlines, then reassess after each improvement cycle.
