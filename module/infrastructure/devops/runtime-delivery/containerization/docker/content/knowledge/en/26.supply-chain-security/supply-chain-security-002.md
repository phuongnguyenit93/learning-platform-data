# Distinguishing Trusted Tags, Pinned Digests, and Provenance Evidence

## 1. Three different questions when choosing a Docker image

When deploying an application with Docker, these commands look familiar:

```bash
docker pull alpine:3.20
docker run --rm alpine:3.20 echo hello
```

yet the string `alpine:3.20` by itself does not fully answer three critical questions about **software supply chain security**:

1. **Which image is being selected?** A tag is a human-readable name/label used to look up an image, but a tag can be repointed to different content.
2. **Is the exact selected content pinned?** A digest `sha256:...` identifies a content object in a registry by content hash, providing a stable reference to a manifest or image index.
3. **Who created it and how was it built?** Digital signatures, provenance attestations, build metadata, and verification policies provide **evidence of the publisher, source code, and build process**, when properly issued and verified.

These three questions cannot replace one another. An image with a very popular tag can still have its content swapped. A pinned digest can still identify **an exact malicious image**. An attestation that is generated without verifying its signature, subject, and publisher identity is also insufficient as trustworthy evidence.

```mermaid
flowchart LR
    T["Tag: app:1.4"] -->|"Look up in registry"| M["Manifest / OCI image index"]
    M -->|"Hashed content"| D["Digest: sha256:..."]
    D --> I["Deployed image"]
    B["CI builder + source commit"] --> P["Provenance attestation"]
    S["Identity / signing key"] --> V["Signature or signed attestation"]
    P --> V
    V --> C["Verifier + policy"]
    D --> C
    C -->|"Verify subject, source, and builder"| A["Accept or reject release"]
```

**Lesson objectives:** distinguish tags, digests, and provenance evidence; understand manifests/image indices and multi-platform images; pin images in Dockerfiles/Compose; read `RepoDigests`; practice observing tags changing targets; understand the roles of signatures, SBOMs, SLSA/in-toto provenance, and BuildKit/Buildx; and design verification steps in CI/CD before deployment.

## 2. Image references: repository, tag, and digest

An image reference typically has the form:

```text
registry.example.com/team/payment-api:1.4.2
└────── registry ─────┘└─ repository ─┘ └tag┘
```

If you write only `alpine:3.20`, Docker applies default registry and namespace rules per the CLI/Engine. If no tag is specified, many commands default to `latest`; **`latest` is just a tag name—it does not mean the newest, patched, or safest image**.

### 2.1. A tag is a mutable reference name

A tag such as `1.4.2`, `stable`, `production`, `latest`, `main`, or `release-2026-11` is a **mapping from a name to a manifest/index** in the registry at lookup time.

```text
Time A:
  registry/team/app:stable ─────► manifest A

Time B:
  registry/team/app:stable ─────► manifest B
```

The tag `stable` is written identically, yet the downloaded content can differ. Even a semantic-version-looking tag like `1.4.2` can be updated if the registry/release team allows overwrites. Do not infer that “looks like a release version” means immutable.

**Some registries support tag immutability policies**, preventing tag overwrites within a configured scope. This is a useful governance layer, but it does not change the underlying nature: a tag is a lookup name, not a digital signature or proof of source code. Immutability policies can also vary by repository, permissions, and registry provider.

### 2.2. What does a “trusted” tag mean in governance?

A team may consider a tag trustworthy when:

- The image resides in an **approved registry/repository**, not a lookalike name from an unfamiliar source.
- The publisher has a **controlled release process** and restricted push permissions.
- CI creates tags from reviewed releases/commits, with audit logs.
- The registry enforces appropriate tag immutability/retention.
- The release has passed tests, scans, and provenance verification.

However, those conditions are **operational policies external to the tag string**. They increase confidence; they do not turn a tag into a content identifier or cryptographic proof.

### 2.3. Digests identify content objects

A reference can use a digest:

```text
registry.example.com/team/payment-api@sha256:012345...(64 hex digits)
```

The `sha256:<hex>` digest is the hash result of the object identified in the registry, typically an **image manifest** or **multi-platform image index**. Referencing by digest retrieves the object by content rather than looking up a mutable tag.

In deployment:

```text
app:1.4.2                 → referenced by tag (mutable)
app@sha256:<digest>       → referenced by hashed content
app:1.4.2@sha256:<digest> → adds a human-readable tag; digest determines content
```

In the combined `tag@digest` syntax, the digest is the content identification constraint when pulling by that reference. The tag helps humans recognize the release, but **does not turn the digest into “confirmation that the tag is right”**; release metadata must be checked separately to verify the tag/commit was approved.

### 2.4. A digest is not a signature

A digest is a **content address**. SHA-256 detects if an object differs from the recorded hash and links objects via content hashes. However, a digest **does not state who the author is**:

- A legitimate publisher can build an image that inadvertently contains vulnerabilities.
- An attacker can create a malicious image, compute the exact digest of that image, and give that digest to you.
- A digest reference can fetch the exact desired bytes, yet those bytes themselves might not be approved.

Therefore, never say **“pinning SHA-256 authenticates the publisher”**. Fixed content and trusted origin are two distinct properties.

## 3. OCI manifests, image indices, and easily confused digests

A Docker/OCI image is typically represented by multiple content-hashed objects.

```mermaid
flowchart TB
    R["Repository: api@sha256:INDEX"] --> X["OCI index / Docker manifest list"]
    X --> A["linux/amd64 manifest sha256:A"]
    X --> B["linux/arm64 manifest sha256:B"]
    A --> AC["Config digest sha256:C1"]
    A --> AL["Layer digests"]
    B --> BC["Config digest sha256:C2"]
    B --> BL["Layer digests"]
```

### 3.1. Image manifest digest

A manifest for an image/platform typically references:

- **Image config blob**: configuration metadata, environment, command, labels, and rootfs information.
- **Layer blobs**: packaged/compressed filesystem layers identified by digest.

The manifest digest is computed from the **manifest content**. Two manifests with similar layers but different metadata/media types or serialization can have different digests. Thus, **copying an image across registries and converting manifests** can produce a new digest, even if the application content appears the same.

### 3.2. Image index or manifest list digest

A multi-platform tag can point to an **OCI image index** (or Docker manifest list) containing multiple manifests for platforms such as `linux/amd64` and `linux/arm64`.

When pinning an **index digest**, you lock the **set of descriptors referenced by the index**. Docker Engine/runtime then selects the matching manifest per platform. The same index reference can resolve to **different binary bytes and layers on amd64 vs. arm64**, while both manifests are bound through the fixed index.

If you need assurance that a specific platform's binary was tested, determine:

1. Does the reference pin the index digest or a platform-specific manifest digest?
2. Is the deployment platform `linux/amd64`, `linux/arm64`, or another?
3. How do provenance/signature policies cover the index and its associated manifests?
4. Does CI run tests for each platform that must be supported?

**Do not equate “same index digest” with “every architecture runs byte-identical binaries”.**

### 3.3. Image ID is not always `RepoDigest`

When inspecting a local image:

```bash
docker image inspect alpine:3.20 \
  --format 'ID={{.Id}}'

docker image inspect alpine:3.20 \
  --format 'RepoDigests={{json .RepoDigests}}'
```

`ID`/`.Id` in the Docker image store typically represents the **digest of the image config** for a resolved image, whereas `RepoDigests` are the `repository@sha256:...` references known to local metadata. They are **not the same concept**; do not copy an image ID and assume it is always a manifest/index digest suitable for pinning a registry reference.

`RepoDigests` may be empty or differ from expectations when an image is built locally, loaded from a tar archive, retagged, or depending on the image store/Engine. To find the digest provided by a **remote registry**, inspect via `docker buildx imagetools inspect` if Buildx is available.

## 4. Practice A: a local tag can point to a different image

This mini-lab demonstrates **tag mutability** without pushing or modifying any tag in a registry. It only uses two public images to create a **local** alias with a dedicated name.

Prerequisites:

- Working Docker Engine able to pull `alpine:3.20` and `busybox:1.36` if not already present.
- Choose the local name `supplychain-lab:current` and confirm it is not used by other work.
- Practice on a learning machine/test Engine; do not use names/tags of production workloads.

### 4.1. Read the two source images

```bash
docker context show
docker pull alpine:3.20
docker pull busybox:1.36

docker image inspect alpine:3.20 --format 'Alpine={{.Id}}'
docker image inspect busybox:1.36 --format 'BusyBox={{.Id}}'
```

The two images have different contents and image IDs. Upstream registry tags may be updated later; here we only need two images existing at lab time.

### 4.2. Point the alias to Alpine

```bash
# Run only after confirming supplychain-lab:current is unused.
docker tag alpine:3.20 supplychain-lab:current
docker image inspect supplychain-lab:current \
  --format 'AliasID={{.Id}}'
```

Expected: `AliasID` equals the image ID of `alpine:3.20` in the current image store. `docker tag` **does not rebuild the image**; it assigns another tag reference to an existing image.

### 4.3. Keep the same tag name, change the target image

```bash
docker tag busybox:1.36 supplychain-lab:current
docker image inspect supplychain-lab:current \
  --format 'AliasID={{.Id}}'
```

Now `supplychain-lab:current` points to BusyBox instead of Alpine, even though the reference string has not changed. This is the core idea about **tags**: a name alone does not guarantee the same bytes are selected at different times.

This experiment runs in the **local image tag store**; it does not modify a registry and does not prove whether a specific registry allows overwrites. It accurately simulates the tag-remapping risk that deployers must prevent in pipelines.

### 4.4. Clean up the alias without arbitrarily deleting source images

```bash
docker image inspect supplychain-lab:current --format '{{.Id}}'

# Remove only the lab's alias tag.
docker image rm supplychain-lab:current
```

Removing a tag may leave the underlying image intact if it has other names; do not run `docker image prune -a` or `docker system prune` because those commands have a much broader scope than this exercise.

## 5. Practice B: reading and using a real image digest

Unlike Part A, this part requires **reading the digest from remote registry/image metadata**, not inventing 64 hex digits.

### 5.1. Check local `RepoDigests`

```bash
docker pull alpine:3.20
docker image inspect alpine:3.20 \
  --format '{{json .RepoDigests}}'
```

The result may include a reference formatted like:

```text
["alpine@sha256:<64-hex-characters>"]
```

The string above **illustrates format only**, not a real digest to copy. The actual value must come from the metadata of the image you just pulled on the active Engine.

If you need to read the digest from the remote registry without depending on a local image, you can use:

```bash
docker buildx imagetools inspect alpine:3.20
```

This command requires the Buildx plugin and registry access. For multi-platform images, output typically includes the index digest and platform manifests. Depending on the version, formatting and displayed lines may vary.

### 5.2. Re-pull using the collected digest

After **copying the exact real reference**, e.g., from `RepoDigests` or a registry descriptor:

```bash
# Replace VERIFIED_DIGEST_STRING with the exact 64 hex characters.
# Example is a TEMPLATE, do not run verbatim:
docker pull alpine@sha256:VERIFIED_DIGEST_STRING
docker image inspect \
  alpine@sha256:VERIFIED_DIGEST_STRING \
  --format 'ImageID={{.Id}}'
```

On machines with multiple CPU architectures or multiple image stores, you must understand whether the retrieved digest belongs to the **index or a single-platform manifest**. If an image lacks the corresponding manifest, the runtime may report an unsupported platform or fail to find the desired descriptor.

**Lab limitation:** this only demonstrates how to reference a content digest. It **does not prove** who published Alpine, which source commit was used, whether the build was reviewed, or that the image contains no malware.

## 6. Pinning digests in Dockerfiles, Compose, and run commands

### 6.1. Dockerfile `FROM`

Unpinned:

```dockerfile
FROM python:3.13-alpine
```

Pinned by digest:

```dockerfile
# TEMPLATE: must replace with the real digest of a verified manifest/index.
FROM python:3.13-alpine@sha256:<ACTUAL_64_HEX_DIGEST>

WORKDIR /app
COPY app.py /app/app.py
CMD ["python", "/app/app.py"]
```

When `FROM` uses only a tag, another build may pick up an updated base image. When pinned by digest, the builder requests a fixed content reference. The tag in `tag@digest` helps readers understand the intended version, while **the digest is the content identifier**.

To upgrade a base image, you must **proactively update the digest, re-run tests, vulnerability scans, and verification**; you cannot rely on the registry updating a tag and expect a digest-pinned image to receive patches automatically.

### 6.2. Docker Compose `image`

```yaml
services:
  api:
    image: registry.example.com/team/api@sha256:<ACTUAL_64_HEX_DIGEST>
    restart: unless-stopped
```

This is a template; replace registry/repository/digest with real, approved values. In production, the image digest produced by the build pipeline can be stored in deployment manifests, GitOps repositories, or artifact release metadata.

**`docker compose config` only checks Compose structure and interpolation**; it does not verify signatures/provenance or whether the digest's contents were approved by an authorized publisher. CI/CD must have an independent verification step.

### 6.3. Runtime commands

```bash
# TEMPLATE: replace reference with a real verified digest.
docker run --rm \
  registry.example.com/team/api@sha256:<ACTUAL_64_HEX_DIGEST>
```

A digest reference eliminates a tag changing targets between runs, yet the container can still suffer from runtime vulnerabilities or misconfigured secrets, capabilities, and mount permissions.

### 6.4. Pinning a digest differs from pinning a platform

A Dockerfile or CLI can specify a platform:

```dockerfile
# Illustrative example, not a universal Dockerfile for all builds.
FROM --platform=linux/amd64 registry.example.com/team/api@sha256:<ACTUAL_INDEX_DIGEST>
```

However, hardcoding `FROM --platform=linux/amd64` in a reusable Dockerfile often **breaks multi-platform build capability** and may trigger linter warnings. In multi-architecture release pipelines, it is usually better to select the platform in the **build/deploy command** while recording the index digest and corresponding platform manifests.

When deploying an image digest to a node of a different architecture, check platform availability and compatibility. An index digest does not make an amd64 binary run natively on arm64.

## 7. Tag immutability and digest retention are two separate operational concerns

A registry can configure:

- **Immutable tags:** restricts moving a tag after creation.
- **Retention/garbage collection:** determines how long unreferenced manifests, blobs, and artifacts are kept.
- **Access control:** who has permission to push, tag, delete, or alter registry policy.

Keeping tags immutable helps prevent tag overwrites per policy, yet **it does not mean manifests and signatures/attestations are guaranteed to be retained indefinitely**.

A pinned digest also does not guarantee that the registry will **always serve** that content. If a manifest is deleted or garbage-collected, pulling by digest can fail, even though the digest still identifies the old content. Therefore, production releases also require:

1. **Retention rules** for image manifests, indices, and referenced blobs.
2. Backups/mirrors or registry availability aligned with organizational RTO/RPO.
3. Retaining release metadata and accompanying verification evidence.
4. Revocation and response procedures when a digest is found untrustworthy.

In short, digests provide **content identity**, not **availability**.

## 8. Provenance evidence: knowing “who, from where, built with what”

Suppose a team receives the reference:

```text
registry.example.com/payments/api@sha256:<RECORDED_DIGEST>
```

The digest pins an object in the registry. But how do you know that object was actually produced from the payments application repository, at a reviewed commit, by the organization's release workflow, rather than an image pushed to the repository by an unauthorized actor?

That is the **software provenance** problem—evidence of the **origin and creation process of an artifact**.

### 8.1. What is a provenance attestation?

An *attestation* is a structured statement about an artifact, typically containing:

- **Subject**: which artifact is being described, usually bound to the image/manifest digest.
- **Predicate type**: the kind of statement, such as build provenance in a SLSA-related format.
- **Predicate**: claims about source code, builder, build workflow, inputs, and execution environment.
- **Publisher/builder identity and integrity proof**, if the attestation is signed or linked to an appropriate attested trust chain mechanism.

**Structural** example, not a real attestation file:

```json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "registry.example.com/payments/api",
      "digest": {
        "sha256": "VERIFIED_DIGEST"
      }
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://example.com/build-workflow",
      "externalParameters": {
        "repository": "https://example.com/org/payments-api",
        "revision": "REVIEWED_COMMIT"
      }
    },
    "runDetails": {
      "builder": {
        "id": "https://example.com/trusted-builder"
      }
    }
  }
}
```

The above is only a **simplified educational model** to show `subject`, `predicateType`, and source/builder information; it is not an attestation compliant with all SLSA provenance v1 requirements, nor does it contain a signature for verification. In real attestations, field names, metadata, external parameters, and resolved dependencies must be interpreted according to the **exact schema and build type**.

**Lesson:** an attestation is a **structured claim**. It becomes trustworthy evidence only when the verifier validates integrity, publisher origin, and that the claims satisfy policy.

### 8.2. How `in-toto`, SLSA, and OCI artifacts relate

- **in-toto Statement** provides a common format to attach a statement of type `predicateType` to a `subject`.
- **SLSA build provenance** describes the build process, inputs, and builder according to its schema/rules; the assurance level depends on how the build and evidence were produced, not just the presence of JSON.
- **OCI artifact/attestation distribution** is how metadata is stored/distributed alongside or linked to an image via supported registries and tools.
- **Digital signatures** or equivalent authentication mechanisms bind an artifact/attestation to a trusted identity or key per trust policy.

These concepts are related, yet **not synonymous**. An unsigned provenance JSON file can be swapped out. An attacker's signature on forged provenance can still verify mathematically, yet **fail enterprise trust policy**.

### 8.3. What properties must be verified?

| Verifier question | Evidence to compare | Risk if skipped |
|---|---|---|
| Does the attestation truly bind to the image to run? | Subject name and digest vs. allowed image digest/index/platform manifest | Accepting evidence from a different image |
| Who created and signed it? | Public key or certificate identity, issuer, trust root | Accepting a signature from an unauthorized party |
| Is the source code right? | Repository URI, commit SHA, tag/ref per policy | Building from an unknown fork/branch |
| Is the build workflow right? | Workflow identity, builder ID, build type, parameters | Accepting an artifact built on a personal laptop |
| Are input dependencies controlled? | Materials/resolved dependencies, lockfiles, base image digests | Building with unapproved dependency sources |
| Is the attestation consistent in time/policy? | Timestamp/release event, certificate validity/log evidence when applicable | Using expired or policy-revoked evidence |
| Is the image approved for deployment? | Scans, tests, admission policy, release approval | Artifact has valid origin yet fails quality/security checks |

**Do not check only “signature valid=true”.** The signing identity must be in the organization's allowlist, the subject must equal the expected digest, and claims about repository/commit/builder must match the requested release.

## 9. Where signatures, provenance, SBOM, and vulnerability scans differ

| Mechanism | Primary question | What it directly proves | What it does not guarantee |
|---|---|---|---|
| **Tag** | What name is the release called by? | Alias/reference at lookup time | Immutable content, publishing origin |
| **Digest** | Which exact manifest/index? | Content identity and content-tampering detection | Owner, quality, and safety |
| **Digital signature** | Who/which key signed the claim or artifact? | Integrity and authentication per verified key/identity | Right commit/build origin if signature doesn't prove it |
| **Provenance attestation** | From what source and process was the artifact built? | Claims about source, builder, workflow, materials verified via trust chain | Bug-free code or clean dependencies |
| **SBOM** | What components/dependencies are in the artifact? | Component inventory per scanner scope and generation time | All components listed, zero vulnerabilities |
| **Vulnerability scan** | Are there known CVEs/malware/policy issues? | Findings based on database and scan method at check time | Zero zero-days, no malicious behavior |
| **Runtime controls** | What can the container do while running? | Restricts runtime impact privileges | That the image has a legitimate origin |

### 9.1. A signature is not provenance

If an image is signed with a valid key, the verifier can conclude that the image digest matches the signature under the trusted key. Yet without claims about source commit and builder, it still **does not prove the image was built from reviewed code through the intended process**.

### 9.2. Provenance is not an SBOM

Provenance might state “builder X built from commit Y and base image digest Z.” An SBOM might list “the image contains packages A, B, C.” The two metadata types complement each other:

- Provenance helps trace how the artifact came to be.
- An SBOM helps inventory software and track vulnerabilities/licenses.

A well-formed SBOM not bound to the right image digest could belong to a different build. Verified provenance whose image contains a component with a critical CVE may still need to be blocked from deployment.

### 9.3. Verification vs. policy

**Verification** answers “are the signature, claims, and cryptographic bindings valid?” **Policy evaluation** answers “is this artifact permitted to run in this environment?”

For example, an attestation may be validly signed by experimental CI while production policy only trusts the approved release workflow. Technical verification may succeed, yet **production policy must still reject it**.

## 10. How BuildKit/Buildx can emit provenance and SBOMs

Docker Buildx supports generating build attestations with options appropriate to the Buildx version, builder, and exporter. In a registry-targeted build pipeline, you can configure:

```bash
# TEMPLATE: execute only in a pipeline with registry, credentials,
# and publish permissions authorized by the organization.
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --provenance=mode=max \
  --sbom=true \
  --tag registry.example.com/team/api:1.4.2 \
  --push \
  .
```

Explanation:

1. `--platform` requests building for the specified platforms; it does not by itself ensure tests ran on both architectures.
2. `--provenance=mode=max` requests emitting more detailed provenance than minimal per current BuildKit capabilities.
3. `--sbom=true` requests generating an SBOM attestation if supported by the builder/scanner.
4. `--tag` sets the tag for the published output.
5. `--push` exports the image and relevant metadata to the registry rather than loading only into the local image store.

This is a **conceptual command example**—do not run verbatim because the registry and repository are placeholders. The command requires a builder, a registry supporting metadata/attestations, and appropriate push permissions.

### 10.1. `--provenance` does not mean auto-signed by a trusted identity

**Generating provenance differs from signing and verifying provenance.** The fact that BuildKit can emit an attestation does not automatically prove that:

- The CI builder is an organizationally approved builder.
- The source repository/commit was reviewed.
- The attestation was signed by an identity within the trust policy.
- The registry stored and serves the attestation via a mechanism the verifier supports.

To use provenance as a release gate, you must design an **end-to-end trust chain**, covering builder identity, workflow access controls, signing/publishing mechanisms, discovery, and verifier policy.

### 10.2. `mode=max` can contain sensitive metadata

Detailed provenance can expose build arguments, source/build metadata, or other information depending on the builder/version. **Do not pass secrets via `ARG` or hardcode tokens in a Dockerfile**; use BuildKit secrets/SSH mounts when appropriate and review metadata before publishing.

`mode=min` and `mode=max` balance different detail levels; choose according to organizational policy rather than assuming max mode is always suitable for public images.

### 10.3. Exporters and registries affect attestations

Attestations are typically linked to the output image when using a **registry-compatible exporter** and a registry capable of storing/distributing the corresponding artifacts. A path such as **building locally then `docker save`/`load`** or using an image store without supporting metadata may **fail to preserve attestations fully**.

After building/pushing, the pipeline should actually verify:

- What is the image digest from the registry?
- Were the attestation/SBOM published and retrievable?
- Which manifest/index does the attestation's subject point to?
- Were the signature or certificate identity properly verified?
- Does the tool production uses locate/understand that metadata?

Do not use “Build successful” output as proof that supply-chain verification steps completed.

### 10.4. Reading descriptors from the registry

```bash
# TEMPLATE: use a real repository/tag after publishing.
docker buildx imagetools inspect registry.example.com/team/api:1.4.2
```

Output may list the index, platform manifests, and metadata depending on the builder/registry. To inspect the manifest/index JSON, the tool supports `--raw`; however, **not all attestations are represented in the exact same way across all registries**. Use an appropriate verifier/OCI artifact discovery mechanism to link metadata to the subject.

In particular, some multi-platform build attestations may be represented via descriptors with an unspecified platform (`unknown/unknown`) to carry metadata; they are **not a new container binary to deploy**. Understand descriptor types before concluding an index is malformed.

## 11. Example of an auditable release workflow

Suppose an organization is preparing to release `payment-api` version `1.4.2`. A workflow might look like:

```mermaid
flowchart TD
    A["Reviewed commit/release"] --> B["Approved CI workflow"]
    B --> C["Build image on trusted builder"]
    C --> D["Push image, SBOM, and provenance"]
    D --> E["Record registry digest"]
    E --> F["Verify signature/attestation identity"]
    F --> G{"Subject, source, builder, policy valid?"}
    G -->|"No"| H["Reject / quarantine release"]
    G -->|"Yes"| I["Scan, tests, approval"]
    I --> J{"Passes quality/security gate?"}
    J -->|"No"| H
    J -->|"Yes"| K["Deploy repo@sha256:digest"]
    K --> L["Log audit: digest + provenance + policy"]
```

### 11.1. Step 1 — Lock source code

Release metadata should record:

- Official repository/organization URL.
- Full commit SHA of the built code.
- Release tag/ref or approved pull request.
- Lockfiles, base image policy, and dependency sources.
- Permitted CI workflow and builder identity.

Do not allow an unauthorized party to alter the build pipeline, source repository, or signing identity while still being trusted by the release gate.

### 11.2. Step 2 — Build/push and lock the digest

CI builds once for the designated platforms and exports the image and attestations to a managed registry. After publishing, CI reads the digest **from the registry**, determines whether it is an index or per-platform manifest, and stores it in release metadata.

Do not lock the digest by taking `.Id` of a local image and assuming it is the OCI manifest digest. Do not rely on a tag for deployment once the tag could potentially move.

### 11.3. Step 3 — Verify identity and subject

The verifier checks:

- Cryptographic signature/certificate chain against the trust root.
- Publisher or workflow identity matches the allowlist.
- Subject digest equals the digest to be deployed.
- Source repo and commit in provenance match the release.
- Builder/workflow/mode meets organizational policy.
- Evidence remains valid and is not rejected by revocation/incident response policies when applicable.

**Skipping even one step can break the link.** For example, a signature binds digest A while Compose deploys digest B because the tag was looked up again.

### 11.4. Step 4 — Deploy an immutable reference

Deployment manifests should take the form:

```yaml
services:
  payment-api:
    image: registry.example.com/payments/api@sha256:<VERIFIED_INDEX_DIGEST>
    restart: unless-stopped
```

The template cannot run verbatim; replace with a real digest. If multi-platform, record platform tests/policies and the manifests referenced by the index. When pulling/running, the runtime should be configured **not to silently fall back to an unpinned tag** if the digest does not exist.

### 11.5. Step 5 — Store evidence and respond to incidents

The release record should contain:

| Field | Example/purpose |
|---|---|
| Source commit | Pinpoints exact source code |
| OCI digest and platform | Pinpoints actual image |
| Signature verification result | Tracks identity and key/cert policy used |
| Provenance verification result | Tracks builder, source, and subject |
| SBOM digest/location | Investigates components when new CVEs arise |
| Scan/test results and timestamp | Identifies when the image was approved |
| Release approval | Tracks who or which gate accepted it |
| Deployed digest per environment | Compares staging against production |

If a compromise or new CVE is discovered, you can locate which environments are running **that exact digest** and identify artifacts sharing the same build origin. This traceability is far more valuable than merely remembering “we deployed the stable tag.”

## 12. Verifying signatures and provenance: do not trust output without policy

Systems may use image and attestation signing/verification tools such as **Sigstore Cosign**, admission policies, and dedicated CI/CD systems. Exact syntax depends on tool/version, key-based vs. keyless OIDC, and how the registry stores artifacts.

### 12.1. Illustrating public-key signature verification

```bash
# ILLUSTRATIVE TEMPLATE: requires cosign installed and a public key file
# issued and fingerprint-verified over a trusted channel.
cosign verify \
  --key /trusted/keys/publisher.pub \
  registry.example.com/payments/api@sha256:<VERIFIED_DIGEST>
```

This command cannot run without a real key/digest. Meaning:

- The public key must be **pinned and distributed over a trusted channel**.
- The registry reference must bind to the approved digest.
- A valid signature only shows the artifact was signed with the corresponding private key; it **does not automatically verify source repository/commit** without provenance/policy.

If the private key is stolen, signatures can still verify mathematically; organizations need key management, rotation, revocation, and incident response.

### 12.2. Illustrating keyless/certificate identity policy

In the keyless model, the verifier can check workflow identity and certificate OIDC issuer permitted by policy. On supported Cosign versions, the command idea is:

```bash
# TEMPLATE; identity/issuer must match your exact release workflow.
cosign verify \
  --certificate-identity \
  "https://github.com/ORG/REPO/.github/workflows/release.yml@refs/tags/v1.4.2" \
  --certificate-oidc-issuer \
  "https://token.actions.githubusercontent.com" \
  registry.example.com/payments/api@sha256:<VERIFIED_DIGEST>
```

**Do not use a broad wildcard for certificate identity** like “any GitHub workflow” if production only allows a single repository/release workflow. Check the CA policy, OIDC issuer, identity syntax, and transparency/log evidence per the actual signing model deployed.

### 12.3. Verifying attestations requires additional predicate checks

For provenance, running a command that prints “signature valid” is not enough. You need to:

1. Discover attestations attached to the expected **subject digest**.
2. Verify the signature/identity of the attestation against the trust root.
3. Parse the in-toto Statement and `predicateType` matching the expected SLSA schema/statement type.
4. Compare `subject.digest`, source commit, repository, builder/workflow, and dependency claims against release policy.
5. Reject if fields are missing, mismatched, unverifiable, or fail security gates.

`cosign verify-attestation` flags, predicate types, and JSON output formats can vary across versions/OCI metadata storage mechanisms, so do not replace testing with copying an untested CLI snippet into production. Configure a tested verifier with structured output and fail-closed behavior for production.

### 12.4. Docker CLI does not automatically enforce trust policy

`docker pull registry/image@sha256:...` verifies and downloads via registry/content-addressing mechanisms, yet **Docker Engine does not by default enforce full policies on source commits, signatures, SLSA provenance, and SBOMs**. Those steps must be integrated into CI/CD, admission controllers, or an appropriate deployment system.

A pipeline doing:

```text
docker pull ...@sha256:...
docker compose up -d
```

only pins and runs an image. **Do not describe this as “provenance verified”** if there is actually no verifier checking identities and attestations.

## 13. Risk scenarios to distinguish

### 13.1. Tag overwritten after the team finished testing

Suppose CI tests `registry/team/api:stable` at time A. Afterward, a user with push access repoints `stable` to a different image at time B. Production runs:

```bash
docker compose pull
docker compose up -d
```

If the Compose file uses only the `stable` tag, the environment may pull **different content from what CI tested**. Remedy: lock the tested image digest, verify provenance evidence, and deploy that exact digest.

### 13.2. Fixed digest contains newly disclosed vulnerabilities

A release pinned to `@sha256:...` may have a dependency with a CVE discovered weeks after deployment. The digest does not change because **the old image is still the old image**.

Therefore, you must:

- Track CVEs by **SBOM/digest** of deployed images.
- Assess exploitability, attack surface, and mitigations.
- Build a **new image**, verify it, and release a **new digest** when an update is needed.
- Roll out and roll back using release metadata; never let a floating tag silently alter production.

Digest pinning increases reproducibility, but it must be paired with an **active security update cycle**.

### 13.3. Image has a valid signature from an unapproved builder

Suppose an image is signed using a dev environment key. The signature verifies successfully, yet production policy only allows the official release CI builder/workflow and source repository.

Correct outcome: **reject deployment**, even though the signature is valid. A signature confirms what a key/identity actually signed; it does not grant production release authorization.

### 13.4. Provenance has subject A while runtime deploys B

An attestation records `subject.digest=A`, while the Compose manifest uses `B`. Just because two images share tag `1.4.2` does not mean A and B are equivalent.

Correct outcome: **reject** and investigate why the digest changed. Do not “fix” it by skipping the subject check or allowing a short digest prefix.

### 13.5. Two different architectures under one index

An OCI image index pinned by digest can contain multiple manifests. CI ran thorough tests on amd64 but has not tested arm64; production has arm64 nodes.

The index digest remains fixed, yet **test coverage does not cover the deployed platform**. Policy should define allowed platforms, verified manifests, and corresponding test evidence.

### 13.6. Compromised builder or altered workflow

Provenance produced by a compromised builder can contain false claims or be built from injected dependencies. A signer/attestor is only useful if the source of claims is trustworthy.

Important control layers:

- Protect repositories and branches/tags; review workflow changes.
- Restrict CI runner permissions and registry credentials.
- Use isolated/ephemeral build environments when architecture allows.
- Lock dependencies, pin base images by digest, and control network egress/caches.
- Use policy-approved builder identities/trust roots.
- Monitor abnormal release events and manage revocation/incident response.

**Provenance has value when the evidence-generation process is protected**, not merely because a clean-looking JSON file exists.

### 13.7. Registry no longer retains digest or attached metadata

An artifact with the right digest fails to pull because the registry deleted the manifest, revoked permissions, changed policy, or suffered an outage. Or the image remains, yet attestations were lost or omitted during mirroring to another registry.

Measures: retention/mirroring for **both images and required verification metadata**, restore testing, managing artifact dependencies, and controlled fail-closed/fallback decisions. **Do not automatically fall back to an unverified tag** just to get the system to start.

## 14. Diagnostic workflow when images or evidence mismatch

| Symptom | Possible cause | What to check |
|---|---|---|
| Two machines run the same tag with different image IDs | Tag moved, different platform, different pull/cached state | Check manifest/index digest, platform, and registry at each point in time |
| CI tests pass yet production runs different code | Deployed via mutable tag after testing | Bind build/test/release to a single digest |
| `docker image inspect .Id` differs from registry digest | Image ID/config digest differs from manifest/index digest | Check `RepoDigests` and `imagetools inspect` |
| `RepoDigests` is empty | Image built/loaded/retagged locally or store lacks registry metadata | Check digest on the remote registry after pushing |
| Pulling by digest reports `manifest unknown` | Digest absent in queried repository/registry, retention/deleted, or typo | Check repository, digest, permissions, and registry |
| Pulling digest on arm64 fails | Pinned amd64 per-platform manifest, or index lacks arm64 | Check index/platform manifests |
| Tag immutable yet image still untrustworthy | Immutability only blocks tag overwrites, doesn't verify publisher/build | Check signature, provenance, and release policy |
| Signature verification fails | Wrong subject, signing key/cert, registry ref, format, or policy | Check exact digest, key fingerprint, signer identity |
| Signature valid yet policy still rejects | Signer not trusted by production | Compare identity allowlist and release workflow |
| Provenance found yet source commit differs | Attestation belongs to another build or unapproved source | Check subject/repository/commit and CI job |
| Provenance exists yet unsigned | Only a claim; creator identity unproven | Implement signed attestations and trust chain |
| `buildx imagetools inspect` shows `unknown/unknown` | Metadata/attestation descriptors attached to the index | Classify descriptors; do not treat them as an application platform |
| SBOM missing after `docker load` | Export path/store does not preserve attestation metadata | Check exporter/registry artifact support |
| Scan finds no CVEs yet app still vulnerable | Scanner has detection scope and timing limits | Test/runtime hardening, continuously update vuln database |
| Buildx provenance too detailed, leaks metadata | `mode=max` contains info unsuitable for public exposure | Review build args, secrets, policy, and appropriate mode |
| Digest unchanged yet rollout fails | Runtime config, secrets, platform, dependencies, or storage differ | Check Compose config, env, mounts, host, and logs |
| Registry mirror changes digest after copy | Manifest/media type/serialization converted | Compare artifact after copy; re-verify digest and attestations |
| Image pushed yet attestation not found | Builder/exporter/registry unsupported or metadata unpublished | Check build output, registry capabilities, and discovery tools |
| Rollback using old tag produces new bytes | Old tag may have been repointed to a different build | Roll back using recorded and verified digest |

### 14.1. Inspection commands in the right scope

```bash
# Identify the active Docker Engine.
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}}'

# If a specific image has been pulled:
docker image inspect alpine:3.20 \
  --format 'Id={{.Id}} RepoDigests={{json .RepoDigests}}'

# If Buildx and registry connectivity are available:
docker buildx imagetools inspect alpine:3.20

# When using a real Compose file declaring images:
docker compose config
docker compose images
docker compose ps -a
```

Do not compare `docker compose config` from one directory with images from another project. When running Compose with `-f`/`-p` or a different Docker context, use the same parameters to avoid misdiagnosis.

### 14.2. Diagnose by layer instead of guessing from tags

```mermaid
flowchart TD
    A["Release image suspected wrong"] --> B{"Right registry/repository and context?"}
    B -->|"No"| C["Fix endpoint / access / project"]
    B -->|"Yes"| D{"Actual digest identified?"}
    D -->|"No"| E["Inspect manifest/index and RepoDigests"]
    D -->|"Yes"| F{"Signature + attestation subject match?"}
    F -->|"No"| G["Reject, investigate provenance"]
    F -->|"Yes"| H{"Signer, source, builder meet policy?"}
    H -->|"No"| G
    H -->|"Yes"| I{"Scan/test/platform/policy pass?"}
    I -->|"No"| J["Block release and fix source"]
    I -->|"Yes"| K["Deploy digest, record evidence"]
```

## 15. A minimal testable release policy

An organization can define a **production policy** by criteria:

| Condition | Example rule | Action on failure |
|---|---|---|
| Registry/repository | Only images from internal registry and approved namespaces | Reject |
| Deployment reference | Require `repository@sha256:digest` | Reject tag-only |
| Platform | Only tested platforms | Reject unsupported platform |
| Signature identity | Key/certificate identity on allowlist | Reject |
| Provenance subject | Digest matches image to deploy | Reject |
| Source repository | Official URL and reviewed commit | Reject |
| Trusted builder | Builder/workflow recognized by CI policy | Reject |
| Dependency controls | Base image/dependency policy satisfied | Reject or controlled review |
| SBOM/vuln scan | Inventory and scan per policy, clear risk thresholds | Reject or time-bound exception |
| Evidence retention | Retain digest, results, and provenance for audit | Hold deployment until required evidence exists |

**Not every team needs the exact same policy**, yet you must clearly specify which criteria are mandatory, which permit exceptions, and who has authority to approve exceptions.

### 15.1. Do not replace fail-closed with unverified fallback

An anti-pattern:

```text
Provenance verification fails
    ↓
“Try pulling :latest to make it easy”
    ↓
Deploy unverified image
```

If a registry/provenance verifier temporarily fails, a sensible option may be to **pause the rollout**, use a previously verified digest if policy allows, and log an incident record. Never relax policy by default just to turn a pipeline green.

### 15.2. Rollbacks must also be pinned and verified

A safe rollback relies on:

- A digest previously deployed/verified and still pullable.
- Manifest/attestations bound to that exact digest.
- Compatibility with current database schema and runtime config.
- Current security check results: an older version may have newly discovered CVEs or have been revoked.

**“Older version” does not mean “still safe”.** Rollback must be a controlled release, not manually changing the `stable` tag and bypassing gates.

### 15.3. Separation of duties to reduce supply-chain tampering

Never grant a single account permission to:

1. Modify code and alter CI release workflows without review.
2. Push to production repositories and overwrite tags.
3. Sign every image with the production identity.
4. Approve policy exceptions and deploy directly to production.

Separating duties, protecting signing identities, and restricting CI runner credentials reduce risk when an account is compromised. Registry administrative permissions and attestation read/write permissions must also be included in the threat model.

## 16. Checklist before admitting an image to production

1. Record the **full registry/repository**, never trusting lookalike image names.
2. Treat tags as **mutable aliases** unless registry policy proves otherwise.
3. Obtain the **digest from the registry** after build/push; do not confuse local image ID with manifest/index digest.
4. Determine whether the digest belongs to an OCI image index or a single-platform manifest.
5. If multi-platform, verify the platform list, test coverage, and referenced manifests.
6. Record release metadata: commit SHA, workflow, builder, output digest, and timestamp.
7. Verify **signature identity** against the appropriate trust root/allowlist.
8. Locate and verify the provenance attestation; do not trust an unverified JSON file.
9. Compare the **subject digest** in provenance against the image digest to be deployed.
10. Compare source repository/commit and builder against release policy.
11. Evaluate SBOM, dependencies, vulnerability scan, and license/policy at the current time.
12. Protect CI/CD credentials, signing keys or keyless identities, build caches, and registry permissions.
13. Ensure attestations and images have appropriate **retention/discovery** for operations and auditing.
14. Use `FROM ...@sha256:...` to pin base images in builds when required by policy.
15. Use `image: repo@sha256:digest` in Compose/deployment manifests instead of tag-only references.
16. After deployment, record the **actually running digest** and platform per environment.
17. Have a process to update digests when base images/CVEs change; do not “freeze” and forget.
18. Prepare rollbacks by approved digest, checking data compatibility.
19. Define behavior on verification failure: reject, alert, approved exception—no fallback to `latest`.
20. Maintain runtime hardening: non-root, capabilities, secret isolation, network, resources, and monitoring.

## 17. Self-check questions

1. In what key way does the `stable` tag differ from a digest?
2. Why might a version-like tag such as `1.4.2` still not be immutable?
3. Does registry tag immutability replace digital signatures and provenance?
4. Does pinning `@sha256:...` prove the image was built by the right CI?
5. Is the digest of a malicious image valid under SHA-256?
6. How does `docker image inspect .Id` differ from `RepoDigests`?
7. Why might `RepoDigests` be empty for a locally built image?
8. When pinning a multi-platform image index digest, do all architectures share the exact same binary bytes?
9. Why should CI test each platform even when pinning the same index digest?
10. How does `app:1.4.2@sha256:DIGEST` differ from `app:1.4.2` in content selection mechanics?
11. Why might an old digest fail to pull even though its hash is still “correct”?
12. What is `subject` in an in-toto attestation used for?
13. Which claims in provenance must be checked before using it in a release gate?
14. Why must a valid signature from an untrusted signer still be rejected?
15. How do signatures, provenance, SBOMs, and vulnerability scans answer different questions?
16. Does `docker buildx build --provenance=mode=max` automatically sign the attestation with a production-trusted identity?
17. Why should `mode=max` output be reviewed for disclosed information before making it public?
18. Why might provenance metadata be missing after a `docker save`/`load` flow?
19. Does `docker compose config` automatically verify image signatures?
20. If an attestation subject is digest A while Compose deploys digest B, how must it be handled?
21. Does a digest-pinned image automatically receive CVE patches when the registry tag updates?
22. Why should rollbacks use a recorded digest and re-evaluate risk rather than an `old-stable` tag?
23. If the registry has the image yet lacks a policy-required attestation, should verification be skipped to deploy?
24. Why does an external OCI image digest not replace functional testing, runtime configuration, and secret handling?
25. What evidence must be retained to investigate months later if an image is found compromised?

### Answer hints

- **Questions 1–5:** Tags are names whose mappings can change; digests fix content yet do not prove authorship. A malware image's digest is still a valid digest.
- **Questions 6–11:** Image ID/config digest differs from manifest/index digest; multi-platform uses separate manifests; registry retention and availability differ from content identity.
- **Questions 12–15:** Attestations attach claims to a subject; you must verify identity, source, builder, and predicate. Signatures/SBOMs/scans are complementary evidence, not interchangeable.
- **Questions 16–19:** Buildx can generate metadata without completing signing/trust policy; detailed provenance can expose metadata; Compose config is not a verifier.
- **Questions 20–25:** Reject on subject mismatch; digest pinning requires a security update workflow. Rollbacks, missing attestations, and audit evidence must follow policy rather than bypassing gates.

**Conclusion:** **Tags** help humans and tools refer to a release by name yet can change targets; **digests** bind manifest/index content by hash yet do not prove origin; **provenance evidence** carries security meaning only when bound to the right subject digest and verified for identity, source commit, builder, and trust policy. By combining digest pinning with signature/provenance verification, SBOMs, scanning, build controls, and runtime hardening, a Docker pipeline progresses from “pulling an image that looks properly named” to **releasing the exact verified artifact with incident traceability**.
