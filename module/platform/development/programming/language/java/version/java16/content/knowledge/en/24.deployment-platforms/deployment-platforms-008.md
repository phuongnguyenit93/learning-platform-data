# Keeping JDKs, Native Toolchains, and Base Images Consistent in CI

A multi-platform CI pipeline must align the JDK, compiler, native toolchain, and base images with the exact deployment target. If these components drift out of sync, an application may compile cleanly yet fail to run in production—especially when using JNI/JNA, native Java agents, `.so`/`.dll` libraries, or when building on x64 to run on ARM64.

"Consistent" does not mean every stage must use the exact same image or the exact same binary. It means each artifact is produced with a toolset suited to the target where that artifact will run, boundaries between the build platform and target platform are explicitly declared, and results are tested in the corresponding runtime environment.

## 1. Define targets before choosing tools

Before writing a CI workflow, define the platform matrix the application commits to supporting. Each target should explicitly record at least:

- Operating system and minimum version.
- CPU architecture, such as `amd64`/`x86_64` or `arm64`/`aarch64`.
- C library/ABI on Linux, such as glibc or musl.
- Minimum Java version supported by the application.
- JDK vendor and version used for building, testing, and running.
- Native dependencies and toolchains required for the target.
- Release artifact type: JAR, runtime image, application image, container image, or installer.

For example, a deployment matrix might look like:

| Target | JDK/runtime | Native toolchain | Base image |
|---|---|---|---|
| Linux x64, glibc | Linux x64 JDK/JRE | GCC/Clang targeting x86-64, matching glibc sysroot | Linux image using glibc |
| Linux ARM64, glibc | Linux ARM64 JDK/JRE | GCC/Clang targeting AArch64, matching glibc sysroot | Linux image using glibc |
| Linux ARM64, musl | Linux ARM64 musl JDK/JRE | Toolchain targeting AArch64-musl | Alpine or maintained musl image |
| Windows x64 | Windows x64 JDK/JRE | MSVC x64 and matching Windows SDK | Appropriate Windows base image if containerizing |
| Windows ARM64 | Windows ARM64 JDK/JRE | MSVC ARM64 and matching Windows SDK | Appropriate Windows ARM64 base image |
| macOS ARM64 | macOS ARM64 JDK/JRE | Xcode/Clang and matching macOS SDK | Runtime and installer for macOS ARM64 |

Not every project needs all targets above. Include in the matrix only the platforms the product commits to supporting and has runners/test environments to verify.

## 2. Distinguishing the build platform and target platform

The **build platform** is the machine or container executing the pipeline. The **target platform** is the environment where the final artifact will run. The two platforms may be the same or different.

For example:

- Building on Linux x64, producing a pure Java JAR, and running on Linux ARM64: usually viable because the JAR contains portable bytecode.
- Building JNI on Linux x64 and copying the x64 `.so` to Linux ARM64: invalid unless using a cross-compiler producing AArch64 binaries.
- Building a JAR on Windows and using a Linux ARM64 JDK to run it: usually works if the JAR and dependencies are compatible.
- Building a `jlink` runtime on Windows x64 and copying it to Linux ARM64: invalid because the runtime contains binaries of the build platform.

For pure Java code, you can build a single shared JAR and run tests across multiple targets. For native code, runtime images, or installers, artifacts must be built per target using native runners or cross-build workflows explicitly supported by the tools and vendors.

## 3. Choosing JDKs for building and runtime

Select the JDK based on the Java version the application supports, build tool requirements, vendor support policies, and target architecture. For new projects, prefer a still-maintained LTS release—such as Java 21 or Java 25 depending on framework, plugin, agent, and dependency compatibility. Do not select Java 16 for new production systems solely because this module covers changes introduced in Java 16.

A pipeline may use different JDKs for different roles:

| Role | What to define |
|---|---|
| Build JVM | JDK used to run Maven/Gradle and build plugins |
| Compiler toolchain | JDK providing `javac` to compile source code |
| Test runtime | JDK used to run unit/integration tests |
| Production runtime | JDK/JRE or runtime image actually running the application |
| Native build tools | Compiler, linker, SDK, sysroot, and toolchain per target |

These versions do not have to be identical, but a compatibility policy should be explicitly documented. For example, the build tool can run on JDK 25 while the compiler toolchain uses JDK 21 and `--release 21`; the production runtime must support the class-files and APIs released by the application.

Beyond version, pin the vendor when the application depends on a specific distribution, Java Flight Recorder, crypto providers, fonts, CA certificates, JavaFX, or commercial support policies. Unless there is a compelling reason otherwise, prefer standard JDK distributions with security updates and published platform matrices.

## 4. Locking the Java level with --release

The `--release` option sets the Java language level, class-file version, and set of Java APIs allowed during compilation. It prevents building on a newer JDK and accidentally using APIs absent in the minimum runtime.

Example compiling for Java 21:

```sh
javac --release 21 -d build/classes src/main/java/com/example/Main.java
```

With Maven, declare the release in the compiler plugin configuration or corresponding property:

```xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
</properties>
```

With Gradle Kotlin DSL:

```kotlin
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 21
}
```

`--release` does not choose the CPU architecture, libc, or ABI for native libraries. Nor does it select the JDK vendor. Those factors must be configured separately in the toolchain and target builds.

## 5. Using explicit toolchains in Maven and Gradle

Do not rely solely on the first JDK found on `PATH`. IDEs, shells, Maven wrappers, Gradle daemons, and CI runners may each use different JDKs.

### Maven Toolchains

Maven Toolchains allow a build to choose a JDK matching requirements without relying on the JDK running Maven itself. JDK configurations are declared in `toolchains.xml` on the runner or supplied via CI toolchain management.

Example toolchain configuration on a runner:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<toolchains>
    <toolchain>
        <type>jdk</type>
        <provides>
            <version>21</version>
            <vendor>temurin</vendor>
        </provides>
        <configuration>
            <jdkHome>/opt/jdks/temurin-21</jdkHome>
        </configuration>
    </toolchain>
</toolchains>
```

The build can use the Maven Toolchains Plugin to pick a toolchain, and `maven-compiler-plugin` uses the selected JDK. The `jdkHome` path must point to a JDK matching the runner/target build architecture; do not share local machine path configurations across all runners.

### Gradle Java Toolchains

Gradle can automatically select a JDK by language version:

```kotlin
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 21
}
```

If you need to pin a vendor, declare an appropriate `JvmVendorSpec`. Check the Gradle version and your organization's toolchain provisioning mechanism to ensure runners actually have the right JDK. The build JVM running Gradle remains a separate factor; the Gradle wrapper and the JDK running Gradle must meet the requirements of the Gradle version in use.

## 6. Locking the native toolchain per target

If the project includes C/C++ JNI, native agents, or helper executables, pin the toolchain and SDK per target. Components that usually require management include:

- Compiler and linker: GCC, Clang/LLVM, or MSVC.
- Target triple and architecture: x86-64, AArch64, Windows ARM64...
- Sysroot or SDK: headers, libraries, and minimum API level of the target OS.
- ABI and C library: glibc, musl, MSVC runtime, or macOS SDK.
- Build system: CMake, Ninja, Make, or MSBuild.
- Versions of the compiler, linker, SDK, and native dependencies.

For instance, building JNI for Linux ARM64 musl requires a toolchain producing AArch64 ELF binaries linked against musl and corresponding target libraries. Using default GCC on Ubuntu x64 normally produces an x64 glibc binary; renaming the file or copying it into Alpine ARM64 does not make it AArch64-musl.

For Windows ARM64, use a compiler/linker targeting ARM64 and inspect the PE machine type. For macOS, native artifacts need the right architecture and macOS SDK deployment target. Do not pin only the compiler version; pin the SDK/sysroot as well because they dictate the APIs and ABI the binary requires.

## 7. Keeping build and runtime base images compatible

In a Docker multi-stage build, the build stage can hold the JDK and compiler; the runtime stage holds only the JRE/runtime and required dependencies. However, if the build stage produces native libraries, the runtime stage must provide a compatible ABI and libraries for those binaries.

On Linux, pay attention to glibc and musl. For example, a `.so` built on Ubuntu glibc will not run out of the box on Alpine musl. If a native library is built for glibc, use a matching glibc runtime image. If you want an Alpine runtime, build or obtain compatible musl binaries.

Example Dockerfile using images passed in from the pipeline:

```dockerfile
ARG BUILD_IMAGE
ARG RUNTIME_IMAGE

FROM ${BUILD_IMAGE} AS build
WORKDIR /workspace
COPY . .
RUN ./mvnw -B -DskipTests package

FROM ${RUNTIME_IMAGE} AS runtime
WORKDIR /app
COPY --from=build /workspace/target/app.jar /app/app.jar
USER 10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

The pipeline must pass `BUILD_IMAGE` and `RUNTIME_IMAGE` for the same target. For example, a pair of JDK/JRE images from the same vendor, same Java major version, same architecture, and same base OS family reduces mismatch risks. If building native code, the build image must have the toolchain for the target ABI, and outputs must be inspected before copying.

For pure Java applications, you can build the JAR on one image of a different target and copy it to the runtime image, provided the compiler/toolchain and APIs are properly locked. For native code, use a native runner or appropriate cross-compiler/sysroot and test inside the final runtime image.

## 8. Building a CI matrix by OS, CPU, and libc

The CI matrix should represent the supported targets, not just the operating systems the development team happens to use. A sample matrix:

```yaml
strategy:
  fail-fast: false
  matrix:
    include:
      - target: linux-x64-glibc
        runner: self-hosted-linux-x64
        java-arch: x64
        libc: glibc
      - target: linux-arm64-musl
        runner: self-hosted-linux-arm64
        java-arch: aarch64
        libc: musl
      - target: windows-arm64
        runner: self-hosted-windows-arm64
        java-arch: aarch64
        libc: none
```

Runner names in this example are organization-configured labels, not default runner names from a specific CI provider. For each job, install/select the target-matched JDK and native toolchain, then run tests in the corresponding runtime environment.

For a pure Java JAR, the pipeline can be split into:

1. A single job building the JAR with `--release` locked.
2. Test jobs running the JAR across each supported JDK/OS/CPU.
3. Packaging jobs creating runtime/application images per target if needed.

If native code exists, add separate native build jobs per target or a verified cross-compile setup. Never reuse native binaries from an x64 job in an ARM64 job.

## 9. Docker Buildx and multi-architecture images

Docker Buildx can build and publish multi-architecture manifests:

```sh
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/app:2.4.0 \
  --push .
```

A manifest list lets Docker select the child image matching the architecture when pulling. It does not turn an x64 binary into ARM64. Each child image must still contain a JDK/JRE and native dependencies for its architecture.

If using `FROM --platform=$BUILDPLATFORM` to build on a build host of a different architecture from the target, explicitly declare `TARGETPLATFORM`, target triple, and cross-toolchain. This can work for pure Java compilation or native projects with a complete cross-compile workflow; it does not automatically make the default compiler produce target binaries.

For native libraries, the easiest approach to verify is usually building on a native runner for each architecture or using a locked cross-compiler with sysroot, then running tests on the target runtime. Do not rely on QEMU emulation as the sole proof of performance and all native behavior.

## 10. Building jlink runtimes and jpackage application images in CI

`jlink` and `jpackage` produce artifacts with platform-specific native launchers/runtimes. Therefore, the pipeline should build runtime images and application images on a runner matching the target, or use an explicitly supported cross-build workflow.

A Linux target job might execute:

```sh
java -version
java -XshowSettings:properties -version 2>&1 \
  | grep -E 'java.home|os.name|os.arch'

jlink \
  --module-path "$JAVA_HOME/jmods" \
  --add-modules java.base,java.logging \
  --output runtime

jpackage \
  --type app-image \
  --name ExampleApp \
  --input target \
  --main-jar app.jar \
  --runtime-image runtime
```

The example picks only two modules for illustration; a real application needs its full module list, including service providers or dynamically loaded modules. The resulting package must be tested using the launcher and runtime inside the image itself.

When building for Windows ARM64, macOS ARM64, or Linux musl, use the target-matched JDK/toolchain. Do not take a runtime image created on a Linux x64 glibc runner and copy it into an Alpine ARM64 image.

## 11. Locking versions and making builds reproducible

For stable pipeline outcomes, lock more than just the Java version:

| Component | How to manage |
|---|---|
| JDK vendor/version | Lock major, patch release, and architecture; track CPU/security updates |
| Build tool | Use Maven Wrapper or Gradle Wrapper; lock wrapper distribution/checksum |
| Java API target | Declare `--release` or `options.release` |
| Native compiler | Lock compiler/linker versions and target triple |
| SDK/sysroot | Lock Windows SDK, macOS SDK, or Linux target sysroot/libc |
| Container base | Use specific tags and verified digests |
| Dependencies | Use dependency locks/checksums and trusted repositories |
| Artifacts | Record target OS/CPU/libc, JDK vendor/version, and checksums |

Do not use the `latest` tag for reproducible production builds. Pinning digests ensures builds use the exact tested image, though it does not replace an update process: periodically update digests when security patches arrive and re-run tests.

CI caches should also be keyed by operating system, architecture, JDK, and native toolchain. Do not share native output directories between `linux/amd64` and `linux/arm64`, or between glibc and musl. Pure Java dependency caches can be shared with care, while build output caches need target-specific keys.

## 12. Verifying the environment inside the pipeline

Each job should print runtime and compiler details before building:

```sh
java -version
java -XshowSettings:properties -version 2>&1 \
  | grep -E 'java.version|java.vendor|java.home|os.name|os.arch'

cc --version
ld --version
uname -m
```

The `ld --version` command depends on the toolchain; musl environments may lack GNU `ld` or produce different output. CI should check using tools available in the image and avoid assuming every Linux target has identical commands. On Windows, log `cl`/MSVC version, Windows SDK, and `dumpbin /headers` output for native artifacts. On macOS, log `clang --version`, `xcodebuild -version`, and the deployment target.

After building, verify:

- The JAR has a class-file version and APIs compatible with the minimum runtime.
- Native binaries have the right architecture and ABI/libc.
- The runtime image reports the expected `os.arch` and starts cleanly.
- The application image/installer contains the right runtime and launcher for the target.
- Integration tests run inside the final image, not just in the build stage.
- Artifacts have checksums, metadata, and provenance tied to the producing job/commit.

## 13. Common mismatches in CI

| Mismatch | Consequence | Prevention |
|---|---|---|
| Building with a new JDK without setting `--release` | Uses APIs/class-files newer than the production runtime | Lock `--release` and verify against the minimum runtime |
| `JAVA_HOME` differs from the JDK selected by `PATH` | Build/tests use an unexpected JDK | Print `java`, `javac`, `java.home` paths and configure toolchains |
| Native compiler produces binaries for the build host | Binary has wrong CPU or target ABI | Use a native runner or target-matched cross-compiler/sysroot |
| Building a glibc `.so` and copying it to Alpine musl | Loader, symbol, or `UnsatisfiedLinkError` failures | Build/fetch musl binaries or use a compatible glibc runtime |
| Using an x64 JDK on Windows ARM64 while packaging ARM64 DLLs | Cannot load DLL into an x64 process | Match DLL architecture to the JVM process architecture |
| Using a `jlink` runtime from a runner of another target | Runtime image fails to run on the target | Build the runtime using a JDK matching OS/CPU/ABI |
| Sharing output caches across multiple targets | Mixed object files or native binaries | Include OS/arch/libc/toolchain in the cache key |
| Testing only in the build image | Missing libraries in the runtime image go unnoticed | Test inside the exact final image |
| Pinning tags without updating digests | Retains bases/JDKs with known vulnerabilities | Track patches, update digests, and re-run the pipeline |

## 14. Sample workflow for a multi-platform pipeline

A practical workflow can be organized into these steps:

1. **Read target matrix:** define supported OS, CPU, libc/ABI, and minimum JDK.
2. **Provision build environment:** select the build JVM, compiler toolchain, and native SDK matching the target.
3. **Compile Java:** use Maven/Gradle Wrapper, explicit toolchains, and locked `--release`.
4. **Build native dependencies:** use a native runner or verified cross-toolchain with sysroot.
5. **Package:** create a shared JAR when appropriate; build separate runtime images/application images per target.
6. **Test:** run unit tests, integration tests, and smoke tests inside the final runtime image.
7. **Audit:** verify binary architecture, libc/ABI, dependencies, checksums, and image vulnerabilities.
8. **Publish:** attach target metadata, JDK vendor/version, digests, and provenance.
9. **Maintain:** monitor patches for the JDK, compiler, SDK, and base image; update with testing.

Not every job needs to run on the same type of runner. What matters is that generated artifacts have declared targets, compatible tools, and tests confirming behavior in the final environment.

## 15. Takeaways

- Lock target OS/CPU/libc before choosing JDKs and toolchains.
- Distinguish the JDK running build tools, compiler toolchain, test runtime, and production runtime.
- Use `--release` to lock APIs/class-files; it does not choose native architecture.
- Lock the compiler, linker, SDK, sysroot, and ABI when native code is present.
- Pure Java JARs can usually be shared; native binaries, `jlink` runtimes, and `jpackage` images must match the target.
- Keep build and runtime images compatible in JDK, architecture, and libc when building native code.
- Docker multi-arch creates multiple child images per target; it does not convert binaries across architectures.
- Pin versions/digests for reproducibility while maintaining a security update schedule.
- Test in the final runtime image and store artifact metadata/checksums.

CI becomes reliable when each artifact is produced with a JDK, native toolchain, and base image explicitly aligned with the right target. When these choices are declared and verified automatically, "builds on CI but fails to run" errors caused by architecture or ABI mismatches drop significantly across modern Java platforms.
