# Provenance and Linking Source Code, Build Processes, and Artifacts

In the **Image Security and Software Supply Chain Fundamentals** chapter, this lesson explains provenance: verifiable evidence describing which source code produced an artifact, through which build process, on which builder, and with which dependencies. Provenance enables engineering and operations teams to trace from commit to deployed image, verify artifact origins, and detect unauthorized changes across the supply chain.

The **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, and distinguish containers from virtual machines. Learners practice building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. In container workflows, an image digest identifies the artifact; provenance describes how the artifact was created; signatures and verification policies determine whether the artifact is trustworthy enough to deploy.

## 1. What Is Provenance?

Provenance is verifiable information about the origin and creation process of a product. For software artifacts, provenance typically describes:

- The source code or repository supplying the inputs.
- The revision, commit, or source tree used to build.
- The build definition, such as Dockerfile, build scripts, and pipeline workflows.
- The builder and identity of the system executing the build.
- Build parameters, target platforms, and relevant environment details.
- Resolved dependencies or input materials.
- The output artifact, usually identified by cryptographic digest.
- Timestamp and identifier of the build invocation.

For container images, provenance answers: **Which source revision, which pipeline, which build definition, and which dependencies produced the image digest being deployed?**

A tag like `orders-api:1.4.2` is merely a reference label that can be moved to another image. A digest like `sha256:...` identifies artifact content. Provenance should be bound to a specific digest so verifiers know exactly which image the evidence describes.

## 2. The Chain Linking Source to Artifact

A build chain can be represented as follows:

```mermaid
flowchart LR
    SRC[Source repository<br/>commit / tree] --> CTX[Build context]
    DF[Dockerfile / build definition] --> RUN[Build invocation]
    CTX --> RUN
    DEP[Base images / dependencies] --> RUN
    BUILDER[Trusted builder<br/>identity / environment] --> RUN
    RUN --> ART[Container image<br/>OCI digest]
    RUN --> PROV[Provenance attestation]
    ART --> SIGN[Signature / verification]
    PROV --> SIGN
    SIGN --> DEPLOY[Deploy exact digest]
```

For the link to be meaningful, each component must be clearly identified:

1. **Source:** repository URI and immutable revision, e.g., commit ID.
2. **Build definition:** Dockerfile, workflows, and scripts governing how the artifact is built.
3. **Build invocation:** the specific command or pipeline run and its parameters.
4. **Builder:** the system performing the build and an identity verifiable by consumers.
5. **Materials/dependencies:** base images, packages, source archives, and resolved inputs.
6. **Artifact:** image manifest or image index identified by digest.
7. **Attestation:** structured record linking the artifact to those inputs and processes.

If any link is missing, operators may know which registry holds an image without knowing which commit, workflow, or builder produced it.

## 3. Distinguishing Tags, Image IDs, and Digests

Provenance must point to the exact artifact. Distinguish these identifiers:

| Identifier | Meaning | Suitable as Immutable Deployment ID? |
|---|---|---|
| Image tag | Human-readable name such as `1.4.2`, `stable`, `latest` | No; tags can be updated to point to different images |
| Docker image ID | Typically the digest of the image configuration object in the local store | Should not replace registry manifest digests in distribution policies |
| OCI manifest digest | Digest of the manifest describing config and layer descriptors for one image/platform | Yes |
| OCI index/manifest-list digest | Digest of an index pointing to multiple platform manifests | Yes; commonly used for multi-platform images |
| Layer digest | Digest of an individual layer blob | Does not represent the full image |

A tag can point to an OCI index covering `linux/amd64`, `linux/arm64`, and other platforms. When a client pulls for a platform, the registry/runtime picks the matching manifest. When policies verify provenance for multi-platform images, clarify whether attestations bind to the index digest or individual platform manifest digests and ensure the deployed digest matches the attestation subject.

Example digest reference:

```text
registry.example.com/platform/orders-api@sha256:0123456789abcdef...
```

The digest above is illustrative. In real workflows, capture the digest from push/build output or the registry—never fabricate or guess digests from tags.

## 4. Source Identity: Pinpointing Exact Source Code

### 4.1. Repository and Revision

Provenance should record the repository URI and an immutable revision. With Git, the commit ID is a standard anchor because it identifies the source tree contents and commit metadata via Git's object hash format.

Example source metadata:

```text
Repository: https://git.example.com/platform/orders-api
Revision:   8f3a...c91d
Ref:        refs/heads/release/1.4
```

Branch or tag names help humans yet can change. Policies should verify specific revisions rather than checking only that a branch is named `main` or a tag is named `release`.

### 4.2. Build Context Must Match Source

Docker builds take a build context as input files. A build context might hold uncommitted files, pre-generated files, or files filtered out by `.dockerignore`. Therefore, a commit ID alone might not describe all data actually sent to the builder.

To keep the source-to-build link clear:

- Build from a clean checkout of the selected commit.
- Never inject uncontrolled files into the build context.
- Use `.dockerignore` to exclude temporary files, credentials, and unnecessary artifacts.
- Record the build context digest or metadata if provided by the builder.
- Record submodule revisions and dependencies fetched during the build.
- Avoid downloading unpinned or time-varying dependencies without recording resolved versions.

### 4.3. Source Tags Do Not Replace Source Revisions

Building from the `main` branch at two different times can yield two different source trees. Provenance must record the actual checked-out revision, not just a branch name. For release builds, bind release tags to commit IDs and verify tags were not moved outside process.

## 5. Build Definition and Build Invocation

The build definition describes artifact creation logic, such as Dockerfiles, build scripts, CI workflows, and packaging steps. A build invocation is a specific execution of that process.

Two builds of the same commit can still produce different artifacts if:

- The Dockerfile or workflow differed at build time.
- Build arguments or environment variables differed.
- A base image tag was updated.
- A package repository returned newer dependencies.
- Builder versions or build platforms changed.
- The build context contained different files.
- Build commands pulled unpinned network resources.

Provenance must capture enough key factors so verifiers can explain differences. In SLSA provenance, fields split into build definition, resolved dependencies, and run details.

### 5.1. Recording Build Parameters

Non-sensitive parameters such as target platform, build target, compiler version, or feature flags may need to be recorded to explain an artifact.

Never pass secrets via Dockerfile `ARG` or `ENV` merely so the pipeline can log them. Build arguments may surface in metadata, provenance, caches, or logs depending on the builder. Use BuildKit secret mounts or credential providers for authentication data; provenance should only note that a secret input was used if needed, never the secret value itself.

### 5.2. Pinning Build Dependencies

Dockerfiles should pin base images by digest when ensuring exact build inputs:

```dockerfile
FROM eclipse-temurin:21-jre@sha256:0123456789abcdef... 
WORKDIR /app
COPY app.jar /app/app.jar
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

The digest above merely illustrates syntax; replace it with a valid digest from a trusted registry. For package managers, use lockfiles and resolved versions. Provenance should record digests of base images and critical dependencies rather than mutable tags alone.

## 6. Builder Identity and Build Environment

Builder identity answers which system performed the build. This can be:

- A CI workflow or build service with an authenticated identity.
- An organization-managed build platform.
- A builder declared in provenance with a specific URI/identifier.
- A build system running in an isolated environment with policies and audit logs.

Verifiers must never trust a self-asserted text string like `builder=trusted-ci` without verifying who issued the attestation. Builder identity must tie to a signature, certificate identity, or trust root accepted by policy.

Build environment attributes affecting trustworthiness include:

- How the builder is patched and managed.
- Who holds permissions to edit workflows and build definitions.
- Whether build jobs are isolated across repositories/tenants.
- Which credentials are granted to jobs and for how long.
- Through which channel artifacts and attestations are published.
- Whether logs and metadata are retained for investigations.

A signed provenance can still describe an insecure build if the builder was compromised or the workflow was maliciously altered. Signatures prove attestation origin per verified identity; they do not automatically guarantee every build step was benign.

## 7. Provenance Attestations and Related Standards

An attestation is a structured statement about a subject accompanied by a predicate describing an attribute or event. For container images, the subject typically contains the artifact name and digest. The predicate may represent build provenance, an SBOM, or verification results.

### 7.1. in-toto Statement

in-toto provides a statement model with primary fields:

- `_type`: statement format version.
- `subject`: artifact described by the statement, usually with digests.
- `predicateType`: type of claim.
- `predicate`: specific contents of the claim.

Abbreviated example illustrating structure:

```json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "registry.example.com/platform/orders-api",
      "digest": {
        "sha256": "0123456789abcdef..."
      }
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://example.com/buildtypes/container-image/v1",
      "externalParameters": {
        "platform": ["linux/amd64"]
      },
      "resolvedDependencies": [
        {
          "uri": "git+https://git.example.com/platform/orders-api",
          "digest": {
            "gitCommit": "8f3a...c91d"
          }
        }
      ]
    },
    "runDetails": {
      "builder": {
        "id": "https://ci.example.com/builders/container-release"
      }
    }
  }
}
```

This is a condensed conceptual example showing the relationship between subject and predicate; it is not complete production provenance. Production attestations must conform to the chosen predicate schema and requirements, capture complete metadata, and be signed/issued under the organization's trust model.

### 7.2. SLSA Provenance

SLSA (Supply-chain Levels for Software Artifacts) provides a framework for assessing and improving software supply chain assurances. SLSA provenance describes how an artifact was built and equips verifiers to inspect source, builder, build definition, and dependencies.

In SLSA provenance v1, key sections include:

| Section | Typical Contents |
|---|---|
| `buildDefinition.buildType` | Type of build platform or build process |
| `buildDefinition.externalParameters` | Input parameters supplied by the build caller |
| `buildDefinition.internalParameters` | Internal build platform parameters if applicable |
| `buildDefinition.resolvedDependencies` | Resolved source, base images, and dependencies |
| `runDetails.builder.id` | Builder identifier |
| `runDetails.metadata` | Invocation ID, start/finish timestamps, and run metadata |
| `runDetails.byproducts` | Secondary build outputs if any |

SLSA levels indicate assurance levels against the framework's requirements and applicable version. Generating a provenance file or passing a `--provenance` flag does not automatically mean a build achieves a specific SLSA level. You must evaluate source controls, build platform hardening, builder protections, and verification workflows against that level's requirements.

### 7.3. DSSE and Attestation Signatures

DSSE (Dead Simple Signing Envelope) is an envelope format for domain-separated payload signing. An in-toto Statement can be wrapped in a DSSE envelope and signed using keys or identity-based signing.

Verifiers must check:

1. Signature validity against an accepted trust root or certificate.
2. Issuer/builder identity matches policy.
3. Payload matches the expected statement/predicate type.
4. Subject digest matches the artifact under verification.
5. Predicate contents satisfy source and build workflow rules.

Simply parsing attestation JSON does not prove authenticity. Simply checking the signature is likewise insufficient without verifying subject, predicate, and policy-trusted identity.

## 8. Distinguishing Provenance, Signatures, SBOMs, and Scan Results

Supply chain metadata types are used together yet answer different questions:

| Component | Question Answered | Does Not Automatically Prove |
|---|---|---|
| Provenance | From which source and process was the artifact built? | Artifact has zero vulnerabilities or safe build logic |
| Signature | Was the artifact/attestation signed by a trusted identity and untouched? | Artifact content is benign or builder was uncompromised |
| SBOM | Which packages/components are inside the artifact? | Packages have zero flaws or artifact came from approved source |
| Vulnerability scan | Which issues were detected against DB/rules at scan time? | Zero unknown or scanner-missed vulnerabilities |
| Reproducible build | Can an identical artifact be rebuilt from described inputs and environment? | Original build was safe if inputs or builder were compromised |

A reliable workflow combines provenance, signatures, SBOMs, vulnerability scanning, and deployment policies. Each piece of evidence contributes a distinct perspective.

## 9. Generating Container Image Provenance with BuildKit/Buildx

Docker Buildx with BuildKit can generate provenance and SBOM attestations during builds. Example:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/platform/orders-api:1.4.2 \
  --push \
  --provenance=mode=max \
  --sbom=true \
  --metadata-file build-metadata.json \
  .
```

Flags explained:

- `--platform` specifies target platforms to build.
- `--tag` sets the reference name for the image.
- `--push` pushes the image to the registry.
- `--provenance=mode=max` instructs BuildKit to produce provenance with richer metadata than minimal mode.
- `--sbom=true` requests SBOM attestation generation when BuildKit and an SBOM generator are configured.
- `--metadata-file` writes build result metadata, including the image digest.
- `.` specifies the build context.

Provenance/SBOM flags and metadata schemas depend on Docker Buildx/BuildKit versions. Pipelines should pin and log builder versions and inspect actual outputs.

### 9.1. Capturing the Digest After Push

Inspect the image in the registry:

```bash
docker buildx imagetools inspect registry.example.com/platform/orders-api:1.4.2
```

Record the image index or manifest digest returned by the registry. You can read the build metadata file to extract the digest rather than relying on tags to identify artifacts.

At deployment, reference by digest:

```bash
docker pull registry.example.com/platform/orders-api@sha256:0123456789abcdef...
```

Digests must come from actual build/push results. The example string above is not usable.

### 9.2. Provenance Does Not Replace Signatures

BuildKit can generate provenance attestations and store them with the artifact using registry/OCI mechanisms supported by the builder. To verify authenticity, organizations must also verify attestation origin and corresponding trust policies. Depending on setup, use key-based signing, keyless identity, or build-platform-managed signing.

Never assume enabling `--provenance` automatically gives the image a signature accepted by production policies. Check how attestations are stored, signed, and whether your verifier supports that format.

## 10. Signing and Verifying Images and Attestations

### 10.1. Signing an Image by Digest

With Sigstore Cosign in a pipeline supporting OIDC identities, sign an image digest:

```bash
cosign sign --yes \
  registry.example.com/platform/orders-api@sha256:0123456789abcdef...
```

In keyless mode, Cosign retrieves identity from the supported OIDC environment and obtains a short-lived certificate. In key-based mode, signing requires the appropriate key and separate key lifecycle/rotation workflows.

### 10.2. Verifying an Image Signature

Example verifying by certificate identity and OIDC issuer:

```bash
cosign verify \
  --certificate-identity="https://ci.example.com/workflows/release.yml@refs/heads/main" \
  --certificate-oidc-issuer="https://token.actions.example.com" \
  registry.example.com/platform/orders-api@sha256:0123456789abcdef...
```

The identity and issuer above are illustrative placeholders. In practice, specify the exact identity/issuer issued by your CI and authorized by policy. Never accept just any valid certificate simply because the signature checks out; constrain identity to trusted repositories, workflows, refs, or builders.

### 10.3. Signing a Provenance Attestation

If a pipeline emits an in-toto-compatible SLSA provenance predicate, sign and attach it to the image digest using Cosign:

```bash
cosign attest --yes \
  --type slsaprovenance \
  --predicate provenance.json \
  registry.example.com/platform/orders-api@sha256:0123456789abcdef...
```

`provenance.json` must be a valid predicate matching the chosen attestation type; never treat arbitrary JSON as valid provenance. In production pipelines, prefer provenance generated directly by a trusted builder while keeping the link to the output digest intact.

### 10.4. Verifying an Attestation

```bash
cosign verify-attestation \
  --type slsaprovenance \
  --certificate-identity="https://ci.example.com/workflows/release.yml@refs/heads/main" \
  --certificate-oidc-issuer="https://token.actions.example.com" \
  registry.example.com/platform/orders-api@sha256:0123456789abcdef...
```

This verifies the attestation type, signature, and specified identity. Afterward, still inspect the predicate to verify source repository, commit, build type, builder identity, resolved dependencies, and subject digest against policy. Signature verification alone does not automatically guarantee provenance meets all security rules.

## 11. Pre-Deployment Provenance Verification Policy

A policy might require:

- Artifact referenced by digest, never solely by mutable tag.
- Attestation subject digest matches the digest of the image being deployed.
- Signature/attestation valid against configured trust roots.
- Certificate identity belongs to an allowed repository and release workflow.
- Source revision resides in an approved repository and ref.
- Build definition matches a trusted build platform type.
- Builder identity is on the list of permitted builders.
- Dependencies/base images satisfy pinning and trusted-source rules.
- Build parameters contain no values outside an allowlist.
- SBOM and scan results satisfy additional policy gates if required by the organization.

Illustrative pseudo-policy:

```text
ALLOW image IF
  image.digest == provenance.subject.digest
  AND signature.identity == approved_release_workflow
  AND provenance.source.repository == approved_repository
  AND provenance.source.revision == approved_commit
  AND provenance.builder.id IN trusted_builders
  AND provenance.buildType IN approved_build_types
  AND provenance.materials satisfy dependency_policy
```

This is pseudo-policy illustrating logic, not syntax for a specific policy engine. When implementing, translate rules to your active admission/policy tool and test both compliant and non-compliant cases.

## 12. Integrating Provenance into CI/CD Workflows

A pipeline can be structured in these steps:

1. Check out the approved source revision.
2. Verify a clean working tree/build context and record the commit.
3. Resolve dependencies from lockfiles or pinned sources.
4. Run tests, linters, and source checks per policy.
5. Build the image using a managed builder.
6. Generate provenance and SBOM attestations.
7. Push the image under a release tag and capture the digest.
8. Sign the image/attestations using the pipeline's identity.
9. Verify signatures, subject digest, and predicate fields.
10. Promote that exact digest across staging and production.

Do not rebuild the image per environment if your goal is proving the exact tested artifact reaches production. Promote the digest and supply runtime configuration separately per environment.

### 12.1. Protecting Pipeline Identity

A workflow identity is trustworthy only when permissions to edit workflows and publish artifacts are controlled. Ensure you:

- Restrict who can modify release workflows and build scripts.
- Require reviews for changes to Dockerfiles, pipelines, and dependency lockfiles.
- Use short-lived tokens and least privilege for jobs.
- Separate build, signing, and deployment permissions when required by your threat model.
- Isolate untrusted pull-request builds from release secrets.
- Harden runners/agents, caches, and artifact storage.
- Log invocation IDs and retain evidence long enough for audits.

If an attacker can edit a workflow to build malicious source code and sign it with a legitimate release identity, signatures will still verify cleanly. Thus policies must check source, ref, workflow, and review rules—not certificates alone.

## 13. Reproducible Builds and Provenance

A reproducible build is the ability to recreate the exact same artifact from the same inputs and controlled build environment. Provenance records origin and build steps; reproducibility lets an independent party rebuild and compare outputs.

The two concepts complement each other yet are not identical:

- Having provenance does not guarantee a build is reproducible.
- Reproducing an artifact still requires checking whether inputs and builders are trustworthy.
- Two builds from the same commit can yield different digests if timestamps, file ordering, dependencies, or metadata are non-deterministic.
- Multi-platform images contain multiple manifests; compare digests at the right level.

To improve build reproducibility:

- Pin base images and dependencies by digest/version/lockfile.
- Control timestamps, locale, timezone, and build environments where they affect outputs.
- Avoid fetching unpinned dependencies during builds.
- Use well-defined build toolchains and compiler versions.
- Minimize non-deterministic data inside image metadata.
- Verify output via an independent build in a controlled environment.

## 14. Common Issues in Generating and Verifying Provenance

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Provenance records only branch, no commit | Pipeline passed only dynamic ref | Record exact revision/commit ID from checkout |
| Tag points to new image while attestation is old | Mutable tag was overwritten | Verify and deploy by digest; check subject digest |
| Subject digest mismatches deployed image | Attestation attached to different manifest/index or artifact changed | Check digest level and platform; reject on policy mismatch |
| Provenance lacks base image/dependencies | Builder omitted materials or build fetched untracked dependencies | Pin dependencies and configure builder to emit resolved dependency metadata |
| Valid signature yet unauthorized source | Only signature verified, not predicate | Add policy checks for repository, revision, workflow, and builder |
| Buildx creates provenance yet verifier misses it | Attestation not pushed/stored properly or registry/tool lacks storage support | Check Buildx/BuildKit version, registry, and attestation storage format |
| `cosign verify-attestation` fails | Wrong identity/issuer, unsigned attestation, or subject digest mismatch | Verify certificate identity, issuer, signature, and subject |
| Provenance contains sensitive info | Build args or metadata captured secrets | Rotate secrets, use BuildKit secret mounts, and sanitize provenance inputs |
| Two builds produce different digests | Differing dependencies, timestamps, builders, or build contexts | Compare materials, parameters, environment, and build definitions |
| Builder identity asserted without verification | Trusted plain text field in predicate | Verify signature and trust identity from the build platform |

## 15. Lab: Creating and Checking Source–Build–Image Links

Perform in an authorized lab repository and registry. Replace example values with real repository, image, and environment identities.

### 15.1. Record Source Revision

```bash
git status --short
git rev-parse HEAD
git remote get-url origin
```

Confirm a clean working tree or explicitly document any modifications entering the build context. Save the commit ID and repository URI in pipeline metadata.

### 15.2. Build Image and Provenance

```bash
docker buildx build \
  --tag registry.example.com/lab/orders-api:1.4.2 \
  --push \
  --provenance=mode=max \
  --sbom=true \
  --metadata-file build-metadata.json \
  .
```

Inspect build output and the metadata file to extract the digest. Never use the tag as the final identifier.

### 15.3. Inspect Registry Digest

```bash
docker buildx imagetools inspect registry.example.com/lab/orders-api:1.4.2
```

Record the image index/manifest digest. Identify the target deployment platform and ensure the provenance subject matches that exact artifact.

### 15.4. Sign and Verify

In CI with a configured identity, sign the digest with Cosign using your organization's keyless or key-based mechanism. Then verify the signature and attestation against allowlisted identities/issuers. Never copy example identity values from this lesson into production policies.

### 15.5. Inspect the Predicate

Verify these fields:

- Does the subject digest match the digest retrieved from the registry?
- Do the source repository and commit match the reviewed repository/revision?
- Are build type and builder ID on the trusted list?
- Are base images and dependencies pinned/resolved as expected?
- Do invocation ID and build timestamps align with CI logs?
- Are unexpected parameters or sensitive data present in the provenance?

### 15.6. Deploy by Digest

Once policy verification passes, use the verified digest in the deployment manifest:

```yaml
services:
  api:
    image: registry.example.com/lab/orders-api@sha256:0123456789abcdef...
```

The digest above is a placeholder. Replace it with the real digest verified from the registry and attestation. When promoting across environments, keep the exact same digest and vary only environment-specific runtime configs.

## 16. Operational Principles

- Link source revision, build definition, builder identity, dependencies, and artifact digest inside provenance.
- Use immutable commits/revisions instead of branch names as source evidence.
- Build from clean contexts and record actual inputs.
- Pin base images and dependencies; restrict unverified download sources.
- Never put secrets into `ARG`, `ENV`, build logs, or provenance.
- Bind provenance to the exact OCI manifest/index digest.
- Distinguish provenance, signatures, SBOMs, scan results, and reproducible builds.
- Verify signatures alongside certificate identity/issuer and inspect predicate contents against policy.
- Protect workflows, builders, runners, credentials, and attestation publishing permissions.
- Promote the exact same digest across environments rather than rebuilding distinct artifacts.
- Reject deployments if subject digest, source, builder, or build parameters violate policy.
- Store invocation metadata and evidence for post-incident investigations.

## 17. Conclusion

Provenance establishes a verifiable chain connecting source code, build processes, builders, dependencies, and published container images. For images, the subject digest is the critical anchor: it identifies the exact artifact described by the provenance. Tags label releases for humans, while digests fix immutable content for verification and deployment.

Combining SLSA provenance, in-toto Statements, DSSE/Cosign signatures, SBOMs, and policy verification allows organizations to evaluate artifacts based on origin and creation integrity. Evidence holds value only when builder identities are trusted, predicate contents are inspected, and digests remain unchanged from build to deployment. This forms the foundation for traceability, auditing, and mitigating artifact substitution across the container supply chain.
