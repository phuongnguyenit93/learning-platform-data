# Distinguishing Fresh Install, Upgrade, and Uninstall in a Test Plan

A native installer may install a Java application successfully on a clean machine yet fail during upgrade or uninstallation. An upgrade may overwrite user configuration, leave old files behind, run migrations multiple times, or fail to recover when installation is interrupted. Uninstallation may mistakenly delete data that should be preserved or leave behind services, shortcuts, and package metadata.

Therefore, installer testing must treat **fresh install**, **upgrade**, **uninstall**, and **reinstall** as separate flows. You must verify package manager state, files on disk, running processes, configuration, user data, access permissions, and failure recovery.

In the Java 16 module, **jpackage** is a finalized packaging tool and remains useful in modern Java. This lesson focuses on lifecycle test planning for MSI/EXE on Windows, PKG/DMG on macOS, DEB on Debian/Ubuntu, and RPM on Fedora/RHEL/openSUSE. Examples use current operating system tools.

## 1. Three Lifecycle States to Distinguish

| Flow | Initial State | Action | Expected Outcome |
|---|---|---|---|
| Fresh install | App is not yet on the machine | Install package for the first time | Exact files, launcher, shortcuts, associations, services, and default config exist per design. |
| Upgrade | Old version is operating | Install new version with the same package identity | Binaries are updated, preserved data and configuration remain intact, and migrations complete. |
| Uninstall | App is installed | Uninstall package or delete app per distribution channel | App components are handled per policy; user data is preserved or removed per published choice. |

Two related flows should also be tested:

- **Reinstall:** uninstall the current version and reinstall the same version or a new version.
- **Error recovery:** installation or upgrade fails mid-way; the machine must remain in a state that can be repaired, reinstalled, or upgraded cleanly.

Do not lump everything into a single "installer finished" test. Each flow has its own preconditions, actions, expected states, and evidence collection methods.

## 2. Defining Scope and Data Policy Before Writing Tests

Before writing test cases, determine what the installer manages:

| Group | Examples | Policy to Define |
|---|---|---|
| Application binaries | Launcher, JARs, runtime image, native libraries | Must be updated and removed with the package. |
| System configuration files | Files in install directory or shared config directory | Keep, merge, or regenerate on upgrade; how to handle on uninstall. |
| User configuration | Preferences, config files in home/profile | Preserved on uninstall or not; whether users can export or delete via a separate option. |
| Business data | Databases, projects, documents, valuable caches | Typically preserved across upgrades and uninstallation unless user requests deletion. |
| OS integration components | Shortcuts, file associations, services, scheduled tasks, registry, desktop entries | Must be created accurately, updated, and cleaned up properly on uninstall. |
| Logs and temporary files | Diagnostic logs, lock files, caches | May retain necessary logs for support; remove temporary and obsolete files. |

Clearly classify files owned by the package versus files created by the application at runtime. Do not let uninstall delete an entire data folder simply because it sits near the installation directory.

Example partitioning:

~~~text
Application binaries:
  Windows: C:\Program Files\InventoryDesk\
  macOS:   /Applications/InventoryDesk.app
  Linux:   /opt/inventory-desk/

Per-user data:
  Windows: %APPDATA%\Example\InventoryDesk\
  macOS:   ~/Library/Application Support/InventoryDesk/
  Linux:   ~/.local/share/inventory-desk/

Per-user configuration:
  Windows: %APPDATA%\Example\InventoryDesk\
  macOS:   ~/Library/Preferences/ or ~/Library/Application Support/
  Linux:   ~/.config/inventory-desk/
~~~

This is an example of data partitioning, not mandatory jpackage paths. Choose locations per each platform's conventions and document retention/deletion policies clearly.

## 3. Creating a Shared Test Matrix

A minimal matrix should include the following cases:

| ID | Precondition | Action | Result to Verify |
|---|---|---|---|
| L01 | Clean machine | Fresh install | Installs cleanly, launcher runs, metadata accurate. |
| L02 | App already installed at same version | Re-run installer | Result matches policy: repair, reinstall, or already-installed notice; no unintended duplicate install. |
| L03 | Version N-1 installed | Install version N | Upgrade succeeds, package identity matches, data preserved. |
| L04 | Oldest supported version installed | Upgrade directly to N | Migration from oldest state still succeeds. |
| L05 | Version N installed | Attempt installing older version | Downgrade is rejected or follows a controlled rollback procedure. |
| L06 | During upgrade | Induce fault in test environment | Package manager reports error; app and data remain recoverable. |
| L07 | Version N freshly installed | Uninstall app | Binaries and integrations cleaned up properly; data handled per policy. |
| L08 | Upgraded from N-1 to N | Uninstall app | No stale binaries, services, or registrations left behind. |
| L09 | App uninstalled | Reinstall | App works; data is restored or initialized per policy. |
| L10 | Modified user configuration present | Upgrade then uninstall | Critical configuration is not overwritten or deleted unintentionally. |
| L11 | Application is running | Upgrade or uninstall | Installer handles running processes and locked files per design. |
| L12 | Multiple users or multiple versions exist | Install/uninstall in each context | Does not mistakenly delete another user's or version's data or registrations. |

For products with services, databases, auto-start, or file associations, add dedicated tests for each component.

## 4. Preparing Repeatable Test Data

An upgrade test is only meaningful when the old version already has state resembling a real user's machine. Prepare at least:

1. A clean VM or OS snapshot.
2. The installer for the oldest supported older version.
3. The installer for the new version.
4. Sample data created by the old version.
5. Configuration files manually edited by a user.
6. Log, cache, and temporary files to test cleanup policies.
7. Standard user and administrative accounts if the installer supports both.
8. Recorded package ID, version, installation paths, services, and shortcuts prior to testing.

Example test data:

~~~text
test-data/
  user-config/
    preferences.json
  business-data/
    inventory.db
    sample-project.inv
  local-state/
    last-opened.txt
  expected/
    preferences.sha256
    inventory.sha256
~~~

Checksums help confirm data files were not unexpectedly altered. For databases, also verify logical consistency using the application or database tools; checksums alone do not prove migrations succeeded.

Every test must start from a repeatable snapshot or setup script. Do not reuse a machine that has undergone multiple installs/uninstalls without knowing the exact package manager state.

## 5. Testing Fresh Install

### Preconditions

- Package is not installed.
- No leftover package receipts, registry entries, or services from previous installs.
- No leftover installation directory masking defects.
- Use an account and permissions matching the release scenario.

### Steps

1. Install the package exactly as a user would.
2. Record exit codes and installer logs.
3. Verify the package manager recognizes the exact name and version.
4. Verify files are installed in the right location with proper permissions.
5. Open the application from shortcuts/menus and from the launcher if applicable.
6. Confirm the bundled runtime operates properly.
7. Test file associations, services, scheduled tasks, and auto-start if used by the product.
8. Create sample data and restart the application.
9. Confirm data persists after closing/reopening the application.

### Expected Results

- No missing files and no files created outside the designed scope.
- No writes into system directories or other users' home folders.
- Launcher runs without an external JDK if the package is designed to be self-contained.
- Package metadata, shortcuts, icons, and file associations are accurate.
- Logs contain no passwords, tokens, or sensitive data.
- First launch does not require administrative rights if features do not need them.

## 6. Testing Upgrades

Upgrades must simultaneously check package identity, binaries, configuration, and data. Do not only confirm that the displayed version changed.

### Upgrade Scenarios

- N-1 to N: normal upgrade path.
- Oldest supported version to N: catches cumulative migration bugs.
- Skipping multiple intermediate versions: verify direct upgrade paths if the product commits to supporting them.
- Reinstalling the same version: verify repair/reinstall behavior.
- Upgrading while the app is running: verify process and file-lock handling.
- Upgrading when the user edited configuration: confirm personal data is not overwritten.
- Upgrading with an active service: confirm stop/start and health checks.

### Verification Points

1. Package manager recognizes it as the installed product.
2. New version is recorded.
3. Old binaries and runtime are properly replaced.
4. Obsolete files from the previous version are cleaned up if required by policy.
5. User configuration is preserved or migrated in a controlled manner.
6. Database migration completes and the new version can read/write data.
7. Shortcuts, menu entries, services, and file associations point to the new version.
8. No stale processes or locked files remain after the installer finishes.
9. Upgrade logs show successful steps and diagnosable errors.

### Testing Data Migration

When schemas or data formats change:

- Generate data using the old version, not directly with the new version.
- Run the upgrade and confirm old data is readable.
- Test empty, large, missing-optional-field, and boundary-value cases.
- Re-run migration steps if the workflow can be re-invoked; it must not duplicate data or corrupt state.
- Verify backup creation prior to incompatible migrations.
- Confirm whether the new version writes data unreadable by the old version; if so, disallow automatic downgrades without backup/restore.

Migrations need clear version markers. Do not only check "column already exists" if multiple transformation steps have ordering dependencies.

## 7. Testing Uninstallation

Uninstallation must verify both package-managed components and application-generated data.

### Steps

1. Close the application and services using proper procedures.
2. Uninstall using the GUI or package manager documented for users.
3. Record exit codes and logs.
4. Confirm launcher, binaries, runtime, and shortcuts were cleaned up.
5. Confirm services, scheduled tasks, registry entries, file associations, or desktop entries were handled.
6. Confirm the package manager no longer lists the package as installed.
7. Inspect user data according to published policy.
8. Reboot or log out/in if required by system components.
9. Confirm no processes or auto-start entries attempt to launch deleted paths.

Do not assume deleting the installation directory is enough. Services, scheduled tasks, file associations, package receipts, shortcuts, or environment variables may remain.

### Which Data Should Be Preserved?

For desktop applications, removing binaries usually does not mean deleting user data. If the product offers a "Remove user data" option, test that option separately, require explicit confirmation, and describe the exact deletion scope.

For server or agent applications, policy may differ. Explicitly document which data is preserved for reinstalls, which belongs to the system, and which is deleted when an administrator chooses purge.

## 8. Windows MSI/EXE: Testing Fresh Install, Upgrade, and Uninstall

Windows Installer has the concepts of ProductCode, UpgradeCode, ProductVersion, and installation context. jpackage provides **--win-upgrade-uuid** to link MSIs belonging to the same upgrade family.

### Fresh Install

~~~powershell
msiexec /i .\InventoryDesk-2.4.1.msi /qn /L*v .\install.log
~~~

Verify the registered package, shortcuts, installation directory, and application execution. You can inspect ProductName, ProductVersion, and ProductCode using an MSI database tool like Orca.

### Upgrade

With major upgrades, a new MSI typically has a new ProductCode and preserves the product family's UpgradeCode. The Upgrade table and actions like `FindRelatedProducts` and `RemoveExistingProducts` determine which older version is replaced. jpackage uses **--win-upgrade-uuid** to assign UpgradeCode; still inspect the generated MSI and test a real upgrade.

Example installing the new version:

~~~powershell
msiexec /i .\InventoryDesk-2.4.2.msi /qn /L*v .\upgrade.log
~~~

Test scenario:

- Install version 2.4.1 and create sample data and configuration.
- Install version 2.4.2 with the same Upgrade UUID.
- Confirm the old version is upgraded as designed, without two unintended installations appearing.
- Confirm user data and installation context are preserved.
- Verify shortcuts and uninstall entry point to the new version.

Windows Installer does not perform major upgrades across installation contexts: a per-user install must be upgraded in the per-user context; a per-machine install must be upgraded in the per-machine context. Test both contexts if the product supports them.

### Uninstall

You can uninstall by ProductCode:

~~~powershell
msiexec /x "{PRODUCT-CODE-GUID}" /qn /L*v .\uninstall.log
~~~

Replace the GUID with the ProductCode read from the actual MSI. Confirm the package disappeared from the installed apps list, binaries and shortcuts were cleaned up, and services and registrations were handled. User data should be kept or removed per policy.

### Rollback and Installation Failures

Windows Installer enables rollback by default. When installation fails, the installer can restore modified files and state. Custom actions wishing to participate in rollback must have matching rollback actions designed for them.

In a test environment:

- Trigger a controlled failure at an installation step.
- Inspect rollback logs and package status.
- Confirm the old version still runs after a failed upgrade.
- Try reinstalling to confirm the machine is not stuck in a half-installed state.

Do not disable rollback merely to make the installer faster. Never use a production machine to simulate failures.

## 9. macOS PKG, DMG, and App Bundles: Testing the Right Distribution Channel

macOS has different distribution forms:

- **PKG:** installs via Installer and typically creates a package receipt.
- **DMG containing an app bundle:** users open the disk image and drag the app into Applications; this is not equivalent to installing a PKG.
- **App image:** an app bundle directory created by jpackage; when copied manually, the system has no package manager receipt like a PKG.

### Fresh PKG Install

~~~bash
sudo installer -pkg InventoryDesk-2.4.1.pkg -target /
~~~

Check the package receipt:

~~~bash
pkgutil --pkgs | grep -i inventory
pkgutil --pkg-info com.example.inventory.pkg
pkgutil --files com.example.inventory.pkg
~~~

Use the installer's actual package identifier. Verify the app bundle, launcher, file permissions, and that the application starts.

### PKG Upgrade

~~~bash
sudo installer -pkg InventoryDesk-2.4.2.pkg -target /
~~~

Verify:

- The app's bundle identifier remains accurate.
- Version in `Info.plist` is updated.
- Package receipt has matching version/install time.
- The app bundle contains no leftover unused old files.
- Data in Application Support and the user's home is preserved.
- Signed and notarized apps still verify after installation.

Do not assume package receipts are a complete upgrade manager. Receipts record packages and files managed by the installer; inspect actual contents after upgrading.

### PKG Uninstall

macOS does not provide a single universal command to uninstall every third-party PKG solely by package ID. Prefer the vendor's official uninstaller if provided. Otherwise, the product should clearly identify application files and provide safe removal instructions.

You can use `pkgutil` to inspect package receipts and recorded files:

~~~bash
pkgutil --pkg-info com.example.inventory.pkg
pkgutil --files com.example.inventory.pkg
~~~

**pkgutil --forget** only removes the receipt from Installer's database; it does not delete installed files. Never use this command as an uninstall command.

### Removing an App Bundle from DMG/app-image

For apps dragged to Applications, test the user flow:

1. Quit the application.
2. Delete the app bundle per product instructions.
3. Check login items, helpers, launch agents/daemons, and file associations if created by the app.
4. Inspect user data per policy.
5. Reopen a document file or old shortcut to verify it no longer points to the deleted app.

Deleting the app bundle does not automatically delete supporting data in Library. Distinguish user data from installer-created files.

## 10. Debian/Ubuntu DEB: Remove and Purge Are Two Different Tests

DEB packages are managed by `dpkg` and usually installed via APT. Use APT to install local files when dependency resolution is needed:

~~~bash
sudo apt install ./inventory-desk_2.4.1-1_amd64.deb
~~~

### Fresh Install and Upgrade

~~~bash
sudo apt install ./inventory-desk_2.4.2-1_amd64.deb
dpkg-query -W -f='${Package} ${Version} ${Status}\n' inventory-desk
~~~

Check version, `Installed` status, installed files, desktop entry, and dependencies. With maintainer scripts, Debian may invoke scripts from both old and new versions during upgrade phases; scripts must handle arguments properly and be idempotent.

### Remove

~~~bash
sudo apt remove inventory-desk
~~~

Remove deletes package files while keeping `conffiles` and certain configuration data per `dpkg` rules. Check whether the package enters the removed-with-config-files state if applicable.

### Purge

~~~bash
sudo apt purge inventory-desk
~~~

Purge removes the package and `dpkg`-managed `conffiles`, and invokes `postrm` with the `purge` action. Data in a user's home directory or files created by the application outside package tracking are not automatically removed by `dpkg`; if removal is desired, it requires a dedicated policy and action.

Inspect status:

~~~bash
dpkg-query -W -f='${Package} ${Status}\n' inventory-desk
dpkg -L inventory-desk
~~~

After purge, querying the package may report that the package is no longer present; verify with the appropriate command and exit code rather than only grepping text output.

### Testing Maintainer Scripts

If the DEB includes `preinst`, `postinst`, `prerm`, or `postrm`:

- Test install, upgrade, remove, purge, and failed-upgrade flows.
- Scripts must be idempotent because `dpkg` may re-invoke them during error recovery.
- Do not silently overwrite user configuration.
- Handle cases where dependencies are not yet fully configured.
- Do not assume all external commands are available during `postrm`.
- Check exit codes and package state when a script fails.

You can inspect scripts in an installed package using:

~~~bash
dpkg-query --control-show inventory-desk postinst
dpkg-query --control-show inventory-desk prerm
dpkg-query --control-show inventory-desk postrm
~~~

Run script inspection commands only when the package contains those control scripts. If the package lacks a script, the command may report it as not found.

## 11. Fedora/RHEL/openSUSE RPM: Testing Transaction Upgrades

RPM is managed via the distribution's package manager. On DNF systems, prefer DNF for dependency resolution:

~~~bash
sudo dnf install ./inventory-desk-2.4.1-1.x86_64.rpm
~~~

Upgrade with a new package:

~~~bash
sudo dnf upgrade ./inventory-desk-2.4.2-1.x86_64.rpm
rpm -q inventory-desk
~~~

`rpm -U` can be used in dedicated test environments:

~~~bash
sudo rpm -Uvh inventory-desk-2.4.2-1.x86_64.rpm
~~~

### Uninstall

~~~bash
sudo dnf remove inventory-desk
~~~

Verify the package is gone:

~~~bash
rpm -q inventory-desk
~~~

### Testing RPM Scriptlets

RPM supports scriptlets such as `%pre`, `%post`, `%preun`, and `%postun`. During an upgrade transaction, RPM installs the new version and removes the old version as related operations; scriptlet arguments distinguish initial install, upgrade, and final removal.

Inspect packaged scriptlets:

~~~bash
rpm -q --scripts inventory-desk
~~~

Scenarios to verify:

- Fresh install does not run uninstall cleanup.
- Upgrade does not delete data or services needed by the new version.
- Only removal of the final remaining version cleans up package-specific resources.
- Scriptlets can run in a transaction environment with dependencies and filesystem in transitional states.
- Failing exit codes are captured and do not leave the transaction in an unrecoverable state.

RPM does not provide full rollback of all scriptlet side effects like a database transaction. Therefore, scriptlets must be short, repeatable, check conditions before altering the system, and avoid irreversible data migrations without backups.

## 12. Distinguishing Installer Rollback from Data Rollback

Package manager rollback typically restores package files or installation state within the scope managed by the tool. It does not automatically reverse every change made by the application.

For example:

- Windows Installer has a rollback mechanism for actions authored in the MSI; custom actions need matching rollback actions.
- `dpkg` has error unwinding for many unpack/upgrade steps, though some points cannot be reversed; maintainer scripts must handle error states.
- RPM scriptlets can create side effects that transactions do not automatically undo.
- macOS Installer writes receipts and installs payloads; there is no universal mechanism to restore all application data after a failing custom script.

For database migrations, use backups, repeatable migrations, and a separate recovery plan. Never rely on uninstalling an installer to revert a database schema to a previous version.

## 13. Testing Downgrades and Data Compatibility

Downgrades must be treated as a separate flow. Do not assume installing an old version over a new version will work.

Test:

1. Install version N and create data using the new schema.
2. Attempt installing N-1 via the package manager.
3. Confirm the installer rejects downgrades if the product does not support them.
4. If downgrades are supported, confirm schema and data formats are compatible.
5. Verify data after downgrading using the older application.
6. If incompatible, require restoring a backup or retaining data for re-upgrading.

For Windows MSI, inspect the Upgrade table and conditions blocking newer versions. For DEB/RPM, compare package versions per the package manager's algorithm. For macOS, check bundle versions and the product's update policy.

## 14. Testing Running Processes and Locked Files

Installers can fail when the application or service holds open files. Test:

- Upgrading while the application window is open.
- Uninstalling while the application is running in the background.
- Service actively processing requests.
- Log files or databases actively being written.
- Another user logged in and using the application.
- Machine suspending/restarting during installation if the product has long deployment flows.

Expected behavior must be explicit: prompt to close the app, stop services cleanly, wait for processes to exit, or request a restart. Never delete actively running binaries in a way that silently breaks the application.

## 15. Testing Permissions and Installation Scope

### Windows

- Install per-user with a standard account.
- Install per-machine with administrative privileges.
- Upgrade within the same installation context.
- Attempt a cross-context upgrade (per-user/per-machine) and confirm behavior matches policy.
- Ensure one user's uninstall does not delete another user's installation or data.

### macOS

- Install PKG requiring admin and manually drag app bundle to Applications.
- Check file ownership, executable bits, and Gatekeeper.
- Check login items or launch daemons for proper user/system scope.
- Do not delete system files or shared Library directories outside application scope.

### Linux

- Install system package via `sudo` and verify owner/group.
- Run the application as a standard user.
- Remove the package via package manager and check another user's home data.
- Check systemd services if the product includes a service; confirm enable/disable state stays right after upgrade/remove.

## 16. Testing File Associations, Shortcuts, and Services

OS integration components must be verified across all three stages:

| Component | Fresh Install | Upgrade | Uninstall |
|---|---|---|---|
| Shortcut/menu entry | Created with accurate name and target | Points to new launcher, no duplicates created | Removes app-created entries |
| File association | Registers extension/MIME type | Keeps association and updates icon/launcher if needed | Unregisters app-owned entries; respects other default choices |
| Service | Created and started properly | Restarts after updating binaries/config | Stops, disables, and removes per policy |
| Scheduled task/auto-start | Registered for right user/system | Not duplicated | Removes app-created entries |
| Environment variable/PATH | Added in right scope | Not appended repeatedly | Restores prior value if installer owns the change |
| Firewall rule | Creates minimal rule if needed | Updates rule if identifier changes | Removes app rule |

Do not remove another application's default handler or shortcuts. If a user switched the default app, uninstallation should remove the product's own registration without reassigning another app.

## 17. Testing Repeated Installation and Idempotency

Some device management systems may issue the same install command multiple times. Thus, idempotency tests are valuable:

1. Run a fresh install once.
2. Re-run the same installer.
3. Verify there are no duplicate shortcuts, services, or registry entries.
4. Verify user configuration is not reset.
5. Verify the package manager does not record unexpected multiple package identities.
6. Re-run migration or setup tasks if any and verify results do not change unintentionally.

For maintainer scripts or RPM scriptlets, design operations to be safe to re-run. Avoid commands that blindly append lines to config files without checking whether the line already exists.

## 18. Testing Failures and Recovery

In an isolated environment, induce reproducible failures:

- Insufficient disk space.
- Insufficient write permissions to target directory.
- Application files locked.
- Missing dependency in repository.
- Configuration script returning an error code.
- Data migration failure.
- Network drop while package manager downloads dependencies.
- User cancelling the installer mid-way.

After the failure, verify:

1. Non-zero exit code or accurate error message.
2. Logs clearly record the failing step.
3. Package manager does not report the app as fully installed if incomplete.
4. Previous version still runs if rollback is expected.
5. User data is not deleted or truncated.
6. Installer can be re-run, repaired, or configuration completed.
7. No service or process remains in a half-installed state.

Do not assume every package system has identical rollback behavior. Design recovery around the real capabilities of Windows Installer, `dpkg`, RPM, and Installer.app.

## 19. Evidence and Inspection Commands by Platform

| Platform | Verify Installed Package | Verify Version/Files | Uninstall |
|---|---|---|---|
| Windows MSI | Apps/Installed apps or Windows Installer product registration | MSI database, `msiexec` log, file versions | `msiexec /x ProductCode` |
| macOS PKG | `pkgutil --pkgs`, `pkgutil --pkg-info` | `pkgutil --files`, `Info.plist` | Vendor uninstaller or designed removal procedure |
| Debian | `dpkg-query -W` | `dpkg-query`, `dpkg -L` | `apt remove` or `apt purge` |
| RPM | `rpm -q package-name` | `rpm -qi`, `rpm -ql`, `rpm -q --scripts` | `dnf remove` or `rpm -e` |

macOS commands:

~~~bash
pkgutil --pkgs
pkgutil --pkg-info com.example.inventory.pkg
pkgutil --files com.example.inventory.pkg
~~~

Debian commands:

~~~bash
dpkg-query -W -f='${Package} ${Version} ${Status}\n' inventory-desk
dpkg -L inventory-desk
~~~

RPM commands:

~~~bash
rpm -q inventory-desk
rpm -qi inventory-desk
rpm -ql inventory-desk
rpm -q --scripts inventory-desk
~~~

Windows commands:

~~~powershell
Get-AuthenticodeSignature .\InventoryDesk.exe
Get-ItemProperty 'HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*' |
    Where-Object DisplayName -Like '*InventoryDesk*' |
    Select-Object DisplayName, DisplayVersion, UninstallString
~~~

Uninstall registration locations vary by per-user/per-machine and architecture. Use Windows Installer APIs or proper inventory tools when exact inspection is needed; do not hardcode a single registry path across all contexts.

## 20. Sample Test Case for a Release

| Field | Example |
|---|---|
| Test ID | INSTALL-UPGRADE-003 |
| Objective | Upgrade from 2.4.1 to 2.4.2 while preserving data |
| Platform | Ubuntu LTS, amd64 |
| Precondition | `inventory-desk` 2.4.1-1 installed; sample database has 100 records |
| Action | Install `inventory-desk` 2.4.2-1 via APT |
| Package result | `dpkg-query` reports 2.4.2-1 and `installed` status |
| Data result | 100 records intact; schema marker updated |
| App result | Launcher starts, reads and writes data cleanly |
| Evidence | APT logs, `dpkg-query` output, test report, database checksum |
| Outcome | PASS/FAIL and link to logs |

Keep test cases runnable on snapshots. Record installer version, OS build, architecture, user context, and input data so failures are reproducible.

## 21. Common Pitfalls in Lifecycle Testing

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Fresh install works but upgrade fails | Only tested on clean machines | Add tests from N-1 and oldest supported version. |
| User configuration gets reset | Installer overwrites default config file | Separate package-owned config from user config; test merge/migration. |
| Uninstall deletes database | Data located inside directory removed with binaries | Partition data directory and define retention/removal policy. |
| Debian remove leaves configs behind | Normal behavior for `conffiles` | Test `remove` and `purge` as two distinct cases. |
| macOS `pkgutil` still lists package after deleting app | Receipt still exists or only app file was removed | Check receipts and files separately; remember `--forget` only deletes the receipt. |
| RPM upgrade deletes services/data | Scriptlet treats upgrade like final uninstall | Check scriptlet arguments and clean up only on final package removal. |
| MSI installs side by side with old version | UpgradeCode or Upgrade table mismatch | Inspect MSI metadata and test real major upgrades. |
| Upgrade fails and app no longer starts | Migration or script created irreversible side effects | Back up, make migrations idempotent, and define data recovery. |
| Auto-start still exists after uninstall | Failed to clean up service, launch agent, or scheduled task | Add post-uninstall checks for every integration point. |
| Reinstall creates duplicate shortcuts/services | Non-idempotent setup | Check existing state before creating and clean up app-owned entries. |

## 22. Recommended Release Testing Workflow

1. Create clean OS snapshots for each supported platform and architecture.
2. Install the older version and create representative configuration and data.
3. Test upgrading to the new version, including direct upgrades and upgrades from the oldest supported version.
4. Check migrations, shortcuts, file associations, services, permissions, and package metadata.
5. Test downgrades and installation failures in an isolated environment.
6. Uninstall after fresh install and after upgrade.
7. Verify DEB `remove`/`purge` and PKG receipts according to their exact semantics.
8. Reinstall and confirm data is preserved or initialized per policy.
9. Repeat tests with standard user, admin, and multiple users where supported.
10. Store logs, versions, OS builds, architectures, input data, and results.

## 23. Applying This in Modern Java Workflows

- Use **jpackage** to build artifacts for each platform; build and test on the matching OS.
- Separate tests for fresh install, upgrade, uninstall, reinstall, and failure recovery.
- On Windows, keep UpgradeCode stable and check ProductVersion, ProductCode, and installation context.
- On macOS, distinguish PKG receipts from app bundles dragged from DMG; do not use **pkgutil --forget** as an uninstall command.
- On Debian, test **apt remove** and **apt purge** separately, and verify maintainer scripts and `conffiles`.
- On RPM, test **dnf upgrade/remove**, scriptlets, and behavior when transactions fail.
- Keep user data separated from binaries and default configs; back up before incompatible migrations.
- Test on clean snapshots, capture logs, and verify package manager state after every operation.
- Release only when upgrade, uninstall, and reinstall all match data policies.

A good installer test plan proves three things: fresh installs establish the right state, upgrades transition state without data loss, and uninstallation cleans up the right components without deleting user data by mistake. Verify each platform using its own package manager and OS tools, because MSI, PKG, DEB, and RPM follow different lifecycle mechanisms.

## References

- [Oracle JDK 16 — The jpackage Command](https://docs.oracle.com/en/java/javase/16/docs/specs/man/jpackage.html)
- [Oracle JDK 26 — The jpackage Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jpackage.html)
- [Microsoft Learn — Major Upgrades](https://learn.microsoft.com/en-us/windows/win32/msi/major-upgrades)
- [Microsoft Learn — Applying Major Upgrades by Installing the Product](https://learn.microsoft.com/en-us/windows/win32/msi/applying-major-upgrades-by-installing-the-product)
- [Microsoft Learn — Rollback Installation](https://learn.microsoft.com/en-us/windows/win32/msi/rollback-installation)
- [Microsoft Learn — Installation Context](https://learn.microsoft.com/en-us/windows/win32/msi/installation-context)
- [Debian Policy — Package Maintainer Scripts and Installation Procedure](https://www.debian.org/doc/debian-policy/ch-maintainerscripts)
- [Debian Manpages — dpkg](https://manpages.debian.org/unstable/dpkg/dpkg.1.en.html)
- [RPM — Scriptlets and Transaction Processing](https://rpm.org/docs/latest/manual/file_triggers.html)
- [Apple — Installing Packages](https://developer.apple.com/documentation/devicemanagement/installing-packages)
- [macOS Manual — pkgutil](https://manp.gs/mac/1/pkgutil)
