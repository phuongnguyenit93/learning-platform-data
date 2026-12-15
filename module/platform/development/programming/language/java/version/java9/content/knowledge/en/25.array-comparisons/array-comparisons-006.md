# Comparator for Object Arrays in Java

## 1. What Is a Comparator Used For?

A Comparator defines a custom ordering between two objects. When you need to sort an object array by one property, multiple properties, or a business rule, you can pass a Comparator to methods of the Arrays class.

The comparison method has the form:

~~~java
int compare(T left, T right)
~~~

Meaning of the result:

- Negative number: left comes before right.
- Positive number: left comes after right.
- 0: the two objects are equivalent in the order defined by the Comparator.

A Comparator does not modify objects and does not remove duplicate elements. It only determines ordering during sorting or the ordering relationship used by certain ordered data structures.

In modern Java, prefer Comparator factories and combinators such as comparing, comparingInt, thenComparing, reversed, nullsFirst, and nullsLast. They express sorting rules clearly and avoid manual comparison bugs.

## 2. Sorting Object Arrays with Arrays.sort

For object arrays, you can pass a Comparator to the Arrays.sort overload:

~~~java
Arrays.sort(array, comparator);
~~~

Example sorting strings by length:

~~~java
String[] names = {"Minh", "An", "Binh", "Lan"};

Arrays.sort(names, Comparator.comparingInt(String::length));

System.out.println(Arrays.toString(names));
~~~

Output:

~~~text
[An, Lan, Minh, Binh]
~~~

Strings with the same length preserve their original relative order because the sort overload for object arrays is stable. Stability means that if the Comparator returns 0 for two elements, their prior order is preserved in the result.

Not every overload of Arrays.sort accepts a Comparator. Overloads for primitive arrays such as int[], long[], or double[] use the natural ordering of the numeric type and do not accept a Comparator. If you need custom rules for numeric data, use an object array such as Integer[] or create an appropriate object type.

## 3. Creating Comparators with comparing and comparingInt

Comparator.comparing accepts a key extractor function. The key type must have a natural ordering, or you must pass an additional Comparator to compare the keys:

~~~java
Comparator<Person> byName =
    Comparator.comparing(Person::name);
~~~

When the key is int, long, or double, use the specialized variants:

~~~java
Comparator<Person> byAge =
    Comparator.comparingInt(Person::age);

Comparator<Person> bySalary =
    Comparator.comparingLong(Person::salary);

Comparator<Person> byScore =
    Comparator.comparingDouble(Person::score);
~~~

Specialized methods avoid boxing primitive values into wrappers just for comparison. They also clearly express the key type used by the sorting rule.

Avoid writing subtraction manually to create a Comparator:

~~~java
// Avoid using: can cause integer overflow.
(a, b) -> a.age() - b.age()
~~~

Use comparingInt or Integer.compare instead:

~~~java
Comparator<Person> byAge =
    Comparator.comparingInt(Person::age);

// Equivalent manual style in intent:
Comparator<Person> byAgeManual =
    (a, b) -> Integer.compare(a.age(), b.age());
~~~

If the key is a class that does not implement Comparable, pass a Comparator to the comparing overload:

~~~java
Comparator<Person> byNameIgnoreCase =
    Comparator.comparing(
        Person::name,
        String.CASE_INSENSITIVE_ORDER
    );
~~~

## 4. Sorting by Multiple Criteria with thenComparing

thenComparing adds a secondary criterion when the previous criterion returns 0. For example, sorting employees by ascending age, then by name:

~~~java
Comparator<Person> byAgeThenName = Comparator
    .comparingInt(Person::age)
    .thenComparing(Person::name);
~~~

Rules are applied in order:

1. Compare age.
2. If ages are equal, compare name.
3. If both age and name are equal according to their respective Comparators, the result is 0.

You can chain multiple criteria:

~~~java
Comparator<Employee> order = Comparator
    .comparing(Employee::department)
    .thenComparingInt(Employee::level)
    .thenComparing(Employee::name);
~~~

The priority order is department, level, then name. Only when two objects are equal under the prior criterion is the next criterion evaluated.

If you need case-insensitive name sorting:

~~~java
Comparator<Person> byAgeThenName = Comparator
    .comparingInt(Person::age)
    .thenComparing(
        Person::name,
        String.CASE_INSENSITIVE_ORDER
    );
~~~

If the Comparator ends up returning 0 for two objects with differing data, sort still keeps both objects. When a completely deterministic order is needed, add an appropriate tie-breaker criterion, such as a unique identifier.

## 5. Reversing Order with reversed

reversed() creates a Comparator with the reverse order of the current Comparator:

~~~java
Comparator<Person> byAgeAscending =
    Comparator.comparingInt(Person::age);

Comparator<Person> byAgeDescending =
    byAgeAscending.reversed();
~~~

There is a common pitfall when combining with thenComparing. reversed() reverses the entire Comparator built up to the point where it is called:

~~~java
Comparator<Person> reverseAgeAndName = Comparator
    .comparingInt(Person::age)
    .thenComparing(Person::name)
    .reversed();
~~~

The Comparator above sorts age descending and name descending within equal-age groups.

If the requirement is age descending while name remains ascending, reverse the age criterion before adding the name criterion:

~~~java
Comparator<Person> ageDescendingNameAscending = Comparator
    .comparingInt(Person::age)
    .reversed()
    .thenComparing(Person::name);
~~~

This Comparator usually matches business requirements such as "newest first, alphabetical by name". Where reversed() is called determines which criteria are reversed.

Utility factory methods are also available:

~~~java
Comparator<Integer> ascending = Comparator.naturalOrder();
Comparator<Integer> descending = Comparator.reverseOrder();
~~~

naturalOrder and reverseOrder are suitable when the element type already implements Comparable.

## 6. Handling Null Elements and Null Properties

By default, many Comparators created by comparing do not accept null keys. If the array may contain null, define an explicit policy using nullsFirst or nullsLast:

~~~java
Comparator<Person> byAge = Comparator
    .comparingInt(Person::age);

Comparator<Person> nullLast = Comparator.nullsLast(byAge);
Comparator<Person> nullFirst = Comparator.nullsFirst(byAge);
~~~

When passing nullLast to Arrays.sort, null elements are placed at the end. nullFirst places them at the beginning.

Distinguish between two situations:

- An element in the array is null.
- The object is non-null, but the property used as the key is null.

To handle null array elements, wrap the object's Comparator with nullsFirst or nullsLast:

~~~java
Arrays.sort(people, Comparator.nullsLast(byAge));
~~~

To handle a nullable name property, pass a null-handling Comparator for the key:

~~~java
Comparator<Person> byNameNullLast = Comparator.comparing(
    Person::name,
    Comparator.nullsLast(String.CASE_INSENSITIVE_ORDER)
);
~~~

If both the Person element and the name property can be null, combine both policy layers:

~~~java
Comparator<Person> byNameNullLast = Comparator.nullsLast(
    Comparator.comparing(
        Person::name,
        Comparator.nullsLast(String.CASE_INSENSITIVE_ORDER)
    )
);
~~~

Do not use nullsLast to hide null data when null is actually invalid data. Choose one of two approaches: reject invalid data at the input boundary, or explicitly specify the placement of null in the sort order.

## 7. Arrays.parallelSort and When to Use It

Arrays.parallelSort has an overload accepting a Comparator for object arrays:

~~~java
Arrays.parallelSort(people, byAgeThenName);
~~~

This method has existed since Java 8 and splits sorting work into tasks that can run in parallel. It is worth considering for large arrays on multi-core environments.

For small arrays, the overhead of splitting tasks and coordinating them can outweigh the benefits. Do not assume parallelSort is always faster than sort. Measure with representative data if performance is a key requirement.

A Comparator used in parallel sorting must be safe when called concurrently. Avoid Comparators with shared mutable state, call-order dependencies, or side effects. A pure Comparator that only reads properties of the two objects is usually a good choice.

## 8. Binary Search After Sorting

Arrays.binarySearch has an overload accepting a Comparator:

~~~java
Arrays.binarySearch(array, key, comparator);
~~~

The array must be sorted beforehand using the same Comparator rules. If a different Comparator is used or the array is not yet sorted by that Comparator, the result is undefined.

Example:

~~~java
Comparator<Person> byAgeThenName = Comparator
    .comparingInt(Person::age)
    .thenComparing(Person::name);

Arrays.sort(people, byAgeThenName);

int index = Arrays.binarySearch(
    people,
    new Person("Binh", 25),
    byAgeThenName
);
~~~

If an element equivalent according to the Comparator is found, the method returns a non-negative index. If not found, a negative result is computed using the formula -(insertion point) - 1. The insertion point is the index at which the key could be inserted while maintaining order.

When multiple elements compare equal, binarySearch does not guarantee returning the first or last element in the group. If you need to find the entire group, locate the left and right boundaries with separate searches or use a suitable data structure.

## 9. The Comparator Contract

A Comparator must obey consistency rules for sorting algorithms to work properly:

- Swapping the two arguments must invert the sign of the comparison result.
- If a comes before b and b comes before c, then a must come before c.
- If a and b compare equal, they must have consistent comparison relationships with other elements.
- Results should not vary arbitrarily between calls with the same data.

A Comparator may be inconsistent with equals. That is still usable for array sorting, but you must understand the consequence: two objects that differ by equals can still yield compare == 0. Arrays.sort keeps both; TreeSet or TreeMap may treat them as the same element or key according to the Comparator.

Example of a Comparator by age:

~~~java
Comparator<Person> byAgeOnly =
    Comparator.comparingInt(Person::age);
~~~

Two people with different names but the same age will compare equal under this Comparator. If you are only sorting and want to preserve the original order within equal-age groups, this is valid behavior thanks to stable sorting. If you need to distinguish them, add thenComparing(Person::name).

Avoid Comparators that depend on properties mutated during sorting. If age or the sort key changes between comparisons, the ordering relation can lose consistency and cause wrong results or IllegalArgumentException in some cases.

## 10. Runnable Example

The following program illustrates sorting an object array by multiple criteria, reversing one criterion, handling null elements, binary search, and sort stability.

**File ComparatorArrayDemo.java:**

~~~java
import java.util.Arrays;
import java.util.Comparator;

public class ComparatorArrayDemo {
    record Person(String name, int age) { }

    private static String describe(Person person) {
        return person.name() + ":" + person.age();
    }

    public static void main(String[] args) {
        Person[] people = {
            new Person("Lan", 30),
            new Person("Binh", 25),
            new Person("An", 25),
            new Person("Minh", 35)
        };

        Comparator<Person> byAgeThenName = Comparator
                .comparingInt(Person::age)
                .thenComparing(Person::name);

        Arrays.sort(people, byAgeThenName);
        System.out.println("ascending: " + Arrays.toString(
                Arrays.stream(people)
                    .map(ComparatorArrayDemo::describe)
                    .toArray()));

        Person[] descending = people.clone();
        Arrays.sort(descending,
                Comparator.comparingInt(Person::age).reversed()
                        .thenComparing(Person::name));
        System.out.println("age descending: " + Arrays.toString(
                Arrays.stream(descending)
                    .map(ComparatorArrayDemo::describe)
                    .toArray()));

        Person[] nullable = {
            new Person("An", 25), null, new Person("Binh", 25)
        };
        Arrays.sort(nullable, Comparator.nullsLast(byAgeThenName));
        System.out.println("null last: " + Arrays.toString(
                Arrays.stream(nullable)
                    .map(p -> p == null ? "null" : describe(p))
                    .toArray()));

        int index = Arrays.binarySearch(
            people,
            new Person("Binh", 25),
            byAgeThenName
        );
        System.out.println("binary search Binh: " + index);

        Person[] stable = {
            new Person("Binh", 25),
            new Person("An", 25),
            new Person("Lan", 30)
        };
        Arrays.sort(stable, Comparator.comparingInt(Person::age));
        System.out.println("stable age-only: " + Arrays.toString(
                Arrays.stream(stable)
                    .map(ComparatorArrayDemo::describe)
                    .toArray()));
    }
}
~~~

Compile and run with Java 17 or later:

~~~bash
javac --release 17 -Xlint:all ComparatorArrayDemo.java
java ComparatorArrayDemo
~~~

Expected output:

~~~text
ascending: [An:25, Binh:25, Lan:30, Minh:35]
age descending: [Minh:35, Lan:30, An:25, Binh:25]
null last: [An:25, Binh:25, null]
binary search Binh: 1
stable age-only: [Binh:25, An:25, Lan:30]
~~~

The example uses a record to keep the Person data concise. Records were introduced in Java 16; if the project runs Java 8 or Java 11, you can replace the record with a regular class having a corresponding constructor and accessors. The Comparator and Arrays.sort APIs used in the example have been available since earlier Java versions.

## 11. Common Pitfalls and How to Fix Them

- **Using subtraction in a Comparator:** can overflow integers. Use comparingInt or Integer.compare.
- **Forgetting a secondary criterion:** objects sharing the same primary key may keep their input order. Add thenComparing if a more deterministic order is needed.
- **Calling reversed() in the wrong place:** reversed() reverses the entire Comparator preceding it. Reverse individual criteria at the exact right position.
- **Not handling null:** comparing null elements or null keys can throw NullPointerException. Use nullsFirst/nullsLast or validate data beforehand.
- **Using binarySearch on an unsorted array:** you must sort using the same Comparator before searching.
- **Thinking Comparator removes duplicate elements:** sort only orders elements; it does not remove them. Use a Set or handle separately if deduplication is desired.
- **Using a Comparator with side effects or mutable state:** can violate the comparison contract. Prefer stateless and consistent Comparators.
- **Confusing compare returning 0 with equals:** compare returning 0 only states that two elements are equivalent in Comparator order. It does not assert that equals returns true.

## 12. Choosing an API by Need

| Need | API |
|---|---|
| Sort an object array by custom rules | Arrays.sort(array, comparator) |
| Sort an object array in parallel | Arrays.parallelSort(array, comparator) |
| Extract an integer key for comparison | Comparator.comparingInt |
| Sort by multiple criteria | thenComparing |
| Reverse the entire current order | reversed |
| Put null first or last | nullsFirst, nullsLast |
| Search for an element in a sorted array | Arrays.binarySearch(array, key, comparator) |
| Sort by natural ordering | Comparator.naturalOrder |
| Sort by reverse natural ordering | Comparator.reverseOrder |

## 13. Takeaways

A Comparator describes the ordering between two objects. Use Arrays.sort(array, comparator) to sort object arrays, comparing or comparingInt to select keys, thenComparing to add criteria, and reversed to reverse order. Use nullsFirst/nullsLast when null is a valid case. When searching with binarySearch, the array must be sorted with the same Comparator. Keep Comparators consistent, avoid overflow-prone subtraction, and remember that compare returning 0 does not mean sort removes an element.