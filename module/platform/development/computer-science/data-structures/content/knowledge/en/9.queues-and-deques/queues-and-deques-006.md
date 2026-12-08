# Bounded Buffers: Rejecting, Blocking, or Overwriting Data

## 1. When Data Arrives Faster Than It Can Be Processed

An event-collection system receives data from sensor devices. The ingestion component (**producer**) sometimes emits 1,000 records per second, whereas the disk writer (**consumer**) can only process 700 records per second. If every record is appended endlessly to an unbounded queue, the backlog grows continuously, driving up memory consumption and latency.

A **bounded buffer** is a temporary storage structure with a maximum capacity of \(C\) elements. When the buffer is full, the system must make a choice:

1. **Reject new data** (*reject*, or *drop-newest* when data loss is acceptable).
2. **Wait for free space** (*block/wait*), applying backpressure upstream.
3. **Overwrite the oldest data** (*overwrite/drop-oldest*), prioritizing keeping fresher records.

No single policy fits every application. Choosing a policy is part of the **product specification and data contract**, not merely a performance tweak.

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, we study arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs along with their invariants, operations, and time/space complexity to select appropriate structures. This lesson in the **Queues and Deques** chapter focuses on implementing and operating a **finite-capacity queue/deque** under overload conditions.

After this lesson, you will be able to:

- Distinguish **FIFO queues**, **deques**, circular buffers, and capacity limits.
- Clearly explain the consequences of the three full-buffer policies: reject, block, and overwrite.
- Design the invariants \(0\le size\le C\), head/tail indices, and empty/full conditions.
- Implement an O(1)-operation circular queue and understand synchronized vs. unsynchronized variants.
- Use **queue.Queue** and **collections.deque(maxlen=...)** properly in Python.
- Analyze throughput, latency, backpressure, data loss, memory, and queue-closing scenarios.
- Write tests covering empty, full, wrap-around, and producer–consumer interactions.

## 2. Abstract Data Types: Queue and Deque

### 2.1. FIFO Queue

A **queue** obeys **First In, First Out (FIFO)**: earlier records are retrieved before later ones, unless evicted by an overload policy.

~~~text
           FRONT                 BACK
             |                     |
             v                     v
            [A] -> [B] -> [C] -> [D]

Producer adds at BACK: E
Consumer takes at FRONT: A
Retrieval order when no data is lost: A, B, C, D, E
~~~

Operations:

| Operation | Meaning | Cost with a proper implementation |
| --- | --- | --- |
| **enqueue(x)** | Add x to the back of the queue | O(1) when space is available |
| **dequeue()** | Retrieve and remove the front element | O(1) |
| **front()/peek()** | Inspect the front element without removing | O(1) |
| **size()** | Number of waiting elements | O(1) if a counter is maintained |
| **is_empty()/is_full()** | Check buffer state | O(1) |

**Caveat:** O(1) above measures **data-structure work**; it excludes time spent waiting on other threads, lock contention, or disk I/O.

### 2.2. Deque: Operations at Both Ends

A **deque** (*double-ended queue*) allows adding/removing at **both front and back**. A FIFO queue uses only the subset **append at back and pop from front**; a deque can serve as a queue, stack, or double-ended buffer.

~~~text
               FRONT                   BACK
                 |                       |
                 v                       v
                [A] <-> [B] <-> [C]

appendleft(X): [X, A, B, C]
append(Y):     [X, A, B, C, Y]
popleft():     [A, B, C, Y]
pop():         [A, B, C]
~~~

**Deque defines a double-ended operation interface**; it does not prescribe what to do when full. Bounded-buffer behavior is an **additional contract**.

### 2.3. Capacity Limits

Let \(C\) be maximum capacity and \(n\) be current element count:

\[
0\le n\le C.
\]

- **Empty:** \(n=0\). Removal returns an empty signal, blocks, or raises an error per API.
- **Space available:** \(n<C\). Can accept a new element without evicting waiting ones.
- **Full:** \(n=C\). Accepting another element requires **rejecting**, **waiting**, or **dropping an old element**.

**Element-count bounds are not exact byte bounds.** A queue of 100 references to large objects consumes vastly different RAM from a queue of 100 integers. If strict memory caps are required, track payload sizes as well.

## 3. Three Policies When the Buffer Is Full

Suppose \(C=3\), with data ordered as:

~~~text
front [A, B, C] back       (full)
Producer wants to add D.
~~~

| Policy | Immediate result when D arrives | Who bears the impact? | Meaning |
| --- | --- | --- | --- |
| **Reject** | [A, B, C]; reports D not accepted | Producer/caller | Preserves old data and signals overload |
| **Block** | [A, B, C]; producer waits for space | Producer/upstream | Avoids dropping D; may increase latency |
| **Overwrite oldest** | [B, C, D] | Consumer/data A | Drops unconsumed A, keeps newer data |

If a consumer actually retrieves A before a waiting producer adds D, the queue also becomes **[B, C, D]**, yet that **differs from overwrite** because A was delivered to the consumer. Never treat the three policies as equivalent merely because the ending list looks identical in one scenario.

### 3.1. The Contract Must Be Stated Explicitly

Before coding, answer:

1. When full, what does insertion **return**: a boolean, exception, result object, or blocking wait?
2. If rejected, how does the producer **retry** without creating duplicate work?
3. If blocking, are **timeouts, cancellation, queue closing**, and shutdown wakeups supported?
4. If overwriting, **which element is dropped**, and are metrics or notifications emitted?
5. With concurrent producers, what rule determines acceptance order?

Missing specifications easily cause silent data loss or hung programs under load.

## 4. Policy 1 — Reject New Data

Under **reject**, when the queue is full, insertion returns **failure** without modifying existing elements:

~~~text
Before: front [A, B, C] back
Add D:  queue full -> returns FULL or false
After:  front [A, B, C] back
~~~

**Invariant:** If an insertion is rejected, `size`, head/tail indices, and element order remain **unchanged**.

This policy makes sense when:

- The caller can **slow down sending**, buffer elsewhere, or return an error to the user.
- **Deleting waiting old records** just to accept new data is prohibited.
- The insertion call itself needs **bounded latency**: fail fast instead of blocking.
- A service enforces rate/load limits and expects clients to back off.

### 4.1. Explicit Rejection Differs from Silent Drop

In **explicit reject**, the producer knows D was not accepted. If a caller invokes add and **ignores a `false` return**, the application effectively turns reject into **silent drop-newest**. These two behaviors have very different business impacts.

When retrying:

- Avoid tight **busy loops** spinning at maximum CPU.
- Consider backoff, jitter, or waiting for a space-available signal.
- Bound total retry duration and attempt counts.
- Design idempotency/deduplication if prior delivery status is uncertain.

## 5. Policy 2 — Wait for Space and Backpressure

Under **block**, the producer succeeds only after space becomes available, or exits according to **timeout, cancellation, queue-closed, or error** rules.

~~~text
Time t0: queue = [A, B, C]  (full)
Producer P wants to add D -> WAITS

Time t1: consumer takes A, queue = [B, C]
P wakes up, re-checks condition, then inserts D

Time t2: queue = [B, C, D], P succeeds
~~~

**Backpressure** occurs when a slow receiver pushes resistance back onto the sender so the producer cannot grow the queue indefinitely. A blocking queue implements backpressure **within a single process**; throttling across networks or services requires appropriate protocols and limits at higher layers.

### 5.1. Do Not Busy-Wait

~~~python
# Avoid: busy-looping while the queue is full.
while buffer_is_full():
    pass
# Only then attempt to insert data.
~~~

This wastes CPU and is unsafe across threads: state can change between the check and the write. Use a **mutex/lock** paired with a **condition variable** or semaphore to coordinate checking, waiting, and updating.

### 5.2. Waiting Must Re-Check the Condition

~~~text
lock(mutex)
while size == capacity AND buffer_not_closed:
    wait(not_full, mutex)    # Releases lock while waiting; reacquires before returning

if buffer_closed:
    unlock(mutex)
    return CLOSED

enqueue_unchecked(item)       # Still holding lock
signal(not_empty)
unlock(mutex)
return SUCCESS
~~~

**Why `while` instead of `if`?** A condition variable can wake up spuriously when the condition isn't satisfied, or another producer may claim the freed slot before the awakened producer reacquires the mutex. A signal only means **re-check the state**; it does not reserve a slot.

Consumers must wait on a corresponding condition **when the queue is empty**, re-checking the condition upon waking.

### 5.3. Timeouts, Cancellation, and Closing the Queue

Infinite blocking can pin request threads indefinitely, prevent producers from exiting if consumers stop, or hang shutdown. A well-designed API supports **timeouts** and a **close** mechanism to wake waiting parties.

The specification must clarify: after closing, are new puts rejected, can consumers drain remaining items, and what happens to blocked producers. For zero-data-loss durability across process crashes, **an in-memory blocking queue is insufficient**: durable logs/queues or acknowledgments are required.

## 6. Policy 3 — Overwrite Oldest Data

**Overwrite / drop-oldest** evicts the **longest-waiting element** to make room for the incoming element:

~~~text
capacity = 3
Add A, B, C:  front [A, B, C] back
Add D:        front [B, C, D] back  (A dropped)
Add E:        front [C, D, E] back  (B dropped)
~~~

**Remaining** elements are still retrieved in FIFO order, though the full event stream is **no longer complete**.

### 6.1. When Is This Appropriate?

- **Latest state samples** matter more than stale ones: live sensor dashboards.
- **Real-time video frames** can drop older frames to avoid displaying lagging imagery.
- **In-memory log history** only needs the most recent window.

Unsuitable for **payments, mandatory commands, complete audit logs**, or items where every single entry is irreplaceable.

### 6.2. Logical Overwrite Differs from Physical Slot Reuse

In a **ring buffer**, physical slots are reused as pointers wrap around. That **does not imply an overwrite policy**: under reject/block, a slot is overwritten only **after the consumer has retrieved the old element**. Drop-oldest allows the producer to evict an **unconsumed element**.

Track overwritten counts and consider **sequence numbers** so consumers can detect missing gaps. Never drop data silently if consumers care about completeness.

## 7. Circular Array (Ring Buffer): Basic Representation

A queue of capacity \(C>0\) can use an array of length C with **head** and **size**. Next write position:

\[
tail=(head+size)\bmod C.
\]

### 7.1. Invariants

| Quantity | Invariant |
| --- | --- |
| capacity | Fixed positive integer C |
| head | \(0\le head<C\); when size > 0, index of the front element |
| size | \(0\le size\le C\) |
| tail | \((head+size)\bmod C\), insertion index when not full |
| Logical order | The j-th element resides at slot \((head+j)\bmod C\), for \(0\le j<size\) |

When size = C, **tail coincides with head**. Never determine emptiness merely by comparing the two indices; in this model **size** distinguishes full from empty. Other implementations use two indices plus a spare slot or a status flag; any option works if applied consistently.

### 7.2. Wrap-Around with C = 4

~~~text
Start:       head=0, size=0, slots=[_, _, _, _]
Add A,B,C:   head=0, size=3, slots=[A, B, C, _]
Take A,B:    head=2, size=1, slots=[_, _, C, _]
Add D,E,F:   head=2, size=4, slots=[E, F, C, D]

LOGICAL order from head=2: [C, D, E, F].
PHYSICAL order from index 0 is not FIFO.
~~~

Modulo wraps indices back to 0 upon reaching C, enabling operations at both ends without shifting all elements. Never iterate from index 0 to C−1 assuming that matches logical order.

## 8. Implementing a Ring Buffer: Reject and Overwrite in Python

The example below implements a **fixed-array circular queue**. It preallocates C slots in a Python list, with only **size** slots representing active elements. `try_put` rejects when full; `put_overwrite` reports information about the evicted element. Returning **(overwritten, old_value)** clearly distinguishes a real `None` element from no eviction.

~~~python
class BoundedRing:
    def __init__(self, capacity: int):
        if type(capacity) is not int or capacity <= 0:
            raise ValueError("capacity must be a positive integer")
        self.capacity = capacity
        self._slots = [None] * capacity
        self._head = 0
        self._size = 0
        self.overwrites = 0

    def __len__(self):
        return self._size

    def is_full(self):
        return self._size == self.capacity

    def is_empty(self):
        return self._size == 0

    def try_put(self, item):
        """Append to rear if space remains. True=accepted, False=rejected."""
        if self.is_full():
            return False

        tail = (self._head + self._size) % self.capacity
        self._slots[tail] = item
        self._size += 1
        return True

    def put_overwrite(self, item):
        """Append to rear, evicting front element if full.
        Returns (overwritten, old_value).
        """
        if not self.is_full():
            self.try_put(item)
            return (False, None)

        old = self._slots[self._head]
        self._slots[self._head] = item
        self._head = (self._head + 1) % self.capacity
        self.overwrites += 1
        return (True, old)

    def get(self):
        """Remove and return front element; raise error when empty."""
        if self.is_empty():
            raise IndexError("buffer is empty")
        item = self._slots[self._head]
        self._slots[self._head] = None  # Release old reference.
        self._head = (self._head + 1) % self.capacity
        self._size -= 1
        return item

    def snapshot(self):
        """List elements in logical FIFO order for inspection."""
        return [
            self._slots[(self._head + j) % self.capacity]
            for j in range(self._size)
        ]


buf = BoundedRing(3)
assert buf.try_put("A")
assert buf.try_put("B")
assert buf.try_put("C")
assert not buf.try_put("D")
assert buf.snapshot() == ["A", "B", "C"]
assert len(buf) == 3

overwritten, old = buf.put_overwrite("D")
assert overwritten and old == "A"
assert buf.snapshot() == ["B", "C", "D"]
assert buf.overwrites == 1

assert buf.get() == "B"
assert buf.get() == "C"
assert buf.get() == "D"
assert buf.is_empty()
~~~

### 8.1. Why Does Overwrite Need Only One Write and Advancing Head?

When **full**, the computed tail equals head. The slot at head holds the **oldest element**. Replacing that slot with the new element and advancing head makes the second-oldest element the new front:

~~~text
capacity=3; head=0; slots=[A, B, C], size=3
Write D into slots[0] -> [D, B, C]
Advance head from 0 to 1; size remains 3
Logical sequence from new head: B, C, D
~~~

Thus each add/remove uses a fixed number of index calculations and slot assignments, taking **O(1)** under the fixed-size element and array model. No shifting of B and C left is required when evicting A.

### 8.2. Key Limitations of This Example

- **Not thread-safe.** If multiple producers/consumers call concurrently, checking `size`, writing slots, and updating `head/size` must be **synchronized**. Never rely on Python's GIL to make this multi-step sequence atomic.
- **No blocking.** `BoundedRing` intentionally supports only reject or overwrite; `get` raises an error on empty.
- **Bounded by item count.** Python lists store **references**; payloads may be large or change size internally.
- **`None` is a valid item.** That is why a separate `overwritten` boolean is returned; never use `old is None` to mean "nothing was overwritten."
- **Reference cleanup.** After `get`, the slot is set to `None` to avoid holding removed objects alive in the ring.

### 8.3. Testing Wrap-Around

~~~python
q = BoundedRing(4)
for value in "ABC":
    assert q.try_put(value)
assert q.get() == "A"
assert q.get() == "B"

for value in "DEF":
    assert q.try_put(value)

assert len(q) == 4
assert q.snapshot() == ["C", "D", "E", "F"]
assert [q.get() for _ in range(4)] == ["C", "D", "E", "F"]
assert q.snapshot() == []
~~~

These assertions confirm that physical slots for C, D, E, F may not start at index 0, yet **dequeue** order remains strictly FIFO.

## 9. Python `queue.Queue`: Bounds and Reject/Block Policies

The standard library **queue.Queue** provides thread synchronization and item-count bounds. Initialize **Queue(maxsize=C)** with positive C for a bounded queue. **`maxsize=0`** in `Queue` means logically unbounded capacity, **not zero-capacity**.

### 9.1. Non-Blocking: `put_nowait` and the `Full` Exception

~~~python
from queue import Queue, Full, Empty

q = Queue(maxsize=2)
q.put_nowait("A")
q.put_nowait("B")

try:
    q.put_nowait("C")
except Full:
    print("Rejected C: queue is full")

assert q.get_nowait() == "A"
q.task_done()
assert q.get_nowait() == "B"
q.task_done()

try:
    q.get_nowait()
except Empty:
    print("Queue is empty")

q.join()  # No put items remain awaiting task_done.
~~~

**put_nowait(x)** requests a non-blocking insert. When full, it raises **Full**; callers must handle the exception rather than ignoring it. **get_nowait()** raises **Empty** when empty.

**task_done()** and **join()** track completed work items under `Queue`'s contract, which **differs** from current queue `size`. After each successful `get`, the consumer must call `task_done` **once** upon finishing the job; missing calls stall `join`, extra calls raise an error. **Removing an item from the queue does not mean processing is finished**.

### 9.2. Waiting with a Timeout

~~~python
from queue import Queue, Full

jobs = Queue(maxsize=1)
jobs.put_nowait("first")

try:
    # If no consumer takes 'first' within 0.2 seconds,
    # the queue raises Full instead of blocking forever.
    jobs.put("second", block=True, timeout=0.2)
except Full:
    print("Timed out; second was not accepted")

assert jobs.get_nowait() == "first"
jobs.task_done()
jobs.join()
~~~

In this single-threaded snippet there is no concurrent consumer, so `second` is never inserted. In a live program, a consumer may take `first` during the wait and allow the producer to insert `second`. Hence blocking `put` outcomes are **timing-dependent**.

For latency-sensitive senders, set timeouts consistent with the overall request latency budget. On timeout, returning an error or retrying belongs to the **business contract**, never assume success.

### 9.3. Do Not Use `empty`/`full`/`qsize` to Guarantee the Next Call

In multithreaded environments, **q.full()**, **q.empty()**, and **q.qsize()** are point-in-time snapshots. Another thread may mutate the queue immediately afterward.

~~~python
# Insufficient to guarantee put will succeed:
if not q.full():
    q.put_nowait(item)  # Can still raise Full.
~~~

**Right approach:** call the atomic `Queue` method directly (**put_nowait** and catch `Full`, or **put** with an appropriate wait policy). Never treat an external check as a lock for the following operation.

## 10. Python `collections.deque(maxlen)`: Automatic Oldest Eviction

**collections.deque** supports double-ended operations. Passing **maxlen=C** causes inserting at one end when full to automatically discard an element from the **opposite end**.

~~~python
from collections import deque

recent = deque(maxlen=3)
recent.append("A")
recent.append("B")
recent.append("C")
assert list(recent) == ["A", "B", "C"]

recent.append("D")       # Automatically drops A on the left.
assert list(recent) == ["B", "C", "D"]

recent.appendleft("X")   # Automatically drops D on the right.
assert list(recent) == ["X", "B", "C"]
~~~

**Distinguish insertion ends:**

- **append** on right: **leftmost/oldest** element is evicted.
- **appendleft** on left: **rightmost** element is evicted.
- **popleft** retrieves in FIFO order when producers append on the right.

Bounded `deque` works well for **keeping the N most recent events**, yet it **does not directly report which element was evicted** on full append. If eviction reporting is required, add tracking and synchronize compound operations appropriately.

### 10.1. Do Not Confuse `append` with `insert`

Methods such as **insert(index, value)** on a full bounded deque behave differently from `append`: `insert` can raise **IndexError** when the deque cannot grow. Never assume "every insertion method on `deque(maxlen)` overwrites identically."

### 10.2. `maxlen=0` Is a Special Case

A deque with `maxlen=0` accepts `append` calls without retaining any elements. That acts as an **immediate drop-all** policy, not a blocking queue, and is rarely appropriate in processing pipelines. In custom APIs, reject capacity 0 to avoid ambiguity.

### 10.3. Thread Safety Does Not Mean Multi-Step Transactions

Certain individual `collections.deque` operations are thread-safe in specific Python runtimes. However, a sequence like **check length → pop old item → append → update counter** is a multi-step sequence; never treat the whole sequence as atomic. When coordinating multiple producers/consumers, extra state, wait bounds, and wakeups, **queue.Queue** or an explicitly synchronized class is usually better suited.

## 11. Producer–Consumer: Coordinating Both Full and Empty States

In the producer–consumer pattern:

- Producers attempt to **submit new work** into the queue.
- Consumers **pull work** and process it.
- When full, producers reject, wait, or overwrite per policy.
- When empty, consumers wait or receive an empty indicator.

~~~mermaid
flowchart LR
    P["Producer"] -->|"enqueue"| Q["Bounded queue, capacity=C"]
    Q -->|"dequeue"| W["Consumer"]
    Q -->|"FULL"| F{"Policy when full"}
    F --> R["Reject: signal not accepted"]
    F --> B["Block: wait for not_full"]
    F --> O["Overwrite: drop oldest"]
    W -->|"after removal"| S["Space available"]
    S -->|"wake up"| B
~~~

**Safety invariants:** never hold more than C items; never retrieve an item that wasn't inserted; never deliver the same item twice due to races.

**Liveness:** the system does not deadlock indefinitely when conditions allow progress. Safety and liveness are orthogonal: a queue permanently locked to all writes preserves capacity bounds yet remains useless.

### 11.1. Correctness Conditions Under Multiple Threads

With multiple producers/consumers, ensure:

1. **Checking space** and **writing the element** share the same synchronization scope.
2. **Checking availability** and **removing the element** are likewise synchronized.
3. Upon successful insertion, consumers waiting on **not_empty** can wake up.
4. Upon successful removal, producers waiting on **not_full** can wake up.
5. When the queue closes, **all waiting parties on both sides** wake up to exit cleanly.

Never use **fixed sleeps** in place of proper synchronization primitives. Sleeping may reduce contention occasionally, yet offers zero guarantee that the condition holds upon waking.

## 12. Implementing a Blocking Buffer with Condition and Close Support

To clarify blocking contracts, let's build a small **blocking FIFO buffer** in Python using **collections.deque** for storage and **threading.Condition** for synchronization. Every condition check and deque mutation occurs while holding the same condition lock.

Published contract:

- **Capacity** is a positive integer.
- **put(item)** waits when full; **get()** waits when empty.
- Both accept a timeout in **seconds**, where `None` means unbounded wait.
- **close()** forbids new puts, wakes waiting threads, and lets `get()` **drain remaining items**.
- Once **closed and drained**, `get()` raises **BufferClosed**.
- **TimeoutError** indicates the deadline expired without inserting or removing an item on that call.

~~~python
from collections import deque
from threading import Condition
from time import monotonic


class BufferClosed(Exception):
    pass


class BlockingBuffer:
    def __init__(self, capacity):
        if type(capacity) is not int or capacity <= 0:
            raise ValueError("capacity must be a positive integer")
        self._capacity = capacity
        self._items = deque()
        self._closed = False
        self._cv = Condition()

    @staticmethod
    def _deadline(timeout):
        if timeout is None:
            return None
        if timeout < 0:
            raise ValueError("timeout must be non-negative")
        return monotonic() + timeout

    def put(self, item, timeout=None):
        deadline = self._deadline(timeout)
        with self._cv:
            # Must re-check after every wakeup.
            while len(self._items) == self._capacity:
                if self._closed:
                    raise BufferClosed()
                if deadline is None:
                    self._cv.wait()
                else:
                    remaining = deadline - monotonic()
                    if remaining <= 0:
                        raise TimeoutError("timed out waiting for space")
                    self._cv.wait(remaining)

            # Buffer could have been closed while waiting.
            if self._closed:
                raise BufferClosed()
            self._items.append(item)
            self._cv.notify_all()  # Consumers may be waiting.

    def get(self, timeout=None):
        deadline = self._deadline(timeout)
        with self._cv:
            while not self._items:
                if self._closed:
                    raise BufferClosed()
                if deadline is None:
                    self._cv.wait()
                else:
                    remaining = deadline - monotonic()
                    if remaining <= 0:
                        raise TimeoutError("timed out waiting for data")
                    self._cv.wait(remaining)

            item = self._items.popleft()
            self._cv.notify_all()  # Producers may be waiting.
            return item

    def close(self):
        with self._cv:
            self._closed = True
            self._cv.notify_all()  # Wake both sides.


buffer = BlockingBuffer(2)
buffer.put("A")
buffer.put("B")
assert buffer.get() == "A"
buffer.put("C")
buffer.close()

assert buffer.get() == "B"   # Items added before close can still be drained.
assert buffer.get() == "C"
try:
    buffer.get(timeout=0)
except BufferClosed:
    pass
else:
    raise AssertionError("must report closed and empty")

try:
    buffer.put("D", timeout=0)
except BufferClosed:
    pass
else:
    raise AssertionError("must reject puts after close")
~~~

### 12.1. Why Synchronize with a Condition?

When a thread calls **wait**, `Condition` temporarily **releases the lock**, allowing another consumer or producer to modify state. When `wait` returns, the thread **reacquires the lock** before re-checking the condition. That is the crucial difference from sleeping while holding a lock: holding the lock blocks the other side, causing **deadlock**.

This example uses **notify_all()** to simplify reasoning; all waiting threads wake and re-check conditions. Under high load, waking too many threads increases lock contention. Optimized implementations use two separate conditions (**not_full** and **not_empty**) or selective notifications, while maintaining correctness on close and spurious wakeups.

### 12.2. Closing Cleanly When Full

Suppose the queue is full and a producer is blocked waiting. Another thread calls **close()**. Because `close` sets the flag and calls **notify_all()**, the producer wakes up, sees the closed state, and raises **BufferClosed** instead of blocking forever.

If a consumer is waiting on an empty queue when `close` happens, it also wakes up and receives `BufferClosed`. If items remain, the consumer drains them before encountering `BufferClosed`.

This is a **specific close policy**, not an inherent requirement of every queue. Another application might cancel and discard all queued items on close; if so, document the data-loss implications clearly.

### 12.3. Producer–Consumer Running Across Threads

The snippet below shows a producer thread closing the buffer once finished sending. The consumer keeps reading until the queue is both closed **and** empty:

~~~python
from threading import Thread

shared = BlockingBuffer(3)
processed = []   # Only one consumer writes to this list here.

def producer():
    try:
        for number in range(10):
            shared.put(number)
    finally:
        shared.close()

def consumer():
    while True:
        try:
            item = shared.get()
        except BufferClosed:
            break
        processed.append(item)

sender = Thread(target=producer)
receiver = Thread(target=consumer)
receiver.start()
sender.start()
sender.join()
receiver.join()
assert processed == list(range(10))
~~~

With **one producer and one consumer**, successfully received items are retrieved in FIFO order, so `processed` holds `0` through `9` in order. With **multiple consumers**, processing start or **completion order** can differ from queue removal order, even though `get()` itself is serialized. If final output ordering matters, add a separate ordering or synchronization stage.

**Limitations:** This is an educational example lacking per-producer cancellation, process-wide failure handling, durable delivery guarantees, or strict thread fairness. In production systems, prefer established queue/streaming libraries with mature synchronization and observability unless custom primitives are truly needed.

## 13. Capacity Cannot Solve Long-Term Rate Mismatch

Let:

- \(\lambda\): average producer arrival rate (items/second).
- \(\mu\): average consumer completion rate (items/second).
- \(C\): buffer capacity in items.
- \(n_0\): initial item count.

If \(\lambda > \mu\) **sustained**, the backlog grows steadily. Under an approximately steady-rate model ignoring bursts, queue growth is roughly:

\[
\Delta n(t)\approx(\lambda-\mu)t.
\]

Time until full starting below capacity:

\[
t_{\text{full}}\approx
\frac{C-n_0}{\lambda-\mu},\qquad \lambda>\mu.
\]

**Example:** producer emits 80 items/sec, consumer processes 50 items/sec, queue starts empty, and C = 120. The net excess is 30 items/sec; under the continuous model, the queue fills in roughly **4 seconds**. Doubling capacity from 120 to 240 only postpones overload under the same conditions—it **does not fix a sustained rate mismatch**.

### 13.1. When Long-Term Rates Are Balanced

If long-term \(\lambda < \mu\), the queue can keep up on average yet still fill during **short traffic bursts**. Capacity C then absorbs transient spikes. Size C based on **arrival/service distributions**, not merely averages.

In stable systems, **Little's Law** relates average items in the system, throughput, and average sojourn time: \(L=\lambda W\), under appropriate steady-state assumptions. This is a tool for reasoning about latency, **not a guarantee that setting queue capacity equal to L will never fill**.

### 13.2. Options When Producers Are Sustainably Faster

If arrival rate persistently exceeds processing rate, a finite buffer must enforce at least one of:

1. **Slow down producers** (blocking, rate limiting, or backpressure).
2. **Reject part of the load** so producers/clients handle the response.
3. **Drop data** intentionally by priority or staleness.
4. **Scale consumer capacity**, optimize processing, or parallelize.
5. **Spill to durable storage** or a larger queuing tier, though even that layer has finite limits and requires rate management.

Increasing buffer size alone can never retain unbounded data in finite memory when arrival rate exceeds consumption rate forever.

## 14. Comparing Policies by System Requirements

| Criterion | Reject | Block | Overwrite oldest |
| --- | --- | --- | --- |
| Loses old queued items? | No | No, if operations proceed per contract | Yes when full |
| New item guaranteed immediate acceptance? | No | No; may wait | Yes if overwrite succeeds |
| Enqueue call duration when full | Returns fast | May block long or time out | Typically O(1) structural work |
| Applies direct backpressure? | Indirectly via feedback to caller | Yes, by waiting | No; typically favors newest data |
| Completeness of event stream | Depends on caller handling rejections | Preserved absent failures or drops elsewhere | Overwritten items are lost |
| Fits "latest data" use cases | May lose fresh samples if caller drops errors | Risks serving stale data | Typically suitable |
| Fits mandatory non-loss commands | Only if caller handles rejection safely | Better fit, though persistence/acks still needed | Unsuitable |
| Key metrics to monitor | Rejections, retries, client errors | Wait time, timeouts, queue depth | Overwrite count, sequence gaps |

**No column is universally "best" independent of the problem.** Real-time telemetry may prioritize **freshness**, while transactional commands require **completeness and accuracy**. Hybrid policies also exist: block briefly, then reject if still full; or evict only **low-priority items** rather than strictly oldest.

### 14.1. Drop-Newest vs. Drop-Oldest

When data shedding is permitted, distinguish:

- **Drop-newest:** reject/discard the newly arriving item, keeping older items. Queued data proceeds in order, missing newer events.
- **Drop-oldest:** evict the oldest unconsumed item to admit the newer one. Keeps a fresher window, sacrificing events that already waited longest.

If the producer is **not notified**, drop-newest becomes silent data loss; if notified, it behaves like **reject** at the buffer level while presenting a different external contract.

### 14.2. Priority Alone Does Not Solve Completeness

A **priority queue** or heap selects items by priority rather than strict FIFO. If capped at C items and dropping/rejecting lower-priority items when full, the system must specify its **eviction policy**, fairness, and risk of low-priority **starvation**. Switching from FIFO to a heap typically turns insertion/removal into O(log C) rather than simple O(1) ring updates.

## 15. Time, Space, and Practical Latency

In a circular-array model with proper synchronization and O(1) reference assignment/moves:

| Operation | Structural CPU time | Extra space per call | Notes |
| --- | --- | --- | --- |
| Check empty/full | O(1) | O(1) | Uses `size` and `capacity` |
| Insert when space available | O(1) | O(1) | Write at tail, increment size |
| Remove front element | O(1) | O(1) | Read at head, advance head |
| Reject when full | O(1) | O(1) | Leaves contents unchanged |
| Overwrite oldest when full | O(1) | O(1) | Replace head slot, advance head, size unchanged |
| Try-remove when empty | O(1) | O(1) | Return empty status/error |
| Block when full or empty | No O(1) bound on **wait time** | Depends on sync primitive | Can wait indefinitely |
| Iterate all n items | O(n) | O(1) if streaming per item | Snapshot requires O(n) extra space |
| Initialize C-slot array | O(C) if eagerly zeroed/filled | O(C) container space | Depends on runtime/allocator |

### 15.1. Wait Time Is Not Processing Time

An `enqueue` may take only O(1) CPU work to write a slot, yet if consumers take **5 seconds** to free a slot, actual producer latency is roughly 5 seconds plus overhead. Thus **O(1) queue operations do not guarantee O(1) latency** under a blocking policy.

Timeouts bound wait duration per contract and execution conditions, yet do not guarantee millisecond-exact return times: OS scheduling and lock contention still matter.

### 15.2. Bounded Queue Memory

If C slots store fixed `b`-byte values inline, the data slots consume **C × b bytes**, excluding metadata/allocator overhead. In Python, containers hold **object references**; bounding item count **does not bound the memory size of referenced objects**.

Strict RAM limits may enforce both **item count C** and **total payload bytes B**. Under multiple producers, checking both limits and updating byte counters must be synchronized within the same logical transaction.

### 15.3. Queue Depth Differs from In-Flight Work

A consumer can **pull an item out of the queue** and spend significant time processing it. That item no longer occupies a buffer slot, yet the work remains unfinished. For instance, five consumers actively processing five jobs while ten jobs sit in the queue means **15 unfinished jobs** even though queue depth is 10.

To cap **total backlog**, track **in-flight** work and acknowledgments as well. This connects directly to `task_done`/`join`, retries, and consumer failure handling.

## 16. Real-World Use Cases

### 16.1. Real-Time Camera Feeds

A camera produces frames faster than a UI can render them. Waiting on every frame can lag the display by seconds. When **the freshest image** matters most, **drop-oldest** or keeping just the latest few frames makes sense.

However, if frames must also be **recorded completely** for forensics, the storage stream needs a different contract—such as durable queuing or explicit dropped-frame reporting. The same data stream may require **two pipelines with distinct policies**.

### 16.2. Transactional Emails or Payments

Every request represents **distinct mandatory work**. Dropping an old request when the queue fills causes lost business actions. Usually **explicit reject**, **timeout blocking**, or handing off to a **durable queue with acknowledgments** is required.

If producers retry, guard against **duplicate requests**. "Not intentionally dropping due to full buffers" and "exactly-once processing" are independent requirements; an in-memory queue does not guarantee both by itself.

### 16.3. Recent Diagnostic Logs

A memory-constrained device wants to retain the **last 500 log lines**. `deque(maxlen=500)` is a compact fit. If you must know how many lines were lost, store sequence numbers and overwrite counters. Audit logs must never be overwritten silently.

### 16.4. Overloaded HTTP APIs

An API submits tasks to a bounded internal queue. When space exists, it acknowledges receipt with a tracking ID. When full, returning an **overload response** lets clients back off rather than holding connections open until resources exhaust.

If the API waits briefly before rejecting, wait duration must fit inside the **request latency budget** and abort on client cancellation. Queue policy must align with rate limiting, worker counts, and durability needs.

### 16.5. File-Reading Pipelines

A reader thread emits chunks; another thread encrypts and writes them. If **every chunk must be processed**, a blocking queue slows the reader when the writer falls behind.

On completion, the consumer must know the producer finished, and the producer must never hang permanently if the queue is full. **Close + drain** from Section 12 is one clean option. An **end-of-stream sentinel** can also be used, though pushing the sentinel into a full queue still requires proper blocking/cancellation handling.

## 17. Testing Bounded Buffer Behavior

A buffer's correctness must hold beyond the non-full regime:

| Test case | What to verify |
| --- | --- |
| Freshly created | `size=0`, empty, cannot retrieve items |
| Add exactly C items | `size=C`, FIFO preserved |
| Add (C+1)-th with reject | Returns FULL, queue unchanged |
| Add (C+1)-th with overwrite | Oldest evicted, size remains C |
| Drain completely | No missing or duplicate items under lossless policies |
| Wrap-around | FIFO intact even as head wraps past 0 |
| Capacity=1 | Insert, get, reject, overwrite all work |
| Capacity=0 | API rejects or documents specific policy |
| `None` or empty-string payload | Valid data never confused with missing item |
| Concurrent producers when full | Never exceeds C or corrupts data under races |
| Concurrent consumers when empty | Never delivers the same item to two threads |
| Close while producer blocked | Producer exits with CLOSED |
| Close while consumer blocked | Consumer wakes up |
| Close with remaining items | Drained or dropped strictly per contract |
| Timeout | Succeeds when opportunity opens; times out when expired |

### 17.1. Testing `BoundedRing`

~~~python
# Reject must not alter contents.
r = BoundedRing(1)
assert r.try_put(None)
before = r.snapshot()
assert not r.try_put("X")
assert r.snapshot() == before == [None]
assert r.get() is None

# Requires separate flag when valid old_value is None.
assert r.try_put(None)
overwritten, old = r.put_overwrite("Y")
assert overwritten is True
assert old is None
assert r.snapshot() == ["Y"]

# Test many wrap-around cycles of indices.
r = BoundedRing(3)
for round_id in range(50):
    values = [round_id * 3 + i for i in range(3)]
    for value in values:
        assert r.try_put(value)
    assert r.snapshot() == values
    assert [r.get() for _ in range(3)] == values
assert r.is_empty()

# Insert more than capacity in overwrite mode.
r = BoundedRing(2)
for value in "ABCDE":
    r.put_overwrite(value)
assert r.snapshot() == ["D", "E"]
assert r.overwrites == 3
~~~

### 17.2. Model-Based Testing

Use a small list as a **reference model**:

1. Generate random enqueue and dequeue operations.
2. Update the reference list with the exact same capacity C rules.
3. Run the matching operation on `BoundedRing`.
4. After **every step**, compare size, contents, FIFO order, return value, and success/failure status.

For overwrite mode, when the reference model is full, pop the front before appending the new item. Run enough cycles to wrap repeatedly rather than checking only at the end. In multi-threaded tests, deterministic schedules cannot be forced; instead verify invariants, absence of unintended drops/duplicates, and clean termination. Passing once does not prove race freedom.

### 17.3. Intentional Overload Testing

Simulate fast producers with slow consumers; abruptly stopped consumers; multiple producers waking when only one slot opens; closing the queue mid-wait; large payloads; and traffic bursts followed by recovery. These scenarios test **liveness, error signaling, shutdown behavior, and recovery**, not just basic FIFO ordering.

## 18. Mini Project: Sensor Event Buffer Supporting All Three Policies

**Context:** A gateway receives events shaped as **(sequence, timestamp, temperature)** and pushes them into a buffer of capacity C = 100. A consumer reads events to update a dashboard. The system must support:

- **Reject:** refuse the new event and return an error to the sending device.
- **Block:** wait up to a timeout, then report overload if still full.
- **Overwrite:** evict the oldest event, keeping up to the 100 latest events.

### 18.1. Designing an Explicit Interface

~~~text
offer(event, policy, timeout?)
    -> ACCEPTED
    -> REJECTED_FULL
    -> TIMED_OUT
    -> ACCEPTED_WITH_EVICTION(evicted_sequence)
    -> CLOSED

take(timeout?)
    -> EVENT
    -> TIMED_OUT
    -> CLOSED_AND_EMPTY
~~~

Represent states using **enums or structured result types**, never bare `None`; valid data may contain `None`. Also document **timeout units**, synchronization semantics, and whether acceptance implies durable persistence.

### 18.2. Invariants to Maintain

1. Buffered item count always stays between 0 and C.
2. Waiting elements are retrieved in FIFO order matching successful acceptance order.
3. Under reject, **never modify the queue** when returning FULL.
4. Under block, **never intentionally drop items** for lack of space; producers stop waiting after close.
5. Under overwrite, each admission while full **evicts exactly one oldest element**.
6. Remaining item sequences stay properly ordered, and eviction accurately reports the dropped sequence.
7. Closing the queue wakes waiting threads; neither side hangs forever due to missed signals.

### 18.3. Implementation Roadmap

**Step 1 — Single-threaded ring buffer:** use `BoundedRing` from Section 8 for reject and overwrite. Test `C = 1`, `C = 3`, and wrap-around before adding threads.

**Step 2 — Synchronization:** use a `Condition` or standard synchronized queue so condition checks and updates execute as one atomic logical step across threads.

**Step 3 — Bounded waiting:** compute deadlines against a **monotonic clock** (`monotonic()`) so spurious wakeups don't reset the timeout budget.

**Step 4 — Metrics:** track accepted, rejected, timed out, and overwritten counts; current queue depth, **high-water mark**, and cumulative producer wait time.

**Step 5 — Load tests:** pause and resume the consumer. Observe which items survive and recovery speed under each policy.

**Step 6 — Critical reflection:** explain why a "keep latest data" buffer works for live temperature charts yet would be completely wrong for **fire alarms** that must be persisted and acknowledged.

### 18.4. Completion Criteria

The implementation meets requirements when code enforces capacity C, preserves FIFO among non-evicted items, accurately reports every policy outcome, never deadlocks on close or timeout, includes concurrency tests, and articulates the **memory – latency – data-loss** trade-off.

## 19. Practice Exercises with Hints

### Exercise 1 — Simulating All Three Policies

A queue with C = 2 initially holds [A, B]. A producer attempts to add C while no consumer pulls anything. Write the resulting state and outcome under **reject**, **block**, and **overwrite-oldest**.

**Hint:** Reject keeps [A, B] and reports FULL; block keeps [A, B] while the producer waits; overwrite becomes [B, C], dropping A.

### Exercise 2 — Consumer Removal vs. Overwrite

Queue C = 2 holds [A, B]. The consumer removes A, then the producer adds C. Compare this with the producer overwriting A with C when full. Why are the final queues identical yet the business meaning different?

**Hint:** Both end with [B, C]. In the first case, A was delivered to the consumer; in overwrite mode, A was dropped unconsumed.

### Exercise 3 — Circular Indexing

A ring of C = 5 has head = 4, size = 3. Identify the slots of the three logical elements and the next write index.

**Hint:** Slots 4, 0, 1; `tail = (4 + 3) mod 5 = 2`.

### Exercise 4 — Full or Empty?

A ring buffer has head = tail = 3. Can you conclude the queue is empty? If `size` is tracked, which two values distinguish empty from full?

**Hint:** You cannot conclude from `head = tail` alone. `size = 0` is empty; `size = C` is full.

### Exercise 5 — Why Use `while` When Waiting?

Two producers are waiting on a full queue. A consumer takes one item and sends a signal. Why can't both producers assume they can insert safely?

**Hint:** Only one slot opened. Once one producer inserts, the second must re-check the condition. Spurious wakeups also require re-checking.

### Exercise 6 — Timeout Is Not Delivery Confirmation

A producer calls `put` with a 200 ms timeout on a full queue; no consumer pulls during that window. What must the call return, and may the caller assume the item was enqueued?

**Hint:** Report timeout/Full per API. The caller must not assume enqueue succeeded.

### Exercise 7 — Estimating Time to Full

A producer emits 120 events/sec and a consumer handles 90 events/sec. An empty queue has capacity 300. Under a steady-rate model, how long until full? Does raising capacity to 600 eliminate the mismatch?

**Hint:** Net surplus is 30 events/sec, giving roughly 10 and 20 seconds respectively; the rate mismatch persists.

### Exercise 8 — Choosing a Policy

App A needs the 100 latest log lines. App B accepts payment requests and must report overload clearly. App C processes file chunks, cannot drop chunks, and can slow down the producer. Pick a policy and Python API for each.

**Hint:** A fits `deque(maxlen=100)`; B needs explicit reject or durable storage; C fits `queue.Queue(maxsize=C)` with blocking/timeout `put`.

### Exercise 9 — Detecting Overwritten Gaps

An overwrite buffer C = 3 holds events with sequences 10, 11, 12. Events 13 and 14 arrive while full. Which sequences remain? How can consumers detect lost sequences?

**Hint:** 12, 13, 14 remain; use sequence numbers, gap detection, and overwrite counters.

### Exercise 10 — Empty Queue, Unfinished Work

A consumer just pulled a long-running job; the queue is currently empty. Can the system conclude no work remains in progress?

**Hint:** No. Track **in-flight work** or outstanding tasks, not just queue depth.

### Exercise 11 — Closing While Threads Wait

A producer is blocked on a full queue. Another task calls `close`. Why can setting a `closed` flag without signaling leave the producer stuck? State the proper sequence.

**Hint:** Set the flag under the lock then notify waiting threads. After reacquiring the lock, the producer must check `closed` before attempting to write.

### Exercise 12 — Randomized Model Testing

Write a list-based reference model and generate 1,000 random `put/get` operations on `BoundedRing` for capacities 1, 2, and 7. Compare after **every step**, not just at the end.

**Hint:** Verify size, snapshot, reject/overwrite outputs, FIFO ordering, and repeated wrap-arounds.

## 20. Selection Checklist and Summary

Before deploying a bounded buffer, ask:

1. **Capacity:** Is C counted in items, bytes, or both? Are inputs validated?
2. **Data semantics:** Is dropping items allowed? Is completeness or freshness required?
3. **When full:** Reject, block, or overwrite? How do callers learn about failures or losses?
4. **Ordering:** Is FIFO guaranteed for retained items? Can multiple consumers finish out of order?
5. **Latency:** Are timeouts and request latency budgets configured?
6. **Synchronization:** Are condition checks and mutations protected together properly?
7. **Closing:** Do blocked producers and consumers wake up and exit cleanly?
8. **In-flight work:** Are in-flight tracking, acknowledgments, retries, and deduplication needed?
9. **Observability:** Are rejections, timeouts, overwrites, queue depth, high-water mark, and wait times tracked?
10. **Complexity:** Have you separated O(1) structural work from potentially long wait times?
11. **Throughput:** Do producer and consumer have a sustained mismatch or just bursts? Is capacity sized for real load?
12. **Testing:** Have empty, full, C=1, wrap-around, blocking, close, and concurrent mutations been tested?

**Conclusion:** A **bounded queue or deque** keeps structural memory within a finite limit, yet **does not solve overload by itself**. **Reject** preserves old data and reports refusal; **block** applies backpressure at the cost of latency; **overwrite** keeps fresher data by dropping unconsumed older items. With a **ring buffer**, insertions, removals, and full handling take O(1) structural work in fixed slots; requirements for **synchronization, timeouts, shutdown, loss observability, and durability** must still be designed explicitly. Choose based on your application's **data completeness, freshness needs, memory bounds, and consumption capacity**.
