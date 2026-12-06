# Reversing Comparators with Collections.reverseOrder

## 1. When is reversing comparison order needed?

In Java, many collections can sort or retrieve elements in a defined order. For example, a list of scores is normally sorted in ascending order, yet a leaderboard screen needs high scores first. A `TreeSet` might need to iterate keys from largest to smallest, or a `PriorityQueue` might need to retrieve the largest value first.

If elements already support natural ordering via `Comparable`, we can use `Collections.reverseOrder()` to create a comparator in reverse order. If a business comparator already exists, `Collections.reverseOrder(comparator)` creates a comparator that reverses that ordering.

These two overloads have been provided since Java 5 and remain useful in modern Java. They allow reusing existing comparison rules without rewriting comparison logic just to flip direction.

This lesson belongs to the **Collection Utilities** chapter of module `JAVA_VERSION_JAVA5`. The content focuses on how to reverse ordering properly, the difference from reversing element positions, the impact on ordered collections, rules for handling equal values and `null`, along with common mistakes when designing a `Comparator`.

## 2. Two overloads of Collections.reverseOrder

The utility class `java.util.Collections` provides two main methods:

```java
// Đảo thứ tự tự nhiên của các phần tử Comparable.
public static <T extends Comparable<? super T>>
Comparator<T> reverseOrder()

// Đảo thứ tự của comparator đã cung cấp.
public static <T> Comparator<T> reverseOrder(Comparator<T> cmp)
```

Usage:

```java
Comparator<Integer> descendingNumbers = Collections.<Integer>reverseOrder();

Comparator<String> descendingNames =
        Collections.reverseOrder(String.CASE_INSENSITIVE_ORDER);
```

Meaning:

| Method | Input | Result |
| --- | --- | --- |
| `Collections.reverseOrder()` | No comparator needed; elements must have natural ordering | Comparator reversing natural ordering |
| `Collections.reverseOrder(cmp)` | An existing comparator | Comparator reversing the comparison result of `cmp` |

For a comparator `cmp`, the reversed order can be understood as:

```java
reverse.compare(a, b) == cmp.compare(b, a)
```

In other words, if `cmp` places `a` before `b`, the reversed comparator will place `b` before `a`. If `cmp` considers two elements equal (returns `0`), the reversed comparator also considers them equal.

### 2.1. Reversing natural ordering

Types such as `Integer`, `Long`, `String`, and many standard library types already implement `Comparable`. For those types, there is no need to write an ascending comparator manually:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<Integer> scores = new ArrayList<Integer>();
scores.add(72);
scores.add(95);
scores.add(81);
scores.add(95);

Collections.sort(scores, Collections.<Integer>reverseOrder());

System.out.println(scores); // [95, 95, 81, 72]
```

`Collections.reverseOrder()` returns a comparator for `Collections.sort` to use when sorting. The `scores` list is reordered in place; the comparator does not create a new list itself.

### 2.2. Reversing a custom comparator

If ordering depends on business rules, define the forward comparator first and then reverse it:

```java
import java.util.Comparator;

class Ticket {
    final int priority;
    final String code;

    Ticket(int priority, String code) {
        this.priority = priority;
        this.code = code;
    }
}

Comparator<Ticket> byPriorityAscending =
        new Comparator<Ticket>() {
    @Override
    public int compare(Ticket a, Ticket b) {
        if (a.priority < b.priority) return -1;
        if (a.priority > b.priority) return 1;
        return a.code.compareTo(b.code);
    }
};

Comparator<Ticket> byPriorityDescending =
        Collections.reverseOrder(byPriorityAscending);
```

In the example, the forward comparator puts smaller priority first; the reversed comparator puts larger priority first. The ticket code comparison rule is also reversed because the entire comparator is reversed.

If you want larger priority first while keeping ticket codes ascending, design the comparator directly according to the ordering requirement, for example:

```java
Comparator<Ticket> byPriorityDescendingThenCodeAscending =
        new Comparator<Ticket>() {
    @Override
    public int compare(Ticket a, Ticket b) {
        if (a.priority > b.priority) return -1;
        if (a.priority < b.priority) return 1;
        return a.code.compareTo(b.code);
    }
};
```

Do not assume that reversing a multi-criteria comparator only reverses the first criterion. `Collections.reverseOrder(comparator)` reverses **the entire ordering relation** that comparator describes.

## 3. Using reverseOrder to sort a List

`Collections.sort(list, comparator)` sorts a list according to a comparator. You can use the overload without writing a new comparator:

```java
List<String> names = new ArrayList<String>();
names.add("An");
names.add("Minh");
names.add("Binh");

Collections.sort(names, Collections.<String>reverseOrder());

System.out.println(names); // [Minh, Binh, An]
```

Here `String.compareTo` defines natural lexicographical order; the reversed comparator places lexicographically larger strings first. This is ordering by Unicode code units of `String`, not natural language rules or locale-based alphabetical ordering.

### 3.1. Using with List.sort in modern Java

Since Java 8, `List` has a `sort` method:

```java
names.sort(Collections.reverseOrder());
```

This notation still uses the same comparator. If you need to keep code compatible with Java 5, use `Collections.sort(list, comparator)`; there is no need to replace working older APIs just because newer syntax exists.

### 3.2. Stable sorting when the comparator considers two elements equal

`Collections.sort` is a **stable** sorting algorithm: elements that the comparator considers equal retain their original relative order.

For example, if the comparator only compares scores, two students with the same score are considered equal according to the comparator. With a stable sort, the original relative order of those two students is preserved.

Reversing a comparator does not change the equality condition:

```java
int result = comparator.compare(a, b);
int reversed = Collections.reverseOrder(comparator).compare(a, b);

// Nếu result == 0 thì reversed cũng == 0.
```

If a deterministic order is needed for elements with the same score, add a secondary criterion such as an identifier. Otherwise, stable sorting preserves input order, whereas structures like `PriorityQueue` do not guarantee FIFO when the comparator returns `0`.

## 4. Distinguishing Collections.reverseOrder and Collections.reverse

The two method names are similar yet solve **two completely different tasks**:

| Method | What does it do? | Does it modify the collection immediately? |
| --- | --- | --- |
| `Collections.reverseOrder()` | Creates a comparator reversing natural ordering | No |
| `Collections.reverseOrder(cmp)` | Creates a comparator reversing the order of `cmp` | No |
| `Collections.reverse(list)` | Reverses the positions of existing elements in a List | Yes, modifies the list in place |

Example:

```java
List<Integer> values = new ArrayList<Integer>();
values.add(3);
values.add(1);
values.add(2);

Collections.reverse(values);
System.out.println(values); // [2, 1, 3]
```

`Collections.reverse(values)` does not sort ascending or descending. It simply swaps elements from both ends inward. With input `[3, 1, 2]`, the result is `[2, 1, 3]`; this is not a descending-sorted list.

If the goal is sorting in descending order:

```java
Collections.sort(values, Collections.<Integer>reverseOrder());
System.out.println(values); // [3, 2, 1]
```

Another option in modern Java is sorting ascending and then calling `Collections.reverse`, but it is usually better to express the desired order directly with a comparator. Using a comparator also allows reusing the same rule in `TreeSet`, `TreeMap`, or `PriorityQueue`.

## 5. Using reversed comparators in TreeSet and TreeMap

Ordered collections such as `TreeSet` and `TreeMap` accept a comparator in their constructor. Therefore, descending order can be maintained immediately upon inserting elements without re-sorting after every update.

### 5.1. TreeSet

```java
import java.util.Collections;
import java.util.Set;
import java.util.TreeSet;

Set<Integer> descending = new TreeSet<Integer>(
        Collections.<Integer>reverseOrder());

descending.add(10);
descending.add(30);
descending.add(20);

System.out.println(descending); // [30, 20, 10]
```

`TreeSet` maintains elements according to the comparator. Iterating from start to end yields descending order because the comparator is reversed.

### 5.2. TreeMap

```java
import java.util.Collections;
import java.util.Map;
import java.util.TreeMap;

Map<String, Integer> counts = new TreeMap<String, Integer>(
        Collections.<String>reverseOrder());

counts.put("alpha", 1);
counts.put("gamma", 3);
counts.put("beta", 2);

System.out.println(counts.keySet()); // [gamma, beta, alpha]
```

Keys are traversed according to the descending comparator. Map values are not reversed; only **key ordering** changes.

### 5.3. Comparators also determine uniqueness in TreeSet/TreeMap

For `TreeSet` and `TreeMap`, two elements/keys are considered to occupy the same position if the comparator returns `0`. This means the comparator not only determines order, but also affects whether a new element or key is added or replaces the value at an existing key.

For example, a comparator comparing only string length:

```java
Comparator<String> byLength =
        new Comparator<String>() {
    @Override
    public int compare(String a, String b) {
        if (a.length() < b.length()) return -1;
        if (a.length() > b.length()) return 1;
        return 0;
    }
};

Set<String> words = new TreeSet<String>(byLength);
words.add("cat");
words.add("dog");

System.out.println(words.size()); // 1
```

`"cat"` and `"dog"` differ under `equals`, yet the comparator returns `0` because they have the same length. Therefore `TreeSet` retains only one element under this ordering relation. Reversing the comparator with `Collections.reverseOrder(byLength)` still returns `0` for that pair, so it does not change the uniqueness rule.

When using a comparator for a sorted set/map, ensure the ordering is consistent with `equals` if behavior aligned with the general `Set`/`Map` contract is desired. If intentionally using an equivalence criterion different from `equals`, clearly understand the impact and document it in the API.

## 6. Using reverseOrder with PriorityQueue

`PriorityQueue` uses a comparator to determine the element at the head of the heap. By contract, the head element is the **smallest according to the queue's ordering**. Therefore, reversing the natural comparator brings the largest element under natural ordering to the head:

```java
import java.util.Collections;
import java.util.PriorityQueue;

PriorityQueue<Integer> maxFirst =
        new PriorityQueue<Integer>(11, Collections.<Integer>reverseOrder());

maxFirst.offer(10);
maxFirst.offer(30);
maxFirst.offer(20);

System.out.println(maxFirst.peek()); // 30
System.out.println(maxFirst.poll()); // 30
System.out.println(maxFirst.poll()); // 20
System.out.println(maxFirst.poll()); // 10
```

This is a common way to model a **max-heap** from `PriorityQueue`, which by default retrieves the smallest element first.

Points to remember:

- `peek` and `poll` operate according to the head of the heap.
- `PriorityQueue`'s iterator **does not guarantee iterating in priority order**.
- If you need all elements in order, repeatedly call `poll` on a copy of the queue or copy to a list and sort with the comparator.
- The comparator must be consistent and not depend on mutable state that changes while elements remain in the heap.

`Collections.reverseOrder()` only flips the comparison direction. It does not make `PriorityQueue` thread-safe and does not create an API that sorts the entire iterator.

## 7. Reversing multi-criteria comparators properly

A comparator can combine multiple criteria. When reversing the entire comparator, all criteria are reversed. Sometimes this does not match business requirements.

Suppose we want to sort employees by:

1. Rating descending.
2. Name ascending if ratings are equal.

You can write the comparator in the desired order from the start:

```java
class Employee {
    final int rating;
    final String name;

    Employee(int rating, String name) {
        this.rating = rating;
        this.name = name;
    }
}

Comparator<Employee> byRatingDescThenNameAsc =
        new Comparator<Employee>() {
    @Override
    public int compare(Employee a, Employee b) {
        if (a.rating > b.rating) return -1;
        if (a.rating < b.rating) return 1;
        return a.name.compareTo(b.name);
    }
};
```

Since Java 8, you can use comparator composition:

```java
Comparator<Employee> order =
        Comparator.comparingInt((Employee e) -> e.rating)
                  .reversed()
                  .thenComparing(e -> e.name);
```

Important point: `reversed()` is called **before** `thenComparing`, so only the rating criterion is reversed; the name criterion remains ascending.

If you write:

```java
Comparator<Employee> order =
        Comparator.comparingInt((Employee e) -> e.rating)
                  .thenComparing(e -> e.name)
                  .reversed();
```

then the entire combined order is reversed: rating descending **and** name descending when ratings are equal.

`Collections.reverseOrder(order)` also reverses the entire `order` comparator. Clearly determine whether you want to reverse **a single criterion** or **the entire ordering** before choosing how to write it.

For code that must remain Java 5 compatible, write an explicit comparator as in the first example. The `Comparator.comparingInt`, `thenComparing`, and `reversed()` APIs are modern options since Java 8 and remain supported in Java today.

## 8. Null and reversed comparators

`Collections.reverseOrder()` reverses the natural ordering of `Comparable` elements. Ordinary natural ordering is not defined for `null`, so do not pass null elements and expect the comparator to decide positions automatically. For types like `String` and `Integer`, comparing against null usually results in `NullPointerException`.

If business logic allows null, explicitly define whether null goes first or last. Since Java 8, you can use `Comparator.nullsFirst` or `Comparator.nullsLast` and then reverse the comparator:

```java
List<String> names = new ArrayList<String>();
names.add("An");
names.add(null);
names.add("Binh");

Comparator<String> nullFirstAscending =
        Comparator.nullsFirst(Comparator.naturalOrder());

names.sort(Collections.reverseOrder(nullFirstAscending));

System.out.println(names); // [Binh, An, null]
```

Initially `nullsFirst` places null before the strings; reversing the entire comparator moves null to the end and orders strings descending.

If Java 5 compatibility is needed, you can write a null-handling comparator yourself:

```java
Comparator<String> nullLastDescending =
        new Comparator<String>() {
    @Override
    public int compare(String a, String b) {
        if (a == b) return 0;
        if (a == null) return 1;  // null ở cuối.
        if (b == null) return -1;
        return b.compareTo(a);   // Đảo thứ tự tự nhiên.
    }
};
```

The null policy must be consistent across all comparisons. Do not mix a comparator that accepts null with another comparator that rejects null in the same ordered structure.

## 9. The Comparator contract must still be obeyed

`Collections.reverseOrder(cmp)` does not fix an inherently broken comparator. It only reverses the direction of the ordering provided by that comparator.

A comparator must satisfy important properties:

- **Sign antisymmetry:** the sign of `compare(a, b)` must be opposite to the sign of `compare(b, a)`.
- **Transitivity:** if `a` comes before `b` and `b` comes before `c`, then `a` must come before `c`.
- **Consistency with equality:** if `compare(a, b) == 0`, then comparing `a` and `c` must have the same sign as comparing `b` and `c`.
- A comparator should not change results unexpectedly across calls on the same data state.

A common faulty example is directly subtracting two integers:

```java
Comparator<Integer> unsafe =
        new Comparator<Integer>() {
    @Override
    public int compare(Integer a, Integer b) {
        return a - b; // Có thể tràn số.
    }
};
```

When large and small values are far apart, subtraction can overflow and flip the comparison sign. In that case, reversing the comparator cannot restore the correct order either.

Use a safe comparison method:

```java
Comparator<Integer> ascending =
        new Comparator<Integer>() {
    @Override
    public int compare(Integer a, Integer b) {
        return a.compareTo(b);
    }
};

Comparator<Integer> descending = Collections.reverseOrder(ascending);
```

In Java 7 and above you can use `Integer.compare(a, b)`; from Java 8 you can use `Comparator`'s factory/composition APIs.

### 9.1. Do not mutate comparison keys while inside an ordered collection

If a comparator relies on a mutable field and that field changes while the element remains in a `TreeSet`, `TreeMap`, or `PriorityQueue`, the internal structure may no longer match the new order. Reversing the comparator does not solve this problem.

A safer design is to use immutable comparison keys, or remove the element from the structure and re-add it after updating data under a controlled process.

### 9.2. Do not use a comparator to mutate data

A comparator should only **compare**. Do not modify elements, write business data, or perform I/O inside `compare`. A single sort may invoke the comparator many times and in an order the application should not assume. A comparator with side effects can produce unpredictable results and break the contract.

## 10. Performance and reusability

`Collections.reverseOrder(cmp)` creates a comparator reversing order based on the given comparator. Reuse the comparator if the application frequently uses the same rule, rather than creating multiple equivalent comparators at different call sites.

Example:

```java
private static final Comparator<Integer> DESCENDING_INTEGERS =
        Collections.<Integer>reverseOrder();

// Nhiều nơi có thể dùng chung:
Collections.sort(firstScores, DESCENDING_INTEGERS);
Collections.sort(secondScores, DESCENDING_INTEGERS);
```

There is no need for complex comparator caching if comparator creation is not on a hot path; more importantly, the comparison rule should be clear, consistent, and independent of mutable state.

The main cost of sorting still comes from the sorting algorithm and the number of comparator invocations. `reverseOrder` does not make data pre-sorted; it only supplies a comparison rule for the collection to use.

## 11. Complete runnable example

The following example uses Java 5-compatible syntax for the comparator, then demonstrates sort, TreeSet, and PriorityQueue. Save as `ReverseOrderDemo.java`:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;
import java.util.Set;
import java.util.TreeSet;

public class ReverseOrderDemo {
    static final class Task {
        final int priority;
        final String name;

        Task(int priority, String name) {
            this.priority = priority;
            this.name = name;
        }

        @Override
        public String toString() {
            return name + "(p" + priority + ")";
        }
    }

    static final Comparator<Task> BY_PRIORITY_ASC =
            new Comparator<Task>() {
        @Override
        public int compare(Task a, Task b) {
            if (a.priority < b.priority) return -1;
            if (a.priority > b.priority) return 1;
            return a.name.compareTo(b.name);
        }
    };

    public static void main(String[] args) {
        List<Integer> scores = new ArrayList<Integer>();
        scores.add(72);
        scores.add(95);
        scores.add(81);

        Collections.sort(scores, Collections.<Integer>reverseOrder());
        System.out.println("scores=" + scores);

        Comparator<Task> byPriorityDesc =
                Collections.reverseOrder(BY_PRIORITY_ASC);

        Set<Task> orderedTasks = new TreeSet<Task>(byPriorityDesc);
        orderedTasks.add(new Task(1, "email"));
        orderedTasks.add(new Task(3, "payment"));
        orderedTasks.add(new Task(2, "report"));
        System.out.println("treeSet=" + orderedTasks);

        PriorityQueue<Integer> maxFirst =
                new PriorityQueue<Integer>(11, Collections.<Integer>reverseOrder());
        maxFirst.offer(10);
        maxFirst.offer(30);
        maxFirst.offer(20);

        System.out.print("priorityQueue=");
        while (!maxFirst.isEmpty()) {
            System.out.print(maxFirst.poll());
            if (!maxFirst.isEmpty()) {
                System.out.print(",");
            }
        }
        System.out.println();
    }
}
```

Compile and run:

```bash
javac ReverseOrderDemo.java
java ReverseOrderDemo
```

Output:

```text
scores=[95, 81, 72]
treeSet=[payment(p3), report(p2), email(p1)]
priorityQueue=30,20,10
```

Analysis:

1. The integer list uses `Collections.reverseOrder()` to reverse natural ordering.
2. `TreeSet` uses the reversed business comparator, so priority 3 comes before priorities 2 and 1.
3. `PriorityQueue` retrieves the largest element first because the queue's comparator reversed natural ordering.
4. `TreeSet`'s comparator compares both priority and name; two tasks are considered equal only when both criteria are equal under the comparator.
5. `PriorityQueue` does not provide a priority-ordered iterator; the example uses `poll()` to retrieve elements one by one from the head of the heap.

## 12. Common mistakes

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Using `Collections.reverse(list)` to sort descending | Only reverses existing positions, does not compare values | Use `Collections.sort(list, Collections.reverseOrder())` |
| Calling `Collections.reverseOrder()` with non-`Comparable` elements | No natural ordering to reverse | Pass an appropriate comparator using the `cmp` overload |
| Thinking reverseOrder only reverses the first criterion | It reverses the entire provided comparator | Build a multi-criteria comparator with the right direction for each criterion |
| Thinking a reversed comparator automatically handles null | Natural ordering does not define null | Use a comparator with an explicit null policy |
| Thinking elements equal under the comparator keep FIFO in PriorityQueue | The queue does not guarantee FIFO when the comparator returns 0 | Add a tie-breaker if deterministic ordering is needed |
| Using an integer-subtraction comparator | Can overflow | Use `compareTo` or overflow-safe comparison |
| Mutating fields used for comparison while elements are in TreeSet/TreeMap/PriorityQueue | Ordered structures do not automatically reorganize | Use immutable keys or remove and re-add |
| Assuming reverseOrder fixes a contract-breaking comparator | It only flips sign/direction of ordering | Fix the original comparator first |
| Using PriorityQueue's iterator expecting descending order | Iterator does not guarantee priority order | Use `poll` or snapshot and sort |

## 13. Self-check exercises

Given the list and comparator:

```java
List<Integer> values = new ArrayList<Integer>();
values.add(4);
values.add(1);
values.add(7);
values.add(2);

Comparator<Integer> ascending = new Comparator<Integer>() {
    @Override
    public int compare(Integer a, Integer b) {
        return a.compareTo(b);
    }
};
```

Predict the results before viewing the answers:

1. After `Collections.sort(values, Collections.reverseOrder())`, what order is the list in?
2. If you then call `Collections.reverse(values)`, what order is the list in?
3. How does `Collections.reverseOrder(ascending)` differ from `Collections.reverse(values)`?
4. If using `new TreeSet<Integer>(Collections.reverseOrder())`, which element is traversed first?
5. If using `new PriorityQueue<Integer>(11, Collections.reverseOrder())`, which element does `peek()` return?
6. If a business comparator compares two tasks only by priority, are two tasks with the same priority guaranteed FIFO in `PriorityQueue`?
7. If a comparator combines priority descending and name ascending and then `Collections.reverseOrder(comparator)` is called, how does the direction of name change within the same priority?

**Answers:**

1. `[7, 4, 2, 1]`.
2. `[1, 2, 4, 7]` because `Collections.reverse` reverses current positions.
3. `reverseOrder(ascending)` creates a new comparator without modifying the collection; `Collections.reverse(values)` immediately modifies the order of elements in the list.
4. `7` because TreeSet iterates according to the descending comparator.
5. `7` because the head of PriorityQueue is the smallest element under the reversed comparator, corresponding to the largest natural value.
6. No. A tie-breaker such as sequence or unique code is needed if deterministic ordering is desired.
7. Both priority and name are reversed: priority ascending and name descending within the same-priority group.

## 14. References

- [Java SE API — Collections.reverseOrder()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html#reverseOrder()): reverses the natural ordering of elements.
- [Java SE API — Collections.reverseOrder(Comparator)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html#reverseOrder(java.util.Comparator)): reverses the ordering provided by a comparator.
- [Java SE API — Comparator](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Comparator.html): comparator contract, composition, and `reversed()`.
- [Java SE API — Collections.sort](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html#sort(java.util.List,java.util.Comparator)): sorting lists by comparator and stability.
- [Java SE API — PriorityQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/PriorityQueue.html): heap head ordering and iterator limitations.
- [Java SE API — TreeSet](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/TreeSet.html) and [TreeMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/TreeMap.html): collections maintaining order by comparator.

**Key takeaway:** `Collections.reverseOrder()` reverses natural ordering; `Collections.reverseOrder(cmp)` reverses an entire existing comparator. Both methods only create **comparison rules**, not reversing a list in place like `Collections.reverse(list)`. Control null, tie-breakers, and comparator consistency, and understand that TreeSet/TreeMap use a comparison result of `0` to identify equivalent elements or keys.
