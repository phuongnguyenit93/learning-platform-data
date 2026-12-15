# Building Installers and Testing Upgrades on a Clean Machine

> **Chapter:** Integrated Practice  
> **Module:** `JAVA_VERSION_JAVA16` — exploring Java 16 improvements that remain valuable in modern Java, including JDK packaging, application packaging, and JVM changes. This practice focuses on creating native installers with `jpackage`, managing product identities and versions across releases, and testing fresh installs, upgrades, and uninstalls on a clean machine.  
> **Scope:** Uses only currently applicable packaging workflows and options. `jpackage` was finalized in Java 16 via JEP 392 and remains the standard JDK packaging tool.

## Practice Objectives

After this lesson, you will be able to:

- Prepare an application image with a bundled runtime using `jpackage`.
- Create native installers suited for Windows, Linux, or macOS.
- Keep product identifiers stable and increment versions properly across releases.
- Understand the roles of `--app-version`, `--win-upgrade-uuid`, `--linux-package-name`, `--linux-app-release`, and `--mac-package-identifier`.
- Install the first release, generate sample user data, and then upgrade to the new release.
- Verify user data, configuration, shortcuts, file associations, and runtime after upgrading.
- Test on a clean machine without a preinstalled JDK or development dependencies.
- Distinguish application errors, package manager errors, and OS environment errors.
- Test uninstall, reinstall, downgrade, and data recovery scenarios.
- Establish a repeatable release checklist for each OS and architecture.

## 1. Problem Statement: Releasing Two Versions of an Application

Suppose a development team maintains a desktop application named `ReportDesk`. Version `1.0.0` is already installed on user machines. The team is preparing release `1.1.0` with the following changes:

- Updated reporting logic and several libraries.
- An added field in the user configuration file.
- A data migration step from schema 1 to schema 2.
- Preserved application name, shortcuts, and user data location.
- Updated bundled Java runtime if needed.

The goal is for users to install `1.1.0` and continue using data created in `1.0.0`. This practice builds two installers and tests them in sequence:

```mermaid
flowchart TD
    A["Build application and dependencies"] --> B["Create application image v1"]
    B --> C["Package installer v1"]
    C --> D["Install v1 on a clean machine"]
    D --> E["Run app and create sample data"]
    E --> F["Take snapshot or back up data"]
    F --> G["Build application image v2"]
    G --> H["Package installer v2 with stable identity"]
    H --> I["Install upgrade on machine with v1"]
    I --> J["Verify version, launcher, and data"]
    J --> K["Test uninstall and reinstall"]
    K --> L["Record results and release"]
```

Separate two questions:

1. **Was the installer built properly?** Check package format, metadata, runtime image, signing, and native tooling.
2. **Does the new version properly upgrade the old version?** Check product identity, version, package manager behavior, user data, migration, and rollback.

Having jpackage produce an MSI, DEB, RPM, or PKG file only proves the packaging step completed. It does not prove upgrades and user data handling work properly.

## 2. Understanding the Role of jpackage and Native Installers

`jpackage` takes a Java application and a runtime image, produces an application image, and can then build a platform-native package. The runtime image is typically produced with `jlink` if a prebuilt runtime is not supplied. This allows users to run the application without installing a full JDK themselves.

Common package formats:

| Operating System | Native Package | Common Distribution Mechanism |
| --- | --- | --- |
| Windows | `msi`, `exe` | Windows Installer |
| Linux | `deb`, `rpm` | Distribution package manager |
| macOS | `pkg`, `dmg` | Installer package or disk image containing the app |

The application image can be verified independently before building an installer. This helps isolate whether a failure belongs to the launcher/runtime or to the native package.

`jpackage` does not provide an update server, auto-download mechanism, or update schedule. The tool produces packages; distributing new releases and triggering upgrades are handled by your release channel, installer, and OS package manager.

Native packages must be built on the target platform. To ship on Windows, Linux, and macOS, you need corresponding pipelines or build hosts for each supported OS and architecture.

## 3. Preparing Inputs and Building an Application Image

Before packaging, you need the built JAR or modules, dependencies, runtime resources, and launcher metadata.

Sample input directory:

```text
release/
  input/
    report-desk.jar
    reporting-core.jar
    database-driver.jar
    config/
      default.properties
  metadata/
    reportdesk.ico
    reportdesk.png
```

For classpath applications, `--input` points to the directory containing files to bundle; `--main-jar` specifies the main JAR and `--main-class` specifies the entry point. For modular applications, use `--module-path` and `--module`.

Create application image version 1:

```bash
jpackage --type app-image --input release/input --name ReportDesk --app-version 1.0.0 --main-jar report-desk.jar --main-class com.example.report.Main --dest build/image-v1
```

Verify the image before creating an installer:

- The launcher exists and starts up.
- Dependency JARs are present and the classpath is configured properly.
- The runtime image contains the required JDK modules.
- Resources are found whether launched from a shortcut or from a terminal.
- The app does not depend on an externally installed JDK.
- Logs, configuration, and user data are written to directories with proper permissions.

If a modular application uses service provider modules, verify the runtime image against the JDK in use. Starting in JDK 25, jpackage does not automatically include service bindings in the runtime image; if the app needs provider modules linked, pass `--bind-services` via `--jlink-options`.

Example:

```bash
jpackage --type app-image --module-path mods --module com.example.report/com.example.report.Main --jlink-options --bind-services --dest build/image-v1
```

Add this option only when a modular application genuinely needs service binding. Check `jpackage --help` and the documentation for your pipeline's exact JDK version.

## 4. Keeping Identifiers and Versions Stable Across Releases

The installer needs to recognize that a new release belongs to the same product. Do not change product identifiers arbitrarily between releases.

| Platform | Identifier to Keep Stable | Information to Increment on Release |
| --- | --- | --- |
| Windows MSI/EXE | `--win-upgrade-uuid` | `--app-version` |
| Linux DEB/RPM | `--linux-package-name` | `--app-version` and when needed `--linux-app-release` |
| macOS PKG/DMG | `--mac-package-identifier` | `--app-version` |

### 4.1. Windows: Keeping the Upgrade UUID

`--win-upgrade-uuid` is the UUID tying together package versions belonging to the same upgrade family. Generate one UUID for the product and keep that exact value across releases.

Illustrative UUID example:

```text
8d1c3b20-4e56-4a70-9b11-62a5d3e8c401
```

Do not generate a new UUID for each update, or the installer may fail to recognize the new package as an upgrade to the installed product. Also never share the same UUID across two independent applications.

Increment `--app-version` when releasing a new version. Use a version format compatible with Windows packages; a three-part numeric string like `1.0.0` and `1.1.0` is easy to manage.

Installation scope (per-user or per-machine) must be chosen explicitly. If releasing with `--win-per-user-install`, test upgrades within the same user context and do not change scope arbitrarily across releases.

### 4.2. Linux: Keeping Package Name and Incrementing Version/Release

Package managers identify packages by name and version metadata. Keep `--linux-package-name` stable, such as `reportdesk`.

`--app-version` supplies the application/package version. `--linux-app-release` is the RPM release or DEB Debian revision. When rebuilding the same application version due to packaging changes, increment the release according to distribution conventions.

Example:

| Release | App version | Package release |
| --- | --- | --- |
| Initial release | `1.0.0` | `1` |
| Feature release | `1.1.0` | `1` |
| Packaging fix keeping same app version | `1.1.0` | `2` |

Do not rename the package just to represent a new version. The package manager must recognize it as the same package with a newer version.

### 4.3. macOS: Keeping the Package Identifier

`--mac-package-identifier` identifies the application on macOS. Keep this identifier stable, such as `com.example.reportdesk`, across releases. Increment `--app-version` for each new release.

For `pkg`, test installing the new version over the old one via the installer. For `dmg`, test mounting the disk image and replacing the app in the Applications folder; a DMG is a disk image for distributing an app and does not have the same package-manager upgrade semantics as DEB/RPM.

If distributing outside controlled environments, sign the bundle/package and follow notarization procedures matching current macOS distribution policies. `jpackage` supports signing via macOS options; the release process must still verify signature status and launchability on a clean machine.

## 5. Building Installers for Each Platform

The commands below use the application image created earlier. Replace paths and vendor info with your actual product metadata.

### 5.1. Windows MSI

Run on Windows with the JDK and appropriate packaging toolchain:

```powershell
jpackage --type msi --name ReportDesk --app-version 1.0.0 --vendor "Example Company" --app-image build/image-v1/ReportDesk --win-upgrade-uuid 8d1c3b20-4e56-4a70-9b11-62a5d3e8c401 --win-menu --win-shortcut --dest dist/windows
```

Verify:

- The MSI has the right version and vendor.
- The Upgrade UUID matches previous releases.
- Shortcuts and Start Menu entries use the right name.
- Installation scope is consistent.
- The package installs on a clean Windows machine under the expected user privileges.

### 5.2. Linux DEB or RPM

On Linux, create the package format matching the target distribution:

```bash
jpackage \
  --type deb \
  --name ReportDesk \
  --app-version 1.0.0 \
  --vendor "Example Company" \
  --linux-package-name reportdesk \
  --linux-app-release 1 \
  --linux-shortcut \
  --app-image build/image-v1/ReportDesk \
  --dest dist/linux
```

For RPM, change the package type while keeping the package name stable:

```bash
jpackage \
  --type rpm \
  --name ReportDesk \
  --app-version 1.0.0 \
  --vendor "Example Company" \
  --linux-package-name reportdesk \
  --linux-app-release 1 \
  --linux-shortcut \
  --app-image build/image-v1/ReportDesk \
  --dest dist/linux
```

Verify package metadata, OS dependencies, desktop launchers, and version/release numbers. Across distributions, use the native package manager to install and upgrade.

### 5.3. macOS PKG

Run on macOS:

```bash
jpackage \
  --type pkg \
  --name ReportDesk \
  --app-version 1.0.0 \
  --vendor "Example Company" \
  --mac-package-identifier com.example.reportdesk \
  --app-image build/image-v1/ReportDesk \
  --dest dist/macos
```

When signing is required, use signing options and an identity managed in the release environment. Never commit private signing keys into source repositories or public artifacts.

If choosing `dmg`, build the disk image and test mounting, copying, and replacing the application following product release instructions.

## 6. Building Version 2 While Preserving Product Identity

After updating the application, rebuild the application image with the new version:

```bash
jpackage --type app-image --input release-v2/input --name ReportDesk --app-version 1.1.0 --main-jar report-desk.jar --main-class com.example.report.Main --dest build/image-v2
```

Build version 2 packages using the stable identifiers:

**Windows:**

```powershell
jpackage --type msi --name ReportDesk --app-version 1.1.0 --vendor "Example Company" --app-image build/image-v2/ReportDesk --win-upgrade-uuid 8d1c3b20-4e56-4a70-9b11-62a5d3e8c401 --win-menu --win-shortcut --dest dist/windows
```

**Linux DEB:**

```bash
jpackage \
  --type deb \
  --name ReportDesk \
  --app-version 1.1.0 \
  --vendor "Example Company" \
  --linux-package-name reportdesk \
  --linux-app-release 1 \
  --linux-shortcut \
  --app-image build/image-v2/ReportDesk \
  --dest dist/linux
```

**macOS PKG:**

```bash
jpackage \
  --type pkg \
  --name ReportDesk \
  --app-version 1.1.0 \
  --vendor "Example Company" \
  --mac-package-identifier com.example.reportdesk \
  --app-image build/image-v2/ReportDesk \
  --dest dist/macos
```

Compare v1 and v2:

- Product name is unchanged.
- Upgrade/package identifier is unchanged.
- Version increases from `1.0.0` to `1.1.0`.
- New package contains the proper application image and runtime.
- Metadata, shortcuts, and file associations follow product policy.
- User config or data files are not accidentally bundled into the installation directory.

## 7. User Data Must Be Separate from the Installation Directory

Installers may replace or remove files inside the installation directory during upgrades or uninstalls. Therefore, do not store persistent user data inside the directory holding the launcher, JARs, or runtime image.

Use OS-appropriate user data locations:

| Operating System | Typical Application Data Location |
| --- | --- |
| Windows | Directory under `LOCALAPPDATA` or `APPDATA` |
| macOS | `~/Library/Application Support/ReportDesk` |
| Linux | `XDG_DATA_HOME/reportdesk` or `~/.local/share/reportdesk` |

Java 16 helper example:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;

final class UserData {

    private UserData() {
    }

    static Path directory() throws IOException {
        String os = System.getProperty("os.name")
                .toLowerCase(Locale.ROOT);

        Path home = Path.of(System.getProperty("user.home"));
        Path data;

        if (os.contains("win")) {
            String localAppData = System.getenv("LOCALAPPDATA");

            data = localAppData == null || localAppData.isBlank()
                    ? home.resolve("AppData/Local/ReportDesk")
                    : Path.of(localAppData, "ReportDesk");

        } else if (os.contains("mac")) {
            data = home.resolve(
                    "Library/Application Support/ReportDesk"
            );

        } else {
            String xdgDataHome = System.getenv("XDG_DATA_HOME");

            Path base = xdgDataHome == null || xdgDataHome.isBlank()
                    ? home.resolve(".local/share")
                    : Path.of(xdgDataHome);

            data = base.resolve("reportdesk");
        }

        return Files.createDirectories(data);
    }
}
```

The helper creates the data directory if it does not yet exist. The application can store its local database, config, and logs there per its own policy.

Do not delete the user data directory by default on uninstall. If the product offers a clean-wipe option, require explicit confirmation and clearly warn of the consequences. The installer should only manage product files within the declared installation scope.

## 8. Designing Data Migration for Upgrades

A new version may change the database schema or config file structure. Successful installation does not guarantee old data can be read.

Example:

| Schema | Structure |
| --- | --- |
| 1 | `reports(id, title, created_at)` |
| 2 | Add `format` column and `report_preferences` table |

When `1.1.0` runs for the first time:

1. Read the current schema version.
2. If the schema is older than the version supported by the app, take a backup before migrating.
3. Run migration steps in order.
4. Record the new schema version only after migration succeeds.
5. If migration fails, preserve the backup and display a recoverable error message.
6. Restart the application to confirm migration does not re-run and corrupt or duplicate data.

Migrations should be idempotent or backed by a migration history table to avoid re-applying completed steps. For databases, use transactions when the engine and DDL changes allow; for files, write a new file and perform an atomic replace where appropriate.

Do not overwrite user configuration with the new release's default file. Merge new defaults into the existing configuration according to explicit rules, preserving user customizations and handling removed keys.

## 9. Preparing a Clean Machine for Testing

A clean machine simulates a new user installing the application. You can use a virtual machine or test host with snapshots to restore between runs.

A good test machine should have:

- A supported OS version and CPU architecture.
- No development JDK/JRE installed outside the application image.
- No dependencies accidentally preinstalled by IDEs or build tools.
- A standard user account with privileges matching real users.
- Optional testing with an admin account if the installer requires elevated privileges.
- Network disabled after setup to catch hidden dependency downloads.
- A fresh home/profile directory with no leftover app data.
- Locales, timezones, and date/currency formats representative of release markets.

Take a snapshot before installing. After each scenario, revert the snapshot or use a fresh VM so leftover files and registry entries from earlier runs do not skew results.

A clean machine means more than simply lacking a JDK. Eliminate environment variables, PATH entries, native runtimes, or config files that the build host might have provided but the package does not bundle.

## 10. Scenario A: Fresh Install of Version 1

On a clean snapshot:

1. Record the OS, version, architecture, and active user account.
2. Verify the machine has no external JDK/JRE required by the app.
3. Install package `1.0.0`.
4. Confirm the installer completes and the package manager registers the product.
5. Launch the app from the shortcut/menu and directly from the launcher.
6. Create a report, custom settings, and sample data.
7. Close the application cleanly.
8. Verify data resides in the user data directory, not in the installation directory.
9. Relaunch the application and verify the data remains intact.

Record:

- Install duration and any error messages.
- Version displayed inside the application.
- Installation path and bundled runtime path.
- Shortcuts/menu entries and file associations.
- Locations of database, configuration, and logs.
- Exit codes or logs if the launcher fails.

## 11. Scenario B: Upgrading from Version 1 to Version 2

Do not uninstall the old version before installing the new one. The goal is to test the exact upgrade path users will take.

Sequence:

1. Install `1.0.0` on the test machine.
2. Create user data and customize settings.
3. Back up the user data directory or database as a recovery checkpoint.
4. Close the application and any related processes.
5. Install package `1.1.0` via the platform's upgrade mechanism.
6. Launch the application after upgrading.
7. Verify the displayed version is `1.1.0`.
8. Verify old data still exists.
9. Verify schema migration completed without duplicate records.
10. Check shortcuts, file associations, runtime, and logs.
11. Reboot or restart the user session if the product requires it, then re-test.

Do not substitute uninstalling v1 and installing v2 for an upgrade test. That bypasses the installer's upgrade logic and can hide package-identity bugs or data deletion.

## 12. Performing Upgrades by Operating System

### 12.1. Windows MSI

Install v1 via the MSI installer, then run the v2 MSI built with the same `--win-upgrade-uuid` and new version.

Example:

```powershell
msiexec /i dist/windows/ReportDesk-1.0.0.msi
```

After verifying data, upgrade with the v2 package:

```powershell
msiexec /i dist/windows/ReportDesk-1.1.0.msi
```

Generated filenames depend on package configuration; substitute your actual artifact names.

Verify:

- Windows recognizes the new package as a release of the same product.
- The old version is upgraded per installer design.
- Shortcuts are not duplicated or left pointing to old paths.
- App version and binaries reflect the new release.
- User data is not deleted.
- Per-user/per-machine scope and install permissions stay consistent.

Capture detailed Windows Installer logs when diagnosing issues:

```powershell
msiexec /i dist/windows/ReportDesk-1.1.0.msi /L*V upgrade.log
```

Do not rely solely on the installer reporting success. Launch the app and verify data state after installation.

### 12.2. Linux DEB

Install v1 using the Debian/Ubuntu package manager:

```bash
sudo apt install ./reportdesk_1.0.0-1_amd64.deb
```

After generating data and testing v1, upgrade with the v2 package sharing the same package name and a higher version:

```bash
sudo apt install ./reportdesk_1.1.0-1_amd64.deb
```

Artifact filenames may vary based on actual output. Use `apt` to install local packages and resolve dependencies in the test environment.

Verify the package manager records the new version, desktop launchers work, user data remains intact, and no OS dependencies are missing.

### 12.3. Linux RPM

Install the initial version with DNF:

```bash
sudo dnf install ./reportdesk-1.0.0-1.x86_64.rpm
```

Upgrade with the package carrying the new version/release:

```bash
sudo dnf upgrade ./reportdesk-1.1.0-1.x86_64.rpm
```

Verify the package name stayed stable, version/release incremented properly, package scripts (if any) did not delete user data, and the application runs after upgrading.

Package manager commands and syntax vary across distributions; use the tool supported by the target Linux distro.

### 12.4. macOS PKG

Install v1:

```bash
sudo installer -pkg ReportDesk-1.0.0.pkg -target /
```

After generating data, install v2 with the same `--mac-package-identifier`:

```bash
sudo installer -pkg ReportDesk-1.1.0.pkg -target /
```

Check the app in Applications, bundle version, code signature, execution permissions, and user data.

For DMG, separately test mounting, dragging the app into Applications, replacing the old version, and launching the app. Do not treat DMG as having the same upgrade semantics as MSI, DEB, RPM, or PKG.

## 13. Testing on a Machine Without a JDK or Dev Dependencies

A jpackage application image usually embeds the required Java runtime. Therefore, a key test is running on a machine with no external JDK/JRE installed.

Steps:

- Disable networking once the package has been copied to the VM.
- Do not install IDEs, build tools, or development JDKs.
- Install the package from a local folder.
- Launch the app using shortcuts and the launcher.
- Exercise features touching databases, files, TLS, fonts, printers, or native libraries if used by the product.
- Verify required OS native libraries are present per package prerequisites.
- Capture logs if the app fails to start.

The bundled runtime does not automatically include every OS dependency. Native libraries, drivers, database services, fonts, or external executables still need to be packaged or declared as platform dependencies.

If the app uses native code, test the exact CPU architecture and OS. An x64 package does not substitute for an ARM64 package; never assume one artifact runs across all architectures.

## 14. Scenario C: Uninstalling and Reinstalling

After testing the upgrade:

1. Close the application.
2. Uninstall using the OS mechanism.
3. Verify launchers, shortcuts, file associations, and package metadata were removed as designed.
4. Verify the installation directory no longer contains files from the uninstalled release.
5. Verify user data was preserved or deleted according to published policy.
6. Reinstall the new version.
7. Launch the application and confirm existing data is recognized properly.

Uninstallation needs an explicit contract:

- Application image and runtime files are managed by the installer.
- User data files are managed separately.
- User-created files are not deleted unexpectedly.
- Services, shortcuts, associations, and registry/desktop entries are cleaned up per package design.

Never let cleanup logic silently delete the entire user data directory. If offering a data-purge option, prompt clearly and test it separately.

## 15. Testing Downgrade and Rollback

Upgrades can fail due to migrations, dependencies, or application bugs. A recovery path is essential.

Scenarios to test:

| Scenario | What to Verify |
| --- | --- |
| v2 installation fails mid-way | Installed version and data remain in a recoverable state |
| Migration fails | Backup remains intact and the error is logged clearly |
| Reinstalling v1 after v2 | Downgrade policy is explicit; new-schema data is not silently lost |
| Installing v2 a second time | Does not duplicate shortcuts, services, or data |
| Power loss or killed installer process | Package manager and app are not left in an unrecoverable broken state |
| User lacks write permission to install dir | Installer reports a clear error or prompts for appropriate privileges |

Do not assume the installer automatically rolls back data changes performed by the application. Package managers manage package files, while database or user-file migrations are the application's responsibility.

If v2 migrates the data schema in a way v1 cannot read, you cannot roll back simply by reinstalling v1. You need pre-migration backups, a backward-compatibility strategy, or a tested data restore procedure.

## 16. Clean-Machine Test Matrix

Use the following matrix as a minimum release test suite:

| Category | State | Expected Outcome |
| --- | --- | --- |
| Fresh install | Clean machine, standard user | Installs and runs without external JDK |
| Fresh install | Machine with different JDK version | App still uses its bundled runtime |
| Fresh install | Offline machine | Core features work if network services are unneeded |
| Upgrade | v1 with existing data to v2 | Data preserved and migration succeeds |
| Upgrade | v1 with custom configuration | Custom values preserved per policy |
| Upgrade | v1 currently running | Installer prompts to close app or handles process as designed |
| Upgrade | Installing v2 a second time | No duplicate installs or duplicated data |
| Downgrade | v2 back to v1 | Blocked or restored per explicit policy |
| Uninstall | With user data present | Data retained/deleted per policy |
| Reinstall | Previous data remains | App reads it or prompts for proper migration |
| Operating system | Each supported OS/version | Launcher, runtime, and package work |
| Architecture | Each supported CPU architecture | Native dependencies are compatible |

Also test paths with spaces and Unicode characters, long usernames, restricted folder permissions, different locales, timezones, screen resolutions, and multi-monitor setups if the app has a UI.

## 17. Collecting Logs and Evidence When Upgrades Fail

Each test run should capture:

- Package name, version, release, and checksum.
- OS, build number, architecture, and installing user account.
- JDK version used to build the package.
- Package type and product identifier.
- Exact jpackage command or build configuration.
- Installer/package manager logs and exit code.
- Application startup logs.
- Database/schema version before and after migration.
- User data path and backup results.
- Steps to reproduce the failure.

For Windows MSI, use Windows Installer logs as shown earlier. On Linux, inspect package manager output and package metadata. On macOS, save installer output and inspect the bundle and signature.

Before sharing logs, redact usernames, private paths, tokens, connection strings, and personal data. Never place private signing keys or credentials into debug artifacts.

## 18. Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| New version installs side-by-side on Windows | Upgrade UUID changed or package identity inconsistent | Keep `--win-upgrade-uuid`, verify version and install scope |
| Windows refuses to install new version | Invalid package version or upgrade not recognized | Check `--app-version`, UUID, and MSI logs |
| Linux treats new release as a different package | `--linux-package-name` changed | Keep package name stable and increment version/release |
| Package manager does not select new version | Version/release is not higher than installed version | Check distro version ordering rules |
| Two apps appear on macOS | Bundle identifier or install path changed | Keep `--mac-package-identifier` stable and check PKG/DMG install flow |
| App loses settings after upgrade | Data saved in install directory or installer overwrote user file | Move data to user data directory and test migration |
| App asks to install Java | Runtime image missing from application image or broken launcher | Check `--runtime-image`, jlink, and image layout |
| Works on build machine but fails on VM | Build machine provided external dependencies | Test offline on a clean machine and bundle needed dependencies |
| Shortcut launches old version | Shortcut or launcher path was not updated | Check package identity, shortcuts, and install path |
| Migration creates duplicate data | Non-idempotent migration or wrong version marker | Use migration history and transactions/backups |
| Uninstall deletes unexpected data | Cleanup mixes user data with install files | Separate user data and define explicit uninstall policy |
| Rollback cannot read database | Schema migrated incompatibly backward | Back up before migration and test restore |

## 19. Practice Exercises

### Exercise 1: Keeping Windows Identity

You release MSI v1 and MSI v2. The team changes `--win-upgrade-uuid` in v2 thinking the UUID represents the version. What can happen and how should it be fixed?

**Answer:** The installer may not recognize v2 as an upgrade of v1. Keep the same Upgrade UUID across all versions of a product and increment `--app-version`.

### Exercise 2: Linux Package Does Not Upgrade

A new DEB package is built, but the package manager treats it as a separate package. What should be checked first?

**Answer:** Check `--linux-package-name`. The package name must remain stable; version and Debian revision distinguish releases.

### Exercise 3: Settings Disappear After Upgrade

An application stores `settings.json` inside the installation directory. After upgrading, the file is overwritten with default settings. How should it be redesigned?

**Answer:** Store user settings inside the user data/config directory. Default files belong to the application image; on startup, the app creates initial config or merges new defaults without overwriting existing user customizations.

### Exercise 4: Clean-Machine Testing

The app works on a developer machine but fails on a VM without a JDK. List the diagnostic checks.

**Answer:** Verify the application image includes its bundled runtime, dependency JARs/modules, native libraries, and resources; run the launcher from a terminal to capture logs; confirm the package matches the OS/architecture; test offline to detect hidden downloaded dependencies.

### Exercise 5: Failed Migration

Version 2 changes the database schema. Migration fails halfway through and the user wants to reinstall v1. What must be prepared before release?

**Answer:** Pre-migration backups, explicit schema versioning, step-by-step migrations, and a restore procedure. If the new schema is incompatible with v1, block downgrades or restore the backup; never assume reinstalling the old binary is enough.

## 20. Pre-Release Checklist

- [ ] Application images v1 and v2 tested independently.
- [ ] Packages built on the exact target OS and architecture.
- [ ] `--app-version` incremented properly across releases.
- [ ] Windows preserves `--win-upgrade-uuid`.
- [ ] Linux preserves `--linux-package-name` and increments version/release properly.
- [ ] macOS preserves `--mac-package-identifier`.
- [ ] Package metadata, vendor, shortcuts, and file associations are accurate.
- [ ] Signing and signature verification completed per distribution policy.
- [ ] Clean machine with no external JDK installs and runs the application.
- [ ] Upgrading v1 → v2 preserves user data and configuration.
- [ ] Migration has backups and verified recovery.
- [ ] Reinstall, uninstall, and downgrade scenarios tested.
- [ ] User data is not deleted outside published policy.
- [ ] Logs, checksums, and build info archived with release artifacts.

## Key Takeaways

`jpackage` creates application images and native installers; the OS installer/package manager governs how packages install and upgrade. For upgrades to work properly, keep product identifiers stable and increment versions per platform rules: Windows uses the same `--win-upgrade-uuid`, Linux keeps `--linux-package-name` and manages version/release, and macOS keeps `--mac-package-identifier`. Verify the application image first, then install v1 on a clean machine, create data, install the v2 upgrade, and verify migration. Store user data outside the installation directory, back up before schema changes, and test uninstall/rollback. A clean machine must reflect the real user's OS, architecture, permissions, and dependencies; one successful package build is never enough to declare a release ready.

## References

- [JEP 392 — Packaging Tool](https://openjdk.org/jeps/392).
- [The jpackage Command — Java SE 16](https://docs.oracle.com/en/java/javase/16/docs/specs/man/jpackage.html).
- [The jpackage Command — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jpackage.html).
- [Packaging Overview — Java SE 26](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-overview.html).
- [Basic Packaging — Java SE 26](https://docs.oracle.com/en/java/javase/26/jpackage/basic-packaging.html).
- [Manage the Installation of Your Application — Java SE 26](https://docs.oracle.com/en/java/javase/26/jpackage/manage-installation.html).
- [Packaging Tool User's Guide — Java SE 26](https://docs.oracle.com/en/java/javase/26/jpackage/index.html).
