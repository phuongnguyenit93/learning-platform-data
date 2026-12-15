# Checking java -version, os.arch, and Runtime Architecture in Packages

When deploying a Java application, the `java -version` command only reports the version and vendor of the Java command currently being invoked. It does not always tell you the CPU architecture, the JDK path actually used by a service, or the runtime bundled inside the application. To verify the runtime environment, you need to inspect `java.home`, `os.arch`, the active JVM process, and the runtime binaries in the deployment package.

This is especially important when a machine has multiple JDKs, runs an application via a service manager, uses Windows ARM64 with x64 emulation, or bundles a runtime using `jlink`/`jpackage`. The principles and tools below still work on modern JDKs; Java 16 is a feature release that has passed its regular support window, so do not use it as a new production runtime just because this lesson belongs to the Java 16 module.

## 1. Why running java -version alone is not enough?

A machine can have multiple JDK installations simultaneously, such as JDK 21 x64 and JDK 25 ARM64. The `java` command in a terminal depends on `PATH`, aliases, or shell configuration. Applications running as a Windows Service, systemd service, container, or `jpackage`-generated launcher may use a completely different Java path.

In addition, the basic output of `java -version` typically shows:

- Java version and build number.
- JDK vendor.
- Runtime/VM name.

That information does not guarantee displaying the CPU architecture. Therefore, when investigating native library errors or verifying an ARM64 deployment, you need to read the system properties of the JVM itself.

Useful properties:

| Property | Meaning |
|---|---|
| `java.version` | Java runtime version |
| `java.runtime.version` | Full runtime version, usually including build/update information |
| `java.vendor` | JDK vendor |
| `java.home` | Runtime directory used by the current JVM |
| `java.vm.name` | VM implementation name |
| `os.name` | Operating system detected by the JVM |
| `os.arch` | Architecture reported by the JVM process, e.g., `amd64` or `aarch64` |
| `sun.arch.data.model` | Diagnostic property commonly present on HotSpot, typically `32` or `64`; should not be used as a portable application API |

`os.arch` reflects the runtime/process architecture reported by the JVM. On an ARM64 machine running an x64 JDK under emulation, the JVM may report `amd64`; this matters more than the physical CPU architecture when determining which type of DLL or `.so` the process can load.

## 2. Checking which JDK the terminal selects

First, identify which `java` command the shell resolves. Do not assume `JAVA_HOME` is always the path used by the `java` command; `PATH` order, shims, and tool configurations can cause the two values to differ.

### Windows PowerShell

```powershell
$env:JAVA_HOME
Get-Command java -All | Format-Table CommandType, Source
where.exe java
```

`Get-Command` shows which command PowerShell resolves; `where.exe` lists all `java.exe` files found on `PATH`. If multiple results appear, the first one is usually the one invoked when typing `java`.

You can save the selected executable path and run it with an absolute path:

```powershell
$java = (Get-Command java -CommandType Application | Select-Object -First 1).Source
& $java -version
& $java -XshowSettings:properties -version 2>&1 |
    Select-String 'java.home|java.version|java.vendor|java.vm.name|os.name|os.arch|sun.arch.data.model'
```

### Linux

```sh
printf 'JAVA_HOME=%s\n' "$JAVA_HOME"
command -v java
type -a java
readlink -f "$(command -v java)"
java -version
java -XshowSettings:properties -version 2>&1 \
  | grep -E 'java.home|java.version|java.vendor|java.vm.name|os.name|os.arch|sun.arch.data.model'
```

`readlink -f` helps follow symlinks on systems that support this option. Some Unix systems lack `readlink -f`; in that case, inspect symlinks using OS tools or use the configured JDK path.

### macOS

```sh
/usr/libexec/java_home -V
command -v java
java -version
java -XshowSettings:properties -version 2>&1 \
  | grep -E 'java.home|java.version|java.vendor|java.vm.name|os.name|os.arch'
```

`/usr/libexec/java_home -V` lists the JDKs recognized by macOS. The `java` command in the shell can still point to a different runtime due to `PATH` or user configuration.

## 3. Reading os.arch from within the application

Shell commands only inspect the runtime invoked in that shell. To know which architecture the application is running under, record system properties directly inside the application process.

```java
public class RuntimeInfo {
    public static void main(String[] args) {
        print("java.version");
        print("java.runtime.version");
        print("java.vendor");
        print("java.home");
        print("java.vm.name");
        print("os.name");
        print("os.version");
        print("os.arch");

        // Property commonly present on HotSpot, for diagnostics only.
        print("sun.arch.data.model");

        System.out.println("Runtime.version=" + Runtime.version());
    }

    private static void print(String name) {
        System.out.println(name + "=" + System.getProperty(name));
    }
}
```

Example abbreviated output when running an ARM64 JDK:

```text
java.version=25.0.1
java.vendor=Example JDK Vendor
java.home=C:\\Program Files\\Java\\jdk-25
java.vm.name=OpenJDK 64-Bit Server VM
os.name=Windows 11
os.arch=aarch64
sun.arch.data.model=64
Runtime.version=25.0.1+...
```

The values above are illustrative only; vendor name, path, patch number, and `os.arch` string depend on the JDK distribution. Common aliases include `amd64`/`x86_64` for x64 and `aarch64`/`arm64` for ARM64. If the application needs to select native artifacts, normalize verified aliases and reject unrecognized values instead of defaulting unknown architectures to x64.

Do not use `sun.arch.data.model` for business logic or as a cross-vendor compatibility API, as it is a HotSpot-specific implementation property. `os.arch` should also be treated as runtime identification data, not sole proof that all native dependencies are compatible.

## 4. Verifying the architecture of a JVM running as a service

A service may be launched by a Windows Service, systemd, a scheduler, a container entrypoint, or a custom launcher. An interactive terminal may use a different JDK from the service.

If the JDK includes the `jcmd` tool, you can list local JVMs:

```sh
jcmd -l
```

After identifying the application's PID, read the system properties of that exact process:

```sh
jcmd 12345 VM.system_properties
```

On Windows, you can filter for the needed properties:

```powershell
jcmd 12345 VM.system_properties |
    Select-String 'java.home|java.version|java.vendor|java.vm.name|os.name|os.arch'
```

On Linux/macOS:

```sh
jcmd 12345 VM.system_properties \
  | grep -E 'java.home|java.version|java.vendor|java.vm.name|os.name|os.arch'
```

`jcmd` needs permission to attach to the target JVM; user privileges, attach settings, and container environments may restrict this operation. If the runtime image has stripped diagnostic tools or attach is disabled, use diagnostics running inside the application, startup logs, or a protected health/diagnostic endpoint.

When investigating a service, also check the command line and launcher configuration to see the actual executable path. For example, a systemd unit may invoke `/opt/app/runtime/bin/java` directly; a Windows Service wrapper may store the Java path in its own configuration. `JAVA_HOME` from a login account does not necessarily apply to the service.

## 5. Checking the architecture of JVM files and executables

System properties show the architecture reported by the Java process. When you need to verify packaged binaries, inspect the executable and JVM library files directly.

### Windows: PE/COFF

Use `dumpbin` from Visual Studio Build Tools:

```powershell
dumpbin /headers 'C:\app\runtime\bin\java.exe' |
    Select-String 'machine'

dumpbin /headers 'C:\app\runtime\bin\server\jvm.dll' |
    Select-String 'machine'
```

Common machine types:

| PE machine | Architecture |
|---|---|
| `8664` | AMD64/x64 |
| `AA64` | ARM64 |
| `14C` | x86 32-bit |

Check both `java.exe` and `jvm.dll`; the runtime must be consistent. An ARM64 executable cannot load an x64 JVM DLL into the same process.

### Linux: ELF

```sh
file /opt/jdk/bin/java
file /opt/jdk/lib/server/libjvm.so
readelf -h /opt/jdk/bin/java
readelf -h /opt/jdk/lib/server/libjvm.so
```

The `Machine` field in the ELF header indicates the architecture, such as `Advanced Micro Devices X86-64` or `AArch64`. On Alpine, also check the loader and libc required by the binary; having the right architecture does not mean a glibc binary will run on musl.

### macOS: Mach-O

```sh
file /Library/Java/JavaVirtualMachines/jdk-25.jdk/Contents/Home/bin/java
lipo -info /Library/Java/JavaVirtualMachines/jdk-25.jdk/Contents/Home/bin/java
```

`lipo -info` shows whether the Mach-O file is a single architecture or a universal binary containing multiple architectures. When checking native libraries, do the same for `.dylib` files loaded by the application.

## 6. Checking a runtime packaged with jlink

`jlink` creates a custom runtime image from JDK modules. The runtime image has a `bin` directory containing the Java launcher and required module/runtime directories. To determine which architecture the runtime image belongs to, run the Java executable inside that image itself.

Example of creating a runtime image on the current build platform:

```sh
jlink \
  --module-path "$JAVA_HOME/jmods" \
  --add-modules java.base,java.logging \
  --strip-debug \
  --no-header-files \
  --no-man-pages \
  --output runtime
```

Verify on Windows:

```powershell
.\runtime\bin\java.exe -version
.\runtime\bin\java.exe -XshowSettings:properties -version 2>&1 |
    Select-String 'java.home|os.arch|java.version|java.vendor'
```

Verify on Linux/macOS:

```sh
./runtime/bin/java -version
./runtime/bin/java -XshowSettings:properties -version 2>&1 \
  | grep -E 'java.home|os.arch|java.version|java.vendor'
```

The runtime image is built from the JDK and modules of the build platform. `jlink` does not convert an x64 runtime into ARM64 and is not a tool for cross-compiling a runtime for another OS/CPU. Create the runtime on the appropriate target or use a vendor-supported JDK/module set matching the target platform.

## 7. Checking the embedded runtime in a jpackage bundle

When building an application with `jpackage`, an `app-image` package can contain its own runtime. After packaging, do not just run `java -version` from a terminal, because that command may point to a JDK installed on the machine rather than the runtime embedded in the application.

Example of creating an app image:

```sh
jpackage \
  --type app-image \
  --name OrdersApp \
  --input target \
  --main-jar orders-app.jar
```

If `--runtime-image` is omitted, `jpackage` creates a runtime image using the JDK running the packaging tool. If `--runtime-image` is passed, the package uses the provided runtime image. Therefore, you must verify the exact runtime included in the final bundle.

Common paths in an app image:

| Platform | Typical Java runtime path |
|---|---|
| Windows | `OrdersApp\runtime\bin\java.exe` |
| Linux | `OrdersApp/lib/runtime/bin/java` |
| macOS | `OrdersApp.app/Contents/runtime/Contents/Home/bin/java` |

Exact paths may vary by package type, JDK version, and how the app image was created. Inspect the generated directory structure and locate the executable inside the embedded runtime.

Verify on Windows:

```powershell
.\OrdersApp\runtime\bin\java.exe -version
.\OrdersApp\runtime\bin\java.exe -XshowSettings:properties -version 2>&1 |
    Select-String 'java.home|os.arch|java.version|java.vendor'
```

Verify on Linux:

```sh
./OrdersApp/lib/runtime/bin/java -version
./OrdersApp/lib/runtime/bin/java -XshowSettings:properties -version 2>&1 \
  | grep -E 'java.home|os.arch|java.version|java.vendor'
```

Verify on macOS:

```sh
./OrdersApp.app/Contents/runtime/Contents/Home/bin/java -version
./OrdersApp.app/Contents/runtime/Contents/Home/bin/java \
  -XshowSettings:properties -version 2>&1 \
  | grep -E 'java.home|os.arch|java.version|java.vendor'
```

If an application contains only a launcher without its own runtime, the launcher may use a configured runtime or one found on the system. In that case, inspect the launcher configuration file, command line, and actual JVM via `jcmd` or diagnostic logs.

## 8. Windows ARM64: distinguishing host CPU from JVM process architecture

A Windows ARM64 machine can run either a native ARM64 JDK or an x64 JDK via emulation. Thus, these two pieces of information are not necessarily the same:

- The CPU architecture of the physical machine.
- The architecture of the running `java.exe` process.

Check the host CPU in PowerShell:

```powershell
Get-CimInstance Win32_Processor |
    Select-Object Name, Architecture
```

The `Architecture` value is typically `12` for ARM64 and `9` for x64. Next, check `os.arch` from the JVM itself. If the machine is ARM64 but the JVM reports `amd64`, the application is very likely running on an x64 JDK under emulation.

Rule for selecting native libraries based on process architecture:

| Physical machine | JVM process | Native DLL to load |
|---|---|---|
| Windows ARM64 | ARM64 | ARM64 |
| Windows ARM64 | x64 via emulation | x64 |
| Windows x64 | x64 | x64 |

Do not choose a DLL based solely on the physical CPU. Windows loads DLLs into the process; the DLL architecture must be compatible with that process architecture.

## 9. Including runtime info in logs and health diagnostics

For long-running services, log runtime info at application startup to avoid guessing from the deployment host. Only log necessary properties; do not expose environment variables, command lines, or sensitive paths in public logs.

```java
public final class RuntimeDiagnostics {
    private RuntimeDiagnostics() {
    }

    public static void logStartupInfo() {
        System.getLogger(RuntimeDiagnostics.class.getName()).log(
                System.Logger.Level.INFO,
                "Java runtime: version={0}, vendor={1}, vm={2}, os={3}, arch={4}",
                System.getProperty("java.runtime.version"),
                System.getProperty("java.vendor"),
                System.getProperty("java.vm.name"),
                System.getProperty("os.name"),
                System.getProperty("os.arch"));
    }
}
```

Call `RuntimeDiagnostics.logStartupInfo()` during startup. If you have a diagnostics endpoint, expose this information only to authorized operators; there is no need to expose detailed runtime endpoints to the public Internet.

For applications bundling their own runtime, startup logs provide useful evidence confirming that the launcher started the right embedded runtime. You may also log `java.home` if the runtime path does not contain sensitive details in your environment.

## 10. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| `java -version` shows the version, so the architecture is known | You must check `os.arch` or binary metadata; basic output does not necessarily state architecture. |
| `JAVA_HOME` definitively shows which JDK the app uses | Shells, services, IDEs, and launchers may use different paths. Check the actual JVM process. |
| The host CPU is ARM64, so Java definitely runs on ARM64 | An x64 JDK can run via emulation; the JVM process's `os.arch` reveals the running runtime architecture. |
| The JAR runs on ARM64, so the embedded runtime is also ARM64 | JAR bytecode can be portable while the bundled JDK/JRE is still an x64 binary. |
| `jlink` converts a runtime to the desired architecture | `jlink` builds a runtime from the target JDK/modules; it does not cross-compile to another architecture. |
| Running `java -version` on the machine verifies the app image | You must run the `java` executable inside the embedded runtime or inspect the JVM started by the launcher. |
| `sun.arch.data.model` is a standard API for selecting libraries | It is an implementation property; use `os.arch` and verify binaries/dependencies per your application's contract. |

## 11. Pre-release verification process

1. Record JDK vendor, version, `java.home`, `os.name`, and `os.arch` from the application.
2. Check which `java` command the shell, service, or container entrypoint actually invokes.
3. If using `jlink`, run `runtime/bin/java` inside the created runtime image.
4. If using `jpackage`, run the `java` inside the app image's embedded runtime or verify the JVM process via `jcmd`.
5. Inspect executables and JVM libraries with `dumpbin`, `readelf`, or `file` when binary architecture confirmation is needed.
6. Cross-check JNI/JNA and native dependencies against the process architecture, ABI, and libc.
7. Run smoke tests and integration tests using the exact package to be released, on each target OS/CPU.
8. Record the runtime tag/digest or checksum along with verification results in the release record.

If information from the shell, service logs, and embedded runtime disagrees, treat it as a sign of multiple JDKs or differing launcher configurations. Identify the actual executable before modifying `PATH`, `JAVA_HOME`, or JDK installations on the host.

## 12. Takeaways

- `java -version` is useful for identifying version and vendor, but is usually insufficient to confirm architecture.
- `os.arch` from the JVM process itself reports the running runtime architecture; `java.home` reports the runtime location.
- Shells, services, and launchers can use different JDKs on the same machine.
- Use `jcmd <pid> VM.system_properties` to inspect a running JVM when attach is allowed.
- Inspect binaries using `dumpbin` on Windows, `file`/`readelf` on Linux, and `file`/`lipo` on macOS.
- With `jlink` and `jpackage`, verify the runtime inside the final bundle, not just the JDK on the build machine.
- On Windows ARM64, distinguish physical CPU from process architecture when running an x64 JDK under emulation.
- Verify native dependencies against the process architecture, ABI, and actual deployment environment.

By checking version, `java.home`, `os.arch`, and the packaged runtime together, the operations team can determine accurately which JDK and architecture an application is running on. This provides a verifiable basis for diagnosing native library errors and releasing multi-platform Java packages.
