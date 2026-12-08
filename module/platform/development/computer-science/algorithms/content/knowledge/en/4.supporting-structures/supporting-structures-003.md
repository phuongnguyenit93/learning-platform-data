# Stacks for Pending Processing State

In many algorithms, the current unit of work **cannot finish yet** because one or more sub-tasks must be resolved first. The algorithm needs to remember where it currently is, which step it has completed, and what to do upon returning. A **stack** is a supporting structure for storing these unfinished states; it is used in tree and graph traversals, recursion simulation, backtracking, expression evaluation, and depth-first search.

The core idea is not merely pushing objects onto a stack and popping them off. Each stack item must describe enough **pending work or a continuation point** so that after resolving sub-steps, the program knows exactly what to do next and when a state can be marked complete.

## 1. What is a pending (unfinished) state?

Suppose a tree node must be processed **after** both of its subtrees have finished. Upon first reaching that node, we cannot emit its result immediately. We must retain a "reminder" saying *after both subtrees finish, return to this node to perform the final step*. That reminder is a **continuation**.

Depending on the problem, a stack item can play one of several roles:

- **Unstarted work:** e.g., a graph vertex waiting to be visited or an array segment waiting to be split.
- **Suspended call:** e.g., a recursive function waiting for a branch result.
- **State frame:** alongside the current object, it tracks the next action to perform, such as an `ENTER`/`EXIT` phase or the next neighbor index.
- **Undoable state:** in backtracking algorithms, a frame records the choice attempted, mutations applied, and data to restore before trying another branch.

A general frame can be represented as \((u, nextIndex, phase, partial)\):

| Component | Meaning |
|---|---|
| \(u\) | Current node, state, range, or subproblem |
| `nextIndex` | Position of the next unexamined neighbor/branch/choice |
| `phase` | Entering, waiting for children, or ready to finish |
| `partial` | Intermediate result or rollback info if needed |

Not every frame needs all of these fields. Store only what the algorithm needs to **resume accurately**. If you only need to find reachable vertices, a vertex ID alone on the stack may suffice; if you must record results after children complete, a bare vertex ID is generally insufficient.

## 2. Why is a stack's LIFO property useful?

A stack follows **LIFO — Last In, First Out**: the most recently pushed state is popped first. Newly spawned sub-tasks are therefore prioritized while earlier tasks wait temporarily.

| Operation | Purpose | Typical cost with Java `ArrayDeque` |
|---|---|---|
| `push(x)` | Place work or frame onto the top of the stack | \(O(1)\) amortized |
| `pop()` | Remove and return the top frame | \(O(1)\) |
| `peek()` | Inspect the top frame while leaving it on the stack | \(O(1)\) |
| `isEmpty()` | Check whether any pending work remains | \(O(1)\) |

LIFO fits **depth-first search** naturally: when a sub-task is generated, the algorithm resolves it before returning to older pending tasks. Even so, a stack **does not automatically guarantee** traversal order or correctness; you must design push/pop order, visited flags, and frame contents to match the specification.

**Reverse-order rule:** if you need to process the left child before the right child, a LIFO stack typically requires **pushing the right child first, then the left child**. The left child ends up on top and is popped first. Conversely, a FIFO queue fits level-order traversal because earlier tasks are processed first.

In Java 17+, use **`Deque`** backed by **`ArrayDeque`**, calling `push`, `pop`, and `peek` to model a stack. `ArrayDeque` does not accept `null`. Whenever the stack might be empty, check `isEmpty` to avoid popping a non-existent element.

## 3. Two distinct patterns for using a stack

### 3.1. Stack as a pending worklist

Each item merely represents work **to be processed**. The loop typically follows:

~~~text
push(initial state)
while stack is not empty:
    work = pop()
    process work
    find valid sub-tasks
    push sub-tasks in desired order
~~~

This pattern works well for visiting reachable vertices or exploring search states. A parent can be popped before its children are processed: **no parent frame remains waiting for a completion step**. That is fine when you only need to visit nodes or spawn follow-up work.

On graphs with cycles, track **scheduled/visited** status to prevent infinitely regenerating the same work. A simple policy marks a vertex as scheduled **at the moment it is first pushed**, ensuring each vertex is pushed at most once.

This worklist pattern finds the exact reachable vertex set, but does not necessarily yield the same **discovery tree** or `ENTER`/`EXIT` events as recursive DFS. Do not substitute it for call-stack simulation when an algorithm relies on exact finishing order.

### 3.2. Stack of continuation frames

In the second pattern, a parent task **remains active** while its children execute. We need to know when to return to the parent and where to resume.

There are two common techniques:

- **Two-phase `ENTER`/`EXIT` frames.** When popping `ENTER(u)`, push `EXIT(u)` as a reminder for the completion step, then push child tasks above it. Only when popping `EXIT(u)` does the algorithm finalize node \(u\).
- **Frames with `nextIndex`.** Keep node \(u\)'s frame on the stack, tracking the index of the next neighbor or choice. Each time a child is explored, advance `nextIndex` and push the child's frame. Once the child finishes and pops, the parent frame sits back on top with its saved resume position.

The first approach is concise for problems needing actions **before/after** all children. The second fits when the parent's progress is a loop over multiple neighbors/choices that must resume step by step.

## 4. Example: postorder traversal of a binary tree

Consider the following tree:

~~~text
        1
       / \
      2   3
     / \   \
    4   5   6
~~~

**Postorder traversal** processes *left subtree → right subtree → parent node*. The desired output is:

~~~text
4 5 2 6 3 1
~~~

If we simply pop node `1` and emit `1` immediately, the output is wrong because the parent appears before its children. Instead, use two frame kinds:

- **`ENTER(u)`:** children of \(u\) still need to be processed.
- **`EXIT(u)`:** children are done; now emit \(u\).

Upon popping `ENTER(u)`, push **`EXIT(u)`**, **`ENTER(right child)`**, and **`ENTER(left child)`** (if present). By LIFO, the left subtree frames run before the right subtree; `EXIT(u)` sits underneath and is popped only after both subtrees finish.

Table tracing the initial steps, with the stack top on the right:

| Step | Pop | Push in order | Output emitted |
|---|---|---|---|
| Init | — | `ENTER(1)` | Empty |
| 1 | `ENTER(1)` | `EXIT(1)`, `ENTER(3)`, `ENTER(2)` | Empty |
| 2 | `ENTER(2)` | `EXIT(2)`, `ENTER(5)`, `ENTER(4)` | Empty |
| 3 | `ENTER(4)` | `EXIT(4)` | Empty |
| 4 | `EXIT(4)` | None | `4` |
| 5 | `ENTER(5)` | `EXIT(5)` | `4` |
| 6 | `EXIT(5)` | None | `4, 5` |
| 7 | `EXIT(2)` | None | `4, 5, 2` |

Next, node `3`'s branch emits `6`, then `3`; finally `EXIT(1)` emits `1`. The `EXIT(1)` frame **preserved the parent's unfinished task state** throughout the entire traversal of its subtrees.

Distinguish **a node waiting to be emitted** from **an already emitted node**. Adding values to the output at both `ENTER` and `EXIT`, or emitting at `ENTER` when postorder is required, yields incorrect order and counts.

## 5. Java 17+: `ENTER`/`EXIT` frames and worklist stack

The complete program below implements both patterns:

1. **`postorder`**: uses tree-node frames with an `afterChildren` flag to determine when to emit a node.
2. **`reachableOrder`**: uses a vertex stack on a directed graph, marking vertices immediately upon pushing so cycles are handled safely.

Create file **PendingStackDemo.java**:

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.List;

public class PendingStackDemo {
    record Node(int value, Node left, Node right) {}
    record Frame(Node node, boolean afterChildren) {}

    static List<Integer> postorder(Node root) {
        List<Integer> result = new ArrayList<>();
        if (root == null) {
            return result;
        }

        Deque<Frame> stack = new ArrayDeque<>();
        stack.push(new Frame(root, false));

        while (!stack.isEmpty()) {
            Frame frame = stack.pop();
            Node node = frame.node();

            if (frame.afterChildren()) {
                result.add(node.value());
                continue;
            }

            stack.push(new Frame(node, true));
            if (node.right() != null) {
                stack.push(new Frame(node.right(), false));
            }
            if (node.left() != null) {
                stack.push(new Frame(node.left(), false));
            }
        }

        return result;
    }

    static List<Integer> reachableOrder(
            List<List<Integer>> adjacency, int start) {
        if (start < 0 || start >= adjacency.size()) {
            throw new IllegalArgumentException("Invalid start vertex");
        }

        boolean[] scheduled = new boolean[adjacency.size()];
        Deque<Integer> pending = new ArrayDeque<>();
        List<Integer> order = new ArrayList<>();

        scheduled[start] = true;
        pending.push(start);

        while (!pending.isEmpty()) {
            int vertex = pending.pop();
            order.add(vertex);

            List<Integer> neighbors = adjacency.get(vertex);
            for (int i = neighbors.size() - 1; i >= 0; i--) {
                int next = neighbors.get(i);
                if (!scheduled[next]) {
                    scheduled[next] = true;
                    pending.push(next);
                }
            }
        }

        return order;
    }

    public static void main(String[] args) {
        Node root = new Node(
                1,
                new Node(2,
                        new Node(4, null, null),
                        new Node(5, null, null)),
                new Node(3, null,
                        new Node(6, null, null)));

        System.out.println("Postorder: " + postorder(root));
        System.out.println("Empty tree: " + postorder(null));

        List<List<Integer>> graph = List.of(
                List.of(1, 2),
                List.of(2, 3),
                List.of(0, 3),
                List.of());

        System.out.println("Reachable: " + reachableOrder(graph, 0));
    }
}
~~~

Compile and run with JDK 17 or higher:

~~~bash
javac PendingStackDemo.java
java PendingStackDemo
~~~

Exact stdout:

~~~text
Postorder: [4, 5, 2, 6, 3, 1]
Empty tree: []
Reachable: [0, 1, 3, 2]
~~~

**Interpreting the output:**

- Each tree node is encountered in the `ENTER` phase first; after popping `ENTER`, the algorithm creates an `EXIT` for the same node and pushes child nodes above it. Only when popping `EXIT` is the value appended to `result`.
- For the graph, from `0` we push `2` then `1`, so `1` is popped first. From `1`, vertex `3` is pushed, while vertex `2` was already marked when pushed from `0`. Hence the pop order is `0, 1, 3, 2`.
- The graph contains cycle **2 → 0**, but `scheduled[0]` is already `true`, so `0` is not pushed again.
- `Node` and `Frame` use Java 17 `record` syntax. The boolean `afterChildren` captures the **processing phase**, equivalent to the `ENTER`/`EXIT` pair. The `result` list is stored separately as output, not as part of the supporting stack itself.

**Important assumptions:** `postorder` expects a proper **finite binary tree** (no cycles; every node has a single parent position in the tree). Sharing a `Node` across two branches would emit it multiple times; introducing a cycle would cause an infinite loop. `reachableOrder` expects a graph with vertices numbered `0` to \(V - 1\), valid neighbor indices, and no `null` values; accessing `neighbors.get(i)` is most efficient on adjacency lists with \(O(1)\) indexed access.

## 6. Invariants and correctness arguments

A **loop invariant** is a property that holds before and after every iteration, helping prove that the algorithm neither omits items, processes out of order, nor loops indefinitely.

### For binary tree postorder

Three properties hold:

1. **A node is emitted only when its `EXIT` frame is popped.** The code checks `afterChildren` before adding to `result`.
2. **Whenever `EXIT(u)` sits on top of the stack, both subtrees of `u` have completed.** During `ENTER(u)`, `EXIT(u)` was pushed before the children; LIFO forces all child frames above it to finish before `EXIT(u)` surfaces.
3. **Every node appears once in `ENTER` and once in `EXIT`.** In a finite tree with unshared nodes, no operation ever pushes an ancestor's `ENTER` again. Thus each node is emitted exactly once and the stack eventually empties.

The first two properties prove **left → right → parent** order; the third proves complete coverage and termination. When `root` is `null`, an empty list is returned, matching an empty tree.

### For the graph worklist

- Every pushed vertex is **reachable** from `start`: `start` is the base case, and any new vertex is pushed only as a neighbor of an already reachable vertex.
- Setting `scheduled[v] = true` **immediately on push** ensures no vertex is pushed twice; cycles cannot cause an infinite loop.
- Once `pending` is empty, every outgoing edge from every popped vertex has been inspected. Any reachable vertex never pushed would contradict the existence of a path to it from `start`.

Hence the list contains exactly the reachable vertices, each appearing once. **Call finishing order**, edge classification, and recursive DFS trees are stronger requirements; they cannot be derived solely from `scheduled` and worklist pop order.

## 7. Closely simulating recursive DFS with a `nextNeighbor` index

A typical recursive DFS looks like this:

~~~text
dfs(u):
    mark u as started
    for each neighbor v of u in order:
        if v not started:
            dfs(v)
    mark u as finished
~~~

While `dfs(v)` runs, the `dfs(u)` call remains alive and must remember **which neighbor it was up to**. Once `v` returns, `u` resumes from the next neighbor rather than restarting from the beginning.

An explicit stack can use a **`(u, nextIndex)`** frame, keeping the parent frame on the stack via `peek`:

~~~text
mark s as started
push Frame(s, 0)

while stack is not empty:
    f = peek()
    if f.nextIndex == number of neighbors of f.u:
        mark f.u as finished
        pop()
    else:
        v = f.u's neighbor at f.nextIndex
        increment f.nextIndex before descending
        if v not started:
            mark v as started
            push Frame(v, 0)
~~~

This is **pseudocode** illustrating state organization, not a standalone Java program. In Java, you would use a frame class with a mutable `nextIndex` field, or replace the frame with a new instance carrying the incremented index. When pushing child `v`, the parent frame stays underneath with its **resume position already recorded**. Once `v` finishes and pops, the parent returns to the top and proceeds to the next neighbor.

This technique reproduces recursive DFS entry/exit order when you need discovery times, finishing times, directed cycle detection, or edge classification. Such problems often require `WHITE`/`GRAY`/`BLACK` states: unstarted, currently on the active path, and finished. A single boolean `visited` without distinguishing "active" from "finished" can be insufficient.

## 8. Time and space complexity analysis

Low `push`/`pop` cost does not mean the entire algorithm runs in \(O(1)\). Count **how many frames are created**, how much work each frame does, and how many frames coexist on the stack.

| Algorithm or usage | Time | Auxiliary space | Output space |
|---|---|---|---|
| Postorder of \(N\)-node binary tree height \(h\) with `ENTER`/`EXIT` | \(\Theta(N)\) | \(O(h)\) frames | \(\Theta(N)\) ints if returning `List` |
| Reachable traversal on graph with \(V\) vertices, \(E\) edges via adjacency list | \(O(V+E)\) with efficient neighbor access | \(O(V)\) for stack and `scheduled` | \(O(V)\) if recording visit order |
| DFS with `(u, nextIndex)` frames | \(O(V+E)\) | \(O(V)\) frames/visit states worst-case | Depends on required return data |
| Backtracking of max depth \(d\), each frame keeping only next choice | Depends on branches explored, can be exponential | \(O(d)\) frames if each frame is constant size | Depends on whether all solutions are stored |

In postorder traversal, every node creates one `ENTER` and one `EXIT` frame, so total pops are \(2N\). The stack holds active path nodes and pending sibling branches; on a **binary tree**, simultaneous frames are bounded by \(O(h)\). A balanced tree has \(h = O(\log N)\), while a skewed tree has \(h = O(N)\).

For the graph worklist, `scheduled` prevents duplicate pushes, giving at most \(V\) pushes and pops. All adjacency lists combined are scanned across at most \(E\) edges, yielding \(O(V + E)\) when indexed neighbor access is \(O(1)\). Both stack and `scheduled` are bounded by \(O(V)\); the `order` list is counted separately as **output**.

Backtracking with frames storing `nextChoice` and exploring one child at a time uses \(O(d)\) frames. However, if each level **pushes all \(b\) children at once**, pending items on the stack can reach \(O(bd)\); never assume every stack-based algorithm uses \(O(d)\) memory.

**Recursion vs. explicit stack:** replacing the JVM call stack with `ArrayDeque` usually preserves the depth-based asymptotic bound. The benefit is explicit control over frame contents and execution, avoiding direct call-stack overflow on deep inputs. That still does not rule out heap exhaustion if frames or results grow very large.

## 9. Backtracking: storing both the next step and undo work

In combination generation, maze solving, or puzzle search, a state may hold:

- Depth or index of the decision variable.
- Next untried choice (`nextChoice`).
- Partial solution under construction; constraint-checking metadata.
- Mutations to undo once the branch finishes.

The lifecycle is typically **choose → update state → explore child → undo → try next choice**. Forgetting to undo lets choices from one branch leak into another. Undoing too early hides needed state from the child. Consequently, a frame cannot merely store a node ID when the algorithm must know **which phase it is in and which mutations are currently active**.

When enumerating **all simple paths** in a graph, `visited` prevents a vertex from appearing twice **on the current path**. You must not mark `visited` globally and forbid later branches from reusing that vertex, or valid paths will be missed. This shows that the semantics of visited state and rollback must come from the problem specification, not merely from using a stack.

If returning *all solutions*, output storage can vastly exceed stack memory; if only counting or streaming solutions to a consumer, storing all results may be unnecessary. Time cost still depends on the number of states actually explored.

## 10. Common mistakes

- **Pushing only a node ID when a continuation is needed.** If work remains *after* children finish, use `EXIT`/`ENTER` or a `nextIndex` frame; otherwise the parent's completion step is lost.
- **Reversing push order incorrectly.** LIFO pops the most recently pushed item first. To visit left then right, push right then left.
- **Popping the parent too early when simulating recursion.** If you must return to the parent for the next choice, keep the parent frame on the stack or push an equivalent continuation.
- **Forgetting to increment `nextIndex` before descending.** When the child returns, the parent frame would pick the same child again, causing an infinite loop.
- **Marking `visited` at the wrong time.** Cycles can cause duplicate work, or global marking can prune valid paths in multi-path enumeration.
- **Emitting output in the wrong phase.** For postorder, emitting on `ENTER` produces the wrong order; emitting on both `ENTER` and `EXIT` duplicates nodes.
- **Sharing uncontrolled mutable state across frames.** One branch mutates a shared array/list and the next reads stale remnants; isolate, copy intentionally, or undo cleanly.
- **Failing to handle empty inputs and invalid indices.** With Java `ArrayDeque`, popping an empty stack throws an exception; an out-of-range `start` vertex must also be validated.
- **Misjudging space complexity.** An explicit stack still holds \(O(h)\) or \(O(V)\) frames, in addition to inputs, `visited` arrays, and output lists.
- **Assuming a worklist is identical to recursive DFS.** Finding the same reachable set does not guarantee the same discovery order, tree edges, or finishing times.

## 11. Design and verification workflow

When designing a multi-phase stack-based algorithm, follow these steps:

1. **Define the unit of work.** Does the stack hold vertices, subproblems, call frames, or undoable choices?
2. **Define completion criteria.** When is a state truly finished: immediately upon first visit or after its children?
3. **Design the minimal frame.** Which object, `phase`, `nextIndex`, intermediate values, or rollback log must be stored?
4. **Trace push and pop order.** Dry-run a two-child tree or a two-neighbor vertex to catch order reversals.
5. **State the invariants.** Whenever a frame is popped, what is guaranteed to have already happened? How many times can each state be scheduled?
6. **Prove termination.** Are branches finite? Does `nextIndex` advance? Does `visited` prevent cycles from looping?
7. **Count costs.** Number of pushes/pops, per-frame work, peak concurrent frames, and output size.
8. **Test boundaries.** Empty tree, single node, deeply skewed tree, high branching, cyclic graphs, duplicate values, and unsolvable cases.

## 12. Self-check questions

**Question 1.** An algorithm must print a parent node after both subtrees. Why is popping the parent and pushing both children insufficient?

**Answer:** if you pop the parent without saving a continuation, the program loses track of when and how to return and print the parent after both children complete. You need an `EXIT` frame or a parent frame tracking progress.

**Question 2.** With a LIFO stack, if you want to visit the left child before the right child, which child should be pushed first?

**Answer:** push the right child first, then the left child, so the left child sits on top and is popped first.

**Question 3.** Does a vertex worklist with `visited` handle graphs with cycles? Does it automatically reproduce all `ENTER`/`EXIT` timestamps of recursive DFS?

**Answer:** it finds all reachable vertices and terminates if marking is consistent (e.g., on push). However, a simple worklist does not guarantee the discovery tree or finishing order of recursive DFS; those require continuation frames.

**Question 4.** For a binary tree with \(N\) nodes and height \(h\), what are the time and space complexities of `ENTER`/`EXIT` postorder returning a `List`?

**Answer:** \(\Theta(N)\) time; \(O(h)\) auxiliary stack space; \(\Theta(N)\) output list space. When accounting for total RAM including the result, do not report only \(O(h)\).

**Takeaway:** a stack in these problems acts as **memory for unfinished work**. Using it correctly requires explicitly modeling which state is waiting, what information is needed to resume, and what condition marks a task complete.
