# Matching Package Versions Against Source Code and Test Evidence

A build can originate from the right commit and still produce a deployment package that does not match the tested candidate. For example, a pipeline builds an image from commit A and runs tests successfully; later, someone rebuilds from the same commit using changed dependencies, different build arguments, or a different builder. The new image may carry the same version label, yet its contents and behavior are no longer guaranteed to match the tested image.

Before deployment, you must prove the link between **source code**, **the build process**, **the artifact**, and **test evidence**. The goal is to confirm that the package about to enter the target environment is the exact package built from approved source, has traceable provenance, has passed required checks, and has not been replaced after testing.

## 1. Distinguishing Source Code, Versions, and Artifacts

These concepts are related, but they represent different things:

- **Source code:** content managed in a version control system, including code, build scripts, dependency manifests, and required resources.
- **Commit:** identifies a specific snapshot of a repository at a point in time. A commit identifies the source state, but it does not fully describe the environment and tooling that produced the artifact.
- **Version or tag:** a human-readable label such as `4.8.0`, `v4.8.0`, or `release-2026-12`. Labels help humans recognize releases, but they can be reassigned if the process does not enforce immutability.
- **Build:** the process of transforming source together with dependencies, compiler, build scripts, and parameters into an output.
- **Artifact:** the actual deployable package, such as a binary, package, container image, chart, or static bundle.
- **Digest or checksum:** a hash value computed from the artifact's contents to identify the exact data.
- **Build provenance:** information about the source, builder, process, and inputs that produced the artifact.
- **Test evidence:** test results tied to a specific candidate, including test scope, version, environment, and outcome.

One commit does not equal one unique artifact. The same source can produce different outputs if dependencies, compiler, build flags, base image, package fetch timing, or input variables change. Therefore, a commit is part of the build identity; the digest identifies the actual artifact contents.

## 2. Building a Traceability Chain

Before deploying, you need to link the following steps into a verifiable chain:

~~~text
Approved repository and commit
          |
          v
Defined build pipeline and builder
          |
          v
Artifact created
          |
          +----> Version / digest
          |
          +----> Build provenance / attestation
          |
          v
Testing and security scanning on candidate
          |
          v
Test evidence bound to the exact digest
          |
          v
Release record and promotion decision
          |
          v
Deploy the exact verified artifact
~~~

Each link in the chain needs a corresponding identifier or piece of evidence:

| Link | Information to record | Question to answer |
|---|---|---|
| Source | Repository, commit SHA, branch/tag, working tree state | Which source was approved? |
| Build | Pipeline run ID, builder, toolchain, build parameters | Who or which system created the artifact, and through which process? |
| Dependencies | Lockfile, package versions, base image digest | Which inputs did the build use? |
| Artifact | Name, version, registry/path, digest | Which specific package was produced? |
| Integrity | Checksum and/or signature | Are the contents intact and from a trusted source? |
| Provenance | Attestation about source and build | Did the artifact actually originate from the declared source/build? |
| Tests | Test run, suite, environment, result, artifact digest | Which checks did the specific candidate pass? |
| Promotion | Target environment, timestamp, approver/approval workflow | Which candidate is permitted to move forward? |

If any link is missing, clearly document what has not been verified. Do not infer the source solely from a package filename, nor infer test evidence from a commit with the same ID.

## 3. Identifying the Source Used to Build

A commit SHA is a more precise identifier than a branch or tag name. A branch like `main` or a tag like `latest` can point to different commits at different times. A release record should store the full commit SHA and the specific repository.

Common source checks include:

~~~bash
git rev-parse HEAD
git status --short
git show --no-patch --format=fuller HEAD
~~~

These commands inspect the current commit, uncommitted changes, and commit metadata. If the build requires a clean working tree, the pipeline must verify that condition before creating an artifact. If the process intentionally introduces generated files or patches into the build, those additional inputs must be recorded in provenance.

Also verify:

- The build was produced from the approved repository and commit, not another checkout.
- Submodules are pinned to deterministic commits.
- Git LFS or external repository assets were fetched at the right version.
- Generated code, schemas, or asset files were produced from recorded inputs.
- The build does not silently pull source from unpinned branches or dependencies.
- The commit contains no local changes outside the approved process.

A version name in package metadata may be generated from a tag or pipeline variable. It is useful for display, but it does not replace the commit SHA and provenance.

## 4. Verifying Artifact Integrity

An artifact can be altered during upload, copying, registry storage, caching, or download. Checksum verification confirms that the contents at two points match.

For example, with a package file:

~~~bash
sha256sum orders-api-4.8.0.tar.gz
~~~

The SHA-256 value must be compared against a checksum generated and stored from a trusted build source. If the checksum is downloaded alongside the artifact from an untrusted location, whoever replaces the artifact can also replace the checksum; in that case, the comparison does not prove origin.

For container images, use an immutable digest instead of a mutable tag. Example identifier:

~~~text
registry.example.com/orders-api@sha256:abc123... 
~~~

The string above only illustrates the format. When deploying, obtain the actual digest from the registry or build record and use that exact digest. A tag like `orders-api:4.8.0` is convenient for humans, but a registry may allow a tag to be repointed to a different image. The same tag does not guarantee the same contents.

Distinguish between:

- **Checksum:** detects whether contents differ from a reference copy.
- **Digital signature:** verifies that the artifact or statement was signed by an identity holding the corresponding key and has not been altered after signing.
- **Provenance attestation:** describes the source and build process that produced the artifact.
- **SBOM:** lists the software components and dependencies contained in the artifact.

These mechanisms complement one another. A checksum does not prove who created the artifact. A valid signature does not by itself prove the source is safe. Provenance does not by itself prove the application has no vulnerabilities. An SBOM helps identify components, but it must be combined with analysis results and vulnerability handling policies.

## 5. Verifying Signatures and Provenance

For signed artifacts, the verification process must check both the signature and the identity authorized to sign. Depending on the system, the identity may be a public key, certificate, workload identity, or pipeline identity.

A verification policy must define:

- Who or which pipeline is authorized to create signatures?
- Which keys or identities are trusted?
- Which digest is the signature bound to?
- Is the certificate still valid and does it have the expected identity/issuer?
- Did the attestation come from an accepted builder and workflow?
- Does the provenance point to the right repository, commit, and build process?
- Is there a policy rejecting artifacts without valid signatures or provenance?

Do not merely check that "a signature exists." You must verify that the signer is authorized to sign for that service and environment. A valid signature from an experimental pipeline does not necessarily satisfy production release policy.

Provenance typically records information such as source repository, commit, build definition, builder identity, dependencies, and build outputs. A standardized attestation can be verified using tools suited to the ecosystem. Store the attestation alongside the artifact or in a traceable, integrity-protected repository.

If provenance declares commit A while the release record requires commit B, the candidate must be blocked until the discrepancy is investigated and resolved. Do not edit release metadata to make the two values look like they match.

## 6. Ensuring Test Evidence Is Bound to the Right Artifact

A test result is only meaningful for the candidate it actually tested. A report saying "build 842 passed" is insufficient if you cannot determine which artifact digest build 842 produced and whether the tests ran against the source, binary, or image.

Test evidence should be linked at a minimum to:

- Artifact name and digest.
- Source commit and build run ID.
- Test run ID, timestamp, and pipeline.
- Test suite, test suite version, and test scope.
- Environment, configuration, and test data.
- Pass/fail results, skipped, flaky, or unexecuted tests.
- Failure reports, severity levels, and approved exceptions.
- Scanner, rule set, or policy version for security checks.
- The person or system that generated and confirmed the evidence.

Distinguish between types of checks:

| Check | Object typically tested | Evidence to link |
|---|---|---|
| Unit test | Source or compiled component | Commit, build run, and test run |
| Integration test | Built component with dependencies | Artifact digest, environment, and test result |
| End-to-end / smoke test | Application deployed in a test environment | Actual artifact digest in the environment and journey results |
| Performance test | Candidate running under a specific workload | Digest, resource configuration, load data, and measurement results |
| Security scan | Artifact, image, dependencies, or source | Digest/commit, scanner version, database/rule revision, and report |
| Compatibility test | Artifact against runtime, schema, or client versions | Digest and tested version matrix |

Unit tests on a commit provide important evidence of source logic, but they are not enough to prove the production image works properly. Integration and smoke tests must verify the actual packaged or deployed candidate. If an artifact is rebuilt after testing, even from the same commit, you must re-evaluate the evidence and rerun required checks on the new artifact.

## 7. Reading Test Results Properly

Do not look only at an overall green status. Inspect which test suites ran, which tests did not run, and which exceptions were accepted.

Points to check:

- Did required tests run against the exact candidate?
- Were any tests skipped due to configuration, timeout, or missing dependencies?
- Were flaky tests retried, and did the final result mask the initial failure?
- Were failing tests marked as known issues, and are those issues still within acceptable scope?
- Did coverage or the test suite change compared to the baseline?
- Did security scan results use a sufficiently up-to-date database/rule set?
- Have any exceptions, suppressions, or waivers expired?
- Did tests use representative data and cover critical edge cases?

A successful rerun does not automatically erase the significance of a prior failure. You must know whether the failure came from test infrastructure, flakiness, or a real application bug. Record retries and triage classifications so approvers understand the confidence level.

For performance tests, check environment configuration, request volume, concurrency, warm-up duration, and measurement window length. Results from a small test machine cannot represent production if topology and load differ significantly.

## 8. SBOM and Artifact Security Checks

A Software Bill of Materials (SBOM) is a list of software components inside an artifact, including direct and transitive dependencies depending on the tool. An SBOM helps teams know which packages are present so they can match them against vulnerability information, licenses, and supply chain requirements.

Before promotion, check:

- The SBOM was generated for the exact artifact digest.
- Dependency components and versions are adequately identified.
- The scanner uses a vulnerability database and rule set with a clear update timestamp.
- Findings are triaged by severity, exploitability, and actual exposure.
- Exceptions include rationale, approver, scope, and expiration date.
- The artifact is scanned after packaging to catch components introduced by the base image or build steps.

Do not treat raw vulnerability count as the sole criterion. A critical CVE may have no impact if the vulnerable component is never invoked on the execution path; a low-severity vulnerability may deserve attention if it exposes a sensitive access path. Policy must combine severity, exploitability, exposure, and organizational requirements.

An SBOM is a point-in-time snapshot of components when generated. Whenever dependencies or the base image change, generate a new SBOM and bind it to the new digest. Do not reuse an old image's SBOM for a new image just because the tag or display version looks the same.

## 9. Build Once and Promote the Same Artifact

A reliable process should build a candidate once and promote that exact same artifact across environments. Each environment supplies its own configuration, secrets, and permissions, while the artifact contents remain unchanged.

~~~mermaid
flowchart TD
    A["Approved commit"] --> B["Build pipeline"]
    B --> C["Artifact + digest + provenance"]
    C --> D["Unit / integration / security tests"]
    D --> E{"Evidence bound to exact digest and passing?"}
    E -- "No" --> F["Block candidate, investigate, or rebuild"]
    E -- "Yes" --> G["Promote same digest"]
    G --> H["Staging / pre-production"]
    H --> I["Smoke tests and rehearsal"]
    I --> J{"Release gate passed?"}
    J -- "No" --> K["Halt promotion"]
    J -- "Yes" --> L["Production deploy exact digest"]
    L --> M["Post-deployment verification"]
~~~

If you need to modify source or build parameters, create a new artifact with a new digest and rerun required checks. Never overwrite an already-verified artifact with a different file while keeping the same version name.

Environment-specific configuration should be supplied separately. If a build bakes a staging endpoint into a binary and then rebuilds to substitute the production endpoint, those are two different artifacts and require separate evidence. Externalized configuration design allows keeping the exact same artifact across promotion stages.

## 10. Release Gate Before Allowing Deployment

A release gate is a set of mandatory conditions that must pass before a candidate can advance to the next environment. Gates should be predefined, automatable, and have clear owners for exceptions.

An artifact gate may include:

1. Source repository and commit match the approved change record.
2. The build pipeline belongs to a trusted builder/workflow and completed successfully.
3. The artifact digest matches the digest in the build record.
4. Signature and provenance are valid per policy.
5. An SBOM is available and the security scan meets thresholds.
6. Required tests ran on the candidate or have properly linked evidence.
7. There are no unresolved release-blocking defects.
8. Exceptions have an approver, scope, and expiration date.
9. The candidate in the release record matches the digest configured for deployment.

If any critical condition cannot be verified, the status should be blocked or pending evidence. Never flip it to pass simply because the overall pipeline shows green or the version label looks right.

### Example Release Manifest

A release manifest can store non-sensitive metadata as follows:

~~~yaml
service: orders-api
release_version: "4.8.0"
source:
  repository: "example/orders-api"
  commit: "0123456789abcdef"
build:
  pipeline_run: "build-842"
  builder: "trusted-ci"
artifact:
  type: "oci-image"
  reference: "registry.example.com/orders-api@sha256:..."
  digest: "sha256:..."
  signature_status: "verified"
  provenance_status: "verified"
tests:
  unit: "passed"
  integration: "passed"
  smoke: "passed"
  security_scan: "passed"
  evidence_artifact_digest: "sha256:..."
promotion:
  target_environment: "staging"
  decision: "approved"
~~~

The values in the manifest are illustrative examples. In a real system, the digest, repository, build run, and statuses must come from pipeline and registry outputs. The `evidence_artifact_digest` field must match the artifact digest; otherwise, the test evidence does not prove the candidate being promoted.

Do not put secrets or tokens into the manifest. Credentials must be provisioned through a secret manager or workload identity at deployment time.

## 11. Handling Pre-Deployment Discrepancies

Common scenarios:

| Discrepancy | Risk | Appropriate action |
|---|---|---|
| Commit in release record differs from provenance | Cannot prove which source built the artifact | Block promotion and trace back the build record |
| Tag matches, but digest differs from tested candidate | Tag may have been modified or repointed to another image | Use the verified digest; investigate the overwrite |
| Checksum mismatch | Artifact may be corrupted or tampered with | Do not deploy; re-download from a trusted source and verify |
| Invalid signature or unauthorized signer | Cannot verify release origin | Block and inspect identity, keys, and policy |
| Missing provenance or builder mismatch | Incomplete provenance chain | Rebuild via a trusted pipeline |
| Test report belongs to a different digest | Candidate lacks matching test evidence | Rerun tests on the artifact intended for deployment |
| Stale security scan or missing SBOM | Incomplete visibility into components and vulnerability status | Generate SBOM and rescan the candidate |
| Artifact rebuilt after testing | Old evidence is no longer bound to the new contents | Assign new digest and rerun required gates |
| Expired security exception | Candidate no longer complies with policy | Renew per policy or remediate vulnerability before promotion |

When a discrepancy is detected, preserve logs and metadata for investigation. Never edit the release manifest directly just to make a candidate appear to match. If a rebuild is necessary, create a new record to preserve the history of the previous candidate.

## 12. Pre-Deployment Verification Checklist

Before allowing deployment, confirm:

- [ ] Repository and commit match the approved change.
- [ ] Working tree status and additional build inputs are recorded.
- [ ] Dependencies, toolchain, base image, and build parameters are traceable.
- [ ] The build was produced by a trusted pipeline and builder.
- [ ] The artifact has a defined version and digest.
- [ ] Checksum or digest matches across the build record, registry, and release manifest.
- [ ] Signature and provenance are verified according to policy.
- [ ] The SBOM is bound to the right artifact and the security scan is still valid.
- [ ] Test evidence explicitly identifies the artifact digest that was tested.
- [ ] Required tests ran; skipped tests, flaky tests, and exceptions are explained.
- [ ] Smoke tests or integration tests verified the packaged candidate.
- [ ] The digest in the release record matches the digest to be deployed.
- [ ] The same artifact is promoted across environments; configuration is supplied separately.
- [ ] Pass/block decisions and approvers are recorded.

Matching package versions against source code and test evidence ensures that a deployment candidate is traceable, integrity-verified, and tied to actual check results. When source, build, artifact, digest, provenance, and test evidence form a consistent chain, teams can deliver the exact verified package to the target environment and catch discrepancies before they become production incidents.
