# Garbage Collection and Distinguishing Reachability from External Resources

> **Chapter:** Programs and Memory  
> **Focus:** Understand why garbage collection (GC) can reclaim unneeded objects in memory, while recognizing that **GC does not guarantee closing files, sockets, releasing locks, or completing database transactions on time**. This lesson connects reference models, lifetimes, collection algorithms, and resource management in real programs.

Consider two Python snippets:

```python
def tao_du_lieu() -> list[int]:
    numbers = [1, 2, 3]
    return numbers


result = tao_du_lieu()
assert result == [1, 2, 3]
```

```python
from io import StringIO

with StringIO("BK-127\n") as stream:
    content = stream.read()

assert content == "BK-127\n"
assert stream.closed is True
```

The first snippet shows an object **can outlive the function call that created it** because the caller retains a reference. The second snippet shows the `stream` object **still has an accessible name** after the `with` block, yet the stream resource was **deliberately closed**.

These are two different dimensions:

- **Reachability of an object in memory** helps a garbage collector identify objects the program might still use.
- **Ownership and state of external resources** govern when files, sockets, locks, connections, or transactions must be closed or returned.

Confusing these two dimensions can yield programs that pass small tests without error yet run out of file descriptors, hold transactions too long, leak connections, or accumulate memory over extended runs.

## 1. Learning objectives

After studying, you can:

1. Distinguish **variable names**, **objects**, **references**, **GC roots**, **reachability**, and **lifetime**.
2. Use object graphs to identify memory regions still reachable by reference paths from roots and regions no longer reachable.
3. Explain why **unreachable** normally means **eligible for collection**, not immediately freed.
4. Describe at a basic level **reference counting**, **mark-and-sweep**, **compacting/moving**, and **generational collection**, along with their trade-offs.
5. Distinguish **memory leaks caused by unintended retained references** from unreachable objects awaiting collection.
6. Understand the role and limits of **weak references**, finalizers, and automatic cleanup mechanisms.
7. Explain why GC does not replace `close`, `finally`, `with`, RAII, `Dispose`, or corresponding resource-return protocols.
8. Design safe lifecycles for files, sockets, locks, DB connections, transactions, iterators, and asynchronous tasks.
9. Analyze the difference among live objects, open resources, and process memory not yet returned to the operating system.
10. Apply ownership diagrams, exercises, bug scenarios, and checklists to choose the right management strategy.

## 2. Three-question map: name, object, and resource

When a program uses a file, we can observe three layers:

```text
Name in program                  Runtime object               External resource
---------------------            ----------------             -------------------
 file ──────────────────────────> File object ────────────────> OS file descriptor
       reference                  manages state                 represents open file

     Name scope                  Reachability/GC               Open / Closed
```

Three questions must be answered separately:

1. **Where can the name `file` still be used?** This is governed by the language's **name scope** rules.
2. **From where is the `File` object still referenced?** This is a question about **object graphs and reachability**.
3. **Has the file descriptor been closed?** This is **operating-system resource state**, which cannot be inferred merely from whether a variable name exists.

### 2.1. Names and objects are not the same

```python
a = ["BK-127"]
b = a

assert a is b

del a
b.append("BK-128")
assert b == ["BK-127", "BK-128"]
```

`del a` removes the name binding `a`, yet the list object remains held by `b`. Thus you cannot say "`a` was deleted, so the list was destroyed."

### 2.2. A live object does not mean the resource is still open

```python
from io import StringIO

stream = StringIO("demo")
assert stream.closed is False

stream.close()
assert stream.closed is True
assert stream is not None
```

The `stream` object can still be referenced and have its `closed` attribute inspected, even though its I/O stream is no longer open for normal reading/writing.

### 2.3. An unreferenced object does not guarantee the resource closed on time

If a programmer relies on the garbage collector eventually destroying a file wrapper, there is **no universal contract** forcing GC to run precisely when the application needs to release the file descriptor. Even when a runtime or library closes on destruction, that timing depends on the execution engine and collection latency.

Therefore, for resources with finite capacity needing **timely** cleanup, use an **explicit** resource management protocol.

## 3. Reference graphs and GC roots

A *tracing* garbage collector typically views memory as a **directed graph**:

- **Nodes** are managed objects.
- **Edges** are references from one object to another.
- **GC roots** are starting points that the runtime considers live/in use.

Example roots include references from active execution frames, static/module data, runtime-held handles, or environment-specific locations. **The exact root set depends on the runtime and collection mechanism**; it is not simply "every name appearing in source files."

### 3.1. A concrete diagram

```mermaid
flowchart LR
    R1["GC root: variable in frame"] --> A["A: list"]
    A --> B["B: record"]
    B --> C["C: string"]
    R2["GC root: module cache"] --> D["D: cache"]
    D --> B
    X["X: node"] --> Y["Y: node"]
    Y --> X
```

In the diagram, A, B, C, and D still have reference paths from roots. Objects X and Y reference each other yet **have no path from any root** reaching them.

To a tracing GC, X and Y are considered **unreachable** and eligible for collection, even though they form an internal cycle.

### 3.2. Reachability is a path property

Given graph \(G=(V,E)\) and root set \(R\subseteq V\), an object \(v\) is *reachable* when:

\[
\exists r\in R\ \text{and a path }r\leadsto v.
\]

The set of objects discoverable by traversing from roots is:

\[
\operatorname{Reachable}(R)=
\{v\in V\mid \exists r\in R,\ r\leadsto v\}.
\]

The remaining set \(V\setminus\operatorname{Reachable}(R)\) comprises objects unreachable under the current model and traversal timestamp.

Crucially: **reachable does not guarantee the application will ever use the object again**. An unbounded cache can hold millions of stale objects with zero remaining business value. GC cannot infer "the programmer no longer wants this data" while valid reference paths remain.

### 3.3. Indirect roots also keep data alive

```python
cache: dict[str, list[int]] = {}


def tao_du_lieu():
    local_data = [1, 2, 3]
    cache["latest"] = local_data


tao_du_lieu()
assert cache["latest"] == [1, 2, 3]
```

After the function finishes, `local_data` is no longer a variable of an active call. Yet module-level `cache` still holds a reference path to the list. That object **does not become garbage** merely because the function that created it returned.

## 4. Reachable, unreachable, live, and garbage: bounded terminology

In GC literature, *live* and *garbage* are used within the collection model. Pay attention to **technical meaning** versus **business usefulness**.

| State | Technical meaning | Guaranteed still useful to business logic? |
| --- | --- | --- |
| Reachable | Has a reference path from roots in the model. | **No.** May be retained unintentionally. |
| Unreachable | No remaining path from roots in the tracing model. | Normal code cannot access it via tracked references. |
| Eligible for collection | Collector may consider freeing when conditions fit. | Does not determine collection timing. |
| Collected/reclaimed | Collector processed and reclaimed the object's space per its mechanism. | Does not guarantee RSS drops immediately. |
| External resource released | File/socket/lock/transaction closed or returned per contract. | Cannot be inferred from GC state. |

### 4.1. An unreachable object is not automatically reclaimed instantaneously

In runtimes with automatic GC, collection can occur when:

- Allocation pressure rises or a threshold is crossed.
- The collector triggers a cycle per policy.
- The runtime runs a background phase.
- A dedicated mechanism processes specific object generations or regions.

Timing and sequence depend on the GC algorithm, runtime, configuration, and system. Programmers **must not assume** "right after `x = None`, all related memory vanishes immediately."

### 4.2. Reachability and liveness under optimization

A variable name still in source scope **is not enough** to assume GC treats it as a root until the end of the block. Optimizing runtimes can recognize an object is no longer needed at specific program points; conversely, runtimes can retain references longer than expected.

Never write logic depending on **the exact moment** the runtime notices an object is unused.

### 4.3. Garbage cannot always rely on final effects

Some languages offer finalizers or notifications when an object is about to be collected. Yet finalizers can be delayed, run in restricted contexts, or not run before process exit. Therefore **never use finalizers as a transaction protocol or timely resource-release mechanism**.

## 5. How does garbage collection differ from manual deallocation?

Common memory management strategies include:

- **Manual management:** code requests allocation/freeing of memory or objects via APIs; easier to control timing yet prone to use-after-free, double-free, or missed frees.
- **Reference counting:** tracks reference links to an object, able to reclaim when strong reference count hits 0; cycles are a separate challenge.
- **Tracing GC:** starts from roots, finds the reachable object graph, and reclaims unreachable regions algorithmically.
- **Static ownership/lifetime management:** language systems use ownership, borrowing, destructors, or RAII to constrain allocation/deallocation.

A runtime may combine multiple techniques. For example, **CPython** primarily uses reference counting paired with a cycle collector; Java/JavaScript typically use families of tracing GCs with runtime-specific designs.

### 5.1. Responsibility does not disappear

GC relieves the burden of deciding **when memory of unreachable objects** can be reclaimed. Yet it **does not automatically verify**:

- Data business rules are right.
- No unintended references retain data.
- File descriptors do not run out.
- Sockets close per protocol.
- DB transactions commit or roll back properly.
- Locks are released before other work blocks.

Automatic memory management **differs from** automatic management of all program resources.

## 6. Reference counting

The basic idea: each object has an appropriate reference count. When a new strong reference appears, the count increases; when a reference is dropped, the count decreases. When the count hits 0 and no other retention mechanism applies, the object becomes eligible to be freed algorithmically.

```text
a ─┐
   ├──> Object O     refcount ≈ 2
b ─┘

del a
   b ───> Object O   refcount ≈ 1

del b
                     refcount ≈ 0
```

This is only a conceptual model. In CPython, there are internal references, immortalized objects in some builds, and other optimizations; **do not treat the diagram as asserting the exact reference count of a specific object**.

### 6.1. Benefits

One strength of reference counting is that many objects can be reclaimed **promptly when references disappear**, without waiting for a full tracing pass. This can make memory behavior more predictable in some scenarios.

However, that behavior is an **implementation detail**; Python as a language does not promise every implementation destroys objects immediately when a local name stops referencing them.

### 6.2. The cycle problem

```python
class Node:
    def __init__(self, name: str) -> None:
        self.name = name
        self.other: Node | None = None


a = Node("A")
b = Node("B")
a.other = b
b.other = a
```

If all external links to A and B are dropped, they still hold references **to each other**. A mechanism checking only "does refcount equal 0?" cannot free this cycle.

Hence refcount-based runtimes often need a **cycle collector** or design rules avoiding unnecessary reference cycles.

### 6.3. Reference counting cost

Maintaining counts incurs overhead on reference assignments and drops, especially in multithreaded systems. Actual performance depends on runtime, optimizations, object kinds, and workload; never conclude refcounting is always fast or always slow.

## 7. Mark-and-sweep algorithm

A simple tracing collector can operate in two phases:

1. **Mark:** starting from GC roots, mark objects reachable along reference edges.
2. **Sweep:** scan the managed region and reclaim unmarked objects.

```mermaid
flowchart TD
    A["Start GC cycle"] --> B["Identify GC roots"]
    B --> C["Traverse graph and mark reachable objects"]
    C --> D["Inspect unmarked objects"]
    D --> E["Reclaim eligible regions"]
    E --> F["Prepare next cycle"]
```

### 7.1. Pseudocode model

```text
marked = empty set
stack = all_gc_roots

while stack is not empty:
    obj = pop(stack)
    if obj in marked:
        continue
    add obj to marked
    for child in strong_references(obj):
        push(stack, child)

for obj in managed_heap:
    if obj not in marked:
        reclaim_if_allowed(obj)
```

This pseudocode illustrates a **simple sequential tracing GC**. Real runtimes must also handle objects mutated while GC runs, weak references, finalizers, special objects, and memory representation strategies.

### 7.2. General complexity

In a simple graph model, a reachability traversal can take \(O(V_r+E_r)\), where \(V_r\) is the number of reachable objects and \(E_r\) is the number of reference edges between them. The sweep phase may scan another managed object region depending on heap layout.

This is a theoretical model, **not a direct latency prediction formula** for every JVM or JavaScript engine. Actual cost also depends on generations, heap size, object distribution, and concurrent execution mechanisms.

### 7.3. What pure reference counting misses, tracing GC catches

When cycle A ↔ B has no root pointing to it, marking from roots **never reaches A or B**. Thus a tracing algorithm identifies the whole cycle as unreachable.

Yet an object held by a module cache remains reachable: **tracing GC cannot know the business intent of a cache** to free it automatically.

## 8. GC variants: compaction, generations, and concurrent execution

Not every tracing collector merely marks and sweeps. Real systems also optimize **latency**, **throughput**, **fragmentation**, and **resilience under memory pressure**.

### 8.1. Mark–compact and moving collectors

After allocating and freeing for a while, free memory can fragment into small gaps:

```text
Before:
| A | free | B | free | C | free | free |

After compaction (model):
| A | B | C |          contiguous free space  |
```

A **mark–compact** or **moving GC** can relocate live objects while updating necessary references. The goal is reducing fragmentation, enabling contiguous bump allocation, or improving heap efficiency.

However, **moving objects** cannot be ignored by native code: the runtime and native FFI boundary must ensure references/handles remain valid under their rules. Never hold a raw "pinned" memory address of a movable object unless the API guarantees pinning.

### 8.2. Generational GC

Many workloads tend to **create many short-lived objects** while retaining fewer long-lived objects. That motivates generational collectors:

```text
New objects
       |
       v
  Young generation
    |          \
 Collected    survives rounds
    |               |
    v               v
 Reclaimed     promoted / per policy
                    |
                    v
            Older generation
```

In a given design, the runtime may collect the young region more often and the old region less often. However:

- There is no fixed universal number of generations across all runtimes.
- "A long-lived object" does not mean it is **never** reconsidered by GC.
- Generational strategies and promotion timing vary by implementation and version.

For instance, "short-lived objects are reclaimed early" is a common **workload characteristic**, not a theorem for every program.

### 8.3. Stop-the-world, incremental, and concurrent GC

A collector must account for reference graph changes while the application runs. Several strategies exist:

| Strategy | Idea | Common trade-offs |
| --- | --- | --- |
| Stop-the-world | Pause one or more application threads to perform a GC phase. | Easier state consistency during pause, yet creates **pause latency**. |
| Incremental | Split GC work into small steps interleaved with application execution. | Reduces single pause duration, adds coordination work. |
| Concurrent | Perform part of GC concurrently with the program. | Reduces pauses in some phases, requires tracking reference changes. |
| Generational | Focus collection on age regions per policy. | Cuts routine work when assumptions hold, adds complexity. |

A runtime can **combine** strategies, such as generational plus concurrent. Naming a strategy is insufficient to predict latency for a concrete application.

### 8.4. Why are write barriers needed?

Suppose the collector is traversing the graph from roots while an application thread **updates a reference**: object A previously did not point to B, and now creates edge A → B.

If GC does not coordinate with that update, it could mis-mark the reachable set. Many concurrent or generational GC algorithms use mechanisms such as **write barriers**, remembered sets, or supplemental marking rules to track required changes.

Writing `a.child = b` in application code does not mean manually calling a "barrier"; in managed runtimes, the required instrumentation is normally inserted by the execution engine/compiler. This matters when studying runtime internals or native interop.

### 8.5. GC affects latency yet does not guarantee timely cleanup

In low-latency systems, GC pause times can matter. Yet even if a concurrent collector lowers pauses, when a finalizer runs is still **not** a reliable way to ensure "close socket before request deadline."

GC latency and external resource lifecycles are **two distinct problems**.

## 9. End-to-end example: reachable yet no longer useful

A system keeps generated user reports in memory:

```python
reports: dict[str, list[int]] = {}


def create_report(request_id: str) -> None:
    temp = [i for i in range(1000)]
    reports[request_id] = temp


for i in range(5):
    create_report(f"REQ-{i}")

assert len(reports) == 5
```

Each call creates a list and stores it in module dict `reports`. When `create_report` ends, local names leave the call, yet **the global dict retains all lists**.

If production code never evicts old reports and keeps receiving new requests, memory grows with request count. This is a form of **logical leak due to unintended retention**: GC is doing its job accurately — the lists remain reachable.

### 9.1. GC does not know expiration policies

Application policies you can apply:

- Keep at most the N most recent reports.
- Expire by time-to-live (*TTL*).
- Keep reports until downloaded by the user, then delete.
- Persist suitable data externally, keeping only small metadata in memory.

To free memory, **remove unwanted reference paths**. GC cannot know how large a cache should be or how long user data may be retained.

### 9.2. A bounded cache

```python
from collections import OrderedDict


class RecentReports:
    def __init__(self, capacity: int) -> None:
        if capacity < 1:
            raise ValueError("capacity phải dương")
        self.capacity = capacity
        self.items: OrderedDict[str, tuple[int, ...]] = OrderedDict()

    def put(self, key: str, value: tuple[int, ...]) -> None:
        if key in self.items:
            del self.items[key]
        self.items[key] = value
        if len(self.items) > self.capacity:
            self.items.popitem(last=False)


cache = RecentReports(2)
cache.put("A", (1,))
cache.put("B", (2,))
cache.put("C", (3,))

assert list(cache.items) == ["B", "C"]
```

This is a simple **insertion/update-order** eviction policy, not a full LRU since reads do not refresh order. It illustrates **explicit capacity bounding**. When removing entry A, A's data becomes unreachable **provided no strong references exist elsewhere**.

### 9.3. Caches must consider sensitive data

A cache holding tokens, user info, or private query results can retain data longer than permitted by policy. Even an immutable string under automatic GC stays in memory as long as the cache retains it.

**Garbage collection does not replace access control, retention policies, record deletion, or sensitive-data protection.**

## 10. Closures, callbacks, tasks, and generators can keep objects alive long-term

Not only global variables retain strong references. An object can be kept alive through subtler indirect mechanisms.

### 10.1. Closures retain objects from finished functions

```python
def make_searcher():
    catalog = ["BK-101", "BK-102", "BK-103"]

    def contains(book_id: str) -> bool:
        return book_id in catalog

    return contains


searcher = make_searcher()
assert searcher("BK-102") is True
```

`make_searcher` has finished, yet closure `searcher` keeps a reference path to `catalog` because it needs it. The local name no longer appearing on an active call stack **does not make the list vanish**.

### 10.2. Registered callbacks never unsubscribed

```python
callbacks: list = []


def register_callback(user_id: str) -> None:
    user_data = {"id": user_id, "permissions": ["read"]}

    def on_event(event: str) -> str:
        return f"{user_data['id']}:{event}"

    callbacks.append(on_event)


register_callback("U-01")
assert callbacks[0]("LOGIN") == "U-01:LOGIN"
```

`callbacks` retains the closure, and the closure retains `user_data`. If each session registers a new callback without unregistering, session data can stay retained **after the user logs out**.

To manage this cleanly, define when **unregister** is called, or use cancellable subscriptions with explicit lifecycles.

### 10.3. Generators retain state across `yield`s

```python
def partial_sums():
    values = [2, 3, 5]
    total = 0
    for x in values:
        total += x
        yield total


gen = partial_sums()
assert next(gen) == 2
assert next(gen) == 5
assert next(gen) == 10
```

A generator preserves execution state and needed references while suspended. If it holds an open file or DB cursor without being consumed to completion, the resource can **stay held longer than expected**.

### 10.4. Async tasks retain arguments and state

An asynchronous task can live beyond the function that created it, per task management policy. The task can hold request contexts, buffers, or connection clients. Just because local variables in the spawning function left scope **does not mean** related references are cleared.

Clean teardown requires **awaiting completion, cancelling, and releasing resources on exceptions**; do not expect GC to clean up tasks "when idle."

## 11. Weak references: observing without keeping objects alive

A **weak reference** is a reference mechanism **not counted as a strong reference keeping the object alive** by the corresponding collector. It is useful when an application wants to observe whether an object still exists without extending its lifetime merely because a tracking table exists.

In Python, `weakref` supports weak references to certain object types.

### 11.1. An example independent of GC timing

```python
import weakref


class Session:
    def __init__(self, user_id: str) -> None:
        self.user_id = user_id


session = Session("U-01")
weak = weakref.ref(session)

assert weak() is session

strong = session
del session
assert weak() is strong
```

Because `strong` still holds a strong reference, the object is not yet unreachable. The example **deliberately avoids asserting** `weak() is None` immediately after dropping the last reference, because collection timing is not a universal guarantee across all runtimes.

### 11.2. Some types do not support weak references directly

Not every object can be wrapped with `weakref.ref`. For example, Python's built-in `list` **does not normally support direct weak references**.

When tracking library objects, check whether the type supports weak references. Weak references do not turn every data type into a candidate for every cache.

### 11.3. A weak reference can expire between check and use

A sound pattern extracts the object from the weak reference and **holds a local strong reference** while using it:

```python
obj = weak()
if obj is not None:
    print(obj.user_id)
```

Here, local variable `obj` keeps the object alive if lookup succeeds. Never check `weak() is not None` and then call `weak().user_id` a second time assuming the object **must** still exist, especially in concurrent environments or runtimes with concurrent GC.

### 11.4. `WeakKeyDictionary` and `WeakValueDictionary`

Python provides structures such as `weakref.WeakKeyDictionary` and `weakref.WeakValueDictionary`, using weak references for keys or values per contract.

They are useful for attaching metadata to objects without keeping every object alive simply because the metadata map exists. However:

- Key/value objects must support weak references as required.
- Table size can change due to GC.
- Weak maps must not be treated as **durable** storage.
- Equality, identity, and hashability rules must be respected.

Weak references fit **observer/secondary cache relationships**, not as the sole mechanism keeping a resource alive that business logic must keep until completion.

## 12. Finalizers: "end-of-life" cleanup is not a scheduled appointment

A **finalizer** is a mechanism running code tied to an object being reclaimed or becoming unused per runtime rules. Languages/runtimes may offer destructors, cleanup callbacks, or `weakref.finalize`.

However, finalizer execution timing is **not necessarily deterministic**, and whether it runs before process exit also depends on context.

### 12.1. Why not rely on finalizers as the primary way to close files?

Suppose a service opens 10,000 short-lived files and drops references to wrappers, hoping "GC will close them." Problems that can arise:

1. GC has not run before the file descriptor limit is hit.
2. Wrappers remain reachable via caches, callbacks, or tracebacks.
3. The runtime has not reclaimed objects due to remaining paths or GC policy.
4. Closing happens on another thread/phase, hitting restrictions on unsafe operations there.
5. Closing order depends on other objects, yet finalizers do not guarantee a suitable order.

Some runtimes **may** release underlying resources when an object is destroyed; that is a **fallback safety net**, not a substitute for explicit lifecycle management in the program.

### 12.2. Caution with Python `__del__`

In Python, `__del__` involves subtleties around execution order, exceptions, references, and shutdown. Do not place critical business logic — such as committing transactions, sending payment confirmations, or timely lock release — solely inside `__del__`.

An exception raised inside `__del__` does not normally propagate like a regular error to callers to handle. Reliability of finalizer-driven cleanup is therefore lower than explicit structured cleanup paths.

### 12.3. `weakref.finalize` also does not replace lifecycle management

`weakref.finalize` registers a callback when an object is collected per tool rules. Considerations remain:

- The callback runs only if the corresponding condition actually happens.
- The callback must not accidentally keep the target object alive via a strong reference.
- On sudden process exit, there is no guarantee all callbacks run.
- Cleanup requiring specific ordering or error handling should be managed explicitly.

**Design rule:** a finalizer can be a *safety net*, never the sole guarantee that "transactions roll back" or "locks release upon leaving critical sections."

## 13. Differences among object memory, heap, and process RSS

When observing a system, you may see:

> "Dropped all references to a large list, yet process RAM stays high."

You cannot immediately conclude GC failed.

### 13.1. Memory layers

```text
Application objects
      |
      v
Runtime / memory allocator
      |
      v
Virtual memory regions allocated to process
      |
      v
Physical memory pages managed by OS
```

- **Object memory**: space needed to represent existing objects.
- **Allocator pools/arenas**: regions the runtime retains for future object allocations.
- **Process virtual memory**: the process's virtual address space, which may contain regions not yet backed by resident physical pages.
- **RSS** (*resident set size*): a measurement of resident physical memory for the process as reported by the OS.

### 13.2. Objects reclaimed yet RSS has not dropped

The runtime may hold onto heap regions for **future allocation reuse**. It may also be unable to return partial pages if live objects remain interspersed. Thus object reclamation **does not automatically cause** OS-reported process RAM to drop by the exact object size.

### 13.3. Native memory lies outside ordinary object models

A small Python/Java object can wrap a large native buffer, mmap region, or C-library allocation. Tools measuring only the managed heap may miss native memory entirely.

When an application's RAM climbs, inspect **managed heap, native allocations, mmap, caches, open file/socket/transaction counts**, and allocator policies rather than calling GC repeatedly.

### 13.4. Calling GC manually does not solve everything

Some runtimes expose APIs to trigger/suggest GC. However:

- Reachable objects do not magically turn unreachable.
- The heap may retain empty pools for reuse.
- Native memory and file descriptors are not closed as the application intends.
- Calling GC too frequently can degrade performance.

**Finding the actual retaining reference or resource leak** is usually more effective than forcing repeated GC cycles.

## 14. What are external resources and why do they need separate lifecycles?

In systems programming, **external resources** are resources a program uses via the runtime, OS, or external systems, having their own acquire/use/release protocols.

Examples:

| Resource | On acquiring usage rights | On ending usage contract | Problem if held too long |
| --- | --- | --- | --- |
| File | `open` or file-open API. | `close` or corresponding context manager. | Descriptor exhaustion, unflushed data. |
| Socket | Create/connect or accept connection. | Close per protocol and app requirements. | Descriptor exhaustion, hanging connections, lingering network state. |
| Lock | `acquire` succeeds. | `release` by valid owner. | Other threads block indefinitely, deadlock. |
| DB transaction | Begin or implicit transaction. | Commit/rollback per outcome. | Holds locks, increases contention, incomplete state. |
| DB connection | New connection or borrow from pool. | True close or **return to pool** per contract. | Pool exhaustion, other requests fail to acquire. |
| Cursor/stream | Execute query/read stream. | Close when no longer consuming. | Holds server/buffer or file resources. |
| GPU/native buffer | Allocate memory outside managed heap. | Release/free per API. | Device/native memory exhaustion. |
| Subscription | Register callback/observer. | Unsubscribe when events no longer needed. | Indirectly retains objects, fires outside lifecycle. |
| Child process | Spawn process. | Wait/reap result and release OS handles. | Lingering processes/handles, held OS resources. |

**Not every resource uses `close`.** Locks are released, pools receive returns, transactions commit/rollback, subscriptions unsubscribe. What matters is following the **lifecycle protocol** provided by the resource.

### 14.1. Three distinct moments

For a socket wrapper:

1. **Create the wrapper object** in the runtime.
2. **Connect or begin using** the OS socket.
3. **Close the connection** per protocol.
4. **Wrapper becomes unreachable** and may later be reclaimed by GC.

Steps 3 and 4 are **not necessarily the same event**, and system requirements usually need **step 3 guaranteed on time**, without waiting for step 4.

### 14.2. Resources are finite

A process may have gigabytes of RAM yet only a small finite limit of descriptors, connection pool slots, or GPU memory. Opening many tiny files can still fail with **descriptor exhaustion**, even with plenty of free GC heap.

Thus monitoring **heap usage** alone is insufficient; track **open handle counts, borrowed connections, active transactions, and lock hold times**.

### 14.3. Close cost and timing are part of the design

Closing a resource may need to:

- Flush buffers before closing.
- Commit/rollback.
- Send protocol termination messages.
- Wait for in-flight operations to finish.
- Ensure no other users are still borrowing the resource.

When a class merely "waits for GC," it can hardly control **precisely when** these steps happen or **where close errors** should be handled.

## 15. Managing resources with `try/finally` and `with` in Python

A widely used principle:

> An object or function **receiving ownership of a resource** must have a clear cleanup path, whether work succeeds or fails.

### 15.1. `try/finally` ensures normal cleanup paths run

```python
from io import StringIO

stream = StringIO("A\nB\n")

try:
    content = stream.read()
finally:
    stream.close()

assert content == "A\nB\n"
assert stream.closed is True
```

In normal Python execution, the `finally` block runs on leaving `try`, including exceptions, `return`, or matching control flows. However, it is **not guaranteed** to run if the process is killed abruptly at the OS level, loses power, or the runtime halts without cleanup opportunity.

### 15.2. `with` expresses ownership over an operation scope

```python
from io import StringIO

with StringIO("A\nB\n") as stream:
    content = stream.read()
    assert stream.closed is False

assert content == "A\nB\n"
assert stream.closed is True
```

`with` requires the object to implement the **context manager protocol**, where enter/exit methods manage the resource lifecycle.

Compared to manual `try/finally`, `with` typically:

- Makes **start and end of usage** clear.
- Reduces the chance of forgetting close on an error branch.
- Expresses resource management intent via a standard protocol.

### 15.3. `with` does not create a new name scope

```python
from io import StringIO

with StringIO("BK-127") as stream:
    value = stream.read()

assert value == "BK-127"
assert stream.closed
```

The name `stream` remains accessible in the enclosing scope per Python syntax, yet the stream **is closed**. This is direct evidence for two independent concepts:

\[
\text{Name still visible}\ \not\Rightarrow\ \text{Resource still open}.
\]

### 15.4. Context managers can express any enter/exit rule

Not every context manager closes "a file." A context manager can release a lock, roll back a transaction, record timing, or restore environment variables.

```python
from contextlib import contextmanager

events: list[str] = []


@contextmanager
def managed_demo():
    events.append("acquire")
    try:
        yield "resource"
    finally:
        events.append("release")


with managed_demo() as name:
    assert name == "resource"

assert events == ["acquire", "release"]
```

This example only simulates a lifecycle and **holds no real OS resource**. For real context managers, verify what `__exit__` does, whether it can raise errors, and whether it suppresses exceptions.

### 15.5. Exceptions inside the block must not be silently dropped by accident

```python
from contextlib import contextmanager

events: list[str] = []


@contextmanager
def managed_demo():
    events.append("acquire")
    try:
        yield
    finally:
        events.append("release")


try:
    with managed_demo():
        raise RuntimeError("Simulated business error")
except RuntimeError:
    pass

assert events == ["acquire", "release"]
```

This function uses `finally` and does not swallow the exception. However, a context manager can **deliberately suppress exceptions** per its protocol. Read the contract rather than assuming every `with` propagates errors outward.

## 16. Files and buffers: timely closing vs. waiting for GC

When writing a file, data can traverse multiple buffer layers in the program and OS. When a file wrapper gets garbage-collected is not a suitable mechanism for deciding when writes are complete.

### 16.1. Writing a report file by contract

```python
def save_report(path: str, content: str) -> None:
    with open(path, "w", encoding="utf-8") as file:
        file.write(content)
```

This snippet is an **example**, not running actual I/O in the documentation. `with` ensures the file closes under Python's `open` contract on normal block exit, even if `write` fails.

**Closing does not automatically mean durable physical synchronization** to the storage device. For high durability requirements, study `flush`, `fsync`, write-temp-then-rename strategies, filesystems, and hardware contracts.

### 16.2. Files as an example of "wrapper remains, usage permission ended"

```python
from io import StringIO

with StringIO("data") as f:
    text = f.read()

assert text == "data"
assert f.closed is True

try:
    f.read()
except ValueError:
    pass
else:
    raise AssertionError("Closed stream must reject reads")
```

Wrapper `f` has not vanished. Yet using it to read after closing **violates the resource lifecycle**.

### 16.3. Opening multiple files in a loop

Avoid:

```python
# Poor idea example:
# opened = []
# for path in paths:
#     opened.append(open(path, "r", encoding="utf-8"))
# ...
# wait for GC to clean up file objects
```

If all files do not need to be open simultaneously, scope each file individually:

```python
def read_first_lines(paths: list[str]) -> list[str]:
    result: list[str] = []
    for path in paths:
        with open(path, "r", encoding="utf-8") as stream:
            result.append(stream.readline().rstrip("\n"))
    return result
```

At most one file is opened by this loop at a time in the described flow, assuming each open/close behaves per contract. Real applications also need handling for bad paths, read permissions, oversized files, and input policies.

### 16.4. Each layer has its own responsibility

| Layer | Responsibility |
| --- | --- |
| GC | Manages wrapper object memory once unreachable. |
| File object | Provides read/write operations and manages handle/buffer per API. |
| Context manager | Scopes resource usage lifecycle within a block. |
| Filesystem/OS | Manages handles, caches, and file state per system contract. |
| Application | Ensures valid content, permissions, durability policies, error handling. |

No single layer completely replaces the others.

## 17. Sockets, network connections, and session lifecycles

A socket may be represented by a small program object yet consumes OS resources and protocol state at the remote peer.

### 17.1. Scoped socket management

```python
import socket


def connect_and_read(host: str, port: int) -> bytes:
    # Application code example: no real connection made while reading docs.
    with socket.create_connection((host, port), timeout=5) as sock:
        sock.settimeout(5)
        return sock.recv(4096)
```

`with` on a Python socket closes the socket at block exit. Yet a single `recv(4096)` **does not guarantee reading a complete application message**: networks carry byte streams, so you may receive a partial chunk, hit early EOF, or time out.

Protocol correctness requires defining framing, timeouts, retries, half-closes, or completion messages as needed.

### 17.2. GC does not send business termination messages

An application may need to send `QUIT`, await an ACK, or finish a session before closing the socket. You cannot expect GC to execute an **ordered** and **timely** shutdown merely because a socket wrapper becomes unreferenced.

Closing a connection is a low-level step, not a replacement for application **session-termination semantics**.

### 17.3. Connection pools differ from always closing physically

An HTTP/DB library may use a **connection pool**. When code "closes" a handle, the API may **return the connection to the pool** for reuse rather than closing the underlying TCP connection immediately.

This is reasonable when specified by contract. The programmer must ensure **timely return** so other tasks can borrow the resource.

### 17.4. Concurrency limits and backpressure

Even when every connection is properly closed, opening too many connections **at once** can exceed pool or system limits. You need concurrency limits, timeouts, and backpressure mechanisms when workload demands it.

GC does not replace resource orchestration strategies under heavy load.

## 18. Database connections and transactions must not be conflated

In databases, there are typically two independent yet related lifecycles:

1. **Connection/lease**: permission to use a connection or session.
2. **Transaction**: a group of operations with commit/rollback rules and isolation level.

### 18.1. "Closing a connection" and "committing a transaction" differ

A transaction can:

- Succeed and need **commit**.
- Fail and need **rollback**.
- Time out or lose connection.

Returning a connection to a pool **must not** leave an unfinished transaction in an ambiguous state. Use the library's transaction API to guarantee proper behavior.

### 18.2. Pseudocode with clear completion paths

```text
connection = pool.acquire()
try:
    transaction = connection.begin()
    try:
        check conditions within transaction
        update inventory conditionally
        create borrow record
        transaction.commit()
    except:
        transaction.rollback()
        raise
finally:
    pool.release(connection)
```

This is **pseudocode**, not code applicable verbatim to every driver. Libraries may expose context managers or async APIs instead of those exact method names.

### 18.3. `with connection` does not always mean closing the connection

In several Python database libraries, a context manager around a connection **manages transaction commit/rollback** without **closing the connection** on block exit. Other drivers behave differently.

Thus never say "since we used `with conn`, the connection is definitely closed/returned to the pool." Read the specific driver API docs and, when critical, verify with integration tests.

### 18.4. Read–compute–write still needs concurrency protection

Suppose two requests both execute:

```text
Read available = 1
If available > 0:
    Write available = 0
    Create a borrow record
```

Both can create records even though only one copy remained. Timely connection closing alone does not protect the invariant. You need transactions, constraints, conditional updates, or suitable coordination.

**Lesson:** GC manages wrapper memory; pools manage connection leases; transactions manage consistency; **none can substitute for another**.

## 19. Synchronization locks must be released by control flow, not GC

Suppose a thread acquires a lock before modifying shared data:

```python
from threading import Lock

lock = Lock()
counter = 0


def increment() -> int:
    global counter
    with lock:
        counter += 1
        return counter


assert increment() == 1
```

Python's `Lock` context manager acquires on entry and releases on normal or exception exit per contract.

### 19.1. Why not release locks through GC?

Multiple threads can hold references to a lock object, while **holding the lock** is synchronization state tied to an execution segment. If a thread acquires a lock, pauses, and waits for GC to release it, other threads can block indefinitely.

There is no way for a garbage collector to know **who holds the lock** or **when it is safe to release it**; release must obey the synchronization protocol.

### 19.2. `try/finally` when an API lacks a context manager

```python
lock.acquire()
try:
    # Work with protected data.
    pass
finally:
    lock.release()
```

This is the classic construct ensuring lock release when leaving the protected section. Still, avoid:

- Releasing a lock not successfully acquired.
- Releasing a lock owned by another thread if the lock type forbids it.
- Holding a lock across slow I/O or acquiring another lock without consistent ordering.

### 19.3. Deadlocks can still happen with `with lock`

If two threads acquire locks A and B in opposite orders, they can wait on each other:

```text
Thread 1: holds A, waits for B
Thread 2: holds B, waits for A
```

Context managers guarantee **release on normal exits**, yet cannot resolve a situation where neither thread **can exit the wait**. You need lock ordering, timeouts, or suitable concurrency design.

### 19.4. Distinguishing synchronization resources from object memory

A `Lock` object remaining reachable does not tell you whether the lock state is "unlocked" or "held." Likewise, a lock object being freed from memory does not prove threads coordinated properly to protect data.

Concurrency rules must be analyzed in terms of **execution schedules and invariants**, not merely reachability graphs.

## 20. Generators, iterators, and async tasks: usage scope can extend

### 20.1. A generator can keep a file open while suspended

Consider a function reading a file line by line:

```python
def iter_book_ids(path: str):
    with open(path, "r", encoding="utf-8") as stream:
        for line in stream:
            book_id = line.strip()
            if book_id:
                yield book_id
```

An easily overlooked point:

1. Calling `iter_book_ids(path)` creates a **generator object**; the body has not started running yet.
2. The first consumption step begins execution, opens the file, and reads a line.
3. Each `yield` pauses the function, potentially keeping **the file open** inside the `with` context.
4. Only when the generator finishes or is properly closed/cleaned up does the `with` exit run to close the file.

If a caller reads only the first item and retains the generator in a cache long-term, the file can stay open long-term too. Never assume "the function already yielded, so it finished and closed the file."

### 20.2. Using `closing` for generators supporting `close`

```python
from contextlib import closing


def first_book_id(path: str) -> str | None:
    with closing(iter_book_ids(path)) as rows:
        return next(rows, None)
```

`closing` calls `close()` upon exiting the block, helping a suspended generator execute its `finally`/`with` cleanup under language rules.

This fits when **the caller owns the generator** and must ensure closing even without exhausting it. For async resources, use an appropriate async context manager rather than applying synchronous `closing` mechanically.

### 20.3. Illustration without opening a real file

```python
events: list[str] = []


def generate():
    events.append("start")
    try:
        yield 1
        yield 2
    finally:
        events.append("cleanup")


g = generate()
assert events == []
assert next(g) == 1
assert events == ["start"]

g.close()
assert events == ["start", "cleanup"]
```

If you only instantiate a generator without starting it, the body never runs, so neither setup nor cleanup occurs. **Cleanup paths must be reasoned about according to actual execution state**, not merely the existence of a generator object.

### 20.4. Coroutines and cancelled tasks

In asynchronous programs, a coroutine can suspend at `await` while holding a connection or resource lease. When the task is cancelled, a matching cleanup path is needed:

```python
async def use_remote_resource(resource):
    await resource.acquire()
    try:
        return await resource.perform()
    finally:
        await resource.release()
```

This is **code illustrating a hypothetical resource protocol**. The `acquire`, `perform`, and `release` APIs must be defined by the corresponding library. In real applications, async cleanup itself can fail or be cancelled again, so understand the framework's cancellation policies and protocol.

If the resource supports `async with`, prefer:

```python
async def use_managed_resource(factory):
    async with factory() as resource:
        return await resource.perform()
```

### 20.5. Spawning a task does not mean it finished

A request may spawn a background task. When the HTTP handler returns a response, the task may keep running and holding references to request data, buffers, or connections. Define **who is responsible for awaiting, cancelling, reporting errors, and releasing the task's resources**.

This is a form of **temporal ownership**, which cannot be explained simply by request-local variables leaving scope.

## 21. Managing multiple resources with `ExitStack`

When opening a number of resources known only at runtime, manually nesting `with` statements is awkward. Python provides `contextlib.ExitStack` to manage dynamically entered context managers.

### 21.1. Simulated multi-resource example

```python
from contextlib import ExitStack, contextmanager

events: list[str] = []


@contextmanager
def tracked(name: str):
    events.append(f"open:{name}")
    try:
        yield name
    finally:
        events.append(f"close:{name}")


with ExitStack() as stack:
    first = stack.enter_context(tracked("A"))
    second = stack.enter_context(tracked("B"))
    assert (first, second) == ("A", "B")

assert events == [
    "open:A", "open:B",
    "close:B", "close:A",
]
```

`ExitStack` exits contexts in **reverse order** of entry (LIFO), useful when a resource depends on one opened earlier.

### 21.2. When opening the third resource fails

If the first two resources open successfully and the third fails, `ExitStack` still exits the already-registered contexts **when control leaves the block**. This avoids leaking resources simply because **partial** initialization failed.

However, if the third resource fails **before registering its cleanup**, that third resource library remains responsible for cleaning up its own incomplete internal allocations. `ExitStack` cannot know about internal handles it never received.

### 21.3. Rule for systems with multiple owners

When an object is shared across multiple components, a key design question is:

> "Who is the final owner with the right to close the resource and the responsibility to ensure no component uses it afterward?"

For pools, each borrower is responsible for **returning the lease**, while the pool manages the physical connection's lifecycle. For files passed across functions, explicitly state whether the function **borrows** the stream or **takes ownership** of it.

## 22. Multiple languages, multiple resource-release protocols

Different languages use different mechanisms to manage **object memory** and **lifecycled resources**.

### 22.1. C++: RAII

**RAII** (*Resource Acquisition Is Initialization*) ties resource ownership to an object's lifetime. Destructors of automatic-storage objects run on scope exit per C++ semantics, including during exception stack unwinding.

```cpp
#include <fstream>
#include <string>

std::string first_line(const std::string& path) {
    std::ifstream stream(path);
    std::string line;
    std::getline(stream, line);
    return line;
} // stream's destructor releases the handle per contract.
```

Real-world systems need open/read error checks too. RAII does not mean every I/O operation succeeds or data is durably persisted.

### 22.2. Rust: ownership and `Drop`

Rust uses its ownership system to govern many resource lifecycles. Objects can clean up via `Drop` when their owner reaches the end of its lifetime.

```rust
use std::fs::File;
use std::io::{self, Read};

fn read_file(path: &str) -> io::Result<String> {
    let mut file = File::open(path)?;
    let mut text = String::new();
    file.read_to_string(&mut text)?;
    Ok(text)
} // File is dropped when leaving appropriate ownership scope.
```

However, `Drop` does not guarantee every resource closes promptly if retained by a long-lived owner. Cyclic structures using `Rc` can also keep data in memory. Operations like flush, commit, or protocol shutdown may need explicit methods capable of returning errors.

### 22.3. Java: `try-with-resources`

Java supports `try-with-resources` for objects implementing `AutoCloseable`:

```java
import java.io.BufferedReader;
import java.io.FileReader;
import java.io.IOException;

public final class ReportReader {
    public static String readFirstLine(String path) throws IOException {
        try (BufferedReader reader = new BufferedReader(new FileReader(path))) {
            return reader.readLine();
        }
    }
}
```

Resources in the block close per contract on block exit, including appropriate exception paths. **The JVM garbage collector still manages object memory**, while closing `reader` follows an **explicit** rule expressed by the program.

### 22.4. C#: `using` and `IDisposable`

In C#, objects implementing `IDisposable` can be released under a `using` lifecycle:

```csharp
using System.IO;

public static class ReportReader
{
    public static string ReadFirstLine(string path)
    {
        using var reader = new StreamReader(path);
        return reader.ReadLine() ?? "";
    }
}
```

`using` invokes the appropriate dispose mechanism while the .NET garbage collector manages managed object memory under its own policy. Async resources can use protocols like `IAsyncDisposable` where supported.

### 22.5. JavaScript: GC and resource cleanup

Mainstream JavaScript runtimes have GC, yet file/socket/subscription APIs still have their own termination protocols; in web environments, handle unsubscribing listeners, closing connections, or aborting tasks.

```javascript
const controller = new AbortController();

try {
  // Example: an API accepting signal.
  // const result = await fetch(url, { signal: controller.signal });
} finally {
  controller.abort();
}
```

`AbortController` supports cancellation signals for APIs accepting `signal`, **not a generic command closing every JavaScript resource**. `FinalizationRegistry` must not be relied upon as a timely cleanup guarantee.

### 22.6. Mechanism comparison table

| Language/environment | Ordinary object memory | Typical resource mechanism |
| --- | --- | --- |
| Python/CPython | Reference counting and cycle handling; do not rely on universal destruction timing across all Pythons. | `with`, `try/finally`, `close`, `async with`. |
| Java/JVM | Tracing GC per runtime. | `try-with-resources` and `AutoCloseable`. |
| C#/.NET | Managed GC. | `using`, `IDisposable`, `IAsyncDisposable`. |
| C++ | Multiple storage durations, manual allocation, and RAII objects. | Destructors, smart pointers, scope guards. |
| Rust | Ownership and lifetimes with `Drop`. | RAII-style scope/`Drop`, explicit flush/commit methods per API. |
| JavaScript | Engine GC. | Explicit unsubscribe/close/abort and corresponding API protocols. |

**Do not infer solely from "the language has GC" that resources are freed late; nor infer from "the language has RAII" that an application cannot hold resources too long.** Every mechanism has its own guarantee scope.

## 23. Resource lifecycles as a state machine

One way to avoid mistakes is modeling resources via **valid states**:

```mermaid
stateDiagram-v2
    [*] --> New
    New --> Acquired: acquire/open succeeds
    New --> Failed: acquire/open error
    Acquired --> InUse: operation starts
    InUse --> Acquired: operation ends
    Acquired --> Released: close/release
    InUse --> Released: cleanup on exit
    Failed --> [*]
    Released --> [*]
```

In specific APIs, additional states like **Closing**, **HalfClosed**, **ReturnedToPool**, **FailedCommit**, or **Cancelled** may exist.

### 23.1. Lifecycle invariants

Examples of conditions to uphold:

- A resource **may only be used** while in a usage-permitted state.
- A lease **is returned** when the owner finishes its work.
- A lock must not be **released by an unauthorized party** per lock-type rules.
- A transaction is **committed once** per API without leaving unfinished state outside management scope.
- Every error path after acquiring a resource has an explicit **cleanup or ownership-transfer** policy.

These invariants differ from GC properties:

\[
\operatorname{Reachable}(object)\ \text{does not directly determine}\ 
\operatorname{State}(resource).
\]

### 23.2. Avoiding double-close and use-after-close

Some APIs allow calling `close` multiple times without error (*idempotent close*), while others reject it. Do not apply one assumption to all APIs.

For shared resources, if one component closes while another still uses it, **use-after-close** can occur even while the wrapper object stays reachable.

Represent ownership explicitly:

```text
Pool or creator: source owner
       |
       v
Borrower: receives lease for use in a block
       |
       v
Release: returns lease to pool
       |
       v
Pool decides when to close physical connection
```

If a function only **borrows a resource**, its contract should usually state it **does not close** caller-owned resources. If a function **creates and owns a resource**, it should normally close or transfer ownership transparently.

### 23.3. Timeouts do not replace cleanup

A socket with a timeout does not automatically ensure handles are freed; timeouts merely bound certain waits/operations. The program still needs a cleanup path after catching a timeout exception.

Similarly, transaction timeouts help systems protect resources yet do not replace applications handling rollback and connection return per contract.

## 24. Diagnosis: memory leak or resource leak?

When a service degrades or fails after hours of operation, inspect multiple signals:

| Symptom | Hypothesis to check | Measure and analyze |
| --- | --- | --- |
| Managed object count grows steadily | Caches/listeners/closures hold strong references. | Heap snapshots, retaining paths, cache item counts. |
| GC heap dropped yet RSS stays high | Allocator retains regions, fragmentation, native memory. | Heap vs. RSS vs. native allocations. |
| "Too many open files" error | File/socket descriptors not closed promptly. | Descriptor/handle counts, open/close sites. |
| DB pool out of slots | Connection leases not returned or queries too slow. | Active/idle/waiting connections, lease duration. |
| Many hanging transactions | Missing commit/rollback or holding transactions across I/O. | Transaction age, lock waits, DB logs. |
| Threads wait forever | Deadlocks or holding locks too long. | Thread dumps, lock ownership, wait times. |
| Callbacks grow per request | Missing unsubscribe, request data retained by closures. | Subscription counts, reference graphs, session lifecycles. |
| Generators keep files open long-term | Suspended iterators unclosed/unconsumed. | Live iterator counts, stream states, open durations. |

### 24.1. First four diagnostic questions

1. **Which metric is growing?** Heap, RSS, handles, connections, transactions, or queues?
2. **What is the retaining root?** Which root, cache, task, object, or component?
3. **Where is the contractual release point?** Is there `close`/rollback/release/unsubscribe on every exit path?
4. **Under which workload does it reproduce?** Does it grow with request count, errors, time, or data size?

### 24.2. Python memory measurement tools

Python provides `tracemalloc` to track **Python memory allocations recorded by the tracer**, and the `gc` module to interact with aspects of the collector.

Illustrative example:

```python
import tracemalloc

tracemalloc.start()
snapshot_before = tracemalloc.take_snapshot()

data = [i for i in range(1000)]

snapshot_after = tracemalloc.take_snapshot()
top = snapshot_after.compare_to(snapshot_before, "lineno")

# Inspect recorded changes in "top".
# Stop the tool when tracing is no longer needed:
tracemalloc.stop()
```

This is **not a measurement of all process memory**: native allocations, some library buffers, and OS-managed memory may not appear fully. Tracing also adds overhead, so choose environments and sampling strategies appropriately.

### 24.3. Checking resources requires dedicated tools

To diagnose file descriptors, sockets, or transactions, use OS observability APIs, library metrics, DB logs, or corresponding monitors. Managed heap collectors do not necessarily expose sufficient detail on those resources.

In reliability-critical applications, it helps to measure:

- Resources **acquired** and **returned**.
- Hold time of each lease.
- Active and waiting connections in pools.
- Transaction age.
- Live listeners, tasks, and generators by lifecycle.

### 24.4. "Calling GC fixed the error" does not prove the bug is fixed

Suppose handles ran out, and forcing GC caused many wrappers to be reclaimed so handles dropped temporarily. That **does not prove** the program manages resources properly: the failure can return under heavier load or a different runtime.

Fix the **acquire–use–release** path and explain why every normal and error branch returns resources per contract.

## 25. Integrative scenario: book-borrowing report export service

A web system accepts a report export request, queries the DB, and returns CSV. The programmer writes:

```text
request -> open DB connection -> query -> create CSV generator
       -> return generator to HTTP framework
```

The code can "work" when clients read small reports completely. Yet if a client **disconnects partway**, the generator never runs to the end, and the cursor and connection can stay open.

### 25.1. Ownership model

```mermaid
flowchart LR
    H["HTTP request handler"] --> G["CSV generator"]
    G --> C["DB cursor"]
    C --> L["Connection lease"]
    L --> P["DB connection pool"]
```

GC may see the generator and cursor remain reachable because the HTTP framework has not cleared the stream yet. Even once unreachable, **never wait for GC** to return the lease to the pool.

### 25.2. Invariant to preserve

A sound design should uphold the contract:

> "After the response completes, fails, or is cancelled, all cursors and connection leases belonging to the response are closed/returned by their cleanup paths."

This includes **early termination**, not just full data reads.

### 25.3. Separating retrieval, transformation, and completion

One way to structure this:

1. **Acquire:** borrow a connection via the API.
2. **Query:** execute query and create cursor/iterator.
3. **Transform:** turn records into CSV rows, ideally as pure computation on read data.
4. **Stream:** feed rows to the HTTP response, with cancellation/completion detection.
5. **Release:** close cursor and return lease to pool on all supported exit paths.

If the framework provides context managers or lifecycle hooks tied to streaming responses, use **the exact framework API**. Merely wrapping `with connection` inside the handler while **returning a generator to run later** can close the connection too early or return it at the wrong moment.

### 25.4. Both opposite errors can happen

- **Closing too early:** handler leaves `with` before the framework starts consuming the generator; the generator uses a closed connection.
- **Closing too late:** generator stays retained after client disconnect; the pool never receives its lease back.

GC knows nothing of streaming-response contracts and cannot pick the exact point between these two extremes. Lifecycles must be **designed around the framework's async/streaming architecture**.

### 25.5. Scenario testing

A solid integration test suite should cover:

- Exporting a full report.
- Client disconnecting after a few records.
- SQL query throwing midway.
- Formatting a record to CSV failing.
- Timeouts and cancellation.
- Multiple concurrent requests with a small pool.

In every scenario, assert **active leases return to expected baseline**, not only that CSV contents look right on success.

## 26. Exercises and guided solutions

### Exercise 1 — Name deleted, does the object remain?

Consider:

```python
first = [1, 2]
second = first
del first
```

Is the list erased from memory immediately? Is `second[0]` still valid?

**Answer:** `second` still holds a strong reference to the list, so the list remains reachable in the example. `second[0]` is 1. `del first` removes only the `first` name binding; it is not a direct command destroying objects it once referenced.

### Exercise 2 — Tracing a graph with cycles

Given the diagram:

```text
root -> A -> B -> C
             ^    |
             |____|

X -> Y
^    |
|____|
```

Assuming **no other roots**, which objects are reachable?

**Answer:** A, B, and C are reachable from `root`, even though B ↔ C forms a cycle. X and Y are unreachable despite referencing each other. A tracing collector can consider X/Y eligible for collection.

### Exercise 3 — Refcounting and cycles

Why might pure reference counting fail to reclaim X ↔ Y in Exercise 2?

**Answer:** X and Y hold references to each other; reference counts do not drop to 0 even with no path from roots. A cycle-detection mechanism or a structure/strategy avoiding cycles is needed.

### Exercise 4 — Reachable yet useless

An app stores every report in module dict `all_reports` and never deletes entries. After one million requests, is GC buggy if old reports stay on the heap?

**Answer:** you cannot conclude GC is buggy. While the dict remains reachable and holds each report, the report objects remain reachable. This may be an application **cache/retention policy** bug. You need eviction, TTL, capacity bounds, or post-use removal per contract.

### Exercise 5 — Scope vs. reachability

```python
def create():
    data = {"book_id": "BK-127"}
    return data


saved = create()
```

Why does the dict persist after local name `data` finishes its call?

**Answer:** `saved` holds a reference path to the dict. Scope of the name `data` is a different concept from the dict's lifetime.

### Exercise 6 — Object remains, stream is closed

```python
from io import StringIO

with StringIO("abc") as stream:
    result = stream.read()

status = stream.closed
```

What are `result` and `status`?

**Answer:** `result == "abc"` and `status is True`. The name `stream` remains accessible, yet the context manager closed the stream. Closing did not wait for GC to destroy the object.

### Exercise 7 — Can `del` replace `close`?

```python
# Do not treat this as complete resource management:
# f = open(path, "r")
# data = f.read()
# del f
```

Why shouldn't you rely on `del f`?

**Answer:** `del` removes only one binding; the object may still have other references, and GC/finalizers have no universally guaranteed close timing. Use `with open(...) as f` or `try/finally` with `close` per contract.

### Exercise 8 — Does `with` create a new scope?

After the block:

```python
from io import StringIO

with StringIO("X") as f:
    x = f.read()
```

Is name `f` deleted from its enclosing namespace?

**Answer:** no, ordinary `with` blocks do not create a new local scope in Python. `f` remains accessible while the stream is closed. Clearly distinguish **name scope** from **resource lifetime**.

### Exercise 9 — Can you assert a weak ref turned `None`?

```python
import weakref


class C:
    pass


x = C()
r = weakref.ref(x)
del x
```

Can you conclude for sure that `r() is None` on the very next line on every Python runtime?

**Answer:** no. In simple CPython cases it may happen immediately via reference counting, yet collection timing is not guaranteed by the Python language across all implementations. Never rely on that assumption to drive critical resource lifecycles.

### Exercise 10 — Cache using weak references

A table only needs to attach metadata to live session objects without **keeping sessions alive longer**. What mechanism can be considered?

**Solution guide:** weak references or a weak-key map if the object type supports them; safely check whether the object still exists before use. Never use weak references as the sole keeper of a session that business logic requires to stay alive until completion.

### Exercise 11 — Why shouldn't `__del__` commit?

An author places transaction commit inside a transaction object's finalizer "so it won't be forgotten." What are the risks?

**Solution guide:** finalizer timing is nondeterministic; it may be delayed, run in an unsuitable order, or fail to run on abrupt process termination. Commit can also fail and need error reporting. Commit/rollback must happen in **explicit control flow** via the transaction API.

### Exercise 12 — Closing a connection vs. returning to pool

A library returns a handle from a connection pool. What can `close` on the handle do besides closing a TCP connection?

**Answer:** per library contract, it may **return the lease to the pool** so the physical connection is reused. You cannot infer behavior from the method name alone; read the docs and check the lifecycle.

### Exercise 13 — Why `with conn` may not suffice

A DB driver provides a context manager on connections to commit/rollback transactions without closing the connection. After `with conn: ...`, can you conclude the connection was returned to the pool?

**Answer:** no. You need a separate **pool-return/close mechanism**. Transactions and connections are related lifecycles, not identical.

### Exercise 14 — Locks must release on exception

Write a Python snippet ensuring a lock is released if the protected operation throws an error.

**Solution guide:**

```python
from threading import Lock

lock = Lock()
shared: list[str] = []


def append_safe(value: str) -> None:
    with lock:
        shared.append(value)
```

`with lock` manages acquire/release per protocol. Yet if threads acquire multiple locks in inconsistent orders, deadlocks can still happen; `with` alone does not solve all concurrency issues.

### Exercise 15 — Generator opens a file and reads one line

A generator uses `with open(...)` inside and `yield`s each line. The caller calls `next(gen)` once and stores `gen` in a global list. What is the risk?

**Answer:** the generator suspends inside the `with` block, so the file can stay open. The global list keeps the generator reachable; GC will not reclaim it. Manage generator lifecycles and close promptly; consider `contextlib.closing` or a streaming API with clear contracts.

### Exercise 16 — When a generator has not started

```python
events = []


def f():
    events.append("open")
    try:
        yield 1
    finally:
        events.append("close")


g = f()
```

Immediately after `g = f()`, what does `events` contain?

**Answer:** an empty list. The generator body does not execute until consumption begins; there is no "open" yet requiring cleanup.

### Exercise 17 — LIFO of `ExitStack`

You register contexts A then B using `ExitStack`. Upon leaving the block, in what order do they exit?

**Answer:** B then A, following **last-in, first-out**. This is useful when B depends on resource A opened earlier.

### Exercise 18 — Heap drops yet RSS stays high

After a GC cycle, profiler object counts drop sharply yet RSS stays high. Is the runtime definitely leaking objects?

**Answer:** no. The allocator may hold pools/arenas for reuse, there may be fragmentation, or native buffers may remain. Distinguish managed objects, allocators, native memory, and RSS; measure across workloads before concluding.

### Exercise 19 — Pros and cons of moving GC

A collector relocates live objects into contiguous regions. What benefits and challenges must be handled?

**Solution guide:** can reduce fragmentation and facilitate allocation; simultaneously must update references/handles and coordinate with native code and application threads. You cannot hold raw "pinned" addresses unless permitted by the API.

### Exercise 20 — Distinguishing memory leaks from resource leaks

A service reports two metrics:

1. Cached report count keeps growing, consuming more and more heap.
2. Heap stays flat yet active borrowed connection leases rise and the pool runs dry.

Classify both.

**Answer:** (1) may be **unintended retention** (logical memory leak from caching). (2) may be a **resource leak** from unreturned connections or abnormally slow transactions. The two cases require different tools and fixes.

### Exercise 21 — Client disconnects mid-CSV export

A server returns a CSV generator holding a DB cursor. The client closes the connection after 10 rows. What must be verified?

**Solution guide:** whether the framework stops/closes the generator, whether the cursor closes, whether the connection lease returns to the pool, whether the transaction rolls back/completes, and whether active-connection metrics return to baseline afterward. Checking only the 10 sent CSV rows is insufficient.

### Exercise 22 — Inventory invariants cannot be delegated to GC

Two requests both read stock 1 and both update it to 0, creating two records. Does GC catch this bug?

**Answer:** no. This is a concurrency/business-invariant bug. Even when wrapper memory and resources are reclaimed cleanly, the system can still write wrong data; transactions, constraints, and synchronization are needed.

### Exercise 23 — How are C++ RAII and Python `with` similar?

**Solution guide:** both bind resource release to **structured usage lifecycles**. Difference: C++ RAII ties cleanup to the lifetime of the owning object via destructor semantics; Python `with` ties cleanup to exiting the context block, while the object itself may remain reachable afterward.

### Exercise 24 — Do immutable objects guarantee resources closed?

A frozen dataclass has a `connection_id` field or a reference to a file wrapper. Does an immutable record mean the external connection/socket automatically closes on time?

**Answer:** no. Immutability only restricts modifying the object's representation state per its API; external resource protocols and usage lifecycles must still be managed separately.

### Exercise 25 — Design an open–close invariant

An application borrows at most 5 connections from a pool. State an invariant for the lease count.

**Solution guide:** at every valid moment:

\[
0\le\text{active\_leases}\le5.
\]

Each successful acquire increments active count; each successful lease return decrements active count; once all requests finish or cancel and no other task holds a lease, active count should return to 0. Test error paths too.

### Exercise 26 — Which root keeps the object?

A huge object remains alive after deleting its local name. A heap snapshot shows the path:

```text
module.registry -> callback -> closure -> large_object
```

Propose a fix.

**Solution guide:** identify the valid lifecycle of the callback. When no longer needed, unregister it from `registry` or refactor the closure to retain only needed data. Check other references and data policies; calling GC while `registry` still holds the callback does not fix the root cause.

### Exercise 27 — Finalizers and process shutdown

Explain why a cleanup callback running in a finalizer cannot guarantee sending a "transaction completed" message when a server loses power.

**Answer:** the process has no chance to run callbacks during abrupt termination; even on normal exit, finalizer ordering and timing can be unsuitable. Systems need transaction protocols/durable logging and separate recovery designs if completion guarantees are required.

### Exercise 28 — Measuring the wrong metric

A team measures only managed object counts and concludes "no leaks," while the DB pool repeatedly runs out of connections. Where is the reasoning flawed?

**Answer:** managed object count does not directly measure **connection leases**, server state, transaction duration, or descriptor counts. Measure metrics for the actual resource; a stable managed heap is insufficient to conclude all resources are released properly.

## 27. Design and operations checklist

| Question | What to verify |
| --- | --- |
| By which references is the object kept alive? | Reachable from which GC roots, directly or via caches, closures, tasks? |
| Is the object unreachable or merely no longer useful? | Do not confuse "unused" with "unreachable." |
| Which GC model does the runtime use? | Know limits of refcounting, tracing, generational, and finalizers. |
| Are there reference cycles? | Rootless cycles may be handled by tracing/cycle GC; rooted cycles stay alive. |
| Are there weak references? | Never treat a weak ref as proof the object still exists; check safely. |
| Are there finalizers? | Never make them the sole path to commit, roll back, unlock, or close files on time. |
| Where are resources acquired? | Know who owns, who borrows, and how far lifetimes propagate. |
| By which API is the resource released? | `close`, `release`, `dispose`, `commit/rollback`, or pool return? |
| Are `try/finally` or context managers used? | Ensure cleanup on success and normal exception paths. |
| Does the context manager actually do what you imagine? | Check the exact contract; do not assume `with conn` closes connections. |
| Are streams/generators returned for later use? | Do not close too early, and do not keep resources open too long. |
| Are there async tasks or cancellation? | Cleanup must account for cancellation, timeouts, and errors. |
| Are multiple interdependent resources acquired? | Exit in proper order; consider `ExitStack`/scope guards. |
| Are there long-lived locks or transactions? | Track hold age and completion/rollback paths. |
| Are resources bounded? | Limit connections, descriptors, buffers, and concurrency. |
| Are caches/listeners unbounded? | Enforce eviction, TTL, unsubscription, and retention policies. |
| Are managed heap, native memory, and RSS separated? | Avoid drawing wrong conclusions from a single metric. |
| Are resource lifecycles monitored? | Measure active leases, open handles, transaction ages, and failure rates. |
| Are error paths tested? | Test mid-way failures, cancellation, timeouts, bad inputs, and concurrent requests. |
| Is there sensitive data? | Do not retain tokens/user data via caches or callbacks past policy limits. |

## 28. Summary

**Garbage collection** primarily solves managing **object memory** in GC-enabled environments. With a tracing collector, an object is discovered by traversing from **GC roots** along strong references. If no path from roots remains, the object becomes **eligible for collection**, yet there is no universal guarantee it is reclaimed right at the line deleting a name.

Core points to remember:

1. **Name scope differs from object reachability.** A function ending does not destroy objects if results are returned, cached, or captured by closures.
2. **Reachable differs from useful.** GC does not delete stale reports from an unbounded cache while the application still holds references.
3. **Cycles are not necessarily permanent leaks.** Tracing GC or cycle collectors can reclaim islands unreachable from any root, whereas pure reference counting cannot handle every cycle by itself.
4. **Reclaimed objects differ from reduced RSS.** Allocators may keep memory for reuse; native buffers and OS handles must be observed separately.
5. **External resources have separate lifecycles and protocols.** Files need closing, pool connections need returning, transactions need commit/rollback, locks need releasing, and subscriptions need unregistering. None of those actions can be inferred from wrapper reachability.
6. **Finalizers are not scheduled cleanup appointments.** They can be delayed or skipped during abnormal exits; never entrust business guarantees to them.
7. **Ownership and control flow dictate timely cleanup.** In Python use `with`/`try/finally`/`async with` appropriately; other languages provide RAII, `Drop`, `AutoCloseable`, `IDisposable`, and equivalent protocols.
8. **GC does not fix concurrency bugs.** Two requests borrowing the same last item can both pass an inventory check even when all objects are cleanly memory-managed; protecting invariants still needs transactions/constraints and synchronization.

When investigating a "leak" or designing a new API, always ask **three independent questions**:

- **Who still holds a reference path to the object?**
- **How long does this object still need to live and who decides when it is no longer needed?**
- **At what exact point must external resources used by the object be returned, including on errors or cancellation?**

Answering these three questions separately helps you understand GC's true role, avoid confusing memory with OS resources, and build programs with clear, safer data lifecycles running atop operating systems, networks, and databases.
