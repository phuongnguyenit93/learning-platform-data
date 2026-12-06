# Distinguishing Checksums, Digital Signatures, and Build Provenance

> **Chapter:** Supply Chain  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — learn to operate Sonatype Nexus Repository to manage, distribute, and control artifacts across build/release pipelines; covering hosted/proxy/group repositories, Maven, npm, Docker registry, retention policies, access control, CI/CD, backup, and incident handling.

## Learning Objectives

After this lesson, you will be able to:
1. Distinguish checksums, digital signatures, and provenance/attestation by the security goal each type of evidence addresses.
2. Explain the limitations of checksums when both the artifact and checksum file come from an untrusted source.
3. Verify signatures using trust anchors, validate signer identities, and handle key rotation/revocation.
4. Read provenance to correlate artifacts with source revisions, builders, workflows, parameters, and build timestamps.
5. Design a CI/CD flow to publish, verify, and promote artifacts through Nexus Repository.
6. Store evidence alongside artifacts, verify from a clean consumer, and investigate invalid hashes, signatures, or provenance.

## 1. Three Distinct Security Questions

In the software supply chain, checksums, digital signatures, and provenance often appear side by side, yet they answer three different questions:

| Evidence | Core Question | What It Can Prove | What It Does Not Prove on Its Own |
| --- | --- | --- | --- |
| **Checksum/hash** | Does the content match a known digest? | The current artifact has identical byte content to the reference data | Who created the artifact, which source produced the digest, or whether the build is safe |
| **Digital signature** | Was the data signed by the corresponding key, and is the signature valid under trust policy? | The signed content has not changed since signing; the signature was created by the corresponding private key | Whether the source commit, workflow, or build environment is trustworthy unless stated and verified in the payload |
| **Provenance/attestation** | From which source, builder, and process was the artifact created? | Claims about source, build definition, builder, invocation, and artifacts recorded by a signed/verified attestation | Whether the artifact content is completely safe or whether claims are accurate if the signer/builder was compromised |

A sound release process uses all three: hashes to identify content, signatures to authenticate evidence, and provenance to trace how the artifact was built. They complement one another; none completely replaces the others.

~~~mermaid
flowchart TD
    A["Artifact bytes"] --> H["Checksum: hash content"]
    A --> S["Signature: sign artifact or statement"]
    A --> P["Provenance: source + builder + workflow + materials"]
    H --> V["Consumer verifies digest"]
    S --> V2["Consumer verifies signer/trust policy"]
    P --> V3["Consumer verifies source/build claims"]
    V --> G{"All policy checks pass?"}
    V2 --> G
    V3 --> G
    G -->|Yes| R["Allow promote/deploy"]
    G -->|No| X["Quarantine / investigate"]
~~~

## 2. Checksums and Cryptographic Hashes

A checksum is a value computed from data content. In artifact workflows, cryptographic hashes like SHA-256 are commonly used to produce a fixed-length digest from any file.

Linux example:

~~~bash
sha256sum service-2.8.1.tar.gz
~~~

PowerShell example:

~~~powershell
Get-FileHash .\service-2.8.1.tar.gz -Algorithm SHA256
~~~

When downloading a file, consumers recompute the hash and compare it against an accepted digest:

~~~bash
sha256sum --check SHA256SUMS
~~~

If content differs by even a single byte, the SHA-256 digest is virtually guaranteed to differ. The term "checksum" is sometimes used broadly for simple error-checking codes; in supply chain contexts, specify the exact hash algorithm, such as `sha256`, and avoid obsolete algorithms for tamper resistance.

### 2.1. Hashes Detect Modification, Not Source Authenticity

Suppose Nexus stores:

~~~text
service-2.8.1.tar.gz
service-2.8.1.tar.gz.sha256
~~~

If a consumer downloads both the artifact and the `.sha256` file from the same compromised endpoint, an attacker can replace both. The hash still matches, yet the consumer has no guarantee the file originated from the real release pipeline.

Checksum trustworthiness depends on **the channel through which the digest is trusted**. Digests can come from a signed release record, a trusted attestation system, or an independent controlled distribution channel. Storing checksums next to artifacts is very useful for catching transmission/corruption errors, but insufficient against an adversary able to swap both.

### 2.2. Digests Must Bind to the Exact Content

Identify precisely which file is hashed:
- Hash of the built archive file (`.jar`, `.nupkg`, `.whl`, `.zip`, `.tar.gz`).
- Hash of individual OCI layers/manifests or image digests per the Docker/OCI model.
- Hash of manifests/provenance if binding evidence to artifacts.

Do not compare the hash of a compressed archive against an extracted directory; packaging differences, metadata, or file ordering produce different digests. Store filename, algorithm, digest, size, and version together to avoid ambiguity.

## 3. Digital Signatures and Trust

Digital signatures use asymmetric key pairs. The signer uses a private key to sign a payload or digest; the verifier uses a public key or accepted trust root to validate the signature.

High-level workflow:

1. Identify the payload to sign: direct artifact, manifest, provenance statement, or digest reference.
2. Hash the payload per the algorithm specified by the signature format.
3. Sign with the private key using the standardized algorithm and format.
4. Consumer retrieves the signature and public key/certificate/identity trust over an independent channel.
5. Verifier validates the cryptographic signature, signer identity, and policies on validity window/issuer/subject.
6. Consumer enforces policy before installing or deploying.

~~~mermaid
sequenceDiagram
    participant B as Trusted builder
    participant K as Signing identity
    participant N as Nexus
    participant C as Consumer
    B->>K: Artifact digest / attestation payload
    K-->>B: Signature
    B->>N: Artifact + signature + metadata
    C->>N: Download artifact and evidence
    N-->>C: Bytes and evidence
    C->>C: Verify digest and signature with trusted identity
    C->>C: Evaluate release policy
~~~

A signature is meaningful only when the public key or signer identity is trusted. If a consumer pulls an unauthenticated public key from the same mutable source, an attacker can supply their own key and matching signature.

### 3.1. What to Check Beyond Mathematical Validity

- **Signer identity:** which release workflow or organization owns the key/certificate/identity?
- **Trust root:** through which channel was the public key/certificate/issuer added to the trust store?
- **Scope:** which artifact types, repositories, or products is the signer authorized to sign?
- **Time validity:** was the certificate valid at the appropriate time; is the timestamp trusted?
- **Revocation/rotation:** has the key been revoked or superseded?
- **Algorithm policy:** are the algorithm and key size approved by the organization?
- **Payload binding:** does the signature cover the artifact bytes, digest, or specific statement?

Do not stop at "signature valid." A mathematically valid signature from a signer outside the allowlist, or one signing for the wrong repository/release channel, must still be rejected.

## 4. Provenance and Attestation

**Provenance** describes how an artifact was produced. It typically links the artifact to a source repository/revision, builder identity, build definition, invocation parameters, materials/dependencies, and outputs.

An **attestation** is a statement packaged in a standardized format that can be signed/verified by a trusted identity. Provenance is commonly issued as an attestation. A custom manifest does not become a trusted attestation simply by having a `buildId` field.

Information commonly included in provenance:

| Claim Group | Example | Why Needed |
| --- | --- | --- |
| Subject | Artifact name and digest | Precisely identifies the artifact being described |
| Source | Repository URI, commit/tag | Links the build to a source revision |
| Builder | CI system/workflow identity | Identifies who/what performed the build |
| Build definition | Pipeline/workflow reference and revision | Identifies the build process used |
| Invocation | Parameters or related triggers | Explains the conditions of the build run |
| Materials | Dependencies/base image/toolchain | Traces input components |
| Timing | Build timestamp | Aids auditing and investigation |
| Output | Artifact digest | Binds the statement to exact bytes |

Provenance can follow the SLSA provenance format or the in-toto attestation model. Exact schemas and fields depend on format/version. Consumers must validate the predicate type/schema, subject digest, and claims against policy rather than parsing arbitrary JSON loosely.

### 4.1. Provenance Does Not Guarantee a Safe Build

Provenance reports how a build is claimed to have happened. If a builder is compromised, a workflow holds excessive permissions, or input dependencies are malicious, provenance can still faithfully describe an unsafe build.

Therefore, trust policies must evaluate builder/workflow identity, source protection, secret management, runner isolation, dependency policies, and reproducibility. An unsigned provenance file uploaded by anyone without a trusted identity is merely unverified claimed data.

## 5. Common Formats and Standards

| Technology/Format | Role | When Used |
| --- | --- | --- |
| SHA-256 | Artifact hashing | Checking byte integrity and identifying files |
| OpenPGP/CMS or org-standardized signing | Digital signatures | Authenticating signers and payloads |
| Sigstore/cosign | Sign artifacts/OCI images and verify identity via trust model | Container or artifact pipelines supporting Sigstore |
| in-toto Attestation Framework | Describe and verify statements/attestations | Binding artifacts to predicates and signers |
| SLSA Provenance | Describe source, builder, and build process per SLSA levels/format | Evaluating build origin and supply-chain requirements |
| SBOM (SPDX/CycloneDX) | List software components | Inventory, license, and vulnerability analysis |

SBOM is not the same as provenance: an SBOM describes the components included inside an artifact; provenance describes how the artifact was created. Both can be signed and bound by digest to the corresponding release.

Nexus Repository stores/distributes artifacts and evidence files according to repository/API capabilities. Do not assume Nexus automatically generates or verifies all signature, SLSA, or in-toto standards. Generating, signing, verifying, and enforcing policies typically require CI tooling, admission/deployment policies, or supplemental trust management systems.

## 6. Attaching Evidence to Artifacts in Nexus

An example layout in a Raw hosted or suitable repository:

~~~text
releases/
  payments-api/2.8.1/
    payments-api-2.8.1.jar
    SHA256SUMS
    payments-api-2.8.1.intoto.jsonl
    payments-api-2.8.1.spdx.json
    release-metadata.json
~~~

This is an illustrative layout. For Maven/npm/NuGet/PyPI/Go/Docker, place packages in format-appropriate repositories so clients continue using native package protocols; evidence can be stored according to system capabilities and release conventions. For OCI images, digest/manifest identities have distinct semantics and should not be replaced by hashing an exported tar file when the goal is image registry verification.

Linking rules:
- Every piece of evidence must reference the artifact subject by digest, not just mutable names/versions.
- Evidence filenames/versions should indicate the product/release without replacing the subject digest.
- Keep artifacts and evidence within compatible access/retention scopes; do not let one be purged before the other.
- Use separate repositories/permissions for publishers and consumers where appropriate.
- Prevent consumers from modifying checksums, signatures, or provenance inside release namespaces.
- Record the trust policy version or signer identity reference used to verify the release.

### 6.1. Publish in a Verifiable Sequence

1. CI builds the artifact from an approved source revision.
2. CI computes the artifact's digest.
3. Release tooling generates provenance/attestation pointing to that digest.
4. Signing identity signs the statement/artifact per policy.
5. CI publishes the artifact and evidence to the appropriate Nexus hosted repository.
6. CI or a release verifier downloads back from Nexus and verifies digest/signature/provenance.
7. Only after verification passes is the release promoted or deployed.

Never publish a checksum file first and then rebuild a different artifact under the same version. For immutable releases, versions/paths must be unique; if content changes, issue a new release version/build identity and preserve history.

## 7. Checksum and Signature Example for Release Files

Example creating SHA-256 and checksum manifest on Linux:

~~~bash
sha256sum payments-api-2.8.1.jar > SHA256SUMS
sha256sum --check SHA256SUMS
~~~

Example signing the checksum file with GPG in a lab environment with configured keys:

~~~bash
gpg --armor --detach-sign --output SHA256SUMS.asc SHA256SUMS
~~~

Consumers need the public key authenticated over a trust channel:

~~~bash
gpg --verify SHA256SUMS.asc SHA256SUMS
sha256sum --check SHA256SUMS
~~~

Order matters: verify the checksum file's signature first, then check the artifact against the digest inside the authenticated file. Running `sha256sum --check` without authenticating the origin of `SHA256SUMS` only compares two downloaded files.

Example using variables to download from Nexus and verify:

~~~bash
set -eu
BASE=https://nexus.example.com/repository/releases-raw/payments-api/2.8.1
curl --fail --location --output payments-api-2.8.1.jar "$BASE/payments-api-2.8.1.jar"
curl --fail --location --output SHA256SUMS "$BASE/SHA256SUMS"
curl --fail --location --output SHA256SUMS.asc "$BASE/SHA256SUMS.asc"
gpg --verify SHA256SUMS.asc SHA256SUMS
sha256sum --check SHA256SUMS
~~~

Ensure public keys/key fingerprints are distributed and pinned via an independent channel. Never put private signing keys into Nexus or store them alongside artifacts in public folders.

## 8. Verifying Provenance Before Promotion

For in-toto/SLSA attestations, consumers or release gates must check at least:

1. **Subject digest:** attestation describes the exact digest of the downloaded artifact.
2. **Predicate/schema:** predicate type and version are supported; data parses/validates cleanly.
3. **Signer identity:** signature is valid and signer matches trust policy.
4. **Builder identity:** builder/workflow is on the allowlist and protected.
5. **Source repository/revision:** source URI and commit/tag match the approved release.
6. **Build definition:** pipeline/workflow revision and parameters comply with policy.
7. **Materials:** base images/dependencies/toolchains are recorded and compliant with policy.
8. **Policy result:** no mandatory claims are missing or conflicting.

A condensed provenance data example for illustration—not a complete standard-compliant attestation:

~~~json
{
  "subject": [
    {
      "name": "payments-api-2.8.1.jar",
      "digest": { "sha256": "<artifact-sha256>" }
    }
  ],
  "source": {
    "repository": "https://git.example.com/payments/api",
    "revision": "<git-commit-sha>"
  },
  "builder": {
    "id": "https://ci.example.com/workflows/release.yml@refs/tags/v2.8.1"
  },
  "build": {
    "runId": "release-4812"
  }
}
~~~

Consumers must not treat this example JSON as immediately trustworthy evidence. Standardized attestation formats, signatures, signer identities, and policy-enforcing verifiers are required. These fields must also map accurately to the chosen schema.

## 9. CI/CD: Dividing Evidence Generation and Verification Responsibilities

| Stage | Responsibility | Output Evidence |
| --- | --- | --- |
| Source checkout | Select immutable commit/tag, check branch protection | Source URI, commit SHA, tag |
| Build | Use approved builder/workflow, manage dependencies | Build ID, builder identity, materials |
| Test/scan | Run tests, SCA, secret scans, policy gates | Test results and reports |
| Package | Produce artifact, version, and digest | Artifact + SHA-256 |
| Attest/sign | Generate provenance/statement, sign with protected identity | Signed attestation/signature |
| Publish | Upload artifact and evidence to Nexus hosted | URL, component/version, upload result |
| Verify/readback | Download back and verify hash, signature, provenance | Verification report |
| Promote/deploy | Use only policy-passing artifacts; preserve digest | Promotion record, deployed digest |

~~~mermaid
flowchart TD
    A["Protected source revision"] --> B["Trusted CI builder"]
    B --> C["Build, test, scan"]
    C --> D["Artifact + digest"]
    D --> E["Generate provenance/SBOM"]
    E --> F["Sign evidence"]
    F --> G["Publish to Nexus hosted"]
    G --> H["Fresh verifier downloads"]
    H --> I{"Digest + signature + policy valid?"}
    I -->|No| Q["Quarantine and investigate"]
    I -->|Yes| P["Promote immutable artifact"]
~~~

Signing credentials must be protected from jobs running untrusted code. Prefer workload identity/keyless signing or signing services/HSM/KMS as supported by the organization; if using private key files, restrict jobs, file permissions, and lifetime. Never grant fork pull requests access to signing secrets.

## 10. Threat Scenarios and Interpreting Evidence

| Scenario | Checksum | Signature | Provenance | Action |
| --- | --- | --- | --- | --- |
| File corrupted in transit | Can detect if digest is trusted | Can detect if artifact/statement is signed | Does not necessarily identify cause | Re-download and check storage/network |
| Attacker replaces artifact and checksum at same source | May still match | Trusted signature will not match | Old attestation digest will not match subject | Quarantine and investigate |
| Artifact signed by unauthorized key | Hash may be right | Signature mathematically valid but signer untrusted | May contain valid claims but signer untrusted | Reject per trust policy |
| Built from unapproved commit | Hash cannot tell | Signature alone is insufficient to know source | Can indicate wrong source revision | Reject promotion |
| Builder compromised | Hash may match output | Signature from compromised builder remains mathematically valid | Provenance may reflect a tampered build | Investigate builder, workflow, and materials |
| Metadata detached from artifact | Linking digest can detect mismatch | Signature payload may target wrong subject | Subject digest shows which file evidence belongs to | Require matching evidence |
| Key exposed after release | Hash does not resolve key trust | Needs rotation/revocation and timestamping | Old attestations need evaluation against signer/time policy | Revoke, rotate, scope impact |

No single piece of evidence makes an artifact unconditionally safe. Decisions must combine digests, trusted identities, source policies, builder controls, dependency reviews, tests/scans, and approvals.

## 11. Troubleshooting Verification Failures

| Symptom | Possibility | Investigation Path |
| --- | --- | --- |
| SHA-256 mismatch | Wrong file, upload/download corruption, or tampered artifact | Preserve bad copy, recompute hash at source and Nexus; do not ignore |
| Signature invalid | Different payload, corrupted signature, or truncated file | Confirm exact payload/encoding and re-download evidence |
| Unknown signer/key | Trust root not installed or signer outside allowlist | Verify fingerprint/identity over trusted channel; do not blindly add unknown keys |
| Certificate expired/revoked | Certificate expired or revoked | Check timestamp, chain, revocation, and signing-time policy |
| Provenance subject mismatch | Attestation points to a different artifact digest | Halt promotion, trace build/version |
| Wrong source revision | Built from a different commit/tag than approved release | Cross-check Git SHA, pipeline run, and release approval |
| Untrusted builder/workflow | Identity or workflow not permitted by policy | Check issuer, repository, workflow ref, and protected environment |
| Missing provenance/SBOM | Pipeline failed to generate or retention detached from artifact | Check build stage and artifact association |
| Verifies on laptop but fails in CI | Differing trust stores/tool versions/configs | Standardize verifier, CA, public keys, and policy files |
| Artifact in Nexus but evidence 404 | Incomplete upload, path mismatch, or cleanup policy | Check publish manifest, repository path, and retention |

### 11.1. Investigation Procedure

1. Halt promotion/deployment of the artifact failing verification.
2. Record name/version, repository URL, expected digest, and computed digest.
3. Preserve exact bytes, response headers, timestamps, and evidence for investigation.
4. Check signer identity/trust root from an independent source; do not import a key merely because a server suggests it.
5. Check statement subject digest, source revision, builder, and predicate/schema.
6. Cross-check CI logs, Git refs, dependency materials, and Nexus upload/download logs.
7. If key/builder compromise is suspected, revoke/disable per incident process and identify affected releases.
8. Rebuild/republish only under a new version or release identity after addressing the root cause.

Never update a checksum file to make a failing artifact pass. If the same immutable version exhibits altered content, treat it as a release incident and preserve audit records.

## 12. Retention Policy and Traceability on Nexus

Artifacts and evidence must share compatible lifecycles:
- Retain artifacts, checksums, signatures, provenance, SBOMs, and release records long enough under retention policy.
- Prevent cleanup from deleting evidence before artifacts or vice versa if consumers must verify older releases.
- Use separate repositories/roles for publisher writes and consumer reads; restrict editing/deleting metadata post-release.
- Log repository, path, component/version, digest, and upload timestamp.
- Back up blob stores alongside databases/configurations per Nexus procedures; test restores to ensure artifacts and evidence stay linked.
- After restore or migration, run verification samples on older releases rather than merely checking file visibility in the UI.

Nexus stores evidence as artifacts according to repository mechanisms; enforcing release policy requires verifiers or gates on the CI/deployment side. Having signature files alongside a component does not mean Nexus automatically rejects downloads when a signature is invalid.

## 13. Practical Exercise: Proving a Release Is Traceable

**Scenario:** A pipeline releases `payments-api` version `2.8.1` to a Nexus Maven hosted repository. Production consumers may deploy only verified artifacts.

### Task A — Create Artifact and Checksum

1. Check out the approved release Git tag and record the commit SHA.
2. Build the JAR using the standardized pipeline/toolchain.
3. Generate SHA-256 for the JAR and record the digest in the release record.
4. Upload the JAR to Maven hosted; do not modify content/version after publishing.
5. Download the JAR into a clean workspace and recompute the hash.

### Task B — Sign and Generate Provenance

1. Use an approved signing identity to sign the digest or attestation in the team's standard format.
2. Generate provenance stating subject digest, source URI/revision, builder/workflow, and key materials.
3. If the pipeline generates an SBOM, bind the SBOM to the exact artifact digest.
4. Publish the signature, attestation, and SBOM to designated locations.
5. Ensure public keys/trust policies are distributed via an independent channel.

### Task C — Consumer Verification

1. Download the JAR and evidence from Nexus using a read-only consumer identity.
2. Verify the digest.
3. Verify the signature and signer identity.
4. Check that provenance subject matches the digest, and that source revision and builder/workflow are permitted.
5. Mark the release eligible only when all policy checks pass.
6. Test altering one byte of the JAR, altering the checksum file, using an untrusted key, and changing the subject digest in the attestation; each test must be caught.

### Acceptance Report

| Field | Data to Record |
| --- | --- |
| Nexus repository | Repository format/name and artifact URL |
| Artifact | Name, version, size, and SHA-256 |
| Source | Git repository, tag, commit SHA |
| Builder | CI identity, workflow reference, run ID |
| Signature | Format, signer identity, trust root, result |
| Provenance | Predicate/schema, subject digest, verification result |
| SBOM | Format/version and linked artifact digest |
| Consumer | Verifier version, trust policy, read identity |
| Result | Pass/fail and policy reason |
| Retention | Artifact/evidence retention and backup reference |

### Self-Assessment Questions

1. How does a checksum differ from a digital signature?
2. Why are a checksum and artifact downloaded from the same source insufficient against an attacker replacing both?
3. Does a mathematically valid signature automatically mean the signer is trusted?
4. How must public keys/trust roots be distributed?
5. How does provenance differ from an SBOM?
6. Why must the subject digest match the artifact the consumer is downloading?
7. Which claims in provenance link a build to its source and builder?
8. How does a compromised builder affect the meaning of provenance and signatures?
9. Why should an artifact be re-verified after reading back from Nexus?
10. Which components must be retained together under retention policies?
11. How should a pipeline respond to invalid signatures or provenance mismatches?
12. How can you prove a release is traceable from a production artifact back to a Git commit and CI run?

## 14. Key Takeaways

- **Checksums** identify content and detect altered bytes; trustworthiness depends on the source providing the digest.
- **Digital signatures** bind payloads to private keys; consumers must still verify signer identity, trust root, scope, and key status.
- **Provenance/attestations** describe source, builder, workflow, materials, and output; trustworthy only when format is validated and signer/builder are accepted by policy.
- SBOMs describe software components; provenance describes how artifacts were built. Bind both to the appropriate subject digest.
- Nexus can store and distribute artifacts/evidence, but CI or dedicated verifiers must sign, inspect provenance, and enforce release policies.
- The safe flow is build → hash → attest/sign → publish → readback → verify → promote; on verification failure, quarantine and investigate.
- Keep artifacts and evidence on aligned lifecycles, with least-privilege access, backups, and audits to preserve release traceability.

## References

- [NIST FIPS 180-4 — Secure Hash Standard](https://csrc.nist.gov/pubs/fips/180-4/upd1/final)
- [NIST FIPS 186-5 — Digital Signature Standard](https://csrc.nist.gov/pubs/fips/186-5/final)
- [SLSA — Provenance](https://slsa.dev/spec/v1.1/provenance)
- [in-toto Attestation Framework](https://github.com/in-toto/attestation)
- [Sigstore Documentation](https://docs.sigstore.dev/)
- [SPDX Specification](https://spdx.github.io/spdx-spec/)
- [CycloneDX Specification](https://cyclonedx.org/specification/)
