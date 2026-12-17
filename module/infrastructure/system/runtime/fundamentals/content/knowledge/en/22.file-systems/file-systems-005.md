# File Open Modes, Appending, and Truncation

## 1. Why do file open modes affect data?

When a program opens a file, it does not simply acquire a handle for reading or writing. It also chooses how to interact with existing content: create the file if missing, fail if it already exists, overwrite old content, append to the end of the file, or open for reading and writing at the current position. A wrong choice can destroy old data immediately upon opening, write into the middle of content by mistake, or cause multiple processes to overwrite one another.

Three common modes require clear understanding:

- **Create/open:** open an existing file or create a new one according to chosen conditions.
- **Append:** write data at the end of the file, generally independent of the current seek position.
- **Truncate:** reduce the file size to 0 or a smaller size, discarding content beyond the cutoff point.

These modes are typically combined as open flags or options. They can take effect immediately upon opening, before the program issues its first write call.

This lesson belongs to the **File Systems** chapter of the **RUNTIME_FUNDAMENTALS** module, exploring program and software runtimes in general, independent of programming language. The focus is on semantics of open modes, file offsets, append, truncate, behavior with multiple concurrent writers, and safe choices for log files, configuration files, and critical data.

| Term | Meaning |
|---|---|
| **Open mode / open flags** | Set of options specifying access rights and behavior when opening a file |
| **Create** | Create a new file if it does not exist, depending on mode |
| **Truncate** | Reduce file size, typically to 0 when opened in truncate mode |
| **Append** | Write at the end of the file rather than at the current position |
| **File offset / file position** | Current read/write position within the file stream |
| **Seek** | Change the file offset to a specified position |
| **Overwrite** | Write data over regions already containing content |
| **Exclusive create** | Create only if the name does not exist; fail if it already exists |
| **Open file description** | Kernel state attached to an open call, potentially containing offset and file status flags |

**Append and truncate are two distinct behaviors.** Append determines the write position; truncate changes content length. A file can be opened with append without truncating, or truncated and written from the beginning.

## 2. Open file: handle, descriptor, and open state

When opening a file, the operating system or runtime creates a handle/descriptor representing the access session. The program uses that handle to read, write, seek, sync, or close the file.

At a high level, an open operation must specify:

- The file path to open.
- Whether read, write, or both are permitted.
- If the file does not exist, whether to create it.
- If the file already exists, whether to preserve content, truncate, or fail.
- When writing, whether to write at the current position or always at the end.
- Default access permissions on creation.
- Special attributes such as nonblocking, direct I/O, or no-follow if supported by the platform.

~~~mermaid
flowchart TD
    A["Application: open(path, options)"] --> B["Runtime / library"]
    B --> C["OS open operation"]
    C --> D{"Path and options valid?"}
    D -->|"No"| E["Error"]
    D -->|"Yes"| F["Handle / file descriptor"]
    F --> G["Read / write / seek / sync"]
    G --> H["Close"]
~~~

A handle does not necessarily contain the entire file data. It usually references management state in the kernel, file system, and storage device. Multiple handles can reference the same file object or file identity while having different offsets and access rights.

## 3. Distinguishing create, open existing, and exclusive create

### 3.1. Open existing file

Standard open modes can require the file to already exist. If the path does not exist, open fails. This suits cases where the program expects a pre-existing configuration or data file.

### 3.2. Create if missing

Create mode allows creating the file if it does not exist. If the file already exists, behavior depends on combined flags: preserving content, truncating, or returning an error.

### 3.3. Exclusive create

**Exclusive create** requires creating a new file only when the name does not yet exist. If the file already exists, the operation fails rather than opening or overwriting by mistake.

Exclusive create is useful for:

- Creating temporary files with unique names.
- Creating lock files under a protocol.
- Writing new output without accidentally overwriting a previous file.
- Creating markers or checkpoints that must verify no prior copy exists.

On systems that support it, use a single open operation with create + exclusive flags instead of checking "does file not exist" and then creating in two separate steps. Checking first and creating afterward introduces a race: another process could create the file in between.

## 4. Common write modes

Mode names differ across APIs, but they generally map to several core semantics:

| General Mode | File Does Not Exist | File Exists | Initial Write Position |
|---|---|---|---|
| **Read existing** | Fail | Open for reading | Per handle's initial offset |
| **Write/create, preserve** | Create new | Preserve old content | Usually starts at beginning or offset per API |
| **Write/create, truncate** | Create new | Truncate to 0 | Usually starts at beginning |
| **Append/create** | Create new | Preserve old content | End of file for each write per append semantics |
| **Exclusive create** | Create new | Fail | New file, initially empty |
| **Read/write existing** | Fail if no create | Open for reading and writing | Initial offset per API |

This is a table of general semantics, not portable mode names. An API might use `w`, `a`, `r+`, `O_CREAT`, `O_TRUNC`, `O_APPEND`, or other enums/options. Check API documentation for exact allowed combinations and behavior when the file already exists.

## 5. Truncate: shortening file content

### 5.1. Truncate to 0

When opening a file in truncate mode, existing content can be discarded immediately once open succeeds. The file size becomes 0; subsequent writes typically start from the beginning of the file.

~~~text
Before:
offset 0                                      EOF
|----------------------------------------------|
|         old file content                     |
|----------------------------------------------|
size = 4096 bytes

Open with truncate:

After:
EOF
|
|  (empty file)
|
size = 0 bytes
~~~

Crucial point: truncation happens at open time, without waiting for a write call. If a program opens the wrong file with truncate and then discovers a configuration error, old content may already be lost.

### 5.2. Truncate to a specific size

Some APIs allow resizing a file to a value `N`:

- If `N` is less than the current size, bytes past `N` are discarded.
- If `N` equals the current size, content is unchanged.
- If `N` is greater than the current size, the file may be extended; the new region typically reads as zeros per file system semantics, though allocation details may be sparse/unallocated.

Truncate does not necessarily write physical zeros to all discarded blocks. The file system may simply update metadata and free the corresponding extents.

### 5.3. Truncate differs from delete

Truncate keeps the file object in the file system while changing its size/content. Delete/unlink removes the directory entry name; data may only be reclaimed when no handles or hard links retain the file. The two operations have different lifecycles and effects.

## 6. Consequences of truncate when other handles are open

A file can be opened concurrently by multiple processes or threads. If one process truncates the file, other handles typically still reference the same file object yet observe content in its truncated state.

Example:

1. Process A opens the file for reading.
2. Process B opens the same file with truncate.
3. The file size is reset to 0.
4. Process A continues reading.

Process A's next read may return EOF if the file remains empty, or see new data if B writes afterward. A's offset may remain at the old position; exact behavior depends on the file system/API and subsequent writes.

**Truncate does not create a private copy per handle.** Handles generally view the same file object on the file system. If you need to replace content without open readers seeing half-written state, use a strategy of writing a new file and performing an atomic rename, with appropriate durability requirements.

## 7. File offset: current read/write position

### 7.1. Offset advances after read/write

A stream-like handle typically maintains a file offset. Upon reading or writing, the offset advances by the number of bytes actually processed.

~~~text
File:
| A | B | C | D | E | F | G | H |

Initial offset = 0
read 3 bytes → "ABC"
New offset = 3

write 2 bytes "XY"
File becomes:
| A | B | C | X | Y | F | G | H |
New offset = 5
~~~

This hypothetical example illustrates overwriting at the current offset. If the handle is opened with append semantics, the write position follows append rules rather than simply using offset 5.

### 7.2. Seek changes the offset

`seek` moves the current position used by the next read/write operation. You can seek relative to the start of the file, current position, or end of the file depending on the API:

~~~text
seek(0, BEGIN)   → start of file
seek(10, BEGIN)  → offset 10
seek(-4, END)    → 4 bytes before EOF (if supported by API)
~~~

Seek does not modify file content. It only changes the access position of the handle/open file description per API semantics.

### 7.3. Do multiple handles have independent or shared offsets?

Two independent opens of the same path typically create independent offset states. However, duplicated or inherited descriptors can reference the same open file description and share offset/status flags. Therefore, you cannot deduce independence merely because two descriptor variables hold different numeric values.

When multiple threads share one handle, read/write/seek operations can affect each other's offsets. If position-independent operations are needed, use positional I/O APIs such as `pread`/`pwrite` where supported, or use separate handles with explicit synchronization.

## 8. Append: always writing at the end of the file

### 8.1. Append semantics

In append mode, each write operation is directed to start at the end of the file per API semantics. This differs from a program seeking to EOF once upon opening and then writing at fixed offsets.

~~~text
File before:
| old content |
EOF

append("new record")

File after:
| old content | new record |
                         EOF
~~~

If the file is extended by another process after the current handle was opened, append mode still aims to place new data at the EOF at write time, according to system guarantees.

### 8.2. Append differs from a one-time seek-to-end

Unsafe pattern with multiple writers:

~~~text
seek(EOF)
write(record)
~~~

Between `seek(EOF)` and `write`, another process can append additional data. The first writer could still write at the stale offset, overwriting or overlapping new content depending on file state.

The OS-level append flag typically instructs the kernel to coordinate finding EOF and writing within a single write operation on file systems supporting those semantics. This is why append mode is better suited for multiple writers than manual seek-then-write.

## 9. How far does append guarantee atomicity?

### 9.1. An append write does not guarantee an entire record stays intact

On many Unix-like systems with regular files, `O_APPEND` guarantees positioning to EOF and writing are performed atomically per system call. However, note:

- A write may write fewer bytes than requested or return an error.
- A large record may be split into multiple system calls by a library/buffer.
- Two writers can interleave data if each record is sent across multiple writes.
- Network file systems or special environments may have different semantics.

Thus, if a record is sent in a single write call and the API/file system provides suitable atomic append, the risk of interleaving between writers is reduced. Still, do not assume every `write` on a high-level stream corresponds to one system call or that all record sizes are guaranteed intact.

### 9.2. Partial write

A write may only write part of the data. The caller must handle the actual bytes written and continue with the remainder per contract. When multiple writers append concurrently, if a record is split across multiple writes, another writer's record can be interleaved in between.

### 9.3. Framing helps identify records

To recover or parse logs with multiple writers, you can use:

- Length-prefixed records.
- Delimiters with proper escaping.
- Sequence numbers or writer IDs.
- Checksums to detect incomplete/corrupted records.
- A dedicated single writer receiving messages from multiple producers.
- File locks or record-serialization protocols when stronger integrity is required.

Append only determines where to write; it does not define record formatting or transaction boundaries.

## 10. Append and file offset

Some append APIs still expose a file offset or permit seeking, yet when writing, the system ignores the current offset and selects EOF per append semantics. After a write, the offset may update to reflect the actual write location.

Do not rely on seeking within an append handle to overwrite a region in the middle of a file. To modify content at a specific offset, open in an appropriate positional/read-write mode rather than append mode.

Example:

~~~text
open(file, append = true)
seek(0, BEGIN)
write("X")
~~~

On a true append API, `"X"` is still written at the end of the file; seeking to the start does not turn the handle into overwrite mode.

## 11. Combining open flags

In many low-level APIs, open behavior is constructed by combining flags. Common names on Unix-like systems include:

| Flag | General Meaning |
|---|---|
| `O_RDONLY` | Open read-only |
| `O_WRONLY` | Open write-only |
| `O_RDWR` | Open read and write |
| `O_CREAT` | Create if it does not exist |
| `O_EXCL` | Combined with create to fail if the file already exists |
| `O_TRUNC` | Truncate file to 0 upon open per flag conditions |
| `O_APPEND` | Write at EOF on each write |
| `O_CLOEXEC` | Close descriptor on exec of another process per platform semantics |
| `O_NOFOLLOW` | Do not follow trailing symbolic link in path on supported systems |

These are flags from Unix-like APIs, not portable names across every OS. Verify valid combinations, access rights, and specific semantics.

### 11.1. Avoiding data-loss combinations

Write + create + truncate is typically used when creating a new output file or replacing content entirely. If the goal is to keep old content and append, never include truncate. If the goal is strictly creating a new file, use exclusive create rather than opening an existing file and truncating.

### 11.2. Access permissions on file creation

Some APIs accept mode/permissions when creating a file. Final permissions may be adjusted by umask, ACLs, directory policies, or security descriptors. The creation mode is not necessarily the final observed permissions.

## 12. Text mode and binary mode

Some runtimes distinguish text mode and binary mode:

- Text mode may translate newlines, encodings, or handle special characters per platform.
- Binary mode transfers bytes without applying runtime text transformations.

This affects offsets and sizes. If the runtime performs newline translation, the number of characters the program writes may differ from the bytes on disk. Therefore, do not use character-count offsets to infer byte offsets in text files when the API does not guarantee a one-to-one mapping.

For binary-structured files, database pages, images, archives, or protocol payloads, binary mode and byte-level operations are usually required. For text files, understand encoding, newline conventions, and how the runtime calculates positions.

## 13. Buffering alters how append and truncate are observed

### 13.1. Append streams can buffer multiple records

A high-level writer may batch multiple records and flush them in one or several write calls. Consequently, atomicity of individual records is not automatically guaranteed just because the underlying descriptor has the append flag.

If multiple threads share a buffered writer, the writer itself may need synchronization to prevent mixing data inside the buffer. If multiple processes have separate writers, the kernel's append flag only applies at system call boundaries.

### 13.2. Truncating while stale write buffers exist

If one process has a writer buffering data for a file and another process truncates the file, the first writer may still flush buffered bytes afterward. The file could grow again from the old offset or develop gaps in the middle, depending on offset and file system semantics.

Therefore, truncating a file while another process is actively writing to it is a hazardous coordination operation. Use locks/ownership protocols or write to a new file and replace safely.

### 13.3. Flush before close

If data resides in user-space buffers, close may flush according to the API, but not every handle has buffering or automatic flushing. When error detection matters, call flush explicitly and check its result before close; then still check close if the API can report deferred errors.

## 14. Multiple writers and access coordination

Append mode can keep multiple writers from overwriting the same offset like seek-then-write. However, it does not replace all synchronization:

- Multiple writes of the same record can interleave.
- A writer can write an incomplete record and crash.
- Two writers can emit records in an order different from business order.
- One writer may truncate while another appends.
- Runtime buffers can coalesce or split writes.

If business ordering or intact records are needed, you can:

- Use a single dedicated log writer; producers send messages via a queue.
- Use OS file locks and hold the lock around the entire record.
- Use record framing, sequence numbers, and checksums.
- Use a database or append-only log engine with transaction/commit semantics.
- Create per-worker files and merge them in a later step.

Advisory file locks usually only bind processes adhering to the same protocol. They do not prevent other programs from writing if those programs ignore locks.

## 15. Safe content replacement: temp file and rename

When updating critical configuration or metadata files, opening the current file with truncate and writing incrementally can expose an empty or half-written file to readers if the process crashes.

A common pattern:

1. Create a temporary file on the appropriate same filesystem/directory.
2. Write the complete new content.
3. Flush user-space buffers.
4. Sync the temporary file if durability is needed.
5. Close the temporary file and check for errors.
6. Rename the temporary file to the official name using the filesystem's atomic replace semantics.
7. Sync the directory if directory entry persistence after a crash is required.

~~~mermaid
flowchart TD
    A["Current file: config"] --> B["Readers continue reading old copy"]
    C["Create config.tmp"] --> D["Write complete new content"]
    D --> E["Flush / sync as required"]
    E --> F["Atomic rename/replace"]
    F --> G["Name config points to new copy"]
~~~

Atomic rename can let readers see either the old or new version rather than a half-written state, if the filesystem and API provide appropriate semantics. It does not by itself guarantee content or directory metadata is durable; sync according to the failure model requirements.

## 16. Safety considerations when opening files

### 16.1. Race between check and open

The following pattern has a race:

~~~text
if file_does_not_exist(path):
    create(path)
~~~

Another process can create or alter the path between the two operations. When exclusive creation is needed, use a flag/API that performs check and creation in one system-level atomic operation.

### 16.2. Symbolic links and path substitution

If a program opens a path controlled by a user or another process, the final component can be a symbolic link pointing to another file. Using truncate or write could corrupt an unintended file.

Depending on the platform, use no-follow flags, open a directory handle and resolve relative paths within that directory, verify file identity after open, or apply appropriate sandboxes/permissions. Checking the path string before open is insufficient against races.

### 16.3. Permissions and ownership

Open can fail due to permissions, ACLs, sharing modes, or locks under OS policy. Do not widen permissions just to make open succeed. Identify the process service account, least-privilege permissions, and file owner.

### 16.4. Truncate is a destructive content operation

Truncate APIs must be treated as high-risk data modification operations. For important files:

- Verify the path and file identity.
- Verify the intent to replace content.
- Use temp file + replace when appropriate.
- Maintain backups/versioning or a recovery plan.
- Check errors before reporting success.

## 17. Examples of selecting modes by goal

| Goal | Suitable Behavior | What to Avoid |
|---|---|---|
| Read existing config file | Open existing, read-only | Creating new or truncating accidentally |
| Create new output without overwriting | Exclusive create | Two-step existence check then create |
| Rewrite an entire report | Intentional create/truncate, write completely, check errors | Using append and leaving old content behind |
| Append logs sequentially | Append, record framing, handle partial writes | One-time seek to EOF with multiple writers |
| Update critical config file | Temp file + sync/rename as required | Truncating main file and writing incrementally |
| Modify a few bytes at fixed offset | Read/write or positional I/O | Append mode |
| Create unique temporary file | Exclusive create, least-privilege permissions | Fixed name prone to collision |
| Multiple processes writing logs | Single dedicated writer or append protocol with record boundaries | Assuming every high-level write is intact |

### 17.1. Log writing example

~~~text
open(log_path, write = true, create = true, append = true)

for each event:
    record = encode_with_length_and_checksum(event)
    write_all(log, record)

flush(log)
close(log)
~~~

This is pseudocode. If logs must survive power loss, stream flush and close are insufficient; sync the file as required. If multiple processes write concurrently, verify single-syscall atomicity, record sizes, and framing protocols.

### 17.2. Full report replacement example

~~~text
temp = create_exclusive(temp_path)
write_all(temp, complete_report)
flush(temp)
sync_if_required(temp)
close_and_check(temp)
atomic_replace(temp_path, report_path)
sync_parent_directory_if_required()
~~~

This pattern prevents the main filename from pointing to half-written new content. Final atomicity and durability depend on the filesystem/API.

## 18. Common errors and handling

| Error | Cause | Consequence / Handling |
|---|---|---|
| **Accidental truncation** | Using write mode with truncate on a populated file | Old content lost upon open; verify mode and use temp replace |
| **Overwrite instead of append** | Opening at initial offset or missing append flag | Overwrites content; choose append semantics |
| **Append race** | Seeking EOF then writing in separate calls | Another writer may interleave; use append flag/API |
| **Interleaved records** | One record split into multiple writes or unsynchronized buffers | Corrupted records; use single writer, lock, or framing |
| **Partial write ignored** | Assuming write always sends all bytes | Data loss; loop based on actual bytes written |
| **Stale file offset** | Multiple threads sharing handle and seek/write | Writing to wrong position; synchronize or use positional I/O |
| **Truncate while open** | Another process truncates while writer/reader is active | Reader sees EOF or writer creates holes; use coordination protocol |
| **Lost update** | Multiple processes read-modify-write concurrently | One process overwrites another's changes; lock or atomic replace |
| **Path race** | Checking path prior to open | Opens wrong file or symlink; use atomic open flags and handle-relative APIs |
| **Close too early** | Closing underlying stream while wrapper still holds buffered data | Flush fails or data lost; close in ownership order |

## 19. Measuring and inspecting open mode behavior

When investigating file I/O issues, observe:

- File size before and after open.
- File offset before and after read/write/seek.
- Byte counts returned by write.
- Timing of flush and close.
- Number of writers/processes holding the file open.
- Actual flags/modes passed to the OS.
- File identity, inode/file ID, and path resolution if available.
- Permission errors, sharing violations, disk full, or filesystem errors.

### 19.1. Open mode test matrix

For each mode, test:

1. File does not exist.
2. File already exists with content.
3. File is empty.
4. File is concurrently opened by another reader.
5. File is concurrently opened by another writer.
6. Write completes only partially or returns an error.
7. Process crashes mid-write.
8. Path is a symbolic link or concurrently modified, if relevant to the threat model.

Do not test only on empty files; many truncate/append bugs only surface when the file already contains data.

### 19.2. Testing on actual file systems

Semantics of local filesystems, network filesystems, virtual filesystems, object-store adapters, and cloud SDKs can differ. An API named append might be implemented via part uploads, object rewrites, or final commits; do not assume POSIX semantics if the backend does not provide them.

## 20. Common misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Opening a file only creates a handle without altering data." | Opening with truncate can clear the file immediately upon open. |
| "Create always overwrites old files." | Create may only create when missing; old-file behavior depends on flags. |
| "Append is the same as seeking to EOF and writing." | Append requests determining EOF at each write per API semantics; a one-time seek has races. |
| "Append guarantees every record stays intact." | Atomicity depends on write boundaries, partial writes, buffering, and the filesystem. |
| "Truncate is the same as delete." | Truncate retains the file object and changes size; delete/unlink removes the name. |
| "Truncating one handle only affects that handle." | Other handles on the same file typically observe the altered size/content. |
| "Seeking in append mode lets you write at the beginning of the file." | Append semantics still direct writes to EOF. |
| "Each descriptor has its own offset." | Duplicated/inherited descriptors can share an open file description and offset. |
| "One write always writes everything." | Partial writes can occur; handle the actual byte count. |
| "The append flag replaces locks for all purposes." | It does not guarantee multi-write records, business ordering, or transactions. |
| "Atomic rename equals a durable update." | Atomic visibility and metadata durability are two distinct guarantees. |
| "Checking file existence then creating is safe." | There is a race between check and create; use exclusive create. |
| "Every filesystem has the same append semantics as local disk." | Network/virtual/object storage have their own contracts. |

## 21. Mental model for open, append, and truncate

~~~text
             OPEN(path, mode)
                    |
       +------------+-------------+
       |            |             |
    CREATE        PRESERVE      TRUNCATE
       |            |             |
       +------------+-------------+
                    |
             READ / WRITE MODE
                    |
             WRITE POSITION
               /        \
          CURRENT       APPEND
          OFFSET          |
               \         /
                WRITE DATA
                    |
           FLUSH / SYNC / CLOSE
~~~

Open mode determines whether a file is created, preserved, or truncated; file offset determines ordinary access position; append requests writing at the end of the file per API semantics; truncate changes size and can destroy content immediately upon opening. Multiple writers, buffers, and shared handles require coupling mode selection with a clear access protocol.

When opening a file, ask **whether the file may already exist, whether old content must be kept, whether exclusive creation is required, whether each write must hit EOF or a specific offset, whether multiple writers may run concurrently, whether records must stay intact, and whether updates require atomicity/durability**. Choosing the right open mode and coordination protocol helps prevent data loss, accidental overwrites, interleaved records, and concurrency bugs in software runtimes in general, independent of any specific programming language.
