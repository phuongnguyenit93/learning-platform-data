# SSDs: Flash, FTL, Garbage Collection, and Write Amplification

In the **Computer Science System Foundations** module, persistent storage helps learners understand how data continues to exist after a computer shuts down or restarts. An SSD (*Solid-State Drive*) uses NAND flash memory to store data without moving mechanical parts. However, NAND flash has different write and erase semantics from the block device abstraction seen by the operating system. The SSD controller must translate logical read/write requests into operations on physical memory cells.

Three key mechanisms enable an SSD to do this: the **FTL** (*Flash Translation Layer*), **garbage collection**, and **wear leveling**. These mechanisms also create **write amplification**: the amount of data actually written to NAND can exceed the amount of data the host sends to the SSD. Understanding how they interact explains SSD performance, lifespan, and behavior when capacity fills up or write workloads change.

## Learning Objectives

After this lesson, learners will be able to:

- Describe how NAND flash organizes data into cells, pages, and blocks.
- Explain why NAND reads/writes by page but must erase by block.
- Present the role of the SSD controller and the Flash Translation Layer.
- Describe out-of-place updates and how the FTL maps logical addresses to physical NAND locations.
- Explain garbage collection, wear leveling, and over-provisioning.
- Calculate write amplification from host-written data and actual NAND-written data.
- Analyze the impact of write amplification on latency, throughput, and NAND endurance.
- Explain the role of TRIM/discard and how to prepare workloads for stable SSD operation.

## 1. SSDs and NAND Flash Memory

An **SSD** is a storage device that uses semiconductor memory to retain data. Most common SSDs today use NAND flash. NAND is *non-volatile* memory, so data can be retained when the computer is powered off.

An SSD typically consists of these main components:

- **SSD controller:** handles host commands, manages NAND, performs error correction, maps addresses, and schedules operations.
- **NAND flash packages:** contain NAND memory chips, organized internally into dies, planes, blocks, and pages.
- **DRAM or SRAM:** may be used as a data cache or mapping-table cache; some DRAM-less SSDs rely on host memory or internal SRAM.
- **Firmware:** implements the FTL, garbage collection, wear leveling, error management, and other control algorithms.
- **Host interface:** connects to the computer via SATA, PCIe/NVMe, or another interface.

Simplified functional diagram:

```mermaid
flowchart LR
    HOST[Operating System / Host] <-->|SATA or PCIe/NVMe| CTRL[SSD Controller and Firmware]
    CTRL <--> MAP[FTL Mapping Table / Cache]
    CTRL <--> BUF[DRAM or SRAM if present]
    CTRL <--> NAND[NAND Flash: multiple channels, dies, planes, blocks, pages]
```

A controller can access multiple channels and multiple NAND dies in parallel. This parallelism boosts throughput, though the controller must still coordinate operations with varying latencies and constraints.

### Cells and Bits Stored per Cell

A NAND **cell** stores an electrical charge state or voltage level representing data. Depending on the technology, a cell can represent one or multiple bits:

| NAND Type | Bits per Cell | General Characteristics |
|---|---:|---|
| SLC (*Single-Level Cell*) | 1 | Fewer state levels; typically better endurance and latency, high cost per bit |
| MLC (*Multi-Level Cell*, commercially often referring to 2-bit cells) | 2 | Higher storage density than SLC |
| TLC (*Triple-Level Cell*) | 3 | Higher density; requires distinguishing more voltage levels |
| QLC (*Quad-Level Cell*) | 4 | High density; typically lower write endurance and direct write performance than TLC/SLC |

As the number of bits per cell increases, the number of state levels to distinguish also increases. Voltage margins, noise, wear, and charge retention become more critical. The controller must employ stronger ECC, adaptive read algorithms, and appropriate write strategies. Some SSDs use an SLC cache region to absorb short bursts of writes before moving data to TLC or QLC regions.

One should not conclude that all TLC SSDs are slow or all QLC SSDs are unsuitable. Real-world performance also depends on the controller, die count, cache size, firmware, drive fullness, and workload type.

## 2. NAND Organizes Data by Page and Block

NAND flash has an asymmetric write/erase structure:

- A **page** is the basic unit typically used for reading and *programming* (writing) data.
- A **block** consists of many pages and is the smallest unit of *erasure*.

A block can contain dozens, hundreds, or more pages depending on the NAND generation. Exact sizes depend on the chip; the key point is that a page is smaller than a block, and a single page cannot normally be erased independently.

```text
A NAND block
+---------------------------------------+
| Page 0 | Page 1 | Page 2 | Page 3 | ...|
+---------------------------------------+
       Read / program by page
       Erase entire block
```

NAND generally allows programming free pages according to chip rules. Once a page has been programmed, to safely change its contents, the controller normally writes the new data to another page and marks the old page as invalid. To reuse the old page, the entire block containing it must be erased.

This is why an SSD cannot simply overwrite in place the way an application envisions updating a sector on disk. The controller must track physical data locations and reclaim blocks containing obsolete pages.

### Read, Program, and Erase

The three fundamental operations have different characteristics:

| Operation | Typical Unit | Meaning |
|---|---|---|
| Read | Page or partial page via chip interface | Reads cell states to recover data |
| Program | Page | Writes new data into an unused page per chip rules |
| Erase | Block | Resets cells in the entire block to a writable state |

Program and erase times are much longer than typical CPU operations, and block erasure can cause stalls if required directly on the write path. SSDs try to hide this latency using spare blocks, out-of-place writes, and background garbage collection.

## 3. Why Is a Flash Translation Layer Needed?

Operating systems typically view an SSD as a block storage device with logical addresses called **LBAs** (*Logical Block Addresses*). The OS sends read or write commands to LBA ranges. However, NAND is organized into physical pages and blocks, and data can move during garbage collection and wear leveling.

The **Flash Translation Layer (FTL)** is the firmware layer inside the SSD controller responsible for translating logical addresses used by the host into physical locations in NAND. The FTL lets the device present a stable logical block address space even while physical data is frequently written elsewhere.

Key responsibilities of the FTL include:

- Mapping LBAs or LBA groups to physical NAND pages.
- Updating mappings when the host writes new data.
- Tracking valid pages, invalid pages, and free blocks.
- Coordinating garbage collection to produce writable blocks.
- Distributing writes to balance wear across blocks.
- Managing metadata, bad blocks, ECC, and state recovery after power loss.

### Logical-to-Physical Mapping

Suppose the host writes data to LBA 100. The FTL might map LBA 100 to physical page P7 in block B2. Later, the host updates LBA 100 again. Because NAND does not directly overwrite already-programmed pages, the FTL writes the new data to a free page, say P3 in block B8, and updates the mapping table:

```text
Before update:
LBA 100  --------------------> Block B2 / Page P7 (valid)

Host writes LBA 100 again:
1. Program new data into Block B8 / Page P3
2. Update mapping for LBA 100 to P3
3. Mark P7 as invalid

After update:
LBA 100  --------------------> Block B8 / Page P3 (valid)
Block B2 / Page P7          -> invalid, waiting for block reclamation
```

This is an **out-of-place** update: new data is written to a different location, and mapping metadata is updated. The old page becomes invalid data and can only be reclaimed when its block is erased.

The FTL can use page-level, block-level, or hybrid multi-level mapping. Page-level mapping is flexible for random writes but can require a large mapping table. Block-level mapping saves metadata space but may incur extra operations for small updates. Modern designs often use hybrid structures and metadata caching to balance capacity, performance, and complexity.

## 4. Data Updates and Page States

With out-of-place updates, a page can be in these general states:

- **Free:** does not yet contain valid data and is ready to be programmed per chip rules.
- **Valid:** currently holds the version of data mapped by the FTL.
- **Invalid:** previously held data, but the corresponding LBA has been written elsewhere or marked no longer in use by the host.

A block can simultaneously hold valid and invalid pages. Since NAND erases only at the block level, reclaiming invalid pages requires the SSD to handle the remaining valid pages first.

```text
Block B4 before garbage collection
+-----------------------------------------------+
| Valid | Invalid | Valid | Invalid | Invalid | Valid | ... |
+-----------------------------------------------+

After relocating Valid pages elsewhere
+-----------------------------------------------+
|     Erase entire block B4 to create free block    |
+-----------------------------------------------+
```

FTL metadata must be updated consistently so that after relocating data, the host still reads the correct version. Firmware must also handle sudden power loss midway through writing new pages, updating mappings, and erasing old blocks. Implementations may use journals, versioned metadata, checkpoints, spare regions, or vendor-specific recovery mechanisms.

## 5. Garbage Collection: Reclaiming Space in SSDs

**Garbage collection (GC)** in an SSD is the process of reclaiming blocks that contain invalid pages to create free writable space. The name resembles garbage collection in programming language runtimes, but the target and mechanics differ: the SSD must relocate remaining valid pages before erasing the entire block.

General workflow:

1. The FTL detects that the free block count has fallen below a required threshold.
2. The controller selects a block containing invalid and valid pages.
3. Valid pages are read and programmed into another block with available space.
4. The mapping table is updated to point to the new locations.
5. The source block is erased once valid data is safely preserved.
6. The newly erased block returns to the free block pool.

```mermaid
flowchart TD
    A[Block with valid and invalid pages] --> B[Select victim block]
    B --> C[Read valid pages]
    C --> D[Program valid pages to another block]
    D --> E[Update FTL mapping]
    E --> F[Erase source block]
    F --> G[Return free block to free pool]
```

### Example of Collecting a Block

Suppose a block has 8 pages, of which 4 are valid and 4 are invalid. The SSD needs to reclaim this block for new writes.

1. The controller copies the 4 valid pages to 4 free pages elsewhere.
2. The FTL updates mappings so LBAs point to the new locations.
3. The SSD erases the old block, reclaiming all 8 pages.

The SSD can then use the 8 reclaimed pages for future writes. The 4 relocated pages are internal SSD work; they are not new data requested by the host.

### Selecting a Victim Block

A simple GC strategy prioritizes blocks with the most invalid pages, since fewer valid pages need copying before erasure. However, firmware must also consider block erase counts, data temperature (hot/cold), data placement, expected latency, and die parallelism. Choosing blocks based solely on invalid page counts can cause uneven wear or create higher overhead later.

### Background and Foreground Garbage Collection

An SSD can run GC in the background when idle or when enough free blocks remain. If the free pool drops low and the host continues writing, the controller may have to run GC directly in the write path (*foreground GC*). Host write requests may then wait while valid data is copied and blocks are erased, causing latency spikes.

This explains why an SSD can run very fast when many free blocks are available yet slow down when nearly full or under sustained random-write workloads. Maintaining free space and issuing appropriate TRIM commands gives the controller better options during collection.

## 6. What Is Write Amplification?

**Write amplification (WA)** measures the ratio between the amount of data the SSD actually programs into NAND and the amount of write data the host sends to the device over the same measurement window.

\[
WA = \frac{\text{Bytes written to NAND}}{\text{Bytes written by host}}
\]

For example, the OS sends 100 GB of writes to the SSD. Due to copying valid pages during GC, metadata updates, and internal operations, the controller performs 180 GB of total NAND programming:

\[
WA = \frac{180}{100} = 1.8
\]

This means on average each host-written byte produces 1.8 bytes physically written to NAND over that interval. The difference is internal write overhead. Actual measurement depends on device counters and may include or exclude certain metadata types.

### Example Calculating WA from Garbage Collection

Suppose the host wants to write 4 new pages. A block to be reclaimed has 8 pages, 4 valid and 4 invalid.

- Host requests new writes: 4 pages.
- GC copies valid data: 4 pages programmed elsewhere.
- Total NAND programs involved: 4 + 4 = 8 pages.

Considering only these operations:

\[
WA = \frac{8\ \text{NAND page programs}}{4\ \text{host page writes}} = 2
\]

A WA of 2 means physical writes are double the host writes. In real SSDs, results also depend on metadata, caching, mapping, batching, data compression if used, and how firmware tracks counters.

### WA and Write Capacity

When WA increases, NAND endures more program operations for the same amount of host-written data. This can:

- Accelerate wear on NAND cells.
- Reduce total host bytes that can be written within a given endurance limit.
- Increase internal activity and power consumption.
- Increase latency when GC must run synchronously with host requests.
- Reduce useful write throughput as the controller spends more time copying pages and erasing blocks.

WA is not a standalone quality metric. A workload with large sequential writes may have lower WA than small random writes, yet efficiency also depends on free space, FTL design, NAND type, and firmware.

## 7. Factors That Increase or Decrease Write Amplification

### Workload Pattern

**Large-block sequential writes** generally allow the SSD to group data efficiently and reduce the number of pages copied during GC. **Small random writes** can update scattered LBAs across many blocks, leaving many blocks with remaining valid pages that must be relocated before erasure.

However, real workloads may be cached and coalesced by the controller. An application sending small random writes does not necessarily trigger an exact one-to-one NAND operation per write; the FTL can merge or reorganize data.

### SSD Fullness

As an SSD nears full capacity, free blocks and spare space shrink. GC has fewer victim block choices and may need to copy many valid pages to reclaim sufficient space. Consequently, WA and tail latency tend to rise as free space drops, depending on device design and workload.

### Over-Provisioning

**Over-provisioning (OP)** is physical NAND capacity reserved for the controller that does not appear in the logical capacity visible for user writes. This reserve supplies free blocks for GC, wear leveling, and bad block management.

One way to express OP percentage is:

\[
OP = \frac{C_{physical} - C_{user}}{C_{user}} \times 100\%
\]

Where \(C_{physical}\) is physical NAND capacity calculated per manufacturer convention and \(C_{user}\) is logical capacity exposed to the host. Manufacturers may state percentages differently; check conventions before comparing.

Larger OP generally gives the FTL more room to select blocks, coalesce writes, and balance wear. However, users trade off part of visible capacity. Some SSDs reserve OP at the device level; some drives can also leverage unpartitioned or unused space as extra spare capacity, depending on firmware.

### TRIM and Discard

When an operating system deletes a file, it typically only updates filesystem metadata to mark logical blocks as unused. The SSD does not automatically know those LBAs are no longer needed unless informed by the OS.

**TRIM** (referred to as *discard* or *deallocate* in some interfaces) allows the OS to tell the SSD that a range of LBAs no longer holds data that needs to be preserved. The FTL can mark corresponding mappings invalid and reclaim them in subsequent GC cycles.

TRIM does not mean the SSD immediately erases blocks holding that data. Because NAND erases by block and other valid pages may share the same block, physical reclamation still depends on GC. TRIM is also not a guarantee of secure data erasure; when secure deletion is needed, use device-supported sanitize/secure erase mechanisms and follow vendor guidance.

## 8. Wear Leveling

Each NAND block can withstand only a finite number of program/erase (*P/E*) cycles before reliability degrades. If one group of blocks is written and erased far more often than others, that group may reach its endurance limit prematurely while the rest of the NAND remains lightly used.

**Wear leveling** refers to techniques that distribute erase/program operations so wear across blocks stays more uniform. Two commonly described forms are:

- **Dynamic wear leveling:** selects blocks with lower erase counts for new or frequently changing data. It distributes wear among active writes.
- **Static wear leveling:** may also relocate rarely changing data (*cold data*) out of low-wear blocks into higher-wear blocks, freeing low-wear blocks for new writes. Relocating static data creates extra internal writes but improves overall balance.

For example, a block storing OS files that rarely change might retain a very low erase count. With dynamic wear leveling alone, new writes could concentrate on the remaining pool of free blocks. Static wear leveling occasionally moves cold data so lightly worn blocks participate in wear rotation as well.

Wear leveling and garbage collection are related but have different goals:

| Mechanism | Primary Goal | Typical Impact |
|---|---|---|
| Garbage collection | Create free blocks by copying valid pages and erasing blocks with invalid pages | Generates extra NAND writes due to data movement |
| Wear leveling | Distribute erase/program cycles to prevent some blocks from wearing out prematurely | Can move data, including rarely modified data |

Firmware must balance performance, WA, and lifespan. Moving data too aggressively raises WA; moving it too rarely risks premature wear on a subset of blocks.

## 9. ECC, Bad Blocks, and NAND Reliability

NAND cells can develop bit errors from wear, charge retention loss, noise, or read/write disturb effects. SSDs use **Error-Correcting Code (ECC)** to detect and correct bit errors in read data. Higher-density NAND technologies typically require stronger ECC and adaptive read algorithms.

Some blocks may be factory-marked bad or become unreliable during use. The controller maintains a bad block table and replaces bad blocks with spare blocks when needed. When errors exceed correction capability, the SSD may report read errors or enter a data-protection mode depending on design.

Reliability-related factors include:

- **P/E cycles:** number of program/erase cycles a block has endured.
- **Data retention:** ability to hold charge over time, which can degrade with cell wear or high temperatures.
- **Read disturb:** repeatedly reading a region can disturb neighboring cell states, requiring management and data refresh.
- **ECC margin:** remaining error level after decoding; firmware can use this metric to trigger data relocation or refresh.
- **Bad block replacement:** swapping unreliable blocks for spare blocks.

These mechanisms work alongside FTL, GC, and wear leveling. They demonstrate that an SSD does not merely write data to NAND; it continuously monitors and maintains the physical health of memory.

## 10. SLC Cache and Write Performance

Many SSDs use TLC or QLC NAND while dedicating a region operating in SLC mode to absorb write bursts. This region is commonly called an **SLC cache**. When the host writes data, the SSD can program quickly into the cache; later, firmware folds data into TLC/QLC regions when idle or when cache space needs reclamation.

An SLC cache can be static (dedicated) or dynamic (leveraging unused NAND capacity). When an SSD has plenty of free space, a dynamic cache can be large; when nearly full, available cache shrinks.

As a result, short write benchmarks may show very high speeds because the data fits in cache. During sustained writes exceeding cache capacity, speed can drop to direct-to-NAND rates or whatever rate firmware sustains while emptying cache. Therefore, distinguish:

- **Burst write performance:** write speed over short bursts, typically cache-assisted.
- **Sustained write performance:** write speed maintained after the cache fills or while GC runs continuously.

Evaluating an SSD for long-running workloads requires benchmarks long and large enough to observe post-cache behavior while monitoring drive temperature and state.

## 11. Impact of WA on SSD Lifespan

NAND endurance is often described using P/E cycles or device-level metrics like **TBW** (*Terabytes Written*) and **DWPD** (*Drive Writes Per Day*). TBW generally represents total host-written data allowed under warranty or vendor specs; DWPD expresses how many times user capacity can be written daily over the specified term.

If the host writes \(H\) bytes and WA equals \(w\), NAND programming volume is approximately:

\[
N = w \times H
\]

For the same host write volume, higher WA forces NAND to endure more program operations. However, no simple formula can accurately predict exact years of service from WA alone, because endurance also depends on NAND type, temperature, retention duration, per-block wear, ECC, firmware, spare capacity, and workload.

Manufacturer TBW/DWPD ratings are determined under specific test procedures and reflect workload assumptions. Users should reference device specs and warranty terms rather than applying raw NAND chip P/E cycle ratings directly to a complete SSD.

## 12. Why Can a Nearly Full SSD Slow Down?

When user capacity still has plenty of unwritten space, the FTL can write new data into free blocks without immediate collection. When an SSD nears full capacity:

1. The free block pool shrinks.
2. The FTL must find blocks with enough invalid pages to reclaim.
3. If chosen blocks still hold many valid pages, firmware must copy them elsewhere.
4. Copying creates additional NAND programming and increases WA.
5. If GC runs synchronously with host writes, request latency can spike.

Thus, leaving some free space helps an SSD maintain performance and reduce GC pressure. The right amount depends on device, firmware, and workload; there is no mandatory percentage valid for every SSD.

## 13. Observing SSDs and Evaluating Workloads

Users normally cannot inspect the FTL mapping table or individual NAND page states directly. However, device-level indicators can be observed via SMART/NVMe tools or vendor utilities, such as:

- Total host bytes written (*host writes*).
- Total NAND data written if the drive exposes this counter.
- Estimated percentage of life used or wear-level indicator.
- Media/data integrity error counts.
- Temperature, unsafe shutdown counts, and device health status.
- Available spare capacity or remaining spare percentage, depending on interface.

Field names, units, and accuracy depend on standards and manufacturers. Not all SSDs expose NAND write counters, so WA cannot always be calculated accurately from SMART.

If a drive exposes compatible host-write and NAND-write counters, WA over a measurement interval can be estimated from the difference between two readings:

\[
WA_{window} = \frac{\Delta NAND\ Writes}{\Delta Host\ Writes}
\]

Take differences over the same time window rather than dividing cumulative counters from mismatched points. Also avoid drawing conclusions from overly short intervals, as GC can run in bursts.

### Practices for Stable SSD Operation

- Use an operating system and driver that properly support TRIM/discard.
- Maintain free space appropriate to the workload and manufacturer guidelines.
- Avoid unnecessary test-data overwrites during extended benchmarks.
- Evaluate both burst and sustained write performance.
- Monitor temperatures to detect thermal throttling.
- Back up important data; wear leveling and ECC do not replace backups.
- Use proper flushing or power-loss protection if applications require durable write guarantees.

## 14. Workflow for Analyzing a Slow-Writing SSD

When an SSD shows reduced write speed or increased latency, analyze systematically:

1. **Identify the workload:** sequential or random writes, I/O size, queue depth, read/write ratio, and duration.
2. **Check capacity usage:** how much free space remains on the SSD and whether TRIM/discard is being issued.
3. **Distinguish cache from sustained NAND:** does the benchmark exceed the SLC cache; what is the post-cache speed?
4. **Inspect device state:** temperature, media errors, wear indicator, spare capacity, and host writes.
5. **Evaluate GC and WA:** if counters are available, compute WA over the same window; consider whether GC is copying many valid pages.
6. **Check the I/O path:** SATA/PCIe link, driver, queue depth, and host system bottlenecks.
7. **Compare repeatable measurements:** use identical data, free space, and thermal conditions to avoid false conclusions.

A slow-writing SSD is not necessarily failing. Causes can include an exhausted SLC cache, active GC, near-full capacity, high temperature, random workloads, or host bottlenecks. Combine multiple indicators before drawing conclusions.

## Takeaways

NAND flash reads and programs by page but erases by block. The FTL maps host LBAs to physical pages and typically performs out-of-place updates. Garbage collection copies remaining valid pages and erases blocks with invalid pages to create free writable space. Wear leveling distributes P/E cycles to prevent some blocks from wearing out prematurely. Over-provisioning and TRIM give the FTL better visibility and spare blocks for NAND management. Write amplification is the ratio of NAND writes to host writes; high WA accelerates wear and can degrade performance. Understanding these mechanisms explains why nearly full SSDs, random writes, or writes exceeding the SLC cache can slow down and incur more internal writes.
