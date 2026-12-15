# ArrayDeque's Null-Prohibition Constraint

## 1. No element and a null element are two different ideas

`ArrayDeque<E>` stores references to elements at both ends. An empty deque is a valid object with an element count of 0. By contrast, a request to add `null` is a request to store an element pointing to no object; `ArrayDeque` **does not allow this request**.

```java
Deque<String> queue = new ArrayDeque<>();
queue.addLast("task"); // Valid.
queue.addLast(null);   // Throws NullPointerException.
```

The illustration needs imports for `java.util.Deque` and `java.util.ArrayDeque`, and is placed inside a method. The type `String` in `Deque<String>` does not automatically create a non-null constraint at compile time. The second call is valid in terms of Java typing, yet violates the class's runtime contract.

This constraint still applies in modern Java. It is not a rule that applied only when `ArrayDeque` was introduced in Java 6. The complete examples below use Java 17+.

One benefit when reading code is that if you know for certain an object is an `ArrayDeque`, a `null` returned from a special-value retrieval/peek operation unambiguously denotes **no element**, without being confused with a stored `null` element. The class contract confirms that `null` elements are prohibited; see [ArrayDeque API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/ArrayDeque.html).

## 2. All insertion paths must uphold this rule

| Usage | Typical methods | When element argument is null |
| --- | --- | --- |
| Add at head | `addFirst`, `offerFirst` | `NullPointerException` |
| Add at tail | `addLast`, `offerLast` | `NullPointerException` |
| Use as queue | `add`, `offer` | `NullPointerException` |
| Use as stack | `push` | `NullPointerException` |
| Add multiple elements | `addAll` | Rejects sources containing a `null` element |

**Switching from add to offer does not make null valid data.** The `offer` method family uses `false` for cases where an element cannot be added due to capacity restrictions in structures that have them; it does not mean "every invalid input returns false." For `ArrayDeque.offer(null)`, the result is an exception, not `false`.

Using an interface to declare the variable also does not change the object's rule:

```java
Queue<String> jobs = new ArrayDeque<>();
jobs.offer(null); // Still throws NullPointerException.
```

This snippet requires importing `java.util.Queue`. `Queue` is the reference type; the instantiated object is still `ArrayDeque`. Do not generalize one class's element policy into a rule for all `Queue` or `Deque` implementations.

### Constructing from a collection also requires valid data

`new ArrayDeque<>(source)` is not a way to bypass the rule. If the source contains `null`, no valid deque is constructed for use. If the `source` reference itself is `null`, the call is likewise invalid.

When loading a batch of data, distinguish the two things being checked:

- The source must be an existing collection object.
- Each element to be placed into the deque must be non-null.

Do not use `List.of("A", null)` to demonstrate "ArrayDeque rejects null": `List.of` rejects `null` before the call ever reaches `ArrayDeque`. The complete program below uses `Arrays.asList` to build input data containing a `null` element, clearly showing where the check occurs.

## 3. Returning null does not violate the storage rule

Not storing `null` elements does not mean every method never returns `null`.

| Purpose | Method on deque | When deque is empty |
| --- | --- | --- |
| Retrieve and remove at head | `pollFirst`, `poll` | Returns `null` |
| Retrieve and remove at tail | `pollLast` | Returns `null` |
| Peek only at head | `peekFirst`, `peek` | Returns `null` |
| Peek only at tail | `peekLast` | Returns `null` |
| Retrieve/remove via exception family | `removeFirst`, `removeLast`, `remove`, `pop` | Throws `NoSuchElementException` |
| Peek only via exception family | `getFirst`, `getLast`, `element` | Throws `NoSuchElementException` |

Two kinds of errors must be kept distinct:

- `NullPointerException` when adding `null`: the input violates the element requirement.
- `NoSuchElementException` when retrieving/peeking with the exception-throwing family on an empty deque: there is no element to satisfy the operation.

State tracing example:

```text
Initially:             []
addLast("A"):          [A]
offerFirst(null):      throws NullPointerException, no element added
pollFirst():           returns "A", leaving []
pollFirst() again:     returns null, still []
removeFirst():         throws NoSuchElementException
```

A single insertion call rejected for a `null` argument creates no new element in the deque. Do not infer from this that a sequence of multiple calls or a bulk insertion operation always has automatic rollback. A summary of both method families and the empty case is in the [Deque API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Deque.html).

## 4. Using null as a termination signal for a drain loop

With a local `ArrayDeque` where no other party inserts data concurrently, you can drain until exhausted:

```java
String item;
while ((item = queue.pollFirst()) != null) {
    System.out.println(item);
}
```

This snippet is used inside a method with an already initialized `queue`. Each iteration retrieves and removes one element; a `null` result means the operation found no element.

There is no need to call `isEmpty()` first and then `pollFirst()` just to handle the empty case separately. However, the no-null rule does not create synchronization either. `ArrayDeque` is not safe for concurrent access without proper synchronization. In this lesson, every deque belongs to the thread running the example.

If you need to process elements while keeping the data intact, the loop above is inappropriate because it consumes the deque. Use iteration when the goal is observation; the `null` policy does not alter the meaning that "poll retrieves and removes."

## 5. Complete example: invalid insertion, empty retrieval, and batch validation

Save as `NullBoundaryDemo.java`:

```java
import java.util.ArrayDeque;
import java.util.Arrays;
import java.util.Deque;
import java.util.List;

public class NullBoundaryDemo {
    record Message(String text) {}

    static void rejectNull(String label, Runnable insertion) {
        try {
            insertion.run();
            throw new AssertionError("Expected NullPointerException");
        } catch (NullPointerException ex) {
            System.out.println(label + "=NullPointerException");
        }
    }

    public static void main(String[] args) {
        Deque<String> queue = new ArrayDeque<>();
        queue.addLast("A");

        rejectNull("addLast", () -> queue.addLast(null));
        rejectNull("offerFirst", () -> queue.offerFirst(null));
        rejectNull("push", () -> queue.push(null));

        System.out.println("afterRejected=" + queue);
        System.out.println("firstPoll=" + queue.pollFirst());
        System.out.println("emptyPeek=" + (queue.peekFirst() == null));
        System.out.println("emptyPoll=" + (queue.pollFirst() == null));

        try {
            queue.removeFirst();
        } catch (java.util.NoSuchElementException ex) {
            System.out.println("emptyRemove=NoSuchElementException");
        }

        Deque<Integer> numbers = new ArrayDeque<>();
        Integer number = numbers.pollFirst();
        System.out.println("emptyNumber=" + (number == null));

        Deque<Message> messages = new ArrayDeque<>();
        messages.addLast(new Message(null));
        Message message = messages.removeFirst();
        System.out.println("fieldMissing=" + (message.text() == null));

        Deque<String> destination = new ArrayDeque<>();
        destination.addLast("kept");
        List<String> incoming = Arrays.asList("B", null, "C");
        try {
            List<String> checked = List.copyOf(incoming);
            destination.addAll(checked);
        } catch (NullPointerException ex) {
            System.out.println("batch=NullPointerException");
        }
        System.out.println("destination=" + destination);
    }
}
```

Compile/run with JDK 17+:

```shell
javac --release 17 NullBoundaryDemo.java
java NullBoundaryDemo
```

Stdout derived from the API contract and local operations in the program:

```text
addLast=NullPointerException
offerFirst=NullPointerException
push=NullPointerException
afterRejected=[A]
firstPoll=A
emptyPeek=true
emptyPoll=true
emptyRemove=NoSuchElementException
emptyNumber=true
fieldMissing=true
batch=NullPointerException
destination=[kept]
```

The `rejectNull` helper is used in the demo to confirm that three insertion paths reject `null`. It catches the exception and prints the **exception class name**, not the JVM message, because message text can vary across environments.

The program intentionally keeps `null` insertions inside exception-catching test blocks. In application code, design clear input preconditions rather than producing invalid data and using exceptions as normal control flow.

### Why does destination still contain only kept?

In the batch block, `List.copyOf(incoming)` validates the data to produce a list that disallows `null` elements. It fails before `destination.addAll(checked)` is executed, so the destination deque receives none of the batch's elements.

We are creating a validation boundary **before mutating the destination**, rather than relying on an assumption that `ArrayDeque.addAll` will roll back when encountering invalid data. If you want to test `destination.addAll(incoming)` directly, only assert the exception; do not place version-independent expectations that the entire destination state is guaranteed untouched after a failure.

The `List.copyOf` validation approach uses extra memory for the checked list when a copy is needed; element data is still shared via shallow copying. Do not view this as a general transaction: it specifically prevents a `null`-containing batch from reaching the update call in this example, and does not guarantee rollback against all failures such as out-of-memory errors. The example's source is also not concurrently modified. See [List.copyOf](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)).

## 6. Null as an element differs from null inside an element's field

`ArrayDeque` checks the element reference directly; it does not traverse and check every field inside an object.

In the program:

```java
messages.addLast(new Message(null));
```

`new Message(null)` creates a non-null `Message` object, even though its `text` field holds `null`. Hence the insertion is valid for `ArrayDeque`. The line `fieldMissing=true` illustrates this exact distinction.

If business rules require message content to always be present, place the constraint on the data type or at the ingestion boundary:

```java
record RequiredMessage(String text) {
    RequiredMessage {
        java.util.Objects.requireNonNull(text, "text");
    }
}
```

This is an illustrative record declaration that can be placed inside a class for use with Java 17+. It adds an application rule: disallow creating a `RequiredMessage` whose `text` field is `null`. That rule is independent of the deque's rule prohibiting `null` elements.

Similarly, `""` is an empty string, `"null"` is a four-character string, and both are non-null objects. `ArrayDeque` can store them; whether they are valid business data must be checked separately. Do not replace missing data with the string `"null"` just so insertion will not throw an exception.

## 7. Null returned on empty retrieval can cause unboxing errors

With the boxed type `Integer`, `pollFirst()` can still return `null`:

```java
Deque<Integer> numbers = new ArrayDeque<>();
// int value = numbers.pollFirst(); // NullPointerException on unboxing.

Integer value = numbers.pollFirst();
if (value == null) {
    System.out.println("No number");
} else {
    int actual = value;
    System.out.println(actual);
}
```

This is a snippet inside a method with the required imports. The commented-out line is a bug to avoid. `ArrayDeque` does not contain an integer `null`; rather, the "no element" result is returned, and unboxing attempts to convert it to `int` and throws an error.

Therefore, "the deque cannot contain null" does not prove that every expression using its result is null-safe. You must handle the empty state before unboxing or invoking methods on the result. Rules for unboxing a `null` reference are stated in [JLS §5.1.8](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.1.8).

## 8. Check right at the ingestion boundary

If an application API always requires a non-null job, you can validate right upon receipt so the error is tied to the specific argument:

```java
static void enqueue(Deque<String> destination, String job) {
    java.util.Objects.requireNonNull(destination, "destination");
    destination.addLast(java.util.Objects.requireNonNull(job, "job"));
}
```

This method also explicitly ensures the destination deque exists. `Objects.requireNonNull` returns the valid input object itself and throws `NullPointerException` when the input is `null`; it does not modify, copy, or substitute a default. See [Objects.requireNonNull](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Objects.html#requireNonNull(T,java.lang.String)).

There are three common application policies to consider:

| What does null data mean? | Appropriate policy |
| --- | --- |
| Programming bug or contract violation | Reject early, clearly naming which argument is invalid |
| Input record has no job to submit | Decide to skip or report missing data prior to inserting into the deque |
| A distinct business value, e.g., "no content" | Represent with an explicit data type, using a non-null element object |

Do not silently filter out `null` if losing input data constitutes a business error. Nor should you use `null` as a sentinel marking the end of work in an `ArrayDeque`: it will be rejected. If a control message is needed, model it as a distinct message value/type and design an explicit recognition rule.

## 9. Mistakes to recognize

| Misconception | What actually happens |
| --- | --- |
| `offer(null)` returns false so it can be checked with an if | For `ArrayDeque`, the call throws `NullPointerException` |
| No nulls stored means poll always returns non-null | `poll` returns `null` when no element is present |
| Exceptions when removing from an empty deque are also null errors | The corresponding `remove/get/pop` family throws `NoSuchElementException` when empty |
| Changing variable type from ArrayDeque to Queue will allow null | Object behavior does not change |
| A Message with text=null is also a null element | The Message object itself can still be non-null; field constraints must be separate |
| `List.of("A", null)` tests an ArrayDeque constructor error | The exception arises earlier when creating the list |
| Catching an addAll error proves no elements were added | Do not assume bulk operations are atomic/transactional |
| Having no null elements means poll results can be unboxed directly | An empty result is still `null`; unboxing will fail |
| Assigning variable deque=null is like an empty deque | The variable points to no deque; calling a method fails at object dereference |

## 10. Scenario-based practice

1. Replace the three `null` insertion calls in the sample program with the remaining insertion methods. Predict the exception type and confirm the deque receives no extra element after each individual call.
2. Using an empty deque, contrast `peekFirst` with `getFirst`, then `pollLast` with `removeLast`. Note which operations only inspect, which remove, and which return `null`.
3. Change `incoming` to `Arrays.asList("B", "C")`. Then validation succeeds and the destination deque holds `[kept, B, C]`.
4. Create a `RequiredMessage` with `null` content. Identify whether the error occurs when constructing the message or when placing it into the deque.
5. Design an ingestion rule for a record missing a job ID: reject, skip with logging, or represent a distinct state. Explain why that choice belongs to the application contract rather than being decided automatically by `ArrayDeque`.

What to keep in mind when reading code is the boundary between three states: **an empty deque**, **a non-existent deque reference**, and **a request to insert a null element**. Recognizing the right state helps choose the proper empty handling, input validation, and error-reporting location.
