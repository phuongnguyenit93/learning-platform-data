# Zero-Copy: Avoidable Copies and Conditions for Applicability

When an application reads a file, sends data over a network, or exchanges data with a device, data often traverses multiple memory regions. Each copy between buffers can consume CPU cycles, memory bandwidth, and time. Under heavy I/O loads, copy overhead can become a bottleneck even when the storage or network device still has headroom.

Zero-copy refers to a family of techniques for organizing data paths to avoid unnecessary payload copies between buffers. The operating system can transfer references to memory pages, map the same memory region into multiple address spaces, or let devices access buffers via DMA. Consequently, the CPU avoids byte-copying work and can devote cycles to other tasks.

Zero-copy does not mean data stops moving across buses, no memory reads/writes occur, or no synchronization is needed. Devices still must read or write data; the CPU still manages buffer ownership, DMA addresses, completion timing, and consistency. Effectiveness depends on device type, driver, OS, payload size, and how the application uses buffers.

After this lesson, learners will be able to:

- Explain how a payload copy differs from a DMA operation.
- Analyze the data path in the traditional read-file-then-send-socket pattern.
- Describe how sendfile, splice, mmap, MSG_ZEROCOPY, io_uring, AF_XDP, and RDMA reduce copies.
- Identify conditions on buffers, devices, drivers, data lifetimes, and synchronization required for zero-copy to work.
- Evaluate costs of memory pinning, DMA mapping, caches, NUMA, and fallback-to-copy scenarios.
- Choose an appropriate technique and measure effectiveness on real workloads.

## 1. Data Copying Along the I/O Path

A copy occurs when the contents of one memory region are read and written to another memory region. For example, memcpy() copies a byte sequence from a source buffer to a destination buffer. The CPU or a specialized engine performs those reads and writes; even if the CPU does not copy directly, data still traverses the memory subsystem.

Three operations must be distinguished:

- **Buffer-to-buffer copy:** payload is written from one memory region to another. Copies consume memory bandwidth and can warm or evict CPU caches.
- **DMA (Direct Memory Access):** a device or DMA controller reads/writes RAM without requiring the CPU to copy every byte. DMA still moves data across buses and memory subsystems.
- **Sharing or reference transfer:** multiple components access one memory region, or the kernel transfers ownership/references to memory pages. This can avoid copying payloads, though it requires careful lifetime and permission management.

### Traditional Path: Reading a File Then Sending Over TCP

Suppose an application reads a file from disk and sends its contents over a socket. With ordinary buffered I/O, a typical path may involve:

1. The storage controller reads data from the device and DMAs it into the kernel's page cache.
2. A read() call copies data from the page cache into the user process's buffer.
3. A write() or send() call copies data from the user buffer into the kernel's socket buffer.
4. The network driver prepares descriptors and the NIC uses DMA to read data from memory before transmitting frames.

In this model, the CPU typically executes two payload copies: kernel to user, and user back to kernel. The two DMA transfers at both ends move data between devices and RAM, rather than being two CPU memcpy operations. Actual paths can vary depending on filesystem, cache, driver, protocol, and hardware.

~~~mermaid
flowchart TD
    A[Disk] -->|DMA read| B[Kernel page cache]
    B -->|copy 1: read| C[Application buffer]
    C -->|copy 2: send or write| D[Kernel socket buffer]
    D -->|DMA read| E[Network card]
    E --> F[Network]
~~~

Each payload copy increases the bytes read/written across the memory subsystem. If an application sends a multi-gigabyte file, copying twice can consume substantial RAM bandwidth and CPU cycles. With many concurrent I/O streams, pressure on caches and memory controllers climbs as well.

Yet copying is not always bad. Copying gives the application an isolated buffer, letting it modify data, release source buffers early, or separate ownership across components. Zero-copy usually trades those conveniences for stricter memory management rules.

## 2. What Does Zero-Copy Actually Eliminate?

Zero-copy typically aims to eliminate payload copies between buffer regions that the kernel and application can safely share or reference. It does not necessarily eliminate:

- DMA between devices and RAM.
- Reading/writing data between RAM and caches.
- Building descriptors, metadata, packet headers, or management structures.
- Format conversion, encryption, compression, checksums, or data segmentation.
- Fallback copies when a path does not support page sharing.
- Overhead of page faults, page pinning/unpinning, IOMMU mapping, and cache synchronization.

Therefore, when calling an API "zero-copy," specify exactly which copy is avoided, along which path, and on which combination of kernel/driver/hardware. An API may offer a zero-copy path when conditions align yet fall back to copying in other cases.

### Comparing Approaches

| Approach | Payload copies potentially avoided | What is still required |
|---|---|---|
| read() then send() | Avoids neither of the two common copies above | CPU copies across page cache, user buffer, and socket buffer |
| sendfile() | Can avoid page cache to user and back to socket copies | Kernel manages page references, socket buffers, and NIC DMA |
| splice() through pipe | Can transfer page references between supported endpoints | Requires pipe and compatible endpoints; may fall back |
| mmap() | Avoids copying page cache into a private app buffer | Page faults, page mapping; ordinary send() may still copy |
| MSG_ZEROCOPY | Can avoid copying payload from user buffer to kernel socket buffer | Pinning/holding pages, DMA, completion alerts, buffer management |
| AF_XDP zero-copy or RDMA | Can let NIC DMA directly to/from registered app buffers | Hardware/driver support, memory registration, ownership management |

## 3. sendfile: Sending File Data to a Socket Inside the Kernel

sendfile() transfers data from one file descriptor to another without forcing the application to read the payload into a user buffer and send it again. A common case is sending a filesystem file over a TCP socket.

~~~c
#include <sys/sendfile.h>
#include <sys/types.h>
#include <unistd.h>

ssize_t send_file(int socket_fd, int file_fd, off_t *offset, size_t length) {
    size_t total = 0;

    while (total < length) {
        ssize_t n = sendfile(
            socket_fd,
            file_fd,
            offset,
            length - total
        );

        if (n > 0) {
            total += (size_t)n;
            continue;
        }

        if (n == 0) {
            break;  // End of file reached
        }

        // Production code must handle EINTR, EAGAIN, and other errors.
        return -1;
    }

    return (ssize_t)total;
}
~~~

The application simply asks the kernel to transfer a file range to a socket. On a supported zero-copy path, the kernel can reference page cache pages directly when building packet buffers; the NIC reads those pages via DMA. Thus, payloads avoid traversing an intermediate application buffer.

sendfile() is particularly well suited for HTTP servers, file servers, proxies, or static content relays. Because the application does not transform payload bytes, the kernel can move data more directly.

Limitations to note:

- sendfile() may return fewer bytes than requested; the application must loop until all bytes are sent or an error occurs.
- Nonblocking sockets can return EAGAIN; the application must wait until the socket is ready and continue.
- Not every file descriptor pair or filesystem supports the same optimized path.
- Encryption, compression, content transformation, or byte-level inspection can negate sendfile() benefits unless corresponding offload paths exist.
- The kernel or driver may fall back to copying when source pages cannot be referenced directly.

## 4. splice: Moving Data Through a Pipe

splice() is a Linux call that transfers data between file descriptors without copying through a user-space buffer. At least one end of a splice() operation must be a pipe. The kernel can pass page references via pipe buffers instead of copying payloads.

Example file-to-socket flow:

~~~c
int pipefd[2];
pipe(pipefd);

/* Abbreviated example: real code must loop for partial transfers,
   handle EINTR, EAGAIN, EOF, and close file descriptors properly. */
ssize_t n = splice(file_fd, NULL, pipefd[1], NULL, length, 0);
if (n > 0) {
    ssize_t sent = splice(
        pipefd[0], NULL, socket_fd, NULL, (size_t)n, 0
    );
}
~~~

Here the pipe acts as an internal kernel intermediary. Data enters the pipe as pipe buffers; if the endpoint supports it, the kernel can pass page references to the socket without copying the whole payload into a user buffer.

splice() is useful for proxies or pipelines forwarding data between file descriptors. However, zero-copy capability depends on endpoint types and driver implementation. If an endpoint does not support page reference exchange, the kernel may have to copy data. Pipes also consume management resources and complicate control flow.

sendfile() is usually simpler when just sending a file over a socket. splice() is more flexible when connecting multiple endpoints through pipes or building in-kernel pipelines.

## 5. mmap: Mapping a File into Process Address Space

mmap() maps a file region into a process's virtual address space. Instead of calling read() to copy data from the page cache into a private buffer, the process accesses mapped pages directly.

~~~c
#include <sys/mman.h>
#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>

int fd = open("data.bin", O_RDONLY);
struct stat st;
fstat(fd, &st);

void *mapped = mmap(
    NULL,
    (size_t)st.st_size,
    PROT_READ,
    MAP_PRIVATE,
    fd,
    0
);

if (mapped != MAP_FAILED) {
    const unsigned char *data = mapped;
    /* Read or parse data via data pointer. */
    munmap(mapped, (size_t)st.st_size);
}
close(fd);
~~~

This is an illustrative skeleton omitting error checks on open() and fstat(). Production programs must check those calls, handle empty files since zero-length mmap() is invalid, check MAP_FAILED, and call munmap() only on successfully created mappings.

Mapping a file avoids copying from the page cache into a user buffer. When the process touches a page not yet present in page tables, the CPU may trigger a page fault; the kernel sets up the mapping and loads the page if needed. Afterward, the CPU reads data via mapped virtual addresses.

mmap() does not automatically make an entire transmission path zero-copy. If an application reads from an mmap region and calls an ordinary send(), the kernel may still copy the payload into socket buffers. To cut copies on send, pair with appropriate APIs or paths, such as sendfile() when the source is a file or zero-copy socket send mechanisms.

mmap() fits when an application needs random access, reads multiple file regions, or shares data via mappings. Keep in mind:

- Accessing huge or scattered files can trigger many page faults.
- File size can change while mapped; accessing a truncated region can raise SIGBUS on Linux.
- MAP_PRIVATE and MAP_SHARED have different write semantics.
- Avoiding copies via mapping does not remove the need to manage permissions, synchronization, and file descriptor lifetimes.

## 6. Zero-Copy on Socket Send: MSG_ZEROCOPY and io_uring

### MSG_ZEROCOPY on Linux

With ordinary send(), the kernel usually copies data from the application buffer into socket-managed memory so the application can reuse its buffer immediately after the call returns. The MSG_ZEROCOPY flag lets certain Linux sockets send data by holding and referencing user buffer pages instead of copying the payload immediately.

The application typically enables the SO_ZEROCOPY socket option and then sends with MSG_ZEROCOPY. The kernel pins or retains the relevant pages while the NIC still needs to read them. Once the buffer can be safely reused, the kernel delivers a completion notification via the socket's error queue.

A simple lifecycle:

1. Application allocates and fills buffer.
2. Application sends buffer with MSG_ZEROCOPY.
3. Kernel holds references to the buffer; application must not modify or free it.
4. NIC reads data via DMA and transmits packets.
5. Kernel signals completion via the error queue.
6. Application reads the notification and only then reuses or frees the buffer.

Crucially, send() returning the accepted byte count does not mean the buffer is immediately modifiable. The application must process completion alerts per API contract. Overwriting the buffer too early can corrupt transmitted data.

MSG_ZEROCOPY incurs page-pinning, completion-tracking, and notification costs. For small packets, this overhead can exceed copying cost, and the kernel may fall back to copying. The technique generally pays off for large payloads and high send rates justifying management overhead.

### io_uring and Zero-Copy Sends

io_uring provides an asynchronous I/O interface built on submission and completion queues. Certain send operations, such as IORING_OP_SEND_ZC on supported kernel versions, enable a zero-copy send path with a separate notification once the kernel/NIC finishes referencing the buffer.

Distinguish buffer registration from zero-copy. Registering buffers lets the kernel pre-map memory regions, reducing repeated pin/unpin or setup overhead. Registration alone does not guarantee an I/O operation avoids payload copies. Applications must choose the proper opcode and follow its completion semantics.

io_uring is valuable when services manage high concurrency and want lower syscall overhead or centralized completion handling. Zero-copy is an option on specific data paths, not an automatic trait of every io_uring operation.

## 7. Zero-Copy on the Receive Side: AF_XDP, DPDK, and RDMA

On traditional network receive paths, the NIC DMAs packets into driver-managed buffers, the kernel processes packets, and finally payloads are copied from socket receive buffers into user buffers when the application calls recv(). At high packet rates, that final copy becomes significant.

Several architectures allow the NIC to DMA directly into registered or shared application memory:

### AF_XDP

AF_XDP is a Linux socket family for high-speed packet processing. The application manages a UMEM memory area and rings to exchange buffers with the kernel/driver. In zero-copy mode, the NIC can DMA packets directly into UMEM if supported by driver and hardware. Without support, the system can run in copy mode.

AF_XDP suits low-level packet applications such as load balancers, firewalls, or network telemetry. In return, the application must carefully manage rings, buffer ownership, queues, and backpressure.

### DPDK

DPDK enables packet processing in user space via poll-mode drivers. Buffers are usually allocated from memory pools—often using hugepages—and registered/mapped for DMA. The NIC can DMA packets straight into application buffers. This bypasses part of the kernel networking stack, requiring the application to take over queue management, packet handling, timers, and OS integration.

DPDK may require dedicated CPU cores, memory, and direct device access. It fits certain high-performance networking systems, though operational and integration costs are higher than standard sockets.

### RDMA

RDMA (Remote Direct Memory Access) allows NICs to access registered memory on local or remote machines under corresponding protocols and protection mechanisms. With RDMA, applications register memory regions, create queue pairs, and post work requests. The NIC transfers data without the CPU copying payloads across intermediate buffers.

RDMA does not mean memory is unprotected or data skips the network. Memory must be registered and protected; the NIC still performs DMA; applications still synchronize completions and ownership. RDMA fits compute clusters, distributed storage, and workloads needing ultra-low latency or high throughput.

## 8. DMA, IOMMU, and Buffer Management

Zero-copy often relies on DMA so devices read or write RAM directly. However, drivers cannot hand raw process virtual addresses to hardware. Devices require valid DMA addresses, which may differ from CPU physical addresses.

In Linux, drivers use the DMA API to map buffers for devices. The DMA API coordinates with architecture rules, IOMMU, and cache coherence requirements to produce proper DMA addresses and synchronize data when needed. A driver must never assume CPU addresses, physical addresses, and DMA addresses are identical.

An IOMMU can restrict devices to access only explicitly mapped memory regions. This is a critical protection layer, especially when hardware performs DMA and applications register buffers directly. Invalid mappings or memory freed while DMA continues can corrupt data or trigger device faults.

### Buffer Ownership and Completion Timing

On DMA paths, buffer ownership must be clearly tracked:

- Before submission, the application or kernel owns the buffer and prepares data.
- Once handed to the device, the device may read or write the buffer per the configured DMA direction.
- While DMA is in flight, the CPU must not arbitrarily modify or free the buffer.
- Upon completion, the driver or application performs required synchronization steps before reusing the buffer.

On non-coherent DMA systems, cache synchronization may require explicit operations before or after DMA. On coherent systems, hardware maintains cache consistency, yet drivers must still follow the DMA API and memory ordering. Never assume all platforms share identical cache behavior.

### Scatter-Gather and Hardware Limits

Application data may span multiple non-contiguous pages. Devices supporting scatter-gather can accept a list of memory segments instead of demanding one physically contiguous buffer. If the device or driver caps segment counts, segment sizes, boundaries, or alignment, the kernel may have to pack data into a bounce buffer or copy.

Common requirements:

- Addresses and lengths satisfy device or API alignment.
- Segment count and per-segment size fit DMA limits.
- Pages stay pinned throughout device access.
- IOMMU can map regions with proper read/write permissions per direction.
- Caches are synchronized as required by the platform.
- Device, driver, and protocol stack all support the copy-free path.

## 9. Conditions Determining Whether Zero-Copy Pays Off

Zero-copy pays off when savings from avoided copies outweigh memory-management and synchronization costs. These factors usually decide the outcome.

### Buffer Sizes and Volume

Copying small buffers can be very fast because data sits in CPU cache and memcpy uses vectorized instructions. Costs of page pinning, buffer registration, descriptor setup, or waiting for completions can exceed copy savings. Zero-copy generally benefits larger payloads, high transfer counts, or workloads bottlenecked by copy CPU overhead.

No single size threshold works for all systems. Measure on your actual CPU, NIC, kernel, driver, and workload.

### Data Lifetime and Immutability

While the kernel or device holds references to a buffer, the application must keep it alive and refrain from altering its contents. APIs may require waiting for completion notifications before buffer reuse. If the application cannot hold buffers that long, copying into kernel-managed buffers can be simpler and safer.

### Pinned Memory and RAM Pressure

For a device to DMA directly to/from buffers, the kernel may need to pin or lock pages against migration or reclaim temporarily. Pinning too much memory or holding pins too long reduces memory reclaimability, raises RAM pressure, and can destabilize other processes. Services must bound in-flight bytes, registered buffer counts, and retention durations.

### Device, Driver, and Protocol Support

Zero-copy depends on the whole path. A filesystem might support sendfile well while another endpoint does not. A NIC might support scatter-gather with segment limits. Drivers might copy for checksums, fragmentation, or format conversion. When support is missing, the kernel falls back to copying for correctness.

### Data Transformation and Security

If the application must compress, encrypt, reformat, or rewrite headers inside the payload, data may need to be read and rewritten anyway. Offloads such as checksums, segmentation, or kernel TLS can keep paths efficient, depending on platform and setup.

Shared or DMA-registered buffers also require protection. Applications must validate ranges and permissions so devices or other components cannot read/write sensitive memory. IOMMU, mapping rights, and unregister/unmap procedures form part of the security boundary.

### NUMA and Memory Placement

On multi-socket machines, a buffer may sit on a different NUMA node from the handling CPU or NIC. Zero-copy avoids memcpy yet can force the device or CPU to access remote memory, adding latency and consuming inter-socket links. Sometimes copying once into memory local to the target NIC or CPU outperforms leaving a buffer on a remote node.

## 10. When to Use Which Technique?

| Need | Technique to consider | Rationale and conditions |
|---|---|---|
| Send static files over TCP | sendfile() | Simple path; kernel can reference file pages directly |
| Forward data across files, pipes, sockets | splice() | Connects endpoints via pipe, avoiding app buffers if supported |
| Random reads or parsing large files | mmap() | Accesses file pages via virtual addresses, skipping private read copies |
| Send large app-generated payloads | MSG_ZEROCOPY or IORING_OP_SEND_ZC | Cuts socket buffer copies; must hold buffer until completion |
| High-rate packet receive | AF_XDP zero-copy or DPDK | NIC can DMA into app buffers; needs driver/hardware and queue management |
| Cross-machine or compute-node transfers | RDMA | NIC accesses registered memory; fits supported workloads and fabrics |
| File I/O bypassing page cache | O_DIRECT | Reduces cache pollution; does not guarantee zero-copy and requires alignment |

O_DIRECT is an important example of an often-confused concept. It requests direct I/O between filesystem and application memory under specific constraints, typically skipping the page cache. However, the filesystem or driver may still use bounce buffers, and DMA still requires mapping and synchronization. Hence, direct I/O does not equal zero-copy.

## 11. Measuring and Verifying Benefits

Never evaluate zero-copy purely by API call count or option names. Measure the full path and compare against a baseline under the same workload.

A sound evaluation procedure:

1. Select a representative workload: file/packet sizes, connections, threads, send/receive rates, and duration.
2. Measure a baseline using standard read()/write() or send()/recv().
3. Change one factor at a time, e.g., switching to sendfile() or MSG_ZEROCOPY.
4. Measure throughput, median and tail latency, CPU time, copy bytes if supported by tools, memory pressure, and in-flight buffers.
5. Test multiple payload sizes to locate where copy savings overtake management overhead.
6. Repeat under concurrent load, warm/cold cache states, and varying NUMA placements.
7. Check fallbacks and completion notifications, not just ideal cases.

Useful Linux tools:

~~~sh
perf stat -e cycles,instructions,cache-misses ./benchmark
strace -c ./benchmark
cat /proc/interrupts
ethtool -S eth0
~~~

perf stat gives high-level CPU and cache metrics. strace -c shows syscall counts and timings, though it does not measure memcpy bytes across all paths. ethtool -S can show driver/NIC counters depending on hardware. To confirm exact copy paths, combine kernel tracing, profiling, driver docs, and application metrics.

Also verify correctness: do received bytes match sent bytes, are buffers reused prematurely, are completions missed, and does pinned memory or DMA error rate spike under heavy load? Higher throughput at the expense of tail latency or memory stability may be unsuitable for production services.

## 12. Common Pitfalls

| Symptom | Likely cause | Remedy |
|---|---|---|
| Using sendfile() yet CPU still copies heavily | Endpoint or driver lacks page-reference path; fallback triggered | Inspect descriptor types, kernel, driver, and tracing |
| MSG_ZEROCOPY adds complexity without speedup | Small payloads or high pin/completion overhead | Benchmark by size; keep copying for small payloads |
| Sent data is corrupted or altered | Application modified buffer before completion | Keep buffer immutable until reuse notification arrives |
| Memory usage climbs under heavy network load | Too many pinned buffers or unhandled completions | Bound in-flight bytes and drain completions completely |
| Inconsistent DMA data | Missing cache sync or wrong DMA API usage | Use DMA API with right direction and sync per architecture |
| Zero-copy slower than single copy | Buffer sits on remote NUMA node from device/CPU | Place buffers near device, measure affinity and NUMA placement |
| O_DIRECT fails with alignment errors | Address, length, or offset violates requirements | Check filesystem and device alignment constraints |
| Driver uses bounce buffers | Device cannot DMA directly to provided memory | Check DMA limits, scatter-gather, and IOMMU mappings |

## 13. Key Points to Remember

- Zero-copy reduces payload copies between buffers; it does not remove DMA, bus transfers, metadata, or synchronization.
- DMA lets devices read/write RAM without CPU byte copying, yet drivers still manage DMA addresses and ownership.
- read() then send() usually copies from page cache to user buffer and from user buffer to socket buffer.
- sendfile() and splice() can keep data inside the kernel and pass page references across supported endpoints.
- mmap() avoids copying from the page cache into a separate buffer, though ordinary send() afterward may still copy into sockets.
- MSG_ZEROCOPY and io_uring zero-copy sends require keeping buffers untouched until the proper completion arrives.
- AF_XDP, DPDK, and RDMA allow NICs to DMA directly to/from registered application buffers when hardware and drivers support them.
- Memory pinning, IOMMU, cache coherence, scatter-gather, alignment, NUMA, and buffer lifetimes govern correctness and efficiency.
- O_DIRECT does not equal zero-copy; direct I/O paths can still require bounce buffers.
- Adopt zero-copy only after measuring real workloads across throughput, latency, CPU, memory, and operational complexity.

## 14. Check Your Understanding

1. In the read() then send() file path, between which memory regions do the two common payload copies happen?
2. Why is DMA from disk into the page cache not counted as a CPU memcpy?
3. Which copies can sendfile() avoid when sending a file over TCP? When might the kernel still fall back to copying?
4. At which step does mmap() avoid copying, and why can calling ordinary send() afterward still incur another copy?
5. An application sends a buffer using MSG_ZEROCOPY. Why must it not modify or free the buffer right when send() returns?
6. Does registering buffers in io_uring automatically guarantee zero-copy for every operation? Explain.
7. A NIC supports DMA but lacks sufficient scatter-gather support. What might happen on a zero-copy path?
8. Why can pinning too many memory pages degrade overall system stability?
9. Under what conditions might a low-latency packet-processing application consider AF_XDP or DPDK?
10. Why does O_DIRECT not mean zero-copy?

Apply these questions to trace data from device to RAM, through kernel and application, and out to a target device. By identifying every copy, DMA transfer, and buffer ownership handoff, you can accurately evaluate which zero-copy technique suits a specific I/O path.
