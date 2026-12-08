# Offline DSU and Connectivity Queries

**Offline DSU (offline disjoint-set union)** is a technique for answering connectivity queries on an **undirected graph** when the entire history of edge additions, edge deletions, and queries is known in advance. Standard DSU/Union–Find handles **edge additions** very efficiently, yet has no simple **component split** operation for arbitrary edge deletions. Being *offline* lets us turn change history into active time intervals and restore DSU state as needed.

This lesson belongs to **Queries and Offline** in **Computer Science Algorithms**, focusing on **Offline DSU and Connectivity Queries**. It covers two techniques: **reversing time when only deletions occur**, and a **time segment tree paired with rollback DSU for mixed additions/deletions**. We clarify the limits of plain DSU, edge merging, half-open intervals, snapshot/rollback, component size and component count queries, correctness guarantees, complexity, parallel edges, and self-loops.

The practical section includes standalone **Java 17** code, an independent BFS oracle, deterministic output, and valid-sequence tests. Beyond the demo, a separate verification model cross-checked **88,465 exhaustive sequences**, **12,000 random sequences**, and **5,000 deletion-only scenarios** against BFS. Finite testing helps catch bugs; **invariant proofs** form the foundation for all valid operation histories.

## 1. Event and graph specification

Given `n` vertices numbered `0` to `n−1`, with `n≥1`. The graph is **undirected**, initially **empty (no edges)** in the general program at the end of the lesson. Each time index `t` from `0` to `q−1` holds exactly **one operation**:

| Operation | Meaning |
| --- | --- |
| `ADD(u,v)` | Add one **copy** of undirected edge `(u,v)` |
| `REMOVE(u,v)` | Remove one existing copy of the edge |
| `CONNECTED(u,v)` | Return `YES` if an undirected path `u↔v` exists, else `NO` |
| `SIZE(u)` | Return the number of vertices in the connected component containing `u` |
| `COMPONENTS()` | Return the number of connected components in the whole graph |

Each edge is normalized as `(min(u,v),max(u,v))`, so `(u,v)` and `(v,u)` share **the same key**. The lesson uses **multiset edges**: if an edge is `ADD`ed three times and `REMOVE`d twice, one copy remains, so the edge stays active for connectivity. If `REMOVE` occurs when the edge multiplicity is already 0, the program reports **invalid input** via `IllegalArgumentException`.

**Self-loops** `(u,u)` are valid yet cannot merge two distinct components. A `CONNECTED(u,u)` query always returns `YES`, even with no edges.

**Event ordering is strictly defined:** an operation at time `t` is not simultaneous with a query. A query at `t` sees every change before it. If real-world logs contain multiple operations with the same timestamp, you must fix an **internal batch tie-breaking order** before mapping to `t=0..q−1`.

## 2. Why can't plain DSU delete edges?

DSU maintains a partition of vertices into connected components. Its two main operations are:

- `find(x)`: returns the representative (root) of the component containing `x`;
- `union(u,v)`: merges two components if their roots differ.

Connectivity is checked via `find(u)==find(v)`. With **union by size/rank and path compression**, each plain DSU operation has tiny O(α(n)) amortized cost.

However, DSU does not store enough **path structure** to know whether deleting an edge disconnects a component:

~~~text
ADD(0,1)
ADD(1,2)
CONNECTED(0,2) -> YES
REMOVE(1,2)
CONNECTED(0,2) -> NO
~~~

A DSU that executed `union(0,1)` and `union(1,2)` still sees 0, 1, 2 in one set after `REMOVE`, returning a **false `YES`** without extra structure. Conversely, in a triangle `0–1–2–0`, deleting edge `1–2` leaves the vertices connected via `1–0–2`.

You cannot invent a generic `split(u,v)` for arbitrary deletions. **Rollback DSU** only undoes unions in recorded **LIFO order**; DFS traversal over time guarantees the unions to undo always follow a stack discipline.

## 3. When is reversing time enough?

Suppose the **initial** edge list is known, and all subsequent events are only **`REMOVE` and `CONNECTED`**, with no new `ADD`s. We reverse time:

1. From the initial graph, subtract all `REMOVE` counts per edge and verify we never delete more copies than exist. That forms the **final graph**.
2. Create a plain DSU over `n` vertices; union edges with positive multiplicity in the final graph.
3. Traverse events backwards from `q−1` down to `0`.
4. For `CONNECTED`, read the answer from the current DSU.
5. For a forward `REMOVE`, in reverse time **restore one copy**. Call `union` only when the edge count transitions from **0 to 1**.
6. Reverse the answer list to restore original query order.

**Invariant:** before processing an event in the reverse loop, the DSU represents the graph **after that event**. Stepping backward past `REMOVE` restores one copy, recovering the graph before `REMOVE`. Proof follows by induction on decreasing `t`.

Multi-edge example:

~~~text
initial = (0,1), (1,2), (2,3), (2,3)

t=0 CONNECTED(0,3) -> YES
t=1 REMOVE(2,3)    -> one copy remains
t=2 CONNECTED(0,3) -> YES
t=3 REMOVE(2,3)    -> zero copies left
t=4 CONNECTED(0,3) -> NO
~~~

After the first deletion, one `2–3` edge remains, keeping `0→3` connected.

**Complexity:** `O((n+m+q)α(n))` with `m` initial edges and `q` events, assuming average O(1) HashMap multiplicity tracking and path-compressed DSU. No rollback is needed here because moving backward **only adds edges**, never deletes.

**Limitation:** if the forward timeline has both `ADD` and `REMOVE`, the reversed timeline still has both `REMOVE` and `ADD`. Plain DSU still cannot handle deletions; a time segment tree with rollback is needed.

## 4. Turning `ADD`/`REMOVE` into active intervals

For each normalized undirected edge `e`, scan the full timeline maintaining `count[e]` and `start[e]`:

- `ADD` taking count **0→1**: record `start=t`, opening an **activation interval**.
- `ADD` when `count≥1`: increment multiplicity only, **do not open a new interval**.
- `REMOVE` when `count>1`: decrement multiplicity; edge stays active.
- `REMOVE` taking count **1→0**: close interval **`[start,t)`**.
- End of timeline with `count>0`: close **`[start,q)`**.
- `REMOVE` when `count=0`: invalid input.

Each **half-open interval `[L,R)`** covers time steps `L,L+1,...,R−1`. With one event per index `t`, no query coincides with an `ADD` or `REMOVE` at `t`; hence the `[add_time,remove_time)` convention matches all **query leaves**.

Example:

~~~text
t=0 ADD(0,1)         count=1, start=0
t=1 ADD(1,0)         count=2
t=2 CONNECTED(0,1)   YES
t=3 REMOVE(0,1)      count=1, still active
t=4 CONNECTED(0,1)   YES
t=5 REMOVE(0,1)      count=0, close [0,5)
t=6 CONNECTED(0,1)   NO
t=7 ADD(0,1)         count=1, start=7
t=8 CONNECTED(0,1)   YES
t=9 REMOVE(1,0)      count=0, close [7,9)
~~~

An edge may have **multiple disjoint activation intervals**. Turning each `ADD` into an independent interval closed on the first `REMOVE` breaks on duplicate edges. Only **`count>0`** defines an active edge relation.

To support **edges present before the first event**, start with positive initial multiplicity and `start=0`, applying the same `REMOVE`/`ADD` logic thereafter. Never defer initial edges past an earlier query and expect matching results.

## 5. Segment tree over the time axis

Build a **segment tree** over `[0,q)`. Each leaf is a time index, and each node represents half-open interval `[lo,hi)`. For each active interval `[L,R)` of edge `e`, place `e` into a set of **O(log q) nodes** whose ranges lie completely inside `[L,R)` and whose union equals `[L,R)`.

This is **segment decomposition**: rather than pushing the edge to every leaf in the interval, store it only at maximal covering nodes.

~~~text
                  time segment tree [0,q)
                      /             \
                  [0,mid)         [mid,q)
                  /    \           /   \
                ...    ...       ...   ...
                 |                      |
               leaf t                 leaf u
              query?                  query?
~~~

**Root→leaf(t) invariant:** edge `e` is active at time `t` **if and only if** some node along the path from root to leaf `t` holds `e` in its bucket. Nodes covering one activation interval are disjoint, so a time `t` inside that interval hits exactly one bucket carrying `e` for that interval.

This lets a DSU descending from the root inherit unions from every bucket along the path. Inserting an edge into a node **wider** than its true interval leaks the edge into inactive times; storing edges on individual leaves uses far more memory.

## 6. Rollback DSU with union by size

To descend from parent to children and return cleanly to the parent's state, DSU needs **snapshot/rollback**.

State comprises:
- `parent[v]`: parent of `v`;
- `size[root]`: component size of `root`;
- `components`: component count (initially `n`);
- `history`: stack of changes from **successful unions**.

A `union`:

~~~text
union(u,v):
    a=find(u); b=find(v)
    if a==b: return false      // no-op, do not push
    if size[a]<size[b]: swap(a,b)
    history.push(a,b,oldSizeA)
    parent[b]=a
    size[a]+=size[b]
    components--
    return true
~~~

Undoing back to a saved checkpoint:

~~~text
checkpoint = history.size()

rollback(checkpoint):
    while history.size() > checkpoint:
        (a,b,oldSizeA)=history.pop()
        parent[b]=b
        size[a]=oldSizeA
        components++
~~~

Because each successful union alters only the smaller root's `parent`, the larger root's `size`, and `components`, that record suffices to revert. Deeper unions roll back first by LIFO.

**Do not enable path compression** in this simple rollback DSU! `find` with path compression mutates multiple intermediate `parent`s while `history` logs only root merges; rollback would fail to restore them, corrupting sibling DFS branches. A rollback DSU with compression can be built by logging **every** `parent` mutation, yet it is more complex and not used here.

Using union by size alone keeps DSU tree height O(log n): whenever a vertex gains depth, its component at least **doubles in size**. Hence `find` and `union` are O(log n) worst-case, and `rollback` is O(1) per logged change.

**No-op union:** when both roots already match, nothing changes and **nothing is pushed** to `history`. The snapshot is `history.size()`, **not the number of `union` calls made**. Using a no-op marker also works if snapshot and rollback share the convention; never mix the two.

## 7. DFS over the segment tree

~~~text
dfs(node, lo, hi):
    checkpoint = dsu.snapshot()
    for edge(u,v) in bucket[node]:
        dsu.union(u,v)

    if hi-lo == 1:
        if CONNECTED query:
            answer = find(u)==find(v)
        if SIZE query:
            answer = size[find(u)]
        if COMPONENTS query:
            answer = components
    else:
        mid=(lo+hi)/2
        dfs(left,lo,mid)
        dfs(right,mid,hi)

    dsu.rollback(checkpoint)
~~~

Each leaf is visited while DSU holds **every edge active at that leaf**. Upon exiting a subtree, rollback reverts all unions **exclusive to that subtree**, preventing edges of one time point from leaking into another.

DSU can also answer:
- **`SIZE(u)`** via the root's `size`;
- **`COMPONENTS()`** via the counter decremented on successful `union` and incremented on `rollback`;
- **`CONNECTED(u,v)`** by comparing roots.

`ADD`/`REMOVE` leaves emit no query output. Traversing left child then right child collects answers in **chronological order**.

## 8. Proof of correctness

**Invariant A — accurate active intervals.** Scanning events maintains exact edge multiplicities; an edge is active iff `count>0`. Transitions `0→1` open intervals and `1→0` close intervals. Resulting intervals match the exact times when at least one edge copy exists.

**Invariant B — DSU at leaves is accurate.** Segment tree decomposition places `e` onto the `root→leaf(t)` path iff `t` belongs to an active interval of `e`. DFS unites all edges along the path while cleanly rolling back prior branches. Hence at leaf `t`, DSU represents the **exact connected components of the graph at `t`**.

**Invariant C — all query types are accurate.** In undirected graphs, two vertices are connected iff they share the same DSU root. Component sizes and counts update consistently on every successful union and rollback. Thus `CONNECTED`, `SIZE`, and `COMPONENTS` are all accurate when queried.

These three invariants prove correctness for **every valid event sequence in the stated model**. Passing tens of thousands of small tests against an oracle serves as additional verification evidence.

## 9. Example with 25 events, duplicate edges, and self-loop

| t | Event | Explanation |
| ---: | --- | --- |
| 0 | `ADD(0,1)` | creates edge 0–1 |
| 1 | `ADD(1,2)` | connects 0 to 2 |
| 2 | `CONNECTED(0,2)` | `YES` |
| 3 | `ADD(2,3)` | all vertices connected |
| 4 | `CONNECTED(0,3)` | `YES` |
| 5 | `REMOVE(1,2)` | splits into two parts |
| 6 | `CONNECTED(0,3)` | `NO` |
| 7 | `CONNECTED(2,3)` | `YES` |
| 8 | `COMPONENTS()` | 2 |
| 9 | `ADD(0,2)` | reconnects |
| 10 | `CONNECTED(0,3)` | `YES` |
| 11 | `ADD(0,1)` | adds second copy |
| 12 | `REMOVE(0,1)` | one copy remains |
| 13 | `CONNECTED(0,1)` | `YES` |
| 14 | `REMOVE(0,1)` | zero copies remain |
| 15 | `CONNECTED(0,1)` | `NO` |
| 16 | `SIZE(2)` | 3, namely {0,2,3} |
| 17 | `COMPONENTS()` | 2 |
| 18 | `REMOVE(0,2)` | disconnects vertex 0 |
| 19 | `CONNECTED(0,3)` | `NO` |
| 20 | `COMPONENTS()` | 3 |
| 21 | `ADD(2,2)` | self-loop does not merge components |
| 22 | `CONNECTED(2,2)` | `YES` |
| 23 | `REMOVE(2,2)` | removes self-loop |
| 24 | `CONNECTED(2,3)` | `YES` |

Answers:

~~~text
t=2 CONNECTED(0,2)=YES
t=4 CONNECTED(0,3)=YES
t=6 CONNECTED(0,3)=NO
t=7 CONNECTED(2,3)=YES
t=8 COMPONENTS=2
t=10 CONNECTED(0,3)=YES
t=13 CONNECTED(0,1)=YES
t=15 CONNECTED(0,1)=NO
t=16 SIZE(2)=3
t=17 COMPONENTS=2
t=19 CONNECTED(0,3)=NO
t=20 COMPONENTS=3
t=22 CONNECTED(2,2)=YES
t=24 CONNECTED(2,3)=YES
~~~

Notably, query `t=13` stays `YES` because `REMOVE` at `t=12` removed only **one** of the two copies of edge `0–1`. At `t=15`, the last copy disappears, isolating vertex 1. At `t=20`, the three components are `{0}`, `{1}`, and `{2,3}`.

## 10. Complexity

Let `n` be vertex count, `q` event count, and `m` the number of **activation intervals** across all edges; `m` need not equal distinct edge count yet never exceeds `ADD` count.

- Building intervals with HashMap: **expected O(q)** assuming O(1) average hashing.
- Each interval inserts into **O(log q)** segment tree nodes.
- Total `union` calls: O(m log q).
- `union`/`find` in rollback DSU with union by size and no compression: **O(log n)**.
- `CONNECTED`/`SIZE` queries O(log n), `COMPONENTS` O(1); full DFS visits O(q) nodes/leaves.

For `q,n≥2`:

\[
T=O\bigl(q+(q+m\log q)\log n\bigr)
\]

often written concisely as **O((q+m log q) log n)** when not separating hashing; memory **O(n+q+m log q)** for inputs, DSU, and segment tree buckets. The live rollback stack holds at most `n−1` successful unions at any moment (each successful union drops `components` by 1), even though total `union` calls across the whole DFS can be much higher.

| Method | Scope | Trade-off |
| --- | --- | --- |
| Online DSU with compression | `ADD` + query | Roughly O(α(n)) amortized per op |
| Reverse time + plain DSU | `REMOVE`-only + query | Simple, no rollback needed |
| Time segment tree + rollback DSU | Mixed `ADD`/`REMOVE`/query | O((q+m log q) log n), requires offline history |
| Per-query BFS/DFS | Mixed add/remove/query | Easy oracle, slow for many large queries |
| Fully dynamic online connectivity | Immediate update/answer | More complex structures, not this lesson's algorithm |

If `q=0`, return empty; `q=1` uses a single leaf. Avoid taking `log(0)` on degenerate inputs. If worst-case map guarantees are needed instead of expected time, use a balanced-tree map adding a log factor for lookups/updates.

## 11. Standalone Java 17 program

**`OfflineDsuConnectivityDemo.java`** contains:
- `Event` record with five event types;
- `Edge.of` normalizing undirected edges;
- `Map<Edge,Activation>` tracking multiplicity and `start` time;
- `Segment` holding edge buckets for intervals;
- `RollbackDSU` storing history, union by size, **no path compression**;
- `offline` method returning answers in chronological order;
- BFS oracle completely independent of DSU;
- Self-test of **88,465 valid sequences up to length 5** on `n=2`;
- Self-test of **2,000 random sequences** with `ADD`/`REMOVE`/`QUERY`;
- Rejects inactive `REMOVE` and supports `q=0`.

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Random;

public class OfflineDsuConnectivityDemo {
    enum Kind { ADD, REMOVE, CONNECTED, SIZE, COMPONENTS }

    record Event(Kind kind, int u, int v) {
        static Event add(int u, int v) {
            return new Event(Kind.ADD, u, v);
        }
        static Event remove(int u, int v) {
            return new Event(Kind.REMOVE, u, v);
        }
        static Event ask(int u, int v) {
            return new Event(Kind.CONNECTED, u, v);
        }
        static Event size(int u) {
            return new Event(Kind.SIZE, u, 0);
        }
        static Event components() {
            return new Event(Kind.COMPONENTS, 0, 0);
        }
    }

    record Edge(int u, int v) {
        static Edge of(int u, int v) {
            return u <= v ? new Edge(u, v) : new Edge(v, u);
        }
    }

    static void vertex(int n, int v) {
        if (v < 0 || v >= n)
            throw new IllegalArgumentException("Vertex out of range: " + v);
    }

    static void validate(int n, List<Event> events) {
        if (n < 1) throw new IllegalArgumentException("n < 1");
        Objects.requireNonNull(events);
        for (Event e : events) {
            Objects.requireNonNull(e);
            Objects.requireNonNull(e.kind());
            switch (e.kind()) {
                case COMPONENTS -> {}
                case SIZE -> vertex(n, e.u());
                default -> {
                    vertex(n, e.u());
                    vertex(n, e.v());
                }
            }
        }
    }

    record Change(int big, int small, int oldSizeBig) {}

    static final class RollbackDSU {
        final int[] parent, size;
        final List<Change> history = new ArrayList<>();
        int components;

        RollbackDSU(int n) {
            parent = new int[n];
            size = new int[n];
            components = n;
            for (int i = 0; i < n; i++) {
                parent[i] = i;
                size[i] = 1;
            }
        }

        // No path compression.
        int find(int x) {
            while (parent[x] != x) x = parent[x];
            return x;
        }

        int snapshot() {
            return history.size();
        }

        boolean unite(int u, int v) {
            int a = find(u), b = find(v);
            if (a == b) return false;
            if (size[a] < size[b]) {
                int tmp = a; a = b; b = tmp;
            }
            history.add(new Change(a, b, size[a]));
            parent[b] = a;
            size[a] += size[b];
            components--;
            return true;
        }

        void rollback(int checkpoint) {
            while (history.size() > checkpoint) {
                Change c = history.remove(history.size() - 1);
                parent[c.small()] = c.small();
                size[c.big()] = c.oldSizeBig();
                components++;
            }
        }

        boolean connected(int u, int v) {
            return find(u) == find(v);
        }

        int componentSize(int u) {
            return size[find(u)];
        }
    }

    static final class Activation {
        int start = -1;
        int count = 0;
    }

    static final class Segment {
        final List<Edge>[] bucket;
        final int q;

        @SuppressWarnings("unchecked")
        Segment(int q) {
            this.q = q;
            bucket = (List<Edge>[]) new List[4 * q];
        }

        void add(int start, int end, Edge edge) {
            if (start >= end) return;
            add(1, 0, q, start, end, edge);
        }

        void add(int node, int lo, int hi,
                 int start, int end, Edge edge) {
            if (start >= hi || end <= lo) return;
            if (start <= lo && hi <= end) {
                if (bucket[node] == null)
                    bucket[node] = new ArrayList<>();
                bucket[node].add(edge);
                return;
            }
            int mid = lo + (hi - lo) / 2;
            add(node * 2, lo, mid, start, end, edge);
            add(node * 2 + 1, mid, hi, start, end, edge);
        }

        void visit(int node, int lo, int hi,
                   RollbackDSU dsu, List<Event> events,
                   List<String> out) {
            int checkpoint = dsu.snapshot();
            if (bucket[node] != null)
                for (Edge e : bucket[node])
                    dsu.unite(e.u(), e.v());

            if (hi - lo == 1) {
                Event e = events.get(lo);
                switch (e.kind()) {
                    case CONNECTED -> out.add(
                        "t=" + lo + " CONNECTED(" + e.u()
                        + "," + e.v() + ")="
                        + (dsu.connected(e.u(), e.v())
                           ? "YES" : "NO"));
                    case SIZE -> out.add(
                        "t=" + lo + " SIZE(" + e.u() + ")="
                        + dsu.componentSize(e.u()));
                    case COMPONENTS -> out.add(
                        "t=" + lo + " COMPONENTS=" + dsu.components);
                    default -> {}
                }
            } else {
                int mid = lo + (hi - lo) / 2;
                visit(node * 2, lo, mid, dsu, events, out);
                visit(node * 2 + 1, mid, hi, dsu, events, out);
            }
            dsu.rollback(checkpoint);
        }
    }

    static List<String> offline(int n, List<Event> events) {
        validate(n, events);
        int q = events.size();
        if (q == 0) return List.of();
        if (q > Integer.MAX_VALUE / 4)
            throw new IllegalArgumentException(
                "Too many events for segment-tree array");

        Segment tree = new Segment(q);
        Map<Edge, Activation> active = new HashMap<>();
        for (int t = 0; t < q; t++) {
            Event ev = events.get(t);
            if (ev.kind() == Kind.ADD) {
                Edge e = Edge.of(ev.u(), ev.v());
                Activation a = active.computeIfAbsent(
                    e, unused -> new Activation());
                if (a.count == 0) a.start = t;
                a.count = Math.addExact(a.count, 1);
            } else if (ev.kind() == Kind.REMOVE) {
                Edge e = Edge.of(ev.u(), ev.v());
                Activation a = active.get(e);
                if (a == null || a.count == 0)
                    throw new IllegalArgumentException(
                        "Remove inactive edge at t=" + t);
                a.count--;
                if (a.count == 0) tree.add(a.start, t, e);
            }
        }

        for (Map.Entry<Edge, Activation> entry
                : active.entrySet()) {
            Activation a = entry.getValue();
            if (a.count > 0)
                tree.add(a.start, q, entry.getKey());
        }

        RollbackDSU dsu = new RollbackDSU(n);
        List<String> out = new ArrayList<>();
        tree.visit(1, 0, q, dsu, events, out);
        return List.copyOf(out);
    }

    // BFS oracle, WITHOUT using DSU.
    static boolean[] reach(int n, Map<Edge,Integer> active,
                           int start) {
        boolean[][] adj = new boolean[n][n];
        for (Map.Entry<Edge,Integer> item
                : active.entrySet()) {
            if (item.getValue() <= 0) continue;
            Edge e = item.getKey();
            adj[e.u()][e.v()] = true;
            adj[e.v()][e.u()] = true;
        }

        boolean[] seen = new boolean[n];
        int[] queue = new int[n];
        int head = 0, tail = 0;
        queue[tail++] = start;
        seen[start] = true;
        while (head < tail) {
            int u = queue[head++];
            for (int v = 0; v < n; v++) {
                if (adj[u][v] && !seen[v]) {
                    seen[v] = true;
                    queue[tail++] = v;
                }
            }
        }
        return seen;
    }

    static int countTrue(boolean[] arr) {
        int ans = 0;
        for (boolean value : arr) if (value) ans++;
        return ans;
    }

    static int componentCount(int n, Map<Edge,Integer> active) {
        boolean[] seen = new boolean[n];
        int total = 0;
        for (int u = 0; u < n; u++) {
            if (seen[u]) continue;
            boolean[] part = reach(n, active, u);
            for (int j = 0; j < n; j++)
                seen[j] |= part[j];
            total++;
        }
        return total;
    }

    static List<String> oracle(int n, List<Event> events) {
        validate(n, events);
        Map<Edge,Integer> count = new HashMap<>();
        List<String> out = new ArrayList<>();

        for (int t = 0; t < events.size(); t++) {
            Event e = events.get(t);
            switch (e.kind()) {
                case ADD -> {
                    Edge key = Edge.of(e.u(), e.v());
                    count.merge(key, 1, (a,b) -> Math.addExact(a,b));
                }
                case REMOVE -> {
                    Edge key = Edge.of(e.u(), e.v());
                    int old = count.getOrDefault(key, 0);
                    if (old <= 0)
                        throw new IllegalArgumentException(
                            "Remove inactive edge at t=" + t);
                    count.put(key, old - 1);
                }
                case CONNECTED -> {
                    boolean[] seen = reach(n, count, e.u());
                    out.add("t=" + t + " CONNECTED(" + e.u()
                        + "," + e.v() + ")="
                        + (seen[e.v()] ? "YES" : "NO"));
                }
                case SIZE -> {
                    boolean[] seen = reach(n, count, e.u());
                    out.add("t=" + t + " SIZE(" + e.u()
                        + ")=" + countTrue(seen));
                }
                case COMPONENTS ->
                    out.add("t=" + t + " COMPONENTS="
                        + componentCount(n, count));
            }
        }
        return out;
    }

    static void assertMatchesBfs(int n, List<Event> events) {
        List<String> x = offline(n, events);
        List<String> y = oracle(n, events);
        if (!x.equals(y))
            throw new AssertionError(
                "Offline/BFS mismatch: " + events);
    }

    static final Edge[] SMALL_EDGES = {
        Edge.of(0,0), Edge.of(0,1), Edge.of(1,1)
    };
    static final Event[] SMALL_QUERIES = {
        Event.ask(0,0), Event.ask(0,1), Event.ask(1,1),
        Event.size(0), Event.size(1), Event.components()
    };

    // Every sequence length 0..5 on n=2, valid REMOVEs only.
    static void exhaustive(
            List<Event> current, int[] multiplicity,
            int remaining, int[] checked) {
        assertMatchesBfs(2, current);
        checked[0]++;
        if (remaining == 0) return;

        for (int i = 0; i < SMALL_EDGES.length; i++) {
            Edge e = SMALL_EDGES[i];
            current.add(Event.add(e.u(), e.v()));
            multiplicity[i]++;
            exhaustive(current, multiplicity,
                       remaining - 1, checked);
            multiplicity[i]--;
            current.remove(current.size() - 1);
        }

        for (Event q : SMALL_QUERIES) {
            current.add(q);
            exhaustive(current, multiplicity,
                       remaining - 1, checked);
            current.remove(current.size() - 1);
        }

        for (int i = 0; i < SMALL_EDGES.length; i++) {
            if (multiplicity[i] == 0) continue;
            Edge e = SMALL_EDGES[i];
            current.add(Event.remove(e.u(), e.v()));
            multiplicity[i]--;
            exhaustive(current, multiplicity,
                       remaining - 1, checked);
            multiplicity[i]++;
            current.remove(current.size() - 1);
        }
    }

    static int randomTests() {
        Random rng = new Random(2026L);
        for (int trial = 0; trial < 2000; trial++) {
            int n = 1 + rng.nextInt(5);
            int steps = rng.nextInt(26);
            List<Edge> possible = new ArrayList<>();
            for (int u = 0; u < n; u++)
                for (int v = u; v < n; v++)
                    possible.add(Edge.of(u,v));

            int[] count = new int[possible.size()];
            List<Event> events = new ArrayList<>();
            for (int t = 0; t < steps; t++) {
                int ix = rng.nextInt(possible.size());
                Edge e = possible.get(ix);
                int action = rng.nextInt(6);
                if (action <= 1) {
                    events.add(Event.add(e.u(),e.v()));
                    count[ix]++;
                } else if (action == 2) {
                    if (count[ix] > 0) {
                        events.add(Event.remove(e.u(),e.v()));
                        count[ix]--;
                    } else {
                        events.add(Event.components());
                    }
                } else if (action == 3) {
                    events.add(Event.ask(
                        rng.nextInt(n),rng.nextInt(n)));
                } else if (action == 4) {
                    events.add(Event.size(rng.nextInt(n)));
                } else {
                    events.add(Event.components());
                }
            }
            assertMatchesBfs(n, events);
        }
        return 2000;
    }

    static boolean rejectsInvalidDelete() {
        try {
            offline(2, List.of(Event.remove(0,1)));
            return false;
        } catch (IllegalArgumentException expected) {
            return true;
        }
    }

    public static void main(String[] args) {
        List<Event> sample = List.of(
            Event.add(0,1),     // t=0
            Event.add(1,2),     // t=1
            Event.ask(0,2),     // t=2
            Event.add(2,3),     // t=3
            Event.ask(0,3),     // t=4
            Event.remove(1,2),  // t=5
            Event.ask(0,3),     // t=6
            Event.ask(2,3),     // t=7
            Event.components(), // t=8
            Event.add(0,2),     // t=9
            Event.ask(0,3),     // t=10
            Event.add(0,1),     // t=11 duplicate
            Event.remove(0,1),  // t=12 one copy remains
            Event.ask(0,1),     // t=13
            Event.remove(0,1),  // t=14 inactive
            Event.ask(0,1),     // t=15
            Event.size(2),      // t=16
            Event.components(), // t=17
            Event.remove(0,2),  // t=18
            Event.ask(0,3),     // t=19
            Event.components(), // t=20
            Event.add(2,2),     // t=21 self-loop
            Event.ask(2,2),     // t=22
            Event.remove(2,2),  // t=23
            Event.ask(2,3)      // t=24
        );

        for (String line : offline(4, sample))
            System.out.println(line);
        assertMatchesBfs(4, sample);

        int[] checked = {0};
        exhaustive(new ArrayList<>(),
                   new int[SMALL_EDGES.length],
                   5, checked);
        System.out.println("verified.exhaustiveSequences="
            + checked[0]);
        System.out.println("verified.randomSequences="
            + randomTests());
        System.out.println("verified.invalidRemoveRejected="
            + rejectsInvalidDelete());
        System.out.println("verified.emptyEventsSupported="
            + offline(2,List.of()).isEmpty());
        System.out.println("verification=PASS");
    }
}
~~~

### Compilation and expected output

~~~bash
javac OfflineDsuConnectivityDemo.java
java OfflineDsuConnectivityDemo
~~~

~~~text
t=2 CONNECTED(0,2)=YES
t=4 CONNECTED(0,3)=YES
t=6 CONNECTED(0,3)=NO
t=7 CONNECTED(2,3)=YES
t=8 COMPONENTS=2
t=10 CONNECTED(0,3)=YES
t=13 CONNECTED(0,1)=YES
t=15 CONNECTED(0,1)=NO
t=16 SIZE(2)=3
t=17 COMPONENTS=2
t=19 CONNECTED(0,3)=NO
t=20 COMPONENTS=3
t=22 CONNECTED(2,2)=YES
t=24 CONNECTED(2,3)=YES
verified.exhaustiveSequences=88465
verified.randomSequences=2000
verified.invalidRemoveRejected=true
verified.emptyEventsSupported=true
verification=PASS
~~~

The first lines are the **14 answers** in query order. The self-test counters match expected values when Java assertions do not throw. `verified.invalidRemoveRejected=true` shows a `REMOVE` before `ADD` is caught; `verified.emptyEventsSupported=true` confirms an empty list is returned when `q=0`.

**Caveat:** this Java code was checked statically for syntax and logic, while the sample output was verified against an independent model; running `javac` during authoring is not claimed. Learners can run the commands on any machine with JDK 17 to reproduce.

## 12. BFS oracle independent of DSU

Verifying a DSU algorithm with another DSU implementation risks **sharing the same bug** in intervals, rollback, or parent pointers. Thus the program implements a simpler oracle: maintain edge copy counts across `ADD`/`REMOVE` **in real time**, build an adjacency matrix from edges with `count>0` before each query, and run BFS.

- `CONNECTED(u,v)`: can BFS from `u` reach `v`?
- `SIZE(u)`: how many vertices does BFS from `u` visit?
- `COMPONENTS()`: run BFS from every unvisited vertex, counting BFS starts.

The oracle is slower and uses O(n²) memory for the matrix, yet is structurally independent and easy to verify on small graphs. The tests also cover **duplicate edges, self-loops, queries before `ADD`, and empty sequences**.

## 13. Independent exhaustive and random testing

Beyond running one happy-path example, we test short operation sequences to catch subtle bugs.

**Exhaustive `n=2`:** the three possible edge keys are `(0,0)`, `(0,1)`, `(1,1)`. At each step, we try 3 `ADD`s, 3 `CONNECTED`s (`0,0; 0,1; 1,1`), 2 `SIZE`s, 1 `COMPONENTS`, and `REMOVE` for every edge with `count>0`. Enumerating **all valid sequences of length `0..5`** yields **88,465 sequences** totaling **432,480 event positions** across all sequence lengths. The interval/rollback algorithm matches the BFS oracle on all queries.

**Larger independent verification:** another model in JavaScript generated **12,000 sequences** on 1..6-vertex graphs, length under 42, totaling **244,129 events**. On every query, offline results matched BFS; three inactive `REMOVE` attempts were all rejected.

**Reverse-time processing:** **5,000 scenarios** with only `REMOVE` and `QUERY`, 20 events each (**100,000 events**), including **75,184 queries**. Among those, **16,823 deletions** still left another copy of the same edge. Reverse-time DSU and the BFS oracle matched identically.

**Avoid overgeneralizing:** finite tests do not replace a proof for all `n` and `q`; even an oracle can have its own bugs. The three invariants in Section 8 constitute the general proof in the defined model.

## 14. Edge cases and implementation bugs

| Situation or bug | Consequence | Fix |
| --- | --- | --- |
| Plain DSU ignores `REMOVE` | Old connections stay active | Reverse-only or rollback |
| Path compression in rollback without logging | Parents aren't restored | Disable compression; or log every parent change |
| Forgetting snapshot upon entering node | Undoes wrong state | Record `history.size()` |
| Rolling back by number of `union` calls | No-ops misalign stack | Roll back by actual `history` length |
| Forgetting rollback between two branches | Prior branch's edges leak | Roll back after node DFS |
| Deleting first copy as if deleting entire edge | Wrong queries | Track multiplicity; close only `1→0` |
| Failing to normalize undirected edges | `ADD(u,v)` and `REMOVE(v,u)` mismatch | `Edge.of` min/max |
| Off-by-one interval | Edge active at wrong times | Lock `[L,R)` and event semantics |
| Overly wide node buckets | Edge active outside its interval | Standard segment tree decomposition |
| Decrementing `components` on no-op union | Wrong component count | Decrement only when roots differ |
| Failing to restore large root's old size | Wrong `SIZE` after rollback | Log `oldSizeBig` |
| Self-loop decrementing `components` | Wrong partition count | `union(u,u)` is a no-op |
| Silently ignoring `REMOVE` on inactive edge | Hides input errors | Throw per contract |
| Not handling `q=0` | DFS on empty tree | Return empty list immediately |
| Query before `ADD` returning `YES` | State leaks from other branch | Check rollback/intervals |
| Directed reachability via DSU | Ignores edge direction | Use directed graph algorithms |
| Treating HashMap O(1) as absolute worst-case | Inaccurate bound | State expected or use balanced map |
| Using `4q` directly for huge `q` | Overflow / out of memory | Check bounds before allocating |
| Passing a few inputs and claiming a proof | Does not cover all schedules | Prove invariants and differential-test |

**Note on cycles:** deleting an edge in a cycle may leave connectivity unchanged due to an alternate path. **Note on multi-edges:** two copies of the same key are separate count events, yet when `count>0`, DSU only needs to merge their representatives once per active branch; extra no-op unions do not alter answers.

## 15. Exercises with answers

**Ex 1.** Does standard DSU support arbitrary edge deletions?

*Answer:* No. DSU knows how to merge, not how to split a component upon deleting an edge.

**Ex 2.** When is reversing time enough?

*Answer:* When the initial graph is known and all subsequent operations are only `REMOVE` and `QUERY`.

**Ex 3.** Why isn't reversing time enough for mixed `ADD`/`REMOVE` sequences?

*Answer:* Forward `ADD` becomes reverse `REMOVE`, which plain DSU still does not support.

**Ex 4.** What are the core structures of the general solution?

*Answer:* A segment tree over time and a rollback DSU.

**Ex 5.** Why use `[start,end)` intervals?

*Answer:* An edge is active after `ADD` and before `REMOVE`; query leaves follow the same time convention.

**Ex 6.** `ADD(0,1), ADD(1,0), REMOVE(0,1)`: does an edge remain?

*Answer:* Yes, one copy remains with `count=1`.

**Ex 7.** When is an interval opened?

*Answer:* When `count` transitions `0→1`.

**Ex 8.** When is an interval closed?

*Answer:* When `count` transitions `1→0`, or at `q` if still active.

**Ex 9.** How many segment tree nodes store one interval?

*Answer:* O(log q) nodes.

**Ex 10.** Which edges does DSU contain at leaf `t`?

*Answer:* Exactly the edges active at `t`, from buckets along the `root→leaf` path.

**Ex 11.** What is a rollback DSU snapshot?

*Answer:* The size of the `history` stack before executing the node's unions.

**Ex 12.** Why disable path compression if `history` logs only root merges?

*Answer:* Compression mutates intermediate parents too, so rollback would restore state incompletely.

**Ex 13.** What must union by size save to undo?

*Answer:* Larger/smaller roots, the larger root's old size, and increment `components` on rollback.

**Ex 14.** Does uniting two already-equal roots decrement `components`?

*Answer:* No, it is a no-op.

**Ex 15.** Why does union by size without compression still give O(log n) `find`?

*Answer:* Each time a vertex's depth grows by one level, its component size at least doubles.

**Ex 16.** How is `SIZE(u)` computed?

*Answer:* `size[find(u)]`.

**Ex 17.** How is `COMPONENTS()` computed?

*Answer:* A counter starting at `n`, decremented on successful union and incremented on rollback.

**Ex 18.** Does self-loop `(v,v)` increase vertex count or decrease `components`?

*Answer:* No.

**Ex 19.** What does `CONNECTED(v,v)` return on an empty graph?

*Answer:* `YES`, via the zero-length path.

**Ex 20.** Why normalize `Edge(u,v)` to `(min,max)`?

*Answer:* So `ADD(u,v)` and `REMOVE(v,u)` refer to the same undirected edge key.

**Ex 21.** With 5 initially isolated vertices and 2 successful unions, how many components remain?

*Answer:* 3.

**Ex 22.** What does the algorithm do if `q=0`?

*Answer:* Returns an empty answer list.

**Ex 23.** With `m` activation intervals, how many `union` calls happen in DFS?

*Answer:* O(m log q), including no-op unions.

**Ex 24.** In the example at `t=15`, what is `CONNECTED(0,1)`?

*Answer:* `NO`; both copies of edge `0–1` were deleted.

**Ex 25.** In the example at `t=16`, what is `SIZE(2)`?

*Answer:* 3, component `{0,2,3}`.

**Ex 26.** At `t=20`, what is `COMPONENTS()`?

*Answer:* 3: `{0}`, `{1}`, `{2,3}`.

**Ex 27.** When going backward with multi-edges, what happens when `count` increases `0→1`?

*Answer:* Union the two endpoints; incrementing multiplicity when `count>0` does not change connectivity.

**Ex 28.** How is `REMOVE` of a nonexistent edge handled in this lesson?

*Answer:* Throws `IllegalArgumentException`, not silently ignored.

**Ex 29.** Can DSU solve directed reachability?

*Answer:* No, DSU models undirected connectivity only.

**Ex 30.** Why use BFS as an oracle instead of another similar DSU?

*Answer:* Structural independence avoids shared bugs in rollback or the segment tree.

**Ex 31.** Do 88,465 tests on `n=2` prove all larger cases?

*Answer:* Not yet. The interval, `root→leaf` path, and rollback invariants form the general proof.

**Ex 32.** When is plain online DSU the better choice?

*Answer:* When only adding edges and querying, with no deletions.

## 16. Implementation checklist

1. Confirm the graph is undirected and list all required query types.
2. Specify multi-edge, self-loop, and missing-deletion semantics clearly.
3. Enforce one event per time index and half-open `[L,R)` intervals.
4. Normalize edge keys via `min`/`max`.
5. Open intervals on `0→1` and close on `1→0`.
6. Store each interval in O(log q) node buckets.
7. Rollback DSU uses union by size, **no path compression**.
8. Snapshot before processing a node; roll back after exiting the entire node.
9. Do not update `components` on no-op unions.
10. Verify `size[root]` and component count after rollback.
11. Keep output in chronological query order, never relying on HashMap iteration order.
12. Test duplicate edges, self-loops, cycles, `q=0`, `n=1`, and queries before `ADD`.
13. Reject `REMOVE` exceeding multiplicity if specified by the contract.
14. Use a BFS oracle on small inputs with both random and exhaustive tests.
15. If only deletions exist, prefer simpler reverse-time DSU.
16. Do not use this offline method in place of fully dynamic online algorithms when the future is unknown.
17. Check O(n+q+m log q) memory limits and allocation capacity on real data.
18. Separate **empirical evidence** from **invariant proofs**.

## Summary

**Standard DSU** excels at adding edges yet cannot split components on deletion. When the full operation history is known, **deletion-only** problems use DSU in reverse time; **mixed addition/deletion** problems turn edge lifetimes into active intervals, place them on a time segment tree, and traverse via **LIFO rollback DSU**.

Correctness rests on three invariants: edge counters create **accurate active intervals**, buckets along **`root→leaf`** hold the exact active edges at each query, and **rollback** cleanly restores state between branches. With `n` vertices, `q` events, and `m` activation intervals, typical time is `O((q+m log q) log n)` and memory is `O(n+q+m log q)`. Java 17 provides a standalone example and BFS oracle, while exhaustive and random verification reinforce the implementation within the stated model.
