# Testing Packaging with Target Platforms — Java jpackage

## 1. Problem and goals to achieve

A Java program can pass all unit tests and run well with `java -jar app.jar`, yet **fail after being packaged as an installable application**. The cause lies in the difference between Java code and the **artifact delivered to end users**:

- The native launcher fails to locate the main class, JARs, resources, or Java runtime.
- The app-image is built with a Java runtime missing required modules, providers, or native libraries.
- The build was created on an OS/CPU architecture incompatible with the user's machine.
- The installer has issues with dependencies, signing, permissions, shortcuts, file associations, services, upgrades, or uninstallation.
- The program accidentally relies on a developer JDK, environment variables, working directory, and files existing only on the developer's machine.
- The package is built properly, yet normal users lack write permissions for config/logs inside the installation directory.

**Goal:** design **target-platform** testing across four layers: testing the Java artifact, testing `jpackage --type app-image`, testing the native installer, and testing the post-install lifecycle. You will build a real Windows app-image with JAR, resource, and bundled runtime; run the native launcher with different arguments and even after moving the image.

**Note on Java 14:** `jpackage` was first introduced in JDK 14 as an incubating tool, but **became production-ready in JDK 16 (JEP 392)**. This lesson teaches only the currently supported official `jpackage` tool, without using the `jdk.incubator.jpackage` module or legacy flags. The Java sample uses `javac --release 17` and was verified on Windows with OpenJDK 24.0.2. MSI/DMG/PKG/DEB/RPM examples are **instructions to test on the appropriate OS**, without claiming those installers were executed here.

## 2. Mandatory rule: native packages must be built on the target OS

According to **Oracle Java SE 26 — Packaging Overview**:

> Application packages must be built on the target platform.

That means to create a native installer for **Windows**, run `jpackage` on Windows; to create **DMG/PKG**, run on macOS; to create **DEB/RPM**, run on an appropriate Linux system. The tool **does not support direct cross-platform native packaging**.

| Host OS running `jpackage` | Supported artifact types | Native tools to note | Environments to test |
| --- | --- | --- | --- |
| Windows | `app-image`, `msi`, `exe` | WiX when creating MSI/EXE installers | Compatible Windows versions and actual CPU architecture |
| macOS | `app-image` (.app), `dmg`, `pkg` | Xcode command-line tools for certain signing/DMG customization steps; signing identities if required | Target macOS, Gatekeeper/signing/notarization |
| Linux | `app-image`, `deb`, `rpm` | Package-building tools like `fakeroot` (Ubuntu) or `rpm-build` (Red Hat) | Distros/versions/architectures supported by the product |

These are the **file formats supported by jpackage**; this is not a guarantee that a Windows x64 build runs on Windows ARM64, or a DEB runs on every Linux release. You must still account for **architecture, native libraries, OS releases, and signing/installation policies**.

**One Java source** can build across multiple OSes; **multiple native packages** must be produced and tested separately. If both Windows `msi` and `exe` formats are needed, run `jpackage` for each format.

## 3. Which levels need to be tested?

```text
Java code / dependencies
        |
        v
1. Source + API + bytecode tests
   javac --release N, unit tests, dependency audit
        |
        v
2. App-image build on target OS
   jpackage --type app-image
        |
        v
3. Native launcher + bundled runtime smoke tests
   resources, JVM options, args, OS libs, logs, permissions
        |
        v
4. Native installer tests in an isolated test environment
   install, shortcuts, signing, upgrade, uninstall
        |
        v
Release candidate only when all required gates PASS
```

| Question | Appropriate test | Do not infer |
| --- | --- | --- |
| Does source use syntax/APIs newer than committed? | `javac --release N` | Does not check all dependencies/runtime behavior |
| Does JAR have main class/resources? | `jar --list`, dependency inspection | Does not prove launcher/package works |
| Does runtime image have enough modules? | `jpackage --type app-image` and run use cases | Do not infer from developer JDK alone |
| Does native executable run properly? | Run launcher inside image | Insufficient for installer install/uninstall |
| Do MSI/PKG/DEB install properly? | Install real artifact on VM/test host | Do not infer from app-image PASS |
| Are signature/notarization valid? | Verify final artifact via OS mechanisms | Do not infer from running app in IDE |
| Do upgrades/uninstalls work cleanly? | Test version N then N+1 and uninstall | Do not infer from fresh install |
| No external Java required? | Test self-contained package on clean machine | Do not infer from `java -jar` on build machine |

**Important:** if only `--type app-image` was verified, the final result must be labeled accurately as **app-image smoke PASS**, not **MSI/macOS/Linux installer PASS**.

## 4. Compatibility matrix to define before release

A Java desktop release has multiple independent axes:

1. **OS**: Windows 10/11, macOS versions, Ubuntu/RHEL/Debian, or the exact OS versions committed by the product.
2. **CPU**: `x86_64/amd64`, `aarch64/arm64`, or other architectures with matching JDK/native libraries.
3. **Build JDK vendor/version**: compiler and packager actually used.
4. **Bundled Java runtime**: from `jlink` or `--runtime-image`, modules, and version.
5. **Java compatibility baseline**: `--release N` for sources and dependencies.
6. **Distribution format**: Windows MSI/EXE, Mac DMG/PKG, Linux DEB/RPM.
7. **Install and runtime permissions**: per-user/per-machine, service accounts, standard users, and UAC/policies.
8. **Paths**: containing spaces/Unicode, read-only install directory, working directory differing from IDE.
9. **Integration features**: shortcuts, file associations, tray/menus, app services, alternative launchers.
10. **Lifecycle**: clean install, upgrade, repair/reinstall, uninstall, retaining or migrating user data.

Suggested CI layering:

| Gate | Frequency | Expectation |
| --- | --- | --- |
| Compile/unit tests | Every commit | Bytecode/APIs valid per `--release N` |
| App-image smoke | Every packaging build | Native launcher + resources + runtime work |
| Native installer smoke | Every release candidate | Install/start/uninstall on clean VM |
| Full OS/arch/distro matrix | Nightly or pre-release | Every committed platform has evidence |
| Security/signing/distribution | Before releasing final artifact | Publisher, signature/trust, policy meet requirements |

You do not need to test irrelevant combinations; only **mark PASS for platforms actually tested**.

## 5. Bundled runtime and limits of `--release`

A Java application can be compiled with:

```bash
javac --release 17 ...
```

This controls **language, JDK APIs, and Java 17 class-file target** in the compiler. It does **not** determine the OS or Java runtime that `jpackage` will bundle.

- When `--runtime-image` is omitted, `jpackage` typically calls `jlink` to create a Java runtime image from the JDK running the packager.
- When `--runtime-image <dir>` is passed, the tool packages that pre-built runtime; ensure it matches the target OS/arch, modules, and version.
- With **named modules**, the runtime must include the main module and required dependencies.
- With **classpath/non-modular JARs**, a default runtime is created per classpath-app rules, yet smoke tests are still needed for dynamically loaded components.

If you use JDK 24 to package a `--release 17` program, the bundled runtime is normally created from **JDK 24**, **not automatically JDK 17**.

**Common bug:** an app runs under `java -jar` on a developer JDK containing many modules; when placed into a custom runtime missing a module, the native launcher fails. Test the **launcher inside the app-image**, rather than only testing the JAR on an external JDK.

### 5.1. Right metrics and evidence

- `java -version` on the host reports the **host Java** in PATH; it does not guarantee the bundled runtime shares that version.
- `System.getProperty("java.home")` inside the app via the **native launcher** identifies the Java runtime actually running.
- `runtime/release` and directory layout inside the image help verify the generated runtime.
- `jdeps` helps analyze module dependencies; it does not fully detect reflection, `ServiceLoader`, JNI, or dynamic class loading.
- `jlink` is used when creating custom runtime images manually; retain the exact modules/providers the product needs.

### 5.2. Practical change from JDK 25+: service bindings

Oracle Java SE 26 documentation explicitly notes: **starting in JDK 25, runtime images created by `jpackage` no longer automatically include service bindings by default as before**. Applications relying on provider discovery can experience differences after upgrading the packager JDK.

When provider module binding is required, evaluate `jlink --bind-services` via `--jlink-options`:

```bash
jpackage --type app-image --name ProviderApp \
  --input input --main-jar app.jar \
  --jlink-options "--strip-native-commands --strip-debug --no-man-pages --no-header-files --bind-services"
```

The command above is **illustrative** and was not run in this lesson's Windows test. When specifying `--jlink-options` manually, weigh the tool's default options. Enabling `--bind-services` can pull extra provider modules into the runtime and increase image size.

**Do not conclude every application must enable `--bind-services`**: only do so when code uses corresponding provider discovery and smoke tests confirm the real need.

## 6. Complete Windows example: testing app-image and native launcher

The program verifies:

- A resource actually resides inside the JAR.
- JVM option `-Ddemo.channel=stable` is applied by the launcher.
- Default arguments and an argument containing a space.
- Windows OS during the test run.
- Runtime `java.home` lies inside the image named `Target Platform Demo`.
- Application log is created in a separate directory, independent of install location.
- The entire image can be moved and executed from another working directory.

### 6.1. Test layout

```text
package-smoke/
├── source code/
│   └── demo/
│       └── TargetPackageSmoke.java
├── resource files/
│   └── demo/
│       └── banner.txt
├── compiled classes/
├── input jars/
│   └── app.jar
├── output images/
├── build scratch/
├── user data logs/
└── another cwd/
```

Contents of **`resource files/demo/banner.txt`**:

```text
packaged-ok
```

### 6.2. File `TargetPackageSmoke.java`

Save all of the following code at `source code/demo/TargetPackageSmoke.java`:

```java
package demo;

import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Arrays;
import java.util.Locale;

public final class TargetPackageSmoke {
    public static void main(String[] args) throws Exception {
        String resource;
        try (InputStream in = TargetPackageSmoke.class
                .getResourceAsStream("/demo/banner.txt")) {
            if (in == null) {
                throw new IllegalStateException("missing resource");
            }
            resource = new String(
                    in.readAllBytes(), StandardCharsets.UTF_8).trim();
        }

        String dataRoot = System.getenv("TARGET_SMOKE_LOG_DIR");
        if (dataRoot == null || dataRoot.isBlank()) {
            throw new IllegalStateException(
                    "TARGET_SMOKE_LOG_DIR is required");
        }

        Path log = Path.of(dataRoot).resolve("smoke-result.txt");
        Files.createDirectories(log.getParent());
        Files.writeString(
                log,
                String.join("|", args) + System.lineSeparator(),
                StandardCharsets.UTF_8,
                StandardOpenOption.CREATE,
                StandardOpenOption.APPEND);

        System.out.println("resource=" + resource);
        System.out.println("channel="
                + System.getProperty("demo.channel", "missing"));
        System.out.println("args=" + Arrays.toString(args));
        System.out.println("osWindows="
                + System.getProperty("os.name")
                    .toLowerCase(Locale.ROOT).contains("windows"));
        System.out.println("embeddedRuntime="
                + Path.of(System.getProperty("java.home"))
                    .toString().contains("Target Platform Demo"));
        System.out.println("logCreated="
                + Files.isRegularFile(log));
    }
}
```

**Explanation:**

- `getResourceAsStream` checks that the resource was packaged inside the JAR, not read from an external project file.
- `System.getProperty("demo.channel")` lets you verify the launcher passed `--java-options`.
- `Arrays.toString(args)` shows that passing `"North Region"` delivers **one** argument to Java.
- `System.getProperty("java.home")` reveals the JVM running the code. The expression `contains("Target Platform Demo")` is merely a simple check **tailored to this Windows image name**, not a universal portable runtime check for all apps.
- `TARGET_SMOKE_LOG_DIR` is a test-supplied directory, ensuring the app never attempts to write to `Program Files` or the image directory.
- Demo code writes arguments to a log for testing. Never log passwords, tokens, or PII in real applications.

### 6.3. Using PowerShell to create workspace, compile, and build JAR

Run on Windows with an appropriate JDK 17+:

```powershell
$root = Join-Path $env:TEMP (
    "package smoke " + [guid]::NewGuid().ToString("N")
)

$source = Join-Path $root "source code\demo"
$resourceDir = Join-Path $root "resource files\demo"
$classes = Join-Path $root "compiled classes"
$input = Join-Path $root "input jars"
$dest = Join-Path $root "output images"
$scratch = Join-Path $root "build scratch"
$logDir = Join-Path $root "user data logs"
$otherCwd = Join-Path $root "another cwd"

foreach ($p in @($source,$resourceDir,$classes,$input,
                 $dest,$scratch,$logDir,$otherCwd)) {
    New-Item -ItemType Directory -Path $p -Force | Out-Null
}

# Save Java source from Section 6.2 and banner.txt from Section 6.1 first.
$javaFile = Join-Path $source "TargetPackageSmoke.java"

javac --release 17 -d $classes $javaFile
if ($LASTEXITCODE -ne 0) { throw "javac failed" }

$jarFile = Join-Path $input "app.jar"

$resourceRoot = Join-Path $root "resource files"
jar --create --file $jarFile -C $classes . -C $resourceRoot demo/banner.txt
if ($LASTEXITCODE -ne 0) { throw "jar failed" }

jar --list --file $jarFile
```

The JAR listing must contain:

```text
demo/TargetPackageSmoke.class
demo/banner.txt
```

Note that `jar --create` uses `-C` to switch working directories when reading files, preserving **exact entry names inside the JAR**. If a resource is omitted from the JAR, the program reports `missing resource` even though it ran fine from the IDE earlier.

### 6.4. Using `jpackage` to create a Windows app-image

```powershell
$options = @(
    "--type", "app-image",
    "--name", "Target Platform Demo",
    "--input", $input,
    "--dest", $dest,
    "--temp", $scratch,
    "--main-jar", "app.jar",
    "--main-class", "demo.TargetPackageSmoke",
    "--arguments", "from-package",
    "--java-options", "-Ddemo.channel=stable",
    "--win-console",
    "--verbose"
)

$buildLog = Join-Path $root "jpackage verbose build.log"
& jpackage @options 2>&1 |
    Out-File -LiteralPath $buildLog -Encoding utf8

if ($LASTEXITCODE -ne 0) {
    throw "jpackage failed; inspect build log"
}
```

`@options` is PowerShell **array splatting**; each path with spaces is passed as a single argument. Never concatenate user input into a command string and call `Invoke-Expression`.

Key options:

| Option | Meaning |
| --- | --- |
| `--type app-image` | Creates only a runnable folder; **does not run an installer** |
| `--name` | App/image/launcher name |
| `--input` | Directory holding JARs/resources |
| `--main-jar` | JAR filename **relative to `--input`** |
| `--main-class` | Java entry point |
| `--arguments` | Default arguments when user supplies none |
| `--java-options` | JVM options passed by launcher |
| `--win-console` | Windows console launcher, convenient for inspecting stdout/stderr |
| `--verbose` | Detailed build log |
| `--temp` | New/empty staging directory; retained for debugging |

This command **does not require creating an MSI installer** and does not alter system installations. The specified `--temp` directory must be **new or empty**; never reuse a build directory containing important data.

### 6.5. Verifying payload files and bundled runtime

```powershell
$image = Join-Path $dest "Target Platform Demo"
$launcher = Join-Path $image "Target Platform Demo.exe"
$packedJar = Join-Path $image "app\app.jar"
$packedConfig = Join-Path $image "app\Target Platform Demo.cfg"
$runtimeMeta = Join-Path $image "runtime\release"

Test-Path -LiteralPath $launcher
Test-Path -LiteralPath $packedJar
Test-Path -LiteralPath $packedConfig
Test-Path -LiteralPath $runtimeMeta
```

**Results run on Windows/OpenJDK 24.0.2:**

```text
True
True
True
True
```

This is the **Windows app-image** layout in this lesson; Linux/macOS have different layouts, so do not copy Windows paths to other platforms.

Verify JAR bytes were copied intact:

```powershell
$hashIn = (Get-FileHash -LiteralPath $jarFile -Algorithm SHA256).Hash
$hashPacked = (Get-FileHash -LiteralPath $packedJar -Algorithm SHA256).Hash

Write-Output ("payloadSha256Match=" + ($hashIn -eq $hashPacked))
```

**Actual output:**

```text
payloadSha256Match=True
```

This check only verifies that **a JAR was copied into the image**; it does not prove the native package is signed or that all runtime resources are valid.

### 6.6. Running the launcher instead of running the JAR with external Java

```powershell
$env:TARGET_SMOKE_LOG_DIR = $logDir

Push-Location $otherCwd
try {
    & $launcher
    Write-Output ("exit=" + $LASTEXITCODE)

    & $launcher "North Region"
    Write-Output ("exit=" + $LASTEXITCODE)
}
finally {
    Pop-Location
}
```

**First output — no CLI arguments passed:**

```text
resource=packaged-ok
channel=stable
args=[from-package]
osWindows=true
embeddedRuntime=true
logCreated=true
exit=0
```

**Second output — one argument containing a space:**

```text
resource=packaged-ok
channel=stable
args=[North Region]
osWindows=true
embeddedRuntime=true
logCreated=true
exit=0
```

`--arguments from-package` applies when no user args are passed; when the user passes `"North Region"`, it **replaces** the default args. Three key signals are `resource=packaged-ok`, `channel=stable`, and `embeddedRuntime=true` in the executed test run.

Verify the log file:

```powershell
Get-Content -LiteralPath (Join-Path $logDir "smoke-result.txt")
```

Content after the two runs:

```text
from-package
North Region
```

Running from `$otherCwd` verifies the code does not depend on the IDE's current working directory or the directory holding the launcher.

## 7. Testing relocating the entire app-image

An application might work in the build workspace because it still references developer paths. A simple test is to **move the entire image to another directory** and run it again:

```powershell
$movedParent = Join-Path $root "moved full image"
New-Item -ItemType Directory -Path $movedParent -Force | Out-Null

$movedImage = Join-Path $movedParent "Target Platform Demo"
Move-Item -LiteralPath $image -Destination $movedImage

$movedLauncher = Join-Path $movedImage "Target Platform Demo.exe"

Push-Location $otherCwd
try {
    & $movedLauncher "moved-image"
    Write-Output ("exit=" + $LASTEXITCODE)
}
finally {
    Pop-Location
}
```

**Verified output:**

```text
resource=packaged-ok
channel=stable
args=[moved-image]
osWindows=true
embeddedRuntime=true
logCreated=true
exit=0
```

Final log file:

```text
from-package
North Region
moved-image
```

This proves the image in **this Windows test environment** does not depend on the original workspace location. Do not copy just the `.exe` alone—the launcher needs the JAR/config/runtime of the **entire image**.

**Limitation:** folder-move testing **does not** verify MSI installation, shortcuts, update/uninstall, or signing. That is a separate test layer.

## 8. Testing Windows MSI/EXE on the target platform

Once the app-image passes smoke testing, on a **Windows runner** provisioned with an appropriate WiX installation you can build an installer:

```powershell
$nativeOptions = @(
    "--type", "msi",
    "--name", "Target Platform Demo",
    "--input", "C:\Package Workspace\input jars",
    "--main-jar", "app.jar",
    "--main-class", "demo.TargetPackageSmoke",
    "--dest", "C:\Package Workspace\installers"
)

jpackage @nativeOptions
```

This is an **illustrative command**: paths must be replaced with real artifacts; it was not executed on this lesson's Windows test machine (which only built the app-image). Building a real installer requires a supported native toolchain.

### 8.1. Windows installer test points

- Does the artifact have the right version, name, publisher, architecture, and metadata?
- Does the Windows Installer/EXE install in a **clean** environment without a global JDK?
- Are per-user/per-machine scope and elevation requested **properly** per policy?
- Do Startup/Start Menu/Desktop shortcuts work and use the bundled runtime?
- Can a standard user launch the app and write logs to `%LOCALAPPDATA%` or an appropriate area, **not to `Program Files`**?
- Do file associations, additional launchers, or service registrations work if used?
- Does installing version N and upgrading to N+1 preserve/migrate user data per contract?
- Does uninstall cleanly remove binaries, shortcuts, and registrations and handle data per policy?
- Is the package file signed and verified on the target system if policy requires?

### 8.2. MSI logging when installation fails

In a **Windows test VM authorized for software installation**, Windows Installer supports verbose logging:

```powershell
$msiFile = "C:\Package Workspace\installers\Target Platform Demo.msi"
$installLog = "C:\Install Logs\install.log"

New-Item -ItemType Directory -Path (Split-Path -Parent $installLog) -Force | Out-Null
& msiexec.exe /i $msiFile /L*v $installLog
```

This command **starts installing the MSI when run**, so do not run it carelessly on shared machines or production environments. Real MSI filenames may include version/arch. `msiexec /L*v` applies only to **MSI**, not every `.exe` wrapper, and is meaningless when only creating an app-image.

To inspect a Windows signature:

```powershell
Get-AuthenticodeSignature -FilePath $msiFile
```

Inspect actual publisher/chain/trust/policy; merely having an `.msi` file or a signature object does not prove the package is trusted.

## 9. Testing macOS app/DMG/PKG on an actual Mac

On a **macOS runner** with an appropriate JDK:

```bash
jpackage --type app-image --name TargetPlatformDemo \
  --input input --main-jar app.jar \
  --main-class demo.TargetPackageSmoke \
  --dest images
```

After the app-image runs cleanly, you can create `dmg` or `pkg` with **two separate build runs**:

```bash
jpackage --type dmg --name TargetPlatformDemo \
  --input input --main-jar app.jar \
  --main-class demo.TargetPackageSmoke \
  --dest installers
```

**These commands are illustrative and were not run in this lesson.** Execute them on actual macOS with resources/JARs prepared on that runner.

Minimum checks:

- `.app` bundle contains `Contents/Info.plist`, native launcher, resources, and bundled runtime.
- Launches from Finder and terminal; GUI apps have proper menus/Dock/permissions.
- Matches the Intel/Apple Silicon architecture and macOS versions committed by the product.
- App/installer is signed with the appropriate identity if distribution policy requires.
- Notarization and Gatekeeper are tested **on the final artifact** just as users download/install it, not merely on source files.
- Installer installs, updates, and uninstalls per macOS conventions without unintended user data loss.

Example check **for a signed app**:

```bash
codesign --verify --verbose=2 "TargetPlatformDemo.app"
spctl --assess --verbose=2 --type execute "TargetPlatformDemo.app"
```

Both commands above must run **on macOS**, not Windows. **Being signed** does not automatically mean **notarized**, and running an unquarantined app on a developer machine does not prove a new user's Gatekeeper experience.

## 10. Testing Linux DEB/RPM on the right distro

On an appropriate **Linux runner**:

```bash
jpackage --type deb --name target-platform-demo \
  --input input --main-jar app.jar \
  --main-class demo.TargetPackageSmoke \
  --dest installers
```

Use `--type rpm` when building an RPM on an appropriate build system. `deb` and `rpm` are **two different package ecosystems**; neither replaces testing on the target distro.

Inspect metadata before installing:

```bash
dpkg-deb --info ./target-platform-demo*.deb
```

For RPM:

```bash
rpm -qpi ./target-platform-demo*.rpm
```

File globs are illustrative; use the actual artifact filename. Install/remove **in a VM or authorized test environment**, then verify:

- Package metadata and architecture.
- Native package-manager dependencies match the target distro/version.
- Executable permissions, desktop entries, icons, and file associations.
- Runtime/JARs/modules/native libraries are sufficient to run the real launcher.
- Standard users write data into permitted user directories.
- Upgrade, reinstall, and removal leave the package database clean and retain/remove data per policy.

Never conclude that because a `.deb` works on Ubuntu it automatically works on RHEL; toolchains, system libraries, package managers, and versions differ.

## 11. Logs, permissions, and clean-machine conditions

### 11.1. Three log types across three layers

| Failure layer | Logs and tools |
| --- | --- |
| `jpackage` build fails | `--verbose`, `--temp` staging, compiler/package stdout/stderr |
| MSI/PKG/DEB/RPM install fails | Windows Installer `/L*v`, macOS Installer diagnostics, or Linux package-manager logs |
| App fails to start | Native launcher console/OS events; application startup log |
| App starts then fails functionally | Java stack traces, logging framework, policy-compliant telemetry |

`jpackage --verbose` **does not** capture Java errors when a user opens the app days later. Conversely, a Java application logger may **not even exist if the launcher crashes before invoking `main`**.

### 11.2. Testing without relying on a developer JDK

A proper self-contained image must use the **runtime bundled inside the image**, not rely on `JAVA_HOME` or `PATH` pointing to a developer JDK. Test on a clean machine or an account/environment with no separate JDK; do not judge from the host's `java -version`.

### 11.3. Install permissions differ from runtime permissions

An installer may need privileges to modify program directories; the **runtime application** normally runs as a standard user. Do not write logs/config/cache into `Program Files`, `/Applications`, or protected system paths without an explicit permissions contract.

Negative tests:

- Standard user lacks write permission to the install directory, yet the app runs.
- User-writable log/data directory allows the app to create files and write logs cleanly.
- Shortcut or service launches from a different working directory.
- Username/install paths contain spaces/Unicode.
- For services, test under the real service account rather than a developer account.

Never alter system folder ACLs to be world-writable just to “pass a test”.

## 12. Signing, security, and supply-chain testing

Beyond launching, the final artifact must pass applicable security gates:

- Compute SHA-256 checksums of package files to match CI outputs against distributed files.
- Windows: Authenticode publisher/trust chain on executables/installers if required by policy.
- macOS: Code signature, entitlements, notarization/Gatekeeper on the final artifact.
- Linux: GPG/repo metadata, script permissions, dependency trust per distro policy.
- Never place signing keys or passwords in stdout, Java args, or build logs.
- Record metadata: JDK vendor/version, OS/arch, `jpackage` version/options, package version, and checksums.
- Test the artifact **after signing**; signing or repackaging can alter file bytes.
- Plan updates to the **bundled runtime** when JDK security fixes ship: self-contained apps do not automatically use a newer JDK just because the host installs a new Java version.

Never disable Gatekeeper/antivirus or always run as admin just to turn a non-compliant package into a “PASS”.

## 13. Upgrade, uninstall, and user data

A package can install cleanly when fresh yet fail during upgrades. Use a VM with **version N installed**:

1. Create config/logs/data using version N.
2. Install version N+1 via the product's supported upgrade path.
3. Verify the new launcher, modules, resources, JVM options, shortcuts, and file associations.
4. Verify user data format/migration; never delete user data contrary to requirements.
5. Test rollback/downgrade **if** supported by the product.
6. Uninstall; verify binaries and registrations are cleanly removed.
7. Verify user files are kept or removed according to published policy.

Windows MSI, macOS installers, and Linux package managers follow distinct mechanisms. **Do not apply one system's upgrade rule to another.**

## 14. Common packaging failure causes

### 14.1. “ClassNotFound” after building the image

Check `--main-jar` relative path inside `--input`, exact `--main-class`, actual JARs inside the image, dependencies/module path, and launcher config. If the IDE classpath differs from the packaged JAR, running in the IDE cannot represent the package.

### 14.2. Resource exists in source yet is missing in the image

`Class.getResourceAsStream` may return `null`. Use `jar --list` to verify the JAR **actually bundled into the app-image**; never rely on an absolute path like `src/main/resources` that exists only on a developer machine.

### 14.3. Newer JVM, yet runtime lacks a provider

With custom runtimes or JDK 25+ default service-binding behavior, `ServiceLoader` may fail to find a provider expected by code. Identify required modules/service providers and try `--jlink-options --bind-services` when needed.

### 14.4. Missing or wrong-architecture native library

DLL/`.so`/`.dylib` files are tied to OS/arch; `UnsatisfiedLinkError` can occur. Verify native dependencies, OS release, system libraries, signing, and packaging layout.

### 14.5. App opens from terminal but not from shortcut

Working directory, env vars, arguments, or permissions may differ. Use file logger/runtime diagnostics and test directly from the shortcut created by the installer.

### 14.6. Runs as admin but fails as a standard user

The app might be writing to `Program Files` or lack permissions to create logs/cache. Choose a writable user-data directory; never treat permanent elevation as the default fix.

### 14.7. App image runs, yet MSI/DMG/DEB fails to install

Those are different stages. Installers also create registrations, shortcuts, and package metadata and are subject to OS policies. Inspect **installer logs** and test on the target OS rather than guessing at Java code changes.

### 14.8. Copying the EXE out of its folder alone

The launcher still requires the JAR, config, and runtime. **Move the entire image**, not just a single executable. In the demo, moving the complete image still exited with 0.

## 15. Release-acceptance test matrix

| ID | Test | Expectation |
| --- | --- | --- |
| P01 | `javac --release N` and unit tests | Source/API/bytecode meet committed level |
| P02 | `jar --list` + resource checksum | Classes and resources truly inside JAR |
| P03 | `jpackage --type app-image` on target OS | Image created with launcher and runtime |
| P04 | Default launcher | Java main receives default args and JVM options |
| P05 | Launcher with an argument containing a space | Java receives exactly one argument |
| P06 | Run from another working directory | No dependency on IDE CWD |
| P07 | Relocate entire image | Launcher still finds payload/runtime |
| P08 | Machine without external JDK | Image still runs self-contained |
| P09 | User-data dir writable, install dir read-only | App does not require writing to install dir |
| P10 | Real `ServiceLoader`, reflection, JNI, network/TLS | Runtime/modules/providers/native libs sufficient |
| P11 | Native MSI/EXE/DMG/PKG/DEB/RPM | Installs cleanly on supported OS/arch |
| P12 | Shortcuts, file associations, alternative launchers | Correct entry point and permissions |
| P13 | Signing/notarization/repo policy | Final artifact passes security controls |
| P14 | Install N then upgrade to N+1 | No unintended data loss |
| P15 | Uninstall | Cleanly removes files/registrations and handles data |
| P16 | Other distros/CPUs in support matrix | Each target has independent evidence |

**Verification status of this lesson's example:** P02–P07 were executed on **Windows x64/OpenJDK 24.0.2** with an app-image. MSI/macOS/Linux/install/update/uninstall tests are checklists and workflows **not executed** here, so they must not be marked as false PASSes.

## 16. Self-check questions

**Question 1.** Can you build `jpackage --type dmg` directly on Windows and ship it to Mac users?

**Answer:** No. Native packages must be built on the target OS; use a macOS runner for DMG/PKG.

**Question 2.** Why does `java -jar app.jar` PASS not prove `app.exe` PASS?

**Answer:** It uses the calling environment's Java runtime and classpath without testing the native launcher, bundled runtime, or actual app-image config.

**Question 3.** Has `--type app-image` tested native install/uninstall?

**Answer:** No. It only builds a runnable application folder without installing into the OS package system.

**Question 4.** Does a `--release 17` build automatically bundle a JDK 17 runtime?

**Answer:** No. Compiler target and the runtime generated by `jpackage` are two separate factors; inspect `java.home` and the real image's metadata.

**Question 5.** Why watch `--bind-services` starting in JDK 25?

**Answer:** `jpackage` no longer includes service bindings automatically by default; add provider modules when code/`ServiceLoader` genuinely needs them and test full use cases.

**Question 6.** Why test moving the **entire** image?

**Answer:** To detect dependencies/hardcoded paths still pointing at the build workspace; you cannot test this by copying the launcher alone.

**Question 7.** How do you check that the JAR entered the image intact?

**Answer:** Inspect `app/app.jar` and compare SHA-256 between the input JAR and packaged JAR; still run the launcher to confirm execution.

**Question 8.** Which Windows tests require a VM instead of just an app-image?

**Answer:** MSI/EXE install, UAC/permissions, per-user/per-machine scope, upgrade, uninstall, registry/shortcut, and signed artifact behavior.

**Question 9.** Does macOS `codesign --verify` succeeding automatically prove notarization?

**Answer:** No. Code signing and notarization/Gatekeeper are separate checks per distribution policy.

**Question 10.** Can a `.deb` passing on Ubuntu be reported as PASS for all Linux distros?

**Answer:** No. Test on every committed distro/OS/architecture, including dependencies and package-manager behavior.

**Question 11.** The app fails writing logs after install yet runs fine as admin; what should be checked?

**Answer:** User account, log/cache/config write location, and ACLs; never default to elevation to mask treating the install directory as writable.

**Question 12.** In the Windows demo, why was `args=[from-package]` then `args=[North Region]`?

**Answer:** `--arguments from-package` applies only when no CLI arguments are given. Passing `"North Region"` causes user arguments to replace defaults.

**Question 13.** Why does `jpackage --verbose` not help diagnose crashes occurring days after launch?

**Answer:** It logs the **build**, not runtime app events after release. You need application logs, OS diagnostics, and crash reports.

**Question 14.** Why does a self-contained artifact still need runtime updates?

**Answer:** The runtime lives **inside the package**, so it does not automatically upgrade when the OS or external Java on the machine updates. Publishers must rebuild and redeploy.

## 17. Closing checklist

- [ ] Identify actually supported OSes, releases, CPU architectures, and package types.
- [ ] Build native packages with `jpackage` on the exact target OS; never assume cross-platform packaging.
- [ ] Distinguish source release, compiler JDK, packager JDK, and bundled runtime version.
- [ ] Verify JARs/modules/resources are fully packaged, independent of IDE classpath.
- [ ] Run `--type app-image` before installers and execute the real native launcher.
- [ ] Test default/user arguments, JVM properties, bundled runtime, resource loading, and exit code.
- [ ] Test paths with spaces/Unicode, different working directories, and moving the entire image.
- [ ] Test on a system without external JDK/JRE and under a standard user account.
- [ ] Verify modules, `ServiceLoader`/providers, and JNI/native libraries/TLS used by the app.
- [ ] On JDK 25+, evaluate service-binding changes and `--jlink-options --bind-services` if needed.
- [ ] Build/test each MSI/EXE/PKG/DMG/DEB/RPM on its matching OS with required native tools.
- [ ] Verify install scope, shortcuts, permissions, signing/notarization, and package metadata.
- [ ] Test reinstall, N→N+1 upgrade, uninstall, and user-data retention policies.
- [ ] Store build/installer/runtime logs separately, protect secrets, and record exact exit codes.
- [ ] Record checksums and metadata of the **final artifact** to be released.
- [ ] Never elevate unconditionally or disable system protections just to pass tests.
- [ ] Mark PASS only for OSes/architectures/formats actually verified.
- [ ] Have a plan to rebuild app-images when the bundled runtime needs security patches.

## 18. Currently applicable official documentation

1. [Oracle Java SE 26 — Packaging Overview](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-overview.html): rule to build on target platform, formats, app image and bundled runtime, service bindings changes from JDK 25.
2. [Oracle Java SE 26 — Packaging Tool User's Guide](https://docs.oracle.com/en/java/javase/26/jpackage/index.html): guide to app-image, native installers, launchers, and managing installations.
3. [Oracle Java SE 25 — jpackage Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jpackage.html): `--type`, `--main-jar`, `--arguments`, `--java-options`, `--runtime-image`, `--jlink-options`, and OS-specific options.
4. [Oracle Java SE 26 — jlink Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jlink.html): custom runtimes and service binding.
5. [Oracle Java SE 26 — Support Application Requirements](https://docs.oracle.com/en/java/javase/26/jpackage/support-application-features.html): additional launchers, file associations, and macOS signing.
6. [Oracle Java SE 26 — Manage the Installation](https://docs.oracle.com/en/java/javase/26/jpackage/manage-installation.html): install dir management, shortcuts, and OS options.
7. [OpenJDK — JEP 392](https://openjdk.org/jeps/392): `jpackage` graduating from incubator to production-ready in JDK 16.
8. [Microsoft Learn — Windows Installer Command-Line Options](https://learn.microsoft.com/en-us/windows/win32/msi/command-line-options): `msiexec /L*v` for capturing MSI install logs.
9. [Apple Developer — Notarizing macOS Software Before Distribution](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution): notarization and macOS distribution.
