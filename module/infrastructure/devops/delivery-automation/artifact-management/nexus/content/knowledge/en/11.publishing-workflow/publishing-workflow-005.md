# Verifying Checksums, Signatures, and Content Against Project Requirements

> **Chapter:** Publishing Workflow  
> **Module:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS`  
> **Context:** Sonatype Nexus Repository manages, stores, and distributes Maven, npm, and Docker artifacts in CI/CD. This lesson focuses on **pre- and post-publish quality and integrity gates**, combining checksums, digital signatures, content inspection, access control, and release evidence.

## 1. Learning Objectives

Upon completing this lesson, learners will be able to:

1. Distinguish **byte integrity**, **origin authenticity**, and **project policy compliance**.
2. Compute and verify SHA-256/SHA-512, and understand why a checksum alone does not prove who published an artifact.
3. Sign and verify artifacts with digital signatures such as OpenPGP/GPG; explain key management, trusted keys, and the danger of verifying signatures without a trust policy.
4. Evaluate Maven JAR/POM, npm tarball/metadata, and Docker image/tag/digest against project requirements.
5. Build a **build → inspect → sign → publish to Nexus hosted → re-download → verify → approve release** workflow.
6. Identify where to apply SBOMs, SCA, license policies, secret scanning, malware scanning, and provenance controls.
7. Diagnose checksum mismatches, invalid signatures, missing SBOMs, policy violations, and metadata errors without directly deleting or editing Nexus data.

> **Important scope:** Nexus Repository is an artifact storage and distribution system. Capabilities for **automated scanning, policy blocking, signing, quarantine, or signature verification** depend on the product, version, edition, license, and external integrations. Do not assume merely creating a hosted repository enables all security checks discussed here.

## 2. Three Distinct Questions That Must Be Answered

An `orders-api-1.7.3.jar` file can have a valid checksum while still containing malware. A signature can be mathematically valid while belonging to a key of someone unauthorized to release. A package free of known vulnerabilities can still lack an approved license or have wrong release coordinates.

| Question | Typical mechanism | What it proves | What it does not prove on its own |
| --- | --- | --- | --- |
| **Are the bytes exactly as expected?** | SHA-256/SHA-512, registry digest, npm integrity | Content matches the reference digest value | Who authored it, or whether the file is safe |
| **Who released it, and was it altered since signing?** | OpenPGP signature, Sigstore/cosign, appropriate PKI | Holder of the signing key/identity signed the content and bytes match the signature | That the signer is authorized by the org, or that code has no flaws |
| **Does the content meet release criteria?** | Policy gates: SBOM, SCA/CVE, license, secret scan, malware scan, structure/metadata checks | Checks ran per policy with evidence at that point in time | Zero future risk; transitive dependencies will stay safe forever |
| **Can the exact approved build be redeployed?** | Immutable versions, image digests, checksum baselines, stored artifacts + provenance | CD has a concrete basis to pin the release | That pipelines will always have read access or registry availability |

A secure publishing workflow needs **multiple combined layers**, not choosing just one of the three.

### Two Counterexamples

- An attacker can replace both the JAR file **and the `.sha256` file** on the same server. Upon download, the two files still match each other yet provide no independent origin proof. Checksums must therefore be verified against a **trusted baseline**, such as a digest stored in a protected CI/attestation system.
- A CI team signs with a self-generated PGP key, while the verifier fetches the public key from the same untrusted server. The signature verifies successfully while giving no assurance the key belongs to an authorized release team. A pre-approved trust anchor and key/identity policy are required.

## 3. Where Does Nexus Sit in the Release Chain?

```mermaid
flowchart LR
    SRC["Git commit + review"] --> BUILD["Build in CI"]
    BUILD --> TEST["Tests + artifact structure"]
    TEST --> SCAN["SBOM + SCA + license + secret/policy"]
    SCAN --> HASH["Compute SHA-256 + record baseline"]
    HASH --> SIGN["Sign artifact / generate provenance"]
    SIGN --> GATE{"Release gate passes?"}
    GATE -->|"No"| REJ["Block, fail build, save evidence"]
    GATE -->|"Yes"| PUB["Publish to Nexus hosted"]
    PUB --> GET["Download published build via Nexus"]
    GET --> VERIFY["Compare digest + signature + coordinates"]
    VERIFY --> APP{"Exact approved artifact?"}
    APP -->|"Yes"| CD["Deploy using pinned version/digest"]
    APP -->|"No"| HOLD["Halt release, investigate"]
```

Some organizations prefer to **publish to a staging/quarantine area before scanning**, and only then promote to a release repository. That is valid provided the pipeline is explicit, permissions are enforced, production CD cannot read unapproved artifacts, and promotion is supported by your Nexus version/edition. Never assume every Nexus edition provides an in-place promotion/blob-copy button; workflows may require release tools or appropriate APIs.

### 3.1. Roles of Repositories

| Nexus repository type | Role in this lesson | Appropriate action |
| --- | --- | --- |
| **Maven/npm/Docker hosted** | Receives and retains org-published artifacts | CI holds publish rights; runtime/CD holds read rights |
| **Proxy** | Caches upstream dependencies or base images | CI fetches dependencies via proxy; never use as internal publish target |
| **Group** | Unified read endpoint across format-compatible hosted/proxy repos | Dev/CI/CD downloads; normally not an upload endpoint |
| **Staging repo (if designed)** | Holds candidates awaiting approval with restricted read access | Block production deploys until gates pass |
| **Release repo** | Retains approved versions for rollback and auditing | Restrict redeploy/overwrites and govern cleanup via retention |

**Never treat a repository name as security proof:** a hosted repo named `maven-releases` can still accept invalid artifacts if upload permissions, version policies, or CI gates are misconfigured.

## 4. Checksums: Confirming Byte-Level Integrity

### 4.1. How Are Cryptographic Hashes Used?

Hash functions such as SHA-256 take arbitrary-sized data and produce a fixed-length digest. Identical bytes yield identical digests; even a tiny change drastically alters the digest.

```text
artifact bytes ──SHA-256──> 256-bit digest (64 hex characters)
artifact bytes ──SHA-512──> 512-bit digest (128 hex characters)
```

**Recommendation:** use SHA-256 or SHA-512 for new checks. The Maven ecosystem historically used SHA-1/MD5 sidecar files for legacy compatibility; do not rely on MD5/SHA-1 as strong cryptographic proof against an active collision adversary. Which checksums Nexus generates or exposes depends on repository format, version, and API.

### 4.2. Computing Checksums on Linux

Suppose CI built files under `target`:

```bash
sha256sum target/orders-api-1.7.3.jar
sha512sum target/orders-api-1.7.3.jar

# Generate a digest list file for the newly built artifact:
cd target
sha256sum orders-api-1.7.3.jar > orders-api-1.7.3.jar.sha256
sha256sum -c orders-api-1.7.3.jar.sha256
```

A successful `sha256sum -c` typically prints:

```text
orders-api-1.7.3.jar: OK
```

**Warning:** the `.sha256` file above was generated from the artifact **on the same build/check machine**. It detects modifications since file creation, but does not establish a trust anchor. Post-publish, compare against a digest **recorded prior to upload** in a trusted evidence store (e.g., read-only CI system, signed release record).

### 4.3. One Way to Verify Post-Publish

Suppose CI stored the trusted SHA-256 digest in `EXPECTED_SHA256` from a protected release record. Download the artifact from Nexus **hosted** over TLS:

```bash
set -euo pipefail

curl -fSL \
  --output orders-api-1.7.3.jar \
  "https://nexus.example.internal/repository/maven-releases/com/acme/orders/orders-api/1.7.3/orders-api-1.7.3.jar"

# EXPECTED_SHA256 must come from a trusted CI record, not generated from the downloaded file.
printf '%s  %s\n' "$EXPECTED_SHA256" "orders-api-1.7.3.jar" \
  | sha256sum -c -
```

This snippet assumes the client has read permissions configured securely (e.g., token from a credential manager via a restricted curl config file). **Never embed usernames/passwords in URLs**, and never pass `curl -k` to bypass TLS verification. The Maven path is an example for `com.acme.orders:orders-api:1.7.3`; substitute real coordinates.

If the exit code is non-zero, **do not deploy**. Distinguish download failures from checksum mismatches; never "update" `EXPECTED_SHA256` just to match a newly downloaded file.

### 4.4. When Can a Checksum Legitimately Change?

- Rebuilding the same source with a different JDK/plugin, ZIP/JAR timestamps, entry ordering, or environment.
- Pipeline steps mutating bytes after hashing (repacking, normalizing, injecting configs, signing inside the file, or recompressing).
- Names/tags/versions overwritten in a repository permitting redeploys.
- Rebuilding a Docker image producing different manifests/layers despite an unchanged Dockerfile.

Therefore, **compute checksums on the final publishable bytes**, after all file-modifying steps, record the digest, and publish **that exact file**. Never rebuild post-approval to produce production artifacts expecting identical checksums unless builds are designed to be reproducible.

## 5. Digital Signatures: Authenticating the Publishing Person or System

### 5.1. How Do Digital Signatures Differ from Checksums?

A checksum is a public calculation over data—anyone can compute it. A signature uses a **private key** or authorized signing identity to prove a specific entity signed specific content; verifiers use the corresponding public key or identity verification mechanism.

```mermaid
sequenceDiagram
    participant CI as Release pipeline
    participant K as HSM / private key signing
    participant NX as Nexus hosted
    participant CD as Consumer / deployment
    CI->>CI: Compute final artifact hash
    CI->>K: Request signature for artifact/provenance
    K-->>CI: Detached signature
    CI->>NX: Publish artifact + signature/evidence
    CD->>NX: Download artifact + signature
    CD->>CD: Verify bytes match signature
    CD->>CD: Verify public key/identity is trusted
    CD-->>CD: Accept only if both pass
```

**Simply seeing a `.asc` file or `Good signature` is not enough:** tooling must verify the signing key is allowed by trust policy, is valid/unrevoked per process, and the artifact and coordinates match the intended release.

### 5.2. Detached OpenPGP Signatures with GPG

Example signing a finished JAR in a key-controlled release environment:

```bash
# CI must already have secure signing capability; never commit private keys to source.
gpg --batch --armor --detach-sign \
  --output orders-api-1.7.3.jar.asc \
  orders-api-1.7.3.jar

# Verify signature file against the exact signed file.
gpg --verify orders-api-1.7.3.jar.asc orders-api-1.7.3.jar
```

A detached signature does not alter the JAR's bytes. Public keys must be fetched from an **approved independent identity source**. For production CI, prefer a signing service/HSM or supported key-vault mechanism over leaving plaintext private keys in workspaces.

Maven artifacts may include **POM and JAR**, so policy may require signing the published POM, JAR, and supplementary artifacts like sources/javadoc. **A JAR signature does not prove the POM was untouched** unless the POM is checked separately.

### 5.3. Integrating Maven GPG Plugin

Maven projects can use `maven-gpg-plugin` to sign attached project artifacts during the `verify` phase:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-gpg-plugin</artifactId>
      <version>3.2.4</version>
      <executions>
        <execution>
          <id>sign-artifacts</id>
          <phase>verify</phase>
          <goals>
            <goal>sign</goal>
          </goals>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
```

On a release runner, `mvn -B clean deploy` (or running appropriate lifecycle phases) executes test/package/verify then deploy; when `maven-gpg-plugin` is properly configured, signatures attach to the deploy. Verify plugin/JDK compatibility and the organization's supported non-interactive signing setup. Never hardcode passphrases/private keys in committed `pom.xml` or `settings.xml`.

**Important:** Maven deploying `.asc` files does not automatically mean Nexus **enforces signature verification upon upload**. To require "only validly signed builds may be published," implement CI gates and/or products/integrations that actually inspect and block.

### 5.4. Managing Signing Keys and Verification Flows

| Item | Minimum policy |
| --- | --- |
| Key creation/issuance | Defined owner, purpose, identity, and approval |
| Private key | Never in Git, container images, or logs; prefer HSM/KMS/signing service when suitable |
| Public key | Distributed via independent channel; verify fingerprint against approved source |
| Signer identity | Map key or identity to authorized release role |
| Rotation/revocation | Process to rotate keys, notify, assess old releases, and check revocations |
| Audit | Log verification outcome, timestamp, digest, key fingerprint, commit/build ID |
| External publishing | Align on public key trust model and target ecosystem requirements |

**Note:** a currently expired key does not automatically invalidate all historical signatures; verification depends on signing time and trust policy. Each organization must define how historical signatures, timestamps, and revocations are evaluated in its verification tooling.

## 6. Signatures and Digests for Docker/OCI Images

### 6.1. Tags Are Not Integrity Proof

`orders-api:1.7.3` is a name/tag that can point to a different manifest after a subsequent push. An **OCI digest** like `sha256:...` references a specific manifest or index content returned by the registry.

```text
nexus.example.internal:5001/orders-api:1.7.3
                       └────────── tag can be changed
nexus.example.internal:5001/orders-api@sha256:<digest>
                       └────────── content-addressed digest reference
```

Registry digests verify **identified content**, though they do not inherently prove who was authorized to build or sign the image. For multi-architecture images, distinguish the **image index** digest from each platform's **manifest** digest.

### 6.2. Build Once, Record Digest After Push

Example when the Docker hosted connector is properly configured with push access:

```bash
docker build -t nexus.example.internal:5001/orders-api:1.7.3 .
docker push nexus.example.internal:5001/orders-api:1.7.3

# Read manifest/index from registry to verify published digest.
docker buildx imagetools inspect \
  nexus.example.internal:5001/orders-api:1.7.3
```

`imagetools inspect` depends on Docker Buildx being installed, network/auth connectivity, and registry support. When pipelines use `docker buildx build --push`, digests can also be captured via Buildx metadata files. **Store the registry-confirmed digest**; never assume local image ID, config digest, and pushed manifest digest are identical.

### 6.3. Signing and Verifying Images with cosign (Illustrative)

When the registry, Nexus version, and signing tool support storing/retrieving OCI signatures under a verified model:

```bash
# Registry digest captured by pipeline from push output and verified.
IMAGE="nexus.example.internal:5001/orders-api@sha256:<digest-thuc-te>"

# Example private cosign key in a protected signing environment.
cosign sign --key /secure/signing/cosign.key "$IMAGE"

# Consumer verifies using a public key distributed via a trusted channel.
cosign verify --key /secure/trust/cosign.pub "$IMAGE"
```

`<digest-thuc-te>` is a placeholder; these commands cannot run verbatim. Production setups may use **keyless OIDC signing** with identity/issuer policies or another signing service; syntax and identity flags vary by cosign version. **Nexus Repository does not sign or verify images for you by default.**

**Compatibility warning:** how cosign stores signatures/attestations (OCI referrers, tag-based fallback, or legacy schemes) must match your registry/Nexus edition and version. Before adopting, test **push → sign → pull/verify** end-to-end on a staging registry, including backup, cleanup, and promotion; never let cleanup purge signatures/attestations attached to production digests.

### 6.4. Supplementary Evidence

- **Provenance/attestation:** which commit, pipeline, builder/runner, and input materials produced it.
- **SBOM:** inventory of packages/components inside the image; an SBOM alone does not prove the file is safe.
- **Vulnerability scan:** detects known CVEs at scan time against acceptance thresholds.
- **Signature verification:** confirms the manifest/digest was signed by a trusted entity.

CD should reference approved digests, verify signatures/attestations per policy, and record results; never automatically pull `latest` simply because the image name matches the project.

## 7. Maven: Checksums, POM, and Release Structure

### 7.1. Validating Coordinates Before Publish

A Maven artifact is identified by:

```text
groupId:artifactId:version[:classifier][:type]
Example: com.acme.orders:orders-api:1.7.3
Maven path:
com/acme/orders/orders-api/1.7.3/orders-api-1.7.3.jar
```

Before deploying, inspect the POM and final outputs:

- `groupId`, `artifactId`, and `version` match the release plan.
- `packaging` is appropriate: `jar`, `pom`, `war`, or project format.
- Coordinates and dependency graph contain no unwanted versions.
- `-SNAPSHOT` goes only to snapshot hosted; releases never use policies permitting free overwrites.
- JAR/ZIP opens cleanly and contains required files; no secrets, test fixtures, or non-distributable internal binaries.

Example verification commands:

```bash
mvn -B -s settings-ci.xml clean verify

# Verify archive extracts cleanly without corrupt entries.
unzip -t target/orders-api-1.7.3.jar

# List archive entries to audit contents if needed.
jar tf target/orders-api-1.7.3.jar
```

`unzip` and `jar` availability depends on environment; `unzip -t` only checks ZIP/CRC structural integrity, **not that the JAR is authorized for release**. In multi-module builds or builds with classifiers/sources, verify the exact artifact files actually being deployed.

### 7.2. Nexus Checksum Exposure for Maven

Depending on format and version, Nexus exposes checksums via asset attributes/API or sidecar files (`.sha1`/`.md5`/`.sha256`/...). **Do not rely on the presence of a specific sidecar extension** to assume all repositories auto-publish SHA-256 sidecars.

Reliable workflow:

1. CI computes SHA-256 on the final file and records the digest in an independent release manifest.
2. CI signs the file (and POM if policy requires), publishing the complete set to Maven hosted.
3. A separate client re-downloads the exact file from hosted using read credentials.
4. Compare SHA-256 byte-by-byte against the CI baseline; verify detached signatures against approved public keys.
5. Verify actual coordinates, version, and metadata match the release record.
6. On mismatch, hold the build from deployment and investigate.

### 7.3. Parent POM, BOM, and Internal Dependencies

A JAR with a valid checksum whose POM specifies wrong dependency versions can still break downstream builds. For Java, verify:

- `mvn help:effective-pom` or `dependency:tree` for the exact commit and active profiles.
- Dependencies comply with bans (CVEs over threshold, forbidden licenses, snapshots in a release).
- Parent POM/BOM versions are pinned and fetched from authorized Nexus proxy/group sources.
- Maven build plugins have pinned versions and come from policy-approved endpoints.

**Integrity of the JAR alone does not replace metadata and dependency-graph consistency.**

## 8. npm: Published Packages Differ from Cache Repositories

### 8.1. Data That Must Be Verified

With npm hosted, artifacts typically consist of a `.tgz` tarball and package/version metadata. For `@acme/ui-kit@2.3.0`, gates should check:

- `package.json` has `name`, `version`, `files`, `main`/`exports`/`types` matching the contract.
- The tarball contains built files, README, license, declarations, and required assets; **never `.env`, keys, test secrets, or unauthorized private sources**.
- `dependencies` and `peerDependencies` satisfy policy; forbid `*` ranges or uncontrolled dist-tags on critical releases if disallowed by the team.
- Tarball installs cleanly in a fresh project via the Nexus npm group.
- `integrity` in lockfile/metadata matches the downloaded artifact and client registry settings.

### 8.2. Pre-Publish Checks

```bash
npm ci
npm test
npm run build

# Preview packed contents; inspect scripts that may execute during pack/publish.
npm pack --dry-run --json
```

**Do not assume `npm pack --dry-run` is completely side-effect-free:** lifecycle scripts may run depending on npm/package setup; CI needs isolated runners, minimal secret scope, and script review for untrusted packages.

You can generate a candidate tarball to compute checksums:

```bash
# Run in a writable test/lab workspace.
mkdir -p ./release-candidates
npm pack --pack-destination ./release-candidates
sha256sum ./release-candidates/*.tgz
```

Only use wildcards when the directory holds exclusively the package under test. Repacking after signing/approval can change tarball bytes; **publish the exact approved candidate** or maintain equivalent proof.

### 8.3. What Is npm `integrity`?

`package-lock.json` can include a Subresource Integrity `integrity` field, commonly `sha512-...` (base64-encoded digest). During `npm ci`/`npm install`, npm compares downloaded tarballs against recorded integrity and fails with errors like `EINTEGRITY` on mismatch.

Abbreviated format example:

```json
{
  "packages": {
    "node_modules/@acme/ui-kit": {
      "version": "2.3.0",
      "resolved": "https://nexus.example.internal/repository/npm-group/@acme/ui-kit/-/ui-kit-2.3.0.tgz",
      "integrity": "sha512-<digest-base64>"
    }
  }
}
```

This is an **illustrative example**, not a lockfile with a valid checksum. `integrity` detects byte drift relative to the lockfile, though an attacker modifying the lockfile or resolved paths could still undermine trust. Review/protect lockfiles and verify source registries; Nexus may require metadata/tarball URL rewriting depending on config.

**npm provenance/signatures** depend on the registry, CLI, and publishing service. Do not assume npm hosted in every Nexus version accepts or verifies provenance identically to `npmjs.com`. If attestations are required, test storage/retrieval on your target registry and enforce appropriate external gates.

### 8.4. Publishing and Re-Verifying

In CI, configure `publishConfig.registry` or pass `npm publish --registry` to **publish to npm hosted** with a publish-scoped token. Post-publish:

1. Verify exact `name@version` appears on npm hosted.
2. Fetch from Nexus npm group/hosted in an independent consumer, installing with an approved lockfile.
3. Verify required package contents, integration tests, digest/integrity, and metadata.
4. Keep published versions immutable per policy; never modify the same `version` to hide a defective release.

## 9. Checking Content Against Project Requirements

### 9.1. What Are Project Requirements?

"An artifact built" does not mean "eligible for release." Maintain versioned, owned, and verifiable **release acceptance criteria** documented as policy.

| Category | Questions to answer | Minimum evidence | Example severity |
| --- | --- | --- | --- |
| **Metadata** | Are coordinates/version/namespace/format valid? | POM, `package.json`, image config, release manifest | Blocking |
| **Integrity** | Do final bytes match the baseline? | SHA-256 or digest from CI, downloaded from Nexus and matched | Blocking |
| **Signature/origin** | Is the signing person/bot authorized? | Verification output, key fingerprint, or OIDC identity | Blocking |
| **Testing** | Did unit/integration/contract tests pass? | CI test reports bound to commit/build | Blocking |
| **SBOM** | Are components and dependencies inventoried? | CycloneDX or SPDX generated from actual build/image | Blocking or warn per policy |
| **Vulnerabilities** | Are there CVEs exceeding thresholds? | SCA scan, severity, exploitability, time-bound exceptions | Blocking per policy |
| **Licenses** | Do dependencies use banned/restricted licenses? | License report, allow/deny lists, review | Blocking per policy |
| **Secrets** | Were tokens/keys/passwords accidentally packaged? | Secret scan, blocking rules, file content inspection | Blocking |
| **Contents** | Are required files present and forbidden files absent? | JAR entries, npm tarball list, image paths/layers | Blocking or warn |
| **Provenance** | Is there evidence of code/commit, builder, and pipeline? | Attestation, artifact digest, workflow identity | Blocking for strict environments |
| **Rollback readiness** | Can the release be re-downloaded? | Immutable version/digest, retention, restore/pull test | Block release if missing |

Organizations may add internal standards: API compatibility, schema migrations, size budgets, performance baselines, FIPS/compliance, permitted embedded data, non-root containers, non-EOL runtimes, and approved base image lists.

### 9.2. Example Auditable Release Policy

```yaml
# Conceptual example: release-policy.yml, not a default Nexus config.
policyVersion: 1
owner: team-platform-security
scope:
  formats: [maven, npm, docker]
  environment: production
checks:
  checksum:
    algorithm: sha256
    baselineSource: protected-ci-release-record
    required: true
  signature:
    required: true
    trustedIdentities:
      - release-bot@example.internal
  sbom:
    required: true
    acceptedFormats: [CycloneDX, SPDX]
  vulnerability:
    threshold: high
    exceptionRequiresOwner: true
    exceptionRequiresExpiry: true
  license:
    deny: [UNAPPROVED_LICENSE]
  secretScan:
    required: true
  tests:
    required: [unit, integration]
release:
  immutableVersion: true
  postPublishReadback: true
  retainForRollback: true
```

This is an **illustrative format for acceptance criteria**, not a file Nexus reads directly. Enforcement requires a CI job, policy engine, or service executing checks and returning **pass/fail with evidence**. Avoid turning YAML into "window-dressing documentation" never executed by pipelines.

### 9.3. Structural Checks Do Not Replace Security Checks

- `unzip -t` on a JAR or testing that a `.tgz` opens detects only structural/CRC errors, not safe source code.
- Secret scanning can miss encoded or novel secrets; pair with code review and secret management.
- SCA depends on CVE feeds, SBOM quality, and database freshness at scan time; implement post-release re-scanning when new CVEs emerge.
- Signatures verify the signer, not that everything produced by that entity was reviewed.
- License checks need classification rules aligned with commercial/distribution intent, not blind trust in self-declared package metadata.

## 10. SBOM and Provenance in the Publishing Workflow

### 10.1. What Is an SBOM?

A **Software Bill of Materials** inventories software components and dependencies inside a product, typically in CycloneDX or SPDX format. SBOMs can be generated from Maven/Gradle/npm dependency graphs and/or from the final container image.

For a Java service packaged in a Docker image:

1. Generate an application SBOM from the dependency graph.
2. Generate or inspect an SBOM for the **final image**, including OS packages/runtime inside the base image.
3. Link the SBOM to the **artifact digest/commit/release version**.
4. Store or publish the SBOM per policy (separate artifact, attestation, or governance system).
5. Ensure consumers/CD fetch the SBOM matching the deployed digest.

An SBOM is only useful when tied to the exact artifact. An unlinked `sbom.json` can be confused with another build.

### 10.2. How Does Provenance Differ from an SBOM?

| Evidence | Answers | Example |
| --- | --- | --- |
| SHA-256/digest | Which bytes? | JAR file digest or OCI manifest digest |
| Signature | Which signing entity? | Key fingerprint/cosign identity |
| SBOM | Which components are inside? | List of packages + versions |
| Provenance | How and where was it built? | Git commit, builder ID, workflow, materials |
| Test/scan results | Which checks did it pass? | CI run ID, SCA report, timestamp |
| Approval record | Who approved the release and for what scope? | Release ticket/owner, timestamp, exceptions |

Provenance standards like SLSA or in-toto help establish a signed chain of evidence from source to artifact. However, **self-asserted pipeline provenance without source authentication** cannot withstand a compromised pipeline or runner. Trust models and hardening builders/CI are integral to the design.

### 10.3. Binding Evidence to Artifacts

A sample release manifest:

```json
{
  "service": "orders-api",
  "version": "1.7.3",
  "gitCommit": "<full-commit-sha>",
  "ciRunId": "<build-run-id>",
  "artifacts": [
    {
      "type": "maven-jar",
      "coordinates": "com.acme.orders:orders-api:1.7.3",
      "sha256": "<64-hex-characters>"
    },
    {
      "type": "oci-image",
      "ref": "nexus.example.internal:5001/orders-api@sha256:<digest>"
    }
  ],
  "sbomRef": "<uri-or-artifact-reference>",
  "signatureVerification": "passed",
  "policyVersion": 1
}
```

Placeholders in the sample are not real checksums/digests/commits. Release manifests must be protected from tampering; depending on architecture, sign the manifest or attach it as an attestation. **Do not release solely because a manifest self-reports `passed`**; gates must verify real check evidence.

## 11. Where to Enforce Gates in CI/CD

### 11.1. Pre-Publish Gates

Used to keep unauthorized artifacts out of hosted release repositories:

1. Check out a reviewed, source-verified commit.
2. Build in an environment with pinned JDK/Node/Docker/Gradle versions.
3. Run tests and produce a single candidate artifact.
4. Check structure, metadata, secrets, and contents.
5. Generate SBOM and run SCA/license/malware scans per policy.
6. Compute SHA-256/digest of the **final bytes** and save the baseline to a protected release record system.
7. Sign the artifact/manifest with an authorized identity; immediately verify the signature against the candidate.
8. If any mandatory check fails, **do not publish to release hosted**.

**Avoid ordering bugs:** if you build a JAR, compute its checksum, and then run a step appending files into the JAR, the old checksum is no longer the baseline of the published file. With detached signatures, sign and verify the final file—never regenerate the artifact after signing.

### 11.2. Post-Publish Gates

Even when pre-publish gates succeed, verify the **actual bytes consumers download from Nexus**:

1. CI publishes to hosted (or staging with restricted read access).
2. Re-download using a **consumer read path/identity**, not just checking upload exit code 0.
3. Compare SHA-256 against the stored CI baseline; verify signatures and trust policy if required.
4. Verify package/version coordinates, metadata, and artifact form (POM/JAR, npm tarball, OCI manifest).
5. If passing, issue the approval record so CD consumes only approved coordinates/digests.
6. On mismatch, **halt rollout** and place the release under investigation; never silently overwrite the same version.

When downloading from a **group** instead of hosted, remember groups can span multiple members. If identical coordinates exist in two members, returned content may not be the artifact you just published. Verify against **the exact hosted repo/source** in post-publish checks or design unambiguous groups.

### 11.3. Consumer/CD Gates

Higher-assurance controls require CD to re-verify digests/signatures rather than blindly trusting an `approved` flag from CI. For Docker, deploy by OCI digest; for Maven/npm, pin versions and integrity/hashes. Organizations can apply admission policies, deploy-job signature verification, or software supply-chain controllers depending on platform.

**Separation of duties:** CI "authorized to publish" differs from CD "authorized to deploy to production." Separate identities, Nexus permissions, and approval evidence between the two actions.

## 12. Example Maven Pipeline with Pre/Post-Publish Checks

This is a **shell-level pseudo-pipeline** illustrating order; scan/sign commands can be replaced by official organizational tools. Secrets are injected by CI from a secret manager.

### 12.1. Prerequisite Steps

```bash
# Example running in source checkout of release 1.7.3.
mvn -B -s settings-ci.xml clean verify

# Inspect the exact built file.
unzip -t target/orders-api-1.7.3.jar

# Record candidate checksum; store this record outside the workspace.
sha256sum target/orders-api-1.7.3.jar
```

A real gate also needs scans and SBOM via organizational tooling, e.g.:

```text
[quality-gate] test-report: PASS
[quality-gate] artifact-structure: PASS
[quality-gate] secret-scan: PASS
[quality-gate] SBOM generation + schema validation: PASS
[quality-gate] SCA/license policy: PASS
[quality-gate] signature verification: PASS
[quality-gate] release policy: APPROVED
```

This is an **example expected output**, not output from Nexus or a specific tool. Every PASS must come from real checks/tools, with reports stored and linked to the build run/digest.

### 12.2. Publish

In `pom.xml`:

```xml
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <url>https://nexus.example.internal/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-snapshots</id>
    <url>https://nexus.example.internal/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
```

In CI's `settings-ci.xml`, the `nexus-releases` account must have deploy rights; credentials come from secrets. Enable `maven-gpg-plugin` as in Section 5.3 if policy requires signing Maven artifacts.

```bash
mvn -B -s settings-ci.xml deploy
```

If the Maven project and plugin configs are fully bound to the lifecycle, `deploy` runs needed phases in sequence. **Avoid uncontrolled double builds**: in multi-job pipelines, pass the exact immutable build output and evidence from the build job to the publish job, or implement reproducible builds/attestations with digest checks. Never assume a JAR generated in an earlier `verify` run matches an artifact rebuilt in a later `deploy` run.

### 12.3. Readback and Verify

```bash
# Post-publish verification job should use a separate read-only credential.
curl -fSL --output released.jar \
  "https://nexus.example.internal/repository/maven-releases/com/acme/orders/orders-api/1.7.3/orders-api-1.7.3.jar"

# This variable must be supplied by CI from a trusted artifact record.
printf '%s  %s\n' "$EXPECTED_SHA256" "released.jar" | sha256sum -c -
```

If GPG verification is required, download the corresponding `.asc` signature file from hosted using its exact URL and run `gpg --verify <signature> released.jar`. Verify the signer's public key through an independent source. Only then mark `release approved` for CD.

### 12.4. Why Not Rely Solely on HTTP 201?

An upload returning `201`/`204` or a build printing `BUILD SUCCESS` mainly indicates the protocol transaction succeeded; it does not prove:

- Content matches the exact tested build;
- Metadata/POM is accurate;
- Signature/key is trusted by the organization;
- Artifact can be re-downloaded via production endpoints;
- Dependencies, licenses, SBOM, and vulnerability gates passed.

Post-publish verification reduces risks from publish-path bugs, wrong repositories, content rewrites, or cache/permission errors, and supports auditing.

## 13. Information Security and Access Control in the Workflow

Even a workflow with solid checksums/signatures can be compromised if CI holds overly broad permissions or signing keys leak.

| Role | Recommended permissions | Permissions to avoid unless necessary |
| --- | --- | --- |
| **Builder CI** | Read dependencies via Nexus group/proxy; write outputs to build workspace/bucket | Modify release hosted or administer Nexus |
| **Scanner/policy job** | Read artifacts/SBOMs, write scan reports, emit pass/fail | Overwrite release artifacts |
| **Signing job** | Read exact candidate digest, invoke signing service | Export private keys or use Nexus admin account |
| **Publisher CI** | Deploy to one specific hosted repo after approval | Upload to all hosted repos, edit roles/blobs/cleanup |
| **Verifier job** | Read-only from target hosted/group, access public keys/trust policy | Delete/redeploy artifacts |
| **CD consumer** | Read approved artifacts/digests only | Publish/redeploy or auto-approve |
| **Nexus Admin** | Manage repositories/roles/retention via change process | Edit bytes/blobs directly or bypass audits |

**Never place secrets in URL queries, real code samples, debug logs, or public release manifests.** Never create private keys inside build images shared with untrusted jobs. When using cloud signing/KMS or OIDC, validate audience/issuer/subject policies, token lifetimes, and identity permissions.

### Handling Security Exceptions

When a dependency has a CVE that receives temporary approval:

1. Record the exact CVE/component/version and business/technical rationale.
2. Assign an approving owner and an expiration date.
3. Scope the exception as narrowly as possible; never disable the entire scanner.
4. Create a remediation ticket and re-scan when CVE feeds/fixes update.
5. Tie the exception to the exact release manifest and policy version.

**An exception does not make an artifact "clean"**; it only documents a controlled risk acceptance decision.

## 14. Common Errors and Investigation Guide

| Symptom | Potentially faulty layer | First check | Appropriate action |
| --- | --- | --- | --- |
| SHA-256 downloaded from Nexus differs from CI baseline | Altered content, wrong repo/version, rebuild, transfer error | Coordinates, URL, pre-upload digest, re-downloaded file | Halt deploy; never update baseline to match wrong file |
| `sha256sum -c` reports `FAILED` despite HTTP 200 | Byte mismatch | Compare file size, expected baseline, URL, caching/group | Check host & group, original artifact; do not overwrite |
| `gpg: BAD signature` | File/signature mismatch | Was final file signed? POM vs. JAR? Encoding? | Return to signed candidate, investigate mutation |
| `gpg: Good signature` but untrusted key | Missing trust anchor | Fingerprint, signing authorization, revocation/expiry policy | Hold approval until identity verified |
| GPG cannot find public key | Keyring/trust distribution | Key ID/fingerprint, trusted key source | Import from approved channel, verify fingerprint |
| Maven has JAR but lacks `.asc` | GPG plugin missed lifecycle or signatures not deployed | POM execution/config, signing job, hosted browse | Add signing and publish full artifact set |
| npm reports `EINTEGRITY` | Tarball differs from lockfile integrity | Lockfile/resolved URL, registry metadata, repacked artifact | Halt release, verify source, protect lockfiles |
| Docker tag changes digest after publish | Tag overwritten, manifest/index changed | Registry digest, permission policy, multi-arch | Pin digest and audit permissions/redeployments |
| `cosign verify` finds no signature | Registry storage/referrer incompatible, signed wrong digest | Exact digest, cosign version, Nexus support | Test sign/pull/verify in staging |
| SBOM lacks OS packages in image | Scanned only source/Java dependency graph | Actually scan final image, OS layers, runtime | Generate SBOM for appropriate scope |
| Scanner reports new CVE post-release | Vulnerability DB updated | Scan date, policy, artifact digest | Re-scan, open incident/remediation |
| `403 Forbidden` uploading to hosted | Publish credentials/role, redeploy policy, policy gate | CI principal, repo format/version, logs | Grant least privilege to target; never disable security |
| `401 Unauthorized` on readback | Verifier lacks read privilege | URL, token scope, auth realm | Use proper read identity; never grant verifier admin |
| Upload succeeded, unreadable via group | Group missing hosted member, collision order, cache | Browse hosted/group, member order | Fix group design; verify exact hosted repo |
| Built package contains `.env` | Packaging allowlist, missing secret scan | `npm pack --dry-run`, JAR contents, image layers | Halt publish, rotate exposed secrets, build new version |
| Artifact missing at rollback time | Retention too short, snapshot retention, hosted deleted | Release manifest, Nexus task logs, backup | Adjust retention and restore per procedure |
| CI `PASS` yet report mismatches release | Scanned wrong candidate/build run | CI artifact ID, digest in report | Bind all reports to digest and build identity |

### During Investigation, Avoid These Actions

- **Never delete/edit `blobs`, database, or checksum metadata directly** inside Nexus to force files to match.
- **Never use `curl -k` or disable GPG verification** because of errors; those are active safeguards.
- **Never overwrite the same release version** just to fix one file; cut a new version or follow an audited remediation process.
- **Never import an arbitrary public key and automatically mark it trusted.**
- **Never wipe caches across all CI runners** when a single artifact fails; check by coordinates and digest.
- **Never publish sensitive SBOM/scan reports externally** if they reveal restricted internal details; restrict read access appropriately.

## 15. Hands-On Exercise: Verifying a Maven Release to Nexus

### Lab Prerequisites

- Nexus Repository 3 with Maven hosted `maven-releases` and Maven group `maven-public`; one publish account and one separate read account.
- A test Maven project building JAR `com.acme.lab:checksum-demo:1.0.0`, using no production data.
- JDK, Maven, `sha256sum`, `gpg`, and `curl` in the lab environment.
- An approved public key with verified release-team fingerprint, and the private key restricted to an authorized signing environment.
- `nexus.example.internal` URLs are placeholders; replace with real hostnames having valid TLS.

### Part A — Build and Structural Verification

1. Run `mvn -B clean verify` using internal settings and repositories.
2. Inspect the JAR/ZIP using `unzip -t` or `jar tf`.
3. Inspect the built POM: `groupId`, `artifactId`, `version`, dependencies, no accidental `-SNAPSHOT`.
4. Record CI run ID, Git commit, and toolchain; confirm no secrets remain in the package.
5. Compute SHA-256 on the final JAR and save it to a release record outside the test workspace.

### Part B — Signing and Trust Verification

1. Use the lab signing identity to create a detached `.asc` for the JAR.
2. Verify `gpg --verify` against the exact JAR before upload.
3. Cross-check the public key fingerprint against the approved signers list.
4. Intentionally alter one byte of **a copy of the JAR in a test folder** and re-verify; observe BAD signature/checksum mismatch. Never alter the approved baseline copy.
5. Answer: Why must verifiers validate the fingerprint before accepting a `Good signature` result?

### Part C — Content Gates

Design a verification record:

| Gate | Required evidence | Result |
| --- | --- | --- |
| Valid name and version | POM, build metadata | Fill during lab |
| Valid JAR | `unzip -t` and entry inspection | Fill in |
| SHA-256 baseline | Digest from final build | Fill in |
| Signature | Verify + trusted signer fingerprint | Fill in |
| Unit/integration tests | Test report bound to commit/run ID | Fill in |
| SBOM | CycloneDX/SPDX file for artifact | Fill in |
| CVE/license/secret policy | Scanner report or lab-selected method | Fill in |
| Artifact not rewritten | Pre/post-publish checksum comparison | Fill in |

If scanner/SBOM tooling is not yet installed in the lab, mark **NOT CONFIGURED** and explain which tool production gates require; never mark `PASS` without running it.

### Part D — Publish and Readback

1. Publish via Maven `distributionManagement` to `maven-releases` using the lab deploy account.
2. Re-download the JAR using the read account via the hosted URL.
3. Re-download the signature if published via Maven GPG plugin attached to the release.
4. Compare the downloaded file's digest against the **pre-upload** release record.
5. Verify GPG signature and fingerprint; check coordinates/version and test resolving from `maven-public`.
6. If all checks pass, create an `approved` record; otherwise halt and troubleshoot using the error table.

### Part E — Safe Tamper Simulation

Create a local copy with modified bytes or signed by a lab key outside the trust policy; run verification on **the copy**, never overwriting the hosted release. Observe the differences among:

- **Checksum mismatch**: bytes changed.
- **Signature mismatch**: signature does not match bytes.
- **Valid signature but untrusted**: signer is not permitted by policy.
- **Checksum/signature pass but policy fail**: content contains a banned file or lacks an SBOM.

Describe how CI must halt at each gate and where evidence is stored.

## 16. Applied Scenarios

### Scenario 1: Maven Deploy Succeeds, Yet Production Differs from Tested Build

A pipeline tests JAR build A, then the publish job rebuilds JAR build B with the same version. Due to timestamps and build environment differences, A and B have different SHA-256 hashes.

**Remediation:** gates must bind test results to a **specific artifact digest**. Pass immutable outputs from job A to the publish job instead of rebuilding, or implement reproducible builds + verified digest checks. If post-publish digest mismatches the approved baseline, halt release even though both JARs share the same Maven coordinates.

### Scenario 2: Valid GPG Signature, Unauthorized Signer

A contractor signs `payments-sdk.jar` with a private key and attaches the public key. CI runs `gpg --verify`, reporting a valid signature, yet the key fingerprint is absent from the approved release signers list.

**Remediation:** do not approve. Require identity proof and signing authorization verified via an independent channel. A mathematically valid signature does not prove the organization authorized the signer.

### Scenario 3: npm Lockfile Reports `EINTEGRITY` After Publish

The UI team releases `@acme/ui-kit@2.3.0`, then repacks the same version, inadvertently adding a build-timestamp file, and publishes/rewrites in a permissive environment. Consumers installing with old lockfiles hit `EINTEGRITY`.

**Remediation:** verify tarball bytes against the approved release integrity, identify which registry is serving the data, and never regenerate lockfiles to hide a mismatch. Release a new version and enforce immutable releases; clarify which release is authorized for use.

### Scenario 4: Docker Image Signed, Yet CD Deploys by `latest` Tag

CI signs digest A of `orders-api:1.7.3`. Later, tag `latest` moves to unapproved digest B. CD simply pulls `latest`, assuming "the project has a signature" suffices.

**Remediation:** CD must pin and verify the digest **of the exact artifact being deployed**, checking signatures for that digest against signer/identity policies. A signature on A never authorizes B.

### Scenario 5: Valid SBOM Omitting the Base Image

A Java service release includes an SBOM from the Maven dependency tree. The final image builds on a base image whose OS packages contain a critical CVE missing from the SBOM.

**Remediation:** define explicit scan scopes: application artifact and **final container image**, generating SBOMs/scans per scope and binding both to the release digest. A structurally valid SBOM does not guarantee complete coverage of the deployed product.

### Scenario 6: Blob Cleanup Deletes a Release Needed for Rollback

A team sets hosted release retention to just 14 days to save disk space. A 30-day-old production release is purged from Nexus; CD cannot re-download it after discovering a regression.

**Remediation:** release retention must reflect rollback windows, compliance, and real operations—not disk savings alone. Backups/restores and protected release classification must be part of policy, alongside verifying re-downloadability by digest/version.

## 17. Checklist for Secure Artifact Publishing

- [ ] Final artifact clearly identified: Maven coordinates, npm name/version, or OCI digest.
- [ ] Unit/integration/contract tests run and bound to commit, toolchain, and build run.
- [ ] Artifact/JAR/npm tarball/image inspected for structure and file contents; no secrets or banned assets.
- [ ] SHA-256/SHA-512 computed from **final bytes** and saved in a protected independent release record.
- [ ] Signature/attestation present per policy; verification checks both **exact bytes** and **trusted signer/key/identity**.
- [ ] For Maven, required signed artifacts (JAR/POM and extras) have valid signatures; never assume Nexus enforces this automatically.
- [ ] For npm, inspected pack contents, package metadata, lockfile/integrity; verified registry support if provenance is required.
- [ ] For Docker, recorded registry digest, tested cosign/OCI signature compatibility, and pinned deployed references.
- [ ] SBOM and SCA/license/secret/malware scans executed within approved scope and policy version.
- [ ] Any waivers/exceptions record owner, scope, rationale, and expiration.
- [ ] Builder, scanner, signer, publisher, verifier, and CD accounts hold separated least-privilege permissions.
- [ ] Artifacts published to **format-appropriate hosted**, never mistakenly to proxy or group.
- [ ] Re-downloaded from Nexus with a read-only identity and **compared digest/signature** against pre-upload baseline.
- [ ] Auditable evidence exists for release, commit/build, policy version, scans, signer fingerprint, and approval.
- [ ] Release version/digest protected against unauthorized overwrites/redeploys.
- [ ] Retention and backup/restore cover rollback needs; CD consumes approved artifacts only.
- [ ] When any gate fails, pipeline **halts** and preserves evidence; never alters checksums or disables TLS/signatures.
- [ ] Inspection jobs schedule re-scans when CVEs/licenses/policies change.

## 18. References

Always verify against your active Nexus, Maven, npm, Docker/OCI, and signing tool versions:

1. [Sonatype Nexus Repository — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): Maven hosted/proxy/group and publishing.
2. [Sonatype Nexus Repository — Repository Management](https://help.sonatype.com/en/repository-management.html): repositories, permissions, status, and artifact management.
3. [Sonatype Nexus Repository — Security](https://help.sonatype.com/en/security.html): access control, security configuration, and administrative controls.
4. [Apache Maven GPG Plugin](https://maven.apache.org/plugins/maven-gpg-plugin/): creating detached signatures for Maven publications.
5. [GNU Privacy Guard Manual](https://www.gnupg.org/documentation/manuals/gnupg/): generating, verifying, and managing OpenPGP keys.
6. [npm CLI — npm pack](https://docs.npmjs.com/cli/v10/commands/npm-pack) and [npm ci](https://docs.npmjs.com/cli/v10/commands/npm-ci): tarball contents, lockfiles, and integrity.
7. [OCI Image Specification](https://github.com/opencontainers/image-spec): image manifests, digests, and image content.
8. [Sigstore cosign](https://docs.sigstore.dev/cosign/): signing and verifying OCI artifacts/images via key/keyless workflows.
9. [CycloneDX Specification](https://cyclonedx.org/specification/), [SPDX](https://spdx.dev/): SBOM formats.
10. [SLSA](https://slsa.dev/), [in-toto](https://in-toto.io/): provenance and supply-chain attestations.

## 19. Conclusion

Verifying an artifact before release does not end with having a `.sha256` or `.asc` file. **Checksums** verify bytes against a baseline; **signatures** bind data to a trusted signer/identity; **content and policy checks** determine whether the build is authorized to proceed. These controls must all apply to the **exact artifact digest**, paired with test results, SBOMs, scanning, and approval evidence.

In build and release pipelines using Nexus Repository, the operational rule is: **build once, verify, sign, publish to hosted, download again, verify again, then deploy the approved version/digest**. This enables DevOps teams to catch byte drift, publish errors, non-compliant artifacts, and software supply-chain risks before they reach production.
