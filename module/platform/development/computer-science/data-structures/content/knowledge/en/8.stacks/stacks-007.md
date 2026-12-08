# Application: Bracket Matching and Saving Execution State

## 1. The Problem: When Newer Work Must Finish Before Older Work

In an expression, the bracket opened **last** must be closed **first**. When processing a subtree, a program often needs to finish that branch before returning to unfinished work at the parent node. When a user clicks **Undo**, the newest change is typically reverted first.

These three situations share the same rule: **last in, first out (LIFO)**. A **stack** is the abstract data type tailored to this rule.

For example, the string `{[()]}` has opening order `{`, `[`, `(`, yet closing order `)`, `]`, `}`. If opening brackets are stored on a stack, the next bracket to check is always on **top of the stack**, not the one entered earliest.

In **COMPUTER_SCIENCE_DATA_STRUCTURES**, stacks connect directly to arrays, linked lists, queues, hash tables, trees, heaps, and graphs. This lesson focuses on two core applications: **validating balanced brackets** and **saving pending execution state**. We use invariants to prove correctness, then analyze time, space, and implementation choices.

**Learning objectives:**

1. Use `push`, `pop`, and `peek` strictly according to LIFO.
2. Build a validator for three bracket types `()`, `[]`, and `{}`, while clearly specifying how other characters are handled.
3. Detect extra closing brackets, mismatched types, unclosed opening brackets, and error positions.
4. Store **state frames** to pause and resume a nested processing task.
5. Explain why a stack can simulate recursive progress in tree/graph traversal, yet **does not completely replace** every state-management mechanism.

## 2. Reviewing the Stack Specification

A stack holds a sequence of elements with a **bottom** and a **top**. We only add or remove elements at the **top**.

| Operation | Meaning | On a stack of `n` elements |
| --- | --- | --- |
| `push(x)` | Place `x` on top | Produces sequence `[..., x]` |
| `pop()` | Retrieve and remove the top element | Must check stack is non-empty |
| `peek()/top()` | Inspect top without removing | Must check stack is non-empty |
| `is_empty()` | Check if no elements exist | True when `n = 0` |
| `size()` | Number of stored elements | `n` |

Example:

```text
Initial:    []                 (empty)
push("{"):  ["{"]              top = "{"
push("["):  ["{", "["]         top = "["
push("("):  ["{", "[", "("]    top = "("
pop():      ["{", "["]         returns "("
pop():      ["{"]              returns "["
pop():      []                 returns "{"
```

### 2.1. Implementing a Stack with a Dynamic Array

In Python, `list.append` appends at the end, `list.pop()` removes from the end, and `stack[-1]` reads the top:

```python
stack = []
stack.append("A")            # push
stack.append("B")            # push
print(stack[-1])            # B: peek
print(stack.pop())          # B
print(stack.pop())          # A
print(not stack)            # True: empty
```

Inserting/removing at the **end** of a dynamic array typically runs in amortized `O(1)` time for pushing and `O(1)` for popping at the end, since middle elements do not shift. A capacity growth step can make `push` take `O(n)` due to relocating the buffer. With a singly linked list, you can implement a stack operating at the **head** in `O(1)`, trading per-node allocation and link overhead.

**Distinction:** `list.pop(0)` removes from the **front** of a Python list, shifting many references and taking `O(n)`. It is not a standard top pop when the **end of the list** is chosen as the stack top.

### 2.2. General Invariant

Every operation must ensure that the next element popped is the most recently pushed element **among those not yet removed**. Never call `pop` or `peek` on an empty stack unless the API explicitly defines an alternative return convention.

In Python, `pop()` on an empty list raises `IndexError`. At the algorithm level, you should **check beforehand** and report a meaningful error rather than letting an operation violate preconditions.

## 3. Bracket Validation: Both Type and Nesting Order Matter

Consider the pairs:

| Opening | Matching closing |
| --- | --- |
| `(` | `)` |
| `[` | `]` |
| `{` | `}` |

A bracket sequence is **valid** when:

1. Every closing bracket matches the **most recent unclosed opening bracket's type**.
2. No closing bracket appears without a pending matching opening bracket.
3. After scanning the entire input, no unclosed opening brackets remain.

| Input | Valid? | Reason |
| --- | --- | --- |
| `()[]{}` | Yes | Independent pairs each close properly |
| `{[()]}` | Yes | Closed in proper nested order |
| `([)]` | No | Saw `)` while top was `[` |
| `(()` | No | Unclosed `(` remains at end of string |
| `())` | No | Final `)` appears when stack is empty |
| `][` | No | Closing bracket appears before opening bracket |
| Empty string | Yes | No pair violates the rules |

Counting opening and closing brackets is **not enough**. `([)]` has one round pair and one square pair by count, yet their closing order **crosses**, making it invalid. A stack resolves that **nesting order**.

### 3.1. Algorithm Idea

Scan the string **from left to right**. The stack stores **unmatched opening brackets** in the order they appear:

- On an opening bracket: `push` it onto the stack.
- On a closing bracket: check that the stack is non-empty and the top has the matching type. If so, `pop`; otherwise report an error.
- On any other character: in this **illustrative version**, skip it.
- At the end: the string is valid **if and only if** the stack is empty.

### 3.2. Flowchart

```mermaid
flowchart TD
    A[Initialize empty stack] --> B{More characters?}
    B -->|No| C{Stack empty?}
    C -->|Yes| D[Valid]
    C -->|No| E[Unclosed opening bracket remains]
    B -->|Yes| F[Read next character]
    F --> G{Opening bracket?}
    G -->|Yes| H[Push opening bracket]
    H --> B
    G -->|No| I{Closing bracket?}
    I -->|No| B
    I -->|Yes| J{Top matches type?}
    J -->|No| K[Report closing bracket error]
    J -->|Yes| L[Pop matching opening bracket]
    L --> B
```

In the **Top matches type?** decision, the condition includes **stack is non-empty**. Thus both popping an empty stack and encountering a mismatched closing type are handled.

## 4. Character-by-Character Trace: Example `{[()]}`

Table convention: the top of the stack is on the **right**.

| Step | Char | Action | Stack after step |
| ---: | :---: | --- | --- |
| 0 | None yet | Initialize | `[]` |
| 1 | `{` | Push `{` | `["{"]` |
| 2 | `[` | Push `[` | `["{", "["]` |
| 3 | `(` | Push `(` | `["{", "[", "("]` |
| 4 | `)` | Top is `(`, pop | `["{", "["]` |
| 5 | `]` | Top is `[`, pop | `["{"]` |
| 6 | `}` | Top is `{`, pop | `[]` |

At the end, the stack is empty, so the input is valid.

Compare with `([)]`:

```text
Read '('  → stack = ['(']
Read '['  → stack = ['(', '[']
Read ')'  → expected '(' but top is '['
            ⇒ invalid at current ')'
```

Crucially, **only the top opening bracket is checked**—never search deeper in the stack for a matching bracket and skip over an inner unclosed one. Doing so would falsely accept crossing bracket pairs.

## 5. Python Implementation: Validating and Reporting Error Details

The version below stores both the **opening bracket type** and its **position in the string** on the stack. This allows richer error reporting than just `True`/`False`.

```python
OPENING = "([{"
PAIRS = {")": "(", "]": "[", "}": "{"}

def check_brackets(text):
    # Each item: (opening bracket, 0-based position)
    stack = []

    for position, char in enumerate(text):
        if char in OPENING:
            stack.append((char, position))
        elif char in PAIRS:
            if not stack:
                return False, {
                    "kind": "unexpected_closing",
                    "position": position,
                    "found": char,
                }

            opening, opening_position = stack[-1]
            if opening != PAIRS[char]:
                return False, {
                    "kind": "mismatched_closing",
                    "position": position,
                    "found": char,
                    "opening": opening,
                    "opening_position": opening_position,
                }

            stack.pop()

    if stack:
        opening, opening_position = stack[-1]
        return False, {
            "kind": "unclosed_opening",
            "position": opening_position,
            "opening": opening,
        }

    return True, None


tests = [
    "(a + [b])",
    "{[()]}",
    "([)]",
    "())",
    "(()",
    "",
]
for text in tests:
    print(repr(text), "=>", check_brackets(text))
```

**Function specification:**

- Validates only the three bracket pairs `()`, `[]`, `{}`. Other characters are **ignored**, including letters, whitespace, and operators.
- Positions in results are **0-based** indices counted by **iterated Python characters**, not UTF-8 byte offsets.
- `mismatched_closing` occurs when an opening bracket sits on top but does not match the closing bracket's type; `unexpected_closing` occurs when a closing bracket appears while the stack is empty.
- `unclosed_opening` is reported **after scanning the whole string**, for the unclosed opening bracket on top. If multiple unclosed brackets remain, it reports the position of the latest unclosed one.
- A mismatched closing bracket **may not** skip past the top to match an opening bracket deeper down. The function stops upon finding the first error in scan order.

### 5.1. Loop Invariant

After processing the first `k` characters, assuming no error has been detected yet:

> The stack contains **the exact unmatched opening brackets** in the prefix read so far, in order of appearance. The top element is the most recent opening bracket still awaiting closure.

We verify the invariant in three steps:

1. **Initialization:** before reading any character, no opening brackets exist and the stack is empty; invariant holds.
2. **Maintenance:** an opening bracket pushes a new unmatched opener; a matching closing bracket pops the top opener; other characters leave state unchanged. If a closing bracket mismatches or the stack is empty, valid pairing cannot continue, so an error is reported.
3. **Termination:** if at the end the stack is empty, every opening bracket had a matching closer in proper order. If items remain, unclosed opening brackets exist; the string is invalid.

This argument shows **why a stack is sufficient**, not merely that a snippet passes a few examples.

### 5.2. Time and Space

Let `n` be character count and `d` be the **maximum unclosed bracket depth** during the scan.

| Component | Complexity | Explanation |
| --- | --- | --- |
| String scan | `O(n)` | Each character is inspected at most once |
| Push/pop/peek | Typically `O(1)` | Each opener is pushed at most once and popped at most once |
| Total time | `O(n)` | Per-character work is constant under standard stack models |
| Stack space | `O(d)` | Holds only unclosed opening brackets |
| Worst-case space | `O(n)` | When all `n` characters are opening brackets |

With a dynamic-array stack, an individual end `push` can trigger an `O(d)` resize; the `O(n)` total analysis still holds when capacity growth yields **amortized `O(1)`** end insertion.

### 5.3. Note on Real Source Code

`check_brackets` above validates **abstract bracket strings**, **not full Python, JavaScript, or C++ syntax**.

For example:

```python
sample = 'print(")")'
print(check_brackets(sample))
# Invalid under the simple version:
# The ')' inside the string literal is still counted as a bracket.
```

In a real source-code parser, a **lexing/tokenization** pass is needed to ignore brackets inside string literals, comments, or special language constructs. It must also handle escapes `\`, quote styles, multiline strings, string interpolation, and language-specific rules.

The technique is still a stack; the difference lies in **what goes onto the stack** and **which tokens count as syntactic brackets**. Merely adding an "inside quotes" boolean is often insufficient for real languages.

## 6. Second Problem: Using a Stack to Save Pending Execution State

When one function calls another, the system must remember **where to return** and **which local variables are still needed**. In a depth-first tree traversal, when encountering a child node, you must finish that child before resuming at the parent's **next child**.

A **state frame** typically includes:

- **Current object**: tree node, graph vertex, task, or expression.
- **Progress**: next child index or next step.
- **Context**: intermediate results, values to restore, locals to retain.
- **Phase**: e.g., `ENTER` (begin processing), `CHILDREN` (processing children), `EXIT` (finish).

Example while traversing a tree:

```text
             A
           /   \
          B     C
         /
        D

While at D:

Stack bottom    [A, next child = C]
                [B, no children left after D]
Stack top       [D, not yet finished]
```

After finishing `D`, pop `D`'s frame and return to `B`. Once `B` finishes, pop `B`'s frame and resume `A` to process `C`. That is LIFO over **suspended work**, rather than LIFO over opening brackets.

**Note:** a data stack (*stack ADT*) is not identical to the **call stack** (the function-call state area managed by the runtime). You can implement a data stack via a dynamic array on heap memory and use it to simulate many behaviors of recursive calls.

## 7. Non-Recursive Tree Traversal: Storing Next Child Index in Each Frame

Suppose we have a rooted tree where each node stores an ordered list of children. We want to emit two events:

- `enter(node)`: start processing the node.
- `exit(node)`: finished processing **all** children of the node.

If you store only the node name, upon returning to the parent you may not know which children remain. Thus each frame holds `(node, next_child_index)`.

### 7.1. Algorithm

```text
Push frame (root, 0) onto stack
Record event enter(root)

While stack is not empty:
    (node, i) = top frame
    if i equals number of children of node:
        record exit(node)
        pop frame of node
    else:
        child = i-th child of node
        update top frame to next_child_index = i + 1
        record enter(child)
        push (child, 0)
```

We **increment the parent's next child index before descending into the child**. Thus when the child frame is popped, the parent resumes directly at the next unprocessed child without revisiting old ones.

### 7.2. Python Example

```python
def walk_tree_events(tree, root):
    # Precondition: tree is a finite, acyclic rooted tree;
    # every child appears as a key, and each non-root node has one parent.
    if root not in tree:
        raise KeyError("Root not found")

    events = [("enter", root)]
    # Frame is [node, next_child_index].
    stack = [[root, 0]]

    while stack:
        node, next_child_index = stack[-1]
        children = tree[node]

        if next_child_index == len(children):
            events.append(("exit", node))
            stack.pop()
            continue

        child = children[next_child_index]
        stack[-1][1] = next_child_index + 1
        events.append(("enter", child))
        stack.append([child, 0])

    return events


tree = {
    "A": ["B", "C"],
    "B": ["D"],
    "C": [],
    "D": [],
}

print(walk_tree_events(tree, "A"))
# [('enter', 'A'), ('enter', 'B'), ('enter', 'D'),
#  ('exit', 'D'), ('exit', 'B'), ('enter', 'C'),
#  ('exit', 'C'), ('exit', 'A')]
```

Each node's frame stores two pieces of data: the **node being processed** and the **next child index**. The stack guarantees the deepest active frame sits on top. The output enters each node before visiting its children and exits it after all children finish.

### 7.3. Invariants and Complexity

Throughout the loop:

1. The stack holds a **path from the root to the deepest active node**.
2. In each frame `(node, i)`, children at indices **less than `i`** have already been selected for processing; `i` is the next position to select. Children from **`i` onward** have not yet been selected.
3. When a child frame is popped, the parent keeps its progress intact to continue.
4. A node can emit `exit` only after all its children have completed.

For a tree with `V` nodes and `E = V - 1` edges, we push and pop once per node and inspect each parent–child link once. **Time is `O(V + E) = O(V)`**. The frame stack size follows **tree height `h`**, i.e., `O(h)`; however, the `events` list in the example stores **`2V` events**, making the function's **total auxiliary space `O(h + V)`**. Streaming/yielding events via a generator instead of collecting them all can cut output storage depending on the API.

Tree height counts nodes along the longest path. For a degenerate chain-like tree, `h = V`; for a balanced tree, `h` is typically much smaller.

## 8. When the Data Is a Graph: Visited State Must Be Added

The previous example assumed a **tree**: acyclic, with each child reachable via a single path. In a **graph**, a vertex may have multiple incoming paths or edges leading back to a vertex already on the stack. Blindly pushing every neighbor can cause infinite loops or duplicate work.

We can track vertex states:

- `WHITE = 0`: undiscovered.
- `GRAY = 1`: discovered and currently on the active path.
- `BLACK = 2`: completely processed, no longer on the stack.

Colors represent **algorithmic states**, not graphics data. A vertex transitions `WHITE → GRAY` when processing starts, and `GRAY → BLACK` when finished. In directed depth-first traversal, an edge into a `GRAY` vertex indicates a **directed cycle**, assuming DFS preconditions hold.

### 8.1. Iterative DFS with Neighbor-Index Frames

```python
WHITE, GRAY, BLACK = 0, 1, 2

def dfs_graph_events(adj, start):
    # Precondition: every neighbor is a key in adj.
    if start not in adj:
        raise KeyError("Start vertex does not exist")

    color = {node: WHITE for node in adj}
    color[start] = GRAY
    events = [("enter", start)]
    stack = [[start, 0]]

    while stack:
        node, next_index = stack[-1]
        neighbors = adj[node]

        if next_index == len(neighbors):
            color[node] = BLACK
            events.append(("exit", node))
            stack.pop()
            continue

        neighbor = neighbors[next_index]
        stack[-1][1] = next_index + 1
        if color[neighbor] == WHITE:
            color[neighbor] = GRAY
            events.append(("enter", neighbor))
            stack.append([neighbor, 0])

    return events


graph = {
    "A": ["B", "C"],
    "B": ["C"],
    "C": ["A"],
}
print(dfs_graph_events(graph, "A"))
# [('enter', 'A'), ('enter', 'B'), ('enter', 'C'),
#  ('exit', 'C'), ('exit', 'B'), ('exit', 'A')]
```

When `C` encounters `A` again, `color["A"] == GRAY`, so `A` is not pushed again. The algorithm traverses the **component reachable from `start`**; to traverse a disconnected graph, launch a DFS from each remaining `WHITE` vertex.

With an adjacency list of a finite graph, processing from one root takes `O(V_r + E_r)` time, where `V_r` is reachable vertices and `E_r` is outgoing edge entries from them. The `color` map holds an entry for **every vertex key in `adj`**, i.e., `O(V)`; the stack holds at most `O(V_r)` frames, and the result list has `O(V_r)` events. When `V_r = V`, time becomes `O(V + E)`.

**Compared to BFS:** DFS uses a **stack** to prioritize the newest branch, whereas BFS uses a **queue** to process by distance layers in unweighted graphs. Swapping a stack for a queue is not merely an API swap; it changes the **order and meaning** of traversal.

## 9. Saving State for Undo and Backtracking

### 9.1. Undo: Remembering State Before Modifying

When an operation modifies an object's state, you can push **undo information** onto a stack before mutating. On **undo**, pop the most recent entry and restore it:

```python
document = {"title": "Draft"}
undo_stack = []

def set_title(new_title):
    undo_stack.append(document["title"])  # Save old state
    document["title"] = new_title

def undo_title():
    if not undo_stack:
        raise IndexError("No changes to undo")
    document["title"] = undo_stack.pop()


set_title("Chapter 1")
set_title("Chapter 1 - edited")
print(document["title"])    # Chapter 1 - edited
undo_title()
print(document["title"])    # Chapter 1
undo_title()
print(document["title"])    # Draft
```

This example is simple because it tracks only a **single immutable string field**. In real applications, undo may store an **inverse command**, before/after records, or snapshots depending on recovery needs. If state holds a mutable object and you only push a **reference** to it, the object can still be mutated in place and the undo entry ceases to be an independent snapshot. In that case, copy the retained data or record explicit deltas.

**Limitations:** a one-way undo stack alone does not support redo, atomic transactions, multi-user synchronization, or crash recovery after process restart. Redo usually needs a second stack or a command history with a cursor. Clearing redo history on a new edit after undo is a common **application rule**, not a stack invariant.

### 9.2. Backtracking: Storing Choices and Return Paths

In pathfinding, combination generation, or maze solving, each decision may need a frame holding the **current choice** and **next option to try**. When the current branch fails, pop to return to the immediately preceding state.

```text
Frame:
    state = current state
    next_choice = index of next option
    restore_info = info to revert applied changes

If options remain:
    update next_choice in current frame
    apply option
    push frame for new state
If no options remain:
    pop current frame
    revert changes if needed
```

When branches share mutable objects, **restoring state** after each attempt is mandatory so other branches stay uncorrupted. Ways to do this include storing inverse actions, suitable snapshots, or using immutable data structures.

### 9.3. Recognizing Two Kinds of Data Stored on a Stack

| Application | What does each stack item hold? | When to push? | When to pop? |
| --- | --- | --- | --- |
| Bracket checking | Opening bracket, position | Encounter opening bracket | Encounter matching closing bracket |
| Tree DFS | Node, next child index | Start processing node | All children finished |
| Graph DFS | Vertex, next edge index | Discover `WHITE` vertex | Finish adjacent edges |
| Undo | Old state or inverse command | Before applying edit | Undo requested |
| Backtracking | State, remaining options, restoration info | Enter a branch | Branch finished or failed |

The common thread is not that every stack holds the same kind of item, but that **the newest unfinished task must be resolved before returning to earlier tasks**.

## 10. Comparing Dynamic-Array and Linked-List Stacks

| Criterion | Dynamic-array stack | Singly linked list stack |
| --- | --- | --- |
| Top position | Usually end of array | Usually head node |
| `push` | `O(1)` amortized; resize can be `O(n)` | `O(1)` when node allocation succeeds |
| `pop`, `peek` | Usually `O(1)` | `O(1)` |
| Extra space | Spare capacity and array metadata | `next` pointer and per-node allocation overhead |
| Memory locality | Usually favorable due to contiguous slots | Nodes may be scattered |
| Capacity limits | Dependent on capacity, expandable | Dependent on memory and allocation policy |
| When suitable | General algorithmic stacks, end-of-sequence operations | When using node pools or needing specific implementation traits |

**A stack is not the call stack memory region.** An algorithmic stack can live in a dynamically allocated array on the heap. Recursive function calls, conversely, use the runtime-managed call stack with different depth limits and rules. Using an explicit stack lets you control stored frame fields and bypass certain recursion-depth limits, without eliminating the memory needed to retain state.

### When Can a Stack Be the Wrong Choice?

- If the problem must **serve the oldest request first**, that is **FIFO**—use a **queue**.
- If you need to **pick work by priority**, consider a **heap/priority queue**, not LIFO.
- If you need fast **key lookup** of a task, combine a hash table; a stack alone does not support `O(1)` lookup by key.
- If you need arbitrary random access by index, an array is the more direct foundation.
- In graph processing, a stack is only the **traversal coordinator**; adjacency lists, state arrays, and other structures are still necessary.

## 11. Common Mistakes When Applying Stacks

### Mistake 1 — Counting Only Opening and Closing Brackets

`([)]` has matching counts yet invalid pairing order. Use a stack to check the exact **opening bracket type on top**.

### Mistake 2 — Popping When the Stack Is Empty

Seeing `)` right at the start of a string has no matching opener. Check non-empty **before peeking/popping**, or the program may raise a runtime error instead of a meaningful syntax error.

### Mistake 3 — Checking Only Mid-Scan and Forgetting the End of the String

`(([]` shows no "bad" closer mid-scan, yet unclosed openers remain. Always check that the stack is empty **after the loop**.

### Mistake 4 — Matching Against an Opener Deeper Than the Top

For `([)]`, never skip `[` to match `)` with `(`. That breaks nesting rules and accepts invalid syntax.

### Mistake 5 — Checking Source-Code Brackets Without Tokenizing

Brackets in string literals, comments, or escapes may not be structural brackets. The example validator above **suits abstract character strings only** and does not replace a language parser.

### Mistake 6 — Storing Only the Node Without Storing Progress

In DFS where remaining children must be resumed later, storing only `node` can cause the program to **revisit finished children** or fail to detect when all children are done. Frames need `next_child_index` or equivalent state.

### Mistake 7 — Forgetting Visited State in Graphs

A stack does not prevent cycles on its own. Use `visited` or `WHITE/GRAY/BLACK` and mark **before pushing** new vertices to prevent duplicate pushes.

### Mistake 8 — Confusing Stack Space With Total Algorithm Space

Tree DFS may need only `O(h)` frames, yet the tree itself, `visited` arrays, or result lists still exist. Account for **all concurrently retained structures**, not just stack frames.

### Mistake 9 — Storing Mutable References as "Snapshots"

If an undo entry references the same list the program keeps mutating, popping it will not restore the old state. Decide explicitly between **shallow copy, deep copy, immutability, or inverse commands** based on your data.

### Mistake 10 — Sharing a Mutable Stack Across Threads Without Synchronization

LIFO does not automatically guarantee **thread safety**. When multiple threads push/pop on a shared mutable structure, use a concurrent API or proper synchronization.

## 12. How to Test a Stack-Based Solution

### 12.1. Bracket-Checking Test Cases

| Test category | Input | Expected |
| --- | --- | --- |
| Empty | `""` | Valid |
| Single pair | `"()"` | Valid |
| Multiple independent types | `"()[]{}"` | Valid |
| Multi-level nesting | `"{[()]}"` | Valid |
| Extra closer | `")"` | Invalid |
| Missing closer | `"([{"` | Invalid |
| Wrong type at top | `"([)]"` | Invalid |
| Other characters | `"x + (y * [z])"` | Valid per ignore-other-chars convention |
| Bracket inside quoted string | `'print(")")'` | Invalid under raw char check; language parser differs |

You can add **property-based checks**:

- Wrapping a valid bracket string `s` in `(s)`, `[s]`, or `{s}` still yields a valid string.
- Concatenating two valid bracket strings still yields a valid string.
- Changing one closing bracket in a balanced string to a non-matching type must be caught as invalid.

These properties help generate diverse test inputs, though they **do not replace** explicit boundary tests and error-position assertions.

### 12.2. State-Saving DFS Test Cases

Test:

1. Single-node tree: must emit `enter` then `exit` for that node.
2. Chain-shaped tree: frame stack grows up to node count.
3. Multi-child tree: `enter/exit` order must reflect child list order.
4. Leaf node: popped right after entering since no children exist.
5. Cyclic graph: a vertex must never be pushed endlessly.
6. Disconnected graph: starting from one root visits only reachable vertices unless an outer loop starts from unvisited roots.
7. Consecutive undo entries: each undo must restore the state **immediately before the most recent edit**.

## 13. Workflow for Choosing a Stack and Designing State Frames

When tackling a problem with nested operations or resumable progress:

1. **Check ordering rules.** Must the newest task finish before pending older work? If so, LIFO is a strong candidate.
2. **Define stack items.** Is an opening bracket enough, or `(bracket, position)`? Is a tree node enough, or `(node, next_child)`?
3. **State the invariant.** After each step, what exact pending work does the stack describe?
4. **Specify push/pop conditions.** When is an item created? When is it ready to finish? How is popping when empty handled?
5. **Control mutable data.** Do frames hold values, live references, or snapshots? How does that affect undo/backtracking?
6. **Analyze cost.** How many times is each item pushed/popped? What is max depth? Are there `visited`, queues, or output lists to count in space?
7. **Test boundaries.** Empty input, mismatched brackets, cyclic graphs, deep trees, and empty undo history.

## 14. Self-Check Exercises

**Exercise 1 — Stack trace.** For `"{(a+[b])}"`, write the stack after each bracket character and state the final result.

**Exercise 2 — Error classification.** Using the rules in this lesson, find the first error kind and 0-based position for `"]"`, `"([)]"`, `"(()"`, and `"()}"`. If opening brackets remain at the end, which position does `check_brackets` report?

**Exercise 3 — Proof of correctness.** State the stack invariant after scanning `k` characters of a bracket string. Use it to explain why the string is valid when scanning finishes with an empty stack.

**Exercise 4 — Complexity.** Given a string of length `n` with maximum nesting depth `d`, analyze time and space of bracket checking. When does space reach `Θ(n)`?

**Exercise 5 — DFS frames.** Tree `A → [B, C]`, `B → [D, E]`, with `C, D, E` as leaves. Write the `enter/exit` event list in order, and note `A`'s frame progress right after `B` finishes.

**Exercise 6 — Cyclic graph.** Given adjacency list `{0: [1], 1: [2], 2: [0]}`, what happens if iterative DFS has no `visited` or colors? Explain the meaning of `GRAY` when revisiting `0` from `2`.

**Exercise 7 — Undo.** An app pushes a reference to a list onto `undo_stack`, then keeps mutating that same list. Why can't the stack item serve as an old-state snapshot? Suggest at least two redesigns.

**Exercise 8 — Choosing a structure.** For three systems—undo history, a FIFO job processor, and a priority-based task scheduler—pick stack, queue, or priority queue respectively and explain the **ordering invariant** of each.

**Exercise 9 — Extension.** Design a bracket checker for a language with string literals and comments. Outline what the lexer step must do so only **structurally meaningful** bracket tokens reach the stack; a full parser is not needed.

### Reference Hints

- **Exercise 2:** `"]"`: `unexpected_closing` at 0; `"([)]"`: `mismatched_closing` at 2; `"(()"`: `unclosed_opening` at 0; `"()}"`: `unexpected_closing` at 2.
- **Exercise 4:** time `O(n)`, stack space `O(d)`, and `d = n` when all characters are opening brackets.
- **Exercise 5:** `enter A, enter B, enter D, exit D, enter E, exit E, exit B, enter C, exit C, exit A`. When `B` finishes, `A`'s frame has `next_child_index = 1` to process `C`.
- **Exercise 6:** without visited tracking, it pushes `0 → 1 → 2 → 0` indefinitely. `GRAY` means the vertex lies on the current active path.

## 15. Takeaways

**A stack** preserves **LIFO** ordering: the newest unfinished task sits on top. In bracket validation, the stack stores **unmatched opening brackets**; each closing bracket is checked against the top, and the string is valid only if no mismatch/extra closer occurs and the stack ends empty. In trees, graphs, or backtracking, each stack entry can be a **state frame** holding a node, progress, intermediate results, and restoration info; popping returns to the prior task. To use a stack correctly, specify **invariants**, push/pop timing, cycle detection, depth-based space cost, and mutability of stored data.
