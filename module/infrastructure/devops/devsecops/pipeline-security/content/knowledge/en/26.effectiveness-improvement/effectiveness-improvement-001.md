# Measuring Controlled Pipeline Coverage Instead of Merely Counting Tools

An organization can deploy many scanners, secret managers, registries, artifact signing systems, and CI platforms and still not know how many pipelines are actually protected. An installed tool does not prove every repository is connected; a workflow with a scan step does not prove that step runs on the final artifact; an existing policy does not prove it is being enforced; a green dashboard does not prove input data is complete or fresh. If teams only report tool counts and run counts, they can inflate activity metrics while critical pipelines still have uncontrolled release paths.

Within the scope of **DEVSECOPS_PIPELINE_SECURITY**, coverage must be measured by pipeline, asset, stage, and control objective. First, there must be a reliable inventory of repositories, workflows, runners, dependencies, secrets, registries, artifacts, and deployment targets. Then map mandatory controls to each pipeline and collect evidence showing the controls are configured, enforced, tested, and maintained in effect. Reporting must distinguish coverage from effectiveness: a pipeline may have controls in place, yet those controls may still be bypassed, failing, or using stale data.

## 1. Why Is Tool Count Not a Measure of Coverage?

Metrics such as the number of scanners purchased, agents installed, workflows containing a security step, or findings closed only describe activity. They do not answer:

- How many pipelines exist and have been fully discovered?
- Which pipelines can publish artifacts or deploy to production?
- Which pipelines execute code from pull requests/forks or untrusted sources?
- Which secrets, tokens, and cloud permissions can a job access?
- Which runners are shared across trust tiers?
- Which artifacts have provenance, signatures, SBOMs, and scan results bound to the exact digest?
- Which deployments verify source, approval, and target before granting permissions?
- Do controls actually block invalid requests or detect bypasses?

For example, an organization has 12 scanners but connects them to only 30 out of 100 repositories. Some repositories may contain production release workflows that have not yet been inventoried. Reporting “12 active tools” does not reveal the remaining risk. Similarly, 100% of workflows having a scan step can still create false assurance if the step does not run on the release branch, does not scan the final image, or its results are not used as a gate.

Counting tools is useful for asset and cost management, but coverage must be based on a denominator of all in-scope pipelines/assets and a numerator of items that meet controls with evidence.

## 2. Define the Unit of Measurement Before Calculating Ratios

The word “pipeline” can refer to a workflow, a repository, a service, a release path, or the entire chain from source to production. Without defining the unit, teams may count differently and produce incomparable ratios.

Distinguish among:

| Unit | Definition | Used to measure |
|---|---|---|
| Repository/project | Code repository or project in a source provider | Scope of managed source and workflows |
| Workflow/pipeline definition | An automation definition capable of running jobs | Triggers, permissions, runners, and security gates |
| Pipeline execution/run | A single execution of a workflow | Execution success, failure, and bypass rates |
| Release path | Sequence of steps to build, verify, publish, and promote an artifact | Controls from source to release |
| Service/application | Deployed product or workload | Criticality, owner, and runtime scope |
| Artifact | Package, image, binary, or bundle by digest | Provenance, signature, SBOM, and scan |
| Deployment target | Target environment, cluster, account, or resource | Approval, identity, and enforcement |

One repository can have multiple workflows; one workflow can produce multiple artifacts; one service can be deployed from multiple repositories. Therefore, repository count should not be used as a substitute for release path count. Choose the primary unit for each metric while preserving relationships for traceability.

## 3. Build a Complete Pipeline Inventory

Coverage is only trustworthy when the denominator is known. The inventory should be aggregated from multiple independent sources:

- Source provider: repositories, organizations, projects, branch protection, workflow definitions, and events.
- CI control plane: workflow runs, jobs, runner pools, reusable workflows, permissions, and artifact handoffs.
- Runner management: self-hosted runners, images, machine identities, network zones, and owners.
- Dependency/package platform: registries, package namespaces, proxies, lockfiles, and build materials.
- Secret/identity platform: secret scopes, workload identities, roles, token issuers, and trust relationships.
- Artifact registry: packages/images, digests, signatures, provenance, SBOMs, and consumers.
- Deployment platform: environments, clusters, accounts, applications, release channels, and actual digests.
- Cloud/IaC inventory: resources, service accounts, role bindings, and infrastructure pipelines.
- Change/release management: owners, criticality, approvals, and deployment windows.

Do not rely solely on self-reported team lists. Reconcile recent CI runs against the repository inventory; reconcile registry publish events against release workflows; reconcile deployment controllers against the service catalog. Discrepancies between sources are an observability finding that needs to be addressed.

### 3.1. Minimum Data Fields

Each pipeline/release path should have:

- Stable repository/project ID and owner.
- Workflow ID/path, revision, and trigger type.
- Service/application and business/technical criticality.
- Relevant source, build, test, publish, sign, promote, and deploy stages.
- Runner pool, trust tier, and job permissions.
- Secrets, workload identities, and resource scopes the pipeline can use.
- Artifact coordinates, digest, and registry.
- Deployment target/environment.
- Mandatory control IDs, evidence references, and status.
- Date the inventory was last verified and the responsible person.

Unknown fields must be recorded as unknown, not defaulted to “not applicable”. A pipeline without an owner or an identified target is a governance gap, not a secure pipeline.

## 4. Classify Pipelines by Risk

Not every pipeline requires the same set of controls. Classify by impact and privileges:

| Tier | Examples | Measurement requirements |
|---|---|---|
| Tier 0 - Critical | Build/sign/deploy platforms, administrative shared runners, root release registries | Full coverage, fresh evidence, deny/bypass testing, and independent review |
| Tier 1 - High | Production services, pipelines accessing critical data or credentials | Mandatory controls across source, identity, build, artifact, and deployment |
| Tier 2 - Standard | Internal services, low-privilege workloads | Appropriate baseline set and scheduled verification |
| Tier 3 - Low/isolated | Sandboxes, experiments without production privileges | Minimal controls, isolation, and prevention of promotion to real environments |

Tiers must be based on actual privileges and blast radius, not solely on labels self-selected by owners. An experimental pipeline can still be Tier 0 if it has permission to write signing keys or register shared runners.

## 5. Create a Control Objective Catalog

Instead of starting from a product list, start with the question: what must a pipeline prove before it is allowed to move to the next step?

| Stage | Control objective | Example evidence |
|---|---|---|
| Source/repository | Only reviewed and protected source/refs are used for release | Repository ID, branch protection, commit, and review status |
| Workflow/trigger | Workflows, actions, and events are within the allowlist | Workflow revision, action pin, event, and policy result |
| Identity/access | Jobs receive only least-privilege access matching context | OIDC claims, audience, subject, role binding, and audit |
| Runner/execution | Untrusted code does not share a trust zone with privileged jobs | Runner inventory, image attestation, isolation, and egress policy |
| Dependency | Packages/materials are identified and verified | Lockfile, digest, SBOM, SCA result, and provenance |
| Secret | Secrets are injected with appropriate scope, expiry, and audit | Secret inventory, access event, rotation, and policy |
| Build | Artifacts are produced by an approved builder/workflow | Run ID, builder identity, source commit, and invocation |
| Artifact/registry | Artifacts are immutable, scanned, and have digest-bound evidence | Registry digest, signature, SBOM, and scan result |
| Provenance | Origin is verified by a trust policy | Attestation subject, signer, materials, and verifier result |
| Promotion/deployment | Only authorized artifacts reach the right environment | Approval, target policy, digest, and deployment identity |
| Audit/incident | Traceable and actionable when controls fail | Audit log, consumer inventory, alert, and incident record |

The catalog needs to define control ID, objective, applicability scope, owner, frequency, evidence schema, freshness window, testing method, and pass/fail criteria. If two controls have different objectives, do not merge them into a single “security enabled” checkbox.

## 6. Measure Coverage by Pipeline and Mandatory Control

For a specific pipeline, determine the applicable set of controls based on tier, artifact type, trigger, privileges, and target. A control is only counted as covered when:

1. The control applicable to the pipeline has been identified.
2. Configuration/implementation exists in the right pipeline and scope.
3. The control is enforced at an authoritative point.
4. Evidence exists showing it ran or its state was verified.
5. Evidence is fresh and bound to the right source/run/artifact/target.
6. An owner and handling process exist when the control fails.

A control marked “configured” that does not run in the release workflow does not qualify as covered. A scan running on an intermediate artifact when deployment uses a different digest also does not count toward the final artifact scan control.

Example statuses for each control:

- NOT_IN_SCOPE: has rationale and approval confirming non-applicability.
- NOT_IMPLEMENTED: control does not exist yet.
- CONFIGURED: configuration exists, but enforcement is not yet proven.
- ENFORCED: control runs at the decision point.
- VERIFIED: fresh evidence and tests prove the behavior.
- DEGRADED: control exists, but has errors, missing data, or bypasses.
- EXCEPTION: risk owner grants temporary acceptance with expiry.
- UNKNOWN: insufficient data to conclude.

Do not fold EXCEPTION, UNKNOWN, or DEGRADED into VERIFIED. Separate ratios can be reported for each status to accurately reflect remaining risk.

## 7. Coverage Formulas and How to Interpret Results

For a group of pipelines with the same control set:

**Control coverage = number of pipeline-control pairs meeting VERIFIED criteria / total number of applicable pipeline-control pairs.**

For example, 20 pipelines with 8 mandatory controls each create 160 pipeline-control pairs. If 120 pairs have evidence meeting requirements, coverage is 75%. This calculation avoids counting one pipeline with many controls as multiple completed pipelines.

Additional metrics can be measured:

- **Pipeline baseline coverage:** number of pipelines meeting the entire mandatory baseline / total in-scope pipelines.
- **Evidence coverage:** number of controls with valid, fresh, and traceable evidence / number of applicable controls.
- **Enforcement coverage:** number of controls enforced at decision points / number of applicable controls.
- **Verified effectiveness:** number of controls passing operational and deny/bypass tests / number of deployed controls requiring testing.
- **Critical-path coverage:** number of Tier 0/1 release paths meeting all mandatory controls / total Tier 0/1 release paths.

Do not report only an aggregate percentage. A 90% coverage figure can hide a production pipeline missing a deploy gate. Always break down by tier, stage, team, environment, and control type; explicitly list which pipelines are still missing controls.

## 8. Risk-Weighted Coverage

An organization may calculate weighted coverage to prioritize investments. Assign weights to pipelines or controls by criticality, blast radius, and privilege level. For example, a missing control on a signing service carries a higher weight than a missing similar control in a sandbox.

**Risk-weighted coverage = sum of weights of VERIFIED pipeline-control pairs / sum of weights of all applicable pairs.**

Do not use weighted scores instead of raw coverage. Weights can obscure a group of lower-criticality pipelines that still need a baseline. Report both and publish the weighting scheme, approver, and calibration date. Do not allow teams to lower pipeline weights themselves to improve scores.

## 9. Evidence Must Have Quality and Freshness

A valid evidence record needs to answer:

- Which source generated the evidence?
- Which repository, workflow, run, artifact digest, or target does the evidence apply to?
- Which control/policy version was used?
- When was the control executed or its state verified?
- Was the result pass, fail, exception, or unknown?
- Is the original accessible or can its signature/integrity be verified?
- Which owner is responsible?
- When does the evidence expire or under what condition does it change?

For example, a branch protection configuration screenshot from six months ago does not prove current policy. A scan report without a digest does not prove the deployed package was scanned. A valid attestation whose subject differs from the final artifact is not evidence for that release.

Set freshness windows by control type: identity/permission may need verification on every run or every deployment; runner inventory may update on change and schedule; artifact evidence must be bound to an immutable digest. If a data source does not update within the window, transition the status to DEGRADED or UNKNOWN.

## 10. Measure Coverage Across Critical Trust Boundaries

Pipeline security is not just a list of stages. Boundaries where data or privileges move from one zone to another must be measured:

- From fork/pull request to internal repository.
- From source workflow to a runner holding secrets.
- From untrusted runner to build/release runner.
- From external dependency to build environment.
- From build output to artifact registry.
- From artifact candidate to signed release.
- From release registry to production deployment.
- From workload identity to cloud/resource permissions.

For each boundary, identify:

1. Which principals can cross it?
2. Which trust conditions must be verified?
3. Does the control sit at the producer, broker, or target resource?
4. Which evidence proves the decision?
5. Which tests prove invalid requests are denied?

A pipeline with full scanners that does not control the boundary from pull request to a runner with secrets still carries severe risk. Dashboards should show which boundaries lack enforcement.

## 11. Example Coverage Matrix by Stage

| Stage/control | Pipeline A - production | Pipeline B - internal | Pipeline C - sandbox |
|---|---|---|---|
| Protected source/ref | VERIFIED | VERIFIED | NOT_IN_SCOPE by policy |
| Workflow/action pin | VERIFIED | CONFIGURED | NOT_IMPLEMENTED |
| OIDC least privilege | VERIFIED | DEGRADED | NOT_IN_SCOPE |
| Runner isolation | VERIFIED | VERIFIED | VERIFIED |
| Dependency lock/SCA | VERIFIED | VERIFIED | CONFIGURED |
| Secret scope/audit | VERIFIED | VERIFIED | NOT_IN_SCOPE |
| Build provenance | VERIFIED | VERIFIED | NOT_IMPLEMENTED |
| Artifact digest/signature | VERIFIED | DEGRADED | NOT_IN_SCOPE |
| Deployment approval/gate | VERIFIED | VERIFIED | NOT_IN_SCOPE |
| Runtime digest audit | VERIFIED | UNKNOWN | NOT_IN_SCOPE |

This matrix is an example only. NOT_IN_SCOPE requires rationale and policy confirmation; it must not be used to avoid recording missing controls. DEGRADED and UNKNOWN must not be counted as covered. For production pipelines, one mandatory control not yet VERIFIED can cause the pipeline's baseline coverage to fail even if all other controls are green.

## 12. Measure Complete Baseline Compliance Instead of Averages Masking Gaps

Average percentages can create false comfort when a pipeline is missing a critical control. Report additionally:

- Number of pipelines meeting the entire mandatory baseline.
- Number of pipelines with at least one Tier 0/1 control not VERIFIED.
- Number of pipelines without an owner or without a complete inventory.
- Number of release paths able to deploy without passing a gate.
- Number of production artifacts missing provenance or scan evidence.
- Number of runners able to receive untrusted code while accessing secrets.
- Number of overdue exceptions or exceptions lacking a risk owner.

A pipeline is considered baseline-compliant when all mandatory controls for its tier and release type meet criteria. If exceptions exist, report separately as “compliant under approved exception” rather than merging with non-exception compliant pipelines.

## 13. Measure Effectiveness Through Behavioral Testing

Implementation coverage only indicates where controls are placed. Effectiveness must prove that controls actually fulfill their objective:

- Pull requests from forks do not receive secrets or deploy identities.
- Tokens with wrong audience/subject/repository are rejected.
- Unauthorized jobs cannot access privileged runner pools.
- Dependencies failing policy are blocked or quarantined.
- Artifacts missing provenance or with digest mismatches are not promoted.
- Wrong signing identities cannot sign trusted releases.
- Deployment approvals not matching digest/environment are rejected.
- Stale runs cannot overwrite newer deployments.
- Audit logs record actor, request, digest, and decision.

Use positive and negative tests. Positive tests prove valid workloads still function; negative tests prove invalid paths are blocked. A control with tests passing only on valid paths may fail to detect overly broad policies.

Tests should run in a sandbox or against canary resources. For production controls, use dry-run or approved test accounts to avoid unintended side effects. Record test ID, policy version, evidence, and results.

## 14. Measure Detection and Response Capabilities

Coverage must also include detecting when controls are bypassed or degraded:

- Alert when workflows change permissions or trust policies.
- Detect new runners, unknown runner images, or jobs running outside their trust tier.
- Alert when secrets are accessed from unusual principals/runners.
- Detect improper registry publish/retag/pull events.
- Detect missing provenance, unknown signers, or digest mismatches.
- Detect deployments without approval or without recording actual digests.
- Bind alerts to owner, severity, incident route, and handling time.

Measure mean time to detect, mean time to contain, and percentage of alerts with an owner. A preventive control reduces incidents, but detective controls are still needed to know when the preventive layer is bypassed.

## 15. Additional Metrics to Understand Control Quality

Do not turn a single coverage metric into the sole KPI. Combine:

| Metric | Question answered |
|---|---|
| Inventory completeness | Are all existing pipelines/release paths known? |
| Baseline compliance | How many pipelines meet all mandatory controls? |
| Evidence freshness | Is evidence fresh and bound to the right object? |
| Enforcement success/failure | How many requests did the gate actually decide? |
| Negative-test pass rate | Are invalid requests denied as required by policy? |
| Bypass rate | How many times were controls skipped or bypassed outside policy? |
| Exception debt | How much risk is accepted, overdue, or missing an owner? |
| Time to remediate | How long do control gaps persist before closure? |
| Artifact traceability | How many releases trace back to source, run, builder, and digest? |
| Deployment evidence completeness | How many deployments have approval, identity, digest, and actual state? |
| Control availability | Is the gate operational when pipelines need decisions? |
| False-positive burden | How many findings need triage and how long does handling take? |

Measure both counts and rates. For example, a 1% bypass rate could be 2 out of 200 or 200 out of 20,000; context on request volume, severity, and control type is needed.

## 16. Handle Exceptions and Coverage Gaps

Not every gap can be remediated immediately. Manage them as risk items:

- Which pipeline/control is non-compliant?
- Why is it non-compliant and along which paths can it be exploited?
- What assets, environments, and blast radius are involved?
- What temporary mitigations exist and what evidence proves them?
- Who are the risk owner and approver?
- What is the expiry/deadline and remediation plan?
- What conditions force stopping releases?

Exceptions do not make a control VERIFIED. Coverage reports should show separately:

- Verified without exception.
- Verified with compensating control.
- Approved exception.
- Overdue exception.
- No owner/unknown.
- Not implemented.

Do not allow exceptions to auto-renew. Upon expiry, the pipeline must be re-evaluated or blocked per policy. If a mandatory control protecting signing, production deployment, or secret access is missing, the risk owner must explicitly decide whether to allow continued releases.

## 17. Assign Owners to Each Control and Pipeline

Coverage does not improve if a dashboard only displays percentages and no one is accountable. Every pipeline needs a technical owner; every control needs a platform/security owner; every exception needs a risk owner.

Suggested roles:

- **Service/pipeline owner:** confirms inventory, targets, criticality, and remediation.
- **Platform owner:** operates CI, runner, registry, identity, or deployment controls.
- **Security control owner:** defines policy, evidence schema, and tests.
- **Security reviewer:** verifies controls are enforced at the right boundaries.
- **Risk owner:** approves exceptions and accepts residual risk.
- **Audit/compliance:** checks evidence sources and decision reconstructability.

When owners change, update the inventory and routing. Pipelines without an owner must be treated as a priority gap, especially if they hold publish or deploy privileges.

## 18. Design Dashboards to Support Decisions

Dashboards should answer actionable questions, not just present many charts:

- Total pipelines/release paths in scope and newly discovered count.
- Baseline coverage by tier and team.
- Control coverage by stage and trust boundary.
- Pipelines with critical controls not yet VERIFIED.
- Expired or irretrievable evidence.
- Open, overdue, and ownerless exceptions.
- Failed negative tests or detected bypasses.
- Artifacts/deployments missing provenance, digest, or approval.
- Runners and identities holding privileges exceeding their tier.
- Gap age and remediation progress.

Allow drilling down from percentages to pipeline, control ID, evidence reference, and owner. Display denominators, update timestamps, and calculation rules. Do not show green when data is missing; UNKNOWN must be clearly visible.

## 19. Coverage Calculation Example

Suppose a team has 10 production release paths, each with 8 mandatory controls applied, totaling 80 pipeline-control pairs.

- 56 pairs VERIFIED.
- 8 pairs CONFIGURED but without enforcement evidence.
- 6 pairs DEGRADED due to expired evidence.
- 4 pairs with approved exceptions.
- 3 pairs NOT_IMPLEMENTED.
- 3 pairs UNKNOWN due to incomplete inventory.

Control coverage under the VERIFIED definition is 56/80 = 70%. Do not include the 8 CONFIGURED, 6 DEGRADED, 4 EXCEPTION, 3 NOT_IMPLEMENTED, or 3 UNKNOWN pairs in the numerator.

If 7 out of 10 release paths meet the entire baseline, pipeline baseline compliance is 70%. The two ratios can differ because one pipeline may lack multiple controls while other pipelines pass completely.

If the 4 exceptions belong to lower-criticality pipelines, risk-weighted coverage may be higher than 70%; raw coverage must still be reported and exceptions listed. Weighted scores must not be used to hide a Tier 0 pipeline lacking signer verification.

## 20. Example Schema for Control Evidence

An evidence record can be stored in the form:

~~~yaml
pipeline:
  repository_id: repo-123
  workflow_id: release-production
  service_id: service-api
  tier: 1
control:
  id: ARTIFACT-PROVENANCE-VERIFY
  objective: "Only promote artifacts with valid provenance"
  stage: promotion
result:
  state: VERIFIED
  policy_version: "3.4"
  evaluated_at: "2026-12-14T10:30:00Z"
  evidence_reference: "audit/evidence/run-456"
  artifact_digest: "sha256:EXAMPLE_DIGEST"
  verifier_identity: "release-policy-verifier"
ownership:
  pipeline_owner: "service-api-team"
  control_owner: "platform-security"
freshness:
  valid_until: "2026-12-15T10:30:00Z"
~~~

This is an illustrative structure, not a mandatory schema. The evidence reference must point to retrievable, integrity-protected data. If a control is not tied to a specific artifact, omit the digest field or use the appropriate object; do not insert a fake digest just to fill the schema.

## 21. Avoid Gaming and Perverse Metrics

A metric can be optimized in ways that reduce security if not clearly defined:

- Counting workflows with scanners even when the scanner only runs on experimental branches.
- Counting installed tools instead of pipelines with enforced controls.
- Counting one scan run as multiple protected pipelines.
- Moving difficult pipelines into NOT_IN_SCOPE to boost ratios.
- Closing findings via broad suppressions to reduce backlog.
- Treating exceptions as completed controls.
- Measuring successful runs while ignoring bypassed or canceled runs.
- Reporting average coverage without highlighting failing critical pipelines.
- Using stale evidence or evidence not bound to a digest.
- Letting owners self-declare and self-approve their own controls.

Reduce gaming through independent denominators, audit sampling, object-bound evidence, separated approvals, per-tier metrics, and deny/bypass behavioral testing. Metric definition changes must be versioned and announced so figures remain comparable across periods.

## 22. Measurement and Improvement Cycle

An operational cycle may consist of:

1. **Discover:** reconcile source provider, CI, registry, identity, and deployment inventories.
2. **Classify:** identify service, tier, release path, owner, and applicable controls.
3. **Map:** link control IDs to pipeline stages, boundaries, and evidence sources.
4. **Measure:** compute coverage, evidence freshness, effectiveness, and exception debt.
5. **Validate:** run positive/negative tests, sample, and verify evidence.
6. **Prioritize:** address critical pipelines, missing controls at privileged boundaries, and unreliable evidence first.
7. **Remediate:** implement controls, fix integrations, improve logging, or close exceptions.
8. **Re-measure:** confirm status after changes and record policy/version.

Frequency should be based on risk and rate of change. Inventories can update on events; identity/approvals check on every grant or deployment; artifact evidence checks by digest; aggregate dashboards update weekly/monthly. When an incident or trust boundary change occurs, re-measure immediately instead of waiting for the cycle.

## 23. Maturity Roadmap

| Level | Characteristics | Next steps |
|---|---|---|
| 1 - Ad hoc | No reliable inventory, reporting by tool count | Consolidate inventory sources and owners |
| 2 - Visible | Pipeline list and baseline controls exist | Standardize control catalog and scope |
| 3 - Measured | Coverage by pipeline/control and evidence references exist | Add freshness, tier, and exception tracking |
| 4 - Verified | Positive/negative tests and enforcement checks exist | Automate evidence and drift detection |
| 5 - Adaptive | Coverage updates by event, policy, and risk context | Auto re-evaluate and prioritize remediation by blast radius |

Do not wait for high maturity before reporting. Start with a scoped inventory, call out unknowns explicitly, and improve iteratively. Do not call an organization mature merely for having many tools or polished dashboards.

## 24. Checklist for Measuring Controlled Pipeline Coverage

- [ ] Units of measurement are defined: repository, workflow, release path, artifact, or deployment target.
- [ ] Inventory is reconciled across source provider, CI, runner, registry, identity, and deployment.
- [ ] Pipelines have clear owner, service, tier, and target.
- [ ] Control catalog has ID, objective, applicability, owner, and pass/fail criteria.
- [ ] Denominator includes all in-scope pipelines; unknown is not treated as out-of-scope.
- [ ] Coverage counts only enforced controls with fresh, object-bound evidence.
- [ ] CONFIGURED, DEGRADED, EXCEPTION, and UNKNOWN are reported separately from VERIFIED.
- [ ] Pipeline-level baseline compliance exists, not only control averages.
- [ ] Risk-weighted coverage exists alongside raw ratios and critical gaps.
- [ ] Evidence includes source, policy version, timestamp, scope, integrity, and owner.
- [ ] Positive/negative tests prove controls work and deny invalid requests.
- [ ] Coverage spans source, workflow, identity, runner, dependency, secret, build, artifact, and deployment.
- [ ] Metrics exist for freshness, bypass, exception debt, remediation, and traceability.
- [ ] Dashboards drill down to pipeline, control, evidence, and owner.
- [ ] Audit sampling and separation of duties exist for exception approvals.
- [ ] Inventory and coverage update when pipelines, permissions, artifacts, or targets change.

## Conclusion

Protected pipeline coverage must be measured from a complete inventory and evidence showing each mandatory control is enforced on the right object, at the right stage, and remains effective. Counts of tools, agents, or scan steps only describe activity; they do not prove a release path is secure. Measure by pipeline-control pairs, report baseline compliance, evidence freshness, enforcement, and effectiveness separately, and break down by tier and trust boundary. Exceptions, unknowns, and degraded controls must appear as gaps with owners and deadlines. When coverage is tied to evidence, deny/bypass tests, and remediation accountability, dashboards become decision tools for investment and risk reduction rather than mere product-counting boards.
