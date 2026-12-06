# Testing Solutions Using the Same Journey and Acceptance Criteria

## 1. Why test using the exact same journey?

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, an **Internal Developer Platform (IDP)** is an internal product that enables developers to self-create services, provision resources, and deploy through standard pathways (*golden paths*). When selecting a solution, a polished portal demo, a long feature list, or integration promises are insufficient to prove the platform can solve real work. Options must be tested under identical conditions, identical users, identical representative data, and identical acceptance criteria.

A **comparative proof of concept (PoC)** is a structured experiment designed to compare two or more options using one or more real developer journeys. Each option receives the same inputs, executes the same tasks, obeys the same policies, and produces comparable evidence. Results must show which option meets requirements, which still has gaps, the confidence level of the evidence, and the cost to operationalize.

For example, if a team wants to test creating a new service, all options must start from the same persona and end at the same outcome: a staging service created, with an owner, repository, pipeline, resources, secret bindings, and observability links per policy. If option A only demos creating a repository while option B runs full provisioning and deployment, scores cannot be compared fairly.

### Learning Objectives

After this lesson, learners will be able to:

1. Select a representative journey and cohort for a comparative PoC.
2. Establish a baseline and define shared test conditions.
3. Write observable and measurable acceptance criteria.
4. Separate mandatory gates from scored criteria.
5. Design test cases for happy paths, negative paths, and failure recovery.
6. Collect traceable and comparable evidence.
7. Control bias, environmental differences, and vendor-led demos.
8. Synthesize results into a recommendation and decision record.

## 2. Which decision must the PoC answer?

Before choosing tools or provisioning environments, explicitly write down the decision the PoC will support. A PoC should not be an open-ended technology trial without a closing question.

### 2.1. Decision questions

Examples:

- Does Backstage help developers complete the new service creation journey better than the current portal?
- Do both products satisfy mandatory security gates equally?
- Does a hybrid model reduce integration effort compared to building everything in-house?
- Which workflow engine handles timeouts and partial provisioning more reliably?
- Which catalog preserves owners, dependencies, and freshness when data comes from multiple sources?
- Which API/plugin model allows adding connectors without modifying core?
- Which option has the best 3-year TCO and operating model fit?

### 2.2. Distinguishing PoC, prototype, pilot, and production

| Activity | Purpose | Typical evidence |
| --- | --- | --- |
| Prototype | Explore UX or initial feasibility | Mockups, skeletons, technical spikes |
| PoC | Verify critical hypotheses and requirements | Test reports, integration runs, failure evidence |
| Pilot | Use with real developers within bounded scope | Task outcomes, support load, reliability |
| Production | Official operations under SLOs and governance | Operational metrics, on-call, audit, DR |

A successful PoC does not mean the platform is production-ready. Separate transition criteria are required.

### 2.3. Do not test everything at once

Choose a decision with a clear scope. If comparing catalogs, do not build an entire provisioning platform. If comparing orchestration, keep the portal and templates identical. Isolating the variable under test makes results interpretable.

### 2.4. Hypotheses and falsifiable outcomes

Write a falsifiable hypothesis:

**Hypothesis:** Option B enables developers to complete the staging service creation journey in less time than the baseline, while satisfying authorization, secret handling, and audit requirements.

A hypothesis must specify:

- Test subjects.
- Journey and trigger.
- Measurable outcomes.
- Mandatory safety conditions.
- Baseline benchmark.
- Acceptance thresholds.
- Verifiable evidence.

Avoid vague hypotheses like "the solution is easier to use" or "integrates better" without defining how they are measured.

## 3. Selecting a representative journey

The journey is the backbone of a comparative PoC. Pick a journey with high enough frequency, impact, and representativeness for the results to inform the decision.

### 3.1. Criteria for choosing a journey

- Has a clear developer persona and trigger.
- Has measurable current pain points.
- Involves core IDP capabilities.
- Can be reproduced in a test environment.
- Can complete within the PoC timeframe.
- Can test both success and failure.
- Has owners for dependent systems.

### 3.2. Sample journey: creating a new service

**Persona:** application developer belonging to a team authorized to create services.

**Trigger:** the team needs a new API deployed to staging.

**Outcome:** the developer has a standardized service with owner, repository, pipeline, resources, and observable status.

Steps:

1. Log in using organizational identity.
2. Find and select a supported template.
3. Enter service name, owner, runtime, and system.
4. Initialize repository and catalog entity.
5. Provision staging resources via provisioning workflow.
6. Create workload identity and secret binding.
7. Build/test/deploy via CI/CD.
8. Inspect status, dashboards, logs, and runbooks.

### 3.3. Other testable journeys

- Finding owner and dependencies during an incident.
- Updating templates or upgrading service versions.
- Creating a preview environment with a TTL.
- Rotating credentials/certificates.
- Decommissioning a service.
- Registering a legacy service into the catalog.
- Adding a connector or plugin.

Do not bundle unrelated journeys into a single test and assign one overall score. You can use one primary journey and a few supporting scenarios.

### 3.4. Selecting a developer cohort

The cohort should represent:

- Someone new to the platform.
- Developers already familiar with the current toolchain.
- A team with a common service type.
- A team with slightly distinct needs.
- People not involved in building the PoC.

Relying only on platform engineers or a vendor demo team will yield overly optimistic usability and support-burden estimates.

### 3.5. Defining task boundaries

Set concrete start and end points. For example:

- Start: developer receives a service creation request and has valid permissions.
- End: staging deployment succeeds, catalog shows owner/resource/deployment status, and developer locates dashboards/runbooks.

Do not alter boundaries across options.

## 4. Establishing a baseline prior to testing

A baseline describes the current state so you know whether a solution truly improves things. Without a baseline, the team can only say the PoC ran, not that it is better.

### 4.1. Baseline metrics

- Elapsed time from trigger to outcome.
- Active developer time.
- Waiting time.
- Number of manual handoffs/tickets.
- Number of steps and systems accessed.
- Task success rate.
- Retry/rework rate.
- Support requests.
- Security/policy exceptions.

### 4.2. Separating active time from waiting time

Elapsed time includes developer hands-on time plus time waiting on approvals, queues, providers, and support staff. Measuring only active time risks missing key bottlenecks. Measuring only elapsed time allows an out-of-scope provider outage to skew results.

Record separately:

- Developer active time.
- Automated processing time.
- Approval waiting time.
- External dependency waiting time.
- Rework/retry time.

### 4.3. Collecting baselines

Data sources can include:

- Observing real tasks.
- Ticket/ITSM timestamps.
- CI/CD pipeline history.
- Provisioning logs.
- Support tickets.
- Developer interviews/surveys.
- Catalog quality reports.

Record sources, periods, sample sizes, and known biases. Do not extrapolate a baseline from a single outlier case.

### 4.4. Baseline for service discovery

If the journey is finding owners/dependencies, measure:

- Time to find the right owner.
- Number of team redirects.
- Metadata accuracy rate.
- Stale/orphaned entity rate.
- Steps from service to runbook/dashboard.

### 4.5. Baseline for service creation

Measure:

- Time from request to first successful deployment.
- Number of manual tickets.
- Number of repetitive steps.
- Percentage of services with owner/monitoring/secret bindings.
- Initial configuration error rate.

### 4.6. Avoid incomparable baselines

If baseline services run on VMs while the PoC runs on Kubernetes, runtime differences can make comparisons unfair. Pick equivalent service archetypes or explicitly document confounding factors without comparing directly.

## 5. Writing verifiable acceptance criteria

Acceptance criteria define when a journey or capability passes. Every criterion must have a clear pass/fail rule or measurement method.

### 5.1. Criterion structure

A criterion should include:

- ID.
- Journey stage.
- Requirement.
- Expected behavior.
- Preconditions.
- Test steps.
- Pass/fail rule.
- Evidence.
- Owner/reviewer.

### 5.2. Acceptance criteria examples

**AC-01 — Authentication:** Developers log in using organizational identity and map accurately to groups/teams.

**Pass:** valid users gain access; invalid users are denied; identity/group mappings have evidence.

**AC-02 — Service ownership:** New services are created with valid owners.

**Pass:** catalog entity points to an existing group; out-of-team users cannot edit restricted metadata.

**AC-03 — Provisioning:** Workflows create staging resources through approved APIs/IaC.

**Pass:** provider resource exists, operation reaches terminal state, resource reference and audit event are recorded.

**AC-04 — Secret safety:** Secrets are bound by reference.

**Pass:** secret values never appear in the catalog, task logs, CI logs, traces, or responses.

**AC-05 — Deployment:** Pipelines deploy services to staging.

**Pass:** CI/CD serves as status source; catalog displays deployment reference and timestamp.

### 5.3. Defining precise pass/fail criteria

Avoid statements such as:

- "API works well".
- "User-friendly UI".
- "Supports Kubernetes".
- "Has security".

Replace with:

- API returns matching schemas, statuses, and error behavior in the test suite.
- Developer cohort completes tasks without step-by-step guidance.
- Resources are provisioned into the designated namespace/account.
- Cross-team requests are denied on the backend and audited.

### 5.4. Thresholds and targets

Thresholds must be agreed upon before running the PoC. Examples:

- 100% of mandatory security tests pass.
- At least 4/5 developers finish the primary task without facilitator intervention.
- Catalog entities retain owners and repository references across all successful runs.
- Zero secret markers appear in any scanned outputs.
- Provider timeouts reconcile without creating duplicate resources.

These thresholds are examples only. Use the organization's baseline, risk appetite, and sample size to set appropriate targets.

## 6. Separating mandatory gates from scored criteria

A high usability score cannot offset leaking secrets or missing mandatory authorization. Before calculating total scores, define pass/fail conditions.

### 6.1. Mandatory gates

- Organizational SSO/identity.
- Scoped authorization.
- Secret-safe execution.
- Audit for privileged actions.
- Policy-compliant data residency/retention.
- Required integrations.
- Ability to revoke/disable credentials or extensions.
- Ability to export retained data.

### 6.2. Scored criteria

- Task completion time.
- Developer effort and satisfaction.
- Catalog usability.
- Template flexibility.
- API consistency.
- Integration depth.
- Failure recovery.
- Plugin extensibility.
- Operability.
- TCO.

### 6.3. Gate results must have evidence

For each gate, record:

- Pass/fail/not tested.
- Test ID.
- Environment.
- Evidence reference.
- Reviewer.
- Gap/remediation if failed.

Never mark a gate as passed merely because a vendor claims the feature is supported.

### 6.4. Never treat "not tested" as "pass"

If a mandatory gate has not been tested, the option is not yet eligible to pass. The PoC may proceed to gather evidence, yet the status must stay clearly flagged.

## 7. Keeping test conditions consistent

A comparative PoC is credible only when options receive identical conditions. Uncontrolled variations can distort rankings.

### 7.1. Factors to hold constant

- Persona and cohort.
- Journey boundaries.
- Service archetype/template inputs.
- Environments and resource quotas.
- Identities/groups/permissions.
- Provider APIs and test accounts.
- Datasets/catalog entities.
- Network conditions.
- Acceptance criteria.
- Time budgets and facilitator support.

### 7.2. Shared dataset

Prepare representative data:

- Teams and groups.
- Service entities.
- Templates.
- Dependencies/resources.
- Existing repositories.
- Environment definitions.
- Policy rules.
- Test users/roles.

The dataset must suffice to test both positive and negative access. Avoid real sensitive data unless necessary.

### 7.3. Environment parity

If options run in different environments, document:

- CPU/memory/storage.
- Network latency/connectivity.
- Provider quotas.
- API rate limits.
- Database sizes/index states.
- Plugin versions.
- Cache warm/cold states.

Do not let one option run on faster hardware or use mocks while another calls real providers without explicit disclosure.

### 7.4. Keeping integration scope comparable

If one option uses real SCM, CI/CD, and cloud while another uses mocks, do not compare integration depth directly. Split tests into:

- UX/prototype tests with mocks.
- Contract tests with sandbox APIs.
- End-to-end tests with real integrations.

Report results for each layer separately.

### 7.5. Allocating facilitator support

Facilitators must provide identical assistance across options. Record counts and types of interventions. If a vendor executes steps directly on the user's behalf, mark the run as vendor-assisted rather than counting it as self-service task completion.

## 8. Layered test plan

A PoC can use multiple test layers. Each layer answers a specific type of question and has distinct limits.

### 8.1. UX/task tests

Developers execute tasks themselves. Observe time, errors, unnecessary steps, points of confusion, and assistance needed.

### 8.2. API/contract tests

Verify schemas, auth, status codes, error handling, versioning, pagination, and idempotency.

### 8.3. Integration tests

Call real or controlled-sandbox SCM, CI/CD, IAM, secrets, cloud/Kubernetes, and observability.

### 8.4. Security tests

Verify cross-team access, privilege escalation, secret leakage, plugin permissions, audits, and token scopes.

### 8.5. Reliability/failure tests

Verify timeouts, rate limits, provider outages, duplicate events, partial failures, retries, cancellations, and reconciliation.

### 8.6. Performance/load tests

Verify search latency, catalog processing, concurrent workflows, API throughput, and plugin resource consumption.

### 8.7. Operations tests

Verify deploy/upgrade/rollback, backup/restore, monitoring, alert routing, and runbooks.

### 8.8. Economic tests

Record setup, customization, maintenance, support, and usage-based pricing effort. Do not use demo minutes as a TCO estimate.

## 9. Happy path tests

Happy paths prove the baseline journey completes under valid conditions.

### 9.1. Sample test case

~~~yaml
test:
  id: HP-001
  name: create-service-and-deploy-staging
  persona: application-developer
  preconditions:
    - user_is_authenticated
    - user_belongs_to_team_orders
    - approved_template_is_available
    - staging_environment_is_ready
  steps:
    - select_template
    - enter_service_metadata
    - create_repository
    - register_catalog_entity
    - request_provisioning
    - bind_workload_identity
    - run_pipeline
    - verify_deployment
    - inspect_catalog_and_dashboard
  expected:
    - service_has_valid_owner
    - repository_is_created
    - resource_is_provisioned
    - secret_is_not_exposed
    - deployment_is_successful
    - catalog_status_is_fresh
~~~

### 9.2. Evidence to collect

- Pseudonymized user/task IDs.
- Start/end timestamps.
- Operation IDs.
- Repository/resource references.
- Pipeline/deployment references.
- Catalog entity snapshots.
- Audit event IDs.
- Task success/failure.
- Facilitator interventions.

### 9.3. Do not record only final outcomes

If a task fails at provisioning, you need to know whether the request was authorized, whether the provider partially created resources, whether the workflow reconciled, and what message the developer saw. Final outcomes alone are insufficient to understand journey quality.

## 10. Negative and authorization tests

Negative tests verify that the platform rejects invalid or unauthorized requests predictably.

### 10.1. Test cases

- A user outside a team cannot create a service owned by another team.
- A developer without production permissions cannot deploy to production.
- A plugin cannot call admin APIs.
- Requests missing required fields are rejected by validation.
- Unapproved template references are rejected.
- Expired/invalid credentials are rejected.
- Restricted entities do not leak through search/APIs.
- Duplicate requests do not create duplicate side effects.

### 10.2. Acceptance

- Denials are enforced server-side.
- Responses do not disclose sensitive information.
- Reason codes suffice for developers to understand next actions.
- Audit logs record actor, target, action, and decision.
- Zero unintended side effects occur.

### 10.3. Negative test matrix

| Actor | Action | Target | Expected |
| --- | --- | --- | --- |
| Team A developer | Read | Team A service | Allow |
| Team A developer | Read | Restricted Team B service | Deny |
| Team A developer | Provision | Team B account | Deny |
| Team A developer | Deploy | Production without approval | Deny |
| Plugin identity | Call admin endpoint | Platform config | Deny |
| Expired identity | Create resource | Staging | Deny |

### 10.4. Checking side effects

After every denial, inspect inventory and audits to confirm no repositories, resources, secret bindings, or deployments were partially created.

## 11. Failure, recovery, and resilience tests

A solution working only when every provider is healthy has not proven reliability. Because an IDP orchestrates multiple systems, test failures that can occur at each boundary.

### 11.1. Provider timeouts

Simulate a provider accepting a request while the response times out. Check:

- Does operation state move to unknown/pending/reconciling?
- Are retries idempotent?
- Does it query the provider to identify already-created resources?
- Do developers receive accurate status?
- Are duplicate resources prevented?

### 11.2. Partial failures

For example, the repository succeeds while namespace provisioning fails. Check:

- The workflow records which steps succeeded/failed.
- Compensation or forward recovery is defined.
- Retries do not create duplicate repositories.
- The catalog reflects the partial state.
- The developer knows next actions and owner.

### 11.3. Rate limiting

Simulate HTTP 429 or provider throttling. Verify backoff, retry-after handling, queue pressure, and cross-team fairness. Avoid tight retry loops that amplify load.

### 11.4. Dependency outages

Induce outages in the catalog, SCM, CI/CD, secret manager, and cloud APIs one at a time in the test environment. Verify degradation and recovery capabilities.

### 11.5. Worker/process restarts

Restart workflow workers while operations are in flight. Check durable state, leases/locks, duplicate handling, and recovery.

### 11.6. Cancellation

Have a developer cancel after some side effects have already occurred. Check cancellation semantics, compensation, and final resource state.

### 11.7. Acceptance

- Operation state is never lost.
- No out-of-policy duplicate side effects occur.
- Partial state displays accurately.
- Recovery is observable and auditable.
- Retry/cancellation semantics are clear.
- One provider failing does not stall all workflows.

## 12. Data, catalog, and consistency tests

Catalogs may reflect provider state with lag. The PoC must verify sources of truth, freshness, duplicate handling, and reconciliation.

### 12.1. Data tests

- Creating entities from templates.
- Ingesting entities from repositories.
- Syncing owners/groups.
- Syncing deployment status.
- Updating dependencies.
- Renaming repositories/services.
- Deleting/archiving resources.
- Detecting orphaned entities.

### 12.2. Consistency tests

- Do producers and the catalog share immutable IDs/references?
- Can update events arrive duplicated or out of order?
- Can the catalog resync after an outage?
- Does source deletion delete entities or leave tombstones per policy?
- Are stale states flagged?

### 12.3. Freshness criteria

Set thresholds per data type. For example, deployment status must update faster than descriptive service metadata. Do not apply one blanket freshness target to every field.

### 12.4. Data quality metrics

- Required-field completeness.
- Owner validity.
- Relationship validity.
- Duplicate entity rate.
- Stale entity rate.
- Reconciliation success.
- Source coverage.

### 12.5. Evidence

Retain redacted entity snapshots, source references, timestamps, event IDs, and reconciliation logs. Avoid using screenshots as the sole evidence when structured data can be captured.

## 13. API, plugin, and extensibility tests

If extensibility is a key criterion, prove that new capabilities can be added via supported extension points without modifying core.

### 13.1. API tests

- API coverage for lifecycle actions.
- OpenAPI/schema validation.
- Version compatibility.
- Error and pagination semantics.
- AuthN/AuthZ.
- Idempotency.
- Rate limiting.
- Deprecation/consumer migration.

### 13.2. Plugin tests

- Install/disable/upgrade/rollback.
- Manifest validation.
- Permission enforcement.
- Sandbox/resource limits.
- Network egress restrictions.
- Dependency scanning/signature verification.
- Plugin crash/timeout isolation.
- Compatibility with platform core.

### 13.3. Contract tests

- Backward/forward schema compatibility.
- Consumer-driven contract verification.
- Duplicate/out-of-order/replayed events.
- Unknown optional field/enum behavior.
- Workflow state transitions.
- Provider error mapping.

### 13.4. Acceptance

- Extensions run through supported API/plugin contracts.
- No core modifications/forks needed.
- Permissions are scoped and audited.
- Upgrades/rollbacks are proven.
- Failures do not impact the entire platform.
- Owners, documentation, and support paths exist.

## 14. Performance and scalability tests

Performance tests must reflect projected workloads. A portal may feel fast with dozens of entities yet slow down when the catalog holds tens of thousands of components and multiple plugins load data simultaneously.

### 14.1. Workload model

Define:

- Concurrent developers.
- Catalog entities and relationships.
- Repositories/source locations.
- Refresh/ingestion frequency.
- Concurrent workflow executions.
- API request rates.
- Plugin calls and external API quotas.
- Search query patterns.

### 14.2. Measurements

- Portal page load and interaction latency.
- Catalog query/search latency.
- Catalog processing throughput and lag.
- Scaffolder task queue age.
- Workflow duration.
- API p50/p95/p99 latency.
- Error/throttle rates.
- CPU/memory/DB connections.
- Recovery time after bursts or outages.

### 14.3. Test scenarios

- Normal business-hours load.
- Concurrent onboarding bursts.
- Full catalog refreshes.
- Search across large datasets.
- Many simultaneous Scaffolder tasks.
- Provider throttling.
- Slow or failing plugins.
- Recovery from queue backlogs.

### 14.4. Fair comparison

Hold dataset size, concurrency, provider quotas, and test duration equal. Control warm-up/cache states. If one option needs larger scaling to meet the same SLO, record both latency and resource cost.

### 14.5. Do not optimize synthetic benchmarks

Avoid tiny datasets, pre-warmed caches favoring one option, or mocked external APIs just to produce flattering numbers. Benchmarks must represent production patterns and be repeatable.

## 15. Operational readiness tests

The PoC must verify whether the platform team can deploy, observe, upgrade, and recover the system.

### 15.1. Deployment

- Reproducible build/deploy pipelines.
- Configuration separated from code.
- Secrets injected via secure mechanisms.
- Health/readiness checks.
- Resource requests/limits.
- Version rollbacks.
- Database migration strategy.

### 15.2. Observability

- Metrics for APIs, workflows, catalog, and plugins.
- Structured logs with correlation IDs.
- Distributed traces across connector boundaries.
- Redaction prior to persistence.
- Dashboards and alerts with owners.
- Runbooks for common failures.

### 15.3. Backup and recovery

- Backups of catalog/config/retained operation state.
- Restore tests in representative environments.
- Appropriate RPO/RTO targets defined.
- Post-restore consistency checks.
- Procedures to restore the plugin registry and secret references.

### 15.4. Upgrade/rollback

- Upgrading platform core.
- Upgrading plugins.
- Upgrading templates.
- Upgrading API/schema versions.
- Rolling back on migration failures.
- Verifying consumer compatibility.

### 15.5. Supportability

Verify who receives alerts, who troubleshoots connector bugs, who coordinates with vendors, and time required to pinpoint root causes. A PoC that only its builder knows how to debug has not proven supportability.

## 16. Measuring usability and developer effort

Developer experience should be evaluated through task observation and outcomes, not just asking users which UI they prefer.

### 16.1. Task observation

Facilitators assign the same task to each participant. Record:

- Task completion.
- Elapsed time.
- Active time.
- Number of times help was needed.
- Mistakes and retries.
- Stall points or abandonments.
- Confidence upon completion.

### 16.2. Think-aloud

Encourage participants to vocalize what they are looking for, understanding, and expecting. Do not immediately step in when they struggle; note where UIs, labels, errors, or workflow states cause confusion.

### 16.3. Facilitator interventions

Classify:

- No assistance needed.
- Repeating the task prompt.
- Hinting at a location.
- Explaining terminology.
- Step-by-step guidance.
- Facilitator performing the action.

Only runs with comparable assistance levels should be compared as self-service.

### 16.4. Post-task survey

Ask brief questions on:

- Ease of finding the right action.
- Clarity of status.
- Confidence in the outcome.
- Perceived effort.
- Ability to self-resolve errors.

Surveys supplement observation; they never replace it.

### 16.5. Sample sizes and limitations

Small PoCs uncover major usability issues yet lack statistical representativeness across all developers. Record participant count, experience, service archetypes, and variance. Do not claim small differences are statistically significant when sample sizes are insufficient.

## 17. Collecting and managing evidence

Evidence lets reviewers verify conclusions without taking presenters' word for it. Every major claim must link to sourced, timestamped evidence.

### 17.1. Evidence types

- Structured test results.
- Redacted API requests/responses.
- Workflow traces.
- Provider resource references.
- Audit events.
- Catalog snapshots.
- CI/CD run/deployment IDs.
- Metrics/dashboard exports.
- Task observation notes.
- Developer surveys.
- Cost estimates and pricing quotes.
- Runbook/restore/upgrade results.

### 17.2. Evidence records

An evidence record should capture:

- Evidence ID.
- Requirement/test ID.
- Option under test.
- Environment/build/plugin versions.
- Timestamp.
- Pseudonymized actor/cohort.
- Source/reference.
- Result.
- Reviewer.
- Limitations.

### 17.3. Evidence chain

Trace from decision criterion to acceptance criterion, test run, and evidence:

~~~mermaid
flowchart LR
    C[Decision criterion] --> A[Acceptance criterion]
    A --> T[Test case]
    T --> R[Test run]
    R --> E[Evidence artifact]
    E --> S[Score and confidence]
    S --> D[Decision record]
~~~

### 17.4. Evidence integrity

- Preserve original artifacts or immutable references.
- Record tool/build/version details.
- Redact secrets and sensitive data before storing.
- Never alter screenshots to change results.
- Record test reruns and reasons.
- Separate raw evidence from analyst interpretation.

### 17.5. Evidence retention

Set retention per decision lifecycle, security policy, and privacy. Do not retain sensitive payloads merely for evidence. Keep IDs, hashes, sanitized logs, and structured results instead.

## 18. Controlling bias in a comparative PoC

A PoC can yield misleading results if its design favors one option or tester.

### 18.1. Confirmation bias

Teams favoring one product might pick journeys where it shines. To reduce bias:

- Write criteria before viewing demos.
- Record falsifiable hypotheses.
- Include independent reviewers.
- Record unfavorable evidence too.
- Retain failed test cases.

### 18.2. Vendor-led demo bias

Vendors naturally choose the best operator, data, and scenarios. Demos help explore capabilities yet never replace a PoC controlled by the evaluation team.

### 18.3. Familiarity bias

Teams familiar with one tool finish tasks faster simply through prior experience. Record experience levels and run comparable onboarding before measuring.

### 18.4. Environment bias

Differences in network, quotas, hardware, plugin versions, caching, or mock data skew results. Record environment fingerprints and maintain parity.

### 18.5. Scope bias

Do not allow one option fewer steps or skipped security gates while another completes everything. Apply identical task boundaries and policies to every option.

### 18.6. Measurement bias

Define start/end events upfront. Use identical measurement tools and timezones. Never pick metrics after seeing which option benefits.

### 18.7. Analyst bias

Scorers should share a rubric and document evidence. Where possible, reviewers inspect test artifacts before learning the option's identity; for options with distinct UIs, full blind review may not be feasible.

## 19. Handling differences and exceptions during testing

In practice, some options cannot use identical implementations or providers. Document differences rather than hiding them.

### 19.1. Mocks vs real integrations

Explicitly record:

- Which components are mocked.
- Why they were mocked.
- Which behaviors are simulated.
- Which behaviors remain unproven.
- Which tests must rerun once real sandboxes/credentials exist.

Mocks can prove UX or contract handling; they do not prove provider authentication, rate limits, or real failure semantics.

### 19.2. Non-equivalent capabilities

If an option lacks native support for an action, record:

- Native support: built-in.
- Configurable: achievable via configuration.
- Extension: requires plugin/adapter.
- Custom build: requires new code.
- Unsupported: impossible or unsupported.

Record effort, risk, and maintenance for each way of closing the gap.

### 19.3. Blocked tests

If a test is blocked by permissions, provider quotas, or dependencies:

- Record the blocked reason.
- Who must supply the prerequisite.
- When it can be rerun.
- Impact on the decision.
- Whether the gate stands as not tested or fail.

Never turn blocked into pass or fail without evidence.

### 19.4. Deviations log

Every change to the test plan must have an ID, rationale, approver, and impact on comparability.

## 20. Scoring PoC results

Scoring synthesizes evidence, yet never replaces technical conclusions or risk reviews.

### 20.1. Reference scoring scale

| Score | Description |
| --- | --- |
| 1 | Does not meet or requires unproven major changes |
| 2 | Partially meets, significant gaps/risks |
| 3 | Meets basic needs with acceptable workarounds |
| 4 | Meets well, verified by tests/integrations |
| 5 | Fully meets, strong evidence, low operational burden |

### 20.2. Weighted score

With weights \(w_i\) and scores \(s_i\):

\[
\text{Weighted Score}=\frac{\sum_i w_i s_i}{\sum_i w_i}
\]

Weights of scored criteria sum to 100%. Calculate total scores only for options passing mandatory gates, or flag explicitly which gates remain not tested.

### 20.3. Confidence independent of score

An option can score 4 yet hold low confidence if backed only by a vendor demo. Record confidence separately:

- High: independent testing, representative environment, complete evidence.
- Medium: limited PoC or integration sandbox.
- Low: slides, roadmaps, mocks, or unverified claims.

### 20.4. Weight example

| Category | Illustrative weight |
| --- | ---: |
| Journey/task success | 20% |
| Functional and integration fit | 20% |
| Security/governance | 15% |
| Reliability/recovery | 15% |
| Developer experience | 10% |
| Operability | 10% |
| TCO | 5% |
| Extensibility | 5% |
| **Total** | **100%** |

Weights must be agreed upon before scoring and reflect the organization's priority outcomes.

### 20.5. Avoiding double-counting

Task completion time, ease of use, and perceived effort may reflect overlapping effects. Define each criterion so one outcome is not counted multiple times.

### 20.6. Sensitivity analysis

Recalculate results under plausible shifts in weights or scores. If rankings flip easily, gather more evidence or decide based on trade-offs rather than total scores.

## 21. Estimating TCO and effort from the PoC

A PoC lasts days or weeks, whereas an IDP spans multiple years. Translate PoC evidence into multi-year operational estimates with explicit assumptions.

### 21.1. Costs to record

- Setup and implementation.
- Licenses/subscriptions.
- Infrastructure.
- Custom plugins/actions.
- Connector maintenance.
- Security reviews.
- Upgrades/compatibility.
- On-call/support.
- Training/documentation.
- Migration/exit.

### 21.2. Effort breakdowns to separate

- Initial setup effort.
- Per-integration effort.
- Per-template effort.
- Per-upgrade effort.
- Monthly operations.
- Incident/debugging effort.
- Remaining developer effort.

### 21.3. Avoid arbitrary linear extrapolation

Writing one plugin in two days does not mean 50 plugins take 100 days. Integration complexity, reviews, permissions, support, and dependencies can scale non-linearly. Use ranges and scenarios.

### 21.4. Cost scenarios

Estimate:

- Low growth.
- Expected growth.
- High growth/bursts.
- Provider price increases.
- Additional regions/clouds.
- Higher workflow volumes.

### 21.5. Benefit realization

Benefits count only once real adoption occurs and manual processes are retired. If parallel tickets are still required, do not book all ticket hours as realized savings.

## 22. Reporting results and recommendations

The report should help the decision owner see what was verified, what was not, which options passed gates, which trade-offs must be accepted, and next steps.

### 22.1. Executive summary

State:

- Decision question.
- Primary journey.
- Options tested.
- Mandatory gate results.
- Recommendation.
- Top evidence.
- Major risks/gaps.
- Confidence and unresolved items.

### 22.2. Journey-by-journey results

Present each option across identical dimensions:

- Task completion.
- Time/effort.
- Failures/retries.
- User observations.
- Integration evidence.
- Security gates.
- Operational evidence.

### 22.3. Recommendation

The recommendation should state:

- Why the option satisfies outcomes.
- Accepted trade-offs.
- Gaps and remediation.
- TCO/staffing.
- Risk owners.
- Pilot/rollout plan.
- Conditions that would change the decision.

### 22.4. Do not simply declare a winner

An high-scoring option with an untested mandatory gate cannot be declared production-ready. Recommendations can include continuing the PoC, running a limited pilot, or disqualifying an option.

### 22.5. Recording dissent

If reviewers disagree, document their reasons, evidence, and perceived risks. This helps the organization understand trade-offs rather than manufacturing false consensus.

## 23. Decision record for a comparative PoC

The template below helps capture scope, test design, criteria, and results.

~~~yaml
experiment:
  id: idp-comparative-poc-001
  title: Compare IDP options using one developer journey
  status: planned
decision_question: Which option best supports service creation and staging deployment?
journey:
  persona: application-developer
  trigger: team_needs_new_api_service
  start: developer_receives_valid_request
  end: staging_deployment_verified_and_catalog_updated
options:
  - option-a
  - option-b
  - option-c
controls:
  shared_dataset: poc-dataset-v1
  shared_environment: staging-sandbox
  shared_identity_and_policy: true
  same_cohort: true
mandatory_gates:
  - organization_identity
  - scoped_authorization
  - secret_safe_execution
  - privileged_action_audit
acceptance:
  - service_has_owner
  - repository_created
  - resource_provisioned
  - deployment_succeeded
  - catalog_status_fresh
  - no_secret_marker_leak
evidence:
  repository: poc-evidence-store
  retention: according_to_policy
review:
  decision_owner: platform_product_owner
  reviewers:
    - platform-engineering
    - security
    - sre
    - developer-representatives
  decision_date: to_be_set
~~~

This template is illustrative. An actual experiment record requires baselines, thresholds, test IDs, environment fingerprints, evidence links, deviations, scores, confidence, TCO, and approvals.

## 24. Plan for executing a comparative PoC

### 24.1. Before running

1. Finalize decision question and journey.
2. Measure baseline.
3. Write acceptance criteria and gates.
4. Prepare datasets and environments.
5. Standardize identities, permissions, and provider accounts.
6. Prepare test harnesses and the evidence store.
7. Brief participants and facilitators.
8. Freeze the test plan/version.

### 24.2. During execution

- Run tasks in identical order or rotate order to reduce learning effects.
- Record timestamps and facilitator interventions.
- Capture operation IDs, audits, and provider references.
- Preserve evidence for both passes and failures.
- Record deviations as soon as they occur.
- Never alter acceptance criteria mid-run.

### 24.3. After each run

- Inspect side effects/resource inventories.
- Check secret markers and audits.
- Store evidence.
- Reset the environment per runbook.
- Verify datasets returned to clean baseline state.
- Record participant feedback.

### 24.4. After completion

- Cross-check acceptance criteria.
- Record gate results.
- Score and assign confidence.
- Analyze biases/deviations.
- Estimate TCO and staffing.
- Conduct security/operations reviews.
- Write the recommendation and decision record.

## 25. Conditions to stop, continue, or expand a PoC

A PoC needs rules to prevent running indefinitely or expanding with unresolved blockers.

### 25.1. Stop conditions

- Mandatory security gate fails with unacceptable risk.
- Out-of-scope destructive side effects occur.
- Secret/data exposure occurs.
- Environment or operation state cannot be recovered.
- Required API/integration path does not exist.
- Vendor/maintainer fails to provide mandatory evidence.

### 25.2. Continue conditions

- Gates remain untested due to external dependencies outside the team's control.
- Gaps are remediable within acceptable effort/risk.
- Evidence is incomplete yet has a clear owner and plan.
- Test environments lack parity and can be corrected.

### 25.3. Expand conditions

- Primary journey passes acceptance.
- Mandatory gates pass.
- Failure/recovery is proven.
- Representative developer feedback is collected.
- TCO/operating model is estimated.
- No unaccepted blockers remain.

### 25.4. Do not change scope silently

Any scope expansion requires decision owner approval, test plan updates, and assessment of impact on timeline/comparability.

## 26. Common mistakes when testing solutions

| Mistake | Consequence | Correction |
| --- | --- | --- |
| Each option demos a different journey | Results cannot be compared | Use identical journey boundaries |
| Not measuring a baseline | Unknown if anything improved | Measure prior to PoC |
| Writing criteria after demos | Bias toward favored option | Freeze criteria upfront |
| Running only happy paths | Misses failure/security issues | Include negative and recovery tests |
| Using mocks yet claiming full integration | Weak evidence | Document mock/real boundaries |
| Vendors operating instead of developers | Overestimates self-service | Have developer cohort execute tasks |
| Differing environments | Skewed results | Enforce environment parity |
| Measuring elapsed time only | Misses bottlenecks | Separate active/waiting/processing |
| Measuring page views only | Does not prove task success | Measure outcomes and effort |
| Treating not tested as pass | Risks are hidden | Separate pass/fail/not tested |
| Failing to store evidence | Cannot be reviewed | Maintain evidence registry and IDs |
| Scoring without confidence | Demos treated as proof | Separate score and confidence |
| Calculating TCO from licenses alone | Misses maintenance | Calculate full lifecycle |
| Changing criteria between runs | Breaks fairness | Enforce change control |
| Not resetting test environments | Prior run state leaks into next run | Reset/verify baseline |

## 27. Worksheet: journey and acceptance criteria

### 27.1. Journey definition

~~~yaml
journey:
  id: J-001
  name: create-service-and-deploy-staging
  persona: application-developer
  trigger: new_service_request
  start_event: valid_request_received
  end_event: staging_deployment_verified
  current_pain_points:
    - manual_repository_setup
    - resource_request_ticket
    - repeated_pipeline_configuration
  baseline:
    elapsed_time: measured
    active_time: measured
    waiting_time: measured
    handoffs: measured
~~~

### 27.2. Acceptance criteria table

| ID | Requirement | Test | Pass rule | Evidence |
| --- | --- | --- | --- | --- |
| AC-01 | Organization identity | Valid/invalid login | Correct identity mapping | Auth/audit record |
| AC-02 | Owner assignment | Create entity | Owner exists and is correct | Catalog snapshot |
| AC-03 | Repository | Create from template | Repo and branch rules exist | SCM reference |
| AC-04 | Provisioning | Request resource | Resource and operation verified | Provider/audit refs |
| AC-05 | Secret safety | Marker scan | No marker in outputs/logs | Scan result |
| AC-06 | Deployment | Run pipeline | Staging deployment succeeds | CD run |
| AC-07 | Catalog freshness | Refresh status | Meets agreed freshness threshold | Entity snapshot |

### 27.3. Option run record

~~~yaml
run:
  id: option-a-run-01
  option: option-a
  build_version: release-candidate-1
  environment: poc-staging
  dataset: poc-dataset-v1
  participant: participant-pseudonym-01
  facilitator_interventions: 1
  result: pass_with_gap
  elapsed_seconds: to_be_measured
  active_seconds: to_be_measured
  failed_tests:
    - provider-timeout-reconciliation
  evidence:
    - evidence-hp-001
    - evidence-audit-003
  deviations:
    - provider-sandbox-rate-limit
~~~

### 27.4. Evidence index

| Evidence ID | Test ID | Option | Result | Source | Reviewer |
| --- | --- | --- | --- | --- | --- |
| E-001 | HP-001 | A | Pass | Workflow trace | Platform |
| E-002 | SEC-002 | A | Pass | Audit event | Security |
| E-003 | FAIL-001 | B | Fail | Operation history | SRE |
| E-004 | UX-001 | C | Pass | Task observation | Product |

The rows above are illustrative data, not actual test results.

### 27.5. How to use the worksheet

1. Fill in the journey and baseline.
2. Lock in acceptance criteria/gates.
3. Create run records for each option.
4. Link evidence IDs to each test.
5. Record deviations and interventions.
6. Score and assign confidence.
7. Summarize gaps, risks, and recommendation.

## 28. Self-check questions

1. Why must options be tested using the same journey?
2. How does a PoC differ from a prototype and a pilot?
3. How do you choose a representative primary journey?
4. Why must task boundaries be defined?
5. What types of time should a baseline measure?
6. How do acceptance criteria differ from a feature checklist?
7. How does a mandatory gate differ from a scored criterion?
8. Why can "not tested" never be treated as "pass"?
9. Which variables must be held constant across options?
10. When are mocks used and what are their limits?
11. How do you control facilitator/vendor bias?
12. What side effects must negative tests verify?
13. How should provider timeouts test reconciliation?
14. Why test duplicate/out-of-order events?
15. What fields should an evidence record include?
16. How does confidence differ from a score?
17. What does sensitivity analysis help decide?
18. Under what assumptions must PoC TCO be extrapolated?
19. What conditions govern stopping, continuing, or expanding a PoC?
20. When is it appropriate to transition from PoC to pilot?

## 29. Comparative PoC acceptance checklist

### 29.1. Experiment design

- [ ] Decision question and decision owner are clear.
- [ ] Primary journey, persona, and task boundaries are locked.
- [ ] Baseline includes source, period, and sample size.
- [ ] Acceptance criteria and mandatory gates are written beforehand.
- [ ] Thresholds/targets are agreed upon.
- [ ] Options use identical datasets, identities, policies, and equivalent environments.
- [ ] Test plan/version is frozen.

### 29.2. Test coverage

- [ ] End-to-end happy path.
- [ ] Negative/authorization tests.
- [ ] Provider timeouts and rate limiting.
- [ ] Partial failures, retries, cancellations, and recovery.
- [ ] Catalog/data consistency.
- [ ] API/plugin/contract tests if in scope.
- [ ] Performance/scalability under projected workloads.
- [ ] Operational readiness and upgrades/rollbacks.

### 29.3. Evidence and fairness

- [ ] Every criterion links acceptance/test/evidence.
- [ ] Evidence includes timestamp, version, environment, and reviewer.
- [ ] Raw evidence is preserved and redacted.
- [ ] Mocks/real integrations are distinguished.
- [ ] Facilitator interventions are logged.
- [ ] Deviations are approved and analyzed.
- [ ] Sample sizes/limitations are stated.
- [ ] Bias risks are reviewed.

### 29.4. Analysis and decision

- [ ] Gate results are separated from scores.
- [ ] Scores include evidence confidence.
- [ ] Criteria are not double-counted.
- [ ] Sensitivity analysis is performed.
- [ ] TCO/staffing/maintenance are estimated.
- [ ] Risks/gaps have owners and remediation.
- [ ] Recommendation states trade-offs and conditions.
- [ ] Decision record has approvers and review date.

### 29.5. Pilot transition

- [ ] Pilot cohort and scope are clear.
- [ ] Pilot success/exit criteria are set.
- [ ] Support/on-call and runbooks are ready.
- [ ] Security/architecture blockers are resolved.
- [ ] Rollback/coexistence plans are clear.
- [ ] Metrics and feedback loops are configured.

## 30. Practical conclusion

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, solution testing must prove the platform helps developers complete a real journey while meeting security, reliability, and operational constraints. Identical journeys, personas, datasets, policies, and acceptance criteria are prerequisites for fair comparison. Baselines establish the starting point; test plans translate requirements into observable behavior; evidence lets reviewers verify outcomes.

A sound comparative PoC goes beyond running the happy path. It tests authorization, secret handling, provider timeouts, partial failures, retries, reconciliation, catalog freshness, upgrades, and supportability. Scores must be separated from confidence; mandatory gates cannot be offset by usability points; limitations of mocks and vendor-led demos must be documented. Results must pair with TCO, staffing, risks, gaps, and pilot transition conditions.

**Select an option only when evidence demonstrates it completes the same journey better or meets agreed trade-offs, while being operable and defensible in practice.**
