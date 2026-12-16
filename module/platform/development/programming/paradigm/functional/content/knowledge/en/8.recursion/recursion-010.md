# Memoization to Reuse Results and Applicability Conditions

In a recursive algorithm, the exact same **subproblem** may be solved over and over again. If a subproblem's result is always the same for identical inputs, we can **store the computed result** and **reuse it** on subsequent calls. This technique is called **memoization**.

The classic example is the Fibonacci sequence:

\[
F(0)=0,\qquad F(1)=1,\qquad F(n)=F(n-1)+F(n-2),\quad n\ge2.
\]

Concise recursive definition:

~~~java
static long fibonacciSlow(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be nonnegative");
    }
    if (n < 2) {
        return n;
    }
    return Math.addExact(
        fibonacciSlow(n - 1),
        fibonacciSlow(n - 2)
    );
}
~~~

Computing `F(5)` requires `F(4)` and `F(3)`. Yet while computing `F(4)`, the algorithm already computed `F(3)` once. As `n` grows, the amount of duplicated computation grows rapidly. A cache with the **right scope**, **complete keys**, and **stable values** eliminates most of this redundant work.

**Critical warning:** a cache does not turn a buggy function into a correct one. Reusing results is safe only when **the same cache key genuinely represents the same problem with the same output under the contract**. For functions reading the clock, databases, access permissions, or mutable state, this rule does not hold automatically.

This lesson belongs to the **Recursion** chapter of the **FUNCTIONAL_PROGRAMMING** module. The module aims to build fluency in pure functions, immutable data, higher-order functions, composition, recursion, lazy evaluation, reasoning about side effects, Functors/Monads, and design trade-offs. Memoization ties directly into these ideas: **explicit inputs/outputs and absence of observable side effects** make caching safe, while the implementation can still use **encapsulated local mutation** to record results.

Examples use **Java 17** and the standard library. Standalone snippets illustrate individual techniques; a self-contained program in the lab section demonstrates execution and output verification.

## 1. Learning Objectives

After completing this lesson, you can:

- Explain memoization using the **subproblem → key → cached result** model.
- Distinguish **recursion**, **memoization**, **dynamic programming**, **bottom-up tabulation**, and **infrastructure caching**.
- Identify the two effectiveness conditions: **overlapping subproblems** and **reusable subproblem results**.
- Design cache keys containing every input affecting the output, with stable `equals` and `hashCode`.
- Explain why functions depending on clocks, I/O, or mutable state are not automatically safe to memoize.
- Implement uncached, top-down memoized, and bottom-up Fibonacci variants and compare their complexities.
- Choose among arrays, maps, record keys, and local caches according to the problem domain.
- Understand the difference between a **local internal buffer** and a **long-lived shared cache**.
- Protect outputs from mutation/aliasing and specify policies for nulls, errors, timeouts, and missing data.
- Analyze race conditions, duplicate computation, reentrancy, cycles, and call stack bounds.
- Design cache lifecycles: memory bounds, eviction, TTL, versioning, and invalidation.
- Solve a two-dimensional dynamic programming problem using memoization with thorough tests.
- Measure effectiveness via hit rate, speed, allocations, and memory cost rather than guessing.
- Know **when not to memoize**, even when recursive code looks clean.

**Target outcome:** implement a Fibonacci function with a per-call cache and an obstacle-grid path counter; explain why keys capture the true state, numeric bounds, and recursive termination.

## 2. What Is Memoization?

Consider a pure computation:

\[
f: X\rightarrow Y.
\]

A cache can be viewed as a partial mapping:

\[
C:X\rightharpoonup Y.
\]

The partial arrow indicates that **not every input is necessarily present in the cache yet**.

When `f(x)` is requested:

1. Construct key `k` representing input `x` accurately.
2. **Consult cache**: if a valid entry exists for `k`, return it.
3. If absent, **compute `f(x)`** per definition.
4. Store the result in the cache, then return it to the caller.

~~~text
                request f(x)
                      |
                      v
               build cache key k
                      |
                      v
                is k cached?
                 /       \
               yes        no
               |            |
               v            v
          return C[k]    compute f(x)
                            |
                            v
                        store C[k]
                            |
                            v
                      return result
~~~

**The cache is an implementation detail.** It should not alter the observable semantics of `f` for callers when the contract specifies a pure function.

### Key Terms

| Term | Meaning |
| --- | --- |
| **Cache hit** | Key already has a usable cached result |
| **Cache miss** | Key has no usable cached result yet |
| **Cache key** | Complete identifier of a subproblem |
| **Cache entry** | Key/value pair plus optional metadata |
| **Memoized function** | Function reusing computed results for equivalent inputs |
| **Invalidation** | Marking an entry no longer valid for reuse |
| **Eviction** | Removing entries to bound resources, not necessarily because data is stale |

In recursive algorithms, **where the cache lives** matters: all recursive child calls must **share the same cache table for the top-level computation**. Creating `new HashMap<>()` at every recursion level prevents equal-state calls from seeing each other's results.

## 3. Seeing Duplicate Work in the Call Tree

Computing `F(5)` with naive recursion:

~~~text
F(5)
├── F(4)
│   ├── F(3)
│   │   ├── F(2)
│   │   │   ├── F(1)
│   │   │   └── F(0)
│   │   └── F(1)
│   └── F(2)
│       ├── F(1)
│       └── F(0)
└── F(3)
    ├── F(2)
    │   ├── F(1)
    │   └── F(0)
    └── F(1)
~~~

In this tree, `F(3)` runs twice, `F(2)` runs three times, and `F(1)` runs five times. Yet the set of **distinct subproblems** contains only six values:

\[
\{F(0),F(1),F(2),F(3),F(4),F(5)\}.
\]

This is a clear example of **overlapping subproblems**.

### Essence of the Benefit

Once a state has been computed:

~~~text
cache[3] = 2
~~~

later calls to `F(3)` skip computing `F(2)` and `F(1)`. Caching turns a **branch-repeating call tree** into a process evaluating **each distinct state at most once**, assuming entries are managed cleanly within a sequential call.

**Not every recursive function exhibits such overlap.** Normal linked-list traversal visits each tail once; adding a cache map adds overhead without skipping any work.

## 4. Two Core Conditions: Repeated States and Stable Values

Memoization is effective and safe when we have:

**Benefit condition — overlapping subproblems.** Multiple computation paths reach the **same state**, giving caching a chance to avoid substantial redundant work.

**Correctness condition — referential transparency over the domain.** Given the **same complete key** and fixed dependencies, results must stay **equivalent** across calls.

~~~text
                    Do identical states repeat?
                           /        \
                         no          yes
                          |           |
                    Little benefit    v
                                 Are results stable?
                                    /        \
                                   no         yes
                                   |           |
                             Do not cache      v
                               blindly    Evaluate costs
                                          and resources
~~~

Beyond those two conditions, still weigh:

- Original computation cost vs. cache lookup and maintenance overhead.
- Distinct state space size and memory limits.
- Whether returned values hold mutable references or closable resources.
- Error, invalidation, and concurrency policies for long-lived caches.
- Whether a simpler loop or closed-form formula exists.

**State overlap brings performance value; value stability permits safe reuse.** Neither replaces resource analysis.

## 5. Unmemoized Fibonacci: One Recursive Spec, Many Operations

~~~java
static long fibNaive(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n < 0");
    }
    if (n < 2) {
        return n;
    }
    return Math.addExact(
        fibNaive(n - 1),
        fibNaive(n - 2)
    );
}
~~~

This translates the Fibonacci recurrence directly. It excels at **mathematical clarity**, yet evaluating `fibNaive(35)` triggers huge numbers of duplicate calls.

Letting `T(n)` be step count, roughly:

\[
T(n)=T(n-1)+T(n-2)+O(1).
\]

Call counts grow exponentially:

\[
T(n)=\Theta(\varphi^n), \quad
\varphi=\frac{1+\sqrt5}{2}.
\]

Call stack depth is roughly `O(n)` along the longest path.

### `long` Numeric Bounds

With convention `F(0)=0,F(1)=1`:

- `F(92)` fits in signed `long`.
- `F(93)` exceeds `Long.MAX_VALUE`.

Never treat `Math.addExact` as "extending" numeric bounds; it simply **detects overflow**. The memoized variant below restricts `n∈[0,92]` to give an explicit contract. Larger `n` requires `BigInteger` or other representations, still requiring stack depth analysis.

## 6. Top-Down Memoization with a Local Array

For Fibonacci, the state is a single integer in a small, contiguous, bounded range. A `long[]` outperforms allocating map entries per key:

~~~java
import java.util.Arrays;

static long fibMemo(int n) {
    if (n < 0 || n > 92) {
        throw new IllegalArgumentException(
            "supported n: 0..92"
        );
    }

    long[] memo = new long[n + 1];
    Arrays.fill(memo, -1L);
    return fibMemoRec(n, memo);
}

private static long fibMemoRec(int n, long[] memo) {
    if (memo[n] != -1L) {
        return memo[n];
    }

    long result;
    if (n < 2) {
        result = n;
    } else {
        result = Math.addExact(
            fibMemoRec(n - 1, memo),
            fibMemoRec(n - 2, memo)
        );
    }

    memo[n] = result;
    return result;
}
~~~

Points to observe:

- `memo` is allocated **once** in the outer wrapper.
- Every child call during the computation receives **that same array**.
- `-1L` serves as an **uncomputed** sentinel that never collides with valid nonnegative Fibonacci results.
- Each state `n` is evaluated at most once during this sequential call and stored.
- `fibMemo` neither accepts nor exposes the array reference; callers observe only a `long`.

### Local Mutation Can Remain Observably Pure

`memo[n] = result` mutates an array, yet the array is **encapsulated inside the call**, never shared externally, and affects no other behavior. Thus `fibMemo(n)` can still behave as a **pure function** mapping inputs to outputs within its supported domain.

Conversely, if the cache is a static map modified elsewhere or if the helper logs inside calls, observable purity, ownership, and concurrency must be re-evaluated.

## 7. Map-Backed Memoization for Sparse Key Domains

When states are coordinates, strings, or composite keys, `HashMap` is often far more flexible than arrays:

~~~java
import java.util.HashMap;
import java.util.Map;

static long fibWithMap(int n) {
    if (n < 0 || n > 92) {
        throw new IllegalArgumentException("n out of range");
    }
    return fibWithMapRec(n, new HashMap<>());
}

private static long fibWithMapRec(
    int n,
    Map<Integer, Long> memo
) {
    Long cached = memo.get(n);
    if (cached != null) {
        return cached;
    }

    long result = n < 2
        ? n
        : Math.addExact(
            fibWithMapRec(n - 1, memo),
            fibWithMapRec(n - 2, memo)
        );

    memo.put(n, result);
    return result;
}
~~~

This relies on `null` as a miss signal because `memo` only stores non-null `Long` values. If **`null` is a valid result**, `memo.get(key)==null` **cannot** distinguish misses from cached nulls; use `containsKey` or a typed result wrapper instead.

### Maps Are Not Required Just to Be "Functional"

For Fibonacci `n≤92`, an array with dense integer indices avoids boxing `Integer`/`Long` overhead. For sparse states or multi-field record keys, maps are far cleaner.

**Choose the cache representation by state-domain shape**, not generic abstraction aesthetics.

## 8. Complexity: From Call Tree to State Count

For `fibMemo(n)`:

- There are `n+1` possible states: `0,1,...,n`.
- Once computed, each state is cached and never expanded recursively a second time during the run.
- Each state spends `O(1)` addition/lookup work using `long`.

Hence:

\[
T(n)=O(n),\qquad M(n)=O(n).
\]

`M(n)` covers the `O(n)` memo array plus recursive call stack up to `O(n)` depth. With `n` capped at 92, those costs are tiny in practice; algorithmically, cost still scales linearly with `n`.

| Fibonacci Variant | Time in `n` | Auxiliary Memory | Notes |
| --- | --- | --- | --- |
| Naive recursion | `Θ(φⁿ)` | `O(n)` stack | Recomputes states |
| Recursion + memo | `O(n)` | `O(n)` cache + stack | Eliminates duplicate expansions |
| Bottom-up table | `O(n)` | `O(n)` table | Zero recursive stack |
| Two-variable loop | `O(n)` | `O(1)` | Best when only `F(n)` is needed |

These bounds assume constant-time `long` arithmetic and abstract away allocation details; for arbitrary-precision `BigInteger`, addition cost depends on digit length.

## 9. Bottom-Up Dynamic Programming: Same Recurrence, Different Evaluation Order

Top-down memoization **evaluates only states demanded by calls**. Bottom-up dynamic programming chooses an **explicit ordering computing dependencies first**:

~~~java
static long fibBottomUp(int n) {
    if (n < 0 || n > 92) {
        throw new IllegalArgumentException("n out of range");
    }
    if (n < 2) {
        return n;
    }

    long[] dp = new long[n + 1];
    dp[0] = 0L;
    dp[1] = 1L;

    for (int i = 2; i <= n; i++) {
        dp[i] = Math.addExact(dp[i - 1], dp[i - 2]);
    }

    return dp[n];
}
~~~

A constant-space version keeping only two prior states:

~~~java
static long fibConstantSpace(int n) {
    if (n < 0 || n > 92) {
        throw new IllegalArgumentException("n out of range");
    }
    if (n < 2) {
        return n;
    }

    long previous = 0L;
    long current = 1L;
    for (int i = 2; i <= n; i++) {
        long next = Math.addExact(previous, current);
        previous = current;
        current = next;
    }
    return current;
}
~~~

### Relationship

**Memoization** is the technique of remembering computed results; **top-down dynamic programming** typically pairs recursion with memoization; **bottom-up dynamic programming** populates tables in dependency order without recursive calls.

Not every problem translates smoothly to bottom-up. When the state space is sparse, many branches go unvisited, or dependency ordering is intricate, top-down is often more natural.

### Do Not Confuse Terminology with Mathematical Laws

People casually call any lookup table "memoization." Architecturally, it helps to state clearly whether you are **caching inside recursive queries or filling a table in topological order**, since stack depth, evaluated state counts, and memory reclamation differ.

## 10. When Does Memoization Truly Reduce Work?

Compare three cases:

| Algorithm | Overlapping Subproblems? | Typical Effect of Memoization |
| --- | --- | --- |
| Naive Fibonacci | Yes, heavy `F(k)` overlap | Drops exponential calls to linear states |
| Single-pass `Cons(head,tail)` traversal | Normally none | Zero or minimal hits; adds lookup/insert overhead |
| DAG traversal with shared branches | Child nodes reached via multiple parents | Reuses computation on shared nodes if semantics allow |

Example: length of a linked list:

~~~java
static long length(IntList xs) {
    if (xs instanceof IntList.Empty) {
        return 0L;
    }
    IntList.Cons node = (IntList.Cons) xs;
    return Math.addExact(1L, length(node.tail()));
}
~~~

Here `IntList` is the `Empty | Cons(head,tail)` type from the Recursion chapter. On a finite acyclic list, each `tail` is visited once during a `length` call. Caching each tail skips zero work **within that traversal**.

### Factorial Has No Overlapping Branches

~~~java
static long factorial(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n < 0");
    }
    if (n == 0) {
        return 1L;
    }
    return Math.multiplyExact(n, factorial(n - 1));
}
~~~

In a single `factorial(n)` call, each `factorial(k)` appears once along `n → n-1 → ... → 0`. A local memo table saves zero calls. If **multiple external requests** repeatedly ask for `factorial(k)` and the calculation is costly enough, a shared cache might pay off, requiring analysis of **request traffic and lifetime** rather than recursion structure.

**Rule:** draw the call graph or count state duplicates before caching. "Uses recursion" does not imply "needs memoization."

## 11. Purity and Output Stability

Safe memoization generally requires:

\[
x_1=x_2\Longrightarrow f(x_1)=f(x_2)
\]

throughout the lifetime a cache entry is considered valid and under **all fixed dependencies**.

Contrast:

~~~java
static long square(int x) {
    return Math.multiplyExact((long) x, x);
}
~~~

with:

~~~java
static long secondsUntilDeadline(
    java.time.Instant deadline
) {
    return java.time.Duration.between(
        java.time.Instant.now(), deadline
    ).getSeconds();
}
~~~

`square(7)` always equals `49` for the same input. `secondsUntilDeadline(deadline)` **changes over time** even when `deadline` stays fixed. Caching by `deadline` without tracking time or expiry returns stale seconds.

### Common Hidden Dependencies

- `System.currentTimeMillis()`, `Instant.now()`, or other clocks.
- `Random` or newly generated UUIDs.
- Prices, tax rates, or policies fetched from a mutable singleton.
- Database or HTTP-loaded data.
- Default process locale or time zone.
- User, tenant, permission, or feature-flag state.
- Mutable files or environment variables.

Ask: **do the explicit inputs alone uniquely determine the output?**

### Side Effects Are Part of Behavior

~~~java
static int calculateAndAudit(int x) {
    auditRepository.append("CALCULATED", x);
    return x * x;
}
~~~

`auditRepository` is an illustrative dependency. Memoizing the return value skips calling the function on the second invocation, so the audit entry **is never written a second time**. Even though the returned number matches, **observable behavior is not equivalent**.

Never treat this as safe whole-call memoization. Instead separate:

~~~text
Audit in imperative shell (precise invocation contract)
            |
            v
Pure calculation eligible for memoization
            |
            v
Result consumed by the shell
~~~

**Result memoization does not replay skipped side effects.**

## 12. Keys Must Fully Represent Input State

Suppose pricing computes:

\[
price(sku,quantity,policyVersion).
\]

If cached only by `sku`:

~~~java
Map<String, Long> wrongCache = new HashMap<>();

long amount = wrongCache.computeIfAbsent(
    sku,
    ignored -> calculate(sku, quantity, policy)
);
~~~

two orders with the same SKU but different quantities receive identical amounts. Changes to `policy` or `policyVersion` also leave stale entries behind.

A structured key:

~~~java
record PriceKey(
    String sku,
    int quantity,
    long unitPriceCents,
    int policyVersion
) {
    public PriceKey {
        java.util.Objects.requireNonNull(sku, "sku");
    }
}
~~~

Key contract:

- Include **every variable capable of altering output**.
- Use accurate value semantics (especially for money, units, locales, and versions).
- Maintain **stable `equals`/`hashCode`** over the entry's lifetime.
- Never collapse distinct inputs onto one key merely to save memory.

### Equal Numeric Totals Do Not Imply Identical States

If two requests happen to share the same final total under different discount rules, caching a full `PriceBreakdown` solely by final amount is **wrong**: breakdown lines, explanations, or currency metadata may differ.

**The key must determine the entire observable output**, not merely one prominent field.

## 13. Named Immutable Keys: Using `record` in Java 17

A grid path problem has `(row,column)` coordinates. In Java:

~~~java
record Cell(int row, int column) {
    public Cell {
        if (row < 0 || column < 0) {
            throw new IllegalArgumentException(
                "negative coordinate"
            );
        }
    }
}

Map<Cell, Long> memo = new HashMap<>();
memo.put(new Cell(2, 3), 15L);

System.out.println(memo.get(new Cell(2, 3))); // 15
~~~

`record` generates `equals`/`hashCode` from its components; two `Cell(2,3)` instances match by **value** and hit the same entry.

### When States Have More Parameters

Consider counting paths with a remaining energy budget:

~~~java
record PathState(int row, int column, int remainingEnergy) {}
~~~

Memoizing solely by `Cell` fails when two paths reaching the same coordinate carry different `remainingEnergy` values and therefore yield different remaining path counts. State keys must include `remainingEnergy`.

### Key Normalization Depends on Domain Semantics

Two strings `" SKU-A "` and `"SKU-A"` should only collapse onto one key if domain rules confirm they denote the **exact same SKU**. Arbitrary `.trim()`, uppercasing, or accent-stripping inside a generic cache utility can accidentally merge distinct identifiers.

**Right keys follow domain modeling, not hash-type mechanics.**

## 14. Mutable Keys: Hash Maps Can "Lose" Entries

A critical mistake is using keys with mutable fields participating in `equals`/`hashCode`:

~~~java
final class MutableKey {
    int row;
    int column;

    MutableKey(int row, int column) {
        this.row = row;
        this.column = column;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof MutableKey key
            && row == key.row
            && column == key.column;
    }

    @Override
    public int hashCode() {
        return java.util.Objects.hash(row, column);
    }
}

MutableKey key = new MutableKey(1, 2);
Map<MutableKey, Long> cache = new HashMap<>();
cache.put(key, 12L);
key.column = 99; // Breaks key immutability while inside the map.
~~~

After mutation, lookups fail or map behavior violates bucket invariants. **Never modify fields used in hashing/equality while the key resides in a cache.**

### A Record Wrapping an Array Is Not Enough

~~~java
record ArrayKey(int[] coordinates) {}
~~~

The `coordinates` component remains a mutable array. Records do not deep-copy arrays automatically, and array equality checks **reference identity**, not element contents. For coordinates, use `Cell(int row,int column)` or an immutable type with content-based equality.

## 15. Cached Values Also Require Stability Contracts

Not just keys: **cached values** must be safe to reuse.

Returning a mutable list directly allows callers to corrupt it:

~~~java
Map<Integer, List<String>> memo = new HashMap<>();

List<String> first = memo.computeIfAbsent(
    5, key -> new ArrayList<>(List.of("A", "B"))
);
first.add("C"); // Caller mutates the cached value.
~~~

Subsequent lookups receive the mutated list rather than the originally computed result.

### Publish Immutable Snapshots

~~~java
Map<Integer, List<String>> memo = new HashMap<>();

List<String> first = memo.computeIfAbsent(
    5,
    key -> List.copyOf(List.of("A", "B"))
);
~~~

`List.copyOf` protects the **list structure**; if elements themselves are mutable objects, deeper protection is required. With immutable `String` elements, this is safe.

### The Unmodifiable View Trap

~~~java
List<String> working = new ArrayList<>(List.of("A"));
List<String> view = java.util.Collections.unmodifiableList(working);
working.add("B");
~~~

`view` reflects mutations made through `working`. To cache a **snapshot**, never confuse a read-only view blocking mutation **through itself** with data immutable **across all aliases**.

## 16. Cache Scope: Single Invocation vs. Multi-Invocation

Three main scopes:

| Scope | Example | Strengths | Risks / Limits |
| --- | --- | --- | --- |
| **Per-call** | `new long[n+1]` in `fibMemo` | Unshared, auto-reclaimed, no cross-request staleness | No reuse across calls |
| **Per-instance / session** | Solver instance's private map | Shared across multiple calls on same solver | Requires explicit lifetime and thread confinement |
| **Process-wide shared** | Singleton cache or `ConcurrentHashMap` | Cross-request hits | Memory growth, staleness, tenant isolation, concurrency, eviction |

**Good default for pure dynamic programming:** start with a **per-invocation local cache**. It keeps correctness clear, avoids external state coupling, and makes unit testing easy.

When multiple requests share identical immutable state and computation is expensive, a shared cache can make sense. You then introduce a **stateful component with a lifecycle**, requiring a complete cache contract.

### Recreating the Cache at Every Level Is an Implementation Bug

~~~java
static long wrongFib(int n) {
    Map<Integer, Long> newMemo = new HashMap<>();
    // Passing a brand-new map on every recursive step prevents reuse.
    return fibWithMapRec(n, newMemo);
}
~~~

The snippet above is **not wrong if the wrapper is entered once and the helper reuses that map**. The bug happens when the **recursive helper** allocates a fresh map on every call. Distinguish cache creation in the entry wrapper from helper recursion.

## 17. Cache Misses, `null` Values, and Missing Results

With Java's `Map.get(key)`, returning `null` is ambiguous:

1. No entry exists.
2. An entry exists with a stored value of `null` (when the map permits null values).

If `null` is a valid computed value:

~~~java
if (cache.containsKey(key)) {
    return cache.get(key);
}
Value result = calculate(key);
cache.put(key, result);
return result;
~~~

distinguishes both cases cleanly in **single-threaded** code (`Value` and `calculate` are illustrative). In shared concurrent caches, this **check-then-act** sequence is non-atomic and needs proper concurrency handling.

### Use Explicit Semantic Result Types

When lookups can legitimately find nothing:

~~~java
Map<String, Optional<UserView>> cache;
~~~

`Optional.empty()` can represent **user absent** under a contracted data snapshot. Distinguish carefully among:

- **Not found:** domain absence.
- **Timeout:** upstream failed to reply in time.
- **Unauthorized:** caller lacks permission.
- **Invalid input:** malformed query.

Never collapse infrastructure or authorization failures into `Optional.empty()` just for cache convenience; doing so hides failures and breaks retry behavior.

## 18. Caching Errors, Exceptions, and Transient Failures

A cache can choose **not** to store exceptions, or to store typed error outcomes. The two strategies alter retry counts:

~~~text
Attempt 1: key K → TIMEOUT error
Attempt 2: key K → ?
  - If errors are uncached: retries upstream.
  - If errors are cached: returns the old TIMEOUT.
~~~

For a pure parser `parseInt("abc")`, syntax errors are **deterministic**; caching failures can make sense if parsing is costly and repeated heavily. By contrast, DB timeouts are **transient**: caching them blocks recovery.

### Do Not Cache Exceptions Like Successes

`HashMap.computeIfAbsent` inserts no mapping if the mapping function throws. `ConcurrentHashMap.computeIfAbsent` likewise installs nothing on unchecked exceptions. To **negatively cache** absence or failure, store an explicit **typed outcome** (typically with its own TTL).

Example:

~~~java
sealed interface LookupResult
    permits LookupResult.Found,
            LookupResult.NotFound {

    record Found(String displayName) implements LookupResult {}
    record NotFound() implements LookupResult {}
}
~~~

Represent network failures via a distinct error path or retry policy rather than disguising them as `NotFound`.

### Failure Outcomes Can Depend on Time

Never assume "this function threw on input `K` right now, so it will keep throwing after the database recovers." **Cache validity lifetime** must follow dependency semantics, not input equality alone.

## 19. Concurrent Caching: Correctness vs. Duplicate Work

Suppose two threads request the same uncached key concurrently:

~~~text
Thread A: cache miss K
Thread B: cache miss K
Thread A: calculate(K)
Thread B: calculate(K)
Thread A: put(K)
Thread B: put(K)
~~~

For pure deterministic functions, final results match, yet work is **duplicated**. With an unsynchronized `HashMap`, **data races, structural corruption, and torn reads** occur; never use it as a shared concurrent cache.

One JDK option:

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

final class SquareCache {
    private final ConcurrentMap<Integer, Long> cache =
        new ConcurrentHashMap<>();

    long square(int x) {
        return cache.computeIfAbsent(
            x,
            k -> Math.multiplyExact((long) k, k)
        );
    }
}
~~~

`ConcurrentHashMap.computeIfAbsent` executes atomically per key according to its contract; the mapping callback runs on absence and should stay **short, free of risky side effects, and must never recursively modify the same map**.

### What Concurrency Primitives Do Not Solve Automatically

- Entries may be cleared, removed, or evicted and later recomputed.
- Maps do not bound size or enforce TTL by themselves.
- Cached values go stale when external state changes.
- Expensive CPU/I/O mapping callbacks can cause lock/bin contention for unrelated keys.
- `computeIfAbsent` does not guarantee computation occurs **once across the system's lifetime**.
- Different cache libraries offer **different duplicate-load guarantees**.

**Never hide payments, emails, or mandatory audit writes inside a cache loader** expecting the cache to enforce exactly-once semantics.

## 20. Reentrancy: Mapping Callbacks Must Not Mutate the Same Map Recursively

A misleading Fibonacci implementation:

~~~java
// Do not use as a general recursive implementation.
static long fibBadComputeIfAbsent(
    int n,
    Map<Integer, Long> memo
) {
    return memo.computeIfAbsent(
        n,
        k -> k < 2
            ? (long) k
            : Math.addExact(
                fibBadComputeIfAbsent(k - 1, memo),
                fibBadComputeIfAbsent(k - 2, memo)
            )
    );
}
~~~

The flaw is not the math: **an outer `computeIfAbsent` callback inserts into the same map while still unfinished**. In `HashMap`, structural modification inside the callback can throw `ConcurrentModificationException`; in `ConcurrentHashMap`, recursive updates can be rejected with `IllegalStateException` or trigger blocking hazards across complex dependencies.

### Safe and Clear Approach for Local Memoization

~~~java
static long fibMemoMapRec(
    int n,
    Map<Integer, Long> memo
) {
    Long found = memo.get(n);
    if (found != null) {
        return found;
    }

    long value = n < 2
        ? n
        : Math.addExact(
            fibMemoMapRec(n - 1, memo),
            fibMemoMapRec(n - 2, memo)
        );

    memo.put(n, value);
    return value;
}
~~~

Child calls resolve **before calling `put` for the current state**. For finite, acyclic, local memoization, this pattern is clean and reliable.

**Never take this local `HashMap` pattern directly into multi-threaded code.** Shared caches require explicit synchronization, duplicate-work design, and cycle handling.

## 21. Memoization Does Not Automatically Handle Cycles

Memoization tracks **finished states with results**, not necessarily **in-progress states**.

Suppose:

~~~text
solve(A) requires solve(B)
solve(B) requires solve(C)
solve(C) requires solve(A)
~~~

When `solve(A)` starts, `A` has no cached value yet. Recursing through `B` and `C` back to `A`, `A` still **has no finished result**. Checking only "is there a cached value?" loops infinitely until stack overflow.

### Distinguish Three States

~~~text
UNVISITED → COMPUTING → COMPLETED(value)
                   │
                   └─ re-entering COMPUTING → CYCLE
~~~

For problems requiring **acyclic** dependencies, re-entering a `COMPUTING` state indicates an error or triggers cycle policy. Pair `Set<Key> active` with `Map<Key,Value> completed`:

~~~java
static long solve(
    Key key,
    Map<Key, Long> completed,
    Set<Key> active
) {
    Long cached = completed.get(key);
    if (cached != null) {
        return cached;
    }
    if (!active.add(key)) {
        throw new IllegalStateException("dependency cycle");
    }

    try {
        long result = computeUsingDependencies(
            key, completed, active
        );
        completed.put(key, result);
        return result;
    } finally {
        active.remove(key);
    }
}
~~~

`Key`, `computeUsingDependencies`, and imports represent a conceptual DAG solver rather than a standalone file. `finally` ensures `active` cleanup even when exceptions are thrown.

**There is no single cycle policy for every problem.** Some graph algorithms need strongly connected components, fixed-point iteration, or identity-based visited policies. Detecting cycles alone is insufficient if cycles are legal and converge to fixed points.

## 22. Call Stack Limits Still Apply

Memoization cuts redundant evaluations, **without shortening the longest dependency chain**.

For example:

~~~text
f(100000) → f(99999) → ... → f(1) → f(0)
~~~

Even if every `f(k)` computes once, depth reaches `100001`. Java 17 does not guarantee tail-call optimization; direct recursion throws `StackOverflowError` before reaching `f(0)`.

### Mitigation Strategies

1. **Bottom-up DP** evaluating in topological order to eliminate recursion stack.
2. **Accumulator loops** when only recent states matter.
3. **Explicit stacks** and state machines for deep trees or graphs.
4. **Input depth bounds** at system boundaries when domain rules permit.
5. **Trampolines** or deferred evaluation when added complexity pays off.

A larger `HashMap` never fixes stack overflow; raising `-Xss` merely shifts thread resource limits without replacing depth analysis.

## 23. Branch-Sharing Trees and DAGs: Cache per Node vs. per Occurrence?

Consider an immutable structure sharing a subtree:

~~~text
             Root(1)
             /    \
          Shared(10)
           /    \
          ∅      ∅
~~~

Both root edges reference **the exact same `Shared` object**. Summing **per occurrence** via:

\[
sum(Node(v,l,r))=v+sum(l)+sum(r)
\]

returns `1 + 10 + 10 = 21`.

Memoizing by **node identity** computes `sum(Shared)` once and adds **value 10 twice**, still yielding `21`. By contrast, skipping subsequent occurrences via a `visited` set yields `11`: a **different semantic definition**.

### Two Different Goals

| Goal | Shared Branch Handling |
| --- | --- |
| Sum across expanded tree occurrences | Memoize subtree result, add result on every edge |
| Count distinct object nodes | Track `visited` set by identity or ID |
| Aggregate by domain identifier | Key by domain value/ID, not arbitrary object identity |

On deep DAGs sharing expensive subtrees across many edges, memoization delivers huge wins. Still, **identity-based vs. content-equality keys** must match domain semantics: equal contents might not mean the same domain entity, and object identity can mislead if structures are mutated.

### Complexity by Distinct States

On finite acyclic DAGs evaluating each node once, cost scales roughly as `O(V+E)` plus per-node/edge processing. Traversing "by occurrence" without memoization on multi-layer shared DAGs can explode exponentially.

## 24. Memory Limits and Eviction: Remembering Everything Can Slow Systems Down

An unbounded cache:

~~~java
private static final Map<Key, Value> cache =
    new ConcurrentHashMap<>();
~~~

is only a sketch; if requests continuously introduce distinct keys, the map **grows indefinitely**, retaining keys/values and straining GC until memory runs out despite fast lookups.

### Common Policies

| Policy | Meaning | Trade-off |
| --- | --- | --- |
| No cache | Compute every time | Zero retained memory |
| Per-call local cache | Reclaimed when call finishes | Zero cross-request hits |
| Size-bounded / approximate LRU | Evicts entries past capacity | May evict hot items under thrashing |
| TTL | Expires entries after duration | Stale within TTL or misses right after expiry |
| Weight-based eviction | Bounds estimated byte footprint | Requires accurate weights |
| Weak/soft references | GC may reclaim under pressure | Unpredictable hit rates; not a correctness policy |

Production caches often combine **weight/size bounds and TTL**. Do not hand-roll a production LRU from a 10-line toy snippet while ignoring concurrency, eviction listeners, shutdown, and metrics.

### Payoff Depends on Hit Rate

If incoming keys rarely repeat, a cache suffers **near-100% misses**, burning memory while saving zero CPU. For trivial computations like `x*x`, lookup overhead makes caching slower than recomputation.

**Cache footprint is an active design trade-off**, not free acceleration.

## 25. TTL, Versioning, and Cache Invalidation

For pure functions on immutable values, entries need no time expiry. For external world state:

~~~java
static PriceView loadPrice(String sku) {
    return repository.getCurrentPrice(sku);
}
~~~

`repository` is an illustrative dependency. The same `sku` at different times yields different prices. Caching requires defining **when an entry remains valid**.

Three common patterns:

1. **Versioned / snapshot keys:** `PriceKey(sku,catalogVersion)`. Data within a version must stay immutable.
2. **Event-driven invalidation:** evict or update affected entries when prices change.
3. **Bounded-staleness TTL:** tolerate brief staleness matching product requirements.

### TTL Does Not Prove Freshness

Prices can change **immediately after caching**. If contracts demand strict read-your-writes freshness, a 30-second TTL fails. Conversely, for slowly changing public catalogs, short staleness is often acceptable.

### Invalidation Is an Architectural Concern

Update events arrive late, duplicate, or drop; multiple app instances run isolated caches. When cross-instance consistency is required, versioned reads, transactions, or coordination protocols are needed—not just calling `map.remove(key)` in one process.

## 26. Never Mix Tenants, Users, or Permissions in a Shared Cache

Suppose two callers share `documentId` yet hold different access rights:

~~~java
Map<String, DocumentView> sharedByDocumentId;
~~~

If loaders depend on **user, tenant, organization, authorization scope, or field-level redaction**, keying solely on `documentId` leaks **unauthorized data across users**.

Keys may need:

~~~java
record DocumentViewKey(
    String tenantId,
    String documentId,
    String authorizationScopeVersion
) {}
~~~

Yet adding scope to cache keys **does not replace authorization checks**. Authentication and authorization must run at proper boundaries; a cache must never grant access simply because an entry exists.

### Two Safer System Patterns

- Cache **unprivileged raw data** inside trusted server internals, then **authorize and filter** per request.
- Cache **pre-authorized views** keyed by tenant, principal/scope, and version with strict invalidation policies.

Never pick between them from Java syntax alone. Consider threat models, revocation latency, and access patterns.

**This is another major reason not to blindly memoize calls hitting external stateful services.**

## 27. Negative Caching: "Not Found" Expires Too

Lookup APIs often receive repeated queries for missing keys. Hitting the origin database every time wastes capacity.

**Negative caching** stores absence:

~~~text
lookup("X") → NotFound
cache["X"] = NotFound (for 5 seconds)
~~~

Once a record is created, the negative entry must expire or invalidate. Clarify:

- Should `NotFound` TTL be **shorter** than `Found` TTL?
- Is `NotFound` kept strictly separate from `Forbidden`, `Timeout`, and `InvalidInput`?
- Who is authorized to see cached absence?
- Can creation events invalidate negative entries promptly?
- Can concurrent misses race with record creation?

**Absence is rarely immutable over time.** Caching `Optional.empty()` forever blinds systems to newly added items.

## 28. Futures and Promises: Deduplicating In-Flight Async Loads

When concurrent requests trigger the same slow async load, caching **only completed values** fails to stop duplicate launches:

~~~text
Request A miss → start load(K)
Request B miss → start load(K)
Request C miss → start load(K)
~~~

*Single-flight* or *in-flight deduplication* shares **one active future**:

~~~text
cache[K] = running Future
Requests A, B, C await that same Future
~~~

### Structural Sketch

~~~java
ConcurrentMap<String, CompletableFuture<PriceView>> inFlight =
    new ConcurrentHashMap<>();

CompletableFuture<PriceView> future = inFlight.computeIfAbsent(
    key,
    ignored -> startAsyncLoad(key)
);
~~~

`PriceView`, `startAsyncLoad`, and `key` are illustrative. This is not a complete design—address:

- `startAsyncLoad` must avoid deadlocks and never update the same cache recursively.
- Should failed/cancelled futures be removed so retries succeed?
- If one caller cancels the shared future, do other waiters fail too?
- How do per-caller timeouts differ from the underlying loader's timeout?
- Can slow stale loads overwrite fresh invalidated versions?
- Enforce concurrency limits, queues, and I/O resource caps.

### Value Caching vs. Work Deduplication

Pure-function memoization caches computed **outputs**. In-flight deduplication coordinates **active async work**, carrying distinct cancellation and retry semantics—never equate it casually with local Fibonacci memoization.

## 29. Measuring Effectiveness: State Count, Hit Rate, and Resources

Useful metrics for recursive solvers:

- **Helper invocations** vs. **newly computed distinct states**.
- **Cache hits / misses** within a run.
- Execution latency (after warm-up on identical inputs).
- Allocation rate, retained heap, GC pauses.
- Peak call stack depth.
- Map lookup/hashing overhead and eviction/TTL cost on shared caches.

### Hit Rate Formula

\[
\text{hit rate}=
\frac{\text{cache hits}}{\text{cache hits}+\text{cache misses}}.
\]

A high hit rate **does not guarantee high performance** if hits copy giant values, hit lock contention, or trigger heavy GC.

### Rough Expected-Cost Model

If computing takes `T_c`, a hit takes `T_h`, and hit probability is `p`, simplified expected cost is:

\[
E[T]\approx pT_h+(1-p)(T_c+T_{\text{store}}).
\]

This **illustrative model** omits GC, eviction, concurrency, networking, tail latency, and key/value size scaling.

### Sensible Benchmarking Practices

1. Compare uncached and memoized versions on identical inputs and verified equal outputs.
2. Separate **cold cache**, **warm cache**, and key-novelty ratios.
3. In Java, consider JMH to control JIT warm-up and dead-code elimination.
4. Load-test multi-threaded services with realistic I/O.
5. Never generalize "memoization is 100× faster" from a single `fibNaive(40)` run.

**Memoization is a conditional optimization.** Verify correctness first, analyze state sizes and costs next, and measure on representative workloads before committing.

## 30. Case Study: Counting Paths on an Obstacle Grid

Suppose a robot starts at the top-left corner of a grid trying to reach the bottom-right corner, allowed at each step only to:

- Move **right** one cell.
- Move **down** one cell.
- Never enter obstacle cells `'#'`.

Sample grid:

~~~text
S . .
. # .
. . G
~~~

`S` marks start `(0,0)`, `G` marks goal `(2,2)`, and `.` marks open cells. Because steps never move up or left, the state dependency graph is **acyclic**: `row + column` increases by 1 at every step.

We count **distinct valid paths** from cell `(r,c)` to the goal:

\[
ways(r,c)=ways(r+1,c)+ways(r,c+1).
\]

Base cases:

\[
ways(\text{out of bounds})=0,\quad
ways(\text{obstacle})=0,\quad
ways(\text{valid goal})=1.
\]

### Multiple Paths Reach the Same State

Moving right then down or down then right both arrive at `(1,1)` in an open grid. Naive recursion recalculates paths **from `(1,1)` to the goal** repeatedly across branches.

State `(r,c)` has **overlapping subproblems and compositional substructure**—summing child counts rather than taking a min/max choice.

### Manual Oracle Check

On an open 3×3 grid, reaching `(2,2)` takes two right moves and two down moves:

\[
\binom{4}{2}=6
\]

paths. Blocking center `(1,1)` removes every path crossing the center, leaving **2 paths** (top edge then down, or left edge then right).

This supplies an **independent oracle** rather than merely cross-checking memoized and bottom-up implementations against each other.

## 31. Immutable Grid Model for Sound Memoization

Represent a grid with `List<String>`, one string per row:

~~~java
import java.util.List;
import java.util.Objects;

record Grid(List<String> rows) {
    public Grid {
        rows = List.copyOf(rows);
        if (rows.isEmpty() || rows.get(0).isEmpty()) {
            throw new IllegalArgumentException("empty grid");
        }

        int width = rows.get(0).length();
        for (String row : rows) {
            Objects.requireNonNull(row, "row");
            if (row.length() != width) {
                throw new IllegalArgumentException(
                    "ragged grid"
                );
            }
            for (int i = 0; i < row.length(); i++) {
                char cell = row.charAt(i);
                if (cell != '.' && cell != '#') {
                    throw new IllegalArgumentException(
                        "unsupported cell"
                    );
                }
            }
        }
    }

    int height() {
        return rows.size();
    }

    int width() {
        return rows.get(0).length();
    }

    boolean blocked(int row, int column) {
        return rows.get(row).charAt(column) == '#';
    }
}
~~~

Only `'.'` and `'#'` are stored. Diagram labels `S`/`G` indicate positions rather than stored characters. Concrete usage:

~~~java
Grid grid = new Grid(List.of(
    "...",
    ".#.",
    "..."
));
~~~

### Why Choose Immutable Inputs?

`rows` is snapshotted with `List.copyOf` and `String` elements are immutable. Thus within one evaluation:

\[
ways(r,c)
\]

always evaluates against the **exact same obstacle layout**. If a mutable `boolean[][]` changed mid-flight on another thread, memo entries keyed by `(r,c)` would silently blend results from **two different grids**.

If mutable grids cannot be avoided, enforce snapshots, versioning, or ownership—never assume stability silently.

## 32. Counting Paths with Top-Down Memoization

For an immutable grid within one call, a `long[][]` stores computed path counts per cell:

~~~java
import java.util.Arrays;

static long countPathsMemo(Grid grid) {
    Objects.requireNonNull(grid, "grid");

    long[][] memo = new long[grid.height()][grid.width()];
    for (long[] row : memo) {
        Arrays.fill(row, -1L);
    }

    return pathsFrom(grid, 0, 0, memo);
}

private static long pathsFrom(
    Grid grid,
    int row,
    int column,
    long[][] memo
) {
    if (row >= grid.height() || column >= grid.width()) {
        return 0L;
    }
    if (grid.blocked(row, column)) {
        return 0L;
    }
    if (row == grid.height() - 1 &&
        column == grid.width() - 1) {
        return 1L;
    }
    if (memo[row][column] != -1L) {
        return memo[row][column];
    }

    long result = Math.addExact(
        pathsFrom(grid, row + 1, column, memo),
        pathsFrom(grid, row, column + 1, memo)
    );

    memo[row][column] = result;
    return result;
}
~~~

### Explanation

- **Key:** `(row,column)`; because the cache is scoped locally to one immutable `Grid`, the grid itself need not appear in the key.
- **Base 1:** out-of-bounds cells yield 0 paths.
- **Base 2:** blocked cells yield 0 paths.
- **Base 3:** reaching an unblocked goal yields 1 empty completion path.
- **Recursive step:** sum path counts from the cell below and the cell to the right.
- **Sentinel:** `-1` cannot be a valid count since path counts are nonnegative.
- **Overflow:** `Math.addExact` rejects counts exceeding `long`.

Output:

~~~java
Grid sample = new Grid(List.of("...", ".#.", "..."));
System.out.println(countPathsMemo(sample)); // 2
~~~

### Termination Proof

Inside valid grid bounds, define:

\[
\mu(r,c)=(H-1-r)+(W-1-c).
\]

Every downward or rightward recursive call strictly decreases `\mu` by 1 until hitting the goal or going out of bounds. Because coordinates only increase, computation can never revisit an active state.

### Complexity

At most `H×W` states exist inside the grid; each has at most two dependencies and evaluates at most once:

\[
T=O(HW),\quad M=O(HW)+O(H+W)\text{ stack}.
\]

Maximum path depth along a single recursive chain stays within roughly `H+W`. Stack size still warrants checking on huge grids.

## 33. Same Problem Bottom-Up

We can evaluate from **goal back to origin** without recursion stack frames:

~~~java
static long countPathsBottomUp(Grid grid) {
    Objects.requireNonNull(grid, "grid");

    int h = grid.height();
    int w = grid.width();
    long[][] dp = new long[h + 1][w + 1];

    for (int row = h - 1; row >= 0; row--) {
        for (int column = w - 1; column >= 0; column--) {
            if (grid.blocked(row, column)) {
                continue;
            }

            if (row == h - 1 && column == w - 1) {
                dp[row][column] = 1L;
            } else {
                dp[row][column] = Math.addExact(
                    dp[row + 1][column],
                    dp[row][column + 1]
                );
            }
        }
    }

    return dp[0][0];
}
~~~

`dp[h][*]` and `dp[*][w]` default to `0`, representing out-of-bounds borders. If the goal cell itself is blocked, assigning `1` is skipped so path count becomes `0`.

| Criterion | Top-Down Memo | Bottom-Up |
| --- | --- | --- |
| Expressing recurrence | Directly via recursive calls | Via loop ordering |
| Evaluated states | Only states reachable from start here | Visits all grid cells |
| Recursive stack | Up to `O(H+W)` | Zero recursive stack |
| Table memory | `O(HW)` | `O(HW)` |
| Single-row optimization | Needs restructuring | Typically straightforward |
| Base cases | Tied to recursion stop guards | Tied to border initialization |

**Both variants must agree on all valid non-overflowing grids.** Still, cross-checking implementations against each other is not enough: verify hand-computed cases like the 3×3 blocked-center grid yielding `2`.

## 34. Second Case Study: String Edit Distance

Another classic **two-index** state problem is *Levenshtein edit distance*: given strings `a` and `b`, find the minimum number of **single-character insertions, deletions, or substitutions** transforming `a` into `b`.

Define:

\[
d(i,j)=\text{edit distance between suffixes }a[i..],b[j..].
\]

Base cases:

\[
d(|a|,j)=|b|-j,\qquad d(i,|b|)=|a|-i.
\]

When leading characters match:

\[
d(i,j)=d(i+1,j+1).
\]

When they differ:

\[
d(i,j)=1+\min\big(
d(i+1,j),\ d(i,j+1),\ d(i+1,j+1)
\big).
\]

State `(i,j)` is reachable along many edit prefixes, so memoization eliminates redundant recursion. For lengths `m,n`, there are `(m+1)(n+1)` distinct states.

### Illustrative Top-Down Implementation

~~~java
static int editDistance(String a, String b) {
    Objects.requireNonNull(a, "a");
    Objects.requireNonNull(b, "b");

    int[][] memo = new int[a.length() + 1][b.length() + 1];
    for (int[] row : memo) {
        java.util.Arrays.fill(row, -1);
    }
    return distanceFrom(a, b, 0, 0, memo);
}

private static int distanceFrom(
    String a,
    String b,
    int i,
    int j,
    int[][] memo
) {
    if (i == a.length()) {
        return b.length() - j;
    }
    if (j == b.length()) {
        return a.length() - i;
    }
    if (memo[i][j] >= 0) {
        return memo[i][j];
    }

    int result;
    if (a.charAt(i) == b.charAt(j)) {
        result = distanceFrom(a, b, i + 1, j + 1, memo);
    } else {
        int delete = distanceFrom(a, b, i + 1, j, memo);
        int insert = distanceFrom(a, b, i, j + 1, memo);
        int replace = distanceFrom(a, b, i + 1, j + 1, memo);
        result = Math.addExact(
            1, Math.min(delete, Math.min(insert, replace))
        );
    }

    memo[i][j] = result;
    return result;
}
~~~

~~~java
System.out.println(editDistance("cat", "cut")); // 1
System.out.println(editDistance("", "abc"));    // 3
~~~

### Example Limitations

- `String.charAt` operates on **UTF-16 code units**, not Unicode grapheme clusters. Emoji or combining marks may span multiple `char` units.
- For very long strings, an `O(mn)` table exhausts memory and `O(m+n)` recursion depth risks stack overflow.
- Unit weights apply here; weighted or domain-specific fuzzy matching needs a revised recurrence.

**Memoization follows problem state and definition**, not one universal template for all string problems.

## 35. API Design: Separating Pure Computation from Cache Policy

A clean public API:

~~~java
long fibonacci(int n);
long countPaths(Grid grid);
int editDistance(String a, String b);
~~~

Callers **do not need** to know whether the implementation uses recursion, memo arrays, bottom-up tables, or loops, provided:

- Input/output semantics match.
- Overflow and validation rules stay consistent.
- No unexpected mutation escapes the contract.
- Memory and depth stay within bounds.

A clean helper layering:

~~~text
Public function: validate input
        |
        v
Allocate local cache + optional counters
        |
        v
Private recursive solver(state, cache)
        |
        v
Return immutable result / value
~~~

### Why Not Accept External Caches on Public APIs?

If callers supply external mutable maps, corrupted entries compromise correctness:

~~~java
Map<Integer, Long> external = new HashMap<>();
external.put(10, -999L);

// Returning external[10] directly yields wrong fib(10).
~~~

Keeping caches **private and local** guarantees every entry came from **the exact same recurrence, data, and policy**.

### Shared Caches Are Separate Stateful Services

When cross-request caching is required, model it explicitly as a managed component rather than sneaking a `static` map into a supposedly pure function:

~~~text
Imperative shell:
  - pick version / tenant / snapshot
  - cache lookup, TTL, eviction, metrics
  - retry / timeout / auth decisions

Functional core:
  - f(input, immutablePolicy)
  - deterministic value computation
  - easy to unit test independently
~~~

Even when a recursive core mutates a local memo array internally, the **public API exposes zero observable side effects**. This illustrates the crucial distinction between **local mutation** and **observable side effects**.

## 36. Self-Contained Java 17 Program: Fibonacci and Grid Paths

Save the following as `MemoizationLab.java`. Requires no external libraries or preview features. Includes:

1. Naive, top-down memoized, and bottom-up Fibonacci.
2. Per-call tracking of newly computed states and cache hits.
3. Immutable `Grid` with validation and defensive snapshot.
4. Top-down memoized and bottom-up grid path counters.
5. Assertions against hand-computed values and error cases.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public final class MemoizationLab {
    private MemoizationLab() {}

    record FibReport(
        long value,
        long computedStates,
        long cacheHits
    ) {}

    private static final class Counters {
        long computedStates;
        long cacheHits;
    }

    static long fibNaive(int n) {
        validateFibInput(n);
        return fibNaiveRec(n);
    }

    private static long fibNaiveRec(int n) {
        if (n < 2) {
            return n;
        }
        return Math.addExact(
            fibNaiveRec(n - 1),
            fibNaiveRec(n - 2)
        );
    }

    private static void validateFibInput(int n) {
        if (n < 0 || n > 92) {
            throw new IllegalArgumentException(
                "supported n: 0..92"
            );
        }
    }

    static FibReport fibMemo(int n) {
        validateFibInput(n);
        long[] memo = new long[n + 1];
        Arrays.fill(memo, -1L);
        Counters counters = new Counters();

        long value = fibMemoRec(n, memo, counters);
        return new FibReport(
            value, counters.computedStates, counters.cacheHits
        );
    }

    private static long fibMemoRec(
        int n,
        long[] memo,
        Counters counters
    ) {
        if (memo[n] != -1L) {
            counters.cacheHits++;
            return memo[n];
        }

        long result = n < 2
            ? n
            : Math.addExact(
                fibMemoRec(n - 1, memo, counters),
                fibMemoRec(n - 2, memo, counters)
            );

        memo[n] = result;
        counters.computedStates++;
        return result;
    }

    static long fibBottomUp(int n) {
        validateFibInput(n);
        if (n < 2) {
            return n;
        }
        long previous = 0L;
        long current = 1L;
        for (int i = 2; i <= n; i++) {
            long next = Math.addExact(previous, current);
            previous = current;
            current = next;
        }
        return current;
    }

    record Grid(List<String> rows) {
        Grid {
            rows = List.copyOf(rows);
            if (rows.isEmpty() || rows.get(0).isEmpty()) {
                throw new IllegalArgumentException("empty grid");
            }

            int width = rows.get(0).length();
            for (String row : rows) {
                Objects.requireNonNull(row, "row");
                if (row.length() != width) {
                    throw new IllegalArgumentException(
                        "grid must be rectangular"
                    );
                }
                for (int i = 0; i < width; i++) {
                    char cell = row.charAt(i);
                    if (cell != '.' && cell != '#') {
                        throw new IllegalArgumentException(
                            "unsupported grid cell"
                        );
                    }
                }
            }
        }

        int height() {
            return rows.size();
        }

        int width() {
            return rows.get(0).length();
        }

        boolean blocked(int row, int col) {
            return rows.get(row).charAt(col) == '#';
        }
    }

    static long countPathsMemo(Grid grid) {
        Objects.requireNonNull(grid, "grid");

        long[][] memo = new long[grid.height()][grid.width()];
        for (long[] row : memo) {
            Arrays.fill(row, -1L);
        }
        return pathsFrom(grid, 0, 0, memo);
    }

    private static long pathsFrom(
        Grid grid,
        int row,
        int col,
        long[][] memo
    ) {
        if (row >= grid.height() || col >= grid.width()) {
            return 0L;
        }
        if (grid.blocked(row, col)) {
            return 0L;
        }
        if (row == grid.height() - 1 &&
            col == grid.width() - 1) {
            return 1L;
        }
        if (memo[row][col] != -1L) {
            return memo[row][col];
        }

        long result = Math.addExact(
            pathsFrom(grid, row + 1, col, memo),
            pathsFrom(grid, row, col + 1, memo)
        );
        memo[row][col] = result;
        return result;
    }

    static long countPathsBottomUp(Grid grid) {
        Objects.requireNonNull(grid, "grid");

        int h = grid.height();
        int w = grid.width();
        long[][] dp = new long[h + 1][w + 1];

        for (int row = h - 1; row >= 0; row--) {
            for (int col = w - 1; col >= 0; col--) {
                if (grid.blocked(row, col)) {
                    continue;
                }
                if (row == h - 1 && col == w - 1) {
                    dp[row][col] = 1L;
                } else {
                    dp[row][col] = Math.addExact(
                        dp[row + 1][col],
                        dp[row][col + 1]
                    );
                }
            }
        }
        return dp[0][0];
    }

    private static void check(
        boolean condition,
        String message
    ) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        check(fibNaive(10) == 55L, "naive Fibonacci");
        check(fibBottomUp(10) == 55L, "bottom-up Fibonacci");

        FibReport memo = fibMemo(10);
        check(memo.value() == 55L, "memoized Fibonacci");
        check(memo.computedStates() == 11L, "unique states");
        check(memo.cacheHits() == 8L, "cache reuse");

        check(fibMemo(0).value() == 0L, "fib zero");
        check(fibMemo(1).value() == 1L, "fib one");
        check(
            fibMemo(92).value() == 7_540_113_804_746_346_429L,
            "fib 92"
        );

        boolean rejectedInvalidFib = false;
        try {
            fibMemo(93);
        } catch (IllegalArgumentException expected) {
            rejectedInvalidFib = true;
        }
        check(rejectedInvalidFib, "reject fib overflow domain");

        List<String> input = new ArrayList<>(
            List.of("...", ".#.", "...")
        );
        Grid sample = new Grid(input);
        input.set(1, "..."); // Does not mutate sample snapshot.

        check(sample.rows().get(1).equals(".#."), "grid snapshot");
        check(countPathsMemo(sample) == 2L, "memoized grid");
        check(countPathsBottomUp(sample) == 2L, "bottom-up grid");

        Grid noPath = new Grid(List.of("#"));
        check(countPathsMemo(noPath) == 0L, "blocked origin");

        Grid singleCell = new Grid(List.of("."));
        check(countPathsMemo(singleCell) == 1L, "start is goal");
        check(
            countPathsBottomUp(singleCell) == 1L,
            "bottom-up single cell"
        );

        Grid open = new Grid(List.of("...", "...", "..."));
        check(countPathsMemo(open) == 6L, "3x3 open paths");
        check(
            countPathsBottomUp(open) == 6L,
            "3x3 bottom-up paths"
        );

        System.out.println("fibonacci10 = " + memo.value());
        System.out.println(
            "computedStates = " + memo.computedStates()
        );
        System.out.println("cacheHits = " + memo.cacheHits());
        System.out.println("gridPaths = " + countPathsMemo(sample));
        System.out.println("ALL CHECKS PASSED");
    }
}
~~~

Compile and run with **JDK 17**:

~~~bash
javac --release 17 MemoizationLab.java
java MemoizationLab
~~~

Expected output:

~~~text
fibonacci10 = 55
computedStates = 11
cacheHits = 8
gridPaths = 2
ALL CHECKS PASSED
~~~

### Why Is the Fibonacci Cache Hit Count Equal to 8?

For `fibMemo(10)`, every `F(k)` from `0` to `10` is computed fresh once: **11 states**. Total helper invocations when evaluating the left (`n-1`) branch before the right (`n-2`) branch is `19`, yielding `19−11=8` cache hits.

That hit count is a **consequence of the specific implementation and traversal order**, not a universal invariant across all memoized Fibonacci code. If base cases are handled without caching or branch order flips, hit counts change while `F(10)=55` holds.

### Why Need the Coordinate Cache Not Include `Grid`?

The grid cache keys solely on `(row,col)` **because a single call stays bound to one immutable `Grid` snapshot**. Promoting that cache to a singleton shared across grids requires placing **grid identity/version or layout contents** inside the key, or keeping one cache per snapshot.

This program is a self-contained learning artifact; it does not replace benchmarking, concurrency review, or production testing.

## 37. Testing Memoization: Do Not Just Check Final Numbers

A test suite should span **four layers**.

### A. Output Correctness via Independent Oracles

~~~text
F(0)  = 0
F(1)  = 1
F(5)  = 5
F(10) = 55

Grid "."                   → 1 path
Grid "#"                   → 0 paths
Open 3x3 grid              → 6 paths
Center-blocked 3x3 grid    → 2 paths
~~~

Compute expected outputs from definitions or hand counts, **not merely by copying another implementation's output**.

### B. Cache Hit Expectations

For `fibMemo(10)` in our program:

- Result is 55.
- Exactly 11 states are newly computed.
- 8 hits occur under this traversal order, confirming subproblem reuse.

**Exact hit numbers** depend on implementation details; avoid pinning tests rigidly to exact counts if branch ordering or base-case handling may intentionally evolve.

### C. Immutability and Ownership Guarantees

Construct a `Grid` from an `ArrayList<String>` and mutate the source list afterward. `countPathsMemo(grid)` must continue reflecting the initial snapshot.

If cached outputs are collections, try mutating returned values from callers and assert subsequent lookups remain untouched. For nested mutable objects, verify **deep immutability**.

### D. Errors and Boundary Conditions

- `fibMemo(-1)` and `fibMemo(93)` are rejected per contract.
- Empty or jagged grids are rejected upon construction.
- Characters outside `'.'`/`'#'` are rejected.
- Path counts exceeding `long` throw overflow errors rather than wrapping negatively.
- Caches with TTL/invalidation require tests for staleness, version conflicts, and recovery.
- Shared caches require concurrency tests for shared and disjoint keys; passing once never proves safety across arbitrary thread interleavings.

### Important Property Tests

\[
fibMemo(n)=fibBottomUp(n),\quad 0\le n\le92.
\]

\[
countPathsMemo(g)=countPathsBottomUp(g)
\]

for valid grids whose path counts do not overflow.

On immutable right/down grids, **adding an obstacle can never increase path count**:

\[
ways(g_{\text{extra obstacle}})\le ways(g).
\]

Ensure new grids copy cleanly without mutating originals, restrict to valid cells, and stay within non-overflowing ranges.

**Never judge memoization solely by execution speed.** A cache with missing key dimensions runs very fast while returning answers for the wrong problem.

## 38. Decision Matrix: Should You Memoize?

| Question | Signal Favoring Memoization | Signal to Avoid / Pick Another Approach |
| --- | --- | --- |
| Do subproblems repeat? | Many paths converge on same states | Single linear pass; each state visited once |
| Are results stable? | Pure function over immutable inputs | Reads clocks, RNG, DB, or mutable globals |
| Are keys definable? | Compact state capturing every dependency | Missing version, tenant, policy, or hidden inputs |
| Is computation expensive? | Cache hits save substantial CPU | Function is cheaper than hashing/lookup |
| How large is state space? | Finite / reasonably bounded | Unbounded keys with mostly unique entries |
| Do calls repeat? | Many requests hit same state/version | Every request carries distinct fresh inputs |
| Are results shareable? | Safe immutable values / snapshots | Mutable outputs or one-shot streams |
| Any cycles? | Acyclic DAG or terminating recurrence | Undefined cyclic dependencies |
| Stack depth safe? | Shallow top-down recursion | Very deep chains; use bottom-up or worklists |
| Transient errors? | Cache successes; isolate error policy | Long-caching timeouts as valid results |
| Multiple threads? | Proper atomic coordination | Shared unsynchronized `HashMap` |
| Access control? | Auth/tenant verified at boundary and keys | Key mixes distinct users' data |
| Simpler alternative? | Sparse state space, natural recursion | \(O(1)\)-space loop or closed-form formula |

### Recommended Decision Sequence

1. **Specify the computation**: inputs, outputs, errors, and recurrence.
2. **Identify full state**: everything capable of influencing subproblem output.
3. **Check for overlapping subproblems**: does real duplication occur?
4. **Verify termination and stability** over valid inputs.
5. **Define immutable keys and values** (or strict ownership).
6. **Start with a local cache** if reuse stays within a single call.
7. **Compare against bottom-up/loops** if depth or memory matters.
8. **Promote to shared cache** only when cross-request gains are proven and consistency is designed.
9. **Test and benchmark** on realistic workloads.

Memoization delivers massive wins when properly applied, and breeds **stale-data, security, and concurrency bugs** when added reflexively just because recursion is present.

## 39. Common Misconceptions and Implementation Bugs

| Misconception or Bug | Consequence | Fix |
| --- | --- | --- |
| "All recursion should be memoized." | Zero hits, wasted overhead | Verify overlapping subproblems first |
| "Memoization invents a new algorithm." | Blurs recurrence vs. caching | Establish clean recurrence before caching |
| "A cache guarantees zero recomputation." | Fails under eviction, clears, or concurrency | State cache scope and guarantees |
| "Same inputs mean same DB output." | External data changes over time | Snapshot/version keys or valid TTLs |
| "Equal numeric results imply equal outputs." | Breakdown or metadata can differ | Key covers all observable outputs |
| "Any single convenient field makes a key." | Collides distinct states | Include complete state dimensions |
| "`HashMap` still works with mutable keys." | Changing hash/equality breaks lookups | Immutable record keys |
| "A record holding an array is an immutable key." | Arrays are mutable with reference equality | Wrap or change representation |
| "`get` eliminates null checks." | Confuses miss with cached `null` | Use `containsKey` or a Result wrapper |
| "`Optional.empty` handles timeouts too." | Masks network failures as not-found | Separate errors from absence |
| "Cache all exceptions indefinitely." | Old timeouts block recovery | Error-specific TTLs/invalidation |
| "Allocating a new map per helper still memoizes." | Zero reuse across recursive calls | Allocate once in entry wrapper |
| "Recursive `computeIfAbsent` on the same map works." | Reentrancy / map modification failures | Compute children before `put` |
| "`ConcurrentHashMap` solves everything." | Lacks eviction, invalidation, security | Dedicated lifecycle-managed cache |
| "`computeIfAbsent` guarantees business exactly-once." | Eviction/retries re-run loaders | Keep mandatory effects out of loaders |
| "Memoization handles cyclic graphs automatically." | In-progress states loop infinitely | Add cycle detection / fixed-point policies |
| "Caching shrinks the call stack." | Depth still tracks longest dependency path | Use bottom-up or explicit worklists |
| "`visited` sets match memoization semantics." | Drops contributions of shared subtrees | Distinguish occurrences vs. identities |
| "`List.copyOf` deep-copies every element." | Mutable elements still change | Freeze elements or use immutable DTOs |
| "Unmodifiable views are immutable snapshots." | Source alias can still mutate | Make true defensive copies |
| "Global caches never fill up." | Unbounded heap retention / GC OOM | Enforce size bounds, eviction, TTL |
| "A 1-minute TTL guarantees fresh reads." | Data goes stale immediately after writes | Versioned keys or explicit invalidation contracts |
| "`NotFound` never changes." | Negative cache hides newly created records | Short TTL + write invalidation |
| "Caching views by `documentId` suffices." | Cross-tenant/user data leaks | Enforce auth checks and scoped keys |
| "Cancelling one shared Future is isolated." | Can abort other waiting callers | Explicit cancellation ownership |
| "99% hit rate is always fast." | Costly hits or lock contention slow code | Benchmark latency and throughput |
| "One `n=40` timing proves speedup." | Unwarmed JIT and state bias | Measure cold/warm with JMH or load tests |
| "Memoized recursion is JVM tail-call optimized." | Unrelated to JVM TCO | Bound stack depth separately |
| "Two variants agreeing proves correctness." | Both can share the same bug | Independent oracles and property tests |

**Audit caches against data and resource contracts:** optimization must never alter answers, leak privileges, skip required side effects, or silently swallow contracted failures.

## 40. Practice Exercises

Exercises use **Java 17**. For each problem, document **state definition, recurrence, base cases, key, termination condition, complexity, and tests**. If promoting a cache from local to shared, also explain lifetime, consistency, security, and concurrency. Do not over-engineer a general caching framework for small exercises.

### Exercise 1 — Spot Overlapping Subproblems

Draw the call tree for `F(5)` and circle every occurrence of `F(3)`, `F(2)`, and `F(1)`. List the **distinct** states. Why does function call count exceed distinct state count?

### Exercise 2 — Write Naive Recursive Fibonacci

Write `fibNaive(n)` with `F(0)=0`, `F(1)=1`, and `Math.addExact`. Test `0,1,5,10`. Count helper calls using a test-only counter, without sharing a static counter across calls. Explain the time recurrence.

### Exercise 3 — Array-Backed Memoization

Write `fibMemo(n)` allocating `long[n+1]` once, filling sentinel `-1L`, and passing the array to a helper. Verify `n=10` gives `55`. Why must the sentinel never match any valid result?

### Exercise 4 — Counting Hits and Misses

Track `computedStates` and `cacheHits` inside a single memoized Fibonacci invocation. Traversing `n-1` before `n-2` and caching base cases as in the demo, verify `n=10` gives 11 computed states and 8 hits. Does hit count stay identical if base-case caching changes?

### Exercise 5 — `HashMap`-Backed Memoization

Rewrite Fibonacci using `Map<Integer,Long>`, without allocating maps inside recursive calls. Explain how to handle caches where `null` is a valid output, and why `memo.get(n)==null` only works when nulls are prohibited.

### Exercise 6 — Compare Complexities

Analyze `fibNaive`, `fibMemo`, `fibBottomUp`, and the two-variable loop. Build a table comparing time, cache memory, and call stack. Why isn't memoization always the most memory-efficient choice?

### Exercise 7 — Identify Problems **Not** Needing a Cache

Examine `factorial(n)`, `length(linkedList)`, and `sum(binaryTree)` on trees without shared branches. Within one call, is any subproblem solved twice? Explain why a memo map adds pure overhead.

### Exercise 8 — Helper Separation and Local Caching

Design `solve(input)` allocating a local cache and delegating to private `solveRec(input,cache)` without exposing the map. Explain via ownership why mutating the local cache does not violate outer functional purity.

### Exercise 9 — Build a 2D Key

Write `record Cell(int row,int column)` as a `HashMap` key. Insert with `new Cell(2,3)`, retrieve with another `new Cell(2,3)` instance, and verify value-based `equals`/`hashCode`.

### Exercise 10 — Missing Key Dimension

A solver computes `ways(row,column,remainingEnergy)` yet caches only by `(row,column)`. Construct two states at identical coordinates with differing energy that have different remaining path counts. Fix the key and write a regression test.

### Exercise 11 — Mutable Keys

Insert a mutable-field key class into a `HashMap`, mutate a field after `put`, observe lookup failure, then switch to an immutable primitive-field record. Why is a record wrapping an array still insufficient as a value key?

### Exercise 12 — Mutating Cached Outputs

A function returns a cached `List<String>`, and a caller calls `.add(...)` on it. Reproduce the bug with mutable lists, then fix it with `List.copyOf` or immutable value objects. Create a `List<MutableItem>` example showing shallow copying still fails when items are mutable.

### Exercise 13 — Time Dependency

Write `secondsUntilDeadline(deadline)` reading `Instant.now()`. Why does caching solely by `deadline` for an hour produce wrong results? Refactor into a pure function taking `(deadline, checkedAt)` and explain where caching remains safe.

### Exercise 14 — Versioned Pricing

Final prices depend on `sku,quantity,unitPrice,discountPolicyVersion`. Design `PriceKey`, test two policy versions with different thresholds, and propose an invalidation strategy when policies upgrade.

### Exercise 15 — Never Cache Side Effects

A function computes a sum and calls `auditRepository.append`. If whole calls are memoized, is the second audit skipped? Refactor into a pure memoizable computation plus an imperative shell fulfilling audit contracts.

### Exercise 16 — `computeIfAbsent` Reentrancy

Explain why Fibonacci implemented as `memo.computeIfAbsent(n,k -> recursiveCallsOnSameMemo(...))` breaks when modifying the map inside its own callback. Fix it with `get → compute children → put` for a local map, and explain why that fix is still not thread-safe.

### Exercise 17 — Cycle Detection

Given dependencies `A→B→C→A`, build `UNVISITED/COMPUTING/COMPLETED` tracking with an `activeSet` and test that cycles throw promptly instead of recursing forever. When are cycles valid and handled by fixed-point algorithms instead?

### Exercise 18 — DAGs and Subtree Sharing

Given `root = Node(1, shared, shared)` with `shared = Node(10,Empty,Empty)`, compare:

1. Uncached occurrence-based recursion.
2. Identity-keyed memoization adding results along both edges.
3. A traversal using a `visited` set skipping already-seen nodes.

Totals are `21`, `21`, and `11` respectively. Explain why case 3 changes **problem semantics**.

### Exercise 19 — Obstacle Grid

Define a 3×3 grid with rows `"..."`, `".#."`, `"..."`. Write `ways(r,c)=ways(r+1,c)+ways(r,c+1)` and base cases. Trace the two valid paths and verify total `2`.

### Exercise 20 — 2D Memoization

Implement `countPathsMemo(Grid)` using `long[][]` and `-1`. Why does keying solely by `(row,column)` suffice inside one call on an immutable `Grid`, yet fail if shared across two distinct grids?

### Exercise 21 — Bottom-Up on Grids

Implement `countPathsBottomUp` using `dp[H+1][W+1]`, sweeping bottom-to-top and right-to-left. Check `"."` → `1`, `"#"` → `0`, and open 3×3 → `6`, comparing against the memoized solver.

### Exercise 22 — Obstacle Addition Property

Generate small `'.'`/`'#'` grids, create snapshots turning one open cell into `'#'`, and verify path count **never increases**. Exclude or cleanly test overflow bounds on huge counts.

### Exercise 23 — Edit Distance

Write `editDistance(a,b)` with state `(i,j)` and 2D memoization. Test `("", "abc")→3`, `("cat","cut")→1`, and `("kitten","sitting")→3`. Explain limits of `charAt` on Unicode text and huge strings.

### Exercise 24 — Negative Caching

A lookup API repeatedly hits `NotFound` for missing SKUs. Design a short-TTL negative cache plus invalidation upon product creation. Why must timeouts never share the `NotFound` cache bucket?

### Exercise 25 — `ConcurrentMap` and Duplicate Work

Design an integer-squaring cache using `ConcurrentHashMap.computeIfAbsent`. Exercise concurrent shared-key and distinct-key calls and verify outputs. State limits: no lifetime single-execution guarantee, no TTL, and unsuitable for payment side effects.

### Exercise 26 — In-Flight Futures

A service coalesces identical async loads via `CompletableFuture`. Sketch `Map<Key,CompletableFuture<Value>>` and analyze cancellation ownership, error caching, cleanup timing, and ABA/version races.

### Exercise 27 — Hit Rate, Memory, and Latency

Run an experiment with 90% repeated keys vs. nearly all fresh keys. Compare latency, computed-state count, and retained heap between cached and uncached runs using proper warm-up rather than single `System.nanoTime()` calls.

### Exercise 28 — Memoization Design Record

Pick a realistic problem: scheduling, expression parsing, pathfinding, snapshot recommendations, or parsing. Write a brief **decision record** answering:

1. What are the recurrence and base cases?
2. Which subproblems genuinely repeat?
3. Does the key include all inputs, policies, and tenant/version dimensions?
4. Are results stable and safe to share?
5. Local or shared cache, and why?
6. Are cycles or stack-overflow depths possible?
7. How will time, memory, and eviction/TTL be bounded or measured?
8. When do entries invalidate?
9. How are errors, absences, and cancellation modeled?
10. Which tests verify correctness independently of performance?

**A good design does not blindly add a cache.** When problems traverse once, change continuously with time, or fit an \(O(1)\)-space loop, **skipping memoization** is often best.

## 41. Memoization Implementation Checklist

1. **Do subproblems truly repeat?** Did you draw the call graph or count states?
2. **Are recurrence and base cases clearly defined before caching?**
3. **Does a decreasing measure guarantee termination on valid inputs?**
4. **Can the dependency graph contain cycles?** What is the active/visited/fixed-point policy?
5. **Did you distinguish memoization from identity-based `visited` skipping?**
6. **Is the exact semantic meaning of state and cache key defined?**
7. **Does the key include every input capable of altering output?**
8. **Does the key need policy version, snapshot ID, locale, or currency?**
9. **For shared caches, does the key include tenant/user/authorization scope?**
10. **If normalizing keys, do normalized values truly mean the same business entity?**
11. **Are keys immutable with stable `equals`/`hashCode` over their lifetime?**
12. **Did any mutable array or field accidentally sneak into a key?**
13. **Is output deterministic for a key?** Free of time, I/O, or RNG drift?
14. **Could cache hits skip mandatory side effects?**
15. **Are cached outputs immutable or defensively copied?**
16. **If returning collections, are inner elements also immutable?**
17. **Are cache misses distinguished from valid `null` results?**
18. **Is `NotFound` kept separate from `Timeout`, `Forbidden`, and `InvalidInput`?**
19. **Are errors cached, and what are their separate lifetimes?**
20. **Is the cache allocated once at the proper computation scope?**
21. **Could a recursive helper accidentally allocate a fresh cache on every step?**
22. **Does any `computeIfAbsent` callback recursively modify the same map?**
23. **Could a local unsynchronized cache leak across threads?**
24. **Do shared caches specify atomicity and duplicate-load contracts?**
25. **Did anyone mistakenly rely on `ConcurrentHashMap` for business exactly-once effects?**
26. **Are capacity caps, TTL/eviction, and memory telemetry defined?**
27. **When underlying external state updates, how do stale entries invalidate?**
28. **Have permission revocations, tenant switches, and version bumps been tested on shared caches?**
29. **When caching Futures, are cancellation, timeout, retry, and failure cleanup handled?**
30. **Could recursion depth still throw `StackOverflowError` despite high cache hits?**
31. **Could bottom-up DP or an iterative loop save memory?**
32. **Is complexity analyzed over both states and transitions?**
33. **Might lookup/eviction overhead exceed saved recomputation?**
34. **Do benchmarks separate cold/warm caches on representative workloads?**
35. **Are hit/miss rates, retained heap, GC, and tail latencies monitored?**
36. **Are base cases, boundaries, overflow, and input immutability tested?**
37. **Is correctness verified by independent oracles rather than just cross-checking variants?**
38. **Do property tests explicitly state numeric and input preconditions?**
39. **Does caching alter errors, effects, or data mutability observed by callers?**
40. **Can future maintainers explain why the cache is sound and when entries expire?**

## 42. Key Takeaways

**Memoization records subproblem outputs so identical states need not be recomputed.** On naive recursive Fibonacci, it drops exponential calls down to roughly **one evaluation per value of `n`**. On single-pass list traversals visiting each tail once, local memoization brings zero gain.

**Correctness conditions outweigh speed:** keys must cover every dependency influencing output; results must remain stable throughout reuse; keys and outputs must stay safe from mutation. A local array or map can sit inside a pure function as an encapsulated detail; conversely, shared caches involving TTLs, permissions, I/O, errors, and concurrency become stateful subsystems requiring dedicated design.

**Memoization does not automatically solve termination, cycles, stack overflow, heap exhaustion, or exactly-once side effects.** For excessive depth, prefer bottom-up DP or loops; for cyclic graphs, track active computing states; for mutable external data, enforce versioning or invalidation; for multi-user shared caches, enforce strict authorization and isolation.

Within **FUNCTIONAL_PROGRAMMING**, memoization cleanly demonstrates harnessing **referential transparency, immutable values, and recursive definitions** to optimize computation without changing meaning. Start from **subproblems, base cases, state identity, and contracts**, then choose caching storage, resource bounds, and real-world measurements. A correct, transparent, verifiable solution always outranks a fast cache returning wrong answers.
