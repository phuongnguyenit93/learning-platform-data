# Polling, Interrupts, and Choosing an I/O Completion Mechanism

## 1. Why Does the CPU Need to Know When a Device Finishes I/O?

The CPU and I/O devices differ in speed, operation, and control mechanisms. When an application requests reading data from storage, receiving a network packet, or sending data to a device, the operation may complete after some delay. Meanwhile, the CPU can continue working on other tasks.

The operating system and device driver need to know when an I/O request has completed, failed, or needs further processing. There are two basic ways to detect events:

- **Polling:** the CPU or driver actively checks device or queue status to see if the work is done.
- **Interrupt:** the device or controller notifies the CPU that an event needs handling; the CPU pauses the appropriate thread and transfers to an interrupt handler.

Many systems combine both approaches, such as polling briefly before falling back to waiting for an interrupt, or using an interrupt to signal work and then polling a queue to harvest multiple results at once.

No single mechanism is best in every scenario. The choice depends on event count, I/O frequency, target latency, CPU cost, device characteristics, and OS support.

## 2. States and Completion of an I/O Request

### 2.1. What States Does an I/O Request Typically Go Through?

An I/O request is typically submitted to a driver, placed into a device or controller queue, executed, and returned with a result. It can be modeled with the following states:

1. **Submitted:** the request has been issued by the application or OS.
2. **Queued:** the request is waiting to be processed by the device or controller.
3. **In progress:** the device is executing the operation.
4. **Completed:** the operation finished successfully.
5. **Failed / canceled:** the operation ended with an error or was canceled.

Specific states are defined by the I/O interface and driver. A request may also complete partially, such as reading fewer bytes before hitting EOF or an error.

### 2.2. Device Completion Differs from Application Completion

A device reporting that it completed an operation does not necessarily mean the application has received and processed the data. For example, a network card may report that a packet has been placed into a receive buffer; the driver still has to process the packet descriptor, update the network stack, and wake up the waiting process. Similarly, a storage device may report DMA completion; the driver and filesystem still need to verify status, check errors, and deliver the data to the consumer.

Therefore, specify clearly at which layer "completion" occurs:

- The device completes transmitting or receiving data.
- The controller completes the command and updates status.
- The driver processes the event and updates kernel structures.
- The OS I/O request is marked completed.
- The application is notified and can retrieve the result.

### 2.3. Status Registers and Completion Queues

Devices typically provide a status register or descriptor structure so software can determine the current state. The driver can read registers via an I/O port or memory-mapped I/O (MMIO) interface, depending on architecture.

Modern devices commonly support command queues and completion queues. The driver submits one or more commands; the device processes them; then it writes results into a completion queue or updates descriptors. The CPU needs to know when new completion entries arrive so it can reclaim resources, confirm results, and wake waiting components.

## 3. Polling

### 3.1. How It Works

With polling, the CPU reads status in a loop or on a periodic schedule until the completion condition is satisfied.

Simple pseudocode example:

```c
submit_io(request);

while (!device_done(request)) {
    // keep checking status
}

handle_result(request);
```

In this example, the CPU checks status continuously. This is **busy polling**: the CPU core spends time executing the loop instead of switching to other work.

Another form is periodic polling: the driver or process checks after an interval and does other work between checks. This reduces continuous CPU occupancy but can increase completion-detection latency.

### 3.2. Advantages

- **Low detection latency:** when checking continuously, software can notice new status almost immediately after the device updates it.
- **Simple control flow:** no need to set up or handle an interrupt transition for every event.
- **Effective when events are very frequent:** if the device continuously produces results, one polling pass can collect multiple results in a single sweep.
- **Reduced interrupt overhead under heavy load:** batch polling avoids repeatedly entering and exiting interrupt handlers.

### 3.3. Disadvantages

- **CPU consumption:** busy polling repeats status reads even when no new data is available.
- **Wasteful for sparse events:** the CPU might check thousands of times before one request finishes.
- **Power cost:** keeping a CPU core continuously active increases power draw and heat.
- **Resource contention:** excessive polling can steal CPU time from applications or other threads.
- **Periodic polling adds latency:** checking only once every 1 ms means an event might wait nearly a full period before being detected.

### 3.4. Polling Interval and Latency Trade-Off

Suppose a driver checks status every T milliseconds and completion times are uniformly distributed within the period. Ignoring processing time, average detection wait latency is roughly T/2, while the worst case is close to T.

Decreasing T speeds up detection but increases check frequency. Increasing T reduces polling cost but makes events wait longer. In practice, latency also depends on CPU scheduling, queues, register read cost, and synchronization.

### 3.5. When Is Polling Suitable?

Polling is typically suitable when:

- Extremely low latency is required and a CPU core can be dedicated.
- Event frequency is high, with many results to harvest in batches.
- The device or protocol provides queues the driver can read efficiently.
- Wait times are very short and interrupt transition cost exceeds polling cost.
- Embedded or real-time environments need predictable response times.

Busy polling should not be used by default for all long-running I/O operations. If a request may wait milliseconds or longer and the CPU needs to serve other tasks, waiting or interrupt-driven mechanisms are usually more resource-efficient.

## 4. Interrupt-Driven I/O

### 4.1. How It Works

With interrupt-driven I/O, the CPU submits a request and then continues executing other work or puts the requesting thread into a waiting state. When the device has an event requiring attention, it raises an interrupt signal through the interrupt controller. The CPU receives the interrupt, saves necessary state, and jumps to the corresponding interrupt handler.

General flow:

    CPU / driver                          Device
        |                                   |
        |---- submit I/O request ---------->|
        |                                   |
        | continue other work               |
        |                                   | process I/O
        |                                   |
        |<--- interrupt signal -------------|
        |                                   |
        v                                   |
    Interrupt handler                       |
        |                                   |
        | acknowledge / record status       |
        | schedule further processing       |
        v                                   |
    Wake waiting thread / complete request

Interrupts free the CPU from continuously reading device status while waiting. However, interrupt handling has costs: saving and restoring state, control transfer, updating data structures, synchronization, and potentially waking threads.

### 4.2. Interrupt Service Routine (ISR)

An **Interrupt Service Routine (ISR)** is the code invoked to handle an interrupt. An ISR generally needs to perform essential tasks quickly:

- Identify the interrupt source or associated event.
- Read necessary status and acknowledge the interrupt per device protocol.
- Record the event or extract minimal information.
- Schedule follow-up processing if the work requires significant time.
- Exit so the CPU can resume the interrupted thread or handle other events.

Heavy work should not be performed inside an ISR if it can be deferred. A long-running ISR increases the time other interrupts must wait and degrades system responsiveness.

### 4.3. Deferred Work: Handling Remaining Processing

Many operating systems split interrupt handling into a top half and a bottom half, or equivalent mechanisms such as softirqs, tasklets, work queues, or deferred procedure calls. Names and semantics vary by OS.

The fast handler records the event and schedules work. The deferred handler can run later in a context allowing more operations, such as processing network packets, completing I/O, or waking processes.

Deferral keeps ISRs short and reduces CPU time spent in interrupt context. However, it adds a scheduling step, so results are not necessarily delivered to the application inside the ISR itself.

### 4.4. Interrupt Controllers and Interrupt Sharing

The interrupt controller receives signals from devices, manages priorities, and routes interrupts to appropriate CPUs. Multicore systems can distribute interrupts across different CPUs to balance load or preserve cache locality.

Some devices may share an interrupt line. In that case, ISRs must determine which device actually generated the event by checking status. Modern architectures also support MSI/MSI-X, where devices send interrupt messages instead of using a fixed physical signal line; multiple vectors allow more flexible event distribution.

### 4.5. Advantages and Disadvantages

| Aspect | Advantages of interrupts | Costs / limitations |
|---|---|---|
| CPU while waiting | CPU can run other tasks | Must handle interrupt transitions and synchronization |
| Sparse events | No need to continuously check status | Latency depends on interrupt delivery and handling time |
| Power consumption | CPU can throttle down or sleep while waiting | Frequent interrupts wake the CPU often |
| High load | Can coalesce events via interrupt moderation | Too many interrupts can cause interrupt storms or CPU overload |
| Complexity | Clear event notification mechanism | Must manage ISRs, deferred work, race conditions, and state |

## 5. DMA and Data Transfer Completion Reporting

### 5.1. What Is DMA?

**Direct Memory Access (DMA)** enables a device or DMA controller to transfer data between the device and memory without the CPU copying every byte or word itself. The CPU still participates in setting up the request, buffers, transfer direction, and result handling; DMA handles the data movement per configuration.

Example when reading a block from a storage device:

1. The driver prepares a buffer in memory and appropriate DMA information.
2. The driver configures descriptors or control registers.
3. The driver issues the command to the device.
4. The device or DMA engine transfers data into RAM.
5. On completion or error, the device updates status and may raise an interrupt.
6. The driver processes the result, synchronizes memory if required by the platform, and wakes the waiting thread.

DMA reduces direct CPU copying work, but does not eliminate the need for synchronization and completion notification. The OS must ensure memory regions are properly pinned or DMA-mapped, addresses are usable by the device, and cache coherency is handled appropriately.

### 5.2. DMA Does Not Mean Asynchronous I/O

DMA describes the data transfer mechanism between a device and memory. Asynchronous I/O describes how an application or OS manages waiting and result notification. A DMA request can complete via an interrupt, polling, or a completion queue mechanism; conversely, not all asynchronous I/O uses DMA.

## 6. Completion Detection in Modern Systems

Beyond pure polling and pure interrupts, modern devices and operating systems commonly use queues and hybrid mechanisms.

### 6.1. Polling the Completion Queue

The driver can read a completion queue to find finished entries. An entry typically contains a request identifier, status, bytes transferred, or error code. The driver processes the entry, reclaims resources, and updates request state.

Queue polling allows handling multiple completions in a single pass, reducing per-request interrupt entry overhead. However, if the queue is empty while the CPU keeps checking, polling cost can be high.

### 6.2. Interrupts Signaling Available Completions

An alternative is having the device raise an interrupt when one or more new entries appear in the completion queue. The ISR or deferred handler reads the queue, processes pending entries, and updates the consumer position.

Interrupts can use **coalescing** or **moderation**: the device delays or batches multiple events to emit fewer interrupts. This reduces overhead at high load, though it can increase latency for the first completion in a batch.

### 6.3. Adaptive Polling and Hybrid Mechanisms

Some systems use polling under high load and switch to interrupts under low load. When queues hold many events, polling can collect multiple completions at lower cost than handling individual interrupts. When queues stay empty for a while, the system lets the CPU do other work or wait for interrupts.

Adaptation can be based on queue depth, completions per cycle, polling duration, or CPU load. The goal is keeping latency low when events are plentiful without wasting CPU when work is scarce.

For example, in networking, Linux NAPI combines interrupts and polling: the driver uses an interrupt to detect arriving data, then temporarily suppresses interrupts and processes a budget of packets via polling. Once the backlog is drained, interrupts are re-enabled. This is a practical hybrid approach to avoid excessive interrupts under high traffic.

### 6.4. Application-Layer Completion Notification

Applications can receive completion notifications through several APIs:

- **Blocking I/O:** read/write calls may block the thread until a result or suitable condition occurs.
- **Non-blocking I/O:** calls return immediately if unable to complete yet; the application checks or waits for the next event.
- **Readiness notification:** the system reports that a socket or I/O object is ready for an operation; the application still issues read/write to transfer data.
- **Completion notification:** the system reports that a specific I/O request has completed and provides the result.
- **Callbacks or event loops:** a runtime receives events and invokes corresponding handlers.

Readiness and completion differ. Readiness states that an operation can proceed without blocking under current conditions; completion states that a previously submitted request has finished. For instance, epoll typically notifies readiness for sockets; IOCP on Windows is a completion port model; io_uring on Linux provides submission and completion queues. API details and semantics depend on the platform.

## 7. Comparing and Choosing a Mechanism

| Criterion | Polling | Interrupt-driven | Hybrid / adaptive |
|---|---|---|---|
| Detection method | Actively check status or queue | Device signals event | Combines active checking and event signaling |
| High-load latency | Can be very low if CPU checks constantly | May rise due to many interrupts and handler overhead | Can maintain low latency via batch polling |
| Low-load CPU cost | Can be wasteful if busy-polling | Generally lower since CPU does other work | Can switch to waiting for interrupts |
| Control complexity | Simple checking loop | Requires ISR, deferred work, and synchronization | More complex due to mode switching |
| Best suited for | Dense load, ultra-low latency requirements, dedicated CPU | Sparse or irregular events | Load that varies heavily over time |

You can use these questions to choose:

1. Do events occur frequently or sparsely?
2. What are the required maximum and p99 latency bounds?
3. Can a CPU core be dedicated to polling?
4. Is interrupt handling overhead significant when the device emits many events?
5. Does the device support completion queues, MSI-X, or interrupt moderation?
6. Do the OS and driver provide suitable polling APIs or hybrid mechanisms?
7. Does the system prioritize throughput, latency, power, or CPU fairness?

A very high-load network server may prioritize batching and controlled polling; a personal computer with lightly loaded peripherals usually benefits from interrupts; storage or network devices with fluctuating loads can use adaptive mechanisms.

## 8. Race Conditions and Common Pitfalls When Waiting for I/O

### 8.1. Lost Wakeup

A classic bug occurs when a thread checks that status is not yet complete and prepares to sleep, while the device finishes and sends a notification right before the thread is actually placed onto the wait queue. If checking status and registering to wait are not coordinated atomically, the thread may sleep forever even though the request already completed.

A correct pattern typically looks like:

1. Register wait state or add the thread to a wait queue using the kernel's synchronization mechanism.
2. Recheck the completion condition while protecting the necessary state.
3. If still incomplete, allow the thread to sleep.
4. When the event occurs, the handler updates state and wakes the thread.
5. The awakened thread rechecks the condition before proceeding.

The condition must be checked in a loop because a thread can experience a spurious wakeup, be awakened by another event, or find that state changed before it ran again.

### 8.2. Interrupt Arriving Before the Thread Waits

A request can complete very quickly, even before the application starts waiting. APIs and drivers must record completion state so a subsequent check observes the result. Never rely on the assumption "after submitting a request, the application will definitely be waiting before the device finishes."

### 8.3. Reading Status and Memory Ordering

The CPU, device, and driver can observe data in different orders without proper synchronization. When a DMA device writes data and then updates a completion flag, the driver must ensure the flag and data are read in the order required by the platform. Some architectures require specific memory barriers or DMA/cache synchronization operations.

The volatile keyword in programming languages does not replace all memory barriers, cache maintenance, or MMIO access rules. Drivers must use the synchronization APIs and primitives specified by the OS, architecture, and device bus.

### 8.4. Excessive Interrupt Processing

If a device raises interrupts continuously faster than the CPU can handle them, the system can enter an **interrupt storm**. The CPU spends most of its time handling interrupts, starving applications. Coalescing, processing budget limits, batch polling, and controlling interrupt generation help mitigate this risk.

## 9. Synthesis Example: Reading Data from an NVMe Drive

An NVMe drive uses command queues to exchange requests between driver and device. A high-level flow:

1. The driver creates a command descriptor in a submission queue.
2. The driver updates the queue index and notifies the device via a doorbell mechanism.
3. The NVMe controller fetches the command, accesses the data region via DMA, and performs the storage operation.
4. When the command finishes, the controller writes a completion entry into a completion queue.
5. The device may raise MSI-X to inform the CPU of new completions; depending on configuration, the driver can also poll the completion queue.
6. The driver inspects completion status, updates the request, releases resources, and wakes the process or notifies an asynchronous API.

If I/O load is low, interrupts allow the CPU to sleep or run other tasks while waiting. If many commands complete continuously, batch polling can cut interrupt overhead. Some NVMe setups support interrupt coalescing or multiple queues bound to separate CPUs to improve scalability.

This is a high-level description; details such as queue count, CPU mapping, DMA mapping, and completion reporting depend on the driver, OS, and device configuration.

## 10. Common Confusions

**"Polling is always slower than interrupts."** Busy polling can detect events very rapidly when the CPU checks continuously; interrupts incur control-transfer overhead. In return, polling can waste CPU when events are sparse.

**"With interrupts, the CPU does nothing while waiting."** The CPU can run other tasks or sleep, but it still has to run ISRs, deferred work, and request completion.

**"DMA notifies the application automatically upon completion."** DMA only describes data transfer. The driver still needs to detect completion status via interrupts, polling, or another mechanism and then update the request.

**"One interrupt corresponds to exactly one I/O request."** A device can coalesce multiple completions before raising one interrupt; an ISR can process multiple queue entries.

**"Readiness notification means the read request has completed."** Readiness only indicates the operation can proceed; completion notification indicates the request has finished.

**"Every entry into an ISR must switch to a different process."** Interrupt handling can finish and return to the same thread; a context switch occurs only if the scheduler picks another thread.

## 11. Connections to Computer System Foundations

Polling and interrupt-driven I/O connect many hardware and software mechanisms:

- **CPU and privilege modes:** the CPU receives interrupts, jumps to handlers, and executes driver code in privileged context.
- **Digital circuits and controllers:** devices update status bits, descriptors, and interrupt signals according to hardware protocols.
- **Memory:** DMA writes data to RAM; cache coherency and memory barriers ensure the CPU sees data in the right order.
- **Operating system:** drivers, scheduler, wait queues, ISRs, and deferred work coordinate to complete requests.
- **Networking:** network drivers can use interrupt moderation and batch polling to handle packets under high load.
- **Storage:** NVMe and modern devices use submission/completion queues to manage many concurrent I/Os.
- **Performance and energy:** polling reduces latency in some cases at the cost of CPU; interrupts save CPU at low load but add overhead at high event rates.

When designing or analyzing an I/O path, identify who detects completion, where state is stored, at which layer data is ready, and which component wakes the application. From there, you can choose polling, interrupts, or a hybrid mechanism suited to the system's latency, throughput, and resource requirements.
