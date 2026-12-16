# When to Use Recursion, Fold, or Loop for Readability

Suppose a list of 100 numbers needs summing; a directory tree with thousands of subfolders needs summarizing; a data stream must stop upon encountering an invalid product. All three problems lead to the same question: **should you write recursion, use fold (`fold`/`reduce`), or write a loop?**

In functional programming, recursion often replaces loops to describe processing a structure by **base cases and inductive steps**. Fold clarifies a **repeated combination pattern** by separating traversal mechanics from aggregation. Yet loops can fit comfortably inside a functional-style program: a **locally mutated accumulator hidden from callers** does not necessarily give the function observable side effects.

There is no rule saying "functional = use recursion everywhere" or "fold is always cleaner and faster than a loop." The three forms express **different ideas**, with distinct stack costs, heap footprints, control-flow clarity, and error-handling characteristics.

This lesson belongs to the **Recursion** chapter of the **`FUNCTIONAL_PROGRAMMING`** module. It places recursion within the broader picture of *pure functions*, immutable data, higher-order functions, composition, reasoning about side effects, and context transformations such as Functor/Monad. Main examples use **Java 17**; short Haskell snippets clarify fold laws and trade-offs with lazy evaluation.

## 1. Learning Objectives

After this lesson, you can:

- Read a recursive call via its **base case**, **recursive case**, **decreasing measure**, and invariants.
- Distinguish recursion over **linear inputs** from recursion over **tree or graph structures**.
- Explain time complexity, **call stack** usage, and when `StackOverflowError` threatens.
- Distinguish **tail recursion** from non-tail recursion; understand why **Java 17 does not guarantee tail-call optimization**.
- Read `foldLeft` or `foldRight` as "initial value + combining operation + traversal order."
- Use `Stream.reduce`, `mapToLong`, and `anyMatch` per contract without confusing reduction with short-circuiting.
- Write loops with accumulators **strictly scoped inside the function**, returning immutable values or primitive results.
- Choose recursion when data shape is inherently recursive; fold when aggregating via a combining law; and loops when predictable performance or explicit control flow matters.
- Express directory tree statistics using **direct recursion**, **structural fold**, and an **explicit-stack loop**.
- Explain why processing **trees** differs from processing **cyclic graphs**, and why shared-node counting semantics must be explicit.
- Verify equivalence across all three implementations using unit tests and algebraic combination laws.
- Spot traps involving `Math.addExact`, negative numbers, associativity, overflow, mutable inputs, lazy Stream sources, exceptions, and side effects in callbacks.
- Propose practical choices based on **clarity, early-exit needs, data scale, JVM limits, and team conventions**.

## 2. Same Problem, Three Representations

Suppose a list contains only **nonnegative** `long` numbers:

```text
[10, 20, 30]
```

Goal:

\[
sum([10,20,30])=60
\]

We can use:

- **Recursion:** sum of a list = first element + sum of the rest.
- **Fold:** starting from 0, combine each element in turn using addition.
- **Loop:** iterate over each element and update a local accumulator variable.

All three return `60`, yet differ in how they **express structure and organize intermediate state**.

| Approach | Core Focus | Progress State | Primary Risk |
| --- | --- | --- | --- |
| Recursion | Smaller problem of identical form | Call stack and arguments | Deep stack; infinite loops if base case is missing |
| Fold/reduce | Applying a combiner across structure | Accumulator inside fold API | Wrong combining laws, hidden ordering, or masked errors |
| Loop | Explicit step-by-step execution | Local variables, indices, stack/queue | Leaking mutation or off-by-one loop bounds |

**Good design is never measured solely by line count.** A three-line recursive function can crash on a million elements; a ten-line loop can be easier to review than a deeply nested fold pipeline.

## 3. Recursion Solves a Problem via Smaller Instances

Example mathematical definition:

\[
sum([])=0
\]

\[
sum(x::xs)=x+sum(xs)
\]

Two components:

1. **Base case:** stop when the list is empty and return `0`.
2. **Recursive case:** split off one element and solve on the remainder.

### 3.1. Call Trace

```text
sum([10,20,30])
  = 10 + sum([20,30])
  = 10 + 20 + sum([30])
  = 10 + 20 + 30 + sum([])
  = 10 + 20 + 30 + 0
  = 60
```

This reasoning closely mirrors **induction on list length**: if we know how to solve shorter lists, we can solve the current list.

### 3.2. Three Questions to Check Every Recursive Call

- **Where does it stop?** Do base cases cover all valid terminating states?
- **How does it make progress?** Does every call shrink a finite measure, such as `remainingItems`, `depth`, or subtree size?
- **How are results combined?** Are subproblem outputs combined accurately to build the whole solution?

Without a strictly decreasing measure reaching a base case, code can spin forever or throw `StackOverflowError`.

### 3.3. Avoid Copying the List at Every Step Unnecessarily

This example performs poorly:

```java
// Sketch not recommended for large ArrayLists.
static long slowSum(List<Long> xs) {
    if (xs.isEmpty()) {
        return 0L;
    }

    return Math.addExact(
            xs.get(0),
            slowSum(new java.util.ArrayList<>(
                    xs.subList(1, xs.size())
            ))
    );
}
```

At each depth, copying almost the entire tail brings total copying cost up to `O(n²)`. Recursion itself did not create that cost—the **choice of representation and copying** did.

Using an `index` over a random-access list, or a structure with cheap tail slicing, changes cost completely. On `LinkedList`, `get(index)` is linear per access; **never assume every `List` gives `O(1)` `get(i)`**.

## 4. Recursion and the JVM Call Stack

Each call typically creates a **stack frame** holding execution state. As recursion deepens, frames remain alive until results return back up.

```mermaid
flowchart TD
    A["sum(0): waits for sum(1)"] --> B["sum(1): waits for sum(2)"]
    B --> C["sum(2): waits for sum(3)"]
    C --> D["sum(3): base case = 0"]
    D --> E["Unwind results frame by frame"]
```

For a list of length `n`, linear recursion needs **`O(n)` frames**. Maximum depth tolerated by the JVM depends on stack size, frame size, JIT optimization, and runtime environment; there is no fixed safe `n` across all machines.

### 4.1. `StackOverflowError` Is Not a Normal Data Error

When input depth is unbounded and recursion exceeds stack capacity, the JVM throws `StackOverflowError`.

Avoid operational hacks like:

```java
// Not recommended.
try {
    return summarizeRecursively(root);
} catch (StackOverflowError exhausted) {
    return fallbackValue;
}
```

because stack exhaustion leaves the program in a critical resource state, and returning a fallback silently masks incomplete computation.

When inputs can be very deep, **change the algorithm** to an explicit-stack loop, chunked processing, or a fitting structure, adding domain depth bounds if appropriate. Raising JVM stack size is only a bounded operational knob, not an algorithmic guarantee for arbitrary inputs.

## 5. What Is Tail Recursion?

A recursive call is a **tail call** if its return value is returned directly, leaving no computation after the call completes.

Not tail recursion:

```java
return Math.addExact(
        values.get(index),
        sumAt(values, index + 1)
);
```

After `sumAt` returns, the caller still must **add the current element**. The caller's frame must wait for that addition.

A tail-recursive version using an accumulator:

```java
static long sumTail(
        List<Long> values,
        int index,
        long accumulator
) {
    if (index == values.size()) {
        return accumulator;
    }

    long next = Math.addExact(
            accumulator,
            values.get(index)
    );

    return sumTail(values, index + 1, next);
}
```

Here `sumTail(...)` is the final action on that path.

### 5.1. Tail Recursion Does Not Guarantee Stack Safety in Java 17

Some compilers/languages provide **tail-call optimization** (TCO) or verify tail recursion. **Java 17 and standard JVMs do not guarantee TCO** for such recursive calls.

Hence, merely rewriting:

```text
sum(index) = item + sum(index+1)
```

into:

```text
sumTail(index, accumulator)
```

**is insufficient to conclude** that one million elements can run without overflowing the stack.

In Java, a loop is usually the clearest choice when tail recursion's only purpose is iterating linearly over deep data.

### 5.2. When Is Tail Recursion Still Useful?

- When learning how to convert **progress state** into an accumulator.
- In languages or runtimes with explicit tail-call optimization guarantees.
- When input depth is strictly bounded.
- When deriving an equivalent loop systematically.

Never adopt it just for the "tail" label while ignoring real stack risks.

## 6. Fold: Turning Repeated Structure into a Combine Operation

`Fold` captures the pattern:

\[
foldLeft(z,[x_1,x_2,\ldots,x_n],f)
=
f(\ldots f(f(z,x_1),x_2)\ldots,x_n)
\]

Where:

- `z` is the initial value, or the **identity** element when folding over a Monoid.
- `f` combines the **accumulator** and the next **element**.
- The list fixes element consumption order.

Example:

```text
z = 0
f(acc, x) = acc + x

start: 0
after 10: 10
after 20: 30
after 30: 60
```

`Fold` is valuable because it decouples:

- **How** a structure is traversed.
- **How** results are aggregated.

In functional programming, this summarizes list or tree recursion concisely. Still, **not every recursion collapses into a simple fold while retaining arbitrary control flow**.

## 7. How Do `foldLeft` and `foldRight` Differ?

Two association directions must be distinguished:

### 7.1. Left Fold

```text
foldLeft(z, [a,b,c], f)
    = f(f(f(z,a),b),c)
```

### 7.2. Right Fold

```text
foldRight(z, [a,b,c], f)
    = f(a,f(b,f(c,z)))
```

Their shapes differ; for **non-associative** or order-sensitive combiners, outputs diverge.

Subtraction example:

```text
foldLeft(0, [2,3], subtract):
    (0 - 2) - 3 = -5

foldRight(0, [2,3], subtract):
    2 - (3 - 0) = -1
```

### 7.3. Do Not Assume Every `Stream.reduce` Is Strict `foldLeft`

On sequential ordered streams, people often read `reduce` as strictly left-to-right. Yet **`Stream.reduce`'s contract requires associativity** so the runtime can split and combine partial results, especially on parallel streams.

Never rely on `reduce` **forcing left-associated evaluation** across all execution modes. When step-by-step ordering matters to business semantics, pick an explicitly ordered API or loop, and never parallelize non-associative operations.

### 7.4. Haskell `foldr` and Lazy Evaluation

In Haskell:

```haskell
import Data.List (foldl')

sumRec :: [Integer] -> Integer
sumRec []     = 0
sumRec (x:xs) = x + sumRec xs

sumFold :: [Integer] -> Integer
sumFold = foldl' (+) 0

anyTrue :: [Bool] -> Bool
anyTrue = foldr (||) False
```

`foldl'` is a stricter left fold, typically preferred for large numeric accumulators. `foldr` in a lazy language can consume infinite structures when the combiner **ignores its second argument**.

Conceptual example:

```haskell
foldr (||) False (True : repeat False)
-- True
```

Because `(||)` returns `True` without evaluating the infinite tail.

**Do not transfer that assumption blindly to Java `Stream.reduce`.** Java's strict/lazy semantics and terminal contracts differ. To halt on the first match, `anyMatch` or a loop with `return` fits much better.

## 8. Loops Do Not Contradict Functional Programming

A Java function:

```java
static long sumLoop(List<Long> values) {
    long accumulator = 0L;

    for (long value : values) {
        accumulator = Math.addExact(
                accumulator, value
        );
    }

    return accumulator;
}
```

has a mutable local variable, yet callers **can neither observe nor mutate it**, and the input collection stays untouched.

Given immutable sources, stable element value semantics, and zero external dependencies, the function remains **observably pure across its input/output contract** over the stated domain.

### 8.1. Distinguish Two Kinds of Mutation

| Mutation | Example | Risk |
| --- | --- | --- |
| **Local, unexposed** | `long accumulator` inside a method | Usually controllable; still test results |
| **Mutating shared objects** | `inputList.add(...)` or updating `static total` | Callers or other threads observe side effects |

Purity does not forbid the **CPU from ever writing to memory**. It means **reasoning purely by values without observable effects outside the contract**.

### 8.2. "Mutable Builder, Immutable Result" Is a Practical Pattern

When constructing a list:

```java
static List<String> uppercaseCopy(
        List<String> source
) {
    var result = new java.util.ArrayList<String>();

    for (String value : source) {
        result.add(value.toUpperCase(
                java.util.Locale.ROOT
        ));
    }

    return List.copyOf(result);
}
```

`result` is allocated and populated **strictly inside the function**, then returned as an unmodifiable container snapshot. Because `String` is immutable and `source` stays unmodified, this API has clean value semantics.

If elements themselves are mutable, `List.copyOf` **does not deep-copy elements**. That is a data-modeling concern, unrelated to loops vs. recursion.

## 9. Initial Decision Table

| Scenario | Option to Consider First | Why |
| --- | --- | --- |
| Summing a long list | Fold/reduce or loop | Linear aggregation, avoids deep stack |
| Simple numeric sum in Java | `mapToLong(...).reduce(...)` or loop | Clear reduction intent; balance readability/perf |
| Small tree, shallow depth, clear shape | Recursion | Code mirrors child structure directly |
| Collapsing a tree into one summary | Structural fold over tree | Separates traversal from combining logic |
| Trees potentially tens of thousands deep | Loop with `Deque` | Independent of JVM call stack |
| Cyclic graphs | Loop/DFS/BFS with `visited`, or cycle-aware recursion | Needs cycle prevention policy |
| Finding first matching element | `anyMatch`/`findFirst` or loop | Explicit early-exit contract |
| Collecting all independent validation errors | Applicative validation or accumulating loop | Fail-fast folds do not accumulate all errors |
| Multi-step stateful workflow with I/O | Explicit orchestration | Transactions, retries, cancellation need clear ownership |
| Divide-and-conquer algorithms | Recursion if depth is bounded | Reveals problem structure cleanly |

This table is a **starting point**. Always check input sizes, algebraic laws, mutability, execution timing, and business rules.

## 10. Running Example: Lists and Directory Trees

We will build a Java 17 program with **two data groups**:

1. `Numbers`: nonnegative `long` list summed in multiple ways.
2. `Entry`: a tree of `Document` and `Folder` nodes summarized for file count, folder count, and total bytes using:
   - Direct recursion.
   - **Structural fold** over the tree.
   - Iterative traversal using a `Deque<Entry>`.

Additionally, we collect **pre-order** paths via both recursion and a loop to demonstrate that ordering cannot be ignored the way addition commutes.

Inputs use immutable records and `List` snapshots. No real filesystem I/O or OS queries appear in the core.

### 10.1. Tree Model

```mermaid
flowchart TD
    R["Folder: root"] --> A["Document: README.md | 12 B"]
    R --> S["Folder: src"]
    R --> E["Folder: empty"]
    S --> B["Document: App.java | 20 B"]
    S --> C["Document: Config.java | 8 B"]
```

From this structure:

```text
documents = 3
folders   = 3  // root, src, empty
totalBytes = 40
```

Pre-order path list:

```text
root
root/README.md
root/src
root/src/App.java
root/src/Config.java
root/empty
```

**Contract:** this is a **finite, acyclic tree**. Two references pointing to the same child attached under two different branches are counted **as two occurrences during tree traversal**, rather than distinct graph node identities.

## 11. Complete Java 17 Program

Save the full program below as `RecursionFoldLoopDemo.java`. Types are nested inside the class so the example stays self-contained. All list summations use `Math.addExact` and assume `Numbers` holds only nonnegative values.

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.List;
import java.util.Objects;
import java.util.function.BiFunction;
import java.util.function.Function;

public final class RecursionFoldLoopDemo {

    private RecursionFoldLoopDemo() {}

    // =========================================================
    // 1. Immutable list input with domain contract.
    // =========================================================

    public record Numbers(List<Long> values) {
        public Numbers {
            Objects.requireNonNull(values, "values");
            values = List.copyOf(values);

            for (long value : values) {
                if (value < 0L) {
                    throw new IllegalArgumentException(
                            "Numbers must be non-negative"
                    );
                }
            }
        }
    }

    // Index-based recursion (avoids copying sublists).
    public static long sumRecursive(Numbers numbers) {
        Objects.requireNonNull(numbers, "numbers");
        return sumAt(numbers.values(), 0);
    }

    private static long sumAt(
            List<Long> values,
            int index
    ) {
        if (index == values.size()) {
            return 0L;
        }

        return Math.addExact(
                values.get(index),
                sumAt(values, index + 1)
        );
    }

    // Syntactically tail-recursive, though Java does not
    // guarantee tail-call optimization.
    public static long sumTailRecursive(Numbers numbers) {
        Objects.requireNonNull(numbers, "numbers");

        return sumTailAt(
                numbers.values(),
                0,
                0L
        );
    }

    private static long sumTailAt(
            List<Long> values,
            int index,
            long accumulator
    ) {
        if (index == values.size()) {
            return accumulator;
        }

        long next = Math.addExact(
                accumulator,
                values.get(index)
        );

        return sumTailAt(
                values,
                index + 1,
                next
        );
    }

    // Fold/reduce. Since elements are non-negative,
    // exact addition obeys the laws as long as total <= Long.MAX_VALUE.
    public static long sumFold(Numbers numbers) {
        Objects.requireNonNull(numbers, "numbers");

        return numbers.values().stream()
                .mapToLong(Long::longValue)
                .reduce(0L, Math::addExact);
    }

    // Loop with local accumulator.
    public static long sumLoop(Numbers numbers) {
        Objects.requireNonNull(numbers, "numbers");
        long total = 0L;

        for (long value : numbers.values()) {
            total = Math.addExact(total, value);
        }

        return total;
    }

    // Early exit: is any value strictly greater than threshold?
    public static boolean anyAboveLoop(
            Numbers numbers,
            long threshold
    ) {
        Objects.requireNonNull(numbers, "numbers");

        for (long value : numbers.values()) {
            if (value > threshold) {
                return true;
            }
        }

        return false;
    }

    public static boolean anyAboveStream(
            Numbers numbers,
            long threshold
    ) {
        Objects.requireNonNull(numbers, "numbers");

        return numbers.values().stream()
                .mapToLong(Long::longValue)
                .anyMatch(value -> value > threshold);
    }

    // =========================================================
    // 2. Tree data model: only Document and Folder.
    // =========================================================

    public sealed interface Entry
            permits Document, Folder {
        String name();
    }

    private static void validateName(String name) {
        Objects.requireNonNull(name, "name");

        if (name.isBlank()
                || name.equals(".")
                || name.equals("..")
                || name.contains("/")
                || name.contains("\\")) {
            throw new IllegalArgumentException(
                    "Invalid entry name"
            );
        }
    }

    public record Document(
            String name,
            long bytes
    ) implements Entry {
        public Document {
            validateName(name);

            if (bytes < 0L) {
                throw new IllegalArgumentException(
                        "Negative document size"
                );
            }
        }
    }

    public record Folder(
            String name,
            List<Entry> children
    ) implements Entry {
        public Folder {
            validateName(name);
            Objects.requireNonNull(children, "children");
            children = List.copyOf(children);
        }
    }

    // All three counts are non-negative.
    public record Summary(
            long documents,
            long folders,
            long bytes
    ) {
        public Summary {
            if (documents < 0L
                    || folders < 0L
                    || bytes < 0L) {
                throw new IllegalArgumentException(
                        "Negative summary"
                );
            }
        }

        public static Summary zero() {
            return new Summary(0L, 0L, 0L);
        }

        public Summary plus(Summary other) {
            Objects.requireNonNull(other, "other");

            return new Summary(
                    Math.addExact(
                            documents, other.documents
                    ),
                    Math.addExact(
                            folders, other.folders
                    ),
                    Math.addExact(
                            bytes, other.bytes
                    )
            );
        }
    }

    // =========================================================
    // 3. Approach 1: direct recursion over Entry.
    // =========================================================

    public static Summary summarizeRecursive(
            Entry entry
    ) {
        Objects.requireNonNull(entry, "entry");

        if (entry instanceof Document document) {
            return new Summary(
                    1L, 0L, document.bytes()
            );
        }

        Folder folder = (Folder) entry;
        Summary total = new Summary(0L, 1L, 0L);

        for (Entry child : folder.children()) {
            total = total.plus(
                    summarizeRecursive(child)
            );
        }

        return total;
    }

    // =========================================================
    // 4. Approach 2: generic structural fold over tree.
    // =========================================================

    public static <R> R foldEntry(
            Entry entry,
            Function<Document, R> onDocument,
            BiFunction<Folder, List<R>, R> onFolder
    ) {
        Objects.requireNonNull(entry, "entry");
        Objects.requireNonNull(onDocument, "onDocument");
        Objects.requireNonNull(onFolder, "onFolder");

        if (entry instanceof Document document) {
            return Objects.requireNonNull(
                    onDocument.apply(document),
                    "onDocument returned null"
            );
        }

        Folder folder = (Folder) entry;
        List<R> results = new ArrayList<>();

        for (Entry child : folder.children()) {
            results.add(
                    foldEntry(child, onDocument, onFolder)
            );
        }

        return Objects.requireNonNull(
                onFolder.apply(
                        folder,
                        List.copyOf(results)
                ),
                "onFolder returned null"
        );
    }

    public static Summary summarizeFold(Entry entry) {
        return RecursionFoldLoopDemo.<Summary>foldEntry(
                entry,
                doc -> new Summary(
                        1L, 0L, doc.bytes()
                ),
                (folder, childSummaries) -> {
                    Summary total = new Summary(
                            0L, 1L, 0L
                    );

                    for (Summary child : childSummaries) {
                        total = total.plus(child);
                    }

                    return total;
                }
        );
    }

    // =========================================================
    // 5. Approach 3: explicit stack and loop.
    // =========================================================

    public static Summary summarizeLoop(
            Entry root
    ) {
        Objects.requireNonNull(root, "root");

        Deque<Entry> pending = new ArrayDeque<>();
        pending.push(root);

        Summary total = Summary.zero();

        while (!pending.isEmpty()) {
            Entry entry = pending.pop();

            if (entry instanceof Document document) {
                total = total.plus(
                        new Summary(
                                1L, 0L, document.bytes()
                        )
                );
            } else {
                Folder folder = (Folder) entry;

                total = total.plus(
                        new Summary(0L, 1L, 0L)
                );

                // Pre-order traversal following children order.
                // LIFO stack requires pushing in reverse order.
                List<Entry> children = folder.children();

                for (int i = children.size() - 1;
                     i >= 0;
                     i--) {
                    pending.push(children.get(i));
                }
            }
        }

        return total;
    }

    // =========================================================
    // 6. Paths: recursion and loop share pre-order.
    // =========================================================

    public static List<String> pathsRecursive(
            Entry root
    ) {
        Objects.requireNonNull(root, "root");
        List<String> builder = new ArrayList<>();

        collectPaths(root, "", builder);

        return List.copyOf(builder);
    }

    private static void collectPaths(
            Entry entry,
            String parentPath,
            List<String> builder
    ) {
        String path = parentPath.isEmpty()
                ? entry.name()
                : parentPath + "/" + entry.name();

        builder.add(path);

        if (entry instanceof Folder folder) {
            for (Entry child : folder.children()) {
                collectPaths(child, path, builder);
            }
        }
    }

    private record PendingPath(
            Entry entry,
            String parentPath
    ) {}

    public static List<String> pathsLoop(
            Entry root
    ) {
        Objects.requireNonNull(root, "root");

        Deque<PendingPath> pending =
                new ArrayDeque<>();

        List<String> result = new ArrayList<>();
        pending.push(new PendingPath(root, ""));

        while (!pending.isEmpty()) {
            PendingPath frame = pending.pop();

            Entry entry = frame.entry();

            String path = frame.parentPath().isEmpty()
                    ? entry.name()
                    : frame.parentPath()
                            + "/" + entry.name();

            result.add(path);

            if (entry instanceof Folder folder) {
                List<Entry> children = folder.children();

                for (int i = children.size() - 1;
                     i >= 0;
                     i--) {
                    pending.push(
                            new PendingPath(
                                    children.get(i),
                                    path
                            )
                    );
                }
            }
        }

        return List.copyOf(result);
    }

    // =========================================================
    // 7. Demo: main acts as printing shell.
    // =========================================================

    public static void main(String[] args) {
        Numbers numbers = new Numbers(
                List.of(10L, 20L, 30L)
        );

        System.out.println(sumRecursive(numbers));     // 60
        System.out.println(sumTailRecursive(numbers)); // 60
        System.out.println(sumFold(numbers));          // 60
        System.out.println(sumLoop(numbers));          // 60

        System.out.println(
                anyAboveLoop(numbers, 25L)
        ); // true

        System.out.println(
                anyAboveStream(numbers, 25L)
        ); // true

        Entry tree = new Folder(
                "root",
                List.of(
                        new Document("README.md", 12L),
                        new Folder(
                                "src",
                                List.of(
                                        new Document(
                                                "App.java", 20L
                                        ),
                                        new Document(
                                                "Config.java", 8L
                                        )
                                )
                        ),
                        new Folder("empty", List.of())
                )
        );

        Summary recursive = summarizeRecursive(tree);
        Summary folded = summarizeFold(tree);
        Summary iterative = summarizeLoop(tree);

        System.out.println(recursive);
        // Summary[documents=3, folders=3, bytes=40]

        System.out.println(
                recursive.equals(folded)
                        && folded.equals(iterative)
        ); // true

        System.out.println(pathsRecursive(tree));
        // [root, root/README.md, root/src,
        //  root/src/App.java, root/src/Config.java,
        //  root/empty]

        System.out.println(
                pathsRecursive(tree).equals(pathsLoop(tree))
        ); // true
    }
}
```

### 11.1. Expected Results

| Computation | Result |
| --- | --- |
| `sumRecursive` | `60` |
| `sumTailRecursive` | `60` |
| `sumFold` | `60` |
| `sumLoop` | `60` |
| `anyAboveLoop(numbers,25)` | `true` |
| `anyAboveStream(numbers,25)` | `true` |
| `summarizeRecursive(tree)` | `Summary(3,3,40)` |
| `summarizeFold(tree)` | `Summary(3,3,40)` |
| `summarizeLoop(tree)` | `Summary(3,3,40)` |
| `pathsRecursive(tree)` | `["root", "root/README.md", ...]` |
| `pathsLoop(tree)` | Matches recursion in order and values |

### 11.2. Why Enforcing a Unified Input Contract Matters

`Numbers` rejects negatives, `List.copyOf` rejects null elements and isolates external mutable lists. This lets us state:

\[
0\le x_i,\quad
\sum_i x_i\le Long.MAX\_VALUE
\]

so all summation approaches **avoid overflow** and yield identical mathematical totals.

If totals exceed `long`, the code uses `Math.addExact` to **fail explicitly instead of wrapping silently**. Differences in when variants detect overflow should not be mistaken for "losing purity"—they are **error paths that belong in the specification**.

### 11.3. Why Use a Sealed Interface for the Tree?

`Entry` permits exactly two variants: `Document` and `Folder`. `Folder`'s constructor applies `List.copyOf` to snapshot its children; `Document` enforces nonnegative sizes. No external mutable object can inject children into an existing `Folder`.

With only two known types, `instanceof` followed by narrowing to `Folder` is crisp and complete. In larger modules with many node variants, consider pattern matching switches or a visitor/fold; **do not add heavy frameworks** just to distinguish two records.

### 11.4. Why Can Loop Functions Still Be Observably Pure?

`summarizeLoop` mutates `pending` and `total`, yet both are allocated **fresh per call**. No external caller holds a reference to `pending` or mutates `total`. The returned `Summary` is a value-immutable record.

The same holds for `builder` in `pathsRecursive`: the recursive helper populates a local mutable `ArrayList` that **never escapes**, returning an unmodifiable snapshot via `List.copyOf`. That is **local mutation as an implementation detail**, distinct from mutating inputs or global shared state.

### 11.5. Does Structural Fold Reduce Stack Usage?

**No.** `foldEntry` in the example still **recurses on every child**. It merely abstracts *node handling* into two callbacks:

```text
onDocument(Document) → R

onFolder(Folder, List<R from children>) → R
```

Therefore `summarizeFold` **still risks `StackOverflowError` on very deep trees**. Moreover, it allocates a child-results list per folder, which direct `summarizeRecursive` avoids.

Seeing the word `fold` never means "the stack is eliminated." Deep trees require an **iterative structural fold** with explicit frames, a custom traversal, or another representation.

## 12. Complexity Analysis

Let `n` be list size or node count, and `h` be tree depth.

| Function | Time | Auxiliary Space | Notes |
| --- | --- | --- | --- |
| `sumRecursive` | `O(n)` | `O(n)` call stack | Assumes `O(1)` `get(i)` like `ArrayList` |
| `sumTailRecursive` | `O(n)` | `O(n)` stack safely assumed | Java does not guarantee TCO |
| `sumFold` | `O(n)` | Typically `O(1)` sequential state | Pipeline overhead; runtime varies |
| `sumLoop` | `O(n)` | `O(1)` | Excludes input memory |
| `summarizeRecursive` | `O(n)` | `O(h)` call stack | Aggregates nodes |
| `summarizeFold` | `O(n)` | `O(h + b)` live path & child lists; worst-case `O(n)` | `b` tracks live child lists; see note below |
| `summarizeLoop` | `O(n)` | `O(w)` DFS frontier, up to `O(n)` | Zero recursive tree stack |
| `pathsRecursive` | `O(n + L)` or higher per path strings | `O(h + L)` | `L` = total output path string length |
| `pathsLoop` | `O(n + L)` or higher per copying | `O(w + L)` | Stores a path frame per pending node |

In `summarizeFold`, a clean conservative worst-case bound is **`O(n + h)` auxiliary memory** due to live child result lists plus stack frames; `O(h+b)` simply highlights live child list memory. Exact consumption depends on tree branching and `R` size.

For `paths...`, concatenating prefix strings can amplify work with **copied prefix lengths**; when outputs store full paths, `L` can far exceed `n` on deep trees. The table outlines asymptotic shapes rather than runtime benchmarks.

### 12.1. `O(h)` Is Unsafe Whenever `h` Can Equal `n`

A chain-shaped tree:

```text
root
  └── a
       └── b
            └── c
                 └── ...
```

has height proportional to node count. Thus tree recursion still consumes `O(n)` stack in the worst case.

Conversely, a wide shallow tree fits cleanly on a recursive stack, whereas iterative DFS buffers many sibling nodes in its queue/stack. **Neither recursion nor loops universally use less memory**; they trade off stack vs. heap footprints.

### 12.2. Even Loops Have Allocation Costs in the Demo

`summarizeLoop` allocates a `Deque<Entry>` and creates a new `Summary` per addition. That choice prioritizes **value semantics and teaching clarity**, not peak allocation tuning. If profiling dictates optimization, three local `long` variables can build one final `Summary` at the end.

A loop **does not automatically** use only primitive accumulators; cost follows concrete implementation details.

## 13. Fold Does Not Enforce Combiner Laws Automatically

With `Stream.reduce(identity, accumulator)`, the combiner must satisfy **associativity** to split and merge safely across stream partitions.

Adding nonnegative integers:

```java
long result = numbers.stream()
        .mapToLong(Long::longValue)
        .reduce(0L, Math::addExact);
```

Within the domain where **sums do not overflow `long`**, addition has identity `0` and is associative.

By contrast, using subtraction:

```java
long result = numbers.stream()
        .mapToLong(Long::longValue)
        .reduce(0L, (a, b) -> a - b);
```

violates associativity. Never rely on it for **parallel reduction**. If business logic means "subtract each entry sequentially from 100," write an explicit ordered loop or left fold.

### 13.1. Monoid Laws Guide Fold Choices

A Monoid consists of:

- `empty`: left and right identity.
- `combine`: associative binary operation.

For `Summary`:

```text
empty = Summary(0,0,0)

combine = component-wise addition
```

Within non-overflowing bounds, `Summary.plus` obeys:

```text
zero.plus(s) = s

s.plus(zero) = s

a.plus(b).plus(c) = a.plus(b.plus(c))
```

That is why tree statistics fold cleanly: **you only specify how child summaries combine**.

### 13.2. `Math.addExact` and Domain Restrictions on Algebraic Laws

`Math.addExact` throws on overflow. Across mixed positive and negative `long`s, one parenthesization can overflow midway **even though another parenthesization yields an in-range total**.

Example:

```text
[Long.MAX_VALUE, 1, -1]
```

Left-to-right addition overflows at `MAX + 1`, whereas grouping `1 + (-1)` first succeeds.

Therefore **never call `Math.addExact` a total Monoid across all `long`s**. Our demo restricts inputs to nonnegative values; whenever the final total fits, every nonnegative prefix sum fits too. For arbitrary signed values under arbitrary grouping, `BigInteger` or modeled failure policies fit better.

## 14. Traversal Order and Non-Commutative Aggregation

Counts and byte sums commute under addition, so results are **insensitive to visit order** when non-overflowing.

Path listings:

```text
[root/README.md, root/src, root/src/App.java]
```

require a **meaningful order**, such as input children pre-order.

### 14.1. Why Must the Loop Push in Reverse?

`ArrayDeque.push` inserts at the deque head, and `pop` removes from the head: **LIFO**.

If children are:

```text
[A, B, C]
```

and you push `A, B, C`, popping yields `C, B, A`. To visit `A, B, C`, push **`C, B, A`**.

In the demo:

```java
for (int i = children.size() - 1;
     i >= 0;
     i--) {
    pending.push(children.get(i));
}
```

keeps loop pre-order identical to first-to-last recursion.

### 14.2. Never Depend on an Unordered Set for Pre-Order

If `Folder.children` came from a `HashSet` converted directly to a `List` without sorting, callers must not expect deterministic business ordering.

For reproducible order:

- Store children in a contracted ordered list.
- Or sort with an explicit `Comparator` before traversing.
- Separate "must visit every node" from "must emit nodes in a contracted order."

## 15. Trees vs. Graphs: A Critical Boundary

`Entry` models a **finite tree**. Trees normally have one unique path from the root to each **occurrence**. General graphs may have:

- Nodes referenced by multiple parents.
- Cycles.
- Back edges pointing to ancestors.
- Graphs too large for RAM.

This recursion:

```java
for (Entry child : folder.children()) {
    summarizeRecursive(child);
}
```

performs zero cycle detection. It is **not a general graph algorithm**.

### 15.1. On Graphs, Specify What "Counting Nodes" Means

Suppose both `A` and `B` point to `C`:

```text
root
  ├── A ──► C
  └── B ──► C
```

If counting **path occurrences**, `C` counts twice.

If counting **unique nodes**, track a `visited` set keyed by **clearly defined identity**, such as `NodeId`. Loops/DFS/BFS must then check `visited` before expanding a node.

Choosing `HashSet<NodeId>` vs. `IdentityHashMap` depends on **domain node identity**: never guess whether "same object reference" or "equal fields" defines entity identity without domain confirmation.

### 15.2. Cycles Require Explicit Detection or Handling Policies

A cyclic graph:

```text
A → B → C → A
```

sends naive traversal into an infinite run. Track a **`visited` set**, bound traversals, or pick specialized algorithms for cycle detection, connected components, topological order, or shortest paths.

Neither recursion nor loops handle cycles automatically. **Data modeling and traversal invariants dictate what tracking is needed.**

## 16. Early Exit: Loops or Specialized Operations Often Beat Fold

Suppose we want to check whether any number exceeds `25`. Summing the whole list is unnecessary.

```java
static boolean anyAbove(List<Long> values, long limit) {
    for (long value : values) {
        if (value > limit) {
            return true;
        }
    }

    return false;
}
```

With Streams:

```java
boolean found = values.stream()
        .anyMatch(value -> value > 25L);
```

Both clearly express **stopping as soon as enough information is found**. On sequential streams, `anyMatch` is a **short-circuiting terminal operation**.

### 16.1. Why Avoid `reduce` for Existence Checks?

```java
boolean found = values.stream()
        .reduce(
                false,
                (acc, value) -> acc || value > 25L,
                Boolean::logicalOr
        );
```

Although this returns the right `boolean` on finite sources, **`reduce` makes no promise to short-circuit once `acc` turns true**. It also requires associativity and can split/merge work in parallel runs.

For existence, `anyMatch` states intent clearly. For the first match under encounter order, `findFirst` fits. When checks can fail or prioritize conditions, a plain loop is often cleanest.

### 16.2. Recursion Can Short-Circuit Too, With Stack Caveats

```java
static boolean anyAboveRec(
        List<Long> values,
        int index,
        long limit
) {
    if (index == values.size()) {
        return false;
    }

    return values.get(index) > limit
            || anyAboveRec(
                    values,
                    index + 1,
                    limit
            );
}
```

`||` short-circuits: once a match appears, no further recursive calls run. Yet when no match exists or the match sits near the end, stack depth still reaches `n`.

This highlights the gap between **early-exit capability** and **recursion depth risk**: one never eliminates the other.

## 17. Errors: Fold or Halt on Failure?

Real pipelines encounter failures:

```text
parse input
  → validate quantity
  → lookup price
  → calculate amount
```

When individual steps return `Result<T>`, folding a list demands an explicit **error strategy**:

- **Fail-fast:** stop at the first failure, skipping subsequent work.
- **Collect errors:** validate independent items and gather all failures.
- **Partial result:** keep valid items while flagging invalid ones.
- **Transactional / all-or-nothing:** publish nothing if any step fails.

### 17.1. Reify Failures as Named Values

A model:

```text
parseLine : RawLine → Result<ValidLine, InputError>
priceLine : ValidLine → Result<PricedLine, PriceError>
```

With `Result.flatMap`, dependent steps compose cleanly. Yet **folding across many items** adds a choice: if one line fails, keep processing other lines or abort?

An explicit loop makes multi-outcome policies transparent:

```java
// Sketch matching application domain types:
List<LineError> errors = new ArrayList<>();
List<PricedLine> accepted = new ArrayList<>();

for (RawLine line : input) {
    Result<PricedLine, LineError> result =
            processLine(line);

    if (result.isFailure()) {
        errors.add(result.error());
    } else {
        accepted.add(result.value());
    }
}
```

This is **not a standalone file**; `Result`, `RawLine`, `LineError`, and `processLine` are illustrative APIs. The takeaway: a loop makes **two differently purposed accumulators** and an **error-collection policy** effortless to read.

When returning results, seal lists into immutable snapshots rather than exposing mutable builders.

### 17.2. Folding Does Not Turn Fail-Fast Validation into Applicative Validation

`Result.flatMap` is fail-fast, keeping the first failure. Collecting **all independent errors** calls for Validation/Applicative combinators or an explicit accumulating loop.

Never flatten distinct errors into `Optional.empty()` merely to keep a fold signature simple; that discards actionable diagnostics for fixes, retries, and user reporting.

## 18. Pure Core / Imperative Shell Across All Three Approaches

Recursion, fold, and loops can each be **pure** or **effectful**.

| Traversal | Pure When | Effectful When |
| --- | --- | --- |
| Recursion | Reads value data, returns value data | Mutates shared state, writes DB per node |
| Fold | Pure combiner, stable input source | Accumulator/callback mutates globals |
| Loop | Updates only local vars/builders, leaves inputs intact | Mutates input list, performs network I/O inside loop |

Anti-pattern:

```java
static long sumAndAudit(List<Long> values) {
    return values.stream()
            .peek(value -> auditRepository.save(value))
            .mapToLong(Long::longValue)
            .sum();
}
```

Here `auditRepository` is illustrative. When auditing is a **mandatory** side effect, `peek`/map stages cannot guarantee per-element execution under stream laziness, short-circuiting, and terminal optimizations.

Cleaner architecture:

```text
Shell: load input snapshot
  ↓
Core: aggregate with pure recursion / fold / loop
  ↓
Immutable Summary / Result values
  ↓
Shell: persist output, execute transactions / audits
```

### 18.1. Local Mutation Is Implementation Detail, Not Global State

During code review, ask:

1. Does anything outside the function hold a reference to the builder?
2. Does the function mutate inputs or a singleton?
3. Can callbacks change behavior with wall-clock time?
4. Do two calls with equal inputs return equal values or matching errors?
5. On retry after failure, will duplicate emails or DB writes fire?

If local variables never escape, having `for` or `while` leaves functional reasoning intact.

## 19. Structural Transformation: When Recursion Expresses Intent Best

Not every tree problem reduces to a single scalar summary. Often we **transform nodes while preserving tree shape**.

For instance, renaming every `Document` while preserving `Folder` names:

```java
import java.util.List;
import java.util.function.UnaryOperator;

// Uses Entry, Folder, and Document from RecursionFoldLoopDemo.
static Entry renameDocuments(
        Entry entry,
        UnaryOperator<String> rename
) {
    if (entry instanceof Document document) {
        return new Document(
                rename.apply(document.name()),
                document.bytes()
        );
    }

    Folder folder = (Folder) entry;

    List<Entry> transformed = folder.children()
            .stream()
            .map(child -> renameDocuments(
                    child, rename
            ))
            .toList();

    return new Folder(folder.name(), transformed);
}
```

This is an **illustrative snippet**; placing it in a separate class requires importing or qualifying the nested types from `RecursionFoldLoopDemo`. Check non-null `rename` and ensure returned names stay valid—`Document`'s constructor rejects invalid names.

Because output keeps roughly the original tree structure, **recursion mirrors the data model directly**. An equivalent loop needs frames tracking nodes, child indices, and partially constructed child lists.

### 19.1. Why Recursion Shines on Small Trees

Every node handles just two cases:

- If a leaf, transform the leaf.
- If a folder, transform children and assemble a new folder.

Code matches the **inductive tree definition**. When depth is tightly bounded, this beats managing `currentIndex`, `parentStack`, and `resultFrames` manually.

### 19.2. When Depth Grows Huge, Iterative Traversal Still Wins

If user data can nest 50,000 folders deep, recursive tree mapping will blow the JVM stack. Consider:

- Input depth validation limits.
- Explicit stacks with post-order tree reconstruction.
- Stack-safe tree-transformation utilities or trampolines.
- Flat relational storage (`nodeId,parentId`) processed iteratively.

**Readability never excuses crashing on valid inputs.** Meet both domain specifications and operational bounds.

## 20. `foldEntry` Is a Structural Fold, Not Just List Reduction

In the main demo:

```java
public static <R> R foldEntry(
        Entry entry,
        Function<Document, R> onDocument,
        BiFunction<Folder, List<R>, R> onFolder
);
```

Defines:

```text
fold(Document):
    onDocument(document)

fold(Folder(children)):
    onFolder(folder, [
        fold(child1),
        fold(child2),
        ...
    ])
```

This is a **structural fold** (intuitively a catamorphism). Each child resolves before invoking the enclosing folder's handler.

### 20.1. Separating Traversal from Aggregation Rules

Using the exact same `foldEntry`, we can compute:

- Node count.
- Total bytes.
- Formatted description strings.
- Lists of filenames.
- Domain summary reports.

Node counting example:

```java
int nodeCount =
        RecursionFoldLoopDemo.<Integer>foldEntry(
                tree,
                document -> 1,
                (folder, childCounts) -> {
                    int count = 1;

                    for (int childCount : childCounts) {
                        count = Math.addExact(
                                count, childCount
                        );
                    }

                    return count;
                }
        );
```

Using `tree` of type `RecursionFoldLoopDemo.Entry` from the demo, `nodeCount == 6`.

### 20.2. Keep Abstraction Costs Visible

`foldEntry` builds an `ArrayList<R>` of child results and snapshots it via `List.copyOf` before calling `onFolder`. Ownership semantics are clear, at the cost of per-folder list allocations.

Direct `summarizeRecursive` adds child summaries straight into a running total without allocating intermediate lists. DFS `summarizeLoop` updates counters directly on visit.

**Fold is a reuse abstraction for recursive structure**, not a guarantee of lower CPU, heap, or stack cost.

### 20.3. Laws Required Before Restructuring Combination

In `summarizeFold`, `Summary.plus` runs sequentially over children. Parallelizing branches or regrouping requires `plus` to preserve laws over the **non-overflowing domain** with zero side effects.

Swapping in a non-associative combiner changes answers whenever work splits differently across the same tree.

## 21. Debugging and Observability

Deep recursion can obscure stack traces under dozens of identical method frames. Nested folds obscure control inside callbacks. Loops risk state bugs across updates.

Apply targeted practices:

### 21.1. For Recursion

- Document base cases and progress measures explicitly in code reviews.
- Use **tiny trees** and linear chains to catch off-by-one defects.
- Set conditional breakpoints in leaf vs. folder branches.
- Check **combine order** matches business semantics.
- Enforce depth bounds or move to loops when depth is uncontrolled.

### 21.2. For Fold

- Name `identity` and `combine` clearly.
- Test `combine(z,x)=x` and associativity across the valid domain.
- Never hide I/O or shared mutations inside combiner lambdas.
- When a fold grows cryptic, translate it into an **equivalent loop to cross-check**—that is good engineering, not failing at functional style.

### 21.3. For Loops

- Verify initial accumulator state.
- Check termination bounds, `break`, and early `return` paths.
- Confirm every node enters the stack/queue the exact expected number of times under **traversal semantics**.
- In DFS, double-check push and pop ordering.
- Never return mutable builders directly or store uncopied aliases.

### 21.4. Do Not Leave Debug Side Effects Inside Core Mappers

`System.out.println` inside a mapper helps temporarily while diagnosing bugs, yet leaving it inside the pure core breaks equational reasoning. Prefer unit tests and debugger breakpoints during development, keeping production telemetry cleanly at boundaries without exposing sensitive data.

## 22. JUnit 5 Test Suite

Place `RecursionFoldLoopDemo.java` in main sources and `RecursionFoldLoopDemoTest.java` in test sources with JUnit Jupiter.

The suite covers **happy paths**, **empty inputs**, **immutability**, **three-way cross-checks**, **pre-order verification**, **overflow detection**, and **extreme depth solely on the iterative variant**.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.Test;

class RecursionFoldLoopDemoTest {

    private static RecursionFoldLoopDemo.Entry sampleTree() {
        return new RecursionFoldLoopDemo.Folder(
                "root",
                List.of(
                        new RecursionFoldLoopDemo.Document(
                                "README.md", 12L
                        ),
                        new RecursionFoldLoopDemo.Folder(
                                "src",
                                List.of(
                                        new RecursionFoldLoopDemo.Document(
                                                "App.java", 20L
                                        ),
                                        new RecursionFoldLoopDemo.Document(
                                                "Config.java", 8L
                                        )
                                )
                        ),
                        new RecursionFoldLoopDemo.Folder(
                                "empty",
                                List.of()
                        )
                )
        );
    }

    @Test
    void emptyNumbersHaveZeroSum() {
        var numbers = new RecursionFoldLoopDemo.Numbers(
                List.of()
        );

        assertEquals(
                0L,
                RecursionFoldLoopDemo.sumRecursive(numbers)
        );
        assertEquals(
                0L,
                RecursionFoldLoopDemo.sumTailRecursive(numbers)
        );
        assertEquals(
                0L,
                RecursionFoldLoopDemo.sumFold(numbers)
        );
        assertEquals(
                0L,
                RecursionFoldLoopDemo.sumLoop(numbers)
        );
    }

    @Test
    void fourWaysAgreeOnSmallNumbers() {
        var numbers = new RecursionFoldLoopDemo.Numbers(
                List.of(10L, 20L, 30L)
        );

        assertEquals(
                60L,
                RecursionFoldLoopDemo.sumRecursive(numbers)
        );
        assertEquals(
                60L,
                RecursionFoldLoopDemo.sumTailRecursive(numbers)
        );
        assertEquals(
                60L,
                RecursionFoldLoopDemo.sumFold(numbers)
        );
        assertEquals(
                60L,
                RecursionFoldLoopDemo.sumLoop(numbers)
        );
    }

    @Test
    void sumOfOneElementIsThatElement() {
        var numbers = new RecursionFoldLoopDemo.Numbers(
                List.of(7L)
        );

        assertEquals(
                7L,
                RecursionFoldLoopDemo.sumRecursive(numbers)
        );
        assertEquals(
                7L,
                RecursionFoldLoopDemo.sumFold(numbers)
        );
        assertEquals(
                7L,
                RecursionFoldLoopDemo.sumLoop(numbers)
        );
    }

    @Test
    void numbersRejectNegativeValues() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new RecursionFoldLoopDemo.Numbers(
                        List.of(1L, -1L)
                )
        );
    }

    @Test
    void numbersCopyTheirInputList() {
        var input = new ArrayList<Long>();
        input.add(10L);
        input.add(20L);

        var numbers = new RecursionFoldLoopDemo.Numbers(
                input
        );

        input.add(100L);

        assertEquals(
                30L,
                RecursionFoldLoopDemo.sumLoop(numbers)
        );
        assertEquals(2, numbers.values().size());

        assertThrows(
                UnsupportedOperationException.class,
                () -> numbers.values().add(30L)
        );
    }

    @Test
    void allSumMethodsReportOverflow() {
        var numbers = new RecursionFoldLoopDemo.Numbers(
                List.of(Long.MAX_VALUE, 1L)
        );

        assertThrows(
                ArithmeticException.class,
                () -> RecursionFoldLoopDemo
                        .sumRecursive(numbers)
        );
        assertThrows(
                ArithmeticException.class,
                () -> RecursionFoldLoopDemo
                        .sumTailRecursive(numbers)
        );
        assertThrows(
                ArithmeticException.class,
                () -> RecursionFoldLoopDemo
                        .sumFold(numbers)
        );
        assertThrows(
                ArithmeticException.class,
                () -> RecursionFoldLoopDemo
                        .sumLoop(numbers)
        );
    }

    @Test
    void earlyExitQueriesAgree() {
        var numbers = new RecursionFoldLoopDemo.Numbers(
                List.of(10L, 20L, 30L)
        );

        assertEquals(
                RecursionFoldLoopDemo.anyAboveLoop(
                        numbers, 25L
                ),
                RecursionFoldLoopDemo.anyAboveStream(
                        numbers, 25L
                )
        );

        assertTrue(
                RecursionFoldLoopDemo.anyAboveLoop(
                        numbers, 25L
                )
        );

        assertFalse(
                RecursionFoldLoopDemo.anyAboveStream(
                        numbers, 30L
                )
        );
    }

    @Test
    void emptyEarlyExitIsFalse() {
        var numbers = new RecursionFoldLoopDemo.Numbers(
                List.of()
        );

        assertFalse(
                RecursionFoldLoopDemo.anyAboveLoop(
                        numbers, 0L
                )
        );

        assertFalse(
                RecursionFoldLoopDemo.anyAboveStream(
                        numbers, 0L
                )
        );
    }

    @Test
    void documentIsTheRecursiveBaseCase() {
        RecursionFoldLoopDemo.Entry entry =
                new RecursionFoldLoopDemo.Document(
                        "file.txt", 7L
                );

        var expected = new RecursionFoldLoopDemo.Summary(
                1L, 0L, 7L
        );

        assertEquals(
                expected,
                RecursionFoldLoopDemo.summarizeRecursive(entry)
        );
        assertEquals(
                expected,
                RecursionFoldLoopDemo.summarizeFold(entry)
        );
        assertEquals(
                expected,
                RecursionFoldLoopDemo.summarizeLoop(entry)
        );
    }

    @Test
    void emptyFolderStillCountsAsOneFolder() {
        RecursionFoldLoopDemo.Entry entry =
                new RecursionFoldLoopDemo.Folder(
                        "empty", List.of()
                );

        var expected = new RecursionFoldLoopDemo.Summary(
                0L, 1L, 0L
        );

        assertEquals(
                expected,
                RecursionFoldLoopDemo.summarizeRecursive(entry)
        );
        assertEquals(
                expected,
                RecursionFoldLoopDemo.summarizeFold(entry)
        );
        assertEquals(
                expected,
                RecursionFoldLoopDemo.summarizeLoop(entry)
        );
    }

    @Test
    void allTreeSummariesMatch() {
        var tree = sampleTree();

        var expected = new RecursionFoldLoopDemo.Summary(
                3L, 3L, 40L
        );

        assertEquals(
                expected,
                RecursionFoldLoopDemo.summarizeRecursive(tree)
        );
        assertEquals(
                expected,
                RecursionFoldLoopDemo.summarizeFold(tree)
        );
        assertEquals(
                expected,
                RecursionFoldLoopDemo.summarizeLoop(tree)
        );
    }

    @Test
    void foldCanCountNodesWithAnotherRule() {
        int count =
                RecursionFoldLoopDemo.<Integer>foldEntry(
                        sampleTree(),
                        document -> 1,
                        (folder, childCounts) -> {
                            int total = 1;
                            for (int child : childCounts) {
                                total = Math.addExact(
                                        total, child
                                );
                            }
                            return total;
                        }
                );

        assertEquals(6, count);
    }

    @Test
    void foldDoesNotExposeMutableChildResults() {
        RecursionFoldLoopDemo.Entry tree =
                new RecursionFoldLoopDemo.Folder(
                        "root",
                        List.of(
                                new RecursionFoldLoopDemo.Document(
                                        "a", 1L
                                )
                        )
                );

        String result =
                RecursionFoldLoopDemo.<String>foldEntry(
                        tree,
                        doc -> doc.name(),
                        (folder, children) -> {
                            assertThrows(
                                    UnsupportedOperationException.class,
                                    () -> children.add("extra")
                            );
                            return folder.name();
                        }
                );

        assertEquals("root", result);
    }

    @Test
    void recursiveAndLoopPathsKeepPreorder() {
        var tree = sampleTree();

        var expected = List.of(
                "root",
                "root/README.md",
                "root/src",
                "root/src/App.java",
                "root/src/Config.java",
                "root/empty"
        );

        assertEquals(
                expected,
                RecursionFoldLoopDemo.pathsRecursive(tree)
        );

        assertEquals(
                expected,
                RecursionFoldLoopDemo.pathsLoop(tree)
        );
    }

    @Test
    void pathResultIsUnmodifiable() {
        var paths = RecursionFoldLoopDemo.pathsLoop(
                sampleTree()
        );

        assertThrows(
                UnsupportedOperationException.class,
                () -> paths.add("extra")
        );
    }

    @Test
    void folderCopiesItsMutableChildren() {
        var original =
                new ArrayList<RecursionFoldLoopDemo.Entry>();

        original.add(
                new RecursionFoldLoopDemo.Document(
                        "first.txt", 5L
                )
        );

        var folder = new RecursionFoldLoopDemo.Folder(
                "root", original
        );

        original.add(
                new RecursionFoldLoopDemo.Document(
                        "second.txt", 100L
                )
        );

        assertEquals(1, folder.children().size());

        assertEquals(
                new RecursionFoldLoopDemo.Summary(
                        1L, 1L, 5L
                ),
                RecursionFoldLoopDemo.summarizeLoop(folder)
        );

        assertThrows(
                UnsupportedOperationException.class,
                () -> folder.children().clear()
        );
    }

    @Test
    void entryNamesAndSizesAreValidated() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new RecursionFoldLoopDemo.Document(
                        "../escape", 1L
                )
        );

        assertThrows(
                IllegalArgumentException.class,
                () -> new RecursionFoldLoopDemo.Document(
                        "bad.txt", -1L
                )
        );

        assertThrows(
                IllegalArgumentException.class,
                () -> new RecursionFoldLoopDemo.Folder(
                        " ", List.of()
                )
        );
    }

    @Test
    void summaryHasIdentityAndAssociativityForSmallValues() {
        var zero = RecursionFoldLoopDemo.Summary.zero();

        var a = new RecursionFoldLoopDemo.Summary(
                1L, 0L, 10L
        );

        var b = new RecursionFoldLoopDemo.Summary(
                0L, 1L, 0L
        );

        var c = new RecursionFoldLoopDemo.Summary(
                2L, 0L, 20L
        );

        assertEquals(a, zero.plus(a));
        assertEquals(a, a.plus(zero));

        assertEquals(
                a.plus(b).plus(c),
                a.plus(b.plus(c))
        );
    }

    @Test
    void explicitStackHandlesVeryDeepTree() {
        RecursionFoldLoopDemo.Entry current =
                new RecursionFoldLoopDemo.Document(
                        "leaf", 7L
                );

        // Build chain-shaped tree without recursion.
        for (int i = 0; i < 12_000; i++) {
            current = new RecursionFoldLoopDemo.Folder(
                    "level" + i,
                    List.of(current)
            );
        }

        var summary =
                RecursionFoldLoopDemo.summarizeLoop(current);

        assertEquals(
                new RecursionFoldLoopDemo.Summary(
                        1L, 12_000L, 7L
                ),
                summary
        );

        // Do NOT call summarizeRecursive or summarizeFold
        // on this tree: they depend on the JVM call stack.
    }

    @Test
    void smallGeneratedListsHaveEqualSums() {
        List<Long> source = new ArrayList<>();

        for (long i = 0L; i < 100L; i++) {
            source.add(i);
        }

        var values = new RecursionFoldLoopDemo.Numbers(
                source
        );

        long recursive =
                RecursionFoldLoopDemo.sumRecursive(values);

        assertEquals(4_950L, recursive);

        assertEquals(
                recursive,
                RecursionFoldLoopDemo.sumTailRecursive(values)
        );
        assertEquals(
                recursive,
                RecursionFoldLoopDemo.sumFold(values)
        );
        assertEquals(
                recursive,
                RecursionFoldLoopDemo.sumLoop(values)
        );
    }

    @Test
    void foldRejectsNullCallbackResults() {
        var document = new RecursionFoldLoopDemo.Document(
                "x", 0L
        );

        assertThrows(
                NullPointerException.class,
                () -> RecursionFoldLoopDemo.<String>foldEntry(
                        document,
                        doc -> null,
                        (folder, results) -> "unused"
                )
        );

        var folder = new RecursionFoldLoopDemo.Folder(
                "empty", List.of()
        );

        assertThrows(
                NullPointerException.class,
                () -> RecursionFoldLoopDemo.<String>foldEntry(
                        folder,
                        doc -> "unused",
                        (f, results) -> null
                )
        );
    }
}
```

### 22.1. Why Does the Very Deep Tree Test Use Only the Loop?

`explicitStackHandlesVeryDeepTree` nests 12,000 folders and invokes **only `summarizeLoop`**. This proves the loop implementation does not create Java call frames proportional to tree depth. It does **not prove** every input shape or scale fits safely in heap.

Calling recursion on huge depths inside default unit tests couples CI stability to JVM stack flags and causes noisy resource failures. Unit-test contracted depths, while keeping stress tests and resource caps separate.

### 22.2. Law Tests Do Not Prove Every Input Automatically

`summaryHasIdentityAndAssociativityForSmallValues` tests three instances. It acts as a **bug-catching test**, not a mathematical proof for all `Summary` values. Full assurance relies on identifying non-overflowing domains and component-wise addition associativity.

### 22.3. Identical Results Do Not Imply Identical Costs

`summarizeRecursive`, `summarizeFold`, and `summarizeLoop` produce identical answers on the sample tree, yet differ in:

- Allocation counts.
- Stack vs. heap pressure.
- Per-node overhead details.
- Suitability for deep inputs.

Unit tests protect **output semantics**; benchmarks and profiling evaluate **operational cost**.

## 23. Reading Test Coverage by Contract, Not Style

The suite guards these invariants:

| Group | Verified Property |
| --- | --- |
| Base case | Empty list sums to 0; single document and empty folder yield exact summaries |
| Equivalence | Four list sum methods and three tree summarizers return identical values |
| Immutability | Input lists defensively copied; output paths unmodifiable |
| Errors | Negative numbers/invalid names rejected; overflow throws explicitly |
| Composition | `Summary` obeys identity and associativity on small values |
| Order | Both traversals emit exact pre-order paths |
| Stack | Iterative summarizer handles very deep linear chains |
| Fold | Folder callbacks receive unmodifiable child snapshots and null returns fail |

A program passing all these checks can still have **bugs on other inputs**. For instance, filenames valid on one OS fail on another; our examples manipulate abstract path strings rather than querying real filesystems.

## 24. Practical Trade-Offs: Choosing Recursion, Fold, or Loop

### 24.1. Advantages of Recursion

- Mirrors trees and inductive data directly.
- Separates base cases from recursive steps cleanly.
- Fits divide and conquer, parsers, AST traversal, trees, and backtracking.
- Naturally builds immutable outputs from smaller subresults.

**Trade-offs:** bounded call stack, fragile on uncontrolled depth, and potential allocation spikes when copying structures carelessly.

### 24.2. Advantages of Fold

- Expresses "structure + aggregation rule" cleanly.
- Reuses traversal logic across multiple summary outputs.
- Identity and associativity laws guide reasoning and optimization.
- Integrates cleanly with collection `map`/`filter` pipelines.

**Trade-offs:** can obscure control flow, struggles with early exit, introduces allocation/boxing overhead, and structural folds may still recurse internally.

### 24.3. Advantages of Loops

- Explicit control flow and accumulator updates.
- Stack usage stays independent of iteration count.
- Ideal for huge linear scans and early exits.
- Works smoothly with `Deque`/queues for complex traversals.

**Trade-offs:** excessive mutable variables cause bugs if unscoped, and converting recursion requires managing explicit stacks and ordering carefully.

### 24.4. Maintainability Cost

A team immersed in Java Streams finds `reduce` second nature. A compiler team building AST passes reads structural recursion effortlessly. A batch-processing team optimizing millions of rows prefers explicit loops.

Readability depends on **team familiarity, naming, abstraction depth, invariant docs, and debuggability**, never syntax alone.

## 25. Do Not Optimize Before Finding the Bottleneck

One engineer might declare:

> "Recursion looks more functional, so always use recursion."

Another might insist:

> "Loops are fastest, so rewrite every fold as a loop."

Both absolutes miss the mark. A pragmatic workflow:

1. **Specify correctness criteria:** empty inputs, order, overflow, mutability, error handling, early exits.
2. **Pick the clearest representation** for your data shape and team.
3. **Verify equivalence** with examples and edge-case counterexamples.
4. **Measure realistically** when latency, stack, or heap matters.
5. **Optimize hotspots** while retaining tests against regressions.

### 25.1. Benchmarking Ideas

A benchmark might compare:

- Lists of 1,000, 100,000, and 1,000,000 numbers.
- Wide shallow trees vs. deep narrow trees.
- Early exits at the start, middle, and end.
- Child-list allocations inside structural folds.
- Retained snapshots in memory.
- CPU time, allocation rates, GC pressure, and peak stack usage.

**Never time one tiny run with `System.nanoTime()` and draw broad conclusions.** JVM warm-up, JIT compilation, and GC distort micro-runs. For serious Java benchmarking, use JMH with isolated harnesses and recorded configurations. This lesson does not execute benchmarks.

### 25.2. Tail Recursion Must Be Judged Against the Runtime

Tail recursion shines in runtimes guaranteeing tail-call elimination, yet **never matches loop stack safety in Java 17**. That reflects the gap between **algorithmic structure** and **runtime guarantees**.

## 26. Refactoring Table: Same Idea Written Three Ways

### 26.1. Summing a List

| Recursion | Fold | Loop |
| --- | --- | --- |
| `sumAt(values,i)` | `reduce(0,addExact)` | `for (long v : values)` |
| Base case at `i == size` | Identity at `0` | Accumulator initialized to `0` |
| Combine `head + recurse(tail)` | Apply `combine(acc,v)` | `acc=combine(acc,v)` |
| Uses `O(n)` stack when deep | Avoids recursion in user code | Zero recursion |

### 26.2. Summarizing a Tree

| Recursion | Structural Fold | Explicit Stack |
| --- | --- | --- |
| `summarizeRecursive` | `foldEntry(onDoc,onFolder)` | `summarizeLoop` |
| Explicit leaf/folder branches | Abstracts node behavior | Traverses via `Deque` |
| Stack depth `h` | Still stack depth `h` | Heap frontier per traversal |
| Minimal abstraction | Reused across many summaries | Handles extreme depths |
| Combines child summaries directly | Callbacks receive child list | Updates summary on node pop |

### 26.3. When Intent Is Clear, Do Not Rewrite Just for a Keyword

If existing code reads:

```java
for (long value : values) {
    total = Math.addExact(total, value);
}
```

and is trivial to review with no new variations needed, refactoring into a custom `foldLeft` purely for "functional style" increases cognitive load.

Conversely, if ten different aggregations walk the exact same tree type, duplicating traversal mechanics invites bugs—extracting a well-named structural fold pays dividends.

## 27. Common Misconceptions

**"Functional programming bans `for` or `while`."** False. What matters are value contracts and observable side effects, not banning local loop variables.

**"Using recursion automatically guarantees purity."** False. Recursive functions can still write files or mutate globals.

**"Using a loop automatically means impure code."** False. Encapsulated local accumulators can implement strictly pure functions.

**"Tail recursion is always stack-safe in Java 17."** False. The JVM does not guarantee tail-call optimization.

**"`sumAt(values,index+1)` guarantees progress simply because `index` rises."** You still need proper base cases, finite inputs, and care against index overflow or unreachable guards in complex cases.

**"Every `List.get(i)` is `O(1)`."** False. Cost depends on the concrete `List` implementation.

**"List recursion always takes `O(n)` time."** False if each step copies the remaining tail or runs `O(n)` work.

**"Fold never uses recursion."** False. Structural tree folds are frequently implemented recursively.

**"Using `foldEntry` avoids `StackOverflowError`."** False for the demo's recursive `foldEntry`.

**"Fold is always faster than loops."** False. Callbacks, boxing, allocations, and framework layers carry cost; measure first.

**"Loops always use less memory than recursion."** False across all inputs; iterative DFS on wide trees can buffer huge frontiers on the heap.

**"`reduce` short-circuits once the accumulator suffices."** False. Use `anyMatch`, `allMatch`, `findFirst`, or loops for early exits.

**"A stream with two `map`s finishes the first `map` completely before the second."** Not normally; stream pipelines fuse stages element by element when consumed.

**"Any type-checking combiner is safe for parallel `reduce`."** False. You also need associativity, identity, statelessness, and API contract compliance.

**"Associativity lets you reorder elements freely."** False. Associativity differs from commutativity.

**"`Math.addExact` is a total Monoid over all `long`s."** False. Overflow throws exceptions; state the domain bounds.

**"If the final sum fits in `long`, every parenthesization of `addExact` succeeds with mixed signs."** False; different intermediate sums can overflow midway.

**"`List.copyOf` makes every nested element immutable."** False. It only freezes the list container, not mutable element objects.

**"Putting an `ArrayDeque` in a loop auto-detects graph cycles."** False. Explicit `visited` sets or active tracking are required.

**"Graphs and trees can share naive recursion unchanged."** False when cycles or shared nodes with ambiguous counting semantics exist.

**"Loop pre-order automatically matches recursive pre-order."** False if children are pushed forward instead of reversed onto a LIFO stack.

**"Catching `StackOverflowError` and returning 0 is a valid fallback."** False; it masks incomplete computation and exhausted VM resources.

**"A concise pipeline needs no unit tests."** False. Base cases, overflow, aliasing, ordering, and combiners still require tests.

**"Agreeing on small inputs proves three variants behave identically on all inputs."** False. Check preconditions, boundary cases, and runtime stack/heap limits.

## 28. Solution-Selection Checklist

Before committing to an approach, answer:

- [ ] Is the input a **list**, **tree**, **graph**, or stream?
- [ ] Does the business domain bound depth and size?
- [ ] Are base cases explicit and paired with a strictly decreasing measure?
- [ ] Could execution need early exit?
- [ ] Does element processing order affect output?
- [ ] Does the combiner have a valid identity and associativity over the **actual data domain**?
- [ ] Must overflow or domain validation failures be represented explicitly?
- [ ] Could folding accidentally produce `Result<Result<T>>` or hide failures?
- [ ] Do any callbacks read clocks, databases, or mutate external state?
- [ ] Does any recursive step copy list tails or subtrees repeatedly?
- [ ] Can recursion exhaust the JVM call stack?
- [ ] If using a DFS loop, are children pushed in proper reverse order?
- [ ] On graphs, are `visited` and cycle policies defined?
- [ ] Are mutable builders sealed behind immutable snapshots on return?
- [ ] Should priority go to readability, peak performance, or reusing many aggregations?
- [ ] Do shared tests cross-check multiple implementations?
- [ ] Before parallelizing, are algebraic laws and data immutability verified?
- [ ] Did realistic benchmarks justify replacing a readable abstraction?

This checklist guides **design judgment**, not a contest to maximize `fold` usage.

## 29. Practice Exercises

### Exercise 1 — Base Cases and Progress

Write recursive summation for nonnegative `List<Long>`. Identify the base case, decreasing measure per call, and combination step. Explain why allocating `new ArrayList<>(subList(...))` at every level degrades performance.

### Exercise 2 — Tracing the Stack

For `[10,20,30]`, draw the `sumAt(values,index)` call sequence and return unwind order. Why must every frame wait for its child call in the non-tail version?

### Exercise 3 — Tail Recursion in Java

Rewrite summation with an accumulator so the recursive call sits last. Explain why Java 17 can still overflow the stack on huge lists, then convert it to a loop.

### Exercise 4 — Empty Data

Compare `sumRecursive`, `sumFold`, and `sumLoop` on empty lists. How do the base case, fold identity, and loop initialization correspond?

### Exercise 5 — Four Ways to Sum

Run `RecursionFoldLoopDemo` on `[1,2,3,4,5]`. Verify all four sum variants return `15`. Test `[Long.MAX_VALUE,1]` and inspect the exception.

### Exercise 6 — Left Fold vs. Right Fold

Compute:

```text
foldLeft(0, [2,3], subtract)
foldRight(0, [2,3], subtract)
```

Why do results differ? What does that imply for using subtraction in parallel `reduce`?

### Exercise 7 — Strict vs. Lazy Haskell Folds

Examine `foldl' (+) 0` and `foldr (||) False`. Why can `foldr (||) False (True : repeat False)` return `True` in a lazy language? Should Java's `Stream.reduce` be expected to behave identically?

### Exercise 8 — Early Exit

Implement `anyAbove` via a loop, recursion, and `Stream.anyMatch`. Test matching at the start, end, and not at all. Analyze stack depth of the recursive implementation.

### Exercise 9 — Tree Data Modeling

Construct a tree with two folders and three documents using the demo's records. Compute folder count, document count, and byte total. State each record's invariants.

### Exercise 10 — Tree Base Cases

Consider a 9-byte `Document` and an empty `Folder`. Predict `Summary` for each and explain why the empty folder still adds 1 folder.

### Exercise 11 — Tree Recursion

Write `summarizeRecursive` matching `Document` vs. `Folder`. Explain how child summaries accumulate.

### Exercise 12 — Structural Fold

Use `foldEntry` to count **total nodes** instead of bytes. What must the leaf and folder callbacks return? Does this eliminate stack depth risk?

### Exercise 13 — Tree Paths

Using the sample tree, emit pre-order paths recursively, then iteratively with `ArrayDeque`. Why must children be pushed in reverse order?

### Exercise 14 — Ordering Tests

Insert another child between `App.java` and `Config.java`. Verify both traversals still emit matching paths in input order. If children came from a `HashSet`, what ordering expectations remain valid?

### Exercise 15 — Very Deep Trees

Build a chain tree of 10,000 folders wrapping a document iteratively. Call only `summarizeLoop`. Explain why unit tests should not intentionally trigger `StackOverflowError` on CI.

### Exercise 16 — Graphs Sharing Nodes

Draw a graph where two folders both reference node `C`. Compare per-occurrence counting vs. unique-node counting. What keys must `visited` track?

### Exercise 17 — Cyclic Graphs

Traverse `A→B→C→A` without a visited set. What happens to recursion and loops? Design a cycle-safe DFS keyed by `NodeId`.

### Exercise 18 — Summary Monoid

Check:

```text
zero.plus(a) = a
a.plus(zero) = a
a.plus(b).plus(c) = a.plus(b.plus(c))
```

across non-overflowing nonnegative summaries. Why must laws specify the domain?

### Exercise 19 — Overflow and Grouping Order

Inspect `[Long.MAX_VALUE,1,-1]`. Compare two groupings of `Math.addExact`. Why can the final mathematical sum fit while one parenthesization throws?

### Exercise 20 — Using `BigInteger`

Replace `long` sums with `BigInteger` for huge inputs. Compare arithmetic correctness benefits, allocation overhead, and remaining invariants to test.

### Exercise 21 — Local Mutation

Review a method using a local `ArrayList` builder before returning `List.copyOf`. When is that observably pure, and when could a leaked builder break immutability contracts?

### Exercise 22 — Allocations in Fold

In `foldEntry`, each folder allocates a `List<R>` of child results. What is the cost on very wide trees? Write a direct implementation adding child `Summary` values directly in a loop and compare readability vs. expected overhead.

### Exercise 23 — Renaming Documents

Write a recursive method transforming all document names while preserving folder names, returning immutable records/`List.copyOf`. What purity conditions apply to the rename callback?

### Exercise 24 — `reduce` Does Not Short-Circuit

A developer writes `reduce(false,(acc,x)->acc||valid(x))` expecting `valid` not to run after an earlier item passes. Why is that unsafe to assume? Replace with `anyMatch` or a loop.

### Exercise 25 — Collecting Line Errors

A 100-line batch has invalid quantities on several lines. Design a loop accumulating `List<LineError>` and `List<PricedLine>` returning every error. Contrast with fail-fast `Result` and Applicative `Validation`.

### Exercise 26 — Controlling Side Effects

A recursive method invokes `repository.save` at each node. Analyze retry, partial failure, and idempotency risks. Propose emitting value commands from the core for an effectful shell to execute.

### Exercise 27 — Benchmarking Properly

Design a benchmark comparing `sumLoop`, `sumFold`, and `sumRecursive` as input scales up. What variables must be controlled for valid conclusions? Why is timing one three-element run useless?

### Exercise 28 — Semantics-Preserving Refactor

An existing codebase walks trees recursively, and you want a loop to avoid stack overflow. Write a regression checklist covering order, counts, totals, errors, empty nodes, and immutability.

### Exercise 29 — Matching Team Context

Team A uses Java Streams daily, Team B writes AST parsers, and Team C tunes huge batch jobs. Which style fits each team across tasks, and why should companies avoid blanket bans on recursion or loops?

### Exercise 30 — Comprehensive Case Study

A system inspects a 500,000-node directory tree of unknown depth to:

1. Count documents and folders.
2. Sum bytes with overflow checks.
3. Return `.java` file paths in pre-order.
4. Skip unreadable/unauthorized folders.
5. Report an error if metadata sources fail completely.

Propose a **pure core / imperative shell** architecture, data models, traversal strategy, skip/stop rules, error types, and test plan. Where might recursion still apply; where are explicit-stack loops mandatory; and could a structural fold reduce duplication without introducing stack-depth hazards?

### Self-Check Question

**Should every traversal be written with recursion or `Stream.reduce` to make a program "more functional"?**

**No.** Choose based on **data shape, combiner laws, depth, early-exit needs, error policy, and operational constraints**. Recursion expresses bounded-depth trees most cleanly. Fold expresses aggregations with clear identities and combiners. Loops make progress state explicit, prevent deep JVM stacks in Java, and retain observable purity whenever mutation stays encapsulated.

## 30. Summary

When deciding among **recursion, fold, and loops**, the decisive factor is not syntax—it is the **mental model of computation readers must understand**.

1. **Use recursion when the problem is naturally recursive.** Trees, ASTs, divide and conquer, and structural transformations map cleanly to base and recursive cases. Still, Java 17 **does not guarantee tail-call optimization**, so always bound depth.
2. **Use fold when aggregating under a well-behaved combiner.** Valid identities and associative laws make code testable and reusable. Separate list folds from tree structural folds, which may still recurse and allocate per-node lists.
3. **Use loops when control flow, resources, or early exits dominate.** Local mutable accumulators and builders do not automatically violate purity contracts. For deep trees, `Deque` moves stack management from the JVM stack to explicit heap frames.
4. **Always preserve semantics before refactoring.** Verify empty inputs, traversal order, overflow, shared nodes, cycles, data ownership, and error paths. `reduce` does not short-circuit; non-associative combiners cannot regroup arbitrarily; and graphs need explicit identity and cycle policies.
5. **Judge readability in real context.** Shortest is not clearest. An explicit loop beats tangled nested callbacks; a clean named structural fold beats ten duplicated tree walkers.

Functional thinking is about **bringing behavior, data, and side effects under clear, reason-preserving contracts**, not outlawing `for` and `while`. Once you can state **why an algorithm terminates, how much stack it uses, which data stays untouched, and which inputs determine its output**, you have solid grounds to pick the cleanest representation.
