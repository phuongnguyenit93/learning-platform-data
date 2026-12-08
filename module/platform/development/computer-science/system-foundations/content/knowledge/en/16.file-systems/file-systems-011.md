# Atomic Rename, File fsync, Directory fsync, and Safe File Publishing

In the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, learners study how components of a computer system coordinate to ensure performance, synchronization, and reliability. In the **File Systems** chapter, this lesson focuses on a common scenario: a program creates or updates a file that other processes may read concurrently, such as configuration files, indexes, manifests, or checkpoints.

If a program overwrites an in-use file directly, a reading process may see partially written new content. If a program merely renames a temporary file without synchronizing data and the directory, the new name may appear while the system is running yet the change is not durably saved across a power failure. To publish a file safely, three mechanisms must be combined: **atomic rename**, **file fsync**, and **directory fsync**.

This article describes common behavior on POSIX file systems, especially Linux. Some durability details depend on the operating system, file system, storage device, and deployment configuration.

## 1. The problem with updating an in-use file directly

Suppose a service reads configuration from `settings.json`. A deployment process needs to replace the configuration content. The naive approach is opening the old file for writing, erasing the old content, and writing the new content.

This creates a window during which the file can be empty or contain only partial data. If another process reads at that moment, it may receive incomplete data, syntax errors, or invalid configuration state. If the writing process stops mid-way, the old file has already been destroyed while the new file is unfinished.

A better solution is to build the complete content in a temporary file and then replace the target name with a rename operation. Readers that opened the file before the rename can continue reading the old version; readers that open after the rename will see the new version. Thus, readers do not observe a half-written file.

However, to understand the solution fully, two properties must be distinguished:

- **Atomicity:** a filename change is observed as an all-or-nothing operation in the namespace. Readers do not see an intermediate state created by the rename operation.
- **Durability:** once an operation is confirmed successful, the data and name change survive when the system restarts after a failure.

Atomic rename protects how running processes observe the filename. It does not by itself guarantee that the content and new name have been durably saved on the device.

## 2. How does atomic rename work?

On POSIX, the **`rename`** system call changes an entry in a directory: an old name is changed to a new name, or the target name is replaced by the renamed entry. When source and target reside on the same file system, the `rename` operation is performed atomically with respect to processes observing the namespace.

For example, a program can create a new file named `settings.json.tmp`, write the complete content, and then rename it to `settings.json`. If the target file already exists and replacement is supported by the file system, readers will see the name `settings.json` point to either the old version or the new version. They do not see contents being copied piecemeal into the target name.

### What is guaranteed?

Atomic rename has several important consequences:

- Processes looking up the filename during `rename` do not see a state where the rename is only half done.
- When replacing an existing target file, the target name is switched to the new entry as an atomic operation within the scope of the file system.
- A process that already opened the old file can continue reading through its file descriptor. The file descriptor references the open file object; it does not automatically switch to the new version just because the name in the directory changed.
- A process opening the target name after `rename` completes will receive the new version.

The third point explains why some services do not see changes immediately: they keep an already-open file descriptor. To reload configuration, the service must reopen the filename or have an appropriate change-detection mechanism.

### Same-file-system requirement

Atomicity of `rename` normally requires the source and destination to reside on the same file system. Placing the temporary file in the same directory as the target file is a simple way to satisfy this condition.

If source and destination are on two different file systems, `rename` usually fails with `EXDEV`. The program could copy the data to the destination file system and delete the source, yet a copy-and-delete workflow lacks equivalent atomicity. Readers may see the target file mid-copy.

Even when using two different directories on the same file system, check specific operating system conditions and entry types. For normal file-publishing workflows, using one directory for both the temporary file and the target name simplifies synchronization.

### Rename is not synonymous with durable storage

After `rename` returns successfully, running processes can observe the new name. However, if the system loses power immediately afterward, the directory change may not yet be durably written. Upon restart, the file system may recover the old name state or another state depending on the file system and when data was synchronized.

Therefore, `rename` solves atomic publication while the system is running. To build a crash-resilient workflow, the program must also synchronize file content and directory entries.

## 3. File fsync: making file content and metadata durable

When a program calls `write`, data is typically moved into a library buffer or OS cache before being written down to the storage device. A successful `write` return usually only indicates the system accepted those bytes; it does not assert that the data resides on durable storage media.

On POSIX, **`fsync(file_descriptor)`** requests synchronizing modified data and necessary metadata of the file down to the storage device according to the operating system's contract. For example, file size is metadata needed to read the newly written data. The call returns success only after the operating system completes the synchronization request according to platform rules.

In Python, a file object may still hold data in library-level buffers. Therefore, before calling `os.fsync`, call `flush` to transfer data from Python's buffer to the operating system.

~~~python
stream.write(content)
stream.flush()
os.fsync(stream.fileno())
~~~

These three operations have distinct roles:

| Operation | Role |
|---|---|
| `write` | Writes data through the program's interface |
| `flush` | Pushes data in library buffers down to the operating system |
| `fsync` | Requests the operating system to sync file data and metadata to durable storage |

Closing a file is a file descriptor lifecycle step and can report remaining write errors, yet `close` should not be treated as a substitute guarantee for `fsync` when the application needs crash durability.

### fsync and fdatasync

Many POSIX systems provide **`fdatasync`**, a call focused on synchronizing data and metadata needed to retrieve that data, while potentially skipping certain metadata that does not affect content readability. **`fsync`** requests synchronizing file data and metadata more completely.

For publishing a new file, `fsync` is the straightforward and commonly used choice because the program wants to ensure the new version's content and necessary metadata are written before publishing the filename. If optimizing with `fdatasync`, understand the platform contract and which metadata is guaranteed.

### Metadata must be set before synchronizing

If the new file needs specific permissions, owner, ACLs, or extended attributes, the program should set those attributes before the final `fsync` of the file. That way, the content and metadata the application intends to publish are synchronized together before renaming.

For example, a temporary file created by an API may have default permissions restricted to the owner only. If the final version needs read permission for a service group, the program must set the appropriate permissions before publishing. Changing metadata after `rename` introduces an extra change needing synchronization and can expose a window with incorrect permissions.

## 4. Directory fsync: making filename changes durable

A directory is also a file system object. The logical content of a directory is the set of entries mapping names to file objects or subdirectories. When a program creates, deletes, or renames an entry, the directory's metadata/content changes.

**`fsync` on a directory file descriptor** asks the operating system to synchronize changes related to that directory according to platform support. On Linux, programs typically open the directory using `open` with `O_RDONLY` and `O_DIRECTORY`, then call `fsync` on the resulting descriptor.

Conceptual example:

~~~c
int dir_fd = open("/srv/app/config", O_RDONLY | O_DIRECTORY);
if (dir_fd == -1) {
    /* Handle directory open error */
}

/* Perform file rename inside this directory. */

if (fsync(dir_fd) == -1) {
    /* Name change is not confirmed durable. */
}

close(dir_fd);
~~~

Syncing the file descriptor of the file and syncing the file descriptor of the directory protect two different kinds of state:

- **File `fsync`:** ensures the file object's content and metadata are synchronized.
- **Directory `fsync`:** ensures entry changes, such as the new name after `rename`, are synchronized.

If you only `fsync` the new file, the inode's content may be durable while the new name entry is not yet confirmed durable. If you only `fsync` the directory, the new entry may be saved while the file data is not yet fully synchronized. A safe publishing workflow needs both, in the proper order.

### Sync one directory or two?

If the temporary file and the target name reside in the same directory, only that directory's descriptor needs to be synced after `rename`.

If `rename` moves an entry from a source directory to a different destination directory while still on the same file system, both directories change: the entry is removed from the source directory and added to the destination directory. To request durability for both changes, the program must `fsync` both the source directory and the destination directory after `rename`.

Directory `fsync` may not be supported identically on every operating system or file system type. Some platforms can return an error when calling `fsync` on a directory descriptor. Programs need to verify the support contract of the deployment environment rather than ignoring this error.

## 5. Safe file-publishing workflow

A common workflow to replace a file is creating a temporary file in the same directory, writing data, syncing the file, renaming the temporary file to the target name, and finally syncing the directory.

1. **Create a temporary file in the target directory.** Use a unique name and exclusive creation to avoid name collisions with other processes. The temporary file resides on the same file system as the target name.
2. **Write all content.** Handle short writes or mid-way errors. Set required permissions, owner, and metadata before publishing.
3. **Sync the temporary file.** Call `fsync` on the file descriptor after flushing library buffers to the operating system. Check the return error.
4. **Atomic rename.** Use `rename` or an equivalent API to replace the target name with the completed file.
5. **Sync the parent directory.** Call `fsync` on the descriptor of the directory containing the changed entry to request durable storage of the newly published name.

Order matters. If you rename before syncing the file, readers may see the new name while the contents have not yet been requested to sync. If you skip syncing the directory, the new name may not survive a system crash.

### Python example on Linux

The following example illustrates replacing a file in the same directory. It uses `tempfile` to create a unique temporary file, `os.fsync` to synchronize content and metadata, `os.replace` to replace the target entry, and then syncs the parent directory.

~~~python
import os
import tempfile

def publish_atomically(path, content, mode=0o644):
    path = os.path.abspath(path)
    directory = os.path.dirname(path)
    target_name = os.path.basename(path)

    dir_fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
    tmp_fd = None
    tmp_name = None

    try:
        tmp_fd, tmp_path = tempfile.mkstemp(
            prefix=".publish-",
            dir=directory
        )
        tmp_name = os.path.basename(tmp_path)

        stream = os.fdopen(tmp_fd, "wb")
        tmp_fd = None  # stream is responsible for closing the descriptor

        with stream:
            stream.write(content)
            stream.flush()
            os.fchmod(stream.fileno(), mode)
            os.fsync(stream.fileno())

        os.replace(
            tmp_name,
            target_name,
            src_dir_fd=dir_fd,
            dst_dir_fd=dir_fd
        )

        os.fsync(dir_fd)

    finally:
        if tmp_fd is not None:
            os.close(tmp_fd)

        if tmp_name is not None:
            try:
                os.unlink(tmp_name, dir_fd=dir_fd)
            except FileNotFoundError:
                pass

        os.close(dir_fd)
~~~

In this example:

- **`mkstemp`** creates and opens a temporary file with a unique name in the specified directory.
- **`flush`** pushes data from Python's buffer down to the operating system.
- **`fchmod`** sets the file's permissions prior to synchronization and publication.
- **`fsync(stream.fileno())`** requests syncing the temporary file's content and metadata.
- **`os.replace`** replaces the target entry with the temporary file entry. Both names are operated on relative to the same directory descriptor.
- **`fsync(dir_fd)`** requests syncing directory changes after the rename.
- The `finally` block closes descriptors and deletes the temporary file if the workflow stops before `rename` completes. If `rename` succeeded, the temporary name no longer exists, so the unlink is skipped.

This example targets Unix/Linux environments supporting directory descriptors and directory `fsync`. In production programs, add business-appropriate error handling, input validation, preservation of ACLs/ownership/xattrs if needed, and decide how to report status if directory `fsync` fails.

One point to note: if `os.replace` succeeded yet directory `fsync` returns an error, the new version may already be visible to other processes. The program cannot assume the operation never happened or automatically roll back to the old version. Durability status is uncertain at that point; the application must report an uncertain state, log the error, and have an inspection or recovery strategy.

## 6. What happens if the system crashes mid-workflow?

A safe workflow must consider when power loss or a kernel crash can occur. The following table describes observable states after restart. Exact outcomes still depend on the file system and storage device, yet synchronization milestones help determine what was requested to be stored durably.

| Crash timing | Meaning for the target file |
|---|---|
| Before finishing writing the temporary file | The temporary file may lack data or not exist; the old target name has not been replaced |
| After temporary file `fsync`, before `rename` | Temporary file contents have been requested to sync; the old target name is preserved. The temporary file may remain to be cleaned up |
| After `rename`, before directory `fsync` | Running processes observed the new name, yet the entry change was not confirmed durable; after a crash it may be lost or revert to the previous state depending on the file system |
| After successful directory `fsync` | File content was synced before `rename` and the entry change was requested to sync; this is the publication point with durability commitment per platform contract |

The difference between the last two milestones is crucial. After `rename`, running readers can see the new version. Only after directory `fsync` succeeds does the program have grounds to consider the publication of the new name durably synchronized according to OS and file system rules.

### When fsync returns an error

Do not ignore errors from `fsync`. An error can indicate that data was not synchronized as requested, the storage device encountered a problem, or the file system does not support the operation.

How to handle depends on timing:

- If temporary file `fsync` fails before `rename`, do not publish that file. Close and delete the temporary file if possible; keep the old target name intact.
- If `rename` fails, check the cause. For example, `EXDEV` indicates source and destination reside on different file systems; the program needs to relocate the temporary file.
- If directory `fsync` fails after `rename`, the new name may already have been published in system memory. Do not claim the update is durable. Record an uncertain state and perform an appropriate recovery procedure.

Not every error can be fixed by blindly retrying. If the device reports an I/O error, retrying may keep failing; the application should transition system state to a mode requiring inspection or recovery.

## 7. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Writing directly to an in-use file | Readers may get empty or partial content | Write a complete temporary file then `rename` |
| Creating the temporary file on another file system | `rename` can fail with `EXDEV`; copy-replace is not atomic | Create the temporary file in the target directory |
| Calling only `flush` or `close` | Data may only have moved into OS cache | Call `fsync` when durability is required |
| Syncing only the file and skipping the directory | Content may be durable, yet the new entry is not confirmed durable | `fsync` the parent directory after `rename` |
| Syncing only the directory and skipping the file | New name may be saved, yet file data is not fully synced | `fsync` the file before `rename` |
| Calling `rename` first and `fsync` on the file afterward | New name is published before content sync is requested | `fsync` the file before `rename` |
| Ignoring `fsync` errors | Application reports success despite unconfirmed durability | Check and handle all sync errors |
| Using a fixed temporary filename | Two writers can collide or delete each other's file | Use a unique name and exclusive creation |
| Assuming `rename` resolves all concurrent updates | Two writers can still overwrite each other's result | Use locks, versions, or conflict checks |

### Atomicity does not resolve conflicts among multiple writers

Suppose two processes both read configuration version 10, and each builds a new version. Process A publishes version 11A; then process B publishes version 11B. Each `rename` is atomic, yet the final result retains only B's version. A's change was overwritten.

To avoid lost updates, the application must have writer coordination, such as file locks, a single writer process, version numbers, or checking the current version before publishing. Atomic `rename` only protects switching one filename entry.

### A single rename does not form a multi-file transaction

If an application release consists of three files that must be updated together, renaming each file individually does not create an atomic transaction for all three. Readers may see two new files and one old file.

A common design is to write each version into a separate directory, sync the required files and directories, and then update a single reference entry such as `current` or `manifest` to point to the completed version. The final publication point becomes one single name change. This design still requires determining the exact `fsync` ordering for the files, subdirectories, and parent directory.

## 8. Limits of durability guarantees

`fsync` is a synchronization request through the operating system, yet the final outcome still depends on the entire storage path:

- The file system must properly implement synchronization and metadata handling contracts.
- Storage controllers, drives, or flash devices must execute flush/barrier commands as promised.
- Virtualization layers, RAID, write caches, or network devices must not acknowledge completion before data is genuinely durable per contract.
- Network file systems can have different semantics from local file systems; check protocol and server documentation.
- Some platforms do not support directory `fsync` or provide different guarantees. Do not carry Linux assumptions wholesale to every operating system.

Durability is also not synonymous with immunity to all forms of data loss. `fsync` does not replace backups, replication, checksum verification, or application recovery mechanisms. It helps instruct the system to store data and namespace changes in the required order.

## 9. When should safe file publishing be used?

The temporary file, `fsync`, and `rename` pattern is useful whenever a complete version needs to appear under a stable name:

- **Configuration files:** services read only the old or new configuration, avoiding half-written content.
- **Deployment manifests:** a new manifest is published only after all resources it references are ready.
- **Checkpoints:** compute processes write complete state and publish a checkpoint for crash recovery.
- **Indexes or metadata:** a new index is built in a temporary location and then replaces the active one.
- **Processed output files:** consumers see the result only when the program has finished writing all content.

In all cases, clearly define what needs protection: readers never seeing partial data, data surviving crashes, multiple writers not overwriting each other, or a multi-file group being published together. Each requirement calls for a corresponding mechanism.

Atomic rename provides a clean transition point in the namespace. File `fsync` protects the content and metadata of the new version; directory `fsync` protects the entry publishing that version. Combined in the right order, these three mechanisms form the foundation for reliable file updates on file systems supporting those semantics.
