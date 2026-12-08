# Journey of a Request: From Application Through the OS to Devices

In **Computer Science System Foundations**, a computer is viewed as a coordinated system of applications, CPUs, memory, the operating system, storage devices, and networks. When an application requests to read a file, write data, or send information over the network, that operation traverses multiple software and hardware layers. Each layer provides an interface, checks required conditions, manages resources, and hands the work off to the next layer.

This journey explains the roles of system calls, the kernel, the scheduler, caches, file systems, drivers, DMA, and interrupts. It also clarifies why a `write()` call can return before data is durably persisted on a device, or why `send()` succeeding does not mean the remote machine has processed the message. Tracing a request end-to-end connects system concepts into a unified operational model.

## Learning Objectives

After this lesson, learners will be able to:

- Describe the layers a request passes through from application to hardware.
- Distinguish user-space function calls from system calls entering the kernel.
- Explain the roles of CPU modes, permission checks, and kernel subsystems.
- Trace file read/write paths across file descriptors, VFS, page cache, file systems, and the block layer.
- Explain how drivers, DMA, interrupts, and completion mechanisms coordinate with devices.
- Trace network send/receive paths across sockets, TCP/IP, and the network card.
- Distinguish when an API returns, when a device completes I/O, and when data is acknowledged remotely.
- Explain when a thread blocks, wakes up, or resumes execution via the scheduler.
- Use system tools to identify which layer is causing latency or errors.

## 1. A Request Traverses Multiple Layers

Applications rarely control an SSD, network card, or device controller directly. Instead, an application invokes APIs provided by libraries and the operating system. The kernel validates the request, identifies the resource, coordinates with the appropriate subsystem, and communicates with a driver. The driver translates the request into commands the device understands.

General model:

```mermaid
flowchart TD
    APP[Application] --> LIB[Library / runtime API]
    LIB --> SC[System call]
    SC --> KERNEL[Kernel: permission check and dispatch]
    KERNEL --> SUB[Subsystem: filesystem or network stack]
    SUB --> QUEUE[I/O queues and driver]
    QUEUE --> DEV[Device: SSD / HDD / NIC]
    DEV --> DONE[Completion: interrupt or polling]
    DONE --> KERNEL
    KERNEL --> APP
```

This is a conceptual diagram. Not every request passes through every step or touches physical hardware. A read may be served from the page cache; a library function may process data entirely in user space; an asynchronous operation may return before work finishes.

The journey can be divided into four phases:

1. **Application creates request:** specifies data to read/write or message to send.
2. **Kernel receives and validates:** enters via system call, checks arguments, permissions, and resource state.
3. **Subsystem and driver execute:** handle file systems, network protocols, I/O queues, and device commands.
4. **Completion and return:** kernel receives results, updates state, wakes the thread if needed, and returns information to the application.

## 2. From Function Calls to System Calls

In a program, an operation typically begins with a function call. For instance, a C application may call `fwrite()`, `write()`, or `send()`. These APIs serve different roles:

- `fwrite()` is a standard C library function; it may format or buffer data in library memory before entering the kernel.
- `write()` is a POSIX API asking the kernel to write bytes to a file descriptor.
- `send()` is a socket API placing bytes onto a socket's send path.

An ordinary function call transfers control in user space according to a calling convention. When kernel services are needed, a standard library wrapper prepares the system call number and arguments per the ABI and executes the CPU architecture's privilege-transition instruction.

### User Mode and Kernel Mode

Normal applications execute in **user mode** with restricted privileges. The kernel runs in **kernel mode** (or equivalent privilege level), able to manage page tables, devices, processes, and system resources. The privilege boundary prevents applications from arbitrarily reading kernel memory or writing directly to device control registers.

When a system call occurs, the CPU transfers control to a configured kernel entry point. The kernel inspects the operation number, arguments, file descriptor or socket, permissions, and application-supplied memory ranges. It then performs the service or queues the request for further processing.

A mode switch is not the same as a context switch. The CPU can enter the kernel, handle a short system call, and return directly to the same running thread. If the operation must wait on a device, the thread may block; the scheduler can then switch the CPU to another thread.

### Argument Validation and Trust Boundaries

The kernel cannot assume application-supplied data is valid. Depending on the system call, the kernel may need to:

- Verify the file descriptor or socket is valid.
- Check read/write permissions and object state.
- Validate lengths, flags, and parameter values.
- Verify user-space addresses can be safely read or written.
- Copy data safely between user space and kernel space.

If arguments are invalid or the operation is unauthorized, the kernel returns an error rather than accessing arbitrary resources. This is essential for memory protection and process isolation.

## 3. Journey A: An Application Reads a File

Suppose an application needs to read 4 KiB from an open file. It calls:

```c
char buffer[4096];
ssize_t n = read(fd, buffer, sizeof buffer);
```

`fd` is a file descriptor, a small identifier a process uses to reference an open I/O object. When `read()` is invoked, the kernel resolves the underlying object and performs the read.

### File Descriptors and VFS

Each process has a file descriptor table. An entry points to a kernel structure representing the open object. For regular files, the kernel uses the **Virtual File System (VFS)** layer to present a unified interface across multiple file system types.

VFS dispatches to a concrete file system such as ext4, XFS, or another implementation. The file system maps file offsets to data locations, checks metadata, and coordinates with caches or the block layer as needed.

A file descriptor is only a process-level handle; it is neither a physical address on the SSD nor the file's contents.

### Page Cache: Potentially Avoiding Device Access

For standard buffered I/O, the kernel commonly uses the **page cache** to hold file data pages in RAM. When the application reads:

1. The kernel checks the page cache for the requested file range.
2. If valid data is already cached, the kernel copies it into the application's buffer and returns.
3. If the data is not cached, the file system requests a read from the storage device.
4. Once data arrives, the kernel places it in the page cache and delivers it to the application.

Thus, `read()` does not always issue an SSD read command. A cache hit can be served entirely from RAM. That is why two reads of the same file can take vastly different times: the first may require physical I/O, while the next reads from cache.

### From File System to Block Layer

On a cache miss, the file system maps file offsets to storage blocks. A file may span multiple extents or physical regions; file system metadata tracks where those blocks live.

The file system builds block I/O requests and submits them to the **block layer**. This layer standardizes read/write requests for block devices, manages queues, may merge or reorder requests, and passes them to device drivers.

The block layer shields file systems from knowing register layouts, queue mechanics, or protocol details of every SSD/HDD model. Drivers handle specific communication with device controllers.

### Drivers, DMA, and Read Completion

The driver translates block requests into device-specific commands. For an NVMe SSD, the driver may place commands into a submission queue in device-accessible memory and notify the controller that new commands await.

Devices can use **Direct Memory Access (DMA)** to transfer data between device and RAM without the CPU copying every byte. The kernel and driver prepare buffers, set up DMA mappings, and manage memory ownership per platform rules.

When the operation finishes, the device updates status in a completion queue or signals completion. The kernel learns via interrupts, polling, or a hybrid approach. The driver checks results and informs the block layer/file system that the request completed.

For a buffered read, data is now in the page cache. The kernel wakes any waiting thread if the call was blocking, then copies data from cache into the user-space buffer. `read()` returns the actual number of bytes read or an error code.

```mermaid
sequenceDiagram
    participant A as Application
    participant K as Kernel / VFS
    participant FS as Filesystem / Page cache
    participant BL as Block layer / Driver
    participant D as SSD
    A->>K: read(fd, buffer, 4096)
    K->>FS: look up file and page cache
    alt Cache hit
        FS-->>K: data already in RAM
    else Cache miss
        FS->>BL: request block read
        BL->>D: submit read command
        D-->>BL: DMA data + completion
        BL-->>FS: complete block I/O
        FS-->>K: data in page cache
    end
    K-->>A: copy data and return byte count
```

The diagram shows the typical buffered-read path. Direct I/O, memory mapping, networked file systems, and specialized mechanisms follow different paths.

## 4. Journey B: An Application Writes a File

Suppose an application wants to write a log line:

```c
const char message[] = "job completed\n";
ssize_t n = write(fd, message, sizeof message - 1);
```

The kernel validates the file descriptor, write permissions, file state, and source buffer. With buffered I/O, data is typically copied from user space into the page cache. The file system marks affected pages as dirty and records that the data needs writeback to the device.

### Why Can `write()` Return Before the SSD Finishes Writing?

`write()` succeeding usually means the kernel accepted some number of bytes under API semantics. With buffered I/O, data may still reside in the page cache and be written out later by writeback threads or under memory pressure.

This prevents applications from stalling on the storage device for every small write. The kernel can coalesce writes, schedule I/O, and write in more efficient blocks. The trade-off is that the time the API returns is not necessarily when data is durable on the device.

### Writeback and Data Durability

When the kernel decides to flush dirty pages to the device, the file system generates block I/O requests similar to the read path: the block layer queues them, the driver submits commands, and the device executes and signals completion.

If an application needs assurance that data has been pushed past cache layers according to file system and device contracts, it may need `fsync()` or `fdatasync()`. These calls request data (and when required, metadata) synchronization before returning success. Actual durability also depends on the file system, device, write caches, flush/FUA commands, and hardware power-loss protection.

Therefore, distinguish three milestones:

1. **Application finishes at API:** `write()` returns the accepted byte count.
2. **Device completes I/O:** the driver receives completion for the submitted command.
3. **Data reaches required durability:** relevant queues/caches are synchronized under the storage contract, such as after a successful `fsync()` on a device honoring flush commands.

These three milestones can occur at different times.

### Partial Writes and Errors

`write()` may write fewer bytes than requested. Applications should check the return value and continue writing remaining bytes if their protocol requires it. System calls can also fail due to out-of-space, quota exhaustion, device errors, invalid descriptors, or signal interruption.

Do not ignore return values simply because a low-level call does not throw exceptions in your language. Low-level APIs typically report errors via return values and `errno`.

## 5. Journey C: An Application Sends Data Over a Network

Not every request goes to an SSD. When an application sends data to another machine, the path traverses sockets and the network stack.

Example:

```c
const char payload[] = "hello";
ssize_t n = send(sock, payload, sizeof payload - 1, 0);
```

The kernel resolves the socket from its file descriptor, checks state, and feeds data into the socket's send path. With TCP, data enters the send buffer and is managed using sequence numbers, ACKs, receive windows, and congestion control.

### From Socket to TCP/IP

The network stack processes data in layers:

1. **Socket layer:** provides the process-facing interface and manages send/receive buffers.
2. **TCP:** segments the byte stream, assigns sequence numbers, manages retransmissions, and handles congestion control.
3. **IP:** determines destination addressing, routing, and IP datagram framing.
4. **Link layer:** encapsulates data for the link technology, such as Ethernet or Wi-Fi.
5. **Queuing and driver:** queues packets, applies queuing disciplines (qdisc) if configured, and hands off to the network card driver.

Exact steps depend on protocols, hardware offloads, network namespaces, firewalls, and system settings.

### NIC, DMA, and Packet Transmission

The Network Interface Card (NIC) driver manages transmit/receive queues and buffer descriptors. The kernel/driver prepares packets in memory and notifies the NIC of pending transmissions. The NIC can use DMA to read packets from RAM, perform offloads like checksums or segmentation if supported, and transmit frames onto the wire.

When the NIC finishes part of the work, it updates descriptors and can raise an interrupt. Some systems use polling or mechanisms like NAPI to process packet batches efficiently without raising an interrupt per packet. The driver reclaims buffers and updates send state.

### What Does `send()` Returning Mean?

`send()` succeeding typically means some bytes were accepted into the socket's send path. It does not prove the packet left the NIC, reached the destination host, was acknowledged by the remote TCP stack, or was processed by the remote application.

In TCP, an ACK from the peer indicates the remote TCP stack received a sequence range of bytes. That ACK still does not prove the remote application read or processed the data. If business-level confirmation is needed, the application protocol must provide its own response or acknowledgment.

## 6. Network Receive Path

When a frame arrives at the NIC, the path generally runs in reverse:

1. The NIC receives the frame and DMAs data into pre-allocated RAM buffers via descriptors.
2. The NIC signals the event via interrupt or polling detects completion.
3. The driver processes descriptors and injects packets into the network stack.
4. The kernel processes Ethernet, IP, firewall rules, and TCP/UDP.
5. For TCP, sequence numbers are checked, out-of-order segments are buffered/reordered if needed, and bytes enter the socket's receive buffer.
6. If a process is waiting for data, the kernel wakes that thread.
7. The application calls `recv()` or `read()` to copy bytes from the receive buffer into user space.

If packets arrive out of order, TCP holds data in buffers until missing pieces arrive. If packets are lost, TCP triggers retransmissions per loss-detection mechanisms. The application sees an ordered byte stream without handling individual Ethernet frames directly.

## 7. Scheduler: What Happens When a Request Must Wait?

An I/O operation may complete immediately or wait on a device. With blocking I/O, if data is not ready, the kernel typically puts the calling thread to sleep on a wait queue or synchronization structure.

The scheduler picks another runnable thread to run on the CPU, so the CPU need not sit idle waiting for devices if other work exists. When the driver or subsystem receives completion, the kernel updates state and wakes the waiting thread. The thread re-enters the runnable queue and resumes when scheduled.

```mermaid
stateDiagram-v2
    [*] --> Running: Thread executing
    Running --> Kernel: Invoke I/O system call
    Kernel --> Ready: I/O completes immediately
    Kernel --> Sleeping: I/O not ready yet
    Sleeping --> Ready: Driver/subsystem reports completion
    Ready --> Running: Scheduler assigns CPU
    Running --> [*]: Thread terminates
```

Entering the kernel via a system call does not necessarily put a thread to sleep. For instance, reading from the page cache can finish immediately. Conversely, an operation with cached data that still must wait on a lock or resource can also be delayed.

### Blocking, Non-Blocking, and Asynchronous I/O

- **Blocking I/O:** the calling thread waits until results arrive or the operation can proceed.
- **Non-blocking I/O:** the API returns immediately if data is unavailable or cannot finish; the application checks status and waits on appropriate readiness events.
- **Asynchronous I/O:** the application submits a request and receives completion notification later, typically via a completion queue or callback.

Non-blocking does not mean the kernel avoids queues; it changes how the application thread waits. Asynchronous I/O lets one thread manage many in-flight operations, though the application must carefully manage buffers, request state, and data lifetimes.

## 8. How Do DMA, Interrupts, and Polling Work Together?

The CPU can control devices by reading/writing registers or submitting commands via queues. Copying data byte-by-byte with the CPU, however, wastes cycles. **DMA** lets devices transfer data directly between device and memory regions prepared by the kernel/driver.

A typical I/O cycle includes:

1. Kernel or driver builds a request and allocates/prepares buffers.
2. Driver maps buffers for DMA and creates descriptors/commands.
3. Driver notifies the device of new work.
4. Device performs the operation and transfers data via DMA where appropriate.
5. Device writes completion status.
6. CPU observes completion via interrupt or polling.
7. Driver verifies results, frees/reuses resources, and notifies the subsystem.

### Interrupts

An **interrupt** lets a device notify the CPU of an event needing attention, such as I/O completion or incoming network data. The CPU pauses its current execution stream per architectural mechanics, runs the interrupt handler, and later resumes appropriate work.

Interrupts avoid constant CPU polling in all cases. However, too many interrupts increase handler and context-switch overhead. Modern systems therefore often combine interrupts with batching and polling.

### Polling and NAPI

Polling is when the CPU or kernel periodically checks whether a device has finished work. Polling can reduce interrupt overhead under heavy load, yet wastes CPU if checked too often when idle.

Linux networking uses NAPI to switch dynamically between interrupts and polling: an interrupt signals arriving work, after which the kernel polls a batch of packets efficiently. This illustrates how kernels adapt completion handling to load.

## 9. Points Where a Request Can Slow Down

End-to-end latency is the sum of many components, not just CPU time spent in application functions. A request can be slow due to:

- Waiting for the scheduler to assign a CPU.
- Mode switches between user mode and kernel mode.
- Waiting on locks or shared resources.
- Cache misses or page faults.
- File system metadata lookups or journaling.
- Long I/O queues with many pending requests.
- High SSD/HDD device latency or internal garbage collection.
- Network stack retransmissions due to packet loss or congestion.
- Queuing at NICs, switches, routers, or links.
- Overloaded remote servers or slow remote application processing.

A fast system call does not guarantee fast end-to-end requests. Conversely, an API taking a long time may spend most of it waiting on I/O rather than consuming CPU.

### Throughput and Latency

**Latency** measures how long a single request takes within chosen boundaries. **Throughput** measures how many requests or bytes complete per unit time. As load rises, queues can lengthen; throughput may climb toward saturation while latency rises sharply.

Looking solely at CPU utilization can miss device or network bottlenecks. Looking solely at application latency makes it hard to tell which layer is waiting. Combine timings, queues, I/O counters, and per-hop traces.

## 10. Protection and Isolation Along the Journey

Operating systems apply multiple controls so a request cannot exceed process privileges:

- **Virtual memory:** restricts memory ranges a process can access; the kernel validates user buffers when copying data.
- **File permissions and credentials:** determine whether a process may read or write a file.
- **File descriptor and socket ownership:** bind operations to objects granted to the process.
- **Namespaces:** isolate views of PIDs, mounts, networking, users, and other resources.
- **cgroups:** account for and cap CPU, memory, and I/O usage per process group.
- **Capabilities and seccomp:** restrict special privileges and system calls a process may invoke.

These mechanisms complement one another. Namespaces do not replace cgroups; cgroups do not provide full memory protection; system calls form a service boundary, yet the kernel must still validate every operation.

## 11. Errors and Backpressure at Every Layer

Requests can fail at many points:

| Layer | Examples of Errors or Limits | What the Application May Observe |
|---|---|---|
| API / system call | Bad file descriptor, invalid arguments, missing permissions | `EBADF`, `EINVAL`, `EACCES`, or equivalent error |
| Filesystem | File not found, disk full, quota exceeded | `ENOENT`, `ENOSPC`, `EDQUOT`, or other errors |
| Memory | Unable to allocate pages or buffers | Allocation failure, OOM, or rejected operation |
| Block device | Device error, timeout, or disconnect | Returned I/O error or logged failure |
| Socket / network | Buffer full, closed connection, timeout, or reset | `EAGAIN`, `EPIPE`, `ECONNRESET`, and related errors |
| Device / driver | Hardware or firmware fault | Error completion, device reset, or lost functionality |

**Backpressure** arises when a lower layer cannot accept work as fast as an upper layer produces it. For example, a full socket send buffer can block `send()` or make non-blocking calls return `EAGAIN`; deep block I/O queues stall storage requests; overloaded devices drop throughput.

Applications must handle backpressure rather than generating unbounded work. Common strategies include bounding queues, throttling send rates, retrying with backoff, setting timeouts, and canceling unneeded requests.

## 12. Measuring and Observing a Request's Journey

To locate bottlenecks, inspect multiple layers with appropriate tools.

| Question | Suggested Tool or Signal |
|---|---|
| Which system calls does the app make and how long do they take? | `strace -T`, application logs, tracing |
| Is CPU busy or are threads switching heavily? | `top`, `pidstat`, `perf`, context-switch counters |
| Are memory and page faults abnormal? | `vmstat`, `/proc`, `perf stat` |
| Does the storage device have deep queues or high latency? | `iostat -xz`, NVMe/SMART metrics, block I/O tracing |
| Are sockets waiting or retransmitting? | `ss -ti`, `nstat`, `tcpdump` |
| Is the network card dropping packets or logging errors? | `ip -s link`, `ethtool -S`, packet captures |
| Where does a multi-service request spend time? | Distributed tracing and per-hop spans |

Example using `strace` to inspect system call timings:

```bash
strace -tt -T -e trace=read,write,fsync,sendto,recvfrom ./program
```

`strace` reveals system calls and durations observed at the syscall boundary. If `write()` returns fast yet data syncs late, trace writeback and block I/O. If `send()` is fast yet the application gets responses slowly, separate network, server, and application-tier processing times.

Tracing tools differ in overhead and timing semantics. Measure repeatedly under representative workloads, cross-check metrics across layers, and avoid jumping to conclusions from a single counter.

## 13. A File Write Request: Step-by-Step Milestones

Suppose an application writes a log record and must ensure data is synchronized before reporting success to the user. The journey can be summarized as:

1. Application formats the record in a user-space buffer.
2. Application calls `write(fd, buffer, length)`.
3. CPU transitions into the kernel; kernel checks descriptor, permissions, and buffer.
4. VFS routes the request to the file system.
5. File system updates the page cache and marks pages dirty.
6. `write()` can return once the kernel accepts the data.
7. When writeback runs, the file system maps data to blocks and submits requests through the block layer.
8. Driver enqueues commands on the device; device uses DMA where applicable to transfer data.
9. SSD completes the command and signals completion; kernel updates I/O state.
10. Application calls `fsync()` if data synchronization under the system contract is required.
11. Kernel waits for necessary operations to complete and returns status to the application.
12. Application reports success at the defined guarantee level only after required confirmations pass.

If an application only needs best-effort logging, syncing after every record may be unnecessary. For critical transactions, confirmation timing and flush policies must be designed explicitly. Durability is always an end-to-end property of the storage path, including file system, kernel, controller, device, and power.

## 14. A TCP Send Request: Step-by-Step Milestones

Suppose an application sends a message to a remote service over TCP:

1. Application calls `send()` on a connected socket.
2. Kernel validates the socket and places bytes into the send buffer.
3. TCP manages sequence numbers, receive windows, congestion control, and builds segments.
4. IP selects the route and prepares packets.
5. Kernel/driver queues packets on the transmit queue.
6. NIC reads data from RAM via DMA and transmits frames.
7. NIC reports transmit completion; driver reclaims descriptors/buffers.
8. Peer receives frames; receiving NIC DMAs data into RAM.
9. Peer kernel processes IP/TCP, orders bytes, and sends ACKs as appropriate.
10. Peer application wakes up and calls `recv()` to read bytes.
11. Peer application processes the message and may send an application-level response.

Different confirmation milestones:

- `send()` succeeds: local socket accepted bytes for transmission.
- NIC completion: network card processed the transmit descriptor per device mechanics.
- TCP ACK: peer TCP acknowledged receiving a byte range.
- Application response: remote application processed the message and responded per business protocol.

To confirm a transaction was processed, an application must wait for an application-layer acknowledgment rather than relying solely on `send()` or a TCP ACK.

## 15. Common Misconceptions

**Assuming every API call is a system call.** Many library functions run completely in user space or batch operations before entering the kernel.

**Assuming every system call touches hardware.** Many requests are served from caches or kernel data already in RAM.

**Assuming entering kernel mode always causes the scheduler to switch processes.** A mode switch can return to the same thread; a context switch occurs only when the CPU switches to a different thread.

**Assuming `read()` always reads from SSD.** The page cache can satisfy requests without issuing block I/O.

**Assuming `write()` returning means data is durable.** With buffered I/O, data may stay in the page cache awaiting writeback; proper sync calls are required when durability is needed.

**Assuming DMA eliminates all CPU work.** The CPU and driver still prepare buffers, mappings, descriptors, commands, and handle completions and errors.

**Assuming interrupts are always used for every completion.** Some paths use polling or combine interrupts with polling and batching.

**Assuming `send()` succeeding means the destination received or processed data.** It usually only indicates bytes were accepted into the local send path.

**Assuming TCP ACK is business confirmation.** TCP ACK acknowledges bytes at the transport layer; applications need their own response protocol to confirm remote processing.

## 16. End-to-End Request Analysis Workflow

When an operation is slow or fails, walk through these steps:

1. **Identify the request:** does the app want to read a file, write a file, send network data, or perform another I/O?
2. **Identify the API and measurement boundaries:** which call is used, and where do start/end timers sit?
3. **Inspect system calls:** check arguments, return values, errors, and wait durations.
4. **Identify the subsystem:** VFS/filesystem, socket/network stack, memory manager, or another device.
5. **Check caching:** was data served from RAM or did it require device access?
6. **Check queues and scheduler:** was the thread blocked, throttled, or waiting on resources?
7. **Trace drivers and devices:** were there I/O commands, DMA, completions, timeouts, or hardware errors?
8. **Identify completion milestones:** API returned, device finished, peer ACKed, or remote app finished?
9. **Correlate metrics:** latency, throughput, queue depth, CPU, memory, I/O, and network counters.
10. **Make controlled changes:** address the identified bottleneck and re-measure under the same workload.

Layered analysis avoids optimizing the wrong part. If `read()` is slow due to major page faults, adding CPU will not fix the problem. If `send()` blocks because the socket buffer is full, generating data faster in the application will worsen queuing and latency.

## Key Takeaways

A request travels from the application through APIs and system calls into the kernel, is processed by the appropriate subsystem, and may pass through drivers to devices. For files, the path typically involves VFS, the file system, the page cache, the block layer, and SSD/HDD. For networking, the path goes through sockets, TCP/IP, queues, and the NIC. Drivers use DMA when appropriate; interrupts or polling notify the kernel of completions. When I/O is not yet complete, threads can sleep and resume once woken by the kernel and scheduled. Always distinguish when an API accepts data, when a device completes, when data achieves required durability, when a TCP peer ACKs, and when the remote application finishes processing. Observing each layer with tracing and metrics pinpoints the true source of latency, low throughput, or I/O errors.
