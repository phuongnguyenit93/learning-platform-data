# Verifying the Build, Commit, and Configuration Under Test

Before executing tests, the operator must confirm exactly which software is running and which configuration it is using. A version label such as `2.8.0-rc.3` or a pipeline status of “Success” is not enough to prove that the test environment received the intended source code and expected configuration. Three layers of information must be linked together: the source commit, the generated build/artifact, and the effective configuration in the execution environment.

This verification is an entry condition for test operations. It helps make results reproducible, supports analysis when tests fail, prevents testing the wrong version, and creates clear evidence when regression runs or defect investigations are needed. This article describes how to verify the chain from source code to the running environment, how to record deviations, and the conditions required to allow a test run to start.

## 1. Distinguishing Commit, Build, Artifact, and Configuration

These concepts are related to one another, but they represent different objects.

| Component | Meaning | Commonly Used Identifying Evidence |
|---|---|---|
| Commit | A specific state of the source code in the version control system. | Repository, full commit SHA, reference branch/tag, change contents, and working tree state. |
| Build | A single instance of producing software from source code along with tools, dependencies, and build parameters. | Build ID, pipeline run, timestamp, builder, input commit, and toolchain information. |
| Artifact | A specific software package that is stored or deployed, such as a binary, package, or container image. | Artifact name and version, registry/repository, digest/checksum, and signature or provenance if available. |
| Configuration | Values that control the behavior of the software in an environment or run. | Configuration revision, configuration source, secret reference version, feature flags, and a sanitized snapshot of the effective configuration. |

The commit defines the source code; the build defines the process of producing the output; the artifact defines the actual package; and the configuration defines how that package behaves. Two builds from the same commit can still differ if dependencies, toolchain, parameters, or the build environment change. Even the right artifact can yield different results when feature flags, endpoints, or runtime configuration differ.

Therefore, the linkage across these layers must be verified rather than relying solely on a version string displayed in the UI.

## 2. Verifying the Source Commit

The objective is to prove that the build was produced from the right repository and the exact source code state approved for the test cycle.

### 2.1. Identifying the Repository, Branch, and Commit

Collect the following information:

- Project name and repository URL or identifier.
- Branch, tag, or release reference used as the input.
- Full commit SHA; do not record only the first few characters if there is any risk of ambiguity or difficulty in retrieval.
- Parent commits and related merge or pull request information when change traceability is needed.
- Commit author, commit timestamp, and commit message to support investigation.
- List of approved changes or pull requests included in the release scope.

Branches and tags are references that can move over time. Only the commit SHA is an immutable identifier for the source code state. When a pipeline is triggered from a release branch, record the SHA that the pipeline actually checked out; do not infer the SHA from the current state of the branch after the build.

### 2.2. Checking the Working Tree State and Source Contents

If the build process allows building directly from a repository checkout, confirm that the working tree is clean or record the exact local changes included in the build. A build from a working tree containing uncommitted modified files is difficult to trace if metadata records only the HEAD commit.

Useful Git commands for gathering evidence include:

```bash
# Current commit of the checkout
git rev-parse HEAD

# Modified, staged, or untracked files
git status --short

# Metadata of the commit to verify
git show --no-patch --format=fuller <commit-sha>

# Submodule status if the repository uses submodules
git submodule status --recursive
```

These commands only provide evidence for the checkout being inspected. Cross-check the results against pipeline metadata and build policies. If the pipeline uses merge commits, generated source, submodules, or Git LFS, verify that those components were fetched at the right version.

### 2.3. Reconciling Approved Changes

Verify that the commit contains the pull requests, tickets, or changes expected for the release. Check for excluded changes, hotfixes, cherry-picks, and additional merges. When unplanned changes are present, identify the owner and obtain an approval decision before proceeding.

Do not use a branch name such as `release/2.8` to conclude that the build definitely contains the right changes. The branch may have received new commits after the pipeline ran. Reconcile the actual SHA and list of changes against the release baseline.

### 2.4. Checking Version-Locked Dependencies and Components

A commit only fully describes the build inputs when external dependencies and components outside the repository are also identified. Gather the information appropriate to the project's technology stack:

- Lockfile or dependency manifest and their revisions.
- Versions of the compiler, runtime, SDK, package manager, and build tools.
- Base image or builder image, preferably identified by digest.
- Submodules, internal packages, generated code, and dependencies downloaded from registries.
- Build parameters that can alter artifact contents, such as target platform or build profile.

If dependencies are referenced using version ranges or mutable tags, the same commit can produce different results at two different times. In such cases, use the lockfile, digest, or pipeline metadata to determine the actual dependencies used.

## 3. Verifying the Build and Artifact

After confirming the input commit, inspect the output produced by the pipeline and the output deployed to the test environment.

### 3.1. Reading Build Metadata

For the build under test, record:

- Build ID or pipeline run number.
- Input repository and commit SHA.
- Branch/tag and related pull request or release.
- Workflow/job that produced the artifact, builder, and completion timestamp.
- Toolchain version, dependency lockfile, and critical build parameters.
- Pipeline status, the build/test/package steps that ran, and their outcomes.
- Artifact name, version, storage location, and digest/checksum.

A successful pipeline status only confirms that the steps defined in the pipeline passed. It does not by itself prove that the artifact was deployed to the right environment or with the right configuration. Open the metadata for the specific run and inspect both inputs and outputs instead of relying solely on a green badge.

### 3.2. Verifying Artifact Identity and Integrity

The artifact must have a stable, unambiguous identifier. For packages, record the name, version, and repository coordinates. For container images, record the registry, repository, tag, and digest. Tags such as `latest`, `stable`, or `2.8.0` can be repointed to different contents; a digest is a more accurate way to identify image contents.

If the pipeline provides a checksum, compute the checksum from the received artifact and compare it with the published value. For example:

```bash
sha256sum application-package.tar
```

On Windows PowerShell, you can use:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath .\application-package.tar
```

A checksum value is meaningful only when you know it came from a trusted source and is bound to the right artifact. If the project uses digital signatures or build attestation, verify the signature, builder identity, and the linkage among attestation, commit, and digest according to your organization's process.

### 3.3. Confirming the Artifact Is Actually Deployed

Verify that the build in the registry or artifact repository is indeed the one selected for the test cycle. Then verify the deployment state:

- Target environment, namespace, cluster, host, or device group.
- Deployment/release ID and deployment timestamp.
- Actual image digest or package version of the running workload.
- Rollout status, number of ready replicas, and any abnormal restarts.
- Applied schema/database migration versions if the application depends on them.
- Versions of related services when test results depend on integration.

For containers, the image tag value in the manifest may not be sufficient to identify the running image. When the platform provides the container's image digest or image ID, collect that runtime value and compare it against the approved artifact digest. For package-deployed applications, check the package version or checksum on the target machine using the method appropriate for the platform.

If the application exposes a version info endpoint, you can use it to check the commit/build ID reported by the running process. This endpoint is a supplementary cross-check source; you still need to compare it against deployment metadata and the actual artifact.

### 3.4. Checking Artifact Compatibility

Verify that the artifact was built for the target test environment's exact operating system, CPU architecture, runtime, and platform version. For example, an image built for `linux/arm64` cannot automatically be considered equivalent to a `linux/amd64` image; a package compiled for a different runtime version can also cause discrepancies.

Also check accompanying components such as migrations, static assets, schemas, plugins, or sidecars. If a component is deployed independently, record its corresponding version so integration results can be explained.

## 4. Verifying the Test Environment Configuration

Configuration determines how the application behaves in a specific environment. Verify both the configuration managed in the repository and the effective configuration actually received by the running process.

### 4.1. Identifying Configuration Sources and Revisions

Collect the relevant configuration sources, for example:

- Configuration files in the repository or deployment directory.
- Separate configuration repositories and their commit/revision.
- Helm values, manifests, ConfigMaps, parameter stores, or configuration management systems.
- Environment variables injected by the pipeline, deployment platform, or runtime.
- Feature flags managed through a remote control system.
- Secret references and secret versions provisioned to the application.
- Default values embedded in the artifact or generated by the application itself.

Document which source takes precedence when multiple sources declare the same key. For example, an environment variable value may override a configuration file value; a feature flag from a remote service may change after deployment. Without understanding the precedence order, a tester might mistake a configuration file for the effective configuration.

### 4.2. Comparing Expected and Effective Configuration

Compare the approved configuration with the configuration the application actually receives. Groups of values that typically require checking include:

- Endpoints and identifiers of dependent services: APIs, databases, message brokers, caches, object storage, and third-party systems.
- Timeouts, retries, circuit breakers, connection pools, and resource limits.
- Feature flags, rollout percentages, tenant allowlists, and experimental modes.
- Locale, timezone, date/time formats, encoding, and currency units if relevant.
- Authentication policies, permissions, issuer/audience, and TLS modes.
- Logging, tracing, metrics configuration, and the log level required to collect evidence.
- Business parameters such as quotas, thresholds, pricing rules, or validity periods.

For each critical value, record the expected value, effective value, provisioning source, and verification method. If there is a difference, determine whether it is an unintended deviation or an approved override.

### 4.3. Managing Secrets Safely

Verify whether the application references the right secret for the environment, whether the secret exists, is still valid, and has appropriate access permissions. Record the reference name, version, or secret management identifier when policy permits.

Do not place passwords, tokens, private keys, connection strings containing credentials, or secret contents into logs, screenshots, test run reports, or evidence files. When you need to prove that a secret was loaded, use a safe check status, reference name, version, or sanitized verification result. Do not record secret values as ad-hoc hashes if doing so is not permitted by security procedures.

### 4.4. Checking Feature Flags and Runtime-Mutable Configuration

Feature flags can be controlled by an external system and changed without rebuilding or redeploying. Therefore, confirm the flag state at the time the test runs, the target user/tenant scope, and the time the snapshot was taken.

For dynamically updatable configuration, determine:

- Whether the application reads configuration at startup or refreshes it periodically.
- Whether a restart or reload is required to pick up new values.
- Whether all replicas have received the same revision.
- Whether there are differences by pod, region, tenant, or user group.
- Whether change history can be retrieved to explain an anomalous result.

A configuration snapshot taken before deployment is insufficient if runtime configuration changed afterward. When testing depends on flags or dynamic values, record the timestamp and effective revision close to execution time.

### 4.5. Detecting Configuration Drift Across Replicas and Environments

If the application runs multiple replicas, verify that all replicas run the same artifact and receive equivalent configuration. Drift across replicas can cause the same test case to pass intermittently and fail intermittently. If there are multiple environments such as QA, staging, and pre-production, do not assume conclusions about configuration in one environment apply to another.

Different values across environments may be intentional, such as sandbox versus production endpoints. What must be verified is that each difference has been declared, approved, and aligns with the test objectives.

## 5. Verification Procedure Before Starting a Test Run

Follow this sequence to detect deviations from source to runtime.

1. **Lock the baseline:** identify the release, change scope, commit SHA, and approved configuration revision.
2. **Verify checkout:** verify the repository, actual commit, working tree state, submodules, and version-locked dependencies.
3. **Verify build:** open the exact pipeline run and reconcile the input commit, builder, toolchain, parameters, and artifact generation results.
4. **Verify artifact:** confirm storage coordinates, version, digest/checksum, and signature/provenance if available.
5. **Verify deployment:** confirm target environment, deployment ID, running image/package, rollout status, and related migrations.
6. **Verify configuration:** compare the expected revision against effective values, feature flags, secret references, and dependencies.
7. **Verify consistency:** verify that all replicas and integrated components are running the required versions and configuration.
8. **Record evidence:** save metadata, reconciliation results, timestamp, and verifier into the test run or deployment record.
9. **Make a decision:** mark as ready, ready with approved limitations, or blocked according to the test plan criteria.

You do not need to use the exact same tools for every project. Use whatever CI/CD system, registry, deployment platform, and configuration management system the project already uses, as long as sufficient evidence is collected to determine the actual state.

## 6. Example: Verifying a Build for Payment Feature Testing

Suppose the team is preparing to test a change to payment callback handling in the QA environment. The release baseline specifies an approved commit, a pipeline that builds a container image, and a QA configuration that enables the new callback feature.

**Step 1 — Verify the commit.** The operator opens the release record and retrieves the repository and full commit SHA. Pipeline metadata must record the same SHA. Verify that the associated pull request has been approved and that there are no local changes outside the baseline. If the pipeline builds from a merge commit, clearly record the merge commit and the merged changes.

**Step 2 — Verify the build and image.** Record the Build ID, pipeline run, builder image, and published container image digest. Cross-check the digest against the artifact in the registry. If attestation exists, verify that the attestation links to the exact commit and digest.

**Step 3 — Verify runtime.** Open the QA deployment record and verify that the workload is running the selected digest, the rollout is complete, and all replicas are ready. Check the version info endpoint or runtime metadata to confirm that the build ID/commit reported by the application matches.

**Step 4 — Verify configuration.** Compare the QA configuration revision. Confirm that the callback endpoint points to sandbox, the feature flag is enabled for the test user group, and timeout and retry settings match the plan. Verify that secret references match the environment and are valid without reading or writing secret contents into evidence.

**Step 5 — Preserve traceability.** Attach the commit SHA, Build ID, image digest, deployment ID, config revision, feature flag state, and verification timestamp to the test run. When a callback test case fails, the team can verify the exact same baseline before concluding it is a product defect.

If one replica is still running an old digest or feature flags are inconsistent, the environment cannot yet be considered ready for a test suite requiring consistency. Record the deviation, request remediation, and re-verify once deployment/configuration is synchronized.

## 7. Handling Deviations and Blocking Conditions

Every deviation between the expected baseline and the actual state must be recorded. Classify the impact before deciding whether to proceed.

| Deviation | Potential Impact | Required Action |
|---|---|---|
| Commit SHA does not match release baseline | Testing the wrong changes or missing changes that need verification. | Stop the affected test run; identify the right pipeline/deployment and redeploy per process. |
| Working tree has unrecorded changes | Artifact cannot be fully traced back to a commit. | Identify the change contents, create a build with valid provenance, or request an approved exception decision. |
| Build ID or artifact digest mismatch | Cannot prove that the running software is the selected artifact. | Check registry, pipeline, and deployment; synchronize the artifact and re-verify. |
| Some replicas are running a different version | Results may be inconsistent across requests or sessions. | Complete the rollout or isolate faulty replicas per operational decision; re-check consistency. |
| Config revision or effective value is incorrect | Application behavior does not reflect the expected test conditions. | Fix configuration via the official management source, record the new revision, and verify runtime. |
| Feature flag is wrong or changed mid-run | Test cases may execute different functional branches. | Lock flag state, scope, and timestamp; re-run affected cases if needed. |
| Secret reference is wrong or inaccessible | Integrations may fail authentication or connectivity. | Check secret permissions and version via secure mechanisms; do not put secrets in logs. |
| Insufficient metadata or evidence | Cannot determine the exact conditions that produced the results. | Supplement evidence before drawing conclusions or explicitly document limitations per process. |

Block starting or concluding the affected testing scope when the commit/artifact cannot be determined, when configuration that alters target behavior has not been confirmed, or when the environment does not meet entry criteria. Independent test scope may proceed only if permitted by the plan and the scope limitations are clearly recorded.

Do not alter the baseline on your own to match the running environment. Any change must go through the release owner, configuration owner, or authorized person; the decision and new revision must be saved so all team members share a single source of truth.

## 8. Evidence to Retain and Traceability

A sufficient verification record allows someone else to answer: which source code was built, which pipeline produced the artifact, which artifact is running, which configuration is effective, and when that state was confirmed.

At a minimum, retain:

- Release ID, repository, commit SHA, and links to approved pull requests or changes.
- Build ID, pipeline run, builder/toolchain, and pipeline results.
- Artifact name/version, registry location, digest/checksum, and signature/provenance verification results if available.
- Environment, deployment/release ID, runtime image/package ID, and rollout status.
- Config repository/revision, sanitized configuration snapshot, feature flags, and secret references/versions.
- Schema/migration versions and related dependencies/services affecting testing.
- Verification timestamp, verifier, outcome, deviations, and handling decisions.
- Test run ID or links to the test cases using this baseline.

Attach these identifiers to each test run, or to a baseline record referenced by the test run. If the build or configuration changes mid-cycle, create a new baseline and specify which test cases ran under the old or new baseline. This avoids reporting aggregated results from different conditions without explanation.

## 9. Build and Configuration Baseline Record Template

The template below illustrates fields that can be saved in a readiness record or test run metadata. Values inside angle brackets are placeholders to be replaced with actual data; do not include secret values in the template.

```yaml
release:
  id: "<release-id>"
  environment: "<qa/staging/...>"

source:
  repository: "<repository-url-or-id>"
  branch_or_tag: "<branch-or-tag>"
  commit_sha: "<full-commit-sha>"
  working_tree: "<clean-or-approved-changes>"
  pull_requests:
    - "<change-id>"

build:
  build_id: "<pipeline-build-id>"
  pipeline_run: "<pipeline-run-url-or-id>"
  builder_version: "<builder-or-toolchain>"
  dependency_lock_revision: "<lockfile-revision>"
  artifact: "<registry/repository:version>"
  artifact_digest: "<sha256-or-image-digest>"
  provenance: "<attestation-reference-or-not-applicable>"

deployment:
  deployment_id: "<deployment-id>"
  runtime_artifact_digest: "<digest-reported-by-runtime>"
  rollout_status: "<complete/in-progress/failed>"
  schema_revision: "<schema-or-migration-version>"

configuration:
  repository_revision: "<config-revision>"
  effective_snapshot: "<sanitized-snapshot-reference>"
  feature_flags:
    payment_callback: "<enabled/disabled-and-scope>"
  secret_references:
    payment_provider: "<secret-name-and-version-reference>"

verification:
  verified_at: "<timestamp-with-timezone>"
  verified_by: "<owner-or-role>"
  evidence_location: "<evidence-link>"
  deviations: "<none-or-listed-deviations>"
  readiness: "<ready/ready-with-approved-limits/blocked>"
  test_run_id: "<test-run-id>"
```

The template is only a consolidated record. Values must be pulled from authoritative sources such as the source control system, CI/CD, registry, deployment platform, and configuration system. When a field does not apply, explicitly record `not-applicable` along with the reason rather than leaving the reader to guess.

## 10. Pre-Test Verification Checklist

Before marking an environment ready, confirm:

- [ ] The release baseline and test change scope have been locked.
- [ ] Repository, branch/tag, and full commit SHA match the release baseline.
- [ ] Working tree, submodules, and generated/dependency inputs have been checked or recorded per process.
- [ ] Build ID and pipeline run are identified; metadata records the exact input commit.
- [ ] Toolchain, lockfile, builder image, and critical build parameters are recorded.
- [ ] Artifact has a stable identifier; digest/checksum matches the approved source.
- [ ] Actual artifact in the test environment matches the selected artifact.
- [ ] Rollout is complete; required replicas and components are running the right version.
- [ ] Schema/migrations and related dependencies are compatible with the build.
- [ ] Config revision and effective configuration match the test conditions.
- [ ] Endpoints, timeouts, retries, feature flags, and applicability scope have been verified.
- [ ] Secret references match the environment, are valid, and were verified without exposing values.
- [ ] Deviations have been resolved or have an approved exception decision.
- [ ] Evidence, timestamp, verifier, and test run links have been saved.

If a critical item is not met, mark a blocker for the related scope and notify the responsible owner. Proceed to execution only when entry criteria in the test plan are met or an exception has been approved and recorded.

## 11. Maintaining Consistency Throughout the Test Cycle

Verification does not happen only once before starting. During execution, new deployments, configuration changes, feature flag updates, restarts, or replica scaling can alter execution conditions.

When a change occurs, record the timestamp, before/after revisions, affected scope, and related test runs. Evaluate which test cases need to be stopped, re-run, or regression-tested. For flaky tests, compare the build, digest, config snapshot, replicas, and dependencies for each run to distinguish product bugs from environmental fluctuations.

In CI/CD, automatically attach commit SHA, build ID, artifact digest, and config revision to pipeline/test report outputs if the platform supports it. Automated checks can block the pipeline when the commit mismatches, an artifact lacks a digest, or required configuration is invalid. Even so, operators still need to review runtime changes and approved exceptions before drawing conclusions.

Once the commit, artifact, and configuration are verified, the testing team has a clear baseline to prepare data, execute cases, collect evidence, and analyze failures. Every result can then be tied back to the exact software and conditions that produced it.
