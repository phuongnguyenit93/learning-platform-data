# Building a Java App-Image and Testing the Installer on a Target Machine

## 1. Practice Objectives and Scope of Results

This hands-on exercise walks from **Java source code** to a **JAR**, then creates an **app-image with a bundled Java runtime**, and finally produces an **OS-specific native installer** along with an end-user test plan on a target machine. This is a comprehensive exercise: you must test building, launching, installing, and uninstalling, rather than stopping once the packaging command succeeds without errors.

After completing this lesson, you will know how to:

1. Compile and package a JAR with a `main` entry point and resources genuinely embedded in the artifact.
2. Use `jpackage --type app-image` to build a native launcher and bundled Java runtime.
3. Run the launcher when `java` and `javac` are absent from `PATH`, without mistaking that for a truly clean machine.
4. Build `msi`/`exe` installers on Windows, `deb`/`rpm` on Linux, or `pkg`/`dmg` on macOS using each platform's toolchain.
5. Transfer the installer to a target VM/machine and test **fresh install → launch → functionality → upgrade (if applicable) → uninstall**.
6. Produce an honest PASS/FAIL/NOT RUN test report, separating verified evidence from unexecuted steps.

**Current versions:** `jpackage` appeared in incubating status in Java 14, and **became a standard tool in JDK 16** (JEP 392). This lesson uses **JDK 17+**, without teaching the old Java 14 incubator module or preview flags. The primary example was verified using OpenJDK 24 on Windows compiling code with `--release 17`. Linux, macOS, and clean-VM installation steps are deployment guides for those respective platforms, not steps executed in that Windows environment.

## 2. Distinguishing JAR, App-Image, and Installer

| Output | Main contents | How it launches | What it verifies |
| --- | --- | --- | --- |
| `app.jar` | Java classes, manifest, resources, and required JAR dependencies | `java -jar app.jar` with a system Java runtime | Java code and JAR structure |
| `app-image` | Native launcher + application files + Java runtime image | Run the OS launcher | Self-contained runtime, no system `java` needed |
| Native installer | OS-specific package usually wrapping an app-image | Install via OS, then launch installed app | Distribution behavior, permissions, shortcuts, upgrade, uninstall |

General layout of an app-image:

```text
Windows:
PackageSmoke/
  PackageSmoke.exe
  app/
    app.jar
    PackageSmoke.cfg
  runtime/
    lib/
      modules

Linux:
PackageSmoke/
  bin/
    PackageSmoke
  lib/
    app/
      app.jar
    runtime/

macOS:
PackageSmoke.app/
  Contents/
    MacOS/
      PackageSmoke
    app/
      app.jar
    runtime/
```

Internal file locations may vary across JDK versions; the diagram is illustrative. **Never copy only the `.exe` or `.jar` alone** when distributing an app-image. The launcher depends on the bundled runtime and sibling files in the directory tree.

Unless `--runtime-image` is supplied, `jpackage` invokes `jlink` to create a runtime from the packaging JDK. Consequently, users normally **do not need a separate JDK/JRE installed**, though the app still runs on a JVM **inside the package**. The embedded Java runtime does not necessarily contain `javac` or full developer tools.

**A working app-image alone does not prove the installer works:** MSI/EXE/DEB/RPM/PKG/DMG add installation policies, system permissions, shortcuts, code signing, upgrades, and uninstalls. Each phase has its own QA criteria.

## 3. OS and Toolchain Prerequisites

### Build machine

The build machine needs a JDK with `javac`, `jar`, and `jpackage` plus the application files. For **native installers**, compatible packaging tools are also required:

| Build OS | Package formats | Key prerequisites |
| --- | --- | --- |
| Windows | `app-image`, `msi`, `exe` | JDK, plus **compatible WiX** for MSI/EXE |
| Linux | `app-image`, `deb`, `rpm` | JDK and distro packaging toolchain, potentially `fakeroot` or `rpm-build` |
| macOS | `app-image`, `pkg`, `dmg` | JDK, macOS tools; signing/notarization per release workflow |

Verify on the build machine:

```powershell
java -version
javac -version
jar --version
jpackage --version
jpackage --help
```

These commands can run in Windows PowerShell. `jpackage --help` confirms options supported by the installed JDK. Options starting with `--win-` are Windows-only, while `--mac-`/`--linux-` apply only to their respective platforms.

**Do not use a Windows host to directly build native Linux/macOS packages.** Java bytecode is portable, while launchers and runtime images are native; each OS and CPU architecture needs its own matching package.

### Target machine

The target machine needs a compatible OS/CPU, required OS native libraries, and suitable install/launch permissions. It does not need a separate JDK if the image bundles a complete runtime. However, it may still require graphics drivers, GUI libraries, C runtimes, fonts, network access, or external services depending on the application.

Separate two testing tiers clearly:

- **Tier A – on the build machine:** temporarily remove `java`/`javac` from `PATH` and unset `JAVA_HOME`; invoke the launcher via its absolute path. The JDK still exists on disk.
- **Tier B – truly clean machine:** copy the installer to a VM/host with no pre-installed system JDK/JRE, install it, and run it exactly as an end user would.

Only **Tier B** fully satisfies "testing the installer on a target machine".

## 4. Sample Project `PackageSmoke`

The example is a Java SE CLI program requiring no Maven or Gradle. It performs observable checks:

- The argument must be exactly `smoke`.
- Resource `message.txt` must be loaded from the **classpath inside the JAR**.
- The active Java runtime has feature version 17 or higher.
- `java.home` resolves to a directory named `runtime` containing the `modules` file matching the example image layout.
- The app can create, write, read, and delete a **user temp file**, instead of writing into the install directory.

Source structure:

```text
package-smoke/
  src/
    demo/
      Main.java
  classes/           (generated on compile)
  input/
    app.jar          (generated on JAR packaging)
  out/
    image/
    installers/
```

### Complete `src/demo/Main.java`

```java
package demo;

import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class Main {
    public static void main(String[] args) throws Exception {
        if (args.length != 1 || !"smoke".equals(args[0])) {
            throw new IllegalArgumentException("Expected argument: smoke");
        }

        String message;
        try (InputStream stream =
                Main.class.getResourceAsStream("/message.txt")) {
            if (stream == null) {
                throw new IllegalStateException("Missing bundled resource");
            }
            message = new String(stream.readAllBytes(),
                    StandardCharsets.UTF_8).strip();
        }

        Path runtime = Path.of(System.getProperty("java.home"))
                .toAbsolutePath().normalize();

        Path temp = Files.createTempFile("package-smoke-", ".txt");
        boolean tempIoOk;
        try {
            Files.writeString(temp, "ok", StandardCharsets.UTF_8);
            tempIoOk = "ok".equals(
                    Files.readString(temp, StandardCharsets.UTF_8));
        } finally {
            Files.deleteIfExists(temp);
        }

        System.out.println("APP_ID=PackageSmoke");
        System.out.println("RESOURCE=" + message);
        System.out.println("ARG=" + args[0]);
        System.out.println("JAVA_17_PLUS=" +
                (Runtime.version().feature() >= 17));
        System.out.println("RUNTIME_DIR_NAME=" + runtime.getFileName());
        System.out.println("RUNTIME_MODULES=" + Files.isRegularFile(
                runtime.resolve("lib").resolve("modules")));
        System.out.println("TEMP_WRITE_READ=" + tempIoOk);
        System.out.println("SMOKE_RESULT=PASS");
    }
}
```

The program never invokes system `java` or `javac` at runtime. `Main.class.getResourceAsStream("/message.txt")` loads the resource from the classpath without depending on the build machine's `src` path.

**Limitation:** `RUNTIME_DIR_NAME=runtime` and `RUNTIME_MODULES=true` are smoke-test signals. To prove conclusively that the runtime resides inside the installed application, compare the **absolute path of `java.home`** against the installation directory on the target machine. Two boolean/directory-name lines do not replace full dependency verification.

## 5. Step 1: Compile and Package the JAR on Windows

Place `Main.java` at the exact path above. Open **PowerShell** in the project directory and run:

```powershell
New-Item -ItemType Directory -Force -Path src\demo,classes,input,out\image,out\installers | Out-Null

javac --release 17 -encoding UTF-8 -d classes src\demo\Main.java
if ($LASTEXITCODE -ne 0) { throw "javac failed" }
```

Create `message.txt` inside the compiled classes directory using UTF-8 without BOM:

```powershell
[System.IO.File]::WriteAllText(
    (Join-Path (Resolve-Path classes).Path "message.txt"),
    "hello-from-package",
    (New-Object System.Text.UTF8Encoding($false))
)
```

Package the JAR with manifest `Main-Class: demo.Main`:

```powershell
jar --create --file input\app.jar --main-class demo.Main -C classes .
if ($LASTEXITCODE -ne 0) { throw "jar failed" }

jar --list --file input\app.jar
java -jar input\app.jar smoke
if ($LASTEXITCODE -ne 0) { throw "JAR smoke test failed" }
```

`-C classes .` includes **both classes and resources** in the JAR. If you build the JAR solely from `.class` files and omit `message.txt`, the program may work in an IDE yet fail once distributed.

At this stage, `java -jar` **does not yet prove users need no separate Java installation**, because it uses the build host's runtime. The goal here is confirming the JAR is valid before native packaging.

## 6. Step 2: Create and Test the `app-image`

On Windows, create the app-image:

```powershell
jpackage --type app-image --name PackageSmoke --input input --main-jar app.jar --main-class demo.Main --app-version 1.0.0 --dest out\image --win-console
if ($LASTEXITCODE -ne 0) { throw "app-image creation failed" }
```

Explanation:

| Option | Meaning |
| --- | --- |
| `--type app-image` | Creates only an image, not an installer |
| `--name PackageSmoke` | Application and launcher name |
| `--input input` | Directory containing files to package |
| `--main-jar app.jar` | Main JAR relative to the input directory |
| `--main-class demo.Main` | Entry point |
| `--app-version 1.0.0` | Version metadata |
| `--dest out\image` | Output directory for the image |
| `--win-console` | Creates a Windows console launcher, suitable for CLI demos |

**`--win-console` is Windows-only**. GUI applications generally omit the console and verify behavior through UI/logs.

Launcher path for the example:

```text
out\image\PackageSmoke\PackageSmoke.exe
```

Run the native launcher:

```powershell
.\out\image\PackageSmoke\PackageSmoke.exe smoke
if ($LASTEXITCODE -ne 0) { throw "Image smoke failed" }
```

**Verified exact stdout** from the Windows image built with OpenJDK 24 and `--release 17` bytecode:

```text
APP_ID=PackageSmoke
RESOURCE=hello-from-package
ARG=smoke
JAVA_17_PLUS=true
RUNTIME_DIR_NAME=runtime
RUNTIME_MODULES=true
TEMP_WRITE_READ=true
SMOKE_RESULT=PASS
```

These eight lines are independent of build machine paths. The resource loaded, the argument passed, the runtime has its modules file, and temp file I/O succeeded. **Do not** conclude from these eight lines that an MSI installer works or that all product features are verified.

### Once the image runs, what else needs testing?

In real applications, test features relying on databases/JDBC, HTTP, GUI/fonts, printing, filesystem access, JNI libraries, and reflection. A tiny CLI app can run with a minimal runtime, whereas GUI/enterprise apps may miss modules or native dependencies that a simple smoke test never touches.

## 7. Step 3: Simulating a Machine Without Java on `PATH`

To catch cases where a launcher secretly delegates to system `java`, temporarily strip Java from `PATH` in **one PowerShell session** and unset `JAVA_HOME`. Resolve the absolute launcher path before modifying the environment:

```powershell
$launcher = (Resolve-Path .\out\image\PackageSmoke\PackageSmoke.exe).Path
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
        throw "Native launcher failed without Java on PATH"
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

**Actual verified stdout during the Windows check:**

```text
JAVA_ON_PATH=False
JAVAC_ON_PATH=False
JAVA_HOME_SET=False
APP_ID=PackageSmoke
RESOURCE=hello-from-package
ARG=smoke
JAVA_17_PLUS=true
RUNTIME_DIR_NAME=runtime
RUNTIME_MODULES=true
TEMP_WRITE_READ=true
SMOKE_RESULT=PASS
```

The first three lines prove `java`/`javac` were not found on `PATH` and `JAVA_HOME` was unset **in the test shell**. The remaining eight lines confirm the launcher still ran properly. The `finally` block restores the environment without uninstalling the system JDK.

**Accurate reporting:** "Smoke test without `java`/`javac` on `PATH`: PASS". **Do not** report "ran on a VM with no Java installed", because the build host still has a JDK on disk alongside OS files and native libraries that could assist execution.

## 8. Step 4: Building a Native Installer from the Tested Image

### Windows: MSI or EXE

Once the image passes, use `jpackage --app-image` to reuse the verified application tree when creating the installer. On Windows, you need a **WiX version compatible with your `jpackage`**. Tool names vary by version (`wix` or `candle`/`light`); check your WiX version and matching JDK documentation.

```powershell
jpackage --version
Get-Command wix,candle,light -ErrorAction SilentlyContinue
```

**Honest status from this lesson's test environment:** on Windows/OpenJDK 24, none of `wix`, `candle`, or `light` were **present on `PATH`** during verification. Therefore, **no MSI/EXE was built** and we do not claim "installer build PASS". Below is the command to run on a build host equipped with compatible WiX:

```powershell
jpackage --type msi --name PackageSmoke --app-image out\image\PackageSmoke --app-version 1.0.0 --dest out\installers --win-menu --win-shortcut
if ($LASTEXITCODE -ne 0) { throw "MSI creation failed" }

Get-ChildItem .\out\installers -Filter *.msi
```

This is a **guide command not successfully executed in the current test environment**, not a completed installer artifact.

- `--type msi` selects a Windows MSI.
- `--app-image` reuses the created and smoke-tested image.
- `--win-menu` and `--win-shortcut` request Start Menu and Desktop shortcuts.
- `--app-version` sets the product version metadata.
- `--dest` specifies the output directory for the MSI.

To build an EXE, run a **separate build** with `--type exe`, then test the EXE file and its own installation flow. Never assume EXE passes merely because MSI succeeded.

**Caution about "installer file exists":** producing a `.msi` file only verifies the packaging step. Installation on a real OS can still fail due to permissions, trust policies, native dependencies, OS/CPU mismatch, or installer settings.

### Why not build the installer straight from source/JAR and skip the image?

`jpackage` supports creating an installer directly from application inputs, yet the **image → smoke → installer** pipeline isolates failures cleanly:

1. If the JAR fails, fix the Java build step.
2. If the image fails, fix runtime/resource/launcher setup.
3. If the image runs yet the installer fails, focus on packaging toolchain and install configuration.
4. If the installer succeeds yet the app fails on target, focus on target environment, permissions, native dependencies, or user data paths.

Passing **`--app-image` from a smoke-tested artifact** reduces the chance of packaging different inputs than what you just tested, though the installer itself must still be tested separately.

## 9. Step 5: Testing on a Target Machine Without a Pre-Installed JDK

Use a **clean VM or dedicated host** matching the target OS and CPU architecture. Snapshots help reset cleanly between fresh install, upgrade, and uninstall tests.

### Preparing the target machine

1. Record the OS version, OS build, CPU architecture, and test user account.
2. Verify no system JDK/JRE is installed **per test environment criteria**. Not finding `Get-Command java` or `java -version` on `PATH` is **not sufficient proof** that Java isn't installed elsewhere; inspect installed applications/packages too.
3. Do not install an IDE, Maven/Gradle, or Java beforehand, which would mask installer dependencies.
4. Transfer **only the built installer** to the target machine, not source code or a JDK.
5. Verify the received file's SHA-256 against the build artifact and validate digital signature/publisher if release policy requires it.
6. Check required installation privileges: standard user vs. administrator, per-user vs. per-machine install.
7. Ensure a way to collect both installer logs and application logs if failures occur.

### Verifying checksums

On the build machine:

```powershell
Get-ChildItem .\out\installers -File | Get-FileHash -Algorithm SHA256
```

On the target machine, run `Get-FileHash -Algorithm SHA256` on the transferred file and **compare** against the trusted build value. Computing a hash on the target alone proves nothing about origin. SHA-256 detects byte differences; authenticating the publisher requires digital signatures and trusted distribution channels.

### Installing the package

For an MSI on a Windows VM, launch the MSI via UI or run `msiexec` with logging enabled. Assuming the generated filename matches:

```powershell
msiexec /i ".\PackageSmoke-1.0.0.msi" /L*v ".\install.log"
```

Exact output filenames can depend on metadata and JDK version; **confirm the exact filename with `Get-ChildItem` before running**. This is an illustrative command for the VM once you have actually built the MSI, **not a command executed on the Windows build host**.

Verify:

- The installer displays the expected product name, version, and publisher.
- Administrator elevation prompts are clear; do not require admin rights solely because app code writes data to the wrong directory.
- The installer actually installs the launcher, JAR/resources, and runtime.
- Shortcuts/Start Menu entries work if requested at build time.
- The OS registers the installed application with no missing installed files.
- Record exit codes and error logs rather than judging solely by a "Finish" dialog.

### Running the **installed** app on the target machine

Launch from the **installed directory**, not from `out\image` on the build host and not using `java -jar`. For the sample app, pass `smoke` and compare its 8 output lines against Step 6.

If the installed app has no console, verify via UI or logs, especially for GUI apps. Installation paths vary between MSI and EXE, privilege level, install type, and `--install-dir`; **never assume every machine uses `C:\Program Files\...`**.

To inspect the bundled runtime path, you can add to code or logs:

```java
System.out.println(Path.of(
        System.getProperty("java.home"))
        .toAbsolutePath().normalize());
```

This is an **illustrative snippet inside a method importing `Path`**, not part of the fixed 8-line stdout. On the target, verify this path lies inside the **installed application tree**, not pointing to another JDK/JRE on the host.

**Tier B PASS applies** only when the VM/host is confirmed free of system JDK/JRE per test criteria, the installer installs cleanly, and the launcher/features run from the installed location.

## 10. Step 6: Testing Permissions, Data Paths, Features, and Failure Cases

A real Java application is more complex than `PackageSmoke`. After checking the launcher, test these scenarios:

| Category | Test scenario | Expected outcome |
| --- | --- | --- |
| **Resources** | Load icons, templates, config files, fonts, bundled assets | Independent of project/IDE folders |
| **Java libraries** | Use DB drivers, JSON parsers, HTTP clients | No missing JARs or modules at runtime |
| **Native libraries** | JNI, media codecs, rendering, drivers | Matches OS/architecture, no `UnsatisfiedLinkError` |
| **Permissions** | Run as a non-admin standard user | Never writes illegally to install directory |
| **Paths** | Launch from different working directories, paths with spaces/Unicode | No broken relative-path assumptions |
| **Network** | Connect to environment-configured APIs/DBs | Clear diagnostics when offline or missing credentials |
| **UI** | Launch via shortcut, check DPI/fonts/themes | Do not mark PASS merely because a process exists |
| **Bad inputs** | Invalid args, missing files, permission denied | Actionable exit codes/logs |
| **Runtime** | Check `java.home` inside installed app, inspect modules | Never borrows system JDK |
| **Version** | Check About/version view after install | App/JDK metadata matches release |

A classic bug is writing files next to the `.exe`, which works on the build machine where the project folder is writable, then fails inside `Program Files` under a standard user. **User data** belongs in OS-appropriate user-data or temp directories; never modify app payloads or the bundled runtime inside the installed package.

Also test when **no Maven or IDE exists on the target** and no `src` folder exists. If the app works only when launched from the project root, it is not ready for standalone distribution.

## 11. Step 7: Upgrades and Uninstallation

### Testing upgrades

On a VM with `1.0.0` installed, test installing `1.0.1` packaged with the same product identity/versioning rules, and verify:

- The installer detects the existing product.
- It does not leave two parallel installations if replacement is intended.
- After upgrade, the launcher runs the updated version and runtime.
- User data is preserved, migrated, or removed according to **documented policy**.
- Shortcuts, file associations, services, and permissions remain intact.
- Mid-upgrade failures produce logs and clean handling/rollback.

Windows `jpackage` offers `--win-upgrade-uuid`. If used, **keep the upgrade identity stable** across related releases; never generate a fresh random UUID per release and expect the installer to recognize it as the same product. The `1.0.0` demo covers fresh install only and omits a fabricated identity.

### Testing uninstallation

Use the OS/package manager's uninstaller and verify:

1. The app disappears from the installed programs list as expected.
2. Package-owned payload, launcher, runtime, and shortcuts are cleaned up properly.
3. No orphaned registry entries, services, or file associations remain.
4. User data is not deleted contrary to policy.
5. Reinstalling cleanly after uninstall still works.
6. Logs, exit codes, and VM snapshots confirm uninstall completion.

**Do not assume "uninstall succeeded" just by deleting a folder.** On Windows MSI, the OS maintains product registration; on Linux, the package manager tracks ownership; on macOS, behavior differs between PKG and DMG.

If the application stores local state/databases, verify migrations and retention before marking upgrade/uninstall PASS. `PackageSmoke` stores no persistent state and cannot stand in for stateful apps.

## 12. Linux: Creating Images, DEB/RPM Packages, and Testing on Linux

On a Linux build host with a JDK and packaging tools, given `input/app.jar`, build the app-image:

```bash
mkdir -p out/image out/installers
jpackage --type app-image \
  --name PackageSmoke \
  --input input \
  --main-jar app.jar \
  --main-class demo.Main \
  --app-version 1.0.0 \
  --dest out/image
```

Run the Linux launcher:

```bash
./out/image/PackageSmoke/bin/PackageSmoke smoke
```

Build a DEB from that image:

```bash
jpackage --type deb \
  --name PackageSmoke \
  --app-image out/image/PackageSmoke \
  --app-version 1.0.0 \
  --dest out/installers
```

For RPM distros, use `--type rpm` on an appropriate host and ensure `rpm-build` is installed. Ubuntu/Debian may require `fakeroot` to build packages. Verify actual package names and dependencies from the generated file.

On the target Linux VM, inspect package metadata before installing via the distro's package manager; after installation, run the launcher from the **installed directory**, verify the runtime and features, and test upgrade/uninstall. `command -v java`/`command -v javac` checks `PATH`, not whether a runtime exists elsewhere on the OS.

**A Windows image will not run natively on Linux.** Java JARs can be reused; native launchers and runtime images must be built on Linux. `glibc`, GUI toolkits, system libraries, sandbox/container setups, and CPU architecture all affect compatibility. The Linux commands here are **guides**, not executed during the Windows test run.

## 13. macOS: App Bundles and PKG/DMG

On a Mac build host with a suitable JDK, create the app-image with `jpackage`, **without `--win-console`**:

```bash
mkdir -p out/image out/installers
jpackage --type app-image \
  --name PackageSmoke \
  --input input \
  --main-jar app.jar \
  --main-class demo.Main \
  --app-version 1.0.0 \
  --dest out/image
```

A macOS app-image is typically `out/image/PackageSmoke.app`. For CLI apps, test the launcher from Terminal:

```bash
./out/image/PackageSmoke.app/Contents/MacOS/PackageSmoke smoke
```

Build a PKG from the app-image:

```bash
jpackage --type pkg \
  --name PackageSmoke \
  --app-image out/image/PackageSmoke.app \
  --app-version 1.0.0 \
  --dest out/installers
```

For DMG distribution, use `--type dmg` and verify opening/copying behavior as designed. **PKG and DMG differ in installation mechanics**, so never mark one format PASS based on tests of the other.

For modern macOS distribution, check **code signing, notarization, Gatekeeper, quarantine attributes**, app permissions, user data paths, and Apple Silicon/Intel support. Launching from Terminal alone does not prove Finder, UI, and distribution checks succeed.

These macOS commands are **unexecuted illustrations** in this Windows-tested lesson; run them on an actual Mac and record separate results.

## 14. The Runtime Image Must Include All Required Modules and Libraries

Without `--runtime-image`, `jpackage` invokes `jlink` using the packaging JDK's module policies. Non-modular JARs resolve modules differently than modular apps; never assume every app needs only `java.base` just because a tiny CLI demo worked.

Inspect initial static dependencies:

```bash
jdeps --print-module-deps input/app.jar
```

**`jdeps` limitation:** it cannot detect every dependency loaded via reflection, `ServiceLoader`, JNI, or configuration-specific code paths. Real functional tests are mandatory.

On **JDK 25 and later**, Java packaging changed **service bindings**: images created by `jpackage` no longer automatically include all service bindings by default as in some earlier releases. Applications relying on service providers must verify module inclusion and consider `--jlink-options --bind-services` per version documentation. Never ship an untested minimal runtime image to production.

**Compiling with `--release 17` does not mean the image bundles Java 17.** Running `jpackage` from JDK 24 bundles a Java 24 runtime by default. Verify versions via `Runtime.version()` and `java.home` inside the installed app; record **build JDK**, **bytecode target**, and **bundled runtime JDK** in the release manifest.

Some apps genuinely require a compiler (e.g., IDEs, build agents, `ToolProvider.getSystemJavaCompiler()`). `jlink`-built runtimes omit full JDK tools by default, so such apps must explicitly package needed tools or adapt architecture. "No system JDK needed" holds only when everything the app needs is bundled inside the package.

## 15. Staged QA: PASS vs. NOT RUN

To prevent inaccurate reporting, track every item separately:

| QA item | PASS condition | Required evidence |
| --- | --- | --- |
| Compilation | `javac --release 17` succeeds | Exit code 0 and compiled classes |
| JAR packaging | Main class, resources, and manifest valid | `jar --list`, `java -jar` |
| App-image build | Launcher and runtime created | `jpackage` exit code, directory tree |
| App-image smoke | Launcher runs and prints expected output | Stdout, exit code 0 |
| PATH simulation | Launcher runs without `java`/`javac` found | Environment snapshot, stdout |
| Installer build | MSI/EXE/DEB/RPM/PKG/DMG actually produced | Build log, package file, checksum |
| File transfer | Target VM artifact matches build artifact | SHA-256 on both ends |
| Fresh install | OS installer installs cleanly | Install log and package inventory |
| No system JDK | Clean VM still runs installed app | VM baseline and `java.home` |
| Features | Resources, data paths, OS/native deps work | Functional tests |
| Upgrade | Clean version/state upgrade | Two-release test |
| Uninstall | Package files/shortcuts/registry/services cleaned per policy | Uninstall log/snapshot |
| Trust/signing | Package accepted under release policy | Signatures and OS security checks |

### Verified test report for this lesson's demo

```text
Application: PackageSmoke
Version: 1.0.0
Build host: Windows, OpenJDK 24
Compile target: javac --release 17
Java source/JAR: PASS
App-image build: PASS
App-image native launcher smoke: PASS
No-java/no-javac-on-PATH smoke: PASS
JAVA_HOME removed during smoke: PASS
WiX tools on PATH: NOT FOUND at test time
MSI/EXE installer build: NOT RUN
Install on actual clean target VM: NOT RUN
Upgrade/uninstall on target VM: NOT RUN
Linux/macOS package build and install: NOT RUN
```

**Never report "installer target PASS"** solely because the app-image build and native launcher smoke passed. Those are distinct pieces of evidence. Once VM tests are executed, record actual OS versions, architectures, checksums, user accounts, package names, logs, and exit codes before signing off.

## 16. Common Pitfalls During Practice

| Symptom | Likely cause | Resolution |
| --- | --- | --- |
| `java -jar` works, image launcher fails | Wrong `Main-Class`, missing resources/JARs, missing runtime/module | Inspect JAR manifest, inputs, `jpackage` options, launcher logs |
| Image works, MSI build fails | Missing or incompatible WiX | Install matching toolchain, check `jpackage --version` |
| Copied only launcher to VM and it fails | Missing `app`/`runtime` folders | Transfer **the entire image** or an installer |
| Target lacks `java` command | Expected on a JDK-free environment | Run the native launcher, not `java -jar` |
| `ClassNotFoundException`, `NoClassDefFoundError` | Missing JAR/module/dynamically loaded dependency | Verify full artifacts and real feature tests |
| `UnsatisfiedLinkError` | Missing or wrong-arch JNI/OS library | Verify DLL/so/dylib and target OS |
| Installer succeeds, app fails to write files | Writing into read-only install folder | Write to user data or temp directories |
| Shortcut fails to launch GUI | Working dir, permissions, missing config, signing | Launch via the actual shortcut and inspect app logs |
| App launches with no stdout visible | GUI launcher has no console | Check UI/log files instead of assuming failure |
| Upgrade leaves two entries installed | Mismatched product identity/version policy | Check upgrade UUID/identity and package metadata |
| Uninstall leaves shortcuts/services behind | Uninstaller does not own all created artifacts | Check package ownership and uninstall logs |
| macOS blocks opening app | Gatekeeper/quarantine/signing/notarization | Implement proper signing/trust per release pipeline |
| Tested on one OS, shipped to another | Native launchers/runtimes are non-portable | Build and test separately per OS/architecture |
| `--release 17` yet image contains runtime 24 | Compile target vs. packaging runtime differ | Record actual runtime version, test the image |

**Never work around packaging bugs by telling users to install a JDK** while still advertising zero system-Java dependencies. Fix missing dependencies or wrong policies and rebuild the image.

## 17. CI/CD Pipelines Should Split into Clear Gates

```text
Java source
    |
Compile + unit tests + package JAR
    |
    +-------------------+-------------------+
    |                   |                   |
Windows runner     Linux runner        macOS runner
    |                   |                   |
jpackage image     jpackage image      jpackage image
    |                   |                   |
Native smoke        Native smoke        Native smoke
    |                   |                   |
MSI/EXE build       DEB/RPM build        PKG/DMG build
    |                   |                   |
    +-------------------+-------------------+
                        |
            Clean VM / clean host QA
                        |
              Install + launch + logs
                        |
            Upgrade + uninstall checks
                        |
           Sign/distribute as required
```

Ordering between signing/notarization and packaging varies across operating systems, so pipelines must follow each platform's guidelines. Never modify files inside an already-signed app bundle and expect the signature to stay valid.

In every job, log JDK version, OS version, CPU architecture, artifact checksums, `jpackage` options, smoke output, and logs. On Windows, use `--win-console` for CLIs and appropriate UI/file logging for GUIs. Running an image on a developer laptop never replaces clean-VM QA.

Beyond installation, plan a strategy for **updating the embedded JVM**. Because an app-image carries its own runtime, OS-level Java updates on a user's machine **do not patch** this bundled runtime. Publishers must rebuild and redistribute updated packages when JDK security patches are needed.

## 18. Review Questions

**Question 1.** An app-image builds and runs on the Windows build host. Can we conclude the MSI installs cleanly on a clean VM?

**Answer:** No. We have image/launcher evidence only, not installer build or install evidence. You must build the actual MSI and install, run, and uninstall it on a target VM.

**Question 2.** After removing `java`/`javac` from `PATH` and unsetting `JAVA_HOME`, the launcher still prints `SMOKE_RESULT=PASS`. What does that prove?

**Answer:** That the launcher does not rely on those Java commands in **that shell session**. The build host still has a JDK on disk, so it does not prove a clean machine without Java works.

**Question 3.** Why must `message.txt` be bundled into the JAR instead of reading from `src/demo`?

**Answer:** Users do not have your project source directory. Resources must live inside packaged artifacts and load via the classpath.

**Question 4.** If you compile with `--release 17` and package with JDK 24, is the bundled runtime guaranteed to be Java 17?

**Answer:** No. When `jpackage` builds a runtime automatically, it derives it from the packaging JDK. `--release` constrains only compile-time bytecode and APIs.

**Question 5.** Why can an app with an embedded JVM still fail with `UnsatisfiedLinkError` on a target machine?

**Answer:** The Java runtime does not automatically bundle every native library, driver, or OS dependency needed by the app. Package and test specifically for each target OS and architecture.

**Question 6.** If uninstalling deletes the `.exe` yet the product stays listed in Installed Apps, can that pass?

**Answer:** No. Verify package manager uninstall behavior, registry/services/shortcuts, and user data policies—not just one file.

**Question 7.** Can `jpackage --type msi` run on Linux to directly build a Windows MSI?

**Answer:** Not via native tool support: each package format must be built on its matching OS platform. Reuse the Java code/JAR and run `jpackage` on a Windows runner.

**Question 8.** Why isn't a matching SHA-256 checksum a substitute for a publisher signature?

**Answer:** SHA-256 compares bytes against a trusted reference value, but does not independently authenticate who created the file. Public distribution requires dedicated signing and trust policies.

## 19. Final Checklist

**Inputs:** suitable JDK, JAR with classes/manifest/resources, explicit dependencies, defined version and target OS/architecture.

**Image:** `jpackage --type app-image` succeeds; launcher/runtime present; native launcher executed; stdout and exit code verified; tested in a shell lacking `java`/`javac` on `PATH`.

**Installer:** native packaging toolchain installed; right `msi`/`exe`/`deb`/`rpm`/`pkg`/`dmg` produced; metadata, checksums, signing policy, filename, and build logs checked.

**Target VM:** right OS/CPU; no separate JDK/JRE installed; installer executed, **installed** launcher invoked, embedded runtime and critical features verified; tested as standard user and verified user data paths.

**Lifecycle:** upgrade/uninstall flows tested, package-owned files and user data verified per policy; separate test evidence/reports archived per platform.

**Conclusion:** The verifiable pipeline is **Java source → JAR → app-image → native installer → install, run, upgrade, and uninstall on a clean target machine**. `jpackage` solves bundling a Java runtime with the app, but does not automatically guarantee OS dependencies, permissions, installation behavior, or user experience. Report **PASS** only for steps actually executed with verified evidence.

### References Still Applicable

- [JEP 392 — Packaging Tool, standard since JDK 16](https://openjdk.org/jeps/392).
- [Oracle JDK 25 — Packaging Overview: OS prerequisites, app-image, runtime](https://docs.oracle.com/en/java/javase/25/jpackage/packaging-overview.html).
- [Oracle JDK 25 — jpackage Command (MSI, EXE, DEB, RPM, DMG, PKG)](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jpackage.html).
- [Oracle JDK 25 — Basic Packaging](https://docs.oracle.com/en/java/javase/25/jpackage/basic-packaging.html).
- [Oracle JDK 21 — jpackage Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jpackage.html).
- [Java SE 21 — Files API for testing resources and files](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html).