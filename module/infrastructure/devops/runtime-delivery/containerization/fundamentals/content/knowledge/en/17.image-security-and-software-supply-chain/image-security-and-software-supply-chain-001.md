# Selecting Base Image Sources and Evaluating Publisher Trustworthiness

In the **Image Security and Software Supply Chain Fundamentals** chapter, this lesson guides you on how to select a base image from an appropriate source and evaluate the publisher before bringing the image into the build process. A base image is the foundation containing the filesystem, system libraries, runtime, or tools that an application inherits. An unverified choice can introduce outdated packages, malware, insecure configurations, or components of unknown origin into every image built from it.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups; distinguish containers from virtual machines; and practice building, distributing, and running images, as well as managing networking, storage, resources, security, and the deployment lifecycle. Selecting a trustworthy base image helps reduce risk from the start of the supply chain, supports security updates, and establishes a basis for verifying the provenance of the application image.

## Learning Objectives

After this lesson, learners can:

- Explain what role a base image plays in the container image build process.
- Distinguish between official images, vendor-published images, distro images, minimal images, and community images.
- Verify the registry, namespace, repository, and publisher identity.
- Evaluate maintenance history, update policies, support lifecycle, and vulnerability handling.
- Distinguish between tags, digests, digital signatures, SBOMs, and provenance.
- Inspect the manifest, CPU architecture, packages, and metadata of a base image.
- Identify risks such as typosquatting, abandoned images, and images without clear build sources.
- Choose an image based on compatibility, size, diagnostics, and attack surface reduction requirements.
- Establish workflows for approving, digest-pinning, vulnerability scanning, and updating base images.
- Document image source selection decisions for auditing and build reproducibility.

## 1. The Base Image as Part of the Software Supply Chain

A base image is the image used as the starting point in a Dockerfile via the `FROM` instruction. It can provide a minimal operating system, system libraries, a runtime such as Java or Node.js, or an environment pre-configured by a vendor.

Example:

~~~dockerfile
FROM debian:bookworm-slim

WORKDIR /app
COPY app /app/app
CMD ["/app/app"]
~~~

In this example, the Debian image is the foundation on which subsequent layers are built. The packages and libraries present in the base image are carried into the output image unless they are replaced or removed during the build process.

A base image can affect:

- Operating system packages and library versions.
- `libc`, CA certificates, timezone data, and system tools.
- The runtime and package manager.
- The default user, file permissions, and initialization configuration.
- CPU architectures and platform variants.
- The number of vulnerabilities detected by a scanner.
- The ability to receive patches and the support duration.
- Image size, pull time, and attack surface.
- Build reproducibility and traceability.

If the base image is untrustworthy, having clean application source code is not enough to guarantee the final image is secure. An image's supply chain also includes the registry, build process, upstream packages, entities with publishing permissions, and distribution mechanisms.

~~~mermaid
flowchart TD
    A["Base image publisher"] --> B["Registry / repository"]
    B --> C["Base image by digest"]
    C --> D["Dockerfile and build pipeline"]
    D --> E["Application image"]
    E --> F["Internal registry"]
    F --> G["Deployment runtime"]
    H["Signatures, SBOM, provenance"] -. "Verification evidence" .-> C
    H -.-> E
~~~

Choosing a base image is a decision about provenance, maintenance, and verifiability—not merely choosing a small operating system.

## 2. Distinguishing Base Image Sources

Registries can host many types of images with varying levels of governance and maintenance responsibility. A display name or location on a registry does not by itself prove an image was published by the organization a user assumes.

| Source Group | Characteristics | When to Consider | What to Verify |
|---|---|---|---|
| Registry official image | Images curated and maintained by an official images program together with the community or upstream maintainers | Common runtimes, distros, and software | Description page, maintainers, update process, build source |
| Vendor/provider image | Published by the organization that develops the product or platform | Commercial runtimes, databases, middleware, agents | Official domain, support policy, signatures, advisories |
| Distro-maintained image | Tied to a distribution's release cycle and package repository | Applications needing a familiar package ecosystem | Distro version, lifecycle, package sources, security updates |
| Minimal/distroless image | Contains only components needed to run the application | Production environments needing fewer unnecessary packages and tools | Publishing source, libc, CA bundle, debug workflow |
| Community image | Published by an independent individual or group | Labs, experimentation, or when no other option exists | Maintainer identity, activity, build contents, supply chain risk |
| Internal image | Built or mirrored internally by the organization | Platform standardization and release control | Pipeline, publish permissions, provenance, patching workflow |

### Official Images Do Not Mean Every Image Is Developed by the Registry

The Docker Official Images program has a process for curating and maintaining metadata/build definitions for many popular images. Having an image in this program is a signal of governance, but it does not mean Docker directly writes or takes responsibility for all software inside the image. Many images are maintained by the upstream project or associated maintainer groups.

Check the repository description and links to the original project to know who actually maintains the software. Official status is a signal worth considering, not a certification that an image has zero vulnerabilities or meets every policy.

### A Verified Publisher Badge Is Also Only a Signal

Some registries display badges such as verified publisher, partner, or organization verification status. Badge names and processes depend on the platform and may change over time. A badge helps identify the publishing account, but it does not prove the image is free of malware, free of CVEs, or built securely.

When you see a badge, check:

- Which program the badge belongs to and what it verifies.
- Whether the organization on the badge matches the vendor you intend to use.
- Whether the repository is linked from the vendor's official website or documentation.
- Whether the digest being pulled has a valid signature or attestation.
- Whether the image is updated and supported for the duration of deployment.

## 3. Verifying the Exact Registry, Namespace, and Repository

Before pulling, you must identify the full image name. An image reference can take the form:

~~~text
registry.example.com/team/runtime:version
~~~

Components:

- **Registry:** the server hosting the image.
- **Namespace or organization:** the account/group owning the repository.
- **Repository:** the image or product name.
- **Tag:** a label referencing a version or variant.

If the registry is omitted, Docker usually uses the default registry configured by the client, typically Docker Hub. Therefore, a short name might not point to the source the user expects.

Example:

~~~bash
docker pull nginx:1.27
docker pull docker.io/library/nginx:1.27
docker pull registry.example.com/platform/nginx:1.27
~~~

The first two references merely illustrate explicitly writing the default namespace; the third reference is a private registry. Never replace a registry name in deployment documentation with a look-alike name or an unconfirmed hostname.

### Checking the Official Path from the Publisher

A source verification workflow:

1. Open the official website or documentation of the project/vendor.
2. Locate the container installation instructions published by the organization itself.
3. Cross-check the registry hostname, organization, and repository.
4. Check the backlink from the registry page to the official website or source repository.
5. Verify the image name, tags, and supported architectures.
6. Record the verified reference source in internal documentation.

Do not search for an image solely by product name and pick the first result. Attackers can create look-alike repositories adding words like `official`, `stable`, or `secure` to cause confusion.

### Typosquatting Risks

Typosquatting is registering a name similar to a legitimate one so users mistype or mistakenly select it. For example, a repository might swap one character, add a hyphen, or use a namespace closely resembling a real organization.

Signs to check:

- Does the namespace differ by one character from the official account?
- Is the repository linked from the vendor's website?
- Does the publisher have appropriate history and activity?
- Does the description use brand logos/names without proof of affiliation?
- Does the image request unusual permissions, use a strange entrypoint, or download scripts from unrelated domains?

Never test-run an image from an unknown source in an environment with real credentials or access to real data. If analysis is required, use an isolated environment without granting secrets, the Docker socket, or sensitive volumes.

## 4. Evaluating Publisher Identity and Accountability

A publisher's trustworthiness must be evaluated across multiple dimensions. A long-standing account or high download count is not enough to prove a secure release process.

### Verifiable Identity

Check whether the organization or maintainer has:

- An official website and contact information.
- A source repository linked from the website or documentation.
- A release policy and security notification channel.
- A signing key identity or OIDC identity used to sign artifacts.
- Release history consistent with the project.
- A process for receiving vulnerability reports.

For community projects, check whether maintainers are active and governance processes are transparent. A project with many contributors but no clear review or release process still carries risk.

### Maintenance Responsibility

A trustworthy publisher needs practices for handling:

- Updating packages when upstream patches are released.
- Publishing release notes or changelogs.
- Announcing breaking changes.
- Supporting stated architectures and platforms.
- Addressing CVEs based on impact severity.
- Marking end-of-life images or distros.
- Removing or replacing unsupported tags according to a clear policy.

An image with a long history that has not updated packages in a long time can be riskier than a newer image from a transparent maintainer.

## 5. Checking Lifecycle and Update Policies

A base image is tied to the lifecycle of its distro, runtime, or product. You need to know which version the image is based on, how long upstream supports it, and whether the publisher continues to rebuild the image when patches arrive.

Questions to answer:

- Which version is the base distro or runtime using?
- Is that version still within its support window?
- Through which channel are security updates released?
- Does the vendor backport patches to older branches?
- Does the image have a regular release schedule?
- Are notices issued when a tag is deprecated or moved to a new version?
- How long does it take from an upstream advisory to a patched image?
- Is there a process to replace the base image before the EOL date?

Do not equate an older package version with an unpatched package. Some distros backport security fixes without changing the upstream version in the way a simple scanner expects. Read the publisher's advisories and package metadata to evaluate.

Conversely, a new tag does not guarantee every package is new or patched. Inspect the SBOM, package inventory, and corresponding advisories.

### EOL and the Risk of Continued Use

When a distro or runtime reaches end of life, new vulnerabilities may no longer be patched. If an image is based on an EOL branch, you need a plan to upgrade or migrate to a supported source.

Do not keep an old base image solely because the application depends on an outdated library without documenting the risk. Identify the blocking dependency, test compatibility, and establish an upgrade roadmap with a deadline.

## 6. Choosing a Base Image Type Based on Application Needs

Smaller images generally have fewer packages and tools, but they are not automatically more secure. You must balance size, compatibility, updatability, debugging capability, and support level.

| Base Type | Advantages | Limitations to Consider |
|---|---|---|
| Full distro | Many packages, shell, and debugging tools | Larger attack surface and size |
| Slim/minimal distro | Fewer packages while keeping the familiar distro ecosystem | May lack tools or libraries expected by the application |
| Alpine/musl-based | Small size, lightweight package manager | ABI compatibility differs from glibc; requires testing native dependencies |
| Distroless | Minimal unnecessary runtime components, typically no shell/package manager | Harder to debug; requires a dedicated debugging workflow |
| Scratch | No userland base | Suitable only for self-contained apps with all needed runtimes/libraries |
| Vendor runtime image | Designed for a specific runtime or product | Dependent on vendor support schedule and packaging choices |

### Full and Slim Distros

Full distros can be convenient for building or debugging. Production runtimes usually do not need compilers, package managers, shells, and documentation. Multi-stage builds let you use a full image in the build stage and then copy artifacts into a smaller runtime image.

### Alpine and libc Compatibility

Alpine typically uses `musl` libc, whereas many Linux binaries are built for `glibc`. Applications with native modules, third-party binaries, or closed libraries might not run directly on Alpine.

Do not choose Alpine just because the image is small. Test all dependencies, DNS/TLS, timezone, locale, and runtime behavior on the exact target architecture.

### Distroless

Distroless images remove many unnecessary OS tools such as shells and package managers. This reduces the number of exploitable components and keeps the image lean. However, lacking a shell makes `exec` debugging unsuitable; you need logs, metrics, tracing, ephemeral debug containers, or a separate controlled debug image.

### Scratch

Scratch is an empty base. It suits static binaries or applications that bundle all dependencies. Applications may still need CA certificates, timezone data, DNS resolver configuration, or runtime libraries. Verify required binaries and files rather than assuming `scratch` will supply them.

## 7. Evaluating Image Contents Before Approval

After verifying the source, inspect the actual image. Metadata and manifests show what the image contains and which platforms it supports.

Pull the image from the verified source:

~~~bash
docker pull registry.example.com/vendor/runtime:8.4
~~~

Inspect metadata:

~~~bash
docker image inspect registry.example.com/vendor/runtime:8.4
~~~

View observable layers and build commands:

~~~bash
docker history --no-trunc registry.example.com/vendor/runtime:8.4
~~~

Inspect manifest and platforms:

~~~bash
docker manifest inspect registry.example.com/vendor/runtime:8.4
~~~

These commands help inspect configuration, layer history, and manifests. They do not prove the publisher is genuine or that the image contains no malware.

When reading metadata, pay attention to:

- Default User and WorkingDir.
- Entrypoint and Cmd.
- Default environment variables.
- Exposed ports.
- Labels and source/revision metadata.
- Architecture and OS.
- Layer sizes and package installation commands.
- File set, package inventory, and startup scripts.

An image running as root is not necessarily malicious, but production should evaluate whether it can run as a non-privileged user. An entrypoint that downloads a script from the Internet on every container startup requires close scrutiny because the content can change after the image has been pulled.

## 8. Tags and Digests: Stability of Image References

A tag is a human-readable name such as `8.4`, `8.4-slim`, or `stable`. A registry can move a tag to a different manifest when the publisher updates the image. Therefore, a tag is not an immutable identifier.

A digest is a hash of the manifest or artifact content in the registry, typically formatted as:

~~~text
registry.example.com/vendor/runtime@sha256:0123456789abcdef...
~~~

Pull by digest:

~~~bash
docker pull registry.example.com/vendor/runtime@sha256:<digest>
~~~

Use a digest in a Dockerfile:

~~~dockerfile
FROM registry.example.com/vendor/runtime@sha256:<approved-digest>
~~~

Benefits of digest pinning:

- Builds reference the exact approved content.
- Prevents a tag from silently moving between two builds.
- Makes it easy to match SBOMs, scan results, and signatures to a specific artifact.
- Allows reproducing the same inputs while the registry still serves the manifest and layers.

### A Digest Does Not Prove the Publisher Is Trustworthy

A digest proves that the referenced content matches a hash identifier. It does not state who created the image, who published it, or whether the image is safe. An attacker can still publish a malicious image with a valid digest.

To verify provenance, combine the digest with a signature and the publisher's identity/attestation. You must also verify that the signature is bound to the exact digest in use.

### Multi-platform Manifests

A tag can point to a manifest list/index containing multiple platforms such as `linux/amd64` and `linux/arm64`. The index digest represents the set of platform manifests; each platform has its own manifest and digest.

When deploying across multiple architectures, verify the index and platform-specific images as supported by your registry and tooling. Do not compare two digests at different levels and conclude the image changed if one is an index and the other is a child manifest.

## 9. Verifying Digital Signatures of an Image

Digital signatures bind an artifact to an identity or signing key. The verification process needs to check both the signature and the trust policy.

A signature can prove:

- The signed content matches the digest.
- The signer or signing workload is authorized by policy.
- The artifact has not been modified since signing.
- The identity, certificate, or public key matches an approved source.

A signature does not prove the code has no bugs or that the publisher has not been compromised. If a legitimate pipeline is compromised, it can still sign a malicious image.

### Cosign

Cosign is a tool in the Sigstore ecosystem for signing and verifying container images and related artifacts. With keyless signing, the verifier must constrain the expected identity and OIDC issuer, rather than merely running verify and trusting any valid signature.

Example of verifying an image by digest with a specific identity policy:

~~~bash
cosign verify \
  --certificate-identity "release@example.org" \
  --certificate-oidc-issuer "https://issuer.example.org" \
  registry.example.com/vendor/runtime@sha256:<digest>
~~~

The identity and issuer values above are placeholders. You must obtain official values from the publisher's signing policy. If the vendor signs with a key pair, verify using a public key distributed via a trusted channel with proper key lifecycle management.

### Notation

Notation is a tool for signing and verifying artifacts in the Notary Project/OCI ecosystem. Verification requires an appropriate trust store and trust policy.

~~~bash
notation verify registry.example.com/vendor/runtime@sha256:<digest>
~~~

This command is only meaningful when the environment has a properly configured trust policy for the registry, signer, and certificates. Do not use an overly broad trust policy that accepts any signer or any registry.

### Never Skip Signer Identity

When verifying a signature, check:

- Is the signature bound to the digest being used?
- Does the certificate/public key belong to the expected organization?
- Does the keyless identity match the repository, workflow, and issuer?
- Are the signing timestamp and transparency evidence valid per policy?
- Are the trust root and certificate chain securely managed?
- Does the policy restrict signers by repository/environment?

## 10. SBOM: Knowing Which Components Are Inside an Image

An SBOM (Software Bill of Materials) is an inventory of software components in an artifact. An SBOM helps identify packages, versions, dependency relationships, and licenses to assess impact when vulnerabilities arise.

A useful SBOM should:

- Be bound to the exact image digest.
- Use a standard format such as SPDX or CycloneDX.
- List OS packages and application dependencies when supported by the tool.
- Record versions, package URLs, or equivalent identifiers.
- Include metadata on the tool and creation timestamp.
- Be stored alongside the artifact or in a provenance management system.

You can use a tool like Syft to generate an SBOM from an image:

~~~bash
syft registry.example.com/vendor/runtime@sha256:<digest> -o cyclonedx-json
~~~

Exact syntax and output types depend on the tool version. You can use a scanner or registry platform approved by the organization to generate and store SBOMs.

An SBOM does not assess severity on its own. It answers "which packages are in the image?"; scanners and advisories answer "which vulnerabilities affect those packages?". An SBOM may also miss statically embedded components or binaries lacking metadata.

## 11. Provenance and the Build Process

Provenance describes the origin and how an artifact was created. For a container image, useful provenance can record:

- Source repository and commit.
- Builder identity and build platform.
- Build workflow or pipeline.
- Build parameters and input materials.
- Base image digest.
- Build timestamp.
- Output artifact digest.
- Relationships between source, build, and output.

A signed provenance attestation attached to an image lets a verifier check whether the image was built by an approved pipeline.

~~~mermaid
flowchart LR
    A["Source commit"] --> B["Identified CI builder"]
    C["Base image digest"] --> B
    D["Dependency lockfiles"] --> B
    B --> E["Image digest"]
    B --> F["Provenance attestation"]
    B --> G["SBOM"]
    E --> H["Registry"]
    F --> H
    G --> H
    H --> I["Pre-deploy policy verification"]
~~~

When evaluating a base image, provenance can indicate which source it was built from, which workflow was used, and whether another base image was used. Having only a binary image without source or build information lowers investigability and reproducibility.

Do not confuse self-declared image labels with cryptographically verified provenance. A label can state any arbitrary source repository; an attestation requires a signature and a verification policy.

## 12. Vulnerability Scanning and Risk Assessment

A trusted base image can still contain CVEs. Even a publisher with solid processes cannot guarantee every package is always vulnerability-free. You must scan the image at approval time and continue monitoring after adoption.

You can use a scanner like Trivy:

~~~bash
trivy image registry.example.com/vendor/runtime@sha256:<digest>
~~~

Or use a registry scanner, CI platform scanner, or vulnerability management tool approved by the organization.

When reading scan results, examine:

- Affected package and version.
- CVE and advisory source.
- Severity and CVSS score if available.
- Whether the package is in the runtime path or just an unused tool.
- Whether a patch or replacement version is available.
- Whether the vendor backported a fix.
- Whether known exploits or active exploitation exist.
- Whether the image is deployed in an Internet-exposed environment.
- Whether temporary mitigations exist.

Do not look only at the total CVE count. Two images with the same vulnerability count can carry significantly different risk. A critical vulnerability in a library called directly by the application takes higher priority than an unreachable finding or unused package, though every exception must have evidence and an expiration date.

### Scanners Have Limitations

A scanner may:

- Fail to detect custom-built packages or binaries without metadata.
- Report false positives when a distro backports patches.
- Use an outdated or unrefreshed vulnerability database.
- Fail to evaluate runtime configuration and entrypoint behavior.
- Fail to detect malicious logic in source code or binaries.

Combine scanners with vendor advisories, SBOMs, signatures, provenance, Dockerfile review, and runtime testing.

## 13. Establishing Publisher Evaluation Criteria

An evaluation matrix can standardize decisions. Scores are tools to facilitate discussion, not absolute proof of safety.

| Criterion | Evidence to Look For | Evaluation Question |
|---|---|---|
| Identity | Website, namespace, registry links, signer identity | Can the right organization be verified? |
| Build source | Source repository, Dockerfile, build workflow | Is it clear where the image is built from? |
| Signatures | Signature and trust policy | Can the digest and signer be verified? |
| SBOM | Digest-bound SPDX/CycloneDX | Are the packages and dependencies known? |
| Provenance | Signed attestation | Can source, builder, and base materials be traced? |
| Maintenance | Release notes, commits, update cadence | Is the image actively maintained? |
| Security | Security policy, advisories, CVE response | Is there a vulnerability intake and patching process? |
| Lifecycle | Support matrix, EOL dates | Is the version still supported? |
| Compatibility | Architecture, libc, runtime, test matrix | Does it run the application properly? |
| License | License metadata and distribution terms | Does it align with organizational policy? |
| Support | SLA, support channel, escalation | Who is accountable during an incident? |

### Classifying Evaluation Outcomes

Sources can be classified as:

- **Approved:** identity, digest/signature, maintenance, and policy requirements are met.
- **Conditionally approved:** some evidence is missing, but clear mitigations, an owner, and an expiration date are in place.
- **For testing only:** community source or insufficient evidence; no real data or credentials allowed.
- **Rejected:** unverified publisher, signs of impersonation, unsupported/EOL, or policy violations.

Do not use a single aggregate score to bypass mandatory requirements such as an invalid signature, unverified publisher, or an EOL image.

## 14. Base Image Selection and Approval Workflow

A repeatable workflow:

1. Identify which runtime, `libc`, architecture, and system libraries the application requires.
2. Locate the base image from the official documentation of the project/vendor or distro.
3. Verify the registry, namespace, repository, and publisher.
4. Check release cadence, security policy, and EOL.
5. Select the appropriate variant: full, slim, distroless, or scratch.
6. Pull the image and record the digest along with the platform.
7. Verify the signature and signer identity against the trust policy.
8. Retrieve the SBOM and provenance if available.
9. Scan for vulnerabilities and assess findings by risk level.
10. Inspect default user, entrypoint, packages, labels, and history.
11. Run application compatibility tests and integration tests.
12. Record the approval decision, owner, digest, and review expiration.
13. Pin the digest in the Dockerfile or build configuration.
14. Monitor advisories and establish a periodic update process.

~~~mermaid
flowchart TD
    A["Identify application requirements"] --> B["Find official source"]
    B --> C["Verify publisher and repository"]
    C --> D{"Valid identity?"}
    D -->|No| X["Reject or quarantine"]
    D -->|Yes| E["Check lifecycle and maintenance"]
    E --> F["Pull by tag, record digest"]
    F --> G["Verify signature / provenance"]
    G --> H["SBOM and vulnerability scan"]
    H --> I["Compatibility testing"]
    I --> J{"Meets policy?"}
    J -->|No| X
    J -->|Yes| K["Approve and pin digest"]
    K --> L["Monitor and update periodically"]
~~~

## 15. Using Approved Base Images in a Dockerfile

Example referencing an organization-approved digest:

~~~dockerfile
FROM registry.example.com/platform/jre:21-slim@sha256:<approved-digest>

WORKDIR /app
COPY --chown=10001:10001 app.jar /app/app.jar
USER 10001:10001

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

In this example:

- The registry and namespace point to an approved internal source.
- The tag helps readers identify the version line.
- The digest pins the specific content.
- `COPY` brings only the runnable artifact into the image.
- `USER` runs the application with a non-privileged UID/GID.

The digest in the example is a placeholder and must be replaced with an actual verified digest. When updating a base image, the process must fetch the new digest, verify signatures/SBOM, rescan, and run tests before merging.

### Using Multi-Stage Builds to Separate Build Tools

~~~dockerfile
FROM registry.example.com/platform/maven:3.9-jdk21@sha256:<builder-digest> AS build
WORKDIR /src
COPY pom.xml .
COPY src ./src
RUN mvn -B -DskipTests package

FROM registry.example.com/platform/jre:21-slim@sha256:<runtime-digest>
WORKDIR /app
COPY --from=build --chown=10001:10001 /src/target/app.jar /app/app.jar
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

The builder image contains compilers and build tools; the runtime image contains only the environment needed to run the application. Both base images must undergo source evaluation and digest pinning. Multi-stage builds do not guarantee safe artifacts if dependencies, plugins, or the builder are compromised.

## 16. Updating Base Images While Keeping Builds Controlled

Digest pinning stabilizes builds, but keeping an old digest forever can cause the image to miss security updates. An intentional refresh workflow is needed.

An update cycle:

1. Monitor releases and advisories from the publisher.
2. Identify the new digest within the same supported version line.
3. Re-verify the publisher, signature, and provenance.
4. Retrieve the SBOM and scan for CVEs.
5. Update the digest in the Dockerfile or lock/metadata.
6. Build the new image in CI.
7. Run unit, integration, compatibility, and security tests.
8. Compare package inventories and check for unexpected changes.
9. Sign the output image and store provenance.
10. Deploy canary, monitor metrics/logs, and expand rollout.
11. Retain the ability to roll back to the previously approved digest.

Do not automatically switch from one major version to another just because the `latest` tag changed. Major upgrades require compatibility testing and application support evaluation.

### Automation Still Requires Policy

Dependency or base image update bots can open pull requests when a new digest appears. However, pipelines should only auto-merge when policy verifies the source, signature, vulnerabilities, and tests. Never allow a bot to auto-update to any arbitrary repository or signer just because a tag shares the same name.

## 17. Registry Mirrors and Internal Base Images

Organizations can mirror base images from upstream to an internal registry to:

- Reduce Internet dependency during builds.
- Control which sources are permitted.
- Retain approved images.
- Manage retention and auditing.
- Establish a point to scan and re-sign per internal policy.

Mirroring does not automatically make an image more trustworthy. If you mirror an image of unknown origin, the organization simply copies the risk into its own registry.

A mirroring workflow should:

- Accept only upstream sources on an allowlist.
- Record the upstream registry/repository/digest.
- Verify signatures and provenance before ingestion.
- Scan the image and store its SBOM.
- Preserve the mapping between the upstream digest and internal digest if copying/repacking changes the manifest.
- Sign the internal artifact after approval, if required by policy.
- Avoid overwriting tags already used in production to preserve immutability.
- Restrict push, delete, and tag modification permissions.
- Monitor upstream advisories to refresh the mirror.

If a mirror copies the manifest and layers verbatim, the digest can stay the same. If tools convert, add metadata, or recreate the manifest, the digest may change. Store the mapping and corresponding evidence rather than assuming digests always match.

## 18. Red Flags When Evaluating a Base Image

Halt approval or require further investigation if you encounter these signs:

- Organization or maintainer cannot be identified.
- Registry/repository is not linked by the official website.
- Namespace closely mimics a vendor name without matching.
- `latest` tag is the sole reference, with no versions or digests.
- No release notes, changelog, or update history for a long time.
- Distro or runtime is already EOL.
- No way to receive security advisories.
- Dockerfile or build scripts are not public despite the project claiming transparent builds.
- Image runs scripts downloaded from an unpinned URL at startup.
- Entrypoint performs actions unrelated to the application's purpose.
- Image requests `privileged`, host networking, or mounting the Docker socket without clear justification.
- Invalid signature or incorrect signer identity.
- SBOM/provenance does not match the digest.
- Package inventory contains unexplained components.
- Scan results show critical vulnerabilities with no patch or remediation plan.
- Image lacks required target architectures or has unexpected variants.

A single sign does not always prove an image is malicious, but someone accountable must investigate and document the decision.

## 19. Example Evaluation of Two Options

Suppose a Java API needs JRE 21 on Linux `amd64` and `arm64`. The team is considering two sources:

| Criterion | Option A: Vendor Runtime | Option B: Community Image |
|---|---|---|
| Registry | Linked from vendor documentation | Repository name resembles vendor |
| Publisher | Verifiable organization | Individual maintainer, sparse info |
| Release | Versioned with update schedule | `latest` tag, unclear history |
| Signature | Verifiable identity and policy | No signature found |
| SBOM | Digest-bound SBOM available | None |
| Support | Published version matrix | Lifecycle not stated |
| Platform | Both `amd64` and `arm64` | Only `amd64` observed |
| Initial decision | Enter testing/approval workflow | Do not use for production without verification |

Option A has stronger evidence, yet must still undergo vulnerability scanning, digest inspection, user configuration review, and compatibility checks. Option B must not be approved just because its name resembles the vendor or its size is small.

## 20. Base Image Approval Checklist

- [ ] Identify which runtime, `libc`, architecture, and libraries the application needs.
- [ ] Locate the image from official project/vendor documentation or website.
- [ ] Verify registry hostname, namespace, and repository.
- [ ] Verify publisher and maintainer identities.
- [ ] Treat official/verified badges as a signal, never as sole proof.
- [ ] Inspect source repository, Dockerfile, and build workflow if available.
- [ ] Confirm the distro/runtime version is still supported.
- [ ] Check security policy, advisories, and update cadence.
- [ ] Select full, slim, Alpine, distroless, or scratch based on actual needs.
- [ ] Check ABI, `libc`, CA certificates, timezone, and native dependencies.
- [ ] Pull the image and record its digest and platform.
- [ ] Verify signatures and signer identity per trust policy.
- [ ] Check SBOM and provenance bound to the exact digest.
- [ ] Scan vulnerabilities and document exceptions with owners/expiration dates.
- [ ] Inspect user, entrypoint, environment, labels, and layer history.
- [ ] Pin the digest in the Dockerfile or build configuration.
- [ ] Store approval decision and digest refresh/rotation plan.
- [ ] Monitor CVEs, EOL dates, and publisher changes.

## Common Misconceptions

### An Image with "official" in Its Name Is an Official Image

Repository names are chosen by the publisher. Always verify the registry, namespace, and links from official websites or documentation.

### Verified Publisher Means the Image Has Zero Vulnerabilities

A verification badge usually reflects publisher identity/status under a registry's program. It does not replace scanning, signature verification, and maintenance evaluation.

### Official Images Are Written and Fully Owned by Docker

Many Official Images are maintained by upstream projects or communities following program guidelines. Check the actual maintainers and source.

### A Fixed Version Tag Is Immutable

Tags can be moved. A digest is the content identifier suitable for pinning and matching artifacts.

### A Digest Proves the Image Was Published by the Vendor

A digest identifies content. Verifying the publisher requires signatures, identities, and trust policies.

### The Smallest Image Is Always the Safest

Small images may lack CA certificates, compatible `libc`, timezone data, or diagnostic tools. Size is only one factor; testing and source evaluation are mandatory.

### Distroless or Scratch Is Automatically Secure

Minimal images reduce certain components but do not eliminate vulnerabilities in the application, libraries, or kernel. Sources and update processes still require verification.

### A Zero-CVE Scan Report Means the Image Is Safe

Scanners can miss components, use stale databases, or fail to assess malicious behavior. Combine multiple forms of evidence.

### An Internal Mirror Makes an Image Trustworthy

A mirror only changes the distribution location. Without verifying upstream sources, digests, signatures, and provenance, risks remain.

## Self-Check

1. What components and attributes of an application image are influenced by the base image?
2. How do official images, vendor images, and community images differ in maintenance accountability?
3. Why must you verify the registry, namespace, and repository from official documentation?
4. What does a verified publisher badge prove and what does it not prove?
5. How can typosquatting occur with container images?
6. Why should you check a distro's support lifecycle and security advisories?
7. When should you choose slim, Alpine, distroless, or scratch?
8. How do tags and digests differ when builds need to be reproducible?
9. Does a digest prove publisher identity? What additional evidence is needed?
10. What information must be verified for Cosign or Notation signatures?
11. What two different questions do an SBOM and provenance answer?
12. Why is a zero-CVE scanner report insufficient to approve an image?
13. What provenance information should an internal registry mirror preserve?
14. Outline an approval workflow for a production Java base image, from verifying the publisher to digest pinning and security updates.

By verifying the right source, evaluating publisher accountability, and binding decisions to digests, signatures, SBOMs, and provenance, learners can make evidence-based base image selections and manage supply chain risk from the very first step of the build process.
