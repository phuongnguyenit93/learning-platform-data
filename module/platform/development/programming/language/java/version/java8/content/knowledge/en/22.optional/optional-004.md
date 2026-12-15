# Optional: map, flatMap, and filter in Java

## 1. Lesson Objectives

`Optional<T>` is a type in `java.util` representing **a value of type T that may or may not be present**, instead of forcing every call site to handle a return value that could be `null`. The three methods `map`, `flatMap`, and `filter` transform or select values **without repeatedly calling `isPresent()` followed by `get()`**.

Mental model to remember:

- **`map`:** If a value is present, **transform the value** into another value; if empty, remain empty. The transformation function returns `U` or `null`.
- **`flatMap`:** If a value is present, call a function that **already returns `Optional<U>`** and keep a single `Optional` layer; if empty, remain empty.
- **`filter`:** If a value is present, **test a condition**; keep the original value when true, turn into empty when false.

Example user data processing flow:

```text
Optional<Account>
      |
      | flatMap(Account::profile)     // Account -> Optional<Profile>
      v
Optional<Profile>
      |
      | map(Profile::email)           // Profile -> String
      v
Optional<String>
      |
      | map(String::trim)             // String -> String
      | filter(s -> !s.isBlank())     // keep non-blank email
      v
Optional<String>
      |
      | orElse("not available")       // resolve missing-data branch
      v
String
```

`Optional` and these three methods have been available since Java 8 and remain supported APIs in modern Java. Examples using `String.isBlank()` or `Optional.stream()` explicitly state their version requirements; complete runnable programs in this lesson prefer JDK 17 or newer.

> **Principle:** Use `map` for a function returning a **regular value**; use `flatMap` for a function returning an **Optional**; use `filter` for a **boolean predicate** deciding whether to keep or discard the value.

## 2. Recap: Present and Empty Optional

`Optional<T>` has only two observable states:

1. **Present:** contains exactly one non-`null` value.
2. **Empty:** contains no value.

Common creation patterns:

```java
// Illustrative snippet, import java.util.Optional.
Optional<String> present = Optional.of("Java");
Optional<String> empty = Optional.empty();

String possiblyNull = null;
Optional<String> safe = Optional.ofNullable(possiblyNull);
```

- `Optional.of(value)` requires `value != null`; passing `null` causes `NullPointerException`.
- `Optional.ofNullable(value)` creates `Optional.empty()` if `value == null`.
- `Optional.empty()` creates an Optional with no value.
- **The Optional variable itself should never be null**. For example, `Optional<String> result = null` defeats the purpose of the API and exposes calls like `map`/`flatMap`/`filter` to `NullPointerException`.

`Optional` is designed primarily for **method return values** when absence is a valid outcome. Do not treat it as a multi-element collection or an exception-catching mechanism. It does not perform asynchronous queries, does not run multithreaded on its own, and does not automatically make an unsafe transformation safe.

## 3. Comparison Table of map, flatMap, and filter

| Method | Function passed in | When Optional has a value | When Optional is empty | Return type |
| --- | --- | --- | --- | --- |
| `map` | `Function<T,U>` | Invokes function, wraps non-null result in Optional; null result becomes empty | Does not invoke function, returns empty Optional | `Optional<U>` |
| `flatMap` | `Function<T,Optional<U>>` | Invokes function and returns **the Optional produced by the function** | Does not invoke function, returns empty Optional | `Optional<U>` |
| `filter` | `Predicate<T>` | Keeps value if condition is true, empty if false | Does not invoke predicate, returns empty Optional | `Optional<T>` |

Current API signatures, written generically for study:

```java
<U> Optional<U> map(Function<? super T, ? extends U> mapper);

<U> Optional<U> flatMap(
    Function<? super T, ? extends Optional<? extends U>> mapper
);

Optional<T> filter(Predicate<? super T> predicate);
```

These are **signature excerpts from the API interface**, not three standalone methods you can paste into an independent Java program. The `Function` and `Predicate` types reside in `java.util.function`.

The difference **does not lie in map handling one element while flatMap handles multiple elements**. That explanation applies to `Stream.flatMap`, whereas for **`Optional.flatMap`**, what matters is that **the function returns another Optional** and the call eliminates the extra Optional wrapper layer.

## 4. map: Transforming the Value Inside an Optional

### 4.1. Definition

`Optional.map(mapper)` checks the state of the Optional:

- If **present**, applies `mapper` to the value `T` and returns `Optional<U>`. If the mapper returns `null`, the result is `Optional.empty()`, equivalent to wrapping the mapper result with `Optional.ofNullable`.
- If **empty**, does not run the mapper and returns an empty Optional.

Example:

```java
// Illustrative code.
Optional<String> name = Optional.of("  java  ");

Optional<String> normalized = name
    .map(String::trim)
    .map(String::toUpperCase);

// normalized is Optional[JAVA].
```

With `String::trim`, both the input and return types are `String`. However, `map` can also **change the type**:

```java
// Illustrative code.
Optional<Integer> length = Optional.of("Java")
    .map(String::length);

// length contains the number 4 (Optional<Integer>).
```

When there is no value, no `if (name != null)` statement is needed at each step: the entire transformation chain is **skipped** along with the empty state.

### 4.2. Complete Example — OptionalMapDemo.java

Create the file **OptionalMapDemo.java**:

```java
import java.util.Optional;

public class OptionalMapDemo {
    public static void main(String[] args) {
        Optional<String> input = Optional.of("  java  ");

        System.out.println("mapped=" +
            input.map(String::trim)
                 .map(String::toUpperCase)
                 .orElse("MISSING"));

        System.out.println("filtered=" +
            input.map(String::trim)
                 .filter(s -> s.length() >= 5)
                 .orElse("MISSING"));

        System.out.println("empty=" +
            Optional.<String>empty()
                .map(String::toUpperCase));

        System.out.println("nullMapper=" +
            Optional.of("abc")
                .map(s -> (String) null));
    }
}
```

Compile and run:

```bash
javac OptionalMapDemo.java
java OptionalMapDemo
```

Deterministic output:

```text
mapped=JAVA
filtered=MISSING
empty=Optional.empty
nullMapper=Optional.empty
```

**Explanation:**

1. `map(String::trim)` turns `"  java  "` into `"java"`; `map(String::toUpperCase)` transforms it further to `"JAVA"`.
2. After trimming, the value has length 4, so `filter(s -> s.length() >= 5)` drops it; `orElse("MISSING")` supplies the fallback value.
3. `Optional.empty().map(...)` does not invoke the mapper and does not fabricate a dummy `String` to process.
4. A mapper returning `null` does not create `Optional.of(null)` and does not throw `NullPointerException` on its own: by `map`'s contract, the result is `Optional.empty()`.

**Note:** If the mapper itself invokes a method on a null object **during computation**, it can still throw `NullPointerException`; `map` only turns a **null return value** into an empty Optional, rather than catching arbitrary exceptions from the mapper.

## 5. flatMap: Avoiding Nested Optionals

### 5.1. Why Is map Not Enough?

Consider a method that already returns Optional:

```java
// Illustrative snippet; the method can be placed inside a class.
static Optional<String> domain(String email) {
    int at = email.indexOf("@");
    return at >= 0 && at + 1 < email.length()
        ? Optional.of(email.substring(at + 1))
        : Optional.empty();
}
```

When writing:

```java
// Illustrative snippet.
Optional<Optional<String>> nested = Optional.of("ana@example.com")
    .map(MyClass::domain);
```

because `domain(...)` **already returns `Optional<String>`**, `map` wraps it in another layer, producing `Optional<Optional<String>>`. Here `MyClass` denotes the class containing `domain`, not a class defined in a standalone example.

Replace `map` with `flatMap`:

```java
// Illustrative snippet.
Optional<String> flat = Optional.of("ana@example.com")
    .flatMap(MyClass::domain);
```

We are left with just **one** `Optional<String>`. This pattern is very useful when chaining *lookup* or *extraction* methods where each step may fail to find a result.

### 5.2. Complete Example — OptionalFlatMapDemo.java

Create the file **OptionalFlatMapDemo.java**:

```java
import java.util.Optional;

public class OptionalFlatMapDemo {
    static Optional<String> domain(String email) {
        int pos = email.indexOf("@");

        return pos >= 0 && pos + 1 < email.length()
            ? Optional.of(email.substring(pos + 1))
            : Optional.empty();
    }

    public static void main(String[] args) {
        String input = "ana@example.com";

        Optional<Optional<String>> nested =
            Optional.of(input).map(OptionalFlatMapDemo::domain);

        Optional<String> flat =
            Optional.of(input).flatMap(OptionalFlatMapDemo::domain);

        System.out.println("nested=" + nested);
        System.out.println("flat=" + flat);
        System.out.println("notEmail=" +
            Optional.of("invalid")
                .flatMap(OptionalFlatMapDemo::domain));
    }
}
```

```bash
javac OptionalFlatMapDemo.java
java OptionalFlatMapDemo
```

Output:

```text
nested=Optional[Optional[example.com]]
flat=Optional[example.com]
notEmail=Optional.empty
```

**Analysis:**

- `nested` has two Optional layers. The outer layer is the Optional of the result returned by `domain`; the inner layer holds `"example.com"`.
- `flat` has only one layer because `flatMap` returns the Optional produced by `domain`.
- `domain("invalid")` returns `Optional.empty()` when no `@` sign is found, so `flatMap` also returns empty.

The domain check here is only a simple example of `Optional`, **not a standard email validator**. In real applications, validation appropriate to business requirements is needed.

### 5.3. Important Null Rule for flatMap

`flatMap` requires the mapper to **return a non-null Optional object**. If the mapper returns `null`, it throws `NullPointerException`. This **differs from `map`**.

Right:

```java
// Illustrative code.
Optional<String> result = Optional.of("value")
    .flatMap(v -> Optional.empty());
```

Wrong:

```java
// WRONG: mapper returns null instead of Optional.empty().
Optional<String> result = Optional.of("value")
    .flatMap(v -> (Optional<String>) null);
```

If an existing method returns `U` or `null` rather than **returning Optional**, use `map`. If the method returns `Optional<U>`, use `flatMap`. If an external API is **poorly designed** and returns null instead of an Optional, fix the API contract at the source instead of treating null as a valid Optional state.

## 6. filter: Keeping or Discarding a Value by Predicate

`Optional.filter(predicate)` returns:

- **An Optional containing the original value** if present and the predicate returns `true`.
- **`Optional.empty()`** if the predicate returns `false` or the initial Optional is empty.

The input and output types remain `Optional<T>`. Unlike `map`, `filter` **does not transform the element into another type**, and does not return an Optional containing a boolean.

Example:

```java
// Illustrative snippet.
Optional<Integer> score = Optional.of(85);

Optional<Integer> accepted = score.filter(n -> n >= 60);
// accepted = Optional[85]

Optional<Integer> rejected = score.filter(n -> n >= 90);
// rejected = Optional.empty
```

The predicate `n -> n >= 60` does not put `true` inside the Optional; it **decides whether to keep or discard the number 85**.

### 6.1. Condition After map

Pipeline order can matter:

```java
// Illustrative code, initial String value has whitespace.
Optional<String> input = Optional.of("   Ana   ");

Optional<String> result = input
    .map(String::trim)
    .filter(s -> s.length() >= 3)
    .map(String::toUpperCase);
// result contains "ANA".
```

If `filter(s -> s.length() >= 3)` were placed **before** `trim`, the predicate would inspect the whitespace as well. The result could differ if logic requires the length of the normalized name. A good approach is to normalize first, validate second, and then perform final transformations.

### 6.2. When to Use filter?

Practical examples:

- `filter(s -> !s.isBlank())` — discard empty or whitespace-only strings (Java 11+).
- `filter(n -> n > 0)` — accept only positive values.
- `filter(user -> user.isActive())` — keep only active users.
- `filter(email -> email.contains("@"))` — illustrates a simple condition, not full email validation.
- `filter(path -> Files.isRegularFile(path))` — keep only paths pointing to a regular file; consider races between checking and using.

Avoid unexpected side effects inside predicates. A predicate's purpose is to **inspect and return a boolean**; mutating external state makes code hard to test and explain.

## 7. Business Example — Combining flatMap, map, and filter

Suppose the system has `Account` objects, where an account may lack a `Profile`; a profile may lack an email, or the email may contain whitespace. We want to return a lowercase, trimmed, non-empty email. If data is missing at any step, return `"not available"`.

Create the file **OptionalProfileDemo.java**:

```java
import java.util.Locale;
import java.util.Optional;

public class OptionalProfileDemo {
    static final class Profile {
        private final String email;

        Profile(String email) {
            this.email = email;
        }

        String email() {
            return email;
        }
    }

    static final class Account {
        private final Profile profile;

        Account(Profile profile) {
            this.profile = profile;
        }

        Optional<Profile> profile() {
            return Optional.ofNullable(profile);
        }
    }

    static Optional<Account> find(String id) {
        if ("a1".equals(id)) {
            return Optional.of(
                new Account(new Profile("  ANA@EXAMPLE.COM  "))
            );
        }

        if ("a2".equals(id)) {
            return Optional.of(new Account(null));
        }

        return Optional.empty();
    }

    static String verifiedEmail(String id) {
        return find(id)
            .flatMap(Account::profile)
            .map(Profile::email)
            .map(String::trim)
            .filter(s -> !s.isBlank())
            .map(s -> s.toLowerCase(Locale.ROOT))
            .orElse("not available");
    }

    public static void main(String[] args) {
        System.out.println("a1=" + verifiedEmail("a1"));
        System.out.println("a2=" + verifiedEmail("a2"));
        System.out.println("missing=" + verifiedEmail("missing"));
    }
}
```

```bash
javac OptionalProfileDemo.java
java OptionalProfileDemo
```

Deterministic output:

```text
a1=ana@example.com
a2=not available
missing=not available
```

**Step-by-step walkthrough:**

1. `find(id)` returns `Optional<Account>`. If the ID does not exist, it returns `Optional.empty()`.
2. `flatMap(Account::profile)` is chosen because `profile()` already returns `Optional<Profile>`. If the account has no Profile, the chain turns empty without calling `get()`.
3. `map(Profile::email)` is chosen because `email()` returns `String`, which may be null. If null, `map` turns it into an empty Optional.
4. `map(String::trim)` strips leading and trailing whitespace; if the Optional is already empty, the mapper does not run.
5. `filter(s -> !s.isBlank())` discards blank emails. `String.isBlank()` has existed since Java 11 and works cleanly in Java 17+.
6. `map(s -> s.toLowerCase(Locale.ROOT))` produces lowercase independent of the machine's default locale.
7. `orElse("not available")` turns the final Optional into a plain `String` for display.

**Note on scope boundaries:** The example demonstrates **data transformation and missing-data handling**; it does not perform full email syntax validation, does not query a database, and does not assert that "no account" and "no profile" must share the same message in every business flow. If the specific cause is needed, `Optional.empty()` alone may not suffice; use a result type that carries an error code/reason.

## 8. Examples Combining filter with map and Stream

### 8.1. Scores: Pass, Fail, and No Score

`filter` is well suited to express whether a value satisfies an acceptance condition:

```java
// Illustrative snippet.
String outcome = Optional.of(85)
    .filter(n -> n >= 60)
    .map(n -> "PASS:" + n)
    .orElse("FAIL");
// "PASS:85"
```

However, using `orElse("FAIL")` here **merges both "low score" and "no score" into a single string**. In a real grading system, "no score yet" may need a separate status rather than `FAIL`. An Optional pipeline expresses **present/absent** very well, but does not automatically distinguish all reasons why data is absent.

### 8.2. Optional.stream() in Larger Streams

Since Java 9, `Optional.stream()` converts:

- `Optional.of(value)` into a Stream with **one** element.
- `Optional.empty()` into an **empty** Stream.

From there, `Stream<Optional<T>>` can be turned into `Stream<T>` via `flatMap(Optional::stream)`.

Create the file **OptionalStreamDemo.java**:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Optional;
import java.util.stream.Collectors;

public class OptionalStreamDemo {
    public static void main(String[] args) {
        List<Optional<String>> values = Arrays.asList(
            Optional.of("A"),
            Optional.empty(),
            Optional.of("B")
        );

        List<String> present = values.stream()
            .flatMap(Optional::stream)
            .collect(Collectors.toList());

        System.out.println("present=" + present);

        System.out.println("passing=" +
            Optional.of(85)
                .filter(n -> n >= 60)
                .map(n -> "PASS:" + n)
                .orElse("FAIL"));

        System.out.println("failing=" +
            Optional.of(45)
                .filter(n -> n >= 60)
                .map(n -> "PASS:" + n)
                .orElse("FAIL"));

        System.out.println("noScore=" +
            Optional.<Integer>empty()
                .filter(n -> n >= 60)
                .map(n -> "PASS:" + n)
                .orElse("FAIL"));
    }
}
```

```bash
javac OptionalStreamDemo.java
java OptionalStreamDemo
```

Output:

```text
present=[A, B]
passing=PASS:85
failing=FAIL
noScore=FAIL
```

**Distinguishing the two different flatMaps:**

- `Optional.flatMap(fn)` requires `fn: T -> Optional<U>` and flattens **one Optional layer**.
- `Stream.flatMap(fn)` requires `fn: T -> Stream<U>` and merges **sub-Streams** into the result Stream. Here each Optional is converted into a 0- or 1-element Stream by `Optional::stream`.

Do not confuse `Stream.flatMap` with `Optional.flatMap` just because they share a name. Both implement the idea of "flattening a container structure", but their **data types and cardinality** differ.

For projects constrained strictly to Java 8, `Optional.stream()` **does not exist** in the Java 8 API; you can use `filter(Optional::isPresent).map(Optional::get)` on the Stream with an explicit check, or `flatMap(o -> o.isPresent() ? Stream.of(o.get()) : Stream.empty())`. On Java 17+, however, `flatMap(Optional::stream)` is more concise and clearer.

## 9. Null, Empty, and Exception Cases

This is the most error-prone area when migrating from `null`-based code to Optional.

### 9.1. map Receiving a Mapper That Returns Null

```java
Optional<String> result = Optional.of("value")
    .map(v -> (String) null);
// Optional.empty
```

This call is **valid** per contract: `map` automatically handles a null mapper result with `ofNullable` semantics. Still, do not exploit `null` as a default business value if you can return an explicit value or design the API to return `Optional`.

### 9.2. flatMap Receiving a Mapper That Returns Null

```java
// WRONG; this illustrative snippet throws NullPointerException when a value is present.
Optional<String> result = Optional.of("value")
    .flatMap(v -> (Optional<String>) null);
```

When wanting to indicate no result, a `flatMap` mapper must return **`Optional.empty()`**, never `null`.

### 9.3. filter With a False Predicate

```java
Optional<String> result = Optional.of("value")
    .filter(v -> false);
// Optional.empty
```

`filter` does not store `false` inside the Optional: it **discards the value**. The predicate should perform a check and return a boolean without unexpectedly mutating the data source.

### 9.4. If the Input Optional Is Empty

`map`, `flatMap`, and `filter` **do not invoke the passed-in function** when no value is present. They can be chained without adding an `if` branch for every step:

```java
Optional<String> result = Optional.<String>empty()
    .map(String::trim)
    .filter(v -> true);
// Optional.empty
```

**Exceptions thrown by functions are not automatically absorbed by Optional:** if a mapper or predicate executes and throws `IllegalArgumentException`, `NullPointerException`, or another runtime exception, that exception propagates to the caller. `Optional.empty()` is not a `try/catch` mechanism.

### 9.5. Complete Example — OptionalNullContractDemo.java

Create the file **OptionalNullContractDemo.java**:

```java
import java.util.Optional;

public class OptionalNullContractDemo {
    public static void main(String[] args) {
        System.out.println("mapNull=" +
            Optional.of("value")
                .map(v -> (String) null));

        try {
            Optional.of("value")
                .flatMap(v -> (Optional<String>) null);
        } catch (NullPointerException expected) {
            System.out.println("flatMapNull=NPE");
        }

        System.out.println("filterFalse=" +
            Optional.of("value").filter(v -> false));

        System.out.println("emptyChain=" +
            Optional.<String>empty()
                .map(String::trim)
                .filter(v -> true));
    }
}
```

```bash
javac OptionalNullContractDemo.java
java OptionalNullContractDemo
```

Output:

```text
mapNull=Optional.empty
flatMapNull=NPE
filterFalse=Optional.empty
emptyChain=Optional.empty
```

From this example, we can clearly distinguish:

| Case | Result |
| --- | --- |
| `Optional.of("x").map(v -> null)` | `Optional.empty()` |
| `Optional.of("x").flatMap(v -> null)` | Throws `NullPointerException` |
| `Optional.of("x").filter(v -> false)` | `Optional.empty()` |
| `Optional.empty().map(...)` | Empty, mapper does not run |
| `Optional.empty().flatMap(...)` | Empty, mapper does not run |
| `Optional.empty().filter(...)` | Empty, predicate does not run |

**Warning:** Do not rely on Optional's `toString()` as a formal data-interchange format. Strings like `Optional[foo]` and `Optional.empty` in examples are helpful for learning/debugging, but when designing JSON/APIs, actively convert Optional into an explicit format.

## 10. Transformation Chains: Choosing the Right Steps and Order

A common pipeline:

```java
// Illustrative snippet, input has type Optional<String>.
Optional<Integer> normalizedLength = input
    .map(String::trim)
    .filter(s -> !s.isEmpty())
    .map(String::length)
    .filter(length -> length <= 100);
```

Type progression:

```text
Optional<String>
 -> map(trim)              Optional<String>
 -> filter(nonEmpty)       Optional<String>
 -> map(length)            Optional<Integer>
 -> filter(length <= 100)  Optional<Integer>
```

**Choosing `map` here:** `String::length` returns `int`; due to autoboxing, the value inside Optional is `Integer`. Do not use `flatMap` because `String::length` **does not return Optional<Integer>**.

If a method returns `Optional<Integer>`, e.g., `lookupPort(String)` which may not find a service port, use:

```java
// Illustrative snippet, in a context having method:
// Optional<Integer> lookupPort(String service)
Optional<Integer> port = serviceName
    .flatMap(this::lookupPort)
    .filter(p -> p >= 1 && p <= 65535);
```

`serviceName` is understood as `Optional<String>`. If `lookupPort` returns an empty Optional, the chain stops producing a value there. This is a pipeline that **can run completely sequentially on the current thread**, with no spontaneous parallel behavior.

### 10.1. Place filter Before or After map?

- `filter` **before map** when the condition pertains to input data: e.g., discard inactive users before fetching email.
- `filter` **after map** when the condition pertains to the transformed value: e.g., trim a string then discard if empty.
- If a transformation function is expensive, filtering out unnecessary cases before calling it is usually better.

However, **do not arbitrarily reorder** if the two predicates operate on different data representations; business results could change.

### 10.2. An Optional Is Not a List of Multiple Results

`Optional<T>` holds only 0 or 1 value of `T`. `filter` does not turn it into a list; `map` does not produce a set of values. If you need to process multiple items, use `Stream<T>` or a collection. `Optional` typically describes **the potentially absent result of a single step**.

## 11. Ending the Pipeline Properly

`map`, `flatMap`, and `filter` all **return Optional**. At a display boundary, API return boundary, or action execution point, the program usually needs to resolve the absent value:

### orElse

```java
// Illustrative code.
String name = maybeName
    .map(String::trim)
    .filter(s -> !s.isEmpty())
    .orElse("Anonymous");
```

`orElse("Anonymous")` returns the fallback value if empty. If the expression producing the fallback value has side effects/cost, it is evaluated when calling the method, even when the Optional has a value.

### orElseGet

```java
// Illustrative snippet.
String name = maybeName.orElseGet(
    () -> loadFallbackName()
);
```

`loadFallbackName()` is a hypothetical method declared in the application. `orElseGet` invokes the supplier only when the Optional is empty, making it suitable for expensive fallbacks or controlled side effects.

### orElseThrow

```java
// Illustrative code.
String name = maybeName.orElseThrow(
    () -> new IllegalStateException("Name is required")
);
```

Suitable when missing data is an error situation. Do not use `get()` carelessly since it throws `NoSuchElementException` when empty, losing the benefit of clearly describing the absent branch. `get()` still exists in the API; it is simply a less explicit choice than `orElseThrow(...)` or specialized operations.

### Keeping Optional Instead of Forcing a String

You do not have to call `orElse(...)` at every step. If your method intentionally returns `Optional<String>`, you can keep the entire pipeline as Optional:

```java
// Illustrative snippet; caller handles empty as needed.
Optional<String> normalized = maybeName
    .map(String::trim)
    .filter(s -> !s.isBlank());
```

This is often a good way to preserve the **presence-or-absence** information in the method signature.

## 12. Safe Practices and Limits of Optional

### 12.1. Do Not Return Null from a Method Declared to Return Optional

Wrong:

```java
// WRONG: method declares it returns Optional but actually returns null.
Optional<User> findUser(String id) {
    return null;
}
```

Right:

```java
// Illustrative code: User is a domain class.
Optional<User> findUser(String id) {
    return Optional.empty(); // When not found.
}
```

If data comes from a legacy API returning `User` or `null`, the adapter layer can use `Optional.ofNullable(...)`. This makes the potentially absent contract explicit in the return type.

### 12.2. Optional Does Not Handle Exceptions Automatically

`Optional.map` and `flatMap` do not automatically catch `IOException`, database errors, or validation failures. If you want to represent **success**, **no data**, and **failure with a reason**, use a result model more expressive than just `Optional.empty()`. Do not mask system errors as "not found" when they are two distinct cases.

### 12.3. Avoid Side Effects in Mappers and Predicates

`Optional` invokes functions only when a value is present, yet pipelines are clearest when functions **do not mutate external state**. For example, a mapper that updates a database while normalizing a name makes testing and reuse difficult. Separate data transformation from side-effecting actions, performing side effects only at explicit boundaries.

### 12.4. Optional Should Not Be Compared With ==

`Optional` is a **value-based class** according to its Javadoc. Do not use `==` to semantically compare two Optional values or use an Optional object as a synchronization lock. When comparing values, use `equals` or the inner values per contract.

### 12.5. Collection Data and Optional

`Optional<List<T>>` occasionally makes sense to distinguish "list does not exist" from "list exists but is empty", but it is not automatically better than `List<T>`. If "no elements" is already fully represented by an empty list, simply use `List<T>`. Placing Optional at the right boundaries makes APIs easier to use.

### 12.6. Primitive Types

If a method may return an integer or no number, Java provides `OptionalInt`, `OptionalLong`, and `OptionalDouble`. However, **their APIs are not identical** to `Optional<T>`: do not assume they all have `map`, `flatMap`, and `filter` with the same signatures. This lesson covers **reference-type `Optional<T>`**.

## 13. Common Mistakes

1. **Using `map` for a function that already returns `Optional<U>`.** The result becomes an unwanted `Optional<Optional<U>>`. Switch to `flatMap` if you want to flatten one layer.
2. **Using `flatMap` for a function returning a plain `String`/`Integer`.** Wrong function type; use `map` instead.
3. **Letting a `flatMap` mapper return `null`.** Throws `NullPointerException`; when there is no value, return `Optional.empty()`.
4. **Thinking `map` catches every NullPointerException.** It only turns a **null mapper result** into empty; if the mapper itself throws an exception, it still fails.
5. **Thinking `filter` returns `Optional<Boolean>`.** It keeps the original value or discards it to empty. To produce a boolean, use an appropriate transformation or `isPresent()` when business logic only asks whether a result exists.
6. **Using `isPresent()` and `get()` at every step.** Leads to repetitive logic and errors on empty. Try expressing it with `map`/`flatMap`/`filter` and handling absence at the end.
7. **Mixing up "no data" with "invalid".** After a failed `filter`, all you have left is empty; if failure details are needed, design a richer result type.
8. **Returning `null` instead of `Optional.empty()`.** Breaks the API contract and puts every caller pipeline at risk of NPE.
9. **Calling `Optional.stream()` assuming it exists in Java 8.** This method was added in Java 9; in Java 17+ codebases it works normally.
10. **Confusing `Optional.flatMap` with `Stream.flatMap`.** One takes a function returning `Optional<U>`, the other takes a function returning `Stream<U>`.
11. **Using `String.isBlank()` while compiling on Java 8.** This method is from Java 11. If Java 8 compatibility is required, use an equivalent rule per requirements such as `!s.trim().isEmpty()` (which differs from `isBlank` on certain Unicode whitespace).
12. **Calling `orElse(expensive())` expecting lazy execution.** The argument expression is evaluated before the method call; if the fallback should be created only when empty, use `orElseGet(() -> expensive())`.
13. **Using Optional as a nullable field, and then also checking Optional == null.** Adds an extra layer of uncertainty; a method returning Optional must return a meaningful Optional instance, never null.
14. **Assuming Optional automatically guarantees thread-safety of the contained object.** Optional does not make a mutable object held inside it thread-safe; the object's concurrency rules still apply.

## 14. Checklist When Reviewing an Optional Pipeline

Before approving code:

1. Was the initial value created with `Optional.of` when guaranteed non-null, or `Optional.ofNullable` when the source may be null?
2. Does each `map` use a function returning `U` (not `Optional<U>`)?
3. Does each `flatMap` use a function returning a **non-null Optional**?
4. Does each `filter` check the right state **before or after normalization** according to business logic?
5. When a step returns empty, do subsequent steps skip their mappers/predicates as expected?
6. Is missing data handled at the boundary via `orElse`, `orElseGet`, `orElseThrow`, or by continuing to return Optional?
7. Are system errors distinguished from "no value" when the business needs that information?
8. Is `get()` avoided whenever the Optional cannot be proven present?
9. Are side effects, shared mutable data, and transformations causing unexpected exceptions avoided?
10. Are methods used—such as `Optional.stream()` (Java 9+) and `String.isBlank()` (Java 11+)—compatible with the JDK supported by the project?

## 15. Self-Check Knowledge Quiz

**Question 1.** What type and value does `Optional.of(" Java ").map(String::trim)` return?

**Answer:** `Optional<String>` containing `"Java"`.

**Question 2.** What type does `Optional.of("x").map(s -> Optional.of(s.toUpperCase()))` produce?

**Answer:** `Optional<Optional<String>>`. If the goal is `Optional<String>`, use `flatMap(s -> Optional.of(s.toUpperCase()))`.

**Question 3.** What result does `Optional.of(42).filter(n -> n > 100)` produce?

**Answer:** `Optional.empty()`, not `Optional[false]`.

**Question 4.** In `Optional.empty().map(...)`, is the mapper invoked?

**Answer:** No. The Optional has no value, so the mapper is skipped.

**Question 5.** How does `Optional.of("value").map(x -> null)` differ from `flatMap(x -> null)`?

**Answer:** `map` returns an empty Optional; `flatMap` throws `NullPointerException` when the mapper returns null.

**Question 6.** In the pipeline `find(id).flatMap(Account::profile).map(Profile::email)`, why is `flatMap` used for `profile()`?

**Answer:** Because `profile()` returns `Optional<Profile>`, and we do not want `Optional<Optional<Profile>>`.

**Question 7.** Can `filter(s -> !s.isBlank())` be replaced by `map(s -> !s.isBlank())` while keeping the same meaning?

**Answer:** No. `filter` keeps or discards the `String`; `map` transforms it into `Optional<Boolean>`. The two operations have different goals and result types.

**Question 8.** How should `Stream<Optional<String>>` be converted to `Stream<String>` in Java 17+?

**Answer:** `stream.flatMap(Optional::stream)`.

**Question 9.** Should you choose `orElse` or `orElseGet` when the fallback requires an expensive query?

**Answer:** `orElseGet`, because the supplier is invoked only when the Optional is empty.

**Question 10.** When you need to report specifically "account does not exist", "account locked", and "server error", should you use only `Optional.empty()` for all three?

**Answer:** Not if business logic needs to distinguish them. Optional only describes presence/absence of a value and carries no detailed cause.

## 16. Official API Documentation Still Applicable

- [Oracle Java SE 25 — Optional](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Optional.html): contracts for `map`, `flatMap`, `filter`, `ofNullable`, `orElse`, `orElseGet`, `stream`, and `null` cases.
- [Oracle Java SE 25 — Stream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html): difference between `Stream.map` and `Stream.flatMap` when working with multiple elements.
- [Oracle Java SE 25 — Function](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/Function.html) and [Predicate](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/Predicate.html): the functional interfaces used by `Optional`.

**Conclusion:** `Optional.map` transforms a value if present; `Optional.flatMap` invokes a function that already returns Optional to avoid nesting layers; `Optional.filter` tests and either keeps or discards the current value. Combine them into short, readable pipelines without calling `get()` carelessly; handle the absent case explicitly at application boundaries.
