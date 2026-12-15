# Optional.empty(), Optional.of(), and Optional.ofNullable() in Java

## Objectives

After this lesson, you will:

1. Understand clearly that Optional<T> represents the **presence or absence of a non-null value**.
2. Accurately distinguish the three ways to create an Optional: empty(), of(value), and ofNullable(value).
3. Predict behavior with null, empty strings, blank strings, 0, and false.
4. Choose the appropriate factory at the boundary of a method or API that may return no data.
5. Handle results using isEmpty, isPresent, map, filter, orElse, orElseGet, and orElseThrow without abusing get().
6. Avoid returning null from a method declared to return Optional<T>, generic type inference pitfalls, and reference-comparison mistakes.
7. Compile, run, and verify Java 17+ examples with concrete output.

**Version and Special Note:** Optional and these three factory methods have been available since Java 8 and **remain applicable** in modern Java. This lesson presents only APIs and usage patterns still supported today; methods added in Java 9, 10, 11, and 16 are explicitly noted where they appear.

## 1. What Is Optional?

Optional<T> in java.util is a container holding **at most one** value of type T. If a value is present, it must be **non-null**. If absent, the Optional is in the empty state.

~~~text
Optional<String>
  ├── present -> value "Java" (non-null)
  └── empty   -> contains no value
~~~

Optional is commonly useful for methods that **may fail to find a result**. For example, instead of returning null and forcing the caller to guess, a lookup method can return Optional<User>. The caller clearly sees the need to handle both present and empty cases.

The three situations below are different:

| Expression | State |
|---|---|
| Optional.empty() | Valid Optional object containing no value |
| Optional.of("Java") | Valid Optional object containing "Java" |
| Optional<String> variable = null | The **Optional variable itself** is null, violating design expectations |

A method declared to return Optional<T> **should always return an Optional object**, even when there is no data; never return null. If the Optional itself is null, calling map, isPresent, or orElse will still cause a NullPointerException.

## 2. Comparing the Three Factory Methods

| Factory | Parameter | When value is null | Intended usage |
|---|---|---|---|
| Optional.empty() | None | Takes no parameter | Known with certainty that there is no value |
| Optional.of(value) | Must be non-null | Throws NullPointerException | Asserts the value must exist |
| Optional.ofNullable(value) | May be null | Returns empty Optional | Safely turns a potentially null input into Optional |

General signatures of the three methods:

~~~java
static <T> Optional<T> empty()
static <T> Optional<T> of(T value)
static <T> Optional<T> ofNullable(T value)
~~~

These are **simplified API signatures**, not a complete program.

### 2.1. Optional.empty() — Explicitly Expressing No Result

~~~java
Optional<String> missingName = Optional.empty();
~~~

This is a **code snippet** requiring import java.util.Optional. missingName is a valid Optional object; isPresent() returns false and isEmpty() returns true on Java 11+.

Suitable use cases: a lookup with no match, an optional parameter not provided, or an algorithm determining there is no valid result.

**Do not confuse empty with an Optional containing null.** An Optional cannot be in a present(null) state. Optional.empty().get() throws NoSuchElementException; use orElse, orElseGet, or an empty-handling branch where appropriate.

### 2.2. Optional.of(value) — The Value Must Be Non-Null

~~~java
Optional<String> language = Optional.of("Java");
~~~

of(value) returns a present Optional if value is non-null. If value is null, it throws **NullPointerException immediately during the Optional creation call**.

~~~java
// ANTI-EXAMPLE: throws NullPointerException.
String input = null;
Optional<String> wrong = Optional.of(input);
~~~

That behavior is **intentional** when null is a contract violation: instead of hiding the bug, the program detects that the source passed a value breaking the "must exist" guarantee.

Conversely, if the source can **validly** return null — such as Map.get(key) for an absent key or a legacy API representing not-found with null — do not use of; use ofNullable.

### 2.3. Optional.ofNullable(value) — Converting Null into Empty

~~~java
String fromApi = null;
Optional<String> maybeLanguage = Optional.ofNullable(fromApi);
~~~

maybeLanguage is a **valid Optional.empty**, not a null reference. If fromApi is non-null, the result is present with that value. Logical model:

~~~text
ofNullable(null)    -> empty
ofNullable("Java")  -> present("Java")
ofNullable("")      -> present("")
ofNullable(0)       -> present(0)   [Integer]
ofNullable(false)   -> present(false) [Boolean]
~~~

This method is a convenient tool for **bringing potentially null data into an Optional-returning API**. However, it does not validate values, filter out blank strings, or convert 0/false to empty.

### Quick Selection Rule

If you already know **there is no value**: use empty(). If you are certain **there is a non-null value**: use of(value). If you hold a variable that **may legitimately be null**: use ofNullable(value).

Using ofNullable for "required" data just to suppress a NullPointerException can mask contract bugs; adhere to the method's actual policy.

## 3. Easily Confused Inputs

| Input value | Optional.of(value) | Optional.ofNullable(value) |
|---|---|---|
| "Java" | Present("Java") | Present("Java") |
| null | NullPointerException | Empty |
| "" | Present("") | Present("") |
| "   " | Present("   ") | Present("   ") |
| Integer.valueOf(0) | Present(0) | Present(0) |
| Boolean.FALSE | Present(false) | Present(false) |

**An empty string is still a value.** Both Optional.of("") and Optional.ofNullable("") are present because an empty string is a non-null object. If business rules require treating empty or whitespace-only strings as missing data, add a normalization step:

~~~java
// Snippet: raw is a potentially null String.
Optional<String> normalized = Optional.ofNullable(raw)
        .map(String::strip)
        .filter(s -> !s.isEmpty());
~~~

String.strip() has been available since Java 11. On pure Java 8, consider a normalization policy using APIs available in the project; understand the difference between trim and strip regarding Unicode, and do not swap them blindly if business logic requires Unicode handling.

If raw is null, map/filter do not run and the result is empty. If raw is "   ", strip returns "", and filter removes it. If raw is "  Java  ", the result is present("Java").

## 4. Complete Example 1 — Verifying the Three Ways to Create Optional

Create the file **OptionalFactoriesDemo.java**:

~~~java
import java.util.Optional;

public class OptionalFactoriesDemo {
    public static void main(String[] args) {
        Optional<String> absent = Optional.empty();
        Optional<String> present = Optional.of("Java");

        String fromExternalApi = null;
        Optional<String> nullable = Optional.ofNullable(fromExternalApi);

        Optional<String> emptyText = Optional.of("");
        Optional<String> blankText = Optional.ofNullable("   ");
        Optional<String> normalized = blankText
                .map(String::strip)
                .filter(s -> !s.isEmpty());

        System.out.println("empty.isEmpty=" + absent.isEmpty());
        System.out.println("of.value=" + present.orElseThrow());
        System.out.println("nullable.isPresent=" + nullable.isPresent());
        System.out.println("emptyText.isPresent=" + emptyText.isPresent());
        System.out.println("blankText.isPresent=" + blankText.isPresent());
        System.out.println("normalized.isEmpty=" + normalized.isEmpty());
        System.out.println("empty.equals(empty)="
                + absent.equals(Optional.empty()));

        try {
            Optional.of((String) null);
        } catch (NullPointerException expected) {
            System.out.println("of(null)=NullPointerException");
        }
    }
}
~~~

Compile and run commands on JDK 17+:

~~~text
javac --release 17 OptionalFactoriesDemo.java
java OptionalFactoriesDemo
~~~

Stdout:

~~~text
empty.isEmpty=true
of.value=Java
nullable.isPresent=false
emptyText.isPresent=true
blankText.isPresent=true
normalized.isEmpty=true
empty.equals(empty)=true
of(null)=NullPointerException
~~~

Each result has a clear meaning: absent is always empty; present yields "Java"; ofNullable(null) returns empty; empty strings and blank strings are both present **before** applying filter. The try/catch is only to demonstrate that of(null) throws an error; in applications, do not catch NPE as a substitute for ofNullable when null is a legitimate possibility.

## 5. Do Not Compare Empty by Identity

Optional is a **value-based class**. Empty Optionals are equal according to equals; present Optionals with equal contained values are also considered equal.

~~~java
// Snippet.
Optional<String> a = Optional.empty();
Optional<String> b = Optional.empty();

boolean equalInValue = a.equals(b); // true
~~~

**Do not use a == b** to infer the same empty state: the API **does not guarantee** that Optional.empty() always returns a singleton instance. When you only need to know absence, use isEmpty() (Java 11+) or !isPresent(). When you need to compare two Optionals by value, use equals().

Also do not use synchronized on an Optional or rely on an Optional's identityHashCode: it is a value-based class, and identity behavior may be incompatible with future Java releases.

## 6. Designing Methods That Return Optional

The practical goal is often to handle external APIs that may return null and provide a non-null return contract.

### 6.1. Key Not Found in a Map

~~~java
// Snippet: users is Map<Long, User>, id is Long.
Optional<User> found = Optional.ofNullable(users.get(id));
~~~

With a standard Map, get returns null if the key is not found (or if the key exists with a null value in a Map allowing null values). Therefore you must determine whether business logic needs to **distinguish those two situations**; if so, use containsKey or a different result type. Optional.ofNullable by itself merges both into empty.

### 6.2. Null Input and Null Output

You can use ofNullable at the input boundary, then flatMap to invoke the API further:

~~~java
// Snippet: users is Map<Long, User>.
Optional<User> result = Optional.ofNullable(id)
        .flatMap(key -> Optional.ofNullable(users.get(key)));
~~~

If id is null, flatMap does not invoke the lambda. This is useful with Map.of(...) because Map.of does not allow null keys. If id is valid but absent from the Map, get returns null and ofNullable produces empty.

### 6.3. Methods Can Explicitly Return Empty

~~~java
// Snippet: User and findUserOrNull are defined by the application.
Optional<User> lookup(long id) {
    if (id <= 0) {
        return Optional.empty();
    }
    return Optional.ofNullable(findUserOrNull(id));
}
~~~

If a branch already knows with certainty there is no result, empty() expresses intent better than ofNullable(null). If it is unknown whether a result from a source will be null or not, ofNullable is the appropriate choice.

**Distinguish "not found" from "system error".** Database timeouts, network failures, or business-rule violations do not naturally equate to Optional.empty. Using empty to hide every exception prevents the caller from knowing the system failed.

## 7. Complete Example 2 — Safe Lookup Methods

Create the file **OptionalLookupDemo.java**:

~~~java
import java.util.Map;
import java.util.Optional;

public class OptionalLookupDemo {
    record User(long id, String name) {}

    static Optional<User> findUser(Map<Long, User> users, Long id) {
        return Optional.ofNullable(id)
                .flatMap(key -> Optional.ofNullable(users.get(key)));
    }

    static Optional<String> normalizeDisplayName(String raw) {
        return Optional.ofNullable(raw)
                .map(String::strip)
                .filter(s -> !s.isBlank());
    }

    public static void main(String[] args) {
        Map<Long, User> users = Map.of(
                1L, new User(1L, "An"),
                2L, new User(2L, "Binh")
        );

        String found = findUser(users, 1L)
                .map(User::name)
                .orElse("not found");

        String missing = findUser(users, 99L)
                .map(User::name)
                .orElse("not found");

        boolean nullIdIsEmpty = findUser(users, null).isEmpty();

        String cleanName = normalizeDisplayName("  Mai  ")
                .orElse("anonymous");

        boolean blankIsEmpty =
                normalizeDisplayName("  \t  ").isEmpty();

        boolean nullNameIsEmpty =
                normalizeDisplayName(null).isEmpty();

        System.out.println("found=" + found);
        System.out.println("missing=" + missing);
        System.out.println("nullIdIsEmpty=" + nullIdIsEmpty);
        System.out.println("cleanName=" + cleanName);
        System.out.println("blankIsEmpty=" + blankIsEmpty);
        System.out.println("nullNameIsEmpty=" + nullNameIsEmpty);
    }
}
~~~

Run:

~~~text
javac --release 17 OptionalLookupDemo.java
java OptionalLookupDemo
~~~

Stdout:

~~~text
found=An
missing=not found
nullIdIsEmpty=true
cleanName=Mai
blankIsEmpty=true
nullNameIsEmpty=true
~~~

Here Map.of disallows null keys/values, while Map.get returns null when a key is absent. The findUser method never returns a null Optional reference. normalizeDisplayName converts null sources to empty; for blank strings, map(String::strip) and filter handle them according to **business rules**. isBlank() was added in Java 11.

**Do not use Optional.of(users.get(id))** if id might not exist: instead of representing a lookup with no result, of will throw NullPointerException.

## 8. Handling Optional After Creation: Do Not Call get() Blindly

Alongside factories, frequently used methods are:

| Method | When present | When empty | Minimum version |
|---|---|---|---|
| isPresent() | true | false | Java 8 |
| isEmpty() | false | true | Java 11 |
| ifPresent(action) | Runs action | Does nothing | Java 8 |
| ifPresentOrElse(action, emptyAction) | Runs action | Runs emptyAction | Java 9 |
| map(mapper) | Applies mapper, returns new Optional | Keeps empty | Java 8 |
| filter(predicate) | Keeps or discards value | Keeps empty | Java 8 |
| orElse(defaultValue) | Returns contained value | Returns defaultValue | Java 8 |
| orElseGet(supplier) | Returns contained value | Invokes supplier | Java 8 |
| orElseThrow(exceptionSupplier) | Returns contained value | Throws specified exception | Java 8 |
| orElseThrow() | Returns contained value | Throws NoSuchElementException | Java 10 |

Using get() when an Optional is empty throws NoSuchElementException. Current Java APIs consider orElseThrow() preferred over get() when logic requires a result. When absence is normal, choose a fallback or a meaningful empty-handling branch.

### orElse and orElseGet Differ in Fallback Evaluation Timing

In Java, method arguments are **evaluated before** the call runs. Therefore:

~~~java
// Snippet: expensiveFallback is a hypothetical method.
String a = Optional.of("admin").orElse(expensiveFallback());
String b = Optional.of("admin")
        .orElseGet(() -> expensiveFallback());
~~~

In statement a, expensiveFallback() is called even though the Optional is present and the result is still "admin". In statement b, the supplier is invoked only when the Optional is empty; when present, it does not run.

There is no need to replace every orElse with orElseGet: a literal like orElse("guest") is completely reasonable. Prefer orElseGet if the fallback consumes CPU, allocates unnecessary objects, performs I/O, or has side effects.

## 9. Complete Example 3 — Verifying Eager and Lazy Fallbacks

Create the file **OptionalFallbackDemo.java**:

~~~java
import java.util.Optional;

public class OptionalFallbackDemo {
    private static String expensiveFallback() {
        System.out.println("fallback evaluated");
        return "guest";
    }

    public static void main(String[] args) {
        Optional<String> present = Optional.of("admin");

        String eager = present.orElse(expensiveFallback());
        System.out.println("present.orElse=" + eager);

        String lazy = present.orElseGet(
                OptionalFallbackDemo::expensiveFallback);
        System.out.println("present.orElseGet=" + lazy);

        String fromEmpty = Optional.<String>empty()
                .orElseGet(OptionalFallbackDemo::expensiveFallback);
        System.out.println("empty.orElseGet=" + fromEmpty);

        try {
            Optional.<String>empty()
                    .orElseThrow(() ->
                            new IllegalArgumentException("missing"));
        } catch (IllegalArgumentException ex) {
            System.out.println("empty.orElseThrow=" + ex.getMessage());
        }
    }
}
~~~

Run:

~~~text
javac --release 17 OptionalFallbackDemo.java
java OptionalFallbackDemo
~~~

Stdout:

~~~text
fallback evaluated
present.orElse=admin
present.orElseGet=admin
fallback evaluated
empty.orElseGet=guest
empty.orElseThrow=missing
~~~

Look at the two occurrences of fallback evaluated: the first happens because the orElse argument is evaluated even when present; the second happens because the empty Optional causes orElseGet to execute the supplier. The orElseThrow(exceptionSupplier) branch creates an error with the message "missing" when there is no result.

## 10. Type Inference of Optional.empty() and ofNullable(null)

The three factories are **generic methods**. The compiler typically infers the type parameter T from the target type:

~~~java
// Valid snippets:
Optional<String> a = Optional.empty();
Optional<Long> b = Optional.empty();
Optional<String> c = Optional.ofNullable(null);
~~~

When using var without an explicit target type:

~~~java
var a = Optional.empty();
var b = Optional.ofNullable(null);
~~~

T is usually inferred as Object because there is no concrete value to suggest String. If you need Optional<String>, use a type witness:

~~~java
var name = Optional.<String>empty();
var anotherName = Optional.<String>ofNullable(null);
~~~

Or declare Optional<String> explicitly on the left-hand side. Do not unsafely cast Optional<Object> to Optional<String>; generic types in Java are invariant.

Optional.of(value) usually infers T from the type of value. If value is a String, the result has type Optional<String> in an appropriate context; if value is the literal null, of throws NullPointerException regardless of type inference.

## 11. map, flatMap, and stream Help Process Present/Empty States

### map: Mapper Returning Null Becomes Empty

Java's Optional.map(mapper) handles the mapper result semantically like Optional.ofNullable. If a value is present to map but the mapper returns null, the map result is Optional.empty().

~~~java
// Illustrative snippet; the result is empty.
Optional<String> result = Optional.of("Java")
        .map(text -> (String) null);
~~~

Do not think Optional.map creates an Optional containing null: Optional still has only two states, present(non-null) or empty.

### flatMap: Mapper Must Return a Valid Optional

When the transformation function already returns Optional<U>, flatMap avoids creating Optional<Optional<U>>. If a flatMap mapper **returns null instead of an Optional**, the operation can throw NullPointerException. Therefore a method returning Optional must not return null.

~~~java
// Snippet: lookupByKey(key) is an application method
// and always returns Optional<String>, which may be empty.
Optional<String> result = Optional.of("key")
        .flatMap(key -> lookupByKey(key));
~~~

### Optional.stream() (Java 9+)

Optional.stream() returns a one-element Stream if present, or an empty Stream if empty. It is useful for extracting values from a Stream<Optional<T>>:

~~~java
// Snippet: results is List<Optional<String>>.
List<String> values = results.stream()
        .flatMap(Optional::stream)
        .toList();
~~~

Stream.toList() has been available since Java 16 and returns an unmodifiable List. If you only need to filter out nulls in a List<String>, filter(Objects::nonNull) can be shorter and clearer; not every data operation needs to create an Optional.

## 12. Complete Example 4 — Combining Factories with a Stream Pipeline

Create the file **OptionalPipelineDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

public class OptionalPipelineDemo {
    static Optional<String> normalize(String raw) {
        return Optional.ofNullable(raw)
                .map(String::strip)
                .filter(s -> !s.isBlank());
    }

    public static void main(String[] args) {
        List<String> raw = new ArrayList<>();
        raw.add("  Alpha ");
        raw.add(null);
        raw.add("   ");
        raw.add("Beta");

        List<String> cleaned = raw.stream()
                .map(OptionalPipelineDemo::normalize)
                .flatMap(Optional::stream)
                .toList();

        System.out.println("raw.size=" + raw.size());
        System.out.println("cleaned=" + cleaned);
    }
}
~~~

Run:

~~~text
javac --release 17 OptionalPipelineDemo.java
java OptionalPipelineDemo
~~~

Stdout:

~~~text
raw.size=4
cleaned=[Alpha, Beta]
~~~

List.of(...) does not permit null elements, so the example intentionally creates an ArrayList to demonstrate a source containing null. normalize returns empty when encountering null or when the string normalizes to blank; flatMap(Optional::stream) retains only the present Optionals. This is an exercise in using Optional as a **normalization result**, not a requirement to wrap every element in Optional in every Stream.

## 13. Common Mistakes to Avoid

### Mistake 1 — Using Optional.of with an API That May Return Null

~~~java
// ANTI-EXAMPLE: repositoryFindById(id) may return null.
Optional<User> user = Optional.of(repositoryFindById(id));
~~~

If null is a valid not-found case, use ofNullable. If null is a contract violation, consider letting of detect the bug instead of hiding it. You must determine the **business meaning of null** before choosing a factory.

### Mistake 2 — An Optional Method Returning Null Itself

~~~java
// ANTI-EXAMPLE:
Optional<String> findName() {
    return null;
}
~~~

Return Optional.empty() when there is no result. Callers of the method must receive a valid Optional.

### Mistake 3 — Assuming an Empty String or 0 Is Empty

Optional.of("") and Optional.of(0) are both present. If you want to treat them as "missing", use filter/validation according to business requirements.

### Mistake 4 — Comparing Optionals with ==

There is no guarantee that Optional.empty() is a singleton. Use isEmpty/isPresent for state, and equals for content. This is a value-based class; avoid relying on identity or using an Optional instance as a lock.

### Mistake 5 — Calling get() Without Handling the Empty Case

Optional.empty().get() throws NoSuchElementException. Use orElse, orElseGet, orElseThrow, or conditional operations. Do not write isPresent()+get() everywhere as boilerplate when map/flatMap can express the intent directly.

### Mistake 6 — Overusing Optional in Fields, Parameters, and DTOs

According to Java's API Note, Optional is **primarily intended for return types** when representing the absence of a result. Do not replace every variable, field, parameter, entity attribute, or DTO property with Optional; serialization and framework mapping may require other representations. When a value is always required, use type T directly with appropriate validation.

### Mistake 7 — Wrapping an Existing Optional

If an API already returns Optional<User>, do not habitually call Optional.ofNullable(optional): that can produce an unnecessary Optional<Optional<User>>. If transformation is needed, call map/flatMap on the existing Optional.

### Mistake 8 — Hiding System Errors as Optional.empty

Do not convert exceptions from timeouts, lost DB connections, or data corruption into empty without an explicit business rule. "Not found" differs from "unable to perform lookup". Optional only expresses presence/absence of a value and does not provide full error details.

### Mistake 9 — Misunderstanding orElse as Lazy

orElse(expensive()) evaluates expensive() even when Optional is present. If the fallback should only be computed when empty, use orElseGet.

### Mistake 10 — Ignoring Version Differences

The three factories empty/of/ofNullable have all existed since Java 8. However, Optional.stream and ifPresentOrElse appeared in Java 9; zero-argument orElseThrow() in Java 10; Optional.isEmpty, String.strip, and String.isBlank in Java 11; Stream.toList in Java 16. The complete examples here require Java 17+, so all of them are valid. If writing specifically for Java 8, adjust newer APIs to match the version rather than copying examples verbatim and assuming every method existed in Java 8.

## 14. Practical Decision Table

| Situation | Recommended | Why |
|---|---|---|
| Known with certainty there is no result | Optional.empty() | Expresses absence directly |
| Value is guaranteed non-null | Optional.of(value) | Null contract violations are caught immediately |
| Source may legitimately return null | Optional.ofNullable(value) | Converts null to empty |
| Need to treat blank strings as missing | ofNullable(raw).map(...).filter(...) | Adds normalization policy |
| Have an Optional and want a constant default | orElse(default) | Clear, sufficient for cheap fallbacks |
| Need to compute an expensive default | orElseGet(supplier) | Lazy: runs only when empty |
| Having no result is an error | orElseThrow(...) | Expresses failure condition |
| Only transform value if present | map/flatMap | Avoids calling get manually |
| Receiving Optional from another API | Use directly | Avoids unnecessary nested Optionals |

## 15. Self-Check Knowledge Quiz

**Question 1.** How does Optional.of(null) differ from Optional.ofNullable(null)?

*Answer:* of(null) throws NullPointerException; ofNullable(null) returns a valid Optional.empty().

**Question 2.** Is Optional.of("") empty?

*Answer:* No. An empty string is a non-null String object, so the Optional is present.

**Question 3.** When does returning Optional.empty() express intent more clearly than ofNullable(null)?

*Answer:* When the algorithm **already knows for certain there is no result**. ofNullable fits when converting a source variable that might be null.

**Question 4.** Why should a method returning Optional<User> never return null?

*Answer:* Because the caller expects an Optional container on which present/empty handling methods can be invoked. A null reference breaks that contract.

**Question 5.** Is using a == Optional.empty() valid to check for empty?

*Answer:* No. There is no singleton identity guarantee; use isEmpty/isPresent.

**Question 6.** What type T does var x = Optional.ofNullable(null) infer if there is no context?

*Answer:* Typically Object. If String is needed, use Optional.<String>ofNullable(null) or the target type Optional<String>.

**Question 7.** When an Optional is already present, does orElse(expensive()) call expensive()?

*Answer:* Yes, because the argument expression is evaluated before the call. Only orElseGet(() -> expensive()) defers computing the fallback.

**Question 8.** Should empty be returned for every database error?

*Answer:* No. Empty expresses normal absence; connection/timeout errors need separate error handling.

## Maintained References

- Oracle Java SE 25 (LTS), Optional: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Optional.html
- Oracle Java SE 25 (LTS), Stream: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html
- Oracle Java SE 25 (LTS), Map: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html

**Key takeaway:** Optional.empty() means "no value", Optional.of(value) means "guaranteed non-null value", and Optional.ofNullable(value) means "value may be null, convert null to empty". Choose according to the data source contract, then handle empty intentionally where the Optional is consumed.
