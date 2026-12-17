# Running Tests Without Allowing Test Code to Modify Verified Outputs

In module `DEVSECOPS_PIPELINE_SECURITY`, a build may already have had its digest, signature, and provenance checked before moving to testing or release. However, if test code can write to the very artifact that was verified, the initial verification result no longer represents the content being used. A test script, plugin, test fixture, or child process can accidentally or intentionally modify binaries, packages, images, manifests, or configuration files after the digest was computed.

Therefore, pipelines must separate **verified input artifacts** from the **test workspace**. Original artifacts must remain intact and read-only; test code may only write to temporary directories, working copies, or dedicated test resources. Test results need to be bound to the digest of the tested artifact, the test suite version, and the execution environment. After testing, the pipeline must confirm the original artifact still has the same digest and promote only the exact verified content.

## 1. The Problem: Testing Can Invalidate Prior Verification

A verifiable build flow typically builds an artifact, computes its digest, generates provenance, and possibly signs the artifact. The next stage downloads the artifact, verifies signatures/provenance, and runs tests. If tests run directly on the artifact directory with write access, files can be altered after the verification step.

Typical scenarios:

- A test script updates a configuration file or binary in the build directory to suit the test environment.
- An integration test runs migrations or data-preparation tools that modify files inside the package.
- A test plugin creates files alongside the binary and overwrites same-named files due to ambiguous search paths.
- The test harness extracts an artifact into a writable directory and inadvertently uses that directory as the release source.
- Pull-request-controlled test code intentionally modifies the artifact to inject a payload before upload.
- A background process continues running after tests finish and alters files before the publish step consumes them.
- Test reports or cleanup scripts overwrite manifests, checksum files, or metadata residing in the same artifact directory.

If a pipeline checks the digest only before testing and then publishes the directory after testing, it can release content different from what was verified. The cryptographic signature over the old digest remains mathematically valid, yet does not prove the modified file is the same artifact.

Example of a flawed sequence:

```text
Download artifact
    -> Verify signature and digest
    -> Run tests with write access to artifact directory
    -> Upload the same directory as release artifact
```

In this sequence, the test step sitting between verification and publishing has permission to alter the verified target. The pipeline can no longer guarantee that the final artifact equals the verified artifact.

## 2. Distinguishing Original Artifacts, Test Copies, and Test Results

Assign separate names and paths to three categories of data:

1. **Original artifact (verified input):** file/package/image received from a verified build; identified by digest; test writes prohibited.
2. **Test workspace:** a copy or extracted content from the original artifact; writable within test scope; deleted upon completion.
3. **Test evidence:** reports, sanitized logs, results, test suite version, and metadata; stored separately and bound to the artifact digest.

| Data | Recommended Access Permissions | Lifecycle |
|---|---|---|
| Verified original artifact | Read-only for the test job; test processes cannot alter it | Preserved unchanged until promotion or retention expiry |
| Test copy | Read/write for test processes inside sandbox | Created fresh per run; deleted after tests |
| Test fixtures and sample data | Read-only where possible; mutable data placed in a separate directory | Exists only in test workspace or ephemeral test services |
| Test reports | Written to a dedicated output directory; not shared with artifact directory | Uploaded separately after checking format and source |
| Digest/provenance/signature | Read-only; stored separately or in an evidence store | Bound to the specific artifact; cannot be overwritten by tests |
| Cache | Partitioned by artifact, test suite, and trust level | Never used as release source unless verified |

Never place reports, temporary files, or logs alongside original artifacts if a subsequent step uses recursive directory uploads. Separating paths reduces the risk of accidentally bundling test files into release packages or replacing original files with modified copies.

## 3. Verifying Artifacts Before Testing

Before running tests, the pipeline must identify the exact artifact to be tested and its origin.

Checks typically required:

- Source repository and revision that produced the artifact.
- Workflow/run ID and job that built the artifact.
- Digest of the downloaded file or image.
- Signature or attestation if required by the release process.
- Provenance identifying builder, source, build parameters, and materials.
- Security gate results corresponding to the exact digest/revision.
- Allowed artifact type, format, and paths.

Do not trust filenames or artifact names alone. Names like `release.zip`, `latest`, or `build-123` do not uniquely identify content. Use cryptographic digests as content identifiers and verify digests using trustworthy evidence sources. For container images, use digests instead of movable tags. For multi-file packages, verify the archive digest before extracting and record manifest/file-tree digests via an appropriate procedure.

Example verifying an archive before testing:

```bash
set -euo pipefail

ARTIFACT="incoming/release.tar.gz"
EXPECTED_SHA256="<EXPECTED_SHA256_FROM_TRUSTED_BUILD_RECORD>"

printf '%s  %s\n' "$EXPECTED_SHA256" "$ARTIFACT" | sha256sum --check --status
mkdir -p verified-input
install -m 0444 "$ARTIFACT" verified-input/release.tar.gz
chmod 0555 verified-input
chmod 0444 verified-input/release.tar.gz
```

`EXPECTED_SHA256_FROM_TRUSTED_BUILD_RECORD` is a placeholder; the expected value must come from verified provenance/attestation or an authenticated build record channel, not from the same untrusted input directory. The example uses GNU `sha256sum` and Unix permissions; on other platforms, use equivalent tools and appropriate ACLs. File permissions are only one layer of defense; ensure the test-running user cannot change ownership, remount directories, or write via another path.

If the artifact is a container image, verify the digest of the pulled image and configure the runtime to execute that exact digest. Do not re-pull by tag after testing and assume the content matches what was tested.

## 4. Keeping Original Artifacts Read-Only

Original artifacts should be placed where test processes only have read permissions. Implementation depends on OS, runner, and storage platform.

Common options:

- Mount the artifact directory into a container in read-only mode.
- Set read-only ACLs/permissions for the test user while keeping administrative privileges with a trusted orchestrator process.
- Use object storage with read-only access for the test job, granting no write/delete permissions.
- Use read-only volumes or immutable snapshots.
- Keep artifacts in a digest-addressed store and download a fresh copy for each test run.
- Separate the test service account from accounts with publish or artifact store admin permissions.

Example container receiving a read-only artifact and writing reports to a separate area:

```bash
docker run --rm \
  --user 10001:10001 \
  --read-only \
  --cap-drop=ALL \
  --security-opt=no-new-privileges:true \
  --network=none \
  --mount type=bind,src="$PWD/verified-input",dst=/artifact,readonly \
  --mount type=bind,src="$PWD/test-output",dst=/test-output \
  registry.example.com/test-runner@sha256:<APPROVED_TEST_IMAGE_DIGEST> \
  /opt/tests/run.sh /artifact/release.tar.gz /test-output
```

The image digest in the example is a placeholder and must be pinned to an approved image. `--network=none` suits tests needing no external services; if databases or test APIs are needed, provide an isolated network reaching only test endpoints. Never mount the Docker socket, secret stores, or workspaces of other jobs. The test runner image itself is also a component that must be verified and kept updated.

A read-only mount prevents processes from writing through that mount, though it does not prevent them from creating a modifiable copy elsewhere. That is acceptable if the copy remains inside the test workspace and cannot become the release artifact without separate verification. What matters is that the publish step references the original artifact by digest rather than taking the test workspace directory.

## 5. When Tests Must Extract or Modify State

Many test types need to write data. Applications may write caches, create database files, update runtime files, emit logs, or run migrations. This is not a reason to open write access on the original artifact.

Instead, create a fresh workspace from the verified artifact:

1. Verify the digest of the archive or image.
2. Keep the original in a read-only directory.
3. Extract/copy into a dedicated test directory.
4. Run tests on the copy or mount the artifact into a read-only runtime.
5. Place temporary files, databases, caches, and reports in a separate writable area.
6. After testing, delete the workspace and temporary resources.
7. Recompute the original artifact's digest and confirm it is unchanged.
8. Publish/promote the original by its verified digest.

Example:

```bash
set -euo pipefail

SOURCE="verified-input/release.tar.gz"
TEST_ROOT="test-workspace"
REPORT_ROOT="test-output"
EXPECTED_SHA256="<EXPECTED_SHA256_FROM_TRUSTED_BUILD_RECORD>"

mkdir -p "$TEST_ROOT" "$REPORT_ROOT"
tar -xzf "$SOURCE" -C "$TEST_ROOT"

# Application code and tests run on the copy inside TEST_ROOT.
./ci/run-integration-tests.sh "$TEST_ROOT" "$REPORT_ROOT"

# Original artifact must still match the verified digest.
printf '%s  %s\n' "$EXPECTED_SHA256" "$SOURCE" | sha256sum --check --status
```

The example script assumes the archive has been format-checked and extracted inside a sandbox. When processing untrusted archives, guard against path traversal, anomalous symlinks/hardlinks, oversized files, and excessive file counts. Do not extract archives directly into release workspaces or paths capable of overwriting system files. Test scripts should receive only paths to the copy and report directory, never writable paths to original artifacts.

If tests require running the application from the archive without modifying files, mount extracted contents read-only and redirect all runtime state to a separate directory. For database migrations, create temporary databases or isolated schemas; never use production databases and never save test state into artifacts.

## 6. Separating Test Runner Permissions from Release Permissions

Test code is often complex and can originate from repositories or dependencies. Therefore, test jobs must not receive publish, signing, or deploy permissions simply because they inspect artifacts.

An appropriate separation:

| Job | Artifact Access | Credentials | Output |
|---|---|---|---|
| Verify input | Read artifact and provenance | No application secrets needed | Digest/signature verification result |
| Test | Read original artifact; write test workspace/reports | No publish/deploy credentials | Test evidence bound to digest |
| Gate evaluation | Read reports and metadata | Policy read access if needed | Pass/fail decision |
| Publish | Read exact verified artifact; write target registry | Narrow write token or OIDC role | Artifact published by digest |
| Deploy | Read artifact published by digest | Corresponding environment role | Deployment record |

Do not reuse registry-write tokens for test jobs. Do not grant `id-token: write` to test jobs if tests do not call external services via workload identity. If tests require a supporting service, use a dedicated identity scoped exclusively to test resources, not a release role.

Test runners also must not share writable workspaces or caches with publish runners. If a test runner is compromised, an attacker must not be able to alter files in the release workspace or tamper with the runner agent. Prefer ephemeral runners for testing untrusted code and destroy them upon completion.

## 7. Test Code Is Also an Input to Control

Test code is not inherently more trustworthy than application code. Test suites can be modified in pull requests, test packages can have lifecycle hooks, test plugins can execute external code, and fixture data can contain crafted payloads.

Before running tests on a verified artifact, verify:

- From which repository/ref and revision does the test suite originate?
- Who has permission to modify test scripts, test runner images, and plugins?
- Do tests execute third-party actions or dependencies?
- Do tests require secrets, network access, or filesystem write permissions?
- Can tests reach original artifacts through an alternate path or mount?
- Can tests write caches, outputs, reports, or files consumed by subsequent jobs?
- Can tests spawn background processes or persist after the job completes?

If test code originates from a pull request, execute it in an isolated runner/VM without release secrets and without write access to original artifacts. If the test suite must be trusted for release decisions, protect test files with appropriate reviews and record the test suite revision in test evidence.

A `PASS` test result is only meaningful when you know exactly which test suite ran against which artifact in which environment. If test scripts can be altered without recording revisions, test evidence becomes hard to audit.

## 8. Protecting Artifacts When Testing via Containers or VMs

Containers and VMs help create isolated test environments, provided read-only boundaries around original artifacts are preserved.

**Containers:** mount artifacts read-only, use a read-only root filesystem when feasible, run as an unprivileged user, drop unneeded capabilities, limit processes/CPU/memory, and mount only a writable report directory. Never expose container sockets or mount broad writable host workspaces.

**VMs:** download artifacts by digest into the guest, keep originals on read-only volumes or strictly permissioned files; do not share writable host directories. Tests can create copies on ephemeral guest disks. Destroy the guest/disk after the job and retain the original artifact in an immutable store.

**Process sandboxes:** if tests run directly on a host, use dedicated users, ACLs/permissions, sandbox policies, and separate directories. Never run under the same UID as the agent or credential-holding processes. This provides weaker isolation than VMs and must be evaluated against your threat model.

Do not assume a tool's snapshot or read-only flag automatically secures every path. Check symlinks, bind mounts, hardlinks, ownership, processes with root/admin privileges, and access paths to object storage. If the test runner can modify ACLs or remount volumes, separate administrative privileges from test processes.

## 9. Verifying Digests Before and After Testing

A key check is recomputing the original artifact's digest after tests finish. The post-test digest must equal the pre-test verified digest. This is a tamper-detection check; it does not replace read-only permissions and does not prove tests did not affect copies or other environments.

Minimal procedure:

```text
1. Receive artifact and provenance from a trusted source.
2. Verify signature/provenance and expected digest.
3. Place original artifact in a read-only location.
4. Run tests on a copy or read-only mount.
5. Collect test reports in a separate location.
6. Recompute the original artifact's digest.
7. If digest changed: fail pipeline, do not publish, preserve evidence for investigation.
8. If digest unchanged and test gate passes: promote the exact original artifact by digest.
```

If the artifact is a multi-file directory, define a stable digest calculation for the file tree: normalize path order, required metadata, symlinks, and permissions using a defined rule. A simpler approach is packaging into an immutable archive and verifying the archive digest. For OCI images, use registry-standard manifest/layer digests and maintain digest references across every step.

Do not verify digests against a checksum file sitting beside the artifact if that file can also be modified by the same job. Expected values must come from authenticated build records/provenance or trusted storage. Comparison results should be logged to audit records and linked to the run ID.

## 10. Binding Test Results to the Exact Artifact

Test evidence must explicitly identify the tested target. Storing only `tests-passed=true` prevents teams from proving that result applies to the artifact being released.

Fields to include:

- Artifact digest and artifact type.
- Repository, source commit SHA, and build run ID.
- Verified provenance/attestation reference.
- Test suite repository/ref/commit or immutable version.
- Test runner image digest and critical environment configuration.
- Versions of test framework, plugins, and test dependencies.
- Run timestamp, job ID/run ID, and individual gate results.
- Digest of test report or immutable evidence storage location.
- Pass/fail decision and policy version.

Illustrative metadata example:

```json
{
  "subject": {
    "name": "payments-api-release.tar.gz",
    "digest": {
      "sha256": "<VERIFIED_ARTIFACT_DIGEST>"
    }
  },
  "source": {
    "repository": "acme/payments-api",
    "commit": "<SOURCE_COMMIT_SHA>",
    "buildRun": "build-4821"
  },
  "test": {
    "suiteRevision": "<TEST_SUITE_COMMIT_SHA>",
    "runnerImage": "registry.example.com/ci-test@sha256:<TEST_IMAGE_DIGEST>",
    "result": "passed",
    "policyVersion": "release-gates-v4"
  }
}
```

Values in the example are placeholders. This is conceptual metadata, not a standard attestation schema. In real systems, use platform-supported attestation formats and signatures; sign or store results using an appropriate identity. Test evidence must be protected from modification by the test job after completion.

If tests run on an extracted copy, evidence must still point to the original archive's digest and record how the workspace was created. If tests legitimately transform the artifact per business requirements, the transformed result must be treated as a new artifact: compute a new digest, create new build/provenance records or an attestation clearly linking input and transformation. Never refer to a modified copy as the same originally verified artifact.

## 11. Promoting Only the Exact Tested Artifact

After tests pass, the pipeline must release the exact object that was verified and tested. Do not rebuild, re-pull by tag, or repackage from the test workspace and assume identical content.

Safe promotion procedure:

1. Keep the original artifact in an immutable store or directory addressed by digest.
2. Confirm the post-test digest is unchanged.
3. Confirm test evidence references the exact digest and test suite revision.
4. Evaluate security gates and approvals per policy.
5. Publish/copy the artifact by digest without relying on movable tags.
6. After publishing, verify the digest at the destination registry.
7. Record registry URI, digest, provenance, test evidence, and deployment reference.

If renaming or adding tags is necessary, those operations must point to the exact same digest. Do not recreate an image or archive from the test workspace just to attach metadata. If the workflow requires modifying package metadata, treat it as a new artifact and re-run verification/testing per policy.

## 12. Example Workflow Separating Verification, Testing, and Publishing

The GitHub Actions example below illustrates boundaries among verification, test, and publish jobs. Action SHAs are placeholders requiring replacement with full reviewed commit SHAs. Artifact storage, signatures/provenance, and runner groups must be configured according to your actual platform.

```yaml
name: verify-test-promote

on:
  workflow_dispatch:

permissions: {}

jobs:
  verify-input:
    runs-on: [self-hosted, trusted-readonly]
    permissions:
      contents: read
      actions: read
    steps:
      - name: Download artifact by run reference
        uses: actions/download-artifact@<APPROVED_FULL_COMMIT_SHA>
        with:
          name: release-candidate
          path: incoming/
      - name: Verify provenance and digest
        run: ./ci/verify-artifact.sh incoming/release.tar.gz
      - name: Store verified input
        run: ./ci/store-by-digest-readonly.sh incoming/release.tar.gz

  test-artifact:
    needs: verify-input
    runs-on: [self-hosted, ephemeral-test]
    permissions:
      contents: read
    steps:
      - name: Fetch verified artifact read-only
        run: ./ci/fetch-verified-by-digest.sh --read-only test-input/
      - name: Run isolated tests
        run: ./ci/run-tests-on-copy.sh test-input/release.tar.gz test-output/
      - name: Check original digest unchanged
        run: ./ci/verify-original-digest.sh test-input/release.tar.gz
      - name: Upload test evidence separately
        uses: actions/upload-artifact@<APPROVED_FULL_COMMIT_SHA>
        with:
          name: test-evidence
          path: test-output/

  publish:
    needs: [verify-input, test-artifact]
    runs-on: [self-hosted, release-publisher]
    environment: release
    permissions:
      contents: read
      packages: write
      id-token: write
    steps:
      - name: Fetch original artifact by verified digest
        run: ./ci/fetch-original-by-digest.sh release-input/
      - name: Verify test evidence and digest
        run: ./ci/verify-test-evidence.sh release-input/ test-evidence/
      - name: Publish original artifact by digest
        run: ./ci/publish-by-digest.sh release-input/
```

This is an architectural example, not a workflow usable as-is. Ensure `store-by-digest-readonly.sh` stores the artifact in a repository writable only by trusted jobs; the test job only reads the stored object; the publish job retrieves the exact same object by digest. The `verify-*` scripts must validate signatures/provenance, digest, run ID, commit SHA, and policy, not merely check file existence. Test evidence must be authenticated and bound to the original digest. If artifacts pass through the GitHub Actions artifact service, verify source run and digest because artifact names alone are not proof of origin.

`permissions` in the example govern GitHub Actions token scopes; external object storage or registry permissions must be restricted separately. The test job holds neither `packages: write` nor `id-token: write`, while the publish job receives those permissions only after preceding jobs complete. The `release` environment needs required reviewers and branch/tag restrictions configured in the platform.

## 13. Handling Artifact Modification During Testing

If the post-test digest differs from the pre-test digest, the pipeline must treat this as an integrity failure. Do not automatically update expected digests to the new value and do not proceed to publish.

Investigation steps:

1. Halt publish/promotion and preserve logs, run ID, runner ID, and artifact references.
2. Determine whether the original artifact was genuinely mounted read-only.
3. Inspect ownership, ACLs, symlinks, hardlinks, mounts, and administrative privileges of test processes.
4. Identify which process wrote the file; check for lingering child or background processes.
5. Compare file trees/digests to determine the scope of changes.
6. Check whether test scripts, plugins, dependencies, or runner images changed unexpectedly.
7. Isolate the runner if compromise is suspected; revoke credentials the job could have accessed.
8. Re-fetch the original artifact from a trusted store by verified digest; never use the altered copy.
9. Re-run tests in a clean environment after remediation.
10. Document root cause and adjust policies to prevent recurrence.

If the modification is valid test behavior, still isolate it from the original artifact. For example, if tests must update a database or generate caches, redirect those changes into separate databases/schemas or temporary directories. If the product requires a post-build transformation step, model that step as a build/transform stage with distinct input/output digests, provenance, and testing.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Verifying digest then testing on a writable directory | Tests can alter content after verification | Keep original artifact read-only and test on a copy |
| Publishing from the test workspace directory | May release files modified by tests | Publish original object by verified digest |
| Placing reports in the artifact directory | Recursive upload can mix reports into the package | Separate artifact and test evidence directories |
| Sharing publish tokens with test jobs | Test code can write to registry or alter releases | Separate permissions and identities per job |
| Trusting tags or artifact names | Tags/names can point to different content | Use digests and verify source run |
| Not checking digest after testing | Fails to detect tampering with original artifact | Compare before/after digests and fail on mismatch |
| Running PR test code on release runners | Tests can access privileged credentials or workspaces | Separate test runners, no secrets, sandbox/VM |
| Mounting read-only while test has host admin rights | Processes can alter mounts/ACLs or access alternate paths | Separate admin privileges, dedicated runners/VMs, verify actual mounts |
| Recording only `tests-passed=true` | Unknown which artifact tests ran on | Bind digest, source revision, test suite, and runner into evidence |
| Rebuilding after tests pass | Released artifact may differ from tested artifact | Promote exact tested digest; if rebuilding, re-test |

## 15. Checklist for Running Tests Without Modifying Verified Artifacts

- [ ] Artifact has signature/provenance and digest verified from a trusted source before testing.
- [ ] Original artifact is stored by digest and kept read-only to test processes.
- [ ] Test workspace, fixtures, databases, caches, and reports have separate paths.
- [ ] Tests execute under an identity with no publish, sign, or deploy permissions.
- [ ] Test code, plugins, and dependencies are controlled by trust level; PR code runs in isolated runners/VMs.
- [ ] Containers/VMs do not mount host sockets, credential stores, or writable release workspaces.
- [ ] Input artifacts are mounted read-only; all runtime changes go into copies or temporary resources.
- [ ] Network and secrets are scoped to the task; OIDC/publish credentials are omitted from test jobs unless needed.
- [ ] Original artifact digest is recomputed after testing and must match the initial digest.
- [ ] Test evidence records artifact digest, source commit, test suite revision, runner image, and run ID.
- [ ] Reports are stored separately and validated for schema/origin before serving as security gates.
- [ ] Publish job retrieves original artifact by digest rather than using test workspaces or movable tags.
- [ ] Digest at destination registry is verified after publishing.
- [ ] On digest change, pipeline halts publishing and triggers runner investigation/isolation procedures.

Testing only validates the right artifact when tested content is not altered unintentionally during execution. Keeping original artifacts immutable, running test code in isolated environments, storing reports separately, and binding evidence to digests enables pipelines to prove that the published artifact is the exact verified artifact that passed security gates. This is a critical pillar of verifiable builds: proving not only where an artifact came from, but ensuring that content remains intact through testing and release.
