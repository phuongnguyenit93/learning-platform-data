# Testing Installation on a Clean Machine with Restricted User Permissions

> **Chapter:** Native Installers  
> **Scope:** Testing installation, first launch, upgrade, and uninstallation of Java applications on a machine without a development environment, using an account without administrative privileges. The lesson focuses on native installers created with jpackage, differences between per-user and per-machine installations on Windows, macOS, and Linux, and criteria to confirm the application does not demand privileges beyond its design.

## Learning Objectives

After this lesson, you will be able to:

1. Prepare a clean virtual machine and a standard user account for installer testing.
2. Distinguish application images, native installers, and per-user/per-machine installation scopes.
3. Choose suitable test scenarios for Windows, macOS, and Linux.
4. Verify the application runs using its bundled runtime without requiring a separate JDK installation.
5. Check write permissions, shortcuts, file associations, user data, and updates.
6. Confirm the installer requests administrative privileges only when appropriate and fails safely when privileges are lacking.
7. Build a repeatable clean-machine test matrix for CI or pre-release verification.

## 1. Why Must You Test on a Clean Machine?

Developer machines typically already have JDKs, native libraries, environment variables, admin rights, build tools, and auxiliary software installed. An application can run smoothly on that machine even if the installer is missing files, misconfigured, or accidentally depends on pre-existing environment state.

A clean machine uncovers bugs masked by developer environments:

- The application mistakenly invokes Java from `PATH` instead of the bundled runtime.
- The installer is missing JARs, modules, resources, icons, or native libraries.
- The application writes configuration into a read-only installation directory.
- Shortcuts or file associations are created machine-wide even when the user installed only for their own account.
- Installation scripts try to write to system directories or registry hives requiring administrative rights.
- Updates/uninstallation fail when the account is not an administrator.
- The application needs network access or system packages but fails silently on restricted machines.
- The installer only works when the machine already has a JDK or external runtime installed.

Testing with a restricted account also validates the principle of least privilege: a typical desktop application should run under the logged-in user's permissions, without requiring elevation just to write logs, save settings, or update that account's own data.

## 2. Distinguishing Application Images from Native Installers

`jpackage` packages Java applications into self-contained application images or platform-native installers. It can build a runtime with `jlink` and bundle that runtime into the application package, freeing users from installing a separate JDK.

Common output types:

| Platform | Native Installer/Package | Application Image |
| --- | --- | --- |
| Windows | `exe`, `msi` | Application directory with launcher and runtime |
| macOS | `dmg`, `pkg` | `.app` bundle |
| Linux | `deb`, `rpm` | Application directory with launcher and runtime |

An application image is a runnable application directory once placed in an appropriate location. It does not by itself deliver the full installation experience such as package registration, shortcuts, file associations, or uninstall entries.

Native installers integrate with the operating system's distribution mechanisms. However, installation scope depends on package type, destination path, and account privileges.

### jpackage in Modern JDKs

`jpackage` was finalized as a standard tool in JDK 16 via JEP 392. When designing tests today, rely on documentation and runtimes of supported JDKs; do not depend on preview builds or obsolete legacy packaging methods.

A key rule of `jpackage` is that native packages must be built on the target platform. To release for Windows, macOS, and Linux, you need corresponding build pipelines on each OS. Never build a Windows package on Linux and treat it as a releasable Windows artifact.

### A Bundled Runtime Does Not Eliminate All OS Dependencies

Bundling a Java runtime eliminates the dependency on a pre-installed JDK/JRE. The application may still require native libraries or other OS components, such as graphics libraries, codecs, drivers, certificate stores, or system packages.

Therefore, the clean machine must have no external JDK to properly test the bundled runtime, yet still have the OS version and base libraries within the product's supported matrix.

## 3. Understanding Installation Scope and User Permissions

There are two primary scopes:

| Scope | Typical Location | Who Sees the Application? | Typical Permissions Needed |
| --- | --- | --- | --- |
| Per-user | Directory under user profile | Current account | Can be installed by a standard user if destination and installer support it |
| Per-machine | System directory or shared location | Multiple accounts on the machine | Usually requires administrator/root or equivalent elevation |

Do not judge whether an installer is per-user solely from its filename. Verify build options, actual install paths, shortcuts, registry/package database state, and behavior when running under a standard user account.

### Common Default Locations of jpackage

| Operating System | Typical Default Install Location |
| --- | --- |
| Windows | `C:\Program Files\<application>` |
| Windows with `--win-per-user-install` | `%LOCALAPPDATA%\<application>` |
| macOS | `/Applications/<application>.app` |
| Linux | `/opt/<application>` |

System locations usually disallow writes by standard users. `--install-dir` can be configured, yet changing a path does not automatically turn every installer type into a per-user package. Check actual package behavior and directory permissions on real operating systems.

## 4. Preparing a Clean Machine and Test Accounts

### Creating a Restorable Baseline

Use a VM or dedicated test device capable of restoring snapshots. Every fresh install test run should start from the same baseline.

Record in the baseline:

- Operating system, version, patch level, and CPU architecture.
- Language, locale, time zone, and regional formats.
- Account type: standard user or administrator.
- JDK/JRE state: no external Java installed when testing the bundled runtime.
- Network state: online, proxy, firewall, or offline per scenario.
- Free disk space.
- Security policies affecting installation, running downloaded files, or shortcut registration.
- Absence of any leftover older app versions, config files, or data directories.

Do not use an administrator account and simply dismiss UAC prompts to simulate a standard user. Test accounts must genuinely not belong to administrative groups and must lack elevation rights during evaluated scenarios.

### Two Accounts to Maintain

- **Standard user:** lacks administrative privileges; used to test per-user install, launch, updates, and uninstall within account scope.
- **Administrator/root:** used for machine-wide installation scenarios, system package updates/removal, and verifying administrative privileges are requested when appropriate.

Separating both roles clarifies which workflows serve everyday users and which require administrators.

### Recording Evidence

For every test run, record:

- Exact artifact and checksum.
- Application version, installer version, and build ID.
- Screenshots of installation steps and permission prompts.
- Installer logs and application logs.
- Created/deleted file paths.
- Exit codes of install/uninstall commands if run via CLI.
- Outcomes of first launch, upgrade, and uninstallation.
- Account and privileges used.

## 5. Platform and Permission Matrix

A basic matrix should cover at least these cases:

| Platform | Account | Artifact | Outcome to Verify |
| --- | --- | --- | --- |
| Windows | Standard user | Per-user MSI/EXE | Installs into profile, no admin needed, shortcuts belong to user |
| Windows | Standard user | Per-machine installer | Prompts for elevation or declines cleanly; leaves no partial install |
| Windows | Administrator | Per-machine MSI/EXE | Installs to system location, usable by multiple users per design |
| macOS | Standard user | DMG containing `.app` | Copies to user-writable folder and runs per security policy |
| macOS | Standard user | PKG installing to system location | Prompts for proper authentication/rights; leaves no partial writes if denied |
| macOS | Administrator | PKG | Installs and removes within system scope |
| Linux | Standard user | System DEB/RPM | Package manager reports insufficient permissions; makes no partial system changes |
| Linux | Standard user | Archive application image | Extracts into home directory and runs without `sudo` |
| Linux | Root/administrator | DEB/RPM | Installs into `/opt`, registers package, and removes via package manager |

Not every product needs to ship both installation scopes. The matrix must reflect the chosen distribution model and verify scenarios where users lack required privileges.

## 6. Windows: Testing Per-User and Per-Machine Installations

### Per-User Installation with jpackage

On Windows, `--win-per-user-install` requests installation for the current account. The default application location with this option is under `%LOCALAPPDATA%`.

Example creating a per-user MSI:

```powershell
jpackage --type msi --name SampleDesk --app-version 1.2.0 --input build\input --main-jar sample-desk.jar --main-class com.example.Main --win-per-user-install --win-menu --win-shortcut --dest dist
```

The example illustrates only key options; substitute your JAR name, main class, and paths with your application artifacts. Build the package on Windows using matching JDK and packaging tools.

### Test Steps with Standard User

1. Log in with an account not in the Administrators group.
2. Run the per-user installer.
3. Confirm the installer does not unexpectedly ask for admin rights.
4. Confirm the app resides in the profile directory, not in Program Files.
5. Confirm Start Menu/Desktop shortcuts belong only to the current account.
6. Launch the application via shortcut and directly via launcher.
7. Log out, log in with another account, and confirm the per-user app does not appear as a shared application.
8. Uninstall using the installing account; verify only app files are removed and user data is kept per policy.

### Checking Windows Locations

For per-user installations, verify:

- `%LOCALAPPDATA%` or configured path.
- Shortcuts in the user's Start Menu and Desktop.
- Per-user registry entries if the installer registers app details.
- No writes to `HKLM` or Program Files when the design requires no admin privileges.
- No modifications to `PATH`, `JAVA_HOME`, or machine-wide environment variables unless explicitly required.
- Logs and user config are written into the profile, not into a read-only install directory.

### Per-Machine Installation and Rejection Scenarios

Run a machine-wide installer as a standard user. A valid outcome is either the OS requesting elevation or the installer declining cleanly with a clear message. After the user cancels or denies UAC:

- No orphaned shortcuts or uninstall entries remain.
- No broken partial installation folder left behind that cannot be removed.
- No partial system files written.
- A message explains that an administrator is required for machine-wide installation.

Then re-run as administrator and confirm machine-wide installation works properly. Never substitute admin run success for standard user test results.

## 7. macOS: Distinguishing DMG and PKG

### DMG Containing an Application

DMG is a disk image used to distribute a `.app` bundle. For non-admin scenarios, verify users can open the DMG and copy the application into a directory they own, such as `~/Applications`, if device policies allow.

Test:

1. Use a standard user account without an admin password.
2. Open the released DMG.
3. Copy `.app` to a user-writable folder.
4. Eject the DMG and launch the app from the copied location.
5. Confirm the app still runs after ejecting the DMG.
6. Inspect Gatekeeper, code signing, and notarization status of the released artifact.
7. Confirm first launch does not require writing to `/Applications` or system folders.

DMG does not guarantee the app runs on every machine. Signatures, notarization, quarantine, CPU architecture, and device management policies can all affect behavior. Do not bypass Gatekeeper or strip quarantine attributes just to make tests pass; test the exact artifact users download.

### PKG Installing to System Locations

PKGs commonly install applications into locations like `/Applications`. If the package or install scripts must write to system locations, standard users must be prompted for appropriate authentication/rights.

Test both branches:

- User supplies valid credentials: installation completes and app runs.
- User lacks privileges or cancels authentication: installer stops cleanly without leaving bundles or package receipts in an inconsistent state.

If the product must support users without admin rights, consider distributing a DMG so they can copy the app to personal folders. Never claim a PKG is per-user merely because a standard user can open the file.

### Signatures and First Launch

When releasing macOS apps to external users, verify code signing, package signing, and notarization per product distribution workflows. `jpackage --mac-sign` supports signing bundles/packages when a matching signing identity exists; notarization is a separate distribution step and must be verified on the final artifact.

Confirm the app does not write data inside the `.app` bundle itself. Configuration, logs, caches, and user data belong in the user's home directories such as `~/Library/Application Support`, `~/Library/Preferences`, or `~/Library/Caches`.

## 8. Linux: System Packages vs. Installing in Home

### DEB/RPM Are System Packages

`jpackage` can generate DEB or RPM packages. The default application location is `/opt/<application>`, which is system-scoped. Installing system packages via a package manager typically requires `root` or equivalent elevation.

Test with a standard user:

1. Attempt installing the DEB/RPM per documented steps.
2. Confirm the package manager reports insufficient permissions.
3. Confirm no files in `/opt`, `/usr/share/applications`, or the package database are partially altered.
4. Confirm messaging instructs users to contact an administrator or use a per-user option if supported.

Then install the package as root/administrator in a separate test pass. Check the package database, launcher, shortcuts, and removal via the package manager.

### Per-User Installation with an Application Image

If Linux must support users without `sudo`, you can distribute the application image produced by `jpackage --type app-image` as an archive. This is a self-contained app bundle for users to extract into their home directory; it is not a DEB/RPM and does not register a system package.

Example creating an application image:

```bash
jpackage --type app-image --name SampleDesk --input build/input --main-jar sample-desk.jar --main-class com.example.Main --dest dist
```

Users can extract it into a directory they own, such as `~/.local/opt/SampleDesk`, and run the launcher inside `bin`. For desktop menu integration, create a desktop entry in `~/.local/share/applications` per desktop environment conventions pointing `Exec`/`Icon` to paths in home.

To invoke the launcher from a terminal, place a wrapper or symlink in `~/.local/bin` and add that folder to that user's own `PATH`. Never modify `/usr/bin`, `/etc/profile`, or machine-wide `PATH` in a per-user flow.

### Testing Across Desktop Environments

Linux has diverse package managers and desktop environments. Test across the Linux distribution matrix the product commits to supporting, such as Debian/Ubuntu systems using DEB and Fedora/RHEL-compatible systems using RPM. Beyond installation, check:

- Launcher starts from both terminal and menus.
- `.desktop` file contains valid `Exec` and `Icon` paths.
- Application does not write to `/opt` after launching.
- User data resides in XDG directories or appropriate home paths.
- Package dependencies are properly declared and clear messages appear if system libraries are missing.

## 9. Verifying the Bundled Runtime on a Machine Without Java

One goal of `jpackage` is creating an application image containing an appropriate Java runtime. The clean machine must have no external JDK/JRE installed when executing this scenario.

Check:

1. Confirm `java -version` finds no external Java or configured runtime.
2. Install or extract the application following the target flow.
3. Launch using the `jpackage`-generated launcher.
4. Confirm the app uses the runtime inside the application image.
5. Verify required modules, resources, providers, fonts, and native libraries.
6. Exercise primary functional flows rather than only checking that a window appears.
7. Confirm logs report the bundled Java version if the app has diagnostic output.

Do not assume the bundled runtime includes every OS native library. Verify non-Java prerequisites the app genuinely needs and document them clearly in installation guides.

## 10. Verifying Write Permissions and Data Locations

Desktop applications must never write logs, caches, configuration, or user databases into a read-only install directory. This is especially critical when installed to Program Files, `/Applications`, or `/opt`.

| Operating System | Typical User Data Locations |
| --- | --- |
| Windows | `%APPDATA%`, `%LOCALAPPDATA%` |
| macOS | `~/Library/Application Support`, `~/Library/Preferences`, `~/Library/Caches` |
| Linux | `XDG_CONFIG_HOME`, `XDG_DATA_HOME`, `XDG_CACHE_HOME`; defaults usually under `~/.config`, `~/.local/share`, `~/.cache` |

Test with a standard user account:

- Launch the app after installation.
- Create user configuration and data.
- Close the app, reopen it, and confirm data persists.
- Set the installation directory read-only if aligned with the deployment model.
- Confirm the app does not attempt writing into the runtime or install directory.
- Confirm another account cannot read private data when protection is required.

If the application must update program files inside the install directory, design the updater with its own privilege model. Never require a desktop application to run permanently elevated just to replace files inside Program Files or `/opt`.

## 11. Testing Install, Upgrade, and Uninstall

Clean machines test only fresh installs. Release installers must also be tested against previously installed state.

### Fresh Install

- No old folders or packages present.
- No external JDK present.
- Account has appropriate privileges.
- Installer completes or declines per intended scope.
- Launcher and shortcuts work.
- App runs and creates data in valid locations.

### Same-Scope Upgrade

Install the older version first, then upgrade to the new version using the same account and installation scope.

Check:

- Installer accurately recognizes the old product.
- No unintended duplicate installations are created.
- Shortcuts continue pointing to the new launcher.
- Bundled runtime is properly updated.
- User config and data are preserved per policy.
- Running app instances are handled cleanly: prompting to close, deferring updates, or reporting recoverable errors.
- If upgrade fails, the previous version remains in a known state with a recovery path.

Do not treat user A's per-user install and a per-machine install as the same upgrade scope. Test scope transitions separately if the product supports them.

### Uninstall

Uninstall using the same account/privileges used to install. Verify:

- Launchers, shortcuts, and file associations are removed per scope.
- Package database or uninstall entries are updated.
- Program files and runtime are removed.
- User data is preserved or deleted per published options.
- Shared files or another account's data are not deleted.
- No unintended services, scheduled tasks, daemons, or background processes remain.
- Uninstallation does not require higher privileges than installation, unless explicitly documented by the product.

### Reinstall and Rollback

After uninstalling, test reinstalling the same version and upgrading from an older version. If rollback is supported, confirm data and config formats remain compatible with the restored version.

## 12. Error Scenarios and Permission Boundaries

Clean machines must test both success paths and permission-denied paths.

| Scenario | Expected Outcome |
| --- | --- |
| Standard user installs valid per-user package | Installs cleanly within account scope |
| Standard user runs per-machine installer | Prompts for admin rights or declines clearly |
| User cancels UAC/authentication | No partial install or inconsistent system state |
| Destination directory lacks write permission | Reports blocked path accurately; does not silently fall back to another system folder |
| Insufficient disk space | Install fails cleanly, leaving no broken partial package |
| Network blocked | If installer needs no extra downloads, install succeeds; if network dependency exists, reports clearly |
| Missing system native library | Error is logged with prerequisite guidance |
| Corrupted installer or checksum mismatch | Refuses to proceed installing invalid artifact |
| Invalid or untrusted signature | OS shows warning per policy; do not instruct users to bypass checks |
| Another account runs per-user app | Does not see first account's private shortcuts/install |
| Uninstall while app is running | Defined behavior, leaving no dangling files or processes |

Do not attempt bypassing OS policies during testing. The goal is verifying the product handles missing privileges clearly, safely, and supportably.

## 13. Verifying Signatures, Origin, and Integrity

Clean machines are the ideal place to verify the trust experience of downloaded artifacts:

- Installer carries a valid signature per platform release processes.
- Publisher/Developer ID displays the right brand.
- Downloaded checksum matches the released artifact.
- Package version and application version are consistent.
- No install scripts write files outside the expected list.
- No undeclared secondary components are downloaded and executed.
- Installation logs contain no passwords, tokens, or sensitive data.

On Windows, check Authenticode signatures and app-protection prompts on real release builds. On macOS, check code signing, package signing, and notarization if distributed outside the App Store. On Linux, check repository checksums/signatures or package signatures per distribution channel.

A valid signature does not replace permission testing. A signed package may still require admin rights for machine-wide installation.

## 14. Automating Tests in CI

Pipelines can be divided into stages:

```mermaid
flowchart TD
    A["Build application"] --> B["Create runtime and application image with jpackage"]
    B --> C["Create native package on each OS"]
    C --> D["Verify signature and checksum"]
    D --> E["Restore clean machine snapshot"]
    E --> F["Log in as standard user"]
    F --> G["Run per-user scenario or test per-machine install"]
    G --> H["Check paths, write permissions, and shortcuts"]
    H --> I["Run app without external JDK"]
    I --> J["Verify data, upgrade, and uninstall"]
    J --> K["Archive logs, screenshots, and results"]
    K --> L["Review release criteria"]
```

### Automation Principles

- Maintain separate snapshots for each operating system, version, and architecture.
- Restore snapshots before every fresh install test.
- Run standard user tests under an account genuinely lacking administrative rights.
- Run admin tests separately for machine-wide installations.
- Never reuse a user profile containing stale data when testing fresh installs.
- Collect installer logs, event logs, and filesystem diffs.
- Test signed release artifacts, not just internal build folders.
- Store results indexed by OS, architecture, installer type, and installation scope.

UI automation can drive installer wizards and shortcuts; scripts can inspect package databases, file permissions, and paths. Tests relying on UAC, Gatekeeper, or desktop environments should include manual verification if CI cannot faithfully emulate real user behavior.

## 15. Acceptance Criteria

An installer passes clean-machine restricted-user verification when:

1. The artifact matches a supported operating system and architecture.
2. Per-user installation succeeds as a standard user on supporting platforms.
3. Machine-wide installation demands appropriate rights; when denied, leaves no partial state.
4. The app runs without an external JDK/JRE when the runtime is bundled.
5. The app never writes user data into read-only installation directories.
6. Shortcuts, launchers, file associations, and uninstall entries stay in the right scope.
7. Upgrades preserve data per policy and create no unintended duplicate installations.
8. Uninstallation removes program files properly while handling user data per published options.
9. Signatures, checksums, and publisher information verify cleanly.
10. Logs and evidence suffice to reproduce bugs on the exact OS, account, and artifact.

## 16. Release Checklist

| Item | Verification Question |
| --- | --- |
| Clean machine | Did testing start from a snapshot with no app and no external JDK? |
| Account | Did tests run under a genuine standard user account? |
| Runtime | Does the application image bundle a Java runtime with exact modules and architecture? |
| Windows | Were `--win-per-user-install`, UAC, shortcuts, and uninstall tested? |
| macOS | Were DMG/PKG, directory permissions, Gatekeeper, and signing/notarization tested? |
| Linux | Were DEB/RPM tested with root and `app-image` tested in home? |
| Write permissions | Does the app write configs/logs/caches into user data directories? |
| Scope | Were machine-wide folders and registry untouched during per-user flows? |
| Upgrade | Was upgrading from an older version tested within the same install scope? |
| Uninstall | Were program files and user data verified to follow policy? |
| Permission errors | When privileges are denied, does the installer stop cleanly and explain clearly? |
| Integrity | Were signatures and checksums verified on the released artifact? |
| CI | Are results archived across the OS, architecture, account, and installer matrix? |

## 17. Practice Exercises

### Exercise 1 — Preparing a Clean Machine

Create a Windows or Linux VM without a JDK installed. Create a standard user account, revert to snapshot before each run, and document baseline state.

### Exercise 2 — Windows Per-User

Build an MSI with `--win-per-user-install`. Install as a standard user, inspect `%LOCALAPPDATA%` location, shortcuts, and uninstallation.

### Exercise 3 — Windows Per-Machine Rejection

Run a machine-wide installer as a standard user. Deny the UAC prompt and verify no leftover files, shortcuts, or broken uninstall entries remain.

### Exercise 4 — macOS DMG

Open a DMG as a standard user, copy `.app` to a personal directory, eject the DMG, and launch the app. Record signature and Gatekeeper check outputs.

### Exercise 5 — Linux Per-User

Create an application image, archive it, extract into home, and run the launcher. Create a desktop entry under `~/.local/share/applications`; confirm `sudo` is not needed.

### Exercise 6 — Upgrade and Uninstall

Install an older version, upgrade to the new version, then uninstall using the same account. Confirm user data is preserved or removed per policy.

### Exercise 7 — Machine Without External Java

Remove or use a snapshot without a system JDK/JRE. Run the packaged app and confirm the launcher uses the bundled runtime and primary features work.

## Official Documentation

- [JEP 392 — Packaging Tool](https://openjdk.org/jeps/392) — `jpackage` became a standard tool in JDK 16.
- [Java SE 25 — The jpackage Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jpackage.html) — package types, platform options, and `--win-per-user-install`.
- [Java SE 25 — Packaging Overview](https://docs.oracle.com/en/java/javase/25/jpackage/packaging-overview.html) — target-platform build requirements and bundled runtime.
- [Java SE 25 — Basic Packaging](https://docs.oracle.com/en/java/javase/25/jpackage/basic-packaging.html) — package types, default install locations, and application images.
- [Java SE 25 — Manage the Installation of Your Application](https://docs.oracle.com/en/java/javase/25/jpackage/manage-installation.html) — installation folders, shortcuts, and menus.

**Guiding Principle:** Start from a clean machine and a standard user account, verify installation scope on each operating system, and check the bundled runtime and user data locations. For machine-wide operations, elevation requests must be explicit; when privileges are lacking, installers must halt cleanly without leaving partial changes behind.
