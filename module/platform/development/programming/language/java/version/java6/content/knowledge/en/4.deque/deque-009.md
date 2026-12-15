# Choosing an Interface Based on the Behavior Needed by the Caller

## 1. Start From What the Caller Needs to Do

An `ArrayDeque` object can serve many roles: a queue, a stack, or a structure allowing insertion/removal at both ends. Yet each part of a program usually needs only a subset of those capabilities. Choosing the declaration type is how you state explicitly **which contract that code is written against**.

For example, a job processor only needs to take elements at the front of a queue, while a history manager needs push/pop operations at the top of a stack. If both accept `ArrayDeque`, the signatures fail to show readers that difference.

Follow this sequence:

1. Identify the operations and ordering rules the caller needs.
2. Pick an interface that expresses those operations.
3. Pick an implementation class that also satisfies requirements for elements, performance, capacity, and concurrent access.
4. If standard interfaces still expose too much behavior or cannot express business rules, create a small application-specific interface.

This article uses APIs still applicable in modern Java, with Java 17+ examples. `Deque` and `ArrayDeque` appeared in Java 6; we do not need to go back to a Java 6 environment or use legacy structures to learn this principle.

## 2. Three Distinct Things in One Declaration Line

```java
Queue<String> jobs = new ArrayDeque<>();
```

| Part | Meaning |
| --- | --- |
| `Queue<String>` | Static type of the variable: the compiler checks calls through this variable against this type |
| `new ArrayDeque<>()` | Actual class instantiated, executing methods at runtime |
| `jobs` | Reference to the object; not a copy or a new wrapper |

Through `jobs`, we can call `offer`, `poll`, `peek`, and valid inherited methods. We cannot call `addFirst` or `removeLast` directly because `Queue` does not declare them.

```java
Queue<String> jobs = new ArrayDeque<>();
jobs.offer("compile");
String next = jobs.poll();

// jobs.addFirst("urgent"); // Does not compile: Queue has no addFirst.
```

The snippet above is an illustration inside a method and requires imports for `java.util.Queue` and `java.util.ArrayDeque`. The commented line is kept to explain the compile error, not as code to uncomment and run.

The object is still an `ArrayDeque`; an interface declaration does not turn the data structure into a different class. Valid calls are executed by the actual object. The difference lies in the capabilities exposed through the reference type and the assumptions calling code is allowed to rely on. Compile-time method selection and runtime implementation lookup are described in [JLS §15.12](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12).

## 3. Choosing a Standard Interface by Role

| Caller's need | Type worth considering | Additional checks needed |
| --- | --- | --- |
| Only iterate over elements | `Iterable<E>` | Iterators may support removal; this is not a read-only guarantee |
| Work with a collection of elements and general operations | `Collection<E>` | Includes mutating/removing operations; does not express head/tail policy |
| Submit jobs and take elements from the front per queue policy | `Queue<E>` | Must document the desired ordering policy explicitly |
| Need both ends, or need `push/pop` for a stack | `Deque<E>` | Exposes more capabilities than a stack-only interface |
| Genuinely need positional access | `List<E>` | `Deque` does not provide `get(index)` |
| Need to wait for elements/space across threads | `BlockingQueue<E>` or `BlockingDeque<E>` | Requires a concurrency design and suitable implementation class |
| Only permitted to submit or take jobs per application rules | Custom interface | Must describe ordering, empty cases, and mutation rights |

There is no single "best" interface for every variable. Overly specific types tie callers to unnecessary details; overly general types drop core operations or hide important rules.

For example, switching from `Deque` to `Collection` does not improve an algorithm that processes the front of a queue. `Collection` has no `poll`, so readers lose sight of the front-removal operation the algorithm needs. If you later have to cast back to `Deque`, the initial choice failed to express the requirement.

### Queue Does Not Automatically Mean FIFO

`Queue` is a contract for queue operations, not a universal promise that every implementation processes in first-in, first-out order. A priority queue is also a `Queue`.

With `ArrayDeque`, use `offer` to insert at the back and `poll` to remove from the front for FIFO behavior. If the application strictly requires preserving submission order, that requirement must be part of the application's contract and satisfied by the chosen implementation. Merely naming a variable `fifo` or typing it as `Queue` is not enough. See [Queue API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Queue.html).

### Deque Exposes More Than Stack Operations

`Deque` supports both ends; `push`, `pop`, and `peek` also use the first end. It fits when the algorithm genuinely needs those operations. However, a recipient of `Deque` can also call `addLast`, `removeLast`, `clear`, and many other methods.

Java Collections has no separate standard interface containing only `push/pop/peek`. When you want to expose just those three capabilities, define a custom interface and use `ArrayDeque` internally. There is no need to design an inheritance hierarchy just to rename a structure.

## 4. Parameter Types Are Also Part of Design

A method that removes elements one by one from the front can be written as:

```java
static List<String> drainHeads(Queue<String> source) {
    List<String> result = new ArrayList<>();
    String item;
    while ((item = source.poll()) != null) {
        result.add(item);
    }
    return result;
}
```

This method is excerpted from the complete program below. Its signature shows that the function needs queue operations, without needing access to the other end or details of `ArrayDeque`.

The contract must be explained alongside the signature:

- The method **consumes** elements, mutating the passed-in object.
- Results follow the object's `poll` order, without promising FIFO for every `Queue`.
- The code uses `null` as a stop signal, so the example's input contains no `null` elements.
- The example uses local data on a single thread; it does not promise the method will terminate if another party continually adds data.

`ArrayDeque` satisfies the no-`null` condition. Do not generalize that to "every `Queue` forbids `null`". Changing implementation classes requires re-checking this contract.

If a method only needs to log elements without consuming them, accepting `Queue` can give the wrong impression. It can accept `Iterable` and only iterate, or accept a data snapshot. Even so, `Iterable` alone does not prove the underlying object is immutable: `Iterator.remove()` is an optional operation, and some classes' iterators allow removal.

## 5. An Interface Type Does Not Create an Ownership Barrier

Consider two variables referring to the same object:

```java
Deque<String> storage = new ArrayDeque<>();
Queue<String> publicView = storage;

publicView.offer("A");
storage.addFirst("B");
```

At this point the front of the queue is `B`. `publicView` does not hold a separate copy; mutations through `storage` also appear when viewed through `publicView`.

There are three consequences:

1. Returning `Queue` instead of `Deque` narrows the direct calls receiving code normally makes, yet does not stop the owner from keeping another reference and mutating both ends.
2. If the actual class implements `Deque`, a recipient might attempt to downcast to `Deque`. That couples to the concrete class/type, undermining the value of the abstract contract.
3. Returning the internal structure directly still exposes inherited methods like `clear` that can wipe data the owning object needs to protect.

Therefore, "programming to an interface" is a dependency-design technique, not a security access-control mechanism. To restrict valid operations in an application API, encapsulate the structure and expose only the proper business operations.

## 6. Complete Example: Three Roles From the Same Structure Type

Save as `InterfaceChoiceDemo.java`. The program includes:

- A `Queue` variable backed by `ArrayDeque` for FIFO removal.
- A `Deque` variable using stack operations.
- Two references pointing to the same object, illustrating the effect of sharing.
- An application interface `JobInbox` that does not leak the internal structure.

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import java.util.Queue;

public class InterfaceChoiceDemo {
    static List<String> drainHeads(Queue<String> source) {
        List<String> result = new ArrayList<>();
        String item;
        while ((item = source.poll()) != null) {
            result.add(item);
        }
        return result;
    }

    interface JobInbox {
        void submit(String job);
        Optional<String> takeNext();
    }

    private static final class FifoJobInbox implements JobInbox {
        private final Deque<String> jobs = new ArrayDeque<>();

        @Override
        public void submit(String job) {
            jobs.addLast(Objects.requireNonNull(job));
        }

        @Override
        public Optional<String> takeNext() {
            return Optional.ofNullable(jobs.pollFirst());
        }
    }

    static JobInbox newInbox() {
        return new FifoJobInbox();
    }

    public static void main(String[] args) {
        Queue<String> fifo = new ArrayDeque<>();
        fifo.offer("A");
        fifo.offer("B");
        System.out.println("queue=" + drainHeads(fifo));

        Deque<String> history = new ArrayDeque<>();
        history.push("open");
        history.push("edit");
        System.out.println("undo=" + history.pop());

        Deque<String> shared = new ArrayDeque<>();
        Queue<String> limitedView = shared;
        limitedView.offer("A");
        shared.addFirst("B");
        System.out.println("shared=" + drainHeads(limitedView));

        JobInbox inbox = newInbox();
        inbox.submit("X");
        inbox.submit("Y");
        System.out.println("inboxFirst=" + inbox.takeNext().orElse("<empty>"));
        System.out.println("inboxSecond=" + inbox.takeNext().orElse("<empty>"));
        System.out.println("inboxEmpty=" + inbox.takeNext().orElse("<empty>"));
    }
}
```

Compile and run with JDK 17+:

```shell
javac --release 17 InterfaceChoiceDemo.java
java InterfaceChoiceDemo
```

Stdout derived from the sequence of operations and API contracts:

```text
queue=[A, B]
undo=edit
shared=[B, A]
inboxFirst=X
inboxSecond=Y
inboxEmpty=<empty>
```

Part-by-part explanation:

| Output | Why |
| --- | --- |
| `queue=[A, B]` | `ArrayDeque.offer` inserts at the back, `poll` removes from the front; the method drains both elements |
| `undo=edit` | Two `push` calls place `edit` at the front; `pop` removes that element |
| `shared=[B, A]` | `limitedView` and `shared` point to the same deque; inserting at the front through `shared` changes the order |
| Both results `X`, `Y` | The inbox class manages insert-at-back / remove-from-front itself |
| `<empty>` | The inbox has no elements left; `takeNext` returns `Optional.empty()`, and `orElse` provides a string to print |

`Optional` here describes "a job is present or absent" in the return value. It does not make the operation asynchronous, does not lock threads, and does not make the structure safe for concurrent access. See [Optional API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Optional.html).

### JobInbox's Contract Must Be Clearer Than Method Names

In the example, `JobInbox` is designed with these rules:

- `submit` accepts a non-`null` string; `null` results in `NullPointerException`.
- Unclaimed jobs are returned in submission order, FIFO.
- `takeNext` returns immediately; when no job is present it returns `Optional.empty()`.
- The object is used on one thread or under synchronization defined by the outer design.
- Arbitrary deletion, mutating iterators, or choosing the opposite end are not exposed.

These rules must be documented in real API documentation and upheld by every implementation class. Java itself only checks the interface signature; it does not enforce "every implementation is FIFO". The name `FifoJobInbox` describes the illustrative class, whereas the ordering requirement belongs to `JobInbox`'s contract.

The `FifoJobInbox` class creates `jobs` internally, keeps the field `private`, and does not return that reference outward. `final` prevents reassigning the field reference after initialization; data inside the deque still changes via `addLast`/`pollFirst`. This is encapsulating mutable state, not an immutable deque.

## 7. Choosing Types at Three Different Boundaries

### Local Variables

If the entire algorithm needs two-ended operations, writing `Deque<E>` is natural. If it only handles a queue and you want to avoid accidentally calling opposite-end operations, `Queue<E>` helps express intent.

`var jobs = new ArrayDeque<String>();` infers the type `ArrayDeque<String>`, not `Queue<String>`. `var` does not automatically pick an interface matching the role; see [JLS §14.4](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.4).

### Method Parameters

Use a type that expresses the exact capability the algorithm needs. Accepting `Queue<E>` when only front removal is needed avoids coupling the method to two-ended operations. Yet if FIFO guarantees, data mutation, or disallowing `null` are required, document those conditions explicitly.

Do not accept a `Collection` and cast down to `Deque` inside the method as a way of "generalizing". That shifts errors from compile time to runtime and makes the signature dishonest.

### Return Values

Returning a live structure means the caller can affect shared state within the operations the object supports. If only a report of current jobs is needed, you can return a snapshot via `List.copyOf` over suitable data. That snapshot does not reflect later structural changes and cannot be modified through `List` operations; it is still a shallow copy, so it does not automatically make element objects immutable. See the [List.copyOf contract](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)).

If a rule-governed API for submitting/taking jobs is needed, returning an object like `JobInbox` in the example usually expresses intent more clearly than returning a raw `Deque`. There is no need to copy the entire structure on every call.

## 8. Swapping Implementation Classes: Check Semantics, Not Only Compilation

Replacing `new ArrayDeque<>()` with another class implementing the same interface may still compile yet alter application behavior:

| Requirement to preserve | Question when swapping classes |
| --- | --- |
| Processing order | Does it preserve FIFO or switch to priority? |
| Out of data | Does `poll` return `null`, or does the application API switch representations? |
| Valid elements | Is `null` permitted, or is comparability required? |
| Capacity | Is there a bound, and does inserting when full return `false` or throw through the chosen method? |
| Concurrency | Is cross-thread sharing supported, and do multi-operation sequences need extra synchronization? |
| Cost | Do the operations used by the algorithm have suitable performance characteristics? |

`ArrayDeque` grows as needed, forbids `null`, and does not inherently ensure safety under concurrent access. Changing the declared type to `Queue`/`Deque` does not alter those traits. Nor is initial capacity a maximum job limit. See [ArrayDeque API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/ArrayDeque.html).

If the requirement is "wait until a job arrives", non-blocking `Queue.poll` does not express that requirement. Consider `BlockingQueue.take` and interruption/waiting mechanisms in a separate design. Do not add a busy loop polling `poll` merely because the variable has an interface type.

## 9. Common Design Mistakes

| Choice | Problem | How to fix |
| --- | --- | --- |
| Every parameter uses `ArrayDeque` | Callers depend on one class even when only queue operations are needed | Use `Queue` or `Deque` per the algorithm |
| Treating every `Queue` as FIFO | Can receive an implementation with a different ordering policy | Document and verify the ordering contract |
| Treating `Queue` as only insert/remove | Still exposes `clear`, `remove(Object)`, and `Collection` operations | Use a domain interface if real restriction is needed |
| Treating `Iterable` as immutable | Iterators may support removal; other references may exist | Separate traversal capability, mutation rights, and snapshots |
| Using `Deque` while calling `get(0)` | `Deque` has no indexed access | Pick a structure matching the actual access model |
| Using `var` hoping to hide the concrete class | Inferred type is still the initializer expression's class | Declare the interface explicitly when that is the goal |
| Always downcasting before use | Parameter contract does not supply what the algorithm actually needs | Fix the signature or move behavior into an appropriate class |
| Returning an internal deque directly and only changing the return type | Data remains shared and mutable | Encapsulate, use a domain interface, or return a suitable snapshot |

## 10. Self-Checking Your Choices

Before finalizing a signature, answer:

1. Does the caller need single-ended insert/remove, two-ended operations, or only iteration?
2. Is ordering an application requirement? Who guarantees it?
3. Is the method allowed to consume or delete the caller's data?
4. When empty/full, does the caller want special values, exceptions, or waiting?
5. Are references to internal structures or mutable elements exposed?
6. Are there concurrency requirements not expressed by the chosen interface?
7. Does swapping implementation classes preserve all of the above?

Hands-on exercises:

- In the sample program, try calling `limitedView.addFirst("C")` and explain why the compiler rejects it even though the actual object is `ArrayDeque`.
- Keep `drainHeads` accepting `Queue`, but pass a priority queue holding `"B"` and `"A"`. Predict the removal order under `String`'s natural priority policy; explain why the method cannot be described as "preserving insertion order".
- Design an interface that only allows submitting jobs and not taking jobs. State which class owns the taking operation and how to avoid exposing the internal deque.
- Write a stack interface with `push`, `pop`, `peek`; specify empty-state behavior clearly, then implement it with `ArrayDeque` using one consistent end.

The goal is to read a method signature and recognize its role, mutation permissions, and remaining guarantees to uphold—not merely swapping a class name for an interface name. Detailed contracts for both ends and how stack methods map onto a deque are in [Deque API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Deque.html).
