# Managing the Storage Root via Application Configuration

An application that persists data to files must know the exact locations for its data, journals, indexes, snapshots, locks, and temporary files. If individual layers construct paths on their own or rely on the process working directory, the same application might read data from one location yet write to another when running under a service manager, container, or IDE.

The storage root directory should be determined from application configuration at startup, normalized into an absolute `Path`, verified for access permissions and directory structure, and then injected into all components that need it. All child paths are constructed using `Path.resolve()` from the validated root. When the root configuration changes, the application needs a controlled migration procedure rather than silently switching to a new directory.

In the **DATA_PERSISTENCE_FILE_PERSISTENCE** module, the root directory serves as the anchor for `Path`, `Files`, record files, append-only logs, indexes, atomic replacement, backup, recovery, and cleanup. This lesson explains how to configure, resolve, verify, use, and change the root directory in a Java application.

## 1. Why Is a Unified Root Directory Necessary?

Suppose a store has the following layout:

~~~text
storage-root/
  data/
  wal/
  index/
  snapshots/
  tmp/
  quarantine/
  locks/
  backup-staging/
  manifest/
~~~

If each component resolves its directory independently, bugs easily arise:

- The writer writes to `./data`, whereas recovery reads from `./storage/data`.
- It works in an IDE because the working directory matches the project root, while the service manager launches from a different directory.
- Backups copy files from a different root than the one the writer uses.
- Two instances accidentally open stores with the same name at different paths.
- Cleanup deletes files from the shared system temporary directory by mistake.

A single root ensures all components share the same namespace and lets startup validate configuration before accepting requests.

## 2. Distinguishing Directory Types

Do not lump every file type into a single default path:

| Directory | Role | Lifecycle |
|---|---|---|
| Application install directory | JARs, executables, libraries | Tied to deployment version |
| Configuration directory | YAML/properties, environment configs | Tied to operational configuration |
| Working directory | Directory from which the process is launched | Can vary |
| Storage root | Durable service data | Long-lived |
| OS temporary directory | Shared or short-lived scratch files | May be purged by the OS |
| Backup destination | Copies in a separate failure domain | Governed by retention policy |

Never default the storage root to the JAR directory, current working directory, or `java.io.tmpdir`. Those locations can change, be wiped during deployment, or lack appropriate capacity and permissions.

## 3. Configuration as the Single Source of Truth

The application should define a single explicit configuration key, for example:

~~~properties
app.storage.root=/var/lib/orders-store
~~~

Or an environment variable:

~~~text
APP_STORAGE_ROOT=/var/lib/orders-store
~~~

The key name must be stable and documented. Modules must not invent separate variables such as `DATA_DIR`, `STORE_HOME`, or `FILES_PATH` for the same store.

Do not let individual repositories, index components, or backup jobs read environment variables themselves. Only the startup configuration layer reads configuration sources; it then creates an immutable `StorageLayout` object to pass to other components.

## 4. Defining Configuration Precedence

An application may read values from multiple sources. Choose and document the precedence order explicitly. For example:

1. Java system property `app.storage.root`.
2. Environment variable `APP_STORAGE_ROOT`.
3. Loaded configuration file.
4. Default value strictly for development environments.

Example:

~~~java
import java.util.Map;
import java.util.Properties;

static String selectStorageRoot(
        Properties systemProperties,
        Map<String, String> environment,
        Properties applicationConfig) {

    String value = systemProperties.getProperty("app.storage.root");
    if (value != null && !value.isBlank()) {
        return value;
    }

    value = environment.get("APP_STORAGE_ROOT");
    if (value != null && !value.isBlank()) {
        return value;
    }

    value = applicationConfig.getProperty("app.storage.root");
    if (value != null && !value.isBlank()) {
        return value;
    }

    throw new IllegalStateException(
            "Missing required configuration app.storage.root");
}
~~~

This example does not fall back to the current working directory. In production, a missing root should cause startup to fail explicitly. A development default can be supplied by a dedicated profile, but must never be enabled accidentally in production.

## 5. Do Not Rely on the Working Directory

A relative path like `./data` is resolved against the process working directory. That directory can differ across:

- Running from an IDE.
- Running via `java -jar`.
- Windows Services or Linux `systemd`.
- Docker/Kubernetes.
- Test runners.
- Administrative scripts.

Do not call `Path.of("data")` and assume it always points to the same place. If relative configuration is needed, define an explicit base directory—such as the directory containing the loaded configuration file.

`System.getProperty("user.dir")` reflects the process working directory at runtime; it is not a durable storage contract.

## 6. Resolving Absolute and Relative Paths

The rule should be:

- Absolute paths are used directly as the configured root.
- Relative paths are resolved against an explicitly specified base directory.
- After resolution, convert to an absolute path and normalize.
- Store the normalized result in runtime configuration.

~~~java
import java.nio.file.InvalidPathException;
import java.nio.file.Path;

static Path resolveStorageRoot(String configuredValue, Path configDirectory) {
    if (configuredValue == null || configuredValue.isBlank()) {
        throw new IllegalArgumentException("Storage root must not be blank");
    }
    if (configDirectory == null) {
        throw new IllegalArgumentException("Missing config directory");
    }

    try {
        Path configured = Path.of(configuredValue);
        Path base = configDirectory.toAbsolutePath().normalize();
        Path resolved = configured.isAbsolute()
                ? configured
                : base.resolve(configured);
        return resolved.toAbsolutePath().normalize();
    } catch (InvalidPathException exception) {
        throw new IllegalArgumentException(
                "Storage root is not a valid path",
                exception);
    }
}
~~~

`normalize()` resolves `.` and `..` segments syntactically. It does not touch the filesystem, does not verify that the directory exists, and does not resolve symbolic links. Those checks must be performed separately after creating or verifying the root.

## 7. Relative Configuration Example

Suppose the configuration file is loaded from:

~~~text
/etc/orders-service/application.properties
~~~

And contains:

~~~properties
app.storage.root=../var/orders
~~~

If the base directory is `/etc/orders-service`, the root is resolved from that base and then normalized. It is not resolved from whatever directory the shell happened to be in when launching the process.

In production, absolute paths are usually easier to operate and audit. Relative paths are appropriate when an application bundles a data directory next to its configuration and deployment rules guarantee that layout.

## 8. Path Differences Between Windows and Unix

Java `Path` uses the operating system's default filesystem provider. Forms such as:

~~~text
Linux:   /var/lib/orders-store
Windows: D:\ProgramData\Orders\store
UNC:     \\fileserver\share\orders
~~~

must be interpreted in their respective runtime environments. Do not replace `\` with `/` manually or concatenate strings with hardcoded separators. Use `Path.of`, `resolve`, `getParent`, and `getFileName`.

Windows paths have drive letters, UNC paths, and distinct case-sensitivity rules. Path tests should run on the target filesystem, especially when deploying across multiple operating systems.

## 9. Normalization Is Not Validation

Example:

~~~java
Path root = configured.toAbsolutePath().normalize();
Path child = root.resolve("../outside").normalize();
~~~

`normalize()` makes it clear lexically that `child` has escaped `root`. However, it does not protect against symbolic links inside a subdirectory. A path that appears to sit under `root` can still lead outside if one of its components is a symlink pointing elsewhere.

Therefore, combine:

- Lexical path checks using `normalize()` and `startsWith(Path)`.
- Permission protection on the root and subdirectories.
- An explicit symbolic link policy.
- Real-path verification when necessary.
- Preventing untrusted processes from altering the namespace during operations.

Never compare paths using `String.startsWith`, because `/data/store-old` also starts with the string `/data/store` even though it is not a subdirectory of it. Use `Path.startsWith` to compare path components.

## 10. Initializing the Root at Startup

Startup should proceed in order:

1. Load configuration.
2. Resolve the root to an absolute normalized path.
3. Create the directory if policy allows.
4. Obtain the real path once the directory exists.
5. Verify that it is a directory.
6. Check symbolic links according to policy.
7. Create required subdirectories.
8. Verify access permissions with an actual operation.
9. Construct an immutable `StorageLayout`.
10. Only then begin accepting requests.

If any required check fails, fail fast. Never silently switch to another directory, as doing so can cause the application to create an empty store and lead operators to believe existing data was lost.

## 11. Creating and Verifying the Root

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

static Path createAndResolveRoot(Path configuredRoot) throws IOException {
    Path requested = configuredRoot.toAbsolutePath().normalize();
    Files.createDirectories(requested);

    Path realRoot = requested.toRealPath();
    if (!Files.isDirectory(realRoot, LinkOption.NOFOLLOW_LINKS)) {
        throw new IOException("Storage root is not a directory");
    }
    return realRoot;
}
~~~

`Files.createDirectories` creates any missing parent directories and does not fail merely because the directory already exists. If a path component is a regular file or cannot be created due to permissions, the operation fails.

`toRealPath()` verifies that the path exists and returns its canonical path, typically resolving symbolic links. If policy allows symlinks, store the real path so all components use the same canonical name. If policy forbids symlinks, inspect each component according to deployment rules before accepting the root; checking only the leaf with `Files.isSymbolicLink` will not detect symlinks in ancestors.

## 12. Symbolic Link Policy

There are two common choices:

**Allow administrator-managed symlinks:** accept the root resolved via `toRealPath()`, record the real path in startup diagnostics, and ensure the target has proper ownership and permissions.

**Forbid symlinks in storage paths:** require the root and its ancestors to be provisioned per policy; inspect components with `NOFOLLOW_LINKS` and restrict parent directory permissions against concurrent replacement.

No single pre-check protects against an attacker who has permission to swap directory entries after the check. If the threat model allows concurrent namespace modification, use protected directories and APIs such as `SecureDirectoryStream` where the provider supports them.

## 13. Restricting the Root to an Allowed Region

An application can require the root to reside under an administrator-approved base directory:

~~~java
import java.io.IOException;
import java.nio.file.Path;

static Path requireUnderBase(Path root, Path allowedBase)
        throws IOException {
    Path realRoot = root.toRealPath();
    Path realBase = allowedBase.toRealPath();

    if (realRoot.equals(realBase) || !realRoot.startsWith(realBase)) {
        throw new IOException("Storage root is outside the allowed base");
    }
    return realRoot;
}
~~~

Comparison uses `Path.startsWith` on path components after canonicalizing both paths. Equality is excluded when policy requires the root to be a subdirectory rather than the base itself.

This check is only one policy layer. Filesystem permissions and preventing symlink/ancestor replacement during use must still be enforced.

## 14. Do Not Choose a Filesystem Root as the Storage Root

Prevent misconfiguring `/`, `C:\`, or a volume root. An application should generally not have write permission across an entire filesystem. Require the root to live beneath a service-managed directory, such as `/var/lib/<service>` or `D:\ProgramData\<service>`.

Do not hardcode specific paths into shared libraries. The installer or deployment configuration chooses the location based on OS, service account, volume, and backup policies.

## 15. Creating the Directory Layout in One Component

Once the root is verified, create the layout:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

record StorageLayout(
        Path root,
        Path data,
        Path wal,
        Path index,
        Path snapshots,
        Path temp,
        Path locks,
        Path quarantine) {}

static StorageLayout initializeLayout(Path realRoot) throws IOException {
    Path data = createChildDirectory(realRoot, "data");
    Path wal = createChildDirectory(realRoot, "wal");
    Path index = createChildDirectory(realRoot, "index");
    Path snapshots = createChildDirectory(realRoot, "snapshots");
    Path temp = createChildDirectory(realRoot, "tmp");
    Path locks = createChildDirectory(realRoot, "locks");
    Path quarantine = createChildDirectory(realRoot, "quarantine");

    return new StorageLayout(
            realRoot, data, wal, index, snapshots, temp, locks, quarantine);
}

static Path createChildDirectory(Path realRoot, String name)
        throws IOException {
    Path candidate = realRoot.resolve(name);
    Files.createDirectories(candidate);

    if (Files.isSymbolicLink(candidate)) {
        throw new IOException("Child directory must not be a symbolic link");
    }
    Path realChild = candidate.toRealPath();
    if (!realChild.getParent().equals(realRoot)
            || !Files.isDirectory(realChild, java.nio.file.LinkOption.NOFOLLOW_LINKS)) {
        throw new IOException("Child directory is outside storage root or invalid");
    }
    return realChild;
}
~~~

This example uses `record`, requiring Java 16 or later. For older Java versions, use an immutable class. `createChildDirectory` rejects child directories that are symbolic links and requires the real child to reside directly beneath `realRoot`. The root and its ancestors must still be protected against concurrent modification to prevent TOCTOU races after the check.

## 16. Verifying Write Permissions with a Real Operation

`Files.isWritable(root)` is only a best-effort check. Its result may not accurately reflect ACLs, mount options, quotas, or actual write permissions.

A stronger startup check creates a probe file inside the root, writes a few bytes, forces if policy requires, and deletes it:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void verifyWritableRoot(Path root) throws IOException {
    Path probe = Files.createTempFile(root, ".storage-probe-", ".tmp");
    try {
        try (FileChannel channel = FileChannel.open(
                probe, StandardOpenOption.WRITE)) {
            ByteBuffer bytes = ByteBuffer.wrap(new byte[] { 0x53, 0x54 });
            while (bytes.hasRemaining()) {
                int written = channel.write(bytes);
                if (written <= 0) {
                    throw new IOException("Probe write made no progress");
                }
            }
            channel.force(true);
        }
        Files.delete(probe);
    } catch (IOException | RuntimeException | Error failure) {
        try {
            Files.deleteIfExists(probe);
        } catch (IOException | RuntimeException cleanupFailure) {
            failure.addSuppressed(cleanupFailure);
        }
        throw failure;
    }
}
~~~

A probe only checks specific capabilities at startup time; it does not guarantee that every future operation will succeed or that the filesystem will always have free space. If forcing is not a startup requirement, split the write probe and durability probe into two check levels. Cleanup failures are attached as suppressed exceptions so they do not mask the primary error.

## 17. Distinguishing Startup Validation from Health Checks

Startup validation verifies mandatory preconditions before the application serves traffic:

- Root exists or can be created.
- Root is a directory.
- Service identity holds required permissions.
- Required layout is initialized.
- Format/manifest compatibility is verified.
- Locking or recovery protocols can start.

Periodic health checks monitor ongoing status after the application is running:

- Is the root still accessible?
- Free space and quotas.
- Read/write/force error rates.
- Journal/recovery state.
- Backup lag.

Do not run heavy write probes on every health request. Use startup probes, bounded periodic checks, or dedicated canary operations.

## 18. Injecting StorageLayout Instead of Reading Configuration Everywhere

Repositories and services receive `StorageLayout` via constructor injection:

~~~java
final class RecordRepository {
    private final Path dataDirectory;

    RecordRepository(StorageLayout layout) {
        this.dataDirectory = layout.data();
    }

    Path pathFor(java.util.UUID recordId) {
        return dataDirectory.resolve(recordId + ".rec");
    }
}
~~~

The repository does not need to know environment variable names, configuration file locations, or relative path resolution rules. It simply receives a verified layout.

Dependency injection lets tests swap the root for an isolated temporary directory per test, avoiding dependence on the test runner's working directory.

## 19. Constructing Child Paths Safely

Do not concatenate strings:

~~~java
String file = root.toString() + "/" + userProvidedName;
~~~

Use `resolve()` and validate the path:

~~~java
import java.io.IOException;
import java.nio.file.Path;

static Path resolveChild(Path trustedRoot, String fileName)
        throws IOException {
    if (fileName == null || fileName.isBlank()) {
        throw new IOException("File name is empty");
    }

    final Path name;
    try {
        name = Path.of(fileName);
    } catch (java.nio.file.InvalidPathException exception) {
        throw new IOException("File name is not a valid path", exception);
    }
    if (name.isAbsolute() || name.getNameCount() != 1
            || name.toString().equals(".")
            || name.toString().equals("..")) {
        throw new IOException("Invalid file name");
    }

    Path root = trustedRoot.toAbsolutePath().normalize();
    Path child = root.resolve(name).normalize();
    if (child.equals(root) || !child.startsWith(root)) {
        throw new IOException("Path escapes storage root");
    }
    return child;
}
~~~

This example accepts only a single path component. When names originate from users, it is safer to map business IDs to application-generated UUIDs or opaque keys instead of using raw input as file names.

Lexical path checks do not defeat symlinks inside child directories. The root and subdirectories must be protected from untrusted principals able to modify directory entries.

## 20. Never Let Requests Change the Storage Root

The storage root is an operational configuration, not an API request parameter. Never accept an absolute path from a client and write files there.

When multiple tenants or buckets are needed:

- An administrator configures the overarching root.
- Tenant IDs are validated and mapped to a safe path component.
- All child paths are resolved beneath the verified tenant directory.
- Quotas and permissions are enforced per tenant.
- Tenants are never allowed to specify arbitrary filesystem paths.

This reduces path traversal, data leakage, and the risk of one request overwriting another service's data.

## 21. Storing the Resolved Root in Runtime Configuration

Runtime configuration objects should be immutable:

~~~java
import java.nio.file.Path;

record StorageConfig(Path root, boolean createIfMissing) {
    StorageConfig {
        if (root == null || !root.isAbsolute() || !root.equals(root.normalize())) {
            throw new IllegalArgumentException(
                    "root must be an absolute normalized path");
        }
    }
}
~~~

Avoid holding raw strings, relative paths, and resolved paths side by side across multiple components. If the raw value is needed for startup diagnostics, keep it isolated in the configuration layer with appropriate access controls; storage code should use only the normalized `Path`.

## 22. Do Not Automatically Fall Back When the Root Is Inaccessible

Dangerous example:

~~~java
try {
    Files.createDirectories(configuredRoot);
} catch (IOException failure) {
    configuredRoot = Path.of(System.getProperty("java.io.tmpdir"), "store");
}
~~~

The application can start with an empty store while the existing data still sits at the original root. Subsequent requests write to the new location and produce two diverging datasets.

If the root cannot be used, fail startup or transition the service to unavailable. Choosing an alternative root must be an explicit configuration decision by an operator.

## 23. Verifying the Same Filesystem for Atomic Moves

Atomic replacement typically requires the temporary file and the destination to reside on the same filesystem/provider. If the staging directory is in OS temp while the target is in the storage root, the move may not be atomic or may fail.

Place temporary files used for publishing inside a subdirectory of the storage root, such as `root/tmp`, and verify `FileStore` when needed:

~~~java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;

static void requireSameFileStore(Path source, Path targetParent)
        throws IOException {
    FileStore sourceStore = Files.getFileStore(source);
    FileStore targetStore = Files.getFileStore(targetParent);
    if (!sourceStore.equals(targetStore)) {
        throw new IOException("Temp and target are not on the same FileStore");
    }
}
~~~

Comparing `FileStore` is a useful check, though actual atomic move semantics are still determined by the provider. Catch `AtomicMoveNotSupportedException` and never claim atomicity if the provider does not support it.

## 24. Root Directory and Multi-Process Coordination

When multiple processes share a single root:

- All processes must use the same layout and format version.
- A `FileLock` or equivalent coordination protocol is required.
- The lock file must sit at a stable location beneath the root.
- Every writer, recovery job, and cleanup job must follow the same protocol.
- Do not let individual processes choose slightly different roots.

If each instance needs its own store, configure a separate root per instance ID. Do not share a data directory simply because processes share the same service name.

On network filesystems, verify locking, atomic move, visibility, and force semantics on the real infrastructure. Never assume `FileLock` carries the same guarantees on every mount.

## 25. Changing the Storage Root Is a Migration

Do not change the root of a running application by updating a system property or reloading config and letting components open files at a new location. Risks include:

- Some components keep old channels open while others open the new root.
- Writers write to two separate stores.
- Locks live in the old root while cleanup runs in the new root.
- Backups pin generations in the old location.
- Recovery cannot determine which store is authoritative.

A controlled migration typically includes:

1. Validate the destination root and available capacity.
2. Stop accepting new writes or enter maintenance mode.
3. Acquire a store-wide lock.
4. Flush/force and finalize the manifest/generation.
5. Copy or snapshot the entire store following the backup protocol.
6. Verify checksums, indexes, journals, and manifests at the new root.
7. Write a migration marker/identity to prevent opening the wrong store.
8. Update deployment configuration.
9. Restart or cut over all components to the new layout at a single cutover point.
10. Keep the old root read-only during the defined rollback window.
11. Retire the old root only after confirming the restore/rollback window has closed.

If migration fails, do not delete the source root. Maintain a runbook specifying which root is authoritative.

## 26. Identifying the Store to Avoid Opening the Wrong Data

The root can contain an identity/manifest file holding:

- Store UUID.
- Format version.
- Application/service identifier.
- Creation generation.
- Schema version.
- Last committed sequence.

At startup, compare this identity with application configuration and requirements. If the root contains a different store or an incompatible format, halt rather than initializing a new store on top of it.

Do not rely solely on directory names to identify a store; directory names can be renamed or pointed to through symlinks.

## 27. Root Permissions and Ownership

The storage root should generally be accessible only to the service identity and required administrators. Exact permissions depend on the OS:

- POSIX: directory mode and owner/group.
- Windows: ACLs and inheritance.
- Containers: UID/GID, mount permissions, and read-only mounts.

Do not assume `Files.createDirectories` applies the desired security permissions. When policy requires specific modes or ACLs, provision them via deployment tooling or supported attribute views and verify on the real filesystem.

Parent directories matter too: a user with write permission on a directory can create, delete, or replace entries. Protect the namespace alongside file contents.

## 28. Configuration in Containers

In containers, the storage root is typically a mount point:

~~~text
/app                 application image, usually read-only
/etc/app             configuration mount
/var/lib/app-store   persistent volume mount
/tmp                 ephemeral scratch
~~~

Do not store durable data in the container's writable layer if the platform wipes that layer upon recreation. Verify that the volume mount is ready before starting the store. If the volume is unmounted, the application must not accidentally create a directory of the same name inside the container image filesystem.

Kubernetes or an orchestrator must declare the persistent volume, security context, UID/GID, and lifecycle appropriately. Java can only inspect the filesystem visible to the process; deployment must ensure proper mounting.

## 29. Configuration in Windows Services and Linux Service Managers

Service managers often choose their own working directories. Therefore:

- Use absolute paths in production whenever possible.
- Place the root in the service's configuration or environment.
- Grant permissions to the service account.
- Do not rely on an interactive user's profile directory.
- Do not assume network drives are connected before the service starts.
- Check mount/volume readiness and apply a bounded retry policy.

If the root is on a network share, verify the service identity's credentials; the fact that a logged-in interactive user can access the share does not prove the Windows Service can access it.

## 30. Observing Root Configuration

Startup diagnostics should log:

- Selected config source (system property, environment, or file).
- Resolved root, if policy permits logging internal paths.
- Root real path.
- Filesystem/provider and `FileStore`.
- Store ID and format version.
- Access permissions / probe outcome.
- Initialized subdirectories.

Do not expose internal absolute paths, tenant directories, or mount details on public endpoints. For centralized logs, consider redacting sensitive path components.

## 31. Testing Root Configuration

Tests should cover:

1. Absolute root paths are preserved after normalization.
2. Relative paths resolve against the config directory, not the working directory.
3. Missing production configuration fails startup.
4. `InvalidPathException` is translated into a clear configuration error.
5. Non-existent roots are created when policy allows.
6. A regular file configured as a root is rejected.
7. Read-only roots or permission denied cause startup to fail.
8. Symlink roots are handled according to the chosen policy.
9. Roots outside the allowed base are rejected when policy requires.
10. Paths containing spaces and Unicode work properly.
11. Windows drive/UNC paths are tested on Windows.
12. Child paths containing `..` or absolute paths are rejected.
13. Symlinks inside child directories cannot escape the root under the threat model.
14. Two test instances use two independent temporary roots.
15. Restart reopens the existing Store UUID and generation.
16. Changing the root does not silently open an empty store.
17. Multiple processes sharing a root follow the lock protocol.
18. Missing container volume mounts are detected.
19. Probe files are cleaned up even when writes fail.
20. Migrations preserve data and provide a rollback path.

Permission and `FileLock` tests should run under distinct identities and processes on the target filesystem; unit tests in a temporary directory do not verify all production semantics.

## 32. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `./data` as production default | Root changes with working directory | Configure root explicitly |
| Each component reads env vars independently | Components may resolve different roots | Resolve once and inject layout |
| Concatenating paths as strings | Wrong separators and path traversal | Use `Path.resolve` |
| Calling only `normalize()` | Misses symlinks | Real path, permissions, and namespace protection |
| Comparing paths with `String.startsWith` | Mistakes sibling directory for child | `Path.startsWith` |
| Falling back to temp when root fails | Creates a second store and diverges data | Fail fast |
| Changing root while app is writing | Components split across two stores | Migration protocol |
| Checking only `Files.isWritable` | Misses ACL/quota/provider issues | Controlled probe operation |
| Placing publish temp on another filesystem | Atomic move fails or is non-atomic | Stage beneath same root/`FileStore` |
| Using container writable layer | Data lost on recreate | Persistent volume |
| Not verifying Store UUID | Opens wrong store or format | Identity manifest |

## 33. Implementation Checklist

- [ ] A single configuration key defines the storage root.
- [ ] Precedence across system property / environment / config file is documented.
- [ ] Production does not fall back to working directory or OS temp.
- [ ] Relative paths have an explicit base directory.
- [ ] Root is resolved into an absolute normalized path.
- [ ] Startup creates and verifies directories per policy.
- [ ] Symbolic links and allowed bases have explicit rules.
- [ ] Root and ancestor permissions match the service identity.
- [ ] Read/write/force probes match the durability policy.
- [ ] An immutable `StorageLayout` is injected into components.
- [ ] Child paths use `resolve()` and are verified to stay under root.
- [ ] Arbitrary filesystem paths are never accepted from requests.
- [ ] Temporary files for atomic publishing sit on the same `FileStore` when needed.
- [ ] Multi-process access has a locking/coordination protocol.
- [ ] Root changes are executed as migrations.
- [ ] Store identity is verified at startup.
- [ ] Container/service manager mounts and permissions are verified.
- [ ] Tests cover paths, permissions, symlinks, restarts, and migrations.

## 34. Self-Check

1. Why should the storage root not depend on the working directory?
2. Which base directory should relative paths resolve against?
3. How does `normalize()` differ from `toRealPath()`?
4. Why is `Path.startsWith` safer than string path comparison?
5. Is `Files.isWritable()` sufficient proof that a root is writable?
6. Why should `StorageLayout` be injected instead of having each repository read environment variables?
7. When is it necessary to inspect real paths and symbolic links?
8. Why must production never fall back to OS temp when the configured root fails?
9. What migration protocol is required when changing a running store's root?
10. How do containers use persistent volumes to protect data?

Managing the storage root starts with a clear single configuration source resolved once at startup. The application normalizes the path, verifies the directory, permissions, and store identity, and injects an immutable layout into every component. All child paths must resolve beneath the trusted root; changing the root is a locked, verified, and rollback-capable migration. This organization keeps writers, readers, recovery, and backups operating on one consistent store across deployment environments.
