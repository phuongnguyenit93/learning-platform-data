# Building and Publishing Multi-Platform Image Indexes

In the **CPU Architecture and Operating System Compatibility** chapter, a container image needs to run in environments with different CPU architectures and operating systems. Development machines might use x86-64, production servers ARM64, and some edge devices 32-bit ARM. If an image is only built for one platform, registries will lack matching artifacts for the remaining machines. OCI image indexes solve this by grouping multiple platform-specific image manifests under a single shared release reference.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners need to understand how containers package and isolate applications through images, layers, runtime, namespaces, and cgroups; while practicing building, distributing, and running images, managing networking, storage, resources, security, and deployment lifecycles. This lesson focuses on building, testing, and publishing multi-platform images using Docker Buildx, OCI image indexes, registry digests, and corresponding metadata.

After this lesson, learners will be able to:

- Explain relationships among OCI image index, image manifest, config, and layers.
- Read platform tuples consisting of OS, architecture, and variant.
- Configure Buildx to build multiple platforms in a single release.
- Distinguish QEMU emulation, native multi-node builders, and cross-compilation.
- Write Dockerfiles leveraging BUILDPLATFORM and TARGETPLATFORM.
- Publish image indexes to registries and inspect constituent manifests.
- Record index digests and per-platform digests.
- Test images on matching target architectures.
- Publish provenance, SBOMs, and metadata for multi-platform images.
- Deploy by digest to preserve exact tested artifacts.

## 1. Why Are Multi-Platform Images Needed?

An image built for Linux/AMD64 can run on Linux machines using x86-64 CPUs, but cannot automatically run on Linux/ARM64. Different CPU architectures have different instruction sets and binary conventions. Operating systems and ABIs also impact executability.

For instance, a development team might need to release the same application for:

| Platform | Common Environment |
|---|---|
| linux/amd64 | x86-64 servers and workstations |
| linux/arm64 | ARM64 servers, ARM computers, and edge devices |
| linux/arm/v7 | Some 32-bit ARM devices |
| windows/amd64 | Windows containers on compatible Windows hosts |

If only AMD64 images are pushed while the target host is ARM64, the runtime may report errors like exec format error when attempting to run incompatible binaries. Emulation can help in some cases, yet it is no substitute for releasing the proper artifact for the target platform.

The goal of multi-platform images is for consumers to reference the same repository and tag or digest; the registry returns an index, and the runtime then chooses the manifest matching the machine's platform.

## 2. OCI Image Index Structure

OCI image distribution involves multiple metadata layers:

- **OCI image index:** a list of manifests and their corresponding platform information.
- **Image manifest:** references the image configuration and layers.
- **Image configuration:** operating system, architecture, environment, entrypoint, history, and root filesystem diff IDs.
- **Layers:** filesystem contents distributed as blobs.

~~~mermaid
flowchart TD
    TAG["Repository:tag or repository@digest"] --> INDEX["OCI image index"]
    INDEX --> AMD["Manifest linux/amd64"]
    INDEX --> ARM["Manifest linux/arm64"]
    INDEX --> WIN["Manifest windows/amd64"]
    AMD --> AMDCFG["Config amd64"]
    AMD --> AMDLAYERS["Layers amd64"]
    ARM --> ARMCFG["Config arm64"]
    ARM --> ARMLAYERS["Layers arm64"]
    WIN --> WINCFG["Config Windows"]
    WIN --> WINLAYERS["Layers Windows"]
~~~

An index does not contain the entire filesystem of all platforms. It contains descriptors pointing to corresponding manifests. Each manifest in turn references that platform's config and layers.

When a client pulls an image reference:

1. The registry returns an index if the reference points to a multi-platform image.
2. The runtime or client reads the platform list inside the index.
3. The client selects the manifest matching the environment's OS/architecture/variant.
4. The client downloads the config and layers of the selected manifest.
5. The container runtime creates a container from that platform image.

## 3. Which Fields Identify a Platform?

A platform is commonly represented as:

os/architecture[/variant]

Examples:

| Platform | Meaning |
|---|---|
| linux/amd64 | Linux on x86-64 |
| linux/arm64 | Linux on 64-bit ARM |
| linux/arm/v7 | Linux on 32-bit ARM v7 variant |
| linux/arm/v6 | Linux on 32-bit ARM v6 variant |
| linux/386 | Linux on 32-bit x86 |
| windows/amd64 | Windows on x86-64 |

Not every architecture needs a variant. For ARM, variants can distinguish instruction set levels or ABIs. A linux/arm/v7 image is not implicitly compatible with every ARM device.

For Windows containers, compatibility also depends on the Windows base image version and host OS build. Specifying windows/amd64 alone does not guarantee every Windows host can run the image; check Windows container version compatibility requirements.

## 4. Image Index vs. Multiple Individual Tags

Platforms can be released under separate tags:

~~~text
api:2.4.1-amd64
api:2.4.1-arm64
~~~

Deployers must manually choose the right tag. While workable, this adds platform-selection logic everywhere the image is used.

With an image index, a single shared tag can be published:

~~~text
api:2.4.1
~~~

That tag points to an index containing multiple manifests. The runtime selects the manifest matching the machine. This keeps deployment manifests uniform across architectures.

An image index does not make binaries portable. It simply offers one shared distribution reference pointing to images built individually for each platform.

## 5. Docker Buildx and BuildKit

Docker Buildx is a CLI plugin extending image build capabilities, using BuildKit as the build engine. Buildx supports:

- Selecting multiple platforms in a single build command.
- Using QEMU emulation when builders are configured to support it.
- Using multiple builder nodes with different native architectures.
- Cross-compiling binaries during build stages.
- Pushing image indexes to registries.
- Exporting build metadata, provenance, and SBOMs.

Inspect Buildx:

~~~bash
docker buildx version
docker buildx ls
~~~

Bootstrap/inspect builder:

~~~bash
docker buildx inspect --bootstrap
~~~

Builders require suitable drivers and environments. The docker-container driver is commonly used for isolated BuildKit builders and supports advanced build features. Docker Desktop also includes Buildx/BuildKit; Linux server environments may require creating a dedicated builder.

## 6. Creating a Builder with the docker-container Driver

Create the builder:

~~~bash
docker buildx create \
  --name multiarch-builder \
  --driver docker-container \
  --use
~~~

Initialize BuildKit:

~~~bash
docker buildx inspect --bootstrap
~~~

Check the active builder:

~~~bash
docker buildx ls
~~~

The docker-container driver runs BuildKit inside its own container. It allows configuring a builder independently from the default Docker daemon image store and is generally well suited for multi-platform builds.

A builder can utilize emulation if the environment supports QEMU/binfmt, or it can be extended with native nodes.

## 7. Building Multiple Platforms in One Command

Example building and pushing an image for AMD64 and ARM64:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/api:2.4.1 \
  --push \
  .
~~~

Buildx builds for the requested platforms and publishes the index to the registry. The registry reference api:2.4.1 will point to an image index containing manifests for each platform if the builder succeeds in producing multi-platform output.

You can also add a commit tag:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/api:2.4.1 \
  --tag registry.example.com/team/api:sha-a1b2c3d4e5f6 \
  --push \
  .
~~~

Release and commit tags must follow registry policy. For production, record the index digest after pushing and use that digest in deployment manifests.

## 8. Why Is --push Typically Preferred for Multi-Platform Builds?

Buildx offers multiple output types. --push is shorthand for registry output, sending results to a registry.

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/api:2.4.1 \
  --output=type=registry \
  .
~~~

Some traditional local image stores cannot simultaneously hold an image index alongside all platform manifests the way a registry does. Thus, --load may be unsuitable for multi-platform output or may load only one platform depending on the builder and image store.

For releases, pushing directly to a registry is usually clearer. If offline artifacts are needed, you can use OCI archive output when supported by the builder:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --output=type=oci,dest=api-multiarch.tar \
  .
~~~

An OCI archive can contain the index and referenced manifests. Inspect the archive with compatible OCI tools before transferring it to another environment.

## 9. Three Ways to Create Multi-Platform Images

There are three common strategies:

| Strategy | How It Works | Considerations |
|---|---|---|
| QEMU emulation | Runs cross-architecture build commands via emulation | Easy to set up, but can be slow and has compatibility limits |
| Native multi-node | Uses builder nodes running directly on each architecture | Better performance and compatibility; requires managing multiple nodes |
| Cross-compilation | Uses a compiler on the build host to create target binaries | Fast for languages supporting cross-compile; requires managing toolchains and ABIs |

Strategies can be combined. For instance, compile binaries via cross-compilation, then run integration tests on a native ARM64 node.

## 10. QEMU Emulation and binfmt_misc

QEMU can emulate another CPU architecture to execute binaries inside a build environment. On Linux, binfmt_misc allows the kernel to route binaries of matching formats to a registered emulator.

Some Docker Desktop environments already integrate emulation capabilities. On Linux servers, administrators may need to register QEMU handlers. A common setup command in lab environments:

~~~bash
docker run --privileged --rm tonistiigi/binfmt --install all
~~~

The command above requires privileged access and modifies binfmt configuration on the host. Only run it on managed builder hosts and according to organizational policy.

Check platforms supported by the builder:

~~~bash
docker buildx inspect --bootstrap
~~~

QEMU is handy for small projects, infrequent builds, or quick checks on another platform without native hardware. QEMU can be noticeably slow for heavy compiles, compression, or specialized syscalls. Some build scripts may rely on CPU or kernel behavior not fully emulated. Therefore, a successful QEMU build does not replace testing on target hardware.

## 11. Native Multi-Node Builders

For projects that build frequently or perform heavy compilation, native nodes can be combined. Suppose one Docker context points to an AMD64 builder and another points to an ARM64 builder:

~~~bash
docker buildx create \
  --name native-multiarch \
  --node amd64 \
  --platform linux/amd64 \
  context-amd64

docker buildx create \
  --name native-multiarch \
  --append \
  --node arm64 \
  --platform linux/arm64 \
  context-arm64

docker buildx use native-multiarch
docker buildx inspect --bootstrap
~~~

context-amd64 and context-arm64 are Docker contexts preconfigured to connect to the respective hosts. Builder nodes need compatible Docker/BuildKit runtimes and registry access.

Advantages:

- Build commands run directly on native CPUs.
- Eliminates emulation overhead.
- Allows running native tests on each node.
- Fits pipelines building many times per day.

In trade-off, teams must manage connection security, BuildKit versions, caches, disk space, and node health.

## 12. Cross-Compilation with BUILDPLATFORM and TARGETPLATFORM

BuildKit provides predefined build arguments:

- BUILDPLATFORM: platform of the builder executing the build stage.
- BUILDOS, BUILDARCH, BUILDVARIANT: builder platform components.
- TARGETPLATFORM: requested output platform.
- TARGETOS, TARGETARCH, TARGETVARIANT: target platform components.

Predefined args exist in global scope. To use them in a stage's RUN instructions, declare the matching ARG inside that stage.

Go Dockerfile example:

~~~dockerfile
# syntax=docker/dockerfile:1

FROM --platform=$BUILDPLATFORM golang:1.24 AS build
ARG TARGETOS
ARG TARGETARCH

WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .

RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -o /out/api ./cmd/api

FROM gcr.io/distroless/static-debian12
COPY --from=build /out/api /api
USER nonroot:nonroot
ENTRYPOINT ["/api"]
~~~

The build stage runs on BUILDPLATFORM so the compiler avoids emulation. The Go compiler creates binaries matching TARGETOS and TARGETARCH. The final stage defaults to the target platform requested by the build.

Build:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/api:2.4.1 \
  --push \
  .
~~~

This example assumes the Go application does not need CGO. If CGO is enabled, you need toolchains and system libraries for the target architecture, or a suitable native builder.

### Handling ARM Variants

For 32-bit ARM, TARGETARCH alone may not suffice. Check TARGETVARIANT and configure the compiler accordingly, such as GOARM for Go. Do not assume all ARM binaries are compatible with all ARM variants.

## 13. Cross-Compilation Does Not Apply Equally to All Languages

Some compilers explicitly support target architectures:

- Go: GOOS and GOARCH.
- Rust: target triple and target linker.
- C/C++: cross-compiler, sysroot, and toolchain file.
- Java: bytecode is usually more portable, though JNI/native libraries still depend on OS/architecture.
- Node.js: JavaScript is portable, though native npm modules may depend on platform and ABI.
- Python: pure Python source can be portable, though wheels containing native extensions require matching platform/ABI.

For C/C++, pick the appropriate compiler and sysroot. Example using BuildKit target args:

~~~dockerfile
FROM --platform=$BUILDPLATFORM debian:bookworm AS build
ARG TARGETARCH

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential

WORKDIR /src
COPY . .

# Placeholder: select cross-compiler and sysroot according to TARGETARCH.
RUN ./build-for-target.sh "$TARGETARCH"
~~~

The build-for-target.sh script must be provided by the project to select matching toolchains. Setting TARGETARCH alone does not install cross-compilers or convert dependencies.

## 14. Selecting Right-Platform Base Images

In a standard Dockerfile:

~~~dockerfile
FROM alpine:3.21
~~~

If the registry provides an image index for Alpine, BuildKit chooses the manifest matching the target platform. Not every base image tag supports every architecture.

Check supported platforms:

~~~bash
docker buildx imagetools inspect alpine:3.21
~~~

If a base image lacks a manifest for the platform being built, the build fails at the resolve or pull step. Choose a different base image or build a base image for that platform yourself.

Pinning base images by digest locks content, though with a multi-platform base index you must know whether the pinned digest is an index digest or a manifest digest. If pinning an index digest, the registry/runtime can still choose platform-specific manifests from that index.

## 15. Publishing an Image Index from Separately Built Images

You do not have to build every platform within the same job. A pipeline can build and push each platform separately, then create a combined index.

Example AMD64 build:

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --tag registry.example.com/team/api:2.4.1-amd64 \
  --push \
  .
~~~

ARM64 build:

~~~bash
docker buildx build \
  --platform linux/arm64 \
  --tag registry.example.com/team/api:2.4.1-arm64 \
  --push \
  .
~~~

After testing each image, create the index:

~~~bash
docker buildx imagetools create \
  --tag registry.example.com/team/api:2.4.1 \
  registry.example.com/team/api:2.4.1-amd64 \
  registry.example.com/team/api:2.4.1-arm64
~~~

This creates a new index referencing the input manifests. Ensure input references point to the exact tested images rather than relying solely on tags that could be overwritten. In strict workflows, pass each manifest's digest as input.

## 16. Inspecting the Image Index After Push

Use:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:2.4.1
~~~

Output should show:

- Media type of the index or manifest list.
- Digest of the index.
- Platform list.
- Corresponding digest for each platform.

You can also inspect a specific image with:

~~~bash
docker manifest inspect --verbose registry.example.com/team/api:2.4.1
~~~

manifest inspect is another Docker CLI tool for viewing manifests; output and display capabilities vary by version. Buildx imagetools is generally more convenient in Buildx workflows.

Verify that all expected platforms appear. An index containing only AMD64 fails requirements even if the tag is named multiarch.

## 17. Selecting Platform When Pulling and Running

Normally, Docker automatically selects the platform matching the host:

~~~bash
docker pull registry.example.com/team/api:2.4.1
docker run --rm registry.example.com/team/api:2.4.1
~~~

You can specify a platform:

~~~bash
docker pull --platform linux/arm64 registry.example.com/team/api:2.4.1
~~~

Or:

~~~bash
docker run --rm --platform linux/arm64 registry.example.com/team/api:2.4.1
~~~

Specifying a platform is useful during testing or when confirming which manifest is selected. If the host lacks a matching CPU or configured emulation, running cross-architecture binaries may fail.

pull only downloads the image; it does not prove the application functions correctly on that architecture. Run tests on a native host or an appropriately evaluated emulation environment.

## 18. Testing Each Platform

A multi-platform workflow should not merely check that the index exists. Verify each manifest:

1. Build the image for the platform.
2. Inspect architecture/OS in the image configuration.
3. Run smoke tests.
4. Run appropriate integration tests.
5. Check native dependencies and executable formats.
6. Record the digest of the tested platform image.
7. Only create the index from manifests that passed verification.

Inspect local config:

~~~bash
docker image inspect \
  --format 'os={{.Os}} arch={{.Architecture}}' \
  registry.example.com/team/api:2.4.1
~~~

For images stored in a registry, inspect platforms via:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:2.4.1
~~~

### Errors Appearing on Only One Architecture

- Native libraries built for the wrong architecture.
- Dependencies publishing binaries only for AMD64.
- Scripts downloading binaries using the wrong platform name.
- Incompatible ARM variant for the target CPU.
- Incorrect alignment or instruction set assumptions.
- Endianness differences in specialized systems.
- Race or timing bugs appearing only under different CPU performance.
- Base images lacking packages for that platform.

Therefore, QEMU testing should be supplemented with native testing for critical platforms.

## 19. Registries and Storing Image Indexes

Registries must support OCI image indexes or Docker manifest lists to store and distribute multi-platform images. Modern popular registries generally support them, though proxies, mirrors, or legacy internal registries may handle them incompletely.

When troubleshooting errors:

- Check whether the registry supports OCI index media types.
- Check whether proxies/caches alter or strip manifests.
- Verify push permissions for manifests and associated blobs.
- Check whether retention policies prune child manifests.
- Verify client/runtime support for the published format.

Do not assume Buildx created a broken index purely from a pull error. Inspect registry output and compare digests/manifests.

## 20. Metadata, Provenance, and SBOMs per Platform

An image index can contain multiple manifests. Metadata should help identify:

- Common release version.
- Common source revision.
- Specific platform.
- Platform manifest digest.
- Index digest.
- Builder and workflow producing the artifact.
- Build timestamp and dependencies.

OCI labels usually reside inside each platform's image configuration. OCI annotations may attach to the index or manifests depending on tooling. Thus, index metadata and child image metadata can differ.

For provenance and SBOMs:

- Subject digests must match the described artifact.
- If each platform is built separately, provenance can be generated separately per manifest.
- Index-level metadata must link back to child manifests.
- When verifying a release, check both the index digest and evidence for the deployed platform.

Example Buildx publishing provenance and SBOM:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/api:2.4.1 \
  --provenance=mode=min \
  --sbom=true \
  --push \
  .
~~~

Do not assume every registry or consumer displays attestations identically. Verify with compatible tools and check actual subject digests.

## 21. Recording Digests and Release Manifests

After pushing the index, save the index digest:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:2.4.1
~~~

A release manifest might record:

~~~yaml
release:
  name: api
  version: "2.4.1"
  source_revision: "a1b2c3d4e5f678901234567890abcdef12345678"
  image:
    reference: registry.example.com/team/api
    tag: "2.4.1"
    index_digest: "sha256:1111111111111111111111111111111111111111111111111111111111111111"
    platforms:
      - platform: linux/amd64
        digest: "sha256:2222222222222222222222222222222222222222222222222222222222222222"
        test: passed
      - platform: linux/arm64
        digest: "sha256:3333333333333333333333333333333333333333333333333333333333333333"
        test: passed
~~~

The digests in the example are illustrative placeholders, not real digests. Pipelines must retrieve actual digests from registry/build outputs and populate the manifest automatically.

The manifest helps:

- Identify which platforms were released.
- Correlate test results with digests.
- Deploy by index digest.
- Investigate a specific platform.
- Roll back to a previous release.

Never mark tests passed if testing only ran on one architecture while the manifest covers multiple platforms.

## 22. Deploying and Rolling Back by Index Digest

Referencing by tag:

~~~text
registry.example.com/team/api:2.4.1
~~~

Referencing by index digest:

~~~text
registry.example.com/team/api@sha256:<INDEX_DIGEST>
~~~

Digests lock a specific index, including the set of platform manifests it references. When deploying on AMD64 or ARM64, the runtime chooses the child manifest from that locked index.

In production, follow these practices:

1. Build and push the index.
2. Verify the platform list.
3. Test each platform per policy.
4. Verify provenance/signatures.
5. Record the index digest in the release manifest.
6. Promote the exact same digest across staging and production.
7. Roll back using the previous release's index digest.

Rolling back using a stable or latest tag is risky because the registry might have moved the tag to another index.

## 23. Common Multi-Platform Build Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| exec format error | Wrong architecture binary or image | Check platform, compiler, and manifest |
| Very slow builds on emulated ARM64 | QEMU emulation overhead | Use native builders or cross-compilation |
| Missing manifest for platform | Base image or output lacks target support | Inspect base image index and build target |
| Image index contains only one platform | Build/push didn't produce all outputs | Check --platform, builder, and registry |
| Native module fails to load | Dependency binary wrong architecture/ABI | Build dependencies for target or use native node |
| Go build passes but runtime fails | Incompatible CGO or native libraries | Check target linker, libc, and runtime base |
| Pull selects wrong variant | Platform metadata or client mismatch | Inspect index and specify platform explicitly to verify |
| Registry rejects manifest | Incompatible media type or push permissions | Check OCI index support and registry policy |
| Index has manifests but tests are missing | Pipeline tested only one platform | Add matrix tests before publishing |

## 24. Lab Exercise: Building and Releasing an API for AMD64 and ARM64

Suppose a team is releasing API version 2.4.1 for AMD64 and ARM64 servers. The Dockerfile uses Go cross-compilation to produce target-specific binaries.

### Step 1: Check Builder

~~~bash
docker buildx version
docker buildx create --name api-multiarch --driver docker-container --use
docker buildx inspect --bootstrap
~~~

Verify the builder supports required platforms or has matching nodes/emulation.

### Step 2: Use a Target-Platform-Aware Dockerfile

~~~dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM golang:1.24 AS build
ARG TARGETOS
ARG TARGETARCH

WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -o /out/api ./cmd/api

FROM gcr.io/distroless/static-debian12
COPY --from=build /out/api /api
USER nonroot:nonroot
ENTRYPOINT ["/api"]
~~~

### Step 3: Build and Push Index

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/api:2.4.1 \
  --tag registry.example.com/team/api:sha-a1b2c3d4e5f6 \
  --provenance=mode=min \
  --sbom=true \
  --push \
  .
~~~

### Step 4: Inspect Index

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:2.4.1
~~~

Confirm both linux/amd64 and linux/arm64 are listed, and record the index digest and each manifest digest.

### Step 5: Test Each Platform

On an AMD64 runner:

~~~bash
docker run --rm --platform linux/amd64 \
  registry.example.com/team/api:2.4.1 --version
~~~

On an ARM64 runner:

~~~bash
docker run --rm --platform linux/arm64 \
  registry.example.com/team/api:2.4.1 --version
~~~

After smoke tests, run integration tests in matching native environments. If only QEMU was used, explicitly mark the tests as emulated.

### Step 6: Create Release Manifest

Record version, full commit SHA, index digest, each platform digest, and test results. Mark a platform passed only after testing on that platform finishes.

### Step 7: Deploy by Digest

Use the index digest in deployment manifests. Verify staging and production run the exact tested digest.

## 25. Comprehension Check

Explain or perform the following scenarios:

1. How does an OCI image index differ from an image manifest and an image configuration?
2. When a runtime pulls an index containing AMD64 and ARM64, how does it select a manifest?
3. Why doesn't an AMD64 image run natively on ARM64?
4. Which fields make up a platform tuple? When is a variant needed?
5. Compare QEMU emulation, native multi-node builders, and cross-compilation.
6. Why is a successful QEMU build insufficient to prove an image runs properly on target hardware?
7. What are the roles of BUILDPLATFORM and TARGETPLATFORM in a Dockerfile?
8. Why must ARG TARGETARCH be declared in a build stage before using it in RUN?
9. When does cross-compilation require a dedicated toolchain or sysroot?
10. Why is --push generally more suitable than --load for multi-platform outputs?
11. How do you create an image index from two separately built manifests?
12. What should you inspect in buildx imagetools inspect output?
13. Why must each platform be tested before marking a release passed?
14. Distinguish an index digest from a platform manifest digest.
15. Why should production deployments lock indexes using digests?

## 26. Key Takeaways

- An OCI image index links multiple image manifests by OS, architecture, and variant.
- Runtimes pick the manifest matching the machine's platform; an index does not make binaries portable.
- Buildx uses BuildKit to build multiple platforms and publish indexes to registries.
- QEMU is convenient yet can be slow; native multi-node fits heavy builds; cross-compilation is efficient when toolchains support it.
- Use BUILDPLATFORM for build stages and TARGETPLATFORM/TARGETARCH for target artifacts.
- Check that base images provide manifests for all release platforms.
- For multi-platform output, push to a registry or export an OCI archive; understand local image store and --load limits.
- Use imagetools inspect to confirm the index and constituent manifests.
- Test each platform, preferring native runners for critical workloads.
- Record index digests and platform digests in release manifests along with test results.
- Provenance, SBOMs, signatures, and metadata must attach to the correct subject digest.
- Build once, test all platforms, and promote the same index digest across environments.
