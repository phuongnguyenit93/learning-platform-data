# Alpine Linux Port from Java 16 and Differences Between musl and glibc

Java 16 brought Alpine Linux support into OpenJDK through JEP 386. The key technical point of this change is that HotSpot can run on systems using `musl libc`, Alpine's default C library, alongside the familiar Linux builds using `glibc`.

This is a change to the JDK's deployment platform, not new Java syntax. Pure Java code still runs on a compatible JVM, but the JVM and native libraries must match the operating system, CPU architecture, and C library of the runtime environment. This difference remains very important when packaging Java applications into modern containers.

## 1. What did JEP 386 change?

Before this change, many OpenJDK builds for Linux were built to use `glibc`. Alpine Linux uses `musl libc`, so a JDK binary that depends on `glibc` cannot run out of the box as it does on Ubuntu or Debian. Previous Alpine images often had to add a compatibility layer or use a separate JDK build suited for musl.

JEP 386 integrated the Alpine Linux port into OpenJDK 16, aiming to support HotSpot on Alpine and Linux environments using musl. The initial port focused on the x64 and AArch64 architectures. As a result, JDK vendors can publish binaries and container images built for musl.

Practical implications:

- A JVM built for musl can run directly on Alpine without assuming that glibc is present in the environment.
- Java containers can use Alpine as a base image when all native components are compatible.
- Java applications still need to check bundled native libraries, JNI/JNA, and system tools.

JEP 386 does not turn a glibc JDK into a musl JDK. You must select the right JDK build for the C library of the target image.

## 2. What are musl libc and glibc?

`libc` is the C library that provides foundational services commonly used by native programs, such as memory allocation, string processing, threading, files, time, and communication with the operating system.

- **glibc** is the GNU C Library, commonly used on many Linux distributions such as Debian, Ubuntu, and Red Hat Enterprise Linux.
- **musl libc** is another implementation of the C library interface, chosen by Alpine Linux as its default library. musl has a lightweight design and aims for compliance with relevant standards.

Both provide C library functions, but that does not mean binaries linked against one library are completely binary-compatible with the other.

| Criterion | glibc | musl libc |
|---|---|---|
| Common environments | Debian, Ubuntu, RHEL, and many other Linux distros | Alpine Linux and some other Linux systems |
| Design goals | GNU C library with a broad ecosystem and compatibility | Lightweight, simple, and standards-oriented C library |
| Native binaries | Usually linked against glibc's loader, symbols, and ABI | Linked against musl's loader and ABI |
| Third-party native libraries | Many vendors publish glibc binaries | Require musl binaries or verified compatible builds |
| Deployment choice | Suitable when native dependencies primarily target glibc | Suitable when Alpine is needed and the entire native stack supports musl |

The difference lies in userspace and the C library ABI, not in the Java language or in Alpine using a different kind of Linux kernel.

## 3. Why does the JVM need a musl-compatible build?

The JVM is not just Java bytecode. HotSpot is a native program compiled into a binary for a specific operating system and CPU architecture. At startup, the JVM needs the dynamic loader and the system libraries that its binary links against.

A JDK built for glibc may require glibc's loader or symbols. Alpine provides musl by default, so merely copying a glibc JDK directory into an Alpine image does not guarantee the JVM can start. You may encounter errors about a missing loader, missing shared libraries, or unsupported symbols.

Therefore, when choosing a JDK for a container, at least the following factors must match:

1. Operating system and base image version.
2. CPU architecture, for example `amd64` or `arm64`.
3. The C library required by the JDK build, for example glibc or musl.
4. JDK version and vendor support policy.

Compatibility layers such as `gcompat` should not be treated as a guaranteed solution for every glibc application. They may help some programs work, but they do not replace selecting native binaries with the right ABI and testing actual dependencies.

## 4. Impact on Java applications and native libraries

Java bytecode in `.class` files or JARs is not compiled directly for glibc or musl. If an application uses only pure Java APIs and a compatible JDK, the same JAR can usually run on both types of images.

Risk arises when the JVM or application loads native code. Components that typically need checking include:

- JNI libraries written by the project or provided by third-party libraries.
- JNA libraries and packages with bundled native binaries.
- Native transports, compression libraries, image processing, embedded databases, or cryptography libraries.
- Java agents, profilers, APM agents, and monitoring tools with native components.
- Helper executables invoked with `ProcessBuilder`.

For example, a JAR might run fine on Alpine until it calls `System.loadLibrary("imagecodec")`. If `libimagecodec.so` was built for glibc, a musl JVM may fail to load that library. You need to find a musl binary published by the vendor or rebuild it from source using the appropriate toolchain.

### JNI and native libraries

JNI defines how Java calls native code, but it does not make native binaries platform-independent. The `.so` library must still match the operating system, architecture, ABI, and dependent libraries.

When building JNI for Alpine:

- Build in the corresponding musl environment or use a cross-compile toolchain explicitly configured for the musl target.
- Inspect all dependencies of the `.so`, not just the main library file.
- Package the required runtime packages into the final image.
- Test using the actual production image and target CPU architecture.

Building a native library on Ubuntu and copying it to Alpine in the final step does not automatically convert that binary from glibc to musl. A multi-stage Docker build does not change the ABI of an already compiled file either.

## 5. Choosing Alpine or a glibc-based image?

Alpine usually has a small base image, which is useful when image size is an important goal. However, a small base image size does not automatically make an application start faster, be more secure, or produce a smaller total final image. If many compatibility packages and debugging tools need to be added, the size advantage may diminish.

| Scenario | Recommended choice |
|---|---|
| Application mainly uses pure Java APIs, and the JDK has a supported musl build | Can choose Alpine after runtime testing |
| All JNI/JNA and native agents have compatible musl builds | Alpine is a viable option |
| A critical native library only publishes glibc binaries | Choose a glibc image or replace the library with one supporting musl |
| Broad compatibility with common native software is needed | Prefer glibc images such as Ubuntu or UBI |
| Operations team needs familiar diagnostic tools and vendor support | Choose a base image within the vendor's support matrix |

Current Gradle image documentation also describes Alpine as the smallest variant that uses musl, meaning some native libraries require extra handling; Ubuntu is chosen as the default base for broader compatibility. This is a practical criterion when weighing operational cost alongside image size.

## 6. Example of using a musl JDK in Docker

The example below uses current Eclipse Temurin Alpine tags to illustrate build and runtime both based on Alpine 3.24. Specific tags should be rechecked in the vendor's image list when updating versions.

```dockerfile
# Build the application using a JDK built for Alpine/musl.
FROM eclipse-temurin:25-jdk-alpine-3.24 AS build
WORKDIR /workspace
COPY . .
RUN ./mvnw -B -DskipTests package

# Run the application using a runtime JRE also built for Alpine/musl.
FROM eclipse-temurin:25-jre-alpine-3.24 AS runtime
WORKDIR /app
COPY --from=build /workspace/target/app.jar /app/app.jar
USER 10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

In this example:

- The build stage and runtime stage use the same Alpine image family and the same Alpine version.
- Both the JDK and JRE are builds targeting musl.
- The JAR artifact is copied from the build stage to the runtime stage.
- If the project produces JNI or native executables, those artifacts must be built for musl and the runtime architecture.

If using `jlink` to create a custom runtime, create the runtime using a JDK for the exact target platform and place that runtime into a compatible image. `jlink` only selects modules and creates a runtime image; it does not convert a glibc runtime into musl or vice versa.

There is no need to keep a JDK in a production image if the application only needs a runtime. Using a JRE image or custom runtime avoids carrying along unnecessary compilers and development tools.

## 7. Checking libc and libraries inside a container

When diagnosing the environment, you can inspect the operating system, architecture, libc, and JDK directly inside the container:

```sh
cat /etc/os-release
uname -m
ldd --version
apk info musl
java -version
```

On Alpine, `ldd --version` usually displays musl information. `apk info musl` confirms that the musl package is installed. These commands help identify the environment, though they are not sufficient to conclude that every native library of the application is compatible.

If you need to inspect an executable or shared library, you can use `file` and `readelf` from the appropriate tooling package in a debug environment:

```sh
file /app/native/libimagecodec.so
readelf -d /app/native/libimagecodec.so | grep NEEDED
```

`readelf -d` displays the dynamic libraries required by the file. For an executable, `readelf -l` can show the dynamic loader declared in the ELF interpreter. Do not rely solely on the `.so` filename; check the actual architecture and dependencies.

## 8. Testing before deploying to production

Testing on a development machine using glibc is not enough to confirm an application will run on Alpine. You need to run integration tests in the exact image, architecture, and runtime used in production.

Testing checklist:

- The JVM starts and reports the expected JDK version.
- All JNI/JNA, agents, and native libraries load successfully.
- Executables invoked via `ProcessBuilder` run on Alpine.
- DNS, networking, TLS, CA certificates, and timezones work properly in the deployment environment.
- Features using locales, fonts, image processing, or compression are tested if used by the application.
- Health checks, logs, metrics, profiling, and shutdown operations work properly.
- Images are built for each target architecture, especially when deploying to both `amd64` and `arm64`.

It is not necessary to test every libc difference if the application does not use the related features, but you must test actual execution paths that call native code or system utilities.

## 9. Notes on JDK versions and current support

JEP 386 was introduced in Java 16, but Java 16 is a non-LTS feature release and has passed its regular support period. Do not choose JDK 16 for new production deployments simply because this lesson discusses the Alpine port.

Use an LTS JDK version still supported by the vendor and select the appropriate Alpine/musl variant of that version. For example, the Eclipse Temurin Docker Official Images list currently publishes Alpine tags for JDK 21 and JDK 25, along with corresponding JRE tags. Not every vendor or every JDK version provides every combination of OS and architecture; verify the support matrix before pinning tags or digests.

When updating images, update both the JDK security patches and the Alpine base. Pin specific versions or digests for reproducible builds, while maintaining a regular patch upgrade process.

## 10. Takeaways

- JEP 386 brought the Alpine/musl port into OpenJDK starting in Java 16; this is a JVM platform change, not a Java syntax change.
- Alpine uses musl libc, while many common Linux images use glibc.
- Java bytecode can generally be shared, but the JVM and native libraries must match libc, architecture, and ABI.
- Do not copy a glibc JDK or `.so` into Alpine and assume it will run.
- Alpine can reduce image size, but native compatibility and operational costs must be evaluated.
- Use a currently supported LTS JDK, choose the right musl build, and test in the production image.

## References

- [JEP 386: Alpine Linux Port](https://openjdk.org/jeps/386) — goals and scope of the Alpine port in OpenJDK.
- [Eclipse Temurin Official Images](https://github.com/docker-library/docs/blob/master/eclipse-temurin/README.md) — Alpine JDK/JRE tags, musl notes, and creating runtimes with `jlink`.
- [Gradle Docker Images](https://docs.gradle.org/current/userguide/docker.html) — comparing Alpine and Ubuntu base images and notes on native libraries.
- [AdoptOpenJDK 16 Available](https://blog.adoptopenjdk.net/2021/03/adoptopenjdk-16-available/) — context of JEP 386 when Java 16 was released.
