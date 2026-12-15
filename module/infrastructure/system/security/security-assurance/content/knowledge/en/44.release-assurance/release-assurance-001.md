# Security Release Gate in Release Assurance: Evidence-Backed Release Gates and Risk Decisions

## 1. What Is a Security Release Gate?

A development team has just finished an export-reporting feature. The CI pipeline reports “build succeeded”, all unit tests are green, and the product team wants to deploy immediately. However, this build adds an endpoint that accesses user data, updates a file-processing library, and grants a new cloud permission to a service account. If the organization only checks whether the build succeeded, it still does not know whether the release meets the **approved security conditions**.

A **security release gate** is a **rule-based decision point** in the chain of promoting a change into a target environment: it only allows progression when **mandatory security conditions are demonstrated by qualified evidence**, or when a deviation is handled through a valid exception decision in accordance with policy. A gate may be enforced through automation, human review, or a combination of both.

Within the **Release assurance** chapter of the **SECURITY_SECURITY_ASSURANCE** module, the gate must serve the overarching objective: **evidence-backed assessment that the system meets its security objectives**, spanning risk analysis, requirements, and security controls through testing, audit, finding remediation, and continuous monitoring. Therefore, a good gate does not merely record “CI green”; it must specify **which release, which control, which evidence, which decision, and within what scope**.

**A security release gate does not guarantee “completely secure” software.** It enables accountable decision-making according to the defined assurance level, scope, and failure model. A gate does not replace threat modeling, in-depth security testing, auditing, or post-deployment detection and response.

### Learning Objectives

After this lesson, learners can:

1. Build release security criteria based on risks, requirements, and controls.
2. Define gates at **source change, build, artifact promotion, deployment, and post-release verification**.
3. Bind evidence to the exact **source revision, artifact digest, pipeline run, deployment target**, and inspection period.
4. Design security checks covering identity, code, dependencies, secrets, IaC, configuration, data/authorization, and supply-chain provenance.
5. Distinguish per-control outcomes (**PASS, FAIL, INCONCLUSIVE**) from release decisions (**GO, CONDITIONAL GO, HOLD, NO GO**).
6. Manage false positives, evidence gaps, authorized exceptions, and emergency releases without silently bypassing the gate.
7. Design rollback/containment, canary monitoring, and post-release assurance closure.

## 2. Foundational Terminology

| Term | Meaning in Release Assurance | Should Not Be Confused With |
|---|---|---|
| **Release** | The version selected to be promoted into an environment or delivered to users | Merely a commit or an unreleased build |
| **Build** | The process of producing artifacts from source and dependencies | What is actually running in production |
| **Artifact** | Container image, binary, package, migration bundle, policy package | A mutable tag name |
| **Release candidate (RC)** | The set of artifacts and configurations proposed for release | A branch or a single version number |
| **Security release gate** | A verification and decision gate based on approved criteria | A standalone scanner or checkbox |
| **Control requirement** | The condition expected at release under policy/risk | The name of a testing tool |
| **Evidence** | Measurements, configurations, reports, approvals, and raw records supporting a claim | An unsourced “compliant” label |
| **Policy-as-code** | Expressing and evaluating release rules in versioned code | Automatically accepting risk outside authority |
| **Attestation** | A record issued by an actor about source/process/subject in a defined format | Absolute proof that the content is bug-free |
| **Provenance** | The chain of information about source and steps used to produce an artifact | A file checksum alone |
| **Promotion** | Advancing an accepted artifact to the next stage | Rebuilding a different artifact from the same code |
| **Exception** | A scoped, time-bound, and authorized decision regarding a deviation | Deleting a FAIL or permanently disabling the gate |
| **Deploy verification** | Verifying that the environment actually runs the evaluated artifact/config | Pipeline reporting “deployment successful” |
| **Post-release assurance** | Monitoring, verifying, and handling deviations after deployment | Ending responsibility as soon as the gate is PASS |

**Gate result** (PASS/BLOCK/UNKNOWN) and **release decision** (GO/HOLD/NO GO/CONDITIONAL GO) should be stored as two separate fields: a business decision may rely on a valid exception, but an exception **does not turn a FAIL control into a PASS**.

## 3. Which Risks Does a Security Release Gate Address?

You should start from **threats and business impact**, not from the list of scanners currently available.

| Risk at Release Time | Example Failure Mode | What the Gate Must Support |
|---|---|---|
| Dangerous code changes | New endpoint lacks per-object access control | Authorization tests, review, and updated threat model |
| Supply-chain compromise | Artifact altered or built on an untrusted runner | Provenance, trusted builder identity, digest/signature checks |
| Vulnerable dependencies | Library with a critical vulnerability in an exploitable path | SCA + reachability/exposure triage and decision |
| Secret leakage | Real token appears in commit or artifact | Secret scan, revoke/rotation evidence if exposed |
| IaC drift | Storage/public network config exceeds baseline | IaC policy, effective-config verification |
| Privilege escalation | Deployment creates a wildcard role for a workload | IAM policy diff, least-privilege tests |
| Data integrity | Migration loses/corrupts data or breaks invariants | Migration plan, backup/restore readiness, reconciliation |
| Observability gap | Audit event sources or alerts are not functioning | End-to-end telemetry test, monitor readiness |
| Failed rollback | New schema/code is not backward-compatible | Rollback/forward-fix plan and scenario rehearsal |
| Incomplete approval | Change lacks an accountable owner or approved risk | Ownership, change authority, exception controls |

Gates are especially critical when **blast radius increases**: production, Internet-facing services, IAM, sensitive data, billing, KMS, CI/CD, cloud infrastructure, and shared components.

**Do not impose the same heavyweight gate on everything.** A static content change and a change to a service issuing access tokens may require different sets of controls, evidence, and approvals. Even so, every release needs **minimum conditions** for source, verification, and traceability.

## 4. Release Boundaries Must Be Defined Before Verification

The statement “version 2.4 passed the security gate” is only meaningful when that version identifies an **immutable set of assets** and a target environment.

A **release scope** should include:

- Repository, protected source revision/commit, and change request ID.
- Build workflow, run ID, builder/runner identity, and build config version.
- Artifact names **with immutable digests**, not just tags like `latest` or `v2.4`.
- SBOM/dependency snapshot bound to the artifact.
- IaC manifests, database migrations, feature flags, and config revisions that must travel together.
- Service name, namespace/account/cluster, tenant, region, environment, and deployment strategy.
- Affected data, privileged identities, new external connections, and third parties.
- Client/API/schema versions that must remain compatible and other release dependencies.
- Availability/data integrity targets, and rollback or forward-recovery plan.
- Gate evaluation timestamp, cutoff, and expiration/trigger for each piece of evidence.

### Example Release Identity

```yaml
release_id: rel-20261128-001
service_id: learning-api
environment: production
source:
  repository_id: repo-learning-api
  commit_sha: "b7e9f5a8c62d..."
build:
  workflow_id: secure-build-v5
  run_id: build-8742
artifacts:
  - name: learning-api
    image: "registry.example.invalid/learning-api"
    digest: "sha256:EXAMPLE_DIGEST_NOT_REAL"
deployment:
  cluster_id: prod-cluster-a
  namespace: learning
  regions: [region-a]
  helm_chart_revision: "chart-rev-73"
  database_migration_bundle: "migrations-021"
  feature_flags_revision: "flags-20261128-01"
```

The data above is **illustrative**, not a valid URI or digest for deployment. In a real system, you must store **full-length digests using the proper algorithm** and verify all references from trusted sources. The `...` merely simulates part of a source commit and is not an identifier allowed for attestation.

If the gate inspects digest A while deployment pulls digest B, the gate result **no longer applies**. You must verify artifact promotion and runtime identity to prevent *time-of-check/time-of-use (TOCTOU)*.

## 5. Where Does a Security Release Gate Sit in the SDLC?

A single gate at the end of the pipeline cannot replace early checks; yet many early checks are also insufficient without proper verification at deployment time.

```mermaid
flowchart LR
  A["Threat/risk + release scope"] --> B["Source gate<br/>review + secrets"]
  B --> C["Build gate<br/>tests + SAST/SCA"]
  C --> D["Artifact gate<br/>SBOM + provenance"]
  D --> E["Promotion gate<br/>policy + approval"]
  E --> F["Deploy gate<br/>digest + environment"]
  F --> G["Post-deploy check<br/>canary + telemetry"]
  G --> H["Continuous monitoring<br/>finding + rollback"]
```

| Checkpoint | Objective | Typical Evidence |
|---|---|---|
| **Pre-merge/source** | Prevent unreviewed code or configuration | PR approval, diff, threat-model impact, secret detection |
| **Build** | Verify code/tests and build environment | Test runs, SAST/SCA, tool versions, build logs |
| **Artifact** | Know exactly what was produced and its origin | Immutable digest, provenance/attestations, SBOM, signing |
| **Pre-promotion** | Evaluate the release candidate against baseline and risk | Gate evaluation, findings, exceptions, approval |
| **Pre-deploy** | Block wrong artifact, wrong environment, and wrong privilege | Target ID, image admission, policy check, change window |
| **Post-deploy** | Verify actual deployment and detect regressions | Runtime digest, smoke/security tests, audit/alert evidence |
| **Continuous assurance** | Detect drift, incidents, and new CVEs | Monitoring, retest, remediation, and review triggers |

You can **reuse** a build scan result if it is accurately bound to the artifact digest and still within its validity window, rather than rescanning everything at every stage. However, do not use reuse to bypass **runtime-specific controls** such as effective IAM, network exposure, KMS access, and tenant policy.

## 6. Designing a Risk-Based Release Security Policy

A security release gate needs a **clear, versioned policy with an owner and approval authority**. Before selecting tools, define:

1. **Applicability:** which release types, service criticality levels, environments, data classes, and privileges fall under the policy.
2. **Security objectives:** confidentiality, integrity, availability, accountability, resilience, and supply-chain trust.
3. **Control categories:** which conditions are always mandatory, and which apply only to specific change types.
4. **Evidence requirements:** evidence types, freshness/expiration, sources, coverage, and verification methods.
5. **Decision rules:** hard blocks, thresholds, severity/likelihood, and `INCONCLUSIVE` and N/A conditions.
6. **Exception authority:** who has authority to approve risk acceptance, scope, and expiration; what cannot be waived.
7. **Deployment constraints:** artifact identity, target environment, change window, and rollback readiness.
8. **Monitoring after GO:** signals that must remain healthy, canary duration, and rollback decision authority.
9. **Version control:** policy changes must be reviewed; older releases retain evaluation records under the policy version in effect at that time.
10. **Evidence retention:** storage location, access controls, sensitivity, and retention period.

**The baseline must be defined before reading test results.** You should not change thresholds or disable rules simply because a specific release failed, unless there is a properly authorized policy change or risk decision with an audit history.

### Illustrative Release Tiers

| Release Tier | Change Type | Enhanced Requirements |
|---|---|---|
| **Low** | Copy/UI with no new data handling or permissions | Review, basic tests, artifact traceability |
| **Medium** | Business API without adding privileged access | Standard scans, security regression, and dependency checks |
| **High** | Internet-facing API, sensitive data, cloud IAM/network | Threat-model delta, authorization tests, IaC/identity evidence, release sign-off |
| **Critical** | IdP, payments, KMS, CI/CD, shared platform, major data migration | Independent review per policy, end-to-end tests, DR/rollback, executive/authority gate when needed |

Tiers are only a methodological suggestion. A low-tier release must still be **BLOCKED** if a real secret is exposed or an artifact is unverified against an organizational hard-gate condition.

## 7. From Requirement to Gate: Auditable Mapping

Every rule in the release gate should specify the **proposition being demonstrated**, rather than stating “scan = green”.

| Requirement ID | Gate Assertion | Evidence/Test | When Not Met |
|---|---|---|---|
| `REL-SRC-01` | Code belongs to a protected revision and was reviewed with proper authority | Commit, branch policy, PR approval records | HOLD/BLOCK per policy |
| `REL-BLD-02` | Built from a trusted pipeline with no uncontrolled steps | Provenance, runner identity, workflow version | BLOCK on broken chain of trust |
| `REL-SCA-03` | Dependency findings triaged per risk policy | SBOM, SCA findings, exposure/exception records | BLOCK/HOLD if unresolved blocker |
| `REL-APP-04` | New authorization tested within scope | API tests, object-level access negative tests | BLOCK if test confirms bypass |
| `REL-SEC-05` | No unhandled real secrets in source/artifact | Secret detection, revoke/rotation incident record | BLOCK or require security decision |
| `REL-IAC-06` | IaC and effective deployment scope meet baseline | Policy result, diff, live config/permissions | HOLD/BLOCK on incorrect permissions or public exposure |
| `REL-OBS-07` | Audit/security telemetry for critical paths is operational | Source-to-SIEM event test, alert receipt | Do not auto-PASS when telemetry is missing |
| `REL-ART-08` | Artifact verified for correct source and digest | Verified attestations, signature, registry digest | BLOCK on identity/digest mismatch |
| `REL-OPS-09` | Feasible impact reduction and recovery plan exists | Rollback/recovery test, schema plan, DR readiness | HOLD when release increases continuity risk |
| `REL-GOV-10` | Owner, decision, and exceptions are valid | Release record, risk owner approval, expiry | Do not deploy outside authority |

The IDs above are an **illustrative baseline** for an organization, not official clause numbers of a formal framework. When using an actual standard, map to the exact document/version, scope, and applicable obligations.

## 8. Governance: Who Is Accountable for the Release Gate?

An automated gate can conclude “BLOCK”, but humans remain accountable for designing policy, collecting evidence, handling exceptions, and making release decisions.

| Role | Responsibility |
|---|---|
| **Release owner** | Defines release scope; accountable for coordinating go-live, checklist, dependencies, and post-release checks |
| **Service/product owner** | Evaluates business impact, data, availability, resources, and release priority |
| **Security control owner** | Owns policies/controls and verification criteria within their domain |
| **Security assurance assessor** | Evaluates evidence, checks limitations and counter-evidence, and concludes on controls |
| **Build/platform/DevSecOps owner** | Ensures runners, pipelines, registries, admission controls, and automation are protected |
| **Remediation/finding owner** | Coordinates deviations, deadlines, fix evidence, and retests |
| **Risk owner** | Decides on accepting residual risk within delegated authority |
| **Change authority** | Authorizes production changes per policy and deployment windows |
| **Incident commander/on-call** | Commands response when a release causes an incident, per IR procedures |
| **Compliance/legal** | Confirms non-waivable obligations and approvals/notifications when needed |

### Example RACI for Key Decisions

| Activity | Release Owner | Engineering | Security Assessor | Risk Owner | Change Authority |
|---|---|---|---|---|---|
| Prepare scope and manifest | **A** | **R** | C | I | I |
| Implement security checks | C | **A/R** | C | I | I |
| Conclude on evidence quality | C | C | **A/R** | I | I |
| Propose blocker remediation | **A** (coordinate) | **R** | C | C | I |
| Risk acceptance/exception | C | C | C | **A/R** | I |
| Production deployment decision | **R** (coordinate) | R | C | C | **A** |
| Verification and roll-forward/back | **A** (coordinate) | **R** | C | C | C |

This is a **role-assignment pattern**, not a replacement for an organizational authority matrix. One person may hold multiple roles in a small organization, but **risk acceptance** and **independent validation when required** must not be inferred from shared ownership of the pipeline.

## 9. Evidence Quality: Can the Gate Trust the Scan Result?

A JSON file saying `"security": "pass"` is not enough. Gate evidence must meet minimum quality attributes:

| Attribute | Question | Example Failure |
|---|---|---|
| **Relevance** | Does the evidence address the exact gate assertion? | Using generic unit tests to prove object-level authorization |
| **Scope** | Does it match the artifact digest, service, branch, environment, tenant? | Using SAST from a previous commit for the current binary |
| **Completeness** | Are all files/modules/assets included without ignoring failed jobs? | Scanner runs only on `src/main` while code also resides in `plugins` |
| **Freshness** | Is the check recent enough for the release state? | SBOM from last week's build when dependencies have changed |
| **Accuracy** | Did the scanner/translator interpret data and findings accurately? | False-positive filter wrongly applied to a real path |
| **Provenance** | Are collector, job, tool version, repo, input, and config known? | Screenshot without a run ID |
| **Integrity** | Are artifacts/results protected from unauthorized modification? | Report allows upload replacement without audit history |
| **Reproducibility** | Can it be rerun or raw data reviewed with the same inputs? | Only the text “OK” remains |
| **Independence** | Is the reviewer doing more than rubber-stamping self-selected output? | Assignee dismisses findings and self-approves |
| **Confidentiality** | Does evidence exclude secrets, PII, and sensitive data? | Uploading credentials to a public ticket |

**High-quality evidence can prove a FAIL.** Conversely, if a job fails to run due to expired permissions, timeout, or scanner unavailability, the gate must receive `INCONCLUSIVE`/`UNKNOWN`, not treat “0 findings” as PASS.

### Time-of-Check / Time-of-Use

Suppose image digest A is scanned and signed at 10:00, but deployment at 11:00 uses the `latest` tag pointing to digest B. The “scanned” condition for A does not support B. Evaluation must be bound to the **immutable subject digest**, verified from the registry, and checked against the digest actually running after deployment.

## 10. Source/Change Gate: Protecting Where Changes Originate

At the source stage, verify **the right code, the right people, and the right process**, especially for privilege or trust-boundary changes.

Commonly evaluated controls:

- Protected branches/tags, merge/push permissions, and required-check rules.
- Reviews by authorized individuals, separation-of-duties policies, and review when the pipeline/policy itself changes.
- Threat-model delta for new endpoints, roles, data flows, trust boundaries, or secrets.
- Secure coding rules, input validation, authentication/authorization, and an appropriate test plan.
- Secret detection in commits/diffs and handling mechanisms for **real leaks** (revoke/rotate, incident evaluation), not just deleting the string.
- Commit/workflow identity and traceability to artifact origin.
- Protection of build configs, dependency lockfiles, release scripts, and IaC.
- Separate review for changes to gate code/policy to prevent lowering thresholds just to ship.

**Review approved does not mean the code is secure.** It is only one piece of evidence about change governance and must be combined with testing and architectural checks.

### Pipeline Changes Are High-Risk Changes

A modification to a workflow with permissions to publish artifacts or deploy to production can be **more powerful than a feature-code change** because it can subvert all other checks. The gate needs guardrails for runner permissions, credential use, workflow provenance, repository controls, and approvals for sensitive changes.

## 11. Build Gate: Protecting the Artifact Creation Chain

A build may pass tests yet be produced by an uncontrolled runner, unspecified dependencies, or a workflow altered during execution.

What to observe:

| Control | Verification Question |
|---|---|
| **Builder identity** | Who/which system performed the build, and how was it authenticated? |
| **Source identity** | Does the commit/repository match the approved protected revision? |
| **Build definition** | Which workflow, Dockerfile, toolchain, and config version were used? |
| **Runner trust** | Is the runner isolated, ephemeral when appropriate, least-privilege, and free of arbitrary secret access? |
| **Dependency resolution** | Are dependencies pinned/resolved and recorded sufficiently for traceability? |
| **Secrets isolation** | Which secrets are permitted, and are leaks into artifacts/logs/caches prevented? |
| **Build output** | What are the artifact digest, subject, and output location? |
| **Reproducibility/provenance** | Can source/build steps and outputs be verified from a trusted system? |
| **Policy evidence** | Are tool runs, test suites, and rule versions bound to the run/digest? |

**Reproducible builds** can improve verifiability, though they are not always mandatory for every system; **provenance attestation** also does not by default prove the builder was uncompromised. You must evaluate the trust model: signing keys, runner isolation, workload identity, and where artifacts are stored.

Supply-chain assurance levels can reference practices such as **SLSA**, but you must apply the exact version, applicable requirements, and scope; do not claim “SLSA compliant” solely because a self-generated manifest exists.

## 12. Artifact Identity, Signatures, and Provenance

To block out-of-band releases, the gate must verify that **the artifact was built by a trusted process**, has the **exact digest**, and was not swapped during promotion/deployment.

### Three Non-Interchangeable Properties

| Property | What It Proves When Verified Properly | What It Does Not Prove by Itself |
|---|---|---|
| **Cryptographic digest** | Byte content matches a recorded value | Who created it or that the content is malware-free |
| **Verified signature** | Holder of a valid key/identity signed the data per trust policy | That the signer is trustworthy in all contexts or that tests ran |
| **Provenance attestation** | An authenticated actor declares source, builder, and process per schema | That all claimed content is true if the builder is untrusted |
| **SBOM** | Component inventory declared per scope and method | That every dependency is listed or vulnerability-free |
| **Security test attestation** | Tool/test declares results for a specific subject/period | That all test paths and unknown risks were checked |

The gate must verify: **subject digest**, signed by the **correct identity/trust root**; provenance describing an allowed **repo/source revision/workflow/builder**; attestations linked to the **exact digest**; and policy checks executed in the appropriate environment.

### Artifact Promotion Instead of Ad-Hoc Rebuilds

It is recommended to preserve the exact artifact digest across environments when architecturally appropriate. Rebuilding for production from the same commit when a floating dependency has changed produces a different artifact; the gate must re-verify evidence that depends on the new artifact.

If multiple CPU architectures or build variants are used, bind evidence to each **image/platform digest or manifest subject** matching the release model, rather than assuming all variants are identical.

## 13. Dependency and SBOM Gate

Dependencies are a source of supply-chain risk, but the raw CVE count in a report is **not a direct measure** of release risk without context.

### What to Evaluate

1. Have direct, transitive, runtime, and build-time dependencies been captured appropriately?
2. Is the SBOM bound to the exact release artifact/digest and generation method?
3. To what degree are component versions, artifact origins, and package integrity verified?
4. Are there relevant advisories/vulnerabilities; what are their specific severity, exploitability, reachability, and exposure?
5. Are there risky packages: abandoned, compromised source, unsigned releases, or dependency confusion?
6. Are update policies, pinning/locking, transitive dependency reviews, and remediation owners in place?
7. Does an exception for a vulnerability apply to the exact package/version/scope and remain unexpired?
8. Is there capability to retest when a new advisory emerges after the release is GO?

### Two Misinterpretations

- **“0 CVEs” = zero risk:** vulnerability databases may be incomplete, the SBOM may be partial, or the flaw may be in first-party code.
- **“1 High CVE” = automatic BLOCK in all cases:** an unreachable vulnerability that is mitigated may warrant a different risk decision under policy; however, if it is a **blocking requirement**, it must be remediated or approved by the proper authority.

Thresholds can use severity as an **input**, but should not ignore exposure, fix availability, mitigation validity, and the risk of delaying the release. An **untriaged finding** differs from an **accepted exception**; never delete a finding just to meet a threshold.

## 14. Static, Dynamic, and Application Security Testing at the Gate

Different test types support different claims:

| Check | What It Supports | Limitations |
|---|---|---|
| **SAST** | Finds certain bug patterns in defined source/binaries | False positives/negatives; does not prove runtime authorization |
| **SCA** | Identifies packages and vulnerability advisories | Does not confirm reachability/exploitability on its own |
| **Secret scanning** | Detects patterns/credentials at risk of exposure | Detectors can miss items; real secrets require revocation |
| **DAST** | Probes running application behavior through interfaces | Coverage depends on auth, paths, test data, and config |
| **API security tests** | Authn/authz, input validation, data exposure per API contract | Test paths may miss new cases |
| **Unit/integration tests** | Verifies security invariants in code and integrations | Green tests do not prove whole-system security |
| **Fuzz testing** | Finds faults from mutated inputs in suitable components | Does not guarantee finding all bugs and requires triage |
| **Manual review/pen test** | Explores complex business logic and trust boundaries | Scoped and point-in-time; not applied by default to every release |
| **Threat model review** | Examines new risks and control strategies | Design/reasoning artifact, does not replace runtime tests |

Do not demand a **full pentest for every README change**. Instead, define **triggers** for enhanced testing: changes to IAM, data permissions, payment/PII flows, cryptography, public endpoints, risky parsing, auth flows, or major architectural changes.

### Example Authorization Assertion

A release adds the API `GET /reports/{report_id}`. The claim to verify is not “the API returns 200”, but rather:

> Actors can only read reports they are authorized to access, even when changing `report_id` or tenant context, within the approved API scope and identity types.

Evidence: positive test for an authorized user, negative tests for a cross-tenant user and an unauthorized same-tenant user, source logs, API revision, and policy mappings. Exclude real user data from test artifacts whenever synthetic data can be used.

## 15. IaC, Cloud, and Deployment Configuration Gate

A codebase may pass application tests while Terraform/Kubernetes/Helm manifests widen permissions or expose data.

Layers to examine:

- **IaC static check:** network reachability, storage exposure, encryption, KMS, workload privileges, audit logging, secure defaults.
- **Policy-as-code:** rules by environment, resource type, data class, permission scope; with separated exception logic.
- **Plan/diff review:** inspect the *delta* from the live running environment, not just desired state in the repository.
- **Admission/runtime guard:** block deployments with invalid security contexts, unsafe privileges, or images failing policy.
- **Live-state verification:** confirm actual configuration in the exact cluster/account/region; drift can occur outside IaC.
- **IAM effective permissions:** inspect combined permissions from roles, inheritance, resource policies, impersonation, or the cloud control plane.
- **Secrets/config:** environment variables, secret mounting, rotation, logging redaction, and exposure.
- **Tenant-specific controls:** SSO/MFA, audit export, retention, data residency, and API permissions when using SaaS.

### Configuration Verification Diagram

```mermaid
flowchart TD
  A["Versioned IaC + baseline"] --> B["Static policy + plan diff"]
  B --> C["Approved target and change"]
  C --> D["Deployment admission"]
  D --> E["Effective live config"]
  E --> F["Security behavior and logs"]
  F --> G["Evidence for release decision"]
  X["Exceptions/risk decisions"] -. "Scoped and time-limited" .-> G
```

**A policy-as-code PASS on a manifest does not prove production is configured properly** if deployment uses overrides, feature flags, out-of-band changes, or different cluster policies. The gate must know **what was intended**, **what was deployed**, and **what took effect**.

## 16. Data Protection, Database Migration, and Privacy Gate

Releases that alter schemas, data flows, encryption, or retention often have impacts that **cannot be undone simply by rolling back code**.

Examples:

- A migration renames a field and breaks customer data mapping.
- A new index/constraint causes write API failures under high traffic.
- Changing a key role prevents the application from decrypting backups.
- A feature upgrade uses learner data for a new purpose not yet reviewed for privacy.
- Retention/deletion changes cause copies to persist past their deadline.
- A new data export leaks reports to another tenant.

### Data Checklist by Risk Path

| Proposition | Appropriate Evidence |
|---|---|
| Data flow and purpose are not expanded without authorization | Data flow diff, privacy/security assessment, contract applicability |
| Migration preserves integrity | Schema change plan, staging rehearsal, reconciliation invariants |
| Data access enforces authorization | Tenant isolation tests, row/object access checks |
| Encryption/key use meets requirements | Effective config, KMS grant checks, authorized decrypt test |
| Backup/recovery path remains operational | Appropriate restore exercise, data consistency checks, RPO/RTO when applicable |
| Retention/deletion remains compliant | Config/rule diff, deletion workflow tests |
| Rollback does not corrupt data | Expand/contract migration, compatibility matrix, recovery plan |

**A release gate should not infer RPO from “backup job succeeded”.** A backup system must be evaluated by its ability to restore data at a suitable consistency point; a restore test with a transaction watermark may be needed when a release changes backup/DB/KMS dependencies.

## 17. Test Coverage, Evidence Freshness, and Unknowns

Sometimes a pipeline runs **every configured job** yet still misses code or environments. A security release gate must define *coverage* per claim, not merely count the percentage of “green” jobs.

| Coverage | Denominator to Define | Example Gap |
|---|---|---|
| Source coverage | All changed modules/files requiring inspection | Monorepo scanner skips plugins |
| Dependency coverage | Dependencies in the release artifact | SBOM omits native libraries |
| Control coverage | Applicable security requirements | Logging check did not run even though release added an admin path |
| Asset coverage | Impacted services/accounts/regions | Only tested tenant A, skipped tenant B |
| API/test coverage | Risky endpoints/identity paths | Tested authorized success only, no negative tests |
| Pipeline coverage | Required jobs for the release tier | DAST job skipped, yet summary report shows green |
| Evidence qualification | Artifacts with sufficient provenance/scope/freshness | SAST result from an old commit |
| Post-release coverage | Canary signals and security events | Missing auth/audit telemetry for the new release |

### Distinguishing Events from Outcomes

- `job_succeeded`: the tool executed without error; **not yet** a security claim PASS.
- `scan_completed_with_findings`: the scanner operated and found issues; requires triage and rule decision.
- `job_skipped`: may have an approved N/A reason or represent a missing check; must record rationale.
- `job_failed_to_run`: evidence acquisition error, typically `INCONCLUSIVE` for the claim.
- `scanner_returned_zero_findings`: only means the tool identified no findings within its coverage; does not prove absolute safety.

If a mandatory security check suffers a data collection error or permission failure, **fail safely**: hold in HOLD/UNKNOWN and escalate. Allow bypass only with proper authority and corresponding controls, never automatically “fail open” during a CI provider outage.

## 18. Defining Hard Gates, Advisory Gates, and Manual Gates

Not every scanner finding must block a release immediately, but **non-negotiable conditions** must be stated explicitly.

| Gate Type | Meaning | Example |
|---|---|---|
| **Hard gate** | Without meeting this condition, promotion/deploy is blocked unless an alternative policy-sanctioned pathway applies | Unverifiable artifact identity; exposed production secret |
| **Risk-based gate** | Decision based on findings + severity + exposure + approvals | Contextual High dependency vulnerability |
| **Advisory gate** | Alerts and creates tracking tasks without auto-blocking | Low coding hygiene issue not impacting release path |
| **Manual verification gate** | Requires an authorized human to review evidence/business logic | Major auth redesign, privacy-sensitive data change |
| **Runtime admission gate** | Enforcement right before or at deployment to block invalid artifacts/configs | Image trust, workload privilege, namespace restrictions |
| **Post-deploy guardrail** | Uses canary signals/monitoring to pause or roll back | Error budget, auth failures, audit event loss |

**A hard gate is not “no way to recover the service”.** During a severe incident, an organization may have a conditional emergency pathway, but it must be a **separately authorized, audited, and bounded process**, not an indefinite scanner off-switch.

## 19. Control Conclusion vs. GO/NO GO Decision

A release gate has at least **three status layers**:

1. **Control check status:** `PASS`, `FAIL`, `INCONCLUSIVE`, `NOT_APPLICABLE`.
2. **Risk/exception disposition:** no exception, pending, active approved exception, or unacceptable risk.
3. **Release decision:** `GO`, `CONDITIONAL_GO`, `HOLD`, or `NO_GO` per authority.

| Control Result | Meaning | Handling |
|---|---|---|
| **PASS** | Qualified evidence within scope meets criteria | Can serve as input to GO |
| **FAIL** | Evidence shows a requirement was not met | Remediation, finding, risk decision; hard gate may BLOCK |
| **INCONCLUSIVE** | Missing evidence, wrong scope, job error, insufficient method | HOLD/collect additional evidence; do not auto-PASS |
| **NOT_APPLICABLE** | Substantiated basis that the control does not apply per policy and scope | Record rationale and approval when required |
| **Accepted exception** | Decision to accept a defined deviation within scope/time limits | Keep measured result as FAIL; track exception separately |

| Release Decision | When Appropriate | Mandatory Record |
|---|---|---|
| **GO** | All mandatory requirements met; evidence and approvals valid | Artifact digest, target, policy version, decision authority |
| **CONDITIONAL GO** | Permitted by policy with clear limits, missing controls are non-hard-stops, risk decision exists | Deployment scope, conditions, owner, expiry, monitoring, and rollback |
| **HOLD** | Insufficient evidence/approvals, job errors, or awaiting remediation | Missing claims, owner, deadline, and re-evaluation conditions |
| **NO GO** | Verified blocking failure or risk cannot be accepted under policy | Failed control, evidence, rejection reason, and next steps |

**CONDITIONAL GO is not a default bypass.** If policy requires blocking a release when artifact origin is unverified or an authorization leak is proven, you cannot mark it “conditional” to deploy as-is. A conditional release might apply, for example, only internally in an isolated environment with synthetic data and no production traffic, **if** that usage is within scope and permitted by policy.

## 20. Decision Rules with Overlapping Checks

Some gates use **AND** logic: all mandatory conditions must be satisfied together for GO. Alternatives using **OR** are valid only when policy explicitly states they are equivalent for the objective and scope.

\[
\text{GO}_{\text{standard}}
\Leftarrow
\text{TrustedArtifact}
\land
\text{RequiredControlsPass}
\land
\text{EvidenceQualified}
\land
\text{AuthorizedApproval}
\]

This is an **illustrative decision rule**, not a mathematical guarantee that the release has no vulnerabilities outside the checked scope.

### Logic That Must Not Ignore UNKNOWN

| Situation | Prudent Conclusion |
|---|---|
| All required checks PASS; scope/trust/approval valid | Can recommend GO |
| Verified hard-stop FAIL | NO GO or handle via emergency policy if permitted |
| No FAIL, but one required check is INCONCLUSIVE | HOLD, do not auto-PASS |
| One advisory FAIL, all hard gates PASS | Review risk policy, finding, and valid decision |
| Valid accepted exception for a non-hard deviation | Can COND_GO if all approved limits are met |
| Artifact digest changes after testing | Invalidate evidence dependent on the old artifact and re-evaluate |
| Change authority has not approved | HOLD even if security scanners PASS |
| Active compromise from the release candidate | IR/containment; do not use standard exception process to bypass |

**Pipeline speed optimization must stay within assurance boundaries.** Independent checks can run in parallel or digest-bound evidence can be cached, but conditions must never be dropped just because CI is slow.

## 21. False Positives, False Negatives, and Finding Triage

Scanners can report false positives; dismissing an erroneous finding is reasonable **when supported by evidence and proper review**. However, “false positive” must never become a free-pass label to ship.

A triage record should include:

- `finding_id`, tool/source, rule, and tool version.
- Affected component/file/function/API/asset and artifact digest.
- Detection evidence and reproduction/verification method.
- Conclusion: confirmed, false positive, not exploitable under verified conditions, mitigated, accepted, inconclusive.
- Scope and assumptions used when evaluating reachability/exposure.
- Authorized reviewer, rationale, timestamp, and links to raw evidence.
- Expiry or re-evaluation trigger when code/dependencies/configs change.

**False positive** differs from **risk accepted**. In a false positive, the measurement or rule does not apply to the specific case; in risk accepted, the deviation is real but the risk is accepted within permitted scope. Keep these two decision types separate.

### When a Scanner Fails or Loses Coverage

A “scan timed out” result does not prove there are no findings. If data is insufficient, the outcome is **INCONCLUSIVE**, requiring a rerun/scope restriction, policy-equivalent evidence, or HOLD. Allow an emergency route only with appropriate approval and risk-reduction measures; never set `continue-on-error` so that required jobs are treated as PASS.

## 22. Policy-as-Code: Expressing Verifiable Conditions

Policy-as-code helps re-evaluate the same rule set consistently across releases, but **policy text is also an asset that must be protected**: versioning, code review, restricted update permissions, tests, and audit trails.

### Example Rule Configuration (Pseudo YAML, Not Specific to Any CI Provider Syntax)

```yaml
policy:
  id: security-release-gate
  version: "3.1"
  owner: security-assurance
  applicable_to:
    environments: [production]
    release_tiers: [medium, high, critical]
  required:
    - id: REL-ART-08
      predicate: trusted_provenance_and_digest_match
      on_missing: HOLD
      on_fail: NO_GO
    - id: REL-SRC-01
      predicate: approved_source_and_reviews
      on_missing: HOLD
      on_fail: NO_GO
    - id: REL-SEC-05
      predicate: no_unresolved_real_secret_exposure
      on_missing: HOLD
      on_fail: NO_GO
    - id: REL-APP-04
      when: "change.affects_authorization == true"
      predicate: qualified_authorization_tests
      on_missing: HOLD
      on_fail: NO_GO
    - id: REL-IAC-06
      when: "change.affects_cloud_permissions == true"
      predicate: iac_and_effective_config_within_baseline
      on_missing: HOLD
      on_fail: NO_GO
  advisory:
    - id: REL-CODE-HYGIENE
      predicate: low_risk_quality_findings_are_triaged
      create_finding_when_failed: true
  exception:
    approval_system: authorized-risk-register
    require_scope_match: true
    require_nonexpired_decision: true
    allow_override_hard_stops: false
  audit:
    retain_policy_version: true
    retain_subject_digest: true
    retain_raw_evidence_refs: true
```

This is an **educational configuration**. To enforce it, you must write an evaluator that clearly defines `when` semantics, missing-field handling, data access permissions, evaluation order, and exception verification. A syntactically valid YAML string **does not guarantee** the engine executes the right logic.

### Tests for the Gate Evaluator

Create intentional test fixtures:

1. All required checks PASS → GO.
2. One hard-stop FAIL → NO GO, even if other checks PASS.
3. Required job fails with a read-permission error → HOLD.
4. Artifact digest mismatch → NO GO.
5. N/A declared when actual applicability is true → must not PASS.
6. Expired exception or different service/digest → must not be applied.
7. Advisory finding triaged with proper authority → decision per policy.
8. Policy repo modified without review → block application of invalid policy.
9. Pipeline drops one of the required jobs → HOLD and alert.
10. Post-deploy runtime runs a different digest than approved → security incident/rollback review per procedure.

## 23. Fail-Closed, Break-Glass, and Bypass Abuse

A security gate can be neutralized if an attacker or even the releaser can easily alter environment variables, skip a job, or click “rerun without checks”.

### Recommended Guardrails

| Bypass Vector | Preventive Control |
|---|---|
| Modifying policy in the same feature PR to lower thresholds | Protect policy repo, require independent review, and pin versions |
| Running another workflow without security jobs | Enforce allowed workflow identity at promotion/admission |
| Converting `skipped` status into success | Evaluator validates the mandatory checks list |
| Re-pushing a scanned tag to point to a different image | Verify immutable artifact digest at deploy time |
| Using long-lived admin CI tokens | Workload identity / short-lived scoped credentials where appropriate |
| Uploading forged test results | Trusted attestation origin and raw output/audit metadata |
| Allowing bug fixer to self-approve exceptions | Separation of duties and risk authority |
| Reusing an old release's exception for a new release | Match scope, requirement, digest, period, and expiry |
| Skipping post-deploy monitoring | Runtime health gates, drift checks, and alert routing |

**Fail-closed** means that when mandatory conditions are not proven, **promotion/deployment is not automatically allowed**. It does not mean “lock down all operations and cause downtime” during an environment incident: that is why a pre-designed **emergency release protocol** is required.

Break-glass mechanisms must restrict **who can activate, why, for how long, for which artifact and environment, and what compensating checks apply**, and undergo mandatory post-hoc audit. Never use untraceable shared accounts.

## 24. Security Gate Evaluation Record: Binding Decisions to a Specific Release

An auditable record must link **policy, artifact, evidence, findings, approver, and decision**. The hypothetical example below illustrates a release that is **not approved**, not “compliant”.

```yaml
gate_evaluation_id: SREG-20261128-001
policy_id: security-release-gate
policy_version: "3.1"
release:
  release_id: rel-20261128-001
  service_id: learning-api
  environment: production
  source_commit: "example-commit-revision-001"
  builder_workflow: secure-build-v5
  build_run_id: build-8742
  artifact_name: learning-api
  artifact_digest: "sha256:EXAMPLE_NOT_A_REAL_DIGEST"
  target_cluster_id: prod-cluster-a
  target_namespace: learning
assessment:
  started_at_utc: "2026-11-28T04:10:00Z"
  reviewed_at_utc: "2026-11-28T04:30:00Z"
  assessor: security-assurance
  population_source: approved-release-manifest
controls:
  - control_id: REL-SRC-01
    result: PASS
    evidence_ref: "secure-evidence/rel-001/review-record.json"
  - control_id: REL-ART-08
    result: PASS
    evidence_ref: "secure-evidence/rel-001/provenance-verification.json"
  - control_id: REL-APP-04
    result: FAIL
    observation: "Cross-tenant report access detected in negative test"
    evidence_ref: "secure-evidence/rel-001/authz-test-041.json"
    finding_id: FIND-REL-041
  - control_id: REL-OBS-07
    result: INCONCLUSIVE
    observation: "Audit event ingestion not verified for region-a"
    evidence_ref: "secure-evidence/rel-001/siem-collector-errors.json"
decision:
  status: NO_GO
  reason: "Verified authorization blocker; logging evidence also incomplete"
  decision_owner: release-change-authority
  approved_for_production: false
  exception_id: null
  next_action: "Fix authorization and restore telemetry, then reevaluate"
evidence_manifest:
  ref: "secure-evidence/rel-001/sha256-manifest.txt"
  evidence_access_classification: restricted
retest:
  required: true
  scheduled_by: release-owner
```

**The `REL-ART-08: PASS` field in the example is purely simulated data**; a dummy digest cannot be used to verify a real signature/trust chain. In production, the attestation verifier must validate valid origin and digest before recording PASS. The record is `NO_GO` because the negative test found a substantiated authorization bug; this cannot be cured by manually editing `decision.status`.

### Key Evidence to Retain

- Source commit, protected refs, and code review.
- Build run, workflow/tool versions, builder identity, and logs.
- Artifact digests, provenance/signature verification, and SBOM.
- Raw test/scan outputs, configuration, scope, test data, and triage decisions.
- Findings, exception IDs, approver, and rationale.
- Target environment, deployment transaction, and runtime identity.
- Post-deploy test/monitoring evidence and rollback records when present.
- Protected retention, access controls, and evidence manifest.

## 25. Pseudocode for a Release Gate Evaluator

```text
evaluate_release(candidate, policy):
    assert policy.version_is_approved
    assert candidate.scope_is_complete

    identity = verify_source_builder_artifact_target(candidate)

    if identity == MISMATCH or identity == UNTRUSTED:
        return NO_GO with artifact_trust_finding

    if identity == INCONCLUSIVE:
        return HOLD with provenance_evidence_gap

    applicable = resolve_required_controls(policy, candidate)
    results = collect_qualified_evidence(applicable, candidate)

    if results.has_verified_nonwaivable_hard_stop:
        return NO_GO with blocking_findings_and_other_unknowns

    if results.has_unqualified_required_evidence:
        return HOLD with required_evidence_gaps

    if results.has_verified_failures:
        exceptions = verify_scoped_nonexpired_authorized_exceptions(
            candidate,
            policy,
            results.failures
        )
        if not exceptions.cover_every_eligible_failure:
            return NO_GO with unresolved_blockers

        if not exceptions.conditions_verified:
            return HOLD with exception_condition_gaps

        if not policy.allows_conditional_release:
            return NO_GO with policy_reason

        if not verify_change_authority_and_deployment_constraints(candidate):
            return HOLD with approval_or_environment_gaps

        return CONDITIONAL_GO with deployment_limits_and_monitoring

    if not verify_change_authority_and_deployment_constraints(candidate):
        return HOLD with approval_or_environment_gaps

    return GO with release_digest_policy_and_evidence_manifest

on_deployment(candidate, decision):
    verify_decision_not_expired_or_invalidated
    verify_runtime_target_and_artifact_digest_match
    enforce_admission_and_change_constraints
    record_deployment_attestation_and_post_deploy_checks
```

The pseudocode illustrates the **decision gates**, not a standalone software implementation. An actual implementation must clearly define precedence when **both FAIL and INCONCLUSIVE occur**. A hard-stop FAIL must be reported as FAIL/NO GO even when other evidence is missing; do not hide the remaining evidence gaps. If collected results are incomplete but a verified blocker exists, return **NO GO with unknowns**, rather than only returning HOLD and inadvertently obscuring the serious cause.

A signed decision applies only to the **specific release candidate** and becomes invalid when scope, artifact, target, policy, or material facts change.

## 26. Quantitative Evaluation: Coverage Is Not Compliance

Suppose a High-tier release has **24 required control checks** under approved policy:

- 20 checks executed (collection coverage).
- 18 checks have evidence qualified for evaluation.
- Among the 18 qualified checks: 16 PASS, 2 FAIL.
- 2 checks produced output of insufficient quality; 4 checks did not run.

| Metric | Formula | Result |
|---|---:|---:|
| Check execution coverage | 20/24 | 83.33% |
| Qualified evidence coverage | 18/24 | 75% |
| PASS share in qualified set | 16/18 | 88.89% |
| Verified PASS share of all required checks | 16/24 | 66.67% |
| Known FAIL share of all required checks | 2/24 | 8.33% |
| Unknown/unqualified share | (2 + 4)/24 | 25% |

**Do not call 88.89% “88.89% secure release”.** The two FAIL checks may be hard stops, making the overall decision **NO GO**; the six checks lacking qualified evidence must continue to be tracked. The denominator is **24 applicable checks**, without excluding skipped or missing jobs.

These metrics measure **check evaluation results**, not the probability that the product has vulnerabilities. Checks vary greatly in importance and may depend on the same scanner; do not sum them into a security score without a rubric and hard gates.

## 27. Remediation and Exceptions Before Release

When a gate fails, the release team needs to know **what failed, what scope is affected, and how to prove it is fixed**.

### From Finding to Retest

```mermaid
flowchart TD
  A["Security check or review"] --> B{"Qualified result?"}
  B -->|"No"| C["Evidence gap + rerun"]
  B -->|"Yes, FAIL"| D["Finding with owner and scope"]
  B -->|"Yes, PASS"| E["Gate input valid"]
  D --> F["Risk triage + remediation plan"]
  F --> G["Change source/config/dependency"]
  G --> H["Rebuild immutable artifact"]
  H --> I["Rerun affected and required checks"]
  I --> J{"Retest PASS and new digest?"}
  J -->|"No"| F
  J -->|"Yes"| K["New gate evaluation"]
  C --> K
```

A fix change produces a **new artifact**; test results from an old artifact cannot be automatically carried over to the new artifact. Content-independent evidence may be reused with justification, but affected checks must be rerun.

### What Does a Valid Exception Require?

| Field | Condition |
|---|---|
| Exception ID and finding/control refs | Identifies the deviation |
| Release/service/environment scope | Specifies exactly what is permitted |
| Affected artifact/version/digest, if applicable | Does not apply automatically to all future builds |
| Risk rationale and compensating controls | Evidence of risk reduction, not mere promises |
| Authorized approver | No self-approval |
| Effective date, expiry, review trigger | Not open-ended |
| Remediation owner, deadline, retest plan | Path back to baseline |
| Monitoring/deployment limitations | Enforced conditions, detectable deviations |
| Non-waivable requirements check | Obligations prohibiting exceptions are respected |

**Risk acceptance does not turn a FAIL security control into PASS.** It is a **separate risk decision** that may affect the release decision if policy permits.

## 28. Emergency Release: Staying Safe in Urgent Fix Situations

An organization may need an emergency release to remediate an active exploit, outage, or actively targeted vulnerability. Running every lengthy test like a standard release can **prolong exposure**, yet bypassing all controls can introduce new defects into production.

### Pre-Defined Emergency Process

1. **Trigger:** confirmed incident or urgent risk, with incident/change ID.
2. **Minimal scope:** release includes only the necessary fix/restriction; avoid bundling new features.
3. **Non-skippable checks:** artifact trust, source identity, and minimum tests/rollback constraints per policy.
4. **Controlled deferred checks:** list rationale, conditions, risk owner, and post-release completion deadline.
5. **Approval:** incident commander/change authority and risk owner per policy.
6. **Containment:** feature flag, limited rollout, privilege reduction, traffic isolation, WAF rule when appropriate.
7. **Post-deploy verification:** security behavior, telemetry, and rollback/forward-fix readiness.
8. **Time-boxed follow-up:** complete deferred tests, postmortem, retest, and update evidence.

| Approach | Acceptable When | What Not to Do |
|---|---|---|
| Parallelize checks for speed | Coverage and security requirements are not reduced | Drop all scans out of fear of slowness |
| Scope-limit the fix | Patch is clearly testable with narrow scope | Bundle large unrelated changes |
| Policy-based emergency approval | Proper authority and audit record exist | Use an unlogged shared admin token |
| Conditional rollout | Actually limits risk and includes monitoring | Route 100% traffic immediately without checks |
| Post-release deferred tests | Owner, deadline, escalation, and FAIL handling exist | Forget about the skipped tests |

**Do not self-label a release “emergency” to evade the release gate.** It requires a valid event and authority, tracking of usage frequency, and independent post-hoc review. How an emergency path operates when the CI provider is down must be designed, tested, and protected in advance.

## 29. Multi-Service Releases and Database Changes

A release may span **APIs**, **frontends**, **data schemas**, **async workers**, **message contracts**, **config/feature flags**, and **cloud IAM**. Testing each artifact in isolation can still miss system-wide failures.

### Scenarios Requiring Cross-Service Assurance

- A new producer emits events with a schema incompatible with consumers.
- A new API needs broader roles, but the service account or tenant policy is not updated properly.
- A migration drops a column before the old application version stops reading it.
- Async jobs with changed retry/idempotency logic cause duplicate data writes.
- Data uses a new encryption key, but the DR site lacks decryption permissions.
- A feature flag is enabled post-deploy, exposing untested code paths.
- Application rollback restores code, but cannot safely reverse the database migration.

**Expand–contract migration** is often useful: expand the schema compatibly, deploy consumers/producers, migrate data with reconciliation, and remove old parts when conditions are met. This is a **technical pattern**, not a guarantee that every migration is rollback-safe.

### Release Manifest Should Include a Dependency Graph

| Component | Identity to Version | Specific Gate |
|---|---|---|
| API service | Image digest + runtime config | Authn/authz and API schema regression |
| DB migration | Migration bundle/checksum + schema version | Dry run, integrity invariant, backup readiness |
| Queue consumer | Image digest + consumer-group config | Replay/idempotency and event contract |
| Cloud IAM | IaC revision + effective bindings | Least privilege, negative access tests |
| Feature flag | Flag revision + audience/tenant | Auth/data paths when flag enabled |
| Observability | Rule/collector version | End-to-end event and alert testing |

In a **release train**, the gate must evaluate **cross-version compatibility**, without assuming all services deploy simultaneously.

## 30. Progressive Delivery, Canary, and Security Guardrails

Blue/green, canary, and phased rollouts reduce blast radius, but **canary cannot be used as an excuse to ignore a verified data exposure**. If a release has a confirmed cross-tenant authorization bug, exposing 1% of users is still an impermissible risk.

When a release qualifies for controlled deployment, define:

- Permitted canary cohort: region, tenant, internal accounts, or non-sensitive traffic.
- **Risk metrics:** auth failures, permission denials, unusual export volume, privileged changes, data integrity anomalies.
- **Service metrics:** error rate, latency, saturation, availability, and message backlog.
- **Evidence health:** audit source events, collector lag, alert delivery, trace continuity.
- Stop/rollback thresholds approved **before deployment**.
- Where **pause/rollback** authority sits, on-call readiness, and escalation lines.
- Observation duration suited to risk/cadence; do not assume a few minutes are always enough.
- Feature flags, config rollbacks, and data/schema changes managed separately.

### Example Canary Conditions

| Signal | Observation Condition | If Not Met |
|---|---|---|
| API authorization negative test | Cross-tenant access denied | Stop promotion; preserve evidence |
| Audit event flow | Security events reach SIEM within approved threshold | HOLD expansion and restore telemetry |
| Error/latency | Within SLO/guardrail limits | Pause or roll back per runbook |
| Data reconciliation | No discrepancies exceeding approved threshold | Stop writes/migration per safe plan |
| Artifact identity | Runtime digest matches gate-approved subject | Investigate unauthorized/mismatched deployment |

Canary only observes **fully instrumented signals**. “No alerts” does not prove “no incidents” if detectors lack coverage or collectors fail.

## 31. Rollback Readiness and the Limits of Rollback

Quality release assurance must answer **when and how to stop and mitigate impact**.

| Change | What Rollback Can Do | Additional Risks to Evaluate |
|---|---|---|
| Container image | Revert to a known digest | DB schema, messages, feature flags already changed |
| Frontend/static assets | Restore old UI version | Cached clients or incompatible API versions |
| Config/IAM | Restore previous policy per approval | Old policy may reopen a flaw; audit and session state |
| Database schema | Can revert some compatible changes | Data loss, irreversible migrations, long-running jobs |
| Encryption key | Adjust key usage per recovery plan | Key deletion/revocation can make decryption impossible |
| External API/vendor | Switch routing/fallback | Data/contract dependencies and rate limits |
| Feature flag | Disable new code path | Side effects already written to data are not auto-reversed |

**Rollback is an impact-reduction strategy**, not always data reversibility. Sometimes **forward fix** or controlled restore is safer. Every option must consider consistency, RPO/RTO, and the security risks of the **rollback version**.

### What Should the Gate Require?

A rollback owner, approved command/runbook, trusted prior artifact, feature/config compatibility, data checkpoints, monitoring, stop conditions, and rehearsal proportionate to risk. The gate must not declare “rollback ready” simply because the orchestration tool has a “rollback” button.

## 32. Post-Release: What to Verify and When?

Pre-deploy gates may rely on staging or intended configs. **Post-release checks** confirm that security objectives still hold **in the deployed environment**.

Questions:

1. Do the runtime digest and config match the evaluated release?
2. Are identity/role grants, routes, ingress, network policies, and tenant settings accurate?
3. Do permitted security regression/negative tests pass in production or a representative environment?
4. Do audit/security logs receive all event sources without drops/parse errors exceeding thresholds?
5. Are alerts, on-call/escalation, and incident playbooks ready?
6. Are data migrations/transactions consistent; are error patterns spiking abnormally?
7. Does canary/cutover satisfy criteria for traffic expansion?
8. Are there new secrets/tokens or temporary privileges not yet revoked?
9. Have new findings emerged or have exceptions become invalid due to scope changes?
10. Does the security assurance case, risk record, or change record need to be closed/reopened?

A release can be **GO pre-deploy yet FAIL post-deploy**. This is not a contradiction: new evidence shows actual state differs from assumptions. When this happens, execute containment, rollback/forward-fix, incident response if needed, and update records.

### Continuous Assurance

After deployment, maintain drift detection, vulnerability advisories, runtime security events, access reviews, dependency updates, and log health. A security release gate is **a checkpoint** in a continuous assurance loop, not the end point.

## 33. Common Mistakes in Gate Design and Operation

| Anti-Pattern | Consequence | Remediation |
|---|---|---|
| **CI green = secure** | Confuses job success with control assurance | Control-specific assertions + evidence |
| **SAST only** | Misses data flows, runtime config, dependencies, identities | Risk-based multi-layer gates |
| **Checking image tag only** | Artifact can change after scan | Digest-bound evidence + runtime check |
| **SBOM file exists = PASS** | Ignores coverage, vulnerabilities, provenance | Validate subject, contents, and use in triage |
| **Scan output from old commit** | Evidence bound to wrong subject | Source/digest/run binding |
| **Scanner unavailable = 0 findings** | Fail-open and loss of assurance | INCONCLUSIVE/HOLD + monitoring |
| **Clearing High findings as false positive** | Findings are hidden | Triage with reviewer and evidence |
| **Bulk N/A marking** | Applicable checks missing | Applicability determination and audit |
| **Changing thresholds right before deploy** | Policy watered down to pass | Protected policy version + separate review |
| **Owner self-approves all exceptions** | Loss of authority and independence | Risk authority + time-bound decisions |
| **Allowing conditional release for hard-stop FAIL** | Introduces impermissible risk to production | Non-waivable conditions/hard gates |
| **Ignoring environment/tenant** | Staging PASS mistaken for prod PASS | Environment-scoped verification |
| **Deploying a different rebuilt artifact** | Gate no longer relevant | Immutable digest promotion/admission |
| **Skipping schema/data migration checks** | Code rollback fails to restore data | Compatibility/migration assurance |
| **Untested rollback** | Prolonged outage or integrity loss | Recovery plan and rehearsal |
| **Allowing canary with known authz leak** | Data leak even at small rollout | Block verified privacy/authorization blockers |
| **No post-deploy security telemetry** | Regressions go unseen | Post-deploy monitoring gates |
| **Storing only total PASS count** | Loses scope, evidence, and unknowns | Provenance/coverage/decisions |
| **Unreviewed emergency releases** | Exceptions become the standard release path | Time-boxed tests, review, and trend monitoring |
| **Closing finding upon PR merge** | Unknown if production is fixed | Rebuild, retest, verified closure |

## 34. Case Study: API Release Reports “All Green” Yet Cannot GO

**Hypothetical scenario:** an online learning platform is releasing an exam-results export API. The release candidate includes new code, a database migration, updated service-account permissions, and an image digest. The CI pipeline reports build and unit tests PASS.

### Collected Evidence

| Check Objective | Available Evidence | Evaluation |
|---|---|---|
| Protected source review | PR approval matching scope and commit | `PASS` for source governance |
| Build/artifact provenance | Subject digest, trusted builder identity, qualified verification record | `PASS` for artifact gate |
| SCA/SBOM | Full-scope scan; no unresolved blockers per policy | `PASS` within scope |
| Export API authorization | Negative test: tenant A user reads tenant B report | **FAIL** – confirmed cross-tenant access |
| IAM permissions | Service account granted broader object-store read permissions than needed | **FAIL** if exceeding approved baseline |
| Audit log export | CI job terminated due to missing SIEM query permissions | **INCONCLUSIVE**, not PASS |
| DB migration | Staging dry run exists; reconciliation against fully simulated production dataset not verified | **INCONCLUSIVE** for full-scope check |
| Rollback plan | Application plan exists; schema incompatibility unresolved | **Gap** requiring remediation |

### Gate Decision

One cannot argue “3/8 checks passed, the rest can be monitored later” to grant GO. **Cross-tenant data exposure** is verified and constitutes a baseline hard-stop in this hypothetical scenario: **NO GO**. Other gaps remain open with finding owners, actions, and retests.

### Remediation Plan

1. Record the authorization finding with request/subject/test IDs and synthetic-data evidence; do not store real PII.
2. Fix object-level/tenant authorization across all access paths; create negative tests for cross-tenant and same-tenant unauthorized users.
3. Restrict service-account permissions, reconcile effective role bindings, and verify no unnecessary wildcard grants remain.
4. Restore the IAM/SIEM evidence collector; test source-to-destination audit events and alert routes.
5. Complete migration reconciliation and a rollback/forward-fix plan for schema changes.
6. Build a new artifact with a new digest and collect corresponding provenance/SBOM/tests.
7. Re-evaluate all required controls against the approved policy version and obtain change authority approval.
8. After a valid GO, execute post-deploy verification, canary guardrails, and regression monitoring.

**Do not close a finding via a “fixed” email or PR merge.** Only after a scope-matched new artifact and retest provide evidence proving cross-tenant access is denied can the control status be revisited.

## 35. Exercise: Designing a Release Gate for a Learning Platform

An enterprise is preparing to deploy a new version of its online learning system comprising:

- **Web/API:** adds assignment uploads, report exports, and teacher/student permissions.
- **IAM:** updates role mappings and token scopes.
- **Database:** migrates from schema v1 to v2 to store grade history.
- **Cloud:** adds a storage bucket and queue worker.
- **CI/CD:** pipeline builds container, publishes to registry, and deploys via canary.
- **Third party:** uses an email delivery service and audit export management.

The release requires protecting learner data, preventing cross-tenant access, auditing administrative actions, providing rollback/recovery per business requirements, and ensuring artifact provenance.

### Tasks

1. Compile a **release inventory** with commits, artifact digests, migration/config versions, service/dependency scope, owners, and target environment.
2. Classify the release tier by risk and explain why adding data export and IAM roles increases assurance requirements.
3. Write at least **10 control assertions** with requirement IDs, needed evidence, and acceptance criteria; designate hard/advisory/manual gates.
4. Design **source/build/artifact/promotion/deploy/post-deploy** checkpoints and indicate which checks can be reused by digest.
5. Propose unit/integration/API negative tests for **object-level authorization** and tenant isolation.
6. Create checks for **SCA/SBOM, secret leaks, IaC exposure, effective IAM, artifact provenance, and source-to-SIEM audit events**.
7. Write a policy for `PASS/FAIL/INCONCLUSIVE/NOT_APPLICABLE` and decisions `GO/HOLD/NO_GO/CONDITIONAL_GO` with hard stops.
8. Produce a sample YAML release evidence manifest containing run, digest, policy version, raw refs, findings, owner, and approver.
9. Design a hypothetical exception record for a non-hard finding, specifying scope limits, expiry, and tested compensating controls.
10. Propose an emergency release path for patching an actively exploited vulnerability without dropping artifact trust and post-release checks.
11. Write an **expand–contract migration** plan, rollback/forward-fix, backup and restore readiness, and data consistency checks.
12. Design a canary rollout with **pause/stop** conditions, security telemetry, monitor ownership, and post-release verification.
13. Calculate coverage, known FAIL, and unknowns from a table of 24 checks; explain why you cannot infer a “security percentage” from pass rate.
14. Describe when a gate result must be **invalidated** due to rebuild, artifact change, target account change, release policy change, or incident detection.

### Self-Assessment Questions

- Why is “build succeeded” insufficient for a security GO decision?
- What are the differences among **artifact digest**, **verified signature**, **provenance**, and **SBOM**?
- Why does a policy scan on an old commit not support an artifact from a new commit?
- Does “0 vulnerabilities found” prove there are no vulnerabilities?
- When is an N/A control acceptable, and who is accountable?
- Why must a gate not auto-PASS when a scanner times out?
- Can a valid exception change a measured `FAIL` to `PASS`?
- Why is reducing canary traffic to 1% inappropriate when a data exposure is already known?
- Which database changes render code rollback insufficient?
- When is an emergency pathway needed and what evidence remains mandatory?
- Why must the runtime digest be verified after deployment?
- Can GO before release and FAIL during post-deploy monitoring both be valid?
- Why must coverage metrics and risk/severity metrics be reported separately?
- When is a security release gate considered continuously operational?

## 36. Handover Checklist for a Trustworthy Security Release Gate

Before a release is promoted or goes live, the assessor should verify:

- **Release identity:** clear source revision, build workflow/run, artifact digest, dependencies, configs, and deployment target.
- **Applicability:** approved risk, service criticality, environment, data, and baseline/policy version.
- **Source governance:** reviews, protected refs, threat-model delta, and pipeline change controls.
- **Trusted build:** builder/runner identity, least-privilege credentials, artifact provenance, and supply-chain checks.
- **Test evidence:** risk-based SAST/SCA/secrets/DAST/API negative tests matching scope/digest without masking skipped jobs.
- **Infrastructure controls:** IaC, effective network/IAM/KMS policies, tenant config, and deployment admission.
- **Data/availability:** migration, schema compatibility, data integrity, backup/restore, and rollback/forward-fix readiness.
- **Evidence quality:** source, timestamp, scope, population, method, completeness, integrity, reviewer, and limitations.
- **Gating logic:** hard stops, advisory findings, unknowns, and N/A handled transparently without inflating PASS rates.
- **Owner/authority:** release owner, control owner, finding owner, risk decision, and change authority clearly separated.
- **Exceptions:** valid under obligations, bounded, time-limited, with compensating tests and without turning `FAIL` into `PASS`.
- **Deployment protection:** exact digest, exact environment, target policy, change constraints, and no unauthorized bypass paths.
- **Progressive delivery:** canary scope/stop conditions, service and security metrics, on-call, and rollback authority.
- **Post-release assurance:** runtime verification, audit/alert health, incident handling, finding/retest, and drift monitoring.
- **Auditability:** gate evaluation record, raw evidence refs, decision rationale, approvals, and post-release status stored securely.

**A security release gate is an evidence-backed decision, not a checkbox sheet to push software into production.** A valuable gate traces **security requirement → control → check → release-bound evidence → finding/exception → authorized decision → actual deployment → monitoring and remediation**. When this chain is maintained across development, build, promotion, and operations, the organization has a trustworthy basis to release rapidly without sacrificing the transparency of security assurance.
