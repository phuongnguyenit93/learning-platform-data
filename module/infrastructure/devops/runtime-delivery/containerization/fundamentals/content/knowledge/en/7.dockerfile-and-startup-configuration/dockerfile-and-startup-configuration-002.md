# Choosing the Right Base Image and Using FROM

In the **Writing Dockerfiles and Startup Configuration** chapter, the **FROM** instruction defines the base image that a build stage inherits from. The base image directly affects system libraries, runtime, compatibility, image size, build time, and the security surface area of the application.

For the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners need to understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups; while practicing building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. This lesson focuses on how to choose a base image based on application requirements, write **FROM** clearly, and combine multiple build stages to produce appropriate deployment artifacts.

After this lesson, learners will be able to:

- Explain the role of the base image in the image build process.
- Select a base image based on runtime, native libraries, CPU architecture, size, security, and maintainability.
- Distinguish between full, slim, Alpine, distroless, and scratch images.
- Write **FROM**, set an alias with **AS**, use **ARG** variables before FROM, and select a platform when needed.
- Use multiple FROM instructions to separate build and runtime environments.
- Manage base image tags, digests, provenance, and updates.

## 1. What is a base image?

A **base image** is the image that a build stage starts inheriting from. It provides the initial filesystem and may supply system libraries, a runtime, tools, or default configuration for subsequent Dockerfile steps to add the application.

Example:

~~~dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["python", "app.py"]
~~~

In this example, **python:3.12-slim** is the base image. The image already provides the Python environment and user space needed to run Python. Subsequent instructions add dependencies and application code.

A base image typically provides:

- A filesystem and part of an operating system's user space, such as C libraries, system utilities, or CA certificates.
- A runtime or toolchain, such as Python, Node.js, Java, or Go.
- Packages required to run native libraries.
- Default configuration such as user, working directory, entrypoint, or environment variables.
- Metadata and platform information such as supported CPU architectures and operating systems.

A base image does not carry its own Linux kernel. Linux containers share the kernel of the host container runtime environment. Therefore, choosing Debian, Ubuntu, or Alpine changes the available user space and libraries, not the kernel the container uses.

## 2. How does the FROM instruction work?

**FROM** starts a build stage and specifies the image that the stage uses as its base.

Basic syntax:

~~~text
FROM [--platform=<platform>] <image>[:<tag>] [AS <name>]
~~~

Where:

- **--platform** selects the image platform, such as **linux/amd64** or **linux/arm64**.
- **image** is the image name, which can be a registry image, a local image, or the special **scratch** image.
- **tag** selects a specific variant or version. If omitted, Docker typically defaults to **latest**.
- **AS name** names the build stage so it can be referenced in later instructions like **COPY --from**.

Example:

~~~dockerfile
FROM node:22-bookworm-slim
~~~

Docker looks for the **node** image with tag **22-bookworm-slim**. If it is not in the local image store, the builder pulls the image from the default registry or the registry specified in the image reference.

A standard Dockerfile must have **FROM** to define the first stage. Certain parser directives or global **ARG** declarations can be placed before FROM.

## 3. Choosing a base image based on application requirements

No single base image is optimal for every application. The choice should begin with what the application actually needs at runtime.

### Identifying runtime and dependencies

First, determine which runtime and version the application requires:

- Python applications need the Python interpreter along with native libraries used by packages.
- Node.js applications need the Node runtime and compatible native modules.
- Java applications need a JRE or JDK depending on build and runtime needs.
- Go applications can produce relatively standalone binaries, though they may still need CA certificates, timezone data, or system libraries depending on how they are compiled.

Do not choose an image simply because the runtime name matches the project. Verify the version, underlying OS, architecture, and native libraries required by dependencies.

### Identifying libc and system package compatibility

An important distinction between Linux families is the standard C library:

- Debian and Ubuntu typically use **glibc**.
- Alpine Linux typically uses **musl libc**.

Applications or binaries built for glibc may not run directly on Alpine without compatibility layers or required libraries. Some Python, Node.js, or native packages ship wheels/binaries compiled against glibc. When switching to Alpine, they may have to be rebuilt from source or require compatible variants.

Therefore, a smaller Alpine image is not automatically better. Verify dependencies, test binaries, and measure the final image size before deciding.

### Choosing by environment goal

| Need | Common direction | What to verify |
|---|---|---|
| Development and debugging | Full runtime image or image with needed tools | Shell, package manager, compiler, debugger |
| Standard production runtime | Slim variant or official runtime image | Runtime libraries needed, security updates |
| Applications depending on glibc | Debian/Ubuntu or glibc-compatible image | ABI, packages, and library versions |
| Very small user space | Alpine or suitable distroless | musl/glibc, certificates, timezone, user |
| Fully prepared static binary | scratch | CA certificates, timezone, required files, and user config |
| Building applications | SDK/toolchain image | Compiler, package manager, and build dependencies |

### Evaluating image size

Smaller images can reduce download times and storage usage, but size is not the only criterion. A tiny image missing compatible libraries can complicate builds, increase troubleshooting time, or force extra packages to be installed.

Size should be evaluated on the final image, not just the base image. Dependencies, runtime, certificates, timezone data, and application artifacts all contribute to release size.

## 4. Common base image categories

### Full OS or runtime images

Example:

~~~dockerfile
FROM python:3.12
~~~

Full variants typically include more tools and packages. They are convenient for development, building, or debugging, but tend to be larger and have a wider package surface requiring updates.

Full images are appropriate when the application or workflow requires system tools that minimal variants omit. In production, keep only the tools truly needed for runtime.

### Slim variants

Example:

~~~dockerfile
FROM python:3.12-slim
~~~

Slim variants remove many non-essential packages to reduce size. They generally retain broad compatibility with the corresponding distro, though they may lack compilers, headers, or utilities needed while installing dependencies.

If dependencies require compiling native extensions, you can use a builder stage with compilers and headers installed, then copy only the runnable artifacts to the runtime stage.

### Alpine

Example:

~~~dockerfile
FROM node:22-alpine
~~~

Alpine has a small user space and uses musl libc. It can be a good choice when the runtime and all dependencies support Alpine. However, some binaries or packages built for glibc may not be directly compatible.

Before choosing Alpine, check:

- Does the runtime have official builds for Alpine on the right architecture?
- Do native dependencies support musl?
- Are extra compilers or system packages needed?
- Are CA certificates, timezone data, and necessary users present?
- Is the final image actually smaller after adding missing packages?

### Distroless

Distroless images contain only the runtime and components needed to run the application, typically without a shell or standard package manager. This reduces the number of packages and tools that could be exploited in the runtime environment.

Distroless fits well when artifacts have already been built in another stage and can execute directly. Operators need external observability, health checks, and debugging strategies, because you cannot assume **sh**, **bash**, **apt**, or **apk** is present.

The snippet below assumes the Dockerfile already defines a stage named **builder**:

~~~dockerfile
FROM gcr.io/distroless/static-debian12
COPY --from=builder /out/service /service
ENTRYPOINT ["/service"]
~~~

Specific image names and tags must be verified against the publisher's source and supported architectures before use.

### scratch

**scratch** is a special empty base image. It provides no shell, package manager, system libraries, or standard user space configuration.

Example:

~~~dockerfile
FROM scratch
COPY service /service
ENTRYPOINT ["/service"]
~~~

Such an image only runs if the binary and all required resources are already provided. Dynamically linked binaries will fail if the image lacks the dynamic loader and required libraries. Even static binaries may still require CA certificates, timezone data, config files, or other assets.

Do not pick scratch solely because it is small. First verify how the binary is linked and what runtime files it depends on.

## 5. Base image tags, versions, and digests

An image reference can specify registry, repository, and tag:

~~~text
docker.io/library/python:3.12-slim
~~~

Tags help humans identify versions or variants, but a tag can be updated to point to a different digest. The **latest** tag is also just a tag name; it does not guarantee the newest version according to support policy, stability, or quality.

Images can be referenced by digest:

~~~dockerfile
FROM python:3.12-slim@sha256:<digest>
~~~

A digest identifies specific manifest content. Using a digest makes builds more reproducible because the same reference continues pointing to the same content even if the tag is later updated.

Key principles:

- Choose tags with explicit versions and variants; avoid ambiguous reliance on **latest**.
- Record tested and deployed digests.
- Verify image source, publisher, signatures, or provenance if supported by organizational policy.
- Maintain a policy to update base images for security patches.
- When upgrading base image versions, re-run compatibility tests and check native dependencies.

Pinning a digest provides consistency, but does not automatically apply patches. Holding an old digest indefinitely can leave vulnerable packages in the image. Pair artifact pinning with a proactive tracking and upgrade process.

## 6. Using ARG before FROM

Dockerfiles allow declaring **ARG** in global scope before FROM to use variables in image references.

~~~dockerfile
ARG PYTHON_VERSION=3.12
FROM python:$PYTHON_VERSION-slim

WORKDIR /app
COPY . .
CMD ["python", "app.py"]
~~~

Build with the default version:

~~~bash
docker build -t sample-python:3.12 .
~~~

Override the variable at build time:

~~~bash
docker build --build-arg PYTHON_VERSION=3.13 -t sample-python:3.13 .
~~~

Important note: an **ARG** declared before FROM belongs to global scope for expanding FROM. It is not automatically available inside build stages. If you need that value inside a stage, redeclare ARG after FROM:

~~~dockerfile
ARG PYTHON_VERSION=3.12
FROM python:$PYTHON_VERSION-slim
ARG PYTHON_VERSION

RUN python --version
~~~

In this example, the **ARG PYTHON_VERSION** line after FROM brings the variable into stage scope. Without redeclaring it, a global variable can substitute inside FROM but cannot implicitly be referenced in the stage's RUN, COPY, or ENV instructions.

Do not use ARG to pass secrets that must remain confidential. Build argument values may appear in metadata, build history, or provenance depending on the builder and usage.

## 7. Selecting a platform with FROM

Docker images can be published for multiple platforms, such as:

- **linux/amd64** for x86-64 machines.
- **linux/arm64** for 64-bit ARM machines.

By default, the builder selects an image matching the target platform of the build process. You can specify it explicitly with **--platform**:

~~~dockerfile
FROM --platform=linux/amd64 alpine:3.20
~~~

However, hard-coding a platform can reduce multi-architecture build portability and cause mismatches with deployment hosts. Unless there is a specific reason, let the builder select the target platform or configure platforms in the build command.

Build for target platforms:

~~~bash
docker buildx build --platform linux/amd64,linux/arm64 -t example/service:1.0 .
~~~

To compile with a toolchain running on the builder's host platform and produce an artifact for the target platform, you can use BuildKit's automatic platform arguments:

~~~dockerfile
FROM --platform=$BUILDPLATFORM golang:1.23 AS builder
ARG TARGETOS
ARG TARGETARCH
WORKDIR /src
COPY . .
RUN GOOS=$TARGETOS GOARCH=$TARGETARCH CGO_ENABLED=0 go build -o /out/service ./cmd/service

FROM scratch
COPY --from=builder /out/service /service
ENTRYPOINT ["/service"]
~~~

**BUILDPLATFORM** is the platform of the machine performing the build; **TARGETOS** and **TARGETARCH** describe the target OS and architecture. Automatic platform arguments are declared in global scope; to use them inside a stage, declare the corresponding ARG after FROM.

The example above illustrates Go cross-compilation for a static binary. If the application uses CGO or native libraries, you need a toolchain and libraries compatible with the target platform; changing those two environment variables alone does not guarantee every dependency builds properly.

## 8. Using multiple FROM instructions to split build stages

A Dockerfile can have multiple **FROM** instructions. Each FROM starts a new build stage. This allows using a tool-rich image for building and a leaner image for running the application.

~~~dockerfile
FROM golang:1.23 AS builder
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -o /out/service ./cmd/service

FROM alpine:3.20 AS runtime
RUN apk add --no-cache ca-certificates
COPY --from=builder /out/service /usr/local/bin/service
USER 10001:10001
ENTRYPOINT ["/usr/local/bin/service"]
~~~

In this example:

1. The **builder** stage uses a Go image with a toolchain to download dependencies and compile.
2. The **runtime** stage starts from Alpine, installs CA certificates, and copies only the runnable binary.
3. The runtime stage does not inherit the builder's full filesystem or toolchain.

The stage is named with **AS builder** and can be referenced in **COPY --from=builder**. If unnamed, Docker can still reference a stage by 0-based index, though naming makes Dockerfiles easier to read and less fragile when inserting new stages.

You can also copy directly from another image:

~~~dockerfile
FROM alpine:3.20
COPY --from=nginx:1.27-alpine /etc/nginx/mime.types /etc/nginx/mime.types
~~~

Here, the source of **COPY --from** is a specified image, not necessarily a stage declared earlier in the same Dockerfile. Choose the right image and verify that the source path exists inside it.

### Building a specific target

Stages can be named to build a specific target:

~~~dockerfile
FROM golang:1.23 AS builder
WORKDIR /src
COPY . .
RUN go build -o /out/service ./cmd/service

FROM alpine:3.20 AS debug
RUN apk add --no-cache curl
COPY --from=builder /out/service /usr/local/bin/service

FROM scratch AS release
COPY --from=builder /out/service /service
ENTRYPOINT ["/service"]
~~~

Build the debug stage:

~~~bash
docker build --target debug -t service:debug .
~~~

Build the release stage:

~~~bash
docker build --target release -t service:1.0 .
~~~

Separating stages lets you maintain a debug image with diagnostic tools alongside a minimal release image. Only publish the stage suited for the release target.

## 9. Security and maintenance criteria when choosing a base image

Base images are part of the software supply chain. Packages included in an image may contain vulnerabilities, be end-of-life, or conflict with organizational policies.

When selecting a base image, evaluate:

- **Provenance:** prefer clear publishers, official repositories, or controlled internal registries.
- **Support lifecycle:** choose runtime and distro versions that still receive security updates.
- **Patching:** establish a periodic rebuild workflow when base images are updated.
- **Attack surface:** retain only required runtimes, packages, and utilities.
- **Default privileges:** check whether the image runs as root or an unprivileged user; explicitly set USER where appropriate.
- **Certificates and system data:** ensure CA certificates, timezone data, or required assets are present in the final image.
- **Compatibility:** test on the target architecture, libc, native libraries, and runtime.
- **Traceability:** record the tags, digests, and image sources used in releases.

Minimal images reduce package count, but they do not replace updating. An outdated distroless image can still contain a vulnerable runtime or library. Scan and update both base images and application dependencies.

## 10. Process for selecting and verifying a base image

You can apply the following workflow when starting a new Dockerfile:

1. Identify the runtime, version, and architecture required by the application.
2. List native dependencies, libc, certificates, timezone, and filesystem assets needed at runtime.
3. Shortlist suitable base image variants, such as slim, Alpine, or distroless.
4. Verify publisher, tag, digest, and support lifecycle.
5. Build the application and run tests in a production-like environment.
6. Inspect image size, package count, layer history, and vulnerabilities.
7. Lock a traceable reference and schedule base image updates.

Useful inspection commands:

~~~bash
docker pull python:3.12-slim
docker image inspect python:3.12-slim
docker image ls python
docker history python:3.12-slim
~~~

**docker image inspect** reveals metadata such as architecture, OS, configuration, and associated digests. **docker history** shows layers and build commands. Organizational image scanning tools can also be used to check packages and vulnerabilities.

When comparing two base images, build the same application and measure the final image. Do not compare based solely on base tag size, because additionally installed dependencies can alter the result.

## 11. Practice: choosing a base image for a Python application

Suppose a Python application has pure-Python dependencies, runs on Linux amd64, and needs CA certificates for HTTPS calls. The goal is a maintainable production image.

### Step 1: Write a Dockerfile with the slim variant

~~~dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
USER 10001:10001
CMD ["python", "app.py"]
~~~

This image selects Python 3.12 on a slim base. Learners should verify that the image includes CA certificates and any system libraries required by dependencies; if missing, install only the needed packages in the appropriate step.

### Step 2: Build and inspect

~~~bash
docker build -t python-app:slim .
docker image inspect python-app:slim
docker history python-app:slim
docker run --rm python-app:slim python --version
~~~

The last command runs Python to verify the runtime inside the image works. To test the application itself, use a health check or a test command supported by the application.

### Step 3: Compare with Alpine when dependencies allow

Try swapping the base image:

~~~dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
USER 10001:10001
CMD ["python", "app.py"]
~~~

Build and run the full test suite. If dependencies require native libraries or wheels incompatible with musl, add build/runtime packages or switch back to a glibc variant. Only lock in Alpine if the application runs reliably and the measured benefits justify it.

### Step 4: Record the release reference

Once a base image is chosen, record the tested tag and digest in the build pipeline. At release time, build the application image from the locked base image, store the application image digest, and distribute the artifact through a registry so deployment environments use identical content.

## 12. Common misconceptions

**"The smallest image is always the best image."** A small image may lack libraries, certificates, or required tools. Balance size against compatibility, updatability, and operability.

**"Alpine is compatible with all Linux binaries."** Alpine uses musl libc, whereas many binaries are built for glibc. Verify ABI and native dependencies.

**"FROM installs a new kernel into the container."** FROM supplies the user space filesystem and image metadata. Linux containers still use the runtime environment's kernel.

**"A fixed tag guarantees image content never changes."** Tags can be overwritten. Only a digest uniquely identifies specific content.

**"Pinning a digest means no updates are needed."** Pinning digests makes builds reproducible but can retain old images with vulnerabilities. Proactively update digests on a schedule and per security policy.

**"ARG before FROM is automatically available in every stage instruction."** Global ARGs can expand FROM. To use them inside a stage, redeclare ARG after FROM.

**"Builder and runtime stages always end up together in the final image."** Multi-stage builds only include required stages in the target image. Builder layers are not part of the final runtime image manifest, though the build cache may still retain them.

**"scratch is a minimal Linux distro."** scratch is an empty image with no shell, package manager, or system libraries. The binary and every required runtime resource must be supplied separately.

## 13. Check your understanding

Explain or work through the following scenarios:

1. A Python application uses a native package built for glibc. Why might switching from Debian slim to Alpine cause dependency installation or runtime execution to fail?
2. A base image with tag **3.12-slim** is updated. Why might two builds at different times receive different content even though the Dockerfile has not changed?
3. When should you use a full runtime image, slim, Alpine, distroless, or scratch?
4. Why can a statically built Go binary run in scratch yet still require CA certificates or timezone data?
5. A Dockerfile declares **ARG NODE_VERSION** before FROM and uses the variable in RUN. Why must ARG be redeclared inside the stage?
6. In multi-architecture builds, what are the roles of **BUILDPLATFORM**, **TARGETOS**, and **TARGETARCH**?
7. A Dockerfile has builder and release stages. Why can the release image omit the builder's compiler while the build cache still retains intermediate data?
8. Propose a base image for a production API and describe how to verify compatibility, security, size, and digest before release.

## 14. Key takeaways

- **FROM** starts a build stage and selects the base image providing the user space filesystem and initial configuration for the stage.
- Base images should be chosen based on runtime, native dependencies, libc, architecture, size, provenance, support lifecycle, and security requirements.
- Full images are convenient for building/debugging; slim reduces packages; Alpine uses musl; distroless keeps a minimal runtime; scratch is an empty filesystem.
- Tags help identify versions but are mutable. Digests identify specific content; pair digest pinning with a security update process.
- **ARG** before FROM can parameterize image references; redeclare ARG inside a stage if needed within that stage.
- Multiple FROM instructions create multiple build stages. Use **AS** and **COPY --from** to transfer necessary artifacts from builder to runtime.
- Select platforms deliberately for multi-architecture builds and test the final image on the actual deployment platform.
