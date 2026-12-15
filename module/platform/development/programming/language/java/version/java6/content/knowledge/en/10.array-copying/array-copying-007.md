# Defensive Copying at Constructor, Accessor, and Method Boundaries

## 1. Why Can a Private Field Still Be Modified from the Outside?

Suppose a class stores a list of scores in `private final int[] scores` and requires every score to remain in the range 0–100. If the constructor stores the array passed by the caller directly, the caller still holds a reference to that array. They can modify an element after the constructor finishes, bypassing all of the class's validation methods.

A getter that returns the `scores` field directly opens the same mutation path from the opposite direction. `private` restricts accessing the field by name; it does not erase other references to the same array object.

**Defensive copying** means creating isolated data at ownership boundaries so external code cannot arbitrarily alter the state an object needs to protect. The goal is not merely "having a new array", but keeping the class's invariants true.

Java arrays are objects with mutable elements; array variables hold references. Cloning an array creates a new array, though for reference arrays it only copies the element references. [Array rules and clone in the JLS](https://docs.oracle.com/javase/specs/jls/se25/html/jls-10.html)

## 2. Three Boundaries to Control

| Boundary | Sharing risk | How to think about the copy |
| --- | --- | --- |
| Constructor receiving an array | Object holds an array the caller can still mutate | Accept data while retaining a copy owned by the class |
| Accessor/getter returning an array | Caller receives a path to mutate internal state | Return a copy or provide read operations without exposing the array |
| Method receiving/returning an array | Retaining, mutating, or forwarding data against contract | Clarify whether the method borrows, takes ownership, or returns new data |

The input and output directions are independent. Fixing only the constructor while the getter still returns the internal field leaves the object mutable from the outside. Fixing only the getter while the constructor retains the input reference still leaves the original caller with a path to alter state.

```text
caller's input --copy--> data owned by the class
data owned by the class --copy--> result the caller is allowed to mutate
```

`final` on an array field only prevents reassigning that field to another array after proper initialization. It does not forbid `scores[0] = ...`. A class that wants to keep immutable state must control both the array contents and every path that exposes mutable contents.

## 3. Constructor: Validate the Exact Data That Will Be Retained

The following pattern that keeps the reference as-is does not protect state:

```java
// Illustrates an unsafe constructor of a class holding int[].
ScoreCard(int[] input) {
    validate(input);
    this.scores = input;
}
```

Here `validate` is validation logic supplied by the application. Even if it validates properly, the caller can still mutate the array afterward. And if you change the last line to `this.scores = input.clone()` while still validating the source first, another thread could mutate the data between validation and copying.

A more appropriate pattern is:

1. Check for `null` and immutable structural bounds such as length.
2. Create a copy owned by the class.
3. Validate the contents of that copy itself.
4. Assign to published state only when all data is valid.

Checking length before allocation is useful when an API receives untrusted sizes. An array object's length does not change after creation. By contrast, element-value checks must run on the copy that the class will keep.

This ensures the stored scores have passed validation. It does not by itself guarantee the source was captured consistently while another thread was writing; concurrent snapshot requirements require a separate contract.

## 4. Accessor: Return Readable Data Without Exposing Mutation Rights

For `int[]`, an accessor can return `scores.clone()`. The caller is free to change elements in the result without changing the object's private array.

If the caller only needs one score, returning `int scoreAt(int index)` avoids copying the entire array. If a count is needed, return the count. Designing the API around actual read needs can reduce both exposed data and copying cost.

Do not create a single copy once and return it from the getter for every call. If a returned array is cached and shared, one caller can alter data seen by subsequent callers. An output copy is only truly isolated by contract when the class does not continue sharing that same mutable array across unrelated callers.

## 5. Complete Example: Protecting Input, Output, and Methods

The `ScoreCard` class below retains valid scores, returns a copy from its accessor, and creates a new object when changing one score. The `sortedCopy` method demonstrates another method contract: do not mutate the received array, and return a new sorted array for the caller to own.

Save as `DefensiveArrayBoundaryDemo.java`, using Java 17+ with no external libraries:

```java
import java.util.Arrays;
import java.util.Objects;

public class DefensiveArrayBoundaryDemo {
    static final class ScoreCard {
        private static final int MAX_SCORES = 10_000;
        private final int[] scores;

        ScoreCard(int[] input) {
            Objects.requireNonNull(input, "input");
            if (input.length > MAX_SCORES) {
                throw new IllegalArgumentException("Too many scores");
            }
            int[] snapshot = input.clone();
            for (int score : snapshot) {
                if (score < 0 || score > 100) {
                    throw new IllegalArgumentException("Score out of range");
                }
            }
            this.scores = snapshot;
        }

        int[] scores() {
            return scores.clone();
        }

        int scoreAt(int index) {
            return scores[index];
        }

        ScoreCard withScore(int index, int score) {
            Objects.checkIndex(index, scores.length);
            int[] changed = scores.clone();
            changed[index] = score;
            return new ScoreCard(changed);
        }
    }

    static int[] sortedCopy(int[] input) {
        int[] result = Objects.requireNonNull(input, "input").clone();
        Arrays.sort(result);
        return result;
    }

    private static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        int[] supplied = {80, 90};
        ScoreCard card = new ScoreCard(supplied);
        supplied[0] = 0;
        check(card.scoreAt(0) == 80, "constructor leaked input");
        System.out.println("after-input-change=" + Arrays.toString(card.scores()));

        int[] returned = card.scores();
        returned[1] = 1;
        check(card.scoreAt(1) == 90, "accessor leaked state");
        check(returned != card.scores(), "accessor reused mutable array");
        System.out.println("after-accessor-change="
                + Arrays.toString(card.scores()));

        ScoreCard updated = card.withScore(0, 100);
        check(card.scoreAt(0) == 80, "method changed original");
        check(updated.scoreAt(0) == 100, "method lost update");
        System.out.println("original=" + Arrays.toString(card.scores()));
        System.out.println("updated=" + Arrays.toString(updated.scores()));

        int[] unsorted = {3, 1, 2};
        int[] sorted = sortedCopy(unsorted);
        check(Arrays.equals(unsorted, new int[] {3, 1, 2}), "method changed input");
        check(Arrays.equals(sorted, new int[] {1, 2, 3}), "wrong sorted result");
        check(sorted != unsorted, "method returned input alias");
        System.out.println("method-input=" + Arrays.toString(unsorted));
        System.out.println("method-result=" + Arrays.toString(sorted));

        try {
            card.withScore(0, -1);
            throw new AssertionError("invalid score accepted");
        } catch (IllegalArgumentException expected) {
            check(card.scoreAt(0) == 80, "failed update damaged original");
            System.out.println("invalid-update=rejected");
        }
        System.out.println("ALL CHECKS PASS");
    }
}
```

Compile and run:

```shell
javac -encoding UTF-8 DefensiveArrayBoundaryDemo.java
java DefensiveArrayBoundaryDemo
```

Output:

```text
after-input-change=[80, 90]
after-accessor-change=[80, 90]
original=[80, 90]
updated=[100, 90]
method-input=[3, 1, 2]
method-result=[1, 2, 3]
invalid-update=rejected
ALL CHECKS PASS
```

The `check` helper throws `AssertionError` directly if the condition is false, so enabling `-ea` is not required.

### Constructor and Accessor Protect Two Different Paths

After `new ScoreCard(supplied)`, modifying `supplied[0]` does not change the stored score. That is evidence of not sharing the input array.

Modifying `returned[1]` does not change the score in `card` either. That is evidence that the accessor does not return a mutation path to the internal array. Both checks are needed because passing one check does not imply the other passes as well.

### The withScore Method Does Not Modify the Old Object

`withScore` creates an intermediate array, updates one slot, and goes through the constructor to validate the new object's data. If the new score is invalid, creating the new object fails while the old `card` remains intact.

The example prioritizes a clear processing path: one clone to produce updated data and one clone in the constructor. Redundant copying can be reduced with an internal path that only accepts data genuinely owned by the class, provided that path is private and has clear invariants. Do not expose a public "trust this array" constructor that lets external code bypass the contract.

### The sortedCopy Method Transfers Ownership of the New Result

`Arrays.sort` modifies the array passed into it directly. `sortedCopy` clones first, sorts only the copy, and then returns it. [Sort/copy operations in Arrays](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Arrays.html)

The method keeps no reference to the resulting array after returning. Therefore, no extra clone is needed on the `return` line: the caller receives a new array that the method no longer uses as internal state.

## 6. Methods Receiving Arrays: Cloning Is Not Always Needed

Decide based on the contract, not solely on whether the parameter has `[]`.

| What does the method do? | Is defensive copying needed? |
| --- | --- |
| Stores the parameter in a field for later use | Usually yes if the caller still owns and can mutate the data |
| Passes the parameter to a task that runs later | Must define as of when the data must be fixed; do not merely retain the reference |
| Sorts and publishes an in-place array-mutation contract | Do not clone if the main purpose is mutating the caller-supplied array |
| Reads synchronously only, does not retain or pass the reference outward | Can borrow the array if the contract permits and data remains stable during the call |
| Returns a new result without storing it in the class | Can hand the new array directly to the caller |

For example, a `sortInPlace(int[] values)` method may intentionally modify its input; cloning internally and not copying results back would break the contract. Conversely, the name and documentation of `sortedCopy` must clearly state that it does not mutate its input.

For read-only methods, not retaining a reference does not guarantee safety if another thread is writing concurrently. Both sides must agree on the window during which data stays stable. Copying does not replace full synchronization design.

### Special Case for Deferred Tasks

Suppose a method receives an array and submits a lambda to an executor. If the lambda only clones when it actually executes, the caller may already have modified the array after the method returned. The copy then reflects a different point in time from when it was received.

If the contract requires capturing the data as of the call, create a method-owned copy right at the receiving boundary and pass that copy into the task. You must also consider size limits, lifecycle, and the cost of holding the data while queued.

## 7. Reference Arrays: Cloning the Outer Array Does Not Protect Element State

For `int[]` in the example, each element is a numeric value, so cloning the array suffices to isolate contents. With `MutableItem[]`, copying the array only separates the reference slots.

```text
internal array ----> [ref-X] ----> MutableItem X
returned array ----> [ref-X] -----------^
```

The caller cannot use the returned array to replace a slot in the internal array, but can still mutate `MutableItem X` if they receive the reference and that class has mutating methods.

Three design directions are commonly used:

- Use immutable elements and copy only the outer array.
- Create copies of each mutable element according to the data contract.
- Return a read view or different value representation, avoiding exposing mutable internal objects.

Per-element copying also needs to apply on both input and output if full isolation is desired. Do not deep-copy in the constructor only to return the element objects directly from a getter.

With `int[][]`, cloning the outer array still shares the `int[]` rows. You must copy each row if the state to protect includes the numbers inside the rows. With complex object graphs, you must also decide whether to preserve or split shared relationships and handle cycles; no single array-clone rule handles all of that automatically.

## 8. Records Also Need a Contract for Mutable Arrays

Records have `private final` component fields, but do not automatically make referenced objects immutable. The default constructor and accessor store/return the component value directly; thus a record holding an array can still share that array with callers. [Record documentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Record.html)

The following declaration illustrates a case **without** defensive copying:

```java
record Samples(int[] values) {}
```

If using a record as a value whose array state must be protected, intentionally design the canonical constructor and accessor to copy as required. However, adding `clone` to those two places alone does not solve the entire value contract.

A record's default `equals`/`hashCode` for an array component does not compare array contents. If the constructor always creates a new array, reconstructing from the accessor may no longer be equal under default reference-based comparison. When choosing a content-based value model, design `equals` and `hashCode` consistently—for instance, both based on `Arrays.equals`/`Arrays.hashCode` for `int[]`—or choose a more suitable representation. [Record member contracts](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10.3)

Do not convert a class to a record and assume every data-ownership requirement has been handled.

## 9. Immutability, Consistency, and Concurrency Are Different Requirements

Defensive copying cuts off one path for mutating state through shared references. It does not automatically provide locking, does not make a class with mutating methods thread-safe, and does not guarantee a copy is created in an atomic transaction.

In the example constructor, every score in `snapshot` is validated before storing. If the source is modified during `clone`, the retained data still passes the 0–100 validation rule, yet might not represent a concurrently consistent state intended by the application.

For data with multiple interrelated elements, such as two columns of numbers that must match or a value paired with a version, you must ensure the source stays stable during the snapshot. Solutions can be shared locking protection, explicit ownership transfer, or immutable data. The choice depends on the contract between components.

Even a deep-copy method does not solve this on its own if child objects are mutated while being read for copying.

## 10. Cost and API Choices

Copying an array of the same length requires an additional element container and work proportional to the number of copied elements. Deep copying creates additional objects and may retain a much larger data structure.

Do not return the entire array just for the caller to read one element inside a loop. If each iteration calls `scores()`, the allocation cost of copying repeats unnecessarily. Take one copy for one pass of processing or provide an indexed read method, depending on the need.

Optimizations such as skipping an input copy are only justified when there is genuine **ownership transfer**: the caller commits to no longer using or mutating the array and the API states that contract clearly. Java does not enforce this commitment via the `int[]` type, so do not rely on it as an implicit assumption in ordinary public APIs.

At boundaries where data can be very large, enforce length/size limits before allocation when they can be checked safely. Budget for the source, copy, and intermediate results coexisting; do not count only the size of a single array.

## 11. Testing Ownership Boundaries Properly

Checking values right after the constructor is not enough, because a shared-reference implementation can also produce the right values initially. You must test mutating data along the exact paths callers hold:

1. Construct the object from a source array, mutate the source afterward, and confirm the object's state is unchanged.
2. Retrieve the array from the accessor, mutate the result, and confirm internal state is unchanged.
3. Retrieve two accessor results, mutate one result, and confirm the other result is not modified outside contract.
4. For methods promising not to mutate input, compare the input before/after and verify the result is correct.
5. Pass invalid data into an update path, and confirm the old state remains valid when the operation fails.
6. For reference arrays, additionally test mutating element objects, not only replacing array slots.
7. Test `null`, empty arrays, length bounds, and invalid indices per the specific contract.

For `ScoreCard`, an empty array is valid, `null` is rejected, scores outside 0–100 are rejected, and lengths over 10,000 are rejected. Those choices are rules of the example, not intrinsic rules of Java arrays.

## 12. Practice Exercises

- Intentionally change `this.scores = snapshot` to `this.scores = input` and verify whether the source-mutation test case catches the bug.
- Intentionally change `return scores.clone()` to `return scores` and check the getter-result mutation case.
- Design a similar `ScoreCard` whose elements are mutable objects. Identify which mutation paths the current copies still leave open.
- Write a `reversedCopy(int[] input)` method that promises not to mutate its input. Copy only where necessary, without cloning the resulting array again when the method does not retain it.
- If you need to update a class with mutable state, prepare and validate the new data before replacing the retained array. Design a test case proving a failed operation does not leave partially updated state behind.

A clear defensive design can always answer three questions: who still holds references, who is allowed to mutate the data, and what level of data has actually been isolated.
