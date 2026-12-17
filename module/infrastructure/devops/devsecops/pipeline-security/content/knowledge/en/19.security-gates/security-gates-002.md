# Building Policies by Change Type and Impact Level

Not every change in a pipeline creates the same level of risk. Fixing a typo in documentation, updating an application library, modifying a workflow with registry write permissions, and editing the signing system's trust policy all require review, yet the depth of verification and approval must differ. Applying the same set of security gates to every change can slow down development teams with irrelevant checks, while changes capable of expanding privileges or crossing trust boundaries may not be examined deeply enough.

In the **Security Gates** section of module `DEVSECOPS_PIPELINE_SECURITY`, this lesson focuses on **building policies by change type and impact level**. The goal is to accurately classify what changed, assess blast radius, and enforce the corresponding gates. Decisions must rely on evidence tied to the exact commit and artifact, with clear blocking thresholds, accountable owners, and an auditable exception process.

## 1. Why Must Security Gates Be Change-Aware?

A single pull request can touch multiple areas of a system:

- Application code can introduce vulnerabilities into the product.
- Workflow files can alter token permissions, secrets, runners, triggers, or publish conditions.
- Dependencies and lockfiles can pull third-party code into the build.
- Dockerfiles and build scripts can change the toolchain, base image, or executed commands.
- Runner configuration can expand network access, host privileges, or workspace reuse.
- Secrets, OIDC trust, and signing policies can alter which identities may access resources.
- Artifact/registry policies can permit overwriting, deleting, or downloading packages.
- IaC and deployment manifests can modify infrastructure, cloud permissions, or production environments.

These changes affect different assets and trust boundaries. For instance, updating an image-processing library may require SCA, tests, and reachability evaluation. Modifying a workflow to grant `id-token: write` can allow a job to mint an OIDC token, requiring a security owner review, trust policy verification, and inspection of where the token is used. Modifying a signing policy requires verifying both the key administrator and signer identity; standard application tests are not enough.

An effective gate must answer three questions:

1. **What type of change is this?** Determined from diffs, dependency graphs, workflow metadata, and impacted resources.
2. **If exploited or misconfigured, what is the impact?** Assess privileges, access scope, data, environments, and blast radius.
3. **What evidence is sufficient for acceptance?** Select the corresponding reviews, tests, scans, policy checks, provenance, approvals, or runtime checks.

## 2. Classifying Changes by Control Domain

A shared taxonomy should be maintained across repositories and the CI/CD platform. A single change may span multiple categories; apply the union of required gates and adopt the highest risk level.

| Change type | Examples | Primary risk | Appropriate evidence/gates |
|---|---|---|---|
| Documentation and metadata | README, guides, comments that do not affect builds | Low if not consumed by workflows | Lint, link check, standard review |
| Application code | Source, tests, APIs, business logic | Application vulnerabilities, corrupted data | SAST, unit/integration tests, secret scan, SCA, DAST as applicable |
| Dependency | Manifests, lockfiles, package sources | Compromised dependencies, CVEs, licenses, dependency confusion | SCA, lockfile/integrity, package provenance, license policy |
| Workflow/automation | Workflow YAML, reusable workflows, action references, triggers | Token/secret exposure, workflow injection, unintended write permissions | Workflow lint, permission diff, action pinning, CODEOWNERS and security review |
| Build system/toolchain | Dockerfiles, compilers, scripts, build args | Tampered builds, mutable inputs, untrusted artifacts | Pinning/digests, build isolation, SBOM, provenance, and reproducibility checks |
| Runner/platform | Runner images, runner groups, network, cache | Lateral movement, credential persistence, host compromise | Image/config scan, runner access review, isolation and lifecycle checks |
| Identity/secrets/signing | OIDC trust, IAM roles, secret mappings, KMS policies | Identity expansion, secret leakage, unauthorized signing | IAM policy analysis, dual review, trust tests, audit and rotation plans |
| Artifact/registry | Publish workflows, retention, immutable tags, ACLs | Artifact overwriting, package exposure, supply-chain compromise | Digest/provenance verification, registry policy, permission tests |
| Infrastructure/deploy | IaC, Kubernetes, production environments | Privilege escalation, exposure, downtime, data loss | IaC scan, policy-as-code, plan review, approvals, and deployment verification |

The taxonomy should be managed as policy code. Path definitions are only a first signal: new files, renamed files, generated files, reusable workflows, or indirectly referenced dependencies may not match a simple glob. If the classifier cannot determine the change type, escalate to a higher-protection review until reliable classification is established.

## 3. Assessing Impact Instead of Merely Counting Files

The number of changed files does not reflect risk. A single-line edit in a trust policy can grant signing permissions to hundreds of repositories; a large edit in documentation may have no runtime effect.

Evaluate each change across these dimensions:

- **Impacted assets:** source, data, signing keys, registries, cloud accounts, runners, or production services.
- **Privileges:** does the change add read/write permissions, impersonation, OIDC, admin, deploy, or secret access?
- **Trust boundaries:** does it allow fork code, dependencies, actions, or external artifacts to enter high-privilege jobs?
- **Blast radius:** one package, one repository, one organization, multiple tenants, or all of production?
- **Accessibility:** public endpoints, automated triggers, internal users, or only controlled operators?
- **Data sensitivity:** public, internal, PII, credentials, or production data?
- **Exploitability and exposure:** are there known advisories, active exploits, reachable call paths, or dangerous default configurations?
- **Recoverability:** can it be rolled back quickly, credentials revoked, artifacts restored, or does it require hard-to-reverse manual intervention?
- **Evidence quality:** did tests and scans run on the exact commit/artifact, with complete provenance and logs?

A scoring scale can assist classification, but never let score summation mask critical conditions. For example, a change expanding signing permissions or allowing fork workflows to access secrets must automatically elevate the gate level even if the total score is low.

Reference tiers:

| Level | Characteristics | Handling |
|---|---|---|
| L0 – Low | No changes to executable paths, permissions, dependencies, or sensitive data | Format checks and routine review |
| L1 – Standard | Application changes within known scope, no pipeline privilege expansion | Standard tests and scans; code owner review |
| L2 – Enhanced | Significant changes to dependencies, workflows, build inputs, runners, or IaC | Specialized gates, security/platform owners, and provenance evidence |
| L3 – High Privilege | Changes to secrets, OIDC trust, signing keys/policies, publish permissions, runner admin, or production access | Independent review/dual approval, policy tests, protected environments, and mandatory audit |

Level names are conventions. Organizations must clearly define criteria, authorized reviewers, and mandatory gates per tier. If a change spans multiple tiers, select the highest one.

## 4. Mapping Change Types to Security Gates

A gate matrix helps reviewers know what must run and be inspected. Example:

| Change type | Mandatory gates | Enhanced gates for high impact |
|---|---|---|
| Application code | Unit/integration tests, SAST, secret scan, SCA | DAST, fuzzing, threat review, authorization testing |
| Dependency | Lockfile check, SCA, license scan, integrity verification | Publisher/provenance verification, reachability, SBOM diff, and approval |
| Workflow/action | YAML/schema lint, token permissions, action SHA pinning, trigger review | Security CODEOWNERS, workflow simulation, OIDC/secret flow review |
| Build/image/toolchain | Tool/image digest pinning, image scan, SBOM, provenance | Reproducible builds, isolated builders, independent attestation verification |
| Runner/platform | Baseline hardening, image scan, access/network review | Ephemeral runner tests, admin approval, isolation validation |
| Identity/signing | IAM/trust policy validation, secret scan, audit config | Dual control, key policy review, negative tests, and rotation/revocation plan |
| Artifact/registry | Digest check, provenance verification, ACL/immutability check | Publish dry-run, consumer verification, digest-bound approval |
| IaC/deploy | IaC policy scan, plan review, config validation | Change advisory/owner approval, staging verification, rollback test |

Not every gate needs to run on every pull request. Some scans can run early for fast feedback; some checks only have sufficient data after building; release gates must verify the exact packaged artifact. What matters is that policy allows advancing only when mandatory evidence exists and is valid.

## 5. Defining Meaningful Blocking Thresholds

A policy must describe pass/fail criteria explicitly. "No critical vulnerabilities" is insufficient without defining severity sources, exploitability, scope, and exceptions.

Signals that typically need to be combined:

- **Severity:** finding severity per scanner standard or internal taxonomy.
- **Exploitability:** are there public/actively exploited exploits, easily exploitable configurations, or real call paths?
- **Reachability:** is the vulnerable dependency on a deployed code path or an uninvoked component?
- **Exposure:** is the component reachable from the Internet, other tenants, or only a restricted network?
- **Privilege:** can the finding lead to reading secrets, writing artifacts, impersonating workloads, or accessing production?
- **Data impact:** what data can be read/modified/deleted and how sensitive is it?
- **Fix availability:** is there a verified patch, mitigation, or alternative version?
- **Evidence confidence:** does the scanner have enough context, are there confirmed false positives, or are results indeterminate?

Reference rules:

- Block immediately if a real secret is detected in source/artifacts or a token is written to logs.
- Block if a workflow grants write/publish/deploy permissions to an unapproved job.
- Block if an action/reusable workflow fails pinning policy or its source is not on the allowlist.
- Block release if provenance, signature, or digest cannot be verified.
- Block production if the deployed artifact differs from the approved digest.
- Block or require urgent remediation for vulnerabilities with active exploits and paths reaching exposed components.
- For high-severity but unreachable findings, require evidence and a time-bound decision rather than auto-ignoring.

Never use a single CVSS score as the final decision. CVSS describes part of the technical severity; environment, exploitability, exposure, privileges, and data determine operational risk.

## 6. Applying Gates Across Pipeline Stages

Policies should divide checks by stage to give early feedback and avoid stale results.

### When opening or updating a pull request

Run fast checks: format/lint, secret scan, basic SAST, SCA diff, workflow lint, and change classification. Surface findings tied to files/commits so authors can fix them early. Mandatory gates must report explicit status; do not allow skipped checks to be treated as passes.

### Before merging

Run full tests for the impacted area, owner reviews, policy-as-code, and enhanced gates. For workflows, IAM, signing, or publish policies, require reviewers with corresponding expertise. Re-check the final diff after any update/merge because the base branch may have changed.

### Post-build, pre-publish

Verify source commit, builder identity, dependencies/toolchain, SBOM, scan results, and provenance. Compute the final artifact digest; all findings and approvals must bind to this digest. Never use scan results from a source commit to automatically accept a different artifact.

### Pre-deploy

Verify signature/provenance, digest, environment, approval, and runtime policy. For production, specify who may approve, rollback criteria, health checks, and how to prove the workload runs the exact digest.

A passing result in an earlier stage does not replace a later gate if the artifact, permissions, or environment changed.

## 7. Building Policy-as-Code and Versioning Rules

Policy-as-code makes decisions repeatable, reviewable, and auditable. A policy should include:

- Schema version and policy version.
- Change-type taxonomy.
- Classification rules and escalation conditions.
- Mandatory gates per level/type.
- Pass/fail thresholds and data sources.
- Handling for missing, stale, or scanner-error results.
- Exception rules, owners, and expiration.
- Audit metadata and decision rationale.

Illustrative policy example:

```yaml
policyVersion: "1"
defaultRisk: L2
unknownChangeRisk: L3

changeTypes:
  application:
    paths:
      - "src/**"
      - "tests/**"
    risk: L1
    requiredGates:
      - unit-tests
      - sast
      - secret-scan
      - dependency-scan

  dependency:
    paths:
      - "package.json"
      - "package-lock.json"
      - "requirements*.txt"
      - "go.mod"
      - "go.sum"
    risk: L2
    requiredGates:
      - lockfile-integrity
      - sca
      - license-policy
      - sbom-diff

  workflow:
    paths:
      - ".github/workflows/**"
      - ".github/actions/**"
    risk: L2
    requiredGates:
      - workflow-lint
      - token-permission-review
      - action-sha-pin
      - security-owner-review

  identity:
    paths:
      - "infra/iam/**"
      - "security/oidc/**"
      - "security/signing/**"
    risk: L3
    requiredGates:
      - iam-policy-test
      - trust-policy-review
      - dual-approval
      - audit-config-check

blockingConditions:
  - secret-detected
  - provenance-invalid
  - artifact-digest-mismatch
  - unapproved-publish-permission
  - required-review-missing
```

This is an illustrative structure showing how policies can be expressed. Real engines must support globs, file renames, generated files, multiple manifest types, and cross-repository changes. Never use this path list as the sole classifier. Combine diff content, workflow permissions, dependency graphs, and resource metadata. If a file belongs to both workflow and identity, apply all gates and level L3.

All policy changes require review like security code: CODEOWNERS, rule tests, version control, and auditing. Do not allow a pull request modifying policy to lower its own risk level or remove gates applied to itself. The policy engine and trust bundle should be fetched from a protected revision.

## 8. GitHub Actions Example: Enforcing Checks and Reviews by Change Type

The following example shows how to organize required checks and restrict permissions. Action SHAs are placeholders that must be replaced with verified commits. `ORG/policy-evaluate` is an illustrative internal tool that must be pinned and reviewed separately.

```yaml
name: change-security-gates

on:
  pull_request:

permissions:
  contents: read
  pull-requests: read

jobs:
  classify-and-scan:
    runs-on: ubuntu-24.04
    permissions:
      contents: read
      pull-requests: read
    steps:
      - uses: actions/checkout@<40_HEX_COMMIT_SHA>
        with:
          persist-credentials: false
          fetch-depth: 0

      - name: Classify change and evaluate policy
        uses: ORG/policy-evaluate@<40_HEX_COMMIT_SHA>
        with:
          base-ref: ${{ github.event.pull_request.base.sha }}
          head-ref: ${{ github.event.pull_request.head.sha }}
          policy-ref: protected-policy-revision

      - name: Run required checks
        run: ./ci/run-required-gates.sh
```

Items to complete before use:

1. Replace placeholder actions with full reviewed SHAs; `ORG/policy-evaluate` must be a protected tool and must not load policy from PR contents.
2. This example only illustrates pull request gates. If adding `merge_group`, the classifier must read the correct base/head from the merge queue payload; if adding a publish trigger, use a separate workflow/job with artifact binding and release policy.
3. Do not grant PR workflows `packages: write`, publish secrets, or `id-token: write`. Separate publish jobs must verify repository/ref/event, digest/provenance, and approvals before using credentials.
4. Required status checks must be configured in branch protection/rulesets. Specify stable workflow/job check identifiers and avoid letting optional checks be skipped.
5. If adding `merge_group`, the classifier must extract the merge queue's exact base/head; do not assume the payload matches `pull_request`.
6. When policy or workflow files change, require CODEOWNERS/independent reviewers and ensure the policy revision is protected.
7. Pre-publish gates must verify the specific artifact digest/provenance; passing PR checks do not prove the published package is the same artifact.

This example shows the structural skeleton and does not replace branch protection, environment protection, artifact verification, and an actual policy engine.

## 9. Handling Hard-to-Classify Files and Indirect Dependencies

Path-based classification can miss risks. Cases requiring special handling:

- Renamed or moved files may leave a protected glob even while retaining high privileges.
- Workflows calling reusable workflows from another repository; local diffs do not show changes in the called source.
- Actions referencing mutable tags can change behavior even when the workflow file is unchanged.
- Lockfiles change indirectly due to manifest edits or package registry updates.
- Dockerfiles use mutable image tags or download scripts from unpinned URLs.
- IaC modules point to remote sources whose revision can change.
- Generated files are created by tools and may contain security configurations.
- Shared schema/policy edits affect multiple repositories even when only one file changes.

Analyze the dependency graph and external references. Pin actions, modules, images, and tools by revision/digest. When an external component changes, bring that change into review as a new input. If the classifier cannot resolve dependencies or determine affected privileges, elevate the risk level and require owner inspection.

## 10. Managing Exceptions Without Undermining Gates

Not every finding can be fixed immediately. Exceptions require a bounded process:

- Record finding ID, rule, artifact/source commit, and affected environment.
- Identify the accountable owner, justification, and impact of acceptance.
- Specify compensating controls, such as limiting exposure, disabling features, applying network policies, or reducing privileges.
- Set an expiration date and review criteria.
- Require approval from an authorized party per risk tier.
- Automatically block when the exception expires or scope no longer matches.
- Retain audit records and link to a ticket/remediation plan.

Never use wildcards like "ignore all findings in package X" when only one version or call path was evaluated. Exceptions must bind to specific fingerprints/versions/paths/digests. Do not allow PR authors to self-approve exceptions for their own changes when the risk tier requires an independent reviewer.

Conditions that should not be waived arbitrarily include exposed real secrets, digest mismatches, untrusted signer identities, artifacts missing required provenance, or publish/deploy permissions exceeding policy. For urgent handling, use break-glass with an approver, short expiration, and full auditing.

## 11. Measuring Policy Quality and Reducing False Positives

Good policies both block risk and deliver actionable feedback. Track:

- Rate of accurately classified changes and count falling into `unknown`.
- Gate failures by change type and cause.
- Time from detection to remediation.
- False positive and exception rates per rule.
- Overdue or recurring exceptions.
- Counts of skipped, unexecuted, or evidence-missing gates.
- Percentage of artifacts with verified provenance, SBOM, and digest.
- High-privilege changes with dual review.
- Release incidents caused by policy misses or misconfigurations.

Do not optimize by increasing pass rates or lowering severities across the board. If a gate generates too many false positives, improve rules, context, fingerprinted suppressions, and scanner quality. Every threshold adjustment must be reviewed and documented.

## 12. Application Scenarios

**Scenario A – Updating an application library:** version changed in the lockfile. The classifier assigns dependency L2; runs integrity, SCA, license, and SBOM diff. If the dependency has a critical CVE that is unreachable, require reachability evidence and a time-bound owner decision. If an active exploit exists and the code path is exposed, block or require urgent remediation.

**Scenario B – Modifying a publish workflow:** adding `packages: write` to a test job. This is a workflow/permission change with high privilege impact. Block merge until security/platform owners confirm the job actually needs the permission, permissions exist only in the publish job, artifacts are verified, and branch/environment protections are active.

**Scenario C – Editing a signing trust policy:** opening the OIDC subject to any branch. Classified as L3; requires dual approval, positive/negative policy tests, restriction by repository/workflow/ref/environment, and audit inspection. Never accept wildcards simply because current workflows pass.

**Scenario D – Editing documentation:** changing a README not consumed by builds or workflows. Run lint/link checks and routine review. If the documentation file is used as input to a generator or pipeline, reclassify according to actual impact.

These examples show that file type is a signal; actual privileges and execution paths determine impact level.

## 13. Checklist for Building Change-Based Policies

- **Taxonomy:** Are application, dependency, workflow, build, runner, identity, artifact, and deploy classified?
- **Diff coverage:** Are renames, generated files, transitive dependencies, and remote references detected?
- **Impact:** Have assets, privileges, trust boundaries, exposure, data sensitivity, and blast radius been evaluated?
- **Risk tiers:** Are L0–L3 criteria clear with automatic escalation for high-privilege changes?
- **Gate mapping:** Does each change type have mandatory gates and concrete passing evidence?
- **Thresholds:** Are severity, exploitability, reachability, and environment combined instead of using a single score?
- **Evidence:** Do gates run against the exact commit, build, artifact digest, and provenance?
- **Required checks:** Do branch protection/rulesets enforce the right checks; do errors or missing evidence fail instead of passing?
- **Policy integrity:** Are the policy engine and rule revisions protected against self-lowering changes?
- **Reviews:** Are CODEOWNERS and dual approval enforced for IAM, signing, secrets, runners, and publish policies?
- **Exceptions:** Are owners, scopes, compensating controls, expirations, and audits defined?
- **Metrics:** Are false positives, skipped gates, exceptions, and remediation times tracked?

Security gates should reject changes if impact cannot be determined, mandatory gates fail to run, evidence is stale/mismatched with the commit, policy is modified out-of-band, or exceptions are expired. For high-privilege changes, missing an independent reviewer or audit trail is also a failure condition.

## Conclusion

Security gate policies must reflect the change type and its blast radius. Build a taxonomy covering source, dependencies, workflows, builds, runners, identity, artifacts, and deployments; assess privileges, trust boundaries, exposure, and blast radius; and map each risk level to appropriate gates, reviewers, and evidence. Version policy-as-code, handle unknowns conservatively, constrain exceptions, and re-verify the exact artifact before publish/deploy. This approach delivers fast feedback on routine changes while reserving deep verification for changes capable of expanding privileges or impacting the entire release chain.
