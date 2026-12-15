# Preserving User Data Across Application Upgrades or Uninstallation

Java applications packaged with `jpackage` can be installed, upgraded, and uninstalled via native operating system installers. For user data to survive these operations, store data in a user-dedicated directory separate from the application's installation directory.

`jpackage` packages the program and runtime; it does not design storage policies, backups, or business data migrations for you. Applications need their own rules for data locations, schema versions, migrations, rollbacks, and uninstallation behavior.

## 1. Distinguishing Installation Directories from User Data

The installation directory contains components shipped by the developer: launcher, executables, JARs or modules, the bundled Java runtime, native libraries, and release resources.

User data is content created or modified during usage: local databases, documents, projects, exports, personal settings, workspace state, history, and metadata.

Do not store critical data inside the installation directory. Installers may replace or delete this directory during upgrades; the directory may allow writes only by administrators; multiple accounts may share a single installation.

| Component | Recommended Location |
|---|---|
| JARs, launcher, runtime | Installation directory managed by the installer |
| User's private data | Dedicated data directory for that account |
| Personal configuration | User's config directory |
| Regenerable cache | User's cache directory |
| User-created documents | User-chosen location or appropriate Documents folder |
| Secrets, tokens, passwords | Operating system credential store |

User data must survive when the installation directory is replaced or removed.

## 2. Why Upgrades Can Cause Data Loss

Common design mistakes:

- Writing databases to a directory next to JAR files or the launcher.
- Using the current working directory as the file storage location.
- Overwriting user configuration files with default configurations on every install.
- Bundling live runtime data into the installer and overwriting existing data on upgrade.
- Deleting the entire application folder without distinguishing program files from data.
- Changing database structure without backups or migrations.

Example to avoid:

```java
Path database = Path.of("data", "inventory.db");
```

Relative paths depend on the current working directory. When the launcher is opened from a shortcut, terminal, or different directory, the application may write data to different locations. If that path falls inside the application image, the installer may replace it during upgrades.

Determine a stable data directory per account and platform. Do not tie that directory to the application version, because a new version must find the previous version's data.

## 3. Data Storage Locations by Operating System

Each operating system has its own conventions for application data. For a single account's private data, use the following locations:

| Operating System | Application Data | Configuration | Cache |
|---|---|---|---|
| Windows | `%LOCALAPPDATA%/Vendor/App` | `%APPDATA%/Vendor/App` or `LocalAppData` as needed | `%LOCALAPPDATA%/Vendor/App/Cache` |
| macOS | `~/Library/Application Support/App` | `~/Library/Preferences` or `Application Support` | `~/Library/Caches/App` |
| Linux | `$XDG_DATA_HOME/app` or `~/.local/share/app` | `$XDG_CONFIG_HOME/app` or `~/.config/app` | `$XDG_CACHE_HOME/app` or `~/.cache/app` |

Points to note:

- Windows `%APPDATA%` is typically intended for roaming data following user profiles; `%LOCALAPPDATA%` is for machine-local data. Large databases or caches usually fit `LocalAppData` better.
- macOS uses `Application Support` for application data. `Caches` is for regenerable data; never store the sole copy of user documents there.
- Linux follows the XDG Base Directory Specification. Variables `XDG_DATA_HOME`, `XDG_CONFIG_HOME`, `XDG_STATE_HOME`, and `XDG_CACHE_HOME` can be customized by users. When unset, applications use default directories under home.
- User-created documents do not necessarily belong inside the application's private data directory. If users pick a save location, preserve that location and never relocate it automatically during upgrades.

The application folder name must stay stable across versions. You can use the product name combined with vendor name or a fixed application identifier. Do not rename the data folder just because the product's display name changes.

## 4. Java Example for Resolving the User Data Directory

The following example chooses a data directory using common Windows, macOS, and Linux conventions. It uses `user.home` as fallback and respects `XDG_DATA_HOME` when it is an absolute path.

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;

public final class AppPaths {
    private AppPaths() {
    }

    public static Path userDataDirectory(String appId) {
        if (appId == null || !appId.matches("[A-Za-z0-9._-]+")
                || appId.equals(".") || appId.equals("..")) {
            throw new IllegalArgumentException("Invalid application id");
        }

        Path home = Path.of(System.getProperty("user.home"));
        String os = System.getProperty("os.name").toLowerCase(Locale.ROOT);

        if (os.contains("win")) {
            String localAppData = System.getenv("LOCALAPPDATA");
            Path base = localAppData == null || localAppData.isBlank()
                    ? home.resolve("AppData").resolve("Local")
                    : Path.of(localAppData);
            return base.resolve(appId);
        }

        if (os.contains("mac")) {
            return home.resolve("Library")
                    .resolve("Application Support")
                    .resolve(appId);
        }

        String xdgDataHome = System.getenv("XDG_DATA_HOME");
        Path base = xdgDataHome != null && !xdgDataHome.isBlank()
                && Path.of(xdgDataHome).isAbsolute()
                ? Path.of(xdgDataHome)
                : home.resolve(".local").resolve("share");

        return base.resolve(appId);
    }

    public static void main(String[] args) throws Exception {
        Path dataDirectory = userDataDirectory("com.example.inventory");
        Files.createDirectories(dataDirectory);

        Path database = dataDirectory.resolve("inventory.db");
        System.out.println(database);
    }
}
```

`appId` should be a stable identifier defined by the application, not taken from arbitrary user input. The example creates the directory if it does not yet exist. In real applications, handle `IOException`, access permissions, and cases where directories cannot be created.

This illustrates the application's private data directory. Configuration, caches, and logs may need separate folders per platform conventions. On Linux, if the application stores runtime state or logs needing to persist across sessions that are not primary data, consider `XDG_STATE_HOME`.

## 5. Separating Data, Config, Cache, Logs, and Secrets

Do not put every file type into one folder and delete or back them up identically.

| Type | Examples | Policy |
|---|---|---|
| Data | Databases, user-created content | Preserve across upgrades; back up before migrations |
| Config | Preferences, endpoints, UI settings | Keep user settings; merge with new defaults in a controlled manner |
| Cache | Temporary images, re-downloadable data | Can be deleted and regenerated |
| Log/state | Operational logs, process state | Have dedicated size and retention policies |
| Secret | Passwords, access tokens, private credentials | Use the operating system's credential store when available |

Do not store plaintext secrets in configuration files merely because the file resides in a user's private directory. Directory permissions restrict other users, but do not substitute for a dedicated credential vault.

Do not use caches to store the sole copy of data. Caches can be cleared by users, cleanup utilities, or the application itself.

## 6. Keeping Data Intact When Installing an Upgrade

The installer should replace program files inside the installation directory. User data must live in an independent location so this process does not touch databases, configuration, or documents.

An upgrade workflow should include these steps:

1. Resolve the application's stable data directory.
2. Close processes writing data or acquire appropriate locks.
3. Read the current schema version.
4. Create a backup before performing risky migrations.
5. Run required migrations in sequence.
6. Record the new schema version only after migrations complete.
7. Start the application and verify data can be read and written.
8. Retain backups per retention policy so recovery is possible if post-upgrade defects appear.

Do not copy a default database from the installer over an existing database. When seeding initial data, initialize only when no data file or database exists yet.

## 7. Distinguishing Application Version from Data Schema Version

The application version and data structure version serve different purposes.

- **Application version:** the released product version, such as `2.4.1`.
- **Schema version:** the database schema or file format version, such as `7`.

One release might only adjust the UI without changing the schema. Conversely, another release might require a data migration despite a tiny application version change.

Store the schema version where it can be reliably inspected, such as a database metadata table:

```sql
CREATE TABLE IF NOT EXISTS app_metadata (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

INSERT INTO app_metadata (key, value)
VALUES ('schema_version', '1');
```

This is a general SQL example; exact syntax and migration strategies depend on the database engine. Never infer the current schema from the application version string.

## 8. Migrations Must Have Backups and Recovery Capability

Migrations transform data from an old schema to a new schema. Before making changes, the application needs to know which version the data is currently at and which migrations must run.

A good migration workflow:

- Has explicit source and target versions.
- Executes sequentially without skipping intermediate migrations.
- Can detect migrations that already completed.
- Uses transactions when supported by the database and changes are transactional.
- Creates a backup or safe copy before irreversible changes.
- Updates the schema version only after all steps succeed.
- Reports clear messages if unable to proceed.

Logic example:

```java
int currentVersion = database.readSchemaVersion();

if (currentVersion < TARGET_SCHEMA_VERSION) {
    backupService.createBackup(databasePath);

    migrationRunner.migrate(
        database,
        currentVersion,
        TARGET_SCHEMA_VERSION
    );

    // Only update version after all migrations finish.
    database.writeSchemaVersion(TARGET_SCHEMA_VERSION);
}
```

This is pseudocode illustrating work ordering; exact database APIs and migration runners depend on the application. If migrations can re-run after an interrupted process, design each step to be idempotent or use clear state markers.

For file-based data, write and fully verify a new file on the same filesystem, then replace the old file via a rename operation. `ATOMIC_MOVE` may not be supported by every filesystem; have a fallback strategy and keep a backup when atomic replacement is unavailable.

## 9. Handling Failed Upgrades or Rollbacks to an Older Version

Upgrading binaries and migrating data are related changes, yet cannot always be rolled back simultaneously. The new version may have migrated the database to a schema that the old version cannot understand.

Before release, decide:

- Can the old version read the new schema?
- Should backward compatibility be preserved for a transition period?
- If a migration fails, can a transaction roll back or must a backup be restored?
- If a user reinstalls an older version, what state will data be in?
- Where are backups stored, who can read them, and when are they pruned?

If downgrades are unsupported, clearly warn before incompatible migrations. Never automatically restore an old backup without accounting for new data created after that backup was taken; doing so can erase recent user changes.

## 10. Not Overwriting Personal Configuration During Updates

A common bug is an installer or application copying a default config file directly onto the user configuration path on every launch.

Separate:

- Read-only default configuration packaged with the application.
- User-customized configuration stored outside the installation directory.
- New settings added in later versions, merged in a controlled way.

On upgrade, the application can load new defaults and apply user overrides on top. If config structure needs transforming, create a backup first, write the new file, and replace only after verification succeeds.

Do not delete unrecognized configuration keys without an explicit migration policy. User libraries or plugins might still depend on those keys.

## 11. Multiple User Accounts and Shared Data

If an application is installed once machine-wide, multiple accounts may run the same binary while each person needs separate data.

- Per-user databases or profiles should reside inside that account's data directory.
- Never write personal data into a shared installation directory.
- Never use a single database file inside a machine-wide folder if multiple users can write concurrently without synchronization.
- Genuinely shared data requires a dedicated location and access control design, such as a service or managed shared directory.

On Windows, a machine-wide folder like ProgramData can suit managed shared configuration or resources, but is not automatically suitable for individual user profiles. On Linux, `/var/lib` is for system-level service state data; do not substitute it for personal home data. On macOS, system-wide shared data must be placed in an appropriate location with explicit ownership.

If the application supports both per-user and per-machine installations, test both modes. The installation location may vary, but the rule for determining each user's data directory must stay consistent.

## 12. Uninstalling While Preserving Data

Uninstalling should normally delete program files and installer-managed components. User data should be preserved by default in case users reinstall or need to export data later.

A practical rule:

- Delete launchers, binaries, bundled runtimes, and files inside the installation directory.
- Keep databases, configs, and user content in the separate data directory.
- Keep user-saved documents in locations they selected.
- Clear caches only if product policy allows; caches do not hold unique data.
- Never delete shared data while other applications or accounts still use it.

On Windows, MSI uninstallation typically manages files installed in the installation directory; data outside that directory such as LocalAppData or Roaming AppData should not be deleted merely by uninstalling the app. On macOS, deleting an app bundle from Applications does not automatically imply data in `~/Library/Application Support` was deleted. On Linux, removing a package should not delete user data in home directories.

Exact behavior depends on the installer, package manager, publisher scripts, and user choices. Do not assume every native package format has identical semantics. Test uninstallation on each platform and confirm data meant to stay remains intact.

## 13. If Allowing Data Deletion on Uninstall

Some products need to offer an option to delete all application data. This must be deliberate and clearly state its consequences.

The design should:

1. Preserve critical data by default unless the user explicitly requests deletion.
2. Clearly display the directories and data types to be deleted.
3. Give users an opportunity to export or back up before deletion.
4. Require explicit confirmation for irreversible operations.
5. Delete only the dedicated data directory belonging to the identified application identifier.
6. Never delete files or directories users chose to save elsewhere.
7. Never delete shared data or data owned by other applications.

If providing a dedicated cleanup utility, resolve real paths, verify the target resides under the application's dedicated data directory, and handle symbolic links/junctions carefully. Avoid recursive delete commands built from concatenated untrusted input strings.

An uninstaller should never delete a shared directory merely because its name contains the product name. A directory may hold data for multiple versions or components.

## 14. Role and Limitations of jpackage

`jpackage` creates application images or native packages from Java applications. It supports platform-specific packaging options, but does not decide business data schemas, backup mechanisms, migrations, or personal data retention policies.

Therefore:

- Store data in a stable location defined by the application.
- Implement migrations inside application logic or dedicated data management components.
- Never place user databases inside the jpackage input directory or installation directory.
- Never package a personal database into the installer to overwrite existing data.
- If platform-specific uninstall behavior is needed, design and test per package backend; do not assume a single portable cleanup hook applies across all installers.
- Never use resource files or installer config files as runtime storage for user data.

`jpackage` does not replace database migration frameworks, backup services, or data lifecycle policies. These remain the responsibility of the application and operational workflows.

## 15. Testing Upgrades and Uninstallation

Do not test only fresh installs. Data loss risks typically surface when transitioning from an older version to a newer version or during uninstallation.

| Scenario | What to Verify |
|---|---|
| Fresh install | Data directory created properly with write permissions |
| Upgrade without schema change | Old database and config remain intact |
| Upgrade with migration | Backup exists, migration completes, schema version accurate |
| Failed migration | Backup preserved, app reports clear error, new schema not marked |
| Relaunch after upgrade | New data reads/writes normally |
| Uninstall | Program files removed, data handled per policy |
| Reinstall | Application picks up preserved data |
| Multiple accounts | Each user sees only their own profile |
| Uninstall with shared data | Resources still used by other components are not deleted |
| Confirmed data deletion | Deletes only the app's own directory after user consent |

Run scenarios on every released installer type. Application images, MSIs, DEB/RPMs, PKGs, and DMGs do not necessarily share identical install and uninstall procedures.

## 16. Common Mistakes

**Storing databases next to the launcher or JAR.** Installers may replace or delete the installation directory. Use a dedicated data directory.

**Using the current working directory.** This location depends on how the app is launched. Resolve stable paths per operating system and account.

**Binding data directory names to the app version.** New versions will fail to find old data or create new databases. Use a stable application identifier and manage schema versions separately.

**Overwriting user config with new defaults.** Separate default configs from user overrides; merge them cleanly on upgrade.

**Testing only fresh installs.** You must test upgrading from currently released versions, failed migrations, uninstallation, and reinstallation.

**Upgrading schemas without backups.** This can render data unreadable by older versions. Back up before migrating and define a rollback strategy.

**Deleting data by default on uninstall.** Users may want to reinstall or export data later. Keep data per clear policy and delete only when requested.

**Deleting shared folders.** This can destroy data belonging to other accounts or applications. Verify ownership and scope before cleanup.

**Assuming jpackage migrates data automatically.** `jpackage` packages the application; migration is the responsibility of the application or data layer.

**Not checking write permissions.** Shared installation directories may disallow writes by standard users. Write data into user-dedicated locations.

## 17. Key Takeaways

- Separate installation directories from user data.
- Use locations matching Windows, macOS, or XDG on Linux.
- Keep application identifiers and data directories stable across versions.
- Distinguish data, config, cache, log/state, and secrets.
- Separate application versions from data schema versions.
- Back up before migrations; mark new schemas only after migrations succeed.
- Design sequential, recoverable migrations that handle re-runs safely.
- Never overwrite personal config or existing databases during upgrade installs.
- Uninstall should remove program components and preserve user data per published policy.
- If offering data deletion, describe scope clearly and require explicit confirmation.
- Never assume all native installers share identical data retention/deletion behavior.
- Test fresh install, upgrade, failed migration, uninstall, and reinstall on every platform.

A good installer not only installs the application cleanly but also respects data created by the user. When data directories are independent of installation directories, migrations are backed up, and uninstall behavior follows clear policy, Java applications can be updated or removed without unintended data loss.

## References

- [The jpackage Command – Java SE 16](https://docs.oracle.com/en/java/javase/16/docs/specs/man/jpackage.html) — options for creating application images and native packages.
- [JEP 392 – Packaging Tool](https://openjdk.org/jeps/392) — `jpackage` became a production-ready tool in Java 16.
- [XDG Base Directory Specification](https://specifications.freedesktop.org/basedir-spec/latest/) — data, config, state, and cache directory conventions on Linux/Unix desktops.
- [Microsoft Known Folders](https://learn.microsoft.com/en-us/windows/win32/shell/knownfolderid) — standard folders in Windows user profiles.
- [Apple File System Programming Guide – File System Basics](https://developer.apple.com/library/archive/documentation/FileManagement/Conceptual/FileSystemProgrammingGuide/FileSystemOverview/FileSystemOverview.html) — application and data directory conventions on macOS.
