# Choosing Minimal, Distroless, or Scratch Base Images Based on Requirements

## 1. Objectives and Scope

The base image determines what is present in an application image's filesystem: system libraries, language runtimes, CA certificates, timezone data, system utilities, and sometimes a shell and package manager. Choosing a base image therefore impacts image size, compatibility, patching workflows, observability, and container operations.

There are multiple options with varying levels of minimalism. A full Linux image offers rich utilities and broad compatibility; slim variants trim down packages; Alpine has a small footprint and uses musl libc; distroless images include only the runtime and necessary components per variant; and `scratch` is an empty image for constructing a minimal filesystem from zero.

No single smallest option fits every application. A base image must be selected according to actual dependencies and operational needs. An overly minimal image may lack native libraries, certificates, timezone data, user databases, or tools required for the application to function. Conversely, an image with too many packages increases size, patching surface, and components to manage.

This lesson belongs to the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, focusing on how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while distinguishing containers from virtual machines. Learners practice building, distributing, and running images, as well as managing networking, storage, resources, security, and the deployment lifecycle. Selecting a base image is a key decision in the image build and deployment workflow.

After this lesson, you will be able to:

- Distinguish full Linux, slim, Alpine, distroless, and `scratch` images.
- Identify runtime dependencies before choosing a base image.
- Select a base image suited to the language, native libraries, and CPU architecture.
- Use multi-stage builds to separate build tools from the runtime image.
- Verify execution, certificates, timezone, user setup, and observability.
- Evaluate security updates, image provenance, and operational costs.

## 2. What Does the Base Image Affect?

The base image is the starting point of a stage in a Dockerfile. Subsequent instructions add the application, libraries, configuration, and metadata. With multi-stage builds, the build stage can use a full-featured image while the runtime stage uses a smaller base image.

The base image affects these areas:

| Area | Questions to Answer |
|---|---|
| OS and libc | Does the app require glibc, musl, or specific native libraries? |
| Language runtime | Are a JRE, Node.js, Python runtime, or other runtime needed in the final image? |
| Certificates and TLS | Does the app make HTTPS calls, verify TLS, or need a custom trust store? |
| Timezone and locale | Does the app rely on timezones, locales, or formatting data? |
| Users and filesystem | Which UID/GID does the process run under, and which directories must it write to? |
| Operational tools | Are a shell, package manager, `curl`, `ps`, or diagnostic tools needed? |
| Security and maintenance | Is the base image updated, vulnerability-scanned, and provenance-tracked? |
| Platforms | Which CPU architectures and target OSes does the image support? |

Minimal images can reduce package counts, transfer sizes, and components that may harbor vulnerabilities. However, small size alone does not prove an image is secure. The application, copied libraries, runtime settings, host kernel, container privileges, and update workflow still govern most of the risk.

## 3. Common Base Image Options

### 3.1. Full Linux Images

Images based on Debian, Ubuntu, or a popular distribution usually provide many system packages, shells, package managers, and administrative utilities. They work well when applications depend on many native libraries, require diagnostic tools, or need an environment close to traditional servers.

Pros:

- Broad compatibility with software built for that distro's ecosystem.
- Easy to install additional packages during the build.
- Includes a shell and utilities for troubleshooting incidents.
- Extensive documentation, patching workflows, and package ecosystems.

Cons:

- Typically larger than minimal variants.
- More packages to monitor and update.
- Keeping build and debug tools in production images increases attack surface and maintenance overhead.

A full image can be the right choice when compatibility and operability outweigh size reduction. You can use it in the build stage and create a separate runtime stage holding only required components.

### 3.2. Slim Variants

Images such as Debian slim or slim variants of language runtimes keep a familiar base while stripping unneeded packages and utilities. They often strike a solid balance between compatibility, size, and operability.

Slim fits well when:

- The app needs glibc or packages from the Debian ecosystem.
- You want fewer packages than full images while retaining familiar system libraries.
- You need a pre-packaged language runtime.
- You want the ability to install packages during builds or in derived environments.

Do not assume every slim variant includes identical packages. Inspect the library list, CA certificates, timezone data, default user, and update schedule of the specific tag.

### 3.3. Alpine Linux

Alpine is a small distribution built on musl libc and BusyBox, often selected when a compact base image and simple package manager are desired. Alpine images can shrink size significantly compared to some equivalent Debian or Ubuntu images.

Pros:

- Small footprint.
- Includes the `apk` package manager for installing build packages.
- Includes a shell and basic BusyBox utilities.
- Well suited to applications and binaries built and tested against musl.

A major consideration is that Alpine uses musl instead of glibc. A binary or native library built for glibc may fail to run directly on Alpine. Some packages may need recompiling, compatibility layers, or a different base image.

Therefore, do not pick Alpine based solely on size. Check binary architecture, dynamic linker, and native libraries, and test the application inside the intended release image.

### 3.4. Distroless

Distroless refers to images containing only the application or language runtime plus necessary system libraries, omitting shells, package managers, and many userland utilities found in full Linux distributions.

Distroless variants are tailored by need. Variants exist for static binaries, C/C++ libraries, Java, Node.js, and other runtimes. Some variants include a trust store or non-root user setup; exact contents depend on the image and tag chosen.

Pros:

- Reduces unnecessary packages and utilities in the runtime image.
- Can reduce size compared to full runtime images.
- Limits interactive tools available inside the container.
- Can use variants with pre-installed language runtimes, avoiding manual runtime setup.

Cons:

- Typically lacks a shell and package manager.
- Harder to run commands like `sh`, `bash`, `curl`, `ps`, or `apt`/`apk` directly for live inspection.
- Must select the exact variant matching runtime libraries and the application.
- Adding packages later is inconvenient; requires modifying the Dockerfile or creating another stage.
- Compatibility issues must be diagnosed via logs, metrics, host tools, or a debug image.

Distroless does not mean an image has zero vulnerabilities, nor does it establish stronger kernel container isolation. It only trims what is packaged in the filesystem. The remaining application and libraries still need updates, scanning, and testing.

### 3.5. Scratch

`scratch` is a special empty image supported by Docker as a starting point. It contains no shell, package manager, libc, CA certificates, timezone data, or system utilities. When using `scratch`, the Dockerfile puts only files copied from build stages or the build context into the filesystem.

`scratch` fits well when:

- The application is a static binary carrying its own required components.
- You can pinpoint every runtime file that needs copying.
- No shell or package manager is needed in the container.
- Dependencies such as CA certificates, timezone, DNS, and user lookups have been verified.

`scratch` is unsuitable for apps needing a dynamic linker or external shared libraries unless those libraries are copied completely at matching versions. Standard Java, Node.js, or Python apps require runtimes and supporting libraries, making `scratch` impractical unless packaging a very specialized runtime.

`scratch` also omits system files many apps assume exist. If an app needs a trust store, timezone database, `/etc/passwd`, `/etc/group`, or temporary directories, the builder must supply them as required.

## 4. Comparing the Options

| Criterion | Full Linux | Slim | Alpine | Distroless | Scratch |
|---|---|---|---|---|---|
| System components | Many packages and utilities | Reduced packages | Small toolset, BusyBox | Only selected runtime and libraries | No default components |
| Common libc | Usually distro glibc | Usually distro glibc | musl | Depends on variant, usually image's base | No libc |
| Shell | Usually present | May be present | BusyBox shell | Usually absent | None |
| Package manager | Usually present | May be present | `apk` | None | None |
| Language runtime | Depends on image | May be present | May be present | Runtime-specific variants available | None |
| Ease of in-container debug | Higher | Moderate | Basic utilities available | Low | Very low |
| Minimalism | Lower | Medium | High | High | Highest |
| Self-supplying dependencies | Lower | Medium | Depends on app | Higher | Very high |
| Best fit | Broad compatibility, debugging, complex apps | Balance between compatibility and size | musl-compatible workloads | Production runtimes needing few packages | Static binaries with fully controlled filesystem |

Minimalism is not the sole metric. A distroless image with the right runtime can beat `scratch` for Java apps; a Debian slim image can be safer and easier to maintain than Alpine if the app relies on glibc; a full image may fit best when third-party software requires specific distro packages.

## 5. Identifying Dependencies Before Choosing an Image

### 5.1. Checking Binaries and Dynamic Libraries

For Linux binaries, determine whether a binary is static or depends on a dynamic linker and shared libraries.

Tools you can run in the build stage or a test environment:

~~~bash
file ./app
readelf -l ./app
readelf -d ./app
ldd ./app
~~~

- `file` shows binary type and architecture.
- `readelf -l` can display the required program interpreter.
- `readelf -d` displays the dynamic section and declared libraries.
- `ldd` shows found or missing shared libraries for trusted binaries.

Do not rely on a single command. Inspect the exact released binary and test running it on the final base image. For untrusted binaries, prefer static analysis tools like `readelf` instead of running utilities that may invoke the dynamic loader.

### 5.2. Checking Language and Runtime Needs

Different application types have different requirements:

| Application | Dependencies to Review |
|---|---|
| Go | CGO, dynamic libraries, DNS resolver, CA certificates, timezone, and files read by the app |
| Rust | libc, dynamic linker, native libraries, and binary linking mode |
| C/C++ | glibc or musl, `libstdc++`, `libgcc`, and other shared libraries |
| Java | JRE/JDK, native libraries, CA certificates, timezone, and fonts if needed |
| Node.js | Node runtime, native addons, libc, and shared libraries |
| Python | Python interpreter, native packages, shared libraries, CA, and timezone |
| .NET | .NET runtime or self-contained publish, native dependencies, and globalization data |

For example, a Java application cannot run just because its JAR was copied into `scratch`. It also requires a Java runtime and the system libraries that runtime depends on. A statically compiled Go binary fits `scratch` better, yet still requires checking CA certificates for HTTPS and timezone data if using IANA zones.

### 5.3. Checking CA Certificates

Applications making HTTPS calls need a trust store containing trusted CAs. Full or distroless images may supply a trust store depending on the variant. `scratch` has no built-in certificates.

Without a CA bundle, the app can hit certificate verification errors over HTTPS even when DNS and networking work. Identify whether the app uses the OS trust store or a custom trust store, then copy or configure the right bundle in the runtime image.

Do not copy self-signed certificates or internal CAs into shared images without a trust management process. Internal CAs and trust policies should be managed as environment security configuration.

### 5.4. Timezone, Locale, and DNS

Some applications need a timezone database to convert zones by names like `Asia/Ho_Chi_Minh`. A minimal image may lack `tzdata`. If the app uses only UTC, the full timezone database may be unnecessary; if business logic requires local timezones or DST history, provide matching data.

Locales and globalization data can also affect date formatting, numbers, and string sorting. For Java or .NET, check the runtime and specific globalization settings.

Container runtimes usually provide certain network files such as `/etc/resolv.conf` and `/etc/hosts` per container settings. However, apps may require NSS or specific resolver components. Test actual DNS resolution and network connectivity inside the runtime image rather than only confirming the binary starts.

## 6. Choosing Based on Operational Needs

### 6.1. When to Use Full or Slim Images

Choose Debian/Ubuntu or slim variants when:

- The app depends on glibc or native packages from the Debian ecosystem.
- A software vendor supports only a specific distribution or package group.
- The team needs built-in diagnostic tools during initial rollout.
- Full runtime dependencies are not yet cataloged and a broadly compatible environment is needed for verification.
- Image size is not the main constraint while stability and support matter more.

You can start with a full image to verify dependencies, then test a slim variant and re-validate. Moving to a smaller image should be treated as a runtime environment change requiring compatibility verification.

### 6.2. When to Use Alpine

Choose Alpine when:

- The app or binary has been built and tested with musl.
- Required packages exist in Alpine repositories.
- You want a smaller image while keeping a shell, package manager, and basic system tools.
- The team can maintain dedicated build/test workflows for Alpine.

If a binary was built on Debian/glibc, inspect the dynamic linker and shared libraries before switching to Alpine. Adding a compatibility package does not always resolve every ABI difference.

### 6.3. When to Use Distroless

Choose distroless when:

- The app's runtime and dependencies are clearly understood.
- A distroless variant matches the app's language or libraries.
- You want fewer unnecessary packages and tools in production images.
- The team already has logs, metrics, tracing, and out-of-container debugging workflows.
- The pipeline builds, scans, and tests the final image before release.

Distroless suits standardized production workloads. If the team frequently installs utilities inside running containers to investigate issues, build a separate debug image or use ephemeral debug containers per your orchestrator.

### 6.4. When to Use Scratch

Choose `scratch` when:

- The binary runs without an external dynamic linker or shared libraries.
- All required data files can be supplied explicitly.
- The app does not rely on a shell, package manager, or system utilities.
- It can run with numeric UID/GID and write to prepared paths.
- DNS, TLS, timezone, logging, signals, and shutdown have all been tested.

`scratch` often fits statically linked Go or Rust binaries and specialized programs. Carefully evaluate CGO, native dependencies, and system files; do not assume a small binary is self-contained purely from the programming language.

## 7. Decision Flowchart

~~~mermaid
flowchart TD
    A["Identify app and runtime dependencies"] --> B{"Need shell/package tools in production container?"}
    B -->|Yes| C{"Need glibc compatibility or distro packages?"}
    C -->|Yes| D["Choose Debian/Ubuntu or slim"]
    C -->|No; musl tested| E["Consider Alpine"]
    B -->|No| F{"Does a distroless variant match runtime?"}
    F -->|Yes| G["Consider distroless"]
    F -->|No| H{"Static binary and all runtime files identified?"}
    H -->|Yes| I["Consider scratch"]
    H -->|No| J["Use slim or dependency-compatible base"]
    D --> K["Build, scan, and test final image"]
    E --> K
    G --> K
    I --> K
    J --> K
~~~

The diagram is an initial selection guide. The final decision must rest on build and test results of the application inside the target image.

## 8. Using Multi-Stage Builds to Separate Build and Runtime Images

Multi-stage builds let you use an image with compilers, package managers, and source toolchains in the build stage, then copy artifacts to a minimal runtime image. Thus, you never install compilers in the production image.

General structure:

~~~dockerfile
FROM build-image AS build
WORKDIR /src
COPY . .
RUN ./build-command

FROM runtime-image AS runtime
WORKDIR /app
COPY --from=build /src/output /app/output
USER 10001:10001
ENTRYPOINT ["/app/output"]
~~~

The build stage can include package managers, shells, and test tools. The runtime stage receives only needed artifacts and dependencies. Not every file in the build stage needs copying; define clearly what runtime requires.

## 9. Example: Static Go Binary Running on Scratch

The following example illustrates a Go application compiled with CGO disabled and running on `scratch`. The build stage installs CA certificates to copy the trust store into the runtime image:

~~~dockerfile
# syntax=docker/dockerfile:1

FROM golang:1.24-alpine AS build
WORKDIR /src

RUN apk add --no-cache ca-certificates
COPY go.mod go.sum ./
RUN go mod download

COPY . .
ARG TARGETOS
ARG TARGETARCH
RUN mkdir -p /out
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -ldflags="-s -w" \
    -o /out/server ./cmd/server

FROM scratch AS runtime
COPY --from=build /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/
COPY --from=build /out/server /server

USER 65532:65532
ENTRYPOINT ["/server"]
~~~

Explanation:

- The `build` stage uses the Go toolchain and `apk` to prepare the compiler and CA bundle.
- `CGO_ENABLED=0` tells Go to build without CGO for this binary; confirm app and dependency compatibility.
- `TARGETOS` and `TARGETARCH` let BuildKit inject the target platform for cross-compilation.
- The `runtime` stage begins from `scratch`, so it has no shell, package manager, or default libc.
- Both the binary and CA bundle are copied explicitly from the build stage.
- `USER` uses numeric UID/GID for non-privileged execution without needing `/etc/passwd`.

This example assumes the app needs no shared libraries, timezone database, or other system files. If the app needs named timezones, copy matching zoneinfo data. If it writes temporary files, prepare writable directories or mount volumes; `scratch` does not automatically create standard directories apps might expect.

After building, inspect the actual binary and test-run the final image. Disabling CGO is not sole proof that a binary requires no system files.

## 10. Example: Java Running on Distroless

Java applications typically require a JVM/JRE and runtime libraries. A Java distroless variant supplies a suitable runtime, while the build stage uses a full Maven or Gradle image.

~~~dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace

COPY pom.xml .
RUN mvn -B -DskipTests dependency:go-offline

COPY src ./src
RUN mvn -B -DskipTests package

FROM gcr.io/distroless/java21-debian12:nonroot AS runtime
WORKDIR /app
COPY --from=build --chown=65532:65532 /workspace/target/app.jar /app/app.jar

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

The `build` stage holds Maven and the JDK to create the JAR. The `runtime` stage uses a distroless variant with a Java runtime; no compiler or Maven is copied. Illustrative tags must be verified as actively maintained and compliant with project versioning policies before production use.

With distroless, you cannot rely on an in-image shell to run diagnostic commands. Applications should log to stdout/stderr, expose health endpoints or metrics, and be observed via the platform. When debug tools are needed, build a dedicated debug target derived from the runtime image or use host/orchestrator debugging mechanisms.

## 11. Testing Minimal Images Before Release

An image that builds cleanly is not guaranteed to run properly in production. Test the final runtime image itself, because build stages often include libraries and tools absent from runtime.

Key check categories:

| Check | Goal | How to Perform |
|---|---|---|
| Startup | Does the binary or runtime start cleanly? | Run a container and check exit code and logs |
| Dynamic libraries | Are any linkers or shared libraries missing? | `file`, `readelf`, `ldd` on appropriate binaries and runtime checks |
| TLS | Does HTTPS validate CAs? | Call a test endpoint with the right trust store |
| DNS | Do service names resolve? | Run queries from the app or suitable test utilities |
| Timezone | Is business time accurate? | Verify UTC and required timezones |
| User and permissions | Does the process run non-root and write where expected? | Inspect user config, check writable directories |
| Signals | Does the app receive `SIGTERM` and stop gracefully? | Stop container with a timeout and inspect logs |
| Health and metrics | Can health be observed without a shell? | Check endpoints, metrics, tracing, and logs |
| Platform | Does the image match the target architecture? | Build and run on every supported platform |
| Security | Are image and dependencies tracked for vulnerabilities? | Image scanning, SBOM, and update workflows |

Helpful Docker inspection commands:

~~~bash
# Build the exact runtime target
docker build --target runtime -t app:runtime .

# View user and entrypoint configuration
docker image inspect app:runtime

# Test-run and inspect logs
docker run --rm app:runtime

# Stop a running container with a grace period
docker stop --timeout 30 app-container
~~~

For distroless or `scratch`, `docker exec -it CONTAINER sh` typically fails because the image has no shell. This is expected behavior. Use logs, metrics, `inspect`, `docker top`, host tools, or a debug image to investigate.

## 12. Security and Maintenance of Base Images

### 12.1. Fewer Packages Mean Fewer Things to Manage

Images with fewer packages typically have fewer components to scan and update. Removing compilers, package managers, shells, and unneeded tools from runtime can reduce the attack surface and transfer size.

However, remaining components still need updates. A distroless or `scratch` image can hold an application binary with vulnerabilities; libraries copied from the build stage can also carry vulnerabilities. Having no shell does not mean a process cannot be exploited.

### 12.2. Pinning Versions and Digests

Prefer explicit version tags over mutable tags like `latest`. When you need base images not to change between builds, pin by digest. Maintain an active process to bump digests when upstream releases patches.

Pinning digests gives builds deterministic inputs, yet does not automatically pull patches. Leaving an old digest untouched indefinitely can leave images on an outdated base.

### 12.3. Scanning and Provenance Tracking

Pipelines should:

- Scan both base images and final images under vulnerability policies.
- Generate or store SBOMs to track packages and dependencies inside the image.
- Track origin, signatures, and artifact provenance if release policies require them.
- Update base images periodically and when impactful vulnerabilities appear.
- Rebuild applications when dependencies or base images are patched.
- Store digests of tested and deployed images for traceability.

Scanner findings should be evaluated against exploitability, packages actually present at runtime, and organizational remediation policies. Choosing a minimal image reduces findings, though low CVE counts alone must not be the sole criterion for declaring an image secure.

## 13. Common Mistakes When Selecting Base Images

| Symptom | Possible Cause | Troubleshooting Action |
|---|---|---|
| Binary runs on Debian yet fails on Alpine | glibc vs. musl difference or missing shared library | Build for musl or pick a glibc-compatible base |
| `scratch` container starts and reports missing files | Missing CA, timezone, config, or runtime directory | List required app files and copy intentionally |
| HTTPS certificate verification fails | Runtime image lacks trust store or internal CA | Provide matching CA bundle and check trust policy |
| Java fails to run in `scratch` | Missing JVM/JRE and required libraries | Use distroless Java or an appropriate runtime image |
| Cannot `docker exec` into container | Image has no shell | Use logs, `inspect`, host tools, or a debug image |
| App cannot write files | Directory does not exist or user lacks permission | Create directory in build stage, set ownership, or mount volume |
| Incorrect timezone displayed | Missing `tzdata` or wrong timezone config | Use UTC or supply required timezone data |
| Small image is hard to patch | Base or binary lacks a clear update workflow | Pin sources, monitor upstream, and rebuild periodically |
| Runtime image lacks native libraries | Copied binary/JAR without dependencies | Analyze dependencies and test on final runtime |
| Scanner reports few CVEs yet app remains insecure | Focusing only on base image finding counts | Evaluate the app, configuration, privileges, and supply chain |

## 14. Base Image Selection Workflow

Apply this workflow to each workload:

1. **Identify the runtime:** is the app Go, Rust, Java, Node.js, Python, .NET, or a native binary?
2. **List dependencies:** identify libc, dynamic libraries, CAs, timezone, locale, fonts, config files, and writable directories.
3. **Identify operational needs:** are a shell, package manager, debug tools, or agents required inside the container?
4. **Pick a few candidates:** full/slim, Alpine, distroless, or `scratch` based on dependencies.
5. **Create a separate runtime stage:** use multi-stage builds to transfer only artifacts and required files.
6. **Test the final image:** test startup, external dependencies, TLS/DNS, permissions, signals, and health.
7. **Measure and scan:** compare size, pull time, resources, SBOM, and scanner outputs.
8. **Lock sources and update schedule:** pin tags or digests, monitor upstream, and establish patch rebuild workflows.
9. **Record deployment metadata:** save tested image digests so rollouts use verified artifacts.

Do not pick a base image solely by comparing download sizes. Factor in build time, compatibility, debugging cost, patching policies, and long-term operational effort.

## 15. Conclusion

Full and slim Linux images suit workloads needing broad compatibility, system packages, or in-container diagnostics. Alpine is a compact choice when applications are compatible with musl and Alpine packages. Distroless suits production runtimes with well-defined dependencies and external observability workflows. `scratch` is suited for apps that supply their own binary and all runtime files, typically statically linked binaries.

Multi-stage builds let you use full tooling for compiling and testing, then construct a smaller runtime image by copying exact artifacts. Before releasing, verify libc, shared libraries, CA certificates, timezone, DNS, user, write permissions, signals, and observability inside the final image itself.

Minimal base images reduce size and managed package counts, but they do not replace patching, image scanning, container privilege controls, and host kernel hardening. The best choice is the smallest image that still satisfies all verified dependencies, compatibility requirements, and operational needs.
