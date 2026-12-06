# CI/CD Integration

## Approval Gates and Automated Stage Promotion Conditions

A CI/CD pipeline can build artifacts, run tests, and deploy to multiple environments. However, one step succeeding does not mean the system qualifies to advance to the next step. An artifact might build cleanly yet lack security verification; staging might run without verified data compatibility; a canary might be ready without enough traffic to evaluate; production might receive a new version while business metrics degrade.

**Approval gates** and **promotion gates** are the mechanisms that decide whether a pipeline may proceed. A gate can automatically evaluate technical evidence, require approval from an authorized person, or combine both. The goal is to advance artifacts and releases to the next stage only when defined criteria are met.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, gates connect CI/CD workflows to release governance. They let pipelines automate measurable decisions, preserve human approval for situations requiring risk judgment, and store evidence explaining why a release was continued, paused, or rejected.

### 1. Where do gates sit in the CI/CD lifecycle?

CI (Continuous Integration) focuses on frequently integrating code changes, building artifacts, and verifying quality. CD (Continuous Delivery/Deployment) moves verified artifacts through environments and release workflows. Gates can appear in both parts:

- After build: verify artifact, tests, scans, provenance, and signatures.
- Before deploying to an environment: check permissions, configuration, dependencies, and environment readiness.
- After deployment: wait for startup/readiness, run smoke tests, and evaluate health.
- Before promotion: compare metrics against guardrails and verify sufficient observation samples.
- Before production or high-risk actions: require policy-driven approval.
- After release: verify outcomes, store evidence, and close release status.

A gate is not necessarily a button labeled Approve. It is a condition with defined inputs, evaluation rules, and clear outcomes. For example, an artifact signature gate can automatically return PASS/FAIL; a production gate might require both passing automated checks and an authorized role confirming the release window.

~~~mermaid
flowchart TD
    A["Commit / Pull Request"] --> B["Build artifact"]
    B --> C["Tests, scans, provenance"]
    C --> D{"Quality gate"}
    D -->|Fail| X["Reject / fix"]
    D -->|Pass| E["Deploy to test environment"]
    E --> F["Integration and environment checks"]
    F --> G{"Test gate"}
    G -->|Fail| X
    G -->|Pass| H["Deploy canary / staging"]
    H --> I["Observe health and business metrics"]
    I --> J{"Promotion gate"}
    J -->|Hold / abort| K["Pause, investigate or rollback"]
    J -->|Pass| L{"Manual approval required?"}
    L -->|Yes| M["Authorized approval"]
    L -->|No| N["Promote automatically"]
    M --> O["Revalidate evidence"]
    O --> P["Deploy / promote production"]
    N --> P
    P --> Q["Post-release verification"]
    Q --> R["Record release evidence"]
~~~

### 2. Distinguishing quality gates, approval gates, and promotion gates

Different gate types are often combined but serve distinct purposes:

| Gate type | Question asked | Examples |
|---|---|---|
| Quality gate | Does the artifact or change meet quality standards? | Unit tests, coverage, static analysis, vulnerability scan |
| Environment gate | Is the target environment ready to receive the change? | Capacity, dependencies, secret references, schema compatibility |
| Deployment gate | Can the workload be deployed into this environment? | Deploy permissions, maintenance window, health policy |
| Promotion gate | Is there enough evidence to expand scope or advance to the next environment? | Canary error rate, latency, business success, and sample size |
| Approval gate | Has an authorized person accepted the risk and scope of change? | Release manager approving production under change policy |
| Post-release gate | Does the release operate properly after shifting traffic? | Smoke tests, SLOs, error budget, and business checks |

An approval gate does not replace a quality gate. Approvers should not have to manually verify hundreds of test results or scan reports that the pipeline can check automatically. Conversely, a pipeline passing every test cannot determine every external factor such as release schedule conflicts, sensitive business changes, or special operational risks.

### 3. Criteria for a good gate

Each gate must be described so both operators and automation understand it:

- **Objective:** what the gate protects and what decision depends on its outcome.
- **Scope:** which services, artifacts, environments, regions, tenants, or traffic cohorts are evaluated.
- **Inputs:** artifact digest, source revision, test reports, scan results, metric windows, change records, or approvals.
- **Rules:** thresholds, policies, approver roles, and exception conditions.
- **Outcomes:** PASS, FAIL, HOLD/UNKNOWN, or WAIVED per policy.
- **Actions:** proceed, stop, wait, request additional evidence, roll back, or escalate to manual handling.
- **Timeouts:** gate timeout, approval validity period, and observation window.
- **Evidence:** sufficient data and identities to trace the decision.

The vaguer a gate is, the easier it turns into an empty formality. For example, "tests look good" cannot be automatically evaluated. "All mandatory tests in the integration suite must pass against artifact digest X in environment Y" is checkable and traceable.

### 4. Automated stage promotion conditions

Automated promotion is suitable when conditions are measurable, data is trustworthy, and risk is controlled. A condition set may include:

**Artifact identity and integrity**

- Artifact digest matches the built and tested artifact.
- Build origin, source revision, and provenance satisfy policy.
- Signatures or attestations are valid if required by the organization.
- Artifact comes from a trusted registry and pipeline.

**Testing and quality**

- Mandatory tests passed.
- No unresolved critical test failures.
- Static analysis and policy checks meet thresholds.
- Vulnerability scans detect no issues exceeding policy.
- Contract tests confirm compatibility with relevant APIs and consumers.

**Environment and data**

- Configuration and secret references match the environment.
- Workload identity holds required permissions.
- Mandatory dependencies are reachable.
- Schema is compatible with running versions and rollback plans.
- Capacity and quotas suffice for the next stage.

**Post-deployment health**

- Startup and readiness achieved.
- Minimum replicas/instances are ready.
- Smoke tests and synthetic checks succeeded.
- No restart loops or abnormal initialization errors.

**Canary and business observability**

- Error rate and latency remain within guardrails.
- Saturation and dependency health do not breach thresholds.
- Core business metrics do not degrade.
- Sample size and observation duration are sufficient.
- Telemetry carries accurate release labels without missing critical data.

Automatically promote only when all mandatory conditions pass. Missing data must never be interpreted as passing. For instance, a dashboard showing no metrics because the collector failed must yield HOLD/UNKNOWN, not PASS due to no visible errors.

### 5. Choosing conditions by stage

Not every stage requires the same check suite. Gates should increase in strictness as blast radius grows.

| Stage | Common conditions | Decision |
|---|---|---|
| Build | Compile, unit tests, lint, artifact creation | Create artifact only when mandatory steps pass |
| Artifact validation | Digest, signature, provenance, dependency/security scan | Allow artifact into release pipeline |
| Test environment | Integration/contract tests, migration compatibility, config validation | Allow testing in the next environment |
| Staging | End-to-end tests, smoke tests, readiness, capacity, and policy | Confirm release candidate |
| Small canary | Health, error rate, latency, correctness, and dependencies | Hold, increase traffic, or abort |
| Expanded canary | Guardrails across multiple cohorts/routes/regions with sufficient samples | Allow further promotion |
| Production | Risk-based approval, maintenance window, capacity, and change policy | Authorize production release execution |
| Post-production | SLOs, business metrics, incident signals, and release verification | Close release or trigger remediation |

For example, a documentation update or internal service might flow through auto-promotion once tests and policies pass. Changes to IAM, database contracts, payment flows, or network boundaries may require review by an authorized owner before production execution.

### 6. Manual approvals: when are they needed?

Manual approval adds value when a decision needs context that pipelines struggle to evaluate fully:

- Changes with large blast radius or affecting critical data.
- Changes to IAM permissions, network exposure, secret handling, or security boundaries.
- Compatibility-breaking migrations or changes with potential downtime.
- Releases during maintenance windows or peak load periods.
- Active open incidents or unstable system conditions.
- Changes tied to regulatory, audit, or organizational policy mandates.
- Automated results containing exceptions requiring accountable risk acceptance.

Do not mandate manual approval for every minor change if conditions can be checked automatically and risk is low. Excessive approvals slow feedback, cause approval fatigue, and lead reviewers to click approve without inspecting evidence.

A practical approach is risk classification:

| Risk level | Examples | Suggested gate mechanism |
|---|---|---|
| Low | Internal changes, no data/API changes, small blast radius | Auto-promotion after quality and health checks |
| Medium | API behavior changes, multi-replica rollout, dependency updates | Auto checks plus owner or approver review per policy |
| High | Database contracts, production permissions, payments, sensitive data, or network boundaries | Full automated evidence plus independent approval before execution |
| Emergency | Hotfix resolving an active user-impacting incident | Bounded emergency/break-glass flow with audit and post-event review |

Risk levels should be defined according to organizational policy and service characteristics. This table is a reference framework, not a mandatory taxonomy.

### 7. Designing informative approval requests

An approval request must show reviewers exactly what they are authorizing. Minimum contents should include:

- Service, environment, and rollout scope.
- Release ID, artifact digest, and source revision.
- Current version and target version.
- Summary of changes and affected downstream dependencies.
- Test, scan, provenance, and policy check results.
- Migration/schema status and rollback compatibility.
- Rollout plan, traffic steps, and estimated timeline.
- Guardrails, abort conditions, and recovery plan.
- Related incident/change record if applicable.
- Requester identity and eligible approver roles.
- Approval expiration timestamp.

Approvals must bind to the exact artifact and environment. If the digest, config version, migration bundle, or traffic scope changes after approval, the prior approval may no longer be valid. The pipeline should create a new request or re-evaluate per policy.

Never present just an Approve button without release identity, diff, and evidence. Reviewers must be able to understand impact and know which conditions they are confirming.

### 8. Separating requesters and approvers

For production environments or high-risk changes, separation of duties can be applied:

- The person creating the change or triggering the release does not self-approve that same change when policy requires independent control.
- Approvers must hold roles appropriate to the service, environment, and change type.
- Security or data changes may require review from specialized owners.
- An approval does not grant extra deployment privileges; the pipeline still uses a scoped service identity.
- Approval decisions and deployment actions are logged separately.

Not every team needs a two-person rule for every release. Rules should be proportional to risk, organization size, and compliance needs. Small teams can use pre-merge reviews, protected environments, or on-call owner approval instead of multi-layer sign-offs.

### 9. Time-bound approvals linked to immutable evidence

An approval should not remain valid indefinitely. Environment state, active incidents, artifacts, or release schedules can change after approval.

Define:

- Approval validity duration.
- Approved artifact digest and config version.
- Environment, region, and rollout scope.
- Automated gates passed at approval time.
- Changes that invalidate the approval.
- How to request re-approval if the release is delayed or inputs change.

For instance, a release is approved for staging-to-production within a specific window. If delayed until the next day and a new incident or migration occurs in the meantime, the pipeline must re-run preflight and policy checks. Old approvals do not replace verifying current state.

Evidence should be stored by run ID and release ID. Even if an approver reviews only a summary, the pipeline must still persist the exact digest, diff, and reports that summary references.

### 10. Policy-as-code for automated gates

Policy-as-code expresses control criteria as versioned, reviewable, and automatically enforceable rules. Instead of each pipeline defining production criteria differently, teams can use shared policies or service-tier policies.

Conceptual policy example:

~~~yaml
promotionPolicy:
  target: production
  required:
    artifact:
      immutableDigest: true
      signatureVerified: true
      provenanceVerified: true
    tests:
      unit: passed
      integration: passed
      contract: passed
    security:
      criticalFindings: 0
      exceptionsReviewed: true
    deployment:
      readiness: true
      smokeTests: passed
      schemaCompatible: true
    observation:
      minimumWindowMinutes: 20
      minimumRequests: 1000
      errorRateBelow: 0.01
      p95WithinSlo: true
  approval:
    requiredForRisk: [high, critical]
    independentApprover: true
    expiresAfterHours: 8
~~~

This is an illustrative example, not a schema for a specific tool. Error rate thresholds, durations, and request counts must reflect actual SLOs, traffic, and risk. For low-traffic services, a 1,000-request requirement may be unsuitable; combine duration, synthetic tests, or specialized evidence instead.

Policies should be tested against pass, fail, missing-data, and exception scenarios. Policy changes must be code-reviewed since a bug can permit unsafe releases or block every release.

### 11. Automated evaluation of metrics and guardrails

For canary or progressive delivery, gates can query metrics by release/version and compare against guardrails.

Example signals:

- Canary error rate stays below threshold and does not degrade significantly versus stable.
- p95/p99 latency stays within SLO.
- CPU, memory, queue depth, and connection pools are not saturated.
- Business transaction success rate does not drop.
- Dependency errors and replication lag do not spike abnormally.
- No critical alerts or new release-related incidents appear.

During evaluation, avoid false conclusions:

- Missing metric data does not equal zero errors.
- Average latency does not represent tail latency.
- User percentage does not equal request or workload percentage.
- Service-level metrics can mask errors concentrated on one replica, route, or tenant.
- Comparing canary and stable must account for request mix and matching time windows.
- A severe correctness bug can justify aborting even while aggregate error rate stays low.

Gates should return reasons and the numbers evaluated—for example, HOLD because the payment route has fewer than 500 requests, or FAIL because canary error rate exceeded the guardrail across three consecutive windows. This is far more actionable than an unexplained red/green status.

### 12. Sample sufficiency, observation windows, and telemetry lag

Do not automatically promote simply because time has elapsed. Sufficient evidence is needed to evaluate critical paths.

Conditions may combine:

- Minimum observation duration.
- Minimum requests/transactions across critical routes.
- At least one cycle of relevant periodic or batch jobs.
- Telemetry data fully ingested and carrying release labels.
- Caches and connection pools warmed up past cold-start phase.
- No pending events likely to alter the conclusion.

If metric collectors are interrupted, the pipeline should transition to HOLD/UNKNOWN. Once telemetry recovers, evaluation may resume if sufficient data remains; otherwise, start a fresh window per policy.

For low-traffic systems, synthetic transactions or controlled tests can verify rare paths. However, synthetic tests do not fully replace live traffic and should be tagged separately in telemetry.

### 13. Handling PASS, FAIL, HOLD, and WAIVED

A clear outcome model prevents pipelines from misinterpreting states:

| Status | Meaning | Action |
|---|---|---|
| PASS | All mandatory conditions have evidence and passed | Allow advancing per policy |
| FAIL | One or more mandatory conditions failed | Stop gate; fix, abort, or roll back |
| HOLD/UNKNOWN | Insufficient data, missing telemetry, or inconclusive conditions | Wait, collect more evidence, or require investigation |
| WAIVED | Exception accepted by an authorized party | Proceed only within exception scope and expiration |
| EXPIRED | Approval or evidence exceeded validity window | Re-run checks and request re-approval if needed |

WAIVED must never be treated as an ordinary PASS. Exceptions must state which condition is waived, rationale, residual risk, mitigations, owner, and expiration timestamp. Certain checks—such as artifact signature verification or sensitive access controls—may be non-waivable by policy.

### 14. Exceptions and emergency releases

In some situations, a release must proceed quickly to mitigate an incident. An emergency path does not mean abandoning all controls.

An emergency path should:

- Clearly define activation criteria and authorized roles.
- Restrict eligible services, environments, artifacts, and change scope.
- Retain non-bypassable baseline checks such as artifact identity and trusted origin.
- Record rationale, incident ID, requester, and risk acceptor.
- Set an expiration on the exception and monitor post-deployment.
- Run skipped checks as soon as the system stabilizes.
- Conduct a post-incident review and update policies if warranted.

Never use emergency approvals to rubber-stamp routine releases delayed by poor planning. Repeated use of the emergency path signals that processes or automation need improvement.

### 15. Combining approval and auto-promotion in one pipeline

A single pipeline can blend automation and approval:

1. CI builds the artifact and attaches its digest.
2. Tests, scans, provenance, and policy checks run automatically.
3. The artifact deploys to the test environment.
4. Integration, contract, and smoke tests evaluate the environment.
5. Staging or canary receives a small traffic share.
6. The promotion controller evaluates health, business metrics, and sample size.
7. If risk is low and policy permits, the pipeline increases traffic automatically.
8. If the release requires approval, the pipeline pauses awaiting an approver.
9. After approval, the pipeline verifies the approval remains valid and gates have not changed.
10. Production rollout proceeds, then post-release gates verify and record results.

Crucially, approval must not invalidate automated checks. After an approver signs off, the pipeline must still verify artifact digest, environment, policies, and current state before executing.

### 16. Preventing stale or mis-scoped approvals

An approval can become invalid if:

- The artifact digest changes.
- Source revision or manifests are modified.
- Config/secret references change in ways affecting behavior.
- Migration bundles or schema versions change.
- Target environment or region changes.
- Traffic scope or rollout plan changes.
- The approval expires.
- A new incident emerges or guardrails change state.

Pipelines should bind approvals to an identified release snapshot. If critical inputs change, create a new snapshot and re-evaluate. Never reuse approvals merely because branch names or version strings match.

### 17. Example: production gate for orders-api

Suppose the team is preparing to promote `orders-api 5.4.0` from canary to 100% production. The release modifies database queries and introduces a new payment flow.

**Artifact gate:** verifies image digest, provenance, signature, and source revision. All mandatory tests, dependency scans, and contract tests must pass.

**Environment gate:** confirms schema is expanded, the old stable version remains compatible, workload identity and secret references match production, and database pool capacity is available.

**Canary gate:** 10% traffic has run for the minimum window. Error rate, p95 latency, payment success, database pool wait, and dependency errors stay within guardrails. The payment route must have representative transaction volume.

**Risk gate:** because the release modifies payment flows and data, policy requires independent approval from the service owner or release approver. The request displays digest, diff, metrics, migration status, and rollback plan.

**Approval:** an authorized role reviews the evidence and accepts the specified production scope. The approval is bound to the release snapshot and has an expiration.

**Revalidation:** prior to promotion, the pipeline verifies digest/config are unchanged, approval has not expired, no new incidents exist, and telemetry remains active.

**Promotion:** traffic ramps through predefined steps. Each step runs health and business gates. If payment success drops past threshold, the pipeline halts traffic increases and triggers the abort flow.

**Post-release:** after reaching 100%, the system continues monitoring SLOs and records release evidence. The release closes only once post-checks pass.

### 18. Integrating gates with CI/CD systems

Different CI/CD platforms implement gates differently, though common patterns include:

- **Job status:** test or scan steps return success/failure status.
- **Protected environments:** require permissions or approvals before jobs may deploy.
- **Policy evaluation:** an engine evaluates manifests, artifact metadata, or scan results.
- **Deployment controller:** manages rollouts and automatically pauses/promotes based on metrics.
- **External checks/statuses:** ingests results from testing, security, observability, or change management tools.
- **Manual approval tasks:** holds the pipeline awaiting an authorized role.

During integration, standardize result formats, release identities, timeouts, and behavior when external services fail to respond. An unreachable approval system must never default to approved. Depending on risk level, the pipeline can HOLD until recovery or follow a controlled emergency procedure.

### 19. Observability and auditing of gate decisions

Each gate execution should store:

- Gate ID and policy version.
- Run ID, release ID, service, and environment.
- Artifact digest, source revision, and config version.
- Evaluated conditions and data sources.
- Observed values, thresholds, and per-condition results.
- Start/end timestamps and data windows.
- Overall status: PASS, FAIL, HOLD, WAIVED, or EXPIRED.
- Approving user/identity or automation making the decision.
- Waiver rationale, expiration, and mitigations if applicable.
- Subsequent action: promote, pause, abort, or roll back.

Never write secrets, tokens, or sensitive payloads into evidence. Store references to access-controlled reports instead of copying sensitive data into pipeline logs.

Dashboards should show which gate a release is waiting on, who is authorized to act, what evidence is missing, and when approvals expire. This reduces wait times without sacrificing control.

### 20. Common mistakes

**Treating approval as a rubber-stamp button.** If reviewers cannot see artifacts, scope, diffs, metrics, and rollback plans, decisions lack sufficient basis.

**Requiring manual approval for every step.** Excessive approvals create bottlenecks and fatigue. Automate measurable conditions and reserve approval for risk-appropriate decisions.

**Allowing promotion when metrics have no data.** Missing data is not proof of system health. Use HOLD/UNKNOWN and restore telemetry before deciding.

**Using identical thresholds for every service.** Traffic, SLOs, and risks vary. Guardrails must reflect each service's baseline and contracts.

**Not binding approvals to artifact digests.** Artifacts can change after approval. Approvals must bind to a specific snapshot and expire if critical inputs change.

**Skipping revalidation after approval.** Environments or incidents can change while waiting. Revalidate before execution.

**Allowing release creators to self-approve high-risk changes.** This undermines control independence. Enforce separation of duties per policy.

**Treating WAIVED as PASS.** Exceptions carry residual risk and expirations. Record owners, reasons, and mitigations.

**Auto-rolling back based on a single metric.** A single signal can be noisy or miss correctness issues. Combine guardrails, severity, and runbooks; confirmed severe errors can still trigger immediate abort.

**Omitting post-release gates.** Successful deployment does not prove users receive correct results. Post-check health, SLOs, and business outcomes.

### 21. Approval and promotion gate design checklist

Before introducing gates into CI/CD, teams should verify:

- [ ] Each gate has a clear objective, scope, inputs, rules, outcomes, and actions.
- [ ] Quality, environment, deployment, promotion, and approval gates are distinguished.
- [ ] Automated conditions are measurable and backed by trustworthy data sources.
- [ ] PASS, FAIL, HOLD/UNKNOWN, WAIVED, and EXPIRED have consistent semantics.
- [ ] Missing telemetry or missing evidence is never treated as PASS.
- [ ] Guardrails align with service, route, release, and SLO characteristics.
- [ ] Observation windows and sample sizes cover critical flows.
- [ ] Approval requests display artifact digest, scope, diff, test results, and rollback plan.
- [ ] Approvals bind to a release snapshot and have an expiration.
- [ ] Changes to critical inputs invalidate approvals or force revalidation.
- [ ] Approver roles and separation of duties align with risk levels.
- [ ] Exceptions include rationale, owner, expiration, and mitigations.
- [ ] Emergency paths are bounded and audited.
- [ ] Pipelines continue checking policies after approval is granted.
- [ ] Post-release gates verify health and business outcomes.
- [ ] Evidence is stored by run/release ID and contains no secrets.
- [ ] Policies are versioned, reviewed, and tested against PASS/FAIL/UNKNOWN scenarios.

### Conclusion

Approval gates and promotion gates determine when an artifact or release qualifies to advance in CI/CD. Measurable criteria such as tests, scans, readiness, metrics, and sample sizes should be evaluated automatically; authorized people step in when changes carry higher risk or require operational context. Every decision must bind to the exact artifact, environment, evidence, and validity window. When pipelines distinguish PASS, FAIL, HOLD, and WAIVED, revalidate after approval, and maintain thorough audit trails, delivery can be automated while preserving control and accountability.
