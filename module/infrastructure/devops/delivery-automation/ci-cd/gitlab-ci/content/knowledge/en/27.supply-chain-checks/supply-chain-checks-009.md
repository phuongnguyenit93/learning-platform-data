# Do Not Treat a Green Pipeline as Absolute Proof of Product Security

A green GitLab CI/CD pipeline indicates that the jobs created in that pipeline succeeded according to their configuration and runtime conditions. It does not prove that every component in the product is secure, that all required checks ran, that the artifact was built purely from reviewed source code, or that the production environment is operating securely.

Pipelines check only what the team configured, the inputs tools recognize, and the conditions jobs actually execute. A check can be skipped by `rules`, run against incomplete data, use an outdated vulnerability database, or miss an unsupported dependency type. Runners, pipeline configurations, package registries, and artifacts are all part of the supply chain; if any link is tampered with, test results may no longer represent the released product.

Therefore, a green status is a useful operational signal, not a complete guarantee. Release decisions require additional evidence covering artifact origin, composition, integrity, and identity, combined with pre-deployment verification policies.

## 1. What Does a Green Pipeline Actually Prove?

GitLab builds a pipeline graph from the configuration at the chosen ref/commit, then runs jobs matching `rules`, `needs`, stages, manual conditions, and access permissions. Pipeline status aggregates the states of the jobs and dependencies GitLab instantiated.

A green pipeline generally indicates:

- Required jobs were created and completed successfully per configuration.
- Scripts exited with success codes as interpreted by the Runner and shell.
- Job dependencies within the pipeline were satisfied.
- Job-generated reports were uploaded if configured and upload succeeded.
- Declared pipeline conditions allowed the pipeline to finish successfully.

A green pipeline does not automatically prove:

- All security or testing checks were configured.
- Skipped, manual, `allow_failure`, or uncreated jobs were verified.
- Scanners inspected every file, dependency, or target architecture of the product.
- Advisory databases knew every vulnerability or malicious package.
- Runners, build images, dependencies, includes, and caches were trustworthy.
- The deployed artifact is the exact artifact that was tested.
- The artifact remained unmodified after build.
- Production environments, secrets, access controls, and runtime services are secure.

| Pipeline Observation | What Can Be Concluded | What Cannot Yet Be Concluded |
|---|---|---|
| Green unit tests | Executed tests reported no failures. | Absence of bugs in untested branches or at runtime. |
| Green dependency scan | Scanner completed for the configured scope and provided inputs. | Absence of malicious packages or undisclosed vulnerabilities. |
| Green container scan | Scanned image had no findings above the job's configured threshold. | Image is immune to all attacks or matches the image that will deploy. |
| Green secret detection | Scanner reported no secrets within supported scope and rules. | Absence of secrets in logs, artifacts, caches, runtime variables, or unrecognized formats. |
| Successful build | Toolchain produced an output. | Output came from trusted source, toolchain, and dependencies. |
| Successful deploy | Deployment command finished as reported by the script. | Application is free of business logic, configuration, or runtime flaws. |

A job can succeed because a script found no errors, because inputs lacked scannable content, or because scanner failures were treated as warnings. Always inspect logs, reports, and job conditions before treating a green status as proof.

## 2. The Supply Chain Has Multiple Trust Boundaries

Products are assembled from many components beyond application source code:

~~~mermaid
flowchart TD
    A["Source code, commit, review"] --> B["CI configuration and includes"]
    B --> C["Dependencies, package sources, build tools"]
    C --> D["Runner, executor, secrets, cache"]
    D --> E["Build and test"]
    E --> F["Artifact, image, package"]
    F --> G["SBOM, provenance, signature"]
    G --> H["Registry and release gate"]
    H --> I["Deploy to staging/production"]
    I --> J["Runtime, data, identity, and network"]
~~~

Every arrow represents a control point. For example:

- Source code can change after review or via misconfigured branch protection.
- CI files can pull an external template that was modified.
- Package managers can download an unintended package of the same name from an untrusted registry.
- Runners can be compromised, use altered build images, or retain leftovers from prior jobs.
- Caches can hold outputs mismatched with the current commit or leak across trust boundaries.
- Registries may allow tag overwrites or delete older images.
- Deployment jobs may fetch an artifact different from the tested artifact.
- Runtimes may suffer misconfigurations, secret leaks, or newly disclosed vulnerabilities after release.

A trustworthy supply chain verifies each boundary and preserves evidence so artifact consumers can validate it.

## 3. Common Reasons a Green Pipeline Creates a False Sense of Security

### 3.1. Jobs Do Not Run Yet the Pipeline Stays Green

GitLab evaluates only the jobs instantiated in the pipeline. A job may not appear because:

- `rules` or `workflow:rules` did not match the pipeline source, branch, or `changes` condition.
- The job is configured as `when: manual` and has not been triggered by an authorized user.
- The job was excluded by `include` conditions or control variables.
- Scanners only run on the default branch while changes sit on another branch.
- Child pipelines were not triggered, or trigger jobs did not wait for downstream status.

Additionally, jobs with `allow_failure: true` can fail without failing the pipeline. This setting is useful for experimental checks or warnings, yet must not be used on mandatory gates intended to block releases on failure.

When reviewing pipelines, inspect executed, skipped, manual, and allowed-to-fail jobs rather than looking only at overall color.

### 3.2. Scanners See Only the Data Provided

Dependency scanners require supported lockfiles, dependency graphs, or manifests. If a repository lacks lockfiles, uses multiple package managers, or fetches dependencies inside custom scripts, coverage may miss components.

Container scanning and dependency scanning cover different scopes. Dependency scanning analyzes application dependencies identified via lockfiles/graphs; container scanning inspects components inside an image, typically OS packages and image layers. Neither scan completely replaces the other.

Scanners may miss:

- Malicious packages lacking advisories or detection rules.
- Dependencies loaded dynamically at runtime or in scripts untracked by analyzers.
- Business logic flaws, misconfigurations, or authorization bugs.
- Secrets that are encrypted, concatenated at runtime, or exfiltrated after job execution.
- Components outside supported directories, lockfiles, or file types.

Zero findings only means zero findings within the scope scanned by that tool.

### 3.3. Vulnerability Databases Change Over Time

A dependency may have no CVE or advisory when the pipeline runs. Days later, a vendor may disclose a vulnerability or flag a package as malicious. Historical pipelines do not automatically re-run when advisory databases update.

SBOMs enable re-checking dependencies when new advisories appear if the platform supports continuous vulnerability scanning. That is why SBOMs must be retained and bound to the exact released artifacts.

### 3.4. Source Was Reviewed, Yet the Pipeline Itself Can Change

`.gitlab-ci.yml`, included files, CI/CD components, build scripts, and Dockerfiles all influence build output. If a pipeline fetches templates from a mutable branch, subsequent runs may execute different logic even when application source code is unchanged.

Protect pipeline changes with merge request reviews, `CODEOWNERS`, or equivalent approval rules. Pin includes and components to managed tags or commits. For remote includes, consider verifying integrity using SHA-256.

### 3.5. Untrusted Runners or Caches

Jobs execute repository-supplied code. If a Runner is shared across projects of different trust levels, a malicious job could attempt to read files, sockets, caches, or leftover data from prior jobs when executors are not properly isolated.

Caches speed up pipelines but are not proof of artifact provenance. Never share caches between fork pipelines and release pipelines holding secrets or registry write access. Isolate cache keys by trust boundary, restrict write permissions, and avoid letting release builds depend on unverified caches.

### 3.6. Tags Do Not Identify Artifact Contents

Container tags such as `latest`, `stable`, or even commit tags can be overwritten if the registry permits it. Testing by tag and later deploying by tag risks pulling two different images.

Record the image digest after pushing and use that digest for scanning, testing, signing, staging, and production. Digests identify image contents; tags are merely pointers to digests.

### 3.7. Testing Environments Differ from Production

Staging may use mock data, different secrets, looser network rules, or simpler configurations. Passing staging tests does not guarantee identical conditions in production. Releases also depend on IAM, network policies, database schemas, feature flags, TLS, runtime configs, and deployment permissions.

Pipelines must connect to post-deploy health checks, smoke tests, monitoring, and rollback workflows.

## 4. Distinguishing Types of Supply Chain Assurance Evidence

No single report proves a product is secure. Each type of evidence answers a distinct question:

| Evidence | Question Answered | Limitations |
|---|---|---|
| Test report | Which tests ran and what were their outcomes? | Depends on test quality, coverage, and test data. |
| Security scan report | What did the scanner find within its scanned scope? | Depends on scanner type, config, version, and advisory data. |
| SBOM | Which components are inside the artifact? | An inventory of components, not proof they are secure. |
| Artifact digest | What are the exact artifact contents? | Does not reveal who built the artifact or how. |
| Build provenance | Which source, builder, toolchain, and inputs produced the artifact? | Trustworthy only when provenance origin and builder are authenticated. |
| Signature | Which identity signed the artifact or attestation? | A valid signature does not prove harmless contents; requires identity and trust policy checks. |
| Attestation | What structured claim (e.g., SBOM or provenance) is bound to which artifact? | Must verify signature, subject digest, contents, and acceptance policy. |
| Approval/deployment record | Who approved and deployed which version? | Approvals do not replace technical verification. |

SBOMs commonly use CycloneDX or SPDX formats. An SBOM should cover identifiable direct and transitive dependencies and bind to the exact artifact version. A detached SBOM lacking a digest or binding metadata can easily be misapplied to the wrong build.

Provenance describes origin and build execution. SLSA provides incremental guidelines for build integrity and provenance assurance. Sigstore/Cosign supports signing and verifying artifacts and attestations. in-toto provides a framework for describing and verifying supply chain steps. These concepts complement rather than replace one another.

## 5. Establishing Clear Artifact Identity

Every build can be described by a release manifest:

| Field | Example | Meaning |
|---|---|---|
| Repository | `group/catalog-api` | Source repository producing the artifact. |
| Source commit | `a81f...d20c` | Specific commit built. |
| Ref | `refs/heads/main` | Branch or tag triggering the pipeline. |
| Pipeline/job | `84521 / 912345` | Execution trace in GitLab. |
| Builder identity | Project, pipeline, Runner/executor | Identity of the build environment. |
| Build inputs | Image digest, tool versions, lockfiles | Inputs affecting build output. |
| Artifact | `catalog-api@sha256:...` | Exact produced contents. |
| SBOM | CycloneDX report and digest | Dependency inventory bound to the artifact. |
| Scan results | SAST, dependency, container, secret | Check results at build time. |
| Signature/attestation | Cosign bundle or registry reference | Signing evidence and claims about the artifact. |

Manifests must not contain secrets. Store them alongside the artifact or in a release repository with appropriate access controls and retention. During promotion, deploy jobs must verify that the manifest points to the exact tested digest.

Example with container images:

~~~sh
docker buildx build \
  --push \
  --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" \
  --metadata-file build-metadata.json .

IMAGE_DIGEST="$(jq -er '."containerimage.digest"' build-metadata.json)"
IMAGE_REF="$CI_REGISTRY_IMAGE@$IMAGE_DIGEST"

printf '%s\n' "$IMAGE_REF" > image-reference.txt
printf 'SOURCE_COMMIT=%s\n' "$CI_COMMIT_SHA" > release.env
printf 'IMAGE_DIGEST=%s\n' "$IMAGE_DIGEST" >> release.env
~~~

This illustrates Docker Buildx usage; the Runner must have Docker Buildx and registry push permissions. The job must retain `image-reference.txt`, `build-metadata.json`, and the manifest as artifacts or packages. Subsequent steps must pull via `IMAGE_REF` rather than re-pulling a tag.

## 6. Locking and Verifying Pipeline Inputs

Pipeline integrity starts with verifiable inputs:

### Locking Dependencies

| Ecosystem | More Reproducible Installation |
|---|---|
| Node.js/npm | Use lockfile and `npm ci`. |
| Yarn | Use `yarn install --frozen-lockfile`. |
| Python/pip | Pin versions and hashes via `--require-hashes` or lockfiles. |
| Go | Commit `go.sum` and run `go mod verify`. |
| Container | Pin base images by digest rather than tag. |

Pinning versions does not automatically guarantee packages are safe. It records exactly which packages were used and prevents silent drift between builds. Combine it with package source controls, new dependency reviews, maintainer checks, and vulnerability scanning.

### Locking Pipeline Configuration and Build Tools

When including from other projects, pin `ref` to a commit SHA or protected tag:

~~~yaml
include:
  - project: platform/ci-templates
    ref: 8b0c8b318857c8211c15c6643b0894345a238c4e
    file: /templates/build.yml
  - project: platform/security
    ref: v2.1.0
    file: /templates/scans.yml
~~~

For remote includes, declare SHA-256 integrity:

~~~yaml
include:
  - remote: https://example.com/ci/security.yml
    integrity: sha256-L3/GAoKaw0Arw6hDCKeKQlV1QPEgHYxGBHsH4zG1IY8=
~~~

Compute the hash from the actual file contents. If downloaded contents differ from the declared hash, GitLab rejects the include and fails the pipeline. For critical configurations, prefer storing reviewed templates inside the repository or a protected internal project.

When downloading tools inside jobs, pin explicit versions and verify installer checksums or signatures. Avoid installing tools from floating tags or piping unverified remote scripts straight to execution.

## 7. Controlling Runners, Identities, and Secrets

Runners are part of the software factory. Jobs execute shell commands, fetch packages, read variables, and write artifacts. If a Runner is compromised, a green pipeline ceases to be trustworthy evidence.

Apply controls commensurate with sensitivity:

- Use dedicated Runners or isolated executors for sensitive builds and releases.
- Prefer ephemeral Runners for untrusted workloads; destroy workspaces and credentials after jobs finish.
- Never mount the host Docker socket or enable privileged mode for jobs that do not require it.
- Never share shell executors across projects at different trust levels.
- Keep Runners, executor images, and hosts patched; restrict Runner system privileges.
- Separate Runners handling untrusted forks/MRs from Runners holding publish or deploy privileges.
- Restrict network egress to only necessary registries, package sources, and cloud APIs.
- Never leave long-lived credentials on filesystems or in caches.

For secrets, prefer secret managers or workload identity/OIDC for short-lived credentials. When using CI/CD variables, scope them to protected refs and specific environments, exposing them only to jobs that genuinely need them. Masking only redacts logs heuristically; it does not prevent scripts from reading and exfiltrating values.

Never run code from forks or unreviewed branches on Runners holding production secrets. Configure protected variables and protected Runners using branch/ref rules and user permissions; do not rely solely on YAML `rules` as protection since contributors can edit YAML.

## 8. Combining Scanners While Understanding Scope

A verification workflow typically combines multiple scanners:

| Check | Primary Scope | Example Residual Risks |
|---|---|---|
| SAST | Static source code analysis. | Logic bugs surfacing only at runtime with real data. |
| Secret detection | Finds credentials matching supported patterns and data sources. | Encrypted, dynamically constructed secrets, or secrets leaked in runtime logs. |
| Dependency scanning | Analyzes application packages and known advisories. | Malicious packages lacking advisories or unrecognized dependencies. |
| Container scanning | Inspects container images and OS packages. | Runtime misconfigurations, environment secrets, or app logic flaws. |
| IaC scanning | Inspects infrastructure-as-code definitions. | Configuration drift or manual changes applied post-deploy. |
| DAST/API testing | Tests running applications externally. | Features, roles, or data paths uncovered by tests. |
| License checks | Evaluates dependency licenses against policy. | Unrecognized components or unreviewed exceptions. |

You do not need every scanner configured identically across every project. Select tools based on language, architecture, artifacts, data, and risk. However, for checks designated mandatory, ensure they are instantiated and executed on all relevant pipelines and refs.

### Verifying Reports Actually Exist

A scan job can finish without writing the expected report, or the upload may fail. Evidence-aggregation jobs should verify report existence, contents, and binding to the exact commit/artifact.

Example:

~~~yaml
verify_security_evidence:
  stage: verify
  needs:
    - job: dependency_scanning
      artifacts: true
    - job: container_scanning
      artifacts: true
  script:
    - test -s gl-sbom-report.cdx.json
    - test -s gl-dependency-scanning-report.json
    - test -s gl-container-scanning-report.json
    - ./scripts/validate-release-evidence.sh
~~~

Job names and report paths here are illustrative; use the exact names and paths produced by your GitLab version's templates. `test -s` checks only that a file is non-empty. Verification scripts must parse reports, check schemas, validate subjects/digests, and enforce policy rules. Never treat mere file presence as proof of valid content.

YAML snippets in this lesson illustrate specific controls. When assembling real pipelines, declare matching stages in `stages`, use exact template job names, and confirm artifacts pass via `needs`.

If a scanner does not support a project's language or lockfiles, document the limitation explicitly and add compensating checks. Never mark a project "fully scanned" merely because a scanner job succeeded.

## 9. An SBOM Is an Inventory, Not a Security Certification

An SBOM enumerates software components, versions, and dependency relationships detectable by tooling. It helps answer:

- Which packages does this release contain?
- Which packages are direct vs. transitive dependencies?
- Which releases are affected when a new advisory emerges?
- Are any packages or versions prohibited by policy?

An SBOM does not answer on its own:

- Whether a package contains malware lacking detection records.
- Whether dependencies harbor undisclosed logic vulnerabilities.
- Whether an artifact truly matches the artifact described by the SBOM.
- Whether the SBOM is complete if the build loads dependencies dynamically or the scanner lacks ecosystem support.

Store the SBOM alongside the artifact digest. When using CycloneDX, verify schema version and property taxonomy against consuming tools. At release time, sign the SBOM or attach it as an image attestation so recipients can verify the SBOM belongs to the exact digest.

GitLab's SBOM-based dependency scanning supports analyzing direct and transitive dependencies, subject to GitLab tier, version, analyzer, lockfile, and package metadata. Confirm your instance's support scope before making it a mandatory gate.

## 10. Signing Artifacts and Verifying Before Deployment

Digests identify contents; signatures verify signer identity; provenance describes origin and build execution. Consumers must verify all three against policy.

### Signing Images with Cosign on GitLab.com

GitLab supports using OIDC ID tokens with Sigstore/Cosign for signing without storing long-lived private keys. Abbreviated example:

~~~yaml
sign_image:
  stage: attest
  image: alpine:3.22
  id_tokens:
    SIGSTORE_ID_TOKEN:
      aud: sigstore
  script:
    - cosign sign --yes "$CI_REGISTRY_IMAGE@$IMAGE_DIGEST"
~~~

The job requires Cosign installed, registry authentication, and `IMAGE_DIGEST` passed from the build job that pushed the image. Signatures must bind to digests, not mutable tags.

On GitLab.com, Sigstore documentation describes keyless signing using the pipeline runner's OIDC identity. On GitLab Self-Managed, a dedicated Sigstore deployment (Fulcio, Rekor, and transparency log) is needed to sign and verify with instance identities. Verify version prerequisites, project CI configs, and support before adopting; certain keyless workflows have restrictions with child pipelines or external includes.

### Verifying Signatures Before Deployment

Example verifying an image signed by the expected project pipeline and default branch:

~~~sh
cosign verify \
  --certificate-identity "https://gitlab.com/$CI_PROJECT_PATH//.gitlab-ci.yml@refs/heads/$CI_DEFAULT_BRANCH" \
  --certificate-oidc-issuer "https://gitlab.com" \
  "$CI_REGISTRY_IMAGE@$IMAGE_DIGEST"
~~~

This identity URI targets GitLab.com with the project's default CI configuration path. For GitLab Self-Managed or custom CI file paths, use the OIDC issuer and certificate identity matching your signing infrastructure. If verification fails, the verify job must fail and deployment must halt.

A valid signature confirms only that an identity signed the corresponding content. Policy must verify whether that identity is an accepted builder, whether the project/ref is authorized to release, and whether the digest matches the tested artifact.

### Attaching SBOMs or Provenance as Attestations

An attestation is a signed statement bound to an artifact. For example, given a CycloneDX SBOM:

~~~sh
cosign attest --yes \
  --type cyclonedx \
  --predicate gl-sbom-report.cdx.json \
  "$CI_REGISTRY_IMAGE@$IMAGE_DIGEST"
~~~

The SBOM file here must be an actual verified report produced by a scanner. To verify attestations, run `cosign verify-attestation` with matching identity, issuer, and predicate type. Never accept an attestation merely because it exists; inspect subject digest, signer identity, predicate type, and mandatory fields.

## 11. Setting Risk-Based Release Gates

A trustworthy release gate combines multiple conditions:

1. Source commit resides on a protected ref and passed code review.
2. Pipeline configuration and includes use managed, pinned versions.
3. Mandatory test and scanner jobs ran; none were skipped or allowed to fail outside policy.
4. Security reports and SBOMs exist, validate cleanly, and bind to the exact source/artifact.
5. Artifact digest is the exact digest that was tested.
6. Signatures and provenance pass against accepted identities and builders.
7. Vulnerability findings lie within allowed thresholds or carry approved exceptions with owners and expiration dates.
8. Approvers and deployers satisfy separation of duties where required by the environment.
9. Post-deploy health checks, smoke tests, and runtime monitoring are active.

Example gate job:

~~~yaml
release_evidence_gate:
  stage: release
  needs:
    - job: build_image
      artifacts: true
    - job: dependency_scanning
      artifacts: true
    - job: container_scanning
      artifacts: true
    - job: verify_image_signature
      artifacts: false
  script:
    - ./scripts/check-source-policy.sh "$CI_COMMIT_SHA"
    - ./scripts/check-sbom.sh gl-sbom-report.cdx.json "$IMAGE_DIGEST"
    - ./scripts/check-vulnerability-policy.sh gl-dependency-scanning-report.json
    - ./scripts/check-provenance.sh release-provenance.json "$IMAGE_DIGEST"
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_COMMIT_REF_PROTECTED == "true"'
~~~

Policy scripts in this example represent organizational logic tailored to product risk thresholds. `needs` must reference real jobs; if a scanner job was skipped or failed to emit artifacts, the gate must fail rather than treating missing data as clean.

Never enforce a single severity threshold across every product without accounting for exploitability, exposure, reachable code, data classification, and environment. Every exception requires rationale, an approver, scope, compensating controls, and an expiration date. Re-evaluate exceptions whenever advisories change.

### Enforcing Checks Across Multiple Projects

At organizational scale, GitLab security policies can enforce scans or pipeline jobs across many projects. Scan execution policies and pipeline execution policies belong to GitLab Ultimate. Centralized policies reduce reliance on individual teams manually adding scanners, yet still require verifying:

- Policies are linked to the right projects/groups.
- Project `rules` and `workflow` do not inadvertently suppress intended pipelines.
- Policy counts and instance limits do not cause policies to be skipped.
- Mandatory jobs actually appear and execute.
- Child pipelines and downstream workflows are governed per the running GitLab version.

Enabling a policy does not prove reports are accurate or artifacts are safe. It only ensures defined jobs/policies are injected into workflows under supported conditions.

## 12. Scenarios Where a Pipeline Is Green Yet the Product Remains at Risk

| Scenario | Why the Pipeline Stayed Green | Missing Evidence / Control |
|---|---|---|
| New dependency contains malware without an advisory | Scanner does not yet know the package is malicious. | Package source/maintainer review, registry controls, provenance, and malware advisories. |
| Dependency scan job excluded from MR pipeline by `rules` | Job was never created, so no failure turned the pipeline red. | Job matrix verification, policy enforcement, and mandatory report checks. |
| Scanner reports zero findings, but lockfile was unrecognized | Scan scope omitted dependencies. | Input verification, ecosystem support checks, SBOM completeness, and analyzer logs. |
| Image tag overwritten after tests | Test and deploy may pull different digests. | Digest pinning, immutable/protected tags, and pre-deploy signature verification. |
| CI template loaded from external branch was modified | Pipeline ran successfully with altered logic. | Ref pinning, integrity hashes, template reviews, and change auditing. |
| Runner compromised | Runner can tamper with outputs or falsify job results. | Runner isolation, ephemeral execution, provenance, and builder verification. |
| SBOM report belongs to another build | Report file is syntactically valid yet does not describe current artifact. | Bind SBOM to digest via attestation and verify subject. |
| Secret appears in logs or artifacts | Source scanners do not necessarily scan all runtime outputs. | Log/artifact controls, secret managers, auditing, and rotation procedures. |
| Deployment uses wrong production config | Pipeline tested only staging, or script exited zero. | Environment protection, config validation, smoke tests, and runtime monitoring. |
| New advisory disclosed post-release | Old pipelines do not automatically re-run. | Continuous scanning, retained SBOMs, release inventory, and patch/rollback procedures. |

These examples demonstrate that green status reflects one execution within a bounded scope. Whenever scope, data, or threat intelligence changes, release decisions must be re-evaluated.

## 13. Investigation Workflow When Artifact Trust Is Suspected

If indicators suggest pipeline tampering, package substitution, or artifact mismatch:

1. Record pipeline ID, job ID, commit SHA, ref, Runner ID, and artifact digest.
2. Preserve logs, reports, SBOMs, manifests, provenance, and audit events required for investigation.
3. Halt promotion or deployment of the suspected artifact.
4. Compare current digests against digests in registries, manifests, and deployment records.
5. Inspect commits, merge requests, CI includes, build images, dependency lockfiles, and package sources.
6. Audit Runners, caches, credentials, and registry/cloud logs for unauthorized access.
7. Verify signatures, signer identities, issuers, source commits, and builder claims.
8. Rebuild in a trusted environment if needed, produce a new artifact, and re-sign.
9. Revoke exposed credentials, replace artifacts, and deploy the verified version.
10. Document root cause, blast radius, and preventive controls.

Never delete artifacts or logs before preserving evidence under incident response policies. If credentials were exposed, revoke/rotate them at the issuing system; removing them from source or logs does not invalidate leaked credentials.

## 14. Hands-On Exercise

Create a sandbox project and a container image containing no real data:

1. Create a pipeline that builds an image, pushes it to Container Registry, and records the digest alongside the commit SHA.
2. Replace base image tags with fixed digests; experiment with `latest` tags to observe how build outputs can drift.
3. Add a lockfile and enable dependency scanning for a supported ecosystem; inspect logs to verify input files were read.
4. Generate a CycloneDX SBOM and verify the report captures direct and transitive dependencies.
5. Enable container scanning and compare application dependency scope against OS packages in the image.
6. Configure an evidence-check job; intentionally omit a report in the sandbox project and confirm the gate fails.
7. Pin a CI include to a commit/tag; modify the ref in a test environment and compare loaded configurations.
8. Sign the image by digest using Cosign if your GitLab offering and infrastructure support it.
9. Verify the signature against the exact project, CI configuration path, issuer, and protected ref.
10. Attach the SBOM as an attestation, then verify subject digest and signer identity.
11. Alter the input digest to the deploy job; verify the gate rejects artifacts mismatching tested outputs.
12. Write a release manifest containing source commit, pipeline/job ID, builder, image digest, SBOM, scan reports, and signature.
13. Add a test advisory or simulated finding to practice creating an exception with an owner and expiration date.

Never use production secrets, never run live malware samples, and never alter Runners or registries serving production systems.

## 15. Self-Check

- [ ] I can explain that a green pipeline reflects only configured jobs and conditions.
- [ ] I recognize how skipped, manual, and `allow_failure` jobs affect conclusions.
- [ ] I can describe trust boundaries from source, CI config, dependencies, and Runners to artifacts and runtime.
- [ ] I distinguish dependency scanning, container scanning, SAST, secret detection, and IaC scanning.
- [ ] I understand scanners evaluate only supported data and risk classes.
- [ ] I can explain that an SBOM is an inventory, not a safety verdict.
- [ ] I distinguish digests, provenance, signatures, and attestations.
- [ ] I know how to pin dependencies, build images, CI includes, and tool versions.
- [ ] I know how to segregate Runners by trust level and isolate secrets/caches.
- [ ] I know how to verify signatures and provenance before promoting or deploying.
- [ ] I design release gates checking exact artifact digests and reports.
- [ ] I understand new advisories can alter risk assessments of older releases.
- [ ] I know how to investigate and preserve evidence when artifact tampering is suspected.

## References

- [GitLab Docs: Pipeline security and pipeline integrity](https://docs.gitlab.com/ci/pipeline_security/)
- [GitLab Docs: Dependency scanning](https://docs.gitlab.com/user/application_security/dependency_scanning/)
- [GitLab Docs: Dependency scanning by using SBOM](https://docs.gitlab.com/user/application_security/dependency_scanning/dependency_scanning_sbom/)
- [GitLab Docs: Container scanning](https://docs.gitlab.com/user/application_security/container_scanning/)
- [GitLab Docs: Scan execution policies](https://docs.gitlab.com/user/application_security/policies/scan_execution_policies/)
- [GitLab Docs: Pipeline execution policies](https://docs.gitlab.com/user/application_security/policies/pipeline_execution_policies/)
- [GitLab Docs: Use Sigstore for keyless signing and verification](https://docs.gitlab.com/ci/yaml/signing_examples/)
- [GitLab Docs: Sign and verify container images](https://docs.gitlab.com/artifact-registry/workflows/sign_images/)
- [GitLab Docs: Sign artifacts and container images with self-hosted Sigstore](https://docs.gitlab.com/ci/yaml/signing_self_hosted/)
- [GitLab: How to secure the software supply chain](https://about.gitlab.com/topics/software-supply-chain-security/)
- [SLSA: Build provenance](https://slsa.dev/spec/v1.1/provenance)
- [SLSA: Verifying artifacts](https://slsa.dev/spec/v1.1/verifying-artifacts)
