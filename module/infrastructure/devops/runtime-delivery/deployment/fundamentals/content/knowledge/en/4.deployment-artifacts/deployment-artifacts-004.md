# Versioning, Hashing, and Accurately Identifying the Deployed Package

When an application fails after a release, the first question is usually: which exact package is the system running? A version name like **2.4.1** helps humans recognize a release, but it does not necessarily uniquely identify the running content. A tag in a registry can be updated to point to another image; two files with the same name can also contain different bytes. To trace and verify accurately, the deployment process needs to combine artifact versions, hashes, and metadata.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, an artifact is the packaged output from a build process delivered into the target environment. An artifact can be a JAR file, frontend bundle, archive, package, or container image. Operators need to know which source code change produced the artifact, what its exact content is, which verification steps it passed, and which version is currently executing.

## 1. Why a Version Name Alone Is Not Enough

A version is a label meaningful to humans. It helps the development team distinguish releases, communicate changes, and determine upgrade order. However, version names are typically set by team convention or release management tools. If the artifact repository permits overwriting, the same name can point to different content at two different times.

For example, a pipeline builds image **checkout:2.4.1** and pushes it to a container registry. A week later, someone rebuilds and pushes a new image with the same **2.4.1** tag. A server that pulled the earlier image and a new server that pulled the later image can run different content even though both configurations specify the exact same tag.

Therefore, distinguish three questions:

| Question | Commonly used information | Meaning |
|---|---|---|
| Which release is this? | Version, release name | Human-readable label for communication and change management |
| What is the exact content? | Hash or digest | Fingerprint computed from the concrete content |
| Where did this content come from? | Commit, build ID, provenance, signature | Evidence of artifact origin and creation process |

Do not use one field to answer all three questions. A commit ID indicates the state of source code; it does not prove an artifact was built from that commit. A version categorizes a release; it does not prove the package's byte content. A hash identifies content; it does not prove who built it or whether the content is safe.

## 2. Versioning Artifacts

A common versioning convention is Semantic Versioning (SemVer), formatted as **MAJOR.MINOR.PATCH**, for example **2.4.1**:

- **MAJOR** increments for changes incompatible with older contracts or APIs.
- **MINOR** increments when adding functionality in a backward-compatible manner.
- **PATCH** increments for backward-compatible bug fixes.

SemVer is a useful convention when products have clear compatibility contracts. Not every artifact must use SemVer; some systems use build numbers, release dates, or internal rules. What matters is that the convention is consistent, documented, and never assigns the same version identifier to two different contents.

Versions may include pre-release or build metadata segments, such as **2.4.1-rc.2** or **2.4.1+build.583**. The pre-release segment typically denotes a version that is not yet final and stable. Build metadata helps trace the build run, though in SemVer it does not affect version comparison precedence. If the system needs to distinguish every built artifact, store an additional build ID or digest.

Practical versioning rules:

1. Assign versions according to an agreed-upon release policy.
2. Never reuse an already-released version for different content.
3. Attach commit and build ID information in metadata for traceability.
4. Separate application versions from data schema versions or API versions if they have independent lifecycles.
5. Clearly document rules for pre-releases, hotfixes, and internal builds.

A version is a label managed by the release process. It only retains value when build, publish, and deploy steps all adhere to that convention.

## 3. What Are Hashes and Digests?

A cryptographic hash function takes input data of arbitrary length and produces a fixed-length output string. With SHA-256, the output is 256 bits, typically displayed as 64 hexadecimal characters. Identical input content produces identical output; changing a single byte typically alters the output drastically.

Example format of a SHA-256 hash:

~~~text
9f86d081884c7d659a2feaa0c55ad015
a3bf4f1b2b0b822cd15d6c15b0f00a08
~~~

The string above only illustrates the display format and does not represent an artifact of any specific product.

Hashes are commonly used to:

- Verify whether a downloaded file matches the published content.
- Uniquely identify an artifact in a repository.
- Detect content tampering during storage or transmission.
- Link release records to the exact deployed package.

For archives or packages, checksums are computed over the file's bytes. Repackaging the exact same inner files while changing timestamps, entry ordering, or metadata can produce a different archive checksum. This does not necessarily mean the application's logical content changed; it shows the two archive files are not byte-for-byte identical.

In the container ecosystem, a digest is typically the hash of a manifest or image index under the OCI specification. For example, a reference looks like:

~~~text
registry.example.com/checkout@sha256:<digest>
~~~

The **<digest>** placeholder is replaced with the actual value provided by the registry. When deploying via a digest reference, the system requests the exact content identified by that digest rather than asking the registry to resolve a mutable tag.

## 4. Computing and Verifying File Checksums

On Linux, **sha256sum** can be used to compute SHA-256:

~~~bash
sha256sum checkout-2.4.1.jar
~~~

On Windows PowerShell, you can use:

~~~powershell
Get-FileHash .\checkout-2.4.1.jar -Algorithm SHA256
~~~

Suppose an artifact provider publishes checksums through a trusted channel. The deployer computes the checksum of the downloaded file and compares the two values. If they differ, do not introduce the file into the target environment; re-download or investigate the cause.

Two conditions make this check meaningful:

1. The algorithm must match at both generation and verification points, e.g., both using SHA-256.
2. The expected value must come from a trusted and protected source. If an attacker can replace both the artifact and the checksum file at an unprotected location, comparison will still match the forged content.

MD5 and SHA-1 were once widely used to detect transmission errors, but are no longer suitable for anti-tampering purposes due to collision weaknesses. For modern release processes, choose a currently recommended cryptographic hash algorithm, such as SHA-256 or stronger per organizational policy.

## 5. Container Image Tags and Digests

Container registries generally allow referencing images by repository name and tag:

~~~text
registry.example.com/checkout:2.4.1
~~~

Tags are readable and convenient for users and pipelines. However, tags are typically mutable references. If the registry permits tag overwriting, two pulls with the same name can receive two different contents.

A digest reference takes the form:

~~~text
registry.example.com/checkout@sha256:<digest>
~~~

Digests identify specific manifest content. A workflow can use a tag to locate a release, retrieve the digest returned by the registry, and write that digest into the deployment manifest. Example:

~~~yaml
containers:
  - name: checkout
    image: registry.example.com/checkout@sha256:REPLACE_WITH_VERIFIED_DIGEST
~~~

The value **REPLACE_WITH_VERIFIED_DIGEST** is a placeholder for the actual digest verified by the pipeline. This is an illustrative configuration example; actual declaration syntax depends on the deployment platform.

A multi-architecture image can be represented by an image index pointing to manifests for individual platforms such as **linux/amd64** or **linux/arm64**. The index digest identifies the multi-architecture reference set; the runtime selects the sub-manifest matching the host platform. When detailed investigation is needed, store both the deployed reference digest and the platform or actual manifest used by the runtime.

Do not assume tags and digests are interchangeable notations. A tag is a convenient reference name; a digest is a content identifier. A production workflow must know the exact digest deployed, even if operational dashboards still display friendly tags.

## 6. Hashes Do Not Replace Digital Signatures and Origin Verification

A hash answers the question: "Does this content match the content used to compute this hash?". It does not answer: "Who created this content?" or "Was this content built by a trusted pipeline?".

If an unauthorized party replaces an artifact and simultaneously updates the hash stored alongside it, both values can still match. Thus, release systems must protect checksum publication sources and add origin authentication mechanisms when risk levels require them.

**Digital signatures** bind a signing key to content or a digest. The recipient verifies the signature using a trusted public key. If content is altered after signing, verification fails. Key management processes must restrict signing permissions, protect private keys, monitor key rotation or revocation, and govern verification privileges.

**Provenance** records where and how an artifact was built, such as:

- Source repository and commit.
- Workflow or pipeline that ran the build.
- Build ID, timestamp, and identity of the build workload.
- Compiler, dependency, and packaging tool versions.
- Output artifact along with its corresponding digest.

Provenance can be signed so the deployment side can verify origin against trust policies. This helps detect artifacts that did not originate from authorized pipelines or approved source code.

**SBOM (Software Bill of Materials)** lists software components inside an artifact, such as libraries, versions, and package identifiers. SBOMs support impact assessment when a dependency suffers a vulnerability. An SBOM should be linked to the exact artifact digest; if the artifact changes, an old SBOM may no longer accurately describe internal components.

These mechanisms solve different problems:

| Mechanism | What is verified or described |
|---|---|
| Version | Release label by convention |
| Hash/digest | Byte-level or hashed-object content identity |
| Digital signature | Integrity and signing key identity under a trust model |
| Provenance | Origin and creation process of the artifact |
| SBOM | List of software components inside the artifact |

Combining these mechanisms makes the release process traceable and auditable. No mechanism automatically guarantees software is bug-free or vulnerability-free; they provide evidence to enforce appropriate control policies.

## 7. Linking Artifacts to Source Code and Build Runs

An artifact needs a clear link to the source code that produced it. Pipelines can store commit SHA, repository, build ID, and digest in metadata or a release manifest. When an incident occurs, the team can trace from the running version to the digest, from the digest to the build, and from the build to the commit and test results.

Example illustrative release record:

~~~yaml
application: checkout
version: 2.4.1
source:
  repository: company/checkout
  commit: 8a31f4c
build:
  id: build-583
  workflow: release-production
artifact:
  reference: registry.example.com/checkout
  digest: sha256:REPLACE_WITH_VERIFIED_DIGEST
  platform: linux/amd64
~~~

The values in the example are illustrative data. In production systems, commits should be stored in full following source control format; digests must be obtained directly from verified publish results. Never fabricate a digest or infer a digest from a tag name.

Some systems store the release manifest as a separate artifact. This manifest can record multiple components participating in a release, such as API image, worker image, frontend bundle, and migrations. Each component needs its own identifier to avoid confusion between the overall product version and individual artifact versions.

If a release spans multiple services, recording a single shared version may be insufficient. Service A might run a new image while Service B still runs an old image. The release record must reflect the exact combination of artifacts deployed to a specific environment at a specific point in time.

## 8. Workflow from Build to Digest-Based Deployment

An artifact identity control workflow can be structured into the following steps:

1. **Select source:** pipeline checks out an approved commit and stores the commit SHA.
2. **Build:** create the artifact in a managed build environment; store build ID and tool versions.
3. **Verify:** run tests, dependency checks, and security scans per policy.
4. **Publish:** push artifact to registry and capture the digest returned by the registry.
5. **Validate:** compute or check checksums, verify signatures and provenance if required by process.
6. **Record:** create a release manifest linking version, commit, build ID, digest, and check results.
7. **Deploy:** configure target environment to reference the artifact by its verified digest.
8. **Readback:** query runtime or orchestration platform status to confirm the actual running digest matches the expected digest.
9. **Monitor:** save health check, smoke test, and post-release metric results bound to that release.

A crucial step is post-deployment readback. A pipeline might submit a deploy request successfully while workloads continue running an old version due to incomplete rollouts, caching, image pull errors, or unapplied configuration. Status must be read back from the target environment to confirm the actual result.

The workflow should also control registry write access. Only release pipelines should be permitted to push artifacts to production repositories; release tags should be protected against overwriting where supported by the platform. Permission or policy changes on registries must be logged and reviewed.

## 9. Reproducible Builds and Differences Across Builds

Two builds from the same commit do not necessarily produce identical checksums. Outcomes can differ because:

- Dependencies are pulled using floating versions or repositories changed.
- Compiler, runtime, or packaging tool versions differ.
- Timestamps, file ordering, or environment metadata are embedded in the artifact.
- Build scripts depend on environment variables or external resources.
- A build step downloads unpinned content.

**Reproducible build** is the capability to recreate identical output given identical inputs and a defined build environment. To move toward this goal, teams can lock dependencies, pin toolchain versions, control download sources, normalize timestamps, and minimize reliance on build machine state.

Reproducible builds are valuable for auditing and investigation. However, once a workflow has already built, tested, and signed a specific artifact, redeploying that exact artifact is usually simpler than building fresh in each environment. This preserves the link between the tested artifact and the running artifact.

If rebuilding is necessary for investigation, preserve the original artifact, build environment, logs, and digests of both runs. Never replace a released artifact merely because a new build produced a file with the same name.

## 10. Retention, Lifespan, and Artifact Recovery

Accurately identifying an artifact is only useful if it can be retrieved when needed. Registries and package stores need retention policies aligned with version support windows, audit requirements, and recovery plans.

Teams should consider:

- Retaining running artifacts and prior stable versions long enough for recovery.
- Protecting production artifacts from accidental overwriting or deletion.
- Separating read, publish, delete, and admin permissions by role.
- Retaining metadata, checksums, signatures, and provenance alongside the artifact lifecycle.
- Maintaining replicas or backup/recovery mechanisms for critical registries.
- Periodically testing the ability to re-pull stored artifacts.

Do not delete artifacts solely based on file age. An older version may still be running in an environment, required in recovery workflows, or needed for incident investigation. Before cleanup, the system must verify whether the artifact is still referenced by deployments, release manifests, or retention policies.

## 11. Example: Investigating Two Servers Running the Same Tag with Different Content

Suppose two production servers both display image **registry.example.com/checkout:2.4.1**. After release, server A processes orders normally while server B throws errors. Looking at the tag, operators might assume both servers run the exact same version.

Upon inspecting digests, the team discovers:

| Server | Displayed tag | Actual digest |
|---|---|---|
| A | **checkout:2.4.1** | **sha256:aaa...** |
| B | **checkout:2.4.1** | **sha256:bbb...** |

Two different digests reveal the two servers are referencing different image content. The team traces digests **sha256:aaa...** and **sha256:bbb...** back to build IDs, commits, and publish timestamps. Investigation shows the tag was overwritten after the first deployment, causing servers A and B to pull different images.

To resolve this, the team identifies the approved digest in the release manifest, uniformly deploys that digest across all instances, and reads back runtime status. After confirming all instances run the same digest, the team executes smoke tests and monitors business metrics.

This scenario illustrates why digests must be recorded in release logs. Tags let operators scan version names quickly; digests precisely identify the content the system actually received.

## 12. Checklist for Artifact Identification and Verification

Before admitting an artifact into a target environment, the team can verify:

- [ ] Artifact has a version following conventions and never reuses versions for different content.
- [ ] Source commit, build ID, and producing workflow are recorded.
- [ ] Checksum or digest is captured from trusted publish outputs.
- [ ] Hash algorithm is standardized and remains compliant with security requirements.
- [ ] Expected checksum value is protected against alteration alongside the artifact.
- [ ] Signatures and provenance are verified if required by release policy.
- [ ] SBOM is bound to the exact digest when dependency tracking is needed.
- [ ] Deployment references the approved digest.
- [ ] Readback from the target environment confirms the actual running digest.
- [ ] Artifact and required metadata remain retrievable throughout the retention period.

A traceable release needs to answer three things: which version the team intended to deploy, what the exact content of the artifact is, and what evidence proves the artifact was created from an approved source. Versions provide understandable labels, digests identify content, and signatures plus provenance provide origin evidence. When this information is linked end-to-end from build to post-deployment readback, troubleshooting, auditing, and recovery become substantially more reliable.
