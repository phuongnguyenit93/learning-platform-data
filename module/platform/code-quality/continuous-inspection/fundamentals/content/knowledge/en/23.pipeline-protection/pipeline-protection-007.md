# Pinning Tool Versions and Verifying Artifacts When Needed

## 1. Why Must Versions and Artifacts Be Controlled?

Continuous inspection depends on many components: CI runners, operating systems, JDKs, build tools, compilers, dependency resolvers, test frameworks, scanners, plugins, rule profiles, and analysis servers. Pipelines also produce artifacts such as JAR/WAR files, container images, test reports, coverage reports, SBOMs, and release packages.

If a component changes silently, the exact same commit can yield different results across two runs. A container tag may point to a new image; an action or plugin may change contents; a dependency range may resolve to a different version; a newer scanner may change parsers, rules, or metric calculations. When that happens, teams struggle to distinguish source changes from environment changes.

Artifacts must also be verified before use. A report file with the right name is not guaranteed to come from a trusted build, the right commit, or remain unaltered. If a pipeline picks up the wrong artifact, an artifact is substituted, or it corrupts in transit, coverage, tests, and analysis can be wrong. A released package could even differ from the binary that was tested.

Two layers of control should be applied:

- **Version pinning:** specifying an exact version or immutable identifier for tools and inputs that influence outcomes.
- **Artifact verification:** checking the integrity, origin, and identity of an artifact before reading, analyzing, promoting, or releasing it.

Together, these make pipelines reproducible, results explainable, and software supply chains traceable.

## 2. Distinguishing Pinning, Locking, and Verification

| Concept | Purpose | Examples |
|---|---|---|
| Version pinning | Specify an exact tool version | JDK 21.0.x, scanner 6.x.y |
| Dependency locking | Record resolved dependencies | Gradle locks, package lockfiles |
| Digest pinning | Bind a resource to immutable content | Container image by SHA-256 digest |
| Checksum verification | Detect altered bytes | Compare actual SHA-256 against trusted value |
| Signature verification | Verify signature and publisher | Artifact signature against trust policy |
| Provenance verification | Verify which source/workflow created the artifact | Attestation recording commit and builder |
| Reproducible build | Reproduce outputs from controlled inputs | Two independent builds yield matching outputs |

Pinning declares which inputs the pipeline intends to use. Verification checks whether the received inputs or outputs match expectations. A pinned version can still be downloaded from a compromised source; a checksum fetched from the same untrusted source likewise does not prove publisher authenticity.

## 3. Building a Tool Inventory

Before pinning versions, identify which components actually participate in building, testing, scanning, and publishing.

| Component | Examples | Risk if uncontrolled |
|---|---|---|
| CI runner/agent | Hosted or self-hosted runners | OS images and base software change |
| Runner/container image | Build images, scanner images | Tags can point to new contents |
| Runtime/toolchain | JDK, Node.js, .NET SDK | Compilers/runtimes behave differently |
| Build tool | Maven, Gradle, npm, pnpm | Resolver and task behavior change |
| Build plugin | Compiler, test, coverage plugins | Reports or binaries change |
| CI action/task | Checkout, upload artifact, setup JDK | Pipeline logic changes |
| Scanner CLI/plugin | Static analyzers, SCA, language analyzers | Rules, parsers, and metrics change |
| Quality profile/gate | Rule sets, thresholds, exclusions | Pass/fail outcomes change |
| Dependencies | Direct/transitive packages | Unstable resolution |
| Artifact tooling | Archivers, signers, SBOM generators | Packaging/verification behavior changes |

The inventory should list names, versions, download sources, digests or commit references, owners, usage scopes, and upgrade schedules. Prioritize pinning components that can alter outcomes, execution privileges, or pipeline integrity.

## 4. Choosing Stable Identifiers

| Identifier | Stability level | Notes |
|---|---|---|
| Branch such as `main` | Changes per commit | Unsuitable as a fixed runtime identifier |
| Moving tag such as `latest` | Can be moved | Avoid in pipelines needing reproducibility |
| Specific version | More stable | Check whether the registry permits republishing |
| Full commit SHA | Bound to revision | Suitable for Git-hosted actions/scripts |
| Container digest | Bound to image content | Prefer digests over tags |
| Package version + checksum | Bound to release and bytes | Obtain checksums from trusted sources |
| Internal artifact ID + digest | Bound to a specific stored object | Protect registry and metadata |

Pinning by version is not necessarily immutable if a registry allows replacing a package under the same version. Where ecosystems support it, combine versions with checksums or digests. Do not fabricate digests or guess commit SHAs; obtain them from trusted release sources.

## 5. Pinning Runtimes and Toolchains

Runtimes directly impact compilation, testing, and scanners. Pick explicit versions and keep them consistent across local, CI, and release environments when compatibility requires it.

| Component | Desired configuration | Verification method |
|---|---|---|
| JDK | Selected version and vendor | Print version and check distribution |
| Maven | Maven Wrapper with specific distribution | Check wrapper properties/checksum |
| Gradle | Gradle Wrapper with specific distribution | Check wrapper properties/checksum |
| Node.js | Version file/toolchain manager | Check actual runtime inside job |
| .NET SDK | `global.json` with clear policy | Print SDK version after install |
| Python | Runtime version and dependency lock | Check interpreter/package set |

Do not merely write "Java 21" if the organization needs control over vendor, patch level, or distribution. Granularity must fit the compatibility matrix and security patching schedule.

### 5.1. Maven Wrapper and Gradle Wrapper

Wrappers let repositories specify the build tool distribution. Illustrative example for wrapper properties:

~~~properties
distributionUrl=https://repo.example.org/maven/apache-maven-3.9.x-bin.zip
distributionSha256Sum=<verified-sha256>
~~~

Gradle Wrapper also supports distribution checksums:

~~~properties
distributionUrl=https\://services.gradle.org/distributions/gradle-8.x-bin.zip
distributionSha256Sum=<verified-sha256>
~~~

URLs and checksums must come from an organization-approved distribution. Never use placeholders as real values. Keep wrapper files in source control and review changes as build code. If using an internal mirror, verify the mirror syncs exact releases and protect publish rights.

### 5.2. SDKs and Compilers

Record runtime vendor/version, compiler/toolchain, target bytecode, build flags, locale/timezone if they affect output, and OS/architecture when native dependencies exist. If CI uses an image with preinstalled JDK, pin the image digest; pinning only the JDK in a setup step while letting the runner image float can still introduce differences.

## 6. Pinning Scanners, Plugins, and Quality Policies

Scanners form part of continuous inspection evidence. Scanner versions can affect parsers, rule implementations, issue lifecycles, coverage imports, and metrics.

Manage versions for scanner CLIs, Maven/Gradle plugins, language analyzers, dependency scanners, coverage importers, report converters, SBOM generators, and CI integrations.

Beyond versions, record:

- Quality profile key and revision if supported by the platform.
- Quality gate and conditions.
- Rule parameters.
- Exclusions/inclusions.
- New-code definition and baseline.
- Server version and plugin compatibility.
- Analysis timestamp.

If the server auto-updates analyzer plugins, results can change even when the scanner client does not. Manage server-side versions/policies or record the revision at analysis time.

Pinning does not mean freezing indefinitely. Every pin needs an owner, rationale, review date, and upgrade plan. Track security advisories and compatibility matrices for controlled updates.

## 7. Pinning CI Actions, Tasks, and Scripts

CI actions/tasks can execute code with the job's privileges. If a workflow references an action by a moving tag, the action's code can change without modifying the workflow.

Practices:

- Pin Git actions by full commit SHA when supported by the provider.
- Use version tags only when the organization accepts the risk and controls the tags.
- Review action changes like dependency reviews.
- Restrict default workflow permissions.
- Record action sources and commits.
- Prefer official or vetted actions.
- Inspect dynamically downloaded scripts before executing them.

Illustrative syntax example:

~~~yaml
steps:
  - uses: vendor/checkout-action@<full-commit-sha>
  - uses: vendor/setup-java@<full-commit-sha>
~~~

Placeholders must be replaced with verified SHAs. Even if an action comes from an internal repository, verify commits, reviews, and write permissions on that repository.

## 8. Pinning Container Images by Digest

Container images are commonly referenced by tag:

~~~text
registry.example.org/ci/java-build:21
~~~

Tags help humans recognize contents but can be updated. For builds needing reproducibility, use a digest:

~~~text
registry.example.org/ci/java-build@sha256:<image-digest>
~~~

Digests identify image contents by manifest. For multi-architecture images, understand whether a digest points to an image index or a platform-specific manifest. Runtimes may select different manifests by architecture; record the platform if outputs depend on it.

Workflow:

1. Select an image from a trusted registry.
2. Check publisher and release metadata.
3. Verify signatures/provenance if available.
4. Record the digest in configuration.
5. Use the digest in CI.
6. Scan the image and update digests via reviewed PRs.
7. Retain the old digest for rollbacks.

Do not assume tags like `stable`, `lts`, or `latest` are immutable unless the registry guarantees it.

## 9. Dependency Locking and Transitive Dependencies

Builds do not rely solely on directly declared dependencies. Transitive dependencies, plugin dependencies, and build extensions also affect outcomes.

Use lockfiles when supported by the package manager, commit lockfiles per policy, run CI in frozen/immutable mode, enable dependency verification/checksums, restrict source repositories, avoid unnecessary version ranges, and review dependency graphs when adding/upgrading packages.

For example, with npm, pnpm, or Yarn, use the frozen/immutable lockfile mode appropriate to the package manager. With Gradle, consider dependency locking and dependency verification. With Maven, manage versions via dependency management/BOMs and apply repository policies; if checksum enforcement is needed, configure the resolver/repository appropriately.

Lockfiles stabilize version selection; they do not prove packages are safe. Vulnerabilities, licenses, and publisher trust still need evaluation.

## 10. Controlling Repositories and Download Sources

The same version can be fetched from multiple repositories or mirrors. Decide which sources are permitted to supply dependencies and tools.

A policy may stipulate:

- Use only internal registries or approved upstreams.
- Restrict repositories permitted for resolution.
- Disallow unencrypted HTTP.
- Validate TLS and certificates per policy.
- Record repository URLs in build metadata.
- Verify package checksums or signatures where supported.
- Do not dynamically download dependencies from arbitrary URLs in build scripts.

Internal mirrors provide control and caching, yet must also be protected. Restrict who can publish, enable immutable artifact policies, and audit changes.

## 11. Distinguishing Artifact Types

| Artifact type | Examples | Questions to verify |
|---|---|---|
| Build output | JAR, WAR, binary, package | Built from expected commit and toolchain? |
| Container image | OCI image | Correct digest, publisher, and platform? |
| Test report | JUnit XML | Which test run, complete, and parseable? |
| Coverage report | JaCoCo XML, LCOV | Matches the same commit/binary as scanned source? |
| Static analysis report | SARIF or proprietary report | Correct scanner/version/scope? |
| SBOM | CycloneDX, SPDX | Describes exact artifact and which dependencies? |
| Provenance/attestation | Signed build metadata | Which builder produced it and from which inputs? |
| Release bundle | Package with manifest | Do components match digests/versions? |

Not every report needs an independent digital signature. However, reports used for gate/release decisions must bind to specific runs, commits, and artifacts; storage origins and write permissions must be controlled.

## 12. Digests and Checksums: Verifying Bytes

A checksum is a value computed from file contents. When downloading a file, the pipeline recomputes the checksum and compares it against the expected value.

Example using SHA-256:

~~~text
expected = SHA256 from trusted manifest
actual   = SHA256(downloaded file)

if actual != expected:
    reject artifact
~~~

Checksums detect altered bytes, transmission errors, or artifacts mismatched with manifests. However, checksums alone do not prove who created the file. If an attacker replaces both the file and checksum at the same source, the comparison can still pass.

Therefore:

- Obtain checksums from an independent trusted channel or signed manifest.
- Bind digests to artifact identities.
- Use approved hash algorithms such as SHA-256 or stronger per policy.
- Compare digests strictly against downloaded bytes.
- Record verified digests in build/release metadata.
- Halt processing on digest mismatch.

Do not use MD5 or SHA-1 as attack-resistant integrity guarantees when policy mandates modern algorithms.

## 13. Signature Verification and Publisher Identity

Digital signatures verify that an artifact was signed by an identity holding the matching key and that bytes were not altered after signing.

A verification process must check:

- Is the signature valid for the exact artifact/digest?
- Does the certificate or public key belong to an approved trust root?
- Does the signing identity match the expected publisher/project/release?
- Is the certificate still valid or revoked?
- Is the timestamp trustworthy and within policy?
- Are the signature format and algorithm supported?

Merely checking "a signature file exists" is insufficient. Pipelines must verify signatures against a trust policy and confirm the expected signer identity.

### 13.1. Key Management

Private signing keys must be protected in an appropriate KMS/HSM or signing service. Never commit private keys to repositories, bundle them in artifacts, or grant key read access to all build jobs.

Prefer short-lived signing credentials or keyless signing where supported by the ecosystem. Trust policies should restrict repositories, workflows, branches/tags, builder identities, and audiences. If a key is compromised, revoke, rotate, and evaluate artifacts signed during the exposure window.

## 14. Provenance and Build Attestation

Provenance describes how an artifact was built. Attestations can link:

- Artifact subject and digest.
- Source repository and commit SHA.
- Builder identity.
- CI workflow and run ID.
- Build parameters.
- Build materials/dependencies.
- Toolchain or container image.
- Creation timestamp.
- Verification or policy outcomes.

Provenance answers "how and from where was this artifact built?". Signatures verify that the attestation was issued by a trusted identity and remains unaltered.

Useful provenance must be generated by a trusted builder or system. A JSON file written and uploaded by an untrusted job does not automatically become trustworthy evidence.

Before promoting a package, check that the digest in the attestation matches the received package digest; the repository is right; the commit SHA matches a reviewed/merged commit; the workflow identity belongs to an approved builder; build parameters/materials comply with policy; the signature is valid; and the artifact came from an authorized run. If checks fail, reject or quarantine per policy.

## 15. What Information Does an SBOM Add?

A Software Bill of Materials (SBOM) lists software components identified in an artifact or system, typically including packages, versions, dependency relationships, and format-specific metadata.

SBOMs help identify which dependencies an artifact contains, cross-reference vulnerability advisories, support license reviews, track components when new CVEs emerge, compare dependencies across releases, and aid incident response.

SBOMs do not prove an artifact is safe, do not replace signatures/provenance, and may be incomplete if generators cannot see every packaged dependency or component. Record the tool/version, scope, format, and artifact digest that the SBOM describes.

## 16. Verifying Artifacts Right Before Consumption

Artifacts can flow through build, upload, download, unpack, scan, promote, and deploy stages. Verification at creation time is insufficient if artifacts can be altered afterward.

~~~mermaid
flowchart TD
    A[Build from identified commit] --> B[Generate artifact and digest]
    B --> C[Generate provenance and sign attestation]
    C --> D[Store in immutable artifact store]
    D --> E[Download artifact]
    E --> F[Verify digest]
    F --> G[Verify signature and provenance]
    G --> H{Policy valid?}
    H -->|No| I[Reject or quarantine]
    H -->|Yes| J[Scan, test, or promote]
    J --> K[Deploy exact verified digest]
~~~

Each consumer must verify according to risk level. Scanner jobs must verify coverage reports and source snapshots; release jobs must verify packages, SBOMs, and provenance; deployments must use the exact image digest that passed the gate.

## 17. Checking Reports in Continuous Inspection

Coverage and test reports are often generated in one job and passed to a scanner/dashboard job. Check:

- Reports belong to the exact commit SHA and pipeline run.
- Test tasks completed successfully.
- Files are in supported formats and parse cleanly.
- Reports are not unexpectedly truncated or empty.
- Module/source scopes match the analysis.
- Coverage reports match the tested binaries and source.
- No stale reports from caches or other builds are reused.
- Manifests clearly record report paths, digests, and producers.

Syntactically valid coverage XML can still be semantically wrong if generated from a different commit. Digests identify bytes; commit/run metadata establish context; both are needed.

If a pipeline requires coverage for four modules, do not merely confirm that one XML file exists. Check the expected module list and verify each required report was generated, downloaded, and parsed. Missing reports must be treated as missing/failed per policy, not converted into zero coverage or false passes. If a module does not apply, N/A requires justification.

## 18. Artifact Stores and Chain of Custody

Artifact stores are part of the supply chain. Protect both data and metadata.

- Enable immutable/versioned storage where appropriate.
- Restrict upload, overwrite, delete, and promote permissions.
- Separate producer permissions from release approver permissions.
- Use artifact IDs or digests instead of easily collided filenames.
- Record uploader identity, run ID, and timestamp.
- Enable audit logs and retention policies.
- Prevent untrusted PRs from overwriting release artifacts.
- Use separate namespaces by project, branch, and run.
- Verify artifacts after downloading from the store.

Chain of custody is the history of which steps and identities an artifact passed through. It supports investigations when digests shift, reports mismatch, or released packages differ from tested packages.

## 19. Promotion: Build Once, Promote the Same Artifact

If every environment rebuilds packages independently, staging artifacts may differ from production even on the same source branch. Differences can stem from dependency resolution, environment variables, build times, toolchains, or generated metadata.

A reliable workflow:

1. Build the artifact from pinned commits and toolchains.
2. Generate digests, provenance, SBOMs, and test/analysis evidence.
3. Verify and store the artifact.
4. Promote the exact artifact/digest across staging and production.
5. Run environment-specific validation without altering package bytes.
6. Record which digest is deployed in each environment.

If rebuilding is required due to different target platforms or configurations, treat it as a new artifact, generate new provenance, and re-run required checks. Do not attach evidence from artifact A to artifact B simply because they share the same version string.

## 20. Controlling Caches and Reusable Artifacts

Caches accelerate pipelines but can corrupt results if caches hold outputs mismatched with inputs.

- Dependency caches: store downloaded packages; require locks/versions/checksums.
- Build caches: cache keys must include necessary inputs.
- Test/coverage artifacts: bind to commit, test execution, and binary.
- Scanner caches: follow scanner semantics/versions.
- Release artifacts: do not share overwritable cache areas.

Do not key caches solely by branch name if branches can change. Do not use filenames like `latest-build.zip` as unique identifiers. Attach run IDs and digests, then verify before reuse.

## 21. Policy When Verification Fails

| Scenario | Status | Action |
|---|---|---|
| Digest mismatch | Integrity failure | Reject artifact, investigate source |
| Invalid signature | Untrusted | Reject or quarantine |
| Signer outside trust policy | Unauthorized publisher | Do not promote |
| Missing provenance | Unverified origin | Block steps requiring provenance |
| Commit SHA mismatch | Wrong source revision | Rebuild from the exact commit |
| Unparseable report | Invalid evidence | Fail check or regenerate report |
| SBOM missing required metadata | Incomplete evidence | Regenerate or mark incomplete |
| Tool version outside allowlist | Policy violation | Halt job, update pin via review |
| Registry unreachable | Verification unavailable | Pending/fail per policy, never auto-pass |
| Expired/revoked signature | Trust failure | Check timestamp policy and re-issue if needed |

Do not automatically skip verification because a pipeline is urgent. Emergency overrides require an authorized approver, reason, scope, expiration, and audit. Overrides should not alter artifacts or erase failure evidence.

## 22. Managing Version Drift and Upgrades

Pinning provides stability yet requires maintenance. Establish a review cadence:

- Monitor releases and security advisories.
- Identify versions currently in use and still supported.
- Check compatibility across JDK, build tools, plugins, and scanners.
- Upgrade in dedicated branches/PRs.
- Run tests and full analysis on representative projects.
- Compare findings, coverage imports, runtimes, and pipeline durations.
- Review new digests/checksums.
- Approve and update manifests/pins.
- Monitor post-rollout and retain rollback plans.

If a scanner update increases findings, determine whether it stems from new rules, parser changes, or source regressions. Record versions and policy revisions for fair comparisons.

Periodically compare declared versions against actual versions inside jobs. A pipeline may pin a JDK yet the runner picks a different JDK appearing earlier in `PATH`. Print versions and binary paths at the start of jobs to detect drift. Similarly, verify image digests, action commits, scanner plugin versions, and server-side analyzer revisions.

## 23. Java Pipeline Example: Pinning Tools and Verifying Reports/Artifacts

Suppose a Java repository uses Gradle, JDK, a scanner, and container images. A workflow might:

1. Check out the exact triggering commit.
2. Use CI actions pinned by commit SHA.
3. Run an approved JDK version.
4. Run Gradle Wrapper with verified distribution version and checksum.
5. Resolve dependencies per lock/verification policy.
6. Build and run tests.
7. Generate JaCoCo XML and JUnit reports.
8. Create a manifest containing commit SHA, run ID, tool versions, and report digests.
9. Upload artifacts to a write-restricted store.
10. Have the scanner job fetch the exact SHA source and download reports.
11. Verify digests, manifest, and expected module scope.
12. Run the pinned scanner version and wait for analysis completion.
13. Have the release job verify package digest, signature/provenance, and SBOM prior to promotion.

Conceptual configuration example:

~~~yaml
build:
  source:
    commit: "<reviewed-commit-sha>"
  runner_image:
    reference: "registry.example.org/ci/java@sha256:<approved-digest>"
  toolchain:
    jdk: "<approved-version>"
    gradle_wrapper: "<pinned-distribution>"
  dependency_policy:
    lockfile_required: true
    verification_required: true

evidence:
  reports:
    - path: "build/reports/jacoco/test/jacocoTestReport.xml"
      sha256: "<computed-digest>"
    - path: "build/test-results/test/"
      manifest: "reports-manifest.json"

release:
  artifact_digest: "<package-digest>"
  provenance_required: true
  signature_required: true
  sbom_required: true
~~~

Values in angle brackets are placeholders, not immediately runnable configuration. Real workflows must use the syntax and features supported by your CI provider, build tool, registry, and signing service.

## 24. Artifact Manifest Example

~~~yaml
artifact:
  name: order-service
  version: 2.4.0
  media_type: application/java-archive
  sha256: "<package-digest>"

source:
  repository: "https://git.example.org/commerce/order-service"
  commit: "<full-commit-sha>"

builder:
  workflow: "build-and-inspect"
  run_id: "<ci-run-id>"
  identity: "approved-ci-builder"
  image_digest: "sha256:<builder-image-digest>"

tools:
  jdk: "<approved-version>"
  gradle: "<pinned-version>"
  scanner: "<pinned-version>"

evidence:
  sbom:
    path: "order-service.cdx.json"
    sha256: "<sbom-digest>"
  provenance:
    path: "provenance.json"
    sha256: "<attestation-digest>"
  test_report:
    path: "junit.xml"
    sha256: "<test-report-digest>"
  coverage_report:
    path: "jacoco.xml"
    sha256: "<coverage-report-digest>"
~~~

Manifests link files together, yet the manifest itself needs protection. For releases requiring provenance, sign or attest the manifest per trust policy and verify before use.

## 25. Reproducible Builds and Practical Limits

Reproducible builds aim to create identical outputs from identical sources and controlled inputs. This helps verify builder consistency and detect unexpected discrepancies.

Not every build is easily reproducible byte-for-byte. Timestamps, archive ordering, absolute paths, generated metadata, locales, timezones, random identifiers, native compilers, and unpinned dependencies can alter outputs.

To increase reproducibility:

- Pin toolchains and dependencies.
- Use lockfiles/verification.
- Normalize timestamps and archive metadata if supported by tools.
- Control locales/timezones.
- Avoid unrecorded dynamic dependency downloads.
- Record build parameters and environments.
- Run independent rebuilds for critical artifacts.
- Compare digests and investigate discrepancies.

When byte-identical output is unattainable, provenance still traces how builds and materials came together. Do not claim reproducibility merely because two builds share a version string.

## 26. Security When Unpacking and Handling Artifacts

Digest verification does not guarantee an archive is safe to unpack. Artifacts can contain path traversals, malicious symlinks, oversized files, or malformed structures.

Before unpacking artifacts that are not fully trusted:

- Validate formats and size limits.
- Block absolute paths and segments traversing outside the destination.
- Handle symlinks/hardlinks per policy.
- Limit file counts and total unpacked size.
- Do not unpack into directories holding secrets or system files.
- Never automatically execute scripts inside archives.
- Use isolated workspaces and clean up after jobs.

After verifying digests/signatures, still inspect contents and treat artifacts according to the producer's trust level.

## 27. Auditing, Retention, and Rollback

Retain enough metadata to investigate and reproduce results:

- Artifact digest and logical identity.
- Source commit and repository.
- Builder identity, workflow, and run ID.
- Toolchain, scanner, plugin, and policy revisions.
- Signature/provenance verification results.
- SBOM and report references.
- Person or job that promoted the artifact.
- Deployment timestamp and environment.

Retention must match release lifecycles, incident investigations, and organizational obligations. Protect old artifacts from overwrites; if deleted per retention, keep metadata/audits per policy.

When rolling back, redeploy a previously verified digest. Do not rebuild the same version tag assuming identical bytes. Record the rollback event and reason.

## 28. Common Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Using `latest` for scanners or images | Results shift outside review | Pin versions and digests |
| Pinning action tags when tags can move | Workflow code can change | Pin commit SHAs and review updates |
| Pinning only JDK while ignoring build plugins | Builds still vary by plugin | Inventory and pin critical toolchains |
| Having lockfiles but CI skips frozen mode | Resolver can alter dependencies | Enable immutable/frozen mode |
| Comparing checksums from the same untrusted source | Attackers can alter both file and checksum | Use signed manifests or trusted channels |
| Checking only that a signature exists | Unknown whether signer is trusted | Verify chain, identity, and trust policy |
| Having SBOMs without binding artifact digests | Unclear which package the SBOM describes | Bind SBOM to subject digest |
| Using reports from a different commit's build | Coverage/findings mismatch source | Verify commit, run ID, and digest |
| Rebuilding per environment | Artifacts can differ | Promote the same verified digest |
| Caching artifacts without manifests | Hard to trace origin and fitness | Attach run metadata and verify before use |
| Avoiding pin updates out of fear of change | Outdated tools and vulnerabilities persist | Schedule controlled updates |
| Disabling verification on registry errors | Unverified artifacts get used | Keep pending/fail or audited override |
| Trusting archives after checksum passes | Can unpack path traversals/malicious scripts | Inspect contents inside a sandbox |

## 29. Version Pinning and Artifact Verification Checklist

### Toolchain and Dependencies

- [ ] Runtimes, compilers, and build tools have explicit versions.
- [ ] Maven/Gradle Wrappers are pinned and checksums verified.
- [ ] CI actions/tasks use immutable revisions where supported.
- [ ] Container images use digests for critical pipelines.
- [ ] Scanner CLIs/plugins and analyzer policies have versions/revisions.
- [ ] Dependency lockfiles run in frozen/immutable mode.
- [ ] Dependency verification and repository policies are configured.
- [ ] Pins have owners, review cadences, and upgrade procedures.

### Artifact Integrity and Origin

- [ ] Artifacts have digests computed and stored with metadata.
- [ ] Expected digests come from trusted sources/manifests.
- [ ] Signatures are verified against trust policies where required.
- [ ] Signer identities are checked.
- [ ] Provenance binds accurately to artifact digest, source commit, and builder.
- [ ] SBOMs bind to the exact artifact and tools/versions.
- [ ] Reports bind to the exact commit, run ID, and analysis scope.
- [ ] Artifacts are verified prior to scanning, promotion, or deployment.

### Pipeline and Storage

- [ ] Artifact stores restrict upload/overwrite/delete permissions.
- [ ] Critical artifacts are stored immutably or versioned.
- [ ] Build and release identities are separated by task.
- [ ] Promotions use the exact verified digest.
- [ ] Cache keys reflect necessary inputs and outputs.
- [ ] Archives are inspected before unpacking.
- [ ] Audit logs and retention meet traceability needs.
- [ ] Reject/quarantine and rollback procedures exist.

### Governance and Drift

- [ ] An inventory of tools and active versions exists.
- [ ] Declared versions are compared against actual versions in jobs.
- [ ] Security advisories and end-of-support dates are monitored.
- [ ] Pin updates are reviewed and tested for compatibility.
- [ ] Profile/gate revisions are recorded with analyses.
- [ ] Emergency overrides have owners, reasons, expirations, and audits.

## 30. Long-Term Operational Principles

Version pinning controls inputs; artifact verification controls outputs and data transferred across jobs. Both mechanisms must operate together.

Maintain an inventory of tools, versions, and digests; update via reviewed pull requests; verify actual runtime versions; generate manifests/provenance for critical artifacts; verify digests, signatures, and origins prior to consumption. For inspection reports, bind exact commits, runs, and scopes to avoid using stale evidence or wrong modules.

When security patches or new versions arrive, do not hold pins indefinitely. Test upgrades in representative environments, measure build and analysis shifts, then roll out cleanly. If verification fails, halt or quarantine artifacts per policy and retain evidence for investigation.

## 31. Conclusion

Pinning tool versions and verifying artifacts enables continuous inspection to deliver stable, explainable, and traceable results. Pin runtimes, build tools, plugins, scanners, CI actions, container images, and dependencies to appropriate versions or immutable identifiers. Bind reports and packages to commits, run IDs, and digests.

Checksums check byte integrity; signatures verify publishers under trust policies; provenance describes builders, sources, and materials; SBOMs describe artifact components. No single mechanism replaces the others. When pipelines verify evidence prior to scanning, promotion, and deployment, teams gain stronger assurance that the inspected artifact is indeed the artifact being shipped.
