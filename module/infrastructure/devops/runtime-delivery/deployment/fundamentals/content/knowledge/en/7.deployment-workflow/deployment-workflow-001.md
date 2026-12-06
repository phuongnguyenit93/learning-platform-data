# Defining Change Requirements, Scope, and Success Criteria

A deployment request often begins with a proposal such as “update the service,” “upgrade the database version,” or “enable a new feature.” These brief descriptions are not enough for the team to know precisely what needs to change, which components are affected, where the risks lie, and when the release can be declared successful.

Before building an artifact or running a pipeline, the proposal must be turned into an actionable and verifiable change plan. That plan should describe the goal, scope, impact, prerequisites, success criteria, monitoring approach, and recovery plan. When these elements are agreed upon, the team can choose an appropriate deployment workflow and prevent unexpected scope creep.

## 1. Start from the need and desired outcome

A **change request** describes the problem to solve or the outcome to achieve. It should explain why the change is valuable, who is affected, and what will be different after the release.

A good request answers the following questions:

- What is the current problem or opportunity?
- Who is experiencing the issue: users, customers, the operations team, or dependent systems?
- How is the current behavior operating?
- What is the desired outcome after the change?
- Why does this need to be done at this time?
- Are there any regulatory, security, contractual, timing, or operational constraints?

For example, “upgrade the payment API” only describes an activity. A clearer request might be: “Upgrade the payment gateway connector library to continue receiving security support, while preserving transaction creation, refunds, and reconciliation for existing merchants.” This phrasing states both the motivation and the behaviors that must be preserved.

It is important to distinguish between the **proposed solution** and the **desired outcome**. The need might be to reduce response time, while the proposed solution is to increase the number of workers. During impact analysis, the team must verify whether the solution actually addresses the need and whether it introduces new risks.

## 2. Record the current state and baseline

You cannot evaluate a change without knowing the state prior to the change. A baseline is the set of information used as a reference point for comparing before and after a release.

Depending on the type of change, a baseline may include:

- Application version, artifact digest, runtime, and dependencies.
- Component diagram, endpoints, data flows, and dependent connections.
- Current configuration, config revision, secret version references, and feature flags.
- Instance count, capacity, resource limits, and traffic distribution method.
- Schema state, migration level, data size, and most recent backup.
- Error rate, latency, throughput, saturation, and relevant business metrics.
- Alert status, open incidents, and concurrent maintenance tasks.

A baseline does not have to be a long report. You can store a configuration snapshot with secrets stripped out, metadata query results, dashboards for a representative time range, and the current artifact identifier. What matters is being able to retrieve this reference point when comparison or investigation is needed.

Choose a baseline time window that matches the operational cycle. A system with traffic that varies strongly by hour or day should be compared against the same time window or adjusted for seasonality. You should not compare a peak hour after a release with an off-peak hour before the release and conclude that the change increased load.

## 3. Define the scope of the change

Scope defines exactly what will be changed during the deployment. Scope should describe both what is included and what is excluded so that everyone shares the same boundaries.

### In scope

You can specify:

- Services, modules, APIs, workers, or infrastructure components to be updated.
- Artifacts, packages, images, versions, or commits to be deployed.
- Target environments and regions for deployment.
- Configurations, feature flags, permissions, or secret references that need to change.
- Related schemas, data, or migration jobs.
- User groups, tenants, or traffic percentages exposed to the change.
- Checks, dashboards, and alerts that need to be added.

### Out of scope

Document items that are not part of this change, especially when they could easily be misunderstood as part of the request. For example: updating the API without changing the schema; deploying the new service without shifting traffic; enabling a feature for a pilot tenant without opening it to all customers.

A good scope is specific enough to identify the files, resources, services, and behaviors that will be impacted. Avoid descriptions such as “update the entire platform” without a component list or clear boundaries.

Scope can be described using a table:

| Item | In scope | Out of scope |
|---|---|---|
| Application | Orders API version 4.8 | Reporting API |
| Environment | Primary region staging and production | Disaster recovery region |
| Data | Add nullable column and backfill | Drop old column |
| Users | 5% canary traffic then expand | Other internal pilot tenants |
| Integrations | Payment gateway sandbox in staging | Changes to vendor contracts |

Scope should be updated if new dependencies or emerging requirements are discovered. Changing the scope can alter risk estimates, test plans, deployment duration, and who needs to be involved in decisions.

## 4. Analyze impact and dependencies

A change in one component can affect many other components. Before deploying, trace the dependency flow from the changed component to where data is received or produced.

Common impact areas to review include:

- **Application:** API contracts, workers, schedulers, background jobs, client versions.
- **Data:** schemas, migrations, indexes, transactions, legacy data, and compatibility.
- **Infrastructure:** compute, network, DNS, load balancers, storage, and quotas.
- **Security:** identities, roles, permissions, secrets, certificates, and trust boundaries.
- **Integrations:** databases, queues, payment providers, email, webhooks, and external APIs.
- **Users:** user journeys, segments, tenants, regions, and client versions.
- **Operations:** monitoring, alerts, logs, traces, backups, runbooks, and on-call schedules.

An impact matrix helps make the dependency scope clear:

| Component | Relationship to change | Needs verification |
|---|---|---|
| Orders API | Component being updated | Startup, API contract, and latency |
| Database | Stores order state | Schema compatibility, migration, and rollback |
| Payment gateway | External service called | Credentials, timeouts, and test transactions |
| Message broker | Publishes order events | Message schema, retries, and consumer compatibility |
| Web client | Calls API and displays results | Version compatibility and ordering journey |

You must also check the reverse direction: which components depend on the API or schema about to change? An API may still serve new client versions while breaking older clients that have not yet been updated. A message producer may emit a new payload while an old consumer does not yet understand the new field.

For external dependencies, document the owner, endpoint, rate limits, maintenance windows, and how to contact them if that service has an incident. Do not assume an external system is always available just because a test environment connected successfully.

## 5. Assess risk before choosing the deployment approach

Risk is the likelihood of an unwanted event occurring together with its severity of impact. Risk assessment should be based on actual impact, blast radius, and the ability to detect or recover.

Useful questions include:

- If the deployment fails, which users are affected and for how long?
- Could data be lost, duplicated, or corrupted?
- Does the change affect authentication, authorization, or security boundaries?
- Can old and new versions run concurrently?
- Are there incompatible schema or message format changes?
- Are there dependencies that cannot be rolled back or have external side effects?
- Are there enough metrics, logs, and traces to detect errors quickly?
- Can impact be limited with canary, feature flags, or traffic splitting?
- Does the expected recovery time meet service objectives?

Risk can be scored by probability and impact, though scores only support prioritization. An infrequent event that causes data loss cannot be dismissed just because its probability is low. Document assumptions, worst-case impact, mitigations, and who accepts the residual risk.

Example qualitative classification:

| Level | Characteristics | Common controls |
|---|---|---|
| Low | Small scope, easily reversible, no critical data changes | Automated pipeline, smoke tests, and basic monitoring |
| Medium | Affects a single service or user group, has dependencies | Staging, integration testing, phased rollout, and assigned owner |
| High | Affects multiple services, critical data, or security | Rehearsal, appropriate approvals, canary, guardrails, and verified recovery plan |
| Very high | May cause major outage, data loss, or hard-to-reverse impact | In-depth review, coordination plan, deployment window, and clear governance decisions |

Complexity does not depend solely on the number of lines of code. A single-line change in an IAM policy or DNS can impact the entire system. Conversely, a large change in an isolated component can be low risk if it is thoroughly tested and can be quickly replaced.

## 6. Identify prerequisites and constraints

Prerequisites are conditions that must be true before starting or before moving to the next phase. They help prevent a pipeline from deploying into an unsafe state.

Examples:

- The artifact has been built, signed or checksum-verified, and has traceable provenance.
- Required test suites pass and there are no release-blocking defects.
- The target environment is correct, has sufficient capacity, and has no conflicting changes.
- Secrets, certificates, permissions, and network rules are ready.
- Backups or snapshots are complete and restorable as required.
- Migrations have been rehearsed on representative data.
- Old and new application versions are compatible during the rollout phase.
- On-call responders, service owners, and communication channels are ready.
- Maintenance windows, vendor limits, or business requirements are satisfied.

Constraints may include maximum allowed downtime, load limits, deployment ordering across services, retention period for the old version, blackout windows when releases are prohibited, or compliance requirements.

Convert critical prerequisites into automated checks wherever possible. For example, a pipeline can verify the artifact digest, check migration status, evaluate quotas, and block if the environment is wrong. Conditions requiring human judgment must have an accountable owner and clear evidence.

## 7. Write measurable success criteria

**Success criteria** define what evidence allows concluding that a change achieved its goal. Criteria must be specific, measurable, time-bound, and have pass/fail thresholds.

Avoid statements like “the application runs normally” or “no issues.” Describe precisely what to observe, over what time period, and from which data source.

A criteria set typically has four categories:

### Technical criteria

- Artifact and version match the approved candidate.
- All target instances reach readiness within the specified time.
- Error rate and latency do not exceed guardrails.
- CPU, memory, connection pools, and queue lag remain within limits.
- Critical dependencies are reachable.
- Logs, metrics, traces, and alerts are functioning.

### Functional and data criteria

- API contracts and critical user journeys work properly.
- Migrations complete and data meets reconciliation checks.
- No messages are lost or processed twice outside policy.
- Access permissions and security behavior match requirements.
- Supported client versions remain compatible.

### Business criteria

- Users can complete critical tasks.
- Transaction success rate does not drop beyond the threshold.
- Calculated values, order states, or report outputs are accurate.
- Target metrics improve or at least do not degrade unexpectedly.

### Operational criteria

- Runbooks and support procedures are ready.
- Alerts route to the right on-call team.
- The running version and config revision can be identified.
- Plans to stop rollout, roll back, or forward-fix are ready.

Example criteria for an Orders API change:

| Criterion | Illustrative threshold | Verification source | Window |
|---|---|---|---|
| Correct artifact | Digest matches candidate | Deployment record | Before and after deploy |
| Readiness | 100% of target replicas Ready | Orchestrator | Within 5 minutes |
| HTTP 5xx | Increase no more than 0.5 percentage points over baseline | Metrics | 15-minute canary |
| p95 latency | Not exceeding 400 ms | APM dashboard | 15-minute canary |
| Order creation | Valid test transaction completes and data is consistent | Synthetic test and DB verification | After each batch |
| Payment success | Drop no more than 1 percentage point vs. baseline | Business metrics | 30 minutes or sufficient samples |
| Alerting | Test alert reaches the right on-call group | Alert test record | Before promotion |

The numbers above are only examples to illustrate how to write criteria. Each service needs thresholds chosen based on its SLOs, baseline, traffic characteristics, and risk level. A fixed observation window may not be enough if traffic is low; both minimum duration and required sample size should be specified.

## 8. Distinguish acceptance criteria, guardrails, and stop conditions

These three types of conditions serve different decisions:

- **Acceptance criteria:** the outcomes required to confirm that the change request has been fulfilled.
- **Guardrail:** limits that protect service quality or users during rollout, such as error rate, latency, payment success, or queue lag.
- **Stop condition:** signals that force the team to halt or pause the rollout, such as critical errors, loss of data integrity, breached guardrails, or inability to determine system state.

For example, suppose the goal of a change is to reduce p95 latency from 500 ms to under 400 ms. An acceptance criterion might require p95 below 400 ms after a sufficient number of requests in the evaluation period. Guardrails require HTTP 5xx not to increase by more than 0.5 percentage points and payment success not to drop by more than 1 percentage point. A stop condition triggers immediately if transactions are recorded with incorrect amounts or data is lost.

A change might not yet meet its improvement goal while still not breaching any guardrail. In that case, the team decides whether to continue testing, stop to optimize, or decline to release depending on the goal. Conversely, if a guardrail is violated, you should not proceed just because another metric looks better.

## 9. Plan rollout, verification, and recovery

Once the requirements and risks are understood, choose a suitable deployment strategy. Common options include:

- **Rolling deployment:** replaces instances in batches; requires compatibility between old and new versions during the transition.
- **Blue-green:** deploys a new environment alongside the old one, verifies it, then shifts traffic; requires managing shared data and sessions.
- **Canary:** exposes the new version to a small percentage of traffic, evaluates guardrails, then expands.
- **Feature flag:** deploys code first and enables the feature by user group or condition.
- **Maintenance window:** pauses or restricts the service during an announced window when continuous deployment is not possible.

The plan should state the order of operations, expected duration, executor, verification signals, and decision at each point. For example, do not proceed to expanding traffic until the canary passes readiness, smoke tests, and guardrails within the defined observation window.

The recovery plan should answer:

- When do we stop the rollout?
- Who has decision authority and who executes?
- How do we roll back: shift traffic, turn off a flag, restore an artifact, or restore data?
- Are any changes irreversible?
- Is the old version compatible with data written by the new version?
- How do we verify the service has returned to a stable state?
- If rollback is unsafe, what forward-fix or impact-mitigation options exist?

Rollback is not always just putting the old binary back. Data migrations, side effects with external providers, issued tokens, or sent messages may not be undoable. These changes require dedicated strategies such as expand-and-contract, idempotent operations, compensating actions, or forward-fix.

## 10. Define roles and decision authority

A deployment plan must clearly specify who owns each decision. If responsibilities are ambiguous, the team may know an error is occurring but not know who is authorized to halt the rollout or who is responsible for verifying data.

Roles can be assigned as follows:

| Role | Primary responsibility |
|---|---|
| Change owner | Describes goal, scope, impact, and coordinates stakeholders |
| Developer / service owner | Artifact, application changes, testing, and defect resolution |
| Platform / DevOps / SRE | Infrastructure, pipeline, rollout, health, and observability |
| QA / Test owner | Test scenarios, test results, and open defects |
| Data owner | Migrations, backups, reconciliation, and data integrity |
| Security / approver | Reviews permissions, secrets, policies, and risks within scope |
| Release coordinator | Coordinates timing, communication, checkpoints, and process decisions |
| Incident commander or on-call lead | Coordinates response if a rollout causes an incident |

One person may cover multiple roles on a small team, but responsibilities and decision authority must still be explicitly stated. For high-impact changes, the coordinator and executor should be separate people to reduce confusion during an incident.

## 11. Example: defining scope and criteria for an API upgrade

Suppose a team upgrades Orders API from version 4.7 to 4.8 to fix a shipping fee calculation bug and update a security library.

**Goal:** calculate shipping fees accurately by delivery zone while maintaining the ability to create, update, and cancel orders.

**Scope:** Orders API; fee table configuration; one migration adding a zone code field; staging and primary-region production; 5% traffic canary rollout.

**Out of scope:** Payment API changes, UI redesign, and removing old fee fields.

**Impact and dependencies:** orders database, web client, event-emitting worker, message consumers, and fee calculation dashboard.

**Prerequisites:** candidate has an immutable digest; regression tests pass; staging rehearsal is complete; migration is compatible with version 4.7; backups are verified; dashboards and on-call responders are ready.

**Acceptance criteria:** zone-based fee test suites pass; new orders persist the correct zone code and fee amount; order cancellation flow is unaffected.

**Guardrails:** error rate, p95 latency, queue lag, and order creation success rate stay within defined thresholds.

**Stop conditions:** incorrect fee calculation detected, duplicate orders recorded, messages lost, or guardrails breached.

**Recovery:** disable the new fee calculation flag or shift traffic back to the stable version; keep the schema compatible; if incorrect data was written, run a controlled reconciliation and data-repair procedure.

This example shows how a deployment request translates into concrete actions, checks, and decisions. Stakeholders can look at the same plan to know what scope is allowed to change and what evidence is required before expanding the release.

## 12. Pre-deployment change record template

The following template can be used for each change request. Non-applicable fields can be marked “Not applicable,” while keeping the owner and rationale clear.

```text
CHANGE ID:
Change name:
Change owner:
Deployment date / window:

1. GOAL
Current problem:
Desired outcome:
Rationale and priority:

2. BASELINE
Current artifact / version:
Current environment and components:
Config revision:
Technical and business metrics:

3. SCOPE
Components / resources to be changed:
Environment / region:
User group / traffic:
In-scope items:
Out-of-scope items:

4. IMPACT AND DEPENDENCIES
Application / API:
Data / schema:
Infrastructure / network:
Security / permissions:
Dependent services:
Users / workflows:

5. RISKS AND PREREQUISITES
Key risks:
Mitigations:
Backup / migration:
Conditions required before starting:

6. DEPLOYMENT PLAN
Candidate artifact:
Rollout strategy:
Steps and executors:
Observation window:
Continue / stop decision points:

7. SUCCESS CRITERIA
Acceptance criteria:
Guardrails:
Stop conditions:
Data sources and measurement windows:
Verifier:

8. RECOVERY
Trigger conditions:
Rollback / feature flag / forward-fix:
Irreversible limitations:
Post-recovery verification method:

9. RESULTS
Actual version deployed:
Result per criterion:
Deviations and incidents:
Final decision:
Confirmer and timestamp:
```

This template should be stored alongside the change record or release record for post-release traceability. Do not put passwords, tokens, or secret values into the record; record only references, versions, and verified statuses.

## 13. Pre-deployment checklist

- [ ] Change goal and rationale are clearly described.
- [ ] Pre-release baseline is retrievable.
- [ ] In-scope and out-of-scope items are defined.
- [ ] Affected components, data, users, and dependent services have been evaluated.
- [ ] Risks, impacts, and mitigations are documented.
- [ ] Prerequisites and constraints have been checked.
- [ ] Acceptance criteria are measurable and have verification sources.
- [ ] Guardrails and stop conditions have concrete thresholds.
- [ ] Rollout strategy and observation windows are appropriate.
- [ ] Rollback or forward-fix has been evaluated alongside data changes.
- [ ] Executors, verifiers, and decision-makers are assigned.
- [ ] Results and evidence will be stored in the change/release record.

A change can only be deployed in a controlled way when the team clearly understands why the change is needed, exactly what will be affected, and what evidence proves the outcome meets requirements. Defining the goal, scope, baseline, risks, and success criteria up front helps the pipeline execute according to plan, helps operators know when to proceed or stop, and enables the organization to evaluate the real value after release.
