# Testing an App-Image on a Machine Without a Pre-Installed JDK

## 1. Purpose of the test

Development machines typically have `java`, `javac`, `jar`, `jpackage`, the `JAVA_HOME` environment variable, and many external libraries. Consequently, `java -jar app.jar` running on that machine **does not prove** the product can run on a user's machine that has no Java installed.

With an **app-image** created via `jpackage --type app-image`, the goal is to distribute the application alongside a **native launcher** and a suitable **Java runtime image**. Users run the OS launcher without having to install a JDK or JRE themselves. However, two verification levels must be distinguished:

1. **Smoke test on the build machine, temporarily hiding Java from `PATH` and clearing `JAVA_HOME`:** proves the launcher does not depend on a system `java` command in the tested environment. This can be automated, yet **does not turn a build machine into a truly clean machine**.
2. **Testing on a clean VM or physical machine with no JDK/JRE installed:** transfer the entire app-image there, start the launcher, verify the bundled runtime, and test app functionality. This is the final confirmation step for this lesson's requirement.

**Key point:** an `app-image` can carry a bundled Java runtime; it is **not a plain JAR**, **not an OS installer**, and **not automatically compatible across all OSes/CPUs**.

**Applicable versions:** `jpackage` was an incubating tool when introduced in Java 14, yet became a standard tool in **JDK 16** (JEP 392). This lesson uses stable syntax from JDK **17+**, without teaching incubating module calls or legacy commands.

## 2. Why doesn't an app-image need a system JDK?

`jpackage` generates an image consisting of mutually supporting components:

```text
Windows (overview):
CleanLaunch/
  CleanLaunch.exe     <- native launcher
  app/                <- JAR and launcher configuration
  runtime/            <- bundled Java runtime image

Linux (overview):
CleanLaunch/
  bin/                <- launcher
  lib/
    app/              <- JAR and resources
    runtime/          <- Java runtime image

macOS (overview):
CleanLaunch.app/
  Contents/
    MacOS/            <- launcher
    app/              <- JAR/resources
    runtime/          <- Java runtime image
```

Internal details may vary by JDK/OS; this is an illustrative diagram, not a guarantee of every file. When a separate `--runtime-image` is not supplied, `jpackage` typically uses `jlink` to create a runtime from the JDK running the tool. That runtime contains the JVM and required Java modules per the image-creation strategy.

**Do not copy `CleanLaunch.exe` alone or only the `.jar` file**. The launcher depends on the application directory tree, runtime, and accompanying files. If creating a ZIP archive to transfer across machines, compress/copy the **entire app-image** and extract while preserving structure.

Distinguishing artifacts:

| Artifact | Main components | How to start on a clean machine |
| --- | --- | --- |
| `app.jar` | Bytecode and Java resources | Usually needs `java -jar app.jar` from an existing Java runtime |
| `app-image` | Native launcher + JARs/modules + runtime | Run the app-image's native launcher; no system `java` command needed |
| `native installer` | OS installer package, typically installing both app-image/runtime | Run the installer and then open the application |

An `app-image` can be run directly or used as input to an installer creation step. Testing an `app-image` **does not replace** testing install/upgrade/uninstall if the final deliverable is an installer.

## 3. Prerequisites and platform boundaries

The **build** machine requires a JDK with `javac`, `jar`, and `jpackage`. The **target** machine only requires an OS and system software compatible with the built app-image; the JVM is already inside the image.

| Factor | Requirement on build machine | Requirement on test machine |
| --- | --- | --- |
| JDK | Needed for compiling and packaging | No separate install needed if runtime is bundled |
| OS | Run `jpackage` on the exact target OS | Same OS family as the built image |
| CPU | JDK/runtime and native libraries matching target architecture | Architecture capable of executing that image |
| Java runtime | Created by `jpackage` or passed via `--runtime-image` | Present inside the complete app-image |
| Non-Java libraries | Built/copied for the target OS | OS/app native dependencies must exist |
| Resources | Included in JAR/app-image | Must load properly after transfer to a clean machine |

**No direct cross-platform packaging**: a Windows image cannot be transferred intact to Linux/macOS to run. If releasing for Windows x64, Linux x64, and macOS ARM64, build and test each corresponding image on a supported packaging environment.

On the build machine, check:

```bash
java -version
javac -version
jpackage --version
jpackage --help
```

`jpackage --help` output depends on the OS/JDK; it lists available package types and options, such as `--win-console` applying only on Windows. You do not need `msi`/`dmg` packages just to verify an `app-image`.

## 4. Java 17+ test program with a resource

This example uses **Windows and PowerShell**. The app includes a resource file inside its JAR, accepts a command-line argument, and verifies the JVM is running from inside the image's runtime structure.

**File `src/demo/Main.java`:**

```java
package demo;

import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Objects;

public class Main {
    public static void main(String[] args) throws Exception {
        String message;
        try (InputStream input = Objects.requireNonNull(
                Main.class.getResourceAsStream("/message.txt"),
                "message.txt")) {
            message = new String(input.readAllBytes(),
                    StandardCharsets.UTF_8).strip();
        }

        Path javaHome = Path.of(System.getProperty("java.home"))
                .toAbsolutePath().normalize();
        System.out.println("MESSAGE=" + message);
        System.out.println("ARGS=" + String.join(",", args));
        System.out.println("RUNTIME_INSIDE_IMAGE=" +
                (javaHome.toString().contains("CleanLaunch")
                        && javaHome.endsWith("runtime")));
        System.out.println("MODULES_PRESENT=" +
                Files.isRegularFile(javaHome.resolve("lib")
                        .resolve("modules")));
        System.out.println("JAVA_17_PLUS=" +
                (Runtime.version().feature() >= 17));
    }
}
```

Also create resource **`classes/message.txt`** containing:

```text
hello-from-resource
```

The chosen checks are intentional:

- `MESSAGE`: verifies the resource was packaged into the JAR and loaded via classpath, not relying on IDE source paths.
- `ARGS`: verifies the launcher passes the `smoke` argument to `main(String[])`.
- `RUNTIME_INSIDE_IMAGE`: checks **specifically for the `CleanLaunch` image name in the Windows example**, not a universal directory-name API for every application.
- `MODULES_PRESENT`: checks that the Java modules file exists in the launched runtime.
- `JAVA_17_PLUS`: checks that the actual runtime has a feature version of 17 or higher.

The code above does **not** invoke shell commands `java` or `javac` at runtime, and needs no libraries outside Java SE.

## 5. Compiling and creating the app-image

In the project directory containing `src/demo/Main.java`, run in PowerShell:

```powershell
New-Item -ItemType Directory -Force classes, input, out | Out-Null

javac --release 17 -encoding UTF-8 -d classes src/demo/Main.java

[System.IO.File]::WriteAllText(
    (Join-Path (Resolve-Path classes).Path "message.txt"),
    "hello-from-resource",
    (New-Object System.Text.UTF8Encoding($false))
)

jar --create --file input/demo.jar --main-class demo.Main -C classes .

jpackage --type app-image --name CleanLaunch --input input --main-jar demo.jar --main-class demo.Main --app-version 1.0 --dest out --win-console
```

**Note:** `--win-console` makes stdout visible for CLI apps on Windows; do not apply it on macOS/Linux. During JAR creation, `-C classes .` packages both compiled classes and `message.txt` inside `classes`.

Check `$LASTEXITCODE` after `javac`, `jar`, and `jpackage` in CI; PowerShell does not stop an entire script by default when a native executable fails. If an old image already exists, output to a fresh clean build directory rather than overwriting uncontrolledly.

With a suitable JDK and Windows toolchain, the result is:

```text
out/
  CleanLaunch/
    CleanLaunch.exe
    app/
    runtime/
```

WiX is not required just to create `--type app-image` for this test; tools for building `msi`/`exe` installers are a separate step. If a real app uses external dependencies, ensure those JARs/libraries/resources are properly passed to `jpackage`, not merely present on the build machine.

### Testing on the build machine before hiding Java

```powershell
.\out\CleanLaunch\CleanLaunch.exe smoke
```

Expected program output:

```text
MESSAGE=hello-from-resource
ARGS=smoke
RUNTIME_INSIDE_IMAGE=true
MODULES_PRESENT=true
JAVA_17_PLUS=true
```

If `java.home` does not actually sit inside `CleanLaunch\runtime`, inspect the image layout and launch method. Do not treat having a JDK on `PATH` as proof the launcher used the system JDK; inspect the actual executing runtime.

## 6. Level A — testing with no Java commands on PATH

The following PowerShell snippet temporarily narrows `PATH` in the **current shell session** and removes `JAVA_HOME` **for the scope of the test**. It does not uninstall the JDK, does not alter system-wide Environment Variables, and uses a `finally` block to restore initial settings.

Resolve the absolute path to the launcher **before** changing `PATH`:

```powershell
$launcher = (Resolve-Path .\out\CleanLaunch\CleanLaunch.exe).Path
$oldPath = $env:PATH
$oldJavaHome = $env:JAVA_HOME

try {
    $env:PATH = "$env:SystemRoot\System32;$env:SystemRoot"
    Remove-Item Env:JAVA_HOME -ErrorAction SilentlyContinue

    Write-Output ("JAVA_ON_PATH=" +
        [bool](Get-Command java -ErrorAction SilentlyContinue))
    Write-Output ("JAVAC_ON_PATH=" +
        [bool](Get-Command javac -ErrorAction SilentlyContinue))
    Write-Output ("JAVA_HOME_SET=" + [bool]$env:JAVA_HOME)

    & $launcher smoke
    if ($LASTEXITCODE -ne 0) {
        throw "Packaged launcher failed with exit code $LASTEXITCODE"
    }
}
finally {
    $env:PATH = $oldPath
    if ($null -eq $oldJavaHome) {
        Remove-Item Env:JAVA_HOME -ErrorAction SilentlyContinue
    } else {
        $env:JAVA_HOME = $oldJavaHome
    }
}
```

**Verified stdout** when building the image on Windows with JDK 24 and compiling source with `--release 17`:

```text
JAVA_ON_PATH=False
JAVAC_ON_PATH=False
JAVA_HOME_SET=False
MESSAGE=hello-from-resource
ARGS=smoke
RUNTIME_INSIDE_IMAGE=true
MODULES_PRESENT=true
JAVA_17_PLUS=true
```

Reading the results accurately:

1. The first three lines prove that in this test session no `java`/`javac` command is found via `PATH` and `JAVA_HOME` is unset.
2. The next five lines confirm the **image's launcher still runs successfully**, reads the resource, receives arguments, and uses the image's runtime.
3. This **does not prove the JDK was uninstalled from disk**: this is a test of **independence from Java on PATH**, not an absolute clean-machine test.
4. `RUNTIME_INSIDE_IMAGE=true` was written for the example's file layout; when changing the app name or OS, adapt the path check accordingly.

**Do not uninstall/reinstall the system JDK to perform a smoke test.** Using a clearly scoped subprocess/shell environment as shown is sufficient for Level A.

## 7. Level B — testing on an actual VM or machine without Java installed

To strictly satisfy "**a machine without a pre-installed JDK**", you need an execution environment independent of the build machine:

1. **Prepare a clean VM** with a Windows version and CPU architecture within the app's supported range. Record OS version, OS build, and architecture.
2. **Verify the machine's Java state.** Confirm no system JDK/JRE is installed; `java -version` and `javac -version` not being found on `PATH` is only one check, not the sole proof.
3. **Transfer the entire `out\CleanLaunch` directory** via ZIP, file share, or CI artifact. When extracting, preserve `CleanLaunch.exe`, `app`, `runtime`, and auxiliary files.
4. **Start the native launcher:** from a PowerShell terminal on the test machine, stand in the parent directory of `CleanLaunch` and run `.\CleanLaunch\CleanLaunch.exe smoke`.
5. **Verify the runtime environment:** with the example, check `MESSAGE`, `ARGS`, `RUNTIME_INSIDE_IMAGE`, `MODULES_PRESENT`, and `JAVA_17_PLUS`; for real apps, also confirm `java.home` belongs to the image rather than a machine-installed JDK.
6. **Test real features:** open screens, read/write data, process files, call APIs, print, JDBC, UI/fonts, native libraries, networking, and related workflows if present.
7. **Test failure conditions:** no write access in the app install folder, different user profile, paths with spaces, environment without an IDE, external libraries, or restricted networking as applicable.
8. **Record results and VM snapshot:** save app version, JDK used for packaging, OS/CPU, stdout/stderr, exit code, logs, and reproduction steps for any bugs.
9. **Repeat across supported environments:** one clean Windows build does not cover every Windows or Linux/macOS version. Choose a representative matrix per support policy.

**Sample command on a clean Windows machine** (assuming `CleanLaunch` was copied over):

```powershell
.\CleanLaunch\CleanLaunch.exe smoke
$LASTEXITCODE
```

GUI application launchers may not attach a console. In that case, inspect the UI and logs instead of relying solely on stdout.

**Practical limitation stated explicitly:** the test executed in this lesson completed **Level A** on a machine with a JDK while hiding `java`/`javac` from `PATH`. **Level B on a truly clean machine/VM was not executed** in this example; never use Level A results to claim full Level B verification.

## 8. Testing on Linux and macOS

The principle stays the same: package on the **exact OS/CPU**, then run the launcher on a clean machine of that platform.

### Linux

On a Linux build machine with a JDK, after creating `input/demo.jar`:

```bash
jpackage --type app-image --name CleanLaunch \
  --input input --main-jar demo.jar --main-class demo.Main \
  --app-version 1.0 --dest out
```

The Linux image structure normally places the launcher at:

```bash
./out/CleanLaunch/bin/CleanLaunch smoke
```

The Linux command is shown as guidance and was **not executed during the Windows test run**. On a clean Linux VM, use `command -v java`/`command -v javac` to check system commands, run the launcher, and confirm the active runtime resides inside the image. You must also verify native libraries like `glibc` and dependencies required by the application.

### macOS

On a macOS build machine, build the image with `jpackage --type app-image` similarly. The launcher is typically located at:

```bash
./out/CleanLaunch.app/Contents/MacOS/CleanLaunch smoke
```

For GUI applications, also test launching via Finder. Code signing, notarization, quarantine, and Gatekeeper can affect opening downloaded apps; that is **separate** from the question "does a system JDK need to be installed?". Also verify the corresponding Intel/Apple Silicon architecture.

**Note:** Do not transfer a Windows image wholesale to Linux/macOS. Java bytecode can be reused, yet the native launcher and runtime image were generated for the origin platform.

## 9. Checking the actual runtime: do not confuse `--release` with the bundled runtime

In the example, the code was compiled with:

```bash
javac --release 17 ...
```

However, `jpackage` was run with **JDK 24**. Thus the application can run on a Java 24 runtime and still print `JAVA_17_PLUS=true`. That is expected because `--release 17` only restricts APIs and bytecode at compile time.

To inspect the runtime actually in use:

```java
String home = System.getProperty("java.home");
int feature = Runtime.version().feature();
System.out.println(home);
System.out.println(feature);
```

This is a snippet to place inside a method, not a standalone program. In an `app-image`, `java.home` must point to the bundled runtime. If you need a **pinned runtime version**, use that exact JDK for packaging or supply a runtime built with `jlink`:

```bash
jpackage --type app-image --name CleanLaunch \
  --input input --main-jar demo.jar --main-class demo.Main \
  --runtime-image path/to/runtime-image --dest out
```

This is only a **command template**, because `path/to/runtime-image` must be replaced with a real runtime. That runtime must match OS/CPU, Java version, and all required modules. Using a custom runtime missing `java.sql`, `java.desktop`, or another module can cause app features to fail on a clean machine even if the startup screen runs fine.

You can run initial static dependency analysis with:

```bash
jdeps --print-module-deps input/demo.jar
```

However, `jdeps` does not automatically detect dependencies loaded dynamically via reflection, service providers, or JNI. Testing **real features** remains mandatory.

**Current note:** starting in JDK 25, runtimes created by `jpackage` no longer automatically include service bindings as in some earlier releases. For apps using `ServiceLoader`, check provider modules in the runtime; when needed, configure `--jlink-options --bind-services` per the corresponding JDK documentation.

## 10. Common errors on machines without a JDK

| Symptom | Likely cause | Resolution |
| --- | --- | --- |
| Only the launcher exists, app won't open | Missing `runtime`/`app` directories during copy | Distribute the **entire** app-image |
| `java -jar` fails on a clean VM | Machine lacks `java` command/JRE | Run the image's native launcher |
| `NoClassDefFoundError` or `ClassNotFoundException` | Missing JAR/dependency/module in runtime | Check `--input`, JARs, `jlink`, and needed modules |
| `UnsatisfiedLinkError` | Incompatible or missing DLL/`.so`/`.dylib` | Bundle native libraries matching OS/CPU |
| Missing config/template | Code relies on IDE folders, file missing from JAR | Read resources via classpath/designed paths |
| Cannot write data | Image/install directory lacks write permissions | Use an OS-appropriate user data directory |
| App invokes `java` in a subprocess and fails | Logic expects `java` from `PATH` instead of bundled runtime | Redesign subprocess or use the bundled runtime path |
| App needs `javac` yet runtime lacks it | App is actually a compilation tool | Bundle the compiler/tool or change design |
| GUI shows no stdout | Windows launcher does not open a console | Use `--win-console` for CLI; check logs/UI for GUI |
| Works on dev machine, fails on VM | Missing OS dependency, native lib, network, font, credentials | Audit environment and test by feature |
| Launcher fails on ARM64 | Image built for incompatible architecture | Build/test separately for the target architecture |

### When an application genuinely needs a JDK

Most Java applications only need a Java runtime, yet **not all**. An IDE, compiler service, build tool, or product invoking `javax.tools.ToolProvider.getSystemJavaCompiler()` may require compiler modules/tools or JDK tools. A minimal runtime built by `jlink` might not contain those components.

Therefore distinguish "**a typical Java app running without a separately installed JDK**" from "**an app needing no compiler features whatsoever**". For products that truly must compile code, package the needed modules/tools or revise product requirements — do not force users to install a JDK and claim the image is self-contained.

## 11. Pre-release QA plan

| Criterion | Result to verify |
| --- | --- |
| Build JAR | Main class, resources, and dependencies complete |
| Create image | `jpackage --type app-image` succeeds on target OS/CPU |
| Launcher | Native launcher file exists and runs |
| Runtime | `java.home` points inside the image; needed modules are present |
| No reliance on Java on PATH | `java`/`javac` absent from `PATH`, launcher still runs |
| Actual clean machine | Runs on a VM/host with no system JDK/JRE installed |
| Arguments and resources | Loads resources, receives arguments, processes data accurately |
| Business features | Key scenarios and expected error cases are verified |
| Native libraries | All DLLs/so/dylibs present and system-compatible |
| Permissions | Does not require unnecessary administrator privileges |
| Installer release | If applicable, test install/upgrade/uninstall separately |
| Logs and version | Able to trace environment, errors, and runtime version |

Beyond basic functionality, re-run after moving the image to a **different directory**, changing the working directory, logging in as a standard user, using paths with spaces or Unicode, and testing supported OS versions.

Do not report `Level B PASS` merely because Level A succeeded, nor treat opening a splash screen once as proof the entire application works properly.

## 12. CI/CD: where to verify independence from system Java?

For cross-platform applications, you can build/test the shared JAR once, then build the app-image **separately on each runner**:

```text
Java source -> JAR/tests
                  |
          +-------+-------+
          |       |       |
       Windows  Linux   macOS
        runner  runner  runner
          |       |       |
       jpackage app-image
          |       |       |
       Smoke native launcher
       without Java on PATH
          |       |       |
       Clean VM/host testing
          |       |       |
         Release artifacts
```

**Do not try to build a Windows image and ship it as a Linux image.** If supporting both x64 and ARM64, manage corresponding runtimes and native libraries. Once the image is verified to work, if building native installers, add jobs testing **install, upgrade, and uninstall**.

In CI, record: commit hash, app version, JDK used for `jpackage`, runner OS/CPU, build commands, artifact checksums, launch results, and logs. Passwords, tokens, signing keys, and private configs must not be packaged into the image or public logs.

## 13. Self-check

**Q1.** Why is `java -jar app.jar` running on a dev laptop insufficient to confirm an app-image is self-contained?

**Answer:** That command uses the system runtime on the laptop; it has not run the native launcher or proved the runtime/dependencies are inside the image.

**Q2.** After temporarily hiding `java` and `javac` from `PATH`, the launcher runs fine. Does that satisfy "a machine without a pre-installed JDK"?

**Answer:** Not completely. That is a **Level A PASS**. You must test on a machine/VM with no Java installed to conclude a **Level B PASS**.

**Q3.** When transferring the app to a VM, can you copy only `CleanLaunch.exe`?

**Answer:** No. You must copy the entire app-image tree, including the runtime and application files.

**Q4.** Why can `javac --release 17` and `Runtime.version().feature() == 24` both be true?

**Answer:** `--release` controls bytecode/APIs at compile time; the image can be built from JDK 24, so the actual runtime is 24.

**Q5.** An app needs no system JDK yet still hits `UnsatisfiedLinkError`. Is that a contradiction?

**Answer:** No. The bundled Java runtime does not guarantee every native library or OS dependency required by the app.

**Q6.** Why test a resource-reading feature inside the image?

**Answer:** Because in an IDE a resource may sit in the source folder without being packaged into the JAR; a self-contained image must load it from the distributed artifacts.

**Remember:** `jpackage --type app-image` lets you package an application with a **bundled Java runtime**, runnable when the user's machine has no separate JDK/JRE installed. To prove it, test the native launcher in an environment **without Java on PATH**, and repeat on a **truly clean machine** matching the target OS/architecture. Check native libraries, resources, modules, and business features—not merely that the launcher exists.

### Current official references

- [JEP 392 — Packaging Tool, standard since JDK 16](https://openjdk.org/jeps/392)
- [Oracle JDK 25 — Packaging Overview and Java Runtime Requirements](https://docs.oracle.com/en/java/javase/25/jpackage/packaging-overview.html)
- [Oracle JDK 25 — jpackage Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jpackage.html)
- [Oracle JDK 25 — Basic Packaging](https://docs.oracle.com/en/java/javase/25/jpackage/basic-packaging.html)
- [Oracle JDK 21 — jpackage Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jpackage.html)
