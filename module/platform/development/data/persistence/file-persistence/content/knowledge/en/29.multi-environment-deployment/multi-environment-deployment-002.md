# Handling Path and Permission Differences Across Environments

## Lesson Objectives

A file-backed application may run on a Windows developer machine, a Linux server, a container, a Kubernetes volume, or a network share. The same Java code using `Path` and `Files` can succeed in one environment and fail in another due to paths, separators, case sensitivity, working directory, permissions, ACLs, service identity, symbolic links, or filesystem semantics.

Failures often surface only after deployment: the application cannot find a directory because a relative path depends on the working directory; the process runs under a different service account and lacks write permission; a container sees the volume with a different UID/GID; a directory has read permission but lacks traverse permission; a filename valid on Linux is a reserved name on Windows; or atomic move and `FileLock` are not supported by a network filesystem as expected.

In module `DATA_PERSISTENCE_FILE_PERSISTENCE`, paths and permissions determine whether the application can safely create, read, replace, lock, back up, and delete data. This lesson covers configuring paths per environment, using Java NIO properly, applying least privilege, checking root containment, and verifying semantics on the real deployment filesystem.

This lesson covers:

- Absolute paths, relative paths, working directory, and per-environment configuration.
- Differences across Windows, Linux, macOS, and filesystem providers.
- Separators, case sensitivity, reserved names, and Unicode normalization.
- POSIX permissions, umask, Windows ACLs, and service identities.
- Container UID/GID, volume mounts, and read-only filesystems.
- Path traversal, symbolic links, TOCTOU, and root confinement.
- `FileStore`, network filesystems, atomic move, and file locking.
- Java NIO examples, deployment preflight, and portability testing.

Java examples in this lesson use Java 11 or later.

## 1. Do Not Hardcode Developer Machine Paths

A path like `D:\app-data\store` only makes sense on a machine with a D drive and that directory structure. A path like `/var/lib/app/store` often fits some Linux deployments but does not exist on Windows or in different container images.

Data paths should come from deployment configuration:

- Environment variables.
- Mounted configuration files.
- JVM system properties.
- Secret/configuration managers if sensitive information is involved.
- Deployment parameters supplied by the orchestrator.

The application should have one clear storage root configuration, validate it on startup, and log a logical root ID rather than repeating hardcoded paths across many classes.

## 2. Avoid Depending on the Working Directory

`Path.of("data/store")` is a relative path. It resolves against the process's default directory, typically depending on `user.dir` and how the service was started.

The same JAR can run from an IDE project directory, a service installation directory, `C:\Windows\System32` when a service wrapper is misconfigured, `/app` in a container, or a directory chosen by systemd/a scheduler.

Do not assume the working directory is the folder containing the JAR or source code. For persistent data, prefer configuring an absolute root. If relative paths are allowed, resolve them against an explicitly configured base directory and log the validated result.

## 3. Creating a Storage Root from Configuration

Example:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static Path loadStorageRoot(String configuredPath)
        throws IOException {

    if (configuredPath == null || configuredPath.isBlank()) {
        throw new IllegalArgumentException("Missing storage root");
    }

    Path configured = Path.of(configuredPath);
    if (!configured.isAbsolute()) {
        throw new IllegalArgumentException(
            "Storage root must be an absolute path"
        );
    }

    Files.createDirectories(configured);
    return configured.toRealPath();
}
~~~

`toRealPath()` requires the path to exist and can resolve symbolic links. If policy requires that the root not be a symlink, inspect file types/attributes and protect parent directories; canonicalizing once does not by itself prevent a directory from being swapped afterward.

## 4. Use the Path API Instead of String Concatenation

Do not build paths using `root + "/" + name` or manually replace backslashes with slashes. Use:

~~~java
Path root = Path.of(configuredRoot);
Path records = root.resolve("records");
Path record = records.resolve("record-42.data");
~~~

`resolve` uses the current provider's semantics. `normalize` removes `.` and `..` components lexically without accessing the filesystem or resolving symbolic links.

Do not mix `Path` instances from two different `FileSystem` providers. A `Path` created from a ZIP filesystem cannot be used as an ordinary local `Path`.

## 5. Distinguishing normalize, absolute, and real path

| API | Effect | Limitation |
|---|---|---|
| `normalize()` | Collapses `.` and `..` segments | Does not inspect the filesystem or symlinks |
| `toAbsolutePath()` | Resolves relative path against default directory | Does not prove the root exists or is safe |
| `toRealPath()` | Resolves an existing path against the filesystem | Requires existence; may follow symlinks |
| `startsWith(Path)` | Compares path components | Lexical only if paths are not canonicalized |

Use the right API for the intended purpose. Do not treat `normalize()` as a complete security measure.

## 6. Different Separators and Path Syntax

Windows commonly uses backslash, whereas Unix-like systems commonly use slash. Java's `Path` abstraction handles separators for the active provider.

Do not store native separators as a mandatory part of a record format if data needs to be portable. Store relative paths according to a defined schema, then parse/validate and resolve on the target provider.

Do not use `String.split("/")` to parse arbitrary native paths. For portable archive formats, define the archive separator explicitly and convert each component to a `Path` after validation.

## 7. Case Sensitivity Differs

Some filesystems distinguish `Data.bin` from `data.bin`; others do not. A system may run cleanly on Linux and encounter collisions on Windows or certain macOS configurations.

Design rules:

- Use opaque, lowercase ASCII filenames whenever possible.
- Do not rely on case to distinguish two different objects.
- Reject collisions after canonicalization according to target policy.
- Do not silently change filename case during migrations.
- Test on both case-sensitive and case-insensitive filesystems if both must be supported.

Do not infer case sensitivity solely from the OS name; volume and filesystem configuration can differ.

## 8. Reserved Names and Non-Portable Characters

Windows has reserved device names such as `CON`, `NUL`, `AUX`, `PRN`, and certain `COM1`/`LPT1` variants; names with trailing dots/spaces or colons also have special semantics. Linux permits many characters that Windows rejects.

If a business key becomes a filename, use portable encoding or an opaque ID. Never use raw user input directly as a path component.

A portable policy can restrict components to `[a-z0-9._-]`, cap length, and reject reserved names after normalization. This policy must be defined in the format and not depend on locale.

## 9. Unicode Normalization

Two Unicode strings can look identical while being represented by different code points. Filesystems/providers may normalize or compare names differently.

For portable filenames:

- Prefer opaque ASCII identifiers.
- If Unicode is required, pick a normalization form in the schema.
- Do not arbitrarily normalize business keys without storing the mapping.
- Test collisions on the target filesystem.
- Do not use locale-sensitive lowercasing to generate IDs.

Filename normalization and business data normalization are two separate decisions.

## 10. Distinguishing Application Paths from Manifest Paths

Manifests should not store host-dependent absolute paths like `D:\data\store\generations\gen-42`. Use a root ID and a validated relative path:

~~~text
rootId=primary-store
relativePath=generations/gen-000042/segment-0007.data
~~~

The application maps the root ID to deployment configuration. When restoring to another host, the relative path remains usable if the layout is compatible.

Never let a manifest arbitrarily choose a filesystem root or drive letter. Paths inside manifests are inputs that must be validated as untrusted data.

## 11. File Permissions and Directory Permissions Have Different Meanings

On POSIX:

- Read on a file allows reading its contents.
- Write on a file allows modifying its contents.
- Execute on a directory allows traversing/looking up entries.
- Read on a directory allows listing entry names.
- Write and execute on a directory typically allow creating/deleting/renaming entries.

A process can read a file if it knows the path without being able to list the directory; or it can see directory entry names without being able to read the file. Checking file permissions alone is insufficient.

On Windows, ACLs govern specific permissions and inheritance; not every case maps directly to three POSIX permission bits.

## 12. Least Privilege for Storage Directories

The service account only needs permissions matching its role:

- Reader service: read and traverse.
- Writer service: read/write within the data root.
- Backup agent: read snapshots and write to the backup destination.
- Cleanup worker: delete inside retired/trash areas.
- Operator: access according to role and audit.

Do not run the application as administrator/root unless required. Do not grant write access to an entire user group just to work around deployment permission errors.

## 13. POSIX Permissions and umask

POSIX modes are commonly displayed like `rwxr-x---`. A process's `umask` masks out certain bits from the mode requested when creating files or directories.

For example, an application requests mode `rw-------`, yet `umask` and the provider can influence the resulting permissions. `umask` is a process environment property, not a portable Java API configurable in every scenario.

Create files with POSIX attributes up front if the provider supports them, then verify the actual permissions. Do not rely on creating a file first and running `chmod` afterward if there is a window where the file inherits overly broad permissions.

## 14. Java: Creating Files with POSIX Permissions

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.FileAttribute;
import java.nio.file.attribute.PosixFilePermission;
import java.nio.file.attribute.PosixFilePermissions;
import java.util.Set;

static Path createPrivateFile(Path directory) throws IOException {
    FileAttribute<Set<PosixFilePermission>> permissions =
        PosixFilePermissions.asFileAttribute(
            PosixFilePermissions.fromString("rw-------")
        );

    return Files.createTempFile(
        directory,
        "storage-",
        ".tmp",
        permissions
    );
}
~~~

This snippet requires a provider that supports POSIX attributes; otherwise it may throw `UnsupportedOperationException`. Production code should inspect capabilities at startup and use an appropriate ACL strategy rather than ignoring errors.

## 15. Do Not Assume POSIX Attributes Are Present

Use `FileStore.supportsFileAttributeView("posix")` or `Files.getFileAttributeView` to check capabilities. `PosixFilePermissions` is not an API replacement for Windows ACLs.

If a permission policy is mandatory, an unsupported environment must fail startup or use a tested ACL implementation. Never silently degrade to broader default permissions.

## 16. Windows ACLs and Inheritance

Windows uses Access Control Lists. Effective permissions depend on owner/group, Allow/Deny ACEs, inheritance from parent, protected ACLs, service accounts or virtual accounts, share permissions if data resides on SMB, and volume NTFS permissions.

A directory might expose broad permissions via group membership even though the application only needs the service identity. Configure ACLs at deployment or via `AclFileAttributeView`; after creating files, verify effective policy on the real host.

## 17. Java: Reading ACLs When Supported by the Provider

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.AclFileAttributeView;
import java.util.List;

static List<java.nio.file.attribute.AclEntry> readAcl(Path path)
        throws IOException {

    AclFileAttributeView view = Files.getFileAttributeView(
        path,
        AclFileAttributeView.class
    );

    if (view == null) {
        throw new UnsupportedOperationException(
            "Provider does not support ACL view"
        );
    }

    return view.getAcl();
}
~~~

Reading an ACL does not guarantee knowing effective permissions in every context; group memberships, share permissions, and system policies all matter. Run Windows integration tests under the actual service identity.

## 18. Service Identity Matters More Than the Logged-In User

Applications running as a Windows Service, systemd service, scheduled task, or container typically use an identity different from an interactively logged-in user.

When checking permissions, verify the process owner/user ID, primary and supplementary groups, Windows service account or virtual account, container UID/GID, Kubernetes `securityContext`, volume mount options, and parent directory ACLs.

An operation succeeding when run from an IDE under a personal user does not prove the service has equivalent permissions.

## 19. Container UID/GID and Volume Mounts

A container image may run with a UID/GID different from the host directory owner. Volume mounts preserve the permissions of the host filesystem or storage driver; they do not automatically change ownership to match the user inside the image.

Check `runAsUser`/`runAsGroup`, `fsGroup` if supported by the platform, mount directory UID/GID, read-only mount flags, SELinux/AppArmor labels where applicable, init container/`chown` policies, and CSI driver/backend storage semantics.

Do not use `chmod 777` as a default fix for volume permissions. Establish the proper service identity and ownership at the deployment layer.

## 20. Read-Only Root Filesystems

Some container deployments use a read-only root filesystem to reduce the attack surface. The application still requires separate writable volumes for persistent data, temp, and logs if required by policy.

Separate clearly:

- Application binaries/config: read-only.
- Persistent store: writable by the service identity.
- Temporary scratch: ephemeral and bounded.
- Evidence/log destination: dedicated permissions.
- Backup destination: separate credentials and mount.

If the app accidentally writes to the working directory or installation directory, deployment will fail. Startup validation should check each required root.

## 21. Network Filesystems and Shared Volumes

NFS, SMB, and distributed filesystems can have semantics different from local disks:

- Permission mapping and identity mapping.
- Attribute/cache coherence.
- Rename visibility.
- File lock behavior.
- Durability and server acknowledgement.
- Network partitions and stale handles.
- Latency and transient errors.

Do not assume `FileLock`, `ATOMIC_MOVE`, or `force` have the same semantics as local NTFS/ext4. If multi-process coordination relies on file locks, test against the exact protocol/version/mount options. For demanding workloads, consider a coordinator service or a storage backend with explicit locking/transaction contracts.

## 22. FileStore and Filesystem Capabilities

Java can inspect a path's `FileStore`:

~~~java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;

static void inspectStore(Path path) throws IOException {
    FileStore store = Files.getFileStore(path);

    System.out.println("type=" + store.type());
    System.out.println("name=" + store.name());
    System.out.println("readOnly=" + store.isReadOnly());
    System.out.println("usableBytes=" + store.getUsableSpace());
    System.out.println("supportsPosix=" +
        store.supportsFileAttributeView("posix"));
    System.out.println("supportsAcl=" +
        store.supportsFileAttributeView("acl"));
}
~~~

Capabilities can vary across volumes, mounts, and providers. Record this information in deployment diagnostics rather than checking it once on a developer laptop.

## 23. Verifying Permissions Through Real Operations

`Files.isReadable`, `isWritable`, and `isExecutable` are convenience checks, not reservations. Permissions can change immediately after the check; ACLs, mounts, process identity, and providers can yield different results when opening a file.

For startup preflight:

1. Verify the root exists and has the expected type.
2. Create a unique probe file inside that exact directory.
3. Write a small payload.
4. Force/close if durability policy requires.
5. Read it back.
6. Delete the probe.
7. Report a clear error if any step fails.

The probe must use a random name, clean up safely, and contain no real data. Performing real operations under the service identity is worth more than a boolean permission check.

## 24. Java: Checking Read/Write/Delete at Startup

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static void verifyWritableDirectory(Path directory)
        throws IOException {

    if (!Files.isDirectory(directory)) {
        throw new IOException("Storage root is not a directory");
    }

    Path probe = Files.createTempFile(directory, ".write-probe-", ".tmp");
    try {
        byte[] expected = new byte[] { 11, 22, 33, 44 };
        Files.write(probe, expected);

        byte[] actual = Files.readAllBytes(probe);
        if (!java.util.Arrays.equals(expected, actual)) {
            throw new IOException("Storage probe read-back mismatch");
        }
    } finally {
        Files.deleteIfExists(probe);
    }
}
~~~

This checks basic permissions and operations; it does not prove atomic rename, `FileLock`, or power-loss durability. Those capabilities require separate tests.

## 25. Path Traversal and Root Confinement

If a path component comes from a request, manifest, or task queue, never concatenate it directly onto the root.

A lexical check:

~~~java
Path root = configuredRoot.toAbsolutePath().normalize();
Path candidate = root.resolve(relativeInput).normalize();

if (!candidate.startsWith(root)) {
    throw new SecurityException("Path escapes storage root");
}
~~~

This check blocks many `..` cases, but does not prevent symlink races. You must also reject absolute paths, drive prefixes/UNCs per policy, unusual separators, and invalid components.

## 26. Symbolic Links and TOCTOU

An attacker could replace a directory component with a symlink after the application checks it and before it opens the file. This is time-of-check-to-time-of-use (TOCTOU).

Mitigations:

- Parent directories owned by a trusted service account.
- Disallow untrusted users from writing to any ancestor directory.
- Use `NOFOLLOW_LINKS` where appropriate.
- Resolve the existing root with `toRealPath`.
- Validate each component against policy.
- Use `SecureDirectoryStream` if supported by the provider.
- Open files relative to a directory handle under strong threat models.
- Never rely on check-then-open over mutable paths in attacker-controlled directories.

No simple `normalize()` helper solves symlink races across all providers.

## 27. Java: Opening Files Without Following Symbolic Links

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static FileChannel openNewFile(Path target) throws IOException {
    return FileChannel.open(
        target,
        StandardOpenOption.CREATE_NEW,
        StandardOpenOption.WRITE,
        LinkOption.NOFOLLOW_LINKS
    );
}
~~~

`CREATE_NEW` prevents overwriting an existing target, and `NOFOLLOW_LINKS` asks not to follow symbolic links during the open step if supported by the provider. The parent directory must still be protected; this option does not by itself prevent all path traversal.

## 28. Atomic Move Is Meaningful Only Within the Same Filesystem

Temp files used for atomic replacement generally must reside on the same filesystem as the target. Moving across two `FileStore` instances can fail with `AtomicMoveNotSupportedException`, or providers may have different semantics.

Design:

1. Create temp alongside the target or on the same volume.
2. Write and force temp.
3. Verify content.
4. Atomically move per contract.
5. If unsupported, fail or use another designed publish protocol.
6. Never fall back to copy/delete if the caller requires atomic visibility.

A staging directory on a different volume can be used to prepare data, but the final install step requires a protocol suited to the destination filesystem.

## 29. File Locks and Process Coordination

`FileLock` helps coordinate processes on some providers, but semantics depend on the OS/filesystem. Some locks are advisory; network shares can behave differently; the existence of a lock file does not mean an OS lock is currently held.

Test two channels in the same JVM, two independent processes, process crash while holding a lock, locks on local and network volumes, lock timeouts and stale owners, lock file path modification/deletion, and `OverlappingFileLockException`.

Do not rely on file locks as the sole proof of ownership when storage spans multiple hosts or uses a backend that does not guarantee the required semantics.

## 30. Portable Filenames and Encoding

Filenames should be generated from opaque IDs or a defined encoding. Avoid using display names, emails, usernames, or keys containing special characters.

If encoding keys is necessary, choose UTF-8 canonicalization, a filename-safe encoding like hex or unpadded URL-safe Base64 if policy allows, cap lengths, version the mapping algorithm, check collisions, and store the original key inside the protected record for verification.

Do not rely on the host's locale to lowercase or normalize names.

## 31. Distinguishing Path Separators from URIs

URIs have their own schemes and encoding; a `file` URI is not the same as a native path string. Use `Path.of(uri)` for URIs with a provider-supported scheme, or `Paths.get(uri)` in Java 11.

Do not pass raw strings like `C:\data\file` into the `URI` constructor arbitrarily. Do not encode spaces or Unicode via manual string replacement. If configuration accepts URIs, parse with the `URI` API and allow only schemes/authorities permitted by policy.

## 32. Storage Roots Across Environments

| Environment | Illustrative storage root | What to check |
|---|---|---|
| Developer Windows | `C:\app-data\store` | ACLs and working directory |
| Linux service | `/var/lib/app/store` | Owner, group, mode, umask |
| Container | `/var/lib/app` mount | UID/GID, writable volume |
| Kubernetes | PVC mount path | `fsGroup`, CSI semantics |
| Shared NAS | `/mnt/shared/store` | Locks, rename, cache coherence |

Do not save these illustrative values as production defaults. Actual configuration must come from deployment and be validated at startup.

## 33. Path Checks at Startup

Startup preflight should verify:

- The storage root is absolute and resolves properly.
- The root lies within the region configured for the service.
- The directory exists or is created per policy.
- The root is not a regular file or policy-violating symlink.
- The service identity can create, read, write, and delete a probe.
- `FileStore` type/capabilities are recorded.
- Required subdirectories have proper ownership/ACLs.
- Read-only mounts are detected.
- Free space exceeds the minimum reserve.
- Lock/atomic move capabilities have been tested or confirmed.

If mandatory conditions fail, fail fast with a message containing the logical root ID and error category, avoiding writing data to an unintended fallback location.

## 34. Do Not Auto-Create Fallback Paths When the Root Fails

If `/var/lib/app/store` is not writable, automatically switching to a temp directory or user home can scatter data across runs. Later runs may accidentally read an empty store and create fresh data.

The root path is part of the store's identity. When configuration is wrong or the volume is missing, report an error and require deployment remediation. Never change the location automatically unless an explicit migration protocol exists.

## 35. Portability Testing

Run tests on every supported OS/filesystem:

- Windows NTFS.
- Linux ext4/XFS.
- macOS APFS if supported.
- Container volumes.
- Kubernetes persistent volumes.
- NFS/SMB if used in deployment.
- Read-only mounts and permission-restricted directories.

Test path parsing, case collisions, reserved names, Unicode, ACLs, POSIX modes, symlinks, atomic move, `FileLock`, open-handle replacement, and restart recovery.

Do not mark portability as PASS based solely on unit tests running in a laptop's temp directory.

## 36. Deployment Checklist

Before deploying:

- Is the storage root configured as an absolute path?
- Is the working directory prevented from being misused as the data root?
- Are paths resolved with the `Path` API instead of string concatenation?
- Are filenames portable and free of PII?
- Are case sensitivity and Unicode normalization defined?
- Are Windows reserved names/UNC/drive prefixes handled?
- Are POSIX modes/umask or Windows ACLs correct?
- Does the service identity have effective permissions on parent and child directories?
- Do container UID/GID and volume mounts match?
- Does a read-only root filesystem have separate writable volumes?
- Are symlinks/path traversal/TOCTOU handled?
- Have atomic move and `FileLock` been tested on the target `FileStore`?
- Have network filesystem semantics been verified?
- Does the startup probe create, read, write, and delete a file?
- Are disk reserve and root identity checked?
- Does it fail fast rather than falling back to another path?

## Conclusion

Cross-environment portability of paths and permissions is part of the storage contract. Relative paths, separators, case sensitivity, Unicode, reserved names, ACLs, POSIX modes, service identity, and volume mounts can all cause the same application to behave differently across environments.

Use the `Path` API, configure absolute roots, use opaque filenames, and define schema-governed relative paths. Configure least privilege for the actual service identity, inspect filesystem capabilities, and run startup probes under the same identity that runs the application. Block traversal and symlinks with root confinement and protected parent directories; never treat `normalize` or a one-time permission check as a lasting guarantee.

Atomic move, `FileLock`, `force`, and filesystem permissions depend on provider/OS/mount. Test against real production volumes and fail fast when the environment fails to satisfy the contract. When paths, permissions, identities, and filesystem capabilities are explicitly controlled, file persistence can deploy consistently across developer machines, servers, containers, and shared storage.
