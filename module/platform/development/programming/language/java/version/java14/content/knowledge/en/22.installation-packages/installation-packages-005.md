# Per-User or Per-Machine Installation Options When Supported by `jpackage` (Java 16+)

> **Objective:** understand **per-user** (current Windows account only) and **per-machine** (system-wide) installation choices, properly use `jpackage --win-per-user-install` when creating native Windows installers, know default paths, administrator privilege needs, and testing workflows. Distinguish **installation scope** from installation location/directory, shortcuts, and output format. `jpackage` has been an **official feature since JDK 16** and remains supported in current Java releases; use JDK 17+ (examples verified on OpenJDK 24). Do not use the `jdk.incubator.jpackage` module or incubating-era JDK 14–15 workarounds.

## 1. Why Must Installation Scope Be Chosen?

For desktop Java applications packaged with `jpackage` as a **native installer**, installation scope affects which users can run the application, where **program files** are stored, the privileges required to install/upgrade/uninstall, as well as shortcut scope and deployment management.

Two modes to distinguish on **Windows**:

| Property | Per-user | Per-machine |
|---|---|---|
| Meaning | For the installing Windows account only | For the system/machine; multiple accounts can use it per granted permissions |
| How requested in `jpackage` | **With `--win-per-user-install`** | **Without `--win-per-user-install`** (Windows default) |
| Default location per Oracle JDK 25 | `C:\Users\<user>\AppData\Local\<app-name>` (equivalent under `%LOCALAPPDATA%`) | `C:\Program Files\<app-name>` (equivalent under `%ProgramFiles%`) |
| Install privileges | Typically installs within profile scope without elevation | Usually requires administrator/UAC privileges since it writes to a shared location |
| Management / upgrade scope | Tied to each user's profile | Suited for centralized machine-level management |
| Running under another account | Not automatically deployed to other profiles | Accessible from multiple accounts if permissions and app design allow |

**This is a build-time installer decision**, not an argument the user picks when the Java `main()` program starts running. Do not try to guess scope using `System.getProperty("user.home")`; that property describes the **current process's profile**, not reliably how the package was originally built.

**Distinguish privileges and scope:** "per-user" does not absolutely guarantee **no UAC prompt will ever appear** in every environment. Corporate policies, antivirus software, digital signatures, system services, other software, and package integration choices can impose extra requirements. "Per-machine" likewise does not mean every account gets access to all application data; file and data permissions are a separate concern.

## 2. Exact `jpackage` Options on Windows

Syntax to remember:

```powershell
# Native MSI for the current user:
jpackage --type msi ... --win-per-user-install

# Native MSI machine-wide (default):
jpackage --type msi ...

# --type msi can be replaced with --type exe on Windows:
jpackage --type exe ... --win-per-user-install
```

The `...` placeholders above are merely **shorthand notation**, not literal commands; full commands appear in Section 4. According to Oracle, `--win-per-user-install` tells the Windows installer to **install per user**. If omitted, the Windows installer is generated in **per-machine** mode. This flag belongs to **Windows platform options for creating the application package**, not a universal option across all operating systems.

**Do not assume:** adding `--win-per-user-install` to `--type app-image` creates a per-user installer. `--type app-image` only creates an **application directory with launcher/runtime** and does not perform an MSI/EXE-managed installation. To control installation scope, create a **native installer** (`msi` or `exe`) with the appropriate flag.

### Decision Flow

```text
Who needs the application installed?
          |
          +-- Single Windows account
          |      |
          |      +--> --type msi / exe
          |            --win-per-user-install
          |            (defaults under AppData\Local)
          |
          +-- Entire machine / shared use
                 |
                 +--> --type msi / exe
                       omit --win-per-user-install
                       (defaults under Program Files)
```

This section **does not** require installing both installers on the same machine. If the packages share the same name/version/upgrade identity, testing both variants on the same profile can interfere with version detection and uninstallation. Test on **two clean virtual machines or separate snapshots**.

## 3. Install Scope Differs from Directory, Shortcuts, and Privileges

The following options help **customize the experience**, but are not switches for choosing installation scope:

| Option | Effect | Automatically changes per-user/per-machine? |
|---|---|---|
| `--win-per-user-install` | Requests installation for the current account | **Yes**, this is the scope selector flag |
| Omitting the flag above | Windows installer defaults to per-machine | **Yes**, default selection |
| `--install-dir AppFolder` | Changes subfolder/name of install location per platform | **No** |
| `--win-dir-chooser` | Adds a directory chooser dialog in the Windows installer | **No** |
| `--win-shortcut` | Requests creating a desktop shortcut | **No** |
| `--win-menu` | Requests adding the app to the Start Menu | **No** |
| `--win-menu-group GroupName` | Picks Start Menu group (needs `--win-menu` to be meaningful) | **No** |
| `--win-shortcut-prompt` | Lets installer user decide on shortcuts when paired with related options | **No** |
| `--name`, `--app-version` | Package name and version | **No** |

**`--install-dir` is not a substitute for the scope flag.** Per `jpackage` documentation, on Windows it specifies a **relative subpath** under the Windows install location, whereas on Linux/macOS it can take an absolute install path. For example, `--install-dir Company\ScopeDemoApp` does not grant a non-admin user write access to `Program Files`, nor convert a per-machine installer into per-user.

Similarly, `--win-dir-chooser` only opens a UI to pick the **location**. It **does not grant directory permissions** and does not turn a per-machine package into per-user. You must test UAC flows, write permissions, shortcuts, and uninstallation for each mode.

### Administrator Privileges in Practice

- Per-machine typically writes to `Program Files` and shared install configuration; because this is a protected system location, it **normally** requires elevation.
- Per-user typically writes under `%LOCALAPPDATA%` for the installing user, so it **normally** works under a non-admin account when designed to use only user-scoped resources.
- Installing a Java launcher into AppData **does not** bypass security policies, GPOs, AppLocker/WDAC, or internal software allowlisting.
- If the app needs to install a background service, driver, firewall rule, or write to HKLM, **do not assume** those tasks will succeed just because `--win-per-user-install` is enabled. Deployment design must be evaluated separately.

## 4. Standard Example: Building Two Alternative Installers from the Same Java JAR

This example uses a **tiny Java 17+ application** and two packaging configurations on Windows. The Java code, JAR, and app image were compiled and run on OpenJDK 24 Windows. **No real MSI was generated in this verification environment due to the lack of a WiX toolchain**; the MSI commands follow syntax supported by current `jpackage` documentation and must be run on a Windows machine with compatible WiX.

### 4.1. Standalone Java Source

Create **`src\ScopeDemoApp.java`** containing:

```java
public final class ScopeDemoApp {
    public static void main(String[] args) {
        System.out.println("application=ScopeDemoApp");
        System.out.println("args=" + args.length);
    }
}
```

The program does not know on its own whether it was installed per-user or per-machine; it merely verifies the launcher runs. Scope is a **property of the generated package**, not of the Java bytecode.

**Deterministic stdout when running the JAR or launcher with no arguments:**

```text
application=ScopeDemoApp
args=0
```

This was verified via `java -jar` and the `jpackage --type app-image` launcher on Windows.

### 4.2. Building the JAR and Two MSI Variants

The commands below are for **Windows PowerShell**, run in a **clean** project directory. The trailing backtick is PowerShell's line continuation character and cannot be used verbatim in Bash.

```powershell
# Run in Windows PowerShell, inside a fresh project directory.
New-Item -ItemType Directory -Force -Path `
    src,classes,input,dist-user,dist-machine | Out-Null

# Save the Java code from Section 4.1 into src\ScopeDemoApp.java.
javac -encoding UTF-8 -d classes src\ScopeDemoApp.java
jar --create --file input\ScopeDemoApp.jar `
    --main-class ScopeDemoApp -C classes .

# Verify the JAR before creating installers:
java -jar input\ScopeDemoApp.jar

# OPTION A: Build MSI for a single Windows account.
jpackage --type msi `
    --name ScopeDemoApp `
    --input input `
    --main-jar ScopeDemoApp.jar `
    --main-class ScopeDemoApp `
    --app-version 1.0.0 `
    --dest dist-user `
    --win-per-user-install `
    --win-menu `
    --win-shortcut

# OPTION B: Build MSI with machine-wide scope.
# This is an ALTERNATIVE to A; do not install both with the same name/version.
jpackage --type msi `
    --name ScopeDemoApp `
    --input input `
    --main-jar ScopeDemoApp.jar `
    --main-class ScopeDemoApp `
    --app-version 1.0.0 `
    --dest dist-machine `
    --win-menu `
    --win-shortcut
```

Both options use the **exact same input JAR**. The two variants differ in package scope, not Java source code:

- **Option A (per-user):** includes `--win-per-user-install`. The installer will request user-scoped installation, defaulting under `%LOCALAPPDATA%`.
- **Option B (per-machine):** **omits** that flag. The installer will be built for machine-wide scope, defaulting under `%ProgramFiles%`.

The two commands are **two build/QA alternatives**, **not an instruction to install both at once**. `--win-menu` and `--win-shortcut` illustrate Start Menu/Desktop integration; they do not determine install scope. `--app-version 1.0.0` is the application version, **not** the JDK version.

**Environment note:** building `msi`/`exe` on Windows typically requires a **WiX Toolset** compatible with the running JDK version. Without WiX, `jpackage` may fail with a toolchain error; that is not proof that `--win-per-user-install` is unsupported. Run `jpackage --help` to check platform flags and `jpackage --version` to check the tool version. Use a Windows CI/VM with matching WiX and permissions to test installers.

### 4.3. End-to-End Verified Portion

On Windows JDK 24, an equivalent temporary project was compiled with `javac`, packaged into a JAR with `jar`, run via `java -jar`, packaged with `jpackage --type app-image`, and executed via the Windows launcher. Exact results:

```text
--- java -jar ---
application=ScopeDemoApp
args=0
launcherExists=True
--- app image launcher ---
application=ScopeDemoApp
args=0
jpackageTypeHelpHasPerUser=True
```

The `application` and `args` lines are **Java program stdout**; `launcherExists` and `jpackageTypeHelpHasPerUser` are **PowerShell check results**. This confirms the JAR/launcher work and that the `jpackage` version supports the option, **not that an MSI built or installed successfully**.

Once an MSI is built on a machine with WiX, next verify the exact **`.msi`/`.exe` file**, **scope**, install folder, and app presence in the installed apps list.

## 5. Practical Scope Testing Workflow on Windows

**Do not decide QA based solely on `jpackage` returning exit code 0.** Each installer variant must be test-installed and uninstalled in a clean environment.

### Per-User: Test with a Standard Account

1. Use a **clean Windows VM/snapshot**, with a standard account outside Administrators if the environment allows.
2. Run the installer built with `--win-per-user-install`.
3. Confirm the install directory sits under the corresponding profile, e.g., `%LOCALAPPDATA%\ScopeDemoApp` when `--install-dir` is not customized.
4. Run the launcher, verifying functionality, shortcuts, and bundled resources.
5. Sign in to **another Windows account**: do not assume the app is registered or pre-installed for that account.
6. Uninstall via the appropriate OS mechanism, verifying shortcuts and leftover files.
7. Test installing the next version **with the same scope** and verify upgrade behavior.

### Per-Machine: Test with Admin and Standard Users

1. Restore a snapshot or use a **different** clean VM.
2. Run the installer without `--win-per-user-install`.
3. Observe elevation/UAC prompts and policy behavior.
4. Confirm the default directory is under `%ProgramFiles%\ScopeDemoApp` (or configured path).
5. Under a standard user account, test running the installed launcher and **permitted** tasks without trying to write into the install folder.
6. Verify Start Menu/Desktop behavior, uninstallation, upgrades, and shared files/data per design.
7. Test interaction with antivirus, Windows policies, and application data used across multiple accounts.

### Quick Path Checks in PowerShell

```powershell
# Paths advertised by the OS for the test account/machine:
$env:LOCALAPPDATA
$env:ProgramFiles

# Examples if the app uses the defaults above:
Test-Path "$env:LOCALAPPDATA\ScopeDemoApp"
Test-Path "$env:ProgramFiles\ScopeDemoApp"
```

These `Test-Path` lines are **not an absolute rule** for proving scope in every installer because `--install-dir` or UI choices can alter paths. Combine **package metadata**, actual install behavior, shortcuts, uninstall status, and checks from another account. Do not rely on `HKLM/HKCU` as a single heuristic without verifying the behavior of that exact installer/JDK.

**Do not deploy test installers onto real user machines.** Use test machines/VMs and snapshots to avoid overwriting production software, causing upgrade conflicts, or requiring unnecessary admin privileges.

## 6. Switching from Per-User to Per-Machine (or Vice Versa)

**Do not assume flipping one flag and bumping the version safely migrates data.** Changing scope is a **deployment strategy change**:

- **Installer identity / upgrades:** on Windows, name, version, and upgrade identifier affect how Windows Installer recognizes existing installations. `jpackage` provides `--win-upgrade-uuid` for upgrade strategy; do not change it arbitrarily or share the same identity across two variants without testing.
- **Application data:** installing in `Program Files` vs. `AppData\Local` does not dictate where **user configuration and data** are stored. Separate writable data from code/runtime folders, using a data directory matching the scope.
- **Multiple accounts:** when migrating from per-user installs to one machine-wide install, each profile may have separate settings, caches, or older versions. One machine could hold **multiple per-user installations**.
- **Shortcuts and uninstallation:** switching scope can leave behind shortcuts or uninstall entries from the old scope if no migration plan exists.
- **Enterprise policy:** machine-wide installs typically align with IT/deployment tools; per-user installs might be blocked by policies restricting executables running from AppData.

Safe workflow: inventory old profiles/installs -> determine identity and removal plan -> back up/migrate data appropriately -> test upgrade/uninstall in a VM -> roll out under control. Do not recommend manual registry edits or deleting profile data just to "fix" scope.

## 7. Operating Systems Other Than Windows: `--win-per-user-install` Does Not Apply

Per current `jpackage` documentation, `--win-per-user-install` is a **Windows-only option**, not a shared flag for macOS `pkg`/`dmg` or Linux `deb`/`rpm`.

| Platform | Common package types | What to understand about scope |
|---|---|---|
| **Windows** | `msi`/`exe` | Has `--win-per-user-install`; omitting it defaults to per-machine |
| **Linux** | `deb`/`rpm` | Native packages are typically managed by a system-level package manager; Oracle `jpackage` defaults to `/opt/<app-name>`; no equivalent `--linux-per-user-install` |
| **macOS** | `pkg`/`dmg` | `jpackage` publishes no symmetric `--mac-per-user-install`; Oracle default is `/Applications/<app-name>`; install/copy flows and privileges depend on format and OS mechanisms |

**Alternative when per-user deployment is desired on Linux/macOS:** consider distributing **`--type app-image`** (an `.app` bundle on macOS, an application folder on Linux) so users place it in their own location **where OS policy allows**. This is bundle distribution/copying, **not** the managed per-user install feature of MSI.

On macOS, users can drag an `.app` from a DMG into an appropriate `Applications` directory if permitted; `pkg` has its own permission/target and signing rules. Do not assume a Windows flag controls macOS installers.

On Linux, DEB/RPM tie into system administration and package manager privileges; do not simply change the path to a home directory and claim you made an equivalent "per-user `.deb`/`.rpm`." If genuine user-level deployment is needed, pick a fitting distribution technology or an app image with its own management process.

**Cross-platform note:** `jpackage` does not support building Windows installers from macOS/Linux or vice versa directly. Build on the matching OS/architecture and check `jpackage --help` on the build host to see available platform-specific options.

## 8. Common Mistakes

| Mistake | Cause | How to fix |
|---|---|---|
| Omitting `--win-per-user-install` while expecting a user installer | Windows defaults to **per-machine** | Explicitly include the flag in user-scope build configs |
| Using `--win-per-user-install` with `--type app-image` and treating it as an installer | App image creates no installation workflow | Choose `--type msi`/`exe` when a native installer is needed |
| Using `--install-dir` or `--win-dir-chooser` to change scope | They only customize path/installer UI | Use the right scope flag and QA permissions |
| Assuming per-user never requires elevation | Enterprise/system tasks have separate policies | Test with a standard account on clean Windows |
| Assuming per-machine automatically shares data across all profiles | Shared code/runtime does not mean shared settings/data | Explicitly design app data as per-user or per-machine |
| Installing both user/machine packages with same name/version causing conflicts | Package identity and upgrade strategy untested | Test separately on VMs, plan migration and uninstall |
| Typing Windows flags in Linux/macOS jobs | Platform-specific flags do not exist there | Use OS-specific packaging flows |
| Build succeeded but launcher fails | Missing Java module, JAR, resources, or native libraries | Run post-install smoke tests |
| MSI fails to build despite valid syntax | Missing compatible WiX toolchain or build permissions | Check `jpackage --help`, WiX/JDK versions, and logs |
| Installed into `Program Files` and app crashes writing files there | Code directory is normally read-only to standard users | Store runtime data in a valid data directory instead of beside the launcher |
| Keeping passwords/tokens in `--arguments` or staging files | Installer/payload configuration can be extracted | Use environment-appropriate secret management |
| Switching scope without updating the release process | Shortcuts, uninstall, deployment, and upgrades may differ | Test each variant before distribution |

## 9. QA and Release Checklist

1. Use **JDK 17+** and run `jpackage --version` and `jpackage --help` on the Windows build host.
2. Build the JAR/module and verify main class, resources, and dependencies before packaging.
3. Choose **native installer** `--type msi` or `--type exe`; do not confuse with `--type app-image`.
4. **Choose scope at build time:** include `--win-per-user-install` for per-user, omit it for per-machine.
5. For path/shortcut customization only, use `--install-dir`, `--win-dir-chooser`, `--win-shortcut`, `--win-menu` as intended; **never** rely on them to alter scope.
6. Specify version, name, and upgrade strategy explicitly; do not ship two variants sharing an identity without testing interactions.
7. Build the installer on a **Windows machine with WiX** compatible with the JDK; do not cross-build from another OS.
8. **QA on clean VMs:** standard user for per-user; admin and standard user for per-machine, checking UAC and policies.
9. Verify install path, launcher, Java runtime, Start Menu/Desktop shortcuts, data files, and write permissions.
10. Verify uninstallation, upgrades, and scenarios where another scope of the same app is present.
11. If deploying to Linux/macOS, use proper OS-specific installers/app-images; do not inject Windows flags into scripts.
12. Keep secrets out of JARs/packages and evaluate code signing, package signing, and data security.
13. Only mark an installer "tested and passing" after **installing, running, uninstalling, and upgrading** in the target environment; syntax checks or running an app image alone are insufficient.

## Official References

- Oracle Java SE 25, `The jpackage Command` — Windows options `--win-per-user-install`, `--win-dir-chooser`, `--install-dir`, `--win-shortcut`: https://docs.oracle.com/en/java/javase/25/docs/specs/man/jpackage.html
- Oracle Java SE 25, `Basic Packaging` — default install directories for Windows Program Files / AppData Local, Linux `/opt`, and macOS `/Applications`: https://docs.oracle.com/en/java/javase/25/jpackage/basic-packaging.html
- Oracle Java SE 25, `Manage the Installation of Your Application` — `--install-dir`, `--win-dir-chooser`, and shortcuts: https://docs.oracle.com/en/java/javase/25/jpackage/manage-installation.html
- Oracle Java SE 17, `The jpackage Command` — confirming stabilized syntax in the LTS JDK release: https://docs.oracle.com/en/java/javase/17/docs/specs/man/jpackage.html
- OpenJDK JEP 392, `Packaging Tool` — `jpackage` official since JDK 16: https://openjdk.org/jeps/392