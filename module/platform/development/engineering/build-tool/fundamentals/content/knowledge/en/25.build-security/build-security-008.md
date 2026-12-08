# Build Provenance Attestation and Binding Artifacts to Inputs

A JAR file produced by running Gradle typically passes through several stages: saved in CI, uploaded to a repository, placed inside a container image, deployed to a staging environment, and finally released to production. During a security incident or version investigation, knowing only the filename and version is insufficient. The team needs to answer questions such as: from which commit was this artifact built, by which workflow, using which JDK and Gradle version, which dependencies were resolved, which builder ran the build, and whether the deployed file is the exact file that was verified.

**Build provenance** is structured information describing the origin and creation process of an artifact. An **attestation** is a verifiable statement, typically bound to an artifact by digest and signed by a trusted identity or key. When provenance is properly generated and signed, release systems can verify whether an artifact came from permitted sources, workflows, builders, and inputs.

This lesson explains how to bind artifacts to build inputs, how to generate and sign attestations, how to verify them in pipelines, and what limitations must be understood when using provenance.

## 1. Why Is Build Provenance Attestation Needed?

Suppose a pipeline produces:

~~~text
order-service-2.4.1.jar
~~~

The filename indicates the project and version by naming convention. It does not prove:

- The file was built from a reviewed commit.
- The build ran in the repository's official workflow.
- Dependencies matched an approved lockfile.
- The JDK and Gradle matched the versions required by the organization.
- The artifact was not swapped after testing.
- The file downloaded from the repository is the file CI produced.
- An authorized person or workflow released the file.

If a JAR is replaced during upload, caching, or copying to another system, the filename can remain identical. If a pipeline ran from an untrusted branch with publish permissions, the artifact version does not tell recipients the build's origin.

Provenance creates a verifiable record of the link between an artifact and the process that produced it. Recipients can inspect the file digest, the attestation signature, the builder identity, and the inputs recorded in the statement.

~~~mermaid
flowchart TD
    A[Source commit and build inputs] --> B[Trusted CI builder]
    B --> C[Build and test]
    C --> D[Artifact]
    D --> E[Compute artifact digest]
    B --> F[Build provenance]
    E --> F
    F --> G[Sign attestation]
    G --> H[Publish artifact and attestation]
    H --> I[Verify before promotion or deployment]
~~~

An attestation must bind to the exact artifact via digest. Having only a JSON file stating the build succeeded without identifying a specific artifact gives recipients no way to know which file the attestation applies to.

## 2. Distinguishing Provenance, Attestation, Signatures, and SBOMs

These concepts complement each other but do not replace one another.

| Concept | Question Answered | Typical Contents |
|---|---|---|
| Build provenance | How and from which inputs was the artifact built? | Source revision, builder, workflow, parameters, dependencies, timestamps |
| Attestation | Is there a verifiable statement about a specific subject? | Subject digest, predicate type, attested contents |
| Digital signature | Who signed this content and has it changed? | Signature bound to payload, identity, or public key |
| SBOM | Which software components does the artifact contain or depend on? | Package, version, supplier, license, dependency relationships |
| Checksum | Does the current file match the hashed bytes? | SHA-256 or other digest |
| Build log | Which tasks ran and what did logs record? | Console output, task outcomes, warnings, errors |
| Build Scan | What characteristics and performance did the observed build have? | Task timeline, dependency resolution, environment data per configuration |

An SBOM can list Jackson, JUnit, and Spring Boot in an artifact. It does not by itself prove from which commit or workflow the artifact was built. Provenance can record dependencies/materials used, but does not necessarily supply an inventory as detailed as an SBOM.

Checksums compare file contents; they do not say who built the file. Signatures prove a payload was signed by the corresponding identity/key and unchanged since signing, yet the value of an attestation still depends on whether the verifier trusts that identity and its policies.

Build logs are useful operational evidence, but normal logs can be missing, edited, or not cryptographically bound to the artifact. Signed attestations bound by digest can travel with the artifact across systems while preserving verifiable integrity.

## 3. Artifacts Must Be Identified by Digest

Artifact names, versions, or repository paths are not strong enough content identifiers. A file's contents can be swapped while keeping its name unchanged. A cryptographic digest identifies the exact byte contents of an artifact.

SHA-256 example:

~~~bash
sha256sum build/libs/order-service-2.4.1.jar
~~~

PowerShell:

~~~powershell
Get-FileHash -Algorithm SHA256 -LiteralPath 'build/libs/order-service-2.4.1.jar'
~~~

Output looks like:

~~~text
Algorithm : SHA256
Hash      : <64-hex-character-digest>
Path      : .../order-service-2.4.1.jar
~~~

The digest in this example is a placeholder. When generating real provenance, the pipeline must compute the digest from the final artifact file after building and packaging finish.

An example subject entry inside an attestation can contain:

~~~json
{
  "name": "order-service-2.4.1.jar",
  "digest": {
    "sha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
  }
}
~~~

The value above illustrates the format only. Real digests must be computed from the exact file being attested.

### Why Use Digests Instead of Versions Alone?

Two files can share the name `order-service-2.4.1.jar` while having different contents. When an attestation binds to SHA-256, verifiers can recompute the digest of the received file and compare it against the attestation's subject.

- Matching digest: the file has the exact same byte contents as the attested subject, assuming the hash algorithm remains secure.
- Mismatched digest: the file is not the exact content referenced by the attestation.
- Same name, different digest: must not be treated as the same artifact.

The digest is the bridge between the physical file and the provenance statement. Names and versions remain helpful for humans, but should not replace digests in verification.

## 4. What Should Provenance Describe?

A useful provenance record typically captures four groups of information:

1. **Subject:** the specific artifact produced, identified by name and digest.
2. **Builder:** the system or identity that executed the build.
3. **Build definition/invocation:** build type, workflow, parameters, and relevant configurations.
4. **Materials:** source revisions, dependencies, plugins, toolchains, and other inputs used.

Example fields:

| Group | Information to Record |
|---|---|
| Artifact | Name, type, SHA-256, version, media type if applicable |
| Source | Repository URI, commit SHA, source ref, subdirectory or source tree digest |
| Builder | CI platform, builder identity, workflow identity, runner/image |
| Build definition | Build type, workflow file, target tasks, parameters |
| Dependencies | Gradle distribution, plugins, library coordinates, resolved versions |
| Toolchain | JDK vendor/version, compiler version, OS/architecture, external tools |
| Invocation | Run ID, attempt, trigger, start/end timestamps |
| Output | Artifact digest, file path, publication coordinates, image digest if applicable |
| Verification | Signatures, certificate identity, issuer, or key identifier |

Not every system supports or can record all fields. Distinguish truly observed data from guessed data. If a pipeline does not know the JDK vendor or capture the dependency graph, do not fabricate plausible-looking values.

### Materials and Parameters

Materials typically describe inputs resolved or consumed during the build, such as source commits, dependency artifacts, and build tool distributions. Parameters describe values influencing how the build ran, such as requested tasks, build targets, feature flags, or configuration options.

Do not place secrets in provenance. Record variable names or credential types if needed for auditing, never tokens, passwords, private keys, or confidential values. Provenance may be distributed more broadly than internal logs; treat it as metadata readable by multiple parties.

## 5. Binding Provenance to Source Revisions

To prove an artifact was built from a specific source version, provenance must record the exact repository and revision.

Commonly recorded details:

- Repository URI or source repository identifier.
- Full commit SHA, not just a branch name.
- Ref/branch/tag at build time.
- Source tree or archive digest if available.
- Subdirectory or path if the build uses only part of a monorepo.
- Submodule revisions or Git-sourced dependencies if they affect the build.

A branch such as `main` is a movable reference. Over time, `main` points to different commits. A commit SHA pinpoints specific historical content.

Example commands to capture revision state:

~~~bash
git rev-parse HEAD
git status --short
git submodule status
~~~

Before releasing, pipelines can require a clean working tree or record modifications when building from a patched source archive. A build from a checkout with uncommitted local modifications should not be represented as built solely from a clean commit without additional inputs.

In a monorepo, recording only the repository commit may not explain which subset of source actually affected the artifact. You can also record the built path/module and a digest of the sub-tree or build-system-managed source inputs.

## 6. Binding Provenance to Dependencies and Build Tools

Java artifacts depend on many inputs beyond source code:

- Gradle Wrapper distribution.
- Gradle plugins and convention plugins.
- JDK/toolchains and compiler options.
- Maven artifacts or Gradle module metadata.
- BOMs, platforms, dependency constraints, and lockfiles.
- Annotation processors and code generators.
- External tools such as `protoc`, Node, Docker, or native compilers.
- Build scripts and version catalogs.

Provenance should describe key inputs thoroughly enough for verifiers to understand the environment that produced the artifact.

### Gradle Dependency Locking

Lockfiles record resolved versions for configurations with locking enabled:

~~~kotlin
dependencyLocking {
    lockAllConfigurations()
}
~~~

After resolving dependencies:

~~~bash
./gradlew build --write-locks
~~~

Lockfiles make version selection reproducible. They do not prove downloaded JAR contents are trustworthy or untampered.

### Dependency Verification

Gradle can verify dependency checksums/signatures against metadata:

~~~bash
./gradlew --write-verification-metadata sha256 help
~~~

Generated metadata must be inspected and managed in version control. Verification checks whether downloaded dependency artifacts match configured trusted values.

### Toolchains and Wrapper

Provenance can record Gradle version and JDK used:

~~~bash
./gradlew --version
java -version
~~~

`java -version` reports the Java on the shell process's `PATH`; it is not necessarily the JDK toolchain used by `JavaCompile`. When using Gradle toolchains, provenance should capture details from actual task/toolchain configuration rather than inferring solely from the runner's default Java.

Strong provenance does not just say "Java 21". If policy requires, record vendor, runtime/build image digest, architecture, and compiler implementation. Detail levels should match what can genuinely be observed.

## 7. Attestations and the in-toto Statement Structure

A common way to represent attestations is the **in-toto Statement**. A statement has a subject and a predicate.

- `subject` identifies the artifact or object being attested.
- `predicateType` defines the type of information contained in the predicate.
- `predicate` contains data conforming to that schema.

Condensed illustrative example:

~~~json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "order-service-2.4.1.jar",
      "digest": {
        "sha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
      }
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://example.com/gradle-build/v1",
      "externalParameters": {
        "repository": "https://example.com/acme/order-service",
        "revision": "0123456789abcdef0123456789abcdef01234567",
        "tasks": [":app:build"]
      },
      "resolvedDependencies": [
        {
          "uri": "https://services.gradle.org/distributions/gradle-8.10.2-bin.zip",
          "digest": {
            "sha256": "<verified-distribution-digest>"
          }
        }
      ]
    },
    "runDetails": {
      "builder": {
        "id": "https://ci.example.com/builders/production"
      },
      "metadata": {
        "invocationId": "run-12345",
        "startedOn": "2026-11-13T08:00:00Z",
        "finishedOn": "2026-11-13T08:04:30Z"
      }
    }
  }
}
~~~

This is a structural example illustrating the link between `subject`, `buildDefinition`, and `runDetails`; it is not a complete production-ready provenance file. A SLSA implementation must conform to the schema and requirements of the specific predicate version, including required fields and valid data types.

### Why Does Predicate Type Matter?

A statement can attest to many different things: build provenance, SBOMs, test results, or security scan outcomes. `predicateType` tells verifiers which schema to use when interpreting the contents.

Do not use a generic predicate type and add arbitrary undocumented fields. Use standard predicates where appropriate; if an internal schema is needed, define explicit versioning, semantics, and verification policies.

## 8. SLSA Provenance and Builder Trust Levels

SLSA (Supply-chain Levels for Software Artifacts) is a framework of practices to improve software supply chain security. SLSA provenance describes relationships among artifact, build definition, builder, and materials.

Key concepts:

- **Build platform/builder:** the system executing the build and generating provenance.
- **Build definition:** how the build is specified, including build type and parameters.
- **Resolved dependencies/materials:** inputs resolved and used in the build.
- **Run details:** details about the specific run and builder identity.
- **Provenance authenticity:** the ability to verify provenance genuinely came from a trusted builder.

SLSA levels describe requirements on how builds are controlled and the trustworthiness of provenance. Merely adding a JSON file with a `builder` field does not automatically achieve a SLSA level. You must meet the specification version's requirements for the target level and use a builder capable of producing trustworthy provenance.

Do not claim a SLSA level solely because the pipeline signs a JSON file. Identify the specification version, scope, and evidence provided by the builder.

### Trusted Build Services

A trusted builder must be able to demonstrate:

- Workflows are defined by controlled configurations.
- Source revisions and build parameters are captured.
- Builds run in an environment with a clear identity.
- Provenance is generated by the build platform itself, not by an arbitrary script after the artifact is created.
- Users cannot arbitrarily spoof builder identities or alter provenance contents.
- Artifacts are bound via exact digests.
- Release processes can verify provenance against policies.

If a developer generates a provenance file locally on their machine and signs it with a personal key, that may be a developer-issued attestation, but it is not equivalent to evidence from an organization-trusted CI builder.

## 9. DSSE and Protecting Attestations

DSSE (Dead Simple Signing Envelope) is an envelope format for signing payloads in a way that binds the payload type and signed contents. It is commonly used with in-toto attestations.

Conceptually, the envelope holds:

- Payload: statement, typically Base64-encoded.
- Payload type: the type of signed content.
- Signatures: one or more signatures over the payload per DSSE rules.

During verification, tools check the signature over the exact payload type and signed bytes. This prevents reinterpreting the same payload under different semantics not bound by the signature.

Signatures protect integrity and authenticate the signing source per trust configuration. They do not automatically prove every field inside the payload is truthful. If an untrusted builder generates false provenance and signs it with an identity accepted by the verifier, the signature is cryptographically valid yet the attestation is untrustworthy operationally.

Therefore, attestation verification has two parts:

1. Cryptographic verification: the signature is valid and the payload was not altered.
2. Policy verification: the signer/builder is authorized to attest to this type of artifact and the claims in the predicate satisfy requirements.

## 10. Signing Provenance: Managed Keys and Keyless Signing

There are two common implementation approaches.

### Signing with Managed Keys

The organization creates and manages a key pair:

- Private key used for signing.
- Public key distributed to verifiers.
- Key identifier or certificate helping select the key.
- Rotation, backup, revocation, and access control procedures.

Private keys must be stored in a secret manager, HSM, or dedicated signing service. Never commit private keys to source repositories, write them to logs, or bake them into Docker build images.

The advantage is organizational control over the key lifecycle. In return, you must operate key security, rotation, access control, and revocation.

### Keyless Signing

Keyless signing uses a workload identity issued during a CI session, typically via an OIDC identity token. The signing tool exchanges the token for a short-lived certificate bound to identity claims. Signatures and certificates may be recorded in a transparency log depending on the ecosystem.

Verifiers must check:

- Trusted certificate chain.
- Correct OIDC issuer.
- Certificate identity matching the repository/workflow/organization per policy.
- Valid signature.
- Transparency evidence verified per configuration.
- Artifact digest matching the subject.

Keyless does not mean trustless. The verifier still decides which issuers and identities are accepted. If policy checks only "valid signature" without checking signer identity, an unauthorized workflow could issue attestations that the verifier still accepts.

## 11. Generating Digests and Provenance in a Gradle Pipeline

Gradle builds the artifact, while CI typically has complete context on source checkout, workflow identity, and run metadata to generate reliable provenance.

Example build task:

~~~bash
./gradlew clean :app:build
~~~

Suppose the JAR resides at:

~~~text
app/build/libs/order-service-2.4.1.jar
~~~

Once the build succeeds, the pipeline computes the digest:

~~~bash
sha256sum app/build/libs/order-service-2.4.1.jar
~~~

In PowerShell:

~~~powershell
Get-FileHash -Algorithm SHA256 -LiteralPath 'app/build/libs/order-service-2.4.1.jar'
~~~

Next, the CI system creates a provenance statement from observed facts:

- Checked-out commit SHA.
- Repository and source ref.
- Workflow file and workflow revision.
- Builder identity.
- Gradle Wrapper version.
- Actual JDK/toolchain.
- Tasks/targets executed.
- Lockfiles and resolved dependencies.
- Digest of the newly built artifact.

Crucially, the digest must be computed after the final artifact is produced. If the pipeline modifies the JAR, adds metadata, or repacks the archive after computing the digest, the subject will no longer match the final file. Define a clear boundary: build completes, artifact is frozen, digest is computed, provenance is generated and signed, and only then is it published.

## 12. Conceptual CI Pipeline Example

A workflow can consist of these steps:

~~~yaml
name: Build and attest

on:
  push:
    tags:
      - "v*"

permissions:
  contents: read
  id-token: write

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout source
        uses: actions/checkout@<pinned-commit>

      - name: Set up JDK
        uses: actions/setup-java@<pinned-commit>
        with:
          distribution: temurin
          java-version: "21"

      - name: Build
        run: ./gradlew clean :app:build

      - name: Create artifact digest
        run: sha256sum app/build/libs/order-service.jar

      - name: Generate and sign provenance
        run: |
          # Invoke the organization's trusted provenance generator.
          # Bind the statement subject to the exact JAR digest.
          # Sign using the CI workload identity.
          echo "Generate and attest with approved tooling"
~~~

`<pinned-commit>` values and placeholder commands must be replaced with organization-approved action/tool versions and integrations. Do not use movable action tags if policy requires pinning actions by commit SHA.

In this example, `id-token: write` illustrates a permission commonly required for keyless identity flows on some CI platforms. Actual permissions depend on the signing tool and platform. Grant least privilege and only to jobs that sign.

### Why Should Building and Attesting Happen in the Same Trusted Workflow?

If one job builds an artifact and uploads it, and another workflow downloads the file and generates provenance without verifying its origin, the link between build and artifact can be lost. An attesting workflow must verify the received artifact's digest, origin, run identity, and build metadata.

Ideally, provenance is generated by the builder itself or a tightly controlled step in the same pipeline. If using a separate attestor, there must be a reliable mechanism authenticating the artifact source and run metadata.

## 13. Using Cosign to Sign and Verify Blob Attestations

Cosign in the Sigstore ecosystem can sign artifacts and attestations. For a JAR file, the general approach is:

1. Create the predicate/provenance document.
2. Bind the subject digest to the JAR.
3. Wrap in an attestation envelope and sign.
4. Store the bundle/attestation alongside the artifact or in a transparency/registry service.
5. Verify the signature and signer identity before using the artifact.

An illustrative command using keyless signing for a blob:

~~~bash
cosign attest-blob \
  --yes \
  --predicate provenance.json \
  --type slsaprovenance \
  order-service.jar
~~~

Depending on the Cosign version and bundle storage method, you may need to specify bundle paths or output flags. Check CLI help for your pinned version and organizational attestation storage practices.

With managed keys, the signing command can specify a private key:

~~~bash
cosign attest-blob \
  --key cosign.key \
  --predicate provenance.json \
  --type slsaprovenance \
  order-service.jar
~~~

Never put real private keys in the repository. Examples illustrate command flow only; private keys must come from a secret manager or controlled signing service.

When verifying a blob attestation, specify an appropriate trust policy, such as certificate identity and OIDC issuer in keyless flows, or a trusted public key in key-based flows. Syntax depends on Cosign version and bundle type:

~~~bash
cosign verify-blob-attestation \
  --bundle order-service.jar.bundle \
  --type slsaprovenance \
  --certificate-identity "https://ci.example.com/workflows/release.yml@refs/tags/v2.4.1" \
  --certificate-oidc-issuer "https://token.actions.example" \
  order-service.jar
~~~

Identity and issuer values here are illustrative placeholders. Use the exact claims issued by your real CI issuer and organizational policies. Checking only that the verify command exits 0 is insufficient if the identity selector is too broad.

For container image artifacts, Cosign has dedicated image signing/attestation flows; do not use blob commands on image references when tools require image-specific workflows.

## 14. Verifying Artifacts After Downloading from Repositories

Provenance should be verified where artifacts are consumed, not just immediately after build.

Suppose CI publishes:

~~~text
com.example:order-service:2.4.1
~~~

A deployment job downloads the JAR. Before running it, the job should:

1. Recompute SHA-256 of the downloaded file.
2. Download the corresponding attestation/bundle.
3. Verify the signature and identity.
4. Verify the subject digest matches the file.
5. Verify the source repository and commit are permitted.
6. Verify the builder/workflow identity is permitted.
7. Verify required build parameters, materials, and policies.
8. Only then advance the artifact to the next environment.

~~~mermaid
flowchart TD
    A[Download artifact] --> B[Compute SHA-256]
    C[Retrieve attestation] --> D[Verify signature and signer]
    B --> E[Compare subject digest]
    D --> F[Evaluate provenance policy]
    E --> F
    F --> G{All checks pass?}
    G -->|Yes| H[Promote or deploy exact artifact]
    G -->|No| I[Reject and record evidence]
~~~

Do not rebuild at deployment time to "get the right file again." Rebuilding can produce different outputs due to timestamps, dependencies, toolchains, or environment differences. Promote the exact artifact that was built, tested, and attested.

## 15. Designing a Provenance Verification Policy

A meaningful policy checks multiple claims, not just the signature.

Example policy for a release JAR:

- Subject digest must equal the digest of the file being deployed.
- Predicate type must be an organization-accepted provenance schema.
- Signer identity must be an official release workflow.
- OIDC issuer or key must belong to an approved trust root.
- Source repository must match the product's repository.
- Source revision must be the commit referenced by the release tag.
- Build must have run from a protected branch/tag or valid release workflow.
- Builder must belong to the governed CI pool.
- Gradle Wrapper and JDK/toolchain must be supported versions.
- Critical materials must have recorded digests or versions.
- No prohibited dependency sources or repositories may be used.
- The artifact must have been produced in a successfully completed invocation.
- If required by policy, corresponding SBOM and scan attestations must exist.

Policy can be expressed with logical rules:

~~~text
ACCEPT artifact IF
    signature_is_valid
    AND signer_identity IN approved_release_workflows
    AND predicate_type == approved_provenance_type
    AND subject.sha256 == downloaded_artifact.sha256
    AND source.repository == expected_repository
    AND source.revision == approved_release_commit
    AND builder.id IN approved_builders
    AND required_materials_are_present
    AND build_parameters_satisfy_policy
~~~

This is pseudocode illustrating policy logic, not a specific tool's policy language. When implementing, use the appropriate verifier and policy schema, validating data types and required fields.

### Policies Must Check Specific Identities

Checking only the issuer allows many different workflows to share that issuer. Checking only the repository name allows an unprotected workflow in the same repository to generate attestations. Bind the identity specifically enough: organization, repository, workflow path, ref/environment, or equivalent claims issued by CI.

## 16. Provenance Does Not Prove Source Is Safe

Provenance answers where and how an artifact was produced according to what the builder attests. It does not by itself prove:

- Source code is free of vulnerabilities.
- Dependencies have no CVEs.
- Build scripts are non-malicious.
- Tests fully cover functionality.
- The builder was not compromised.
- Merge approvers reviewed code properly.
- The artifact meets all organizational policies.

A trusted workflow can still build vulnerable source code. A pinned dependency can still contain malware. A validly signed attestation can still describe an unsafe build if the trusted builder or workflow has weak configuration.

Provenance is one link in a chain of evidence. Combine it with code review, branch protection, dependency verification, SBOMs, vulnerability scanning, test results, signing policies, and release access controls.

## 17. Binding SBOMs to the Exact Artifact

An SBOM describes software components inside or used by an artifact. To avoid ambiguity, the SBOM should also be bound to the artifact by digest.

A workflow can be:

1. Build the JAR.
2. Compute the JAR's digest.
3. Generate an SBOM for that exact JAR.
4. Create an attestation for the SBOM with the subject set to the JAR digest.
5. Sign the attestation.
6. Store the SBOM and attestation with the release.
7. Verify digest and signature before using the SBOM for scanning/compliance.

Formats such as SPDX or CycloneDX can be used. Choose schemas and versions compatible with organizational tooling.

Distinguish between:
- An SBOM for the resolved dependency graph.
- An SBOM for contents actually packaged inside the artifact.
- An SBOM for a container image containing the JAR and OS packages.

These three inventories can differ. For instance, runtime-only dependencies may be packaged inside an executable JAR, whereas test dependencies are absent from the product. Container images also include OS packages and native libraries. Document explicitly what the SBOM describes.

## 18. Artifact Signatures vs. Provenance Signatures

Some systems sign artifacts directly; some sign attestations; releases may require both.

| Signature | Signed Content | Purpose |
|---|---|---|
| Artifact signature | JAR, ZIP, image file, or its digest | Confirms artifact contents and signer |
| Provenance attestation signature | Statement/envelope holding subject digest and predicate | Confirms attestation about build origin |
| SBOM attestation signature | Statement binding an SBOM to an artifact | Confirms inventory was produced for a specific artifact |
| Release manifest signature | Manifest listing multiple artifacts/digests | Confirms a bundle of artifacts was released together |

The Gradle Signing Plugin can sign publication artifacts using PGP or corresponding mechanisms. That is valuable for publisher verification and artifact integrity, yet a standalone JAR signature lacks complete details about source commit, builder, and materials.

If the organization requires both artifact signatures and provenance attestations, define both steps and both policies explicitly. Do not treat an `.asc` file as proof of build provenance if it only signs the artifact.

## 19. Do Not Break Links During Packaging or Publishing

Artifacts can change after building:

- Adding manifests or metadata to a JAR.
- Repacking archives to alter timestamps or entry order.
- Shading/relocating dependencies.
- Creating an executable/fat JAR.
- Copying the JAR into a container image.
- Compressing or encrypting files.
- Signing the archive directly.

Each modification changes byte contents and therefore changes the digest. If provenance is generated before the final step, the subject will point to an intermediate artifact instead of the released artifact.

Define each artifact boundary clearly:

~~~mermaid
flowchart LR
    A[Compiled classes] --> B[Application JAR]
    B --> C[Signed JAR]
    C --> D[Container image]
    D --> E[Deployment digest]
~~~

If a pipeline creates multiple derived artifacts, each artifact may need its own subject/attestation or provenance linking artifacts through supported workflows. For example, the JAR has build provenance; the container image has packaging/image build provenance, with the JAR digest recorded as a material of the image build.

Never use a JAR's digest to represent a container image. They are two distinct objects.

## 20. Build Provenance in Multi-Module Gradle Builds

A Gradle build can produce multiple JARs from different subprojects. Identify which artifacts are attested and which materials affect each.

~~~text
order-system/
├── domain/
│   └── build/libs/domain-2.4.1.jar
├── persistence/
│   └── build/libs/persistence-2.4.1.jar
└── app/
    └── build/libs/order-service-2.4.1.jar
~~~

`app` may depend on `domain` and `persistence`. Provenance for `order-service` should reflect the source revision/build invocation and the project dependencies used to construct the application.

If CI publishes all three JARs, generate a subject for each artifact. One statement can carry multiple subjects if allowed by the predicate and workflow, provided verifiers know how policies apply to each subject.

Do not produce a generic attestation naming only the root project without binding individual artifact digests. Recipients must be able to verify which exact file is attested.

## 21. Provenance of Build Logic and Plugins

Build scripts and plugins can execute code during configuration or task execution. Hence, they are also critical inputs.

A provenance record for a Java artifact can capture:

- Gradle Wrapper distribution and checksum.
- Plugin IDs and versions.
- Included build or convention plugin source revisions.
- Version catalogs.
- Build logic dependencies.
- Settings repository policies.
- Task paths and build parameters.
- Java toolchain/compiler versions.
- Annotation processor versions.
- Dependency lock state.

When plugins resolve from the plugin portal or an internal repository, provenance should enable tracing coordinates/versions and digests where supported.

It is unnecessary to embed entire build scripts inside the attestation. Linking to the source commit and recording build type/workflow definition suffices. What matters is that verifiers can retrieve and inspect the exact build configuration used.

## 22. Storing and Distributing Attestations

Attestations must be distributed alongside artifacts or in a system queryable by digest.

Options include:

- Storing bundles/attestations next to artifact files in release storage.
- Attaching attestations to an OCI registry by image/artifact digest when supported by registry/tools.
- Storing in a transparency log and querying by subject digest.
- Publishing to an internal artifact repository alongside metadata.
- Archiving provenance as immutable CI artifacts with proper access controls.

Do not store attestations solely in CI console logs. Logs expire with retention, are hard to search, and are not necessarily machine-readable.

Ensure:
- Artifacts and attestations can be retrieved together.
- Attestations cannot be silently overwritten.
- Subject digests still match current files.
- Retention is long enough for audit requirements.
- Write permissions for attestations are restricted.
- Verifiers can fetch needed trust roots/certificate metadata.
- Revocation or response processes exist if a key/builder identity is compromised.

## 23. Checking Provenance Before Promoting Artifacts

A release pipeline can separate build, verification, and promotion:

~~~mermaid
flowchart TD
    A[Build from protected source] --> B[Create artifact]
    B --> C[Generate provenance and SBOM]
    C --> D[Sign attestations]
    D --> E[Verify signature and policy]
    E --> F{Approved?}
    F -->|Yes| G[Promote same artifact digest]
    F -->|No| H[Reject release]
    G --> I[Deploy exact digest]
~~~

Key principles:

1. Do not rebuild in each environment when the goal is promoting the same artifact.
2. Use digests to identify files/container images.
3. Verify provenance before granting deploy permissions.
4. Check source ref and workflow identity, not only signatures.
5. Record verification outcomes for audits.
6. If an artifact is repacked or transformed, generate provenance/attestations for the new artifact.
7. Provide deploy credentials only after verification policies succeed.

Verification should happen at a trust boundary, such as a release gate or deployment controller, so artifacts cannot bypass checks simply by invoking a different Gradle task.

## 24. Investigating Attestation Mismatches

Common errors:

| Symptom | Possible Cause | How to Investigate |
|---|---|---|
| Digest in subject differs from downloaded file | Artifact altered after attesting or wrong file downloaded | Recompute digest at both ends, check filename/path and pipeline steps |
| Invalid signature | Payload altered, corrupted bundle, or wrong trust root | Inspect bundle, signature, and certificate chain |
| Certificate identity mismatch | Workflow/ref/repository differs from identity policy | Inspect certificate claims and compare against policy |
| Untrusted OIDC issuer | Wrong issuer used or misconfigured trust | Verify the CI platform's actual issuer |
| Provenance missing source revision | Generator lacked checkout metadata | Check build invocation and source checkout step |
| Incomplete dependencies/materials | Builder failed to capture or build used undocumented sources | Check Gradle resolution, lockfiles, and build definition |
| Valid attestation rejected by policy | Builder/source/ref/parameters unauthorized | Inspect each predicate claim rejected by policy |
| JAR is valid but container image is invalid | Image built from a different JAR or layers altered | Verify JAR digest is recorded as image build material and check image digest |
| Attestation not found | Not published, wrong lookup digest, or retention expired | Check storage/registry and queried digest |

Never resolve errors by skipping verification or accepting all certificates. Identify exactly which claim failed and fix either the data source or the policy via proper procedure.

## 25. Limitations and Risks to Understand

Provenance is structured evidence, yet its quality depends on the builder and workflow.

### Compromised Builder

If an attacker controls the builder, they can produce a malicious artifact and a validly signed provenance record from that builder. Protect runners, workflow permissions, CI secrets, build images, and pipeline modification permissions.

### Overly Broad Workflow Trust

A policy accepting any workflow in a repository may accidentally trust experimental workflows or unprotected branches. Check specific workflow identities and refs.

### Uncaptured Inputs

If a task reads undeclared files or calls undeclared services, provenance may miss critical materials. Build provenance does not automatically discover every hidden input; builders must collect data accurately and tasks must declare inputs/outputs properly.

### Valid Signature Does Not Mean Safe Contents

Signatures authenticate the signer and protect contents after signing. They do not prove source code is bug-free, dependencies lack vulnerabilities, or testing is sufficient.

### Metadata Can Leak Information

Provenance can contain repository URIs, workflow names, commits, package coordinates, environment labels, and internal structure. Avoid recording secrets, personal data, or sensitive machine paths. Review access permissions if provenance is published publicly.

## 26. Workflow for Implementing Provenance in a Java Project

Start with one release artifact and expand gradually:

1. **Choose artifact:** identify which JAR, WAR, ZIP, or image needs attestation.
2. **Define trusted builder:** select the CI workflow and identity authorized to release.
3. **Record source revision:** repository URI, commit SHA, ref, and checkout state.
4. **Record build definition:** Gradle Wrapper, task paths, plugin versions, build logic, and parameters.
5. **Collect materials:** lockfiles, dependency versions, toolchains, external tools, and critical inputs.
6. **Build artifact:** run required tasks in a controlled workflow.
7. **Freeze artifact:** finish all transformation/packaging steps before computing digests.
8. **Compute digest:** use SHA-256 or a policy-approved algorithm.
9. **Create statement:** bind subject digest and provenance predicate per standard schema.
10. **Sign attestation:** use managed keys or appropriate workload identity.
11. **Store and publish:** distribute artifact alongside attestation/bundle.
12. **Verify:** check signature, signer identity, subject digest, and policy claims.
13. **Promote same artifact:** advance the approved digest to the next environment.
14. **Preserve evidence:** retain attestations, SBOMs, verification outcomes, and release metadata per retention policy.

Starting with one well-controlled release workflow is usually easier than rolling out provenance across all local builds. Once stabilized, expand to other artifacts and repositories.

## 27. Minimum Provenance Information Checklist

Before releasing, confirm the system can answer:

- [ ] The artifact has a name and SHA-256 digest.
- [ ] The subject in the attestation matches the final artifact's digest.
- [ ] Repository and commit SHA are recorded.
- [ ] Builder/CI identity is recorded and verifiable.
- [ ] Workflow/build type and invocation are identified.
- [ ] Gradle Wrapper version and Java toolchain are recorded.
- [ ] Critical plugin and dependency versions are traceable.
- [ ] Lockfiles and dependency verification metadata are governed.
- [ ] Provenance uses a versioned predicate schema.
- [ ] Attestation is signed with a trusted identity/key.
- [ ] Verifiers check both signature and policy claims.
- [ ] Artifact and attestation can be retrieved after publishing.
- [ ] Deployment uses the exact verified artifact digest.
- [ ] No secrets appear in provenance.
- [ ] Procedures exist for handling digest, identity, or policy mismatches.

This checklist is an implementation guide, not a certification of achieving a specific SLSA level or compliance standard. Cross-check against requirements of the framework and organization in use.

## 28. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| JAR name and version prove origin | Names can stay the same even if contents change; digests and attestations are required. |
| Checksums prove who built the artifact | Checksums identify byte contents only; they do not authenticate the builder. |
| Artifact signatures equal build provenance | Artifact signatures authenticate the file; provenance describes source, builder, invocation, and materials. |
| SBOM shows which commit built the artifact | SBOM is a component inventory; source/build origin requires provenance. |
| Having a provenance JSON is enough | Subject digest, schema, trusted generation source, signature, and verification policy are required. |
| Valid signature means the artifact is safe | Signatures only verify signer/payload; policies and security checks are still required. |
| Provenance can be generated from any log | Logs can help, but the builder must generate trustworthy statements bound to the exact artifact. |
| Branch name is an immutable source identifier | Branches move; record the specific commit SHA. |
| Artifacts can be signed first and modified later | Any byte change alters the digest; sign/attest the final artifact. |
| A JAR's build provenance automatically covers the container image | The image is a separate artifact needing its own subject digest and provenance. |
| Keyless signing needs no identity check | Verifiers must still verify the OIDC issuer and certificate identity per policy. |
| SLSA level is achieved simply by having an attestation | Levels require specific controls on builders, provenance, and processes. |

## 29. Key Principles to Remember

Build provenance describes from which source, materials, build definition, and builder an artifact was created. Attestations package that evidence in a machine-readable schema; signatures and trust identities allow recipients to verify the publisher and payload integrity. Artifacts must be bound by digest, not merely by name or version.

In Gradle projects, record the actual commit SHA, Wrapper, JDK/toolchain, plugins, dependencies, and task invocations. Compute digests after the final artifact is packaged, create provenance statements with matching subjects, sign using managed keys or CI workload identity, and store attestations alongside artifacts. At promotion/deployment, verify signatures, signer identities, digests, and policy claims, then deploy the exact verified artifact.

Provenance does not replace SBOMs, dependency verification, code review, testing, or vulnerability scanning. It adds a layer of evidence so teams can trace and govern the link between build inputs, build systems, and released artifacts.
