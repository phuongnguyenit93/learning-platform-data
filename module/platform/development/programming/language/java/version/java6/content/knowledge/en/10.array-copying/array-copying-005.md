# Shallow Copying and Element Objects Remaining Shared

## 1. Two Layers to Distinguish When Copying an Array

Suppose an array holds tasks. Each task has a name and a mutable priority. We copy the array to try sorting or editing without wanting to affect the original.

A new array solves part of the requirement: replacing elements or reordering slots in the copy does not automatically change the corresponding slots of the original array. However, if the slots hold references to objects, the two arrays can still access the same task.

There are two different layers:

1. **The array object:** the container of element slots.
2. **The objects referenced by elements:** tasks, students, orders, or other objects.

A shallow copy creates a copy at the container layer and keeps the element values unchanged. For reference-type elements, that value is a reference, so objects at the second layer remain shared.

```text
before copying:

source ──→ array A
            [0] ──→ task X
            [1] ──→ task Y

after shallow copy:

source ──→ array A
            [0] ──┐
                  ├──→ task X
copy   ──→ array B│
            [0] ──┘

arrays A and B are different; there is still only one task X object
```

This is Java's current behavior, not a limitation specific to Java 6. The examples in this lesson use Java 17 and later and rely only on mechanisms still applicable today.

## 2. Reference Assignment Is Not Yet Array Copying

This snippet only creates another reference name pointing to the same array:

```java
// Illustrative snippet; source is an existing array.
Task[] alias = source;
```

There is no new array and no new `Task` object. If you write `alias[0] = anotherTask`, slot 0 of the very array that `source` points to will change.

Conversely:

```java
import java.util.Arrays;

// Illustrative snippet; Task is an application class.
Task[] copy = Arrays.copyOf(source, source.length);
```

Here there is a new array, but the elements in the copied portion retain the same references as the source.

We can check two things independently:

```java
// Illustrative snippet when source has at least one element.
System.out.println(source == copy);       // false
System.out.println(source[0] == copy[0]); // true right after copying
```

The `==` operator on references checks whether both sides point to the same object. A custom `equals` method defined by a class may compare contents, so it cannot replace an identity check when asking "is it the same object?".

According to [JLS on Array Variables](https://docs.oracle.com/javase/specs/jls/se25/html/jls-10.html#jls-10.2), an array variable holds a reference to an array object. Distinguishing the reference variable, the array, and the element objects helps avoid confusion right from assignment.

## 3. Common Copy Approaches Have the Same Depth Limit

| Approach | Resulting container | Are element objects automatically copied? |
| --- | --- | --- |
| `source.clone()` | New array of the same length | No |
| `Arrays.copyOf(source, length)` | New array of requested length | No |
| `Arrays.copyOfRange(source, from, to)` | New array containing requested range | No |
| `System.arraycopy(source, ..., target, ..., count)` | Writes into an existing target array | No |

With `System.arraycopy`, whether the target array is independent of the source also depends on what object you pass as `target`. The method itself does not allocate a target array. If the target is a new array, it still only receives the element references transferred from the source. See [System.arraycopy](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/System.html#arraycopy(java.lang.Object,int,java.lang.Object,int,int)).

The array `clone()` contract is specified in [JLS on Array Members](https://docs.oracle.com/javase/specs/jls/se25/html/jls-10.html#jls-10.7). `Arrays.copyOf` and `copyOfRange` are ways to create new arrays, not tools that follow every reference to clone objects. See [Arrays.copyOf](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Arrays.html#copyOf(T%5B%5D,int)).

There is no need to compare API speeds to answer the depth question. Switching from one API in the table to another does not automatically turn a shallow copy into a deep copy.

## 4. Complete Program: Replacing Array Slots and Mutating Objects

Save the file **ShallowTaskCopyDemo.java**:

```java
import java.util.Arrays;

public class ShallowTaskCopyDemo {
    static class Task {
        final String name;
        int priority;

        Task(String name, int priority) {
            this.name = name;
            this.priority = priority;
        }
    }

    public static void main(String[] args) {
        Task[] source = {
                new Task("A", 1),
                new Task("B", 2)
        };

        Task[] alias = source;
        Task[] copy = Arrays.copyOf(source, source.length);
        Task[] cloned = source.clone();
        Task[] range = Arrays.copyOfRange(source, 0, 1);
        Task[] target = new Task[source.length];
        System.arraycopy(source, 0, target, 0, source.length);

        System.out.println("alias shares array: " + (alias == source));
        System.out.println("copy is new array: " + (copy != source));
        System.out.println("clone shares first task: "
                + (cloned[0] == source[0]));
        System.out.println("range shares first task: "
                + (range[0] == source[0]));
        System.out.println("arraycopy shares first task: "
                + (target[0] == source[0]));

        copy[0].priority = 7;
        System.out.println("source priority after object edit: "
                + source[0].priority);

        copy[0] = new Task("C", 9);
        System.out.println("source name after slot replacement: "
                + source[0].name);
        System.out.println("copy name after slot replacement: "
                + copy[0].name);

        copy[1] = null;
        System.out.println("source second task after copy slot cleared: "
                + source[1].name);

        alias[1] = null;
        System.out.println("source second slot after alias edit: "
                + (source[1] == null));

        source[0].priority = 8;
        System.out.println("clone still sees source object edit: "
                + cloned[0].priority);
        System.out.println("replaced copy task priority: "
                + copy[0].priority);
    }
}
```

Compile and run with JDK 17 or later:

```shell
javac ShallowTaskCopyDemo.java
java ShallowTaskCopyDemo
```

Stdout:

```text
alias shares array: true
copy is new array: true
clone shares first task: true
range shares first task: true
arraycopy shares first task: true
source priority after object edit: 7
source name after slot replacement: A
copy name after slot replacement: C
source second task after copy slot cleared: B
source second slot after alias edit: true
clone still sees source object edit: 8
replaced copy task priority: 9
```

### Reading the Output Layer by Layer

`copy[0].priority = 7` follows the reference in slot 0 and mutates task A. The source array also sees 7 because it points to the same task.

`copy[0] = new Task("C", 9)` only changes slot 0 of the `copy` array. The `source` array still points to A; from that point onward, slot 0 of the two arrays no longer points to the same task.

`copy[1] = null` does not make `source[1]` become `null`, because the two slots belong to two different arrays. However, `alias[1] = null` has a direct effect because `alias` and `source` are two references to the same array.

Finally, changing task A through `source` is still seen by `cloned`. Meanwhile, task C in `copy` is unaffected by this change.

## 5. Primitive Arrays and Immutable Elements

### 5.1. With int[], Elements Are Numeric Values

```java
import java.util.Arrays;

// Illustrative snippet.
int[] measurements = {12, 15};
int[] edited = measurements.clone();

edited[0] = 99;
System.out.println(Arrays.toString(measurements)); // [12, 15]
System.out.println(Arrays.toString(edited));       // [99, 15]
```

Each slot holds an `int` value, not a reference to a mutable number object. Once there is a new array, assigning to a slot of the copy does not affect the source's slot.

Do not generalize this to `Integer[]` by treating `Integer` as `int`. `Integer[]` still holds references; it is just that `Integer` objects are immutable, so there is no operation to change the value inside them.

### 5.2. With Immutable Objects, Sharing Can Be the Right Choice

`String` is a common example. A shallow-copied `String[]` array still shares string objects, but it is not possible to mutate the contents inside an existing `String`.

```java
// Illustrative snippet.
String[] labels = {"draft", "ready"};
String[] renamed = labels.clone();

renamed[0] = renamed[0].toUpperCase();

System.out.println(labels[0]);  // draft
System.out.println(renamed[0]); // DRAFT
```

The `toUpperCase()` call in this situation returns a resulting string; the assignment changes the reference at `renamed[0]`. It does not mutate the string `"draft"` that the source array references.

Sharing immutable objects usually saves allocations and still satisfies data-isolation requirements. You should only deep-copy when application requirements actually demand independence in mutable state.

## 6. Multidimensional Arrays: Inner Rows Are Still Objects

An `int[][]` is an array containing references to `int[]`. Even though the innermost elements are integers, copying the outer array still shares the rows:

```java
// Illustrative snippet.
int[][] table = {{3, 6}, {9, 12}};
int[][] outerCopy = table.clone();

System.out.println(table == outerCopy);       // false
System.out.println(table[0] == outerCopy[0]); // true

outerCopy[0][1] = 100;
System.out.println(table[0][1]);             // 100

outerCopy[0] = new int[] {7, 8};
System.out.println(table[0][1]);             // 100
System.out.println(outerCopy[0][1]);         // 8
```

The two assignment expressions take two different paths:

- `outerCopy[0][1] = 100` mutates the shared row.
- `outerCopy[0] = ...` replaces the row reference in the copy's outer array.

If you need every value of an `int[][]` to be independent, you can create a new outer array and copy each non-`null` row. This approach works with rows of varying lengths without assuming the array is always rectangular.

```java
// Illustrative member method; not a standalone program.
static int[][] copyIntRows(int[][] source) {
    int[][] result = new int[source.length][];
    for (int i = 0; i < source.length; i++) {
        result[i] = source[i] == null ? null : source[i].clone();
    }
    return result;
}
```

With `Task[][]`, copying the outer array and each row only separates the arrays; the `Task` objects remain shared. Depth must be determined by the real data structure, not by how many times `clone` is called.

## 7. When Independent Element Objects Are Needed

A copy meant for independent editing usually needs to create new element objects and copy the mutable fields that the application wants to isolate.

There is no single automatic rule that is right for every object type:

- Primitive fields can take their values directly.
- Immutable fields such as `String` can be shared.
- Mutable lists need a new list container if you do not want to share additions/removals.
- If elements inside the list are also mutable, creating a new list is still not enough.
- Resources such as database connections, I/O streams, or executors should not be "cloned" according to a generic data-copying rule.

A copy constructor or copy method defined by the application helps express that policy clearly.

## 8. Complete Program: Copying Documents for Editing

In this example, each `Document` has a `String` title and a `List<String>` list of tags. The title and each tag are immutable strings; the tag list and the document object are mutable. Therefore, we need to separate the document object and the list container, while the strings can be shared.

Save the file **DocumentCopyDemo.java**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class DocumentCopyDemo {
    static class Document {
        String title;
        final List<String> tags;

        Document(String title, List<String> tags) {
            this.title = title;
            this.tags = new ArrayList<>(tags);
        }

        Document(Document source) {
            this(source.title, source.tags);
        }
    }

    static Document[] copyForEditing(Document[] source) {
        Objects.requireNonNull(source, "source");
        Document[] result = new Document[source.length];
        for (int i = 0; i < source.length; i++) {
            result[i] = source[i] == null
                    ? null
                    : new Document(source[i]);
        }
        return result;
    }

    public static void main(String[] args) {
        Document[] source = {
                new Document("Guide", List.of("java")),
                null
        };
        Document[] edited = copyForEditing(source);

        System.out.println("new array: " + (source != edited));
        System.out.println("new document: " + (source[0] != edited[0]));
        System.out.println("new tag list: "
                + (source[0].tags != edited[0].tags));
        System.out.println("same immutable tag: "
                + (source[0].tags.get(0) == edited[0].tags.get(0)));
        System.out.println("null preserved: " + (edited[1] == null));

        edited[0].title = "Revised";
        edited[0].tags.add("reviewed");

        System.out.println("source title: " + source[0].title);
        System.out.println("edited title: " + edited[0].title);
        System.out.println("source tags: " + source[0].tags);
        System.out.println("edited tags: " + edited[0].tags);
    }
}
```

Compile and run:

```shell
javac DocumentCopyDemo.java
java DocumentCopyDemo
```

Stdout:

```text
new array: true
new document: true
new tag list: true
same immutable tag: true
null preserved: true
source title: Guide
edited title: Revised
source tags: [java]
edited tags: [java, reviewed]
```

`new ArrayList<>(source.tags)` creates a new list while copying the references of the list's elements. That works for this example because the elements are immutable `String` objects. If changed to `List<MutableTag>`, the per-tag copy policy must be revisited.

Making the `tags` field `final` only prevents reassigning the field to another list; it does not prevent adding or removing list elements. The example intentionally shows that `final` does not replace immutability.

### Repeated Elements and Cycles Require a Separate Policy

If the source contains the same document at two positions, `copyForEditing` creates two separate new documents. It does not preserve the "two positions point to the same document" relationship. This is the right choice when each position should be edited independently, but may be wrong for models that must preserve shared identity.

If an object graph has cycles or multiple reference paths to the same object, simple recursive copying can loop infinitely or wrongly duplicate identity. When you truly need graph-level copying, you must keep an identity map from source objects to copied objects and decide which parts should preserve relationships. That is a broader problem than array copying.

## 9. Defensive Copies Must Protect at the Right Level

A defensive copy prevents an object from letting external code arbitrarily alter its internal structure.

For example, a class holding `String[]` labels can copy both on input and on output:

```java
// A complete class declaration, without main for standalone execution.
final class LabelSet {
    private final String[] labels;

    LabelSet(String[] labels) {
        this.labels = labels.clone();
    }

    String[] labels() {
        return labels.clone();
    }
}
```

Copying on input prevents callers from modifying slots of the original array and thereby changing the internal structure. Copying on output prevents callers from obtaining the internal array itself. Sharing the `String` instances opens no path to mutate their contents.

If `String[]` is replaced with `Task[]`, the two shallow copies above only protect the array slots. Callers can still mutate the `priority` of a shared `Task`. To prevent that, you need immutable elements, an appropriate read-only view, or independent copies according to the class policy.

Do not assume "getter returns a new array" means all internal state is already protected.

## 10. Choosing Depth Based on Data Ownership

| Need | Copy level usually sufficient |
| --- | --- |
| Try reordering references without mutating objects | Copy the outer array |
| Isolate values in an `int[]` | Copy the array |
| Isolate all values of an `int[][]` | Copy the outer array and each row |
| Keep a collection of strings while allowing each side to change its own slots | Copy the `String[]` array |
| Independently edit elements that have mutable state | Create new elements and copy the state that needs isolation |
| Preserve the identity structure of an object graph | Graph-copying protocol with an identity map |

Shallow copying is not inherently a bug. It is appropriate when sharing objects is intentional, when elements are immutable, or when only the container structure needs to be isolated. Problems arise when requirements demand state independence while code only separates the outer array.

Beyond depth, you must also consider the timing of the copy. If other threads are mutating the source or element objects, copying the array does not automatically create a consistent snapshot of all data. When consistency across multiple fields is required, the application must have a synchronization protocol or use properly published immutable values.

Creating a new array does not automatically make shared elements thread-safe either. Mutation rights and coordination still belong to the element objects and the application.

## 11. Easily Confused Mistakes

- **Seeing different arrays and concluding the data is completely independent:** you must check the references and mutable state further.
- **Testing by replacing an array slot and assuming mutating an object is also safe:** you must test both kinds of operations.
- **Using String elements to prove all objects are independent:** immutable strings mask the effect of reference sharing.
- **Copying each row and calling it a deep copy for every two-dimensional array:** sufficient when rows hold primitives, not enough if rows hold mutable objects.
- **Assuming final makes the referenced object immutable:** `final` locks reassignment of the variable or field, not the entire object behind it.
- **Using a generic copy helper without defining which fields are shared:** easily under-copies data that should be separated or copies resources that should not be cloned.

## 12. Practice to Test Your Mental Model

1. In the task program, replace `copy[0].priority = 7` with assigning a new `Task` to `copy[0]`. Predict the value in the source before running.
2. Change a `String[]` array to a `StringBuilder[]` array. Copy the array and call `append` on an element. Explain why the result differs from assigning a new string.
3. Create an `int[][]` with one `null` row and two rows of different lengths. Verify that `copyIntRows` preserves the shape and isolates the state of each non-null row.
4. Have two positions of a source array point to the same `Document`. Decide whether you want the copy to preserve shared identity or split into two documents; only then choose how to copy.
5. For a class holding `Task[]`, list the external mutations that cloning the input/output array blocks, and the mutations that still pass through the element objects.

When evaluating a copy, draw the reference paths after the operation and identify exactly which objects are new, which remain shared, and who is allowed to mutate them.
