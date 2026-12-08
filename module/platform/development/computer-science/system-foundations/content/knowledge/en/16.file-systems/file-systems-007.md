# Sparse Files, Block Allocation, Extents, and Fragmentation

## 1. Why understand how files occupy space on disk?

A file can have a very large logical size while occupying only a small fraction of storage space. Conversely, two files with the same logical size can require different numbers of physical blocks depending on how they were written, the file system, and the degree of fragmentation.

To explain this phenomenon, three concepts must be distinguished:

- **Logical size:** the number of bytes the file presents to the application, typically reported by the file size attribute.
- **Allocated data space:** the amount of storage blocks the file system has reserved for file content. Metadata such as inodes, bitmaps, or extent trees also occupies space on the file system, though it is usually not counted toward the file's own data block count.
- **Physical layout:** the positions and contiguous runs of blocks the file system uses to map the file's logical bytes or blocks onto the device.

A **sparse file** has logical address ranges that have not had data blocks allocated. When an application reads those regions, the file system returns zero bytes as if the data region contained zeros, without needing to store those zero bytes on the device.

File systems typically allocate space in blocks or contiguous groups of blocks called **extents**. When a file's blocks are scattered, the file is fragmented. Extents represent many contiguous blocks with a compact descriptor, though they do not guarantee that every file always resides in a single physical run.

In **Computer Science System Foundations**, this topic connects file system structures, inodes, metadata, storage devices, caches, I/O performance, and data reliability.

## 2. Logical size and allocated space

Suppose a file has a logical size of 1 GiB. If only a single 4 KiB block is written in the middle of the file, the file system may allocate only a few data blocks along with the required metadata. The rest consists of holes.

Thus, two numbers can differ greatly:

| Property | Meaning |
|---|---|
| Logical size | File length seen by the application |
| Allocated blocks | Blocks allocated for the file |
| Physical placement | Block locations on the device |
| Metadata overhead | Space for inodes, extent trees, bitmaps, and other metadata |

On Linux, the **`ls -l`** command usually displays the logical size. The **`du`** command usually reports allocated space according to the accounting of the tool and file system. The **`du --apparent-size`** command reports the logical size. Therefore, a sparse file can show 1 GiB in `ls` while occupying only a few KiB or MiB according to `du`.

Allocated space should not be treated as an identical absolute number across all systems. Metadata, block size, compression, copy-on-write, snapshots, and how the file system reports block counts can make the figures differ.

### 2.1. Observing with stat

On Linux, the `st_size` field in `stat` represents the logical size. The `st_blocks` field typically counts the number of 512-byte units allocated for file content. This is the Linux interpretation; cross-platform programs should not assume every system uses the same unit or calculation.

You can inspect using:

~~~sh
stat sparse.img
ls -lh sparse.img
du -h sparse.img
du --apparent-size -h sparse.img
~~~

If the file has large holes, the sizes reported by `ls` and `du` can differ substantially. Results also depend on the file system and tools.

## 3. What is a hole in a sparse file?

A **hole** is a logical address range in a file that has no corresponding allocated data blocks. When reading this range, the application receives zero bytes.

For example, a file has a logical size of 16 KiB and only has data in two regions:

~~~text
Logical offset:
0 KiB       4 KiB       8 KiB       12 KiB      16 KiB
|-----------|-----------|-----------|-----------|
|   DATA    |   HOLE    |   DATA    |   HOLE    |
|-----------|-----------|-----------|-----------|

Reading the HOLE region returns zero bytes.
~~~

A hole is not a region containing zero bytes that were actually written. It is a logical space interval for which the file system does not need to keep data blocks. The difference can be observed through the allocated block count and through tools that query extents.

From the application's perspective, reading a hole must produce the same result as reading data consisting of zero bytes. This allows a sparse file to behave like a normal file with the declared logical size.

## 4. Holes vs. written zero data

There are two ways a file region can read back as all zero bytes:

1. **Hole:** no data blocks are allocated for that region; the file system synthesizes zero bytes on read.
2. **Allocated zero data:** blocks have been allocated and actually contain zero bytes, or the file system keeps an equivalent extent form guaranteed to return zeros.

Both cases have the same logical content, yet differ in storage and metadata cost.

~~~text
Same content when read by the application:

Case A: HOLE
  logical range -> no data extent -> read returns 0

Case B: ZERO DATA
  logical range -> physical blocks containing 0 -> read returns 0
~~~

Writing an all-zero buffer with `write` does not necessarily create a hole. Normally, that operation writes data into allocated blocks. Some file systems can detect zero ranges, compress, or optimize via their own mechanisms, but applications should not assume every zero range automatically becomes sparse.

## 5. Creating and extending sparse files

There are several ways to create holes:

- Increase the file size with `truncate` or `ftruncate` without writing the entire new region.
- Use `lseek` to jump over a gap and write data at a further offset.
- Use specialized APIs to punch a hole or manage extents.
- Create virtual disk images with a large logical capacity while writing only used blocks.

When extending a file with `ftruncate`, the logical size increases. The extended region reads back as zeros; the file system can represent it as a hole rather than allocating all data blocks. Exact allocation behavior still depends on the file system.

When using `lseek` to move the offset past EOF and then writing, the gap between the old EOF and the new write position becomes a zero-filled region on read. If a specific logical size is needed afterward, `ftruncate` can be used to set the file length.

Shell example:

~~~sh
truncate -s 1G sparse.img
~~~

The command above sets the file's logical size to 1 GiB. It does not require writing 1 GiB of zeros to the device. The file system can keep most of that region as a hole.

## 6. C example creating a sparse file

The following program creates a 1 GiB logical file, writes one byte at offset 512 MiB, and prints the logical size and allocated blocks.

~~~c
#define _GNU_SOURCE
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>
#include <stdio.h>
#include <stdlib.h>

int main(void) {
    const char *path = "sparse-demo.bin";
    int fd = open(path, O_CREAT | O_TRUNC | O_RDWR, 0644);
    if (fd < 0) {
        perror("open");
        return 1;
    }

    off_t logical_size = (off_t)1 << 30;  /* 1 GiB */
    off_t write_offset = (off_t)512 << 20; /* 512 MiB */

    if (ftruncate(fd, logical_size) < 0) {
        perror("ftruncate");
        close(fd);
        return 1;
    }

    char marker = 'X';
    if (pwrite(fd, &marker, 1, write_offset) != 1) {
        perror("pwrite");
        close(fd);
        return 1;
    }

    struct stat st;
    if (fstat(fd, &st) < 0) {
        perror("fstat");
        close(fd);
        return 1;
    }

    printf("logical bytes: %lld\n", (long long)st.st_size);
    printf("allocated bytes (Linux estimate): %lld\n",
           (long long)st.st_blocks * 512);

    close(fd);
    return 0;
}
~~~

On file systems supporting sparse files, the regions before and after the `'X'` byte can be holes. The actual allocated bytes do not necessarily equal exactly one block: the file system can allocate by block, cluster, extent, or add metadata. Running the program on different file systems can produce different results.

## 7. Storage blocks and file offset mapping

File systems generally do not manage individual bytes separately on the device. They allocate in units of blocks or clusters. A common block size on Unix-like file systems can be 4 KiB, though the exact value depends on the file system and configuration.

The application sees byte offsets. The file system must map:

~~~text
Application byte offset
          |
          v
Logical file block
          |
          v
Inode mapping metadata
          |
          v
Physical block or extent on the device
~~~

Example with 4 KiB logical blocks:

- Offsets 0 to 4095 belong to logical block 0.
- Offsets 4096 to 8191 belong to logical block 1.
- Offsets 8192 to 12287 belong to logical block 2.

If logical block 1 is not allocated, it can be a hole. Logical blocks 0 and 2 can still be mapped to different physical locations.

The file system must also manage metadata, access permissions, timestamps, directory links, journals, or structural logs depending on its design.

## 8. Block allocation strategies

File system history includes several ways to represent data locations. Three basic schemes help explain why extents are widely used.

### 8.1. Contiguous allocation

The file is stored in one contiguous run of blocks. Metadata only needs the starting location and length.

Advantages:

- Efficient sequential access.
- Simple random access because offsets convert directly to blocks.
- Compact metadata.

Disadvantages:

- Hard to extend if the adjacent region is already used by another file.
- Can create external free-space fragmentation.
- A growing file may have to be moved or allocated another segment.

### 8.2. Linked allocation

Each block holds data plus a pointer to the next block. A file is formed from a chain of blocks that can be scattered.

Advantages:

- Easy to extend by appending new blocks.
- Does not require a large contiguous free region.

Disadvantages:

- Slow random access because pointers must be traversed.
- Pointers occupy part of each block's capacity.
- A corrupted pointer can make the rest of the chain inaccessible.

### 8.3. Indexed allocation

The file system stores a list or index structure mapping logical blocks to physical blocks. Classic inode systems can use direct pointers and levels of indirect pointers.

Advantages:

- Better random access than linked allocation.
- Data blocks can be scattered.

Disadvantages:

- Requires index metadata.
- Large files may need multiple levels of indirection.
- Many contiguous blocks may still require many entries without a range-merging mechanism.

Extents are a common improvement: instead of recording one entry per block, the file system records one segment consisting of many contiguous blocks.

## 9. What is an extent?

An **extent** is a descriptor for a contiguous range of blocks in a file. An extent is typically represented by:

- Logical start: the first logical block of the file in the segment.
- Physical start: the first physical block on the device.
- Length: the number of contiguous blocks in the segment.
- Certain status flags, such as whether the extent has written data or is preallocated.

Example:

~~~text
Logical blocks       Physical blocks
0 - 7        ----->  1200 - 1207
8 - 11       ----->  9000 - 9003
12 - 19      ----->  1500 - 1507
~~~

The file has 20 logical blocks yet needs only three extents to describe them. If stored block by block, metadata would require many more entries.

Extents reduce metadata overhead and improve sequential read/write capability when the blocks of a logical region lie contiguously on the device. However, a file can have many extents if the file system cannot find a sufficiently large physical region or if the file grows over multiple points in time.

## 10. Extent trees and mapping metadata

When a file has many extents, the file system needs a structure to locate the extent corresponding to a logical block. Some file systems use an extent tree, typically a balanced tree or similar index structure.

~~~mermaid
flowchart TD
    INODE["Inode / file metadata"]
    ROOT["Root extent node"]
    LEAF1["Leaf: logical 0-7 -> physical 1200-1207"]
    LEAF2["Leaf: logical 8-11 -> physical 9000-9003"]
    LEAF3["Leaf: logical 12-19 -> physical 1500-1507"]
    INODE --> ROOT
    ROOT --> LEAF1
    ROOT --> LEAF2
    ROOT --> LEAF3
~~~

The file system looks up the logical offset, finds the extent containing the logical block, and computes the corresponding physical location. The tree structure keeps lookups efficient when a file has many extents.

On Linux, ext4 uses extent trees for many regular files. XFS also uses an extent-based mechanism. Encoding, limits, and metadata management vary across file systems; do not assume every file system uses the exact same internal structure.

## 11. Unwritten extents and preallocation

An extent can be allocated without yet containing data written by an application. The file system can mark it as an **unwritten extent**. When reading that region, the application still receives zero bytes; when writing data, the file system transitions the extent state according to its own mechanism.

This mechanism is useful for preallocation:

- Reserve space in advance for a file that will grow.
- Reduce the risk of running out of space mid-way through a critical write sequence.
- Reduce fragmentation caused by future sequential writes.
- Maintain logical size or file state according to API mode.

Preallocation does not mean every block already contains application data. It can be a reserved region guaranteed to read back as zeros until written.

## 12. Bitmaps, block groups, and free-space selection

A file system must know which blocks are in use and which blocks are free. One common approach is a **bitmap**: each bit or group of bits represents the allocation status of a block.

~~~text
Example bitmap:
Block:  0 1 2 3 4 5 6 7 8 9
Used:   1 1 0 0 0 1 1 0 0 1

1 = allocated
0 = free
~~~

Bitmaps help locate free regions, though allocation algorithms must also consider locality and the length of contiguous runs.

File systems can divide the device into block groups or allocation groups. Each group's metadata describes inodes, data blocks, and nearby free space. When creating or extending a file, the allocator tries to place data close to related metadata or data to reduce seeks on mechanical disks and improve locality.

Allocation algorithms can consider:

- Number of contiguous blocks needed.
- Location of the file's existing data.
- Free space within the block group.
- File size and growth predictions.
- Overall file system fragmentation level.
- Delayed allocation and writeback policies.

Modern file systems commonly use multi-block allocators to find suitable block runs instead of allocating blocks one by one independently.

## 13. What is fragmentation?

**Fragmentation** occurs when data or free space is split into many pieces, making allocation or access less efficient.

Distinguish between:

- **File fragmentation:** contiguous logical blocks of one file reside in many non-contiguous physical segments.
- **Free-space fragmentation:** free space is broken into many small regions; it becomes hard to find a large contiguous region.
- **Internal fragmentation:** allocated space not used by data, such as leftover space in the last block or a large cluster.
- **Metadata fragmentation:** file metadata or mapping structures are split across many regions, increasing access overhead.

For example, a file with 100 logical blocks mapped by 50 small extents may require more management and access operations than a file with only a few large extents.

Fragmentation does not mean data corruption. It primarily affects access cost, allocation ability, and performance; rather, metadata or device errors are what cause data corruption.

## 14. Extents reduce metadata but do not eliminate fragmentation

If a file is written sequentially when large free regions exist, the allocator can assign one long extent. If a file is written piecemeal over time, interleaved with creating/deleting other files, new blocks may end up in many locations.

~~~text
Low-fragmentation file:
Logical:  [0-----------------------63]
Physical: [1200-------------------1263]

Fragmented file:
Logical:  [0------7][8------15][16-----23]
Physical: [1200-1207][9000-9007][3100-3107]
~~~

Extents merge adjacent blocks into one entry. Yet when physical segments are not adjacent, the file system still needs multiple extents. If large free regions become broken up, the allocator struggles to find long extents.

A file can accumulate many extents due to appends, random writes, truncates, copy-on-write, snapshots, or concurrent activity by multiple processes.

## 15. Why does fragmentation affect performance?

On mechanical hard drives (HDDs), accessing scattered physical segments can increase seek time and rotational latency. Reading one long extent sequentially is usually advantageous over reading many distant extents.

On SSDs and NVMe, there is no mechanical read head to seek, so the cost of fragmentation differs from HDDs. Still, fragmentation can affect:

- Number of metadata lookups.
- Number of I/O requests and request sizes.
- Degree of workload sequentiality.
- Caches, read-ahead, and writeback.
- File system mapping management work.
- Ability to sustain performance when the device fills up or under random-write workloads.

One should not conclude that SSDs are completely immune to fragmentation. Real-world impact depends on the file system, firmware, workload, fullness level, and how the device handles writes/erases.

## 16. Delayed allocation and batched writes

Some file systems defer deciding block locations until the data is written down to the device. This mechanism is commonly called **delayed allocation**.

Instead of allocating blocks immediately on every `write` into the page cache, the file system can wait until writeback and coalesce more data to allocate a larger region. This helps:

- Find longer extents.
- Reduce fragmentation during sequential writes.
- Batch multiple metadata updates.
- Leverage information about actual write sizes.

However, delayed allocation also has operational consequences: a `write` can succeed when data is only in the page cache, while an `ENOSPC` error may appear later during writeback or synchronization. Applications need to understand the difference between a successful `write`, flushed data, and data durable as required.

`fsync` requests synchronizing file data along with necessary metadata; `fdatasync` focuses on data and metadata needed to retrieve that data, so it may skip certain metadata that does not affect content. Applications must check error returns from these synchronization calls; they do not replace storage error-handling design.

## 17. Preallocation with fallocate and posix_fallocate

On Linux, **`fallocate()`** can ask the file system to preallocate space for a file. This is useful when an application knows the size it will write ahead of time, such as creating virtual disk images or large data files.

Some common Linux modes:

| Mode | General effect |
|---|---|
| Default `fallocate` | Allocates storage space; can extend file size |
| `FALLOC_FL_KEEP_SIZE` | Allocates space while keeping the logical size unchanged |
| `FALLOC_FL_PUNCH_HOLE` combined with `KEEP_SIZE` | Deallocates block region while keeping logical size unchanged; punched part reads as zero |
| `FALLOC_FL_ZERO_RANGE` | Zeroes a range; file system may use unwritten extents instead of physically writing zeros |

Modes depend on kernel and file system. Applications must check errors such as `EOPNOTSUPP` or `EINVAL` when the file system does not support the desired mode.

**`posix_fallocate()`** is the POSIX interface for ensuring space for a file range, helping subsequent writes in that range avoid failing solely due to lack of space. The function does not promise that the space is allocated as a single contiguous physical extent. It returns an error code directly per its contract; do not assume errors are always reported via `errno` like `read()`.

Preallocation is useful when an application wants to detect out-of-space conditions early. However, it can reserve space before data is actually written, affecting other processes.

## 18. Hole punching and freeing data regions

When a large file no longer needs a region of data, an application may want to free those blocks while preserving the offsets of subsequent data. This is the goal of **hole punching**.

For example, on Linux, `FALLOC_FL_PUNCH_HOLE` is usually used together with `FALLOC_FL_KEEP_SIZE`. The punched region will read back as zero; the file system frees complete blocks that can be reclaimed. If the range begins or ends mid-block, the file system handles boundary portions according to API rules, typically by zeroing bytes remaining in retained blocks.

Applications must note:

- Verify the file system supports hole punching.
- Offset and length must comply with API constraints.
- The operation can fail due to permissions, file system, or file state.
- Regions currently mapped via `mmap` or accessed by other processes must be synchronized per application design.
- Hole punching is not a guaranteed physical secure-erasure method on the device.

An example use case is virtual machine disk images: when a block region no longer holds data, image management software can punch holes to reduce allocated space in the backing file.

## 19. Finding data and hole regions with SEEK_DATA / SEEK_HOLE

On Linux and some Unix-like systems, `lseek` supports `SEEK_DATA` and `SEEK_HOLE` to locate the next data region and the next hole region.

- `SEEK_DATA` finds the next offset the file system considers to contain data.
- `SEEK_HOLE` finds the next offset the file system considers to be a hole.
- If no suitable data region remains, `lseek` can return `ENXIO`.
- If the file system does not support this query method, `EINVAL` may be returned.
- File systems are allowed to report mapping at a coarse granularity; not every zero byte is classified as a hole.

Pseudocode:

~~~c
off_t pos = 0;

while (pos < file_size) {
    off_t data = lseek(fd, pos, SEEK_DATA);
    if (data < 0) {
        /* Handle ENXIO, EINVAL, or other error. */
        break;
    }

    off_t hole = lseek(fd, data, SEEK_HOLE);
    if (hole < 0) {
        /* Handle error. */
        break;
    }

    printf("data: [%lld, %lld)\n",
           (long long)data, (long long)hole);

    pos = hole;
}
~~~

This is a way to observe logical regions, not an exact physical map. A file system may report the entire file as data even if there are zero blocks, or report holes aligned to block/extent boundaries rather than individual bytes.

## 20. Observing physical extents with FIEMAP and filefrag

`SEEK_DATA`/`SEEK_HOLE` helps detect logical regions containing data or holes. When you need to inspect physical extent mappings on Linux, you can use the **`FIEMAP`** ioctl. The **`filefrag -v`** tool typically presents extent information retrieved from the file system.

~~~sh
filefrag -v sparse-demo.bin
~~~

Output can report logical offset, physical offset, length, and several extent status flags. Flags can indicate unwritten extents, shared extents, delayed allocation, or unknown information, depending on the file system and kernel.

`FIEMAP` is an interface for observing mappings at the time of the query. Mappings can change afterward due to writes, defragmentation, copy-on-write, snapshots, or file system activity. Physical offset here is the location from the file system/block device perspective; on SSDs, the controller further maps device logical addresses to internal flash locations. Do not store physical block numbers and use them as stable addresses for accessing the device.

## 21. Copying sparse files and preserving holes

A copy tool can:

- Recreate holes by seeking past empty regions.
- Write zero bytes for the entire region.
- Use clone/reflink APIs to share extents if the file system supports them.

If a tool writes zeros instead of holes, the logical content remains correct, yet the destination file can occupy much more space. When backing up VM images, database images, or large files with sparse ranges, verify whether the tool preserves the sparse layout.

Some GNU tools support sparse options, for example:

~~~sh
cp --sparse=always source.img destination.img
rsync --sparse source.img destination.img
~~~

Options and behavior depend on tool versions. Check the allocated space of the copy rather than comparing only logical size or byte content.

## 22. Copy-on-write, reflink, and snapshots

Some file systems support **copy-on-write (CoW)** for file data. When creating a reflink copy, two files can reference the same initial data extents instead of copying all blocks immediately.

When one file is modified:

1. The file system allocates new blocks for the modified region.
2. Writes the new data into those blocks.
3. Updates the mapping of the modified file.
4. The other file continues referencing the old data.

~~~mermaid
flowchart TD
    A["File A and File B both reference extent X"]
    W["File A has a region modified"]
    N["File system allocates new extent Y"]
    UA["Mapping of A points to Y"]
    UB["Mapping of B still points to X"]
    A --> W --> N --> UA
    N --> UB
~~~

CoW enables fast snapshots and copies, though it can make mappings more fragmented when many small regions are modified over time. Some file systems also support compression, deduplication, or snapshots via their own mechanisms.

Hard links and reflinks differ: a hard link is multiple directory names pointing to one inode; a reflink creates a separate inode/file while sharing data extents via CoW. The two concepts should not be confused.

## 23. Sparse files in practice

Sparse files are useful when logical size is much larger than the amount of data actually in use.

Examples:

- **Virtual machine disk images:** logical capacity may be hundreds of GiB while the guest has only written part of it.
- **Container images and backing files:** only certain data regions are used.
- **Databases:** data files or temporary files with regions allocated on demand.
- **Log files or offset-addressed data:** applications writing at distant positions.
- **Core dumps and simulation files:** address spaces without data can be represented as holes.
- **Checkpoints and snapshots:** CoW mechanisms can share unchanged extents.

Applications must ensure file formats and backup workflows support sparse files. If a transport or storage system does not preserve holes, data may remain correct, yet storage cost increases sharply.

## 24. Fragmentation and storage choices: HDD, SSD, NVMe

HDDs incur mechanical overhead when the read head must move between physical regions. Long extents and sequential access usually yield clear benefits.

SSD/NVMe drives have no mechanical seek, yet still have constraints and costs:

- Devices write/erase in internal units different from the file system's logical blocks.
- Firmware manages the Flash Translation Layer and garbage collection.
- Small, scattered I/O can increase request counts and management overhead.
- The file system still has to look up extents, update metadata, and manage CoW.
- High fullness levels can make it harder for the allocator to find suitable regions.

Defragmentation can help some workloads, yet it also generates extra writes and can incur significant wear/cost on SSDs. Do not run defrag tools periodically by rote; rely on metrics and the file system's recommendations.

## 25. Holes, discard, and secure data erasure

When punching a hole or deleting a file, the file system can mark blocks as free for reuse. That does not mean the bits on the device have been erased immediately.

On SSDs, discard/TRIM notifies the device that certain logical blocks are no longer in use. The device may process them later. Because of wear leveling, over-provisioning, caches, and internal mechanisms, an application cannot infer that old data has physically disappeared just because the file system reports that region as a hole or free.

If sensitive data must be erased, use data protection mechanisms and sanitization procedures appropriate for the device, file system, and operational policy. Sparse files and hole punching are space-management techniques, not a secure-erase guarantee.

## 26. Common operational mistakes and risks

- **Looking at logical size and concluding used space:** a sparse file can have a large `st_size` yet a small `st_blocks`.
- **Confusing holes with written zero regions:** reading produces the same content, but allocation costs differ.
- **Assuming every file system supports sparse files identically:** hole reporting, preallocation, and extent mapping can differ.
- **Assuming a single `write` writes the entire buffer:** writes can be partial; applications must handle results and errors.
- **Ignoring `ENOSPC` caused by delayed allocation:** errors can surface during writeback or synchronization.
- **Copying in a way that fills holes:** the copy can consume far more space than the original.
- **Assuming long extents mean a file stays unfragmented forever:** writes/deletes and CoW can create additional extents.
- **Using physical offsets as stable addresses:** mappings can change after file system updates.
- **Assuming hole punching physically erases data:** the operation only manages allocation at the file system layer.
- **Ignoring metadata and block sizes:** actual space usage is not solely the sum of bytes written by the application.

## 27. Workflow for designing and testing large files

When an application creates or manages large files, you can follow this workflow:

1. Determine the maximum logical size and expected actual data volume.
2. Choose sparse files if unused regions need to read as zeros and can remain unallocated.
3. Use preallocation if space must be guaranteed before performing critical write sequences.
4. Design offset-based access and handle partial reads/writes.
5. Use extent-friendly write patterns when the workload allows, such as writing sequentially in large regions.
6. Check logical size with `stat` or `ls`.
7. Check allocated blocks with `stat` and `du`.
8. Inspect data/hole regions with `SEEK_DATA`/`SEEK_HOLE` if supported by the file system.
9. Inspect extents with `filefrag`/`FIEMAP` when diagnosis is needed.
10. Verify backup and restore tools preserve sparse layouts.
11. Monitor `ENOSPC`, latency, I/O queues, and fragmentation levels by workload.
12. Test data restoration on the target file system; do not only check that the copy has the same size.

## 28. Key takeaways

- Logical size describes the bytes seen by the application; allocated space describes blocks allocated by the file system.
- Sparse files have holes: reading a hole returns zero bytes without needing to store zero bytes on the device.
- Written zero regions and holes read the same way but differ in allocation.
- File systems map a file's logical blocks to physical blocks or extents.
- An extent describes a contiguous range of blocks and reduces metadata compared to per-block mapping.
- Extent trees help look up mappings when a file has many extents.
- Bitmaps, block groups, and allocators help find free regions and place data with locality.
- File fragmentation, free-space fragmentation, and internal fragmentation are distinct phenomena.
- Extents reduce representation overhead but do not eliminate fragmentation.
- Delayed allocation can yield longer extents, though out-of-space errors can surface late.
- `fallocate`, `posix_fallocate`, and hole punching support space management under their respective API contracts.
- `SEEK_DATA`/`SEEK_HOLE` and `FIEMAP`/`filefrag` help inspect mappings without providing stable physical addresses.
- CoW/reflinks share extents until modified; hard links are a different inode-linking mechanism.
- Sparse layouts must be preserved across backup/restore to keep space benefits.
- Hole punching or discard does not guarantee physical secure data erasure.
