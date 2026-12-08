# Checking Range Boundaries, Event Ordering, and State After Each Query

> **Topic:** Computer Science Algorithms → **Queries and Offline**.  
> **Goal:** Ensure every offline query uses the **exact range boundaries**, **exact event ordering**, **exact state version**, and returns answers in **input order**. This lesson covers half-open ranges `[L,R)`, sweep line in `END`/`START`/`QUERY` order, coordinate compression and timeline Fenwick, Mo's algorithm with window invariants, time trees with rollback DSU, counterexamples, oracles, and **four standalone Java 17 programs** with run commands and stdout.

## 1. Establish the query contract before optimizing

The subtlest bugs in query problems don't always stem from picking the wrong data structure. An algorithm can be blazingly fast yet answer the wrong question if it mixes up:

1. **Boundaries:** `[L,R]` differs from `[L,R)`; `R` itself may or may not belong to the range.
2. **Event ordering:** If one interval ends and another starts at coordinate `x`, which updates does a `QUERY` at `x` see?
3. **State version:** Which `UPDATE`s must a `QUERY` at time `t` see? Does offline sorting lose original order?

Before coding, pin down: 0-based or 1-based indexing, whether empty ranges are valid, whether updates interleave with queries or data is static, whether same-timestamp events run before or after queries, and whether output must match original input IDs.

**Principle:** You may reorder **computation order**, never a **query's state semantics**.

### 1.1. Two distinct coordinate axes

A query often carries:

- **Spatial position:** `x` or `[L,R)`.
- **Time/version:** `t` of an event or update.
- **Original ID:** query index in the input.

For instance, querying `x=3` at `t=2` vs. `t=8` can yield different answers. Sorting by `x` must not drop `t`. Sorting by Mo's blocks must not drop `ID`.

## 2. Standardizing half-open ranges `[L,R)`

Throughout this lesson, unless stated otherwise, a range is:

`[L,R)={i | L≤i<R}`.

For an `n`-element array, valid inputs satisfy `0≤L≤R≤n`.

| Range | Elements | Length |
|---|---|---:|
| `[0,0)` | None | 0 |
| `[0,1)` | 0 | 1 |
| `[2,5)` | 2,3,4 | 3 |
| `[n,n)` | None | 0 |
| `[0,n)` | Entire array | `n` |

Advantages:

- Adjacent ranges `[a,b)` and `[b,c)` never overlap.
- Length equals `R−L`.
- Java loop `for (int i=L; i<R; i++)` visits the exact elements.
- Empty ranges `[L,L)` are well-defined.
- Prefix sum is cleanly `prefix[R]−prefix[L]`.

### 2.1. Converting from closed `[L,R]`

For **integer indices** `[L,R]` within `a[0..n−1]`, convert to `[L,R+1)`. Never apply `+1` to **continuous real-valued coordinates**.

When `R` can equal `Integer.MAX_VALUE`, `R+1` overflows `int`. Widen to `long` before adding:

```java
long endExclusive = (long) rightInclusive + 1L;
```

### 2.2. Right at the two endpoints

- `[L,R)` contains `x=L` if `L<R`.
- `[L,R)` **does not contain** `x=R`.
- `[L,L)` contains neither `L` nor any point.
- `R=n` is a valid exclusive boundary; **`a[n]` does not exist**.

Test `x=L−1,L,R−1,R,R+1` wherever representable.

### 2.3. Do not emit events for empty ranges

If `UPDATE` `[3,3)` carries delta `100`, it is a no-op. In an `END→START→QUERY` sweep, emitting `END` and `START` at the same point for an empty range can cause `QUERY` to misread `+100` if ordered incorrectly. **Skip empty ranges before emitting events.**

### 2.4. Coordinate compression does not preserve lengths

Compressing `[-2,0,3,5,6]` to ranks `[0,1,2,3,4]` preserves only order. `rank(5)−rank(3)=1`, whereas real coordinates are 2 apart. If a problem needs area or total length, retain real gaps between coordinates.

## 3. Invariant that must hold before every `QUERY`

Let `S(q)` be the logical state required by query `q`. Immediately before recording `answer[q.id]`, the data structure must represent **exactly `S(q)`**.

- Sweep: `active` equals the sum of weights of all intervals containing coordinate `x`.
- Timeline Fenwick: only `UPDATE`s with time `< t` have been applied.
- Mo's: `frequency` map equals the exact value distribution in `[L,R)`.
- Rollback DSU: the unioned edges are precisely those active at leaf `t`.

The final result might pass by coincidence even when intermediate states are wrong. Therefore check **every query**, not just a final aggregate.

Example:

```text
0: ADD [0,3) +5
1: QUERY x=2 -> 5
2: ADD [2,5) +7
3: QUERY x=2 -> 12
```

Processing all `UPDATE`s before all `QUERY`s answers 12 for both—breaking `t=1`'s version.

## 4. Sweep line: `END`, `START`, and `QUERY` at the same coordinate

Static problem: each interval `[L,R)` has weight `w`; answer:

`answer(x) = Σ weight` over all intervals with `L≤x<R`.

Emit events:

- `END` at `R`: add `−w`.
- `START` at `L`: add `+w`.
- `QUERY` at `x`: read `active`.

At identical coordinate `x`, the explicit rule is:

`END (phase0) → START (phase1) → QUERY (phase2)`.

With `[0,3)` weight 5 and `[3,6)` weight 7, querying `x=3` must give 7. Running `QUERY` before `END` overcounts the old interval; running `QUERY` before `START` misses the new interval.

**Note:** For pure additive weights, `END`/`START` can swap as long as both run **before `QUERY`**, because addition commutes. Still, enforcing one consistent policy prevents bugs when extending to other states.

### 4.1. Overflow-safe comparator

Sort by `(coordinate, phase, ID)`. Use `Integer.compare` or `Comparator.comparingInt`. Never write `a.x-b.x`: `int` subtraction overflows at extreme negative/positive coordinates.

### 4.2. Original query order

The sweep processes queries by ascending `x`, yet must write `answer[id]` by input ID. If query inputs are `[3,-2,0]`, never print answers in sorted coordinate order `[-2,0,3]`.

### 4.3. Equivalence to delta accumulation

Equivalently, accumulate `delta[L]+=w`, `delta[R]-=w`, sweep ascending `x`, and apply all deltas at `x` **before** queries at `x`. Under exact integer arithmetic, this shares the exact same half-open semantics.

## 5. Sweep example at sensitive boundaries

| ID | Interval | Weight |
|---|---|---:|
| I0 | `[-2,3)` | 5 |
| I1 | `[0,5)` | 2 |
| I2 | `[3,3)` | 100, yet empty |
| I3 | `[3,6)` | −1 |

Queries in input order:

`[3,-2,0,5,6,2,3,-3]`.

Results:

`[1,5,7,-1,0,7,1,0]`.

Explanation:

- `x=−2`: I0 covers ⇒ 5.
- `x=0,2`: I0+I1 ⇒ 7.
- `x=3`: I0 ends, I3 starts, I1 remains ⇒ `2−1=1`.
- `x=5`: I1 ends ⇒ I3 only, −1.
- `x=6`: I3 ends ⇒ 0.
- `x=−3`: no interval ⇒ 0.
- Empty I2 never contributes 100.

## 6. Java 17 — event sweep and oracle verification

Save **`OfflineIntervalSweepDemo.java`**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;

public class OfflineIntervalSweepDemo {
    record Interval(int left, int right, long weight) {}
    record Event(int x, int phase, long delta, int id) {}

    static long[] solve(List<Interval> intervals, int[] queries) {
        if (intervals == null || queries == null)
            throw new IllegalArgumentException("Null input");
        List<Event> events = new ArrayList<>();
        for (Interval it : intervals) {
            if (it == null || it.left() > it.right())
                throw new IllegalArgumentException("Invalid range");
            if (it.left() == it.right()) continue;
            events.add(new Event(it.right(), 0, -it.weight(), -1));
            events.add(new Event(it.left(), 1, it.weight(), -1));
        }
        for (int id = 0; id < queries.length; id++)
            events.add(new Event(queries[id], 2, 0, id));

        events.sort(Comparator.comparingInt(Event::x)
                .thenComparingInt(Event::phase)
                .thenComparingInt(Event::id));

        long active = 0;
        long[] ans = new long[queries.length];
        for (Event e : events) {
            if (e.phase() == 2) ans[e.id()] = active;
            else active += e.delta();
        }
        return ans;
    }

    static long[] slow(List<Interval> intervals, int[] queries) {
        long[] ans = new long[queries.length];
        for (int id = 0; id < queries.length; id++) {
            long sum = 0;
            for (Interval it : intervals)
                if (it.left() <= queries[id] && queries[id] < it.right())
                    sum += it.weight();
            ans[id] = sum;
        }
        return ans;
    }

    public static void main(String[] args) {
        List<Interval> it = List.of(
                new Interval(-2, 3, 5),
                new Interval(0, 5, 2),
                new Interval(3, 3, 100),
                new Interval(3, 6, -1));
        int[] q = {3, -2, 0, 5, 6, 2, 3, -3};

        long[] ans = solve(it, q);
        System.out.println("answers=" + Arrays.toString(ans));
        for (int id = 0; id < q.length; id++)
            System.out.printf("Q%d x=%d -> %d%n", id, q[id], ans[id]);
        System.out.println("oracle match="
                + Arrays.equals(ans, slow(it, q)));

        boolean rejected = false;
        try {
            solve(List.of(new Interval(5, 4, 1)), q);
        } catch (IllegalArgumentException ex) {
            rejected = true;
        }
        System.out.println("reversed range rejected=" + rejected);
    }
}
```

Compile/run:

```bash
javac -encoding UTF-8 OfflineIntervalSweepDemo.java
java OfflineIntervalSweepDemo
```

Stdout:

```text
answers=[1, 5, 7, -1, 0, 7, 1, 0]
Q0 x=3 -> 1
Q1 x=-2 -> 5
Q2 x=0 -> 7
Q3 x=5 -> -1
Q4 x=6 -> 0
Q5 x=2 -> 7
Q6 x=3 -> 1
Q7 x=-3 -> 0
oracle match=true
reversed range rejected=true
```

**Correctness proof:** When `QUERY` runs at `x`, every event with coordinate `<x` has executed, and every `END`/`START` at `x` ran before `QUERY`. Thus `active=Σ_{L≤x<R}w`, matching the oracle formula.

**Complexity:** With `m` nonempty intervals and `q` queries, there are `2m+q` events. Sorting takes `O((m+q)log(m+q))`, sweeping takes `O(m+q)`, memory is `O(m+q)`. The `O(mq)` oracle is test-only.

**Numeric bounds:** `-Long.MIN_VALUE` and `long` sums exceeding 64-bit bounds will overflow. For huge data, use `Math.negateExact`, `Math.addExact`, or `BigInteger`.

## 7. Coordinate compression + Fenwick

When coordinates span billions of units, do not allocate an array over the whole axis. Collect all `L,R` of `UPDATE`s and `x` of `QUERY`s, sort and deduplicate, assigning ranks starting at 0.

Updating `[L,R)` by delta `d` corresponds to:

`diff[L]+=d; diff[R]-=d`.

Querying at `x` returns the prefix of deltas with coordinate **`≤x`**:

`value(x)=Σ_{coordinate≤x} diff[coordinate]`.

Key point: at `x=R`, delta `−d` is already included, canceling the interval ending at `R`.

### 7.1. Compress offline, yet replay by original `t`

Coordinate compression runs across the full operation list up front. Afterward, execute `UPDATE`s and `QUERY`s **in input order**. Never apply future updates to past queries.

### 7.2. Fenwick uses 1-based internally

`rank0` is the 0-based compressed coordinate index. Fenwick `add`/`prefix` starts at `rank0+1`, stepping via `i+=i&-i` or `i-=i&-i`. Forgetting `+1` breaks `rank0` or causes an infinite loop.

### 7.3. No-ops and overflow

Skip `[L,L)`; two opposite deltas at the same point waste work and can temporarily overflow. `−delta` also overflows when `delta==Long.MIN_VALUE`. The demo uses safe deltas.

## 8. Timeline of updates and queries at matching coordinates

| `t` | Operation | Result |
|---:|---|---:|
| 0 | `UPDATE [-2,3) +5` | |
| 1 | `QUERY x=−2` | 5 |
| 2 | `QUERY x=3` | 0 |
| 3 | `UPDATE [0,3) +7` | |
| 4 | `QUERY x=0` | 12 |
| 5 | `UPDATE [3,5) −2` | |
| 6 | `QUERY x=3` | −2 |
| 7 | `QUERY x=4` | −2 |
| 8 | `UPDATE [1,1) +999` | No-op |
| 9 | `QUERY x=1` | 12 |
| 10 | `UPDATE [-2,3) −5` | |
| 11 | `QUERY x=0` | 7 |
| 12 | `QUERY x=−2` | 0 |

Two queries at `x=3` return different answers at `t=2` and `t=6`. This catches bugs that apply all `UPDATE`s before all `QUERY`s.

## 9. Java 17 — range add / point query along a timeline

Save **`RangeAddPointTimelineDemo.java`**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.TreeSet;

public class RangeAddPointTimelineDemo {
    record Op(char type, int l, int r, long delta) {
        static Op update(int l, int r, long delta) {
            return new Op('U', l, r, delta);
        }
        static Op query(int x) {
            return new Op('Q', x, x, 0);
        }
    }
    static final class Fenwick {
        final long[] tree;
        Fenwick(int n) { tree = new long[n + 1]; }
        void add(int rank0, long delta) {
            for (int i = rank0 + 1; i < tree.length; i += i & -i)
                tree[i] += delta;
        }
        long prefixInclusive(int rank0) {
            long ans = 0;
            for (int i = rank0 + 1; i > 0; i -= i & -i)
                ans += tree[i];
            return ans;
        }
    }

    static List<String> solve(Op[] ops) {
        if (ops == null) throw new IllegalArgumentException("Null");
        TreeSet<Integer> coordinates = new TreeSet<>();
        for (Op op : ops) {
            if (op == null) throw new IllegalArgumentException("Null op");
            if (op.type() == 'U') {
                if (op.l() > op.r())
                    throw new IllegalArgumentException("Reversed range");
                coordinates.add(op.l());
                coordinates.add(op.r());
            } else if (op.type() == 'Q') {
                coordinates.add(op.l());
            } else throw new IllegalArgumentException("Bad op");
        }

        int[] coords = coordinates.stream()
                .mapToInt(Integer::intValue).toArray();
        Fenwick fw = new Fenwick(coords.length);
        List<String> result = new ArrayList<>();

        for (int t = 0; t < ops.length; t++) {
            Op op = ops[t];
            if (op.type() == 'U') {
                if (op.l() == op.r()) continue;
                int l = Arrays.binarySearch(coords, op.l());
                int r = Arrays.binarySearch(coords, op.r());
                fw.add(l, op.delta());
                fw.add(r, -op.delta());
            } else {
                int at = Arrays.binarySearch(coords, op.l());
                long value = fw.prefixInclusive(at);
                result.add("Q t=" + t + " x=" + op.l()
                        + " -> " + value);
            }
        }
        return result;
    }

    static List<String> slow(Op[] ops) {
        List<String> result = new ArrayList<>();
        for (int t = 0; t < ops.length; t++) {
            Op q = ops[t];
            if (q.type() != 'Q') continue;
            long value = 0;
            for (int j = 0; j < t; j++) {
                Op u = ops[j];
                if (u.type() == 'U'
                        && u.l() <= q.l() && q.l() < u.r())
                    value += u.delta();
            }
            result.add("Q t=" + t + " x=" + q.l()
                    + " -> " + value);
        }
        return result;
    }

    public static void main(String[] args) {
        Op[] ops = {
            Op.update(-2, 3, 5), Op.query(-2), Op.query(3),
            Op.update(0, 3, 7), Op.query(0),
            Op.update(3, 5, -2), Op.query(3), Op.query(4),
            Op.update(1, 1, 999), Op.query(1),
            Op.update(-2, 3, -5), Op.query(0), Op.query(-2)
        };

        List<String> ans = solve(ops);
        for (String line : ans) System.out.println(line);
        System.out.println("timeline oracle match="
                + ans.equals(slow(ops)));

        boolean rejected = false;
        try {
            solve(new Op[] {Op.update(5, 4, 1)});
        } catch (IllegalArgumentException ex) {
            rejected = true;
        }
        System.out.println("reversed update rejected=" + rejected);
    }
}
```

Compile/run:

```bash
javac -encoding UTF-8 RangeAddPointTimelineDemo.java
java RangeAddPointTimelineDemo
```

Stdout:

```text
Q t=1 x=-2 -> 5
Q t=2 x=3 -> 0
Q t=4 x=0 -> 12
Q t=6 x=3 -> -2
Q t=7 x=4 -> -2
Q t=9 x=1 -> 12
Q t=11 x=0 -> 7
Q t=12 x=-2 -> 0
timeline oracle match=true
reversed update rejected=true
```

**Invariant:** Every `QUERY` at time `t` reads Fenwick holding exactly the deltas of `UPDATE`s with index `j<t`. Because `+delta` is at `L` and `−delta` is at `R`, the prefix at `x` includes `d` iff `L≤x<R`. `slow`, scanning all `UPDATE`s before `t`, serves as an independent oracle.

**Complexity:** `O(TlogT)` coordinate compression; each `UPDATE` does two Fenwick adds `O(logM)`, each `QUERY` does one prefix `O(logM)`, where `M` is the number of distinct coordinates. Memory is `O(T+M)` to store operations for offline compression; `O(T²)` `slow` is test-only.

## 10. Mo's algorithm — reorder queries while preserving answers

Given a **static** array `a` of length `n` and `q` queries `[L,R)`, Mo's algorithm:

1. Splits `L` into blocks of length `B≈√n`.
2. Sorts queries by `block(L)` and `R`. Optionally alternates `R` direction on odd blocks to cut pointer travel.
3. Maintains current window `[curL,curR)`.
4. Adds/removes elements to move the window to the query's range.
5. Writes `answer[q.originalId]` once the window matches.

Practice problem: **distinct count** in a range.

### 10.1. Frequency invariant

`frequency[value]` is the occurrence count of `value` inside `[curL,curR)`.

Hence:

`Σ_value frequency[value]=curR−curL`.

`distinct` is the count of keys with `frequency>0`. Remove a key when its frequency drops to 0.

### 10.2. Safe movement

```text
while curL > L: add(a[--curL])
while curR < R: add(a[curR++])
while curL < L: remove(a[curL++])
while curR > R: remove(a[--curR])
```

**Expand before shrinking**: if starting at `[0,0)` and the first query is `[7,8)`, shrinking left first would try to remove elements never added. This sequence prevents that bug.

### 10.3. Prefix/suffix increment/decrement matters

- Expand right: `add(a[curR++])`.
- Expand left: `add(a[--curL])`.
- Shrink left: `remove(a[curL++])`.
- Shrink right: `remove(a[--curR])`.

Swapping pre- and post-increment adds or removes the wrong boundary index.

### 10.4. Do not apply directly when `UPDATE`s exist

Basic Mo's works only on static arrays. If `a[i]` edits interleave, add a time dimension (Mo's with modifications) and apply/undo updates, or choose another structure.

## 11. Mo's example and empty queries

Array:

`a=[4,1,4,2,1,3,2,3]`.

Queries in input order:

| ID | Range | Distinct |
|---:|---|---:|
| Q0 | `[0,8)` | 4 |
| Q1 | `[0,1)` | 1 |
| Q2 | `[1,5)` | 3 |
| Q3 | `[3,3)` | 0 |
| Q4 | `[4,8)` | 3 |
| Q5 | `[2,7)` | 4 |
| Q6 | `[7,8)` | 1 |
| Q7 | `[0,0)` | 0 |
| Q8 | `[8,8)` | 0 |
| Q9 | `[5,8)` | 2 |

Answers:

`[4,1,3,0,3,4,1,0,0,2]`.

`[3,3)`, `[0,0)`, and `[8,8)` are three distinct empty-boundary queries. If `[n,n)` attempts to access `a[n]`, the program crashes.

## 12. Java 17 — Mo's distinct and state audit after every query

Save **`MoRangeDistinctAuditDemo.java`**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public class MoRangeDistinctAuditDemo {
    record Query(int l, int r, int id) {}

    static final class Window {
        final Map<Integer, Integer> freq = new HashMap<>();
        int distinct = 0, total = 0;

        void add(int x) {
            int count = freq.getOrDefault(x, 0);
            if (count == 0) distinct++;
            freq.put(x, count + 1);
            total++;
        }
        void remove(int x) {
            Integer count = freq.get(x);
            if (count == null || count <= 0)
                throw new AssertionError("Removed absent value");
            if (count == 1) {
                freq.remove(x);
                distinct--;
            } else {
                freq.put(x, count - 1);
            }
            total--;
        }
        void audit(int l, int r) {
            if (total != r - l || distinct != freq.size())
                throw new AssertionError("Wrong window state");
            for (int count : freq.values())
                if (count <= 0) throw new AssertionError("Bad frequency");
        }
    }

    static int[] solve(int[] a, int[][] ranges) {
        if (a == null || ranges == null)
            throw new IllegalArgumentException("Null");
        int n = a.length;
        List<Query> qs = new ArrayList<>();
        for (int id = 0; id < ranges.length; id++) {
            int[] q = ranges[id];
            if (q == null || q.length != 2
                    || q[0] < 0 || q[0] > q[1] || q[1] > n)
                throw new IllegalArgumentException("Invalid range");
            qs.add(new Query(q[0], q[1], id));
        }
        final int block = Math.max(1, (int) Math.sqrt(Math.max(1, n)));
        qs.sort((x, y) -> {
            int bx = x.l() / block, by = y.l() / block;
            if (bx != by) return Integer.compare(bx, by);
            int cmp = (bx & 1) == 0
                    ? Integer.compare(x.r(), y.r())
                    : Integer.compare(y.r(), x.r());
            return cmp != 0 ? cmp : Integer.compare(x.id(), y.id());
        });

        Window window = new Window();
        int left = 0, right = 0;
        int[] ans = new int[ranges.length];

        for (Query q : qs) {
            while (left > q.l()) window.add(a[--left]);
            while (right < q.r()) window.add(a[right++]);
            while (left < q.l()) window.remove(a[left++]);
            while (right > q.r()) window.remove(a[--right]);

            if (left != q.l() || right != q.r())
                throw new AssertionError("Wrong window bounds");
            window.audit(left, right);
            ans[q.id()] = window.distinct;
        }
        return ans;
    }

    static int[] slow(int[] a, int[][] ranges) {
        int[] ans = new int[ranges.length];
        for (int id = 0; id < ranges.length; id++) {
            Set<Integer> values = new HashSet<>();
            for (int i = ranges[id][0]; i < ranges[id][1]; i++)
                values.add(a[i]);
            ans[id] = values.size();
        }
        return ans;
    }

    public static void main(String[] args) {
        int[] a = {4, 1, 4, 2, 1, 3, 2, 3};
        int[][] ranges = {
            {0, 8}, {0, 1}, {1, 5}, {3, 3}, {4, 8},
            {2, 7}, {7, 8}, {0, 0}, {8, 8}, {5, 8}
        };
        int[] ans = solve(a, ranges);
        System.out.println("distinct=" + Arrays.toString(ans));
        for (int id = 0; id < ans.length; id++)
            System.out.printf("Q%d [%d,%d) -> %d%n",
                    id, ranges[id][0], ranges[id][1], ans[id]);
        System.out.println("Mo oracle match="
                + Arrays.equals(ans, slow(a, ranges)));

        boolean rejected = false;
        try {
            solve(a, new int[][] {{7, 9}});
        } catch (IllegalArgumentException ex) {
            rejected = true;
        }
        System.out.println("invalid query rejected=" + rejected);
    }
}
```

Compile/run:

```bash
javac -encoding UTF-8 MoRangeDistinctAuditDemo.java
java MoRangeDistinctAuditDemo
```

Stdout:

```text
distinct=[4, 1, 3, 0, 3, 4, 1, 0, 0, 2]
Q0 [0,8) -> 4
Q1 [0,1) -> 1
Q2 [1,5) -> 3
Q3 [3,3) -> 0
Q4 [4,8) -> 3
Q5 [2,7) -> 4
Q6 [7,8) -> 1
Q7 [0,0) -> 0
Q8 [8,8) -> 0
Q9 [5,8) -> 2
Mo oracle match=true
invalid query rejected=true
```

**Invariant before `answer[id]`:** `left=q.l`, `right=q.r`, `sum(freq)=right−left`, and all counts are positive. The `HashSet(a[L:R])` oracle checks every answer by ID.

Sort takes `O(qlogq)`, add/remove operations under standard block ordering total roughly `O((n+q)√n)` for typical `n` and `q`. Frequency updates are expected `O(1)` with HashMap; `O(nq)` oracle is test-only.

## 13. Edge lifetimes on the time axis

Offline dynamic connectivity uses operations:

- `+ (u,v)`: add edge.
- `- (u,v)`: remove edge.
- `? (u,v)`: query connectivity.

Choose time `t` as **operation index**, each `t` holding one operation. State at `t` is defined as the state **after operation `t` completes**.

An edge `ADD`ed at `a` and `REMOVE`d at `b` lives on:

`[a,b)`.

- Active starting at `a`.
- No longer active at `b` after `REMOVE`.
- If never removed, ends at `T` (operation count): `[a,T)`.

At a `QUERY` at index `t`, all updates with index `< t` are in effect. When logs contain multiple events with the same physical timestamp, define secondary ordering before assigning indices.

### 13.1. Time boundary errors

Using `[a,b]` leaves deleted edges present at leaf `b`. Using `[a+1,b)` drops state immediately after `ADD`. Exact intervals follow directly from "state after event" semantics.

## 14. Time segment tree and rollback DSU

Standard DSU supports union without direct edge deletion. Given offline input:

1. Pair each `ADD` with its `REMOVE` to create lifetimes.
2. Partition each lifetime across O(logT) nodes of segment tree `[0,T)`.
3. DFS: upon entering a node, union edges stored at that node.
4. At leaf `t`, answer `QUERY` from the current DSU.
5. On exit, **roll back** to the snapshot taken before the node's unions.

**Proof:** An edge is active at `t` iff the `root→leaf t` path hits exactly one partition node holding that edge. DSU at the leaf unites the exact active edges. Rollback clears all unions exclusive to prior branches.

### 14.1. Why disable path compression?

Union-by-size rollback DSU records:

- Attached child root.
- Receiving root.
- Old size of receiving root.

LIFO rollback restores child parent and old size. If `find` path-compresses intermediate parents without logging them, rollback cannot undo them completely. Union-by-size without compression still keeps tree height `O(logn)`.

### 14.2. Demo domain

- Simple undirected graph; each active edge has at most one copy.
- `(u,v)` and `(v,u)` are the same edge.
- Duplicate `ADD`, unmatched `REMOVE`, and self-loop updates are rejected.
- `QUERY (u,u)` is valid and always `true`.
- For multigraphs, edge IDs or reference counting are required; do not apply the single-edge model directly.

## 15. Example with 21 operations and 12 queries

| `t` | Operation | `QUERY` result |
|---:|---|---|
| 0 | `+ (0,1)` | |
| 1 | `? (0,1)` | `true` |
| 2 | `? (0,2)` | `false` |
| 3 | `+ (1,2)` | |
| 4 | `? (0,2)` | `true` |
| 5 | `+ (3,4)` | |
| 6 | `? (0,4)` | `false` |
| 7 | `− (0,1)` | |
| 8 | `? (0,2)` | `false` |
| 9 | `+ (2,3)` | |
| 10 | `? (1,4)` | `true` |
| 11 | `− (1,2)` | |
| 12 | `? (1,4)` | `false` |
| 13 | `? (2,4)` | `true` |
| 14 | `− (3,4)` | |
| 15 | `? (2,4)` | `false` |
| 16 | `+ (0,4)` | |
| 17 | `? (0,4)` | `true` |
| 18 | `− (0,4)` | |
| 19 | `? (0,4)` | `false` |
| 20 | `? (0,0)` | `true` |

Key boundaries to follow:

- `t=10`: `1–2–3–4` forms connectivity.
- `t=12`: `1–2` removed, so 1 does not reach 4.
- `t=13`: 2 still reaches 4 via `2–3–4`.
- `t=15`: `3–4` removed, so 2 does not reach 4.
- `t=20`: vertex 0 is self-connected by a zero-length path.

## 16. Java 17 — dynamic connectivity and rollback

Save **`OfflineDynamicConnectivityAuditDemo.java`**:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public class OfflineDynamicConnectivityAuditDemo {
    record Op(char kind, int u, int v) {}
    record Edge(int u, int v) {
        static Edge of(int a, int b) {
            return a < b ? new Edge(a, b) : new Edge(b, a);
        }
    }
    record Change(int child, int root, int oldSize) {}

    static final class Dsu {
        final int[] parent, size;
        final ArrayDeque<Change> history = new ArrayDeque<>();
        Dsu(int n) {
            parent = new int[n];
            size = new int[n];
            for (int i = 0; i < n; i++) {
                parent[i] = i;
                size[i] = 1;
            }
        }
        int find(int x) {
            while (parent[x] != x) x = parent[x];
            return x;
        }
        void unite(int u, int v) {
            int a = find(u), b = find(v);
            if (a == b) return;
            if (size[a] < size[b]) {
                int temp = a; a = b; b = temp;
            }
            history.push(new Change(b, a, size[a]));
            parent[b] = a;
            size[a] += size[b];
        }
        int snapshot() { return history.size(); }
        void rollback(int mark) {
            while (history.size() > mark) {
                Change c = history.pop();
                parent[c.child()] = c.child();
                size[c.root()] = c.oldSize();
            }
        }
        boolean connected(int u, int v) {
            return find(u) == find(v);
        }
    }

    static void addInterval(List<Edge>[] tree, int node,
                            int l, int r, int ql, int qr, Edge edge) {
        if (qr <= l || r <= ql) return;
        if (ql <= l && r <= qr) {
            tree[node].add(edge);
            return;
        }
        int m = l + (r - l) / 2;
        addInterval(tree, node * 2, l, m, ql, qr, edge);
        addInterval(tree, node * 2 + 1, m, r, ql, qr, edge);
    }

    static void dfs(List<Edge>[] tree, int node, int l, int r,
                    Op[] ops, Dsu dsu, boolean[] answer) {
        int mark = dsu.snapshot();
        for (Edge edge : tree[node])
            dsu.unite(edge.u(), edge.v());

        if (r - l == 1) {
            Op op = ops[l];
            if (op.kind() == '?')
                answer[l] = dsu.connected(op.u(), op.v());
        } else {
            int m = l + (r - l) / 2;
            dfs(tree, node * 2, l, m, ops, dsu, answer);
            dfs(tree, node * 2 + 1, m, r, ops, dsu, answer);
        }
        dsu.rollback(mark);
    }

    static boolean[] solve(int n, Op[] ops) {
        if (n < 0 || ops == null)
            throw new IllegalArgumentException("Invalid");
        int T = ops.length;
        @SuppressWarnings("unchecked")
        List<Edge>[] tree = (List<Edge>[]) new List[
                4 * Math.max(1, T)];
        for (int i = 0; i < tree.length; i++)
            tree[i] = new ArrayList<>();

        Map<Edge, Integer> opened = new HashMap<>();
        for (int t = 0; t < T; t++) {
            Op op = ops[t];
            if (op == null || op.u() < 0 || op.v() < 0
                    || op.u() >= n || op.v() >= n
                    || "+-?".indexOf(op.kind()) < 0)
                throw new IllegalArgumentException("Bad operation");
            if (op.kind() == '?') continue;
            if (op.u() == op.v())
                throw new IllegalArgumentException("Self-loop update");
            Edge edge = Edge.of(op.u(), op.v());

            if (op.kind() == '+') {
                if (opened.putIfAbsent(edge, t) != null)
                    throw new IllegalArgumentException("Duplicate add");
            } else {
                Integer start = opened.remove(edge);
                if (start == null)
                    throw new IllegalArgumentException("Unmatched remove");
                addInterval(tree, 1, 0, T, start, t, edge);
            }
        }
        for (Map.Entry<Edge, Integer> e : opened.entrySet())
            addInterval(tree, 1, 0, T,
                    e.getValue(), T, e.getKey());

        boolean[] answer = new boolean[T];
        if (T > 0) dfs(tree, 1, 0, T, ops, new Dsu(n), answer);
        return answer;
    }

    // Test oracle: active edge set plus BFS per query.
    static boolean reachable(int n, Set<Edge> edges, int src, int dst) {
        boolean[] seen = new boolean[n];
        ArrayDeque<Integer> q = new ArrayDeque<>();
        seen[src] = true;
        q.add(src);
        while (!q.isEmpty()) {
            int current = q.remove();
            if (current == dst) return true;
            for (Edge e : edges) {
                int next = -1;
                if (e.u() == current) next = e.v();
                else if (e.v() == current) next = e.u();
                if (next >= 0 && !seen[next]) {
                    seen[next] = true;
                    q.add(next);
                }
            }
        }
        return false;
    }

    static boolean[] slow(int n, Op[] ops) {
        Set<Edge> active = new HashSet<>();
        boolean[] answer = new boolean[ops.length];
        for (int t = 0; t < ops.length; t++) {
            Op op = ops[t];
            Edge edge = Edge.of(op.u(), op.v());
            if (op.kind() == '+') active.add(edge);
            else if (op.kind() == '-') active.remove(edge);
            else answer[t] = reachable(n, active, op.u(), op.v());
        }
        return answer;
    }

    public static void main(String[] args) {
        Op[] ops = {
            new Op('+', 0, 1), new Op('?', 0, 1),
            new Op('?', 0, 2), new Op('+', 1, 2),
            new Op('?', 0, 2), new Op('+', 3, 4),
            new Op('?', 0, 4), new Op('-', 0, 1),
            new Op('?', 0, 2), new Op('+', 2, 3),
            new Op('?', 1, 4), new Op('-', 1, 2),
            new Op('?', 1, 4), new Op('?', 2, 4),
            new Op('-', 3, 4), new Op('?', 2, 4),
            new Op('+', 0, 4), new Op('?', 0, 4),
            new Op('-', 0, 4), new Op('?', 0, 4),
            new Op('?', 0, 0)
        };
        boolean[] ans = solve(5, ops);
        for (int t = 0; t < ops.length; t++) {
            Op op = ops[t];
            if (op.kind() == '?')
                System.out.printf("Q t=%d (%d,%d) -> %s%n",
                        t, op.u(), op.v(), ans[t]);
        }
        System.out.println("rollback oracle match="
                + Arrays.equals(ans, slow(5, ops)));

        boolean rejected = false;
        try {
            solve(3, new Op[] {new Op('-', 0, 1)});
        } catch (IllegalArgumentException ex) {
            rejected = true;
        }
        System.out.println("unmatched remove rejected=" + rejected);
    }
}
```

Compile/run:

```bash
javac -encoding UTF-8 OfflineDynamicConnectivityAuditDemo.java
java OfflineDynamicConnectivityAuditDemo
```

Stdout:

```text
Q t=1 (0,1) -> true
Q t=2 (0,2) -> false
Q t=4 (0,2) -> true
Q t=6 (0,4) -> false
Q t=8 (0,2) -> false
Q t=10 (1,4) -> true
Q t=12 (1,4) -> false
Q t=13 (2,4) -> true
Q t=15 (2,4) -> false
Q t=17 (0,4) -> true
Q t=19 (0,4) -> false
Q t=20 (0,0) -> true
rollback oracle match=true
unmatched remove rejected=true
```

**Invariant:** At every leaf `t`, DFS applies precisely the edges whose lifetimes cover `t`. Rolling back to the snapshot before exiting a node ensures no unions from another branch leak into a new version.

Total edges stored in the tree are `O(ElogT)` for `E` valid `ADD`s. Union-by-size DSU without path compression has `find` in `O(logn)`. The overall bound can be stated as `O((T+ElogT)logn)` under expected O(1) map hashing, with `O(T+ElogT+n)` memory. The BFS oracle is test-only.

## 17. Multiple events at the same timestamp

One physical timestamp can contain multiple `UPDATE`s and `QUERY`s. Example:

```text
time=10 REMOVE edge(1,2)
time=10 ADD edge(2,3)
time=10 QUERY connected(1,3)
```

If the contract states `QUERY` sees **after all changes** at timestamp 10, both updates must run before `QUERY`. If it specifies the state immediately before timestamp 10, `QUERY` must run first. If it specifies preserving log arrival order, keep that exact order.

**No single tie-breaking comparator fits every problem.** Define the semantics first before assigning time ranks/indices.

## 18. Prefix sum differs from difference array

Prefix sum for range sums:

`prefix[0]=0; prefix[i+1]=prefix[i]+a[i]`.

Hence:

`sum([L,R))=prefix[R]−prefix[L]`.

Example `a=[2,5,7,1]`, `prefix=[0,2,7,14,15]`. Sum `[1,3)` is `14−2=12`.

Difference array for range adds:

`diff[L]+=d; diff[R]-=d`.

After taking the prefix of `diff`, you get **per-element net increments**, not the final data array if a base array `a` exists.

On timelines with interleaved `UPDATE`/`QUERY`, rebuilding prefix-of-diff from scratch after each query takes `O(nq)`. The Fenwick tree in Section 9 maintains prefix deltas efficiently after offline coordinate compression.

## 19. Independent QA and metamorphic testing

Oracles must be independent of the main algorithm:

| Algorithm | Oracle | Verification |
|---|---|---|
| Sweep | Scan all intervals checking `L≤x<R` | Every `answer[id]` |
| Timeline Fenwick | Scan `UPDATE`s `j<t` covering `x` | Every `query(t,x)` |
| Mo's distinct | `HashSet` over `a[L:R]` | Every original ID |
| Rollback DSU | Replay active edges, BFS per `QUERY` | Every time `t` |

Critical test cases:

- Coordinates at `L, R, L−1, R+1`.
- Empty ranges; `[n,n)`; whole array `[0,n)`.
- Two adjacent intervals sharing an endpoint.
- Negative coordinates, negative weights, multiple queries at identical `x`.
- Queries at identical `x` before and after updates.
- Mo's starting at `[0,0)` and jumping to `[n−1,n)`.
- Multiple `ADD`/`REMOVE` cycles on the same edge without duplicate active edges.
- Connectivity query right after `REMOVE`; query `(u,u)`.

### 19.1. Metamorphic tests

Transformations that should leave answers unchanged (within valid domains):

1. Permute static `QUERY` order while tracking `originalId`.
2. Split `[L,R)` into `[L,M)` and `[M,R)` with the same weight.
3. Add an empty interval.
4. Shift all coordinates uniformly by `c` if no overflow.
5. Permute value labels bijectively in Mo's.
6. Permute vertex labels consistently in dynamic connectivity.
7. Insert an `ADD`/`REMOVE` pair with no `QUERY` in between.
8. Vary Mo's block size within valid bounds.

### 19.2. Tests must check per-query answers

Comparing only the **set** of answers is insufficient: swapping `Q0` and `Q1` preserves the set yet breaks correctness. Compare `answer[id]`, `answer[t]`, or `(queryId,result)` pairs.

### 19.3. Tests do not replace theorems

Randomized test suites catch implementation bugs. General guarantees come from invariants: accurate event ordering, telescoping deltas, accurate Mo's windows, and canonical intervals + clean rollback. Never infer from 8,200 passing cases that every input works without a proof.

## 20. Common implementation mistakes

1. Confusing `[L,R]` with `[L,R)`; overcounting point `R`.
2. Treating `[L,L)` as a single-element range.
3. Allowing `R=n` yet accessing `a[n]`.
4. Computing `R+1` in `int` and overflowing.
5. In sweep, running `QUERY` before `END`.
6. In sweep, running `QUERY` before `START`.
7. Not filtering empty intervals before creating events.
8. Writing comparators using `int` coordinate subtraction.
9. Sorting queries and printing in processing order without keeping `originalId`.
10. Compressing to ranks and using rank difference as true coordinate length.
11. Forgetting to include `QUERY`'s `x` in the compressed coordinate set.
12. Omitting `+1` when converting `rank0` to 1-based Fenwick.
13. Prefix query at `x=R` missing the ending delta at `R`.
14. Applying future `UPDATE`s before past `QUERY`s.
15. Grouping all `QUERY`s at equal `x` regardless of differing times.
16. Failing to skip empty range updates.
17. Shrinking Mo's window before expanding, removing absent values.
18. Misusing `++R` vs. `R++` in Mo's moves.
19. Keeping `frequency=0` entries in the map and miscounting `distinct`.
20. Letting frequency go negative without asserting.
21. Mo's window having the right count yet mismatched endpoints.
22. Applying static Mo's to arrays with updates lacking a time dimension.
23. Forgetting to write `answer[q.id]`.
24. Trying to delete edges with plain DSU.
25. Using `[add,remove]` instead of `[add,remove)`.
26. Using `[add+1,remove)` and missing the state right after `ADD`.
27. Not normalizing `(u,v)` and `(v,u)`.
28. Allowing duplicate `ADD`s without specifying multigraph semantics.
29. Allowing unmatched `REMOVE`s.
30. Path compression mutating parents that aren't rolled back.
31. Forgetting `snapshot` before a node's unions.
32. Forgetting `rollback` after finishing the left branch.
33. Adding an edge to every overlapping node instead of canonical covering nodes.
34. Returning `connected(u,u)=false` on an empty graph.
35. Not handling `n=0`/`T=0`.
36. Guessing same-timestamp event order arbitrarily.
37. Comparing only the multiset of answers, ignoring ID/time.
38. Letting weight/delta sums overflow while trusting results.
39. Leaving the `O(T²)` oracle inside production code while claiming fast complexity.
40. Testing only final state rather than checking after every `QUERY`.
41. Confusing physical timestamps with operation indices.
42. Changing a comparator in ways that alter problem semantics.
43. Trusting random tests instead of proving invariants.
44. Failing to specify whether `QUERY` sees before or after same-timestamp updates.

## 21. Exercises with answers

### Exercise 1 — Half-open
Which indices does `[2,5)` contain? **Answer:** 2, 3, 4.

### Exercise 2 — Length
Length of `[2,5)`? **Answer:** 3.

### Exercise 3 — Empty
How many elements does `[4,4)` contain? **Answer:** 0.

### Exercise 4 — End boundary
With `n=8`, is `[8,8)` valid? **Answer:** Yes, empty.

### Exercise 5 — Closed to half-open
What does integer `[2,5]` convert to? **Answer:** `[2,6)`.

### Exercise 6 — Overflow
With `R=MAX_INT`, is `R+1` safe in `int`? **Answer:** No, use `long`.

### Exercise 7 — Exact `R`
Does `[0,3)` contain `x=3`? **Answer:** No.

### Exercise 8 — Two intervals
Do `[0,3)` and `[3,6)` share any element? **Answer:** No.

### Exercise 9 — Tie order
What does `QUERY` at `x=3` run after? **Answer:** `END` and `START` at `x=3` per contract.

### Exercise 10 — Empty interval
Does `[3,3)` with weight 100 affect `x=3`? **Answer:** No.

### Exercise 11 — Sweep example
Across the four sample intervals, what is the query at `x=3`? **Answer:** 1.

### Exercise 12 — Sweep boundary
In the sample, what is the query at `x=5`? **Answer:** −1.

### Exercise 13 — Output order
Can queries be printed in sorted order? **Answer:** No, if the contract requires input order.

### Exercise 14 — Compression
How many ranks do `[-2,0,3,5]` compress into? **Answer:** 4.

### Exercise 15 — Rank vs. distance
Does `rank(5)−rank(3)=1` mean real coordinates are 1 apart? **Answer:** No, real distance is 2.

### Exercise 16 — Diff
What deltas does `ADD [0,3) +7` create? **Answer:** `+7` at 0, `−7` at 3.

### Exercise 17 — Prefix query
Must a point query at `x=R` include the `END` delta at `R`? **Answer:** Yes.

### Exercise 18 — Timeline
After `UPDATE [−2,3) +5`, what is query `x=3`? **Answer:** 0.

### Exercise 19 — Same `x`, different times
In the sample, what are `x=3` at `t=2` and `t=6`? **Answer:** 0 and −2.

### Exercise 20 — Future update
Does `UPDATE` at `t=10` affect `QUERY` at `t=7`? **Answer:** No.

### Exercise 21 — Mo's empty
What is distinct of `[3,3)`? **Answer:** 0.

### Exercise 22 — Mo's full
In `[4,1,4,2,1,3,2,3]`, what is distinct of `[0,8)`? **Answer:** 4.

### Exercise 23 — Mo's `[2,7)`
What is distinct? **Answer:** 4.

### Exercise 24 — Mo's end
What is distinct of `[8,8)` for `n=8`? **Answer:** 0.

### Exercise 25 — Frequency
What does the sum of counts in Mo's equal? **Answer:** `curR−curL`.

### Exercise 26 — Remove
Frequency drops from 1 to 0? **Answer:** Remove key, decrement `distinct`.

### Exercise 27 — Mo's ID
After sorting queries, where are answers stored? **Answer:** `answer[originalId]`.

### Exercise 28 — Mo's with updates
Can plain static Mo's be used? **Answer:** No.

### Exercise 29 — Edge lifetime
`ADD t=3`, `REMOVE t=9`: active interval? **Answer:** `[3,9)`.

### Exercise 30 — After `REMOVE`
At `t=9`, is the edge still present? **Answer:** No.

### Exercise 31 — Rollback
Why disable path compression? **Answer:** Parent changes would have to be logged to roll back accurately.

### Exercise 32 — Snapshot
After a DFS node, where do we roll back to? **Answer:** The mark saved before that node's unions.

### Exercise 33 — Undirected
Are `(2,5)` and `(5,2)` one edge or two? **Answer:** One.

### Exercise 34 — Self-connectivity
What is `connected(4,4)` on an empty graph? **Answer:** `true`.

### Exercise 35 — Connectivity `t=10`
At `t=10`, `connected(1,4)`? **Answer:** `true`.

### Exercise 36 — Connectivity `t=12`
At `t=12`, `connected(1,4)`? **Answer:** `false`.

### Exercise 37 — Prefix sum
`a=[2,5,7,1]`, sum `[1,3)`? **Answer:** 12.

### Exercise 38 — Comparator
Why use `Integer.compare` instead of subtraction? **Answer:** Avoids overflow.

### Exercise 39 — Query after same timestamp
Is there a universal default order for `QUERY` and `UPDATE` at the same timestamp? **Answer:** No; it depends on the specification.

### Exercise 40 — Oracle
Why run BFS per DSU query? **Answer:** To independently verify the active edge set at that exact point in time.

## 22. QA checklist before concluding correctness

1. Are closed/half-open ranges explicitly stated?
2. Are 0-based/1-based conventions explicitly stated?
3. Is `[L,L)` handled?
4. Is `R=n` permitted without accessing `a[n]`?
5. Is `L≤R` validated?
6. Is `R+1` overflow prevented?
7. Are `x=L` and `x=R` tested?
8. Are `L−1`/`R+1` tested?
9. Is query visibility before/after updates specified?
10. Is `END`/`START`/`QUERY` phase ordering set?
11. Are empty-interval events skipped?
12. Do comparators avoid subtraction overflow?
13. Is `originalId` preserved?
14. Is output returned by `originalId`?
15. Does sweep `active` match the oracle?
16. Are adjacent intervals sharing an endpoint tested?
17. Are negative and zero weights tested?
18. Does coordinate compression sort and deduplicate?
19. Are query coordinates included when needed?
20. Do you avoid treating rank difference as true length?
21. Is Fenwick 1-based internally?
22. Does `ADD` put `+delta` at `L` and `−delta` at `R`?
23. Does prefix query use inclusive rank?
24. Is an empty update a no-op?
25. Does timeline replay follow exact operation order?
26. Is the same `x` tested at two different times?
27. Is there an independent timeline oracle?
28. Does Mo's window use `[L,R)`?
29. Does Mo's expand before shrinking?
30. Does Mo's reject negative frequencies?
31. Does Mo's delete keys hitting count 0?
32. Does Mo's test `[0,0)` and `[n,n)`?
33. Does Mo's keep `originalId` after sorting?
34. Is there a `HashSet` oracle?
35. Do you avoid static Mo's when updates exist?
36. Are undirected edges normalized?
37. Are `ADD`/`REMOVE` validated?
38. Are edges active on `[add,remove)`?
39. Do unremoved edges close at `T`?
40. Does the time tree insert into canonical nodes?
41. Does rollback DSU disable path compression?
42. Are `snapshot` and `rollback` called per node?
43. Are queries right after `ADD`/`REMOVE` tested?
44. Is `connected(u,u)` tested?
45. Are connect–disconnect–reconnect cycles tested?
46. Is there a per-query BFS oracle?
47. Are empty inputs handled?
48. Are weight/delta overflows checked?
49. Are physical timestamps distinguished from operation indices?
50. Is the oracle separated from the fast algorithm?
51. Are queries verified individually by ID/time?
52. Are invariants proven rather than trusting tests alone?

**Conclusion:** Correctness of offline queries rests on **the exact element set `[L,R)`**, **exact event phases**, and **exact data version at every query**. Sweep, Fenwick, Mo's, and rollback DSU are four ways of reconstructing state; all four demand crisp boundary contracts, original IDs, and independent oracle checks right at boundaries or after updates/deletions.
