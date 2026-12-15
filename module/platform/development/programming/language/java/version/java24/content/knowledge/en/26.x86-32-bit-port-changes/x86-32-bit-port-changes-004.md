# Checking the Bitness of the JDK, Launcher, and Native Libraries

## 1. Practical objective and scope

This lesson belongs to the **32-bit Platform Changes** chapter of the `JAVA_VERSION_JAVA24` module. Its requirement is to **accurately verify bitness and architecture** before running a Java application with JNI/JNA or native libraries, especially when migrating from an x86 32-bit machine to a newer JDK.

After this lesson, you can:

1. Distinguish **32-bit vs. 64-bit CPU/OS**, **`java`/`java.exe` binary**, **JVM process**, **bundled application launcher**, and **native libraries**.
2. Verify using real commands on **Windows, Linux, and macOS**, without guessing from machine names, environment variables, or filenames.
3. Explain changes in **JDK 24 (JEP 479, JEP 501)** and **JDK 25 (JEP 503)**, and determine which x86 32-bit support status still applies today.
4. Explain why a **64-bit JVM cannot load a 32-bit DLL/SO in the same process** even when Windows x64 can run some 32-bit applications.
5. Use a standard Java program to print runtime info, inspect libraries with OS tools, and catch `UnsatisfiedLinkError` in smoke tests.
6. Plan native dependency replacements and 64-bit JDK rollouts without relying on removed 32-bit port workarounds.

> **Update status as of November 2026:** **JEP 479** removed source/build support for the **Windows x86 32-bit HotSpot port** in **JDK 24**. **JEP 501** in **JDK 24** marked the **remaining x86 32-bit port on Linux** as *deprecated for removal*; **JEP 503** removed that remaining HotSpot x86 32-bit port in **JDK 25**. From JDK 25–27, mainstream OpenJDK no longer includes these HotSpot x86 32-bit ports. **Zero VM** (an architecture-independent port that interprets bytecode) is a separate path that suitable builds may still use on x86 32-bit CPUs; **this does not mean every vendor releases a 32-bit JDK 25+, nor does it guarantee the same performance or features as 64-bit HotSpot**. Some vendors have other custom builds: always cross-check the vendor's actual binary list and support level.

**JDK 24 is a non-LTS release past its normal update support window.** For new production applications, choose a vendor-supported JDK (for example, JDK 25 LTS), and verify package and native dependency architectures. Port changes do not reduce Java language support for 32-bit `int` or prevent standard bytecode programs from running on an **appropriate JVM**.

## 2. Exact timeline: JDK 21 → JDK 24 → JDK 25+

| Version | Windows x86 32-bit HotSpot | Linux x86 32-bit HotSpot | Significance for Implementers |
|---|---|---|---|
| **JDK 21** | JEP 449: **deprecated for removal**, port builds begin issuing configuration warnings/limits | Linux 32-bit port still present upstream | Plan to eliminate 32-bit launcher/DLL dependencies |
| **JDK 24** | JEP 479: **source and build support removed** | JEP 501: **deprecated for removal** | Do not view Java 24 as a long-term upgrade path for Windows x86-32 |
| **JDK 25** | Already removed | JEP 503: **source/build support removed** | No upstream HotSpot x86-32 remaining for either OS |
| **JDK 26–27** | Removed HotSpot ports not restored | Removed HotSpot ports not restored | Use a platform-appropriate 64-bit JDK, or evaluate limited Zero/vendor builds if x86-32 is mandatory |

**Scope of the JEPs:** This concerns **HotSpot/OpenJDK ports and build distributions**, not JEPs removing 32-bit Java bytecode, removing `int`, or banning all 32-bit CPUs. **"Upstream JDK 25 has no HotSpot x86-32 port" is also not proof that no custom 32-bit build exists from any vendor.**

Do not keep an unpatched non-LTS or 32-bit JDK just because the app needs an old DLL. If a vendor provides a specially supported 32-bit build, verify the support contract, CVE process, GC/JIT, and whether the application is truly compatible.

### Distinguishing port removal from native library errors

**JEP 479/JEP 503** relate to **building the JVM/HotSpot itself** for x86 32-bit. Conversely, failing to load a 32-bit `libfoo.so` or `foo.dll` from a 64-bit JVM is a **runtime binary compatibility error** that can occur on any Java version, even prior to Java 24. The two issues are related during migration, yet are not the same error.

## 3. Five layers to check before concluding "32-bit/64-bit"

```text
+----------------------------------------------------+
| 1. CPU / host OS                                    |
|    E.g., Windows x64, Linux x86_64, macOS ARM64      |
+----------------------------+-----------------------+
                             |
                             v
+----------------------------------------------------+
| 2. PATH / JAVA_HOME / wrapper / service launcher   |
|    Which executable does the command actually run? |
+----------------------------+-----------------------+
                             |
                             v
+----------------------------------------------------+
| 3. Java launcher / JVM process                     |
|    32-bit or 64-bit? HotSpot or Zero? Vendor?      |
+----------------------------+-----------------------+
                             |
                             v
+----------------------------------------------------+
| 4. Native libraries and transitive dependencies    |
|    Which OS, arch, and ABI are DLL/.so/.dylib for? |
+----------------------------+-----------------------+
                             |
                             v
+----------------------------------------------------+
| 5. Java bytecode, JAR, module / protocol / data    |
|    Class-file version, JNI signatures, data format |
+----------------------------------------------------+
```

### Easily confused terms

| Term | Meaning | Sufficient to conclude a 64-bit JVM? |
|---|---|---|
| **x86_64 / AMD64 CPU** | Processor capable of running x86-64 code | **No**; the CPU may also run x86-32 processes depending on OS |
| **64-bit OS** | Kernel/userland supports 64-bit processes | **No**; can run 32-bit processes via a compatibility layer |
| **64-bit shell/terminal** | Architecture of the shell receiving commands | **No**; PATH may invoke Java of a different architecture |
| **`JAVA_HOME`** | A path configuration variable | **No**; the `java` command on PATH may not come from it |
| **`java.exe` / `java` file** | Native executable launching the JVM | Must **inspect the actual binary** and runtime process |
| **`javac`** | Java compiler | `javac -version` only proves the compiler version; **it does not indicate the bitness of another JVM** |
| **`java -version`** | Runtime version/vendor/VM name | Very helpful; HotSpot often prints `64-Bit Server VM`, though combining with binary inspection is recommended |
| **`os.arch`** | Implementation-dependent Java property for architecture | **Insufficient alone**; not a public bitness contract |
| **`sun.arch.data.model`** | Implementation-specific property of some HotSpot builds | May be `32` or `64`; **not a standard Java SE API**, may be absent |
| **JAR `.class`** | Java bytecode, CPU-architecture-independent by design | Does not prove accompanying native components are compatible |
| **`foo.dll`/`libfoo.so`** | Native binary with machine type, word size, and ABI | **Must** be compatible with the JVM process that loads it |

**Key takeaway:** observe the **actual application execution process** rather than merely checking host capabilities. A service may run a dedicated JDK via absolute path rather than the terminal's `java`. A custom launcher might be a 32-bit **wrapper** that spawns a separate **64-bit Java process**: the wrapper and JVM do not have to share bitness when they are **two separate processes**.

## 4. General inspection workflow — follow in order

Before swapping libraries or upgrading the JDK, collect:

1. **OS + CPU architecture** and operating system version.
2. **Actual `java` command invoked**: executable path, `JAVA_HOME`, PATH precedence; for services/containers, record the service command or entrypoint.
3. **Running JVM info**: `java -version`, `java -XshowSettings:properties -version`, `java.vm.name`, `java.home`, `os.arch`, `sun.arch.data.model` if present.
4. **Binary format of `java` and native libraries**: ELF32/ELF64, PE x86/x64, Mach-O x86_64/arm64; **check all dependent libraries**.
5. **Test loading the actual library** in the target runtime itself: JNI/JNA/FFM and relevant native access options.
6. **Smoke/integration tests** for native code paths, not startup alone.
7. **Document** results: OS, architecture, JDK vendor/full build, libc/ABI, library checksum/version, launch command, and paths.

`-XshowSettings:properties` does not replace binary inspection: it prints JVM-provided properties, whereas the bitness of the native loader and dependencies must be verified from actual files.

### A common baseline to run first

```bash
java -version
javac -version
java -XshowSettings:properties -version
```

Output may include:

```text
java.version = 25.0.x
java.home = /path/to/jdk
java.vm.name = OpenJDK 64-Bit Server VM
os.arch = amd64
sun.arch.data.model = 64  (if exposed by implementation)
```

This is **illustrative only**; `sun.arch.data.model` may be absent, and paths/vendors/versions vary by machine. Different JDKs may use different architecture names (`amd64`, `x86_64`, `aarch64`, `x86`) without changing the underlying CPU. If it is `Zero VM`, lacking `Server VM` does not imply it is 32-bit.

## 5. On Windows: distinguishing OS, PATH, JVM, and DLLs

### 5.1. Finding the actual `java.exe`/`javac.exe`

In **PowerShell**:

```powershell
$env:JAVA_HOME
Get-Command java | Select-Object Source
Get-Command javac | Select-Object Source
where.exe java
where.exe javac

java -version
javac -version
java -XshowSettings:properties -version
```

`where.exe` is specified explicitly because `where` in PowerShell may be a different alias. `Get-Command` and `where.exe` expose **PATH shadowing**: for example, a `java.exe` from an older JDK or a shim appearing ahead of the intended JDK.

To run the target JDK without relying on PATH:

```powershell
& "$env:JAVA_HOME\bin\java.exe" -version
& "$env:JAVA_HOME\bin\javac.exe" -version
```

Do not assume `$env:JAVA_HOME` is set properly. Record the full path of `java.exe` used by **Windows Services**, IDE launchers, build tools, installers, or schedulers; they may have their own PATH environments.

### 5.2. Verifying PE file bitness

If **Visual Studio Developer Command Prompt / `dumpbin`** is available:

```text
dumpbin /headers "C:\path\to\jdk\bin\java.exe"
dumpbin /headers "C:\app\native\bridge.dll"
```

In the output, inspect **machine**:

- `14C machine (x86)` or `I386` → **x86 32-bit** binary.
- `8664 machine (x64)` or `AMD64` → **x86-64** binary.
- `AA64` or `ARM64` → **ARM64** binary; do not confuse with x86-64 even though both are 64-bit.

`dumpbin` belongs to Visual Studio C++ tools, **not a built-in PowerShell command** on every machine. An equivalent trustworthy PE viewer/ABI inspection tool may be used. Do not treat `C:\Program Files` or `C:\Program Files (x86)` folders as **absolute proof** of the bitness of a manually copied executable.

### 5.3. Windows x64 can still run 32-bit processes — but cannot mix DLLs

Windows x64 has **WOW64**, which supports many native x86 32-bit applications as **separate processes**. That **does not allow** a **64-bit** JVM to directly load a **32-bit** DLL in the same process. An older JDK working with a 32-bit DLL does not prove that JDK 24/25 x64 can use that same DLL.

```text
Windows x64
  |-- Java.exe 64-bit process
  |      `-- can load bridge_x64.dll
  |      `-- CANNOT load bridge_x86.dll in the same process
  |
  `-- Legacy.exe 32-bit process (if OS still supports WOW64)
         `-- can load bridge_x86.dll
```

**Do not try passing `-d32` or `-d64`** to turn a 64-bit `java.exe` into 32-bit. Those old flags are not how current JDKs switch architecture. **Pick the right binary/runtime** and build matching DLLs, or isolate the legacy device/library into a separate supported process.

### 5.4. When does `UnsatisfiedLinkError` occur?

If a 64-bit JVM calls:

```java
System.loadLibrary("bridge");
```

and the Windows loader finds a **`bridge.dll` with x86 32-bit machine type**, the JVM fails to load it. The message may mention `Can't load ... on a AMD 64-bit platform`, `not a valid Win32 application`, or a dependency error. Error strings vary by OS/JDK, so **do not build logic checking a single fixed message string**.

Besides bitness, inspect transitive DLL dependencies, PATH directories, VC++ runtimes, signatures, access permissions, and exported APIs (*exports*).

## 6. On Linux: inspecting ELF executables and `.so` libraries

### 6.1. Separating host CPU from the actually running JVM

On Linux:

```bash
uname -m
command -v java
command -v javac
java -version
javac -version
java -XshowSettings:properties -version
```

For example, `uname -m` returning `x86_64` **only indicates the environment of that command on the host**; it does not prove the invoked JVM is x86-64. If multiple JDKs or containers are used, inspect files and processes inside **the actual deployment environment**.

Verify the target JDK binary:

```bash
file -L "$JAVA_HOME/bin/java"
readelf -h "$JAVA_HOME/bin/java"
```

On an ELF system, look for:

| ELF header | Meaning |
|---|---|
| `Class: ELF32` | 32-bit ELF binary |
| `Class: ELF64` | 64-bit ELF binary |
| `Machine: Intel 80386` | x86-32 CPU ISA |
| `Machine: Advanced Micro Devices X86-64` | x86-64 CPU ISA |
| `Machine: AArch64` | ARM64 CPU ISA; **not** compatible with x86-64 just because both are 64-bit |

`file` and `readelf` are not part of the JDK and may need to be installed from OS tool packages. `-L` on `file` follows symlinks if the path is a link. Avoid reading only the `/usr/bin/java` symlink without checking its target or the actual `JAVA_HOME`.

### 6.2. Inspecting distributed `lib*.so` files

```bash
file /opt/myapp/native/libbridge.so
readelf -h /opt/myapp/native/libbridge.so
readelf -d /opt/myapp/native/libbridge.so
```

`readelf -h` shows **ELF class and machine**, while `readelf -d` can list required shared objects (`NEEDED`). For example:

```text
JVM process:     ELF64 / x86-64
libbridge.so:    ELF32 / Intel 80386

Conclusion: cannot load libbridge.so into this JVM process.
```

Once the direct library matches the architecture, you must still verify **all dependent libraries**. An x86-64 `.so` can fail to load due to a wrong-architecture dependency, incompatible glibc/libstdc++, `RPATH/RUNPATH`, missing symbols, or file permissions. Do not run `ldd` carelessly on **untrusted** binaries because inspecting via the dynamic loader can be unsafe; prefer `readelf` for static metadata analysis first.

### 6.3. Multi-architecture containers and images

When checking inside Docker/Kubernetes, run commands **inside the actual container**, not just on the CI host:

```bash
uname -m
java -version
java -XshowSettings:properties -version
```

In Docker, you can inspect image metadata from an environment with Docker:

```bash
docker image inspect myapp:tag --format '{{.Os}}/{{.Architecture}}'
```

**Image architecture does not prove every native `.so` packaged inside is right.** A multi-arch manifest may point to distinct Linux/amd64 and Linux/arm64 images, yet a flawed build can still copy an amd64 `libbridge.so` into the arm64 image by mistake. Test JNI loading on every image/architecture. Also distinguish **`glibc`** from **`musl`**: two libraries may both be x86-64 yet remain incompatible with a base image due to differing ABI/loaders.

On legacy Linux x86-32, a vendor JDK 24 build **might** still exist per that era's status; from OpenJDK HotSpot JDK 25 onward, the port was removed. **Do not cite an old Java binary still running on a machine as proof that the environment still receives security patches.**

## 7. On macOS: x86_64, arm64, and Universal binaries

On modern macOS, the common question is not x86-32, but **x86_64 versus arm64** — both are 64-bit yet have **different ISAs**. An Apple Silicon machine can run x86_64 Java via **Rosetta 2** under OS-supported conditions, yet **an x86_64 JVM process still cannot directly load a dylib that only has an arm64 slice**, and vice versa.

Check:

```bash
uname -m
command -v java
java -version
/usr/libexec/java_home -V
```

`/usr/libexec/java_home -V` lists JDKs detected by macOS, **without guaranteeing** that a service or IDE uses a particular entry. Inspect target binaries:

```bash
file "$JAVA_HOME/bin/java"
file /opt/myapp/native/libbridge.dylib

lipo -archs "$JAVA_HOME/bin/java"
lipo -archs /opt/myapp/native/libbridge.dylib
```

`lipo -archs` is helpful for **Mach-O universal/fat binaries** containing multiple slices. If `libbridge.dylib` has only `x86_64` while the JVM is `arm64`, you must build/use a native library with an **arm64 slice**, or run the entire JVM and library in a supported x86_64 compatibility environment.

Alongside architecture, verify **minimum macOS version**, code signing/notarization, system library search/security restrictions, JNI ABI, and dependencies. `DYLD_LIBRARY_PATH` is not a general fix: macOS security mechanisms may restrict this variable; fix `install_name`/rpath and packaging properly.

**Do not use `-d32`/`-d64` or an environment variable to turn a Mach-O x86_64 file into arm64.** Process architecture is determined by the executable loaded by the OS (or the slice/mode selected at launch).

## 8. Standard Java program: inspecting runtime, launcher, and testing native loading

Create the file **`PlatformProbe.java`**. The program runs on **Java 24 and newer** without preview flags or external libraries, unless you **explicitly** pass a native library name to test.

```java
import java.util.Optional;

public class PlatformProbe {

    static void show(String key) {
        String value = System.getProperty(key, "<not available>");
        System.out.printf("%-25s : %s%n", key, value);
    }

    public static void main(String[] args) {
        System.out.println("Java runtime : " + Runtime.version());

        show("java.version");
        show("java.vendor");
        show("java.home");
        show("java.vm.name");
        show("java.vm.version");
        show("os.name");
        show("os.arch");
        show("sun.arch.data.model"); // Non-standard; may be absent.
        show("java.library.path");

        Optional<String> command =
                ProcessHandle.current().info().command();
        System.out.println("Process command : "
                + command.orElse("<not exposed>"));

        if (args.length == 0) {
            System.out.println(
                    "Metadata only; no native library was loaded.");
            return;
        }

        // For example, passing "bridge" makes the JVM look up bridge.dll,
        // libbridge.so, or libbridge.dylib depending on the platform.
        String libName = args[0];
        System.out.println("Trying to load native library: " + libName);

        try {
            System.loadLibrary(libName);
            System.out.println("Native library loaded successfully.");
        } catch (UnsatisfiedLinkError ex) {
            System.err.println("Native library load FAILED: "
                    + ex.getMessage());
            throw ex;
        }
    }
}
```

**Run in metadata-only mode:**

```bash
java -version
javac PlatformProbe.java
java PlatformProbe
```

The program reports the **JVM executing that Java class itself**, not just a user-set environment variable. When process command info is hidden due to permission restrictions, the program still runs and prints `<not exposed>`; inspect the launcher/service using OS tools.

**Important:** `sun.arch.data.model` is an **implementation-specific property**, not part of the Java SE contract. If it returns `64` on a HotSpot build, it can be used as a supporting indicator; if absent, it is **not a Java bug**. `os.arch` should also not be used alone as an API to determine bitness. Cross-check against `java -version` and binary machine types read with `dumpbin`, `readelf`, or `file`.

### 8.1. Running a native smoke test with an actual library

Suppose a project has a library logically named `bridge` packaged for the platform. On Linux:

```bash
java -Djava.library.path=/opt/myapp/native \
     PlatformProbe bridge
```

In Windows PowerShell:

```powershell
java '-Djava.library.path=C:\myapp\native' PlatformProbe bridge
```

**Do not expect the command to succeed if no `bridge` library exists**: the goal is to provide a smoke test for an **actual library owned by the project**. `System.loadLibrary("bridge")` resolves the logical name and maps it to the OS filename. `java.library.path` only helps locate the **direct library**; the OS native loader has its own rules for finding dependent DLLs/SOs/dylibs.

`System.loadLibrary` is a native/restricted API; **JEP 472 (JDK 24)** prepares native access controls and may issue warnings when permission is not granted. If the JDK release and policy permit, when *actually needing JNI*, you can run a classpath application with:

```bash
java --enable-native-access=ALL-UNNAMED \
     -Djava.library.path=/opt/myapp/native \
     PlatformProbe bridge
```

The native-access flag **does not make a 32-bit binary compatible with a 64-bit JVM**. It addresses **permission to call restricted native methods**, which is separate from CPU architecture, ABI, and linker issues.

### 8.2. Testing with the exact runtime production will use

Do not only run `java PlatformProbe` from PATH. For services, run via the **absolute path** to the packaged runtime:

```bash
/opt/myapp/runtime/bin/java \
    -cp /opt/myapp/tools PlatformProbe bridge
```

This example assumes `PlatformProbe.class` resides in `/opt/myapp/tools`, while native libraries are configured via the launcher/service. Record the full runtime build, loader paths, and environment used by the service. A **custom `jlink` runtime image** also has a specific architecture/ABI; you cannot turn a Linux/amd64 image into Windows/x64 or Linux/arm64 just by copying the directory.

## 9. JNI, JNA, and FFM: all three Java-to-native layers must match architecture

### JNI — `System.loadLibrary` + `native` method

JNI loads a DLL/SO/dylib through the **process's native loader**; the library must match the architecture and ABI. If Java source defines:

```java
public final class NativeBridge {
    static {
        System.loadLibrary("bridge");
    }

    public static native int process(int value);
}
```

then merely having **a class with a `native` method** is not enough: there must be a library actually exporting the implementation per JNI naming or `RegisterNatives`, built for the right architecture and toolchain. You can use:

```bash
javac -h native NativeBridge.java
```

to generate a JNI C/C++ header matching the Java code. Do not guess C signatures or reuse an old header from a class whose package/methods changed.

### JNA — automatic binding still needs the right native binary

A Java library like **JNA** facilitates binding native APIs, but **does not enable a 64-bit JVM to call a 32-bit DLL directly in the same process**. When upgrading runtimes, beyond the JNA JAR, verify JNA's own native support library and all loaded third-party native libraries.

### FFM — standard API, not an ISA "translator"

The **Foreign Function & Memory (FFM) API**, standardized in Java 22, offers scoped and better-controlled access to native memory/functions. It **does not convert an x86-32 library into x86-64/arm64**. With FFM, library ABI, calling conventions, layouts, alignment, and permissions must still be verified accurately. Do not assume switching from JNI to FFM alone resolves `wrong ELF class` errors.

| API | Can load 32-bit native into a 64-bit JVM? | What must still be done |
|---|---|---|
| JNI | **No** | Process-compatible library + accurate signatures + loader |
| JNA | **No** | Native JNA bridge and target library matching architecture |
| FFM | **No** | Correct ABI/architecture/layouts and native access policy |
| IPC to another process | **Possible**, if each process supports its own bitness/OS | Separate protocol design and operations; not in-process loading |

## 10. ABI and pointer width: matching 64-bit can still go wrong

**Bitness** is only one property. When migrating JNI/native code from x86-32 to x86-64 or ARM64, check:

| Item | Potential Issue | How to Check |
|---|---|---|
| **Pointer width** | C/C++ code storing a pointer in a 32-bit `int` causes bit truncation on 64-bit JVM/process | Audit `void*`, `intptr_t`, `uintptr_t`, `size_t`, and all casts |
| **C data model** | On many 64-bit Unixes, `long` is 64-bit (LP64); on Windows x64, `long` remains 32-bit (LLP64) | Check `sizeof(long)`/`sizeof(void*)`; do not infer from bitness |
| **Struct layout** | Wrong padding, alignment, field ordering, or `#pragma pack` | Test `sizeof(struct)`, offsets, and FFM/JNA ABI definitions |
| **Calling convention / symbols** | Native function not exported with matching name/calling convention | Use headers from `javac -h`; check exports and loader |
| **OS/ISA** | Linux x86-64 `.so` is not Windows x64 `.dll` and not Linux ARM64 `.so` | ELF/PE/Mach-O machine type |
| **libc and C++ ABI** | `glibc` differs from `musl`; different symbol versions/CRT | Inspect dependent libraries and base OS |
| **JNI lifecycle** | Wrong thread attachment, global refs, native resource lifetimes | Run integration/soak tests with native components |
| **JNI warnings / native access** | Starting in JDK 24, policy prepares to restrict native access | Separate from bitness errors; grant permission only to necessary modules |

Legacy example worth auditing:

```c
// DO NOT DO THIS: assuming a pointer fits in int
int handle = (int)(uintptr_t)ptr;

// For native storage, use a type capable of holding pointers:
uintptr_t pointer_bits = (uintptr_t)ptr;
```

This is an **illustration of a design problem**, not a complete JNI API. If a native handle must be handed to Java, do not encode pointers into `int` and guess sizes; design a handle table, or use `jlong` when appropriate along with safe conversion rules, ownership, lifetime, and locking. `jlong` is 64-bit wide, yet **does not fix every ABI issue** or guarantee native pointer lifetime.

**Same 64-bit does not mean compatible:** `aarch64`, `x86_64`, and `ppc64le` are all distinct 64-bit architectures. Beyond CPU, calling conventions, object formats, native runtime dependencies, and platform constraints also apply.

## 11. Packaging Java + native libraries properly

An easily controlled distribution layout:

```text
myapp/
  app.jar
  runtimes/
    linux-amd64/         # Matching Java runtime, possibly a jlink image
    linux-arm64/
    windows-x64/
  native/
    linux-amd64/libbridge.so
    linux-arm64/libbridge.so
    windows-x64/bridge.dll
  manifest/
    provenance.txt
    checksums.txt
```

This is an **illustrative organization**. Java has no built-in rule that automatically interprets folder names. Launchers/build scripts must pick the runtime and libraries **based on verified target platforms**, not merely comparing an `os.arch` string.

### Packaging principles

1. Build `app.jar` from Java bytecode **once where appropriate**, yet build **native binaries separately** per OS, CPU architecture, and ABI.
2. Bundle a **supported JDK/runtime version** per target; **do not copy** a `jlink` runtime image built on Linux x86-64 to Windows or arm64.
3. Lock checksums/versions of native binaries and dependencies; do not treat the filename `bridge.dll` as a version marker.
4. Choose explicit native directories and tested loader configs; avoid uncontrolled `PATH`, `LD_LIBRARY_PATH`, or search orders that lead to loading the wrong version.
5. For security/device modules, check signatures, CRT runtime, permissions, and native access requirements.
6. Test that **`System.loadLibrary` succeeds** and execute **at least one business native method**; loading the file alone does not prove the interface/ABI matches.
7. For multi-arch containers, create and test separate variants for `linux/amd64` and `linux/arm64`; never mix `.so` files across them.

### An easy-to-make mistake

```text
Builder runs on Linux/amd64
  -> builds amd64 libbridge.so
  -> copies into both linux/amd64 and linux/arm64 images
  -> tags multi-arch
  -> running on Linux/arm64 hits loader error
```

Fix by building natives for the **target architecture** in the corresponding pipeline, verifying the output's ELF header, and running smoke tests on that target. When building with a cross-compiler/emulator, confirm the toolchain truly produces the intended machine type.

## 12. Migrating legacy x86 32-bit systems to newer JDKs

### Option A — Recompile native libraries for 64-bit

This is typically the least complex approach **when source and licensing rights are available**:

1. Identify truly needed native libraries and locate all JNI/JNA/FFM bindings.
2. Choose target OS/architecture: e.g., Windows x64 or Linux x86-64/ARM64.
3. Use a matching 64-bit toolchain and JNI headers generated from current Java source.
4. Audit pointer truncation, packing, C `long`, ABI, and native dependencies.
5. Produce native binaries of the right architecture; verify with `dumpbin`/`readelf`/`file`.
6. Run `PlatformProbe` and full native functionality on a supported JDK.
7. Perform canary/rollback deployments as a **combined Java + native artifact set**, without upgrading a single component unverified.

**Do not assume flipping a compiler flag is enough**; code may contain 32-bit assumptions requiring fixes in data structures or wire formats.

### Option B — Replace dependency or move to pure Java

If the old native library is unmaintained or cannot be built for x64, consider a vendor-supported library for current JDKs, or implement the functionality in standard Java where sensible. Evaluate correctness, performance, licensing, cryptography/compliance, and real hardware usability.

If JNI was only used to access APIs that Java SE/FFM or a modern library now offers, this can be an opportunity to drop hard-to-maintain native code. **FFM still needs binaries matching the ISA/ABI if calling native functions continues**.

### Option C — Isolate the x86 32-bit library into a separate process

When recompiling is impossible (e.g., a device driver DLL only exists in 32-bit), you can keep a **32-bit helper process in a still-supported environment** and have 64-bit Java communicate over **IPC/network**:

```text
Modern 64-bit Java service             Legacy 32-bit native helper
---------------------------            --------------------------
Supported JDK                          Supported 32-bit OS/Runtime
Business logic                         Vendor x86-32 DLL
             |                                  |
             +-------- IPC/RPC/API ------------+
                        |
                Explicit protocol, auth, timeout
```

Process separation is **different from direct DLL loading**: each process has its own loader and address space, so bitness can differ. The system must design:

- Versioned protocol, serialization, timeouts, retries/idempotency, and backpressure.
- Authentication/authorization, channel security, and device access restrictions.
- Helper process monitoring, restart/health checks, crash handling, and incomplete data recovery.
- Operational overhead of the legacy component and **32-bit OS/JDK patching risk**.

**Warning:** a helper process is only worthwhile when a **truly supported and updated** environment exists. Do not treat keeping an unpatched JDK 8/17/24 as a long-term or automatically safe solution.

### Option D — Zero VM/vendored 32-bit build only when strictly necessary

JEP 503 does not eliminate all ways of running a JVM on every 32-bit platform: the **Zero port** is a possibility for x86 32-bit, and some vendors may produce custom builds. However:

- Require the vendor to publish the **exact build, OS/architecture/ABI, and support window**; do not infer from the JEP that downloadable binaries are readily available.
- Evaluate **real-world performance/JIT/GC and native JNI support**; Zero is not the old optimized x86-32 HotSpot.
- Verify the entire stack (security patches, hardware, libraries, APIs, operational model) before accepting.
- If the app needs production throughput/latency, benchmark **on the actual build** rather than assuming Zero matches Server VM.

For new applications, the priority remains a **supported 64-bit** JDK and native stack.

## 13. CI/CD testing by platform and bitness

### Minimum manifest

```text
app-version:         5.1.0
jdk-vendor:          <vendor>
jdk-full-build:      <java --version>
runtime-target:      linux/amd64
jvm-binary-format:   ELF64 / x86-64
native-bridge:       libbridge.so
native-format:       ELF64 / x86-64
native-dependencies: <list-and-versions>
native-sha256:       <hash>
base-image:          <image-digest>
```

This is an **internal metadata example**, not a mandatory Java format.

### Appropriate test matrix

| Target | Java launcher/JVM | Native package | Checks |
|---|---|---|---|
| Windows x64 | Windows x64 JDK | PE AMD64 DLL | `java -version`, `dumpbin`, JNI smoke test on Windows |
| Linux amd64 (glibc) | Linux x64 JDK | ELF64 x86-64 + matching glibc | `readelf`, `System.loadLibrary`, native methods |
| Linux arm64 | Linux aarch64 JDK | ELF64 AArch64 | `readelf`, load and call functionality on ARM |
| macOS ARM64 | macOS arm64 JDK | Mach-O arm64 or universal with arm64 slice | `lipo`, `file`, load/call with proper permissions |
| macOS x86_64 | macOS x86_64 JDK | Mach-O x86_64 or universal with x86_64 slice | Native test under an actual x86_64 JVM |
| Legacy Windows/Linux x86-32 | **Do not assume upstream JDK 25+ HotSpot exists** | X86-32 DLL/ELF | Evaluate retirement strategy, helper process, or vendor Zero build |

Each job should perform:

1. Record `java -version`, `javac -version`, `PlatformProbe`, and native binary architecture.
2. Run a `System.loadLibrary` smoke test with the **exact library**.
3. Invoke a real JNI/JNA/FFM function and verify the result.
4. Run tests under the same production-compatible base OS image/ABI/CPU.
5. Test library search dependencies and controlled failure cases.
6. Store artifacts, checksums, and test evidence, not just a "build success" status.
7. When upgrading JDK updates or base images, **rerun** the entire native test matrix.

In tests using JDK 24+, enabling `--enable-native-access` when needed **does not cure machine type errors**; distinguish native permission errors from loader/binary incompatibility errors in reports.

## 14. Common error diagnostic table

| Symptom | Possible Cause | Exact Investigation Step |
|---|---|---|
| `java: command not found` | PATH/JDK not installed | Check `JAVA_HOME`, PATH, executable file |
| `java -version` shows an old JDK | Shim/alias/PATH ahead of target JDK | `Get-Command`, `where.exe`, `command -v`, and absolute path |
| `java -version` lacks `64-Bit` | Different VM name or different binary | Inspect runtime metadata and PE/ELF/Mach-O; do not guess |
| `os.arch=amd64` yet Java fails to load x86 DLL | 64-bit JVM cannot load 32-bit DLL | `dumpbin /headers` on DLL and `java.exe` |
| `wrong ELF class: ELFCLASS32` | ELF32 attempted to load in 64-bit loader | `readelf -h` on `.so` and JDK binary |
| `wrong ELF class: ELFCLASS64` | ELF32 process/loader attempted to load ELF64 | Check process and library machine types |
| `not a valid Win32 application` | Wrong DLL/PE machine type or corrupt file | Check `dumpbin`, dependent DLLs, and file integrity |
| macOS `mach-o ... incompatible architecture` | Mach-O lacks slice for JVM architecture | `file`, `lipo -archs`, native build target |
| `no bridge in java.library.path` | Library missing from search path or wrong name | Check `java.library.path`, name mapping, and OS loader |
| `UnsatisfiedLinkError` despite 64-bit `.so`/DLL | Missing native dependency, CRT/libc, export, ABI, or permissions | Check transitive libraries, `readelf -d`, exports |
| Native method symbol not found | Wrong JNI header/symbol/calling convention | `javac -h`, `nm`/`dumpbin /exports`, native registration |
| Java app runs, but JNI fails after JDK change | Native ABI/loader/permission and dependencies not migrated | Pin runtime, check native path, and test method |
| Native access warning appears | JDK native access policy (JEP 472), **not bitness** | Grant minimal permission to appropriate modules when needed |
| `System.loadLibrary` succeeds, yet native call crashes | ABI/pointer truncation/struct layout/lifecycle | Test native with proper SDK, sanitizers, and memory checks |
| Running Linux amd64, yet arm64 image fails | Image/runtime/`.so` wrong target or incompatible emulator | Check OCI architecture and ELF headers inside container |
| `javac` succeeds, yet Java fails to run | Source compilation does not verify runtime/JNI/OS | Separate compile checks, launcher checks, and native smoke tests |

**`UnsatisfiedLinkError` does not automatically mean "wrong bitness"**. It can also stem from library naming, loader path, dependent libraries, symbol mangling, or class-loader behavior. You must **read the error and inspect actual binaries**, avoiding immediately altering system configs or copying DLLs from untrusted sources.

## 15. Two analysis scenarios

### Scenario A — Windows x64, Java 25 LTS, and x86-32 DLL

A legacy service runs an old JDK on Windows x64 with a 32-bit device-manufacturer DLL. When switching the service to Oracle JDK 25 Windows x64, `System.loadLibrary` fails.

**Analysis:**

- A Windows x64 host does not automatically guarantee the running JVM is 64-bit; record the service's `java.exe`.
- However, if the JVM is actually x64 and the DLL is x86-32, they **cannot load directly** in one process.
- JDK 24 dropped the Windows x86-32 port; JDK 25 dropped all upstream x86-32 HotSpot ports. **No launcher flag restores this**.
- Decision: prioritize an x64 DLL from the vendor, switch libraries, or move the device to a controlled/patched x86-32 helper process.

**Do not:** enable `-d32`, assume `Program Files (x86)` changes bitness, or copy the DLL into `java.library.path` and wait for the JVM to switch architectures.

### Scenario B — Linux ARM64 container, yet x86-64 JNI binary

A pipeline builds native code on an amd64 CI machine and copies `libbridge.so` into a Linux ARM64 image. `java -version` inside the pod reports AArch64, while `readelf -h libbridge.so` shows `Machine: Advanced Micro Devices X86-64`.

**Analysis:**

- Both may be **ELF64**, yet their ISAs differ.
- `-Xmx`, `--enable-native-access`, `LD_LIBRARY_PATH`, or JVM flags cannot translate machine code.
- You must rebuild `.so` for ARM64, resolve libc/ABI and dependencies, and run native smoke tests on ARM64.
- Build multi-arch images with separate native artifacts, verifying that deployments select the right image.

## 16. Exercises and checklist

### Exercises

1. Explain **JEP 449 → JEP 479 → JEP 501 → JEP 503**. Why can't you simply say "Java 24 removed all x86 32-bit ports"?
2. On a machine with multiple JDKs, use `where.exe` or `command -v` to locate which JDK is actually called; compare `java` from PATH against `JAVA_HOME/bin/java`.
3. Run `PlatformProbe` and record `java.home`, VM name, `os.arch`, and `sun.arch.data.model` if present. Which property is **not a stable Java SE API**?
4. On Linux, run `file`/`readelf -h` on the Java launcher and an actual `.so`. Explain the difference between `ELF64/x86-64` and `ELF64/AArch64`.
5. On Windows, run `dumpbin /headers` on `java.exe` and an application DLL. If Java is AMD64 while the DLL is `14C machine (x86)`, propose how to fix it.
6. On macOS, use `lipo -archs` to inspect the JVM and a dylib; if the JVM is arm64 while the dylib is x86_64-only, what options exist?
7. Run `PlatformProbe bridge` once a platform-built `bridge` exists, verifying the native loader and transitive dependencies. Why is compiling Java successfully insufficient?
8. List the risks of a JNI C/C++ layer moving from 32-bit to Windows x64: pointers, `long`, struct packing, calling conventions.
9. Design a Windows x64/Linux amd64/Linux arm64 build matrix including toolchains, Java versions, native formats, smoke tests, SBOM/manifest, and rollback.
10. A vendor only provides a 32-bit DLL, yet the device remains critical. Design a 64-bit service and helper process, IPC protocol, permissions/patching policy, and legacy retirement plan.

### Self-assessment checklist

- [ ] Know that JDK 24 removed **Windows x86-32 HotSpot** (JEP 479) and deprecated **Linux x86-32** (JEP 501).
- [ ] Know that JDK 25 removed the remaining HotSpot x86-32 port (JEP 503); do not assume no vendor 32-bit builds exist anywhere.
- [ ] Understand that JDK, launcher, JVM process, OS, CPU, and native libraries are **separate layers**.
- [ ] Know how to use `java -version` and `-XshowSettings:properties -version` alongside inspecting the actual executable.
- [ ] Do not treat `os.arch` or `sun.arch.data.model` alone as sufficient proof; understand the second property is non-standard.
- [ ] Know `where.exe`, `Get-Command`, and `command -v` for locating launchers in PATH.
- [ ] Know `dumpbin`, `readelf`, `file`, and `lipo` for PE/ELF/Mach-O machine types.
- [ ] Know that a 64-bit JVM **cannot load a 32-bit native library in the same process**.
- [ ] Know that being 64-bit still differs between `x86_64` and `aarch64`, and ABI/base OS still matter.
- [ ] Do not believe `-d32/-d64`, `-Xmx`, `--enable-native-access`, or changing search paths alters machine type.
- [ ] Know that JNI/JNA/FFM must still use compatible native binaries.
- [ ] Have smoke/integration tests that actually load and call native code on the target platform.
- [ ] Have a strategy to build x64/arm64 natives, replace dependencies, or isolate a legacy helper process.
- [ ] Select a supported JDK and record complete vendor/build/native checksums for patching/rollback.

## Official and still-applicable references

1. [OpenJDK — JEP 449: Deprecate the Windows 32-bit x86 Port for Removal](https://openjdk.org/jeps/449) — deprecation step in JDK 21.
2. [OpenJDK — JEP 479: Remove the Windows 32-bit x86 Port](https://openjdk.org/jeps/479) — removed Windows x86-32 source/build support in JDK 24.
3. [OpenJDK — JEP 501: Deprecate the 32-bit x86 Port for Removal](https://openjdk.org/jeps/501) — Linux x86-32 HotSpot deprecated in JDK 24.
4. [OpenJDK — JEP 503: Remove the 32-bit x86 Port](https://openjdk.org/jeps/503) — removed the remaining HotSpot x86-32 port in JDK 25.
5. [Oracle — Java 24 Release Announcement](https://www.oracle.com/news/announcement/oracle-releases-java-24-2025-03-18/) — listing JEP 479 and JEP 501 of JDK 24.
6. [Inside Java — What's New in JDK 25](https://inside.java/2025/10/17/new-in-jdk-25-2-mins/) — explaining JEP 503 and JDK 25 distribution outcomes.
7. [Red Hat — Eclipse Temurin 25 Release Notes](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/release_notes_for_eclipse_temurin_25/openjdk-temurin25-deprecated-unsupported-features) — confirming removed ports and the Zero option.
8. [Oracle JDK 24 — Install JDK on Windows](https://docs.oracle.com/en/java/javase/24/install/installation-jdk-microsoft-windows-platforms.html) — Windows x64 packages and JDK 24 installation.
9. [Oracle JDK 27 — Install JDK on Linux](https://docs.oracle.com/en/java/javase/27/install/installation-jdk-linux-platforms.html) — current x64 and AArch64 distributions.
10. [Oracle HotSpot FAQ](https://www.oracle.com/java/technologies/hotspotfaq.html) — 32/64-bit JVM differences, native libraries, non-standard `sun.arch.data.model` property, porting pointers.
11. [Oracle JDK 24 — `System.loadLibrary`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/System.html) — library loading and `UnsatisfiedLinkError`.
12. [Oracle JDK 24 — JNI Invocation API](https://docs.oracle.com/en/java/javase/24/docs/specs/jni/invocation.html) — native library management, classloaders, and linkage errors.
13. [OpenJDK — JEP 472: Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472) — native access warnings since JDK 24; separating permission from architecture.
14. [OpenJDK — JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454) — standard FFM since Java 22; ABI/loader must still match.
15. [Azul Zulu 25 Release Notes](https://docs.azul.com/core/pdfs/25-ga/azul-zulu-ca-release-notes-25-ga-rev1.0.pdf) — illustrating that a vendor may offer specialized 32-bit builds; do not treat them as standard upstream HotSpot x86-32.
