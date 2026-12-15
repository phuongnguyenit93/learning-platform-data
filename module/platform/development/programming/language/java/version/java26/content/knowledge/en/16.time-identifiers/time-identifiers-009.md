# Comparator.min, max, and the Ordering Contract

Starting in Java 26, `java.util.Comparator` provides two new default methods: `min(U, U)` and `max(U, U)`. They return one of the two input objects according to the order defined by the comparator itself. These are official Java SE APIs, not preview or incubator features. Notably, if the comparator considers the two objects equal (`compare` returns 0), both `min` and `max` return the first argument.

These two methods are useful when processing pairs of values—for example, picking the earlier or later instant, choosing a preferred version, or merging two results under an ordering rule. To use them correctly, you must understand the contract of `compare`, how ties and `null` are handled, and the relationship between comparator ordering and `equals`.

## 1. How Does Comparator Define Ordering?

`Comparator<T>` is a comparison function over two objects of the same type domain. The `compare(o1, o2)` method returns:

- A negative integer if `o1` precedes `o2` in the comparator's order.
- Zero if the comparator considers `o1` and `o2` equivalent in order.
- A positive integer if `o1` follows `o2`.

The return value need not be `-1`, `0`, or `1`. Only the sign—negative, zero, or positive—is meaningful under the contract.

Example:

~~~java
Comparator<String> byLength =
    Comparator.comparingInt(String::length);

System.out.println(byLength.compare("cat", "tiger")); // negative number
System.out.println(byLength.compare("dog", "ant"));   // 0
System.out.println(byLength.compare("elephant", "ox")); // positive number
~~~

A comparator does not have to use the object's natural order. It can compare by one property, multiple properties, reversed order, or custom business rules.

A valid comparator must induce a consistent ordering over the set of values it compares. This is an essential requirement when used with sorting, `min`/`max`, `TreeSet`, `TreeMap`, and `PriorityQueue`.

## 2. Mandatory Contract of compare

Java SE specifies three core conditions.

### 2.1. Sign Symmetry

For all `x` and `y`:

~~~java
signum(compare(x, y)) == -signum(compare(y, x))
~~~

If `x` is less than `y`, then `y` must be greater than `x`. If `compare(x, y)` is 0, then `compare(y, x)` must also be 0. Both directions must also share corresponding exception-throwing behavior.

Do not write a comparator whose result depends arbitrarily on call order.

### 2.2. Transitivity

If `x` is greater than `y` and `y` is greater than `z`, then `x` must be greater than `z`:

~~~java
compare(x, y) > 0 && compare(y, z) > 0
    implies compare(x, z) > 0
~~~

Likewise, if `x` is less than `y` and `y` is less than `z`, then `x` must be less than `z`. Violating transitivity can cause sorting algorithms or order-based data structures to yield wrong results or throw `IllegalArgumentException`.

### 2.3. Elements Considered Equal by the Comparator Must Relate Identically to Any Third Element

If `compare(x, y) == 0`, then for all `z`:

~~~java
signum(compare(x, z)) == signum(compare(y, z))
~~~

In other words, if the comparator treats `x` and `y` as belonging to the same ordering equivalence class, they must have the same relative position with respect to every other element. This keeps the ordering consistent rather than changing depending on which object is compared alongside.

## 3. compare == 0 Does Not Have to Mean equals

Comparators are often designed so that:

~~~java
compare(x, y) == 0
~~~

has the same result as:

~~~java
x.equals(y)
~~~

However, the `Comparator` contract does not require these two conditions to be equivalent. A comparator may inspect only part of the data.

Example:

~~~java
record User(String id, String displayName) { }

Comparator<User> byDisplayName =
    Comparator.comparing(User::displayName);
~~~

Two `User`s with different `id`s but the same `displayName` will be treated as equal in order by the comparator, even though the record's `equals` returns `false`.

This is acceptable when merely sorting or picking one element by name. However, when using a comparator in `TreeSet` or `TreeMap`, `compare == 0` is treated as the same key/element slot. Two `User`s distinct under `equals` yet equal under the comparator can cause `TreeSet` to retain only one of them.

If individual `User`s must remain distinct, add a unique secondary key:

~~~java
Comparator<User> byNameThenId =
    Comparator.comparing(User::displayName)
        .thenComparing(User::id);
~~~

Users with the same `displayName` are then further ordered by `id`. Decide explicitly whether a comparator represents display ordering or unique identity.

## 4. Comparator.min and Comparator.max Starting in Java 26

Java 26 adds two default methods to `Comparator`:

~~~java
default <U extends T> U min(U o1, U o2)
default <U extends T> U max(U o1, U o2)
~~~

Usage:

~~~java
Comparator<Integer> order = Comparator.naturalOrder();

int smaller = order.min(12, 7); // 7
int greater = order.max(12, 7); // 12
~~~

These are instance methods on an already-configured comparator. Do not call them as static methods on `Comparator`.

Behaviorally, the implementation is equivalent to:

~~~java
// min
compare(o1, o2) <= 0 ? o1 : o2

// max
compare(o1, o2) >= 0 ? o1 : o2
~~~

Both methods return one of the two original arguments; they do not copy or mutate objects.

### 4.1. When Both Arguments Are Equal Under the Comparator

If `compare(o1, o2) == 0`:

- `min` returns `o1`.
- `max` also returns `o1`.

This is an API rule, not accidental behavior of a particular implementation.

Example:

~~~java
record Candidate(String id, int score) { }

Comparator<Candidate> byScore =
    Comparator.comparingInt(Candidate::score);

Candidate first = new Candidate("A", 90);
Candidate second = new Candidate("B", 90);

Candidate min = byScore.min(first, second);
Candidate max = byScore.max(first, second);

System.out.println(min.id()); // A
System.out.println(max.id()); // A
~~~

Because the comparator inspects only `score`, both candidates have the same score. Both `min` and `max` keep the first argument. If business rules require choosing the smaller `id` on a tie, add a tie-breaker with `thenComparing`.

### 4.2. Return Type Preserves Subtype

The generic methods use `U extends T`, so when a comparator is declared for a supertype, two arguments of the same subtype can be returned as that subtype.

~~~java
Comparator<CharSequence> byLength =
    Comparator.comparingInt(CharSequence::length);

String shorter = byLength.min("Java", "JDK");
~~~

The result has type `String` because `U` is inferred from the two arguments, while the comparator can compare any `CharSequence`.

## 5. Selecting the Earliest or Latest Point in Time

`Comparator.min`/`max` are especially handy with time values. `Instant` has a natural timeline order, so `Comparator.naturalOrder` or comparing by an `Instant` field on a record works cleanly.

~~~java
import java.time.Instant;
import java.util.Comparator;

record Event(String id, Instant occurredAt) { }

public class EventSelection {
    private static final Comparator<Event> BY_TIME =
        Comparator.comparing(Event::occurredAt);

    static Event earlier(Event first, Event second) {
        return BY_TIME.min(first, second);
    }

    static Event later(Event first, Event second) {
        return BY_TIME.max(first, second);
    }
}
~~~

If two events share the same `Instant`, the comparator above treats them as equivalent in order. `min`/`max` returns the event passed in the first position. If a deterministic result independent of argument order is needed, add `id` as a secondary key:

~~~java
private static final Comparator<Event> BY_TIME_THEN_ID =
    Comparator.comparing(Event::occurredAt)
        .thenComparing(Event::id);
~~~

This is often useful for logs, events, transaction histories, and sync records. Timestamp determines chronological order; `id` provides a stable tie-breaker when multiple records share the same timestamp.

## 6. Combining Multiple Keys with thenComparing

A comparator can express ordering from highest-priority key to secondary keys:

~~~java
record Task(
    int priority,
    Instant deadline,
    String id
) { }

Comparator<Task> taskOrder =
    Comparator.comparingInt(Task::priority)
        .thenComparing(Task::deadline)
        .thenComparing(Task::id);
~~~

In this example, lower `priority` comes first; on a tie, earlier `deadline` comes first; if both still tie, `id` is used.

You can then choose between two tasks:

~~~java
Task preferred = taskOrder.min(taskA, taskB);
Task lessPreferred = taskOrder.max(taskA, taskB);
~~~

Read `min`/`max` in terms of comparator ordering, not vague phrasing like "highest priority." If priority 1 is the highest priority, ascending natural order makes `min` return the task with priority 1. If the convention is that larger numbers mean higher priority, use an appropriate comparator or `reversed`.

## 7. Distinguishing Comparator.min/max from Collections and Stream

These APIs have similar names but different scopes:

| API | Input | Result | Purpose |
|---|---|---|---|
| `Comparator.min(o1, o2)` | Two values | One of the two values | Pick smaller under the comparator |
| `Comparator.max(o1, o2)` | Two values | One of the two values | Pick larger under the comparator |
| `Collections.min(collection, comparator)` | Collection | Smallest element | Find min across an entire collection |
| `Collections.max(collection, comparator)` | Collection | Largest element | Find max across an entire collection |
| `Stream.min(comparator)` | Stream | `Optional<T>` | Find min in a stream |
| `Stream.max(comparator)` | Stream | `Optional<T>` | Find max in a stream |
| `BinaryOperator.minBy(comparator)` | Comparator | `BinaryOperator<T>` | Create a min-selecting function for reduce/merge |
| `BinaryOperator.maxBy(comparator)` | Comparator | `BinaryOperator<T>` | Create a max-selecting function for reduce/merge |

Example with two elements:

~~~java
String smaller = byLength.min("pear", "fig");
~~~

Example with a collection:

~~~java
List<String> words = List.of("pear", "fig", "watermelon");

String shortest = Collections.min(words, byLength);
String longest = Collections.max(words, byLength);
~~~

Example with a stream:

~~~java
Optional<String> shortest =
    words.stream().min(byLength);
~~~

`Comparator.min`/`max` do not replace `Collections.min`/`max` or `Stream.min`/`max`. They add the ability to pick between exactly two arguments, useful in manual reductions, merging two results, or pairwise value processing.

## 8. Handling null Explicitly

`Comparator.naturalOrder()` and `Comparator.reverseOrder()` do not accept `null`. If `null` may occur, choose a policy:

~~~java
Comparator<String> nullFirst =
    Comparator.nullsFirst(Comparator.naturalOrder());

Comparator<String> nullLast =
    Comparator.nullsLast(Comparator.naturalOrder());
~~~

With `nullFirst`, `null` is considered less than any non-null value. Thus:

~~~java
String min = nullFirst.min(null, "Java"); // null
String max = nullFirst.max(null, "Java"); // "Java"
~~~

With `nullLast`, `null` is considered greater than any non-null value; `min`/`max` results invert according to that policy.

An easily missed detail: `nullsFirst(null)` or `nullsLast(null)` supplies no comparator for non-null values. Per contract, when the inner comparator is `null`, all non-null values are considered equal. Do not use this if you want to sort ordinary values; pass a real comparator.

If `null` is not a valid value in the business domain, validate inputs and reject `null` rather than silently placing it at the start or end of the order.

## 9. Reversing Order and the Relationship Between min and max

`reversed()` returns a comparator with the opposite order. Thus, for two non-tying values:

~~~java
Comparator<Integer> ascending =
    Comparator.naturalOrder();

Comparator<Integer> descending =
    ascending.reversed();

ascending.min(3, 8);  // 3
descending.min(3, 8); // 8

ascending.max(3, 8);  // 8
descending.max(3, 8); // 3
~~~

Semantically:

- `min` of the reversed comparator corresponds to `max` of the original comparator.
- `max` of the reversed comparator corresponds to `min` of the original comparator.

When the comparator considers two arguments equal, the rule returning the first argument still applies to both comparators. `reversed` does not introduce a new tie-breaker.

## 10. Avoiding Broken Comparators from Subtraction

Do not write integer comparators by taking a difference:

~~~java
Comparator<Integer> wrong = (a, b) -> a - b;
~~~

If `a` and `b` are near opposite ends of the `int` range, subtraction can overflow and flip the sign of the result. That breaks the ordering contract.

Use:

~~~java
Comparator<Integer> correct = Integer::compare;
Comparator<Long> byLong = Long::compare;
~~~

When comparing numeric fields in objects, use `comparingInt` or `comparingLong`:

~~~java
Comparator<Task> byPriority =
    Comparator.comparingInt(Task::priority);

Comparator<Event> byEpochSecond =
    Comparator.comparingLong(
        event -> event.occurredAt().getEpochSecond()
    );
~~~

This clearly expresses the sort key and avoids overflow-prone subtraction.

## 11. Comparators Should Not Depend on Mutable State

A comparator should produce the same result when comparing the same pair of values throughout a sort operation or while elements reside in a sorted collection.

Avoid patterns such as:

- Reading current time inside `compare` to decide order.
- Relying on an incrementing counter or random number.
- Comparing by a mutable field that can change while an element sits in a `TreeSet` or `TreeMap`.
- Calling network services or querying a database inside `compare`.
- Using a locale or configuration that can change mid-sort without fixing a snapshot.

Example to avoid:

~~~java
Comparator<Job> unstable =
    Comparator.comparing(job ->
        Instant.now().isAfter(job.deadline())
    );
~~~

Comparison results change over time. A data structure already sorted by this comparator can lose its invariant as time passes.

Precompute the comparison key and use immutable values throughout the sort lifecycle:

~~~java
record ScheduledJob(String id, Instant deadline) { }

Comparator<ScheduledJob> stable =
    Comparator.comparing(ScheduledJob::deadline)
        .thenComparing(ScheduledJob::id);
~~~

## 12. Testing the Comparator Contract

Unit tests checking only a few specific pairs can miss transitivity bugs or tie-handling errors. For business comparators, test contract properties across sample datasets containing boundaries and duplicate keys.

Example checking sign symmetry and transitivity:

~~~java
static <T> void assertComparatorContract(
        Comparator<T> comparator,
        List<T> values) {

    for (T x : values) {
        for (T y : values) {
            int xy = Integer.signum(comparator.compare(x, y));
            int yx = Integer.signum(comparator.compare(y, x));

            if (xy != -yx) {
                throw new AssertionError("Sign symmetry violated");
            }

            for (T z : values) {
                int yz = comparator.compare(y, z);
                int xz = comparator.compare(x, z);

                if (comparator.compare(x, y) > 0 && yz > 0 && xz <= 0) {
                    throw new AssertionError("Transitivity violated");
                }

                if (comparator.compare(x, y) == 0 &&
                        Integer.signum(xz) !=
                        Integer.signum(comparator.compare(y, z))) {
                    throw new AssertionError(
                        "Equivalent elements compare differently to a third element"
                    );
                }
            }
        }
    }
}
~~~

The test above checks all three core conditions over a finite sample set. The dataset should include:

- Minimum/maximum values of numeric types.
- Equal keys on distinct objects.
- `null` if the comparator permits it.
- Strings differing in letter case if using a case-insensitive comparator.
- Equal timestamps with different IDs.
- Boundary values of business rules.

Beyond contract checks, separately test the tie behavior of `Comparator.min`/`max`:

~~~java
Comparator<String> byLength =
    Comparator.comparingInt(String::length);

String first = new String("cat");
String second = new String("dog");

if (byLength.min(first, second) != first) {
    throw new AssertionError("min must return the first argument on a tie");
}
if (byLength.max(first, second) != first) {
    throw new AssertionError("max must return the first argument on a tie");
}
~~~

The two strings have distinct object identities but equal lengths, so the comparator treats them as equal and both methods return the exact first argument.

## 13. Version Compatibility and Migration

`Comparator.min` and `Comparator.max` were added to interface `java.util.Comparator` in JDK 26 as default methods. They are stable Java SE APIs requiring no `--enable-preview` and no extra modules.

| Environment | Can call `Comparator.min`/`max`? |
|---|---|
| JDK 25 and earlier | No, API does not exist yet |
| JDK 26 and later | Yes |
| JDK 26 compiled with `--release 25` | No, API is restricted by release target |
| JDK 26 with `--release 26` | Yes, no preview flag needed |

These methods continue in the JDK 27 API. This is a compatible interface addition: when another class or interface already declared a default method with the same signature, the compiler may require implementing classes to override it to resolve the default-method conflict. If multi-language libraries or frameworks inherit interfaces from multiple sources, recompile and resolve signature conflicts when upgrading to JDK 26.

Compilation example:

~~~sh
javac --release 26 ComparatorMinMaxDemo.java
java ComparatorMinMaxDemo
~~~

If a library must support JDK 25 or earlier, do not call the new methods directly in shared bytecode. You can maintain a compatibility helper:

~~~java
static <T> T min(
        Comparator<? super T> comparator,
        T first,
        T second) {
    return comparator.compare(first, second) <= 0
        ? first
        : second;
}
~~~

This helper embodies the same tie-returns-first rule. If only JDK 26 and later are supported, prefer the standard `Comparator` methods for consistency and readability.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Calling `Comparator.min(a, b)` as a static method | Does not match API signature | Call `comparator.min(a, b)` |
| Thinking `min`/`max` searches an entire collection | Compares only two arguments | Use `Collections.min`/`max` or `Stream.min`/`max` for collections |
| Thinking a tie returns an object equal by `equals` | Ties are determined by `compare == 0` | Add `thenComparing` if tie-breaking is needed |
| Comparator checks only name but is used as a `TreeSet` key | Objects distinct under `equals` can be treated as duplicates | Add a secondary key or document that ordering is not consistent with equals |
| Comparator uses `int`/`long` subtraction | Overflow can invert ordering | Use `Integer.compare`, `Long.compare`, or `comparingInt`/`Long` |
| Non-transitive comparator | Sort or sorted collections behave incorrectly | Fix comparison rules and test the contract |
| No defined null policy | Can throw `NullPointerException` | Use `nullsFirst`/`nullsLast` or reject `null` early |
| Comparator depends on mutable data | Order changes while elements sit in an ordered structure | Compare by immutable keys |
| Using `min`/`max` for business decisions without a tie-breaker | Result can depend on argument order | Add a deterministic secondary key |
| Using the API on JDK 25 | Fails to compile or link | Upgrade target to JDK 26 or use a compatibility helper |

## 15. Adoption Checklist

- [ ] Clearly define what ordering the comparator represents.
- [ ] Ensure sign symmetry, transitivity, and the `compare == 0` rule.
- [ ] Decide whether consistency with `equals` is required.
- [ ] If using `TreeSet`/`TreeMap`, understand that `compare == 0` determines duplicate elements/keys under the comparator.
- [ ] Use `Comparator.min`/`max` for exactly two values.
- [ ] Remember that ties return the first argument in both `min` and `max`.
- [ ] Add `thenComparing` when deterministic results are needed among elements tying on the primary key.
- [ ] Choose `nullsFirst`/`nullsLast` or reject `null` explicitly.
- [ ] Use `Integer.compare`/`Long.compare`/`comparingInt`/`comparingLong` instead of subtraction.
- [ ] Keep comparators free of time, randomness, side effects, or mutable state.
- [ ] Use `Collections.min`/`max` or `Stream.min`/`max` when searching across an entire collection.
- [ ] Verify the JDK target is 26 or later before calling the two new methods.

## References

- [Java SE 26 — Comparator API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Comparator.html): `min`/`max` signatures, tie returns first argument, null behavior, and `compare` contract.
- [Java SE 27 — Comparator API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Comparator.html): confirms `min`/`max` continue in JDK 27.
- [JDK 26 Release Notes — New default methods min(T, T) and max(T, T) in Comparator](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html): confirms the two new default methods in JDK 26, JDK-8356995.
- [Java SE 26 — Collections API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Collections.html): `min`/`max` on collections and empty collection behavior.
- [Java SE 26 — Stream API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html): `min`/`max` on streams and `Optional` result.
- [Java SE 26 — TreeSet API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/TreeSet.html): how comparators define order and element uniqueness in sorted sets.
- [Java SE 26 — Comparator New API List](https://docs.oracle.com/en/java/javase/26/docs/api/new-list.html): confirms `Comparator.min` and `Comparator.max` were added in release 26.
