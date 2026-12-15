# Distinguishing JVM Architecture, Application Bytecode, and Native Libraries

When deploying Java across multiple operating systems or CPU architectures, you must distinguish three components: the JVM architecture, the bytecode inside the application, and the native code the application loads. A JAR containing pure Java bytecode can usually be used across multiple platforms, but the JVM itself is a native program built for a specific OS and CPU. JNI/JNA, Java agents with native code, and `.so`, `.dll`, or `.dylib` libraries must be compatible with the architecture of the JVM process and the operating system's ABI.

Understanding these three layers helps determine which components can be shared and which must be built or downloaded separately per target. This principle still applies on modern JDKs, from Java 16 through newer LTS releases.

## 1. Three layers to distinguish

| Component | Contents | Dependent on CPU/OS? | Typical distribution method |
|---|---|---|---|
| Application bytecode | `.class` files, JAR, WAR containing JVM code and resources | Bytecode itself is not tied to a specific CPU; still depends on class-file version and JDK APIs | Usually shared across platforms with a compatible JDK |
| JVM | HotSpot or another JVM implementation, including interpreter, JIT, and runtime | Yes. Each OS/CPU combination needs a suitable build | Separate JDK/JRE for Windows x64, Windows ARM64, Linux x64, Linux ARM64, macOS ARM64... |
| Native library | JNI/JNA, native agents, shared libraries, or helper executables | Yes. Needs the right binary format, architecture, ABI, and system dependencies | Separate binaries per OS/CPU/libc or artifacts containing multiple native variants |

For example, the same `orders-service.jar` file can run on both Windows x64 and Linux ARM64 if both environments have a compatible JDK and the application does not rely on incompatible native binaries. However, you cannot take a Windows x64 `java.exe` or Linux x64 `libjvm.so` and use it directly on Linux ARM64.

## 2. How is Java bytecode architecture-independent?

The `javac` compiler translates Java source code into bytecode in `.class` files. Bytecode is the instruction set of the Java Virtual Machine, not a CPU instruction set such as x86-64 or AArch64. The JVM reads and executes bytecode using an interpreter, or compiles frequently executed code into machine code via the JIT.

Therefore, a pure Java JAR typically does not need to be rebuilt simply because it moves from Windows x64 to Linux ARM64. The condition is that the target JDK understands the application's class-file version and provides the APIs the application uses.

For example, an application can be compiled targeting a defined Java API level:

```sh
javac --release 21 -d out src/com/example/Main.java
jar --create --file app.jar --main-class com.example.Main -C out .
```

`--release 21` determines the language level, bytecode version, and set of Java APIs permitted for use according to release 21. This option does not produce x64 or ARM64 bytecode. The same `app.jar` can run on compatible JDK 21 installations across many operating systems and architectures.

If the application runs on a JDK too old for its class-file version, the JVM may throw `UnsupportedClassVersionError`. If bytecode is compatible but the application calls an API missing from the target JDK, errors may surface at compile time, link time, or runtime depending on how the API is used.

### Multi-release JARs are not a mechanism for selecting CPU architecture

A multi-release JAR can contain multiple versions of classes for different Java levels, placed under `META-INF/versions/`. The JVM selects the class matching the running Java version. This mechanism addresses JDK version differences; it does not automatically select x64 or ARM64 binaries.

If a library needs both different Java variants and CPU-specific native libraries, the two mechanisms must be handled separately: multi-release JAR for Java classes, while a native loader or dependency packaging selects the right binary per platform.

## 3. The JVM is a platform-specific native program

The JVM is compiled into machine code for a specific operating system and architecture. For example:

- Windows x64 uses Windows x64 executables and DLLs.
- Windows ARM64 uses ARM64 executables and DLLs.
- Linux x86-64 uses ELF x86-64 binaries.
- Linux AArch64 uses ELF AArch64 binaries.
- macOS Apple Silicon uses ARM64 binaries or suitable universal binaries.

When the JVM runs, the interpreter reads bytecode and the JIT compiles hot code into machine code for the process architecture. Consequently, the same JAR can be JIT-compiled into x64 code on one machine and ARM64 code on another without modifying the original bytecode.

This also means the JDK/JRE is a platform-specific artifact. A runtime image created for Linux ARM64 cannot simply be copied to Windows x64 or macOS ARM64. When using `jlink`, build the runtime from a JDK and modules belonging to the exact target platform. When packaging installers with `jpackage`, follow the platform and architecture requirements of the package format being created.

## 4. Native libraries must match the JVM process architecture

A native library is machine code loaded into the same process as the JVM. Therefore, its architecture must be compatible with the JVM process architecture, not just the physical CPU of the machine.

For example, on Windows ARM64:

- If running a native ARM64 JDK, JNI DLLs must be ARM64.
- If running an x64 JDK via Windows x64 emulation, JNI DLLs must be x64.

Windows cannot load an ARM64 DLL into an x64 process or a standard x64 DLL into an ARM64 process. The same principle applies to Linux `.so` and macOS `.dylib` files.

Beyond CPU, native libraries must also match:

- Binary format and OS ABI: PE/COFF on Windows, ELF on Linux, Mach-O on macOS.
- The C library on Linux, such as glibc or musl.
- Shared libraries or runtimes the binary depends on.
- OS API versions and minimum deployment level required by the binary.
- Permissions, search locations, and process security policies.

An AArch64 `.so` with the right architecture can still fail to load on Alpine if it was built for glibc and depends on glibc's loader/symbols. Similarly, an ARM64 DLL can still fail if dependent DLLs are missing or if it requires Windows APIs unavailable on the running OS version.

## 5. JNI, JNA, and native libraries packaged inside JARs

JNI allows Java code to call native functions in libraries loaded via `System.load` or `System.loadLibrary`:

```java
public final class ImageCodec {
    static {
        System.loadLibrary("imagecodec");
    }

    private ImageCodec() {
    }

    public static native byte[] resize(byte[] image, int width, int height);
}
```

The `imagecodec` file must be built for the JVM's exact OS/CPU/ABI. On Linux, the file is typically `libimagecodec.so`; Windows uses `imagecodec.dll`; macOS uses `libimagecodec.dylib`.

JNA provides a way to invoke native functions from Java without writing JNI wrappers for each function, yet the native library JNA loads must still match the platform. Using JNA does not turn an x64 binary into ARM64 or a glibc binary into musl.

Some libraries bundle multiple native binaries inside a JAR and choose one at runtime based on OS/architecture. Others publish separate artifacts via classifiers or separate modules. Read the documentation for your exact version to know which dependencies to declare and how the library selects binaries.

Example of organizing artifacts by target (classifier names are illustrative only; use the exact coordinates published by the vendor):

| Target | Native artifact to select |
|---|---|
| Windows x64 | `windows-x86_64` |
| Windows ARM64 | `windows-aarch64` |
| Linux x64 glibc | `linux-x86_64` |
| Linux ARM64 musl | `linux-aarch64-musl` |
| macOS ARM64 | `osx-aarch64` |

Not all libraries use these exact classifier names. Check artifact contents, checksums, architecture, and ABI of the actual binary.

## 6. Example of checking the platform of the running JVM

You can read system properties to record the operating system, the architecture seen by the JVM, and the JDK location:

```java
public class RuntimePlatformInfo {
    public static void main(String[] args) {
        System.out.println("OS name: " + System.getProperty("os.name"));
        System.out.println("OS version: " + System.getProperty("os.version"));
        System.out.println("OS architecture: " + System.getProperty("os.arch"));
        System.out.println("Java version: " + System.getProperty("java.version"));
        System.out.println("Java home: " + System.getProperty("java.home"));
        System.out.println("VM name: " + System.getProperty("java.vm.name"));
    }
}
```

`os.arch` reflects the architecture reported by the runtime. Common values include `amd64` or `x86_64` for x64 and `aarch64` for ARM64, though names may vary across vendors and platforms. When writing logic to select native artifacts, normalize verified aliases and handle unrecognized cases instead of assuming a single string.

To check which JDK is invoked from the shell:

```sh
java -version
java -XshowSettings:properties -version
```

Inspect `java.home`, `os.name`, `os.arch`, and `java.version`. On machines with multiple JDKs, also inspect `JAVA_HOME`, `PATH`, service configurations, IDEs, and Maven/Gradle processes because each process may use a different JDK.

Do not rely solely on the host's CPU architecture. An x64 process running via emulation on an ARM64 machine still requires x64 native binaries. What must match is the actual JVM process architecture.

## 7. Distinguishing native JVM, Java bytecode, and Native Image

Three concepts are often confused:

| Concept | Execution model | Deployment requirements |
|---|---|---|
| Java bytecode on JVM | JVM interprets or JIT-compiles bytecode at runtime | Requires a JDK/JRE matching OS/CPU; pure Java JARs are usually shared |
| Native ARM64 JVM | The JVM itself is built for ARM64 | Requires an ARM64 JDK and ARM64 native dependencies |
| GraalVM Native Image | Ahead-of-time compiles the application and required runtime parts into a native executable | Builds separate executables per OS/CPU; requires checking dynamic features and native dependencies |

When people say "running native Java on ARM64" in the context of JVM ports, they usually mean an ARM64 JVM. This does not mean the application has been converted into a Native Image executable.

Native Image is a different packaging and execution model. The produced executable is not a portable bytecode JAR; it must be built for the target OS/architecture and manage native dependencies per platform. Choosing Native Image also requires addressing reflection, resources, dynamic proxies, serialization, JNI, and features requiring build-time configuration.

## 8. ProcessBuilder and helper executables

A Java application can invoke external programs via `ProcessBuilder`. That executable runs as a separate process, rather than being loaded into the same JVM process like a JNI library.

```java
import java.io.IOException;

public class ExternalCommandDemo {
    public static void main(String[] args) throws IOException, InterruptedException {
        Process process = new ProcessBuilder("git", "--version")
                .redirectErrorStream(true)
                .start();

        int exitCode = process.waitFor();
        System.out.println("git exit code: " + exitCode);
    }
}
```

The helper executable must be executable by the target operating system. It may be a binary for a different architecture if the OS supports emulation for that process type, though this cannot be assumed on all platforms. Beyond architecture, check the path, execute permissions, dependent DLLs/shared libraries, and stdout/stderr handling.

Key distinction: a JNI DLL or `.so` must be compatible with the JVM process architecture; an executable launched by `ProcessBuilder` is a separate process and follows the OS's ability to run binaries.

## 9. Multi-platform build and deployment matrix

For an application with native dependencies, define targets early in the build/release pipeline:

| Deployment target | Application bytecode | JVM/runtime | Native dependency |
|---|---|---|---|
| Windows x64 | Shared JAR if JDK/APIs match | Windows x64 JDK/JRE | x64 DLL |
| Windows ARM64 | Shared JAR if JDK/APIs match | Windows ARM64 JDK/JRE | ARM64 DLL if running native ARM64 JVM |
| Linux x64 glibc | Shared JAR if JDK/APIs match | Linux x64 glibc JDK/JRE | x64 `.so` built for appropriate ABI |
| Linux ARM64 musl | Shared JAR if JDK/APIs match | Linux ARM64 musl JDK/JRE | ARM64 musl `.so` |
| macOS ARM64 | Shared JAR if JDK/APIs match | macOS ARM64 JDK/JRE | ARM64 `.dylib` |

If an application has no native dependencies and only publishes a JAR, the pipeline can build the artifact once and test it across multiple targets. If native code exists, the JAR may still be shared, while native artifacts must be built, downloaded, or packaged per target.

A multi-platform CI pipeline should:

1. Build bytecode with an appropriate `--release` and create the application JAR.
2. Identify target OS, CPU, libc/ABI, and JDK vendor/version.
3. Fetch target-matched native dependencies or build from source using the appropriate toolchain.
4. Create runtime images with a platform-matched JDK if using `jlink`.
5. Package installers with tools and environments matching the target if using `jpackage`.
6. Run unit/integration tests on runners or VMs matching the target architecture and OS.
7. Store artifacts with clear target names and checksums/digests for release and rollback.

Example artifact naming:

```text
orders-service-2.4.0.jar
orders-service-2.4.0-windows-x64.zip
orders-service-2.4.0-windows-arm64.zip
orders-service-2.4.0-linux-x64-glibc.tar.gz
orders-service-2.4.0-linux-arm64-musl.tar.gz
```

If platform packages only differ in runtime and native libraries, you can keep a shared JAR version and package platform-specific components externally. Specific organization depends on the application's installation and update requirements.

## 10. Common errors when mixing incompatible architectures

| Symptom | Common cause | Investigation steps |
|---|---|---|
| `UnsupportedClassVersionError` | JDK running the application is too old for the class-file version | Check `java -version`, build JDK, and `--release` |
| `UnsatisfiedLinkError` | Native library not found, wrong architecture, wrong ABI, or missing dependency | Check load path, architecture, and dependencies of `.so`/DLL |
| Windows reports `Bad Image` or fails to load DLL | Wrong DLL architecture, missing dependency, or invalid binary | Check PE machine type and list of dependent DLLs |
| Linux reports `wrong ELF class` or `Exec format error` | Binary has wrong word size/CPU or executable architecture mismatch | Use `file`, `readelf -h`, and verify target |
| `Error loading shared library` or symbol not found | Wrong libc/ABI or missing shared library | Check loader, `NEEDED`, glibc/musl, and dependency versions |
| Only one feature fails | Native library is only loaded when that feature runs | Create integration tests covering that feature path and check runtime loading |

Not every error when running on ARM64 is caused by bytecode. If an application starts up but fails when loading a `.dll` or `.so`, check native dependencies before recompiling Java code.

## 11. Pre-release checklist

- [ ] Verify JDK vendor, version, OS, and architecture of the actual running process.
- [ ] Verify class-file version and Java APIs required by the application.
- [ ] Inventory JNI/JNA, native Java agents, and transitive native libraries.
- [ ] Inspect binary format, CPU architecture, ABI/libc, and shared-library dependencies.
- [ ] Confirm helper executables are compatible with the target OS.
- [ ] Build target-specific runtime images and installers if the app bundles a JVM.
- [ ] Run integration tests on each supported OS/CPU/libc target.
- [ ] Record targets clearly in artifact names, release metadata, and operational docs.

## 12. Takeaways

- Java bytecode is not tied to x64 or ARM64; it depends on class-file version and JDK APIs.
- The JVM is a native program requiring an OS- and CPU-matched JDK/JRE.
- JIT generates machine code for the architecture of the running JVM.
- JNI/JNA libraries loaded into the JVM must match the process architecture and OS ABI.
- Executables invoked via `ProcessBuilder` are separate processes and follow the OS's binary execution rules.
- Pure Java JARs can usually be shared; runtime images, installers, and native artifacts may require separate packages.
- Native Image is a different compilation/packaging model from running bytecode on the JVM.

Separating bytecode, the JVM, and native dependencies makes multi-platform Java deployment much more predictable. Share JARs when possible, produce target-specific runtime and native artifacts, and verify by testing directly in the deployment environment.
