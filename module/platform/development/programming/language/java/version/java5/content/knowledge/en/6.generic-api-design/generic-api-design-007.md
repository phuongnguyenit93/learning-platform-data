# Avoiding Wildcard Return Types That Hinder API Usability

## 1. The API Design Problem

Generics and wildcards were introduced in Java 5 to express safe type relationships at compile time. In modern Java, types such as `List<T>`, `Collection<? extends T>`, and `Comparator<? super T>` remain the foundation of Collections, Stream, and many libraries. However, **where a wildcard is placed directly impacts the caller's experience with the API**.

Compare two methods:

```java
List<Integer> getScores();
List<? extends Number> getScoresAsNumbers();
```

With the first method, users know precisely that every element is an `Integer`. With the second method, users know only that the list has **an unspecified element type that is `Number` or a subtype of `Number`**. That information is enough to read values as `Number`, yet not enough to add an arbitrary `Number` or assign the result to `List<Number>`.

**Design principle:** Avoid using wildcards in return types **when the API can provide a more concrete and clearer type**. Wildcards are usually helpful in **input parameters** to accept a wider range of arguments, whereas in a return type they force every caller to deal with an unknown type. This is an API design guideline, not a language prohibition.

After this lesson, you should be able to distinguish the effects of `?`, `? extends T`, and `? super T` in return types; choose among `List<T>`, concrete return types, generic methods, and wildcards; and recognize cases where wildcards in return types remain justified.

## 2. A Return Type Is a Contract for the Caller

When exposing a method, you are promising API users:

- Under what type can they **read** values?
- To which other APIs can they **pass the result**?
- If the object allows mutation, what kinds of elements can they **add**?
- Does the result preserve a known element type or an **unknown** one?

Example:

```java
List<String> names = service.names();
String first = names.get(0);
```

If `names()` returns `List<String>`, the element type is clearly published. If it returns `List<?>`, `get(0)` returns a value assignable safely only to `Object`:

```java
List<?> names = service.names();
Object first = names.get(0);

// String text = names.get(0); // Lỗi biên dịch.
```

The fact that elements are `String` may still hold inside the implementation, yet it is **no longer part of the type contract** callers may rely on.

### 2.1. Quick Comparison of Usability

| Return Type | Elements Read As | Type-Checked Non-`null` Elements That Can Be Added | Directly Assignable to `List<Number>`? |
| --- | --- | --- | --- |
| `List<Integer>` | `Integer` | `Integer` | No |
| `List<Number>` | `Number` | `Number` and its subtypes | Yes |
| `List<?>` | `Object` | None guaranteed safe | No |
| `List<? extends Number>` | `Number` | None guaranteed safe | No |
| `List<? super Integer>` | `Object` | `Integer` | No |

Note: a **type-valid** `add(...)` call is not guaranteed to succeed at runtime. A `List<Number>` may be an unmodifiable list; in that case `add` can still throw `UnsupportedOperationException` at runtime. Element type and object mutability are two separate contracts.

## 3. The Hardest-to-Use Case: Returning `List<?>`

Suppose a data store always contains names as `String`, yet the API declares:

```java
import java.util.Arrays;
import java.util.List;

final class NameService {
    List<?> names() {
        return Arrays.asList("An", "Bình");
    }
}
```

Calling code:

```java
NameService service = new NameService();
List<?> result = service.names();

Object first = result.get(0); // Hợp lệ.

// List<String> names = service.names(); // Lỗi biên dịch.
// String name = result.get(0);          // Lỗi biên dịch.
// result.add("Chi");                    // Lỗi biên dịch.
```

The problem does not lie in the actual data: the elements truly are strings. The problem is that **the API reveals only that elements belong to some unknown reference type**. Every caller wanting to use them as `String` would have to recover type information or write `Object`-handling code.

If the service can commit to always returning string names, publish the accurate contract:

```java
final class NameService {
    List<String> names() {
        return List.of("An", "Bình");
    }
}
```

`List.of` was introduced in Java 9 and creates an unmodifiable list. In Java 8, `Collections.unmodifiableList(...)` or `Collections.singletonList(...)` can be used depending on the case. The choice of data structure does not change the core lesson: the `List<String>` return type tells callers the exact element type.

### When `List<?>` Actually Makes Sense

If a utility merely handles collections of **unspecified** element type and explicitly operates independently of the element type, `List<?>` can be an honest promise:

```java
static int countElements(List<?> values) {
    return values.size();
}
```

Here `List<?>` is an **input parameter**: the counting function accepts `List<String>`, `List<Integer>`, or any list. That is where wildcards typically shine. An API **returning** `List<?>` remains valid if the element type genuinely cannot or should not be exposed, provided callers accept knowing only `Object` when reading.

## 4. Returning `List<? extends Number>`: Easy to Read, Hard to Write

Suppose a score source may be implemented using `List<Integer>` or `List<Double>`:

```java
import java.util.List;

interface ScoreSource {
    List<? extends Number> scores();
}
```

Calling code can read:

```java
ScoreSource source = () -> List.of(1, 2, 3);
List<? extends Number> scores = source.scores();

Number first = scores.get(0);
double value = first.doubleValue();
```

Yet callers do not know the exact element type behind the wildcard:

```java
// scores.add(Integer.valueOf(10)); // Lỗi biên dịch.
// scores.add(Double.valueOf(8.5)); // Lỗi biên dịch.
// List<Number> copy = scores;       // Lỗi biên dịch.
```

Reason: a `List<? extends Number>` might actually be a `List<Integer>`. Allowing `Double` to be added would break that list's type contract. Likewise, if it is actually a `List<Double>`, `Integer` cannot be added. **An element read out is guaranteed to be `Number`, whereas an element put in must match an unknown subtype.**

### 4.1. Errors Propagate to Other API Calls

Suppose a method accepts strictly `List<Number>`:

```java
static void processNumbers(List<Number> values) {
    for (Number value : values) {
        System.out.println(value.doubleValue());
    }
}

List<? extends Number> scores = source.scores();

// processNumbers(scores); // Lỗi: List<? extends Number> không là List<Number>.
```

One workaround **at the call site** is creating a copy with a known element type:

```java
List<Number> ownedCopy = new ArrayList<>(scores);
processNumbers(ownedCopy);
ownedCopy.add(9.5); // Có thể thêm vì đây là ArrayList<Number> riêng.
```

The snippet requires `import java.util.ArrayList;`. Copying incurs time/memory cost proportional to the number of elements. If many callers have to copy or cast just to consume the result, the API signature should be reconsidered.

### 4.2. Fixing the Input Parameter Side When Appropriate

If `processNumbers` is **read-only**, that method's own contract can be more flexible:

```java
static void processNumbers(List<? extends Number> values) {
    for (Number value : values) {
        System.out.println(value.doubleValue());
    }
}
```

Now it accepts `List<Number>`, `List<Integer>`, `List<Double>`, as well as `List<? extends Number>`. A wildcard on an **input parameter** is very helpful because it widens what can be passed in without making a function's return type ambiguous.

If the method needs to add new `Number`s, you cannot simply change the input signature to `? extends Number` and still add freely; actual read/write needs determine the appropriate signature.

## 5. Returning `List<? super Integer>`: Writable, Yet Reads Guarantee Only `Object`

A lower-bounded wildcard is useful when a method accepts a **destination to add data into**:

```java
static void addId(List<? super Integer> target, Integer id) {
    target.add(id);
}
```

However, placing this wildcard in a return type forces callers to live with less specific information about elements read back:

```java
static List<? super Integer> destination() {
    return new ArrayList<Number>();
}

List<? super Integer> result = destination();
result.add(7);            // Hợp lệ: boxing thành Integer.
Object item = result.get(0); // Chỉ chắc chắn Object.

// Integer id = result.get(0); // Lỗi biên dịch.
// Number n = result.get(0);   // Lỗi biên dịch.
```

`? super Integer` can represent `Integer`, `Number`, or `Object`. An `Object` list might already contain strings and other objects, so not every read element can be assumed numeric.

If the method actually returns a list of `Number`, `List<Number>` usually states the contract more clearly; if it returns a list of `Integer`, use `List<Integer>`. Putting `? super Integer` in a return type should be done only when being able to accept `Integer` without knowing the exact element type is **an intentional part of the contract**.

## 6. PECS Is Most Useful in the Direction Data Flows Into an API

**PECS** stands for *Producer Extends, Consumer Super*:

- `? extends T` when the parameter is a **source** from which the method needs to read values as `T`.
- `? super T` when the parameter is a **destination** into which the method needs to add `T` values.
- `?` when the method only cares about operations independent of element type.

Example of an API accepting multiple kinds of input lists while still having a precise return type:

```java
import java.util.Collection;
import java.util.List;

static double sum(Collection<? extends Number> values) {
    double result = 0;
    for (Number value : values) {
        result += value.doubleValue();
    }
    return result;
}

static <T> List<T> copyToList(Collection<? extends T> source) {
    return List.copyOf(source);
}
```

`sum` has a flexible input and returns a clear `double`. `copyToList` has a flexible input, while **its result type `List<T>` is bound to the method's type parameter `T`**; callers can choose the expected target type context:

```java
List<Integer> ids = List.of(1, 2, 3);
List<Number> numbers = copyToList(ids);
```

`List.copyOf` (Java 10+) returns an unmodifiable list that disallows `null` elements. When needing Java 8 support, you can construct `new ArrayList<T>(source)` and wrap it with `Collections.unmodifiableList(...)`. Both approaches allow expressing the result with a named type rather than forcing callers to deal with unnecessary wildcards.

## 7. When the Element Type Is Known, Return That Exact Type

A service storing identifiers as `Integer` can publish:

```java
final class IdRepository {
    private final List<Integer> ids = new ArrayList<>();

    List<Integer> ids() {
        return List.copyOf(ids);
    }
}
```

The `List<Integer>` return type lets callers write:

```java
List<Integer> ids = repository.ids();
Integer first = ids.get(0);
```

No `?`, `? extends Integer`, or cast is needed. Both `List<Integer>` and `List<? extends Integer>` allow reading as `Integer`, yet a wildcard return type needlessly restricts interoperability with APIs expecting `List<Integer>`.

**Do not use wildcards merely to "preserve future flexibility" when the contract already fixes the element type.** If business requirements later genuinely shift from integer IDs to multiple numeric types, that is a contract change requiring separate review; simply putting a wildcard in upfront cannot guarantee all existing callers will remain valid.

## 8. When Exposing a Supertype, Return `List<Number>` Safely

When internal data is `List<Integer>` yet the public contract is "a list of numbers", careful thought is required. The following is **invalid** due to generic invariance:

```java
List<Integer> internal = List.of(8, 9, 10);

// List<Number> exposed = internal; // Lỗi biên dịch.
```

Instead, if creating an independent copy is acceptable:

```java
List<Number> exposed = new ArrayList<>(internal);
```

Every `Integer` is a `Number`, so `ArrayList`'s constructor can read them from a `Collection<? extends Number>` to build an `ArrayList<Number>`. Here a wildcard is used **in the constructor's input parameter** to produce a result with a concrete type.

In Java 10+, an unmodifiable snapshot can be chosen:

```java
List<Number> exposed = List.copyOf(internal);
Number first = exposed.get(0); // Hợp lệ.

// exposed.add(11.5);
// Dòng này biên dịch, nhưng List.copyOf không cho phép sửa dữ liệu.
```

`List.copyOf` has a general signature equivalent to `<E> List<E> copyOf(Collection<? extends E> coll)`; the target context `List<Number>` lets the compiler infer `E` as `Number`. The new list has a clear `Number` element-type contract; modifiability is governed separately by `List.copyOf`.

### 8.1. Do Not Promise Write Capability the Implementation Does Not Provide

`List<Number>` lets `result.add(12)` compile, yet a list created by `List.copyOf` throws `UnsupportedOperationException` on mutating calls. Therefore API documentation must clearly state that **the result is unmodifiable**.

Javadoc example:

```java
/**
 * Trả về bản chụp điểm số dưới dạng Number.
 *
 * @return danh sách không thể chỉnh sửa, không chứa null;
 *         các thay đổi về sau ở kho dữ liệu không ảnh hưởng kết quả này
 */
List<Number> numericScores() {
    return List.copyOf(storedIntegerScores);
}
```

In the snippet above, `storedIntegerScores` is assumed to be an initialized `List<Integer>` field. Do not change the return type to `List<? extends Number>` merely to stop users from calling `add`: that expresses **hiding the element type**, not creating an immutable collection. Create an unmodifiable list and document the runtime contract accurately.

### 8.2. Consider Cost and Consistency

Copying incurs a cost proportional to data size. If the result is very large, changes frequently, or should not be materialized, evaluate other API shapes such as a traversal/reader method, a read-only view with an explicit contract, or `Stream<Number>` if callers need stream processing.

A `Stream` is not a collection: it can typically be consumed only once and has distinct processing characteristics. Choose the result kind according to business needs, not merely to eliminate wildcard syntax.

## 9. If the Type Relationship Comes from Parameters, Use a Generic Method with `<T>`

A `List<T>` return type is very useful when `T` has a **real relationship with input data**:

```java
import java.util.Collections;
import java.util.List;

public class TypedFactory {
    static <T> List<T> repeat(T value, int count) {
        return Collections.nCopies(count, value);
    }

    public static void main(String[] args) {
        List<String> words = repeat("Java", 3);
        List<Integer> numbers = repeat(7, 2);

        System.out.println(words);   // [Java, Java, Java]
        System.out.println(numbers); // [7, 7]
    }
}
```

In `repeat`, `T` is inferred from the `value` argument. Callers receive `List<String>` or `List<Integer>` with an exact contract. `Collections.nCopies` returns an unmodifiable list of `count` slots referencing the same value; for negative `count` it throws `IllegalArgumentException`.

### 9.1. Avoid Fake Generic Methods When `T` Is Unguaranteed

Look at a **flawed design** example:

```java
// VÍ DỤ PHẢN DIỆN: không nên dùng trong ứng dụng.
@SuppressWarnings("unchecked")
static <T> T unsafeFirst() {
    return (T) Integer.valueOf(42);
}

String name = unsafeFirst(); // Biên dịch, nhưng gây ClassCastException.
```

Just because a method declares `<T> T` does not mean it actually produces whatever `T` the caller wants. Here, the object is always an `Integer`; fake generics and an unchecked cast push the error from compile time to runtime.

To be safe, there must be a **genuine source of information about `T`**: an input argument of type `T`, a callback/factory producing `T`, a `Class<T>` used to check/cast types, or a contract provably returning `T`. There are safe special cases such as `Collections.emptyList()` because an empty list holds no wrongly typed elements; not every generic method using `T` only in its return type should be dismissed as wrong.

### 9.2. When the Caller Picks the Type, Validate the Data

`Class<T>` can represent a concrete type requested by the caller:

```java
static <T> List<T> ofType(List<?> values, Class<T> type) {
    List<T> result = new ArrayList<>();
    for (Object value : values) {
        if (type.isInstance(value)) {
            result.add(type.cast(value));
        }
    }
    return List.copyOf(result);
}

List<?> mixed = List.of("An", 10, "Bình");
List<String> names = ofType(mixed, String.class);   // [An, Bình]
List<Integer> ids = ofType(mixed, Integer.class);   // [10]
```

`type.isInstance` and `type.cast` uphold the type contract according to the `Class<T>` argument. The result has a clear `List<T>` type; users do not have to guess or cast from `List<?>`. The example uses Java 10+ (`List.copyOf`) and skips elements not matching the requested type, matching the name `ofType`.

## 10. Do Not Work Around It with Raw Types or Unchecked Casts

If an API returns `List<?>` and a caller writes:

```java
List<?> unknown = service.names();

// Không nên:
@SuppressWarnings("unchecked")
List<String> names = (List<String>) unknown;
```

Such a cast cannot prove that the actual elements are `String`. Generics operate mainly via **type erasure**; at runtime, casting to `List<String>` does not inspect individual elements. If the list actually contains an `Integer`, the first read treated as `String` can throw `ClassCastException`.

Likewise, raw `List` discards most type checks and produces unchecked warnings. The flaw lies in the API contract and should be fixed at the declaration site, or data should be intentionally validated before converting types.

If you need to turn a list of numbers into `List<Number>` given only `List<? extends Number>`, creating a **typed copy** as follows is safer than casting:

```java
List<? extends Number> source = List.of(1, 2, 3);
List<Number> numbers = new ArrayList<>(source);
```

The copy constructor reads every element as `Number`; it makes no claim that the original source list was `List<Number>`.

## 11. Wildcards in Return Types Still Have Legitimate Cases

The advice "avoid wildcards in return types" is **not an absolute ban**. There are APIs whose result is inherently "some unknown subtype".

### 11.1. Returning a Runtime Class from a Subtype Family

```java
static Class<? extends Number> numericType(boolean integerMode) {
    return integerMode ? Integer.class : Double.class;
}

Class<? extends Number> type = numericType(true);
System.out.println(type.getSimpleName()); // Integer
```

Here, `Class<? extends Number>` states accurately what the API knows: the result is a `Class` object describing `Number` or a subclass, without committing to one fixed class across all calls. The wildcard expresses **a real subtype relationship that must be exposed**, rather than hiding a fixed element type.

### 11.2. An Interface with Multiple Implementations Using Different Element Types

```java
interface NumericFeed {
    List<? extends Number> values();
}

final class IntegerFeed implements NumericFeed {
    @Override
    public List<Integer> values() {
        return List.of(1, 2, 3);
    }
}

final class DoubleFeed implements NumericFeed {
    @Override
    public List<Double> values() {
        return List.of(1.5, 2.5);
    }
}
```

The `NumericFeed` interface allows implementations to return lists with different element types while all remain readable as `Number`. Users holding a `NumericFeed` reference will handle `List<? extends Number>`.

If preserving the **exact element type** is important, consider moving this relationship onto the interface itself:

```java
interface TypedFeed<T extends Number> {
    List<T> values();
}

final class IntFeed implements TypedFeed<Integer> {
    @Override
    public List<Integer> values() {
        return List.of(1, 2, 3);
    }
}

TypedFeed<Integer> feed = new IntFeed();
List<Integer> integers = feed.values();
```

`TypedFeed<T>` lets concrete callers know `T`, while `NumericFeed` allows working across multiple implementations without declaring a type parameter on the interface. **There is no single right answer for every situation**: choose based on whether callers need to preserve the element type or only read uniformly as `Number`.

### 11.3. When a Wildcard Truly Belongs to the Data Model

An API reflecting data with an unknown element type from a plugin or registry may legitimately return `List<?>`; an API returning a runtime class may use `Class<? extends Base>`. In such cases, the wildcard communicates the system's genuine knowledge boundary.

Necessary conditions:

1. A concrete type cannot be promised while still describing the data truthfully.
2. Operations designed for callers genuinely fit within the wildcard's limits.
3. Javadoc explains that the type may vary and what callers are permitted to do with the result.

When every caller expects `List<String>`, returning `List<?>` merely because the implementation might change someday is usually a sign of an overly weak contract.

## 12. Common Mistakes When Publishing Return Types

| Signature or Behavior | Impact at Call Site | Improvement |
| --- | --- | --- |
| `List<?> names()` even though data is always strings | Reads safely only as `Object`, cannot assign to `List<String>`. | `List<String> names()`. |
| `List<? extends Number> scores()` even though the API commits to `Integer` | Cannot add elements, cannot assign to `List<Integer>`. | `List<Integer> scores()`. |
| `List<? extends Number> scores()` when callers need `List<Number>` | Callers must copy or alter receiving API signatures. | If suitable, publish `List<Number>` from a typed copy. |
| `List<? super Integer> ids()` even though the list is really `List<Integer>` | Callers read safely only as `Object`. | `List<Integer> ids()`. |
| `<T> List<T> values()` with no guarantee of `T` | Prone to unchecked casts and runtime errors. | Tie `T` to a parameter, type token, or verified factory. |
| Returning `List<Number>` containing data from `List<Integer>` via cast | Violates generic invariance. | Typed copy via `new ArrayList<>(source)` or `List.copyOf(source)`. |
| Using `List<? extends T>` to represent an unmodifiable result | Wildcard restricts adds yet does not guarantee an immutable collection. | Create an unmodifiable list and document it clearly. |
| Removing wildcards everywhere, including read-only parameters | Reduces ability to accept `List<Subtype>`. | Keep intentional wildcards on source/destination parameters per PECS. |

## 13. Comprehensive Example: Fixing an API That Causes Trouble for Callers

The Java 10+ program below illustrates both wildcard return values and clear typed-return designs, while keeping wildcards on parameters when accepting multiple numeric types.

```java
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;

public class ReturnWildcardDemo {
    static final class ScoreService {
        private final List<Integer> stored = List.of(8, 9, 10);

        // Phiên bản quá yếu nếu caller thực sự cần kiểu Integer.
        List<? extends Number> wildcardScores() {
            return stored;
        }

        // Hợp đồng chính xác với dữ liệu thực tế.
        List<Integer> integerScores() {
            return List.copyOf(stored);
        }

        // Công khai Number một cách có kiểm tra kiểu, bằng bản sao.
        List<Number> numericScores() {
            return List.copyOf(stored);
        }
    }

    // Wildcard ở đầu vào: chấp nhận List<Integer>, List<Double>, List<Number>.
    static double average(Collection<? extends Number> values) {
        if (values.isEmpty()) {
            throw new IllegalArgumentException("Danh sách rỗng");
        }
        double total = 0;
        for (Number value : values) {
            total += value.doubleValue();
        }
        return total / values.size();
    }

    // T liên kết đầu vào với kết quả, không yêu cầu caller cast.
    static <T> List<T> duplicate(T value) {
        return List.of(value, value);
    }

    public static void main(String[] args) {
        ScoreService service = new ScoreService();

        List<? extends Number> limited = service.wildcardScores();
        Number first = limited.get(0);
        // limited.add(11); // Lỗi biên dịch.

        List<Integer> precise = service.integerScores();
        Integer score = precise.get(0);

        List<Number> publicNumbers = service.numericScores();
        double mean = average(publicNumbers);

        // Người gọi có thể tự copy wildcard nếu API chưa thay đổi.
        List<Number> localCopy = new ArrayList<>(limited);
        localCopy.add(11.5);

        List<String> labels = duplicate("OK");

        System.out.println(first);         // 8
        System.out.println(score);         // 8
        System.out.println(mean);          // 9.0
        System.out.println(localCopy);     // [8, 9, 10, 11.5]
        System.out.println(labels);        // [OK, OK]
    }
}
```

Save as `ReturnWildcardDemo.java` and run:

```bash
javac ReturnWildcardDemo.java
java ReturnWildcardDemo
```

Contract analysis:

- `wildcardScores()` promises elements are an unknown subtype of `Number`, even though `Integer` is stored internally. Callers are unnecessarily restricted if they actually need a list of `Integer` values.
- `integerScores()` returns `List<Integer>`, preserving exact type information and publishing an unmodifiable snapshot.
- `numericScores()` returns `List<Number>`, fitting when the service intentionally exposes general numeric operations; `List.copyOf` provides an unmodifiable snapshot and a clear target type.
- `average(...)` uses `Collection<? extends Number>` on **input** to handle any compatible numeric source.
- `duplicate(...)` uses `<T>` to preserve the type link between argument and result.

`List.copyOf` excludes `null` by contract (throwing `NullPointerException` if the source has a null element). In systems that may contain `null`, design how data is handled before copying rather than assuming all collection factories share the same null policy.

## 14. Process for Selecting a Signature Before Publishing an API

When preparing to write a method returning a generic type, answer in order:

1. **Does the API know the element type for sure?** If it knows specifically `String`, `Integer`, or a domain type, return `List<String>`, `List<Integer>`, or `List<MyType>` respectively.
2. **Do callers need to operate under a supertype?** If the contract permits any `Number` value, consider `List<Number>` and a typed copy to do so safely.
3. **Is the result type determined by an input?** If so, use a generic method `<T>` tying the type to a `T` parameter, `Class<T>`, or a verified source.
4. **Does a wildcard describe genuine uncertainty?** If only a subtype of `Base` is known, `Class<? extends Base>` or `List<? extends Base>` may be right. Evaluate the impact on each caller.
5. **Do callers need to mutate the collection?** Specify and document mutability clearly; do not use wildcards as an "immutability flag".
6. **If callers have to cast, copy, or write helpers in many places, can the API be simplified?** Prefer fixing the contract where the issue originates.
7. **Have you tried calling the API in real code?** Write examples with assignment, `get`, `add`, and passing the result into another method to observe compile-time constraints.

### A Tiny Example Check

```java
List<? extends Number> fromApi = service.wildcardScores();

Number n = fromApi.get(0);            // Hợp lệ.
// List<Number> a = fromApi;          // Không hợp lệ.
// fromApi.add(Integer.valueOf(1));  // Không hợp lệ.

List<Number> copy = new ArrayList<>(fromApi); // Hợp lệ.
copy.add(1);                                 // Hợp lệ.
```

If an API expects callers to perform assignments or additions like the above frequently, examine whether the wildcard is truly necessary in the return value.

## 15. Self-Practice Questions

**Question 1.** A service always returns a set of usernames as `String`. Should it choose `List<?>` or `List<String>`? Why?

**Answer:** `List<String>`, because the element type is a known part of the contract; `List<?>` forces callers to read as `Object` and loses interoperability with APIs accepting `List<String>`.

**Question 2.** Why does `List<? extends Number>` allow reading `Number` yet disallow adding an arbitrary `Integer`?

**Answer:** The actual element type could be `Double` or another subtype of `Number`. Reading as `Number` is safe in all cases, while adding an `Integer` is not guaranteed to match the actual type.

**Question 3.** An API exposes `List<? super Integer>`. Can callers write `Integer`? Can they assign a read element directly to `Integer`?

**Answer:** They can add `Integer` at the type-checking level, yet can read safely only as `Object`. Whether adding succeeds at runtime still depends on whether the collection supports modification.

**Question 4.** Internal data is `List<Integer>`, yet the API wants to return a read-only snapshot `List<Number>`. Which snippet is valid in Java 10+?

```java
List<Number> snapshot = List.copyOf(integers);
```

**Explanation:** `List.copyOf` accepts `Collection<? extends E>`, letting `E` be inferred as `Number` from the target type. The result is unmodifiable and contains no `null`.

**Question 5.** Why can `static <T> List<T> loadAll()` be a dangerous design smell if internal data is always `List<String>`?

**Answer:** Callers can request `List<Integer>` even though the data holds only strings. If the implementation uses an unchecked cast to satisfy the signature, errors may surface when reading data at runtime. There must be a genuine type relationship or data verification; do not invent `T` just to avoid wildcards.

**Question 6.** Is `Class<? extends Number> numberType()` necessarily poor design?

**Answer:** No. When a service only knows it is returning some subclass of `Number`, the wildcard expresses an accurate contract; problems arise only when a wildcard hides type information that is already known and needed by callers.

## Takeaways

1. Wildcards in return types often **push type uncertainty onto callers**. Do not put them into an API merely to look "flexible".
2. `List<?>` only lets you safely read `Object`; `List<? extends T>` lets you read `T` without safely adding non-`null` elements; `List<? super T>` lets you add `T` while reads safely yield only `Object`.
3. **Prefer concrete return types** `List<String>`, `List<Integer>`, `List<Number>` when the data contract allows.
4. Use **`<T>` with a real type relationship** when the result type depends on parameters or is verified by a type token; avoid fake generics and unchecked casts.
5. Wildcards are especially useful on **inputs** per PECS. When an unmodifiable result is wanted, use an appropriate structure such as `List.copyOf` and clearly document the runtime contract.
6. Wildcards in return types remain justified if they express a genuinely unknown subtype, such as `Class<? extends Number>` or an interface whose implementations expose differing subtypes.

### References

- [Oracle Java Tutorials — Guidelines for Wildcard Use](https://docs.oracle.com/javase/tutorial/java/generics/wildcardGuidelines.html)
- [Oracle Java Tutorials — Upper Bounded Wildcards](https://docs.oracle.com/javase/tutorial/java/generics/upperBounded.html)
- [Oracle Java Tutorials — Lower Bounded Wildcards](https://docs.oracle.com/javase/tutorial/java/generics/lowerBounded.html)
- [Java Language Specification — Wildcards and Parameterized Types, Section 4.5](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.5)
- [Java SE API — List and List.copyOf](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html)
- [Java SE API — Collections](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html)
