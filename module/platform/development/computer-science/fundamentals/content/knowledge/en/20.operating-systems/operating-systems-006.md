# Files, Directories, Paths, and Resource Descriptors

> **Chapter:** Operating Systems  
> **Module:** COMPUTER_SCIENCE_FUNDAMENTALS — building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity; connecting concepts to how programs operate across operating systems, networking, databases, and real-world engineering problems.

When a program calls `open("logs/app.log", "a")`, what actually happens? The string `"logs/app.log"` is only a **path name**. The operating system must resolve which directory is `logs`, locate the entry named `app.log`, check permissions and object state, create an **open file instance** so the program can write, and return a **resource handle**. When the application executes `write`, it acts through that handle rather than resolving the path from scratch again.

From that brief example, four core ideas emerge:

1. A **file** is an abstraction for storing/exchanging data with metadata, not merely "a name."
2. A **directory** organizes names and links to objects inside a filesystem.
3. A **path** is an expression used for **name lookup** in a namespace, shaped by context such as working directory, mount points, and symbolic links.
4. A **file descriptor** (often abbreviated **FD**) is a per-process identifier referencing an **open resource**; on POSIX, an FD is a small integer that may refer to a file, pipe, socket, or device.

Distinguishing **names**, **objects**, and **open instances** explains why renaming an open file does not break active reads, why two processes opening the same file keep separate read positions, and why deleting a filename does not always erase data from every running process immediately.

After this lesson, you can:

- Distinguish regular files, directories, hard links, symbolic links, devices, and other I/O objects.
- Read and interpret **absolute and relative paths**, `.`, `..`, and the current working directory.
- Distinguish a **path string**, **directory entry**, **filesystem object**, and **file descriptor**.
- Explain `open`, `read`, `write`, `lseek`, `close`, `rename`, `unlink`, `stat`, and `fsync` at a conceptual POSIX level.
- Understand the difference between a **process FD** and a kernel-managed **open file description**, including shared offsets after `dup` or `fork`.
- Handle **errors, permissions, race conditions, symlinks, path traversal, resource limits, and data durability**.
- Connect these concepts to Python, operating systems, databases, logging, network transfers, and secure software design.

## 1. A File Is an Abstraction, Not Identical to Its Name or Disk Blocks

A regular file can be viewed from several perspectives:

| Perspective | Object of Interest | Example |
|---|---|---|
| User | Name and contents | `notes.txt` holding notes |
| Program | Byte sequence and I/O calls | `read(fd, buffer, n)` |
| Filesystem | Metadata and data extents | Size, permissions, owner, data blocks |
| Kernel | Open instance and I/O state | Access mode, offset, reference counts |
| Storage device | Blocks/sectors and write state | Bytes on SSD/HDD |

The right starting point is: **never equate a file with one specific path string**. One data object can carry multiple names, a name can be swapped to point to a different object, and a process can keep reading/writing an object via an open handle even after its name changes.

### 1.1. Contents and Metadata

For regular files, contents are typically modeled as a **sequence of bytes**:

\[
F=b_0,b_1,\ldots,b_{n-1}.
\]

Logical size is \(n\) bytes. Alongside bytes, the filesystem manages **metadata** such as:

- Object type: regular file, directory, symlink, etc.
- Logical size and timestamps.
- Owner, group, permissions, or ACLs.
- Object identifier within a filesystem.
- Block or extent mappings locating storage data.
- System-specific attributes such as extended attributes.

Not every filesystem stores the **exact same metadata fields** or timestamp resolution. For example, inodes are standard across Unix-like filesystems, yet are not the universal physical format of every storage system.

### 1.2. Why Are Contents Bytes Rather Than "Text"?

Suppose a Python program encodes text:

~~~python
text = "Xin chào"
raw = text.encode("utf-8")
assert isinstance(raw, bytes)
~~~

Disks store **bytes**; interpreting bytes as characters depends on **encoding**. A Unicode `"á"` does not occupy a single byte in UTF-8. A `.txt` file carries no guarantee that its bytes are valid under whichever encoding a reader assumes.

Images, databases, executables, and compressed archives are all byte sequences interpreted by distinct **content formats**. **Filename extensions** like `.txt` or `.png` are conventions, not rules telling the kernel how bytes must be parsed.

### 1.3. A File Need Not Occupy Contiguous Physical Storage

Filesystems can fragment allocations or use extents, indirect blocks, copy-on-write, sparse holes, or compression. A 1 GiB logical file does not necessarily occupy 1 GiB of physical blocks, nor sit contiguously on disk.

Thus the **logical byte-stream model** simplifies programming, while mapping bytes onto storage blocks belongs to the filesystem and storage stack.

## 2. Directories: Structured Namespaces

A **directory** organizes **names of entries inside it** and links each name to its target object. In Unix-like filesystems, conceptually think of a directory as mapping `name → object`; on-disk representations vary per filesystem.

Example:

~~~text
/
├── home
│   └── learner
│       ├── notes.txt
│       ├── projects
│       │   ├── app.py
│       │   └── data.csv
│       └── logs
│           └── app.log
├── etc
│   └── app.conf
└── tmp
~~~

`home`, `learner`, `projects`, and `logs` form a **hierarchy**. `/home/learner/projects/app.py` walks from root through each component to a regular file.

### 2.1. A Directory Is Also a Filesystem Object

A directory is not merely "a string prefix in front of a filename." It carries its own metadata, permissions, and special operations. On POSIX, `mkdir` creates directories and `rmdir` removes **empty directories**; calling `unlink` on a directory normally fails under standard rules.

### 2.2. One Name Does Not Equal One Object

Inside `/home/learner`, the entry `notes.txt` can:

- Be renamed to `archive.txt`.
- Be unlinked from the directory.
- Be replaced atomically by another file taking the same name.
- Have another **hard link** under a different name (where supported).

Objects exist independently of **any single filename**. This matters deeply for log rotation, temporary files, and concurrency.

### 2.3. Directories Do Not Always Live on the Same Device

One unified tree can span multiple **mounted filesystems**. For instance, `/mnt/archive` can mount a separate filesystem. A seamless path hierarchy does not guarantee all paths live on the same physical disk.

## 3. Paths: Name-Lookup Expressions

A **pathname** describes how to locate an object using name components and separators. It is **not a RAM address** and not an inode number baked into a string.

### 3.1. Absolute Paths

On POSIX, a path starting with `/` is **absolute** relative to the process's current namespace root:

~~~text
/home/learner/projects/app.py
~~~

Components resolve step-by-step from that root. That root itself can differ across **mount namespaces**, `chroot`, or sandboxes; not every process on the host sees an identical directory tree.

### 3.2. Relative Paths

Paths not anchored at root resolve relative to a **base directory**, normally the **current working directory (CWD)**:

~~~text
projects/app.py
./projects/app.py
logs/app.log
~~~

If CWD is `/home/learner`, `projects/app.py` resolves to `/home/learner/projects/app.py`.

If CWD switches to `/tmp`, the **exact same string** `projects/app.py` looks under `/tmp`. Hence a relative path **does not identify an object uniquely without its base directory context**.

### 3.3. `.` and `..`

On POSIX-style systems:

- `.`: current directory during path traversal.
- `..`: parent directory per path-resolution semantics.

For instance, with CWD `/home/learner/projects`:

~~~text
./app.py          → /home/learner/projects/app.py
../notes.txt      → /home/learner/notes.txt
../logs/app.log   → /home/learner/logs/app.log
~~~

However, **string normalization** collapsing `folder/..` before access does **not always match actual OS path resolution** when `folder` is a symlink or mount point—a frequent source of security bugs.

### 3.4. `/` and `\` Differ Across Operating Systems

On POSIX, `/` separates path components; `\` is normally just a regular character in kernel names. On Windows, **drive letters, UNC paths, rooted paths, and drive-relative paths** follow distinct Win32 rules.

Windows examples:

~~~text
C:\Users\Learner\notes.txt
C:notes.txt
\\server\share\data.csv
~~~

`C:\Users\Learner\notes.txt` is an absolute path on drive C. **`C:notes.txt` is NOT the same as `C:\notes.txt`**: the first resolves **relative to drive C's current directory** under Win32 rules. UNC paths starting with `\\` identify network shares.

**Never blend POSIX and Windows syntax into one naive rule.** Use language path libraries (`pathlib`) while respecting target OS semantics.

### 3.5. Case Sensitivity, Unicode, and Spaces

Filesystems differ in **name comparison**, case sensitivity, Unicode normalization, and reserved names. `Report.txt` and `report.txt` may denote two distinct files on one filesystem yet collide as the same name on a case-insensitive filesystem.

Never rely on "it worked on my laptop" for portable filenames. Test spaces, Unicode normalization, trailing dots, reserved names, max path lengths, and **case collisions** on target filesystems.

## 4. Pathname Resolution

When an application calls:

~~~c
open("/home/learner/projects/app.py", O_RDONLY);
~~~

the kernel walks **each component** sequentially:

~~~text
root "/"
   |
   +-- look up "home"     → home directory
           |
           +-- look up "learner"  → learner directory
                   |
                   +-- look up "projects" → projects directory
                           |
                           +-- look up "app.py" → target object
~~~

Each step checks **directory search permissions**, looks up directory entries, handles mounts or symlinks, and resolves the next object. **Traversing a directory** does not mean reading it as a text file.

### 4.1. Prefix vs. Final Component

In `/home/learner/projects/app.py`:

- Parent directory is `/home/learner/projects`.
- Final component is `app.py`.

Operations treat the **final component** differently: `open` normally follows trailing symlinks, `lstat` inspects **the symlink itself**, and `unlink` removes the **directory entry**, not the target object referenced by a symlink.

### 4.2. What Does Execute Permission on a Directory Mean?

On POSIX, a directory's **execute/search (`x`)** bit permits **traversing and looking up names** inside it; the **read (`r`)** bit permits listing entry names.

Thus you can access a file given its exact filename with `x` permission even without `r` permission to list the directory. Conversely, read permission on the file fails if a parent directory lacks search permission.

### 4.3. Missing Path Components

If `projects` exists yet `missing.txt` does not, read-only `open` fails with **`ENOENT`** on POSIX. With `O_CREAT` and valid permissions, the kernel creates the entry inside the parent directory.

Distinguish **"file does not exist"** from **"path inaccessible"**: failures include permission denied (**`EACCES`**), intermediate component not a directory (**`ENOTDIR`**), symlink loop (**`ELOOP`**), and others.

### 4.4. A Path String Is Not a Permanent Identifier

Right after resolving `/data/report.txt`, another process can **rename, unlink, or replace** it. Re-resolving **the same string** later can open a completely different object. Holding an **open descriptor/handle** pins the actual opened object far more reliably than repeatedly reopening paths.

## 5. Hard Links, Inodes, and Object Identity

In Unix-style filesystems, an **inode** holds metadata and block-location info for an object; directory entries map **name → inode number** within that filesystem.

Example:

~~~text
Directory /data:
    report.txt ───────┐
                      v
                 [inode #1201] → data
                      ^
    latest.txt ───────┘
~~~

Two names can point to **the exact same object** via a **hard link**. Edits through either name mutate **the single shared data object**.

### 5.1. Illustrative POSIX Example

~~~text
Create report.txt
Create hard link latest.txt → same inode
Append data via latest.txt
Read report.txt → observes new data
~~~

Typical Unix shell commands:

~~~sh
printf 'hello\n' > report.txt
ln report.txt latest.txt
printf 'world\n' >> latest.txt
cat report.txt
~~~

Expected output:

~~~text
hello
world
~~~

This is an **illustrative example**; avoid creating ad-hoc hard links on production files where shared aliasing surprises maintainers.

### 5.2. Link Count and Unlinking

Filesystems supporting hard links track how many directory entries reference an inode. `unlink("report.txt")` **removes one name** and decrements the link count; data stays reachable via `latest.txt`.

Even when link count hits 0, data blocks are not freed **immediately** while an **open file description/FD** still references the inode; the kernel defers reclamation until no valid references remain. Exact implementation varies by OS.

### 5.3. Limits of Hard Links

Under standard POSIX rules, ordinary hard links:

- Cannot cross from one filesystem/mount to another.
- Cannot normally be created arbitrarily to **directories** by regular users, avoiding cycles in the tree.
- Remain subject to kernel hard-link protection policies and permissions.

Never treat an inode number as **globally unique across the system**. Identifying a file uniquely requires checking both **device/filesystem ID** and **inode number** at the time—and even that pair can be **reused after deletion**.

## 6. Symbolic Links: Directory Entries Pointing by Path

A **symlink** stores a **target pathname string** resolved when traversed. Unlike a hard link:

~~~text
/data/current.log  --symlink--> /var/log/app-2026.log
                                    |
                                    v
                              [target file]
~~~

Instead of two names referencing one inode directly, the symlink is its **own object** storing a target path. Targets may:

- Be absolute or relative paths.
- Not exist at symlink creation time ("dangling" symlink).
- Cross to another filesystem/mount point.
- Chain to another symlink.

### 6.1. Relative Paths Inside Symlinks

Suppose:

~~~text
/srv/app/
├── releases/
│   └── v2/
│       └── config.json
└── current -> releases/v2
~~~

When resolving `/srv/app/current/config.json`, the symlink payload `releases/v2` resolves **relative to the directory containing the symlink** (`/srv/app`) under POSIX rules—not the process's CWD—resolving to `/srv/app/releases/v2/config.json`.

### 6.2. `stat` vs. `lstat`

On POSIX:

- `stat(path)` normally **follows a trailing symlink** and returns metadata of the **target**.
- `lstat(path)` returns metadata **of the trailing symlink itself**.

Never call `stat`, see a regular file, and conclude "the path wasn't a symlink."

### 6.3. Target Swapping and Race Conditions

If an application inspects a symlink and then **reopens via the pathname string**, another process can swap the symlink between steps—check and use operate on **two different objects**.

This is a **time-of-check to time-of-use (TOCTOU)** race, mitigated using descriptor-relative APIs covered later.

### 6.4. Symlinks and `..`

Lexically stripping `folder/..` from a string before opening diverges from filesystem lookup if `folder` is a symlink pointing elsewhere. Always distinguish **lexical normalization** from **real filesystem path resolution**.

## 7. Mount Points, Namespaces, and Virtual Filesystems

Operating systems expose diverse resources under one unified namespace tree by **mounting** filesystems onto directories.

~~~text
/
├── home
├── proc        ← virtual filesystem
├── tmp
└── mnt
    └── backup  ← another filesystem mounted here
~~~

Linux virtual filesystems include:

- **procfs** (`/proc`): exposes live process and kernel state as virtual files.
- **sysfs** (`/sys`): exposes device and kernel attributes.
- **tmpfs**: stores data primarily in memory and swap rather than a persistent disk filesystem.

Reading from `procfs` does not read static bytes saved on disk; the kernel **generates contents dynamically from current state**.

### 7.1. Virtual File System (VFS)

The **VFS** abstraction lets applications invoke uniform `open/read/write/stat` APIs regardless of whether backing storage uses ext4, XFS, tmpfs, NFS, or another filesystem.

~~~text
Application
   |
   v
open/read/write/stat
   |
   v
OS VFS Layer
   |
   +── disk filesystems
   +── network filesystems
   +── virtual filesystems
   +── drivers / special layers
~~~

**API uniformity does not guarantee identical semantics.** Network filesystems suffer connection drops and latency; virtual filesystems synthesize dynamic state; filesystems vary in atomicity and durability rules.

### 7.2. Mount Namespaces and Containers

On Linux, **mount namespaces** give different processes **distinct mount trees**. Inside a container, `/app/config.json` is an absolute path pointing to a completely different filesystem layer than the host sees at the same string.

An absolute path is therefore **absolute only within a specific namespace**, not a universal machine-wide identifier.

### 7.3. `rename` Cannot Always Cross Mounts

On POSIX, `rename` within the same filesystem atomically updates directory entries. Between **two separate mounted filesystems**, `rename` fails with **`EXDEV`**; copying and deleting is no longer a single atomic operation.

This illustrates why a **seemingly unified tree** does not carry uniform transactional guarantees everywhere.

## 8. File Descriptors: Per-Process Resource Handles

In POSIX, a successful `open` returns a **non-negative integer** called a **file descriptor** (`fd`), indexing an **entry in the process's FD table**.

Example:

~~~c
int fd = open("notes.txt", O_RDONLY);
if (fd < 0) {
    /* Handle error and inspect errno. */
}
~~~

`fd` might be `3`, `4`, `5`, ...—never assume a filename always maps to a fixed FD number. That integer is meaningful only within the **current process's FD table** while **still open**.

### 8.1. FDs Differ from Paths and Inodes

| Concept | What Is It? | How Can It Change? |
|---|---|---|
| **Path** | String for name lookup | Same string can resolve to a new file after rename/unlink |
| **Directory entry** | Name → object binding in a directory | Can be added, removed, renamed |
| **File object** | Stored contents and metadata | Can be opened via multiple names |
| **Open file description (OFD)** | Kernel state for **one open session** | Holds offset, status flags, and file object pointer |
| **File descriptor** | Index in **process FD table** | Can be `dup`'d, closed, and reused |

POSIX/Linux conceptual relationship:

~~~text
Process A
  FD table
    fd=3 ────────┐
                 v
          [open file description #1]
          - file offset: 12
          - access/status flags
                 |
                 v
              [file object] ← name /data/notes.txt
                 ^
                 |
          [open file description #2]
          - file offset: 0
          - access/status flags
                 ^
                 |
    fd=4 ────────┘

Pathname resolution is not repeated during
read/write calls after the FD is open.
~~~

Two open file descriptions pointing to the same **file object** keep **separate offsets**. Models treating an FD simply as "the file's address" miss this middle layer.

### 8.2. FD Tables Are Per-Process

`fd=3` in Process A and `fd=3` in Process B can reference **completely unrelated resources**. FDs are not global system IDs.

Once a process closes an FD, the kernel can reassign **the exact same integer** on the next open. Number `3` might refer to a log file one second and a network socket the next; writing to a stale FD after `close` is a severe lifecycle bug.

### 8.3. Windows Uses Handles

Windows APIs use **handles** referencing OS objects like files or processes. Windows handles and POSIX FDs **differ in type, rules, and inheritance**, even though both abstract open resources.

Cross-platform runtimes like Python or C `stdio` wrap POSIX FDs or Windows handles underneath uniform APIs, yet low-level code must respect target-platform contracts.

## 9. `open`: From Path String to Open Instance

On POSIX, `open(path, flags, mode)` performs conceptually:

1. **Resolve the path** in the process's namespace.
2. Check permissions and open constraints.
3. Locate the existing object or create it if flags permit.
4. Allocate an **open file description** with offset and status flags.
5. Allocate an **FD slot** in the process's FD table.
6. Return the FD or report an error.

### 9.1. Common POSIX Open Flags

| Flag | Primary Meaning | Notes |
|---|---|---|
| `O_RDONLY` | Open read-only | Disallows writes via this FD |
| `O_WRONLY` | Open write-only | Disallows reads via this FD |
| `O_RDWR` | Open read/write | Still subject to object/process permissions |
| `O_CREAT` | Create file if absent | Takes `mode`; affected by `umask`/ACLs |
| `O_EXCL` with `O_CREAT` | Fail if target name already exists | Atomic create-if-absent check |
| `O_TRUNC` | Truncate regular file to 0 bytes on writable open | Easy to cause data loss if misused |
| `O_APPEND` | Position writes at end of file per append semantics | Does not turn multiple writes into a DB transaction |
| `O_CLOEXEC` | Atomically set close-on-exec at open time | Prevents leaking FDs into child `exec`s |

`O_WRONLY | O_CREAT | O_TRUNC` fits **creating or overwriting from byte 0**, never **keeping old lines and appending**.

### 9.2. Low-Level Python Example

~~~python
import os

fd = os.open(
    "example.txt",
    os.O_WRONLY | os.O_CREAT | os.O_TRUNC,
    0o600,
)
try:
    raw = "Xin chào\n".encode("utf-8")
    view = memoryview(raw)
    while view:
        n = os.write(fd, view)
        if n <= 0:
            raise OSError("write made no progress")
        view = view[n:]
finally:
    os.close(fd)
~~~

This **creates or overwrites** `example.txt` in **CWD**. Never run it against important files; `O_TRUNC` erases existing content immediately upon open.

The `while` loop handles **partial writes**: a single `write` call is not required to accept the whole buffer at once. Errors like disk-full raise `OSError`. `finally` closes the FD cleanly, though **closing never guarantees data is durable on disk**.

### 9.3. Exclusive Creation When Name Must Not Exist

To **create only if absent**:

~~~python
import os

flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
try:
    fd = os.open("new-record.txt", flags, 0o600)
except FileExistsError:
    print("Name already exists; not overwriting.")
else:
    try:
        os.write(fd, b"first version\n")
    finally:
        os.close(fd)
~~~

On compliant POSIX filesystems, `O_CREAT | O_EXCL` combines **existence check and file creation atomically** inside one `open`, preventing TOCTOU races between check and create. Verify guarantees on network or specialized filesystems.

### 9.4. `mode` When Creating Files

In `os.open(..., 0o600)`, `0o600` specifies **POSIX permission bits**: owner read/write, none for group/others.

**Do not assume** actual resulting permissions always equal `0600`: `umask`, default ACLs, parent directories, and mount options apply. Crucially, on an **existing file**, `mode` passed with `O_CREAT` does not overwrite its existing permissions.

## 10. `read`, `write`, and the **File Offset**

An **open file description** for a regular file maintains a **current position** (*file offset*): where sequential reads/writes start next. Offsets count **bytes**, never text lines, Unicode code points, or records.

Suppose a file contains:

~~~text
abcdef
~~~

Starting at offset 0:

| Call | Bytes Read | Resulting Offset |
|---|---|---:|
| `read(fd,2)` | `ab` | 2 |
| `read(fd,3)` | `cde` | 5 |
| `read(fd,2)` | `f` | 6 |
| `read(fd,2)` | Returns 0 bytes at EOF | 6 |

This applies to **regular files not modified externally during reads**. Pipes, sockets, and devices follow different offset/EOF semantics.

### 10.1. EOF Is Not a Special Sentinel Byte Inside Files

In POSIX, `read(fd, buf, n)` returns **actual bytes read**. Returning `0` on a positive-count read at the end of a regular file represents **EOF**. Files do not end with a mandatory "EOF character."

### 10.2. Short Reads

`read(..., 4096)` can validly return **fewer than 4096 bytes**, especially on pipes, sockets, or devices, as well as near EOF on regular files.

To read **exactly `N` bytes** for a protocol, loop until `N` bytes arrive or EOF/error occurs; never assume one `read` suffices.

### 10.3. Partial Writes

`write(fd, buf, n)` can write fewer than `n` bytes on sockets, pipes, full disks, or interrupts. Track bytes written and advance the slice rather than rewriting from byte 0.

**Caution:** failing after a partial write differs from an all-or-nothing guarantee. **File `write` is normally not a whole-document atomic transaction.**

### 10.4. Reading to EOF in Python

~~~python
import os

def read_all_bytes(path: str) -> bytes:
    fd = os.open(path, os.O_RDONLY)
    try:
        chunks = []
        while True:
            part = os.read(fd, 64 * 1024)
            if not part:
                break
            chunks.append(part)
        return b"".join(chunks)
    finally:
        os.close(fd)
~~~

This reads until **EOF**, handling short reads cleanly. Note the memory caveat: joining chunks into RAM **can exhaust memory on huge files**; stream or bound sizes instead.

### 10.5. `lseek`: Repositioning the Offset

On seekable regular files:

~~~c
lseek(fd, 0, SEEK_SET);  /* rewind to start */
lseek(fd, 5, SEEK_CUR);  /* advance from current offset */
lseek(fd, 0, SEEK_END);  /* move to end of file */
~~~

`SEEK_SET`, `SEEK_CUR`, and `SEEK_END` specify the **reference anchor**. Pipes and sockets do not support random offsets and return **`ESPIPE`**.

### 10.6. `pread` and `pwrite`

`pread(fd, buf, n, offset)` and `pwrite(..., offset)` on supporting platforms read/write **at an explicit offset** without touching the OFD's shared sequential offset.

This helps when multiple threads read disparate slices of one shared FD. Concurrent writes to **overlapping bytes**, interactions with `O_APPEND`, and durability guarantees still follow platform contracts.

## 11. Two `open`s vs. `dup` and **Shared Offsets**

One crucial distinction:

> **Opening the same path twice** creates **two distinct open file descriptions**; **duplicating an FD with `dup`** creates **two FDs referencing one shared open file description**.

### 11.1. Two Independent `open` Calls

~~~text
open("data.bin") → fd=3 → OFD A (offset 0) ──┐
                                             ├──> same file object
open("data.bin") → fd=4 → OFD B (offset 0) ──┘
~~~

Reading 2 bytes via `fd=3` advances **OFD A**'s offset to 2 without moving **OFD B**'s offset.

### 11.2. One `open`, Followed by `dup`

~~~text
open("data.bin") → fd=3 ──┐
                          ├──> OFD A (shared offset) → file object
dup(3)           → fd=4 ──┘
~~~

Reading via `fd=3` then `fd=4` **advances the exact same shared offset**.

### 11.3. Python Example Showing Shared Offsets

Assuming `sample.bin` contains `abcdef` with no concurrent writes:

~~~python
import os

fd1 = os.open("sample.bin", os.O_RDONLY)
fd2 = os.dup(fd1)
try:
    a = os.read(fd1, 2)
    b = os.read(fd2, 2)
    assert a == b"ab"
    assert b == b"cd"
finally:
    os.close(fd2)
    os.close(fd1)
~~~

These are **expected POSIX semantics** if you create `sample.bin` first.

### 11.4. Comparison Table

| Scenario | Same File Object? | Same Open File Description? | Shared Offset? |
|---|---|---|---|
| Calling `open(path)` twice, unchanged target | Yes | No | No |
| `dup(fd)` | Yes | Yes | Yes |
| `fork()` inheriting parent's FD | Yes | Yes, for inherited FDs | Yes |
| Two processes independently opening same name | Yes if pointing to same object | No by default | No |
| Hard links with different names, opened separately | Yes | No | No |

**Note:** sharing kernel offsets **does not sync independent Python user-space file buffers**. Mixing two buffered Python file wrappers around `dup` FDs causes buffer divergence.

### 11.5. File Status Flags vs. FD Flags

On POSIX, **file status flags** like `O_APPEND` belong to the **open file description** and are shared across `dup` copies. **Descriptor flags** like `FD_CLOEXEC` belong to **each individual FD table slot**, independent across `dup` copies.

Thus two FDs sharing an OFD do **not** share every FD-table attribute.

## 12. `fork`, `exec`, and Descriptor Inheritance

In POSIX:

- `fork()` copies the parent's FD table mappings into the child so inherited FDs point to the **same open file descriptions**.
- `exec` replaces the process's program image; FDs **not marked close-on-exec** remain open inside the new program.

### 12.1. Why Does `fork` Share Offsets?

~~~text
Before fork:
Parent fd3 → OFD #7, offset 10

After fork:
Parent fd3 ─┐
            ├→ OFD #7, offset 10
Child  fd3 ─┘
~~~

If parent reads 5 bytes, the shared offset becomes 15; child reads pick up from 15 rather than 10. Interleaved ordering depends on scheduling.

### 12.2. Close-on-Exec

Opening a secret file and spawning a child process risks **accidentally leaking file access** unless FDs close or carry `CLOEXEC`.

Good practices on POSIX/Linux:

- Open with **`O_CLOEXEC`** so the flag is set **atomically at FD creation**.
- Rely on modern non-inheritable defaults where supported.
- Pass only explicitly authorized FDs across `exec`.

Modern Python marks most newly created FDs non-inheritable by default, yet verify behavior across native libraries, Windows handles, and subprocess APIs.

### 12.3. Why Avoid "Open First, Then Set CLOEXEC" in Multithreaded Apps?

If another thread calls `fork`/`exec` during the window between **`open`** and **`fcntl(FD_CLOEXEC)`**, the new child inherits the FD unexpectedly. Atomic **`O_CLOEXEC`** closes that race window.

### 12.4. Lifetime and Ownership

Closing an inherited FD in the parent **does not close the child's FD slot**. The kernel frees the underlying OFD only once all referencing FDs across all processes close.

## 13. `close`, Resource Lifecycles, and FD Limits

`close(fd)` releases **the process's FD slot**, decrements kernel reference counts, and makes the integer available for reuse. It neither **deletes the file** nor guarantees **all bytes flushed durably to disk**.

### 13.1. FD Leaks

If every request opens a file or socket without closing it, open FDs climb monotonically:

~~~text
Request 1 → open → fd3 (forgot close)
Request 2 → open → fd4 (forgot close)
Request 3 → open → fd5 (forgot close)
...
Eventually → resource limit exhausted
~~~

Two classic POSIX errors:

- **`EMFILE`:** per-process open FD limit reached.
- **`ENFILE`:** system-wide open-file table limit reached.

"Too many open files" indicates descriptor exhaustion, **not disk capacity exhaustion**.

### 13.2. Python `with` Statement

~~~python
from pathlib import Path

path = Path("notes.txt")
with path.open("r", encoding="utf-8") as stream:
    first_line = stream.readline()

# On normal exit or exception, context manager closes stream.
~~~

`with` manages **file-object closure** cleanly, yet does not replace read/write/close error handling or call `fsync`.

### 13.3. Never Use an FD After `close`

~~~text
fd = open(A)  → fd 3
close(fd)     → fd 3 no longer owns A
fd2 = open(B) → kernel may reuse integer 3
~~~

If stale code writes to integer `3`, it corrupts **B** instead of A. Enforce strict ownership and invalidate handles immediately on close.

### 13.4. Never Blindly Retry `close`

On some OSes, `close` may report deferred I/O errors while **having already freed the FD slot** for reuse. Calling `close(fd)` a second time on a failed close risks closing a brand-new FD opened concurrently by another thread. Follow target OS `close` contracts and flush/sync beforehand where errors matter.

### 13.5. Does a File Persist After All FDs Close?

If directory entries still point to it, closing all FDs **leaves the file intact**. Once **all directory names are unlinked** and **all open references close**, the filesystem reclaims its space. **Existing name**, **open handle**, and **on-disk data** are three separate states.

## 14. Descriptors for `stdin`, `stdout`, `stderr`, Pipes, and Sockets

The name "file descriptor" misleads beginners into thinking it only refers to **regular files**. On POSIX, FDs handle diverse I/O objects.

### 14.1. Three Standard Streams

By POSIX convention on normal process launch:

| FD | Name | Conventional Purpose |
|---:|---|---|
| **0** | `stdin` | Standard input stream |
| **1** | `stdout` | Normal standard output |
| **2** | `stderr` | Diagnostic / error messages |

Any of these three can be **redirected or closed**. Never assume `stdout` is a screen or `stdin` is a keyboard.

### 14.2. Shell Redirection

~~~sh
program < input.txt > output.txt 2> errors.txt
~~~

Meaning:

- FD 0 reads from `input.txt`.
- FD 1 writes to `output.txt`.
- FD 2 writes to `errors.txt`.

The shell sets up FDs before launching the program, so `read(0, ...)` and `write(1, ...)` work identically whether attached to terminals or files.

### 14.3. Pipes: Byte Streams Between Processes

~~~sh
producer | consumer
~~~

The producer's `stdout` connects to the **pipe write end**, and the consumer's `stdin` connects to the **pipe read end**:

~~~text
Producer                 Kernel pipe                Consumer
  fd1 --write--> [ordered byte buffer] --read--> fd0
~~~

Pipes do not support random `lseek`. When all writers close and buffered bytes drain, readers observe **EOF**. When all readers close, writes trigger **`EPIPE` / `SIGPIPE`** per POSIX rules.

### 14.4. Sockets: Descriptors for Network I/O

POSIX sockets also appear as FDs:

~~~text
Server application
    |
    v
socket() → bind()/listen()/accept()
    |
    v
Accepted connection FD
    |
    +── read/recv → incoming bytes
    +── write/send → outgoing bytes
~~~

The peer lives across the network, not on disk. Over **TCP**, data forms an **unframed byte stream**, preserving no boundaries between `send` calls. Applications need explicit **framing protocols** for messages.

### 14.5. Why Is a Unified FD Interface Useful?

It allows programs to:

- Read files **or** pipes via uniform I/O calls.
- Pipe output cleanly into files or downstream commands.
- Multiplex many FDs in an event loop via `select`/`poll`/`epoll`/`kqueue`.

**Yet API similarity never erases semantic differences:** pipes/sockets cannot `seek`, streams lack fixed sizes, and socket `recv` does not align to whole messages.

## 15. Language File Objects vs. Kernel FDs

In Python:

~~~python
with open("notes.txt", "r", encoding="utf-8") as f:
    line = f.readline()
~~~

`f` is a **runtime file/stream object** wrapping an OS resource and adding:

- **Character decoding/encoding** between bytes and strings.
- **User-space buffering** to cut syscall count.
- Methods such as `readline`, `read`, `write`, `flush`, `close`.
- Text/binary modes and newline translation.

Where supported, `f.fileno()` returns the underlying **kernel FD**. Memory streams like `io.StringIO` mimic file APIs with **no kernel FD**.

### 15.1. Text Mode vs. Binary Mode

~~~python
with open("example.txt", "rb") as stream:
    raw = stream.read()             # bytes

with open("example.txt", "r", encoding="utf-8") as stream:
    text = stream.read()            # str
~~~

Binary mode returns raw `bytes`; text mode wraps `TextIOWrapper` to decode characters and handle newlines. **Byte offsets and character counts diverge** under multi-byte encodings like UTF-8.

### 15.2. `tell()` in Text Mode

On Python text streams, `tell()` returns an **opaque position cookie** valid for `seek()`, not a simple character index you can add/subtract freely.

Whenever doing exact byte offsets (binary formats or protocols), open in **binary mode** and manage byte offsets directly.

### 15.3. User Buffers vs. Kernel Offsets

A single `f.read(1)` may trigger a kernel `read(fd, 8192)` to fill the Python **read buffer** before handing back 1 byte/character. Thus the kernel OFD offset advances far ahead of what Python consumers read.

Calling raw `os.read(f.fileno(), 1)` afterward reads from the **kernel's ahead offset**, skipping buffered bytes. Never mix **buffered and unbuffered I/O** on one FD carelessly.

### 15.4. What Does `flush()` Do?

`f.flush()` pushes **user-space runtime buffers** down to the OS. It **does not guarantee disk durability**. On POSIX, persistence additionally requires `os.fsync(f.fileno())` after `flush()`, subject to hardware and filesystem contracts.

## 16. File Permissions, Directory Permissions, ACLs, and `umask`

On POSIX, objects carry **read (`r`)**, **write (`w`)**, and **execute (`x`)** bits for three scopes:

1. **Owner**.
2. **Group**.
3. **Others**.

Example:

~~~text
-rw-r-----   1 learner staff  2048 notes.txt
~~~

Unix notation breakdown:

- `-`: regular file.
- `rw-` for owner: read/write.
- `r--` for group: read-only.
- `---` for others: none of these bits granted.

### 16.1. Directory `x` Does Not Mean "Run Directory"

| Bit on Directory | General Meaning |
|---|---|
| `r` | List entry names inside the directory |
| `w` | Add, remove, or rename directory entries (with appropriate traverse/sticky rules) |
| `x` | **Search/traverse**: look up names and traverse through the directory |

Unlinking a file with `unlink` is governed primarily by **write + traverse permissions on the parent directory** (plus sticky bits), not write permission on the file's contents.

Hence a user denied write access to a file itself may still **delete its directory entry** if granted write access to its parent directory.

### 16.2. `umask` Shapes Newly Created Modes

If a program creates a file requesting `0666` under a standard POSIX `umask=0022`:

\[
0666\ \&\ \neg 0022=0644.
\]

This yields owner read/write, group/others read. That applies **to newly created base bits**; default ACLs, filesystems, and OS policies interact too. Never rely on `umask` alone as your entire permission architecture.

### 16.3. ACLs, Groups, and Capabilities

Modern OSes also enforce **Access Control Lists (ACLs)**, supplementary groups, capabilities, sandboxes, and MAC policies. Whether `open` succeeds depends on **effective process credentials at check time**, not solely the summary bits printed by `ls -l`.

### 16.4. TOCTOU in Permission Checks

~~~python
import os

if os.access(path, os.W_OK):
    with open(path, "w") as f:
        f.write("data")
~~~

is unsafe across trust boundaries. Between `os.access` and `open`, the target path or effective credentials may swap. Rather than **checking then assuming nothing changed**, **attempt the operation directly and handle errors**, pairing with descriptor-based checks where needed.

## 17. `stat`, `fstat`, and Object Metadata

Common POSIX metadata calls:

- `stat(path)`: resolves path, follows trailing symlinks, returns target metadata.
- `lstat(path)`: inspects a trailing symlink itself instead of following it.
- `fstat(fd)`: inspects the **already opened object** via FD with zero path re-lookup.

### 17.1. Why Is `fstat(fd)` Particularly Valuable?

Suppose you open `/data/input.bin`, then another process swaps `input.bin` for a new file. `fstat(fd)` still describes **the exact file object your FD holds**, whereas `stat("/data/input.bin")` now describes the **replacement object**.

### 17.2. File Size vs. Physical Allocation and Durability

`st_size` normally reports **logical byte length** of a regular file. It does **not** tell you:

- Actual physical blocks allocated.
- Whether bytes have been `fsync`ed.
- Physical contiguity on disk.
- Whether another writer is appending concurrently.

Sparse files can show huge `st_size` while consuming far fewer physical blocks.

### 17.3. Timestamps Are Not Perfect Transaction Clocks

Metadata tracks **`mtime`** (content modified), **`ctime`** on POSIX (inode status/metadata changed), and **`atime`** (last accessed) depending on mount/FS rules.

**Never mistake `ctime` for "creation time"** on POSIX. Some systems expose **birth/creation time** via a separate field without uniform cross-OS naming.

Timestamps vary in resolution and update policy and can jump with clock adjustments. Never rely on `mtime` alone for business ordering; use explicit **versioning or transactions**.

### 17.4. Verifying Object Type After Open

In Python:

~~~python
import os
import stat

fd = os.open("example.txt", os.O_RDONLY)
try:
    metadata = os.fstat(fd)
    if not stat.S_ISREG(metadata.st_mode):
        raise ValueError("Expected a regular file")
finally:
    os.close(fd)
~~~

This binds type validation to **the exact open FD** (avoiding opening a FIFO/device blocking indefinitely on wrong expectations if paired with nonblocking open flags where appropriate). It still does not stop **concurrent writes while reading**; use locking or snapshots where consistency matters.

## 18. `rename`, `unlink`, and "Deleting an Open File"

Renames and unlinks operate inside **directory namespaces**.

### 18.1. `rename` Swaps Directory Entries

Within the same POSIX filesystem, `rename("temp.txt", "current.txt")` atomically swaps the directory entry without copying file bytes.

Processes already holding an FD to the old `current.txt` keep accessing the **old object**, while processes opening `current.txt` afterward see the **new object**:

~~~text
Before:
  current.txt → File A
  temp.txt    → File B
  Old FD ──────> File A

After rename(temp.txt, current.txt):
  current.txt → File B
  Old FD ──────> File A (while valid references exist)
~~~

Unlike stricter Windows sharing defaults, POSIX permits renaming/unlinking open files routinely. Never assume identical open-file rename/delete behavior across OSes and file sharing modes.

### 18.2. `unlink` Removes a Name, Not Bytes Instantly

~~~text
fd = open("/tmp/work.dat")
unlink("/tmp/work.dat")
read(fd, ...)  # still succeeds on POSIX while fd remains open
close(fd)
~~~

On POSIX, after `unlink`, new `open`s cannot find the path, yet existing FDs keep reading/writing the unlinked inode until all **links and open references drop**, allowing space reclamation.

**Note: `unlink` is NOT secure erasure.** Snapshots, backups, caches, journals, and SSD wear-leveling can retain old copies; `unlink` only manages namespace and OS object lifetimes.

### 18.3. Why Log Rotation Is Trickier Than It Looks

An app holds an open FD to `app.log`. A log rotator executes:

~~~text
app.log  → app.log.1
~~~

After renaming, the app **keeps writing via its old FD** into what is now named `app.log.1`, never switching to a newly created `app.log` automatically.

To switch files cleanly, the app must **reopen** on rotation signal or follow a coordinated protocol. Naive "copy-truncate" risks losing or duplicating lines under concurrent writes.

### 18.4. `rename` Alone Does Not Guarantee Durability

Durable file replacement patterns typically:

1. Write full new contents into a **temp file on the same filesystem**.
2. Sync the temp file as required.
3. **Rename** temp over target.
4. Sync the **parent directory** where required so directory entry updates survive crashes.

**Atomic name replacement** alone does not prove bytes hit non-volatile storage safely.

## 19. Atomicity, Consistency, and Durability: Three Distinct Questions

When writing files, separate three properties:

1. **Atomicity:** can another reader observe a "half-written" state?
2. **Consistency:** do contents satisfy formatting and application invariants?
3. **Durability:** after power loss or crash, do committed changes persist?

None of these three **automatically implies the others**.

### 19.1. A Plain `write` Is Not a Whole-File Transaction

Writing JSON with:

~~~python
with open("settings.json", "w", encoding="utf-8") as f:
    f.write('{"enabled": true, "port": 8080}')
~~~

**truncates the existing file right on open**. Crashing before writing finishes leaves `settings.json` empty or truncated.

### 19.2. Write Temp File Then Replace

A standard pattern to prevent exposing partial files is **writing a temp file in the same directory/filesystem**, syncing, and calling **`os.replace`**:

~~~python
from pathlib import Path
import os
import tempfile

def replace_text_file(path: Path, text: str) -> None:
    path = Path(path)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{path.name}.",
        dir=path.parent,
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except FileNotFoundError:
            pass
        raise
~~~

**Scope notes:**

- `mkstemp` creates a unique temp file atomically with an open FD, avoiding guess-and-open races.
- Placing it in **`path.parent`** ensures same-filesystem `os.replace`.
- `flush` pushes Python buffers to OS; `fsync` requests flushing file data/metadata to storage.
- `os.replace` swaps the directory entry per platform semantics.

This is **not a complete crash-safe atomic library for every OS/FS**. On POSIX, durable renames also typically `fsync` the **parent directory FD**; Windows and network filesystems have distinct locking/replace semantics; and this snippet does not preserve original permissions/ACLs/xattrs or serialize two concurrent writers.

### 19.3. What Does `fsync` Guarantee?

On POSIX, `fsync(fd)` requests synchronizing dirty file data and required file metadata down to storage per OS/FS contracts—unlike Python `flush`. Final durability still depends on hardware write caches, filesystem mount options, and error handling.

`fsync` on a **file** does not flush **parent directory rename entries** across all filesystems; sync parent directories explicitly where power-loss name durability matters.

### 19.4. What Does Atomic `rename` Mean?

Within one filesystem under compliant POSIX semantics, `rename` is **atomic for name lookups**: concurrent lookups see either the old object or the complete new object, never a missing gap or half-written file.

It does **not** mean:

- The sequence `write temp → fsync → rename → fsync dir` forms a distributed transaction.
- New contents survive power loss without proper sync steps.
- Concurrent updaters avoid **lost updates**.
- Processes holding the old FD magically switch to the new file.

### 19.5. `O_APPEND` and Concurrent Logging

On POSIX filesystems, `O_APPEND` couples seeking to EOF and writing so concurrent writers do not overwrite each other's offsets per filesystem contract. Still:

- One **application log record** might span **multiple** `write` calls.
- Multiple processes can interleave fragments across separate writes unless coordinated.
- Network filesystems (e.g., NFS) may emulate append with weaker guarantees.
- **Atomic append is not durable append.**

For uncorrupted ordered logs, rely on **a dedicated writer/protocol**, not `O_APPEND` alone.

## 20. Common I/O Errors and Classification

File calls **cross into external OS/hardware state**, so syscalls fail or finish partially in many ways.

| Typical POSIX Error | General Meaning | Illustrative Scenario |
|---|---|---|
| **`ENOENT`** | Path component or target missing | Opening non-existent file to read |
| **`EACCES`** | Insufficient access permissions | Missing directory search or read/write rights |
| **`EPERM`** | Operation forbidden by policy/ownership | Unauthorized metadata modification |
| **`ENOTDIR`** | Expected directory component is not a directory | `file.txt/child` |
| **`EISDIR`** | Object is a directory where non-directory required | Opening a directory for file write |
| **`EEXIST`** | Name already exists under exclusive create | `O_CREAT \| O_EXCL` collision |
| **`EBADF`** | Invalid FD or mode mismatch | Calling `read` on a closed FD |
| **`EMFILE`** | Process FD limit exhausted | Descriptor leak |
| **`ENFILE`** | System-wide open-file limit exhausted | Machine-wide descriptor exhaustion |
| **`ENOSPC`** | No space left on filesystem/device | Writing onto a full disk or inode exhaustion |
| **`EDQUOT`** | Disk quota exceeded | User/group quota exhausted |
| **`EINTR`** | Syscall interrupted by signal | Blocking I/O interrupted |
| **`EPIPE`** | Writing to pipe with no readers | Consumer closed pipe read end |
| **`ESPIPE`** | Seek on unseekable resource | `lseek` on a pipe or socket |
| **`EXDEV`** | Cross-filesystem operation disallowed | `rename` across two mounts |
| **`ELOOP`** | Too many symlink levels or cycle | Symlink cycle |

**Note:** exact error codes depend on OS, syscall, and filesystem. For example, an inaccessible parent directory can yield `EACCES` rather than leaking whether a file exists (`ENOENT`).

### 20.1. Python Exception Handling

~~~python
from pathlib import Path

def read_configuration(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    # Never swallow all OSError into "no config":
    # permissions, I/O errors, and decoding failures need distinct policies.
~~~

Here `None` specifically means **file missing**, never hiding permission or disk errors behind broad `except Exception: return None`.

### 20.2. Retries Are Not Always Safe

Interrupted `read`s can retry cleanly. Yet if `write` accepted **partial bytes** and an app retries the **entire buffer**, bytes duplicate. Always resume from **confirmed written offsets**.

On network/remote storage, timing out after a write does not prove the write failed remotely. Critical workflows require **idempotency, transactions, or explicit acknowledgments**.

## 21. Path Traversal and Trust Boundaries

Suppose a web server stores uploads under:

~~~text
/srv/uploads/
~~~

An API builds paths via naive string concatenation:

~~~python
root = "/srv/uploads"
path = root + "/" + user_supplied_name
~~~

Submitting `../../private/secrets.txt` escapes the intended root once resolved. That vulnerability is **path traversal**.

### 21.1. `startswith` Prefix Checks Are Insufficient

A brittle check:

~~~python
if candidate_path.startswith("/srv/uploads"):
    open(candidate_path, "rb")
~~~

`/srv/uploads-private/file.txt` starts with `"/srv/uploads"` yet sits completely outside `/srv/uploads/`! Combined with `..`, symlinks, and case rules, raw string prefix matching fails badly.

### 21.2. Path Normalization and Its Limits

`Path.resolve()` or `realpath()` resolves symlinks and `..` **at the instant called**. Reopening the resulting path string afterward remains vulnerable if another actor swaps a directory/symlink in between:

> **Verifying "path sits inside root" at check time does not guarantee "the opened target sits inside root" when directory trees can mutate concurrently.**

This is **filesystem-level TOCTOU**.

### 21.3. Shrinking Attack Surface

Whenever an API only needs a **single filename** rather than arbitrary subpaths:

1. Require input to be a **single filename component**.
2. Reject `.`, `..`, path separators, and disallowed characters.
3. Prefer **server-generated IDs** (e.g., UUIDs) over user-supplied names.
4. Open relative to a **trusted directory FD**.
5. Disallow trailing symlinks where needed (`O_NOFOLLOW`).
6. Validate object type **after open** via `fstat`.
7. Run services under **least-privilege OS accounts**.

Server-generated fixed identifiers are far simpler and safer than ad-hoc string sanitization filters.

### 21.4. `openat` and Directory FDs

On POSIX, *descriptor-relative* APIs resolve paths starting from an **open directory FD**. In Python on supporting OSes:

~~~python
import os
import re
import stat

SAFE_NAME = re.compile(r"[A-Za-z0-9_-]{1,64}\.txt\Z")

def open_trusted_record(root: str, name: str) -> int:
    if SAFE_NAME.fullmatch(name) is None:
        raise ValueError("Invalid record name")

    required = ("O_DIRECTORY", "O_NOFOLLOW")
    if not all(hasattr(os, flag) for flag in required):
        raise NotImplementedError("Requires compatible POSIX APIs")

    dirfd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fd = os.open(
            name,
            os.O_RDONLY | os.O_NOFOLLOW,
            dir_fd=dirfd,
        )
    finally:
        os.close(dirfd)

    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("Not a regular file")
        return fd
    except BaseException:
        os.close(fd)
        raise
~~~

**Explicit scope of this example:**

- Accepts only single-segment `ABC_123.txt` names; **disallows `/` and nested directories**.
- `dirfd` pins the opened base directory regardless of process CWD shifts.
- `O_NOFOLLOW` blocks trailing **symlinks** on supporting platforms.
- `fstat(fd)` verifies the **actually opened object**.
- **Caller owns the returned FD** and must close it with `os.close`.

This is **not a universal filesystem sandbox**: it does not defend against hostile `root` paths, mounts, hard links inside `root`, or concurrent edits after open. For nested paths on Linux, newer APIs like `openat2` expose flags such as `RESOLVE_BENEATH`, `RESOLVE_IN_ROOT`, and `RESOLVE_NO_SYMLINKS`; never assume plain Python `open()` enforces those guarantees.

### 21.5. Symlink Races and `O_NOFOLLOW`

`O_NOFOLLOW` on `open` typically applies only to the **final path component**, not symlinks inside **intermediate directories**. That is why the snippet restricts input to a single separator-free filename opened via `dirfd`.

Handling multi-component paths safely requires **stepping component-by-component with `dirfd`** or strict kernel resolution flags.

## 22. Temporary Files, Open Files, and App Lifecycles

Temp files appear in archive extraction, uploads, exports, and atomic file replacement.

### 22.1. Why Never Predict `/tmp/data.tmp`?

Hardcoding `/tmp/data.tmp` collides across processes and lets attackers pre-create a symlink in shared writable `/tmp` directories. Use **atomic unique temp-file APIs**:

~~~python
import tempfile

with tempfile.TemporaryFile(mode="w+b") as stream:
    stream.write(b"temporary content")
    stream.seek(0)
    data = stream.read()
    assert data == b"temporary content"
~~~

`TemporaryFile` manages an **unlinked or auto-cleaned temp file** without exposing guessable names. Exact OS mechanics vary across POSIX and Windows.

### 22.2. How Does `NamedTemporaryFile` Differ?

`tempfile.NamedTemporaryFile` gives a **visible path** for external tools; however, **reopening, delete-on-close, and concurrent sharing** behave differently between POSIX and Windows. Check platform semantics (e.g., `delete_on_close` vs. `delete`) rather than assuming external processes can reopen an open temp file identically everywhere.

### 22.3. Using Temp Names Does Not Guarantee Crash Cleanup

Named temp files left by a hard-killed process stay on disk until swept unless unlinked immediately on POSIX. Design **periodic temp cleanup, size quotas, and sensitive-data hygiene** for temp directories.

### 22.4. Upload Request Lifecycle

~~~text
HTTP upload
   |
   v
Receive bytes from socket FD
   |
   v
Stream into temp file (separate FD)
   |
   v
Validate size, format, and business invariants
   |
   v
Sync if needed → rename/publish target name
   |
   v
Record business metadata → respond to client
~~~

This pipeline spans **multiple failure boundaries**: socket disconnects, disk full, invalid payload, failed rename, DB commit failure, or lost HTTP responses after commit. Never treat the whole flow as a single atomic `write`.

## 23. Files, Databases, WALs, and Transactions

Databases build on OS storage primitives: opening files, block/page reads and writes, syncing, renames, locks, `mmap`, or direct I/O.

### 23.1. A Database Is Not "Just One Big JSON File"

A database solves:

- Concurrent multi-user updates.
- Integrity constraints and transactions.
- Crash recovery.
- Keyed indexes for fast queries.
- Visibility ordering and consistency guarantees.

Plain `open`, `read`, and `write` alone provide none of these automatically.

### 23.2. Write-Ahead Logging (WAL)

Databases commonly append recovery records into a **write-ahead log** before publishing/overwriting main data pages:

~~~text
Transaction wants to modify data
       |
       v
Write required recovery log records
       |
       v
Sync log at required durability point
       |
       v
Commit transaction / apply updates per protocol
       |
       v
After crash, replay/undo via log to restore consistency
~~~

This is a **conceptual WAL model**, not any single engine's implementation. Ordering log syncs before main-page updates enables clean undo/redo recovery and checkpointing.

### 23.3. Why Isn't an FD Already a Transaction?

An FD only accesses one open object. It provides zero:

- Isolation between transactions.
- Multi-record or multi-file atomic commits.
- Business rollback.
- Cross-machine replication.

Use **database transactions** or dedicated protocols whenever ACID properties matter; `O_APPEND` or `fsync` does not turn a flat file into an ACID database.

### 23.4. File Locks and Limits

Unix systems offer **advisory locks** (`flock`, `fcntl`), coordinating **cooperating processes** without stopping uncooperative processes from writing straight to the file.

Lock scoping **per process, per OFD, or per byte range** varies sharply across `fork`, `close`, and network filesystems. Using file locks without understanding release and inheritance rules causes silent races or deadlocks.

### 23.5. Memory Mapping (`mmap`)

`mmap` maps file pages directly into virtual memory so reads/writes look like memory access. Still:

- Page faults trigger on untouched pages.
- Cross-thread/process synchronization remains required.
- Concurrent truncation causes faults/errors depending on OS.
- Memory stores are not guaranteed persisted immediately to disk without explicit sync contracts (`msync`/flush rules).

`mmap` is a **mapping mechanism**, never an automatic transaction engine.

## 24. File Access Costs: From Path Lookup to Bytes

Total latency of `open → read → close` includes:

\[
T_{\text{total}}
=T_{\text{lookup}}
+T_{\text{open}}
+T_{\text{read}}
+T_{\text{close}}
+T_{\text{overhead}}.
\]

This is a **conceptual breakdown**, not an additive identity across overlapped/cached pipelines.

### 24.1. Long Path Resolution

A path with `k` components resolves `k` steps:

~~~text
/a/b/c/d/file
~~~

While lookup work scales with `k` in uncached models, real costs depend heavily on **dentry/inode caches, directory indexes, symlinks, mounts, and network FS round-trips**. Never claim "5 path components always equals 5 disk reads."

### 24.2. Dentry/Inode Caches and the Page Cache

The kernel caches:

- **Directory lookup entries (dentries)**.
- **Object metadata (inodes)**.
- **File data pages (page cache)**.

A second read hits RAM instead of SSD/HDD. Benchmarks claiming to test "disk reads" often measure **warm page cache** unless caches are flushed/controlled cleanly.

### 24.3. Sequential vs. Random I/O

Sequential reads trigger filesystem **readahead/prefetch**. Scattered small random reads cause extra lookups and queue trips depending on device and caching.

While SSDs eliminate mechanical HDD seek penalties, **random I/O still pays overhead** across syscalls, Flash Translation Layers, queues, and cache misses.

### 24.4. Batching I/O Calls

Issuing one-byte syscalls:

~~~text
read(fd, 1) × 1,000,000 calls
~~~

burns orders of magnitude more kernel boundary overhead than buffered blocks:

~~~text
read(fd, 64 KiB) until EOF
~~~

Optimal block sizes depend on source, latency targets, and framing/backpressure on network streams.

### 24.5. The Cost of Millions of Tiny Files

Storing every tiny event in its own file inflates:

- Directory entries and inode metadata.
- Lookup/create/unlink syscall rates.
- Metadata sync overhead.
- Random I/O pressure.

Logs often benefit from batched/append formats, while keyed queries belong in a **database/index**. Pick storage layouts by **access patterns and invariants**, not just `open()` simplicity.

## 25. Practical Problem: Safe, Verifiable Report Exports

Suppose a service generates CSV reports per request requiring:

1. Validated source query data.
2. No overwriting another request's report.
3. Readers never observe a **half-written** report.
4. Failures leave any existing prior report uncorrupted.
5. Temp resources always close and clean up.

### 25.1. Responsibility Flow

~~~text
Query validated data from database
          |
          v
Format CSV rows incrementally / bounded stream
          |
          v
Assign safe server-generated report ID
          |
          v
Create temp file inside trusted export directory
          |
          v
Write bytes → flush/fsync per durability policy
          |
          v
Rename / publish under target contract
          |
          v
Record business metadata and return URL/ID
~~~

### 25.2. Risk and Mitigation Table

| Risk | Root Cause | Design Mitigation |
|---|---|---|
| User sends `../../secret` | Path traversal | Accept only fixed IDs/names and safe path/dirfd handling |
| Two requests pick same temp name | File creation race | `mkstemp`, `O_EXCL`, or unique server IDs |
| Mid-write crash | Truncated output | Write temp file, then atomic rename/replace |
| Crash/power loss right after write | Unflushed caches/buffers | File and parent-dir `fsync` per durability policy |
| Massive report size | RAM or disk exhaustion | Streaming writes, size caps, `ENOSPC` handling |
| Leaked FDs on exceptions | Missing close paths | Context managers/`finally` and failure tests |
| Two writers overwrite same report | Lost updates | Versioning, locks, or DB transactions |
| Sensitive report contents | Overly broad modes | Least-privilege modes/ACLs and authorized downloads |

### 25.3. Two Naming Strategies

**Strategy A — unique name per request** (`report-<ID>.csv`): avoids overwrites cleanly with unique IDs and exclusive creation checks.

**Strategy B — updating `latest.csv`**: publishes via atomic rename, yet readers opening `latest.csv` **before vs. after the rename** observe different versions; document versioning expectations explicitly.

### 25.4. When to Prefer Object Storage Over Local Filesystems

Across multiple servers or large shared media, object storage exposes **keyed object PUT/GET APIs**, durability guarantees, and conditional updates per cloud contract. Object keys are **not POSIX paths**, and local `rename`/`append` semantics often do not exist or behave differently.

Never assume object storage implements local POSIX `rename` semantics identically.

## 26. Misconceptions to Eliminate

| Misconception | Why It Is Wrong | Correct Mental Model |
|---|---|---|
| "A file is its path string." | Paths are just lookup expressions | Separate names, objects, opens, and FDs |
| "Two different names are always two files." | Hard links can point to one inode | Compare object identities in valid scope |
| "Symlinks work just like hard links." | Symlinks store separate target paths | Understand symlink resolution rules |
| "Absolute paths mean the exact same file everywhere." | Namespaces, mounts, and OSes differ | Resolve within process mount namespace |
| "`..` can always be stripped lexically." | Symlinks and mounts shift targets | Separate lexical normalization from OS resolution |
| "`open` returns the inode number." | POSIX `open` returns a process FD | FD → OFD → file object |
| "FD 3 is always the app log." | Closed FDs get reused | Track explicit ownership and lifetimes |
| "Opening the same name twice shares the offset." | Separate `open`s create distinct OFDs | Separate `open` from `dup`/`fork` |
| "`dup` makes an independent offset copy." | `dup` shares one OFD | Reading one FD advances the shared offset |
| "`close` deletes the file." | `close` frees the FD slot, not the name | `unlink` removes directory entries |
| "`unlink` always wipes data immediately." | Open FDs or hard links keep it alive | Separate link count from open references |
| "Every FD supports `lseek`." | Pipes and sockets lack file offsets | Check resource type before seeking |
| "`read(n)` always returns `n` bytes." | Short reads and EOF occur | Loop per protocol contract |
| "`write(n)` always writes `n` bytes." | Partial writes and errors occur | Check returned byte counts |
| "`flush` means safe across power loss." | `flush` pushes runtime buffers only | Understand `fsync` and metadata sync |
| "Atomic `rename` equals durable." | Name swap differs from disk persistence | Separate atomicity from durability |
| "`O_APPEND` makes every log record atomic." | Multi-write records and NFS vary | Design structured log writers/protocols |
| "File write bits govern `unlink`." | Parent dir write/traverse & sticky bits govern | Understand directory permissions |
| "`stat(path)` describes the open FD object." | Path may swap between calls | Use `fstat(fd)` to inspect the open object |
| "`ctime` is file creation date on POSIX." | `ctime` tracks inode metadata change time | Look for dedicated birth/creation fields |
| "Prefix checking locks down a directory." | Symlinks, `..`, fake prefixes, TOCTOU | Constrain single names, `dirfd`, and kernel flags |
| "`O_NOFOLLOW` guards every path segment." | Guards only the trailing component | Validate intermediate components or use `dirfd` |
| "Timestamps make safe temp filenames." | Collisions and races occur | Use atomic temp-file creation APIs |
| "Holding an FD grants every operation." | Open mode, object type, and policy constrain | Honor open flags and object contracts |
| "A 1 GiB file occupies 1 GiB of SSD blocks." | Sparse holes, compression, dedup differ | Separate logical `st_size` from physical usage |
| "Using file APIs gives DB transactions." | Files lack multi-record isolation/rollback | Use a DB or explicit WAL protocols |
| "A file path maps straight to SSD blocks." | Page cache, VFS, mounts, tmpfs interpose | Understand filesystem abstraction layers |

## 27. Design Workflow for File & Resource Features

When building features that **read config, append logs, accept uploads, or export reports**, step through:

**Step 1 — Identify resource type.** Regular file, directory, socket, pipe, device, object storage, or DB row? Never apply `lseek` or rename semantics blindly to sockets or object storage.

**Step 2 — Identify path origin.** Trusted config, server-generated ID, or untrusted user input? Untrusted inputs demand **namespace isolation and strict validation**.

**Step 3 — Pin base directory.** Avoid fragile dependence on mutable CWD. Use **`dirfd`** or capability APIs where crossing trust boundaries.

**Step 4 — Pick open flags cleanly.** Read, exclusive create, overwrite, append, or read/write? Separate `O_CREAT|O_EXCL`, `O_TRUNC`, and `O_APPEND` intentionally.

**Step 5 — Apply least privilege.** Run under scoped OS accounts; avoid wide permissions or `0777` workarounds.

**Step 6 — Define FD ownership and lifetime.** Who opens, who closes, does it inherit across `exec`, and do exception paths clean up?

**Step 7 — Specify I/O semantics.** Fixed `N` bytes or read-to-EOF? Short reads/writes? Random seek or `pread`? Text vs. binary mode?

**Step 8 — Handle concurrency.** Concurrent readers/writers? Versioning, locking, exclusive create, append framing, or transactions to prevent lost updates?

**Step 9 — Separate atomicity from durability.** Need temp-file + replace to hide partial states? Need `fsync` on file and parent directory against power loss?

**Step 10 — Classify errors meaningfully.** Distinguish missing files, permissions, full disk/quota, disconnects, bad encodings, invalid payloads, and timeouts.

**Step 11 — Test edge cases.** Empty files, long paths, symlinks, denied permissions, concurrency, crashes, huge inputs, Unicode, and file replacement mid-read.

**Step 12 — Measure against workload.** Count syscalls, cache hits, metadata ops, FD limits, and sync overhead; pick files, DBs, or object storage accordingly.

### 27.1. Quick Decision Table

| Need | Suitable Design |
|---|---|
| Read small config file | Context manager, explicit encoding, classified error handling |
| Read huge binary file | Chunked streaming, bounded RAM, EOF loop |
| Create file without overwriting | `O_CREAT \| O_EXCL` or safe temp APIs |
| Publish complete updated file | Same-FS temp file + replace + required sync |
| Multi-user record updates | DB transactions or explicit coordination protocol |
| Multi-source log appending | Centralized writer/framed records, rotation & durability plan |
| Spawn child subprocess | Controlled stdin/stdout/stderr, `CLOEXEC` hygiene |
| Open file in trusted dir | Allowlisted single name + `dirfd` + `O_NOFOLLOW` + `fstat` |
| Network byte transfers | Sockets, framing, short-read/write loops, timeouts |
| Shared files across servers | Object storage / distributed FS with documented contracts |

### 27.2. Contract Thinking: Inputs, Outputs, Side Effects

For `save_report(report_id, contents)`:

- **Preconditions:** valid `report_id`? Bounded `contents`? Caller authorized?
- **Side effects:** which names created/replaced, bytes written, metadata altered?
- **Success postconditions:** complete file published per contract?
- **Failure postconditions:** prior file untouched? Temp artifacts cleaned up?
- **Concurrency:** two concurrent calls for the same ID?
- **Durability:** OS cache, `fsync`, or replicated store?
- **Source of truth:** DB metadata vs. filesystem state kept consistent?

Treating `open/read/write` as **stateful contracts** beats treating them as bare API syntax.

## 28. Practice Exercises

Unless Windows or Python is specified, use **standard POSIX/Linux semantics**. These are **analytical exercises** requiring no filesystem mutations.

**Exercise 1 — Name or Object?** Why isn't `/data/report.txt` itself the file object? If renamed to `/data/report-old.txt`, must data be copied to a new inode?

**Exercise 2 — Directories and Paths.** Given:

~~~text
/home/minh/
├── docs/
│   └── lesson.txt
├── logs/
│   └── today.log
└── note.txt
~~~

with CWD=`/home/minh/docs`, resolve `../note.txt`, `./lesson.txt`, and `../logs/today.log`.

**Exercise 3 — CWD.** Can the exact same string `data.csv` open two different files across two runs? Name two contexts causing that.

**Exercise 4 — Windows Paths.** Why must `C:report.txt` not be treated identically to `C:\report.txt` under Win32 rules?

**Exercise 5 — Extensions.** If a file named `photo.jpg` contains UTF-8 text, does the OS force its contents to become a valid JPEG?

**Exercise 6 — Hard Links.** `a.txt` and `b.txt` are hard links to one file. Writing `"new"` via `b.txt` reveals what when reading `a.txt`? After `unlink("a.txt")`, does `b.txt` vanish?

**Exercise 7 — Symlinks.** `/app/current` is a symlink storing `releases/v2` inside `/app`. Where does `/app/current/config.json` resolve assuming targets exist?

**Exercise 8 — Symlink Metadata.** To inspect **the trailing symlink itself** without dereferencing the target, call `stat` or `lstat` on POSIX?

**Exercise 9 — Mounts.** If `/mnt/archive` is a separate filesystem, what error can `rename("/tmp/new", "/mnt/archive/new")` fail with? Why isn't it a single atomic FS rename?

**Exercise 10 — FDs Differ from Inodes.** A process opens `notes.txt` and receives `fd=3`. Is `3` the disk inode number, and can it serve as a global system-wide ID?

**Exercise 11 — Open Flags.** To overwrite an old file from byte 0, which flag combination fits: `O_WRONLY|O_CREAT|O_TRUNC` or `O_WRONLY|O_APPEND`? What is the chief risk of overwriting?

**Exercise 12 — Exclusive Creation.** Why does checking `exists(path)` before `open(path, O_CREAT)` suffer a race? Which flag pair resolves check-and-create safely?

**Exercise 13 — Sequential Offset.** A file holds `abcdefgh`, starting at offset 0. Reading 3 bytes then 2 bytes on one FD yields which strings and what final offset?

**Exercise 14 — EOF.** On a regular file at EOF, `read(fd, buffer, 100)` returns 0. Does that mean the file ends with a `0x00` byte? Explain.

**Exercise 15 — Short Reads.** On a TCP socket, `recv(4096)` returns 500 bytes. Can you conclude the connection closed? What must the app do if the protocol needs 4096 bytes?

**Exercise 16 — Partial Writes.** `write(fd, payload, 1000)` returns `600`. If the app immediately retries **all 1000 bytes**, what corruption occurs?

**Exercise 17 — Two Independent Opens.** Independently open `abcdef` twice as `fd1` and `fd2`. Read 2 bytes from `fd1`, then 2 bytes from `fd2`. Without external edits, what does each return?

**Exercise 18 — `dup`.** Open `abcdef` once as `fd1`, then `fd2 = dup(fd1)`. Read 2 bytes from `fd1`, then 2 bytes from `fd2`. How does this differ from Exercise 17?

**Exercise 19 — `fork`.** After `fork`, parent and child inherit an FD from one regular-file `open`. Why can parent reads shift where child reads start?

**Exercise 20 — Close-on-Exec.** If a server opens a secret FD then launches a subprocess, what does `O_CLOEXEC` do? Does it close the FD on `fork` itself?

**Exercise 21 — Close and Reuse.** Why is writing to `fd=3` after `close(3)` dangerous if another thread just opened a socket?

**Exercise 22 — Standard Streams.** In `program < in.txt > out.txt 2> err.txt`, what resources attach to FDs 0, 1, and 2?

**Exercise 23 — Pipes.** Why doesn't `lseek` work on pipes like on regular files? When all pipe writers close and buffered bytes drain, what do readers observe?

**Exercise 24 — TCP Stream.** A sender calls `send("ABC")` then `send("DEF")`. Is the TCP receiver guaranteed two `recv` calls returning `"ABC"` then `"DEF"`?

**Exercise 25 — Text vs. Binary.** Why shouldn't `tell()` on a Python text stream be treated casually as "Unicode characters read"? Which mode fits exact byte offsets?

**Exercise 26 — Directory Permissions.** A user holds read rights on a file yet lacks search (`x`) rights on a parent directory. Will opening via absolute path succeed?

**Exercise 27 — Unlinking.** Why do parent directory write permissions govern `unlink("file")` even when the file itself is read-only?

**Exercise 28 — `stat` vs. `fstat`.** A process opens `/data/current`, then another process replaces `current` with a new file. Do `stat("/data/current")` and `fstat(fd)` still describe the same object?

**Exercise 29 — `ctime`.** On POSIX, why shouldn't `st_ctime` always be interpreted as original creation timestamp?

**Exercise 30 — Log Rotation.** An app writes to `app.log` via an open FD. Another tool renames it to `app.log.1` and creates a new `app.log`. Where do the app's next writes via its existing FD land on POSIX?

**Exercise 31 — Unlinking Open Files.** After unlinking the last name of a file, why can a process holding an open FD keep reading it?

**Exercise 32 — Atomicity.** Opening `settings.json` directly with `"w"` and crashing mid-write causes what failure? Outline steps to publish the new file safely.

**Exercise 33 — Durability.** Distinguish `file.flush()`, `os.fsync(fd)`, and `os.replace(old, new)`. Which extra sync step helps name durability survive power loss on POSIX?

**Exercise 34 — `O_APPEND`.** Why doesn't `O_APPEND` on two processes guarantee that multi-write **long log records** stay unbroken?

**Exercise 35 — FD Errors.** Distinguish **`EMFILE`**, **`ENFILE`**, **`ENOSPC`**, and **`EDQUOT`**. Which triggers first when leaking thousands of sockets?

**Exercise 36 — TOCTOU.** An app checks `path.startswith("/srv/uploads")` then opens the file. Give two escape flaws and a stronger design.

**Exercise 37 — Untrusted Filenames.** When only single names like `ABC_123.txt` in a fixed folder are needed, why is an allowlisted **single filename** + `dirfd` far safer than arbitrary subpaths?

**Exercise 38 — Sparse Files.** Must a 2 GiB logical file consume 2 GiB of physical storage blocks? Name one mechanism causing differences.

**Exercise 39 — Databases.** Why doesn't `fsync`ing a log file automatically replace database transactions, isolation, and rollback?

**Exercise 40 — Upload Pipeline.** Sketch an upload-and-publish pipeline mitigating path traversal, half-written reads, FD leaks, and bad permissions, and name one remaining challenge it still needs to solve.

### Answers and Explanations

1. `/data/report.txt` is a **name-lookup string**; the underlying object and metadata can also be referenced by hard links or FDs. Renaming within the same filesystem **updates directory entries** without copying bytes to another inode.
2. From `/home/minh/docs`: `../note.txt` → **`/home/minh/note.txt`**; `./lesson.txt` → **`/home/minh/docs/lesson.txt`**; `../logs/today.log` → **`/home/minh/logs/today.log`**.
3. **Yes.** With CWD=`/srv/app`, `data.csv` resolves to `/srv/app/data.csv`; with CWD=`/tmp`, it resolves to `/tmp/data.csv`. Mounts, namespaces, or renames also shift targets.
4. On Win32, **`C:report.txt`** resolves relative to **drive C's current directory**, whereas **`C:\report.txt`** starts at **drive C's root**. Never treat them identically.
5. **No.** `.jpg` is just part of the **filename**; real format comes from **byte contents and decoder rules**, not the extension.
6. Because both hard links point to **one shared data object**, `"new"` written via `b.txt` is visible via `a.txt` under consistent I/O. `unlink("a.txt")` drops **one directory entry**, leaving `b.txt` intact.
7. Symlink payload `releases/v2` resolves **relative to the symlink's directory** `/app`, resolving to **`/app/releases/v2/config.json`**.
8. Call **`lstat`** to read metadata of **the symlink itself**. `stat` follows the trailing symlink to its target.
9. **`EXDEV`**, because source and destination span **different filesystems**. No atomic single-step cross-mount rename exists; copying then unlinking is multi-step.
10. **No.** `fd=3` is a reusable **per-process FD index**, not an inode number. Another process's `fd=3` can point elsewhere entirely.
11. **`O_WRONLY|O_CREAT|O_TRUNC`** intentionally creates or truncates from byte 0. Its risk is `O_TRUNC` erasing old contents **immediately on open**, losing prior data on crashes or wrong paths.
12. Another process can create the file between `exists()` and `open()` (TOCTOU). **`O_CREAT|O_EXCL`** checks existence and creates atomically inside one `open` per platform contract.
13. First read returns **`abc`**, offset becomes `3`. Second read returns **`de`**, offset becomes **`5`**.
14. **No.** Returning 0 bytes on a positive read at end-of-file signals **EOF**, not an extra `0x00` byte. An actual `0x00` byte in the file counts as 1 returned byte.
15. **No**: TCP delivers available bytes without closing. If the protocol requires 4096 bytes, **loop `recv`**, accumulate bytes, and handle EOF, errors, timeouts, and size caps.
16. **600 bytes were already written**. Retrying all 1000 bytes **duplicates the first 600 bytes**, corrupting output. Resume from offset 600.
17. Two independent `open`s have **independent offsets**. `fd1` returns **`ab`** (offset 2); `fd2` also returns **`ab`** (offset 2).
18. `dup` shares **one open file description**. `fd1` returns **`ab`** (shared offset 2); `fd2` returns **`cd`** (shared offset 4).
19. Inherited FDs after `fork` **point to the same parent OFD**, sharing its offset. Parent reads advance the shared offset for subsequent child reads, interleaved by scheduling.
20. `O_CLOEXEC` sets **close-on-exec at FD creation**, closing the FD automatically upon **`exec`**. It does **not** close the FD on `fork` itself before `exec`.
21. The kernel can **reassign integer `3`** to the newly opened socket. Writing to stale `3` transmits garbage onto **the new socket** instead of the closed file (**use-after-close**).
22. **FD 0** reads `in.txt`; **FD 1** writes `out.txt`; **FD 2** writes `err.txt`, rather than terminals.
23. Pipes are **buffered byte streams** lacking random offsets; `lseek` returns **`ESPIPE`**. Once all writers close and bytes drain, readers see **EOF** (0-byte return).
24. **Not guaranteed.** TCP is a **byte stream**, preserving byte order without preserving `send` boundaries. Receivers may get `"ABCDEF"` at once or split arbitrarily; use explicit framing.
25. Text streams decode bytes, buffer chunks, and translate newlines, making `tell()` an opaque cookie. Use **binary mode** (`bytes`) for exact byte offsets.
26. **Usually fails** (`EACCES`) when lacking **search/traverse (`x`)** permission on a parent directory. File read rights never bypass parent traversal checks.
27. `unlink` mutates **the parent directory**, so parent directory write/traverse rights and **sticky bits** apply regardless of file read-only mode.
28. **No guarantee.** `stat("/data/current")` resolves the **current path** (the new file), while `fstat(fd)` inspects the **already opened FD target** (the old file).
29. On POSIX, `ctime` tracks **inode metadata/status changes** (`chmod`, link count changes), not creation. Look for dedicated birth/creation fields where supported.
30. The old FD still references the **old file object** now named `app.log.1`, so writes keep going into `app.log.1` until reopened.
31. `unlink` drops the **directory entry**, yet open FDs keep kernel references alive so reads succeed until all handles close; new `open`s by that path fail.
32. `"w"` truncates upfront, leaving empty/corrupted files on crash. Safer sequence: **same-FS temp file → full write → flush/fsync → replace/rename → sync parent directory where needed**.
33. `flush` pushes **runtime buffers**; `fsync` flushes **file data/metadata to disk**; `replace` atomically swaps **directory entries**. Syncing the **parent directory FD** on POSIX helps new entries survive power loss.
34. `O_APPEND` makes each individual write append atomically at EOF per FS rules, yet a huge record split across **multiple `write`s** can interleave with other writers (and network FSs differ). Use a single writer or framed protocol.
35. **`EMFILE`**: process FD limit; **`ENFILE`**: system open-file limit; **`ENOSPC`**: out of storage/inodes; **`EDQUOT`**: quota exceeded. Leaking sockets typically hits **`EMFILE`** first.
36. Fake prefix (`/srv/uploads-private`) and `..` / TOCTOU symlink swaps. Better: allowlisted **single name**, **`dirfd`** open, `O_NOFOLLOW`, `fstat`, least privilege.
37. Single allowlisted filenames exclude **`/` and `..` traversal**, `dirfd` removes CWD races, and `O_NOFOLLOW`/`fstat` pin the target object—still requiring directory/concurrency hygiene.
38. **No.** Sparse holes, filesystem compression, or deduplication allow `st_size` to exceed physical block usage.
39. `fsync` flushes file bytes; it never provides **multi-record isolation, commit ordering, locking, or rollback**. Databases require transaction/WAL engines.
40. Pipeline: **authenticate + generate server ID → open upload dir safely → unique temp file → bounded chunked streaming + size caps → validate payload/type → flush/fsync → atomic rename/publish → close/cleanup all failure paths → return metadata**. Must still handle **concurrent writers, DB/filesystem consistency, crash recovery, and PII protection** per product rules.

## 29. Self-Assessment Checklist

- [ ] I distinguish **filename, path, file object, open session, and FD**.
- [ ] I understand **regular files** store raw bytes while encoding sits in an interpretation layer.
- [ ] I can describe the role of **directory entries** in namespaces.
- [ ] I distinguish **absolute/relative paths**, CWD, `.`, and `..`.
- [ ] I know POSIX and Windows path rules differ.
- [ ] I know **string normalization** differs from **real path resolution**.
- [ ] I distinguish **hard links** and **symlinks** by how they reference targets.
- [ ] I can explain why an old FD survives `unlink` on POSIX.
- [ ] I understand how **mount points, namespaces, and VFS** shape resolution context.
- [ ] I know POSIX FDs are **per-process integers**, not inode numbers.
- [ ] I distinguish **FDs**, **open file descriptions**, and **file offsets**.
- [ ] I correctly trace **independent offsets after two `open`s** vs. **shared offsets after `dup`/`fork`**.
- [ ] I understand `O_RDONLY`, `O_WRONLY`, `O_RDWR`, `O_CREAT`, `O_EXCL`, `O_TRUNC`, and `O_APPEND`.
- [ ] I can write loops handling **partial reads/writes** and EOF cleanly.
- [ ] I know `lseek` differs across **regular files, pipes, and sockets**.
- [ ] I understand **FDs 0/1/2** and shell redirection.
- [ ] I know sockets use FDs yet TCP is an unframed **byte stream**.
- [ ] I separate **Python file objects, buffering, text/binary modes**, and kernel FDs.
- [ ] I know `flush` alone does not guarantee **`fsync`/durability**.
- [ ] I explain why file `r/w/x` permissions **differ from directory `r/w/x` permissions**.
- [ ] I know `umask`, ACLs, and kernel policies affect `open`.
- [ ] I separate `stat`, `lstat`, and `fstat` under symlinks and renames.
- [ ] I separate `rename`, `unlink`, and `close`.
- [ ] I know why **log rotation** requires reopening FDs.
- [ ] I separate **atomic rename** from **power-loss durability**.
- [ ] I know how **temp files + replace** prevent half-written files.
- [ ] I can classify **`ENOENT`, `EACCES`, `EMFILE`, `ENOSPC`, `EEXIST`, `EXDEV`**.
- [ ] I recognize **TOCTOU, path traversal, and symlink race** risks.
- [ ] I understand how **`dirfd` and descriptor-relative APIs** anchor namespaces.
- [ ] I enforce **FD lifetimes, `CLOEXEC`, cleanup, and leak prevention**.
- [ ] I know file APIs never automatically provide **DB transactions or cross-host sync**.
- [ ] I analyze **metadata, caches, sequential/random I/O, and syscall overhead**.
- [ ] I design upload/export flows with **least privilege, resource caps, and clean error handling**.

**Key takeaway:** A **path** resolves an object in a **namespace**, whereas a **file descriptor** lets a process access an **open resource**. Operating systems separate names, data objects, open file descriptions, and FD tables to manage **permissions, offsets, lifetimes, and sharing**. That lets uniform read/write calls work across files, pipes, and sockets, yet each resource carries **distinct contracts** for EOF, seeking, buffering, atomicity, and errors. In real systems, guard **path resolution**, own **FD lifetimes**, separate **atomicity from durability**, and enforce **concurrency, permission, and resource limits**—explaining why a tiny `open/read/write/close` sequence touches filesystems, the kernel, security, networking, and databases alike.
