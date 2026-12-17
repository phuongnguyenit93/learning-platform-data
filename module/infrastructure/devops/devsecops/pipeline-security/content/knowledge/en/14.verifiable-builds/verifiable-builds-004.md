# Distinguishing Traceable Builds from Reproducible Builds

In module **DEVSECOPS_PIPELINE_SECURITY**, an artifact produced at the end of a build needs evidence to answer two different sets of questions: where did the artifact come from, and can an independent build recreate that exact artifact? These two capabilities are commonly called **traceability** and **reproducibility**. They support one another but are not synonymous.

A traceable build provides trustworthy information about source, commit, builder, workflow, dependencies, parameters, and output digest. A reproducible build allows an independent environment, given the same declared inputs and process, to produce byte-for-byte identical output. Traceability aids origin identification and investigation; reproducibility enables independent verification that the output can be recreated from declared inputs.

In secure CI/CD, both must be combined with signatures, provenance/attestation, dependency controls, security gates, and artifact verification prior to publish or deploy. Having provenance does not by itself prove a build is reproducible; a reproducible build does not by itself prove source or toolchain are safe.

## Learning Objectives

After this lesson, learners can:

- Distinguish traceable builds from reproducible builds and understand the limits of each property.
- Identify provenance information that must be bound to an artifact and how to protect that evidence.
- Recognize sources of differences between two builds, including dependencies, toolchain, environment, timestamps, and file ordering.
- Design a build process with fixed inputs, declared environment, and independently comparable results.
- Verify digests, signatures, builder identity, and rebuild results before release.
- Handle non-reproducible cases, valid discrepancies, and unexplained discrepancies.

## 1. Traceability and Reproducibility Answer Two Different Questions

Traceability answers: **where did this artifact come from, by whom or which workload was it created, and using which process and inputs?** Reproducibility answers: **can an independent builder use the same declared inputs to produce the exact same content?**

| Property | Traceable Build | Reproducible Build |
|---|---|---|
| Goal | Link artifact to source, builder, dependencies, parameters, and build event | Prove output can be recreated identically from specified inputs and process |
| Primary evidence | Provenance, attestation, controlled build logs, artifact digest, builder identity | Independent build result and digest/byte comparison against reference artifact |
| Investigation question | "Who built this artifact and from which revision?" | "Can another builder produce the same artifact from the declared inputs?" |
| Key conditions | Trusted data sources, builder identity, complete metadata, and signature/evidence protection | Fixed inputs, deterministic process, controlled environment, and no unhandled randomness |
| Limitations | Provenance can accurately describe a non-reproducible build; if the builder is compromised, metadata may be false | Two identical builds do not prove benign source or an uncompromised compiler |

The two properties form distinct layers of verification. Traceability tells you which artifact corresponds to which commit and workflow. Reproducibility gives an independent builder an opportunity to check the output. Together, the organization can both trace an artifact's origin and verify the consistency of its creation process.

## 2. Four Possible States

Do not equate having build logs with reproducibility, or having two identical files with traceability. Outcomes can be classified as follows:

| Traceability | Reproducibility | Interpretation | Action |
|---|---|---|---|
| Yes | Yes | Artifact has trusted provenance and is identically recreated by an independent builder | Stronger level of evidence; proceed to verify source, signer, policy, and security gates. |
| Yes | No | Origin is known, but the build depends on non-deterministic or unnormalized factors | Analyze non-deterministic sources, improve determinism; keep provenance and document limitations. |
| No | Yes | Two builds yield the same bytes, but evidence of source, builder, or process is insufficient | Cannot determine origin; add provenance and builder identity before release. |
| No | No | Neither origin can be determined nor output recreated | Weak evidence; halt promotion per policy and investigate inputs/build environment. |

A reproducible result is only meaningful when two independent builds genuinely use the same specified inputs, run in independent environments, and do not share state that could skew comparison. If both builds use the same compromised runner or the same poisoned cache, comparison does not provide the required independence.

## 3. What Must a Traceable Build Record?

Provenance is metadata describing the relationship between an artifact and its creation process. To be useful in audits and investigations, provenance must bind to a specific artifact digest, not merely a filename or mutable tag.

A provenance record should capture at minimum:

- **Subject:** artifact name and digest, e.g., SHA-256 of package, binary, or image.
- **Source:** repository, organization, commit SHA, tag, or input revision.
- **Builder:** build system, builder identity, runner/image, or accepted execution service.
- **Build definition:** workflow, pipeline file, reusable workflow, and relevant configuration versions.
- **Invocation:** trigger, parameters, environment, ref, run ID, and execution timestamps.
- **Materials:** dependencies, base image, compiler, linker, plugins, actions, and critical tools.
- **Environment:** OS version, architecture, toolchain, environment variables affecting output, and required build configuration.
- **Result:** output digest, build status, check results, and links to SBOM/other attestations.
- **Identity/signature:** identity creating the attestation, issuer, signature, and trust anchor used for verification.

Not every field can or needs to be recorded at the same level of detail. Prioritize fields that accurately link the artifact to source, builder, and materials; avoid putting secrets, tokens, private keys, or sensitive data into provenance. For parameters that may contain secrets, record parameter names or classifications instead of values.

### Conceptual Provenance Example

The JSON snippet below illustrates the information structure, not a standard schema ready to submit directly to every attestation tool:

```json
{
  "subject": {
    "name": "service-api.tar.gz",
    "digest": {
      "sha256": "<ARTIFACT_DIGEST>"
    }
  },
  "source": {
    "repository": "https://example.com/org/service-api",
    "commit": "<FULL_COMMIT_SHA>"
  },
  "builder": {
    "identity": "ci://trusted-release-builder",
    "workflow": ".github/workflows/release.yml"
  },
  "materials": [
    {
      "name": "toolchain-image",
      "digest": "sha256:<TOOLCHAIN_DIGEST>"
    },
    {
      "name": "dependency-lockfile",
      "digest": "sha256:<LOCKFILE_DIGEST>"
    }
  ],
  "invocation": {
    "ref": "refs/heads/main",
    "run_id": "<RUN_ID>"
  }
}
```

In real implementations, use a provenance/attestation format supported by tooling and the organization, such as SLSA provenance or an in-toto statement protected by an appropriate signature/envelope. Field names, predicates, and schemas must match the adopted standard version. Do not invent near-standard JSON and claim it is a verified attestation.

## 4. Protecting the Trustworthiness of Provenance

Provenance is only useful if consumers can trust that the evidence was created by an appropriate builder and has not been substituted. If an untrusted job can write metadata itself claiming it was built from a safe commit, provenance ceases to be independent evidence.

Protective measures:

- Generate attestations from a managed builder or build service with a distinct identity.
- Sign attestations with a protected key or keyless mechanism with clear identity/issuer.
- Bind the subject digest to the exact artifact being published or deployed.
- Constrain source repository, commit, and workflow identity by policy.
- Store attestations in an access-controlled repository or appropriate transparency log.
- Prevent pull-request jobs from obtaining release builder identities or signing with production keys.
- Separate permissions for artifact creation, attestation creation, approval, and deployment when risk requires.
- Record verification policy version and pass/fail results.

A valid signature proves the attestation was signed by the corresponding identity and the content was not modified after signing. It does not by itself prove the builder was uncompromised. Therefore, you must protect runners, toolchains, builder permissions, and workflow configuration sources.

## 5. What Is a Reproducible Build?

A build is called reproducible when an independent process, using the same source revision and declared inputs, produces byte-for-byte identical output. Results are compared via digest or direct byte comparison. If outputs match only in functionality or logical content while differing in bytes, that may be semantic equivalence, but should not be called bit-for-bit reproducible.

Example: two builders take the same commit SHA, the same locked dependencies, the same compiler/toolchain image, and the same build definition. If both produce a package file with the exact same SHA-256, that is evidence the output is reproducible within the controlled inputs and conditions.

### What Must Be Identical

- Source commit and submodule revisions.
- Dependency versions and digests, including transitive dependencies.
- Compiler, linker, runtime, build plugins, and packaging tools.
- Build scripts, workflows, parameters, and feature configurations.
- Base image, OS packages, and toolchain image.
- CPU architecture, target platform, and options affecting code generation.
- Locale, timezone, umask, environment variables, and build paths when they affect output.
- Timestamps, file order, archive metadata, file permissions, and owner/group if packaged.
- Random seeds, build IDs, UUIDs, or auto-generated data.
- Network sources and content downloaded during the build.

Not every environment needs to be identical in every detail. The goal is to identify every factor affecting output bytes and fix or normalize them. If a factor cannot be fixed, there must be a way to strip it from the artifact or clearly document the limitation.

## 6. Sources of Non-Deterministic Builds

A build can yield different bytes even when source is unchanged. This is usually the result of environmental data or random metadata leaking into the artifact.

| Variance Source | Example | How to Control |
|---|---|---|
| Timestamp | Archive records file creation time; binary embeds build date | Use a normalized timestamp like `SOURCE_DATE_EPOCH` when supported; strip unnecessary timestamps. |
| File ordering | Archive packs files in unstable filesystem order | Sort file lists deterministically before packaging. |
| Absolute paths | Debug info contains workspace paths differing across runners | Use a standard build path or compiler options to remap source paths. |
| Locale/timezone | Date, number formatting, or character collation depends on machine | Pin `LC_ALL`, locale, and `TZ` per build policy. |
| Randomness | UUIDs, random seeds, or non-deterministic hash map iteration | Use fixed seeds where appropriate and remove random data from artifacts. |
| Dependency drift | Version ranges pull newer versions or registry returns different package | Lock versions, digests, registries, and verify checksums/signatures. |
| Toolchain drift | `latest` image, compiler, or plugin gets updated | Pin toolchain by version/digest and manage updates through review. |
| Network input | Script downloads fresh data during the build | Use dependency mirrors, declare materials, and restrict non-hermetic builds. |
| System metadata | UID/GID, permissions, umask, hostname, or kernel info | Normalize relevant metadata and use controlled build environments. |
| Compression | Gzip/zip adds varying timestamps or metadata | Use deterministic mode of packaging tools and inspect archives. |
| Parallel execution | Output ordering or generated files depend on race conditions | Make build graph deterministic; audit parallel steps. |

### Timestamps and `SOURCE_DATE_EPOCH`

`SOURCE_DATE_EPOCH` is a convention used by many build tools to receive a stable timestamp instead of the current time. It only works for tools that support it and must be passed consistently to all relevant steps. Not every compiler, archive tool, or plugin respects this variable automatically.

The value should come from a stable source tied to the revision or defined release metadata, not the runner's current clock. If a build tool still embeds the current timestamp in another component, the output can still differ.

## 7. Hermetic Builds and Input Management

A hermetic build is a build with declared and controlled inputs that does not implicitly depend on external environments or arbitrary host state. Hermeticity levels vary by system, but the goal is to make explicit everything that can affect the result.

A near-hermetic process should:

- Check out source by specific commit SHA, including submodules and generated source per policy.
- Lock direct and transitive dependencies; verify digests/checksums and registry sources.
- Use toolchain images pinned by digest or fixed-version toolsets.
- Declare build definitions and parameters; do not read hidden config from runner accounts.
- Restrict networking during the build phase; pre-fetch materials through verified proxies/mirrors.
- Use clean filesystems/workspaces and standardized build paths.
- Normalize locale, timezone, timestamps, permissions, and required metadata.
- Do not rely on cache files of unknown provenance; if using cache, verify contents and separate trust tiers.
- Save a manifest of all critical inputs alongside provenance.

Hermetic does not mean strictly offline at all times. There may be a dependency fetch step before building, but fetched content must be verified, fixed, and become a declared input. The build phase creating the artifact should not independently download time-varying data without recording it.

### Pinning Dependencies with Lockfiles and Digests

Lockfiles fix resolved versions. For critical dependencies, add hashes/digests to verify bytes. For container base images, pin by digest rather than tags alone. For directly downloaded actions/plugins and toolchains, pin commit SHAs or immutable digests.

Do not auto-update lockfiles and skip review. Changing dependencies changes build inputs; review source, version, checksum, signature/provenance, and related advisories.

## 8. Isolating Builds from Uncontrolled Environmental Factors

Single-use runners reduce leftover state, but do not by themselves guarantee reproducibility. Two ephemeral runners can still use different compilers, mutable image tags, different timezones, or dependencies pulled from a changing registry.

Standardizing the environment:

- Use versioned build images pinned by digest.
- Fix versions of OS packages, compilers, linkers, SDKs, and build plugins.
- Use declared CPU architecture/target platform.
- Fix locale and timezone.
- Standardize workspace paths if paths leak into debug info or metadata.
- Set required environment variables in the build definition; strip unrelated variables.
- Use unprivileged users and explicit umask.
- Ensure no files or credentials from prior jobs remain in the workspace.
- Record runner image digest and builder identity in provenance.

For multi-platform builds, binaries for different architectures do not need to share the same digest. Reproducibility is evaluated separately per target and its corresponding input set. Do not compare a Linux artifact against a Windows artifact as if they should match.

## 9. Performing Independent Builds to Verify Reproducibility

To prove an artifact is reproducible, rebuild from the same inputs in an independent environment. A reference procedure:

1. Select the reference artifact and record its digest.
2. Retrieve source commit, build definition, toolchain, and materials from provenance.
3. Provision a second clean environment, independent in runner/host and credentials.
4. Load the same locked dependencies and verify digests.
5. Run the same build definition with normalized parameters and environment.
6. Compute the output digest of the second build.
7. Compare digests or bytes against the reference artifact.
8. Retain logs, provenance from both builds, and the comparison result.

### SHA-256 Comparison Example

Suppose the release artifact and independent rebuild artifact are located at two paths:

```bash
sha256sum release/service-api.tar.gz
sha256sum independent-rebuild/service-api.tar.gz
```

If digests differ, the comparison fails. If digests match, both files share the same bytes up to the reliability of the hash algorithm and how files were retrieved. Confirm both files represent the same artifact target, rather than one transformed or signed at a different stage.

Direct comparison is also possible:

```bash
cmp --silent release/service-api.tar.gz independent-rebuild/service-api.tar.gz
```

A zero exit code indicates the two files are byte-for-byte identical. The command only compares file contents; it does not verify origin, signer, or source safety.

### Choosing the Right Comparison Target

Some signing or publishing processes add timestamps, signature envelopes, registry metadata, or compression metadata after the build. If that data is generated at different stages, comparing the entire release package may yield differences even when the build payload is identical. In that case, clearly define the reproducibility target:

- Compare binary/package payloads before signing.
- Compare archives with normalized metadata.
- Compare filesystem trees or OCI image layers by digest.
- Compare the entire final artifact if signing/packaging is also deterministic.

Do not exclude differing fields from comparison merely to achieve a PASS without explanation. Document what is compared, what is excluded, and the technical rationale.

## 10. Genuine Independence Between Builders

A rebuild only provides additional evidence if the second builder is sufficiently independent. Two jobs running on the same host, sharing a Docker daemon, writable cache, or identical credentials could both be affected by a single compromise.

Independence can be increased by:

- Using distinct runners/VMs or build services managed separately.
- Separating credentials, runner identities, and registry access permissions.
- Not sharing writable caches or workspaces between the first and second builder.
- Fetching source and dependencies from recorded digests via controlled independent sources.
- Verifying toolchain images and build definitions by digest/signature.
- Restricting the second builder to reading inputs and writing outputs to an isolated area.
- Comparing outputs by digest independently and storing results outside builder administrative control.

The two builders do not necessarily have to use completely different providers in every scenario. However, assess shared failure modes: shared control plane, shared source image, shared dependency mirror, shared signing key, or shared users able to edit workflows. If the goal is resilience against builder compromise, two builds within the same administrative domain may not suffice.

## 11. Reproducible Does Not Mean Secure

Reproducibility proves output consistency for declared inputs. It does not prove those inputs are trustworthy or free of malware.

Examples:

- If the source commit contains a backdoor, two independent builders can faithfully recreate the exact backdoored binary.
- If the compiler is compromised and both builders use the same compiler image, both can produce the same malicious output.
- If a dependency was poisoned while lockfile and digest are fixed, the build remains reproducible.
- If the build definition skips tests or security scans, reproducibility does not add those checks.
- If trust anchors or verification policies are altered, comparison results can be wrongly accepted.

Therefore, reproducibility must be paired with source review, dependency verification, toolchain trust, provenance, signatures, SBOMs, vulnerability scanning, and security gates. These layers answer different questions and together reduce risk.

## 12. When a Build Cannot Be Reproduced

Not every project can achieve bit-for-bit reproducibility immediately. Some toolchains generate unstable metadata; some software depends on environmental data or builds involve non-deterministic signing steps. What matters is recording discrepancies, identifying root causes, and not claiming reproducibility before proving it.

Investigation procedure:

1. Confirm both builds used the same commit SHA and build definition.
2. Compare dependency manifests, toolchain image digests, and base images.
3. Compare parameters, environment variables, locale, timezone, architecture, and filesystem paths.
4. Analyze artifact diffs by file/layer/section rather than looking only at the final digest.
5. Look for timestamps, random IDs, build paths, file order, owner/permissions, and compression metadata.
6. Check whether dependencies or scripts fetched network data during the build.
7. Verify whether caches were used differently or written by another trust tier.
8. Normalize differing factors and re-run two independent builders.
9. If still non-reproducible, document unresolved causes and evaluate under release policy.

### Classifying Discrepancies

| Discrepancy Type | Example | Action |
|---|---|---|
| Explained and normalized | Archive timestamps differ due to build time | Configure stable timestamps and rebuild. |
| Explained but non-deterministic | Signature envelope embeds distinct signing time | Compare pre-signing payload or normalize signing if possible; document scope. |
| Different inputs | Dependency or toolchain digests do not match | Do not treat as identical conditions; fix manifest and re-run. |
| Unexplained | Binary differs in bytes despite identical manifests | Halt promotion per policy, investigate runner/toolchain, and preserve evidence. |
| Signs of tampering | One builder has unknown files, anomalous network activity, or mismatched provenance | Isolate builder, revoke related credentials, and handle as an incident. |

Do not automatically update the reference digest to match the second build just to make the comparison pass. The reference digest must come from an approved artifact with trustworthy provenance.

## 13. Integrating Traceability and Reproducibility into CI/CD

Both properties should be integrated at distinct points in the pipeline:

| Stage | Traceability | Reproducibility |
|---|---|---|
| Source intake | Record repository, commit SHA, ref, actor, and review state | Pin source revision and submodules; eliminate implicitly changing sources. |
| Dependency resolution | Record registry, package/version, digest, and source | Lock dependencies, checksums, and toolchain; do not resolve arbitrary version ranges. |
| Build | Record builder identity, workflow, invocation, and environment | Normalize environment, timestamps, paths, locale, and network inputs. |
| Artifact creation | Compute digest, generate SBOM/provenance, and sign attestation | Package deterministically; compare output from independent builder. |
| Security gate | Record policy version, scan results, and decision | Verify rebuild digest and handle unexplained discrepancies. |
| Publish | Link package/version/digest to run and source | Keep the verified artifact intact; do not rebuild in a different environment. |
| Deploy | Record actor, approver, environment, and deployed digest | Deploy the exact compared digest; do not re-resolve mutable tags. |

### Promotion Rules

An artifact should only be promoted when:

- The digest matches the artifact produced in an identified build run.
- Provenance is verified for signer, builder, repository, commit, and workflow.
- Critical materials are recorded and satisfy source/dependency policy.
- Security gates pass and bind to the exact digest/revision.
- If policy requires reproducibility, independent rebuild results match within the defined scope.
- Required approvals exist for the target environment.

If reproducibility is not yet feasible, do not fake a PASS status. An approved exception with justification, scope, compensating controls, and review date can be used while still requiring provenance and remaining gates.

## 14. Example Build Verification Workflow

A reference workflow for release artifacts:

```text
source revision + locked materials
          |
          v
trusted builder A --------------------+
          |                            |
          v                            v
artifact A + provenance A        independent builder B
          |                            |
          |                      artifact B + provenance B
          |                            |
          +------------+---------------+
                       v
              compare artifact digest
                       |
             +---------+---------+
             |                   |
          MATCH                MISMATCH
             |                   |
             v                   v
      verify signatures      investigate inputs,
      and policy gates       environment and builder
             |
             v
      approve and publish
      the verified digest
```

The diagram illustrates logic, not a specific pipeline. Builder B must be sufficiently independent; both provenances must link to the exact source and materials. On mismatch, the pipeline needs to retain both artifacts and metadata for investigation rather than arbitrarily choosing one as authoritative.

### Pseudocode for the Verification Step

```python
def verify_release(reference_artifact, provenance, rebuild_artifact, policy):
    verify_provenance_signature(provenance, policy.trusted_builders)
    assert provenance.subject_digest == sha256(reference_artifact)
    assert provenance.source_commit in policy.allowed_revisions
    assert provenance.workflow in policy.allowed_workflows
    verify_materials(provenance.materials, policy.allowed_materials)

    reference_digest = sha256(reference_artifact)
    rebuild_digest = sha256(rebuild_artifact)
    if reference_digest != rebuild_digest:
        raise VerificationError("Independent rebuild does not match")

    verify_security_gates(reference_digest, policy.required_gates)
    return "verified"
```

This is pseudocode illustrating the verification order. Functions verifying signatures, provenance schema, digests, and policy must be implemented using organization-approved libraries/tools. Do not rely on `assert` as the sole control mechanism in production code, since some execution modes strip assertions. Handle errors, logging, and fail-closed decisions explicitly.

## 15. Managing Toolchain and Builders as Part of the Trust Chain

A builder can generate accurate provenance while still being compromised. Therefore, toolchain and build infrastructure must be managed with rigor equal to source repositories.

- Use versioned, patched, digest-pinned runner images.
- Control who can edit build images, workflow templates, and reusable workflows.
- Restrict builder permissions; do not grant production deploy permissions to build runners.
- Separate untrusted PR builders from release builders.
- Protect caches and dependency mirrors; do not use caches written by PRs for releases.
- Monitor changes to compilers, linkers, SDKs, plugins, and build containers.
- Record builder version and image digest in provenance.
- Perform independent rebuilds in another administrative domain when assurance requires.
- Verify runner integrity and revoke credentials when compromise is suspected.

If a builder uses a buggy or trojaned compiler, two builds using the same compiler might still match. For high-risk artifacts, use independently verified toolchains, build diversity, or additional binary/source checks. These measures reduce certain risks but do not replace review and security gates.

## 16. Retaining and Auditing Build Evidence

Evidence must be retained long enough to support investigation, reproduction, and release verification. Link all data via digest, commit SHA, workflow/run ID, and builder identity.

Build records should include:

- Source repository, commit SHA, ref, and review/approval references.
- Build definition/workflow version and non-sensitive invocation parameters.
- Builder identity, runner image digest, toolchain, and platform.
- Dependency manifest/lockfile, digests, and upstream sources.
- Artifact digest, SBOM, provenance, and signatures/attestations.
- Independent rebuild digest and comparison result.
- Accepted discrepancies, rationale, and exception approver.
- Security gate results, policy version, and scan evidence.
- Package registry, version, promotion, and deployment records.

Send logs and attestations to a repository independent of the artifact-producing runner. Restrict modify/delete permissions; prevent running build workflows from altering already recorded evidence. Do not store secrets or raw tokens in provenance and logs. As artifacts are promoted through staging and production, maintain links to the exact verified digest.

## 17. Common Pitfalls

| Pitfall | Consequence | Remedy |
|---|---|---|
| Claiming a build is traceable just from having build logs | Lacks trusted linkage among artifact, source, and builder | Generate provenance/attestation binding subject digest, source, and builder identity. |
| Running two builds on the same runner/cache | Insufficient independence; same compromised state can affect both | Use independent builders, separate workspaces, and separate credentials. |
| Pinning source without pinning dependencies/toolchain | Build inputs still change | Lock dependencies, toolchain digests, and base images. |
| Using the `latest` tag | Content can change between two builds | Use fixed versions and immutable digests. |
| Comparing post-signing artifacts with random timestamps | Results differ despite identical payloads | Define the exact artifact layer to compare and normalize signing/packaging steps. |
| Comparing checksums only | Knows two files match without knowing origin | Combine provenance, signatures, and source identity. |
| Having provenance without verifying signer | Attestation can be substituted or created by unauthorized builder | Verify signature, issuer, builder, and policy. |
| Treating reproducible builds as completely secure | Malware or malicious toolchains can reproduce identically | Combine review, scanning, dependency policy, and builder trust. |
| Auto-updating digest on rebuild mismatch | May legitimize bad output | Halt promotion, investigate discrepancy, and update references only via approval. |
| Not saving input manifests | Cannot know whether rebuild used identical conditions | Save source, materials, toolchain, environment, and invocation. |

## 18. Traceable and Reproducible Build Checklist

- [ ] Artifact has an immutable digest linked to a specific source commit.
- [ ] Provenance records repository, source revision, builder identity, workflow, materials, and required invocation details.
- [ ] Attestation is signed/protected and signer, issuer, and subject digest are verified per policy.
- [ ] Dependencies, actions, plugins, compilers, linkers, and base images are pinned by appropriate versions/digests.
- [ ] Build definitions and toolchain images are managed via review; runner identities and permissions are restricted.
- [ ] Build environment is normalized for locale, timezone, timestamps, paths, permissions, and output-affecting variables.
- [ ] Dependencies are fetched from verified sources; build does not download undeclared inputs on its own.
- [ ] A manifest exists sufficient to reproduce the build from specified source and materials.
- [ ] Rebuilds execute in an independent environment with separate workspace, cache, and credentials.
- [ ] Comparison clearly specifies which artifact/payload is compared and uses digest or byte comparison.
- [ ] Mismatches are investigated; reference digests are not auto-updated nor unexplained discrepancies ignored.
- [ ] Reproducibility is combined with source review, signatures, provenance, SBOMs, and security gates.
- [ ] Artifacts are published/deployed by verified digest; mutable tags are not re-resolved.
- [ ] Provenance, rebuild results, policy versions, and approvals are stored in an independent audit store.
- [ ] Non-reproducible exceptions have justification, owner, compensating controls, and review expiration date.

If an item fails, document the artifact, commit, builder, materials, discrepancy, and impact level. Prioritize production release artifacts, high-privilege toolchains, and dependencies with unidentified origins.

## Conclusion

A traceable build reveals which source, builder, workflow, and materials produced an artifact; a reproducible build proves an independent builder can recreate the same bytes from specified inputs. The two properties complement each other without replacing one another. Bind verifiable provenance to digests, pin dependencies and toolchains, normalize the build environment, compare results from independent builders, and investigate every unexplained discrepancy. Combined with signatures, SBOMs, security gates, and auditing, organizations gain a stronger basis to determine origin, verify consistency, and release only verified artifacts across the entire CI/CD pipeline.
