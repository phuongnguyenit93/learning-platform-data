# Interleaving Order, Race Conditions, and Nondeterminism

Two requests simultaneously mark a lesson as completed. Each request runs the familiar code: read the count of completed lessons, add 1, write the new value. If the initial counter is 5, after two requests we expect it to be 7. Yet sometimes the result is **6**. Nothing is wrong with addition; what went wrong is that **the read and write steps of the two tasks interleaved in an order the author did not account for**.

That is the focus of this lesson:

- **Interleaving:** how the steps of multiple tasks are ordered into a shared execution schedule.
- **Race condition:** the outcome or correctness depends on the relative timing/ordering between insufficiently coordinated operations.
- **Nondeterminism:** the same input and source code can lead to multiple distinct execution traces or observable results due to the scheduler, I/O, synchronization, latency, and external events.

Nondeterminism is **not always a bug**. Two independent jobs can finish in any order and still produce the right outcome. Problems arise when a program **implicitly requires an ordering** with no mechanism guaranteeing that ordering.

In the **Concurrency and Parallelism** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**, we connect computational thinking and program logic with data structures, algorithms, operating systems, networking, and databases. Examples use Python 3 to express synchronization contracts; some data race concepts will be distinguished from the memory models of C/C++ and Java to avoid invalid generalizations.

After this lesson, you can:

1. Trace and enumerate **valid interleavings** of simple tasks.
2. Explain why **a single line of source code** does not equate to **an atomic action**.
3. Distinguish race conditions, data races, lost updates, TOCTOU, and other progress failures.
4. Use **happens-before**, invariants, atomicity, and linearizability to specify correctness.
5. Choose locks, queues, atomic operations, transactions, or message passing at the right boundaries.
6. Distinguish **nondeterministic scheduling** from business outcomes that must remain deterministic.
7. Test buggy schedules rather than merely repeating one lucky run.

## 1. Why Is Execution Order Not Always Fixed?

A sequential program can be read as:

~~~python
x = 2
x = x + 3
y = x * 2

assert y == 10
~~~

In a normal run, each statement uses the previous statement's result per Python semantics. However, when two **flows of control** operate on shared state, we must also consider steps **interleaving between operations**.

~~~text
Task A: read x ── compute ── write x
Task B: read x ── compute ── write x
                     |
           Can interleave in many ways
~~~

The OS can switch the CPU from one thread to another. On multiple cores, two threads can execute truly in parallel. In an event loop, a coroutine can yield control at an `await`. In a network service, two requests can hit two different processes. These mechanisms differ, yet all lead to the same question: **which operation occurs before, which occurs after, and who observes what?**

### 1.1. Concurrency Differs from Parallelism

**Concurrency** is the ability for multiple tasks to make progress or be coordinated over a period of time. **Parallelism** is executing operations simultaneously on multiple processing units.

~~~text
One core, interleaved:
time →
CPU: [A][B][A][B][A][B]

Two cores, parallel:
time →
Core 1: [A][A][A][A]
Core 2: [B][B][B][B]
~~~

**Interleaving does not require multi-core hardware.** Conversely, truly parallel programs must still resolve data dependencies, synchronization, and observable ordering.

### 1.2. Nondeterminism Has Many Sources

Common sources:

- The scheduler picking which task gets the CPU.
- Two tasks completing I/O at different moments.
- The OS waking threads after signals, locks, or sockets.
- The event loop selecting ready tasks.
- The network delivering messages with variable latency.
- Database transactions contending on locks and commits.
- The runtime or hardware performing optimizations permitted by the memory model.

Seeing order A→B in one run never lets you assert **every run** follows A→B.

### 1.3. What Must Still Be Deterministic?

Many applications tolerate variable log order or request completion order, yet still require:

- Two people never receive **the same final seat**.
- A lesson completion is never recorded **twice**.
- Transfers never create negative balances under the contract.
- Uninitialized data is never read.
- `COMPLETED` is never returned before required state commits.

The goal is usually **invariants holding across all permitted execution schedules**, not forcing every schedule to look identical.

## 2. Modeling Vocabulary: Tasks, Operations, Events, and Schedules

To avoid ambiguity, we use:

- **Task:** a unit/stream of work to perform; depending on context, a thread, coroutine, process, or request.
- **Operation:** an action at the granularity fitting the problem, such as reading a variable, writing a variable, receiving a message, or committing.
- **Event:** a specific occurrence of an operation in an execution trace.
- **Schedule:** an ordering of events executed/observed, satisfying required constraints.
- **State:** information at a point in time sufficient to describe the next step's behavior in the chosen model.

### 2.1. One Increment Consists of Multiple Logical Events

In a read–modify–write model, each task incrementing `counter` splits into:

~~~text
R: read counter into local value
C: compute local + 1
W: write result to counter
~~~

For A and B:

~~~text
A: A_R -> A_C -> A_W
B: B_R -> B_C -> B_W
~~~

**Internal program-order constraints** force `A_R` before `A_C` before `A_W`, and similarly for B. Without cross-task synchronization, however, the relationship between an event of A and an event of B may not be guaranteed.

### 2.2. "Atomic Operation" Depends on the Abstraction Level

One line of code may be viewed as one step at the algorithm layer if the contract permits; at the machine layer it may be multiple instructions, and at the hardware layer one instruction can have multiple micro-operations.

**Do not arbitrarily split an operation guaranteed to be atomic into separate observable behaviors**, nor assume an unguaranteed source statement is atomic. Choose **atomicity boundaries** according to the specific language, runtime, library, database, or protocol.

### 2.3. Shared-State Model

Suppose two tasks use a shared counter \(c\) and local variables \(a,b\). An abstract state:

\[
S=(c,a,b,pc_A,pc_B),
\]

where \(pc_A,pc_B\) are the **next step positions** of each task in the model. An event transitions state \(S\) to \(S'\):

\[
S\xrightarrow{\text{event}}S'.
\]

Repeating such state transitions produces an execution trace. A concurrency problem requires examining not just **one trace**, but **multiple valid traces**.

## 3. Core Example: Lost Update When Incrementing a Counter Together

Initially:

\[
counter=5.
\]

Two tasks A and B each want to increment once. Target:

\[
counter_{\mathrm{final}}=7.
\]

Each task performs three steps in the model:

~~~text
local <- counter
local <- local + 1
counter <- local
~~~

### 3.1. A Bug-Free Schedule

~~~text
A_R: read 5
A_C: compute 6
A_W: write 6
B_R: read 6
B_C: compute 7
B_W: write 7
~~~

Final result = **7**.

### 3.2. A Schedule Causing Lost Update

| Step | Task | Event | Value read/computed | `counter` after step |
| ---: | --- | --- | --- | ---: |
| 0 | — | Initialize | — | 5 |
| 1 | A | `A_R` | `a = 5` | 5 |
| 2 | B | `B_R` | `b = 5` | 5 |
| 3 | A | `A_C` | `a = 6` | 5 |
| 4 | B | `B_C` | `b = 6` | 5 |
| 5 | A | `A_W` | Write 6 | 6 |
| 6 | B | `B_W` | Write 6 | 6 |

Final result = **6**; one increment was **overwritten** by a new value computed from stale state. This is a **lost update**.

### 3.3. Why Is It Called a Race?

Two tasks:

1. **Access the same state**.
2. Include at least one **write operation**.
3. Lack a mechanism ensuring each task's read–modify–write **acts as an update free from harmful interleaving**.
4. Have an execution schedule producing a result that violates requirements.

That is a race condition: correctness depends on which operation happens first.

### 3.4. A Python Simulation Intentionally Creating the Interleaving Window

~~~python
import threading

counter = [5]
both_read = threading.Barrier(2)


def unsafe_increment() -> None:
    old = counter[0]
    both_read.wait()        # Both read before either writes
    counter[0] = old + 1


t1 = threading.Thread(target=unsafe_increment)
t2 = threading.Thread(target=unsafe_increment)
t1.start()
t2.start()
t1.join()
t2.join()

assert counter[0] == 6
~~~

`Barrier(2)` forces both threads to read the old value **before either thread writes the result**. Thus the example demonstrates the lost-update schedule deterministically rather than using `sleep` and hoping the scheduler switches at the right moment.

**Use this example only to study the bug:** never use this pattern for business updates. `Barrier` controls the alignment of the two reads in the demo, yet **does not fix the counter's race condition**.

### 3.5. Do Not Infer Atomicity from `+=`

~~~python
counter += 1
~~~

A single line of Python is not proof that the update is **atomic** across every interpreter, object type, extension, and free-threaded configuration. Even if a specific runtime happens to protect one narrow operation, it does not protect a **multi-step sequence** like "check then update."

To guarantee correctness, use a **clearly documented** mechanism such as a lock or an appropriate atomic operation/transaction for the context.

## 4. Counting Interleavings: Why Cases Explode Rapidly

Suppose A has 2 steps ordered `A1 -> A2`, and B has 2 steps ordered `B1 -> B2`. Considering only **interleavings of two event sequences** preserving internal order, there are:

\[
\binom{4}{2}=6
\]

schedules:

~~~text
A1 A2 B1 B2
A1 B1 A2 B2
A1 B1 B2 A2
B1 B2 A1 A2
B1 A1 B2 A2
B1 A1 A2 B2
~~~

If A has \(m\) steps and B has \(n\) steps, the number of interleavings—in the model where each step executes once preserving internal order—is:

\[
N(m,n)=\binom{m+n}{m}
=\frac{(m+n)!}{m!\,n!}.
\]

With two 10-step sequences:

\[
\binom{20}{10}=184756.
\]

And that is with only **two tasks, no conditional branches, and no environmental events**.

### 4.1. Not Every Schedule Produces a Different Result

If A mutates `x` and B mutates `y` independently, many interleavings lead to **the same final state**. Thus:

- **Number of execution schedules** can be huge.
- **Number of distinct outcomes** can be small.
- **Number of intermediate states** depends on data and conditions.

Model-checking tools can exploit **independent/commutative** operations so they need not explore every equivalent order.

### 4.2. Commutativity: Can Two Operations Swap Places?

Two operations \(f,g\) on state \(S\) **commute** with respect to an observation if:

\[
f(g(S))\equiv g(f(S))
\]

where \(\equiv\) means **indistinguishable under the contract**.

For example, updating two independent keys in a map may commute if there are no shared callbacks/side effects. However, "check remaining seats" and "subtract one seat" cannot swap arbitrarily while preserving the reservation condition.

### 4.3. State-Space Explosion

The number of schedules, states, data values, and faults can **explode combinatorially**, making exhaustive exploration of real systems very hard. Thus combine:

- Invariants and local proofs.
- Atomic and synchronized design.
- Schedule-controlled testing.
- Stress/fault injection.
- Model checking when scope is small enough.

Running a test 10,000 times **does not equate to testing all 184,756 schedules**, because the scheduler may repeatedly produce nearly identical patterns.

## 5. Race Condition and Data Race Are Not Synonyms

The two concepts are related yet distinct.

### 5.1. Race Condition at the Behavioral Level

A **race condition** is a situation where behavior/correctness depends on the order or timing between concurrent operations insufficiently controlled by the program. It can occur across:

- Shared memory between threads.
- Files updated by multiple processes.
- Databases with multiple transactions.
- Two requests competing for the same resource.
- Message queues and distributed services.

A race condition can exist **without a C/C++ memory-level data race**.

### 5.2. Data Race at the Memory-Model Level

In memory models like C/C++, **data race** has a formal definition: conflicting accesses to the same memory location by different threads lacking a required synchronization relationship, within the language's rules.

In C/C++, a data race of that kind is **undefined behavior**; you cannot simply reason that the outcome is "just one of several interleavings" under sequential consistency. Compilers can optimize under assumptions violated by programs containing data races.

**Do not mechanically apply C/C++ undefined-behavior conclusions to every language.** Java has its own Java Memory Model; Python has runtime/API rules and varying builds. Evaluating a specific example requires stating **language, memory model, data types, and synchronization primitives**.

### 5.3. Race Condition Without Data Race: Check-Then-Act

Two requests using transactions or individually language-safe reads/writes can still do:

~~~text
Request A: check 1 seat left
Request B: check 1 seat left
Request A: write enrollment
Request B: write enrollment
~~~

This can be a **business/transaction-level race**, even though every DBMS read/write runs via valid APIs with no invalid C/C++ memory access.

### 5.4. Nondeterminism Is Not Necessarily a Race Condition

~~~python
import threading


def say(label: str) -> None:
    print(label)


t1 = threading.Thread(target=say, args=("A",))
t2 = threading.Thread(target=say, args=("B",))
t1.start()
t2.start()
t1.join()
t2.join()
~~~

The print order of A/B may not be guaranteed; that **does not prove a bug** if the contract only requires both messages to print, regardless of order. If the contract requires **A always before B** without synchronization, then the bug is a missing ordering constraint.

### 5.5. A Practical Classification

| Phenomenon | Schedule-dependent? | Necessarily a data race? | What to inspect |
| --- | --- | --- | --- |
| Two threads read–modify–write shared var unlocked | Yes | Depends on language and access types | Synchronization, atomicity |
| Two requests both claim final seat | Yes | Not necessarily | Transactions/constraints |
| Two independent jobs log in varying order | Yes | Not necessarily | Ordering contract |
| One thread waits forever for lock due to deadlock | Possibly | Not necessarily | Wait relations and liveness |
| Output varies due to RNG with changing seed | Can differ | Not directly related | Random source and seed |

## 6. Atomicity: A Sequence of Steps Must Look Like One Action

**Atomicity** is the property that an operation is observed as **an indivisible unit per contract** for the relevant observers.

### 6.1. Non-Atomic Increment

~~~text
read counter
calculate +1
write counter
~~~

If another task is permitted to step between read and write while also using the stale value, the increment **no longer behaves atomically** in the sense of "each increment call is recorded exactly once."

### 6.2. Protecting the Entire Read–Modify–Write with a Lock

~~~python
import threading


class AtomicEnoughCounter:
    def __init__(self, initial: int = 0):
        self._value = initial
        self._lock = threading.Lock()

    def increment(self) -> int:
        with self._lock:
            self._value += 1
            return self._value

    def read(self) -> int:
        with self._lock:
            return self._value


counter = AtomicEnoughCounter(5)

threads = [
    threading.Thread(target=counter.increment)
    for _ in range(2)
]
for t in threads:
    t.start()
for t in threads:
    t.join()

assert counter.read() == 7
~~~

Here, calls to `increment` and `read` **obeying the same lock on the same instance** are serialized with respect to `_value`.

The class name `AtomicEnoughCounter` only expresses **atomicity within the Python class contract**; it does not assert the CPU executes a single atomic instruction. Nor does this lock **automatically manage** other processes or DB records across multiple machines.

### 6.3. An Atomic Operation Is Not Always a Multi-Step Transaction

Even if `counter` supports atomic increments, the sequence:

~~~text
increment counter
append event to log
~~~

can still fail after incrementing and before writing the event. To bind **two updates to succeed or fail together**, you need a **transaction mechanism** or suitable recovery design covering the involved resources.

### 6.4. Atomicity Depends on Who Observes

A write may be atomic to **readers in the same process**, yet not atomic across **a network resource**. A DB transaction may be atomic across rows in the same DB, yet not automatically atomic with an email sent by an external service.

Always state: **which operation is atomic, to whom, and across which resources?**

## 7. Happens-Before Ordering

To reason about multiple tasks, we need an ordering relation stronger than one log happening to print before another.

We write:

\[
a\prec b
\]

to express that event \(a\) **happens-before** event \(b\) in the model used. This relation is built from constraints such as:

1. **Program order** within a task, within relevant semantic scopes.
2. **Synchronization order** created by locks, signals, queues, atomic operations, or corresponding mechanisms.
3. **Transitivity**: if \(a\prec b\) and \(b\prec c\), then \(a\prec c\).

Having no happens-before relation between two events **does not mean they happen at the same physical instant**. It means that from the defined relations we **cannot deduce a mandatory order** between them.

### 7.1. Per-Task Order Diagram

~~~text
Thread A:   A1 --------> A2 --------> A3

Thread B:   B1 --------> B2 --------> B3

Without an A <-> B synchronization edge,
we only know each thread's internal ordering.
~~~

Inter-task ordering can be added when one thread **releases a lock** and another **acquires the lock** per contract, or when passing data through a synchronization primitive with appropriate guarantees.

### 7.2. A Synchronization Constraint

~~~text
Thread A                      Thread B
--------                      --------
write data = 42
release synchronization
                     ---->
                              acquire synchronization
                              read data
~~~

If the primitive is used properly and the memory model specifies **release/acquire synchronization**, modifications to `data` prior to the release can be published to thread B after the acquire under specific guarantees.

**You cannot replace release/acquire with a plain Boolean variable in C/C++ and expect the same effect.** Use documented atomic/lock/condition primitives of the language.

### 7.3. Partial Order Rather Than Always Total Order

Two independent events can be **incomparable under happens-before**. The system therefore forms a **partial order**, not necessarily one forced total order across every event.

A concrete execution schedule is a **linear extension** of those partial constraints in an interleaving model: it picks one valid total order while respecting every mandatory edge.

### 7.4. Semantic Layer Caveat

Exact details of happens-before belong to a **specific memory model**. In C++, Java, JavaScript with SharedArrayBuffer, or Python runtimes, primitives and constraints are not identical.

Use this relation as a **reasoning tool**, yet when writing real code consult the **exact API and language contract**, rather than reasoning from an invented diagram that ignores those rules.

## 8. Sequential Consistency and When Interleaving Models Are Not Enough

**Sequential consistency (SC)** is a model in which outcomes match those produced as if all tasks' operations were interleaved into **a single total order**, respecting each task's own operation order.

### 8.1. An Easy-to-Study SC Model

~~~text
A: store x = 1
A: load y

B: store y = 1
B: load x
~~~

In the SC model, we examine every interleaving keeping **A's store before A's load** and **B's store before B's load**.

Yet in many languages/hardware architectures, unsynchronized accesses to shared memory **do not automatically guarantee SC**. CPUs, compilers, and runtimes can reorder accesses within permitted bounds.

### 8.2. What Observations Does a Memory Model Allow or Forbid?

A **memory model** defines rules about:

- Observable order of loads/stores.
- When one thread's updates become visible to another thread.
- Which synchronization actions establish happens-before.
- Guarantees on atomic operations and memory ordering.

It helps explain why **"I wrote variable A before variable B in source code"** does not guarantee another thread **sees new A as soon as it sees new B** without synchronization.

### 8.3. Do Not Treat Volatile as a Mutex

In C/C++, `volatile` is not a general tool for synchronizing data across threads. It serves other purposes in language semantics, such as accesses treated as observable in appropriate contexts. For shared data across threads, use `std::atomic`, mutexes, or designated primitives.

Similarly, a **memory barrier** does not fix an algorithm that is wrong about atomicity if the program still needs to merge "check–update" into one uninterruptible action.

### 8.4. Claims Not to Make

It is wrong to say:

> "If running 100 times produces the same output, the program is definitely sequentially consistent."

Testing a few schedules does not define a memory model. It is also wrong to say:

> "Seeing a stale value proves RAM is broken."

It could be **a race, missing synchronization, cache/stale state, or a different consistency model**. Identify the storage location, language, API, and observation boundaries.

## 9. Lock Contracts, Critical Sections, and Protection Scope

A **mutex/lock** lets a program define a region where **only the single task holding the lock** enters at a time under the supported mechanism.

### 9.1. Protected Region Must Cover the Full Invariant

Wrong:

~~~python
# Anti-pattern: lock protects only read and write separately, not the update
with lock:
    old = counter[0]

new_value = old + 1

with lock:
    counter[0] = new_value
~~~

Two threads can still read the same `old` and write the same `new_value`. Merely "having a lock somewhere" is insufficient.

Better when a lossless increment is needed:

~~~python
with lock:
    counter[0] = counter[0] + 1
~~~

Lock boundaries must span the **read–modify–write** of the same state.

### 9.2. Is a Longer Critical Section Always Better?

No. Holding a lock too long raises **contention**, reduces parallelism, and risks deadlocks if calling I/O or complex callbacks under the lock.

Practical rules:

- Identify **the invariant to protect**.
- Keep inside the lock the steps that must be atomic for that invariant.
- Avoid unnecessary network/blocking I/O inside the lock.
- Use **snapshots/copies** to run heavy processing outside the lock when the contract permits.

Never optimize by **moving half the update outside the lock** as in the anti-pattern in 9.1.

### 9.3. Locks Protect Data Only Where Followed

A lock works only if **every relevant access path obeys the policy**. If one thread uses the lock while another reads/writes the object directly, invariants can still break.

### 9.4. Acquisition Order for Multiple Locks

~~~text
Thread A: holds L1 -> waits L2
Thread B: holds L2 -> waits L1
~~~

Can cause deadlock. One mitigation is establishing a **global lock acquisition order**:

~~~text
Every code path needing both:
  acquire L1
  acquire L2
  operate
  release L2
  release L1
~~~

This order must be kept across **all relevant code paths**, not just one function.

## 10. Events, Conditions, and Queues: Creating Order Properly

Not every problem needs multiple threads mutating the same object. Often what is needed is **one thread signaling and another waiting**.

### 10.1. Event Signaling Readiness

~~~python
import threading

ready = threading.Event()
result: list[int] = []


def producer() -> None:
    result.append(42)
    ready.set()


def consumer() -> None:
    if not ready.wait(timeout=2):
        raise TimeoutError("Result not ready yet")
    assert result == [42]


t1 = threading.Thread(target=producer)
t2 = threading.Thread(target=consumer)
t2.start()
t1.start()
t1.join()
t2.join()
~~~

By `threading.Event`'s contract, the consumer waits for the flag to be set before processing the result. This is **intentional synchronization** instead of `while not ready: pass`.

If an exception occurs in a thread, `join` does not automatically re-raise it in the calling thread; production code needs an **error propagation** mechanism (e.g., Future, queue, or protected result slot).

### 10.2. Condition Variable: Wait on a Predicate, Not "One Notify"

When using a condition variable, check the **data predicate** inside a `while` loop:

~~~python
import threading

condition = threading.Condition()
items: list[str] = []


def get_item() -> str:
    with condition:
        while not items:
            condition.wait()
        return items.pop(0)


def put_item(item: str) -> None:
    with condition:
        items.append(item)
        condition.notify()
~~~

**Why `while` instead of `if`?** A woken thread may find the predicate **no longer true** because another thread took the item, or due to wakeup mechanics under the API. Always recheck the condition under the lock.

This illustration lacks shutdown, timeouts, backlog bounds, or full multi-consumer handling; those must be added in real systems.

### 10.3. Queue Transferring Item Ownership

~~~python
import queue
import threading

jobs: queue.Queue[int | None] = queue.Queue(maxsize=4)
results: list[int] = []


def worker() -> None:
    while True:
        value = jobs.get()
        try:
            if value is None:
                return
            results.append(value * value)
        finally:
            jobs.task_done()


t = threading.Thread(target=worker)
t.start()
for number in (2, 3, 4):
    jobs.put(number)
jobs.put(None)       # Sentinel
jobs.join()
t.join()

assert results == [4, 9, 16]
~~~

In the example there is only **one worker**, so results follow item receipt order. With multiple workers, completion **can differ in order**; if result order matters, store original indices or design explicit ordering.

Queues decouple producers and consumers, yet **do not automatically provide durability**. An in-RAM queue can lose items on process crash; distributed brokers carry separate ack, redelivery, and ordering contracts.

## 11. Invariants and Correctness Across All Schedules

To verify concurrent program correctness, instead of asking "what did it return this run?", state the **invariant** that must always hold.

### 11.1. Lossless Counter

Given initial \(c_0\), each valid increment request must add 1 exactly once. After \(k\) updates **successful per contract**:

\[
c=c_0+k.
\]

If two calls are both considered successful yet \(c\) only increased by 1, the invariant fails.

### 11.2. Capacity-Bounded Booking

With capacity \(K\) and reserved seats \(R\):

\[
0\le R\le K.
\]

An interleaving producing \(R=K+1\) is a bug even if **every individual request** checked "seats available" before writing.

### 11.3. Related Data Must Be Consistent

Suppose a system maintains:

- Set of enrolled learners \(U\).
- Counter of enrolled learners \(R\).

Invariant:

\[
R=|U|.
\]

If thread A adds a learner to the set while thread B reads the un-updated counter, B may see an **inconsistent snapshot**. If two fields must be read together, the read interface needs a mechanism for **consistent snapshots** or appropriate locks/transactions.

### 11.4. Safety and Liveness

Two important classes of properties:

- **Safety:** bad things never happen. Example: "never issue two bookings for a single seat."
- **Liveness:** good things eventually happen, within progress assumptions. Example: "a valid job eventually gets processed or fails finitely."

Locks can help safety, yet poor design can cause **deadlock**, violating liveness. Timeouts can prevent infinite waits yet do not create update atomicity.

### 11.5. Deterministic Outcomes Despite Nondeterministic Schedules

If operations are synchronized properly, the final counter **always increases by exactly \(k\)**, even if lock acquisition order changes across runs.

~~~text
Schedule A before B -> counter = 7
Schedule B before A -> counter = 7
~~~

**Execution schedules can be nondeterministic while final outcomes remain deterministic.** This is a useful goal for many concurrent programs.

## 12. Linearizability: Behavior as If Each Operation Happened at a Single Point

A strong standard for shared objects is **linearizability**. Intuitively, each concurrent operation appears to take effect **instantaneously at some point between its invocation and its return**, such that:

1. There exists a valid sequential order of operations.
2. That order respects **real-time order**: if operation A returned before B began, A precedes B.
3. Return values match the object's specification.

### 12.1. Counter Example

Suppose two `increment()` calls overlap, each returning the post-increment value:

~~~text
Thread A: call inc ---------------- return 6
Thread B:        call inc -------------- return 7
~~~

For a counter starting at 5, results **6 and 7** correspond to linear order A→B. If A returned 7 and B returned 6, the order could be B→A **if the two calls overlapped in time**.

However, if A already returned 6 before B **even began**, an implementation returning 6 to B violates the atomic increment contract (and linearizability).

### 12.2. Linearization Point

An implementation can have its **linearization point**:

- At an atomic update of a counter.
- At a state mutation under a lock.
- At a commit/compare-and-swap step, depending on the interface.

This point is a conceptual tool for proving **observable behavior**, not necessarily a single source line a debugger can pinpoint in every algorithm.

### 12.3. Linearizability Differs from Serializability

- **Linearizability:** typically concerns operations on a shared object/service and real-time ordering of invocations.
- **Serializability:** in databases, concerns the effect of multiple transactions being equivalent to some serial schedule.

A system may have serializable DB transactions yet **not guarantee strict serializability** or real-time order in the linearizability sense across all distributed APIs. Do not use the two terms interchangeably.

### 12.4. Set Requirements Just Strong Enough

Not every dashboard or log needs linearizability: sometimes **eventual consistency** is acceptable. However, for **ownership of a single slot, financial decisions, and unique locks**, examine invariants and consistency mechanisms at the authoritative source carefully.

The goal is choosing the **right guarantee level for business needs**, rather than applying the strongest level regardless of cost.

## 13. TOCTOU: Valid When Checked Is Not Valid When Used

**Time-of-check to time-of-use (TOCTOU)** is a race condition occurring when a program:

1. Checks a condition on state.
2. Leaves a time gap before acting.
3. Another task mutates that state.
4. Acts based on **stale** information.

### 13.1. A Common Bug Pattern

~~~python
# Illustrative PSEUDOCODE: unsafe under concurrent writers.
if seats_remaining > 0:
    seats_remaining -= 1
    create_enrollment()
~~~

Even if each Python statement executes accurately, two requests can both see `seats_remaining == 1` and **both believe they have the right to take the last seat**.

### 13.2. Checking a File Before Creating It

Another example:

~~~python
from pathlib import Path

path = Path("submission.txt")

# Anti-pattern if the goal is creating a unique file under contention:
if not path.exists():
    path.write_text("first writer", encoding="utf-8")
~~~

Between `exists()` and `write_text()`, another process can create the file. If the requirement is "must not overwrite an existing file," two separate steps lack an atomicity guarantee.

An API with an appropriate **exclusive creation mechanism** fits better here:

~~~python
from pathlib import Path

path = Path("submission.txt")

try:
    with path.open("x", encoding="utf-8") as f:
        f.write("first writer")
except FileExistsError:
    print("File already exists, not overwriting")
~~~

Mode `"x"` requests **exclusive creation** per API contract on supported filesystems. Actual guarantees still depend on the filesystem and environment; writing content **after creation succeeds** can still fail midway, leaving an incomplete file.

### 13.3. Do Not Simply Add a Lock After the Check Step

~~~text
check condition    (outside lock)
acquire lock
write state
release lock
~~~

This pattern can still fail because the condition can change **before acquiring the lock**. A fix is **checking and updating inside the same critical section** when all accessors share the lock:

~~~text
acquire lock
check condition
if allowed:
    update state
release lock
~~~

If the condition lives in a DB or external service, **an in-process RAM lock is insufficient**; use an atomic conditional update/transaction/constraint at the authoritative data source.

### 13.4. Naming the Concept Is Not the Solution

Saying "that's TOCTOU" is only diagnosis. You must pinpoint **where the check-to-use gap lies**, who can interleave there, and which primitive merges **condition and action** into one valid boundary.

## 14. DB Transactions and Interleaving Across Requests

A transaction is not merely SQL statements grouped in one function. A DBMS specifies **atomicity, consistency, isolation, and durability (ACID)** per contract; **isolation** determines which interleavings and observations are allowed.

### 14.1. Lost Update at the Transaction Level

Suppose remaining seats initially equal 1:

~~~text
Transaction A                   Transaction B
-------------                   -------------
SELECT seats -> 1
                                SELECT seats -> 1
compute new seats = 0
                                compute new seats = 0
UPDATE seats = 0
COMMIT
                                UPDATE seats = 0
                                COMMIT
~~~

Both transactions believe they reserved a seat, yet remaining seats decreased only once. Depending on isolation level, locking/MVCC, and SQL statements, the DBMS may **prevent, block, abort, or allow** specific schedules. Do not guess from a generic trace table that all DBMSes behave identically.

### 14.2. Conditional Updates at the Authoritative Source

An illustrative SQL form:

~~~sql
UPDATE courses
SET seats_remaining = seats_remaining - 1
WHERE course_id = :course_id
  AND seats_remaining > 0;
~~~

The application must check the **updated row count** to tell whether a seat was reserved. Combine this with **inserting the enrollment record** in an appropriate transaction and handling conflicts/constraints under concurrent requests.

Avoid doing:

~~~text
SELECT seats_remaining
if > 0 then UPDATE ...      -- split check-then-write
~~~

without protection, as that creates a TOCTOU window.

### 14.3. Isolation Levels Are Not a Simple "Safe" Toggle

Different isolation levels and mechanisms may allow or prevent:

- **Dirty read:** reading uncommitted data from another transaction.
- **Non-repeatable read:** reading the same data twice and getting different values due to another transaction.
- **Phantom:** the set of rows matching a predicate changes.
- **Lost update:** an overwrite erases another transaction's update.
- **Write skew:** transactions modifying different rows based on a snapshot jointly break a multi-row invariant.

Isolation level names and **actual implementations** differ across DBMSes. Some use MVCC, others locking or hybrids. Verify the **exact guarantees of your DBMS** against your business invariants.

### 14.4. Write Skew: Writing the Same Row Is Not the Only Hazard

Suppose a hospital requires **at least one doctor on call**. Doctors A and B are both on call:

~~~text
T1: sees B on call -> sets A off duty
T2: sees A on call -> sets B off duty
~~~

If both transactions read the same stale snapshot and update **two different rows**, the final state can leave **no doctors on call**, even though no two transactions wrote the same row.

This classic example shows that **preventing lost updates on a single row is not enough to protect multi-row invariants**. Suitable isolation and/or locking/constraints are needed to protect "always at least one on call."

### 14.5. Serializable and Retries

A DBMS supporting **serializable transactions** aims to ensure results equivalent to some serial order of committed transactions. Conflicting transactions may be **aborted**, requiring the application to retry cleanly.

When retrying:

- You may need to restart the transaction from the beginning.
- Do not send emails or invoke non-idempotent external APIs inside blindly retried sections.
- Use **idempotency keys/outbox** when side effects span multiple systems.

**Serializable** does not mean every request succeeds immediately or never hits deadlocks/serialization failures.

## 15. Compare-and-Swap, Optimistic Concurrency, and the ABA Problem

Beyond locks, a common synchronization technique is **compare-and-swap (CAS)**. Conceptually:

~~~text
CAS(location, expected, replacement):
    if location still equals expected:
        write replacement via guaranteed atomic mechanism
        return success
    else:
        do not write
        return failure
~~~

### 15.1. A Retry Loop

~~~text
repeat:
    old := atomic_read(counter)
    new := old + 1
until CAS(counter, old, new) succeeds
~~~

If another thread mutated `counter` between the read and CAS, CAS fails; the thread retries with **the new value**. With proper atomic primitives and memory ordering, lost updates can be avoided.

This is **pseudocode**, not a built-in Python `CAS` function for arbitrary objects. A proper implementation requires true atomic APIs of the language/platform, suitable data types, and progress reasoning.

### 15.2. Optimistic Concurrency with Versions

In databases, a common variant uses a **version field**:

~~~text
Read:
  balance = 100
  version = 8

Write:
  UPDATE ... SET balance=120, version=9
  WHERE id=... AND version=8
~~~

If another transaction already changed version from 8 to 9, updating with version 8 fails. The app detects a **conflict** instead of silently overwriting.

~~~sql
UPDATE wallets
SET balance = :new_balance,
    version = version + 1
WHERE wallet_id = :wallet_id
  AND version = :expected_version;
~~~

The application must check **row count**, decide whether to retry or return conflict, and enforce balance/business checks appropriately.

### 15.3. ABA: Returning to the Same Value Does Not Mean State Never Changed

Suppose thread T1 reads value A, then pauses. T2 changes A→B→A. When T1 resumes, CAS checks only **current value**, sees A, and can succeed.

~~~text
T1 reads A
T2 changes A -> B
T2 changes B -> A
T1 CAS expected A -> C (can succeed)
~~~

In some lock-free algorithms using pointers or dynamic structures, state having **changed and reverted** can violate lifetime/graph assumptions even though comparison values match.

Mitigations include **version/tag counters**, hazard pointers, epoch-based reclamation, or suitable memory-management strategies. ABA is not always a bug: it causes trouble only when an algorithm **needs to detect modification history**, not just current value.

### 15.4. Lock-Free Does Not Mean Simpler

Lock-free algorithms can reduce certain blocking patterns, yet require proving:

- Proper atomicity.
- Proper memory ordering.
- No use of reclaimed/expired memory.
- No harmful ABA.
- **Progress** properties (lock-free/wait-free) per applicable definitions.

Do not invent ad-hoc lock-free algorithms merely to "avoid mutexes" when a simple lock already meets correctness and load needs.

## 16. Coroutines and `await` Points: Interleaving Even on One Thread

In Python's `asyncio`, coroutines in an event loop can **yield control** at appropriate `await` points. Thus an async application can have race conditions **even without two OS threads running Python in parallel**.

### 16.1. A Lost Update Example in Async

~~~python
import asyncio


async def unsafe_increment(state: dict[str, int]) -> None:
    current = state["count"]
    await asyncio.sleep(0)      # Intentional yield
    state["count"] = current + 1


async def main() -> int:
    state = {"count": 0}
    await asyncio.gather(
        unsafe_increment(state),
        unsafe_increment(state),
    )
    return state["count"]


assert asyncio.run(main()) == 1
~~~

Both coroutines read `count = 0` before writing because both hit `await asyncio.sleep(0)` after reading, giving the event loop a chance to run the other coroutine. Given how the example is structured and `asyncio.sleep(0)`'s yielding behavior in the runtime used, the illustrated result is 1. Do not assume all event loop scheduling has one absolute fixed order based on this example.

The takeaway is that **both reads can precede both writes** whenever a yield point sits between them.

### 16.2. Using `asyncio.Lock` to Protect State Transitions

~~~python
import asyncio


async def safe_increment(
    state: dict[str, int],
    lock: asyncio.Lock,
) -> None:
    async with lock:
        current = state["count"]
        await asyncio.sleep(0)
        state["count"] = current + 1


async def main() -> int:
    state = {"count": 0}
    lock = asyncio.Lock()
    await asyncio.gather(
        safe_increment(state, lock),
        safe_increment(state, lock),
    )
    return state["count"]


assert asyncio.run(main()) == 2
~~~

`asyncio.Lock` protects the critical region **among coroutines using that same lock within the event loop per that API**. It is **not a cross-process mutex**, nor generally a primitive for synchronizing different OS threads.

### 16.3. Holding a Lock Across `await` Is a Tradeoff

In the example we intentionally put `await` **inside the lock** to prove atomicity across read–yield–write. In production code, avoid holding a lock across a **long network request** if an alternative design works, because it blocks other coroutines needing that state.

Consider:

- Shortening the critical section.
- Taking a snapshot, performing I/O outside the lock, then **rechecking version**.
- Using a single owner task that receives messages.
- Placing updates in the DB if state spans multiple processes.

### 16.4. Cancelling a Coroutine Does Not Undo I/O

If a coroutine is cancelled after sending a request to another server, that server **may still process or have already committed**. Cancellation is an event in the local runtime, not an automatic **network-wide transaction rollback**.

## 17. Data Parallelism: Reductions and Associative Ordering

An aggregation task can often split data into parts, compute in parallel, and then **combine results**.

### 17.1. Integer Sum with Associative Addition

Suppose:

\[
X=[1,2,3,4,5,6].
\]

Split:

\[
S_1=1+2+3=6,\qquad S_2=4+5+6=15.
\]

Total:

\[
S=S_1+S_2=21.
\]

For non-overflowing mathematical integers, addition is **associative** and **commutative**, so regrouping still yields 21.

### 17.2. Floating-Point Is Not Strictly Associative

~~~python
a = 1e16
b = -1e16
c = 1.0

left = (a + b) + c
right = a + (b + c)

assert left == 1.0
assert right == 0.0
~~~

In Python `float` under standard IEEE 754 double behavior, addition order affects rounding. Thus a **parallel reduction** on floating-point numbers can produce **bit-different results depending on grouping order**, even with zero memory race conditions.

### 17.3. Ways to Improve Reproducibility

- Enforce a fixed reduction order.
- Use compensated summation algorithms like Kahan where accuracy requirements apply.
- Use `math.fsum` in Python where appropriate.
- Compare approximations with **properly justified tolerances**, not in place of business consistency.
- Record **seeds, configuration, and grouping order** when reproducibility is needed.

No single method is simultaneously fastest, most accurate, and bit-for-bit deterministic across all architectures.

### 17.4. Not All Operations Commute

~~~text
Append("A"); Append("B") -> ["A", "B"]
Append("B"); Append("A") -> ["B", "A"]
~~~

List appending has **observable ordering**. If outputs must preserve original input order, attach **source indices** and sort/merge by index, or use communication structures guaranteeing order by contract.

### 17.5. Independent Parallel Map Is Easier Than Shared Parallel Updates

If each worker computes `f(x_i)` and writes into **its own slot i** without improper mutable sharing, reasoning is far simpler than all workers updating one unlocked counter/set/list.

Separating **local computation** from a **controlled combine step** is a key principle in parallel algorithm design.

## 18. Deadlock, Livelock, Starvation: Progress Failures Differ from Race Conditions

Not all concurrency bugs are "two threads writing one variable."

### 18.1. Deadlock

~~~text
Thread A holds Lock X -> waits for Lock Y
Thread B holds Lock Y -> waits for Lock X
~~~

If both wait indefinitely with no cycle-breaking mechanism, neither progresses: **deadlock**.

Classic resource deadlock conditions include **mutual exclusion, hold and wait, no preemption, circular wait**. Global lock ordering and clear resource ownership reduce risk.

### 18.2. Starvation

A thread may be repeatedly bypassed because the scheduler/lock favors other threads. Those other threads progress, yet the bypassed thread **fails to complete**.

This is **starvation**, not necessarily deadlock.

### 18.3. Livelock

Two tasks continuously **change behavior to yield to each other** yet keep colliding, completing no work. They may consume CPU or send messages nonstop: **livelock**.

An unbounded retry policy **without backoff** can contribute to similar behavior in distributed systems.

### 18.4. Priority Inversion

A high-priority thread needs a lock held by a low-priority thread. A medium-priority thread keeps running and starves the low-priority thread of CPU needed to release the lock. This is **priority inversion**; some systems use priority inheritance/ceiling to mitigate it.

### 18.5. Safety and Liveness Must Both Be Checked

A design might never miscount (**safety**) because all threads obey lock interfaces, yet if a wait cycle has no exit, requests never complete (**liveness**).

Conversely, removing all locks might boost throughput in a few trials while corrupting data. Never optimize liveness by **sacrificing non-negotiable invariants**.

## 19. Distributed Systems: Causal Order vs. Message Arrival Order

Inside a simple process, we can trace steps under one scheduler. When tasks run across **multiple machines**, there is no single **perfect global physical clock** for all events, and messages suffer latency, drops, or retries.

### 19.1. Lamport's Happens-Before Relation

In distributed system models, causal order is often defined by:

1. Earlier/later events within the same process.
2. **Sending a message** precedes **receiving that same message**.
3. Transitivity.

If neither \(a\prec b\) nor \(b\prec a\) follows, the two events are **causally concurrent**, even if wall clocks attach different timestamps.

### 19.2. Two Messages Can Arrive Out of Order

~~~text
Service A             Network                 Service B
---------             -------                 ---------
send M1  -------------(slow)--------------------\
send M2  ---------(fast)------------------------> receive M2
                                                 receive M1
~~~

This depicts a channel **without cross-message FIFO guarantees**. Specific protocols/channels may offer ordering guarantees, yet **never generalize** from "A sent M1 before M2" to "every consumer in every system receives M1 before M2."

### 19.3. Lamport Clocks

A simple **logical clock** assigns numbers to events:

- Before each internal/send event, increment the local logical counter by rule.
- Attach the logical timestamp to sent messages.
- Upon receiving a message with timestamp \(t\), update the clock to be greater than both local value and \(t\), e.g.:

\[
L_{\mathrm{new}}=\max(L_{\mathrm{local}},t)+1.
\]

If \(a\prec b\), properly assigned Lamport timestamps satisfy:

\[
L(a)<L(b).
\]

**The converse does not hold in general:** \(L(a)<L(b)\) **does not prove** \(a\prec b\). Two concurrent events can also have distinct timestamps.

### 19.4. Vector Clocks Conceptually

A **vector clock** maintains a vector of counters across participants in a model with a fixed membership set. Elementwise comparison helps detect:

- \(V(a)<V(b)\) under appropriate componentwise order: causal relationship.
- Incomparable vectors: concurrent events.

In environments with dynamic membership, large scale, or failures, vector clocks carry higher overhead and management complexity. Do not treat them as **business IDs** or a complete replacement for consensus.

### 19.5. Total Order Is a Protocol Choice

Some systems require all replicas to apply events in **the exact same total order**, e.g., for deterministic state-machine replication. That requires **consensus, leaders, ordered logs, or other protocols** as needed.

A message queue guaranteeing "per-partition order" does not necessarily give **total order across all partitions**. Read the channel's contract and define the **scope of ordering**.

## 20. Message Delivery, Retries, and Side-Effect Races

A queue system may redeliver a message if a consumer crashes before acknowledging.

~~~text
Consumer A receives LessonCompleted(L1)
    |
    v
Write result to DB
    |
    X crashes before ack

Queue redelivers
    |
    v
Consumer B receives LessonCompleted(L1) again
~~~

### 20.1. At-Most-Once, At-Least-Once, and Exactly-Once

Delivery contracts are commonly described as:

- **At-most-once:** does not redeliver more than once within guarantee scope; messages can be lost.
- **At-least-once:** uses retries/redelivery to avoid losing messages under conditions; consumers may receive duplicates.
- **Exactly-once:** "once and only once" only makes sense when **explicitly stating operation scope and system boundaries**; never assume external side effects automatically become exactly-once.

For instance, a broker guaranteeing internal transaction log processing does not mean **sending emails via an external provider** occurs once under every timeout.

### 20.2. Idempotent Operations

An operation \(f\) is idempotent with respect to **observable business state** when:

\[
f(f(S))=f(S).
\]

For example, setting `completed=True` is usually value-idempotent:

~~~text
set completed = true
set completed = true
=> completed stays true
~~~

Whereas:

~~~text
completed_count += 1
completed_count += 1
=> incremented twice
~~~

is not idempotent.

### 20.3. Idempotency Keys

A system can use a stable **event ID/request ID** along with unique constraints/processed markers **inside the appropriate transaction** so a consumer receiving a duplicate message does not repeat business side effects.

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Schema is illustrative. Place processed-event recording and business updates in the **same transaction** whenever possible; recording first and failing the update (or vice versa) can drop work or double-process.

### 20.4. Same ID Yet Different Payload

If a client reuses an idempotency key for two requests with **different contents**, the API needs a clear policy: reject with conflict, return cached result after verifying fingerprint, or another documented rule. Never silently treat two distinct actions as the same command merely because keys collide.

### 20.5. Timeouts Do Not Determine Outcome

If a client times out after sending a write request, the server may:

- Not have received the request.
- Still be processing it.
- Have committed yet lost the response.
- Have failed and will report late.

So client-side status at timeout is **unknown outcome**, not definitely "not written." APIs need **status lookup, reconciliation, or idempotent retries**.

## 21. Other Sources of Nondeterminism Besides Races

Not every difference between two runs is a synchronization bug.

### 21.1. Randomness

~~~python
import random

rng = random.Random(123)
sequence = [rng.randint(1, 6) for _ in range(4)]
~~~

With the same seed and compatible RNG algorithm/environment, a sequence can be reproduced. If multiple threads **share one mutable RNG without clear isolation**, results depend on call order; assign separate seeds/streams or synchronize.

### 21.2. System Clocks

~~~python
import time

timestamp = time.time()
~~~

Output varies with time. Wall-clock time can also be adjusted; for measuring **durations**, monotonic clocks per appropriate APIs are usually needed.

### 21.3. I/O and Environment

Directory listing order, incoming network packets, external API responses, or SQL queries **without ORDER BY** may have no contractually stable order. A query lacking sorting must not be treated as deterministic just because a few trials returned the same order.

### 21.4. Floating-Point

As in Section 17, parallel reduction order on floating-point numbers can produce rounding differences even when workers compute purely on private data with zero lost updates.

### 21.5. Nondeterminism Can Be Acceptable

When loading a group of thumbnails in parallel, downloads may complete in varying orders. If the UI always places them by **position ID** and renders the right image, the contract holds.

Conversely, if the UI appends in completion order when business rules demand original order, that is an **ordering** design bug.

### 21.6. Nondeterminism vs. Unpredictability

**Nondeterminism** in computation models means multiple valid outcomes/paths exist under transition rules. **Unpredictability** is practical: difficulty predicting the actual schedule before running. A system can be deterministic at the full-state level yet **unpredictable** if we do not control the scheduler, network, and clocks.

In proofs, it is crucial to **clearly define which factors belong to inputs/environment**.

## 22. Tracing and Reproducing an Interleaving Bug

Concurrency bugs are hard to find because they appear only in **tiny timing windows**. Simply adding print logs can alter timing and make the bug disappear.

### 22.1. What Should a Trace Record?

A useful test trace includes:

~~~text
event_id
task/thread/process identity
logical operation / resource ID
timestamp or logical sequence when appropriate
observable before/after state
lock acquired/released, message sent/received
transaction begin/commit/abort
request ID / idempotency key
~~~

Do not log **every raw byte**. Guard privacy, tokens, and log volume.

### 22.2. A Reproducible Lost-Update Trace

~~~text
T0 A read count=5
T1 B read count=5
T2 A compute=6
T3 B compute=6
T4 A write count=6
T5 B write count=6
~~~

This is a **minimal schedule** proving the bug. Reducing a long trace down to the **shortest event sequence still triggering the bug** quickly exposes root causes.

### 22.3. Log Timestamps Are Not Strictly Causal Order

In distributed systems, clocks across machines drift, logs buffer, and messages incur latency. Two close timestamps do not establish **happens-before**.

For causal analysis, use request/trace IDs, message IDs, and **send–receive/transaction relationships** rather than sorting all logs by timestamp and assuming that is ground truth.

### 22.4. Deterministic Schedulers in Tests

In small models, we can drive execution directly:

~~~text
Run A until just after read
Pause A
Run B until just after read
Pause B
Resume A to write
Resume B to write
Check invariant
~~~

Controlled-scheduler test tools, barriers, or fault injection help trigger **rare schedules intentionally**. Do not rely solely on `sleep(0.001)` since sleep only nudges timing and cannot guarantee the targeted interleaving.

## 23. Model Checking and Partial-Order Reduction

**Model checking** systematically explores states of a model to verify a logical property, such as **two people never occupy the same seat**.

### 23.1. An Abstract Model

~~~text
Shared state:
    seats = 1
    registered = {}

Task A:
    A1: read seats
    A2: if old > 0 then register A

Task B:
    B1: read seats
    B2: if old > 0 then register B

Invariant:
    size(registered) <= 1
~~~

If checks in A1/B1 are separated from updates in A2/B2, a model checker can find a **counterexample trace** where both read 1 and both register.

### 23.2. Moving from Trace to Design Fix

Once a counterexample appears:

1. Identify **conflicting events**.
2. Identify the **violated invariant**.
3. Pick primitives to **merge/serialize** required operations.
4. Update the model.
5. Recheck all schedules within **the model's scope**.

A "model check PASS" only proves properties within the **stated state space, task count, data bounds, and model assumptions**. It does not automatically prove production code across all external resources is completely bug-free.

### 23.3. Partial-Order Reduction

When two operations are independent and commute, many schedules differ only in their relative order without affecting the checked property. **Partial-order reduction** exploits this to shrink the schedules explored.

For instance, A writing a log completely independent of B's data (with no overlapping side effects in the model) may not need both orderings explored when verifying an invariant on **B's counter**.

### 23.4. Model Checking vs. Randomized Testing

- **Stress testing:** run many times under real load and scheduling.
- **Fuzzing:** vary inputs, schedules, or environment events.
- **Model checking:** systematically explore state/behavior space of a model.

These techniques complement one another. Model checking finds logic counterexamples; stress and integration tests catch issues in real runtimes, DBMSes, and hardware.

## 24. Structured Concurrency Testing

A test suite should check **invariants after every trial**, not merely assert a function returns.

### 24.1. Unit Tests with Intentional Barriers

In Section 3 we used `threading.Barrier` to force two threads to read the stale value, reproducing lost update. That is **deterministic schedule-based testing** for a specific interleaving.

After adding a lock, verify again that:

- Both increments are recorded.
- No deadlock occurs.
- Bounded timeouts trigger if a thread stalls.
- Worker exceptions are captured and fail the test.

### 24.2. Tests Must Not Ignore Worker Errors

A failing thread can raise an exception **on that thread** without making the main thread's `join` re-raise it. With `concurrent.futures`:

~~~python
from concurrent.futures import ThreadPoolExecutor


def compute_square(value: int) -> int:
    return value * value


with ThreadPoolExecutor(max_workers=2) as pool:
    future_a = pool.submit(compute_square, 3)
    future_b = pool.submit(compute_square, 4)

    assert future_a.result() == 9
    assert future_b.result() == 16
~~~

`Future.result()` **retrieves the result or re-raises the task's exception** per contract. Tests that just join threads without checking state can report **false PASSes**.

### 24.3. Stress Testing with Many Tasks

Using the locked counter from Section 6:

~~~python
import threading

counter = AtomicEnoughCounter()
workers = [
    threading.Thread(target=counter.increment)
    for _ in range(100)
]

for worker in workers:
    worker.start()
for worker in workers:
    worker.join()

assert counter.read() == 100
~~~

This verifies one execution schedule with 100 jobs, not all possible schedules. For production code, pair this with **memory-model verification, code review, and proper synchronization primitives**.

### 24.4. Fault Injection

At the service level:

- Crash a worker **after commit but before ack**.
- Send two requests competing on **the same business key**.
- Delay network responses while the server still processes.
- Block the DB briefly then recover.
- Set short deadlines and trigger cancellations.

After each scenario, check **invariants**, retry states, and resource cleanup.

### 24.5. Test Outcomes by Contract, Not Lucky Timing

If two workers handle two independent items, check:

~~~text
set(results) == {result_a, result_b}
~~~

when **order is not part of the contract**, instead of requiring a list in completion order. If order **is required**, design order preservation and test exact order.

Never "fix a flaky test" by deleting important business assertions; distinguish what is **allowed to be nondeterministic** from what **must be deterministic**.

## 25. Process for Designing Reliable Concurrent Programs

A systematic workflow:

### Step 1 — List State and Owners

For example, a course enrollment system has:

~~~text
Course.capacity
Course.seats_remaining
Enrollment(learner_id, course_id)
Request.idempotency_key
Queue.message_id
~~~

For each piece of data, ask **who may update it and where is the authoritative source?** RAM variables alone cannot suffice when multiple processes execute business logic.

### Step 2 — Write Invariants and Operation Contracts

Example:

\[
0\le seats\_remaining\le capacity.
\]

And:

~~~text
register(learner_id, course_id):
  SUCCESS:
    Exactly one valid enrollment exists.
    If newly enrolled, seats_remaining drops exactly once.
  ALREADY_REGISTERED:
    No second enrollment created.
  FULL:
    No new enrollment created.
  UNKNOWN_AFTER_TIMEOUT:
    Client must look up / reconcile by request ID.
~~~

An **unambiguous** return contract guides testing and retry design.

### Step 3 — Pinpoint Contended Operations

Trace out:

~~~text
read seat count
check > 0
insert enrollment
decrement seat count
commit
~~~

Identify **where two requests can read the same state before either writes** and which boundary needs protection.

### Step 4 — Pick the Smallest Sufficient Primitive

| Sharing boundary | Mechanisms to consider |
| --- | --- |
| Coroutines in same event loop | `asyncio.Lock`, queues, state-owner task |
| Threads sharing one process | Mutexes, conditions, thread-safe queues, atomics |
| Separate processes on same host | IPC, shared memory + sync, DB |
| Multiple web service instances | DB transactions, conditional updates, constraints |
| Messages across services | Stable IDs, ordering contracts, idempotency |

Never choose a local lock to protect state that **another process can mutate directly**.

### Step 5 — Clarify Completion Points and Failure Paths

Does "success" mean:

- Computed in RAM?
- Written a row before commit?
- Committed?
- Published an event?
- Consumer acked?
- Client received the response?

These are distinct milestones. Failures or timeouts between milestones lead to **different recovery states**.

### Step 6 — Separate Safety from Liveness

Safety: never exceed capacity. Liveness: valid requests do not wait forever under normal serving assumptions.

A serializable transaction can abort on conflict; **bounded retries with backoff** handle liveness. Uncontrolled retries can cause overload and livelock.

### Step 7 — Optimize Only After Correctness

Only after invariants and primitives are sound should you consider:

- Reducing lock hold times.
- Batching I/O.
- Sharding/partitioning state.
- Adding workers.
- Moving to optimistic concurrency.
- Changing isolation levels with proof that invariants stay protected.

Optimizations can alter **possible interleavings**; re-test invariants after refactoring.

## 26. End-to-End Case Study: Two Learners Booking the Last Seat

An online learning platform opens a course with **capacity 10**, currently leaving **1 seat**. Learners A and B submit enrollment requests nearly simultaneously.

### 26.1. Business Specification

Define:

- \(K=10\): capacity.
- \(E\): set of valid committed enrollments.
- \(R=K-|E|\): remaining seats in a model without cancellations/holds.

Invariant:

\[
0\le |E|\le K,\qquad R=K-|E|.
\]

Also each `(learner_id, course_id)` pair can be enrolled **at most once**.

### 26.2. Wrong Approach: Trusting an In-RAM Snapshot

~~~python
# PSEUDOCODE: two requests on two workers can both read stale state.
course = repository.get_course(course_id)

if course.seats_remaining > 0:
    repository.create_enrollment(learner_id, course_id)
    repository.set_seats(course_id, course.seats_remaining - 1)
~~~

Even if each request is sequentially logical on its own, they can interleave:

~~~text
Time   Worker A                    Worker B
----   -------------------------   -------------------------
t0     read seats=1
t1                                 read seats=1
t2     check 1 > 0 -> true
t3                                 check 1 > 0 -> true
t4     create enrollment A
t5                                 create enrollment B
t6     write seats=0
t7                                 write seats=0
~~~

The outcome has **two new enrollments while the counter decreased only once**, violating both capacity and consistency.

### 26.3. Why Is a Python Lock Alone Not Enough?

~~~python
# Scope illustration only: this lock belongs to ONE process.
with local_lock:
    update_database()
~~~

If the API runs 4 worker processes, each worker has its **own local_lock**. Two requests on two workers can still enter the critical region simultaneously. Place **decision authority** at the DB or a coordinator with a clear contract.

### 26.4. A Conditional SQL Design

Conceptually, the transaction can do:

~~~sql
BEGIN;

UPDATE courses
SET seats_remaining = seats_remaining - 1
WHERE course_id = :course_id
  AND seats_remaining > 0;

-- Application checks exactly 1 row was updated.
-- If 0 rows: reject FULL or classify cause.
-- If 1 row: insert enrollment in the same transaction.

INSERT INTO enrollments (learner_id, course_id)
VALUES (:learner_id, :course_id);

COMMIT;
~~~

A real solution also requires:

- **Unique constraint** on `(learner_id, course_id)`.
- Policy if the learner is **already enrolled**: do not decrement another seat.
- Transaction ensuring that if `INSERT` fails, the decrement in the same transaction **never commits alone**.
- Checking affected row counts and handling conflicts.
- Foreign keys and authorization checks.
- Appropriate isolation/locking on the specific DBMS.

Because `BEGIN/COMMIT` and affected-row syntax vary by driver/DBMS, this SQL snippet is an **illustrative flow**, not a complete production registration function.

### 26.5. Handling Duplicate Registrations

Hypothetical schema:

~~~sql
CREATE TABLE enrollments (
    learner_id VARCHAR(100) NOT NULL,
    course_id VARCHAR(100) NOT NULL,
    enrolled_at TIMESTAMP NOT NULL,
    PRIMARY KEY (learner_id, course_id)
);
~~~

The app can use transactions with protected check/write steps, or idempotent inserts by key updating capacity only when **a genuinely new enrollment occurs**. Never count retried requests as new enrollments.

### 26.6. Linearization Point of "Booking a Seat"

The `register` contract should make competing calls **appear ordered**:

~~~text
register(A) -> SUCCESS
register(B) -> FULL
~~~

or:

~~~text
register(B) -> SUCCESS
register(A) -> FULL
~~~

Both are valid when the requests overlap and business rules do not prioritize A over B. Invalid:

~~~text
register(A) -> SUCCESS
register(B) -> SUCCESS
with only one seat available
~~~

**Who wins between A and B can be nondeterministic**, yet the invariant "never grant more than one seat" must stay deterministic in the sense that it is **always preserved**.

### 26.7. If a Client Times Out

~~~text
Client A sends register(request_id=R1)
       |
       v
Server commits enrollment A
       |
       X response lost
       |
Client A sees timeout
~~~

Client A **cannot conclude it was not enrolled**. The system should permit lookup by request/learner ID and support idempotent retries per contract. Resending with a new request ID when the server fails to detect the existing enrollment can trigger duplicate side effects.

### 26.8. If Emitting an Event After Commit

If successful enrollment must emit `EnrollmentCreated`:

~~~text
commit enrollment
publish event
~~~

A worker can crash between these steps, leaving an enrollment **without its corresponding event**. **Transactional outbox** writes the intent to emit the event in the same DB transaction as business data, and a publisher emits it afterward; consumers must handle redelivery/idempotency.

No single "lock" across DB + broker + email automatically solves every cross-system effect.

### 26.9. Test Suite Must Create Contention

Minimum test cases:

1. Enrolling when exactly one seat remains, two learners submitting concurrently.
2. Same learner sending two concurrent requests.
3. A transaction failing after the update step.
4. Client timing out after commit and retrying.
5. Worker crashing after commit before publish/ack.
6. Multiple server instances across processes/machines.
7. Concurrent capacity edits/cancellations if supported by business rules.

Every test must verify the **final DB state**, unique rows, counters, and response statuses—not merely "no exceptions raised."

### 26.10. Where Is Nondeterminism Permitted?

| Aspect | Can be nondeterministic? | Mandatory invariant |
| --- | --- | --- |
| Whether A or B wins the last seat | Yes, if no priority rule exists | At most one succeeds |
| Log order of the two requests | Yes | Logs retain accurate request IDs |
| Which worker handles each request | Yes | Results map to the right learner |
| Number of times consumer receives message | May duplicate per broker | Business side effects do not duplicate |
| Final `seats_remaining` value | Not arbitrary | Equals \(K-|E|\) |
| Enrollment eligibility | Not arbitrary | Only eligible learners |

Most importantly: **do not try to eliminate all scheduling nondeterminism**, but **constrain observable states to the set of valid states**.

## 27. Common Anti-Patterns and Thinking Errors

| Anti-pattern | Why dangerous? | How to address |
| --- | --- | --- |
| "Re-running without errors means thread-safe." | Buggy schedules may be rare. | State invariants; write conflicting-schedule tests. |
| "A single `+=` line is definitely atomic." | May span multiple steps; runtime/type-dependent. | Use documented atomic/lock primitives. |
| "I put a lock on the write step." | Stale checks/reads outside lock still race. | Put full read–modify–write inside critical section. |
| "In-worker locks protect a shared DB." | Different processes hold different locks. | DB transactions/constraints. |
| "Threads always order like log timestamps." | Logs buffer, schedulers vary, clocks drift. | Use causal edges and trace IDs. |
| "No data race means no race condition." | TOCTOU/transaction races can still happen. | Check business contracts. |
| "Nondeterminism is always a bug." | Independent jobs may finish in any order. | Constrain order only where required. |
| "Locks solve everything." | Deadlocks, contention, process scope, external I/O remain. | Define resource owners and scope. |
| "`volatile` is a mutex." | Does not replace thread synchronization in C/C++. | Use atomics/locks per memory model. |
| "Two consecutive atomics form a transaction." | Interleaving can slip between them. | Protect multi-step invariants via lock/transaction. |
| "Single-threaded async cannot race." | Coroutines yield at `await` between read and write. | Use async locks or owner tasks. |
| "SELECT always returned the same order before." | SQL without ORDER BY has no guaranteed order. | Specify ordering when needed. |
| "Parallel float sums are always bit-identical." | Grouping order changes rounding. | Deterministic reduction if required. |
| "Smaller timestamp means happens-before." | Clocks do not prove causality. | Rely on process order and send/receive. |
| "Timeout means not committed." | Response may be lost after commit. | Lookup/idempotency. |
| "Queue is exactly-once so email sends once." | Queue guarantee does not cover external effects. | Clarify scope, dedupe/reconcile. |
| "Infinite retries ensure liveness." | Can cause overload or livelock. | Backoff, deadlines, failure states. |
| "Model checking PASS means production is 100% safe." | Models have finite scope/assumptions. | Combine with integration tests and design audits. |
| "Passing stress tests proves all schedules right." | Does not cover all interleavings. | Use analysis/invariants and proper primitives. |
| "Optimize by dropping locks before measuring." | Can break invariants. | Correctness first, measure later, refactor with tests. |

### 27.1. A Diagnostic Rule

When an outcome is intermittently wrong, do not stop at asking **"which thread ran first?"**. Ask also:

- **Which operation must act as one unit?**
- **Who else can change state between two steps?**
- **What condition must always hold?**
- **Does the synchronization primitive cover the right scope?**
- **Which completion milestone was actually confirmed?**

These questions shift effort from "tweaking timing luck" to **fixing state models and contracts**.

## 28. Practice Exercises with Guided Solutions

### Exercise 1 — Concurrency or Parallelism?

**Prompt:** One core alternates A, B, A, B. Is this concurrent or parallel?

**Guidance:** **Concurrency**, because two tasks progress interleaved. There is no **physical parallelism** if one core executes one operation at a time in the model.

### Exercise 2 — Interleaving Schedules

**Prompt:** A has two steps A1→A2, B has two steps B1→B2. How many interleavings preserve internal order?

**Guidance:** \(\binom{4}{2}=6\). List the schedules from Section 4 to verify.

### Exercise 3 — Two 3-Step Sequences

**Prompt:** Each task has three steps with no cross-task constraints; how many interleavings exist?

**Guidance:** \(\binom{6}{3}=20\) ways in the model interleaving two fixed sequences.

### Exercise 4 — Lost Update

**Prompt:** `counter=10`; two tasks both read 10, add 1, and write 11. Final value and expected value?

**Guidance:** final 11, expected 12 if both increment requests succeed. This is a **lost update**.

### Exercise 5 — Critical Section Analysis

**Prompt:** Why is locking only the write while reading `old` earlier outside the lock still unsafe?

**Guidance:** both tasks can read the same `old` before either holds the lock, then both write the same result. Lock the **entire read–modify–write**.

### Exercise 6 — Data Race vs. Race Condition

**Prompt:** Two transactions run valid SQL yet both book the final seat. Can this be called a race condition? Is it necessarily a C++ data race?

**Guidance:** It is a **business** race condition if invariants break. It is not necessarily a data race under the C++ memory model.

### Exercise 7 — Log Ordering

**Prompt:** Two independent jobs log A and B in varying order across runs. Is this definitely a bug?

**Guidance:** No. If the contract requires no order, both schedules are valid. If A must precede B, add synchronization or defined ordering.

### Exercise 8 — Atomicity

**Prompt:** An API atomically increments `count`, then writes a log file. Are these two actions automatically one transaction?

**Guidance:** No. Failure can occur between them. Design transactions/reconciliation if log and count must succeed together.

### Exercise 9 — Happens-Before

**Prompt:** If \(A\prec B\) and \(B\prec C\), what can be inferred?

**Guidance:** \(A\prec C\) by **transitivity**. This is not necessarily physical timestamp order across different machines.

### Exercise 10 — No Happens-Before

**Prompt:** Two events have no happens-before relation. Can we assert they occurred at the exact same physical instant?

**Guidance:** No. They simply have **no forced order under the modeled relation**; in a specific run they might occur far apart in time.

### Exercise 11 — TOCTOU

**Prompt:** Why does `if not path.exists(): path.write_text(...)` fail to guarantee unique file creation across processes?

**Guidance:** Another process can create the file between check and write. Use an **exclusive create** primitive with appropriate filesystem semantics.

### Exercise 12 — Protecting Seat Count

**Prompt:** One seat remains; two requests both see 1. State how to avoid granting two seats.

**Guidance:** Perform a **conditional update/transaction** at the authoritative DB, check affected row count, and wrap enrollment creation in the same transaction; add unique constraints where needed.

### Exercise 13 — Write Skew

**Prompt:** Two doctors are on call; each sees the other on call and goes off duty. Both end up off duty. Why wasn't preventing two transactions from writing the same row enough?

**Guidance:** Each transaction modified **a different row** while jointly breaking the invariant "at least one doctor on call." Protect **multi-row invariants** with appropriate isolation/constraints.

### Exercise 14 — Optimistic Concurrency

**Prompt:** Transaction A reads version 5; B commits, changing version to 6. A updates using `WHERE version=5`. What should happen?

**Guidance:** A updates zero rows; the app detects a **conflict**, and per contract either retries or reports conflict.

### Exercise 15 — ABA

**Prompt:** A pointer changes A→B→A before CAS. Why is CAS seeing A insufficient proof that state never changed?

**Guidance:** CAS compares current value, not change history. Some lock-free algorithms need **version tags and safe memory reclamation**.

### Exercise 16 — Async Lost Update

**Prompt:** Two coroutines read `state["count"]` and `await` before writing the increment. Can a lost update happen even on a single-threaded event loop?

**Guidance:** Yes. Each coroutine holds the stale value and overwrites the other after `await`. Use an **async lock**, owner task, or atomic transition.

### Exercise 17 — Float Reduction

**Prompt:** Compare `(1e16 + -1e16) + 1.0` with `1e16 + (-1e16 + 1.0)` under standard double-precision floats.

**Guidance:** typically gives 1.0 vs. 0.0 due to rounding differences. Nondeterministic reduction is not necessarily a data race.

### Exercise 18 — Deterministic Result with Nondeterministic Schedule

**Prompt:** Two threads increment a counter starting at 5 using a proper lock. Order can flip; is the final value forced to be 7?

**Guidance:** Yes, provided both calls complete successfully, all relevant accesses share the same lock, and each increments once.

### Exercise 19 — Deadlock

**Prompt:** T1 holds X waiting for Y; T2 holds Y waiting for X. What bug? How to reduce risk?

**Guidance:** Circular-wait deadlock. Enforcing a **global lock acquisition order** eliminates that reversed-order cycle.

### Exercise 20 — Starvation vs. Deadlock

**Prompt:** A low-priority task waits forever because high-priority tasks run endlessly. Is this starvation or deadlock?

**Guidance:** Starvation if other tasks continue progressing; there is not necessarily a circular resource wait as in deadlock.

### Exercise 21 — Lamport Clock

**Prompt:** Upon receiving a message with timestamp 7 when the local logical clock is 4, what is the new value under `max(local,received)+1`?

**Guidance:** \(\max(4,7)+1=8\).

### Exercise 22 — Converse of Lamport Clocks

**Prompt:** If `L(A)=3` and `L(B)=9`, can we conclude A happens-before B?

**Guidance:** Not in general. Causality implies Lamport order; **the converse does not hold**.

### Exercise 23 — Message Ordering

**Prompt:** Service A sends M1 then M2. Consumer receives M2 first. Can this be valid?

**Guidance:** Yes, if the channel/protocol **does not guarantee FIFO** within that scope. If ordering is required, adopt an appropriate ordering mechanism.

### Exercise 24 — Delivery and Ack

**Prompt:** Consumer committed data yet crashed before ack; broker redelivers the message. Is that necessarily a broker bug?

**Guidance:** Not under an at-least-once model. Consumers need **idempotency/unique keys/transactions** to handle redelivery safely.

### Exercise 25 — Client-Side Timeout

**Prompt:** Client receives no response from an enrollment write API. Can we infer the transaction did not commit?

**Guidance:** No. The server may have committed and lost the response; look up by request ID and retry idempotently.

### Exercise 26 — Testing Conflicting Schedules

**Prompt:** Why does `sleep(0.01)` repeated 100 times still fail to reliably reproduce a race?

**Guidance:** Scheduling depends on runtime/machine, and sleep does not force the desired interleaving. Use barriers, hooks, or a test scheduler placing explicit stops.

### Exercise 27 — Testing Worker Code

**Prompt:** Why is `thread.join()` followed by asserting a global variable insufficient to detect all worker exceptions?

**Guidance:** Exceptions in a worker are not automatically re-raised in the main thread. Use Futures/queues/explicit result-and-error propagation contracts.

### Exercise 28 — State-Space Explosion

**Prompt:** Two tasks with 10 steps each have how many interleavings preserving internal order when counting position choices?

**Guidance:** \(\binom{20}{10}=184756\). Schedule explosion motivates invariants, partial-order reduction, and bounded model checking.

### Exercise 29 — Safety and Liveness

**Prompt:** A system never exceeds capacity yet every request waits on a lock forever. How do safety and liveness stand?

**Guidance:** Safety invariants may hold, yet **liveness** fails because requests make no progress.

### Exercise 30 — Booking the Last Seat

**Prompt:** A and B compete for one remaining seat; the contract favors neither. Which two outcomes are valid?

**Guidance:** A succeeds / B gets full, or B succeeds / A gets full. Both succeeding is invalid. Which schedule wins **is nondeterministic**, while the capacity invariant **must be deterministic**.

## 29. Checklist for Analyzing Interleavings and Race Conditions

~~~text
[ ] I clearly identify the task unit: thread, coroutine, process, or request.
[ ] I distinguish concurrency from parallelism.
[ ] I know which state is shared and who owns it.
[ ] I distinguish logical operations from actual atomic steps.
[ ] I can break a read-modify-write into individual events.
[ ] I can trace at least one valid schedule and one buggy schedule.
[ ] I preserve each task's internal order when counting interleavings.
[ ] I know race conditions differ from memory-model data races.
[ ] I never assume a single source line is atomic on its own.
[ ] I never treat volatile as a mutex in C/C++.
[ ] I know which happens-before edges are guaranteed by primitives.
[ ] I never treat timestamps as proof of causality.
[ ] I distinguish SC from what the language's memory model permits.
[ ] I state safety invariants for shared state.
[ ] I check liveness, starvation, and deadlocks.
[ ] I protect the whole check-update sequence when atomicity is needed.
[ ] I know local locks only cover their local scope.
[ ] I avoid holding locks across long I/O when a better design exists.
[ ] I recheck condition-variable predicates inside a while loop.
[ ] I understand await points create interleaving opportunities in async.
[ ] I know parallel float reductions can change bits due to summation order.
[ ] I identify linearization points of critical operations.
[ ] I distinguish linearizability from serializability.
[ ] I protect DB invariants with transactions/isolation/constraints.
[ ] I handle conflicts/aborts/bounded retries.
[ ] I account for ABA/lifetimes when using CAS on pointers.
[ ] I know message ordering only holds within its guaranteed scope.
[ ] I enforce idempotency for redelivered messages/requests.
[ ] I never infer "timeout" means "not committed."
[ ] I log trace IDs, event IDs, and essential state.
[ ] I write tests forcing conflicting schedules, not just random runs.
[ ] I propagate worker exceptions to test assertions.
[ ] I do not treat passing stress tests as a general proof.
[ ] I optimize parallelism only after correctness is guaranteed.
~~~

## 30. Summary: Order May Be Nondeterministic, Correctness Must Never Be Arbitrary

Concurrent programming is not merely **running two functions at once**. It is a problem of **event relationships**: which event must precede another, which events may interleave, what state is shared, and which outcome set is permitted.

A race condition occurs when a program **depends on unguaranteed execution order/timing** to the point of violating its contract. The lost update example shows two individually valid additions losing one increment due to **interleaved read–modify–write steps**. TOCTOU and write skew show races happen in **files, DBs, and business logic**, not only when two threads mutate one RAM variable.

To design properly, think along three tracks in parallel: **specify invariants**, **choose atomicity/synchronization boundaries**, and **define permitted execution schedules**. Tools like locks, conditions, queues, CAS, transactions, unique constraints, idempotency, and ordering protocols cover different boundaries; no single tool replaces all others.

Finally, **you do not need to force every thread or request into one rigid order**. Competing requests for a last seat may pick different winners; two workers may finish out of order; logs may arrive shifted in time. As long as the system preserves **capacity, access rules, uniqueness, committed outcomes, and recovery rules**, nondeterministic behavior within allowed bounds remains a valid design. The core skill is **proving what always holds regardless of interleaving, and knowing where to add ordering relations when that guarantee is missing**.