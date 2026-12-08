# Native C++ or Swift Builds and Host Environment Requirements in Gradle

## 1. Gradle Does Not Build Only JVM Applications

Gradle is widely known through Java, Kotlin, Android, and tasks such as `compileJava`, `test`, or `jar`. However, Gradle also includes **native software plugins** to manage compiling, linking, testing, and distributing C++ or Swift programs. These plugins integrate **real compilers and linkers installed on the host machine** into the Gradle task graph.

Fundamental differences:

- Java sources are compiled into **bytecode**; Gradle can configure a JDK toolchain for the Java compiler, and the program runs on a compatible JVM.
- C++ sources are compiled into **object files** and then linked into a **native executable** or machine library (`.so`, `.dylib`, `.dll`, `.a`, `.lib` depending on OS/linkage).
- Swift sources are compiled by the **Swift compiler/toolchain** into machine code and artifacts tied to the platform, Swift runtime, system frameworks, and ABI.
- Native binaries are bound to **OS, CPU architecture, toolchain, system SDK, C/C++/Swift runtime, and ABI**; they are not inherently "write once, run anywhere" like a Java JAR built for a compatible JVM.

For example, the command:

```bash
./gradlew assemble
```

can trigger `compileDebugCpp → linkDebug` in a C++ application, or `compileDebugSwift → linkDebug` in a Swift application. It never invokes `javac` to compile `.cpp`/`.swift`. Gradle **orchestrates**; GCC/Clang/MSVC or the Swift compiler actually generates the binary.

**Lesson objectives:** distinguish the plugins, choose a valid OS/toolchain, configure build variants, write two runnable projects, inspect outputs/tests, troubleshoot common environment failures, and design CI around target machines.

## 2. Native Plugins in Modern Gradle

| Plugin ID | Product Type | Scope / Responsibility |
| --- | --- | --- |
| `cpp-application` | C++ program | Compiles and links executable; debug/release; install |
| `cpp-library` | C++ library | Shared/static libraries, public/private headers |
| `cpp-unit-test` | C++ test executable suite | Integrates test framework/harness and `check` lifecycle |
| `swift-application` | Swift program | Compiles and links Swift executable on macOS/Linux |
| `swift-library` | Swift library | Shared/static libraries and Swift module/dependencies |
| `xctest` | Swift/XCTest tests | Compiles/runs XCTest, reports test results |
| `visual-studio` | C++ IDE integration | Generates matching Visual Studio project/solution |
| `xcode` | Xcode integration | Generates matching Xcode project/workspace |

**Kotlin DSL syntax** for core native plugins containing hyphens requires backticks:

```kotlin
plugins {
    `cpp-application`
}
```

**Equivalent Groovy DSL syntax**:

```groovy
plugins {
    id 'cpp-application'
}
```

Do not apply `cpp-application` and `swift-application` together in a lab intended to have a single entry point; this lesson uses **two independent builds** to keep debugging and toolchains clear.

### 2.1. Modern Plugins vs the Legacy Native System

Gradle also has very old native plugins/models such as `c`, `cpp`, `native-component`, and the software-model APIs. Gradle 9.x documentation recommends `cpp-application`/`cpp-library` and the modern plugin suite; the legacy native model is deprecated and scheduled for removal in Gradle 10.

If maintaining an older repo, do not rename plugins mechanically. First inspect the dependency model, source sets, variants, toolchains, and consumer binaries; then plan a migration backed by tests. The modern and legacy plugins are not drop-in aliases.

### 2.2. Alternatives Outside Gradle

- **CMake**: vast C/C++ ecosystem, IDE support, and many package managers.
- **Ninja/Make**: command-level build executors.
- **Swift Package Manager**: common native Swift workflow.
- **Xcode build**: Apple target ecosystem and signing/packaging workflows.
- **Gradle native plugins**: useful when a project needs to coordinate multiple modules/tasks, variant metadata, CI/Gradle conventions, or product management within the Gradle ecosystem.

Choosing Gradle does not mean every package-manager/SDK feature of SwiftPM/Xcode/CMake is supported out of the box. External build tools can be integrated via proper tasks, provided you declare inputs/outputs and avoid uncontrolled duplicate builds.

## 3. Environment Matrix: C++ and Swift Differ

This is the most critical distinction when a developer runs the same Gradle Wrapper across different machines.

| Host OS | C++ Compiler/Toolchain Supported by Gradle | Swift Compiler Supported by Gradle | What to Verify |
| --- | --- | --- | --- |
| **Linux** | GCC or Clang in `PATH` | Official Swift toolchain in `PATH` | Compiler + linker + libc/system headers, SDK |
| **macOS** | Xcode/Apple Clang; some GCC/Clang from Homebrew/MacPorts | Official Swift toolchain via Xcode or supported installation | Xcode/Command Line Tools, SDK, `xcode-select` |
| **Windows** | Visual C++ from Visual Studio Build Tools; GCC via MinGW/Cygwin where supported | **Not** a documented Gradle Swift native host here | MSVC toolset, Windows SDK, environment |
| **CI container** | Per OS/container image and installed compiler | Per OS/container image and official Swift tools | Compiler binaries, shared libraries, runner architecture |

These conditions are based on Gradle native documentation; the **Swift language in general may have toolchains on other platforms**, but do not assume Gradle `swift-application` supports Windows equivalently to macOS/Linux.

### 3.1. Linux — Checking the Actual Compiler

```bash
uname -s
uname -m
which gcc
which g++
which clang
which clang++
gcc --version
g++ --version
clang++ --version
```

A machine may have only one of GCC or Clang installed, in which case checks for the **absent** compiler will fail; you do not need both installed just for Gradle to use one toolchain.

For Swift:

```bash
which swift
which swiftc
swift --version
swiftc --version
```

If `swiftc` is absent from `PATH`, Gradle cannot conjure a Swift compiler out of a Java toolchain. Install the official Swift toolchain matching your OS/architecture, then configure `PATH` and required runtime/system dependencies per the Swift install guide.

**A compiler present on `PATH` alone does not prove the linker and SDK are complete.** Compile a minimal program first before configuring a large Gradle project.

### 3.2. macOS — Xcode Toolchain and SDK

Check:

```bash
xcode-select -p
xcrun --find clang++
xcrun --find swiftc
xcrun clang++ --version
xcrun swiftc --version
```

If only Command Line Tools are installed, C++ builds may work, while Swift/XCTest/Xcode integration tasks may require full Xcode components. When multiple Xcode versions exist, check **which Xcode is active**; changing `xcode-select` in CI requires appropriate privileges and should not be done arbitrarily on shared machines.

A macOS `x86_64` executable differs from `arm64`; if CI runs Apple Silicon, never assume the two architectures share ABI or toolchain outputs. Declare targets explicitly and verify runner/SDK.

### 3.3. Windows — Visual C++/MSVC

Install Visual Studio or Visual Studio Build Tools with **Desktop development with C++** including the MSVC toolset and Windows SDK. Verify inside Developer PowerShell / Developer Command Prompt:

```powershell
where.exe cl
where.exe link
cl
```

`cl` may return a nonzero exit code when invoked without arguments while still printing its version banner; this is a discovery check, not a full compile test.

If `cl.exe`/`link.exe` are not found, open Developer Command Prompt or initialize the toolset environment properly. The Gradle C++ plugin discovers Visual Studio installations automatically; configure `toolChains` explicitly only if discovery fails and you know the real installation path.

Gradle docs give an example Visual Studio installation path such as:

```text
C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools
```

This path is **illustrative**, not guaranteed to exist on every machine. Locate the real path via the installer/`vswhere` before placing it in a build script.

### 3.4. The JDK Needed to Run Gradle Is Not the Native Compiler

Gradle still runs on the JVM. With Gradle 9.x, the Gradle Daemon requires a compatible Java 17+. Commands:

```bash
./gradlew --version
java -version
```

verify the Gradle/JDK runtime, yet **do not verify GCC/Clang/MSVC/Swift compilers**.

The JVM configuration block:

```kotlin
java {
    toolchain.languageVersion.set(JavaLanguageVersion.of(17))
}
```

only has meaning when Java/JVM plugins create the `java` extension. It **is not a way to select a C++ compiler or Swift compiler** in a project applying only `cpp-application` or `swift-application`. Do not add a `java` block to a native-only build expecting Gradle to install a C++ toolchain automatically.

## 4. Native Pipeline: Source → Object → Linker → Executable

C++ workflow:

```text
src/main/cpp/main.cpp  +  src/main/headers/*.h
              |
              v
       GCC / Clang / MSVC
              |
              v
       Object files (.o/.obj)
              |
              v
     Linker + system/runtime libs
              |
              v
  native executable (.exe/ELF/Mach-O)
              |
              v
          installDebug
```

Corresponding Swift workflow:

```text
src/main/swift/main.swift
              |
              v
       Official swiftc toolchain
              |
              v
       Objects + module metadata
              |
              v
       Swift / platform linker
              |
              v
      Native executable
              |
              v
          installDebug
```

### 4.1. Compile and Link Failures Are Distinct Errors

- Compile failure: syntax errors, missing headers/modules, incompatible source, unsupported compiler flags.
- Link failure: undefined symbols, missing libraries, wrong ABI/architecture, incompatible runtime, library search paths.
- Launch failure: executable incompatible with OS/CPU, missing shared libraries, permissions, runtime loader mismatch.

Gradle wraps these errors into task failures, but **stderr from the compiler/linker/process** usually reveals the real root cause. Use `--info --stacktrace` to see which tool and arguments Gradle invoked rather than reading only `BUILD FAILED`.

### 4.2. Build Variants

Modern native plugins build multiple variants along dimensions:

- Build type: `debug` or `release`.
- Target machine: operating system + architecture.
- Linkage (for libraries): `shared` or `static`.

**Debug variants** favor debuggability, retaining debug symbols without prioritizing optimization. **Release variants** optimize code, while Gradle may strip/separate debug symbols. Do not assume `release` means the program is signed/notarized and ready for distribution.

Example task names on a host application:

```text
compileDebugCpp
linkDebug
assembleDebug
installDebug

compileReleaseCpp
linkRelease
assembleRelease
installRelease
```

For Swift, replace `Cpp` with `Swift` in the compile tasks. When targeting multiple machines, task/variant names carry extra suffixes; run `./gradlew tasks --all` instead of hardcoding from one example.

### 4.3. Lifecycle Tasks

`assemble` selects a **development binary**, usually the debug host variant by default. `build` ties `assemble` to `check`. `clean` deletes the Gradle build output directory. `check` **does not run unit tests automatically** unless a test plugin/task is wired into the graph.

Therefore, a project applying only `cpp-application` without configured tests will still pass `build`. CI must enforce separate quality gates if native unit tests are required.

## 5. Lab A: C++ Application with Gradle Kotlin DSL

This is a **standalone project**. It runs on Linux/macOS with GCC/Clang, or Windows with Visual C++ supported by Gradle. We fix the executable name so we know which file to smoke-test.

### 5.1. Directory Tree

```text
native-gradle-labs/
└── cpp-native-lab/
    ├── settings.gradle.kts
    ├── build.gradle.kts
    ├── gradlew
    ├── gradlew.bat
    ├── gradle/wrapper/...
    ├── src/main/
    │   ├── cpp/
    │   │   ├── main.cpp
    │   │   └── sum.cpp
    │   └── headers/
    │       └── sum.hpp
    └── src/test/manual/
        └── sum_test.cpp
```

Gradle Wrapper files must be generated with a trusted Gradle installation and committed; never fake `gradle-wrapper.jar` or omit it while still invoking `./gradlew`.

### 5.2. `settings.gradle.kts`

```kotlin
rootProject.name = "cpp-native-lab"
```

### 5.3. `build.gradle.kts`

```kotlin
plugins {
    `cpp-application`
}

group = "dev.learning"
version = "1.0.0"

application {
    // Set the binary name independently of rootProject.name.
    baseName.set("nativeCppLab")
}
```

`repositories { mavenCentral() }` is unnecessary when the lab compiles only local C++ code against the standard library with no external dependencies. `cpp-application` supplies C++'s own `application` project extension; **it is not** the Java Application plugin's `mainClass`.

We **omit `targetMachines`** so Gradle defaults to the host OS/architecture. That is the best choice for a first lab: build on the current OS without assuming a cross-compiler.

### 5.4. Header `src/main/headers/sum.hpp`

```cpp
#ifndef NATIVE_SUM_HPP
#define NATIVE_SUM_HPP

long long sumUpTo(int n);

#endif
```

This is a **private header for the C++ application** resolved by Gradle from the conventional `src/main/headers` directory. When converting to a C++ library with a public API, header directories are structured differently (Section 10).

### 5.5. Implementation `src/main/cpp/sum.cpp`

```cpp
#include "sum.hpp"

#include <stdexcept>

long long sumUpTo(int n) {
    if (n < 0) {
        throw std::invalid_argument("n must be non-negative");
    }

    long long result = 0;
    for (int i = 1; i <= n; ++i) {
        result += i;
    }
    return result;
}
```

Function summing `1..n`. For `n=10`, the result is `55`. The API intentionally targets small lab inputs; larger `n` values in production code require arithmetic overflow checks and performance considerations.

### 5.6. Entry Point `src/main/cpp/main.cpp`

```cpp
#include "sum.hpp"

#include <iostream>

int main() {
    std::cout
        << "native-cpp=OK; total="
        << sumUpTo(10)
        << '\n';
    return 0;
}
```

**Exact stdout of the C++ executable when built and run properly:**

```text
native-cpp=OK; total=55
```

It depends on no network, clock, locale, or environment secrets.

### 5.7. Building with Gradle

Linux/macOS:

```bash
./gradlew --version
./gradlew tasks --all
./gradlew clean assembleDebug installDebug --console=plain
```

Windows PowerShell:

```powershell
.\gradlew.bat --version
.\gradlew.bat tasks --all
.\gradlew.bat clean assembleDebug installDebug --console=plain
```

Tasks `compileDebugCpp`, `linkDebug`, `assembleDebug`, and `installDebug` are created by the C++ Application plugin. `installDebug` also prepares runtime dependencies per the native component model.

With a **single default host variant**, the conventional output executable is typically at:

```text
build/exe/main/debug/nativeCppLab          (Linux/macOS)
build/exe/main/debug/nativeCppLab.exe      (Windows)
```

Verify the actual path via `find build/exe -type f` on Unix or `Get-ChildItem build\exe -Recurse -File` on Windows. Paths can vary if the project customizes variants/`buildDirectory`/`baseName`; always **verify paths from actual output**.

Run the linked file (when the layout matches):

Linux/macOS:

```bash
./build/exe/main/debug/nativeCppLab
```

Windows PowerShell:

```powershell
.\build\exe\main\debug\nativeCppLab.exe
```

Output of the program itself:

```text
native-cpp=OK; total=55
```

If the binary has shared-library runtime dependencies, prefer running the **installed version** created by `installDebug` rather than copying the raw executable alone, because Gradle arranges required libraries in the installation directory.

### 5.8. Compiling C++ Directly to Separate Gradle vs Compiler Errors

Linux (GCC):

```bash
mkdir -p build/manual
g++ -std=c++17 -Wall -Wextra -Isrc/main/headers \
  src/main/cpp/sum.cpp src/main/cpp/main.cpp \
  -o build/manual/native-cpp-direct
./build/manual/native-cpp-direct
```

macOS with Clang:

```bash
mkdir -p build/manual
clang++ -std=c++17 -Wall -Wextra -Isrc/main/headers \
  src/main/cpp/sum.cpp src/main/cpp/main.cpp \
  -o build/manual/native-cpp-direct
./build/manual/native-cpp-direct
```

Stdout remains:

```text
native-cpp=OK; total=55
```

These direct commands verify the compiler and C++ sources on the host without Gradle. They **do not replace** Gradle tasks, variant packaging, dependency metadata, or CI verification.

Windows with MSVC (Developer PowerShell after MSVC environment setup):

```powershell
New-Item -ItemType Directory -Force build\manual | Out-Null
cl /EHsc /std:c++17 /Isrc\main\headers src\main\cpp\sum.cpp src\main\cpp\main.cpp /Febuild\manual\native-cpp-direct.exe
.\build\manual\native-cpp-direct.exe
```

If MSVC reports missing linker/SDK or `cl` is not found, that is a **Windows C++ toolchain issue**, not a reason to upgrade the JDK.

## 6. Framework-Free C++ Verification Test

Before integrating Google Test/Catch2, a minimal test executable using `assert` and exit codes can verify source logic and the compiler independently.

**File `src/test/manual/sum_test.cpp`:**

```cpp
#include "sum.hpp"

#include <cassert>
#include <iostream>
#include <stdexcept>

int main() {
    assert(sumUpTo(0) == 0);
    assert(sumUpTo(10) == 55);

    bool rejectsNegative = false;
    try {
        (void)sumUpTo(-1);
    } catch (const std::invalid_argument&) {
        rejectsNegative = true;
    }

    assert(rejectsNegative);
    std::cout << "cpp-unit-smoke=PASS" << '\n';
    return 0;
}
```

GCC:

```bash
mkdir -p build/manual
g++ -std=c++17 -O0 -Isrc/main/headers \
  src/main/cpp/sum.cpp src/test/manual/sum_test.cpp \
  -o build/manual/sum_test
./build/manual/sum_test
```

**Exact stdout when all three conditions pass:**

```text
cpp-unit-smoke=PASS
```

This is a **manual native smoke test**, not executed automatically by Gradle `check`. In test code relying on `assert`, ensure the build does not define `NDEBUG`, which disables assertions. Production test frameworks provide better reporting and are managed and invoked by CI via the build tool.

### 6.1. Using `cpp-unit-test` in a Real Project

You can apply the plugin:

```kotlin
plugins {
    `cpp-application`
    `cpp-unit-test`
}
```

However, do not just paste that line and assume `check` executes the assertions in `src/test/manual`. The plugin uses conventional `src/test/cpp` and expects a **valid test harness** with an entry point/test runner from a suitable framework and proper dependencies/linkage. Once integrated, the native test task is wired into the `check` lifecycle.

If selecting Google Test or another framework, supply the dependency/native library, build/link configuration, and runner output matching that framework. Do not call `cpp-unit-test` "JUnit for C++"; it is a different native testing model.

### 6.2. When to Use `assert` vs a Framework?

- Small labs: `assert`/exit codes help isolate compiler vs logic bugs.
- Large CI pipelines: use Google Test/Catch2/CTest or a standardized framework with reports, test filtering, and test-count checks.
- Public libraries: verify ABI/API compatibility, consumer compile/link, and release/debug variants across toolchains.

Native tests passing on Linux GCC do not prove Windows MSVC passes; run the full matrix.

## 7. Lab B: Swift Application with Gradle Kotlin DSL

This is an **independent** build from the C++ lab. Run it only on **macOS or Linux** with an official Swift toolchain supported by Gradle. Do not use Windows PowerShell as the Gradle Swift plugin environment in this lesson.

### 7.1. Directory Tree

```text
native-gradle-labs/
└── swift-native-lab/
    ├── settings.gradle.kts
    ├── build.gradle.kts
    ├── gradlew
    ├── gradle/wrapper/...
    └── src/main/swift/
        └── main.swift
```

### 7.2. `settings.gradle.kts`

```kotlin
rootProject.name = "swift-native-lab"
```

### 7.3. `build.gradle.kts`

```kotlin
plugins {
    `swift-application`
}

group = "dev.learning"
version = "1.0.0"

application {
    // Stabilize the Swift module/executable name instead of relying on root name.
    module.set("NativeSwiftLab")
}
```

`SwiftApplication.module` is a Gradle `Property<String>`. It differs from `CppApplication.baseName` and from the Java plugin's `application.mainClass`. Never use `java { toolchain { ... } }` to select a Swift compiler.

Omit `targetMachines` in the baseline lab so Gradle builds for the host. The Swift compiler must still **be installed and discoverable** on macOS/Linux.

### 7.4. Swift Source `src/main/swift/main.swift`

```swift
let total = (1...10).reduce(0, +)
print("native-swift=OK; total=\(total)")
```

**Exact stdout of the Swift program:**

```text
native-swift=OK; total=55
```

This is valid top-level Swift code in an executable module. There is no `static void main(String[] args)` like Java, nor C++ `int main()`.

### 7.5. Building Swift with Gradle

Linux/macOS:

```bash
swiftc --version
./gradlew --version
./gradlew tasks --all
./gradlew clean assembleDebug installDebug --console=plain
```

Key tasks are `compileDebugSwift`, `linkDebug`, `assembleDebug`, and `installDebug`. When the host or toolchain is incompatible, Gradle may fail during toolchain discovery, compilation, or linking. Do not try fixing that by creating a JAR or editing Java `sourceCompatibility`.

With a single host debug variant and the lab module name, the conventional executable path looks like:

```text
build/exe/main/debug/NativeSwiftLab
```

Before running, verify the file actually exists at that path, since layout can be affected by Gradle version, target variant, and customization:

```bash
find build/exe -type f
./build/exe/main/debug/NativeSwiftLab
```

Output line from the executable:

```text
native-swift=OK; total=55
```

`installDebug` creates an installation layout, which matters if the Swift native program depends on shared libraries. When a raw executable fails to resolve dependencies, run the installed version along Gradle's generated path or configure valid runtime library search paths; **never copy random system libraries into the source repo**.

### 7.6. Checking the Swift Compiler Directly

Linux/macOS:

```bash
mkdir -p build/manual
swiftc src/main/swift/main.swift -o build/manual/native-swift-direct
./build/manual/native-swift-direct
```

Stdout:

```text
native-swift=OK; total=55
```

If `swiftc` compiles and executes fine directly while Gradle fails to find the toolchain, check `PATH`, the Gradle daemon environment, and how Gradle discovers official Swift installations. If `swiftc` itself fails, focus on the OS SDK/toolchain before editing Kotlin DSL.

### 7.7. Why Not Use the SwiftPM Layout as Gradle's Default Convention?

Swift Package Manager typically uses `Sources/ModuleName/...`, whereas Gradle's Swift Application plugin defaults to `src/main/swift`. To use another layout, configure extension sources explicitly; **do not drop sources into `Sources/...` expecting Gradle to auto-discover them**.

Illustrative Kotlin DSL fragment:

```kotlin
application {
    source.from(file("Sources/NativeSwiftLab"))
}
```

This is an **alternative configuration** to the default directory. If you want the lab in Section 7 to run with the exact file paths created above, **do not** add this fragment.

## 8. Groovy DSL Equivalents

A project uses **either Kotlin DSL or Groovy DSL**, never both build files in the same project.

### 8.1. C++: `cpp-native-lab/build.gradle`

```groovy
plugins {
    id 'cpp-application'
}

group = 'dev.learning'
version = '1.0.0'

application {
    baseName = 'nativeCppLab'
}
```

**C++ `settings.gradle`:**

```groovy
rootProject.name = 'cpp-native-lab'
```

C++ sources/headers and native tasks stay identical. On a valid host, the expected output remains `native-cpp=OK; total=55`.

### 8.2. Swift: `swift-native-lab/build.gradle`

```groovy
plugins {
    id 'swift-application'
}

group = 'dev.learning'
version = '1.0.0'

application {
    module = 'NativeSwiftLab'
}
```

**Swift `settings.gradle`:**

```groovy
rootProject.name = 'swift-native-lab'
```

Note: the `application` extension has a different backing object type depending on the plugin; Groovy DSL's dynamic syntax **does not turn Swift properties into C++ properties**. Always check the Gradle DSL API of the applied plugin.

## 9. Selecting Target Machines and Understanding Cross-Compilation

By default, a native component produces variants for the **host operating system and architecture**. Target machines can be set explicitly:

### 9.1. Multiple C++ Targets

Kotlin DSL fragment for a C++ project:

```kotlin
application {
    targetMachines = listOf(
        machines.linux.x86_64,
        machines.windows.x86_64,
        machines.macOS.x86_64
    )
}
```

Groovy DSL:

```groovy
application {
    targetMachines = [
        machines.linux.x86_64,
        machines.windows.x86_64,
        machines.macOS.x86_64
    ]
}
```

### 9.2. Swift Targets

Kotlin DSL fragment:

```kotlin
application {
    targetMachines = listOf(
        machines.linux.x86_64,
        machines.macOS.x86_64
    )
}
```

These are **illustrative configuration fragments**; do not paste them into the lab if your compiler supports only one target.

### 9.3. Major Pitfall: `targetMachines` Does Not Supply a Cross-Compiler

`targetMachines` describes **which binary variants are desired**; it does not:

- Install Visual Studio/Windows SDK on Linux.
- Create a legal Apple macOS SDK on Windows/Linux.
- Supply Swift runtime/SDKs for another target.
- Turn a Linux ELF into a Windows PE merely by renaming the file to `.exe`.
- Guarantee host GCC/Clang has a cross-sysroot and linker for another target OS.

With Gradle's default native toolchains, **support typically targets building on the same host OS**. Advanced cross-compilation requires real compilers, target triples, sysroots, linkers, runtime libs, and plugin support. For labs, use a CI **host matrix** rather than expecting a single Linux runner to emit all macOS and Windows binaries.

### 9.4. OS, Arch, and ABI Are Separate Axes

For example:

| Built Binary | Can Run Directly On | Should Not Assume |
| --- | --- | --- |
| Linux `x86_64` ELF | Linux `x86_64` with compatible runtime/libc | Windows/macOS |
| Windows `x86_64` PE/COFF | Windows `x86_64` with matching MSVC runtime | Linux just because CPU is `x86_64` |
| macOS `arm64` Mach-O | macOS `arm64` with compatible SDK deployment target | Linux ARM64 |
| macOS `x86_64` Mach-O | macOS `x86_64` or compatible environment | Linux `x86_64` |
| Swift Linux `x86_64` | Linux `x86_64` with compatible Swift runtime/stdlib | macOS/Windows |
| C++ shared library | Consumer process with matching ABI + runtime | Arbitrary consumer just because filenames match |

**ABI** covers calling conventions, name mangling, object layout, compiler standard libraries, exception handling, and binary formats. Even on the same OS/arch, differing versions of `libstdc++`/`libc++`/MSVC runtime or Swift runtimes can prevent binaries from running.

## 10. Native Libraries: Shared/Static and Header/API

Applications produce executables; libraries produce binaries for **consumers** to link against.

### 10.1. C++ Library Kotlin DSL

**Standalone fragment for a `cpp-library` project:**

```kotlin
import org.gradle.nativeplatform.Linkage

plugins {
    `cpp-library`
}

group = "dev.learning"
version = "1.0.0"

library {
    linkage = listOf(Linkage.STATIC, Linkage.SHARED)
}
```

Conventional directory structure:

```text
src/main/
├── cpp/                 # .cpp/.cc/.c++
├── headers/             # private headers
└── public/              # public headers for consumers
```

Example public header:

**`src/main/public/arith.hpp`:**

```cpp
#ifndef ARITH_HPP
#define ARITH_HPP

namespace arith {
    long long sumUpTo(int n);
}

#endif
```

**`src/main/cpp/arith.cpp`:**

```cpp
#include "arith.hpp"

namespace arith {
    long long sumUpTo(int n) {
        long long result = 0;
        for (int i = 1; i <= n; ++i) {
            result += i;
        }
        return result;
    }
}
```

The Gradle C++ Library plugin uses `src/main/public` for headers consumers must see, and `src/main/headers` for private headers. Never move an internal header containing secrets or implementation details into the public API just to help the compiler find a file.

### 10.2. Shared vs Static Linkage

| Linkage | Common C++ Outputs | Meaning |
| --- | --- | --- |
| Static | `.a` (Linux/macOS), `.lib` (Windows) | Library code is linked into the consumer binary at link time |
| Shared | `.so` (Linux), `.dylib` (macOS), `.dll` + import `.lib` (Windows) | Binary needs a runtime loader to locate a compatible library |

Shared libraries require valid deployment/runtime paths (`rpath`, loader search paths, app bundle/install layout), not merely successful compilation. Static linking can increase binary size and introduce license/ABI constraints; it does not eliminate every runtime dependency.

### 10.3. Swift Library

**Fragment for a Swift library project:**

```kotlin
import org.gradle.nativeplatform.Linkage

plugins {
    `swift-library`
}

library {
    linkage = listOf(Linkage.STATIC, Linkage.SHARED)
}
```

A Swift library has a module/interface and variant dependencies. When consumers use a Swift library through Gradle, Swift compiler version compatibility and module stability must be verified. Never assume every Swift compiled module is byte-for-byte portable across toolchain versions.

### 10.4. Native Dependencies Differ from Java JAR Dependencies

C++/Swift application extensions have a model like:

```kotlin
application {
    dependencies {
        implementation(project(":common"))
    }
}
```

This is an **illustrative fragment for a multi-project Gradle build with `:common`**; it will not work inside the two single-project labs above without that project. Native variant-aware resolution also factors in build type, architecture, OS, and linkage.

For C++/Swift libraries:

- `api` is for dependencies exposed in the public contract/headers/module API.
- `implementation` is for internal details consumers do not compile against directly.
- Internal configurations such as `cppCompileDebug`, `nativeLinkDebug`, `nativeRuntimeDebug`, or `swiftCompileDebug` serve individual steps.

Declaring `implementation("group:module:version")` on a native component does not automatically bundle every dylib/DLL into the executable. Check Gradle Module Metadata and test consumers on the target machine.

## 11. Native Testing: C++ Unit Test and Swift XCTest

### 11.1. C++ Test Integration

Gradle `cpp-unit-test` creates a native test executable suite with appropriate compile/link/install/run tasks. It **does not understand business assertions without test sources and a framework harness**. A serious project needs:

1. Test sources in `src/test/cpp` and matching headers.
2. A chosen framework (Google Test or compatible) with declared/native link dependencies.
3. An appropriate test entry point/runner.
4. Verification that Gradle `check` actually executes tests and returns nonzero on failure.
5. Preserved reports and exit codes in CI.

Do not confuse Java/JUnit built-in testing with C++ test tasks. `tasks.test { useJUnitPlatform() }` does not magically exist in a native-only build.

### 11.2. Swift XCTest

Gradle provides the `xctest` plugin, with `src/test/swift` conventions and `xcTest`/`test` tasks. It runs XCTest in a separate process—using Xcode XCTest on macOS, or `core-libraries` XCTest on Linux.

An independent **illustrative test source fragment**:

**`src/test/swift/ArithmeticTests.swift`:**

```swift
import XCTest

final class ArithmeticTests: XCTestCase {
    func testSumOfTen() {
        XCTAssertEqual((1...10).reduce(0, +), 55)
    }

    func testEmptySum() {
        XCTAssertEqual([Int]().reduce(0, +), 0)
    }
}
```

Plugin configuration for a Swift project trying XCTest:

```kotlin
plugins {
    `swift-application`
    xctest
}
```

After verifying Swift/XCTest toolchain and host test discovery:

```bash
./gradlew tasks --all
./gradlew check --console=plain
```

The test source above checks sample arithmetic to demonstrate the runner; it **does not directly test the application logic in `main.swift`**. In real projects, extract business logic into a module/library importable via `@testable` and test public behavior directly. Different Swift/XCTest versions may require different test discovery or test bundle settings, so inspect test reports rather than assuming the plugin's presence means tests executed.

### 11.3. Filtering and Reports

Gradle XCTest supports `--tests` filtering with matching patterns; bundle/class names on macOS may require a different prefix than on Linux. Inspect the `xcTest` task and real XML/HTML test outputs rather than guessing patterns.

`ignoreFailures = true` lets CI continue when tests fail, making it unsuitable for mandatory release verification. For C++ tests as well, check the test executable's exit code/report; never treat an executable running with zero assertions as passing.

### 11.4. Distinguishing Compile Smoke vs Runtime Smoke

- `compileDebugCpp`/`compileDebugSwift` passes: the compiler accepts the source.
- `linkDebug` passes: the linker produces an executable.
- Running the executable on the target host: verifies runtime loader and entry point.
- Native tests pass: verifies business assertions.
- Consumer integration tests: verify public library API/ABI and deployed runtime dependencies.

No single step substitutes for the others.

## 12. Toolchain Selection: What Gradle Picks vs What Must Be Installed

Native plugins use host discovery to locate a compiler capable of building the target variant.

| What Gradle Can Decide | What Must Exist Outside Gradle |
| --- | --- |
| Pick an available compiler toolchain | Real GCC/Clang/MSVC/Swift installation |
| Select debug/release/architecture variant | Target toolchain and target runtime/SDK |
| Create compile/link/install tasks | Headers, system libs, linkers, and SDKs |
| Track incremental/cacheable compile tasks | Valid inputs/flags/toolchain, filesystem |
| Resolve native project dependencies | Binary artifacts and compatible variants |
| Produce build outputs | OS permissions, disk space, executable format |

### 12.1. Compiler Flags Must Be Toolchain-Aware

For instance, `-Wall` or `-O2` are familiar GCC/Clang flags, while MSVC uses `/W4`, `/O2`. Do not pass flags blindly:

```kotlin
// Wrong if building with both MSVC on Windows and GCC on Linux:
tasks.withType<org.gradle.language.cpp.tasks.CppCompile>().configureEach {
    compilerArgs.add("-Wall")
}
```

This is an **intentionally non-portable fragment**. Configure flags per toolchain via Gradle providers/models or split CI conventions by toolchain after reading the task reference. Never equate native compiler flags with Java `options.release`.

Safer example for **Linux/macOS with GCC/Clang only**:

```kotlin
import org.gradle.language.cpp.tasks.CppCompile

tasks.withType<CppCompile>().configureEach {
    compilerArgs.add("-Wall")
    compilerArgs.add("-Wextra")
}
```

To support MSVC, remove or swap flags based on the toolchain type. Do not add this fragment to a Windows build expecting `cl.exe` to accept every GNU flag.

### 12.2. Swift Flags Also Belong to the Swift Compiler

Swift compile options via `SwiftCompile`:

```kotlin
import org.gradle.language.swift.tasks.SwiftCompile

tasks.withType<SwiftCompile>().configureEach {
    compilerArgs.add("-warnings-as-errors")
}
```

This is a **supplemental configuration fragment** to promote warnings to errors on Swift compilers supporting the flag; check the compiler version before putting it in CI. Never use `javac -Xlint` for Swift sources.

### 12.3. C++ Standard Version and Compiler Support

C++17 requires a compiler supporting `-std=c++17` (GCC/Clang) or `/std:c++17` (MSVC). Without compiler args in the Gradle script, the compiler uses the toolchain's default standard, which can vary across machines.

The lab intentionally uses C++ code compatible with older standards to keep the `cpp-application` sample simple; **manual compilation** sets `-std=c++17` to test an explicit standard.

If a real project needs C++20/C++23, pin compiler/SDK support and configure flags per toolchain; never try picking Java 20/23 in `java.toolchain` to control the C++ language mode.

## 13. Why Can a Binary Valid on Linux Fail on Windows/macOS?

### 13.1. Different Formats

- ELF is the standard executable/object format on Linux.
- Mach-O is the executable format on macOS.
- PE/COFF is the executable/object format on Windows.

Renaming a Linux ELF file to `app.exe` does not turn it into a Windows executable.

### 13.2. Libraries and ABI

Even with identical compiled source, standard C++ does not guarantee **binary ABI** compatibility between MSVC and GCC/Clang. Check name mangling, standard libraries, compiler flags, exception ABIs, struct layout, runtime dependencies, and deployment targets.

Swift on Linux and macOS also has different toolchains and runtimes. A macOS Swift app can depend on Apple SDKs; a Linux Swift app depends on the Linux Swift runtime/stdlib and system libraries. Never copy an executable from another OS expecting it to run just because `swift --version` prints the same major version.

### 13.3. ARM64 and x86_64

Apple Silicon hosts may build `arm64`; Linux CI is often `x86_64`. Target machines should be explicit in release artifact names: e.g. `linux-x86_64-debug` and `macos-arm64-release`. Never upload multiple binaries for different architectures under the same mutable filename `app` and let the deploy job grab the first file.

### 13.4. Link-Time and Run-Time Checks

- `ldd ./app` on Linux inspects shared library dependencies in many cases, though you should not run it on untrusted binaries without isolation.
- `otool -L ./app` on macOS inspects dylib dependencies.
- `dumpbin /DEPENDENTS app.exe` or equivalent Visual Studio tools on Windows inspect DLL dependencies.
- Execute the binary in a **representative runtime environment** to verify the loader, symbols, permissions, and output.

Outputs of these tools are **environment-dependent** and have no single fixed stdout.

## 14. Caching, Incremental Compilation, and Correctness

Gradle documentation notes that `CppCompile` and `SwiftCompile` tasks support incremental builds and the Build Cache. That does not mean:

- Every link/install/test task is cacheable.
- Linux and Windows binaries can share the same valid cache entry.
- Changes to compilers/flags/headers/SDKs have no impact on outputs.
- A remote cache is safe when untrusted runners have write access.
- A task returning `FROM-CACHE` proves runtime correctness.

### 14.1. Task Inputs in Native Builds

Depending on the task/compiler, inputs that can affect outputs include:

- Source files and included headers.
- Compiler toolchain and version.
- Compiler args and preprocessor macros.
- Target OS/arch/ABI.
- Linker args and link-time dependencies.
- Swift module/interface dependencies.
- Generated sources/headers and tool-generated metadata.
- Environment-sensitive compiler paths/SDKs.

When writing custom Gradle tasks that invoke external native tools, declare inputs/outputs carefully; otherwise Gradle may wrongly mark tasks `UP-TO-DATE` or cache stale outputs.

### 14.2. Testing Correctness with Cache Disabled

In a CI diagnostic job:

```bash
./gradlew clean assembleDebug --no-build-cache --console=plain
```

This reduces reliance on cached **task outputs**. It does not create a completely clean environment: the dependency cache, compiler installations, and Gradle daemon may still persist. For critical releases, use a clean runner/Gradle User Home and record versions.

### 14.3. Remote Cache Poisoning and Sensitive Artifacts

A remote cache shares outputs; anyone with push permission can affect consumer builds. With native binaries this is especially dangerous because outputs execute directly. Rules:

- Only trusted CI may PUSH, enforced via server ACLs.
- Untrusted fork PRs must not receive writer tokens.
- Never cache task outputs containing signing keys, tokens, or sensitive data.
- Use TLS, artifact provenance, and verify release digests.
- Do not treat client-side `isPush=false` as server-side authorization.

## 15. Native Builds in CI/CD

### 15.1. Matrix by Language and Host

A controlled matrix:

| CI Job | Runner | Required Toolchain | Build/Test |
| --- | --- | --- | --- |
| `cpp-linux` | Linux `x86_64` | GCC/Clang + libc/headers | C++ debug/release + test |
| `cpp-windows` | Windows `x86_64` | MSVC Build Tools + Windows SDK | C++ debug/release + test |
| `cpp-macos` | macOS `x86_64`/`arm64` | Xcode/Apple Clang + SDK | C++ debug/release + test |
| `swift-linux` | Linux `x86_64` | Official Swift + dependencies | Swift debug/release + XCTest |
| `swift-macos` | macOS `x86_64`/`arm64` | Official Swift/Xcode + SDK | Swift debug/release + XCTest |

Do not force a Swift Gradle build onto Windows just to make a matrix "cover all three OSes". Any Windows Swift requirement must first verify support in both the compiler **and** Gradle plugin before claiming it works.

### 15.2. Checks Runners Must Verify

Before Gradle:

```bash
java -version
./gradlew --version
uname -s
uname -m
c++ --version
```

For Swift runners:

```bash
swiftc --version
./gradlew --version
```

For MSVC:

```powershell
java -version
.\gradlew.bat --version
where.exe cl
where.exe link
```

If any compiler check fails, install the right toolchain or use a standardized runner image. Never install only Java 17 and assume C++/Swift builds are ready.

### 15.3. CI Script for the C++ Lab on Linux

Runner with JDK / Gradle Wrapper / GCC installed:

```bash
set -eu
java -version
g++ --version

./gradlew clean assembleDebug installDebug --no-build-cache --console=plain
./build/exe/main/debug/nativeCppLab

mkdir -p build/manual
g++ -std=c++17 -O0 -Isrc/main/headers \
  src/main/cpp/sum.cpp src/test/manual/sum_test.cpp \
  -o build/manual/sum_test
./build/manual/sum_test
```

Required two output lines from the two programs respectively:

```text
native-cpp=OK; total=55
cpp-unit-smoke=PASS
```

This is a **CI script validating the lab contents**, not a replacement for a C++ unit-test framework and ABI checks in real applications.

### 15.4. CI Script for the Swift Lab on Linux/macOS

Runner with JDK / Gradle Wrapper / official Swift installed:

```bash
set -eu
java -version
swiftc --version

./gradlew clean assembleDebug installDebug --no-build-cache --console=plain
./build/exe/main/debug/NativeSwiftLab
```

Output line from the executable:

```text
native-swift=OK; total=55
```

If `xctest` is applied and tests are discovered, run `check` and archive reports; never build only the executable and report "unit tests PASS".

### 15.5. Pinning Versions and Tool Sources

A runner image update changing compiler versions can alter binaries. Record:

- Gradle Wrapper version and checksum.
- Gradle's Java runtime.
- Compiler versions (GCC/Clang/MSVC/Swift).
- Xcode/SDK version or Linux distro/glibc.
- CPU architecture / target machines.
- Compiler/linker flags.
- Test results and executable smoke-test outputs.
- Artifact checksums, provenance, and CI run ID.

**Build once, verify, promote:** once a binary is verified on the target runner, promote that exact binary by digest through staging/production rather than silently rebuilding in a deploy job with a different toolchain.

## 16. Using Java 17 to Verify a Native Executable as a Consumer

In a Java + native ecosystem, Gradle can build Java applications and native binaries separately. To inspect the boundary, create an **optional Java 17 helper** that takes an executable path and expected stdout, runs the process, and checks exit code and output.

**Standalone file `tools/NativeSmoke.java`** (place in either lab):

```java
import java.nio.charset.StandardCharsets;

public final class NativeSmoke {
    private NativeSmoke() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Usage: NativeSmoke <executable-path> <expected-output>"
            );
        }

        Process process = new ProcessBuilder(args[0])
                .redirectErrorStream(true)
                .start();

        String output = new String(
                process.getInputStream().readAllBytes(),
                StandardCharsets.UTF_8
        ).trim();

        int exit = process.waitFor();

        if (exit != 0 || !output.equals(args[1])) {
            throw new IllegalStateException(
                    "Native smoke failed: exit=" + exit
                    + ", output=" + output
            );
        }

        System.out.println("native-smoke=PASS");
    }
}
```

Compile/run on Linux/macOS **after the C++ Gradle build**:

```bash
mkdir -p build/native-smoke-java
javac -d build/native-smoke-java tools/NativeSmoke.java
java -cp build/native-smoke-java NativeSmoke \
  ./build/exe/main/debug/nativeCppLab \
  'native-cpp=OK; total=55'
```

**Exact stdout of the Java verifier when the child executable matches:**

```text
native-smoke=PASS
```

Use similarly for Swift by swapping the executable path and expected string:

```bash
java -cp build/native-smoke-java NativeSmoke \
  ./build/exe/main/debug/NativeSwiftLab \
  'native-swift=OK; total=55'
```

First compile `tools/NativeSmoke.java` inside the Swift lab itself or copy the **reviewed helper source** to the right test tooling location. This code **is not invoked automatically by Gradle native plugins**; it is an external verification tool CI can orchestrate. It does not use JNI and does not load native libraries into the JVM.

### 16.1. Why Is the Java Helper Useful Yet Not Enough?

It proves the native process launches, exits with 0, and emits expected output on a happy path. However, it:

- Does not test edge cases when the program takes no input.
- Does not verify shared library APIs/ABI.
- Does not prove the binary runs on other OSes/architectures.
- Does not replace security scanning, signing, dependency verification, or native test frameworks.
- Does not build C++/Swift; it is purely a consumer smoke test.

## 17. Integrating Java with C++/Swift: JNI, JNA, and Boundaries

In Java projects with native functionality, JNI/JNA/Panama FFM (depending on Java version) can connect the JVM to native libraries. That is **a different problem** from Gradle `cpp-application` building a standalone executable.

### 17.1. JNI Is More Than Adding `cpp-library`

Real JNI integration requires:

1. Java `native` methods and generated JNI headers matching the JDK.
2. C/C++ code using the matching JNI headers/ABI.
3. Compiling shared libraries for every target OS/arch.
4. Runtime `System.loadLibrary`/library search paths or extraction policy.
5. Testing the Java↔native contract, memory/resource lifetimes, and exception boundaries.
6. Packaging native binaries with appropriate OS/arch classifiers.

Gradle's Java toolchain selects `javac`, while the C++ plugin needs the native compiler and JDK JNI headers. Do not assume `java-library` automatically adds C++ tasks or loads native libraries.

### 17.2. Swift and Java Interop

Swift native binaries and the Java JVM do not automatically share an ABI. Calling Swift from Java typically requires a C ABI bridge, shared library, JNI/JNA/FFM, or IPC depending on architecture. Never drop `.swift` into `src/main/java` expecting Gradle's Java plugin to compile it.

### 17.3. Splitting Builds by Module

A multi-project build might look like:

```text
root/
├── settings.gradle.kts
├── java-client/     (Java plugin)
├── native-core/     (cpp-library plugin)
└── integration/     (JNI wiring + runtime smoke tests)
```

Each subproject has its own plugins and toolchain. Artifact wiring between them must be declared via appropriate variant-aware dependencies/task dependencies; never copy binaries from arbitrary paths expecting Gradle to infer task dependencies.

## 18. IDE Integration

### 18.1. Visual Studio

Gradle has a Visual Studio plugin that generates projects/solutions for C++ builds. It **does not replace** the Visual C++ compiler/Windows SDK, nor does it make Visual Studio toolchains available on Linux/macOS.

When IDE and CLI disagree:

- Check the MSVC environment and Windows SDK.
- Check the Gradle Wrapper and Java runtime.
- Check the selected variant/architecture and preprocessor definitions.
- Read compiler/linker diagnostics from Gradle Build output.
- Regenerate/sync project files if sources or variant configuration changed.

### 18.2. Xcode

Gradle's Xcode plugin can generate Xcode workspaces/projects for C++ or Swift native components and delegate builds to Gradle. However, Xcode still requires Apple SDKs and a valid active developer directory.

Never treat Xcode opening the workspace as proof that `./gradlew clean build` passes in CI. CLI + native tests + runtime smoke tests are the independent gate.

### 18.3. CLion and Other IDEs

CLion/CMake/Gradle import support depends on the IDE/plugin. If an IDE picks a different compiler than Gradle, "works in IDE, fails in CLI" can happen. Record both toolchain versions, task commands, and build arguments; use the Wrapper and CI matrix as the ground truth when investigating.

## 19. Diagnosing by Error Message

| Symptom | Common Cause | What to Check |
| --- | --- | --- |
| `No tool chain is available` | Compiler not installed, not discovered, or target unsupported | GCC/Clang/MSVC/Swift path + OS/arch |
| `Compiler executable not found` | Wrong `PATH`, Visual Studio env, or active Xcode path | `which`/`where.exe`/`xcrun` |
| `cpp-application` build fails before tasks | Invalid Kotlin/Groovy DSL, plugin, or version | `plugins` block, Wrapper, `--stacktrace` |
| `No C++ source` | Files in wrong directory | `src/main/cpp` |
| `No Swift source` | Files in `Sources/...` instead of Gradle convention | `src/main/swift` or `source.from` |
| `fatal error: header not found` | Missing header/include dirs or SDK | `src/main/headers`, public/private headers |
| `cannot find -l...` | Native link library missing or wrong `-L` | Link dependencies, sysroot |
| `undefined reference` | Missing object/library or ABI/link order | `linkDebug` stderr + symbols |
| `LNK2019 unresolved external symbol` | MSVC linker missing implementation/import lib | Build/link options, target ABI |
| `unsupported option -Wall` | GCC flag sent to MSVC | Toolchain-aware flags |
| `unsupported source version` | C++/Swift compiler lacks language feature support | Compiler version/flags |
| `wrong architecture` / `bad CPU type` | Host/target architecture mismatch | `uname -m`, `targetMachines`, binary inspection |
| `Exec format error` | Linux attempting to run wrong format/arch binary | `file`, OS/arch |
| `dyld: Library not loaded` | macOS shared library path/rpath mismatch | `otool -L` and install layout |
| `error while loading shared libraries` | Linux loader missing `.so` | `ldd`, install layout, library paths |
| `DLL not found` | Windows missing runtime DLL/SDK | `dumpbin`, MSVC redistributable |
| `swiftc not found` | Swift missing or not in `PATH` | Official Swift toolchain |
| Swift Gradle build fails on Windows | Native Swift plugin does not support Windows host | Run on macOS/Linux runner |
| `XCTest tests not discovered` | Test source/runner/toolchain configuration | `src/test/swift`, `xctest` plugin, reports |
| C++ `check` green yet 0 native tests | `cpp-unit-test`/framework not integrated | Task graph/test report |
| `FROM-CACHE` yet wrong binary | Missing declared inputs or untrusted cache | Rebuild no-cache, ACLs, hashes |
| `gradlew --version` passes yet native build fails | Gradle JVM is fine, native SDK/compiler missing | Compiler/linker/toolchain availability |
| Native `assemble` passes yet runtime fails | ABI/shared libs/permissions | Installed binary smoke test |
| CI differs from developer machine | Different compiler/SDK/PATH/arch | Toolchain matrix and logs |

### 19.1. Reading Errors in the Right Order

1. Run `./gradlew --version` to verify the Gradle/JDK runtime.
2. Run `./gradlew tasks --all` to see which variant tasks were created.
3. Check host OS/arch and compiler binaries/installations.
4. Run the **compiler directly** on a minimal program to verify the toolchain.
5. Run `./gradlew assembleDebug --info --stacktrace --console=plain`.
6. If `compileDebugCpp`/`Swift` fails, read the first meaningful compiler stderr error.
7. If `linkDebug` fails, check symbols, target ABI, and library paths.
8. If `installDebug`/run fails, check native runtime dependencies.
9. If tests fail, inspect the native test runner/report rather than only the Gradle wrapper output.
10. After fixing, run the full CI matrix, not just one OS.

### 19.2. Checking Compiler/Language Versions

GCC/Clang:

```bash
g++ --version
clang++ --version
```

Swift:

```bash
swiftc --version
```

MSVC in Developer Shell:

```powershell
cl
```

Outputs vary by vendor, toolchain, and release; never hardcode a version in docs unless the image is pinned and verified to exist.

## 20. Security and Reproducibility Requirements

Native compilation executes code outside the JVM. Build scripts, compiler plugins, linkers, and test runners can access the filesystem, CI secrets, and network according to process privileges.

Minimum rules:

- Use a verified Gradle Wrapper; never pull the wrapper JAR from untrusted sources.
- Pin OS/arch/compiler/SDK versions in release CI whenever possible.
- Review native dependencies, prebuilt libraries, hashes, and licenses.
- Never grant signing/deployment keys to untrusted PR build logic.
- Publish only from protected CI, never from arbitrary developer laptops.
- Never embed private keys/API tokens into generated sources or native binaries.
- Protect remote caches with server-side write ACLs.
- Generate artifact digests/provenance, smoke-test the native executable, then promote **the exact same bytes**.
- Strip/separate debug symbols if they expose sensitive data; do not upload symbol bundles publicly without control.
- Control reproducible build inputs: timestamps, absolute paths, locale, random seeds, compiler versions.
- Run static analysis/sanitizers (ASan/UBSan/TSan, where supported by compiler/target) on critical C++ projects.
- Test the build on the real target runtime, not just host compilation.

### 20.1. Why Do Checksums Differ Across Compilers?

The same C++ source compiled with GCC vs Clang can emit different assembly/objects. Different Swift compiler versions also alter metadata/optimizations. A different byte-for-byte hash **does not automatically indicate a broken build**, yet any binary promoted to production must be the exact tested/approved artifact identity.

### 20.2. Distributing Native Binaries

Native apps often also require:

- Target-specific binaries.
- Shared runtime libraries.
- Platform installers/launchers.
- Debug symbols per policy.
- License notices.
- Code signing/notarization for Apple or Windows where required.
- Runtime health/smoke tests and rollback artifacts.

`assembleRelease` does not automatically sign or notarize an app. Gradle's core Swift/C++ plugins also do not replace dedicated release pipelines for App Store/Apple platforms.

## 21. Checklist Before Opening a Native Gradle Build PR

1. Did you pick the right plugin (`cpp-application`/`cpp-library`/`swift-application`/`swift-library`)?
2. Did you avoid legacy native plugins for new projects?
3. Does the machine running Gradle have a valid JVM?
4. Is the C++ compiler or Swift toolchain **actually** installed?
5. Are Windows MSVC workloads/SDK or macOS Xcode/CLI tools complete?
6. Are Linux `PATH`/sysroot/system headers correct?
7. Are source files in `src/main/cpp` or `src/main/swift`?
8. Are public/private headers separated properly?
9. Is `targetMachines` explicitly set if multiple architectures are required?
10. Is it clear that `targetMachines` does not conjure cross-compilers?
11. Are debug/release variants, binary paths, and linkages clearly distinguished?
12. Are compile, link, and runtime smoke checks verified separately?
13. Are real native tests running, rather than `check` passing with zero tests?
14. Are unit test runner exit codes and reports checked?
15. Is ABI compatibility aligned across native dependencies/toolchains?
16. Are compiler args separated cleanly across GCC/Clang/MSVC?
17. Are Swift module/runtime compatibility tests run when upgrading Swift?
18. Are native dependencies declared per variant/`api`/`implementation`?
19. Are deployed shared-library dependencies verified?
20. Does the CI matrix cover Linux/macOS/Windows according to actual language support?
21. Are Gradle/Java/compiler/SDK versions logged in CI?
22. Are output binary digests/source commits recorded and promoted without rebuilding?
23. Are secrets kept out of native artifacts and remote caches?
24. Are clean builds tested when suspecting stale caches?
25. Do scripts/paths work on both Windows and Unix where needed?
26. Are IDE builds and CLI Wrapper builds verified consistent?
27. Do rollback/release strategies exist per OS/arch?
28. Does artifact naming distinguish target + build type?
29. Has the team evaluated whether Gradle native plugins vs CMake/SwiftPM better fit real requirements?
30. Is onboarding documentation provided for setting up each host OS?

## 22. Practice Exercises

**Exercise A — Distinguishing toolchains.** Explain why Java 17 and Gradle Wrapper are sufficient to run `./gradlew --version` yet insufficient to compile C++/Swift.

**Exercise B — C++ host.** Check `uname`/`where.exe`, GCC/Clang/MSVC, SDK, and runtime libraries. Write a setup checklist for a real Linux/Windows/macOS host.

**Exercise C — Building the C++ lab.** Create `cpp-native-lab` per Section 5, run `assembleDebug installDebug`, and confirm the executable prints `native-cpp=OK; total=55`.

**Exercise D — Direct compilation.** Compile the same C++ sources with `g++`/`clang++`/`cl` per host. Compare results with Gradle output and describe Gradle's role.

**Exercise E — C++ unit smoke.** Write and compile `sum_test.cpp` per Section 6, observe `cpp-unit-smoke=PASS`, and explain why `check` does not run this test automatically.

**Exercise F — `cpp-unit-test` plugin.** Integrate `cpp-unit-test` and a real framework in a copy. Prove `check` runs tests and fails when an assertion fails.

**Exercise G — Swift host.** Check `swiftc --version`, `PATH`, Xcode/Swift installation, and SDK. Why is a Swift Gradle app not equivalent to Windows `cpp-application`?

**Exercise H — Building the Swift lab.** Create `swift-native-lab`, run `assembleDebug`, find the binary, and confirm `native-swift=OK; total=55`.

**Exercise I — Direct Swift compiler.** Use `swiftc` to build the same `main.swift`, compare outputs, and describe cases where Gradle fails solely due to toolchain discovery.

**Exercise J — Swift XCTest.** Apply `xctest` in a copy, add appropriate tests, verify test reports and failures when assertions fail.

**Exercise K — Variants.** Compare `assembleDebug` with `assembleRelease`; inspect object/executable outputs and explain debug symbols/optimization.

**Exercise L — `targetMachines`.** Try declaring Linux `x86_64` and macOS `x86_64` in a Linux project. Explain why Gradle does not automatically install a macOS SDK or cross-linker.

**Exercise M — Linux/Windows ABI.** Explain why a Linux `x86_64` ELF cannot run on Windows `x86_64` merely by renaming its extension to `.exe`.

**Exercise N — Library.** Convert the sum code into a `cpp-library`, separating `src/main/public` and `headers`; build shared/static variants.

**Exercise O — API dependency.** A native library's public header depends on another library. Explain when to use `api` instead of `implementation`.

**Exercise P — Compiler flags.** Design task configuration using `-Wall` on GCC/Clang and `/W4` on MSVC without passing the wrong flag.

**Exercise Q — Shared library runtime.** Build an app consuming a `.so`/`.dylib`/`.dll`, and inspect loader paths and installed layout for deployment.

**Exercise R — Gradle cache.** Compare no-cache vs cache-hit runs. Why does `FROM-CACHE` not prove a native binary is safe?

**Exercise S — Java 17 verification.** Use `tools/NativeSmoke.java` to invoke the native C++/Swift binary, confirm `native-smoke=PASS`, and test behavior when expected stdout mismatches.

**Exercise T — CI matrix.** Design jobs for C++ Linux/Windows/macOS and Swift Linux/macOS; list compiler/SDK/setup/test/digest gates per job.

**Exercise U — Diagnosing linker errors.** Intentionally omit compiling/linking `sum.cpp` in a copy of the C++ lab. Why does a linker error differ from a missing `#include`?

**Exercise V — Security.** Design a remote cache policy where only trusted CI can PUSH and signing keys are never stored in artifacts.

**Exercise W — Migration.** If migrating from CMake/SwiftPM to Gradle, list the behaviors that must be preserved: source layout, dependency graph, variants, tests, packaging, and IDE integration.

**Exercise X — Release.** For a multi-target native app, define immutable artifact names/digests for Linux `x86_64`, macOS `arm64`, and Windows `x86_64`, and describe how to promote without rebuilding.

### Self-Check Questions

1. How do Gradle native plugins differ from the Java Application plugin at the compile step?
2. What is the plugin ID for creating a C++ executable?
3. What is the plugin ID for creating a Swift library?
4. Which host OSes does the Gradle Swift plugin support according to official docs?
5. On Windows, which tools are typically required for Gradle to build C++?
6. On macOS, why do Xcode/SDK/`xcode-select` affect compiler selection?
7. On Linux, how does Gradle discover GCC/Clang/Swift compilers?
8. Does `java.toolchain` automatically install `g++` or `swiftc`?
9. What is the conventional C++ source directory?
10. What is the conventional Swift source directory?
11. How do private C++ headers differ from public headers?
12. At which stage does `compileDebugCpp` differ from `linkDebug`?
13. How is `installDebug` helpful when an executable uses shared runtime libraries?
14. Which build type does `assemble` typically select by default?
15. Why doesn't `check` run tests automatically without a native test plugin?
16. What test components does `cpp-unit-test` still need to actually run assertions?
17. Which kind of tests does `xctest` run on macOS/Linux?
18. Does `targetMachines` automatically provide a Windows SDK on Linux?
19. Do OS and architecture cover all ABI/runtime constraints?
20. How do shared and static C++ libraries differ?
21. When should `api` dependencies be used if a public header exposes another library?
22. Why are compiler arguments for GCC and MSVC not identical?
23. Is a binary compiled with Clang guaranteed byte-identical to GCC?
24. How does the SwiftPM layout differ from the default Gradle Swift layout?
25. When `swiftc` works fine yet Gradle fails, what should you inspect?
26. When Gradle compilation passes yet the executable fails, which layer should you investigate?
27. Why does native CI need an OS/arch matrix?
28. Should an untrusted PR remote cache writer be allowed for release binaries?
29. What kind of test is Java `ProcessBuilder` in the lab, and how is it not JNI?
30. When should CMake/SwiftPM/Xcode be preferred over native Gradle plugins?

## 23. Official Documentation

- [Gradle — Building C++ Projects](https://docs.gradle.org/current/userguide/building_cpp_projects.html)
- [Gradle — C++ Application Plugin](https://docs.gradle.org/current/userguide/cpp_application_plugin.html)
- [Gradle — C++ Library Plugin](https://docs.gradle.org/current/userguide/cpp_library_plugin.html)
- [Gradle — C++ Unit Test Plugin](https://docs.gradle.org/current/userguide/cpp_unit_test_plugin.html)
- [Gradle — Testing C++ Projects](https://docs.gradle.org/current/userguide/cpp_testing.html)
- [Gradle — Building Swift Projects](https://docs.gradle.org/current/userguide/building_swift_projects.html)
- [Gradle — Swift Application Plugin](https://docs.gradle.org/current/userguide/swift_application_plugin.html)
- [Gradle — Swift Library Plugin](https://docs.gradle.org/current/userguide/swift_library_plugin.html)
- [Gradle — XCTest Plugin](https://docs.gradle.org/current/userguide/xctest_plugin.html)
- [Gradle — Testing Swift Projects](https://docs.gradle.org/current/userguide/swift_testing.html)
- [Gradle — Native Plugin Reference](https://docs.gradle.org/current/userguide/standard_plugins.html)
- [Gradle — Xcode IDE Plugin](https://docs.gradle.org/current/userguide/xcode_plugin.html)
- [Gradle — Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html)
- [Swift — Official Installation](https://www.swift.org/install/)

**Key takeaway:** Gradle provides modern plugins to build C++/Swift, yet Gradle **never replaces the host's compiler, linker, or SDK**. C++ uses GCC/Clang/Visual C++ depending on OS; the Gradle Swift plugin targets official Swift toolchains on macOS/Linux. `targetMachines` describes variants rather than inventing cross-compilers. Distinguish Gradle's JVM from native toolchains, run compile → link → native tests → runtime smoke tests on the right target, verify dependencies/ABI and the CI matrix. Treat a native release as ready only once the binary has been verified on its target environment and **that exact artifact** is deployed.