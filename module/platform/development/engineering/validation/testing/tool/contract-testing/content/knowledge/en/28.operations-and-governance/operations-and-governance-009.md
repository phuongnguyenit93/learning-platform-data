# Completion Checklist and Adoption Expansion Plan

A contract testing program is not complete merely because a few Pact tests or Spring Cloud Contract generated tests turn green. To bring contract testing into stable operations, teams must prove critical services have managed contracts, consumers and providers hold clear accountability, verification results bind to exact versions, pipelines block incompatible deployments, and enough evidence is preserved to investigate incidents.

This lesson serves as an operational checklist and expansion plan for Java/Spring contract testing programs using Pact, Pact Broker, and Spring Cloud Contract. It helps teams determine what is finished, what gaps remain, who owns each piece, and when to expand to the next service.

**Completion is a provable state backed by evidence, ownership, and repeatable workflows.** A service counts as having adopted contract testing only when contracts stem from real consumer behavior, provider verification runs against the implementation being protected, results publish under accurate versions, release gates use accurate deployment inventories, and teams can handle mismatches, exceptions, rollbacks, and contract evolution.

This lesson belongs to the **Operations and Governance** chapter, within the scope of automating contract testing using Java/Spring, Pact, Pact Broker, and Spring Cloud Contract. The focus is assessing readiness, completing checklists, establishing governance, measuring effectiveness, and expanding the program by risk rather than rolling out tools indiscriminately.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Define completion criteria for a service adopting contract testing.
2. Collect consumer, provider, Broker, CI/CD, and deployment evidence.
3. Distinguish configured, executed, verified, and release-gate-enforced states.
4. Establish ownership for contracts, provider states, test data, artifacts, and pipelines.
5. Build a checklist before admitting a service into formal support scope.
6. Assess contract quality and reliability of verification results.
7. Manage exceptions, pending/WIP contracts, and missing evidence.
8. Measure adoption, compatibility coverage, response times, and flake rates.
9. Plan pilots, phased service-group expansion, and organization-wide standardization.
10. Manage versioning, migrations, deprecation, and deployment records.
11. Establish review cadences and continuous improvement.
12. Build an action plan with owners, deadlines, exit criteria, and evidence.

## 2. Completion Criteria: Beyond a Green Pipeline

A pipeline may be green yet the program remains incomplete if:
- Only consumer mock tests run without provider verification.
- Pacts are generated yet never published, or published with wrong participant versions.
- Provider verification runs against mocks instead of the real implementation.
- Stub Runner fetches dynamic `latest`, making builds non-reproducible.
- Pact Broker lacks accurate deployment records.
- `can-i-deploy` does not sit before deployment.
- CI skips contract tests while jobs still report success.
- No owner handles mismatches or contract changes.
- Consumers running in production are excluded from compatibility policies.
- No evidence proves which tests actually executed.

Evaluate across these layers:

| Layer | Completion condition | Evidence |
|---|---|---|
| Contract source | Consumer expectations capture real behavior | Consumer tests and Pact artifact or SCC contract source |
| Consumer verification | Consumer client tested against matching contract/stub | Test report and resolved artifact |
| Provider verification | Provider implementation verified against relevant contracts | Pact verification or SCC generated test report |
| Version/provenance | Evidence binds to immutable versions | Commit SHA, artifact coordinates/digest, participant version |
| Compatibility gate | Candidate checked prior to deploy | `can-i-deploy` result or equivalent gate report |
| Deployment inventory | Environment records reflect running versions | Pact Broker deployment records or integrated inventory |
| Operations | Owners, runbooks, alerts, and exception process exist | RACI, runbooks, tickets, and review records |
| Governance | Policies cover evolution, retention, access, and deprecation | Published and reviewed conventions |

Never conflate three states:
1. **Configured:** dependencies/tasks/annotations declared.
2. **Executed:** tests actually ran in a runner and produced reports.
3. **Enforced:** results permit or block releases.

A mature program requires evidence for all three.

## 3. Definition of Done for a Service

A service can enter the adopted contract testing list once the minimum conditions below are met.

### 3.1. Boundaries and ownership

- [ ] Provider and actual consumers are identified.
- [ ] HTTP, messaging, or gRPC boundaries requiring protection are listed.
- [ ] Accountable owner exists for each contract.
- [ ] Contact/escalation path exists for mismatches.
- [ ] Rules define who approves contract changes.
- [ ] External dependencies out of contract scope are listed.

### 3.2. Consumer evidence

- [ ] Consumer tests invoke the application's real client/adapter.
- [ ] Pact interactions or SCC consumer-facing tests describe behavior the consumer depends on.
- [ ] Matchers are strict enough to catch breaking changes without locking irrelevant data.
- [ ] Tests assert required status, headers, body, or message semantics.
- [ ] Test data is independent and reproducible.
- [ ] Test reports prove tests ran, not merely configured.
- [ ] Pacts publish with immutable consumer versions if using Pact.

### 3.3. Provider evidence

- [ ] Provider verification runs against the real implementation.
- [ ] Provider state setups can run independently.
- [ ] Provider version in reports matches the candidate artifact version.
- [ ] Mismatch reports include interaction/path and expected/actual.
- [ ] Verification results publish or store in a queryable location.
- [ ] Generated SCC tests are discovered and executed if using SCC.
- [ ] Stub artifacts build from contract sources with immutable versions.

### 3.4. Release integration

- [ ] Contract verification is a dependency of release pipelines.
- [ ] Pipelines fail when required verifications fail.
- [ ] Pipelines never treat skipped/not-generated/unknown as PASS.
- [ ] Compatibility gates execute before deploy.
- [ ] Gates evaluate deployed consumer versions or versions within support policy.
- [ ] Deployed artifacts match artifacts that passed gates.
- [ ] Deployment records write only after rollout succeeds.
- [ ] Rollbacks update inventory/deployment metadata.

### 3.5. Operations and governance

- [ ] Mismatch handling runbooks exist.
- [ ] Exception workflows require approvers and expirations.
- [ ] Policies exist for versioning, deprecation, and retention.
- [ ] Credentials and Broker/repository permissions are managed.
- [ ] Logs/reports leak no secrets or PII.
- [ ] Dashboards or adoption reports exist.
- [ ] Review cadences exist for contracts and consumer inventories.
- [ ] Plans exist to close remaining gaps.

If any critical condition is unmet, mark the service `Partial` or `Pilot` rather than fully adopted. Accurate labeling stops release teams from relying on non-existent protection.

## 4. Program-Level Checklist

Beyond per-service checklists, programs must verify shared operational capabilities.

| Area | Governance question | Required evidence |
|---|---|---|
| Standards | Are participant/version/branch naming conventions defined? | Engineering standard |
| Toolchain | Are Pact/SCC/JDK/build plugin versions managed? | Version catalog/BOM/build policy |
| Broker | Does the Broker have backups, access control, and retention policies? | Operations runbook |
| Artifact repository | Do SCC stub artifacts use immutable coordinates? | Repository policy |
| CI/CD | Are gates enforced with audit trails? | Pipeline definitions/build logs |
| Deployment | Do deployment records match reality? | Environment inventory reconciliation |
| Ownership | Who fixes consumers, providers, contracts, and test setups? | RACI/ownership map |
| Exceptions | Do waivers have time limits and expirations? | Exception register |
| Metrics | Are coverage, verification freshness, and flake rates measured? | Dashboards/reports |
| Adoption | Is there a roadmap and criteria to pick next services? | Rollout plan |

A program checklist is not completed once and forgotten. Review it periodically as services are added, platforms change, tools upgrade, or deployment topologies evolve.

## 5. Classifying Adoption Status

Use a consistent taxonomy so teams do not self-declare "done" against different standards.

| State | Meaning | Transition criteria |
|---|---|---|
| Not assessed | Boundaries and ownership not yet surveyed | Inventory and owner assigned |
| Planned | Service and scope selected | Scope, milestones, and acceptance criteria exist |
| Pilot | Trialing on select interactions | Consumer/provider evidence and feedback exist |
| Partial | Some boundaries have tests yet lack release enforcement | Close missing evidence/gate gaps |
| Enforced | Required contracts run and gates are enforced | Observe stability across releases |
| Operational | Runbooks, metrics, owners, and review cadence in place | Maintain periodically |
| Exception | Temporarily accepted gap | Remediate before expiry or renew with review |
| Retired | Service/boundary decommissioned | Confirmed by deployment/consumer inventory |

Never merge `Enforced` and `Operational`. A gate may enforce yet Broker/deployment records remain poorly operated; conversely, a team may have runbooks while gates remain advisory. Both enforcement and sustainable operations are needed.

### Status per boundary

A service can hold different statuses simultaneously:
- HTTP boundary: `Enforced`.
- Kafka event boundary: `Pilot`.
- gRPC boundary: `Not assessed`.

Dashboards should store status per boundary when services span protocols. An overall label can take the lowest critical-boundary tier or explicitly display coverage to avoid implying total protection.

## 6. Ownership and RACI

Contract testing is a shared responsibility across consumer, provider, and platform/release teams. Never hand the entire program to one QA team or a single Broker administrator.

Illustrative RACI:

| Activity | Consumer team | Provider team | Platform/DevEx | Release/SRE |
|---|---|---|---|---|
| Define consumer behavior | A/R | C | I | I |
| Author consumer Pact | A/R | C | C | I |
| Write SCC provider contract | C | A/R | C | I |
| Provider verification | C | A/R | C | I |
| Operate Broker/repository | I | I | A/R | C |
| CI templates/toolchain | C | C | A/R | C |
| Compatibility gate policy | C | C | R | A |
| Deployment records | I | C | C | A/R |
| Exception approval | C | C | R | A |
| Contract deprecation | A/R if consumer-owned | A/R if provider-owned | C | C |

RACI must reflect actual organizational structure. With Pact, consumers usually own Pact definitions while providers own verification. With Spring Cloud Contract, providers usually own contract DSLs, generated provider tests, and stub artifacts; consumers own testing clients against stubs. Document these differing ownership models explicitly during service onboarding.

### Every contract needs a reachable owner

Owner metadata can live in internal catalogs/service registries without embedding into contract artifacts. Capture at minimum:
- Team/service owner.
- Contact/escalation channel.
- Repository/source of truth.
- Contract review approver.
- Exception approver.
- Support window/deprecation policy.

When owners leave teams or services transfer ownership, update records before contracts become orphaned.

## 7. Selecting Services for Expansion

Do not roll out alphabetically or pick only the easiest services while ignoring risk. Prioritize by integration risk and early-feedback value.

A simple scoring model:

| Criterion | Low score | High score |
|---|---|---|
| Business criticality | Low-impact internal utility | Critical transaction/revenue flow |
| Consumer count | Single consumer | Many independent consumers |
| Change frequency | Infrequent changes | Frequent API evolution |
| Incident history | Few integration errors | Past contract-drift incidents |
| Deployment independence | Synchronized releases | Independent deploys, hard to coordinate |
| Protocol complexity | Single HTTP endpoint | HTTP + events + gRPC/streaming |
| Readiness | Solid tests/builds/owners | Lacks owners, versioning, or CI foundation |

Score each criterion 1 to 5, then select services combining high risk and learning value with enough readiness to pilot. A critical service lacking owners or test isolation may need foundational prep before piloting.

### Do not prioritize solely by endpoint count

Endpoint counts fail to reflect risk. One event broadcast to dozens of consumers can outweigh a service with many internal endpoints and few dependencies. Prioritize by dependency graphs and failure impact.

## 8. Phased Expansion Roadmap

A rollout can span five stages. Timelines depend on team count, complexity, and platform capacity; avoid rigid commitments before measuring baselines.

~~~mermaid
flowchart LR
    A["Assess"]
    B["Pilot"]
    C["Standardize"]
    D["Expand"]
    E["Operate and improve"]

    A --> B --> C --> D --> E
~~~

### Phase 1 — Assess

- Build service/consumer inventory.
- Identify HTTP, messaging, and gRPC boundaries.
- Identify owners and release topologies.
- Collect baseline test/incident metrics.
- Assess CI, artifact repository, and Broker readiness.
- Select one or two pilot boundaries.

Exit criteria:
- Scope and owners confirmed.
- Toolchain and source of truth selected.
- Acceptance criteria and rollback plan defined for pilot.

### Phase 2 — Pilot

- Write consumer tests for high-value interactions.
- Publish Pacts or build SCC contracts/stubs.
- Run provider verification.
- Integrate reports into CI.
- Run gates initially in advisory mode if needed.
- Investigate mismatches and tune matchers.
- Measure runtimes, flake rates, and maintenance cost.

Exit criteria:
- Consumer and provider evidence exists.
- Teams can reproduce and resolve mismatches.
- Versioning/provenance are accurate.
- Pilot produces no false PASSes from skipped tests or stale artifacts.
- Review captures lessons learned and gaps.

### Phase 3 — Standardize

- Standardize naming/versioning policies.
- Build reusable CI templates.
- Standardize Broker/repository access.
- Standardize test data isolation.
- Create runbooks and exception processes.
- Establish dashboards and ownership catalogs.
- Promote pilot gates from advisory to enforced once ready.

Exit criteria:
- At least one standard workflow can be adopted by other teams.
- Tool versions are pinned.
- Gate decisions have audit trails.
- Exceptions carry owners/expirations.

### Phase 4 — Expand

- Pick next services by risk score.
- Onboard boundary by boundary.
- Reuse templates rather than ad-hoc pipeline copy-pasting.
- Track adoption by service and protocol.
- Verify deployed consumer versions.
- Expand to messaging/gRPC once tooling support and test strategies are clear.

Exit criteria:
- Every new service has owners, scope, evidence, and rollout decisions.
- Existing gate reliability does not degrade.
- Platform capacity suffices to support onboarding and operations.

### Phase 5 — Operate and improve

- Review metrics and incidents.
- Audit stale deployment records.
- Clean up obsolete contracts per retention policy.
- Upgrade Pact/SCC/Gradle/JDK under control.
- Fix flaky tests and improve matcher quality.
- Review expiring exceptions.
- Periodically re-evaluate service inventories and risk scores.

Exit criteria are never "done forever." This is a continuous operational loop.

## 9. Designing a Controlled-Scope Pilot

Pilots should be small enough to debug deeply, yet realistic enough to test end-to-end workflows.

A well-scoped pilot typically includes:
- One provider and at least one real consumer.
- One or a few critical interactions.
- One clear protocol boundary.
- Isolatable provider states/test fixtures.
- CI pipelines capable of publishing artifacts.
- One environment to test compatibility/deployment metadata.
- Owners from both consumer and provider teams.

Avoid piloting solely between two modules inside one monolithic build if the end goal is independent deployment across repositories. Pilots should mirror real deployment topologies, or explicitly note untested aspects.

### Pilot scope statement

Document:
- Service/provider.
- Consumer(s).
- Boundary/protocol.
- Selected interactions.
- Consumer/provider versions.
- Toolchain.
- CI jobs.
- Broker/repository.
- Environment.
- Success criteria.
- Out-of-scope behavior.
- Owner and review deadline.

A pilot should never try to cover an entire API immediately. Pick interactions consumers truly depend on that carry high risk.

## 10. Standardizing Contract Quality

As adoption scales, contract quality matters far more than contract file counts.

Review questions:
- Were contracts generated from consumer behavior or guessed?
- Does the consumer genuinely use every field/header?
- Are matchers strict enough for critical fields?
- Are matchers so broad that breaking changes slip past?
- Are required/optional/null/absent semantics explicit?
- Is array ordering truly a contract requirement?
- Are error statuses and negative cases described?
- Are provider states clearly named and independent?
- Are messaging destinations, headers, keys, and event versions checked?
- Are gRPC methods/statuses/metadata protected?
- Do contracts contain sensitive data?

### Avoiding the two matcher extremes

**Too strict:** every value is literal, including timestamps, generated IDs, and trivial metadata. This makes tests flaky and blocks safe provider evolution.

**Too loose:** every field uses type matchers or optionality, including statuses, routing keys, tenants, identifiers, and business states. This prevents contracts from catching consumer-breaking errors.

Every matcher needs a rationale tied to consumer dependency. Once consumers start depending on a new field, update contracts to protect it.

## 11. Standardizing Versioning and Provenance

Programs must mandate:
- Participant versions are immutable build identities.
- Branch metadata is stored separately.
- Pact revisions link to consumer versions.
- Provider verification results link to provider versions.
- Stub artifact coordinates are never overwritten.
- Docker image digests propagate through gates and deployments.
- Deployment records reflect only actual running artifacts.
- Plugin/framework versions are pinned.
- Schema/contract source revisions are recorded.

Illustrative manifest:

~~~yaml
service: catalog-service
build:
  version: a72d911
  commit: a72d911
  imageDigest: sha256:example-digest
contracts:
  pactProviderVerification: PASS
  pactRevision: pact-revision-id
  springCloudContract:
    stubCoordinates: com.example:catalog-service:2.4.2:stubs
    providerTests: PASS
toolchain:
  jdk: "17"
  pactPlugin: pinned-version
  springCloudContract: pinned-version
deployment:
  environment: staging
  recorded: false
~~~

This is an illustrative structure, not a mandatory Pact Broker schema. Actual values should come from build pipelines and artifact metadata.

## 12. Managing Pact Broker as an Operational Service

Pact Broker stores Pact documents and verification/deployment relationships. Once integrated into release processes, the Broker requires an owner and operational controls.

Checklist:
- [ ] Operational owner and escalation path exist.
- [ ] Backup/restore procedures exist.
- [ ] Monitoring tracks availability and storage.
- [ ] Access controls separate read/publish/admin roles.
- [ ] Secrets rotate on schedule.
- [ ] Retention policies cover Pact/verification/deployment records.
- [ ] Upgrade and compatibility procedures exist.
- [ ] Outage handling procedures exist.
- [ ] Audit/logging meet organizational standards.
- [ ] CI can check Broker health.

### Broker outages and release policy

If the Broker is unreachable during compatibility gates, the outcome is `UNKNOWN` or incomplete. Organizations must explicitly decide between fail-closed or governed exception workflows. Never automatically treat connection errors as PASS.

When granting exceptions:
- Scope strictly to specific services/environments.
- Assign a designated approver.
- Set an expiration date.
- Require compensating evidence.
- Include a plan to restore the gate.
- Log an audit trail.

## 13. Managing Spring Cloud Contract Stub Artifacts

With SCC, stub artifacts typically publish to Maven repositories and consumers resolve them via Stub Runner.

Checklist:
- [ ] Contract sources have owners.
- [ ] Generated provider tests execute.
- [ ] Stub mappings generate from the exact same source revision.
- [ ] Artifact coordinates clarify group/artifact/version/classifier.
- [ ] Release versions are immutable.
- [ ] Consumer tests pin exact versions.
- [ ] Repository retention fits needs.
- [ ] Credentials are managed securely.
- [ ] Resolved coordinates are recorded in reports.
- [ ] Old stub versions persist long enough for supported consumers.

Never repurpose Pact Broker as a Maven repository for SCC stub artifacts. When using both, manage artifact types, versions, and evidence separately.

## 14. Governance for Contract Changes

Review every contract change by impact:
- Which consumers use the field/method/event?
- Which provider versions are deployed?
- Is the change additive or breaking?
- Is a migration/overlap period required?
- Must the consumer or provider deploy first?
- Are dual-read/dual-write or versioned-event strategies needed?
- When will the old contract retire?
- Which verifications must rerun?

### Change classification

| Change type | Example | Governance |
|---|---|---|
| Additive | Add optional response field | Review consumer behavior and parser compatibility |
| Restrictive | Previously optional field becomes required | Assess legacy consumers |
| Semantic | Status value changes meaning | Requires business review and migration |
| Structural | Rename field, change nesting | Check wire/JSON/source compatibility |
| Transport | Change destination or RPC method | Plan rollout and dual support if needed |
| Removal | Delete endpoint/event/field | Retire only once zero supported consumers remain |

Seemingly additive changes can still break strict parsers rejecting unknown fields or alter semantics. Evaluate against real consumer behavior.

### Deprecation lifecycle

Typical workflow:
1. Announce deprecation and migration path.
2. Publish new contracts or versioned interactions.
3. Support both old and new during overlap periods if needed.
4. Track consumer adoption.
5. Verify no deployed consumers rely on legacy behavior.
6. Update deployment inventory.
7. Remove old contracts/implementations per retention policy.

Never delete a contract merely because traffic looks absent over a short interval. Combine ownership, deployment records, and usage evidence.

## 15. Exception Management

Exceptions are temporary measures when valid reasons justify deferring enforcement of a contract or gate. They must never become the default state.

An exception record should contain:
- Service/provider/consumer.
- Environment.
- Boundary/interaction.
- Rationale.
- Risk/impact.
- Compensating evidence.
- Approver.
- Owner accountable for remediation.
- Creation and expiration dates.
- Closure plan.
- Monitoring during the exception window.

Example:

~~~yaml
exception:
  id: CT-EX-014
  service: catalog-service
  environment: staging
  boundary: product-search
  reason: "Consumer Pact not yet published by legacy client"
  risk: "Compatibility not yet verified automatically"
  compensatingEvidence: "Manual integration test report"
  owner: catalog-platform-team
  approver: release-engineering
  expires: 2027-01-15
  status: OPEN
~~~

Never use exceptions to waive known mismatches without owners and expirations. Expired exceptions must automatically surface in reviews/alerts; never auto-renew.

## 16. Effectiveness Metrics

Counting Pact files alone does not tell whether a program lowers risk. Metrics must reflect coverage, freshness, reliability, and operational outcomes.

| Metric | Meaning | Usage |
|---|---|---|
| Boundary adoption | Rate of critical boundaries with contract workflows | Track adoption scope |
| Consumer publication rate | Rate of consumer builds successfully publishing Pacts | Spot publish pipeline errors |
| Provider verification coverage | Rate of required provider versions holding verification evidence | Spot provider gaps |
| Gate enforcement rate | Rate of release candidates passing through mandatory gates | Distinguish advisory/enforced |
| Missing evidence rate | Rate of `UNKNOWN` gates from missing records | Improve provenance |
| Contract failure rate | Verification fail rate across interactions/builds | Track compatibility issues |
| Flaky rate | Unstable test failure rate | Prioritize reliability work |
| Time to diagnose | Elapsed time from failure to clear root cause | Gauge report/runbook quality |
| Exception age | Duration exceptions stay open | Control technical debt |
| Stale deployment records | Records mismatched against environment inventories | Improve Broker data |
| Integration incidents | Post-deploy incompatibility incidents | Measure final outcome |

### Sample definitions

- Adoption = critical boundaries reaching `Enforced` / total identified critical boundaries.
- Missing evidence rate = gate runs `UNKNOWN` due to missing data / total gate runs.
- Flaky rate = non-reproducible failures under identical inputs / total test failures.
- Time to diagnose = elapsed time from failure timestamp to documented root cause.

Define denominators clearly. Incomplete service inventories artificially inflate adoption percentages. Record both absolute counts and percentages.

### Avoid targets aimed solely at pretty dashboards

Base targets on baselines and risks. For instance, reducing missing evidence and stale deployment records usually helps more than inflating Pact counts. Never incentivize teams to add useless interactions to pad coverage.

## 17. Dashboards and Operational Reviews

Dashboards should answer:
- Which services/boundaries are `Enforced`?
- Which consumers/providers lack evidence?
- Which verifications are stale?
- Which gates are `UNKNOWN`/`FAIL`?
- Which exceptions near expiration?
- Which stub artifacts are consumers resolving?
- Which deployment records mismatch inventories?
- Which flaky tests affect releases?
- Which services lack owners?

Illustrative review cadence:

| Cadence | Activity | Lead |
|---|---|---|
| Per build | Publish/verify contracts and store reports | Consumer/provider teams |
| Per deployment | Compatibility gate and record deployment | Release pipeline |
| Weekly | Review gate failures, `UNKNOWN`, and exceptions | Service/platform owners |
| Monthly | Review adoption, stale records, flake rates | Engineering enablement |
| Quarterly | Review toolchain, retention, deprecation, and risk inventory | Architecture/platform governance |

Adjust cadence to release frequency. Teams deploying daily need stronger automation rather than relying on monthly manual reviews.

## 18. Freshness and Stale Evidence

Older evidence is not automatically worthless, yet may not describe the current candidate. Track:
- Does the Pact consumer version match the released build?
- Does the provider verification result bind to the candidate version?
- Was the stub artifact generated from the right latest contract revision?
- Did tool/plugin versions change?
- Do deployment records match environment inventories?
- Did consumer/provider code change since verification?

Set freshness policies by evidence type and release risk rather than one blanket timeframe across all services. For example, an immutable provider candidate can reuse verification bound to its exact digest; an older deployment record stays valid while the running version is unchanged. Conversely, `latest` branches or mutable tags lack sufficient provenance.

## 19. Managing Flaky Tests and Reliability

Contract tests often involve provider states, external dependencies, ports, queues, and asynchronous behavior. Flaky tests gradually erode gate adherence.

Track:
- Test durations and timeouts.
- Retry counts.
- Shared resource usage.
- Test order dependencies.
- Dynamic version resolution.
- Broker/repository availability.
- Test skips/ignores.
- Parallel execution.
- Provider state cleanup.

Handling workflow:
1. Record the initial failure prior to rerunning.
2. Identify the failing interaction and phase.
3. Collect raw reports.
4. Build an MRE.
5. Isolate data/resources.
6. Fix the root cause.
7. Re-run the MRE and appropriate suites.
8. Log flaky classification and fix.

Never auto-retry until green and discard the first failure. Retries help identify flakes, yet the initial failure remains vital evidence to preserve.

## 20. Security and Data in Contract Artifacts

Contract artifacts can hold request/response examples, headers, IDs, and message payloads. Governance must mandate:
- No secrets inside Pacts or SCC contracts.
- Synthetic test data only.
- Credential redaction in logs.
- Scoped publish/read/admin permissions.
- Separation of Broker credentials from deploy credentials.
- Token management via CI secret stores.
- No production payloads in examples unless sanitized per policy.
- Internal retention and deletion rules.
- Access audits when artifacts contain sensitive data.

Contracts are artifacts that outlive single CI jobs. Treat them as persisted source/build artifacts, not ephemeral logs.

## 21. Controlled Toolchain Upgrades

Pact, Pact plugins, Pact Broker, Spring Cloud Contract, Spring Boot, Gradle/Maven, and the JDK can upgrade independently. Toolchain changes can impact:
- Pact specification/plugin compatibility.
- DSL syntax.
- Generated test names/paths.
- Stub artifact formats.
- Test engine discovery.
- Serialization/matching behavior.
- Broker API/CLI flags.
- Runtime requirements.

An upgrade plan should:
1. Record current versions.
2. Select target versions and compatibility notes.
3. Trial on a pilot service.
4. Run consumer tests and provider verification.
5. Diff reports/artifacts.
6. Test Broker publish/selectors/`can-i-deploy`.
7. Update CI templates.
8. Roll out by service wave.
9. Retain rollback paths if plugins/runtimes conflict.

Avoid upgrading toolchains simultaneously with major contract changes when fault attribution becomes unclear. If forced together, separate commits/stages and retain distinct evidence.

## 22. Onboarding Plan for a New Service

An onboarding checklist usable as a runbook:

### Before onboarding

- [ ] Service owner and consumer owners confirmed.
- [ ] Boundaries/protocols listed.
- [ ] Release/deployment topology understood.
- [ ] Existing CI/build tools surveyed.
- [ ] Test isolation feasible.
- [ ] Broker/repository access ready.
- [ ] Critical interactions selected.
- [ ] Acceptance criteria documented.

### During onboarding

- [ ] Create consumer tests or provider-owned SCC contracts per selected model.
- [ ] Build/publish artifacts with immutable versions.
- [ ] Run provider verification.
- [ ] Run consumer stub tests if applicable.
- [ ] Collect reports.
- [ ] Test the compatibility gate.
- [ ] Inspect deployment records.
- [ ] Verify failure and exception paths.
- [ ] Confirm the team can read mismatches.

### After onboarding

- [ ] Record adoption status per boundary.
- [ ] Document owner and escalation path.
- [ ] Add service to dashboards.
- [ ] Log remaining gaps and action items.
- [ ] Promote gate to `Enforced` once exit criteria pass.
- [ ] Schedule next review.

## 23. 30/60/90-Day Action Plan

Timelines below illustrate planning milestones, not universal commitments.

| Milestone | Goal | Deliverables | Exit criteria |
|---|---|---|---|
| 0–30 days | Assess and pilot | Inventory, owner map, one pilot boundary, baseline metrics | Reproducible consumer/provider evidence |
| 31–60 days | Standardize | CI templates, version policy, runbooks, basic dashboard | One standard pipeline with gate and audit trail |
| 61–90 days | Expand | Onboard next service wave, review exceptions, track metrics | Priority critical boundaries reach `Enforced` per approved target |

### 0–30 days: Assess and pilot

- Pick a provider with at least one real consumer.
- Finalize Pact or SCC model for the boundary.
- Author one critical interaction.
- Run provider verification.
- Publish evidence.
- Verify Broker/repository behavior.
- Run gates in advisory mode first.
- Log mismatches and investigation times.

### 31–60 days: Standardize

- Standardize naming/versioning.
- Build reusable pipeline steps.
- Pin toolchains.
- Establish role/secret policies.
- Standardize report formats.
- Write runbooks and exception templates.
- Enforce gates for pilot once evidence stabilizes.

### 61–90 days: Expand

- Select additional services by risk score.
- Train owners.
- Onboard boundary by boundary.
- Monitor missing evidence/flaky/stale records.
- Review adoption and adjust scope.
- Publish honest status, including `Partial`/`Exception`.

## 24. Sample Service Adoption Record

A structured record unifies status across dashboards and reviews:

~~~yaml
service: catalog-service
owner: catalog-platform-team
consumers:
  - order-service
  - search-service
boundaries:
  - name: product-http-api
    protocol: HTTP
    contractTool: Pact
    adoption: ENFORCED
    consumerEvidence: PASS
    providerVerification: PASS
    compatibilityGate: PASS
  - name: product-events
    protocol: messaging
    contractTool: SpringCloudContract
    adoption: PILOT
    consumerEvidence: PASS
    providerVerification: PASS
    compatibilityGate: NOT_ENFORCED
operations:
  runbook: "internal://catalog-contract-runbook"
  exceptionCount: 0
  lastReview: "2026-12-01"
nextActions:
  - "Enforce product-events gate after broker isolation work"
~~~

This is an internal governance schema example, not a required Pact or SCC metadata file. If the organization already maintains a service catalog, store equivalent fields there instead of building parallel data sources.

## 25. Sample Exception Review Template

~~~text
Exception ID:
Service / boundary:
Consumer(s):
Environment:
Missing or failing evidence:
Business reason:
Risk if deployed:
Compensating controls:
Owner:
Approver:
Created:
Expires:
Remediation action:
Next review:
Closure evidence:
~~~

Exception reviews must ask:
- Does the original reason still hold?
- Has risk changed?
- Do compensating controls still operate?
- Is the owner still accountable?
- Can the exception be closed?
- If renewed, why and for how long?

Exceptions lacking expirations or owners must be flagged as governance gaps.

## 26. Anti-Patterns When Expanding

| Anti-pattern | Consequence | Remedy |
|---|---|---|
| Counting Pact files as adoption metric | Many artifacts yet no enforced gates | Measure enforced boundaries and evidence |
| Rolling out to all services at once | Platform/teams overwhelmed | Pilot then expand by risk |
| Platform team owns all contracts | Consumer/provider owners evade accountability | Clear RACI per contract model |
| Treating configured tasks as executed tests | False PASS | Inspect reports and test counts |
| Treating provider verification PASS as deploy-safe | Ignores deployed consumers | Run compatibility gates |
| Treating `can-i-deploy` as a test runner | Confuses evidence queries with tests | Separate verification from compatibility |
| Single status across all protocols | Masks coverage gaps | Track adoption per boundary |
| Skipping deployment records | Gates rely on stale data | Automate recording and reconciliation |
| Using `latest` stubs | Non-reproducible tests | Pin immutable coordinates |
| Non-expiring exceptions | Technical debt persists forever | Owners, approvers, and expirations |
| Overly loose matchers | Breaking changes slip through | Review by consumer dependency |
| Overly strict matchers | Flaky tests and stalled evolution | Lock only required semantics |
| Discarding first failure reports | Evidence lost on rerun | Archive artifacts prior to retry |
| Mass toolchain upgrades | Hard to attribute regressions | Canary/pilot upgrades |
| Reviewing only after incidents | Slow, reactive governance | Scheduled review cadence |

## 27. Final Checklist Before Declaring a Service Adopted

### Contracts and tests

- [ ] Boundaries and consumers/providers identified.
- [ ] Contracts reflect behavior consumers genuinely depend on.
- [ ] Matchers reviewed.
- [ ] Consumer tests executed.
- [ ] Provider verification ran on real implementation.
- [ ] Provider states/test data isolated.
- [ ] Reports stored and queryable.
- [ ] No secrets/PII in artifacts.

### Versioning and evidence

- [ ] Consumer/provider versions immutable.
- [ ] Pact revisions or SCC artifact coordinates explicit.
- [ ] Tool/plugin versions pinned.
- [ ] Verification results bound to accurate provider versions.
- [ ] Stub artifacts never overwritten.
- [ ] Image/artifact digests traceable.

### Pipelines and releases

- [ ] Required tests enforced.
- [ ] Skipped/unknown never counted as PASS.
- [ ] Compatibility gate runs prior to deploy.
- [ ] Gates account for deployed consumer versions.
- [ ] Deployment records match actual running versions.
- [ ] Rollbacks update inventories.
- [ ] Post-deploy smoke checks run.

### Operations and governance

- [ ] Real owners and escalation paths exist.
- [ ] Runbooks tested.
- [ ] Exceptions have owners/expirations.
- [ ] Broker/repositories have access/backup/retention policies.
- [ ] Metrics/dashboards defined.
- [ ] Service tracks adoption status per boundary.
- [ ] Review cadence and next actions scheduled.

Declare `Enforced`/`Operational` status only when critical criteria pass with evidence. If gaps remain, record `Partial` or `Exception` with a gap-closure plan.

## 28. Capstone Exercise

Select one provider and one consumer in a test environment. Complete the following parts:

### Part A — Assessment

1. Map the dependency boundary between consumer and provider.
2. List interactions the consumer actually uses.
3. Identify HTTP/messaging/gRPC protocols.
4. Choose Pact or Spring Cloud Contract appropriately.
5. Record owners and release topology.
6. Document out-of-scope behaviors.

### Part B — Evidence

1. Run consumer tests.
2. Publish Pacts or stub artifacts with immutable versions.
3. Run provider verification against the real implementation.
4. Collect raw reports and version metadata.
5. Confirm generated tests were neither skipped nor undiscovered.
6. Save mismatch reports if any.

### Part C — Gate

1. Configure pre-deployment compatibility checks.
2. Inspect target environments and deployment records.
3. Test a PASS case.
4. Test a FAIL case using a controlled contract mismatch.
5. Test an UNKNOWN case using a test environment lacking evidence.
6. Verify pipelines block deploys on FAIL/UNKNOWN per policy.
7. Record deployments only after rollout succeeds.

### Part D — Governance

1. Draft a RACI.
2. Write a mismatch runbook.
3. Create a sample exception record.
4. Assign an adoption status.
5. Record baseline metrics.
6. Build a 30/60/90-day plan.
7. Review results with consumer/provider owners.

### Deliverables

- Service/boundary inventory.
- Consumer contract/test evidence.
- Provider verification report.
- Artifact/version manifest.
- Pre-deployment gate report.
- Deployment record evidence.
- RACI and runbook.
- Exception register if applicable.
- Adoption scorecard.
- Expansion plan with owners and exit criteria.

## 29. Scenarios and Remedies

### Scenario A — Service has a Pact but no provider verification

Consumer publishes Pact cleanly and consumer tests pass, yet provider pipelines never verify it.

**Analysis:** Status is consumer evidence only, not a complete contract workflow. Set status to `Partial`/`Pilot`, add provider verification against real implementation, and publish results under provider versions.

### Scenario B — Provider verification passes yet production consumers go unrecorded

Provider candidate passes against main-branch Pacts, yet deployment inventories miss legacy consumers.

**Analysis:** Gates may under-evaluate dependencies. Reconcile deployment records with environment inventories and re-run compatibility queries. Never declare `Enforced` until inventories are trustworthy.

### Scenario C — All tasks configured yet zero tests run

CI logs show the `contractVerification` task ran, yet JUnit reports zero tests.

**Analysis:** Configured is not Executed. Inspect generated sources, test discovery, JUnit engines, task filters, and skip flags. Report incomplete until reports prove tests ran.

### Scenario D — Multiple services share a mutable stub version

One team republishes the same stub version, silently altering content received by other consumers.

**Analysis:** Artifact provenance is broken. Switch to immutable versioning, forbid overwriting release coordinates, and log resolved artifacts/digests.

### Scenario E — Team wants to onboard every service in one sprint

Platform team lacks support capacity, yet adoption targets push blanket rollout.

**Analysis:** Prioritize by criticality, consumer count, incident history, and readiness. Split into waves, measure capacity, and hold exit criteria per wave. Never relabel statuses just to hit volume targets.

### Scenario F — Overdue exceptions linger

A provider bypassed compatibility gates for months due to a legacy consumer.

**Analysis:** Review risk, owner, compensating controls, and consumer migration. Renew only with approvers, rationales, and new expirations; otherwise schedule remediation or halt releases.

### Scenario G — Dashboard shows 95% adoption yet incompatibility incidents persist

Dashboards count contract files rather than enforced boundaries.

**Analysis:** Switch denominators to critical boundaries and separate Configured/Executed/Enforced/Operational. Trace incidents to missing consumers, weak matchers, or stale deployment records.

### Scenario H — Pact/SCC upgrade breaks numerous tests at once

Toolchain upgrades and contract edits merged together.

**Analysis:** Isolate change sources via pilot/canary upgrades, pin versions, and compare generated artifacts and reports. Never roll back contracts before distinguishing toolchain faults from behavioral changes.

### Scenario I — Legacy contract shows zero traffic while deployed consumer versions remain

Provider wants to remove the old endpoint/event.

**Analysis:** Low traffic does not prove zero consumer dependency. Inspect deployment inventories, consumer ownership, and support policies; deprecate, migrate, and retire under control.

### Scenario J — Gate UNKNOWN due to Broker outage

Broker stops responding during a release window.

**Analysis:** `UNKNOWN` is not `PASS`. Enforce fail-closed or governed exception workflows with compensating evidence, approvers, and expirations; restore the Broker and reconcile records afterward.

## 30. Conclusion

A contract testing program counts as complete when teams can prove consumer behavior is specified, provider implementations are verified, evidence binds to immutable versions, compatibility is checked before deployment, and deployment inventories match runtime reality. Pact/Pact Broker and Spring Cloud Contract can coexist, provided teams preserve clear distinctions between Pact documents/verification records and SCC stub artifacts/generated tests.

Apply checklists per service and per boundary, distinguish Configured/Executed/Enforced/Operational, assign clear ownership, track metrics with trustworthy denominators, and expand by risk score. Pilots should graduate to `Enforced` only once evidence and failure paths are proven. When operated via review cadences, exception expirations, version provenance, and migration plans, contract testing becomes part of release governance rather than an isolated cluster of tests.
