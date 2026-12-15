# comparingInt, comparingLong, and comparingDouble in Java Comparator

`Comparator.comparingInt`, `Comparator.comparingLong`, and `Comparator.comparingDouble` are three factory methods that create a `Comparator<T>` based on a **primitive numeric key** extracted from each object. Introduced in **Java 8**, they remain present in current Java and are very useful when sorting lists of objects by age, quantity, view count, timestamp, score, or other numeric criteria.

A familiar mistake is writing a comparison manually using subtraction:

```java
(a, b) -> a.age() - b.age() // Can overflow!
```

Instead:

```java
Comparator<Person> byAge = Comparator.comparingInt(Person::age);
```

`comparingInt` uses proper `int` comparison rules without introducing integer overflow bugs from subtracting two values. The other two methods serve the corresponding roles for `long` and `double`. However, **the key type determines comparison semantics**: `long` preserves 64-bit integer precision, while `double` has special rules for `NaN`, infinities, and `-0.0`.

This lesson focuses on choosing the right method, chaining multiple criteria, and avoiding pitfalls with boundary values, null, floating-point numbers, and ordered data structures. Complete examples use **JDK 17+** for concise `record` and `Stream.toList()` syntax; the three Comparator factories and `thenComparingInt/Long/Double` methods have been available since **Java 8**.

## 1. Concept: comparing objects by a numeric key

`Comparator<T>` defines how to compare two objects of type `T`. A comparison returns a number:
- **Negative**: the left object precedes the right object.
- **0**: the two objects are considered equivalent **under the comparator's criteria**.
- **Positive**: the left object follows the right object.

It does not need to return exactly `-1`, `0`, or `1`; the sign of the value determines the order. A Comparator must obey requirements for antisymmetry of sign, transitivity, and consistent behavior across elements.

For example, a `Product` with `stock`, `views`, and `rating` properties. We can create three different orderings:

```java
Comparator<Product> byStock =
        Comparator.comparingInt(Product::stock);

Comparator<Product> byViews =
        Comparator.comparingLong(Product::views);

Comparator<Product> byRating =
        Comparator.comparingDouble(Product::rating);
```

These are **illustrative snippets assuming `Product` is defined**; the complete example is in Section 3.

By default, all three factories produce **ascending** order by the extracted key. A comparator does not mutate a collection on its own; it is passed to `List.sort`, `Stream.sorted`, `TreeSet`, `TreeMap`, or another API requiring an ordering relation.

## 2. API signatures and choosing the extractor type

Simplified signatures from `java.util.Comparator`:

```java
static <T> Comparator<T> comparingInt(
        ToIntFunction<? super T> keyExtractor);

static <T> Comparator<T> comparingLong(
        ToLongFunction<? super T> keyExtractor);

static <T> Comparator<T> comparingDouble(
        ToDoubleFunction<? super T> keyExtractor);
```

`ToIntFunction<T>` returns `int`, `ToLongFunction<T>` returns `long`, and `ToDoubleFunction<T>` returns `double`. These are functional interfaces for **primitive** keys, not `Function<T, Integer>`, `Function<T, Long>`, or `Function<T, Double>`.

| Data criterion | Factory | Key type | Comparison semantics |
| --- | --- | --- | --- |
| Age, quantity, integer score within `int` range | `comparingInt` | `int` | `int` integer order, as in `Integer.compare` |
| Large view counts, milliseconds, `long` integer IDs | `comparingLong` | `long` | `long` integer order, as in `Long.compare` |
| Decimal scores, scientific measurements | `comparingDouble` | `double` | Order per `Double.compare`, with rules for `NaN`/signed zero |
| `String`, `BigDecimal`, `LocalDate`, or `enum` keys | Generic `comparing` | Object key | Compare via `Comparable` or provided comparator |
| Nullable `Integer` key | `comparing(..., nullsFirst/Last(...))` | Nullable object key | Explicitly specifies null placement |

### Why use primitive specializations?

`Comparator.comparing(Product::stock)` can also be valid when `stock()` returns `int`: Java boxes the key into `Integer` to satisfy `Function<Product, Integer>`. However, `comparingInt(Product::stock)` explicitly conveys that the extractor returns **primitive `int`**, avoiding the requirement to box the key for comparison in the factory.

Similarly, `comparingLong` and `comparingDouble` select semantics appropriate to the exact numeric type. Do not promise that they are **always faster by a fixed margin**; performance also depends on JIT, data, comparison count, cache, allocation, and the work inside the extractor. The most certain benefits are **using the right data type and expressing intent clearly**.

### Choose the type before converting

If the key is inherently `long`, do not casually write:

```java
Comparator<Event> risky =
        Comparator.comparingDouble(e -> e.id());
```

If `Event.id()` returns a large `long`, converting `long → double` can lose integer units. If exact ordering is required, write `Comparator.comparingLong(Event::id)`. A very fast comparator that **misorders two adjacent IDs** is still a business bug.

## 3. Complete example: sorting by int, long, double

Create file `PrimitiveComparatorDemo.java`:

```java
import java.util.Comparator;
import java.util.List;

public class PrimitiveComparatorDemo {
    record Product(String sku, int stock, long views, double rating) {}

    static List<String> keys(List<Product> products) {
        return products.stream().map(Product::sku).toList();
    }

    public static void main(String[] args) {
        List<Product> products = List.of(
                new Product("A", 12, 9_000_000_000L, 4.5),
                new Product("B", -2, 20L, 3.7),
                new Product("C", 12, 15L, 5.0),
                new Product("D", 0, 20L, Double.NaN),
                new Product("E", Integer.MIN_VALUE,
                        Long.MAX_VALUE, -0.0),
                new Product("F", Integer.MAX_VALUE,
                        Long.MIN_VALUE, +0.0));

        System.out.println("stock = " + keys(
                products.stream()
                        .sorted(Comparator.comparingInt(Product::stock))
                        .toList()));

        System.out.println("views = " + keys(
                products.stream()
                        .sorted(Comparator.comparingLong(Product::views))
                        .toList()));

        System.out.println("rating = " + keys(
                products.stream()
                        .sorted(Comparator.comparingDouble(Product::rating))
                        .toList()));

        System.out.println("rating reversed = " + keys(
                products.stream()
                        .sorted(Comparator.comparingDouble(Product::rating)
                                .reversed())
                        .toList()));

        System.out.println("stock original unchanged = "
                + keys(products));
    }
}
```

```bash
javac -encoding UTF-8 PrimitiveComparatorDemo.java
java PrimitiveComparatorDemo
```

Output:

```text
stock = [E, B, D, A, C, F]
views = [F, C, B, D, A, E]
rating = [E, F, B, A, C, D]
rating reversed = [D, C, A, B, F, E]
stock original unchanged = [A, B, C, D, E, F]
```

**Explanation of output:**

- `stock` increases from `Integer.MIN_VALUE` (E), through `-2` (B), `0` (D), two `12` values (A/C), to `Integer.MAX_VALUE` (F).
- `views` increases from `Long.MIN_VALUE` (F) to `Long.MAX_VALUE` (E). Elements B and D both have `views = 20`, so their relative source order is preserved under a stable sort.
- `rating`: `-0.0` (E) comes **before** `+0.0` (F), then `3.7`, `4.5`, `5.0`, and finally `NaN` (D), matching `Double.compare`.
- `reversed()` reverses the entire evaluation order of the comparator: here NaN comes first.
- `stream().sorted(...)` creates a new pipeline/result and **does not modify `products`**. `List.of` also returns an unmodifiable list, so `products.sort(...)` cannot be called on it.

`Stream.sorted` is a stable sort for **ordered streams**; `List.sort` is also stable. However, an `unordered` source has no guarantee of preserving relative order for elements with equal keys. To make tied results independent of input order, add a tie-breaker such as `thenComparing(Product::sku)`.

## 4. Why not write comparators using subtraction?

Counter-example:

```java
Comparator<Item> bad = (a, b) ->
        a.count() - b.count();
```

When `count` is `int`, the difference between two `int`-range numbers **can exceed `int` range**, causing overflow. The result can have the **opposite sign of the actual greater/less-than relation**, corrupting the sort and violating the comparator contract.

Suppose:
- `a.count() = Integer.MIN_VALUE`.
- `b.count() = Integer.MAX_VALUE`.

In Java's bounded integer arithmetic, `MIN_VALUE - MAX_VALUE` returns `1` due to overflow. The comparator wrongly concludes `a > b` even though mathematically `a < b`.

Better:

```java
Comparator<Item> safe =
        Comparator.comparingInt(Item::count);

// If only comparing two standalone ints:
int result = Integer.compare(aCount, bCount);
```

For `long`, likewise do not use `(int) (a.longValue() - b.longValue())` or `long` subtraction to determine sign. Use `Comparator.comparingLong`/`Long.compare`. Both handle boundary values `Long.MIN_VALUE` and `Long.MAX_VALUE` accurately.

If you just want descending order, `Comparator.comparingInt(Item::count).reversed()` is clearer and safer than `(a, b) -> b.count() - a.count()`.

## 5. Converting long to double can break exact ordering

The `double` type has roughly **53 bits of significand precision**, whereas `long` is a 64-bit signed integer. Not every `long` integer can be **represented exactly as a `double`**.

Two values:

```text
2^53     = 9007199254740992
2^53 + 1 = 9007199254740993
```

are two distinct `long` numbers, but when converted to `double`, `2^53 + 1` rounds to the value `2^53`. If you use `comparingDouble(x -> x.longId())`, two keys can be treated as **equivalent** by the comparator even though they differ as `long` values.

Consequences:
- Sorting `long` IDs/timestamps/counters may produce inaccurate fine-grained order.
- A `TreeSet` with the wrong-typed comparator may treat two distinct elements as "duplicate" keys.
- A stable `Stream.sorted` may retain input order for two elements rounded to the same value, making sorting appear ineffective.
- Exact integer comparison must preserve `long` via `comparingLong`, rather than using `double` merely because of its wide floating-point range.

**The widening primitive conversion `long → double` is legal but can lose precision.** Widening in representation range does not mean preserving every integer digit. For money requiring exactness, consider `long` in smallest units (when range suffices) or `BigDecimal` with a generic comparator.

## 6. Special double cases: NaN, ±Infinity, and signed zero

`Comparator.comparingDouble` uses the same ordering as `Double.compare`, which **differs from using `<`/`>` operators or subtraction**. This is especially important for:

| double value | Position in ascending order |
| --- | --- |
| `Double.NEGATIVE_INFINITY` | Smallest |
| Negative finite numbers | After negative infinity |
| `-0.0` | After negative numbers, **before `+0.0`** |
| `+0.0` | Before positive numbers |
| Positive finite numbers | After `+0.0` |
| `Double.POSITIVE_INFINITY` | After all finite numbers |
| `Double.NaN` | **Greater than all other double values, including +Infinity** under `Double.compare` |

Under primitive operators, `-0.0 == +0.0` is `true`. Yet `Double.compare(-0.0, +0.0) < 0`; the comparator **distinguishes the two zero forms**. `NaN` values are sorted to the end by `Double.compare`, and NaNs are considered equivalent to each other in this comparison order.

### Business considerations

NaN is not "the highest score" in any real-world sense. `Double.compare` defines a **total ordering** suitable for sorting, rather than deciding business ranking rules for scores or metrics. If the data should not contain NaN/Infinity, **validate with `Double.isFinite` or apply an explicit policy** before ranking. If the domain treats `-0.0` and `+0.0` as equivalent, consider normalizing the key before comparing.

Do not use:

```java
(a, b) -> (int) (a.score() - b.score())
```

Differences smaller than 1 can truncate to 0, and infinities or NaN also cause incorrect behavior. Use `comparingDouble` or `Double.compare` according to the intended semantics.

## 7. Complete example: comparing special double values and null elements

Create file `FloatingComparatorDemo.java`:

```java
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;

public class FloatingComparatorDemo {
    record Measure(String id, double value) {}

    public static void main(String[] args) {
        List<Measure> values = List.of(
                new Measure("NAN", Double.NaN),
                new Measure("PLUS_ZERO", +0.0),
                new Measure("MINUS_INF", Double.NEGATIVE_INFINITY),
                new Measure("PLUS_INF", Double.POSITIVE_INFINITY),
                new Measure("NEG_ZERO", -0.0),
                new Measure("NEG_ONE", -1.5));

        System.out.println("double order = " +
                values.stream()
                        .sorted(Comparator.comparingDouble(Measure::value))
                        .map(Measure::id)
                        .toList());

        System.out.println("compare zeros = " +
                Integer.signum(Double.compare(-0.0, +0.0)));
        System.out.println("zero == zero = " + (-0.0 == +0.0));
        System.out.println("NaN after infinity = " +
                (Double.compare(
                        Double.NaN, Double.POSITIVE_INFINITY) > 0));

        List<Measure> nullable = Arrays.asList(
                null,
                new Measure("TWO", 2.0),
                new Measure("ONE", 1.0));

        System.out.println("null elements last = " +
                nullable.stream()
                        .sorted(Comparator.nullsLast(
                                Comparator.comparingDouble(Measure::value)))
                        .map(x -> x == null ? "NULL" : x.id())
                        .toList());
    }
}
```

```bash
javac -encoding UTF-8 FloatingComparatorDemo.java
java FloatingComparatorDemo
```

```text
double order = [MINUS_INF, NEG_ONE, NEG_ZERO, PLUS_ZERO, PLUS_INF, NAN]
compare zeros = -1
zero == zero = true
NaN after infinity = true
null elements last = [ONE, TWO, NULL]
```

`Comparator.nullsLast(Comparator.comparingDouble(...))` handles the case where **the `Measure` object itself is null**: it places it after non-null objects without calling the extractor on null. This is **different** from when the object is non-null but its numeric field is a nullable `Double` wrapper; see Section 12.

## 8. Chaining multiple criteria with `thenComparingInt`, `thenComparingLong`, `thenComparingDouble`

A single key can have ties. Instead of writing nested `if/else` logic inside a comparator, use the chaining methods:

```java
Comparator<Player> byCriteria =
        Comparator.comparingInt(Player::wins)
                .thenComparingLong(Player::points)
                .thenComparingDouble(Player::accuracy);
```

This is **lexicographic** ordering:
1. Compare `wins` as `int`. If different, stop and use that result.
2. If `wins` are equal, compare `points` as `long`.
3. If both are equal, compare `accuracy` as `double`.
4. If all criteria are equal, the comparator returns 0. If a total order that breaks all ties is desired, append `thenComparing(Player::id)` when ID is comparable and unique.

Extractors for later criteria **only need to be evaluated to break ties** on earlier criteria; do not rely on callback counts or invocation order for side effects. A comparator is permitted to call extractors multiple times during sorting.

Direction examples:
- **All ascending:** `comparingInt(...).thenComparingLong(...).thenComparingDouble(...)`.
- **More wins first, more points first, higher accuracy first:** each criterion must be reversed **individually** if descending order is wanted.
- **More wins first, but fewer points first:** reverse `wins` and then use ascending `thenComparingLong` for `points`.

## 9. Important trap: which part does `reversed()` actually reverse?

Consider two comparators:

```java
Comparator<Player> mixed =
        Comparator.comparingInt(Player::wins).reversed()
                .thenComparingLong(Player::points);

Comparator<Player> bothDescending =
        Comparator.comparingInt(Player::wins)
                .thenComparingLong(Player::points)
                .reversed();
```

`mixed` sorts `wins` **descending**, breaking ties with `points` **ascending**. `bothDescending` reverses the **entire comparator constructed up to that point**, so both `wins` and `points` are **descending**. Placing `reversed()` after `thenComparingLong` does not reverse only the final criterion.

If you want descending order per key and want to chain further, pass the reversed comparator into `thenComparing(Comparator)`:

```java
Comparator<Player> ranking =
        Comparator.comparingInt(Player::wins).reversed()
                .thenComparing(
                        Comparator.comparingLong(Player::points).reversed())
                .thenComparing(
                        Comparator.comparingDouble(Player::accuracy).reversed())
                .thenComparing(Player::id);
```

This clearly expresses: more wins first; on ties, more points first; then higher accuracy; finally ascending ID to resolve ties.

## 10. Complete example: chaining, ascending/descending order, and tie-breakers

Create file `ComparatorChainDemo.java`:

```java
import java.util.Comparator;
import java.util.List;

public class ComparatorChainDemo {
    record Player(String id, int wins, long points, double accuracy) {}

    static List<String> ids(List<Player> players) {
        return players.stream().map(Player::id).toList();
    }

    public static void main(String[] args) {
        List<Player> players = List.of(
                new Player("A", 10, 100, 0.80),
                new Player("B", 10, 150, 0.75),
                new Player("C", 8, 200, 0.85),
                new Player("D", 10, 150, 0.95));

        Comparator<Player> ranking =
                Comparator.comparingInt(Player::wins).reversed()
                        .thenComparing(
                                Comparator.comparingLong(Player::points)
                                        .reversed())
                        .thenComparing(
                                Comparator.comparingDouble(Player::accuracy)
                                        .reversed())
                        .thenComparing(Player::id);

        System.out.println("ranking = " + ids(
                players.stream().sorted(ranking).toList()));

        Comparator<Player> mixed =
                Comparator.comparingInt(Player::wins).reversed()
                        .thenComparingLong(Player::points)
                        .thenComparing(Player::id);

        System.out.println("wins desc points asc = " + ids(
                players.stream().sorted(mixed).toList()));

        Comparator<Player> allReversed =
                Comparator.comparingInt(Player::wins)
                        .thenComparingLong(Player::points)
                        .reversed();

        System.out.println("reversed whole chain = " + ids(
                players.stream().sorted(allReversed).toList()));
    }
}
```

```bash
javac -encoding UTF-8 ComparatorChainDemo.java
java ComparatorChainDemo
```

```text
ranking = [D, B, A, C]
wins desc points asc = [A, B, D, C]
reversed whole chain = [B, D, A, C]
```

`ranking` puts D before B because both have `wins=10` and `points=150`, but D's `accuracy` is `0.95`, higher than B's `0.75`. C is last because it has only `wins=8`. `mixed` puts A first because `points=100` is the lowest in the 10-win group; `allReversed` puts B/D before A because `points=150` is greater than 100 in the same group, and preserves the encounter order B then D when all evaluated ranking criteria tie.

`reversed()` does not break ties on its own. When a comparator returns 0, an ordered Stream sort preserves the encounter order of those elements. If you want deterministic output **regardless of input order**, add a tie-breaker at the end.

## 11. Extreme integer values: `comparingInt` and `comparingLong` do not overflow due to subtraction

When sorting integer keys, a good comparison must work properly at `MIN_VALUE`/`MAX_VALUE`. `Comparator.comparingInt` uses integer comparison rather than writing `a-b`; `comparingLong` does the same for `long`.

We also need to distinguish:
- **Arithmetic overflow prior to extraction:** if `keyExtractor` computes `x -> x.a() * x.b()` on `int` and multiplication overflows, the comparator cannot recover the true key. Compute the expression in a sufficiently wide domain, such as `comparingLong(x -> (long) x.a() * x.b())` when the product fits in `long`.
- **Precision loss from casting in the extractor:** if a `long` is cast to `int` or `double` before comparison, the order can become inaccurate.
- **Comparator returns 0 for equal keys:** by default it compares only that key, not other fields unless `thenComparing` is chained.

The following counter-example illustrates subtraction overflow:

```java
Comparator<Item> bad =
        (a, b) -> a.count() - b.count();

Comparator<Item> good =
        Comparator.comparingInt(Item::count);
```

For two Items whose `count` values are `Integer.MIN_VALUE` and `Integer.MAX_VALUE` respectively, `bad.compare(min, max)` yields a **wrong** positive sign, while `good.compare(min, max)` yields the correct negative sign.

## 12. Null: distinguishing null objects from null wrapper numeric keys

The three primitive factories take extractors returning `int`, `long`, and `double`, so they **cannot carry null state in their result type**. Still, nulls arise in two places:

**Case A — the entire element is null.** For example, the list `[null, product1, product2]`. With `Comparator.comparingInt(Product::stock)` alone, calling `stock()` on null throws `NullPointerException`. If the domain allows null objects:

```java
Comparator<Product> byStockNullLast =
        Comparator.nullsLast(
                Comparator.comparingInt(Product::stock));
```

`nullsLast` places **null objects** after non-null objects; `nullsFirst` does the opposite. If null is not allowed, validating the data is better than "making room" for invalid elements.

**Case B — the object exists, but its numeric field is a nullable `Integer`/`Long`/`Double`.** For example, `Item.nullableCount()` returns `Integer` and can be null:

```java
Comparator<Item> unsafe =
        Comparator.comparingInt(item -> item.nullableCount());
// Auto-unboxing null Integer to int -> NullPointerException.
```

`Comparator.nullsLast(unsafe)` **does not solve Case B**, because the Item element is non-null and only the inner key is null. To define the position of nullable keys, use generic `Comparator.comparing`:

```java
Comparator<Item> byNullableCount =
        Comparator.comparing(
                Item::nullableCount,
                Comparator.nullsFirst(Integer::compare));
```

Or `Comparator.nullsLast(Comparator.naturalOrder())` to put null keys at the end. Now the comparator compares nullable wrapper values under an explicit policy. If null signifies invalid data, validate and fail early instead of sorting it.

## 13. Complete example: overflow and the two kinds of null

Create file `ComparatorPitfallDemo.java`:

```java
import java.util.Comparator;
import java.util.List;

public class ComparatorPitfallDemo {
    record Item(String id, int count, long eventId,
                Integer nullableCount) {}

    public static void main(String[] args) {
        Item low = new Item(
                "MIN", Integer.MIN_VALUE, Long.MIN_VALUE, null);
        Item high = new Item(
                "MAX", Integer.MAX_VALUE, Long.MAX_VALUE, 1);

        Comparator<Item> bad =
                (a, b) -> a.count() - b.count();
        Comparator<Item> good =
                Comparator.comparingInt(Item::count);

        System.out.println("bad MIN vs MAX sign = "
                + Integer.signum(bad.compare(low, high)));
        System.out.println("good MIN vs MAX sign = "
                + Integer.signum(good.compare(low, high)));

        System.out.println("long MIN vs MAX sign = "
                + Integer.signum(
                        Comparator.comparingLong(Item::eventId)
                                .compare(low, high)));

        Comparator<Item> nullable =
                Comparator.comparing(
                        Item::nullableCount,
                        Comparator.nullsFirst(Integer::compare));

        System.out.println("nullable first = "
                + List.of(high, low).stream()
                        .sorted(nullable)
                        .map(Item::id)
                        .toList());

        try {
            Comparator<Item> unbox =
                    Comparator.comparingInt(x -> x.nullableCount());
            unbox.compare(low, high);
        } catch (NullPointerException ex) {
            System.out.println("null unboxing = NullPointerException");
        }
    }
}
```

```bash
javac -encoding UTF-8 ComparatorPitfallDemo.java
java ComparatorPitfallDemo
```

```text
bad MIN vs MAX sign = 1
good MIN vs MAX sign = -1
long MIN vs MAX sign = -1
nullable first = [MIN, MAX]
null unboxing = NullPointerException
```

`Integer.signum` is used here to **print the sign of the result** clearly, not to replace Comparator. `bad` produced the wrong sign. `comparingInt`/`comparingLong` behave properly at the boundary values. `nullable first` places the Item with `nullableCount=null` first thanks to `Comparator.nullsFirst` applied to the **key**, whereas `comparingInt` throws NPE when Java auto-unboxes the null wrapper.

## 14. Comparator for TreeSet/TreeMap: why a tie-breaker can be a data requirement

Comparators are not only for printing sorted lists. `TreeSet` and `TreeMap` rely on `compare(a,b) == 0` to decide whether **two keys/elements are equivalent under the ordering**, even when the objects' `equals` says they differ. Thus, comparing only `age` causes two `Person` objects with different names and the same age to be treated as a single element in a `TreeSet`.

```java
record Person(String name, int age) {}

Set<Person> byAge = new TreeSet<>(
        Comparator.comparingInt(Person::age));
byAge.add(new Person("An", 30));
byAge.add(new Person("Binh", 30));
// byAge.size() == 1, not 2.
```

This illustrative snippet inside a method requires importing `Set`/`TreeSet`/`Comparator`. If the domain needs to distinguish the two people, add an identifying tie-breaker:

```java
Set<Person> byAgeThenName = new TreeSet<>(
        Comparator.comparingInt(Person::age)
                  .thenComparing(Person::name));
```

This does not mean you must always add `id`; the comparator must reflect the **equality semantics of the ordered collection**. If two people can share both age and name, another identifying key is needed. With `List.sort`, a comparator returning 0 usually only means two elements share the same rank position by that key, and **does not cause the List to drop elements**.

Collections ordered by a comparator can behave differently from `equals` rules if the comparator is inconsistent with equals. Consider the `SortedSet`/`SortedMap` contract when using Comparator factories as key criteria.

### Mutable keys are also risky

Do not change `age`/`views` or any comparator-used field **after adding an object to a `TreeSet`/`TreeMap`**, because its sorted position was established using the old value and lookups may fail. Prefer immutable keys, or remove and re-insert with the new key through an appropriate mechanism.

## 15. Complete example: exact long, rounded double, and TreeSet

Create file `ComparatorMoreCases.java`:

```java
import java.util.Comparator;
import java.util.List;
import java.util.Set;
import java.util.TreeSet;

public class ComparatorMoreCases {
    record Point(String id, long n) {}
    record Player(String id, int wins, long points, double accuracy) {}
    record Person(String name, int age) {}

    public static void main(String[] args) {
        List<Point> points = List.of(
                new Point("BIG", 9_007_199_254_740_993L),
                new Point("SMALL", 9_007_199_254_740_992L));

        System.out.println("precise long order = " +
                points.stream()
                        .sorted(Comparator.comparingLong(Point::n))
                        .map(Point::id)
                        .toList());

        System.out.println("double rounded order = " +
                points.stream()
                        .sorted(Comparator.comparingDouble(p -> p.n()))
                        .map(Point::id)
                        .toList());

        Comparator<Point> idTie =
                Comparator.comparingDouble((Point p) -> p.n())
                        .thenComparing(Point::id);

        System.out.println("double then id order = " +
                points.stream()
                        .sorted(idTie)
                        .map(Point::id)
                        .toList());

        List<Player> players = List.of(
                new Player("A", 10, 100, 0.80),
                new Player("B", 10, 150, 0.75),
                new Player("C", 8, 200, 0.85),
                new Player("D", 10, 150, 0.95));

        Comparator<Player> allAscending =
                Comparator.comparingInt(Player::wins)
                        .thenComparingLong(Player::points)
                        .thenComparingDouble(Player::accuracy);

        System.out.println("all ascending = " +
                players.stream()
                        .sorted(allAscending)
                        .map(Player::id)
                        .toList());

        Set<Person> badSet =
                new TreeSet<>(Comparator.comparingInt(Person::age));
        badSet.add(new Person("An", 30));
        badSet.add(new Person("Binh", 30));

        System.out.println("age only set size = " + badSet.size());

        Set<Person> goodSet =
                new TreeSet<>(Comparator.comparingInt(Person::age)
                        .thenComparing(Person::name));
        goodSet.add(new Person("An", 30));
        goodSet.add(new Person("Binh", 30));

        System.out.println("age plus name set size = " + goodSet.size());
    }
}
```

```bash
javac -encoding UTF-8 ComparatorMoreCases.java
java ComparatorMoreCases
```

```text
precise long order = [SMALL, BIG]
double rounded order = [BIG, SMALL]
double then id order = [BIG, SMALL]
all ascending = [C, A, B, D]
age only set size = 1
age plus name set size = 2
```

**Why does `double rounded order` still print BIG before SMALL?** The input has BIG before SMALL. When `long` is converted to `double`, the two distinct values both round to `2^53`, so the comparator sees **two equal keys**; `Stream.sorted` preserves the source order because the Stream is ordered. That is **not** the correct integer order. `thenComparing(Point::id)` can establish a deterministic order by ID, yet it **cannot fix the precision loss of the first long key**. If the intent is to sort ascending by `n`, use `comparingLong(Point::n)`.

`all ascending` directly demonstrates `thenComparingLong` and `thenComparingDouble`. The TreeSet example shows that an age-only comparator treats two Persons of the same age as equivalent, while adding name distinguishes the two elements.

## 16. Sorting Lists, Streams, and ordered collections

### `List.sort`: mutating a modifiable list

```java
List<Product> copy = new ArrayList<>(products);

copy.sort(Comparator.comparingInt(Product::stock)
        .thenComparing(Product::sku));
```

This illustrative snippet assumes `Product` and `products` from Section 3 with `ArrayList`/`List`/`Comparator` imported. `List.sort` sorts `copy` in place without returning a new List. `List.of(...)` is unmodifiable, so a copy must be created before sorting.

### `Stream.sorted`: returning a sorted Stream

```java
List<Product> sorted = products.stream()
        .sorted(Comparator.comparingLong(Product::views)
                .thenComparing(Product::sku))
        .toList();
```

`Stream.sorted` is an intermediate operation that executes only when a terminal operation like `toList` runs. The source list `products` is untouched. `Stream.toList` was added in Java 16; on Java 8, replace it with `collect(Collectors.toList())` (with a different list mutability contract).

### `TreeSet`/`TreeMap`: comparator governs key logic

```java
Set<Person> people = new TreeSet<>(
        Comparator.comparingInt(Person::age)
                .thenComparing(Person::name));
```

The comparator also determines whether an element is considered a duplicate in a SortedSet. `TreeMap` behaves similarly for **keys**. If the comparator has too few criteria, multiple distinct objects may be treated as a single key.

### Stable sorting and parallel data

`Stream.sorted` is stable for ordered streams; stability is not guaranteed for unordered streams. A parallel ordered stream can still produce results conforming to the comparison order, though the efficiency of parallel sorting depends on data and runtime. Do not introduce side effects into an extractor to "record comparison order": the sorter is permitted to invoke the comparator in any schedule, multiple times per element.

## 17. Principles for writing correct extractors and comparators

1. **Pure/stateless:** an extractor should only read the key being compared, without mutating data or logging/counting for business purposes. Sorting may invoke the comparator multiple times in an unspecified order.
2. **Consistent:** for an unchanged object, the extractor returns the same key. Fields used for comparison should remain stable while sorting or residing in a tree structure.
3. **Avoid overflowing calculations before comparison:** `comparingInt(x -> x.amount() * x.quantity())` can still fail if the product overflows; `comparingLong(x -> (long) x.amount() * x.quantity())` avoids `int` overflow when the product fits in `long`.
4. **Avoid dangerous casts:** converting `long` to `double` can lose precision; casting `long` to `int` truncates the range.
5. **Handle null explicitly:** outer `nullsFirst/nullsLast` only handles **null elements**; nullable fields need a comparator for **nullable keys**, rather than calling a primitive extractor and expecting it to handle null.
6. **Choose direction per criterion:** `reversed` at the end reverses the whole chain; to reverse only the first key, call `reversed` before `thenComparing`; to reverse a later key, pass a reversed sub-comparator.
7. **Add tie-breakers when needed:** duplicate numeric keys may be fine for rankings, whereas SortedSet/SortedMap or source-independent deterministic results may require a distinguishing key like `id`.
8. **Avoid comparing monetary amounts as double when exactness is required:** compare `long` minor units or use `Comparator.comparing(Invoice::amount)` when `amount` is `BigDecimal`.
9. **Never run database queries inside an extractor:** a comparator can invoke the extractor repeatedly; load/normalize keys beforehand instead of putting I/O or heavy work inside every comparison.
10. **Test boundary data:** MIN/MAX, negative numbers, 0, duplicate keys, missing/null fields, NaN, ±Infinity, -0.0, and longs near `2^53`.

## 18. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `(a,b) -> a.age() - b.age()` | Overflow produces wrong sign | `comparingInt` or `Integer.compare` |
| `(a,b) -> (int)(a.id()-b.id())` on long keys | High-bit loss/overflow | `comparingLong` or `Long.compare` |
| `comparingDouble(x -> x.longId())` | Two large IDs may round to the same key | `comparingLong` |
| `(int)(a.score()-b.score())` | Distinct scores treated as equal, NaN/∞ mishandled | `comparingDouble`/`Double.compare` |
| `comparingInt(x -> x.nullableAge())` | Unboxing nullable Integer throws NPE | Generic `comparing` + null policy |
| `nullsLast(comparingInt(...))` for nullable key | Handles only null objects, not null fields | `comparing(extractor, nullsLast(...))` |
| `thenComparing(...).reversed()` when intending to reverse only the secondary key | Reverses the whole chained comparator | Reverse the sub-comparator before chaining |
| Age-only comparator in `TreeSet` | Two people of the same age are treated as duplicates | Add an identifying key when needed |
| Extractor mutates state during sort | Inconsistent results, hard to debug | Pure extractor, stable data |
| `List.of(...).sort(...)` | `UnsupportedOperationException` | Copy to a mutable List or use `Stream.sorted` |
| Treating `NaN` as default "top score" | Incorrect business ranking | Validate/normalize/sort per domain policy |
| Assuming `sorted` calls the extractor once per item | Side effects or I/O invoked repeatedly | Cache keys if needed, avoid side effects |

There is no single "correct" comparator for every system; it must align with the **data types and the business semantics of the ordering**.

## 19. Self-check exercises

**Q1.** `age()` returns `int`; which factory should be used?  
**Answer:** `Comparator.comparingInt(Person::age)`. It reads the int key and compares using proper integer ordering.

**Q2.** `eventId()` returns `long` and can exceed `2^53`. Can `comparingDouble` be used?  
**Answer:** No, if exact integer ordering is required. `long → double` can round; use `comparingLong(Event::eventId)`.

**Q3.** `rating()` returns `double`. Where does `NaN` appear under ascending `comparingDouble`?  
**Answer:** After all other double values, including `+Infinity`, per `Double.compare`. Have a NaN handling policy if the domain does not treat it as a valid score.

**Q4.** Are `-0.0` and `+0.0` tied under `comparingDouble`?  
**Answer:** No; `Double.compare(-0.0, +0.0) < 0` even though `-0.0 == +0.0` evaluates to true.

**Q5.** How do you write `wins` descending but `points` ascending?  
**Answer:** `Comparator.comparingInt(Player::wins).reversed().thenComparingLong(Player::points)`.

**Q6.** If you call `comparingInt(...).thenComparingLong(...).reversed()`, what gets reversed?  
**Answer:** The entire chained comparison, not just the `long` key.

**Q7.** `Integer age` can be null; can you use `comparingInt(Person::age)`?  
**Answer:** It may compile via unboxing, but it will throw NPE when comparing an element with a null age. Use `Comparator.comparing(Person::age, Comparator.nullsLast(Integer::compare))` or validate the data.

**Q8.** Why might `TreeSet<>(comparingInt(Person::age))` retain only one person even after adding two different people of the same age?  
**Answer:** Because TreeSet treats `compare(a,b)==0` as equivalent in ordering. Add an identifying tie-breaker to distinguish them if needed.

**Q9.** Does `stream.sorted(comparator)` modify the original List?  
**Answer:** No. It is a pipeline that yields a sorted result; `List.sort(comparator)` sorts the target list in place, if the list is modifiable.

**Q10.** Should a comparator make HTTP calls or mutate data each time a key is extracted?  
**Answer:** No. Sorting may invoke the extractor many times in an unpredictable schedule; use stable, pure, side-effect-free keys.

## 20. Takeaways

- **`comparingInt` / `comparingLong` / `comparingDouble`** create comparators for primitive `int` / `long` / `double` keys, ascending by default.
- They **avoid subtraction-based comparator bugs** on extreme integers; however, calculations **inside the extractor** must still stay within valid numeric bounds.
- `comparingLong` preserves exact integer ordering. `comparingDouble` follows `Double.compare` semantics, including NaN, infinities, and signed zero.
- `thenComparingInt`, `thenComparingLong`, and `thenComparingDouble` chain criteria to break ties. **The placement of `reversed()` determines which part of the chain is reversed**.
- `nullsFirst/nullsLast` must be placed at the proper layer: wrap the comparator for **null objects**; use a generic comparator for **null wrapper keys**.
- A comparator returning 0 has special significance in `TreeSet`/`TreeMap`: two distinct objects may be treated as the same key.
- Choose APIs based on **numeric types, ordering semantics, boundary data, and collection contracts**, not merely for shorter code.

### Current official Java API references

- [`Comparator` — `comparingInt`, `comparingLong`, `comparingDouble`, `thenComparingInt/Long/Double`, `reversed`, `nullsFirst/Last`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Comparator.html)
- [`ToIntFunction`, `ToLongFunction`, and `ToDoubleFunction`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/package-summary.html) — primitive key extractor interfaces.
- [`Double` — `compare`, NaN, and signed zero](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Double.html)
- [`Stream` — `sorted(Comparator)`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html) and [`List` — `sort(Comparator)`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html)
- [`TreeSet`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/TreeSet.html) and [`TreeMap`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/TreeMap.html) — comparator-based key equivalence semantics.
