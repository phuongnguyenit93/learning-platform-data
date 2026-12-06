# Building for Target Platforms with --platform

## Learning Objectives

After this lesson, you will be able to:

- Read platform strings `os/architecture[/variant]` such as `linux/amd64`, `linux/arm64`, and `linux/arm/v7` accurately; distinguish the platforms of the **builder**, the **image**, and the **container host**.
- Use `docker buildx build --platform` to create images for **one** or **multiple** platforms; understand when to use `--load`, `--push`, or an OCI exporter.
- Explain how an image index/manifest list enables a single tag to distribute multiple variants by CPU architecture, rather than a single binary image running on every machine.
- Distinguish three multi-platform build approaches: **emulation**, **multiple native build nodes**, and **cross-compilation**; recognize the requirements, costs, and risks of each.
- Accurately use BuildKit automatic variables such as `BUILDPLATFORM`, `TARGETPLATFORM`, `TARGETOS`, and `TARGETARCH` in a Dockerfile.
- Complete a self-contained Go lab: build for AMD64/ARM64 using `--platform`, load each image individually for testing, and optionally export a multi-platform OCI image.
- Verify output with `docker image inspect` or `docker buildx imagetools inspect`, and diagnose platform errors, `exec format error`, and Docker Engine/Buildx limitations.

## 1. Why Must You Build for Target Platforms?

A container application might be built on a developer's machine with an ARM64 CPU yet deployed to AMD64 servers, or vice versa. A Docker image packages a filesystem and runtime configuration; it **does not automatically make a native binary for one CPU architecture run on another**.

For example:

- Development machine: Apple Silicon Mac, Docker Desktop running an ARM64-based Linux VM.
- Deployment host: Linux server with an x86-64 (AMD64) CPU.
- CI builder: Linux AMD64.
- Release: a single image tag serving both AMD64 and ARM64 nodes.

When creating a build, you must determine the **execution target** first, rather than letting the builder default to itself.

~~~mermaid
flowchart LR
    A["Dockerfile and source code"] --> B["Buildx / BuildKit builder"]
    B -->|"--platform linux/amd64"| X["AMD64 image variant"]
    B -->|"--platform linux/arm64"| Y["ARM64 image variant"]
    X --> Z["Image index at registry<br/>one tag, multiple manifests"]
    Y --> Z
    Z --> P["x86-64 Linux server<br/>selects AMD64"]
    Z --> Q["ARM64 Linux server<br/>selects ARM64"]
~~~

**Goal:** a build process capable of producing the right **artifact for each platform** and publishing them under verifiable identifiers. This differs from forcing a wrong-architecture image to run through emulation.

## 2. How to Read a Platform: OS, Architecture, and Variant

Docker/OCI represents a platform with these parts:

~~~text
os/architecture[/variant]
~~~

| Platform | Interpretation | Notes |
| --- | --- | --- |
| `linux/amd64` | Linux on the x86-64 CPU family. | Common on Intel/AMD servers; OCI/Docker name is `amd64`. |
| `linux/arm64` | Linux on 64-bit ARM. | Common on ARM servers, SBCs, and Apple Silicon via Linux VM. |
| `linux/arm/v7` | Linux on 32-bit ARM, variant v7. | Not synonymous with `arm64`; toolchain may need variant configuration. |
| `linux/386` | Linux on 32-bit x86. | Not all base images or dependencies still provide it. |
| `windows/amd64` | Windows containers on AMD64. | Has separate Windows kernel/base image requirements; Linux examples below do not apply. |

Host tool architecture names may differ from OCI names: `x86_64` typically corresponds to `amd64`, and `aarch64` typically corresponds to `arm64`. On ARM, variants such as `v7` can affect instruction sets and compiler configuration.

**Platform is not just the CPU.** A Windows AMD64 binary does not run directly inside a Linux AMD64 image because the OS/kernel interface differs. Even within the same `linux/amd64`, a missing dynamic loader, libc, or runtime library can still cause the program to fail.

### Three types of "architecture" to distinguish

| Scope | Question | Where to Check |
| --- | --- | --- |
| **Build platform** | On which OS/CPU do `RUN` instructions in the build stage actually run? | Builder node, `BUILDPLATFORM`. |
| **Target platform** | For which OS/CPU must the resulting image be built? | `--platform`, `TARGETPLATFORM`, inspect image metadata. |
| **Runtime platform** | Which OS/CPU does the deployment Docker Engine/node run? | `docker info` on the right daemon, node inventory. |

In native builds, the build platform and target platform usually match. In cross-compilation, they can differ **intentionally**.

## 3. How Does a Multi-Platform Tag Work?

A single image tag can reference an **OCI image index** (also known as a manifest list in Docker terminology). The image index points to **image manifests** corresponding to each platform; each manifest links to an image configuration and filesystem layers.

~~~mermaid
flowchart TD
    T["registry.example.org/team/api:1.0"] --> I["OCI image index<br/>digest: sha256:INDEX"]
    I --> M1["Manifest linux/amd64<br/>digest: sha256:AMD64"]
    I --> M2["Manifest linux/arm64<br/>digest: sha256:ARM64"]
    M1 --> C1["AMD64 config + layers"]
    M2 --> C2["ARM64 config + layers"]
~~~

The values `sha256:INDEX`, `sha256:AMD64`, and `sha256:ARM64` in the diagram are **illustrative labels only**, not usable digests.

When a Docker Engine pulls a multi-platform tag, the registry returns metadata so the client/runtime selects the manifest matching the requested platform or the daemon's platform (depending on the command). That is why **the same tag** can be pulled and run on two different machine types without needing separate `api-amd64` and `api-arm64` names.

### Index digest, manifest digest, and image ID are different

| Identifier Type | Object Typically Identified | Key Notes |
| --- | --- | --- |
| **Index digest** | An OCI index containing multiple manifests/platforms. | Pinning an index usually keeps the set of manifests it references unchanged. |
| **Manifest digest** | The manifest of one specific image. | May represent only a single platform. |
| **Image ID** | In the Docker image model, the digest of the image config JSON. | Should not be confused with manifest or index digests. |
| **Layer DiffID** | Uncompressed filesystem layer content. | Differs from the compressed blob digest distributed by the registry. |

Do not assume that seeing the same `repository:tag` guarantees two machines ran the **same binary**. With multi-platform tags, they commonly run **two different binary variants published together**. When traceability is needed, record the index digest, platform, and selected manifest/digest explicitly.

## 4. `--platform` at Build Time Differs from Pull and Run

The `--platform` option appears in multiple Docker commands but answers different questions:

| Command | Example | Primary Meaning |
| --- | --- | --- |
| **Build** | `docker buildx build --platform linux/arm64 ...` | Requests building the **resulting image** for ARM64. |
| **Pull** | `docker pull --platform linux/arm64 alpine:3.21` | Requests fetching the ARM64 variant of the image from the registry. |
| **Run** | `docker run --platform linux/arm64 ...` | Requests the runtime to select/run an available or pullable ARM64 variant. |

**Do not confuse these operations:**

- `docker run --platform linux/arm64` does not recompile an AMD64 application into ARM64.
- `docker pull --platform linux/arm64` does not automatically turn an AMD64-only manifest image into a multi-platform one.
- `docker buildx build --platform linux/arm64` sets the **build target**, but the Dockerfile and toolchain must be capable of producing a matching artifact.

### Single- and multi-platform build syntax

~~~bash
# Single platform
docker buildx build --platform linux/amd64 -t myapp:amd64 .

# Two platforms
docker buildx build --platform linux/amd64,linux/arm64 \
  -t registry.example.org/team/myapp:1.0 --push .
~~~

Image and registry names in this block are illustrative. For the multi-platform command, `--push` requires a real registry, push permissions, and a builder and Dockerfile supporting those platforms.

## 5. Identifying Engine Platform and Builder Capabilities

Before building, check the **right Docker context** and **builder**:

~~~bash
docker context show
docker info --format 'Engine={{.Name}} OSType={{.OSType}} Arch={{.Architecture}}'
docker buildx ls
docker buildx inspect --bootstrap
~~~

If using a named builder:

~~~bash
docker buildx inspect BUILDER_NAME --bootstrap
~~~

Replace `BUILDER_NAME` with the real name. Details to note:

- `docker context show`: Which Docker Engine is the CLI talking to?
- `docker info`: OS/architecture of the daemon, which may be inside a Linux VM if using Docker Desktop.
- `docker buildx ls`: builders, drivers, and platforms advertised as supported.
- `docker buildx inspect --bootstrap`: builder node details, including `Platforms`.

**Important warning:** The reported `Platforms` list indicates capabilities the builder recognizes, **not a guarantee that every Dockerfile will build or run successfully**. Package managers, native binaries, base images, and kernel support can still cause failures. If a builder has multiple nodes, each node may have different platforms.

### Choosing the right Buildx driver

| Driver | Characteristics | Output Notes |
| --- | --- | --- |
| `docker` | BuildKit integrated with Docker Engine. | Usually auto-loads the image into the daemon's image store. |
| `docker-container` | BuildKit runs in a separate builder container. | Without an explicit output, results may **stay in build cache only**; use `--load`, `--push`, or an exporter. |
| `remote` / `kubernetes` | BuildKit runs on separate infrastructure. | Verify nodes/platforms and specify an explicit output exporter. |

With Docker Build Cloud, auto-load rules apply in certain tagged single-platform cases; therefore, do not assume **every** builder other than `docker` always shares identical default behavior. In the lab, we will use `--load` explicitly to avoid relying on defaults.

## 6. Three Ways to Execute Cross-Platform Builds

When requesting `--platform linux/arm64` on a builder with an AMD64 CPU, BuildKit must either have a way to execute steps requiring ARM64 programs or a way **not to run ARM64 binaries** during the build phase.

### 6.1. Emulation via QEMU/binfmt

The builder can use binfmt and QEMU mechanisms to run certain non-native architecture programs. Docker Desktop usually includes built-in emulation support for many scenarios; standalone Linux Docker Engine may require additional host configuration by an administrator.

Pros:

- Fits Dockerfiles using standard `RUN` commands when base images exist for the target platform.
- Can be adopted quickly for projects that do not natively support cross-compilation.

Limitations:

- Builds are typically slower than native, especially CPU-heavy compilation or compression tasks.
- May encounter missing syscall support, QEMU/binfmt limitations, or specialized software failures.
- If `RUN` needs native tools/libraries and the package repository does not support the target architecture, emulation cannot fix that.

Do not install binfmt yourself using a `--privileged` container on a production or shared host. Changing emulation support is a host administration operation that must follow approved infrastructure procedures.

### 6.2. Multiple native build nodes

Buildx can orchestrate nodes of different architectures, such as an AMD64 node and an ARM64 node, so each variant runs its steps natively on the matching node.

Pros:

- Usually faster and more compatible than emulation for heavy build steps.
- Can leverage separate caches and CPU capacity on each node.

Limitations:

- Requires managing multiple builder nodes, credentials, and network/registry connectivity.
- Must consider access permissions for source, secrets, cache, and toolchain consistency.
- Multi-platform build outputs still require a suitable exporter to assemble/publish the image index.

### 6.3. Cross-compilation

The compiler **runs on the build platform**, yet produces a binary for the target platform. This is an attractive option for languages like Go or Rust when dependencies and toolchains allow it.

For example, an AMD64 builder can run the AMD64 Go compiler and emit an ARM64 executable. We do not need to run an ARM64 binary during the compilation step, avoiding QEMU for that part.

~~~mermaid
flowchart LR
    A["Builder linux/amd64"] -->|"Runs amd64 compiler"| B["Compile Go"]
    C["TARGETOS=linux<br/>TARGETARCH=arm64"] --> B
    B --> D["Binary linux/arm64"]
    D --> E["Runtime image linux/arm64"]
~~~

**Limitations:** Cross-compilation does not automatically solve every dependency involving CGO, native libraries, assembly, plugins, or applications that can only be built on the target OS. You must verify toolchain, flags, platform, link/runtime dependencies, and run tests on the target device.

| Strategy | When to Prefer | Main Risk |
| --- | --- | --- |
| Emulation | Standard builds with a few cross-architecture steps and moderate speed needs. | Slow; not every program works. |
| Native multi-node | Frequent multi-platform builds with high volume. | Node management, resources, and CI security. |
| Cross-compilation | Toolchain supports it and target binaries can be emitted from a native builder. | Wrong flags/ABI, native dependencies, lack of runtime testing. |

## 7. BuildKit's Automatic Platform Variables

BuildKit defines automatic build arguments in the **global scope** of a Dockerfile:

| Variable | Meaning | Example |
| --- | --- | --- |
| `BUILDPLATFORM` | Platform of the node executing the build. | `linux/amd64` |
| `BUILDOS` | OS component of the build platform. | `linux` |
| `BUILDARCH` | Architecture component of the build platform. | `amd64` |
| `BUILDVARIANT` | Variant of the build platform, if any. | May be empty |
| `TARGETPLATFORM` | Platform of the resulting image in this build. | `linux/arm64` |
| `TARGETOS` | OS component of the target. | `linux` |
| `TARGETARCH` | Architecture component of the target. | `arm64` |
| `TARGETVARIANT` | Target variant, if any. | `v7` |

Key point: These arguments are available in **global scope** and can be used in `FROM --platform=$BUILDPLATFORM`. However, to **read them inside a stage via `RUN`**, you must redeclare `ARG` inside that stage **without hardcoding a value**:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM alpine:3.21 AS build
ARG BUILDPLATFORM
ARG TARGETPLATFORM
ARG TARGETOS
ARG TARGETARCH
RUN echo "build=$BUILDPLATFORM target=$TARGETPLATFORM"
RUN echo "target os=$TARGETOS arch=$TARGETARCH"
~~~

If you run:

~~~bash
docker buildx build --platform linux/arm64 --progress=plain .
~~~

On a native AMD64 builder, the log output from the two `RUN echo` lines may show `build=linux/amd64` and `target=linux/arm64`. Actual results depend on the node Buildx selects; do not assume the builder is always AMD64.

### Why should `FROM --platform=$BUILDPLATFORM` only be placed on a build stage?

This directive requests pulling a **base image that runs on the builder's platform**, allowing the compiler to run natively during the build phase. For the **runtime stage**, normally **do not fix `--platform`** and let it inherit the target platform from the build command.

~~~dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM golang:1.25-alpine AS build
ARG TARGETOS
ARG TARGETARCH
# Run native compiler and compile for target...

FROM scratch AS runtime
# Runtime stage carries the platform specified by --platform.
COPY --from=build /out/app /app
ENTRYPOINT ["/app"]
~~~

Conversely, writing `FROM --platform=linux/amd64 ...` as a **constant** in a shared runtime stage locks the Dockerfile to AMD64 and may trigger Docker build check warnings. Pass the target via **`--platform` on the CLI**, unless you are intentionally crafting a specialized stage for one specific architecture.

## 8. Self-Contained Lab: Building a Go Binary for AMD64 and ARM64

This lab focuses on **the meaning of `--platform`**; the small program simply prints the actual OS/architecture from the Go runtime and exits. We do not need packages outside the Go standard library, nor a database, private registry, or source code from another repository.

**Prerequisites:**

- Docker Engine running Linux containers and Docker CLI/Buildx.
- Network access to pull base image `golang:1.25-alpine` and bootstrap the builder on first use.
- Permission to create a `docker-container` builder in a **lab** Engine, not production.
- Sufficient CPU/disk; downloading the Go toolchain the first time can be large.
- Multiline commands use Bash/Zsh syntax; on PowerShell, write the command on one line or switch the line continuation character.

### 8.1. Prepare the context

Create a `platform-lab/` directory with these files:

~~~text
platform-lab/
├── Dockerfile
├── go.mod
├── cmd/
│   └── platform-demo/
│       └── main.go
└── .dockerignore
~~~

Contents of `go.mod`:

~~~go
module example.com/platform-demo

go 1.23
~~~

Contents of `cmd/platform-demo/main.go`:

~~~go
package main

import (
    "fmt"
    "runtime"
)

func main() {
    fmt.Printf("hello from %s/%s\n", runtime.GOOS, runtime.GOARCH)
}
~~~

Contents of `.dockerignore`:

~~~dockerignore
.git
.env
.env.*
*.log
out/
dist/
~~~

The application uses no CGO or external libraries, making the lab well suited for cross-compilation. `go.mod` keeps an illustrative module name and a language version lower than the toolchain in the build stage.

### 8.2. Write the Dockerfile

~~~dockerfile
# syntax=docker/dockerfile:1

# Run the Go toolchain on the builder's native platform.
FROM --platform=$BUILDPLATFORM golang:1.25-alpine AS build

ARG BUILDPLATFORM
ARG TARGETPLATFORM
ARG TARGETOS
ARG TARGETARCH

WORKDIR /src
COPY go.mod ./
COPY cmd/ ./cmd/

RUN echo "builder=$BUILDPLATFORM target=$TARGETPLATFORM"
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -o /out/platform-demo ./cmd/platform-demo

# Create a small runtime image without compiler or shell.
FROM scratch AS runtime
COPY --from=build /out/platform-demo /platform-demo
USER 65532:65532
ENTRYPOINT ["/platform-demo"]
~~~

Analysis:

1. `FROM --platform=$BUILDPLATFORM` fetches a Go compiler matching **where the build runs**, avoiding running the target-platform Go toolchain under QEMU in this example.
2. `ARG TARGETOS` and `ARG TARGETARCH` are declared **inside the stage** so `RUN` receives the right values from BuildKit.
3. `GOOS` and `GOARCH` direct Go to emit a binary for the target OS/CPU. `CGO_ENABLED=0` avoids C library dependencies in this simple lab.
4. `FROM scratch` creates a final stage with no OS userspace; `COPY --from` transfers only the compiled binary.
5. `USER 65532:65532` sets a non-root runtime identity. In this lab, the app only prints output and does not write to the filesystem.
6. The binary needs no shell; therefore `docker exec ... sh` will not work on this runtime image, and that is **not a build error**.

**Example limitations:** A Go application using CGO, specialized DNS/user lookups, timezones, CA certificates, or dynamic libraries may require extra files and a more complex toolchain when running from `scratch`. Do not copy this Dockerfile straight into production while ignoring real runtime dependencies.

### 8.3. Check builders before creating a new one

On the lab Docker Engine, from inside the `platform-lab/` directory:

~~~bash
docker context show
docker buildx ls
docker image ls platform-demo
~~~

If the builder name `platform-lesson-builder` or images `platform-demo:amd64`/`platform-demo:arm64` are already used by someone else, **choose your own names** for the entire lab. Do not delete resources that do not belong to the exercise.

Create a new builder:

~~~bash
docker buildx create \
  --name platform-lesson-builder \
  --driver docker-container \
  --bootstrap

docker buildx inspect platform-lesson-builder --bootstrap
~~~

Do not use `--use` so you do not change someone else's default builder. Each build will select the builder via `--builder platform-lesson-builder`. Using `docker-container` lets you clearly observe the need for `--load` if you want the image to appear in the local Docker Engine.

### 8.4. Build the linux/amd64 image separately

~~~bash
docker buildx build \
  --builder platform-lesson-builder \
  --platform linux/amd64 \
  --progress=plain \
  --tag platform-demo:amd64 \
  --load \
  .
~~~

The critical value is **`--platform linux/amd64`**: BuildKit passes `TARGETOS=linux`, `TARGETARCH=amd64` into the Go compilation stage. `--load` requests loading the single-platform image into Docker Engine for verification.

Verify:

~~~bash
docker image inspect --format 'OS={{.Os}} Arch={{.Architecture}} ID={{.Id}}' platform-demo:amd64
docker image ls platform-demo
~~~

Expect metadata showing `OS=linux` and `Arch=amd64`. **Only run the binary when the host/runtime can execute this platform**:

~~~bash
# Run when Docker Engine is native amd64 or has appropriate emulation
docker run --rm --platform linux/amd64 platform-demo:amd64
~~~

On an AMD64 host, the program typically prints:

~~~text
hello from linux/amd64
~~~

On an ARM64 host **without QEMU/binfmt**, you can **build and inspect successfully**, yet `docker run --platform linux/amd64` will fail. This is the difference between **being able to produce a binary** and **being able to execute the binary**.

### 8.5. Build the linux/arm64 image separately

~~~bash
docker buildx build \
  --builder platform-lesson-builder \
  --platform linux/arm64 \
  --progress=plain \
  --tag platform-demo:arm64 \
  --load \
  .
~~~

Verify:

~~~bash
docker image inspect --format 'OS={{.Os}} Arch={{.Architecture}} ID={{.Id}}' platform-demo:arm64
docker image ls platform-demo
~~~

Expect `Arch=arm64`. Only run when the Engine host is ARM64 or supports emulation:

~~~bash
# Do not run on an amd64 host without emulation
docker run --rm --platform linux/arm64 platform-demo:arm64
~~~

Successful output will be:

~~~text
hello from linux/arm64
~~~

The **two lab tags** let you compare two single-platform images via inspect. They do not create a **multi-platform image index** merely by applying two tag names.

### 8.6. Optional: export a multi-platform OCI image index to a file

If you do not yet have a registry to push to, you can use the OCI exporter where Buildx/BuildKit supports it:

~~~bash
# Run from inside platform-lab; write archive to parent directory
# to avoid pulling the archive into the build context on the next build.
docker buildx build \
  --builder platform-lesson-builder \
  --platform linux/amd64,linux/arm64 \
  --progress=plain \
  --output type=oci,dest=../platform-demo-multi.oci.tar \
  .
~~~

This is an **OCI image layout archive**, not a directory that can be run directly. In an environment with `tar`, you can inspect it:

~~~bash
tar -tf ../platform-demo-multi.oci.tar
~~~

The archive typically contains `oci-layout`, `index.json`, and `blobs/sha256/...`. These are the components of the OCI format. To analyze the index/manifests further, use appropriate OCI tools or a supported import/registry process; `docker image ls` does not automatically gain a new image just because you exported an archive to a file.

If your current backend version does not support the OCI exporter as configured above, note the error message and inspect the driver/capabilities; do not blindly switch to `type=tar` because a **filesystem tar is not equivalent to an OCI image archive**.

### 8.7. Clean up the lab

~~~bash
docker image ls platform-demo

# Remove only the two tags created by the lab once no containers use them.
docker image rm platform-demo:amd64 platform-demo:arm64

# Remove only the builder created for the lab.
docker buildx ls
docker buildx rm platform-lesson-builder
~~~

The file `../platform-demo-multi.oci.tar` and the source directory remain on the learning machine; delete them manually only when no longer needed. If removal fails because a container is using the image or the builder belongs to other work, **stop and investigate**—do not add `--force` reflexively. Never run `docker system prune -a` on a shared system.

## 9. Publishing One Tag Containing Both AMD64 and ARM64 to a Registry

In CI/CD with a private registry, the workflow typically builds multiple platforms and then **pushes a single tag containing an index**:

~~~bash
# TEMPLATE: replace registry/name and verify push permissions before running.
docker buildx build \
  --builder platform-lesson-builder \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.org/team/platform-demo:1.0 \
  --push \
  .
~~~

The path `registry.example.org` is a placeholder, not a registry provided by this lab. To run for real, you must have an existing builder, valid registry/credentials, and push access. When the build succeeds for two platforms, the registry can serve the corresponding OCI image index/manifest list.

**Why push instead of `--load` for multi-platform?**

- Docker Engine using the **classic image store** has limitations loading a multi-platform image/index into the local store; `--load` is typically used for **a single platform**.
- Docker Engine with the **containerd image store** and compatible versions can handle multi-platform images better; do not treat classic store limitations as an immutable rule.
- A registry is a convenient place for AMD64/ARM64 nodes to pull the matching variant from **one release tag**.

### Choosing target platforms per build

In many cases, you only want to publish a single variant to run on an AMD64-only cluster:

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --tag registry.example.org/team/platform-demo:1.0-amd64 \
  --push \
  .
~~~

Conversely, for clusters with both architectures, use `--platform linux/amd64,linux/arm64` and verify the index in the registry. **Do not add platforms unsupported by the runtime/toolchain just to make the platform list look complete.**

## 10. Inspecting Image Index, Manifest, and Exact Platform After Push

After a real push to a registry, run:

~~~bash
docker buildx imagetools inspect registry.example.org/team/platform-demo:1.0
~~~

Output typically includes the digest of the image index and the manifests described per platform. When raw metadata content is needed:

~~~bash
docker buildx imagetools inspect --raw \
  registry.example.org/team/platform-demo:1.0
~~~

In some modern images, the index also includes **manifests for provenance/SBOM attestations** with a platform like `unknown/unknown` or separate annotations. Do not rush to conclude an image has the "wrong architecture" simply because you see extra non-runnable descriptors; distinguish **runnable platforms** from **metadata/attestations**.

### Verifying each layer

| What to Prove | Tool and Inspection Target | Do Not Overclaim |
| --- | --- | --- |
| Which target platforms the builder knows | `docker buildx inspect --bootstrap` | Does not guarantee every instruction can run. |
| A single-platform image is loaded in Engine | `docker image inspect IMAGE` | Does not prove the registry has the image. |
| Registry has index/manifests | `docker buildx imagetools inspect REPO:TAG` | Does not prove the application runs healthy. |
| Actual binary matches OS/arch | Runtime test on target node or suitable binary analysis tool | Image label `Architecture` does not fix a wrong binary. |
| Real container runs the right image | `docker container inspect`, logs, and smoke tests | Merely seeing status running does not prove endpoints are healthy. |

**Be careful with tags:** `:1.0` can change if the publisher pushes again. For exact release reproducibility, record and pin verified digests; evaluate the role of the **index digest** versus the **per-platform manifest digest** in your deployment system.

## 11. Architecture-Correct Dockerfiles: Common Design Mistakes

### 11.1. Only setting `--platform` while `COPY`ing a prebuilt binary from the host

~~~dockerfile
FROM alpine:3.21
COPY ./bin/server /usr/local/bin/server
ENTRYPOINT ["/usr/local/bin/server"]
~~~

If `./bin/server` is only an AMD64 binary, and you run:

~~~bash
docker buildx build --platform linux/arm64 --tag server:arm64 --load .
~~~

The builder can produce an image declaring ARM64, yet the `server` file **is not recompiled just because of the `--platform` flag**. When actually run, it may fail with `exec format error`.

Fix: compile from source in an appropriate stage using `TARGETARCH`/`TARGETOS`, or ensure the pipeline supplies the right platform artifact; then verify the binary and run smoke tests.

### 11.2. Hardcoding `FROM --platform=linux/amd64` in a shared Dockerfile

~~~dockerfile
# Discouraged for a multi-platform runtime stage
FROM --platform=linux/amd64 alpine:3.21
~~~

This hardcoding narrows reusability and can trigger build check warnings. If you want a default platform selection, omit the flag on `FROM` and pass `--platform` via CLI. The exception is a stage **intentionally** designed for a single architecture, where the stage name and build logic should reflect that decision.

### 11.3. Confusing `BUILDARCH` with `TARGETARCH`

~~~dockerfile
FROM --platform=$BUILDPLATFORM golang:1.25-alpine AS build
ARG BUILDARCH
ARG TARGETARCH
RUN echo "compiler runs on $BUILDARCH; binary must target $TARGETARCH"
~~~

With an AMD64 builder and ARM64 target, using `GOARCH=$BUILDARCH` yields an AMD64 binary. To cross-compile properly, use **`TARGETARCH`**. `BUILDARCH` identifies the toolchain/builder environment, not the deployment target.

### 11.4. Assuming every base image has all variants

An image tag may exist only for `linux/amd64` or only certain architectures. When `FROM` selects a base image missing for the target, BuildKit may report `no match for platform in manifest` or similar.

Fix this by inspecting the base image index/registry; if the publisher does not release the variant, choose another base or build a suitable base—you cannot simply add `--platform` to conjure up a nonexistent variant.

## 12. Cache and Size in Multi-Platform Builds

BuildKit can reuse some shared results when the Dockerfile/context matches, yet many layers and compile outputs are **platform-dependent**, especially layers containing native executables, distro packages, or `RUN` commands running on the target architecture.

Impacts include:

- Source code and plain-text config files can be reused as identical content.
- Toolchains, package manager caches, binaries, and filesystem layers differ by platform.
- Cache keys can include platform, build args, snapshots, and builder configuration.
- A multi-platform image index adds metadata referencing multiple manifests; total repository size does not equal the size of one single-platform image.
- Cache on a new CI runner may not be imported unless `--cache-from` is configured.

CI example with external cache:

~~~bash
# Sample requiring an appropriate registry and permissions.
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --cache-from type=registry,ref=registry.example.org/team/app:buildcache \
  --cache-to type=registry,ref=registry.example.org/team/app:buildcache,mode=max \
  --tag registry.example.org/team/app:1.0 \
  --push \
  .
~~~

**Separate cache from images:** Ref `:buildcache` is for BuildKit import/export, whereas `:1.0` is the release image. Never treat cache as a deployable image. Caches shared across branches/runners have trust boundaries and write permissions that must be protected.

### A note on size

Do not add up the `SIZE` numbers of each image/platform and conclude disk or registry usage equals that sum. Layers can be shared, compressed, and content-addressed; separate caches can also consume additional space.

## 13. Reproducibility and Supply Chain Security

Building for the right architecture is a **necessary condition**, not sufficient for a safe release.

| Risk | Recommended Measure |
| --- | --- |
| Base image tags change over time | Use explicit versions; pin digests for reproducibility and proactively apply patches. |
| Same tag, yet two variants have different dependencies | Inspect SBOMs, dependencies, and security **per platform**. |
| Binary carries ARM64 metadata despite actually being compiled for AMD64 | Use `TARGETOS`/`TARGETARCH` properly, analyze artifacts, and run runtime tests on the target host. |
| ARM64 build relies on QEMU and CI runs too slowly | Consider cross-compilation or native ARM64 runners; measure CPU/network/cache. |
| Build secrets leak into layers or registry cache | Never `COPY` credentials; use BuildKit secret/SSH mounts and verify scripts do not write secrets to artifacts. |
| Image index changes under the same tag | Record digests, manage promotion/signing, and enforce CI verification steps. |
| Registry push succeeds yet production nodes still fail to run | Run smoke tests on target architecture, verify runtime dependencies, health, and configuration. |

### Never use platform labels as proof of binary safety

`docker image inspect` may show `Architecture=arm64` because the output image config states so. That does not prove every executable in the filesystem is ARM64 or free of vulnerabilities. An image can contain multi-architecture scripts, wrong-architecture binaries, incompatible libraries, or a wrapper downloading extra data at runtime.

For real applications, verify all of the following:

1. Provenance/source/commit of the build.
2. Toolchain and cross-compile flags.
3. Per-platform dependencies, SBOMs, and vulnerability scans.
4. Manifest/index digests and signatures/attestations if required by policy.
5. Smoke/integration tests on target infrastructure.

## 14. Docker Compose: Build Platform and Runtime Platform

Compose has two scopes to distinguish:

- `services.<name>.platform`: platform requested when **running the service container**; may also affect image/build selection according to Compose rules.
- `services.<name>.build.platforms`: list of platforms **to build the image for**. When building a multi-platform list, output capability also depends on the builder/image store/registry.

Example of a **single-platform service** running AMD64:

~~~yaml
services:
  api:
    image: example/api:local-amd64
    platform: linux/amd64
    build:
      context: .
      dockerfile: Dockerfile
      platforms:
        - linux/amd64
~~~

Unlike the multi-platform registry example, this configuration requests an AMD64 variant for the service. If run on an ARM64 host without emulation support, the container may fail to start even if the build succeeded.

A build configuration for multi-platform release can declare:

~~~yaml
services:
  api:
    image: registry.example.org/team/api:1.0
    build:
      context: .
      platforms:
        - linux/amd64
        - linux/arm64
~~~

**Do not assume** `docker compose up --build` will push an image index to a registry or load a multi-platform index into the classic image store. Use a build/push workflow with Buildx or supported Compose settings and verify the actual output. Compose properties also depend on plugin/backend versions; run `docker compose config` to inspect the resolved configuration.

When a service runs on a multi-platform cluster, normally **do not pin a single platform at runtime** if the goal is for each node to select its native variant from a multi-platform tag. Check the rules of your actual orchestrator.

## 15. Symptom-Based Troubleshooting

| Symptom | First Likelihood | Verification and Fix |
| --- | --- | --- |
| `no matching manifest for linux/arm64` | Base image/registry lacks an ARM64 manifest. | `docker buildx imagetools inspect BASE:TAG`; pick a base with the matching variant. |
| `exec format error` when running ARM64 image on AMD64 | Missing emulation or binary inside image has wrong architecture. | Compare Engine/target, check binary, QEMU/binfmt runner; prefer native runtime. |
| AMD64 build works, ARM64 fails in `RUN` | Missing/broken QEMU, missing native package, or architecture-dependent build step. | Check BuildKit logs and node platform; consider cross-compile/native runner. |
| Build is very slow with `--platform linux/arm64` on AMD64 host | Emulation for compiler/package manager. | Choose `FROM --platform=$BUILDPLATFORM` + cross-compile if toolchain supports it, or use a native ARM64 node. |
| `TARGETARCH` is empty in `RUN` | `ARG TARGETARCH` not declared inside the stage. | Redeclare `ARG` without a value before `RUN`. |
| Image inspects as ARM64 yet binary fails on ARM64 | Dockerfile `COPY`ed an AMD64 binary or wrong compile flags. | Use `TARGETOS`/`TARGETARCH`, inspect executable, test on real ARM64. |
| Buildx reports success, `docker image ls` shows no image | Builder driver does not auto-load and output exporter is missing. | Check `docker buildx ls`; use `--load` for single-platform or `--push`. |
| Multi-platform `--load` errors out | Classic image store/driver/exporter does not support multiple platforms. | Use `--push` or OCI archive; check containerd image store support. |
| `docker run --platform linux/arm64` reports unsupported | Runtime host is not native and lacks emulation. | Check daemon, binfmt/QEMU, run on real ARM64; rebuilding does not fix runtime capability. |
| Pushed image has index but lacks ARM64 manifest | Build did not publish ARM64 as intended or registry output differed from expectation. | `docker buildx imagetools inspect` and compare build command/logs. |
| `unknown/unknown` manifest appears in index | Attestation/SBOM descriptor, not a runnable platform. | Inspect media type/annotations and the real Linux manifests. |
| Compose runs wrong variant | Wrong fixed `platform`, local image differs from registry, or wrong context. | `docker compose config`, inspect image/runtime and target engine. |
| CI cache issues between architectures | Differing platform/cache keys, cache refs, builders, or permissions. | Check each Buildx node, cache import/export, and logs. |
| Multi-platform image builds yet runtime lacks libraries | Cross-compile missed dependencies or runtime base has wrong ABI. | Check CGO, libc/loader, shared libraries, and test each platform. |

### Short diagnostic workflow

1. **Select the right Docker Engine and builder**: `docker context show`, `docker buildx ls`.
2. **Confirm target**: Is it `linux/amd64`, `linux/arm64`, or another variant?
3. **Confirm base image source**: Does the registry have a manifest for that platform?
4. **Confirm build execution method**: QEMU, native node, or compiler cross-compile?
5. **Read BuildKit logs**: `docker buildx build --progress=plain ...`; locate the specific failing step.
6. **Check where the image is exported**: local Engine, registry image index, or OCI archive?
7. **Verify the artifact and run on the real platform**: Docker metadata + binary compatibility + smoke test.

Do not try to fix every error by adding `--privileged`, forcing `FROM --platform=linux/amd64`, or wiping the entire cache. Those actions can mask the real root cause or weaken host security.

## 16. Case Study: ARM64 Laptop, AMD64 Production

A team develops a Go API on ARM64 laptops, while production consists of Linux AMD64 servers. The old pipeline built a binary on the laptop and `COPY`ed it into the image. Because the Dockerfile used `FROM alpine`, the build could succeed on ARM64, yet once pushed to AMD64 servers the application failed to start.

**Analysis:**

- The base image may be selected properly by the Dockerfile, yet the binary `COPY`ed from the laptop is still ARM64.
- Running `docker buildx build --platform linux/amd64` **without changing how the binary is created** does not recompile the prebuilt artifact.
- You must move compilation into a target-aware build stage: `FROM --platform=$BUILDPLATFORM golang...`, `ARG TARGETOS`, `ARG TARGETARCH`, and `GOOS/GOARCH`.
- Then build the right-platform runtime image and test on Linux AMD64.

**Remediation workflow:**

1. Move compilation into the Dockerfile/CI using controlled source.
2. Use `--platform linux/amd64` when building to produce the production variant.
3. Verify with `docker image inspect` after `--load`, or `imagetools inspect` after `--push`.
4. Test on a real AMD64 environment, inspect logs, and observe endpoints.
5. If production expands with ARM64 nodes, add `linux/arm64` to the target list and publish a multi-platform image index.

**Takeaway:** An "architecture-correct image" comprises **metadata, base layers, binaries, and runtime dependencies**. Changing tags or manifests does not replace proper compilation and testing workflows.

## 17. Self-Check Questions

**Question 1.** An image tag has manifests for both AMD64 and ARM64. Does the registry store a single binary that runs on both architectures?

*Hint:* No. The image index can point to two manifests/configs/layers containing two different binaries, each suited to its own platform.

**Question 2.** On an AMD64 builder, does setting `--platform linux/arm64` force the compiler to run under QEMU?

*Hint:* No. With cross-compilation and `FROM --platform=$BUILDPLATFORM`, the compiler can run natively on AMD64 and emit an ARM64 binary.

**Question 3.** `TARGETARCH` is used in `RUN` yet is always empty. What do you check?

*Hint:* Automatic platform variables in global scope must be redeclared via `ARG TARGETARCH` inside the build stage.

**Question 4.** Why should you avoid hardcoding `FROM --platform=linux/amd64` in a runtime stage meant to build for both AMD64 and ARM64?

*Hint:* It pins the stage to AMD64, defeating multi-platform builds; let the runtime stage use the target from the `--platform` flag.

**Question 5.** You pass `--platform linux/arm64` yet `COPY bin/app` copies an AMD64 binary. Will the image automatically run on ARM64?

*Hint:* No. `--platform` does not recompile pre-existing files; you must build the right-architecture binary and verify it.

**Question 6.** Buildx succeeds for two platforms, yet `docker image ls` shows no local tag. Is the build definitely broken?

*Hint:* Not necessarily. A `docker-container` builder may keep results in cache if no exporter is chosen. Multi-platform builds typically push to a registry or export an OCI archive.

**Question 7.** Why is `docker buildx imagetools inspect` better suited than `docker image inspect` for verifying a pushed image index?

*Hint:* `imagetools` queries the registry and reveals the manifests/platforms of the image index; `image inspect` only reads local image data from the daemon.

**Question 8.** Is having an ARM64 platform in the image index enough to conclude the service will run in ARM64 production?

*Hint:* No. You must verify binaries/ABI/dependencies and execute smoke/integration tests on the target node.

**Question 9.** Is `linux/arm/v7` synonymous with `linux/arm64`?

*Hint:* No. One is 32-bit ARM variant v7 and the other is 64-bit ARM; toolchains, binaries, and base images can differ.

**Question 10.** When an image index includes an extra `unknown/unknown` descriptor, is that definitely an unsupported variant?

*Hint:* No. It may be an attestation/SBOM artifact; inspect media types/annotations and the actual list of runnable platforms.

## 18. Multi-Platform Pre-Release Checklist

- [ ] Determine OS/CPU/variant of deployment environments rather than guessing from developer laptops.
- [ ] Registry/base images provide matching variants for every required target.
- [ ] Dockerfile does not hardcode platforms in shared runtime stages unless clearly justified.
- [ ] `BUILDPLATFORM` and `TARGETPLATFORM` are distinguished; `ARG` declarations are placed in the proper scope.
- [ ] Cross-compile toolchain uses `TARGETOS`/`TARGETARCH` accurately; CGO/native dependencies have been evaluated.
- [ ] Builder has native workers, emulation, or cross-compilation appropriate for each build step.
- [ ] Choose `--load` for local single-platform checks, `--push` for multi-platform registries, or an OCI exporter when an archive is needed.
- [ ] Verified the image index and each runnable manifest in the registry after pushing.
- [ ] Verified tags/digests, SBOMs, provenance/signatures, and per-platform security scans if required.
- [ ] Executed smoke tests on at least one representative node for each target platform.
- [ ] CI cache, secrets, and registry permissions are managed independently from released images.
- [ ] Update/rollback plan exists for each variant without relying solely on a mutable tag.

## 19. Summary

`docker buildx build --platform` specifies the **target platform of the resulting image**, from a single variant such as `linux/amd64` to a list like `linux/amd64,linux/arm64`. To do this properly, you need matching base images, a way to execute or cross-compile build steps, and an exporter delivering the output to the right place.

Remember: **the build platform is not always the target platform**, **an image index is not a universal binary**, and **platform metadata does not automatically prove every executable inside the image matches the architecture**. The reliable operational flow is **identify target → check builder/base images → build → export image → inspect index/manifests → test runtime on target platforms**. This is the foundation for scaling Dockerfiles, BuildKit, and Compose to multi-architecture infrastructure while maintaining reproducibility and supply chain security.

## Official References

- [Docker Docs — Multi-platform builds](https://docs.docker.com/build/building/multi-platform/): the three strategies—emulation, multiple nodes, and cross-compilation.
- [Docker Docs — docker buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/): `--platform`, `--load`, `--push`, and output exporters.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `FROM --platform`, automatic platform variables, and `ARG` scope.
- [Docker Docs — Build variables](https://docs.docker.com/build/building/variables/): `BUILDPLATFORM`, `TARGETPLATFORM`, `TARGETOS`, and `TARGETARCH`.
- [Docker Docs — Build drivers](https://docs.docker.com/build/builders/drivers/): Docker/Buildx drivers and how images are loaded.
- [Docker Docs — Build exporters](https://docs.docker.com/build/exporters/): exporting to local images, registries, and OCI archives.
- [Docker Docs — Buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): inspecting manifests/indexes in a registry.
- [Docker Docs — Compose build specification](https://docs.docker.com/reference/compose-file/build/): `build.platforms`.
- [Docker Docs — Compose services](https://docs.docker.com/reference/compose-file/services/): service runtime `platform`.
- [Docker Docs — FROM platform build check](https://docs.docker.com/reference/build-checks/from-platform-flag-const-disallowed/): why constant runtime platform pinning should be avoided.
