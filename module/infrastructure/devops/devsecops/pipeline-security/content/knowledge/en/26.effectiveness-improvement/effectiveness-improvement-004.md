# Balancing Feedback Speed with Risk-Based Deep Checks

Security pipelines face two requirements often viewed as opposing: developers need fast feedback to fix errors while changes are still small, whereas the organization needs sufficiently deep verification before artifacts are signed, released, or deployed into critical environments. Running the entire heavy check suite on every commit increases wait times, drives up runner costs, and can push teams to look for ways around gates. Running only fast checks allows vulnerabilities in dependencies, workflow configurations, provenance, or deployment privileges to reach production.

Within the scope of **DEVSECOPS_PIPELINE_SECURITY**, the right approach is applying risk-based check tiers while keeping a mandatory baseline for every change. Every change must quickly verify foundational conditions such as workflow validity, exposed secrets, basic policies, and relevant tests. Changes carrying high privileges, broad blast radius, sensitive dependencies, trust boundary modifications, or heading toward production release require additional deep checks, independent review, and evidence bound to the final artifact. Risk level determines the depth and timing of checks; it does not automatically exempt a mandatory control.

## 1. Why Tiered Checks Are Necessary

Not every change carries the same potential impact:

- Editing documentation text with no build or deploy permissions typically has low scope.
- Updating a library that processes input data can alter runtime behavior and the dependency tree.
- Modifying a workflow can change triggers, permissions, runners, secret exposure, or release paths.
- Changing an OIDC trust policy can grant cloud access to new principals.
- Editing a build script or container base image can affect every artifact built thereafter.
- Changing a signing or deployment workflow can directly impact release authenticity and production.

Running the same deep check suite on every change is wasteful; running the same minimal check suite for every change ignores differences in risk. Checks must be tiered so developers receive fast feedback early in the lifecycle while the system still gathers sufficient evidence before privileged actions.

## 2. Distinguish Feedback Speed from Assurance Level

These two concepts must be measured separately:

- **Feedback speed:** the time from when a change is submitted until its author receives actionable results.
- **Assurance level:** confidence that relevant risks have been checked and release conditions have been met.

A fast result does not necessarily provide high assurance. For instance, a fast secret scan can catch an exposed credential in a diff, but does not prove the final image is free of vulnerabilities. A deep check suite may take longer, yet is necessary before signing or deploying.

Do not optimize pipeline duration by weakening security conditions at release gates. Optimize by running in parallel, selecting tests by impact, caching with verification, surfacing early results, and re-running only genuinely affected parts. Mandatory controls must still be enforced before the handoff point they protect.

## 3. Design a Mandatory Baseline for Every Change

Every change in a release path must pass a consistent baseline regardless of whether its risk score is low or high. The baseline typically includes:

- Authenticating repository, actor, event, and ref.
- Checking workflow permissions and detecting abnormal permission escalation.
- Scanning for exposed secrets in the diff or modified files.
- Validating workflow/action configuration against platform policy.
- Running unit tests, linting, or fast tests relevant to the affected code.
- Checking dependency manifests/lockfiles and basic package policies.
- Verifying there are no gate bypass paths or out-of-policy privileged credential grants.
- Recording commit, workflow revision, run ID, and results.

The baseline must be fast enough to run frequently and reliable enough to block common mistakes. Do not use a low risk score to skip secret scanning, source authentication, permission policies, or other conditions defined as mandatory.

## 4. Determine the Risk Level of a Change

Risk assessment is based on potential impact if a change is flawed or exploited. Common dimensions:

| Assessment dimension | Question | Examples increasing risk |
|---|---|---|
| Service criticality | What data or operations does the service affect? | Payments, identity, control plane, production |
| Pipeline privileges | What can the job do? | Sign, publish, read secrets, deploy, modify IAM |
| Scope of change | How many components are affected? | Shared library, base image, reusable workflow |
| Trust boundary | Does the change expand who is trusted? | OIDC subject, branch protection, runner pool |
| Exposure | Does the component receive external input? | Pull requests, webhooks, public packages |
| Dependency risk | Are sensitive dependencies added or upgraded? | Parsers, crypto, auth, build plugins |
| Novelty | Is the technology or execution path new? | New toolchain, new automation scripts |
| Blast radius | How far can an error propagate? | Shared runners, organization workflows, global registries |
| Reversibility | Can it be rolled back safely? | IAM, database migrations, signing trust |
| Evidence confidence | Are sources and results trustworthy? | Missing lockfiles, incomplete provenance |

Do not assess solely by diff line count. A single-line change in a trust policy can open privileges to an entire repository; a large documentation change may have zero runtime impact.

## 5. Classify Risk by Change and by Target

A change may be low-risk in a test environment yet high-risk when used for production releases. Combine:

1. **Change risk:** risk introduced by modified code, dependencies, workflows, configs, or infrastructure.
2. **Pipeline privilege:** privileges the job executing the change can obtain.
3. **Target criticality:** importance of the target environment or resource.
4. **Artifact assurance:** trustworthiness of source, builder, provenance, and scan evidence.

For example, editing a manifest may be a minor change, but if the manifest controls a production cluster, target criticality and deploy privileges require deep checks at the deployment step. Similarly, updating a shared action can impact many repositories despite a tiny diff.

Classification should be computed automatically from verifiable metadata, while allowing security owners to adjust it with justification. Do not let contributors self-declare low risk to shorten pipelines.

## 6. Model of Check Tiers

Three execution tiers can be used:

| Tier | Timing | Goal | Example checks |
|---|---|---|---|
| Fast feedback | When opening/updating a pull request or commit | Catch mistakes early at low cost | Diff secret scan, lint, unit tests, workflow policy, dependency diff |
| Risk-based deep checks | When a change is high-risk or before merge/release | Deeply assess impact and trust boundaries | SAST, full SCA, IaC scan, container scan, fuzz/security tests, specialist review |
| Release/deployment assurance | Before signing, promoting, or deploying | Verify artifact and execution privileges | Provenance, signature, SBOM, digest-bound scan, approval, target policy |

The deep tier can run in parallel with review or builds, but the release gate opens only when all mandatory controls for the target have valid results. A deep test completing after a production deployment cannot count as a pre-deploy gate.

## 7. Rules for Selecting Tests by Risk

Map changes to appropriate test groups:

- Code processing untrusted input: SAST, fuzzing, or security tests focused on parsers/validation.
- New or upgraded dependencies: SCA, license, malware/package integrity, and source verification.
- Container base images: image scanning, package inventory, runtime configuration, and provenance.
- IaC/network/IAM: IaC policy scans, plan reviews, privilege diffs, and drift checks.
- Workflows/runners: workflow linting, permission diffs, action pinning, trigger/runner isolation, and negative tests.
- Secrets/identity/federation: secret scanning, trust policy validation, audience/subject tests, and auditing.
- Signing/provenance: signer policy, key access, attestation verification, and transparency evidence.
- Deployment logic: approval binding, target allowlists, stale-run/concurrency tests, and rollback validation.

Test selection requires rule versioning and explainability for why tests ran or were skipped. If the system cannot determine change type or lacks key metadata, elevate check depth or require review; do not default to low risk.

## 8. Changes That Always Require Deep Checks

Certain changes should automatically trigger deep checks because they affect trust boundaries or privileges:

- Changes to workflow triggers, permissions, environments, or reusable workflows.
- Changes to runner images, runner pools, network egress, or isolation.
- Changes to OIDC issuer, audience, subject, trust policy, or role bindings.
- Adding/modifying secrets, signing keys, deploy keys, or service accounts.
- Changes to build scripts, compilers, package managers, or base images.
- Changes to sensitive dependencies or dependencies with lifecycle scripts.
- Changes to registries, artifact promotion, signing, or provenance verifiers.
- Changes to security gates, exception rules, or bypass mechanisms.
- Changes to production deployments, migrations, IAM, or infrastructure policies.

Do not allow contributors to mark such changes as low-risk simply because the diff has few lines or fast tests passed.

## 9. Define SLAs for Fast Feedback and Deep Checks

Set time targets by feedback type and risk level based on actual runner and service capacity:

| Feedback type | Operational target | Action when target is exceeded |
|---|---|---|
| Fast results at pull request | Return early so developers can fix issues | Optimize queues, parallelism, caching, and test scope |
| Deep checks for high-risk changes | Complete before merge/release per policy | Keep gate closed, prioritize resources, and notify owner |
| Release assurance | Complete before signing/promoting/deploying | Do not issue credentials or advance stage |
| Evidence/attestation verification | Check on every promotion/deployment | Deny if missing or expired |

Do not use timeouts to automatically mark tests as passed. If a scanner or verifier service is unavailable, apply fail-closed for mandatory controls; if policy allows a fallback, the fallback must be predefined, bounded, and audited.

## 10. Return Partial Results So Developers Do Not Wait for Everything

A pipeline can publish results in stages:

1. Validate the request and return workflow configuration errors early.
2. Run linting, diff secret scans, and unit tests in parallel.
3. Classify risk and determine required deep checks.
4. Run deep checks in parallel with review or builds when safe.
5. Aggregate results by commit/run and policy version.
6. Open merge/release gates only when all mandatory requirements pass.

Fast results let developers start fixing immediately while deep checks continue running. The UI must clearly distinguish “preliminary feedback”, “deep check pending”, “gate passed”, and “release authorized”. Do not display the entire pipeline as green when only the fast tier has finished.

## 11. Parallelize While Preserving Semantics

Independent steps can run concurrently:

- Linting and unit tests.
- Secret scanning and workflow static analysis.
- SCA and license checks.
- IaC scanning and configuration policies.
- Build metadata validation and source review.

Do not parallelize in ways that break boundaries:

- Do not grant production credentials to deep scan jobs running on untrusted pull requests.
- Do not let test jobs share writable caches with release jobs if caches can be modified by untrusted inputs.
- Do not let signing jobs run before artifact digests and provenance are verified.
- Do not let deploy jobs run automatically while security gates are still pending.

Define job dependencies explicitly. One stage can execute in parallel, yet privileged stages must wait for relevant security conditions to complete.

## 12. Reuse Results and Cache Safely

Caching can shorten check times but easily produces false results if cache keys fail to capture all inputs.

Only reuse results when it can be proven that:

- Source commit or analyzed file set is unchanged.
- Dependency lockfile/materials digest is unchanged.
- Tool, rule set, and policy versions are identical or compatible.
- The inspected artifact digest is the exact same digest.
- Results are within the freshness window and no new advisories require re-evaluation.
- Cache provenance and integrity are protected.

Do not use caches written by untrusted pull requests to make production release decisions. Do not reuse scan results from mutable image tags or intermediate artifacts for final digests. Invalidation must happen automatically when inputs change.

## 13. Control False Positives and Findings Needing Triage

Deep scans can generate findings requiring analysis. To keep feedback useful:

- Distinguish new findings, known findings, and time-bound accepted findings.
- Prioritize by exploitability, reachability, privilege, and asset criticality.
- Link findings to files, dependencies, artifact digests, and owners.
- Surface remediation guidance to developers early.
- Require security review for broad suppressions or exceptions.
- Preserve original evidence and policy change history.

Do not automatically downgrade severity just to shorten pipeline times. Suppressions must have rationale, owner, expiry, and re-review conditions. Untriaged findings must not be automatically treated as false positives.

## 14. Prevent the Fast Lane from Becoming a Bypass Path

The fast lane is a suite of quick checks, not a low-security release path. Principles:

- The fast lane can only shorten feedback; it must not skip mandatory controls before release.
- The fast lane cannot receive signing, production publishing, or deploy privileges unless release policy is satisfied.
- Contributors cannot select the fast lane via unverified inputs.
- Changes to trust boundaries, permissions, runners, or deployments automatically route to the deep path.
- If risk classification is unknown, choose a higher check level or require review.
- Every override must record identity, rationale, expiry, and audit; never use indefinite skip flags.

A pull request may merge after merge-policy conditions pass, but the release pipeline must still execute mandatory checks for the artifact and target. Merging does not mean an artifact is authorized for deployment.

## 15. Release Gates Must Be Based on the Final Artifact

Before promoting or deploying, verify:

- Final artifact digest and registry location.
- Provenance subject matches digest.
- Builder/workflow/source/ref/run/attempt satisfy trust policy.
- Signature and signer identity are valid.
- SBOM and scan results reference the exact digest.
- Policy version is still active.
- Approval binds to digest, environment, and change scope.
- Deployment identity holds least privilege for the target.
- No blocking findings or incidents exist per policy.

If building, signing, repackaging, or promotion alters the digest, evidence must be regenerated/re-verified per process. Do not treat fast scan results on source or intermediate artifacts as sole evidence for production artifacts.

## 16. Example Risk-Based Feedback Flow

~~~mermaid
flowchart TD
    A["Change submitted"] --> B["Verify source, actor, and trigger"]
    B --> C["Mandatory fast baseline"]
    C --> D{"Baseline passed?"}
    D -- "No" --> X["Block and return early feedback"]
    D -- "Yes" --> E["Classify risk"]
    E --> F{"High-risk factors present?"}
    F -- "Yes" --> G["Deep checks and specialist review"]
    F -- "No" --> H["Additional checks per policy"]
    G --> I["Aggregate evidence"]
    H --> I
    I --> J{"Release conditions met?"}
    J -- "No" --> K["Keep gate closed, remediation/exception"]
    J -- "Yes" --> L["Verify digest, provenance, and approval"]
    L --> M["Issue short-lived privileges and deploy per policy"]
~~~

The diagram illustrates the principle. The exact deep check suite is determined by risk policy; all mandatory release conditions must still pass before granting deployment privileges.

## 17. Example Check Tier Selection Matrix

| Change | Fast feedback | Deep checks | Release assurance |
|---|---|---|---|
| Edit docs not executed in pipeline | Lint/format and policy baseline | Per scope, typically no runtime scan needed | Not applicable if no artifact produced |
| Edit service code handling input | Secret scan, unit tests, lint | Component-targeted SAST/fuzz/security tests | Final artifact scan, provenance, and approval |
| Upgrade parser/auth/crypto dependency | Manifest/lockfile validation, secret scan | Deep SCA, license, malware/integrity, compatibility tests | Digest-bound SBOM/scan, provenance |
| Edit workflow/permissions | Workflow lint, permission diff | Trust boundary review, trigger/runner/secret negative tests | Verify workflow revision and release identity |
| Edit OIDC/IAM policy | Policy syntax and diff | Claim matrix, least-privilege review, negative federation tests | Verify audience/subject/target before deploy |
| Edit base image/build toolchain | Manifest validation, build smoke test | Image scan, materials, provenance, and reproducibility check | Verify final digest, signer, and SBOM |
| Edit deploy/migration/IaC | Syntax/plan validation | State drift, concurrency, policy, and rollback tests | Approval, target check, and actual-state audit |

The matrix must be tuned to the service, criticality, and threat model. One change can span multiple rows; select the union of applicable requirements.

## 18. Example Risk-Signal Policy Routing

The following pseudocode illustrates tiering logic. Signal names and thresholds must be defined in internal policy, periodically verified, and protected from contributor modification.

~~~text
required_checks = baseline_checks(change)

if change.touches_workflow_or_permissions:
    required_checks += workflow_trust_checks

if change.touches_identity_or_secret_policy:
    required_checks += federation_and_secret_checks

if change.adds_or_updates_dependency:
    required_checks += dependency_deep_checks

if change.touches_runner_or_build_toolchain:
    required_checks += runner_and_builder_checks

if target.is_production or pipeline.has_signing_or_deploy_privilege:
    required_checks += release_assurance_checks

if risk_classification_is_unknown:
    require_security_review = true
    select_higher_assurance_profile()

block_transition_until(required_checks.all_pass)
~~~

The key point is that the baseline is always preserved; risk signals add deep checks. Do not use logic like “low risk means no security gate needed” for mandatory controls. The policy engine must log which rules triggered and why.

## 19. Handle Exceptions and Unavailable Scanners

Scanner failures, identity provider outages, or deep check timeouts can happen. Classify them:

- **Transient infrastructure errors:** bounded retries, keep gates closed for mandatory controls.
- **Findings needing triage:** route to owner/security reviewer, do not auto-ignore.
- **Verified false positives:** scoped suppression with expiry and evidence.
- **Emergency exceptions:** risk owner approval, narrow scope, short duration, and audit.
- **Inapplicable controls:** rationale recorded in the catalog and pre-approved.

Do not apply a blanket “continue on error” mechanism across all scanners. Policy must specify which controls fail closed, which can use compensating controls, and who holds approval authority. When a scanner fails to run, do not report results as clean; status must be unavailable/unknown.

## 20. Measure Effectiveness of Balancing Speed and Depth

Track separate metrics:

| Metric | Meaning |
|---|---|
| Time to first actionable feedback | Time until the first fixable error |
| Fast-check duration | Time to complete baseline |
| Deep-check duration | Time to complete risk-based checks |
| Queue time | Wait time for runners/scanners |
| Release assurance latency | Time from final artifact to release decision |
| Gate bypass/override rate | Frequency of exceptions or skips |
| Detection before merge/release | Proportion of findings caught before release points |
| Post-release escape rate | Findings/incidents discovered only after release |
| Evidence freshness | Proportion of results still fresh and bound to exact digests |
| Rework rate | Proportion of runs re-executed due to test selection or invalid inputs |

Do not optimize time-to-first-feedback by shrinking deep-check coverage. Set joint targets for speed and assurance; analyze by tier and change type to pinpoint real bottlenecks.

## 21. Analyze Bottlenecks and Improve

When pipelines are slow, break down duration by:

- Queues and insufficient runner capacity.
- Scanner cold starts or database updates.
- Dependency downloads and registry latency.
- Tests running sequentially despite being independent.
- Repeated rebuilds due to unpinned inputs.
- False positives requiring manual triage.
- Evidence not being safely reused.
- Approvals waiting on reviewers.
- Unstable policy engines or identity providers.

Prioritize optimizing time-consuming stages without weakening trust boundaries. For example, prewarm scanner databases, expand dedicated runner pools for deep checks, parallelize SCA/SAST, use integrity-verified dependency proxies, or provide dedicated review queues for high-risk changes. Do not cache scan results across differing digests/policy versions.

## 22. Test Policy Routing and Bypass Paths

Test both tier selection and enforcement:

- Low-risk changes still run the baseline.
- Workflow changes automatically trigger deep trust checks.
- OIDC/IAM changes trigger federation negative tests.
- Sensitive dependency changes trigger deep SCA and integrity checks.
- Runner/build toolchain changes trigger isolation/provenance checks.
- Production targets always require release assurance.
- Unknown risk classification never selects the fast lane.
- Contributors cannot alter risk signals or disable deep checks via inputs.
- Scanner timeouts do not become passes.
- Blocking findings cannot be bypassed by retries or reruns.
- The fast lane cannot issue signing/deployment credentials.
- Artifact digest changes force matching scans/provenance/approvals to rerun.

Record test ID, policy version, input change class, selected checks, outcome, and audit events. Run regression tests whenever policy routing, CI workflows, or the control catalog change.

## 23. Phased Implementation Roadmap

1. **Measure current state:** collect fast/deep durations, queues, bypasses, and post-release findings.
2. **Standardize baseline:** define mandatory checks for every pipeline.
3. **Define risk signals:** use metadata on privileges, targets, dependencies, trust boundaries, and blast radius.
4. **Create check profiles:** map risk classes to deep checks and reviewers.
5. **Separate feedback from release authorization:** allow returning early results while keeping release gates closed.
6. **Bind evidence to artifacts:** digest, provenance, SBOM, scan, approval, and policy version.
7. **Pilot on a group of services:** measure both latency and detection/escape rates.
8. **Expand with control:** add service tiers, runner capacity, ownership, and auditing.
9. **Review periodically:** calibrate profiles as threat models, technologies, or risk levels evolve.

Do not turn on broad risk routing before inventories and policy owners exist. A single misconfigured rule can skip checks across many pipelines simultaneously.

## 24. Checklist for Balancing Feedback Speed with Deep Checks

- [ ] Mandatory baseline is defined and runs on every change in release paths.
- [ ] Risk classification uses criticality, privilege, trust boundary, dependency, and blast radius.
- [ ] Contributors cannot self-downgrade risk class or choose the fast lane to evade gates.
- [ ] Workflow, runner, identity, secret, signing, and deployment changes auto-trigger deep checks.
- [ ] Deep checks run in parallel when safe and with explicit dependencies.
- [ ] Fast results are distinguished from release authorization.
- [ ] Release gates require valid provenance, signature, SBOM/scan, approval, and exact digest.
- [ ] Caches are reused only when inputs, tools, policies, and digests match.
- [ ] Scanner unavailable/timeout is never treated as clean or pass.
- [ ] Exceptions have owner, scope, expiry, rationale, and audit.
- [ ] The fast lane holds no signing/publish/deploy privileges prior to release assurance.
- [ ] Metrics track feedback latency, deep-check latency, bypasses, and post-release escapes.
- [ ] Negative tests exist for risk routing, stale evidence, timeouts, and bypass paths.
- [ ] Policy routing has versioning, ownership, and a regression suite.
- [ ] Piloted by tier before expanding module-wide.

## Conclusion

Balance speed and depth by providing a fast baseline for every change, then selecting deep checks based on criticality, privileges, trust boundaries, dependencies, and targets. Changes capable of granting signing/deploy privileges or expanding trust must always trigger deep checks and appropriate review. Fast results help developers fix issues early, yet do not authorize releases; release gates open only when the final artifact has valid digest, provenance, signature, scan evidence, and approval. Measure latency, coverage, bypasses, and post-release escapes separately to optimize pipelines without turning the fast lane into a security bypass.
