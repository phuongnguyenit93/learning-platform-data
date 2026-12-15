# Checking Working Paths and Writable Configuration Locations After Installation

## 1. Why Should an Application Not Write Files to the Installation Directory?

When running from an IDE or terminal, a Java application can often create files right inside the project directory. After packaging with `jpackage` and installing for users, the application directory may reside under `Program Files` on Windows, `/opt` on Linux, or `/Applications` on macOS. Those locations are usually managed by the installer or administrators, and the user running the application does not have write permission.

If an application stores configuration, logs, cache, or user data alongside JARs/runtime files, the following situations can occur:

- The application runs during development yet fails with `AccessDeniedException` after installation.
- Updating or uninstalling deletes user configuration files.
- Two accounts share a single configuration file, overwriting each other's preferences.
- A shortcut, service, or background task launches with a different working directory than expected.
- The application accidentally overwrites resources bundled with the installation.

Keep three types of locations clearly separated:

1. **Working directory:** the process's current directory, where relative paths are resolved.
2. **Application/install directory:** where the launcher, runtime, JARs, and immutable resources installed with the application live.
3. **User data/config directory:** a separate writable location for the account running the application.

The paths of these three categories can differ. A well-packaged application does not depend on which directory the user launches it from.

## 2. The Working Directory Is Not the Installation Directory

Java provides the `user.dir` system property to represent the JVM's working directory:

~~~java
import java.nio.file.Path;

public class WorkingDirectoryProbe {
    public static void main(String[] args) {
        System.out.println("user.dir = " + System.getProperty("user.dir"));
        System.out.println("current = " + Path.of("").toAbsolutePath());
    }
}
~~~

Both values above typically correspond to the current directory when the JVM was launched. A relative path such as `Path.of("config/app.properties")` is resolved against the working directory, not automatically against the JAR location or installation directory.

The working directory can vary depending on how the application is launched:

- Terminal: usually the directory the user is currently in when invoking the command.
- IDE: usually configured in the Run Configuration.
- Shortcut/launcher: depends on the launcher and desktop environment.
- Windows Task Scheduler, systemd, or service manager: depends on the task/service configuration.
- Container: depends on `WORKDIR` or container runtime settings.

Do not use `user.dir` as a long-term configuration storage location. It is useful for displaying diagnostic information, processing user-specified input files, or resolving relative paths according to a command's contract.

## 3. Relative and Absolute Paths in Java NIO

A relative path has no independent root. Java resolves it against the current directory:

~~~java
import java.nio.file.Path;

public class PathResolution {
    public static void main(String[] args) {
        Path relative = Path.of("data", "orders.csv");
        Path absolute = relative.toAbsolutePath().normalize();

        System.out.println("Relative: " + relative);
        System.out.println("Resolved: " + absolute);
        System.out.println("Working directory: "
                + Path.of("").toAbsolutePath().normalize());
    }
}
~~~

`toAbsolutePath()` makes explicit where the path resolves; `normalize()` syntactically removes redundant elements such as `.` and `..`. It does not guarantee the file exists, is accessible, or has been canonicalized across symbolic links.

If a file is user-selected input, you can retain the chosen path or convert it to an absolute path before passing it to a background task. If the application creates a configuration file itself, construct the path from a determined user config directory rather than appending to the working directory.

## 4. Installation Directories Created by jpackage

`jpackage` creates an application image containing the launcher, application files, and Java runtime. Exact layouts vary by platform:

| Platform | Typical default installation location | Components inside the application image |
| --- | --- | --- |
| Windows | `C:\Program Files\<application>`; per-user installs may reside under `AppData\Local` | `.exe` launcher, `app` and `runtime` directories |
| Linux | `/opt/<application>` | `bin`, `lib/app`, and `lib/runtime` directories |
| macOS | `/Applications/<application>.app` | App bundle with `Contents/MacOS`, `Contents/app`, and `Contents/runtime` |

These are reference layouts; actual paths depend on installer type, installation options, and OS configuration. Users or administrators may choose different locations.

The installation directory primarily holds publisher-managed files:

- Launcher and runtime image.
- Application JARs/modules.
- Read-only default resources.
- Native libraries and resources required to run the application.

Do not treat the installation directory as a place to store configuration or data modified during usage. On Windows, directories under `Program Files` usually require administrator rights to write. On Linux/macOS, system directories are also generally non-writable by normal accounts.

## 5. Using APPDIR, BINDIR, and ROOTDIR to Reference Packaged Resources

Launchers generated by `jpackage` support runtime tokens:

- `$APPDIR`: the directory containing the application payload.
- `$BINDIR`: the directory containing the launcher executable.
- `$ROOTDIR`: the root directory of the application image.

These tokens can be used inside `--arguments` and `--java-options`. The launcher expands the tokens when the application runs. They help reference packaged resources without hard-coding OS-specific installation paths.

Example packaging default resources in the input directory:

~~~text
input/
  app.jar
  defaults/
    app.properties
  templates/
    report-template.json
~~~

Create the application image:

~~~powershell
jpackage --type app-image --name SampleApp --input input --main-jar app.jar --main-class com.example.app.Main --java-options '-Dapp.resources=$APPDIR' --dest dist
~~~

In Java, read default resources via the system property:

~~~java
import java.nio.file.Path;

Path resourceDirectory =
        Path.of(System.getProperty("app.resources"));
Path defaultConfig =
        resourceDirectory.resolve("defaults").resolve("app.properties");
~~~

Here `$APPDIR` points to resources packaged alongside the application payload. Use this path to read default files or templates; do not use it to write user configuration. Launcher documentation allows macros to be expanded in `--java-options` and `--arguments`; macro names are case-sensitive on Unix and case-insensitive on Windows.

For resources inside a JAR, prefer reading via `Class.getResourceAsStream` or `ClassLoader.getResourceAsStream`. There is no need to convert classpath resources into files just to read their contents.

## 6. Choosing Configuration Locations by Operating System

Java SE does not provide a single standard API returning the application config directory according to every OS's conventions. Desktop applications typically need to follow platform conventions:

| Operating system | Common user configuration location | Related environment variables |
| --- | --- | --- |
| Windows | `%APPDATA%\<App>` for roaming config; `%LOCALAPPDATA%\<App>` for local data/cache | `APPDATA`, `LOCALAPPDATA` |
| Linux | `$XDG_CONFIG_HOME/<app>`; defaults to `~/.config/<app>` | `XDG_CONFIG_HOME` |
| macOS | `~/Library/Application Support/<App>` | Usually based on `user.home` |

On Linux, state and cache data are typically separated per XDG:

- `XDG_STATE_HOME`, defaulting to `~/.local/state`: logs or persistent meaningful state.
- `XDG_DATA_HOME`, defaulting to `~/.local/share`: application-created data.
- `XDG_CACHE_HOME`, defaulting to `~/.cache`: regenerable data.

On macOS, cache typically goes under `~/Library/Caches/<App>`. On Windows, local data and cache usually belong in `LOCALAPPDATA`. Pick locations according to data type and product policy; do not mix configuration, cache, and business data in one file.

## 7. Creating the Config Directory and Verifying Writability

A simple resolver example for the user configuration directory:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;

public final class AppDirectories {
    private static final String APP_ID = "ExampleCompany/SampleApp";

    private AppDirectories() {
    }

    public static Path configDirectory() throws IOException {
        String os = System.getProperty("os.name")
                .toLowerCase(Locale.ROOT);
        Path base;

        if (os.startsWith("windows")) {
            String appData = System.getenv("APPDATA");
            base = appData == null || appData.isBlank()
                    ? Path.of(System.getProperty("user.home"),
                            "AppData", "Roaming")
                    : Path.of(appData);
        } else if (os.startsWith("mac")) {
            base = Path.of(System.getProperty("user.home"),
                    "Library", "Application Support");
        } else {
            String xdg = System.getenv("XDG_CONFIG_HOME");
            Path candidate = xdg == null || xdg.isBlank()
                    ? null : Path.of(xdg);

            base = candidate != null && candidate.isAbsolute()
                    ? candidate
                    : Path.of(System.getProperty("user.home"), ".config");
        }

        Path directory = base.resolve(APP_ID).normalize();
        Files.createDirectories(directory);

        if (!Files.isDirectory(directory) || !Files.isWritable(directory)) {
            throw new IOException(
                    "Config directory is not writable: " + directory);
        }
        return directory;
    }
}
~~~

`APP_ID` is a stable identifier chosen by the application; in a real product, you can use a simple directory name without separators if you want the same structure across platforms. The example above illustrates path conventions; adjust directory naming, roaming policy, and permissions to match the product.

`Files.createDirectories` creates any missing parent directories. `Files.isWritable` is a useful check, though it does not guarantee a subsequent write will succeed: ACLs, quotas, mounts, or permissions can change between the check and the write. Always handle `IOException` from actual write operations.

Do not fall back to the installation directory if the user config directory is not writable. Report a clear error or use an intentional fallback such as a temporary directory strictly for regenerable data.

## 8. Distinguishing Config, State, Data, Cache, and Logs

Different file types have different lifecycles and importance:

| Data type | Examples | Characteristics | Appropriate location |
| --- | --- | --- | --- |
| Config | Endpoints, user preferences, UI options | Small, must persist across runs | User config directory or Preferences API |
| State | Sync status, checkpoints, task history | Meaningful across runs | User state/data directory |
| Data | Local databases, user-created documents | Valuable, needs backup/migration | User data directory or user-chosen path |
| Cache | Thumbnails, recomputable calculation results | Can be deleted and rebuilt | User cache directory |
| Log | Application logs, diagnostic reports | Can grow continuously, needs rotation | Log/state directory or logging service |

Do not place critical business data inside a cache. Do not delete config or data during version upgrades without an explicit migration policy. Logs should not contain passwords, access tokens, or unnecessary sensitive data.

## 9. Using the Preferences API for Small Settings

If you only need to store user preferences such as theme, language, window size, or display options, you can use `java.util.prefs.Preferences` instead of managing files manually:

~~~java
import java.util.prefs.Preferences;

public class UserSettings {
    private static final Preferences PREFS =
            Preferences.userNodeForPackage(UserSettings.class);

    public static void saveTheme(String theme) {
        PREFS.put("theme", theme);
    }

    public static String loadTheme() {
        return PREFS.get("theme", "system");
    }
}
~~~

Preferences stores data in a backing store chosen by the platform implementation; the application does not have to derive file or registry paths manually. Changes may be persisted asynchronously. If an operation must confirm durable persistence before reporting success, call `flush()` and handle `BackingStoreException`.

For modular applications, the module descriptor needs:

~~~java
module com.example.app {
    requires java.prefs;
}
~~~

Preferences fits small key/value pairs. Do not use it to replace a database or file store for large data, and do not store sensitive secrets such as passwords/tokens without appropriate protection.

## 10. Reading Default Configuration and Writing User Overrides

An update-friendly design keeps default settings in immutable resources and user overrides in the user config directory:

1. Package `defaults/app.properties` with the application.
2. On startup, read default values from the classpath or `APPDIR`.
3. If `app.properties` exists in the user config directory, read it and override allowed keys.
4. When the user changes settings, write only their override file.
5. When upgrading the application, default resources are updated with the new version; the user override file is preserved and migrated if the schema changes.

Example checking for an override file:

~~~java
Path configFile =
        AppDirectories.configDirectory().resolve("app.properties");

if (Files.exists(configFile)) {
    // Read user override configuration.
} else {
    // Use default configuration packaged with the application.
}
~~~

Do not edit default files directly inside the application image. Installers/updates can replace those files and users may lack write permissions.

## 11. Writing Configuration Files Safely and Avoiding Partial Files

When updating config, avoid overwriting an active file directly in case the application is interrupted mid-write. Write to a temporary file in the same directory and rename it:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.StandardCopyOption;

public final class ConfigWriter {
    private ConfigWriter() {
    }

    public static void write(Path configFile, String content)
            throws IOException {
        Path directory = configFile.toAbsolutePath().getParent();
        Files.createDirectories(directory);

        Path temporary = Files.createTempFile(
                directory, "app-", ".tmp");
        try {
            Files.writeString(
                    temporary, content, StandardCharsets.UTF_8);

            try {
                Files.move(
                        temporary,
                        configFile,
                        StandardCopyOption.ATOMIC_MOVE,
                        StandardCopyOption.REPLACE_EXISTING);
            } catch (AtomicMoveNotSupportedException ex) {
                Files.move(
                        temporary,
                        configFile,
                        StandardCopyOption.REPLACE_EXISTING);
            }
        } finally {
            Files.deleteIfExists(temporary);
        }
    }
}
~~~

Atomic moves are guaranteed only when supported by the filesystem/provider. When using `ATOMIC_MOVE`, other move options may be ignored and behavior if the destination file already exists is implementation-dependent; test on the target filesystem or use a versioned-file strategy if consistent replacement guarantees are needed. The fallback still requires handling write errors. For data with multiple writers or multiple processes, add appropriate locking, versioning, or transaction strategies. When storing secrets, design file permissions/ACLs and encryption according to your threat model; writing to a user directory does not automatically secure confidential data.

## 12. Diagnosing Write Permissions After Installation

When an application fails to create files, log non-sensitive diagnostics:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;

public class StorageDiagnostics {
    public static void main(String[] args) throws Exception {
        Path working = Path.of("").toAbsolutePath().normalize();
        Path home = Path.of(System.getProperty("user.home"));
        Path config = AppDirectories.configDirectory();

        System.out.println("user.dir: " + working);
        System.out.println("user.home: " + home);
        System.out.println("config: " + config);
        System.out.println("working writable: " + Files.isWritable(working));
        System.out.println("home writable: " + Files.isWritable(home));
        System.out.println("config writable: " + Files.isWritable(config));
    }
}
~~~

Do not log configuration contents, tokens, or paths containing private information unnecessarily. In production environments, provide a diagnostic mode so users or support staff can gather needed details without exposing sensitive data.

If file writing fails:

- Confirm the exact absolute path the application is using.
- Verify the directory exists and is actually a directory.
- Check the permissions of the user running the app, ACLs, quotas, and read-only filesystems.
- Confirm which account the launcher/service runs under.
- Check whether the file is locked by another process.
- Do not fix this by running the entire application with administrator/root privileges when only the storage location needs to be fixed.

## 13. Testing Application Images and Installers on a Clean Machine

Test in two phases:

**Phase A — application image**

1. Create an app image using `jpackage --type app-image`.
2. Run the launcher from a terminal with a working directory different from the image directory.
3. Run the launcher via a shortcut or the actual launch method.
4. Verify default resources are readable from `APPDIR`.
5. Verify the config directory is created in user space and override files are saved.

PowerShell example running from a different directory:

~~~powershell
Set-Location $env:TEMP
& "C:\build\dist\SampleApp\SampleApp.exe"
~~~

**Phase B — installed installer**

1. Install the application using a standard user account.
2. Launch from the shortcut/menu, not from the build directory.
3. Confirm the application does not write into the installation directory.
4. Change settings, exit, and reopen to verify persistence.
5. Update the application and confirm user config/data remain intact.
6. Uninstall per product policy and verify user data is preserved or removed according to the published choice.

Repeat on Windows, Linux, and macOS if the product supports those platforms. Test using non-administrative accounts to uncover write-permission issues hidden on development machines.

## 14. Pre-Release Checklist

- Do not use `user.dir` as the install directory or long-term config storage location.
- Do not write config/data/logs/cache into the application image or installation directory.
- Use `APPDIR`/`BINDIR`/`ROOTDIR` only to reference packaged resources or appropriate launcher locations.
- Separate config, state, data, cache, and logs by lifecycle.
- Choose user directories following Windows, Linux XDG, and macOS conventions.
- Create directories with `Files.createDirectories` and handle actual write errors.
- Use the Preferences API for small settings when suitable.
- Keep default files immutable; write user overrides in the user config directory.
- Use safe file updates and a strategy for handling concurrent writers.
- Test the launcher from a different working directory and test the installer under a standard user account.
- Verify updates/uninstalls do not lose user data outside published policy.

**Remember:** `user.dir` is the process working directory, not the installation directory. An application image generated by `jpackage` contains the launcher, app payload, and runtime; the install location is generally inappropriate for writing user data. Use `APPDIR` to read packaged resources, while config/data belong in platform-standard user directories or the Preferences API. Always test with the launcher and installer using a non-privileged account.

## Official References

- [The jpackage Command — JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jpackage.html)
- [Packaging Overview — JDK 26](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-overview.html)
- [Packaging Tool User's Guide — JDK 26](https://docs.oracle.com/en/java/javase/26/jpackage/index.html)
- [System API — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/System.html)
- [Path API — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Path.html)
- [Files API — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html)
- [Preferences API — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.prefs/java/util/prefs/Preferences.html)
