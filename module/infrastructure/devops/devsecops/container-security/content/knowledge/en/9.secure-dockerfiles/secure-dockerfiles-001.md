# Declaring FROM and Pinning Verifiable Inputs

In a Dockerfile, the `FROM` instruction determines **which image or stage serves as the foundation for subsequent build instructions**. If the source image changes without the development team realizing it, the build result can differ even when the source code and Dockerfile in Git are completely identical. This is not merely a build reproducibility issue: the base image brings along the runtime, libraries, root Certificate Authorities (CA), default accounts, and components that may contain vulnerabilities or be altered unexpectedly.

This lesson belongs to the **Secure Dockerfiles** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module, aimed at container security from image design and building, vulnerability scanning, SBOM, and registry management to Linux privilege restriction, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response. The content focuses on **declaring `FROM` with a clear provenance, pinning the exact artifact, and verifying the inputs that determine build outcomes**, while explaining the practical limits of digests, signatures, and reproducibility.

> **Core Principle:** *Resolve an input to a specific artifact identity → verify the artifact's identity, source, and trust scope → use the exact verified artifact in the build → retain evidence for verification during release and deployment.* Merely writing `:stable`, `:latest`, or even an unverified digest **does not** prove on its own that an image is trustworthy.

Placeholder repositories, images, and digests in this lesson are for instructional purposes and do not represent real artifacts. Do not put commands containing `<DIGEST_...>` into a pipeline until replacing them with valid values obtained from an approved and verified source. All registry/build experiments must be performed in an authorized environment.

## Learning Objectives

Upon completion, learners can:

1. Accurately explain `FROM`, tags, digests, OCI image manifests/indexes, platforms, and the relationship between a base image and each stage of a Dockerfile.
2. Analyze why mutable tags, `ARG` in `FROM`, multi-stage builds, build context, and registry mirrors can cause the inspected input to differ from the input actually used.
3. Write Dockerfiles that use approved base sources, pin digests, and manage builder/runtime stages separately; understand the case of `FROM scratch` having no upstream digest to pin.
4. Verify the publisher, signature, provenance/attestation, SBOM, and vulnerability scan **bound to the exact digest/platform**, rather than just the repository name.
5. Explain the limitations of digest pinning: it identifies content but does not guarantee trustworthy source code, does not automatically patch CVEs, and does not make the entire build bit-for-bit reproducible.
6. Design a CI gate following the sequence resolve → verify → pin → build → inspect → attest → deploy; maintain a controlled digest upgrade and rollback process.
7. Practice reviewing a Dockerfile with uncontrolled `FROM`, propose remediations, and build an evidence table covering both builder and runtime.

## 1. What Does `FROM` Actually Do?

A Dockerfile usually consists of multiple instructions, and `FROM` initializes a new **build stage** from a referenced image, a previous stage, or `scratch`. Instructions such as `RUN`, `COPY`, `USER`, `WORKDIR`, and `CMD` operate on the stage being built.

~~~dockerfile
# Conceptual example: tags are for readability and are NOT ENOUGH for a verifiable release.
FROM python:3.12-slim
WORKDIR /app
COPY app.py /app/app.py
USER 10001:10001
CMD ["python", "/app/app.py"]
~~~

Here, `python:3.12-slim` is a **reference to a base image**, not an immutable description of a filesystem. It can point to a different OCI index or image manifest across different resolutions. When the publisher updates the runtime or patches under the same tag, the pull result can change.

### 1.1. Important Reference Forms

| `FROM` Form | Illustrative Example | What to Understand |
| --- | --- | --- |
| Name without explicit tag | `FROM example/runtime` | Typically uses the default tag defined by Docker (e.g., `latest`), providing no immutability guarantee |
| Name with tag | `FROM example/runtime:3.12` | Tags can change targets; must resolve to a digest |
| Name with digest | `FROM example/runtime@sha256:<DIGEST>` | Artifact is identified by digest; must check source and platform |
| Tag with digest | `FROM example/runtime:3.12@sha256:<DIGEST>` | Tag aids version interpretation; digest determines the referenced artifact |
| Previous stage | `FROM build AS package` | Uses the output of the `build` stage; that stage's initial source must still be controlled |
| Empty image | `FROM scratch` | No OS/base packages; binaries/files copied in remain inputs requiring verification |
| Explicit platform | `FROM --platform=$BUILDPLATFORM ...` | Selects the platform via automatic build args when supported by the builder |

**Note:** `FROM build AS package` can be valid when `build` was named in a previous stage. Do not confuse stage names with external repositories. Use clear stage names to avoid colliding with repositories that might be resolved unintentionally.

### 1.2. The Concept of “Input” Extends Beyond the `FROM` Line

At a minimum, the build output is affected by:

- Source images and **digests** used across all stages.
- Target platform and builder platform (OS/architecture/variant).
- Dockerfile frontend, builder/runtime versions, and build options.
- Build context: source code, local files, symlinks, permissions/modes, and files excluded by `.dockerignore`.
- Dependencies downloaded in `RUN` (apt/apk/dnf, npm/pip/Maven/Go modules, remote curl/wget...), lockfiles, and repository snapshots.
- `ARG`, `ENV`, source epoch/timestamp, locale/timezone, and other variable sources.
- Build cache and tasks that generate random or time-dependent data.
- Credentials/secret mounts and the network the builder is allowed to access.

This lesson prioritizes **`FROM` and the base image trust chain**, yet achieving the goal of “verifiable inputs” requires identifying the remaining sources. Even a well-pinned base will not make the final artifact reproducible if `RUN curl ... | sh` fetches an unpinned script or a package manager always pulls the latest version.

### 1.3. Relationship Between the Dockerfile and the Actual Image

~~~mermaid
flowchart TD
    DF["Dockerfile: FROM + stages"]
    REF["Registry/repository:tag name"]
    RES["Resolve tag to OCI digest"]
    V["Verify publisher, signature, provenance, policy"]
    P["Pin base index/manifest digest + platform"]
    B["Build from approved inputs"]
    FIN["Final image digest"]
    ADM["Registry/admission verifies final digest"]
    RUN["Running workload"]
    DF --> REF --> RES --> V --> P --> B --> FIN --> ADM --> RUN
    UP["Monitor advisories / base rebuilds"] -.-> RES
~~~

In a real pipeline, tags may only be used to **discover updates**, while digests are the references stored in Git/lock metadata or release manifests. What matters is that the builder actually uses the exact artifact verified by policy, rather than merely recording a digest in a report.

## 2. Threat Model: What Happens If `FROM` Is Uncontrolled?

Because base images are often automatically downloaded from a registry and executed during build and runtime, the supply chain involves multiple parties and points of variance.

| Trust Point | Conditional Risk | Potentially Affected Assets | Priority Control |
| --- | --- | --- | --- |
| Registry/repository | Choosing wrong namespace, typosquatting, or spoofed publisher | Build pipeline, final image | Full repository path allowlist, publisher verification |
| Publisher account | Compromised push/tag account | Base image and all downstream builds | IAM, signatures bound to approved identity, audit |
| Tag | Mutable tag changes digest after inspection | Build input mismatches scan result | Pin verified digest; inspect build materials |
| Multi-platform index | Manifest for another architecture has different components | Containers on amd64/arm64 | Inspect index and each deployed platform |
| Builder stage | Untrusted compiler/toolchain base | Binaries/artifacts placed into runtime | Verify both builder base and dependency toolchain |
| `RUN` remote fetch | Fetching unpinned scripts/packages or from a different source | Final filesystem and code | Lockfiles, hashes, snapshots/allowlists, egress control |
| CI secrets | Build stage can read signing/push/deploy credentials | Registry and connected systems | Scoped secret mounts, separate PR/release, short-lived tokens |
| Registry mirror/cache | Out-of-sync mirror or altered image metadata | Resolving/pulling an unintended artifact | Digest matching, verify before promote, retention |
| Workload runtime | Overly broad Pod privileges allow image compromise to reach node | Secrets, APIs, host, application data | Non-root, capabilities, seccomp, MAC, volumes, and RBAC |

### 2.1. A Tag Mutation Scenario

Suppose CI scans `registry.example.test/approved/python:3.12` at 09:00, records an “approved” result, and at 10:00 a new build pulls using the same tag. If the publisher or mirror moved the tag to a different digest during that interval, **the scanned image and the built image may differ**. This could be a legitimate update or an unauthorized action; the discrepancy itself invalidates the release evidence.

**Condition to prevent this:** resolve the exact digest once, verify that digest, and build from that digest; record the attestation subject digest and the actual image used. Without this step, “tag was scanned” is weak evidence for a specific build.

### 2.2. Risks Do Not Come Only from Attackers

Even without an attack:

- A publisher releases a patch resulting in a different base under the same tag, altering application behavior.
- A mirror serves a stale tag, causing the pipeline to use unpatched packages.
- The `linux/arm64` variant has different packages/ABI than `linux/amd64`.
- A developer overrides `ARG BASE_IMAGE` in CI while the reviewed Dockerfile only shows a default value.
- Caching masks dependency changes; two builders with different caches produce different outputs.

Therefore, controlling `FROM` is both a **supply-chain control** and **technical change governance**.

## 3. `FROM` Syntax and Practical Semantics

### 3.1. General Structure

~~~dockerfile
# SYNTAX TEMPLATE — not directly pullable references.
FROM [--platform=<platform>] <image-reference> [AS <stage-name>]
~~~

Where:

- `image-reference` is the image name, tag, or digest of the artifact used as the base.
- `AS <stage-name>` names the stage so subsequent `COPY --from` or `FROM` instructions can reference it; use clear names that cannot be confused with image repositories.
- `--platform` requests a specific platform as supported by the tooling/builder.
- Each `FROM` **initializes a new stage**; state modifications in a previous stage are not carried over by default if the new stage starts from an independent base.
- A Dockerfile can contain multiple `FROM` instructions; controlling only the final line is insufficient.

### 3.2. Full Repository Names Help Prevent Source Confusion

Compare:

~~~dockerfile
# Short name only; may depend on the engine's default registry/namespace.
FROM node:22-slim

# More complete reference to a repository in the enterprise registry.
# No digest yet, so content is still not pinned.
FROM registry.example.test/platform/node-runtime:22-slim
~~~

Short names speed up development but omit part of the registry host and publisher metadata. Organizations should standardize **approved full paths**, repository owners, import/mirror conditions, and policies enforced in CI. An internal registry may contain artifacts imported from upstream; that alone does not make upstream trustworthy.

### 3.3. `scratch` Is an Intentional Exception

`FROM scratch` initializes an empty image with no operating system or default userspace packages to resolve/pin. However:

1. Binaries copied via `COPY` might have been built from untrusted compilers/dependencies.
2. Dynamic binaries may lack a loader/shared libraries and fail to run.
3. A TLS application may require CA certificates; DNS/timezone/user lookups have specific requirements.
4. `USER` metadata, file permissions, volumes, secrets, and runtime security policies still matter.

Do not mechanically apply a rule like “every FROM line must have `@sha256`” to `scratch`; policies should inspect **registry-backed stages** and **the provenance of copied binaries**.

### 3.4. Dockerfile Frontend and Builder Versions

A Dockerfile can declare a frontend via `# syntax=...` to select the corresponding Dockerfile parser/features when using BuildKit. This frontend is also a build component with its own provenance and version. If an organization uses a custom frontend or floating version, verify the publisher and version/digest according to what the frontend/builder actually supports; avoid assuming all builders handle every directive identically.

Options such as secret mounts, cache mounts, heredocs, and build checks depend on the frontend/builder version. **Pinning the base image does not automatically pin the tool interpreting the Dockerfile**; builder versions, CI configurations, and allowed policies must be managed as well.

## 4. Tags and Digests: What Is Pinned and How?

### 4.1. Tags Can Change Content

A reference:

~~~text
registry.example.test/platform/python-runtime:3.12
~~~

has the tag `3.12`. The publisher can update the tag to a new manifest/index to release patches. A tag is not an immutable cryptographic identifier; `latest`, `stable`, major/minor tags, and even some patch tags must be treated as **mutable unless guaranteed otherwise by verified registry policy**.

Tags are useful for tracking a release stream, but they are insufficient to identify the exact image “inspected in this build.”

### 4.2. Digests Are Content Identifiers

A reference by digest:

~~~text
registry.example.test/platform/python-runtime@sha256:<64_HEX_VERIFIED_DIGEST>
~~~

This is an **illustrative template, not a valid value**. A valid SHA-256 digest has 64 hexadecimal digits after `sha256:` and must come from an actual inspected artifact. A digest identifies the content of the corresponding OCI manifest/index, enabling detection of swaps to a different object.

**Do not conflate three concepts:**

- **Integrity / identity:** digests identify the exact hashed object.
- **Authenticity / provenance:** signatures, publisher identity, builder attestations, and trust policies evaluate who published/created the object.
- **Security posture:** SBOMs, CVEs, patch support, least-privilege runtime, and application testing evaluate risk levels.

An image with a valid digest can still be malicious or contain outdated libraries. Digest pinning is **essential but insufficient**.

### 4.3. Writing a Tag Alongside a Digest

~~~dockerfile
# TEMPLATE: replace <VERIFIED_DIGEST> with a real SHA-256 retrieved from the registry.
FROM registry.example.test/platform/python-runtime:3.12@sha256:<VERIFIED_DIGEST>
~~~

The tag helps reviewers understand the intended version, while the digest is the object requested to pull according to tool semantics. However, keeping the tag alongside the digest **does not cause the digest to auto-upgrade** when the publisher updates the tag. Organizations need a process to propose new digests on a schedule or upon CVE alerts.

### 4.4. Pin-Once-and-Forget Is Counterproductive

Locking a digest for months prevents unexpected changes, but that base image will not automatically receive patches when new CVEs appear. A safer approach is:

1. Monitor advisories and releases for supported OS/runtime branches.
2. Propose new digests accompanied by diffs of components, tags, platforms, publishers, signatures, and provenance.
3. Scan/triage CVEs on the new digest, confirming licenses and mandatory conditions.
4. Build and test the application against the new digest.
5. Deploy via canary/rollout per policy and record the final digest.
6. Retain old artifacts for investigation/controlled rollback, avoiding rollbacks to banned images.

**Pinning + an update process** are a paired control. “Never changing the digest” is not an effective patching policy.

## 5. OCI Image Indexes, Image Manifests, and Platforms: Does the Same Digest Run Identically?

### 5.1. A Tag Can Point to an Image Index

A registry can store an **OCI image index** (or Docker manifest list) pointing to multiple **image manifests**, each targeting a platform such as `linux/amd64` or `linux/arm64`. An image manifest in turn references config and layer digests. Pulling a multi-platform tag typically resolves the index reference and selects the child manifest matching the node/builder.

~~~mermaid
flowchart TD
    TAG["Repo:3.12"]
    INDEX["OCI index digest: sha256:index..."]
    AMD["linux/amd64 manifest digest"]
    ARM["linux/arm64 manifest digest"]
    CFG1["AMD64 config + layers"]
    CFG2["ARM64 config + layers"]
    TAG --> INDEX
    INDEX --> AMD --> CFG1
    INDEX --> ARM --> CFG2
~~~

The diagram shows a **conceptual structure**; `sha256:index...` is not a valid hash. An index may contain additional platform entries, annotations, or spec/registry-dependent objects, so inspect the actual structure before drawing conclusions.

### 5.2. Index Digests and Platform Digests Differ

| Object | Digest Bound To | Evidence Needed in Release |
| --- | --- | --- |
| OCI index / manifest list | List of descriptors, platforms, and index metadata | Index digest, allowed platforms |
| Platform image manifest | Descriptors of config and layers for one platform | Manifest digest for each target platform |
| Image config | Entrypoint/Cmd, env, history, rootfs metadata, and image attributes | Config digest and reviewed runtime properties |
| Layer | Content of a referenced filesystem layer | Layer digest, if content/history analysis is needed |

Pinning an **index digest** pins the set of manifests pointing to platforms. On `amd64` and `arm64`, the runtime still selects **two different child manifests**, with potentially different packages or binaries. Pinning an index does not mean every platform has an identical filesystem.

When security requirements vary by platform, collect SBOMs, scans, provenance, and tests for **each target**. Never accept a scanner report covering only amd64 as evidence for arm64.

### 5.3. Do Not Confuse `BUILDPLATFORM` and `TARGETPLATFORM`

BuildKit supports automatic platform args in compatible environments:

- `BUILDPLATFORM`: the platform of the builder/build node where tooling executes.
- `TARGETPLATFORM`: the platform the build output targets.
- `TARGETOS`, `TARGETARCH`, `TARGETVARIANT`: target platform components.

For example, to build a Go application for arm64 on an amd64 builder, the **compiler stage** can run on the build platform while the **runtime stage** follows the target platform. Confusing these two values can cause you to build a valid binary but copy it into a runtime image for the wrong architecture, or require unavailable emulation.

### 5.4. Inspecting a Reference's Platforms and Digests

In an environment with Docker Buildx and registry access, you can use:

~~~sh
# Image reference must belong to the organization's actual allowlist.
docker buildx imagetools inspect \
  registry.example.test/platform/runtime:3.12
~~~

The output (depending on tool/registry version) displays the media type, digest, and platform manifests. Operate only on approved sources; output may contain internal registry paths/annotations.

When deciding to pin, record separately:

1. The initial reference used to discover updates.
2. The **index digest** and platform details if the image is multi-platform.
3. The **manifest digest** deployed on each relevant platform.
4. Which subject the signature/provenance/scan results bind to.
5. How Buildx/runtime selects the target platform.

### 5.5. A Subtlety in Verifying Index Signatures

A publisher may sign the index digest, individual manifest digests, or multiple objects depending on their workflow. Verifying a signature **on the index** shows that the signer signed that index according to the verification policy; the descriptors pointed to by the index are also hash-bound. However, attached SBOMs/provenance might describe only a single platform or the entire image family. Therefore, verify the **subject, metadata scope, and platform** before allowing deployment.

Do not assume a signature on a tag, index, or single manifest automatically proves all packages across all architectures were fully scanned.

## 6. `ARG` in `FROM`: Flexible but Must Control Build Inputs

### 6.1. Global ARG Can Alter the Base Image

Dockerfiles support declaring `ARG` before `FROM` for use within `FROM`. This parameterizes the base, which is useful when building multiple variants. However, if the `ARG` value comes directly from an uncontrolled job variable or user input, **the Dockerfile in Git does not fully reflect the image actually used**.

~~~dockerfile
# Configuration TEMPLATE, unverified reference.
ARG BASE_IMAGE=registry.example.test/platform/python-runtime:3.12
FROM ${BASE_IMAGE} AS runtime
WORKDIR /app
COPY app.py /app/app.py
USER 10001:10001
CMD ["python", "/app/app.py"]
~~~

A build command can override it:

~~~sh
# Illustrates override mechanism only, not a production CI command.
docker build --build-arg BASE_IMAGE=another-registry.example.test/other/runtime:edge .
~~~

**The problem:** if the pipeline reviews only the default value while allowing arbitrary overrides, an artifact outside the allowlist can enter `FROM`. Controls must apply to the **effective value of `BASE_IMAGE` after resolution**, not just the text in the Dockerfile.

### 6.2. Using `ARG` in a Verifiable Way

A sound workflow:

1. CI defines the allowlist of permitted registry/repository names.
2. A job resolves tag/digest for each base reference and target platform.
3. Policy checks signer, provenance, EOL, and SBOM/CVEs against the resolved digest.
4. Only approved digest values are passed into the build.
5. Build output attestations/logs record the **post-resolution** values and actual materials.
6. The release step verifies the final artifact was built from those exact approved materials.

Example **structural template**:

~~~dockerfile
# CI supplies a verified digest; default value is for testing only.
ARG APPROVED_BASE
FROM ${APPROVED_BASE} AS runtime
WORKDIR /app
COPY app.py /app/app.py
USER 10001:10001
CMD ["python", "/app/app.py"]
~~~

A Dockerfile like this **cannot build if `APPROVED_BASE` is empty or invalid**; CI must supply a valid value. This provides a useful hook to enforce gates, though the variable name `APPROVED_BASE` alone **does not prove CI verified it**. Policy enforcement and logs/attestations are required.

### 6.3. Misunderstood `ARG` Scoping Rules

- `ARG` declared **before `FROM`** is in global scope for `FROM` instructions to reference; to use its value inside a stage's `RUN`, it generally must be redeclared inside that stage.
- `ARG` declared inside a stage has different scoping, with inheritance along stage relationships as supported by the builder.
- Automatic platform args like `BUILDPLATFORM`/`TARGETPLATFORM` are provided by the builder in global scope when supported, but using `TARGETOS` or `TARGETARCH` in `RUN` typically requires declaring `ARG TARGETOS TARGETARCH` in the stage.
- Build args can appear in metadata/history/provenance depending on usage. **Do not pass secrets via `ARG`**; do not treat an arg name as secret protection.

### 6.4. Multi-Platform Example with Builder and Runtime Stages

The following Go sample illustrates distinguishing build and target platforms. **Digests are placeholders** and must be replaced with verified objects for the corresponding architectures; the builder may use a multi-architecture artifact/index.

~~~dockerfile
# CI must substitute real digests, ensuring valid builder and runtime images.
ARG GO_BUILDER=registry.example.test/approved/go-builder@sha256:<BUILDER_DIGEST>
ARG RUNTIME=registry.example.test/approved/static-runtime@sha256:<RUNTIME_DIGEST>

FROM --platform=$BUILDPLATFORM ${GO_BUILDER} AS build
ARG TARGETOS
ARG TARGETARCH
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 GOOS=${TARGETOS} GOARCH=${TARGETARCH} \
    go build -trimpath -o /out/server ./cmd/server

# If --platform is omitted, the final stage typically inherits the build's target platform.
FROM ${RUNTIME} AS final
WORKDIR /app
COPY --from=build --chown=10001:10001 /out/server /app/server
USER 10001:10001
ENTRYPOINT ["/app/server"]
~~~

**Do not run verbatim**: all registries/digests are hypothetical, and `go.mod`, source code, and binaries must exist. With `CGO_ENABLED=0`, test DNS, TLS certificates, timezones, and actual functionality; some Go applications cannot trivially disable CGO. If `RUNTIME_DIGEST` is an amd64-only manifest while targeting arm64, the build/pull may fail or yield a mismatched platform. For a multi-platform index, ensure **every target manifest has been verified**.

### 6.5. Build Args Must Not Decide Trust Policy

Avoid workflows like:

~~~text
IF CI_BUILD_ARG_TRUSTED=true:
  skip image verification
~~~

That places the security gate decision in an input editable by a job. Policy must reside in a **trusted pipeline step or service**, taking artifacts as subjects with dedicated enforcement permissions, rather than letting scripts from a pull request mark themselves PASS. Signing/push/deploy secrets must also never be exposed to builds of untrusted code simply because its `FROM` is pinned.

## 7. Multi-Stage Builds: Every `FROM` Adds Another Trust Input

### 7.1. A Small Runtime Image Can Still Contain Output from an Untrusted Builder

Multi-stage builds separate the toolchain from the runtime:

~~~dockerfile
# ILLUSTRATION: both bases require resolve/verify/pin.
FROM registry.example.test/approved/go-builder@sha256:<BUILDER_DIGEST> AS build
WORKDIR /src
COPY . .
RUN go build -o /out/server ./cmd/server

FROM registry.example.test/approved/runtime@sha256:<RUNTIME_DIGEST> AS final
COPY --from=build /out/server /app/server
USER 10001:10001
ENTRYPOINT ["/app/server"]
~~~

Because the compiler, scripts, and dependencies in the builder stage can influence the contents of `/out/server`, **the builder base is just as critical a supply-chain input as the runtime base**. Not copying the entire toolchain into the final stage **does not eliminate** the possibility of a compromised builder injecting logic into the artifact.

### 7.2. Rule for Inventorying All Image Sources

In a multi-stage Dockerfile, build an inventory:

| Line | Source | Needs Verify/Pin? | Why? |
| --- | --- | --- | --- |
| `FROM registry/.../builder ... AS build` | External image | **Yes** | Compiler/toolchain can affect output |
| `FROM registry/.../runtime ... AS final` | External image | **Yes** | Filesystem/runtime is inherited |
| `FROM build AS tools` | Named stage | Check source and inputs of `build` stage | Introduces no new external base, but depends on builder |
| `COPY --from=build ...` | Internal stage | Check stage provenance path | Copied binaries or files can be affected by that stage |
| `COPY --from=registry/.../assets ...` | External image as copy source | **Yes** | Data/binaries pulled from a separate artifact |
| `FROM scratch` | Empty foundation | No upstream digest for `scratch` | Must inspect provenance of copied files/binaries |

Do not merely grep for `FROM` and conclude all image inputs are controlled. `COPY --from=<external-image>` can also pull another image to extract artifacts; depending on syntax, named contexts or builder features can introduce other source inputs. You must analyze the **actual build dependency graph**.

### 7.3. Clear Stage Names Prevent Confusion

~~~dockerfile
# Stage name is build-tools, avoiding collision with common image names.
FROM registry.example.test/approved/toolchain@sha256:<BUILD_DIGEST> AS build-tools
# ... perform build ...

FROM registry.example.test/approved/runtime@sha256:<RUN_DIGEST> AS runtime
COPY --from=build-tools /out/app /app/app
~~~

If a stage name is misspelled in `COPY --from`, some tools may try to treat the string as an external image reference rather than the intended stage. Under strict policy, lint and inspect the input graph before building, use clear stage names, pin external copy sources, and prevent typos from triggering unauthorized image pulls.

### 7.4. Uncopied Build Stages Still Affect Security

A stage used for testing or code generation might not appear as a layer in the final image, yet its contents can impact the build pipeline, test results, generated artifacts, or secrets. You cannot assert that a stage has no risk impact simply because it is absent from the final filesystem.

Similarly, `--target final` may cause certain stages not to execute depending on the dependency graph and builder. Record the actual build target and builder rather than assuming every stage in the Dockerfile always runs identically.

## 8. Beyond `FROM`: Inputs That Break Reproducibility

### 8.1. Remote Downloads in `RUN`

Here is an example **not to use in releases without controls**:

~~~dockerfile
# ANTI-PATTERN: URL content can change, and the script executes immediately.
RUN curl -fsSL https://downloads.example.test/install.sh | sh
~~~

Risks:

- The script at the URL changes while the Dockerfile remains unchanged.
- The source/host changes, redirects, or repository credentials are compromised.
- No hash/signature/provenance exists for the executed script.
- The script can download new dependencies, write files into layers, and access build secrets/network.

A better approach is to use **approved package sources, specific versions, and appropriate hash/signature checks** with auditing. If direct downloads are required, store the expected SHA-256 in a reviewed configuration, verify the file before running, and control endpoints/TLS/redirects; a hash verifies content only—you still need to know **who published** that content. Do not run commands fetching scripts from untrusted sources even as practice examples.

### 8.2. Package Managers and Mutable Repositories

~~~dockerfile
# Conceptual example; package versions are unpinned and repositories change over time.
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*
~~~

Even with a digest-pinned base, `apt-get update` fetches current metadata from repositories and `install` selects newer versions at build time. To maintain control:

- Use approved repositories and verify package metadata/signatures.
- Select appropriate package versions/constraints or repository snapshots if strong reproducibility is required.
- Record the **snapshot identifier, dependency versions, and build environment**.
- Maintain a process to update snapshots/versions for patches; stale snapshots are not inherently safe.
- Control network access and ensure packages meet policy checks.

Manually pinning every version can be hard to operate and does not automatically cover transitive dependencies. Depending on the ecosystem, lockfiles/snapshots/repository mirrors and build provenance provide stronger evidence.

### 8.3. Language Dependencies Must Also Be Locked

| Ecosystem | Common Mechanism | Additional Checks Needed |
| --- | --- | --- |
| Python | Lockfiles/constraints, wheel hashes via supported workflows | Source index, wheel platform/ABI, transitive deps, hashes |
| Node.js | `package-lock.json` or package manager lockfile, lock-only install mode | Registry URL, integrity hashes, postinstall scripts |
| Go | `go.mod`/`go.sum`, checksum database or trusted proxy | Module paths/versions, replace directives, private modules |
| Java/Maven/Gradle | Dependency locking/verification, pinned repositories and plugin versions | Artifacts, plugins, repository policies, transitive dependencies |
| .NET | Packages lock file and locked-mode restore where applicable | NuGet sources, transitive packages, runtime IDs |
| OS packages | Version constraints/snapshots and signed repositories | Backports, point-in-time indexes, support/EOL |

Using a base digest alone is insufficient if the pipeline allows external packages to vary on every `RUN`.

### 8.4. Build Context and `.dockerignore`

Files copied via `COPY` or `ADD` into an image come from the build context or declared sources. If the context contains `.env`, private keys, tokens, internal source, test files, and unneeded build outputs, they can accidentally enter image layers. `.dockerignore` restricts what context is sent to the builder, though **the file itself and tool semantics must be reviewed**, without treating ignore rules as a complete secret management solution.

In particular:

- Never put secrets into an image via `COPY` and delete them in a later layer; earlier layers may still retain the data.
- Never pass secrets via `ARG`/`ENV` as metadata/history/provenance/logs can leak them depending on usage.
- Use BuildKit secret mounts or an approved build mechanism; do not write secret contents to output filesystems.
- Separate permissions for pulling bases, building, pushing final images, and release signing; avoid exposing signing keys to build steps executing untrusted code.

### 8.5. Hashes, Signatures, and Lockfiles Answer Different Questions

| Evidence | Answers | Does Not Answer |
| --- | --- | --- |
| SHA-256 of file/OCI manifest | Do content bytes match the expected version? | Who published it and is it malicious? |
| Trusted publisher signature | Was the subject signed by the right identity/key per policy? | Is the code free of vulnerabilities or unsafe logic? |
| Provenance/attestation | Which builder/source/materials were declared and how are they linked? | Was the build fully reproducible and uncompromised? |
| Lockfile | Were versions/hashes of multiple dependencies recorded fixedly? | Is the source registry still trustworthy and are install scripts safe? |
| SBOM and scan | Which components/vulnerabilities were identified within tool scope? | Were all bugs, hidden packages, or exploit paths found? |

A “verifiable” build requires combining appropriate evidence commensurate with risk, not relying on a single SHA file.

## 9. Verifying `FROM` Sources: Publisher, Signature, Provenance, SBOM, and CVEs

### 9.1. Four Questions to Answer for Every External Base

After resolving a `FROM` reference to a digest, separate these verifications:

1. **Which source?** Are the registry/repository and publisher identity on the allowlist?
2. **Which artifact?** Does the digest match the manifest or index used in the build and target platform?
3. **Who created/signed it?** Do the signature/provenance confirm the proper signer, builder, source, workflow, and subject digest under trust policy?
4. **Content risk?** Is the OS/runtime still supported; have SBOM, scans, licenses, non-root capability, and compatibility been evaluated?

A “passing” verification step only proves what the policy was configured to check. If policy accepts any signer from a major issuer instead of the publisher's specific identity/workflow, a valid signature from a third party could pass the gate.

### 9.2. Publisher Identity Differs from Repository Name

Indicators like `official`/`verified publisher` badges on a registry can aid evaluation, but badge scope depends on registry programs. Verify:

- The publisher identified in trusted upstream documentation and actual repository ownership.
- The **full** registry/repository path, not just the trailing image name.
- Push permissions, tag reassignment, repository ownership transfers, and retention.
- Release schedules, advisories, vulnerability reporting channels, and tag/runtime EOL.
- Whether revoked artifacts or compromised signing keys can be detected.

An image with an official badge can still contain CVEs or an EOL tag. Nor does a private registry automatically make images inside it trustworthy.

### 9.3. What Do Image Signatures Guarantee?

An OCI artifact signing mechanism (such as tools in the Sigstore/cosign ecosystem) binds a signature to a subject digest. When verifying:

| Aspect | Requirement |
| --- | --- |
| Subject | Signature is bound to the exact digest of the approved artifact |
| Identity | Signer key/certificate/identity belongs to the permitted publisher or CI |
| Trust root | Key/certificate chain/OIDC issuer or matching mechanism is intentionally configured |
| Scope | Correct registry, repository, workflow, environment, or release stream per policy |
| Status | Procedures exist for rotation/revocation when a key/identity loses trust |

The following command is a **structural skeleton only** and cannot be run with placeholders:

~~~sh
cosign verify \
  --certificate-identity="https://example.test/publisher/repo/.github/workflows/release.yml@refs/heads/main" \
  --certificate-oidc-issuer="https://token.actions.githubusercontent.com" \
  "registry.example.test/approved/runtime@sha256:<VERIFIED_DIGEST>"
~~~

Use certificate identity/OIDC issuer options **only when the real publisher uses that corresponding mechanism**; if they sign with a private key, configure the appropriate trust root and verification flags. Never invent issuers/identities, never allow overly broad wildcard policies, and never confuse a valid signature with an image being vulnerability-free.

### 9.4. Build Provenance and the Materials Chain

Provenance/attestations can describe:

- **Subject:** digest of the generated artifact.
- **Builder identity:** system and workflow executing the build.
- **Source:** repository, commit, and ref fed into the build.
- **Materials:** base images, toolchains, dependencies, or inputs within collected data scope.
- **Build invocation:** parameters, target platform, and environment per supported schema/features.

Formats/frameworks such as SLSA/in-toto help standardize evidence. However, **an attestation is an attributed claim**, not magic proving every byte was produced in an invulnerable environment. Verify the trusted signer/builder, subject digest, source, and whether the materials data satisfies policy goals.

For example, for a final image, the question is: *“Which base digest did this build actually use?”* If the attestation omits necessary materials, add recording/verification mechanisms from a trusted builder or pipeline rather than inferring them solely from Dockerfile text.

### 9.5. SBOMs and CVEs Must Also Bind to the Exact Artifact

SBOMs in formats like SPDX/CycloneDX list components within tool scope. For `FROM`, obtain the SBOM of the base artifact and final image (when policy requires) along with scan results linked to the **exact digest/platform**.

| Evidence | Question to Answer |
| --- | --- |
| Base SBOM | Which packages/libraries are in the base, and how trustworthy is the metadata? |
| Final SBOM | Were extra packages/runtime dependencies added via `RUN`, `COPY`, or language installs? |
| CVE scan | Which packages have known advisories and at what severity? |
| Vendor advisory | Did the distro/runtime backport a fix even if the upstream version looks old? |
| VEX/triage | Is there evidence a package is unaffected in this artifact's context? |
| CVE remediation | Is there a fix, deadline, owner, or approved exception? |

**A low CVE count does not automatically mean a trustworthy image:** the scanner may fail to recognize OS packages or binaries, lack updated advisories, or leave another platform unscanned. Conversely, a reported CVE may already have a distro backport fix; check vendor advisories and package status.

### 9.6. Scans Change Over Time Even If the Digest Does Not

Digests identify content, whereas CVE/advisory databases change daily. An artifact scanned last month may surface new CVEs today. Therefore:

- Record scanner/tool versions and vulnerability database update timestamps.
- Re-scan stored and deployed artifacts per policy.
- Monitor releases and patch notices from upstream publishers.
- Open pull requests to bump digests when appropriate patches arrive.
- Never treat an old PASS scan as a permanent license.

## 10. CI Gate: Resolve → Verify → Build Exact Digest → Attest → Deploy

### 10.1. Release Flow Architecture

~~~mermaid
flowchart TD
    SRC["Source code + Dockerfile"]
    PARSE["Parse all FROM, ARG, external COPY"]
    RESOLVE["Resolve image references + platform"]
    VERIFY["Allowlist, signature, provenance"]
    SCAN["SBOM, CVE, EOL, compatibility"]
    PASS{"All mandatory gates PASS?"}
    BLOCK["Block + issue/exception with owner"]
    LOCK["Pin approved digests in build"]
    BUILD["Build in controlled builder"]
    MATERIAL["Compare actual materials, source, target platform"]
    FINAL["Scan, attest, sign final image digest"]
    ADMIT["Admission/registry policy"]
    RUN["Runtime inventory + monitoring"]
    SRC --> PARSE --> RESOLVE --> VERIFY --> SCAN --> PASS
    PASS -->|No| BLOCK
    PASS -->|Yes| LOCK --> BUILD --> MATERIAL --> FINAL --> ADMIT --> RUN
~~~

**Identify the source of truth for gate results:** a script from an untrusted pull request can print “PASSED” without checking anything. Policy verification must be executed by protected jobs/services so source editors cannot bypass it. Signing identities and registry release credentials must be separated from untrusted jobs.

### 10.2. Auditable Mandatory Gates

| Gate | PASS Criteria | Action on Failure |
| --- | --- | --- |
| Repository | Registry + namespace on allowlist; clear owner | Block or require new source review |
| Digest | Reference resolves to explicit digest and platform | Block direct use of mutable tags |
| Publisher trust | Signature/identity valid per policy when required | Block, check exact trust root/identity |
| Build provenance | Builder/source/subject verified as required | Block or time-bound exception |
| SBOM/scan | Evidence matches digest/platform; CVEs triaged | Block unacceptable severities or apply policy exception |
| Lifecycle | Base OS/runtime still supported | Upgrade base or pick another source |
| License/policy | No license/compliance violations | Block release |
| Builder/runtime | All external images in graph checked | Block if unapproved stage exceptions remain |
| Actual materials | Inputs actually used by builder match approved digests | Block release, investigate resolver/cache |
| Final artifact | Final digest scanned/signed/attested, provenance bound to source | Do not promote/deploy |

A gate missing evidence must be marked **UNVERIFIED**, never defaulted to PASS. Exceptions require justification, affected assets, approver, expiration, and compensating controls; avoid perpetual or registry-wide exceptions.

### 10.3. Verification Mechanism Pseudocode

This is a **conceptual algorithm**, not an out-of-the-box API in a specific tool:

~~~text
INPUT: reviewed Dockerfile, effective build args, target platforms, trusted policy

sources = parse_external_image_sources(Dockerfile, build_args)
sources += parse_external_copy_and_named_context_sources(...)

for source in sources:
    resolved = registry.resolve(source, target_platforms)
    require approved_registry_and_repository(resolved)
    require resolved.digest is valid
    require platform_coverage_matches_targets(resolved)
    verify_signer_identity_and_subject(resolved, trusted_policy)
    verify_provenance_builder_source_subject(resolved, trusted_policy)
    verify_sbom_scan_eol_license_according_to_policy(resolved)
    record approved digest, platform, evidence id and source role

build = trusted_builder.build(
    Dockerfile,
    resolved_and_approved_image_references,
    reviewed_source_commit,
    locked_dependencies,
    approved_build_environment
)

require build.actual_materials match approved_materials
require build.source_commit and target_platform match request

final_digest = build.final_artifact_digest
scan_final_image(final_digest)
generate_or_verify_final_sbom_and_attestation(final_digest)
sign_final_artifact_with_trusted_release_identity(final_digest)
publish_and_deploy_only_approved_digest(final_digest)
~~~

In practice, stage names, automatic platform args, Dockerfile frontends, registry redirects, build context, cache, remote downloads, and CI/builder policies must all be handled. Do not rely on a naive text parser merely looking for `FROM` to declare PASS if it cannot interpret Dockerfile syntax and external inputs accurately.

### 10.4. Closing the Gap Between Check and Use (TOCTOU)

**Time of check vs. time of use** is the risk that one job verifies `repo:tag` while a build job pulls `repo:tag` at a different time. The solution is:

1. Resolve tag → digest in a trusted step.
2. Verify/scan that exact digest and platform.
3. Pass the **digest reference** into the Dockerfile/build instead of the checked tag.
4. After the build, reconcile actual materials/provenance against the approval record.
5. On mismatch, do not sign/promote the final image.

Relying solely on registry “immutable tags” is a supplementary control and should not replace recording digests in release metadata. Every image in the graph must follow this flow, including builder images and external `COPY --from` sources.

### 10.5. Example of Policy Enforcement

Insufficient:

~~~text
CI output: "Image was scanned: python:3.12"
Dockerfile later: "FROM python:3.12"
release: approved
~~~

More auditable:

~~~text
Approved source: registry.example.test/approved/python-runtime
Resolved index digest: sha256:<64_HEX_HYPOTHETICAL>
Target platform: linux/amd64
Platform manifest digest: sha256:<64_HEX_OTHER_HYPOTHETICAL>
Signer policy: verified under trusted identity rule
SBOM/scan: stored as evidence bound to digest and date
Builder materials: matched approved reference
Final artifact: sha256:<VERIFIED_FINAL_DIGEST>
Release/admission: final digest and attestation verified
~~~

Hash strings are placeholders and **must not be used as real verification results**. CI systems must store evidence IDs, identities, and timestamps while protecting logs from leaking repository tokens or sensitive information.

### 10.6. Do Not Sign the Final Image and Assume `FROM` Is Solved

A CI final image signature proves that CI (or the corresponding signer) signed an output; it **does not automatically prove** CI picked a safe base. If CI signs whatever image it builds, even from unapproved sources, signing policy ends up endorsing an insecure workflow.

Separate policies are needed for:

- **Input trust:** approved base/external image sources, digests, signer/provenance.
- **Build trust:** verified source commit, builder identity, dependency locks, CI permissions.
- **Output trust:** final image digest, SBOM/scan, provenance, signing identity.
- **Deployment trust:** admission checking the exact final digest, not just tags or arbitrary signatures.

## 11. Reviewing Dockerfiles: What Static Linting Catches and Misses

Static linting helps detect errors prior to building, but should not replace **verifying resolved artifacts**. For instance, a linter can flag `FROM` missing a tag/digest, undeclared `ARG` variables, or clearly risky Dockerfile configurations. It usually cannot independently validate registry signers/provenance, tag contents, or downloaded package versions.

### 11.1. Recommended Rule Categories

| Check Category | Example Finding | What Must Supplement It |
| --- | --- | --- |
| `FROM` syntax | Empty/invalid reference, unsuitable stage name | Actual resolution checks |
| Registry source | Image from domain/repository outside allowlist | Owner/publisher authentication |
| Digest pinning | External reference uses tag only | Exact digest, index/platform selection |
| Global `ARG` | `FROM` takes unrestricted overridable value | Inspect effective args passed by CI |
| Multi-stage | Unpinned builder/runtime stages or external `COPY --from` | Verify the entire graph |
| Platform | Hard-coded platform violating policy, target mismatch | Test on target node, scan each manifest |
| Secret hygiene | Secrets in `ARG`/`ENV`, sensitive `COPY` | Manage secret mounts and review build context |
| Mutable network input | `RUN curl`, unversioned/unsnapshotted package install | Hashes/signatures/lockfiles or repository policy |
| Default runtime | `USER root`, writable files, unneeded shell | Test non-root, read-only rootfs, and Pod security |
| Toolchain | Uncontrolled Dockerfile frontend/builder | Verify builder identity/version/provenance |

### 11.2. Common Inspection Tools

Systems may use Docker Build checks, Hadolint, Trivy config, OPA/Rego, Conftest, or internal policy engines depending on version and environment. Do not assume all rules exist or behave identically. For example, some BuildKit/Buildx versions support checking a Dockerfile without executing a full build:

~~~sh
# Run in an authorized repo/lab; may require compatible frontend/build setup.
docker buildx build --check .
~~~

The goal is catching syntax/quality issues in the Dockerfile. **A PASS result must not be treated as having verified base signatures or CVEs.** Tools may reach remote sources depending on checks/config, so abide by egress/credential policies.

### 11.3. Why Grepping `FROM` Is Not Enough

A Dockerfile can involve:

- `ARG` passed from CI overriding every reference.
- `FROM` referencing a previous stage's name.
- `COPY --from` pulling an external image without an extra `FROM` line.
- Named contexts, Dockerfile frontends, or build commands selecting specific targets.
- Platform args altering which artifact is selected.
- Line continuations, directives, comments, and newer frontend syntax.

A pipeline using `grep '^FROM ' Dockerfile` can miss whitespace, lowercase instructions, variables, and external image references. Reliable control requires a **builder-compatible Dockerfile parser** or input metadata emitted by a trusted builder, reconciled against post-build artifacts.

### 11.4. Review Build Commands, Not Just the Dockerfile

CI commands can also change:

| Parameter/Feature | Why It Matters |
| --- | --- |
| `--build-arg` | Can override base images or dependency versions |
| `--platform` | Selects different image manifests, toolchains, and output artifacts |
| `--target` | Determines which stage is built and exported |
| `--build-context` or equivalent named context | Can inject inputs from external images/repositories |
| `--secret`/`--ssh` | Supplies identity/secrets to the build; trust boundary must be managed |
| `--no-cache` and cache sources | Changes reuse state of step results |
| `--pull` where applicable | May force checking/pulling a newer base by reference; does not replace digest pinning |
| Remote builder | Builder has different machine/credentials/network than the CI runner |
| Provenance/SBOM attestations | Add evidence, though contents and signer must be verified |

If CI can modify `BASE_IMAGE` while the security gate only inspects the committed Dockerfile, **that control exists only on paper**. Reviews must cover build templates, workflow permissions, and actual outputs.

## 12. “Build Reproducibility” Has Multiple Levels — Do Not Overpromise

### 12.1. Three Goals to Distinguish

| Goal | Question | Example Evidence |
| --- | --- | --- |
| **Pinned input artifacts** | Which digests, versions, and sources were used? | Base/reference locks, dependency hashes, build materials |
| **Verifiable process** | Which builder/CI, source commit, and build args produced the output? | Signed provenance/attestation and CI audit |
| **Bit-for-bit reproducibility** | Does repeating with equivalent inputs/environment yield the exact same final bytes/digest? | Independent rebuild and output comparison |

Pinning `FROM` digests primarily supports the first goal. If package managers use mutable repositories, builds embed timestamps/random IDs, compiler/toolchain versions differ, or compression varies, final image digests can still differ across two builds. Therefore, **digest pinning alone does not make a build bit-for-bit reproducible**.

### 12.2. Variables That Alter Output

- **Timestamps:** files in context, archives, generated code, image metadata, build time.
- **Ordering:** file sorting, filesystem metadata, hash map iteration, input ordering.
- **Toolchain:** compiler, linker, package manager, Dockerfile frontend, BuildKit version.
- **Platform:** architecture/OS/variant, C compiler ABI, or CPU target.
- **Network:** remote URLs and package metadata changing over time.
- **Cache:** caches containing outputs from other environments, which can be poisoned if trust/isolation is lacking.
- **Environment:** locale, timezone, umask, build args, source epoch, permission bits.
- **Compression:** image layer encoding or exporter manifest/layer creation changing across toolchains.

These factors are not all security vulnerabilities, yet they weaken the ability to verify “which exact bytes were inspected.”

### 12.3. Reducing Variability in a Controlled Manner

When high reproducibility is required:

1. Pin base manifests/indexes and platforms; pin builders/toolchains per policy.
2. Record dependency locks, package versions, and repository snapshots where appropriate.
3. Control source commit data, context files, generated files, and timestamps.
4. Explicitly define environment variables affecting output instead of relying on developer workstation state.
5. Use authorized, audited builders/CI, avoiding caches from untrusted principals.
6. Perform independent rebuilds or comparison tests as required.
7. Retain provenance to explain inputs whenever output digests differ.

Some build tools support mechanisms like `SOURCE_DATE_EPOCH` to normalize timestamps under compatible conditions; **they do not eliminate all sources of nondeterminism**. Test empirically and inspect final artifacts.

### 12.4. Reproducibility and Security Updates Are Not Opposites

Freezing all dependencies indefinitely reproduces old outputs while preserving CVEs. A balanced model:

- **Per release:** use a verifiable set of immutable inputs.
- **Between releases:** maintain a process to advance digests, dependency locks, and toolchains.
- Re-run trust verification, tests, and SBOM/CVE triage on every change.
- Retain release history to know which artifacts are running and enable policy-compliant rollback.

Reproducibility is a capability to **explain and verify changes**, not an excuse to delay patching.

## 13. Dockerfile Examples: From Anti-Pattern to Verifiable Design

### 13.1. A Dockerfile with Multiple Unpinned Inputs

This example is **for review only, not recommended to run**:

~~~dockerfile
# ANTI-PATTERN — do not use for releases.
FROM golang:latest AS builder
WORKDIR /src
COPY . .
RUN go mod download
RUN curl -fsSL https://downloads.example.test/setup.sh | sh
RUN go build -o /out/app ./cmd/app

FROM alpine:latest
COPY --from=builder /out/app /app
CMD ["/app"]
~~~

Verifiability gaps:

1. `golang:latest` and `alpine:latest` specify neither the publisher registry path nor digests.
2. Both tags can change independently across builds.
3. Builder and runtime may differ in platform/ABI; the Go binary might still require libc if CGO is enabled.
4. The remote script can change without hash/signature checks while running in the build.
5. `COPY . .` may bring in unneeded files or secrets from the context.
6. No evidence exists that dependencies are locked/versioned per policy.
7. The user identity running the final container is unspecified; it may be root depending on the base.
8. No provenance/SBOM/scan or release control evidence exists.

### 13.2. Dockerfile Template with Explicit Inputs

The example below uses **two base references** injected by CI after resolve/verify/pin, separating compiler from runtime and running non-root. **Not runnable until real digests are provided**:

~~~dockerfile
# CI policy must supply both full digest-pinned image references.
ARG BUILDER_BASE
ARG RUNTIME_BASE

FROM --platform=$BUILDPLATFORM ${BUILDER_BASE} AS build
ARG TARGETOS
ARG TARGETARCH
WORKDIR /src

# Copy dependency metadata first to support caching as needed.
COPY go.mod go.sum ./
RUN go mod download

# Build context must already be scoped and reviewed.
COPY . .
RUN CGO_ENABLED=0 GOOS=${TARGETOS} GOARCH=${TARGETARCH} \
    go build -trimpath -o /out/app ./cmd/app

FROM ${RUNTIME_BASE} AS runtime
WORKDIR /app
COPY --from=build --chown=10001:10001 /out/app /app/app
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["/app/app"]
~~~

Accompanying conditions:

- CI selects sources, digests, and platforms for **builder + runtime**, verifying both.
- `go.mod`/`go.sum` and module repositories are governed; any `replace` directives or private modules must be vetted.
- `CGO_ENABLED=0` suits only some applications. Native dependencies, DNS, CAs, and OS behavior must be tested.
- The runtime base must provide required files/CA/timezone/app config; never disable TLS verification to compensate for missing files.
- `/app/app` is executable by UID 10001; the image/Pod operates with a read-only rootfs and minimal volumes.
- Do not copy private keys, tokens, or build caches into the runtime stage.
- Actual build materials must match both approved digests; the final image is scanned/attested/signed separately.

### 13.3. Clearer `FROM` Lines in Promoted Dockerfiles

When teams choose to store digests directly in Git instead of injecting via build args, a reviewed version might look like:

~~~dockerfile
# SKELETON: replace placeholders after verifying actual artifacts.
FROM registry.example.test/approved/go-builder:1.24@sha256:<REAL_BUILDER_DIGEST>
AS build
~~~

**Syntax warning:** the snippet above intentionally wraps lines for readability to express intent; in a real Dockerfile, `AS build` must be on the **same logical instruction as `FROM`** (or use valid line-continuation syntax), e.g.:

~~~dockerfile
# EXAMPLE SYNTAX; digest is still an invalid placeholder.
FROM registry.example.test/approved/go-builder:1.24@sha256:<REAL_BUILDER_DIGEST> AS build
~~~

Keeping digests directly in the Dockerfile makes artifact changes visible in code review, though it may generate frequent commits for patch bumps. Injecting `ARG` digests from a lock/CI system is also sound if **effective values are verified, immutable during the job, and recorded in provenance**. What matters is enforcement, not just where the hash string sits.

### 13.4. Reviewing Changes in Pull Requests

A PR changing:

~~~text
- base A: sha256:<OLD_DIGEST>
+ base A: sha256:<NEW_DIGEST>
~~~

should include:

- Source/publisher and reason for update.
- Platform manifests that changed; old and new index digests.
- Signature/provenance matching the new artifact.
- SBOM diff, CVEs fixed/introduced, and package/runtime version changes.
- Compatibility tests, image size, and application startup/resource metrics.
- Rollout window, rollback policy, and approver.

Do not expect humans to inspect layer bytes manually; require **traceable evidence** so digest updates do not turn into meaningless hex strings.

## 14. Practice A — Auditing `FROM` in a Multi-Stage Dockerfile

### 14.1. Context

A team is preparing to release the `orders-api` service to Kubernetes across two architectures: `linux/amd64` and `linux/arm64`. The application is built in Go; CI has permission to pull images from an approved registry but **does not** have access to production node Docker sockets. Your task is to **review the configuration and draft a verification plan**, without running untrusted images.

The following Dockerfile is simulated data:

~~~dockerfile
# UNSAFE SAMPLE FOR ANALYSIS.
ARG GO_BASE=golang:latest
FROM ${GO_BASE} AS compiler
WORKDIR /work
COPY . .
RUN go build -o /out/orders ./cmd/orders

FROM alpine:latest AS production
COPY --from=compiler /out/orders /usr/local/bin/orders
COPY --from=registry.example.test/assets/ca-bundle:stable /etc/ssl/certs /etc/ssl/certs
CMD ["orders"]
~~~

Explicit assumptions: `assets/ca-bundle` is an illustrative repository and may not exist; `COPY --from` with an external image is a builder feature when supported. Do not attempt to pull unapproved sources.

### 14.2. Analysis Tasks

**Step 1:** list all image inputs and how they appear:

| ID | Source | Reference Type | Risk to Verify |
| --- | --- | --- | --- |
| IN-01 | Effective value of `GO_BASE` in `FROM` | Overridable tag | Compiler provenance and pipeline args |
| IN-02 | `alpine:latest` | Mutable tag, short name | Actual registry/repository, OS support, runtime compatibility |
| IN-03 | `registry.example.test/assets/ca-bundle:stable` | External `COPY --from` | Publisher/identity, digest, and CA contents |
| IN-04 | Build context `COPY . .` | Local source/context files | Unintended secrets, generated outputs, source commit |
| IN-05 | Go dependencies during build | Module/network sources | `go.mod`/`go.sum`, source, and registry/proxy |

**Step 2:** identify the target platforms of the compiler and production stages. Does the actual build command pass `--platform`? Is the Go binary compatible with Alpine/musl runtime? A binary built without controlling `CGO_ENABLED` may depend on libc. Do not assume the build is valid simply because `go build` exited successfully.

**Step 3:** design a gate with at least five conditions:

- Approved registry/repository.
- Digests and platform manifests of all three external images.
- Signatures/provenance from publisher/builder per policy.
- SBOM, CVE/EOL, licenses, and CA/runtime changes.
- Governed dependencies and build context.
- Non-root `USER`, filesystem permissions, and Pod security compatibility.

**Step 4:** write a **structural** version of the Dockerfile with all three external image refs pinned by digest, clear stage names, and CI-controlled build args. Do not fabricate fake hash strings as if they were real.

**Step 5:** record evidence sources and gaps. If registry access is unavailable, mark signer, digest, or SBOM as `UNVERIFIED` — **never fill in PASS automatically**.

### 14.3. Guided Answer

An easily missed item is **IN-03**: external `COPY --from` also pulls external image content even though the Dockerfile only has two `FROM` lines. A second item is that `GO_BASE` can be overridden by CI without reviewers seeing it in the Dockerfile. A third item is that building for two architectures requires testing and verifying manifests/dependencies for both platforms.

A proper fix does not just replace `latest` with a short version tag; it must record or inject **verified digest references**, scope sources, and reconcile the output's build materials.

## 15. Practice B — Creating a Digest Verification Dossier for a Base

### 15.1. Preparation and Safety Rules

Select only an allowlisted image with registry read permission. If a Docker environment is unavailable, complete the exercise using the **dossier template and workflow**; do not install daemons, alter socket permissions, or create privileged containers.

Distinguish **a metadata read operation** from **a trust conclusion**:

- Inspecting a manifest or digest provides artifact identity evidence.
- Verifying a signature provides signer evidence under trust policy.
- Reading provenance provides evidence of the declared build process.
- SBOM/scan provides component/vulnerability evidence at that point in time.
- Running functional tests provides compatibility evidence, not absolute proof of zero vulnerabilities.

### 15.2. Inspecting Manifest/Index and Platforms

On a machine with Docker Buildx and appropriate registry permissions:

~~~sh
# Do not use non-allowlisted images; replace with a real approved repository.
docker buildx imagetools inspect \
  registry.example.test/approved/go-builder:1.24
~~~

Record the image index digest if present, listed platforms, and manifest digests for `linux/amd64` and `linux/arm64`. Depending on the tool/registry, output may be a manifest list or condensed info; if insufficient, use an approved OCI inspector. **Do not assume the index and child manifests share the same digest.**

### 15.3. Verifying by Subject and Identity

If organizational policy requires signature/provenance, execute via an authorized tool matching the publisher's actual profile; example command form:

~~~sh
# TEMPLATE: replace digest, signer identity, and issuer with real values.
cosign verify \
  --certificate-identity="<APPROVED_PUBLISHER_IDENTITY>" \
  --certificate-oidc-issuer="<APPROVED_ISSUER>" \
  "registry.example.test/approved/go-builder@sha256:<VERIFIED_DIGEST>"
~~~

For key-based mechanisms, use the corresponding trust key/certificate instead of identity-based options. Record tool/version, trust policy, subject digest, signer/issuer, and result. A valid signature from an unauthorized signer **does not** equal PASS.

### 15.4. Obtaining SBOM/Scan for the Exact Digest

In an environment with approved tools:

~~~sh
# Template only; cannot run until digest is replaced.
syft "registry.example.test/approved/go-builder@sha256:<VERIFIED_DIGEST>" \
  -o cyclonedx-json

trivy image \
  "registry.example.test/approved/go-builder@sha256:<VERIFIED_DIGEST>"
~~~

Tools may access registries or advisory databases and require network credentials. Do not export SBOMs containing internal package names, registry tokens, or sensitive files to unauthorized locations. Record database timestamps and scanner scope; inspect **fix availability, vendor advisories, EOL, and exploitability** rather than just counting CVEs.

### 15.5. Evidence Form Template for Submission

| Field | Value to Record | Status |
| --- | --- | --- |
| Full name | Approved registry/repository | PASS/FAIL/PENDING |
| Publisher identity | Publishing entity, documentation source | PASS/FAIL/PENDING |
| Tag discovery | Version/tag used to discover release | Informational |
| Resolved digest | Real OCI index or manifest digest | PASS/FAIL/PENDING |
| Platform | OS/arch/variant of used artifact | PASS/FAIL/PENDING |
| Signer | Key/cert/identity, trust policy, and subject | PASS/FAIL/PENDING |
| Provenance | Builder/source/materials, completeness level | PASS/FAIL/PENDING |
| SBOM | Format, source, scope, subject digest | PASS/FAIL/PENDING |
| CVE/EOL | Scan date, remediation, support status | PASS/FAIL/PENDING |
| Compatible | ABI, CA, non-root, runtime security test | PASS/FAIL/PENDING |
| Approved input | Which digest the builder will use | PASS/FAIL/PENDING |
| Owner/expiry | Responsible owner, next review date | PASS/FAIL/PENDING |

Marking a row `PENDING` can be a valid result if the learner lacks inspection access; the goal is **separating measured data from assumptions**, not fabricating evidence.

### 15.6. Observing an Image Already in Local Store (Optional)

If an image is already present in the local store and the user is permitted to read metadata:

~~~sh
# Narrow field inspection command; avoids printing full ENV.
docker image inspect \
  registry.example.test/approved/go-builder:1.24 \
  --format 'Id={{.Id}} OS={{.Os}} Architecture={{.Architecture}}'
~~~

**Do not confuse `.Id` with the registry manifest digest**: a Docker image ID is typically the local image's config digest, whereas `repo@sha256:...` can be an index or manifest digest. To prove which artifact was pulled, use repository digests/registry manifests and platform-accurate build metadata rather than comparing hashes of different object types.

### 15.7. Acceptance Criteria

A complete lab submission needs:

1. An approved image reference and source identity.
2. At least one digest with the **object type** explicitly noted (index/manifest/config).
3. Target platforms and how manifests are selected.
4. Trust policy to verify signer/provenance or explicit noting of missing evidence.
5. SBOM/CVE/EOL results or an owned plan to obtain the data.
6. A plan ensuring the build uses the approved digest, with post-build verification.

## 16. Case Study: Changing a Base Digest in an Emergency Release

### 16.1. Scenario

The `billing-api` service currently runs final image **F1**, built from base digest **B1**. A high-impact advisory is published affecting a package in B1. The publisher releases artifact **B2** on the same runtime branch. CI runs scan/verify steps and wants to put B2 into the Dockerfile.

Three options:

- **Option A:** switch to `:stable` in the Dockerfile and build immediately without recording a digest.
- **Option B:** resolve the new tag to B2, verify signer/provenance, scan SBOM/CVEs, pin digest B2, and build/test/publish F2.
- **Option C:** keep B1 since it is already pinned and signed; wait until the normal release cycle without triaging the advisory.

### 16.2. Analysis

**Option B** is the more evidence-backed workflow, provided B2 truly matches the publisher, platform, and fix, and the application passes tests. **Option A** risks TOCTOU between scan and build. **Option C** retains a potentially affected digest without a risk management decision.

Even so, B2 is not automatically “completely safe.” Check:

- Which package version fixes the advisory, and is there a backport?
- Which packages changed in B2; does it alter libc/CA/runtime behavior?
- Which builder/runtime stages also need updating?
- Does final F2 have a fresh SBOM/scan, provenance materials listing B2, and a final signature?
- Have running Pods actually switched to F2, or is the Deployment still on F1?
- If F2 has a functional regression, would rolling back reintroduce the CVE; are compensating controls available?

### 16.3. Short Decision Template

| Item | Mandatory Evidence |
| --- | --- |
| Advisory | Affected package, fix source, workload-specific risk severity |
| B2 identity | Registry/repository, digest/index/platform, publisher |
| B2 trust | Signature, provenance, SBOM/scan, EOL |
| Build F2 | Source commit, builder identity, materials containing B2 |
| Testing | Unit/integration, TLS, non-root, platform, performance/canary |
| Deployment | Final digest F2, admission PASS, accurate runtime imageID/reference |
| Exception | If unfixed: owner, deadline, compensating controls, tracking plan |
| Recovery | Artifact retention, rollback evaluated against CVE risk |

**Exercise:** act as a reviewer and write a GO/NO-GO decision containing three evidence sources, one blocking condition, and one recovery plan. Never default to GO just because the builder reported success.

## 17. Threat Paths and Incident Response When `FROM` Inputs Lose Trust

### 17.1. Scenario A — Spoofed Namespace Used as Base

**Context:** a developer enters an image name resembling a reputable publisher's repository, but the registry/namespace belongs to another party.

- **Entry point:** `FROM` instruction or `ARG BASE_IMAGE` value proposed in a PR.
- **Condition:** pipeline fails to enforce full registry/repository allowlists and specific signer identities; relies too heavily on image name or pull counts.
- **Consequence:** untrusted code/packages may enter the build or execute when containers start; impact depends on CI and Pod privileges.
- **Evidence to collect:** Dockerfile commit, effective build args, registry ownership, resolved digest, signature, provenance, SBOM, and job logs.
- **Controls:** full allowlist; verify exact publisher identity and source; policy separating untrusted PRs from release signers.

**Insufficient:** merely swapping to a familiar tag name and continuing to deploy. You must identify which artifacts were **actually used** in prior builds and their scope of impact.

### 17.2. Scenario B — Mutable Tag Mutates After Verification

**Context:** a valid tag switches to another digest between scan and build. This could be a routine update or an unauthorized change.

- **Entry point:** tag in `FROM`, `COPY --from`, or dynamic `ARG`.
- **Condition:** tag reference is scanned, and build pulls the tag without digest locking.
- **Impact:** release contains an artifact lacking evidence from the corresponding gate.
- **Evidence:** digests at both timestamps, registry audit, build input materials, final provenance.
- **Controls:** resolve → verify → pin → build same digest; reject mismatches prior to signing/promotion.

### 17.3. Scenario C — Builder Stage Replaced While Runtime Stage Is Pinned

**Context:** compiler image uses tag `stable`, while runtime image pins a signed digest. The team scans only the final runtime base.

- **Entry point:** permissions to alter builder image, compiler, build script, or dependency repo.
- **Condition:** builder is unverified and can modify outputs copied into final.
- **Impact:** final binary can be altered even though runtime layers look minimal; build secrets may be exposed.
- **Evidence:** digests of all stages, compiler/build tool versions, provenance, source commit, CI job permissions.
- **Controls:** all external images (builder, final, external copy) pass gates; isolated builds; final attestation records complete materials.

### 17.4. Scenario D — Multi-Architecture Checks Miss One Platform

**Context:** publisher provides an image index with `amd64` and `arm64`. The scanner scans only `amd64`, while the app runs on `arm64` nodes.

- **Entry point:** policy accepts the index digest broadly without scoping SBOM/scan platforms.
- **Condition:** child manifests have different packages or ABIs; reports are attached with insufficient scope.
- **Impact:** one platform runs unassessed or incompatible components.
- **Evidence:** OCI index descriptors, child manifests, per-target SBOM/scans, node architectures, runtime image references.
- **Controls:** enumerate target platforms, verify/scan within exact scope, and test on representative nodes.

### 17.5. Scenario E — Old Digest Still Has a Valid Signature

**Context:** an image was pinned and signed long ago, but a critical advisory was recently published or the OS hit EOL.

- **Entry point:** lack of re-scanning or digest update processes.
- **Condition:** affected component is present with a viable exploit path for the workload.
- **Impact:** vulnerability persists in final images/running Pods despite intact integrity.
- **Evidence:** SBOM, CVE/advisories, distro backport status, deployment final digest, and base materials.
- **Controls:** monitor CVEs over time, open tested update PRs, assign remediation owners/deadlines, and block stale versions via policy.

### 17.6. Scenario F — Registry Mirror Imports Wrong Base

**Context:** an internal mirror hosts a repository named `approved`, but imports do not check origin/signatures; many users have tag-write permissions.

- **Entry point:** importing/pushing from unallowlisted sources or overwriting tags in the mirror.
- **Condition:** pipeline trusts the mirror domain alone without binding upstream signer/digest and import origin.
- **Impact:** multiple app teams may build from unapproved sources.
- **Evidence:** registry audit, upstream → mirror mapping, digests, replication logs, IAM, signatures/attestations.
- **Controls:** verify before mirroring/promoting, separate staging from approved, tighten push permissions, and preserve complete OCI evidence.

### 17.7. Response Procedure When a Base Is Flagged Untrusted

When a publisher key leak, repository ownership hijack, malicious image, or actively exploited base CVE is reported:

1. **Identify the event:** threat type, timeframe, publisher/repository, and affected digests/platforms.
2. **Scope inventory:** locate all final images referencing those base digests in build materials; map to registries, clusters, Pods, nodes, and owners.
3. **Preserve evidence:** Dockerfiles/source commits, effective build args, OCI manifests, signatures, provenance, SBOMs, scan records, CI/registry logs, runtime telemetry.
4. **Block new releases:** suspend promotion of suspected base/final artifacts, tighten allowlists/admission where justified; document necessary operational exceptions.
5. **Assess blast radius:** inspect which binaries/packages ran at build or runtime, which CI credentials/secrets were reachable, and Pod/host privileges.
6. **Restore trusted source:** identify an alternative base or patched publisher release, verify source and digest, rebuild on a trusted builder, and emit fresh evidence.
7. **Revoke credentials as needed:** registry tokens, CI secrets, signing identities, and workload tokens that may have leaked; investigate downstream impact.
8. **Controlled rollout:** verify new final digest, run canary, check application health; phase out workloads running banned artifacts.
9. **Follow-up investigation:** if runtime/host compromise is suspected, coordinate with SOC/SRE to inspect nodes, volumes, images, and secrets—do not just swap `FROM`.
10. **Lessons learned:** fix verification policies, mirrors, IAM, caching, CI isolation, and inventory to prevent recurrence.

Do not delete registry tags/digests or investigation logs before preserving evidence per procedure. Nor should you consider an incident closed simply because a new Dockerfile has a different digest; running containers and affected credentials still require remediation.

## 18. Troubleshooting `FROM` Pinning and Input Verification

### 18.1. Common Diagnostics Table

| Symptom | Hypotheses to Check | Controlled Resolution |
| --- | --- | --- |
| `manifest unknown` after pinning | Wrong digest, deleted artifact, mirror missing object, or different media type | Verify exact repository/digest/retention; do not fall back to mutable tags |
| `no match for platform` | Digest belongs to another architecture's manifest; index lacks target | Inspect OCI index/child manifests and `--platform`; pick an approved artifact |
| Base builds on dev machine but fails in CI | Different builder/target platform, ARG override, cache, or registry endpoint | Compare effective build args, builder version, platform, and material digests |
| Signature verify fails | Different subject, wrong identity/issuer, signature stripped by mirror, changed trust root | Check publisher policy and digest; do not disable verify to rush the build |
| Provenance has valid signer but unexpected source | Builder/source/materials differ from expected release | Temporarily block, investigate workflow and attestation subject |
| SBOM missing expected package | Unrecognized by tool, different platform, different artifact, or missing scope | Verify scan target and tool coverage; do not claim “does not exist” |
| Scan on same digest differs from yesterday | CVE database/advisories updated, tool changed | Compare timestamp/database/version, re-triage |
| Build breaks after upgrading base | Runtime/library/CA/ABI, UID, entrypoint, or package changes | Run functional tests, diff SBOM/config, roll back factoring in CVE risk |
| `FROM` is pinned yet build output is unstable | Timestamps, `RUN` remote dependencies, frontend/builder/cache | Audit all inputs and environment; do not blame the digest |
| `COPY --from` pulls unexpected image | Stage name typo, external image source, named context | Inspect graph, clarify stage names, pin external references |
| CI reports verify PASS but attestation materials differ | TOCTOU, resolver/cache, build args, or missing metadata | Block final promotion, compare actual sources, fix gate |
| Image pull fails on new node | Deleted digest, missing registry permissions, unavailable platform | Check retention, IAM, mirror replication; avoid unexpected tag fallback |

### 18.2. Do Not “Fix” Issues by Widening the Trust Boundary

Unsafe reactions:

- Replacing `@sha256:<...>` with `:latest` because a digest pull failed.
- Disabling signature verification on signer mismatch without verifying the publisher.
- Allowing all registries or all publishers when a needed repo fails the gate.
- Disabling TLS certificate validation to reach a mirror.
- Using `--privileged` or mounting the host Docker socket to debug a routine build failure.
- Printing registry tokens or private signing keys into logs to “check” them.
- Skipping scans because an image is distroless and lacks a package manager.

The right approach is **identifying the failing layer**: reference/digest, registry IAM, network/TLS, platform, builder support, signature policy, provenance, compatibility, or dependencies. Then apply the minimal configuration fix, test in lab/canary, and retain evidence.

### 18.3. Three Conclusions with Distinct Confidence Levels

- **Observed:** “The `FROM` line of release F2 uses digest reference B2; build metadata confirms material B2 when F2 was created.” This states an artifact input fact and does not prove B2 is safe.
- **Policy-verified:** “Signature bound to B2 verified under publisher X's trust policy; provenance lists approved builder/source.” Must record tool, version, and evidence.
- **Hypothesis to test:** “Application error after base upgrade may relate to libc/CA changes.” Must verify via actual logs, diffs, tests, and target platforms rather than guessing from the digest change.

## 19. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| “Tag `latest` is always the newest and safest patch.” | Tags are publisher-managed labels; they guarantee neither EOL status, version, nor release hygiene. |
| “A specific version tag is definitely immutable.” | Version tags can still change digests if the registry permits; must resolve and pin. |
| “Pinning a digest is enough to trust a base image.” | Digests verify content; publisher identity, signature/provenance, CVEs, and support still matter. |
| “Signed means it cannot contain malware.” | Signatures bind artifacts to signers; signers or pipelines can still be compromised or sign buggy code. |
| “Scan PASS by tag proves the release is safe.” | If the tag moves, the scan may mismatch the built artifact; bind results to digests. |
| “Same index digest means all architectures share identical packages.” | Indexes can point to distinct child manifests per platform. |
| “Docker image ID equals registry digest.” | Image IDs are typically config digests; registry manifest/index digests can represent different objects. |
| “Runtime base is pinned, so builder image doesn't need to be.” | Builders can alter binaries or dependencies copied into the final image. |
| “Scanning `FROM` lines alone is enough.” | External `COPY --from`, named contexts, and dynamic ARGs can also fetch artifacts. |
| “`ARG BASE_IMAGE` in Git always reflects the real base.” | CI can override it; inspect effective build args/materials. |
| “`FROM scratch` eliminates all supply-chain risk.” | Binaries, compilers, sources, CAs/secrets, and runtime still require verification. |
| “Distroless means zero CVEs.” | Fewer tools do not guarantee zero vulnerable libraries or full scanner visibility. |
| “Pinned digests automatically receive patches.” | Digests are fixed; proactively bump when fixes arrive and re-scan over time. |
| “Same Dockerfile/base digest always yields bit-for-bit identical final images.” | `RUN` dependencies, timestamps, platforms, builders, caches, and metadata can differ. |
| “Signing the final image makes `FROM` inputs trustworthy.” | Output signing does not replace input verification. |
| “An internal registry mirror guarantees origin.” | Must trace upstream, IAM, signatures, digests, replication, and retention. |
| “Dockerfile frontend is not a supply-chain input.” | Frontends/builders interpret the Dockerfile and require version/trust policy. |
| “Adding `--pull` guarantees building from a verified artifact.” | `--pull` fetches newer base references; it does not replace using approved digests. |
| “No CVEs reported means no vulnerabilities.” | Scanners may miss artifacts/platforms or lack up-to-date advisories. |
| “Swapping tags is enough during an incident.” | Must map base → final → Pod and investigate CI, registry, runtime, and credentials. |

## 20. Review Questions with Explanations

**1. What does the `FROM` instruction determine in a Dockerfile?**  
It starts a new build stage from an image reference, a previous stage, or `scratch`, forming the foundation for subsequent instructions. Multiple `FROM` instructions create multiple stages and potentially multiple base sources needing verification.

**2. Is `FROM python:3.12-slim` enough for reproducible builds?**  
No. Tags can change content, and dependencies in `RUN`/context/toolchain can also vary. You must resolve/pin digests and manage other inputs.

**3. What does `FROM image@sha256:...` prove?**  
It requests the object with the matching digest, supporting content identification. It does not prove the publisher is trustworthy, packages are patched, or the runtime is secure.

**4. Why doesn't tag-plus-digest auto-apply security updates?**  
Because the digest pins the chosen artifact; when the publisher moves the tag to a new digest, the Dockerfile continues referencing the old digest until updated.

**5. Do amd64 and arm64 nodes using the same image index digest receive identical layers?**  
Not necessarily. The index points to distinct manifests/layers per target platform; scan and test each actual platform.

**6. How do `BUILDPLATFORM` and `TARGETPLATFORM` differ?**  
BUILDPLATFORM is the platform where the builder runs; TARGETPLATFORM is the target of the produced artifact. A builder stage can run on BUILDPLATFORM and cross-compile for TARGETPLATFORM when supported by the toolchain.

**7. Why must `ARG BASE_IMAGE` be reviewed alongside the CI workflow?**  
Its value can be overridden at build time; the Dockerfile default does not guarantee the effective input. CI must verify the actual ref/digest used by the builder.

**8. In a multi-stage build copying only a binary to runtime, does the builder still need verification?**  
Yes. The builder/compiler and dependencies can influence the binary; a clean runtime stage does not prove the binary creation process was trustworthy.

**9. How does `COPY --from` referencing an external image differ from an internal stage?**  
External sources can pull a separate image requiring pinning/verification; internal stages must be traced back to their source chain. Graph analysis distinguishes them.

**10. Why doesn't pinning `FROM` alone prevent variance from `apt-get update`?**  
Because repository metadata and package versions change over time. Version constraints, signed sources, snapshots, or proper dependency update workflows are needed.

**11. Is a signature from a major OIDC issuer enough to prove an image came from the right publisher?**  
No. You must bind the certificate identity/workflow and subject digest to the authorized publisher; an issuer alone is overly broad.

**12. Does provenance prove a build is bit-for-bit reproducible?**  
Not automatically. Provenance describes sources/processes/build materials within collected scope; proving reproducibility requires independent rebuilds/comparisons under controlled conditions.

**13. Why must CVE scans on the same digest be re-run?**  
Because advisory databases and vulnerability intelligence update continuously while the image digest remains static. Risk status can change even though the artifact has not.

**14. Are a Docker image ID and an OCI manifest digest always the same?**  
No. Image IDs generally reference config objects, whereas registry digests may reference image manifests or multi-platform indexes. Record the exact object type being compared.

**15. What is the risk of verifying a tag in the morning and building from that tag in the afternoon?**  
TOCTOU: the tag may change digests. Resolve, verify, and build from the same digest reference, then reconcile materials.

**16. Should `FROM scratch` be used to avoid all source verification?**  
No. Scratch omits an upstream base, but copied binaries/toolchains/dependencies and all files must still be controlled; CA, DNS, runtime permissions, and platforms also need testing.

**17. Does `docker buildx build --check` passing prove the base signature is valid?**  
No. Build checks mainly catch Dockerfile issues per builder capabilities; dedicated cryptographic artifact verification and trust policies are required.

**18. Why can't an internal registry mirror serve as the sole proof of trust?**  
Mirrors can import untrusted images or serve stale tags; upstream provenance, digests, signatures, IAM, retention, and auditing are needed.

**19. If a new digest breaks the application while the old digest has a severe CVE, how should you respond?**  
Assess risk/exploitability and impact, locate a fix/alternative base, run canary tests, and consider compensating controls; rollbacks must follow security policy rather than blindly prioritizing functionality.

**20. When a base image is suspected of compromise, what evidence identifies affected workloads?**  
Base digest and platform → build materials/provenance → final image digest → registry/deployment → running Pods; combined with SBOMs, CVEs, signatures, logs, and owners.

## 21. Verifiable `FROM` Pre-Release Checklist

### 21.1. Per External Image Source

- **Valid source:** full registry/repository is on the allowlist; publisher identity has evidence.
- **Clear artifact:** approved digest reference distinguishes index vs. manifest; target platforms are enumerated.
- **Signer:** signature verified against key/identity, issuer, and real subject digest where policy requires.
- **Provenance:** builder, source, commit, materials, and subject digest comply with policy.
- **SBOM/CVE:** scanned for exact digest/platform with current advisories and risk-triaged findings.
- **Lifecycle:** OS/runtime, tag/release stream, and critical packages remain maintained.
- **Compatibility:** libc, CA, timezone, CPU architecture, user/permissions, and runtime settings tested.
- **Update tracking:** assigned owner, upstream schedule/alerts, and PR workflow for digest bumps.

### 21.2. Entire Dockerfile/Build

- **Multi-stage:** all `FROM`, builder/runtime, and external `COPY --from` sources inventoried.
- **ARG:** effective build args inspected, no out-of-policy base overrides.
- **Platform:** BUILDPLATFORM/TARGETPLATFORM/TARGETOS/TARGETARCH accurate; all released platforms scanned.
- **Build context:** source commit, `.dockerignore`, symlinks, file modes, and generated artifacts governed.
- **Dependencies:** package managers, lockfiles, repository snapshots/hashes, and remote downloads governed by policy.
- **Secrets:** no secrets in `ARG`/`ENV`/layers/logs; build secret mounts properly scoped and short-lived.
- **Toolchain:** builder identity/version, Dockerfile frontend, and cache sources reviewed.
- **Runtime:** final image free of unneeded toolchains/credentials; app runs non-root with suitable Pod seccomp/LSM/capabilities.
- **Build evidence:** actual materials reconciled against approved digests; mismatches block release.
- **Final artifact:** final digest has SBOM/scan/provenance/signature tied to verified source and build.
- **Admission:** registry/Kubernetes policies verify final digest/identity, not just tags.
- **Recoverability:** artifact retention, canary/rollback, and supply-chain incident runbooks maintained.

### 21.3. Standard Verification Statement Template

> “The release of service `orders-api` selected builder and runtime bases via the repository allowlist. Each input was resolved to a digest for the target platform, checked for publisher identity/attestation per policy, and scanned at a recorded timestamp. The builder consumed the approved digests; final artifact provenance was reconciled against the source commit and materials; the final image was signed and deployed by digest. Open exceptions have assigned owners and expirations.”

This is a **reporting template**, not a claim that a specific system has passed all gates. In actual practice, attach specific evidence IDs, timestamps, repositories/digests/platforms, and real results.

### Summary

**`FROM` is the first anchor of trust in a build stage, not the end of the supply chain.** Tags aid version discovery; digests identify artifacts; signatures/provenance verify identity and process; SBOMs/CVEs/support/compatibility evaluate risk. Multi-stage Dockerfiles, `ARG`, platforms, external `COPY`, package repositories, and builders can all introduce inputs needing control.

Secure Dockerfile design goes beyond writing `@sha256`. It is a lifecycle: **verify source → choose platform → use exact digest → verify all additional inputs → sign and deploy final artifact → update under control**. When a pipeline preserves evidence from `FROM` to the running Pod, DevSecOps teams patch faster, detect supply-chain drift, and limit the blast radius of untrusted source images on applications and hosts.
