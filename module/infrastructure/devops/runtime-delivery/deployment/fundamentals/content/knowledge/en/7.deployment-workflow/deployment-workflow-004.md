# Risk Review and Impact-Based Approval

Every deployment has the potential to alter system behavior. A small UI update might affect only a single page; a schema change can affect multiple services; rotating credentials in the wrong order can cause the entire application to lose connectivity. Therefore, the deployment workflow must assess risk before changes enter the target environment and determine an approval level proportional to the potential impact.

**Risk review** is the process of identifying what could go wrong, assessing likelihood and consequences, and selecting mitigations. **Deployment approval** is the decision on whether to authorize executing the change within the defined scope, timing, and conditions. Approval must be grounded in evidence and the residual risk remaining after controls are applied.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, this approach helps teams balance release velocity with reliability. Low-impact changes can flow through a predefined automated process; changes capable of causing outages, data loss, or security exposure require deeper review, accountable owners, and explicit stop conditions.

## 1. What is deployment risk?

Deployment risk is the likelihood that a change causes an unintended outcome while introducing the new version or during the post-release period. Risk can appear across multiple layers:

- **Application:** logic bugs, startup failures, increased latency, memory leaks, or runtime incompatibility.
- **Data:** failed migrations, data loss, data corruption, or incompatibility between schema and application version.
- **Configuration and secrets:** wrong endpoints, missing permissions, expired credentials, or secret exposure.
- **Infrastructure and networking:** insufficient capacity, DNS failures, firewall, TLS, storage, or unprovisioned resources.
- **Dependent services:** internal APIs or external providers becoming slow, failing, or changing contracts.
- **Security and privacy:** expanded access permissions, misconfigured policies, or data leakage.
- **Operations:** inability to detect errors, inability to recover quickly, or no on-call responder available.
- **Business:** failed transactions, miscalculated fees, loss of customer serviceability, or revenue impact.

Not every risk means a failure will definitely occur. Risk assessment helps the team understand likelihood and consequences so they can decide how much control is needed.

Three concepts should be distinguished:

- **Incident:** an event that has already occurred and is currently impacting the service or users.
- **Risk:** the likelihood of a future event occurring together with its consequences.
- **Problem:** the root cause or underlying condition that needs resolution to prevent recurring incidents.

Pre-deployment review focuses on risk. When a risk turns into an incident, the team transitions to incident response and service recovery procedures.

## 2. Evaluate both likelihood and impact

A change may have a low probability of failure yet massive consequences. Conversely, a minor bug may occur easily yet affect only a secondary feature. Therefore, do not ask only “what is the chance of failure?”—also consider the consequences if failure happens.

### Likelihood of occurrence

Likelihood does not have to be expressed as an exact percentage. Teams can classify it qualitatively based on factors such as:

- Complexity and scope of the change.
- Number of affected components or dependent teams.
- Novelty of the technology, library, or deployment method.
- Quality and coverage of testing.
- Failure history of the component or similar types of changes.
- Similarity between staging and production.
- Reliability and reproducibility of the automated process.
- Uncertainty around configuration, data, or external services.

A change applied many times via a stable pipeline generally carries lower uncertainty than a novel change lacking integration tests or relying on manual steps.

### Impact severity

Impact must be assessed by actual consequences to the system and users:

- Number of users, tenants, regions, or services affected.
- Degree of degradation: a minor feature, a business workflow, or the entire service.
- Potential for data loss, corruption, or inaccessibility.
- Impact on security, privacy, and compliance.
- Financial damage or transaction disruption.
- Time required to detect and recover.
- Potential blast across dependent systems or other customers.

Impact does not depend solely on instance count. A shared service used by many applications can create a large impact even if only one component is changed.

### Blast radius

Blast radius describes the extent of systems or users that could be affected if a change fails. It can be bounded by:

- Canary deployment on a subset of instances.
- Shifting a small percentage of traffic.
- Enabling a feature only for internal groups or a single tenant.
- Deploying region by region or cluster by cluster.
- Restricting access permissions and the scope of data allowed to change.

Limiting blast radius helps teams gather early signals before expanding. However, it does not eliminate global risk if the change touches a shared database, shared credentials, or a critical platform service.

## 3. Consider reversibility and detectability

Beyond likelihood and impact, two factors heavily influence approval decisions: reversibility and detectability.

### Reversibility

An easily reversible change generally carries lower operational risk than an irreversible one. For example:

- Disabling a feature flag is typically fast with minimal impact.
- Shifting traffic back to an old version is possible if old artifacts are retained.
- Restoring a configuration file can be simple if the old version remains compatible.
- Dropping a database column after data has been purged may be irreversible.
- Sending emails or executing real payments may have non-retractable side effects.

Do not equate application rollback with data rollback. Reverting an old image does not automatically restore written data or schema changes. For hard-to-reverse changes, prepare a migration plan, backups, restore verification, and a roll-forward plan if returning to the prior state is not possible.

### Detectability

An error easily spotted by health checks, logs, metrics, or business tests can be addressed earlier. A silent error that appears only in end-of-day reports or corrupts data without triggering alerts may persist long before being noticed.

Teams should ask:

- Are there metrics or logs showing whether the change is causing errors?
- Can errors be attributed to the new version or configuration?
- Are there synthetic checks for critical business flows?
- Can errors be tracked by tenant, region, version, or traffic percentage?
- Who receives alerts and within what timeframe?
- Are there automatic thresholds to stop rollout or reduce traffic?

If errors are hard to detect, improve observability or narrow the deployment scope before approving.

## 4. Classify risk levels

A practical approach is using a likelihood-and-impact matrix for initial classification. Each organization can tailor the criteria, but should maintain a consistent convention so teams share a common understanding of risk levels.

Example qualitative scale:

| Level | Likelihood | Impact |
|---|---|---|
| Low | Unlikely to occur; process is proven | Minor, localized impact and easily recoverable |
| Medium | Some uncertainty or notable changes | May affect a business flow or a group of users |
| High | Many new elements, complex dependencies, or insufficient testing | May disrupt critical services, corrupt data, or affect many customers |
| Critical | Likelihood or consequences require special controls | May cause major data loss, security incident, widespread outage, or significant legal/financial consequences |

Illustrative matrix:

| Likelihood \ Impact | Low | Medium | High | Critical |
|---|---|---|---|---|
| Low | Low | Low | Medium | High |
| Medium | Low | Medium | High | High |
| High | Medium | High | High | Critical |
| Very high | Medium | High | Critical | Critical |

This matrix is only an example to align discussion, not a universal standard for every organization. Teams must adjust it according to service criticality, compliance obligations, recovery requirements, and the organization's accepted risk appetite.

Do not let scores obscure a risk with severe consequences. For example, the likelihood of leaking an encryption key may be rated low, yet the consequence still warrants security approval and dedicated controls.

## 5. Factors that increase or decrease risk

The following checklist helps evaluate a specific change:

| Factor | Risk increases when | Risk decreases when |
|---|---|---|
| Change scope | Touches multiple services or business flows | Isolated change with clear boundaries |
| Data | Destructive migrations or large conversions | Backward-compatible changes with verified restore |
| Dependencies | Unstable external APIs or shared services | Verified contracts and availability |
| Testing | Lacks integration tests or representative data | Automated tests and business validation exist |
| Deployment | Manual steps, non-repeatable actions | Automated, reproducible pipeline |
| Observability | Missing relevant metrics or alerts | Health checks, tracing, and stop thresholds exist |
| Recovery | No prior artifact or hard-to-restore data | Rehearsed rollback/roll-forward |
| Timing | Coincides with peak load or low on-call coverage | Appropriate window and assigned owners |
| Compatibility | Old and new versions cannot coexist | Transition compatibility strategy is in place |
| Permissions and security | Expands privileges or modifies critical secrets | Least privilege, auditing, and independent verification |

Assessment must not rely solely on changed line count. One line of DNS, IAM, or database endpoint configuration can affect more systems than a large stateless UI change.

## 6. Choose approval level by impact

The purpose of approval is to ensure appropriate accountable people have reviewed the risks and required evidence. Approval level should be proportional to impact and uncertainty.

### Low-risk changes

Examples:

- Static content or UI fixes not affecting data.
- Minor tested library updates that do not alter contracts.
- Log level adjustments within defined bounds.
- Redeploying an already approved artifact to recover a failed instance.

An appropriate handling model is policy-based pre-approval, automated pipeline checks, and audit logging. There is no need for a manual meeting for every change if conditions are clear and controls are verified.

### Medium-risk changes

Examples:

- Changing an internal API with known consumers.
- Adjusting timeouts, connection pools, or caches.
- Routing configuration changes scoped to a single service.
- Library upgrades affecting runtime with compatibility tests passed.

Usually requires a technical reviewer or service owner to review the plan, test evidence, impact scope, and recovery plan. Can use canary or phased rollout with monitoring criteria.

### High-risk changes

Examples:

- Schema migrations affecting multiple services.
- Changing shared database endpoints, credentials, or encryption keys.
- Modifying authentication, authorization, network policies, or TLS trust.
- Platform or runtime upgrades across multiple workloads.
- Changes capable of affecting multiple tenants or core transaction flows.

Requires review by relevant owners such as service owner, data owner, platform/operations, or security. The plan should define dependencies, deployment sequence, blast-radius limits, stop criteria, recovery plan, and on-call staff during the change.

### Critical-impact changes

Examples:

- Operations capable of causing data loss or breaking recoverability.
- Security changes that could grant broad access.
- Changes to critical systems affecting many services or customers.
- Irreversible migrations or large-scale data conversions.
- Changes carrying regulatory, audit, or special approval obligations.

Requires approval under the organization's major-change process, with clear accountability and recovery evidence. May require a communication plan, deployment window, independent observer, and mandatory stop conditions.

The examples above are directional only. The organization must specifically define who holds approval authority, which levels require multi-party review, and which change types are exempt from manual approval under policy.

## 7. Who participates in review and approval?

Which roles need to participate depends on which parts of the system are affected. Not every change requires every group.

| Role | Responsibility in review |
|---|---|
| Change author | Describes goal, scope, deployment method, tests, and recovery |
| Technical reviewer | Inspects design, source code, compatibility, and test quality |
| Service owner | Evaluates impact on the service, users, and SLOs |
| Data owner/DBA | Reviews schemas, migrations, backups, integrity, and data recovery |
| Platform/Operations | Evaluates infrastructure, capacity, rollout, observability, and operability |
| Security | Reviews access rights, secrets, certificates, attack surface, and security requirements |
| Change approver | Confirms the change complies with policy and may proceed under stated conditions |
| Incident commander or on-call | Coordinates if the change causes an incident or requires halt/recovery |

One person can hold multiple roles on a small team if policy permits. For high-risk changes, enforce reasonable separation of duties so the change author does not self-approve all critical controls of their own change.

Approval does not transfer full responsibility from the executor to the approver. The executor remains responsible for following the plan, stopping when conditions no longer hold, and reporting deviations.

## 8. Evidence required prior to approval

A good approval request helps reviewers understand what will change, how far the impact reaches, and how the team will detect or handle failures.

Information typically needed:

1. **Goal and rationale:** problem to solve, benefits, and why deploy now.
2. **Scope:** services, artifacts, environments, tenants, regions, or user groups involved.
3. **Version identity:** commit, artifact digest, configuration revision, and corresponding migrations.
4. **Dependency analysis:** databases, internal APIs, external services, infrastructure, and affected teams.
5. **Risk assessment:** likelihood, impact, blast radius, reversibility, and residual risk.
6. **Test results:** build, unit/integration tests, security tests, compatibility checks, and business tests.
7. **Deployment plan:** sequence, rollout strategy, change window, and executors.
8. **Observability plan:** health checks, metrics, logs, dashboards, alerts, and stop thresholds.
9. **Recovery plan:** rollback or roll-forward, backups, restore verification, and trigger conditions.
10. **Communication and coordination:** on-call contacts, stakeholders, notification method, and incident channel.

Evidence should be proportional to impact. A minor change might only need a link to a green pipeline and a scope description. A major migration requires a data plan, restore verification, and data owner sign-off.

### Approval must be bound to the exact change

Approvals must reference the specific artifact, digest, commit, configuration, or plan. If after approval the team swaps the artifact, modifies the migration, alters scope, or shifts timing in a way that changes risk, the request must be re-reviewed.

A generic “Approved” button without recording versions or scope makes it difficult to prove exactly what was authorized.

## 9. Risk review and approval workflow

A workflow can follow these steps:

1. **Register the change:** the author records goal, scope, artifact, and environment.
2. **Classify:** determine change type, impact level, and policy requirements.
3. **Analyze risk:** evaluate likelihood, impact, dependencies, blast radius, detectability, and reversibility.
4. **Select mitigations:** additional tests, canary, backups, traffic limits, or recovery plans.
5. **Gather evidence:** attach pipeline results, digest, tests, dashboards, and plans.
6. **Approve:** authorized approvers review residual risk and execution conditions.
7. **Execute via pipeline:** re-verify conditions, deploy in order, and record results.
8. **Monitor post-deployment:** compare metrics against defined thresholds.
9. **Close the change:** confirm outcomes, save audit trail, and record deviations or lessons learned.

~~~mermaid
flowchart TD
    A["Change proposal"] --> B["Define scope and artifact"]
    B --> C["Analyze likelihood, impact, and recoverability"]
    C --> D["Select mitigations"]
    D --> E["Gather evidence"]
    E --> F{"Required approval level?"}
    F -->|Low: automated policy| G["Automated checks"]
    F -->|Medium/High| H["Reviewer and owner review"]
    F -->|Critical| I["Major change approval"]
    G --> J{"Conditions met?"}
    H --> J
    I --> J
    J -->|No| K["Add controls or reject"]
    K --> C
    J -->|Yes| L["Deploy per plan"]
    L --> M["Monitor and verify"]
    M --> N{"Metrics stable?"}
    N -->|No| O["Stop rollout or recover"]
    N -->|Yes| P["Close change and store evidence"]
~~~

Not every change needs a long manual process. For low-risk changes, many steps can be automated and approval policies can be predefined. For high-risk changes, the pipeline should pause at a control gate until proper approval is granted.

## 10. Binding approvals to CI/CD gates

CI/CD can automatically check many conditions before allowing a change to proceed:

- Artifact is built from an authorized revision.
- Build and tests pass.
- Security scan results meet policy.
- Artifact has a valid digest and provenance.
- Migrations pass compatibility rules.
- Manifests and configurations are valid.
- Rollout plan includes readiness and health checks.
- On-call responders and dashboards match the impact level.

An approval gate should check both **change identity** and **condition state**. If an artifact was approved but the pipeline subsequently pulls a different tag, the prior approval no longer guarantees identical deployment content.

Gates can be organized by stage:

| Stage | Control question | Evidence |
|---|---|---|
| Pre-build | Is the revision valid and within allowed scope? | Commit, review, branch policy |
| Post-build | Does the artifact meet quality and security requirements? | Tests, scan, digest, provenance |
| Pre-production | Is residual risk accepted? | Risk review, approval record, rollout plan |
| During rollout | Does the system continue meeting thresholds? | Readiness, error rate, latency, business metrics |
| Post-rollout | Do actual outcomes meet objectives? | Smoke tests, dashboard, audit record |

Automated gates do not replace human judgment in situations requiring business evaluation or risk acceptance. Conversely, manual approval does not replace technical checks that the pipeline can execute consistently.

## 11. Set stop conditions and recovery criteria before deployment

Before starting, the team must define when to halt a rollout. Deciding only after errors appear can delay response or spark debate over severity while the system is actively impacted.

Examples of stop conditions:

- Error rate exceeds a defined threshold over a time window.
- p95 or p99 latency increases beyond acceptable bounds.
- New instances fail readiness checks.
- Failed transaction volume spikes abnormally.
- Queue depth or replication lag climbs continuously.
- Data validation detects discrepancies.
- Security alerts or authentication errors appear.
- A critical dependent service stops responding.

The recovery plan must clearly state:

- Who has authority to stop the rollout.
- How to halt creating instances or shift traffic.
- Which prior artifact/config revision is the stable baseline version.
- Whether direct rollback is possible or roll-forward is required.
- How modified data is handled.
- What must be verified before reopening traffic.

If the change includes a destructive migration or irreversible transactions, the team must define a dedicated data recovery plan. Do not write “rollback on error” without specifying what to roll back, with which tool, and whether the data is compatible.

## 12. Example: assessing and approving a database schema change

Suppose a team needs to add a new status field to the orders database to support a payment workflow. The new application version will write this field, while the old version continues running during a rolling deployment.

**Risk identification:**

- The new schema might break the old application if constraints change or old fields are dropped.
- The migration could lock tables and increase latency.
- Some workers or reports might not yet recognize the new field.
- Existing data might lack an appropriate default value.
- Application rollback does not automatically delete or revert written data.

**Mitigations:**

- Use the expand-and-contract strategy.
- Add the field in a backward-compatible manner.
- Test the migration on representative data.
- Measure execution duration and locking impact.
- Deploy an application capable of reading both old and new states during transition.
- Monitor write errors, read errors, and data discrepancies.
- Remove the old structure only in a separate change once no consumers use it.

**Approvals:**

The service owner confirms the impact on order flows; the data owner or DBA confirms the migration and recovery plan; platform/operations confirms capacity, rollout, and monitoring. If the change involves sensitive data or access policies, security participates in the review.

**Execution conditions:**

- Migration has been tested with measured results.
- New artifact has an identified digest.
- Compatibility tests with the old version pass.
- Dashboards and stop thresholds are ready.
- Deployment owner and on-call responder are assigned.

After rollout, the team verifies data and business flows before proceeding to the schema contract step. If errors occur, they can stop the rollout and restore a compatible application; data migration is handled under its separate plan.

## 13. Example: changing a payment service endpoint

An endpoint change may look tiny in a configuration file yet directly affect financial transactions. The team must evaluate:

- Whether the new endpoint belongs to sandbox or production.
- Whether TLS certificates and DNS are valid.
- Whether credentials are provisioned for the right environment.
- Whether API and webhook contracts are compatible.
- Whether a small percentage of traffic or canary can be used.
- Whether transactions sent to the old endpoint are fully reconciled.
- If switching back to the old endpoint, how in-flight transaction states are resolved.

This typically requires review by the service owner and operations team; if credentials, permissions, or payment data are affected, security and relevant business owners are needed. Approval must tie to the specific endpoint, credential revision, and reconciliation plan, while strictly omitting secret values from the approval request.

## 14. Handling emergency changes

Situations arise where rapid changes are needed to resolve an outage or an actively exploited vulnerability. An emergency process may shorten certain steps, but still requires bounded permissions and recorded decisions.

An emergency process should:

1. Document the incident or reason requiring an immediate change.
2. Define the minimal scope of change needed to reduce impact.
3. Have a technical owner and an authorized approver under policy.
4. Perform rapid checks suited to the available time and urgency.
5. Use a traceable pipeline or auditable actions, avoiding unrecorded changes.
6. Monitor closely after applying.
7. Conduct a post-change review to complete evidence and evaluate residual risk.

Emergency changes must not become a routine shortcut to bypass controls. The organization should clearly define what qualifies as an emergency, who has approval authority, and the deadline for completing post-deployment review.

## 15. Common misconceptions

**“Few lines of code changed means low risk.”** Scope and consequences matter more than line count. A DNS, IAM, or schema change can have broad impact.

**“A green pipeline means zero risk.”** Tests only cover conditions that were tested. External dependencies, production data, and behavior under load can still pose residual risk.

**“Every production change needs the same approval level.”** Approval level should match impact and uncertainty. A uniform process slows down small changes without increasing control over major ones.

**“The approver bears all responsibility.”** The executor remains responsible for following the plan and stopping if conditions change. Approvers confirm risk within the presented scope.

**“We have rollback so we can accept any risk.”** Rollback may not reverse data, transactions, or external effects. Actual recoverability must be verified.

**“Approval applies to any artifact with the same version.”** Approval must bind to the specific digest, config, migration, and scope. Changing those elements may require re-review.

**“Emergency changes don't need an audit trail.”** Every production change requires traceability. Emergency processes may reduce pre-deployment steps, but must still record the rationale, approver, and outcome.

## 16. Pre-deployment authorization checklist

Before approving, reviewers should be able to answer:

- Are the change goal and scope clear?
- Which services, data, configurations, and user groups are affected?
- Have likelihood, impact, and blast radius been evaluated?
- Are there security, privacy, or compliance risks?
- Are artifact, commit, digest, and migration precisely identified?
- Which tests ran and what untested limitations remain?
- Are any dependencies unready or incompatible?
- Are mitigations sufficient to bring residual risk to an acceptable level?
- Have the appropriate authorized stakeholders reviewed the change?
- Are concrete rollout, monitoring, stop condition, and recovery plans in place?
- Are the executor, on-call responder, and communication channel identified?
- Is the approval bound to the exact deployment version and scope?

After deployment, the team must record:

- The actual artifact/config revisions applied.
- Start time, end time, and rollout scope.
- Health check and business test results.
- Operational metrics compared against agreed thresholds.
- Deviations from plan and any stop or recovery decisions taken.
- Who confirmed completion and lessons to feed back into the process.

## 17. Connecting risk assessment to the deployment lifecycle

Risk review and approval are not separate from deployment engineering. They depend on artifacts, configurations, data, dependencies, target environments, rollout strategies, and observability. Every approval decision must attach to a specific change with verifiable execution conditions.

When approval levels match impact, teams can move quickly on well-tested changes while dedicating deeper review to changes with large or hard-to-reverse consequences. Pipelines supply repeatable evidence; service owners and domain teams evaluate impact; authorized approvers accept residual risk; observability systems confirm post-deployment outcomes.

This practice makes releases accountable and traceable. Teams know who decided, based on what evidence, which conditions must hold during deployment, and when to stop or recover to protect services, data, and users.
