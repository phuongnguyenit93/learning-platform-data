# Checking Native Dependencies Before Migrating an Application to Alpine

Before migrating a Java application from a Linux image using `glibc` to Alpine using `musl libc`, you need to inventory and verify all native components used by the application. `.class` files and JARs containing Java bytecode can usually run in both environments, but JNI/JNA libraries, Java agents with native code, and helper executables must be compatible with the operating system, CPU architecture, ABI, and C library of the target image.

The audit does not stop at directly declared dependencies. Native libraries can be pulled in via transitive dependencies, packaged inside JARs, extracted at runtime, or loaded only when a specific feature is invoked. Therefore, you should combine dependency analysis, ELF inspection, and test runs inside the exact Alpine/musl image planned for deployment.

## 1. Distinguishing pure Java dependencies from native dependencies

A pure Java dependency contains only bytecode and Java resources. If the bytecode version is compatible with the running JDK, that dependency generally does not depend on glibc or musl.

Native dependencies may contain or use:

- Shared object libraries on Linux, usually with the `.so` extension.
- JNI libraries loaded via `System.load` or `System.loadLibrary`.
- Libraries loaded or extracted by JNA from a JAR into a temporary directory.
- Native transports, codecs, compression, database engines, or cryptography libraries.
- Java agents, profilers, and APM agents with native components.
- External executables invoked with `ProcessBuilder` or shell scripts.

A Java library can look like a pure dependency yet load a native binary at runtime. For example, an embedded database driver or compression library may bundle `.so` files per operating system and architecture and select one file at startup or when a specific function is called.

Some common libraries that may require checking for native artifacts depending on version and configuration include SQLite JDBC, RocksDB JNI, Snappy, Zstandard, Netty native transport, and Tomcat Native. This list is only a review guide; it does not mean every version of those libraries is incompatible with musl. You must verify the classifiers, binaries, and platform matrix for the exact version in use.

## 2. Listing direct and transitive dependencies

First, generate the dependency tree of the runtime classpath. A native library can be brought in by a framework or another library without being directly declared in application source code.

### Maven

```sh
./mvnw dependency:tree -Dscope=runtime
```

To focus on a suspected dependency:

```sh
./mvnw dependency:tree -Dscope=runtime -Dincludes=org.rocksdb:rocksdbjni
```

### Gradle

```sh
./gradlew dependencies --configuration runtimeClasspath
```

Inspect the resolution path of a specific dependency:

```sh
./gradlew dependencyInsight \
  --dependency rocksdbjni \
  --configuration runtimeClasspath
```

Cross-reference the dependency tree with the release documentation of each library. Record the version, classifier, supported architectures, libc type, and how the library selects its native binary at runtime.

| Information to record | Questions to answer |
|---|---|
| Dependency and version | Which component pulls the library in? |
| Native artifacts | Are there `.so` files, executables, or native agents? |
| OS and CPU | Are binaries provided for Linux `amd64` and/or `arm64`? |
| libc/ABI | Is the binary built for glibc, musl, or both variants? |
| Loading mechanism | Loaded directly from a path, extracted to temp, or downloaded at runtime? |
| Support | Does the vendor publish and test Alpine/musl for that version? |

The dependency tree helps locate where a library comes from, but it does not prove that native binaries are compatible. You must inspect both artifact contents and runtime behavior.

## 3. Finding native binaries inside JARs

You can list the contents of a JAR using `jar tf`:

```sh
jar tf library.jar | grep -E '\.so([.][0-9]+)*$|\.dll$|\.dylib$'
```

If a library packages native binaries by classifier or platform directory, path names may show `linux-x86_64`, `linux-aarch64`, `linux-musl`, or similar variants. Do not rely solely on directory names to conclude ABI; extract and inspect the actual files.

For applications packaged as fat JARs or Spring Boot executable JARs, other JARs may sit inside a directory such as `BOOT-INF/lib`. `jar tf app.jar` only lists the names of nested JARs without inspecting their contents. You must extract the nested JARs and repeat the check.

For example, on Linux you can create a separate inspection directory:

```sh
mkdir -p /tmp/native-audit
cd /tmp/native-audit
jar xf /app/app.jar
find . -type f \
  \( -name '*.so' -o -name '*.so.*' -o -name '*.dll' -o -name '*.dylib' \) \
  -print
```

If the application uses Spring Boot, inspect the JARs inside `BOOT-INF/lib` as well. Also check whether dependencies unpack binaries from resources or download them from the network on first run; such files might not appear in the initial application JAR.

`jdeps` is useful for analyzing Java and module dependencies, for example:

```sh
jdeps --multi-release 25 --print-module-deps app.jar
```

However, `jdeps` is not an ELF ABI scanner and cannot confirm that a `.so` is built for musl. Do not use `jdeps` output as proof that an application has no native dependencies.

## 4. Inspecting ELF, architecture, and shared libraries

Linux native binaries typically use the ELF format. After extracting a `.so` file or executable, check its format, architecture, and dynamic dependencies.

```sh
file /tmp/native-audit/path/libcodec.so
readelf -h /tmp/native-audit/path/libcodec.so
readelf -d /tmp/native-audit/path/libcodec.so | grep NEEDED
```

Details to watch for:

- `file` and `readelf -h` report the ELF class, endianness, and machine architecture, such as x86-64 or AArch64.
- `readelf -d` lists the shared libraries the binary declares as dependencies via `NEEDED` entries.
- For dynamically linked executables, `readelf -l` can display the ELF interpreter requested by the binary.

Example of checking the interpreter:

```sh
readelf -l /usr/bin/some-helper | grep interpreter
```

The loader path and list of required symbols can indicate whether a binary was built for a glibc or musl environment. Two `.so` files with the same name can still differ in architecture, ABI, or dependencies.

In an Alpine image, you can install inspection tools into a separate debug image or temporarily during the audit phase:

```sh
apk add --no-cache file binutils
```

It is not necessary to keep these tools in the production image. When inspecting with `ldd`, only use it on trusted binaries in a controlled environment; for files from unknown origins, prefer static ELF analysis with `readelf`.

## 5. Checking native libraries loaded at runtime

Scanning JARs does not catch every case. A native library can be:

- Loaded from resources and extracted into a temporary directory.
- Selected based on `os.name`, `os.arch`, or system properties.
- Loaded via JNA or JNI when a feature is first called.
- Loaded by a Java agent before `main` starts.
- Invoked via an external executable through `ProcessBuilder`.

Search source code and configurations for common loading points:

```java
System.load("/opt/native/libcodec.so");
System.loadLibrary("codec");
```

Review JVM options such as `-agentpath`, `-agentlib`, `-javaagent`, the `java.library.path` property, JNA configuration, and directories containing native artifacts. With JNA, check its library version, search mechanism, and native extraction directory.

If the container uses a non-root user or a read-only filesystem, check the temporary directory as well. A library may be ABI-compatible yet still fail to load if extracted native files cannot be written or lack appropriate execute permissions. You can configure `java.io.tmpdir` to a writable and appropriately mounted location.

## 6. Checking libraries per architecture

A multi-architecture image does not guarantee that every native dependency inside the application is multi-architecture. A JAR might contain x86-64 binaries without AArch64 binaries, or vice versa.

Verify each target separately:

| Target | Must verify |
|---|---|
| `linux/amd64` | musl JVM and every `.so`/executable has compatible x86-64 binaries |
| `linux/arm64` | musl JVM and every `.so`/executable has compatible AArch64 binaries |
| Other architectures | Whether the JDK vendor and native dependencies publish and maintain corresponding binaries |

Do not build a native library on an x86 machine and copy it into an arm64 image. If building native code from source, use the exact toolchain and target ABI. Testing on a machine of the same architecture is best; if emulation is used, final testing should still be performed on actual hardware or runners of the target architecture.

## 7. Running tests in the target Alpine/musl image

After static analysis, run the application using the exact musl JDK/JRE image to be deployed. Do not use a glibc image in the final test step, as it can mask compatibility errors.

Example basic runtime check:

```sh
docker run --rm \
  --entrypoint sh \
  eclipse-temurin:25-jre-alpine-3.24 \
  -c 'java -version && ldd --version && apk info musl'
```

Then run the application in the built image:

```sh
docker run --rm \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=64m \
  -p 8080:8080 \
  my-service:alpine-test
```

The example above assumes the application does not need to write data to the root filesystem and native libraries can be loaded from a location that does not require executing files from `/tmp`. If a library extracts `.so` files into `/tmp` and loads them via the dynamic loader, mounting with `noexec` can cause loading to fail; test actual behavior and grant the minimum appropriate permissions for the temporary directory.

Checking only whether the JVM starts is not enough. Some native dependencies are only loaded when the application executes the corresponding feature. Run smoke tests and integration tests covering all critical functional paths, for example:

- Opening database connections and executing queries.
- Reading/writing data via embedded databases if used.
- Compressing and decompressing data with native codecs.
- Establishing native network transports.
- Processing images, fonts, audio, or documents if using native libraries.
- Running monitoring agents, profilers, or security tools.
- Invoking helper executables and checking exit codes and stdout/stderr.

## 8. Common error symptoms and how to investigate

| Symptom | Possible causes | Investigation steps |
|---|---|---|
| `UnsatisfiedLinkError` | `.so` not found, wrong architecture, missing dependency, or incompatible ABI | Identify the load path, check ELF, `NEEDED`, and loader |
| `Error loading shared library` | Loader or shared library missing from image | Check libc, dynamic loader, and runtime packages |
| `wrong ELF class` or mismatched machine | 32/64-bit binary or CPU architecture mismatch | Use `file` and `readelf -h` |
| `Error relocating` or symbol not found | Symbol/ABI missing in current libc or dependency | Check if binary was built for musl or glibc and check dependency versions |
| `Permission denied` loading native | File or directory lacks proper permissions; mount may be `noexec` | Check owner, mode, mount options, and `java.io.tmpdir` |
| App starts but a specific API fails | Native code is only loaded when that feature runs | Create integration tests for that exact feature and call path |

Do not handle errors by blindly adding packages or compatibility layers to the image before identifying what the binary is missing. Identify the specific dependency, check vendor musl support, and pick a build with the right ABI.

## 9. Process for migrating an application to Alpine

A practical workflow for real-world projects:

1. Finalize a musl JDK and Alpine version still maintained by the vendor.
2. Export the runtime classpath dependency tree for Maven or Gradle.
3. List JNI/JNA, agents, native transports, codecs, and external executables.
4. Scan JARs/fat JARs and extract nested native artifacts for inspection.
5. Check ELF class, architecture, loader, and shared-library dependencies.
6. Confirm the vendor provides musl binaries for the exact version and architecture.
7. Build a test image and run with user and filesystem policies close to production.
8. Run integration tests on both `amd64` and `arm64` if both architectures are deployed.
9. Monitor startup logs, native loading errors, performance, and resource usage.
10. Move to production only after all required native dependencies are verified and an update plan is in place.

If an essential dependency only provides glibc binaries and has no maintained musl build, consider replacing the library or choosing a JDK image using glibc. Keeping Alpine at all costs is not an engineering goal; the goal is a supported runtime that operates reliably.

## 10. Takeaways

- Java bytecode is generally libc-independent, while the JVM and native binaries are not.
- Review transitive dependencies, not just direct dependencies.
- Inspect JAR contents as well as nested JARs inside fat JARs.
- `jdeps` analyzes Java dependencies; it does not verify ELF ABI.
- Use `file` and `readelf` to inspect architecture, loader, and shared-library dependencies.
- Native libraries may only load when a feature executes; integration tests in a real musl image are required.
- Separately verify `amd64` and `arm64`, temp directories, file permissions, and Java agents.
- If the required native stack only supports glibc, select a maintained glibc image.

Migrating a Java application to Alpine is a change to the runtime and native dependencies. When the dependency tree, ELF metadata, and actual execution paths are all verified, the development team can make an evidence-based decision about musl compatibility prior to deployment.
