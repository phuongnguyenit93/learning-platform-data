# Distinguishing Absolute Paths and Relative Paths

When a Java application reads or writes a file, the program must determine where that file is located. A path can describe a location starting from the root of the file system, or describe a location based on a reference directory. These two representations correspond to **absolute paths** and **relative paths**.

Choosing the right type of path directly affects the ability to deploy the application across multiple machines, how data directories are configured, data portability, and safety when handling externally supplied file names. In Java, paths should be represented using NIO.2's `Path`, and `Files` should be used to perform file system operations.

After this lesson, learners will be able to:

- Explain the difference between absolute paths and relative paths.
- Identify the reference directory when Java resolves a relative path.
- Create and combine paths using `Path.of`, `resolve`, and `toAbsolutePath`.
- Distinguish syntactic normalization from obtaining the real path using `normalize` and `toRealPath`.
- Choose a suitable way to store path configurations for applications running across multiple environments.
- Avoid common mistakes when resolving paths, especially writing to the wrong location and accessing outside the data directory.

## 1. What Are Paths Used For?

A file system organizes objects by names and directories. A path is a sequence of name components that the operating system or file system provider uses to locate an object. For example, an application might store a record at:

    application-data/
      records/
        customer-001.json

To access the file `customer-001.json`, the program needs to represent the path through the `application-data` and `records` directories, followed by the file name. The path can be written in relative or absolute form depending on the purpose.

A path only describes how to locate an object. It is not necessarily a stable identifier for data and does not prove that the object already exists. A `Path` object can be created for a file that has not yet been created; an error only occurs when performing a file system operation that requires that object.

In Java, `Path` belongs to the `java.nio.file` package. It represents a path according to the rules of a specific `FileSystem`. The utility class `Files` performs operations such as creating directories, reading attributes, reading or writing content, and listing directories.

## 2. Absolute Paths

An absolute path describes a location from the root of the file system namespace used by the provider. Once an absolute path is known, resolving it does not depend on the process's current working directory.

Examples:

| Operating system or environment | Example absolute path |
| --- | --- |
| Linux | `/var/lib/my-app/records/customer-001.json` |
| macOS | `/Users/appuser/Library/Application Support/MyApp/records/customer-001.json` |
| Windows | `D:\MyApp\data\records\customer-001.json` |
| Windows, UNC path | `\\fileserver\shared\my-app\records\customer-001.json` |

Absolute paths are typically appropriate when:

- Administrators or the deployment environment explicitly configure the data storage directory.
- The application runs as a service and needs to store data in a stable location outside the installation directory.
- Operational tools need to display the exact location of the file being processed.
- A task needs to work with a location determined from system configuration.

However, an absolute path can be tied to a specific machine or deployment layout. For example, `D:\MyApp\data` does not exist on a Linux machine; `/var/lib/my-app` might not be writable by the account running the application. Therefore, absolute paths should not be hard-coded in source code if the application needs to run across multiple environments.

### 2.1. File System-Dependent Path Roots

On Unix-like systems, an absolute path typically starts with `/`. On Windows, a path can start with a drive letter such as `C:\` or a UNC network path. Some Windows path forms have distinct meanings:

- `C:\data\records` is an absolute path with drive root `C:`.
- `C:data\records` is a relative path relative to the current directory of drive `C:`, not equivalent to `C:\data\records`.
- `\data\records` starts from the root of the current drive, but does not specify the drive letter.

These differences are why you should not manually inspect paths by looking at the first character or concatenating strings yourself. Let `Path` and the file system provider handle the appropriate syntax.

## 3. Relative Paths

A relative path describes a location based on a reference directory. The path itself does not specify a complete location on the file system. To locate the object, the program must combine it with a root path or a working directory.

Example:

    records/customer-001.json

If the reference directory is `/opt/my-app/data`, the relative path above resolves to:

    /opt/my-app/data/records/customer-001.json

If the reference directory is `/srv/my-app/storage`, the same relative string points to:

    /srv/my-app/storage/records/customer-001.json

Thus, a relative path can be reused across multiple environments. Simply by changing the configured root directory, the application can move the entire data area to another location without modifying individual child paths.

Relative paths are typically suitable when:

- The path is a child component of a data directory managed by the application.
- The data structure needs to be moved together between development, testing, and deployment machines.
- A data package or project directory needs to preserve its internal structure when moved to a new location.
- Source code needs to avoid depending on a fixed drive or directory.

The crucial point is to clearly define the reference directory. Otherwise, the same relative path can lead to different locations depending on how the program is launched.

## 4. Current Working Directory

When a Java program takes a relative path and converts it to an absolute one using `Path.toAbsolutePath()`, the default file system provider usually uses the process's current working directory as the starting point.

The current working directory is the directory that the process treats as its default working location. It is typically set by the launch environment, not inherently the directory containing the source code or the JAR file.

For example, suppose a program has:

    Path config = Path.of("config", "app.properties");
    System.out.println(config.toAbsolutePath());

If the process is launched with the working directory `/opt/my-app`, the result might be:

    /opt/my-app/config/app.properties

If the same program is launched with the working directory `/srv/service`, the result might be:

    /srv/service/config/app.properties

Situations that can cause the working directory to differ include:

- Running from a terminal currently positioned in a different directory.
- Running from an IDE with its own working directory configuration.
- Running via a system service, scheduled task, or deployment script.
- Running inside a container with a different `WORKDIR` or launch directory.
- Running via a process manager that sets its own working directory.

Therefore, a path like `data/records` does not have a fixed location unless a reference directory is established. When an application requires a persistent storage location, configure an explicit root directory rather than relying implicitly on the working directory.

## 5. Representing and Resolving Paths with Java Path

### 5.1. Creating a Path

Starting from Java 11, paths can be created using `Path.of`. For older Java versions, use `Paths.get`.

    import java.nio.file.Path;

    Path absolute = Path.of("/var/lib/my-app/data");
    Path relative = Path.of("data", "records", "customer-001.json");

    System.out.println(absolute.isAbsolute()); // true on default Unix file system
    System.out.println(relative.isAbsolute()); // false

Separate arguments to `Path.of` are joined according to the rules of the default file system provider. This approach is clearer and more portable than manually concatenating strings with `/` or `\`.

Do not rely on a path example from another operating system and assume it has the same meaning on the current machine. A string may be considered an absolute path on one system yet be relative or invalid on another.

### 5.2. Checking Whether a Path Is Absolute

The `Path.isAbsolute()` method indicates whether a path is considered absolute according to the current provider:

    Path configured = Path.of("data", "records");

    if (configured.isAbsolute()) {
        System.out.println("Configured path is absolute");
    } else {
        System.out.println("Configured path is relative");
    }

`isAbsolute()` only classifies the representation. It does not check whether the file exists, is readable, or is writable.

### 5.3. Converting a Relative Path to Absolute

`toAbsolutePath()` creates an absolute path based on the provider's default directory. For example:

    Path relative = Path.of("data", "records");
    Path absolute = relative.toAbsolutePath();

    System.out.println("Input: " + relative);
    System.out.println("Absolute: " + absolute);

This method does not create directories and does not require the target path to already exist. It only converts the representation to an absolute form based on the current working directory.

If the application has its own configured root directory, resolve against that root directory rather than calling `toAbsolutePath()` on every relative path. This ensures the application's behavior does not change when an operator launches the process from a different directory.

### 5.4. Combining Paths with resolve

`resolve` appends a child path onto a root path:

    Path storageRoot = Path.of("/var/lib/my-app");
    Path recordsDirectory = storageRoot.resolve("records");
    Path recordFile = recordsDirectory.resolve("customer-001.json");

    System.out.println(recordFile);

With the root directory `/var/lib/my-app`, the result is `/var/lib/my-app/records/customer-001.json`.

If the argument passed to `resolve` is an absolute path according to the provider, the result will be that absolute path itself. For example:

    Path root = Path.of("/var/lib/my-app");
    Path supplied = Path.of("/tmp/other.json");
    Path result = root.resolve(supplied);

    System.out.println(result); // /tmp/other.json on Unix systems

Therefore, never assume `resolve` automatically keeps all inputs inside the root directory. If child components come from configuration or external input, the application must validate path boundaries.

### 5.5. Computing Relative Paths with relativize

`relativize` creates a relative path from a base path to a target path when the two paths are compatible:

    Path root = Path.of("/var/lib/my-app");
    Path target = Path.of("/var/lib/my-app/records/customer-001.json");

    Path relative = root.relativize(target);
    System.out.println(relative); // records/customer-001.json

This method is useful when needing to store a relative location within a data area, such as in a manifest or backup descriptor file. Both paths must belong to the same provider and have compatible roots; otherwise, the calculation may fail.

Do not confuse `relativize` with verifying access permissions. The result is only a relative path representation based on name components.

## 6. Path Normalization and Real Paths

Paths can contain special components such as `.` and `..`. Java provides two common operations, `normalize()` and `toRealPath()`, which have different meanings.

### 6.1. normalize Only Processes Syntax

`normalize()` removes redundant components and collapses pairs of components that cancel out according to path rules:

    Path path = Path.of("data", "records", ".", "2026", "..", "12");
    Path normalized = path.normalize();

    System.out.println(normalized); // data/records/12

This is a lexical transformation on name components. It does not access the file system to check whether objects exist and does not automatically resolve symbolic links.

For example, if `data/records/2026` is a symbolic link pointing to another location, syntactically collapsing `2026/..` may not describe the same physical path as when the system traverses the link. Thus, `normalize()` is useful for cleaning up representations but is not sufficient for verifying security boundaries.

### 6.2. toRealPath Queries the File System

`toRealPath()` retrieves the real path of an existing object. By default, the operation typically resolves symbolic links and verifies the object through the file system:

    Path requested = Path.of("data", "records", "customer-001.json");
    Path real = requested.toRealPath();

This method can throw `IOException` if the object does not exist or cannot be accessed. You can pass `LinkOption.NOFOLLOW_LINKS` when you need to avoid following symbolic links according to the provider's rules, though you must understand the exact behavior of the file system in use.

`toRealPath()` is useful when checking the actual location of an existing file. It cannot replace validating a new path that has not yet been created, nor does it eliminate all risks when another process can modify directories or links after the check.

### 6.3. Comparing the Three Operations

| Operation | Purpose | Accesses file system? | Requires target to exist? |
| --- | --- | --- | --- |
| `toAbsolutePath()` | Converts a relative path to absolute based on the working directory | May need provider's default directory info | No |
| `normalize()` | Collapses syntactic components such as `.` and `..` | No | No |
| `toRealPath()` | Obtains the real path and handles links per options | Yes | Usually yes |

Choosing the right operation helps avoid confusing an "absolute-looking path", a "syntactically collapsed path", and a "file-system-verified path".

## 7. A Path Is Not a Record Identifier

In a storage system, **location** must be distinguished from **data identity**.

- A path indicates where the application finds an object at the current time.
- A record ID indicates which record it is in the business model.

For example, a customer record with ID `customer-001` might currently be stored at:

    /var/lib/my-app/records/customer-001.json

When moving the application to another machine, the same record might reside at:

    E:\ServiceData\MyApp\records\customer-001.json

The ID `customer-001` can remain unchanged even when the path changes. If an absolute path is used as a record identifier, moving a directory can break references stored in configuration, logs, or related data.

A common design is:

1. Configure a storage root directory.
2. Determine the record ID according to business rules.
3. Construct child paths from the root directory and the validated ID.
4. Store the ID in business relationships; store paths only when genuinely needing to persist physical locations or relative locations within a data package.

Example:

    Path storageRoot = configuredStoragePath.toAbsolutePath().normalize();
    String recordId = "customer-001";
    Path recordFile = storageRoot
        .resolve("records")
        .resolve(recordId + ".json");

This snippet assumes `recordId` has been validated against the application's identifier rules. Never append free-form user input directly to a path.

## 8. Choosing Paths for Persistent Data Storage Applications

An application that writes data to files usually needs a storage location that persists across restarts. A good organization configures the root directory once and then constructs child paths from that root.

### 8.1. Configuring the Root Directory

The root directory can be supplied via a configuration file, command-line arguments, environment variables, or deployment environment settings. Example:

    APP_DATA_DIR=/var/lib/my-app

In Java:

    String configured = System.getenv("APP_DATA_DIR");
    if (configured == null || configured.isBlank()) {
        throw new IllegalStateException("Missing APP_DATA_DIR configuration");
    }

    Path configuredPath = Path.of(configured);
    if (!configuredPath.isAbsolute()) {
        throw new IllegalStateException(
            "APP_DATA_DIR must be an absolute path"
        );
    }
    Path storageRoot = configuredPath.normalize();

Do not silently fall back to the working directory for storing critical data when configuration is missing. If the root directory cannot be determined, the application should raise a clear configuration error to avoid accidentally writing to another directory. If the system intentionally allows relative configuration, deployment documentation must state the reference directory explicitly; never let the meaning of a configuration depend implicitly on where the process is launched.

### 8.2. Creating Subdirectories from the Root

After determining the root directory, create subdirectories using `resolve`:

    Path recordsDirectory = storageRoot.resolve("records");
    Path temporaryDirectory = storageRoot.resolve("temporary");
    Path backupsDirectory = storageRoot.resolve("backups");

    Files.createDirectories(recordsDirectory);
    Files.createDirectories(temporaryDirectory);
    Files.createDirectories(backupsDirectory);

`Files.createDirectories` creates any missing parent directories as well. If the directory already exists and is a valid directory, the operation can proceed without recreating it.

### 8.3. When Should Relative Paths Be Stored?

Relative paths are suitable for describing locations inside a known root. For example, a backup manifest can store `records/customer-001.json` instead of hard-coding the absolute path of the machine that created the backup. When restoring on another machine, the application combines this relative path with the destination root directory.

An important condition is that the application must determine and verify the root directory before using relative paths. Never take a relative path from untrusted data and join it onto an arbitrary directory without validation.

### 8.4. When Are Absolute Paths Needed?

Absolute paths are useful at operational boundaries—for example, after reading configuration, the application converts the root directory to an absolute form for logging, permission checks, or passing to a component that requires a concrete location. This does not mean every child path must be permanently stored in absolute form.

A practical convention is:

- Environment configuration specifies a root directory.
- The application converts the root to absolute and normalizes it on startup.
- Business logic operates on record IDs.
- The storage layer constructs child `Path` instances from the configured root.
- Manifest files or backup packages use relative paths scoped to the package root.

## 9. Safety When Resolving Paths

If a file name or path component comes from a user, an imported file, or external data, the application must prevent the input from escaping the permitted storage area. This vulnerability is commonly called path traversal.

### 9.1. Boundary Checking with startsWith

A basic lexical check:

    Path root = configuredStoragePath
        .toAbsolutePath()
        .normalize();

    Path candidate = root
        .resolve(untrustedRelativePath)
        .normalize();

    if (!candidate.startsWith(root)) {
        throw new SecurityException("Path lies outside the data directory");
    }

`startsWith(Path)` compares by path components. This is more accurate than `String.startsWith`, which can mistake `/data/app-backup` for a subdirectory of `/data/app`.

For example, with root `/data/app`, `/data/app/records/a.json` lies under the root; `/data/application-secret/a.json` does not.

### 9.2. Do Not Ignore Symbolic Links

Checking `normalize()` and `startsWith()` only inspects the representation. A subdirectory inside the root can be a symbolic link pointing outside. In that case, the string representation may appear to be under the root, while the actual target resides elsewhere.

For existing paths, you can obtain the real path via `toRealPath()` and check that it remains within the permitted area. For new files, check the real parent directory and control permissions for modifying the directory tree.

If an untrusted process can replace a directory or symbolic link between the check and opening the file, a time-of-check to time-of-use (TOCTOU) race risk still exists. In sensitive scenarios, design file system permissions and platform-appropriate directory-relative open operations; a single string check is not enough to form a security boundary.

### 9.3. Validate Names Instead of Accepting Arbitrary Paths

For business records, a safe approach is usually to accept IDs following a restricted format, such as ASCII letters, digits, and hyphens, and then construct the file name from that ID. Do not use an arbitrary user-submitted path directly for read, write, or delete operations.

    if (!recordId.matches("[A-Za-z0-9-]{1,64}")) {
        throw new IllegalArgumentException("Invalid record ID");
    }

    Path record = recordsDirectory.resolve(recordId + ".json");

This is a simple example ID rule; the actual format must follow business requirements. Validating the ID helps avoid path components like `..`, directory separators, or unintended names.

## 10. Common Errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| File created in the wrong directory | Using a relative path without knowing the working directory | Log the working directory or use an explicitly configured root directory |
| Works on dev machine but fails on deployment | Hard-coded absolute path or assumed drive/directory exists | Move data location into per-environment configuration |
| `NoSuchFileException` | Parent directory does not exist yet or path is wrong | Create parent directories with `Files.createDirectories` and check configuration |
| `AccessDeniedException` | Application account lacks appropriate permissions | Check permissions on the root directory and parent directories |
| Relative path changes location after changing launch method | Working directory changed | Do not depend on working directory for persistent data |
| Path escapes the root directory | Input contains `..`, an absolute path, or a symbolic link | Resolve, normalize, verify boundaries, and control permissions |
| Two different-looking paths point to the same object | Different notation, symbolic link, or hard link | Use `Files.isSameFile` when comparing existing objects |

When handling errors, do not simply catch `IOException` and ignore it. The application must distinguish configuration errors, permission errors, storage space errors, and transient errors to decide whether to abort, retry, or notify operators.

## 11. Complete Example: Configuring the Root and Building Record Paths

The following example reads an absolute root directory from an environment variable, verifies the path type, normalizes it, and creates the records directory. The ID is validated before being used to form the file name.

    import java.io.IOException;
    import java.nio.file.Files;
    import java.nio.file.Path;

    public class RecordPaths {
        private final Path storageRoot;
        private final Path recordsDirectory;

        public RecordPaths(String configuredRoot) throws IOException {
            if (configuredRoot == null || configuredRoot.isBlank()) {
                throw new IllegalArgumentException(
                    "Data directory is not configured"
                );
            }

            Path configuredPath = Path.of(configuredRoot);
            if (!configuredPath.isAbsolute()) {
                throw new IllegalArgumentException(
                    "Data directory must be an absolute path"
                );
            }
            this.storageRoot = configuredPath.normalize();

            this.recordsDirectory = storageRoot.resolve("records");
            Files.createDirectories(recordsDirectory);
        }

        public Path pathFor(String recordId) {
            if (recordId == null
                    || !recordId.matches("[A-Za-z0-9-]{1,64}")) {
                throw new IllegalArgumentException("Invalid record ID");
            }

            return recordsDirectory.resolve(recordId + ".json");
        }

        public Path getStorageRoot() {
            return storageRoot;
        }

        public static void main(String[] args) throws IOException {
            String configuredRoot = System.getenv("APP_DATA_DIR");
            RecordPaths paths = new RecordPaths(configuredRoot);

            Path record = paths.pathFor("customer-001");
            System.out.println("Data directory: " + paths.getStorageRoot());
            System.out.println("Record file: " + record);
        }
    }

In this example, `storageRoot` is determined once from configuration. Child paths are built from that root, so they do not depend on the directory from which the operator launches the process. The `pathFor` method accepts a record ID and builds the corresponding path; it does not accept an arbitrary path from the caller.

This example only addresses configuring and resolving locations. When writing important records, the storage layer still needs to choose a creation or update policy, write to a temporary file, sync data, perform an atomic move if supported, verify integrity, and recover in case of failure.

## 12. Selection and Verification Principles

- Use an absolute path when a complete, explicitly configured location is required or when logging actual locations.
- Use relative paths to represent child locations within a known root directory, especially for data that must move together.
- Do not assume the working directory is the directory containing source code or the JAR file.
- Do not hard-code machine-specific absolute paths in business logic.
- Use `Path.of` or `Paths.get` to create paths; use `resolve` to combine components.
- Use `toAbsolutePath()` to convert to absolute form using the default working directory; use `normalize()` to collapse syntax.
- Use `toRealPath()` when you need to verify the real location of an existing object.
- Remember that `resolve` with an absolute path can replace the root path.
- Distinguish file location from record ID. The ID should remain stable even if the storage directory is moved.
- Validate IDs and check directory boundaries when handling external input.
- Treat symbolic links and concurrent directory-tree changes as part of the security model.
- For persistent data, configure an explicit root directory and pair path resolution with write, sync, backup, and recovery workflows.

Understanding absolute and relative paths helps Java applications behave consistently across deployment environments. When combining `Path` with an explicitly configured root directory and stable record identifiers, a storage system becomes more portable, easier to operate, and less prone to writing to unintended locations.
