# Examples: Consecutive Deduplication and Conditional Grouping

A Custom Gatherer lets you build a Stream intermediate operation when `map()`, `filter()`, or `flatMap()` cannot express the processing rule. Two classic problems are remembering the previous element to drop consecutive duplicates, or holding an open group and emitting it once an element no longer satisfies the condition.

The core of a custom Gatherer is managing state with a clear lifecycle, processing each element via an integrator, and sending results downstream. If the Gatherer needs to retain data until the source ends, the finisher emits the remainder. The examples in this article use the official API available since Java 24, requiring no preview flags.

## API Status

Stream Gatherers were previewed in Java 22 and Java 23, then finalized by JEP 485 in Java 24:

| Version | JEP | Status |
|---|---|---|
| Java 22 | JEP 461 | First preview |
| Java 23 | JEP 473 | Second preview |
| Java 24 | JEP 485 | Official, no longer preview |
| Java 25, 26, and 27 | — | Stable API |

`Gatherer`, `Gatherers`, `Gatherer.Integrator`, and `Gatherer.Downstream` reside in `java.util.stream`, part of module `java.base`. Since Java 24, you can use `Stream.gather()` and create custom Gatherers without `--enable-preview`. When writing code for a newer JDK, follow the Javadoc of your target version, as older preview examples may differ from the final API.

## Model of a Custom Gatherer

`Gatherer<T, A, R>` describes a transformation from input elements of type `T` to output elements of type `R`, optionally using intermediate state of type `A`:

```java
Gatherer<T, A, R>
```

| Type | Role |
|---|---|
| `T` | Element type from upstream |
| `A` | Internal state type managed by the Gatherer |
| `R` | Element type emitted downstream |

A Gatherer can be constructed from four functions:

| Component | Role | When called |
|---|---|---|
| Initializer | Creates fresh state | At the start of an execution or a partition |
| Integrator | Processes an input element, updates state, and may emit results | For each upstream element |
| Combiner | Merges two independent states into one | When the Gatherer supports parallel execution |
| Finisher | Emits remaining buffered state or finalizes processing | When upstream ends |

Not every Gatherer needs all four functions. For logic dependent on encounter order—such as comparing adjacent elements or grouping consecutive elements—`Gatherer.ofSequential()` is usually the right choice. This factory accepts an initializer, an integrator, and an optional finisher; it does not require a combiner.

### Processing lifecycle

```text
initializer()
      |
      v
Create fresh state
      |
      v
Receive element T from upstream
      |
      v
integrator(state, element, downstream)
      |
      +---- update state
      |
      +---- downstream.push(R) ----> next stage in Stream
      |
      +---- return true ----------> receive next element
      |
      +---- return false ---------> stop receiving input
      |
      v
upstream ends
      |
      v
finisher(state, downstream)
      |
      v
Emit remaining data (if any)
```

`integrator` communicates in two distinct ways:

- Returning `true` means the Gatherer wants to continue receiving input elements; `false` means stop integrating further inputs.
- `downstream.push(value)` sends an output value to the next stage. It returns `false` when downstream no longer accepts more elements.

Do not confuse these two signals. If `push()` returns `false`, the integrator should typically return `false` to stop upstream. If you want to skip the current element while continuing to read the source, do not call `push()` and return `true`.

A Gatherer must not retain a reference to state or `Downstream` longer than the duration of the function call that received that reference; nor may it share these references across threads. State must be created by the initializer and used strictly within the lifecycle defined by Stream Gatherers.

## Example 1: Removing Consecutive Duplicate Elements

Suppose an event stream contains statuses:

```text
OPEN, OPEN, ACTIVE, ACTIVE, ACTIVE, CLOSED, CLOSED
```

We only want to emit a value when the status differs from the immediately preceding one:

```text
OPEN, ACTIVE, CLOSED
```

This is not standard `distinct()`. `distinct()` removes all duplicates across the entire Stream, whereas this requirement only drops duplicates adjacent to one another. For example, `OPEN, ACTIVE, OPEN` must keep both occurrences of `OPEN`.

### Implementing the Gatherer

```java
import java.util.Objects;
import java.util.stream.Gatherer;

public final class ConsecutiveDistinct {
    private ConsecutiveDistinct() { }

    public static <T> Gatherer<T, ?, T> gatherer() {
        class State {
            boolean hasPrevious;
            T previous;
        }

        return Gatherer.<T, State, T>ofSequential(
                State::new,
                (state, element, downstream) -> {
                    boolean duplicate = state.hasPrevious
                            && Objects.equals(state.previous, element);

                    state.hasPrevious = true;
                    state.previous = element;

                    if (duplicate) {
                        return true;
                    }

                    return downstream.push(element);
                }
        );
    }
}
```

State needs only two fields:

- `hasPrevious` distinguishes an empty Stream with no elements yet from the case where the previous element was `null`.
- `previous` holds the most recent value to compare against the current element.

When encountering a duplicate element, the integrator emits nothing downstream and returns `true` to keep reading. When encountering a new element, it updates state and calls `downstream.push(element)`. The result of `push()` is returned directly from the integrator to respect downstream stop requests.

### Usage

```java
import java.util.List;
import java.util.stream.Stream;

List<String> states = Stream.of(
                "OPEN", "OPEN", "ACTIVE", "ACTIVE", "ACTIVE", "CLOSED", "CLOSED")
        .gather(ConsecutiveDistinct.gatherer())
        .toList();

System.out.println(states);
```

Output:

```text
[OPEN, ACTIVE, CLOSED]
```

With input `[A, B, A]`, the output is `[A, B, A]`. That is the key difference from `distinct()`, which emits each value only once across the entire stream.

## Example 2: Grouping Consecutive Elements with the Same Key

A problem closely related to consecutive deduplication is grouping elements together while they share the same key. When the key changes, the Gatherer emits the current group and starts a new one.

For instance, log entries with service names:

```text
api, api, billing, billing, search, api
```

We want consecutive groups:

```text
[[api, api], [billing, billing], [search], [api]]
```

The final group must still be emitted when upstream ends, even though there is no subsequent element to trigger a key change. Therefore, this example needs a finisher.

### Implementing `groupConsecutiveBy`

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.function.Function;
import java.util.stream.Gatherer;

public final class ConsecutiveGroups {
    private ConsecutiveGroups() { }

    public static <T, K> Gatherer<T, ?, List<T>> groupConsecutiveBy(
            Function<? super T, ? extends K> keyExtractor) {
        Objects.requireNonNull(keyExtractor);

        class State {
            boolean hasGroup;
            K currentKey;
            final List<T> current = new ArrayList<>();
        }

        return Gatherer.<T, State, List<T>>ofSequential(
                State::new,
                (state, element, downstream) -> {
                    K nextKey = keyExtractor.apply(element);

                    if (state.hasGroup
                            && !Objects.equals(state.currentKey, nextKey)) {
                        List<T> completed = Collections.unmodifiableList(
                                new ArrayList<>(state.current));
                        state.current.clear();
                        state.hasGroup = false;

                        if (!downstream.push(completed)) {
                            return false;
                        }
                    }

                    if (!state.hasGroup) {
                        state.currentKey = nextKey;
                        state.hasGroup = true;
                    }

                    state.current.add(element);
                    return true;
                },
                (state, downstream) -> {
                    if (state.hasGroup) {
                        List<T> completed = Collections.unmodifiableList(
                                new ArrayList<>(state.current));
                        downstream.push(completed);
                        state.current.clear();
                        state.hasGroup = false;
                    }
                }
        );
    }
}
```

The integrator performs three steps:

1. Computes the current element's key using `keyExtractor`.
2. If the key differs from the current group's key, creates an unmodifiable snapshot of the old group and pushes it downstream.
3. Starts a new group if needed, adds the current element, and continues reading upstream.

The finisher emits the final group remaining in state. Without the finisher, the last group would be lost because no subsequent element arrives to trigger the "key changed" branch.

`Collections.unmodifiableList(new ArrayList<>(...))` creates an independent snapshot without rejecting `null` elements. If you use `List.copyOf(...)`, ensure group elements are non-null because `List.copyOf` rejects nulls.

### Usage with log entries

```java
import java.util.List;
import java.util.stream.Stream;

record LogEntry(String service, String message) { }

List<LogEntry> logs = List.of(
        new LogEntry("api", "request received"),
        new LogEntry("api", "request validated"),
        new LogEntry("billing", "invoice created"),
        new LogEntry("billing", "payment pending"),
        new LogEntry("search", "index updated"),
        new LogEntry("api", "response sent")
);

List<List<LogEntry>> groups = logs.stream()
        .gather(ConsecutiveGroups.groupConsecutiveBy(LogEntry::service))
        .toList();
```

The groups sequentially contain two `api` logs, two `billing` logs, one `search` log, and then one `api` log. The final occurrence of `api` is not merged into the first group because other groups sit between them. This is *consecutive grouping*, not `Collectors.groupingBy()`.

## Grouping by Condition Instead of Key

The grouping condition does not always have to be key equality. You can extend the same state pattern to compare a new element against the previous element or against metadata of the open group.

For example, splitting a number sequence into strictly increasing runs. Given `[2, 3, 4, 1, 5, 6, 2]`, the desired result is `[[2, 3, 4], [1, 5, 6], [2]]`. The condition to start a new group is `current <= previous`.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.stream.Gatherer;

static Gatherer<Integer, ?, List<Integer>> increasingRuns() {
    class State {
        final List<Integer> current = new ArrayList<>();
    }

    return Gatherer.<Integer, State, List<Integer>>ofSequential(
            State::new,
            (state, value, downstream) -> {
                if (!state.current.isEmpty()
                        && value <= state.current.getLast()) {
                    List<Integer> completed = Collections.unmodifiableList(
                            new ArrayList<>(state.current));
                    state.current.clear();
                    if (!downstream.push(completed)) {
                        return false;
                    }
                }

                state.current.add(value);
                return true;
            },
            (state, downstream) -> {
                if (!state.current.isEmpty()) {
                    downstream.push(Collections.unmodifiableList(
                            new ArrayList<>(state.current)));
                }
            }
    );
}
```

`List.getLast()` has been available since Java 21, so this example fits JDK 24 and later. If a project needs an older collection API, you can replace it with `state.current.get(state.current.size() - 1)`.

The example illustrates defining group boundaries via a condition between the new element and the last element of the current group. For more complex conditions, extract the predicate into a clearly named method and test edge cases such as the first element, last element, empty sequences, and equal values.

## Why Do These Examples Use `ofSequential()`?

Consecutive deduplication and consecutive grouping both depend on encounter order. If a Stream is split into multiple partitions, two segments may end and begin with values that must be compared or merged into the same group. A valid combiner would need to know how to stitch the last element of the left state with the first element of the right state while preserving exact ordering and emission rules.

Without a valid combiner, you must not pretend the Gatherer can run in parallel. `ofSequential()` expresses the exact requirement: the integrator processes sequentially and provides no combiner. Calling `.parallel()` upstream does not turn a sequential Gatherer into a parallel Gatherer.

If you design a Gatherer whose states can be combined, use `Gatherer.of(initializer, integrator, combiner, finisher)` and prove that the combiner preserves semantics. A combiner is not just mechanically concatenating two lists: it must guarantee the final result matches processing the entire encounter order in one pass.

## Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `distinct()` when only adjacent deduplication is wanted | Drops repeated values that appear far apart | Write state holding the previous element with a custom Gatherer |
| Forgetting to emit the final group in the finisher | Loses buffered data when upstream finishes | Finisher must emit remaining elements |
| Returning `false` when wanting to skip an element | Stops reading the entire upstream | Skip emitting output, but return `true` |
| Ignoring the return value of `downstream.push()` | Keeps working even after downstream rejected output | Propagate `false` from `push()` back from the integrator |
| Emitting the same mutable list and continuing to mutate it | Multiple outputs reflect the final mutated state | Emit an independent snapshot or immutable value |
| Using a shared singleton state across all runs | State leaks between pipelines | Create fresh state in the initializer |
| Writing an order-dependent Gatherer with a broken combiner | Parallel output does not match sequential output | Use `ofSequential()` or prove the combiner is correct |
| Retaining a `Downstream` reference after integrator/finisher returns | Violates API lifecycle and can cause runtime errors | Use Downstream only within the current invocation |

## How to Test a Custom Gatherer

Before putting a Gatherer into a production pipeline, verify at least these cases:

1. Empty stream: the finisher emits no spurious groups or values.
2. Single-element stream: the element is emitted once properly.
3. All identical elements: emits only one value for consecutive distinct, or a single group for group-by-key.
4. All distinct elements: each element becomes its own group.
5. First/last elements forming group boundaries: the finisher still emits the final group.
6. Downstream short-circuiting: the integrator respects `push()` results and stops reading unnecessary input.
7. Data containing `null` if permitted by the domain: classifier and comparison rules handle nulls explicitly.
8. Multiple runs on the same Gatherer instance: the initializer creates fresh state without carrying over state from previous runs.

A small test with `toList()` checks full output; testing short-circuiting should use a downstream such as `findFirst()` or `limit(1)` to verify the Gatherer stops at the right time.

## When Should You Use a Custom Gatherer?

| Need | Choice |
|---|---|
| Transform each element one-to-one | `map()` |
| Expand each element into multiple elements | `flatMap()` or `mapMulti()` |
| Remove all duplicates across the entire Stream | `distinct()` |
| Remove duplicates only when adjacent | Custom Gatherer retaining the previous element |
| Group adjacent elements sharing a key | Custom Gatherer with group state and finisher |
| Group all elements by key regardless of position | `Collectors.groupingBy()` |
| Group into fixed or sliding windows | `Gatherers.windowFixed()` or `windowSliding()` |
| Prefix accumulation | `Gatherers.scan()` |

Prefer standard intermediate operations and built-in Gatherers when they already express the requirement cleanly. Only write a custom Gatherer when logic needs state, buffering, trailing group emission, downstream control, or custom processing rules. Keep state small, never expose mutable objects outward, and choose sequential mode unless a valid parallel state merge exists.

## Compiling and Running

The examples use `Gatherer` and `Stream.gather()`, which are stable starting in Java 24. Compile with JDK 24 or later:

```bash
javac --release 24 CustomGathererDemo.java
java CustomGathererDemo
```

No `--enable-preview` is required. If your project targets a higher release, replace `24` with the appropriate `--release` level.

## References

- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) — finalized Stream Gatherers in Java 24.
- [Gatherer — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html) — factory methods, initializer, integrator, combiner, finisher, and implementation rules.
- [Gatherer.Integrator — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Integrator.html) — semantics of boolean values returned from `integrate()`.
- [Gatherer.Downstream — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Downstream.html) — `push()` and `isRejecting()`.
- [Stream — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html) — `gather()` intermediate operation.
- [JEP 461: Stream Gatherers (Preview)](https://openjdk.org/jeps/461) — first preview in Java 22.
- [JEP 473: Stream Gatherers (Second Preview)](https://openjdk.org/jeps/473) — second preview in Java 23.
