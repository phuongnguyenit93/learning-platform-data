# Verifying Integrity with Checksums and Verification Policies

## Lesson Objectives

Artifacts in Nexus Repository pass through many layers: upstream registries, Nexus proxy caches, hosted repositories, group repositories, CI runners, and deployment targets. A successfully downloaded file does not prove its content matches the built and approved artifact. Transmission errors, stale caches, mistaken uploads, unintended redeploys, or active attacks can all cause consumers to receive unexpected bytes.

**Checksums** provide a cryptographic fingerprint of content. Consumers recompute the digest from the received file and compare it against a trusted digest. To build a reliable verification policy, combine checksums with digital signatures, provenance, package manager lockfiles/metadata, blocking policies upon verification failure, and evidence stored alongside releases.

This lesson belongs to the **Supply Chain** chapter in the module on operating Sonatype Nexus Repository to manage and distribute artifacts across build/release pipelines. After this lesson, you will be able to:

- Distinguish between checksums, digital signatures, TLS, and build provenance.
- Compute and verify SHA-256/SHA-512 for ZIPs, JARs, binaries, and manifests.
- Understand how package format checksum metadata differs from pipeline-generated checksums.
- Distinguish checks performed at the Nexus proxy, package manager/client, and release/deploy pipeline.
- Configure verification for Maven, Gradle, npm, pip, and container images according to tool capabilities.
- Construct manifests binding digests to versions, commits, build IDs, and repository URLs.
- Sign artifacts/checksums and verify signatures using trusted public keys or identities.
- Inspect SLSA provenance: subject digest, builder identity, source revision, and build parameters.
- Integrate PASS/FAIL/WARN policies, exceptions, key rotation, and incident response into CI/CD.
- Investigate checksum mismatches, stale metadata, out-of-sync caches, and tampered artifacts.

> **Scope:** Nexus Repository 3.x, Maven/Gradle/npm/Python/Docker, and common checksum/signing tools. Checksum policy options depend on repository format, recipe, version, and client. Do not assume every format shares a single universal checksum toggle. Hostnames, artifacts, and digests in examples are illustrative; placeholders are not production values.

## 1. What Does Artifact Integrity Mean?

An artifact has integrity when the bytes received by the consumer match the content accepted by policy. For example, CI builds `billing-agent-2.7.1.zip`, generates SHA-256, records it in a release manifest, and pushes the ZIP to Nexus. When a deployment job downloads the file from Nexus, it computes SHA-256 again. If the two values match, the downloaded file matches the file hashed at build time.

~~~mermaid
flowchart LR
    Source["Source commit"] --> Build["Trusted build job"]
    Build --> Artifact["billing-agent-2.7.1.zip"]
    Artifact --> Digest["SHA-256 digest"]
    Artifact --> Nexus["Nexus hosted/group"]
    Digest --> Evidence["Signed manifest / provenance"]
    Nexus --> Download["Consumer download"]
    Download --> Rehash["Recalculate SHA-256"]
    Evidence --> Compare{"Digest and policy match?"}
    Rehash --> Compare
    Compare -->|PASS| Deploy["Allow install/deploy"]
    Compare -->|FAIL| Block["Block and investigate"]
~~~

Comparison is meaningful only when the expected digest comes from a trusted source. If an attacker can replace both the ZIP and the adjacent `.sha256` file, the two files can still match. Protect the digest's publishing source using signatures, provenance, publishing permissions, and independent distribution channels.

### 1.1. Three Different Questions

| Mechanism | Question Answered | Does Not Prove on Its Own |
|---|---|---|
| **Checksum / digest** | Does the received file have the exact same bytes as the file used to generate the digest? | Who created the file, who published the digest, or whether the file is safe |
| **Digital signature** | Was the digest/statement signed by a key or identity trusted by policy? | Whether the source code is benign or the builder was secure |
| **Build provenance** | From which source, builder, and parameters was the artifact created? | Safe content if signatures/policies are not verified |

TLS protects the client-server connection and authenticates the server via a certificate chain; it does not replace post-download artifact verification. TLS protects data in transit but cannot detect artifacts already altered inside the repository or upstream.

### 1.2. Why Checksums Are Not Signatures

Suppose Nexus stores two files: a release ZIP and a `SHA256SUMS` sidecar. If you only compare the sidecar digest against the ZIP, the consumer trusts that both files came from the same endpoint. If the endpoint or publisher credential is compromised, an attacker can upload a new ZIP and a new sidecar. The digest will match, yet the release's origin is no longer trustworthy.

Release origin verification workflow:

1. Generate the digest from the artifact inside a controlled build environment.
2. Include the digest in a manifest/attestation.
3. Sign the manifest or artifact with a protected key/identity.
4. Consumer verifies the signature using a predefined trust root or signer identity.
5. Consumer compares the digest in the statement against the downloaded artifact.
6. Consumer validates builder/source/version against policy.

## 2. Selecting a Digest Algorithm

Modern checksums typically use cryptographic hash functions. Given an input file, the algorithm produces a fixed-length digest. Even a minor content change is overwhelmingly likely to alter the output digest completely.

| Algorithm | Digest Length | Recommendation |
|---|---:|---|
| MD5 | 128-bit | Do not use to protect artifacts against active attacks |
| SHA-1 | 160-bit | Do not use as a new security basis |
| SHA-256 | 256-bit | Practical default choice for most pipelines |
| SHA-384 | 384-bit | Use when required by policy |
| SHA-512 | 512-bit | Suitable when supported by ecosystem/policy |

SHA-256 offers broad compatibility for manifests and provenance. SHA-512 can be used alongside or instead when tools support it and policy requires it. Avoid choosing MD5/SHA-1 as a new verification standard simply because legacy repositories still publish those sidecars.

### 2.1. Digests Are Not Secrets

Digests do not need to be kept secret. They can be stored in manifests, release logs, or signed attestations. However, you must protect the **authenticity** of the digest. A SHA-256 posted on the same endpoint does not authenticate the signer; a digest emitted by an untrusted build job is not release evidence either.

### 2.2. File Hashes vs. Artifact Tree Hashes

Digests can be generated for each file in a release. If a release contains multiple files, create a manifest describing the path and digest for every file. The manifest itself also needs a digest/signature. Be careful when normalizing paths, encodings, file ordering, and symlinks so consumers do not compute "package hashes" in two incompatible ways.

A ZIP archive already has a SHA-256 representing all bytes of the archive. If you only hash individual files inside, clear canonical packaging rules are required; summing individual file digests does not equal the ZIP digest.

## 3. Generating and Verifying SHA-256

### 3.1. Linux

Compute digest:

~~~bash
sha256sum billing-agent-2.7.1.zip
~~~

Verify using a checksum file:

~~~bash
sha256sum --check SHA256SUMS
~~~

Example `SHA256SUMS` content:

~~~text
<EXPECTED_64_HEX_SHA256>  billing-agent-2.7.1.zip
<EXPECTED_64_HEX_SHA256>  sbom.cdx.json
~~~

Replace placeholders with actual digests calculated by the pipeline before publishing. The check command must report `OK` for every file; a non-zero exit code must fail the pipeline.

### 3.2. macOS

~~~bash
shasum -a 256 billing-agent-2.7.1.zip
shasum -a 256 -c SHA256SUMS
~~~

Ensure the sidecar format is properly supported by the tool. Never use copied hash outputs missing characters or containing invalid line endings.

### 3.3. Windows PowerShell

~~~powershell
Get-FileHash .\billing-agent-2.7.1.zip -Algorithm SHA256
~~~

Automated comparison:

~~~powershell
$expected = "<EXPECTED_64_HEX_SHA256>"
$actual = (Get-FileHash .\billing-agent-2.7.1.zip -Algorithm SHA256).Hash

if ($actual -ne $expected) {
    throw "SHA-256 mismatch: artifact verification failed"
}
~~~

Do not take the expected digest from an unverified sidecar when the goal is trust verification. Expected values should come from a signed manifest or controlled release metadata.

### 3.4. SHA-512

~~~bash
sha512sum billing-agent-2.7.1.zip
~~~

Or PowerShell:

~~~powershell
Get-FileHash .\billing-agent-2.7.1.zip -Algorithm SHA512
~~~

If storing both SHA-256 and SHA-512, explicitly label the algorithm for each value; do not store bare digests without algorithm names.

## 4. Verification Workflow Through Nexus Repository

Nexus stores and distributes artifacts; verification layers can reside in the Nexus proxy, package manager, CI consumer, or deployment step. Define **which layer creates the digest, which layer verifies it, and what the source of the expected digest is**.

~~~mermaid
flowchart TD
    Upstream["External repository"] --> Proxy["Nexus proxy"]
    Proxy --> Cache["Nexus proxy cache"]
    CI["Trusted build pipeline"] -->|"Upload + manifest/signature"| Hosted["Nexus hosted"]
    Cache --> Group["Nexus group"]
    Hosted --> Group
    Group --> Client["Maven/npm/pip/Docker consumer"]
    Client --> Check["Checksum / lock / signature policy"]
    Check -->|Pass| BuildOrDeploy["Build or deploy"]
    Check -->|Fail| Stop["Stop, log, quarantine"]
~~~

### 4.1. When a Nexus Proxy Fetches from Upstream

For certain repository formats, Nexus provides proxy checksum policy settings, but field names, options, and semantics depend on the format/recipe/version. Do not assume a single universal setting across Maven, npm, PyPI, Docker, Raw, Go, or Cargo.

For Maven proxies, repository and format configurations may include checksum policies; for example, Sonatype's Maven repository configuration uses the `checksumPolicy` field and a `WARN` value. Verify available options in your instance's UI/API before setting policies. (Sonatype source: https://github.com/sonatype/nexus-public/tree/main/public/common/components/formats/nexus-repository-maven)

At the Maven client level, Resolver also has its own checksum policy. Nexus-side policy and client-side policy are two independent layers; enabling one does not automatically enable the other.

### 4.2. When Nexus Hosted Receives Uploads

When a publisher deploys an artifact to hosted, Nexus stores content according to the repository format and deployment policy. Some formats/clients handle accompanying metadata/checksums through format-specific mechanisms. Do not assume Nexus generates trustworthy release-origin SHA-256 sidecars for all files.

Pipelines should generate release manifests and checksums prior to upload. After upload, download from the exact path via the consumer endpoint and verify the digest. If the checksum mismatches, halt promotion and retain the request ID/logs for investigation.

### 4.3. Group Repositories Are Not Trust Policies

Groups aggregate multiple members and offer a unified endpoint, but they do not automatically verify signers or provenance against organizational policy. Consumers still need to verify digests/lockfiles/signatures. If identical coordinates/paths can come from multiple sources, manage member ordering, namespaces, repository scopes, and artifact origins.

### 4.4. TLS Protects Requests, Digests Verify Content

Use HTTPS with valid certificate chains for developer/CI connections to Nexus. Verify hostnames, CA trust, and runner clocks. Do not disable TLS verification to bypass certificate errors. TLS authenticates the endpoint and protects transport; artifacts still require verification under checksum/lock/signature policies.

## 5. Checksum Verification in Maven and Gradle

### 5.1. Maven Client Checksum Policy

Maven uses Resolver to verify checksums when downloading artifacts from remote repositories. In `settings.xml`, you can configure checksum policies per repository/profile using Maven-supported values, commonly `warn` or `fail`.

Example repository policy in a profile:

~~~xml
<settings>
  <profiles>
    <profile>
      <id>nexus-artifacts</id>
      <repositories>
        <repository>
          <id>nexus-public</id>
          <url>https://nexus.example.org/repository/maven-public/</url>
          <releases>
            <enabled>true</enabled>
            <checksumPolicy>fail</checksumPolicy>
          </releases>
          <snapshots>
            <enabled>false</enabled>
          </snapshots>
        </repository>
      </repositories>
    </profile>
  </profiles>
  <activeProfiles>
    <activeProfile>nexus-artifacts</activeProfile>
  </activeProfiles>
</settings>
~~~

`fail` makes Maven abort when checksum validation fails per Resolver policy; `warn` logs a warning and may continue. Enforce strict behavior in build/release pipelines if upstreams supply compatible checksums, but test impact before organization-wide rollout. Internal dependencies must publish proper metadata/checksums per ecosystem and client standards.

Client-side Maven checksum policy differs from checksum policy configured on a Nexus proxy. Verify both layers. (Sonatype: https://help.sonatype.com/en/maven-repositories.html)

### 5.2. Maven Verification Does Not Replace Signatures

Maven's checksum policy typically compares downloaded content against checksums provided by the repository. If an attacker replaces both the artifact and the checksum on the upstream/endpoint, the match can still pass. For critical internal releases, use signatures and provenance verified at promotion/deployment steps.

### 5.3. Gradle Dependency Verification

Gradle supports dependency verification via `gradle/verification-metadata.xml`, storing checksums and/or trusted keys for artifacts. Generate initial metadata:

~~~bash
./gradlew --write-verification-metadata sha256 help
~~~

Review the generated `gradle/verification-metadata.xml` file before committing. Do not automatically accept new metadata if a build just downloaded dependencies from unapproved sources. When dependencies change, update verification metadata via reviewed pull requests.

Run builds:

~~~bash
./gradlew --dependency-verification strict build
~~~

Check exact syntax for your Gradle version; if the project already configures dependency verification in metadata, the build applies those settings. (Gradle: https://docs.gradle.org/current/userguide/dependency_verification.html)

## 6. Integrity Checks in npm, pip, and Containers

### 6.1. npm: `package-lock.json` and Integrity

npm lockfiles can record an `integrity` field (typically Subresource Integrity, e.g., SHA-512) for tarballs. `npm ci` uses `package-lock.json` and verifies downloaded content against the locked integrity value.

~~~bash
npm ci --registry=https://nexus.example.org/repository/npm-public/
~~~

Requirements:

- Commit `package-lock.json` and review changes to versions, resolved URLs, and integrity hashes.
- Verify resolved URLs route through the Nexus group per policy.
- Never delete lockfiles to "fix" integrity mismatches.
- Never configure arbitrary fallback indexes for private packages.
- If a lockfile is regenerated, review the registry and checksums before merging.

`integrity` detects tarballs that differ from locked data; it does not prove the package was published by a trusted team. If signer/provenance authentication is required, implement dedicated signing/attestation mechanisms. (npm: https://docs.npmjs.com/cli/v11/configuring-npm/package-lock-json)

### 6.2. Python: pip's Hash-Checking Mode

pip supports hash-checking mode with `--require-hashes`. Every requirement must pin a version and supply accepted hashes. Example requirements:

~~~text
requests==2.32.4 \
    --hash=sha256:<EXPECTED_SHA256>
urllib3==2.5.0 \
    --hash=sha256:<EXPECTED_SHA256>
~~~

Install from a Nexus group:

~~~bash
python -m pip install \
  --index-url https://nexus.example.org/repository/pypi-all/simple \
  --require-hashes \
  -r requirements.txt
~~~

Replace placeholders with real SHA-256 hashes reviewed from trusted sources. Transitive dependencies must also be pinned and hashed. When packages/versions change, update requirements/hashes in reviewed changes. (pip: https://pip.pypa.io/en/stable/topics/secure-installs/)

### 6.3. Docker Images: Pinning Digests

Container tags can be moved to point to different images. For deployments requiring immutable content, pin images by digest:

~~~text
nexus.example.org/docker-release/payments-api@sha256:<IMAGE_MANIFEST_DIGEST>
~~~

Pull the exact digest:

~~~bash
docker pull nexus.example.org/docker-release/payments-api@sha256:<IMAGE_MANIFEST_DIGEST>
~~~

Digests identify image manifests/content addresses in the registry. If policy requires signer verification, use an image signing mechanism like Cosign with identity policies; pinning a digest alone does not verify who built the image.

### 6.4. Other Formats

Cargo, PyPI, npm, Maven, and Docker have their own metadata/checksum mechanisms. Raw has no package manager enforcing digest checks, so pipelines must supply manifests/checksums/signatures and consumers must verify them. Do not apply a single sidecar format across all ecosystems assuming clients read it automatically.

## 7. Creating Release Manifests with Checksums

### 7.1. Generating `SHA256SUMS` During Build

Linux example:

~~~bash
set -euo pipefail
cd dist
sha256sum billing-agent-2.7.1.zip sbom.cdx.json > SHA256SUMS
sha256sum --check SHA256SUMS
~~~

PowerShell example:

~~~powershell
$files = @(".\dist\billing-agent-2.7.1.zip", ".\dist\sbom.cdx.json")
foreach ($file in $files) {
    Get-FileHash $file -Algorithm SHA256
}
~~~

In production pipelines, generate manifests via reviewed scripts for consistent formatting independent of locale or current directory. Do not include the checksum file inside its own file list without clear recursion handling rules.

### 7.2. JSON Manifest Example

~~~json
{
  "schemaVersion": 1,
  "artifact": {
    "name": "billing-agent",
    "version": "2.7.1",
    "file": "billing-agent-2.7.1.zip",
    "sha256": "<EXPECTED_SHA256>"
  },
  "source": {
    "repository": "https://git.example.org/platform/billing-agent",
    "commit": "<FULL_GIT_COMMIT>"
  },
  "build": {
    "builder": "release-runner-prod",
    "pipeline": "billing-agent-release",
    "runId": "release-4821"
  },
  "repository": {
    "name": "raw-releases",
    "path": "products/billing-agent/2.7.1/billing-agent-2.7.1.zip"
  }
}
~~~

Manifests should be validated against a schema and generated by the pipeline; commit/build details must come from a trusted CI context. When manifests include source references, do not confuse mutable branches with immutable commits.

### 7.3. Avoiding Self-Referential Loops

Do not place the manifest's own digest inside its own digest field and expect direct hashing. Common pattern:

- The manifest contains the artifact digests.
- Compute a digest for the finalized manifest.
- Sign the manifest or create a wrapping attestation.
- Distribute the artifact, manifest, signature/bundle, and metadata.

## 8. Digital Signatures with Cosign

Checksums answer "do the bytes match?" Digital signatures add proof that "the digest/statement was signed by an identity/key trusted by policy."

### 8.1. Signing Blobs

Cosign supports signing files/blobs and producing a Sigstore bundle containing signature details, certificates, and transparency log evidence:

~~~bash
cosign sign-blob billing-agent-2.7.1.zip \
  --bundle billing-agent-2.7.1.sigstore.json
~~~

In keyless signing, Cosign uses an OIDC identity to obtain a short-lived certificate from Fulcio while the Rekor transparency log records evidence. In key-based models, signing can use protected keys/KMS. Never store private keys inside repositories or artifacts. (Sigstore: https://docs.sigstore.dev/quickstart/quickstart-cosign/)

### 8.2. Verifying Signatures and Identities

~~~bash
cosign verify-blob billing-agent-2.7.1.zip \
  --bundle billing-agent-2.7.1.sigstore.json \
  --certificate-identity="release-bot@example.org" \
  --certificate-oidc-issuer="https://accounts.example.com"
~~~

The identity/issuer above are examples. Substitute identities and issuers trusted by your organization. Consumers must pin exact expectations; avoid broad regexes like `.*` in production policies without risk analysis.

Cosign checks the bundle/signature against the corresponding trust root, identity, issuer, and transparency evidence. A passing signature does not mean source code is safe or the build process met all policies; evaluate provenance next. (Sigstore: https://docs.sigstore.dev/cosign/verifying/verify/)

### 8.3. Public-Key Verification

If using organization-managed asymmetric keys:

~~~bash
cosign verify-blob billing-agent-2.7.1.zip \
  --bundle billing-agent-2.7.1.sigstore.json \
  --key release-signing.pub
~~~

Do not arbitrarily grab a new public key from the same artifact folder and trust it immediately. Verify fingerprints or distribute public keys via controlled trust configurations. Maintain a rotation/revocation runbook.

## 9. Verifying SLSA Provenance

Provenance describes where, when, by which builder, from which sources/materials, and with which parameters an artifact was created. SLSA provenance uses an in-toto Statement, binding output digests in `subject` and describing the build in `predicate`. Consumers must verify signatures/attestations and compare the subject digest against the actual file. (SLSA v1.2: https://slsa.dev/spec/v1.2/provenance)

### 9.1. Attributes to Check

| Attribute | Policy Question |
|---|---|
| `subject.digest` | Does the digest match the downloaded artifact? |
| `builder.id` | Is the builder on the trusted platform list? |
| `buildType` | Does the pipeline/template match an approved build type? |
| `externalParameters` | Are the branch/tag, build arguments, and inputs valid? |
| `resolvedDependencies` | Are source revisions/dependencies recorded and pinned? |
| Build invocation ID | Can it be traced back to a CI run/log? |

Provenance must be authenticated before trusting the claims inside. JSON containing `builder.id` without a signature or origin guarantee is merely self-asserted data from whoever wrote the file.

### 9.2. Policy Logic Example

~~~text
ALLOW only if:
  signature is valid
  AND provenance subject digest == downloaded artifact SHA-256
  AND builder.id is in approved builders
  AND source repository is approved
  AND source revision equals release tag commit
  AND build type/pipeline is approved
  AND required materials are present
  AND no policy exception is active
~~~

If provenance is missing, has a mismatched subject digest, an untrusted builder, or an invalid source revision, the policy must block release/installation according to defined criticality. Do not accept provenance merely because a file sits next to the artifact in Nexus.

## 10. Verification Policies: PASS, FAIL, WARN, and Exceptions

| Outcome | Condition | Action |
|---|---|---|
| **PASS** | Digest matches; signature/provenance satisfy mandatory policy | Allow promotion/deployment |
| **FAIL** | Digest mismatch, invalid signature, wrong subject, non-allowlisted signer/builder | Block; preserve evidence and investigate |
| **WARN** | Legacy artifact lacks signature/provenance, but checksum matches and policy temporarily allows | Do not auto-promote without an exception |
| **EXCEPTION** | Has ticket, owner, scope, rationale, expiration, and approver | Bypass only within exact scope/timeframe |

### 10.1. Fail-Closed

For production releases, default to fail-closed: if expected checksums are missing, signatures are invalid, or required provenance is absent per mandatory policy, do not deploy. Pipelines should not downgrade `FAIL` to `WARN` just to avoid failing builds.

### 10.2. Exceptions Must Be Bounded

Exceptions must record the specific artifact/package/version/path, rationale, requester/approver, mitigating controls, expiry, ticket/incident ID, and exit criteria.

Never create wildcard exceptions such as "ignore all checksum errors for this repository." Upon expiration, pipelines revert to the default policy.

### 10.3. Legacy Migration

1. Identify the source, owner, and currently consumed versions.
2. Cross-check original source builds/archives and available checksums.
3. Store snapshots in a quarantine/staging area.
4. Generate a new manifest clearly noting origin/timestamps and provenance limitations.
5. Sign the manifest after the owner accepts the verified data.
6. Move into an immutable release repository.
7. Do not retroactively claim an artifact has SLSA provenance if the builder did not emit evidence at build time.

## 11. Embedding Verification into CI/CD with Nexus

### 11.1. Producer Pipeline

~~~mermaid
flowchart TD
    Commit["Approved source commit/tag"] --> Build["Isolated build"]
    Build --> Artifact["Artifact output"]
    Artifact --> Hash["SHA-256 / SHA-512"]
    Hash --> SBOM["SBOM + provenance"]
    SBOM --> Sign["Sign digest/attestation"]
    Sign --> Upload["Upload artifact + evidence to Nexus hosted"]
    Upload --> ReadBack["GET from Nexus consumer endpoint"]
    ReadBack --> Verify["Digest + signature + provenance policy"]
    Verify -->|PASS| Promote["Promote / release"]
    Verify -->|FAIL| Quarantine["Block / quarantine / incident"]
~~~

Producers build on managed runners, isolate signing secrets from untrusted build steps, generate digests once the artifact is finalized, and sign exact content. Upload artifacts/evidence to versioned paths that remain immutable past the release gate.

### 11.2. Consumer/Deployment Pipeline

Consumers pull the exact approved artifact from Nexus by coordinates/path/version:

1. Resolve repository and version from release metadata.
2. GET artifact, manifest, signature/bundle, and provenance.
3. Recompute digest.
4. Verify signature against trust root/identity policy.
5. Verify provenance subject digest and builder/source.
6. Confirm version/coordinates/path match the deployment request.
7. Only after PASS, extract/install/deploy.
8. Record verification results with the deployment ID.

### 11.3. File Verification Script Example

~~~bash
set -euo pipefail

ARTIFACT="billing-agent-2.7.1.zip"
EXPECTED_SHA256="<EXPECTED_SHA256>"

ACTUAL_SHA256="$(sha256sum "$ARTIFACT" | awk '{print $1}')"

if [ "$ACTUAL_SHA256" != "$EXPECTED_SHA256" ]; then
  echo "ERROR: artifact checksum mismatch" >&2
  exit 1
fi

cosign verify-blob "$ARTIFACT" \
  --bundle billing-agent-2.7.1.sigstore.json \
  --certificate-identity="release-bot@example.org" \
  --certificate-oidc-issuer="https://accounts.example.com"

echo "Artifact integrity and signature checks passed"
~~~

This is an example. Production scripts must read `EXPECTED_SHA256` from verified manifests/attestations, validate provenance subject/builder, and avoid hardcoded dummy values. Never print environments containing secrets to logs.

### 11.4. Evidence to Retain

Store artifact coordinates/path/version and Nexus repository; source commit/tag, CI build ID, and builder identity; expected algorithm/digest and recomputed digest; signature bundle/key identity/issuer; provenance subject/builder/source revision; tool versions; timestamp, consumer identity, deployment ID; PASS/FAIL/WARN/EXCEPTION outcome; and ticket/approver.

## 12. Handling Checksum Mismatches and Out-of-Sync Metadata

| Symptom | Possible Cause | How to Investigate |
|---|---|---|
| Local SHA-256 differs from Nexus download | Mistaken upload, redeploy, transfer/storage issue | Hash source before upload and on read-back; check path/logs |
| Client reports checksum missing | Upstream lacks checksums or metadata not cached | Check format/client policy; determine if WARN is permitted |
| Sidecar checksum matches, signature fails | Digest/sidecar altered or non-allowlisted signer | Check signer identity, key trust, and bundle |
| Maven warns on checksum | Upstream missing checksum, client warn policy, or proxy response | Inspect `checksumPolicy` at both client and Nexus proxy |
| npm integrity mismatch | Tarball does not match lockfile or registry content changed | Inspect `package-lock.json` integrity/resolved and Nexus requests |
| Gradle verification fails | Artifact changed or verification metadata stale | Do not delete metadata; verify dependency/version |
| `pip --require-hashes` fails | Wheel/sdist hash missing from requirements | Verify package/version and update via review |
| Docker digest mismatch | Tag moved or different manifest/platform | Pin digests and inspect manifests |
| Provenance subject mismatch | Attestation belongs to another artifact or file changed | Halt promotion, compare digests |
| Signature valid, wrong builder | Identity not trusted by policy | Check certificate identity/issuer or public key |
| Proxy returns stale metadata | Cache age/ETag/remote metadata issue | Compare proxy/upstream and perform controlled cache invalidation |
| Some release files have wrong hashes | Non-atomic multi-file upload or manifest generated too early | Compare manifest/file list, publish a new snapshot |

### 12.1. Never Edit Checksums to Mask Errors

Upon mismatch, do not update the expected checksum until the artifact and its origin are verified. Overwriting a manifest with a digest calculated from a newly failed download only legitimizes untrusted content.

### 12.2. Check Both Cache and Upstream

For proxy repositories, differing copies can exist at upstream, the Nexus proxy cache, and local package-manager caches. Compare digests from upstream over a trusted channel, the Nexus proxy, group, consumer cache, and original build/release archives.

Use Nexus-verified procedures for cache invalidation/re-fetch. Never delete blobs or edit databases directly to "fix checksums."

### 12.3. Quarantine When Unexplained

If a production artifact has a checksum mismatch or invalid signature, block promotion/deployment, retain logs/request IDs, and snapshot for investigation. Assess whether other consumers downloaded the same artifact/path/version; consider incident response, revoking keys/tokens, and rebuilding a new release.

## 13. Key Management, Trust Roots, and Rotation

### 13.1. Protecting Signing Keys

- Store private keys in KMS/HSM or audited secret managers.
- Allow only release signers/service accounts to use keys.
- Prevent arbitrary build scripts from reading private keys.
- Separate build, sign, and publish permissions if required by the threat model.
- Audit key usage, signer identities, and release IDs.
- Maintain revoke/rotate and key compromise handling procedures.

### 13.2. Managing Public Keys and Trust Roots

Consumers require trust roots provisioned independently of artifact downloads. Pin key fingerprints/identity expectations; manage versions, expiration, revocation, and transition periods.

With Sigstore keyless signing, policies check certificate identity and OIDC issuer. With key-based signing, policies require specific public keys or KMS references. Do not treat every certificate issued by a public CA as an organization-accepted signer.

### 13.3. Rotation and Incident Response

1. Halt releases using the suspected signer.
2. Revoke/disable credentials and keys per KMS/IdP procedures.
3. Identify the timeframe and artifacts signed during the exposure window.
4. Inspect signatures/transparency logs/provenance and audit logs.
5. Publish new trust policies/keys and notify consumers.
6. Rebuild/re-sign once source and processes are verified.
7. Document incident timeline, affected coordinates, and remediation.

Do not purge old signatures from history just to make alerts disappear; preserve evidence and evaluate trust relative to time of signing.

## 14. Hands-On Exercises

### Exercise 1 — Compare Digests After Downloading from Nexus

Given `billing-agent-2.7.1.zip` in a Raw hosted repository:

1. Generate SHA-256 prior to upload.
2. Upload the ZIP and manifest.
3. Download via a group using a read-only account.
4. Recompute SHA-256.
5. Write a script returning a non-zero exit code on mismatch.

**Outcome:** digests match; report records source commit, path, identity, and timestamp.

### Exercise 2 — Compromised Checksum Sidecar

A ZIP and `.sha256` downloaded from Nexus have matching digests, yet the signature bundle fails verification. Explain why checksum passes while the release still FAILS; identify the signer identity/issuer, key trust, and public key source to inspect.

### Exercise 3 — Maven WARN and FAIL

An upstream Maven proxy lacks checksum sidecars for POMs. Analyze differences between Nexus proxy checksum policy and Maven client `checksumPolicy`. Propose policies for public dependencies, internal dependencies, and production releases; state when exceptions apply.

### Exercise 4 — Gradle Verification Metadata

Generate `gradle/verification-metadata.xml` using SHA-256, review entries, then swap a dependency file under the same version in a test environment. Observe strict verification failing and explain why metadata must not be auto-regenerated in production CI.

### Exercise 5 — Pip Hash-Checking Mode

Pin requirements and add SHA-256 hashes for direct/transitive packages. Install via Nexus group with `--require-hashes`; replace a wheel with a different file of the same version in staging and observe pip rejecting it.

### Exercise 6 — SLSA Provenance Policy

Write a policy requiring a valid attestation signature, subject digest matching the ZIP, allowlisted builder ID, source commit matching the release tag, and approved build pipeline. Test modifying subject, builder, and source commit to confirm the policy blocks them.

## 15. Acceptance Checklist

- [ ] Artifact uses an immutable version/path and comes from an approved Nexus endpoint.
- [ ] Digest uses SHA-256/SHA-512 per policy; MD5/SHA-1 is not used as a new trust basis.
- [ ] Digest is generated from the finalized artifact in a trusted build job.
- [ ] Manifest records name/version/path, digest, source commit, and build ID.
- [ ] Expected digest comes from a verified manifest/attestation, not solely a co-located sidecar.
- [ ] Publishers and consumers use appropriately scoped identities.
- [ ] Nexus proxy checksum behavior is verified for the actual format/version.
- [ ] Maven/Gradle/npm/pip/Docker client verification is configured and tested.
- [ ] HTTPS/TLS trust is valid; certificate verification is not disabled.
- [ ] Signatures are verified against pinned trust roots, public keys, or identities/issuers.
- [ ] Provenance is verified before trusting claims; subject digest matches the artifact.
- [ ] Builder, source revision, build type, and parameters comply with policy.
- [ ] PASS/FAIL/WARN/EXCEPTION have clear definitions and actions.
- [ ] Exceptions record scope, owner, approver, ticket, and expiry.
- [ ] Checksum/signature mismatches block release/deployment and trigger investigation.
- [ ] Cache/upstream/hosted/group/client layers are differentiated when debugging.
- [ ] Signing keys are protected, audited, rotated, and revoked per runbook.
- [ ] Verification evidence is stored alongside release/deployment IDs.
- [ ] Negative tests prove policies block tampered artifacts.

## Official References

1. [Sonatype — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): configuring and operating Maven proxies/repositories.
2. [Sonatype Nexus Maven format source](https://github.com/sonatype/nexus-public/tree/main/public/common/components/formats/nexus-repository-maven): checksum policy field in Maven repository configuration.
3. [Sonatype Central — Publish Requirements](https://central.sonatype.org/publish/requirements/): checksum files when publishing to Central; do not confuse Central requirements with all Nexus hosted repositories.
4. [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): checksums and trusted keys in verification metadata.
5. [npm — package-lock.json](https://docs.npmjs.com/cli/v11/configuring-npm/package-lock-json): `integrity` field in lockfiles.
6. [pip — Secure Installs](https://pip.pypa.io/en/stable/topics/secure-installs/): hash-checking mode and `--require-hashes`.
7. [Sigstore — Cosign Quickstart](https://docs.sigstore.dev/quickstart/quickstart-cosign/): signing and verifying blobs/containers.
8. [Sigstore — Verifying Signatures](https://docs.sigstore.dev/cosign/verifying/verify/): identities, issuers, bundles, and signatures.
9. [Sigstore — Signing Blobs](https://docs.sigstore.dev/cosign/signing/signing_with_blobs/): signing files/blobs and bundles.
10. [SLSA — Build Provenance v1.2](https://slsa.dev/spec/v1.2/provenance): provenance subject, builder, build definition, and dependencies.
11. [SLSA — Verifying Artifacts](https://slsa.dev/spec/draft/verifying-artifacts): verifying provenance/signatures/digests; page marked draft.
12. [in-toto Attestation Framework](https://github.com/in-toto/attestation): statements and predicates for attestations.
