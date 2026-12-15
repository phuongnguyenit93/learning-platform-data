# Comparator: Transitivity and Consistency with equals

**Topic:** Java 8 → Comparator → Transitivity and consistency with equals.

In Java, **Comparator<T>** defines an ordering between two objects via the **compare(a, b)** method. This seemingly simple operation directly impacts **List.sort()**, **Stream.sorted()**, **TreeSet**, **TreeMap**, **Arrays.sort()**, binary search, and many ordered data structures.

A comparator can work properly when tested on two elements yet **fail once a third element appears**. This is why **transitivity** matters. In addition, two objects may be treated as equivalent by a comparator even when **equals()** returns false; this especially affects how **TreeSet/TreeMap determine existing elements or keys**.

The **Comparator** API and these contracts remain valid in current Java. Standalone examples below use **Java 17+**, using conveniences such as **List.of(...)** and **record** strictly to keep sample code concise.

## 1. Learning objectives

After this lesson, you will be able to:

1. Understand the **sign** of **Comparator.compare(a, b)** instead of mistakenly assuming it only returns -1, 0, or 1.
2. State and test **sign antisymmetry**, **transitivity**, and the **zero-equivalence consistency** rule.
3. Distinguish **mandatory compliance with the Comparator contract** from the **recommendation of consistency with equals**.
4. Explain why **TreeSet/TreeMap** may merge two objects that **HashSet/HashMap** treat as distinct.
5. Recognize classic cases: **BigDecimal("2.0")** vs. **BigDecimal("2.00")**, **case-insensitive** string comparison, or comparing only a single field.
6. Write safe comparators using **comparing**, **comparingInt/Long/Double**, **thenComparing**, and **compare** methods.
7. Avoid overflow from writing **a - b**, non-transitive comparisons, stateful mutable comparators, nullable data pitfalls, and unsuitable sort keys.
8. Write tests checking comparator laws on datasets with boundary values.

## 2. What does Comparator<T> actually define?

The core interface is **java.util.Comparator<T>**. Its key method:

~~~java
int compare(T a, T b);
~~~

This is an **illustrative API signature**, not a method that must be overridden in every class.

| Sign of compare(a, b) | Meaning |
|---|---|
| **Negative** | a comes **before** b |
| **0** | a and b are **equivalent according to the comparator** |
| **Positive** | a comes **after** b |

**Only the sign matters.** A valid comparator can return -7, 0, or 42; there is no rule requiring every comparator to return exactly -1 and 1 for the two directions. Therefore, check **compare(a,b) < 0**, **== 0**, **> 0**, or use **Integer.signum(...)** when testing properties.

Integer comparator example:

~~~java
Comparator<Integer> order = Integer::compare;

int result = order.compare(3, 10);
// result < 0 is true
~~~

This illustrative snippet requires `import java.util.Comparator`. **Integer.compare(...)** expresses integer ordering without direct subtraction.

**Important:** **compare(a,b) == 0** means **equivalence under the sorting criterion**. It does not necessarily assert **a.equals(b)** when the comparator is designed around a narrower criterion.

### 2.1. Ordering relations and equivalence classes

A comparator partitions elements into equivalence classes treated as peers during comparison:

~~~text
compare(a,b) < 0:  a precedes b
compare(a,b) = 0:  a and b belong to the same comparison equivalence class
compare(a,b) > 0:  a follows b
~~~

For example, a comparator based solely on **string length**:

~~~text
"a"          → length 1
"ab", "xy"   → both length 2
"hello"      → length 5
~~~

Under a length-based comparator, **"ab"** and **"xy"** are equivalent, even though **"ab".equals("xy")** is false. Such a comparator **can be valid as an ordering** if it still obeys the comparison laws, even though it is **inconsistent with equals**.

## 3. Three mandatory conditions of the Comparator contract

For all objects x, y, z that the comparator supports comparing, the Java specification requires the following rules. These are **not** optional suggestions to ignore when using a comparator in sorting or ordered sets.

### 3.1. Sign antisymmetry

Rule:

~~~text
sgn(compare(x, y)) == -sgn(compare(y, x))
~~~

Where **sgn** maps any negative integer to -1, 0 to 0, and any positive integer to 1.

Example with natural numeric order:

~~~text
compare(1, 2) < 0
compare(2, 1) > 0
compare(5, 5) == 0
~~~

If x precedes y, then y must follow x. If compare(x,y)==0, the reverse direction must also be 0.

The specification also requires: if **compare(x,y)** throws an exception, then **compare(y,x)** must also throw an exception (over that same input domain). **null** may or may not be supported depending on the comparator; the rule does not force every comparator to accept null.

**Common bug:** comparing via subtraction can produce negative results in both directions due to integer overflow, violating antisymmetry.

### 3.2. Transitivity

Per the specification:

~~~text
compare(x, y) > 0 and compare(y, z) > 0
    ⇒ compare(x, z) > 0
~~~

Equivalently for the less-than direction:

~~~text
x < y and y < z
    ⇒ x < z
~~~

If an ordering says **A before B**, **B before C**, yet **C before A**, no consistent ordering is possible. A sorting algorithm cannot produce a global order satisfying contradictory claims.

Valid example:

~~~text
10 < 20
20 < 30
⇒ 10 < 30
~~~

Invalid cyclic example:

~~~text
0 < 1
1 < 2
2 < 0
~~~

These three assertions contradict each other as an ordering relation. Even if pairwise comparison looks sensible under a "rock-paper-scissors" rule, it is not a suitable comparator for **sort**, **TreeSet**, or **TreeMap**.

**Transitivity is not a requirement solely for parallel streams or large datasets.** Any comparator used with ordinary sorting algorithms must obey it.

### 3.3. Zero-equivalence consistency

The Comparator specification includes another essential condition:

~~~text
compare(x, y) == 0
    ⇒ sgn(compare(x, z)) == sgn(compare(y, z))
       for all z
~~~

That is: if the comparator treats **x** and **y** as peers, then when comparing against any object **z**, both objects must have the **same comparison sign**.

Example with a string-length comparator:

~~~text
x = "ab", y = "xy"  → same length, compare(x,y)==0
z = "hello"         → longer than both x and y

compare(x,z)<0 and compare(y,z)<0
~~~

This is valid. Conversely, if x and y are treated as peers yet x precedes z while y follows z, the equivalence groups no longer occupy a consistent position in the ordering.

**Do not skip this rule merely because you checked transitivity on a few cases.** When writing custom comparison logic with multiple special branches, check pairs for which the comparator returns 0 as well.

### 3.4. Three laws and one recommendation — comparison table

| Rule | Condition | Mandatory? |
|---|---|---|
| Sign antisymmetry | **sgn(c(x,y)) == -sgn(c(y,x))** | **Yes** |
| Transitivity | **c(x,y)>0 and c(y,z)>0 ⇒ c(x,z)>0** | **Yes** |
| Zero-equivalence consistency | **c(x,y)==0 ⇒ sgn(c(x,z))==sgn(c(y,z))** | **Yes** |
| Consistency with equals | **c(x,y)==0 ⇔ x.equals(y)** | **Usually recommended, but not strictly mandatory** |

In the table, **c** is shorthand for **Comparator.compare**.

**Special note:** "Zero-equivalence consistency" is **a mandatory condition of Comparator**; it is **distinct** from "consistency with Object.equals". The two concepts are frequently conflated into one.

## 4. What is consistency with equals?

A comparator is considered **consistent with equals** if, for all x and y in its supported domain:

~~~text
compare(x, y) == 0  ⇔  x.equals(y)
~~~

The symbol **⇔** means **bidirectional**:

1. If the comparator returns 0, then **equals** must be true.
2. If **equals** is true, then the comparator must return 0.

Thus, "equality by ordering" and "equality by Object.equals" partition the data into the **exact same equivalence classes**.

### 4.1. Must a comparator always be consistent with equals?

**Not in every case.** The Comparator API recommends it, yet permits orderings that are valid even if inconsistent with equals, provided they satisfy the **three mandatory rules** above.

Example:

~~~java
Comparator<String> byLength =
        Comparator.comparingInt(String::length);
~~~

This is an illustrative snippet requiring `import java.util.Comparator`. The comparator is valid for **sorting strings by length**, yet treats **"ab"** and **"xy"** as peers because both have length 2, while **String.equals** says they differ.

When **you only want to sort a List by length**, that may be an entirely valid intention. When **using the comparator to determine unique elements of a TreeSet or keys of a TreeMap**, the outcome may differ from expectations.

### 4.2. When does inconsistency with equals cause issues?

**TreeSet** and **TreeMap** compare elements/keys using **compare** (or natural ordering's **compareTo**) to determine position and equivalence. Two elements with **compare(x,y)==0** are treated as occupying the same ordering "slot".

- In **TreeSet**, adding a second element equivalent under the comparator may **not increase size**, even when **equals** says the two objects differ.
- In **TreeMap**, putting a value under a key equivalent under the comparator may **replace the value** of an existing mapping, even if the two key objects are not equal under equals.
- **HashSet/HashMap** fundamentally use **equals/hashCode** to determine equivalent elements/keys, so they can keep both objects that TreeSet/TreeMap collapse into one slot.

Because **Set/Map** contracts are defined in terms of **equals**, a sorted set/map using an ordering inconsistent with equals can fail to obey the general Set/Map contract when compared against other implementations. TreeSet/TreeMap ordering still operates per the comparator; this is **not a Java bug**, but a semantic choice to understand before using it.

If the intent is literally **one representative per length group**, a length-based comparator fits a grouped set structure. However, document that rule clearly and do not assume this Set behaves like HashSet regarding element identity.

## 5. Complete example: compare==0 vs. equals in TreeSet

Save as **ComparatorEqualityDemo.java**:

~~~java
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.TreeSet;

public class ComparatorEqualityDemo {
    public static void main(String[] args) {
        String a = "ab";
        String b = "xy";

        Comparator<String> byLength =
                Comparator.comparingInt(String::length);

        System.out.println("equals=" + a.equals(b));
        System.out.println("compareZero="
                + (byLength.compare(a, b) == 0));

        Set<String> hash = new HashSet<>(List.of(a, b));
        Set<String> tree = new TreeSet<>(byLength);
        tree.addAll(List.of(a, b));

        System.out.println("hashSize=" + hash.size());
        System.out.println("treeSize=" + tree.size());
        System.out.println("treeContainsXY="
                + tree.contains("xy"));
    }
}
~~~

~~~bash
javac -encoding UTF-8 ComparatorEqualityDemo.java
java ComparatorEqualityDemo
~~~

**Stdout:**

~~~text
equals=false
compareZero=true
hashSize=2
treeSize=1
treeContainsXY=true
~~~

**Interpretation:**

- The two strings differ, so **a.equals(b)==false**.
- Their lengths match, so **byLength.compare(a,b)==0**.
- **HashSet** keeps both elements because it checks equals/hashCode.
- **TreeSet** contains only one element under the length comparator.
- **tree.contains("xy")==true** does not prove the **"xy"** object itself was stored in the set; the method uses TreeSet's equivalence criterion.

**Do not rely on HashSet print order** in tests: HashSet guarantees no encounter order. The example prints only sizes and the contains result to keep stdout deterministic.

**Lesson:** before passing a comparator to a sorted set/map, ask **"does compare==0 truly mean two elements should be treated as the same one?"**

## 6. Major bug: using subtraction to compare ints

A common anti-pattern:

~~~java
// UNSAFE for the full int range:
Comparator<Integer> bad = (a, b) -> a - b;
~~~

This can produce right answers for small numbers, yet **a-b is computed as an int** and can overflow. When overflow flips the sign, the comparator violates numeric order; in special cases, both directions turn out negative, **violating antisymmetry**.

Example:

~~~text
a = Integer.MIN_VALUE = -2147483648
b = 0

a - b = -2147483648  (negative)
b - a = -2147483648  (int overflow, also negative)

The comparator claims a < b and at the same time b < a.
~~~

Such an overflow-based comparator can cause mis-sorting or erratic behavior during searches or building ordered sets. Do not rely on sorting to catch every violation automatically.

**Right approach:**

~~~java
Comparator<Integer> good = Integer::compare;
// Or: Comparator.comparingInt(Integer::intValue)
~~~

For **long**, use **Long.compare(a,b)** instead of **(int)(a-b)** or overflow-prone long subtraction. For **double**, use **Double.compare(a,b)** instead of subtraction/casts or sign checks that mishandle NaN.

### 6.1. Complete example: overflow breaks antisymmetry

Save as **ComparatorOverflowDemo.java**:

~~~java
import java.util.Comparator;

public class ComparatorOverflowDemo {
    public static void main(String[] args) {
        Comparator<Integer> bad = (a, b) -> a - b;
        Comparator<Integer> good = Integer::compare;

        int min = Integer.MIN_VALUE;
        int zero = 0;

        System.out.println("badForward="
                + Integer.signum(bad.compare(min, zero)));
        System.out.println("badReverse="
                + Integer.signum(bad.compare(zero, min)));

        System.out.println("goodForward="
                + Integer.signum(good.compare(min, zero)));
        System.out.println("goodReverse="
                + Integer.signum(good.compare(zero, min)));
    }
}
~~~

~~~bash
javac -encoding UTF-8 ComparatorOverflowDemo.java
java ComparatorOverflowDemo
~~~

**Stdout:**

~~~text
badForward=-1
badReverse=-1
goodForward=-1
goodReverse=1
~~~

In the first two lines, the broken comparator claims **min precedes 0** and **0 precedes min**. Using **Integer.compare** preserves the proper sign.

**Do not try to patch it with Math.abs(a-b):** **Math.abs(Integer.MIN_VALUE)** remains negative because no positive `int` can represent that magnitude. Compare directly via **compare** methods rather than computing unchecked subtraction differences.

## 7. Example of lost transitivity: cyclic ordering

Suppose there are three states **0, 1, 2** and we write a cyclic "ordering":

~~~text
0 precedes 1
1 precedes 2
2 precedes 0
~~~

This relation may fit a "beats" game or round-robin schedule, yet it is **not a transitive order** for sorting a list.

Code illustrating the idea (value domain strictly 0,1,2):

~~~java
Comparator<Integer> cyclic = (a, b) ->
        a.equals(b) ? 0
                : ((a + 1) % 3 == b ? -1 : 1);
~~~

**Logic flaw:** the function states **0<1** and **1<2**, while simultaneously stating **0>2**. These contradictory claims cannot be resolved by "running sort one more time".

### 7.1. Do Arrays.sort/List.sort always throw an error if a comparator is broken?

**No.** Sorting algorithms in the JDK may detect and throw **IllegalArgumentException** when observing a comparator contract violation, yet **there is no guarantee every broken comparator will be caught**. On small inputs, code may run without throwing an exception while producing an order lacking global meaning.

**Do not write unit tests expecting a broken comparator to always throw an exception during sort.** Instead, test the **comparator laws** and fix the comparison logic.

## 8. Testing laws with a triple checker

You can write a check iterating over all pairs/triples of a small sample set to catch common violations. This approach **does not prove correctness over the entire infinite domain**, yet is particularly effective when supplied with boundary values such as **Integer.MIN_VALUE**, **0**, **Integer.MAX_VALUE**, equal-length strings, nulls, or zero-comparison groups.

Save as **ComparatorContractTestDemo.java**:

~~~java
import java.util.Comparator;
import java.util.List;

public class ComparatorContractTestDemo {
    static <T> void checkRequiredLaws(
            List<T> values,
            Comparator<? super T> comparator) {

        for (T x : values) {
            for (T y : values) {
                int xy = Integer.signum(
                        comparator.compare(x, y));
                int yx = Integer.signum(
                        comparator.compare(y, x));

                if (xy != -yx) {
                    throw new IllegalArgumentException(
                            "antisymmetry");
                }

                for (T z : values) {
                    int yz = Integer.signum(
                            comparator.compare(y, z));
                    int xz = Integer.signum(
                            comparator.compare(x, z));

                    if (xy > 0 && yz > 0 && xz <= 0) {
                        throw new IllegalArgumentException(
                                "transitivity");
                    }

                    if (xy == 0 && xz != yz) {
                        throw new IllegalArgumentException(
                                "zeroConsistency");
                    }
                }
            }
        }
    }

    static <T> String verdict(
            List<T> values,
            Comparator<? super T> comparator) {
        try {
            checkRequiredLaws(values, comparator);
            return "PASS";
        } catch (IllegalArgumentException ex) {
            return "FAIL_" + ex.getMessage();
        }
    }

    public static void main(String[] args) {
        Comparator<Integer> natural = Integer::compare;
        Comparator<Integer> subtraction = (a, b) -> a - b;

        Comparator<Integer> cyclic = (a, b) ->
                a.equals(b) ? 0
                        : ((a + 1) % 3 == b ? -1 : 1);

        List<Integer> boundaries = List.of(
                Integer.MIN_VALUE,
                0,
                Integer.MAX_VALUE
        );

        System.out.println("natural="
                + verdict(boundaries, natural));

        System.out.println("subtraction="
                + verdict(boundaries, subtraction));

        System.out.println("cycle="
                + verdict(List.of(0, 1, 2), cyclic));
    }
}
~~~

~~~bash
javac -encoding UTF-8 ComparatorContractTestDemo.java
java ComparatorContractTestDemo
~~~

**Stdout:**

~~~text
natural=PASS
subtraction=FAIL_antisymmetry
cycle=FAIL_transitivity
~~~

**Explanation of test structure:**

- The two-level x/y loop checks **sign antisymmetry**.
- The three-level x/y/z loop checks **x>y and y>z ⇒ x>z**.
- When **xy==0**, the test verifies whether **the signs compared against z** match.
- **natural** with Integer.compare obeys the laws on the boundary set.
- **subtraction** fails because **int overflow** gives both directions the same sign.
- **cyclic** fails because circular comparison is **non-transitive**.

**Limitations of this test:**

1. Only checks values in **values**. For unbounded domains, supplement with randomized/property-based testing and boundary examples.
2. Checking all triples costs **O(n³)**, suitable for small sample sets, not millions of elements.
3. This checker tests the **three mandatory laws**, **not consistency with equals**, since the Comparator spec allows intentional inconsistency with equals.
4. If the comparator supports null, the test set can use a list permitting null. If the comparator does not support null, do not include null in the valid domain under test.
5. A comparator whose state depends on time or mutates itself can return differing results across calls. Treat that as a design bug; repeated checks may catch it, though they cannot prove stability.

### 8.1. Adding a consistency-with-equals test when business logic requires it

When a comparator defines the order for a **TreeSet/TreeMap** and the application requires identifying objects via **Object.equals**, you can additionally check:

~~~java
// Illustrative snippet; assume x, y are non-null
// and comparator has type Comparator<T>.
boolean sameByOrder = comparator.compare(x, y) == 0;
boolean sameByEquals = x.equals(y);

if (sameByOrder != sameByEquals) {
    throw new AssertionError("inconsistent with equals");
}
~~~

**Do not make this check mandatory for every comparator.** For instance, a string-length comparator intentionally groups different strings together; when used solely for sorting, that is a valid decision. Test goals depend on the business contract.

## 9. Building transitive comparators via composition

For business data, the safest and clearest approach is usually **comparing clearly defined keys**:

1. Compare the primary key.
2. If the primary key ties (compare==0), compare the secondary key.
3. Continue adding keys as needed.
4. Return 0 only when all keys defining equivalence are equal.

Java provides factories and default methods:

| API | Effect |
|---|---|
| **Comparator.comparing(keyExtractor)** | Compare by a key with natural order |
| **Comparator.comparing(keyExtractor, keyComparator)** | Compare by a key using an explicit Comparator |
| **Comparator.comparingInt/Long/Double** | Compare by primitive key without manual subtraction |
| **thenComparing(...)** | Add a secondary key when prior keys yield 0 |
| **thenComparingInt/Long/Double** | Add a primitive secondary key |
| **reversed()** | Reverse a valid comparator |
| **naturalOrder()/reverseOrder()** | Natural order and its reverse for Comparable types |
| **nullsFirst()/nullsLast()** | Define whether null precedes or follows non-null values |

**Note:** these helpers build clear rules, yet **they cannot turn a side-effecting keyExtractor or a broken custom comparator into a valid one**. For example, **thenComparing** combined with a comparator violating transitivity can still produce wrong results.

### 9.1. thenComparing builds lexicographic order

Suppose a record type:

~~~java
record Person(String name, int age) {}
~~~

In Java 17+, a **record** automatically gets **equals/hashCode** based on its components. The following comparator compares by age then name:

~~~java
Comparator<Person> byAgeThenName =
        Comparator.comparingInt(Person::age)
                .thenComparing(Person::name);
~~~

With **non-null name** and valid Person data, this comparator has three good properties:

- Respects integer order for age and lexicographical order for String name.
- Uses name as a tie-breaker when two people share the same age.
- **compare(a,b)==0** if and only if **both age and name are equal**, matching **record Person.equals** in this example.

**Do not claim that "thenComparing always makes a comparator consistent with equals".** That holds only when **the keys examined are sufficient to distinguish every component used by equals** and each key comparison is itself consistent with equals.

For example, if you add an **employeeId** component to the record while the comparator still inspects only **name and age**, two objects with different ids can have compare==0 while record.equals is false. You would need to add **thenComparing(Person::employeeId)** or design an aligned equals/order model.

### 9.2. Complete program: comparator for a record

Save as **ComparatorCompositionDemo.java**:

~~~java
import java.util.Comparator;
import java.util.List;
import java.util.TreeSet;

public class ComparatorCompositionDemo {
    record Person(String name, int age) {}

    public static void main(String[] args) {
        List<Person> people = List.of(
                new Person("Binh", 25),
                new Person("An", 30),
                new Person("An", 25)
        );

        Comparator<Person> byAgeThenName =
                Comparator.comparingInt(Person::age)
                        .thenComparing(Person::name);

        List<Person> sorted = people.stream()
                .sorted(byAgeThenName)
                .toList();

        System.out.println("sorted=" + sorted);

        Person x = new Person("An", 25);
        Person y = new Person("An", 25);
        Person z = new Person("An", 30);

        System.out.println("equalsSame=" + x.equals(y));
        System.out.println("compareSame="
                + (byAgeThenName.compare(x, y) == 0));
        System.out.println("differentAge="
                + (byAgeThenName.compare(x, z) != 0));

        TreeSet<Person> set = new TreeSet<>(byAgeThenName);
        set.addAll(people);
        System.out.println("setSize=" + set.size());
    }
}
~~~

~~~bash
javac -encoding UTF-8 ComparatorCompositionDemo.java
java ComparatorCompositionDemo
~~~

**Stdout:**

~~~text
sorted=[Person[name=An, age=25], Person[name=Binh, age=25], Person[name=An, age=30]]
equalsSame=true
compareSame=true
differentAge=true
setSize=3
~~~

**Explanation:** the comparator sorts age ascending, using name as the secondary key. It does not write **a.age()-b.age()**, avoiding overflow; for a Person type containing only **name and age**, comparator zero matches record.equals (assuming non-null name).

**Stream.sorted(comparator)** returns a sorted pipeline without mutating the original **people**. **TreeSet** uses the comparator to keep one element per equivalence class. In this example, the three records are distinct, so size is 3.

## 10. Classic case: BigDecimal.compareTo differs from equals

**BigDecimal** represents a decimal number using **an unscaled numerical value and a scale**. Two objects can represent the same mathematical value with different scales:

~~~java
BigDecimal a = new BigDecimal("2.0");  // scale = 1
BigDecimal b = new BigDecimal("2.00"); // scale = 2
~~~

- **a.compareTo(b) == 0** because both have numerical value 2.
- **a.equals(b) == false** because **equals** also checks scale.
- **a.hashCode()** and **b.hashCode()** can differ per representation rules.

Therefore, **BigDecimal's natural ordering is inconsistent with equals**. This is explicitly documented BigDecimal behavior, not a bug.

### 10.1. Consequences for HashSet and TreeSet

Save as **BigDecimalComparatorDemo.java**:

~~~java
import java.math.BigDecimal;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.TreeSet;

public class BigDecimalComparatorDemo {
    public static void main(String[] args) {
        BigDecimal a = new BigDecimal("2.0");
        BigDecimal b = new BigDecimal("2.00");

        System.out.println("equals=" + a.equals(b));
        System.out.println("compareZero=" + (a.compareTo(b) == 0));

        HashSet<BigDecimal> hash =
                new HashSet<>(List.of(a, b));

        TreeSet<BigDecimal> natural =
                new TreeSet<>(List.of(a, b));

        System.out.println("hashSize=" + hash.size());
        System.out.println("treeSize=" + natural.size());

        Comparator<BigDecimal> withScale =
                Comparator.<BigDecimal>naturalOrder()
                        .thenComparingInt(BigDecimal::scale);

        TreeSet<BigDecimal> precise = new TreeSet<>(withScale);
        precise.addAll(List.of(a, b));

        System.out.println("scaleAwareSize=" + precise.size());
    }
}
~~~

~~~bash
javac -encoding UTF-8 BigDecimalComparatorDemo.java
java BigDecimalComparatorDemo
~~~

**Stdout:**

~~~text
equals=false
compareZero=true
hashSize=2
treeSize=1
scaleAwareSize=2
~~~

**Interpretation:**

- **HashSet** uses equals/hashCode: two BigDecimals with different scales are kept separate.
- **TreeSet** uses natural ordering: compareTo returns 0, so only one element remains under the comparator.
- The comparator **naturalOrder().thenComparingInt(BigDecimal::scale)** prioritizes numerical value, then uses **scale to distinguish** different representations of the same value. For BigDecimal, if numerical value and scale match, unscaled value matches too, so this comparator's zero relation coincides with BigDecimal.equals.

**Choose semantics before choosing a comparator:**

- If business logic intends **2.0 and 2.00 to be treated as the same monetary amount/quantity**, merging via compareTo can be intentional. Just remember SortedSet/SortedMap do not share the same identity criterion as HashSet/HashMap.
- If business logic needs to **keep representations distinct by scale**, use a comparator matching equals as in **withScale**, or normalize formats at the input boundary.
- Do not use **new BigDecimal(double)** to "fix" the issue: that can introduce binary floating-point conversion inaccuracies. To represent a known decimal literal, use e.g. **new BigDecimal("2.00")**.

## 11. Case-insensitive string comparison

**String.CASE_INSENSITIVE_ORDER** is a Comparator that compares strings case-insensitively; it is a **valid, transitive ordering** yet inconsistent with **String.equals**, which is case-sensitive.

Example:

~~~text
"Java".equals("java")                         → false
String.CASE_INSENSITIVE_ORDER.compare(...)     → 0
~~~

If you just want to sort a list so strings differing only in case appear together, this comparison fits. When used in **TreeSet/TreeMap**, they will be treated as **equivalent under the comparator**.

### 11.1. Complete example with TreeSet and TreeMap

Save as **CaseInsensitiveComparatorDemo.java**:

~~~java
import java.util.Comparator;
import java.util.List;
import java.util.TreeMap;
import java.util.TreeSet;

public class CaseInsensitiveComparatorDemo {
    public static void main(String[] args) {
        List<String> words = List.of("Java", "java", "Go");

        TreeSet<String> ignoreCase =
                new TreeSet<>(String.CASE_INSENSITIVE_ORDER);
        ignoreCase.addAll(words);

        System.out.println("ignoreCase=" + ignoreCase);

        Comparator<String> strict =
                String.CASE_INSENSITIVE_ORDER
                        .thenComparing(Comparator.naturalOrder());

        TreeSet<String> strictSet = new TreeSet<>(strict);
        strictSet.addAll(words);
        System.out.println("strictSet=" + strictSet);

        TreeMap<String, Integer> map =
                new TreeMap<>(String.CASE_INSENSITIVE_ORDER);

        map.put("Java", 1);
        map.put("java", 2);

        System.out.println("treeMap=" + map);
        System.out.println("lookup=" + map.get("JAVA"));
    }
}
~~~

~~~bash
javac -encoding UTF-8 CaseInsensitiveComparatorDemo.java
java CaseInsensitiveComparatorDemo
~~~

**Stdout:**

~~~text
ignoreCase=[Go, Java]
strictSet=[Go, Java, java]
treeMap={Java=2}
lookup=2
~~~

**Explanation:**

1. With **CASE_INSENSITIVE_ORDER**, **"Java"** and **"java"** compare equal to 0, so TreeSet retains only one representative for both strings.
2. The **strict** comparator uses case-insensitive order as its primary key, yet breaks ties with **naturalOrder** distinguishing exact characters. Distinct Strings are no longer collapsed solely for differing in case; comparator zero matches **String.equals**.
3. **TreeMap** treats **"Java"** and **"java"** as a single logical key under the comparator. The second put updates the value to 2; looking up **"JAVA"** also finds that mapping.
4. Do not infer that **String.equals** changed: it still distinguishes the two strings. Only the **TreeSet/TreeMap comparison semantics** changed.

**Internationalization note:** case-insensitive comparison in Java does not capture all natural language collation rules. If locale-specific dictionary ordering is needed, consider **Collator** with proper configuration and business rules; do not equate case folding with cultural ordering. The comparator must also remain stable while used for keys in a sorted collection.

## 12. Comparing a single field is not enough to identify an object

Suppose you have:

~~~java
record Employee(String id, String name, int age) {}
~~~

For this record, **equals** inspects **id, name, and age**. A comparator based only on age:

~~~java
Comparator<Employee> onlyAge =
        Comparator.comparingInt(Employee::age);
~~~

Two Employees with different id/name but the same age have **compare==0**. That can be valid when **merely sorting a list by age**, yet in a **TreeSet<Employee>**, Employees of the same age are treated as one group and only one representative may remain.

If business logic requires comparator zero iff record.equals, compare all fields that equals treats as identifying components:

~~~java
Comparator<Employee> byAllFields =
        Comparator.comparingInt(Employee::age)
                .thenComparing(Employee::id)
                .thenComparing(Employee::name);
~~~

This is an **illustrative snippet**, requiring **id** and **name** to be non-null and assuming no custom equality policy. If another component is added to the record, the comparator must be revisited.

**Simply appending an ID at the end does not automatically ensure consistency with equals.** If a class's equals uses only ID while the comparator compares age first, two objects with the same ID and different ages have equals true yet comparator nonzero. Conversely, if equals checks all components, comparing only ID is insufficient. Design **equals and the comparator with a shared intent**.

### 12.1. Is a comparator based on a business key instead of equals wrong?

Not necessarily. Some applications use a **business key** to intentionally treat multiple representations as a single item. In that case:

- Clearly document the **sorted collection's "duplicate" rule**.
- Do not assume TreeSet's size or contains matches HashSet.
- Avoid directly comparing or exchanging data between Sets/Maps with different equality rules without converting/normalizing.
- Write a test showing two objects with **compare==0 yet equals false** so future maintainers are not surprised.

## 13. Comparators in List.sort, Stream.sorted, and searching

### 13.1. List.sort / Collections.sort

~~~java
List<Integer> values = new ArrayList<>(
        List.of(30, 10, 20)
);

values.sort(Integer::compare);
// values == [10, 20, 30]
~~~

This is an illustrative snippet requiring `List` and `ArrayList` imports. **List.sort** reorders the List in place if the List supports mutation. **Collections.sort** remains a valid API, though **List.sort** expresses intent directly when you already have a List.

If the Comparator violates its contract, results may be mis-ordered or the algorithm may throw an exception in some cases; **there is no guarantee every comparator bug will be detected**.

### 13.2. Stream.sorted

~~~java
List<Integer> original = List.of(30, 10, 20);

List<Integer> sorted = original.stream()
        .sorted(Integer::compare)
        .toList();

// original == [30, 10, 20]
// sorted == [10, 20, 30]
~~~

**Stream.sorted** produces a sorted result without mutating the source when the pipeline has no side effects. On ordered streams, the sort is **stable**: if the comparator returns 0 for two elements, their relative order is preserved in the output. On unordered streams, there is no corresponding stability guarantee.

**Stable sorting does not fix inconsistency with equals.** A length comparator still places equal-length strings in the same class, though a **List** retains both elements (no deduplication). In a **TreeSet**, they may be collapsed via compare==0.

### 13.3. Collections.binarySearch

When binary-searching a List sorted by a comparator, you must pass the **same comparator rule** to the search, because the algorithm relies on that order. If the comparator treats multiple elements as peers, **binarySearch** may return the index of an element equivalent under the comparator, not necessarily an object **equals** to the query key.

**Do not sort with case-insensitive comparison and then search with natural order.** Those are two different relations and violate the precondition of binary search.

### 13.4. SortedSet and SortedMap

**TreeSet and TreeMap** use the comparator not only to display order, but also to **manage tree positions and key equivalence**. When a comparator's behavior changes after the collection already holds data (for instance, reading from a mutable global variable), the structure can become inconsistent with the internal ordering already built.

**Do not mutate a property used as a comparison key on an element currently stored in a TreeSet/TreeMap** if the change alters its ordering position. To update a key, the safer approach is removing the old entry and inserting the new entry under the new order, within appropriate synchronization/update boundaries.

## 14. Data types requiring special care

### 14.1. Large integers and overflow

~~~java
// Risky:
Comparator<Long> wrong = (a, b) -> (int) (a - b);

// Right:
Comparator<Long> correct = Long::compare;
~~~

Casting a long difference to int can drop bits; long subtraction can also overflow. **Long.compare** compares across the full value range directly.

### 14.2. double, NaN, Infinity, and -0.0

Do not write a double comparator like:

~~~java
// Unsafe when NaN is present:
Comparator<Double> wrong = (a, b) ->
        a < b ? -1 : (a > b ? 1 : 0);
~~~

With **NaN**, both **a<b** and **a>b** are false, causing the comparator to treat NaN as equal to many normal numbers and breaking zero-equivalence consistency.

Use:

~~~java
Comparator<Double> correct = Double::compare;
~~~

**Double.compare** specifies an ordering for double values, including NaN, Infinity, and distinguishing **-0.0** from **+0.0**. If business logic wants a different policy for NaN or non-finite numbers, define the rule consistently rather than adding an ad-hoc branch that might break transitivity.

For classes with a double field, use **Comparator.comparingDouble(...)** instead of subtracting two fields and casting to int.

### 14.3. Null

**Comparator.naturalOrder()** normally rejects null; if the source may contain null, specify the ordering:

~~~java
Comparator<String> nullsFirst =
        Comparator.nullsFirst(Comparator.naturalOrder());

List<String> values = new ArrayList<>(
        Arrays.asList("b", null, "a")
);

values.sort(nullsFirst);
// values == [null, a, b]
~~~

This is an **illustrative snippet** requiring imports for `Comparator, List, ArrayList, Arrays`. **nullsFirst** handles null at the level of the compared objects. If the object is non-null yet a **property used as the key** can be null, configure the comparator for that **property** itself, e.g., via **Comparator.comparing(extractor, Comparator.nullsFirst(...))**.

**Never assume every Comparator must support null.** The Comparator contract allows a comparator to reject null and throw NullPointerException by design.

### 14.4. Strings, Unicode, and locales

**String.compareTo** compares by String's natural order, not a user-language collation system. When sorting multilingual name lists, make explicit decisions about **Locale**, **Collator**, diacritics, case sensitivity, and Unicode normalization forms.

Crucial point for this lesson: whichever linguistic ordering you choose, the comparator must remain **transitive**, have **consistent zero-equivalence classes**, and explicitly address compatibility with **equals** when used in ordered Sets/Maps.

## 15. Comparator stability: do not depend on mutable state

A comparator can be syntactically valid and use safe `compare` methods yet still **violate the ordering contract** if results change between comparisons of the same two objects.

Designs to avoid:

- A comparator calling **Random.nextInt(...)** to decide order.
- A comparator depending on **System.currentTimeMillis()**, current runtime, or thread scheduling.
- A comparator using a mutable counter and changing rules after each comparison.
- A comparator depending on a global setting/variable that can change during sorting or while elements remain in a TreeSet/TreeMap.
- A comparator reading mutable object properties that another thread can modify without synchronization.

**Transitivity is a property of a stable comparison relation over values.** If the same x,y sometimes returns negative and sometimes positive, sorting algorithms have no consistent order to establish.

If you need to sort by scores that change over time:

1. Take a **snapshot** of scores/keys before sorting.
2. Sort the snapshot values using a pure comparator.
3. When values change, rebuild the ordered result at a consistent point in time.

With **TreeSet/TreeMap**, avoid mutating keys used by the comparator without removing and re-inserting via an appropriate workflow.

## 16. Common mistakes and fixes

| Mistake | Consequence | Fix |
|---|---|---|
| **return a - b** for integers | Overflow, wrong sign, can break antisymmetry | **Integer.compare/Long.compare** |
| Cyclic comparator | Breaks transitivity | Choose a one-way order; do not use win-loss relations as a sort order |
| Returning 0 when a pair is "close" within a tolerance | Can break transitivity / zero consistency | Define stable classification buckets or an order with proper tie-breakers |
| Comparing only age in TreeSet<Person> | People of the same age may be merged | Add an identifying tie-breaker if keeping every person |
| Case-insensitive comparator when needing "A" and "a" kept separate | TreeSet/TreeMap treat them as one key | **thenComparing(naturalOrder())** or define different semantics |
| Using BigDecimal natural order when needing to distinguish scale | TreeSet merges 2.0 and 2.00 | Comparator with scale tie-breaker or normalize domain data |
| Comparing doubles via subtraction or simple <,> branches | Wrong with NaN or overflow/precision loss | **Double.compare/comparingDouble** |
| Ignoring null in data | NullPointerException | **nullsFirst/nullsLast** or validate |
| Comparator depending on Random/time/mutable globals | Results vary across calls | Pure comparator, data snapshots |
| Using a different comparator in binarySearch than used to sort | Search precondition violated | Use the same ordering |
| Assuming sorting algorithms always detect broken comparators | Tests easily miss bugs | Test the three laws directly |
| Assuming compare==0 always implies equals | Lost entries in TreeSet/TreeMap | Design equivalence explicitly |
| Testing only pairs | Misses transitivity or zero consistency | Test triples x/y/z |
| Adding a tie-breaker misaligned with equals | Still inconsistent with equals | Compare sufficient equivalence criteria per data model |

### 16.1. Approximate epsilon comparison can be non-transitive

A seemingly reasonable design for floating-point numbers is:

~~~text
"If |x - y| < 0.1 then treat x == y in the comparator."
~~~

Yet you can have:

~~~text
x = 0.00
y = 0.06
z = 0.12

x is close to y (< 0.1)
y is close to z (< 0.1)
x is not close to z (>= 0.1)
~~~

The "close" relation is not transitive, so **it cannot be used directly as compare==0 for a sorting comparator**. Instead, depending on business needs, group using a deterministic **bucket key** (such as rounding-step multiples) and apply a consistent comparator to buckets, with or without a secondary tie-breaker.

**Approximate clustering** and **total-order sorting** are two distinct requirements. Do not force a comparator to solve both using a non-transitive tolerance threshold.

### 16.2. Do not write comparators returning 0 just when "undecided"

Code like:

~~~java
// RISKY: defaults to returning 0 for unhandled cases.
if (specialCase(a, b)) return -1;
return 0;
~~~

This is **pseudocode**, as specialCase/a/b need definitions. It can put unrelated objects into the same equivalence class, which then compare in opposite directions against some z. For a clear comparator contract, define a complete ordering of groups/keys or use **comparing/thenComparing** factories.

## 17. What should practical testing cover?

When a comparator is used in an application, especially with sorted collections, verify:

1. **Antisymmetry** on normal values and int/long extremes.
2. **Transitivity** across multiple triples, including values sharing primary keys.
3. **Zero consistency** on pairs where comparator returns 0 and z on both sides.
4. **Consistency with equals**, if the application requires SortedSet/SortedMap not to merge objects where equals is false.
5. **Comparator.compare(x,x)==0** for every valid x.
6. **null**, NaN, -0.0, and Infinity if the data type can contain them.
7. **Unicode, mixed-case, and locale data**, when sorting strings.
8. **Objects with the same key but differing other fields**, especially for records.
9. **Mutable data**: ensure sort keys do not change during sorting or while inside a TreeSet.
10. **Sort vs. Set/Map**: test size, contains, and get for objects with compare==0 and equals false.
11. **Reversed comparators and tie-breakers**: confirm composition introduces no rule-breaking component comparator.
12. **Do not test by expecting sort to throw**: test the comparator laws directly.

An effective strategy combines **unit tests for boundary examples**, a **triple checker** like Section 8, and **property-based testing** over randomly generated value sets. Tests only increase confidence; you must still understand and design a valid ordering relation from the start.

## 18. Self-check exercises

**Q1.** Must Comparator.compare(a,b) return only -1, 0, or 1?

**Q2.** If compare(x,y)>0 and compare(y,z)>0, what must a valid comparator return for compare(x,z)?

**Q3.** If compare(x,y)==0, how must the signs of compare(x,z) and compare(y,z) relate?

**Q4.** Is consistency with equals mandatory for every Comparator? Why does it matter for TreeSet?

**Q5.** Why is the comparator **(a,b)->a-b** unsafe for Integer?

**Q6.** For BigDecimal **"2.0"** and **"2.00"**, what do compareTo and equals return? How many elements might a default HashSet/TreeSet retain if both values are added?

**Q7.** If **String.CASE_INSENSITIVE_ORDER.compare("Java","java")==0**, does that mean **"Java".equals("java")==true**?

**Q8.** Is an age-only comparator for record Person(name,age) consistent with equals when two people share an age but have different names?

**Q9.** Is approximate comparison returning 0 when **|a-b|<epsilon** always a transitive comparator?

**Q10.** Can you use a comparator depending on Random/time for sorting and expect stable results?

**Q11.** If List.sort does not throw an exception, can you conclude the comparator obeys all laws?

**Q12.** When sorting a List with a length-only comparator, are distinct strings of the same length removed from the List? What if they are added to a TreeSet using that comparator?

**Answers:**

1. **No.** Only the **negative/0/positive sign** carries meaning.
2. **compare(x,z)>0**, by transitivity.
3. They must have the **same sign** for all z, by zero-equivalence consistency.
4. **Not strictly mandatory**, yet you must understand compare==0 governs uniqueness in TreeSet, which can differ from Object.equals.
5. **int overflow** can flip the sign and break antisymmetry; use **Integer.compare**.
6. **compareTo==0**, **equals==false**; HashSet retains **2**, while TreeSet using natural order retains **1**.
7. **No.** String.equals remains case-sensitive; only the comparator treats the two strings as peers.
8. **No.** The age comparator returns 0 when ages match, whereas record.equals also checks name.
9. **No.** Approximate closeness may fail transitivity across three numbers.
10. **No.** A comparator needs a stable comparison relation free of mutable state dependencies.
11. **No.** Sorting algorithms do not guarantee catching every violation.
12. **List.sort only reorders and does not remove elements.** TreeSet retains only one representative per group where the comparator returns 0.

## 19. Summary and references

**Transitivity is mandatory** for a Comparator to produce a consistent ordering; **consistency with equals is an important recommendation**, especially when the comparator defines equivalence in TreeSet/TreeMap. Beyond transitivity, a Comparator must also preserve **sign antisymmetry** and **zero-equivalence consistency**.

Prefer **Integer.compare**, **Long.compare**, **Double.compare**, **Comparator.comparing...**, and **thenComparing...** over manual subtraction or state-dependent rules. When a comparator returns 0, be clear whether "equal" is defined by **sort key** or by **Object.equals**. And when in doubt, **test triples of values**, not just single pairs or one sort call.

Java API documentation still applicable:

- [Comparator — compare laws, transitivity, and consistent with equals (Java SE 26)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Comparator.html)
- [TreeSet — ordering and consistency with equals (Java SE 26)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/TreeSet.html)
- [TreeMap — keys compared by comparator (Java SE 26)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/TreeMap.html)
- [SortedSet / SortedMap — ordering and equality contract (Java SE 26)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/SortedSet.html)
- [BigDecimal — compareTo vs. equals, cohorts by scale (Java SE 27)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/math/BigDecimal.html)
- [List.sort and Stream.sorted (Java SE 26)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html)
