# Checking system library compatibility between build and runtime images

An application can **compile cleanly in the build stage** yet immediately fail when started in the final image with `No such file or directory`, `error while loading shared libraries`, `GLIBC_2.xx not found`, or `exec format error`. These failures commonly arise in **multi-stage builds**: the first stage has full compilers and development libraries, while the minimal final stage **lacks or is incompatible with the libraries the program linked against**.

This lesson belongs to the **Multi-stage builds** chapter in the Docker module. The focus is not only shrinking image size, but ensuring artifacts built via Dockerfile/BuildKit **actually run** in the runtime image on Docker Engine, Compose, or an orchestrator. You will inspect CPU architecture, the dynamic loader, `.so` libraries, ABI versions, `glibc`/`musl` compatibility, and wire verification checks into your pipeline before release.

**Expected outcomes:** interpret output from `file`, `readelf`, and `ldd`; explain why a binary can exist on disk while the kernel still reports not found; design Dockerfiles with compatible build and runtime stages; and write verification checks that execute against the **actual runtime filesystem** rather than only inside the builder.

## 1. Why do multi-stage builds easily introduce library errors?

In a multi-stage build, each `FROM` begins a stage with its own **filesystem and package set**. `COPY --from=build` moves only selected files—it **does not automatically carry over all system libraries from the build stage** into the runtime stage.

```mermaid
flowchart TB
    SRC["C/C++ source code / native extension"] --> BUILD["Build stage: compiler, headers, libc, libstdc++"]
    BUILD --> BIN["Artifact: /out/app"]
    BIN --> COPY["COPY --from=build"]
    COPY --> RUN["Runtime stage: /usr/local/bin/app"]
    BASE["Runtime base image: loader + shared libraries?"] --> RUN
    RUN --> CHECK{"Loader, ABI, .so libs, and CPU compatible?"}
    CHECK -->|Yes| OK["Process starts"]
    CHECK -->|No| ERR["Loader error / missing symbol / wrong arch"]
```

For example, a `debian:bookworm-slim` build stage installs `g++` and compiles a C++ program using the standard library:

```text
build stage
  /out/app
    needs libc.so.6
    needs libstdc++.so.6
    may need libgcc_s.so.1, libm.so.6

runtime stage
  /usr/local/bin/app    <- COPIED from build stage
  ? dynamic loader      <- depends on runtime base
  ? libc.so.6
  ? libstdc++.so.6
```

If the runtime stage lacks the matching loader or `.so` files, copying `/out/app` alone **is not enough**. Conversely, if the program is truly a platform-compatible static binary, its dynamic library requirements differ. You cannot draw conclusions purely from the filename or programming language.

### Distinguishing three compatibility layers

| Layer | Verification question | Example errors |
| --- | --- | --- |
| **OS and CPU** | Does the binary match Linux/Windows, `amd64`/`arm64`, and CPU ABI? | `exec format error` |
| **Loader and libc/ABI** | Does the runtime image have the right ELF interpreter, `glibc`/`musl`, and symbol versions required by the binary? | `No such file or directory` despite file existing; `GLIBC_2.xx not found` |
| **Application libraries** | Are all `DT_NEEDED`, `dlopen` plugins, CA/NSS/locale, and runtime dependencies present? | `libstdc++.so.6: cannot open shared object file`; SSL/DNS/locale failures |

**Matching the language version alone is insufficient.** Two images both running Python 3.13 or Node 24 can still differ in libc, OpenSSL, C++ runtime, or CPU architecture.

## 2. How do ELF, the dynamic linker, and shared libraries work?

On Linux, a native program is normally in **ELF** format. It may be **dynamically** or **statically** linked. For a dynamic ELF binary, the kernel does not hunt down every `.so` library directly; instead it loads the **program interpreter/dynamic loader** declared inside the ELF, and the loader resolves required libraries.

```mermaid
sequenceDiagram
    participant D as Docker runtime
    participant K as Linux kernel
    participant L as Dynamic loader
    participant S as Shared libraries
    participant A as Application
    D->>K: execve(/usr/local/bin/app)
    K->>L: Load ELF interpreter (PT_INTERP)
    L->>S: Locate DT_NEEDED entries and check versions
    S-->>L: Compatible libc/libstdc++/libssl...
    L->>A: Transfer control to entry point
```

**Two critical fields:**

- **`PT_INTERP`**: specifies the loader path required by the binary, such as the `glibc` loader path on x86-64 Linux.
- **`DT_NEEDED`**: lists dynamic libraries needed for linking, typically **SONAMEs** such as `libc.so.6`, `libstdc++.so.6`, or `libssl.so.3`.

A common glibc loader path on x86-64 is `/lib64/ld-linux-x86-64.so.2`; this path is **not universal** across architectures or libc implementations. ARM64 glibc and Alpine/musl use different loader paths. Never hardcode a path grabbed from a developer machine without checking the target image.

### Why does an existing binary report "not found"?

When executing a dynamic ELF file whose `PT_INTERP` points to a loader **absent** in the runtime image, `execve` can fail with the same error code as when the executable itself does not exist. Some shells print `not found` or `No such file or directory`, even though `ls` confirms the binary file is present.

This is a classic symptom of **copying a Debian/glibc-built ELF binary onto Alpine/musl**. The binary requests a glibc loader whereas Alpine ships with the musl loader by default. Do not try to "fix" it with `chmod +x` if execute permissions are already set; inspect the **ELF interpreter** and runtime environment.

### Where else are dynamic libraries searched?

On glibc, the loader searches system library directories, linker cache configuration, paths embedded in the binary such as `RPATH`/`RUNPATH`, or `LD_LIBRARY_PATH` under applicable conditions.

| Linking source | Example | Things to note |
| --- | --- | --- |
| SONAME in `DT_NEEDED` | `libssl.so.3` | Needs an ABI-compatible library, not merely a similarly named file |
| Loader path in `PT_INTERP` | `/lib64/ld-linux-x86-64.so.2` | Must exist at the exact path and match the ABI family |
| System libraries | `/lib/...`, `/usr/lib/...` | Exact paths depend on distro and architecture |
| `RPATH`/`RUNPATH` | `$ORIGIN/../lib` | Evaluate portability and package layout |
| `LD_LIBRARY_PATH` | `/opt/app/lib` | Affects library lookup; overuse risks conflicts and security issues |
| Runtime-loaded plugins | `dlopen("plugin.so", ...)` | May **not appear** in the initial `DT_NEEDED` list |

A program that links cleanly and shows every `DT_NEEDED` resolved in `ldd` can **still fail when hitting a specific feature** if a plugin, timezone data, CA certificate, NSS config, locale, or other runtime file is missing.

## 3. Library groups that commonly break between build and runtime

| Group | Notable examples | Symptom | Prevention |
| --- | --- | --- | --- |
| **libc** | `glibc`, `musl` | Missing ELF interpreter, wrong libc, `GLIBC_... not found` | Match base ABI family or build against target libc |
| **C++ runtime** | `libstdc++.so.6`, `libgcc_s.so.1` | `cannot open shared object file`, `GLIBCXX_... not found` | Install matching runtime package and verify symbol versions |
| **TLS/crypto** | `libssl.so.3`, `libcrypto.so.3` | Missing `.so`, mismatched major ABI | Match OpenSSL/package version and test TLS connections |
| **Native extensions** | Python `.so`, Node `.node`, JNI `.so` | Runtime module import/load failure | Build/test extensions on matching target libc/CPU and runtime |
| **Image/media libs** | `libjpeg`, `libpng`, `libvips` | File-processing features fail at runtime | Enumerate transitive dependencies; test real features |
| **System DNS/locale** | NSS modules, locale, timezone | Hostname resolution fails, wrong date/time formatting | Supply required runtime data/modules |
| **CA certificates** | `ca-certificates` | HTTPS/TLS fails certificate verification | Provision proper trust store; never disable TLS verification |

**Build packages and runtime packages differ.** In Debian, development packages typically carry a `-dev` suffix containing headers, static archives, and compiler symlinks; runtime packages provide the shared libraries needed at execution time. For instance, building may need `libssl-dev`, while runtime needs the distro package providing `libssl.so.3`. Verify exact package names for your distro and release.

Never copy all of `/usr/lib` from builder to runtime "just to be safe." That can drag mismatched loaders, libc, dependencies, and metadata across, bloating the image and making security updates unmanageable.

## 4. Lab 1 — Building C++ on Debian and running on a compatible Debian runtime

This lab uses a tiny C++ program to make `libstdc++` and glibc dependencies clear. You need Docker Engine supporting Linux containers, network access to pull images/packages, and BuildKit/Buildx for `docker buildx` commands. Create the lab files yourself in an empty directory.

### Step 1. Create the C++ source code

Directory:

```text
abi-compat-lab/
├── Dockerfile
├── main.cpp
└── .dockerignore
```

`main.cpp`:

```cpp
#include <iostream>
#include <numeric>
#include <vector>

int main() {
    const std::vector<int> values{1, 2, 3};
    std::cout << "sum=" << std::accumulate(values.begin(), values.end(), 0)
              << '\n';
    return 0;
}
```

`.dockerignore`:

```dockerignore
.git
build/
out/
*.log
.env
.env.*
```

### Step 2. Write the multi-stage Dockerfile

```dockerfile
# syntax=docker/dockerfile:1
FROM debian:bookworm-slim AS build

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        g++ binutils file \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /src
COPY main.cpp .

RUN mkdir -p /out \
    && g++ -O2 -std=c++17 -o /out/app main.cpp \
    && file /out/app \
    && readelf -l /out/app | grep 'interpreter' \
    && readelf -d /out/app | grep 'NEEDED' \
    && ldd /out/app

FROM debian:bookworm-slim AS runtime

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libstdc++6 ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY --from=build /out/app /usr/local/bin/app
USER 65532:65532
ENTRYPOINT ["/usr/local/bin/app"]

# Optional verification stage; not the release runtime image.
FROM runtime AS verify
RUN /usr/local/bin/app
```

**Why pick the same Debian bookworm base?**

- Stage `build` has `g++`, headers, linker, and inspection tools.
- Stage `runtime` uses the same **OS release family** and installs only `libstdc++6` plus CA certificates for real apps needing HTTPS; runtime needs no compiler.
- Dynamic loader and glibc come from the Debian bookworm base, reducing ABI drift compared to arbitrarily switching to Alpine.
- `COPY --from=build` carries only the executable, not the toolchain.
- `USER 65532:65532` runs the process as an unprivileged UID/GID; the demo prints to stdout without needing filesystem writes.
- Stage `verify` **executes the binary on the exact filesystem and packages of the runtime stage**. If loader/libraries are missing, building target `verify` fails right at `RUN`.

**Limitation:** matching the distro codename is a good start, yet **is not sufficient proof** for every native dependency. If you add libraries from external repositories, custom linker flags, plugins, or custom runtime assets, further checks are required.

### Step 3. Build the runtime image and run it

From inside `abi-compat-lab`:

```bash
docker buildx build --progress=plain --target runtime \
  --load -t abi-lab:good .

docker run --rm abi-lab:good
```

Application output:

```text
sum=6
```

The build command prints `file`, `readelf`, and `ldd` outputs inside the build stage. **Exact lines depend on architecture**: x86-64 Linux uses the x86-64 glibc interpreter, whereas ARM64 uses a different path.

### Step 4. Execute the verification stage

```bash
docker buildx build --progress=plain --target verify \
  --load -t abi-lab:verified .
```

With this setup, `RUN /usr/local/bin/app` is a **build-time check**. It must launch the binary inside a stage derived from `runtime` and print `sum=6`. A check running the executable only inside the build stage **misses** missing libraries in the final stage.

**Never skip runtime checks just because `build` ran `ldd /out/app` successfully.** `ldd` inside the builder inspects **the builder's library set**, not proof that the runtime image has them.

### Step 5. Inspect final image configuration

```bash
docker image inspect --format \
  'OS={{.Os}} ARCH={{.Architecture}} USER={{.Config.User}}' \
  abi-lab:good

docker image history abi-lab:good
```

`docker image inspect` identifies target OS/architecture and user. `docker image history` shows layer origins of the final image. Neither replaces ELF inspection and running the application.

## 5. Reading `file`, `readelf`, and `ldd` accurately

### 5.1. `file`: executable format and CPU

```bash
file /out/app
```

Output may look like:

```text
ELF 64-bit LSB pie executable, x86-64, dynamically linked, ...
```

Key fields to read: `ELF`, 32/64-bit, architecture, `dynamically linked`/`statically linked`. Output differs for ARM64 builds or other compiler/linker flags.

### 5.2. `readelf -l`: ELF interpreter path

```bash
readelf -l /out/app | grep 'interpreter'
```

For example, a line containing `Requesting program interpreter: /lib64/ld-linux-x86-64.so.2`. This is the path **the kernel needs to launch a dynamic binary**, so cross-check it against the runtime image.

**If `INTERP` is absent**, the binary may be static or another ELF type; read full `readelf -l` and `file` outputs rather than concluding from a single `grep`.

### 5.3. `readelf -d`: direct shared library dependencies

```bash
readelf -d /out/app | grep 'NEEDED'
```

Example:

```text
Shared library: [libstdc++.so.6]
Shared library: [libc.so.6]
```

Actual output may also include `libm.so.6` or `libgcc_s.so.1` depending on compiler, architecture, and linker. These are **direct dependencies** of the binary, not necessarily the full transitive chain.

### 5.4. `ldd`: how libraries resolve in a given environment

```bash
ldd /out/app
ldd -v /out/app
```

`ldd` displays how library dependencies resolve in the **environment executing the command**. Seeing `libexample.so.1 => not found` means that environment lacks a required dependency. `ldd -v` adds symbol version details.

**Security note:** run `ldd` only on **trusted** binaries in an isolated, authorized environment. For binaries of unknown provenance, prefer static inspection such as `readelf -l`, `readelf -d`, `readelf --version-info`, or `objdump -p`, since some `ldd` mechanisms/implementations can involve code execution. Never execute untrusted binaries on the host just to inspect libraries.

### 5.5. `objdump` and symbol versions

```bash
objdump -p /out/app | grep -E 'NEEDED|RPATH|RUNPATH'
readelf --version-info /out/app
```

A glibc or C++ program typically lists version tags such as:

```text
GLIBC_2.xx
GLIBCXX_3.4.xx
CXXABI_1.x
```

These strings are **format placeholders**, not fixed version requirements for all builds. When runtime fails with `GLIBC_2.xx not found` or `GLIBCXX_3.4.xx not found`, check whether the runtime library **exports the symbol version** the binary demands.

**Do not rely on the filename `libstdc++.so.6` alone to guarantee version compatibility.** Different versions share the `libstdc++.so.6` SONAME without necessarily exporting the same `GLIBCXX_*` symbols.

## 6. Lab 2 — Intentionally crossing from Debian/glibc to Alpine/musl

Alpine Linux uses **musl libc** rather than glibc. A glibc-dynamically-linked binary built on Debian does not become a musl binary simply by copying it to Alpine. This is a textbook example of an **ABI mismatch** between build and runtime.

In the **same Dockerfile from Lab 1**, append an independent stage after `verify`:

```dockerfile
# Intentionally broken stage to practice diagnosis.
FROM alpine:3.23 AS mismatched
COPY --from=build /out/app /usr/local/bin/app
ENTRYPOINT ["/usr/local/bin/app"]
```

Build:

```bash
docker buildx build --progress=plain --target mismatched \
  --load -t abi-lab:wrong-libc .

docker run --rm abi-lab:wrong-libc
```

The image build **succeeds**, yet `docker run` is expected to **fail launching the glibc binary** inside default Alpine. The error resembles `No such file or directory`, `not found`, or another loader error depending on platform and runtime. This is expected lab behavior, not Docker deleting the file.

Prove the binary is genuinely present:

```bash
docker run --rm --entrypoint /bin/sh abi-lab:wrong-libc \
  -c 'ls -l /usr/local/bin/app'
```

This uses Alpine's shell **strictly to check file presence**, without running the C++ binary. You will see the file exists and has execute permissions.

### Root cause

```text
Build (Debian/glibc):
  /usr/local/bin/app
    PT_INTERP -> glibc loader
    DT_NEEDED -> libc.so.6, libstdc++.so.6, ...

Runtime (Alpine/musl):
  /usr/local/bin/app    [COPIED successfully]
  glibc loader          [absent by default]
  glibc .so files       [absent by default]
```

This is a case of **packaging an artifact mismatched to the runtime ABI**, not a build cache bug, missing `--platform` flag, or ordinary permission error.

### Three principled fixes

| Approach | When appropriate | What to verify |
| --- | --- | --- |
| **Keep runtime on the same Debian family as builder** | Binary built for glibc, needing high compatibility | Sufficient runtime packages, symbol versions, CA/NSS, and real run |
| **Build with an Alpine toolchain targeting musl** | Intentionally targeting Alpine runtime | All native dependencies compatible with musl, runtime tests |
| **Use a properly built static artifact** | App/toolchain supports reliable static linking | Truly zero missing shared libs, matching CPU and runtime data |

Do not default to copying `libc.so.6` and the loader from Debian onto Alpine or adding fake `.so` symlinks. Patching over the first error can trigger symbol, NSS, DNS, TLS, or ABI breakages later.

### Example building C++ directly on Alpine

To run on Alpine, create a **compatible Alpine build stage**:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.23 AS musl-build
RUN apk add --no-cache g++ binutils
WORKDIR /src
COPY main.cpp .
RUN mkdir -p /out \
    && g++ -O2 -std=c++17 -o /out/app main.cpp

FROM alpine:3.23 AS musl-runtime
RUN apk add --no-cache libstdc++
COPY --from=musl-build /out/app /usr/local/bin/app
USER 65532:65532
ENTRYPOINT ["/usr/local/bin/app"]
```

Put this in a **separate Dockerfile** or add it to the lab Dockerfile under non-conflicting stage names, then build `--target musl-runtime`. Here, both compiler and runtime share Alpine/musl libc, avoiding cross-ABI issues.

**Note:** `g++` still needs libstdc++ and matching dependencies; `apk add libstdc++` in runtime covers common C++ dynamic linking, yet does not guarantee every arbitrary C++ program has all dependencies.

## 7. glibc, GLIBCXX, and CXXABI versions: matching library names is not enough

Differences are not only between Debian and Alpine. **Two glibc images** can still ship different versions of glibc and libstdc++.

For example:

- Build stage uses a newer distro/compiler; binary depends on a `GLIBC_2.xx` symbol available only in newer glibc.
- Runtime stage uses an older distro that has `libc.so.6` yet lacks that symbol version.
- The dynamic loader locates `libc.so.6` yet refuses to load it because **version requirements fail**.

The message typically looks like:

```text
/usr/local/bin/app: /lib/.../libc.so.6:
version 'GLIBC_2.xx' not found (required by /usr/local/bin/app)
```

Similarly for C++:

```text
version 'GLIBCXX_3.4.xx' not found
version 'CXXABI_1.x' not found
```

These are **error-format placeholders**, not specific version numbers required in every distro.

### Version-checking workflow

In the build stage or a debug image with `binutils`:

```bash
readelf --version-info /out/app
objdump -T /out/app | grep -E 'GLIBC_|GLIBCXX_|CXXABI_'
```

Compare against runtime libraries **inside the target image itself** using appropriate tools and packages:

```bash
# On a Debian runtime containing a shell and matching system tools:
getconf GNU_LIBC_VERSION

# Inspect installed packages if the image includes dpkg:
dpkg-query -W libc6 libstdc++6
```

`getconf`/`dpkg-query` may not exist in distroless, scratch, or minimal images. Check using a **debug stage sharing the exact runtime base** or trusted SBOM/package metadata, and still run smoke tests in the target image.

Do not verify compatibility solely by comparing **package version numbers**. Check ABI/symbols and test application features that actually use those dependencies.

### Sensible builder/runtime pairings

| Builder | Runtime | Overall risk | Recommendation |
| --- | --- | --- | --- |
| Debian bookworm | Debian bookworm-slim | Typically low with matching package/ABI source | Start from matched pairs; install runtime deps explicitly |
| Ubuntu 24.04 | Ubuntu 24.04 minimal | Typically low with matching packages | Verify runtime packages/symbols and smoke test |
| Newer Debian | Older Debian | May miss `GLIBC_*`, `GLIBCXX_*` symbols | Avoid assuming backward compatibility; build on target baseline |
| Debian/glibc | Alpine/musl | Different libc family/loader | Rebuild for musl or switch runtime to glibc |
| Alpine/musl | Debian/glibc | Musl binary/loader unavailable by default | Do not mix; pair matching ABIs |
| AMD64 builder | ARM64 runtime | Wrong architecture without cross-compilation | Target exact platform, verify binary, test on target |

**There is no universal "older builder always runs on newer runtime" guarantee for every package.** While glibc maintains strong ABI compatibility guarantees, native dependencies can still rely on other libraries, loader paths, CPU instructions, kernel features, or environment data.

## 8. Dynamically loaded libraries at runtime: the blind spot of simple `ldd` checks

Some dependencies are requested only **when the application enters a specific code path**, such as:

- Python importing a native `.so` extension.
- Node.js loading a `.node` addon.
- JVM invoking native libraries via JNI.
- Applications loading plugins via `dlopen` or FFI.
- A C++ library loading image encoders, codecs, or crypto engines based on config.

These modules may **not appear in `DT_NEEDED` of the main executable**. Hence:

```text
ldd /usr/local/bin/app            -> everything resolves
app serves /healthz endpoint      -> succeeds
app processes image upload        -> fails missing libvips.so / plugin
```

There is no contradiction: the initial `ldd` check traced only dependencies of the executable inspected. When a module loads lazily, the loader resolves that module's own dependencies at that time.

### Systematic verification

1. **List executables and native modules:** `*.so`, `*.node`, `*.pyd` (for Windows), and configured plugins.
2. **Check `DT_NEEDED` on every key ELF** in the build/debug stage:

   ```bash
   readelf -d /path/to/native/module.so | grep NEEDED
   ```

3. **Run real tests in the runtime image**, exercising features that trigger those modules.
4. To diagnose the glibc loader, use `LD_DEBUG=libs,versions` in a **controlled** debug environment to observe how the loader locates libraries and symbols. Output can be verbose and reveal paths; never enable broadly in production.
5. Cross-check SBOMs, package versions, and app logs to ensure native dependencies were not stripped from the final stage.

For native addons, **same library yet different CPU or libc cannot share artifacts**. Never copy `node_modules` or a Python virtualenv containing extensions built on one platform into an image of another platform without verifying compatibility.

## 9. Go, Rust, Node.js, Python, and Java: common cases

### 9.1. Go: `CGO_ENABLED=0` does not mean "runs anywhere"

A pure-Go program can build with:

```dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM golang:1.25-alpine AS build
WORKDIR /src
COPY . .
ARG TARGETOS
ARG TARGETARCH
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -o /out/app ./cmd/app

FROM scratch
COPY --from=build /out/app /app
ENTRYPOINT ["/app"]
```

In some pure-Go projects, this produces a binary needing no C dynamic libraries in the target image. Still, **`CGO_ENABLED=0` does not make every program compatible across all OS/CPUs**, nor does it supply CA certificates, timezone data, web assets, or runtime files needed by the app. Also never declare a binary fully static without checking `file` and `readelf`.

When Go uses **CGO**, the build stage can link against glibc/musl and native libraries; verify it using the same workflow as C/C++.

### 9.2. Rust: GNU and musl targets differ

Rust on Linux supports targets such as `x86_64-unknown-linux-gnu` and `x86_64-unknown-linux-musl`. Two binaries may both run on x86-64 yet **differ in libc/ABI and linking strategy**. Never drop a dynamic GNU binary into default Alpine expecting it to run.

When targeting minimal scratch/distroless runtimes, inspect the target triple, native dependencies, `file`, `readelf`, and real execution. If crates link OpenSSL or C libraries, ABI compatibility remains in play.

### 9.3. Node.js: native addons and base image distros

A Dockerfile pairing a `node:24-bookworm` build stage with a `node:24-alpine` runtime stage can break `node_modules` containing native binaries due to **glibc/musl differences**. Never assume "same Node 24 is safe."

A safer pattern is matching the **same Debian family** across build and runtime—e.g., `node:24-bookworm` and `node:24-bookworm-slim`—or reinstalling production dependencies **inside a stage sharing the runtime's ABI family**. Then test routes that actually exercise native addons.

### 9.4. Python: wheels and `.so` extensions

Python packages can ship native wheels targeting **manylinux** (glibc) or **musllinux** (musl), specific CPU architectures, and Python ABIs. Copying a virtualenv from Debian Python onto Alpine does not guarantee clean imports; beyond libc, Python ABI and virtualenv paths can diverge.

The standard choice: match builder/runtime distro families, install packages for the target runtime, and verify extension imports and native-dependent features via tests in the final image.

### 9.5. Java: portable JARs do not make all dependencies portable

JAR bytecode runs across platforms with compatible JVMs, yet if the app uses JNI, native drivers, fonts, audio/video codecs, or native SSL providers, **runtime image system libraries** still matter. Minimal `jre` variants can lack packages a real Java app needs. With `jlink`, include required Java modules, bearing in mind that `jlink` does not remove native JVM/application dependencies.

## 10. Minimal images, distroless, and scratch: verifying without installing a shell in production

Minimal images cut down size and software surface, and lacking a shell or tools does not indicate a broken image. **Distroless** and `scratch` typically **lack `sh`, `bash`, `ldd`, `readelf`, `curl`, and package managers**.

| Runtime base | Advantages | Risks to manage |
| --- | --- | --- |
| Debian/Ubuntu slim | Easy to install runtime packages, compatible with matching toolchains | Still requires vulnerability patching and package tracking |
| Alpine | Small, uses musl | Incompatible by default with glibc-linked binaries |
| Distroless glibc-based | Strips unneeded runtime utilities | Harder to debug inside; must pick variant with C/C++ runtime |
| `scratch` | No default userspace | Dynamic binaries fail without loader/.so; lacks CA/NSS/timezone unless added |

**Do not use `FROM scratch` merely because you wrote `COPY --from=build /out/app /app`.** For dynamic binaries, `scratch` provides no loader, libc, or runtime packages. Using `scratch` requires binaries/libraries and runtime data engineered for it, or picking a minimal image that includes the required runtime ABI.

### Distroless C++ image pattern when needed

One option is a **C/C++ distroless base** from the same Debian generation as the builder, such as the Debian 12 variant supporting the C++ runtime:

```dockerfile
# Structural suggestion: verify tags, digests, CPU, and real dependencies.
FROM debian:bookworm-slim AS build
RUN apt-get update \
    && apt-get install -y --no-install-recommends g++ \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /src
COPY main.cpp .
RUN g++ -O2 -o /out-app main.cpp

FROM gcr.io/distroless/cc-debian12:nonroot AS runtime
COPY --from=build /out-app /app
ENTRYPOINT ["/app"]
```

This is an **option to validate**, not a guarantee for every C++ binary. Check that the distroless image carries the `libstdc++`/glibc versions, CAs, and other dependencies your app requires. Pin digests and verify version support policies per organization standards.

### Debugging without a shell in the image

If `docker exec CONTAINER sh` reports no shell found, **never modify the production image to install a shell solely for debugging**. Alternatives:

- Build a **debug/test stage** sharing the runtime base or matching packages, plus `readelf`/`file`/`ldd`.
- Use `docker image inspect`, `docker logs`, and `docker cp` where appropriate to inspect metadata/logs and extract files for investigation.
- Run smoke tests on the final image through its actual `ENTRYPOINT`; no shell needed.
- Use debuggers or vendor-supplied `debug` image variants **in test environments**, checking exact tags first.
- On Kubernetes, use platform-supported debug tooling, keeping in mind such tools may not automatically mirror the target container's filesystem/dependencies.

**Warning:** running `ldd` inside a debug image from a different distro can resolve against the debug image's loader/libraries rather than the real runtime image. Static binary analysis and testing **the final runtime image** are both necessary.

## 11. Checking platforms when multi-stage builds target multiple CPUs

Library compatibility also depends on CPU architecture:

```text
linux/amd64   -> x86-64 ELF, x86-64 loader and .so libs
linux/arm64   -> AArch64 ELF, AArch64 loader and .so libs
linux/arm/v7  -> 32-bit ARM ELF, not arm64
```

If CI on an AMD64 runner builds a binary and copies it into an image tagged `linux/arm64`, Docker may assemble a valid ARM64 manifest while the binary remains the wrong architecture, triggering `exec format error`.

A Go cross-compilation Dockerfile pattern includes:

```dockerfile
FROM --platform=$BUILDPLATFORM golang:1.25 AS build
ARG TARGETOS
ARG TARGETARCH
RUN echo "target=$TARGETOS/$TARGETARCH"
```

`BUILDPLATFORM` sets where the compiler runs; `TARGETOS`/`TARGETARCH` specify the requested output. For C/C++ or Rust with native dependencies, cross-compiling requires a **target-appropriate** cross-toolchain/sysroot and libraries, not just flipping environment variables.

### Verification workflow with Buildx

```bash
docker buildx ls
docker buildx inspect

# When the builder supports the chosen platform:
docker buildx build --platform linux/amd64 \
  --target runtime --load -t abi-lab:amd64 .
```

Inspect in the build stage:

```bash
file /out/app
readelf -h /out/app
readelf -l /out/app
readelf -d /out/app
```

In `readelf -h`, the `Machine` field identifies the ELF architecture. With `file`, check format/architecture/linking type; with `readelf -l/-d`, check loader and dependencies.

To prove `linux/arm64` runs cleanly, ideally **run tests on a real ARM64 node** or properly configured emulation; a passing cross-compile alone does not verify runtime behavior.

## 12. Building compatibility checks into Dockerfiles and CI

### 12.1. Building a dedicated target to verify runtime

Lab 1 included this stage:

```dockerfile
FROM runtime AS verify
RUN /usr/local/bin/app
```

You can invoke it prior to publishing:

```bash
docker buildx build --progress=plain --target verify .
docker buildx build --progress=plain --target runtime \
  --load -t abi-lab:good .
docker run --rm abi-lab:good
```

The first command builds only `verify`; if the binary fails to launch inside the runtime filesystem, this step fails the build. For runtimes without a shell, use **exec form** of `RUN` (as supported by the Dockerfile frontend) or structure a compatible test stage avoiding `/bin/sh` in the final image.

In Lab 1, runtime was Debian slim, so shell-form `RUN` worked. Switching to distroless while keeping `RUN /usr/local/bin/app` causes `verify` **to fail due to missing `/bin/sh`**, even if the binary runs fine. Use exec form instead:

```dockerfile
FROM runtime AS verify
RUN ["/usr/local/bin/app"]
```

Exec-form `RUN` invokes the binary directly without a shell; the binary itself must still be executable and runnable during the `verify` build step.

### 12.2. Inspecting dependencies on the builder plus running inside runtime

A sound pipeline needs **both**:

| Check type | Where executed | What it catches | What it misses alone |
| --- | --- | --- | --- |
| `file`, `readelf`, `objdump` | Build/debug stage | ELF format, CPU, interpreter, NEEDED, version requirements | Does not prove runtime has required libraries |
| `ldd` on trusted binary | Environment with matching loader and libs | How libraries resolve in that environment | Misses lazy-loaded plugins and differing runtimes |
| Smoke test on runtime stage | Final image on target platform | Missing loader/.so, startup crashes | Does not prove all feature branches work |
| Functional integration tests | Runtime image + real/mocked dependencies | Native plugins, TLS, DNS, database clients | Uncovered branches if test suite is incomplete |
| SBOM/vulnerability scan | Released artifact, per platform | Present packages and known CVEs | Does not ensure ABI compatibility or functional correctness |

### 12.3. Minimal CI workflow example

```bash
# 1) Build and verify against the runtime filesystem itself:
docker buildx build --progress=plain --target verify .

# 2) Build the candidate release image:
docker buildx build --progress=plain --target runtime \
  --load -t abi-lab:candidate .

# 3) Smoke test the real container:
docker run --rm abi-lab:candidate

# 4) Only after passing, tag/push per release policy.
```

In multi-platform build environments, verification steps must run on matching platforms; runners lacking QEMU/native CPU support may be unable to execute target `RUN` steps. Use matrix runners or separate build from testing on target nodes.

**Never treat a successful Buildx push as proof of ABI compatibility.** Registries store artifacts by manifest and digest, whereas library loading is only verified when the binary actually executes in a matching runtime.

## 13. Impact of system libraries on supply chain security

Runtime libraries affect not only execution, but also **attack surface** and security updates:

1. **Choose trusted base images:** use maintained bases, pin digests for reproducibility, track patches and end-of-life dates.
2. **Install exact runtime packages:** include only needed packages, yet never strip libraries just to shrink size at the cost of breaking execution.
3. **Never copy libraries haphazardly from the builder:** risks mixing incompatible versions, untracked packages, or unpatched dependencies.
4. **Verify per architecture:** image variants can differ in packages and native binaries; test and scan per platform.
5. **Manage CA/trust stores:** apps making HTTPS calls need proper CAs; never disable certificate validation to "work around" missing CAs.
6. **Enforce non-root and proper mounts:** read-only filesystems, unprivileged users, and least privilege remain essential alongside ABI compatibility.
7. **Keep evidence:** store image digests, package versions, and ELF/smoke test results in the pipeline for production incident correlation.

When a project calls for minimal images, remove **unnecessary components**, not essential runtime libraries. A tiny image that fails to load the program is an unusable artifact.

## 14. Diagnosing library errors in production

Suppose a deployed service keeps restarting. Work through these steps in order:

### Step 1. Confirm exact container, image, and platform

```bash
docker context show
docker ps -a
docker inspect --format \
  'image={{.Image}} status={{.State.Status}} exit={{.State.ExitCode}}' \
  CONTAINER
docker image inspect --format '{{.Os}}/{{.Architecture}}' IMAGE
```

If using Compose, verify the project/service/container name, deployed tag/digest, and whether containers were recreated after image updates. On Kubernetes, compare node OS/CPU against the image manifest and inspect container logs/events.

### Step 2. Read startup errors

```bash
docker logs --tail 100 CONTAINER
```

If a container fails at the dynamic loader stage, application logs may be **empty**; runtime/daemon messages or deployment events carry the cause. Never conclude from empty logs that it is a network error or a silent app crash.

### Step 3. Classify the error before editing

| Symptom | Likely cause | How to check |
| --- | --- | --- |
| `exec format error` | Wrong CPU/OS, invalid executable format, script missing proper shebang | `file`, `readelf -h`, image platform, ENTRYPOINT |
| `not found` despite `ls` showing binary | `PT_INTERP` loader missing in runtime | `readelf -l`, check loader path in image |
| `libstdc++.so.6: cannot open shared object file` | Missing C++ runtime library | `readelf -d`, inspect packages in runtime |
| `libssl.so.3: cannot open shared object file` | Missing or wrong OpenSSL runtime version | Compare `DT_NEEDED` with runtime packages/libraries |
| `GLIBC_2.xx not found` | Runtime glibc lacks required symbol version | `readelf --version-info`, compare against runtime glibc |
| `GLIBCXX_3.4.xx not found` | Runtime `libstdc++` too old/incompatible | Symbol versions and runtime packages |
| `Permission denied` | Missing execute bit, `noexec` mount, or insufficient user privileges | `ls -l`, USER, mount options, security policies |
| Python addon / Node native module import fails | Missing `.so` for extension or ABI/architecture mismatch | Inspect extension ELF and test import inside final image |
| HTTPS certificate errors | Missing CA/trust store or clock/TLS misconfiguration | Inspect CA package, trust store, and test HTTPS |
| `/healthz` works yet other features fail | Lazy-loaded plugin/codec/library on another code path | Integration tests, controlled `LD_DEBUG` |

### Step 4. Cross-check the artifact against real runtime

On a trusted binary from the build stage, run:

```bash
file /out/app
readelf -h /out/app
readelf -l /out/app
readelf -d /out/app
readelf --version-info /out/app
```

Then verify **libraries inside the final image**, not only libraries on the CI host. A debug stage built on **the exact runtime base** helps inspect installed package versions. If the final image has no shell, inspect via separate debug tooling or invoke the entrypoint in a container for final confirmation.

### Step 5. Fix the root cause properly

- **Missing runtime package:** install the supported runtime package in the final stage, rebuild, and test; avoid pulling the entire toolchain.
- **glibc/musl mismatch:** match build/runtime ABI families or recompile for the target libc.
- **Symbol version drift:** build against an appropriate **runtime baseline** or update runtime base and dependencies cleanly.
- **Wrong architecture:** recompile for `TARGETARCH`, verify ELF, and test on the target platform.
- **Missing plugins/non-native data:** add genuinely needed modules, CAs, timezones, locales, or assets; test those branches.
- **Non-reproducible builds:** pin dependencies, track Dockerfiles/lockfiles and image digests, and archive verification evidence in CI.

Never "hot-patch" libraries inside a running production container and leave it that way. Recreating the container wipes writable-layer changes; fixes belong in **the Dockerfile, dependency manifests, and release pipeline**.

## 15. Extended hands-on exercises

### Exercise A — Adding a dynamic dependency

Modify Lab 1 to use a C/C++ library with its own runtime package, such as OpenSSL or an image-processing library. Identify:

1. The header/development package needed in the build stage.
2. The SONAME listed in `readelf -d`.
3. The runtime package needed in the final stage.
4. A test calling real functionality, not just `main()` printing a string.

Do not pick a random package merely to make `ldd` longer; the goal is mapping **build dependency → dynamic dependency → runtime package**.

### Exercise B — Moving runtime to a minimal image

Try switching Lab 1 to a Debian-family C++ distroless image. Without installing a shell in the release image, check:

- Are the right dynamic loader and `libstdc++` present?
- Does the image include a CA/trust store if features use HTTPS?
- How can the `verify` stage run using exec form without a shell?
- Can smoke and integration tests execute against the final image?

### Exercise C — Dual-architecture matrix

If a suitable builder and execution environments are available, build and test `linux/amd64` and `linux/arm64`. For each platform, record:

| Item to record | AMD64 | ARM64 |
| --- | --- | --- |
| ELF Machine (`readelf -h`) | Measured value | Measured value |
| Loader path (`readelf -l`) | Measured value | Measured value |
| DT_NEEDED | Actual list | Actual list |
| Runtime package versions | Actual value | Actual value |
| Smoke test | PASS/FAIL | PASS/FAIL |
| Native dependency integration test | PASS/FAIL | PASS/FAIL |

Never fabricate results for an untested CPU; this forms part of release verification evidence.

## 16. Self-check questions and answers

**Q1.** Why doesn't `COPY --from=build /out/app /app` guarantee a binary runs in the final image?

**Q2.** What are `PT_INTERP` and `DT_NEEDED`? Which tools inspect each field?

**Q3.** If Docker reports `No such file or directory` running `/app`, yet `ls -l /app` shows the file with execute permission, what should you check first?

**Q4.** Why can a C++ binary built on Debian/glibc fail on Alpine/musl even though both images are `linux/amd64`?

**Q5.** `libstdc++.so.6` is present, yet the app reports `GLIBCXX_3.4.xx not found`. What can you infer?

**Q6.** What is the difference between running `ldd` in the build stage vs. executing the binary in the runtime stage?

**Q7.** Why is `ldd` on the main executable insufficient to catch every native dependency of an application?

**Q8.** When is `CGO_ENABLED=0` helpful for `scratch` images? Why doesn't it solve CA/timezone and CPU compatibility on its own?

**Q9.** A distroless image has no `sh`. `RUN /app` in the verify stage fails. How can you avoid relying on a shell?

**Q10.** Why shouldn't you copy all of `/usr/lib` from builder to runtime to fix missing libraries?

**Q11.** A Java app handles normal endpoints fine yet fails on image processing with a native library error. Why?

**Q12.** Describe a CI checklist confirming an image runs properly on both AMD64 and ARM64.

### Suggested answers

1. `COPY` transfers only specified files; the loader and `.so` libraries required by the binary **are not automatically copied**.
2. `PT_INTERP` specifies the loader path (`readelf -l`); `DT_NEEDED` lists shared library dependencies (`readelf -d`).
3. Inspect the ELF interpreter/loader in the runtime image, and verify CPU architecture, permissions, and executable format.
4. The two libc families differ in ABI and loader; `linux/amd64` specifies OS/CPU architecture and **does not guarantee the same libc**.
5. The runtime `libstdc++` version may lack a symbol version required by the binary; cross-check version requirements and matching packages.
6. `ldd` in the builder uses the builder's libraries; running inside the final image catches missing loaders/libraries at runtime.
7. Plugins/native extensions can load **after startup** via `dlopen`/FFI/imports and do not appear in the main executable's `DT_NEEDED`.
8. It removes dynamic C dependencies in some pure-Go programs; however, runtime may still need CA/timezone data, configs, and matching OS/CPU binaries.
9. Use `RUN ["/app"]` (exec form) in the verify stage, or run smoke tests via `docker run` using the actual entrypoint.
10. Risks mixing glibc/loader versions, pulling untracked packages, bloating images, and increasing security risks.
11. The image-processing branch may lazily load a native library/plugin only when invoked; basic smoke tests never exercised that path.
12. Build target artifacts, inspect `file`/`readelf`, verify runtime libraries per platform, run smoke and integration tests on each node, and record digests and test evidence.

## Official references

- [Docker Docs — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): separate stages and `COPY --from`.
- [Docker Docs — Multi-platform builds](https://docs.docker.com/build/building/multi-platform/): builders, target OS/CPU, emulation, and cross-compilation.
- [Docker Docs — Image variants](https://docs.docker.com/docker-hub/image-library/trusted-content/): Debian/Alpine variants and musl/glibc considerations.
- [Docker Docs — glibc and musl compatibility](https://docs.docker.com/dhi/explore/security-concepts/glibc-musl/): comparing glibc and musl runtimes.
- [GNU C Library — Dynamic Linker Invocation](https://sourceware.org/glibc/manual/latest/html_node/Dynamic-Linker-Invocation.html): dynamic linker and ELF startup conditions.
- [GNU C Library — Dynamic Linker Hardening](https://sourceware.org/glibc/manual/latest/html_node/Dynamic-Linker-Hardening.html): inspecting binaries with `readelf`, dynamic symbols, and `DT_NEEDED`.
- [GNU C Library — Dynamic Linker Environment Variables](https://sourceware.org/glibc/manual/latest/html_node/Dynamic-Linker-Environment-Variables.html): `LD_DEBUG` and loader control variables.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `RUN`, `COPY --from`, `FROM`, build targets.
- [Debian — Package Search](https://packages.debian.org/): verifying exact packages containing runtime libraries per release.

**Key takeaway:** multi-stage builds only separate **artifacts** from toolchains; they **do not automatically solve ABI compatibility**. Inspect binaries with `file`/`readelf`, understand loaders and `DT_NEEDED`, ensure runtime carries compatible libraries and symbol versions, and **execute smoke/integration tests on the actual runtime image** for every supported platform. A small image only has value when the application actually runs reliably and can be updated securely.
