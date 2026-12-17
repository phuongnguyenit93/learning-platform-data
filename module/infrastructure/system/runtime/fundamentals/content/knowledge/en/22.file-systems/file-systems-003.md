# Opening, Creating, Reading, Writing, Renaming, and Closing Files

> **Chapter:** File Systems
> **Scope:** Program and software runtime in general, independent of programming language. This lesson describes how programs work with files through the operating system and runtime: from paths, opening or creating, obtaining a handle, reading/writing data, renaming, and ending usage. Specific API names vary across platforms, but concepts of resources, state, errors, and durability apply broadly.

## 1. Why do programs need to operate on files?

Files provide a way to store named data on storage systems so programs can use it across runs or share it with other processes. A program may read configuration, load documents, write logs, save results, build caches, or update business data.

A file operation typically passes through several layers:

- The program determines the file name or path.
- The runtime validates parameters and calls operating system APIs.
- The operating system resolves the path, checks permissions, and creates or locates the file object.
- The operating system returns a handle or descriptor for the program to operate on.
- Read/write calls use that handle.
- The program flushes data when needed, then closes the handle.

Renaming is typically an operation on the file system namespace: it changes the name bound to a file object without necessarily opening the file content and rewriting all data.

After this lesson, you should be able to:

1. Distinguish paths, file objects, and handles/descriptors.
2. Choose an open or create mode suited to the goal.
3. Understand that read/write can complete partially and require looping.
4. Distinguish program buffers, operating system buffers, and device durability.
5. Explain renaming, file replacement, and the limits of atomicity.
6. Close resources properly and handle errors across the full lifecycle.
7. Recognize risks when multiple processes operate concurrently or when paths are untrusted.

## 2. Basic concepts of file systems

A **file system** organizes stored data into objects and namespaces so programs can locate, create, read, write, rename, or delete them. A typical file has content, metadata, and one or more bound names depending on the system.

Concepts to distinguish:

| Concept | Meaning |
|---|---|
| Path | Name used to locate an object in a namespace |
| File object | Object managed by the operating system, having content and metadata |
| Handle / descriptor | Open reference used by a process to perform operations |
| Offset / position | Current or specified position within file content |
| Metadata | Size, permissions, timestamps, type, identifier, and other attributes |
| Directory | Namespace containing named entries |

A path and a handle are not the same. A path is how you find an object; a handle is active open access to an object already resolved by the operating system. Once opened, certain name or directory changes may not invalidate an open handle.

## 3. Paths, file objects, and handles

Suppose a program opens a file by path:

~~~text
path = "/data/report.bin"
handle = open(path, READ)
~~~

The operating system resolves the path in the current namespace, checks permissions, and returns a handle if successful. Subsequent reads typically use the handle without re-resolving the path for each read.

### 3.1. One object can have multiple paths

On some systems, multiple names can link to the same file object, such as hard links. A symbolic link is a named entry pointing to another path. Therefore, two different paths can lead to the same object, and a path can change meaning when the namespace changes.

### 3.2. Handles are lifecycle-bound resources

A handle is usually tied to process or runtime resources. It may consume descriptor slots, kernel objects, buffers, and access state. If a program opens files without closing them, resources can accumulate and eventually exhaust handle limits.

### 3.3. Closing a handle does not necessarily delete the file

Closing ends an open access session. It does not equate to deleting content or removing the file name from the directory. The file usually continues to exist after the handle closes, unless the program performs a separate delete operation or the system has specific semantics.

## 4. File operation lifecycle

A common lifecycle:

~~~mermaid
stateDiagram-v2
    [*] --> PathKnown
    PathKnown --> Opening
    Opening --> Open: Success
    Opening --> Failed: Error
    Open --> Reading
    Open --> Writing
    Reading --> Open: Read complete / continue
    Writing --> Open: Write complete / continue
    Open --> Flushing: Need data sync
    Flushing --> Open: Complete
    Open --> Closing
    Closing --> Closed
    Failed --> Closed: Clean up resources if any
    Closed --> [*]
~~~

This is a conceptual model. A program may open in read-only, write-only, or read/write mode; it may flush multiple times; and some operations may fail before a handle is created.

### 4.1. Steps and responsibilities

| Step | Program Responsibility | OS / Runtime Responsibility |
|---|---|---|
| Prepare path | Specify intended file | Provide namespace and resolution rules |
| Open/create | Choose permissions and mode | Check permissions, sharing, and create handle |
| Read/write | Allocate buffer and handle results | Perform access according to API |
| Flush/sync | Choose required durability level | Push data according to platform semantics |
| Rename | Choose target name and handle conflicts | Update namespace according to system rules |
| Close | Finish usage and check errors | Release handle state |

## 5. Opening a file (open)

Open asks the operating system to open a file object given a path and access rights/modes. On success, the program receives a handle or descriptor to use for subsequent operations.

Common options:

- Read: read-only access to content.
- Write: write-only access to content.
- Read-write: allows both reading and writing.
- Append: write at the end of the file per API semantics.
- Shared or exclusive access: controls whether other processes can share the handle.
- Synchronous or asynchronous mode: affects how operations wait for completion.

Option names and mode combinations depend on the platform. One API may separate access rights from creation disposition; another may combine them in one parameter.

### 5.1. Open does not necessarily create a file

An open operation may only open an existing file. If the file does not exist, it can fail. To create a file, the program must choose a creation mode or call an appropriate create operation.

### 5.2. Access rights and sharing rights

Access rights describe whether the program wants to read, write, or manipulate metadata. Sharing rights describe whether other processes can open the same file while the current handle exists. These two concepts are distinct.

A system may allow multiple readers, restrict writers, or use separate locking mechanisms. Do not assume that successfully opening a file means the program has exclusive write access.

### 5.3. Initial read/write position

When opening a file, the current position usually starts at the beginning of the file, though append mode or specific APIs can alter this behavior. Some APIs allow reading/writing at explicit offsets without using a shared file position.

## 6. Creating a file (create) and creation modes

Creating a file adds a new entry to the namespace and initializes the corresponding storage object. Some APIs perform creation via open with a creation disposition; others provide a separate operation.

Common modes:

| Mode | General Behavior | When to Use |
|---|---|---|
| Create new / exclusive create | Create only if name does not exist; fail if it already exists | Create a new file without overwriting existing data |
| Create or open | Open if it exists, create if missing | State or configuration files that need to exist |
| Truncate or create | Create if missing; if it exists, clear content | Rewrite entire content from the start |
| Open existing | Open only an already existing object | Read or update an existing file |
| Append or create | Open to add at the end or create new | Logs or append-style data |

The names above describe general ideas. Consult API documentation for exact behavior when the target exists, when symbolic links appear, and when multiple processes create concurrently.

### 6.1. Exclusive create prevents accidental overwrites

If a program needs a unique new name, checking that the path does not exist and then creating it in two separate steps has a race condition: another process may create the file between the two steps. Exclusive create instructs the operating system to check and create as one coordinated operation, avoiding that scenario per platform semantics.

### 6.2. Truncate is a destructive operation on existing content

Truncate sets the file size to 0 or a specified size. If a program opens a file in truncate mode before ensuring new data is ready, a later error can leave the old content lost while the new content is incomplete.

For critical data, consider writing to a temporary file and then replacing via rename using an appropriate workflow.

## 7. Reading a file (read)

Read transfers a quantity of data from the file into a program-supplied buffer or runtime-managed buffer. The API typically takes a handle, a buffer, the number of bytes to read, and optionally an offset.

Conceptual example:

~~~text
handle = open(path, READ)
buffer = allocate_buffer(4096)
count = read(handle, buffer, 4096)
process(buffer[0:count])
close(handle)
~~~

The read result usually indicates how many bytes were actually read. Do not assume a single call always fills the buffer.

### 7.1. Partial read

A single read may return fewer bytes than requested due to available data, API limits, device state, or characteristics of the handle type. Even for regular files, reading may require multiple calls to obtain all desired data.

If a program needs to read exactly N bytes, it must loop until N bytes are read or EOF/error occurs:

~~~text
total = 0
while total < N:
    count = read(handle, buffer[total:N])
    if count == 0:
        handle_EOF_or_early_termination()
    total = total + count
~~~

This is pseudocode. An API may signal EOF with a byte count of 0, a dedicated status code, or an exception; follow the specific contract.

### 7.2. End of file (EOF)

EOF indicates there are no more bytes to read at the current position given the file/stream state. EOF is not necessarily an error. A read returning the final bytes may not simultaneously report EOF; the subsequent read confirms reaching the end.

### 7.3. Files can change during reads

If another process writes, truncates, or replaces the file while the program reads, the outcome depends on sharing mechanisms, locks, and system semantics. Do not assume a long read sequence automatically receives a consistent snapshot without corresponding guarantees.

## 8. Writing a file (write)

Write transfers data from a program or runtime buffer to the file via a handle. The API typically returns the number of bytes accepted or a status code.

~~~text
handle = open(path, WRITE)
count = write(handle, data, data_length)
close(handle)
~~~

A successful write does not necessarily mean data is durable on the storage device. It may only have been copied into a runtime buffer or operating system cache.

### 8.1. Partial write

A single write may accept fewer bytes than requested. The program must check the returned byte count and continue from the unwritten portion if the API contract requires it.

~~~text
total = 0
while total < data_length:
    count = write(handle, data[total:data_length])
    if count <= 0:
        handle_error_or_no_progress()
    total = total + count
~~~

Do not loop infinitely if write repeatedly returns 0 or a transient error. Distinguish retryable errors, wait states, and unrecoverable errors.

### 8.2. Append and multiple writers

Append mode usually requests writing at the end of the file per system semantics. However, do not infer that any large write sequence from multiple processes automatically becomes an uninterleaved record. The degree of atomicity depends on file type, API, write size, and operating system.

If multiple writers need consistent records, you may need locks, a dedicated single writer, a record format with length/checksum, or an append protocol designed for the platform.

## 9. File offset and random access

The file offset is the position used by the next read/write operation. Some APIs maintain a current offset on the handle; others allow specifying an explicit offset per operation.

Example:

~~~text
seek(handle, 1024)
count = read(handle, buffer, 256)
~~~

Seek changes the current position in a shared-offset model. Positional read/write with explicit offsets can be useful when multiple workers access different regions without contending on a shared position.

### 9.1. Shared offsets can cause races

If multiple threads use the same handle with a shared file position, one thread can alter the offset while another thread is preparing to read. The outcome depends on API semantics and synchronization. Solutions include using separate handles, positioned I/O operations, or locking around the seek/read pair.

### 9.2. File size and offset

Writing at an offset past the end of the file can create a sparse region or be handled according to platform rules. Truncate changes file size, though it does not necessarily alter all open handles identically on every system. Verify exact behavior if multiple processes access the file concurrently.

## 10. Files are bytes; encoding is a data-layer convention

At the system layer, file content is typically read/written as a sequence of bytes. Text is an interpretation of bytes according to an encoding such as UTF-8 or another encoding.

For example, when writing text:

1. Convert characters into bytes using the chosen encoding.
2. Write all bytes, handling partial writes.
3. When reading, collect bytes and decode using the same encoding.

Do not assume one read corresponds to one character or one line. A multi-byte encoded character can span reads; a read can end mid-character or mid-record.

### 10.1. Text mode and binary mode

Some runtimes distinguish text mode and binary mode. Text mode may translate newlines or encodings per platform; binary mode preserves bytes with fewer transformations. Specific APIs may provide text reader/writer layers above a byte stream.

When binary formats, hashes, checksums, or exact byte-level protocols are required, control transformations and use the appropriate mode.

## 11. Buffering, flush, and durability

Data can pass through several layers before becoming truly durable:

~~~mermaid
flowchart TD
    A[Application buffer] --> B[Runtime or library buffer]
    B --> C[Operating system page cache]
    C --> D[Controller / storage device]
    D --> E[Persistent storage medium]
~~~

These layers help batch many small writes into more efficient operations. However, they also mean write completion does not guarantee data is durably persisted.

### 11.1. Flush

Flush typically instructs an application or runtime buffer layer to push held data down to the next layer. Flush can deliver data to the operating system without guaranteeing the data is safely on the storage medium.

### 11.2. Sync or durable flush

Some systems provide operations to synchronize file data and metadata to the storage device under specific guarantee levels. It may be necessary to sync content, size, metadata, and the directory containing the name entry after creation or rename.

API names and guarantees vary by operating system, filesystem, driver, and device. Devices can have their own write caches; consult platform documentation and actual durability requirements.

### 11.3. Flush does not replace close

Flush pushes data across a buffer boundary per contract. Close terminates the handle and may flush certain buffers automatically, but close should not be relied upon to replace explicit durability requirements. For critical data, call the appropriate sync operation and check for errors.

## 12. Renaming a file (rename)

Rename alters a name entry in the file system namespace. The operation typically takes a source path and a destination path, asking the operating system to rename or move the entry per platform rules.

~~~text
rename("/data/report.tmp", "/data/report.bin")
~~~

Rename usually does not need to read and rewrite the entire file content. Within the same filesystem, the operating system can update namespace metadata so the new name points to the existing object.

### 12.1. Target already exists

Behavior when the destination path already exists depends on the API and operating system:

- Some APIs reject it and return an error.
- Some APIs allow replacing the destination.
- Some APIs provide dedicated flags to control replacement.
- Certain object types or filesystem types have special restrictions.

Programs must explicitly decide whether overwriting is permitted. Do not assume every rename replaces the target or every rename fails if the target exists.

### 12.2. Rename within the same filesystem vs. across filesystems

Renaming within the same filesystem can typically be performed as a fast namespace change. If the source and destination reside on different filesystems or volumes, the API may reject it because native rename cannot cross that boundary.

Some libraries offer a high-level move operation: if rename cannot be done, they may copy data to the destination and delete the source. In that case, the operation no longer has the same atomicity, timing, or recovery characteristics as an intra-filesystem rename.

### 12.3. Open handles and file names

On some systems, an open handle continues accessing the object even if its name is changed. On other systems, sharing or delete/rename rules may prevent the operation while handles remain open. Consult specific semantics rather than generalizing from one platform.

## 13. Atomic rename and safe replacement

Within the same filesystem, a rename supported as an atomic operation typically lets observers see either the old name or the new name, rather than an intermediate state where the destination file contains half the content. This is the basis of the write-temp-then-replace pattern.

~~~mermaid
flowchart TD
    A[Write new content to temp] --> B[Verify write complete]
    B --> C[Flush and sync temp if needed]
    C --> D[Rename temp to main name]
    D --> E[Sync directory if durability required]
    E --> F[Close handle and finish]
~~~

Conceptual workflow:

1. Create a temporary file on the same filesystem as the destination file.
2. Write the complete new content and handle partial writes.
3. Flush and sync content if surviving power loss is required.
4. Rename the temporary file to the main name using an API with appropriate replace semantics.
5. If crash survival is needed, sync directory metadata per platform requirements.
6. Close handles and handle any errors.

### 13.1. Atomic visibility does not equal durability

Atomic rename can protect how observers see namespace changes, but it does not itself guarantee new content is durable across power loss. Durability requires syncing data and metadata per the filesystem/OS contract.

### 13.2. Temporary files must be on the right filesystem

If the temporary file is on another filesystem, rename may fail or a library may fall back to copy-and-delete. To leverage rename atomicity, create the temporary file on the same filesystem and verify the replace API.

### 13.3. Rename does not resolve logical conflicts

Two processes updating the same file can still overwrite each other's results without locks, version checks, or coordination protocols. Atomic rename only addresses part of the consistency of name replacement; it does not provide a full business transaction.

## 14. Closing a file (close)

Close ends use of the handle and instructs the runtime/operating system to release the corresponding resource state.

~~~text
handle = open(path, READ)
try:
    process(read_all(handle))
finally:
    close(handle)
~~~

The example uses finally to illustrate cleanup regardless of whether execution succeeds or raises an error. Many runtimes provide equivalents such as scope guards, defer, or resource managers.

### 14.1. Close can report errors

Some write errors may only be detected when buffers are flushed or during close. Therefore, closing a write handle can return an error. For critical data, programs must check the result of close instead of ignoring it.

### 14.2. Do not double-close or use after close

After a successful close, the handle is no longer valid by contract. Reusing it can cause errors; if the system reuses descriptor numbers, a stale handle risks accidentally referencing a newly opened resource. Set the handle to an invalid state after closing and avoid double close.

### 14.3. Close does not equal delete

Close releases the access session. Deleting a file is a separate namespace operation. On some systems, deleting a name while handles are open may be permitted and content is only reclaimed when no references remain; other systems have different sharing rules.

## 15. Error handling across the file lifecycle

File operations can fail at multiple stages:

| Stage | Error Examples | Handling |
|---|---|---|
| Path resolution | Not found, invalid path component | Validate input and report appropriate error |
| Open/create | Insufficient permissions, sharing conflict, out of handles | Identify cause; retry only if transient |
| Read | Device error, file modified, EOF | Distinguish EOF from error; decide whether continuation is possible |
| Write | Out of space, quota, device error, partial write | Track written byte count; avoid infinite loops |
| Flush/sync | Device or filesystem error | Do not claim data is durable |
| Rename | Target exists, different volume, permission denied | Check semantics and recover |
| Close | Flush or release error | Record error; do not ignore for critical data |

### 15.1. Errors after partial writes

If a write fails after part of the data has been accepted, the file may contain incomplete content. The program must know how many bytes were written and decide whether to resume, truncate, delete the temporary file, or recover from a checkpoint.

### 15.2. Conditional retries

A transient error may allow retrying after backoff. However, retrying a non-idempotent operation can duplicate data or create extra files. Determine whether the operation can be safely repeated, has an idempotency key, or can verify state after an error.

### 15.3. Preserving the primary error during cleanup

Cleanup itself can fail. If the main operation fails and close also fails, the system needs a policy to preserve both errors or prioritize the primary error while still logging the cleanup error. Do not let a cleanup error silently mask the original root cause.

## 16. Multiple threads or processes operating on the same file

A file can be opened concurrently by multiple threads or processes. Having separate handles does not automatically establish a consistent data protocol.

Common scenarios:

- Two writers writing to the same region or offset.
- A reader reading while a writer truncates or replaces content.
- Two processes concurrently creating or renaming the same path.
- One process closing or deleting a name while another still uses a handle.
- Multiple workers concurrently appending records to a log.

### 16.1. Locks and protection scope

Locks can coordinate processes or threads, but the protection scope must be clear: the whole file, a record, a byte range, or a namespace update step. A lock only works if all participating parties follow the same protocol.

Some systems provide file locks or byte-range locks; others use external locks such as mutexes, database transactions, or lock services. Semantics regarding advisory/mandatory enforcement, process/thread ownership, and release timing vary.

### 16.2. Do not assume large writes are transactions

A write can be partial, interleaved with another writer, or fail partway through. If an uncorrupted record is needed, use an API with suitable atomic guarantees or build a protocol with locks, framing, checksums, and recovery.

### 16.3. Separate handles do not guarantee separate offsets

Some APIs can share file position state across duplicated or inherited handles; others create independent open instances. Check semantics when forking, duplicating handles, or passing descriptors across processes.

## 17. Permissions and file protection attributes

Operating systems can check permissions by user, group, access control list, capabilities, sandbox, or other security policies. Permissions may apply separately to parent directories and file objects.

Permissions commonly relevant:

- Reading content.
- Writing or truncating content.
- Creating new entries in a directory.
- Renaming or deleting entries in a directory.
- Reading or modifying metadata.
- Accessing directories to resolve path components.

### 17.1. File permissions vs. directory permissions

Having permission to write file content does not necessarily grant permission to rename or delete its name. Rename typically depends on permissions on both source and destination directories, along with system policies. Conversely, some systems allow namespace changes even if the file content cannot be opened for writing.

### 17.2. Umask, ACLs, and inherited permissions

Default permissions on file creation can be modified by umask, inherited ACLs, parent directories, or security policies. Programs should not assume the mode passed to an API will always be the final applied permissions.

If a file contains sensitive data, set least-privilege permissions and check inheritance policies on the destination directory.

## 18. Untrusted paths, symlinks, and TOCTOU

If a path comes from a user, request, or external data, the program must treat it as untrusted input requiring validation. A path may contain parent-directory traversal components, cross-platform separators, special characters, or symbolic links leading outside the intended directory.

### 18.1. Path traversal

Path traversal occurs when input is joined to a root directory and path components allow escaping the permitted region.

~~~text
base = "/srv/uploads"
user_path = "../../private/secret"
target = join(base, user_path)
~~~

Simply joining path strings does not ensure target stays inside base. Normalize/resolve per platform semantics, verify component-wise path boundaries, and preferably operate relatively from an open directory handle with symlink-restriction options if supported by the OS.

### 18.2. Symbolic links can change targets

A path component can be a symbolic link. When a program checks a path and opens it later, another process can swap the symlink between the two steps. The initially checked path and the actually opened object can differ.

### 18.3. TOCTOU

Time-of-check to time-of-use (TOCTOU) is a vulnerability occurring when state is checked and then changes before use. Dangerous pattern:

~~~text
if path_exists(target):
    open(target, WRITE)
~~~

Between path_exists and open, another process can modify the namespace. Whenever possible, use OS operations combining check and action in one step, such as exclusive create, open-relative from a directory handle, or appropriate no-follow flags.

### 18.4. Do not trust previously checked metadata

After opening, query metadata from the handle if you need to confirm the actual opened object. Checking a path before open is insufficient to verify that the handle after open still points to the same object.

## 19. Safe file update pattern

When replacing the entire content of an important file, writing directly over the old file can leave partial content if the process fails mid-way. A common pattern is writing to a temporary file and then replacing the main name.

~~~text
temp = create_exclusive(temp_path_in_same_directory)
try:
    write_all(temp, new_content)
    flush(temp)
    sync_file_if_required(temp)
    close_and_check(temp)
    atomic_replace(temp_path, target_path)
    sync_parent_directory_if_required()
catch error:
    close_if_open(temp)
    remove_temp_if_present(temp_path)
    report(error)
~~~

This is pseudocode. Real APIs may require different ordering of close, sync, and rename; follow the exact platform and filesystem contract.

### 19.1. Why write to a temporary file?

- The old file remains intact while the new content is being built.
- Readers can continue seeing the old version until the name swap.
- If the new write fails before rename, the program can delete the temporary file and preserve old data.
- Renaming within the same filesystem can provide an atomic namespace switch point.

### 19.2. Conditions to verify

- The temporary file is created exclusively to avoid name collisions.
- The temporary file resides on the same filesystem as the target file.
- Write loops handle partial writes and errors.
- Permissions, owner, and metadata of the new version are set properly.
- The replace API has the right behavior when the target already exists.
- Durability is requested and executed at the appropriate level.
- Temporary file cleanup does not accidentally delete an entry created by another process.

### 19.3. Atomic replacement is not a multi-file transaction

If a workflow must update multiple related files and metadata, renaming each file does not turn the whole sequence into a single transaction. A crash between steps can still leave a mixed state. You may need a manifest, journal, versioned directory, database, or custom recovery protocol.

## 20. Regular files, streams, and special objects

Not every handle opened via a file API represents a regular file on a storage device.

Object types that can appear in a namespace:

- **Regular file:** has byte content and usually supports offset, seek, and truncate.
- **Directory:** contains named entries; content operations differ from ordinary byte reads.
- **Pipe/FIFO:** inter-process byte stream, usually does not support seek.
- **Socket:** communication endpoint with its own send/receive semantics.
- **Device file:** interface to a device, potentially with specific behavior and ioctls.
- **Pseudo file:** represents system or process state; content may be generated dynamically.

A single open/read/write API may work across multiple handle types, but do not infer that every operation has the same semantics. For example, seek on a pipe may be invalid; reading from a stream may return fewer bytes even before EOF.

### 20.1. Metadata and object type

After opening or before operating, a program may need to query object type, size, permissions, owner, or identity. When safety matters, metadata queried from the handle is usually more reliable than merely checking the path prior to open.

### 20.2. Directories and rename

Renaming an entry typically updates the name in the parent directory. Moving between two directories may require permissions on both source and destination directories. Renaming a directory has extra constraints regarding cycles, non-empty directories, and parent-child relationships; do not apply regular-file assumptions to directories.

## 21. Common misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Path and handle are the same. | A path locates an object; a handle is an active open access session. |
| Open always creates a file if missing. | Only appropriate creation modes request creation; open-existing can fail. |
| Create is always safe if path absence was checked first. | Separate check-then-create has TOCTOU; use exclusive create when needed. |
| One read always gets all requested bytes. | Reads can be partial; check byte count and EOF. |
| One write always writes the entire buffer. | Writes can be partial; continue from unwritten bytes per contract. |
| Write success means data is durable. | Data may still be in buffers; use appropriate flush/sync. |
| Close always guarantees data reached the device. | Close ends the handle; durability requires explicit sync semantics. |
| Rename is always atomic in every situation. | Guarantees depend on filesystem, same volume, API, and object type. |
| Rename always overwrites or always rejects when target exists. | Behavior depends on API and replace flags. |
| Moving across volumes is the same as rename. | Libraries may copy then delete, lacking the same atomicity. |
| Open handles become invalid when the path is renamed. | Some systems keep handles accessing the object; rules vary. |
| File locks automatically protect against all processes. | Only parties following the same protocol are coordinated. |
| Having file write permission grants rename permission. | Rename usually requires permissions on source and destination directories. |
| Normalized path strings are safe from symlinks. | Namespaces can change; use handle-relative and symlink-resistant operations where appropriate. |
| Every file supports seek. | Pipes, sockets, devices, and pseudo files have distinct semantics. |

## 22. Practical scenario: updating a configuration file

A service needs to update a configuration file currently read by multiple workers. If the service opens the main file with truncate and writes directly, workers might read right when the new content is only partially written. If the process crashes, the file may be empty or half-written.

A safer workflow:

1. Create an exclusive temporary file in the same directory.
2. Write the entire new configuration and verify byte counts.
3. Validate syntax and content before publishing.
4. Flush/sync the temporary file if durability is required.
5. Rename to replace the main file using an API with appropriate semantics.
6. Sync the directory if surviving crashes or power loss is required.
7. Close handles and log any cleanup errors.

### 22.1. Which version do readers see?

If the filesystem and API support atomic replacement for that case, readers opening the path after the rename see either the old version or the new version per namespace rules, rather than reading a half-written target file. Readers already holding open handles may continue accessing the old object on some systems.

### 22.2. Multiple writers need coordination

If two processes concurrently create temporary files and replace the main file, the process finishing later can overwrite the earlier process's version. To avoid lost updates, use locks, version checks, or business-level compare-and-swap.

### 22.3. Error recovery

If writing or syncing the temporary file fails, leave the main file untouched and clean up the temporary file when safe. If the rename succeeds but directory sync fails, the state is published for the current run, yet crash durability is not guaranteed as required; report the error appropriately and have a recovery plan.

## 23. Practice exercises

### Exercise 1 — Choosing open/create mode

A program needs to create a new output file and must never overwrite an existing file of the same name. Choose the appropriate open/create mode and explain why checking existence followed by a separate create call is unsafe with multiple processes.

### Exercise 2 — Reading exactly N bytes

A read API returns the actual number of bytes read. Write pseudocode to read N bytes or report early EOF. Explain why you cannot assume a single read always fills the buffer.

### Exercise 3 — Writing large data

A single write only accepts part of the buffer. Describe how to continue writing the remaining part, how to avoid non-progress loops, and how to handle errors occurring after part of the content has been written.

### Exercise 4 — Appending from multiple processes

Multiple workers concurrently write records to a log. Analyze the risk of interleaved or partial records. Propose a protocol using locks, a dedicated single writer, or a record format capable of detection and recovery.

### Exercise 5 — Flush, sync, and close

An application writes important data, calls flush, and then close. Explain what is guaranteed and what still depends on the operating system, filesystem, and device. State when content and directory metadata need to be synced.

### Exercise 6 — Replacing a configuration file

Design a workflow for writing a temporary file and renaming so readers do not see half-written content. State requirements regarding filesystem, replace semantics, durability, and error handling at each step.

### Exercise 7 — Path traversal and TOCTOU

A service concatenates a user-provided filename into an upload directory, checks whether the path exists, and opens it for writing. Identify the path traversal, symbolic link, and TOCTOU risks. Propose how to create the file safely using appropriate OS operations.

### Exercise 8 — Close and cleanup errors

A program encounters an error while processing a file; the subsequent close operation also fails. Propose how to preserve the primary error, record the cleanup error, and ensure the handle is not reused.

## 24. Checklist for designing and investigating file operations

When designing or investigating a file operation flow, ask:

1. **Is the path trusted?** Could it contain traversal, symlinks, or mutable namespace components?
2. **What is the intended object?** Regular file, directory, pipe, socket, device, or pseudo file?
3. **Is the open mode right?** Are read, write, read-write, append, share, and creation disposition explicitly chosen?
4. **Is exclusive creation needed?** Is an atomic create used instead of check-then-create?
5. **Is there a risk of truncating old data?** Should you write to a temporary file before replacing?
6. **Which access permissions are needed?** Are permissions on content, metadata, and source/target directories distinguished?
7. **Does read handle partials and EOF?** Is the actual byte count checked?
8. **Does write handle partials and partial-failure errors?** Can it resume or recover safely?
9. **Is the offset shared?** Can multiple threads/processes contend on the file position?
10. **Does append guarantee the required record integrity?** Is a lock or dedicated writer needed?
11. **Are bytes and encoding distinguished?** Does text mode convert newlines or data?
12. **Which layer holds the buffer?** Are write, flush, and sync understood per semantics?
13. **What are the durability requirements?** Do content, metadata, and directories need syncing?
14. **Is rename on the same filesystem?** Does the API provide the required replace semantics and atomic visibility?
15. **Are there multiple writers?** Are locks, version checks, or anti-lost-update protocols in place?
16. **Is the handle closed on every execution path?** Are close errors observed and logged?
17. **Are retries idempotent?** Is there a risk of duplicate writes or duplicate files?
18. **Are resources leaking?** Are open handle counts and handle hold times monitored?
19. **Is there a crash recovery path?** How are temporary files, journals, checkpoints, or old versions handled?
20. **Are errors tested?** Have disk full, permission denied, partial I/O, existing target, and sync/close errors been tested?

File operations form a resource lifecycle beginning with path resolution, opening or creating an object, reading/writing via a handle, and ending with close. For data reliability, programs must handle **partial I/O, buffering, durability, rename semantics, permissions, concurrency, and errors** according to the runtime and operating system contract. By distinguishing paths from handles, writes from syncs, and atomic renames from transactions, you can design safer storage flows across platforms.
