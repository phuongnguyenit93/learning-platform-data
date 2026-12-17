# Multi-Platform Images and OS-Specific Policy Checks

A registry can store **one image tag backed by multiple distinct builds**. When a Deployment uses `registry.example.test/payments/api:2.4`, a Linux amd64 node may pull a different image manifest from a Linux arm64 node; a Windows node may pick a Windows image if the image index contains a matching entry. The same tag does not mean nodes run the same filesystem, libraries, OS, user configuration, or CVE set. A pipeline that scans only `linux/amd64` and announces "image passed the security gate" can miss unexamined `linux/arm64` or `windows/amd64` variants.

The lesson **"Multi-Platform Images and OS-Specific Policy Checks"** belongs to the **Specialized Environments** chapter of module `DEVSECOPS_CONTAINER_SECURITY`. The module addresses container security across build, distribution, and runtime: image design, vulnerability scanning, SBOMs, registries, Linux privileges, secrets, Kubernetes Pod policies, monitoring, and incident response. In multi-OS/architecture environments, those controls must be **evaluated for every runnable variant**, rather than applying one Linux baseline onto Windows or trusting a multi-platform tag label blindly.

> **Core Principle:** examine images along the chain `source → build target → image index → child manifest → image config → node/kubelet/runtime → OS policy → runtime evidence`. Before declaring "safe to release," you need **the permitted platform set, all child digests, per-variant SBOMs/scans, OS compatibility policies, attestations, and how the scheduler selects nodes**.

Example images `registry.example.test`, digests, Windows build values, and check results are **hypothetical for learning**. Never use real registry credentials, push to production, run privileged/HostProcess Pods, or alter node configurations. Commands/labs must run **strictly on authorized sandbox machines or clusters**. Kubernetes/Windows differences, OCI annotations, and scanning tools must be verified against real versions before production CI use.

## Learning Objectives

After this lesson, learners can:

1. Explain `os/architecture/variant`, `os.version`, `os.features`, and distinguish an OCI image index from child image manifests, image configs, and tags.
2. Distinguish the **index digest** from **each platform manifest's digest**; recognize that a single tag can reference multiple distinct root filesystems/configs.
3. Understand why containers do not carry their own kernels, and why Linux/Windows, amd64/arm64, and Windows host/base images require compatibility constraints.
4. Inspect multi-platform images using `docker buildx imagetools inspect`/`--raw` or equivalent registry tools without pulling/running images.
5. Design secure multi-platform build matrices, pin base images, and avoid misusing `BUILDPLATFORM`/`TARGETPLATFORM`, cross-compilation, and QEMU/emulation.
6. Build workflows for **platform-specific SBOMs, CVE scanning, signatures/provenance, and exceptions**, blocking releases if any platform fails.
7. Compare Linux seccomp/SELinux/AppArmor/capabilities against Windows ACLs, `runAsUserName`, gMSA, HostProcess, and protecting Secrets on Windows nodes.
8. Configure Pod `spec.os.name`, `nodeSelector`, Windows build labels, and proper admission policies: the OS field **does not** schedule Pods itself.
9. Evaluate Pod Security Standards and policy-as-code branching for Windows/Linux without requiring unsupported Linux fields on Windows.
10. Verify **the exact child digest running** on each OS/architecture node, record evidence, and design rollbacks for incompatible rollouts.
11. Perform safe read-only/offline labs, troubleshoot multi-arch failures, and complete release/production checklists.

## 1. The Security Problem of Multi-Platform Images

### 1.1. One Tag Can Point to an Image "Selector"

A single-platform image may reference one image manifest directly. A multi-platform image typically uses an **OCI image index** or **Docker manifest list**, which describes multiple child manifests. The runtime/registry client picks the child manifest matching the node's OS/architecture/variant and pull configuration.

~~~mermaid
flowchart TD
  TAG["registry.example.test/team/api:2.4"]
  INDEX["OCI index digest sha256:INDEX"]
  A["child sha256:AMD64 • linux/amd64"]
  B["child sha256:ARM64 • linux/arm64"]
  C["child sha256:WIN • windows/amd64 + os.version"]
  N1["Linux amd64 node"]
  N2["Linux arm64 node"]
  N3["Windows amd64 node"]
  TAG --> INDEX
  INDEX --> A --> N1
  INDEX --> B --> N2
  INDEX --> C --> N3
~~~

Digests in the diagram are **symbolic**, not real hash values. An index may also contain descriptors for attestations/referrers or nested indexes; an `unknown/unknown` entry in inspection tools **is not automatically a runnable image**.

### 1.2. Why Testing One Platform Is Not Enough

| Aspect | Linux amd64 | Linux arm64 | Windows amd64 |
| --- | --- | --- | --- |
| Binary/ABI | ELF x86-64, glibc/musl per image | ELF AArch64, distinct libraries/native modules | PE/Win32, Windows base libraries |
| Base image | Alpine, Debian, Ubuntu, distroless... | Similar distro possible yet different child digest | Nano Server, Server Core, Windows Server image... |
| OS vulnerability scope | Linux userland packages + kernel/node factors | Different packages/architecture; separate kernel/node | Windows base image + Windows host patch/build alignment |
| Runtime controls | UID/GID, capabilities, seccomp, LSM | Similar to Linux yet different host/kernel/arch | `ContainerUser`/Administrator, ACLs, Windows-specific options |
| Scheduling | Linux x86-64 node | Linux ARM64 node | Windows-compatible node/build |
| Failure examples | Vulnerable amd64-only binary | Missing native ARM artifact, `exec format error` | `hcsshim`/OS version incompatibility, missing Windows base match |

Containers use **the host's kernel**, rather than booting a full kernel like a VM. Standard Linux images do not run natively under the Windows container runtime on Windows nodes and vice versa; Docker Desktop uses VMs to support different modes, which does not mean a Windows kubelet can run Linux images on a Windows node.

### 1.3. Three Questions Defining Review Scope

1. **Published:** which platform descriptors does the index contain, and which tags/digests are signed?
2. **Permitted:** which OSes, architectures, Windows builds, runtimes, and node pools does the organization support/allow?
3. **Actually running:** which child manifest digest did each Pod/node select, and which kubelet/container runtime and policies apply?

Missing any of these three leaves an "image scanned" claim incomplete for certifying the whole artifact safe.

## 2. OCI Image Index and Manifest List Terminology

### 2.1. Four Layers to Distinguish

| Layer | Representation | Security role |
| --- | --- | --- |
| **Tag** | `team/api:2.4` | Mutable reference name; not proof of immutability |
| **Image index / manifest list** | `sha256:<INDEX_DIGEST>` | Catalog of platform descriptors; index's own digest |
| **Child image manifest** | `sha256:<CHILD_DIGEST>` | References config and layers of one image variant |
| **Image config + layers** | Config architecture/OS, entrypoint, user, and filesystem layers | Reveals actual runtime defaults/packages/binaries of that variant |

**Index digest differs from child digests.** Pinning `repository@sha256:<INDEX_DIGEST>` fixes the descriptor catalog/release; nodes still resolve the matching entry and run that platform's child digest. Pinning a child digest locks onto one variant, reducing portability if workloads schedule onto another architecture/OS.

### 2.2. Common Media Types

- OCI index: `application/vnd.oci.image.index.v1+json`.
- OCI image manifest: `application/vnd.oci.image.manifest.v1+json`.
- Docker manifest list: `application/vnd.docker.distribution.manifest.list.v2+json`.
- Docker image manifest v2: `application/vnd.docker.distribution.manifest.v2+json`.

Registries/clients may convert representations or negotiate different media types via the API; digests depend on **object bytes**, so verify real digests upon promotion instead of inferring equality from tag names.

### 2.3. The Index Descriptor `platform` Field

Per the OCI image index specification:

- `os`: target operating system, e.g., `linux` or `windows`.
- `architecture`: CPU architecture, e.g., `amd64`, `arm64`, `arm`, `ppc64le`.
- `variant`: optional architecture variant, e.g., `arm/v7`, `arm64/v8`.
- `os.version`: optional target OS version, especially critical when Windows host/image compatibility requires matching.
- `os.features`: required OS capabilities represented per image spec.

A descriptor's `platform` may be omitted on non-platform-specific artifacts/indexes; never treat every platform-less descriptor as a safe image exempt from checks. For runnable child manifests, compare the descriptor `platform` against the inner config to catch mismatches.

### 2.4. Illustrative Index Structure JSON

~~~json
{
  "schemaVersion": 2,
  "mediaType": "application/vnd.oci.image.index.v1+json",
  "manifests": [
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
      "size": 2048,
      "platform": {"os": "linux", "architecture": "amd64"}
    },
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
      "size": 2050,
      "platform": {"os": "linux", "architecture": "arm64", "variant": "v8"}
    },
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc",
      "size": 3050,
      "platform": {
        "os": "windows",
        "architecture": "amd64",
        "os.version": "10.0.20348.0"
      }
    }
  ]
}
~~~

**Learning fixture only:** the three digest strings `aaaa...`/`bbbb...`/`cccc...` reference no real registry images, and `size` values are synthetic. The Windows `os.version` example does **not** prove production patch/build compatibility: verify against real base images, hosts, and Microsoft/Kubernetes documentation.

### 2.5. An Index Digest Is Not Proof All Children Were Scanned

A valid signature on the index digest proves the signer approved the index bytes, **not that every child image is CVE-free or has an SBOM**. Likewise, scanning/signing an amd64 child does not mean arm64/Windows children passed the gate. Maintain the mapping:

~~~text
Release tag -> immutable index digest
  -> expected platform tuple
  -> child manifest digest
  -> image config + layers digest
  -> SBOM/provenance/signature/scanning evidence
  -> policy decision for that platform
~~~

## 3. Platform and OS Compatibility Is a Precondition for Safety

### 3.1. OS and Architecture Are Not Automatically Interchangeable

A binary built for `amd64` cannot normally execute directly on `arm64`; emulation may work in builders/runtimes when configured, yet **never assume** production nodes run QEMU. A Windows base image is incompatible with a Linux kernel/node. An image index is **variant-selection metadata**, not a runtime binary translator on pull.

### 3.2. Architecture, Variant, and ABI

On Linux, containers can hold statically compiled or dynamically linked binaries; platform risks include:

- Native extensions compiled only for `amd64` packaged inside an `arm64` image.
- Cross-compiled binaries built with wrong `GOARCH`/`CGO_ENABLED` or wrong libc ABI.
- CPU feature baselines like `amd64/v3` or ARM variants exceeding real node CPUs, causing `Illegal instruction`.
- Dependencies shipping different package versions per architecture, yielding different SBOMs/CVEs.
- Build cache/cross-stage `COPY` accidentally copying a build-host binary instead of the target binary.

Metadata `architecture=arm64` does not prove the layer contains an arm64 binary: verify binary provenance/ABI and run startup smoke tests on real target nodes/runners for critical systems.

### 3.3. Windows Adds Kernel/Image Version Constraints

Windows containers enforce strict base image and host kernel compatibility rules; Kubernetes Windows normally runs containers in **process isolation**, not supporting Hyper-V isolation for Windows Pods per upstream docs. Across multiple Windows Server releases, verify **`os.version`, base image tag/build, node OS build, and the compatibility matrix**. On Kubernetes, `node.kubernetes.io/windows-build` helps match builds (e.g., `10.0.20348` for Windows Server 2022), while patch-level/hotfix compatibility requires checking release documentation.

### 3.4. "Windows Container" Does Not Mean "HostProcess"

Windows HostProcess Pods serve host-administration tasks with very broad privileges and a different trust boundary from ordinary Windows application Pods. They are not a default option to "fix" failing Windows images. Never create HostProcess demos on shared clusters. This lesson covers mechanisms and control policies without granting host execution rights.

### 3.5. Permitted Platforms Are a Policy Choice, Not Every Available Platform

Suppose an organization defines:

~~~yaml
# PSEUDOCONFIG for CI policy, not a Kubernetes API object.
release: payments-api
allowedPlatforms:
  - os: linux
    architecture: amd64
  - os: linux
    architecture: arm64
deniedPlatforms:
  - os: windows
  - os: linux
    architecture: "386"
rules:
  requireIndexDigestPinning: true
  requirePerPlatformScan: true
  requirePerPlatformSBOM: true
  requireApprovedBaseImages: true
  rejectUnreviewedRunnableVariants: true
~~~

If a release index gains an unapproved `windows/amd64` entry, the pipeline must fail or require an exception, even when Linux variants pass full scanning. **Never auto-expand the allowlist** just because a tag carries a new platform.

## 4. Threat Model for Multi-Platform Releases

### 4.1. Assets to Protect

Assets include source/build scripts, builders, base image digests, dependency mirrors, registry credentials, image indexes/child manifests, SBOMs, provenance attestations, signing keys/OIDC identities, admission policies, image caches, and runtime nodes. Attackers may attempt to swap a child digest, omit scan evidence, abuse compiler flags, or turn a poorly tested architecture into an entry vector.

### 4.2. Weakness Matrix by Layer

| Layer | Scenario | Consequence | Control |
| --- | --- | --- | --- |
| Build matrix | Tests run on amd64 only | ARM64 binary broken/unhardened | Test every supported platform |
| Base image | Windows child uses stale base tag | CVEs or host incompatibility | Pin/check approved base digest per OS/build |
| OCI index | Tag replaced by index with new child | Runs unverified artifact | Pin root digest, verify platform set and promotion |
| Attestation | Only index signed; Windows child SBOM missing | Undetected vulnerabilities | Evidence closure per runnable child |
| Scanner | Linux-only scanner inspects Windows child | False negatives, wrong CVE mapping | Scanner supporting target OS/packages |
| Registry | Broad push rights on index/child | Artifact substitution | Least privilege, immutability, provenance |
| Scheduler | Windows Pod lands on Linux node | Pull/start failure | `nodeSelector`/taints, `spec.os.name`, runtime checks |
| Admission | Policy forces Linux seccomp onto Windows | Blocks valid Pods or forces bypasses | OS-specific validation |
| Runtime | Windows HostProcess enabled by mistake | Privilege escalation to host | Explicit deny and break-glass isolation |
| Patching | Windows node upgraded, image lagging | Startup failure/compatibility gap | Host/build/image matrix + canary |

### 4.3. Why "Small Image Size" Is Insufficient

A `scratch`/distroless image holds fewer packages yet still contains app binaries/CAs/data files and depends on the host kernel/OS. An arm64 image having fewer packages than amd64 is not automatically safer. Scan coverage, integrity, memory safety, permissions, configuration, and runtime policies determine actual risk.

## 5. Multi-Architecture Build Process: Correctness and Integrity

### 5.1. Common Build Strategies

Docker Buildx/BuildKit supports multi-platform builds via `--platform` with three main strategies:

| Strategy | How it works | Risks / dependencies |
| --- | --- | --- |
| **Native builders** | amd64 and arm64 builders run on matching hardware | Must manage uniform toolchains, trust/patches/builders |
| **Cross-compilation** | Compiler runs on build platform, outputs target OS/arch binary | Wrong CGO/ABI flags, native deps, no runtime execution test |
| **QEMU emulation** | Executes target architecture user-space via binfmt/QEMU | Lower performance, differs from native behavior, must trust emulator binary |

Never install QEMU/binfmt using a `--privileged` container on production nodes or shared runners just to finish a lab. If a sandbox already has a supporting builder, you can use it; production should prefer isolated trusted builders and native runtime smoke tests. Buildx WCOW/Windows container workflows have their own prerequisites; **never assume a Linux builder can create a Windows image just by passing `--platform=windows/amd64`**.

### 5.2. Inspect Builder Before Building

~~~sh
# Read builder metadata only; makes no node configuration changes.
docker buildx version
docker buildx ls
docker buildx inspect --bootstrap
~~~

`--bootstrap` may start a BuildKit instance per driver; run only on authorized sandbox machines, as it is not completely side-effect-free. A builder's supported platform list **does not** prove every workload test passed on a native host.

### 5.3. Target-Aware Multi-Architecture Go Dockerfile

Example for a statically compiled **Linux** Go app without CGO; not a Windows binary:

~~~dockerfile
# syntax=docker/dockerfile:1
# APPROVED_GO_BUILDER: base image/digest approved and pinned by CI.
FROM --platform=$BUILDPLATFORM golang:1.24-alpine AS build
WORKDIR /src
ARG TARGETOS
ARG TARGETARCH
ARG TARGETVARIANT
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -buildvcs=true -ldflags="-s -w" -o /out/app ./cmd/app

# scratch suits only static builds needing no external runtime files.
FROM scratch
COPY --from=build /out/app /app
USER 65532:65532
ENTRYPOINT ["/app"]
~~~

This is a **reference sample to adapt**, not copy/paste verbatim: `go.mod`/`go.sum` and `./cmd/app` must exist; builder digests, base image provenance, CA bundles, timezone/data files, SBOMs, and image signing must be added. `golang:1.24-alpine` only illustrates toolchain/tag and **must not be treated as the latest or approved version**. `TARGETVARIANT` is declared, yet the Go compiler may need secondary mappings like `GOARM`/`GOAMD64` per target; check each architecture and CPU baseline.

### 5.4. Distinguishing `BUILDPLATFORM` and `TARGETPLATFORM`

- `BUILDPLATFORM`: environment where the builder executes, e.g., `linux/amd64`.
- `TARGETPLATFORM`: target image platform requested by BuildKit, e.g., `linux/arm64`.
- `TARGETOS`/`TARGETARCH`/`TARGETVARIANT`: target components convenient for compilers/toolchains.

When using `FROM --platform=$BUILDPLATFORM` for a Go build stage, the compiler runs natively on the builder and outputs a target binary. The **final image stage** must match the target; accidentally copying a host-arch binary yields an image tagged `arm64` in metadata containing an `amd64` binary. Verify output binaries and run smoke tests on real arm64 nodes or trusted CI sandbox emulators.

### 5.5. Building `linux/amd64` + `linux/arm64`

~~~sh
# Illustrative build command; requires real Dockerfile/project and sandbox registry.
# NEVER push to production registries or use real credentials.
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.test/lab/payments-api:review-001 \
  --provenance=true \
  --sbom=true \
  --push \
  .
~~~

Run only with a **dedicated sandbox registry**; example names do not exist outside the learning environment. Exporting multi-platform images via `--push` requires builder/registry index support and publish permissions. Buildx `--load` into the classic Docker Engine has multi-platform limitations; do not misdiagnose an image error if the builder cannot load an index into the local store.

### 5.6. Never Use Mutable Tags as Release Identity

After building, record the **index digest**, not just the tag:

~~~text
Release: payments-api 2.4.0
Source revision: <GIT_COMMIT_ID>
Index digest: sha256:<INDEX_DIGEST>
linux/amd64 child: sha256:<AMD64_DIGEST>
linux/arm64 child: sha256:<ARM64_DIGEST>
Build recipe/toolchain: <APPROVED_REVISIONS>
Build attestation: <EVIDENCE_URI>
SBOM and vulnerability decisions: per-platform evidence links
~~~

When promoting staging → production, verify image bytes/digests after copying; registry copy tools vary in OCI index/attestation support. Identical tags across two registries prove neither identical indexes nor identical signatures.

### 5.7. Windows Images Require Separate Pipelines/Checks

Windows base images require compatible Windows container tooling/host/build setups. Some pipelines build on native Windows builders and merge manifests in the registry; enforce safeguards checking **Windows child digest, Windows base build, test node version, and software inventory/patches** before adding to the index. Never merge an unscanned Windows child into an approved index merely to hit "all 3 platforms."

## 6. Inspecting Indexes and Every Child Manifest with Read-Only Tools

### 6.1. `imagetools inspect` Uses the Registry API

~~~sh
# May require authentication for private registries: use a read-only account.
docker buildx imagetools inspect \
  registry.example.test/team/payments-api@sha256:<INDEX_DIGEST>
~~~

The tool prints media types, root digest, and entries like `Platform: linux/amd64`, `linux/arm64`, `windows/amd64`. This is **metadata**, not certification that the image has zero CVEs. For private registries, never share access tokens or login output.

### 6.2. Fetch Raw Index JSON Without Pulling Layers

~~~sh
docker buildx imagetools inspect --raw \
  registry.example.test/team/payments-api@sha256:<INDEX_DIGEST>
~~~

Output lets you inspect `manifests[].digest`, `mediaType`, `platform`, and `os.version`. If output is a **single image manifest** without a `manifests` array, the image is not a multi-platform index at that reference. If the index includes nested indexes or platform-less artifact descriptors, inspectors must classify `mediaType` and references accurately rather than treating them as runnable OS entries.

### 6.3. Distinguish Registry Index Inspection from Local Image Inspect

`docker image inspect` reads metadata for images already pulled into the local engine/store and may reflect only **one pulled variant**, not every entry in the remote index. To answer "what does this registry tag hold?", prefer `imagetools inspect`, `skopeo inspect --raw docker://...`, or `crane manifest` per approved tooling.

### 6.4. Comparing Root Digest and Child Digests

Example of well-structured design output:

~~~text
index digest           sha256:<INDEX>
  linux/amd64          sha256:<LINUX_AMD64>
  linux/arm64          sha256:<LINUX_ARM64>
  windows/amd64        sha256:<WINDOWS_AMD64>
required platforms:    linux/amd64, linux/arm64
allowed optional:      none
decision:              FAIL (unapproved windows/amd64 runnable child)
~~~

If organizational policy permits only the two Linux platforms, having an extra Windows child does not make the image "more versatile and automatically allowed": **it is an unreviewed surface-area change**.

### 6.5. Descriptor and Config Inconsistencies

A publisher might accidentally or maliciously declare descriptor `platform.os=linux, architecture=arm64` when the inner image config/binary does not match. Additional verification steps:

1. Resolve each manifest digest.
2. Read the config descriptor and config JSON to check `os`/`architecture`/`variant`.
3. Compare against the index descriptor platform.
4. Check artifact/build attestations bound to that exact child digest.
5. Run startup validation on a matching test runner/node when safe.

Mismatches must **fail closed**; never deploy to production "to see if it starts."

## 7. Linux-Specific Hardening and Architecture Variants

### 7.1. Linux Security Controls Apply to Both amd64 and arm64, Yet Effectiveness Needs Verification

Common controls:

- Run `runAsNonRoot` with appropriate UID/GID; drop `ALL` capabilities unless required.
- `allowPrivilegeEscalation: false`, `readOnlyRootFilesystem: true` with minimal writable volumes.
- `seccompProfile: RuntimeDefault` or approved profiles; Linux Security Modules like SELinux/AppArmor per distro/node.
- Node hardening: kernel patches, container runtime, user namespaces if available, cgroups/PID limits, and runtime monitoring.
- No host sockets, privileged containers, or unnecessary `hostPath`.

**Do not assume identical effectiveness on every node:** syscall sets, seccomp profile coverage, LSM availability, kernel builds, and container runtime patches can differ between amd64 and arm64 node pools. Verify effective runtime security contexts and node-level evidence.

### 7.2. Minimal Linux Pod Template (Abbreviated)

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: api-linux-demo
  namespace: container-security-lab
spec:
  os:
    name: linux
  nodeSelector:
    kubernetes.io/os: linux
    kubernetes.io/arch: amd64
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 65532
    runAsGroup: 65532
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: registry.example.test/lab/api@sha256:<INDEX_DIGEST>
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 50m
          memory: 64Mi
        limits:
          memory: 256Mi
~~~

`image` is a placeholder; never deploy verbatim. `spec.os.name` declares the OS, while `nodeSelector` ensures the scheduler picks a matching Linux amd64 node; for arm64, change `kubernetes.io/arch` and confirm the index contains an approved arm64 child. Adjust resource limits/probes/writable volumes for real applications.

### 7.3. Different Architectures Do Not Automatically Change RBAC

A ServiceAccount shared by the same Deployment across amd64 and arm64 receives the **same Kubernetes RBAC rights**. Yet differing binaries/libraries create distinct attack surfaces. If one node pool is less trusted or handles sensitive workloads, consider separate Deployments/SAs and dedicated node affinity policies per threat model.

### 7.4. Check Seccomp/LSM Per Node

A Linux seccomp profile is a syscall filter, not a CVE scanner; SELinux/AppArmor are kernel/node LSM controls. Verify the runtime actually applies the intended profile; avoid switching to `Unconfined`/privileged if an ARM app hits a syscall error. If extra syscalls are needed, grant a custom profile with an owner, test coverage, and expiry.

## 8. Windows Container Security: Applying Windows-Appropriate Policies

### 8.1. Windows Does Not Support All Linux Pod Security Fields

Windows containers on Kubernetes do not directly use Linux `capabilities`, `seccompProfile`, SELinux, AppArmor, POSIX UID/GID, `fsGroup`, or `readOnlyRootFilesystem` in the same way. `privileged: true` has no ordinary Windows equivalent; Windows **HostProcess** is a Pod mode with distinct host-level risks. A naive policy demanding "every Pod must drop ALL capabilities and use seccomp RuntimeDefault" will reject valid Windows Pods, or tempt operators to disable the policy entirely.

### 8.2. Windows Controls to Evaluate

| Control | Windows Pod/node | Meaning |
| --- | --- | --- |
| User process | `windowsOptions.runAsUserName: ContainerUser` when app supports | Avoid `ContainerAdministrator` unless needed |
| Windows base images | Approved Nano Server or Server Core | Match app API support, patches/builds |
| Host/build alignment | `os.version` + Windows node build labels | Prevent runtime compatibility failures |
| Secret volumes | NTFS ACLs, encryption-at-rest (e.g., BitLocker) | Protect Secret data on Windows node disks |
| HostProcess | Deny by default, allowlist/break-glass | Stop workloads from gaining host-level rights |
| gMSA | CredentialSpec policy/AD identity if truly needed | Domain identity and scoped secret exposure |
| Node monitoring | Defender/EDR, OS patching, Windows event logs | Detect runtime anomalies and drift |
| Network isolation | Windows-compatible CNI/NetworkPolicy implementation | Effectiveness varies by CNI/node version; test |

Per Kubernetes security docs, Secrets on Windows nodes can be written in cleartext to local storage; therefore ACLs and disk encryption are essential, unlike Linux assumptions of `tmpfs`-backed Secrets. "The base image has ACLs" alone is insufficient to protect host disks.

### 8.3. `ContainerUser` and `ContainerAdministrator`

Windows images carry different defaults:

- Nano Server normally uses `ContainerUser` per Kubernetes docs.
- Server Core normally defaults to `ContainerAdministrator`.

Pick `ContainerUser` or a non-privileged app account where supported; verify filesystem ACLs and Windows service dependencies. Never set Linux `runAsUser: 10001` on a Windows Pod; use `securityContext.windowsOptions.runAsUserName`. Binaries/PowerShell commands may require different rights; never elevate to Administrator to clear a failure without investigating first.

### 8.4. Windows Pod Template (Do Not Deploy Directly)

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: api-windows-demo
  namespace: container-security-lab
spec:
  os:
    name: windows
  nodeSelector:
    kubernetes.io/os: windows
    kubernetes.io/arch: amd64
    node.kubernetes.io/windows-build: "10.0.20348"
  automountServiceAccountToken: false
  containers:
    - name: api
      image: registry.example.test/lab/api-win@sha256:<WINDOWS_INDEX_DIGEST>
      securityContext:
        windowsOptions:
          runAsUserName: "ContainerUser"
      resources:
        requests:
          cpu: 100m
          memory: 256Mi
        limits:
          memory: 1Gi
~~~

This is a schema/design template for review, not a runnable workload: the image is a placeholder and build `10.0.20348` illustrates Windows Server 2022 only. Use a Windows image base/build compatible with real nodes, proper resource sizing, and Windows runtime support. If Windows nodes are tainted, add matching platform-approved tolerations; never grant catch-all tolerations for all taints.

### 8.5. Linux Fields **Not** Permitted in Windows Pods

With `spec.os.name: windows`, Kubernetes disallows several Linux-only fields, including `hostPID`, `hostIPC`, `seLinuxOptions`, `seccompProfile`, `fsGroup`, `sysctls`, `runAsUser`, `runAsGroup`, `supplementalGroups`, container `capabilities`, `readOnlyRootFilesystem`, `privileged`, `procMount`, and related version-dependent fields. Do not rely solely on this lesson's summary list: check field compatibility in the documentation for your active Kubernetes release.

### 8.6. HostProcess Is a Sensitive Exception

HostProcess containers are Windows workloads capable of accessing host resources, typically serving node/network administration. **Never use HostProcess to run regular applications.** Admission policies should reject `windowsOptions.hostProcess: true` in app namespaces; if a platform agent genuinely needs it, restrict to approved namespaces/SAs/image digests, with auditing and dedicated node pools. Labs in this lesson **do not enable HostProcess**.

### 8.7. gMSA Is Not a Linux ServiceAccount and Does Not Replace RBAC

Group Managed Service Accounts allow Windows containers to use Active Directory identities via CredentialSpecs and related webhooks/policies. Kubernetes `serviceAccountName` governs API identity, while gMSA governs domain identity. Protect permissions to use CredentialSpecs, domain access, secrets, key rotation, and admission. Never use gMSA as a reason to grant `cluster-admin`.

## 9. Kubernetes Scheduling: `spec.os.name` Is Not a Node Selector

### 9.1. Three Information Layers That Must Agree

| Source | Example | Who consumes it? |
| --- | --- | --- |
| Image index descriptor | `os=windows, architecture=amd64, os.version=...` | Registry client/container runtime |
| Pod `spec.os.name` | `windows` or `linux` | Kubernetes API validation/policy and Pod OS metadata |
| Pod scheduling constraints | `nodeSelector: kubernetes.io/os: windows` + build label | Scheduler picking candidate nodes |

Per the Kubernetes Windows user guide, **`spec.os.name` is not used by the scheduler to select nodes**. Therefore, include `nodeSelector`/node affinity and taints/tolerations where needed. A Pod with `spec.os.name=windows` lacking scheduling constraints can land on a Linux node and fail with `ImagePullBackOff`/`ContainerCreating`/runtime errors; that is a compatibility failure, not a passing image security gate.

### 9.2. Useful Node Labels

~~~sh
# Read-only when authorized to view node metadata in a sandbox cluster.
kubectl get nodes \
  -L kubernetes.io/os,kubernetes.io/arch,node.kubernetes.io/windows-build

kubectl get nodes -l kubernetes.io/os=windows
kubectl get nodes -l kubernetes.io/os=linux,kubernetes.io/arch=arm64
~~~

Windows node label `node.kubernetes.io/windows-build` typically indicates major.minor.build to match Windows images; do not treat patch revisions/KB levels as a simple string-matching problem. Verify the support matrix for your Windows Server release, kubelet, containerd, and CNI.

### 9.3. Taints/Tolerations Do Not Replace OS Selection

Windows nodes may carry a taint such as `os=windows:NoSchedule`. A Windows Pod needs a **matching toleration** and tight `nodeSelector` to stay off Linux nodes; yet a toleration only allows the scheduler to consider tainted nodes — it **does not force the Pod to run only on Windows**. Never grant catch-all tolerations to application Pods, as that opens unapproved node pools.

~~~yaml
# Fragment only if nodes actually carry taint os=windows:NoSchedule
nodeSelector:
  kubernetes.io/os: windows
  node.kubernetes.io/windows-build: "10.0.20348"
tolerations:
  - key: os
    operator: Equal
    value: windows
    effect: NoSchedule
~~~

### 9.4. Pod OS Inside Deployment Templates

For Deployments:

~~~text
spec.template.spec.os.name
spec.template.spec.nodeSelector["kubernetes.io/os"]
spec.template.spec.nodeSelector["kubernetes.io/arch"]
spec.template.spec.nodeSelector["node.kubernetes.io/windows-build"]
~~~

CI policies must inspect `spec.template.spec` on Deployments/StatefulSets/DaemonSets/Jobs/CronJobs at their exact template paths (CronJobs add `jobTemplate.spec.template`). Checking direct Pods alone is insufficient because controllers create Pods later.

### 9.5. Mixed-OS Clusters Need OS-Specific DaemonSets/Agents

A Linux agent with privileged mounts/seccomp cannot run unchanged on Windows nodes. Monitoring, logging, security agents, CNI/CSI plugins, and admission helpers may require OS-specific images/manifests. Node taints can keep agents off Windows nodes, creating **blind spots** if metrics/audits come solely from Linux. Verify monitoring coverage across every permitted node pool.

## 10. Pod Security Standards and OS-Branched Policies

### 10.1. Why a Single Linux Baseline Fails

In Kubernetes Pod Security Standards (PSS), certain Restricted checks apply to Linux-specific fields like `seccompProfile`, capabilities, and `allowPrivilegeEscalation` depending on version. Starting with Kubernetes v1.25, Linux-only Restricted checks evaluate `spec.os.name != windows` for these three control groups. Organizations must pin/check policy versions rather than guessing behavior on older clusters.

Never "fix" this by disabling Pod Security Admission entirely for Windows namespaces: shared controls and Windows-specific protections must stay enforced.

### 10.2. Sensible Policy Requirement Matrix

| Check | Linux Pod | Windows Pod | Validation |
| --- | --- | --- | --- |
| OS identity | `spec.os.name: linux` | `spec.os.name: windows` | Pod spec |
| Node match | `kubernetes.io/os=linux`, right arch | `kubernetes.io/os=windows`, right build | Scheduling/effective node |
| Non-root | Non-zero UID, non-root image | `ContainerUser` when feasible, `runAsNonRoot` per version/policy | SecurityContext + runtime user |
| Capabilities | Drop ALL unless required | Linux capabilities unsupported | OS conditional |
| Seccomp | `RuntimeDefault`/approved profile | Do not set Linux seccomp field | OS conditional |
| SELinux/AppArmor | When supported by distro/runtime | Do not apply Linux LSMs | Node evidence |
| Root filesystem | Read-only when feasible | Do not require Linux `readOnlyRootFilesystem` | OS conditional |
| Privilege | Deny `privileged` + host access | Deny HostProcess by default | Separate controls |
| Node Secrets | Linux `tmpfs` semantics per platform | Windows ACLs + disk encryption | Storage/node checks |
| Registry policy | Digest, signature, SBOM, scan | Same, yet scanner/OS base differs | Per-platform evidence |
| Runtime monitoring | Linux eBPF/audit/agent | Windows events/EDR/security agent | Coverage check |

Common requirements — no unnecessary API tokens, image allowlists, pinned digests, resource limits, approved registries, and disallowing host access — remain valuable, though implementation differs by OS.

### 10.3. Beware Misdeclared Pod OS Fields

If a policy merely sees `spec.os.name=windows` and skips seccomp/capabilities checks, a Pod creator might misdeclare the OS to exploit a validation gap. While the API server/runtime rejects incompatible combinations, organizations should also:

1. Verify `spec.os.name` matches scheduling constraints.
2. Verify image index/child descriptor OS against trusted artifact evidence.
3. Verify runtime node labels and actual child digest.
4. Deny unpermitted OS configurations or missing required fields.
5. Test all Pod/controller/admission paths to prevent bypasses.

Do not assume OPA/Gatekeeper/Kyverno CEL admission can always query registries directly to check image OS: you typically need data from an image-policy service, signatures/attestations, or a trusted artifact catalog.

### 10.4. Use Pod Security Admission with Exact Version/Modes

Namespaces can declare `pod-security.kubernetes.io/enforce`, `audit`, and `warn` at `baseline` or `restricted` plus policy version, depending on cluster. `warn`/`audit` do not equal `enforce`. For mixed OSes, check PSS version and whether Pod specs set `os.name` properly. A namespace holding an exception for Windows does not justify permitting privileged Linux Pods in it.

### 10.5. Treat HostProcess as an Independent Axis

Windows HostProcess involves `securityContext.windowsOptions.hostProcess`, carrying special preconditions and host network/privilege semantics. Validators must block HostProcess in app namespaces and inspect related runtime/Pod controls rather than checking only Linux `privileged: true`. For legitimate platform agents, use dedicated namespaces/node pools, least-privilege workload identities, and approved image digests/provenance.

## 11. Vulnerability Scanning per OS/Architecture Variant

### 11.1. "Scanning an Index" May Only Be Orchestration

A scanner passed `image@sha256:<INDEX_DIGEST>` might:

- Scan every runnable child manifest.
- Pick only the platform matching the scanner host.
- Lack support for Windows packages or certain architectures.
- Properly skip attestation-only descriptors.
- Fail on an unsupported platform.

Inspect the scanner's **scope/coverage report**; never accept "scan succeeded" without listing the exact child digests analyzed.

### 11.2. Why CVE Results Differ by OS

| Child | Package inventory | CVE/OS advisory source |
| --- | --- | --- |
| Linux amd64 Debian-based | `dpkg` packages, OpenSSL, native addons | Debian security advisories + upstream |
| Linux arm64 Debian-based | May differ in binary/native package versions | Debian advisories for exact arch/package |
| Linux amd64 Alpine-based | `apk`/musl and packages differing from Debian | Alpine advisories + upstream |
| Windows Server Core | Windows OS components/base image, .NET/Win32 app libs | Microsoft advisories and Windows-capable scanner |

Never copy severity mappings mechanically from one distro to another. For Windows, inspect both **container base patch provenance and node host patch state**; container image scanning does not replace host OS vulnerability management.

### 11.3. SBOMs Are **Per-Child Inventories** When Dependencies Differ

~~~text
Release index digest: sha256:<ROOT>
linux/amd64 child: sha256:<A>
  SBOM: artifact://sbom/<A>.spdx.json
  Scan: artifact://scan/<A>.json
  Scan database timestamp: <UTC>
linux/arm64 child: sha256:<B>
  SBOM: artifact://sbom/<B>.spdx.json
  Scan: artifact://scan/<B>.json
  Scan database timestamp: <UTC>
windows/amd64 child: sha256:<C>
  SBOM: NOT AVAILABLE
  Scan: NOT EXECUTED
  Decision: FAIL / NOT RELEASED
~~~

If Windows is not an allowed platform, an index containing Windows still requires **blocking or exception management**. If Windows is an allowed platform, missing SBOM/scan results in **UNKNOWN or FAIL per gate**, never PASS.

### 11.4. Where Do SBOMs Live?

BuildKit can generate SBOM attestations and attach them as OCI artifacts linked to the image/index. `docker buildx imagetools inspect` supports per-platform SBOM templates in supported versions. Illustrative example:

~~~sh
# Read platform SBOM metadata from registry; requires tool/version support.
docker buildx imagetools inspect \
  registry.example.test/lab/api@sha256:<INDEX_DIGEST> \
  --format '{{json (index .SBOM "linux/amd64").SPDX}}'
~~~

Never assume every release automatically has `.SBOM`: the builder must actually emit SBOM attestations and the registry/exporter must support them. If evidence is absent, record `MISSING`; never fabricate an empty SBOM to pass a gate.

### 11.5. Scanners Must Distinguish Supported from Unsupported

Proper per-child outputs:

- `PASS`: scanner supported, solid package discovery, findings within policy thresholds, evidence fresh.
- `FAIL`: unexempted critical/high finding, or policy violation (prohibited package/base).
- `UNKNOWN`: scanner lacks Windows/architecture support, corrupt SBOM, missing advisory data, timeout, or stale results.

In production, `UNKNOWN` **never equals PASS**. Short-term exceptions may be granted by owner/security approver with compensating controls; never replace them with a fake "green scan."

### 11.6. Avoid Losing Variant Info When Aggregating Findings

A dashboard collapsing all CVEs into a single flat list loses critical context:

- CVEs affecting only `linux/arm64`.
- CVEs in a Windows base absent from Linux.
- Findings "not affected" on one architecture yet vulnerable on another.
- Different scanner versions/databases across builders.

Key findings by `index digest + child digest + OS/architecture/variant + SBOM identity + scanner version/database time`. Executive dashboards can summarize yet must drill down to each variant.

## 12. Signatures, Attestations, and Supply-Chain Policies per Platform

### 12.1. Three Distinct Questions

1. **Is the index signed/approved?** Signature over the root index digest.
2. **Did every child come from a trusted build?** Provenance linking source, builder, materials, and child digest.
3. **Does every child meet security requirements?** Complete SBOM/scan/license/policy outcomes for that OS/arch.

These are three separate assertions. A signature guarantees only that a signer/identity signed an artifact digest under matching trust policy; **it does not prove CVE-free status, passing tests, or valid provenance**.

### 12.2. Pin Digests at the Right Level

When a Kubernetes manifest specifies `image: repo@sha256:<INDEX_DIGEST>`, the index is digest-immutable, while nodes choose children by platform. Admission can verify the root digest/signature; additionally, require a gate confirming **every runnable child** in the index matches the allowlist and has platform-specific evidence.

Pinning `repo@sha256:<LINUX_AMD64_CHILD_DIGEST>` will fail on arm64 because that digest lacks the arm64 variant. Avoid pinning a single child digest for multi-architecture workloads unless the Deployment is strictly pinned to that OS/arch intentionally.

### 12.3. Provenance Should Map to Child Digests

~~~text
subject.digest: sha256:<CHILD_DIGEST> or sha256:<INDEX_DIGEST>
builder.id: approved-build-service
source.repository: approved Git repository
source.revision: reviewed commit
materials: approved pinned base image digests
target.platform: linux/amd64 | linux/arm64 | windows/amd64
build.recipe: approved Dockerfile/pipeline
build.timestamp: UTC
verification: signature + issuer/identity + policy result
~~~

Know whether each attestation's **subject** is the index or a child; never assume child coverage if the subject is only the index and contents fail to list/reconcile per-platform materials. SLSA/in-toto/Cosign/BuildKit schemas differ; use versioned policy adapters.

### 12.4. "Signing the Index Is Enough" Answers Only One Question

Signing the root index digest protects **integrity of the descriptor list**. It does not verify that binaries inside every child were built safely, base images were vetted, or Windows scanners covered the variant. Pair with producer identity/provenance, SBOM/scan evidence, and runtime selection verification.

### 12.5. Attestation Descriptors and `unknown/unknown`

Some tools display `unknown/unknown` when an index carries platform-neutral artifact/attestation manifests. Neither force them to look like runnable Windows/Linux images nor blindly ignore every unknown entry:

1. Classify `mediaType`/`artifactType` and annotations.
2. Determine whether the descriptor is actually a runnable child image.
3. If attestation/SBOM, verify relationship and content integrity.
4. If an image with indeterminable OS/arch, **fail closed**/flag unsupported.
5. Never let attackers disguise entries as `unknown/unknown` to evade scanner policies.

### 12.6. Registry Promotion and Trust Boundaries

A pipeline may sign an image before pushing to staging; promoting to production must preserve exact digests and referrer evidence, or re-sign/re-attest under explicit policy. Caches/proxies and registry syncs can drop SBOM referrers or alter manifest media types. Test `inspect → verify → scan → deploy` after promotion using the production registry reference, rather than trusting staging metadata alone.

## 13. Designing an Image-Policy Gate Across All OS/Arch Variants

### 13.1. Two Input Matrices

**Allowed set (Policy matrix):**

| Workload | Allowed platform | Node pool | Required evidence |
| --- | --- | --- | --- |
| payments-api | `linux/amd64` | Approved Linux amd64 | Index signature, amd64 SBOM/scan, non-root |
| payments-api | `linux/arm64` | Approved Linux arm64 | Index signature, arm64 SBOM/scan, non-root |
| batch-win | `windows/amd64` + approved build | Matching Windows Server pool | Windows SBOM/scan, build compatibility, `ContainerUser` |
| experimental | `unknown` | None | Deny by default |

**Observed set (Observed index and child matrix):**

| Platform descriptor | Child digest | SBOM | Scan | Platform smoke test | Decision |
| --- | --- | --- | --- | --- | --- |
| `linux/amd64` | `sha256:<A>` | PASS | PASS | PASS | PASS |
| `linux/arm64` | `sha256:<B>` | PASS | PASS | PASS | PASS |
| `windows/amd64` | `sha256:<C>` | MISSING | UNKNOWN | NOT RUN | FAIL if unapproved/required |

### 13.2. Policies Must Address Both Extra and Missing Platforms

Two mandatory properties:

1. **Coverage:** every required platform supported by the release has a valid runnable child, complete evidence, and passing tests.
2. **Exclusivity:** every published runnable child belongs to approved platforms; extra `linux/386` or Windows entries must never be silently ignored.

An image containing all required Linux variants **plus an unapproved variant** still fails a strict release gate. Conversely, an index with only `linux/amd64` fails if production runs arm64 nodes and the workload claims multi-platform support.

### 13.3. Separate Static Checks from Dynamic Checks

- **Static:** parse OCI index JSON, descriptor tuples, digest syntax, platform allowlist, uniqueness, annotation/manifest hierarchy.
- **Evidence:** verify signatures/attestations, per-child SBOM/scan, approved sources/base images.
- **Runtime:** test on matching OS/arch/node builds, security contexts, and application behavior.
- **Deployment:** verify scheduling, selected digest, effective admission, node patch state, and runtime monitoring.

Static OPA/CEL policies cannot prove an ARM native runner executed or a Windows scanner detected all packages; link external evidence via digests.

### 13.4. Release Gate Pseudocode (Not a Runnable AdmissionPolicy)

~~~text
input:
  indexDigest, indexJSON, requiredPlatforms, allowedPlatforms
  approvedBuilderIdentities, signedAttestations, SBOMs, scanReports

assert indexDigest equals sha256(content bytes)
assert index is approved media type and registry reference immutable

children = classify descriptors by mediaType and platform
for each descriptor:
  if runnable:
    assert platform tuple valid and explicitly allowed
    assert unique platform resolution per supported node constraint
    assert descriptor digest matches fetched child manifest
    assert child config os/architecture/variant compatible
    assert builder/provenance signature and materials approved
    assert SBOM bound to exact child digest and platform
    assert supported scanner report exists and is current
    assert no unapproved vulnerability/license/base-image violation
    assert platform-specific smoke test PASS
  else:
    assert artifact type known and relationship verified

assert set(requiredPlatforms) is subset of set(passedRunnablePlatforms)
assert no unapproved runnable platform remains
emit PASS / FAIL / UNKNOWN plus evidence for each platform
~~~

### 13.5. Why Fail-Open Is Dangerous

If a scanner errors with "Windows unsupported" yet the pipeline passes green because zero CVE findings were emitted, you create a policy hole. Having no findings **differs** from lacking scanning capability. Similarly, missing attestations or unknown manifest types are no reason to skip. Verify coverage before evaluating severity.

## 14. OS-Aware Policy-as-Code: What to Check Where?

### 14.1. Pipeline Policy Differs from Admission Policy

**Release CI** can inspect raw index JSON, every child manifest, signatures, SBOMs, and vulnerability reports using read-only registry credentials. An **admission controller** normally sees Kubernetes Pod/Deployment objects; it cannot necessarily pull and parse registry indexes at admission time. **Runtime enforcement** executes on nodes, where kernel/host build/CRI metadata and the actual child digest are known. Never claim a CEL expression inspecting `image: repo:tag` verified every OS variant.

### 14.2. Testing Policies Against Normalized Data

A pre-check can consume **input generated by a verified registry inspector**:

~~~json
{
  "release": "payments-api-2.4.0",
  "indexDigest": "sha256:<INDEX_DIGEST>",
  "requiredPlatforms": ["linux/amd64", "linux/arm64"],
  "allowedPlatforms": ["linux/amd64", "linux/arm64"],
  "runnableChildren": [
    {"platform": "linux/amd64", "digest": "sha256:<A>", "scan": "PASS", "sbom": "PASS"},
    {"platform": "linux/arm64", "digest": "sha256:<B>", "scan": "PASS", "sbom": "PASS"}
  ]
}
~~~

This is **synthetic** input to a policy engine, not a standalone source of truth. Whatever produces the input must prove digests/scans/SBOMs are signed and bound to the exact children. Never let untrusted submitters supply `scan: PASS` JSON and trust it.

### 14.3. Rego v1 Coverage Example (Teaching Policy Logic, Not a Complete Gate)

~~~rego
package platform_guard

import rego.v1

allowed := {p | some p in input.allowedPlatforms}
required := {p | some p in input.requiredPlatforms}
actual := {c.platform | some c in input.runnableChildren}

deny contains msg if {
    some p in actual
    not p in allowed
    msg := sprintf("unapproved platform: %s", [p])
}

deny contains msg if {
    some p in required
    not p in actual
    msg := sprintf("required platform missing: %s", [p])
}

deny contains msg if {
    some c in input.runnableChildren
    c.scan != "PASS"
    msg := sprintf("scan evidence not PASS: %s", [c.platform])
}

deny contains msg if {
    some c in input.runnableChildren
    c.sbom != "PASS"
    msg := sprintf("SBOM evidence not PASS: %s", [c.platform])
}
~~~

This policy **only** demonstrates checking platform sets and pre-computed statuses; it does not verify signatures, subject digests, duplicate descriptors, metadata conflicts, Windows build compatibility, or exception expirations. Syntax may vary across OPA versions; test in a sandbox runner rather than applying straight to production admission. Especially if inputs can be empty or malformed, add schema validation and fail closed.

### 14.4. Example Kubernetes Pod Admission Validation Logic

~~~text
if Pod.spec.os.name == "linux":
    require nodeSelector["kubernetes.io/os"] == "linux"
    require linux security profile + capabilities policy
elif Pod.spec.os.name == "windows":
    require nodeSelector["kubernetes.io/os"] == "windows"
    require architecture/build constraints per approved Windows base
    forbid HostProcess except approved platform agents
    forbid incompatible Linux-specific securityContext fields
else:
    reject unknown/undeclared OS for this namespace

always:
    verify image reference points to approved immutable digest
    require artifact admission result by digest and allowed platform set
    require serviceAccountName/automount, registry allowlist, resources
    check controller templates as well as direct Pod creation
~~~

**Note:** this is pseudo-policy, not runnable CEL/Kyverno/Gatekeeper YAML. Real API admission can trigger both on Deployment creation and when controllers create Pods; design carefully for admission operations, webhook `failurePolicy`, selectors, and cache races. Never assume the scheduler enforces `spec.os.name`.

### 14.5. Check Windows HostProcess Beyond OS Conditionals

A policy saying merely "Windows skips Linux seccomp" is incomplete. Explicitly deny HostProcess by default, require Windows containers to run `ContainerUser` where supported, verify base image approvals/Windows builds, Secret storage ACLs/BitLocker, gMSA restrictions, and node pool taints. On Linux, keep enforcing seccomp/LSM/capabilities, preventing exemptions when a Pod claims Windows while running a Linux image.

### 14.6. Distinguish Declarative Checks from Effective Enforcement

YAML showing `readOnlyRootFilesystem: true` does not prove the app lacks a writable `hostPath`; a Windows Pod showing `runAsUserName: ContainerUser` does not prove ACLs and gMSA permissions are safe. Use runtime evidence, node configs, admission logs, and app behavior to avoid **paper compliance**.

## 15. Verifying the Actual Running Variant Once Pods Launch

### 15.1. When Is `imageID` Useful?

Kubernetes Pod status can record `status.containerStatuses[].imageID`. Depending on CRI/runtime/registry, `imageID` may represent a digest or another reference format; **never assume it is always the child manifest digest**. Correlate against registry sources, node architecture, selected manifests, and runtime image metadata for forensic-grade evidence.

### 15.2. Read-Only Commands After Rollout

~~~sh
# Cluster sandbox: namespace, pod name, and labels are illustrative.
kubectl -n container-security-lab get pods -l app=payments-api \
  -o wide

kubectl -n container-security-lab get pods -l app=payments-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.spec.nodeName}{"\t"}{range .status.containerStatuses[*]}{.name}{"="}{.imageID}{" "}{end}{"\n"}{end}'

kubectl get nodes \
  -L kubernetes.io/os,kubernetes.io/arch,node.kubernetes.io/windows-build
~~~

Never print full Pod envs or Secret mounts. If lacking node-list permissions, obtain approved node metadata evidence from Platform/SRE.

### 15.3. Verification Questions to Cross-Check

1. Onto which node OS/arch/build was the Pod scheduled?
2. Do Pod `spec.os.name` and `nodeSelector` match actual node labels?
3. Is the image reference a mutable tag or an immutable index digest?
4. Given the approved index digest, what is the child digest for that node's platform?
5. Did the runtime actually pull the scanned and signed child digest?
6. Did `SecurityContext`/Pod Security Admission apply OS-appropriate controls?
7. Do runtime user, mounts, and Secret exposure differ across architectures?
8. Do logging/EDR/monitoring provide equal coverage across Linux and Windows nodes?

### 15.4. When Status Shows Only the Index Digest

When `imageID` does not identify the child digest, platform teams may inspect node CRI metadata using approved tools (e.g., `crictl inspecti` or registry digest resolution) under read-only controls. Never grant SSH/root on nodes to every learner just to check a hash. Record `CHILD_DIGEST_UNVERIFIED` with an owner when evidence is absent rather than claiming the runtime variant is verified.

### 15.5. Node Patch Status Is Separate from Image Scanning

On Linux, kernel and container runtime vulnerabilities require node/host patch management; image scanning covers user-space packages/app artifacts. On Windows, base image/host build alignment and patch coverage are critical. Even if both Windows image scanning and Host OS patching PASS, an incompatible Windows LTSC base release still fails at runtime. Track all three: **image security, node security, compatibility**.

## 16. OS-Specific Test Matrices and Release Gates

### 16.1. Do Not Run Unit Tests Solely on the Build Host

Minimum test matrix for an environment with two Linux architectures and one Windows node pool:

| Item | `linux/amd64` | `linux/arm64` | `windows/amd64` |
| --- | --- | --- | --- |
| Build pinned source/base | PASS required | PASS required | PASS if supported |
| Verify index/child mapping | Required | Required | Required |
| Binary/ABI smoke | Native/approved emulator | Native/approved emulator | Windows-compatible runner |
| SBOM package inventory | Linux scanner | Linux scanner ARM coverage | Windows-aware scanner |
| CVE policy | Distro + app | Distro + app | Windows base + app + host patch |
| Signature/provenance | Index + child mapping | Index + child mapping | Index + child mapping |
| Pod security validation | Restricted Linux | Restricted Linux | Windows-safe policy |
| Node OS/arch selector | Linux amd64 | Linux arm64 | Matched Windows build |
| Runtime startup + health | Required | Required | Required |
| Secrets/identity protection | Kubernetes SA controls | Kubernetes SA controls | SA + ACL/BitLocker/gMSA if needed |
| Runtime monitoring | Linux agent | ARM-compatible agent | Windows-compatible agent |
| Rollback | Tested digest | Tested digest | Matched Windows base digest/build |

A `PASS` on an emulated arm64 build does not replace native arm64 smoke tests when apps use CPU-specific code, syscalls, or crypto acceleration. A Windows image built on Windows Server 2022 is neither guaranteed safe nor runnable across every Windows Server version.

### 16.2. Release Decisions Must Separate Four Outcomes

~~~text
PLATFORM COVERAGE:
  all required platform children exist?
  no unapproved runnable variants?

ARTIFACT INTEGRITY:
  correct index and child digests?
  verified signature/provenance/evidence?

SECURITY POLICY:
  per-platform SBOM/scans/OS controls PASS?
  exceptions valid by owner and expiry?

RUNTIME COMPATIBILITY:
  per-platform startup/scheduling/host build tests PASS?
  monitoring/rollback available?
~~~

If any area lacks evidence, mark `UNKNOWN`; never roll it into PASS using results from another area.

### 16.3. Registry Permissions Are Also a Security Gate

To block child substitution:

- Build pipelines hold push rights only to staging repos.
- Separate promotion jobs verify root digest + child map + attestations.
- Production registries enforce tag immutability and audit pushes/deletions.
- Runtime nodes hold pull-only permissions, never CI push credentials.
- Secrets reside in secret managers/short-lived credentials, never baked into image layers.
- Registry scan/policy events have retention and owners.

### 16.4. Golden Image Matrices Do Not Replace App Checks

Approved bases per OS/architecture standardize patching, yet app layers introduce distinct CVEs, native libraries, and runtime behaviors. Never treat `FROM approved-base` as an automatic production pass without scanning final child layers and provenance.

## 17. Troubleshooting: Separating Build, Registry, Scheduling, and Policy Errors

| Symptom | Suspected layer | Safe verification | Remediation |
| --- | --- | --- | --- |
| `no matching manifest for linux/arm64` | Index missing ARM child | `imagetools inspect` root index | Build/publish verified arm64 child; never fake descriptor |
| `exec format error` | Binary/ABI mismatch | Compare config OS/arch, build flags, native smoke | Rebuild with proper `GOARCH`/ABI |
| Windows startup `hcsshim` error | Host/base Windows version mismatch | Windows build label, base image `os.version`, events | Use compatible base/node pool; never HostProcess |
| Windows Pod lands on Linux node | Missing scheduling policy | `kubectl get pods -o wide`, node labels | Set `spec.os.name` and proper `nodeSelector`/taints |
| Restricted policy rejects Windows seccomp | Linux-only fields misapplied | Pod spec + PSS version | OS-aware admission and valid fields |
| Windows Pod denied for HostProcess | Windows privilege policy | Inspect `windowsOptions.hostProcess` | Deny by design; approved agent exemptions only |
| Linux Pod missing `seccompProfile` | Linux hardening | Effective YAML/PSS rejection | Set `RuntimeDefault`; never exempt namespace |
| Scanner "green" yet Windows unscanned | Coverage gap | Scanner output, child digest, supported OS matrix | Fail gate, adopt Windows-aware scanner |
| Tag moved, index digest changed | Registry mutability | Compare approved digest/signatures | Pin/promote immutable digest, investigate |
| amd64 SBOM attached to arm64 | Evidence binding bug | Match subject child digest+arch | Regenerate/re-associate evidence |
| `unknown/unknown` descriptor | Attestation/artifact or tampered descriptor | `mediaType`/`artifactType`/referrers | Classify, verify, never skip blindly |
| Windows pull slow/fails | Large layers, credentials, OS mismatch | Events/registry logs/node resources | Diagnose exact cause, never relax policy |
| Rollout fails only on ARM nodes | Native deps/CPU features | Map Pod node arch, smoke tests | Target-specific fix, digest rollback |
| `ContainerAdministrator` violates baseline | Windows default/user mismatch | `windowsOptions`, image user/ACLs | Switch to `ContainerUser` when feasible |
| Security agent absent on Windows pool | Coverage/DaemonSet mismatch | DaemonSet `nodeSelector`, Windows agent | Deploy approved OS-matching agent |

### 17.1. Safe Investigation Sequence Without Exposing Credentials

~~~text
1. Record workload, deployment revision, image reference, cluster + namespace.
2. Identify index digest in approved registry.
3. Inspect manifests[].platform and child digests (read-only).
4. Determine expected and actual node OS/arch/Windows build.
5. Check effective Pod spec.os.name + selector/affinity/taints.
6. Check image config OS/arch + Windows compatibility.
7. Check SBOM/scan/provenance coverage for that child.
8. Inspect redacted events/status, admission decisions, and runtime logs.
9. Identify exact layer root cause, owner, and rollback plan.
10. Retest on sandbox/canary before promoting/redeploying.
~~~

### 17.2. Never Fix by Bypassing

Never use `--privileged`, `hostPath`, disable seccomp, force `imagePullPolicy: Never`, skip signature/scan gates, or tweak selectors recklessly just to "make it start." That turns a compatibility error into a runtime vulnerability. Instead of disabling checks, capture evidence proving the image/platform/node are compatible and approved.

## 18. Eight Practical Risk Scenarios

### 18.1. Scenario A — "amd64 Scan PASSED" Yet arm64 Lacks Evidence

**Context:** CI builds a Linux amd64/arm64 index and scans only the image pulled on the amd64 runner. **Problem:** ARM variant carries different packages that go uninspected. **Action:** require full child digest coverage and ARM scanner support; block promotion prior to PASS.

### 18.2. Scenario B — Windows Child Added After Release Signing

**Context:** A job updates a tag to append an unscanned `windows/amd64` child post-build. **Problem:** index digest changes; the old release signature no longer matches when verifying exact digests. **Action:** reject unsigned/unapproved indexes, re-run scan/provenance across all runnable children, and re-run promotion gates.

### 18.3. Scenario C — Dockerfile Copies Wrong Builder Binary

**Context:** Buildx emits `linux/arm64` metadata, yet a stage `COPY` copies a binary compiled on amd64. **Symptom:** arm64 Pod hits `exec format error`. **Action:** fix `TARGETARCH`/`TARGETOS` and build outputs, add native arm64 smoke tests, and never configure QEMU on production nodes to mask the bug.

### 18.4. Scenario D — Linux Seccomp Policy Blocks Windows Pods

**Context:** Admission demands `RuntimeDefault` seccomp and `drop ALL` capabilities on all Pods. **Problem:** Windows Pods do not support those fields; ops considers disabling admission for the namespace. **Action:** apply OS-specific policies per PSS version while keeping HostProcess denied, `ContainerUser`/ACLs/BitLocker, and node build matching.

### 18.5. Scenario E — Windows Node Upgrade Breaks Image Startup

**Context:** Nodes move across Windows Server builds while base images were not updated/tested for compatibility. **Problem:** process-isolated Windows containers enforce kernel/build compatibility constraints. **Action:** canary node/image matrices, enforce `node.kubernetes.io/windows-build` per docs, and maintain rollback plans.

### 18.6. Scenario F — One Tag Yet SBOM Points to Wrong Child

**Context:** Security dashboard keys SBOMs by tag `release:2.4` rather than digest. The tag is rebuilt and the arm64 child changes. **Problem:** stale SBOM no longer matches new content. **Action:** bind evidence to index + child digests, re-scan, and invalidate stale caches.

### 18.7. Scenario G — Linux-Only DaemonSet Misses Windows Nodes

**Context:** Cluster adds a Windows pool; the security agent carries a Linux selector, leaving Windows event telemetry blind. **Problem:** monitoring blind spot; even a scanned Windows image can be compromised at runtime undetected. **Action:** deploy an appropriate Windows agent/EDR, audit/event logs, and coverage dashboards; never deploy Linux eBPF images onto Windows.

### 18.8. Scenario H — HostProcess Granted as an App "Fix"

**Context:** A Windows app needs file write access, so a developer requests HostProcess. **Problem:** HostProcess exposes host-level resources with an outsized blast radius. **Action:** inspect ACLs, user identity, writable mounts, and image compatibility; deny HostProcess in app namespaces, restricting break-glass exceptions strictly to genuine platform agents.

### 18.9. Common Thread Across All Eight Scenarios

Every failure maps to **artifact metadata, build correctness, evidence coverage, OS/runtime compatibility, or runtime privilege**. No single `multi-platform=true` or `policy passed` switch substitutes for all five layers.

## 19. Lab A — Reading a Multi-Platform Image Index Without Running Containers

### 19.1. Objective

Accurately read the root index, runnable children list, and descriptor platforms; distinguish index digests from child digests. The lab **reads registry metadata only**, pulling no layers, executing nothing in images, and needing no host privileges. If registry access is unavailable, practice offline using the JSON fixture in Section 2.4.

### 19.2. Prerequisites

- Docker CLI with compatible Buildx plugin, or approved `skopeo`/`crane` tools.
- Demo/public registry or private registry with **pull/read-only** credentials only.
- Instructor-provided artifact in the form `repo@sha256:<INDEX_DIGEST>`.
- Never rely on mutable tags for identity; never paste credentials into terminals or shared logs.

### 19.3. Observation Commands

~~~sh
# Replace placeholder with an authorized sandbox image index digest.
docker buildx imagetools inspect \
  registry.example.test/lab/multiarch-demo@sha256:<INDEX_DIGEST>

docker buildx imagetools inspect --raw \
  registry.example.test/lab/multiarch-demo@sha256:<INDEX_DIGEST>
~~~

In sandboxes with `jq`, filter the **authorized JSON**:

~~~sh
docker buildx imagetools inspect --raw \
  registry.example.test/lab/multiarch-demo@sha256:<INDEX_DIGEST> |
  jq -r '.manifests[]? |
    [.mediaType, (.platform.os // "none"),
     (.platform.architecture // "none"),
     (.platform.variant // ""),
     (.platform["os.version"] // ""),
     .digest] | @tsv'
~~~

Do not assume `jq` is always installed. If the command outputs a single manifest, explain the difference; if attestation-only entries appear, mark them `NON_RUNNABLE_CANDIDATE` to classify by `mediaType`/`artifactType`.

### 19.4. Evidence Form

~~~text
LAB A: OCI IMAGE INDEX
Registry reference (redacted if private):
Observed index digest:
Media type:
Descriptor count:
Runnable child 1: os/arch/variant, os.version, digest:
Runnable child 2: os/arch/variant, os.version, digest:
Additional descriptors: type + purpose / UNKNOWN
Required platform set:
Unapproved or missing platforms:
Content inspection? NO (metadata only)
Secrets exposed? NO
PASS / FAIL / UNKNOWN:
~~~

### 19.5. Questions and Expected Outcomes

1. How many child manifests can a single tag select? — Potentially several, depending on the index.
2. Can you derive a child digest by editing the tail of the root digest? — No, the index must be resolved.
3. Is `unknown/unknown` always a malware image? — No, it may be attestation metadata; classify it first.
4. Will an image lacking `linux/arm64` run on ARM64 production by default? — Never assume so; pulls/starts normally fail without specific compatibility layers.
5. Does inspecting the index prove Windows scanning PASSED? — No.

**PASS:** accurate mapping table, root/child digests clearly separated, metadata-only read, no tokens leaked. If the registry is unreachable, mark remote/runtime items `NOT EXECUTED` and complete the lab using the fixture.

## 20. Lab B — Writing an Offline Platform Allowlist Check Without Registry Access

### 20.1. Objective

Write a static check over a **fixture OCI index** to catch missing Linux ARM or off-policy Windows children. Runs locally/in sandbox with the Python standard library, **touching no Kubernetes clusters** or credentials. This lab **does not replace image scanners, signature verifiers, or runtime tests**.

### 20.2. Create Test Data

Save **only the synthetic JSON** from Section 2.4 as `index.json` in a dedicated lab directory (outside production source trees). It contains three runnable entries: `linux/amd64`, `linux/arm64/v8`, and `windows/amd64`. The lab approval policy permits only `linux/amd64` and `linux/arm64`.

### 20.3. Simple Metadata Verification Script

~~~python
#!/usr/bin/env python3
"""Offline OCI index platform allowlist demo; no network, no image execution."""
import json
import re
import sys
from pathlib import Path

REQUIRED = {("linux", "amd64", ""), ("linux", "arm64", "")}
ALLOWED = set(REQUIRED)
IMAGE_MANIFEST_TYPES = {
    "application/vnd.oci.image.manifest.v1+json",
    "application/vnd.docker.distribution.manifest.v2+json",
}
DIGEST_RE = re.compile(r"sha256:[0-9a-f]{64}")


def platform_tuple(p):
    os_name = str(p.get("os", "")).lower()
    arch = str(p.get("architecture", "")).lower()
    variant = str(p.get("variant", "")).lower()
    if os_name == "linux" and arch == "arm64" and variant == "v8":
        variant = ""  # lab equivalence only; production must assess CPU requirements
    return os_name, arch, variant


def main(path):
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(doc.get("manifests"), list):
        raise ValueError("not an OCI/Docker image index")
    seen = set()
    problems = []
    for item in doc["manifests"]:
        if item.get("mediaType") not in IMAGE_MANIFEST_TYPES:
            problems.append("unclassified descriptor: " + str(item.get("mediaType")))
            continue
        key = platform_tuple(item.get("platform") or {})
        digest = str(item.get("digest", ""))
        if not DIGEST_RE.fullmatch(digest):
            problems.append("bad digest syntax for " + str(key))
        if key in seen:
            problems.append("duplicate platform: " + str(key))
        seen.add(key)
        if key not in ALLOWED:
            problems.append("unapproved platform: " + str(key))

    for missing in sorted(REQUIRED - seen):
        problems.append("required platform missing: " + str(missing))
    if problems:
        for problem in problems:
            print("FAIL:", problem)
        return 1
    print("PASS: expected runnable platforms present; metadata only")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: python3 check_index.py index.json")
    raise SystemExit(main(sys.argv[1]))
~~~

### 20.4. Test Two Cases

~~~sh
# Inside a dedicated lab directory, using non-sensitive fixture index.json.
python3 check_index.py index.json

# Next edit the fixture to remove the Windows child, keeping the two Linux entries;
# re-run the same command and record the differing outcome.
python3 check_index.py index.json
~~~

With the original fixture, it **FAILS** due to off-allowlist `windows/amd64`. With only the two valid Linux children, it **PASSES metadata checks**. The script does not hash image contents (regex digest check only), handle nested indexes/artifacts/foreign layers, or verify signatures. Therefore, PASS output **must not** be reported as "security scan PASS"; external evidence is still required.

### 20.5. Extended Exercises

Without adding scripts to production repos, analyze:

1. If the ARM child is removed, what must the script report? — Missing required platform.
2. What if two entries share `linux/amd64` with different digests? — Duplicate platform.
3. What if a descriptor is attestation-only? — The script fails as unclassified; production resolvers must safely classify `mediaType`/`artifactType` before skipping.
4. What if digest syntax is valid yet child content mismatches? — Requires registry fetch + cryptographic hashing, which this script does not do.
5. What if `windows/amd64` is allowed yet its OS version is insufficient? — Requires separate compatibility policy and runtime tests.

**PASS:** learner accurately explains the script's exact scope without widening allowlists or ignoring unknowns just to turn green.

## 21. Lab C — Safely Inspecting and Testing a Multi-Architecture Linux Build Workflow

### 21.1. Objective

Understand Buildx target platforms and the impact of `BUILDPLATFORM`/`TARGETPLATFORM` during cross-compilation. The lab **never installs binfmt via privileged containers** and **never pushes to shared registries**.

### 21.2. Prerequisites

- Test Go project containing `go.mod`/`go.sum`/`./cmd/app` and the Dockerfile from Section 5.3 updated to pin a trusted builder image.
- Docker Buildx installed on a build-permitted sandbox, with network to an approved dependency mirror if needed.
- Builder supports multi-platform output or native Linux amd64/arm64 nodes; otherwise perform manifest/code review instead of building.
- No real credentials in source/build args, no `--privileged`, no mounting the host Docker socket into images.

### 21.3. Inspect Builder Info

~~~sh
docker buildx version
docker buildx ls
# On an authorized sandbox, bootstrap may start the builder.
docker buildx inspect --bootstrap
~~~

Record Buildx/BuildKit version, builder driver, supported platforms, and toolchain image digest. If ARM emulation is unavailable, **do not install it yourself** using root/privileged in the lab; mark ARM builds `NOT EXECUTED`.

### 21.4. Build Command Without Registry Push

~~~sh
# Outputs an OCI archive inside the LEARNER LAB DIRECTORY, never the module repo.
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --output type=oci,dest=./multiarch-lab.oci.tar \
  .
~~~

Multi-platform OCI exporter support depends on build driver/version; if unsupported, export **one output per platform** or use an approved private sandbox registry. Once built, inspect platforms inside the archive using OCI-aware tools and verify expected digests. `--load` across multiple platforms into the classic Docker image store is unsupported/discouraged.

### 21.5. Native Smoke Tests and ABI Checks

An OCI archive alone does not prove the ARM binary is right. Production CI should run:

- Startup + health checks on a Linux amd64 runner.
- Startup + health checks on a Linux arm64 runner.
- Tests for native dependencies, crypto acceleration, static/dynamic linking, and CPU feature compatibility.
- Checks on actual image config OS/arch, entrypoint, UID, and filesystem permissions.
- Per-child scans/SBOMs afterward, reconciling source/builders against provenance.

**PASS:** learner explains why metadata alone cannot prove binary correctness, without needing a privileged QEMU installer. Without an ARM runner, mark native ARM smoke `UNKNOWN`, never fake PASS.

## 22. Lab D — Reviewing Linux/Windows Kubernetes Manifests Without Creating Pods

### 22.1. Objective

Evaluate alignment across `spec.os.name`, node selectors, Linux `securityContext`, Windows user options, and HostProcess policies. This lab **only reads YAML and performs dry-runs** where authorized; never deploy Windows/HostProcess Pods.

### 22.2. Two Manifests to Compare

Use the Linux Pod from Section 7.2 and Windows Pod from Section 8.4. Build a comparison table:

| Field | Linux | Windows | Conclusion |
| --- | --- | --- | --- |
| `spec.os.name` | `linux` | `windows` | Must match target |
| `kubernetes.io/os` | `linux` | `windows` | Scheduler uses selector |
| `kubernetes.io/arch` | `amd64`/`arm64` per target | `amd64` per approved build | Match index child |
| Windows build label | Not needed | Included when matching build | Node/image compatible |
| `seccompProfile` | `RuntimeDefault` | Omit Linux field | OS-specific |
| `capabilities.drop` | `ALL` | Omit Linux field | OS-specific |
| `readOnlyRootFilesystem` | When feasible | Omit | Unsupported on Windows |
| `windowsOptions.runAsUserName` | Not needed | `ContainerUser` if suitable | Windows-specific |
| `windowsOptions.hostProcess` | Not applicable | Denied by default | Privilege control |
| Registry image digest | Approved index | Approved Windows index/child | Actual child evidence |

### 22.3. Mandatory Questions

1. Why is `spec.os.name=windows` insufficient for the scheduler to pick a Windows node?
2. If a Windows Pod sets `seccompProfile: RuntimeDefault`, what is the right fix?
3. If a Windows node pool has taint `os=windows:NoSchedule`, does a toleration alone force placement onto that OS?
4. If an image carries only a `linux/amd64` child yet the Pod picks an arm64 node, which layer is broken?
5. If Windows HostProcess is denied, should you disable the policy across the whole namespace?
6. Can a learner prove `ContainerUser` is effective solely from YAML text?

**Answers:** (1) scheduler ignores OS field; requires selector/affinity. (2) remove unsupported Linux field, apply Windows controls. (3) no; add matching selector. (4) image index/child/arch mismatch. (5) no; investigate needed access, grant narrow exception only if justified. (6) no; needs image runtime, ACL/permission evidence.

### 22.4. Dry-Run in an Authorized Sandbox

~~~sh
# After replacing placeholders with structurally valid manifests.
# Client dry-run may use API discovery yet creates no Pods.
kubectl apply --dry-run=client -f linux-pod.yaml
kubectl apply --dry-run=client -f windows-pod.yaml
~~~

`--dry-run=client` checks partial parsing/schema yet **proves neither server-side admission, node compatibility, scheduler placement, nor image security**. Even server-side dry-run (if authorized and supported by webhooks) does not prove runtime execution. Without kubeconfig, perform static manifest review; never fabricate lab credentials.

### 22.5. PASS Criteria

Learner accurately flags incompatible fields and Windows-specific controls, runs no HostProcess, expands no cluster privileges, and distinguishes dry-run PASS from runtime PASS.

## 23. Lab E — Tabletop: Multi-Arch Release with Policy Gaps

### 23.1. Simulated Scenario

A release targeting three node pools carries this dossier:

~~~text
Release: ledger-api 3.1.0
Approved platforms:
  linux/amd64
  linux/arm64
  windows/amd64 on approved Windows Server build

Registry tag: registry.example.test/ledger/api:3.1.0
Index digest: sha256:<INDEX_1>

Child A: linux/amd64 sha256:<A>
  signature PASS; SBOM PASS; vulnerability scan PASS; smoke PASS
Child B: linux/arm64 sha256:<B>
  signature PASS; SBOM MISSING; scan NOT RUN; smoke PASS
Child C: windows/amd64 sha256:<C>
  signature PASS; SBOM PASS; Windows base scan UNKNOWN
  Windows host build compatibility NOT TESTED

CI summary: GREEN — because amd64 scanner had no critical findings
Registry tag updated later to index sha256:<INDEX_2>
~~~

All identifiers and outcomes are **completely synthetic**.

### 23.2. Role Assignments

**Build engineer:** determine why index/child mapping changed, inspect build targets and provenance. **Security engineer:** pinpoint variants missing scans/SBOMs, enforce fail-closed policy. **Platform engineer:** verify node OS/arch/build, image selection, scheduler constraints. **SRE:** make release/rollback calls protecting SLOs. **Registry owner:** investigate tag mutation and push permissions.

### 23.3. Ten Questions to Answer

1. Why must CI GREEN still block the release?
2. Can Child A PASS compensate for B missing SBOM/scan?
3. Does Child C signature PASS prove the Windows base is CVE-free?
4. If the tag now points to `INDEX_2`, can check results from `INDEX_1` still be used?
5. Should SBOM/scan/provenance bind to the index or child digest?
6. At which step must Windows host build labels and patch status be checked?
7. If an `unknown/unknown` descriptor is an attestation, should everything fail?
8. If `unknown/unknown` is a misdeclared runnable image, may it be skipped?
9. If only Linux workloads are currently in production, may an unapproved Windows child sit inside the index?
10. Which pieces of evidence are missing before rollout can open?

### 23.4. Target Conclusion

**FAIL** release per policy: ARM64 lacks SBOM/scan, Windows scan is unverified/compatibility untested, and the tag moved to a new index. Pin `INDEX_2` or revert to a signed approved index; re-inventory children; verify per-child SBOM/scan/provenance; verify OS/arch/build runtimes; promote immutable digests with canary; audit tag mutation/push permissions. Never fabricate Windows scanner output or hide the ARM variant from dashboards just to turn green.

### 23.5. Decision Form

~~~text
INCIDENT / RELEASE GATE EXERCISE
Case ID:
Recorded UTC time:
Registry/tag and approved index digest:
Observed index digest:
Expected platform tuples:
Observed runnable child digests:
Child A SBOM / scan / provenance / runtime test:
Child B SBOM / scan / provenance / runtime test:
Child C SBOM / scan / provenance / runtime test:
Extra/unknown descriptors classification:
Windows host-image build compatibility:
Index promotion/signing status:
Evidence links (no credentials):

Decision: PASS / FAIL / UNKNOWN
Blocked platforms:
Owner/approver:
Remediation:
Rollback target index digest:
Retest:
~~~

### 23.6. Rubric

| Criterion | Points |
| --- | ---: |
| Identifies missing child evidence and rejects false CI GREEN | 3 |
| Distinguishes index digest/tag from child digests | 2 |
| Properly handles Windows build/OS policy | 2 |
| Identifies registry mutation + signature validity | 2 |
| Provides release decision and rollback evidence | 1 |
| **Total** | **10** |

### 23.7. Common Safety Principles for All Five Labs

No lab requires creating credentials, exploiting containers, installing privileged QEMU on hosts, enabling Windows HostProcess, modifying production admission, scanning customer data, or pushing images to public registries. If tools/privileges are lacking, mark `NOT EXECUTED`/`UNKNOWN`, complete the offline/manifest review parts, and state evidence limits.

## 24. Runbook: Investigating Policy-Violating Multi-Platform Releases or Runtime Mismatches

### 24.1. When to Trigger

- Registry tag/digest altered outside an approved promotion pipeline.
- Admission detects an off-allowlist platform or missing child attestation.
- Pipeline scanner reports unsupported OS yet still emits PASS.
- Windows image fails to start after node patching/upgrading.
- Pod hits `exec format error` on ARM/amd64, or `no matching manifest`.
- Security monitoring on one OS/arch node pool lacks an agent.
- Running child digest differs from the scanned/signed child; asset inventory cannot explain it.
- A new Windows HostProcess Pod appears outside break-glass policy.

### 24.2. Step 1 — Scope and Preserve Evidence

Record UTC timestamp, registry/repository/tag, **index digest**, child digests/platforms, build source/revision, builder identity, SBOM/scan/provenance IDs, and node pools. Store evidence in an access-controlled location; never dump registry passwords, kubeconfigs, ServiceAccount tokens, or Secrets. If tag tampering is suspected, preserve registry audit logs and identify jobs/actors holding push rights.

### 24.3. Step 2 — Classify the Incident

| Type | Example | Lead team |
| --- | --- | --- |
| Integrity | Index tag moved; different digest signed | Registry/Supply chain/Security |
| Coverage | Arm64/Windows child lacks SBOM/scan | Build/Security |
| Compatibility | Windows base version differs from node build | Windows platform/SRE |
| Scheduling | Windows Pod lacks selector, lands on wrong OS | Kubernetes platform/SRE |
| Runtime security | Linux seccomp missing; off-policy Windows HostProcess | Runtime security |
| Node patch | Host kernel/Windows patch missing or inconsistent | Node operations |
| Telemetry | Agent runs only on Linux, skipping Windows | Detection/Observability |

### 24.4. Step 3 — Controlled Containment

- **Halt promotion** of unverified digests and hold immutable approved digests.
- Pause rollout/isolate workload from incompatible node pools with owner approval; never drain the whole cluster recklessly.
- Block images carrying unapproved platform children via approved admission/release policy.
- Never delete registry evidence, image layers, or logs before incident preservation.
- For off-policy Windows HostProcess, coordinate with IR/platform to isolate and assess host impact; never run `kubectl exec` from learner accounts.
- If a tag was altered without authorization, lock affected credentials/push scopes and audit peer images per incident policy.

### 24.5. Step 4 — Investigate Live Execution

1. Map Pod → node OS/arch/Windows build → image reference.
2. Map image reference → root index digest → selected child digest.
3. Compare child digest against SBOM/scan/signer/provenance.
4. Determine when the image or node changed and who approved it.
5. Inspect seccomp/LSM/capabilities on Linux, and Windows user/ACLs/HostProcess on Windows.
6. Audit API access, registry events, and application activity across the incident window.
7. Classify impact: availability, data confidentiality/integrity, compliance, and exploitability.

### 24.6. Step 5 — Recover and Verify

- Rebuild or republish **exact** platform children from approved sources/bases/toolchains.
- Generate complete SBOMs/scans for every runnable child and obtain exception reviews if genuinely needed.
- Re-verify index/signatures/provenance and promotion digest.
- Verify node selectors/taints/Windows builds, canary **per OS/arch**, and test application SLOs.
- Verify Linux/Windows security policies and monitoring agent coverage.
- Document rollback digest and recovery criteria; never roll back to a mutable tag.
- Re-open gates only once all mandatory evidence PASSES; any UNKNOWN carries an owner/expiry and is never silently treated as passing.

### 24.7. Incident Closure Criteria

Close the incident once the root cause across index/build/policy/runtime/node is confirmed; affected variants and child digests are inventoried; invalid releases are blocked; registry rights and supply-chain evidence are preserved; remediation/canary/rollback PASS; monitoring gaps are closed; and owners/corrective actions are confirmed. Without Windows runners or supporting scanners, record the **coverage gap and a do-not-release decision** instead of declaring Windows safe.

## 25. Common Misconceptions About Multi-Platform Images

| Misconception | What to understand |
| --- | --- |
| "One tag points to the exact same image on every node." | Tags can point to an OCI index containing multiple child manifests. |
| "An image index is a single binary running on every CPU." | An index is a catalog; runtimes select the matching image. |
| "Index digest and child digest are identical." | They hash different objects. |
| "Pinning an index digest makes every node run identical byte layers." | Each platform node may select different child layers. |
| "Pinning an amd64 child fits multi-architecture Deployments." | An amd64 child can fail on arm64 unless scheduling is constrained. |
| "`buildx --platform` automatically compiles binaries for the right arch." | Dockerfiles/toolchains must apply the right target vars/ABI. |
| "QEMU is always present on production hosts." | Emulation requires runtime/binfmt support; never assumed present. |
| "A builder supporting arm64 means ARM was natively tested." | Build success differs from native runtime validation. |
| "Image metadata `arm64` guarantees an ARM64 binary." | Copying from the wrong stage can mismatch the descriptor. |
| "Linux images run natively on Windows container nodes." | Kernels/runtimes differ; Docker Desktop VMs do not replace node compatibility. |
| "`windows/amd64` runs images from any Windows Server build." | Windows base/host kernel compatibility must match. |
| "HostProcess fixes failing Windows image startups." | HostProcess elevates host privileges; it is not a compatibility fix. |
| "Windows privileged equals Linux privileged." | Windows uses HostProcess for certain host tasks; semantics differ. |
| "Windows needs `RuntimeDefault` seccomp to pass Restricted." | Linux seccomp fields do not apply to Windows; PSS branches by version. |
| "Any Pod with `spec.os.name` gets scheduled to the right OS." | Scheduler ignores that field for node selection; selectors/affinity are required. |
| "Toleration `os=windows` forces Pods onto Windows." | Tolerations are not selectors. |
| "Windows `ContainerUser` maps to Linux UID 65532." | Windows users/ACLs differ from POSIX UID/GIDs. |
| "Nano Server and Server Core share the same default user." | Per docs, Nano Server usually defaults to `ContainerUser`; Server Core to `ContainerAdministrator`. |
| "Secrets on Windows nodes always stay in `tmpfs` like Linux." | Windows carries cleartext-at-rest risk; ACLs/disk encryption are needed. |
| "gMSA is a Kubernetes ServiceAccount." | gMSA is a domain identity distinct from K8s API SAs. |
| "Registry inspect proves an image has no CVEs." | Inspect shows metadata only; scanning and evidence are needed. |
| "Scanning an index definitely scans every child." | Scanners may pick only the default/local architecture. |
| "If a scanner lacks Windows support, zero CVEs means PASS." | Unsupported is UNKNOWN/FAIL per gate, not PASS. |
| "One tag-keyed SBOM covers every platform." | Package inventories differ; bind per child digest/platform. |
| "An SBOM proves vulnerabilities were remediated." | SBOMs are inventories; scanning/triage/remediation are separate. |
| "A scanner applies the same CVE mapping to Debian and Windows." | OSes/packages/advisory feeds differ. |
| "Image scans include Linux/Windows host patches." | User-space container scans do not replace node OS patch management. |
| "Signing the index proves every child is CVE-free." | Signatures verify artifact integrity/identity, not scan coverage. |
| "Signing the amd64 child equals signing the whole index." | Distinguish signature subjects and scope. |
| "An index needs no re-evaluation when a new child is added." | The root digest changes and platform allowlist policy must be re-checked. |
| "An `unknown/unknown` descriptor is definitely runnable." | May be an attestation-only artifact; classify first. |
| "Every `unknown/unknown` can be skipped." | Unclassified runnable/descriptors can be abused to bypass policy. |
| "`buildx --sbom` automatically produces evidence in every registry." | Exporter/registry/tool version and attestation presence must be verified. |
| "Matching tags in staging and production mean matching digests." | Mutable tags and registry conversions can change digests. |
| "Admission CEL can always query registries for platforms." | Object-only admission usually requires an image policy service/catalog. |
| "Linux PSS Restricted means Windows is already hardened." | Needs Windows-specific user/ACL/HostProcess/patch checks. |
| "One cluster-wide seccomp policy is best." | Policies must branch by OS while failing closed on OS mismatches. |
| "`No matching manifest` is an RBAC error." | Normally a platform/image index mismatch, not Kubernetes API rights. |
| "`exec format error` should be fixed with `privileged`." | Wrong architecture/ABI/build artifact, not a privilege issue. |
| "Post-rollout, looking at the image tag tells which child runs." | Correlate index/child digests with node OS/arch/runtime. |
| "Pod `imageID` is always the exact child digest." | Runtime/CRI formats vary; verify explicitly. |
| "On Windows image mismatch, switch scheduler to Linux nodes." | Windows images cannot run on Linux nodes; fix base/node compatibility. |
| "One Linux DaemonSet protects Windows nodes too." | Mixed-OS clusters need OS-specific telemetry/security agents. |
| "If production is Linux amd64 only, adding a Windows child casually is harmless." | Unapproved extra runnable platforms require release-policy decisions. |
| "A CVE absent on ARM means ARM is definitely safe." | Confirm scanner ARM support and full coverage first. |
| "UNKNOWN is PASS because no errors appeared." | Missing evidence is UNKNOWN; gates block by default. |
| "Manifest dry-run proves a Pod will run." | Dry-run checks neither image selection nor runtime/kernel/Windows build. |
| "A signed image removes the need for node/runtime auditing." | Supply-chain integrity complements, never replaces, runtime monitoring/patching. |

## 26. Forty-Five Review Questions and Suggested Answers

**1. What is a multi-platform image?**  
An image reference describing multiple child manifests across different OS/CPU architectures, typically via an OCI image index or Docker manifest list.

**2. How do an OCI index and a child image manifest differ?**  
An index holds descriptors pointing to image manifests; a child manifest holds references to config and layers for one variant.

**3. Are tags immutable?**  
Normally no; registry tags can move. Digest pinning identifies a content object by hash; trust/promotion still require verification.

**4. Why does an index digest differ from child digests?**  
The index and each child manifest are distinct byte objects; each object's hash is independent.

**5. When an arm64 node pulls a multi-platform index, what happens?**  
The runtime/registry client searches for a child matching `linux/arm64` and constraints; if absent, pull/start can fail.

**6. Can one image index contain both Windows and Linux children?**  
Yes at the manifest index level; deployability depends on registry/runtime and node OS compatibility.

**7. Which OCI `platform` fields matter most?**  
`os`, `architecture`, and optional `variant`, `os.version`, `os.features`.

**8. Where is `os.version` most valuable?**  
On platforms requiring OS version matching, especially Windows base images against host kernels/builds.

**9. What does `variant` indicate?**  
CPU/ISA variants such as `arm/v7` or `arm64/v8`, which can affect compatibility.

**10. Can the same tag carry different CVEs across platforms?**  
Yes, because base layers, packages, native libs, and OS advisories differ.

**11. Which build strategies does Buildx support?**  
Native multi-node builders, cross-compilation, and emulation (QEMU) when supported by the environment.

**12. Why avoid installing QEMU via privileged mode on production hosts?**  
It modifies host-level binfmt state and expands attack surface; use isolated approved builders.

**13. How does `BUILDPLATFORM` differ from `TARGETPLATFORM`?**  
`BUILDPLATFORM` is the builder runtime; `TARGETPLATFORM` is the target output image platform.

**14. What are `TARGETOS` and `TARGETARCH` used for?**  
Passing target OS/architecture to compilers/toolchains, e.g., Go cross-compilation.

**15. Why can image metadata show the right arch while the binary is wrong?**  
The Dockerfile may `COPY` a build-host-arch binary or apply wrong build flags/native dependencies.

**16. Which command inspects a remote index without running images?**  
`docker buildx imagetools inspect repo@sha256:<INDEX_DIGEST>` or an equivalent read-only OCI/registry tool.

**17. Is local `docker image inspect` sufficient to verify all platforms?**  
No; the local store may hold only a single pulled child. Use registry index inspection.

**18. What should you do upon seeing `unknown/unknown`?**  
Check `mediaType`/`artifactType` to separate attestations from runnable children; unknowns are never bypassed automatically.

**19. Why can scanning an index miss variants?**  
The scanner might pick only the local platform or lack support for Windows/ARM variants.

**20. What should an SBOM bind to?**  
At minimum the child manifest digest/platform and release index mapping; never just a mutable tag.

**21. Which scanner should inspect a Windows child?**  
A scanner confirmed to support Windows packages/base images/advisory semantics; never assume a Linux-only scanner suffices.

**22. Does container image scanning replace kernel/node patching?**  
No. Host kernel/Windows node/runtime patching is a separate layer.

**23. What does signing an index prove?**  
A trusted signer/identity signed the index digest per policy; it does not prove every child passed scanning.

**24. Does signing the amd64 child prove the whole index is approved?**  
No. Verify index/root signatures plus scope and evidence for every child.

**25. Can an unscanned child PASS because the other children are clean?**  
No. Mark UNKNOWN/FAIL and block at the gate.

**26. What is the goal of a platform allowlist?**  
Permitting runnable children strictly from approved OS/architecture/variant/build combinations.

**27. Why must you check for extra platforms too?**  
Extra entries represent unreviewed attack surface/release scope that other nodes might select.

**28. Does `spec.os.name` force the scheduler onto matching nodes?**  
No. The Kubernetes scheduler does not use this field as a node selector.

**29. How do you place a Windows Pod onto a Windows node?**  
`nodeSelector`/node affinity matching `kubernetes.io/os=windows` and Windows build, plus tolerations if nodes are tainted.

**30. What does a toleration do?**  
Permits a Pod to tolerate a matching node taint; it does not guarantee OS placement without selectors.

**31. Which Windows node build label is useful?**  
`node.kubernetes.io/windows-build`, cross-checked against base image/host compatibility.

**32. Why do Kubernetes Windows Pods lack seccomp/SELinux?**  
Those are Linux-specific kernel security mechanisms; Windows uses a different model.

**33. Which field selects the Windows container user?**  
`securityContext.windowsOptions.runAsUserName`, e.g., `ContainerUser` when supported by the app.

**34. How do `ContainerAdministrator` and `ContainerUser` differ?**  
`ContainerAdministrator` holds broader privileges; `ContainerUser` is preferable for apps not needing admin. Nano/Server Core defaults differ.

**35. Should Windows HostProcess be used for ordinary apps?**  
No. It carries elevated host access; reserve for approved and isolated platform agents.

**36. How are Secret data protected on Windows nodes?**  
File ACLs, disk encryption like BitLocker, node access controls, and Secret lifecycle management.

**37. Is gMSA a Kubernetes API ServiceAccount?**  
No. gMSA is a Windows/Active Directory identity separate from Pod SAs/RBAC.

**38. How do newer PSS versions treat seccomp on Windows?**  
Since v1.25, certain Linux-only Restricted checks apply when `spec.os.name != windows`; verify cluster version and admission policy.

**39. Why is checking the OS field alone insufficient in policy?**  
Must confirm alignment with node selectors and image child OS to prevent mismatches/bypasses.

**40. Which runtime evidence must be saved after rollout?**  
Pod, node OS/arch/build, `imageID`/CRI mapping, selected child digest if verifiable, security context, and test results.

**41. Is `imageID` in Pod status always the exact child manifest digest?**  
Not guaranteed; formats vary by runtime/CRI and require correlation with registry/CRI inspection.

**42. What does `exec format error` suggest?**  
Binary architecture/ABI mismatches the runtime, potentially from building/copying for the wrong target.

**43. Why can a Windows image fail to start after a node upgrade?**  
Likely Windows base OS/kernel build incompatibility; consult the host/image compatibility matrix.

**44. When must you record `UNKNOWN`?**  
When the scanner lacks platform support, SBOM/tests are missing, child digest is unverified, node evidence is lacking, or the registry is unreachable.

**45. What defines safe multi-platform release criteria?**  
Every required platform has a valid child, zero off-allowlist variants, passing index/child integrity and supply-chain evidence, verified OS-specific security policies and runtime compatibility, and tested rollback ready.

## 27. Production Checklist: Artifacts, OS Policies, Runtime, and Evidence

### 27.1. Scope, Inventory, and Ownership

- [ ] Workload/service, owner, release/source revision, CI pipeline, and registry confirmed.
- [ ] Real node pool inventory documents `kubernetes.io/os`, `kubernetes.io/arch`, and Windows builds if present.
- [ ] Required/allowed OS/architecture/variant/build set recorded with policy version.
- [ ] Each supported platform has an owner, runtime support window, and rollback strategy.
- [ ] Platforms outside the allowed list are rejected, never skipped merely because no node exists today.
- [ ] Optional platforms document explicit release policy: publish or not, approver, and expiry.
- [ ] Image references use approved registries/namespaces and immutable digests in production.
- [ ] CI/registry credentials follow least privilege, separating push/promotion/pull.
- [ ] Build jobs embed no long-lived secrets in Dockerfiles/layers/logs/artifacts.
- [ ] Windows build compatibility governed as a policy dimension, not merely a tag label.

### 27.2. OCI Index/Manifest Completeness

- [ ] Root index digest recorded and reconciled against registry after promotion.
- [ ] Image index `mediaType` recognized; never confused with single manifest.
- [ ] All runnable child descriptors listed with digests and platform fields.
- [ ] `os`/`architecture`/`variant`/`os.version`/`os.features` checked where applicable.
- [ ] No duplicate/ambiguous runnable descriptors with unapproved selection behavior.
- [ ] Child manifest digests and image config OS/arch align with index descriptors.
- [ ] Unknown/nested/attestation-only descriptors classified by `mediaType`/`artifactType`, never blindly skipped.
- [ ] No extra runnable platforms outside allowlist.
- [ ] Every required platform has an approved child in the index.
- [ ] Alerts trigger when root index/child digests change on a tag.
- [ ] Registry copy/promotion preserves referrers/attestations without unapproved digest changes.
- [ ] Root index digest and every child digest resolvable from production registry via read-only tools.

### 27.3. Build/Test Matrix

- [ ] Source revision, Dockerfile, build args, and builder identity recorded per platform.
- [ ] Base image digests/toolchain versions pinned and approved per OS/build.
- [ ] Buildx native/cross/emulation mode documented; emulated builds never treated as native validation.
- [ ] `BUILDPLATFORM`/`TARGETPLATFORM`/`TARGETOS`/`TARGETARCH` used accurately, copying no wrong-target binaries.
- [ ] Native modules/CGO/runtime libraries compatible with target ABI.
- [ ] ARM variants/CPU baselines do not demand instructions unsupported by nodes.
- [ ] Linux amd64 smoke tests/health checks have evidence.
- [ ] Linux arm64 smoke tests/health checks have evidence if required.
- [ ] Windows process-isolated startup tested on matching host/build nodes if required.
- [ ] No privileged QEMU/binary emulation installers on production/shared nodes outside policy.
- [ ] Windows image pipelines use approved builders/runners and release compatibility matrices.
- [ ] Test failures reported per platform; never aggregate a green status skipping a variant.

### 27.4. SBOM, CVE, Provenance, and Integrity

- [ ] Root image index signature verified against issuer/signer/trust policy.
- [ ] Child digest provenance or root attestation provides verifiable per-child mapping.
- [ ] Signed attestation subject digests match exact artifacts, never bound to mutable tags.
- [ ] SBOM exists for every required runnable child in an approved format with vetted package discovery.
- [ ] Scanner logs supported OS/arch, version, advisory DB timestamp, and package coverage.
- [ ] Windows variants scanned by tooling supporting Windows base/OS advisories.
- [ ] Linux distro advisory mapping matches exact distro and architecture.
- [ ] CVE severities/EPSS/exploitability evaluated per platform/risk, never reusing another child's findings.
- [ ] Missing SBOMs, unsupported scanners, or scan timeouts never accepted as PASS.
- [ ] VEX/exceptions cite subject digest, justification, owner, expiry, and review/compensating controls.
- [ ] Base images patched and images rebuilt on CVE fixes rather than patching hosts alone.
- [ ] Host Linux kernel/Windows Server patches tracked independently from container image scans.

### 27.5. Kubernetes OS Policies and Node Hardening

- [ ] Pods and workload templates set `spec.os.name` matching target OS.
- [ ] `nodeSelector`/affinity matches OS/arch; OS field never relied upon for scheduling.
- [ ] Windows node build labels and base image versions reconciled against compatibility docs.
- [ ] Taints/tolerations tightly scoped without unjustified catch-all tolerations.
- [ ] Linux Pods satisfy seccomp, capabilities, non-root, LSM, and rootfs/mount policies per node version.
- [ ] Windows Pods exclude unsupported Linux-only `securityContext` fields.
- [ ] Windows apps prefer `ContainerUser`/minimal ACLs where supported.
- [ ] HostProcess forbidden in app namespaces; exemptions audited and narrowed.
- [ ] Windows Secrets at rest on nodes protected by NTFS ACLs and disk encryption per policy.
- [ ] gMSA/`credentialSpec` granted only to workloads needing it with AD permission review.
- [ ] Windows CNI/CSI/NetworkPolicy/monitoring support verified per node version/runtime.
- [ ] Pod Security Admission enforce/audit/warn/version and exemptions verified, never assuming Linux PSS applies to Windows.
- [ ] Admission enforces consistency across Pod OS, node selectors, and approved image platform metadata.
- [ ] Admission covers workload templates as well as direct Pod creation, failing closed on unknowns.
- [ ] RBAC/ServiceAccount/secrets management applied consistently across OSes.

### 27.6. Runtime Verification and Rollout

- [ ] Pods actually run on expected node OS/arch/build, not merely in desired templates.
- [ ] `imageID`/CRI mappings correlated with selected child digests or explicitly marked unverified.
- [ ] Runtime health/smoke/liveness/functional tests PASS independently per platform.
- [ ] Zero `no matching manifest`/`exec format error`/Windows `hcsshim` errors in canary.
- [ ] Windows/Linux security profiles/users verified by effective runtime evidence, not YAML alone.
- [ ] Monitoring/logging/EDR agents cover all allowed OS/architecture nodes.
- [ ] Registry, kubelet, image pull, and admission errors tracked and classified by layer.
- [ ] Release notes explicitly state platform support and minimum compatible Windows build.
- [ ] Rollback target is an immutable index digest or matched OS-specific child/node pool.
- [ ] Canary and rollback rehearsed across representative node pools without disrupting production for labs.

### 27.7. Evidence, Governance, and Re-Verification

- [ ] Every PASS/FAIL/UNKNOWN decision cites evidence ID, timestamp, owner, and policy version.
- [ ] No fabricated evidence or scan reports attached to wrong digests.
- [ ] Exceptions specify platform scope, mitigations, approver, and expiration.
- [ ] CI validates root index/child set at publish and after registry promotion.
- [ ] Review triggers include adding architectures/node pools, Windows node upgrades, base image rebuilds, scanner upgrades, signing key changes, and Kubernetes upgrades.
- [ ] Auditing enabled for registry tag/manifest edits and push/delete rights.
- [ ] Security reports distinguish image scans, host OS patches, and runtime compatibility.
- [ ] No public registry credentials, sensitive internal SBOMs, tokens, or customer info in evidence.
- [ ] Rollback/containment runbooks have owners and test history.

### 27.8. Multi-Platform Image Security Review Form Template

~~~text
MULTI-PLATFORM IMAGE SECURITY REVIEW
Review ID / UTC timestamp:
Environment / cluster / owner:
Workload / namespace / application revision:
Registry repository:
Tag (informational, mutable):
Root index digest (immutable):
Index mediaType / signature status / trust identity:
OCI artifact/referrer classification:

POLICY
  Policy name/version:
  Required platform set:
  Allowed platform set:
  Allowed Windows Server releases/build labels:
  Restricted/PSS version and exceptions:

CHILD MATRIX (one row for EVERY runnable child)
  OS / architecture / variant:
  Windows os.version / features if relevant:
  Child manifest digest:
  Image config OS/arch consistency:
  Base image digest and patch:
  Build recipe/revision/builder:
  Provenance subject and verification:
  SBOM ID, schema, digest binding:
  Scanner name/version/DB timestamp:
  Vulnerability policy outcome:
  Runtime smoke test runner + result:
  Node OS/arch/Windows build compatibility:
  OS-specific security controls:
  PASS / FAIL / UNKNOWN:

DEPLOYMENT
  Pod spec.os.name:
  Pod nodeSelector/affinity/taints:
  Actual scheduled node OS/arch/build:
  imageID / selected child verification method:
  ServiceAccount/Secret policy:
  Runtime monitor/EDR coverage:
  Canaries and SLO:

CONTROL / EVIDENCE
  Index and child digest consistency:
  Registry promotion/re-sign/referrer validation:
  Unexpected runnable platform descriptors:
  Admission policy decision:
  Vulnerability/security exceptions and expiry:
  Evidence link/reference (no raw credentials):
  Reviewer / owner / approver:

DECISION: PASS / FAIL / UNKNOWN
Missing evidence and owner:
Remediation/rollback:
Next review trigger:
~~~

Never store tokens or registry passwords on the form. For fields lacking verification permissions or scanner support, record `UNKNOWN` with an owner/due date; never mark PASS solely from a "green" pipeline status lacking coverage.

### 27.9. Consistent Application of PASS/FAIL/UNKNOWN

- **PASS:** every required child has valid evidence, zero unapproved runnable entries, index/promotion integrity and OS-specific Kubernetes/runtime compatibility verified, and rollback/monitoring ready.
- **FAIL:** unapproved platform, scan/policy violation, invalid signature, digest mismatch, unauthorized HostProcess, or confirmed incompatibility.
- **UNKNOWN:** lacking scanner/support, unverified running child digest, missing Windows build evidence, unreachable registry, or untested native runtime. Under strict policy, UNKNOWN blocks release until an exception is approved.

## 28. Official References and Version Verification

The following links are **official reference sources** suitable for verifying OS/platform rules that evolve over time. For production, consult the page matching your real cluster/compiler/scanner versions and save version evidence, rather than assuming all Kubernetes clusters share identical OS feature support.

| Source | What to cross-check |
| --- | --- |
| [OCI Image Index Specification](https://github.com/opencontainers/image-spec/blob/main/image-index.md) | Index `mediaType`, descriptors, `platform.os`/`architecture`/`variant`/`os.version`/`os.features`, nested indexes |
| [OCI Image Configuration](https://github.com/opencontainers/image-spec/blob/main/config.md) | Image config OS/architecture, entrypoint, user, and runtime defaults |
| [Docker Multi-platform Builds](https://docs.docker.com/build/building/multi-platform/) | Buildx targets, emulation, native multi-node builders, cross-compilation |
| [Docker buildx build CLI](https://docs.docker.com/reference/cli/docker/buildx/build/) | Build `--platform`, `--push`, `--load`, output/attestation flags, and builder limits |
| [Docker buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/) | Inspect index/child digests, raw manifest JSON, and per-platform metadata |
| [Docker SBOM Attestations](https://docs.docker.com/build/metadata/attestations/sbom/) | BuildKit SBOM generation, per-platform inspect templates, and limitations |
| [Kubernetes Windows Containers](https://kubernetes.io/docs/concepts/windows/intro/) | Supported Windows runtimes, `spec.os.name`, and Windows-specific API limits |
| [Kubernetes Windows User Guide](https://kubernetes.io/docs/concepts/windows/user-guide/) | Node selectors, `node.kubernetes.io/windows-build`, taints, and OS scheduling |
| [Kubernetes Security for Windows Nodes](https://kubernetes.io/docs/concepts/security/windows-security/) | `ContainerUser`/Administrator, Secret data ACLs/BitLocker, HostProcess, and Windows protections |
| [Kubernetes Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) | Baseline/Restricted, Linux-only checks, and OS field version behavior |
| [Kubernetes Linux Kernel Security Constraints](https://kubernetes.io/docs/concepts/security/linux-kernel-security-constraints/) | Seccomp/LSM/capabilities and Linux node assumptions |
| [Kubernetes HostProcess Pods](https://kubernetes.io/docs/tasks/configure-pod-container/create-hostprocess-pod/) | HostProcess preconditions, host-level trust boundary, and use cases |
| [Microsoft Windows Container Version Compatibility](https://learn.microsoft.com/en-us/virtualization/windowscontainers/deploy-containers/version-compatibility) | Host/image build matching, LTSC versions, Windows isolation modes, and patch compatibility |

### 28.1. What to Version-Pin Before Concluding

- OCI image spec version, client/runtime `mediaType` support, and registry artifact/referrer capabilities.
- Docker Buildx/BuildKit version, build driver, image store/exporter, and toolchain.
- Compiler architecture flags, CPU feature baselines, and native dependencies.
- Kubernetes API/kubelet version, Windows support matrix, and Pod `spec.os.name` behavior.
- Windows Server LTSC/base version/build, node patch level, process isolation compatibility.
- Pod Security Standards version and namespace enforce/audit/warn policies.
- CNI/CSI/CRI security and OS-specific image-selection support.
- SBOM/scanner/signature/attestation tool versions and CVE database timestamp.
- Cloud/on-prem node pool architecture mix and platform-specific security agent availability.

### 28.2. Why You Should Not Copy Windows Manifests Verbatim from the Internet

Windows build labels, container base images, CNI, HostProcess, `securityContext` compatibility, and Windows Server support differ by cluster. Sample manifests in this lesson teach structure only; real deployments need **approved Windows base digests**, runtime support, and explicit owners. A Docker `--isolation=hyperv` command on a standalone Windows host does not mean Kubernetes Windows nodes support Hyper-V-isolated Pods; prioritize Kubernetes docs for cluster environments.

## 29. Conclusion: Multi-Platform Must Come with Multi-Platform Evidence

An OCI image index lets you publish one reference across multiple OS/CPU platforms, yet **does not turn them into the same filesystem or the same attack surface**. The root index digest represents a catalog of descriptors; each runnable child manifest carries its own digest, config, layers, SBOM, CVE findings, build provenance, and runtime requirements. Therefore, verify **both completeness and exclusivity of the platform set**: no missing children for supported node pools, and no extra unapproved runnable children.

On Linux, enforce least-privilege users, capabilities, seccomp, LSMs, and kernel/node hardening. On Windows, verify base image–host build compatibility, `ContainerUser`/ACLs, Windows Secrets at rest/BitLocker, gMSA where needed, and deny HostProcess by default. `spec.os.name` declares the Pod's OS and participates in policy/validation, while **the scheduler still needs matching `nodeSelector`/affinity/taints/tolerations** by OS/arch/build. Security policies must branch by OS without turning a Windows exemption into a Linux bypass.

In CI/CD, building `linux/amd64` cleanly does not prove `linux/arm64` was tested; a "green" scanner does not prove Windows child coverage; signing the index does not replace per-child SBOM/CVE/provenance. Pin immutable root digests, verify every child digest/evidence item, test on matching runners/nodes, and record `PASS`/`FAIL`/`UNKNOWN` honestly. Post-rollout, correlate actual nodes with child image/runtime security and maintain digest-based rollbacks.

The objective of **DEVSECOPS_CONTAINER_SECURITY** is to make multi-platform images **auditable and safely deployable on their exact target operating systems**, rather than letting one tag or one scan mask differences across kernels, architectures, base images, and runtime environments.
