# Portability Limits of Application Images and Runtime Images

In the Java ecosystem, a JAR containing bytecode can usually run across multiple operating systems and architectures if the target JDK is compatible. However, a runtime image created with `jlink` and an application image created with `jpackage` are typically tied to a specific platform because they contain a launcher, JVM, and native libraries for that OS/CPU.

Therefore, you must distinguish between application artifacts that can be shared and runtimes or application packages that must be created per target. This article uses the term **runtime image** for the output of `jlink` and **application image** for the `app-image` package type of `jpackage`. Application image here does not mean a Docker/OCI image.

## 1. Distinguishing JARs, runtime images, and application images

The three artifact types address different needs:

| Artifact | What does it contain? | Typical portability |
|---|---|---|
| Application JAR | `.class` bytecode, metadata, and application resources | Usually shared across OS/CPU if class-file version, APIs, and dependencies are compatible |
| Runtime image (`jlink`) | JVM, selected Java modules, launcher, and runtime native libraries | Tied to the OS/CPU and ABI of the JDK used to build the image |
| Application image (`jpackage --type app-image`) | Application launcher, application files, runtime image, and platform-specific directory layout | Tied to OS/CPU; may also depend on OS version and native dependencies |

For example, a pure Java `orders-service.jar` can run on Windows x64 and Linux ARM64. However, a runtime image created from a Windows x64 JDK cannot be copied to Linux ARM64 to run. An application image created from a Windows x64 runtime also does not become a Linux package just by renaming directories.

## 2. JARs can be shared, with conditions

Java bytecode does not contain x64 or ARM64 machine instructions. The JVM reads bytecode and interprets or JIT-compiles it into machine code matching the running architecture. Consequently, the same JAR can be used on multiple platforms when:

- The target JDK supports the application's class-file version.
- The Java APIs used by the application exist in the target JDK.
- Java dependencies are compatible with that Java version.
- Native dependencies, if any, have variants matching the OS/CPU/ABI.
- External configuration, resources, and paths do not assume a specific operating system.

For example, an application can be compiled for Java 21 to maintain compatibility across compatible JDKs:

```sh
javac --release 21 -d out src/com/example/Main.java
jar --create --file app.jar --main-class com.example.Main -C out .
```

`--release 21` controls the language level, class-file version, and allowed set of APIs. It does not create separate JARs for x64 or ARM64.

JAR portability does not guarantee that the application itself is portable. If a library loads `libcodec.so`, `codec.dll`, or helper executables, those files must be verified per target. An application can also depend on shells, file paths, environment variables, timezones, fonts, or OS certificate stores.

## 3. Which platform is a jlink runtime image tied to?

`jlink` links the required Java modules together with runtime components into a runtime image smaller than a full JDK. This image typically includes a `bin` directory, JVM libraries, modules, and native components needed to run on the target platform.

Example of creating a runtime image:

```sh
jlink \
  --module-path "$JAVA_HOME/jmods" \
  --add-modules java.base,java.logging \
  --strip-debug \
  --no-header-files \
  --no-man-pages \
  --output runtime
```

The example selects only `java.base` and `java.logging` to illustrate syntax. For a real application, determine the full set of module dependencies. You can use `jdeps` to assist with static dependency analysis:

```sh
jdeps --multi-release 21 --print-module-deps app.jar
```

`jdeps` cannot reliably detect modules loaded dynamically via reflection, service loading, plugins, or class names configured at runtime. Add needed modules based on application architecture and test real functionality. Depending on needs, you can use `--bind-services` to link matching service providers.

A runtime image created by `jlink` contains binaries from the input JDK. Therefore:

- A Windows x64 runtime image is for Windows x64.
- A Windows ARM64 runtime image is for Windows ARM64 processes.
- A Linux x64 runtime image must match the ABI/libc of the Linux target.
- A Linux ARM64 musl runtime image is for the corresponding ARM64/musl environment.
- A macOS ARM64 runtime image is for macOS ARM64.

`jlink` is not a cross-compiler to convert an x64 runtime into ARM64 or a glibc runtime into musl. Build the runtime using a JDK/modules matching the target platform. If multiple targets are needed, maintain separate runtime images.

## 4. What does a jpackage application image contain?

`jpackage --type app-image` creates an application directory with a launcher and resource layout specific to the operating system. Typically, an application image has its own runtime created from the JDK used to run `jpackage`, or uses a runtime image supplied via `--runtime-image`.

Example of creating an application image from a previously created runtime image:

```sh
jpackage \
  --type app-image \
  --name OrdersApp \
  --input target \
  --main-jar orders-app.jar \
  --runtime-image runtime
```

In this example:

- `--type app-image` requests creating a directory-based application image.
- `--input target` points to the directory containing application inputs, such as JARs and dependencies to package.
- `--main-jar` specifies the main launch JAR.
- `--runtime-image` places the prepared runtime image into the application image.

If `--runtime-image` is omitted, `jpackage` builds a runtime image using `jlink` from the currently running JDK, with required modules determined by the packaging configuration. Therefore, the architecture and platform of the JDK running `jpackage` affect the generated runtime.

An application image is a directory that can run on the matching target; it is not necessarily an installer. `jpackage` can also create OS-specific installer formats such as MSI/EXE, PKG/DMG, DEB, or RPM depending on the platform and supporting tools.

## 5. How do application images and runtime images differ in portability limits?

A runtime image mainly packages the Java execution environment. An application image adds a launcher and application contents, and typically contains a runtime, so it inherits that runtime's platform limits.

| Criterion | Runtime image (`jlink`) | Application image (`jpackage`) |
|---|---|---|
| Goal | Provide a trimmed-down Java runtime | Provide an application with a launcher and runtime to execute |
| Main components | JVM, Java modules, native runtime files | Launcher, application files, runtime, and OS-specific layout |
| OS/CPU dependent | Yes | Yes |
| Contains application? | Not necessarily; may contain runtime only | Contains application input and launcher |
| Shareable across Windows/Linux/macOS? | No | No |
| Shareable across multiple apps on same target? | Possible, if update policy and modules fit | Usually tied to a specific application |
| Built per target? | Yes | Yes |

An application image is not an abstraction layer that makes a runtime portable. It is a more complete application package, so it introduces additional dependent elements such as the native launcher, configuration files, scripts, and the application's native dependencies.

## 6. Factors that reduce package portability

Even when the runtime and JAR match the architecture, an application image can still fail to run in another environment because of:

- **OS ABI and system libraries:** Linux glibc and Alpine musl may not be binary-compatible; Windows/macOS also have their own runtime requirements.
- **CPU architecture:** x64 and ARM64 require a JVM and native libraries matching the process.
- **OS version:** binaries may depend on APIs or system libraries available only on newer OS versions.
- **Native dependencies:** JNI/JNA, Java agents, codecs, drivers, or helper executables must match the target.
- **Configuration and filesystem:** paths, separators, file permissions, temp directories, case sensitivity, and installation locations differ.
- **System resources:** certificate stores, timezone databases, locales, fonts, and DNS configurations may differ.
- **Security and code signing:** Windows code signing, macOS signing/notarization, execute permissions, and endpoint policies can affect installation and execution.

Therefore, "same OS and CPU" is not necessarily enough. You need to define the minimum OS version, ABI, native libraries, and operational requirements of the package.

## 7. Example multi-platform artifact matrix

An application released for Windows x64, Windows ARM64, Linux x64 glibc, Linux ARM64 musl, and macOS ARM64 can organize artifacts as follows:

| Artifact | Shareable? | Notes |
|---|---|---|
| `orders-app.jar` | Usually yes | Only when bytecode/APIs and dependencies are compatible |
| `runtime-windows-x64` | No | Windows x64 JVM and launcher |
| `runtime-windows-arm64` | No | Windows ARM64 JVM and launcher |
| `runtime-linux-x64-glibc` | No | x64 ELF binaries tied to glibc target |
| `runtime-linux-arm64-musl` | No | ARM64 ELF binaries tied to musl target |
| `runtime-macos-arm64` | No | ARM64 Mach-O runtime |
| JNI/JNA native files | No, unless valid universal/multi-arch binaries | Must match OS/CPU/ABI |
| Application image | No | Contains launcher/runtime and target-specific structure |

A pipeline can build the JAR once, then generate separate runtime images and application images for each target. If the application has native dependencies, the pipeline must fetch or build separate native artifacts per OS/CPU/libc.

Example output naming:

```text
orders-app-2.4.0.jar
orders-app-2.4.0-windows-x64-app-image.zip
orders-app-2.4.0-windows-arm64-app-image.zip
orders-app-2.4.0-linux-x64-glibc-app-image.tar.gz
orders-app-2.4.0-linux-arm64-musl-app-image.tar.gz
orders-app-2.4.0-macos-arm64-app-image.zip
```

Filenames are just a convention to identify the target. In release metadata, also record the JDK vendor/version, minimum OS, architecture, libc/ABI, native dependencies, and checksums.

## 8. Building runtime and application images per target

General build workflow for each target:

1. Build the application JAR using an agreed Java level, such as `--release 21`.
2. Determine the Java modules needed in the runtime image.
3. Run `jlink` using a JDK matching the target OS/CPU/libc.
4. Verify the runtime image by running `runtime/bin/java -version` and reading `os.arch`.
5. Use `jpackage --type app-image --runtime-image runtime` to package the application image.
6. Verify the directory structure, launcher, runtime, and native dependencies in the final package.
7. Run smoke tests and integration tests on the actual target.
8. Store checksums/digests, JDK info, and test results alongside the artifact.

`jlink` and `jpackage` are platform-specific packaging tools. Do not assume you can run once on Windows x64 and produce a Windows ARM64, Linux ARM64, or macOS ARM64 runtime simply by changing an architecture flag. Use a build runner or environment matching the target, or use a cross-build workflow explicitly supported by the JDK vendor and packaging tools.

Example pipeline on a Linux ARM64 runner:

```sh
java -version
java -XshowSettings:properties -version 2>&1 | grep -E 'os.name|os.arch|java.home'

jlink \
  --module-path "$JAVA_HOME/jmods" \
  --add-modules java.base,java.logging \
  --output runtime

jpackage \
  --type app-image \
  --name OrdersApp \
  --input target \
  --main-jar orders-app.jar \
  --runtime-image runtime
```

This is an example on a Linux ARM64 target; the module list must be tailored to the application. If the target is Alpine, the JDK and runtime must be compatible musl builds. If the target is glibc Linux, use a glibc-compatible JDK and establish the minimum supported glibc level.

## 9. Updating the runtime and application

Bundling the runtime with the application image reduces dependency on a pre-installed JDK on the user's machine. However, the development team becomes responsible for updating the runtime in every release.

When a JDK security patch is released:

- Select the new patch release from the current vendor.
- Rebuild the runtime image using the new JDK and tested module list.
- Rebuild the application image/installer for each target.
- Run regression tests and check native dependencies.
- Publish the new artifacts along with checksums or signatures.
- Provide an update/rollback workflow for users who have installed the application.

Do not copy an old runtime into new application packages indefinitely. A bundled custom runtime still needs CPU/security updates just like a centrally installed JDK.

If multiple applications share a single runtime image, manage compatibility and the lifecycle of that runtime. A shared runtime can save storage space, but updating it can affect multiple applications at once; this choice needs to be tested and governed as a platform component.

## 10. An application image is not a Docker/OCI image

Two "image" terms are easily confused:

- **`jpackage` application image:** an application directory containing a launcher, runtime, and application files for desktop/server platforms.
- **Docker/OCI image:** filesystem layers and metadata used to create containers, typically containing a JRE/JDK, application JAR, configuration, and entrypoint.

A Docker image is also constrained by CPU architecture and the OS/container runtime environment. A Docker manifest list can point to multiple images for `linux/amd64` and `linux/arm64`, yet each child image still contains the runtime and native dependencies for its respective architecture.

A `jpackage`-generated application image can be placed inside a Docker image if the packaging and launcher fit, though the two formats do not replace each other. For containerized services, it is usually better to choose an appropriate JDK/JRE base image and copy the JAR or runtime image into the container; for desktop apps, a `jpackage` app image/installer may be more suitable.

## 11. Testing portability of the final package

Do not test only with the JAR if the product releases an application image. Verify the exact artifact users will install or run.

Checklist:

- [ ] JAR has a class-file version and APIs compatible with the target runtime.
- [ ] Runtime image is created from a JDK matching OS, CPU, and libc/ABI.
- [ ] `runtime/bin/java -version` and `os.arch` confirm the right runtime.
- [ ] Application image contains the expected launcher, runtime, and application files.
- [ ] JNI/JNA, agents, native libraries, and helper executables match the process architecture.
- [ ] File permissions, temp directories, paths, certificates, and system resources are tested.
- [ ] Run smoke tests, integration tests, and install/upgrade/uninstall flows on the target.
- [ ] Verify JDK patching and the application image re-release process.
- [ ] Record minimum OS, architecture, libc/ABI, vendor/version, and checksums.

If an application image runs on the build machine but fails on the target machine, inspect the JVM architecture, native dependencies, minimum OS, and environment configuration before concluding the JAR is at fault.

## 12. Takeaways

- Pure Java JARs are generally portable across platforms with a compatible JDK.
- A runtime image created by `jlink` contains the JVM and native runtime files, tying it to OS/CPU/ABI.
- An application image created by `jpackage` contains the launcher, application, and usually its own runtime; it inherits the runtime's platform limits.
- `jlink` does not convert an x64 runtime to ARM64 or glibc to musl.
- To release for multiple targets, build separate runtime and application images per target.
- Native dependencies, minimum OS, libc, configuration, and system permissions all affect portability.
- Runtimes bundled with the application still require security updates.
- A `jpackage` application image is different from a Docker/OCI image.

Treat the JAR as a shareable application artifact when dependencies allow, and treat runtime images and application images as deployment artifacts that require explicitly defined targets. This separation keeps build pipelines, testing, and runtime updates repeatable across modern Java platforms.
