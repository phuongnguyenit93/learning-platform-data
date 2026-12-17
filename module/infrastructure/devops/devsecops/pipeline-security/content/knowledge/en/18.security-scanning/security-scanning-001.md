# Distributing Checks Across Stages and Job Privilege Levels

In the **DEVSECOPS_PIPELINE_SECURITY** module, security scanning must be placed at the right point in the CI/CD lifecycle and run with privileges appropriate to the type of code the job processes. A pipeline may inspect source code, dependencies, secrets, infrastructure configurations, container images, artifacts, and deployment environments. If all checks are crammed into a single job that has repository write permissions, secret read access, and production access, an exploited scanner or dependency can turn the protection step itself into an intrusion vector.

An effective design distributes checks across stages: before merge, during build, before publish, before deploy, and after deploy. Each job receives only the data and permissions it needs. Jobs processing pull requests or code from forks are treated as capable of executing untrusted content; signing, publishing, or deployment jobs run only after trust conditions and approvals have been met. Scan results must be bound to a specific commit or artifact digest so they cannot be misapplied to another version.

## Learning Objectives

After this lesson, learners will be able to:

- Distribute SAST, secret scanning, SCA, IaC scanning, container scanning, DAST, and runtime checks across appropriate stages.
- Distinguish fast pull request checks from deep checks for release and production.
- Segment jobs by trust tier and grant least-privilege permissions to each job.
- Isolate jobs that analyze untrusted code from jobs holding secrets, write permissions, signing keys, or deploy permissions.
- Design security gates based on severity, exploitability, scope, and policy.
- Link scan results with commit SHA, artifact digest, SBOM, provenance, and deployment.
- Handle findings, false positives, exceptions, and unavailable scanner results through an auditable workflow.

## 1. Principles for Distributing Checks

No single scan step can detect every risk. Each technique observes a different layer and has its own effective timing.

| Principle | How to Apply |
|---|---|
| Check early | Detect easily fixable defects while coding or creating a pull request, before changes are merged. |
| Check the right target | SAST checks source; SCA checks dependencies; container scan checks images; DAST checks running applications; runtime monitoring checks actual state. |
| Least privilege | Scanners only read source or artifacts; grant report upload permissions only when truly needed and scope them to the exact project. |
| Separate trust tiers | PR/fork code runs in an untrusted zone; release, signing, and deploy jobs use separate runners/identities. |
| Evidence-based gates | Results must be bound to commit, digest, tool version, rule set, and timestamp; never reuse stale reports for new artifacts. |
| Intentional fail-closed | If a mandatory check did not run or cannot be verified, it must not be assumed to be PASS. |
| Have a finding triage path | Every finding has a severity, owner, SLA, status, and a time-bound exception if accepted. |

Placing scans early speeds up feedback, yet later-stage checks remain necessary because the actual artifact may contain dependencies, generated code, or configurations that cannot be fully determined from a source diff. Check layers must complement one another.

## 2. Check Map Across the CI/CD Lifecycle

A reference organization:

| Stage | Primary Checks | Target | Recommended Job Permissions |
|---|---|---|---|
| Developer/local | IDE lint, pre-commit secret check, lightweight SAST, dependency advisory | Files being edited and declared dependencies | Runs locally; no CI or production credentials needed. |
| Pull request | SAST, secret scan, SCA, IaC scan, workflow/config lint, license policy | Diff and unmerged source revision | Read-only source; no production secrets, no deploy, no repository write access. |
| Merge/trusted build | Full SAST, SCA resolution, build validation, SBOM, provenance, build-time checks | Reviewed commit and locked dependencies | Read source/dependencies; write artifacts to an isolated build area; no production permissions. |
| Pre-publish/release | Container/image scan, binary scan, license, signature/provenance verification, artifact policy | Specific artifact digest | Read artifacts and reports; publish/sign permissions separated into dedicated jobs/services. |
| Pre-deploy | DAST, API/integration test, config validation, admission policy, approval | Verified artifact and test/staging environment | Limited test-environment permissions; production credentials reside only in a dedicated deploy job. |
| Deploy | Verify digest/signature/provenance, policy, and approval | Artifact digest and deployment request | Deploy permissions for the exact service/environment; does not build source or run PR scripts. |
| Post-deploy/runtime | Runtime vulnerability/config checks, drift, image inventory, telemetry | Running workloads and actual state | Read-only observability; remediation happens via a separate privileged workflow. |

Not every project needs every scanner at every stage. Choose based on architecture, language, sensitivity, and threat model. However, omitting a mandatory check must be a decision with an owner and rationale, not an accidental side effect of a missing pipeline job.

## 3. Scanner Types and When to Use Them

| Check Type | What It Looks For | Appropriate Timing | Permission Notes and Limitations |
|---|---|---|---|
| SAST | Flaws in source such as injection, unsafe deserialization, path traversal, and broken access control | PR and trusted build | Parsers/analyzers process untrusted source; run sandboxed and without secrets. |
| Secret scanning | Credentials, private keys, tokens, or secrets accidentally committed | Pre-commit, PR, repository history, and scheduled | Does not need production secrets to detect secrets; reports must redact sensitive values. |
| SCA | Vulnerable dependencies, licenses, disallowed packages, and transitive dependencies | PR, dependency updates, and release | Resolving dependencies may execute scripts; restrict network and registry credentials. |
| IaC scanning | Misconfigured cloud, Kubernetes, Terraform, Dockerfile, and policies | PR and before apply/deploy | Do not grant cloud apply permissions to a job that only analyzes files. |
| Container/image scanning | OS packages, libraries, malware, image configuration, and base image | After build, before publish/deploy | Scanner only needs to read the image; avoid privileged Docker socket access whenever possible. |
| Binary/artifact scanning | Executables, malware, metadata, signatures, and component inventory | Pre-publish and release | Bind reports to the digest; process artifacts inside a sandbox. |
| DAST | Behavior of running applications, endpoints, auth flows, and runtime flaws | Staging/pre-deploy or scheduled checks | Use authorized targets, dedicated test identities, and synthetic data; avoid arbitrary production scans. |
| API/security testing | Authorization, schema, input validation, rate limits, and business logic | PR with ephemeral environments, staging, and release | Narrowly scoped test credentials; never use broad production tokens. |
| Runtime/config monitoring | Drift, actual packages, image digests, configuration, and suspicious behavior | Post-deploy, continuous or scheduled | Primarily read-only; remediation requires a separate approved workflow. |
| Supply-chain/provenance verification | Source origin, builder, dependency materials, signatures, and attestations | Build, publish, and deploy | Verifiers use managed trust policies; do not trust self-asserted metadata from untrusted jobs. |

SAST, SCA, and secret scanning usually fit PRs because they provide early feedback. Image scanning only has its full target after the image is built. DAST requires a running application. Provenance and digest verification become meaningful at build/publish/deploy once artifact identity exists.

## 4. Segmenting Jobs by Trust Level

A job's privilege level must be based on the code and data it processes, not merely on the stage name. A PR job may run test scripts, package lifecycle hooks, build plugins, or actions from an unapproved revision. Therefore, treat PR/fork content as capable of executing arbitrary code.

| Trust Tier | Job Examples | Recommended Permissions | Do Not Grant by Default |
|---|---|---|---|
| Untrusted validation | PR from fork, SAST, secret scan, lint, and tests needing no credentials | Read-only source, access to fetch public rules/data or via a restricted proxy | Production secrets, write tokens, signing keys, publish permissions, deploy permissions, cloud admin. |
| Trusted validation | Internal PR meeting review conditions or protected branch | Read source, read dependency proxy, write reports within project scope | Production permissions and policy modification permissions. |
| Trusted build | Build from merged/approved commit | Read source/materials, write artifacts to a dedicated staging namespace | Production deploy, registry admin, raw signing keys. |
| Release verification | Artifact scan, verify SBOM/provenance/signature, and gate | Read artifacts by digest, read reports and policies | Modify artifacts, bypass gates, or deploy permissions. |
| Signing/publishing | Sign or publish artifacts that passed the gate | Short-lived signing/publishing identity, scoped only to the assigned artifact/repository | Checkout and execute PR source, registry-wide admin permissions. |
| Deployment | Deploy verified digest to environment | Deploy to the exact service/environment; approval context | Build, dependency install, source write tokens, and cross-environment permissions. |
| Runtime observation | Collect inventory, drift, and telemetry | Read-only API/agent permissions | Modify workloads directly or delete audit logs. |

Do not share runners, workspaces, Docker daemons, writable caches, or home directories between untrusted validation and privileged jobs. If the platform cannot provide sufficient isolation, use ephemeral runners or a separate scanning service; never place PR jobs on hosts holding production credentials.

## 5. Least Privilege for Scanners and Result Collection Steps

A scanner typically needs to read source, dependency metadata, or artifacts. It does not need deploy permissions merely because the pipeline has a deploy step later. Separate analysis permissions from report submission, signing, and deployment permissions.

Permission design:

- Source checkout uses a read-only token and disables persisting credentials after checkout if not needed.
- Scanners read the provided workspace or artifact; they have no repository write permissions.
- Dependency scanners use a namespace-scoped read-only registry token, only during the required fetch step.
- Secret scanners do not receive real secrets to search for committed secrets; reports must mask values.
- IaC scanners only analyze files; they do not need cloud credentials to apply changes.
- Container scanners read images from the registry; they use pull-only credentials.
- Report uploaders use a short-lived token that only writes findings to the corresponding project.
- The signing service only signs a digest after policy passes; private keys never appear inside the runner.
- Deployment jobs receive a dedicated identity per environment and service.

### Separating Scanning from Report Upload When Needed

A scanner may run on untrusted source and produce a report. If uploading the report requires a token with write permissions, split the upload step into a small job that only receives a format-validated report and does not re-run scripts from source. The upload job uses a short-lived, narrowly scoped token and does not check out PR code if unnecessary.

This reduces the chance of malicious code in source reading the report uploader token. If reports may contain source snippets, internal paths, or secrets, filter and restrict access before sending them to external services.

## 6. Checks at Developer and Pre-Commit Level

Checks on developer machines catch issues before a pull request is opened. Teams can use IDE plugins, formatters/linters, secret detection, and dependency advisories.

Appropriate checks:

- Pre-commit secret scanning to prevent tokens or private keys from being added to commits.
- Linters and lightweight SAST to detect dangerous patterns.
- Dependency update/advisory checks when modifying manifests or lockfiles.
- IaC lint for Terraform, Kubernetes manifests, and Dockerfiles.
- Commit/tag signature verification if required by the workflow.

Local checks accelerate feedback, but they can be bypassed or configured differently across machines. They do not replace CI gates. CI must re-run mandatory checks on the evaluated revision and record tool/rule set versions.

Do not require developers to put production secrets on their machines just to run scanners. Required data should consist of rule databases, dependency metadata, or non-sensitive test fixtures.

## 7. Pull Requests: Prioritizing Fast Feedback and Isolation

PRs are the right point to inspect source diffs and stop defects before merge. For PRs from forks, jobs may execute code controlled by external parties. Thus, workflows must avoid event/permission combinations that could expose secrets or write tokens to fork code.

A typical PR check suite includes:

- SAST on the diff or full source within time budgets.
- Secret scanning on the diff and appropriate history checks.
- SCA and license policy on manifests/lockfiles.
- IaC, Dockerfile, Kubernetes YAML, and workflow linting.
- Dependency source mapping and action pinning checks.
- Tests/lint inside an isolated runner, with no production secrets.
- Checks on changes to permissions, CODEOWNERS, and branch protection.

### PR Gates Must Not Grant Release Privileges

PR jobs produce only validation results. They must not be granted permissions to publish packages, sign release artifacts, modify branch protection, or deploy to production. If integration tests require credentials, use narrowly scoped test credentials and ephemeral environments; for untrusted forks, avoid granting credentials that can access internal resources.

A PR gate may fail when a new secret, disallowed dependency, or policy-breaking severe flaw is detected. False positives must be handled through owned findings/exceptions, not by disabling the scanner for the entire repository.

## 8. Merge and Trusted Build

After changes are reviewed and merged into a protected branch, the pipeline can run a full build and produce artifacts. This is the appropriate time to expand checks on dependencies, build configuration, toolchain, and source-to-artifact traceability.

Checks should include:

- Re-running SAST and policy checks on the exact commit being built.
- Resolving dependencies from lockfiles, internal registries, and verified digests.
- Scanning direct/transitive dependencies and checking licenses.
- Scanning IaC, Dockerfiles, build scripts, and workflows.
- Recording actual toolchain/base images and materials.
- Building on clean runners without production permissions.
- Generating SBOM and provenance bound to the artifact digest.
- Inspecting artifact outputs and generated files if they are packaged.

Do not treat a PR PASS status as sufficient for release if the artifact was built from a different commit, dependencies changed, or the toolchain image was updated. Results must link to the exact commit and actual materials.

## 9. Pre-Publish: Inspecting the Final Artifact

After build, scanners must inspect the artifact to be published, not just source code. Artifacts may contain binaries, vendored dependencies, OS packages, generated code, or files downloaded during build.

Appropriate steps:

1. Compute the digest and store the artifact in a staging registry/repository.
2. Scan container/image and OS packages if it is an OCI image.
3. Scan binaries/archives and generate or verify the SBOM.
4. Verify builder and materials signatures/provenance.
5. Evaluate CVEs, licenses, malware, and package source policies.
6. Check that the artifact contains no secrets, debug files, or out-of-scope files.
7. Bind results to the digest, tool version, rule set, and timestamp.
8. Publish/promote only when security gates pass and required approvals are present.

Scanners need read access to the artifact. Publish or signing permissions should belong to a separate job/service that receives the verified digest and evidence. Never grant scanners broad permissions to modify an artifact themselves and continue reporting PASS on altered content.

## 10. Pre-Deploy: Inspecting Running Applications and Target Configurations

Some risks appear only when the application runs or when environment configuration is applied. Before deploy, the pipeline can run DAST, API security tests, integration tests, configuration validation, and policy verification on the verified artifact.

Checks may include:

- DAST on staging or ephemeral environments with authorized targets.
- API tests for authentication, authorization, input validation, and rate limiting.
- Checks on TLS configuration, headers, CORS, endpoints, and exposure.
- IaC/manifest scans on rendered deployment configurations.
- Verification of image/package digest, signatures, provenance, and approvals.
- Checks on secret references, network policies, service accounts, and security contexts.
- Confirmation that rollback artifacts have known digests and remain approved for use.

DAST should use test data and test identities; avoid writing or deleting real user data. Never run active scans against production or third-party systems without explicit scope and approval.

### Separating Test Permissions from Deploy Permissions

The DAST job needs access to the test target and may need test credentials. It does not need production deploy permissions. The deploy job receives the digest and approvals after tests pass; do not re-run DAST scripts or PR test harnesses inside an environment holding production credentials.

## 11. Post-Deploy: Verifying Actual State

Security gates do not end at a successful deployment status. Runtime may diverge from desired state due to drift, sidecar injection, differing node images, or manual changes.

Post-deploy checks:

- Collect actual running image/package digests.
- Cross-check against approved digests and deployment records.
- Inspect runtime configuration, service accounts, capabilities, mounts, and network exposure.
- Monitor new vulnerabilities/advisories affecting running packages.
- Detect drift in manifests, image references, binaries, and configurations.
- Observe logs/telemetry for anomalous behavior and new endpoints.
- Check rollout/canary coverage and replicas still running older versions.

Observation jobs should use read-only permissions. If remediation is needed, open a ticket or trigger a separate privileged workflow to apply changes; do not grant broad production write permissions to continuous scanners.

## 12. Reference Job and Permission Matrix

The following matrix illustrates how to scope permissions by function. Specific permission names depend on the CI platform and cloud provider.

| Job | Input | Credentials | Write Permissions | Network |
|---|---|---|---|---|
| PR source scan | PR source and rule set | No secrets or only public rule read token | No source/artifact writes; temporary reports | Only to required rule services/proxies. |
| PR dependency scan | Manifest/lockfile and registry metadata | Narrowly scoped package read token if mandatory | No publish | Through approved proxy/mirror. |
| PR IaC scan | Terraform/manifests/Dockerfile | No cloud credentials needed | No resource apply | Usually no network needed. |
| Trusted build | Merged commit and verified materials | Dependency read identity | Write artifacts to staging | SCM, proxy, registry, and required services. |
| Artifact scan | Artifact by digest | Pull-only credentials | Write reports to separate store if needed | Registry and scanner services. |
| Attestation/signing | Digest, provenance input, and policy result | Workload identity to signing service | Create attestation/signature | Allowlisted KMS/attestation services. |
| Publish | Artifact that passed gates | Narrowly scoped publish token | Write to specific release repository | Target registry. |
| DAST staging | Staging app and test accounts | Test credentials | May create test data in authorized target | Staging endpoints only. |
| Deploy production | Digest, approval, and checked manifests | Short-lived OIDC/credentials per environment | Modify exact service/environment | Required control plane/deployment endpoints. |
| Runtime audit | Inventory/telemetry | Read-only identity | Do not modify workloads | Required API/observability endpoints. |

Do not let a single job hold secret read access, source write access, artifact publish access, and production deploy permissions simultaneously. If an integrated step must use multiple permissions, split it into smaller jobs or service boundaries and clearly document the rationale, owner, and mitigations.

## 13. Designing Security Gates and Blocking Thresholds

Scanners often produce many findings of varying severity. Gates must be based on centrally managed policy incorporating severity, exploitability, exposure, asset criticality, and remediation feasibility.

A reference policy:

| Finding | Suggested Action |
|---|---|
| Valid secret detected in source | Block merge/release; revoke and rotate the secret, then handle history per policy. |
| Critical exploitable vulnerability in production artifact | Block publish/deploy unless an emergency exception is approved via workflow. |
| High vulnerability with significant exploitability or exposure | Block per SLA/policy or require time-bound security approval. |
| IaC opening public access or granting unnecessary admin | Block apply/deploy for the affected resource. |
| Disallowed license | Block distribution per legal policy; route to owner for handling. |
| Medium/Low finding | Create ticket, track SLA, and consider gating by system type. |
| Scanner error or missing report | Mark unverifiable; handle as mandatory requirement, never auto-treat as PASS. |

Severity alone should not drive automated decisions for every project. A medium flaw in an internet-facing component can have high impact; a critical CVE in an unused or unreachable package may warrant contextual evaluation. Every exception must record rationale, owner, expiry, artifact scope, and approver.

### Fail Closed vs. Fail Open

- **Fail closed:** the gate rejects when a mandatory check fails, a report is missing, or the verifier cannot verify. Suitable for signing, release, and sensitive production policies.
- **Controlled fail open:** used only when policy explicitly defines a check as non-mandatory or provides an approved fallback; must record a finding and remediation deadline.

Never allow timeouts, scanner crashes, or unresponsive APIs to be interpreted as PASS. Statuses `skipped`, `error`, `unavailable`, and `not applicable` must remain distinct from `passed`.

## 14. Scan Result Quality and Evidence Linking

A scan result is only useful if we know what target it checked, with which tool/rules, and at what time.

Each report should record:

- Repository, commit SHA, and branch/ref when scanning source.
- Artifact name/version and digest when scanning artifacts.
- Environment/target ID when scanning running applications.
- Scanner name, version, configuration, and rule set/database version.
- Scan timestamp and vulnerability data update timestamp.
- Finding ID, severity, confidence, location/component, and necessary evidence.
- Gate status, policy version, and allow/deny rationale.
- Exception ID, owner, expiry, and approval if present.

Never reuse old scan results for a new digest merely because the package version or tag is identical. When source commit, dependencies, image, or scan config changes, determine which checks must re-run. When vulnerability databases update, published artifacts may need re-evaluation per policy.

### Normalizing Reports

If multiple scanners use different formats, findings can be converted to a common format like SARIF or an internal schema. During conversion, preserve the scanner source, rule ID, original severity, and location so context is not lost. Do not merge duplicate findings by deleting evidence; link them to a consolidated issue.

## 15. False Positives, Suppressions, and Exceptions

False positives can occur when a scanner misunderstands data flow, a dependency is unused, or a rule does not fit a framework. However, disabling rules or adding broad suppressions can hide real vulnerabilities.

Handling workflow:

1. Identify the finding, scanner/rule ID, and affected revision/digest.
2. Inspect source context, data flow, reachability, and runtime configuration.
3. Record technical rationale, evidence, and reviewer.
4. If it is a false positive, suppression must be scoped to the exact rule/path/component and include a review date.
5. If it is an accepted risk, record owner, business justification, compensating controls, and expiry.
6. Monitor the finding as source/dependencies change; do not assume suppressions remain valid indefinitely.

Never use `ignore all`, disable scanners repository-wide, or exclude entire sensitive directories just to make the pipeline green. Exceptions must be narrow, queryable, and expiring.

## 16. Protecting Scanners and the Data Scanners Process

Scanners are also software running inside the pipeline. They have parsers, plugins, rule engines, databases, and sometimes fetch data over the network. A malicious source file or archive can exploit vulnerabilities inside a scanner.

Controls:

- Pin scanner images/binaries and rule set versions; update via review.
- Run inside container/VM sandboxes, as unprivileged users, with resource limits.
- Do not mount the Docker socket, host filesystem, or credential directories into scanner jobs.
- Do not provide production secrets to scanners.
- Restrict network egress to required update services, registries, and report endpoints.
- Control plugins/custom rules and rule database sources.
- Limit archive size, file count, recursion depth, and analysis duration.
- Separate token-holding report uploaders from untrusted-code analysis jobs when needed.
- Protect reports from unnecessarily containing secrets or sensitive source snippets.

Never run a scanner as root or privileged simply because it needs to read an image. Prefer fetching images via read-only registry credentials and analyzing in an isolated environment. If a tool requires elevated privileges, document the rationale, scope, sandboxing controls, and owner.

## 17. Example Pipeline Split by Stage and Permissions

The GitHub Actions example below illustrates separate jobs for PR validation, trusted build, artifact scan, and deploy. Actions are represented by commit SHA placeholders; in real deployments, pin with full reviewed SHAs. Runner label names are also examples and are only meaningful if runner groups are actually isolated.

```yaml
name: secure-pipeline

on:
  pull_request:
  push:
    branches: [main]

permissions: {}

jobs:
  pr_checks:
    if: github.event_name == 'pull_request'
    runs-on: [self-hosted, ephemeral-untrusted]
    permissions:
      contents: read
    steps:
      - name: Checkout source
        uses: actions/checkout@<FULL_COMMIT_SHA>
        with:
          persist-credentials: false
      - name: Run source and configuration scans
        run: ./trusted-tools/run-pr-scans --sast --secrets --sca --iac

  trusted_build:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    runs-on: [self-hosted, ephemeral-trusted-build]
    permissions:
      contents: read
    steps:
      - name: Checkout merged revision
        uses: actions/checkout@<FULL_COMMIT_SHA>
        with:
          persist-credentials: false
      - name: Build and generate metadata
        run: ./trusted-tools/build-and-create-sbom
      - name: Upload staging artifact
        run: ./trusted-tools/publish-to-staging --immutable-digest

  artifact_gate:
    needs: [trusted_build]
    runs-on: [self-hosted, ephemeral-scan]
    permissions: {}
    steps:
      - name: Scan artifact by digest
        run: ./trusted-tools/scan-verify-provenance-and-policy

  deploy_production:
    needs: [artifact_gate]
    environment: production
    runs-on: [self-hosted, dedicated-deploy]
    permissions:
      id-token: write
    steps:
      - name: Verify approval and deploy digest
        run: ./trusted-tools/verify-approval-and-deploy-by-digest
```

This is a structural example, not a complete runnable workflow. Artifacts/digests must be passed between jobs via protected mechanisms; `artifact_gate` and fail conditions must be explicitly defined; branch protection, environment approvals, runner groups, and OIDC trust policies must be configured. The PR job has no production secrets or write permissions. The deploy job does not check out and execute PR source; it receives a verified digest from the release record. `trusted-tools` scripts must come from a managed image/tool repository, not from untrusted PR content.

A `github.ref` condition does not replace branch protection or workflow source verification. A workflow modified in a PR can alter its own steps; protect workflow templates and reusable workflows with reviews, pinned revisions, and dedicated policies.

## 18. Avoiding Privilege Escalation via Event and Workflow Context

Some CI platforms have differing event contexts regarding tokens, secrets, and permissions. Misconfiguration can grant fork-processing jobs repository privileges or execute workflows from untrusted revisions.

Required controls:

- Check default token permissions and set minimal permissions at workflow/job level.
- Do not enable write permissions workflow-wide if only one job needs to upload reports.
- Do not grant sensitive OIDC roles to PR/fork jobs.
- Do not use privileged events to re-run code from untrusted pull requests without revision control.
- Protect environment secrets with approvals and branch/ref restrictions.
- Separate privileged reusable workflows from untrusted caller workflows.
- Pin actions and reusable workflows by commit SHA.
- Audit who can modify workflows, runner labels, environment protections, and secret mappings.

Read the permission model of your CI platform carefully; similar event names do not imply identical permissions. Test with a sandbox repository to verify actual token scopes and claims.

## 19. Integrating Security Gates Without Blind Spots

Gates must know which checks are mandatory at each stage. A policy matrix prevents jobs from being skipped unnoticed.

Example:

| Condition | PR | Trusted Build | Pre-Publish | Pre-Deploy | Runtime |
|---|---|---|---|---|---|
| New secret finding | Block | Block | Re-check artifact | Not directly applicable | Detect exposed credentials if telemetry source exists |
| Policy-critical/high SAST | Block merge | Block build/release | Report by commit | Does not replace artifact checks | Not directly applicable |
| Dependency policy/CVE | Block disallowed new dependencies | Gate by resolved materials | Gate by SBOM/artifact digest | Recheck advisories/revocations | Monitor new advisories |
| IaC misconfiguration | Block merge on dangerous configs | Check build configs | Not applicable if no IaC | Gate rendered manifest/plan | Drift detection |
| Container vulnerabilities | Can check Dockerfile/base image | Scan image after build | Gate digest before publish | Verify report still applies | Runtime inventory/advisories |
| DAST/API security | Only when a safe PR environment exists | Can run on ephemeral app | Does not replace DAST | Gate staging target | Monitoring/periodic testing per policy |
| Provenance/signature | Not required for normal PR reports | Generate provenance | Verify before publish | Re-verify digest/signer | Check inventory and drift |
| Approval/deploy policy | No | No | Release approval if needed | Mandatory per environment | Audit deployment state |

Do not mark a stage complete if a mandatory job was skipped due to misconfigured conditions, missing permissions, or runner errors. Gates must distinguish `passed`, `failed`, `skipped`, `unavailable`, and `exception`.

## 20. Finding Management and Remediation SLAs

A pipeline can generate hundreds of findings. Without an ownership and prioritization process, results are ignored or suppressions proliferate.

Each finding should include:

- Finding ID, scanner/rule ID, and component/location.
- Severity, confidence, exploitability, and exposure.
- Affected commit SHA or artifact digest.
- Owner/team and impacted system.
- Discovery date, SLA, and remediation status.
- Exception/suppression reference, rationale, approver, and expiry.
- Retest evidence after remediation.

SLAs should be based on severity, exploitability, internet exposure, component privileges, and data sensitivity. Exposed secrets require revocation/rotation even if the commit is deleted. Vulnerabilities in privileged build plugins or actions may take priority over similar findings in components not executed in the pipeline.

## 21. Re-Checking When Scanners or Vulnerability Data Change

Scan results are point-in-time and tied to rule/database versions. An artifact that PASSED last week can become affected when a new CVE is disclosed or a new rule detects a flaw.

Re-evaluation workflow:

- Store artifact digests, SBOMs, and tool/rule database versions.
- When new advisories emerge, query artifact inventory by package/version/digest.
- Re-scan artifacts that remain deployed or within support windows.
- Update release/approval status if policy requires.
- Block new deployments of revoked or threshold-exceeding artifacts.
- Open remediation tickets for running workloads and track fix rollouts.
- Record risk acceptance decisions if immediate upgrades are not possible.

Rebuilding is unnecessary just to run a new scanner if artifact bytes are unchanged and the scanner can analyze them directly. However, new results must bind to the exact digest and be stored separately with their timestamp/tool version.

## 22. Handling Scanner Failures or Unavailability

Scanners may time out, exhaust licenses, lose database connectivity, hit parser errors, or not support an artifact format. This represents an incomplete check state, not a safe result.

Handling steps:

1. Record scanner, version, stage, input digest/commit, and specific error.
2. Distinguish infrastructure errors, configuration errors, data errors, and scanner bugs.
3. Retry within limits, using an approved scanner replica or database mirror if available.
4. If the check is mandatory, halt the gate and do not publish/deploy.
5. If a fallback exists, ensure equivalent tooling and bind results to the same input.
6. Any exception must have an owner, rationale, expiry, and policy approval.
7. Once service recovers, run a catch-up scan and update the release record.

Never turn scanner errors into non-blocking warnings by modifying the pipeline to always return exit code 0. If a tool returns an error code, the pipeline must preserve the report and classify it clearly before deciding.

## 23. Measuring Pipeline Coverage and Quality

Merely counting scanners or jobs does not indicate whether a pipeline controls risk well. Both coverage, evidence quality, and remediation turnaround must be measured.

Suggested metrics:

- Percentage of repositories with mandatory SAST, secret scan, SCA, and IaC scan.
- Percentage of release artifacts with container/binary scans, SBOM, and provenance.
- Percentage of deployments with verified digests and approvals at time of use.
- Percentage of jobs running on runners/identities matching their trust tier.
- Number of PR jobs holding secrets or write permissions outside policy.
- Percentage of scanner pass/fail/error/skipped outcomes and root causes.
- Mean time from detection to remediation by severity.
- Number of active exceptions and overdue exceptions.
- Percentage of findings with owners and retest evidence.
- Number of scanner unavailability incidents halting releases and recovery time.
- Percentage of artifacts re-evaluated when vulnerability databases change.

Track coverage by workload type and language. A repository without containers does not need container scans; however, it must record an explained `not applicable` status so missing jobs are not mistaken for checked.

## 24. Checklist for Distributing Checks by Stage and Privilege Level

- [ ] A security check matrix exists across PR, trusted build, pre-publish, pre-deploy, and runtime.
- [ ] Each scanner type targets the appropriate object and stage; reports bind to specific commits/digests/targets.
- [ ] PR/fork jobs run on isolated runners with no production secrets, write tokens, signing keys, or deploy permissions.
- [ ] Source scanners, IaC scanners, and dependency scanners run with appropriate read-only permissions.
- [ ] Read-only registry credentials are granted only to required fetch steps with narrow scope.
- [ ] Report uploader jobs are separated from untrusted code analysis jobs whenever write tokens are needed.
- [ ] Trusted builds use accepted commits, clean runners, and verified materials.
- [ ] Artifacts are scanned post-build by digest; SBOM/provenance/signatures are generated or verified.
- [ ] Signing, publishing, and deployment use dedicated identities/jobs rather than sharing scanner permissions.
- [ ] DAST/API tests run against authorized targets with appropriate test identities and data.
- [ ] Deployments verify digests, signatures, provenance, approvals, and policies; never rebuild from PR source.
- [ ] Runtime checks collect digests, configuration drift, and actual state using read-only permissions.
- [ ] Gates distinguish pass/fail/skipped/unavailable/exception and handle scanner failures per policy.
- [ ] Findings have severity, owner, SLA, evidence, and expiring suppression/exception workflows.
- [ ] Scanner images, rule sets, plugins, and network access are protected; scanners run sandboxed without excess privileges.
- [ ] Re-scanning/re-evaluation runs when CVE or rule databases change.
- [ ] Coverage, report quality, exceptions, and remediation are measured periodically.

If an item is unmet, document the affected stage/job, input, permission, scanner, release/environment, owner, and remediation deadline. Prioritize removing production permissions from jobs processing untrusted code and ensuring all released artifacts have digest-bound check results.

## Conclusion

Security checks must be distributed across CI/CD according to target and trust level: inspect source/dependencies/configs early in PRs, verify materials and build in trusted builds, scan artifacts by digest before publish, test applications/configs before deploy, and verify actual state post-deploy. Each job receives only least-privilege access; jobs processing untrusted code must never hold production secrets or signing/publishing/deploy permissions. Scan results must bind to commit, digest, tool/rule version, and policy; gates must clearly distinguish pass from errors or unverified checks. By separating trust tiers, preserving evidence, and managing findings/exceptions responsibly, pipelines detect risks early while protecting runners, secrets, artifacts, and deployment environments.
