# Nested Loops and Flow Control with break and continue

> **Chapter:** The for-each Loop · **Module:** `JAVA_VERSION_JAVA5`  
> **Focus:** Using nested **enhanced `for`** (for-each) loops to iterate over arrays, collections, and grouped data; accurately determining the scope of `break`, `continue`, and **loop labels** (*labeled statements*). This mechanism has existed since Java 5 and continues to be used directly in modern Java.

## 1. Lesson Objectives

After this lesson, you can:

1. Write nested for-each loops to iterate over `int[][]`, `List<List<T>>`, and `Map<K, List<V>>`.
2. Explain when `break` only exits the innermost loop, and when `continue` only advances to the next iteration of that loop.
3. Use `break label;` to exit **a labeled loop** once data is found.
4. Use `continue label;` to skip to **the next iteration of an enclosing loop** when wanting to skip an entire group.
5. Distinguish `break`, `continue`, `return`, and the behavior of `break` inside a `switch` nested within a loop.
6. Recognize limitations of for-each: no automatic index, cannot arbitrarily modify collection structure during iteration, and must handle `null` data properly.
7. Choose clear, maintainable options for searching, filtering, or aggregating data.

**Rule to remember early:** Without a label, `break` and `continue` act on **the innermost loop construct enclosing that statement** (for `break`, the innermost `switch` can also be the target). With a label, they act on **the specified statement** according to Java rules; `continue label` is only valid if the label identifies an enclosing loop.

## 2. Review of Enhanced for-each Syntax

For-each is syntax added by Java 5:

```java
for (ElementType element : source) {
    // Xử lý một phần tử.
}
```

`source` must have an array type or a type implementing `Iterable`. The compiler determines the traversal method according to the source type:

```java
int[] numbers = {1, 2, 3};

for (int number : numbers) {
    System.out.println(number);
}

List<String> cities = List.of("Hà Nội", "Đà Nẵng");

for (String city : cities) {
    System.out.println(city);
}
```

`List.of(...)` was added in Java 9; the for-each syntax in both examples remains a feature from Java 5.

When the source is an `Iterable<T>`, for-each uses an `Iterator` to step through elements. Conceptually, the code:

```java
for (String city : cities) {
    System.out.println(city);
}
```

is conceptually equivalent to:

```java
for (Iterator<String> it = cities.iterator(); it.hasNext(); ) {
    String city = it.next();
    System.out.println(city);
}
```

This is a model explaining the traversal mechanism; the compiler also handles generic type details and variable scoping. With **arrays**, enhanced for compiles to traversing positions in the array.

Important properties:

- Each loop retrieves **elements one by one** from the source in the iteration order defined by the source.
- The element variable (e.g., `city`) is declared in the loop; it does not provide an index.
- Reassigning the element variable **does not mean** changing the slot holding the element in the array or collection.
- Iteration order on a `List` follows positional index order; with `Set` or `Map.entrySet()`, order depends on the data structure and iterator contract.
- If the source expression to be iterated is `null`, the loop will throw `NullPointerException` when starting iteration.

## 3. Nested for-each: One Loop for Groups, One Loop for Elements

To iterate over a two-dimensional array `int[][]`, write two for-each loops:

```java
int[][] grid = {
    {1, 2, 3},
    {4, 5},
    {6, 7, 8, 9}
};

for (int[] row : grid) {
    for (int value : row) {
        System.out.print(value + " ");
    }
    System.out.println();
}
```

Output:

```text
1 2 3
4 5
6 7 8 9
```

On each iteration of the outer loop, `row` points to a sub-array. The inner loop finishes traversing that sub-array before the outer loop takes the next row. Row lengths can vary, because `int[][]` is an **array of arrays**, not required to be rectangular.

Diagram:

```text
for (row : grid)
    |
    +-- row 0: for (value : row) --> 1, 2, 3
    |
    +-- row 1: for (value : row) --> 4, 5
    |
    +-- row 2: for (value : row) --> 6, 7, 8, 9
```

With collections, the structure is similar:

```java
List<List<String>> groups = List.of(
    List.of("An", "Bình"),
    List.of("Chi"),
    List.of("Dung", "Hà")
);

for (List<String> group : groups) {
    for (String name : group) {
        System.out.println(name);
    }
}
```

Nested for-each fits well when data has a **simple hierarchical structure**: group → element, row → cell, order → line item. There is no need to use an indexed loop if the algorithm does not depend on element positions.

## 4. Unlabeled `break`: Exits Only the Innermost Loop

`break;` immediately terminates **the innermost loop enclosing the statement**; execution continues at the statement after that loop. With nested loops, the outer loop **can still continue**.

Example: print numbers in each row only until encountering a number with remainder 2 when divided by 3:

```java
int[][] rows = {
    {1, 2, 3},
    {4, 5, 6},
    {7, 8, 9}
};

for (int[] row : rows) {
    for (int number : row) {
        if (number % 3 == 2) {
            break; // Chỉ thoát vòng for-each của number.
        }
        System.out.print(number + " ");
    }
}
```

Output:

```text
1 4 7
```

Execution trace:

| Row Being Checked | Action | Result |
| --- | --- | --- |
| `{1, 2, 3}` | Print `1`; encounter `2` so `break` | Skips the remainder of this row |
| `{4, 5, 6}` | Print `4`; encounter `5` so `break` | Outer loop still moves to the next row |
| `{7, 8, 9}` | Print `7`; encounter `8` so `break` | Traversal finishes |

**Common misconception:** `break;` inside an inner loop **does not automatically exit all loops**. If you need to stop the entire search process, use a labeled `break`, `return` inside an appropriate method, or refactor into a small helper method.

## 5. Unlabeled `continue`: Skips the Remainder of the Innermost Iteration

`continue;` **does not terminate the entire loop**. It skips the remaining code in the current iteration and starts the next iteration of the innermost loop.

```java
int[][] rows = {
    {1, 2, 3},
    {4, 5, 6},
    {7, 8, 9}
};

for (int[] row : rows) {
    for (int value : row) {
        if (value % 2 == 0) {
            continue; // Bỏ qua số chẵn trong vòng trong.
        }
        System.out.print(value + " ");
    }
}
```

Output:

```text
1 3 5 7 9
```

Here, encountering `2` only causes the inner loop to skip printing `2`. The inner loop can still read `3` in **the same row**. Only after the inner loop finishes its elements does the outer loop move to the next row.

Quick comparison:

| Statement Placed in Inner Loop | What Is Skipped/Exited | Does the Outer Loop Continue? |
| --- | --- | --- |
| `break;` | The entire remainder of the **inner loop** | Yes, if the outer loop still has elements |
| `continue;` | Remaining code of **one iteration of the inner loop** | Yes, after the inner loop completes |
| `return;` | The entire remainder of the **method** | No, the method has finished |

You can only use `return` when wanting to exit the current method and the return type permits. Using `return` in a method with a non-`void` return type must return a corresponding value.

## 6. Exiting the Outer Loop with `break label;`

A **label** is an identifier followed by a colon `:`, placed immediately before the statement to be labeled:

```java
search:
for (String[] group : groups) {
    // ...
}
```

`break search;` terminates the statement labeled `search`, even when this command is nested deep inside multiple loops.

### 6.1. Example Finding the First Element

```java
String[][] codes = {
    {"A1", "A2"},
    {"B1", "B2"},
    {"C1", "C2"}
};

boolean found = false;

search:
for (String[] group : codes) {
    for (String code : group) {
        if ("B1".equals(code)) {
            found = true;
            break search; // Thoát cả vòng ngoài mang nhãn search.
        }
    }
}

System.out.println(found); // true
```

Execution flow:

```text
search: vòng ngoài
  nhóm A -> kiểm tra A1, A2
  nhóm B -> kiểm tra B1 -> match
                              |
                         break search
                              |
                              v
              câu lệnh sau toàn bộ vòng search
```

With an unlabeled `break;` in this case, the program would only exit the loop scanning `code` in group B and still scan group C. `break search;` is suitable when finding one element is enough and you want to **stop the entire traversal**.

### 6.2. Label Placement Must Be in the Right Place

Valid:

```java
outer:
for (List<String> group : groups) {
    for (String name : group) {
        if ("Chi".equals(name)) {
            break outer;
        }
    }
}
```

The `outer` label attaches to the **outer for-each loop**. A label name is not a variable, not a string, and not a method name; write `break outer;` directly, not `break "outer";`.

Java has no `goto` statement for arbitrary jumps. A `break label` statement can only target a labeled statement **enclosing** the usage site.

## 7. Moving to the Next Group with `continue label;`

`continue outer;` jumps to **the next iteration** of the loop labeled `outer`, skipping the remainder of the current outer iteration, including any unvisited elements in the inner loop.

Example: skip **the entire row** if that row contains a negative value:

```java
import java.util.Arrays;

int[][] rows = {
    {1, 2},
    {3, -1, 4},
    {5, 6}
};

nextRow:
for (int[] row : rows) {
    for (int value : row) {
        if (value < 0) {
            continue nextRow;
        }
    }
    System.out.println(Arrays.toString(row));
}
```

Output:

```text
[1, 2]
[5, 6]
```

How it runs:

- Row `{1, 2}`: no negative numbers; the inner loop finishes and the row is printed.
- Row `{3, -1, 4}`: encounters `-1`, `continue nextRow;` jumps to **the next row**. Does not check `4` and does not run the print statement.
- Row `{5, 6}`: valid; printed.

**Comparison with `break nextRow;`:** If replaced with `break nextRow;` on the negative-number condition, the program would **terminate the entire outer loop**, so the last row would not be processed either.

### 7.1. Four Different Control Paths

Suppose two for-each loops are nested as follows:

```java
outer:
for (List<String> group : groups) {
    for (String item : group) {
        if (/* condition */ false) {
            // Chọn một trong bốn lệnh tùy mục tiêu:
            // break;
            // continue;
            // break outer;
            // continue outer;
        }
    }
}
```

| Statement | Control Target | Effect |
| --- | --- | --- |
| `break;` | End of inner loop | Moves to the code after the inner loop in the current outer iteration |
| `continue;` | Next iteration of inner loop | Skips the remainder of processing `item` |
| `break outer;` | After the entire outer loop | Stops searching across all groups |
| `continue outer;` | Next iteration of outer loop | Skips the remainder of the current group |

The expression `if (/* condition */ false)` in the example is merely an **illustrative skeleton**, not describing compile rules of a complete program; replace it with a real condition when writing code.

## 8. Syntax Rules and Limitations of Labels

Java supports **labeled statements**. Several important rules:

1. Write a label in the form `name: statement`, e.g., `outer: for (...) { ... }`.
2. `break name;` can transfer control out of an appropriate **labeled statement**.
3. `continue name;` requires the label to designate **an iteration statement** such as `for`, `while`, or `do-while`; you cannot `continue` to an ordinary block.
4. The label target must enclose the `break`/`continue` statement within a valid scope; you cannot jump to a label in another method.
5. Label names should reflect behavior: `search`, `nextRow`, `outerGroup`. Avoid creating too many labels that make control flow hard to read.

Example:

```java
outer:
for (int[] row : rows) {
    for (int value : row) {
        if (value == 0) {
            continue outer; // Đúng: nhãn gắn với for-each ngoài.
        }
    }
}
```

Meanwhile:

```java
block: {
    if (shouldStop) {
        break block;    // Hợp lệ nếu shouldStop đã được khai báo.
    }
    performWork();
}

// continue block; // Không hợp lệ: block không phải vòng lặp.
```

The snippet about `block` illustrates syntax; `shouldStop` and `performWork()` represent components already declared in real code. In most collection-iteration problems, labels should be attached directly to **loops** so readers can follow easily.

## 9. Special Case When a `switch` Is Inside a Loop

An unlabeled `break;` can exit **the innermost `switch` statement** instead of exiting the for-each loop.

Example using traditional `switch` statement syntax, still valid in modern Java:

```java
outer:
for (List<String> group : groups) {
    for (String item : group) {
        switch (item) {
            case "SKIP_GROUP":
                continue outer; // Bỏ cả lượt nhóm ngoài.
            case "STOP":
                break outer;    // Kết thúc toàn bộ vòng nhóm.
            default:
                break;          // Chỉ thoát switch statement.
        }
        System.out.println(item); // Chạy sau default: break;
    }
}
```

In this snippet, `break;` in the `default` branch terminates **`switch`**, and then executes `System.out.println(item)`. It does not terminate the inner for-each loop.

If using a `switch` expression or `case ... ->` syntax (Java enhancements after Java 5), the rules of `break` in each construct differ; read the specific `switch` form being used carefully. When wanting to stop an outer loop, `break outer;` still explicitly specifies the target per labeled statement rules.

## 10. Using `return` Instead of Labels When Extracting Search Into a Method

Many search algorithms can be presented more clearly when extracted into a method returning a result:

```java
import java.util.List;
import java.util.Optional;

static Optional<String> findFirstByPrefix(
        List<List<String>> groups, String prefix) {

    for (List<String> group : groups) {
        for (String value : group) {
            if (value.startsWith(prefix)) {
                return Optional.of(value); // Thoát luôn khỏi phương thức.
            }
        }
    }

    return Optional.empty(); // Duyệt xong vẫn không tìm thấy.
}
```

Usage:

```java
List<List<String>> groups = List.of(
    List.of("P-100", "X-200"),
    List.of("A-001", "P-300")
);

Optional<String> match = findFirstByPrefix(groups, "A-");
System.out.println(match.orElse("Không tìm thấy")); // A-001
```

The `Optional` API dates from Java 8; the example uses it as a way to represent a **potentially absent** result in modern Java. Lessons on for-each, `return`, and control statements remain based on language rules still in effect.

**Choosing by intent:**

| Situation | Suggestion |
| --- | --- |
| Only need to stop inner loop, still iterate next groups | `break;` |
| Need to skip one element inside a group | `continue;` |
| Need to stop both loops but still have post-processing in the same method | `break outer;` |
| Need to skip an entire group and move to the next group | `continue outer;` |
| Found result and nothing else needed in the method | `return result;` |
| Need multi-step data transformation and logic gets messy | Extract methods or name conditions clearly |

There is no need to avoid labels at all costs: labels are useful when there are only one or two nesting levels and they directly express “stop searching” or “skip group”. With many levels and many conditions, extracting a method is usually more maintainable.

## 11. Nested for-each With `Map<K, List<V>>`

`Map` does not directly implement `Iterable`, so you cannot write `for (Entry e : map)`. Iterate over a view such as `entrySet()`, `keySet()`, or `values()`.

Example totaling item quantities per group:

```java
Map<String, List<Integer>> quantities = new LinkedHashMap<>();
quantities.put("Hà Nội", List.of(2, 3));
quantities.put("Đà Nẵng", List.of(4, 1));

for (Map.Entry<String, List<Integer>> entry : quantities.entrySet()) {
    int total = 0;

    for (int quantity : entry.getValue()) {
        if (quantity <= 0) {
            continue; // Bỏ số lượng không hợp lệ trong nhóm hiện tại.
        }
        total += quantity;
    }

    System.out.println(entry.getKey() + ": " + total);
}
```

Output:

```text
Hà Nội: 5
Đà Nẵng: 5
```

`LinkedHashMap` is used to preserve traversal order matching insertion order in the example; `HashMap` does not promise the same order. If you want to **skip an entire group** when encountering a negative value, an unlabeled `continue` in the inner loop is not enough: you need a labeled `continue` attached to the loop iterating `entrySet()`.

Example:

```java
entries:
for (Map.Entry<String, List<Integer>> entry : quantities.entrySet()) {
    for (Integer quantity : entry.getValue()) {
        if (quantity == null || quantity < 0) {
            continue entries;
        }
    }
    System.out.println("Nhóm hợp lệ: " + entry.getKey());
}
```

In real code, define clear policies for `null` values, empty lists, and maps modified during iteration.

## 12. Important Notes on `null`, Loop Variables, and Data Types

### 12.1. A Nested Row Can Be `null`

A two-dimensional array in Java is an array of array references; a row can be `null`:

```java
int[][] matrix = {
    {1, 2},
    null,
    {3, 4}
};

for (int[] row : matrix) {
    if (row == null) {
        continue; // Bỏ qua hàng null.
    }

    for (int value : row) {
        System.out.println(value);
    }
}
```

In the case above, `continue;` belongs to the **outer loop** because it is not placed inside the inner loop. If you omit the check and run `for (int value : row)` when `row == null`, a `NullPointerException` will occur.

### 12.2. Auto-Unboxing Can Fail When an Element Is `null`

```java
List<Integer> values = new ArrayList<>();
values.add(1);
values.add(null);
values.add(3);

// for (int value : values) {
//     System.out.println(value); // Có thể NPE khi lấy null và unbox.
// }
```

If data can contain `null`, iterate using `Integer` and handle explicitly:

```java
for (Integer value : values) {
    if (value == null) {
        continue;
    }
    System.out.println(value.intValue());
}
```

### 12.3. Reassigning the for-each Variable Does Not Modify Original Elements

```java
int[] numbers = {1, 2, 3};

for (int number : numbers) {
    number *= 10; // Chỉ thay đổi biến cục bộ number.
}

System.out.println(Arrays.toString(numbers)); // [1, 2, 3]
```

Similarly, with collections, assigning `element = newValue;` does not change the position in the list. If you want to **update an element at a specific position**, use an indexed `for` loop, `ListIterator.set`, or an appropriate replacement API (such as `List.replaceAll` on a list supporting modification).

If the element is a **reference to a mutable object**, calling a method that alters the object's state through that reference can still change the data observed through the collection. Distinguish replacing **the stored reference** from mutating **the object's state**.

## 13. Avoid Structurally Modifying a Collection During for-each

With many collections such as `ArrayList`, enhanced for uses an iterator with a **best-effort** structural modification detection (*fail-fast*) mechanism. Calling `list.remove(...)` or `list.add(...)` directly during for-each can lead to `ConcurrentModificationException`; do not build logic relying on when the exception appears.

Avoid:

```java
List<String> names = new ArrayList<>(List.of("An", "Bình", "Chi"));

for (String name : names) {
    if (name.startsWith("B")) {
        // names.remove(name); // Có thể gây ConcurrentModificationException.
    }
}
```

If conditional element removal is needed, the appropriate API is `removeIf` (Java 8+) when only filtering a collection:

```java
List<String> names = new ArrayList<>(List.of("An", "Bình", "Chi"));

names.removeIf(name -> name.startsWith("B"));
System.out.println(names); // [An, Chi]
```

Or use an explicit iterator when needing to control removal at the exact traversal step:

```java
Iterator<String> it = names.iterator();

while (it.hasNext()) {
    String name = it.next();
    if (name.equals("Chi")) {
        it.remove(); // Hợp lệ nếu iterator hỗ trợ remove().
    }
}
```

**Note:** Not every collection allows modification, and not every iterator supports `remove()`. Concurrent collections may have different iterator mechanisms, such as snapshot or *weakly consistent*; execution rules depend on the collection type. A “filtering” task should choose an explicit API rather than using `break`/`continue` to mask collection modification issues.

For-each works well for **reading, aggregating, or interacting with each element**; when needing to modify a list by index or remove during iteration, switch to a tool that satisfies the right contract.

## 14. Cost, Ordering, and Algorithm Design

If there are `R` groups and each group contains `C` elements, two nested loops normally require at most `O(R × C)` element-processing steps. With groups of varying sizes, the actual number of iterations is:

\[
\sum_{i=1}^{R} \lvert group_i \rvert
\]

`break outer;` can help **terminate early** when a result is found; `continue outer;` can skip remaining elements in a group. Still, worst-case complexity equals the total number of elements if full traversal is needed.

Things to evaluate:

- **Iteration order:** depends on data structure (`List`, `LinkedHashMap`, `HashSet`, etc.).
- **Iteration count:** two nested for-each loops normally sum element counts; if each element is compared against **every element** of another collection, the pair count can be the product of both sizes.
- **Exit condition:** if only one result is needed, early exit helps; if counting all matches, do not `break` on the first match.
- **Nesting depth:** many nested levels make labels and state hard to follow; consider extracting methods.
- **Indices:** enhanced for does not provide automatic indices. If the algorithm needs row/column coordinates, positions to modify elements, or adjacent element access, use an indexed loop.

**Example needing indices:** accessing `matrix[row][col]` to compare with `matrix[row][col + 1]`. A `for (int row = 0; row < matrix.length; row++)` loop will fit better than manually incrementing multiple counters inside for-each.

## 15. Complete Example: Combining `break`, `continue`, and Labels

Create the file `EnhancedForControlDemo.java`. This program uses `List.of` (Java 9+) and `removeIf` (Java 8+), so run it verbatim with **JDK 11+**. The syntax of enhanced for-each, `break`, `continue`, and labels still relies on rules present since Java 5.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public final class EnhancedForControlDemo {
    private EnhancedForControlDemo() {}

    public static void main(String[] args) {
        int[][] grid = {
            {1, 2, -1},
            {3, 4, 5},
            {6, -1, 8}
        };

        // continue không nhãn: bỏ số âm hoặc số chẵn.
        System.out.print("positive odd: ");
        for (int[] row : grid) {
            for (int value : row) {
                if (value <= 0 || value % 2 == 0) {
                    continue;
                }
                System.out.print(value + " ");
            }
        }
        System.out.println(); // positive odd: 1 3 5

        // break có nhãn: tìm số đầu tiên lớn hơn 4, rồi dừng toàn bộ.
        System.out.print("first > 4: ");
        search:
        for (int[] row : grid) {
            for (int value : row) {
                if (value > 4) {
                    System.out.println(value);
                    break search;
                }
            }
        }

        // continue có nhãn: bỏ toàn bộ hàng có số âm.
        System.out.println("valid rows:");
        nextRow:
        for (int[] row : grid) {
            for (int value : row) {
                if (value < 0) {
                    continue nextRow;
                }
            }
            System.out.println(Arrays.toString(row));
        }

        // break không nhãn: mỗi nhóm dừng khi gặp "stop".
        List<List<String>> groups = List.of(
            List.of("a", "stop", "z"),
            List.of("b", "c", "stop", "d")
        );
        System.out.print("before stop: ");
        for (List<String> group : groups) {
            for (String token : group) {
                if ("stop".equals(token)) {
                    break;
                }
                System.out.print(token + " ");
            }
        }
        System.out.println(); // before stop: a b c

        // Map cần duyệt entrySet, sau đó mới duyệt collection giá trị.
        Map<String, List<Integer>> scores = new LinkedHashMap<>();
        scores.put("team-A", List.of(2, 3));
        scores.put("team-B", List.of(4));

        for (Map.Entry<String, List<Integer>> entry : scores.entrySet()) {
            int sum = 0;
            for (int score : entry.getValue()) {
                sum += score;
            }
            System.out.println(entry.getKey() + "=" + sum);
        }

        // Thay đổi cấu trúc: dùng API phù hợp sau khi lặp.
        List<String> items = new ArrayList<>(List.of("keep", "remove", "keep"));
        items.removeIf("remove"::equals);
        System.out.println(items);
    }
}
```

Compile and run:

```bash
javac EnhancedForControlDemo.java
java EnhancedForControlDemo
```

Expected output:

```text
positive odd: 1 3 5
first > 4: 5
valid rows:
[3, 4, 5]
before stop: a b c
team-A=5
team-B=4
[keep, keep]
```

**Note on the example:** `LinkedHashMap`'s ordering by insertion order makes the output deterministic. `List.of` is used for read-only collections; the `items` list uses `ArrayList` because conditional removal is needed.

## 16. Common Errors and How to Handle Them

| Error or Misconception | Why It Is Wrong | How to Fix |
| --- | --- | --- |
| Thinking `break;` in the inner loop stops all loops | Unlabeled `break` only exits the innermost loop | Use `break outer;` or `return` in a suitable method |
| Thinking `continue;` skips the entire current group | Without a label, it only skips one iteration of the innermost loop | Use `continue outer;` labeling the group loop |
| Writing `continue label;` with a label on a regular block | Labeled `continue` must target a loop | Attach the label directly to `for`/`while`/`do-while` |
| Using `break;` in `switch` expecting to exit the `for` loop | `break` exits the innermost `switch` | Use a loop label when needed |
| Iterating directly over a `Map` as an `Iterable` | `Map` does not have the `Iterable` interface | Iterate over `entrySet()`, `keySet()`, or `values()` |
| Ignoring `null` rows of a two-dimensional array | Inner for-each on `null` causes NPE | Check `row == null` before iterating |
| Using `int` to iterate `List<Integer>` containing `null` | Auto-unboxing `null` causes NPE | Iterate as `Integer` and check for `null` |
| Reassigning the for-each variable to modify elements | The variable is a local variable of the iteration | Use indices/iterator/`ListIterator` or a replacement API |
| Removing/adding directly inside enhanced for of an `ArrayList` | Structural modification outside the iterator can cause CME | Use `removeIf` or a supported iterator |
| Believing fail-fast always detects every modification | Change detection is best effort | Design so structure is not modified against contract during iteration |
| Too many labels across many nesting levels | Control flow becomes hard to follow | Extract methods and return early |
| Thinking enhanced for always iterates in insertion order | Order depends on the source/iterator | Choose a structure with an appropriate ordering contract |

## 17. Self-Check Exercises

### Exercise 1 — Predict Output With `break`

```java
int[][] values = {{1, 2, 3}, {4, 5, 6}};

for (int[] row : values) {
    for (int n : row) {
        if (n == 2 || n == 5) {
            break;
        }
        System.out.print(n + " ");
    }
}
```

**Question:** What is the output? Does the outer loop run the second row?

**Answer:** `1 4 ` (with a space after each printed number). The inner loop stops at `2` in the first row, yet the outer loop still runs the second row and stops the inner loop at `5`.

### Exercise 2 — Predict Output With `continue`

```java
int[][] values = {{1, 2}, {3, 4}};

for (int[] row : values) {
    for (int n : row) {
        if (n % 2 == 0) {
            continue;
        }
        System.out.print(n + " ");
    }
}
```

**Answer:** `1 3`. `continue` skips even numbers, not the entire row.

### Exercise 3 — Search and Exit Everything

Given a list of code groups:

```java
List<List<String>> groups = List.of(
    List.of("AA", "BB"),
    List.of("CC", "DD"),
    List.of("EE")
);
```

**Requirement:** Write two for-each loops searching for `"DD"`; once found, stop both loops while still executing a print statement for the result in the same method.

**Suggested answer:**

```java
boolean found = false;

search:
for (List<String> group : groups) {
    for (String code : group) {
        if ("DD".equals(code)) {
            found = true;
            break search;
        }
    }
}
System.out.println(found); // true
```

### Exercise 4 — Skip an Entire Group

Given `List<List<Integer>>`; need to **print groups that contain no negative numbers**. Should you use `continue;` or `continue outer;` when encountering a negative element in the inner loop?

**Answer:** Use `continue outer;` with label `outer` placed before the group-iterating loop. `continue;` only skips one negative number and could still mistakenly print the group.

### Exercise 5 — Avoid Collection Modification Errors

Why can the following snippet fail and what replacement is reasonable?

```java
List<String> names = new ArrayList<>(List.of("An", "Bình", "Chi"));

for (String name : names) {
    if (name.startsWith("B")) {
        names.remove(name);
    }
}
```

**Answer:** Modifying the structure of `ArrayList` outside the iterator used by for-each can cause `ConcurrentModificationException`. It can be replaced with `names.removeIf(name -> name.startsWith("B"));`.

### Exercise 6 — Choose the Appropriate Iteration Approach

You need to update `matrix[r][c]` based on the cell to its left `matrix[r][c - 1]`. Is nested for-each the best choice?

**Answer:** Usually not. An indexed loop helps manage `r`, `c` and avoid accessing `c - 1` when `c == 0`. For-each fits better when only needing to traverse or process individual values without needing coordinates.

## 18. Modern Java Application Checklist

Before putting nested for-each loops into production code, self-check:

- Is the input data an **array** or **`Iterable`**? Can it contain `null` at the outer level, group level, or element level?
- Is the loop doing work **per element**, **per group**, or **finding the first result**?
- Should the stopping condition affect **one loop**, **a labeled outer loop**, or **the entire method**?
- With `continue outer;`, is all code after the inner loop for the current group skipped as required?
- Is there an inner `switch` changing the target of `break;`?
- Is the collection being **structurally modified** while enhanced for is using its iterator?
- If **order or indices** are needed, are the source structure and loop type suitable?
- Is the nesting of loops too deep and hard to read? Should a method be extracted?

## Official References

- [Java Language Specification — 14.14.2 Enhanced for Statement](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.14.2): syntax and semantics of enhanced for.
- [Java Language Specification — 14.15 `break` Statement](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.15): control targets and labeled break.
- [Java Language Specification — 14.16 `continue` Statement](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.16): control targets and labeled continue.
- [Java Language Specification — 14.7 Labeled Statements](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.7): scope and rules of labels.
- [Java SE API — `Iterable<T>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Iterable.html): contract for creating an iterator for for-each.
- [Java SE API — `Iterator<E>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Iterator.html): iterating and removing elements via iterator.
- [Java SE API — `Collection<E>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collection.html): operations such as `removeIf`.
- [Java SE API — `Map<K,V>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html): the `entrySet()`, `keySet()`, and `values()` views.

**Remember:** Nested for-each loops naturally express iterating over grouped data. `break;` stops the innermost construct, `continue;` skips the current iteration; when needing to control **an outer loop**, place a meaningful label and use `break label;` or `continue label;`. Combine flow-control rules with understanding of iterators, data sources, and collection mutability to write safe, clear Java code that remains suitable for modern JDKs.
