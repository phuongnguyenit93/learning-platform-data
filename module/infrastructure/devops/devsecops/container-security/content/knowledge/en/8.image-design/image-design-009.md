# Multi-Architecture Images and Per-Platform Component Differences

> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Chapter:** Image Design  
> **Topic:** Multi-Architecture Images and Per-Platform Component Differences  
>
> **Central Question:** The same name `registry.example.com/team/api:v2.4.0` runs on x86-64 and ARM64 nodes. Why can **a single tag or single image index digest** still resolve to two different sets of binaries, libraries, packages, and CVE scan results? How must you build, test, sign, and verify so both platforms are trustworthy?

## 1. Learning Objectives and DevSecOps Scope

Container images are artifacts built, distributed via registries, and selected by runtimes to launch applications. When infrastructure spans multiple CPU/OS types, one image name can represent a **collection of platform-specific images**. This convenience streamlines operations while expanding testing, dependency governance, SBOM, provenance, and security policy scope.

After this lesson, learners can:

1. Distinguish `linux/amd64`, `linux/arm64`, `linux/arm/v7`, `windows/amd64`, and the meaning of **OS, architecture, variant, and OS version**.
2. Explain the roles of **OCI image index/manifest list**, **image manifest**, config, and layer blobs.
3. Distinguish **top-level index digest** from **child manifest digest**, Docker image ID/config digest, and tag.
4. Describe how Docker/container runtimes pick child images by daemon/node platform and the effect of `--platform`.
5. Compare **native**, **emulated/QEMU**, and **cross-compiled** builds in Docker Buildx.
6. Write multi-stage Dockerfiles using `BUILDPLATFORM`, `TARGETOS`, `TARGETARCH`, and `TARGETVARIANT` accurately.
7. Identify per-architecture differences in binary ABIs, C libraries, drivers/runtimes, CPU features, OS packages, and dependencies.
8. Produce **per-child-manifest/platform SBOMs and vulnerability scans**, instead of relying on index-only or single-architecture checks.
9. Bind signatures, provenance/attestations, artifact identities, and release gates to **exact object digests and platforms**.
10. Troubleshoot `no matching manifest`, `exec format error`, missing packages, unsupported emulation, and Kubernetes rollout mismatches.
11. Design build/scan/test/promote/deploy/rollback workflows for heterogeneous node pools.
12. Perform safe read-only registry inspection, platform verification, and CI/manifest review labs.

**Module connection:** this directly reinforces minimal/trusted image design, scanning/SBOMs, registry security, Linux capabilities/host hardening, secrets, Pod/Kubernetes policies, runtime telemetry, and incident response. Even a digest-pinned image must be checked **across every deployed platform's contents**.

## 2. What Does "Platform" Mean in the Image Ecosystem?

### 2.1. The OS/Architecture/Variant Tuple

Core platform fields in an OCI image descriptor typically include:

- **`os`:** target operating system, e.g., `linux` or `windows`.
- **`architecture`:** CPU architecture per OCI/Go naming conventions, e.g., `amd64`, `arm64`, `arm`.
- **`variant`:** architecture variant where needed, commonly `v6` or `v7` for 32-bit ARM.
- **`os.version`/`os.features`** and additional platform-specific fields: important for compatibility, notably in Windows containers.

Common notation:

```text
<os>/<architecture>[/<variant>]

linux/amd64
linux/arm64
linux/arm/v7
linux/ppc64le
linux/s390x
windows/amd64
```

Not every image is published for every platform; inspect the image index itself. Never assume a tag includes ARM64 merely because AMD64 exists.

### 2.2. Linux and Docker Architecture Names Can Differ

| Common Linux / Tool Output | OCI / Docker Architecture | Meaning |
|---|---|---|
| `x86_64` from `uname -m` | `amd64` | 64-bit x86 architecture |
| `aarch64` from `uname -m` | `arm64` | 64-bit ARM architecture |
| `armv7l` in some environments | `arm/v7` | 32-bit ARM v7 variant; verify in practice |
| `i686` / `i386` | `386` | 32-bit x86; check runtime support |

Do not feed raw `uname -m` strings straight into platform names without an explicit mapping layer. Above all, check the **daemon host**, not just the terminal running Docker CLI: an `amd64` CLI can drive a remote ARM64 daemon.

### 2.3. Architecture Does Not Imply Exact CPU Instruction Sets

Two CPUs both labeled `linux/amd64` can differ in **AVX, SSE, AES, or x86-64 microarchitecture levels**; two ARM64 CPUs can differ in instruction extensions. Basic Docker/OCI platform labels **do not encode every CPU feature**.

Examples:

- A Go binary compiled with `GOAMD64=v3` can require instructions absent from older baseline amd64 nodes.
- A native library compiled with `-march=native` on a build host may crash on older CPUs even though both report `linux/amd64`.
- An image needing GPU kernel/user-space drivers needs matching host devices and drivers beyond `linux/amd64`.

**Practical check:** compile for the lowest CPU feature baseline across your node pool, or schedule workloads strictly onto nodes with verified CPU features using governed rules.

## 3. Image Index, Image Manifest, and Layers Are Distinct Objects

### 3.1. A Top-Level Index Is a Selection List, Not a Filesystem

An OCI image index (or Docker manifest list) holds **descriptors** for child manifests plus platform selection metadata. It contains no runnable root filesystem itself. Runtimes pick a matching image manifest, then pull its config and layers to construct the container filesystem.

```mermaid
flowchart TD
    REF["Repository:tag or repository@sha256:index"] --> IDX["OCI image index, digest I"]
    IDX -->|"linux/amd64"| X86["Image manifest amd64, digest M1"]
    IDX -->|"linux/arm64"| ARM["Image manifest arm64, digest M2"]
    X86 --> CFG1["Image config: entrypoint, env, user, rootfs"]
    X86 --> L1["Layers: x86-64 binary, OS packages, app files"]
    ARM --> CFG2["Image config: entrypoint, env, user, rootfs"]
    ARM --> L2["Layers: ARM64 binary, OS packages, app files"]
```

A single-platform image can reference a manifest directly without an image index. An index can also include metadata/attestation descriptors alongside runnable platforms.

### 3.2. Contents at Each Level

| Level | Contents | Key Takeaway |
|---|---|---|
| **Tag** | Reference pointing to current manifest/index in registry | Mapping is mutable |
| **Index / manifest list** | Descriptors, digests, media types, platforms, annotations | One index digest can point to diverse children |
| **Image manifest** | Config descriptor + list of layer blobs | Typically bound to one platform |
| **Image config** | OS, architecture, environment, entrypoint, user, rootfs diff IDs, metadata | Has its own digest; usually source of Docker Image ID |
| **Layer blob** | Filesystem contents as tar/compressed blob | Has its own digest; differs across architectures |
| **Attestations / SBOM artifacts** | Origin, dependency, scan, or signature evidence per storage model | Must know whether they target index or child digests |

### 3.3. Index Digest Differs from Child Digests

Suppose the registry returns:

```text
team/api:v2.4.0
    index:   sha256:INDEX
       ├── linux/amd64: sha256:AMD64-MANIFEST
       └── linux/arm64: sha256:ARM64-MANIFEST
```

Strings after `sha256:` are **illustrative notation**, not valid digests. Real SHA-256 digests are 64 hexadecimal digits.

**Pinning `team/api@sha256:<INDEX>`** pins the index's bytes and thus locks the child descriptors inside it. An amd64 node still pulls the amd64 manifest; an arm64 node still pulls the arm64 manifest. Two nodes **do not run identical binaries** merely because they share the top-level index digest.

Pinning `@sha256:<AMD64-MANIFEST>` locks only the amd64 manifest; on an ARM64 node it will fail or require compatible emulation.

### 3.4. Why Do Same-Source Builds Have Different Digests?

Beyond machine code, image configs/layers differ by:

- Package architectures (`amd64` vs. `arm64`) and dependency resolution.
- Library versions, native addons, JNI wheels/JARs, `.so` files.
- Compiler targets/flags and ABIs.
- Base-image child selected when `FROM` points to an index.
- Image metadata/labels/timestamps, layer compression, and index descriptors.
- Attestations or builder/registry representations.

Never assume **different digests equal compromise**; inspect exact objects and build inputs first. Conversely, sharing a top-level index digest **does not guarantee** both children share the same CVE profile.

## 4. How Runtimes Select a Platform on Pull and Startup

### 4.1. Resolution Flow

When a client requests `registry.example.invalid/team/api:v2.4.0`:

1. Registry resolves tag to top-level object (manifest or index).
2. If an index, runtime inspects descriptors and picks the platform matching the host/container launch request.
3. Runtime fetches the child manifest, config, and layer blobs.
4. Registry/client may serve cached blobs by content digest.
5. Runtime builds the filesystem and starts the process on the node kernel within OS/ABI limits.
6. If no matching child platform exists, pull/startup fails.

```mermaid
flowchart TD
    A["Image reference from CLI/Kubernetes"] --> B["Resolve tag/digest at registry"]
    B --> C{"Top-level is image index?"}
    C -->|"No"| D["Use direct image manifest"]
    C -->|"Yes"| E["Find matching child platform"]
    E --> F{"Matching manifest exists?"}
    F -->|"No"| X["No matching manifest / unsupported platform"]
    F -->|"Yes"| D
    D --> G["Pull config and layers by digest"]
    G --> H["Check compatibility and execute process"]
    H --> I{"Binary and ABI runnable?"}
    I -->|"No"| J["exec format error / loader error / illegal instruction"]
    I -->|"Yes"| K["Container starts"]
```

Each error string is **one symptom**; multiple causes can trigger the same message, so verify with logs and evidence.

### 4.2. Docker CLI Behavior and `--platform`

Running:

```bash
docker run --rm --platform linux/amd64 alpine:3.21 uname -m
```

**requests** the amd64 platform. If the real host is ARM64, the command may:

- Run under emulation if the platform already has configured support;
- Fail for lack of suitable emulation;
- Fail due to incompatible manifests or binaries.

**`--platform` neither installs QEMU, turns physical ARM64 CPUs into x86, nor supplies missing syscalls/ABIs.** Never use it to force production execution without evaluating performance and threat models.

### 4.3. Caching and Image IDs

A host that pulled one child image can cache that child. Docker Image ID usually reflects the **config digest** of a local image; `RepoDigests` stores recorded repository digest references. Never mistake `docker image inspect .Id` for an **OCI index digest**.

When investigating a Pod or container, record:

- Reference in spec/config (tag or digest).
- Verified top-level digest from the registry.
- Actual selected child digest/platform.
- Runtime-reported `imageID` and which object type it represents.
- Node architecture, kernel, and runtime version.

**A single bare `sha256` string is ambiguous** unless its object type is recorded.

## 5. Multi-Architecture Image Build Approaches

### 5.1. Three Common Approaches

| Approach | Where Build Steps Execute | Advantages | Trade-Offs / Risks |
|---|---|---|---|
| **Native builds** | Workers/nodes running each exact architecture | High compatibility/performance for native toolchains | Requires managing multiple builders/nodes and aggregating artifacts |
| **Emulated builds** | Building foreign architecture via QEMU/binfmt or equivalent | Convenient single-machine testing | Can be slow, misses some syscalls/CPU features, differs from real hardware |
| **Cross-compilation** | Compiler runs on build arch yet emits target arch binary | Fast with supporting toolchains; minimal emulation | Native dependencies, CGO/JNI/system libs must align with target ABI |

Approaches can be **combined**: cross-compile Go on one builder, then run **native** integration tests on per-architecture CI runners.

### 5.2. Native Builds

Uses `amd64` and `arm64` builder instances/workers to run build steps, tests, and package managers natively on each architecture.

Strengths:

- No CPU emulation for most build steps.
- Tests real library and loader behavior on target architectures.
- Enables realistic performance benchmarking.

Security requirements:

- Manage build worker identities; never mix production nodes with untrusted builds.
- Keep toolchains/versions/policies consistent across workers.
- Record provenance for **each platform artifact**.
- Control how manifests assemble into indexes and sign exact digests post-push.
- Isolate caches, registry tokens, and build secrets per worker.

### 5.3. QEMU and `binfmt_misc`

On an `amd64` builder, QEMU user-mode/binfmt lets certain ARM64 binaries execute under emulation. Docker Buildx can leverage an environment with properly configured emulation.

**Do not assume:**

- QEMU is always installed.
- Every CPU instruction or kernel feature is emulated faithfully.
- Performance suffices for production.
- Emulated integration tests replace testing on real ARM64 hardware.
- `binfmt` can be reconfigured without host privileges.

Registering `binfmt` and kernel/runtime tweaks on builders normally require host admin privileges; these labs **do not require** installing `binfmt` or running privileged containers for emulation.

### 5.4. Cross-Compilation

Cross-compilation fits certain toolchains cleanly, such as pure Go (`CGO_ENABLED=0`), Rust with configured targets/linkers, or C/C++ with cross-toolchains.

Pay attention to:

- Compiler targets exact architecture/ABI.
- Native packages/libraries come from the **target**, never mixed with host build-arch libs.
- CPU feature baseline fits the node pool.
- OS/syscall behavior and runtime library compatibility hold.
- Run real runtime tests on representative nodes for each platform.

Cross-compilation can succeed at build time yet yield a binary that **crashes at startup** if target linkers/loaders or native dependencies mismatch.

## 6. Docker Buildx: Concepts Needed Before Writing the Dockerfile

### 6.1. `--platform` at Build Time

Example Docker Buildx syntax:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.invalid/team/api:build-1042 \
  --push \
  .
```

This is a **CI workflow example for authorized registries**—do not run verbatim because the hostname is fictitious. Multi-platform builds require builder drivers supporting multi-platform outputs and native/emulated/cross-compiled execution. Depending on image store and Buildx driver, exporting multi-platform images **into a local Docker Engine** is not always supported; outputs typically push to a registry or compatible image store.

### 6.2. BuildKit Automatic Platform Variables

Common variables:

| Build Argument | Meaning |
|---|---|
| `BUILDPLATFORM` | OS/architecture[/variant] of the builder executing the stage |
| `TARGETPLATFORM` | OS/architecture[/variant] of the requested output |
| `TARGETOS` | Target platform OS |
| `TARGETARCH` | Target platform architecture |
| `TARGETVARIANT` | Target platform variant if applicable |
| `BUILDOS`, `BUILDARCH` | Build platform OS and architecture |

BuildKit provides **automatic platform ARGs** in global scope. To reference them inside `RUN` within a build stage, **redeclare `ARG TARGETOS TARGETARCH...` inside that stage**.

A stage starting with `FROM --platform=$BUILDPLATFORM` executes on the build platform even while building artifacts for `TARGETPLATFORM`. Used properly, it speeds cross-builds; used carelessly, it copies wrong-architecture binaries into the final image.

### 6.3. `FROM` Automatically Selects the Base Image Child

When writing:

```dockerfile
FROM alpine:3.21
```

BuildKit selects the platform manifest matching the stage's platform. If `alpine:3.21` points to an amd64/arm64 index, **the two build targets pull different base layers**.

To protect reproducibility, pin the **base index digest**, then record the actual child manifest used per platform. Pinning an amd64 child digest inside an arm64-targeted stage causes errors or misbuilds.

### 6.4. Separating Build Stage from Runtime Stage

A cross-build pattern:

```text
Build stage:
  runs on BUILDPLATFORM
  compiler uses TARGETOS/TARGETARCH/TARGETVARIANT
  emits binary for TARGETPLATFORM

Runtime stage:
  root filesystem and loader match TARGETPLATFORM
  copies target binary from build stage
  runs functional tests on representative platform nodes
```

Never confuse `BUILDPLATFORM` and `TARGETPLATFORM`: they match during native builds yet **diverge** during cross-builds.

## 7. Example Dockerfile: Go Service Cross-Compiled for `amd64` and `arm64`

### 7.1. Self-Contained Academic Example

Suppose source has one file `main.go` running an HTTP server without CGO/native dependencies:

```go
package main

import (
    "fmt"
    "net/http"
    "runtime"
)

func main() {
    http.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
        fmt.Fprintf(w, "hello platform=%s/%s\n", runtime.GOOS, runtime.GOARCH)
    })
    if err := http.ListenAndServe(":8080", nil); err != nil {
        panic(err)
    }
}
```

Example Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1

# Run Go build stage on builder architecture.
FROM --platform=$BUILDPLATFORM golang:1.24 AS build
WORKDIR /src

ARG TARGETOS
ARG TARGETARCH
ARG TARGETVARIANT

COPY main.go .
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -ldflags="-s -w" -o /out/server ./main.go

# Final stage pulls base image matching target platform.
FROM --platform=$TARGETPLATFORM alpine:3.21
COPY --from=build /out/server /usr/local/bin/server

USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["/usr/local/bin/server"]
```

**Important:** this example uses version tags for ease of lab testing. Production releases should **pin approved base image index/manifest digests** and refresh via CVE workflows. Building for `arm64` on `amd64` **means only that the compiler emitted an arm64 binary**, not that it has been tested or policy-verified on ARM64 nodes.

### 7.2. What This Example Intentionally Omits

- No TLS/auth/authorization on HTTP service; this is a platform-logic lab—**never expose to public internet**.
- Go compiler/Alpine base unpinned; production must track exact dependency identities.
- No SBOM, CVE scan, signing, or provenance shown yet.
- No read-only rootfs/seccomp/CPU/memory limits in a runtime manifest yet.
- Does not prove CGO can be disabled for every Go app.
- Does not configure CPU microarchitecture levels/`TARGETVARIANT`; simplified example omits variant handling.

### 7.3. Post-Build Checks

Checks to verify:

1. `file`/ELF metadata or equivalent tools confirm expected binary architecture.
2. Child manifest's image config shows correct `os`/`architecture`.
3. Containers actually run on **native amd64/arm64 nodes**, not just Buildx reporting success.
4. Endpoint returns expected `runtime.GOOS/runtime.GOARCH`; app functionality works.
5. Non-root, seccomp/capabilities/filesystem/network policies apply cleanly.
6. SBOMs/scans/provenance exist for each artifact/platform.

**Warning:** pure Go cross-compiling cleanly does not mean CGO, OS-specific calls, or native plugins are portable.

## 8. Differences in Base Images and Package Managers

### 8.1. "Same Tag" Does Not Mean Same Package Bytes

For instance, child manifests of `debian:bookworm` or `alpine:3.21` can differ in:

- Same source package name/version, yet **different binary builds** per architecture.
- Different package versions/availability due to repo support/backports.
- Different dependency graphs when some packages exist on only one architecture.
- Different ELF machine code in native libraries.
- Different kernel ABI/interface assumptions at runtime.

When `FROM` picks each child base, amd64 and arm64 layer blobs/binary packages **are never byte-identical** merely because distro/tag names match.

### 8.2. Package Ecosystems Use Different Architecture Names

| Ecosystem | Common Naming | What to Reconcile |
|---|---|---|
| Debian/Ubuntu packages | `amd64`, `arm64`, `armhf`... | Package architectures and apt repo availability |
| Alpine APK | `x86_64`, `aarch64`, `armv7`... | Never pass OCI names blindly to `apk` |
| RPM distributions | `x86_64`, `aarch64`... | RPM architecture, repos, glibc/drivers |
| Go | `GOARCH=amd64`, `GOARCH=arm64` | Compiler build targets and CPU levels |
| Python wheels | Platform/ABI tags, e.g., `manylinux_*_aarch64` | Prebuilt wheel exists or source build triggered? |
| Node native addons | N-API ABI, native `.node` binaries per OS/arch | Package install/binding matches target? |
| Java JNI/native libs | `.so`/`.dll` per platform | "Pure Java" apps still carry native dependencies |

When a Dockerfile executes `RUN apk add ...` or `RUN apt-get install ...` in a platform stage, the package manager operates for **the stage's platform** (natively or emulated), not necessarily the build host's packages.

### 8.3. `glibc`, `musl`, and Loaders

Even within `linux/amd64` or `linux/arm64`, binaries depend on:

- C library ABI: **glibc** vs. **musl**.
- Dynamic loader path (ELF interpreter).
- Shared library versions and symbol compatibility.
- CPU instruction extensions.
- Kernel syscall support and seccomp policies.
- Framework/native plugin ABI expectations.

For example, a binary dynamically linked against glibc will fail inside a musl-based Alpine runtime even when **architecture labels match completely**.

Never jump to assuming `exec format error` always means wrong CPU architecture. Missing loaders, missing execute bits, missing shebangs/shells, or wrong OS/ABI can also break startup; inspect logs and file metadata.

## 9. Application Components That Vary by Platform

### 9.1. Python: Wheels and C Extensions

A Python package may:

- Ship a **pure-Python wheel** usable across platforms.
- Ship native wheels specific to `x86_64`/`aarch64` and glibc/musl.
- Lack a wheel on one platform, forcing `pip` to compile native extensions from source.
- Pull extra system packages/compilers on ARM64.

Those differences change:

- Build duration and reliability.
- Package and shared library lists in the SBOM.
- Vulnerability footprint.
- Exposure from compilers/downloads/build scripts.
- Image size and runtime behavior.

**Controls:** lock dependencies with lockfiles/hashes where supported, verify wheel tags, scan final outputs per platform, and test native extensions on target nodes.

### 9.2. Node.js: Native Addons

Node packages may be pure JS or native binary modules (`.node`) compiled per architecture/ABI. A misconfigured build stage can copy an `amd64` addon into an `arm64` final image.

Common failures: module load errors, wrong ELF class, missing shared libs, or runtime crashes. `npm install` succeeding on the builder is insufficient; execute the app on the target platform.

### 9.3. JVM and Bytecode Languages

Java bytecode is portable, yet:

- JVM runtime binaries are OS/architecture-specific.
- JNI bindings and native libraries differ.
- TLS/crypto providers, font libraries, DB drivers, and instrumentation agents may contain native code.
- Base JRE images have per-platform package/CVE profiles.

"Write once, run anywhere" Java never removes the need for **per-architecture SBOMs and runtime tests**.

### 9.4. C/C++ and Rust

These ecosystems often require:

- Cross-compilers and target-ABI sysroots.
- Matching runtime linkers/libraries.
- Target-specific assembly, SIMD/NEON, or CPU intrinsics.
- Target-scoped `pkg-config`/library search paths.
- Static vs. dynamic linking trade-offs with distinct security implications.

**Evaluate image contents by actual built artifacts**, not just source language.

## 10. When Is a "Multi-Platform" Image Actually Unsafe?

### 10.1. One Architecture Tested, the Other Ignored

A pipeline might:

1. Build amd64 and arm64.
2. Run unit/integration tests only on amd64.
3. Generate SBOMs and scan only amd64.
4. Tag `:release` onto an index holding both children.
5. Let the Kubernetes scheduler place Pods on ARM64 nodes.

The image tag/index is "multi-arch," yet **security testing covers amd64 only**. Any dependency shifts or compile bugs in the ARM64 child reach production undetected.

### 10.2. Three Independent Verification Layers

| Question | Proper Evidence |
|---|---|
| **Were all platforms built?** | Index descriptors list expected child platforms |
| **Do they run cleanly on real nodes?** | Native runtime/integration tests per platform and kernel version |
| **Does every child pass security policy?** | SBOM, vulnerability scans, signatures/provenance, and admission evidence per digest/platform |

Never use "Buildx push succeeded" as a substitute for any of these layers.

### 10.3. Documented Trade-Offs

If one platform lacks adequate support (e.g., ARM64 depends on an unsupported native driver), safer choices include:

- **Omit publishing the child manifest** for that architecture;
- Constrain Kubernetes scheduling to tested node pools;
- Mark the unsupported architecture **blocked** in release gates;
- Track support in backlog with an owner instead of forcing emulation or disabling security policies.

Avoid "faking" platform manifest metadata for incompatible binaries: runtime failures are worse and harder to diagnose.

## 11. SBOMs Must Bind to Exact Image Digests and Platforms

### 11.1. "One Tag, One SBOM" Can Be a False Assumption

An **SBOM (Software Bill of Materials)** describes software components and relationships in an artifact. For multi-architecture images:

- The amd64 child may contain the amd64 build of `libfoo`.
- The arm64 child may contain a different version of `libfoo`, or omit it entirely.
- Python/Node/Java native dependencies can pull platform-specific packages.
- Even packages sharing name/version have different binary bytes; advisories and exploitability can differ.

Scanning only the amd64 child's rootfs does not cover arm64. A "tag-labeled" SBOM lacking digest and platform loses track of **which artifact** it describes once tags move.

### 11.2. SBOM Binding Model

```mermaid
flowchart TD
    IDX["Release index digest I"] --> M1["Child amd64 digest M1"]
    IDX --> M2["Child arm64 digest M2"]
    M1 --> SB1["SBOM amd64, subject M1"]
    M2 --> SB2["SBOM arm64, subject M2"]
    M1 --> V1["Scan amd64 with DB version/time"]
    M2 --> V2["Scan arm64 with DB version/time"]
    SB1 --> G["Release gate: full coverage, right identity"]
    SB2 --> G
    V1 --> G
    V2 --> G
```

Tools may generate a **combined SBOM** for an index or attach child SBOMs as attestations. That is a format/tooling choice; release gates must still prove **every deployed platform is covered**.

### 11.3. Minimum SBOM Metadata

| Field | Why Needed? |
|---|---|
| Repository and registry | Identifies artifact source |
| Top-level index digest | Links to the release |
| Child manifest digest | Binds SBOM to exact image rootfs/config |
| `os/architecture/variant` | Distinguishes platforms |
| Tool + version | Interprets results and parser limits |
| Scan/creation timestamp UTC | Records when evidence was generated |
| Dependency/package identifiers | PURLs, distro package IDs, versions/architectures where available |
| Source/build provenance reference | Links artifact to build job/commit |
| Signature/attestation subject | Verifies who created/approved evidence |

**Note:** actual SBOM fields differ between SPDX and CycloneDX; never invent ad-hoc fields and claim schema compliance. The table lists information that must be **linked or mapped**, not necessarily stuffed into a single JSON object.

### 11.4. Testing Real Coverage

Suppose index I has two children. A sound gate must catch:

- SBOM exists for M1, missing for M2.
- M2's SBOM was generated from a tag already pointing to a **different index**.
- M1's SBOM carries platform label `arm64` due to bad metadata.
- Scan report says "PASS" without database version or target digest.
- The **base image** SBOM was mistakenly substituted for the **final application image** SBOM.

Only after verifying `I → {M1, M2}` mappings and subject-matched evidence can coverage be declared complete within scope.

## 12. Vulnerability Scanning by Architecture

### 12.1. Types of Security Differences

| Root Cause | Potential Consequence |
|---|---|
| Base image children use different package versions | Different CVE findings |
| Native library exists only on amd64 | A CVE may affect amd64 exclusively |
| ARM64 builds from source lacking binary packages | Adds compilers/toolchains or unexpected dependencies |
| Distro backports fixes differently per architecture | Version strings alone fail to settle vulnerability status |
| Binaries use architecture-specific CPU features/drivers | Distinct attack surfaces and runtime compatibility |
| Scanner lacks support for one child's OS/package DB | Blind spot: `UNKNOWN`, never `PASS` |
| Minimal child lacks package manager DB | Harder package inventory; supplement with build SBOM/provenance |
| Cross-built native plugin for wrong platform | Fails to load, or falls back to alternate runtime code |

### 12.2. Vulnerability Severity Is More Than CVSS

When scanners flag a CVE on one or more child images, remediation decisions must check:

- Is the package/binary actually present in that child artifact?
- Did the distro vendor backport a patch?
- Is the flaw reachable from how the app uses the library?
- What capabilities/LSM/seccomp, network exposure, and credentials does the container hold?
- Are host/kernel/drivers affected outside the image?
- Which platforms are actually authorized for deployment?
- Is a fixed version available for that platform, or must support be paused?

**Never use** an AMD64 scan result to declare arm64 "CVE-free." Conversely, a CVE affecting only the ARM64 child does not necessarily affect x86 workloads identically.

### 12.3. Hypothetical Scanner Matrix

| Artifact | Platform | Hypothetical Component | Check Result | Action |
|---|---|---|---|---|
| M1 | `linux/amd64` | `libalpha 1.x` | High CVE-A | Check vendor advisory and bump dependency |
| M2 | `linux/arm64` | `libalpha 1.y` | CVE-A absent | Verify DB coverage and package matching |
| M1 | `linux/amd64` | `native-addon-amd64` | Vulnerability-B | Patch native addon and rebuild amd64 |
| M2 | `linux/arm64` | `native-addon-arm64` | Unsupported by scanner | `UNKNOWN`; open manual review, never auto-PASS |

CVE-A/B are illustrative labels. Real reports must log **real CVEs, packages/sources, advisories, tool versions, manifest digests, and scan timestamps**.

### 12.4. When a Scanner Receives an Index Digest

Scanners behave differently:

- Some inspect only the **host/scanner's platform**.
- Some accept `--platform` to select an architecture.
- Some iterate every child manifest in the index and aggregate.
- Some inspect only the locally pulled single-architecture image.
- Some inspect attestation/SBOM records instead of scanning filesystems directly.

**Operational rule:** verify the exact behavior of **your deployed scanner version**—never assume passing an index digest scans every platform automatically.

A solid release gate maintains an **expected platform child digest list**, verifies each scan report against its exact digest, and blocks or requires approval on coverage gaps.

## 13. Image Signatures, Provenance, and Attestations in Multi-Platform Releases

### 13.1. What Does Signing an Image Index Sign?

Signing **index digest I** signs a fixed-byte object containing the list of child descriptors. This detects **substituting the index with another object** outside policy.

However, a valid signature on I does not prove:

- Every child platform ran integration tests.
- All builders shared equal trust levels or toolchains.
- The signer belongs to an authorized release team.
- Children are free of CVEs or malware.
- Artifacts will remain in the registry for rollback.

Verify **identity/issuer/key and trust policy**, paired with per-platform testing and scan evidence.

### 13.2. Sign Index, Children, or Both?

| Purpose | Artifact Typically Bound | Notes |
|---|---|---|
| Deploying one release across multiple architectures | **Top-level index digest** | Locks the child reference list |
| Proving the builder of each platform | Each **child manifest** or child-scoped attestation | Essential when building across separate runners |
| Per-platform SBOM/scans | Child manifest digest | Coverage beyond top level |
| Registry promotion | Source/destination index/child digests | Watch for transforms/re-serialization |
| Runtime verification | Approved index + resolved child identity | Match exact node architecture |
| Audit/incident response | Index/children/commit/build job/signatures | Pinpoint exact impacted artifacts |

Signing tools and attestation mechanisms vary in signing subject (index vs. manifest) and storage (OCI referrers, auxiliary tags, attestation manifests). Never assume signing the top level automatically creates individual signatures for every child.

### 13.3. Attestation Entries Can Be Mistaken for Runnable Platforms

Some Buildx versions/configs store **provenance/SBOM attestations** as additional descriptors inside the image index. Tools may display `platform: unknown/unknown` or annotations marking an **attestation manifest**, not a Linux binary missing an architecture.

When inventorying platforms:

1. Inspect descriptor media types and annotations.
2. Separate **runtime child manifests** from **metadata/attestation entries**.
3. Never demand scanning/scheduling `unknown/unknown` as a CPU architecture.
4. Never drop attestations during registry mirroring if release policies depend on them.
5. Verify attestation subject digests and trusted builder identities.

An index containing more than two descriptors **does not necessarily** hold more than two runnable platforms.

### 13.4. Example Provenance Metadata to Retain

```yaml
release:
  source_commit: "<full-git-commit>"
  build_pipeline: "<approved-workflow-id>"
  index_digest: "sha256:<top-level-index>"
  platform_builds:
    - platform: linux/amd64
      manifest_digest: "sha256:<amd64-child>"
      builder_identity: "<trusted-runner-amd64>"
      test_report: "<amd64-evidence>"
    - platform: linux/arm64
      manifest_digest: "sha256:<arm64-child>"
      builder_identity: "<trusted-runner-arm64>"
      test_report: "<arm64-evidence>"
  sbom_and_scans: "<references by child digest>"
  signature: "<verified signature/attestation references>"
  approval: "<release-gate result>"
```

This is an **internal schema example**, not an SPDX, SLSA, or OCI standard. Replace placeholders with real values; never store credentials, signing private keys, or raw tokens in release records.

## 14. Designing an Auditable Multi-Architecture Build Pipeline

### 14.1. Full Release Flow

```mermaid
flowchart LR
    SRC["Source commit + pinned dependencies"] --> BUILD["Native / cross / emulated builds"]
    BUILD --> IDX["Push OCI index and child manifests"]
    IDX --> MAP["Read top-level and child digests"]
    MAP --> TEST["Native tests on amd64 and arm64"]
    MAP --> SBOM["SBOM + CVE scans per platform"]
    TEST --> GATE["Release approval gate"]
    SBOM --> GATE
    GATE --> SIGN["Sign index / provenance per policy"]
    SIGN --> PROMOTE["Promote same content identity"]
    PROMOTE --> DEPLOY["Deploy image index digest"]
    DEPLOY --> VERIFY["Verify runtime child and monitor"]
```

Pipelines need not run in strict serial order; signing/attestation often occurs at build time and gets re-verified during promotion. **What is non-negotiable** is every piece of evidence pointing to the release's exact digests and platforms.

### 14.2. Test Matrix

| Check | `amd64` | `arm64` | Assessment |
|---|---|---|---|
| Build child image from approved source | Mandatory | Mandatory | Without a child, platform is unsupported |
| File/ELF architecture validation | Yes | Yes | Confirms binary machine type |
| Container startup + health | Native | Native | Emulation-only insufficient for production |
| Smoke/contract tests | Yes | Yes | Consistent endpoint/data behavior |
| Native library integration | Yes | Yes | JNI/CGO/addons can differ |
| SBOM inventory | Subject M1 | Subject M2 | Never reuse reports across platforms |
| Vulnerability scan | Subject M1 | Subject M2 | Reconcile tool/DB coverage |
| Non-root, seccomp, LSM/resource policy | Yes | Yes | Different kernels/drivers can trigger different behavior |
| Signature/provenance verification | Exact subject | Exact subject | Identity and builder policy |
| Performance/capacity | Measure vs. SLA | Measure vs. SLA | Never assume identical throughput |
| Deployment/rollback | Canary | Canary | Verify image digests and availability |

If node pools only run amd64, a pipeline may explicitly decide **not to support arm64 yet**. What is unacceptable is publishing an arm64 child into an index while release notes and policies claim all platforms were tested without real evidence.

### 14.3. Build Metadata

Illustrative CI command—**use authorized lab registries only**:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.invalid/team/api:ci-1042 \
  --metadata-file build-metadata.json \
  --push \
  .
```

After completion:

```bash
# Reads only build-generated workspace metadata.
jq -r '."containerimage.digest"' build-metadata.json
```

Metadata field names depend on Buildx version and options. Use the push-confirmed digest to inspect the registry index, then record **child digest/platform mappings**. Avoid re-pulling `:ci-1042` later when concurrent jobs might overwrite tags.

**Never run `--push` against production registries** in labs; examples require valid push permissions, lab repo names, and controlled lifecycle cleanup.

### 14.4. Tagging Policies

Teams often use:

- `:ci-<run-id>` to link build jobs.
- `:v2.4.0` to label releases.
- `:staging` or `:prod` for convenient lookups.

All remain **mutable tags** if registry policies allow. Gates should inspect and propagate the **approved index digest**, not just tag strings. Registry tag immutability curbs accidental overwrites yet never replaces SBOM/signature verification.

## 15. Registry Mirroring and Promotion: Preserving the Index Is Mandatory

### 15.1. Components That Must Be Copied

An image index can depend on:

- Top-level index object.
- Image manifests for all runtime platforms.
- Image configuration blobs.
- Layer blobs for every child.
- Signatures/provenance/SBOM artifacts or referrers per ecosystem storage model.
- Registry metadata/annotations required by policy.

A mirror tool pulling/pushing only the **default architecture's child** silently turns a multi-arch image into a single-arch image. This often stays hidden until Kubernetes schedules a Pod onto an ARM64 node.

### 15.2. When Does the Digest Stay Identical?

Digests are computed over **object bytes**:

- If copying preserves exact manifest/index/blob bytes, digests **can remain unchanged**.
- If tools convert media types, re-serialize JSON, recompress layers, alter annotations/attestation descriptors, or rebuild indexes, digests **can change**.
- New repository/registry names alone **never determine** whether digests change.

Therefore record evidence-backed source→destination mappings rather than assuming "always unchanged" or "always changed."

### 15.3. Post-Promotion Testing

```text
Source:
  registry-A/repo:release → index I-A
  children: linux/amd64 M-A1, linux/arm64 M-A2

Destination:
  registry-B/repo:release → index I-B
  children: linux/amd64 M-B1, linux/arm64 M-B2

Verify:
  platforms present?
  index/child object bytes and digests preserved or transformed?
  runtime binaries/packages as expected?
  signatures/attestations available and trusted?
  pull auth and retention configured?
```

If I-A differs from I-B, that is **a finding requiring explanation**, not automatically a breach. Still, deployments must pin the **verified destination digest**, never an unreachable source digest.

### 15.4. Managing Retention

Ensure registry retention and garbage collection never delete:

- Index digests actively running in production.
- Their child manifests/blobs.
- Rollback release artifacts still within retention windows.
- SBOMs, provenance, and signatures/referrers used for verification.
- Metadata needed for incident investigations.

Content immutability does not guarantee registry permanence. **Recoverability and trust evidence** must be verified independently.

## 16. Kubernetes: Image Indexes and Node Architecture

### 16.1. Scheduler Picks the Node; Runtime Picks the Child Manifest

The Kubernetes scheduler decides **which node runs a Pod** based on resources, constraints, affinity, taints/tolerations, and topology. Do not assume it inspects OCI image indexes upfront to ensure a matching child exists before binding Pods.

Once scheduled to a node, **kubelet and the container runtime** resolve/pull the image matching the node's platform. Without a matching child manifest, pull/start fails even though the Deployment YAML passed API validation.

### 16.2. Using Node Labels to Control Target Platforms

Standard Kubernetes node labels commonly used:

```text
kubernetes.io/os: linux
kubernetes.io/arch: amd64
kubernetes.io/arch: arm64
```

Pods/Deployments can use `nodeSelector` or node affinity to target matching nodes:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api-arm64
  namespace: lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: api-arm64
  template:
    metadata:
      labels:
        app: api-arm64
    spec:
      nodeSelector:
        kubernetes.io/os: linux
        kubernetes.io/arch: arm64
      containers:
        - name: api
          image: registry.example.invalid/team/api@sha256:<INDEX_DIGEST>
          ports:
            - containerPort: 8080
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
```

**This is a template**, not a deployable manifest: insert a real digest, create namespace `lab`, and verify arm64 nodes meet policy/resource needs. `nodeSelector` neither confirms an arm64 child exists, verifies signatures, runs scans, nor guarantees app compatibility.

### 16.3. When Is `nodeSelector` Unnecessary?

If the image index carries **both amd64/arm64**, both passed all tests/security gates, and the app runs cleanly across both node pools, pinning node architecture may be unnecessary. Kubernetes schedules across cluster capacity and runtimes pick matching children.

Still verify:

- Every child actually exists and is authorized for pulls.
- Consistent release contract: APIs, schemas, migrations, runtime configs.
- Performance/resource differences across CPU architectures.
- Native device requirements, especially accelerators/GPUs.
- Pod security policies and runtime profiles across all node pools.

### 16.4. Mixed-Architecture Deployments and Services

A single Kubernetes Service can route traffic across both amd64 and arm64 Pods. Even when sharing a top-level index digest, **application behavior must stay consistent** across the served APIs/protocols.

Risks to test:

- Serialization/endianness assumptions, integer widths, native struct layouts.
- Cryptographic library versions and TLS compatibility.
- Native codecs/JNI/plugins.
- Latency/performance variance across hardware.
- Filesystem/device/kernel feature differences.
- Data migrations and backward compatibility across replicas.

**Image indexes solve per-platform artifact distribution; they do not solve application-layer compatibility.**

## 17. Kubernetes `imagePullPolicy`, Digest Pinning, and Rollouts

### 17.1. Mutable Tags Still Cause Drift

If a Deployment specifies `image: api:release`, two nodes can resolve the tag at different times; `IfNotPresent` may use cached images while `Always` re-resolves on container launch. Tag updates can shift to a **different index digest**, altering both version and child manifest list.

Pinning:

```text
registry.example.invalid/team/api@sha256:<INDEX_DIGEST>
```

locks the top-level index object. Runtimes still pick **per-platform children** inside that index.

### 17.2. `imagePullPolicy` Does Not Replace Platform Validation

| Policy | Basic Meaning | Limitations |
|---|---|---|
| `Always` | Kubelet tells runtime to resolve/pull at container launch; cached blobs can be reused | Does not make tags immutable or supply missing children |
| `IfNotPresent` | Uses local image if present per runtime, otherwise pulls | Node caches diverge under mutable tags |
| `Never` | Uses local images only; never pulls | Requires preloading exact architecture/digest |

A digest-pinned deployment can use `IfNotPresent` while still requesting the exact object digest. If the child is absent on a node and the registry is unreachable/unauthorized, pulls still fail.

### 17.3. Updating a Release Digest

- Update **PodTemplate image reference** to the approved index digest.
- Kubernetes controllers roll out new Pods per strategy.
- Kubelet/runtime on each node pulls the matching child manifest.
- Canary/health checks validate both node pools.
- Monitor `ImagePullBackOff`, `CrashLoopBackOff`, readiness, and app behavior.
- Record runtime image identities by **node/platform**.

Changing a registry tag **never restarts** running containers; `imagePullPolicy: Always` is not an auto-update engine.

### 17.4. Read-Only Cluster Observation

With read access to a lab namespace:

```bash
kubectl get nodes -L kubernetes.io/arch,kubernetes.io/os

kubectl get deployment api -n lab \
  -o jsonpath='{.spec.template.spec.containers[*].image}'

kubectl get pods -n lab -l app=api -o wide
```

Inspecting a specific Pod:

```bash
kubectl get pod api-example -n lab \
  -o jsonpath='{.status.containerStatuses[*].imageID}'
```

Runtime-reported `imageID` formatting differs across containerd/CRI-O and **does not necessarily** display the top-level index digest. Reconcile node architecture, child digest, and registry evidence.

Never run rollout/restart commands or alter production `nodeSelector`s just to practice.

## 18. When an Image Does Not Support the Node's Architecture

### 18.1. Two Distinct Error Families

**No matching manifest:** the registry/index lacks a child for the requested OS/architecture. Runtime errors resemble:

```text
no matching manifest for linux/arm64 in the manifest list entries
```

**Manifest exists, yet binary mismatches/fails:** index advertises arm64 while the image packs an amd64 entrypoint or wrong loader/library. Container pulls yet fails startup with symptoms like:

```text
exec /usr/local/bin/server: exec format error
```

Messages above are **illustrative**; real messages vary by runtime, OS, loader, filesystem, and emulation.

### 18.2. Diagnostic Matrix

| Symptom | Hypothesis to Test | Evidence |
|---|---|---|
| `no matching manifest` | Missing child platform, wrong OS/arch/variant | `imagetools inspect`, node labels |
| `exec format error` | Binary/loader/entrypoint mismatches architecture or format | ELF metadata, child manifest, logs |
| `illegal instruction` | CPU features exceed node hardware | Compiler flags, CPU features, native tests |
| `No such file or directory` when file exists | Missing dynamic loader or interpreter, bad shebang | `file`, `readelf`, image filesystem |
| Package manager fails on arm64 | Repo lacks binary package/ABI variant | Distro package metadata, build logs |
| Native addon module load error | Addon compiled for build arch, copied wrongly | `file`/module metadata, target sysroot |
| Tests fail only on ARM64 | Endianness/FFI/driver/kernel assumptions or data race | Native logs, test matrix |
| Image pull auth error | Credentials/registry permissions, not architecture | Kubelet events, registry auth/audits |
| App runs very slowly | Emulation/performance/dependency fallback | Native vs. emulated check, CPU/latency metrics |

Never "fix" errors by setting `--platform linux/amd64` on ARM64 nodes: under emulation, production performance and compatibility remain unverified and likely unsupported.

### 18.3. Decision Tree

```mermaid
flowchart TD
    A["Pod/image fails on a node pool"] --> B["Confirm node's actual OS/arch/variant"]
    B --> C["Read top-level index and child descriptors from registry"]
    C --> D{"Matching child exists?"}
    D -->|"No"| E["Add platform build or restrict scheduling"]
    D -->|"Yes"| F["Inspect entrypoint binary/ABI/loader and runtime logs"]
    F --> G{"Binary genuinely compatible?"}
    G -->|"No"| H["Fix cross-build/native libs and retest"]
    G -->|"Yes"| I["Check policies, drivers, secrets, network, performance"]
    E --> J["Re-run CI matrix + scan + promote"]
    H --> J
    I --> J
```

## 19. Runtime Security Policies Remain Necessary per Platform

### 19.1. Same Pod `securityContext`, Different Kernel/Driver Behavior

Policies such as:

- `runAsNonRoot`/`runAsUser`.
- `allowPrivilegeEscalation: false`.
- `seccompProfile: RuntimeDefault`.
- `capabilities.drop: ["ALL"]`.
- `readOnlyRootFilesystem`.
- AppArmor/SELinux profiles, network policies.
- Resource limits and Pod Security Admission.

...must still apply to every workload. However, **kernel versions, OCI runtimes, libc, syscall paths, and device drivers** differ across node pools. An ARM64 process may execute different syscall/driver paths, hitting policy denials unseen during AMD64 testing.

Never treat "identical `securityContext`" as proof the app clears **all runtime security checks** on both architectures.

### 19.2. Device and GPU Differences by Platform

An index carrying both amd64 and arm64 is insufficient for GPU workloads. Verify:

- GPU/accelerator device present on nodes?
- Vendor driver/toolkit supports matching OS/architecture/kernel?
- Container native libraries match binary ABI and driver?
- Device plugins/permissions, cgroups/LSM/seccomp configured?
- Workloads scheduled strictly onto device-equipped node pools?
- Is CPU fallback allowed or would it violate security/performance guarantees?
- Data isolation and multi-tenant risks approved?

**Supply-chain controls must cover native drivers/toolkits**, not only application Go/Python source.

### 19.3. Host Kernel CVEs Do Not Appear in Every Image Scan

Multi-platform images carry **userspace dependencies**, not the node's Linux kernel. Thus:

- Scanning M1/M2 assesses software inside each image artifact.
- Host kernel/container runtime vulnerabilities require separate **host/node inventory and patch management**.
- LSM/seccomp/capabilities/Pod policies block certain attack paths yet never replace kernel patching.
- Differences across node kernels can alter how the same child image behaves regarding privileges or syscall support.

## 20. Artifact Reproducibility and Caching by Platform

### 20.1. Cached Layers Are Not Security Evidence

BuildKit can share caches across stages and platforms for identical steps; target-specific steps yield distinct outputs. Build caches speed up builds yet never prove:

- The artifact was scanned.
- Dependencies went unchanged.
- Code came from the exact reviewed commit.
- The builder was authenticated.
- Metadata/signatures match the release.

If untrusted jobs can write into a cache, that cache enters the **supply-chain threat model**: isolate trust boundaries and govern cache imports/exports.

### 20.2. Cache Hits Do Not Guarantee Byte-Reproducible Images

Two builds of the same Dockerfile can produce different digests due to:

- Base image tag shifting between builds.
- Package repos or lockfiles failing to pin all dependencies.
- Timestamps, build metadata, filesystem metadata.
- Buildx/BuildKit frontend/toolchain or exporter versions.
- Compiler flags and target CPU features.
- Per-platform dependency availability.
- Layer compression/media-type transformations.
- Provenance/SBOM attestation settings modifying index metadata.

Distinguish **legitimate representation differences** from **unexpected source/dependency changes**.

### 20.3. Per-Platform Input/Output Tracking Table

| Item | M1 / amd64 | M2 / arm64 |
|---|---|---|
| Source commit | Same approved commit | Same approved commit |
| Dockerfile digest | D-FILE | D-FILE |
| Builder identity | Builder X | Builder Y or X |
| Toolchain version | Record actual | Record actual |
| Base child manifest | B1 | B2 |
| Native dependency packages | SBOM1 | SBOM2 |
| Compiler architecture flags | `GOARCH=amd64` | `GOARCH=arm64` |
| Output child digest | M1 | M2 |
| Test/scan/attest | Evidence M1 | Evidence M2 |
| Index descriptor | `linux/amd64 → M1` | `linux/arm64 → M2` |

This is an example table—do not assume both builds always share identical Dockerfiles or toolchains. **Recording actual inputs** explains why identical sources yield different digests and helps locate impacted artifacts during CVE incidents.

## 21. Lab Exercise 1 — Inspecting OCI Image Indexes and Child Manifests

### 21.1. Safety Prerequisites

Requires Docker CLI with Buildx plugin and **public registry read** rights. This lab performs no pushes, daemon edits, QEMU setups, or root escalation. Without network/Buildx access, answer using Section 3's OCI model and mark items `UNKNOWN`.

Example tag: `docker.io/library/alpine:3.21`. Tags update over time; **capture the real digest at lab time**.

### 21.2. Querying the Registry

```bash
docker version
docker buildx version
docker buildx imagetools inspect docker.io/library/alpine:3.21
```

Record:

1. Top-level object `Name` and `MediaType`.
2. Top-level index or manifest `Digest`.
3. Do descriptors exist for `linux/amd64` and `linux/arm64`?
4. `Digest` of each child manifest.
5. Are metadata/attestation or `unknown/unknown` entries present?
6. UTC timestamp of query.

Read raw manifest JSON if Buildx supports it:

```bash
docker buildx imagetools inspect --raw docker.io/library/alpine:3.21
```

Output can be long; never share raw private metadata exposing internal hostnames or sensitive registry paths.

### 21.3. Report Table Template

| Object | Platform / Media Type | Actual Digest | Role |
|---|---|---|---|
| Top-level | Index or manifest | ... | Resolved from tag |
| Child M1 | `linux/amd64` | ... | AMD64 binaries/layers |
| Child M2 | `linux/arm64` | ... | ARM64 binaries/layers |
| Other entries if any | Metadata/attestation | ... | Do not assume runnable container |

### 21.4. Questions

- Must top-level digest and AMD64 child digest match? **No if top-level is an index**, because they are distinct objects.
- Is `unknown/unknown` always a publishing bug? **No**; it can be an attestation descriptor—check media type/annotations.
- To release this exact image a month later, is keeping tag `3.21` enough? **No**; retain digest, platform mapping, and retention.
- If no ARM64 child exists, should you tag an AMD64 binary as ARM64? **No**, as machine code isn't translated.

**Pass criteria:** diagram an index with two runnable children and distinguish metadata descriptors.

## 22. Lab Exercise 2 — Identifying Client, Daemon, and Image Platforms

### 22.1. Why Three Perspectives?

An `amd64` laptop may use an SSH context targeting an **ARM64 daemon**. Running an AMD64 image on an ARM64 host may trigger emulation. Never assume the terminal running Docker CLI determines the daemon's execution platform.

### 22.2. Read-Only Collection

On a lab Linux workstation/host with Docker:

```bash
uname -m
docker context show
docker version
docker info --format 'Server={{.Name}} Architecture={{.Architecture}} OSType={{.OSType}}'
```

If missing locally and lab policy permits pulling:

```bash
docker pull alpine:3.21
docker image inspect alpine:3.21 \
  --format 'LocalOS={{.Os}} Arch={{.Architecture}} Variant={{.Variant}} ImageID={{.Id}}'
```

`docker pull` updates the cache on the **daemon host**, not necessarily the workstation. `.Variant` may be empty; how local image stores represent multi-platform images depends on engine version.

### 22.3. Results Table

| Attribute | How Retrieved | Result |
|---|---|---|
| CLI host architecture | `uname -m` | ... |
| Docker context | `docker context show` | ... |
| Daemon host architecture | `docker info` | ... |
| Local image OS/arch | `docker image inspect` | ... |
| Top-level registry index digest | `imagetools inspect` | ... |
| Expected deployment platforms | Cluster inventory/requirements | ... |

### 22.4. Interpretation

- `uname -m=x86_64` on laptop, `docker info Architecture=aarch64/arm64` on server: what sets default platform? Check **daemon/runtime and platform overrides**, not just laptop hardware.
- Local cache holds only AMD64: does that prove the registry lacks an ARM64 child? **No**.
- `ImageID` differs from top-level index digest: is that tampering? **Not by default**; config vs. index are different object types.
- If the active Docker context points to production, should you pull demo images? **No**; limit to safe read-only checks or switch to lab per procedure.

**Pass criteria:** distinguish client host, daemon host, and child image platform.

## 23. Lab Exercise 3 — Reviewing a Buggy Cross-Build Dockerfile

### 23.1. Dockerfile with Logic Bug

```dockerfile
# REVIEW ONLY — no build required.
FROM --platform=$BUILDPLATFORM golang:1.24 AS builder
WORKDIR /src
COPY main.go .
RUN go build -o /out/server ./main.go

FROM alpine:3.21
COPY --from=builder /out/server /usr/local/bin/server
ENTRYPOINT ["/usr/local/bin/server"]
```

Pipeline attempts to ship both AMD64 and ARM64:

```bash
# DO NOT run verbatim: example registry is fictitious.
docker buildx build --platform linux/amd64,linux/arm64 --push \
  -t registry.example.invalid/team/server:review .
```

### 23.2. Root Cause Analysis

- Builder stage runs on `BUILDPLATFORM`.
- `go build` omits `TARGETOS/TARGETARCH` → builds binary for the build platform in most cases.
- Runtime stage `FROM alpine` picks ARM64 when building the ARM64 target.
- An AMD64 binary gets copied into the ARM64 image despite ARM64 manifest metadata.
- Startup triggers `exec format error` on ARM64 nodes.
- CI checking only Buildx build exit status misses the runtime crash.

### 23.3. Proper Fix for Pure Go Without CGO

```dockerfile
FROM --platform=$BUILDPLATFORM golang:1.24 AS builder
WORKDIR /src
ARG TARGETOS
ARG TARGETARCH
COPY main.go .
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -o /out/server ./main.go

FROM alpine:3.21
COPY --from=builder /out/server /usr/local/bin/server
USER 10001:10001
ENTRYPOINT ["/usr/local/bin/server"]
```

For CGO/C/C++ or native addons, use proper cross-toolchains/sysroots or native builders and test on target hardware. This fix **does not prove** the image is scanned, signed, or secure.

### 23.4. Extension Questions

1. If the builder is ARM64 and target is AMD64, which variables must reach the compiler?
2. If C++ builds with `-march=native` on a new CPU, what happens on older `amd64` nodes?
3. If an AMD64 Python wheel lands in an ARM64 final image, does platform metadata fix the ABI?
4. Why run native tests even after cross-compilation succeeds?
5. If local Docker Engine cannot store multi-platform outputs, how should exporters/builders be chosen instead of pushing prematurely to production?

## 24. Lab Exercise 4 — SBOM/CVE Coverage Matrix

### 24.1. Simulated Inputs

Release index I points to M1/amd64 and M2/arm64. CI outputs:

| Record | Target | Result |
|---|---|---|
| Test-A | M1/amd64 | PASS |
| Test-B | M2/arm64 | PASS |
| SBOM-A | M1/amd64 | Generated |
| SBOM-B | M2/arm64 | **Missing** |
| Scan-A | M1/amd64 | PASS per policy |
| Scan-B | Tag `:latest` with no digest recorded | PASS yet unclear subject |
| Signature-I | Index I | Valid signature |
| Provenance-A | M1 | Trusted builder |
| Provenance-B | M2 | **Missing** |

### 24.2. Task

Complete the matrix:

| Platform/Manifest | Native Test | SBOM | Digest-Exact Scan | Provenance | Gate |
|---|---|---|---|---|---|
| AMD64/M1 | PASS | Present | PASS | Present | Eligible if other policies pass |
| ARM64/M2 | PASS | Missing | Unconfirmed | Missing | **BLOCK** |

Never treat index I's signature as generating SBOMs or provenance for M2. When tools report "scan PASS" lacking subject info, confirm **digest, platform, and scanner version** before accepting.

### 24.3. Questions

- If the scanner lacks support for M2's native package format, is status PASS or UNKNOWN? **UNKNOWN**, requiring gap remediation.
- If a CVE affects M1 only, what checks precede rollout decisions? **AMD64 node scope, exploitability, vendor advisories, compensating controls, and policy**.
- Is a pinned release index enough when M2 lacks an SBOM? **No** if policy requires per-platform coverage.
- If M2 lacks safe support, can you drop the ARM64 child descriptor from the index without changing the release digest? **Impossible**: changing index bytes changes the index digest.

**Pass criteria:** every report specifies **explicit child digest and platform**, never attaching one scan result to the whole index blindly.

## 25. Lab Exercise 5 — Kubernetes Node Architecture and Pod `imageID`

### 25.1. Prerequisites

Read-only access to a lab cluster/namespace. Do not create/edit Pods; no `hostPath`, `privileged`, or runtime sockets required.

### 25.2. Gathering Information

```bash
kubectl get nodes -L kubernetes.io/arch,kubernetes.io/os
kubectl get deployments -n lab
kubectl get pods -n lab -o wide

# Run only where corresponding Deployment exists:
kubectl get deployment api -n lab \
  -o jsonpath='{.spec.template.spec.containers[*].image}'
```

Once a Pod is identified:

```bash
kubectl get pod api-example -n lab \
  -o jsonpath='{.status.containerStatuses[*].imageID}'
```

Resource names are illustrative; use authorized names. If a Pod has multiple containers, select the exact status entry by container name.

### 25.3. Analysis

| Question | Evidence |
|---|---|
| Which node runs the Pod? | `spec.nodeName` / `-o wide` output |
| Node OS/architecture? | Node labels and inventory |
| Does PodTemplate pin a tag or digest? | `spec.containers[].image` |
| Does index contain matching child? | Registry `imagetools inspect` |
| Which image did runtime choose? | `status.containerStatuses[].imageID` + CRI metadata |
| Does evidence cover that child? | Native tests, SBOM, scans, signatures/provenance |

**Caution:** `imageID` format varies by CRI/runtime and need not equal the top-level index digest; never declare mismatches from raw string equality alone.

### 25.4. Failure Case

A Deployment holds only an AMD64 child, yet the node pool includes ARM64 nodes without scheduling constraints. The scheduler lands a Pod on ARM64; runtime fails with no matching manifest. Two proper fixes:

- Build/test/scan/sign an ARM64 child and publish an updated index digest.
- Or constrain scheduling to verified AMD64 nodes.

Never slap an ARM64 label onto an AMD64 binary to bypass validators.

## 26. Lab Exercise 6 — Designing Release Gates and Registry Promotion

### 26.1. Insecure Pipeline

```text
Build amd64 + arm64 → push :staging
Scan :staging once on amd64 CI
Copy :staging to production registry
Deploy production-repo:staging
```

Weaknesses:

1. Mutable tag: each job can resolve a different index digest.
2. Scanner may scan only the AMD64 child.
3. Mirror tool may drop the ARM64 child or attestation descriptors.
4. Destination digest may change from representation transforms.
5. Tag-based deploy fails to lock the release artifact.
6. Lacks provenance/signature checks, registry retention, and runtime identity checks.

### 26.2. Improved Release Gate — Pseudocode

```text
INPUT:
  reviewed source commit, approved build workflows
  expected platform matrix (linux/amd64, linux/arm64)

BUILD:
  produce children M1/M2 and publish index I
  capture top-level and child digests from the push result

VERIFY:
  inspect I and enumerate runnable child platforms
  require child digest for every supported node platform
  require native functional tests for each child
  require SBOM + security scan whose subject matches each child
  require verified signature/provenance and trusted builder identity
  block missing/unknown/mismatched evidence

PROMOTE:
  copy full index graph, layers and required attestations
  inspect destination index I2 and child descriptors
  verify content/identity, explain any digest transformations

DEPLOY:
  pin production-repo@sha256:I2
  canary and verify runtime identities across node pools
  retain I2/children plus prior release for rollback
```

This is **policy pseudocode**, not runnable production commands. Real implementations map exact OCI object types, signature formats, platforms, and scanner outputs.

### 26.3. Verification Questions

1. If I2 differs from I, is it always an attack? **No**; inspect transforms, bytes, signatures/provenance, and policies.
2. If only one child has a high CVE, can the index still be approved? **Depends on deployment scope/risk policy**—never ignore automatically.
3. If index signature is valid yet M2 provenance is missing? **Cannot treat M2 as having sufficient trust evidence**.
4. If the registry deletes child blobs before rollback? **Digest keeps identity, yet pulls fail**.
5. Without ARM64 native tests, should you label it "multi-arch verified"? **No**.

## 27. Lab Exercise 7 — Diagnosing Platform-Related Failures

### 27.1. Hypothetical Inputs

SRE receives four tickets:

| Ticket | Symptom | Initial Facts |
|---|---|---|
| T1 | `no matching manifest for linux/arm64` | Index holds amd64 child only |
| T2 | `exec format error` on ARM64 | Builder used `BUILDPLATFORM`, omitted cross-compile |
| T3 | `illegal instruction` on older AMD64 node | Binary used `GOAMD64=v3` exceeding CPU features |
| T4 | Python app lacks native wheel on ARM64 | Dependency resolver falls back to source builds |

### 27.2. Investigation Template

```text
Ticket:
  Asset/node OS, architecture, CPU features:
  Top-level release index digest:
  Selected child manifest digest:
  Image entrypoint, loader and ABI:
  Compiler target and native dependencies:
  Observed error/time:
  Hypothesis (not yet proof):
  Evidence to confirm:
  Safe remediation:
  Test, scan and release approval:
  Owner and risk:
```

### 27.3. Remediation Paths

- **T1:** build/publish a tested ARM64 child or restrict scheduling to AMD64 pools. Never forge platform descriptors.
- **T2:** fix compiler target or native libraries; rebuild and run **native ARM64 tests**.
- **T3:** target a lower CPU instruction baseline or schedule strictly onto feature-compatible node pools, backed by inventory evidence.
- **T4:** inspect wheel tags, package availability, and compilers/toolchains; use native builders or compatible dependencies; scan new outputs.

**Pass criteria:** explain technical root causes without enabling `--privileged` or disabling seccomp to "fix" architecture errors. Fixing a child changes the index/release digest, requiring fresh tests, scans, signing, and promotion.

## 28. Multi-Platform Threat Modeling and Incident Response

### 28.1. Supply-Chain Risk Vectors

| Risk | Scenario | Impact |
|---|---|---|
| **Build substitution** | Untrusted builder creates ARM64 child merged into index | One node pool executes an unapproved artifact |
| **Scan blind spot** | Scan covers AMD64 only while releasing ARM64 | Vulnerable CVEs/dependencies slip through on ARM64 |
| **Tag/index tampering** | Attacker alters release tag's index | Platforms pull swapped images |
| **Registry mirror loss** | Copy tool omits child/attestation descriptors | Pull failures or missing provenance evidence |
| **Toolchain compromise** | One platform's native compiler/dependency mirror compromised | Backdoor appears on a single architecture only |
| **CPU/ABI mismatch** | Build targets incompatible instruction sets or libc | Crashes/DoS and failed rollouts |
| **Privilege workaround** | Enabling `privileged`/host mounts when ARM64 containers fail | Expands node/kernel risk |
| **Artifact GC** | Registry deletes child blobs of old releases | Rollback/recovery fails |

### 28.2. Incident Response Flow

```mermaid
flowchart TD
    ALERT["Alert: image error, CVE, or per-platform tampering"] --> ID["Identify registry, index digest, and child manifests"]
    ID --> MAP["Map Pods/nodes to platforms and runtime imageIDs"]
    MAP --> LOGS["Preserve CI, build, SBOM, signer, registry, and admission logs"]
    LOGS --> Q{"Single child or entire trust chain?"}
    Q -->|"One child"| PART["Restrict rollout/scheduling for that platform"]
    Q -->|"Signer, registry, or CI suspected compromised"| ALL["Quarantine release, revoke credentials per IR runbook"]
    PART --> FIX["Rebuild right target, test/scan/sign anew"]
    ALL --> FIX
    FIX --> D["Deploy approved index digest, monitor"]
    D --> R["Retention, root cause, and policy updates"]
```

A pure compatibility bug is not always a compromise. Still, whenever signers, CI runners, or registry credentials appear exposed, expand investigation across **all artifacts** issued by that principal.

### 28.3. Incident Evidence

- Registry, repository, tag history, top-level index digest.
- Child descriptors, platforms, media types, attestation annotations.
- Runtime image identities, Pod/node mappings, UTC timestamps.
- Builder identities, source commits, toolchain versions, compiler flags.
- Base image child digests, dependency/SBOM metadata.
- Per-child vulnerability scan reports, tool/DB versions.
- Signing/attestation subjects, issuers/identities, and policies.
- Registry push/pull/delete logs, deployment approvals, runtime alerts.
- Rollback index/child retention and recoverability tests.

Never store private keys or registry tokens in incident reports. If nodes appear compromised, consult off-node logs, replace nodes, and rotate credentials per IR runbooks.

### 28.4. Lessons from a Hypothetical Incident

An index I has two children M1 and M2. M2 is found carrying an injected binary absent from source code. Do not merely delete tag `:prod`:

1. Check whether Pods on the **ARM64 node pool** actually ran M2.
2. Trace which CI job/runner/registry identity pushed M2.
3. Verify index I's signature and M2's provenance to locate the control bypass.
4. Halt further rollout of unapproved artifacts.
5. Revoke suspected compromised credentials and audit other artifacts.
6. Rebuild/release from trusted sources, verifying scans/SBOMs and runtime identities.
7. Audit host/Pod runtime logs and secrets if M2 ran.
8. Once verified, tighten CI release gates to block missing provenance/platform evidence.

## 29. Multi-Architecture Image Release Readiness Checklist

### 29.1. Index and Platforms

- [ ] Defined supported `os/arch[/variant]` and CPU feature baselines.
- [ ] Confirmed whether top-level object is an image index or direct manifest.
- [ ] Every supported platform has an accurate child manifest digest.
- [ ] No fake platform metadata applied to wrong-architecture binaries.
- [ ] Attestation/metadata descriptors not miscounted as runnable platforms.
- [ ] Base-image indexes/children pinned or recorded per policy.
- [ ] Registry promotion preserves all child manifests, configs, and layers.
- [ ] Signatures/attestations and subject bindings remain intact post-mirror.
- [ ] Verified source/destination digests rather than tags alone.
- [ ] Retention covers active releases and rollback releases.

### 29.2. Build, Testing, and ABI

- [ ] `BUILDPLATFORM`/`TARGETPLATFORM` and compiler flags used accurately.
- [ ] Native binaries/libs match OS/architecture/ABI.
- [ ] No CPU instructions exceeding node pool support without scheduling constraints.
- [ ] Trusted builders/caches isolated by trust boundary.
- [ ] Native startup/functional/integration tests run on every production platform.
- [ ] Native addons, wheels, JNI, CGO, and driver-dependent code tested.
- [ ] TLS/networking, filesystems, non-root, and seccomp/LSM tested per platform.
- [ ] Capacity/performance benchmarked per node architecture.
- [ ] Runbooks ready for `no matching manifest`/`exec format error`/`illegal instruction`.

### 29.3. SBOM, CVEs, and Provenance

- [ ] Final image SBOMs bound to exact child digests/platforms.
- [ ] Every scan report records subject digest, scanner version/DB, and timestamp.
- [ ] Scanners cover deployed distros/packages and architectures.
- [ ] Host kernel/runtime vulnerabilities governed separately from image scans.
- [ ] Verified signatures/provenance enforce trusted signer/builder identities.
- [ ] Release gates handle `MISSING`/`UNKNOWN` evidence properly, never defaulting to PASS.
- [ ] Build/promotion avoid over-privileged credentials and unprotected signing keys.
- [ ] Index/child provenance traces back to source commits and CI jobs.

### 29.4. Kubernetes and Operations

- [ ] Node architecture inventories and labels are accurate and current.
- [ ] Pods schedule strictly onto nodes supported by the image index.
- [ ] `nodeSelector`/affinity used whenever releases support only a subset of node pools.
- [ ] Final rendered Helm/GitOps/Deployments carry approved image index digests.
- [ ] `imagePullPolicy` understood: caching/resolution is not content trust.
- [ ] Runtime `imageID`s and node platforms monitored during rollouts.
- [ ] Canarying and health checks validate each platform.
- [ ] Non-root/capabilities/seccomp/secrets/network policies never relaxed to mask ABI bugs.
- [ ] Image/registry retention guarantees practical recovery.

## 30. Common Misconceptions

| Incomplete or Incorrect Claim | Accurate Interpretation |
|---|---|
| "One tag contains one binary." | A tag can point to an index holding multiple child images. |
| "One index digest means every node runs the same binary bytes." | Child manifests can differ in binaries, packages, and libraries. |
| "Image ID is always the index digest." | Image ID is usually the image config digest. |
| "`linux/amd64` runs on every x86-64 CPU." | CPU extensions and microarchitecture levels vary. |
| "`--platform` turns an ARM64 CPU into AMD64." | It requests a platform; emulation/runtime support is required separately. |
| "QEMU fully replaces native testing." | Emulation cannot replicate native drivers, performance, or all behaviors. |
| "Cross-compile succeeded means image will run." | Still verify loaders, ABIs, and native dependencies. |
| "`FROM` one tag means both architectures share identical layers." | Base image index resolves distinct per-platform children. |
| "Go/Python/Java apps have zero architecture risk." | CGO, wheels, JNI, JVMs, and native libs still differ. |
| "Three descriptors always mean three runnable platforms." | Can include attestation/`unknown/unknown` metadata entries. |
| "Scanning index on AMD64 scans ARM64 too." | Depends on scanner behavior and platform flags. |
| "Base image SBOM equals final image SBOM." | Final artifacts add dependencies or different binaries. |
| "Index signature proves every child passed tests." | Signatures do not replace per-platform test/scan evidence. |
| "A CVE in one child affects all children identically." | Package versions and native binary paths can differ. |
| "Registry mirrors always preserve digests." | If bytes/representations transform, digests can change. |
| "Registry mirrors always produce new digests." | Byte-preserving copies keep identical digests. |
| "Pinning an index digest creates ARM64 support." | Index can still lack an ARM64 child. |
| "Kubernetes scheduler auto-verifies OCI index support." | Scheduling and runtime image resolution are separate steps. |
| "`imagePullPolicy: Always` makes tags immutable." | It neither blocks retags nor prevents index swaps. |
| "Fix exec format errors with `--privileged`." | Privilege never fixes wrong machine code and adds host risk. |
| "Unchanged digest means unchanged CVE status." | Advisories and vulnerability DBs update over time. |
| "Immutable digest means artifact stays forever." | Registries can delete/garbage-collect objects. |
| "Testing AMD64 alone suffices for the same Git commit." | Toolchains, packages, and runtime behavior differ per platform. |

## 31. Review Questions with Short Answers

1. **What defines an OCI platform?** OS, architecture, variant if needed; some platforms add OS version/features.
2. **Which OCI arch corresponds to `uname -m=x86_64`?** `amd64`.
3. **What is an OCI image index?** An object listing manifest/metadata descriptors supporting platform selection.
4. **How does an image manifest differ from an index?** A manifest describes one image's config/layers; an index can point to multiple manifests.
5. **Does the same index digest guarantee identical binaries on ARM64 and AMD64?** No.
6. **Why do child digests differ?** Config/layer/binary/package object bytes differ.
7. **Does Image ID always equal the registry manifest digest?** No.
8. **Is tag `v2.4.0` inherently immutable?** No; depends on registry policy.
9. **Will `--platform linux/amd64` always run on ARM64?** No; needs compatible runtime/emulation.
10. **Does QEMU replace native tests?** No.
11. **What is `BUILDPLATFORM`?** The platform of the builder executing the build stage.
12. **What is `TARGETARCH` for?** Passes target output architecture to compilers/builds where toolchains support it.
13. **Why can a `BUILDPLATFORM` stage emit the wrong target binary?** Compilers default to host architecture unless explicitly told the target.
14. **Can `GOAMD64=v3` crash on older AMD64 nodes?** Yes, if CPUs lack required instruction extensions.
15. **How can Python ARM64 differ from AMD64?** Wheel availability, native extensions, packages/libraries.
16. **Does publishing an ARM64 manifest prove the app runs on ARM64?** No; native runtime/ABI tests are needed.
17. **Why can't an AMD64 scan replace an ARM64 scan?** Dependencies, versions, and scanner coverage differ.
18. **Which object should SBOMs bind to?** Exact final child manifest/platform, mapped to the index.
19. **Does an index signature replace per-child SBOMs?** No.
20. **Is `unknown/unknown` in an index always an error?** No; often attestation metadata.
21. **When does copying across registries preserve digests?** When object bytes are preserved unaltered.
22. **Does the Kubernetes scheduler guarantee an image supports a node before binding?** Never assume so.
23. **What if an ARM64 manifest is missing?** Build/test the child or constrain node scheduling.
24. **Is `ImagePullBackOff` always an architecture bug?** No; can be auth, network, or registry errors.
25. **Is `exec format error` always a CPU mismatch?** No; check binary format, loader, entrypoint, and runtime.
26. **Can image SBOMs fully scan host kernel CVEs?** Not by default; separate host assessment is needed.
27. **What does pinning an index digest achieve?** Locks index bytes and its child descriptor list.
28. **Does index pinning solve all supply-chain risks?** No; combine with signing/provenance, scanning, and runtime controls.
29. **What should a release gate do if the ARM64 SBOM is missing?** Block or require explicit policy-governed exception, never auto-PASS.
30. **What must be retained for multi-arch release rollbacks?** Index, children, configs/layers, evidence, and compatible release versions.
31. **Why canary per platform?** Each CPU/ABI/driver has distinct failure modes.
32. **If a release supports AMD64 only, should you fake an ARM64 index entry?** No.
33. **Why doesn't a valid signature prove zero CVEs?** Signatures verify artifact/identity, not replace vulnerability management.
34. **Why not use `--privileged` to fix ABI errors?** It grants host powers without fixing machine code.
35. **What helps diagnose why two builds yield different digests?** Commit, base child, toolchain/flags, platform, SBOM, config/layers, and timestamp.

## 32. References and Conclusion

Cross-check documentation against your exact **OCI spec, Docker/BuildKit/Buildx, Kubernetes, compiler, distro, and scanner versions**:

- [OCI Image Index Specification](https://github.com/opencontainers/image-spec/blob/main/image-index.md) — index descriptors and OS/architecture/variant.
- [OCI Image Manifest Specification](https://github.com/opencontainers/image-spec/blob/main/manifest.md) — manifest/config/layer structure.
- [OCI Image Configuration](https://github.com/opencontainers/image-spec/blob/main/config.md) — OS, arch, entrypoint, and rootfs metadata.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — image object distribution and content digests.
- [Docker Docs — Multi-platform builds](https://docs.docker.com/build/building/multi-platform/) — native, emulation, cross-compilation.
- [Dockerfile reference](https://docs.docker.com/reference/dockerfile/) — `FROM --platform` and automatic build platform arguments.
- [Docker Buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/) — index/child descriptors and raw output.
- [Docker Buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/) — `--platform`, exporters, and metadata files.
- [Docker Build attestations](https://docs.docker.com/build/metadata/attestations/) — provenance and SBOM attestations.
- [Docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/) — local image metadata.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — image digests, pull policies.
- [Kubernetes — Node Labels](https://kubernetes.io/docs/reference/node/node-labels/) — `kubernetes.io/arch`, `kubernetes.io/os`.
- [Kubernetes — Assigning Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/) — node selection/affinity.
- [Kubernetes — Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/) — image pull/start troubleshooting.
- [SPDX Specification](https://spdx.dev/specifications/) — SBOM schema/relationships.
- [CycloneDX Specification](https://cyclonedx.org/specification/overview/) — SBOM/dependency data.
- [Sigstore — Verifying Signatures](https://docs.sigstore.dev/cosign/verifying/verify/) — cryptographic verification and identity policies.
- [SLSA Framework](https://slsa.dev/) — build provenance and integrity.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final) — container lifecycle security.

**Conclusion:** a multi-architecture image is a **collection of platform-selected artifacts**, not one uniform binary running across every CPU. **A single tag or index digest can resolve to multiple child manifests**, each with its own config, layers, native libraries, OS packages, SBOM, and vulnerability profile. Safe releases connect **source/build inputs → target platform → child manifest digest → native testing → SBOM/CVE/provenance → index digest → registry promotion → node/runtime identity**. Pinning the right artifacts, signing/verifying origins, testing every platform, and maintaining rollback/monitoring prevent the classic mistake of assuming "AMD64 passed so ARM64 passes automatically" in DEVSECOPS_CONTAINER_SECURITY.
