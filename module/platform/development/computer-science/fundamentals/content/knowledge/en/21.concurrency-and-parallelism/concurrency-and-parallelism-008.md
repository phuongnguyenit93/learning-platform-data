# Immutability, Ownership, and Message Passing to Reduce Sharing

> **Chapter:** Concurrency and Parallelism  
> **Course:** COMPUTER_SCIENCE_FUNDAMENTALS — building computer science foundations through computational thinking, data representation, logic, algorithms, data structures, and complexity; connected to how programs operate across operating systems, networks, databases, and real-world systems.

An e-commerce system has two tasks updating inventory concurrently. Each task reads that **10 items** remain, then subtracts 2 and 3 respectively. If both write back results computed from the **stale value**, the final stock may end up **8 or 7** instead of **5**. Each task computes correctly in isolation, yet the overall program fails because **mutable state is shared without coordination**.

Three design approaches help reduce this class of bugs:

1. **Immutable data:** shared data is never modified in place; any change produces a **new value or version**.
2. **Ownership:** makes explicit **who is allowed to mutate** an object and when that right is transferred or borrowed.
3. **Message passing:** tasks communicate by **sending requests and receiving replies**, instead of reading and writing the same shared data structure directly.

These three ideas **complement one another without being identical**. Immutability alone does not make multi-step operations atomic; ownership does not automatically enforce business ordering; message passing does not guarantee once-only delivery. Applied judiciously, however, they shrink **the surface area for contention** and make programs easier to reason about, test, and scale.

After this lesson, you will be able to:

- Distinguish **concurrency** from **parallelism**, as well as shared state vs. transferred data.
- Explain **race conditions**, **data races**, **aliasing**, and lost updates in read–modify–write sequences.
- Distinguish true immutability from **merely avoiding variable reassignment**, as well as shallow vs. deep immutability.
- Understand **snapshots**, **copy-on-write**, **structural sharing**, and their memory and latency trade-offs.
- Reason about **exclusive ownership, shared read borrows, exclusive write borrows, and ownership transfer**, avoiding uncoordinated concurrent mutable aliasing.
- Design **single-writer**, actor, queue, and channel architectures.
- Analyze **ordering, backpressure, delivery failures, cancellation, shutdown, and consistency** in message-passing systems.
- Compare these approaches with **locks, atomic operations, thread-safe collections, and transactions**.
- Write Python examples and read basic Rust examples conceptually without tying principles to one language.
- Connect these principles to **CPU/OS behavior, servers, databases, and distributed systems**.

## 1. Concurrency, Parallelism, and Shared State

**Concurrency** is the ability of multiple tasks to make progress over the same time period, potentially **interleaved** on a single CPU core. **Parallelism** is when multiple tasks genuinely execute **at the same time**, such as across multiple cores.

~~~text
Concurrency via interleaving:
Time ──────────────────────────────────────────>
CPU:       [A1][B1][A2][B2][A3][B3]

Parallelism across two cores:
Core 1:    [A1][A2][A3][A4]
Core 2:    [B1][B2][B3][B4]
~~~

Concurrency bugs do not require multi-core CPUs. Simply having task A **pause** after reading state, task B update state, and A resume with **stale data** already yields wrong results.

### 1.1. A Lost Update Example

Suppose two tasks increment `counter` starting from 0, conceptually executing:

~~~text
old = counter
new = old + 1
counter = new
~~~

One possible interleaving:

| Step | Task A | Task B | Shared Counter |
|---:|---|---|---:|
| 0 | — | — | 0 |
| 1 | Read `old_A = 0` | — | 0 |
| 2 | — | Read `old_B = 0` | 0 |
| 3 | Compute `new_A = 1` | — | 0 |
| 4 | — | Compute `new_B = 1` | 0 |
| 5 | Write `counter = 1` | — | 1 |
| 6 | — | Write `counter = 1` | **1** |

The intended result is **2**, yet the final value is **1**: one increment is lost. Even if each individual assignment executes atomically at the machine level within some scope, **the read–compute–write sequence is not atomic**.

### 1.2. Data Race vs. Race Condition

- A **data race** (under a specific language's memory model) is conflicting concurrent accesses to the same memory location by multiple threads, at least one being a write, without required synchronization. Languages like C/C++ define data races on ordinary memory as **undefined behavior**.
- A **race condition** is a bug or sensitivity to **event timing/ordering** that can arise **even when every individual memory access is safely synchronized**.

Logic example:

~~~text
A: reads "stock = 10" under lock, then releases lock
B: reads "stock = 10" under lock, then releases lock
A: writes "stock = 8" under lock
B: writes "stock = 7" under lock
~~~

There may be no low-level data race if each lock acquisition is valid, yet there is still a **transaction-level lost update** because **read–check–write is not protected as one atomic business unit**.

### 1.3. Why Does "Sharing" Make Reasoning Harder?

When a function operates strictly on **its own local data**, output follows deterministically from input. When multiple tasks hold **references to the same mutable object**, a function's behavior also depends on:

- Who else can mutate the object while the function runs?
- Is appropriate synchronization or transaction isolation present?
- Is read–write ordering specified?
- Has the other thread published its changes visibly to this thread?
- On error, who is responsible for restoring state?

This lesson's three core strategies share a common goal: **reduce the number of tasks permitted to mutate the same state and formalize interaction protocols**.

## 2. Aliasing: Multiple Names Referencing One Object

**Aliasing** occurs when two or more references or variable names point to the same state. Aliasing is not inherently bad; trouble arises when the target object is **mutable** and multiple parties assume exclusive ability to modify it.

### 2.1. Aliasing Example in Python

~~~python
items = ["a", "b"]
left = items
right = items

left.append("c")

assert right == ["a", "b", "c"]
assert left is right
~~~

`left` and `right` are not **two independent lists**. They are two names referencing **one list object**.

### 2.2. Shallow Copy May Leave Nested Aliases Intact

~~~python
original = {"tags": ["new"]}
copied = original.copy()

copied["tags"].append("sale")

assert original["tags"] == ["new", "sale"]
assert copied is not original
assert copied["tags"] is original["tags"]
~~~

The two dicts are distinct objects, yet **the inner list remains shared**. Handing `copied` to another thread assuming independence still leaves nested mutable sharing.

### 2.3. Aliasing Is Not "Always Dangerous"

If every party only **reads an immutable value**, aliasing can be completely appropriate:

~~~python
settings = ("en", 10, True)
reader_a = settings
reader_b = settings
~~~

This tuple holds simple immutable values, so sharing references across readers avoids write conflicts on its fields. The key requirement is that **all state a reader depends on must remain unchanged during reads under the program's contract**.

## 3. What Is Immutable Data?

An **immutable value** cannot have its contents modified after creation through its **defined interface and model**. Whenever a change is needed, you construct a **new value**:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class Position:
    x: int
    y: int

p1 = Position(2, 3)
p2 = Position(p1.x + 1, p1.y)

assert p1 == Position(2, 3)
assert p2 == Position(3, 3)
~~~

Rather than mutating `p1.x`, we create `p2`. Readers holding `p1` continue observing the **old coordinates**.

### 3.1. Not Reassigning Variables Differs from Object Immutability

Example:

~~~python
numbers = [1, 2]
alias = numbers
numbers = [7, 8]

assert alias == [1, 2]
~~~

Assigning `numbers = [7, 8]` rebinds `numbers` to a **new list**; it does not make the old list immutable. The list referenced by `alias` remains mutable:

~~~python
alias.append(3)
assert alias == [1, 2, 3]
~~~

Thus **never reassigning a variable** (a coding style) and **an object being unmodifiable through any valid alias** are distinct concepts.

### 3.2. Shallow vs. Deep Immutability

A Python `tuple` disallows replacing slots at tuple positions, yet it can still hold **mutable elements**:

~~~python
record = ("alice", ["read"])
record[1].append("write")

assert record[1] == ["read", "write"]
~~~

The tuple itself **did not replace slots**; the nested list **was mutated**. That is the limitation of "shallow immutability" when inner components remain mutable.

Similarly, `@dataclass(frozen=True)` prevents **ordinary attribute reassignment**, yet does not freeze lists/dicts stored in fields:

~~~python
@dataclass(frozen=True)
class Report:
    tags: list[str]

report = Report(["draft"])
report.tags.append("approved")   # list is still mutable
~~~

To ensure a shared object cannot be mutated via ordinary paths, make **all nested fields immutable too** (e.g., `tuple[str, ...]` instead of `list`); never treat `frozen=True` as a deep memory-safety or cross-thread safety guarantee by itself.

### 3.3. Common Immutable Structures

| Language / Tool | Examples | Key caveat |
|---|---|---|
| Python | `int`, `str`, `bytes`, `tuple`, `frozenset` | Tuples can hold references to mutable elements |
| Java | `String`, immutable collection wrappers | `final` on a reference variable does not freeze a mutable object |
| JavaScript | primitives, `Object.freeze` | `Object.freeze` is typically **shallow**, and some objects hold internal state |
| Rust | Values unmodifiable through normal shared references | Consider **interior mutability** and `Send`/`Sync` rules |
| Functional languages | Persistent lists/maps | "Persistent" means preserving old versions, not persisting to disk |

"Immutable" always requires specifying a **scope**: interface immutability, deep immutability, immutability while readers exist, or language-enforced immutability?

## 4. Why Immutability Reduces Synchronization Overhead

Suppose three threads read configuration concurrently:

~~~text
       +--> Reader A
Config +--> Reader B
       +--> Reader C
~~~

If configuration **is never modified in place**, readers can inspect the same version without contending on a **write lock protecting read fields**. Updates construct `ConfigV2` and publish it **safely** so subsequent readers see the new version.

~~~text
Before:
  current ───────> ConfigV1
                     ↑ ↑ ↑
                    A  B  C

Writer prepares:
  ConfigV2 (unpublished)

After safe publication:
  current ───────> ConfigV2
  Old readers may continue using ConfigV1
~~~

### 4.1. Snapshots and Single-Read Consistency

A function receiving **an immutable snapshot** of configuration can run multiple checks against **the same version**:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class Config:
    max_items: int
    allow_guests: bool
    version: int

def accept_request(config: Config, guest: bool, count: int) -> bool:
    if guest and not config.allow_guests:
        return False
    return count <= config.max_items
~~~

If a caller passes `Config(version=5)` and no one mutates that object, the function cannot observe **half v5 and half v6**.

### 4.2. Publishing a Snapshot Still Needs Synchronization

**Immutability alone does not solve safely publishing a new reference across threads.** Languages with strict memory models may require **atomic publication, happens-before edges, locks, channels, or equivalent synchronization** so readers observe a fully initialized object.

Even in Python, "replacing `current_config` with a new object" should not be assumed **portable and race-free across all interpreters and thread models** merely because the dataclass is frozen. Use a lock or explicit synchronization primitive to **publish snapshots**.

### 4.3. Benefits and Costs

| Benefit | Cost / Limitation |
|---|---|
| Readers face far less lock contention | Must construct new versions on change |
| Easy to maintain consistent operation snapshots | Old versions may retain memory longer |
| Convenient rollback and version comparison | Needs version cleanup / GC policy |
| Reduces uncontrolled mutable aliasing | Deep copying large structures costs time/RAM |
| Fits pure functions and message payloads | Publication synchronization and business ordering still required |

**The goal is not eradicating all mutable state**; many systems need local mutability for performance. The practical aim is **confining where mutation is allowed**, while handing stable data everywhere else.

## 5. Copy-on-Write and Structural Sharing

Modifying an immutable structure does not always require **copying everything**. Two common techniques:

### 5.1. Copy-on-Write

**Copy-on-write (COW)** shares data until one party writes; at that point only the necessary portion is **copied** so older versions stay intact.

~~~text
Before:
  A ─┐
     ├──> [block X]  (shared)
  B ─┘

A writes:
  A ───> [block X']  (private modified copy)
  B ───> [block X]   (retains original)
~~~

COW appears across virtual memory, filesystem snapshots, runtimes, and data structures. Yet "copy-on-write" is not one single mechanism: the **copy unit** may be a memory page, tree node, buffer, or object.

### 5.2. Structural Sharing

In an immutable tree, replacing a leaf can rebuild just **the nodes along the root-to-leaf path**, sharing unchanged subtrees:

~~~text
Version V1:                 Version V2:
        Root A                      Root A'
       /      \                    /       \
    Left B    Right C          Left B'    Right C ─┐
    /   \      /   \           /    \      /   \   |
   x     y    u     v         x      y'   u     v  |
                                               (shared subtree)
~~~

This is the principle of **persistent data structures** in the sense of **retaining old versions after updates**, not "persisted on disk." Balanced trees or tries can drastically reduce copying compared with full array clones.

### 5.3. Complexity and Trade-Offs

For a balanced tree of \(n\) elements with height \(\Theta(\log n)\), an update can allocate \(\Theta(\log n)\) new nodes and reuse the rest **when the structure supports it**, whereas copying an \(n\)-element flat array takes \(\Theta(n)\) element copies.

However:

- Tree traversals have different cache locality than contiguous arrays.
- Many small node objects add memory overhead and GC/refcount work.
- Keeping older versions pins nodes from reclamation.
- Purpose-built structures are needed; Python's `list.copy()` does not turn a list into a persistent vector.

### 5.4. COW Does Not Automatically Prevent Business Lost Updates

Two tasks both reading snapshot `version=5`, producing separate new trees, and racing to publish `version=6` still suffer a **lost update** if one overwrites the other. COW solves **keeping old versions intact**, not **arbitrating concurrent updates**.

Preventing lost updates still requires **a single writer, versioned compare-and-swap, transactions, or merge logic** depending on the domain.

## 6. A Simple Model: Versioned State

Consider inventory state:

~~~python
from dataclasses import dataclass, replace

@dataclass(frozen=True)
class Inventory:
    remaining: int
    version: int

def reserve(snapshot: Inventory, amount: int) -> Inventory | None:
    if amount < 0:
        raise ValueError("amount must be non-negative")
    if snapshot.remaining < amount:
        return None
    return replace(
        snapshot,
        remaining=snapshot.remaining - amount,
        version=snapshot.version + 1,
    )

v1 = Inventory(10, 1)
v2 = reserve(v1, 3)
assert v2 == Inventory(7, 2)
assert v1 == Inventory(10, 1)
~~~

`reserve` behaves like a **pure function**: given the same valid snapshot and amount, it returns the same result without mutating the snapshot, making it easy to unit-test.

### 6.1. Concurrent Updates Still Conflict

~~~text
Worker A reads v1=(remaining=10, version=1)
Worker B reads v1=(remaining=10, version=1)
A computes A'=(remaining=8, version=2)
B computes B'=(remaining=7, version=2)
~~~

Storing `A'` and then overwriting with `B'` loses A's order. **Producing a new snapshot does not equal committing safely.** A coordinator must decide which version is accepted.

### 6.2. Optimistic Updates with Compare-and-Swap

Conceptual strategy:

~~~text
expected = 1
new = (remaining=7, version=2)

COMMIT new ONLY IF current version still equals expected.
If current version changed:
    do not overwrite
    re-read latest state and re-evaluate request
~~~

In a transactional DB, this maps to a **version-conditioned update** where the caller checks affected row counts. In memory, use atomic CAS or locks. Never perform "read version in one operation, write in a separate unsynchronized operation" and call it CAS.

### 6.3. What Does Single-Writer Simplify?

If **only one task owns the right to update inventory**, reservation requests are sent **to that task**. It processes each request sequentially in a chosen order against current state and replies. Callers never mutate `remaining` directly.

That bridges **immutability**, **ownership**, and **message passing**.

## 7. Ownership: Who Has the Right to Mutate State?

**Ownership** expresses **responsibility and access authority**: one component owns a resource/state and governs who may read, mutate, or transfer it.

In software architecture:

~~~text
         [Owner]
           |
           +----> decides state transitions
           |
           +----> publishes immutable snapshots to readers
           |
           +----> handles requests from other tasks
~~~

This model does not require a compile-time ownership checker. You can enforce **owner conventions** via actors, module encapsulation, thread confinement, or APIs that never expose mutable references.

### 7.1. Ownership Is Not Permanently Tied to the Creator

One task may allocate a buffer and then **transfer ownership** to another task. After transfer, the former owner **stops mutating the buffer** by protocol even though it created the object.

~~~text
Producer creates Buffer X
     |
     v
Sends X via queue (ownership transfer by contract)
     |
     +-- Producer never touches X again
     |
     v
Consumer receives X and becomes owner of the mutable data
~~~

In plain Python, putting a list into a queue only **passes a reference**, without revoking the producer's access. Hence "ownership transfer" there relies on **discipline**, unless the language/runtime enforces stronger rules.

### 7.2. Shared Read Borrows vs. Exclusive Write Borrows

Core principle of a borrowing discipline:

- Multiple **readers** may access a stable value concurrently.
- At most **one exclusive writer** exists while state is being mutated.
- Readers and writers do not perform uncoordinated conflicting accesses simultaneously.

~~~text
Read mode:
  Reader A ─┐
  Reader B ─┼──> Data (no writes)
  Reader C ─┘

Write mode:
  Writer X ─────> Data (exclusive mutation right)
  Other readers barred from conflicting access by contract
~~~

This is the core **mutable-state protection principle**. Languages like Rust encode much of this into the **type system and borrow checker**; other languages use locks or runtime protocols.

## 8. Ownership and Borrowing in Rust Conceptually

Rust is known for enforcing **ownership and borrowing** at compile time. To learn the design principles, distinguish **general rules** from **example details**.

### 8.1. Ownership Transfer (*Move*)

~~~rust
fn consume(text: String) {
    println!("{text}");
}

fn main() {
    let message = String::from("ready");
    consume(message);
    // message cannot be used here: ownership has moved.
}
~~~

`String` owns heap-allocated string data. Passing `message` by value moves ownership into `consume`, preventing the caller from using `message` as owner afterward.

**Do not assume every Rust type moves identically**: `Copy` types like primitive integers can be copied by value. Nor does ownership transfer necessarily **copy all string bytes** on the CPU; it is a semantic resource-management rule that often only copies small metadata/handles.

### 8.2. Shared Borrow (`&T`)

~~~rust
fn length_of(text: &str) -> usize {
    text.len()
}

fn main() {
    let message = String::from("abc");
    let n = length_of(&message);
    println!("{n}");  // 3 bytes for ASCII content
    println!("{message}");
}
~~~

`&str` lets the function read the string **without taking ownership of `String`**. Afterward, `message` still belongs to the caller. Note that Rust's `len()` returns **UTF-8 byte length**, not general Unicode scalar/character count; ASCII makes the example straightforward.

### 8.3. Mutable Borrow (`&mut T`)

~~~rust
fn append_exclamation(text: &mut String) {
    text.push('!');
}

fn main() {
    let mut message = String::from("hello");
    append_exclamation(&mut message);
    assert_eq!(message, "hello!");
}
~~~

`&mut String` grants exclusive mutation access over the borrow's lifetime. The borrow checker rules out many cases of **simultaneously holding an active mutable borrow alongside conflicting aliases** in safe code.

### 8.4. Conflicting Borrow Example

The following **intentionally fails to compile**:

~~~rust
fn main() {
    let mut data = vec![1, 2];
    let first = &data[0];
    data.push(3);             // May reallocate vector storage.
    println!("{first}");      // Shared borrow is still used here.
}
~~~

Idea: if `push` reallocates the vector's buffer, `first` would dangle in languages lacking lifetime checks. Rust rejects mutations that could invalidate active borrows under its rules.

### 8.5. Rust Does Not Mean "Zero Mutable State"

Rust supports:

- Mutable state under **exclusive access**.
- Cross-thread synchronization via `Mutex`, `RwLock`, atomics, and channels.
- **Interior mutability** primitives such as `Cell` or `RefCell` where appropriate.

Rust also has `unsafe` blocks and APIs with usage preconditions. **Ownership and borrow checking eliminate one class of memory/data-race bugs**, without proving every concurrent algorithm correct: **deadlocks, event-ordering bugs, flawed cancellation, and protocol errors** can still happen.

### 8.6. `Send` and `Sync`

Two marker traits central to cross-thread sharing in Rust:

- **`Send`**: values of this type may have **ownership transferred** across threads under type-system rules.
- **`Sync`**: shared references `&T` may be **shared across threads** safely under type-system rules.

A type not being `Sync` does not mean it cannot be moved to another thread; it specifies **whether shared references can cross threads** safely. Interior-mutable types may require extra synchronization.

## 9. Thread Confinement: Keeping Mutable State in One Place

**Thread confinement** restricts mutable state access/writes to **a single designated thread or executor**. Other tasks send requests to that owner instead of mutating directly.

~~~text
Worker A ── request ─┐
Worker B ── request ─┼──> [Owner thread]
Worker C ── request ─┘         |
                              +──> mutable state
                              |
                              +──> responses
~~~

Advantages:

- Code inside the owner handles state **sequentially**.
- Callers avoid wrapping **every access** in coarse locks.
- Messages represent explicit business actions, easing logging and testing.

Limitations:

- The owner can become a **bottleneck**.
- Requests must traverse a queue under an explicit protocol.
- A stalled or dead owner blocks callers.
- Callbacks, `await` points, or leaked mutable references can violate the "single writer" assumption.

### 9.1. Ownership per Object, Key, or Partition

A system need not rely on **one global owner**. It can shard state:

~~~text
Account 101 ──> Owner/Shard 1
Account 102 ──> Owner/Shard 2
Account 103 ──> Owner/Shard 3
~~~

Each owner mutates only **its assigned keys**. Independent keys run in parallel; operations spanning **multiple keys** need a dedicated protocol to preserve consistency.

### 9.2. Verifying a Single-Writer Claim

Before claiming an object has a single writer, verify:

1. **Owner boundary:** one thread, process, actor, partition, or node?
2. **All write paths:** are there callbacks, side APIs, cleanup jobs, or direct DB writes bypassing the owner?
3. **Owner handoff:** who writes before vs. after transfer?
4. **Failure recovery:** how is an owner restarted without creating two active writers simultaneously?

A comment saying `# only this worker writes` does not make an architecture single-writer if other modules retain mutable references.

## 10. Message Passing: Communicating Rather Than Touching Shared Objects

**Message passing** structures programs as tasks with private state communicating via **messages**.

~~~text
Client A ── Reserve(item=42, n=2) ─┐
                                  ├──> Inventory owner
Client B ── Query(item=42) ───────┘          |
                                              v
                                         Inventory state
                                              |
             ┌────────────────────────────────┘
             v
    Result(accepted=True, remaining=8)
~~~

Messages can travel over:

- **In-process queues** between threads.
- **Channels** between tasks/threads.
- **Pipes/sockets** between processes.
- **Message brokers** between services or hosts.

The architectural pattern is similar—**callers hand requests to a receiver**—while guarantees around **copying, ownership, ordering, latency, faults, and durability** vary widely by medium.

### 10.1. Sending an Object Does Not Automatically Copy It

In multi-threaded Python:

~~~python
from queue import Queue

messages = Queue()
payload = {"items": [1, 2]}
messages.put(payload)

# payload still exists in sender and remains mutable.
payload["items"].append(3)
~~~

Whether the consumer sees `[1, 2]` or `[1, 2, 3]` depends on timing. **`Queue` synchronizes passing the reference**, without freezing **the entire object graph inside the message**.

### 10.2. Avoid Sharing via Immutable Payloads

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class Reserve:
    sku: str
    quantity: int
    request_id: str

request = Reserve("item-42", 2, "req-001")
messages.put(request)
~~~

When all fields are truly immutable values, the caller cannot accidentally mutate the message through ordinary interfaces while the consumer processes it.

### 10.3. Message Passing Does Not Eliminate Mutable State

An actor or owner still commonly keeps a mutable `dict`, `list`, map, or table **internally**:

~~~text
Outside actor: messages only.
Inside actor: mutable inventory map with one designated writer.
~~~

Hence the accurate statement is **reducing mutable sharing across boundaries**, not "message-passing systems contain zero mutation."

### 10.4. Message Direction Matters

Three common message types:

- **Command:** "do this action" (`Reserve`, `Cancel`).
- **Query:** "return current state" (`GetStock`).
- **Event:** "this already happened" (`StockReserved`).

Never conflate a **request** and a **completion event** under one name, because they carry different semantics. `ReserveRequested` does not mean stock was actually decremented.

## 11. What Do Queues and Channels Guarantee?

A properly built concurrent queue guarantees safe coordination of its own **enqueue/dequeue** operations. It does not automatically decide:

- Will the sender mutate the message payload after enqueue?
- Are multiple consumers racing to process items?
- What order is established between two concurrent producers?
- When the queue is full, does the caller block, fail, or drop?
- If a consumer crashes, is an in-flight message lost?
- Will a message be processed **exactly once**?

### 11.1. FIFO Within a Queue

A FIFO queue releases messages in the **order they were accepted into the queue**. With two concurrent producers, order between `A1` and `B1` depends on arrival timing:

~~~text
Producer A: A1 ---- A2
Producer B: --- B1 ---- B2

Queue may receive: A1, B1, A2, B2
or:                B1, A1, B2, A2
... depending on enqueue timing.
~~~

With **one sequential consumer**, FIFO dequeue leads to FIFO processing order. With **multiple consumers**, a message dequeued later can **finish before** an earlier one.

### 11.2. A Message Is Not a Business Transaction

Putting a message into an **in-memory queue** does not make it **survive a process crash**. Networked durable queues rely on logs, acknowledgements, replication, and redelivery contracts.

Distinguish the stages:

~~~text
Caller sends → queue accepts → consumer receives
     → consumer processes → state updated
     → consumer replies → caller receives reply
~~~

Failures or timeouts can occur at every stage. "Sent" does not automatically mean "business change committed."

### 11.3. Synchronous vs. Buffered Channels

Two channel styles:

| Type | Behavior | Typical effect |
|---|---|---|
| **Synchronous / rendezvous** | Send completes only when receiver is ready under the protocol | Pace-couples producer and consumer |
| **Buffered channel** | Holds up to a bounded number of queued messages | Absorbs temporary rate mismatches within buffer size |

An unbounded buffer prevents producers from waiting conceptually, yet physical RAM is finite. If producers outpace consumers persistently, queues grow until **memory runs out**.

## 12. Backpressure: Bounding Queue Growth

**Backpressure** signals or forces producers to **slow down, wait, reject, or shed load** when consumers fall behind.

Suppose arrival rate is \(\lambda\) messages/sec and processing rate is \(\mu\) messages/sec. If \(\lambda > \mu\) over an interval, an unbounded queue grows on average by:

\[
\Delta Q \approx (\lambda-\mu)\,\Delta t
\]

in a simplified deterministic model ignoring variance and caps.

For example, \(\lambda=800\) req/sec and \(\mu=500\) req/sec over 10 seconds:

\[
\Delta Q\approx(800-500)\times10=3000\text{ requests}.
\]

If each message retains references to 200 KiB before release, payload memory alone becomes substantial; exact totals depend on copying/sharing and object lifetimes.

### 12.1. Bounded Queues

In Python:

~~~python
from queue import Queue, Full

requests = Queue(maxsize=100)

def submit(message) -> bool:
    try:
        requests.put(message, block=False)
    except Full:
        return False
    return True
~~~

When full, this API returns `False` so the caller decides whether to **retry, shed load, report busy, or throttle**. Never treat rejected work as "successfully processed." To wait briefly, use `put(timeout=...)` according to contract.

### 12.2. Does Adding Consumers Always Help?

Adding consumers raises throughput if work **splits independently** and spare CPU/I/O exists. If all consumers funnel into **one global lock or one single-writer database row**, the bottleneck remains, and more consumers can increase **wait time and contention**.

### 12.3. Little's Law as a Sanity Check

For a stable system under consistent measurement boundaries, **Little's Law** states:

\[
L=\lambda W,
\]

where \(L\) is average items in the system, \(\lambda\) is average throughput, and \(W\) is average time in the system. Use it to reason about **queued work**, ensuring well-defined boundaries and steady-state averages rather than extrapolating from a 1-second burst spike.

## 13. The Actor Model: One State Owner Receiving Messages

In the **actor model**, each actor is an entity that:

1. Has an **identity** or mailbox address.
2. Encapsulates **private internal state**.
3. Receives and processes messages.
4. Can send messages to other actors or spawn new actors per the runtime.

~~~text
                 +----------------+
  Reserve  ----->| InventoryActor |
  Query    ----->| state: stock=10|
                 | mailbox        |
                 +--------+-------+
                          |
                accepted / rejected
                          v
                      Caller
~~~

The **single-writer principle** lives at the actor boundary: outsiders never mutate `stock` directly; they send **requests**.

### 13.1. Message Handling as a State Transition

Let `S` be state and `M` be message:

\[
(S',\ Result)=\operatorname{handle}(S,M).
\]

With `Reserve(quantity=3)` and `S.remaining=10`:

\[
\operatorname{handle}((10),Reserve(3))=((7),Accepted).
\]

The actor enforces that this step follows its **single-message handling protocol**, preventing callers from mutating `remaining` stale-read style.

### 13.2. An Actor Does Not Mean One Dedicated OS Thread

Actor runtimes often multiplex **many actors onto a small thread pool**, an event loop, or distributed workers. Never assume "one actor = one OS thread" or "every actor always runs in parallel."

### 13.3. Reentrancy: Can an Actor Interleave?

Some async/actor runtimes allow a handler to **`await`** and process another message before resuming the first handler. Then assuming "state read before `await` stays identical afterward" breaks even with zero parallel OS threads.

Therefore clarify your **actor execution model**: do handlers run to completion atomically between messages, or can they reenter? A safe rule is **never carry stale pre-`await` decisions into a commit without revalidating** when business rules require serialization.

### 13.4. Actors Do Not Eliminate Multi-Actor Coordination

"Transfer money from account A to B" touches **two owners**. Assigning one actor per account protects local state yet **does not automatically make two-actor transfers atomic**. You still need multi-step protocols, transactions, reservations/escrow, compensation, or a higher-level coordinator.

## 14. Python: One Thread Owning Inventory

Let's model multiple callers sending **update commands** to an owner instead of mutating a shared `dict`. Using `queue.Queue` across threads in **one Python process** with dataclasses holding simple immutable fields:

### 14.1. Message Definitions

~~~python
from dataclasses import dataclass
from queue import Queue
from threading import Thread


@dataclass(frozen=True)
class Reserve:
    request_id: str
    sku: str
    quantity: int


@dataclass(frozen=True)
class Stop:
    pass


@dataclass(frozen=True)
class Result:
    request_id: str
    accepted: bool
    remaining: int


Message = Reserve | Stop
~~~

`Reserve` holds only `str` and `int`, avoiding mutable lists/dicts. `Result` is a **value reply** sent back to callers. `Stop` is a shutdown sentinel, not an order request.

### 14.2. Owner Loop

~~~python
def owner_loop(
    inbox: Queue[Message],
    outbox: Queue[Result],
) -> None:
    # Only this thread is permitted to modify the inventory dict.
    inventory = {"book": 10}

    while True:
        message = inbox.get()
        try:
            if isinstance(message, Stop):
                return

            available = inventory.get(message.sku, 0)
            accepted = (
                message.quantity > 0
                and message.sku in inventory
                and available >= message.quantity
            )
            if accepted:
                inventory[message.sku] = available - message.quantity
                available = inventory[message.sku]

            outbox.put(
                Result(
                    request_id=message.request_id,
                    accepted=accepted,
                    remaining=available,
                )
            )
        finally:
            inbox.task_done()
~~~

Here `inventory` stays **local inside the owner thread's loop**; callers only call `inbox.put` and never hold a reference to the dict.

**Key insight:** the owner needs no extra lock around `inventory[sku] -= quantity` because **only one thread updates the dict**. `Queue` itself still uses internal synchronization for **message handoff** per its contract—this pattern confines locks to queue handoff rather than erasing locks entirely.

### 14.3. Following the Example's Logic

~~~python
inbox: Queue[Message] = Queue(maxsize=32)
outbox: Queue[Result] = Queue()

worker = Thread(target=owner_loop, args=(inbox, outbox))
worker.start()

inbox.put(Reserve("req-A", "book", 3))
inbox.put(Reserve("req-B", "book", 4))
inbox.put(Stop())

inbox.join()     # Wait until owner marks all messages done.
worker.join()    # Wait until thread exits after Stop.

first = outbox.get()
second = outbox.get()
assert first == Result("req-A", True, 7)
assert second == Result("req-B", True, 3)
~~~

This uses **one producer** sending two ordered requests, one consumer, no exceptions in the handler, and an **unbounded** result queue. Under those assumptions, remaining counts are expected to be 7 and 3. This states **expected behavior from code inspection**, not an executed test claim.

### 14.4. What If There Are Multiple Callers?

When multiple producers call `inbox.put` concurrently, the owner still processes **one message at a time**, yet **inter-task ordering** depends on queue arrival timing. To route replies back reliably, attach a unique **`request_id`** and use a dispatcher/correlation mechanism; **never assume the first caller gets the first item from a shared outbox** in multi-caller designs.

### 14.5. Limitations of This Toy Pattern

This snippet is kept minimal to highlight ownership. Real applications must also handle:

- Handler exceptions, lest the owner die and leave callers hanging.
- Deadlines, timeouts, and cancellation.
- Closing the queue safely while producers may still send; not sending `Stop` prematurely.
- Per-request correlation IDs and per-caller reply channels or dispatchers.
- Idempotency when callers retry identical requests.
- Durability: `inventory` lives in RAM and is **lost if the process stops**.
- Authorization, input bounds, payload limits, and safe logging.

The core lesson remains valuable: **one place owns mutable state; others send structured messages**.

## 15. Asyncio and Reentrancy: One Event Loop Is Not Automatically Atomic

In `asyncio`, coroutines run **concurrently via interleaving** on a single event loop. A coroutine **yields control at `await`**, allowing other coroutines to advance before it resumes.

### 15.1. Lost Updates Without Multiple OS Threads

~~~python
import asyncio

counter = 0

async def increment():
    global counter
    previous = counter
    await asyncio.sleep(0)
    counter = previous + 1

async def main():
    await asyncio.gather(increment(), increment())

asyncio.run(main())
# Under a schedule where both read 0 before either writes,
# the final counter can be 1 instead of 2.
~~~

Putting `await asyncio.sleep(0)` between **read** and **write** creates an explicit yield point. Even though two Python bytecodes do not execute simultaneously on two cores in one event loop, the **update-order race condition** still exists.

### 15.2. An Owner Coroutine via `asyncio.Queue`

~~~python
import asyncio

async def counter_owner(inbox: asyncio.Queue):
    value = 0
    while True:
        request = await inbox.get()
        try:
            if request is None:
                return
            increment_by, reply_future = request
            value += increment_by
            if not reply_future.cancelled():
                reply_future.set_result(value)
        finally:
            inbox.task_done()

async def demo():
    queue = asyncio.Queue(maxsize=8)
    owner = asyncio.create_task(counter_owner(queue))
    loop = asyncio.get_running_loop()
    first_reply = loop.create_future()
    second_reply = loop.create_future()

    await queue.put((2, first_reply))
    await queue.put((3, second_reply))
    a = await first_reply
    b = await second_reply
    await queue.put(None)
    await queue.join()
    await owner
    return a, b

assert asyncio.run(demo()) == (2, 5)
~~~

Only `counter_owner` updates `value`, while callers await futures. `Future` acts as an **in-loop reply handle**, not a serialized message portable across networks or processes.

### 15.3. Cancellation Caveat

This example uses one sender and a happy path, omitting full shutdown/cancellation handling. In production, a caller may be cancelled **after the owner updates state yet before the caller receives the reply**. Callers cannot assume a cancelled `await` means the request "never applied."

Production systems need **request IDs, completion state tracking, idempotency, and explicit cancellation policies** to avoid duplicate updates on retry.

## 16. Threads vs. Processes: Differences in Memory Sharing

**Threads** within one process typically share an **address space** and in-memory objects per language/runtime semantics. **Processes** isolate virtual address spaces by OS enforcement, though they can share data intentionally via **shared memory, file mappings, or IPC**.

| Criterion | Multiple Threads in One Process | Multiple Processes |
|---|---|---|
| Address space | Usually shared | Isolated by default |
| Passing Python objects | Passes references to the same objects | Usually requires serialization/copying, or explicit shared memory |
| Memory-fault isolation | Native faults can bring down the process | Better fault isolation across processes (though not absolute) |
| Communication cost | Often low for in-process queues | IPC/serialization adds overhead |
| Mutable sharing | Very easy to share accidentally | Less accidental sharing, yet shared memory still races |
| Multi-core CPU scaling | Depends on interpreter, GIL, native extensions | Multiple processes scale across CPU cores |

### 16.1. Python and the GIL

In standard **CPython builds with a Global Interpreter Lock (GIL)**, ordinary Python bytecode does not run in parallel across multiple cores within one interpreter. However:

- The GIL **does not make multi-step business sequences atomic**.
- I/O and native extensions can release the GIL.
- Different CPython builds and Python implementations exist, including **free-threaded** variants, so never treat the GIL as a universal correctness contract.
- For CPU parallelism, evaluate processes, native extensions, or specialized tools depending on workload.

**Rule:** never rely on the GIL as proof of mutable data-structure thread safety, even if tests appear to pass on one current runtime.

### 16.2. Do Process Queues Automatically Guarantee Immutability?

`multiprocessing.Queue` typically **serializes and transmits** objects over IPC, giving the receiver an **independent copy** rather than a Python reference to the sender's list. That reduces cross-process aliasing.

Still:

- Serialization costs CPU and memory buffers.
- Explicit shared memory avoids copying yet requires its own synchronization.
- Queues may use background feeder threads/buffers with specific shutdown semantics.
- Mutating an object right after putting it into a process queue may race with background serialization depending on implementation—check API contracts and stop mutating after send.

Thus the sound habit stays: **construct stable payloads before sending and never mutate them past the handoff point**.

### 16.3. Sockets, Pipes, and Byte Boundaries

Sending messages over sockets or pipes requires encoding application messages into **framed byte payloads**:

~~~text
Message Reserve("book", 3)
          |
          v
Encode → length-prefix + payload bytes
          |
          v
TCP byte stream
          |
          v
Read exact frame → Decode → Validate
          |
          v
Owner processes message
~~~

TCP is a byte stream, so **one `send` does not guarantee one matching `recv`**. Applications need framing, size limits, partial-read/write loops, and validation of untrusted bytes. Network transmission **never transfers compile-time RAM ownership**.

## 17. Rust Channels and Ownership Transfer via Messages

A Rust `std::sync::mpsc` example highlights the contrast between **moving values** and **sharing mutable references**:

~~~rust
use std::sync::mpsc;
use std::thread;

fn main() {
    let (sender, receiver) = mpsc::channel::<String>();

    let worker = thread::spawn(move || {
        let message = receiver.recv().expect("channel closed");
        println!("received: {message}");
    });

    let payload = String::from("hello");
    sender.send(payload).expect("send failed");
    // payload can no longer be used here because it was moved.

    worker.join().expect("worker panicked");
}
~~~

`send(payload)` moves `String` ownership into the channel under Rust's type system; the sender cannot mutate `payload` via the old binding afterward. The receiver owns the value after `recv`. Moving **does not necessarily copy the full string buffer**, while the channel itself still uses **internal synchronization**.

### 17.1. Channels Do Not Eliminate All Sharing

If the payload is an **`Arc<Mutex<T>>`**, sending a cloned `Arc` lets two threads continue sharing mutable state. A channel transmits a **value**; it does not magically make every payload deeply immutable.

~~~rust
use std::sync::{Arc, Mutex};

let shared = Arc::new(Mutex::new(5));
let another_handle = Arc::clone(&shared);
// Both Arcs reference the same Mutex guarding one value.
~~~

Rust permits **synchronized sharing** when needed; ownership and message passing are **design tools**, not bans on shared data.

### 17.2. Different Channels Have Different Guarantees

`std::sync::mpsc::channel` is multi-producer, single-consumer with an **unbounded buffer at the standard API level**. `sync_channel(capacity)` creates a bounded buffer; `capacity=0` gives rendezvous semantics. Async and third-party libraries add channels with varying backpressure, shutdown, and fairness traits.

For production code, select channels based on:

- Producer/consumer multiplicity.
- Bounded vs. unbounded capacity.
- Ordering and fairness requirements.
- Behavior when senders/receivers drop.
- Cancellation and timeout support.

## 18. When Messages Fail: Send, Receive, Process, and Acknowledge

In-process RAM queues lose everything if the process crashes. Over a network, a message may be:

- Never sent.
- Received by the broker while the ACK was lost.
- Delivered to a consumer that has not started processing yet.
- Applied to the database before the consumer crashed prior to ACKing.
- **Redelivered** by the broker after a timeout.

Therefore `send()` returning success never proves a business action happened **exactly once**.

### 18.1. At-Most-Once, At-Least-Once, and Exactly-Once

| Delivery Semantics | Idea | Key Caveat |
|---|---|---|
| **At-most-once** | A message may be dropped; avoid retries per contract | Requests can be lost on failure |
| **At-least-once** | Retry until acknowledged | Consumers can see **duplicate messages** |
| **Exactly-once processing effect** | Ensure each action produces **one business effect** | Requires transactions/deduplication end-to-end, not merely "broker delivers once" |

Vendors often define delivery guarantees within **one specific boundary** such as a broker log or stream engine. Never infer that "broker exactly-once" automatically covers **DB writes, emails, and external APIs** without an end-to-end protocol.

### 18.2. Idempotency Keys

Suppose a client sends `Reserve(request_id="abc", qty=2)`, the owner commits, yet the response is lost. The client retries with **the same `request_id`**. Without deduplication, inventory gets subtracted **twice**.

A sound design records processed outcomes by request ID within an appropriate window:

~~~text
Receive Reserve("abc", 2)
    if ID "abc" already has a stored result:
        return stored result
        DO NOT decrement inventory again
    else:
        check inventory
        update inventory + store "abc" result atomically
        return result
~~~

**Updating inventory and recording the processed ID** must share an atomic/transactional boundary. Updating stock and crashing before storing the key still allows retries to double-deduct.

### 18.3. Idempotency Also Has Scope and Lifetimes

Keys must bind to **consistent request semantics**. If a client reuses `request_id="abc"` with a different quantity, the server should validate payload digests/parameters so it does not falsely replay an incompatible result.

Stored idempotency records also need **retention, storage bounds, partitioning, and recovery** policies. Evicting keys too early lets late retries execute twice.

### 18.4. Timeout Does Not Mean "Not Executed"

A caller waits 2 seconds and times out. Yet the owner may have:

1. Received the message.
2. Committed the update.
3. Sent a response dropped on the network.

From the caller's perspective, commit status is **unknown**, not guaranteed failed. Safe recovery requires **request IDs, status queries, or transactional checks** rather than issuing an indistinguishable fresh command.

### 18.5. Dead-Letter Queues and Unrecoverable Errors

If a malformed message repeatedly fails schema validation, endless retries clog the queue. Message systems need policies for:

- Maximum retry counts.
- Backoff delays.
- Moving poison messages to a **dead-letter queue** or manual-review state.
- Logging root causes safely without leaking sensitive data.

Dead-lettering does not fix corrupt data by itself; it **isolates and surfaces** broken cases for separate handling.

## 19. Message Ordering and Business State

Given an owner receiving:

~~~text
SetPrice(100)
ApplyDiscount(10)
~~~

processing order determines the outcome. If `ApplyDiscount(10)` subtracts 10 from the current price, running after `SetPrice(100)` yields **90**; running before on an old price of 80 before setting 100 yields **100**.

### 19.1. Local FIFO Does Not Equal Global Order

An in-process FIFO queue preserves **enqueue order**, yet with multiple producers or broker partitions:

- No universal real-time clock orders events across machines automatically.
- Messages can be delayed or redelivered.
- Unrelated keys may not need strict cross-key ordering.
- Multiple consumers can finish out of dequeue order.

Systems must choose an explicit **ordering scope**: per account, per user, per aggregate, per partition, or global.

### 19.2. Sequence Numbers and Versions

An account actor can track:

~~~text
account_id = "A"
version = 8

Command: Withdraw(amount=10, expected_version=8)
Result:  AccountState(balance=90, version=9)
~~~

If a command arrives with `expected_version=7`, the owner can reject it and ask the client to refresh state, per contract. This detects **stale-snapshot commands**, though version checks alone do not force messages to arrive in order; they are **precondition guards**.

### 19.3. Commutativity: When Order Does Not Matter

Two operations **commute** when reordering them produces the same state under a model:

\[
f(g(S))=g(f(S)).
\]

For instance, pure integer additions `increment(+2)` and `increment(+3)` without overflow or bounds commute because the sum increases by 5 either way. However, two **non-negative conditional inventory withdrawals** may not commute with respect to **per-request acceptance**, even if the total appears identical when stock covers both.

Recognizing commutativity enables **partition-parallel or mergeable designs**, provided you check **every observable output**, not just one aggregate number.

### 19.4. Causality and Correlation

Message B may be sent **after** observing the reply from message A:

~~~text
SubmitOrder(A) → OrderAccepted(A)
                        |
                        v
                 RequestPayment(A)
~~~

This **happens-before / causal** relationship carries business meaning. If B arrives before A's state exists, the system must **wait, retry, validate versions, or reject clearly**. Timestamps alone cannot substitute for explicit causal ordering.

## 20. Comparing Locks, Atomics, Snapshots, and Message Passing

No single strategy wins every problem.

| Approach | Who reads/writes? | Strengths | Risks / Limits |
|---|---|---|---|
| **Mutex / lock** | Many threads, one writer inside critical section | Flexible, low copying | Deadlock, contention, wrong lock scope |
| **Atomic variable / CAS** | Multiple threads via memory-model atomics | Fast for simple updates | Complex algorithms, retry loops, ABA, memory ordering |
| **Immutable snapshot** | Many readers on unchanging versions | Consistent reads, little read locking | Safe publication, copy/GC cost, concurrent writers still need coordination |
| **Ownership / borrowing** | One owner or controlled borrow access | Cuts mutable aliasing, clear reasoning | Lifetimes, handoff, design constraints |
| **Single-writer actor** | One owner writes state; callers send messages | Clear responsibility boundaries | Bottlenecks, queues, shutdown, failures |
| **Database transaction** | DB controls updates within transaction scope | Atomicity/isolation/durability per config | Cost, contention, distributed transaction failures |

### 20.1. Locks Are Not "Bad Design"

For a simple in-process counter, a lock can be **short and easily verified**:

~~~python
from threading import Lock

class Counter:
    def __init__(self):
        self._value = 0
        self._lock = Lock()

    def increment(self) -> int:
        with self._lock:
            self._value += 1
            return self._value

    def value(self) -> int:
        with self._lock:
            return self._value
~~~

Through this class API, all `_value` accesses pass through the lock—entirely appropriate for an internal counter. There is no reason to build an actor when an uncontended local mutex solves the problem cleanly.

Yet if external callers mutate `counter._value` directly, API safety breaks. **Ownership relies on interface boundaries and access discipline.**

### 20.2. When Locks Deadlock

~~~text
Thread A: holds lock X, waits for lock Y
Thread B: holds lock Y, waits for lock X
~~~

Holding one resource while waiting on another in a cycle without recovery causes **deadlock**. Standard prevention uses **global lock ordering**: always acquire X before Y.

Message passing reduces shared mutexes yet **does not eliminate deadlock**: actor A can block awaiting B while B blocks awaiting A, or full queues can form wait cycles.

### 20.3. Atomics and Memory Ordering

An atomic increment handles a single counter lock-free. Yet multi-field invariants like updating `balance` and `version` together are not solved merely by making **each field individually atomic**.

Memory models define **relaxed, acquire, release, and sequential consistency** semantics mapping differently across languages/ISAs. Lock-free programming requires mastering **happens-before, visibility, and ordering**, not just asking whether one CPU instruction is "atomic."

### 20.4. Lock Granularity

One global lock is simple yet serializes unrelated keys. Per-account or per-partition locks boost concurrency while complicating multi-lock updates.

Similarly, one global owner is simpler than sharded owners, yet caps throughput. **Partitioning ownership and partitioning locks** trade off **consistency boundaries vs. contention**.

### 20.5. Avoid "Holding a Lock Across a Synchronous Message Send"

A dangerous pattern:

~~~text
Thread A:
    lock(X)
    send request to B and wait for B's reply
    unlock(X)

Thread B:
    needs lock(X) to answer A
~~~

A holds the lock B needs while waiting on B: deadlock risk. Either analyze the full **dependency cycle** or better, commit small state changes under lock and send messages outside the critical section under a consistent protocol.

## 21. Data Publication and Memory Models

Suppose thread A initializes:

~~~text
obj.field1 = 10
obj.field2 = "ready"
publish obj
~~~

Thread B receives a reference to `obj`. For B to observe a fully initialized object per language semantics, you need proper **safe publication / happens-before**.

### 21.1. "Immutable" Does Not Supply Memory Barriers Automatically

Even if A never mutates `obj` **after** publishing it, sharing the reference without synchronization can violate memory visibility in some languages. Safe publication paths include:

- Sending through a **thread-safe queue/channel**.
- Writing the reference to an **atomic** with appropriate memory ordering.
- Coordinating publication via a **lock or condition variable**.
- Relying on **thread start/join** or other memory-model synchronization edges.

Never invent a plain `ready = True` flag and assume every CPU core sees initialized fields without synchronization.

### 21.2. Visibility, Atomicity, and Ordering Are Distinct Questions

- **Visibility:** do readers see the latest writes?
- **Atomicity:** can operations be observed torn mid-update?
- **Ordering:** are writes observed in the required causal sequence?

One variable's atomicity does **not guarantee** other fields become visible in order. Publishing immutable snapshots through a **proper publication edge** is far easier to reason about than updating multi-field structures in place.

### 21.3. Read-Copy-Update (RCU) Conceptually

In high-performance systems, **read-copy-update** covers techniques allowing readers to inspect structures nearly lock-free while writers build new versions, swap pointers, and defer freeing old versions until existing readers exit read sections.

~~~text
Reader 1 ──> Version A
Reader 2 ──> Version A
Writer builds Version B
Publish B
Reader 3 ──> Version B
Wait for old readers to exit → reclaim A
~~~

This is a **conceptual model**, not a recipe to implement RCU with a raw pointer assignment. Real implementations handle **memory ordering, lifetimes, grace periods, and reclamation**, typically inside kernels or runtimes.

### 21.4. Read-Mostly Workloads

Immutable snapshots, RCU, or copy-on-write shine when:

- **Reads vastly outnumber writes**.
- Readers need short-lived consistent views.
- Retaining slightly stale versions briefly during publication is acceptable.

If a huge structure updates every microsecond, allocation, version churn, and reclamation overhead may outweigh **synchronized in-place updates**.

## 22. Databases: MVCC as Versioned Reads

**Multi-Version Concurrency Control (MVCC)** lets transactions inspect consistent snapshots according to isolation policy instead of always overwriting a single record in place under every read.

Logic example:

~~~text
Row "stock" version 10: remaining=10
Transaction A reads snapshot version 10
Transaction B writes version 11: remaining=8
Transaction A can keep reading version 10 within its snapshot
~~~

This echoes **immutable snapshots**: readers are shielded from concurrent writers' in-flight updates.

### 22.1. MVCC Does Not Eliminate All Anomalies

Two transactions can still:

1. Both read `remaining=10`.
2. Compute conflicting updates.
3. Try to write results.

Whether a DB blocks or permits **lost updates, write skew, or phantoms** depends on **isolation level, SQL form, and conflict checks**. Never equate "uses MVCC" with "serializable by default."

### 22.2. Conditional Updates

Conceptual SQL:

~~~sql
UPDATE inventory
SET remaining = remaining - 3,
    version = version + 1
WHERE sku = 'book'
  AND remaining >= 3
  AND version = 10;
~~~

When **one row** matches and updates under proper DB semantics, version increments and stock decrements in one statement. If **zero rows** update, the caller checks for **insufficient stock, changed version, or missing SKU**.

Never replace this SQL with `SELECT remaining` on one connection, computing in app code, and `UPDATE remaining=...` separately while assuming no concurrent writers exist.

### 22.3. Event Sourcing and Immutable Events

Systems can append **immutable event streams**:

~~~text
StockInitialized(10)
StockReserved(2)
StockReserved(3)
~~~

Current state is **reconstructed by folding/reducing** events in order (`10 → 8 → 5`). Event sourcing is distinct from CQRS or actors, though often combined.

Storing events does not automatically solve:

- Accepting or rejecting competing commands?
- Appending events with exact ordering and uniqueness?
- Ordering reads across partitions?
- Schema evolution over time?
- Making external side effects idempotent?

**Immutable history aids replay and auditing**, yet deciding **which events append in what order** still needs synchronization/transactions.

## 23. Distributed Systems: Owners, Leaders, and Split-Brain Risk

Inside one process, "only thread X writes state" can be checked cleanly. Across multiple hosts, giving each partition a **leader/owner** introduces:

- Network disconnects and partitions.
- Delayed heartbeats and unsynchronized clocks.
- A stale leader still believing it owns the partition.
- A new leader elected before the old leader stops.
- Overlapping writes and divergent replica ordering.

### 23.1. Split-Brain

~~~text
         Network partition
Node A ----------------X---------------- Node B
  |                                         |
  +-- "I am leader"                        +-- "I am leader"
          |                                         |
      Both try to write the same data → conflict risk
~~~

Distributed ownership requires **consensus, leases, and fencing protocols**, not just electing a new leader and hoping the old one stops instantly.

### 23.2. Fencing Tokens

One technique attaches a **monotonically increasing generation number** across ownership handoffs:

~~~text
Old owner: token = 41
New owner: token = 42

Storage rejects writes bearing stale token 41
once new owner 42 has been accepted.
~~~

Crucial condition: **the target storage must reliably check and enforce the fencing token**, not just leaders comparing numbers in local RAM. A token cannot protect data if storage accepts stale writers.

### 23.3. Sharding and Cross-Shard Transfers

Partitioning by `user_id` lets different user owners run concurrently. Yet "transfer 100 from user A to B" touches **two shards**:

~~~text
Shard A: subtract 100
Shard B: add 100
~~~

If A commits and B fails, total balance breaks invariants unless protected. You need **distributed transactions, sagas/compensation, escrow, or a ledger design** with appropriate ownership. Actors/message passing do not magically make two shard writes an **atomic transfer**.

### 23.4. "No Shared Memory" Does Not Mean "No Shared State"

Two services with separate heaps writing to **one shared database** still **share logical state**. Replacing threads with processes, queues, or microservices does not remove races at **shared storage**.

Identify every **authoritative write point** and **coordination protocol** across all layers.

## 24. Complexity and Performance Limits

Evaluating a concurrent design requires measuring:

| Metric | Meaning |
|---|---|
| **Throughput** | Messages/tasks completed successfully per second |
| **Latency** | Time from request submission to response |
| **Queue depth** | Requests currently waiting |
| **Contention** | Time spent competing for locks, owners, or resources |
| **Copy / serialize cost** | Cost of building payloads, encoding, and copying |
| **Memory retention** | RAM held by live snapshots and queued messages |
| **Failure recovery** | Cost of replay, retries, deduplication, checkpoints |

### 24.1. Single-Writer Bottleneck

If an owner takes on average \(t\) seconds of non-overlapping CPU/service time per message, the ideal upper bound for **one sequential owner** is roughly:

\[
\mu\lesssim \frac{1}{t}.
\]

At 2 ms of exclusive processing per message, one sequential owner tops out near **500 messages/sec** ideal, ignoring overhead and I/O waits. If the owner multiplexes async I/O, detailed models must measure only the **strictly serialized work** rather than a coarse total \(t\).

### 24.2. Copying Can Dominate Cost

If every request copies an \(s\)-byte payload across \(n\) requests, copied bytes scale as \(\Theta(ns)\) in linear-copying designs, excluding allocator/cache effects.

When handlers inspect small subsets of large immutable structures, consider **structural sharing, read-only views, memory mapping, or zero-copy serialization** with strict lifetime safety. "Zero-copy" never means "zero cost," nor does it make shared mutable buffers safe.

### 24.3. Amdahl's Law and Serial Fractions

If fraction \(p\) of work parallelizes and \(1-p\) stays sequential across \(N\) execution units, ideal speedup is bounded by Amdahl's Law:

\[
Speedup(N)\le\frac{1}{(1-p)+p/N}.
\]

With \(p=0.8\) and \(N=8\):

\[
Speedup(8)\le\frac{1}{0.2+0.8/8}
=\frac{1}{0.3}\approx 3.33.
\]

This is a **simplified theoretical bound**, not a prediction for a specific actor runtime. Serial sections, message passing, serialization, and I/O often yield lower real speedups.

### 24.4. Never Measure Throughput Alone

An unbounded queue can keep **producer throughput high** for minutes while consumers lag, spiking latency at the queue tail. Track **p50/p95/p99 latency, queue depth, rejection counts, error rates, CPU/RAM, and recovery time** under load.

### 24.5. Correctness First, Measured Optimization Second

A **simple mutex** can be faster and more reliable than an intricate actor mesh for a small shared counter. Conversely, an order-processing service juggling heavy I/O benefits from separated owners, messages, and queues.

Choose tools by **protocol complexity, shared-state scope, latency/throughput goals, and recovery needs**, not slogans like "lock-free always wins" or "actors are always faster."

## 25. Connections to Operating Systems, Networks, and Applications

### 25.1. The Scheduler Does Not Know Business Invariants

OS schedulers switch threads/processes at arbitrary points. CPUs execute load/store and arithmetic instructions accurately per ISA, yet **the scheduler does not know** two instructions form one "decrement stock" transaction.

~~~text
Thread A: read(stock=10) ------ compute(8) ------ write(8)
Thread B: ------- read(stock=10) ------ compute(7) ------ write(7)
~~~

Stock corruption is a **state coordination bug**, not faulty CPU arithmetic. Protect invariants with appropriate **locks, atomics, transactions, or owners**.

### 25.2. IPC and Message Passing

Operating systems offer several **inter-process communication (IPC)** mechanisms:

| Mechanism | Model | Key detail |
|---|---|---|
| **Pipe** | Unidirectional byte stream per interface | Requires framing for records |
| **Unix domain socket** | Local cross-process communication | Supports stream/datagram modes and FD passing where supported |
| **TCP socket** | Byte stream over network or loopback | Does not preserve message boundaries |
| **Shared memory** | Multiple processes map the same memory region | Needs explicit synchronization and lifetime/ownership discipline |
| **Message queue** | Framed message send/recv per OS/API | Ordering, buffering, durability depend on API/engine |

**Sending data over IPC does not make business logic safe automatically.** Duplicate deliveries, malformed payloads, or non-transactional DB writes still cause bugs.

### 25.3. File Descriptors Have Ownership Too

A file descriptor or socket handle also demands clear ownership:

- Who is allowed to close it?
- Can it be transferred to another process?
- After transfer, may the sender keep using it?
- How is closing handled while a reader waits?

Ownership governs **OS resource lifetimes**, not just **heap objects**. A classic bug occurs when two components both think they own an FD and both close it—causing the second close to accidentally close a brand-new FD the kernel already reassigned elsewhere.

### 25.4. Networks and Message "Stability"

When serializing payloads:

~~~text
Data snapshot → Encode → Bytes → Send
                                   |
                              TCP/network
                                   |
                          Decode → Message
~~~

Keep payloads **frozen in content** throughout encoding and buffering. If a producer mutates a list while the serializer iterates over it, output can corrupt or crash. Create an immutable snapshot/DTO before encoding.

### 25.5. Async Pipelines and Data Handoff

In a network-ingesting service, stages can look like:

~~~text
Network Reader ── immutable PacketInfo ──> Parser
      |
      v
  payload bytes ──> Decoder ── immutable Record ──> Storage Owner
~~~

Passing **immutable values** or **transferring buffer ownership** lets each stage be tested independently without two stages editing a buffer concurrently.

### 25.6. Databases as Owners or Update Coordinators

A transactional DB often acts as the **authoritative commit point**. An app may front requests with actors, yet if another service writes directly to the DB, the app actor **is no longer a global single writer**.

Specify explicitly: **owner of local state**, **owner of DB rows**, **owner of event logs**, and **who may write each**. Never equate "one actor per process" with "one writer system-wide."

## 26. Design Example: An Order Reservation Service

Let's combine all three ideas in a multi-user scenario.

**Business requirements:**

1. Customers request quantity \(q>0\).
2. Inventory must never go negative.
3. Each request ID receives a single consistent accept/reject decision within the idempotency window.
4. Many users send requests concurrently.
5. State survives crashes.

### 26.1. Separate Command, State, and Result

~~~text
ReserveCommand(
    request_id="r-100",
    sku="book",
    quantity=2
)

InventoryState(
    sku="book",
    remaining=10,
    version=7
)

ReserveResult(
    request_id="r-100",
    accepted=true,
    remaining=8,
    version=8
)
~~~

Give commands and results **explicit schemas** rather than passing a shared mutable dict that callers could alter mid-flight.

### 26.2. A Pure Reducer for Local Decisions

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class Stock:
    remaining: int
    version: int

@dataclass(frozen=True)
class Decision:
    accepted: bool
    stock: Stock
    reason: str

def decide_reservation(stock: Stock, quantity: int) -> Decision:
    if quantity <= 0:
        return Decision(False, stock, "INVALID_QUANTITY")
    if stock.remaining < quantity:
        return Decision(False, stock, "OUT_OF_STOCK")
    return Decision(
        True,
        Stock(stock.remaining - quantity, stock.version + 1),
        "ACCEPTED",
    )

assert decide_reservation(Stock(10, 7), 2).stock == Stock(8, 8)
assert decide_reservation(Stock(1, 7), 2).stock == Stock(1, 7)
~~~

This decision function **touches no DB**, making test cases effortless. The input `Stock` stays immutable; accepted decisions return a new state.

### 26.3. Commits Need an Atomic Boundary

Processing flow:

~~~text
1. Check whether request ID already has a durable stored result.
2. Read current state inside an appropriate transaction.
3. Run decide_reservation on that valid snapshot.
4. If accepted: update stock + version.
5. Persist result/idempotency record in the same transaction.
6. Commit.
7. Return reply; if network fails, client retries with the same ID.
~~~

These steps are a **conceptual protocol**. A real DB must apply proper isolation, row locks, or conditional updates so concurrent transactions cannot both commit on the same version. When also publishing events to a broker, use **transactional outbox** or consistent dual-write patterns rather than assuming a DB commit equals network delivery.

### 26.4. Producers, Bounded Queues, and Owners

~~~text
HTTP/API clients
    |
    +--> Validate/authenticate
            |
            v
       Bounded queue
            |
            v
   Inventory owner/shard
            |
            +--> DB transaction + request_id
            |
            +--> Immutable Result
                      |
                      v
                  API response
~~~

**In-memory queues** smooth load spikes without replacing durable transactions. If an instance dies after acknowledging receipt before persisting the command, you need a **durable inbox/outbox or adjusted API contract** to avoid losing acknowledged requests.

### 26.5. Scaling by SKU While Preserving Per-SKU Guarantees

Across many SKUs, route requests by `sku`:

~~~text
hash(sku) % partitions → partition owner
~~~

All requests for one SKU hit **one sequencing point** within its partition while other SKUs run in parallel.

Yet if one order must **reserve multiple SKUs atomically**, single-SKU partitioning alone does not provide cross-SKU atomicity. You need **reserve/commit/cancel steps**, multi-row DB transactions, or a multi-owner coordinator.

### 26.6. Failure Scenarios to Test

| Scenario | Expected Behavior |
|---|---|
| Concurrent requests for 8 and 7 against stock 10 | Both cannot be accepted if stock would go negative |
| Retry with same request ID after timeout | Stock is never deducted twice |
| Two requests with different IDs and identical body | Treated as two separate orders unless contract states otherwise |
| Payload mutated after enqueue | Does not alter already-accepted message |
| Queue full | API returns busy / exerts backpressure per contract |
| Owner crashes after commit before response | Retry fetches stored outcome |
| Event delivered twice | Consumer is idempotent or deduplicates properly |
| Stale snapshot read | Version/transaction check rejects stale commit |
| Partition/link drop between shards | Never claim multi-shard transfers are atomic solely because each shard works locally |

### 26.7. Observing the System

Key metrics:

- Accept/reject rates by reason.
- Queue depth, wait time, backpressure rejection rate.
- Latency from command intake to commit.
- Version conflicts and retries.
- Duplicate message rate and dedup hit rate.
- Owner/shard failovers.
- Periodic reconciliation confirming **non-negative inventory** and invariants.

Tracing by **request ID and version** accelerates incident debugging without logging unredacted sensitive payloads.

## 27. Step-by-Step Design to Reduce Shared Mutable State

When analyzing a concurrent design, walk through these steps:

**Step 1 — List all mutable state.** Caches, counters, sessions, balances, queues, file descriptors, DB rows.

**Step 2 — List every reference holder.** Which threads, processes, modules, or services can read or write? Are there accidental aliases?

**Step 3 — Write down business invariants.** E.g., `remaining >= 0`, `sum_balances = constant`, "one request yields one effect", "config version consistency."

**Step 4 — Pick immutability boundaries.** Which data becomes **immutable value objects/snapshots**? Which parts remain locally mutable for efficiency?

**Step 5 — Assign an owner per state piece.** Single thread, actor, shard, DB transaction, or lock-protected resource? Can any writer bypass the owner?

**Step 6 — Define caller–owner protocols.** Commands, queries, events; schemas; versions; request IDs; reply shapes; timeouts.

**Step 7 — Specify ordering and synchronization.** Required FIFO scopes, causal order, and commit-point CAS/transactions?

**Step 8 — Bound buffers.** Bounded vs. unbounded queues; full-queue policy; consumer-crash recovery; message durability?

**Step 9 — Define failures and retries.** Distinguish `rejected`, `failed`, `timed out`, `unknown commit status`; design idempotency and dead-letter handling.

**Step 10 — Test interleaved schedules.** Inject delays at yield points, blast with multiple producers, duplicate messages, cancel mid-flight, crash owners on commit.

**Step 11 — Measure costs.** Payload copying, serialization, lock contention, queue depth, throughput, p95/p99 latency, GC, snapshot RAM retention.

**Step 12 — Review multi-host scaling.** Does single logical ownership still hold? Are leases/fencing/consensus and cross-shard transactions handled?

### 27.1. Scenario Selection Matrix

| Scenario | Often-Useful Approach | Remaining Concerns |
|---|---|---|
| Read-heavy, rarely updated config | Immutable snapshot + safe publication | Version reclamation, versioning |
| Small single-process counter | Mutex or atomic | Memory ordering, compound correctness |
| High-rate requests per entity key | Partitioned single-writer + bounded queues | Hot-key bottlenecks, per-key ordering |
| Large video/image streams | Buffer ownership transfer, safe zero-copy | Lifetimes, RAM, backpressure |
| Independent CPU jobs | Process/thread pool per runtime | Split overhead, result aggregation |
| Financial account transfers | DB transactions + conditional updates | Isolation, retries, cross-account coordination |
| Multi-node distributed system | Partition leaders, durable logs, fencing | Split-brain, replay, consistency |
| Event audit trail | Immutable events + append-only log | Ordering, durability, deduplication |
| Multi-threaded UI state | UI-thread owner + events/messages | Keeping UI unblocked, cancellation |

### 27.2. Code-Review Red Flags

| Smell | Why it is suspect | What to verify |
|---|---|---|
| Method returns owner's internal mutable `dict` | Callers can mutate behind owner's back | Return immutable snapshot/DTO |
| `frozen=True` containing a `list` | Shallow immutability only | Switch list to tuple or copy defensively |
| Sender mutates payload after `queue.put` | Consumer sees unstable mutations | Copy, freeze, or enforce ownership discipline |
| Handler holds snapshot across `await` | State may change while suspended | Revalidate version or adjust protocol |
| Separate `read version` then `write` | Not atomic CAS or transaction | Atomic conditional commit |
| Unbounded queue | Unchecked RAM growth under overload | Bounded queue / backpressure |
| Retrying without request ID | Risks duplicate updates | Idempotency key + atomic commit |
| Actor awaits reply from another actor in a cycle | Logical deadlock | Break wait cycle or use async callback flow |
| One global actor manages every SKU | Caps throughput | Shard by key when invariants allow |
| Background service updates DB outside owner | Breaks single-writer assumption | Enforce authority at DB / write path |
| Mutable singleton for "shared config" | Readers observe half-updated state | Immutable snapshot + safe publication |
| Holding `threading.Lock` across slow I/O | Long critical sections | Shrink/reorder while preserving invariants |
| Treating timeout as confirmed failure | Write may have committed | Status lookup / idempotent retry |
| Citing the GIL as proof of thread safety | Misunderstands runtime guarantees | Analyze compound atomicity and protocols |

### 27.3. Crucial Counterexample: Immutable Objects Yet Wrong Result

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class Account:
    balance: int

snapshot = Account(100)
a_result = Account(snapshot.balance - 30)
b_result = Account(snapshot.balance - 50)
~~~

Both results are immutable, yet if the application publishes `a_result` and then **overwrites** it with `b_result` without checking versions, final balance becomes **50** instead of **20** even though both withdrawals succeeded. Immutability prevents **secret in-place mutation**, not **lost updates across concurrent writers**.

### 27.4. Crucial Counterexample: Message Passing Yet Wrong Result

~~~text
Client sends Withdraw(30) to AccountActor.
Actor updates balance=70 and replies success.
Reply is dropped.
Client retries Withdraw(30) with a NEW request ID.
Actor updates balance=40.
~~~

The actor serialized both messages faithfully; the bug sits in the **retry protocol**: one business action became **two independent commands**. Preserve the **same idempotency key** and enforce it at the commit boundary.

## 28. Practice Exercises

Solve each exercise before checking the answers. Reasoning relies on **stated problem assumptions**; do not assume every interpreter, CPU, or broker shares identical guarantees. Python snippets are illustrative examples; **no execution tests were run while authoring this lesson**.

**Exercise 1 — Concurrency vs. Parallelism.** A single-core CPU switches alternately between tasks A and B. Is there concurrency? Is there parallel execution of both tasks on that single core at the exact same instant?

**Exercise 2 — Race Condition vs. Data Race.** Two threads wrap **each** individual read and write to `stock` with a mutex, without locking the **entire read–check–write transaction**. Can they still lose an update? Is that necessarily a data race?

**Exercise 3 — Lost Update.** `counter=0`; A and B both execute `old=counter; new=old+1; counter=new`. Give a 6-step schedule ending with `counter=1` instead of 2.

**Exercise 4 — Aliasing.** With `a=[1,2]; b=a; b.append(3)`, what is `a` and why?

**Exercise 5 — Shallow Copy.** Given:

~~~python
a = {"numbers": [1]}
b = a.copy()
b["numbers"].append(2)
~~~

What is `a["numbers"]`? Why did copying the dict fail to remove aliasing of the list?

**Exercise 6 — Tuple Containing Mutable Elements.** Does `t = ([1], [2])` make the inner lists immutable? After `t[0].append(3)`, what contents does `t` display?

**Exercise 7 — Frozen Dataclass.** `@dataclass(frozen=True)` has field `tags: list[str]`. What can still mutate without reassigning `obj.tags`?

**Exercise 8 — Pure Functions on Snapshots.** Why is `reserve(snapshot, 3)` returning a **new `Inventory`** without modifying the old snapshot easier to test than mutating global stock? State one limitation.

**Exercise 9 — Safe Publication.** A reader receives a reference to an object the writer claims "is never modified after creation." Can you assume the reference is **safely published under all memory models** without synchronization? Name one mechanism that helps.

**Exercise 10 — Copy-on-Write.** Briefly explain why COW lets two readers keep the old data while a writer builds a new version. Does COW automatically serialize two concurrent writers committing?

**Exercise 11 — Structural Sharing.** A balanced immutable tree has \(n\) elements and height \(\Theta(\log n)\). When updating a leaf by copying nodes along the root-to-leaf path, how many new nodes grow asymptotically in the typical case?

**Exercise 12 — Version Conflict.** Two workers both read `stock=(remaining=10, version=5)` and compute subtracting 3 and 4 respectively. If both publish new snapshots labeled `version=6` unchecked, what gets lost?

**Exercise 13 — True CAS.** Why is splitting into `if current.version==5:` followed separately by `current=new` without synchronization **not equivalent** to atomic compare-and-swap?

**Exercise 14 — Rust Ownership.** After `let msg=String::from("hi"); sender.send(msg).unwrap();` using a standard channel, may the sender call `msg.push('!')` afterward? Why?

**Exercise 15 — Borrowing.** Conceptually contrast `&T` and `&mut T` in Rust. Can safe Rust keep an active shared borrow in use while simultaneously mutating the object via `&mut`?

**Exercise 16 — Invalid Borrow Example.** Why may the borrow checker reject:

~~~rust
let mut v = vec![1, 2];
let p = &v[0];
v.push(3);
println!("{p}");
~~~

**Exercise 17 — `Send` and `Sync`.** If a type implements `Send` but not `Sync`, is moving its value across threads impossible? Distinguish the two traits.

**Exercise 18 — Buffer Ownership.** A producer puts a mutable buffer onto an in-process queue for a consumer. Why must the producer **stop mutating it or switch to immutable/copied payloads** to avoid conflicts?

**Exercise 19 — Python Queue.** Does `queue.Queue.put(my_list)` deep-copy or freeze `my_list`? If not, what does the queue synchronize?

**Exercise 20 — Single-Writer.** Three threads need to update one inventory `dict`. Propose an architecture where only one thread touches the dict while the others still place orders.

**Exercise 21 — Message Replies.** When concurrent producers send `Reserve` and share one outbox, why can't you assume the earliest sender receives the first outbox item? What must be added?

**Exercise 22 — FIFO with Multiple Consumers.** A queue guarantees FIFO dequeue across two consumers. Message A is dequeued before B. Can B **finish before** A? Why?

**Exercise 23 — Backpressure.** A producer sends steadily at **700 msg/sec**, a consumer processes steadily at **450 msg/sec**, starting empty for **12 seconds** with an unbounded queue. Roughly how large is the backlog?

**Exercise 24 — Little's Law.** A stable system completes **200 requests/sec** on average, and each spends **0.25 seconds** in the system on average. What is the average number of requests in the system?

**Exercise 25 — Full Queue.** A bounded queue (`maxsize=100`) is full. Name three valid policies for handling producers and each policy's consequence.

**Exercise 26 — Asyncio Race.** In:

~~~python
old = counter
await asyncio.sleep(0)
counter = old + 1
~~~

why can two coroutines on a single event loop lose an update?

**Exercise 27 — GIL.** Why shouldn't someone say "CPython has a GIL, so multi-step updates are thread-safe"?

**Exercise 28 — Process Queue.** How does `multiprocessing.Queue` normally transfer Python objects between processes? Does it prevent races inside explicit shared memory?

**Exercise 29 — Actor Reentrancy.** A handler reads `balance=100`, awaits a network call, then writes an update based on 100. Why can that fail even on a single-threaded event loop?

**Exercise 30 — At-Least-Once.** A broker redelivers a message when an ACK is missed. What must the consumer guard if the message is `ChargeCard(100)`?

**Exercise 31 — Atomic Idempotency.** An owner commits an inventory deduction yet crashes before persisting `request_id` as processed. What bug can a retry cause, and what transactional boundary is needed?

**Exercise 32 — Ambiguous Timeout.** A client awaits an order reply for 2 seconds and times out. Can you conclude the order was never recorded? What should happen next?

**Exercise 33 — Message Ordering.** `SetPrice(100)` and `ApplyDiscount(10)` arrive from two producers starting from initial price 80. Give outcomes under both processing orders.

**Exercise 34 — Commutativity.** Do pure integer additions `+2` and `+3` (no overflow) commute? Do non-negative conditional withdrawals always commute with respect to **per-request acceptance**?

**Exercise 35 — Lock-Free Deadlock.** Actor A messages B and blocks waiting for a reply before advancing. B messages A and blocks similarly. Why can this deadlock? Suggest a protocol fix.

**Exercise 36 — Mutex or Actor?** A small low-contention counter inside one process needs atomic increments. Do you need a full actor? Suggest a simpler choice.

**Exercise 37 — MVCC.** MVCC lets transaction A read an old version while B writes a new version. Does that prove lost updates or write skew cannot happen?

**Exercise 38 — Event Sourcing.** Given `Initialized(10)`, `Reserved(2)`, `Reserved(3)`, what is the rebuilt stock? Why does an immutable event list still need ordered command acceptance/append control?

**Exercise 39 — Fencing.** An old leader holds token 41; the new leader holds token 42. Which component must reject token 41 if the stale leader still sends writes to prevent split-brain corruption?

**Exercise 40 — Amdahl's Law.** If \(p=0.6\) of work parallelizes across 4 cores, what is the theoretical maximum speedup?

**Exercise 41 — Owner Throughput.** An owner processes messages sequentially taking **4 ms** each with no overlap and negligible overhead. Approximately what is its upper throughput limit in messages/sec?

**Exercise 42 — Integrated Design.** Twenty API instances accept orders sharing one database. Requirements: non-negative inventory; retries never double-deduct; bounded RAM queues; updates only against current version. Sketch a design combining **immutable payloads**, **owners/partitions**, **bounded queues**, **transactions/idempotency**, and **crash recovery**, and note one remaining risk.

## 29. Answers and Reasoning

Solutions emphasize **why**, not bare short answers. In real systems, always adjust for exact **ISA, language, runtime, API semantics, and transaction boundaries**.

### 29.1. From Concurrency to Immutability

1. **Yes, there is concurrency** because A and B progress during the same interval via context switching. There is **no parallel execution of A and B simultaneously on one single core**; multi-core hardware is needed for parallel execution.
2. **Updates can still be lost.** Locking each individual read/write does not make the **read–check–write** sequence atomic. This is a **logic-level race condition**; if individual conflicting accesses are properly synchronized under the language's memory model, it is **not necessarily a data race**.
3. One schedule: A reads 0, B reads 0, A computes 1, B computes 1, A writes 1, B writes 1. Final value is **1** because B writes from a stale read, overwriting A.
4. `a=[1,2,3]`. `b=a` creates an **alias** to the same list without copying. Appending via `b` mutates the list `a` references.
5. `a["numbers"]=[1,2]`. `dict.copy()` copies only the **outer dict**, leaving the inner list shared as the **same object**. Use immutable nested fields, deep copies, or strict ownership rules.
6. **No.** A tuple prevents reassigning slots while inner lists stay mutable. Displaying `t` reflects `([1,3],[2])`, even though the tuple object itself was not replaced.
7. The list in `obj.tags` can still be mutated via `append`, `remove`, or item assignment. `frozen=True` blocks attribute reassignment, **not deep mutation** of nested mutable objects.
8. Pure functions on immutable inputs behave deterministically with no global side effects, simplifying unit tests and reasoning. **Limit:** two callers working off the same stale snapshot still race to commit unless arbitrated via CAS, transactions, or a single writer.
9. **No.** Creating an object without later mutation does not automatically guarantee **safe reference publication** across threads in every memory model. Use a **thread-safe queue/channel**, lock, or atomic release/acquire publication.
10. COW copies only when a writer modifies, keeping old versions intact for existing readers. **No**, concurrent writers building new versions still need a **commit protocol** to avoid lost updates.
11. A balanced tree has root-to-leaf height \(\Theta(\log n)\), typically allocating **\(\Theta(\log n)\) new nodes** along the path while sharing untouched subtrees. Complexity differs for non-tree layouts.
12. A produces `remaining=7,version=6`; B produces `remaining=6,version=6`. If B overwrites A, A's `-3` vanishes; if both were accepted, stock should be **3**, not 6 or 7. Version numbers inside data do not automate atomic commits.
13. Threads A and B can both read `version==5` before either writes, then both write updates. True CAS performs **version comparison and swap atomically**, or a DB performs a conditional update inside an appropriate transaction.

### 29.2. Ownership, Queues, and Async Execution

14. **No.** `String` is **moved** into `send`, revoking sender use of `msg`. This enforces type-level ownership transfer, without necessarily copying heap bytes.
15. `&T` is a **shared read borrow** per contract; `&mut T` grants **exclusive mutation** within its lifetime. Safe Rust forbids active conflicting shared and mutable borrows simultaneously.
16. `v.push(3)` may **reallocate** vector memory, dangling `p`. Since `p` is used after `push`, the borrow checker rejects the mutation to prevent a dangling reference.
17. **It can still be moved across threads** if it implements `Send`. `Send` governs cross-thread moves; `Sync` governs **sharing `&T`** across threads safely. Lacking `Sync` does not forbid `Send`.
18. In-process Python queues pass **references**, so the producer could still mutate the buffer post-send, racing with the consumer. Avoid this via **immutable snapshots**, defensive copies, or strict **ownership handoff** where the producer never touches it again.
19. **No.** `Queue.put(my_list)` neither deep-copies nor freezes the list; the queue synchronizes **enqueue/dequeue and queue internals**, not mutations inside sent objects.
20. Have the three threads construct immutable **`Reserve` commands** and put them onto an **owner queue**. Only the owner reads/writes `inventory`, processing sequentially and replying via result channels. Persist via DB transactions if durability is required.
21. Concurrent producers enqueue in unpredictable timing, and multiple callers reading a shared `outbox.get` race over replies. Use **correlation/request IDs** with a dispatcher or per-request reply queue/future rather than outbox order.
22. **Yes.** Consumer A may pull the earlier item and run slowly while consumer B pulls the next item and finishes quickly. **Dequeue order** does not determine **completion/commit order** with multiple consumers.
23. \((700-450)\times12=\boxed{3000\text{ messages}}\) under constant rates and an unbounded queue. Real systems experience variance, backpressure, or errors, so this is an idealized illustration.
24. \(L=\lambda W=200\times0.25=\boxed{50}\) average requests in the system under **steady state and consistent boundaries**.
25. Options include **blocking/waiting** the producer for backpressure (raises producer latency), **failing/rejecting** requests (caller applies retry policy), or **dropping/coalescing** items where acceptable (risks data loss if misused). Never count drops as success.
26. Both coroutines read the same old counter, yield at `await`, and write `old+1` from **that stale snapshot**. A single-threaded event loop does not prevent **race conditions across suspension points**.
27. CPython's GIL is a runtime detail that does not make multi-step read–compute–write operations atomic; I/O and native code can release it, and other Python builds/runtimes differ. Use explicit **synchronization or ownership** matching your invariants.
28. `multiprocessing.Queue` normally serializes/transmits objects over IPC so each side holds independent deserialized objects. It **does not** prevent races in **explicit shared memory**, which still needs cross-process synchronization.
29. While the handler suspends at `await`, the actor can process another message and **change `balance`**. Upon resumption, `balance=100` is stale. Revalidate state/version or isolate commit steps without interleaving gaps.

### 29.3. Protocols and Real-System Guarantees

30. **Prevent double-charging.** Under at-least-once delivery, `ChargeCard` can arrive multiple times; consumers need **idempotency keys**, processed-state lookups, and payment-gateway idempotency so funds are charged once.
31. Stock decremented without saving the ID means a retry **fails to recognize a duplicate** and deducts again. **Commit the state change and idempotency record inside one atomic transaction** or equivalent recovery protocol.
32. **Cannot conclude it failed to write**: the server may have committed while the reply dropped. **Query status by request ID** or retry **with the same idempotency key** per API contract instead of creating a new independent request.
33. `SetPrice(100)` then `ApplyDiscount(10)` gives **90**. `ApplyDiscount(10)` on 80 then `SetPrice(100)` gives **100**. Business logic requires explicit ordering, versioning, or correlation.
34. Pure `+2` and `+3` additions **commute** (both total `+5`). Non-negative conditional withdrawals **do not necessarily commute on acceptance**: with balance 10 and requests 7 and 6, whichever arrives first succeeds while the second is rejected.
35. **Circular wait**: A waits on B while B waits on A, stalling both without mutexes. Fix by **avoiding synchronous circular waits**—use asynchronous messages with correlation IDs and state machines, or introduce an ordered coordinator.
36. **No.** A small `Lock` or language **atomic counter** inside one process is simpler, clearer, and faster than a full actor. Choose based on scope and contention.
37. **No.** MVCC supports snapshot reads, yet anomaly prevention depends on isolation level, locking, and query structure. Verify **conditional updates, locks, isolation, and retries** against business invariants.
38. Rebuilt stock is \(10-2-3=\boxed{5}\). Immutable events preserve history, yet **duplicate**, **misordered**, or invariant-violating appends corrupt state. Command validation, sequencing, and atomic log appends remain necessary.
39. **Target storage** or the authoritative write target must inspect and **reject token=41** once token=42 is active. Leaders comparing tokens only in private RAM cannot stop stale writes reaching storage.
40. \(Speedup(4)\le 1/(0.4+0.6/4)=1/0.55\approx\boxed{1.82}\). Actual speedup may be lower due to communication and overhead.
41. \(4\text{ ms}=0.004\text{ s}\), so \(1/0.004=\boxed{250\text{ messages/sec}}\) sequentially with no overlap and negligible overhead.
42. Sample design:

    - **API layer** validates input (`quantity > 0`), attaches/requires unique `request_id`, constructs **immutable payload** `Reserve`.
    - **Router** shards by `sku` to one **partition/owner** to limit concurrent per-SKU writers.
    - **Bounded queues** exert backpressure or reject load under saturation instead of exhausting RAM.
    - **Owner** executes a **DB transaction**: checks idempotency record, runs conditional update (`remaining >= quantity` and **version check**), persists outcome atomically.
    - **Retries with same ID** return the stored outcome without re-deducting.
    - Durable state uses **persistent DB storage**; acknowledged-but-uncommitted commands require a **durable inbox** or revised ack contract to survive crashes.
    - **Remaining risk:** partition failover could briefly leave two owners or reprocess messages, requiring routing/fencing and DB-level transactional checks; additionally, multi-SKU orders need a cross-shard protocol.

## 30. Self-Assessment Checklist

- [ ] I can distinguish **concurrency** from **parallelism**, and know races happen even on one core.
- [ ] I can trace a **lost update** via a concrete read–compute–write schedule.
- [ ] I distinguish **race conditions** from **data races** under memory models.
- [ ] I recognize **aliasing** creates multiple references to one object.
- [ ] I distinguish **variable reassignment** from **object mutation**.
- [ ] I distinguish **shallow** vs. **deep** immutability.
- [ ] I know tuples and frozen dataclasses can hold **mutable nested objects**.
- [ ] I can write an **immutable value object** and a pure transition function.
- [ ] I understand why immutable snapshots reduce contention across **readers**.
- [ ] I know **safe publication** still requires proper synchronization.
- [ ] I can explain **copy-on-write** and **structural sharing**.
- [ ] I know "persistent data structure" does not mean **fsynced to disk**.
- [ ] I recognize **concurrent writers on one snapshot still risk lost updates**.
- [ ] I distinguish **atomic CAS** from non-atomic check-then-write pairs.
- [ ] I understand **exclusive ownership**, ownership transfer, and read/write borrowing.
- [ ] I understand move, `&T`, `&mut T`, `Send`, and `Sync` concepts in Rust.
- [ ] I know owning an object does not prove **business algorithms** are bug-free.
- [ ] I know **thread confinement** and **single writer** reduce mutable sharing.
- [ ] I can describe an **actor** processing commands and updating private state.
- [ ] I distinguish **commands, queries, and events** in message-driven systems.
- [ ] I know in-process `queue.put(obj)` does not **deep-copy** objects.
- [ ] I distinguish **thread queues, process queues, channels, and network messages**.
- [ ] I understand **FIFO queues** do not guarantee FIFO completion across multiple consumers.
- [ ] I can estimate backlog from **arrival and service rates** in simple models.
- [ ] I choose **bounded queues/backpressure** over unbounded RAM growth.
- [ ] I know **`asyncio` awaits** can create logical race conditions.
- [ ] I never cite the **GIL** as proof that multi-step mutations are thread-safe.
- [ ] I distinguish **send, receive, process, commit, and acknowledge**.
- [ ] I know a timeout does not prove **the request failed to commit**.
- [ ] I understand **at-most-once**, **at-least-once**, and end-to-end limits of **exactly-once**.
- [ ] I know how to design **idempotency keys** and durable deduplication stores.
- [ ] I understand message ordering must be scoped to **business boundaries**.
- [ ] I know actors/queues can still hit **deadlocks, starvation, or bottlenecks**.
- [ ] I can weigh **mutex/atomic/snapshot/actor/transaction** options against requirements.
- [ ] I verify **happens-before, visibility, atomicity, and ordering**.
- [ ] I know **MVCC** gives versioned reads without eliminating all transaction anomalies.
- [ ] I know **event sourcing** stores immutable events while still requiring controlled appends.
- [ ] I understand distributed hosts need **failover, split-brain defense, and fencing tokens**.
- [ ] I recognize services with separate heaps still **share state via a shared DB**.
- [ ] I measure **throughput, latency, queue depth, contention, and copy costs**.
- [ ] I can explain parallel speedup limits via **Amdahl's serial fraction**.
- [ ] I can design a **non-negative, non-duplicating reservation flow** with bounded queues and recovery.

**Core takeaway:** when tasks run concurrently, the hardest question is rarely one isolated computation—it is **who has authority to mutate state, when updates become visible, and whether operations apply in valid order**. **Immutable data** gives readers stable views; **ownership** bounds mutation rights and lifetimes; **message passing** turns interaction into explicit request/reply protocols. Combining these three reduces shared mutable state and clarifies verification, yet **never removes the need for synchronization, version checks, transactions, backpressure, idempotency, and fault recovery**. Solid architecture defines **clear business invariants, authoritative owners, explicit message contracts, and well-guarded commit boundaries** at every layer.
