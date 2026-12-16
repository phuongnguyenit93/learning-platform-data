# Creating Temporary Files with Appropriate Access Permissions

Temporary files often hold incomplete data, intermediate exports, sensitive content, or a new version prior to publication. If a file is created with overly broad permissions, other users or processes on the same machine can read, modify, replace, or delete data while the file exists. Changing permissions after creation does not eliminate that exposure window.

Creating temporary files safely requires deciding in advance who is allowed to access them, which directory contains them, what permissions must be applied at the moment of creation, how to reopen the file without following symbolic links, and how to clean up after completion or crash. Random names help prevent name guessing; file permissions and directory permissions determine who can actually access the contents.

In the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, this workflow connects to Java NIO `Path`/`Files`, atomic replace, checksums, recovery, and backups. This lesson focuses on the principle of least privilege, exclusive file creation, atomic permissions at creation time, POSIX/ACL differences, and the lifecycle of staging files.

## 1. Temporary Files Are Still Real Data

A file with a `.tmp` suffix is not automatically safe. During its lifetime, it may hold:

- Payloads before checksum verification.
- Copies of customer data or credentials.
- Unpublished new snapshot contents.
- Export files being written.
- Data decrypted from an encrypted source.
- Migration or compaction output.

If another process can read the temporary directory, it can observe data before the application finishes validation. If it has write permission on the directory, it can replace or delete the temporary entry, causing races while the application opens or publishes the file.

Treat temp files as data assets with the same security requirements as target files. Temporary permissions must never be broader than necessary.

## 2. Three Permission Layers to Consider

File access depends on at least three layers:

1. **Parent directory permissions:** who can traverse, list, create, rename, or delete directory entries.
2. **File permissions:** who can read, write, or execute the contents.
3. **Process privileges:** the user/group, token, ACL, and OS privileges under which the application runs.

POSIX file mode `0600` means the owner can read/write, while group and others have no permissions. However, if the parent directory allows others to delete or replace entries, they can still cause disruption or availability attacks. If the directory allows listing, filenames can be exposed even when contents cannot be read.

To protect content, apply appropriate file permissions. To protect the namespace, use a controlled staging directory. The two complement each other.

## 3. Principle of Least Privilege

Before creating a file, answer:

- Which process/user needs to read the file?
- Does any other process need to write to the file?
- Does the file need to persist after the process exits?
- Does an operations group need read access?
- Does the file contain secrets or decrypted data?
- Will the file be published as a primary file, or is it solely scratch data?
- Who has permission to delete the file and the staging directory?

Choose the smallest permission set that satisfies the requirements. For temp files holding service-private data, POSIX settings typically start at owner read/write, i.e., `0600`. A service-private directory typically starts at owner read/write/execute, i.e., `0700`.

Never grant execute permission to data files. Never grant group/others permissions merely so another process can read the file; if another consumer exists, use a well-defined group or ACL.

## 4. Setting Permissions at Creation Time

Unsafe pattern:

~~~java
Path temp = Files.createTempFile(directory, "store-", ".tmp");
Files.setPosixFilePermissions(temp, permissions);
~~~

Between `createTempFile` and `setPosixFilePermissions`, the file already exists with default provider or OS permissions. If the directory is accessible by other users, this creates a race window.

With providers supporting POSIX attributes, pass a `FileAttribute` to `createTempFile` so permissions are applied as part of creation:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.FileAttribute;
import java.nio.file.attribute.PosixFilePermissions;
import java.util.Set;

static Path createPrivateTemp(Path directory) throws IOException {
    FileAttribute<Set<java.nio.file.attribute.PosixFilePermission>> mode =
            PosixFilePermissions.asFileAttribute(
                    PosixFilePermissions.fromString("rw-------"));

    return Files.createTempFile(directory, "store-", ".tmp", mode);
}
~~~

The provider receives the attributes as part of the creation operation. If the provider does not support POSIX attributes, the call can fail with `UnsupportedOperationException` or a corresponding error; do not silently ignore the attribute and continue with an undefined permission set.

This example uses Java NIO and POSIX file attributes. Use it only on filesystems/providers that support the POSIX attribute view.

## 5. Permissions for the Staging Directory

File mode alone does not solve all namespace issues. Create a staging directory accessible only to the owner:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.FileAttribute;
import java.nio.file.attribute.PosixFilePermissions;

static Path createPrivateStagingDirectory(Path parent)
        throws IOException {
    FileAttribute<?> mode = PosixFilePermissions.asFileAttribute(
            PosixFilePermissions.fromString("rwx------"));
    return Files.createTempDirectory(parent, "store-stage-", mode);
}
~~~

A `0700` directory allows the owner to list, create, delete, and traverse; group/others have no permissions. Ensure the parent directory does not allow an attacker to replace the staging directory itself before the application uses it. If the parent is a shared directory writable by others, consider using a dedicated private directory pre-provisioned by the installer or administrator.

Do not treat the system-wide temp directory as a trusted zone merely because it is named temp. That directory may be shared across multiple users and services.

## 6. File Permissions vs. Directory Permissions

On POSIX:

| Permission | File | Directory |
|---|---|---|
| Read | Read contents | List entry names |
| Write | Modify contents | Create, delete, or rename entries |
| Execute | Run file if format permits | Traverse/search directory |

A directory requires execute permission for a process to access files inside it by path. To protect staging, check not only file permissions; check the owner and mode of all parent directories within the trust scope.

Directory write permission can allow others to delete or replace a file even if the file itself is not writable by them. On POSIX, a directory sticky bit such as on `/tmp` restricts who can delete or rename entries, yet it does not replace file permissions and does not make the directory private. Therefore, temp files containing secrets should live in a directory where untrusted principals cannot modify entries.

## 7. Random Names and Exclusive Creation

Do not construct temp names from timestamps or counters and check existence manually:

~~~java
if (!Files.exists(candidate)) {
    Files.createFile(candidate);
}
~~~

This is check-then-act. Another process can create or replace the entry after the check and before `createFile` runs.

`Files.createTempFile` generates a unique name in the directory and creates the new file using the provider's exclusive creation operation. There is no need to pre-check the name. If managing names manually, use `CREATE_NEW` so the operation fails when the entry already exists:

~~~java
Files.newByteChannel(
        candidate,
        StandardOpenOption.CREATE_NEW,
        StandardOpenOption.WRITE);
~~~

`CREATE_NEW` combines the existence check and entry creation in a filesystem operation, avoiding check-then-create races. Random names reduce guessability; `CREATE_NEW` ensures you do not accidentally open an existing file.

## 8. Never Use User Data Directly as Temp Names

Temporary filenames should be generated by the API or from application-managed random tokens. Never concatenate customer names, upload paths, emails, or user-submitted strings directly into paths.

If a business ID must be retained in metadata:

- Validate against an allowlist and bound length.
- Disallow separators, dot-dot, or absolute paths.
- Use a random ID for the staging name.
- Store the business ID in encoded metadata; do not use it to decide the path.

This reduces path traversal and avoids leaking information through directory listings or logs.

## 9. System Temp Directory vs. Application-Private Directory

There are two common choices:

| Location | When Appropriate | What to Check |
|---|---|---|
| OS temp directory | Short-lived scratch files that do not need atomic publish into store | Owner, permissions, quota, cleanup, and cross-user sharing |
| Application-private staging directory | Sensitive data requiring recovery or atomic move into store | Directory permissions, same filesystem as destination, and retention |

If the temporary file will be renamed to the target file, place staging on the same `FileStore` as the destination and verify whether the provider supports `ATOMIC_MOVE`. A private subdirectory under the store's parent is often convenient because it lies on the same filesystem.

If using the OS temp directory on a different filesystem, atomic move may fail. Do not fall back to copy/delete while claiming the operation is atomic.

## 10. Example: Creating, Writing, and Forcing a Temp File

The following example creates a file with POSIX `0600` permissions, opens it for writing, writes the full buffer, and forces content/metadata before returning the path:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.nio.file.attribute.FileAttribute;
import java.nio.file.attribute.PosixFilePermission;
import java.nio.file.attribute.PosixFilePermissions;
import java.util.Set;

static Path writePrivateTemp(Path stagingDirectory, byte[] data)
        throws IOException {
    FileAttribute<Set<PosixFilePermission>> mode =
            PosixFilePermissions.asFileAttribute(
                    PosixFilePermissions.fromString("rw-------"));

    Path temp = Files.createTempFile(
            stagingDirectory, "payload-", ".tmp", mode);

    try {
        try (FileChannel channel = FileChannel.open(
                temp,
                StandardOpenOption.WRITE,
                LinkOption.NOFOLLOW_LINKS)) {
            ByteBuffer buffer = ByteBuffer.wrap(data);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }
        return temp;
    } catch (IOException | RuntimeException | Error failure) {
        try {
            Files.deleteIfExists(temp);
        } catch (IOException | RuntimeException cleanupFailure) {
            failure.addSuppressed(cleanupFailure);
        }
        throw failure;
    }
}
~~~

This example imports `LinkOption` to open the file with `NOFOLLOW_LINKS`. It assumes the staging directory is already protected, the provider supports POSIX permissions, and the caller does not share the path with untrusted processes. In a real application, compute checksums and validate the payload before publishing. If delete cleanup fails, record the error and let recovery handle the leftover file; never mask the original exception.

## 11. Never Assume Default Permissions Are 0600

Default permissions depend on provider, filesystem, user, `umask`, ACL inheritance, and OS configuration. Java NIO must not be used under the assumption that every platform creates temp files with `0600`.

When security requirements mandate specific permissions:

1. Pass `FileAttribute` at creation time on supported providers.
2. Verify the required attribute view is available.
3. Read back permissions/ACLs to verify compliance with policy.
4. If minimum permissions cannot be guaranteed, fail closed.

Post-creation checks catch misconfigurations but do not replace atomic permission application at creation time. If permissions must be set afterward, do so only inside a private directory inaccessible to untrusted principals.

## 12. POSIX Permissions and ACLs

POSIX mode expresses owner/group/others permissions. ACLs allow specifying multiple principals and finer-grained permissions. Windows typically relies on access control lists and ACL inheritance from directories; other filesystems may use distinct semantics.

A `0600` string cannot be translated directly into an equivalent ACL across all platforms. For cross-platform deployments:

- Use the POSIX attribute view if the filesystem supports POSIX.
- Use ACL policies provisioned by the deployment environment for the staging directory.
- Inspect ACL inheritance from the parent directory.
- Use `AclFileAttributeView` to read/verify ACLs if supported by the provider.
- If ACLs must be set at creation time, verify the provider supports that attribute; Java does not guarantee uniform ACL creation across all providers.
- If the required policy cannot be met, stop creating sensitive files instead of ignoring it.

## 13. Checking the Attribute View Before Use

You can check whether a filesystem supports the POSIX view:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.FileStore;

static boolean supportsPosix(Path directory) throws IOException {
    FileStore store = Files.getFileStore(directory);
    return store.supportsFileAttributeView("posix");
}
~~~

Checking capabilities upfront helps select the right implementation, though filesystems or mounts can differ across environments. Check on the actual directory used to create temp files, rather than inferring from the OS or another drive.

If policy mandates POSIX mode and the view is unsupported, do not create the file with default permissions and proceed as if it were protected.

## 14. ACLs on Platforms Without POSIX Mode

On Windows, access is typically controlled by file and directory ACLs. A staging directory created/provisioned with an ACL granting access only to the service identity and required administrators helps new files inherit appropriate permissions.

Java provides `AclFileAttributeView` to read and update ACLs when supported by the provider. Updating an ACL after file creation can leave a window before the new policy applies. For sensitive data, prefer a parent directory with proper pre-configured ACLs or a provider that supports setting ACLs as part of creation.

Do not hard-code specific SIDs or usernames inside shared libraries. Principals and ACLs should be configured by the installer/deployment according to the actual service account. Test permissions using different process identities in the deployment environment.

## 15. Avoiding Symbolic Links and Path Replacement

In a directory where other users have write permission, they can replace a path with a symbolic link or swap directory entries between two operations. This creates the risk of the application accidentally writing into a different file.

Measures:

- Use a staging directory owned by the service and unwritable by other users.
- Create temp files with `createTempFile` instead of checking and creating manually.
- When reopening paths, use `LinkOption.NOFOLLOW_LINKS` if supported by the provider.
- Verify file type with `NOFOLLOW_LINKS` when needed.
- Avoid resolving paths from untrusted inputs.
- Consider `SecureDirectoryStream` when the provider supports relative operations within an open directory.

`NOFOLLOW_LINKS` reduces the risk of following a symlink on that operation; it does not replace directory protection and does not prevent every race if an attacker can mutate directory entries.

## 16. Using SecureDirectoryStream When Relative Operations Are Needed

`SecureDirectoryStream` allows operating on entries relative to an open directory, reducing races from namespace path changes on supported providers. Not all filesystem providers offer this API.

Before relying on it:

1. Open the directory via `DirectoryStream`.
2. Check whether the instance is a `SecureDirectoryStream`.
3. If unsupported and required by the threat model, do not silently fall back to unsafe path operations.
4. Use relative operations and `NOFOLLOW_LINKS` per the API.
5. Close the stream upon completion.

This is a hardening measure for environments where namespaces might be mutated. Proper directory permissions remain the foundation.

## 17. Do Not Leak Temp Files via Logs or Filenames

Filenames can be recorded in logs, metrics, exceptions, or traces. Avoid putting personal data, tokens, customer names, or payload contents into prefixes or suffixes.

Use generic prefixes like `payload-` and random IDs. Log an opaque application-generated operation ID rather than sensitive contents. If a temp file must be linked to a transaction, store the transaction ID in protected metadata or a journal.

Using a fixed suffix helps cleanup locate candidates, yet the suffix alone must not be treated as proof that a file belongs to the application. Recovery should verify owner, header, transaction ID, and state before deleting.

## 18. Publishing Temp as the Primary File

A safe replacement workflow typically follows:

~~~text
Create temp with restrictive permissions
             |
             v
Write all bytes
             |
             v
Validate length and checksum
             |
             v
Force temp file
             |
             v
Set final permissions while still private
             |
             v
Atomic move to destination
             |
             v
Directory durability according to platform policy
~~~

If the target file needs different permissions from the temp file, set the final permissions prior to publication inside the private staging directory. Changing permissions after publishing can expose a window in which the file appears with incorrect permissions.

Use `Files.move` with `ATOMIC_MOVE` when supported by the provider. If `AtomicMoveNotSupportedException` occurs and atomic publication is required, stop and report the error. Do not fall back to copy/delete while claiming atomicity.

## 19. File Permissions After Move

Renaming within the same filesystem typically preserves the file's permission metadata; it does not automatically adopt the permissions of the old file being replaced. Therefore:

- Determine final permissions before publishing.
- Do not assume an existing target file passes its permissions onto the new file.
- Verify ACL inheritance and provider semantics.
- Verify permissions after the move if required by policy.
- Do not broaden permissions after publishing if they can be prepared beforehand.

If the destination directory has ACLs or default ACLs, check how the provider applies inheritance. POSIX mode rules and Windows ACLs are not identical.

## 20. Cleanup and Leftover Temp Files After a Crash

Temp files can remain if the process is killed prior to cleanup. Never delete every `.tmp` file on startup.

Recovery should:

1. Acquire a recovery lock or coordinate with active writers.
2. Verify the staging directory and owner.
3. Inspect the transaction ID and file metadata.
4. Check writer leases or confirm no active owner remains.
5. Reconcile against the journal/manifest to see whether the file was already published.
6. Retain files that still have dependencies or require repair.
7. Delete only verified stale candidates.

If state is unclear, quarantine or defer rather than delete. Cleanup must be idempotent because recovery itself can crash mid-way.

## 21. File Descriptors and Access After Creation

After creating a temp file, open it with only the necessary access rights and keep the access scope short. Do not open with `READ`/`WRITE` if only `WRITE` is needed. Close the channel once writing/forcing finishes.

On some operating systems, a process with an already-open file descriptor can continue accessing the file even if permissions on its path are later changed. Changing permissions therefore does not immediately revoke access for already-open handles. Control who can open the file from the start and manage handles inside the application.

Never share channels or staging paths with untrusted plugins, scripts, or processes.

## 22. Sensitive Data in Temp Files

If temp files contain secrets, tokens, key material, or personal data:

- Minimize file lifetime.
- Restrict file and directory permissions.
- Use encryption-at-rest if required by the threat model.
- Avoid writing payloads to temp files when streaming processing is possible.
- Delete or retire files per policy after publication.
- Protect backups, snapshots, and quarantine areas like primary files.
- Never rely on deletion as proof that bytes were physically erased from SSDs or snapshots.

If secure deletion is required by compliance or the threat model, account for the filesystem, snapshots, backups, copy-on-write, and storage hardware; `Files.delete` removes only the directory entry per filesystem semantics.

## 23. Complete Example: Creating Temp Then Publishing

The following example illustrates a POSIX provider. It assumes:

- The parent staging directory was created and is controlled by the service.
- Staging and destination reside on the same filesystem.
- Final destination permissions are owner read/write.
- The caller already holds an appropriate writer lock.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.nio.file.attribute.PosixFilePermissions;

static Path writeAndPublish(
        Path stagingDirectory,
        Path destination,
        byte[] payload) throws IOException {

    var mode = PosixFilePermissions.asFileAttribute(
            PosixFilePermissions.fromString("rw-------"));
    Path temp = Files.createTempFile(
            stagingDirectory, "publish-", ".tmp", mode);
    try {
        try (FileChannel channel = FileChannel.open(
                temp,
                StandardOpenOption.WRITE,
                LinkOption.NOFOLLOW_LINKS)) {
            ByteBuffer buffer = ByteBuffer.wrap(payload);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }

        // Verify checksum/format before this step in a real application.
        try {
            Files.move(
                    temp,
                    destination,
                    StandardCopyOption.ATOMIC_MOVE,
                    StandardCopyOption.REPLACE_EXISTING);
        } catch (AtomicMoveNotSupportedException exception) {
            throw new IOException(
                    "Filesystem does not support atomic publication",
                    exception);
        }
        return destination;
    } catch (IOException | RuntimeException | Error failure) {
        try {
            Files.deleteIfExists(temp);
        } catch (IOException | RuntimeException cleanupFailure) {
            failure.addSuppressed(cleanupFailure);
        }
        throw failure;
    }
}
~~~

This is an illustrative example and does not implement checksums, directory sync, or journal commits. Cleanup failures are attached to the original exception via `addSuppressed` so write or publish errors are not masked. With `ATOMIC_MOVE`, other options may be ignored by the provider; if the destination already exists, replacement behavior is provider-dependent. Do not assume `REPLACE_EXISTING` is always honored when combined with `ATOMIC_MOVE`; test on the target filesystem and use an appropriate publish protocol. The example uses `var`, which requires Java 10 or later.

## 24. Risks of Temp Files in Shared Directories

If forced to use a shared directory:

- Do not grant untrusted users directory write permission unless required.
- Temp files must have restrictive permissions at creation time.
- Names must be unpredictable and created exclusively.
- Use `NOFOLLOW_LINKS` when reopening.
- Check owner and file type before processing.
- Never rely on filename to establish ownership.
- Never store sensitive data if the directory cannot be controlled.

A `0600` file inside a world-writable directory protects contents from direct reading, yet an attacker can still cause denial of service by deleting or replacing the entry if directory permissions allow it. For critical data, switch to a private staging directory.

## 25. Observability and Auditing

Track:

- Number of active temp files.
- Age of oldest unpublished temp file.
- Cleanup success/failure counts.
- Count of unsupported permission attribute errors.
- Count of ACL or permission verification failures.
- Atomic move failures.
- Quarantined files due to unknown owner/metadata.
- Staging space usage and quota.

Audit events should record operation ID, service identity, directory, action, outcome, and timestamp. Avoid logging payloads, secrets, or filenames containing personal data.

## 26. Security Testing

Tests should cover:

1. POSIX temp file created with mode `0600` from the start.
2. Staging directory created with mode `0700`.
3. Other users/groups cannot read temp contents per policy.
4. When a provider lacks POSIX attribute support, the operation fails closed.
5. No check-then-create race when the name already exists.
6. Symbolic link candidates are not followed when reopening.
7. Attackers cannot swap entries in a protected staging directory.
8. ACL inheritance on Windows/target providers matches policy.
9. Temp file has final permissions prior to atomic publish.
10. `AtomicMoveNotSupportedException` is handled properly.
11. Crashes between create/write/force/publish leave artifacts identifiable by recovery.
12. Cleanup does not delete files belonging to active writers.
13. Cleanup failures do not mask the original write error.
14. Quota or disk-full does not cause publishing a half-written file.
15. Logs/audits do not contain payloads or secrets.

Permission tests must run under distinct identities. Tests executed solely as the user that created the file do not prove other users cannot read or replace it.

## 27. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Create file then `chmod` later | Leaves an overly permissive window | Pass `FileAttribute` at creation time |
| Treat shared temp directory as trusted | Other users can list or replace entries | Private staging directory |
| Check `exists` then create | TOCTOU race | `createTempFile` or `CREATE_NEW` |
| Derive names from user input | Path traversal or data leakage | Random names and separate metadata |
| Assume all providers support POSIX | Runtime errors or missed protection | Check attribute view and fail closed |
| Check only file permissions | Directory still permits replacing/deleting entries | Protect the directory as well |
| Reopen paths in untrusted namespaces | May follow symlinks or hit swapped files | `NOFOLLOW_LINKS` and `SecureDirectoryStream` when supported |
| Publish before setting final permissions | File appears with wrong permissions | Prepare permissions before moving |
| Delete all `.tmp` files at startup | Deletes files in use by active writers | Recovery lock, owner, and transaction metadata |
| Trust `delete` as secure physical erasure | Bytes may remain in snapshots/SSDs/backups | Separate retention and secure-erasure policies |

## 28. Implementation Checklist

- [ ] Identify principals needing read/write access and whether data is sensitive.
- [ ] Use a service-controlled staging directory.
- [ ] Create directories with appropriate least-privilege permissions.
- [ ] Create temp files via `createTempFile` or `CREATE_NEW`.
- [ ] Pass permission `FileAttribute` at creation time if supported by the provider.
- [ ] Use `0600` for private files and `0700` for staging directories on POSIX where appropriate.
- [ ] Check POSIX/ACL views on the actual filesystem.
- [ ] Fail closed if mandatory permission policies cannot be satisfied.
- [ ] Never use user data directly in path names.
- [ ] Use `NOFOLLOW_LINKS` and protect directories against entry replacement.
- [ ] Write, verify checksum, and force before publishing.
- [ ] Set final permissions before atomic move.
- [ ] Verify `ATOMIC_MOVE` and same-filesystem placement.
- [ ] Implement cleanup with coordination locks and idempotency.
- [ ] Protect backups, quarantine, and logs like primary data.

## 29. Self-Check Questions

1. Why does setting permissions after creation fail to eliminate the race window?
2. What do POSIX modes `0600` and `0700` mean for files and directories?
3. Why can directory permissions allow deleting a file even if the file is not writable?
4. How does `createTempFile` differ from check-then-create?
5. When should `FileAttribute` be passed during the creation call?
6. Why cannot POSIX permissions be assumed available on every provider?
7. How does ACL inheritance affect newly created temp files?
8. What risks does `NOFOLLOW_LINKS` reduce, and what does it not solve?
9. Why should final permissions be prepared prior to atomic publish?
10. What should recovery do with leftover crash temp files whose owner cannot be identified?

Temporary files must be protected from the moment of creation, throughout writing, and until publication or cleanup. Use exclusively generated names, a service-controlled staging directory, and atomic permissions via `FileAttribute` when supported by the provider. Check POSIX/ACLs on the actual filesystem, avoid symlinks and TOCTOU, prepare final permissions before atomic move, and clean up files per the recovery protocol. If minimum permissions cannot be guaranteed, do not proceed with sensitive data under unverified default permissions.
