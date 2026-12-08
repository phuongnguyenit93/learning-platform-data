# Sectors, Blocks, Alignment, and Buffering Layers in the Write Path

When a program writes data to a file, the data does not travel straight from a `write()` call to the disk platter or memory chip. The operating system and storage device process the request through multiple layers: application buffers, the page cache, the filesystem, the block I/O layer, drivers, controllers, and internal device caches. Each layer has its own data units and rules.

To understand the performance and durability of write operations, one must distinguish device **sectors**, filesystem **blocks**, and I/O request sizes; understand why alignment to physical sector boundaries matters; and know which buffering layer data resides in when a write call returns.

## 1. A Sector Is the Addressable Unit of a Storage Device

For block storage devices such as HDDs, SSDs, or NVMe devices, the operating system typically reads and writes data using logical addresses called **LBAs (Logical Block Addresses)**. A sector is the data unit tied to how the device exposes this addressing capability.

Two sector sizes must be distinguished:

- **Logical sector size:** size of the logical unit presented by the device to the operating system for LBA reads/writes.
- **Physical sector size:** size of the physical sector the device actually organizes or writes on the storage medium.

Common configurations:

| Device Type | Logical Sector | Physical Sector | Meaning |
| --- | ---: | ---: | --- |
| 512n (512-byte native) | 512 bytes | 512 bytes | Both logical and physical sectors are 512 bytes. |
| 512e (512-byte emulation) | 512 bytes | 4,096 bytes | Device emulates 512-byte logical sectors on 4 KiB physical sectors. |
| 4Kn (4K native) | 4,096 bytes | 4,096 bytes | Both logical and physical sectors are 4 KiB. |

In modern systems, 4 KiB physical sectors are common. A 512e device still allows the OS to send requests in 512-byte logical units, but the device must handle the mismatch between logical and physical sectors internally.

### LBA and Byte Addresses

If a logical sector has size `S` bytes, LBA `n` starts at byte offset `n × S` from the beginning of the device. For example, with 512-byte logical sectors, LBA 8 starts at byte `8 × 512 = 4,096`.

The OS and drivers may represent requests in bytes or sectors depending on the layer; once passed down to the block device, requests are translated into starting logical sector addresses and sector counts. Always use the actual sector size reported by the device rather than assuming every device uses 512 bytes.

## 2. Filesystem Blocks Differ from Device Sectors

A **filesystem block** is the unit a filesystem uses to allocate and manage file data. Block sizes are typically powers of 2, such as 4 KiB, though they depend on the filesystem and formatting options.

One filesystem block can span multiple logical sectors. For example, if a logical sector is 512 bytes and the filesystem block is 4,096 bytes, one block corresponds to 8 logical sectors. On a 4Kn device, a 4 KiB block can map to a single logical sector.

| Concept | Managed By | Purpose |
| --- | --- | --- |
| Logical sector | Device block interface | Addressable unit sent by the OS to the device. |
| Physical sector | Internal device storage structure | Physical unit organized or updated on the storage medium. |
| Filesystem block | Filesystem | Unit for allocating and mapping file data. |
| I/O request | OS and block layer | Describes a read/write operation with offset, length, and attributes; may span multiple sectors. |

The word "block" can also appear in other contexts, such as block I/O or device blocks. When reading documentation, check which layer is being discussed so filesystem allocation units are not confused with device sectors.

A 5,000-byte file does not necessarily occupy exactly 5,000 bytes on the device. If the filesystem allocates in 4 KiB blocks, the file requires two data blocks, or 8,192 bytes of allocated capacity (excluding metadata and other overhead). The unused space at the end of the last block is called slack space.

## 3. What Is Alignment?

A data region or I/O request is **aligned** to a boundary when its starting address is a multiple of that boundary; depending on requirements, its length may also need to be a corresponding multiple.

For example, 4 KiB alignment means the starting address is divisible by 4,096. Addresses such as 0, 4,096, 8,192, and 12,288 are aligned to a 4 KiB boundary. Addresses 512 or 6,144 are not 4 KiB aligned.

Alignment can be considered at multiple layers:

- **Partition alignment:** the partition start is placed on a boundary suited to physical sectors and device structure.
- **Filesystem block alignment:** filesystem blocks or allocation regions map cleanly onto underlying I/O boundaries.
- **Buffer and I/O request alignment:** memory buffer address, offset, and length satisfy API or device requirements, especially when using direct I/O.

Alignment across layers is related but not identical. A well-aligned partition does not automatically guarantee all application buffers are aligned; an aligned memory buffer also cannot fix a partition whose start is offset from physical boundaries.

## 4. Why Can Misalignment Slow Down Writes?

Consider a 512e drive with 512-byte logical sectors and 4 KiB physical sectors. One physical sector holds 8 logical sectors. If the OS writes a single 512-byte logical sector inside a 4 KiB physical sector, the device may have to read the physical sector, modify the corresponding 512 bytes, and write back the entire physical sector. This process is commonly called **read-modify-write (RMW)**.

RMW increases device work, can add latency, and reduces throughput for many small writes, especially when misaligned or not spanning full physical sectors.

Illustrative example: a 4 KiB write request starting at byte 512. It spans bytes 512 through 4,607, touching two 4 KiB physical sector regions: bytes 0–4,095 and bytes 4,096–8,191. The device may have to update both physical regions even though the application only sent 4 KiB of data.

```text
4 KiB physical sector boundaries:
|---------------- 0 .. 4095 ----------------|---------------- 4096 .. 8191 ---------------|
| first 512 B  |<------ write starting at 512, length 4096 B ------->| remaining bytes     |
                 ^                                                ^
                 byte 512                                         byte 4607

Write request touches two physical sectors.
```

If the request starts at byte 4,096 and has length 4,096 bytes, it matches one 4 KiB physical sector cleanly. The device can handle it more directly, though details depend on cache, firmware, and storage technology.

RMW is a potential consequence, not a guarantee that every misaligned write triggers the exact same physical sequence. Controllers can coalesce requests, hold data in cache, or optimize internally. Still, proper alignment avoids many inefficient update patterns.

## 5. Partition and Filesystem Block Alignment

On a 512e device, if a partition starts at a byte offset divisible by 4,096, the first 4 KiB filesystem block can align with physical sector boundaries. If the partition starts offset by 512 bytes, many 4 KiB filesystem blocks may straddle two physical sectors.

Modern partitioning tools typically align partitions on 1 MiB boundaries. This value is divisible by 4 KiB and many common sector sizes, while leaving appropriate room for storage structures. This is a common convention rather than a fixed requirement for all devices.

Example with 512-byte logical sectors:

- A partition starting at LBA 2,048 has byte offset `2,048 × 512 = 1,048,576` bytes, or 1 MiB, aligned to 4 KiB.
- A partition starting at LBA 2,049 has byte offset `1,049,088` bytes, misaligned by 512 bytes from a 4 KiB boundary.

When creating a filesystem, consider block size, logical/physical sector sizes reported by the device, and filesystem parameters. Choosing a larger block size can reduce metadata or improve sequential access efficiency in some workloads, but can also increase slack space for many small files.

## 6. Buffering and Cache Layers in the Write Path

A write operation can pass through multiple temporary storage layers. Each layer helps reduce slow physical accesses, batch small operations, or decouple the data producer's speed from device speed.

### User-Space Buffers

A program may prepare data in a memory region and call `write()` or an equivalent API. I/O libraries such as `stdio` can also maintain their own buffers: multiple small `fwrite()` calls are batched before the library invokes the kernel. Thus, an application-level write does not necessarily correspond immediately to a system call.

### Kernel Page Cache

With buffered I/O, the kernel typically copies data from the user buffer into the **page cache**. Memory pages holding new data are marked dirty. The system call can return once the kernel has accepted the data, while the data still resides in RAM and has not yet been written to the device.

The kernel performs writeback to flush dirty pages down to the filesystem and device based on time policies, memory pressure, or explicit sync requests. The page cache also allows subsequent reads to serve data from RAM instead of accessing the device.

### Filesystem Buffers and Structures

The filesystem maps file offsets to storage blocks, manages metadata, and may write logs/journals or use copy-on-write. A data write can modify both data blocks and metadata such as file size, modification time, or block mapping trees.

A journal generally helps the filesystem recover metadata structures after a crash according to the configured journaling mode. That does not automatically guarantee all application data has been durably written, nor does it make a multi-file application transaction atomic.

### Block Layer and I/O Queues

After the filesystem generates block I/O requests, the kernel's block layer can reorder, merge adjacent requests, or split large requests to fit device limits. Drivers pass requests to the controller. On modern devices, multiple requests can be queued and processed concurrently; completion order may differ from submission order if protocols and ordering constraints permit.

### Internal Device Cache

HDDs and SSDs can have internal write caches. SSDs also have a flash translation layer (FTL) controller mapping logical addresses to physical locations on NAND. NAND typically writes by page and erases by larger erase blocks; hence, a single logical sector write can translate into complex internal operations. The operating system usually does not see physical NAND locations directly.

```mermaid
flowchart TD
    A[Application produces data] --> B[Application / stdio buffer]
    B --> C[write or write API]
    C --> D[Kernel page cache<br/>dirty pages]
    D --> E[Filesystem<br/>block mapping and metadata]
    E --> F[Block layer<br/>merge, split, and queue I/O]
    F --> G[Driver and controller]
    G --> H[Device cache]
    H --> I[Storage medium<br/>magnetic platters or flash]
```

This diagram is a conceptual model. Depending on APIs, filesystems, operating systems, and devices, some layers may be bypassed, combined, or implemented differently.

## 7. Buffered I/O and Direct I/O

**Buffered I/O** is the standard I/O path in which the kernel uses the page cache. Applications read/write data via system calls; the kernel can cache data in RAM, coalesce writes, and perform writeback later.

The advantage of buffered I/O is simplicity and cache utilization. An application writing the same data repeatedly can avoid some device accesses. The drawback is that data may not be durable when the system call returns; applications need explicit synchronization if data must survive power loss or crashes.

**Direct I/O** (such as `O_DIRECT` on some operating systems) allows an application to request that I/O bypass the kernel page cache for file data. This can be useful for applications that manage their own cache or workloads requiring tight I/O control, but usually imposes alignment requirements on buffer addresses, offsets, and lengths. Exact requirements depend on the OS, filesystem, and device.

Direct I/O does not mean data goes straight to physical media bypassing all caches. The device, controller, or firmware may still use its own cache. Direct I/O also does not automatically guarantee power-loss durability; applications still must use proper platform synchronization and flush mechanisms.

## 8. When Is a Write Considered Durable?

A crucial point is that **a write call returning success does not mean data resides safely on the storage medium**.

With buffered I/O, `write()` typically reports the number of bytes accepted by the kernel from the application. Data may still sit in the page cache. Even after data has been sent to the device, it may remain in a controller or device write cache.

Related mechanisms:

- **`fsync(fd)`:** requests synchronization of file data and necessary metadata down to the device per the OS and filesystem contract.
- **`fdatasync(fd)`:** focuses on synchronizing data and metadata needed to read that data back, potentially skipping metadata that does not affect content retrieval.
- **`O_SYNC` and `O_DSYNC`:** file open flags requesting writes follow corresponding synchronous semantics.
- **Flush and FUA:** at the device/block layer, flush or Force Unit Access commands can request data bypass volatile write caches or be written with device durability semantics.

Exact guarantees depend on the OS, filesystem, driver, protocol, and whether the device honors flush/FUA properly. If a device reports completion while data sits in an unprotected volatile cache, the application cannot infer physical durability merely from a system call returning.

If a program creates or renames a file and needs the directory change to survive a crash, on some POSIX systems the parent directory must also be synchronized after the create or rename operation. Exact guarantees should be checked against the documentation of the OS and filesystem in use.

Synchronizing data also does not make every multi-block operation atomic. Power loss midway through a large write can leave a partially updated state if the application or storage system lacks an appropriate transactional/atomic write mechanism.

## 9. Small Writes, Large Writes, and Performance

Request size and ordering affect performance:

- **Sequential, contiguous writes:** adjacent blocks can be merged into larger requests, reducing command overhead and making good use of bandwidth.
- **Small, random writes:** many small requests to scattered locations increase scheduling, metadata handling, and queue management overhead; on devices with large physical sectors, misaligned writes can also trigger RMW.
- **Per-write synchronous writes:** if each write must wait for durable device confirmation, per-operation latency can dominate throughput.
- **Batched writes:** grouping multiple updates before syncing once can raise throughput, but lengthens the window where data is not yet durable and increases the data at risk during a crash.

There is no single optimal I/O size for every workload. Databases, logging systems, file servers, and streaming applications have different access patterns. When optimizing, measure latency, throughput, queue depth, cache hit ratio, request sizes, and synchronous write ratio on the actual target hardware.

## 10. Example: Tracing a 4 KiB Write

Suppose an application updates 4 KiB of data in a file using buffered I/O:

1. The application prepares 4 KiB of data in memory and calls `write()`.
2. The kernel receives the data, updates the page cache, and marks the corresponding pages dirty. The system call may return at this point.
3. The filesystem determines where the file's data blocks reside on the device and updates necessary metadata.
4. When writeback runs, the filesystem submits block I/O requests to the block layer.
5. The block layer may merge or split requests; the driver sends commands to the storage controller.
6. The device receives the data, possibly buffers it in cache, and performs internal mapping to the physical medium.
7. If the application needs synchronous confirmation, it calls `fsync()` or an equivalent mechanism. The kernel and device perform the required flush steps per the platform contract before reporting completion.

If the application writes at byte offset 512 on a 512e device, the 4 KiB request can straddle two 4 KiB physical sectors. If written at byte offset 4,096 with length 4,096 bytes, the request aligns with physical boundaries. Both cases still traverse caching and writeback layers; alignment addresses only one aspect of the write path.

## 11. Common Misconceptions When Reading Storage Information

- **Equating sectors with filesystem blocks:** sectors belong to the device block interface; filesystem blocks are allocation units of the filesystem.
- **Assuming logical sectors always equal physical sectors:** 512e devices expose 512-byte logical sectors while using 4 KiB physical sectors.
- **Assuming a 4 KiB block always aligns with physical sectors:** alignment also depends on partition offset and how the filesystem maps blocks.
- **Assuming `write()` returning success means data is durable:** buffered I/O may only have updated the page cache.
- **Assuming Direct I/O bypasses all caches:** it typically bypasses the kernel page cache for data, but devices can still use internal caches.
- **Assuming journaling protects all application data:** journaling primarily protects filesystem structural consistency per configured mode; it does not automatically make all application operations atomic.
- **Assuming a large write is always atomic:** durability and atomicity are distinct properties; know the exact guarantees of the filesystem and device.

## Takeaways

- Logical sectors are the addressable units presented by the device; physical sectors describe the underlying physical storage units inside the device.
- Filesystem blocks are data allocation units of the filesystem and may span multiple logical sectors.
- Aligning partitions, blocks, buffers, and I/O requests helps lower layers process data efficiently; misaligned writes on 512e devices can trigger read-modify-write.
- The write path typically traverses application buffers, the page cache, filesystem, block layer, drivers, device cache, and physical storage medium.
- Buffered I/O leverages the page cache; Direct I/O can bypass the page cache but imposes alignment requirements and does not by itself guarantee durability.
- A successful `write()` return does not guarantee data is durable. Use `fsync`, `fdatasync`, flush, or equivalent mechanisms when durability is required.
- Durability, atomicity, and performance are distinct properties; evaluate them across the entire write path and platform contract.
