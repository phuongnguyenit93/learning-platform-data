# Inventorying Operating System Packages and Application Libraries

> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Chapter:** Component Inventory  
> **Topic:** Inventorying Operating System Packages and Application Libraries  
>
> **Opening Scenario:** A development team declared exactly five libraries in `package.json`, and their Dockerfile has only two `RUN` lines. When scanning the production image, the scanner finds hundreds of packages, two copies of `libcrypto`, and a native addon for a different architecture. Where did they come from, how should they be accurately recorded, and what evidence proves the inventory covers **the exact running image**?

## 1. Objectives and Role of Component Inventory in DevSecOps

Component inventory is the process of identifying, normalizing, reconciling, and maintaining the list of **operating system packages**, **application libraries**, **runtimes**, **native binaries**, and related dependencies inside a specific artifact. In container security, the inventory is typically expressed as a **Software Bill of Materials (SBOM)** or equivalent technical report bound to an image digest and platform.

After this lesson, learners can:

1. Distinguish **OS package**, **application library**, **runtime**, **build dependency**, **transitive dependency**, **vendored component**, **static/dynamic library**, and **container artifact**.
2. Extract inventories from **Debian/Ubuntu (dpkg/APT)**, **RPM (RHEL/Fedora/UBI/SUSE)**, and **Alpine (APK)** ecosystems without confusing versions or architectures.
3. Inventory dependencies across **npm/pnpm/yarn**, **pip/Poetry**, **Maven/Gradle**, **Go modules**, **NuGet**, **Cargo**, and native libraries using appropriate methods.
4. Understand the differences among **dependency manifests/lockfiles**, **image filesystem package databases**, **binary analysis**, and **SBOMs**.
5. Distinguish **declared**, **resolved**, **installed**, **bundled**, and **loaded-at-runtime**: they are not always the same set of components.
6. Read OCI image indexes, manifests, and layers, and distinguish **final image vs. builder stage**, multi-platform children, and image configs.
7. Use or analyze commands from Syft, Trivy, Grype, package managers, and ELF inspection tools in a lab environment.
8. Normalize package identities: **PURL**, package name/version/namespace, distro release, source package, architecture, and **CPE** where appropriate.
9. Design SBOMs per **SPDX or CycloneDX** with artifact identity, component relationships, and traceable metadata.
10. Evaluate inventory coverage, confidence, false positives/negatives, and limitations with `scratch`, distroless, static binaries, and vendored files.
11. Link inventory to CVE scanning, licenses, provenance, base-image updates, release gates, runtime drift, and incident response.
12. Practice inspecting components without installing packages in production or running privileged containers.

This lesson is part of **DEVSECOPS_CONTAINER_SECURITY**, connecting secure image and Dockerfile design with vulnerability scanning, SBOMs, registries, secrets, Kubernetes Pod policies, runtime monitoring, and incident response. **A strong inventory is the foundation for evidence-backed risk decisions, not a certificate that an image has no vulnerabilities.**

## 2. Inventorying "Components": What Exactly Are We Inventorying?

### 2.1. Classification by Origin and Role

| Group | Examples | Where It Usually Appears | Appropriate Evidence |
|---|---|---|---|
| **OS package** | `libssl3`, `ca-certificates`, `zlib`, `musl` | Rootfs from distro or package install | dpkg/rpm/apk database, SBOM OS catalog |
| **Language package** | `express`, `requests`, `spring-core`, `lodash` | `node_modules`, `site-packages`, JARs | Lockfile + installed metadata + SBOM |
| **Runtime** | Node.js, CPython, JVM, .NET runtime | Base image or manually copied runtime files | Image filesystem, version output, package info |
| **Native/shared library** | `libc.so.6`, `libz.so.1`, `libpq.so` | `/lib`, `/usr/lib`, app vendor directory | ELF metadata, linker, package ownership |
| **Vendored library** | Library copied as source or binary | Source tree, `/app/vendor`, fat JAR | Source analysis/SBOM, build provenance |
| **Statically linked dependency** | Embedded Go modules / C static libs | Inside an executable | Build info, static/binary analysis, source/build SBOM |
| **Build-only tool** | GCC, make, Go compiler | Builder stage/CI | Build-stage inventory or provenance |
| **Runtime configuration** | CA bundle, timezone data, NSS files | Final filesystem | Image file inventory, OS package ownership |
| **Container metadata** | Base digest, OCI labels, architecture | Manifest/index/config | Registry/OCI inspect |

**Key point:** a component named/versioned in a source lockfile is not guaranteed to remain in the **final runtime image**. Conversely, the image may contain OS packages or binaries fetched via `RUN` that are never listed in any source manifest.

### 2.2. Direct and Transitive Dependencies

A Node application declares:

```text
app
 ├── express (direct)
 │    └── router, body parser and other packages (transitive)
 └── database-client (direct)
      └── TLS/native libs (may be transitive or OS-level)
```

A *direct dependency* is declared directly by the project. A *transitive dependency* is pulled in by another dependency. During CVE scanning, a transitive package can still be actively affected even though developers never manually added it to `package.json`.

### 2.3. Declared, Resolved, Installed, Bundled, Executed

| State | Meaning | Example |
|---|---|---|
| **Declared** | Dependency requested in a manifest | `"express": "^4.x"` |
| **Resolved** | Concrete version/locator chosen by lock/resolver | `package-lock.json`, `poetry.lock` |
| **Installed** | Package actually present in the filesystem/build environment | `node_modules`, distro package DB |
| **Bundled** | Code/binary packed into output, potentially stripping separate package metadata | Webpack bundle, fat JAR, static binary |
| **Loaded/executed** | Component actually loaded/used by a process at runtime | Shared library, plugin, endpoint-specific module |

A lockfile-only inventory may **over-count** build/dev packages compared to runtime, whereas an inventory reading only package DBs may **miss** bundled or manually copied code. No single simple measurement always covers all five states.

## 3. Why Does This Matter for Security and Operations?

### 3.1. Without Knowing Components, Handling CVEs Is Difficult

Suppose a new CVE hits library `libfoo`. If the team knows only image tag `:prod`, they cannot quickly answer:

- Which images contain `libfoo`?
- Which version and distro release?
- Does it ship a shared library file or a static build?
- Which services/namespaces/tenants run that artifact?
- Is it on AMD64, ARM64, or both?
- Is there a vendor-backported patch?
- Which workloads need a rollout?
- When was the SBOM/scan created, and from **which digest**?

Artifact-identity-bound inventory ties every piece of that question together, cutting lookup time and preventing mis-scoped remediation.

### 3.2. Inventory Serves Additional Goals

- **Supply-chain provenance:** know which software sources entered the image.
- **License/compliance:** spot license obligations tied to distributed components.
- **Image minimization:** identify package managers, compilers, or debug tools unnecessary in final runtimes.
- **Patch planning:** correlate versions needing rebuilds and base image updates.
- **Incident response:** trace which artifacts contain a suspect library or binary.
- **Inventory drift:** detect when running images differ from scanned/approved images.
- **Platform consistency:** ensure image indexes have SBOMs/scans for every child architecture.
- **Dependency ownership:** identify which team manages base, runtime, transitive packages, or vendored binaries.

### 3.3. Traceability Flow Example

```mermaid
flowchart LR
    SOURCE["Source + lockfiles"] --> BUILD["Builder + base images"]
    BUILD --> OCI["Final OCI image digest"]
    OCI --> OS["OS packages"]
    OCI --> APP["Application libraries"]
    OCI --> BIN["Native/static/vendored binaries"]
    OS --> SBOM["SBOM by digest/platform"]
    APP --> SBOM
    BIN --> SBOM
    SBOM --> CVE["CVE / license / policy matching"]
    OCI --> DEP["Deploy/Pod runtime image identity"]
    CVE --> DEC["Risk triage and update plan"]
    DEP --> DEC
```

Main takeaway: **inventory must bind to the final deployed artifact**, not merely a repository name or source commit.

## 4. Inventory Scope: Do Not Ask "Was the Image Scanned?" Too Early

### 4.1. Defining Artifact Scope

Before running tools, explicitly record:

```text
Service / owner:
Source commit / build job:
Registry + repository:
Tag used for lookup:
Top-level OCI manifest/index digest:
Runtime platform (os/arch/variant):
Child manifest digest if multi-platform:
Base image digest:
Final image config ID:
Deployment environment + namespace:
Tool version + observation time UTC:
Inventory source: registry image / local image / source / filesystem:
```

Without digest and platform, an inventory risks getting misbound to a different image when a tag moves.

### 4.2. Four Distinct Component Sets

1. **Builder-stage dependencies:** compilers, package managers, SDKs; may stay out of the final image yet affect the build supply chain.
2. **Final-runtime dependencies:** OS packages, shared libraries, runtimes, app binaries actually shipped.
3. **Source dependency graph:** manifests/lockfiles; supports reproducible builds and explains transitive dependencies.
4. **Runtime-loaded/observed components:** what processes actually load, dynamically fetched plugins, or volume-mounted files.

A "final-image-only" inventory fits many container vulnerability assessments, yet is **insufficient** when investigating build toolchain compromises or dependency poisoning in builders.

### 4.3. Scope and Coverage Template

| Source | In Scope? | Why |
|---|---|---|
| OCI final image rootfs | Yes | Artifact running in production |
| Top-level index + each runnable child | Yes if multi-platform | Platform-specific packages |
| `npm`/`pip`/`Maven` lockfiles | Yes | Dependency provenance and graph |
| OS package DB in final rootfs | Yes if present | Distro package inventory |
| Builder stage | Per risk policy | Toolchain/build dependencies |
| K8s Secret volumes | Not as software packages | Sensitive runtime data; never put values in SBOMs |
| External volumes / dynamically loaded plugins | Record separately if relevant | Can alter runtime inventory |
| Host kernel / container runtime | Separate inventory | Image does not contain the host kernel |
| Cluster CNI/CSI/device plugins | Infrastructure inventory | Can affect workloads, but are not OS packages in the image |

### 4.4. When Should Something Be Marked `UNKNOWN`?

- Unable to retrieve the image digest.
- Scanner does not support the architecture or package format.
- Image lacks package metadata yet contains binaries.
- Bundler packs software into output without component metadata.
- Tool inspected only one platform of an index.
- Packages are dynamically fetched at startup outside the image.
- Registry unreachable, SBOM fails schema validation, or provenance is missing.

**`UNKNOWN` indicates missing evidence, not `PASS`.** Whenever coverage cannot be determined, release gates need transparent manual-review or exception rules.

## 5. OCI Images and Filesystem Layers: How Components Enter the Artifact

### 5.1. From Image Reference to Content

```mermaid
flowchart TD
    T["repository:tag"] --> I["OCI image index or direct manifest"]
    I -->|"linux/amd64"| M1["Image manifest amd64"]
    I -->|"linux/arm64"| M2["Image manifest arm64"]
    M1 --> C1["Config: OS, arch, env, history, rootfs DiffIDs"]
    M1 --> L1["Layer blobs: rootfs/packages/app files"]
    M2 --> C2["Config ARM64"]
    M2 --> L2["Layers ARM64"]
    L1 --> F["Merged final filesystem"]
    F --> D["dpkg / rpm / apk databases"]
    F --> A["node_modules, site-packages, JARs, binaries"]
```

OCI manifest descriptors identify configs/layers by digest. The **image index digest** is the hash of the index object, distinct from the **child manifest digest**; Docker's image ID usually corresponds to the image config. One top-level digest can reference child images with differing component sets.

### 5.2. Deleting Files in a Layer Does Not Erase Older Layer Bytes

Example Dockerfile:

```dockerfile
FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y gcc
RUN apt-get purge -y gcc
```

The later layer removes GCC from the merged filesystem, yet bytes from the prior layer may still exist in the image archive. When the goal is shrinking final image size and not shipping compilers, use proper **multi-stage builds** instead of installing and purging across layers.

Merged-filesystem inventories reflect **the final rootfs state**; layer-aware scans or historical reviews inspect files that existed in intermediate layers. Always state the method to avoid false comparisons.

### 5.3. OCI Image Config Provides Additional Evidence

Beyond packages, record:

- OS/architecture and child manifest reference.
- Default `USER`, `ENTRYPOINT`, `CMD`, and `WORKDIR`.
- `ENV`, labels, creation info (never print credentials in reports).
- Base/provenance labels when present.
- Entrypoint binaries or symlinks present at runtime.
- Mount paths/volumes if configured.

Never treat a metadata label like `org.opencontainers.image.source` as verified provenance; anyone able to build the image can set arbitrary labels.

## 6. Identifying the Operating System Family Before Using Package Managers

### 6.1. Reading `/etc/os-release`

On a lab host or container containing the file:

```bash
cat /etc/os-release
```

Typical fields:

```text
ID=debian
VERSION_ID="12"
PRETTY_NAME="Debian GNU/Linux 12 (bookworm)"
```

This is **illustrative output**, not an assumption that every child image uses Debian 12. `ID`, `ID_LIKE`, and `VERSION_ID` identify the distro; in distroless/`scratch` images, the file may be absent or minimal.

### 6.2. Do Not Infer Package Managers Solely from Tag Names

| Distro/Rootfs | Common Package Manager/Database | Notes |
|---|---|---|
| Debian/Ubuntu | `dpkg` database, APT frontend | dpkg packages include package architecture/epoch/revision |
| RHEL/Fedora/Rocky/UBI | RPM database, `rpm`/dnf/yum | RPM Name-Epoch-Version-Release-Arch |
| Alpine Linux | APK installed DB, `apk` | Typically uses musl libc; arch names differ from OCI |
| Distroless | May or may not contain package metadata | Lacking a shell/pkg manager does not prove zero packages |
| `scratch` | No distro package manager by default | Copied apps can still contain native/static dependencies |
| Windows container image | Ecosystem-specific Windows packages/components | Linux commands do not apply; host compatibility matters |

Do not run `apt` in Alpine or `apk` in UBI, as those commands may not exist. A Debian-based image with its package database stripped loses distro-level inventory; combine builder, provenance, and binary analysis instead.

### 6.3. A Package Database Is Not the Complete Filesystem

A database tracks packages installed by the package manager, yet:

- A `curl` binary copied directly into `/usr/local/bin` may not be tracked by dpkg/rpm/apk.
- Custom vendored `.so` files live outside the package manager.
- A stripped or tampered package database may not reflect the true rootfs.
- A package may show as installed while some of its files were removed or overwritten.
- Container base images may originate from build pipelines that do not rely on distro package managers.

**Combine OS package database inventories with file, native, and application inventories.**

## 7. Debian and Ubuntu: Reading the Package Database with `dpkg-query`

### 7.1. Read-Only Commands

Inside an authorized Debian/Ubuntu **lab** container or host:

```bash
cat /etc/os-release
dpkg-query --version
dpkg-query -W
dpkg -l
```

To extract narrow, machine-parseable fields:

```bash
dpkg-query -W -f='${binary:Package}\t${Version}\t${Architecture}\n'
```

This illustrates **binary package name, Debian version, and architecture** columns. `dpkg-query` reads the installed package database; it does not scan binaries or vendored files outside dpkg.

### 7.2. Debian Versions and Package Identity

A package version can take the form:

```text
[epoch:]upstream_version[-debian_revision]
```

Model example:

```text
1:3.0.2-1~deb12u5
```

How to interpret fields:

- **Epoch** can alter version comparison ordering.
- **Upstream version** does not necessarily represent the complete binary patch level.
- **Debian revision** reflects distro packaging and backports.
- **Architecture** is the binary package architecture, e.g., `amd64` or `arm64`.
- The **source package** name may differ from the **binary package** name.

Never conclude "an older upstream version means the CVE is unpatched." Debian/Ubuntu regularly backport security fixes; always cross-reference vendor advisories and package revisions.

### 7.3. File Package Ownership

If the package DB/CLI is present in the lab image:

```bash
dpkg -S /usr/lib/x86_64-linux-gnu/libz.so.1
```

This path is an **AMD64 illustration**; it may not exist or may belong to another package on real distros/architectures. Check the file beforehand, and keep multiarch tuples in mind for library paths.

Reading package metadata:

```bash
dpkg-query -s zlib1g
```

If the package is absent or named differently, the command fails cleanly. In distroless final images, the `dpkg-query` binary may be absent while the underlying database files remain, allowing external tools to parse them.

### 7.4. How `apt list` Differs from Runtime Inventory

`apt list --installed` reads installed package details but relies on APT metadata/CLI availability. **APT package lists** in `/var/lib/apt/lists` are repository indexes used for resolution; they are **not equivalent** to the authoritative installed package database. Cleaning APT caches/lists to shrink images does not delete the dpkg database.

**Strong evidence:** package name/version/architecture, distro ID/version, source package if known, and image digest/platform.

## 8. RPM Systems: RHEL/Fedora/UBI/SUSE and NEVRA

### 8.1. Commands to Read the RPM Database

In an authorized RPM-based environment:

```bash
cat /etc/os-release
rpm --version
rpm -qa
rpm -qa --qf '%{NAME}\t%{EPOCH}:%{VERSION}-%{RELEASE}\t%{ARCH}\n'
```

Some packages omit Epoch; output may render special values like `(none)` depending on RPM version/format. Normalize per RPM semantics rather than blindly concatenating strings and mis-evaluating versions.

### 8.2. What Is NEVRA?

**N**ame, **E**poch, **V**ersion, **R**elease, **A**rchitecture is a critical package identifier:

```text
name-epoch:version-release.arch
```

Illustrative example:

```text
openssl-libs-1:3.0.7-30.el9.x86_64
```

Do not treat an illustrative version as a real current distro release. RPM release suffixes often carry distro/vendor patch status; CVE matching requires the exact distribution and advisory feed.

### 8.3. Finding Which Package Owns a File

```bash
rpm -qf /usr/lib64/libz.so.1
rpm -qi zlib
```

Paths and names are illustrative; on ARM64, SUSE, or other distros, they may differ. `rpm -qf` checks ownership only against the database; directly copied files or stripped databases can return "not owned".

### 8.4. RPM Image vs. Source Package Manifests

- The RPM database describes installed binary packages, not all source dependencies.
- Vendor-rebuilt packages have releases distinct from upstream.
- C/C++ binaries may link against vendored libraries absent from `rpm -qa`.
- `RUN dnf install` in a builder stage does not imply presence in the final runtime.
- Minimal UBI base images may omit the `rpm` CLI even though RPM metadata remains in the filesystem.

**Never install `rpm` into a final production image solely for inventory**; use external scanners on image layers instead.

## 9. Alpine Linux: Reading the APK Package Database

### 9.1. Read-Only Commands

On an Alpine Linux **lab**:

```sh
cat /etc/os-release
apk --version
apk info
apk info -vv
```

`apk info` lists packages; `apk info -vv` typically adds versions for installed packages. For raw data inspection, Alpine stores installed package metadata in:

```text
/lib/apk/db/installed
```

An image without the `apk` CLI can still retain this database for external scanners. Conversely, if this file is deleted, alternative inventory methods are required.

### 9.2. Musl Differs from Glibc

Alpine typically uses **musl libc**, whereas many Debian/RHEL bases use **glibc**. This affects:

- Binary dynamic linkage and loaders.
- Python wheels (`musllinux` vs. `manylinux`).
- Native Node addons and compiled libraries.
- Package names and vendor advisory matching.
- Compatibility when copying binaries from a Debian builder into an Alpine final image.

Two images both labeled `linux/amd64` do not guarantee copied binaries will run. Inventories should capture distro/libc family, architecture, and native dependencies, not just `libssl`.

### 9.3. APK Architecture Names

| OCI/Runtime Platform | Common APK Name | Notes |
|---|---|---|
| `linux/amd64` | `x86_64` | CPU name differs from `amd64` |
| `linux/arm64` | `aarch64` | 64-bit ARM |
| `linux/arm/v7` | `armv7` | 32-bit ARM variant |
| `linux/386` | `x86` | Depends on distro/repository support |

Use verified mapping tables instead of naive string comparisons for architectures.

### 9.4. What APK Does Not See Automatically

A Dockerfile containing:

```dockerfile
FROM alpine:3.21
COPY --from=builder /out/server /usr/local/bin/server
```

...may copy a Go executable embedding numerous statically linked libraries. `apk info` may show only a handful of OS packages, yet **you cannot conclude the application has no dependencies**.

## 10. Distroless, `scratch`, and Images Without Package Databases

### 10.1. "No Package Manager" Differs from "No Packages"

Minimal images may lack:

- `/bin/sh`, `bash`, `apt`, `apk`, `rpm`.
- Package metadata such as dpkg status or RPM DB.
- Diagnostic tools like `ldd`, `readelf`, `file`.
- Familiar filesystem layouts of full distros.

Yet they can still contain:

- Runtime binaries / JVM / Node / CPython.
- CA certificates, libc, timezone data.
- Application binaries containing static dependencies.
- Native shared libraries copied from a builder.
- Vendored JARs / wheels / npm bundles.
- Custom binaries lacking package metadata.

**Do not run `docker run image sh -c '...'` on distroless/`scratch`** and conclude the image is broken because there is no shell. Perform inventory **from outside the image or from build provenance**.

### 10.2. Combining Evidence

| Technique | Detects Well | Limitations |
|---|---|---|
| Registry/image scanner reading filesystem | Remaining file/package metadata | Stripped metadata; binaries hard to identify |
| Build-stage inventory | Toolchains and declared dependencies | Does not always show what entered the final image |
| Binary/ELF analysis | Linked libraries, architecture, file signatures | Cannot automatically recover all source libraries/versions |
| Language build info | Go modules, .NET/JAR metadata per artifact | Compilers may strip/obfuscate metadata |
| Dependency lockfiles | Source version resolution | Not all dependencies ship in final output |
| File/digest inventory | Exact files in image and checksums | Does not always identify package origin/version |
| Provenance/attestation | Builder identity, source/input declarations | Must verify trusted signer and subject |

**The goal is raising confidence** via multiple sources while marking gaps as `UNKNOWN` rather than claiming "zero OS packages" just because no database was found.

### 10.3. An Easily Misunderstood Case

A `scratch` image holds only a Go executable `/app/server`. A tool checking dpkg/rpm/apk reports "0 packages." Correct conclusion:

> No installed OS package database was found; read Go build information and source/build SBOMs to identify modules and native libraries linked into the executable.

Wrong conclusion:

> The image has zero packages, therefore zero dependencies and zero possible CVEs.

## 11. Native Shared Libraries and ABI: Filename Is Not Full Identity

### 11.1. Types of Linkage

| Type | Example | Inventory Challenge |
|---|---|---|
| Dynamic linking | `libssl.so`, `libc.so` | Trace actual file and package ownership |
| Static linking | Go/C binary with `.a` libraries | Library code is inside the executable without separate files/packages |
| Runtime dynamic load | `dlopen` plugins, JNI, Python extensions | Not every dependency appears in the main binary's `NEEDED` list |
| Interpreted/library bundle | Python wheel, Node package, JAR | Read language metadata/lockfiles |
| Native addon | `*.node`, `*.so` | Architecture/ABI must match runtime |
| Executable from curl/untar | Copied directly into `/usr/local/bin` | Absent from OS package database |

### 11.2. Binary Inspection Tools on a Test Host

On a Linux lab host with executables and tools:

```bash
file /usr/local/bin/server
readelf -h /usr/local/bin/server
readelf -d /usr/local/bin/server
```

These commands inspect files read-only. For static Go binaries or binaries without a dynamic section, `readelf -d` may report no dynamic section; that does not mean the binary contains no third-party code.

`ldd` can help in some environments, yet for **untrusted executables**, avoid tools that might execute or load code from the file; prefer `readelf`/`objdump` inside a safe analysis environment. Never run `ldd` on untrusted binaries in ways that risk unintended execution.

### 11.3. SONAME and Package Version

A file named `libcrypto.so.3` usually identifies only the ABI/SONAME and is **insufficient** to determine exact vendor package version or patch status. Factors include:

- Symlinks pointing to the actual versioned file.
- Vendor backports with differing version strings.
- App-copied libraries from builders differing from OS packages.
- Multiple versions across `/app/lib` and `/usr/lib`.
- Dynamic loaders selecting alternate library paths via `RPATH`, `RUNPATH`, or environment variables.

**For accurate CVE scanning**, combine actual file hashes, package owner/distro release, library build metadata, and runtime load paths when relevant.

## 12. Node.js: `package.json`, Lockfiles, `node_modules`, and Bundles

### 12.1. Distinct Information Sources

Node applications typically include:

- `package.json`: direct dependencies, devDependencies, optional/peer dependencies, and scripts.
- `package-lock.json` or `npm-shrinkwrap.json`: npm-resolved package graph.
- `yarn.lock` / `pnpm-lock.yaml`: lock data per corresponding package manager.
- `node_modules`: actual packages installed in that environment, including nested/hoisted/symlinked modules depending on package manager.
- Build output `dist`/`build`: may be bundled/minified, removing separate package metadata.
- Native modules `*.node`: binaries compiled per OS/architecture/Node ABI.

Do not assume `package-lock.json` matches the final image if the Dockerfile runs `npm ci --omit=dev`, uses a bundler, or copies artifacts from another stage.

### 12.2. Inspection Commands in an npm Lab Project

```bash
node --version
npm --version
npm ls --all --json
```

`npm ls` inspects the dependency tree according to npm and local installs; it may report errors on missing packages, peer conflicts, or omitted optional packages. **Do not treat a non-zero exit code as proof of malware**; read the report and actual installation state.

For npm lockfiles:

```bash
# Command prints file from lab workspace, not a production scan.
head -n 30 package-lock.json
```

Avoid printing private lockfiles into public reports; they can reveal private package names or internal URLs.

### 12.3. Distinguishing Build and Production Dependencies

Example Dockerfile:

```dockerfile
FROM node:22-alpine AS build
WORKDIR /src
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM node:22-alpine AS runtime
WORKDIR /app
COPY --from=build /src/dist ./dist
COPY --from=build /src/package.json ./
CMD ["node", "dist/server.js"]
```

This is an **illustrative sketch**, not guaranteed runnable if the app requires runtime `node_modules` outside the bundle. Inventory from `package-lock.json` is one source, yet the **final image** may hold only bundled JS. If the bundle embeds code from a vulnerable library, a scanner looking only at `node_modules` can **miss the dependency**.

### 12.4. Native Node Addons

A package may fetch prebuilt binaries from a registry/CDN or compile with `node-gyp` at build time. AMD64 binaries are incompatible with ARM64 by default, and multi-platform images may receive different native packages.

The inventory should record:

- Package name/version and dependency graph.
- Binary/native addon file and architecture.
- NPM registry source/lock integrity when available.
- Final runtime image digest/platform.
- Bundler and build pipeline versions when code is bundled.
- Licenses/known CVEs and relevant provenance.

## 13. Python: `pip`, `dist-info`, Wheels, and Environments

### 13.1. Where Dependencies Appear

Python applications typically have:

- `requirements.txt`, `constraints.txt`, or `pyproject.toml`.
- `poetry.lock`, `uv.lock`, or other tool-specific lockfiles.
- `site-packages` containing `*.dist-info` metadata.
- Virtual environments co-existing with system Python inside one image.
- Native `*.so` extensions in wheels for Linux architectures.
- Libraries loaded via `ctypes`/`cffi` from OS packages or vendored files.

`pip freeze` does not replace a final-image inventory. It reflects the environment of the interpreter executing `pip`; if an image contains two Python installations or a `venv`, outputs can differ markedly.

### 13.2. Inventory Commands in an Authorized Environment

```bash
python --version
python -m pip --version
python -m pip list --format=json
python -m pip freeze
```

On pip versions supporting it:

```bash
python -m pip inspect
```

`pip inspect` outputs installed metadata and `direct_url` data; check version/schema against your installed pip. These commands mainly read the environment, yet avoid executing them arbitrarily from untrusted images on sensitive hosts.

### 13.3. Distribution Name Differs from Import Name

For example, a pip-installed Python distribution can have a different name from the `import`ed module. Grepping `import requests` in source shows usage in one file, yet:

- Does not list all transitive dependencies.
- Misses dynamic/plugin imports.
- Does not reveal the exact installed version.
- May miss dependencies used only in optional code paths.
- Does not distinguish similarly named OS packages.

**Prefer installed distribution metadata + lockfiles + binary filesystem inventory.** Source import analysis is only a supplementary signal.

### 13.4. Wheels and Native Dependencies

Wheels carry platform/ABI tags; e.g., `manylinux` and `musllinux` target different compatibility environments. If ARM64 lacks a prebuilt wheel, pip may compile from source, pulling compilers/toolchains and native libs absent from the AMD64 build.

A Python package may bring:

- Different binary wheel bytes per platform.
- Shared libraries vendored inside the wheel.
- Conditional dependencies tied to `sys_platform` or `platform_machine`.
- Version selection conditioned on the Python interpreter version.
- Different license/CVE profiles across builds.

An SBOM of a Python source environment on a developer laptop **does not automatically cover the final ARM64 image**.

## 14. Java/JVM: Maven, Gradle, JAR, WAR, and Native Code

### 14.1. Pre-Packaging Dependency Graphs

Maven can show declared/resolved scopes:

```bash
# Run only on trusted projects with authorized caches/registries.
mvn dependency:tree
```

Gradle can show runtime configurations:

```bash
# Run only in reviewed Gradle projects; may execute build scripts/plugins.
./gradlew dependencies --configuration runtimeClasspath
```

**Warning:** Maven/Gradle commands can execute plugins/build logic or fetch artifacts over the network. Never run them on untrusted repositories outside isolated sandboxes/CI. These commands document build/project **dependency resolution**, not necessarily the final runtime container inventory.

### 14.2. Fat JARs and Spring Boot

A Spring Boot `app.jar` may contain:

```text
BOOT-INF/
  classes/
  lib/
    spring-core-*.jar
    jackson-databind-*.jar
    ...
```

Where JDK tools exist:

```bash
jar tf app.jar
```

This lists an authorized lab archive read-only. However, shaded/repackaged JARs can merge classes and rename packages, erasing original JAR names/paths. Build-system SBOMs, archive/JAR metadata analysis, or bytecode/class fingerprinting may be needed for coverage.

### 14.3. The Runtime Is Also a Dependency

A final Java container can include:

- JVM/JRE runtime and OS packages.
- Application JARs.
- JNI/native libraries or APM agents.
- CA certificates / crypto providers.
- Architecture-specific native libraries.

Even when Java bytecode is portable, native JRE and JNI bytes differ between AMD64 and ARM64. A Maven source SBOM never covers the **JRE base image**.

### 14.4. Maven/Gradle Scopes Must Be Explicit

Scopes/configurations like compile, runtime, test, provided, and optional carry distinct meanings. When inventorying:

1. Select the exact shipped `jar/war` artifact.
2. Read bundled dependencies if present.
3. Inspect runtime classpaths if deployed as exploded files.
4. Separate test-only libraries.
5. Combine with JRE/OS package inventory.
6. Bind evidence to image digest/platform.

## 15. Go: Module Graphs and Dependencies Embedded in Binaries

### 15.1. `go.mod`/`go.sum` Are Not an Installed Package DB

`go.mod` declares module requirements and Go toolchain settings; `go.sum` holds checksums for fetched/verified module contents. Neither proves that **every module listed in the file** is linked into the final executable.

### 15.2. Embedded Build Information

For an identified Go executable in an environment with the Go toolchain:

```bash
go version -m /path/to/server
```

Output can reveal the main module, dependency module versions, and build settings if build info was retained. With stripped/obfuscated binaries, special build flags, or non-Go executables, coverage may be incomplete.

### 15.3. `go list` from Source Is Separate Evidence

```bash
# Only inside a trusted source repository/workspace:
go list -m all
```

This may require module downloads depending on environment/cache and might not match the released binary if compile args, replacements, vendor mode, build tags, or commits differ. Never run untrusted build code on production hosts just to gather inventory.

### 15.4. Static Linking and CVEs

Go applications built with `CGO_ENABLED=0` often produce executables with minimal dynamic dependencies beyond OS runtime files. A scanner reading only dpkg/apk DBs may see just base packages while Go modules remain inside the binary.

To evaluate properly:

- Read Go build info when present.
- Link source commit and build provenance.
- Determine the module graph of the **release build**, not merely the latest checkout.
- Scan binary/module SBOMs with supporting tools.
- Evaluate CGO/native files separately if `CGO_ENABLED=1`.
- Check Go compiler/runtime versions since CVEs can affect the toolchain/runtime itself.

**Never label an image "zero dependencies" simply because the OS package manager DB reports empty.**

## 16. Rust/C/C++ and Native Toolchains

### 16.1. Rust and Cargo

Sources of information:

- `Cargo.toml` describes the manifest.
- `Cargo.lock` pins resolved workspace dependencies.
- `cargo metadata` outputs graph/targets depending on flags.
- Final binaries may embed statically or dynamically linked libraries.

On a lab project with Cargo and populated cache:

```bash
cargo metadata --locked --offline --format-version 1
```

`--offline` avoids network resolution; if the cache is incomplete, the command fails—**do not drop `--offline` on egress-restricted builders just to generate reports**. Cargo build scripts can execute arbitrary code during builds, requiring sandboxing for untrusted repos.

### 16.2. C/C++

Components can arrive via:

- Distro system packages.
- Conan/vcpkg/other package managers.
- Vendored sources compiled directly into the app.
- Static `.a` libraries.
- Shared `.so` libraries with SONAMEs.
- Runtime-loaded plugins.
- Compiler runtimes, `libstdc++`, `libc`, OpenSSL.

There is no universal lockfile across all C/C++ projects. Build provenance, package manager metadata, binary analysis, and file hashes play an especially crucial role.

### 16.3. Reading Dependencies at the ELF Level

```bash
readelf -h /usr/local/bin/server
readelf -d /usr/local/bin/server
objdump -p /usr/local/bin/server
```

If tools exist on the analysis host and the binary is a valid ELF, `readelf -d`/`objdump -p` can list `NEEDED`/RPATH/RUNPATH. This reveals loader-level dependencies for the binary, **not** `dlopen` plugins or static code.

### 16.4. Why Do Compiler Flags Matter?

A library built with `-march=native` or an overly new instruction set target still gets tagged `linux/amd64`, yet can trigger `illegal instruction` on older x86-64 nodes.

Inventory/security reviews should capture:

- Target architecture/ABI.
- Distro/libc version.
- Compiler/toolchain version and target flags when available.
- Native library files/owners.
- Build/source artifact metadata.
- Expected runtime node pool.

This connects directly to **multi-architecture images**: the same top-level index digest can select binaries with distinct dependencies.

## 17. .NET, NuGet, and Other Ecosystems

### 17.1. .NET/NuGet

.NET applications may include:

- `*.csproj` or project reference graphs.
- `packages.lock.json` when lockfiles are enabled.
- `project.assets.json` containing resolved restore state.
- NuGet package caches and installed assets.
- .NET / ASP.NET runtimes in the base image.
- Native runtime dependencies and published app artifacts.

Example in a lab project with a compatible .NET SDK:

```bash
dotnet --info
dotnet list package --include-transitive
```

CLI syntax may vary across .NET SDK versions (some support `dotnet package list`). Never restore/build untrusted projects on sensitive hosts; project files/targets can trigger execution during evaluation.

### 17.2. PHP, Ruby, and Other Ecosystems

- **PHP/Composer:** `composer.json`, `composer.lock`, `vendor`, PHP extensions/native libraries.
- **Ruby/Bundler:** `Gemfile`, `Gemfile.lock`, installed gems, native extensions.
- **R:** package libraries and dependency metadata via renv or corresponding tools.
- **Serverless-packaged Python/JavaScript:** bundlers/zips may pack different modules than an OCI rootfs.
- **Frontend SPAs:** bundled assets can still embed OSS code even though the server runtime image lacks source package metadata.

General approach: **source graph + installed/bundled artifacts + system/runtime dependencies + platform identity**.

### 17.3. Warning Against Scanning "One Directory"

An image may place packages across `/app`, `/usr/local/lib`, and `/opt/vendor`. Scanning only `/app/node_modules` misses:

- Base OS libraries.
- Global npm/python packages.
- Java archives under `/opt`.
- Plugins loaded from other directories.
- Static binaries containing Go modules.
- Directly copied shared libraries.
- Runtime packages.

Therefore, final-image SBOM scans should target **the entire image rootfs**, paired with source/build evidence as needed.

## 18. Dependency Graphs: Relationships Matter as Much as Package Names

### 18.1. Component Relationships

A detailed SBOM may need to express:

```text
Application image digest I
  ├── contains: Node runtime N
  ├── contains: Debian packages A, B, C
  ├── contains: app bundle X
  └── generated-from: builder/source S
        └── depends-on: direct library D
              ├── depends-on: transitive E
              └── depends-on: transitive F
```

A flat *package list* helps searching, whereas **dependency relationships** tell you:

- Why a component was included.
- Which direct/transitive path exposes the component.
- Which transitive packages would be eliminated by removing a direct dependency.
- Whether two versions of a library at runtime are intentional or bloat.
- Whether a build stage leaked toolchain dependencies into the final artifact.

### 18.2. Direct vs. Transitive Does Not Mean High vs. Low Risk

A reachable vulnerability in a transitive package can be far more dangerous than an unused direct package. Never deprioritize an issue merely because it is "transitive." Conversely, packages present in a source lockfile but absent from the final runtime image should be classified as **source/build-only** to avoid misdirected remediation.

### 18.3. Duplicate Components

An image may contain:

```text
/usr/lib/libfoo.so.1        (OS package)
/app/vendor/libfoo.so.1     (vendor copy)
/app/plugins/libfoo.so.2    (plugin)
```

Do not collapse them into one package name and ignore differing versions, paths, or sources. A scanner can detect the same package in multiple locations; reports should preserve **component instances/locations** where needed to trace and identify which library is actually loaded.

### 18.4. Distinguishing Installed from Reachable

Inventory does not prove exploitability. Follow-up questions include:

- Is the component in the final image or only in the builder?
- Is the binary actually loaded by the process?
- Is the vulnerable code path invoked?
- Can external untrusted actors control the endpoint/input?
- What are the runtime capabilities, LSM, namespace, and network restrictions?
- Has the vendor released a backport fix?

**CVE triage** takes inventory as input but requires exploitability and context; never label a finding `CRITICAL` solely because a package is present.

## 19. Package Identity: PURL, CPE, and Distro Versioning

### 19.1. Why Package Name Alone Is Insufficient

The name `openssl` can appear in:

- Debian OS packages.
- RPM source/binary packages.
- Alpine APK packages.
- Unrelated Rust crates sharing the name.
- Python/Node packages colliding in name across ecosystems.
- Vendor binaries or manually copied source files.

Matching solely on the string `openssl 3.0.x` risks assigning CVEs to the wrong distro/product or missing backport patches.

### 19.2. PURL (Package URL)

**Package URL** identifies packages by ecosystem, namespace, name, version, and qualifiers/subpaths where appropriate. Illustrative examples:

```text
pkg:npm/lodash@4.17.21
pkg:pypi/requests@2.32.3
pkg:maven/org.apache.commons/commons-lang3@3.14.0
pkg:golang/github.com/example/lib@v1.2.3
pkg:deb/debian/curl@7.88.1-10%2Bdeb12u7?arch=amd64&distro=debian-12
```

Example versions are **not real-image inventories**; formatting and qualifier normalization must follow the PURL spec and tooling in use. Some libraries carry only source PURLs without separate distro package identities.

### 19.3. CPE (Common Platform Enumeration)

CPEs are used by certain vulnerability databases to tag product/vendor/version names, yet package → CPE mapping can cause false positives when:

- Upstream products differ from distro binary packages.
- The distro has backported fixes.
- Package names collide with unrelated products.
- OS release/version is ignored.
- Vendored components use patched/forked sources.

**Never treat CPEs as infallible**, nor assume PURLs solve every matching challenge on their own. Confirm vendor advisories and package release versions during triage.

### 19.4. Distro Identity and Source Package

A minimum OS package record should capture:

| Field | Example Value | Purpose |
|---|---|---|
| Ecosystem | `deb` / `rpm` / `apk` | Version/matching rules |
| Distro | `debian` | Advisory source |
| Distro release | `12/bookworm` | Patch stream |
| Binary package name | `libssl3` | Installed package |
| Source package | `openssl` if identifiable | Vendor advisory correlation |
| Version + epoch/release | Exact installed string | Accurate patch-status checks |
| Architecture | `amd64` | Platform-specific package |
| Install path/owner | dpkg file ownership if available | Evidence |
| PURL/CPE | Canonical identifier if tool resolves it | Matching |
| Image child digest | `sha256:<digest>` | Artifact subject |

Record only evidence-backed fields; never guess a source package if the package DB does not state one.

### 19.5. Vendor Backports

Enterprise OS distributions frequently preserve older upstream version numbers while applying security patches into distro-specific releases. When a scanner flags a CVE:

1. Confirm the actual distro and release.
2. Record the exact binary/source package version.
3. Cross-check the vendor security advisory and fix status.
4. Check scanner DB mappings and detection modes.
5. Record a risk decision/exception if the scanner is out of date.
6. Re-scan the new artifact after upgrading once a fix is applied.

Never alter package version strings in an SBOM just to "clear a CVE"; SBOMs must reflect reality.

## 20. SBOM: Structuring the Component Inventory for an Artifact

### 20.1. An SBOM Is More Than a List of Package Names

A useful SBOM can contain:

- **Document metadata:** tool, version, timestamp, document identifier.
- **Subject:** image artifact/repository/digest/platform.
- **Components:** name, version, package type, PURL/CPE, supplier/publisher, hashes.
- **Relationships:** depends-on, contains, generated-from, package/file associations.
- **Evidence:** file locations, source references, confidence/analysis.
- **Licenses:** when identified, with methods and obligations.
- **External references:** provenance, source repo, advisories.
- **Signatures/attestations:** where distribution/verification systems support them.

Actual fields depend on standard and tool. Do not cram unsupported properties into a format lacking them; use valid relationships, extensions, or linked attestations instead.

### 20.2. SPDX and CycloneDX

| Characteristic | SPDX | CycloneDX |
|---|---|---|
| Focus | Software packages, licensing, provenance/relationships per schema | Component/dependency inventory and BOM/assurance ecosystem |
| JSON/XML/tag-value... | Depends on spec version | JSON/XML, plus CBOR/Protocol Buffers depending on version |
| Relationships | Yes | Yes |
| PURL/CPE/hash fields | Valid representations supported | Valid representations supported |
| License handling | Supports license expressions/identifiers | Supports license metadata |
| Binding to image digest | Via metadata/refs/attestations per tool | Via metadata/refs/attestations per tool |

Choose spec versions supported across your pipeline; validate schemas against the **exact version** rather than assuming any `sbom.json` is valid.

### 20.3. SBOM Subjects Must Target Exact Objects

Example:

```text
Release:
  registry.example.invalid/team/api@sha256:<INDEX_DIGEST>

Runtime children:
  linux/amd64 -> sha256:<AMD64_MANIFEST_DIGEST>
  linux/arm64 -> sha256:<ARM64_MANIFEST_DIGEST>

SBOM outputs:
  sbom-amd64.json -> subject AMD64_MANIFEST_DIGEST
  sbom-arm64.json -> subject ARM64_MANIFEST_DIGEST
  optional aggregate -> linked to INDEX_DIGEST
```

These are placeholders, not runnable image references. If a scanner reads only a local AMD64 image, that SBOM **does not automatically cover ARM64**.

### 20.4. SBOM vs. Vulnerability Report

- An SBOM is a component and relationship inventory that can be produced before CVEs are disclosed.
- A vulnerability report is a point-in-time match of inventory against advisory DBs/tool rules.
- One SBOM can be re-scanned repeatedly as CVE DBs evolve, **without necessarily rebuilding immediately just to check new CVEs**.
- Remediation still requires rebuilding/patching the image if a package must change; re-scanning does not make an image safer.
- Signatures/provenance verify artifact/publisher/CI identity per trust policy; **they do not replace** component inventories or CVE triage.

## 21. Using Syft to Collect Image Inventory

### 21.1. Role of Syft

**Syft** catalogs packages and generates SBOMs across supported sources, including container images, filesystem directories, and archives. It detects OS and application packages across multiple ecosystems by reading filesystems, package metadata, and select binary formats.

Behavior and capabilities depend on version, analyzer configuration, and artifact format. Never assume Syft detects every vendored or static dependency automatically.

### 21.2. Illustrative Lab Commands

With a lab image or authorized public image:

```bash
syft version
syft alpine:3.21
syft alpine:3.21 -o syft-json
syft alpine:3.21 -o spdx-json
syft alpine:3.21 -o cyclonedx-json
```

**Run only in lab environments:** Syft may read the Docker daemon, pull from registries, or use local caches; verify image source and permissions first. For stable reports, replace tags with the **actual verified digest** retrieved from the registry.

### 21.3. Exporting an SBOM File

```bash
# Write output in a lab workspace with appropriate storage permissions.
syft alpine:3.21 -o cyclonedx-json > sbom-alpine-lab.json
```

SBOM files can contain package names, paths, image labels, and internal sources; never post private files publicly. In production, store SBOMs as artifacts with retention/ACLs and bound subject digests.

### 21.4. What to Verify in the Output

- Were distro ID and release detected accurately?
- Do OS packages carry real versions and architectures?
- Do app packages carry accurate ecosystems/PURLs?
- Did the tool scan a single platform or the whole index?
- Are there duplicate package names across distinct locations/versions?
- Were vendored binaries or static Go modules missed?
- Does document metadata include tool version and timestamp?
- Which digest is the SBOM bound to? Is there proof it matches the pushed/deployed image?
- Were analyzer errors, skipped files, or unsupported formats reported?

**Never use package count as the sole quality metric.** A scanner reporting 200 components is not inherently better than one reporting 180 if 20 are false positives.

## 22. How Trivy, Grype, and Package Inventory Tools Differ

### 22.1. Syft, Trivy, and Grype

| Tool/Method | Primary Use | Key Caveats |
|---|---|---|
| `dpkg-query` / `rpm -qa` / `apk info` | List packages from manager DBs | Scoped only to package managers inside the running filesystem |
| `npm ls` / `pip list` / `mvn dependency:tree` | Inspect language dependency graphs/environments | May differ from final image |
| **Syft** | Catalog components and generate SBOMs | Coverage depends on analyzers/sources |
| **Trivy** | Vulnerability scanning plus SBOM/secret/misconfig modes | Must configure modes and verify DB |
| **Grype** | Vulnerability matching for images/SBOMs/artifacts | Does not replace full-source inventory |
| **Binary analysis tools** | Inspect ELF/linkage/build metadata | May not identify exact source packages/versions |
| **Runtime telemetry** | Observe binaries/libs actually running/loaded | Does not cover unexecuted paths |

### 22.2. Reference Commands

With an authorized lab image:

```bash
trivy version
trivy image alpine:3.21

grype version
grype alpine:3.21
```

If a Syft SBOM exists in the lab and your Grype version supports it:

```bash
grype sbom:sbom-alpine-lab.json
```

`grype sbom:...` demonstrates scanning an SBOM input; check CLI version/syntax before adding to pipelines. Scanners may fetch vulnerability DBs and contact registries; never run them in egress-prohibited environments.

### 22.3. Differing Package/CVE Counts Can Be Normal

Two tools can differ in:

- Package catalogers/analyzers.
- Distro release inference.
- Advisory sources and NVD/vendor/OSV matching.
- Source/binary package mapping.
- Version comparisons (epochs/vendor patch revisions).
- Language ecosystem coverage.
- Package deduplication and locations.
- Default filters (fixed/unfixed, severity, ignored components).

**Do not equate "differing results" with broken or compromised tools.** Analyze the evidence sets and methods; record tool versions and DB timestamps.

### 22.4. Check Coverage Before Auto-Failing or Auto-Passing

A release gate must check:

- Were the exact digest and platform scanned?
- Did the scanner succeed with a policy-fresh DB?
- Was OS package metadata available?
- Were unsupported ecosystems detected/flagged?
- Are SBOM schemas valid and external refs accurate?
- Are there unrecognized packages requiring manual review?
- Do unknown findings have thresholds/waivers/owners?

A tool returning exit code 0 in a non-vulnerability mode **is not a CVE PASS**. A tool hitting network errors whose exit code CI ignores is also not a successful scan.

## 23. Multi-Platform Images: Inventory Must Follow Each Child Manifest

### 23.1. One Index Can Contain Different Package Sets

Model example:

```text
Index digest I
   ├── linux/amd64 -> Manifest M1
   │                    ├── base packages amd64
   │                    └── app binary x86_64 + native libs
   └── linux/arm64 -> Manifest M2
                        ├── base packages arm64
                        └── app binary aarch64 + native libs
```

M1 and M2 typically differ in **configs, layer blobs, package architectures, and native binaries**. Sharing top-level digest `I` pins only **the set of child descriptors**, not identical contents between M1 and M2.

### 23.2. Inspecting Registry Indexes

Where the Buildx plugin is available and public registries are accessible:

```bash
docker buildx imagetools inspect docker.io/library/alpine:3.21
```

Record:

1. Top-level `Digest` and `MediaType`.
2. Child manifests with `os/architecture/variant`.
3. Child manifest digests.
4. Annotations/attestation descriptors when present.
5. Registry observation UTC timestamp.

Some build pipelines emit metadata/attestation entries labeled `unknown/unknown`; **never treat them as runnable CPU platforms** just because they sit in the index.

### 23.3. What to Scan When Clusters Have Mixed CPUs

| Node Pool | Platform | Runtime-Selected Artifact | Inventory/Scan |
|---|---|---|---|
| API nodes A | `linux/amd64` | M1 | SBOM + CVE + native tests for M1 |
| API nodes B | `linux/arm64` | M2 | SBOM + CVE + native tests for M2 |
| Attestation metadata | Not runnable | Auxiliary descriptor | Verify metadata/subject; do not scan as OS image |

If only M1 has an SBOM while workloads run on ARM64, the release lacks evidence for M2. **Block ARM64 rollouts** until full coverage exists.

### 23.4. Platform Qualifiers Matter

A package named `libcrypto` could be:

- A Debian AMD64 binary package.
- A Debian ARM64 binary package.
- An Alpine APK equivalent.
- A vendor copy with different symbols.
- An app-linked copy built with different flags.

CVE/advisory status can differ. Never copy one platform's inventory and relabel its architecture as if it had been scanned.

## 24. Multi-Stage Builds: Builder Inventory Differs from Final Runtime

### 24.1. Example of Two Component Groups

```dockerfile
# ILLUSTRATIVE ONLY — production must pin and update base digests.
FROM --platform=$BUILDPLATFORM golang:1.24 AS builder
WORKDIR /src
ARG TARGETOS
ARG TARGETARCH
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -o /out/server ./cmd/server

FROM alpine:3.21 AS runtime
COPY --from=builder --chown=10001:10001 /out/server /usr/local/bin/server
USER 10001:10001
ENTRYPOINT ["/usr/local/bin/server"]
```

The builder stage holds the Go toolchain, compiler, and build packages. The final stage holds Alpine runtime packages, the server binary, and potentially embedded Go modules. **Scanning only the builder** reports compiler CVEs absent from the final artifact. **Scanning only the final rootfs without reading Go build info** misses source modules linked into the server.

### 24.2. Which Evidence Supports Which Decision?

| Question | Artifact to Inventory | Why |
|---|---|---|
| CVEs in production image? | Final runtime digest + platform | These are the deployed bytes |
| Build supply-chain compromise? | Builder image, toolchain, caches, and provenance | Can inject code into output |
| Base image patching? | Base child manifest packages | Identifies exact dependencies to upgrade |
| App binary licensing? | Build source module graph + final bundle | Binaries may embed code lacking separate files |
| Image minimization? | Diff builder/final package lists | Finds tools unneeded at runtime |
| Reproducible builds? | Source/lockfiles/build args/base digests | Controls mutable inputs |

### 24.3. Packages Copied from Builder to Final Stage

```dockerfile
# Anti-pattern: copying a broad directory without knowing its contents.
COPY --from=builder /usr/local /usr/local
```

Broad copies can pull unexpected compilers/runtime files, caches, credentials, or libraries. Inventory must check output contents against dependency/asset allowlists. For distroless/scratch, copy **only required executables, libraries, and assets**, matching exact ABIs and file permissions.

### 24.4. Dependency Updates and Digest Pinning

`FROM base:version@sha256:<DIGEST>` locks the base artifact for a release, yet does not automatically fix new CVEs. Maintain a process:

1. Receive security advisory / base-image release.
2. Open a PR updating the digest.
3. Rebuild the final image.
4. Re-catalog OS packages and language dependencies.
5. Run scans, tests, and SBOM diffs.
6. Sign/attest the new release digest.
7. Deploy canary and verify runtime image identity.
8. Retain old releases long enough for rollback.

Never treat "immutable digest" as "never needs updates."

## 25. From Inventory to Vulnerability Triage and Remediation

### 25.1. Four Questions Before Acting on a CVE

1. **Component identity:** confirm exact package name/version, ecosystem, distro release, architecture, and source/binary package.
2. **Artifact context:** is the component in which final child image, at which file path, and used by the process?
3. **Advisory status:** has the vendor patched/backported it, and is a fixed version available for that distro/platform?
4. **Exploitability & impact:** do code-path reachability, network exposure, capabilities, secret access, and host/kernel posture heighten risk?

Strong inventory answers (1) and (2). Scanners/advisories/risk analysis answer (3) and (4). **Never treat package presence alone as proof of exploitability.**

### 25.2. Example of a Properly Contextualized Finding

```yaml
finding:
  type: package-vulnerability
  service: checkout-api
  image_repository: registry.example.invalid/team/checkout
  top_level_digest: "sha256:<INDEX_DIGEST>"
  platform: linux/amd64
  child_manifest_digest: "sha256:<CHILD_DIGEST>"
  package:
    ecosystem: deb
    distro: debian
    distro_release: "12"
    binary_name: libssl3
    installed_version: "<ACTUAL_VENDOR_VERSION>"
    source_name: openssl
  advisory: "<VENDOR_ADVISORY_ID>"
  scanner: "<NAME_AND_VERSION>"
  scanned_at_utc: "<TIMESTAMP>"
  status: NEEDS_TRIAGE
  owner: platform-security
```

This is an **illustrative schema**, not a standard SBOM; all placeholders must come from actual evidence. Never record severity or fix status by guesswork, and never cross-apply advisories from one distro to another.

### 25.3. Workflow When a Package Has a Fix

```mermaid
flowchart TD
    SBOM["Inventory: exact package+image digest"] --> MATCH["Match vendor advisory/CVE"]
    MATCH --> VERIFY{"Exact package/distro/platform?"}
    VERIFY -->|"No"| FP["False match / manual review evidence"]
    VERIFY -->|"Yes"| PATCH{"Fix/backport available?"}
    PATCH -->|"Yes"| UPDATE["Update base/dependency, rebuild image"]
    PATCH -->|"Not yet"| RISK["Assess exposure, compensating controls, expiry"]
    UPDATE --> RETEST["Inventory diff + rescan + tests"]
    RETEST --> RELEASE["Sign/approve/pin new digest"]
    RISK --> MONITOR["Monitor advisory and risk exception"]
```

When no fix exists, deleting scanner reports or editing SBOM labels removes zero risk. Instead, reduce exposure, swap dependencies, isolate workloads, or block deployment based on severity.

### 25.4. License Scanning Also Needs Complete Inventory

Licenses may attach to:

- Direct/transitive language libraries.
- Manually copied native binaries.
- Statically linked components.
- Vendored source bundles.
- OS packages and runtime redistribution rules.

License tools scanning only `LICENSE` files inside the final image can miss bundled/minified code. Combine source/build SBOMs and check license obligations against policy; final legal verdicts require proper review rather than relying solely on a scanner icon.

### 25.5. New Risks Even When the Digest Never Changes

An SBOM generated for digest `D1` last week still describes the same artifact today, yet **CVE databases and threat intelligence evolve**. Re-evaluate SBOMs/cached package inventories against new advisories without waiting for image changes. When remediation is needed, rebuild/push `D2`, then scan/test/sign/deploy `D2`.

**Distinction:** inventory drift is when artifact components change; **risk drift** is when risk assessments change while the artifact stays static.

## 26. Integrating Inventory into CI/CD Release Gates

### 26.1. An Artifact-Traceable Flow

```mermaid
flowchart LR
    SRC["Commit + lockfiles + Dockerfile"] --> BUILD["Trusted BuildKit/CI build"]
    BUILD --> PUSH["Push final image + capture digest"]
    PUSH --> ENUM["Enumerate OCI index/children"]
    ENUM --> SBOM["Catalog OS/app/native per child"]
    SBOM --> VAL["Validate SBOM schema/coverage"]
    VAL --> VULN["Vulnerability/license policy"]
    VULN --> SIGN["Sign/attest digest and SBOM"]
    SIGN --> PROM["Promote verified artifact"]
    PROM --> DEP["Deploy digest-pinned"]
    DEP --> OBS["Runtime inventory and drift monitoring"]
```

Steps may run in parallel per platform tooling, yet gates must know **the exact digest and platform** each report belongs to. Never let build A scan a mutable tag and then deploy that tag after build B overwrote it.

### 26.2. Gates Must Also Check Completeness

Example policy logic:

```text
require build.source_commit is approved
require build.final_image_digest is known
require registry_index.resolved_digest == build.final_image_digest

for each platform in deployment_supported_platforms:
    require registry_index.has_runnable_child(platform)
    child = registry_index.child_manifest_digest(platform)
    require sbom[platform].subject_digest == child
    require sbom[platform].schema_valid
    require sbom[platform].catalog_success
    require sbom[platform].coverage_report is reviewed
    require scan[platform].target_digest == child
    require scan[platform].database_fresh_enough
    require policy_decision[platform] is approved
    require native_runtime_test[platform] passed_if_required

require signature_and_provenance_verified(build.final_image_digest)
require rendered_deployment_uses_exact_digest(build.final_image_digest)
require registry_retention_covers_rollback
```

This is **pseudocode**, not runnable Rego/Kyverno/CI YAML. In real tools, an SBOM may use a top-level subject with child references; verify exact formats and relationships rather than matching one rigid string across all standards.

### 26.3. States Beyond PASS/FAIL

| State | Meaning | Rule |
|---|---|---|
| **PASS** | Sufficient evidence and meets policy | Allow next stage |
| **FAIL** | Confirmed violation | Block or require remediation |
| **UNKNOWN** | Tool/source/scope gave no answer | Never convert to PASS |
| **MISSING** | Inventory/scan/child platform report absent | Block if mandatory |
| **NOT_APPLICABLE** | Control does not apply with rationale | Reviewed/versioned |
| **MANUAL_REVIEW** | Human verification needed due to tool limit | Assigned owner and time-bound verdict |
| **ACCEPTED_EXCEPTION** | Conditional risk acceptance | Never relabel as technical PASS |

### 26.4. Evidence Bound to Release Records

Sample record:

```yaml
release:
  service: checkout-api
  source_commit: "<GIT_COMMIT>"
  ci_run: "<JOB_ID>"
  image_repo: registry.example.invalid/team/checkout
  index_digest: "sha256:<INDEX_DIGEST>"
  targets:
    - platform: linux/amd64
      child_digest: "sha256:<CHILD_AMD64>"
      sbom: "<SBOM_AMD64_REF>"
      vuln_report: "<SCAN_AMD64_REF>"
    - platform: linux/arm64
      child_digest: "sha256:<CHILD_ARM64>"
      sbom: "<SBOM_ARM64_REF>"
      vuln_report: "<SCAN_ARM64_REF>"
  provenance: "<VERIFIED_ATTESTATION>"
  approval: "<CHANGE_ID>"
  created_at_utc: "<TIMESTAMP>"
```

These fields connect inventories to incident response. **Never store credentials or raw secrets** in release metadata, SBOMs, or logs.

### 26.5. Re-Scan and Update Cadence

- Scan new artifacts during build/release.
- Re-evaluate SBOMs of running artifacts when advisory DBs update.
- Open issues/PRs to update bases/dependencies when fixes or policy triggers arise.
- Track added/removed/upgraded components in SBOM diffs.
- Assign owners to unrecognized packages or unknown versions.
- Never use "digest pinning" as an excuse to delay patching.
- Keep security findings and license/compliance findings separate, yet linked to the same SBOM.

## 27. Assessing Inventory Quality and Writing Useful Reports

### 27.1. A Good SBOM Report Includes Its Own Provenance

| Dimension | Assessment Question | Evidence |
|---|---|---|
| **Identity** | Which image does the SBOM describe? | Registry/repo/digest |
| **Platform** | Which CPU/OS was scanned? | Child manifest digest |
| **Source** | Scanned from registry, local, archive, or source? | Scanner source URI, fetch logs |
| **Coverage** | Which OS/app/native ecosystems were analyzed? | Analyzer report |
| **Completeness** | Are there unknown files or missing metadata? | Errors/warnings/unknowns |
| **Correctness** | Are names/versions/architectures accurate? | Package DB + binary verification |
| **Currency** | When were the inventory and scan produced? | UTC timestamp, tool/DB versions |
| **Trust** | Who built, attested, and approved it? | Signing/provenance verification |
| **Usefulness** | Are owners, policies, and remediation clear? | Release/risk record |

### 27.2. Report Template Learners Can Apply

```text
Title: OS and application component inventory

Artifact:
  Registry/repository:
  Tag observed:
  Top-level digest:
  Child digest:
  Platform:
  Source commit/CI job:

Inventory method:
  Tool/version:
  Data source:
  Distro detection:
  Language analyzers:
  Coverage assumptions:
  Tool errors/unknowns:
  Timestamp UTC:

Summary:
  OS packages by ecosystem:
  Language packages by ecosystem:
  Native/shared libraries identified:
  Vendored/static components and confidence:
  Duplicates/conflicts:
  Components with unknown version/origin:

Security follow-up:
  CVE/advisory scan result:
  Vendor backport verification:
  License findings:
  Remediation owner and deadline:
  Risk exceptions with expiry:

Verification:
  Manual spot checks:
  SBOM schema validation:
  Final image digest matches deployment:
  Approval:
```

Not every value belongs in one single file; maintain **trusted links** connecting SBOMs, reports, CI metadata, and deployments.

### 27.3. Cross-Checking to Uncover Gaps

Quality checks include:

1. Scanner OS package counts vs. dpkg/rpm/apk metadata inside the same rootfs.
2. SBOM package versions vs. language lockfiles.
3. Final image binary files vs. build artifact manifests.
4. Runtime-loaded libs vs. declared dynamic dependencies.
5. Top-level index children vs. count of SBOM/platform records.
6. SBOM digest in release records vs. actual signed artifact.
7. Scanner warnings/errors vs. gate state.
8. Package owners/paths when duplicates or vendored copies appear.

When discrepancies arise, open an investigation **without deleting prior reports**. Differences may stem from scope mismatches, tool behavior, missing metadata, or altered binaries.

## 28. Common Operational Scenarios

### 28.1. Case A — "Alpine Image Has Only 12 OS Packages, So Is It Safe?"

An Alpine final image may hold only 12 APK packages while the Node application pulls 180 npm dependencies, a native addon, and a vendored TLS library binary.

**Conclusion:** APK count reflects only the OS database. Language/native inventory and artifact-scoped CVE scanning are required. Small images shrink some attack surface but do not prove zero risk.

### 28.2. Case B — Dockerfile Linter Passes Yet Scanner Detects `libcrypto`

Dockerfile:

```dockerfile
FROM base:version
COPY app.jar /app/app.jar
```

Linters do not flag dependencies inside base images. Image SBOMs detect `libcrypto` from the distro base or embedded libraries. Check source packages/vendor advisories, versions/platforms, and whether the process uses the library.

**Lesson:** source review and artifact inventory operate over different scopes.

### 28.3. Case C — Python Lockfile Lists One Version, Image Contains Two

The image contains system Python alongside a virtual environment, or the app copies vendored wheels. `pip freeze` ran against interpreter A while the app entrypoint uses interpreter B.

**Handling:** confirm `sys.executable`/site-packages of the runtime process, all Python environments, file locations, and image metadata. Never delete packages blindly before knowing their consumers.

### 28.4. Case D — AMD64 Scan Passes, ARM64 Lacks an SBOM

A tag points to a multi-platform index. The CI scanner ran on AMD64 by default, emitting only `M1`'s SBOM while ARM64 workloads run `M2`.

**Handling:** enumerate child manifests, scan/catalog `M2` with supporting tooling, and run native integration tests. Until evidence exists, gates must mark ARM64 as `MISSING`/`UNKNOWN`.

### 28.5. Case E — Source Package Has a CVE, Yet Distro Backported the Fix

An upstream-oriented scanner flags package version X as vulnerable. The distro vendor shipped a revision containing the patch while keeping the main upstream version.

**Handling:** verify exact distro release, epoch/vendor revision, source/binary relation, and vendor advisory; never collapse all packages sharing an upstream name/version into one verdict.

### 28.6. Case F — Distroless Lacks `dpkg-query`

A team runs `docker exec image dpkg-query -W`, hits a failure, and reports "0 OS packages."

**Handling:** analyze the image filesystem externally via scanners; read surviving metadata; combine build provenance and binary analysis; mark `UNKNOWN` when evidence is absent.

### 28.7. Case G — Binary Copied from Builder Without Source Metadata

The build stage downloads an executable from a URL and copies it into the final image. No OS package owner, lockfile, or checksum is recorded.

**Handling:** demand source/version/digest/signature/provenance and check file hash/binary type. Without verified provenance, this is a supply-chain gap requiring owner/release-gate action—not a safe package simply because scanners missed it.

### 28.8. Case H — Registry Tag Moves Between Scan and Deploy

A pipeline scans `team/api:staging` while the tag points to D1. Another pipeline retags to D2. GitOps deploys the tag, and runtime pulls D2.

**Handling:** capture the digest right at build/push; SBOM/scan/sign/promote/deploy **that exact approved digest**, then verify runtime image identity. Tags are lookup labels, not immutable evidence subjects.

## 29. Lab 1 — Inventorying Alpine and Debian Packages Using OS Tools

### 29.1. Objectives and Safety Conditions

The goal is practicing distinguishing **distro families, package names/versions, architectures, and installed package databases**, not installing extra packages or scanning production.

Perform this on:

- Pre-built Alpine/Debian lab containers.
- A sandboxed Docker Engine authorized to `pull/run` public images.
- Or as a paper exercise if no Docker runtime is available.

**Before running any `docker pull/run`, check `docker context show`** to avoid operating on a remote production daemon. Never mount the Docker socket, host root filesystem, or secrets, and never pass `--privileged`.

### 29.2. Lab A — Alpine Inventory

Where authorized to pull images in the lab:

```bash
docker context show
docker pull docker.io/library/alpine:3.21

docker run --rm \
  --network none \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  docker.io/library/alpine:3.21 \
  sh -c 'cat /etc/os-release; apk info -vv'
```

Output depends on the tag's current digest and daemon platform. **Do not hardcode package counts**, as publishers update tags over time. `apk info -vv` reads the installed APK DB; it does not cover static app code copied outside the package manager.

### 29.3. Lab B — Debian Inventory

Where authorized:

```bash
docker pull docker.io/library/debian:bookworm-slim

docker run --rm \
  --network none \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  docker.io/library/debian:bookworm-slim \
  sh -c 'cat /etc/os-release; dpkg-query -W'
```

To print full version/arch inside a Debian lab script:

```bash
dpkg-query -W -f='${binary:Package}\t${Version}\t${Architecture}\n'
```

### 29.4. Table for Learners to Complete

| Field | Alpine | Debian |
|---|---|---|
| Registry repository:tag | ... | ... |
| Observed top-level digest if available | ... | ... |
| Runtime platform | ... | ... |
| Distro ID/version | ... | ... |
| Package manager DB | APK | dpkg |
| Example package name | ... | ... |
| Installed version | ... | ... |
| Architecture mapping | ... | ... |
| Tool-reported package count | ... | ... |
| Unknown packages outside DB | Needs further analysis | Needs further analysis |

### 29.5. Questions and Answers

1. **Is the APT package list cache the installed package list?** No; the dpkg installed database is the primary source for installed packages on Debian-based rootfs.
2. **Does APK architecture `x86_64` differ from OCI `amd64`?** Different naming convention, typically mapping to the same CPU platform.
3. **If running commands from an AMD64 laptop targeting an ARM64 daemon, which platform's inventory do you get?** The child image selected by the daemon/runtime, not automatically the laptop's.
4. **Can we conclude two images with identical package counts share identical components?** No; names, versions, files, and vendor builds can differ.
5. **What if the command fails because the image lacks a shell/package manager?** Record the unsupported scope and switch to external scanners; never install a shell in production just to test.

**Passing criterion:** accurately state OS package identities across both ecosystems and explain package DB limitations.

## 30. Lab 2 — Reconciling RPM NEVRA and File Ownership

### 30.1. Objective

Practice reading full RPM package identities without collapsing **source version, vendor revision, and architecture** into an inaccurate string. If no RPM lab image is available, analyze the simulated data below without altering systems.

### 30.2. Read-Only Commands on an RPM Lab System

```bash
cat /etc/os-release
rpm -qa
rpm -qa --qf '%{NAME}\t%{EPOCH}:%{VERSION}-%{RELEASE}\t%{ARCH}\n'
```

To look up package ownership for a real existing lab path:

```bash
# Example only: verify the path exists first.
rpm -qf /usr/lib64/libz.so.1
```

A file copied from a builder or vendor tarball may belong to no RPM package; a **negative ownership result** does not prove malware—it indicates a coverage gap.

### 30.3. Decoding Illustrative Output

```text
NAME            EPOCH   VERSION  RELEASE   ARCH
libexample      1       3.2.0    8.el9     x86_64
ca-certificates 0       2024.2   2.el9     noarch
```

These **hypothetical** values help practice parsing:

- `NAME` is the binary package name.
- `EPOCH` affects version ordering.
- `VERSION` is typically the upstream/component version.
- `RELEASE` reflects distro packaging/patch level.
- `ARCH` such as `x86_64`/`aarch64`/`noarch`.

Never look up CVEs using only `3.2.0` to conclude whether a fix is present or missing.

### 30.4. Analysis Case

A scanner reports "upstream libexample 3.2.0 vulnerable," while the vendor advisory states `3.2.0-8.el9` backported the patch. You must:

1. Check exact distro ID/release.
2. Verify installed package NEVRA and vendor advisory.
3. Confirm scanner detection method and confidence.
4. Record exception/correction evidence if the tool mis-matched.
5. Decide whether the package or the scanner DB still needs updating.
6. Never edit the SBOM package version to force a PASS.

**Passing criterion:** distinguish vendor patches from upstream versions and handle unowned files properly.

## 31. Lab 3 — Direct/Transitive Dependencies in Node.js and Python

### 31.1. Node.js Scenario

A project contains:

```json
{
  "name": "inventory-lab",
  "version": "1.0.0",
  "private": true,
  "dependencies": {
    "express": "4.21.2"
  }
}
```

This is an **illustrative `package.json`** without a lockfile; do not assume packages exist in the final image solely from this JSON declaration.

In a lab project with managed `node_modules`:

```bash
npm --version
npm ls --all --json
```

If a lockfile exists:

```bash
# Read config file from trusted workspace; do not print private registry tokens.
head -n 35 package-lock.json
```

### 31.2. Node.js Questions

- Is `express` direct or transitive? **Direct** in this example.
- Which packages does Express pull in? **Read the actual resolved tree**; never recite a fixed list from memory.
- Can `node_modules` contain devDependencies? **Yes**, depending on install flags.
- If production images contain only a Webpack bundle without `node_modules`, is scanning the npm folder enough? **No**; bundle/source SBOMs are needed.
- What must be checked for a native addon? **Package/version, binary file/ABI/platform, and runtime linkage.**

### 31.3. Python Scenario

Inside a lab Python virtual environment with installed packages:

```bash
python --version
python -m pip list --format=json
python -m pip freeze
python -m pip inspect
```

If `pip inspect` is unsupported, record the tool/version limitation; never require upgrading pip in production just for a lab.

**Exercise:** find a distribution name and installed version, and compare with its import module name. Record the interpreter/virtual environment path since one machine may hold multiple Python environments.

### 31.4. Comparison Table to Complete

| Field | Node.js | Python |
|---|---|---|
| Direct manifest | `package.json` | `pyproject.toml`/requirements |
| Resolved lock | `package-lock.json`/yarn/pnpm | Poetry/uv/other lock |
| Installed metadata | `node_modules`, `package.json` | `site-packages`, `*.dist-info` |
| Native extension | `*.node` | `*.so` |
| Interpreter/runtime | Node.js | CPython/PyPy |
| Final image risk | Bundled/minified code | Virtualenv/copy/compiled wheels |
| Evidence to record | Version, graph, source | Version, interpreter, dist-info |

**Passing criterion:** know how to capture installed package inventories, distinguish declared from shipped, and never call one `pip freeze` a full container SBOM.

## 32. Lab 4 — Go Binaries and Native Libraries in Minimal Images

### 32.1. Scenario

A `scratch` final image contains exactly two files:

```text
/app/server
/etc/ssl/certs/ca-certificates.crt
```

`/app/server` is built from Go source. A scanner using dpkg/rpm/apk DBs returns 0 packages.

### 32.2. Tasks

1. What does package-manager inventory show? **No package manager DB is provided**, so zero OS installed packages are seen.
2. Can the app contain dependencies? **Yes**, such as Go modules linked into the executable.
3. How do we find Go module build info? In a lab with the Go toolchain and authorized executable, run `go version -m /path/to/server`.
4. If the binary is statically linked, what might `readelf -d` report? Likely **no dynamic section**, yet compiled library code remains inside.
5. Where should metadata come from if the binary is stripped? Build provenance, source module graph, compiler outputs, build-time SBOMs, and supplemental binary analysis.
6. Should the host kernel be scanned? Yes, but as **host inventory**, outside the image rootfs.

### 32.3. Read-Only Binary Inspection

In a safe Linux analysis environment:

```bash
file /path/to/server
readelf -h /path/to/server
readelf -d /path/to/server
go version -m /path/to/server
```

Never execute binaries of unknown origin. Never use `ldd` in ways that risk invoking loaders/execution on untrusted executables. If tools are missing on the host, mark `NOT_RUN` rather than installing compilers into final production images.

### 32.4. Report

```text
Image repository/digest/platform:
File path and hash:
Executable format/architecture:
Dynamic NEEDED entries if any:
Go build info modules, if available:
Source commit/build toolchain:
Package manager DB present?:
Known gaps: static/vendor/obfuscated:
Scanner coverage:
Risk/next action:
```

**Passing criterion:** understand why an image reporting package count 0 can still carry OSS dependencies and CVEs.

## 33. Lab 5 — Generating an SBOM and Reconciling with CVE Scans

### 33.1. Prerequisites

Run against an authorized public image or a self-built lab image. Requires Syft and optionally Trivy/Grype installed/approved by your organization, Docker Engine/registry read access, and compliant network policies.

If tools/DBs are unavailable, complete as a paper exercise and **never claim to have run live scans**.

### 33.2. Record Identity First

```bash
docker context show
docker buildx imagetools inspect docker.io/library/alpine:3.21
```

Record the top-level digest/platform mapping at lab time. Use the real registry digest as the report identity; never leave placeholders in live runs.

### 33.3. Generate an SBOM on the Lab Image

```bash
syft --version
syft docker.io/library/alpine:3.21 -o cyclonedx-json > sbom-lab.json
```

SPDX JSON can also be exported depending on tool version:

```bash
syft docker.io/library/alpine:3.21 -o spdx-json > sbom-lab-spdx.json
```

### 33.4. Vulnerability Scan

```bash
trivy --version
trivy image docker.io/library/alpine:3.21

grype version
grype sbom:sbom-lab.json
```

**Note:** each tool handles default target platforms differently. If an input SBOM/scan does not explicitly state target digest/platform, document that limitation rather than applying it to the whole OCI index.

### 33.5. Output Checklist

| Item | Actual Value |
|---|---|
| Artifact repo/index digest | ... |
| Child platform and manifest digest | ... |
| SBOM format/spec version | ... |
| Syft version | ... |
| Detected distro ID/release | ... |
| OS package count | ... |
| App package count | ... |
| Packages missing version/source | ... |
| Trivy/Grype version/DB version | ... |
| CVE findings/unknowns | ... |
| Scan subject and UTC timestamp | ... |
| One finding needing vendor advisory check | ... |
| Scope and reliability conclusion | ... |

### 33.6. Questions

- Does two scanners reporting different CVE counts prove one tool was hacked? **No**; compare sources, DBs, and matching logic.
- Does an SBOM listing a package with zero scanner CVEs guarantee safety? **No**.
- Is a scanner warning "package DB missing" a PASS? **No**, it is a coverage gap/`UNKNOWN`.
- Can a digest-less SBOM file serve as a reliable production release gate? **Insufficient** without trusted subject binding.
- Does re-scanning an SBOM when DBs update change the image digest? **No**, when merely re-scanning an existing artifact.

**Passing criterion:** produce a valid SBOM or document missing tools, record artifact identity, and distinguish inventory from vulnerability reports.

## 34. Lab 6 — Multi-Architecture Image Inventory

### 34.1. Prompt

An image release has top-level OCI index digest `I` and:

```text
I → M1 (linux/amd64)
I → M2 (linux/arm64)
```

The pipeline generated an SBOM for `M1`, but lacks one for `M2`. The Kubernetes cluster runs both AMD64 and ARM64 nodes.

### 34.2. Gather Registry Metadata

If Buildx is available:

```bash
docker buildx imagetools inspect docker.io/library/alpine:3.21
```

Locate `MediaType`, top-level `Digest`, `Manifests`, and child platforms/digests. Never treat an `unknown/unknown` attestation descriptor as a runtime architecture.

### 34.3. Assessment Table

| Artifact | Runtime Platform | Inventory | CVE Scan | Gate |
|---|---|---|---|---|
| I | OCI index | May hold metadata/aggregate | Does not replace child scans | Review |
| M1 | `linux/amd64` | SBOM M1 present | Scan M1 present | PASS if policy met |
| M2 | `linux/arm64` | **Missing** | Unverified | **BLOCK/MISSING** |

### 34.4. Questions

1. Does sharing index digest `I` mean M1 and M2 contain identical package bytes? **No**.
2. Can you copy M1's SBOM report, change `arch=arm64`, and call it M2's SBOM? **No**.
3. If only ARM64 workloads hit a CVE with zero AMD64 exposure, how do you triage? **By child manifest and node deployment scope**.
4. If M2's package manager metadata is stripped, what should you do? **Add supplemental binary/source/build inventory and record `UNKNOWN`**.
5. If ARM64 has not been tested yet, what is the safe operational move? **Block ARM64 scheduling or ship only approved platforms**.
6. If mirroring the index to a destination registry produces a new digest, what do you do? **Verify manifest/child graphs, record the mapping, and update release references**.

**Passing criterion:** never approve an entire index using a single child's scan.

## 35. Lab 7 — Analyzing CVE Findings and Vendor Backports

### 35.1. Simulated Data

A hypothetical report shows:

```text
Image: checkout@sha256:<DIGEST>
Platform: linux/amd64
Distro: Debian 12
Binary package: libexample1
Installed version: 2.7.0-1+deb12u5
Source package: libexample
Scanner: ToolX vY / DB date T
Advisory: CVE-EXAMPLE (placeholder, not a real CVE)
Result: HIGH (requires validation)
```

### 35.2. Tasks

Outline the sequence:

1. Verify image digest/platform and source package mapping.
2. Check Debian version semantics; never strip distro suffixes.
3. Locate the **vendor advisory** (in this tabletop exercise, specify the authoritative source to consult).
4. If the vendor states this revision is patched, require verification evidence.
5. If the running revision is unpatched, upgrade base/dependency and rebuild.
6. If no fix exists, evaluate reachable code/exposure and compensating controls.
7. Re-catalog/re-scan the new final image digest; never alter data in the old SBOM.
8. Record owner, deadline, and exception/expiry if applicable.

### 35.3. Three Scenario Outcomes

| Actual Advisory | Decision |
|---|---|
| Vendor confirms this revision is fixed | False positive or DB mismatch; document evidence, never edit installed version |
| Vendor confirms unpatched, newer version available | Rebuild image and verify new package |
| Vendor has no fix yet, package potentially reachable | Risk management, containment, and re-evaluation |

A package version string is just text; vendor advisories and actual binary evidence establish patch status. Never rely solely on upstream "3.0 vs. 3.1".

**Passing criterion:** explain why vendor backports break naive upstream-version matching.

## 36. Lab 8 — Building an Inventory Release Gate for a Service

### 36.1. Scenario

`billing-api` uses a multi-stage Dockerfile and a multi-platform index for AMD64/ARM64. Current CI does:

```text
Build → push :staging
Scan :staging from an AMD64 runner
Release production manifests using :staging
Stores no SBOMs, tool versions, or child manifests
```

This fails due to mutable tags, missing ARM64 evidence, and lost auditability.

### 36.2. New Gate Design

```text
Before build:
  approved Dockerfile and base references
  source manifests/lockfiles validated
  no secrets embedded in source/context
  trusted builder identity

After push:
  record top-level release digest I
  inspect OCI index and enumerate runnable platforms
  record M1 for amd64, M2 for arm64

For each child M:
  catalog OS packages
  catalog application packages and native libraries
  attach SBOM with correct subject/platform
  validate SBOM format and catalog coverage
  run CVE/license scan with DB timestamp
  inspect missing/unknown components
  require tests on corresponding native platform

Approve:
  verify signed provenance and artifact identity
  document exceptions/owners/expiry
  promote exact digest (or verified destination mapping)
  deploy by digest and verify runtime image identity
  retain index/children/SBOM for rollback and re-scan
```

### 36.3. Status Matrix

| Gate | AMD64 | ARM64 | Overall Result |
|---|---|---|---|
| Final child digest recorded | M1 | M2 | PASS if both |
| OS package inventory | Present | Present/UNKNOWN | Block if policy requires full |
| App dependency inventory | Present | Missing | MISSING |
| Native lib inspection | Present | Unchecked | MANUAL_REVIEW |
| SBOM schema valid | PASS | Missing | MISSING |
| Vulnerability scan fresh | PASS | Absent | MISSING |
| Provenance/signature verify | PASS | Subject-dependent | Review |
| Deployment pinned digest | Not yet | Not yet | FAIL |
| Rollback retention | UNKNOWN | UNKNOWN | UNKNOWN |

### 36.4. Learner Requirements

- Propose **FAIL/UNKNOWN/MISSING** criteria instead of collapsing them into PASS.
- Write acceptance conditions for an AMD64-only release if ARM64 is not yet supported.
- Document how CI prevents scanning D1 while deploying a tag pointing to D2.
- Explain how to capture SBOMs for static/vendored libs.
- Propose alerting when a new CVE impacts a post-release package.
- Show why passing a Dockerfile linter does not replace inventory.
- Design retention mappings from image index to child digests/SBOMs.
- Assign owner accountability for unknown-origin findings.

**Passing criterion:** every decision binds to **exact artifact digest, platform, inventory source, and security evidence**, never solely tag names or finding counts.

## 37. Common Misconceptions in Container Image Inventorying

| Incorrect or Incomplete Claim | Accurate Understanding |
|---|---|
| "`Dockerfile FROM` and `RUN` list all packages." | Base images and transitive dependencies can add vast components unseen in the Dockerfile. |
| "`package.json` is the final image's SBOM." | It mainly declares direct dependencies; final images include OS, runtime, transitive, native/bundled code. |
| "Lockfiles prove what is in the final image." | Lockfiles show the resolved graph; installed/bundled/shipped artifacts may differ. |
| "Package count from dpkg/apk equals total dependencies." | Package DBs miss vendored/static binaries and application libraries. |
| "`scratch` has zero packages, so zero dependencies." | May hold Go/C/C++ executables with statically linked libraries. |
| "Distroless lacks a shell, so scanners cannot scan it." | Scanners read image filesystems/blobs externally; coverage depends on metadata. |
| "Deleting the package manager CLI removes all packages and CVEs." | Package/binary files can still remain. |
| "`apt list` or `apk info` is always more complete than an SBOM." | Each tool has a scope; SBOMs can combine multiple ecosystems. |
| "APT package cache is the installed package database." | `/var/lib/apt/lists` is not the dpkg installed status database. |
| "RPM versions contain only upstream versions." | Epochs, releases, and arch matter; vendor patch levels are critical. |
| "An upstream version CVE applies to every distro package." | Vendor backports/revisions and distro advisories can alter fix status. |
| "The name `openssl` suffices to identify product/CVE." | Requires ecosystem, distro, package role, version, source, and architecture. |
| "PURL completely replaces CPE and vendor advisories." | PURL aids package identity; CVE matching still has multiple sources and limits. |
| "CPE mapping never produces false positives." | Name/upstream collisions across distros cause mis-matches. |
| "SONAME `libcrypto.so.3` gives the exact patch version." | SONAME mostly denotes ABI, insufficient to identify vendor releases. |
| "`readelf NEEDED` lists every dependency." | Misses static code, `dlopen` plugins, and source-graph dependencies. |
| "`ldd` is safe on any untrusted binary." | Certain execution/loader paths carry risks; prefer safe static analysis. |
| "A line in `go.sum` means that module is in the final executable." | Not necessarily; verify via build info/provenance and actual linked code. |
| "`pip freeze` on a laptop is production inventory." | Reflects the active interpreter/environment, which may differ from the image. |
| "A Java application JAR has no external libraries." | Fat JARs/JNI can bundle many libraries; JRE and OS packages also exist. |
| "Build stage and final runtime stage share the same package list." | Multi-stage builds copy selectively; they are distinct artifacts. |
| "Removing GCC in a later layer erases old layer bytes." | Layered images retain prior blobs containing those bytes. |
| "Smaller images always have fewer CVEs." | Cannot infer from size alone; inventory/scan with context. |
| "An SBOM is a vulnerability report." | An SBOM is an inventory; CVE reports match inventory against advisory DBs at scan time. |
| "An SBOM proves an artifact is malware-free." | No; threat modeling, provenance, testing, and security assessments are required. |
| "A tool reporting 200 packages is always right over one reporting 180." | Coverage, false positives, and duplicates may differ. |
| "If a scanner doesn't recognize a package, treat it as safe." | That is `UNKNOWN`/a coverage gap. |
| "Scanning an image by tag in CI suffices for deployments days later." | Tags are mutable; bind evidence to exact digests. |
| "Docker image ID is always the registry index digest." | Image ID typically reflects config; registry references point to manifest/index digests. |
| "One index digest means each architecture runs identical bytes." | Child manifests differ in binaries/packages per platform. |
| "Scanning AMD64 scans all architectures in the index." | Depends on scanner behavior; verify per-platform coverage. |
| "An `unknown/unknown` attestation descriptor is a new CPU." | It is metadata/provenance, not a runnable image. |
| "Having a signature means component versions are accurate." | Signatures verify subject/identity per trust policy, without fixing bad inventories. |
| "A new CVE changes the image digest." | Advisory databases update, not the artifact. |
| "Zero HIGH CVEs means an image can run privileged." | Image CVE scans never replace runtime least privilege or host hardening. |
| "Host kernel CVEs appear in the image SBOM." | Host kernels/runtimes require separate inventorying and patching. |
| "Scan once; if digest stays fixed, risk stays fixed." | CVEs, advisories, and exploit intelligence change over time. |
| "Any `.json` SBOM file conforms to SPDX/CycloneDX." | Always validate schema and version. |
| "Mirroring an image to another registry always keeps its digest." | Transforming bytes/media types can alter digests; verify. |
| "Mirroring an image to another registry always changes its digest." | Content-preserving copies can preserve digests. |
| "Storing an SBOM means you can roll back the image." | You also need registry artifacts/child blobs/attestations, configs, and compatibility. |

## 38. Operations and Quality Review Checklist

### 38.1. Scope and Image Identity

- [ ] Service owner, source commit, and build job identified.
- [ ] Registry/repository and top-level manifest/index digest confirmed.
- [ ] Mutable tags separated from immutable content references.
- [ ] OS/architecture/variant and child digests recorded for every deployment platform.
- [ ] Final runtime image clearly separated from builder stages.
- [ ] Base image digest and child platform dependencies recorded.
- [ ] Image config metadata inspected without printing secrets.
- [ ] Inventory source documented: registry, local daemon, archive, or source tree.
- [ ] Tool version, scan/analyzer mode, and UTC timestamp recorded.

### 38.2. OS Package Inventory

- [ ] Distro `ID`, `ID_LIKE`, and `VERSION_ID` identified where present.
- [ ] Package manager DB identified: dpkg/RPM/APK or confirmed absent.
- [ ] Exact binary package names and versions captured.
- [ ] Epochs, vendor revisions, and architectures included where applicable.
- [ ] Source package / vendor advisory mappings recorded where identifiable.
- [ ] APT caches never mistaken for installed packages.
- [ ] Missing package manager CLI never interpreted as zero packages.
- [ ] Manual review triggered when package DB is missing or untrusted.
- [ ] File ownership verified for native libs when needed.

### 38.3. Application Dependencies and Native Files

- [ ] Source manifests and lockfiles inspected.
- [ ] Direct and transitive dependencies distinguished.
- [ ] Installed dependencies verified inside final image rootfs.
- [ ] Bundlers, fat JARs, and repacked artifacts inspected where used.
- [ ] Python virtualenvs and interpreter paths verified.
- [ ] Node.js native addons, wheels/JNI/FFI checked where present.
- [ ] Go static modules or Rust/C/C++ linkage evaluated.
- [ ] Vendored binaries/libraries outside distro packages identified.
- [ ] Libraries known only via build/source recorded along with confidence.
- [ ] No production secrets exposed in inventory outputs.

### 38.4. SBOM and Vulnerability Policy

- [ ] SBOM matches exact final artifact digest and platform.
- [ ] SPDX/CycloneDX schema version aligns with pipeline expectations.
- [ ] Package names, versions, and PURLs/CPEs normalized per ecosystem.
- [ ] Duplicates/collisions analyzed by location/source.
- [ ] Unknown components never treated as PASS.
- [ ] Distro vendor backports accounted for during CVE triage.
- [ ] Scanner and vulnerability DB versions/timestamps retained.
- [ ] Per-platform evidence present for multi-platform indexes.
- [ ] License coverage and obligations properly reviewed.
- [ ] SBOM/scan/provenance share the same release identity.
- [ ] Signatures/trusted CI verified when required by policy.
- [ ] Re-scan cadence established for advisory DB updates even when digests stay constant.

### 38.5. Production Delivery and Incident Response

- [ ] Dockerfile base digests pinned and updated under control.
- [ ] Build pipelines inventory final images, not solely sources.
- [ ] Pod/Deployment references pinned to approved artifacts.
- [ ] Runtime image IDs observed per node/platform.
- [ ] Package/security drift monitored across artifact versions.
- [ ] Container runtimes enforce least privilege, seccomp, and network policies.
- [ ] Host kernel and container runtime CVEs have dedicated owners.
- [ ] Registry retention preserves active and rollback digests/blobs.
- [ ] Asset mapping links image digests → services/namespaces/nodes.
- [ ] Change reviews, owners, and deadlines govern remediation/exceptions.
- [ ] Runbooks exist to trace components, CVEs, and source compromises.
- [ ] Dedicated assessment exists for incomplete inventory coverage.

## 39. Review Questions with Short Answers

1. **What is component inventory?** Identifying and normalizing software components and relationships inside an artifact with clear evidence/sources.
2. **Why is a Dockerfile insufficient as an inventory?** Base images, transitive dependencies, and runtime/bundled binaries are not necessarily listed explicitly.
3. **What is a direct dependency?** A library declared directly by the project.
4. **What is a transitive dependency?** A library pulled in indirectly via another dependency.
5. **Are declared and installed always identical?** No; resolvers, builds, and runtimes can change them.
6. **Does `npm ls` on a builder prove the final image ships all those packages?** No.
7. **What is Debian/Ubuntu's package manager?** The `dpkg` database and APT frontend.
8. **Where does Alpine's package manager database usually live?** `/lib/apk/db/installed`.
9. **What does RPM NEVRA stand for?** Name, Epoch, Version, Release, Architecture.
10. **Why is distro release needed for CVE matching?** Vendor backports and fix streams differ from upstream.
11. **Are APT cache lists an installed DB?** No.
12. **Which OCI architecture usually corresponds to `apk` `aarch64`?** `arm64`.
13. **Can a `scratch` image have dependencies?** Yes, especially static/vendored code in executables.
14. **If `dpkg-query` is missing in distroless, what do you do?** Scan the filesystem externally and use build/binary evidence.
15. **What does `readelf -d` help detect?** Dynamic metadata such as `NEEDED` libraries when present.
16. **Does `readelf -d` find all static modules?** No.
17. **Why be cautious with `ldd` on unfamiliar binaries?** Potential execution/loader risks; prefer safe static analysis tools.
18. **What does `go version -m` reveal?** Embedded Go build/module metadata if retained.
19. **Does `go.sum` prove a module is linked into the final app?** No.
20. **What is `pip freeze`'s scope?** The environment of the active Python interpreter.
21. **Why does `package-lock.json` differ from an image SBOM?** Lockfiles resolve language graphs; image SBOMs also include OS/runtime/native/bundled components.
22. **Can fat JARs obscure dependency names?** Yes, especially when shaded/repackaged.
23. **Can Node/Python native addons differ between ARM64 and AMD64?** Yes, due to binary ABI/platform differences.
24. **What is PURL used for?** Standardizing package identity by ecosystem/namespace/name/version/qualifiers.
25. **Can CPE produce false positives?** Yes, especially mapping upstream vs. distro/vendor packages.
26. **Is a component name enough to adjudicate a CVE?** No; version, distro release, origin, and architecture are required.
27. **How does an SBOM differ from a vulnerability report?** An SBOM describes components; a report matches them against advisory DBs.
28. **What are SPDX and CycloneDX?** Two standard families for describing SBOMs and related metadata.
29. **Does having an SBOM guarantee an image has no malware?** No.
30. **If two scanners report different package counts, is one definitely broken?** Analyze scope/analyzers/evidence; never conclude from count alone.
31. **What does Syft primarily support?** Cataloging components and generating SBOMs for supported artifacts.
32. **What do Trivy/Grype primarily add?** Vulnerability matching and policy evidence for images/SBOMs.
33. **If a scanner cannot identify a vendor file, what status applies?** `UNKNOWN`/`MANUAL_REVIEW` per policy.
34. **Can one top-level index digest reference multiple child manifests?** Yes.
35. **Can an AMD64 SBOM validate ARM64?** Not by default.
36. **Does Docker image ID always equal manifest digest?** No; typically config vs. registry manifest/index.
37. **If a package is patched per Debian advisory while keeping an older upstream version, what do you do?** Reconcile vendor revision/advisory and scanner detection.
38. **Do builder-only packages directly enter runtime CVE inventory?** Not by default, though they remain build supply-chain dependencies.
39. **Does `RUN rm gcc` after a layer installing gcc erase prior layer bytes?** Not automatically.
40. **Why are snapshots/lockfiles important?** They help reproduce and explain dependency resolution and base changes.
41. **Does an image with a fixed digest still need re-scanning?** Yes, advisory databases evolve.
42. **Does a new CVE automatically change an image digest?** No.
43. **Does package presence in an image mean vulnerable code is reachable?** No; exploitability and deployment context are needed.
44. **Can you reduce risk merely by editing a package name in an SBOM?** No; remediate the actual artifact/software.
45. **Does `:latest` guarantee the newest image version?** No; it is a mutable tag.
46. **If you scan D1 and deploy a tag pointing to D2, does D1's report suffice?** No.
47. **If a scanner fails to download its DB, should it count as PASS?** No; `UNKNOWN`/blocked.
48. **Can an SBOM lacking an artifact digest serve reliably as a production gate?** Insufficient without trusted subject binding.
49. **Can mirroring an image to another registry change its digest?** Yes, if bytes/representations are transformed.
50. **Does rollback require only the SBOM or also image blobs?** Requires available artifacts/indexes/children/blobs and compatibility.
51. **Does running an image scanner replace Pod `securityContext`?** No; inventory never replaces runtime hardening.
52. **Are host kernel CVEs included in an image SBOM by default?** No.
53. **Basic steps for a critical CVE?** Identify component/digest/platform, verify advisory, triage impact, rebuild/patch or apply controls, retest/redeploy.
54. **Why assign owners to package findings?** To ensure accountability for updates, exception reviews, and SLA tracking.
55. **What is the central message?** Inventory **the exact final artifact, exact platform, exact sources, and sufficient coverage**, then use that evidence to manage risk.

## 40. References and Summary

Consult official sources to verify tools and schemas for **the exact versions in use**. In production, check current distro/runtime/scanner documentation rather than copying illustrative versions from this lesson as current:

- [OCI Image Specification](https://github.com/opencontainers/image-spec) — manifests, indexes, configs, and layer descriptors.
- [OCI Image Index Specification](https://github.com/opencontainers/image-spec/blob/main/image-index.md) — platform mapping for multi-architecture images.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — content-addressed registry objects and digest references.
- [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/) — builder vs. final runtime contents.
- [Docker — Multi-platform builds](https://docs.docker.com/build/building/multi-platform/) — AMD64/ARM64, builders, emulation, and cross-compilation.
- [Docker Buildx — imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/) — inspecting image indexes and child manifests.
- [Docker — Image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/) — config, ID, `RepoDigests`.
- [Debian — dpkg-query manual](https://manpages.debian.org/stable/dpkg/dpkg-query.1.en.html) — package status, versions, architecture.
- [Debian — Debian Policy, versioning](https://www.debian.org/doc/debian-policy/ch-controlfields.html#version) — epoch, upstream version, and revision.
- [RPM — Query format](https://rpm.org/docs/latest/manual/queryformat.html) — RPM database/query format, NEVRA-related metadata.
- [Alpine Linux — APK Package Manager](https://wiki.alpinelinux.org/wiki/Alpine_Package_Keeper) — APK installed packages and versioning.
- [Node.js — npm ls CLI](https://docs.npmjs.com/cli/commands/npm-ls/) — installed dependency tree.
- [Python — pip list](https://pip.pypa.io/en/stable/cli/pip_list/) — installed distributions in environment.
- [Python — pip inspect](https://pip.pypa.io/en/stable/cli/pip_inspect/) — Python environment metadata.
- [Maven Dependency Plugin](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html) — Maven dependency tree.
- [Gradle — Inspecting dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html) — runtime dependency graph.
- [Go — Modules reference](https://go.dev/ref/mod) — module graph, sums, and version selection.
- [Go — go version -m](https://pkg.go.dev/cmd/go#hdr-Print_Go_version) — embedded Go binary build info.
- [Cargo — Cargo metadata](https://doc.rust-lang.org/cargo/commands/cargo-metadata.html) — Rust package graph metadata.
- [Package URL Specification](https://github.com/package-url/purl-spec) — PURL identifiers.
- [CPE Naming Specification](https://nvlpubs.nist.gov/nistpubs/Legacy/IR/nistir7695.pdf) — product naming (exercise caution when matching ecosystems).
- [SPDX Specification](https://spdx.dev/specifications/) — SBOM metadata, packages, and relationships.
- [CycloneDX Specification](https://cyclonedx.org/specification/overview/) — BOM components/dependency inventory.
- [Anchore Syft](https://github.com/anchore/syft) — package inventory and SBOM generation.
- [Anchore Grype](https://github.com/anchore/grype) — vulnerability analysis from images/SBOMs.
- [Trivy Documentation](https://trivy.dev/latest/docs/) — image vulnerability/SBOM scanning per mode.
- [NIST National Vulnerability Database](https://nvd.nist.gov/) — CVE reference data; does not replace distro vendor advisories.
- [OSV.dev](https://osv.dev/) — vulnerability database for OSS ecosystems.
- [SLSA Framework](https://slsa.dev/) — build provenance and supply-chain assurance.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final) — container security across build/runtime.

### 40.1. Mental Model to Keep

```text
SOURCE: dependency manifests + lockfiles + compiler/builder inputs
   ↓
BUILD: base image digest + OS packages + transitive dependencies
   ↓
FINAL OCI IMAGE: manifest/index digest + rootfs + binary/config
   ↓
INVENTORY: OS packages + language packages + native/static/vendor libs
   ↓
SBOM: identifiers, versions, relationships, location and platform
   ↓
ASSESS: CVE/vendor patch status + license + policy coverage
   ↓
PROMOTE: test/scan/attest/sign exact artifact digest
   ↓
RUNTIME: observe deployed digest, drift, patch needs and IR scope
```

### 40.2. Three Core Principles

**First, inventory what is actually deployed.** Source dependency graphs, builder toolchains, and final image rootfs all matter, yet cannot substitute for one another. Production vulnerability assessments must bind to the approved final image digest and platform.

**Second, never turn missing data into a safe result.** A distroless image lacking a dpkg DB, a static Go binary lacking linked `.so` files, or a scanner seeing only AMD64 **never implies** zero other dependencies or CVEs. Use multiple evidence sources and explicit `UNKNOWN`/`MANUAL_REVIEW` states.

**Third, inventory is a continuous process.** Whenever dependencies change or new CVEs/advisories emerge, reconcile running SBOMs/digests, patch base or app layers cleanly, rebuild, scan, test, verify provenance, and track rollouts.

**Conclusion:** inventorying OS packages and application libraries goes far beyond running `dpkg-query`, `rpm -qa`, or `apk info` and saving a list. The full discipline is **identify the exact artifact → discover and normalize OS packages, application libraries, native/static/vendor components → record sources/coverage and platforms → build a traceable SBOM → match CVEs/licenses in vendor context → bind CI/CD and deployments by digest → continuously monitor, patch, and respond to incidents**. This shifts `DEVSECOPS_CONTAINER_SECURITY` from "guessing what an image holds" to governing container supply chains with auditable evidence.
