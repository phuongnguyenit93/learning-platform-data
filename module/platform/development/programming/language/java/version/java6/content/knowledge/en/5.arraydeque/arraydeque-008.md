# ArrayDeque Applications: Tree Traversal, Expression Evaluation, and Action History

## 1. One structure, three ways to manage work

When traversing a tree, we must remember nodes to process next. When evaluating an expression, we must hold intermediate results. When supporting undo, we must store previous states. All three problems need a temporary store with **explicit retrieval order**.

`ArrayDeque<E>` is an implementation of a double-ended queue (`Deque<E>`). The algorithmic choice lies not in the class name, but in how both ends are used:

| Problem | Element retrieval rule | Main operations |
| --- | --- | --- |
| Breadth-first tree traversal, BFS | First in, first out — FIFO | `addLast` and `removeFirst` |
| Depth-first tree traversal, DFS | Last in, first out — LIFO | `push` and `pop` |
| Postfix expression evaluation | Most recent result used first | `push` and `pop` |
| Undo/Redo | Most recent change handled first | Two stacks with `push` and `pop` |

In this lesson, **head** is the `First` side; `push` adds to the head and `pop` removes from the head. When used as a queue, add at the tail and remove at the head. Do not mix conventions partway through.

The examples use Java 17 or later syntax and work on modern JDKs. They focus on single-threaded algorithms with no dependency on web environments or frameworks.

## 2. Tree traversal: queue for BFS, stack for DFS

Consider a tree with children ordered left to right:

```text
        A
      /   \
     B     C
    / \     \
   D   E     F
```

### 2.1. BFS: processing level by level

BFS (breadth-first search) processes the root, then nodes one edge from the root, then two edges, and so on.

Procedure:

1. Enqueue the root at the tail.
2. Remove a node from the head and process it.
3. Enqueue that node's children in order at the tail.
4. Repeat until the queue is empty.

Invariant to maintain: **a node discovered earlier must be processed earlier**.

| Node just processed | Queue after adding children, head → tail | Result |
| --- | --- | --- |
| None yet | `[A]` | `[]` |
| A | `[B, C]` | `[A]` |
| B | `[C, D, E]` | `[A, B]` |
| C | `[D, E, F]` | `[A, B, C]` |
| D, then E, then F | Finally `[]` | `[A, B, C, D, E, F]` |

BFS is well suited for finding an item at the level closest to the root, level-order tree traversal, or finding the fewest steps on a graph where every edge has equal cost. If finding paths on a graph with varying weights, plain FIFO order does not guarantee the minimum total-cost path.

To output each level separately, capture `int levelSize = pending.size()` before the level-processing loop, then dequeue exactly `levelSize` nodes. Children added during the loop belong to the next level; do not use the changing size as the bound for the current level's loop.

### 2.2. DFS: going deep down one branch first

DFS (depth-first search) uses a stack to remember pending branches. This example is **preorder**: process the current node before its subtrees.

Procedure:

1. Push the root onto the stack.
2. Pop the top node and process it.
3. Push its children onto the stack.
4. Repeat until the stack is empty.

Under the convention of traversing left to right, you must **push children from right to left**. At node A, push C first and then B; B sits on top and is popped first.

```text
Top on the left:
[A]
pop A, push C, push B  -> [B, C]
pop B, push E, push D  -> [D, E, C]
pop D                 -> [E, C]
pop E                 -> [C]
pop C, push F         -> [F]
pop F                 -> []
Result: A, B, D, E, C, F
```

If you push B and then C, the program is still DFS but explores branch C first. That is a change in traversal order, not a bug in `ArrayDeque`.

An explicit stack avoids creating a recursive call for every node of a very deep tree. However, it still consumes memory and does not automatically solve all large-tree issues. Postorder, such as computing directory sizes after knowing child sizes, requires storing extra "already revisited node" state or a different structure; renaming a preorder function to postorder does not change the algorithm.

### 2.3. Input preconditions and cost

The examples below assume the input is a **proper tree**: no cycles, and every node except the root has exactly one parent. `Node` has a child list containing no `null` elements; a `null` root represents an empty tree.

If the data is a graph, a node can be encountered along multiple paths. You must add a `visited` set keyed by a stable identifier. For BFS, mark visited as soon as a node is enqueued so the same node is not queued multiple times. Do not use a display name as the key if names can collide. Do not use recursive structural equality of a cyclic node as a graph-identification mechanism.

For n tree nodes, each node is added and removed once, so time is O(n) given amortized constant-time two-ended operations. BFS holds the pending frontier, of size O(w) in big-O terms, where w is the maximum width of the tree. The preorder DFS below pushes all children, so it can hold O(n) pending nodes in the worst case for a high-branching tree; do not claim O(h) space for every tree. Specifically for binary trees, pending nodes in this DFS are O(h), where h is height.

Both methods also build an O(n) result list. When you only need to process each node, you can invoke an in-place callback and omit the result list to reduce output memory.

## 3. Expression evaluation: stack holds intermediate results

### 3.1. Why choose postfix expressions?

Familiar infix expressions place operators in the middle, such as `20 - 3 * 2`. The corresponding postfix expression is:

```text
20 3 2 * -
```

Each operator follows its two operands. Evaluation order is already encoded in the token sequence, so a postfix evaluator does not need to check multiplication-before-subtraction precedence or parse parentheses.

**Scope of the evaluator in this lesson:** `int` integers, whitespace-separated tokens, four binary operators `+`, `-`, `*`, `/`. Negative numbers like `-7` are a single numeric token; a standalone `-` token is binary subtraction. This is not an infix parser: it does not accept `20-3*2`, parentheses, variables, decimals, or unary operators written as separate tokens.

### 3.2. Evaluation rules and operand order

- On a number: push the number onto the stack.
- On an operator: requires at least two values; pop **right first, left second**.
- Compute `left operator right`, then push the result back.
- When tokens end: exactly one value must remain.

With top on the left:

| Token | Action | Stack |
| --- | --- | --- |
| `20` | Push 20 | `[20]` |
| `3` | Push 3 | `[3, 20]` |
| `2` | Push 2 | `[2, 3, 20]` |
| `*` | `left=3`, `right=2`, push 6 | `[6, 20]` |
| `-` | `left=20`, `right=6`, push 14 | `[14]` |

Swapping the two `pop` calls turns `20 - 6` into `6 - 20`. This bug can be masked if you only test addition and multiplication; always include subtraction and division test cases.

Invariant: the stack stores results of completed subexpressions not yet consumed by a subsequent operator. Each binary operator decreases the element count by one after evaluation.

### 3.3. Input validation and arithmetic

The evaluator must distinguish:

| Input | Problem |
| --- | --- |
| Empty string | No expression |
| `2 +` | Missing operands |
| `1 2` | Extra operands at end |
| `2 x +` | Token outside the grammar |
| `4 0 /` | Division by zero |
| `2147483647 1 +` | Result overflows `int` range |

In the program, `Math.addExact`, `subtractExact`, and `multiplyExact` detect overflow via `ArithmeticException`. Division checks separately for a zero divisor and `Integer.MIN_VALUE / -1`. `Integer.parseInt` also rejects numeric tokens outside `int` range with `NumberFormatException`, a subclass of `IllegalArgumentException`. See the [Math documentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Math.html) for exact arithmetic method contracts.

`int` division truncates toward zero: `-7 / 2` is `-3`. When business rules require decimals or different precision, you must choose appropriate numeric types and rounding rules; changing the stack implementation alone is not enough.

With t tokens, postfix evaluation takes O(t) stack operations and O(t) space in the worst case. If counting splitting and scanning the input string, total character count must also be factored in. The program uses a local stack, so an invalid expression never leaves a shared stack in a partial state.

To accept infix expressions, you need a separate parsing step—for example, using an operator stack to convert to postfix while handling precedence, associativity, and parentheses before invoking this evaluator.

## 4. Action history: two stacks for Undo/Redo

### 4.1. State model

The example is a small text editor with:

- `text`: current content.
- `undo`: prior states; most recent at the top.
- `redo`: states restorable after undoing; the next state to redo at the top.

We store **state snapshots** as immutable `String`s. This is easy to verify: stored elements cannot be mutated via another reference.

Transitions:

| Action | State transition |
| --- | --- |
| Edit text | Push current onto `undo`, set new text, clear `redo` |
| Undo | If `undo` non-empty: push current onto `redo`, pop top of `undo` as current |
| Redo | If `redo` non-empty: push current onto `undo`, pop top of `redo` as current |
| Undo/Redo when empty | Return `false`, leave state unchanged |

Editing to the exact current content is treated as a no-op; the example neither adds history nor clears `redo`.

### 4.2. Why must a new edit clear Redo?

Suppose we progressed through:

```text
"" -> "a" -> "ab" -> "abc"
```

Undo brings current back to `"ab"`, while `"abc"` sits atop `redo`. If the user edits to `"abX"`, they have created a new branch. The `"abc"` version belongs to the old branch, so a linear history mechanism must clear `redo`.

Keeping `redo` would make the "redo" button jump to a state no longer continuing from the action just performed. A tree-structured history system can retain branches, but needs a different data model; these two stacks model linear history.

### 4.3. Memory limits and correctness

`History(3)` retains at most three saved history steps, not counting the current state. When a new edit pushes `undo` past the limit, remove the element at the **bottom** of the stack—the oldest state.

Undo/Redo only moves one state between the two sides, so the total count `undo.size() + redo.size()` does not grow. A new edit clears `redo`, pushes one state onto `undo`, and trims the oldest if needed; total entries still never exceed the limit.

Limiting step count does not mean limiting byte count. With at most k snapshots and each text up to length s, history memory can reach O(k × s), excluding the current state and string storage details. `ArrayDeque` only holds references; it does not compress text or automatically copy objects.

If states are mutable objects, you must deep-copy adequately or use immutable states. Pushing the same mutable object repeatedly usually causes the entire history to point to the latest state.

For large documents, you can store commands or diffs instead of the entire text. That requires designing inverse operations, grouping small edits, and handling command failures. Undoing in memory also does not reverse emails sent, services called, or writes to external systems; such actions require separate business contracts.

## 5. Complete program

Save with the exact filename **ArrayDequeApplications.java**. The program combines three algorithmically independent examples; `main` simply constructs data and prints results for verification.

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.List;
import java.util.Objects;

public class ArrayDequeApplications {
    record Node(String name, List<Node> children) {
        Node {
            Objects.requireNonNull(name);
            children = List.copyOf(children);
        }
    }

    static List<String> bfs(Node root) {
        List<String> order = new ArrayList<>();
        if (root == null) return order;
        Deque<Node> pending = new ArrayDeque<>();
        pending.addLast(root);
        while (!pending.isEmpty()) {
            Node current = pending.removeFirst();
            order.add(current.name());
            for (Node child : current.children()) {
                pending.addLast(child);
            }
        }
        return order;
    }

    static List<String> dfsPreorder(Node root) {
        List<String> order = new ArrayList<>();
        if (root == null) return order;
        Deque<Node> pending = new ArrayDeque<>();
        pending.push(root);
        while (!pending.isEmpty()) {
            Node current = pending.pop();
            order.add(current.name());
            List<Node> children = current.children();
            for (int i = children.size() - 1; i >= 0; i--) {
                pending.push(children.get(i));
            }
        }
        return order;
    }

    static int divideChecked(int left, int right) {
        if (right == 0) throw new ArithmeticException("Division by zero");
        if (left == Integer.MIN_VALUE && right == -1) {
            throw new ArithmeticException("Integer overflow");
        }
        return left / right;
    }

    static int evaluatePostfix(String expression) {
        Objects.requireNonNull(expression);
        String input = expression.strip();
        if (input.isEmpty()) {
            throw new IllegalArgumentException("Empty expression");
        }
        Deque<Integer> values = new ArrayDeque<>();
        for (String token : input.split("\\s+")) {
            boolean operator = switch (token) {
                case "+", "-", "*", "/" -> true;
                default -> false;
            };
            if (!operator) {
                if (!token.matches("[+-]?[0-9]+")) {
                    throw new IllegalArgumentException("Invalid token: " + token);
                }
                values.push(Integer.parseInt(token));
                continue;
            }
            if (values.size() < 2) {
                throw new IllegalArgumentException("Missing operands");
            }
            int right = values.pop();
            int left = values.pop();
            int result = switch (token) {
                case "+" -> Math.addExact(left, right);
                case "-" -> Math.subtractExact(left, right);
                case "*" -> Math.multiplyExact(left, right);
                case "/" -> divideChecked(left, right);
                default -> throw new AssertionError(token);
            };
            values.push(result);
        }
        if (values.size() != 1) {
            throw new IllegalArgumentException("Extra operands");
        }
        return values.pop();
    }

    static final class History {
        private final int limit;
        private final Deque<String> undo = new ArrayDeque<>();
        private final Deque<String> redo = new ArrayDeque<>();
        private String text = "";

        History(int limit) {
            if (limit < 1) throw new IllegalArgumentException("Invalid limit");
            this.limit = limit;
        }

        String text() {
            return text;
        }

        void setText(String next) {
            Objects.requireNonNull(next);
            if (next.equals(text)) return;
            undo.push(text);
            if (undo.size() > limit) undo.removeLast();
            text = next;
            redo.clear();
        }

        boolean undo() {
            if (undo.isEmpty()) return false;
            redo.push(text);
            text = undo.pop();
            return true;
        }

        boolean redo() {
            if (redo.isEmpty()) return false;
            undo.push(text);
            text = redo.pop();
            return true;
        }
    }

    static void showRejected(String expression) {
        try {
            evaluatePostfix(expression);
            throw new AssertionError("Expression should have failed");
        } catch (IllegalArgumentException | ArithmeticException ex) {
            System.out.println(expression + " -> " + ex.getClass().getSimpleName());
        }
    }

    public static void main(String[] args) {
        Node root = new Node("A", List.of(
                new Node("B", List.of(
                        new Node("D", List.of()),
                        new Node("E", List.of()))),
                new Node("C", List.of(new Node("F", List.of())))));
        System.out.println("BFS: " + bfs(root));
        System.out.println("DFS: " + dfsPreorder(root));
        System.out.println("Postfix: " + evaluatePostfix("20 3 2 * -"));
        System.out.println("Division: " + evaluatePostfix("-7 2 /"));
        showRejected("2 +");
        showRejected("1 2");
        showRejected("4 0 /");
        showRejected("2147483647 1 +");

        History history = new History(3);
        history.setText("a");
        history.setText("ab");
        history.setText("abc");
        System.out.println("Current: " + history.text());
        history.undo();
        System.out.println("Undo: " + history.text());
        history.redo();
        System.out.println("Redo: " + history.text());
        history.undo();
        history.setText("abX");
        System.out.println("New edit: " + history.text());
        System.out.println("Redo available: " + history.redo());
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac -encoding UTF-8 ArrayDequeApplications.java
java ArrayDequeApplications
```

Expected output:

```text
BFS: [A, B, C, D, E, F]
DFS: [A, B, D, E, C, F]
Postfix: 14
Division: -3
2 + -> IllegalArgumentException
1 2 -> IllegalArgumentException
4 0 / -> ArithmeticException
2147483647 1 + -> ArithmeticException
Current: abc
Undo: ab
Redo: abc
New edit: abX
Redo available: false
```

`record Node` and `List.copyOf` keep the tree example's data stable. The methods accept a null root before inserting into the deque. `History` encapsulates the state and both stacks internally, so callers cannot mutate one side of the history and break the relationship between them.

## 6. Common mistakes and self-checks

| Mistake | Consequence | Fix |
| --- | --- | --- |
| BFS uses `push/pop` | Switches to LIFO order | Lock in `addLast/removeFirst` pair |
| DFS pushes left child first | Right branch is traversed first | Push children in reverse order |
| Add `null` to mark a level | `NullPointerException` | Use `levelSize` or a valid marker object |
| Call `pop` when empty | `NoSuchElementException` | Check invariants or check emptiness first |
| Swap operands for subtraction/division | Wrong result even if add/multiply pass | Pop right first, left second |
| Skip checking final size of expression | Ignores leftover operands | Require exactly one result |
| Undo only changes `text` | No state left for Redo | Move current state onto the opposite stack |
| New edit keeps `redo` | Redo jumps to old history branch | Clear `redo` upon a new change |
| Assume capacity constructor is a limit | History grows past expectation | Enforce business cap explicitly |
| Share deque across threads without sync | Breaks algorithmic correctness | Keep single-thread ownership or synchronize the full transition |

`ArrayDeque` grows capacity automatically, prohibits `null`, and is not safe for concurrent access across multiple threads without synchronization. Adding/removing at both ends has amortized constant cost; searching or removing by value has linear cost. Do not rely on fail-fast iterators to guarantee synchronization. See [ArrayDeque API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ArrayDeque.html) and [Deque API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Deque.html) for head/tail operation pairs.

Replacing the deque with a concurrent structure does not make the entire Undo/Redo operation atomic either: that operation also transfers state between two deques and a `text` variable. You must protect the entire transition, or let a single thread own the history.

## 7. Practice with verification criteria

1. **Add node G as the second child of C.** BFS must yield `[A, B, C, D, E, F, G]`; left-to-right preorder DFS must yield `[A, B, D, E, C, F, G]`.
2. **Split BFS output by level.** For the initial tree, the result must be `[[A], [B, C], [D, E, F]]`. Level size must be captured before adding children.
3. **Test the postfix evaluator.** `8 3 -` gives 5, `3 8 -` gives -5, `8 3 /` gives 2; blank strings, `1 2 + +`, `1 2 3 +`, and `2 x +` must be rejected. `-2147483648 -1 /` must report overflow.
4. **Test bounded history.** Create `History(2)` and edit successively to `"a"`, `"ab"`, `"abc"`. Two Undos return to `"ab"` and then `"a"`; a third returns `false`, not going back to the empty string because that snapshot was evicted.
5. **Test branching and no-op edits.** After Undo, calling `setText` with the exact current content leaves Redo available; calling with new content must make Redo return `false`.

When solving a new problem, write down clearly **what element is added, at which end, when it is removed, and which invariants must hold** before choosing deque methods. That is the foundation for using the same `ArrayDeque` across many algorithms while staying in control of order and state.
