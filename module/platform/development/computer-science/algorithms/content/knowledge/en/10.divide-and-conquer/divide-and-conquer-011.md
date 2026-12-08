# Converting Recursive Solutions to Explicit Stack Processing

In **divide and conquer**, a solution typically processes a subproblem, calls itself on smaller parts, and **combines the results after child calls finish**. Programming languages execute this using the **call stack**: each recursive call gets its own *frame* holding parameters, local variables, and the resumption point after the child returns.

We can simulate that mechanism manually using an **explicit stack** on the heap. Converting recursion is not just turning a recursive call into a loop: you must preserve **execution order, each frame's in-progress state, return values, base cases, and invariants**. This lesson explains when a stack of "pending sub-tasks" suffices, when **multi-stage frames** are required, and demonstrates **quicksort**, **merge sort**, and divide-and-conquer summation in Java 17+.

## 1. What Does Recursion Actually Store?

Consider the divide-and-conquer pattern:

```text
solve(problem):
    if problem is small enough:
        return baseCase(problem)

    left, right = split(problem)
    leftResult = solve(left)
    rightResult = solve(right)
    return combine(leftResult, rightResult)
```

In this code, while `solve(left)` runs, the parent call is **unfinished**. To resume at the exact right spot, the runtime must remember at least:

1. **Parent scope/arguments:** e.g., array slice `[lo, hi)` or current tree node.
2. **Still-needed local variables:** `mid`, pivot bounds, buffer reference, left-half result...
3. **Resumption point:** about to split, finished left half, ready for right half, or ready to combine.
4. **Return value:** child returns a value, or finishes side effects on a shared structure.
5. **Termination conditions and parent–child relationship:** avoiding infinite subproblem generation.

A function calling itself **is not magic**: the runtime pushes a new frame onto the call stack; when the child returns, its frame pops and the parent resumes at the very next statement. A `while` loop backed by `ArrayDeque<Frame>` simulates this exact rule.

**Two key differences:**

- **Call stack** holds JVM-managed frames; excessive depth throws `StackOverflowError`. An **explicit stack** lives on the heap, bypassing native stack depth limits yet still consuming memory and risking `OutOfMemoryError` if state grows too large.
- Switching to an explicit stack **does not automatically improve Big-O**. Visiting the same nodes/subproblems with the same active frames keeps operation counts and asymptotic time complexity in the same class. Allocation overhead, locality, and runtime optimization may differ.

## 2. Two Common Conversion Patterns

| Recursion Pattern | Examples | What Must Go on the Stack |
| --- | --- | --- |
| **Only independent sub-tasks need completion; no post-child "combine" step** | In-place partitioning quicksort then sort two slices; DFS visiting nodes only | **Pending slices/nodes**; popping one task may push child tasks |
| **Work needed after one or more children complete** | Merge sort needing merge *after both halves*; tree sum/height needing both child values; post-order traversal | **Staged frame** (`phase/stage`), arguments, and intermediate results; may pass return values upward |
| **Tail recursion** | Self-call is the final action | Usually converts directly to a `while` loop with no pending frames |
| **Backtracking** | Try choice, mark state, recurse, then undo | Stack must hold **resumption point, choice state, and undo actions**; sometimes snapshots |

A simple rule of thumb:

> **If the parent still has work to do after children finish, pushing only "child targets" is usually not enough.** You must also preserve the parent's **paused position**.

For instance, quicksort can partition a slice and push two unsorted sub-slices onto the stack; those sub-slices can finish in any order because no ordered merge follows. By contrast, merge sort cannot invoke `merge(lo, mid, hi)` **immediately after pushing two sort tasks**: at that moment, neither half has been sorted yet.

## 3. Principles for Designing an Explicit Frame

For `solve(lo, hi)` over half-open range `[lo, hi)`, a frame can hold:

```text
Frame {
    lo, hi             // call bounds
    mid                // split point computed from lo, hi
    stage              // where to resume?
    leftResult         // if combine needs the left child's return value
}
```

Example convention:

- `stage = 0`: just entered frame; left child not yet called.
- `stage = 1`: left child completed; ready to call right child.
- `stage = 2`: right child completed; combine and finish frame.

Inside the loop, **`peek()`** inspects the top frame **without removing it** so its stage can advance; **`push(child)`** simulates a child call; **`pop()`** completes the current call and returns to the parent.

**Never confuse `peek()` with `pop()`:** removing the parent frame before pushing children loses `mid` and leaves nowhere to run `combine`. Keep the parent frame underneath its children until post-child work executes.

In Java:

```java
Deque<Frame> stack = new ArrayDeque<>();
stack.push(new Frame(0, n));
while (!stack.isEmpty()) {
    Frame current = stack.peek();
    // ... handle current.stage, push child or pop when done ...
}
```

This is an **illustrative snippet**, not a standalone program. `ArrayDeque` works well for LIFO operations at the head of a deque; it requires `import java.util.ArrayDeque; import java.util.Deque;`. Here `Frame` is a mutable reference object updating `stage`. Avoid `java.util.Stack` simply because of its class name.

An alternative is an **action stack** instead of staged frames—pushing `MERGE(lo, mid, hi)`, then `SORT(right)` and `SORT(left)` in **reverse order** of execution. Popping LIFO then runs `SORT(left)`, `SORT(right)`, and finally `MERGE`. That is also valid; the key invariant is that the merge action executes **after** both sort tasks.

## 4. Example 1: Quicksort Using a Sub-Task Stack

Quicksort performs two kinds of work:

1. **Partition** `[lo, hi)` around a pivot `p` so the left region is `< p`, middle is `= p`, and right region is `> p`.
2. Continue sorting the **left** and **right** regions; the middle region needs no further work.

Once partitioned, the pivot and equal elements sit in their final **relative value region** between the two sides. There is no *merge* step after sorting sub-regions. Hence the stack only needs to store **pending ranges**:

```text
push([0, n))

while stack not empty:
    [lo, hi) = pop()
    if hi - lo <= 1:
        continue

    three-way partition [lo, lt), [lt, gt+1), [gt+1, hi)
    push unsorted regions having more than one element
```

### Why Choose Three-Way Partitioning?

If the input has many duplicate values, three-way partitioning (Dutch National Flag) eliminates **the entire equal-to-pivot group** in one pass. That prevents pushing repeated pivot-equal elements into unnecessary sub-tasks.

Using indices:

```text
[lo, lt)     : < pivot
[lt, i)      : = pivot
[i, gt]      : unclassified
(gt, hi)     : > pivot
```

Initially `lt = i = lo` and `gt = hi − 1`. While `i ≤ gt`:

- `a[i] < pivot`: swap `a[lt]` and `a[i]`, increment both `lt` and `i`.
- `a[i] > pivot`: swap `a[i]` and `a[gt]`, decrement `gt` without **incrementing `i`**, since the element swapped from the right is not yet inspected.
- `a[i] == pivot`: increment `i`.

When the unclassified region becomes empty, the two subranges are `[lo, lt)` and `[gt + 1, hi)`. Both are **strictly shorter** than the parent range because the pivot came from inside the slice, so the process terminates.

### Push Order and Stack Depth

Because a stack is LIFO, to **process the smaller range first**, **push the larger range first and the smaller range second**. That bounds pending ranges on the stack: each time a large range stays waiting, we descend into a smaller range at most half the current length. With this policy, pending tasks stay **`O(log n)`** for any valid partition, even when splits are severely skewed; length-0 or length-1 ranges need not be pushed at all.

This does **not** guarantee `O(n log n)` runtime. If pivots are repeatedly poor, quicksort can still take `Θ(n²)` time despite a space-bounded explicit stack. The example picks the pivot at the **middle index** for clarity rather than using random pivots or adversarial-input guarantees.

## 5. Example 2: Merge Sort Must "Wait for Children Before Merging"

Recursive merge sort pattern:

```java
static void mergeSort(int[] a, int[] tmp, int lo, int hi) {
    if (hi - lo <= 1) return;
    int mid = lo + (hi - lo) / 2;
    mergeSort(a, tmp, lo, mid);
    mergeSort(a, tmp, mid, hi);
    merge(a, tmp, lo, mid, hi);
}
```

This is an **outline** omitting `merge`, so it does not compile standalone. The key point is that `merge` executes **only after** both child calls have completed and sorted their halves.

### Corresponding Stage Diagram

Given frame `F(lo, hi, stage)` with `mid = (lo + hi) / 2`:

| Frame Stage | State Before Handling | Action |
| --- | --- | --- |
| `0` | Just started; left half unprocessed | Set `stage = 1`, push `F(lo, mid, 0)` |
| `1` | Left half sorted; right half unprocessed | Set `stage = 2`, push `F(mid, hi, 0)` |
| `2` | Both halves sorted | Call `merge(lo, mid, hi)`, then pop frame |
| `hi − lo ≤ 1` | Base case (nothing to merge) | Pop frame immediately |

Because the parent frame stays beneath its child frames, `peek()` surfaces it again **after** the left or right child pops. Since `stage` was updated before pushing, the parent knows where to resume.

Example `[4, 1, 3, 2]`:

```text
S(0,4)
├── S(0,2)
│   ├── S(0,1) -> base
│   ├── S(1,2) -> base
│   └── merge(0,1,2): [1,4]
├── S(2,4)
│   ├── S(2,3) -> base
│   ├── S(3,4) -> base
│   └── merge(2,3,4): [2,3]
└── merge(0,2,4): [1,2,3,4]
```

**Verification checkpoint:** the root merge occurs **after** both child merges. Pushing both children and merging the root immediately would merge unsorted halves and fail.

### Correctness Invariant for Staged Merge Sort

Whenever a frame is processed at `stage = 2`, **both `[lo, mid)` and `[mid, hi)` are already sorted in non-decreasing order**. That is the required precondition for linear merging.

- **Base case:** slices of 0 or 1 element are already sorted and pop immediately.
- **Inductive step:** after stages 0 and 1 process both children, both halves are sorted by the inductive hypothesis. A sound merge makes `[lo, hi)` non-decreasing without adding or dropping elements.
- **Termination:** the root frame pops once the whole array is sorted.

Merging is **stable** when equal front keys take the **left half's element first**. Moving to an explicit stack neither breaks nor creates stability on its own; stability depends on `merge`.

### Complexity

Near-balanced merge sort takes **`Θ(n log n)` time**, needs an **`O(n)` merge buffer**, and keeps **`O(log n)` simultaneous frames** on the stack. Total frame objects allocated over the run are `O(n)`, yet **concurrently live** frames scale logarithmically with tree height. Recursive merge sort also uses `O(log n)` call stack; the explicit version trades conciseness for **control over execution and stack storage**, without changing asymptotic time.

## 6. When Child Functions Return Values: Passing Results Upward

Merge sort above **returns no value** from child calls; child calls mutate a shared array and return. For a value-returning divide-and-conquer function:

```text
sum(lo, hi):
    if hi-lo == 0: return 0
    if hi-lo == 1: return a[lo]
    mid = lo + (hi-lo)/2
    left = sum(lo, mid)
    right = sum(mid, hi)
    return left + right
```

When converting to a stack, the parent must hold **`left`** while the right child executes. We can use:

- A `leftValue` field in the parent frame;
- A `returned` variable holding the **value returned by the frame that just popped**, since DFS simulation runs **one child call at a time**;
- `stage = 0/1/2` distinguishing before left call, receiving left result to start right call, and receiving right result to combine.

Control flow at the parent:

```text
stage 0:
    stage = 1
    push(left child)

stage 1:                 // left child popped, returned holds left sum
    leftValue = returned
    stage = 2
    push(right child)

stage 2:                 // right child popped, returned holds right sum
    returned = leftValue + returned
    pop(parent)          // return parent's sum to the frame above
```

**Crucial point:** a single `returned` variable is safe here only because we execute children in **sequential DFS**, and the parent consumes the result **immediately** after the child frame pops. If you switch to parallel execution, queues, or interleaved tasks, you cannot assume the latest return belongs to the parent; bind task-to-result links explicitly instead.

Since summing `int`s can overflow, the complete Java demo uses `long` for totals. For huge integers beyond `long`, exact arithmetic requires a wider type such as `BigInteger` per problem requirements.

## 7. General Recipe for Converting Recursion to an Explicit Stack

A workflow applicable across many algorithms:

1. **Write the recursive version clearly first**, documenting preconditions, base cases, parameters, and pre/post-child actions. Converting before those are crystal clear breeds subtle bugs.
2. **Mark "pause points" inside the function:** before left child, after left/before right child, after right/before combine. These become your stages or actions.
3. **Define the minimal frame** holding state needed upon resumption. Independent-task algorithms may need only `Range(lo, hi)`; combine algorithms need `Frame(lo, hi, mid, stage, partialResult)`.
4. **Push the root frame and loop while non-empty;** each iteration performs one logical transition: push child, advance stage, combine, or pop.
5. **Respect LIFO ordering:** LIFO pops the newest item first. To run left before right, push right before left (for pure worklists) or drive order via stages.
6. **Verify correctness with invariants:** what does a frame guarantee at each stage? Before combining, have all children finished? Can any state run twice or be skipped?
7. **Manage memory and depth:** when task order is flexible, process the smaller branch first to cap pending stack size; avoid unnecessary large snapshots.
8. **Cross-check against recursion and an independent oracle** (such as `Arrays.sort`) on small arrays, empty arrays, singletons, duplicates, sorted, and reversed inputs.

Not every recursive function needs conversion. When depth is guaranteed small—such as balanced merge sort with `log₂(n)` levels—recursion is usually cleaner. Deep graph traversals, skewed trees, or chains reaching thousands of levels are strong candidates, keeping in mind that an explicit stack still consumes heap memory.

## 8. Java 17+ — Three Explicit-Stack Patterns in One Program

**`RecursionStackDemo.java`** includes:

- `mergeSortStack(Item[])`: simulates recursive merge sort using staged `Frame`s for **post-order merging**, preserving stability across equal keys.
- `mergeSortRecursive(Item[])`: recursive counterpart used as a reference.
- `quickSortTasks(int[])`: explicit stack holding only pending ranges, using **three-way partitioning** and smaller-range-first execution.
- `sumStack(int[])`: uses `SumFrame` with `leftValue` and `returned` to pass child return values upward.
- `checkSmallCases()`: exhaustively tests all implementations on every sequence of length `0..5` over `{-1, 0, 1}`, checking against `Arrays.sort` and linear summation while verifying stability via each item's original `id`.

### Complete Java Code

```java
import java.util.ArrayDeque;
import java.util.Arrays;
import java.util.Comparator;
import java.util.Deque;

public class RecursionStackDemo {
    record Item(int key, String id) {
        @Override
        public String toString() {
            return key + ":" + id;
        }
    }

    // Frame simulating mergeSort(lo, hi) and its resumption point.
    static final class Frame {
        final int lo, hi, mid;
        int stage; // 0: left, 1: right, 2: merge

        Frame(int lo, int hi) {
            this.lo = lo;
            this.hi = hi;
            this.mid = lo + (hi - lo) / 2;
        }
    }

    // Stable merge: on equal keys, take the left element first.
    static void merge(Item[] a, Item[] temp,
                      int lo, int mid, int hi) {
        int i = lo, j = mid, k = lo;
        while (i < mid && j < hi) {
            if (a[i].key() <= a[j].key()) {
                temp[k++] = a[i++];
            } else {
                temp[k++] = a[j++];
            }
        }
        while (i < mid) {
            temp[k++] = a[i++];
        }
        while (j < hi) {
            temp[k++] = a[j++];
        }
        System.arraycopy(temp, lo, a, lo, hi - lo);
    }

    static void mergeSortStack(Item[] a) {
        if (a.length < 2) {
            return;
        }
        Item[] temp = new Item[a.length];
        Deque<Frame> frames = new ArrayDeque<>();
        frames.push(new Frame(0, a.length));

        while (!frames.isEmpty()) {
            Frame f = frames.peek();
            if (f.hi - f.lo <= 1) {
                frames.pop();
            } else if (f.stage == 0) {
                f.stage = 1; // When left returns: advance to stage 1.
                frames.push(new Frame(f.lo, f.mid));
            } else if (f.stage == 1) {
                f.stage = 2; // When right returns: merge.
                frames.push(new Frame(f.mid, f.hi));
            } else {
                merge(a, temp, f.lo, f.mid, f.hi);
                frames.pop();
            }
        }
    }

    private static void mergeRec(Item[] a, Item[] temp,
                                 int lo, int hi) {
        if (hi - lo <= 1) {
            return;
        }
        int mid = lo + (hi - lo) / 2;
        mergeRec(a, temp, lo, mid);
        mergeRec(a, temp, mid, hi);
        merge(a, temp, lo, mid, hi);
    }

    static void mergeSortRecursive(Item[] a) {
        Item[] temp = new Item[a.length];
        mergeRec(a, temp, 0, a.length);
    }

    record Range(int lo, int hi) {}

    private static void swap(int[] a, int x, int y) {
        int tmp = a[x];
        a[x] = a[y];
        a[y] = tmp;
    }

    // No recursion; each Range is an unfinished task.
    static void quickSortTasks(int[] a) {
        if (a.length < 2) {
            return;
        }
        Deque<Range> tasks = new ArrayDeque<>();
        tasks.push(new Range(0, a.length));

        while (!tasks.isEmpty()) {
            Range task = tasks.pop();
            int lo = task.lo(), hi = task.hi();
            if (hi - lo <= 1) {
                continue;
            }

            int pivot = a[lo + (hi - lo) / 2];
            int lt = lo, i = lo, gt = hi - 1;

            // [lo,lt) < pivot; [lt,i) == pivot;
            // [i,gt] unknown; (gt,hi) > pivot.
            while (i <= gt) {
                if (a[i] < pivot) {
                    swap(a, lt++, i++);
                } else if (a[i] > pivot) {
                    swap(a, i, gt--);
                } else {
                    i++;
                }
            }

            Range left = new Range(lo, lt);
            Range right = new Range(gt + 1, hi);
            int leftSize = lt - lo;
            int rightSize = hi - (gt + 1);

            // LIFO: push larger range first so smaller range runs first.
            if (leftSize >= rightSize) {
                if (leftSize > 1) {
                    tasks.push(left);
                }
                if (rightSize > 1) {
                    tasks.push(right);
                }
            } else {
                if (rightSize > 1) {
                    tasks.push(right);
                }
                if (leftSize > 1) {
                    tasks.push(left);
                }
            }
        }
    }

    static final class SumFrame {
        final int lo, hi, mid;
        int stage;
        long leftValue;

        SumFrame(int lo, int hi) {
            this.lo = lo;
            this.hi = hi;
            this.mid = lo + (hi - lo) / 2;
        }
    }

    // Simulates returning long values using the returned variable.
    static long sumStack(int[] a) {
        Deque<SumFrame> frames = new ArrayDeque<>();
        frames.push(new SumFrame(0, a.length));
        long returned = 0;

        while (!frames.isEmpty()) {
            SumFrame f = frames.peek();
            if (f.hi - f.lo <= 1) {
                returned = (f.hi == f.lo) ? 0L : a[f.lo];
                frames.pop();
            } else if (f.stage == 0) {
                f.stage = 1;
                frames.push(new SumFrame(f.lo, f.mid));
            } else if (f.stage == 1) {
                f.leftValue = returned; // Left child just returned.
                f.stage = 2;
                frames.push(new SumFrame(f.mid, f.hi));
            } else {
                returned = f.leftValue + returned;
                frames.pop(); // Return parent sum upward.
            }
        }
        return returned;
    }

    static int checkSmallCases() {
        int variants = 1;
        int checked = 0;
        for (int n = 0; n <= 5; n++) {
            for (int encoded = 0; encoded < variants; encoded++) {
                int[] values = new int[n];
                int code = encoded;
                long expectedSum = 0;

                Item[] items = new Item[n];
                for (int i = 0; i < n; i++) {
                    values[i] = code % 3 - 1;
                    code /= 3;
                    expectedSum += values[i];
                    items[i] = new Item(values[i], "i" + i);
                }

                int[] expectedInts = values.clone();
                Arrays.sort(expectedInts);
                int[] actualInts = values.clone();
                quickSortTasks(actualInts);

                Item[] expectedItems = items.clone();
                Arrays.sort(expectedItems,
                            Comparator.comparingInt(Item::key));
                Item[] stackItems = items.clone();
                Item[] recursiveItems = items.clone();
                mergeSortStack(stackItems);
                mergeSortRecursive(recursiveItems);

                if (!Arrays.equals(expectedInts, actualInts)
                        || !Arrays.equals(expectedItems, stackItems)
                        || !Arrays.equals(expectedItems, recursiveItems)
                        || sumStack(values) != expectedSum) {
                    throw new AssertionError(
                        "Failed input: " + Arrays.toString(values));
                }
                checked++;
            }
            variants *= 3;
        }
        return checked;
    }

    public static void main(String[] args) {
        Item[] original = {
            new Item(3, "A"),
            new Item(1, "B"),
            new Item(3, "C"),
            new Item(2, "D"),
            new Item(1, "E")
        };
        Item[] sorted = original.clone();
        mergeSortStack(sorted);

        System.out.println("Original items: "
                           + Arrays.toString(original));
        System.out.println("Stack merge: "
                           + Arrays.toString(sorted));

        Item[] recursivelySorted = original.clone();
        mergeSortRecursive(recursivelySorted);
        System.out.println("Recursive agrees: "
                           + Arrays.equals(sorted, recursivelySorted));

        int[] quick = {4, 1, 4, -2, 3, 1};
        quickSortTasks(quick);
        System.out.println("Task quicksort: "
                           + Arrays.toString(quick));

        System.out.println("Frame sum: "
                           + sumStack(new int[]{3, -1, 4, 1, 5}));
        Item[] empty = {};
        mergeSortStack(empty);
        System.out.println("Empty merge: "
                           + Arrays.toString(empty));
        int[] single = {7};
        quickSortTasks(single);
        System.out.println("Single quick: "
                           + Arrays.toString(single));

        System.out.println("Small exhaustive check: OK ("
                           + checkSmallCases() + " arrays)");
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac -encoding UTF-8 RecursionStackDemo.java
java RecursionStackDemo
```

Expected stdout:

```text
Original items: [3:A, 1:B, 3:C, 2:D, 1:E]
Stack merge: [1:B, 1:E, 2:D, 3:A, 3:C]
Recursive agrees: true
Task quicksort: [-2, 1, 1, 3, 4, 4]
Frame sum: 12
Empty merge: []
Single quick: [7]
Small exhaustive check: OK (364 arrays)
```

### Understanding the Results

- `mergeSortStack` and `mergeSortRecursive` both produce key order `[1, 1, 2, 3, 3]` while preserving `B` before `E` and `A` before `C`; that is **stability** from favoring the left half on equal keys.
- `quickSortTasks` returns a properly non-decreasing `int` array. **This quicksort does not promise stability**, and pending work only stores `Range`, with no frame waiting to merge.
- `sumStack` captures `returned` from the left child into `leftValue`, then receives the right child's value and sums them. That is something a `Range`-only worklist **cannot express cleanly**.
- Empty and single-element arrays require no splitting. Half-open ranges `[lo, hi)` mean slice length is `hi − lo`, not `hi − lo + 1`.
- The test exhaustively generates all `1 + 3 + 9 + 27 + 81 + 243 = 364` sequences of lengths 0 to 5 over `{-1, 0, 1}`. Quicksort is checked against `Arrays.sort(int[])`; `Item` merge sort is checked against object sorting by key including `id` equality in the `record`; sum is checked against linear summation.
- Exhaustive small tests can catch counterexamples in small domains; **invariant proofs**, termination arguments, and frame contracts remain the basis for trusting correctness across general inputs.

## 9. Cost Analysis and Conversion Risks

| Approach | Time | Typical Auxiliary Space | Watch Out For |
| --- | --- | --- | --- |
| Balanced recursive merge sort | `Θ(n log n)` | `O(n)` buffer + `O(log n)` call stack | Must merge after both children finish |
| Explicit-`Frame` merge sort | `Θ(n log n)` | `O(n)` buffer + `O(log n)` live frames | Stages and `peek`/`pop` must track exact resumption |
| Poor-pivot recursive quicksort | Worst-case `Θ(n²)` | Call stack can hit `O(n)` if naive | Adversarial inputs, pivot choice, duplicate groups |
| Explicit work-stack quicksort, smaller first | Expected/typical depends on pivot; worst-case `Θ(n²)` | `O(log n)` pending tasks when pushing larger first and skipping length ≤ 1 | Never confuse stack bound with time guarantee |
| Divide-and-conquer sum with return frames | `Θ(n)` | `O(log n)` frames if balanced | Must preserve `leftValue` and right child's return |

**No magic memory elimination:** an explicit stack moves frame storage onto the heap, yet still uses memory proportional to pending tasks. An algorithm with unavoidable **`Θ(n)` depth** cannot be shrunk by branch ordering; closely simulating each call with an explicit stack still needs **`Θ(n)` frames**, even though it avoids native call-stack overflow.

**Not automatically faster:** in merge sort, every step allocates a `Frame` object; allocation and GC costs can exceed the concise recursive version. Always benchmark on a real JVM with realistic inputs rather than assuming removing recursion makes code faster.

**Output ordering still matters:** if the original algorithm prints or visits in a specific order, a naive worklist stack can **reverse child visitation order**. In pre-order DFS, to visit left first you must push right first, then push left. In post-order DFS or combine algorithms, you must explicitly model the "after children ran" event.

## 10. Common Traps

1. **Pushing both children and combining immediately.** In merge sort, neither half is sorted yet; combine must be a **post-order action**, driven via `stage` or an action pushed beneath child tasks.
2. **Losing the parent frame.** Calling `pop()` before saving `mid`, `stage`, or `leftValue` leaves no state to resume after children complete.
3. **Forgetting to advance `stage` before pushing.** When the child pops, the parent still sits at the old stage and pushes the exact same child again → infinite loop or duplicate work.
4. **LIFO order reversal.** Pushing left then right executes right first. Whenever side-effect order matters, push in reverse order.
5. **Wrong interval convention.** `[lo, hi)` ends at `hi − 1` with base case `hi − lo ≤ 1`. Treating `hi` as inclusive drops elements or causes out-of-bounds reads.
6. **Ignoring equal-to-pivot elements.** Two-way quicksort on all-equal inputs can recurse heavily; three-way partitioning skips the entire equal group.
7. **Incrementing `i` after swapping with `gt`.** In three-way partitioning, the element moved from `gt` to `i` has not been inspected yet; incrementing `i` skips it.
8. **Saving only parameters, forgetting intermediate returns.** Functions returning `combine(left, right)` must retain `left` while computing `right`; a shared `returned` variable requires strict sequential return semantics.
9. **Improperly sharing mutable state across frames.** If two branches point to the same mutated copy when the algorithm expects isolation, execution order alters results; define sharing and snapshot contracts explicitly.
10. **Confusing "no call stack" with `O(1)` space.** Explicit stacks still use `O(depth)` or `O(pending tasks)`; merge sort also needs an `O(n)` buffer.
11. **Missing size-reduction guarantee.** Every non-base frame must produce strictly smaller subproblems; repeating the same range (especially around pivots/ties) grows the stack infinitely.
12. **Replacing recursion with BFS when post-order DFS is needed.** A FIFO queue does not match call-stack return behavior; using one requires redesigning combine readiness or dependency tracking.
13. **Forgetting exceptions and backtracking undo.** Recursive backtracking often undoes state as calls unwind; an explicit stack must replicate the unwind path. On exceptions, design proper cleanup rather than popping only on the happy path.
14. **Assuming small tests are enough.** Tests catch off-by-one, stage, and order bugs; invariant and progress proofs remain essential for arbitrary inputs.

## 11. Practice Exercises

**Exercise 1 — Trace the frames.** For merge sort on `[4, 1, 3, 2]`, write the stack contents after each push/pop, the stage of `[0, 4)`, and the order of `merge` calls. Prove the root merge must run last.

**Exercise 2 — Switch to an action stack.** Replace `Frame.stage` with actions `SORT(lo, hi)`, `MERGE(lo, mid, hi)`, and `RETURN` if needed. Specify push order so popping executes left, right, merge. Compare clarity and memory.

**Exercise 3 — Quicksort with ties.** Partition `[3, 1, 3, 2, 3, 1]` around pivot `3`. Find boundaries `lt, gt`; state the two child tasks pushed and why the equal-to-pivot group needs no sorting.

**Exercise 4 — Push order.** On a LIFO stack, to process branch `A` before branch `B`, in which order must you push them? If each branch merely prints its name, what happens if you push in the wrong order?

**Exercise 5 — Value-returning functions.** Convert a recursive two-branch array sum into `SumFrame`. Why is storing only `(lo, hi)` insufficient for combining after children return? Why must the parent read `returned` immediately at the right stage?

**Exercise 6 — Complexity.** For `n` elements, compare recursive merge sort and explicit-stack merge sort in time, buffer space, and frame depth. Why does moving frames to the heap not change `Θ(n log n)` time into `Θ(n)`?

**Exercise 7 — Deep skewed tree.** A recursive DFS descends a path of `100,000` nodes. Design an explicit stack holding only pending nodes/work, then contrast heap cost against recursive stack-overflow risk. If you also need **tree height**, how must child return values be stored?

**Exercise 8 — Correctness and stability tests.** Generate empty, single-element, duplicate-heavy, ascending/descending, negative/positive, and large arrays. Compare quicksort against `Arrays.sort(int[])`, and keyed merge sort against `Arrays.sort(Item[], comparator)` verifying `id` order preservation. Explain why checking **labels** is required, not just keys.

## 12. Checklist When Converting a Recursive Algorithm

- **Does the frame hold enough info?** Parameters, resumption stage, still-needed locals, and child return values if any.
- **Is the base case exact?** Handles empty, singletons, or `null` nodes per contract without spawning infinite children.
- **Is LIFO ordering right?** Identified operations before, between, and after children; pushed in the matching order.
- **Does the parent actually wait?** Uses `peek` and stages for post-order work; pops only once the frame finishes.
- **Are invariants preserved?** Before merging, both halves are sorted; before returning a sum, both child values arrived; in quicksort, outer regions are properly partitioned.
- **Does task size shrink?** Every child task is strictly shorter than its parent and never pushed redundantly.
- **Honest space accounting?** Counted heap explicit stack, merge buffer, input clone, and auxiliary state; never assumed `O(1)`.
- **Stability and side effects preserved?** If stability or visitation order matters, confirm push/merge direction preserves observable behavior.
- **Independently verified?** Compared against recursion and an oracle across edge cases, duplicates, and stage paths.

**Completion criteria:** you can identify **frames and resumption points** in a divide-and-conquer solution; recognize when a simple worklist suffices vs. when **multi-stage frames and return values** are required; convert merge sort and quicksort cleanly to `ArrayDeque`, prove execution order via invariants, and analyze time/space accurately instead of assuming an explicit stack is automatically superior.
