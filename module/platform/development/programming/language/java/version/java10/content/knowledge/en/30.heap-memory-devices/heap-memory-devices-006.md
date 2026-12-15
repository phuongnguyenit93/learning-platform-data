# Java 10 — Heap on Memory Devices: Compatibility Requirements for Atomic Operations and Memory Access

## 1. Main goals and conclusions

**JEP 316 — Heap Allocation on Alternative Memory Devices**, introduced in **Java 10**, allows the **HotSpot JVM** to place the **Java object heap** on an alternative memory device to DRAM, such as an **NV-DIMM/persistent memory** region exposed by the operating system as memory mapped through a filesystem.

This feature is practically meaningful when a system has multi-tier memory with differing capacity/cost/latency. However, **not every type of storage or memory device can serve as backing for the Java heap**.

**Essential requirement of this lesson:** the alternative device must provide **DRAM-like access semantics**, **including the atomic operations** required by the JVM and the Java Memory Model. Otherwise, mechanisms such as **compare-and-set (CAS), volatile access, monitor synchronization, GC, and regular reads/writes** may no longer execute correctly. Simply having a device that is "byte-addressable" or "retains data on power loss" **is not enough**.

Oracle JDK **25 and 27** `java` documentation still describes the option:

```bash
-XX:AllocateHeapAt=<filesystem-path>
```

The line above is **descriptive syntax**, not a standalone shell command. When supported by HotSpot on a suitable system, the option uses **memory mapping** to allocate the Java object heap on an alternative memory device. Other VM areas such as **code heap, metaspace, and thread stacks** remain in regular memory under this design. The **`-Xms`**, **`-Xmx`**, and GC flags retain their meaning, though compatibility must still be verified on the target configuration.

### After this lesson you will be able to

1. Explain JEP 316 and the boundaries of `-XX:AllocateHeapAt`.
2. Distinguish **DRAM-like semantics**, **atomicity**, **coherence**, **visibility**, **ordering**, and **durability**.
3. Understand why a device used for the heap must support **atomic read–modify–write** operations suitable for the CPU/JVM.
4. Identify requirements for **address mapping (mmap/DAX), alignment, read/write access, capacity, and permissions**.
5. Distinguish guarantees of the **Java Memory Model (JMM)** from data retention across power loss.
6. Grasp the roles of `AtomicInteger`, `synchronized`, `volatile`, `VarHandle.getAndAdd`, and `compareAndSet`.
7. Know that GC can move objects and update references; the heap is **not a persistent database**.
8. Read the proper indicators to check on Linux/HotSpot before placing the heap on a device.
9. Practice three standalone Java 17+ programs and compare stdout.
10. Build a test matrix for machines **that actually have the device**; never claim an ordinary Windows machine verified NV-DIMM.

**Special Note:** mention only capabilities/APIs still applicable in modern Java, without relying on examples based on obsolete Java 10 runtimes past end-of-support. Distinguish the **historical Java 10 milestone** from verification/tuning on current JDKs.

## 2. What problem does JEP 316 solve?

Traditional servers have DRAM for the JVM to allocate objects. However, some systems also have **alternative memory devices**, such as a non-volatile dual in-line memory module (**NV-DIMM**) or a memory-mapped region accessible by the CPU like RAM. These devices can offer different capacity, latency, and cost per GiB than DRAM.

JEP 316 lets operators instruct HotSpot:

```text
Java application
       |
       | new SomeObject(), new byte[...]
       v
   JVM object heap  -- memory mapping --> alternative memory device
       |
       +--> GC manages object lifecycle like a regular Java heap

JVM code cache / metaspace / thread stacks --> regular DRAM
```

That is **changing where the Java heap is backed**, not changing how developers create Java objects.

### 2.1. Why is a device with DRAM-like semantics needed?

The Java heap is not used only for **sequential data reads/writes**. The JVM must also:
- Read/write object fields and array elements;
- Use CPU loads/stores at supported widths and alignments;
- Perform **atomic operations** when updating state across threads;
- Maintain JMM visibility/ordering for volatile variables and synchronizers;
- Read/update object headers and related metadata;
- Allow GC to mark, move, compact, and update references;
- Coordinate JVM threads, safepoints, barriers, and memory consistency.

If a backing device cannot serve those operations as expected, merely having a large capacity region does not make it **heap-compatible memory**.

### 2.2. JEP 316 is not a proposal to use an SSD as RAM

A traditional NVMe SSD is typically **block storage**, processing I/O in commands and blocks. That does not automatically give it CPU-addressable DRAM semantics or support atomic memory instructions as expected by the JVM.

**Do not** take a `/mnt/ssd` path and assume that because `mmap` exists, the JVM placed the heap on the device's memory bus and can run CAS directly on it. With a regular filesystem, mapped pages may be backed by the **DRAM page cache** rather than direct device access.

Distinguish:
- **Conventional filesystem mapping:** the OS may use page cache and demand paging;
- **DAX-capable mapping:** certain devices/filesystems are configured to map physical memory directly into the process address space;
- **Block-device I/O:** lacks the same memory access guarantees as DRAM.

Check topology and actual operating mode; having a mount point alone does not prove DAX is active.

## 3. Three compatibility layers must be satisfied simultaneously

Placing the Java heap on an alternative memory device requires **simultaneously** satisfying three layers:

| Layer | What must be verified | Consequence if not met |
|---|---|---|
| **Hardware/CPU** | The CPU can load/store and execute **atomic operations** on that memory region with expected semantics; required coherence/ordering exists | Races, incorrect CAS, broken memory visibility, hard-to-reproduce bugs or crashes |
| **Operating system / mapping** | Memory region maps validly, sufficient capacity, access permissions, alignment/page/FS, and DAX capability if required | JVM fails to start, mapping fails, DRAM page cache used instead of target device, faults or unexpected performance |
| **JDK/HotSpot and GC** | `AllocateHeapAt` is supported by the runtime/platform, heap/GC config is valid, and runtime assumptions are satisfied | JVM rejects flag/map, cannot use heap, GC errors, or unintended fallback |

**Do not equate testing on a regular JDK with certifying all three layers.** An `AtomicInteger` program passing on DRAM tests **code/JMM behavior**, not chipset/firmware/NVDIMM/OS DAX.

### 3.1. What does RAM-like access include?

By design, the Java heap requires memory that the CPU can access via valid addresses, with DRAM-like guarantees on the operations the VM actually uses:
- Accurate, stable **load/store** reads/writes;
- **Atomic access** for widths/operation types supported by the CPU and VM;
- **Atomic read–modify–write**, such as primitives implementing CAS;
- **Memory ordering** and **visibility** corresponding to the architecture/JMM;
- Safe concurrent access across multiple CPU cores/threads;
- Proper **alignment** so operations requiring alignment do not break the contract;
- Mappings remaining valid for the process lifetime with sufficient resources.

Note that "DRAM-like" is an **observable semantics** requirement, not a requirement that the device have the same speed or manufacturing technology as DRAM.

## 4. Atomicity: why is it a mandatory requirement for the heap?

**Atomicity** means an operation specified as atomic must appear to other threads as an indivisible unit without observable invalid intermediate states, per the memory model/API.

Example of updating a counter in `AtomicInteger`:

```java
java.util.concurrent.atomic.AtomicInteger counter =
        new java.util.concurrent.atomic.AtomicInteger();
counter.incrementAndGet();
```

This is a **code snippet** inside a method. `incrementAndGet()` must guarantee an atomic increment, even when called simultaneously by multiple threads.

The JVM can execute atomic operations using CPU instructions or appropriate implementation mechanisms. On an alternative memory device, the **hardware/memory subsystem must allow the VM to uphold those guarantees**.

### 4.1. CAS — Compare And Set

**CAS** has the logical structure:

```text
if (memory_location == expected) {
    memory_location = replacement;
    return true;
}
return false;
```

This diagram is explanatory only. The read–check–write must be **one atomic update** with respect to threads accessing the same location; it must **not** be implemented as three ordinary unlocked Java statements.

`AtomicInteger.compareAndSet(expected, replacement)` and `VarHandle.compareAndSet(...)` carry an atomic contract. If the memory device cannot support the required atomic operations on the backing region, HotSpot cannot simply treat that memory as a safe DRAM-like Java heap.

### 4.2. Atomicity does not mean every Java increment is atomic

```java
int x = 0;
x++;
```

This is a **code snippet**. `x++` can read–compute–write across multiple steps; it does not become atomic merely because `x` resides on NV-DIMM or DRAM.

To increment a counter concurrently:
- `AtomicInteger.incrementAndGet()`;
- `synchronized` / `ReentrantLock` protecting the shared variable;
- `VarHandle.getAndAdd(...)` on an eligible field;
- Or a design that shares no mutable state.

**Sufficient atomic hardware** is a prerequisite so the JVM *can* enforce Java synchronization contracts; it **does not mean arbitrary unsynchronized user code becomes safe automatically**.

### 4.3. Atomic field access also has type and architecture limits

The Java spec defines very specifically which accesses are atomic and which are synchronization actions. Under **JLS §17.7**, a non-volatile `long` or `double` read/write may not be required to be atomic under the language model in certain circumstances; volatile `long`/`double` carries stronger guarantees.

Do not claim:
- "Every load/store of every width, at every address, on every architecture is atomic";
- "Every DAX device automatically supports CAS of every width";
- "Having CAS on the CPU suffices for all JVM correctness".

Instead, **the JVM and hardware must provide the guarantees required by Java SE and the HotSpot implementation** on valid variable types/addresses. That is the true compatibility criterion.

## 5. Visibility, ordering, and cache coherence

Even correct atomic updates are insufficient if CPU cores **do not observe updates in the order required by Java**.

Producer/consumer example:

```java
final class Message {
    int payload;
    volatile boolean ready;
}
```

Producer:

```java
message.payload = 73;
message.ready = true;
```

Consumer:

```java
if (message.ready) {
    int x = message.payload;
}
```

The three snippets above are **fragments** placed inside a valid class/method. If the consumer reads `ready == true` via the corresponding volatile read, the **happens-before** relationship allows it to observe data published before the volatile write, such as `payload == 73`.

### 5.1. What does `volatile` mean?

A volatile write/read has memory effects under the Java Memory Model:
- Establishes **visibility** and **ordering** requirements across threads;
- Does not create mutual exclusion;
- Does not make `volatileCounter++` an atomic increment;
- Does not automatically persist contents to durable storage across power loss.

When the heap resides on an alternative memory device, JMM guarantees must remain intact, just as with DRAM. In implementation, CPU cache coherence, fences, atomic instructions, and the memory subsystem participate to satisfy the contract.

### 5.2. Cache coherence does not mean "every load must hit the chip directly"

Many architectures place CPU caches between cores and backing devices. DRAM-like semantics **do not** require every Java read to go straight down to the physical module immediately.

What is required is a mechanism ensuring accesses are observable **per JMM semantics**, even with valid caching/buffers/reordering. The JVM/JIT may use memory barriers or architecture-specific CPU instructions to achieve this.

Do **not** ask developers to manually invoke file I/O to "sync caches" just because the heap moved to NV-DIMM; if the device is DRAM-like compatible, Java synchronization code continues to be expected to have proper semantics.

### 5.3. Memory ordering differs from durability

The word "flush" easily causes confusion:

- **Memory fence / volatile ordering:** constrains how operations are observed and ordered between **running threads**;
- **Persistent flush / durability:** ensures data has reached the durable storage domain before a power outage/crash.

A volatile write is not a transaction commit to non-volatile storage. `AtomicInteger.compareAndSet` is not an `fsync` call. These are **two distinct problems** even though both use the phrase "memory consistency".

## 6. A Java heap on a non-volatile device does not become a persistent database

An NV-DIMM device can retain bits across power loss, yet the **Java heap under JEP 316 is managed by HotSpot as object memory for the current process**.

HotSpot GC may:
- Allocate new objects;
- Move objects across addresses/regions;
- Rewrite references;
- Reclaim/reuse memory regions;
- Update object headers/mark states;
- Change layout/metadata across JDK builds and GCs.

After an unexpected JVM termination:
- There is no contract to **start a new JVM and reuse the entire old object graph**;
- Object addresses/pointers are not stable persistent IDs;
- GC/JVM-managed metadata is not a stable format for recovering transactions;
- Having a file-backed mapping does not turn heap data into an ACID database with crash recovery.

**JEP 316 targets placing the heap on an alternative memory device, not providing a Java heap persistence API.**

If the problem requires data to survive restarts, use a **database, file format, log/transaction protocol**, or mapped storage APIs with dedicated durability contracts. Do not use `-XX:AllocateHeapAt` in place of backups or data persistence.

### 6.1. JEP 352 / mapped buffers are a different mechanism

Java 14 introduced **JEP 352 — Non-Volatile Mapped Byte Buffers**, involving specialized map modes such as `jdk.nio.mapmode.ExtendedMapMode.READ_WRITE_SYNC` on supported platforms.

In JDK 25, `ExtendedMapMode` remains documented. It provides a way to program **a mapped file region** and a `MappedByteBuffer.force()` mechanism for durability per API/platform conditions.

**Clear distinction:**

| Objective | JEP 316 — AllocateHeapAt | JEP 352 / MappedByteBuffer |
|---|---|---|
| Scope | **Entire Java object heap** | **Intentionally mapped file region** |
| Who manages it? | JVM + GC | Application manages data inside the mapped buffer |
| API for each `new` object | No source changes needed | Read/write buffer or custom encoded structure |
| Default durability | **Not** provided automatically | Has appropriate `force`/map mode APIs under specified conditions |
| Reuse object graph after JVM restart | No | Must design custom format/recovery if needed |
| Device requirement | DRAM-like memory/atomic semantics | Depends on map mode/API/OS and persistence goals |

This distinction remains very important in modern Java: **volatile Java heap placement** does not equal a **persistent data model**.

## 7. Why does `synchronized` also need memory semantics?

A Java monitor uses:

```java
synchronized (accountLock) {
    balance -= amount;
}
```

This is a code snippet inside a method. Java `synchronized` provides:
- Mutual exclusion on the monitor;
- Happens-before between a monitor unlock and a subsequent lock on the same monitor;
- VM mechanisms preserving object/monitor state.

When the object heap resides on alternative memory, the JVM must still uphold the Java monitor contract. The fact that object/lock fields may reside on the heap while certain VM structures live off-heap **does not relax** correctness requirements.

**You cannot say:** "Hardware only needs regular reads/writes because locks are in DRAM." JVM object headers, references, atomic states, and compiler/runtime optimizations can rely on operations in the heap region. Compatibility design must consider **all operations required by the JVM**, not just one demo class.

## 8. `VarHandle` and atomic memory-access modes

`java.lang.invoke.VarHandle` has existed since Java 9 and remains supported in modern Java. It describes several access modes:

| Mode | General meaning |
|---|---|
| `get` / `set` | Plain memory access |
| `getOpaque` / `setOpaque` | Opaque access with limited coherence/ordering |
| `getAcquire` | Acquire read semantics |
| `setRelease` | Release write semantics |
| `getVolatile` / `setVolatile` | Volatile semantics |
| `compareAndSet` | Conditional atomic update |
| `compareAndExchange` | Atomic exchange returning observed value |
| `getAndAdd` | Atomic read–modify–write addition |
| `getAndSet` | Atomic exchange |

Do **not** pick a mode simply because its name sounds "faster". Semantics of plain/opaque/acquire/release/volatile differ and must match the code's synchronization requirements.

### 8.1. Why is testing `VarHandle.getAndAdd` meaningful?

If multiple threads call `getAndAdd` on a field supporting that access mode, the result must be correct per the Java API. On an alternative device, the JVM must still maintain that guarantee.

However, an example passing 20,000 increments **is not hardware certification**. It is only a **behavioral smoke test on the running configuration**. Hardware validation requires device/CPU/OS documentation and broader stress tests.

### 8.2. CPUs may not support every atomic width

Some ISAs/platforms have specific conditions for alignment, operand width, or atomic instruction types. The JVM may use different implementation techniques to fulfill API semantics. Therefore:
- Do not assume native lock-free 128-bit atomics exist on every device;
- Do not cast an arbitrary byte address into an atomic word yourself;
- Do not write JNI/Unsafe memory accesses assuming unverified alignment;
- If native libraries interact with the same memory region, verify **ABI, memory ordering, synchronization, and lifetime**.

In pure Java, to stay **within contract**, prefer Java SE APIs like `AtomicInteger`, `VarHandle`, and `Lock`, rather than relying on internal VM implementations.

## 9. Full program 1 — atomic increment and monitor lock

Create the file **`AtomicHeapDemo.java`**:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicInteger;

public class AtomicHeapDemo {
    static final class LockedCounter {
        private int value;

        synchronized void increment() {
            value++;
        }

        synchronized int get() {
            return value;
        }
    }

    public static void main(String[] args)
            throws InterruptedException {
        final int threads = 4;
        final int iterations = 20_000;

        AtomicInteger atomic = new AtomicInteger();
        LockedCounter locked = new LockedCounter();
        CountDownLatch start = new CountDownLatch(1);
        Thread[] workers = new Thread[threads];

        for (int i = 0; i < threads; i++) {
            workers[i] = new Thread(() -> {
                try {
                    start.await();
                    for (int j = 0; j < iterations; j++) {
                        atomic.incrementAndGet();
                        locked.increment();
                    }
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            });
            workers[i].start();
        }

        start.countDown();
        for (Thread worker : workers) {
            worker.join();
        }

        int expected = threads * iterations;

        System.out.println("expected=" + expected);
        System.out.println("atomic=" + atomic.get());
        System.out.println("locked=" + locked.get());
        System.out.println("bothCorrect=" +
                (atomic.get() == expected &&
                 locked.get() == expected));
    }
}
```

Compile and run on JDK 17+:

```bash
javac --release 17 -encoding UTF-8 AtomicHeapDemo.java
java AtomicHeapDemo
```

**Exact stdout verified on OpenJDK 24.0.2:**

```text
expected=80000
atomic=80000
locked=80000
bothCorrect=true
```

### 9.1. How to read the result

- Four threads × 20,000 increments = **80,000**;
- `AtomicInteger` provides atomic increment;
- `LockedCounter` protects both update and read with the same monitor;
- `CountDownLatch` coordinates start, `join()` waits for workers to finish;
- Both results match as expected on a compliant JVM.

**This tests Java application correctness on a regular heap.** The program does not know whether `-XX:AllocateHeapAt` is active, does not confirm memory pages belong to PMEM, and does not replace hardware testing.

### 9.2. When running on an alternative device

Once OS/JDK/device are verified by systems engineers, you can run the **same class file** with the HotSpot option specifying a valid path. No changes to `new AtomicInteger()` or `synchronized` are needed in Java code **if the device truly has DRAM-like semantics**.

This is the documented benefit of JEP 316: **preserving Java source and programming semantics when changing object heap backing**.

### 9.3. Why not test only `int++`?

If you only run code with a data race like two threads running `x++` without locking, results are unstable **even on completely standard DRAM**. Using that test to conclude a memory device "does not support atomics" would be wrong.

Write tests using operations **guaranteed atomic by the Java API** and verify the results. Also check `synchronized` and `volatile` behavior, since hardware/JVM compatibility is broader than a single primitive.

## 10. Full program 2 — volatile publication and happens-before

Create the file **`VolatileHeapDemo.java`**:

```java
public class VolatileHeapDemo {
    static final class Shared {
        int payload;
        volatile boolean ready;
    }

    public static void main(String[] args)
            throws InterruptedException {
        Shared shared = new Shared();

        Thread producer = new Thread(() -> {
            shared.payload = 73;
            shared.ready = true;
        });
        producer.start();

        long deadline =
                System.nanoTime() + 5_000_000_000L;

        while (!shared.ready &&
                System.nanoTime() < deadline) {
            Thread.onSpinWait();
        }

        if (!shared.ready) {
            throw new IllegalStateException(
                    "producer timeout");
        }

        int value = shared.payload;
        producer.join();

        System.out.println("ready=" + shared.ready);
        System.out.println("payload=" + value);
        System.out.println("publishedCorrect=" +
                (value == 73));
    }
}
```

Compile and run:

```bash
javac --release 17 -encoding UTF-8 VolatileHeapDemo.java
java VolatileHeapDemo
```

**Exact stdout verified on OpenJDK 24.0.2:**

```text
ready=true
payload=73
publishedCorrect=true
```

### 10.1. What is guaranteed?

In the producer:
1. Write `payload = 73`;
2. Write `ready = true` via volatile write.

The consumer observes `ready == true` via volatile read and then reads `payload`. Under the JMM, the matching volatile write/read establishes a **happens-before** relationship, so the published data is visible.

**Important:** `volatile` itself explains proper publication in this example—not `Thread.join()`, because `join()` is only called **after** `payload` has already been read. `Thread.onSpinWait()` is a CPU hint inside the spin loop and **does not** create memory synchronization on its own.

### 10.2. This is not a power-loss resilience test

The value `payload=73` is observed within the **same JVM run**. The program does not verify that an NV-DIMM device durably flushed data or that a new JVM after restart can recover `Shared`.

**Volatile visibility does not equal persistent durability.**

### 10.3. The demo has a timeout to avoid hanging indefinitely

The spin loop has a ~5-second deadline to catch scheduling/hang failures in test environments. A real system should generally use `CountDownLatch`/`Future`/`BlockingQueue` instead of long busy-spinning. This is a memory-ordering demo, not a recommended event-handling architecture.

## 11. Full program 3 — `VarHandle.getAndAdd` and CAS

Create the file **`VarHandleHeapDemo.java`**:

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;
import java.util.concurrent.CountDownLatch;

public class VarHandleHeapDemo {
    static final class Counter {
        volatile long value;
    }

    static final VarHandle VALUE;

    static {
        try {
            VALUE = MethodHandles.lookup().findVarHandle(
                    Counter.class, "value", long.class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    public static void main(String[] args)
            throws InterruptedException {
        Counter counter = new Counter();
        CountDownLatch start = new CountDownLatch(1);
        Thread[] workers = new Thread[4];

        for (int i = 0; i < workers.length; i++) {
            workers[i] = new Thread(() -> {
                try {
                    start.await();
                    for (int j = 0; j < 5_000; j++) {
                        VALUE.getAndAdd(counter, 1L);
                    }
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            });
            workers[i].start();
        }

        start.countDown();
        for (Thread worker : workers) {
            worker.join();
        }

        long result =
                (long) VALUE.getVolatile(counter);

        boolean swapped =
                VALUE.compareAndSet(
                    counter, 20_000L, 20_001L);

        System.out.println("getAndAddResult=" + result);
        System.out.println("casSucceeded=" + swapped);
        System.out.println("afterCas=" +
                (long) VALUE.getVolatile(counter));
    }
}
```

```bash
javac --release 17 -encoding UTF-8 VarHandleHeapDemo.java
java VarHandleHeapDemo
```

**Verified stdout:**

```text
getAndAddResult=20000
casSucceeded=true
afterCas=20001
```

### 11.1. Explanation

- Four threads, each calling `getAndAdd(..., 1L)` 5,000 times;
- On a `long` field supporting the access mode, `getAndAdd` performs an **atomic read–modify–write**;
- `getVolatile` retrieves the value with volatile read semantics;
- `compareAndSet` updates `20000 → 20001` only if the value equals the expected value at CAS time;
- Workers have all `join()`ed, so `main` performs CAS only after all increments finish.

### 11.2. Why use `long` without claiming every `long` write is atomic?

These are `VarHandle.getAndAdd` and `getVolatile` — **access modes with explicit contracts**. Do not compare them with an ordinary non-volatile `long` and conclude every access has the same atomic/ordering guarantees on all JVMs/CPUs.

To verify a device truly has the right memory semantics, combine test programs with **CPU ISA**, **device**, **firmware**, **OS mapping**, and HotSpot platform documentation.

### 11.3. Do not write native CAS recklessly

If an application uses JNI/native code to access the same device region, do not write inline assembly atomics for an arbitrary address without knowing:
- Alignment;
- Operand width;
- Memory mapping/type;
- Cache coherence;
- ISA instruction support;
- Synchronization protocol with the JVM.

Incorrect native code can break the entire system even when the Java code above it is right.

## 12. Alignment and memory access granularity

**Alignment** is an address/width requirement of certain CPU operations:
- A primitive or atomic operation may require an address matching supported widths;
- Unaligned access may be slow, non-atomic, or invalid depending on architecture/operation;
- The JVM and OS must place the heap/mapping so internal layouts operate properly;
- Page alignment in `mmap`/DAX differs from alignment of an object field/atomic word.

**Do not** use `sun.misc.Unsafe`/internal object offsets to construct unaligned addresses and treat running on one machine as proof of device compatibility. The modern approach is using standard APIs (`Atomic*`, `VarHandle`, `ByteBuffer`, Foreign Function & Memory API when the problem is genuinely native memory) with specified scopes/contracts.

### 12.1. Atomicity does not require every access size to be a single instruction

The JVM can use different implementation techniques to fulfill API guarantees. What matters is that **operations with atomic contracts behave correctly**. Do not assume Java `AtomicLong` always maps to a single CPU instruction on every platform.

### 12.2. Byte addressability is not enough

A device may allow a program to read individual bytes yet:
- Lack coherent multi-core access;
- Lack support for required atomic RMWs;
- Have unmet alignment restrictions;
- Map via page cache rather than direct memory;
- Be unstable across CPU cache line flushes or device errors.

In such cases, the device **must not automatically be treated as Java heap-compatible** merely because a file can be `mmap`-ed on a filesystem.

## 13. Which memory regions are affected by `AllocateHeapAt`?

Per the Oracle JDK 25/27 `java` man page:

- The **Java object heap** can be backed by the specified alternative memory device;
- The **code heap** (e.g., JIT-generated code region), **metaspace**, and **thread stacks** remain in DRAM;
- Flags such as `-Xms`, `-Xmx`, and garbage collection options retain their meaning.

A diagram:

```text
Java Process
   |
   +-- Java object heap          --> alternative DRAM-like device
   |     +-- regular Java objects
   |     +-- arrays / instance fields
   |     +-- GC-managed object data
   |
   +-- metaspace / class data    --> DRAM
   +-- JIT code cache            --> DRAM
   +-- thread stacks             --> DRAM
   +-- other native allocations  --> per OS/runtime/separate allocator
```

**Do not conclude** that all RSS or all JVM native memory has moved onto NVDIMM. In practice, GC structures, JNI/native libraries, direct buffers, OS memory/page cache, and other subsystems follow their own policies.

### 13.1. `ByteBuffer.allocateDirect` does not automatically move to that device

`ByteBuffer.allocateDirect(...)` typically allocates **off-heap/direct memory**, not Java object heap backing in the `AllocateHeapAt` sense, even though the Java wrapper is an object on the heap.

If you need separate management for off-heap data or persistent mapped files, choose the appropriate API/allocator. Do not pass `AllocateHeapAt` and assume all direct buffers are managed by the PMEM mount.

### 13.2. `-Xms`/`-Xmx` must still match device capacity

Configuration example:

```bash
java -Xms512m -Xmx2g -XX:AllocateHeapAt=/mnt/pmem-heap -jar app.jar
```

This is an **illustrative command for a HotSpot system with verified support**, not a command runnable on any arbitrary laptop. It requires:
- `/mnt/pmem-heap` genuinely pointing to a suitable filesystem;
- Mapping permitted with enough room for the heap;
- OS/driver/firmware/CPU satisfying memory semantics;
- JDK and collector tested on that platform.

Do not set `-Xmx2g` simply because `2G` appears free on a mount. Account for reservation, backing capacity, GC overhead, OS quotas, native DRAM, and workload peak.

## 14. Verification process before configuring on Linux

This is a checklist for **a machine that already has a device/mount provisioned by administrators**. **Do not create/mount/format devices with commands in this lesson** because those operations can erase data and require separate administrative procedures.

### 14.1. Verify JDK and option

```bash
java -version
java -XX:+PrintFlagsFinal -version 2>&1 | grep AllocateHeapAt
```

On **OpenJDK 24.0.2 Windows x64**, checking `PrintFlagsFinal` confirms the presence of product flag `AllocateHeapAt` with an **empty default value**. Seeing the flag **does not prove** that environment has PMEM/DAX or that the feature is fully supported on a specific OS.

### 14.2. Inspect mount point

```bash
findmnt -T /mnt/pmem-heap -o SOURCE,TARGET,FSTYPE,OPTIONS
df -h /mnt/pmem-heap
ls -ld /mnt/pmem-heap
```

All three commands are **read-only checks**:
- `findmnt` shows mount/FS/options;
- `df` shows capacity reported by the filesystem;
- `ls -ld` shows directory ownership/permissions.

**Insufficient to certify DAX and atomic semantics.** In-depth information from **PMEM management tools/`ndctl`/`daxctl`, OS/kernel, and vendor documentation** is needed. A mount option saying `dax` or a device named `pmem` still does not prove all CPU atomic ops work properly on the used region.

### 14.3. Check DAX and actual memory path

Linux NVDIMM/PMEM documentation describes **DAX (Direct Access)**: direct mapping of filesystem/PMEM memory, bypassing page cache under appropriate configuration.

However:
- DAX setup can differ across **fsdax**, **devdax**, drivers, and filesystems;
- Not every filesystem type or mount can provide DAX;
- A block device or tmpfs does not mean the right hardware;
- DAX supporting mapping does not automatically guarantee CPU atomic/ordering satisfies the Java heap contract.

Ask admins to confirm via device/documentation and verify runtime mapping. **Do not rename a path yourself** and conclude you moved the real Java heap to a new tier.

### 14.4. Path permissions

The directory used for VM heap mapping needs:
- Permissions suitable for the process's UID/GID;
- Suitable capacity/permissions/quota;
- Protection against other processes interfering with or modifying backing files;
- Security policies for heap data that may contain secrets.

Because the Java heap can hold tokens, sessions, credentials, or PII, if backing is non-volatile or file-backed, define **data remanence, cleanup, access control, and incident handling** clearly. Do not assume JVM exit permanently erases all data on physical media.

## 15. Running on real hardware and proving the heap is mapped

Once hardware and filesystem are verified:

```bash
java -Xms512m -Xmx2g \
  -XX:AllocateHeapAt=/mnt/pmem-heap \
  -Xlog:gc+heap=info \
  -cp . AtomicHeapDemo
```

This is a **Linux template for an environment with configured PMEM**, not output verified on the Windows machine used to compile the demo.

### 15.1. What needs verification?

1. The JVM **starts successfully** and the program returns correct results;
2. The `AllocateHeapAt` flag is actually accepted by HotSpot and not ignored;
3. Actual memory mappings/page placements reflect backing on the **intended device**;
4. `-Xms`/`-Xmx` and GC logs look right;
5. No unexpected page faults/I/O errors or OOMs occur;
6. Application latency and throughput are acceptable.

Seeing only:

```text
bothCorrect=true
```

is insufficient. That is only a **functional smoke test**. To prove placement, inspect OS-level mapping evidence and target hardware. Depending on Linux distro/JDK/kernel, tools like `/proc/<pid>/maps`, `smaps`, `numastat`, system DAX/PMEM utilities, and profilers can be used. These tools have their own observational limits; understand how the JVM creates backing mappings.

### 15.2. Failure when mapping is invalid

If the path is missing, lacks permissions, the filesystem does not support the required mapping type, or device capacity is insufficient, the JVM may **fail to start or report memory allocation/mapping errors**.

Do not force the JVM to "just run and hope atomicity still works" when hardware/OS fails requirements. Fix it via vendor-supported machine, filesystem, and runtime configuration, or **fall back to the default DRAM heap**.

### 15.3. Do not assume every JDK/OS has identical support

The `-XX:AllocateHeapAt` flag is documented on Oracle JDK 25/27, yet advanced `-XX` options are **HotSpot**-specific, not a mandatory feature of every JVM implementation or OS.

Therefore:
- Check `java -version` and `PrintFlagsFinal` on the real JVM;
- Read documentation for the exact version/vendor/OS;
- Test in staging with representative hardware;
- Do not copy a Linux DAX path to Windows/macOS expecting equivalent support.

## 16. Test matrix for atomic operation compatibility

A serious verification effort should span **multiple layers**, from correctness to performance:

| Test group | Contents | Purpose |
|---|---|---|
| **Device documentation** | CPU atomic RMW support, coherence, addressing, and alignment on the region | Ensure foundation for DRAM-like semantics |
| **OS mapping** | DAX/PMEM/permissions/capacity; inspect real mappings | Ensure JVM heap backing goes to the right place |
| **Atomic counters** | `AtomicInteger.incrementAndGet` across multiple threads | Smoke test CAS and atomic increments |
| **Monitor/locks** | `synchronized`, `ReentrantLock` protecting shared state | Verify monitor/mutual exclusion |
| **Volatile/VarHandle** | `volatile`, `VarHandle.getAndAdd`, `compareAndSet` | Verify JMM visibility/ordering/RMW |
| **GC stress** | Object allocation/evacuation/compaction with `AllocateHeapAt` | Verify GC does not corrupt references or stall abnormally |
| **Multi-core / NUMA** | Contention across sockets and high core counts | Detect cache-coherence/NUMA issues |
| **Performance** | p95/p99 latency, throughput, bandwidth, GC pause | Compare against baseline DRAM heap |

**Never declare PASS from a short test loop.** Coherence/atomic bugs are often rare and depend on topology/load; passing on 1 core does not prove correctness on multi-socket NUMA.

### 16.1. Do not run destructive tests on production devices

Do not format devices, arbitrarily modify heap backing files currently in use by the JVM, or run power-loss tests against real data. Use staging, synthetic data, and a rollback plan.

### 16.2. Verify the Java Memory Model with appropriate tools

**OpenJDK jcstress** is a concurrency testing harness designed to test memory-ordering outcomes. It can be helpful in research/validation environments, yet:
- It does not replace hardware/firmware documentation;
- It does not prove every atomic pattern if run only a few times;
- It does not itself confirm the entire heap actually resides on the alternative device;
- One "PASS" run must never be equated with hardware certification.

Programs 9–11 in this lesson are educational smoke tests, **not JMM/device compatibility certification**.

## 17. Atomic access vs. persistent atomic update

The essential difference:

**Atomic memory access (concurrent threads):**
- An update appears atomic per the API/JMM;
- Matters in the running Java application;
- Example: `AtomicInteger.compareAndSet`.

**Persistent atomic update (across crashes/power loss):**
- Data remains in a consistent, durable state after failure;
- Requires durability ordering, storage-domain flushes/barriers, logs/recovery/transactions;
- Not automatically provided by JEP 316 for the Java heap.

Hypothetical example: two fields `balanceA` and `balanceB` are updated by a Java thread under a lock. If power fails between the two writes to NVM, `synchronized` carries no guarantee that the data bits were persisted as an **atomic recoverable transaction**. Locks provide consistency among live threads, **not** a transaction log.

This is why `AllocateHeapAt` must not be marketed as a "JVM with persistent objects" feature simply because the media is non-volatile.

## 18. Fallacies about durability and performance

### 18.1. "Non-volatile device means objects survive across restarts"

False. A new JVM has its own object identity, GC state, class metadata, and heap layout. For data to survive restarts, a persistent representation and recovery protocol are required.

### 18.2. "Using NVM will be faster than DRAM"

No guarantee. Alternative memory may have:
- Higher capacity;
- Different cost;
- Higher load/store latency;
- Lower throughput/bandwidth;
- Different NUMA distance;
- Different flush, page fault, or mapping costs;
- Unfavorable CPU cache and GC patterns.

Evaluate by workload; JEP 316 is not a claim that replacing all DRAM with NVM speeds everything up.

### 18.3. "The JVM ran, so it's using the right device"

Not necessarily. Mappings and filesystem page-cache behavior may differ from expectations; the VM might also ignore/reject options depending on runtime/flag behavior. Check OS mappings and flags.

### 18.4. "Atomic CAS passed in the demo proves support"

No. The demo could be running on DRAM, inside page cache, or under low concurrency. Verify hardware/OS/JVM across multiple layers.

### 18.5. "Increasing `-Xmx` creates more device capacity"

No. `-Xmx` only sets the Java heap limit; it does not increase physical capacity/mount quota. Without sufficient backing memory, mapping/allocation can fail or the system can face memory pressure.

## 19. Distinguishing NV-DIMM, DAX, MappedByteBuffer, and Foreign Memory API

| Technology/concept | Scope | Specific requirement |
|---|---|---|
| **NV-DIMM / persistent memory media** | Memory hardware | Electrical, load/store/atomic/coherence characteristics published by vendor |
| **Linux DAX** | OS/filesystem mapping | Configured for direct PMEM mapping, not every block filesystem |
| **`-XX:AllocateHeapAt` (JEP 316)** | **HotSpot Java object heap backing** | Device with DRAM-like semantics; JVM/OS support |
| **`ByteBuffer.allocateDirect`** | Off-heap/direct buffer | Does not automatically become JEP 316 heap allocation |
| **`FileChannel.map` / `MappedByteBuffer`** | App-managed file mapping region | Mapping mode, lifetime, file safety, and durability per API |
| **`ExtendedMapMode.READ_WRITE_SYNC` (JEP 352)** | Persistent memory-mapped file | OS/JDK support, proper force/flush semantics |
| **Foreign Function & Memory API** | Accessing native/off-heap segments | Lifetime/alignment/ownership/access modes; not moving the Java heap |
| **Database/log-backed persistence** | Data surviving restarts | Transactions, recovery, integrity, and durability |

**Pick the right tool:**
- Want to **place the Java heap on another memory device** while keeping Java objects under GC/JMM? Look at `AllocateHeapAt`.
- Want to **manage bytes off-heap**? Look at direct buffers/mapped buffers/FFM API.
- Want **data recoverable after crashes**? Use a persistence layer with transaction/recovery semantics designed for it.

Do not collapse three requirements into one JVM flag.

## 20. JVM GC on alternative memory devices

The garbage collector remains a critical component:
- Objects are allocated through the JVM allocation path;
- GC must read the object graph and mark live objects;
- Some collectors move/compact objects;
- References can be updated and regions reused.

Therefore, backing memory must support:
- High volumes of regular reads/writes;
- Memory ordering and atomic operations needed by GC/runtime;
- Page/alignment accesses supported by the JVM and OS;
- Sufficient capacity/throughput for allocation and GC workloads.

### 20.1. Ordinary GC flags retain their meaning

Per the Oracle man page, `-Xmx`, `-Xms`, and GC-related flags continue working as before when the heap is placed on an alternative device.

However, **there is no guarantee** every collector/JDK/OS/device combination has been tested to the same degree by the vendor. When upgrading JDK or changing GC:
- Consult documentation for the exact release;
- Inspect allocation/GC logs;
- Run staging stress tests on real hardware;
- Measure CPU, memory bandwidth, pause times, and throughput.

### 20.2. Do not rely on stable object addresses

In Java, references are logical values pointing to JVM-managed objects, not stable device offsets for persistence. GC may move objects; do not store an "object address" as persistent data expecting a restarted JDK to decode and use it.

## 21. Minimal yet meaningful benchmark

To know whether an alternative memory tier fits, measure **the same application build, same JDK, same GC, and same workload**, changing only placement when possible.

Metrics to observe:
- Transaction/request throughput;
- p50/p95/p99 latency (especially under CAS/lock contention);
- GC pause distribution, allocation rate, live set;
- CPU time, memory bandwidth, and NUMA locality;
- Page faults, stalls, DAX/PMEM device metrics;
- Startup/readiness time;
- Actual memory placement and percentage of pages on the target tier;
- Performance during warm-up and steady state;
- Impact when multiple JVMs share the device.

Do not merely compare one `System.nanoTime()` loop and conclude "PMEM is faster". Benchmarks are easily skewed by JIT, dead-code elimination, CPU scaling, data locality, and GC.

### 21.1. Measure atomic contention separately

Multiple threads updating **one `AtomicInteger`** can create a hot cache line and cause contention. Performance may drop even though hardware semantics remain **correct**.

For statistical counters not needing an exact snapshot at every nanosecond, `LongAdder` can reduce contention in suitable workloads; however, it has a different snapshot contract from `AtomicLong`.

**Correctness and speed are two separate axes.** Do not trade JMM correctness for throughput.

### 21.2. Object graph operations differ from straight byte streams

GC and Java applications traverse many pointer-chasing structures; memory with higher latency than DRAM can behave differently from `System.arraycopy` or sequential array-scan benchmarks.

Use workloads close to real applications: maps, caches, graphs, services, GC allocations, contention, and a working set large enough to reflect the memory tier.

## 22. Security and operational safety

If the heap holds sensitive data and the backing device has non-volatile capabilities, evaluate:
- Access permissions on the mount point and backing files;
- Data sanitization/destruction procedures after process termination;
- Encryption-at-rest or memory encryption if supported by the system;
- Auditing who can read the device/filesystem;
- Crash dump/swap/core dump policies;
- Data isolation across tenants or container workloads.

Do not promise that **the JVM automatically wipes all bytes** on physical NVM upon exit. Nor use a writable path on a sensitive mount without authorization.

Changing heap placement is an **infrastructure operation**; it requires operational control, backup/rollback for real data, and staging validation prior to deployment.

## 23. Compatibility checklist before enabling `AllocateHeapAt`

- [ ] Is the runtime a **HotSpot/JDK build** supporting `-XX:AllocateHeapAt` on the target OS/architecture?
- [ ] Is the device documented as having **DRAM-like load/store semantics**?
- [ ] Are required atomic operations/CAS/RMW supported by CPU/JVM on the mapped region?
- [ ] Do multi-core cache coherence/visibility/ordering meet corresponding requirements?
- [ ] Have proper alignment/operand widths been checked?
- [ ] Do the OS/driver/kernel and filesystem provide appropriate mapping/DAX?
- [ ] Does the mount/path exist, point to the right device, and have write permissions and capacity?
- [ ] Are you sure you are not confusing regular filesystem/page cache with physical PMEM backing?
- [ ] Have `PrintFlagsFinal`/JDK documentation for the actual runtime been checked?
- [ ] Have `-Xms`/`-Xmx` been verified valid for device capacity?
- [ ] Do Java objects/arrays and GC run properly in staging?
- [ ] Do `AtomicInteger`, `VarHandle.getAndAdd`/CAS, `synchronized`, and `volatile` work properly?
- [ ] Have multi-core/multi-socket stress tests been run with contention and GC pressure?
- [ ] Has mapping/placement been confirmed with OS-level evidence, not just stdout?
- [ ] Have p99 latency/throughput, GC, page faults, and NUMA effects been measured?
- [ ] Have runtime memory visibility and post-crash persistent durability been clearly distinguished?
- [ ] Is it clear a JVM restart will not read back the exact object graph from persistent media?
- [ ] Do code heap/metaspace/thread stacks/native memory have enough DRAM?
- [ ] Are access control, data cleanup, and security plans in place?
- [ ] When JDK/OS/GC/firmware changes, are compatibility tests re-run?
- [ ] Is there a rollback plan back to a regular DRAM heap if the memory tier fails?

**Sample code review comment:**

> "`-XX:AllocateHeapAt` is only suitable if the device has DRAM-like memory semantics, especially atomic operations. A path to a regular SSD filesystem is insufficient. Confirm the mapping type, CPU/device support, and test actual JMM/GC before enabling in production."

**Sample persistence comment:**

> "Using NV-DIMM as backing for the Java heap does not turn the object graph into state recoverable after a JVM crash. If restart recovery is required, a separate persistent format/transaction layer is needed."

## 24. Common misconceptions and corrections

| Misconception | Correct understanding |
|---|---|
| "JEP 316 moves the entire JVM to NVDIMM." | Only the **Java object heap** under this mechanism; code cache, metaspace, and stacks remain in DRAM. |
| "Having an NV-DIMM is enough; atomic operations aren't needed." | **False**. DRAM-like semantics, including atomic operations, are required. |
| "If it can be mmap-ed, it is heap-compatible." | No. Memory semantics, mapping, and OS/JVM support are needed. |
| "An SSD with `mmap` is the same as DAX persistent memory." | Not by default. Block storage typically differs from CPU-addressable memory. |
| "`AtomicInteger` only needs byte-addressable storage." | No. Atomic RMW/coherence/ordering per JVM contract must be satisfied. |
| "CAS succeeding once proves the device is suitable." | No. Hardware, stress, and OS mapping verification are required. |
| "`volatile` means data is written durably across power loss." | No. Volatile governs memory visibility/ordering between threads. |
| "`compareAndSet` is a transaction log." | No. An atomic memory update differs from a crash-consistent durable transaction. |
| "JEP 316 creates persistent Java objects." | No. The JVM/GC still manages the heap as a volatile object heap. |
| "Java object addresses never change." | No. GC may move objects. |
| "Disabling GC to keep object offsets across restarts is a solution." | Not a contracted persistence model; do not propose this. |
| "All atomic operand widths are supported on every device." | False. Depends on ISA/alignment/JVM implementation. |
| "If a regular `long` load seems atomic, every `VarHandle` mode is valid." | No. API modes have distinct semantics that must be provided by JVM/platform. |
| "`synchronized` is irrelevant because monitors sit in DRAM." | The JVM needs proper monitor/object state/happens-before across the entire heap. |
| "Increasing `-Xmx` increases NVDIMM physical capacity." | No. The flag only controls the heap limit. |
| "Seeing `AllocateHeapAt` in flags means PMEM is already in use." | No. You must specify a path and verify actual mappings. |
| "JEP 316 works automatically on Windows/macOS like Linux DAX." | Verify support per OS/JDK; do not assume. |
| "A heap on PMEM is always faster than DRAM." | No guarantee; latency/bandwidth/GC may be slower. |
| "`DirectByteBuffer` also automatically goes to the same heap device." | No. That is an off-heap API with a different backing mechanism. |
| "No data cleanup is needed because JVM exit permanently erases NVM." | No such guarantee exists. Evaluate security/data remanence separately. |

## 25. Review questions with answers

**1.** Which JEP brought heap on alternative memory devices into Java 10?

**Answer:** **JEP 316 — Heap Allocation on Alternative Memory Devices**.

**2.** What is the HotSpot flag named?

**Answer:** `-XX:AllocateHeapAt=<filesystem-path>`, with the path pointing to an appropriate filesystem/mount.

**3.** Can any mounted SSD be used as a DRAM-like heap?

**Answer:** No. An SSD/block storage or mmap via page cache does not automatically provide DRAM-like memory device conditions.

**4.** What is the single most important requirement for an alternative memory device?

**Answer:** The **same memory access semantics as DRAM, including atomic operations**, alongside related CPU/OS/JVM requirements.

**5.** Why are atomic operations important?

**Answer:** The JVM and Java code rely on contracts for atomic updates, CAS, and monitors/JMM; the device must let the VM preserve correctness across threads.

**6.** Is it enough if a device allows reading/writing single bytes?

**Answer:** No. Proper atomic RMW, coherence, ordering, alignment, and mapping are required.

**7.** Is `volatile int x; x++;` atomic?

**Answer:** No. `volatile` does not turn a compound increment into an atomic operation.

**8.** What problem does `AtomicInteger.incrementAndGet()` solve?

**Answer:** Atomically increments a value with memory effects per the Java API.

**9.** What are `VarHandle.getAndAdd` and `compareAndSet` used for?

**Answer:** Atomic read–modify–write and conditional atomic update per the `VarHandle` contract.

**10.** Is `synchronized` still necessary on an NV-DIMM heap?

**Answer:** Yes, if shared-state invariants require mutual exclusion/happens-before; JEP 316 does not alter the Java Memory Model.

**11.** Does `volatile` guarantee an object will be recovered after a power outage?

**Answer:** No. Visibility/ordering for live threads differs from persistent durability.

**12.** Can you restart the JVM and reuse the exact object references in PMEM?

**Answer:** No such contract exists. A GC/JVM object graph is not a persistent database.

**13.** Which regions does Oracle describe as remaining in DRAM when using `AllocateHeapAt`?

**Answer:** Code heap, metaspace, and thread stacks, alongside other memory structures per VM policy.

**14.** Does `ByteBuffer.allocateDirect` automatically move to the `AllocateHeapAt` region?

**Answer:** No. It is an off-heap allocation.

**15.** Does a CAS program passing on a Windows laptop prove a Linux PMEM device is suitable?

**Answer:** No. It only proves the code runs properly on the tested runtime/memory.

**16.** To confirm the JVM actually mapped the heap onto PMEM, what must be checked?

**Answer:** Flags, mount/DAX/OS mapping, hardware topology, process mappings, and application/JVM behavior on the target machine.

**17.** Why must GC still be tested?

**Answer:** GC reads/writes object graphs, may move objects, and updates references; backing memory must support those access patterns.

**18.** If data must survive a crash, what should be used?

**Answer:** Persistent storage APIs/databases or a mapped-file design with dedicated flush/transaction/recovery; `AllocateHeapAt` does not provide this automatically.

**19.** Can you assume every JDK/OS supports the option identically?

**Answer:** No. `-XX` is a HotSpot-specific advanced option; verify version, vendor, OS/architecture, and device.

**20.** How do you measure whether the device genuinely helps the application?

**Answer:** Benchmark on a representative workload, comparing identical JDK/GC, measuring latency/throughput/GC/NUMA/memory placement, not just running one short microbenchmark.

## 26. Official documentation and references

- [OpenJDK JEP 316 — Heap Allocation on Alternative Memory Devices](https://openjdk.org/jeps/316): Java 10 motivation, DRAM-like devices, and heap usage on an alternative device.
- [Oracle JDK 27 — The java Command: `-XX:AllocateHeapAt`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): confirms the flag and the requirement **same semantics as DRAM, including atomic operations** remain documented.
- [Oracle JDK 25 — The java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `-XX:AllocateHeapAt`, Java object heap scope, and VM structures remaining in DRAM.
- [Oracle JDK 17 — The java Command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html): flag also present on LTS JDK branches.
- [Oracle Java Language Specification §17 — Threads and Locks](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-17.html): Java Memory Model, atomicity, and happens-before.
- [Oracle Java SE 24 — `VarHandle`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/invoke/VarHandle.html): `getVolatile`, `getAndAdd`, `compareAndSet`, and access modes.
- [Oracle Java SE 25 — `AtomicInteger`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html): Java SE atomic updates.
- [Oracle Java SE 25 — `ExtendedMapMode`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.nio.mapmode/jdk/nio/mapmode/ExtendedMapMode.html): `READ_WRITE_SYNC` and persistence-oriented mappings of JEP 352.
- [Oracle Java SE 25 — `FileChannel`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/FileChannel.html): mapped files, force/durability, and OS-dependent limits.
- [Linux NVDIMM documentation](https://nvdimm.docs.kernel.org/): device classification, fsdax/devdax, and filesystem mapping requirements.
- [Linux kernel LIBNVDIMM documentation](https://www.kernel.org/doc/html/latest/driver-api/nvdimm/nvdimm.html): PMEM, DAX, and direct mapping definitions.
- [Oracle Labs — Non-Volatile Memory and Java, Part 3](https://labs.oracle.com/pls/apex/f?p=LABS:0:0:APPLICATION_PROCESS=GETDOC_INLINE:::DOC_ID:1304): distinguishing JEP 316 capacity benefits from persistent/recovery data architectures.

**Conclusion:** **Placing the Java heap on an alternative memory device does not relax the Java Memory Model.** The device must have **DRAM-like access semantics, especially atomic operations**, and both OS mapping and the HotSpot runtime must support it. `AtomicInteger`, `volatile`, `VarHandle`, and `synchronized` must continue working correctly; that correctness **is not** a guarantee that data survives power loss. When deploying, verify hardware + OS/DAX + JVM, inspect actual memory placement, measure GC/latency, and always keep a plan for using a conventional DRAM heap.
