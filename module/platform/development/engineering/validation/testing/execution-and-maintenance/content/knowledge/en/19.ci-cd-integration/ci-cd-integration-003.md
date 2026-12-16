# Linking Results to Commits, Artifacts, and Deployed Versions

Test results only have operational value when the team knows **exactly which source code was tested, which artifact was produced, and which version is running in the environment**. A green CI line or a standalone test report is not enough to answer those questions. When a post-deployment issue occurs, the team must be able to trace back from the running version to the corresponding artifact, build run, commit, and test evidence.

In test organization and execution operations, this linkage makes it possible to reproduce results, investigate defects, assess blast radius, and prove that a fix was tested before release. The core principle is to store immutable identifiers and link them throughout the development lifecycle.

## 1. Traceability Chain from Source Code to Runtime Environment

A basic traceability chain consists of the following links:

```mermaid
flowchart LR
    A[Source commit] --> B[CI build run]
    B --> C[Artifact and digest]
    C --> D[Test results]
    C --> E[Deployment record]
    D --> E
    E --> F[Version in environment]
```

Each link answers a specific question:

| Link | Identifiers to Store | Question Answered |
| --- | --- | --- |
| Commit | Repository, commit SHA, branch or tag | Exactly which source code was checked out for the build? |
| Build run | Pipeline/job ID, run attempt, timestamp, builder | Which build run produced this output? |
| Artifact | Package/image name and version, registry, digest or checksum | Exactly which file or image was built and distributed? |
| Test execution | Test run ID, suite/version, environment, results, and report | How was that artifact or commit tested? |
| Deployment | Release/deployment ID, environment, artifact digest, configuration | Which artifact was actually deployed where? |

For example, a single commit can produce multiple artifacts for different CPU architectures or multiple packages. Conversely, the same artifact can be deployed sequentially to staging and then production. Therefore, recording only the commit SHA or a release version label will not describe the full chain.

## 2. Distinguishing Commit, Version, and Digest

Three types of identifiers are often used interchangeably but carry distinct meanings:

- **Commit SHA** identifies a repository state. It tells you the source code contents and Git history at the time of the commit. It does not by itself prove what contents the built binary has.
- **Version or tag** is a human-readable label, such as `2.4.1` or `release-2026-12`. Tags help humans locate versions, but some systems allow tags or image labels to be moved to different contents.
- **Digest or checksum** identifies artifact contents via a hash value, such as SHA-256. When supported by the registry and deployment tooling, a digest allows referencing the exact image or package that was tested.

A release may carry version `2.4.1`, be built from commit `a1b2c3...`, and have image digest `sha256:...`. These three values complement one another. When deploying containers, pin images by digest rather than relying solely on mutable tags. For file-based packages, store the checksum of the released file and verify the checksum on download or installation.

Do not infer the commit from the artifact filename or version. Build metadata must explicitly record the relationship between the commit, build run, and generated artifact. If the build depends on configuration, input variables, or toolchain, record the configuration revision and build environment needed to explain why the same commit could produce different outputs.

## 3. Binding Test Evidence to the Exact Input

A test report needs to state what target it tested. There are at least two scenarios:

1. **Testing source code before packaging:** unit tests or certain integration tests run on a commit checkout. Evidence must record the repository, commit SHA, test suite version, configuration, and execution environment.
2. **Testing an artifact after packaging:** package installation tests, container checks, smoke tests, or compatibility tests must record the digest/checksum of the artifact fed into the tests. Recording only the commit is insufficient if the artifact went through build, packaging, or transformation steps.

If a pipeline has multiple test tiers, each execution should have its own record clearly stating its scope. For example, unit tests may test a source commit; integration tests may test an image digest; post-deployment smoke tests must link to a specific deployment ID and environment. Do not collapse everything into a single `passed` status if a tier did not run or lacks evidence.

Useful metadata for a test execution includes:

- Test run ID, pipeline run ID, and attempt number if retried.
- Repository, commit SHA, and version of the test code/suite.
- Artifact name, version, and digest if the test used a packaged artifact.
- Execution environment: runner image, OS, runtime, dependencies, and relevant configuration.
- Test data version or snapshot, random seed, and parameters affecting results.
- Total test count, pass/fail/skip counts, final status, and duration.
- Paths to reports, logs, traces, coverage, and supporting evidence.

Common reports such as JUnit XML or coverage reports can be stored as pipeline artifacts. Logs and traces aid failure investigation; run metadata identifies the exact conditions that produced them. Strip tokens, passwords, personal data, and sensitive information from logs before storing and sharing.

## 4. Creating a Manifest for Build and Release

A manifest is a structured record describing the relationship among source, build, artifact, tests, and deployment. This metadata can be stored in the CI system, registry, release management system, or a version-controlled evidence store.

Abbreviated example manifest:

```json
{
  "release": {
    "version": "2.4.1",
    "repository": "https://example.invalid/team/service",
    "commit": "a1b2c3d4e5f6",
    "build": {
      "pipeline": "service-ci",
      "run_id": "8421",
      "run_attempt": 1,
      "builder_image": "ci-runner:2026.12"
    },
    "artifact": {
      "name": "registry.example.invalid/team/service",
      "digest": "sha256:0123456789abcdef...",
      "media_type": "container-image"
    },
    "tests": [
      {
        "stage": "unit",
        "tested_commit": "a1b2c3d4e5f6",
        "status": "passed",
        "report": "ci-artifacts/8421/junit.xml"
      },
      {
        "stage": "integration",
        "tested_artifact_digest": "sha256:0123456789abcdef...",
        "status": "passed",
        "report": "ci-artifacts/8421/integration.xml"
      }
    ],
    "deployment": {
      "environment": "staging",
      "deployment_id": "deploy-1937",
      "artifact_digest": "sha256:0123456789abcdef...",
      "config_revision": "staging-config-58",
      "status": "succeeded"
    }
  }
}
```

The values in the example illustrate structure only. In a real system, use resolvable URIs or IDs pointing to reports and CI/deployment records. Do not put secrets in the manifest. If a field does not apply, omit it or explicitly set `not_applicable`; do not fill in dummy values to make the manifest look complete.

Manifests should be generated automatically from pipeline and deployment system data to avoid discrepancies from manual entry. Consistency checks should run before allowing release—for example, verifying that the digest in the deployment record equals the digest that was tested and approved.

## 5. CI/CD Workflow Preserving Evidence Links

A workflow can be organized into the following steps:

### Step 1: Record Build Inputs

When the pipeline starts, read the commit SHA directly from the checkout, and record the repository, branch/tag, pipeline run ID, attempt, and runner/toolchain versions. If the build uses submodules, dependency lockfiles, generated sources, or external configuration, record their corresponding revisions or checksums.

### Step 2: Run Tests on Source and Store Reports

Run the test tiers appropriate for the change. Even if tests fail, the pipeline should still collect sanitized reports and logs as investigative evidence. Clearly distinguish `failed`, `skipped`, `cancelled`, and `not_run`; a skipped job must not count as passed.

Example GitHub Actions step uploading reports as workflow artifacts even when the preceding test step fails:

```yaml
- name: Upload test evidence
  if: always()
  uses: actions/upload-artifact@v4
  with:
    name: test-evidence-${{ github.sha }}-${{ github.run_id }}
    path: |
      reports/junit.xml
      reports/coverage.xml
      logs/
    retention-days: 30
```

The artifact name combines the commit and run ID for easy lookup. The 30-day retention is just an example; set it according to organizational evidence retention policies and release support windows. When a report is not produced because the job stopped too early, the system must explicitly record that evidence is missing.

### Step 3: Build Once and Identify the Artifact

After required checks pass, build and publish the artifact. Store the version, registry/repository, digest or checksum, build run ID, and source commit. For container images, capture the digest returned by the registry or build tool after publishing. For package files, compute the checksum on the exact file being distributed.

Do not rebuild separately for production if the goal is to deploy the exact artifact that passed staging. Rebuilding from the same commit can still produce a different artifact due to timestamps, dependencies, toolchain, or build inputs. Instead, retain the built artifact and promote that exact artifact across environments.

### Step 4: Test the Artifact and Record Results by Digest

Deploy the artifact to a test environment or launch it in a test harness. Link the test run to the actual digest pulled or executed. Record the environment configuration and dataset version affecting the results. If tests detect a failure, report clearly which artifact digest is affected so the right release can be blocked.

### Step 5: Approve and Deploy the Same Digest

After quality gates pass, create a deployment record containing the release ID, environment, artifact digest, configuration revision, and rollout status. For containers, the deployment identifier should reference the image by digest, such as `registry.example.invalid/team/service@sha256:...`. Do not replace the digest with a floating tag during deployment.

After deployment, run smoke tests or health checks and link results to the deployment ID. This provides evidence not only of which artifact was tested before release, but also which specific version operated after entering the environment.

## 6. Looking Up and Investigating Defects

When a defect is found in production, start from the deployment ID or running version and trace backward along the chain:

1. Retrieve the artifact digest, release version, environment, and configuration revision from the deployment record.
2. Locate the build run that produced that digest; confirm the repository, commit, builder, and build inputs.
3. Open the test executions linked to the commit and artifact; inspect which test tiers ran, their statuses, reports, and environments.
4. Compare the test run's configuration/dataset with the failing environment; identify differences that could explain the defect.
5. Identify other environments or releases running the same digest to assess impact scope.

Common scenarios:

| Scenario | Interpretation and Handling |
| --- | --- |
| Commit has passing tests, but the running artifact has no linked digest | Evidence chain is broken; inspect the publish step and deployment record before concluding the artifact was verified |
| Staging and production share the same version but have different digests | The two environments are running different contents despite identical version labels; investigate rebuilds or moved tags |
| Artifact digest matches, but post-deploy smoke tests fail | The artifact passed pre-release tests, but actual deployment has an issue; check configuration, injected secrets, dependencies, and environment state |
| Missing report or cancelled job | Testing status lacks sufficient evidence; keep status unverified and apply appropriate release blocking policy |
| Defect occurs only with a specific dataset or configuration | Compare configuration revisions, data snapshots, and test parameters to reproduce the failing condition |

If a rollback is needed, select the artifact digest of a previously stored and verified release. The new deployment record must show the rollback from which deployment to which digest so operational history remains traceable.

## 7. Protecting Integrity and Evidence Retention

Traceability is only useful when records are trustworthy and still exist when investigation is needed. Apply these principles:

- **Immutable artifacts:** publish artifacts under non-reusable versions and record digests/checksums. Restrict permissions to overwrite or delete released artifacts.
- **Identifier-linked evidence:** reports, logs, coverage, SBOMs, and provenance must reference the corresponding commit, build run, or artifact digest.
- **Trusted metadata sources:** capture commits from source control, digests from the registry/build tool, and deployment IDs from the deployment system; avoid manual entry of these values.
- **Access control:** restrict permissions to edit manifests and delete reports; maintain change history on critical release records.
- **Integrity verification:** use checksums and, where appropriate, signatures or attestations to detect tampering with artifacts or metadata.
- **Policy-based retention:** retain artifacts, reports, and manifests long enough to support the release lifecycle, incident investigation, and audit requirements; periodically verify archive links.
- **Data protection:** strip secrets and sensitive data from reports/logs; apply access controls and retention limits matching data sensitivity.

SBOMs and provenance supplement information about dependencies and artifact build processes. They do not replace test reports: an SBOM describes components, provenance describes build origin/process, while test evidence records which checks were executed and their results.

## 8. Completion Criteria

A CI/CD workflow has strong traceability when:

- Every build identifies the repository, commit, pipeline run, builder, and influential inputs.
- Every released artifact has a version along with an immutable digest/checksum linked to the build that produced it.
- Every test tier explicitly records whether it tested a source commit or an artifact digest, along with associated reports and environments.
- Deployment records identify the environment, release/deployment ID, artifact digest, and configuration revision.
- Tested artifacts are promoted across environments without unapproved rebuilds.
- During defect investigation, the team can trace from deployment back to artifact, build, commit, and test evidence without guesswork.
- Missing reports, cancelled jobs, or unrun test tiers are represented honestly and handled according to release policy.

Try tracing an actual release in both directions: forward from commit to deployment, and backward from deployment to test reports. If any link relies only on naming conventions, manual entry, or an expired link, add metadata and evidence persistence at the exact step that produces that data. Clear linkage turns test results into actionable evidence for release decisions and software operations.
