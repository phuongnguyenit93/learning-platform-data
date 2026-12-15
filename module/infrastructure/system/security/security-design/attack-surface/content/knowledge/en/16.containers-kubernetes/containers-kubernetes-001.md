# Container image

A container image is an immutable package containing the filesystem and metadata needed to start an application in a container. An image typically includes executables, runtime libraries, dependencies, default configuration files, an entrypoint, and filesystem layers. An image can be built from source code, a base image, and multiple packages; it is then stored in a registry and pulled to runtime environments such as Docker, Kubernetes, or managed container platforms.

**Container image** is a critical asset in the cloud attack surface and software supply chain. If an image contains vulnerabilities, secrets, unnecessary tools, or is built from untrusted sources, the risk can spread to every workload using that image. If the registry, pipeline, or image verification mechanism is compromised, an attacker can introduce malicious content into the production environment without needing to directly exploit a running application.

Secure image management must cover the entire lifecycle: selecting a base image, controlling the build context, writing a Dockerfile, managing dependencies, generating an SBOM and provenance, signing the image, storing it in a registry, scanning for vulnerabilities, approving promotion, verifying at deployment time, and replacing outdated images.

## 1. Container image in container architecture

A container image is the filesystem and metadata template that a container runtime uses to create a container. A running container adds an ephemeral writable layer and runtime state; the underlying image is generally considered immutable.

Related concepts:

- **Image:** a package containing filesystem layers and startup configuration.
- **Layer:** a filesystem change layer referenced in the image manifest.
- **Manifest:** a description of the image configuration and list of layers.
- **Image index/manifest list:** a collection of manifests for multiple architectures or platforms.
- **Digest:** a hash-based content identifier, commonly used to reference an exact image or manifest.
- **Tag:** a human-readable reference name that can be moved to a different digest if the registry allows it.
- **Base image:** the foundational image used by a Dockerfile or build recipe.
- **Registry:** the place where images are stored, distributed, and access-controlled.
- **Build context:** the set of files provided to the builder during the build process.

An image can be shared across multiple workloads. This enables consistent deployment, but also gives a single flaw in the image a wide blast radius. It is necessary to know which image is being used where, which digest is deployed, and which owner is responsible for updates.

### 1.1. Image vs. container

| Attribute | Container image | Running container |
|---|---|---|
| Role | Template to create a container | Process and execution environment |
| Filesystem | Immutable layers | Image layers plus writable layer |
| Configuration | Entrypoint, command, default user, metadata | Can be overridden at runtime |
| Secret | Should not contain environment secrets | Can be injected from a secret manager |
| Privileges | May define a default USER | Runtime can override user, capabilities, and security context |
| Network | Does not independently determine runtime networking | Attached to a network per runtime configuration |

Image security does not replace runtime security. A clean image can still run as root, with overly broad host mounts, or with weak network policies. Conversely, runtime hardening cannot fix secrets or vulnerabilities already packaged into the image.

## 2. Image structure and lifecycle

A typical flow:

~~~mermaid
flowchart LR
  source["Source repository"] --> build["Trusted build system"]
  base["Approved base image"] --> build
  deps["Dependencies"] --> build
  build --> artifact["Image + SBOM + provenance"]
  artifact --> sign["Sign / attest"]
  sign --> registry["Private registry"]
  registry --> scan["Policy and vulnerability checks"]
  scan --> promote["Approved promotion"]
  promote --> deploy["Kubernetes / container runtime"]
  deploy --> monitor["Runtime inventory and monitoring"]
  monitor --> rebuild["Patch and rebuild"]
  rebuild --> build
~~~

Each stage has its own trust boundary:

- The source repository can be altered by unsafe commits or dependencies.
- The builder can be compromised or receive untrusted build inputs.
- The registry can have tags modified, images deleted, or pull/push permissions misconfigured.
- The signing system can have keys exposed or be used to sign out-of-policy images.
- The deployment controller can run unapproved images.
- The runtime can continue running an old image even after a new image has been released.

Therefore, scanning the image only at the end of the pipeline is not sufficient. Origin, integrity, and permissions must be verified at every step.

## 3. Selecting a base image

The base image determines most of the initial filesystem, operating system, packages, libraries, and tools of an image. An inappropriate base image can introduce many vulnerabilities or unnecessary components.

### 3.1. Base image selection criteria

- Maintained and still within its support period.
- Comes from a trusted publisher source.
- Has a clear update schedule and vulnerability advisory process.
- Supports the required CPU architecture and runtime.
- Has an appropriate size and package set.
- Has signatures or origin verification mechanisms when supported by the provider.
- Supports package inventory and SBOM generation.
- Complies with the organization's legal, licensing, and operational requirements.

Do not choose an image solely because it is the smallest. A very small image that is unmaintained, lacks patches, or has no proof of origin can pose greater risk than a well-managed minimal image.

### 3.2. Pinning digests instead of using tags alone

Tags like `latest`, `stable`, or `1.2` are convenient for humans, but they can point to different content over time. If a build or deployment references only a mutable tag, the same configuration may pull different images at different times.

Recommendations:

- Pin the base image using a verified digest.
- Include the tag for readability if needed, but use the digest to identify the content.
- Intentionally update the digest when releasing patches.
- Inspect the image index and manifest according to the deployed architecture.
- Record the digest of the final image in release metadata.

Pinning a digest helps reproduce the exact referenced content, but it does not by itself prove the image is secure. Publisher, signatures, provenance, and vulnerability status must still be verified.

### 3.3. Minimal and distroless images

Minimal images reduce the number of packages, binaries, and tools that can be exploited. Distroless images typically omit shells, package managers, and administrative tools not required at runtime.

Benefits:

- Reduces filesystem attack surface.
- Reduces the number of packages that must be tracked and patched.
- Reduces the ability for an attacker to use built-in tools after compromise.
- Makes explicit which components the application needs to run.

Trade-offs:

- Harder to debug directly inside the container.
- Requires external observation, profiling, and diagnostic workflows outside the image.
- Some applications require system libraries or CA certificates to be explicitly included.
- Compatibility with entrypoint, locale, timezone, and user must be tested.

Do not add a shell or package manager to a production image merely for operational convenience. Use an ephemeral debug container or a controlled diagnostic process instead.

## 4. Secure Dockerfiles and build recipes

A Dockerfile or build recipe is code capable of executing commands, downloading dependencies, copying files, and creating filesystem layers. It must be reviewed like source code with the power to impact the supply chain.

### 4.1. Key instructions

| Instruction | Purpose | Review points |
|---|---|---|
| FROM | Select base image | Publisher, digest, platform, and support status |
| WORKDIR | Set working directory | Do not use a directory with unintended write permissions |
| COPY/ADD | Bring files into the image | Copy only necessary files; avoid secrets and untrusted build artifacts |
| RUN | Execute commands during build | Package sources, scripts, and network access |
| ARG | Accept build-time values | Do not use as a mechanism to pass secrets |
| ENV | Set default environment variables | Do not store credentials or sensitive data |
| USER | Set default user | Use an unprivileged user whenever possible |
| ENTRYPOINT/CMD | Define the program to run | Fixed executable, explicit arguments |
| EXPOSE | Port metadata | Does not replace network policy or firewall |
| HEALTHCHECK | Declare health check | Do not expose admin endpoints or secrets |

### 4.2. Running applications as an unprivileged user

If an image does not declare `USER`, some environments may run the container as root by default. Root inside a container is not always equivalent to host root, but it can increase impact if the container has capabilities, mounts, or runtime misconfigurations.

Recommendations:

- Create a dedicated user/group for the application.
- Use a stable UID/GID that does not require administrative privileges.
- Grant write permissions only to directories the application genuinely needs.
- Set minimal file and directory permissions.
- Avoid running package managers or build tools in the runtime image.
- Verify that the entrypoint does not escalate privileges or switch to root.

### 4.3. Multi-stage builds

Multi-stage builds separate the compilation environment from the production runtime image. Compilers, SDKs, package managers, and test tools stay in the build stage; the runtime stage receives only the required artifacts.

Illustrative Dockerfile example:

~~~dockerfile
FROM approved-builder@sha256:REPLACE_WITH_VERIFIED_DIGEST AS build
WORKDIR /src
COPY dependency-manifests ./
RUN install-dependencies-from-approved-sources
COPY source/ ./source/
RUN build-application

FROM approved-runtime@sha256:REPLACE_WITH_VERIFIED_DIGEST AS runtime
WORKDIR /app
COPY --from=build --chown=10001:10001 /src/output/ ./
USER 10001:10001
ENTRYPOINT ["/app/service"]
~~~

The image names and commands above are placeholders illustrating structure and must be replaced with the project's actual builder, runtime, and commands. Multi-stage builds do not automatically guarantee artifact security; the build stage, dependencies, and outputs must still be controlled.

### 4.4. Avoiding non-deterministic build commands

Commands that download scripts from the Internet and immediately execute them inside `RUN` can make builds depend on externally changing content. If upstream is compromised or a tag is changed, the image may contain unexpected code.

Recommendations:

- Use approved package repositories.
- Pin dependency versions and verify checksums/signatures per ecosystem.
- Avoid downloading executables from uncontrolled URLs.
- Review installation scripts and build plugins.
- Restrict builder network access.
- Retain build logs and provenance.

## 5. Build context and .dockerignore

The build context is the set of files accessible to the builder during a build. If the context contains secrets, credentials, internal source, temporary files, or unnecessary artifacts, they can accidentally be copied into the image or accessed by a build step.

### 5.1. Restricting the build context

- Send only the directories and files needed for the build.
- Use `.dockerignore` to exclude secrets, local environment files, Git metadata, caches, test outputs, and temporary files.
- Do not build from a broad root directory unless necessary.
- Inspect the context before running the pipeline.
- Avoid placing credential files in the runner workspace.
- Do not `COPY` the entire context if only specific paths are needed.

Illustrative `.dockerignore` example:

~~~text
.git
.env
.env.*
*.pem
*.key
secrets/
credentials/
node_modules/
coverage/
tmp/
dist/
~~~

The list must be tailored to the project. Do not exclude files needed for building or testing; verify the actual resulting context.

### 5.2. COPY and ADD

`COPY` is generally more predictable for bringing files into an image. `ADD` has additional behaviors depending on the builder, so use it only when needed and when you understand how it handles the source. Do not use archives or external URLs as `ADD` sources without controls.

Avoid copying:

- `.env` files and credentials.
- SSH keys, signing keys, and cloud credentials.
- Logs, dumps, and test data containing real information.
- Unnecessary repository metadata.
- Build caches and toolchains not needed at runtime.

### 5.3. Inspecting layers

Deleting a file in a later layer does not mean the data disappears from an earlier layer. If a secret was ever copied via `COPY` or written in `RUN`, removing it in a subsequent instruction may not eliminate the secret from image history or layer contents.

Therefore:

- Do not write a secret and delete it in a later step.
- Avoid storing temporary data or unnecessary source in layers.
- Keep layers few and clearly purposed.
- Use multi-stage builds so build artifacts are not carried into runtime.
- Inspect image history and filesystem contents.

If a secret has entered a layer, treat that image as having exposed the secret: revoke/rotate the credential, build a new image from a clean source, and delete or restrict distribution of the old image according to procedure. Do not simply add an `rm` command to fix it.

## 6. Managing secrets during build

Secrets are often needed to fetch private dependencies, sign artifacts, or access registries. Putting secrets into `ARG`, `ENV`, Dockerfiles, source code, or build logs can expose credentials.

### 6.1. Insecure ways of passing secrets

- Putting tokens in `ARG` or `ENV`.
- Writing passwords in a `RUN` command.
- Copying `.npmrc`, `.pypirc`, `.netrc`, or credential files into the image.
- Passing secrets via command-line arguments that may be logged.
- Printing environment variables or package configurations while debugging.
- Leaving secrets in build caches or intermediate artifacts.

### 6.2. Build secret mounts

Use the builder's secret mount mechanism when supported, such as BuildKit secret mounts. The secret is provided only to the build step that needs it and is not stored in default layers when used properly.

Still required:

- Restrict which steps can read the secret.
- Use tokens with minimal permissions and lifetime.
- Do not print secret contents.
- Ensure build scripts do not copy secrets into outputs.
- Check caches and logs.
- Revoke the secret if exposure is suspected.

### 6.3. Signing keys

Signing keys used to sign images or attestations are high-value assets. Do not store private keys in images, repositories, or shared runners. Prefer a key management service, HSM, or identity- and OIDC-based keyless signing when appropriate.

The signing policy must define who is allowed to sign, which pipelines can sign, which artifact types are signed, and how trust is revoked if a key or identity is compromised.

## 7. Dependency and package hygiene

An image may contain OS packages, language libraries, binaries, runtimes, fonts, codecs, and plugins. Each dependency can add vulnerabilities, license obligations, and supply sources that must be trusted.

### 7.1. Dependency management

- Pin direct and transitive dependency versions when supported by the ecosystem.
- Use reviewed lockfiles.
- Verify packages come from approved registries or repositories.
- Avoid unmaintained dependencies.
- Remove unused packages.
- Control post-install scripts and plugins.
- Watch for duplicate package names or unofficial sources.
- Review dependency changes in pull requests.

### 7.2. Dependency confusion and typosquatting

A build may accidentally fetch a public package with the same name as an internal package or a package with a closely similar name. If registry configuration is unclear, an external package may be prioritized or replace the intended dependency.

Controls:

- Configure scopes and internal registries explicitly.
- Do not arbitrarily mix public and private sources.
- Use controlled namespaces and package naming.
- Verify package publishers and origins.
- Track lockfiles and package provenance.
- Protect publish tokens and registry write permissions.

### 7.3. Package managers and build tools

Package managers, compilers, and build tools are only needed in the build stage if the runtime does not use them. Separating them from the runtime image reduces the attack surface and prevents an attacker from having ready-made tools to install additional packages or modify the filesystem after compromising a container.

## 8. Image layers, metadata, and filesystem

### 8.1. Immutable layers

Each layer can contain added, modified, or deleted files. Layers are combined to form the filesystem visible when a container runs. A file deleted in a newer layer may still exist in an older layer.

Therefore:

- Do not write a secret and delete it in a later step.
- Avoid storing temporary data or unnecessary source in layers.
- Keep layers few and clearly purposed.
- Use multi-stage builds so build artifacts are not carried into runtime.
- Inspect image history and filesystem contents.

### 8.2. Image configuration

Image metadata may contain:

- Entrypoint and command.
- User and working directory.
- Environment defaults.
- Exposed port metadata.
- Labels, annotations, and build metadata.
- Healthcheck.

Do not put passwords, tokens, URLs with credentials, or sensitive information into labels or metadata. Metadata can be viewed by anyone with permission to pull or inspect the image.

### 8.3. File permissions

Inspect file owners, groups, and modes inside the image. Do not leave critical binaries or scripts writable by the application user unless necessary. Do not leave `PATH` directories writable by untrusted users. Grant executable permissions only to files that need to run.

## 9. OCI format, digests, and integrity

The OCI image specification defines how to package and distribute images using manifests, configs, and layers. A digest is a content identifier that helps pinpoint an exact artifact.

### 9.1. Tags and digests

Tags help humans read and manage releases, but they can be moved. A digest is tied to specific content and is suitable for verifiable deployments.

Recommendations:

- Record the digest in deployment manifests.
- Do not use `latest` for production.
- Protect release tags against overwriting.
- Verify the digest before and after promotion.
- Explicitly specify the platform/architecture of the image index.
- Store the mapping between source commit, build run, tag, and digest.

### 9.2. Multi-architecture images

A tag can point to an image index containing multiple manifests for `amd64`, `arm64`, or other architectures. Verify that all deployed platforms are built and checked under the same policy.

Do not scan only one architecture and assume the other manifests are equivalent. Registries and deployment runtimes can select manifests based on node architecture.

## 10. SBOM and image vulnerability scanning

An SBOM (Software Bill of Materials) is a list of software components inside an artifact. An SBOM helps identify packages and versions present in an image, supporting vulnerability management, license review, and incident response.

### 10.1. SBOM contents

An SBOM can record:

- Package and component names.
- Versions and package URLs (purl) when available.
- Supplier or publisher.
- Dependency relationships.
- Licenses.
- Component hashes or identifiers.
- Tool and timestamp of SBOM generation.
- The image digest that the SBOM describes.

Common formats include SPDX and CycloneDX. The SBOM must be bound to the exact digest; an SBOM without a trustworthy link to the artifact may be misapplied.

### 10.2. Vulnerability scanning

Scanners can compare packages in an image against vulnerability databases. Findings should be evaluated based on:

- CVE or advisory.
- Actual package version.
- Whether it is affected in the current configuration.
- Whether the package is loaded or used.
- Whether known exploits or signs of exploitation exist.
- Workload exposure and privileges.
- Whether a patch or mitigation is available.

Scanners can miss components, misidentify packages, or report inapplicable findings. CVE count should not be treated as the sole measure of risk.

### 10.3. Multi-point scanning

Scanning at build time helps block problematic images before release. Periodic registry scanning and runtime inventory checks help detect newly disclosed CVEs after an image has been deployed.

An image with zero findings at build time can become vulnerable when a new advisory appears. It is necessary to know which digests are running and which workloads require rebuilding or redeploying.

### 10.4. Risk-based policy

Define release criteria:

- Block critical, exploitable vulnerabilities that have an appropriate patch.
- Have an exception process with an owner, justification, mitigations, and an expiration date.
- Do not use permanent exceptions or apply wildcard exceptions across the entire registry.
- Account for EOL packages and unmaintained images.
- Verify the image contains no secrets or sensitive data.

## 11. Provenance, attestation, and image signing

An image needs evidence of origin: which repository it was built from, which commit, which builder, which workflow, which dependencies, and by which process.

### 11.1. Provenance

Build provenance can describe:

- Source repository and revision.
- Builder identity and build service.
- Build parameters and recipe.
- Dependency materials.
- Time and build run.
- Output artifact digest.
- Relationship between source, build, and artifact.

Provenance helps verify whether an image was produced from an approved source and pipeline. Having a provenance file alone is not enough; consumers must verify the signature, issuer, subject, and policy.

### 11.2. Image signing

Signatures help verify that an artifact was signed by a trusted identity or key and that its contents have not been modified since signing.

Define:

- Which identities or keys are authorized to sign.
- Which artifacts and digests are signed.
- At which pipeline stage signing occurs.
- How keys are stored and protected.
- How signatures are verified before deployment.
- How trust is revoked if a key or signer is compromised.

A valid signature only proves the artifact was signed by a trusted signer under that mechanism; it does not prove the code is vulnerability-free. Signatures, provenance, SBOMs, scans, and policies must be combined.

### 11.3. Admission verification

In Kubernetes or a deployment platform, an admission policy can require images to:

- Come from an allowed registry.
- Be referenced by digest.
- Have a valid signature.
- Have provenance from an approved builder.
- Have an SBOM or scan result compliant with policy.
- Not violate policies on base images, users, or packages.

Policies should fail closed for sensitive workloads and have an explicit exception process. Test cases should include missing attestations, invalid signatures, and untrusted signers.

## 12. Registry security

The registry is the storage and distribution repository for images. If the registry is compromised, an attacker can swap artifacts, overwrite tags, read internal images, or delete releases.

### 12.1. Authentication and authorization

- Require authentication for push and pull as appropriate for the registry scope.
- Separate read, write, delete, and administration permissions.
- Use distinct identities for CI builders, release pipelines, and workloads.
- Restrict push permissions to production repositories.
- Do not share a single registry credential across all teams.
- Prefer short-lived credentials and workload identity.
- Protect tokens and pull secrets.

### 12.2. Protecting tags and artifacts

- Enable immutable tags for releases if supported by the registry.
- Do not allow regular users to delete released digests.
- Separate repositories by environment or trust level.
- Use an approval-gated promotion workflow.
- Log pushes, pulls, deletes, and permission changes.
- Control replication across registries.
- Maintain backups and retention for critical artifacts.

### 12.3. Public registries and external sources

Do not arbitrarily pull images from public registries into production. Use an allowlist of verified namespaces, publishers, or repositories. Approved images can be mirrored into a private registry to manage availability, scanning, and policy.

Mirroring does not automatically verify origin. Preserve original digests, signatures, and provenance, or generate internal attestations after verification.

## 13. CI/CD and build systems

The builder is a sensitive part of the supply chain because it has access to source, dependencies, secrets, and produces deployed artifacts.

### 13.1. Protecting build runners

- Use isolated or ephemeral runners for sensitive jobs.
- Separate untrusted pull request builds from jobs with production secrets.
- Do not share workspaces across jobs with different trust levels.
- Restrict network egress and registry access.
- Do not mount the Docker socket or broad host filesystem into untrusted jobs.
- Keep builders, plugins, and actions updated.
- Protect tokens and signing identities.
- Retain immutable logs and provenance per policy.

### 13.2. Build caches

Build caches speed up builds, but they can contain artifacts or sensitive data. If caches are shared across projects or trust domains, data or build outputs can be accessed out of scope.

Requirements:

- Isolate caches by repository, branch, or trust domain.
- Do not place secrets into caches.
- Verify cache sources and write permissions.
- Avoid using caches from untrusted jobs for production releases.
- Maintain an invalidation procedure when cache poisoning is suspected.

### 13.3. Reproducible and hermetic builds

Reproducible builds help produce the same artifact from the same source and defined conditions. Hermetic builds restrict external dependencies outside the declared environment.

Measures:

- Pin base images and dependencies.
- Lock toolchain versions.
- Control network fetches.
- Record build parameters and source revisions.
- Avoid timestamps or uncontrolled randomness where possible.
- Compare digests across independent builds when supported by the process.

Not every project can achieve bit-for-bit reproducibility immediately. Start by recording complete provenance, pinning dependencies, and reducing non-deterministic sources of change.

## 14. Image promotion and deployment

An image should be built once from a verified source revision, then promoted with the same digest across environments per workflow. Rebuilding separately per environment can produce different artifacts and weaken traceability.

### 14.1. Promotion workflow

1. Build the image in an approved pipeline.
2. Generate SBOM, scan results, and provenance.
3. Sign the image or create attestations.
4. Check policy and address findings.
5. Push the digest to an approved repository/release channel.
6. Promote the exact same digest to staging and production.
7. Admission controller verifies digest, signature, and policy before creating workloads.
8. Record deployment revision and workload inventory.

### 14.2. Do not deploy using mutable tags alone

Production manifests should reference a specific digest. If tags are used, ensure tags are immutable and a mechanism verifies the resolved digest before deployment.

### 14.3. Rollback

Rollbacks should use a stored and verified digest, not a tag that may have been moved. Rollback images should also be checked for current vulnerability status; an older image is not automatically safe simply because it previously ran stably.

## 15. Image lifecycle and vulnerability response

An image has a lifecycle from build, release, usage, and updates to decommissioning. An image should not be kept in production simply because no incident has occurred yet.

### 15.1. Patch and rebuild

- Monitor advisories for base images, OS packages, and dependencies.
- Identify workloads running affected digests.
- Prefer rebuilding from a patched base image.
- Re-run tests, scans, and signing.
- Promote the new image through the workflow.
- Verify workloads have pulled and are running the new digest.
- Delete or restrict pulls of old images per retention policy.

### 15.2. EOL images

If a base image or runtime reaches end of support, a replacement plan is required. Any exception must have an owner, risk assessment, mitigations, and an end date.

### 15.3. Image revocation

When an image is discovered to contain secrets or malicious code:

- Block new deployments via policy.
- Identify the digest and all workloads using it.
- Revoke credentials that may have been exposed.
- Isolate workloads per the incident response procedure.
- Build and sign a clean image.
- Replace workloads with the verified digest.
- Handle tags, caches, and registry replicas.
- Preserve evidence and audit records.

Deleting a tag does not guarantee the image disappears from all caches, mirrors, or nodes. Determine the actual distribution scope and retention mechanisms.

## 16. Image inventory

Inventory links images to source, builders, registries, and running workloads.

### 16.1. Recommended fields

| Field | Purpose |
|---|---|
| Image name | Repository and image name |
| Digest | Exact content identifier |
| Tag | Release or version label |
| Platform | OS/architecture |
| Base image | Base image name and digest |
| Source revision | Repository and commit |
| Build identity | Pipeline, builder, and workflow |
| Build time | Creation timestamp |
| SBOM reference | Location of SBOM tied to the digest |
| Provenance | Attestation and build origin |
| Signature | Signer and verification status |
| Scan status | Scan result and timestamp |
| Vulnerabilities | Findings and exceptions |
| Registry | Registry/repository and access policy |
| Runtime consumers | Cluster, namespace, workload, and environment |
| Owner | Responsible team |
| Support status | Supported, deprecated, or EOL |
| Last reviewed | Review date |

Do not store secrets or signing keys in the inventory. Store metadata, references, and verification status.

### 16.2. Inventory record example

~~~yaml
image:
  repository: registry.example.internal/payments/api
  digest: sha256:EXAMPLE_DIGEST
  tag: release-2026.11
  platform:
    os: linux
    architecture: amd64
  base_image:
    repository: approved-runtime
    digest: sha256:APPROVED_BASE_DIGEST
  source:
    repository: payments-api
    revision: VERIFIED_COMMIT
  supply_chain:
    sbom: sbom://payments-api/release-2026.11
    provenance: attestation://payments-api/BUILD_ID
    signature_status: verified
  scan:
    status: passed
    policy_version: container-image-policy-v3
  owner: payments-platform
  support_status: supported
~~~

These values are illustrative placeholders, not real digests or artifacts. Actual inventory must link exact digests and pipeline evidence.

## 17. Container image security testing

Testing must verify image contents, build origin, and how the image is used. Perform testing in approved repositories, registries, and environments.

### 17.1. Testing matrix

| Item | Scenario | Expected result |
|---|---|---|
| Base image | Image comes from an unapproved source | Build is blocked |
| Digest pinning | Base image uses only a mutable tag | Policy requires digest |
| Build context | Context contains secrets or credentials | Files are excluded from context or build is blocked |
| Dockerfile | Runtime image runs as root outside policy | Build/release is blocked |
| Layer inspection | Secret appears in layer or history | Critical finding and credentials are revoked |
| Dependency | Package has unknown origin or is EOL | Rejected or time-bound exception |
| Vulnerability | CVE exceeds release threshold | Not promoted |
| SBOM | SBOM missing or does not match digest | Fails policy |
| Provenance | Builder/source is untrusted | Artifact cannot be verified |
| Signature | Signature missing or wrong signer | Admission denies |
| Registry | Principal lacks push permission | Push is denied |
| Tag immutability | Release tag is overwritten | Registry prevents modification |
| Promotion | Staging digest differs from production out-of-process | Not promoted |
| Multi-arch | Manifest for an architecture has not been checked | Not deployed on that platform |
| Admission | Workload references an image outside allowlist | Denied |
| Lifecycle | Workload runs an EOL or revoked image | Alert and replacement plan |
| Runtime mapping | Unknown which workload runs which digest | Inventory updated and reconciled |

### 17.2. Inspecting the image filesystem

Inspect:

- Default user and file permissions.
- Secrets, keys, credentials, and sensitive config files.
- Package managers, shells, compilers, and unnecessary tools.
- Outdated packages and unmaintained dependencies.
- Setuid/setgid files or unnecessary executables.
- Overly broad writable directories.
- Metadata and labels containing sensitive data.
- Entrypoint and command for unintended behavior.

### 17.3. Inspecting the supply chain

Verify that source revision, build identity, dependency materials, SBOM, provenance, and signature are linked to the same digest. Test cases with invalid signatures, untrusted issuers, missing attestations, or out-of-policy source revisions.

## 18. Image monitoring and incident response

### 18.1. Events to log

- Image build, tag, push, pull, delete, and promotion.
- Digest, platform, and source revision.
- Builder identity and pipeline run.
- SBOM, scan, and policy results.
- Signature/attestation creation and verification.
- Admission allow/deny.
- Workload deployment, restart, and image change.
- Exceptions, approvals, and expirations.
- Registry permission and configuration changes.

Logs should not contain secrets or sensitive contents from the build context. Audit logs must be protected against unauthorized modification or deletion.

### 18.2. Anomaly signals

- Production image comes from a new repository or publisher.
- A release tag is overwritten or a digest changes out of process.
- An image is pushed from a developer workstation or unapproved runner.
- An image is deployed without a signature or provenance.
- A workload switches to a digest not present in release records.
- An EOL base image or one with critical CVEs continues running.
- Registry shows pulls/pushes from an unusual principal or address.
- A build job accesses unnecessary secrets.
- An image contains packages or executables absent from the SBOM.

### 18.3. When image compromise is suspected

1. Identify the repository, digest, tag, platform, and release timestamp.
2. Block the image from new deployments via admission/registry policy.
3. Find all workloads currently using that digest.
4. Preserve the image, manifest, layers, provenance, SBOM, and build logs per procedure.
5. Identify the related source commit, dependencies, builder, runner, and signing identity.
6. Inspect whether the image contains secrets or malicious code.
7. Revoke credentials and keys that may have been exposed.
8. Rebuild from verified source in a clean builder.
9. Scan, sign, and verify the new image.
10. Replace workloads with the approved digest.
11. Handle tags, caches, mirrors, and old images per policy.
12. Review pipelines, registry permissions, and admission policies to find the root cause.

## 19. Common mistakes

- **Using mutable tags in production:** the same manifest can point to different content over time.
- **Choosing unmaintained base images:** vulnerabilities go unpatched and lack an owner.
- **Building from an overly broad context:** secrets and unnecessary files can leak into layers.
- **Using ARG/ENV for secrets:** credentials can appear in metadata, history, or logs.
- **Deleting secrets in a later layer:** data can remain in earlier layers.
- **Running runtime as root:** increases impact when a container is compromised.
- **Keeping compilers and package managers in runtime:** unnecessarily expands tools and packages.
- **Trusting scanners alone:** misses provenance, signers, runtime mapping, and unrecognized flaws.
- **Scanning only at build time:** misses newly disclosed CVEs after image deployment.
- **Not generating an SBOM:** makes it hard to identify affected images when a dependency has a vulnerability.
- **Not verifying signatures at deploy time:** signed images can still be swapped or come from untrusted signers.
- **Sharing registry credentials:** one compromised pipeline can replace images across multiple applications.
- **Not protecting build caches:** data or outputs can be poisoned or leaked.
- **Rebuilding differently per environment:** cannot guarantee staging tested the exact artifact production runs.
- **Not knowing running digests:** cannot determine which workloads need patching or revocation.

## 20. Design and operations checklist

Before releasing a container image, verify:

- [ ] Base image comes from an approved publisher and is still supported.
- [ ] Base image and dependencies are pinned using appropriate versions/digests.
- [ ] Build context is minimal and includes `.dockerignore`.
- [ ] No secrets appear in source, `ARG`, `ENV`, layers, metadata, or build logs.
- [ ] Dockerfile is reviewed and build steps use trusted sources.
- [ ] Multi-stage build separates the toolchain from runtime when appropriate.
- [ ] Runtime image uses an unprivileged user.
- [ ] Filesystem and executable permissions are restricted.
- [ ] Unnecessary packages, compilers, shells, and tools are removed.
- [ ] Dependencies have managed lockfiles, sources, and versions.
- [ ] Builders/runners are isolated and have least privilege.
- [ ] Build caches are segregated and controlled.
- [ ] SBOM is generated and bound to the image digest.
- [ ] Provenance records source, builder, recipe, and materials.
- [ ] Image is signed using a protected identity/key.
- [ ] Registry enforces authentication, authorization, and tag protection.
- [ ] Vulnerability scanning has a policy, owner, and time-bound exceptions.
- [ ] The same digest is promoted across environments.
- [ ] Admission policy verifies registry, digest, signature, and provenance.
- [ ] Runtime inventory shows which workload runs which digest.
- [ ] Patch, rebuild, rollback, and image revocation processes exist.

## 21. Practical example: releasing an image for a payment API

Suppose a team develops a payment API running on Kubernetes. The image is built from an internal repository, pushed to a private registry, and deployed through a pipeline.

### 21.1. Build

1. The pipeline runs from a protected branch/revision.
2. An ephemeral builder receives the source and digest-pinned base image.
3. The build context excludes local files, `.env`, credentials, and unnecessary outputs.
4. Dependencies are installed from an approved registry according to the lockfile.
5. A multi-stage build places only the binary and required runtime dependencies into the final image.
6. The final image runs under an unprivileged UID.
7. The build produces an SBOM, provenance, and image digest.

### 21.2. Verification and release

1. The scanner checks OS packages and application dependencies.
2. Policy blocks findings above threshold or requires an owner-assigned exception.
3. The signing service signs the digest and attestation from a trusted pipeline identity.
4. The image is pushed to the private registry under an immutable release tag.
5. The release record stores the source commit, digest, SBOM, provenance, and scan results.
6. The same digest is promoted from staging to production.

### 21.3. Deployment

1. The deployment manifest references the image by digest.
2. The admission policy verifies registry, signature, signer, and provenance.
3. Kubernetes runs the container with a non-root security context and restricted runtime privileges.
4. Runtime inventory records cluster, namespace, workload, and digest.
5. Vulnerability monitoring correlates new advisories with running digests.

### 21.4. Testing

- A pipeline from an untrusted pull request cannot obtain signing keys or deploy roles.
- The build context contains no secrets.
- The image contains no shell or package manager if not needed at runtime.
- The image runs as a non-root UID.
- The digest cannot be changed under a release tag.
- Images missing an SBOM or signature are rejected by admission.
- Production workloads run the exact digest validated in staging.
- When a base image receives a new CVE, inventory identifies the affected workloads.

This example shows that a container image must be protected from build time through runtime usage. Verifying the same digest, provenance, and registry permissions helps reduce the risk of artifacts being altered or introduced into production outside the workflow.

## 22. Self-check

1. How does an image differ from a running container?
2. Why are mutable tags less trustworthy than digests for production deployments?
3. How can a broad build context expose secrets?
4. Why does deleting a secret in a later layer not remove the secret from the image?
5. How do multi-stage builds reduce the attack surface?
6. What different evidence do SBOM, provenance, and signatures provide?
7. Why is periodic image scanning needed after deployment?
8. Which attributes should an admission policy verify before running an image?
9. How do you determine which workloads are running a vulnerable digest?

A container image is a critical link between source code, dependencies, the build system, the registry, and runtime workloads. A secure process uses maintained base images, a minimal build context, controlled Dockerfiles, proper secret management, traced dependencies, SBOM/provenance/signatures, and a protected registry. Verifying digests during promotion and admission, combined with runtime inventory, continuous scanning, and rebuild processes, helps organizations reduce the risk of malicious or outdated images entering cloud production environments.
