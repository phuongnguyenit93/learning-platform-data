# Trade-Offs Between Image Size, Compatibility, and Operations

> **Lesson Scope:** **Image Design** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module. Learners develop container security thinking spanning image design and build, vulnerability scanning and SBOMs, registry protection, Linux privilege restriction, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response. This lesson focuses on **selecting and optimizing container images**: eliminating unnecessary data while keeping workloads functional, patchable, observable, and recoverable.

**A smaller image is not automatically the safest image.** Removing shells, package managers, libraries, and system data can curb certain post-exploitation opportunities, yet it can also break DNS resolution, break TLS validation, break native dependencies, or leave responders without inspection tools. Conversely, full images simplify debugging yet carry excess executables, packages, and code that increase distribution, scanning, and patching overhead.

Sound DevSecOps decisions balance at least **three axes: size — compatibility — operability**, without weakening source trust, patching discipline, or least privilege.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **compressed transfer size**, **uncompressed image size**, **actual host disk footprint**, and **delta downloaded when caches exist**.
2. Compare general-purpose, `slim`, Alpine/musl, distroless, and `scratch` base images by risk, runtime dependencies, and operational needs instead of MB alone.
3. Design multi-stage builds to exclude compilers, package managers, and test artifacts from runtime images; understand limits of layer and cache optimizations.
4. Detect compatibility differences: glibc/musl, shared libraries, Python wheels, Node native add-ons, Java/.NET runtimes, CA certificates, timezone/locale, and CPU architecture.
5. Connect image selection with non-root UIDs, read-only filesystems, secrets, SBOMs, CVE scanning, provenance, registry trust, and digest update workflows.
6. Design reproducible benchmarks for cold pulls, startup, memory/CPU, debuggability, rollback, and evidence-backed image selection workflows.

## 2. Real-World Problem: Is Shrinking from 350 MB to 20 MB Always Better?

A team maintains `orders-api`, an HTTP API calling a payment backend over HTTPS. It parses JSON, writes temp files, logs to stdout, and runs on Kubernetes. The team evaluates four candidates:

| Hypothetical Candidate | Goal | Expected Benefit | Questions to Verify |
|---|---|---|---|
| A: Full Linux/Python or Node image | Maximum compatibility with familiar tools/dependencies | Easy setup/debugging, fast initial build | How many executables and packages are actually needed at runtime? |
| B: `slim` base in same ecosystem | Keep familiar ABI while trimming packages | Smaller size and fewer packages | Are needed libraries, timezones, or fonts still present? |
| C: Smaller Alpine base | Shrink base image and footprint | Potentially less data to transfer | Do native modules support **musl**, or do they require **glibc**? |
| D: Distroless or `scratch` | Keep minimal runtime only | Removes many abusable utilities | Are CA, DNS, shared libs, observability, debugging, and patching covered? |

If A has a large registry transfer size yet is already cached across 95% of nodes, switching to D may **barely improve normal rollout cold pulls**. If D lacks a CA trust store or a binary misses a library, TLS or startup fails on deploy. If D prevents `kubectl exec -- sh`, the team must have logs/metrics/traces and separate debug-image workflows ready.

**No candidate wins before measurement.** Here, success means the API runs correctly on all supported platforms, protects secrets, patches promptly, meets startup SLOs, emits sufficient telemetry, and rolls back cleanly during incidents.

## 3. Understanding OCI Images Before Optimizing

### 3.1. An Image Is Not a Single ZIP File

Modern OCI container images typically comprise:

- **Manifest**: references the image configuration and layers.
- **Image configuration**: metadata, environment, entrypoint, working directory, user, and rootfs diff IDs.
- **Layers**: ordered filesystem changes, typically distributed as compressed blobs.
- **Image index/manifest list**: can point to distinct manifests for `linux/amd64`, `linux/arm64`, and other platforms.
- **Referrers/attestations** as supported by the registry ecosystem: signatures, SBOMs, and provenance bound to images/digests.

~~~mermaid
flowchart TD
    A["Image reference: repo@sha256:digest"] --> B{"Manifest or OCI index?"}
    B --> C["Platform: linux/amd64 manifest"]
    B --> D["Platform: linux/arm64 manifest"]
    C --> E["Config: USER, ENTRYPOINT, Env, RootFS"]
    C --> F["Layer 1: base filesystem"]
    C --> G["Layer 2: runtime dependencies"]
    C --> H["Layer 3: application"]
    D --> I["Platform-specific layers/config"]
    J["SBOM, signature, provenance"] -. "Bind/reconcile digest" .-> A
~~~

The **digest** identifies referenced content under distribution standards, yet distinguish an **OCI multi-architecture index** digest from a **per-platform manifest** digest. A tag like `orders-api:latest` is mutable; `image@sha256:...` fixes the referenced content, though it **does not auto-apply patches** when upstream bases change.

### 3.2. Adding Then Deleting in Layers Does Not Mean Data Never Existed

Problematic example:

~~~dockerfile
FROM debian:bookworm
RUN apt-get update && apt-get install -y build-essential
RUN rm -rf /usr/bin/gcc /usr/bin/g++
~~~

A command in a later layer hides files from the final merged filesystem, yet **bytes in the earlier layer remain part of the distributed image history/blobs**. Likewise, copying a secret and deleting it in a later layer leaves it recoverable from prior layers or metadata.

Proper practice is **never placing secrets in any layer** and using **multi-stage builds** so compilers/test tools stay in build stages while only required artifacts enter the runtime stage.

### 3.3. Build Cache and Runtime Image Are Distinct Objects

Caches exist to **accelerate builds**, whereas runtime images are artifacts **pushed, pulled, and executed**. A build cache can be huge even when the final runtime image is tiny. Conversely, clearing build caches does not shrink an image that already baked large layers.

Govern all three:

1. Data inside the **final image** and distributed layers.
2. Data inside **build caches/CI workspaces**, which can hold sensitive artifacts or consume disk.
3. Data inside **registry/host caches** after pulls/deployments.

Never treat build caches as long-term secret stores, and never wipe active runtime storage blindly to "optimize images."

## 4. Four Size Metrics Often Conflated

| Metric | Meaning | What Cannot Be Inferred |
|---|---|---|
| **Compressed transfer size** | Total compressed layer/blob bytes transferred in a specific pull | Not uncompressed size; not always bytes downloaded when caches exist |
| **Uncompressed/virtual image size** | Decompressed layer size as calculated by tools/runtimes | Not true disk usage due to layer deduplication, snapshotters, and metadata |
| **Physical disk footprint** | Host disk/inodes consumed by content stores, snapshots, writable layers, logs | Cannot simply sum listed image sizes to get real disk usage |
| **Build context/cache size** | Data sent to builder and caches generated during build | Not necessarily included in the final image |

**Illustrative example:** an image has 45 MB of compressed layers and 125 MB uncompressed size, yet the node already caches 40 MB of shared compressed blobs from another image. Incremental download on that pull may be far below 45 MB. When multiple containers share layers, disk is shared; writable layers, logs, and volumes add disk usage beyond image size.

### 4.1. Cold Pull vs. Warm Pull

- **Cold pull**: node lacks required blobs; affected by compressed size, blob count, registry latency, bandwidth, auth, and decompression speed.
- **Warm pull**: some/all blobs already sit in the content store; can be dramatically faster even for metadata-reported "large" images.
- **Application cold start**: also includes container creation, mounts, runtime initialization, JIT/class loading, migrations, DNS/TLS, and readiness—not pull alone.

Never claim "cutting image size by 50% cuts startup latency by 50%." Measure each stage under realistic network and node conditions.

### 4.2. Image Size and Layer Count

Fewer layers are **not automatically** better in all situations. Shared layers improve caching; squashing everything into one layer destroys reuse and forces downloading one huge blob on tiny code edits.

A good practice is **splitting layers by change frequency**: stable base/dependencies first, fast-changing application artifacts last. In Dockerfiles, copying dependency manifests before source code improves dependency caching, provided it **does not break reproducibility or source security rules**.

## 5. Three Trade-Off Axes and Additional Criteria

### 5.1. Size

Smaller size can reduce:

- Network transfer costs for new layers and scale-out times in low-cache environments.
- Registry/cache storage and part of node disk/inode usage.
- Count of **unneeded** packages, executables, and libraries inside runtime images.

Yet benefits depend on layer sharing, compression settings, filesystems/snapshotters, networks, build cadence, and caching. Shaving 30 MB of packages at the cost of compatibility or recovery tools is not worthwhile optimization.

### 5.2. Compatibility

Check at least:

- **CPU architecture and ABI**: `amd64`, `arm64`, specific instruction sets, binary formats.
- **libc**: `glibc` vs. `musl`; native extensions and DNS/user/group resolution.
- **Dynamic shared libraries**: OpenSSL/libcrypto, ICU, libstdc++, libgcc, NSS, fonts, and app-needed native libs.
- **Runtime data**: CA certificates, timezone database, locales, templates, MIME types.
- **Language runtime**: Python/Node/JVM/.NET interpreters and modules present in final stage.
- **Environment compatibility**: non-root UID, read-only rootfs, `/tmp`, storage volumes, Kubernetes probes, and signal handling.

Compatibility means more than "container started": an app may serve basic HTTP while failing date parsing, TLS checks, LDAP auth, or rare charset file handling.

### 5.3. Operability

- Does the vendor patch and publish new releases on schedule?
- Can teams retrieve logs, metrics, traces, and error details without a shell inside production containers?
- When a library vulnerability drops, can the team rebuild/push/roll out fast enough?
- Are approved debugging paths available (ephemeral debug containers, staging replicas, safe core dumps, tracing)?
- Does the image support non-root, least privilege, read-only rootfs, healthchecks, and graceful shutdown?
- Can signatures, SBOMs, provenance, and digests be verified for exact platforms?

**Good decisions fit the operations team's capabilities**, not just look tidy in a benchmark table.

## 6. Comparing Common Base Image Families

| Type | Illustrative Examples | Strengths | What Must Be Verified |
|---|---|---|---|
| General-purpose Linux | Debian/Ubuntu/RHEL-based runtime images | Broad library and tool compatibility; easy debugging | Excess packages/executables, size, patch cadence |
| `slim`/minimal variants | Debian slim, UBI minimal, runtime-specific slim | Familiar ABI, fewer unneeded general utilities | Missing packages/CAs/locales/fonts or build tools implicitly assumed |
| Alpine | musl-based Alpine base | Typically small, lightweight package manager | Native dependencies needing glibc; wheels/native binaries and libc quirks |
| Distroless | Runtime images lacking typical shells/package managers | Narrow runtime footprint, fewer abusable tools | Harder direct debugging; verify runtime libs, certs, UID, and base patches |
| `scratch` | Empty base | Virtually no default OS filesystem | Suits only self-supplied **all-inclusive** file sets, usually static binaries plus select runtime data |
| Vendor-supported runtimes | UBI, .NET runtime, Java runtime, or vendor distroless | Support matrices/security advisories and ecosystem consistency | Licensing, FIPS/compliance, update latency, and vendor platform support |

Product names are illustrative, **not security rankings**. A regularly patched, scannable, stable `slim` image can outperform a homemade `scratch` image missing CAs, weak on observability, and lacking rebuild schedules.

### 6.1. Full Images: When Are They Worth Keeping?

Useful when workloads have heavy dynamic dependencies or require host-equivalent troubleshooting tools in **staging**. Even so, familiarity with `apt`/`bash` does not justify leaving compilers, editors, `curl`, `git`, package managers, and full package databases in production runtime images.

Ask: is that tool **actually invoked by the application in production**, or only for build/debug? If build-only, move to the build stage; if debug-only, maintain a **separate debug image**.

### 6.2. Slim: Often a Practical Balance

For apps using native modules/glibc, `slim` variants of the same distro/runtime trim packages while keeping familiar binary ecosystems. Still, slim does not automatically eliminate all CVEs and may omit `ping`/`ps`/`bash` or needed CAs/tzdata/locales.

Run full integration tests (TLS, DNS, file I/O, encoding, signals, timezones) rather than unit tests on the builder image alone.

### 6.3. Alpine/musl: Small Yet Carries Switching Costs

Alpine uses **musl libc**, whereas many binaries/wheels target **glibc**. A native package may:

- Lack prebuilt Alpine/musl wheels and force compiling from source.
- Require system libraries or compilers absent from runtime.
- Behave differently in DNS/NSS, locales, threading, memory allocation, or error handling depending on dependencies.
- Receive varying support across SDK, JDK, APM agent, and crypto library vendors.

A smaller base image can make the **build stage larger and slower** from compiling native dependencies. Never fix issues by randomly copying glibc libraries into Alpine or disabling TLS validation.

### 6.4. Distroless: No Shell Does Not Mean Unexploitable

Distroless intentionally retains only necessary runtime files, omitting shells and package managers. Blocking `kubectl exec -- /bin/sh` curbs some post-exploitation options, yet the **application process** can still be exploited, make syscalls, reach networks, and read secrets within its privileges.

Distroless requires:

1. Separate build stages copying only runtime artifacts and exact libs.
2. **Exec-form** entrypoints without expecting a shell.
3. Prebuilt logging/tracing/metrics; debugging via replicas or RBAC-controlled ephemeral containers.
4. Processes updating **base images and artifacts**, never expecting `apt upgrade` inside running containers.
5. Scanners/SBOM tools supporting the chosen base's packaging and package metadata; absent reports do not equal zero CVEs.

### 6.5. `scratch`: Absolute Minimalism Means Maximum Responsibility

`FROM scratch` yields an empty final filesystem. It has no shell, dynamic linker, libc, CA certificates, timezone data, or user database unless the builder **copies them in**. A Go binary built with `CGO_ENABLED=0` may run, yet test all functional paths: TLS, DNS, timezones, user lookups, and config files.

Even binaries reported "static" by tools require verifying real dependencies and app behavior. For apps needing glibc dynamic libraries, native modules, or external helper binaries, `scratch` is rarely simple.

## 7. ABI and Native Library Compatibility: The #1 Cause of Failed Optimization

### 7.1. glibc, musl, and Dynamic Loaders

A dynamic Linux executable may require:

- A dynamic interpreter like `/lib64/ld-linux-x86-64.so.2` or platform-specific path.
- Shared libraries via `DT_NEEDED`: `libc.so.6`, `libstdc++.so.6`, `libssl.so.*`, etc.
- Matching symbol/ABI versions from the build environment.

If a library or interpreter is missing, the error may say `No such file or directory` **even though the executable exists**: the ELF-embedded dynamic loader/interpreter is absent from the image.

### 7.2. Safe Inspection Tools in Build/Staging

For **known, trusted artifacts**:

~~~bash
# Inspect ELF format/architecture.
file /out/orders-api

# List ELF dynamic dependencies/interpreter if present.
readelf -h /out/orders-api
readelf -l /out/orders-api
readelf -d /out/orders-api
~~~

`readelf` reads binary metadata without running the program. `ldd` works on trusted executables in controlled environments, yet **never run `ldd` on untrusted executables** because on some setups/ELFs it can execute code. For untrusted artifacts, use static inspection inside isolated sandboxes.

`file`/`readelf` belong in **builder/debug environments**, not installed inside final distroless/scratch images.

### 7.3. Python Wheels

Python packages with native extensions can ship `manylinux` wheels for glibc or `musllinux` wheels for musl. Switching from `python:...-slim` to Alpine:

- Previously selected wheels may no longer apply.
- Pipelines may fall back from prebuilt wheels to compiling from source at build time.
- Native extensions may need `libpq`, `libxml2`, `libssl`, or other runtime shared libraries.

**Never copy a virtualenv from an Alpine builder into a Debian final image** (or vice versa) expecting native extensions to run cleanly. Builder and final stages must share compatible Python version, architecture, ABI, and shared libs.

### 7.4. Node.js and Native Add-Ons

Pure JavaScript apps move across bases easily compared to apps using N-API/native binary addons. An npm package's `postinstall` script may fetch prebuilt binaries matching libc/architecture or compile from source. Evaluate:

- Node version and runtime support policy.
- ABI/N-API/native modules and platform prebuilts.
- Shared object libraries, font/image processing, browser automation dependencies.
- Package install scripts and network permissions during builds.

Never treat `npm ci --omit=dev` as proof no build code/tools remain: "production" dependencies can pull binaries, scripts, or high-privilege packages. Maintain SBOMs and inspect the actual filesystem.

### 7.5. Java, .NET, and Enterprise SDKs

- **Java:** JRE/runtime is smaller than JDK; `jlink` builds minimal modular runtimes, yet check TLS, reflection, charsets, locales, monitoring, security providers, native agents, CAs, and timezones.
- **.NET:** runtime/deps/trim/AOT options vary by framework; trimming can affect reflection/dynamic loading, native ABIs, and diagnostic tools.
- **Go/Rust/C/C++:** static linking supports `scratch`/distroless, yet TLS trust, DNS, CGO, plugins, FIPS/crypto compliance, and native libs still require testing.

**No single language always produces the smallest, safest image.** Software architecture, dependencies, and organizational requirements outweigh a base image size figure.

## 8. Runtime Data Frequently Overlooked

| Component | Symptoms When Missing | How to Verify |
|---|---|---|
| CA certificates/trust store | HTTPS/mTLS fails verification, untrusted issuer | Test against approved endpoint/CA, check trust bundle and expiry |
| Timezone database | Wrong timezones, time conversion errors | Test `UTC` and business timezones, including DST transitions |
| Locale/charset | Sorting/collation/Unicode errors or bad date/number formatting | Test multilingual data, charsets, and native library locales |
| DNS resolver/NSS | Host/service resolution fails or user/group lookups break | Test DNS inside Pod namespace; check `/etc/resolv.conf`/`nsswitch.conf` if needed |
| Shared libraries | "not found", "version GLIBC_x not found", linker failure | Inspect ELF and runtime libs in final image |
| User/group metadata | Username fails to resolve despite numeric UID running | Verify whether app truly needs `/etc/passwd`/`/etc/group` |
| Fonts/templates/assets | PDFs/images render differently, missing files | Integration tests comparing output with fixtures |
| Writable temp/cache | `EROFS`/`EACCES`, temp files fail | Test `/tmp` and volumes under non-root permissions |
| Signal handling/PID 1 | Slow shutdowns, SIGTERM ignored | Test termination/rolling updates, exec-form entrypoints |
| Healthcheck/debug | Pod running yet unready, missing logs | Test startup/readiness/liveness, metrics, error logs |

### 8.1. DNS and TLS Tests Are Mandatory

Demo apps returning `hello world` never catch CA or resolver omissions. For tiny images, run integration tests that:

1. Call an internal service via target-environment DNS (where authorized).
2. Call a test HTTPS endpoint with a valid CA.
3. Verify an endpoint using an untrusted cert **is rejected**; never pass `-k`/`--insecure` to mask failures.
4. Test certificate rotation/trust-bundle updates per operational procedures.

### 8.2. PID 1, Signals, and Shell Form

A Dockerfile can use:

~~~dockerfile
# Prefer exec form so the app process receives signals directly.
ENTRYPOINT ["/app/orders-api"]
~~~

Compared with:

~~~dockerfile
# Shell form depends on /bin/sh and can interfere with signal delivery.
ENTRYPOINT /app/orders-api
~~~

Distroless/`scratch` images usually lack shells, breaking shell form. Even with exec form, the application must still **handle SIGTERM, stop accepting requests, flush buffers, and reap children if needed**. Kubernetes manages graceful termination via grace periods and signals to PID 1; never assume a lean image shuts down cleanly on its own.

## 9. Multi-Stage Builds: Separating Toolchains from Runtime

### 9.1. Principle

Multi-stage builds use one or more `FROM` stages for building/testing and a separate `FROM` for runtime. Only files transferred via `COPY --from=...` and commands in the runtime stage enter the final image filesystem.

~~~mermaid
flowchart LR
    S["Source + lockfiles"] --> B["Build stage: compiler, SDK, tests"]
    B --> T{"Artifacts pass tests?"}
    T -->|"No"| X["Build fails"]
    T -->|"Yes"| A["Tested executable / runtime deps"]
    A --> R["Runtime stage: small base + non-root"]
    R --> Q["SBOM + scan + provenance"]
    Q --> P["Push to registry by digest"]
~~~

Key rule: **never install compilers into final runtime images** unless genuinely needed. Still, CI build caches/runners hold toolchains, sources, and artifacts, so CI pipelines need isolation, network controls, secret management, and controlled cache cleanup.

### 9.2. Go Example: SDK Builder, Distroless Final

This example illustrates structure, **not final production tags/versions**. At release time, pick currently supported versions, pin base digests per policy, and verify target platforms:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM golang:1.25-bookworm AS build

ARG TARGETOS
ARG TARGETARCH
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .

# Suitable only if the app and dependencies build cleanly with CGO disabled.
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -o /out/orders-api ./cmd/orders-api

FROM gcr.io/distroless/static-debian12:nonroot
WORKDIR /
COPY --from=build /out/orders-api /orders-api
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/orders-api"]
~~~

**Why does this help?**

- SDK/Go compiler and source build tools stay out of the final stage.
- Final image runs as a numeric non-root UID, independent of an `app` entry in `/etc/passwd`.
- Binary is copied with runtime stage default ownership (usually root), while the UID 65532 process needs only read/execute rights and cannot overwrite its own code.
- `TARGETOS`/`TARGETARCH` support per-target builds when builder and dependencies allow.

**What to verify before production:**

1. Is `CGO_ENABLED=0` valid across all dependencies? If CGO/native libs are needed, static bases can fail.
2. Is the binary ELF for the exact architecture with no unexpected dynamic dependencies?
3. Does the final image carry needed CA/trust/timezone data, or is the app configured accordingly?
4. Can UID 65532 read configs/secrets and write to runtime-mounted volumes/tmpfs? Never make rootfs writable just to bypass permissions.
5. Are HTTPS, DNS, graceful shutdown, logs/metrics/traces, and probes tested?
6. `golang:1.25-bookworm` and the distroless base here are **illustrative tags**; verify active patches and supported platforms on build day.

### 9.3. What If Using `scratch` Instead of Distroless?

Another minimal example:

~~~dockerfile
FROM scratch
COPY --from=build /out/orders-api /orders-api
USER 10001:10001
ENTRYPOINT ["/orders-api"]
~~~

Runs only if the binary needs no missing linker/shared libraries and all required runtime files are supplied. **Do not treat it as an automatic drop-in replacement** for distroless: missing CAs break TLS; missing timezone data breaks time logic. Test everything on the actual final image.

### 9.4. Multi-Stage Alone Does Not Guarantee Zero Secret Leaks

If a secret entered source/context, `ARG`/`ENV`, or an artifact copied to runtime, multi-stage **will not erase** the trace automatically. You must:

- Keep secrets out of the build context; maintain an accurate `.dockerignore`.
- Never commit secrets to the repository.
- Use BuildKit secret/SSH mounts where supported by builder and workflow.
- Inspect logs, provenance, exported caches, artifacts, and image config.
- Revoke/rotate any credential found exposed—never just rebuild.

## 10. Python Example: Keeping Builder and Runtime ABIs Aligned

A multi-stage pattern to omit compilers while staying on the glibc ecosystem:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim-bookworm AS wheels
WORKDIR /build
COPY requirements.txt .
RUN python -m pip wheel --no-cache-dir \
    --wheel-dir /wheels -r requirements.txt

FROM python:3.13-slim-bookworm AS runtime
ENV PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
# BuildKit bind-mounts wheel artifacts from prior stage without adding a layer.
RUN --mount=type=bind,from=wheels,source=/wheels,target=/wheels,ro \
    python -m pip install --no-cache-dir --no-index \
      --find-links=/wheels -r requirements.txt
COPY . /app
USER 10001:10001
EXPOSE 8080
CMD ["python", "-m", "app"]
~~~

**Important caveats:**

- Assumes a Python app with module `app` and `requirements.txt`; adapt to real project layout.
- Pin/lock dependencies, verify package hashes/provenance per policy, and check build repeatability.
- Native wheels may still require runtime shared libraries absent from `python:...-slim`; `pip install` succeeding does not prove imports/execution succeed.
- Builder and final use the same Python/base line to prevent ABI drift; production should pin digests and maintain tag/digest update workflows.
- `RUN --mount=type=bind,from=wheels` requires compatible BuildKit/Dockerfile frontend: wheels are mounted only during install and **never baked as a wheel-cache layer** inside the final image. Using `COPY --from=wheels /wheels /wheels` and deleting later could leave wheel bytes in the prior layer.
- `COPY .` can pull unwanted files into the final image. Use `.dockerignore`, or better yet explicit `COPY` allowlists of needed directories/files.
- Source files keep default ownership (usually root), un-writable by the app UID; isolate writable data directories and grant permissions on corresponding volumes/mounts.
- If building packages requires compilers/system headers in the builder, install those packages **only in the builder stage**, never in final.
- If native wheels need runtime libraries, install exact runtime libs in final from trusted repos and re-scan.

### 10.1. When Not to Force Python into Distroless/Scratch

Python apps need an interpreter, stdlib, extension modules, SSL/native libs, and runtime assets. Forcing `scratch` without complete custom packaging easily yields "a few MB image that crashes." Well-supported `slim` or Python distroless images balance size, patching, and operability far better.

## 11. Truly Optimal Dockerfiles: Build Hygiene and Security Together

### 11.1. Copy Only Needed Files

Illustrative `.dockerignore`:

~~~dockerignore
.git
.venv
node_modules
__pycache__
*.pyc
.env
.env.*
*.pem
*.key
test-results
coverage
dist
tmp
~~~

**Note:** this is a starting suggestion, not a verbatim template for every project. If a build legitimately needs a **public** cert file or a pipeline-generated `dist` directory, adjust the rules and verify contents. `.dockerignore` does not replace secret scanning, and committed keys still require **revocation/rotation**.

Prefer **`COPY` allowlists** where possible instead of chasing blacklists after unwanted files leak in.

### 11.2. Install Scoped Packages and Clean Caches in One Step

Debian-based runtime example when system libraries are genuinely needed:

~~~dockerfile
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/*
~~~

Combining installation and cleaning `/var/lib/apt/lists` in one `RUN` prevents leaving cache metadata in earlier layers. This is not an absolute security control: installed packages remain present and need patches, and `apt-get install` depends on repo sources and versions.

**Never delete package databases just to make scanners "report zero CVEs."** Stripping metadata blinds scanners while leaving vulnerable executables/libraries intact. Address real CVEs and build pre/post-build SBOMs.

### 11.3. Use Lockfiles Instead of Open-Ended Build Networks

For JavaScript, Python, Go, or Java:

- Lock dependencies and verify sources and hashes where tools support them.
- Control who/what runs install scripts/hooks in CI.
- Use controlled internal registries/proxies with read-only permissions where feasible.
- Record builder, toolchain, and base image digest provenance.
- Never run `curl | sh` from arbitrary URLs in Dockerfiles.

Rebuilding an image cleanly three months later matters as much as today's image size: builds tied to shifting URLs and tags may become un-reproducible during investigations.

### 11.4. BuildKit Secrets

When a build needs access to a private dependency registry, use BuildKit secret mounts:

~~~dockerfile
# syntax=docker/dockerfile:1
# Syntax example: secret mount exists only for this RUN step.
RUN --mount=type=secret,id=package_token \
    test -s /run/secrets/package_token \
    && ./scripts/fetch-private-dependencies.sh \
        /run/secrets/package_token
~~~

Requires a project-supplied script, BuildKit support, and policy approval. **Mandatory condition:** the script must not print the token to logs, write it to artifacts/caches/image layers, or embed it in metadata-logged URLs. Secret mounts avoid `ARG`/`ENV` leaks, yet **cannot stop build commands from intentionally writing or exfiltrating secrets**.

## 12. Multi-Platform Images: Optimization Must Match Architectures

### 12.1. AMD64 and ARM64 Are Not Automatically Identical Images

Go/Rust/Python/Node apps may run on both `linux/amd64` and `linux/arm64`, yet:

- Binaries/native wheels are platform-specific.
- Base images may not publish all platforms.
- TLS/crypto instructions, CPU features, and dependencies can differ.
- Image indexes reference different per-platform manifests/layers with different sizes.

An image measured at "25 MB" on amd64 may differ in size or not exist at all for arm64.

### 12.2. Buildx Multi-Platform Example

Once the pipeline has configured builders, registries, and push permissions:

~~~bash
# Syntax illustration only. Substitute approved CI repository/tag.
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.invalid/team/orders-api:release-candidate \
  --push .
~~~

This command **builds/pushes real artifacts**, so never run it carelessly against production repos. In CI, sign/record provenance and verify digests of both the **index** and each platform manifest; run real integration tests or validated emulation acknowledging its limits.

### 12.3. Test on Real Hardware When Native Code Exists

QEMU/binfmt emulation can build/test some binaries yet cannot fully replace testing on real nodes, especially for performance, kernel features, and instruction sets. If workloads target ARM64, maintain at least one real ARM64 test channel or organization-approved validation path.

**Never declare a multi-arch image safe** merely because `buildx --push` succeeded. Run scans/SBOMs, smoke/integration tests, and runtime policies across all published platforms.

## 13. Operating Images Without Shells or Package Managers

### 13.1. What Changes During Incident Response?

With full runtime images, operators often `exec` a shell and run `ps`, `curl`, `ls`. With distroless/scratch:

- `kubectl exec -- sh` fails because **`/bin/sh` does not exist**, not because the Pod died.
- You cannot `apt install` tools inside running containers to debug.
- Monitoring systems expecting in-image agents must shift to external telemetry.
- "Manual live patching" inside running containers causes drift and breaks reproducibility.

### 13.2. Controlled Observability Options

1. **Structured logs:** app logs events, correlation IDs, and contextual errors while redacting tokens/secrets.
2. **Metrics/tracing:** endpoints or instrumentation exposing connection errors, memory, request latency, startup.
3. **Kubernetes ephemeral debug containers** where cluster version and RBAC/policy allow; debugging tools live in a **separate approved image**, never production images.
4. **Staging reproduction:** run the exact image digest and matching runtime config in an isolated debug environment.
5. **Node/runtime telemetry:** Kubelet/CRI logs, Events, eBPF/EDR per policy, avoiding default `hostPath`/`privileged` modes.

Ephemeral containers **do not automatically see all target filesystems/processes**; visibility depends on namespace sharing, process targeting, runtime support, and security context. Never create `privileged` debug Pods mounting host rootfs just because apps lack shells.

### 13.3. Shell-Less Diagnostic Workflow Example

On a cluster with Pod read permissions:

~~~bash
# Inspect Pod and container states/events.
kubectl get pod orders-api -n demo -o wide
kubectl describe pod orders-api -n demo

# Read application logs, selecting container and --previous as needed.
kubectl logs orders-api -n demo -c app --tail=200

# Do not run Pod-mutating commands without authorization and playbook.
~~~

When using `kubectl debug` to attach ephemeral containers, follow RBAC/admission, debug image trust, Pod data sensitivity, and incident playbooks. Never turn debug exceptions into permanent privileges.

## 14. Do Minimal Images Actually Reduce Vulnerabilities?

### 14.1. Attack-Surface Reduction Is Real, Yet Does Not Erase CVEs

Removing shells, compilers, unneeded packages, and unused libraries reduces:

- Executable code paths available for exploitation.
- "Living off the land" utilities ready post-compromise.
- Package inventory, patching, and triage volume.

However, smaller images **do not fix application or kernel bugs**. A single exploitable library in a 10 MB image remains critical. Conversely, a larger base image that patches quickly and prevents apps from invoking unneeded tools can carry lower residual risk.

### 14.2. CVE Scanning Needs Context

| Scan Scenario | Reasonable Interpretation | What Cannot Be Concluded |
|---|---|---|
| Image A has 200 packages, many CVEs, yet unreachable | Triage by severity, exploitability, patch status, and exposure | Cannot assume every CVE is exploitable |
| Image B has 25 packages, one CVE in an untrusted-input parser | Potentially significant risk despite low package count | Cannot assume "few CVEs = safe" |
| Distroless lacks package metadata, scanner reports very few CVEs | Potential coverage gap across data sources | Cannot assume binaries/libraries have zero vulnerabilities |
| Image pinned by digest yet un-rebuilt for 9 months | Good point-in-time repeatability, yet likely missing patches | Digest pinning is not a patching mechanism |

**Practical rule:** evaluate CVEs by package/version, real impact, reachability, patch status, evidence-backed VEX/exceptions, and remediation deadlines. Never "turn dashboards green" by stripping package metadata or skipping OS-layer scans.

### 14.3. SBOMs and Provenance for Final Runtime Images

SBOMs (SPDX/CycloneDX) capture OS packages, language dependencies, and tool-detected components. With multi-stage builds:

- **Builder SBOMs** help audit toolchains and provenance.
- **Final runtime image SBOMs** provide key evidence of what actually ships.
- Statically linked executables/copied binaries may need inspection methods beyond package manager databases.
- For multi-platform images, maintain per-platform SBOMs or metadata bound precisely to each platform digest.

An image signature proves an identity/key endorsed the object per trust policy; it **does not prove code has zero CVEs**. Provenance traces builds, while CVE scanning and runtime controls manage other risk planes.

### 14.4. Patch Cadence Matters More Than Point-in-Time Size

Organizations must track:

1. Does the base image publisher issue security patches and advisories?
2. Does the build **pin base digests** and automate digest-update PRs upon advisories?
3. Do language dependencies have lockfiles, SBOMs, and clean rebuild paths?
4. Are rollout SLAs and application state rollbacks defined if a new image fails?
5. Can nodes pull new digests, and does admission verify provenance/signatures?

Never patch CVEs by running `apt upgrade` inside running production containers: that drifts from reviewed images, vanishes on recreation, and breaks auditability. Rebuild from controlled sources and roll out cleanly.

## 15. Non-Root, Read-Only Filesystems, and File Ownership in Images

An image with few packages that defaults to UID 0 and a broadly writable filesystem still amplifies impact upon compromise.

### 15.1. Setting Explicit UID/GID

Example:

~~~dockerfile
WORKDIR /app
COPY ./dist/ /app/
USER 10001:10001
ENTRYPOINT ["/app/orders-api"]
~~~

Verify executables have proper execute bits and require no runtime root privileges. Here application files retain default image ownership (typically root) so the app UID **cannot overwrite its own code**; grant write permissions only on dedicated business-data volumes. Numeric UIDs integrate cleanly with Kubernetes, yet **do not auto-grant volume permissions**: mounted volumes with different owners/groups can still deny writes.

### 15.2. Separating Three File Zones

| Zone | Desired Permissions | Examples |
|---|---|---|
| Code/binaries and libraries | Read/execute only, un-writable by app | `/app/orders-api`, `/usr/lib/...` |
| Config/secrets | Read-only by app as needed, identity-scoped | `/etc/orders/config.yaml`, Secret volume |
| State/temp | Writable strictly at authorized paths | `/var/lib/orders`, `/tmp` |

In Kubernetes:

~~~yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  runAsGroup: 10001
  allowPrivilegeEscalation: false
  readOnlyRootFilesystem: true
  capabilities:
    drop: ["ALL"]
  seccompProfile:
    type: RuntimeDefault
~~~

This YAML **illustrates a Linux container `securityContext`**; place `seccompProfile` at Pod/container scope per API version and cluster config. Mount volumes/tmpfs where writes are required. `readOnlyRootFilesystem` does not make mounted volumes read-only and does not replace NetworkPolicies or secret management.

### 15.3. Rootless Runtime Is Not Non-Root Application

A rootless engine can run containers that see UID 0 inside. Conversely, Dockerfile `USER 10001` does not make a rootful host Docker daemon rootless. These are distinct privilege boundaries; image choices should pair **non-root application identities** with platform-supported container runtimes and user namespaces.

## 16. Reproducible Benchmarking Instead of One Screenshot of Size

### 16.1. Fix the Measurement Environment

For each benchmark, record:

- Digest-pinned image reference, exact platform, build date, and base digest.
- Host/node: OS/kernel, CPU architecture, RAM, disk/snapshotter, runtime and version.
- Network: registry, region, bandwidth/latency, proxy path.
- Cache: cold/warm state, shared blob status, builder cache, and prune timing.
- Workload: identical integration suite, mock configs/secrets, traffic profile, concurrency.
- Metrics: compressed bytes, uncompressed size, build time, cold pull, startup/readiness, peak memory, CPU, error rate, recovery time.

Never benchmark Alpine on a warm-cached node against Debian on a cold node and call the comparison fair.

### 16.2. Read-Only Inspection Commands

For images already present in an authorized engine:

~~~bash
# Local image size/OS/architecture metadata as supported by CLI.
docker image inspect <image-ref> \
  --format 'ID={{.Id}} OS={{.Os}} Arch={{.Architecture}} Size={{.Size}}'

# Layer history and build commands; output may contain sensitive metadata.
docker history --no-trunc <image-ref>

# Some engines/buildx support inspecting multi-platform manifests.
docker buildx imagetools inspect <image-ref>
~~~

**Replace `<image-ref>` with an approved image first.** `.Size` is a local engine metric, **not** necessarily bytes transferred by the registry. `docker history` can expose build args/commands; redact before sharing. `imagetools inspect` may query registries, requiring network and read permissions.

For exact compressed transfer bytes, analyze **manifest descriptors and layer blob sizes** per platform via approved OCI/registry tools, recording cache state and image index details. Do not rely solely on `docker image ls`.

### 16.3. Measuring Pull/Startup

In a lab/CI environment:

1. Provision a test node/runner **with a known cache state**.
2. Pull each digest for the identical platform, logging network bytes/duration from registry/runtime telemetry.
3. Start containers with identical resource limits, mounts, and `securityContext`.
4. Measure from start request to **true app Ready**, not merely PID creation.
5. Run identical integration traffic; measure p50/p95 latency, CPU, memory, and errors.
6. Repeat enough runs and report medians/p95 and variance, never cherry-picking the best run.

`time docker pull ...` hints at total duration yet depends heavily on caches and registries; **insufficient alone** for root-cause conclusions. Never run `docker image prune -a` on production nodes to force cold caches; use ephemeral test nodes.

### 16.4. Comparison Rules

Cutting compressed bytes by 40% while raising startup CPU 80%, breaking staging TLS, or missing CVE SLAs is a **failing trade-off** despite smaller size. Conversely, when two candidates pass all tests and SLOs equally, reducing size/layers delivers real gains in rapidly autoscaling clusters.

## 17. A Weighted Quantitative Evaluation Matrix

Suppose a hypothetical `orders-api` needs HTTPS, locale-aware file handling, amd64/arm64 support, a sub-10s p95 startup SLO, and 24-hour emergency rollouts on critical advisories.

**Example weights** (adjust to your organization's threat model):

| Criterion | Weight | Why It Matters |
|---|---:|---|
| Compatibility: API, TLS, DNS, locale, native deps, multiarch | 30% | Never optimize by breaking functionality |
| Security: patch cadence, provenance, SBOM/scan coverage | 25% | Reduces exploit risk and sustains CVE remediation |
| Operations: logs/metrics/traces, debugging, rollback, incident response | 20% | Reduces detection and recovery times |
| Performance: cold pull, startup, memory/CPU | 15% | Meets autoscaling and SLO targets |
| Compressed size / disk footprint | 10% | Lowers transfer/storage overhead where meaningful |

**Reference scoring:** score each item 1–5 from evidence; total = sum of `score × weight`. Mandatory gates—TLS validation, zero leaked secrets, supported platforms, UID/capabilities, and SLOs—must pass before comparing scores. An image failing HTTPS cannot win via high size scores.

### 17.1. Sample Decision Table

| Candidate | Functional Tests | Security/Patching | Observability/Recovery | Footprint | Conditional Verdict |
|---|---|---|---|---|---|
| Full distro | Pass | Excess packages need hardening | Easy debugging | Large | Acceptable if support requires, yet test slim |
| Same-ABI slim | Pass after adding needed runtime lib | Clean patching and scanning | Needs separate debug tool for some tasks | Medium | **Prioritize for POC** if all gates pass |
| Alpine | Native dependency lacks full vendor support | Small, still needs patching | Different ecosystem | Small | Defer due to unresolved compatibility risk |
| Distroless | Pass in staging if CAs/libs supplied | Few excess tools; needs exact SBOM/patching | Playbook-driven debugging | Very small | Viable if team meets observability/rollout needs |
| Scratch | TLS/timezone or native deps unmet | Minimal files, yet full self-ownership of runtime | Requires external tools | Tiny | Do not select until requirements/tests pass |

These are **illustrative data**, not real benchmark results or product rankings. Final choices rely on real measurements and team operational readiness.

## 18. Safe Practice Labs

Run labs on authorized sample repos/VMs/CI runners; never push unverified images to production registries or wipe caches on nodes serving real traffic. Without an engine or pull rights, complete the **Dockerfile reading and verification design exercises**.

### Lab A — Distinguishing Size and Layers

Two hypothetical images:

~~~text
Image A (amd64):
  compressed layers: 60 MB
  uncompressed size: 150 MB
  node already caches 50 MB of relevant compressed blobs
  startup to Ready: 3.5 s

Image B (amd64):
  compressed layers: 25 MB
  uncompressed size: 70 MB
  node has zero cached blobs
  startup to Ready: 6.0 s
~~~

**Questions:**

1. Comparing total compressed bytes **with cold cache**, which image is smaller?
2. Under the given cache state, is B guaranteed to transfer fewer bytes than A?
3. Which image achieves faster startup-to-Ready in the data?
4. Can you conclude B always scales slower than A? What else must be measured?

**Guided answer:** B is smaller in total compressed size, yet under A's node cache A might download only a small delta; exact descriptors/layers are needed for an exact calculation. A has faster startup-to-Ready in this sample. Avoid generalizing without controlling cache, network, resources, architecture, and repeated runs.

### Lab B — Detecting Unsafe "Delete Package in Later Layer"

Given Dockerfile:

~~~dockerfile
FROM debian:bookworm
COPY private-config.json /tmp/private-config.json
RUN apt-get update && apt-get install -y build-essential
RUN rm -f /tmp/private-config.json
RUN apt-get purge -y build-essential
CMD ["/usr/local/bin/app"]
~~~

**Question:** Why can the final image still expose the secret and carry build-tool data in earlier layers? How should the build architecture be fixed?

**Hint:** `COPY` and `RUN` append filesystem history layers; `rm`/`purge` in later layers do not automatically erase bytes from prior blobs. Never put secret files into the build context/layers; use valid secret mounts; use a separate builder stage and copy only exact outputs to the runtime stage. If a real secret ever entered an image, revoke/rotate credentials and handle artifacts/registries/caches per playbook.

### Lab C — Choosing Alpine vs. Slim for a Python Native Dependency

A Python API uses a package with a C extension, processes Unicode, and connects to PostgreSQL over TLS. A `python:...-slim` build fetches a wheel and passes tests. Switching to Alpine forces pip into source compilation, slowing builds and failing runtime with missing library errors.

**Analysis tasks:**

1. Which ABI/wheel tags must be checked: `manylinux`, `musllinux`, glibc/musl?
2. Which runtime libs must be inventoried and scanned?
3. Should you copy all of `/usr/lib` from the builder into Alpine as a "quick fix"?
4. Which staging baseline should be chosen to benchmark size, build time, TLS, startup, and CVEs?

**Hint:** never copy libraries haphazardly across ABIs. Try `slim` matching the builder's distro/ABI first. If Alpine is mandated, build cleanly with musl-compatible toolchains and fully test native dependencies; weigh operational costs, not base size alone.

### Lab D — Multi-Stage Go Review

Review the Dockerfile in Section 9.2 and list **12 verification checks**:

- Go/OS/arch versions and base image digests.
- No CGO/native dependencies required, or a runtime library strategy exists.
- Correct binary architecture and documented static/dynamic dependencies.
- CA trust and negative HTTPS failure tests.
- DNS, timezone/locale if required by app.
- Non-root UID and volume/config/secret permissions.
- Read-only rootfs, writable paths, and mount strategy.
- Graceful shutdown and Kubernetes probes.
- Runtime logs/tracing/metrics and debug playbook.
- Runtime SBOM and native/static dependency scan capability.
- Signatures/provenance, registry policy, and digest update cadence.
- Multiarch CI and release rollback capability.

**Output:** a table `Check | Measurement Method | Expected Result | Evidence | Owner`. Mark anything unmeasured as "unverified" rather than self-marking pass.

### Lab E — Building a Meaningful Benchmark

Design an experiment comparing full/slim/distroless images with:

1. Identical source commit, lockfile, and target architecture.
2. Identical node/VM/CRI and resource limits.
3. Two explicit cache states: cold cache and warm cache.
4. Pull bytes/time, uncompressed size, disk footprint, and layer sharing.
5. Readiness p50/p95, load latency/error rate, CPU/memory.
6. Failure cases: DNS, TLS validation, cert rotation, signal termination, read-only rootfs, missing secret.
7. Observability and recovery time using an approved debug image.
8. CVEs/SBOM/provenance and base image update cadence.

**Hint:** report raw numbers, run counts, platform, cache state, and variance. If image D is smaller yet fails readiness p95 SLOs or lacks proper TLS validation, disqualify it before total scoring.

### Lab F — Analyzing a Hypothetical Production Incident

~~~text
Day 1: orders-api switches from Debian slim to scratch.
Day 2: API still returns 200 on the health endpoint.
Day 3: payment requests fail TLS verification, while health stays green.
Day 3: kubectl exec -- sh fails because the image has no shell.
Day 4: team discovers the runtime image lacked the expected CA trust bundle.
~~~

**Questions:**

1. Which acceptance test was missing during the image migration?
2. Why did `/health` returning 200 fail to prove outbound TLS to backends worked?
3. Without a shell, what logs/metrics/tracing/debug strategy is needed?
4. Should `TLS_VERIFY=false` or `curl -k` be used to restore production?
5. How should rollback/remediation preserve supply-chain trust?

**Answer:** missing HTTPS/certificate-validation integration tests to backends, real CA/trust checks, and dependency observability. Never disable TLS validation to hide errors; add the trust bundle from a trusted source and rebuild/pin digest/verify/roll out, or roll back to an approved image after checking state compatibility. Use logs, traces, and authorized staging/debug images.

### Lab G — Threat-Model-Based Decision

Consider three workloads:

| Workload | Special Requirements | What to Prioritize |
|---|---|---|
| Edge collector ARM64, unstable network | Minimal cold pulls, offline operation, Go binary + needed CAs | True multiarch, digest caching, lean enough, offline updates and rollback |
| Python inference API using native libs | NumPy/BLAS/CUDA or vendor libs, performance | ABI/driver/toolchain support, runtime libs, memory, patches; size secondary if breaking function |
| Compliance-governed Java API | Specific JDK/JRE vendor, crypto, observability agents, TLS | Supported runtime, crypto compliance, scanning/patching, diagnostics |

**Exercise:** pick a conditional base/build architecture for each workload; document residual risks, tests, and patching workflows. Never answer simply "pick the smallest image."

## 19. Image Decision Workflow in CI/CD

~~~mermaid
flowchart TD
    A["Gather app requirements and threat model"] --> B["Select supported base candidates"]
    B --> C["Multi-stage build, lock dependencies, pin digest"]
    C --> D["Build for required platforms"]
    D --> E["Functional tests: TLS, DNS, native libs, probes"]
    E --> F{"Mandatory tests pass?"}
    F -->|"No"| B
    F -->|"Yes"| G["SBOM + CVE triage + secret scan + provenance"]
    G --> H{"Security policy passes?"}
    H -->|"No"| C
    H -->|"Yes"| I["Benchmark size/pull/startup/memory"]
    I --> J["Operations: debug, logs, rollback, patch cadence"]
    J --> K{"Meets SLOs & operability?"}
    K -->|"No"| B
    K -->|"Yes"| L["Sign/verify, push registry, canary rollout"]
    L --> M["Monitor runtime and update base digests"]
~~~

### 19.1. Essential Gates

| Gate | Pass Signal | Fail or Review-Required Signal |
|---|---|---|
| Artifact provenance | Policy-compliant source/build identity; clear image digest | Untraceable builder/source or uncontrolled floating tag |
| Runtime dependencies | App runs on final image for target platform with needed libs/CAs | Tested only on builder; ELF/TLS/DNS errors in final |
| Non-root/least privilege | Runs non-root UID, restricted caps/mounts, clean log/data paths | Needs `privileged`/root or writable rootfs just to "fix errors" |
| Scanner and SBOM | Reports cover final image/platform, CVE triage, license policy | Tool fails to recognize packages or reports missing data yet marks "0 CVE" |
| Size/performance | Metrics meet budget and SLOs across cold/warm states | Size shrinks yet readiness/latency or file loads breach SLOs |
| Operations | Health/readiness, logs/traces, debugging, and rollback tested | Blind during outages; unsafe or broken recovery |
| Patch policy | Active base/runtime update schedule and digest rollout | Digest pinned yet forgotten and unpatched |

### 19.2. Setting Reasonable Size Budgets

Per-workload-class budgets beat a universal 50 MB cap:

- Go static API: small budget viable; preserve CA/TLS and debug plans.
- Python/JVM API: runtimes and libs are naturally larger; evaluate against ecosystem baselines.
- ML/inference: model weights/accelerator libs dwarf base images; consider distributing models/artifacts and caches separately.
- Edge: compressed transfer and offline support carry higher weight.

Alert on unexpected size jumps **relative to prior versions**, yet never auto-fail increases caused by security patches, CAs, or legitimate runtime dependencies. Every jump needs rationale and review.

## 20. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Smallest image is always safest." | Security also depends on remaining CVEs, provenance, runtime privileges, and patch/observability readiness. |
| "Alpine is smaller so always faster than Debian slim." | Depends on native deps, build time, libc, network/cache, and startup. |
| "No shell means attackers can do nothing." | Processes still execute app code, syscalls, networking, and secrets within their privileges. |
| "No package manager means zero CVEs." | Libraries/binaries can still hold CVEs; scanners may simply lack metadata. |
| "Using `scratch` means no CAs needed." | HTTPS validation needs trust roots whenever the app makes TLS calls. |
| "Static binary means no runtime tests needed." | DNS, TLS, timezone, libc/CGO behavior, and data files still need testing. |
| "Fewer layers always cuts pull time." | Layer reuse, compressed bytes, network, and caching matter more than raw layer count. |
| "Deleting a secret in a later layer removes it from the image." | Bytes can persist in earlier layers or metadata/caches. |
| "`docker image ls` showing 100 MB means pulls transfer 100 MB." | Local displayed size differs from compressed transfer; caching can cut bytes further. |
| "One image digest works across all architectures untested." | Digest may be an OCI index; per-platform manifests differ and need individual testing/scanning. |
| "`USER 10001` equals rootless runtime." | Sets app identity; the host daemon can still be rootful. |
| "Distroless cannot be debugged so it is un-operable." | Operable via logs/metrics/traces, staging, and controlled ephemeral debug images. |
| "Deleting the package database makes images safer." | Blinds scanners without removing vulnerable libraries. |
| "Pinning a digest means patches are current." | Pinning locks consistency; digests still need bumping when patches drop. |
| "Build succeeded means the image works." | Must test the **final image**: deps, CAs, DNS, UID, volumes, signals, and probes. |
| "Health endpoint 200 proves all integrations work." | Separately test TLS, dependency connectivity, and critical paths. |
| "Non-root apps run on read-only rootfs automatically." | State/temp must be separated into mounts with right permissions. |
| "Build-stage SBOM replaces runtime SBOM." | Distributed runtime contents differ from build toolchains; verify each for its role. |

## 21. Image Design Acceptance Checklist

- [ ] Functional needs classified: runtime, ABI, native libs, TLS, DNS, timezone/locale, fonts/assets, platforms.
- [ ] Compared at least two supported base options; documented size, compatibility, and operational trade-offs.
- [ ] Base image has trusted source, active support lifecycle, update policy, and controlled digests.
- [ ] Multi-stage builds used whenever toolchains exist; zero unneeded compilers/tests/caches in runtime.
- [ ] `.dockerignore` and selective `COPY` used; no secrets, SSH keys, local envs, or sensitive test files in layers.
- [ ] Build dependencies locked via lockfiles, verifying sources and hashes/provenance where supported.
- [ ] No secrets in `ARG`/`ENV` or Docker history; secret mounts/injection and rotation applied properly.
- [ ] Binaries/interpreters and shared libs match the base: glibc/musl, Python wheels, native add-ons, CPU architecture.
- [ ] Final image has CA trust, DNS/locale/timezone, and required data files; TLS validation remains enabled.
- [ ] Entrypoint uses exec form where appropriate; PID 1 handles signals and graceful shutdown.
- [ ] App runs under a numeric non-root UID/GID where possible without `privileged` or excess capabilities.
- [ ] Rootfs can run read-only; state/temp separated into correctly permissioned volumes/tmpfs.
- [ ] Per-platform SBOMs and scans exist for the final runtime image; CVEs triaged by risk/patch and licenses checked.
- [ ] Signatures/provenance generated and verified per policy; registry IAM restricted.
- [ ] Cold/warm pulls and readiness benchmarked in standardized environments, not just `docker image ls` sizes.
- [ ] Memory/CPU/error rates compared; smaller images do not breach SLOs.
- [ ] Debug plans, logs, metrics/traces, and Kubernetes Events support shell-less incident response.
- [ ] CI runs smoke/integration tests on the **final image** for TLS, DNS, volumes, signals, failure paths, and platforms.
- [ ] Rebuild workflow triggered by base/language advisories; new digests approved/rolled out and rollback-tested.
- [ ] Benchmarks, approver, and threat-model rationale documented; never optimize by MB alone.

## 22. Summary

**Image design is constrained optimization, not a contest for the smallest image.** Size affects distribution, caching, and part of the software surface; compatibility governs ABI, TLS, DNS, native dependencies, and platforms; operability determines whether teams can patch, observe, respond, and roll back safely.

In **DEVSECOPS_CONTAINER_SECURITY**, practical selection typically starts from a **supported, trusted base**, applies **multi-stage builds, locked dependencies, and minimal runtime artifacts**, enforces non-root, filesystem/secret policies, generates SBOMs/scans, and signs provenance. Only after **testing the final image and benchmarking cold/warm pulls, readiness, memory, and integration errors** should you decide among slim, Alpine, distroless, or `scratch`.

A slightly larger image that is **easy to patch, compatible, well-instrumented, non-root, and passes security gates** lowers system-wide risk far better than a tiny image missing CAs, un-debuggable, and fragile. Always ask: **"How much smaller, by which metric, at what cost, and with what evidence to operate safely?"**

## References for Implementation Cross-Checking

1. [OCI Image Specification](https://github.com/opencontainers/image-spec): manifest, config, layers, index, and image semantics.
2. [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): separating build/test/runtime stages.
3. [Docker — Building best practices](https://docs.docker.com/build/building/best-practices/): caching, base images, Dockerfile layout, controlled optimization.
4. [Docker — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `FROM`, `COPY`, `USER`, `RUN`, `ENTRYPOINT`, and build syntax.
5. [Docker — Build secrets](https://docs.docker.com/build/building/secrets/): managing BuildKit credentials without `ARG`/`ENV`.
6. [Docker — Multi-platform builds](https://docs.docker.com/build/building/multi-platform/): image indexes, buildx, and target architectures.
7. [GoogleContainerTools — distroless](https://github.com/GoogleContainerTools/distroless): minimal runtime images, usage conditions, and debug variants.
8. [Alpine Linux — About](https://www.alpinelinux.org/about/): Alpine foundation and musl libc.
9. [Python Packaging — Platform compatibility tags](https://packaging.python.org/en/latest/specifications/platform-compatibility-tags/): wheel/ABI compatibility and platform tags.
10. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): image references, digests, pull policies, and registries.
11. [Kubernetes — Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/): inspection and ephemeral debug containers.
12. [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): non-root, capabilities, seccomp, and filesystems.
13. [SPDX Specification](https://spdx.dev/): SBOM standard format and component metadata.
14. [CycloneDX](https://cyclonedx.org/): SBOM ecosystem for application components.
15. [SLSA](https://slsa.dev/): framework protecting supply chains and provenance.
16. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): image, registry, and runtime risks across the container lifecycle.

> **Applicability limit:** Dockerfiles, tags, and paths in this lesson are **learning examples**, not claims about the newest or currently supported version of any product on deployment day. Before production use, pick currently supported base/language versions, pin verified digests, test target platforms and real compatibility, use authorized environments/registries, and maintain rollout/rollback and post-release monitoring plans.
