# Evaluating Image Sources and Publishers

A team deploying an API with Docker Compose finds two images with nearly identical descriptions: `nginx` and `some-user/nginx-custom`. The second image advertises being “lighter, faster” and has many downloads. Can you choose the second image solely based on download counts and a name similar to a well-known project? **No.** An image is the code and data that the container runtime uses to create a process. If the source is untrusted, the image may contain altered programs, malicious dependencies, backdoors, weak configurations, or an unpatched version with known vulnerabilities.

In the Docker supply chain, the question is not only **“does this image run?”**, but also:

- **Who is responsible for publishing it?** Does the registry account/organization actually belong to the expected project or vendor?
- **Where was the image built from?** To what extent are the source, commit, Dockerfile, dependencies, CI/builder, and release steps verifiable?
- **What exact artifact was verified?** Tags can move; the artifact must be identified by digest, and signatures/attestations must be verified when available and aligned with the trust policy.
- **Is the image still maintained and suitable?** Runtime/OS lifecycle, patches, CVEs, SBOM, CPU architectures, license, and release cadence.
- **How are remaining risks controlled?** Container privileges, network, secrets, monitoring, updates, and rollback capability.

This lesson is part of the **Supply Chain Security** chapter of the Docker module, connecting directly to Docker Engine, images/layers, Dockerfile, BuildKit, registries, Compose, resource limits, and runtime security. The goal is to learn an **evidence-based process for evaluating image sources and publishers**, distinguish reputation/identity from security assurance, use Docker tools to inspect metadata without running unknown images, and record an approval, rejection, or hold-for-further-evidence decision before using an image in a system.

> **Principle:** “Official”, “Verified”, high pull counts, having a signature, having a digest, and “no CVEs reported” are **different signals**. No single signal guarantees an image is completely safe. A trusted source must be verified through **identity, release process, exact artifact, and risk governance policy**.

## 1. An image is a risk entry point into the system

### 1.1. Why choosing an image differs from downloading a regular library

A Docker/OCI image can contain:

- Filesystem layers: OS packages, JRE/Node/Python runtime, libraries, binaries, shell scripts.
- Image config: `ENTRYPOINT`, `CMD`, `ENV`, `USER`, working directory, exposed ports, labels, healthcheck.
- Possibly startup scripts, programs running as UID root, or tools that modify permissions/volumes.
- Nested dependencies and packages downloaded during build time.
- Metadata for one or more architectures (`amd64`, `arm64`), where each architecture may carry different contents.

When running a container, Docker Engine does not “verify that the author is benign” just because the image was pulled successfully. An image spawns a process with the privileges and mounts/networks you grant it. A dangerous image combined with `--privileged`, the Docker socket, or a volume containing credentials can have severe consequences.

~~~mermaid
flowchart LR
    P["Publisher / owner"] --> S["Source + dependencies"]
    S --> CI["Build pipeline / BuildKit"]
    CI --> A["Image artifact + digest"]
    A --> R["Registry + repository + tag"]
    R --> D["Pull + policy verification"]
    D --> C["Container runtime"]
    C --> H["Host / VM / network / volumes"]
    ADV["Attacker: account, CI, dependency, tag"] -.-> P
    ADV -.-> S
    ADV -.-> CI
    ADV -.-> R
~~~

This trust chain has multiple attack points: impersonating a publisher account, hijacking a dependency, compromising a CI runner, leaking registry credentials, mutating a tag, or an operator selecting the wrong image.

### 1.2. Common risks

| Risk | Mechanism | Primary mitigation |
|---|---|---|
| **Typosquatting** | Repository/namespace named closely to a well-known project | Verify exact registry, namespace, and links from the official website |
| **Publisher impersonation** | Fake account using vendor-like logo, README, and name | Verify ownership outside the registry and publisher identity |
| **Account takeover** | Publisher token/MFA leaked; attacker pushes a new image | MFA, least-privilege publish permissions, auditing, and signature/identity policy |
| **Mutable tag** | `:latest` or `:1` pointed to a different digest | Pin digest, monitor changes, and enforce a clear update process |
| **Compromised build** | CI/builder/secret compromised; artifact differs from published source | Provenance, attestation, builder identity, separation of duties |
| **Malicious dependency** | Package/base image or script downloaded from a malicious source | Lock/pin, SBOM, package source control, vulnerability/malware checks |
| **Stale image** | Base, packages, and runtime are no longer updated | Lifecycle policy, review schedule, and update deadlines |
| **Excessive runtime privilege** | Image runs as root, requests overly broad host mounts/capabilities | Least privilege, non-root, read-only rootfs, network isolation |
| **Inadequate incident response** | Unknown which services use a revoked digest | Digest → deployment inventory and rollback/rotate plan |

**Evaluating an image before running it** reduces the probability of introducing an unsuitable artifact into an environment, but it does not replace controls once the container is running.

## 2. Reading image identity accurately: registry, namespace, repository, tag, digest

### 2.1. Reference structure

An image reference can take the form:

~~~text
[registry/][namespace/]repository[:tag]
[registry/][namespace/]repository@sha256:<digest>
~~~

Examples:

~~~text
nginx:1.27
docker.io/library/nginx:1.27
docker.io/example-team/api:2.4.0
ghcr.io/example-org/api:2.4.0
registry.example.internal/platform/api:2.4.0
~~~

The organization names `example-team`, `example-org`, and domain `example.internal` are structural examples only, **not verified publishers**.

In the traditional Docker CLI, the short name `nginx:1.27` is typically resolved to the `nginx` repository in Docker Hub's `library` namespace, i.e., `docker.io/library/nginx:1.27`. However, **do not assume in reverse** that every image named `nginx` in another registry or namespace is a Docker Official Image.

### 2.2. Three easily confused concepts

| Concept | Example | What it identifies | What it does **not** prove |
|---|---|---|---|
| **Registry hostname** | `docker.io`, `ghcr.io` | Where OCI artifacts are stored and distributed | That the publisher is the expected vendor |
| **Namespace/repository** | `library/nginx`, `team/api` | Path/name of the artifact in the registry | That the code is non-malicious; that ownership is independently verified |
| **Tag** | `1.27`, `stable`, `latest` | Alias typically managed by the publisher | That the content is always immutable |
| **Digest** | `sha256:<64 hex characters>` | Content identifier of a manifest or index by hash | That the content was produced by a reputable publisher |
| **Image ID** | `sha256:...` in `docker image inspect .Id` | Usually the digest of the image configuration object | Always the registry manifest/index digest |

A tag can point to a new image/manifest. A digest binds to **the hashed content**, but if an attacker tricks an operator into **accepting a malicious digest** from the start, a valid hash still does not make that image trustworthy.

### 2.3. Why you should write the full registry and namespace

Instead of:

~~~yaml
services:
  gateway:
    image: nginx:1.27
~~~

in source selection documentation, explicitly write:

~~~yaml
services:
  gateway:
    image: docker.io/library/nginx:1.27
~~~

Using the full form reduces confusion when inventorying sources. However, production needs **version lifecycle checks and pinning the approved digest**, rather than treating the tag `1.27` alone as a guarantee that it is still supported or safe at deployment time.

Do not “normalize” an image of unknown origin by guessing and prepending `docker.io/library/`; you must know where the image actually comes from.

## 3. Distinguishing publisher types and trust signals

### 3.1. Docker Official Images

Docker Hub has the **Docker Official Images** program, where many base images or popular software packages are maintained through a collaborative process between the community, upstream/vendors, and the Docker Official Images project. These images are typically distributed under Docker Hub's `library` namespace and display a **Docker Official Image** indicator in the corresponding interface.

Reference examples to **learn how to recognize them**, not recommendations for the latest version:

~~~text
docker.io/library/alpine
docker.io/library/nginx
docker.io/library/postgres
~~~

What you need to do is check the **specific repository** and its source page, not just recognize the generic name. A Docker Official Image can have many tags, base variants, architectures, and different support/lifecycle levels.

**Official does not mean “zero CVEs”, “no updates needed”, or “running as root is safe”.** You still must evaluate the specific artifact/digest, runtime configuration, vulnerabilities, and update schedule.

### 3.2. Docker Verified Publisher

Docker Hub also has a **Verified Publisher** designation for organizations whose identities have been verified under the platform's mechanism. Such a badge is **evidence of the organization's link to the publisher identity under platform policy**, not an independent guarantee that:

- Every image/tag from the organization has undergone a source code audit.
- Every release has zero critical vulnerabilities.
- A digest was signed with an identity you have approved.
- The publisher cannot be compromised after being verified.

A vendor may publish trusted images in a private registry, Docker Hub, or another registry. **Evaluate a publisher at the exact registry/namespace and repository**, and do not automatically carry over a badge from account A to an account B with a similar name.

### 3.3. Community images and other sponsorship forms

A community image **is not automatically dangerous**, and an image from a large organization **is not automatically safe**. However, a community image without a clear publisher link requires more thorough evaluation.

Signals like pull counts, star counts, “production ready” descriptions, Docker Sponsored Open Source, or a registry badge can be useful for **finding candidates**, but they do not replace verifying identity, build process, lifecycle, and update policy. Programs/badges may change across platforms and UI versions.

### 3.4. How to check registries other than Docker Hub

On GHCR, Amazon ECR, Google Artifact Registry, Azure Container Registry, or an internal registry, do not assume the same “Official” or “Verified Publisher” badges as Docker Hub.

Instead, look for:

1. **Official** project/vendor website or documentation linking to the exact registry/repository.
2. Organization/namespace ownership and who is authorized to push.
3. Source repository and CI release pipeline linked to the exact artifact.
4. Verifiable metadata/evidence of signatures, provenance, SBOM, and audit logs.
5. Organizational policy on allowed registries, IAM, network, and mirrors.

**“The image is stored in an internal registry” is not sufficient proof of safety**: it could be a mirror imported from an untrusted source if there is no source-inspection and approval process.

## 4. Verifying publisher authenticity before pulling or running

### 4.1. Start from a source you already trust

Do not use the first search result as your decision source. The workflow should start from:

- The official website or release documentation of the software/vendor.
- The Git organization/source repository linked by upstream.
- The registry page that upstream **explicitly designates** as its distribution location.
- Documentation on valid image/namespace names, tags, platforms, and support policies.

Especially for open-source projects, verify in both directions:

**Official website → container image page → registry/repository**, then cross-check **registry description → website/source repository**.

A two-way link reduces confusion, though it is not sufficient on its own if the website/CI/registry are compromised together; for critical workloads, signing and provenance are also needed.

### 4.2. Signs of impersonation

**Hypothetical** naming examples, not asserting that any specific repository is malicious:

~~~text
docker.io/library/example-service          # example of an approved namespace
docker.io/example-servlce/example-service  # letter l instead of i
docker.io/example-team-official/service     # adding "official" to the name
example-registry.invalid/example/service   # unfamiliar registry
~~~

When inspecting, check **character by character**: hostname, namespace, repository, and publisher. Similar logos, a README copied from upstream, or a `latest` tag are not proof of ownership.

Be extra cautious with:

- Lookalike vendor domains or easily confused Unicode characters.
- Documentation pointing through URL shorteners/unofficial download pages.
- Images requiring `--privileged` or mounting the Docker socket without clear justification.
- Images recommending downloading a script from an unfamiliar URL and piping it to `sh` at startup.
- READMEs containing real sample credentials or suggesting disabling TLS/security policies.
- Source links that are no longer accessible or point to a commit unrelated to the release.

### 4.3. Practicing identity verification

| Question | Stronger evidence | Weak or easily forged evidence |
|---|---|---|
| Who is the publisher? | Official website/directory linking to the exact repository; verified registry organization | Vendor-like name, similar logo |
| Who has release permissions? | Release policy, IAM/audit, build/publisher identity | “Maintained by experts” |
| What source is the image from? | Verifiable commit and build provenance | Self-declared `org.opencontainers.image.source` label |
| Does the version match a release? | Release notes, tag/digest mapping, artifact attestation | A nice tag like `stable` |
| Is it maintained? | Update cadence, response to advisories, version support | Cumulative total downloads |
| Are CVEs fixed promptly? | CVE evaluation by digest, specific advisories/patches, SLA | One clean scan in the past |

## 5. Signs of publisher capability and maintenance discipline

### 5.1. Ownership, policy, and accountability

A seriously evaluated publisher should have clear information on:

- Responsible unit/community and security contact channel.
- Official source repository and rules for accepting contributors.
- Release process: who approves, who pushes, how versioning and tag/digest retention work.
- Support window for OS/runtime versions and base image update policy.
- Vulnerability response/patching timelines and disclosure/incident process.
- How breaking changes, CVEs, image migrations, and release revocations are announced.
- Supported architectures, license, terms of use, and export/regulatory requirements if applicable.

If a publisher does not disclose everything, that is an **evidence gap to weigh**, not necessarily proof of fraud. The required level of evidence increases with the sensitivity of the system.

### 5.2. Does “recently pushed” mean patched?

**No.** The “last updated” timestamp on a registry could just be a push/tag/mirror event and does not prove dependencies were upgraded. Conversely, an image not pushed yesterday can still be safer than a newly pushed image containing a vulnerable library.

You must cross-check:

1. Specific source commit/release.
2. Base image and package versions.
3. SBOM/build evidence and OS/vendor advisories.
4. Scan results with clear timestamp and scope.
5. Runtime support policy, e.g., JDK LTS and distro EOL.
6. Track record of handling critical CVEs.

A tag named `secure`, `minimal`, `hardened`, or `production` is still just a **name chosen by the publisher** without accompanying evidence and security definitions.

### 5.3. Questions when evaluating a Java image

For a Java API aligned with the module's goal:

- Does the image use a JDK or JRE at runtime? Is the builder separated from runtime via multi-stage build?
- Is the JDK version still supported and receiving security updates from the vendor?
- Does the base image contain unnecessary package managers/shells? Is there a reason to keep them?
- Are the source, Dockerfile, lockfile, SBOM, and release digest available?
- Does the entrypoint download code/scripts from the Internet when the container starts?
- Does the runtime run as root or request excessive capabilities/volume mounts?
- Does the publisher have a schedule for patching OpenSSL, glibc/musl, CA certificates, JDK, and other packages?

**An image with “fewer packages” often reduces attack surface, but does not guarantee higher safety** if it is unmaintained, lacks proper CA certificates, or makes emergency patching difficult.

## 6. Integrity via digest: necessary but not sufficient

### 6.1. Tags can change; digests bind content

Illustrative example:

~~~text
registry.example.com/team/api:2.4.0
registry.example.com/team/api@sha256:REPLACE_WITH_ACTUAL_DIGEST
~~~

The path and digest above are **not real artifacts**. The SHA-256 digest of an OCI manifest or image index is a content hash value. If a registry returns a manifest that does not match the requested digest, the client has integrity verification mechanisms rather than silently accepting different content.

However:

- A digest tells you **what content**, not **who created that content**.
- A digest can belong to a **multi-architecture OCI index/manifest list** or a **platform-specific manifest**—the two levels are not identical.
- `docker image inspect .Id` is typically the **image configuration digest**, not necessarily equal to the manifest/index digest recorded in a registry reference.
- A compromised publisher can sign or publish a malicious artifact; identity and provenance must be verified according to policy.

### 6.2. Multi-architecture and artifact selection

A tag like `docker.io/library/alpine:3.21` can reference an image index containing different platforms, such as `linux/amd64` and `linux/arm64`. When pulling, Docker typically selects the variant matching the host/`--platform`.

~~~mermaid
flowchart TD
    TAG["Tag: example/api:2.4.0"] --> IDX["OCI image index digest"]
    IDX --> AMD["linux/amd64 manifest digest"]
    IDX --> ARM["linux/arm64 manifest digest"]
    AMD --> CONFIG1["Image config + layers amd64"]
    ARM --> CONFIG2["Image config + layers arm64"]
~~~

Therefore, when verifying signatures/SBOM/provenance, you must know whether the metadata attaches to the **index** or a **specific platform manifest**. A scan of `linux/amd64` does not automatically prove the `linux/arm64` variant has been fully evaluated.

### 6.3. Pinning digests in Compose

Template example **requiring a valid digest before use**:

~~~yaml
services:
  api:
    image: "registry.example.com/team/api@sha256:REPLACE_WITH_REAL_64_HEX_DIGEST"
    read_only: true
    cap_drop:
      - ALL
~~~

Pinning a digest prevents tags from silently drifting during deployment. However:

- If the digest has not come from a trusted/approved source, pinning the wrong artifact merely **locks in a mistake**.
- Immutability prevents security updates from automatically entering production; there must be a **process to propose, verify, test, and update the digest**.
- The runtime constraints in the example must be tested with the actual app; do not assume every image can run with read-only/cap-drop-all.
- If a repository is deleted or a registry becomes unavailable, pinning a digest does not by itself guarantee artifact availability; consider retention and verified mirrors.

### 6.4. Which digests should be recorded?

For tightly controlled workloads:

| Identifier | Where to record | Why |
|---|---|---|
| Source commit | Release record/CI | Links source → build |
| Full registry/repository | Deployment manifest/inventory | Distinguishes the exact publisher |
| Human-readable tag | Release record | Makes version tracking understandable |
| Approved digest | Deployment manifest/lockfile | Locks the deployed content |
| Deployed platform | Inventory/CI | Identifies the specific manifest and dependencies |
| Signature/provenance identity | Verification report | Proves publishing origin per trust policy |
| SBOM reference | Artifact inventory | Tracks packages/dependencies for CVE tracing |
| Approval/expiration time | Security record | Tracks when re-evaluation is required |

## 7. Signatures and attestations: verifying **who** published and **how** it was built

### 7.1. Signatures, digests, and provenance are different

- **Digest:** binds artifact content identity via hash.
- **Digital signature:** cryptographic evidence that a party holding a specific key/identity signed a content item or related statement.
- **Attestation:** a statement about an artifact, such as which workflow built it, from which source commit, and by which builder; it can be signed.
- **Provenance:** information about the origin and creation process of an artifact; requires a verification mechanism before trusting.

These three layers complement—not replace—each other. An image with a valid hash can still be created by an attacker. A valid signature from **a key not belonging to an approved publisher** also fails policy. A self-declared provenance statement without evidence of the builder/source should not be trusted equally to an attestation signed by a trusted identity.

### 7.2. Choose the trust anchor before running verification

When using a mechanism like Sigstore Cosign or Notation/Notary Project, you must determine:

1. **Who is authorized to sign this image?** Specific vendor/team/CI organization.
2. **Which public key or keyless identity is trusted?** Key obtained through a verified channel, or controlled OIDC issuer and certificate identity.
3. **What artifact is the signature's subject?** Manifest/index digest for the right version/platform.
4. **Which attestations are mandatory?** Provenance, SBOM, builder identity, source repository, workflow/ref.
5. **What happens if verification fails?** **Block deployment** or follow an approved exception process; never silently skip checks.
6. **How are key/identity rotation/revocation** and compromise announcements handled?

Do not create a policy like “accept any signature verifiable by a key that the registry returns alongside the image.” If an attacker controls the registry/artifact and the key distribution location, they can supply **their own artifact and key**.

### 7.3. Cosign command examples as templates

Examples **for syntax illustration only**—they cannot be run verbatim because the key file/digest do not exist yet:

~~~bash
# Use the publisher public key obtained through an authenticated channel.
IMAGE_REF='registry.example.com/team/api@sha256:REPLACE_WITH_64_HEX_DIGEST'
cosign verify --key ./trusted-publisher.pub "$IMAGE_REF"
~~~

With the **keyless signing** model, policy typically needs to bind the issuer and certificate identity of the allowed pipeline (e.g., a specific CI workflow identity) while verifying corresponding evidence:

~~~bash
# TEMPLATE: identity/issuer values must come from an approved policy.
cosign verify \
  --certificate-identity "EXPECTED_WORKFLOW_IDENTITY" \
  --certificate-oidc-issuer "EXPECTED_OIDC_ISSUER" \
  "$IMAGE_REF"
~~~

**Do not execute in production with placeholder identities.** Exact syntax/flags depend on the Cosign version, signing method, and signature storage location; cross-check the publisher's documentation and the organization's standardized tooling.

### 7.4. Why “verification succeeded” is still not the end

After a signature passes, still ask:

- Was the exact **digest** being deployed signed, not a mutable tag?
- Was the identity pre-approved by policy before seeing the signature?
- Does it match the expected source commit/release workflow?
- Does the build pipeline control dependencies, the builder, and push permissions?
- When was it signed, and has the key been revoked/compromised?
- Are the image and its dependencies still receiving security patches?

**A signature authenticates a signing relationship**; it does not automatically prove an artifact is non-malicious or free of CVEs.

### 7.5. SLSA and provenance

SLSA provides a framework for evaluating build chain protection and provenance levels. When inspecting provenance, look for elements such as:

| Component | Question to verify |
|---|---|
| Source repository | Is it the approved organizational repo? |
| Commit / ref | Does it correspond to an actual, reviewable release? |
| Builder identity | Who/what tool performed the build, and is it trusted? |
| Workflow / build definition | Did it use a controlled pipeline, or was it replaced by a personal workflow? |
| Build inputs / dependencies | Are versions locked and sources controlled? |
| Artifact subject | Does the digest in the attestation match the artifact about to be deployed? |
| Signature / issuer | Does the identity match the allowlist/trust policy? |

Do not assign a “SLSA level” just because a README says “built with CI” or because of an unverified provenance JSON file.

## 8. SBOM and vulnerability scanning: evidence of **components**, not authorship

### 8.1. What is an SBOM?

A **Software Bill of Materials (SBOM)** is an inventory of software components in an artifact, commonly in formats like **SPDX** or **CycloneDX**. For a Docker image, an SBOM can describe:

- OS packages (apk/apt/rpm, depending on the distro).
- JRE/JDK and libraries.
- Java Maven/Gradle dependencies, Python wheels, npm packages.
- Native binaries/libraries and additional packages.
- Version/license/source relationships when detectable by the tool.

An SBOM enables querying “Which deployments are using package X/version Y?” when a new advisory appears. **An SBOM does not by itself prove packages are safe**; it is an inventory whose coverage depends on how it was generated and its data sources.

### 8.2. CVE scanning requires context

A scanner such as Docker Scout or an organizationally approved tool can compare dependency/package versions against vulnerability databases. Results should be evaluated according to:

| Factor | Why it matters |
|---|---|
| **Actual digest/architecture** | Scanning the wrong tag/platform may not represent the deployment |
| **Vulnerability database freshness** | New CVEs may appear after the latest scan |
| **Vendor patches/backports** | Version string may not reflect backported patches |
| **Reachability/exploitability** | Having a vulnerable package does not mean the exploit path is always reachable |
| **Runtime exposure** | Ports/mounts/user/capabilities affect actual severity |
| **Fixed version and EOL** | Cannot patch fully if the runtime/distro is end-of-life |
| **False positives/false negatives** | Scanners have limits in package detection and CVE mapping |

**A “0 Critical” scan does not prove a publisher is trustworthy**, and **the presence of a CVE is not by itself proof of a malicious image**. You need policies covering severity, exploitability, fix availability, remediation deadlines, and justified exceptions.

### 8.3. Scanning and verification must follow the approved artifact

In an environment where the Docker Scout CLI/plugin is installed and permitted, an illustrative command is:

~~~bash
# Run only on images approved by the organization for analysis.
docker scout cves docker.io/library/alpine:3.21
~~~

`docker scout` is not a built-in subcommand in every Docker Engine/Compose installation. It may require a plugin, network/login access, and vary by product tier. If unavailable, use an enterprise-approved scanner—do not install unverified tools directly on production hosts.

After scanning a tag, **record the digest resolved at scan time** so results match the deployed artifact. For multi-architecture images, evaluate each platform that will run.

### 8.4. Self-declared SBOM vs. attested SBOM

An SBOM file downloaded from a README or attached to a registry by a publisher can be helpful, yet it can be altered. If policy requires authenticity, verify the attestation/signature bound to the exact subject digest and issuer.

Even a signed SBOM can **miss components** if the generator fails to detect static binaries, vendored code, or runtime dependencies. Publisher trust and scanning/SBOM are **independent, complementary checks**.

## 9. Trust classification and rejection conditions

### 9.1. Gating before scoring

Before ranking an image by score, set **mandatory hard gates**. For example, for a production image handling sensitive data:

1. Registry/repository is on the allowlist or has an approved exception.
2. Publisher identity is independently verifiable and bound to the right namespace.
3. Specific version/digest exists; not deployed from an uncontrolled mutable tag.
4. Evidence of maintenance and patch support during the usage window.
5. Image contains no vulnerabilities exceeding policy thresholds without remediation/exception.
6. Runtime privilege/mount/network requirements do not exceed the threat model.
7. Auditing, logging, and response process exist if the digest is revoked.
8. Mandatory evidence such as signatures/attestations/SBOM can be verified if required by policy.

**If a mandatory gate fails, a high overall score cannot be used to bypass it.** For example, an image with 100 million pulls whose publisher identity cannot be verified should still not enter sensitive production automatically.

### 9.2. Candidate evaluation matrix

| Criterion | Desired evidence | Evaluation status |
|---|---|---|
| Registry and namespace | On allowlist, exact spelling | Pass / missing / fail |
| Publisher identity | Linked from official website, verified organization | Pass / missing / fail |
| Source and release | Repo/commit/release link matches image | Pass / missing / fail |
| Signed digest | Verify signature against approved trust anchor | Pass / missing / fail / optional |
| Provenance | Trusted builder/workflow/source, subject matches digest | Pass / missing / fail / optional |
| SBOM and scan | Scanned exact digest/platform; CVEs handled per policy | Pass / missing / fail |
| Maintenance | Release/vulnerability response, support window | Pass / missing / fail |
| Runtime behavior | No abnormal privilege/mount requests, suitable app | Pass / missing / fail |
| License and usage | Complies with legal/commercial usage policy | Pass / missing / fail |
| Incident/rollback | Accountable owner and response plan | Pass / missing / fail |

For less sensitive environments, an organization may specify fewer mandatory gates; for workloads controlling infrastructure or holding customer data, the policy must be stricter. This is a **decision-making framework**, not a safety certification.

### 9.3. Three possible outcomes

- **APPROVED:** evidence satisfies policy; pin digest and record the approved version.
- **HOLD / NEEDS EVIDENCE:** critical gaps exist; do not pull/run in sensitive environments, require documentation/verification.
- **REJECTED:** violates a hard gate, forged source, unacceptable privilege requests, or publisher trust revoked without resolution.

Do not turn “no evidence found” into “definitely malicious”; nor downgrade “no bad signs found” into “sufficiently trusted”.

## 10. Lab A — Analyzing metadata from a common image without running a container

This lab uses `docker.io/library/alpine:3.21` as a **technical example of reading references and manifests**. This tag is for practice only and **does not assert that this is the Alpine version to choose for production today**. For real systems, choose a supported version approved by the security team.

**Prerequisites:** Docker CLI, Docker Buildx plugin with `imagetools` support, network/registry access to inspect metadata (if not cached), and permissions in a learning environment. No `docker run`, no executing image scripts, and no `--privileged`.

### 10.1. Confirm the right context and tools

~~~bash
docker context show
docker version
docker buildx version
~~~

If Buildx is unavailable, you can inspect information via an organizationally approved registry UI/CLI, but **do not randomly install plugins from unfamiliar sources** to complete the lab.

### 10.2. Inspect the manifest/index in the registry

~~~bash
docker buildx imagetools inspect docker.io/library/alpine:3.21
~~~

This command queries artifact metadata at the registry; it **does not execute any program inside the image**. Output typically shows the reference, digest, and corresponding platforms if the image is multi-architecture.

Record:

~~~text
Full reference: docker.io/library/alpine:3.21
Publisher source: manually verify at official website/registry
Top-level manifest/index digest: record actual value from output
Platforms: list platforms shown
Image executed? No
~~~

Do not assign a random digest. Every practice session must use the actual value returned by the registry at observation time and verify the repository source first.

### 10.3. Manually verify source/publisher

Open the image's registry page in a browser and follow these steps:

1. Cross-check registry `docker.io` and namespace `library`.
2. Check the Docker Official Image indicator if displayed by the platform.
3. From the Docker Official Images source/documentation page, verify the link to the upstream repo/build policy.
4. Look up supported tags and variants, update cadence, and distro EOL.
5. Record the **official source URL** and **check timestamp** in the review record.
6. Do not infer from total pull counts that version `3.21` is guaranteed CVE-free.

Do not log into lookalike websites or enter Docker registry tokens into unapproved inspection sites.

### 10.4. When is pulling appropriate?

**Only after reviewing the source and having permission to use the lab Docker Engine**, you can pull the image to read local metadata:

~~~bash
docker pull docker.io/library/alpine:3.21
docker image inspect docker.io/library/alpine:3.21 \
  --format 'id={{.Id}} os={{.Os}} arch={{.Architecture}}'
docker image inspect docker.io/library/alpine:3.21 \
  --format 'repo_digests={{json .RepoDigests}}'
~~~

`docker pull` downloads image content; it **does not automatically execute ENTRYPOINT/CMD**. Even so, downloading an unknown image consumes network/disk and carries its own supply-chain/client risks. **Do not pull unapproved images onto production hosts just to inspect them.**

Do not mechanically compare `.Id` with the image index digest. `.Id` is usually the image config digest; `RepoDigests` reflects repository/digest references recorded locally depending on the image store and how it was pulled.

### 10.5. Read metadata without mistaking it for certification

~~~bash
docker image inspect docker.io/library/alpine:3.21 \
  --format 'user={{.Config.User}}'
docker image inspect docker.io/library/alpine:3.21 \
  --format 'entrypoint={{json .Config.Entrypoint}} cmd={{json .Config.Cmd}}'
docker image inspect docker.io/library/alpine:3.21 \
  --format 'labels={{json .Config.Labels}}'
~~~

These fields tell you **what the image declares**, not that the image is safe or that the publisher identity has been verified. Labels like `org.opencontainers.image.source` can be **self-declared by the builder**. Verify via independent sources or signed attestations per trust policy.

## 11. Lab B — Freezing references by digest and checking the Compose model

This lab illustrates deployment decisions **without executing a new image**. The goal is to prevent confusing a mutable tag with an approved artifact.

### 11.1. A Compose file vulnerable to tag drift

~~~yaml
services:
  api:
    image: registry.example.com/team/api:latest
    restart: unless-stopped
~~~

If the publisher or an attacker updates the `latest` tag, subsequent deployments can pull different content than the previous run. `docker compose config` only validates the **resolved model**; it does not authenticate the publisher or verify signatures.

### 11.2. Use an approved image reference variable

~~~yaml
services:
  api:
    image: "${APP_IMAGE:?APP_IMAGE must be set}"
    restart: unless-stopped
~~~

In the deployment pipeline, `APP_IMAGE` must contain a reference with the **approved registry/repository and digest**, template example:

~~~text
APP_IMAGE=registry.example.com/team/api@sha256:REPLACE_WITH_REAL_64_HEX_DIGEST
~~~

Do not run this Compose file until an approved real image is available. The `:?` syntax causes an error if the variable is missing or empty, **but it does not validate digest validity, publisher, signature, or CVEs**.

### 11.3. Check digest format in CI

A minimal structural check using POSIX shell/GNU grep (illustrative):

~~~bash
# APP_IMAGE has been provided by CI from a trusted release record.
if ! printf '%s\n' "$APP_IMAGE" |
  grep -Eq '@sha256:[0-9a-f]{64}$'; then
  echo "Rejected: image reference must end in a sha256 digest" >&2
  exit 1
fi
~~~

This command **only validates format**, not whether the digest exists or the source is safe. **More importantly**, a step must verify the registry/namespace against the allowlist, signature/attestation identity, SBOM/CVE policy, platform, and approval record.

### 11.4. Render the Compose model before deployment

~~~bash
# Run only after APP_IMAGE has been properly set in the job environment.
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml config --images
~~~

`config --images` prints image references per the Compose model without pulling or running the application. Only when independent security checks have **PASSED** is the deploy job allowed to pull images/create containers.

**Lab takeaway:** pinning a digest makes the artifact explicit, but it does not replace **choosing the right publisher and verifying that exact digest**.

## 12. Lab C — Comparing two candidates using an evidence table

This exercise can be done using only documentation and registry metadata, **without pulling/running images**. Suppose a system needs a web gateway and has two *hypothetical* candidates:

- **Candidate A:** repository linked from the software's official website, with release history, clear maintainers, source/CI, and digest.
- **Candidate B:** similarly named repository, copied README, many downloads, but no proof of owning organization; states “should run privileged to avoid errors”.

### 12.1. Record the evaluation

~~~text
Review ID: IMG-REVIEW-EXAMPLE
Review date: [actual date]
Software / use case: Web gateway in staging environment
Candidate: [registry/namespace/repository:tag]
Upstream reference: [URL and verification method]
Publisher / owner: [organization, verification channel]
Release/source evidence: [repo/commit/workflow]
Digest/index/platform: [actual value]
Signature and identity policy: [pass / missing / optional]
SBOM/scan/advisory: [timestamp, scope, and results]
Required runtime user/caps/mounts: [assessment]
Maintenance/EOL: [support window and patches]
Decision: APPROVED / HOLD / REJECTED
Rationale and conditions: [specific explanation]
Approver / next review date: [authorized person]
~~~

The record in this lesson is a template, **not an approval for any real image**.

### 12.2. Sample decision

| Evidence | A | B |
|---|---|---|
| Identity via upstream | Verifiable | Missing |
| Source/release mapping | Present | Unclear |
| Digest evidence | Present | Mutable tag only |
| Signature/provenance | Verifiable per policy or conditional requirements set | No evidence |
| Runtime privileges | No abnormal privilege requests | Unjustified privileged requirement |
| Initial outcome | **HOLD/conditional APPROVE after CVE review** | **REJECT/HOLD per identity/privilege hard gate** |

**Do not assume A is definitely safe just because it has a source repo.** You still need to scan the exact digest, check the support window, policy, and actual data. For B, an unknown publisher **is not proof of malware**, but it is strong enough reason not to use it in sensitive production.

### 12.3. If a community image is the only choice

An exception review with clear accountability may be required:

1. Locate the source and upstream license/security policy.
2. Check maintainers, commit history, provenance/builder, and release permissions.
3. **Build yourself from reviewed source** on a trusted pipeline if feasible; control dependencies/base image.
4. Generate SBOM and scan CVEs/malware with approved tools.
5. Sign the internal image, recording the digest/source commit and provenance of the **internal build**.
6. Test functionality and restrict runtime privileges/mounts/network.
7. Define owner, deadline, replacement trigger, and periodic review.

Rebuilding yourself can still pull malicious dependencies if sources and lockfiles are uncontrolled; it is **a mechanism to increase control**, not an automatic guarantee of safety.

## 13. Integrating publisher evaluation gates into CI/CD

### 13.1. Verifiable deployment pipeline

~~~mermaid
flowchart TD
    REQUEST["Propose image reference"] --> ID["Check registry + publisher identity"]
    ID --> GATE{"Identity and source valid?"}
    GATE -->|"No"| REJECT["Reject / request evidence"]
    GATE -->|"Yes"| META["Retrieve digest/platform + metadata"]
    META --> SIGN["Verify signature + provenance per policy"]
    SIGN --> CVE["Check SBOM, CVE, license, EOL"]
    CVE --> RISK{"Meets risk policy?"}
    RISK -->|"No"| HOLD["HOLD / approved exception"]
    RISK -->|"Yes"| PIN["Record digest in release record"]
    PIN --> TEST["Test runtime hardening + smoke"]
    TEST --> DEPLOY["Compose deploy by digest"]
    DEPLOY --> OBS["Monitor health, SBOM, advisories, incidents"]
~~~

This is an **architectural workflow**, not a built-in feature of a single `docker compose up`. Steps must be implemented using CI, registry controls, a policy engine, and organizationally selected verifier/scanner tools.

### 13.2. Sample production rules

| Control | Policy example | Notes |
|---|---|---|
| Allowed registries | Only internal registry and approved public registries | Internal registry must still verify mirror sources |
| Allowed publishers | List of verified organizations/namespaces | Names and ownership must be reviewed periodically |
| Tag/digest | Require digest with approval record | Do not rely solely on `latest` |
| Signer identity | Specific, reviewed key or OIDC identity | Do not trust arbitrary keys shipped with the image |
| Provenance | Source repo, builder, workflow match policy | Do not trust unverified self-declared provenance |
| CVE threshold | Fix/exception deadlines by severity and exploitability | Scan exact digest/platform and keep recent |
| EOL | Runtime/OS supported throughout usage window | Schedule upgrades before EOL deadline |
| Runtime hardening | Non-root, restricted mounts, caps, network as needed | Not a substitute for supply-chain checks |
| Revalidation | On CVE/incident, owner/tag/digest change, or review due | “Approved” is not permanent |

### 13.3. Do not confuse registry authentication with publisher authentication

Logging into a registry with `docker login` authenticates **that the client is allowed to access the repository**; it does not prove that the image you pull was published by the expected vendor.

For example:

~~~bash
docker login registry.example.com
docker pull registry.example.com/team/api:2.4.0
~~~

These two commands only demonstrate registry access and receiving an image by reference/policy. They **do not automatically perform signature/provenance verification per publisher trust policy**.

Similarly, some registries offer malware scanning or content retention; read the documentation on **the specific scan types, timing, configuration, and enforcement** before assuming every image in the registry has passed gates.

### 13.4. Deploying by digest still requires runtime checks

After gates pass and an approved image is running:

~~~bash
docker compose ps
docker compose images
docker compose config --images
~~~

Cross-check the release record's image reference/digest against the actually running container, and confirm:

- Healthcheck/readiness works.
- Non-root user and minimal capabilities when supported by the app.
- No unnecessary Docker socket/host mounts.
- Secrets provided outside the image; logs do not print credentials.
- Appropriate resource limits, network, volumes, and grace stop.
- Previous artifact/digest and rollback procedure available when needed.

An image from a trusted publisher can still be dangerous if run with overly broad privileges.

## 14. Notes on mirrors, caches, and internal registries

### 14.1. A mirrored image is not automatically from a trusted origin

A team may mirror images from Docker Hub into an internal registry to reduce network dependency, control pulls, and retain artifacts:

~~~text
Source: docker.io/library/example:version
Target: registry.internal.example/base/example:version
~~~

The illustrative path does not point to a real image. When mirroring:

1. Verify the original source publisher/repository and digest.
2. Verify signatures/attestations per policy **before importing**.
3. Record the source reference, source digest, target digest, and any transformations.
4. Check whether attestations/signatures are preserved/transferred or need re-signing per internal process.
5. Scan the exact final artifact in the target registry.
6. Block push paths outside the pipeline into trusted mirror namespaces.

**A namespace named “base” or “trusted” in an internal registry is not enough to be a trust anchor.** Previously approved mirrored images must be re-checked when new CVEs/compromises emerge.

### 14.2. Rebuild vs. mirror

- **Mirror/copy OCI artifact:** typically transfers an existing artifact from source to target registry; must check content/digest, platform, and metadata.
- **Rebuild from source:** produces a new artifact via a different pipeline; digest may differ; requires **new** provenance/SBOM/signature.
- **Rebase/update packages:** image content changes; must re-scan/test/sign the new artifact.

Do not retain the claim “signed by upstream” for an **image that was rebuilt or had its contents modified**, unless there is verified evidence for the new digest itself.

### 14.3. Cache does not make tags safe

Local image caches or registry proxy caches can speed up pulls, but they can also cause operators to keep using stale artifacts or confuse mutated tags. When updating:

- Confirm the target digest in the release record.
- Check what artifact the registry and cache are actually returning.
- Do not blindly run `docker system prune -a --volumes` to “refresh the source”.
- Do not remove digest pinning to avoid cache errors; investigate cache/registry at the proper layer.

## 15. Responding when a publisher or image is compromised

### 15.1. Signals that should trigger re-evaluation

An image approval should be reviewed when:

- The publisher announces a leaked token/key, or account/registry compromise.
- A signature key is revoked or a signing identity is no longer trusted.
- An approved tag points to a new digest outside the release process.
- A critical CVE affects a dependency of a currently deployed digest.
- Maintainer ownership changes, the source repo moves, or the release pipeline changes significantly.
- The image is deleted/revoked, the publisher stops maintaining it, or the OS/runtime reaches EOL.
- Abnormal runtime signs appear: unusual outbound traffic, strange file writes, elevated privilege requests.

### 15.2. Response process

1. **Scope it:** inventory services/hosts/pipelines using the registry/repository, tag, **digest**, and platform.
2. **Halt new rollouts** of the suspected digest until evaluated.
3. **Preserve evidence:** logs, release records, signatures/provenance, SBOMs, timelines, and CI/registry audit info per policy.
4. **Assess impact:** what user, mounts, network, and secrets did the container run with? Which credentials may be exposed?
5. **Isolate/remediate:** restrict network/identity if needed; replace with a trusted artifact, patch dependencies, or roll back per plan.
6. **Rotate credentials** when exposure is possible; do not just pull a new image and assume all risk is gone.
7. **Verify after change:** exact approved digest, health, logs, runtime limits, and absence of suspicious behavior as feasible.
8. **Update policy:** block/temporarily ban source/digest if needed, review trust anchors, and capture lessons learned.

**Do not delete all images/volumes or run prune on shared hosts as a first step.** Doing so can destroy data and forensic evidence needed for investigation.

### 15.3. If a digest is revoked, what good is digest pinning?

Digest pinning is still useful: it tells you **exactly which artifact** was deployed to determine impact, roll back, and compare. However, digest pinning does not automatically revoke a running container or patch vulnerabilities; you need **revalidation and deployment update mechanisms**.

### 15.4. When to switch publishers

If a publisher stops supporting an image, violates trust policy, or has unverifiable origin, you can switch to:

- Another verified upstream/vendor official image.
- A base image built and signed internally from approved sources/dependencies.
- An internal registry with a dedicated verification pipeline/maintenance process.

Switching publishers may change entrypoint, UID/GID, filesystem layout, package manager, volume ownership, CA certificates, and application config. **Functional and data testing are required**, not just changing the image name in Compose.

## 16. Common misconceptions when viewing metadata and certificates

| Signal / question | Wrong inference | Correct understanding |
|---|---|---|
| High pull count on Docker Hub | “The image is definitely safe” | Only a popularity signal; still need identity, provenance, CVEs |
| Image has Verified Publisher badge | “All tags have been audited” | Badge confirms publisher per platform program, does not evaluate every artifact |
| Image named `official-xyz` | “This is a Docker Official Image” | Self-chosen name; check registry/namespace and official indicator |
| Reference uses `sha256` | “Publisher has been verified” | Hash proves content, not author |
| Valid signature | “Anyone who signs is trusted” | Must match policy's trusted key/identity/issuer |
| Has provenance JSON | “Definitely built from that source” | Must verify signer, subject digest, builder/workflow |
| Has SBOM | “No malicious dependencies” | SBOM is an inventory; may be incomplete and does not confirm intent |
| Scan reports 0 Critical | “No remaining risk” | Database may lack CVEs, wrong platform, logic bugs/zero-days |
| Image updated today | “All packages are patched” | Must check patches/advisories and the specific artifact |
| Minimal/distroless image | “Cannot be exploited” | Reduces surface but still needs updates and runtime controls |
| Publisher in internal registry | “Internal source is definitely trusted” | Mirror/push pipeline could ingest bad artifacts |
| `docker login` succeeded | “Publisher is the official vendor” | Only authenticates registry access |
| `docker inspect .Config.Labels` has source URL | “Source is verified” | Self-reported label; cross-check independent attestation |
| `docker image inspect .Id` differs from registry digest | “Image was tampered with” | Might be comparing config digest with manifest/index digest |
| `docker compose up` succeeded | “Passed security policy” | Compose does not automatically verify all identity/signature/CVE checks |
| Pull without run | “Completely zero risk” | App hasn't executed, yet still consumes resources and has client/storage attack surface |
| Tag immutable per internal policy | “No need for digest” | Needs proof of enforcement, auditing, and explicit artifact locking |
| Internal rebuild from public source | “Guaranteed malware-free” | Must check source, dependencies, builder, and build output |

## 17. Runtime controls remain important after choosing the right source

Publisher evaluation helps select an **artifact more likely to be trustworthy**. At runtime, you must control **what the process is allowed to do**.

### 17.1. Example of privilege-reducing configurations

~~~yaml
services:
  api:
    image: "${APP_IMAGE:?APP_IMAGE must be an approved digest}"
    user: "10001:10001"
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    read_only: true
    tmpfs:
      - /tmp:rw,nosuid,nodev,noexec,size=32m
    pids_limit: 128
    mem_limit: 512m
    stop_grace_period: 30s
~~~

**This is a policy template**, not a Compose service universally applicable to every image. If the application requires other writable directories, privileged ports, or volumes, it must be designed and tested. Reducing privileges can limit impact if an image has flaws, but it **does not replace checking the publisher/source**.

### 17.2. Avoid unbounded exceptions

If an image README asks for:

~~~bash
# EXAMPLE requiring risk review, DO NOT run out of habit:
docker run --privileged -v /var/run/docker.sock:/var/run/docker.sock IMAGE
~~~

ask why it needs control over the Docker host and whether an alternative exists. For ordinary web/worker applications, this requirement is a **major red flag** in publisher evaluation and runtime design.

Do not use `--privileged` to fix ordinary install errors, port binding, logging, or file ownership issues. Source security and runtime security are two complementary lines of defense.

### 17.3. Secrets must not be baked into images

Dockerfile `ARG`/`ENV`, shell history, container inspect, and build provenance/logs can expose credentials if misused. With BuildKit, use secret mounts when credentials are needed during build; at runtime, use Compose secrets/secret managers with appropriate permissions. Good publishers can still accidentally release images containing secrets; apply secret scanning and response policies as needed.

## 18. Decision checklist before choosing a Docker image

- [ ] Identified the exact **registry/namespace/repository** and required software/version.
- [ ] Cross-checked the namespace from the official upstream/vendor website/documentation.
- [ ] Distinguished Docker Official Images, Verified Publisher, and community/mirror by real signals.
- [ ] Checked ownership, release policy, security contact, and maintenance window.
- [ ] Recorded tag **and digest** of the artifact to deploy, including relevant platforms.
- [ ] Defined signature/trust anchor/attestation policy if mandatory.
- [ ] Verified source commit, builder/workflow, and subject digest when provenance exists.
- [ ] Obtained SBOM/scan for the exact artifact, addressed CVEs, and confirmed runtime/base OS is still supported.
- [ ] Evaluated license, compatibility, and runtime privilege/mount/network requirements.
- [ ] Recorded approver, exceptions, review expiry, and response plan if the publisher is compromised.
- [ ] Blocked tag drift/non-allowlisted sources in the pipeline rather than relying solely on README or pull counts.
- [ ] Checked image signature/digest before **creating containers**, not only after running.
- [ ] Designed update/revalidation since digest pinning does not patch security issues automatically.
- [ ] Prepared rollback/incident response, deployment inventory, and credential rotation.
- [ ] Never pull/run unapproved images on hosts holding critical data.

If information needed for a hard gate is missing, the status should be **HOLD** rather than automatically APPROVED.

## 19. Comprehensive exercise and self-assessment

**Scenario:** A team operates a Java API on Docker Compose. CI uses a base image pulled from Docker Hub and pushes the artifact to an internal registry. A developer proposes switching to another image because it is 40% smaller and has many downloads. The new publisher has no clear link from upstream, only a `latest` tag, no verified provenance, and the README asks to run the container with `--privileged` to configure networking. The system processes customer data and runs on both `linux/amd64` and `linux/arm64`.

### 19.1. Practice tasks

| Step | Evidence to produce | Question to explain |
|---|---|---|
| 1 | Break down the full reference structure | What are the registry, namespace, repository, and tag/digest? |
| 2 | Cross-check publisher from upstream website | How do you know the repository belongs to the real vendor? |
| 3 | Distinguish Official/Verified/community | What does a badge guarantee and what does it not guarantee? |
| 4 | Inspect manifest/index with `imagetools inspect` | Which platforms exist? How does an index digest differ from a manifest digest? |
| 5 | Inspect Docker image metadata once source is approved | What do `.Id`, `RepoDigests`, and labels mean? |
| 6 | Design signature verification requirements | Which public key/OIDC identity is allowed to sign the image? |
| 7 | Propose provenance policy | What must commit, builder, workflow, and subject digest match? |
| 8 | Evaluate SBOM/CVE/EOL | Why does “0 Critical” not replace publisher authentication? |
| 9 | Evaluate `--privileged` requirement | Should broad privileges be granted just to use a smaller image? |
| 10 | Propose multi-arch release gate | How must `amd64`/`arm64` be verified separately? |
| 11 | Design internal mirror | How are source digest and artifact provenance preserved? |
| 12 | Record APPROVED/HOLD/REJECTED decision | Which evidence is missing or violates a hard gate? |
| 13 | Plan image switch/rollback | Does it affect file layout, UID/GID, volumes, and database? |
| 14 | Build revalidation schedule | What events invalidate an approval? |

### 19.2. Quick self-check questions

- **Can you trust an image just by looking at pull counts?** No; that is not publisher verification or security quality.
- **Do Docker Official Images guarantee zero CVEs?** No; the specific version/digest must be evaluated.
- **What does a Verified Publisher badge prove?** Organizational identity under the registry program; it does not certify every tag as safe.
- **Is a namespace containing `official` automatically a Docker Official Image?** No; check official indicators and sources.
- **Is the `latest` tag an immutable digest?** No; tags can point to different artifacts.
- **Does pinning a digest guarantee the right publisher?** No; a digest only identifies content.
- **Is `docker image inspect .Id` always equal to the registry manifest digest?** No; it is typically the image configuration digest.
- **Is signature verification succeeding with any arbitrary key enough?** No; the key/identity must be in the policy's allowlist/trust policy.
- **Is unsigned provenance enough to prove the pipeline was not tampered with?** No; signed evidence and source verification are required.
- **Does an SBOM prove code is non-malicious?** No; it describes components and may be incomplete.
- **Does a “0 Critical” scan mean zero vulnerabilities remain?** No; there are database, scope, timing, and zero-day limitations.
- **Does an internal registry mean all images have passed review?** No; ingest/mirror policies and auditing are required.
- **Does pulling an image immediately execute its application?** No, though source, disk space, and client/host risks still apply.
- **Does evaluating `linux/amd64` automatically cover `linux/arm64`?** No; packages/layers can differ.
- **Do signatures replace CVE scanning?** No; the controls answer different questions.
- **Must community images be strictly banned?** No; it depends on evidence and risk policy.
- **Should an image requiring Docker socket/privileged be accepted immediately?** No; that is a signal requiring strict threat-model review.
- **Is an approval for a digest permanent?** No; it must be revalidated upon CVEs, compromises, or end of support.
- **When a publisher compromise is discovered, what is needed besides re-pulling the image?** Identify affected deployments/digests, isolate, check logs, rotate credentials, and recover per the incident plan.
- **What is most important when selecting an image?** Having verifiable evidence of **source, publisher, exact artifact, and ability to update/respond to risks**.

**Conclusion:** **Evaluating Docker image sources and publishers means establishing a chain of trust from registry/namespace, publisher identity, source, and build pipeline down to the deployed digest.** Docker Official Image or Verified Publisher are important signals, but they do not replace signatures/provenance, SBOM/CVE checks, lifecycle management, and runtime controls. Start from upstream documentation, verify the exact artifact/platform, enforce policies with clear hard gates, record evidence-based decisions, and continuously revalidate. That way Dockerfile, BuildKit, registry, and Docker Compose operate on images of managed origin rather than trusting names or popularity.

## References

- [Docker Docs — Trusted content on Docker Hub](https://docs.docker.com/docker-hub/image-library/trusted-content/): trusted content programs and publisher indicators on Docker Hub.
- [Docker Official Images — definition sources and metadata](https://github.com/docker-library/official-images): definition files, maintenance info, and source links for many Docker Official Images.
- [Docker Docs — Building best practices](https://docs.docker.com/build/building/best-practices/): pinning base images/digests and build management.
- [Docker Docs — Docker Scout](https://docs.docker.com/scout/): checking components, risks, and supply-chain policies per tool/support scope.
- [OCI Image Specification](https://github.com/opencontainers/image-spec) and [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec): manifest/index, artifact representation, and distribution.
- [Sigstore Cosign — Verify signatures](https://docs.sigstore.dev/cosign/verifying/verify/): verifying signatures by key or certificate identity under the chosen model.
- [Notary Project](https://notaryproject.dev/docs/): OCI signing tools and model with Notation.
- [SLSA](https://slsa.dev/): framework for protecting supply chains and build provenance.
- [SPDX](https://spdx.dev/) and [CycloneDX](https://cyclonedx.org/): SBOM standards.
- [Docker Docs — Compose file reference](https://docs.docker.com/reference/compose-file/services/): configuring image references and service runtime hardening.

Registry features, badges, and signature/attestation storage mechanisms may change across platforms, Docker/Buildx versions, and signing schemes. For real systems, follow the documentation version for your vendor and **verify against the exact approved digest, platform, repository, and identity**, rather than inferring trustworthiness from an image name alone.
