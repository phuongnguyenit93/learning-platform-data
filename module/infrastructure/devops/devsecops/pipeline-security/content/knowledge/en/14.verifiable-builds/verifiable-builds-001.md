# Linking Source Code Inputs with Configuration, Tooling, and Build Outputs

In `DEVSECOPS_PIPELINE_SECURITY`, a release artifact is not produced solely from source code. The build outcome also depends on the pipeline configuration, invoked scripts, resolved dependencies, compiler, builder image, parameters, environment variables, and execution platform. If only the commit SHA is recorded without capturing the remaining inputs, operations teams have difficulty proving that an artifact was produced from the exact reviewed configuration and approved tooling.

A verifiable build links **inputs**, **execution process**, and **outputs** using immutable identifiers and verifiable evidence. The goal is to answer: which code was built; which configuration controlled the build; which dependencies and toolchain were used; which builder executed it; which run produced the result; and which artifact digest corresponds to all of that information.

A reviewed commit does not by itself prove that an artifact was built from that commit. A successful workflow does not prove that an artifact was not modified after the build either. It is necessary to generate provenance/attestation bound to the artifact's digest, verify the signature and policy at the publish/deploy step, and ensure subsequent steps use the exact verified digest.

## 1. Input and Output Model of a Build

A build can be modeled as a set of inputs, an execution environment, processing steps, and a set of outputs. To be verifiable, each component that affects the result must be identified or described clearly enough to be re-determined.

| Group | Examples | Information to Record |
|---|---|---|
| Source code | Repository, commit, submodule, Git LFS object, source archive | Repository URI, commit SHA, submodule revision, and digest of checked-out content. |
| Build configuration | Workflow YAML, reusable workflow, Makefile, Dockerfile, build script, pipeline template | Repository/path, commit or digest of configuration, template version, and control parameters. |
| Dependencies | Direct/transitive packages, modules, plugins, base images | Name, resolved version, download source, and digest/checksum. |
| Tooling | Compiler, linker, SDK, package manager, scanner, builder | Version, image/binary digest, distribution source, and toolchain identity. |
| Environment | Operating system, CPU architecture, runner image, container runtime, locale | Image digest, platform/architecture, and environment attributes affecting the result. |
| Parameters | Target, build mode, feature flag, compiler flag, public configuration variables | Non-secret values, provisioning source, and how parameters affect the build. |
| External resources | APIs, dependency mirrors, generated code services, schemas, or build data | URI, revision/digest, and trust policy of the source. |
| Execution | Builder identity, workflow/run ID, timestamps, job/step | Builder identity, invocation ID, start/end timestamps, and status. |
| Outputs | Binaries, packages, container images, manifests, SBOMs | Artifact name, digest, format, platform, and links to build evidence. |

Not every attribute of the environment needs to be included in provenance. You need to identify factors that can alter the output or affect security decisions. Do not record secret values, tokens, private keys, or full environment dumps in provenance; only record the name/identifier of non-secret configuration when traceability is needed.

## 2. Linking Source Code to Immutable Revisions

Source inputs must be identified by an immutable revision. Branch names like `main`, `release`, or tags can change or point to different commits over time. When a build starts, record the actual commit SHA checked out and link it with the repository URI.

Points to check:

- The repository URI must explicitly specify the allowed source; avoid mistaking a fork, mirror, or spoofed namespace.
- The commit SHA must be the actual revision built, not merely the requested branch or tag name.
- For pull requests, record the head commit, base commit, and the actual merge candidate/tree if the platform creates merged content.
- Submodules must be pinned to specific commits; record the URI and revision of each submodule.
- Git LFS or source archives must have their digests verified; a commit pointer does not replace verifying the content of the downloaded object.
- Generated source, vendored code, and files created before the build need a clear origin and generation process.
- Checkout must be clean and contain no changes outside the recorded commit; if patches are applied during the build, record the digest and source of the patch.

For builds from a merge queue or merge commit, do not assume that the pull request's head SHA is the only source revision. Whichever merge candidate produced the artifact must be recorded accurately. If the base branch changes and the candidate is regenerated, the new build needs a new invocation and new provenance.

## 3. Linking Build Configuration to Source Code

The build configuration determines which commands run, which dependencies are downloaded, which variables are used, which runner is selected, and which gates take effect. This configuration can reside in the same repository as the application or in a separate repository.

Scope that may need to be recorded includes:

- Workflow/pipeline definitions and invoked reusable workflows.
- Build, test, package, signing, and deploy scripts invoked directly or indirectly.
- Dockerfiles, build contexts, Makefiles, task definitions, and compiler/build flags.
- Shared templates, plugins, actions, and policy-as-code affecting the build.
- Configuration files read from another repository or fetched from an external service.
- Runtime parameters that can alter the build path or input set.

If the workflow resides in a separate repository, provenance needs to link the revisions of both the application repository and the configuration repository. Recording only the application's source commit overlooks the possibility that the pipeline definition changed independently. For external templates/actions, record the resolved commit SHA or digest instead of only recording a name or floating tag.

### External Parameters and Internal Parameters

You should distinguish between parameters supplied by the caller or event and internal parameters generated by the builder. External parameters may include target, build profile, release channel, or feature options. Internal parameters may include workspace path, job ID, how the builder organizes steps, or platform information.

Record non-secret parameters that affect the output. If a parameter contains a secret, do not record its value; instead, record the parameter name, secret identifier/version, or a controlled identifier that does not expose the secret. Verify that actual parameters were not modified outside policy between review and execution.

## 4. Locking and Verifying Used Dependencies

Dependencies are part of the build inputs even when they do not reside in the source repository. A manifest with version ranges is not enough to determine the downloaded content. Record the actual resolution results and verify package integrity.

Principles:

- Use a lockfile or equivalent pinning mechanism for the package manager.
- Run in locked/frozen mode so the build does not silently update dependencies.
- Record direct and transitive dependencies along with version, registry/URI, and digest when available.
- Verify checksums, signatures, or integrity metadata according to ecosystem policy.
- Record base images, actions, plugins, and reusable workflows by immutable digest/commit.
- Check dynamically downloaded or build-generated dependencies; do not skip them just because they do not appear in the initial manifest.
- Generate an SBOM for the artifact/image when appropriate and link the SBOM to the output digest.

Provenance should describe resolved dependencies rather than only recording manifest contents. If a package manager downloads a package different from the lockfile or uses an out-of-policy registry, the build must fail or require an approved exception. An artifact cannot be considered verifiable if a critical part of its inputs is unidentified.

## 5. Identifying the Toolchain and Builder

The toolchain can alter the output even when source and dependencies remain unchanged. Compiler version, linker, SDK, build plugins, container runtime, OS libraries, architecture, and builder image can all affect the artifact.

Information to record:

- Builder identity: the service or workload that actually orchestrates and executes the build.
- Builder image digest or approved image/version.
- Compiler, linker, SDK, and build tool versions/digests.
- Operating system, architecture, runtime, and significant environment attributes.
- Versions of actions/plugins/reusable workflows used.
- Build configuration and policy version at execution time.
- Invocation ID, workflow/run ID, job ID, and execution timestamps.

Do not treat a runner hostname or pool name as a sufficiently strong builder identity. Hostnames can be reused and do not prove the machine's image or configuration. Builder identity must be authenticated and managed by the build platform or a trusted signing/attestation service.

### The Builder Must Reside Within the Trust Boundary

If a build job can arbitrarily fabricate a provenance file and sign it itself using an available secret, that evidence can be forged if code in the job is compromised. Let an independently protected builder service or attestation component record the invocation and generate provenance after determining inputs and outputs. Signing keys should not be handed to untrusted build code. When using workload identity, the trust policy must bind the exact repository, workflow, ref, builder, and environment.

An attestation with a valid signature only proves that the signer signed that content. It does not by itself prove that the builder was uncompromised or that the claims in provenance are true. You must evaluate the signer identity, how the builder records data, isolation level, and trust policy.

## 6. Recording Outputs with Immutable Digests

After the build completes and the artifact is in its final state, compute the digest of each output to be released. The digest must be computed on the exact bytes that will be scanned, signed, published, and deployed.

Requirements:

- Clearly identify artifact name, type, platform/architecture, and digest.
- Use SHA-256 or a policy-accepted algorithm; store the algorithm alongside the digest value.
- If there are multiple files/packages, record the digest for each artifact or a manifest containing the digest of each component.
- SBOM and provenance need to reference the exact subject/artifact digest.
- Do not modify, repackage, or re-sign in a way that changes content while keeping old provenance.
- If an artifact is transformed, stripped, compressed, signed, or repackaged after the build, record the transformation step and generate evidence for the new output.
- Publish/deploy by verified digest; tags are only reference labels.

Digests establish content linkage between steps. If a scan job checks digest A but the deploy job pulls a tag that moved to digest B, the scan result no longer applies to the deployed artifact. Pass the verified digest via protected metadata or artifact references, not a mutable tag.

## 7. Provenance and Attestation

Provenance is a structured description of an artifact's origin and creation process. An attestation is a statement packaged in a verifiable format, usually signed or bound to a builder identity. A common format is an in-toto Statement combined with an SLSA Provenance predicate; other ecosystems may use different formats but still need to express the subject, builder, build definition, materials, and run details.

Useful provenance typically provides:

- **Subject:** the output artifact identified by digest.
- **Build type:** the type of process/build definition used.
- **External parameters:** parameters provided by the caller/event that influence the build.
- **Internal parameters:** internal configuration information needed to understand the build.
- **Resolved dependencies/materials:** resolved source revision, workflow/config, dependencies, toolchain, or input resources.
- **Builder:** identity and version of the trusted builder.
- **Invocation metadata:** run ID, start/finish timestamps, and required execution information.

The JSON example below is a simplified illustration of the links between an artifact and a build. Domain names, digests, and IDs are sample values; actual implementations must follow the published schema and predicate version.

```json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "registry.example.invalid/team/service",
      "digest": {
        "sha256": "<artifact-digest>"
      }
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://build.example.invalid/types/container-v1",
      "externalParameters": {
        "source": {
          "uri": "git+https://example.invalid/team/service",
          "digest": {
            "gitCommit": "<source-commit>"
          }
        },
        "target": "linux-amd64"
      },
      "internalParameters": {
        "pipelineConfigDigest": "sha256:<config-digest>"
      },
      "resolvedDependencies": [
        {
          "uri": "git+https://example.invalid/team/pipeline-config",
          "digest": {
            "gitCommit": "<config-commit>"
          }
        },
        {
          "uri": "pkg:oci/builder@1.4.2",
          "digest": {
            "sha256": "<builder-image-digest>"
          }
        },
        {
          "uri": "pkg:generic/library@3.2.0",
          "digest": {
            "sha256": "<dependency-digest>"
          }
        }
      ]
    },
    "runDetails": {
      "builder": {
        "id": "https://build.example.invalid/builders/protected-ci"
      },
      "metadata": {
        "invocationId": "run-<id>",
        "startedOn": "2026-12-14T10:00:00Z",
        "finishedOn": "2026-12-14T10:04:30Z"
      }
    }
  }
}
```

This is a conceptual example to illustrate relationships, not a complete template for every system. When implementing, you must use the official schema and validate data types and required fields of the predicate. Do not invent custom fields and assume the verifier will understand or enforce them.

## 8. Who Generates Provenance and When?

Provenance should be generated by the builder or an attestation component capable of verifying the data source. If a script controlled by a pull request generates provenance itself, the script could record a fake source commit, omit dependencies, or declare an inaccurate builder.

A trustworthy process may include:

1. The orchestrator determines the repository, event, ref, commit, and merge candidate from an authoritative source.
2. The builder inspects the workflow configuration and records the revision of the build definition and invoked components.
3. The dependency resolver/build system records the dependencies actually downloaded and used.
4. The builder executes in an identified environment, saving the invocation ID and status.
5. After the artifact is finalized, a trusted component computes the digest and links the digest to the invocation.
6. The attestation service generates provenance from recorded data and signs it using a managed builder identity.
7. The artifact and attestation are stored in an accessible location with restricted modify/delete permissions.

Do not let the build job access the provenance signing private key directly or decide its own builder identity. If the system uses keyless signing, the identity provider and trust policy must still ensure that only an approved builder/workflow can obtain the signer identity.

## 9. Verifying Provenance Before Publish and Deploy

Provenance is only useful when the artifact-consuming step verifies the signature and evaluates policy. Do not just check that an attestation file exists.

The verifier needs to check:

- The signature is valid and the signer/issuer belongs to the trusted list.
- The subject digest in the attestation matches the exact artifact being processed.
- The builder identity is an approved builder for that artifact type.
- The source repository and commit are within the allowed scope.
- The workflow/build definition and configuration revision conform to policy.
- Dependencies/materials satisfy pinning, integrity, source, and security policies.
- Invocation ID, timestamps, and build status are valid; an old attestation is not reused for another artifact.
- The scanned and published artifact is the exact verified subject digest.
- Required security gates and approvals passed on the exact source/candidate/artifact.

### Example Policy

```text
ALLOW publish only if:
    signature_is_valid(attestation)
    AND signer_identity == approved_builder_identity
    AND subject.digest == candidate_artifact.digest
    AND source.repository == approved_repository
    AND source.commit == approved_release_commit
    AND build_config.revision == approved_pipeline_revision
    AND builder.image_digest in approved_builder_images
    AND all_required_materials_are_pinned_and_verified
    AND required_security_gates == PASS
    AND release_approval_is_current
```

This is illustrative policy logic. Actual syntax and claims depend on the verifier, attestation format, and CI system. Conditions must be enforced on the publish/deploy side or by an independent policy service; they must not exist solely inside a script that the job can modify.

## 10. Distinguishing Provenance, Reproducible Builds, and Build Verification

These three concepts complement one another but answer different questions.

| Concept | Question | Typical Evidence | Limitations |
|---|---|---|---|
| Provenance | Which inputs and builder produced the artifact? | Signed attestation, subject digest, materials, and invocation metadata | Depends on the trustworthiness of the builder and provenance data. |
| Reproducible build | Can an equivalent artifact be recreated from the same inputs? | Two or more independent builds yielding identical digests via a deterministic process | Does not by itself prove the initial source or builder is trustworthy. |
| Build verification | Does the artifact meet source, config, toolchain, test, and security policies? | Verified signature/provenance, policy result, test/scan evidence, and digest | Only as strong as the policy, verifier, and inspected evidence. |

Reproducibility is a strong control when achievable, but not all systems produce bit-for-bit identical artifacts due to timestamps, random seeds, filesystem ordering, or environment differences. You can normalize these factors or use equivalence checks according to policy. Even when a build is reproducible, source, dependencies, and builder still need to be verified.

## 11. Reducing Undeclared Inputs and Non-Deterministic Builds

A build is hard to verify if scripts download additional tools on their own, read files outside the workspace, use latest packages, or access time-varying data without recording it. These hidden inputs reduce reproducibility and create paths to introduce unreviewed code into the artifact.

Measures:

- Use lockfiles and pinning for dependencies; record digests of downloaded artifacts.
- Restrict network egress during the build; use managed mirrors/registries.
- Do not download scripts and pipe them directly to a shell without verifying signature/digest.
- Record generated sources, schemas, code generators, and input data affecting the result.
- Define the build context precisely; exclude secrets, temporary files, and unnecessary data from the context.
- Normalize timestamps, locale, timezone, timezone database, architecture, and build flags when reproducibility is required.
- Record feature flags and non-secret build parameters.
- Avoid reading files from the host or shared directories outside the identified source snapshot.
- Record network dependencies or deny connections outside the approved list.

If a dynamic input cannot be eliminated, clearly record its URI/revision/digest or sufficient metadata to identify it. Do not claim a build is reproducible when critical inputs remain unlocked or untracked.

## 12. Protecting the Boundary Between Build and Publish

Build jobs often need to execute source code and dependencies, so they may carry a lower trust level than publish jobs. Do not grant write access to official registries, release signing, or production deployment to a build job merely for convenience.

Recommended flow:

1. The build job runs in an isolated runner, receives identified source/config, and produces a candidate artifact.
2. The builder generates provenance bound to the artifact digest; the verify job has no publish credentials.
3. The verification job only reads the artifact/attestation and verifies signature, source, config, materials, and security gates.
4. A separate publish job receives short-lived credentials after policy passes, then pushes the exact verified digest.
5. The deploy job receives the artifact by digest and environment-scoped identity after approval.

Do not rebuild from source in the publish job if the goal is to release the exact inspected artifact. If transforming or repackaging is required, generate a new digest and new provenance for the new output, then re-run required gates. Any content modification invalidates evidence bound to the old digest.

## 13. Example Verifiable Build Flow

The example below describes a conceptual pipeline. Field names are not vendor-specific syntax.

```yaml
jobs:
  build:
    runner: isolated-build-runner
    permissions:
      source: read
      candidate_artifact: write
      release_registry: none
      production: none
    inputs:
      source_commit: immutable_commit_sha
      pipeline_config_revision: immutable_config_revision
      dependencies: locked_and_verified
      builder_image: approved_digest
    steps:
      - checkout_exact_source_revision
      - verify_lockfiles_and_materials
      - build_with_recorded_parameters
      - calculate_artifact_digest
      - store_candidate_by_digest

  attest_and_verify:
    needs: [build]
    identity: trusted_attestation_service
    permissions:
      candidate_artifact: read
      provenance: create_for_verified_invocation
      release_registry: none
    steps:
      - verify_builder_invocation
      - create_signed_provenance_for_artifact_digest
      - verify_source_config_materials_and_policy

  publish:
    needs: [attest_and_verify]
    condition: provenance_and_security_policy_pass
    identity: short_lived_publish_identity
    permissions:
      release_registry: write_designated_artifact
    input: verified_artifact_digest
    steps:
      - publish_existing_artifact_by_digest
```

In practice, the builder and attestation service may be integrated into the same platform. What matters is that the job running code cannot spoof the builder identity or obtain signing keys to fabricate arbitrary evidence. Release write permissions are granted only to the separate publish job after the verifier confirms the exact digest and policy.

## 14. Handling Input Changes and Rebuilds

Any change to inputs can change the artifact or the validity of provenance. You must define when a rebuild is required and when a new attestation must be generated.

| Change | Action Required |
|---|---|
| Source commit changes | Create a new invocation/build; provenance must reference the new commit. |
| Merge candidate/base changes | Rebuild the actual candidate; do not reuse old head provenance for a new merge tree. |
| Workflow/build script/template changes | Determine the new configuration revision; review and generate new provenance. |
| Dependency/lockfile changes | Resolve, verify, and record new materials; rebuild and re-run relevant gates. |
| Builder image/toolchain changes | Evaluate the new image/tool; record digest/version and generate new provenance. |
| Build parameter/feature flag changes | Determine impact, record new parameters, and rebuild if output is affected. |
| Artifact is transformed/repackaged | Compute a new digest and generate attestation for the post-transform output. |
| Artifact is copied to another registry | Verify the content digest is unchanged; retain the link to the original provenance. |

Do not edit old provenance to swap source/config/materials after the build. Provenance is a record of a specific invocation; when inputs or outputs change, generate new evidence. If an artifact is copied without changing its digest, you can retain the original provenance and record additional distribution/copy metadata per policy.

## 15. Testing and Verifying Builds

A verifiable build process needs to test both valid cases and tampered cases. Tests should include:

| Scenario | Expected Result |
|---|---|
| Source commit matches release candidate | Provenance records the exact repository and commit. |
| Workflow config pulled from unapproved revision | Policy rejects publish. |
| Dependency does not match lockfile/digest | Build fails before executing the package. |
| Builder image digest outside allowlist | Verification rejects the artifact. |
| Invalid attestation signature or untrusted signer | Do not publish/deploy. |
| Subject digest does not match inspected artifact | Reject evidence and block action. |
| Provenance missing critical materials | Incomplete status; block per policy. |
| Build job self-generates fake provenance | Verifier rejects because signer/builder identity is invalid. |
| Artifact modified after scan | Digest mismatch; must re-verify and re-scan. |
| Registry tag moved after verification | Deploy by approved digest, not by the new tag. |
| Build repeated with identical inputs | Compare digest or reproducibility results per project capability. |
| Secret value appears in provenance | Check fails; remove data and handle credential if exposed. |

Periodic testing should cover the verifier, trust root, key rotation, builder identity, and policy version. An attestation with a valid signature but wrong source/config must be rejected by content policy.

## 16. Investigating Provenance Mismatches

If source, config, dependency, builder, or artifact digest do not match, halt publish/deploy and investigate. Do not manually edit metadata to match an existing artifact.

Response procedure:

1. Record the artifact digest, attestation reference, signer identity, repository, commit, workflow, and invocation ID.
2. Verify signature, trust root, builder identity, and creation timestamp using an independent source.
3. Compare source/config revisions, lockfile, dependency digests, builder image, and parameters against the approved release candidate.
4. Check whether the runner/job had out-of-baseline changes, downloaded dynamic inputs, or made out-of-policy network access.
5. Identify which artifacts were scanned, published, or deployed under the mismatched digest.
6. Revoke potentially compromised credentials; check signing/publish identities and audit registry/production.
7. Isolate the runner/builder if signs of compromise exist; rebuild it from a verified image.
8. Rebuild from controlled inputs, generate new provenance, and re-run security gates.
9. Document root cause, blast radius, and remediation evidence.

If a builder identity or signing key is suspected, review all attestations generated during the affected window. Do not merely revoke the key and ignore previously signed artifacts; re-evaluate their trustworthiness and release status.

## 17. Evidence to Retain for Auditing

| Evidence | Required Fields | Purpose |
|---|---|---|
| Source snapshot | Repository URI, commit SHA, merge candidate, submodule/LFS revisions | Identify the exact source code built. |
| Build definition | Workflow/config repository, revision/digest, script/template/action references | Identify the process controlling the build. |
| Materials | Dependency name/version/source/digest, base image, and toolchain | Identify inputs outside source. |
| Invocation | Builder identity, run/job ID, timestamps, target, and non-secret parameters | Trace the execution instance. |
| Output | Artifact name/type/platform and digest | Identify the released content. |
| Provenance/attestation | Predicate type/version, signer, signature, subject, and materials | Prove source–builder–artifact linkage per policy. |
| Verification decision | Policy version, signer/builder allowlist, gate result, and allow/deny reason | Prove publish/deploy conditions were checked. |
| Release/deploy | Artifact digest, registry reference, environment, actor/identity, and timestamp | Connect build evidence to actual actions. |

Store evidence in a system with restricted access and tamper/deletion protection against build jobs. Maintain links across provenance, SBOM, security scans, artifact registry, and deployment audit logs. Do not store secret values, bearer tokens, or private keys in metadata. Retention periods must satisfy investigation needs and organizational audit requirements.

## 18. Implementation Checklist

- [ ] Source repository, commit SHA, merge candidate, submodules, and LFS objects are accurately identified.
- [ ] Workflows, reusable workflows, build scripts, Dockerfiles, and templates have revisions/digests recorded.
- [ ] Dependencies are locked and verified; actual materials are recorded in provenance.
- [ ] Builder image, compiler, SDK, plugins, and toolchain have approved versions/digests.
- [ ] Parameters and environment attributes affecting results are recorded; secret values do not appear in provenance.
- [ ] Checkout/build context is clean; dynamic inputs, generated source, and network dependencies are tracked.
- [ ] Builder identity is authenticated; code-executing jobs cannot obtain signing keys or forge attestations.
- [ ] Artifact digest is computed after content finalization and bound to the exact invocation.
- [ ] Provenance/attestation uses a supported schema with valid signature and accurate subject digest.
- [ ] Verifier checks signer, issuer, source, config, builder, materials, invocation, and security policy.
- [ ] Publish/deploy uses the exact verified digest; no rebuilding or pulling mutable tags.
- [ ] All source/config/dependency/toolchain/parameter/transform changes generate new build evidence when needed.
- [ ] Negative tests prove invalid, missing, or mismatched provenance is rejected.
- [ ] Audit logs connect source, build definition, materials, builder, artifact, policy, and deployment.
- [ ] Procedures exist to handle mismatches, revoke credentials, and evaluate artifacts when builder/signing identity is suspect.

Linking source code inputs with configuration, tooling, and build outputs establishes how and from what an artifact was built. When the builder records actual materials, generates signed provenance bound to the digest, and the release step verifies evidence against an independent policy, the pipeline can prove the relationship between reviewed source and deployed artifacts instead of relying solely on the green status of a CI run.
