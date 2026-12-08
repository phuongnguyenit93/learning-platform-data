# Invariant Thinking: What Must Hold Before, During, and After Every Step

## 1. Why Care About What Always Holds?

Suppose we need a program to sum scores in a list. After running, it prints a number. How do we know that number is right for **every** valid list, rather than only for the few test inputs we tried?

One way is not just checking the final output, but identifying **what must hold about the program's state at key checkpoints**. For example, after processing the first **i** elements, variable **tong** must equal the sum of those exact **i** elements. If that holds initially, stays true after each next element, and the loop eventually processes the whole list, we have rigorous grounds to conclude the output is right.

That way of thinking is **invariant thinking**. In the *Computational Thinking* chapter of computer science fundamentals, invariants connect problem decomposition, logical reasoning, algorithm design, data structure selection, and program verification. They also appear when protecting database state, writing multi-threaded code, and designing network services.

An **invariant** is a property required to stay true across allowed state transformations, at **defined points or boundaries**. An invariant does not mean every variable stays constant: counters can increase, lists can mutate, and records can transition states, yet a specific relationship among values is preserved.

Examples:

| State That Can Change | What Must Continue to Hold |
| --- | --- |
| Count of visited elements increases | Accumulated total equals sum of visited elements |
| Two search bounds move closer | Every index that could still hold the answer stays inside the range |
| Elements pushed to or popped from a stack | Reported size matches actual element count |
| Inventory decremented on orders | Stock stays non-negative, assuming proper data and operation controls |
| Transfer updates two account balances | Total money within transaction scope stays unchanged if no fees or external sources exist |

Crucially, specify **scope, assumptions, and checkpoints**. A relationship may hold at the start and end of a transaction while temporarily failing between two internal statements. If concurrent tasks can observe intermediate state, preserving invariants requires synchronization or transactions.

## 2. Three Questions: Before, During, and After

To reason about a piece of code, distinguish three kinds of assertions.

**Precondition** describes what must hold **before** executing an operation. Example: a list is sorted in non-decreasing order before running binary search.

**Invariant** describes what must remain true at recurring boundaries or across valid state transitions. Example: every element to the left of **lo** has been proved smaller than the target value.

**Postcondition** describes what must hold **after** the operation completes normally. Example: a search function returns the first occurrence index of the target value, or returns a not-found marker.

One way to visualize this:

~~~text
          Precondition P
                |
         Initialize state
                |
         +---------------+
         | Invariant I   | <-----+
         | holds         |       |
         +---------------+       |
                |                |
         Check condition B       |
           /          \          |
       B true       B false      |
          |            |         |
       Execute     I and not B   |
       one step        |         |
          |        Implies Q     |
          +-- preserve I --------+
~~~

When reasoning about a loop, the invariant must usually hold right before the first condition check and after **every complete iteration of the loop body**. It need not hold after *every single internal line inside the loop body*. If conditions must hold at intermediate lines, either choose a stronger statement or organize updates into atomic steps.

### Writing contracts logically

Hoare notation writes:

\[
\{P\}\ C\ \{Q\}
\]

Where:

- **P** is the precondition.
- **C** is the program fragment or operation.
- **Q** is the postcondition.

This statement is normally read as **partial correctness**: if **P** holds at start and **C** terminates normally, then **Q** must hold. This statement alone **does not guarantee the program terminates**. To prove total correctness, also prove termination and specify error/exception paths if included in the contract.

Example with integer increment:

\[
\{x \ge 0\}\quad x := x+1\quad\{x > 0\}
\]

In mathematical integers, this holds. If using bounded integers where addition can overflow, you must add assumptions or specify the language's overflow behavior. **A mathematically valid proof applies to real code only when the mathematical model matches actual execution semantics.**

## 3. Four Steps to Prove a Loop Invariant

For a loop of the form:

~~~text
initialize
while condition:
    update_step
finish
~~~

Find a statement **I** strong enough to imply the desired result and check four questions:

1. **Initialization:** Why does **I** hold right before the first loop condition check?
2. **Maintenance:** Assuming **I** holds at the start of an iteration and the loop condition is true, why does executing the loop body leave **I** still true?
3. **Termination and postcondition:** When the loop condition becomes false, do **I** plus “the loop stopped” suffice to deduce postcondition **Q**?
4. **Guaranteed termination (progress):** Is there a non-negative quantity that strictly decreases each iteration and cannot decrease forever? Or another argument guaranteeing finitely many iterations?

The first three steps establish **correctness preservation**; the fourth ensures we **do not loop forever**. A loop can preserve an invariant flawlessly yet run indefinitely.

Conceptually, the Hoare loop rule is:

\[
\frac{\{I \land B\}\ C\ \{I\}}
{\{I\}\ \mathrm{while}\ B\ \mathrm{do}\ C\ \{I\land\neg B\}}
\]

Read aloud: if starting from a state satisfying **I** and loop condition **B**, loop body **C** always preserves **I**, then upon loop exit we know **I** holds and **B** is false. Combine that with preconditions, postconditions, and a termination proof to verify the whole algorithm.

## 4. Foundational Example: Summing a List

Consider this Python function:

~~~python
def tong_day(a: list[int]) -> int:
    i = 0
    tong = 0

    while i < len(a):
        tong += a[i]
        i += 1

    return tong
~~~

**Specification:**

- Input: finite list **a** of integers.
- Output: sum of all elements in **a**, equal to 0 if the list is empty.
- Model: Python integers; addition has exact integer semantics, assuming no concurrent modifications to the list during computation.

### 4.1. Stating the invariant

Let **n = len(a)**. At the start of each loop condition check, require:

\[
I:\quad 0 \le i \le n
\quad\land\quad
\text{tong}=\sum_{k=0}^{i-1} a[k]
\]

By convention, a sum over an empty index range is 0. The invariant has **two parts**: index bounds and the relation between `tong` and the processed prefix. Saying only “**tong** is an integer” is far too weak to prove the result.

### 4.2. Checking the four steps

**Initialization:** when **i = 0**, zero elements have been processed and **tong = 0**, matching the empty sum. Also **0 ≤ i ≤ n**.

**Maintenance:** assume the invariant holds and **i < n**. Before updating, **tong** equals the sum of elements at indices 0 through **i − 1**. Adding **a[i]** produces the sum of the first **i + 1** elements. After incrementing **i** by 1, the invariant relation holds for the new index. Bound **i ≤ n** also holds since the old value was strictly less than **n**.

**On exit:** condition **i < n** is false, while the invariant still gives **i ≤ n**. Thus **i = n**, and:

\[
\text{tong}=\sum_{k=0}^{n-1} a[k]
\]

This is precisely the postcondition.

**Guaranteed termination:** set **V = n − i**. While the loop runs, **V** is a positive integer. Each iteration increments **i** by 1, so **V** decreases by 1; it cannot decrease forever among non-negative integers. The loop therefore terminates after at most **n** body executions.

### 4.3. Tracing concrete state

With **a = [4, -1, 7]**:

| Checkpoint at Loop Start | i | tong | Processed Prefix | Invariant Check |
| --- | ---: | ---: | --- | --- |
| Start | 0 | 0 | [] | Empty sum equals 0 |
| After iter 1 | 1 | 4 | [4] | Sum equals 4 |
| After iter 2 | 2 | 3 | [4, -1] | Sum equals 3 |
| After iter 3 | 3 | 10 | [4, -1, 7] | Sum equals 10 |

When **i = 3**, `i < 3` is false and the function returns **10**. The table illustrates the mechanism; **the four-step proof explains why every list satisfying the assumptions is handled correctly**.

### 4.4. Experimenting with assertions

We can add runtime checks in an instructional version:

~~~python
def tong_day_co_kiem_tra(a: list[int]) -> int:
    i, tong = 0, 0
    while i < len(a):
        assert 0 <= i <= len(a)
        assert tong == sum(a[:i])
        tong += a[i]
        i += 1

    assert i == len(a)
    assert tong == sum(a)
    return tong
~~~

Assertions help **catch violations during specific runs**, though they do not replace a proof for all inputs. Recomputing the prefix sum every iteration also adds overhead; do not treat this version as optimal for production.

## 5. Key Example: Invariant of Binary Search

Binary search shows how invariant thinking handles **boundaries** accurately and prevents off-by-one errors.

Suppose list **a** is sorted in **non-decreasing** order. We want **the first index with value greater than or equal to x**. If every element is smaller than **x**, the result is **n = len(a)**; this is commonly called **lower bound**.

~~~python
def lower_bound(a: list[int], x: int) -> int:
    lo = 0
    hi = len(a)

    while lo < hi:
        mid = (lo + hi) // 2
        if a[mid] < x:
            lo = mid + 1
        else:
            hi = mid

    return lo
~~~

### 5.1. Invariant of two excluded regions

Use the half-open search interval **[lo, hi)**. At the start of every iteration, maintain:

\[
0 \le lo \le hi \le n
\]

\[
\forall k<lo:\ a[k]<x
\]

\[
\forall k\ge hi,\ k<n:\ a[k]\ge x
\]

Meaning:

- Every element **to the left of lo** is strictly smaller than **x**.
- Every element **from hi to the end** is greater than or equal to **x**.
- Interval **[lo, hi)** is the unclassified region.

This is a **partition invariant**: we have established properties for the two outer regions while the middle region shrinks step by step. Non-decreasing order is the **precondition** allowing us to deduce properties of an entire segment from checking **mid**.

### 5.2. Proving each update branch

**Initialization:** **lo = 0**, **hi = n**. Both outer regions are empty, so “every element in the region…” statements hold trivially. Bounds also hold.

**Branch a[mid] < x:** since the list is non-decreasing, all elements from **lo** to **mid** are smaller than **x**. Because everything before **lo** was already smaller than **x**, we can move **lo = mid + 1** without excluding any valid answer. The region from **hi** onward is unchanged.

**Branch a[mid] ≥ x:** since the list is non-decreasing, all elements from **mid** to **hi − 1** are greater than or equal to **x**. Combined with the region from **hi** onward, we can set **hi = mid** without losing any unclassified index smaller than **x**.

**Termination:** when **lo = hi**, the unclassified interval is empty. All elements before **lo** are `< x`, and all from **lo** onward are `≥ x`. Hence **lo** is the first index meeting the condition, or **n** if none qualify.

**Guaranteed termination:** when **lo < hi**, **mid** satisfies **lo ≤ mid < hi**. Both branches reduce length **hi − lo** by at least 1. Because length is a non-negative integer, the loop terminates; search time is **O(log n)** assuming efficient array indexing.

### 5.3. Stepping through data with duplicates

With **a = [1, 3, 3, 3, 8, 10]**, searching for **x = 3**:

| Step | lo | hi | mid | a[mid] | Decision |
| --- | ---: | ---: | ---: | ---: | --- |
| 1 | 0 | 6 | 3 | 3 | hi = 3 |
| 2 | 0 | 3 | 1 | 3 | hi = 1 |
| 3 | 0 | 1 | 0 | 1 | lo = 1 |
| Exit | 1 | 1 | — | — | Return 1 |

Index **1** is where 3 first appears. The function does not return just any arbitrary element equal to **x**: the invariant pinpoints the exact meaning of the output.

If you need a function finding an element equal to **x**, use **p = lower_bound(a, x)** and then check **p < n** and **a[p] == x**. If true, return **p**; otherwise return **-1**. Check **p < n** before reading **a[p]** to prevent out-of-bounds access.

### 5.4. A very classic bug

If in branch **a[mid] ≥ x** you instead set **hi = mid − 1** while using interval **[lo, hi)**, you can discard **mid** itself even when it is the very first answer. The fix is not “tweaking inequalities until a sample passes,” but **returning to the invariant**: keep every index not legitimately ruled out inside the active interval.

Therefore, before writing binary search, decide clearly whether you are using **[lo, hi)** or **[lo, hi]**, what result you want, and which region each branch may discard.

## 6. Mathematical Example: Euclid's Algorithm for Greatest Common Divisor

An invariant need not describe just an index or a data slice. It can be a **conserved mathematical quantity**.

For two non-negative integers **a**, **b**, not both 0, Euclid's algorithm:

~~~python
def ucln(a: int, b: int) -> int:
    assert a >= 0 and b >= 0 and (a != 0 or b != 0)

    while b != 0:
        a, b = b, a % b

    return a
~~~

Let **a₀**, **b₀** be the initial input values. The invariant is:

\[
\gcd(a,b)=\gcd(a_0,b_0)
\]

Accompanied by **a ≥ 0**, **b ≥ 0**.

The transformation preserves the invariant because of the identity:

\[
\gcd(a,b)=\gcd(b,a\bmod b)\quad\text{when }b>0
\]

Every common divisor of **a** and **b** also divides remainder **a mod b**, and the converse holds too. Thus the greatest common divisor does not change.

At termination, **b = 0**; by convention for **a > 0**, **gcd(a, 0) = a**. Combined with the invariant, the return value equals **gcd(a₀, b₀)**. If initially **a = 0, b > 0**, the algorithm still handles it cleanly and ends with **a = b₀**.

**Termination argument:** when **b > 0**, the new remainder always satisfies **0 ≤ a mod b < b**. Thus **b** strictly decreases every iteration while staying non-negative. This is a **ranking function / loop variant**, distinct from an invariant: a termination measure must **change monotonically toward the exit**.

## 7. Invariants of Data Structures

In a data structure, invariants ensure operations never corrupt internal representation.

Suppose we build a **stack** with two attributes:

- **items**: list storing elements in insertion order.
- **size**: count reported by the structure.

The representation invariant can be:

\[
\text{size}=\operatorname{len}(\text{items})
\quad\land\quad \text{size}\ge0
\]

~~~python
class Stack:
    def __init__(self):
        self._items = []
        self._size = 0

    def push(self, value):
        self._items.append(value)
        self._size += 1

    def pop(self):
        if self._size == 0:
            raise IndexError("empty stack")
        value = self._items.pop()
        self._size -= 1
        return value

    def __len__(self):
        return self._size
~~~

Analysis:

1. **Initialization:** empty list, size 0, so the invariant holds.
2. **push:** list grows by 1 and **size** increases by 1; invariant is restored once the method completes.
3. **pop:** precondition is non-empty stack. List shrinks by 1 and **size** decreases by 1; invariant holds upon normal return.
4. **External observation:** if callers interact only via methods and do not touch internal attributes directly, they can rely on the invariant after every successful call.

This example also illustrates an **invariant boundary**. Right after appending the item yet before incrementing **size**, `size = len(items)` temporarily fails to hold. In sequential usage this is acceptable if no external code observes mid-method state and no error aborts midway. If calls can be interrupted, raise exceptions, or run concurrently, revisit the design.

In Python, leading-underscore attributes signal internal convention, **not strict access enforcement**. This is an instructional example; concurrent use would require explicit synchronization and error contracts.

Other data structures have their own invariants:

| Data Structure | Common Invariant | If Broken |
| --- | --- | --- |
| Binary search tree | Left subtree keys smaller than node and right subtree keys larger, per chosen duplicate convention | Searches may miss existing keys |
| Min-heap | Every parent key is no larger than its children's keys | Root element is no longer guaranteed minimum |
| Circular queue | Head/tail indices stay within buffer bounds and count matches convention | Overwriting data or reading empty slots |
| Hash table | Every key remains locatable under hashing, collision, and equality rules | Existing item missed by lookup |
| Graph | Edges and vertices match chosen model, e.g., undirected adjacency is symmetric | Traversals skip paths or miscount edges |

**Note:** each structure has variants. For example, a search tree might permit duplicate keys under a consistent convention. The invariant must match **the exact variant implemented**.

## 8. Invariants of Sorting Algorithms

A useful invariant pattern is “**part of the work is already right**.”

In insertion sort, after finishing the step for position **i − 1**, the prefix **a[0:i]** must be sorted non-decreasingly and contain the exact original elements of that prefix, only reordered.

~~~python
def insertion_sort(a: list[int]) -> None:
    for i in range(1, len(a)):
        key = a[i]
        j = i - 1

        while j >= 0 and a[j] > key:
            a[j + 1] = a[j]
            j -= 1

        a[j + 1] = key
~~~

**Outer loop invariant:** before processing **a[i]**, prefix **a[0:i]** is sorted and is a permutation of the original prefix.

- Initialization: at **i = 1**, a one-element slice is always sorted.
- Maintenance: save **key**, shift larger elements right, then insert **key** in its slot. The **i + 1** prefix becomes ordered without adding or losing values.
- Termination: once the end of the list is processed, the entire list is sorted.

In the inner loop, a finer invariant applies: elements shifted right are all larger than **key**, keeping relative order; they open a gap for **key**. Intermediate assignments duplicate an element or temporarily remove **key** from the array while **key** lives in a separate variable. Thus “the entire array is a permutation after every statement” is false if looking only at the array at every line. The true statement must account for **key** and checkpoint boundaries.

This shows: a **sufficiently strong invariant** must describe both completed work and information needed to restore consistency after intermediate steps.

## 9. Multiple Update Steps: Transactions and Atomicity

Invariants are not only for loops. In a balance system, suppose transferring amount **t > 0** from account **A** to account **B**, with no fees and no money created or destroyed. Preconditions can be:

\[
A\ge t,\quad B\ge0,\quad t>0
\]

Desired postconditions:

\[
A'=A-t,\qquad B'=B+t
\]

and the sum-conservation invariant:

\[
A'+B'=A+B
\]

A naive implementation:

~~~text
1. Subtract t from A
2. Add t to B
~~~

If the system halts after step 1, recorded total balance drops to **A + B − t**. If another task reads between the two steps, it observes an inconsistent intermediate state. “Sum conservation” **fails after individual writes**, even though it holds once both complete.

To protect invariants at the **committed transaction** boundary, place related updates in an atomic transaction and roll back on errors where appropriate. Also design balance checks, update locks/conditions, and suitable isolation levels so concurrent transactions cannot spend the same funds twice.

Do not assume simply running **COMMIT** automatically prevents every business bug. Transactions need data constraints, validity checks, and proper concurrency handling matching the database engine used.

### Inventory example under concurrent load

Suppose **stock ≥ 0** is an invariant. Two purchase requests both read **stock = 1**, both confirm “in stock,” and both subtract 1, producing an invalid result if checking and updating are split without synchronization.

One relational database approach is a **conditional update in a single atomic statement**:

~~~sql
UPDATE products
SET stock = stock - :quantity
WHERE id = :id
  AND stock >= :quantity;
~~~

The application must ensure **quantity** is a valid positive integer, then inspect **the actual number of updated rows**. If 0 rows were updated, the order did not successfully deduct stock. Preserving the invariant depends on atomic update semantics, locking/contention behavior, data constraints, and all other write paths in the system. Adding **CHECK (stock >= 0)** protects data at the database layer as well.

In systems spanning multiple services or databases, a local transaction cannot usually cover every component. Then you must define which invariants hold immediately, which hold eventually via compensation, and how intermediate states are tracked.

## 10. Invariants in State Machines and Networked Applications

Many real programs are clearer through **state machines**, i.e., allowed states and transitions between them.

For example, an order's states:

~~~text
CREATED --valid payment--> PAID
   |                        |
   +----valid cancel-----> CANCELLED

PAID --start processing--> PROCESSING
PROCESSING --delivered--> COMPLETED
~~~

This is an abridged diagram; a real system must also specify cancellations, refunds, failed deliveries, and retries. A business invariant could be:

> If status is COMPLETED, the order must have valid payment evidence and delivery confirmation.

Expressed as:

\[
status=COMPLETED \implies paidAt\ne null\ \land\ deliveredAt\ne null
\]

To maintain the invariant, **every** operation capable of setting **COMPLETED** must verify or enforce those two accompanying conditions. Checking only in the UI is insufficient if APIs, background jobs, or admin tools can update directly.

In distributed networks, messages can be delayed, resent, or arrive out of order. Invariant thinking helps design **idempotent** operations (repeating the same request creates no extra business effect beyond the first execution per contract), e.g., recording a unique transaction key to avoid charging twice. Yet idempotency must be backed by durable storage and concurrency controls; writing “if already processed, skip” in application code alone cannot stop two simultaneous requests.

### Safety invariants vs. liveness requirements

Distinguish two property classes:

| Class | Question | Example |
| --- | --- | --- |
| **Safety** | Does anything bad ever happen? | Never record negative inventory counts |
| **Liveness** | Does something good eventually happen, given appropriate assumptions? | A valid request eventually receives a result or error response |

Invariants typically prove **safety**. Proving **liveness** requires reasoning about progress, execution scheduling, network conditions, and system recovery. A service that keeps data strictly valid by refusing every request satisfies many safety invariants yet fails its operational purpose.

## 11. Modeling State Before Writing Code

To find the right invariant, first identify **state** and **transitions**. A useful template:

~~~text
State S:
    variables and data determining the next processing step

Precondition P(S):
    assumptions on input and environment

Transition T(S):
    how each step updates state

Invariant I(S):
    property that must hold at defined boundaries

Postcondition Q(S):
    property that must hold upon completion

Progress measure V(S):
    value supporting the termination argument
~~~

To turn natural-language requirements into logical statements, follow these steps:

1. **Choose the step unit:** one loop iteration, one method call, one transaction statement, or one domain state transition?
2. **Write preconditions:** what inputs are permitted? Sortedness, non-emptiness, non-negativity, permissions, or exclusive write access?
3. **Write desired outputs:** upon completion, what value is returned, what mutates, what is preserved?
4. **Identify what is known at an arbitrary step:** how many items are processed, which region is classified, which prefix is sorted, or which quantity is conserved?
5. **Propose an invariant:** state the property clearly in prose, then write it mathematically if helpful.
6. **Run three checks:** true at start, true after every update branch, strong enough to imply output on exit?
7. **Prove progress and examine failures:** can it run forever? If a step fails or aborts, which boundary still keeps the invariant?
8. **Use counterexamples:** hunt for inputs or states breaking the statement; refine the statement or algorithm accordingly.

### Six common invariant forms

| Form | Guiding Question | Example |
| --- | --- | --- |
| **Accumulation** | Over what portion is the current result already exact? | Sum of the processed prefix |
| **Partition** | Which regions definitely pass or fail a condition? | Left/right regions in binary search |
| **Conservation** | What quantity remains unchanged across transitions? | Greatest common divisor in Euclid's algorithm |
| **Ordering** | Which structure always maintains an ordering relation? | Heap property or sorted prefix |
| **Bounds** | Within what domain must indices, sizes, or counts stay? | `0 ≤ i ≤ n`, non-negative stock |
| **Data consistency** | Which fields must agree with each other? | `size = len(items)`, `COMPLETED` order has delivery timestamp |

In a real proof, these forms often **combine**. For instance, binary search needs index bounds, partitioning, and sorted-input preconditions simultaneously.

## 12. Strong, Weak, and False Invariants

Not every plausible statement is strong enough to prove a program right.

**Too weak:** “**tong ≥ 0**” cannot prove the sum is accurate; it is even false if the list holds negative numbers. “**i ≤ n**” is useful yet says nothing about what **tong** has computed.

**Too strong or false:** “**tong** always equals the sum of the whole list” is false during early iterations except on special inputs. A useful statement must hold right from initialization and be preserved.

**Confusing postcondition with invariant:** “after the loop, the entire array is sorted” is the postcondition of sorting, not an invariant true before every iteration. A suitable invariant is “the processed prefix is sorted.”

**Not inductive:** a property might hold at a few observed states yet not automatically stay true after every transition. To be an **inductive invariant**, it must satisfy two rules: hold at initialization; if true before a valid step, remain true after that step. Sometimes extra relationships must be added to turn an idea into an invariant strong enough for proof.

**Forgetting assumptions:** binary search relies on the array being sorted under the exact comparison rule. If another task mutates data mid-search, or the comparator is inconsistent, the argument breaks down.

**Leaving checkpoints unspecified:** an object invariant may hold after public methods yet break across internal lines. That can be fine in sequential code, but dangerous under reentrancy, callbacks, exceptions, or concurrent access.

## 13. Connections to Performance, Operating Systems, and Concurrency

Invariant thinking primarily serves **correctness**, yet also illuminates performance and resource usage:

- **Algorithm complexity:** invariants show how much progress each step achieves; decreasing or increasing quantities often count iterations, establishing time bounds.
- **Memory:** index bounds, queue capacities, and region relationships prevent out-of-bounds access and excessive resource usage.
- **Multithreading:** two separate update steps can interleave with another thread's operations. Locks, atomic operations, concurrent structures, or transactions are needed to preserve observable invariants.
- **Operating systems:** process, memory, and filesystem management structures rely on state invariants; a bug in one transition can corrupt resources or isolation.
- **Networking:** resent requests, timeouts, and late responses introduce transitions that must be modeled. Invariants expose duplicate recording or illegal state jumps.
- **Databases:** primary keys, foreign keys, check constraints, and transactions enforce parts of data invariants at the appropriate scope.

Sequential programming treats an update step as a sequence of statements executed in order. Concurrent programming must add an **interleaving model**: before or after which operations can another thread observe state? Atomicity, *happens-before* relations, memory-model rules, and locking dictate what can be guaranteed.

Example of incrementing a shared counter:

~~~text
Initial value: count = 0

Thread A reads count: 0
Thread B reads count: 0
Thread A writes count = 1
Thread B writes count = 1

Result: count = 1, even though two increments were requested.
~~~

The invariant “**count** equals the total number of completed increments” is violated if both increments are treated as complete while one update is lost. Atomic increments or proper synchronization are required. In some languages, unsynchronized shared-memory access can even trigger undefined behavior under the language memory model; never assume every interleaving is valid or predictable.

## 14. How Does Testing Support Verifying Invariants?

**Proofs** and **tests** complement each other:

- Proofs show why conclusions hold for all inputs satisfying assumptions within a model.
- Tests uncover counterexamples when the actual implementation, assumptions, or model contain defects.
- Runtime checks catch bad states early, though they observe only executed paths.

A meaningful test suite should cover:

| Category | Example | What It Can Catch |
| --- | --- | --- |
| Empty boundary | List `[]` | Invariant initialization, empty sum, index bounds |
| Single element | `[5]` | Off-by-one loop errors |
| Special values | Negatives, zero, duplicates | Wrong sign or uniqueness assumptions |
| Domain extremes | Target at index 0 or `n − 1` | Bugs updating `lo`/`hi` |
| Missing target | Searching absent value | Postcondition on failure |
| Large inputs | Long lists, many duplicates | Progress, performance, and resource limits |
| Mid-way failures | Disk/DB failure, lost connection | Recovery and invariant preservation on error |
| Concurrency | Two requests updating one record | Invariant broken by race conditions |

### Property-based testing

Instead of checking only a few fixed outputs, verify **general properties**. Example:

~~~python
def kiem_tra_lower_bound(a: list[int], x: int) -> None:
    assert a == sorted(a)
    p = lower_bound(a, x)
    assert 0 <= p <= len(a)
    assert all(v < x for v in a[:p])
    assert all(v >= x for v in a[p:])
~~~

This is literally the algorithm's **postcondition**. Property-based testing tools can generate many sorted lists and many **x** values to test. Even so, thousands of passing runs do not constitute a formal proof of every case.

**Metamorphic** tests can help when direct expected results are hard to compute: for instance, prepending a value smaller than **x** to a sorted list increases the lower-bound index by 1, provided the list remains sorted. Relationships across outputs catch discrepancies effectively too.

### Where to place assertions?

During development, assertions suit conditions the programmer is certain must hold: index bounds, size consistency, state-transition rules. For untrusted external inputs, use **explicit validation and error handling**, never relying solely on assertions. Some runtimes disable assertions in optimized or production builds.

## 15. Guided Practice Exercises

### Exercise 1. Counting even elements

Write a function traversing a list and returning the count of even numbers. State the precondition, invariant, postcondition, and termination measure.

~~~python
def dem_chan(a: list[int]) -> int:
    i, dem = 0, 0
    while i < len(a):
        if a[i] % 2 == 0:
            dem += 1
        i += 1
    return dem
~~~

**Solution hint:** at the start of every iteration, **0 ≤ i ≤ n** and **dem** equals the number of even elements in **a[0:i]**. Both branches maintain this relation: if the current element is even, the count increases by 1; if odd, it stays unchanged; **i** always increments by 1. At **i = n**, the result is exact. Quantity **n − i** drops to 0.

### Exercise 2. Finding the maximum value

The function below is designed for a **non-empty** list:

~~~python
def gia_tri_lon_nhat(a: list[int]) -> int:
    lon_nhat = a[0]
    i = 1
    while i < len(a):
        if a[i] > lon_nhat:
            lon_nhat = a[i]
        i += 1
    return lon_nhat
~~~

**Solution hint:** the loop-start invariant is **1 ≤ i ≤ n** and **lon_nhat = max(a[0:i])**. Precondition **n ≥ 1** is mandatory because the function reads **a[0]**. On exit, **i = n**, returning the maximum of the whole list.

### Exercise 3. Spotting a loop bug

Consider a buggy variant of list summing:

~~~python
i = 0
tong = 0
while i < len(a):
    i += 1
    tong += a[i]
~~~

**Question:** Where does the summing invariant break? What is the smallest input exposing the bug?

**Solution hint:** incrementing **i** before reading the element skips **a[0]**; on a one-element list, accessing **a[1]** goes out of bounds. The bug is not fixed merely by changing `<` to `<=` or tweaking the condition: redefine the “processed” boundary and ensure reads use the old index.

### Exercise 4. Invariant in a retail app

Design rules for the “completed order” state. An order has fields **status**, **paidAt**, **deliveredAt**, and **refundedAt**.

Determine:

1. Which states are allowed to transition to **COMPLETED**?
2. Which conditions must hold before transitioning?
3. If refunded after delivery, does the invariant “COMPLETED always means paid and not refunded” still fit?
4. How should the invariant or state model change to reflect the domain accurately?

**Hint:** “Has been paid” differs from “not currently refunded.” When refunds exist, distinguish **event history** from **current state**. Avoid asserting a plausible-sounding invariant that breaks under valid business transitions.

### Exercise 5. Correctness and termination are two different things

~~~python
while True:
    assert 0 <= dem
~~~

A loop can preserve **dem ≥ 0** forever if **dem** never changes. Yet it fails to achieve a terminating computation. Explain why **preserving an invariant** is not enough, and propose a progress measure for a loop counting from 0 up to **n**.

**Hint:** with **dem** increasing each iteration toward **n**, **n − dem** strictly decreases and is bounded below by 0. You must simultaneously ensure the update actually occurs and a matching stopping condition exists.

## 16. Checklist When Proving an Algorithm Yourself

Before trusting a loop or state-update process, ask yourself:

1. **Have I stated valid inputs, environment, and checkpoints clearly?**
2. **Does my invariant hold at initialization?**
3. **Have I checked every branch, including error, skip, and special updates?**
4. **If the invariant holds before a step, can I explain why it holds after?**
5. **At exit, does the invariant plus stopping condition imply the required output?**
6. **Why can the process not loop forever?**
7. **Does the reasoning still hold on empty, single-element, duplicate, negative, or boundary inputs?**
8. **Are there risks from overflow, floats, exceptions, concurrent mutations, or retried network requests?**
9. **If multiple consecutive changes happen, when may others observe state?**
10. **Do I have tests strong enough to uncover counterexamples to key assumptions?**

Invariant thinking turns the vague question “does this program look right?” into concrete obligations: **true at the start, preserved across every valid step, strong enough to deduce the result on exit, and guaranteed to stop**. From summing a list to database transactions and multi-threaded services, this reasoning turns an algorithm from a sequence of statements into a process that can be explained, verified, and maintained.
