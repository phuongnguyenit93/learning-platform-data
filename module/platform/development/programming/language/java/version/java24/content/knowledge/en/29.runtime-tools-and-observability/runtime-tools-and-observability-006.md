# Packaging Windows Applications Using `jpackage` with WiX 4 or WiX 5

> **Updated as of 29/11/2026.** Java 24 added support for **WiX Toolset 4 and WiX Toolset 5** to `jpackage` on Windows under **JDK-8319457**, alongside WiX 3 used in older JDK generations. From this point on, `jpackage` can generate **Windows MSI/EXE** packages with WiX 4/5 and automatically convert **certain custom v3 WiX sources** to the **v4 schema** when using the newer toolset. On **JDK 25 LTS and JDK 27**, `jpackage` remains an official packaging tool, not preview. This lesson focuses on **WiX 4/5 and JDK 25+** to apply the Java 24 feature in modern environments; it does not treat the WiX 3 workflow as the default path.

## 1. What Problem Does `jpackage` Solve?

A Java application intended for Windows end users needs more than a `.jar` file. Users typically expect:

- Launching the application from the **Start Menu** or a shortcut instead of installing a JDK and typing a `java` command.
- Receiving an **`.msi` or `.exe` installer** with standard install/uninstall flows and versioning.
- A **Java runtime** bundled with the application, decoupled from whatever JDK/JRE happens to be on the target machine.
- Icons, application name, vendor, install directory, per-user/per-machine choice, and an update process.
- CI testing/distribution of installers, build failure traceability, and digital signature control.

`jpackage` is a JDK tool (final since Java 16 per [JEP 392](https://openjdk.org/jeps/392)) that builds an **application image** containing a launcher and runtime, which can then be packaged into a **native installer**. On Windows, the `msi`/`exe` formats rely on the **WiX Toolset** installer builder. WiX is **not** a Java library for the application to import; it is a **build-time prerequisite** for the installer creation stage.

```text
Java source + dependencies
         |
         v
    javac / Gradle / Maven
         |
         v
    application JAR(s)
         |
         v
    jpackage --type app-image
         |
         +--> launcher (.exe) + app files + bundled Java runtime
         |             |
         |             +--> test run on Windows build/test machine
         v
    jpackage --type msi / exe
         |
         +--> WiX Toolset 4 or 5 on packaging machine
                       |
                       v
                  Windows installer
                       |
                       v
                Windows user machine
```

**Important limitation:** `jpackage` **does not cross-package**; to build `.msi`/`.exe`, `jpackage` must run on **Windows**. Directly packaging a Windows MSI from Linux/macOS by changing `--type` **is not supported**. You can organize multi-platform CI, but a Windows job must perform the Windows installer step. Furthermore, **a packaged application does not mean the installer is digitally signed, security-audited, or self-updating**.

### Learning Objectives

After this lesson, you will be able to:

1. State accurately the **WiX 4/5 support change introduced in JDK 24** and the meaning of **auto-detection/auto-conversion**.
2. Install the **right WiX 4 or 5 branch**, pin versions, and prepare **WiX extensions** to avoid `WIX0144` errors.
3. Build an **executable JAR**, smoke-test `app-image`, and then build **MSI and EXE** with `jpackage`.
4. Distinguish **`--main-jar`, `--main-class`, `--input`, `--runtime-image`, `--win-console`, `--win-shortcut`, `--win-upgrade-uuid`**.
5. Customize installers via `--resource-dir` without relying on WiX 3 XML no longer suited as a default.
6. Diagnose PATH, WiX extension, custom WiX source, runtime module, MSI upgrade, and installation permission errors.
7. Set up testing/production pipelines with clear **versioning, integrity, signing, upgrade, and rollback**.

## 2. Version Milestones: Where Did Java 24 Change Things?

| Tool / milestone | Capability | Current perspective |
|---|---|---|
| **JDK 16 — JEP 392** | `jpackage` became a standard tool. | Not a new Java 24 feature; packaging API/CLI existed earlier. |
| **JDK 23 and earlier** | On Windows, `jpackage` workflows relied on WiX 3.x. | Mentioned only to explain older guides referencing `candle.exe`/`light.exe`. |
| **JDK 24 — JDK-8319457** | `jpackage` supports **WiX 4 and WiX 5**, **alongside WiX 3**; automatically selects the **newest detected installed WiX version**; auto-converts custom WiX v3 sources to v4 schema when needed. | This is the **focus of the lesson**, still valuable on newer JDKs. |
| **JDK 25 LTS** | `jpackage` builds `app-image`, `msi`, and `exe` on Windows with a suitable toolset. | Main example baseline: `javac --release 25`, JDK 25 `jpackage`. |
| **JDK 26 / 27** | `jpackage` remains; CLI docs may add options/refine behavior. | Check `jpackage --help` and docs for the **exact JDK in use**, without guessing flags from old screenshots. |
| **WiX 4 / WiX 5** | Toolset based on `wix.exe` (with `wix build` and extension cache) replacing the legacy CLI pair. | **Pick one branch and pin the version** on build agents. |
| **WiX 6 / 7** | Newer WiX branches exist beyond the example scope. | **Do not assume** every JDK/WiX combination is equally tested or supported; do not run unpinned `dotnet tool install --global wix` in CI. |

According to the Oracle JDK 24 release notes, `jpackage` automatically **selects the newest detected WiX version** if multiple versions are installed. This is convenient, but in CI it can produce **different results across runs** if an agent is upgraded. Therefore, use **clean Windows images with pinned JDK and WiX versions** rather than relying on fragile PATH ordering.

### WiX 3 and WiX 4/5 Do Not Share the Same Command-Line Interface

```text
WiX 3 (historical):
    candle.exe + light.exe

WiX 4 / 5:
    wix.exe
    wix --version
    wix extension add/list
    wix build

jpackage JDK 24+:
    automatically invokes the corresponding WiX tools on the build host
```

**You do not need to write `wix build` commands manually to package a normal `jpackage` application**: `jpackage` generates and orchestrates the WiX sources. Invoke WiX commands directly only when debugging or genuinely needing advanced customization. Never copy a WiX 3 `candle.exe`/`light.exe` sample verbatim onto WiX 5.

## 3. Choosing the Format: `app-image`, `msi`, and `exe`

| `--type` | Windows output | Needs WiX? | Purpose |
|---|---|---|---|
| **`app-image`** | A directory containing **app launcher, files, and bundled runtime**. | **No**, for normal image steps. | Testing the app/Java runtime before creating an installer; can be used for self-managed portable distribution. |
| **`msi`** | Windows Installer package `.msi`. | **Yes**, compatible WiX. | Enterprise deployment via Windows Installer, GPO, install/uninstall/upgrade policies. |
| **`exe`** | Windows executable installer `.exe` (typically a wrapper around the MSI built by `jpackage`). | **Yes**, compatible WiX. | End-user download/setup experience; requires UI, permissions, and signing checks like any installer. |

**`app-image` is not an installed `.msi`.** Testing the launcher in an image proves the runtime and JAR execute, but does not test Windows Installer registration, Start Menu shortcuts, UpgradeCode, MSI rollback, or install permissions. For `.exe`, you must likewise test the **actual installer**, not just running the app from the image.

### What Does the Build Machine Need?

| Component | Requirement / check |
|---|---|
| **Windows build agent** | Windows approved by the organization for MSI/EXE builds; matching target architecture (typically x64). |
| **JDK 25+ or updated JDK 24** | `java -version`, `javac -version`, `jpackage --version`, `Get-Command jpackage.exe`. |
| **WiX 4 or 5** | `wix --version`, `Get-Command wix.exe`; must be the **tested branch**. |
| **.NET SDK** | WiX 4/5 distributes as a **.NET global tool**; `dotnet --info`, `dotnet tool list --global`. |
| **WiX extensions** | Verify version-matched **Util/UI** via `wix extension list --global`; missing extensions can fail WiX builds. |
| **Build outputs** | Complete JAR(s), resources, `.ico` icon if used, valid metadata, no test leftovers mixed into `--input`. |
| **Test environment** | Clean Windows VM/test machine, appropriate per-user/per-machine accounts, install/uninstall rights, logs, verify/signing tools. |

If you only want to verify the JAR and launcher, start with **`--type app-image`** and **no WiX installation is required yet**. WiX is a prerequisite **only for native MSI/EXE**, not for compiling `.java` to `.jar`.

## 4. Setting Up WiX 5 or WiX 4 with PowerShell

WiX 4/5 is distributed as a `dotnet` tool. **Avoid installing the latest WiX branch uncontrollably**: as of late 2026, WiX releases beyond 5 exist; this lesson uses a **known existing 5.x release** to demonstrate **version pinning**, without claiming it is the newest release of the entire WiX project. Before adopting in CI, teams should choose a **tested patch version permitted under their license**.

### 4.1. Verifying JDK and .NET

In **Windows PowerShell**:

```powershell
java -version
javac -version
jpackage --version
Get-Command jpackage.exe

dotnet --info
dotnet tool list --global
```

These commands only read environment info; if `jpackage` is not found, ensure the `bin` directory of the **desired JDK** is on `PATH`. **Do not** leave `javac` from one JDK and `jpackage` from an older JDK if your goal is packaging with JDK 25/27.

### 4.2. Installing a Specific WiX 5 Version, Not Unpinned WiX 7

Version **`5.0.2`** is a real WiX 5 release used here to illustrate **version pinning**:

```powershell
$wixVersion = '5.0.2'
dotnet tool install --global wix --version $wixVersion

# Extensions must match the branch / version of wix.exe.
wix extension add --global "WixToolset.Util.wixext/$wixVersion"
wix extension add --global "WixToolset.UI.wixext/$wixVersion"

wix --version
wix extension list --global
Get-Command wix.exe
```

**Prerequisites:** a .NET SDK capable of running the chosen WiX version and access to a trusted NuGet package source. If `wix` is already installed as a global tool at a **different version**, `dotnet tool install` may report **already installed** without overwriting. Manage `dotnet tool update`/`uninstall` through an approved CI procedure—**do not** uninstall global tools on a shared machine just to fix one build.

WiX installed via `dotnet tool --global` typically places the executable at:

```powershell
$dotnetTools = Join-Path $env:USERPROFILE '.dotnet\tools'
$env:PATH = "$dotnetTools;$env:PATH"
Get-Command wix.exe
```

This only adjusts **`PATH` for the current PowerShell session** if the command is not yet found. Skip modifying `PATH` if `wix` already resolves; on build agents, configure a stable `PATH` in the job/image itself.

### 4.3. Choosing WiX 4 Instead of WiX 5

If a project has tested and chosen **WiX 4**, follow the same procedure, replacing `$wixVersion` with an approved 4.x release (for example **`4.0.6`**) on **a separate build agent**. Do not install both `--version 4...` and `--version 5...` simultaneously under the same global tool name and expect `jpackage` to magically pick what you intended.

### 4.4. Why Are `WixToolset.Util.wixext` and `WixToolset.UI.wixext` Needed?

WiX 4/5 ships **extensions as separate packages**. In practice, when `jpackage` builds an installer with UI or custom actions, WiX may fail with:

```text
error WIX0144: The extension 'WixToolset.Util.wixext'
could not be found.
```

This error can cause `wix.exe` to exit with code **144**, after which `jpackage` reports an `IOException`/external tool failure. **It does not automatically mean your Java code is wrong, the JAR lacks `Main-Class`, or `jpackage` lacks WiX 5 support.** Check the extension cache, **version matching with the CLI**, `PATH`, the build user, and `--verbose` output.

Seeing `wix --version` succeed alone **is not enough** to guarantee `msi/exe` jobs will pass: check both **Util and UI**, then test building a minimal MSI. When adding extensions, consult the [WiX extension CLI documentation](https://docs.firegiant.com/wix/tools/wixext/) and docs for your **pinned WiX branch**, because unversioned extensions can accidentally pull an incompatible version.

## 5. A Sample Java Application for Building a Windows Installer

This experiment creates a **console application**, making it easy to verify the launcher actually runs without needing Swing/JavaFX UI code. The `jpackage` workflow works identically for GUI desktop apps: when switching to GUI, typically **omit `--win-console`** so no console window opens alongside the UI.

### 5.1. Directory Layout and Java Code

```text
SamplePkgProject/
  src/demo/SamplePkg.java
  build/classes/             # javac output
  input/SamplePkg.jar        # jar output
  dist/                      # jpackage output
```

Create **`src\demo\SamplePkg.java`**:

```java
package demo;

import java.time.Instant;
import java.util.Arrays;

public final class SamplePkg {
    public static void main(String[] args) {
        System.out.println("SamplePkg started");
        System.out.println("Java runtime: " + Runtime.version());
        System.out.println("UTC time: " + Instant.now());
        System.out.println("Arguments: " + Arrays.toString(args));
        System.out.println("Application completed successfully");
    }
}
```

The example uses **stable Java SE APIs** and compiles with `--release 25`. The timestamp changes between runs and is not intended as a byte-for-byte reproducible-build check.

### 5.2. Compiling and Building an Executable JAR with PowerShell

Run from the **`SamplePkgProject` directory**:

```powershell
New-Item -ItemType Directory -Force -Path '.\src\demo', '.\build\classes', '.\input', '.\dist' | Out-Null

java -version
javac -version

javac --release 25 -d .\build\classes .\src\demo\SamplePkg.java
if ($LASTEXITCODE -ne 0) { throw "javac failed" }

jar --create --file .\input\SamplePkg.jar --main-class demo.SamplePkg -C .\build\classes .
if ($LASTEXITCODE -ne 0) { throw "jar failed" }

java -jar .\input\SamplePkg.jar
if ($LASTEXITCODE -ne 0) { throw "Java smoke test failed" }
```

PowerShell 5.1 **does not use `&&`** like POSIX shells to chain commands. `$LASTEXITCODE` checks native executable exit codes. The steps above create files **only in the learner's experimental workspace**; they are instructions, not changes to the current module repository.

Sample output:

```text
SamplePkg started
Java runtime: 25.0.x+...
UTC time: 2026-...Z
Arguments: []
Application completed successfully
```

Exact version/timestamp vary. If `java -jar` throws `ClassNotFoundException`, `NoClassDefFoundError`, or missing resource errors, **do not build an installer yet**: `jpackage` does not fix application classpath bugs.

For Maven/Gradle, replace manual `javac/jar` with **the built and tested artifact**, copying all required JARs/dependencies into `input`. **Never mix `dist` into `input`**; otherwise packaging can pull old installers or sensitive files into the bundle.

## 6. Building `app-image` and Smoke-Testing the Launcher Before MSI

`jpackage` can automatically invoke **`jlink`** to assemble a bundled Java runtime. User machines **do not require an external JDK/JRE installed** when the image contains a complete runtime. On Windows, `--type app-image` creates a folder with a `.exe` launcher, application files, and private runtime.

```powershell
jpackage --type app-image `
    --name SamplePkg `
    --input .\input `
    --main-jar SamplePkg.jar `
    --main-class demo.SamplePkg `
    --app-version 1.0.0 `
    --vendor ExampleCo `
    --win-console `
    --dest .\dist
if ($LASTEXITCODE -ne 0) { throw "app-image failed" }

Get-ChildItem .\dist\SamplePkg
& ".\dist\SamplePkg\SamplePkg.exe" test-argument
if ($LASTEXITCODE -ne 0) { throw "Packaged launcher failed" }
```

In PowerShell commands, a **trailing backtick** is the line-continuation character. **Do not leave spaces after the backtick**; you can put the entire `jpackage` command on a single line to avoid copy/paste errors.

Output:

```text
SamplePkg started
Java runtime: 25.0.x+...
UTC time: 2026-...Z
Arguments: [test-argument]
Application completed successfully
```

The runtime in this example comes from the **application image**, independent of `java` on `PATH`. Run it on a **clean Windows test machine without a separate JDK installed** to verify self-contained distribution. An app-image folder **is not an MSI registered with Windows Installer**.

### Meaning of Options

| Option | Effect | Key points to remember |
|---|---|---|
| `--type app-image` | Creates app launcher and bundled runtime, **no installer yet**. | Test the launcher before attempting installation. |
| `--name SamplePkg` | Default app and launcher name. | Keep consistent across versions. |
| `--input .\input` | Directory of JAR(s)/resources copied into the image. | Keep out build caches, old installers, or secrets. |
| `--main-jar SamplePkg.jar` | Main JAR, **relative to `--input`**. | Do not pass paths outside input. |
| `--main-class demo.SamplePkg` | Fully qualified main class. | Must exist in the JAR. |
| `--app-version 1.0.0` | Package/application version. | Use consistent format and upgrade policy. |
| `--vendor ExampleCo` | Publisher metadata. | **Not** identity verification or code-signing. |
| `--win-console` | Console launcher for CLI/diagnostic apps. | Normal GUI apps usually omit this. |
| `--dest .\dist` | Output directory. | Never point to the same directory as `--input`. |

### Runtime Images and Dynamic Dependencies

Without `--runtime-image`, `jpackage` generates a runtime via `jlink`; static module analysis **cannot guarantee** catching every requirement from reflection, service providers, JNI, JDBC drivers, plugin loading, or native libraries. For real applications using `java.sql`/`java.desktop`, explicitly include **only the modules actually needed**:

```powershell
jpackage --type app-image --name SamplePkgFull --input .\input --main-jar SamplePkg.jar --main-class demo.SamplePkg --add-modules java.desktop,java.sql --app-version 1.0.0 --vendor ExampleCo --win-console --dest .\dist
```

This command only illustrates expanding the module list; **adding every module "just in case" is not recommended**. For JavaFX, provide JavaFX modules and native dependencies from a compatible distribution; **OpenJDK does not ship `javafx.controls`**.

When you already have a Windows runtime built and tested separately with `jlink`, `jpackage` accepts the **`--runtime-image .\runtime-image` option** (passed to `jpackage`, not run standalone). The supplied image must match the **OS/CPU architecture** and include needed providers, locales, DLLs/native dependencies, and modules. An overly stripped image can **package cleanly yet fail at runtime**.

## 7. Building an MSI with WiX 4 or WiX 5

**Prerequisites:** `app-image` and launcher smoke-tested successfully, `wix --version` and `wix extension list --global` confirm the pinned WiX 4/5 setup, and the build host is Windows. WiX is **invoked automatically** by `jpackage`; no `.wxs` authoring is needed for a minimal app.

### 7.1. Building an MSI Directly from JARs

In PowerShell:

```powershell
jpackage --type msi `
    --name SamplePkg `
    --input .\input `
    --main-jar SamplePkg.jar `
    --main-class demo.SamplePkg `
    --app-version 1.0.0 `
    --vendor ExampleCo `
    --description "Sample Java application" `
    --win-console `
    --win-shortcut `
    --win-menu `
    --win-menu-group "Example Tools" `
    --win-per-user-install `
    --dest .\dist `
    --verbose

if ($LASTEXITCODE -ne 0) { throw "MSI packaging failed" }
Get-ChildItem .\dist -Filter '*.msi'
```

For **per-machine** installs, omit `--win-per-user-install` and test Administrator privileges/endpoint policies accordingly. `--verbose` shows which WiX tools are invoked and reveals resource/extension failures.

**Do not guess the exact output filename** from examples. `jpackage` names files from app/version/format and formatting can vary across JDKs; use `Get-ChildItem` to verify the generated MSI file.

### 7.2. Building an MSI from a Tested App Image

Use this option when you want to package **the exact image that already passed smoke tests**:

```powershell
jpackage --type msi `
    --app-image .\dist\SamplePkg `
    --name SamplePkg `
    --app-version 1.0.0 `
    --vendor ExampleCo `
    --win-shortcut `
    --win-menu `
    --win-per-user-install `
    --dest .\dist `
    --verbose
```

Do not pass `--input`, `--main-jar`, or `--main-class` again: the launcher and JAR are already defined in the image. **`--win-console` must be chosen during the app-image step**, because it configures the launcher rather than being an installer property changeable after building the image. If you modify the image, re-run smoke tests.

### 7.3. Windows Installer Options

| Option | Meaning | What to test |
|---|---|---|
| `--win-shortcut` | Creates desktop shortcut. | Name, location, and removal after uninstall. |
| `--win-menu` | Creates Start Menu shortcut. | Name, menu group, behavior across upgrades. |
| `--win-menu-group "Example Tools"` | Start Menu group. | Stable naming and sensible path. |
| `--win-shortcut-prompt` | Lets the installer ask the user about shortcuts in appropriate UIs. | GUI vs silent install. |
| `--win-dir-chooser` | Adds an install directory selection step. | Install path and file/registry permissions. |
| `--win-per-user-install` | Installs per-user instead of the per-machine default. | Non-admin user, uninstall/registry scope. |
| `--win-upgrade-uuid` | Stable GUID linking versions of **the same product**. | Upgrading from version N to N+1; never generate a new GUID per release. |
| `--license-file` | Packaged application license info. | File existence and approved text. |
| `--icon` | Windows `.ico` icon. | Proper format and resolutions. |

**The Upgrade UUID must belong to your product**—never copy a random UUID from a tutorial across all products. Store a stable GUID in managed release metadata, for example:

```powershell
# Illustrates generating a GUID once when creating a product.
# Once approved, store the stable ID in release configuration:
[guid]::NewGuid().ToString()

# Subsequent release builds pass the FIXED GUID:
# jpackage ... --win-upgrade-uuid $productUpgradeUuid
```

**Never** call `[guid]::NewGuid()` on every `msi` build and pass that as the upgrade UUID. Distinguish **version** (changes per release) from **upgrade identity** (stays fixed across releases of the same product).

### 7.4. How Do Per-User and Per-Machine Differ?

According to the Oracle Packaging Guide:

- **Per-machine (default):** installs into a location like **`C:\Program Files\<AppName>`**, typically subject to Administrator/UAC policies.
- **`--win-per-user-install`:** defaults to **`%LOCALAPPDATA%\<AppName>`** under the user profile; suits certain private desktop apps but **does not automatically bypass Group Policy**.
- Registry/uninstall entry scope, shortcuts, and permissions differ; **test the exact deployment mode**. Not requiring Admin does not guarantee every enterprise environment allows installation.

**The publisher name in `--vendor` is not an Authenticode signature**: Windows does not trust an installer merely because metadata says "ExampleCo." Code signing and trust chains are addressed separately in the security/release section.

## 8. Creating an EXE Installer on Windows

`jpackage --type exe` produces an **installer executable**. On Windows, `jpackage` typically builds an MSI and wraps it in an EXE; thus WiX 4/5 remains a prerequisite, and WiX errors can still cause **`--type exe` to fail**.

### 8.1. Packaging EXE Directly from JAR

```powershell
jpackage --type exe `
    --name SamplePkg `
    --input .\input `
    --main-jar SamplePkg.jar `
    --main-class demo.SamplePkg `
    --app-version 1.0.0 `
    --vendor ExampleCo `
    --win-console `
    --win-menu `
    --win-shortcut `
    --win-per-user-install `
    --dest .\dist `
    --verbose

if ($LASTEXITCODE -ne 0) { throw "EXE packaging failed" }
Get-ChildItem .\dist -Filter '*.exe'
```

### 8.2. Packaging EXE from an App Image

```powershell
jpackage --type exe `
    --app-image .\dist\SamplePkg `
    --name SamplePkg `
    --app-version 1.0.0 `
    --vendor ExampleCo `
    --win-menu `
    --win-shortcut `
    --win-per-user-install `
    --dest .\dist `
    --verbose
```

Just like MSI, keep **a single tested app image/JAR source**, with consistent version/vendor/upgrade identity. **Do not** think `exe` is a "portable app" executable just because of its `.exe` extension: it is an **installer**. The executable that runs the app sits inside **`app-image`**, while the `.exe` in `dist` produced by `--type exe` is the setup file.

### When to Prefer MSI vs EXE?

| Scenario | Typical choice | Why |
|---|---|---|
| Centralized rollout via Windows Installer, GPO, Intune/SCCM/MDM | **MSI** | Fits package management pipelines and install/uninstall logging easily. |
| Users download setup from website/app portal | **EXE installer** | Setup/wrapper experience can fit direct distribution. |
| Debugging runtime/packaging issues without install registration | **app-image** | Skips WiX to isolate Java launcher/runtime issues from installer issues. |
| Distributing a self-contained folder with custom updater | **app-image** | Independent of Windows Installer, though requires its own lifecycle/install/update logic. |

**Format choice does not replace testing.** Both MSI and EXE must be tested for **install, launch, upgrade, repair/uninstall if used, clean removal, and shortcuts** on a clean Windows VM. Never treat successful `.msi`/`.exe` file creation as proof of a working installer.

## 9. Customizing the Installer: `--resource-dir` and WiX Sources

`jpackage` already provides **many command-line options** for metadata, icons, shortcuts, per-user installs, licenses, and launch options. Only when built-in options **fail to meet requirements** should you use **`--resource-dir`** to supply custom templates/sources.

### 9.1. Notable Resources Recognized by `jpackage` on Windows

| Resource name | Purpose | Warning when overriding |
|---|---|---|
| `<launcher-name>.ico` | Launcher/installer icon. | Must match launcher name and valid icon format. |
| `main.wxs` | Primary WiX source for MSI/EXE. | Can alter component/directory/feature structure; thoroughly test upgrades and uninstalls. |
| `overrides.wxi` | WiX source holding override variables. | Must match the `main.wxs` template of the chosen JDK. |
| `<application-name>-post-image.wsf` | Script run after creating application image. | Runs inside the build pipeline; review privileges and script source carefully. |
| `<package-name>-post-msi.wsf` | Hook run when building EXE after creating embedded MSI. | Never treat as a valid place to inject arbitrary code downloads. |
| `wix-conv.xsl` | XSLT converter from WiX v3 → v4 schema. | Edit only if you understand the JDK/converter contract and test on WiX 4/5. |
| `WinInstaller.properties` | Customizes certain EXE wrapper properties. | Coupled to `jpackage` template/version. |

**Actual resource names can vary across JDKs** and package types. Consult the [Oracle jpackage man page JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jpackage.html) or JDK 27 for exact resource names. Never take a template from JDK 21/23 and blindly apply it to JDK 27.

For example, if the app needs an icon prepared at `.\resources\SamplePkg.ico`, prefer the **simpler option**:

```powershell
jpackage --type msi --name SamplePkg --input .\input --main-jar SamplePkg.jar --main-class demo.SamplePkg --app-version 1.0.0 --vendor ExampleCo --icon .\resources\SamplePkg.ico --dest .\dist
```

If custom WiX template overrides are required, use a **directory**:

```text
custom-wix/
  overrides.wxi
  main.wxs          # only when you truly must replace this entire source
```

and pass **`--resource-dir .\custom-wix`** to `jpackage --type msi`. **Do not** populate every possible file; override only what is actually needed, letting everything else use default templates.

### 9.2. Java 24 Supports Converting Custom WiX v3 Sources to v4

The core of **JDK-8319457** goes beyond detecting `wix.exe`. When using WiX **4/5** with **custom sources** written for WiX v3, `jpackage` can **automatically convert** them to the corresponding WiX v4 schema. This eases migrating older `jpackage` projects, though it **does not guarantee 100% automatic compatibility for every custom WiX 3 XML or custom action**.

```text
Custom WiX v3 source
   (main.wxs / related .wxs files)
              |
              v
  jpackage JDK 24+
  WiX v3 -> WiX v4 converter (when needed)
              |
              v
        WiX 4 / WiX 5
              |
              v
          MSI / EXE
```

**Recommended steps for projects with existing custom WiX:**

1. **Back up / version-control** custom resources and inspect the default templates of the **JDK 25/27 in use**.
2. Build an installer **with no overrides** first to verify the base WiX toolchain works.
3. Add overrides **one file at a time** and inspect output/logs; separate schema, extension, and custom action errors.
4. For long-term maintained WiX sources, migrate to **native WiX v4 schema** suited for WiX 4/5 rather than relying indefinitely on a v3 backward-conversion layer.
5. Thoroughly test **install, uninstall, repair, and upgrade**: compiling WiX XML **does not prove** component IDs, feature registrations, or registry/shortcut behavior are correct.

**Do not overwrite old source files directly with converter output without review**: this is a build-time transformation that can alter namespaces and element declarations. Migrate under controlled review and compare final artifacts.

### 9.3. Preserving Intermediate Workspaces for Diagnostics

`jpackage` supports **`--temp`**. When pointed at a **new or empty directory**, the tool preserves intermediate files after running, allowing you to inspect `config`, `main.wxs`, `overrides.wxi`, and related logs:

```powershell
jpackage --type msi `
    --name SamplePkg `
    --input .\input `
    --main-jar SamplePkg.jar `
    --main-class demo.SamplePkg `
    --app-version 1.0.0 `
    --vendor ExampleCo `
    --dest .\dist `
    --temp .\build\jpackage-inspect-msi `
    --verbose

Get-ChildItem .\build\jpackage-inspect-msi -Recurse |
    Select-Object FullName, Length
```

Run only in an **experimental workspace**; the `--temp` path must be **new or empty**. On re-runs, never point to a directory containing leftover files and assume logs were freshly overwritten. **Intermediate files can contain internal paths, hostnames, resource metadata, or sensitive settings**, so apply appropriate retention/permissions if uploading CI artifacts.

According to [Oracle — Override jpackage Resources](https://docs.oracle.com/en/java/javase/25/jpackage/override-jpackage-resources.html), `--verbose` prints which default resources are used and the filenames to place inside `--resource-dir`. In JDK 27, `--verbose` also supports **finer log categories**, such as `tools`/`resources`; check `jpackage --help` for the JDK in use rather than passing new modifiers to JDK 25.

## 10. Debugging WiX 4/5 and Common Packaging Errors

### 10.1. Quick Triage by Stage

```text
javac / jar fails?
    └─► Source, classpath, main class, resources
           |
           v
jpackage --type app-image fails?
    └─► JDK modules, runtime-image, launcher, input path
           |
           v
jpackage --type msi/exe fails?
    ├─► wix.exe missing or wrong version on PATH
    ├─► WiX Util/UI extensions missing or mismatched version
    ├─► custom main.wxs / overrides.wxi schema/namespace error
    └─► Windows Installer metadata, filesystem/path, or build permissions
           |
           v
MSI/EXE built, but install/uninstall fails?
    └─► UAC, installer scope, upgrade identity, Windows Installer log,
        antivirus policy, locked files, DLL/native/runtime dependencies
```

### 10.2. Diagnostic Table

| Symptom | Possible cause | What to check |
|---|---|---|
| `'jpackage' is not recognized` | JDK `bin` not on `PATH` or wrong JRE/SDK active. | `Get-Command jpackage.exe`, `$env:JAVA_HOME`, `jpackage --version`. |
| `'wix' is not recognized` | WiX not installed, or `.dotnet\tools` missing from build user's `PATH`. | `dotnet tool list --global`, `Get-Command wix.exe`, adjust `PATH` **inside the job**. |
| `wix --version` reports unexpected branch | Global tool was updated; agent has multiple WiX toolchains. | Pin version, control image/PATH, verify version before job runs. |
| `WIX0144: extension ... could not be found` | Missing **Util/UI extension** or version mismatch with WiX CLI. | `wix extension list --global`, install matching `version` of extensions. |
| `wix.exe exited with code 144` | WiX build failed; **insufficient alone** to pinpoint cause. | `jpackage --verbose`, find first `WIX...` line; check extensions and XML sources. |
| WiX reports namespace/element/attribute error with custom `main.wxs` | Custom v3 source not cleanly converted or invalid v4 schema. | Compare against current JDK default source; remove override to isolate, update to WiX v4 XML. |
| `main class ... not found` | Wrong `--main-jar`/`--main-class`, package path, or JAR missing class. | `jar --list --file ...`, `java -jar ...`, test `app-image`. |
| App image works on build machine but fails elsewhere | Missing native DLL, architecture mismatch, module/runtime config, or OS dependency. | Test on clean Windows VM, check architecture/OS/VC runtime dependencies. |
| `UnsatisfiedLinkError` | Missing native library/ABI, not necessarily a WiX issue. | Bundle DLL for matching OS/CPU, verify `java.library.path` or loader design. |
| MSI builds yet fails to install as regular user | Per-machine scope, UAC, Group Policy, install directory permissions. | Test per-user/per-machine separately; read **msiexec verbose log**. |
| Version N+1 installs side-by-side instead of upgrading | Version, ProductCode/UpgradeCode, or `--win-upgrade-uuid` changed unintentionally. | Review metadata of both builds and Windows Installer upgrade log. |
| `.exe` app opens an unwanted console window | `--win-console` was passed for a GUI app. | Rebuild `app-image` with proper launcher, then rebuild installer. |
| Rebuilds produce different installers | Different JDK/WiX versions, timestamps, resource ordering, paths/signing. | Pin toolchains, track artifact hashes and build metadata; **do not assume byte-for-byte reproducibility**. |

### 10.3. Do Not Confuse Toolset Versions with Java APIs

For example, `WIX0144` is a **WiX extension resolution** error—it cannot be fixed by changing `--release 25` to `--release 24`, adding `--enable-preview`, switching garbage collectors, or raising heap size. Conversely, `UnsupportedClassVersionError` when launching an application image is a **runtime/bytecode target** problem, not a `wix extension add` command issue.

### 10.4. Quick PowerShell Checks

```powershell
Get-Command java.exe, javac.exe, jpackage.exe, wix.exe
java -version
jpackage --version
dotnet --info
dotnet tool list --global
wix --version
wix extension list --global

Get-ChildItem .\input
Get-ChildItem .\dist
```

If `wix` was installed globally under an **interactive** account while the Windows CI service runs under **another account**, the extension cache and `PATH` **will not necessarily match**. This is a frequent cause of builds working locally yet failing in pipelines. Do not run CI as Administrator to "fix" extension errors without understanding permissions and config; set up properly scoped agent images/test accounts instead.

## 11. Testing Installers on Windows: Install, Run, Uninstall, and Logs

An installer generated by `jpackage` is the **input to a Windows testing process**, not proof that the application installs cleanly everywhere. Use a **snapshotted Windows VM** or an isolated test environment matching target Windows architecture and permission policies.

### 11.1. Recommended Smoke-Test Procedure

1. Start from a **clean Windows test VM**, ideally with neither the product nor a separate JDK installed.
2. Verify installer checksum/signature per release policy before running.
3. Install in the chosen **per-user** or **per-machine** mode. Avoid testing as Administrator if end users are non-admins.
4. Inspect install directory, launcher, runtime, Desktop/Start Menu shortcuts, and Windows Installed Apps entry.
5. Run the launcher through a real workflow (reading config files, resources, calling test endpoints if applicable), not just printing "started."
6. Test **uninstall** and verify shortcuts/registry registrations are cleaned up properly; user data should be kept or removed according to **product policy**, never deleted carelessly.
7. Test **upgrading from version N to N+1** and inspect data preservation, version, shortcuts, file locks, and rollback behavior.
8. Capture **exit codes/logs** for each step; do not report "install passed" just because the wizard window closed.

### 11.2. Windows Installer Logging

For an MSI located in `dist`, you can run **on a test VM** via PowerShell:

```powershell
$msi = Get-ChildItem .\dist -Filter '*.msi' |
    Sort-Object LastWriteTime -Descending |
    Select-Object -First 1

if (-not $msi) { throw "No MSI artifact found" }

# This command ACTUALLY installs the app: run ONLY in a test environment.
msiexec.exe /i $msi.FullName /L*v ".\msi-install.log"

# Inspect the log after installation completes.
Get-Item .\msi-install.log
```

`msiexec.exe /i` performs **install**; `/L*v` writes a **verbose log**. For unattended CI install checks, `/qn` may be added, provided it runs on a VM/agent **authorized for install/uninstall** and intentionally handles reboot/installer exit codes.

Common Windows Installer exit codes to recognize:

| Exit code | Common meaning | Handling |
|---|---|---|
| **0** | Success. | Verify application/shortcuts post-install, not exit code alone. |
| **3010** | Success, reboot required. | Flag reboot requirement; do not treat as a Java source bug. |
| **1603** | Fatal/generic installation error. | Inspect `msi-install.log` for exact error, permissions, file locks, or custom actions. |
| **1618** | Another Windows Installer process is running. | Serialize/wait for install jobs; do not run concurrently. |

**Do not** copy raw logs containing paths, usernames, install parameters, or environment details from customer machines onto public trackers. Manage log artifacts, retention, and access permissions as operational data.

### 11.3. Separating Application Logs from Installer Logs

| Scope | How to observe | Question to answer |
|---|---|---|
| **Java app** | Console (with `--win-console`), app logs, JFR, health checks. | Does the runtime start and do configs/resources/modules/threads work? |
| **jpackage build** | `jpackage --verbose`, `--temp`, WiX output. | Did WiX executable/extensions/custom resources build cleanly? |
| **Windows Installer** | `msiexec /L*v`, Windows Event Viewer, installer return codes. | Where did it install, and did UAC/policy/custom actions block it? |
| **Distribution/security** | Authenticode verification, checksums, release records. | Is the published artifact the exact version, untampered, and validly signed? |

**Do not use JFR to explain WiX error `WIX0144`**: that is an **installer build-tool error**, not a JVM runtime issue. Conversely, WiX build logs cannot replace JFR and application logs when an installed launcher starts yet hangs or hits GC/virtual-thread errors.

## 12. Versioning, Upgrade Identity, and Release Lifecycle

### 12.1. Product Identity and Version Are Two Different Things

Every Windows application needs a **stable product identity** and a **version that increments across releases**. `jpackage` provides `--name`, `--vendor`, `--app-version`, and `--win-upgrade-uuid`.

Example:

```text
Product:        SamplePkg
Vendor:         ExampleCo
Upgrade UUID:   a dedicated, UNCHANGING GUID for SamplePkg
Release N:      1.0.0
Release N+1:    1.0.1
Architecture:   Windows x64
Install scope:  per-user
```

When releasing a new version, preserve the **upgrade UUID** and name/vendor per the Windows Installer contract; update `--app-version` with a valid format. Remember that Windows Installer enforces **strict rules on version fields**—not every SemVer string (such as `-beta` suffixes or `+build` metadata) works verbatim in MSI product versions. Use **numeric components** compatible with `jpackage`/MSI, and represent release channels or build metadata elsewhere if needed.

### 12.2. What Must Be Tested in Upgrades

| Case | Test |
|---|---|
| Install `1.0.0`, then upgrade to `1.0.1` | New version replaces old per product policy; new launcher runs. |
| App is running when upgrade begins | Does the installer handle file locks / running instances sensibly? |
| Re-install the same version | Maintenance/repair behavior matches design. |
| User data exists in app directory | Update preserves user data; avoid storing mutable data in Program Files arbitrarily. |
| Migrating per-user to per-machine | Never assume Windows Installer switches scopes automatically; plan migration explicitly. |
| Uninstall application | Removes binaries/shortcuts cleanly; retains or deletes user data per stated policy. |
| New build fails | Tested rollback/reinstall procedure exists, rather than relying on keeping old MSIs forever. |

**Never place mutable user data under the installation folder inside `Program Files`** without a clear reason and permission model. For desktop data, consider appropriate user directories such as `%APPDATA%`/`%LOCALAPPDATA%` based on roaming/cache needs. An installer has authority to modify installation files, not to delete unrelated user data.

### 12.3. `--win-update-url` Is Not an Auto-Update System

`jpackage` has metadata options like `--win-update-url`, yet **declaring an update info URL does not build** download logic, signature verification, rollback, delta updates, or anti-downgrade protection. If a product needs auto-updates, design an **evaluated update channel**: HTTPS, signer/artifact hash verification, signed release metadata, anti-rollback version checks, and proper user permissions.

## 13. Security and Integrity of Installer Packages

### 13.1. Authenticode Signing

After building MSI/EXE, Windows release pipelines normally require **code signing** with an organization-managed certificate, depending on internal policy and distribution channels.

```text
Source + approved dependencies
             |
             v
      Build and test JAR
             |
             v
      jpackage with pinned JDK/WiX
             |
             v
      Verify content and installer test
             |
             v
      Sign artifact(s) with approved cert
             |
             v
      Verify signature + checksum
             |
             v
      Publish via controlled channel
```

`jpackage --vendor "ExampleCo"` **does not** sign anything. You need an organization-approved Windows signing tool/service (such as Windows SDK **SignTool** or a signing service/HSM) with an appropriate certificate chain and timestamping. **Never commit private keys, `.pfx` files with passwords, or signing tokens into repositories or CI logs.**

To **verify**, use PowerShell on the signed artifact:

```powershell
$installer = Get-ChildItem .\dist -File |
    Where-Object { $_.Extension -in '.msi', '.exe' } |
    Select-Object -First 1

if (-not $installer) { throw "Missing package" }
Get-AuthenticodeSignature $installer.FullName
Get-FileHash -Algorithm SHA256 $installer.FullName
```

**Inspect the actual `Status`/`SignerCertificate` fields**; the command completing without error **does not prove `Status == Valid`**. SHA-256 hashes identify artifacts, but **hashes do not establish origin authenticity** if delivered over an untrusted channel. In enterprise environments, verify signatures and release metadata independently.

**Never sign an installer and then modify it** (swapping resources or repackaging) without re-signing: any post-signing mutation invalidates the signature. Having a valid signature also **does not guarantee** SmartScreen won't display a warning; reputation and endpoint policies operate independently.

### 13.2. Managing Dependencies and Licenses

Installers can bundle **application JARs**, the JDK runtime, native DLLs, icons, and WiX-generated resources. Before releasing:

- Maintain an **SBOM** or inventory covering JDK vendor/build, libraries, native binaries, and versions.
- Check licenses for the **Java runtime, dependencies, WiX toolset/extensions, and toolchain** under your organization's commercial/distribution terms; build-time tools still carry license terms worth reviewing.
- Scan dependencies for vulnerabilities, verify signing chains and WiX package sources, and pin SHA-256/checksums when policy dictates.
- Keep **secrets, test databases, private certificates, CI tokens, and sensitive local configs** out of `--input`, `--resource-dir`, or archived `--temp` folders.
- Build installers for **Windows x64/ARM64** matching their native runtimes; never label a package "universal" without testing all target architectures.

**Do not mistake a bundled Java runtime for an unconditional distribution license.** Runtimes remain governed by the JDK distributor's terms; sparing users from installing a JDK is a technical convenience, not legal advice.

### 13.3. Privilege Model

An MSI may run elevated during installation depending on policy/UAC. Minimize unnecessary **custom actions**, avoid downloading/running scripts from unverified sources, and avoid writing executables into user-writable folders trusted by elevated services. With custom `--resource-dir` inputs, **review scripts and XML as privileged release code**, not harmless decorative assets.

## 14. CI/CD: Version Matrix and Quality Gates

### 14.1. Do Not Run One Local Build and Conclude Full WiX Support

To confirm that **JDK 24's WiX 4/5 support** continues working smoothly on newer JDKs, maintain at least these test combinations:

| Runtime/packaging JDK | Pinned WiX | Checks required | Notes |
|---|---|---|---|
| **JDK 25 LTS** | **WiX 4.x** | `app-image`, MSI, EXE, install/uninstall. | For project branches selecting WiX 4. |
| **JDK 25 LTS** | **WiX 5.x** | `app-image`, MSI, EXE, install/uninstall. | Main illustrative group in this lesson. |
| **JDK 27** | **WiX 4.x** | Re-verify CLI/runtime and installer compatibility. | Run JDK 27 build on Windows; do not assume identical results to JDK 25. |
| **JDK 27** | **WiX 5.x** | Re-verify templates, source conversion, signing, and upgrades. | Catches regressions on JDK upgrades. |
| **JDK/WiX outside matrix** | Other versions (e.g., WiX 6/7) | Perform separate evaluation if needed. | Never adopt newer versions merely because a global tool auto-updated. |

**This is a target test matrix to execute**, **not a report claiming those combinations already passed**. Organizational builds also depend on JDK vendor, OS image, architecture, Windows policies, and specific WiX extension versions.

### 14.2. Controlled Build Pipeline

```text
Source revision + locked dependencies
          |
          v
Windows runner with version-pinned JDK and WiX 4/5
          |
          v
Verify java/javac/jpackage/wix versions + extensions
          |
          v
Run application tests -> build JAR
          |
          v
Build app-image -> execute launcher -> smoke tests
          |
          v
Build MSI / EXE -> save verbose logs and manifests
          |
          v
Test VM: install -> launch -> upgrade/uninstall
          |
          v
Security scan -> sign -> verify -> hash -> release
```

**Build once, test across environments:** final artifacts need a **release identifier** tied to commit/JDK/WiX versions; never grab an identically named MSI from another job and treat it as equivalent.

### 14.3. PowerShell: Checking the Toolchain Before Building Installers

Below is a gate example for a **job using WiX 5.0.2**. If an organization uses WiX 4 or JDK 27, adjust expected versions according to the **approved matrix**:

```powershell
$ErrorActionPreference = 'Stop'
$expectedWix = '5.0.2'

$jpackageVersion = (jpackage --version | Out-String).Trim()
if ($LASTEXITCODE -ne 0) {
    throw "jpackage not available"
}
Write-Output "jpackage version: $jpackageVersion"

$actualWix = (wix --version | Out-String).Trim()
if ($LASTEXITCODE -ne 0 -or $actualWix -ne $expectedWix) {
    throw "Unexpected WiX version: $actualWix"
}

$extensions = wix extension list --global | Out-String
if ($LASTEXITCODE -ne 0) {
    throw "Cannot read WiX extensions"
}

if ($extensions -notmatch 'WixToolset.Util.wixext'
        -or $extensions -notmatch 'WixToolset.UI.wixext') {
    throw "Required WiX extensions not found"
}

Write-Output "Toolchain preflight passed"
```

**This gate checks only for the presence of extension names**, not executable binary integrity or exact version matching. In real CI, verify **versions of both extensions**, package origin, tool paths, and **actually build a minimal MSI** and test-install it. Do not treat `Toolchain preflight passed` as a substitute for integration testing.

### 14.4. Pre-Publish Checklist

- [ ] Build agent is **Windows** matching target product architecture; JDK vendor/build recorded.
- [ ] `javac` and `jpackage` come from the **intended JDK**, without mixing versions from `PATH`.
- [ ] WiX matches **pinned 4.x or 5.x**; `wix --version` and `wix extension list --global` verified.
- [ ] Version-matched **Util/UI extensions** installed, and `jpackage --type msi` clears `WIX0144`.
- [ ] Source passed application tests; JAR runs via `java -jar`, with all external dependencies and resources included.
- [ ] `app-image` runs on clean Windows without relying on a separate pre-installed JDK/JRE.
- [ ] Runtime includes all required **modules/native libraries/providers**; no resources accidentally stripped when shrinking image.
- [ ] Both **MSI and EXE** built from consistent metadata/version, not a stale app image.
- [ ] App metadata `--name`/`--vendor`/`--app-version`/`--win-upgrade-uuid` complies with policy.
- [ ] Tested **per-user/per-machine** matching the actual release type; verified Start Menu, Desktop, and uninstall.
- [ ] Ran **upgrade tests** from the prior version and checked user data, rollback, and no unintended side-by-side installs.
- [ ] Custom WiX sources in `--resource-dir` reviewed and tested against **WiX 4/5 schema** on the target JDK.
- [ ] No secrets/local credentials inside `--input`, `--resource-dir`, or `--temp` uploaded to artifact storage.
- [ ] Installer **digitally signed** if required by policy, signature verified, and release checksum recorded.
- [ ] Collection path exists for `jpackage`/WiX logs and `msiexec /L*v` logs with a data-retention policy.
- [ ] Verified **license compliance** for the runtime, toolchain, and distributed libraries.

## 15. Questions and Exercises

### Exercise 1 — Identifying Java 24 Changes

Explain why:

1. A Java 21 guide using `candle.exe`/`light.exe` should not be copied as the default packaging method for **JDK 25 + WiX 5**.
2. **JDK-8319457** not only adds detection of `wix.exe`, but also supports **converting custom WiX sources**.
3. If multiple WiX versions exist on a machine, `jpackage` picking the newest automatically can make CI builds **hard to reproduce**.

### Exercise 2 — Building an Application Image

Create `SamplePkg.java` and its JAR as in Section 5. Build an `app-image` with `--win-console`, run the launcher from `dist`, and compare **`Runtime.version()`** with the bundled Java runtime. Test on a VM with no external JDK.

**Question:** Why should this test run **before** trying MSI/EXE? Which errors are isolated away from WiX?

### Exercise 3 — WiX 4/5 Extensions

On a Windows build agent where toolchain edits are permitted, check:

```powershell
wix --version
wix extension list --global
```

If MSI build fails with `WIX0144` for `WixToolset.Util.wixext`, identify the exact missing extension name and CLI version, and install the **version-matched** extension. Then retry `--type msi --verbose`. Never change `javac --release` or fall back to WiX 3 as a "quick fix" for extension errors.

### Exercise 4 — MSI and EXE

Build both `msi` and `exe` from the **same app image**. Record filenames, SHA-256, JDK version, WiX version, and installation options. Compare UX on a Windows VM. Distinguish the **EXE setup** from the **EXE launcher** inside `app-image`.

### Exercise 5 — Upgrade Testing

Release `1.0.0`, then build `1.0.1` with the **same `--win-upgrade-uuid`**. Install the old version, upgrade to the new one, and check shortcuts, data, launcher, and registry/uninstall entries. Test with the **app running during upgrade** and with an unprivileged install session.

**Never reuse the same upgrade UUID across two different products.** Never generate a fresh UUID each release and claim upgrades were tested.

### Exercise 6 — Customizing WiX

Start with an MSI **without `--resource-dir`**. Add **just one** needed override file and use `--temp` to retain generated WiX sources. If an old custom `main.wxs` was authored in WiX 3 format, verify conversion to v4 schema; do not treat conversion alone as proof that custom actions work on WiX 5.

### Self-Check Questions

1. Was `jpackage` introduced for the first time in Java 24? Which **toolset** did JDK 24 add support for?
2. Why can't you build a Windows MSI directly via `jpackage --type msi` on Linux/macOS?
3. Distinguish `--type app-image`, `--type msi`, and `--type exe`.
4. Why does a **successful `app-image`** not guarantee **successful MSI install/uninstall**?
5. `wix --version` succeeds, yet `jpackage` reports `WIX0144` — what prerequisite is missing?
6. Why install **version-matched WiX extensions** and pin the WiX CLI in Windows CI?
7. When using `--app-image` to build an MSI, should you also pass `--main-jar`/`--input`?
8. What kind of app is `--win-console` meant for? Do desktop GUI apps need it?
9. How does `--win-upgrade-uuid` differ from `--app-version`?
10. Why does `--vendor "ExampleCo"` not replace code signing?
11. Why should custom WiX v3 XML not be used unchanged as a brand-new template for WiX 5?
12. Is a post-install `UnsatisfiedLinkError` always caused by WiX/Windows Installer?
13. If an MSI install fails with exit code `1603`, how should you collect logs?
14. Why does `--win-per-user-install` not guarantee bypassing Group Policy/UAC restrictions?
15. What steps confirm an installer is validly signed and free of secrets?

## 16. Official Sources and Summary

### Java / OpenJDK / Oracle

- [Oracle — JDK 24 Release Notes, JDK-8319457](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html): **`jpackage` supports WiX 4 and 5 on Windows**, selects newest detected WiX, converts WiX v3 custom sources to v4 schema.
- [Oracle — The Arrival of Java 24](https://blogs.oracle.com/java/the-arrival-of-java-24): brief overview of `jpackage` WiX changes in Java 24.
- [OpenJDK — JEP 392: Packaging Tool](https://openjdk.org/jeps/392): milestone when `jpackage` became an official tool in Java 16.
- [Oracle — `jpackage` Command, JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jpackage.html): Windows options of the first release supporting WiX 4/5.
- [Oracle — `jpackage` Command, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jpackage.html): syntax for `--input`, `--main-jar`, `--runtime-image`, `--type`, `--win-console`, and Windows MSI/EXE flags for the LTS baseline.
- [Oracle — `jpackage` Command, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jpackage.html): updated CLI docs, `--verbose` logging categories, runtime and platform options on newer JDKs.
- [Oracle — Packaging Overview, JDK 25](https://docs.oracle.com/en/java/javase/25/jpackage/packaging-overview.html): Windows formats, WiX requirement, `app-image`, and requirement to build **on the target OS itself**.
- [Oracle — Packaging Overview, JDK 27](https://docs.oracle.com/en/java/javase/27/jpackage/packaging-overview.html): confirms the app image → MSI/EXE pipeline still applies on current JDKs.
- [Oracle — Basic Packaging, JDK 25](https://docs.oracle.com/en/java/javase/25/jpackage/basic-packaging.html): app launcher, bundled runtime, per-user/per-machine install paths.
- [Oracle — Override jpackage Resources, JDK 25](https://docs.oracle.com/en/java/javase/25/jpackage/override-jpackage-resources.html): `--resource-dir`, `main.wxs`, `overrides.wxi`, `--temp`, and `--verbose`.
- [Oracle — `jlink` Command, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jlink.html): custom runtime images and module scoping.
- [Oracle — `jdeps` Command, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jdeps.html): analyzing module dependencies before building a runtime.

### WiX Toolset and Windows Installer

- [WiX Toolset — Get Started](https://docs.firegiant.com/wix/): using the WiX CLI/SDK and reference docs.
- [WiX — Extension and Custom Action Docs](https://docs.firegiant.com/wix/tools/wixext/): installing and using **versioned extensions**, `WixToolset.Util.wixext`, and `WixToolset.UI.wixext`.
- [WiX — `wix.exe` Command Reference](https://docs.firegiant.com/wix/tools/wixexe/): `wix extension add`, `list`, `build`, and checking tool versions.
- [NuGet — WiX CLI Versions](https://www.nuget.org/packages/wix/): verifying availability of **WiX 4.0.6 / 5.0.2** and newer WiX versions; why versions must be pinned in CI.
- [Microsoft Learn — Windows Installer](https://learn.microsoft.com/en-us/windows/win32/msi/windows-installer-portal): Windows Installer model, logging, component/upgrade semantics.
- [Microsoft Learn — `msiexec` command-line options](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/msiexec): `/i`, `/qn`, `/L*v`, and troubleshooting logs.
- [Microsoft Learn — SignTool](https://learn.microsoft.com/en-us/windows/win32/seccrypto/signtool): Windows Authenticode digital signing, signer/hash checks, and publishing.

### Summary

**Java 24 adds WiX 4 and WiX 5 support to `jpackage`**; on JDK 25 LTS/27, the practical workflow remains **build JAR → smoke-test `app-image` → generate MSI/EXE on Windows**. WiX 4/5 uses **`wix.exe` and an extension cache**, requiring pinned CLI/extension versions; missing **Util/UI extensions** can trigger `WIX0144`/exit 144 even when Java source is completely valid. `jpackage` supports custom WiX sources and **v3 → v4** conversion, yet custom actions and install/upgrade flows must still be tested. Before release, verify **version/upgrade UUID, runtime modules, installer logs, clean Windows VM install/uninstall, code signing, artifact hashes, and security/license policies**. A generated MSI/EXE is only a **build output**, not certification that the package works, is secure, or is ready to deploy.
