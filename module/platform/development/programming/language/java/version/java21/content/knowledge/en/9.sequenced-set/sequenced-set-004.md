# Accessing or Removing Elements at Both Ends of a Set

Java 21 adds **SequencedSet<E>**, an interface representing a collection that both guarantees Set uniqueness and has a defined iteration order. As a result, elements at the beginning and end can be read or removed using the common methods **getFirst()**, **getLast()**, **removeFirst()**, and **removeLast()**.

These operations are particularly useful for collections with an encounter order, such as a task list ordered by insertion or a sorted set of values. The meaning of "first" and "last" depends on the order maintained by the implementation. Do not use a Set without a defined order and assume the first or last element will always be the same.

## 1. What Is SequencedSet?

**SequencedSet<E>** was introduced in Java 21 with the Sequenced Collections group. This interface extends both **SequencedCollection<E>** and **Set<E>**:

- Inherits the Set contract: contains no duplicate elements according to equals rules.
- Has an encounter order: the order observed by iterators and traversal operations.
- Can access or remove elements at both ends through the same API.
- Has a **reversed()** method returning a view with the reversed encounter order.

The first/last methods defined in SequencedCollection and used by SequencedSet:

| Method | Result |
|---|---|
| **getFirst()** | Returns the first element without removing it |
| **getLast()** | Returns the last element without removing it |
| **removeFirst()** | Removes and returns the first element |
| **removeLast()** | Removes and returns the last element |
| **reversed()** | Returns a view with reversed iteration order |

If the set is empty, all four get/remove methods at either end throw **NoSuchElementException**. Therefore, if an element might not exist, check **isEmpty()** before calling or handle the exception appropriately.

## 2. Using getFirst and getLast to Read Both Ends

**LinkedHashSet** is an implementation of SequencedSet starting in Java 21. It maintains encounter order according to normal insertion order. Variables can be declared using the SequencedSet interface type to call the new methods directly:

~~~java
import java.util.LinkedHashSet;
import java.util.List;
import java.util.SequencedSet;

class ReadSetEnds {
    public static void main(String[] args) {
        SequencedSet<String> steps =
                new LinkedHashSet<>(List.of("compile", "test", "package"));

        String first = steps.getFirst();
        String last = steps.getLast();

        System.out.println("First: " + first); // compile
        System.out.println("Last: " + last); // package
    }
}
~~~

Both methods only read elements without changing the size or encounter order of the set. With LinkedHashSet, the first element is generally the earliest-added element still present; the last element is the most recently added element still present, accounting for any operations placing elements at either end.

### The Declared Variable Type Determines the Callable API

If an object is declared with the type **Set<E>**, the compiler only allows calling methods declared on Set. Even though the actual object is a LinkedHashSet, a Set variable cannot call getFirst() directly:

~~~java
import java.util.LinkedHashSet;
import java.util.SequencedSet;
import java.util.Set;

class SetStaticType {
    static void example() {
        Set<String> names = new LinkedHashSet<>();
        // names.getFirst(); // Compile error: Set does not declare getFirst()

        SequencedSet<String> orderedNames = new LinkedHashSet<>();
        orderedNames.add("An");
        String firstName = orderedNames.getFirst();
    }
}
~~~

When two-ended operations are needed, express the ordering requirement directly in the variable type with **SequencedSet<E>**. Do not cast a HashSet to SequencedSet: HashSet does not provide an encounter order and does not implement this interface.

## 3. Using removeFirst and removeLast to Retrieve and Remove Elements

The two methods removeFirst() and removeLast() both return the element at the corresponding position and remove it from the set. This is suitable when processing elements at the front or back of a queue with uniqueness.

~~~java
import java.util.LinkedHashSet;
import java.util.List;
import java.util.SequencedSet;

class RemoveSetEnds {
    public static void main(String[] args) {
        SequencedSet<String> tasks =
                new LinkedHashSet<>(List.of("compile", "test", "package"));

        String nextTask = tasks.removeFirst();
        String latestTask = tasks.removeLast();

        System.out.println(nextTask);   // compile
        System.out.println(latestTask); // package
        System.out.println(tasks);      // [test]
    }
}
~~~

After each removal, the first and last elements are re-determined according to the new encounter order. If only one element remains, calling removeFirst() or removeLast() removes that element and leaves the set empty.

### Handling an Empty Set

Do not call the first/last get/remove methods directly if the set may be empty without a handling policy:

~~~java
import java.util.SequencedSet;

class TaskProcessor {
    static void processNext(SequencedSet<String> tasks) {
        if (tasks.isEmpty()) {
            System.out.println("No tasks remaining");
            return;
        }

        String task = tasks.removeFirst();
        System.out.println("Processing: " + task);
    }
}
~~~

Checking isEmpty() handles the empty case according to the desired business flow. If multiple threads concurrently modify a set, checking and then removing does not automatically become an atomic operation; synchronization or a concurrent data structure suited to the application's requirements is needed.

## 4. Reversing Order with reversed()

**reversed()** returns a view whose encounter order is the reverse of the original set. This is a view backed by the original set, not an independent copy. Changes made through the view are reflected in the original set and vice versa.

~~~java
import java.util.LinkedHashSet;
import java.util.List;
import java.util.SequencedSet;

class ReversedSetView {
    public static void main(String[] args) {
        SequencedSet<String> names =
                new LinkedHashSet<>(List.of("An", "Bình", "Chi"));

        SequencedSet<String> reversed = names.reversed();

        System.out.println(reversed.getFirst()); // Chi
        System.out.println(reversed.getLast());  // An

        String removed = reversed.removeFirst(); // Removes Chi

        System.out.println(removed);
        System.out.println(names); // [An, Bình]
    }
}
~~~

In the reversed view, the first element corresponds to the last element of the original set and vice versa. Because the view shares data with the original collection, calling removeFirst() on the view removes the last element in the original set's order.

Use reversed() when you need to iterate or operate from back to front without creating a new set and copying elements manually. If you need an independent copy, create a new collection and add the elements in the desired order; do not confuse a reversed view with a copy.

## 5. LinkedHashSet and TreeSet Have Different Orders

SequencedSet defines an API for encounter order, but does not require every implementation to use the same ordering method. Understand the rules of the implementation being used:

| Implementation | Encounter Order | Meaning of getFirst/getLast |
|---|---|---|
| **LinkedHashSet** | Insertion order, adjustable at both ends | First/last element in the current insertion order |
| **TreeSet** | Ascending order by natural ordering or Comparator | Smallest/largest element according to the comparator |

**TreeSet** implements NavigableSet; in Java 21, SortedSet extends SequencedSet, so TreeSet can also use the two-ended access methods.

~~~java
import java.util.SequencedSet;
import java.util.TreeSet;

class SortedSetEnds {
    public static void main(String[] args) {
        SequencedSet<Integer> scores = new TreeSet<>();
        scores.add(30);
        scores.add(10);
        scores.add(20);

        System.out.println(scores.getFirst()); // 10
        System.out.println(scores.getLast());  // 30

        int smallest = scores.removeFirst(); // 10
        int largest = scores.removeLast();   // 30

        System.out.println(smallest);
        System.out.println(largest);
        System.out.println(scores); // [20]
    }
}
~~~

With TreeSet, "first" and "last" are determined by the sorting order, not the insertion order. If a reversed Comparator is passed, the meaning of first/last also reverses according to that comparator.

TreeSet does not allow arbitrarily placing an element at the front or end with addFirst() and addLast(), because positions must obey sorting rules. Those operations may throw UnsupportedOperationException on a sorted set. Reading or removing the first/last elements remains meaningful and is supported.

With LinkedHashSet, addFirst(e) and addLast(e) can place an element at the beginning or end of the encounter order. Since it is still a Set, if e is already present, the implementation moves the existing element to the requested position instead of creating a duplicate. This positioning behavior does not apply to TreeSet because the comparator determines positions.

## 6. Distinguishing SequencedSet from Other Set Types

Not every Set has an encounter order:

- **HashSet** does not guarantee iteration order; do not use it when logic depends on first/last elements.
- **LinkedHashSet** maintains encounter order and fits two-ended operations.
- **TreeSet** maintains order according to Comparable or Comparator; first/last are the two extremes of the sorted order.

Set still keeps its no-duplicates rule. SequencedSet adds encounter order, but does not turn a Set into a List: there is no index-based access and two equal elements cannot coexist. The equals/hashCode contract of Set remains based on elements, not encounter order.

## 7. Choosing Between removeFirst/removeLast and pollFirst/pollLast

If a variable has type **SequencedSet<E>**, use removeFirst() or removeLast() to express removing from the front/back under the common contract. These methods throw NoSuchElementException when the set is empty.

With a variable of type **NavigableSet<E>**, the pollFirst() and pollLast() methods remain current APIs. They return null when the set is empty. Only use null as an absent-element signal if the implementation or Comparator does not allow null as a valid element:

~~~java
import java.util.NavigableSet;
import java.util.TreeSet;

class PollSortedSet {
    public static void main(String[] args) {
        NavigableSet<Integer> values = new TreeSet<>();

        Integer first = values.pollFirst();
        if (first == null) {
            System.out.println("Set is empty");
        }
    }
}
~~~

These are not deprecated APIs. Choose according to the desired contract: removeFirst/removeLast signal an error when empty; pollFirst/pollLast return null when empty and only exist on NavigableSet. If a Comparator is configured to allow null in the set, a returned null value is insufficient to distinguish an empty set from a retrieved null element.

## 8. Notes on Mutability and Synchronization

SequencedSet is an interface describing order and operations; it does not guarantee every implementation supports every kind of mutation. Unmodifiable wrappers may reject removal; sorted sets may reject insertion at a specific position. Read the contracts of the implementation and wrappers in use.

The getFirst(), getLast(), removeFirst(), and removeLast() methods do not automatically synchronize a sequence of check, read, and remove operations. If multiple threads concurrently access and update the set, choose an appropriate synchronization mechanism; do not treat SequencedSet as a thread-safe collection simply because it has two-ended APIs.

## 9. Checklist for Operating on Both Ends of a Set

- [ ] Use SequencedSet<E> when two-ended access APIs are needed.
- [ ] Choose an implementation whose encounter order matches business requirements.
- [ ] Use getFirst/getLast to read without removing.
- [ ] Use removeFirst/removeLast to retrieve and remove elements.
- [ ] Handle NoSuchElementException or check isEmpty() when the set may be empty.
- [ ] Understand that reversed() returns a reverse-ordered view, not a copy.
- [ ] Remember that TreeSet uses comparator order and does not support arbitrary addFirst/addLast.
- [ ] Do not rely on the order of HashSet.
- [ ] Synchronize appropriately if multiple threads modify the set concurrently.

## References

- [Java SE 21 API: SequencedSet](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedSet.html)
- [Java SE 21 API: SequencedCollection](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedCollection.html)
- [Java SE 21 API: LinkedHashSet](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/LinkedHashSet.html)
- [Java SE 21 API: SortedSet](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SortedSet.html)
- [Java SE 21 API: TreeSet](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/TreeSet.html)
- [JEP 431: Sequenced Collections](https://openjdk.org/jeps/431)
