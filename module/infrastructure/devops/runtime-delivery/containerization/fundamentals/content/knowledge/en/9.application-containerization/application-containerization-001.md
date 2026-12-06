# Identifying Runtime, System Libraries, and Artifacts to Package

An application that runs on a development machine is not guaranteed to run in a container. The image might be missing the runtime, dynamic linker, system libraries, CA certificates, timezone data, or the very artifact that the application needs to execute. To prepare an image properly, you must clearly identify **which program will run**, **which execution environment it needs**, **which libraries must be present at runtime**, and **which files need to be included in the image**.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package applications and isolate processes using images, layers, runtimes, namespaces, and cgroups. This lesson focuses on the application preparation step: listing the runtime and dependencies actually needed at run time, distinguishing them from tools only needed at build time, and organizing the Dockerfile so the final image contains the required components without carrying unnecessary ones.

## 1. Four Questions Before Writing a Dockerfile

Before choosing a base image, answer four questions:

1. **How is the application launched?** For example: a native executable, a JAR, a Python script, a Node.js application, or a .NET application.
2. **Which runtime executes the artifact?** For example: JVM, Node.js, Python interpreter, .NET runtime, or no separate language runtime if the binary already self-contains what it needs.
3. **Which dependencies need to exist at run time?** These may include C/C++ libraries, dynamic loaders, TLS libraries, database client libraries, CA certificates, timezone data, fonts, or native extensions.
4. **Which artifacts and data need to be included in the image?** For example: binaries, JARs, the `dist` directory, production dependencies, static files, templates, and default configurations.

Do not choose an image solely based on language name or size. A Java application can still require native libraries via JNI; a Go binary can require system libraries if built with cgo; a Python application can require C libraries used by a Python package. Identify dependencies from the artifact and how the application operates in practice.

```mermaid
flowchart TD
    A[Source code and build configuration] --> B[Identify output artifact]
    B --> C[Identify execution runtime]
    C --> D[Analyze runtime dependencies]
    D --> E[Choose base image and system libraries]
    E --> F[Package artifact and required files]
    F --> G[Test in a clean runtime image]
    G --> H[Deployment-ready image]
```

## 2. Distinguishing Source Code, Artifacts, and Runtime

These three concepts are related but not synonymous:

| Component | Meaning | Examples |
|---|---|---|
| Source code | Human-written content used as build input | `.java`, `.py`, `.js`, `.go`, `.c`, `.cpp` |
| Artifact | Build output or set of files to be deployed | JAR, ELF binary, `dist` directory, wheel, compiled package |
| Runtime | Environment or program that executes the artifact | JVM, Node.js, Python, .NET runtime, dynamic loader and related libraries |

For a Java application, the artifact might be `app.jar`; the runtime is a JVM compatible with the bytecode and the modules the application requires. For a C++ application, the artifact is an ELF binary; the runtime may include the dynamic loader, `libstdc++`, `libgcc_s`, OpenSSL, or other native libraries. For a frontend application built into static assets, the runtime might just be a web server serving files instead of Node.js.

The key is to package what is needed to **run the artifact**, not by default to package the entire environment used to **create the artifact**.

## 3. Identifying the Runtime Type by Application

Start from how the application is launched and the build output. A project may contain multiple runtimes, so you must identify the process that will actually run inside the container.

### 3.1. Java and JVM

Java applications are typically packaged as JAR or WAR files. If the application is an executable JAR, the launch command usually looks like:

```bash
java -jar app.jar
```

The runtime image needs a JRE or a JDK capable of running the application, with a Java version compatible with the bytecode and framework. A JDK contains development tools such as a compiler and debugger; if the container only runs a JAR, usually only the Java runtime is needed.

Simple Dockerfile example:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY build/libs/app.jar /app/app.jar
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

If the application uses JNI, drivers, or native libraries, also check the CPU architecture, libc, and `.so` libraries required by the native component. Having a JRE does not mean all native dependencies are already present.

### 3.2. Node.js

A Node.js server application usually needs:

- A Node.js runtime compatible with the syntax and APIs the application uses.
- JavaScript artifacts or a build directory such as `dist/`.
- Production dependencies declared in the package manifest and lockfile.
- Native addons built for the right architecture and ABI of Node.js/the underlying runtime.

Example of starting the server:

```bash
node dist/server.js
```

If building a frontend into static HTML, CSS, and JavaScript, Node.js may only be needed in the build stage. The final image may only need Nginx or an equivalent web server to serve `dist/`.

### 3.3. Python

A Python application typically needs the Python interpreter, runtime packages, and native libraries on which the packages depend. The deployment artifact can be a source package, wheel, virtual environment, or a prepared application directory.

Example:

```bash
python -m app
```

If using packages with native extensions, check that the wheels are compatible with the Python version, architecture, and libc of the image. Wheels built on glibc do not automatically run on Alpine using musl. Packages such as image processing, cryptography, or database driver libraries may require additional system libraries.

### 3.4. .NET

.NET applications can be published as framework-dependent or self-contained:

- **Framework-dependent:** the runtime image must provide a compatible .NET runtime.
- **Self-contained:** the artifact includes the .NET runtime needed for the application, but may still depend on system libraries and the platform ABI.

With framework-dependent deployment, the base image usually uses the ASP.NET runtime or .NET runtime depending on whether it is a web app or worker. The SDK is usually only needed in the build stage.

### 3.5. Go, Rust, C, and C++

Compiled languages can produce directly executable binaries, but not every binary is independent of the operating system:

- Go builds without cgo can usually produce binaries with fewer native library dependencies; when cgo is enabled, the binary may depend on libc or C libraries.
- Rust can link statically or dynamically depending on target and build configuration; crates using native libraries can add dependencies.
- C/C++ usually link against dynamic libraries such as `libstdc++`, `libgcc_s`, OpenSSL, or application libraries.
- Binaries may depend on a specific dynamic loader and glibc/musl version.

Do not conclude a binary is static just because it was built with Go or Rust. Inspect the actual artifact.

## 4. Identifying Artifacts to Package

An artifact is the output required to launch the application. The artifact list varies by application type:

| Application Type | Artifacts Typically Needed in Runtime Image | Files Often Needed Only in Build Stage |
|---|---|---|
| Java service | Executable JAR/WAR, Java runtime | `.java` source, compiler, test reports, build cache |
| Node.js API | JavaScript files, production dependencies, package metadata needed at runtime | Dev dependencies, source build tools, test fixtures |
| Static frontend | `dist` or `build` directory | Node.js, package manager, source, and bundler |
| Python service | Application source/package, runtime dependencies, Python interpreter | Compiler, headers, test tools, build backend |
| .NET service | Publish directory and corresponding runtime if framework-dependent | SDK, source code, test assemblies |
| C/C++ service | Binary, non-sensitive config files, and runtime libraries | Compiler, linker, headers, static analysis tools |
| Go/Rust service | Binary and actual runtime dependencies | Toolchain, source, module cache, test binaries |

In addition to the main artifact, check whether the application needs the following components:

- Static files, templates, migrations, or schemas read at startup.
- Default configuration files; environment-specific configuration should usually be passed via environment variables, config mounts, or secret mounts.
- CA certificates when connecting over HTTPS or to TLS-enabled services.
- Timezone data if the application requires timezones other than UTC or uses a timezone database.
- Locale data, fonts, or NLP data if the application performs corresponding processing.
- Native plugins, codecs, database client libraries, or dynamically loaded modules.
- Initialization scripts, entrypoints, or health checks if required by the deployment design.

Do not put secrets, private keys, `.env` files containing credentials, or development environment data into the image. That data should be supplied at deployment time through appropriate configuration and secret management mechanisms.

## 5. Analyzing Dependencies of Native Binaries

For Linux binaries, you need to know what ELF type it is, what architecture it targets, which dynamic loader it uses, and which shared libraries it depends on.

### 5.1. Checking Format and Architecture with `file`

Run in an environment with the `file` utility:

```bash
file ./app
```

Example output:

```text
app: ELF 64-bit LSB pie executable, x86-64, dynamically linked, interpreter /lib64/ld-linux-x86-64.so.2
```

This information indicates that the binary is a 64-bit ELF, x86-64 architecture, dynamically linked, and requires the dynamic loader at the stated path. If the runtime image lacks that loader, the binary can fail with an error like `No such file or directory` even though the executable file exists.

### 5.2. Checking Dynamic Loader and Required Libraries

`readelf` can read ELF metadata:

```bash
readelf -l ./app | grep -i interpreter
readelf -d ./app | grep NEEDED
```

`INTERP` indicates the dynamic loader; `NEEDED` entries list the shared libraries directly required by the binary. Example:

```text
INTERP  /lib64/ld-linux-x86-64.so.2
NEEDED  libstdc++.so.6
NEEDED  libgcc_s.so.1
NEEDED  libc.so.6
```

These are direct dependencies. Each library may itself depend on other libraries, so you must analyze the entire dependency tree rather than only the initial `NEEDED` entries.

### 5.3. Using `ldd` on Trusted Binaries

On Linux, `ldd` displays the dynamic libraries resolved by the loader for a binary:

```bash
ldd ./app
```

Example:

```text
linux-vdso.so.1
libstdc++.so.6 => /lib/x86_64-linux-gnu/libstdc++.so.6
libgcc_s.so.1 => /lib/x86_64-linux-gnu/libgcc_s.so.1
libc.so.6 => /lib/x86_64-linux-gnu/libc.so.6
```

If `not found` appears, the image or test environment is missing a required library or the loader cannot find the library in configured paths. Only run `ldd` on trusted binaries: in some implementations, inspection may interact with the binary's dynamic loader. For untrusted files, prefer static analysis tools such as `readelf` or `objdump` in a safe environment.

### 5.4. From Shared Library Name to Operating System Package

The `.so` name required by a binary is not necessarily the same as the installable package name. For example, `libstdc++.so.6` may be provided by the `libstdc++6` package on Debian/Ubuntu or the corresponding package on another distro.

On Debian/Ubuntu, you can query which package owns an installed file:

```bash
dpkg -S /usr/lib/x86_64-linux-gnu/libstdc++.so.6
```

On Alpine, use the corresponding package database, such as `apk info --who-owns` if the file is installed. Package names and paths vary by distro, version, and architecture.

After identifying the package, install the runtime package into the final image. Do not arbitrarily copy a few `.so` files from the host or builder because they may require symlinks, loaders, configuration, or other dependencies.

## 6. ABI, libc, and Architecture Must Be Compatible

A binary can be completely present in the image and still fail to run if the runtime platform is incompatible.

### 6.1. glibc and musl

glibc and musl are two common libc implementations on Linux. Debian and Ubuntu typically use glibc; Alpine Linux uses musl. A binary built for glibc does not automatically run on musl, because the dynamic loader, symbols, and ABI can differ.

For example, the binary requires:

```text
/lib64/ld-linux-x86-64.so.2
```

but an Alpine image does not provide the glibc loader at that path. The error may look like the executable file does not exist. Check the interpreter in the ELF before changing file permissions or paths.

Solutions usually involve building on a platform compatible with the runtime image, choosing a base image using the same libc, or using a supported and tested compatibility solution. Do not add a random loader to the image to mask an ABI error.

### 6.2. Library Symbol Versions

A binary built on a newer distribution may require newer glibc or `libstdc++` symbols than those present in the runtime image. The error message may look like:

```text
version `GLIBC_2.xx' not found
```

This indicates that the current runtime library does not provide the symbol version required by the binary. This can be addressed by building on an older platform compatible with the target runtime, or updating the runtime image to an appropriate library version. Choose the approach that meets the application's support and security update policies.

### 6.3. CPU Architecture

The artifact must match the architecture of the runtime host or have a configured emulation layer. For example, `linux/amd64` and `linux/arm64` native binaries cannot be directly interchanged.

Inspect the image platform:

```bash
docker image inspect --format '{{.Os}}/{{.Architecture}}' my-app:1.0
```

With Buildx, specify build platforms:

```bash
docker buildx build --platform linux/amd64,linux/arm64 -t my-app:1.0 --push .
```

Ensure the binary is built for the right target of each variant. Do not copy an AMD64 binary into an ARM64 image just because the files have the same name.

## 7. Frequently Overlooked System Libraries

Not every dependency appears in a language manifest file. Several components often need verification:

| Component | When Needed | Example Package or Data |
|---|---|---|
| Dynamic loader and libc | Dynamically linked binaries | glibc or musl and corresponding loader |
| C/C++ runtime | Binaries using C++ or runtime support | `libstdc++`, `libgcc` |
| TLS/crypto | TLS connections or native crypto | OpenSSL runtime library, CA certificates |
| CA certificates | Verifying server certificates | `ca-certificates` |
| Timezone database | Timezone conversion or using zone IDs | `tzdata` |
| Database client library | Native drivers requiring client libraries | For example PostgreSQL, Oracle, or ODBC libraries depending on the driver |
| Fonts and fontconfig | Rendering PDFs, images, or text needing fonts | Font packages and fontconfig |
| Image/media codecs | Image, audio, or video processing | Appropriate codecs and native libraries |
| Locale data | Applications needing locales beyond minimal config | Locale package or distro locale data |

Do not install every package in the table out of habit. Identify which features the application actually uses, which libraries are loaded, and which packages provide them. Installing the minimum necessary dependencies reduces image size and attack surface.

## 8. Distinguishing Build-Time vs. Runtime Dependencies

A dependency may be needed during compilation but not when running. For example, compilers, linkers, headers, package managers, test runners, and build tools generally belong only to the build stage.

| Dependency | Build Stage | Runtime Image |
|---|---|---|
| Compilers like GCC/Clang | Usually needed | Usually not needed if only running a binary |
| `.h` headers and development packages | Needed when compiling native code | Usually not needed |
| Linkers and build tools | Needed when producing artifacts | Only needed if the application actually invokes them at runtime |
| Runtime libraries like `libstdc++` | May be needed for linking/testing | Needed if the binary dynamically links against them |
| JVM/Node/Python/.NET runtime | May be used in build/test | Needed if the artifact requires that runtime |
| Application production packages | Can be prepared in the build stage | Needed according to the application packaging model |
| Test frameworks and test data | Needed during testing | Usually not needed in the production image |
| CA certificates and timezone data | May be used in tests | Needed if the application uses TLS or corresponding timezones |

Multi-stage builds allow installing compilers and build dependencies in the first stage, then copying only the artifact and installing runtime dependencies in the final stage.

```mermaid
flowchart LR
    subgraph Build stage
        A[Source code] --> B[Compiler and build tools]
        B --> C[Artifact]
    end
    subgraph Runtime stage
        D[Runtime base image] --> E[Required system libraries]
        C --> F[Copy artifact]
        E --> G[Final image]
        F --> G
    end
```

## 9. Multi-Stage Build Example for a C++ Application

Suppose a C++ application is built on Debian and dynamically links against `libstdc++`:

```dockerfile
FROM debian:bookworm AS build
RUN apt-get update && apt-get install -y --no-install-recommends \
    g++ make libc6-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /src
COPY . .
RUN make

FROM debian:bookworm-slim AS runtime
RUN apt-get update && apt-get install -y --no-install-recommends \
    libstdc++6 ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY --from=build /src/bin/server /app/server
USER 10001:10001
ENTRYPOINT ["/app/server"]
```

The build stage contains the compiler and headers to produce the binary. The runtime stage only installs the library needed for the binary to run, CA certificates if the application calls TLS services, and copies the executable. Both stages use the same Debian family to reduce the risk of libc incompatibility.

The package list in this example is illustrative only. Analyze the actual binary to determine whether `libgcc-s1`, OpenSSL, or other dependencies are also required. If the binary is statically linked, the library list may differ, though you still need to check data files and system components used by the application.

After building, you can inspect the artifact in the build stage:

```bash
readelf -d ./bin/server | grep NEEDED
```

And test in the final runtime image to catch missing dependencies. Do not treat analysis results on a development machine as sole proof that the runtime image is complete.

## 10. Example Packaging a Java Application

For a Java application, the build stage uses a JDK and build tool; the runtime stage only needs a compatible JRE and the JAR:

```dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /src
COPY pom.xml .
COPY src/ ./src/
RUN mvn -B package -DskipTests

FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=build /src/target/app.jar /app/app.jar
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

The JDK and Maven exist only in the build stage. The final image provides the JVM to run the JAR. If the application uses native libraries, fonts, or additional timezone data, include those components in the runtime stage according to actual requirements.

Do not copy the entire `target` directory if it contains test reports, temporary files, or artifacts not needed at runtime. Copy only the exact output files and resources the application requires.

## 11. Verifying the Runtime Image After Packaging

A successful image build does not prove the application can run in production. Test using the final runtime image, not just inside the build stage.

### 11.1. Inspecting Metadata and Entrypoint

```bash
docker image inspect my-app:1.0
docker image inspect --format '{{json .Config.Entrypoint}} {{json .Config.Cmd}}' my-app:1.0
```

Confirm that the image has the intended entrypoint, command, user, working directory, default environment, and port metadata by design. `EXPOSE` only documents the intended port; it does not publish the port itself.

### 11.2. Test Running in a New Container

```bash
docker run --rm --name app-smoke-test my-app:1.0
```

If the application requires external configuration or services, provide corresponding test configuration. Check logs and exit code, and verify that the process runs in the foreground and can stop cleanly.

### 11.3. Inspecting Libraries in the Runtime Image

If the image has a shell and diagnostic tools, you can open a shell:

```bash
docker run --rm -it --entrypoint sh my-app:1.0 -i
```

Inside the container, inspect the executable and dependencies using available tools. Minimal or distroless images typically lack a shell, `ldd`, `file`, or a package manager. In that case, perform analysis in the build/debug stage or use a compatible diagnostic image; do not add debug tools to the production image merely for temporary convenience.

### 11.4. Testing Real Behavior

A dependency may only be loaded when a specific feature is used. For example, a codec library is loaded only when processing a certain media type; a database driver connects only on the first request. Therefore, smoke tests should cover critical execution paths:

- Start the application and check the health endpoint.
- Connect to the database, message broker, or dependent services if needed by the application.
- Perform an outbound TLS operation to verify CA certificates.
- Render files, process images, or execute native tasks if those are product features.
- Verify timezone, locale, or fonts when the application relies on such data.

## 12. Common Errors When Runtime or Dependencies Are Missing

| Symptom | Possible Cause | Investigation Direction |
|---|---|---|
| `exec format error` | Binary has wrong architecture or incompatible format | Use `file`, check `--platform` and host architecture |
| `No such file or directory` even though binary exists | Missing dynamic loader or interpreter recorded in ELF | Use `readelf -l` to check `INTERP` |
| `error while loading shared libraries` | Missing `.so` or loader cannot find library | Use `readelf -d`, `ldd` on trusted binaries, and check runtime packages |
| `GLIBC_x.y not found` | Binary requires newer glibc symbols than runtime image | Compare build and runtime environments; build on compatible base or update runtime |
| `libstdc++.so.6: cannot open shared object file` | Missing C++ runtime library | Identify the package providing `libstdc++.so.6` on the runtime distro |
| HTTPS reports certificate validation error | Missing or outdated CA certificate bundle | Check the `ca-certificates` package and trust store configuration |
| Incorrect time display | Missing timezone data or wrong timezone config | Check `tzdata`, `TZ` variable, and application requirements |
| Java reports unsupported class version | JVM runtime is older than compiled bytecode | Cross-check Java target and JRE version |
| Node native addon fails to load | Wrong Node ABI, architecture, or native library | Check Node version, addon, and shared libraries |
| Python native module import fails | Incompatible wheel or missing shared library | Check Python ABI, libc, architecture, and native dependencies |

When troubleshooting, identify the failing layer first: wrong artifact, missing runtime, incompatible loader, missing library, or unpackaged system data. Avoid randomly installing extra packages until there is evidence of the required dependency.

## 13. Principles for Choosing a Base Image and Minimizing Runtime

The base image must fit the application's runtime and dependencies. Consider:

- Supported runtime version compatible with the artifact.
- Base OS, libc, dynamic loader, and CPU architecture.
- Ability to install or supply required system libraries.
- Security update cadence and trusted publishing source.
- Ease of testing, observability, and troubleshooting.
- Image size and number of unnecessary packages.

The smallest image is not always the right image. If you choose Alpine while the binary requires glibc, the compatibility overhead can outweigh the size benefit. If using distroless, you need a separate dependency analysis and debugging workflow because the final image usually has no shell or package manager.

Install packages from the distro's repository in the runtime stage and pin versions according to an appropriate build policy. Avoid arbitrarily copying libraries from the host machine, as paths, symlinks, and transitive dependencies may be incomplete.

## 14. A Repeatable Process

You can use the following process for each application before containerizing it:

1. Identify the launch command and output artifact type.
2. Identify the runtime and minimum compatible version.
3. Check architecture, executable format, dynamic loader, and ABI.
4. List required shared libraries, runtime packages, and system data.
5. Classify dependencies into build-time and runtime.
6. Choose a base image compatible with the artifact and security policy.
7. Use multi-stage builds to keep compilers, SDKs, and build tools out of the final image.
8. Copy the exact artifact, static files, templates, and required default configurations.
9. Run smoke tests in the final image on the target platform.
10. Record dependencies, runtime versions, and image digests to support reproducibility and traceability.

The outcome of the process should be a clear list of runtime, version, system packages, artifacts, data files, and launch command. That list makes the Dockerfile readable and helps operations teams know what the image depends on.

## 15. Takeaways

- Identify the artifact and launch command before choosing a base image.
- Language runtime and system libraries are two distinct dependency layers; an application may need both.
- Native binaries depend on architecture, dynamic loader, libc, ABI, and shared libraries.
- `file`, `readelf`, and `objdump` help analyze format, interpreter, and dependencies; `ldd` should be used on trusted binaries.
- Shared library names and OS package names may differ; install runtime packages from the appropriate repository.
- Distinguish compilers, SDKs, headers, and test tools from runtime libraries actually needed when running.
- Multi-stage builds keep build tools in early stages and put only artifacts and runtime dependencies into the final image.
- CA certificates, timezone data, fonts, and locales can be runtime dependencies even when not listed in language manifests.
- Test the final image on the right architecture and with real features; a successful build alone does not prove the runtime is complete.
- Choose a minimal image after identifying and verifying dependencies, not based on size alone.

When runtime, system libraries, and artifacts are properly identified, the image can contain everything needed for the application to run reliably while removing compilers, development tools, and unnecessary data from the deployment environment.
