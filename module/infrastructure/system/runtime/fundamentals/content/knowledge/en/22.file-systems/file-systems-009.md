# Differences Between Local Files, Network File Systems, and Special Devices

A program can open a path, read data, and close the handle. However, that path might point to a file on a local disk, a directory shared over a network, or a device exposed by the operating system through a file-like interface. Performing the same application-level operation does not mean these objects share the same capabilities, latency, consistency rules, or error handling.

This lesson belongs to the **File Systems** chapter of the **RUNTIME_FUNDAMENTALS — Understanding Language-Independent Runtimes** module. In this module, runtime refers to the mechanisms supporting programs and software in general during execution, not belonging to a single programming language. This lesson examines the differences between local files, network file systems, and special devices from an OS/runtime perspective: identification, read/write semantics, metadata, caching, locking, durability, errors, and designing an I/O layer that adapts to each resource type.

After this lesson, you will be able to:

- Explain why the same file API can access different kinds of resources.
- Distinguish local files from paths mounted from a network file system.
- Identify NFS, SMB, and remote storage mounted into namespaces.
- Distinguish regular files, character devices, block devices, FIFOs, sockets, and pseudo filesystems.
- Understand differences in seek, EOF, size, metadata, caching, consistency, and locking.
- Evaluate latency, throughput, network errors, access permissions, and durability.
- Avoid assuming every handle supports the same operations as a regular file.
- Design runtimes/applications around actual resource capabilities and contracts.

## 1. One file interface does not mean one resource type

Operating systems typically provide an abstraction layer for programs to work with resource names, handles, and operations such as open, read, write, and close. On many systems, this interface provides access to:

- Regular files storing data.
- Directories and namespace metadata.
- Files served by a network file system.
- Hardware devices via device nodes or device handles.
- Communication channels such as named pipes or Unix domain sockets.
- Status information exposed via pseudo filesystems.

Thus, an API accepting a pathname or file descriptor does not prove the backing object is an ordinary data file.

### 1.1. The VFS abstraction layer

On Unix-like operating systems, the **Virtual File System (VFS)** provides a common interface enabling the kernel to work with many filesystem and file object types. VFS can route operations to the corresponding filesystem driver, network filesystem client, or device driver.

~~~mermaid
flowchart TD
    A["Application / Runtime"] --> B["File API: open, read, write, close"]
    B --> C["Kernel file abstraction / VFS"]
    C --> D["Local filesystem"]
    C --> E["Network filesystem client"]
    C --> F["Device driver / special file"]
    C --> G["Pseudo filesystem"]
    D --> H["Local storage / RAM-backed storage"]
    E --> I["Network protocol"]
    I --> J["Remote server / storage"]
    F --> K["Hardware or kernel subsystem"]
    G --> L["Kernel state / virtual entries"]
~~~

This is a conceptual model. Exact layer names and paths depend on the operating system. On Windows, handles, filesystem drivers, redirectors, and device objects serve an equivalent architectural role without necessarily using the term VFS.

### 1.2. Pathname, handle, and backing object

- **Pathname** is the name used to locate an object in a namespace.
- **Handle / file descriptor** is the reference granted by the OS after opening or creating a resource.
- **Filesystem / driver** governs how operations are executed.
- **Backing resource** is where data or state actually originates: disk, server, device, or kernel.

Once opened, a handle typically represents a specific object. Renaming or deleting the pathname does not necessarily invalidate an open handle immediately; semantics depend on the filesystem and operating system.

## 2. Three main resource groups

| Group | Where does data/state come from? | Common Characteristics |
|---|---|---|
| **Local file** | Filesystem backed on the local machine, such as a disk or RAM region | Generally lower latency than network access; depends on device, cache, and filesystem |
| **Network filesystem** | Remote server or storage system presented via mount/redirector | Involves network latency, client-side caching, connection errors, and distributed semantics |
| **Special device** | Driver, hardware device, or kernel subsystem | Behavior depends on device type; does not necessarily have size, seek, or EOF like a regular file |

These three groups categorize resources by source and semantics. A path may be mounted via containers, overlays, or bind mounts, so a path string alone does not reveal where data actually resides.

### 2.1. Paths do not reliably reveal backing storage

A directory like /data might be:

- A directory on a local disk.
- An NFS or SMB mount point.
- A volume attached by a container runtime.
- An overlay filesystem combining multiple layers.
- tmpfs or an in-memory-only filesystem.

To tell for sure, inspect OS mount/filesystem information or handle metadata, not just the pathname prefix.

## 3. Local files

Local files are typically served by a filesystem backed on the current machine. Backing storage can be an SSD/HDD, flash device, virtual volume, or RAM region such as tmpfs. Hence, "local" describes the access path and administrative domain, not necessarily a directly attached spinning disk.

### 3.1. Common characteristics

- Reads/writes pass through the machine's filesystem and caches.
- Latency does not depend on network round-trips to a file server.
- Metadata and access permissions are evaluated by the local filesystem.
- May support seek, mmap, rename, hard links, locking, and other operations depending on the filesystem.
- Errors typically relate to devices, filesystems, permissions, capacity, or mount state.

Do not treat these characteristics as absolute guarantees. A local filesystem may have its own limits; devices can fail; flush calls can be slow; and file handles may sit atop a virtualization layer.

### 3.2. Data read path

A file read may be served from the page cache without touching the physical device at that moment. If the data is not cached, the filesystem can issue a read to the device. The kernel may then keep the data in cache so subsequent reads are faster.

~~~mermaid
flowchart TD
    A["Application read()"] --> B["Filesystem / page cache"]
    B --> C{"Data already in cache?"}
    C -- "Yes" --> D["Copy/return data to application"]
    C -- "No" --> E["Request storage device"]
    E --> F["Device completes read"]
    F --> G["Update cache"]
    G --> D
~~~

This is the common buffered I/O model. Direct I/O or memory mapping can alter the path and alignment rules, yet does not eliminate all cache layers or management overhead.

### 3.3. When can local files still be slow?

- Cache misses and random access on high-latency devices.
- Device saturated by concurrent requests.
- Filesystem needing journal or metadata updates.
- Fragmented data or frequent synchronous operations.
- Processes contending for CPU or locks.
- Data residing inside encryption, compression, or virtualization layers.

Thus, "local" does not mean "always fast" or "incapable of failing."

## 4. Network filesystems

Network filesystems let clients access namespaces and data managed by a remote server or storage cluster. On the client, a network directory can appear as part of the ordinary directory tree.

Common examples:

- **NFS (Network File System):** common in Unix/Linux environments and server infrastructure.
- **SMB (Server Message Block):** widespread for file sharing across Windows and compatible systems.
- Other distributed filesystems may offer custom namespaces and semantics.

### 4.1. Path of an operation

~~~mermaid
flowchart TD
    A["Application reads/writes mounted pathname"] --> B["Filesystem client / redirector"]
    B --> C["Client-side cache and state check"]
    C --> D["Send request over network"]
    D --> E["Remote server"]
    E --> F["Server-side filesystem/storage"]
    F --> G["Return result or data"]
    G --> H["Client updates cache and returns result"]
    H --> I["Application"]
~~~

Some operations may be served from the client cache; others require communicating with the server. Thus, not every read/write maps one-to-one to a network packet.

### 4.2. Common characteristics

- Latency depends on network, server, queues, and caching.
- Clients may cache data or metadata.
- Access permissions may require identity mapping between client and server.
- Locking and renaming require coordination across multiple clients.
- Network loss or server restarts can cause open operations to fail.
- Some operations may return stale handle errors or indeterminate states after timeouts.

### 4.3. A network filesystem is not just a "remote disk"

Clients and servers can observe the same file concurrently. When multiple clients read/write simultaneously, the system needs rules for cache coherence, locks, leases, or invalidation. These rules vary across protocols, versions, mount settings, and servers.

Consequently, programs must not assume network filesystem semantics match local filesystem semantics merely because both share the same read/write APIs.

## 5. NFS, SMB, and distributed filesystems

### 5.1. NFS

NFS provides a remote filesystem access protocol. Clients typically mount exports from a server into the local namespace. NFS versions and configurations can vary in state management, locking, caching, recovery, and operation semantics.

When an application uses NFS, watch for:

- Timeout/retransmission durations.
- Behavior when the server disconnects or restarts.
- Whether file handles can become stale after server-side changes.
- How attribute/data caching is configured.
- Locking mechanisms and cross-client coordination scope.

Do not generalize details of one NFS version to every NFS environment.

### 5.2. SMB

SMB provides file sharing and related services over a network. Clients can access shares via UNC paths or mounts/drive mappings. SMB has its own caching, lease/oplock, authentication, and permission mechanisms.

When an application uses SMB, watch for:

- Session connections and authentication expiring or dropping.
- Leases/oplocks affecting how clients cache and coordinate access.
- ACLs and user identities differing from Unix-style UID/GID models.
- Open or shared files being affected by share modes.
- Server-side policies restricting operations or permissions.

Details depend on SMB version, server, client, and configuration.

### 5.3. Distributed filesystems

A distributed filesystem may spread data across multiple nodes, replication, or object/chunk storage. It may expose a familiar file interface while having distinct semantics for consistency, replication, rename, locking, metadata, and recovery.

Do not assume every distributed system delivers full POSIX semantics. Check the contract of the specific system, especially when the application relies on atomic rename, file locking, or durability.

## 6. Special files / devices

On Unix-like systems, some objects in the file namespace represent devices or communication channels. They can be opened with file APIs without necessarily storing content like regular files.

Two traditional device node types:

- **Character device:** provides a byte or record stream/operations defined by a driver.
- **Block device:** provides block-based access interfaces, typically associated with storage devices.

### 6.1. Character devices

Character devices can represent terminals, serial ports, sensors, or driver interfaces. Read/write can have specialized semantics:

- Data may arrive in real time.
- Reads may block waiting for new data.
- Seek may be unsupported.
- File size may not be meaningful like a regular file.
- Specific ioctls or control operations may be needed.

### 6.2. Block devices

Block devices provide data access in block units. For example, a storage device may be exposed as a block device for use by a filesystem or volume manager.

Direct block device access differs from reading a regular file:

- Specific alignment and I/O sizes may be required.
- Writing at the wrong offset can destroy filesystem metadata or data.
- Access permissions are typically restricted.
- Device caching, flushing, ordering, and durability must be understood.

Ordinary applications should use a filesystem or proper storage API rather than reading/writing raw block devices unless specifically required.

### 6.3. Device file examples

On some Unix/Linux systems:

| Example | General Role |
|---|---|
| /dev/null | Discards written data; reads usually return EOF |
| /dev/zero | Reads supply zero bytes |
| /dev/tty | Accesses the controlling terminal in context |
| /dev/random | Random source interface per system semantics |
| /dev/sda or similar | May represent a block device; exact name depends on the system |

These are platform-specific examples, not pathnames guaranteed on every OS or machine. Check permissions and device documentation before operating on them.

## 7. FIFOs, pipes, and sockets: file-like IPC that are not regular files

Certain inter-process communication resources also appear in the file namespace or open via handles with similar APIs.

### 7.1. FIFO / named pipe

A FIFO allows one process to write data for another process to read. Data is usually consumed as a stream; readers may wait for writers or data. A FIFO is not persistent storage and typically does not support seeking like a regular file.

### 7.2. Unix domain sockets

Unix domain sockets provide communication between processes on the same system. A pathname can identify the endpoint, yet data flows across the socket rather than being stored as ordinary file content.

Sockets have stream or message-oriented semantics depending on type. Handle partial reads/writes, closed connections, and waiting states just like network sockets.

### 7.3. Distinguishing from device nodes

FIFOs and sockets may appear as special file types in Unix-like filesystem models, yet they are not character/block device nodes. They are IPC channels. Distinguish "special file" as an inode type from "hardware device."

## 8. Pseudo filesystems: file interfaces for system state

Pseudo filesystems expose kernel information or state as directory trees and file-like entries. Entries can be generated dynamically and do not represent persistent data stored on disk.

Examples on Linux:

- **procfs** typically exposes process information and certain kernel states.
- **sysfs** exposes device objects, drivers, and kernel subsystems.
- **tmpfs** stores contents in memory and can hold temporary data; it differs from procfs/sysfs because it can hold ordinary files.

### 8.1. Reading pseudo files can return dynamic data

An entry can generate content based on state at read time. Size or metadata may not reflect a stable file. Some entries accept writes to ask the kernel to alter configuration or state, strictly following documented interfaces.

### 8.2. Do not confuse pseudo filesystems with special devices

A pseudo filesystem is a filesystem provided by the kernel to expose a namespace or state. A device node represents a device/driver interface. Both can appear as paths and open via file APIs, yet their data sources and semantics differ.

### 8.3. Content is platform-dependent

procfs, sysfs, and similar pseudo filesystems belong to specific operating systems or kernels. Cross-platform runtimes must not assume identical pathnames or content schemas everywhere.

## 9. Differences in seek, EOF, and size

Familiar file operations do not share the same meaning across all handle types.

| Property | Regular Local File | Network File | Device / Pipe / Socket / Pseudo Entry |
|---|---|---|---|
| Seek | Usually supported if filesystem permits | Usually supported, though latency and semantics depend on protocol | May be unsupported or have custom meaning |
| EOF | Reading to end of current content usually returns EOF | Can be affected by other clients' changes and cache semantics | Can mean stream close, device state, or differ from file EOF |
| File size | Usually has size metadata | May be cached or altered by another client | May be meaningless or dynamic |
| Append | May have atomicity within filesystem/API scope | Must verify server/protocol semantics | May be unsupported |
| mmap | Usually supported depending on filesystem | Depends on client/protocol and configuration | Usually inapplicable or has special semantics |
| Truncate | Usually supported if permissions and filesystem allow | Depends on protocol/server | May be unsupported |

### 9.1. Seek is not a universal capability

Seek changes the read/write position within a seekable object. Stream sockets, pipes, or certain devices have no file position in the ordinary sense. APIs may return an error if an application calls seek on an unsupported handle type.

### 9.2. EOF has multiple contexts

For regular files, EOF usually indicates no more bytes remain at the current read position. For stream sockets, a read returning 0 usually indicates the peer closed its sending half or the stream ended per protocol. For devices, the meaning depends on the driver.

Do not apply a single EOF interpretation to every handle type.

### 9.3. File size can be unstable

On network filesystems, another client can modify content. On pseudo files, size may be virtual or fail to match readable data length. For devices, size may be meaningless.

Applications should follow the data source's semantics rather than always allocating a buffer sized from metadata and assuming a single read fills it.

## 10. Caching and consistency

Caching lowers latency and device/server load, yet can cause clients to observe data at different times.

### 10.1. Local filesystem cache

The page cache can retain file contents in RAM. Later reads can be served from cache. On writes, data can be marked dirty and written to the device later.

This boosts performance while requiring you to distinguish:

- Data written by the application into a buffer.
- Data received by the kernel.
- Data dispatched by the filesystem to the device.
- Data reaching the durability level required by the application.

### 10.2. Client caching on network filesystems

Network filesystems can cache data, attributes, or directory entries on the client. When another client modifies a file, the current client may not see the change immediately depending on cache timeouts, leases, invalidations, and protocols.

Some systems offer close-to-open consistency or lease/oplock mechanisms; that is not a universal instant-consistency promise for every network filesystem.

### 10.3. Cache coherence and invalidation

To keep clients from reading overly stale data, protocols/servers coordinate via:

- Leases or oplocks.
- Cache timeouts.
- Attribute revalidation.
- Invalidation notifications.
- Locks or version numbers.

Each mechanism has its own scope and limits. Critical applications must study the exact consistency model rather than relying on testing a single configuration.

### 10.4. Application caching is another layer

An application may cache file contents in its own memory. Even after the filesystem updates, the application may continue reading its stale cache. Distinguish application caches, runtime caches, OS page caches, and network client caches.

## 11. Access permissions and identity

A pathname can exist while the caller lacks permission to open or manipulate it. Permissions are evaluated across multiple layers:

- File/directory permissions and ACLs.
- Process/user identity.
- Permissions mapped across network protocols.
- Device permissions or groups allowed to access device nodes.
- Security policies, sandboxes, containers, or service accounts.

### 11.1. Local permissions

Local filesystems can use owners, groups, mode bits, ACLs, and additional security mechanisms. Directory permissions also govern pathname lookup, creating, deleting, or renaming entries.

### 11.2. Remote identity mapping

Network filesystems must determine which identity a client uses. With NFS, UID/GID or stronger authentication mechanisms may apply depending on configuration. With SMB, session authentication and Windows/SMB-style ACLs may apply.

A user permitted on the client may not have the same permissions on the server. Mismatched mapping can yield permission denied or unexpected owner/group behavior.

### 11.3. Device permissions

Permission to open a device can grant direct access to hardware or sensitive state. Do not widen device node permissions casually. Some devices also require specific ioctls or capabilities after opening.

## 12. Locking, atomicity, and concurrent clients

When multiple processes or clients access the same resource, understand the scope of locks and atomicity.

### 12.1. Local locking

Local filesystems and OSes may support advisory or mandatory locks depending on platform. Advisory locks generally require participating parties to observe the convention. Not every lock API stops another process from writing data.

### 12.2. Network locking

Network filesystems may offer server-coordinated locks or protocol-specific leases. When networks disconnect, clients restart, or leases expire, lock state may require recovery. Verify whether locks hold across failover and server restarts.

### 12.3. Atomic rename and file updates

On many filesystems, renaming within the same filesystem can provide an atomic namespace replacement, though guarantee scope depends on OS/filesystem and operation conditions. Renaming across two filesystems is usually not a simple atomic rename; it may fail or require copy-then-delete.

For network/distributed filesystems, inspect server and protocol semantics. Do not infer atomicity merely because the API exposes a rename function.

### 12.4. File locks do not replace data protocols

When multiple clients write concurrently, locks solve only part of the problem. Applications must also specify:

- Does the lock cover the file, byte range, or record?
- Is the lock advisory or mandatory?
- How is the lock released if a client crashes?
- Is data flushed before releasing the lock?
- Do other clients see the new version under the consistency model?

## 13. Durability: write completion does not guarantee persistence

**Durability** is the guarantee that data survives failures per the storage contract. A write call returning success may mean only that data entered a buffer/cache at one layer.

### 13.1. Local storage

On local filesystems, data may reside in the page cache before reaching the device. Applications must use appropriate flush/sync APIs when ensuring data reaches the required storage tier.

A safe file update workflow can include writing a temporary file, flushing data, renaming into the official location, and syncing directory metadata as required by the platform. Exact steps and crash consistency guarantees depend on the filesystem and OS.

### 13.2. Network filesystems

On network filesystems, clients may receive acknowledgements from the server. However, actual guarantees depend on whether the server wrote to persistent storage or only cached it, write-through/commit settings, and protocol semantics.

Do not treat a successful response from a client API as a guarantee that data survived all server/storage failures unless the contract explicitly states so.

### 13.3. Device I/O

Devices can have internal caches. Flush commands, barriers, or sync instructions depend on drivers and hardware. For raw devices, wrong ordering or missing flushes can cause data loss or corruption.

## 14. Errors and recovery by resource type

Different resource types produce different error sets. Applications must classify errors instead of retrying all of them.

| Group | Error Examples | Handling |
|---|---|---|
| Local file | Permission denied, no space, I/O error, read-only filesystem | Check permissions, capacity, device/filesystem state; retry only if transient |
| Network filesystem | Server unavailable, timeout, stale handle, connection reset, expired auth | Check network/server/auth session; verify whether operation can retry safely |
| Device | Device busy, unsupported operation, device removed, driver error | Inspect device/driver state and operation contract |
| FIFO / socket | Peer closed, broken pipe, would-block, connection reset | Handle stream lifecycle, readiness, and reconnect per protocol |
| Pseudo filesystem | Entry vanished, permission denied, value changed | Re-read state, check permissions and kernel interface semantics |

### 14.1. Timeouts do not tell whether the operation occurred

For remote operations, a client can time out after the server executed the write yet before the response returned. Blind retries can execute the operation twice.

For operations with side effects, use request IDs, idempotency keys, versions, or state-verification mechanisms before retrying.

### 14.2. Stale handles

A handle or file reference can become invalid after a server export changes, a filesystem remounts, a device is detached, or an object is replaced. Applications need to know whether stale handle errors can recover via reopening or require different business handling.

### 14.3. Partial writes and errors after partial data

If a write completes only partially before failing, do not assume no data was written. Track completed byte counts, offsets, transaction boundaries, and safe continuation.

## 15. Latency, throughput, and behavior under load

Different resource types exhibit distinct performance characteristics.

| Factor | Local File | Network Filesystem | Device / Special File |
|---|---|---|---|
| Latency | Depends on cache and device | Adds network RTT, server queues, and client cache | Depends on driver, device, and protocol |
| Throughput | Can be high on sequential/well-cached access | Limited by network, server, and client count | Depends on device capability and operation size |
| Concurrency | Depends on filesystem, device, and locks | Can contend on server, leases, and network | Driver may cap concurrent operations |
| Failure domain | Local machine device and filesystem | Client, network, server, and storage backend | Device, driver, firmware, and kernel |
| Caching | Page cache and application cache | Client, server, and application caches | May not cache or use custom cache |

### 15.1. Network latency can dominate small operations

Reading a few bytes may require a round trip to the server on cache misses. Many small sequential operations can therefore be dramatically slower than one batched read.

Improvements include:

- Batching small operations when semantics allow.
- Reducing unnecessary metadata round trips.
- Using caches with suitable invalidation policies.
- Reading in sensible block sizes.
- Avoiding blocking worker threads on network waits when an async model fits.

### 15.2. Locality and client count

A network filesystem may perform well with one client yet become a bottleneck when many clients access the same hot directory or file. Measure server-side load and access distribution, not just client metrics.

### 15.3. Non-uniform device latency

A device can have low latency for sequential operations yet high latency for random operations, or support only specific effective sizes/queue depths. Runtimes should respect device capabilities instead of assuming all handles behave identically.

## 16. Identifying resource types and capabilities

Do not base behavior solely on pathnames. Determine the actual handle type and capabilities.

### 16.1. Properties you can inspect

Depending on the operating system, you can inspect:

- File type: regular, directory, character device, block device, FIFO, socket.
- Filesystem type and mount source.
- Device identifier or volume identity.
- Handle flags and access mode.
- Capabilities such as seek, poll, mmap, lock, or ioctl.
- Server/share details and connection state.
- Access permissions and mapped identity.

On Unix-like systems, APIs like stat/fstat and mount information help classify objects. On Windows, you may need to query handle type, volume, reparse points, device controls, or equivalent metadata. Exact inspection methods depend on the platform.

### 16.2. Capability-based design

A good abstraction expresses capabilities rather than assuming every resource supports the same operations:

| Capability | Meaning |
|---|---|
| Readable / Writable | Can read or write per contract |
| Seekable | Has a position and supports changing offset |
| Pollable | Can register for readiness notifications |
| Async-completion capable | Can submit operations and receive completions per API |
| Mappable | Can be mapped into address space |
| Lockable | Supports locking mechanisms |
| Durable flush | Provides flush/sync operations with defined semantics |
| Control operations | Supports ioctl/device-control or custom control commands |

Not every capability can be fully determined before opening. Some are known only after querying the handle or attempting the operation per contract.

### 16.3. Avoid an overly strong file abstraction

If a runtime layer assumes every source:

- Has a stable size.
- Is seekable.
- Can be memory-mapped.
- Supports rename.
- Has inter-process locking.
- Can flush to guarantee durability.

then that abstraction will break on sockets, pipes, devices, pseudo files, or certain network filesystems. It is better to model supported operations and how unsupported operations are reported.

## 17. Design example: ingesting data from multiple sources

Suppose a program ingests data from three sources:

1. Configuration file on a local SSD.
2. Large dataset on a network share.
3. Measurement instrument exposed via a device handle.

The same high-level "read data" interface can be used above, while adapters underneath must handle differences.

| Source | Read Strategy | What to Control |
|---|---|---|
| Local file | Buffered read or mmap if suitable | Caching, partial reads, concurrent file changes, durability if writing |
| Network file | Timeouts, batching/chunking, controlled retries | Disconnects, stale handles, cache consistency, identity |
| Device | Driver/device-specific API, possibly poll or control requests | Readiness, timeouts, permissions, device state, data framing |

### 17.1. General workflow

~~~mermaid
flowchart TD
    A["Receive data source"] --> B["Open handle"]
    B --> C["Identify type and capabilities"]
    C --> D{"Select adapter"}
    D --> E["Local file adapter"]
    D --> F["Network filesystem adapter"]
    D --> G["Device adapter"]
    E --> H["Read per source semantics"]
    F --> H
    G --> H
    H --> I["Normalize results and errors"]
    I --> J["Close handle / cleanup"]
~~~

### 17.2. Results should retain source context

When normalizing data, do not strip away all source metadata. Useful fields include:

- Source type and handle identifier.
- Read timestamp.
- Actual byte count.
- EOF/partial/timeout status.
- Version or metadata if provided by the source.
- Error code and retryability.

This information lets the application layer distinguish valid empty data, closed sources, short reads, and transient errors.

## 18. Common misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Every pathname is a file stored on disk." | Pathnames can point to network filesystems, device nodes, FIFOs, sockets, or pseudo entries. |
| "If a directory looks local, the data lives on this machine." | Mount points can connect to servers or virtual volumes. |
| "Network files have identical semantics to local files." | Caching, locking, atomicity, error recovery, and durability can differ. |
| "One read always gets all the data." | Reads can return partial results; semantics depend on handle type. |
| "Every file is seekable." | Pipes, sockets, and many device streams lack standard seek semantics. |
| "File size always tells how many bytes can be read." | Pseudo files and devices may lack stable or meaningful sizes. |
| "Write success means data is durable." | Data may still reside in caches or buffers; flush/sync per contract. |
| "File locks always coordinate all clients." | Lock scope and semantics depend on filesystem, protocol, and client compliance. |
| "Remote write timeout means the server did not write." | The server may have performed the operation while the response was lost. |
| "A device file is just a special regular file." | Device nodes route operations to drivers and have distinct semantics. |
| "procfs/sysfs store ordinary config files." | They typically expose kernel or device state as dynamic entries. |
| "Sharing the same file API means sharing the same capabilities." | A common API does not guarantee seek, mmap, locking, poll, or durability across all handles. |

## 19. Takeaways and application

Whenever a program opens a path or handle, ask in order:

1. **What is the actual backing source?** Local filesystem, network mount, device, IPC, or pseudo filesystem?
2. **Who defines semantics?** Filesystem driver, network protocol, server, device driver, or kernel subsystem?
3. **Which operations are supported?** Read/write, seek, mmap, poll, lock, rename, flush, or control operations?
4. **Where is data cached?** Application, runtime, page cache, network client, or server?
5. **To what degree are consistency and durability guaranteed?** Are there multiple clients, cache leases, remote commits, or device caches?
6. **At which layer can errors occur?** Device, filesystem, network, server, driver, permissions, or runtime queues?
7. **Is retrying safe?** Could the operation have occurred partially or completed on the server with a lost response?

**Local files** typically pass through local filesystems and caches. **Network filesystems** introduce clients/servers, network latency, distributed caching, and connection failures. **Special devices** route operations to drivers or subsystems with distinct capabilities; FIFOs, sockets, and pseudo filesystems can also take file-like forms without being regular files.

In **RUNTIME_FUNDAMENTALS**, the file API is a helpful abstraction boundary, yet runtimes must understand the actual backing resource and capabilities behind a handle. Proper classification guides read/write strategies, timeouts, locking, caching, retries, and durability—allowing programs to handle diverse filesystems and devices cleanly without tying logic to a specific programming language.
