# Determining the Storage Root Independently of the Working Directory

A Java application can be launched from an IDE, a terminal, an OS service, a scheduled task, or any directory chosen by an operator. If the application stores data at a relative path such as `data/records.log`, the file's location depends on the process's working directory. The same program can therefore create multiple separate data stores simply because it was launched from different places.

For persistent storage, an application needs to establish a **storage root** from a stable configuration. All data, metadata, temporary file, manifest, and internal backup paths should be constructed from this root. The working directory can be useful when reading command arguments or processing input for a command, but it should not accidentally dictate where long-lived data is stored.

In the **DATA_PERSISTENCE_FILE_PERSISTENCE** module, we use `Path` and `Files` to organize data on the file system. Choosing the storage root is the first step in the design: it defines the boundaries of the store, where subdirectories are created, how paths are constrained, and how data is located again after the application starts in a different environment.

## 1. Why Should You Not Rely on the Working Directory?

The working directory is the current directory a process uses to interpret relative paths. In Java, the `user.dir` system property typically reflects the working directory at startup. IDEs, deployment scripts, and services may set this value differently.

Example:

```java
import java.nio.file.Files;
import java.nio.file.Path;

Path relativeFile = Path.of("data", "records.log");
Files.createDirectories(relativeFile.getParent());
Files.writeString(relativeFile, "record-1\n");
```

If the program is run with working directory `C:/apps/demo`, the file may be created at `C:/apps/demo/data/records.log`. If the same program is run from `C:/service`, the file may be created at `C:/service/data/records.log`. Both operations can succeed, yet the data is split into two stores.

Common scenarios:

- Running from an IDE uses the project root as the working directory, while running a JAR as a service uses the installation directory.
- A scheduler task runs with the service account's default working directory.
- A deployment script invokes the application after `cd`ing into another directory.
- A user opens a terminal in a different directory and runs the same Java command.
- The application is upgraded and the installation directory changes, causing relative paths to point to a new location.

The working directory is a property of how the process was launched, not the identity of the data store. If you want to use a relative path intentionally, explicitly anchor it relative to another stable location, such as the directory containing the selected configuration file.

## 2. What Is a Storage Root?

A storage root is the root directory an application chooses for managing long-lived data. For example:

```text
application-data/
  records/
  metadata/
  temporary/
  manifests/
  backups/
```

Design guidelines:

- Choose the root once during startup and pass it into storage components.
- Build child paths using `Path.resolve(...)`, avoiding manual string concatenation.
- Do not place runtime data inside the source code directory or the packaged JAR resources directory.
- Separate user data from the installation directory so upgrading or replacing the application does not accidentally delete data.
- Clearly define read/write permissions and directory ownership.
- Log the selected root along with its configuration source to aid diagnostics.

The root is the anchor of the storage layout. Once the root is determined, other components do not need to guess locations based on `user.dir`.

## 3. Selecting the Root from Stable Configuration

An application can receive the root from multiple sources. A typical, easy-to-operate precedence order is:

1. Command-line arguments, e.g., `--data-dir`.
2. System properties, e.g., `-Dapp.data.dir=/srv/myapp/data`.
3. Environment variables, e.g., `APP_DATA_DIR`.
4. A default location per user account or deployment configuration.

The exact order is an application decision, but it must be documented and consistent. When multiple sources are set, the higher-precedence source wins; the application should log the chosen source so operators do not mistakenly believe an environment variable is active when a command-line argument overrides it.

Example root selection with Java 17:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

final class StorageRoot {
    static Path choose(String commandLineValue) throws IOException {
        String configured = firstNonBlank(
                commandLineValue,
                System.getProperty("app.data.dir"),
                System.getenv("APP_DATA_DIR"));

        Path candidate;
        if (configured != null) {
            candidate = Path.of(configured);
            if (!candidate.isAbsolute()) {
                throw new IllegalArgumentException(
                        "app.data.dir must be an absolute path: " + configured);
            }
        } else {
            String userHome = System.getProperty("user.home");
            if (userHome == null || userHome.isBlank()) {
                throw new IllegalStateException("Could not determine user.home");
            }
            Path home = Path.of(userHome);
            if (!home.isAbsolute()) {
                throw new IllegalStateException("user.home must be an absolute path");
            }
            // Simple fallback example; desktop apps should follow
            // each operating system's application data directory conventions.
            candidate = home.resolve(".example-app").resolve("data");
        }

        return initialize(candidate);
    }

    private static String firstNonBlank(String... values) {
        for (String value : values) {
            if (value != null && !value.isBlank()) {
                return value;
            }
        }
        return null;
    }

    private static Path initialize(Path candidate) throws IOException {
        if (!candidate.isAbsolute()) {
            throw new IllegalArgumentException("Storage root must be an absolute path");
        }
        Path absolute = candidate.normalize();
        Files.createDirectories(absolute);
        if (!Files.isDirectory(absolute)) {
            throw new IOException("Storage root is not a directory: " + absolute);
        }
        // Return the path with symbolic links resolved at initialization time.
        return absolute.toRealPath();
    }
}
```

This example requires Java 11 or later because it uses `Path.of(...)` and `String.isBlank()`. An explicitly configured root must be an absolute path. If the application wants to accept relative paths, define a stable base for resolving them; never silently fall back to the working directory.

`Files.createDirectories(...)` creates any missing parent directories as well. If a component along the path already exists but is not a directory, the operation may fail. After creation, `toRealPath()` resolves the existing path and symbolic links by default. The application must decide whether to accept a symbolic link as the root; the example above accepts it and retains the resolved path at startup.

## 4. When Relative Paths Are Needed, Anchor to the Config File

Sometimes a product wants a data directory located next to its configuration file. In that case, the relative path must be resolved from the directory containing the selected configuration file, not from the process directory.

```java
import java.nio.file.Path;

static Path resolveRelativeToConfig(String value, Path configFile) {
    Path configured = Path.of(value);
    if (configured.isAbsolute()) {
        return configured.normalize();
    }

    if (!configFile.isAbsolute()) {
        throw new IllegalArgumentException("configFile must be an absolute path");
    }
    Path configDirectory = configFile.normalize().getParent();
    if (configDirectory == null) {
        throw new IllegalArgumentException("Configuration file has no parent directory");
    }
    return configDirectory.resolve(configured).normalize();
}
```

For example, if the selected configuration file is at `/etc/example-app/app.properties` and the value is `../data`, the application resolves it from `/etc/example-app`, producing `/etc/data`. You must check whether the result stays within an allowed region; relative paths can contain `..` to traverse up to parent directories.

Crucially, `configFile` itself must also come from a stable location. If the application locates the configuration file using a relative path based on the working directory, anchoring data to the config file can still indirectly depend on how the process was launched.

## 5. Default Locations Across Operating Systems

There is no single standard Java API that automatically chooses the right user data directory for every operating system. `user.home` provides the home directory of the account running the process, but application conventions vary by platform.

| Platform | Common location for user application data |
|---|---|
| Windows | Directory under `%APPDATA%` for roaming data or `%LOCALAPPDATA%` for local data |
| macOS | `~/Library/Application Support/<App Name>` |
| Linux/Unix desktop | `$XDG_DATA_HOME/<app-name>`, typically defaulting to `~/.local/share/<app-name>` |
| Server or container | Explicitly configured path, e.g., `/var/lib/<app>` or a mounted volume |

These examples are deployment conventions, not fixed paths for every environment. An application running under a service account may have a different `user.home` than an interactive user. In containers, the home directory may be ephemeral or not persisted across container recreations. For data that must survive across deployments, explicitly configure a persistent volume or storage root.

On Windows, you can read the `APPDATA` or `LOCALAPPDATA` environment variables; on Linux, you can read `XDG_DATA_HOME`. If the corresponding variable is absent, the application applies its documented fallback. Do not manually concatenate `C:\Users\...` or assume drive letters.

## 6. Using Path to Construct Child Paths

Once you have a root, construct child paths using `resolve`:

```java
import java.nio.file.Path;

// Windows example; root has been selected and verified as an absolute path.
Path root = Path.of("D:/app-data/example");
Path recordsDirectory = root.resolve("records");
Path metadataDirectory = root.resolve("metadata");
Path recordFile = recordsDirectory.resolve("record-42.bin");
Path metadataFile = metadataDirectory.resolve("record-42.properties");
```

`resolve` joins components according to the provider's rules. This handles separators appropriate to the operating system and avoids errors from string concatenation with `+`. Do not write `root.toString() + "/records/" + id` because it easily produces malformed paths, especially with trailing separators, special characters, or different providers.

Directory structure can be created at startup:

```java
Files.createDirectories(root.resolve("records"));
Files.createDirectories(root.resolve("metadata"));
Files.createDirectories(root.resolve("temporary"));
Files.createDirectories(root.resolve("backups"));
```

There is no need to create every directory if the application does not use them; however, directory creation responsibility should reside in the store management component rather than being scattered across business classes.

## 7. Controlling Child Paths and Path Traversal

If part of a path comes from user input, never concatenate that value directly onto the root. For example, `../../other-app/secrets` can cause the path to escape the data directory.

For record IDs that must only be a single name component, validate the ID and verify the path after resolving:

```java
import java.nio.file.Path;

static Path recordPath(Path storageRoot, String recordId) {
    if (recordId == null || !recordId.matches("[A-Za-z0-9_-]{1,80}")) {
        throw new IllegalArgumentException("Invalid recordId");
    }

    if (!storageRoot.isAbsolute()) {
        throw new IllegalArgumentException("storageRoot must be an absolute path");
    }
    Path root = storageRoot.normalize();
    Path candidate = root.resolve("records")
            .resolve(recordId + ".bin")
            .normalize();

    if (!candidate.startsWith(root)) {
        throw new SecurityException("Path lies outside storage root");
    }
    return candidate;
}
```

`Path.startsWith(Path)` compares by the provider's path components, which is better suited than string comparison. However, this check only prevents escaping the root syntactically. It does not prevent a subdirectory inside the root from being a symbolic link pointing outside.

If record names can be UUIDs or application-generated internal IDs, use the normalized form and do not accept arbitrary paths from clients. If user-chosen names must be supported, store the display name in metadata and map it to a safe file name controlled by the application.

## 8. Symbolic Links and Real Root Boundaries

`normalize()` removes `.` components and collapses some `..` pairs syntactically. It does not access the file system and does not resolve symbolic links. For instance, `root/records` might appear syntactically under the root while the `records` directory is actually a symbolic link pointing elsewhere.

For existing paths, `toRealPath()` can be used to resolve symbolic links and verify the path still resides under the real root:

```java
import java.io.IOException;
import java.nio.file.Path;

static Path verifyExistingChild(Path realRoot, Path child) throws IOException {
    Path realChild = child.toRealPath();
    if (!realChild.startsWith(realRoot)) {
        throw new SecurityException("Real path lies outside storage root");
    }
    return realChild;
}
```

This function requires `realRoot` to already be resolved via `toRealPath()` and `child` to already exist. For files that do not yet exist, you can create the parent directory first, resolve the real path of the parent directory, and verify it lies under the root before creating the file. If untrusted actors can swap symbolic links concurrently, checking before opening still carries TOCTOU risk; restrict directory write permissions or use directory-relative APIs such as `SecureDirectoryStream` if the provider supports them.

The application must also decide its policy regarding a symbolic link as the root itself. Accepting a symlink root can be useful when data resides on a volume or drive mounted at a stable location. If not accepted, check attributes with `LinkOption.NOFOLLOW_LINKS` and reject symbolic links at the root position according to the deployment system's rules.

## 9. Distinguishing Configured Paths from Store Identity

A path indicates where to find the store at the current time; it is not a durable identifier of the store. When an administrator moves a data directory from one drive to another, the path changes yet the logical contents may still represent the same store. Conversely, a directory at the same path could be deleted and replaced with a brand-new store.

If the application needs to identify a store across moves, store an application-generated and managed `storeId` in a manifest or dedicated identity file. `storeId` is a logical identifier; do not use `Path`, `fileKey()`, or directory timestamps as long-lived IDs.

Example manifest:

```json
{
  "formatVersion": 1,
  "storeId": "b63c7a52-7a9d-4d77-9f8d-3f8e9b4d7c10",
  "createdAt": "2026-12-09T02:00:00Z"
}
```

When opening the store, the application checks the manifest format and `storeId`. If the manifest is missing or invalid, a well-defined initialization or recovery procedure is required. Do not silently initialize a new store at an existing path if doing so could cause the application to overlook existing data.

## 10. Encapsulating StoragePaths to Pass the Root to Components

Instead of having every class read `user.dir`, environment variables, or system properties on its own, create a path configuration object once:

```java
import java.nio.file.Path;

record StoragePaths(Path root) {
    StoragePaths {
        if (!root.isAbsolute()) {
            throw new IllegalArgumentException("root must be an absolute path");
        }
        root = root.normalize();
    }

    Path records() {
        return root.resolve("records");
    }

    Path metadata() {
        return root.resolve("metadata");
    }

    Path temporary() {
        return root.resolve("temporary");
    }

    Path backups() {
        return root.resolve("backups");
    }
}
```

The bootstrap component is responsible for selecting, creating, and verifying the root, then passing `StoragePaths` to repositories or stores. Those classes only use the provided paths and never re-select the root themselves.

```mermaid
flowchart TD
    A[CLI args / system property / environment] --> B[Select storage root]
    C[Account or deployment fallback] --> B
    B --> D[Normalize and initialize directory]
    D --> E[Verify root and access permissions]
    E --> F[StoragePaths]
    F --> G[Repository / File Store]
    G --> H[records, metadata, temporary, backups]
```

Passing configuration this way also makes testing easier: tests can create a separate temporary directory and pass that root into the store without altering the JVM-wide working directory.

## 11. Verifying the Root at Startup

Before accepting business requests, the startup component should verify:

1. The root was chosen from configuration sources with a clear precedence order.
2. The absolute path is normalized according to the provider.
3. The directory exists or was created successfully.
4. The path is a directory, not a regular file.
5. The process has the necessary permissions to read, create, and write data.
6. The symbolic link policy for the root is satisfied.
7. Required subdirectories have been created.
8. If the store already exists, the manifest or identity marker is read and verified.

`Files.isWritable(root)` can provide a preliminary check, but its result does not guarantee subsequent writes will succeed: permissions can change, the file system may become read-only, or the device may run out of space. The most practical check is to perform the required operation and handle `IOException` properly. Do not create and delete a probe file if that could cause conflicts or interfere with active data; if write permission must be tested, use a unique temporary name inside an application-managed directory.

When the root cannot be initialized, the application should report a clear configuration error and halt operations requiring data persistence. Automatically falling back to another root can make users think old data disappeared or cause the application to write to the wrong store.

## 12. Testing Independence from the Working Directory

An important test is launching the same program from two different working directories while configuring the same absolute storage root. Both runs must access the same store.

Cases to test:

- Running from the project directory, installation directory, and an unrelated directory.
- Setting the root via command-line arguments, system properties, and environment variables; verifying the precedence order.
- Leaving the root unconfigured; verifying account or deployment-environment fallback.
- Configuring a relative path; verifying the application rejects it or resolves it against the documented base.
- Root does not exist yet; verifying directory creation and permissions.
- Root points to a file; verifying startup fails with a clear message.
- Root contains spaces, Unicode characters, or OS-specific separators.
- Subdirectory contains a symbolic link pointing outside; verifying path protection policies.
- Service account lacks write permission or file system is read-only.
- Moving the store to a new location; verifying `storeId` and the manifest still identify the same store.

In unit tests, you can pass JUnit's `@TempDir` into `StoragePaths` or the store. There is no need to mutate `user.dir` JVM-wide per test because parallel tests can interfere with each other and modifying that property does not faithfully simulate launching a process from another environment.

## 13. Common Misconceptions

| Misconception | Reality |
|---|---|
| Relative paths are always next to the JAR | They are interpreted relative to the process's working directory |
| `user.dir` is an appropriate data storage location | It reflects launch context and can vary across IDEs, services, and terminals |
| `toAbsolutePath()` makes paths independent of the working directory | It resolves paths against the current working directory; it does not choose a stable root for the app |
| `normalize()` resolves symbolic links | It only normalizes path syntax |
| `startsWith(root)` prevents all root escapes | It does not detect subdirectories that are symbolic links pointing outside |
| The same path is always the same store | A path can be deleted, replaced, or point to a different volume |
| `user.home` is always a persistent data directory | Service accounts, containers, and deployment environments may have different or ephemeral homes |
| Creating the root successfully means writes will always work | Permissions and file system state can change afterward |

## 14. Design Checklist

- [ ] Select the storage root from arguments or stable configuration with a documented precedence order.
- [ ] Require an absolute path or define a stable base for relative paths.
- [ ] Do not use the working directory as the default data root outside an intentional portable mode.
- [ ] Use `Path.resolve(...)` to build child paths.
- [ ] Create and verify the root during startup.
- [ ] Explicitly specify whether a symbolic link root is accepted or rejected.
- [ ] Validate record IDs and check that child paths lie within the root.
- [ ] Account for symbolic links inside the root and TOCTOU risks.
- [ ] Pass a `StoragePaths` object into storage components.
- [ ] Separate runtime data from the installation directory and JAR resources.
- [ ] Persist a `storeId` if the store must be identified across moves.
- [ ] Test the same root from multiple working directories and deployment accounts.

## 15. Self-Check

1. Why can the same relative path create two different data stores when an application is run from two working directories?
2. If you want a relative path to sit beside a configuration file, which directory should be used as the base?
3. What is the difference between `toAbsolutePath()`, `normalize()`, and `toRealPath()`?
4. Why is checking `candidate.startsWith(root)` insufficient to defend against symbolic links pointing outside?
5. When should the storage root be required to be an absolute path?
6. Why is `storeId` useful when moving a store while `Path` cannot replace it?
7. How should an application handle an unwritable root: fall back to another directory or fail with a configuration error? Explain from a data preservation standpoint.

A stable storage root ensures all read, write, backup, and restore operations target a well-defined data store. `Path` provides the means to represent and combine paths; startup configuration determines the root; boundary checks protect the application from unintended paths. When the root is independent of the working directory and explicitly passed into storage components, the application can run consistently from an IDE, terminal, service, or container without accidentally scattering data.
