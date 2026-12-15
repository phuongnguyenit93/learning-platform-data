# Windows AArch64 Port and What Running Native Java on ARM64 Means

Java 16 brought the Windows/AArch64 port into OpenJDK through JEP 388. This change allows HotSpot to run directly on Windows for ARM64 processors, instead of only being able to run an x64 JDK through an emulation layer. The ARM64 platform continues to be supported in modern JDK lines, though when deploying you must select the right JDK build and the right architecture for bundled native libraries.

In this context, "native Java on ARM64" means the JVM process itself is compiled for the ARM64 architecture. It does not mean the Java application has been compiled into a native executable using GraalVM Native Image. Java bytecode remains architecture-independent; it is the JVM and the native code loaded by the application that must match the process architecture.

## 1. What did JEP 388 add?

Before the Windows/AArch64 port, Windows on ARM64 machines could run some x86 applications through emulation, but OpenJDK had no official HotSpot port for Windows ARM64 in the mainline. JEP 388 integrated Windows/AArch64 support into OpenJDK 16.

This port includes the foundational implementation needed for the JVM to operate on Windows ARM64, including HotSpot, the JIT code generator for AArch64, and OS interaction components. This is runtime/JVM-level work and does not require changes to an application's Java source code just because it moves from an x64 CPU to ARM64.

Points to remember:

- JEP 388 was integrated into OpenJDK 16.
- Windows/AArch64 support was subsequently backported to the OpenJDK 11 line as well; thus it is not a capability limited to Java 16.
- This port is for 64-bit Windows on ARM64, not 32-bit Windows ARM.
- JDK distributions may differ in supported Windows versions, architectures, packaging tools, and support timelines.

JEP 388 is a JDK platform change. For new applications, use an LTS version still supported by the vendor and check that distribution's Windows ARM64 matrix; do not deploy JDK 16 simply because the port was introduced in this release.

## 2. What are AArch64, ARM64, and x64?

`AArch64` is the name of the 64-bit ARM instruction set architecture; `ARM64` is the name commonly used in the Windows ecosystem and Microsoft tooling. Both names refer to the same 64-bit ARM platform in the context of choosing a Windows JDK.

`x64` is the 64-bit architecture of the Intel/AMD x86 family. It is a different architecture from ARM64, even though both are 64-bit systems.

| Property | Windows x64 | Windows ARM64 |
|---|---|---|
| CPU instruction set | x86-64 | AArch64/ARM64 |
| Native JDK | Windows x64 JDK | Windows AArch64/ARM64 JDK |
| JNI DLL | x64 DLL | ARM64 DLL |
| Java bytecode | Usable if the JDK supports the class-file version | Usable if the JDK supports the class-file version |
| JIT code | JVM emits x64 machine code | JVM emits ARM64 machine code |

Do not confuse `ARM64` with `ARM32`, `x86`, or `x64`. Two DLLs may share the same PE format and still be unable to load into processes of different architectures.

## 3. How does a native ARM64 JVM differ from running an x64 JDK under emulation?

On Windows 11 ARM64, Windows can run x64 applications through an emulation layer. When running an x64 JDK this way, the `java.exe` process itself is an emulated x64 process. A native ARM64 JVM is an ARM64 process executing directly on the ARM64 CPU.

| Aspect | x64 JDK running under emulation | Native ARM64 JDK |
|---|---|---|
| Process architecture | x64 | ARM64 |
| Instruction execution | Windows translates/emulates x64 instructions | CPU executes ARM64 instructions directly |
| Required JNI DLLs | x64 DLL | ARM64 DLL |
| Legacy dependency compatibility | Convenient if dependencies only have x64 builds | Requires dependencies with ARM64 builds |
| Performance and power | Emulation overhead depending on workload | Avoids emulation overhead; often benefits performance and battery |
| Testing requirements | Test the exact x64 process and x64 DLLs | Test the exact ARM64 process and ARM64 DLLs |

Emulation helps leverage x64 software that does not yet have an ARM64 build. However, it does not automatically convert an x64 DLL into an ARM64 DLL. Windows 11 on ARM supports x64 application emulation; emulation capability depends on the Windows version and should not be assumed simply because a device has an ARM64 CPU.

Running natively typically reduces emulation overhead, though actual improvements depend on the application, JIT, I/O, native libraries, and machine configuration. Benchmark representative workloads before deciding on platform changes.

## 4. Does Java bytecode need to be recompiled for ARM64?

Usually not. `.class` files and JARs containing Java bytecode do not carry x64 or ARM64 machine instructions. The same JAR can run on Windows x64 and Windows ARM64 if:

- The JDK on each platform supports the application's bytecode version.
- The application only uses APIs present in the target JDK.
- Java dependencies and resources are compatible with the runtime environment.
- All native components are selected to match the process architecture.

The HotSpot JIT compiles bytecode into machine code for the running architecture. On an ARM64 JVM, the generated code is ARM64 machine code; applications do not need two versions of Java source code just for different CPUs.

For example, the same Java class:

```java
public class RuntimeArchitecture {
    public static void main(String[] args) {
        System.out.println("OS: " + System.getProperty("os.name"));
        System.out.println("Architecture: " + System.getProperty("os.arch"));
        System.out.println("Data model: "
                + System.getProperty("sun.arch.data.model") + " bit");
        System.out.println("Java home: " + System.getProperty("java.home"));
        System.out.println("VM: " + System.getProperty("java.vm.name"));
    }
}
```

When run with an x64 JDK, `os.arch` usually reports an x64 architecture such as `amd64`; when run with an ARM64 JDK, the value is usually `aarch64`. The exact name is a property provided by the JDK, so application logic should not rely on a single literal string if multiple vendors need to be supported.

## 5. Checking Windows architecture, Java process, and selected JDK

Before investigating native library errors, determine whether Windows is ARM64 or x64 and which `java.exe` is being invoked.

In PowerShell:

```powershell
Get-CimInstance Win32_Processor |
    Select-Object Name, Architecture

Get-Command java -All |
    Select-Object Source

where.exe java
```

In `Win32_Processor.Architecture`, the value `12` represents ARM64 and `9` represents x64. An ARM64 machine can still be invoking an x64 JDK if `PATH` points to an x64 installation first.

Check the actual JDK:

```powershell
java -version
java -XshowSettings:properties -version 2>&1 |
    findstr /I "os.arch os.name sun.arch.data.model java.home"
```

Read `os.arch`, `sun.arch.data.model`, and `java.home` to confirm the architecture and JDK directory being used. If the machine has multiple JDKs, inspect `JAVA_HOME`, `PATH` order, IDE settings, Maven/Gradle daemons, and service configurations; different processes may be using different JDKs.

## 6. Native dependencies and JNI must match the process architecture

JNI code is native code packaged in DLLs on Windows. When the JVM calls `System.loadLibrary` or `System.load`, Windows must be able to load a DLL with an architecture compatible with the JVM process.

For example:

```java
public class NativeCodec {
    static {
        System.loadLibrary("codec");
    }

    public static native int encode(byte[] input, byte[] output);
}
```

If running on an ARM64 JDK, `codec.dll` must be an ARM64 DLL and its dependent DLLs must also be compatible. If running on an x64 JDK via emulation, the DLLs need to be x64 builds. An ARM64 DLL cannot be loaded into an x64 process, and a standard x64 DLL cannot be loaded into an ARM64 process.

Dependencies to review include:

- JNI/JNA built by the application or provided by third-party libraries.
- Java agents, profilers, APM agents, and security tools with native DLLs.
- Database drivers, image processing, codec, compression, cryptography, or network transport libraries with native components.
- DLLs loaded indirectly by another DLL.
- Helper executables invoked by the application via `ProcessBuilder`.

A dependency with a pure Java JAR may still load DLLs from resources based on `os.arch` or extract DLLs to a temporary directory at runtime. Check the exact library version and the features used, not just the file extension of the Maven/Gradle artifact.

## 7. Checking DLL architecture on Windows

On Windows, native binaries typically use the PE/COFF format. You can use `dumpbin` from Visual Studio or Visual Studio Build Tools to inspect a DLL's machine type and dependencies.

```powershell
dumpbin /headers C:\app\native\codec.dll |
    findstr /I "machine"

dumpbin /dependents C:\app\native\codec.dll
```

Common machine types:

| PE machine value | Architecture |
|---|---|
| `AA64` | ARM64 |
| `8664` | AMD64/x64 |
| `14C` | x86 32-bit |

`dumpbin /dependents` lists the DLLs required by the file. You should further check the architecture and discoverability of each dependency. You can use `llvm-readobj --file-headers --coff-imports` or the Dependencies tool to inspect PE/import tables if Visual Studio is not installed.

A main DLL that is ARM64 but depends on an x64 DLL still cannot be loaded into the same ARM64 process. The entire native dependency chain must be compatible with the process and discoverable via Windows DLL search rules.

## 8. Building JNI for Windows ARM64

If a third-party library does not yet provide an ARM64 DLL, the development team may need to build from source or request a compatible release from the vendor. Building must use a toolchain that produces ARM64 binaries; simply renaming an x64 DLL or copying the file to an `arm64` folder does not change its architecture.

Simple JNI native code example:

```java
public class NativeMath {
    public static native int add(int left, int right);
}
```

```c
#include <jni.h>

JNIEXPORT jint JNICALL
Java_NativeMath_add(JNIEnv *env, jclass type, jint left, jint right) {
    return left + right;
}
```

High-level build workflow:

1. Install Visual Studio Build Tools and C++ ARM64 support components.
2. Open a Developer Command Prompt/PowerShell targeting ARM64 or configure cross-compilation from an x64 host to ARM64.
3. Point `JAVA_HOME` to the appropriate JDK and include JNI headers from `$env:JAVA_HOME\include` and `$env:JAVA_HOME\include\win32`.
4. Build the DLL with the ARM64-targeting compiler/linker.
5. Use `dumpbin /headers` to confirm the machine type is `AA64`.
6. Check all dependent DLLs and run integration tests using an ARM64 JDK.

Example build command to run inside a Visual Studio environment configured for the ARM64 target:

```cmd
cl /LD /I"%JAVA_HOME%\include" /I"%JAVA_HOME%\include\win32" NativeMath.c /link /OUT:NativeMath.dll
```

The command above only illustrates passing JNI includes and creating a DLL. The output architecture is determined by the selected compiler/linker environment; confirm it with `dumpbin`, rather than assuming based on the Developer Prompt name or filename.

## 9. Choosing a JDK distribution for Windows ARM64

Not every JDK vendor publishes every combination of Java version, OS, and architecture. Check the vendor's download matrix and explicitly select Windows AArch64/ARM64.

As of this lesson update (November 2026), the Microsoft Build of OpenJDK download page lists Windows AArch64 packages for Java 25 LTS, including EXE, MSI, and ZIP. The Azul Zulu download page also lists Java 25 LTS JDKs for Windows ARM 64-bit. These are examples of available options; before deployment, confirm the latest patch, architecture, checksums/signatures, and the vendor's support policy.

| Vendor | What to check |
|---|---|
| Microsoft Build of OpenJDK | Windows AArch64/ARM64 in the download table for the exact major version; installer packages and checksums/signatures |
| Azul Zulu | Select Windows, ARM 64-bit, JDK/JRE, and the specific LTS version |
| Other vendors | Confirm Windows AArch64 binaries exist for the exact Java version needed; do not infer from the presence of Linux ARM64 or macOS AArch64 |

Java 25 is a suitable LTS for new systems if frameworks and dependencies are compatible. Java 21 is also an LTS option when an application needs to maintain a 21 baseline. Java 16 is a feature release past its regular support window; do not use it as a new production runtime just because JEP 388 was introduced in that version.

## 10. Packaging and deploying ARM64 Java applications

Pure Java JARs can usually be shared between Windows x64 and Windows ARM64. However, if an application ships with a runtime image, native DLLs, or helper executables, the deployment package must match the target architecture.

When using `jlink` to create a custom runtime, use a JDK matching the target OS and architecture to create the runtime image. When using `jpackage` on Windows, build the installer in a Windows/JDK environment matching the architecture you intend to distribute and verify the resulting package on a real ARM64 device or ARM64 virtual machine.

A distribution strategy could be:

- Distribute a shared pure Java JAR if there are no native components.
- Distribute separate runtimes and installers for `x64` and `ARM64` if bundling the JVM with the application.
- Package DLLs by architecture and select the correct artifact in the build/release pipeline.
- Clearly document supported architectures in installation guides and verify before launch.

Do not place x64 and ARM64 DLLs with the same name into one shared native directory and let the system pick arbitrarily. Separate artifacts by architecture, such as `native/windows-x64` and `native/windows-arm64`, and select based on the verified runtime.

## 11. Testing on Windows ARM64

Testing with an x64 JDK under emulation does not confirm that an application works with an ARM64 JDK. To verify a native deployment, run tests using the actual ARM64 JDK and ARM64 DLLs on Windows ARM64.

Testing checklist:

- `java -version` displays the expected distribution and version.
- `os.arch`, `sun.arch.data.model`, and `java.home` show the Java process is running on an ARM64 JDK.
- The application starts, JIT-compiles, and runs primary business flows.
- JNI/JNA and all dependent DLLs load successfully.
- Java agents, profilers, APM agents, and monitoring tools are ARM64-compatible.
- Executables invoked via `ProcessBuilder` have ARM64 builds or are supported on Windows 11 ARM.
- Installation, upgrade, uninstallation, and service startup work on ARM64 devices.
- Measure startup time, throughput, latency, CPU, and battery usage on representative workloads.
- Run additional x64 emulated tests if the product commits to supporting both modes.

Use physical Windows ARM64 hardware or a Windows 11 ARM64 virtual machine for testing. Emulation is useful for compatibility testing, but it does not replace native testing because the process architecture and loaded DLLs differ.

## 12. Takeaways

- JEP 388 brought the Windows/AArch64 port into OpenJDK 16; support was later backported to the JDK 11 line as well.
- ARM64/AArch64 and x64 are different architectures even though both are 64-bit.
- Java bytecode can generally be shared; the JVM, runtime image, and native DLLs must match the architecture.
- Windows 11 ARM can run x64 apps via emulation, but emulation does not turn x64 DLLs into ARM64 DLLs.
- Use an ARM64 JDK and ARM64 DLLs for a native ARM64 process.
- Check PE machine types with `dumpbin` or `llvm-readobj` and inspect all dependent DLLs.
- Choose a supported LTS JDK, explicitly verify vendor Windows ARM64 builds, and test on ARM64 devices.
- Evaluate `jlink`, `jpackage`, JNI, and helper executables according to the architecture of the deployment package.

## References

- [JEP 388: Windows/AArch64 Port](https://openjdk.org/jeps/388) — Windows ARM64 port integrated into OpenJDK 16.
- [Microsoft OpenJDK for Windows on ARM64](https://github.com/microsoft/openjdk-aarch64) — port information, backport history, and Windows ARM64 platform details.
- [Download the Microsoft Build of OpenJDK](https://learn.microsoft.com/en-us/java/openjdk/download) — Windows AArch64 JDK packages and checksums/signatures.
- [Azul Zulu Downloads](https://www.azul.com/downloads/) — Windows ARM 64-bit options for Java LTS releases.
- [Microsoft: How emulation works on Arm](https://learn.microsoft.com/en-us/windows/arm/apps-on-arm-x86-emulation) — limits and behavior of x86/x64 emulation on Windows ARM.
- [Microsoft: Add Arm support to your Windows app](https://learn.microsoft.com/en-us/windows/arm/add-arm-support) — native ARM64, dependencies, and testing apps on Windows ARM.
