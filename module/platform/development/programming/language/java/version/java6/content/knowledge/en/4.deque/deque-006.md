# push, pop, and Representing a Stack with Deque

## 1. A Stack Needs a Single Top

A stack processes elements on the **last-in, first-out** principle — LIFO (Last-In-First-Out).

If we push A, B, C onto a stack in turn:

```text
Top
   C   ← removed first
   B
   A   ← pushed earliest
Bottom
```

We do not pick an arbitrary element from the middle to remove. The interface of the stack model centers on the top:

- `push(e)`: places e onto the top.
- `pop()`: takes and removes the element at the top.
- `peek()`: inspects the element at the top without removing it.

In Java, this model can be represented using `Deque<E>`. When using `Deque`'s stack names, **the top is the front of the deque**. The current specification maps `push` to `addFirst`, `pop` to `removeFirst`, and `peek` to `peekFirst`. See [Deque: using as a stack](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Deque.html).

## 2. Convention: The Front of the Deque Is the Top

We draw the deque from front → back:

```text
top/head
   ↓
 [C, B, A]
        ↑
      bottom
```

API mapping:

| Stack operation | Equivalent operation on Deque | Effect |
| --- | --- | --- |
| `push(e)` | `addFirst(e)` | Inserts at front |
| `pop()` | `removeFirst()` | Returns and removes front element |
| `peek()` | `peekFirst()` | Returns front element without removing |
| `isEmpty()` | Empty check | Leaves contents unchanged |
| `size()` | Element count | Does not remove elements |

Starting from an empty deque:

| Statement | State from top to bottom | Notable return value |
| --- | --- | --- |
| `push("A")` | `[A]` | `push` returns `void` |
| `push("B")` | `[B, A]` | |
| `push("C")` | `[C, B, A]` | |
| `peek()` | `[C, B, A]` | C |
| `pop()` | `[B, A]` | C |
| `pop()` | `[A]` | B |

Inserting and removing at the same end creates LIFO. If one side is changed to the back of the deque without updating the convention, the algorithm can inadvertently switch to FIFO.

Do not think the rightmost element when printed is always the top. With `Deque`'s standard `push`/`pop` names, the front element is the top.

## 3. Choosing Declaration Type and Implementation

A common declaration in a single-threaded program:

```java
Deque<String> stack = new ArrayDeque<>();
```

This snippet needs imports for `java.util.Deque` and `java.util.ArrayDeque`.

- `Deque` expresses the public operations needed.
- `ArrayDeque` is a growable implementation suited for many in-memory stack scenarios.
- The object is not inherently safe when modified concurrently by multiple threads.
- `ArrayDeque` forbids `null`.
- Internal array width or resizing behavior is not part of the top/bottom model an algorithm should depend on.

The public characteristics of the implementation are documented in [ArrayDeque](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/ArrayDeque.html).

If a class must guarantee callers only use `push`/`pop`/`peek`, it can wrap the `Deque` behind a small stack API rather than returning the `Deque` directly. The `Deque` type still permits back or middle operations through other API methods; the managing class itself must uphold the stack convention.

There is no need to subclass a collection just to get stack behavior.

## 4. Empty State, null, and Capacity Limits

On an empty deque:

```text
pop()  → throws NoSuchElementException
peek() → returns null
```

Because `ArrayDeque` does not store `null`, a `null` return from `peek` indicates there is currently no element on top.

If you want "try to pop top; return `null` if none", use `pollFirst()`. It removes from the same end as `pop` but differs in how it reports empty.

Do not auto-unbox a possibly `null` `peek` result:

```java
Integer top = numbers.peek();
```

This is an integration snippet with `Deque<Integer> numbers`; check for `null` before using it as an `int`. Writing `int top = numbers.peek()` when empty can cause a `NullPointerException` from unboxing, rather than `NoSuchElementException` from `pop`.

`push(null)` on `ArrayDeque` is an element error, not an empty- or full-stack signal.

With a capacity-bounded implementation, `push` can throw `IllegalStateException` when unable to insert due to fullness, just like `addFirst`. `ArrayDeque` has no maximum limit set by its constructor argument; do not use `new ArrayDeque<>(n)` as a stack capped at `n` elements.

## 5. Program Demonstrating push/pop and a Stack-Based Algorithm

The example has two parts:

1. Storing operation names to observe top/bottom order.
2. Checking nested bracket pairs using a stack holding opening brackets.

The name-storing part only demonstrates order; it does not undo side effects of operations named "open", "edit", "save".

The bracket checker accepts only `( ) [ ] { }` and whitespace. Any other character throws `IllegalArgumentException`; this is not a parser for Java code, quoted strings, or a full expression language.

Save as `StackModelDemo.java`:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.List;
import java.util.NoSuchElementException;

public class StackModelDemo {
    static boolean balanced(String text) {
        Deque<Character> openings = new ArrayDeque<>();
        for (int i = 0; i < text.length(); i++) {
            char current = text.charAt(i);
            if (current == '(' || current == '[' || current == '{') {
                openings.push(current);
            } else if (current == ')' || current == ']' || current == '}') {
                if (openings.isEmpty()) {
                    return false;
                }
                char opening = openings.pop();
                boolean matches =
                        (opening == '(' && current == ')')
                        || (opening == '[' && current == ']')
                        || (opening == '{' && current == '}');
                if (!matches) {
                    return false;
                }
            } else if (!Character.isWhitespace(current)) {
                throw new IllegalArgumentException(
                        "Only brackets and whitespace are supported");
            }
        }
        return openings.isEmpty();
    }

    public static void main(String[] args) {
        Deque<String> history = new ArrayDeque<>();
        history.push("open");
        history.push("edit");
        history.push("save");
        System.out.println("stack=" + history);
        System.out.println("top=" + history.peek());
        System.out.println("sizeAfterPeek=" + history.size());
        System.out.println("firstPop=" + history.pop());

        List<String> rest = new ArrayList<>();
        while (!history.isEmpty()) {
            rest.add(history.pop());
        }
        System.out.println("remainingPops=" + rest);
        System.out.println("emptyPeek=" + history.peek());
        try {
            history.pop();
        } catch (NoSuchElementException ex) {
            System.out.println("emptyPop=NoSuchElementException");
        }

        for (String text : List.of("({[]})", "([)]", "(()", ")(", "")) {
            System.out.println("text=\"" + text
                    + "\" balanced=" + balanced(text));
        }
    }
}
```

Compile and run with JDK 17+:

```shell
javac --release 17 -encoding UTF-8 StackModelDemo.java
java StackModelDemo
```

Expected output based on the program path and API contracts:

```text
stack=[save, edit, open]
top=save
sizeAfterPeek=3
firstPop=save
remainingPops=[edit, open]
emptyPeek=null
emptyPop=NoSuchElementException
text="({[]})" balanced=true
text="([)]" balanced=false
text="(()" balanced=false
text=")(" balanced=false
text="" balanced=true
```

The initial stack state is printed from front to back, which is top to bottom under the `push`/`pop` convention.

After `peek`, `size` is still 3. After the first `pop`, `save` is no longer on the stack. The subsequent loop pops `edit` then `open` and leaves the stack empty.

## 6. Why Does a Stack Solve Nested Brackets Correctly?

When encountering a closing bracket, we must match it with the **most recent unmatched opening bracket**, not the earliest opening bracket.

For `({[]})`:

| Character read | Action | Pending opening brackets, top to bottom |
| --- | --- | --- |
| `(` | push opening bracket | `(` |
| `{` | push opening bracket | `{ (` |
| `[` | push opening bracket | `[ { (` |
| `]` | pop `[`, matches `]` | `{ (` |
| `}` | pop `{`, matches `}` | `(` |
| `)` | pop `(`, matches `)` | Empty |

Algorithm invariant:

> After every validly processed character, the stack contains the exact unclosed opening brackets, with the most recent opening bracket on top.

Three failure cases:

1. Encountering a closing bracket while the stack is empty: no matching opening bracket.
2. Closing bracket does not match the type of the opening bracket on top.
3. Reaching the end of input with opening brackets still on the stack.

For example, `([)]` has equal counts of opening and closing brackets yet is still invalid. When encountering `)`, the top is `[`, so nesting is violated. Simply counting brackets cannot detect this.

The empty string is considered balanced: no unmatched closing brackets and no pending opening brackets remain.

For $n$ input characters, each opening bracket is pushed at most once and popped at most once. The algorithm runs in amortized $O(n)$ time with `ArrayDeque` front operations; auxiliary space is at most $O(n)$ when many opening brackets remain unclosed simultaneously.

## 7. In What Context Is Checking Empty Then Calling pop Valid?

Inside `balanced()`, the stack is a local variable and only one thread uses it. Nothing else removes elements in between:

```java
if (openings.isEmpty()) {
    return false;
}
char opening = openings.pop();
```

Therefore, the condition is sufficient to know the next `pop` has an element.

Do not extend this reasoning to a stack shared by multiple consumers. If another thread can remove an element between the two calls, the earlier `isEmpty` check does not guarantee `pop` will still succeed.

Switching to a concurrent implementation only protects individual operations per their contract. When an atomic check-and-remove is needed, use an appropriate operation such as `pollFirst` and handle the absent case, or use a protection mechanism covering the whole condition.

Catching the empty exception does not turn a misused `ArrayDeque` under concurrency into a thread-safe structure.

## 8. Iterating Over a Stack and Popping from a Stack Are Two Different Actions

Given state:

```text
[save, edit, open]
```

- Normal iterator goes front to back: `save`, `edit`, `open`.
- Reverse traversal goes bottom to top: `open`, `edit`, `save`.
- Repeated `pop` takes from the top: `save`, `edit`, `open`, while removing elements from the stack.

A `for-each` loop only reads elements; it is not an "implicit pop". If you need to process and remove each element, perform the removal operation per your policy.

Do not call arbitrary structural mutation methods during iteration and expect the iterator to always react identically. With `ArrayDeque`, fail-fast behavior only provides best-effort bug detection, not a synchronization or rollback mechanism.

If you need to inspect contents for diagnostics while preserving the stack, construct the observation data in the desired direction. If you need to consume the stack, make clear that afterward it will be empty.

## 9. Applications and Limits of the Stack Model

A stack fits when work needs reverse-order processing or nested structure:

| Situation | Why LIFO fits |
| --- | --- |
| Matching brackets | Most recent opening bracket must close first |
| Undo across an action sequence | Latest action is typically considered for undo first |
| Depth-first traversal with an explicit stack | Newly pushed states can be processed next |
| Backtracking | Saves pending choices/states and takes the most recent choice |
| Expression evaluation with operator/operand stacks | Expression reduction order is modeled with stacks per a specific algorithm |

However, pushing a sequence of names onto a stack does not automatically create undo. To undo, you need pre-change data or a valid inverse operation, along with an error policy if undo fails.

Likewise, a `Deque` used as an explicit stack on the heap is not the JVM's call stack itself. Popping an element from a `Deque` does not return from a method call or restore an execution frame.

When using a stack for traversal algorithms, the order in which children are pushed determines the order they are popped. If you want to visit the left child first yet push left then right, the right child ends up on top and can be visited first. Reason from LIFO rather than just looking at the insertion loop order.

## 10. Common Mistakes and Self-Check Cases

| Mistake | Consequence |
| --- | --- |
| `addLast` while popping from front and calling it a stack | Order can become FIFO |
| `peek` in a loop without ever calling `pop` | Repeatedly processes the same top |
| `pop` when empty | `NoSuchElementException` |
| Storing `null` in `ArrayDeque` | `NullPointerException` |
| Thinking `push` returns the element or `boolean` | Wrong signature: `push` returns `void` |
| Using bracket counts instead of top matching | Misses nesting errors like `([)]` |
| Checking only at the end that the stack is empty | Can miss extra or mismatched closing brackets earlier |
| Modifying a shared stack without synchronization | Violates concurrency contract |
| Thinking a reverse iterator changes which end `pop` uses | Iterators do not change `push`/`pop` conventions |

Key test cases for the bracket-checking function:

- Empty string and whitespace-only string.
- Single valid pair, consecutive valid pairs, and multi-level valid nesting.
- Closing bracket appearing before any opening bracket.
- Leftover opening brackets at end of string.
- Equal counts with wrong type or wrong nesting.
- Characters outside the format declared by the function.

Exercises:

1. Push A, B, A and then `pop` once. Why is one A still left in the stack?
2. Add error-position reporting to the bracket-checking function. What extra information besides the character must the stack store?
3. Replace the opening-bracket stack with a FIFO `Queue` and analyze why nesting is no longer checked properly.
4. For a tree node with left and right children, in what order must you push them so the left child is popped first?
5. Design a small stack API exposing only `push`/`pop`/`peek`/`isEmpty`. Why can hiding the back-end deque operations help preserve the convention?

When representing a stack with `Deque`, maintain one consistent convention: **top at the front; `push` inserts at front; `pop` removes from front; `peek` only inspects front**. From that convention, LIFO order and empty-state conditions can be checked directly at each step of the algorithm.
