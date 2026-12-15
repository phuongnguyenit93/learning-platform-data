# Release Evidence: Building an Assurance Evidence Package for Every Release

## 1. What Is Release Evidence?

**Release evidence** is the collection of **records, test results, source data, approval documents, and execution proofs** linked to **a specific release** so that an authorized decision-maker can assess whether that release satisfies approved security, quality, and operational conditions.

A valuable release evidence package answers more than “is the pipeline green?”; it must clearly answer:

- **What is being released?** Which source code, artifacts, container images, configurations, data, and dependencies are actually being delivered?
- **How was it built?** Which job, runner, toolchain, dependencies, parameters, and policies produced the artifact?
- **What was verified?** Which tests and scans ran with what results, on which exact artifact, and within what scope?
- **Who decided?** Were approvals issued under the right authority, for the right subject, and at the right time?
- **Where was it deployed?** Do the target environment, account, cluster, region, tenant, and running version match the evaluated build?
- **What happened post-release?** Have functionality, security controls, telemetry, rollback readiness, and residual risks been confirmed?

For example, an e-learning release has a `build succeeded` log, but the deployed container was rebuilt from a different branch after testing. Prior CI results **do not prove** the running container is the evaluated build. You must connect **source revision → build run → artifact digest → test result → decision → deployment → runtime verification**.

In the **Release assurance** chapter of the **SECURITY_SECURITY_ASSURANCE** module, building release evidence is a core skill for **evidence-based assessment that the system meets security objectives**, from risk analysis, requirements, security controls, testing, and audit through finding remediation. This lesson focuses on **designing, collecting, evaluating, and preserving the trustworthiness** of release evidence, rather than merely assembling an archival checklist.

After this lesson, learners can:

1. Distinguish release artifacts, release evidence, approvals, attestations, test results, and assurance conclusions.
2. Build a **release evidence contract** specifying sources, identifiers, scope, versions, timestamps, criteria, and owners.
3. Trace an artifact from source through build, scans, tests, approvals, deployment, and post-release monitoring.
4. Verify the limitations of hashes, digital signatures, provenance, SBOMs, and scanner reports.
5. Design risk-based release policies handling missing/failed evidence, exceptions, and emergency releases.
6. Practically inspect completeness, integrity, reproducibility, and evidentiary value of an evidence package.

## 2. Release Evidence Is Part of an Assurance Argument

An **assurance claim** for a release might read:

> “Version `order-api@2.8.0` deployed to production within the defined scope corresponds to an artifact produced by a controlled build process, passed all mandatory checks, and was authorized for release under active policy.”

This is a **claim requiring support**, not automatically true because it appears in release notes. A typical argument includes these supporting conditions:

| Condition to Support | Question | Primary Evidence |
|---|---|---|
| **Right source** | Did the artifact come from an approved revision and repository? | Commit ID, merge history, source provenance |
| **Right build process** | Did the build run inside a controlled workflow? | CI run ID, workflow ref, builder identity, provenance |
| **Right artifact** | Is the tested artifact the exact artifact being released? | Digest, artifact registry, attestation subject |
| **Sufficient checks** | Do tests/scans cover security requirements and release conditions? | Test reports, scan results, policy evaluation |
| **Valid decision** | Right person/rules for the exact version and scope? | Approval event, risk tier, conditions |
| **Right deployment target** | Does runtime run the authorized digest and config? | Deployment audit, runtime inventory, config snapshot |
| **Post-release tracking** | No unaddressed guardrail breaches or adverse consequences? | Canary metrics, telemetry, validation, incidents |
| **Limitation management** | Are gaps/exceptions recorded and resolved with proper authority? | Exception register, findings, risk decisions |

These pieces of evidence must be linked by **IDs, versions, and causal relationships**, not merely dumped into a shared folder.

### 2.1. Distinguishing Result States

- **Evidence available:** data or records have been collected.
- **Evidence valid:** evidence comes from a trustworthy source and scope without contradicting mandatory conditions.
- **Test passed:** a specific check met its criteria on defined inputs/version.
- **Release authorized:** decision permitting release for an exact scope and time.
- **Release deployed:** a deployment event delivered the artifact into an environment.
- **Release verified:** post-deploy state and effects were evaluated against requirements.
- **Release assurance supported:** all required claims have adequate basis, with exceptions and limitations disclosed.

Do not use a ticket's `approved` status to infer all tests passed. Do not use `deployed` status to infer the running build is secure; nor assume controls are effective simply because every file listed in a manifest is present.

## 3. Traceability Chain of a Release

An overview diagram:

```mermaid
flowchart LR
    S["Source revision + reviews"] --> B["Build run + provenance"]
    B --> A["Artifact + immutable digest"]
    A --> T["Tests, scans and SBOM"]
    T --> G{"Release policy/gate"}
    G -->|Pass + authorization| D["Deployment event"]
    G -->|Fail/unknown| H["Block or exception per authority"]
    D --> R["Runtime version + config"]
    R --> V["Post-release verification"]
    V --> C["Assurance conclusion + evidence archive"]
    V --> F["Finding, rollback, remediation"]
    F --> C
```

Edges represent **links that must be proven**, not assumed. For example:

- From `source_revision` to `build_run`: build logs or provenance must bind to the exact source.
- From `build_run` to `artifact_digest`: the output digest must belong to the run, not just a `latest` tag.
- From `artifact_digest` to `scan_report`: the scanner must analyze the exact subject or document its mapping method.
- From `approval` to `deployment`: the decision must be valid for the version, scope, and deployment time.
- From `deployment` to `runtime`: actual state checks are required, not just an orchestrator request.

A break between any two edges can undermine assurance for the entire release even if individual records appear valid.

## 4. Release Identifiers: Tag, Version, and Digest Are Not the Same

A release typically has several identifiers:

| Identifier | Typically Used For | Limitations |
|---|---|---|
| **Product version** | Communicating with users and managing compatibility | Can be rebuilt into different artifacts |
| **Release ID** | Grouping artifacts/configs/changes in one release | Must map to each individual component |
| **Git tag/branch** | Convenient source reference | Mutable unless protected; does not represent all build inputs |
| **Commit SHA** | Pointing to a revision in version control | Does not prove builder, dependencies, or artifact output |
| **Build run ID** | Tracing a single pipeline execution | One run can produce multiple outputs |
| **Artifact digest** | Identifying artifact contents via cryptographic hash | Does not prove contents are safe or built from a specific source |
| **Container image tag** | Human-readable registry address | Can be reassigned; must resolve to digest |
| **Deployment ID** | Identifying a rollout action | Can deploy multiple artifacts or succeed partially |
| **Runtime revision** | What is actually running at a point in time | Can differ from requested state during incomplete rollout |

**One release ID may require a multi-component manifest**: backend image, frontend assets, migration scripts, IaC revision, policy bundle, feature flags, and runtime config. Never assume “one application version = one file”.

### 4.1. Minimal Identifier Example

An evidence package might record:

- `release_id: REL-2026-044`
- `service_id: learning-order-api`
- `source_revision: <full-commit-id>`
- `build_run_id: ci-run-7421`
- `artifact_uri: registry.example.invalid/order-api@sha256:<digest>`
- `deployment_id: prod-rollout-0931`
- `target_environment: production`
- `release_policy_version: release-policy-v5`

These values illustrate structure only; `<digest>` is a **placeholder, not a real digest**. When collecting real evidence, store computed digests and cross-check them directly against the registry and runtime.

## 5. How Does Release Evidence Differ from Change Approval?

**Change approval** focuses on the **authorization decision for a change**; **release evidence** is the **comprehensive evidentiary package for a release**.

One release may comprise multiple change requests; one change request may require multiple deployments across regions, tenants, or canary stages. Therefore:

- Approvals must bind to the **exact scope and artifact**; having approval does not replace security tests.
- Release evidence includes **provenance, build integrity, test results, dependency evidence, approvals, execution, and post-release validation**.
- If deployment does not match the approved version, release evidence must record the discrepancy rather than editing the approval record to match.
- A rollback or hotfix can constitute a **new release event** with appropriate evidence requirements; do not assume full inheritance of a prior version's approval.

Notably, **authorized release** and **sufficiently assured release** can be distinct states. An emergency release may deploy under pre-defined emergency authority while certain tests remain pending; the record must expose unknowns, risks, and the plan to complete verification.

## 6. Designing a Release Evidence Contract

An **evidence contract** specifies **mandatory or conditional** evidence per release type, defining fields, sources, cadence, verification methods, and acceptance criteria.

| Contract Field | Content |
|---|---|
| `release_id` | Release identifier and change/deployment relationships |
| `scope` | Service, repo, artifact, environment, region, tenant, data |
| `release_type` | Planned, standard, emergency, hotfix, rollback, config-only, etc. |
| `risk_tier` | Risk tier under active policy |
| `required_claims` | Propositions that must be supported pre-/post-deploy |
| `required_evidence_items` | Source/build/test/scan/approval/deploy/monitoring |
| `authoritative_sources` | Primary source systems and retrieval methods |
| `subject_binding` | Keys linking evidence to artifact/diff/version |
| `temporal_semantics` | As-of, period, expiry, test timing, and cutoff |
| `acceptance_rules` | Pass/fail/inconclusive, thresholds, and blocking conditions |
| `quality_requirements` | Completeness, provenance, signature verification, data lag |
| `exception_process` | Authority, expiry, risk, compensating controls, and retest |
| `owners` | Evidence producer, reviewer, release authority, risk owner |
| `retention_and_access` | Storage, retention, RBAC, confidentiality, and audit trail |
| `review_triggers` | When code/config, pipeline, dependencies, or scope change |

Not every change needs hundreds of items; the contract should be **risk-based with a mandatory baseline**. Non-applicable items require justification and authority, never defaulting to `N/A` simply because a tool cannot export them.

### 6.1. Common Baseline Requirements

A foundational evidence set often includes:

1. Exact identification of the release and deployed artifacts.
2. Source revision and appropriate review history.
3. Build run and provenance/builder meeting the required assurance level.
4. Test outcomes and coverage per policy.
5. Security scans and dispositions for critical findings.
6. Dependency/SBOM or component inventory per applicable requirements.
7. Authorized approvals/decisions and valid exceptions.
8. Deployment audit, runtime version, and post-deploy checks.
9. Findings, rollback/recovery, and post-release outcomes.
10. Manifest, source metadata, retention, and re-auditability.

This is a **suggested framework**; organizations must tailor it to their threat model and obligations, rather than labeling a fixed list as “mandatory evidence for every system”.

## 7. Evidence at the Source Control Layer

For code-based releases, verify the **exact source fed into the build**:

- Repository and owning organization, URL, or controlled internal identifier.
- Full commit ID, tags, and branch/tag protection history.
- Pull request or change set, author/reviewer, and reviewed diff.
- Review status, required checks, and branch protection active at merge time.
- Additional commits after review and how approvals are invalidated.
- Privileged changes such as CI workflows, policy evaluators, deployment manifests, and secret references.
- Auto-generated components or upstream pulls outside the primary repo.
- Push, merge, and admin permissions capable of modifying review rules.

For instance, a scan report on commit `A` does not automatically apply to a release from commit `B` if B modifies dependencies or build scripts. Even when application source is identical, a modified workflow can change the toolchain and output.

### 7.1. Source Review Does Not Prove the Entire Artifact

A commit hash identifies **content in the repository**, not:

- That packages fetched during the build matched intended versions.
- That the build executed on a trusted runner.
- That a binary blob in the dependency cache was not altered.
- That the artifact was not swapped between build and release.
- That deployment actually runs the reviewed artifact.

Source evidence is therefore **one link**, not a final conclusion on supply-chain integrity.

## 8. Build Evidence and Provenance

**Build provenance** describes **which source an artifact came from, via which process and environment, by which entity, and with which inputs and outputs**. It lets reviewers trace from a released product back to its creation process.

Valuable metadata includes:

| Group | Metadata |
|---|---|
| **Identity** | Pipeline/project ID, builder identity, run ID |
| **Source** | Repository, revision, branch/tag, and source retrieval policy |
| **Invocation** | Workflow version, build parameters, trigger, actor |
| **Materials** | Dependencies, base images, build tools, configuration inputs |
| **Environment** | Runner type, isolation/trust boundary, privileges, and secrets handling |
| **Outputs** | Artifact IDs, digests, target registry, and publish event |
| **Timestamp** | Build start/end, provenance emission time |
| **Integrity/authenticity** | Signature/attestation and data to verify the signer |
| **Policy** | Rules for trusted builders, allowed sources, and gate conditions |

A CI log saying “build from branch main” is far less trustworthy than a record with an **immutable commit and output digest** tied to a verifiable builder identity. Still, **provenance generated by a runner that an attacker can control** remains limited; trust depends on **where provenance is generated, signing privileges, log mutability, and pipeline protection**.

### 8.1. Source-to-Artifact Is a Relationship Requiring Verification

An example claim:

> “Image `sha256:...` in the registry was produced by an authorized pipeline from commit S, with approved inputs and policies.”

Corresponding verification checks:

1. Signature/attestation subject matches the **digest proposed for release**.
2. Builder identity belongs to the organization's trusted list.
3. Workflow and source revision comply with rules.
4. Key inputs are recorded with no policy-violating uncontrolled dependencies.
5. Provenance was emitted at build time or backed by matching source proof.
6. Registry did not swap the subject between approval and deployment.

**Build reproducibility** (recreating identical output from defined inputs/conditions) is valuable, though **not a default requirement for all releases**. Some builds include timestamps, metadata, or non-deterministic inputs. When requiring reproducibility, define its scope and comparison method rather than assuming any digest difference proves an attack.

## 9. Artifact Digests, Checksums, and Digital Signatures

These three mechanisms serve distinct roles:

| Mechanism | What It Supports | What It Does Not Prove on Its Own |
|---|---|---|
| **Hash/checksum** | Two byte sequences match under an appropriate hash function | Who created the file, source code, tests, or safety |
| **Digital signature** | An entity holding a key signed the data/subject; aids tamper detection | That the signer reviewed the content or signed on a trusted system |
| **Signed attestation** | An actor states metadata about a subject in a verifiable format | That all metadata fields are true if the generator could be compromised |

Verifying a signature or attestation requires checking the **exact subject digest, identity/key, trust root, acceptance policy, timestamp, and verification status**. A valid signature from a key outside the trust policy must not count as a pass.

Storing `image:app:latest` allows the tag to move; resolve and compare the **image digest**. If a release spans multiple artifacts, each artifact has its own digest and evidence.

### 9.1. Simple Checksum Verification Example

In an environment with `sha256sum`, you can compute a file hash:

```bash
sha256sum dist/order-api.jar
```

On PowerShell, you can use:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath ".\dist\order-api.jar"
```

Both commands only **compute the hash of the file on disk**. They do not verify provenance, scan for malware, or authenticate release authorization. To verify integrity, compare the hash against an **authoritative reference value stored and protected independently**, rather than computing a hash and assuming the file is valid.

## 10. Software Bill of Materials (SBOM) and Dependency Evidence

An **SBOM** is an inventory of software components and dependency relationships in a product/build within a defined scope and format. Common formats are **SPDX** and **CycloneDX**; selection depends on tooling, obligations, and matching needs.

Key assurance questions:

- Is the SBOM bound to the **exact artifact digest/build**, or merely a list of repository dependencies?
- Does it include direct, transitive dependencies, and actually packaged components?
- Does it cover base images, runtime libs, native binaries, vendored code, or dynamically loaded components as required?
- Do components have sufficient identifiers and versions to match advisories?
- When and by which tool was the SBOM generated, and can its provenance be verified?
- Are missing/unknown components disclosed transparently?
- If a dependency updates post-build, does the old SBOM still apply?

**An SBOM is neither a scan report nor a list of remediated vulnerabilities.** A complete SBOM provides component visibility; assessing CVEs, exploitability, license/usage, or other obligations requires additional processes and data.

### 10.1. A Dependency Lockfile Is Not a Full SBOM

A lockfile records versions selected by a resolver, yet may miss libraries pre-installed in a base image or standalone binaries. A source-only SBOM can miss runtime components; conversely, binary/image analysis may lack metadata to identify every package. Multiple sources may need to be combined, with **scope and limitations** documented.

## 11. Evidence for Security Testing

Release evidence must show **which tests ran, on which inputs/version, under what conditions, and with what results**.

| Test Type | Claim Usually Supported | Expected Evidence | Limitations |
|---|---|---|---|
| **Unit tests** | Unit logic meets test cases | Test runner result, commit/artifact ref | Insufficient for end-to-end security |
| **Integration tests** | Components interact properly | Run ID, environment, fixtures, results | May differ from production |
| **Authentication/authorization tests** | Access adheres to roles and policies | Positive/negative results, identity scope | Easy to miss legacy/alternate API paths |
| **SAST** | Static analysis finds specific bug patterns in source | Tool/version, rule set, report, finding disposition | False positives/negatives; does not cover all behaviors |
| **DAST/API testing** | Runtime behavior on in-scope endpoints | Target build/version, URL scope, result | May miss endpoints or complex auth flows |
| **SCA/dependency scanning** | Evaluates components against advisory databases | SBOM/dependency set, tool/db timestamp, findings | Does not prove exploitability of all findings |
| **Container/IaC scanning** | Checks images/configs/policies | Digest/manifest, rules, severity | Snapshot may drift from runtime |
| **Secret scanning** | Detects potential exposed secrets in scope | Rule scope, finding review, result | Does not guarantee zero secrets in unscanned areas |
| **Threat-based security tests** | Exercises specific attack paths | Threat ID, test case, evidence, and limits | Supports only tested scenarios |
| **Performance/resilience tests** | Stability, load, failure handling | Workload profile, metrics, test environment | Does not prove all production conditions |

A scan showing `0 critical` does not mean **there are no critical vulnerabilities**. Inspect coverage, scanner database freshness, exclusions, suppressions, run failures, and timestamps. A run status of `success` may simply mean **the tool finished executing**, not “all findings are resolved”.

### 11.1. Mapping Tests to Requirements

Example requirement: “No production administrative API route allows an identity outside approved roles to modify configuration.”

Stronger evidence includes:

1. Inventory of in-scope APIs and permission-requiring methods.
2. Positive tests for authorized identities.
3. Negative tests for unauthorized identities.
4. Over-privilege or cross-tenant boundary tests per the threat model.
5. API/build version and policy configuration.
6. Actual results, test ID, timestamp, environment, and limitations.
7. Post-release tests when config/proxy/runtime affects enforcement.

An authentication unit test suite passing 100% without probing privileged endpoints is **insufficient** for this specific claim.

## 12. Vulnerability Evidence and Finding Decisions

Releases do not always require “zero findings”. Decision criteria must rely on **active risk policy**, obligation requirements, and finding disposition.

Every significant finding should record:

- Finding ID, type, affected asset/component/version, artifact digest, or scope.
- Severity and **rating rationale**, combining exposure, asset, exploitability, and impact where appropriate.
- Scan source, tool/database version, detection timestamp.
- Status: open, fixed, verified false positive, justified not applicable, valid exception, or under investigation.
- Owner, due date, remediation link, and retest method.
- Verification results on the **release artifact**, not just earlier source.
- Disposition if the finding remains open: block release, narrow scope, compensating controls, defer, or risk-accept with proper authority if permitted.

Never treat a finding as a **false positive** merely because developers comment “not exploitable”. Analysis, evidence, and appropriate review are required. Likewise, “scanner found nothing” differs from “the exploit path was tested under real conditions”.

### 12.1. Freshness and Vulnerability Database Updates

An image's digest stays fixed, yet **scan results can change** as vulnerability databases update. Release evidence must capture `scanned_at`, data/rule sources, and active policy at evaluation time. For aged artifacts or prolonged releases, a **re-scan** before deploy or post-release monitoring may be needed based on risk.

An old scan result is not perpetual evidence that an image is free of known risks.

## 13. Evidence for Containers, IaC, and Runtime Configuration

Not all changes live in the source binary. A release can change:

- Container base image, entrypoint, runtime user, filesystem permissions.
- Kubernetes Deployments, Services, admission policies, RBAC, secret refs.
- Terraform/IaC modules, security groups, DNS, load balancers, routes.
- Feature flags, environment variables, config maps, runtime overrides.
- Datastore migrations, retention, replication, backup schedules.
- IAM bindings, service account roles, and trust relationships.
- WAF/SIEM/EDR policies protecting the service.

Evidence items should cover:

| Item | Evidence to Focus On |
|---|---|
| **IaC plan/diff** | Change content, resource IDs, account, policy validation |
| **IaC apply** | Executor, target, result, what was actually applied |
| **Kubernetes manifest** | Approved manifest or revision, admission result |
| **Image** | Scanned digest, registry, signing/provenance policy |
| **Runtime configuration** | Traceable source snapshot post-rollout |
| **IAM** | Role delta, approver, grant event |
| **Network** | Source/destination/ports, negative path checks |
| **Secrets** | References to secret manager, permissions, and rotation; never store secret values |
| **Telemetry** | Collector, required events, rule health, and retest |

**Planned state** differs from **applied state**. A Terraform plan may be approved, yet applying to a different workspace or resource drift between plan and apply can yield unintended results. Link execution outcomes to the plan, state, and policy.

## 14. Database Migration and Data Release Evidence

For data-altering releases, “unit tests passed” is rarely enough. Risks include **data loss, transaction misordering, downtime, leakage, or inability to roll back**.

Suggested evidence set:

1. **Migration ID, script digest, and execution order**; mapped to service/version and target schema.
2. **Data impact assessment:** tables, fields, data types, estimated row counts, privacy impact.
3. **Pre-migration validation:** current schema, constraints, backup/restore readiness.
4. **Compatibility tests:** staged app/database rollout, read/write compatibility during transition.
5. **Rollback/roll-forward plan:** reversible data boundary, timeframe, and trigger conditions.
6. **Execution audit:** executed script, actor, timestamp, database ID, row counts/transaction status.
7. **Post-migration reconciliation:** total row counts, logical/consistency checksums, critical data checks.
8. **Error/exception evidence:** failed records, duplicate handling, missing data, and remediation.

A `DROP COLUMN` migration may not be reversible via application code rollback alone. The release authority must know the **consequences of a hypothetical rollback** and have suitable recovery/roll-forward measures.

If sensitive data appears in migration logs, evidence must be **minimized and protected**, never pushed raw into broad-access ticketing systems or artifact stores.

## 15. Release Approval and Release Decisions

A **release decision** should be made from **evidence readiness**, unlike an approver looking only at a release name and clicking Approve.

A sound decision specifies:

- Scope: release ID, artifact digests, environment, region/tenant, change IDs.
- Policy and mandatory conditions by risk tier.
- Reviewed tests/scans and results, plus blocked items.
- Open findings/exceptions and residual risks.
- Deployment plan, canary/rollback, and stop criteria.
- Approvers, authority, SoD, and timestamps.
- Validity expiry and re-approval triggers if code/config/artifact changes.

**Approving build A does not cover build B.** If a dependency updates, an image rebuilds, or impactful config changes, related evidence must be re-evaluated. A decision not bound to a digest can be misapplied to a different artifact.

**Emergency/hotfix** releases may follow a policy-preapproved streamlined path. Even then, record the **emergency conditions, decision authority, minimum evidence, omitted items, and schedule for retrospective review/retest**, rather than backdating approvals to mimic a standard flow.

## 16. Policy Gate: Allowing Release Only When Conditions Are Proven

A proper release gate enforces clear **invariants**:

- Artifact is identified and source/build provenance satisfies policy.
- Mandatory security checks **actually ran on the release subject**.
- Test results remain valid for the evaluated source/artifact/config.
- Findings exceeding thresholds are resolved or validly dispositioned per requirements.
- Release authorization applies to the exact artifact digest, scope, environment, and time.
- The releaser/deployer has proper permissions and cannot bypass the gate untraceably.
- When evidence is absent, failed, or unverifiable, **do not auto-mark pass**.

```text
function releaseGate(manifest, subject, target, context):
    require manifest.release_id != null
    require subject.digest == manifest.approved_artifact_digest
    require source_and_build_provenance_verified(subject)
    require required_test_results_valid_for(subject, target)
    require required_scan_results_valid_for(subject, context.policy_version)
    require all_mandatory_claims_supported()
    require all_blocking_findings_resolved_or_validly_handled()
    require release_decision_authorized_for(subject, target)
    require no_material_change_since_evidence_cutoff()
    require required_data_quality_and_audit_sources_healthy()
    return ALLOW

on failed_requirement_or_unknown:
    record_reason_and_policy_version()
    return DENY_OR_APPROVED_EXCEPTION_PATH
```

This is **illustrative pseudocode**, not a tested library or API. Real implementations must address **atomicity, just-before-deploy evaluation, race conditions, signer trust, policy modification permissions, and out-of-band deploy paths**.

If policy permits conditional approval, the gate should open only when **decision conditions are satisfied** or a valid exception path applies—not merely by checking that a ticket status is `approved`.

## 17. Preventing TOCTOU and Post-Check Artifact Swaps

**TOCTOU (time-of-check to time-of-use)** occurs when the state or subject at verification time **differs** from what is used at deployment time.

Scenarios:

1. Testing image tag `v2`, after which the tag is repointed to a different digest.
2. Scanner runs on build A; the release job rebuilds from the same branch after a dependency changed.
3. Approval granted for manifest revision 10, pipeline deploys revision 11.
4. IaC plan approved, but resources drift before `apply`.
5. Security gate passes before an exception expires.
6. Feature flag or runtime config is altered right after deploy.

Appropriate controls:

- **Promote the exact tested artifact digest**, minimizing rebuilds between environments.
- Verify signatures/provenance/scans **by subject digest**, not tag name alone.
- Bind decisions to the manifest, config, environment, and scope.
- Re-check active conditions immediately before deploy with verification logs.
- Record deployment audits and compare runtime digests/configs post-rollout.
- Monitor drift or out-of-band changes, especially for privileges and security controls.

Even when the artifact digest stays fixed, **changing feature flags, secret references, or external service dependencies** still alters system behavior. The contract must delineate what the approval covers and what remains to be verified at runtime.

## 18. Deployment Evidence: From Intent to Actual State

A deployment record should capture:

| Field | Rationale |
|---|---|
| `deployment_id` | Identifies the rollout, including retries and partial results |
| `release_id`, `change_id` | Links release and authorization |
| `environment`, `target_ids` | Cloud account, cluster, region, namespace, tenant |
| `started_at`, `completed_at` | Execution timestamps, standardized in UTC |
| `actor` / `workload_identity` | Deploying person or job and authority |
| `artifact_digests` | Actual deployed outputs, not just tags |
| `config_revision` | Manifest/IaC/feature flags and policy version |
| `deployment_method` | Pipeline, manual, blue-green, canary, rollback |
| `status`, `errors` | Success, partial failure, retry, or aborted |
| `post_deploy_checks` | Smoke, security, and data check outcomes |
| `audit_source` | Orchestrator/cloud/registry logs and query |
| `observed_runtime_state` | What is actually running post-rollout |

If the deployment tool returns `success` while some replicas still run an old image, claiming “100% new version running” overstates reality. Reconcile **actual runtime inventory**; rollout percentages, canaries, and unobserved portions must be explicitly reported.

### 18.1. Deployment Population

To verify that **all production releases have evidence**, do not start from the list of release tickets. Start from the **actual deployment population** derived from CI/CD, Kubernetes/cloud audits, IAM/config changes, registry pulls, and suitable independent sources. Then match each event to a release ID and manifest. Any deployment lacking a release record is a potential **bypass or evidence gap** requiring investigation.

## 19. Post-Release Evidence and Runtime Verification

An artifact that passed CI can still introduce risk in production:

- Runtime permissions broader than test configuration.
- Secrets or environment variables different from expected.
- Network policy applied differently from the IaC plan.
- Logging collector/alerts failing post-rollout.
- Database migration succeeding syntactically while corrupting business data.
- Canary looks good, yet real load or another region fails.
- Deployment tool completes, yet the service lacks security or functional readiness.

Post-release evidence categories:

| Category | Appropriate Evidence | Bounded Claim |
|---|---|---|
| **Version integrity** | Runtime digest/config snapshot | Exact artifact/config at observation time |
| **Functional health** | Smoke tests, SLO checks, canary outcomes | Tested functions work under measured conditions |
| **Security posture** | IAM/policy snapshot, config drift, network checks | Guardrails enforced for observed scope |
| **Telemetry** | Log ingestion, detection rule health, synthetic events | Observability operational for tested scenarios |
| **Data integrity** | Migration reconciliation, domain checks | Data meets defined criteria |
| **Dependency health** | Database, queue, KMS, third-party connectivity | Necessary dependencies active in check window |
| **Operational handoff** | Runbooks, on-call, rollback readiness | Ops team equipped for post-release response |
| **Finding tracking** | Exceptions, bugs, incidents, retests | Deviations logged with owners |

**Zero incidents after one hour** does not prove a release has no security flaws. Record the observation window and detection limitations.

## 20. Canary, Progressive Delivery, and Stop Decisions

For high-risk releases, organizations may use canary, blue-green, or phased rollouts to **limit blast radius**. Evidence should link:

1. Unique artifact digest or exact cross-stage mapping.
2. Canary user/traffic/region cohort, duration, and load profile.
3. Before/after metrics, error budget, latency, and security telemetry.
4. Mandatory tests for auth, data integrity, and security controls.
5. Approved rules for **promote, hold, abort, or rollback**.
6. Human or automated decision-maker with rationale and audit event.
7. Outcomes after expanding traffic, not merely canary results.

For instance, a 5% traffic canary without errors **does not prove** that administrator-only paths or customers in other regions were tested. Define **what makes a canary representative** for specific risk scenarios, and run separate tests for paths unexercised in the canary.

### 20.1. Guardrails Are More Than Performance Metrics

A rollout can be halted due to:

- Spike in authentication failures or anomalous permission denials.
- Disappearance of mandatory audit events.
- Migration data diverging from checkpoints.
- IAM/network policy widened outside scope.
- Data violation or critical security alert in the canary.
- Inability to verify the runtime digest matches the subject.

Stop rules must align with risk level and authority, never using `HTTP 200` alone as a success sign.

## 21. Rollback, Recovery, and Post-Failure Evidence

Rollback is a **change action** requiring evidence. “Rollback successful” is meaningful only when the reviewer knows the resulting state.

Suggested evidence:

- Rollback trigger and decision event, authorized person, and timestamp.
- Before/after artifacts and configs; which digest is now running.
- Which data could be restored and which steps were irreversible.
- Status of downstream connections, queues, caches, and message replays.
- Functional and security test outcomes on the restored version.
- Revocation of permissions, secrets, or connections added by the failed release.
- Linked incident/postmortem and findings requiring remediation.
- Re-release decision and new evidence requirements.

Especially with **database migrations**, rolling back the application does not automatically revert the schema or data. If transactions occurred after schema changes, you need a rollback/roll-forward or consistent restore strategy matching RPO/RTO and business needs.

A failed release must still **retain its evidence**. Deleting failed deployments from history so only successes remain distorts the assurance program's population.

## 22. Emergency Release and Hotfix Evidence

An emergency release may be required when a vulnerability is actively exploited or a service suffers a severe outage. Policy should define in advance the **permitted emergency pathway** and the **non-negotiable minimum evidence set**.

Minimum example under a hypothetical policy:

| Condition | Required Evidence |
|---|---|
| Truly urgent situation | Incident ID, severity, impact, person declaring emergency |
| Deployment authority | Actor, emergency authority, authorization event, expiry |
| Which artifact | Source ref, minimal build provenance, digest, and storage |
| Known risks | Feasible tests, limitations, threats, and rollback readiness |
| Decision | Timestamp, approver/emergency path per policy, rationale |
| Execution | Deployment event, runtime digest, health/security checks |
| Post-check | Time-bound review, deferred tests executed, findings, and remediation |

**A minimum evidence set does not mean “automatically compliant”.** It keeps emergency decisions traceable and bounded; deferred mandatory requirements need an owner, deadline, authorized decision, and retesting.

Never backdate approvals to disguise a post-release review as a pre-deploy approval. When policy permits retrospective review, record the actual **emergency branch** and real timestamps.

## 23. Protecting the Release Evidence Package and Provenance

Release evidence may contain architecture diagrams, dependency details, vulnerabilities, permissions, configs, test data, or sensitive logs. Ensure:

- **Access control:** appropriate permissions for producers, reviewers, auditors, release authorities, and operators.
- **Separation of duties:** the assessed party cannot unilaterally delete/alter all evidence and checking rules.
- **Integrity:** versioning, hashes, append-only/immutable retention where appropriate, and modification audit logs.
- **Confidentiality:** encryption, data minimization, justified redaction; never put secrets/tokens/keys in artifact reports.
- **Availability:** stored in backed-up storage meeting audit objectives, not solely on ephemeral runners.
- **Retention:** aligned with policy, contractual/legal obligations, and justified incident holds.
- **Provenance:** creator, tool/version, method, input/subject, timestamp, and policy used.
- **Auditability:** consistent evidence IDs and manifest, reconcilable with source records.

**A hash stored alongside a file where the same actor can alter both** is not strong independent proof. When higher assurance is required, use appropriate origin/signer/retention controls to mitigate simultaneous tampering of artifact and evidence.

You do not need to store **full real customer datasets** to prove data migration. Store row counts, set checksums/reconciliations, properly masked/pseudonymized IDs, and controlled test outputs; avoid turning evidence into a new leak vector.

## 24. Release Evidence Manifest: Tying Everything Together

An **evidence manifest** is an index describing **subjects, evidence items, relationships, and check outcomes**. It saves reviewers from guessing which release `scan-final-2.json` belongs to.

Typical relationships:

| Component | Mandatory Linkage |
|---|---|
| Release ID | Service and deployment scope |
| Source revision | Build run and review |
| Build run | Artifact digest and builder identity |
| Artifact digest | SBOM, scan/test subject, and signature/attestation |
| Approval | Release policy, risk tier, subject, target, and validity |
| Deployment | Artifact digest, target, and execution actor |
| Runtime observation | Deployment, timestamp, state, and config |
| Finding/exception | Test/scan result, owner, risk decision, and expiry |
| Post-release checks | Deployment ID and verified claims |
| Archive | Evidence URI, digest/verification status, retention |

A good manifest is **only an index**; it does not replace validation logic, authoritative records, or signatures. Broken references and inaccessible evidence must be treated as **data-quality gaps**.

## 25. Sample YAML: Release Evidence Bundle

This example is an **educational template for release governance**, not a mandatory standard format or directly runnable config. IDs, dummy digests, and timestamps are illustrative. Statuses are intentionally `pending` since no real evidence exists.

```yaml
release_evidence_bundle:
  release_id: REL-2026-044
  version: "1.0"
  service: learning-order-api
  release_type: normal
  risk_tier: high
  target:
    environment: production
    cloud_account: account-prod-a
    region: region-example
  assurance_status: pending

source:
  repository: repo-learning-order-api
  revision_ref: "example-full-source-revision"
  pull_request_ref: PR-184
  review_evidence_refs: [EV-REVIEW-001]
  source_policy_version: scm-policy-v3

build:
  run_id: CI-RUN-7421
  builder_identity: builder-prod-release
  workflow_ref: release-workflow-v6
  provenance_ref: EV-PROV-002
  build_started_at: "2026-11-28T01:30:00Z"
  build_completed_at: "2026-11-28T01:43:00Z"

subjects:
  - artifact_id: order-api-image
    artifact_uri: "registry.example.invalid/order-api:2.8.0"
    digest: "placeholder-not-a-real-sha256-digest"
    signature_attestation_ref: EV-SIGN-003
    sbom_ref: EV-SBOM-004
    security_scans:
      - evidence_ref: EV-SCA-005
        status: pending_review
      - evidence_ref: EV-CONTAINER-SCAN-006
        status: pending_review

quality_and_security:
  test_result_refs:
    - EV-UNIT-007
    - EV-INTEGRATION-008
    - EV-AUTHZ-009
  test_policy_ref: release-test-policy-v5
  test_assessment: pending
  unresolved_findings: []
  exception_refs: []
  evidence_cutoff_at: null

decision:
  policy_ref: release-policy-v5
  status: not_authorized
  approver_refs: []
  approval_event_ids: []
  authorized_artifact_digests: []
  approved_scope_ref: null

deployment:
  deployment_id: null
  deployment_status: not_started
  runtime_digest_ref: null
  actual_config_ref: null
  audit_evidence_refs: []

post_release:
  verification_status: not_started
  security_checks: []
  rollback_evidence_ref: null
  incident_refs: []

governance:
  evidence_owner: release-engineering
  assurance_reviewer: security-assurance
  risk_owner: product-security-owner
  retention_policy_ref: audit-evidence-retention-v2
  manifest_review_status: pending
```

In practice, `digest` must hold a **valid value from the registry/actual object**. The `unresolved_findings: []` field in the example **does not prove there are no findings** while scans remain pending review. Distinguish “not yet collected” from “verified none present”.

### 25.1. Why Not Just Use `all_green: true`?

A single aggregate flag loses critical context:

- Who inspected each evidence item?
- Which build did tests run on, and which SBOM did scans use?
- Are exceptions permitted under obligations?
- Does production still run the same artifact/config?
- Did new findings emerge after the evidence cutoff?
- Was the review independent from the pipeline operator?

The evidence package must retain **sub-results, decision criteria, and unknowns**, even when an overview dashboard shows summary statuses.

## 26. Machine-Readable Attestations and Verification

An **attestation** is a structured statement about a subject issued by an actor; it may carry a signature or authenticity protections. For release assurance, distinguish:

- **Subject:** which artifact digest?
- **Predicate/type:** statement about build provenance, scan result, or deployment?
- **Issuer/identity:** which system issued the statement?
- **Timestamp:** which run does it describe?
- **Inputs:** which sources, materials, workflows, and results were evaluated?
- **Signature/trust:** verification mechanism and permitted identities.
- **Policy:** rules checking whether the predicate has proper authority and version.

Abbreviated JSON data example (**not a formal attestation standard**):

```json
{
  "evidence_id": "EV-BUILD-ATT-001",
  "subject": {
    "name": "learning-order-api-image",
    "sha256": "placeholder-not-a-real-digest"
  },
  "predicate_type": "internal-build-provenance",
  "builder": "trusted-ci-builder",
  "source_revision": "example-revision",
  "build_run": "CI-RUN-7421",
  "created_at": "2026-11-28T01:43:00Z",
  "signature_verification": "not_performed",
  "policy_assessment": "pending"
}
```

The `signature_verification: not_performed` field shows that **having JSON does not mean it is verified**. Anyone could craft a JSON claiming “trusted-ci-builder” without holding the real builder's authority. You must verify the issuing source, signature, identity, and subject.

### 26.1. Signed Provenance Does Not Prove Bug-Free Code

A signed build attestation can support that a **verified builder produced the artifact via a defined process**, yet tests and security reviews remain necessary. A trusted build process can still produce an artifact with logic flaws or vulnerable dependencies. Thus, **supply-chain integrity** and **security functionality** are distinct parts of the assurance claim.

## 27. Checking Release Evidence Quality

A reviewer can apply these criteria:

| Attribute | Verification Method | Signs of Deficiency |
|---|---|---|
| **Completeness** | Do all mandatory claims have evidence per contract? | Missing deployment record or scan for a component |
| **Relevance** | Does evidence test the right release/requirement? | Unit tests unrelated to auth used for an auth claim |
| **Subject binding** | Do artifact/test/approval/deploy share the same digest or explained mapping? | Report cites only branch `main` |
| **Authenticity** | Are origin and identity verifiable? | Self-generated JSON claiming a trusted builder |
| **Integrity** | No silent file tampering; versioning/audit trail present? | Report altered without revision history |
| **Timeliness** | Scans/tests/approvals match current build and cutoff, not stale? | Using a scan from an image several updates old |
| **Reliability** | Appropriate tool/version, inputs, method, trust boundary? | Pipeline can skip tests without logging |
| **Population coverage** | Covers all artifacts, regions, tenants, configs, deploy events? | Checking one instance and concluding for the whole system |
| **Reproducibility** | Queries, run IDs, sources, and re-verification steps present? | Screenshot missing tenant/version |
| **Independence** | Appropriate role separation between reviewer and guardrail editor? | Deployer edits results and self-approves |
| **Confidentiality** | Evidence protected and data-minimized? | Access tokens stored in scan logs |
| **Actionability** | Findings/unknowns have owners and action plans? | Red report with no remediation |

Each item can be classified by status:

- `accepted_for_testing`: qualified for use as evaluation input.
- `supplement_required`: missing fields, sources, or scope that can be supplemented.
- `rejected_invalid`: wrong subject, unverifiable, or severe contradiction.
- `not_applicable`: substantiated basis for being out of scope.
- `pending`: not yet received or evaluated.

**Accepted evidence does not mean the control passed.** When a valid scan detects a policy-blocking vulnerability, it serves as **valid evidence for a fail result**.

## 28. Common Release Evidence Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `latest` tag as sole identifier | Unknown which artifact was tested | Store digest, build run, and runtime mapping |
| Rebuilding after scan/approval | Evidence no longer bound to released artifact | Promote same digest or re-evaluate |
| Having only green CI | Unclear which tests ran or if bypassed | Store test runs, rules, failures, and conditions |
| Generating source SBOM and claiming runtime coverage | Misses base image/native components | Define SBOM scope and reconcile with artifact |
| Using `0 critical` from scanner to claim “safe” | False negatives and gaps masked | Check coverage, data freshness, and threat tests |
| Having only an approval ticket | Does not prove artifact or deploy was authorized | Bind approval to digest, scope, and time |
| Not collecting deployment population | Out-of-band releases go unseen | Reconcile cloud/orchestrator/CI logs |
| Ignoring configs/feature flags | Runtime differs from tested build | Snapshots, policies, and drift monitoring |
| Lacking post-release validation | Actual post-deploy state unknown | Runtime verification and canary security checks |
| Storing secrets in test evidence | Creates a new leakage risk | Secret redaction, references, and RBAC |
| Artifact creator self-verifies everything | Lacks independence per risk tier | Independent reviewer and source logs |
| Exceptions lacking expiry or authority | Vulnerabilities persist indefinitely | Exception workflow, expiry, retest |
| Overwriting report when a finding appears | Audit trail lost | Versioned records, immutable retention where appropriate |
| Changing release status to `passed` when data is missing | False assurance | Unknown/inconclusive and data gap |
| Not testing rollback after migration | Unable to recover data | Test restore/roll-forward and rollback conditions |
| Unable to reopen past-period evidence | Unauditable in future audits | Manifest, retention, provenance, and access |

## 29. Testing the Release Evidence System

The evidence pipeline and gate themselves must be **tested like a security control**. Example scenarios:

| Scenario | Test Input | Expected Outcome |
|---|---|---|
| **Valid normal release** | Matching artifact and approvals, complete checks | Gate allows; full audit stored |
| **Missing test report** | Mandatory auth test missing | Deny or route through authorized exception path |
| **Scanner error** | Tool errors and produces no result | `unknown`, never default pass |
| **Wrong artifact** | Scan on digest A, deploy digest B | Reject subject mismatch |
| **Tampered attestation** | Payload altered post-signing | Signature/trust validation fails |
| **Untrusted signer** | Valid signature, identity not in allowlist | Must not count as approved evidence |
| **Stale approval** | Old approval predating diff or release policy change | Re-review per rules |
| **Missing SBOM component** | Base image omitted when policy requires it | Evidence gap; investigate and supplement |
| **CI bypass** | Cloud admin deploys directly | Deny via preventive control, or detect and raise finding |
| **Unknown deployment** | Real event lacking a release ID | Must not be excluded from population |
| **Emergency path** | Valid incident, minimum evidence | Follows emergency path, expiry, and post-check |
| **False emergency** | Normal release tagged emergency | Detected, not legitimized |
| **Config drift** | Runtime policy differs from manifest post-rollout | Fail verification / alert and action |
| **Partial rollout** | 80% pods new digest, 20% old | Report actual state; do not call deployment 100% complete |
| **Storage access loss** | Evidence archive inaccessible | Data-quality incident; do not assume complete evidence |
| **Rollback** | Revert to old artifact against new schema | Test compatibility/integrity; do not assume recovery complete |
| **Invalid exception** | Expired or wrong approver authority | Reject and escalate |

Test cases should specify `test_id`, policy version, input subject, expected/actual, timestamp, result source, owner, and evidence. Destructive or bypass tests must run only in approved environments/conditions to avoid accidental production incidents.

## 30. Release Evidence by Risk Level and Release Type

An organization should establish a **minimum baseline** and scale requirements by risk tier.

| Release Profile | Additional Evidence to Emphasize | Never Omit |
|---|---|---|
| **Low-risk UI/config** | Diff, core functionality, scope excluding data/privileges | Subject ID, source, decision, and deployment trace |
| **Production application/API** | Security tests, dependency/scans, runtime validation | Artifact binding and finding disposition |
| **IAM/network/security-policy** | Privilege/trust/network delta, negative tests, independent approval | Actual config verification and bypass paths |
| **Sensitive-data migration** | BIA, data impact, backup, reconciliation, rollback | Post-deploy data and schema evidence |
| **Critical payment/availability** | Resilience, DR, canary, recovery, business-owner sign-off | RTO/RPO and in-scope business validation |
| **Third-party/SaaS config** | Shared responsibility, vendor evidence, data flow/permission changes | Source basis and actual tenant config |
| **Emergency/hotfix** | Incident ID, authority, minimal tests, and retrospective | Audit trace, subject digest, and timestamps |
| **Rollback** | Recovered artifact/config, compatibility, data consequences | Identification of actual state and post-checks |

If a mandatory obligation requires specific evidence, it cannot be omitted merely because a project team classified the release as `low`. Internal risk tiers **do not alter legal/contractual terms**.

## 31. Case Study: Order API Release and Swapped Artifact

### 31.1. Context

A learning platform is releasing `order-api@2.8.0` to update order authorization. Components include: backend image, IAM service role, database migration, and transaction monitoring policy. The release is classified **high risk** because it affects payments and customer data.

Planned workflow:

1. PR reviewed at commit `A`.
2. CI builds image digest `D1`.
3. Security tests and dependency scan run on `D1`; findings reviewed.
4. Release authority approves `D1` for production region A scope.
5. Pipeline promotes `D1`, runs approved migration, and verifies runtime and audit.

### 31.2. Hypothetical Actual Events

After step 3, a build job reruns from the branch after a dependency update. It produces **digest `D2`**, yet the release ticket stays `Approved`. Tag `2.8.0` is updated to point to `D2`, and the pipeline deploys by tag. The CI dashboard displays `D1` tests as green.

| Evidence | Collected | Evaluation |
|---|---|---|
| PR review | Commit A reviewed | Insufficient for subsequent dependency change |
| Build run | D1 and D2 are distinct outputs | Must identify D2's inputs/provenance |
| Security scan | Report bound to D1 | Cannot automatically apply to D2 |
| Release approval | Approved subject D1 | Does not cover D2 without re-review |
| Deployment audit | Registry/orchestrator confirms D2 | Evidence of actual subject |
| Runtime verification | Pod runs D2 | Highlights mismatch; does not validate D1 scans |
| Data migration | Script execution log exists | Needs consistency and version mapping tests |

**Assurance conclusion:** Release evidence **does not support the claim that D2 was properly tested and authorized**. Having a green scan and an approval is insufficient because they belong to **subject D1**.

### 31.3. Remediation and Recurrence Prevention

- Immediately assess D2's security impact and decide containment/rollback under proper authority.
- Preserve D1 and D2 records intact; never edit scan/approval outcomes.
- Require new tests, scans, reviews, and authorization **for exact digest D2** if its use continues.
- Configure the gate to enforce `approved_digest == deploy_digest`, blocking unverified mutable tags.
- Add controls when build/release parameters change after the evidence cutoff.
- Audit other releases to check for systemic patterns, assign a risk owner, and raise a finding.
- Negative retest: point tag to D2 after D1 approval; the gate must deny.
- Monitor runtime and data integrity to evaluate actual impact.

### 31.4. The Risk of “Having All the Files” Without Linkage

Suppose the evidence repository holds 8 files: PR screenshot, CI log, scan report, SBOM, approval email, deployment log, runtime dashboard, and test report. **All 8 files exist**, yet without IDs/digests tying them to the same build, the organization cannot conclude D2 meets requirements. **File-count completeness** differs from **completeness of the argument and traceability chain**.

## 32. Metrics for Evaluating a Release Assurance Program

| Metric | Meaning | Limitations |
|---|---|---|
| **Evidence completeness by release** | Share of releases with all mandatory items | Must check subject binding, not just file count |
| **Verified provenance coverage** | Share of artifacts with verified provenance | Signatures/provenance do not prove bug-free code |
| **Artifact mismatch rate** | Releases where scanned/approved digest differs from deployed digest | May rise as detection improves |
| **Unknown deployment backlog** | Deployments lacking release ID/evidence | Must not be excluded from denominator |
| **Security gate failures** | Cases rejected by policy | Can indicate effective gates, not necessarily worse code |
| **Blocking finding escape** | Policy-violating findings that still released | Analyze root cause and actual exceptions |
| **Exception aging** | Duration release exceptions remain open | Requires risk levels and deadlines |
| **Post-release verification coverage** | Share of real rollouts with appropriate checks | Separate by region/tenant and partial rollouts |
| **Time-to-evidence** | Lag from release to complete evidence bundle | Should not incentivize dropping checks for speed |
| **Rollback verification failures** | Recovery attempts failing validation | Do not equate rollback event with recovery |
| **Evidence reproducibility** | Ability for another reviewer to locate and re-verify source/queries | Deleted sources create gaps |
| **Release traceability gaps** | Missing links on source→build→artifact→deploy | Prioritize on critical systems |

An illustrative formula:

\[
\mathrm{VerifiedEvidenceCoverage}
= \frac{\mathrm{Releases\ with\ verified\ required\ evidence}}
{\mathrm{All\ confirmed\ in\text{-}scope\ release\ events}}\times100\%.
\]

A key condition is that the **denominator** must come from release/deployment events identified via sufficiently trusted sources. If part of the deployment population is unobservable, report **unknown coverage** separately.

### 32.1. Numerical Analysis Example

Suppose this month had **120 in-scope deployment events**:

- **108** have complete evidence packages bound to exact digests and verified.
- **6** have evidence mismatches or failed mandatory conditions.
- **6** are missing one or more sources, hence **inconclusive**.

Verified complete evidence rate is `108/120 = 90%`; `unknown = 6/120 = 5%`. **The 6 failed events must not be merged with the 6 unknowns**. If some events lacked release records due to direct cloud deployments, investigate further rather than shrinking the denominator to report a higher rate.

The 90% figure **does not prove the system is 90% secure**. It reflects contract-defined evidence completeness and confirmed reconciliation over a period.

## 33. Hands-On Exercise: Designing an Evidence Bundle for a Learning Application Release

**Hypothetical scenario:** an online learning platform includes a frontend, course API, payment service, IdP, database, and two SaaS integrations. A new release adds teacher permissions and modifies the order schema migration. CI builds container images and deploys to two production regions.

Perform the following:

1. Write the **top-level assurance claim** for the release, stating version, regions, timeframe, and security objectives.
2. Identify **all release subjects**: backend/frontend images, migration scripts, IaC, IAM policies, and feature flags.
3. Design a **release evidence contract** split by low/high-risk with required fields.
4. Draw the source → build → digest → tests/scans/SBOM → approval → deploy → runtime diagram; mark where TOCTOU can occur.
5. Write a manifest for each artifact with `source_revision`, `build_run_id`, `digest`, `test_refs`, `scan_refs`, `approval_ref`, and `deployment_id`.
6. Design negative tests for the teacher-permission endpoint and data migration tests, including irreversible rollback.
7. Explain how to **verify provenance or attestations** (subject, signer identity, trust policy, timestamp), contrasting with hashes.
8. Design a gate that rejects deploying digest B using digest A's scan; log evidence for the rejection.
9. Identify deployment population sources independent of the release tracker; account for cloud console, emergency, and config-only changes.
10. Design canary and post-release checks: runtime digest, authz tests, transaction data, log source health, and hold/rollback conditions.
11. Given 120 events with 108 complete evidence, 6 fail, and 6 unknown, calculate metrics and explain limitations; do not treat missing evidence as pass.
12. Write a **finding** when a team uses mutable tags and digest-less approvals; state root cause, risk level, owner, action, and retest.
13. Create an **emergency hotfix** procedure for an actively exploited auth bug: minimum evidence, authorized actors, post-checks, and handling deferred tests.
14. Describe evidence protection (no stored tokens), retention, and reviewer/auditor access permissions.
15. Write a one-page assurance report covering: claim, scope, sufficient evidence, limitations, exceptions, decision, post-release checks, and next actions.

**Passing criteria:** an independent reviewer can **identify the exact running artifact, trace its build origin, prove tests/scans/approvals apply to the same subject, see deployment scope and outcomes, evaluate missing data, and reproduce the conclusion**. If a subject mismatch or unreconciled deployment path exists, do not claim all releases are assured.

## 34. Key Takeaways

**Release evidence is evidence intentionally linked to a specific release, enabling verification from source, build, and artifact through decision, deployment, and actual runtime state.** Its value lies not in the number of attached files, but in **subject accuracy, source trustworthiness, completeness, test quality, and re-auditability**.

Core chain:

**Source revision → build provenance → artifact digest → SBOM + security tests/scans → findings/exception decision → release authorization → deployment events → runtime verification → archive and remediation.**

In **SECURITY_SECURITY_ASSURANCE**, the guiding question must always be: **“Which exact claim does this evidence support, for which artifact, within what scope and period, produced by which source, verified by whom, and with what remaining limitations?”** A signed file does not prove bug-free software; a green CI does not prove the right build was deployed; an approval does not replace testing; and an operationally successful release cannot automatically be assumed to meet all security requirements.

When gaps appear, **distinguish fail from inconclusive, preserve findings, assign owners, retest after remediation, and retain history** so the release assurance program maintains real ongoing value.
