# Separating Data Directories from Program Code and Public Assets

## 1. Why Separate Data from Program Code?

An application using file-based storage often has many types of content coexisting: Java code, libraries, configuration, static web pages, uploaded files, logs, snapshots, and business data. If everything is placed in one directory with broad permissions granted to the process, a bug in the web component or a user-controlled path can expose or overwrite critical data.

For example, suppose an application has the following deployment directory:

~~~text
/app/
  app.jar
  config/
  public/
  data/
    customers/
    uploads/
    backups/
~~~

If `/app/public` is served directly by the web server and `/app/data` resides inside that tree, a misconfiguration can allow data files, backups, or logs to be downloaded over HTTP. If the application process has write permission across `/app`, a file-writing bug can even modify the JAR or static assets.

Separating storage areas limits the blast radius:

- Program code and libraries are deployed per release and are typically read-only at runtime.
- Public assets contain only content approved for distribution.
- Business data lives in a dedicated directory not served directly by the web server.
- Logs and temporary files have separate lifecycles, quotas, and permissions.
- Backups live in a different storage domain, independent of the active data directory.

The goal is to reduce the attack surface, avoid data loss during deploy/rollback, and make clear who can read or write each type of file.

## 2. Classify Content Before Choosing a Directory

Do not decide placement based solely on file extensions like `.txt`, `.json`, or `.dat`. Classify by purpose and sensitivity:

| Content Type | Examples | Appropriate Location |
| --- | --- | --- |
| Program code | JARs, classes, native libraries | Release directory, read-only at runtime |
| Public assets | CSS, JavaScript, logo images, help pages | Public/static root |
| Deployment config | Port, feature flags, data root path | Dedicated config directory or config service |
| Business data | Records, segments, snapshots, indexes | Dedicated data root |
| User-uploaded files | Invoices, images, documents | Dedicated upload root, outside public root |
| Operational logs | Application logs, audit logs | Dedicated log root, restricted permissions |
| Temporary files | Temp snapshots, staging, incomplete uploads | Dedicated temp root with cleanup policy |
| Backups | Backup snapshots, archives, manifests | Backup volume or independent backup system |
| Secrets | Encryption keys, credentials | Secret manager or restricted secret mount |

A file should only be placed in the public root when its content is genuinely intended to be public. Renaming a file extension or giving it an unguessable name does not make data private.

## 3. Directory Layout by Deployment Environment

A Linux layout might look like this:

~~~text
/opt/acme-file-store/
  releases/
    2026.12.1/
      app.jar
      lib/
      public/
    2026.12.2/
      app.jar
      lib/
      public/
  current -> releases/2026.12.2/

/etc/acme-file-store/
  application.yml

/var/lib/acme-file-store/
  data/
    segments/
    snapshots/
    indexes/
    manifests/
  uploads/

/var/log/acme-file-store/
  application/
  audit/

/var/tmp/acme-file-store/
  staging/
  work/

/mnt/acme-backup/
  daily/
  weekly/
~~~

Meaning:

- `/opt/.../releases` holds deployed artifacts.
- `/etc/...` holds configuration, not business data.
- `/var/lib/...` holds state that must survive restarts and deployments.
- `/var/log/...` holds logs with separate retention policies.
- `/var/tmp/...` holds temporary files that can be cleaned up per procedure.
- `/mnt/acme-backup` is an example of a separate volume; production should have off-host or cross-failure-domain copies.

On Windows, you can use `C:\Program Files\Acme\FileStore` for the program, `C:\ProgramData\Acme\FileStore\Data` for application data, and a separate location for logs/backups. Configure ACLs for the service account rather than relying on broad inherited permissions.

## 4. Never Place Durable Data Inside the Installation Directory

Installation directories are often replaced when upgrading or uninstalling an application. If data lives inside them, deployment operations can:

- Delete data when switching releases.
- Accidentally copy stale data into a new release.
- Grant overly broad write permissions to the entire codebase.
- Cause an application rollback to trigger an unintended data rollback.

Durable data needs a stable path independent of releases. For example:

~~~text
/opt/acme/releases/2.4.0/app.jar
/opt/acme/releases/2.5.0/app.jar
/var/lib/acme/data/          <- preserved across release changes
~~~

Deployments swap the current release; the data root stays intact. If the data schema changes, migrations must use a separate procedure with backups, versioning, and a rollback plan.

Do not delete the data root in a default uninstall script. If the product offers a data purge feature, it requires an explicit administrative action, clear confirmation, and compliance with retention policies.

## 5. Public Assets Must Be an Allowlist

The public root should only contain files the application actively permits to be served:

~~~text
public/
  index.html
  css/
  js/
  images/
  fonts/
~~~

Do not place any of the following inside it:

- Segments, snapshots, database files, or indexes.
- Backups and archives.
- Unvetted uploaded files.
- Logs, crash dumps, and temporary files.
- Configurations containing credentials.
- Secrets, private keys, or tokens.

Do not configure the web server to serve the entire application root directory. Map only a dedicated public directory and serve only permitted content types.

If the application needs to let authenticated users download business files, use an authorized endpoint that checks permissions per object and streams content from the data root. Never generate direct URLs pointing to physical paths.

## 6. Separate Permissions by the Principle of Least Privilege

Directory separation only matters when access permissions are also separated.

A simple model:

| Identity | Code/Release | Public Assets | Data | Logs | Backup |
| --- | --- | --- | --- | --- | --- |
| Deploy account | Write release | Write on deploy | None by default | None by default | Per backup policy |
| Runtime service | Read | Read | Read/write per business logic | Write | None by default |
| Web/static server | No write | Read | No access | No access | No access |
| Backup agent | Read via backup protocol | Not needed | Read permitted snapshots | Per policy | Write |
| Administrator | Task-scoped | Task-scoped | Controlled admin access | Task-scoped | Task-scoped |

Avoid running the application under an administrator/root account. The runtime service should not have permission to modify JARs or the public directory. The web server should not have permission to read the data root.

If all components run under the same service account, separating folders still reduces misconfiguration risk, but it does not establish a strong security boundary between components. When the threat model requires isolation, use separate accounts, processes, or containers.

## 7. Configure the Data Root Explicitly Without Depending on Working Directory

Do not use relative paths like `data/records` if the process working directory can vary across service managers, IDEs, cron, or containers.

Receive the data root from deployment configuration:

~~~text
APP_DATA_DIR=/var/lib/acme-file-store/data
APP_LOG_DIR=/var/log/acme-file-store
APP_TEMP_DIR=/var/tmp/acme-file-store
APP_PUBLIC_DIR=/opt/acme-file-store/current/public
~~~

At startup:

1. Read configuration from a trusted source.
2. Verify required paths are provided.
3. Convert to absolute paths.
4. Normalize and check relationships against other roots.
5. Verify directory existence, filesystem type, and permissions.
6. Only then open the file store.

Do not silently fall back to the current working directory if an environment variable is missing. Silent fallback can cause the application to write data into the release directory or a directory served by the web server.

## 8. Using Path to Resolve Data Paths in Java

The following example reads the data root from configuration and creates fixed subdirectories:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

final class StoragePaths {
    final Path dataRoot;
    final Path segments;
    final Path snapshots;
    final Path indexes;

    private StoragePaths(Path dataRoot) {
        this.dataRoot = dataRoot;
        this.segments = dataRoot.resolve("segments");
        this.snapshots = dataRoot.resolve("snapshots");
        this.indexes = dataRoot.resolve("indexes");
    }

    static StoragePaths initialize(String configuredRoot)
            throws IOException {

        if (configuredRoot == null || configuredRoot.isBlank()) {
            throw new IllegalArgumentException("Missing APP_DATA_DIR");
        }

        Path root = Path.of(configuredRoot)
                .toAbsolutePath()
                .normalize();

        Files.createDirectories(root);
        Path realRoot = root.toRealPath();

        Path segments = realRoot.resolve("segments");
        Path snapshots = realRoot.resolve("snapshots");
        Path indexes = realRoot.resolve("indexes");

        Files.createDirectories(segments);
        Files.createDirectories(snapshots);
        Files.createDirectories(indexes);

        return new StoragePaths(realRoot);
    }
}
~~~

`toAbsolutePath()` removes dependence on the working directory. `normalize()` removes `.` and `..` components lexically. `toRealPath()` resolves the actual path after the filesystem follows symbolic links.

This snippet illustrates initializing fixed subdirectories. Here, `Files.createDirectories()` uses the default permissions of the provider/umask; it does not automatically set private permissions on each directory. In production, you must create or verify owners, ACLs/permissions, and symbolic links according to policy; do not treat `normalize()` as protection against all path traversal or symlink attacks.

## 9. Distinguishing normalize, startsWith, and Real-Path Checks

When receiving filenames from requests or untrusted records, do not concatenate strings directly:

~~~java
Path target = Path.of(dataRoot + "/" + userInput);
~~~

This approach is prone to separator bugs, path traversal, and Windows/Linux differences.

Use the `Path` API for lexical containment checks:

~~~java
import java.io.IOException;
import java.nio.file.Path;

final class SafeDataPaths {
    static Path resolveChild(Path trustedRoot, String fileName)
            throws IOException {

        Path root = trustedRoot.toRealPath();
        if (fileName == null || fileName.isBlank()) {
            throw new IOException("Invalid filename");
        }

        Path supplied = Path.of(fileName);
        if (supplied.isAbsolute() || supplied.getNameCount() != 1
                || fileName.equals(".") || fileName.equals("..")) {
            throw new IOException("Invalid filename");
        }

        Path candidate = root.resolve(supplied).normalize();

        if (!candidate.startsWith(root)) {
            throw new IOException("Path is outside data root");
        }

        return candidate;
    }
}
~~~

`startsWith(Path)` compares by path components, which is safer than string checks like `startsWith("/data")` that could mistake `/data-evil` for a subdirectory.

However, lexical checks cannot stop symlinks inside the root pointing outside. For existing files, check the real path and symlink policy. For new files, protect the parent directory and file opening operation against race conditions.

## 10. Preventing Symbolic Links and TOCTOU

A TOCTOU attack occurs when an application checks a path and then the filesystem changes before the file is opened. For example:

1. The application checks that `data/uploads/a.bin` is inside the data root.
2. A process with directory write permission replaces `uploads` with a symlink pointing outside.
3. The application opens `data/uploads/a.bin`.
4. The file is created or written in an unintended location.

Risk mitigation measures:

- The data root and parent directories must be owned by a trusted administrator/runtime account.
- Do not grant untrusted users permission to create or replace symbolic links in parent directories.
- Use application-generated filenames instead of arbitrary client-supplied path names.
- Use `LinkOption.NOFOLLOW_LINKS` when symlinks must be rejected at check time.
- Use `SecureDirectoryStream` if supported by the provider and safe directory-relative operations are required.
- Hold locks and enforce permissions throughout create/rename operations.
- Test on the target deployment filesystem/provider.

Calling `Files.isSymbolicLink()` once and then opening by normal path still leaves a race window. Do not treat a prior check as an absolute TOCTOU guarantee.

## 11. Creating New Files Safely and Avoiding Accidental Overwrites

For uploads or new records, use `CREATE_NEW` to require creating the file only if the name does not already exist:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.SeekableByteChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Set;

final class NewDataFile {
    static void createNewFile(Path target, byte[] content)
            throws IOException {

        try (SeekableByteChannel channel = Files.newByteChannel(
                target,
                Set.of(
                        StandardOpenOption.CREATE_NEW,
                        StandardOpenOption.WRITE))) {

            ByteBuffer buffer = ByteBuffer.wrap(content);
            int zeroWrites = 0;
            while (buffer.hasRemaining()) {
                int written = channel.write(buffer);
                if (written == 0) {
                    if (++zeroWrites > 16) {
                        throw new IOException("No progress while writing file");
                    }
                    Thread.yield();
                } else {
                    zeroWrites = 0;
                }
            }
        }
    }
}
~~~

`CREATE_NEW` prevents opening an existing file under that name. It does not by itself resolve directory permissions, symlinks in parent directories, or durability. If durable commits are needed, use `FileChannel` and `force` per protocol; if atomic publication is needed, write a temp file and move it per policy.

Filenames should be generated by the application from a UUID or safe ID. Store the user's original filename as separate metadata if needed by the business logic; never use it directly as a path.

## 12. Setting Directory Permissions on POSIX

On POSIX filesystems, private directories can be created so only the owner can read, write, and access them:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.PosixFilePermissions;

final class PrivateDirectories {
    static Path createPrivateDirectory(Path directory) throws IOException {
        Path parent = directory.getParent();
        if (parent == null) {
            throw new IllegalArgumentException("Directory requires an explicit parent");
        }
        Files.createDirectories(parent);

        return Files.createDirectory(
                directory,
                PosixFilePermissions.asFileAttribute(
                        PosixFilePermissions.fromString("rwx------")));
    }
}
~~~

This snippet sets permissions only on the final created directory. Parent directories created by `createDirectories()` still follow umask/provider defaults; configure and verify permissions on each path component separately.

Not every filesystem supports POSIX attributes. On Windows, configure ACLs using administrative tooling or appropriate APIs. Never catch the error, silently ignore it, and proceed with broad default permissions.

## 13. Never Let a Public Server Serve the Data Root

The web server should have only a dedicated document root:

~~~text
/opt/acme/current/public/      <- may be served over HTTP
/var/lib/acme/data/            <- must not be mapped to a URL path
~~~

Avoid configurations such as:

~~~text
documentRoot = /opt/acme
~~~

because that tree may contain JARs, configs, backups, or data if the directory layout changes later.

Safer configuration:

~~~text
documentRoot = /opt/acme/current/public
alias /assets = /opt/acme/shared/public-assets
~~~

Never create an alias to `/var/lib/acme/data`. If private files need to be downloaded, the endpoint must:

- Authenticate the user.
- Check object access permissions.
- Resolve the file from a validated internal ID.
- Read from the data root via server-side APIs.
- Never return physical paths or let clients pick paths.
- Set appropriate `Content-Type` and `Content-Disposition` headers.
- Prevent browsers from executing uploaded content as same-origin scripts.

## 14. Uploads Are Untrusted Data

Files uploaded by users must be treated as untrusted input, even when the user is logged in.

Never use the uploaded filename as a path. Names such as `../../config.yml`, `..\..\app.jar`, names with control characters, or Windows reserved names can cause writes to wrong locations or processing errors.

The workflow should be:

1. Authenticate and authorize the request.
2. Generate an internal object ID.
3. Choose a dedicated upload staging root.
4. Limit file size and file count.
5. Stream data into a new file with quota enforcement.
6. Validate format from actual content, not just extension.
7. Scan for malware if appropriate for the product.
8. Force and verify the file.
9. Publish to a dedicated upload root via generation/manifest or atomic move.
10. Mark the upload complete only after publication.

Never place upload staging or uploaded files in the classpath, release directory, or public root.

## 15. Separating Temporary Directories from Committed Data

Temporary files have a different lifecycle from business data:

~~~text
/var/lib/acme/data/
  segments/
  snapshots/
  manifests/

/var/tmp/acme/
  uploads/
  snapshot-staging/
  merge-work/
~~~

Temporary files can be cleaned up after a crash according to recovery rules. Committed data must be protected according to retention and backup policies.

If an atomic move requires the same filesystem, the staging directory for publish operations must reside on the same `FileStore` as the destination. Do not put temp files on `/tmp` on a different filesystem and assume moves are always atomic.

Some operations need temp files in the same destination directory to reduce provider differences and guarantee the same volume. Clean up orphans only after acquiring locks and verifying that files are no longer referenced by any active manifest or process.

## 16. Logs, Audits, and Business Data Need Separate Roots

Logs grow continuously and have separate retention/rotation rules. Logs should not share the same directory as business segments if log cleanup could accidentally delete data.

Separate at least:

- Application logs: for diagnostics.
- Audit logs: record sensitive actions and data access.
- Data files: records, segments, snapshots, indexes.
- Temporary files: staging, unpublished merge outputs.
- Backups: recovery copies.

Audit logs may contain sensitive information. They require restricted read permissions, protection against unauthorized modification/deletion, and avoidance of unnecessary secret payloads.

Log rotation must use dedicated paths. Never grant log collectors or web users write permission to the data root.

## 17. Backups Must Live Outside the Data Root's Failure Domain

Backups in the same directory or on the same volume do not protect against hardware failure, ransomware, or accidental volume deletion.

A strategy may include:

- Local backups on a separate volume for fast recovery.
- Off-host or object storage copies.
- Encrypted backups when data is sensitive.
- Backup write permission restricted solely to the backup agent.
- Retention and immutability matching the threat model.
- Checksum verification after copying.
- Periodic restore drills.

The backup agent should not have write-back permission into the live data root unless required. If backups must read changing files, use immutable snapshots/manifests or generations to obtain a consistent dataset.

## 18. Separating Code and Data in Containers

Containers should treat the image containing program code as immutable, while data resides in separately mounted volumes:

~~~text
Container image:
  /app/app.jar
  /app/public/

Mounted volumes:
  /var/lib/app/data/
  /var/log/app/
  /var/tmp/app/

Secrets:
  /run/secrets/
~~~

You can run the root filesystem in read-only mode and mount only the directories that require writing. The runtime UID/GID needs permissions on the corresponding data/log/temp volumes.

Do not store data that must survive container replacement inside the container's writable layer. When a container is recreated, that layer can be discarded. Use persistent volumes or a storage service with appropriate durability.

Never mount a data volume into the web document root. Do not mount the Docker socket or broad host paths unless the application requires them.

## 19. Deployment Workflow Without Data Loss

A safe release workflow:

1. Build artifacts and verify checksums.
2. Place artifacts into a new release directory; do not modify the running release.
3. Verify configuration points to the stable data root.
4. Verify the runtime account has read permission on code and write permission on the proper data/log/temp roots.
5. Run migrations with backups and versioning if needed.
6. Start the new release and verify health.
7. Switch traffic or the current release pointer.
8. Keep the old release for rollback.
9. Do not automatically roll back data generations alongside code without verifying compatibility.
10. Clean up only old releases per retention; never clean up the data root.

Application rollback and data rollback are separate operations. An older version of code may not be able to read a newer schema; use a compatibility matrix or restore a generation according to procedure.

## 20. Startup Validation of Paths and Permissions

The application should fail fast when the data root points to the wrong location or has inappropriate permissions.

Recommended checks:

- Data root is an absolute path.
- Data root is not inside the public root.
- Data root is not inside the release directory.
- Directory exists or is created with restricted permissions.
- Runtime account can read/write as required.
- Public root contains no symlinks pointing to the data root.
- Data root is not a regular file.
- Filesystem has sufficient free space and required attributes.
- Backup root is in a separate failure domain if required by policy.
- Lock files reside in the data root or a stable lock root, not inside the release.

Do not compare path strings alone. Normalize, check real paths, and enforce symlink policy. In containers or mount namespaces, record the actual filesystem visible to the process.

## 21. Metrics and Audits to Monitor

| Metric | Meaning |
| --- | --- |
| `storage_data_root` | Configured root path (log a redacted/shortened version if appropriate) |
| `storage_root_validation_failures_total` | Failures checking root location or permissions |
| `storage_permission_denied_total` | Access failures due to permissions |
| `storage_path_rejections_total` | Input paths rejected |
| `storage_symlink_rejections_total` | Symlinks rejected by policy |
| `storage_free_bytes` | Available free space |
| `storage_temp_bytes` | Size of temporary files |
| `storage_orphan_files` | Orphan files awaiting cleanup |
| `storage_backup_last_success` | Timestamp of last successful backup |
| `storage_restore_test_last_success` | Timestamp of last successful restore drill |

Audit logs should record actor, object ID, operation, outcome, timestamp, and request ID. Avoid logging secrets or sensitive file contents unless required.

Do not log verbatim user-supplied paths if they may contain sensitive information. Log error codes, violation types, and normalized IDs instead.

## 22. Testing Directory Separation and Access Control

| Scenario | What to Verify |
| --- | --- |
| Deploy new release | Data root remains intact |
| Code rollback | Does not automatically delete or roll back data |
| Web server requests URL to data path | Inaccessible |
| File upload contains `../` | Rejected |
| File upload uses absolute path | Rejected |
| Symlink in upload root points outside | Does not write through symlink |
| Runtime account writes to release | Denied |
| Web server reads data root | Denied |
| Missing `APP_DATA_DIR` | Startup fails fast |
| Data root inside public root | Startup rejects |
| Temp and target on different filesystems | Does not assume atomic move |
| Container recreated | Data on persistent volume remains |
| Backup volume lost | Copy exists in another failure domain |
| ACL/permissions modified | Startup or health check detects it |
| Duplicate filename | `CREATE_NEW` does not overwrite existing file |

Run tests under the exact service account and filesystem configuration of the deployment environment. Testing as administrator can hide permission errors that real runtime will encounter.

## 23. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Placing data under installation directory | Deploy/uninstall may delete data | Use a separate, stable data root |
| Placing data in public root | Exposes segments, backups, or uploads | Allowlist public assets |
| Using relative paths | Writes to wrong location based on working directory | Configure absolute paths |
| Concatenating paths as strings | Path traversal or separator bugs | Use `Path` API and containment checks |
| Calling `normalize()` alone | Symlinks can still point outside | Check real paths and control parent directories |
| Checking symlink then opening later | TOCTOU race | Trusted directories, secure directory operations |
| Running runtime as root/admin | Expands blast radius | Dedicated service account |
| Granting write permission to web server | Web compromise can modify data | Web server reads public assets only |
| Using upload filename as path | Overwrites or escapes data root | Generate internal object IDs |
| Placing temp on a different volume | Atomic move may be unsupported | Stage on the same `FileStore` |
| Backups on the same volume | Lost together on hardware failure | Off-host/independent backups |
| Writing data to container layer | Lost on container replacement | Persistent volumes |
| Mixing logs and data | Rotation may accidentally delete data | Separate roots and policies |

## 24. Pre-Deployment Checklist

| Question | Required Outcome |
| --- | --- |
| Do code, public assets, and data have separate roots? | No shared tree served over the web |
| Is the data root stable across deploys? | Not inside the release directory |
| Are paths absolute and validated? | Independent of working directory |
| Does the runtime account have least privilege? | Cannot write code, cannot read public via data |
| Can the web server read the data root? | No permissions or routes to data |
| Do uploads use internal names? | No direct paths accepted from clients |
| Are symlinks/TOCTOU controlled? | Trusted parent directories and safe open |
| Do temp files have a separate lifecycle? | Orphan cleanup with locks and policy |
| Are backups outside the failure domain? | Independent copies and restore tests |
| Do containers use persistent volumes? | Data survives recreation |
| Have ACLs/POSIX permissions been verified? | Matches service identity |
| Are deploy/rollback separated from data migrations? | No accidental data deletion |
| Are startup validation and metrics in place? | Detects wrong root/permissions |
| Has unauthorized access been tested? | Tested with the actual service account |

Separating data directories from program code and public assets establishes clear boundaries between distributable content, deployment artifacts, and business state. When the data root is stable, access permissions follow service identities, paths are validated, uploads avoid client-controlled paths, and backups reside outside the failure domain, an application can deploy and roll back more safely without exposing or losing durable data.
