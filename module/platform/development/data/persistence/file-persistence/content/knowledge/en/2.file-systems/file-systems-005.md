# Partitions, Drives, Mount Points, and File System Boundaries

When a Java application writes data to `data/settings.json`, that path looks like a simple location in a directory tree. Underneath that path, however, there may be a partitioned SSD, a logical volume, a file system mounted into a directory, a network drive, or a volume provided by a container. These layers determine where the data actually resides and affect how the application reads, writes, renames, locks, and recovers files.

To design persistent storage, you need to distinguish **storage devices**, **partitions or volumes**, **file systems**, and **mount points**. These concepts are related but not synonymous. In particular, directory boundaries inside a Java path are not necessarily boundaries of the same file system.

## 1. Layers from Device to Path

An overview model of local storage can be represented as follows:

```mermaid
flowchart TB
    A[Physical or virtual storage device] --> B[Partition or logical volume]
    B --> C[File system]
    C --> D[Mount point in namespace]
    D --> E[Directory and file tree]
    E --> F[Path used by Java application]
```

This is a model for understanding responsibilities. In real systems, there may also be RAID, encryption, LVM, Storage Spaces, network devices, virtualization layers, or multiple volume layers. A volume can be built from multiple devices, and one device can contain multiple partitions.

### Storage Devices

A storage device provides the capability to store blocks of data. Examples include HDDs, SATA SSDs, NVMe drives, USB devices, virtual storage devices, or cloud block storage volumes.

The operating system usually interacts with devices via drivers and block interfaces. Ordinary applications do not need to know which physical device holds each file. Applications use paths and file system APIs; mapping down to the device is the responsibility of the underlying layers.

### Partitions and Volumes

A **partition** is a range of block addresses defined on a device or logical disk. A partition table such as GPT describes the locations and sizes of partitions. On Linux, an NVMe drive may appear as `/dev/nvme0n1`, and its first partition may be named `/dev/nvme0n1p1`.

A **volume** is a logical storage unit that the operating system can manage or attach into the namespace. A volume may correspond to a partition, a logical volume created by LVM, a volume spanned across multiple devices, or a virtual storage device. Thus, a volume does not necessarily correspond one-to-one with a physical disk.

The terms "drive" and "disk" are used differently across operating systems. On Windows, users are familiar with `C:` or `D:`; a drive letter is usually how a volume is exposed into the namespace. It does not prove with certainty that it is a separate physical device. On Linux, users typically see block devices and mount points rather than drive letters.

### File Systems

A **file system** defines how data is organized into files and directories. It manages names, metadata, access permissions, space allocation, free-space information, and rules governing reading and writing.

Some common file systems:

| File system | Common environment | Notes |
|---|---|---|
| NTFS | Windows | Supports access permissions, metadata, and recovery features of the Windows ecosystem |
| ReFS | Some Windows Server editions and configurations | Focused on resilience and data management in supported environments |
| FAT32, exFAT | Removable devices and data exchange | Broad compatibility; limits and features depend on the specific format |
| ext4, XFS | Linux | Common choices for local file systems |
| APFS | macOS | Modern file system of the Apple platform |

Not every device or partition already has a file system. A device may hold raw data, be used by volume-management software, or be formatted after provisioning. Formatting a volume typically creates a new file system structure and can destroy existing data; this is a high-impact administrative operation, not a step a business application performs on its own.

## 2. Mount Points and Path Namespaces

**Mounting a file system** places the root of a file system at a location in the namespace accessible to processes. That location is called a **mount point**.

On Linux, the root file system is normally mounted at `/`. Another file system can be mounted at `/home`, `/var/lib/app`, or `/mnt/archive`. When accessing `/mnt/archive/report.bin`, the operating system traverses the directory tree to the mount point and then continues lookup inside the file system mounted there.

```mermaid
flowchart TB
    R[ / ] --> H[home]
    R --> V[var]
    R --> M[mnt]
    V --> A[lib/app]
    M --> D[archive - mount point]
    A --> P[settings.bin]
    D --> Q[report.bin]
    X[(File system A)] -. mounted at / .-> R
    Y[(File system B)] -. mounted at /mnt/archive .-> D
```

When a file system is mounted onto an existing directory, the previous contents of that directory are hidden while mounted. After unmounting, the contents underneath the mount point can reappear. Therefore, simply having a directory `/mnt/archive` created beforehand does not mean data written there will definitely land on the intended storage drive; if the volume has not been mounted, data may go into the file system containing `/mnt`.

On Windows, volumes are usually exposed in the namespace via a drive letter like `D:\` or via a volume-mounted folder such as `C:\DataVolume`. Windows also supports UNC paths like `\\server\share\folder`, which can point to a network resource. macOS typically displays removable volumes under `/Volumes`.

A mount point is part of the namespace. It is not necessarily a physical directory created solely on the device. Mechanisms such as bind mounts on Linux can also expose an existing directory tree at another location without creating a new file system.

### File System Boundaries

Two directories can sit side by side in the same path tree yet belong to two different file systems. For example, `/var/lib/app` and `/mnt/archive` can reside on two separate volumes. Conversely, two paths on different branches can still belong to the same file system.

File system boundaries affect many operations:

- Renaming or moving a file across a file system boundary generally cannot be performed as an atomic rename operation.
- Hard links can generally only point to files within the same file system.
- Free space, user quotas, and allocation policies can differ across volumes.
- Access permissions, ACLs, case sensitivity, and file name limits can differ.
- Locking behavior, caching, data syncing, and durability can differ between local file systems and network file systems.

Therefore, you cannot conclude that two paths belong to the same file system merely because their path strings share a prefix or lie under the same top-level directory.

## 3. How Does the Operating System Map Paths?

When a program opens a path, the operating system resolves each component of the path within the process's namespace. This process considers the root directory, the current directory if the path is relative, mount points, symbolic links, and access permissions.

Example on Linux:

```text
/                         root file system
├── etc/
├── home/                 may be a separate file system
├── var/
│   └── lib/app/          may be a separate file system
└── mnt/
    └── archive/          may be a mounted volume or network share
```

The path `/var/lib/app/settings.bin` does not tell you by visual inspection which partition the file resides on. You must query the operating system about the mount or file store containing that path.

On Linux, useful commands include:

```bash
lsblk -f
findmnt -T /var/lib/app
df -hT /var/lib/app
```

- `lsblk -f` displays block devices, partitions, and file system information recognized by the operating system.
- `findmnt -T` finds the mount corresponding to the specified path.
- `df -hT` reports the file system containing the path, the file system type, and capacity in human-readable format.

On Windows PowerShell, the corresponding layers can be inspected with:

```powershell
Get-Disk
Get-Partition
Get-Volume
Get-PSDrive
```

`Get-Disk`, `Get-Partition`, and `Get-Volume` help observe disks, partitions, and volumes. `Get-PSDrive` lists drives in PowerShell's provider system; results may include network drives or logical drives and are not always physical devices.

These commands are for OS-level diagnostics. They do not replace error handling in the Java application, because mounts can change after the program starts and the process's permissions may differ from the administrative account running the commands.

## 4. Java NIO Model: Path, FileSystem, and FileStore

Java NIO provides abstractions for working with paths and storage locations. Three concepts should be distinguished:

| API | Represents | Question answered |
|---|---|---|
| `Path` | A path within a `FileSystem` | By what path is the file or directory referenced? |
| `FileSystem` | The namespace and file system provider accessed by Java | Which system provides the path rules and operations? |
| `FileStore` | The storage pool containing the file or directory | What type of storage store does this path reside on and what is its capacity? |

`FileSystems.getDefault()` returns the JVM's default file system. On Windows, it understands Windows path forms; on Linux and macOS, it uses the path rules of the respective platform. Some providers also allow accessing other file systems, such as a ZIP file system, though a `Path` from such a provider is not necessarily a path on the default disk.

### Constructing Paths in a Platform-Independent Way

Do not assemble paths by concatenating strings and manually inserting slashes. Let `Path` handle separators:

```java
import java.nio.file.Path;

Path dataDirectory = Path.of(
    System.getProperty("user.home"),
    "my-app",
    "data"
);
Path settingsFile = dataDirectory.resolve("settings.json");
```

`resolve` appends a path component to a parent directory according to the provider's rules. `Path` only describes the path; it does not prove that the directory already exists or that the volume is mounted.

Different path operations have different meanings:

- `toAbsolutePath()` creates an absolute path based on the current working directory if needed. It does not require the file to exist.
- `normalize()` removes certain `.` and `..` components according to syntactic rules. It does not access the file system and does not automatically resolve symbolic links.
- `toRealPath()` requires the path to exist and returns the real path; by default it resolves symbolic links.
- `Files.getFileStore(path)` queries the file store containing the path.

Example:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public class PathInspection {
    public static void main(String[] args) throws IOException {
        Path dataDirectory = Path.of(
            System.getProperty("user.home"), "my-app", "data"
        );
        Files.createDirectories(dataDirectory);

        Path absolute = dataDirectory.toAbsolutePath().normalize();
        Path real = dataDirectory.toRealPath();

        System.out.println("Absolute: " + absolute);
        System.out.println("Real: " + real);
        System.out.println("Root: " + real.getRoot());
        System.out.println("File system provider: " + real.getFileSystem().provider());
    }
}
```

`toRealPath()` can fail if the path does not exist or the process lacks access permissions. Therefore, do not use it as a pure string normalization operation.

### Inspecting the FileStore Containing Data

`Files.getFileStore(path)` returns a `FileStore` object to query information about the storage pool containing the path. The path needs to point to a resource that the operating system can locate:

```java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;

public class FileStoreInspection {
    public static void main(String[] args) throws IOException {
        Path dataDirectory = Path.of(
            System.getProperty("user.home"), "my-app", "data"
        );
        Files.createDirectories(dataDirectory);

        FileStore store = Files.getFileStore(dataDirectory);
        System.out.println("Store name: " + store.name());
        System.out.println("Store type: " + store.type());
        System.out.println("Total bytes: " + store.getTotalSpace());
        System.out.println("Usable bytes: " + store.getUsableSpace());
        System.out.println("Unallocated bytes: " + store.getUnallocatedSpace());
        System.out.println("Supports POSIX attributes: "
            + store.supportsFileAttributeView("posix"));
    }
}
```

`FileStore` is Java's view of a storage pool. The name and type returned by the provider can vary across operating systems. It is not a physical device identifier and does not provide the full partition or mount layout. A logical volume, network drive, or virtualization layer may be exposed as a file store.

Space information is only an observation at the time of the call. User quotas, reserved space, thin provisioning, concurrent changes, and characteristics of network drives can cause the figures not to reflect the exact number of bytes a subsequent write operation is guaranteed to be allowed to use.

## 5. How Do File Store Boundaries Affect Write Operations?

A common requirement for persistent storage is updating a file so that readers observe either the complete old version or the complete new version. The usual pattern is writing to a temporary file and then renaming the temporary file to the target file.

A key condition is that the temporary file should be created on the same file system as the target file. If the temporary file is created in the operating system's shared temporary directory, that directory may lie on a different volume. In that case, the move operation can cross a file system boundary and cease to be an atomic rename.

For example, instead of creating a temporary file in a global temporary directory and moving it to `data/`, create the temporary file right inside the target directory:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void writeAtomically(Path target, byte[] content) throws IOException {
    Path absoluteTarget = target.toAbsolutePath();
    Path parent = absoluteTarget.getParent();
    Files.createDirectories(parent);

    // Temporary file resides in the same directory as the target file.
    Path temporary = Files.createTempFile(parent, ".pending-", ".tmp");
    boolean moved = false;
    try {
        try (FileChannel channel = FileChannel.open(
                temporary,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(content);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }

        Files.move(
            temporary,
            absoluteTarget,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING
        );
        moved = true;
    } finally {
        if (!moved) {
            Files.deleteIfExists(temporary);
        }
    }
}
```

This example illustrates placing the temporary file and syncing content. When used in a real application, additional error-handling and recovery policies must be designed. Several important points:

- Creating the temporary file in the target directory ensures the temporary file and target file usually belong to the same file store, avoiding moves across different volumes.
- `FileChannel.write` may write fewer bytes than remain in the `ByteBuffer`, so the example loops until the buffer is completely written.
- `force(true)` requests syncing the file's content and metadata through the channel. The final level of guarantee still depends on the operating system, file system, device, and hardware.
- `ATOMIC_MOVE` may not be supported by the file system or provider. When unsupported, Java may throw `AtomicMoveNotSupportedException`; the application must select an explicit fallback policy.
- When `ATOMIC_MOVE` is specified, behavior if the target file already exists can depend on the provider. Test file replacement on the deployment platform.
- Calling `force(true)` on a file does not automatically guarantee that the metadata of the directory containing the file has been synced as needed on every platform.

Do not silently drop `ATOMIC_MOVE` and treat a copy-and-delete operation as equivalent. If business requirements demand atomic updates, the unsupported case must be handled as a constraint to resolve or as a storage error.

### Why Should You Not Only Check Space Before Writing?

An application can check available space using `FileStore.getUsableSpace()`, but this is not a guarantee that the next write operation will succeed. Another process may consume space right after the check; quotas may restrict the user; network file systems may report stale figures; and metadata also requires extra space.

Therefore, use space information for alerts or planning, while still handling I/O errors during writes. Also log the path, operation, cause, and observed space to assist diagnostics.

## 6. Access Permissions and File System Characteristics

The same Java program can behave differently when the data directory is placed on different file systems. The following factors frequently affect applications directly:

**Access permissions and ACLs.** File systems may use POSIX permission models, Windows-style ACLs, or other mechanisms. The account running the JVM must have access permissions on parent directories and corresponding permissions to read, write, create, rename, or delete files. Having write permission on a file does not necessarily imply permission to delete or rename it in the parent directory.

**Read-only mounts.** A volume can be mounted in read-only mode. In that state, the application can still read, but write, file-creation, or rename operations will fail. Do not assume that because a directory exists it is writable.

**Case sensitivity.** Some file systems distinguish `Report.txt` and `report.txt`; other configurations treat them as the same name even while preserving case for display. Do not create names that differ only in letter case if data needs to be portable across multiple platforms.

**Naming rules and characters.** Valid characters, component name lengths, and total path lengths depend on the file system, operating system, and configuration. User-supplied file names need to be validated and converted into safe names before joining with the data directory.

**Symbolic links.** A path can traverse a symbolic link to another location, even to a different file store. `normalize()` only processes path components syntactically; it does not detect paths redirected by symbolic links. If the application enforces directory-based security boundaries, consider real paths, access permissions, and the risk of links changing between check time and file-open time.

**Network file systems.** NFS, SMB, and remote storage services can have latency, caching, connection errors, and locking or sync semantics that differ from local drives. The same Java call does not equate to the same guarantee across every backend.

**Containers and mount namespaces.** Inside a container, `/data` may be a bind mount from the host, a volume provisioned by the orchestrator, or an ephemeral storage layer. The same path string inside a container and on the host can point to different locations. At deployment, verify the actual mounts inside the application process's namespace.

## 7. Applying This to Persistent Data Storage Design

When designing a file-based storage module, clearly determine the data location and potential boundaries:

1. **Choose the data directory intentionally.** Use configuration or a dedicated application data directory, avoiding reliance on the current working directory. Create directories when needed and verify access permissions.
2. **Verify the volume holding the data.** When deploying on servers or containers, check actual mounts and file stores. Do not infer physical location solely from the path name.
3. **Create temporary files alongside the target file.** This keeps the rename on the same file system and increases the chance of using `ATOMIC_MOVE`.
4. **Handle space and errors.** Use space metrics as advisory signals while handling `IOException`, permission errors, read-only states, out-of-space errors, and device errors.
5. **Determine concurrency semantics.** Do not assume file locking works identically across all file systems. Test with the exact volume type and number of processes that will run.
6. **Design backups across separate boundaries.** Backups are typically copied to a different volume or storage system to reduce the risk of losing them together with primary data. Copying across boundaries is not an atomic rename; verify the copy and the recovery workflow.
7. **Test in the deployment environment.** Test read-only volumes, low disk space, network share disconnects, mounts not yet ready, renames across file store boundaries, and restarts after errors.

A helpful rule is to treat the data path as a deployment configuration with operational significance. The path must be defined, verified, and observable; the application must report clear errors when the storage backend fails to meet requirements.

## 8. Common Misconceptions

**"One drive letter corresponds to one hard drive."** Not necessarily. `C:` may be a logical volume, a virtual volume, or a storage layer mapped from other devices.

**"A directory always belongs to the same file system as its parent directory."** False. Another volume can be mounted onto a subdirectory, creating a file system boundary right in the middle of the path tree.

**"An absolute path tells you the storage device."** False. An absolute path only specifies a location in the process's namespace. You must query the operating system or `FileStore` to know the storage pool containing it.

**"Two paths sharing a common prefix can be renamed atomically."** False. String prefixes do not reflect mount boundaries. Place temporary files beside the target and request atomic operations from the provider.

**"Having free space means a write will definitely succeed."** False. Quotas, concurrent changes, metadata, permissions, and device errors can all cause a write operation to fail.

**"Java NIO hides all file system differences."** False. NIO provides a unified API at the operation level, but permissions, mounts, durability, locking, atomic moves, and file system behavior still depend on the platform.

## 9. Storage Location Assessment Checklist

Before putting a file storage mechanism into production, answer the following questions:

- Where is the data path configured, and from which directory is it resolved?
- Is the intended volume already mounted at the right location inside the process's namespace?
- What is the file store containing the data directory? Are its type and usable space appropriate?
- Does the process have sufficient permissions to create, read, write, rename, and delete files?
- Are temporary files created on the same file store as the target file?
- Does the provider support `ATOMIC_MOVE` in the deployment environment?
- Does the file system have read-only constraints, quotas, naming limits, or special case-sensitivity rules?
- If a network volume disconnects or a container starts before the mount is ready, how will the application react?
- Where do backups reside, are they isolated from the primary volume, and has restoration been tested?

These questions help catch configuration mistakes before they turn into data-loss incidents. In particular, verify inside the actual JVM runtime environment, because the process's mount namespace, account, permissions, and paths may differ from an administrator's environment.

## Conclusion

Storage devices provide block storage capacity; partitions or volumes divide logical storage regions; file systems organize bytes into files and directories; mount points expose file systems into the namespace accessed by applications. Java primarily works through `Path`, `FileSystem`, `Files`, and `FileStore`, yet real-world guarantees remain influenced by mounts, permissions, file system types, and storage backends. Understanding these boundaries helps place temporary files properly, handle atomic moves, anticipate capacity failures, and build reliable backup and recovery workflows.
