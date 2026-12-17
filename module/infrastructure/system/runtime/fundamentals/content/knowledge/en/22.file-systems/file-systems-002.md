# Files, Directories, Links, and Relationships with Open Objects

When a program opens a path, the file system must resolve several distinct concepts: the name in a directory, the actual storage object, links to the object, access permissions, and the handle the program uses after opening. These concepts are related, yet they are not the same thing. A file name can be renamed or deleted while a program still holds the open object; multiple names can point to one object; a symbolic link can point to another path; and a directory primarily manages the relationship between names and objects.

Understanding these relationships explains behaviors that might seem surprising: why deleting a file name does not necessarily make data disappear immediately, why two paths can access the same content, why a symbolic link can break, or why a process can continue reading a file after its name has been removed from a directory.

This lesson belongs to the **File Systems** chapter of the **RUNTIME_FUNDAMENTALS** module. Runtime within this scope refers to the runtime of **programs and software in general**, not tied to a single programming language. Examples use common file system models; structure names such as inode, file descriptor, handle, file object, and deletion/rename semantics vary across operating systems and file system types.

## 1. What does a file system manage?

A **filesystem** organizes persistent data into named objects and a hierarchical structure so programs can create, locate, read, write, rename, and delete them.

A filesystem typically manages:

- **File data:** the contents of a file, which may be text, images, binary data, or format-specific content.
- **Metadata:** size, timestamps, permissions, owner, object type, and other management information.
- **Directory:** a structure mapping names to objects in the file system.
- **Links:** names or paths leading to an object.
- **Open state:** the state of an object currently opened by a process, including handles and access information.
- **Storage allocation:** how data and metadata are laid out on a device or storage layer.

Do not equate a filesystem with a storage device. A filesystem can reside on an SSD, hard disk, network share, virtual memory, or another storage layer. Some filesystems exist entirely in RAM.

## 2. File names, directory entries, and file objects

Three basic layers must be distinguished:

1. **Name:** the string a user or program uses to find an entry, such as report.txt.
2. **Directory entry:** an entry in a directory associating a name with an object managed by the filesystem.
3. **File object:** the object representing a file or other filesystem object type, containing metadata and references to data content.

In many Unix-like filesystems, a file object is typically represented by an inode. Some operating systems use different structures or names; thus, an **inode is an implementation example**, not a mandatory concept across every filesystem.

~~~mermaid
flowchart TD
    D["Directory /data"] --> E1["Directory entry: report.txt"]
    E1 --> O["File object / inode"]
    O --> M["Metadata"]
    O --> B["Data blocks or extents"]
~~~

A directory entry enables locating an object by name. A file object holds information about the object and its data. Separating these two layers allows one object to have multiple names and allows names to change while the object continues to exist.

### 2.1. A name is not the file content

The name report.txt is only an identifier inside a directory. The actual content is managed elsewhere by the filesystem. Renaming typically changes the directory entry or name relationship, without necessarily moving all of the file's data.

Two different names can point to the same file object. Conversely, two files with identical byte contents can still be two independent file objects.

### 2.2. Metadata and data

Metadata can include:

- Object type: regular file, directory, symbolic link, device, or another type.
- Logical size.
- Owner and group.
- Access permissions or ACLs.
- Timestamps for creation, content modification, metadata change, or access.
- Hard link count in filesystems that support this concept.
- Location or data allocation information.

Specific fields and timestamp meanings vary by filesystem and operating system. Not every filesystem stores or updates the same set of metadata.

## 3. Directories as name-mapping structures

A **directory** is a filesystem object containing name entries and linking them to other objects. You can think of a directory as a lookup table:

~~~text
Directory: /project

"readme.txt"  -> file object A
"images"      -> directory object B
"latest"      -> symbolic link object C
"archive"     -> file object D
~~~

Directories allow organizing a namespace hierarchically. A directory can hold entries pointing to files, subdirectories, or links, depending on filesystem rules.

### 3.1. Paths

A **path** describes how to traverse name components to locate an object:

- An absolute path starts from a namespace root, e.g., /project/readme.txt.
- A relative path is interpreted from the current directory or a designated base directory, e.g., images/logo.png.
- Path component separators and root representations depend on the operating system.

A path is not necessarily a stable identifier for an object. Directory entries can be renamed, deleted, or replaced; symbolic links along the path can also have their targets changed.

### 3.2. Current directory

A process typically has the concept of a **current working directory** to interpret relative paths. Changing the current working directory alters how relative paths are interpreted within the process context.

Relative paths therefore depend on process state. A library or component handling paths should explicitly specify the base directory used for resolution, especially when running in services or multithreaded environments.

### 3.3. Dot and dot-dot

In many Unix-like systems, the dot component represents the current directory and dot-dot represents the parent directory. These are special name components by filesystem convention. With mount points, namespaces, or certain filesystem types, observing parent relationships can be more complex than a simple directory tree.

## 4. Regular files, directories, and other object types

A file name does not reliably indicate object type. Extensions such as .txt, .jpg, or .log are usually application conventions, not trustworthy proof of the filesystem object type.

Common types:

| Type | Role |
| --- | --- |
| **Regular file** | Stores ordinary data content. |
| **Directory** | Maps names to entries within the directory. |
| **Symbolic link** | Stores a path as the link target. |
| **Device object** | Represents a device interface according to system mechanisms. |
| **Named pipe / FIFO** | Provides a pipe-based communication channel. |
| **Socket object** | Represents a local communication endpoint or socket resource depending on the system. |

Some object types do not store content like ordinary files. Reading or writing them can trigger kernel or driver behavior rather than manipulating bytes on a storage device.

## 5. What is a hard link?

A **hard link** is another directory entry referencing the same file object within the same filesystem, in filesystem models that support hard links.

Example:

~~~text
/project/report.txt  ----\
                         +----> File object X
/archive/report.bak  ----/
~~~

Two names point to the same object. If an application opens one name and writes content, opening the other name will observe the content of that same object (subject to filesystem access and caching semantics).

### 5.1. Link count

In Unix-like filesystems, a file object typically has a **link count** indicating how many hard-link directory entries currently reference it. Creating an additional hard link increases this count; deleting a name decreases it.

When the link count reaches 0, the object no longer has hard link names in that namespace. However, if open handles/references or other mechanisms still hold the object, its data is not necessarily reclaimed immediately.

Not all filesystems or operating systems expose link counts in the same way. Hard links are also typically restricted to the same filesystem and are generally disallowed for ordinary directories to prevent cycles in the directory tree.

### 5.2. Deleting a hard link

Suppose:

~~~text
report.txt  ----> File object X
backup.txt  ----> File object X
~~~

Deleting report.txt removes one directory entry. backup.txt still references X, so the content remains accessible via the remaining name.

This illustrates that removing a name and reclaiming the file object are two separate operations.

## 6. What is a symbolic link?

A **symbolic link (symlink)** is a filesystem object storing a target in the form of a path. During path resolution, the system can follow the symlink to continue locating the object at the stored path.

Example:

~~~text
/project/current -> /releases/v3
/releases/v3/app.bin -> File object Y
~~~

current is a symlink whose target content is /releases/v3. When an application accesses /project/current/app.bin, the path resolver traverses the symlink and continues looking up app.bin.

### 6.1. How symlinks differ from hard links

| Characteristic | Hard Link | Symbolic Link |
| --- | --- | --- |
| Object referenced by directory entry | Same target file object | A separate symlink object |
| Stored content | Does not store a target path | Stores a target path |
| Target name renamed/deleted | Other hard links still point to the same object | Symlink can become dangling |
| Across file systems | Typically no | Can point to a path on another filesystem if namespace allows |
| Directories | Typically restricted | Can point to a directory |
| Path resolution | No new path traversal needed | Resolver follows the symlink target |

### 6.2. Dangling symlinks

A symlink can exist even when its target path no longer exists or is inaccessible. This situation is typically called a **dangling symlink**.

Example:

~~~text
/project/current -> /releases/v2

/releases/v2 has been deleted or renamed
~~~

The path /project/current can still be listed as a symlink, but attempting to follow it to open the target will fail.

### 6.3. Symlinks can form loops

A symlink can point to itself or create a chain cycling back to an earlier component:

~~~text
/a/link1 -> /b/link2
/b/link2 -> /a/link1
~~~

A path resolver needs to limit the number of symlink traversals or detect cycles to avoid infinite loops. Applications should handle path resolution errors rather than assuming a symlink always leads to a valid target.

## 7. Path resolution: how does the system locate an object?

When an application requests to open a path, the kernel or filesystem resolver typically processes it component by component:

1. Determine the starting namespace/base: root, current directory, or specified directory handle.
2. Look up the directory entry for the next name component.
3. Check search/traverse permission on the directory.
4. If the entry is a symlink and policy allows following it, read the target path and continue resolution.
5. Check object types on intermediate components.
6. Identify the final object and check operation permissions.
7. Create or return the handle/open reference according to the API.

~~~mermaid
flowchart TD
    A["Application submits path"] --> B["Select root / current directory / directory handle"]
    B --> C["Look up directory entry"]
    C --> D{"Is entry a symlink?"}
    D -- "Yes and following allowed" --> E["Read target path and continue resolving"]
    E --> C
    D -- "No or do not follow" --> F["Identify final object"]
    F --> G["Check permissions and flags"]
    G --> H["Return handle or error"]
~~~

This is a simplified diagram. An actual path resolver must handle mount points, namespaces, relative symbolic links, permissions, race conditions, and operating-system-specific rules.

### 7.1. Relative symlinks

A symlink target can be a relative path. This path is usually interpreted relative to the directory containing the symlink, not necessarily relative to the process's current working directory.

Example:

~~~text
/opt/app/current -> ../releases/v4
~~~

The target is resolved from the directory containing current, according to filesystem/OS rules. When moving a symlink to another directory, the same target string may lead elsewhere.

### 7.2. Permissions along the path

To traverse a directory, a process usually needs traverse/search permission on that directory. Having permission to read a file's contents does not automatically mean being able to reach the file if a parent directory disallows traversal.

Similarly, permission to list names in a directory and permission to traverse a directory are separable concepts.

## 8. Mount points and namespaces

A filesystem can be attached to a location in the directory tree via a **mount point**. When the path resolver reaches that location, it continues lookups in the mounted filesystem instead of the filesystem containing the original mount directory.

~~~mermaid
flowchart TD
    R["Root filesystem /"] --> H["/home"]
    R --> D["/data (mount point)"]
    D --> F["Filesystem B"]
    H --> U["/home/user"]
~~~

The diagram shows a filesystem mounted at /data. Path names still form a unified tree, while data behind the mount point may belong to a different device or filesystem.

### 8.1. A mount is not necessarily a physical device

A mounted filesystem can come from:

- A partition or storage device.
- A logical volume.
- A network filesystem.
- An in-memory (RAM) filesystem.
- A virtual filesystem provided by the kernel or runtime.
- Another filesystem layer.

Thus, a mount point is a concept for organizing namespaces and routing access, not just a location where a physical disk is attached.

### 8.2. Mount namespaces

Some systems allow processes or groups of processes to see different mount trees. This forms part of the basis for filesystem isolation in containers.

Two processes can use the same path string /data/config yet see different objects due to different mount namespaces. Paths must therefore be understood within the process's namespace, root, and current directory context.

## 9. Open handles and open objects

When an application opens a file, the system typically creates an **open handle** or identifier in the process context. The handle allows subsequent operations to reference the open object without re-resolving the path each time.

Common names:

- **File descriptor:** an integer identifier in many Unix-like APIs.
- **Handle:** a resource identifier in many other APIs/operating systems.
- **Open file description / open instance:** open state managed by the kernel, which may contain the offset and flags.
- **File object:** the opened filesystem object.

Names and structural boundaries vary across operating systems. The key model is: **a path is used to locate an object; a handle is used to operate on the opened object**.

~~~mermaid
flowchart TD
    P["Path: /docs/report.txt"] --> R["Path resolution"]
    R --> E["Directory entry"]
    E --> O["File object"]
    O --> H["Open handle in process"]
    H --> S["Read / write / seek / query"]
~~~

After a successful open, operations via the handle usually continue referencing the created open instance. If the path name changes afterward, the handle is not necessarily affected.

## 10. Open file descriptions and open state

In a common model, the kernel maintains a state structure for each open call. This structure can contain:

- The current read/write position (file offset).
- The access mode.
- Append state or other flags.
- A reference to the file object.
- Lock or related I/O state.

A process's file descriptor or handle can point to that open instance. Some handle duplication operations can create a new identifier while still sharing the same open instance; opening the path again usually creates a separate open instance. Details depend on the API and operating system.

### 10.1. File offset

For files supporting positional access, an open instance can maintain an offset for the next sequential read/write.

~~~text
open file -> offset = 0
read 100 bytes -> offset = 100
read 50 bytes  -> offset = 150
seek to 20     -> offset = 20
~~~

If two handles share the same open instance, they can both affect the same offset. If each open creates a separate open instance, offsets are usually independent. Do not infer offset relationships solely from two handles having the same path; you need to know how they were created or duplicated.

### 10.2. Opening the same path twice

Two calls to open on the same path can:

- Create two independent open instances.
- Have independent offsets.
- Still reference the same file object if the path resolves to the same object.

This shows that file object and open instance are two different layers. Two open instances can operate on the same object while maintaining separate open states.

## 11. Deleting a file name and open objects

One important behavior is that **deleting a directory entry does not necessarily destroy an open file object immediately**.

In the Unix-like model:

1. A process opens report.txt, receiving handle H to file object X.
2. A process removes the name report.txt from the directory.
3. The directory entry is removed; the link count decreases.
4. Handle H still holds a reference to X.
5. The process continues reading/writing through H according to permissions and open state.
6. Once no hard links and no open references keeping the object remain, the filesystem can reclaim the data and metadata.

~~~mermaid
flowchart TD
    A["report.txt -> File object X"] --> B["Application opens file"]
    B --> C["Handle H holds open reference to X"]
    C --> D["Delete directory entry report.txt"]
    D --> E["Name no longer in directory"]
    C --> F["Handle H still accesses X"]
    F --> G["Last handle closes / no references left"]
    G --> H["Filesystem can reclaim storage"]
~~~

This is common semantics on Unix-like systems. Some operating systems have different sharing/deletion policies: deletion may be denied while the file is open, or marked delete-pending until handles close. Always consult the platform contract.

### 11.1. Unlink and close are two distinct operations

- **Unlink/remove:** removes a name or link from the namespace.
- **Close:** releases the process's handle/open reference.

Unlink does not necessarily close existing handles. Close does not necessarily delete the file name from the directory.

### 11.2. Why doesn't disk usage drop immediately?

If a file has been unlinked while still open, its data can continue occupying storage. A directory-listing tool will no longer see the file name, yet used space has not been reclaimed.

Only when the final handle closes and no hard links or other references hold the object can the filesystem reclaim the data regions. The timing of physical reclamation may also depend on journals, snapshots, copy-on-write, delayed allocation, and storage mechanisms.

## 12. Rename and replace

**Rename** changes the name or location of a directory entry. Within the same filesystem, renaming can typically update metadata without copying the entire file content.

Example:

~~~text
/tmp/new-config -> File object B
rename("/tmp/new-config", "/etc/app/config")
~~~

After a successful rename, the destination path can reference B according to API semantics. Previously opened handles continue referencing their old open instances.

### 12.1. Rename within the same filesystem

Many filesystems provide atomic rename for name changes within the same filesystem under the operating system's contract. Path observers typically see either the old name or the new name, rather than an intermediate state caused by publishing the rename.

However, "atomic rename" does not mean the data is durable after power loss. Durability may require syncing the file and directory according to the filesystem/OS contract.

### 12.2. Rename across different filesystems

A rename operation cannot always move an object across two different filesystems. The API may return a cross-device error; the application usually must copy data to the destination and then delete the source via a separate procedure.

Copy-then-delete does not have the same atomic semantics as a rename within the same filesystem. During execution, two copies may exist, or only an incomplete destination copy may exist if an error occurs.

### 12.3. Replacing a name that is currently open

A program can write a new file at a temporary path and then rename it to replace the current configuration path. Existing open handles in other processes may continue referencing the old object, while new opens of the path receive the new object.

This pattern is useful for safe configuration updates, provided you understand:

- Rename atomicity rules.
- Permissions and metadata of the new file.
- How long old handles remain alive.
- When to flush/sync data and directory entries.
- Behavior across different filesystems or platforms with different semantics.

## 13. Paths and handles have different stability

A path is a way of locating via a namespace. A handle is a reference to an opened resource. The two identifiers have different lifetimes and risks:

| Scenario | Path | Open Handle |
| --- | --- | --- |
| File is renamed | Old path may no longer resolve | Handle usually still references the open object |
| File is unlinked | Name is no longer in the directory | Handle may continue working per platform semantics |
| Symlink target changes | Path may resolve to a different object | Old handle still references the old open instance |
| Directory is remounted | Path may see a different filesystem | Old handle may retain the old object/mount depending on OS |
| Handle is closed | Path may still resolve | Handle is no longer valid to use |

This matters when designing long-lived programs. If you need to continue operating on an already identified object, a handle is usually more stable than repeating path resolution; however, handles also have their own lifetimes, permissions, and limits.

## 14. Hard links, symlinks, and open handles in one example

Suppose:

~~~text
/docs/report.txt  ---- hard link ----\
                                      +--> File object X
/backup/report    ---- hard link ----/

/docs/latest      ---- symlink ------> /docs/report.txt

Application A opens /docs/latest -> Handle H -> Open instance -> X
~~~

If /docs/report.txt is deleted:

- The hard link /backup/report still retains X.
- The symlink /docs/latest still contains the path /docs/report.txt, but the target path may no longer exist so the symlink becomes dangling.
- Handle H opened previously can still reference X according to platform semantics.

One deleted name does not mean every related path or handle has the same outcome. You must examine each link layer and open state.

## 15. Access permissions: directory vs. file permissions

Filesystems can check permissions at multiple levels:

- Permissions on the directory entry/directory object.
- Traverse/search permission to pass through a directory.
- Permission to read file content.
- Permission to write file content.
- Permission to create, delete, or rename entries in a directory.
- ACLs, capabilities, or additional security policies.

On Unix-like systems, permission to delete or rename a name usually depends on permissions on the directory containing the entry and additional protection rules, not simply on write permission of the target file.

For example, someone might lack permission to write to a file's contents yet still be able to delete its name if they have appropriate permissions on the containing directory and no other policy prevents it. Conversely, having write permission on a file does not automatically grant permission to delete its directory entry.

### 15.1. Symlinks and permissions

When opening a path through a symlink, the system may check permissions on directories along the path and on the target object. Permissions on the symlink object itself and how target permissions are applied depend on the OS/filesystem.

Do not simply inspect the path string or symlink metadata and conclude target access permissions. Perform the operation via the API and handle the result returned by the kernel.

## 16. Path traversal and TOCTOU

A common security vulnerability is checking a path first and opening it later, while the namespace can be modified between the two moments.

Example:

1. The application checks that /uploads/user/file.txt lies inside the allowed directory.
2. Another process replaces an intermediate directory with a symlink pointing outside.
3. The application opens the checked path again.
4. The path resolver follows the new symlink and accesses an object outside the intended region.

This is a form of **TOCTOU (time-of-check to time-of-use)** combined with path traversal.

~~~mermaid
sequenceDiagram
    participant A as Application
    participant N as Filesystem namespace
    participant X as Another process
    A->>N: Check path in allowed directory
    N-->>A: Current path appears valid
    X->>N: Replace directory component with symlink
    A->>N: Reopen same path string
    N-->>A: Resolve via new symlink to different location
~~~

### 16.1. Mitigating risk

Platform-dependent mitigations include:

- Open the root directory once and use a relative directory handle for child operations.
- Use APIs with options to not follow symlinks or to restrict path resolution.
- Inspect the object after opening via the opened object's handle/metadata.
- Avoid concatenating path strings from untrusted input.
- Use appropriate sandboxes, namespaces, or filesystem permissions.
- Hold a directory handle and perform operations relative to it to reduce re-resolution from the global namespace.

Simply calling stat(path) followed by open(path) does not eliminate TOCTOU because the two calls can resolve to different objects. Some operating systems provide open-relative or resolve-with-restrictions APIs for safer execution.

## 17. Open directories and namespace changes

A process can open a directory and hold a directory handle. This handle allows listing entries or serving as a base for relative operations, depending on the API.

If the directory is renamed after opening, the handle may still reference the opened directory object. Relative operations through the handle can continue working per platform semantics, even when the old path is no longer valid.

This is one reason directory handles are useful in programs that need to operate safely on a directory tree that may be modified.

### 17.1. Deleting or renaming directories

Filesystems typically enforce specific rules when deleting directories:

- The directory must usually be empty or contain only special entries per API rules.
- A directory used as a current working directory or mount point may be restricted depending on the system.
- An open handle can keep a directory object alive even if its name is renamed or deleted, depending on semantics.

Do not assume every operating system allows unlinking a directory or deleting an open directory in the same way.

## 18. File locking and sharing content across multiple handles

Two processes can open the same file object through different paths or hard links. That alone does not guarantee write operations are serialized as the application intends.

Systems may provide:

- Advisory locks: cooperating applications obey the lock.
- Mandatory locks: the system may enforce access checks according to platform mechanisms.
- Byte-range locks: lock a specific byte region.
- Handle-level sharing modes: specify compatible access modes across opens.

Lock types and semantics vary across OS/filesystems. A file lock also does not necessarily protect every access if other programs do not use or are not bound by the same mechanism.

### 18.1. Shared offsets and concurrent writes

If multiple threads share the same open instance, they can share the file offset. Concurrent read/write operations can affect subsequent positions according to API semantics.

If each thread opens the file independently, they can have separate offsets yet still write to the same file object. Independent offsets do not resolve conflicts when writing to the same byte range.

For concurrent writes, determine:

- Which byte range each worker owns.
- Whether append mode or explicit offsets are used.
- Whether the API guarantees atomicity for a specific write size.
- Whether file locks, record locks, or other coordination mechanisms are needed.
- What level of ordering and durability is required.

## 19. Deletion, reclamation, and physical storage

A name no longer appearing in a directory does not tell the whole story of data lifecycle. There are multiple milestones:

1. **Namespace removal:** the directory entry is deleted or changed.
2. **Last link removal:** no hard links remain holding the file object.
3. **Last open reference release:** no handles/open instances remain holding the object.
4. **Logical reclamation:** the filesystem marks metadata/data blocks as reusable.
5. **Physical reclamation or discard:** the device or storage layer handles the freed space according to its own mechanism.

These milestones may not occur simultaneously. Snapshots, copy-on-write, journaling, delayed allocation, deduplication, or network filesystems can complicate reclamation.

### 19.1. Deletion does not equal secure data erasure

Deleting a directory entry usually does not guarantee old bytes are physically overwritten immediately. Storage may simply mark blocks reusable; SSDs, snapshots, or copy-on-write may keep old data copies elsewhere.

If the requirement is deleting sensitive data, use policies and mechanisms suited to the device type, filesystem, snapshots, backups, and encryption. A standard remove operation should not be treated as a guarantee of secure erase.

## 20. Consistency and durability when updating files

An application may write a new file and then rename it to replace the old file. This pattern often prevents readers from seeing half-written content, provided the filesystem and API guarantee atomic rename within the applicable scope.

A general procedure:

~~~text
create temporary file in destination filesystem
write complete new content
flush/sync file data and required metadata
rename temporary name over destination name
sync containing directory if durability contract requires it
~~~

Required synchronization steps and ordering depend on the OS/filesystem. Atomic namespace updates and durability after power failure are two distinct properties.

If you only rename without ensuring the new file's data is durably persisted, a crash may not yield the expected result. If strong guarantees are required, follow the documentation of the specific filesystem and API.

## 21. Example: updating configuration while a service is running

Suppose a service has opened /etc/app/config.json and holds handle H to file object A.

A deployment process creates a new file B and renames it over the path:

~~~text
/etc/app/config.json -> A

deployment:
    create /etc/app/config.new -> B
    write B completely
    rename config.new over config.json

After rename:
/etc/app/config.json -> B
service's existing handle H -> A
~~~

Outcome:

- New opens of /etc/app/config.json can receive B.
- The service using H can continue reading A.
- When the service closes H and no other references to A remain, A can be reclaimed according to filesystem semantics.

If you want the service to pick up the new configuration, it must actively reopen the path or receive a reload signal. Rename does not automatically alter already open handles.

## 22. Example: hard links and symlinks in software releases

A deployment system may use a current symlink to point to the active version:

~~~text
/opt/app/releases/v1
/opt/app/releases/v2
/opt/app/current -> /opt/app/releases/v2
~~~

When deploying v3, the system creates a new release directory and replaces the symlink:

~~~text
/opt/app/current -> /opt/app/releases/v3
~~~

The path current is a symlink object replaced or updated by the deployment process. Processes that already opened files from v2 may continue holding handles to the old objects; new resolutions through current can reach v3.

Hard links have different semantics: if two hard link names point to a file object, changing a symlink name does not change that hard link relationship. Choose the link type based on deployment goals and data lifecycle.

## 23. Diagnosing common issues

| Symptom | Possible Cause | Investigation Direction |
| --- | --- | --- |
| Path exists but open fails | Traverse permission, file permission, broken symlink, or different namespace | Check each path component, entry type, and effective permissions. |
| Symlink appears but cannot be opened | Dangling symlink, symlink loop, or target lacks access permissions | Read the link target and inspect the resolution process. |
| File deleted but disk usage did not drop | Another hard link or open handle still holds the object | Check link count and processes holding handles if supported by the system. |
| File renamed but application still sees old content | Application is using an open handle to the old object | Inspect handle lifetime and reload/reopen flow. |
| Two names change the same content | Possibly hard links to the same file object | Compare file identity via API/filesystem. |
| Two opens of same path have different offsets | Two independent open instances | Check how handles were created/duplicated and offset semantics. |
| File overwritten unintentionally | Path resolved to a different object via symlink/race | Use directory handles, restricted resolution, and post-open verification. |
| Rename across directories on different filesystems fails | Cross-filesystem rename not supported | Identify source/destination filesystems; use copy-then-replace via an appropriate flow. |
| New file appears but data is lost after crash | File/directory not synced per durability contract | Check flush/sync calls and filesystem documentation. |
| Old data still consumes storage after unlink | Open reference, snapshot, or copy-on-write | Check handles, snapshots, and reclamation mechanisms. |
| Behavior differs between two operating systems | Differences in delete, share mode, link, or handle semantics | Consult each platform's API contract. |

### 23.1. Checking object identity

Comparing path strings is insufficient to know whether two paths refer to the same object. When needed, use filesystem metadata/identity APIs to compare file identity according to platform semantics.

Even identity must be interpreted within filesystem and time context: an object may be deleted and its metadata identifier reused later.

### 23.2. Checking open handles

If a file has been unlinked or renamed yet space has not been reclaimed, find the process/handle still holding the object. Some systems provide tools to list open files or handle tables; visibility and detail depend on the OS.

## 24. Designing safe filesystem operations

When a program needs to operate on files and directories, determine:

1. **Should the identifier be a path or a handle?** If already opened and continuing to use the same object, prefer operating via handle.
2. **In which namespace is the path resolved?** Determine root, current directory, mount namespace, and directory handle.
3. **Are there symlinks in any component?** Determine whether to follow or reject them.
4. **Which permissions are needed?** Distinguish directory traverse, file read/write, and entry creation/deletion.
5. **Can the object be renamed/deleted concurrently?** Consider TOCTOU and use relative/restricted APIs.
6. **Are there multiple hard links?** Deleting one name does not mean the object has no other names.
7. **Are there open handles?** Unlink, close, and storage reclamation are different milestones.
8. **Is the file shared across threads/processes?** Define offsets, byte ranges, locks, and update ordering.
9. **Do you need atomicity or durability?** Atomic rename and durable data are separate requirements.
10. **Are there platform differences?** Verify semantics of the actual API and filesystem.

## 25. Common misconceptions

**"The file name is the file object."** No. The name is a namespace component; the directory entry links the name to the file object.

**"Two different paths are always two different files."** No. Two hard links can point to the same file object; symlinks can lead to the same target.

**"Two files with identical contents are the same file object."** No. Identical contents do not prove they share metadata or identity.

**"A hard link stores a path to the original file."** No. A hard link is another directory entry referencing the same file object under models that support hard links.

**"Symlinks and hard links have the same semantics."** No. A symlink is an object storing a target path; a hard link is another name for the same file object.

**"Deleting a path always frees data immediately."** No. Other hard links or open handles can continue holding the object.

**"Closing a handle deletes the file."** No. Closing releases open state; the directory entry can still exist.

**"Renaming a file switches open handles to a new object."** No. Handles usually continue referencing the already created open instance.

**"Checking a path then opening it is safe."** Not necessarily. The namespace can change between check and use, creating TOCTOU.

**"A successful rename means data is durable."** No. Atomic namespace updates and crash durability are different properties.

**"Deleting a file securely erases all physical data copies."** No. Snapshots, copy-on-write, backups, and devices can retain old data.

## 26. Self-check questions

**Scenario 1.** Two names report.txt and backup.txt are hard links to the same file object. When content is written via report.txt, what will opening backup.txt observe?

Both names reference the same file object, so content observed via the remaining name also belongs to the same object, subject to filesystem caching and access semantics.

**Scenario 2.** A symlink still exists, but its target file is deleted. What happens?

The symlink becomes dangling. The symlink's directory entry can still be listed, but operations following it to open the target will fail.

**Scenario 3.** An application opens a file, and another process unlinks the file name. Can the open application continue reading?

On Unix-like systems, usually yes because the open handle still holds a reference to the file object. On other platforms, deletion may be denied or use delete-pending semantics.

**Scenario 4.** A process opens the same path twice. Are the two handles guaranteed to share a file offset?

No. Two opens usually create separate open instances with separate offsets; duplicating a handle may share the same open instance depending on the API.

**Scenario 5.** Why can checking a path via metadata and then reopening the path be unsafe?

The directory entry or symlink can be altered between the two operations. The open call can resolve to a different object than the one checked, creating TOCTOU.

**Scenario 6.** A service has opened a configuration file. A deployment process renames a new file over the configuration path. Will the service automatically read the new content via the old handle?

Typically no. The old handle continues referencing the opened object; to receive the new file, the service must reopen the path or reload as designed.

**Scenario 7.** Renaming a file from filesystem A to filesystem B fails. Why?

Many APIs only support renames within the same filesystem. Across filesystem boundaries, applications usually need to copy data to the destination and replace/delete the source via a separate procedure.

## Summary

File systems separate **names, directory entries, file objects, and open handles** into related layers with distinct lifecycles. Hard links create additional names for the same file object; symbolic links store a path for the resolver to follow; directories manage name mappings; paths are resolved within a process's namespace and permissions; handles maintain open state for continuing operations on an identified object.

Therefore, unlinking does not necessarily reclaim data immediately, closing does not necessarily delete names, renaming does not automatically alter open handles, and symlinks can become dangling when targets change. When designing I/O, understand path resolution, permissions, namespaces, handle lifetimes, atomicity, durability, and TOCTOU. **Separating the namespace from open objects** is fundamental to explaining filesystem behavior and building safe file operations.
