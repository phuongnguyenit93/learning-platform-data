# Optional: isPresent, ifPresent, and Safe Value Access in Java

`Optional<T>` in `java.util` represents a result that **may contain a non-`null` value or contain no value**. It helps a returning method state explicitly that a lookup or read might not succeed, rather than forcing the caller to guess from a `null` value. The two central methods of this lesson are `isPresent()` (checking whether a value exists) and `ifPresent(...)` (performing an action when a value exists). However, "accessing a value" requires choosing appropriately among `get()`, `orElse(...)`, `orElseGet(...)`, `orElseThrow(...)`, and `map`/`flatMap` transformations.

All basic `Optional` operations were introduced in **Java 8** and **remain supported in modern JDKs**. This lesson also clearly notes methods added after Java 8 such as `ifPresentOrElse`, `isEmpty`, and zero-argument `orElseThrow()`; do not confuse APIs introduced later with those already present in Java 8.

## 1. Understanding Three Easily Confused States

`Optional<T>` has only two valid possibilities:

- **Present**: `Optional.of("Java")`, `Optional.ofNullable("Java")`. In this case `isPresent() == true`.
- **Empty**: `Optional.empty()`, `Optional.ofNullable(null)`. In this case `isPresent() == false`.

**There is no "Optional containing null" state.** `Optional.of(null)` throws `NullPointerException` upon creation; `ofNullable(null)` returns an empty Optional object. And **a variable of type `Optional<T>` itself should never be null**: if a result may be missing, return `Optional.empty()`.

~~~java
Optional<String> present = Optional.of("Java");
Optional<String> absent = Optional.empty();
Optional<String> fromNullable = Optional.ofNullable(null);

System.out.println(present.isPresent());       // true
System.out.println(absent.isPresent());        // false
System.out.println(fromNullable.isPresent());  // false
~~~

This is an **illustrative** snippet; add `import java.util.Optional;` if placing it in a standalone runnable class. Avoid checking `optional == Optional.empty()`: the API does not guarantee `Optional.empty()` is a singleton object. To check whether a value exists, use `isPresent()`; to compare two Optionals semantically, use `equals(...)` when needed.

### Why Should Methods Return Optional?

Suppose a method `findUserById(7)` returns a user if found and empty if not. The `Optional<User>` return type lets the caller see the possibility of missing data directly from the signature:

~~~java
Optional<User> user = findUserById(id);
~~~

This is **illustrative code**, assuming the `User` class, variable `id`, and method `findUserById` are defined. When reading it, the caller can inspect it, perform an action when present, choose a fallback, or throw an error per business policy. Conversely, declaring `User findUserById(...)` while occasionally returning null easily leads to `NullPointerException` at usage sites.

`Optional` is primarily designed as a **return type when absence has meaning**. Do not mechanically put Optional into every field, parameter, entity, or DTO; consider the API contract, serialization framework, and concrete data model.

## 2. `isPresent()`: Checking Before Accessing

Signature:

~~~java
boolean isPresent()
~~~

Returns `true` if the Optional contains a non-null value; returns `false` if empty. A valid conditional form:

~~~java
Optional<String> name = Optional.ofNullable(inputName);
if (name.isPresent()) {
    String actual = name.get();
    System.out.println(actual);
} else {
    System.out.println("No name");
}
~~~

This is an **illustrative snippet**: `inputName` is a variable from the surrounding program. Inside the `if` branch, `get()` is safe **for that exact checked Optional object**. However, repeating the `if (x.isPresent()) x.get()` pattern in many places tends to produce verbose code, and forgetting the empty branch can cause an exception.

**Rule:** use `isPresent()` when conditional branching is clearest, such as checking an existence condition or handling two distinct business flows; **it is not mandatory to check then call `get()`** if `ifPresent`, `map`, or `orElseThrow` expresses the intent better.

### Difference Between `isPresent()` and `isEmpty()`

- `isPresent()`: since **Java 8**, true when a value is present.
- `isEmpty()`: since **Java 11**, true when **no** value is present.

These two expressions are logically equivalent:

~~~java
boolean missing1 = !optional.isPresent(); // Java 8+
boolean missing2 = optional.isEmpty();     // Java 11+
~~~

This is an illustrative snippet where `optional` is an already-defined `Optional<?>` object. For projects configured with `--release 8`, do not use `isEmpty()` because that API did not exist in Java 8. That does not mean `isPresent()` is deprecated; both remain supported.

## 3. `ifPresent(Consumer<? super T>)`: Acting When a Value Exists

Signature:

~~~java
void ifPresent(Consumer<? super T> action)
~~~

`ifPresent` **invokes `action.accept(value)` only when a value is present**, and does nothing when empty. It returns `void` — **it does not return a boolean and does not return the Optional again**.

~~~java
Optional.of("Linh").ifPresent(
    name -> System.out.println("Hello " + name)
);

Optional.<String>empty().ifPresent(
    name -> System.out.println("Not printed")
);
~~~

Only the line `Hello Linh` is printed. The action is for the present case; when there is no value, `ifPresent` does not run an `else` branch on its own.

**When to use:** simple actions to run when a result is found, such as logging, updating a UI element, or sending a notification in an appropriate business flow. If the goal is to **obtain a new value**, `ifPresent` mutating an outer variable is usually less clear than `map` or `orElse`.

~~~java
// Better way to express obtaining a String result:
String upper = Optional.of("Java")
    .map(String::toUpperCase)
    .orElse("UNKNOWN");
~~~

Instead of:

~~~java
// Design anti-example: outer mutable variable just to obtain a String.
StringBuilder result = new StringBuilder();
optional.ifPresent(value -> result.append(value.toUpperCase()));
~~~

The anti-example snippet assumes `optional` already exists; it does not run standalone. It is not necessarily wrong in sequential execution, but it creates unnecessary external state and is harder to extend and test. `map` is better suited for **transforming values**; `ifPresent` is better suited for **performing actions**.

**If the action throws an exception**, `ifPresent` does not swallow it: the exception propagates to the caller. Do not assume `ifPresent` automatically handles errors from side effects.

### Need Both Branches: `ifPresentOrElse` (Java 9+)

Available since Java 9:

~~~java
optional.ifPresentOrElse(
    value -> System.out.println("Present: " + value),
    () -> System.out.println("No data")
);
~~~

This illustrative snippet requires `optional` to be defined. `ifPresentOrElse` takes a **Consumer** for the present branch and a **Runnable** for the empty branch, and still returns `void`.

**If the application must remain Java 8 compatible**, use `if (optional.isPresent()) { ... } else { ... }` or another suitable mechanism, because `ifPresentOrElse` did not exist in Java 8. Do not confuse it with `orElse(...)`: `ifPresentOrElse` performs actions; `orElse` **returns a value**.

## 4. `get()` and Direct Access: Valid but Error-Prone

Java 8 signature:

~~~java
T get()
~~~

If a value is present, `get()` returns `T`. If empty, it throws **`NoSuchElementException`**.

~~~java
Optional<String> empty = Optional.empty();
empty.get(); // throws NoSuchElementException
~~~

This is **not a `NullPointerException`**, because the `empty` variable itself is a valid Optional. The error comes from requesting a non-existent element.

**Recommendation for new code:** do not call `get()` unconditionally. When a value is strictly required, use `orElseThrow(...)` to state the business exception clearly, or `orElseThrow()` (Java 10+) to throw `NoSuchElementException`. Current API documentation also notes `orElseThrow()` as the preferred alternative to `get()`. `get()` has not been removed and still works; what to avoid is **calling it without handling the possibility of empty**.

### `orElseThrow(Supplier)` — Available Since Java 8

~~~java
User required = findUserById(id).orElseThrow(
    () -> new IllegalArgumentException("User not found id=" + id)
);
~~~

This is an illustrative snippet assuming `User`, `findUserById`, and `id` exist. When the user is present, the user is returned. When empty, the supplier creates the exception. Choose an exception appropriate to the application layer (such as `IllegalArgumentException`/a business exception per contract), rather than always throwing one generic type for every case.

### `orElseThrow()` — Added in Java 10

~~~java
User required = findUserById(id).orElseThrow();
~~~

If no value is present, this throws `NoSuchElementException`, similar to `get()`, but the naming clearly communicates the error branch. **Use only in Java 10+ projects**; Java 8 projects should use the supplier overload or check intentionally.

### Comparing Access Options

| Need | Appropriate API | When Optional is empty |
| --- | --- | --- |
| Only want to check if a value exists | `isPresent()` | Returns `false` |
| Run an action if present | `ifPresent(action)` | Does nothing |
| Run one of two actions | `ifPresentOrElse(action, emptyAction)` (9+) | Calls `emptyAction` |
| Return an already available default value | `orElse(defaultValue)` | Returns `defaultValue` |
| Produce a default value when needed | `orElseGet(supplier)` | Calls supplier and returns result |
| Require a value or throw a business error | `orElseThrow(exceptionSupplier)` | Creates and throws exception |
| Require a value or `NoSuchElementException` | `orElseThrow()` (10+) | Throws `NoSuchElementException` |
| Retrieve directly, caller guarantees presence | `get()` | Throws `NoSuchElementException` |
| Transform value when present | `map(mapper)` | Returns empty Optional |

## 5. `orElse` and `orElseGet`: A Crucial Difference in Evaluation Timing

Both methods share the goal of obtaining a final value of type `T`, but **differ in when the fallback is evaluated**.

~~~java
T value1 = optional.orElse(defaultValue);          // argument is already evaluated
T value2 = optional.orElseGet(() -> createValue()); // supplier runs only when empty
~~~

This is illustrative code; `optional`, `defaultValue`, and `createValue` are application symbols.

### `orElse(...)` Evaluates Its Argument Immediately Before the Call

~~~java
String name = Optional.of("Linh")
    .orElse(expensiveFallback());
~~~

Because Java evaluates arguments before calling a method, `expensiveFallback()` is **still executed even though the Optional already holds `"Linh"`**; the returned result is still `"Linh"`. If the fallback makes a network call, queries a DB, writes logs, or performs heavy computation, it can cause unnecessary cost and unwanted side effects.

### `orElseGet(...)` Invokes the Supplier Only When Empty

~~~java
String name = Optional.of("Linh")
    .orElseGet(() -> expensiveFallback());
~~~

In this example the supplier **is not called**. Only when the Optional is empty does it invoke `expensiveFallback()` and use the returned value.

**How to choose?** If the fallback is a constant or an existing object, `orElse("UNKNOWN")` is concise and clear. If the fallback requires computation, large allocation, or I/O, `orElseGet(() -> ...)` avoids unnecessary work. There is no basis to claim `orElseGet` is always faster; choose based on cost and semantics, not by method name.

**Be careful with null:** `orElse(null)` is permitted by the API, but it can push `NullPointerException` risk onto callers and undermine the purpose of Optional. Use it only when interacting with a legacy API that genuinely expects null; when possible, preserve an explicit representation instead of converting back to null.

## 6. `map`, `flatMap`, `filter`: Avoiding Premature "Unboxing"

When the goal is to read a **property** of an Optional's value, `get()` is usually unnecessary:

~~~java
Optional<User> found = findUserById(7);

String displayName = found
    .map(User::getName)
    .orElse("Anonymous");
~~~

This is an illustrative snippet; `User` and `findUserById` are defined in the complete example in Section 7. If the user is not found, `map` does not call `getName()`, and the empty Optional flows directly to `orElse`.

### `map(mapper)`

- Present: applies the mapper and wraps the result in an Optional.
- Empty: skips the mapper and returns an empty Optional.
- If the mapper returns **null**, `Optional.map` turns the result into **`Optional.empty()`** rather than creating an Optional containing null.

~~~java
Optional<String> result = Optional.of("x")
    .map(s -> (String) null);
// result.isPresent() == false
~~~

You can use map to uppercase a name string, extract a property, or compute a new value.

### `flatMap(mapper)`

If the mapper **already returns an Optional**, use `flatMap` to avoid `Optional<Optional<T>>`:

~~~java
Optional<String> email = findUserById(7)
    .flatMap(User::email);
~~~

This illustrative snippet uses `User::email`, which returns `Optional<String>`. Writing `map(User::email)` would yield `Optional<Optional<String>>`, which is usually awkward. Unlike `map`, **a `flatMap` mapper returning null throws `NullPointerException`**; it must return a valid Optional even when empty.

### `filter(predicate)`

~~~java
Optional<User> matched = findUserById(7)
    .filter(user -> user.getId() > 0);
~~~

Keeps the user only if the predicate is true. For an empty Optional, the predicate does not run. For a value failing the condition, the result becomes an empty Optional. This is a clean expression when filtering a potentially absent result without deeply nested if statements.

**Readable pattern:** receive `Optional<T>` → `filter/map/flatMap` as needed → finally choose `ifPresent`, `orElse`, `orElseGet`, or `orElseThrow` matching business behavior.

## 7. Complete Java Example: Present/Empty, Callbacks, and Safe Access

Save the following code in **`OptionalAccessDemo.java`**. All Optional APIs in the main program have been available since Java 8; it can be compiled and run with JDK 17+.

~~~java
import java.util.NoSuchElementException;
import java.util.Optional;
import java.util.OptionalInt;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;

public class OptionalAccessDemo {

    static final class User {
        private final int id;
        private final String name;
        private final String email;

        User(int id, String name, String email) {
            this.id = id;
            this.name = name;
            this.email = email;
        }

        int getId() {
            return id;
        }

        String getName() {
            return name;
        }

        Optional<String> email() {
            return Optional.ofNullable(email);
        }
    }

    static Optional<User> findUserById(int id) {
        if (id == 7) {
            return Optional.of(new User(
                    7, "Linh", "linh@example.com"));
        }
        if (id == 8) {
            return Optional.of(new User(
                    8, "Minh", null));
        }
        return Optional.empty();
    }

    static String buildFallback(AtomicInteger calls) {
        calls.incrementAndGet();
        return "Guest";
    }

    public static void main(String[] args) {
        Optional<User> found = findUserById(7);
        Optional<User> missing = findUserById(99);
        Optional<User> noEmail = findUserById(8);

        System.out.println("found.isPresent=" + found.isPresent());
        System.out.println("missing.isPresent=" + missing.isPresent());

        found.ifPresent(user ->
                System.out.println("ifPresent=" + user.getName()));
        missing.ifPresent(user ->
                System.out.println("not printed"));

        // get() is used only after checking the exact Optional.
        if (found.isPresent()) {
            System.out.println("checkedGet="
                    + found.get().getName());
        }

        String name = found.map(User::getName)
                .orElse("Anonymous");
        String absentName = missing.map(User::getName)
                .orElse("Anonymous");
        System.out.println("name=" + name);
        System.out.println("absentName=" + absentName);

        AtomicInteger fallbackCalls = new AtomicInteger();
        String eager = found.map(User::getName).orElse(
                buildFallback(fallbackCalls));
        String lazyPresent = found.map(User::getName).orElseGet(
                () -> buildFallback(fallbackCalls));
        String lazyMissing = missing.map(User::getName).orElseGet(
                () -> buildFallback(fallbackCalls));

        System.out.println("eager=" + eager
                + ", lazyPresent=" + lazyPresent
                + ", lazyMissing=" + lazyMissing);
        System.out.println("fallbackCalls="
                + fallbackCalls.get());

        System.out.println("email=" + found.flatMap(User::email)
                .orElse("not supplied"));
        System.out.println("noEmail=" + noEmail.flatMap(User::email)
                .orElse("not supplied"));
        System.out.println("nullableEmpty="
                + Optional.ofNullable(null).isPresent());

        System.out.println("positiveId="
                + found.filter(u -> u.getId() > 0).isPresent());

        try {
            missing.get();
        } catch (NoSuchElementException ex) {
            System.out.println("emptyGet=NoSuchElementException");
        }

        try {
            missing.orElseThrow(
                    () -> new IllegalStateException("user 99 missing"));
        } catch (IllegalStateException ex) {
            System.out.println("customError=" + ex.getMessage());
        }

        OptionalInt minimum = IntStream.of(10, 4, 8).min();
        OptionalInt noMinimum = IntStream.empty().min();
        System.out.println("primitiveMin=" + minimum.orElse(-1));
        System.out.println("emptyPrimitiveMin="
                + noMinimum.orElse(-1));
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 OptionalAccessDemo.java
java OptionalAccessDemo
~~~

Full output:

~~~text
found.isPresent=true
missing.isPresent=false
ifPresent=Linh
checkedGet=Linh
name=Linh
absentName=Anonymous
eager=Linh, lazyPresent=Linh, lazyMissing=Guest
fallbackCalls=2
email=linh@example.com
noEmail=not supplied
nullableEmpty=false
positiveId=true
emptyGet=NoSuchElementException
customError=user 99 missing
primitiveMin=4
emptyPrimitiveMin=-1
~~~

**Explanation of each key point:**

1. `found` holds a user; `missing` is empty. `isPresent()` accurately reflects both cases.
2. `missing.ifPresent(...)` does not print `not printed`; that is the designed behavior, not a bug.
3. `get()` is called safely only inside the `found.isPresent()` branch. `missing.get()` is tested separately in `try/catch` to observe the exact exception type.
4. `map(User::getName).orElse("Anonymous")` returns the real name or fallback without exposing the user object to the call site.
5. `buildFallback` is called once by `orElse(buildFallback(...))` **even though Linh was found**; `orElseGet` does not invoke the supplier for `found`, and invokes it once for `missing`. Total `fallbackCalls=2`.
6. `flatMap(User::email)` fits because `email()` already returns `Optional<String>`. User `Minh` exists but has no email, so the email result is empty and the fallback is displayed.
7. `Optional.ofNullable(null)` returns empty. `filter` retains the user only when the condition holds.
8. `orElseThrow(() -> new IllegalStateException(...))` gives a clearer business error; not every missing-user case shares the same exception policy.
9. `OptionalInt` is the form for primitive `int` values, often returned by `IntStream.min()`; `orElse(-1)` makes sense only if `-1` is an acceptable business default. Never assume a sentinel `-1` is always safe.

## 8. Additional APIs in Releases After Java 8

The following methods **remain applicable today**, though you must distinguish the minimum JDK level:

| Method | Introduced in | Purpose |
| --- | --- | --- |
| `isPresent()`, `ifPresent(...)`, `get()` | Java 8 | Check, run callback, and retrieve directly |
| `orElse(...)`, `orElseGet(...)`, `orElseThrow(Supplier)` | Java 8 | Fallback or intentional exception throwing |
| `map`, `flatMap`, `filter` | Java 8 | Transform or filter a potentially absent value |
| `ifPresentOrElse(action, emptyAction)` | Java 9 | Handle both branches with callbacks |
| `or(supplier)` | Java 9 | Choose another Optional when empty |
| `stream()` | Java 9 | Turn Optional's 0 or 1 value into a Stream |
| `orElseThrow()` with no args | Java 10 | Retrieve value or throw `NoSuchElementException` |
| `isEmpty()` | Java 11 | Check the empty branch directly |

The example below requires **Java 11+** (where `ifPresentOrElse` is from 9, `orElseThrow()` from 10, `isEmpty` from 11):

~~~java
Optional<String> value = Optional.of("Java");

value.ifPresentOrElse(
        s -> System.out.println("Present: " + s),
        () -> System.out.println("Empty")
);

boolean empty = value.isEmpty();  // false
String required = value.orElseThrow(); // "Java"
~~~

This is **illustrative code**, requiring `import java.util.Optional;` and placement inside a method. If you must run with `--release 8`, stick to Java 8 APIs in complete examples; do not bump the target version solely for shorter syntax.

When working with `Stream<Optional<T>>` in Java 9+, you can use `flatMap(Optional::stream)` to cleanly drop empty Optionals:

~~~java
List<String> actual = Stream.of(
        Optional.of("A"),
        Optional.<String>empty(),
        Optional.of("B"))
    .flatMap(Optional::stream)
    .collect(Collectors.toList());
// actual = [A, B]
~~~

This is an **illustrative snippet**, requiring imports for `List`, `Stream`, `Optional`, and `Collectors`. In Java 8, you can replace it with `filter(Optional::isPresent).map(Optional::get)` if the contract requires it, though in most cases it is better to design the pipeline to avoid creating Streams of Optionals unnecessarily.

## 9. Primitive Optionals: `OptionalInt`, `OptionalLong`, `OptionalDouble`

`IntStream.min()`, `LongStream.max()`, or `DoubleStream.average()` may return a primitive Optional variant:

~~~java
OptionalInt min = IntStream.of(8, 3, 5).min();
int answer = min.orElse(0); // 3

OptionalInt missing = IntStream.empty().min();
// missing.isPresent() == false
~~~

Besides `isPresent()` and `ifPresent(...)`, primitive classes have `getAsInt()`, `getAsLong()`, or `getAsDouble()` in place of `get()`. These direct-retrieval methods also throw `NoSuchElementException` when empty; modern primitive APIs also provide `orElseThrow()` as a clearer expression of requiring a value.

Handle **empty streams** before choosing a default. For example, if finding a minimum temperature, `0` may be a valid value itself; using `orElse(0)` would misrepresent "no data" unless the program distinguishes it elsewhere.

`OptionalInt` helps avoid some unnecessary boxing/unboxing compared to `Optional<Integer>` in primitive pipelines. However, there is no need to turn every return type into a primitive Optional if the domain model genuinely needs an object.

## 10. Common Mistakes and How to Fix Them

### Mistake 1 — Unchecked `get()`

~~~java
// Wrong when data may be empty:
String name = maybeName.get();
~~~

If `maybeName` is empty, `NoSuchElementException` occurs. If a missing name is normal, use `orElse("Anonymous")`; if it is a business violation, use `orElseThrow(() -> new ... )`; if only a callback is needed, use `ifPresent(...)`.

### Mistake 2 — Returning Optional, Yet the Optional Itself Is Null

~~~java
// Wrong API design:
Optional<String> name = null;
name.isPresent(); // NullPointerException
~~~

Create `Optional.empty()` for the no-data case. `Optional<T>` already represents potential absence; there is no need for "the Optional itself is null".

### Mistake 3 — Using `Optional.of(nullableValue)`

~~~java
// value may be null: Optional.of(value) throws NullPointerException.
Optional<String> result = Optional.ofNullable(value);
~~~

This is illustrative code where `value` is an external variable. `ofNullable` is right when null genuinely means "no data". If null represents an impermissible bug, letting `Optional.of(value)` fail early may be better; do not blindly switch every `of` to `ofNullable` to mask input bugs.

### Mistake 4 — Using `ifPresent` to Extract a Value via an External Variable

~~~java
// Hard to read and unnecessary:
String[] holder = new String[1];
maybeName.ifPresent(x -> holder[0] = x.toUpperCase());
~~~

If a result is needed, write `maybeName.map(String::toUpperCase).orElse("UNKNOWN")`. `ifPresent` is a terminal action on Optional with **no return value**.

### Mistake 5 — Mistaking `orElse` for Lazy

~~~java
String result = maybeName.orElse(fetchFromDatabase());
~~~

`fetchFromDatabase()` runs **immediately when evaluating the argument**, regardless of whether a value is present. Only when the fallback computation must happen solely on absence should you write `maybeName.orElseGet(() -> fetchFromDatabase())`. Also consider errors, timeouts, and side effects of the DB call; Optional does not manage those on its own.

### Mistake 6 — Confusing `map` with `flatMap`

`map(User::email)` produces `Optional<Optional<String>>` if `email()` already returns Optional. `flatMap(User::email)` produces `Optional<String>`; note that a `flatMap` mapper must not return null.

### Mistake 7 — Assuming Optional Handles All Exceptions

`Optional.empty()` represents absent data by contract, **not an error box**. If the system must distinguish "not found", "database connection failed", and "invalid input", let real errors be thrown or represented accurately rather than turning every exception into `Optional.empty()`.

### Mistake 8 — Comparing with `==` or Using Optional as a Synchronization Lock

`Optional` is a **value-based class**. Do not rely on object identity to check emptiness, and do not use `synchronized(optional)`. When comparing two Optionals by value, use `equals`; when checking presence, use `isPresent`/`isEmpty`.

### Mistake 9 — Putting Optional in Every Parameter/Field Regardless of Context

Having `Optional<User>` as a method parameter or an entity with Optional fields can complicate callers and frameworks. The official API guides Optional primarily toward **return types** representing missing results. Choose a design fitting persistence, JSON, and external boundaries instead of wrapping every value in Optional.

### Mistake 10 — Not Defining the Business Meaning of the Fallback

`orElse(0)`, `orElse("")`, or `orElse(null)` may be syntactically valid but not always semantically sound: 0 might be a real number, an empty string might be a real value. Decide whether missing data should use a default, skip an action, or report an error. Optional provides the means of expression, not the business decision itself.

## 11. Real-World Usage Scenarios

### Looking Up a User That Need Not Exist

~~~java
String label = findUserById(id)
    .map(User::getName)
    .orElse("Guest");
~~~

Suitable when the UI allows a fallback display name. This snippet is illustrative and assumes the definitions from the complete example.

### Looking Up a User That Must Exist

~~~java
User user = findUserById(id).orElseThrow(
    () -> new IllegalArgumentException("User does not exist: " + id)
);
~~~

Suitable when a missing user is an error and the operation must abort. Choose the exception/HTTP status per application contract rather than hardcoding one type everywhere.

### Running a Task Only When Found

~~~java
findUserById(id).ifPresent(
    user -> System.out.println("Found " + user.getName())
);
~~~

No `else` branch is needed if nothing should happen when the user is absent.

### Two Action Branches in Java 9+

~~~java
findUserById(id).ifPresentOrElse(
    user -> System.out.println("OK: " + user.getName()),
    () -> System.out.println("Not found")
);
~~~

### Keeping the Fallback Lazy

~~~java
String label = findUserById(id)
    .map(User::getName)
    .orElseGet(() -> loadGuestNameFromConfiguration());
~~~

This is illustrative code; `loadGuestNameFromConfiguration()` is an application method. It runs only when the Optional is empty, avoiding unnecessary configuration loading.

## 12. Checklist When Reading or Writing Optional

1. **Know Optional may be empty:** unchecked `get()`/`getAsInt()` throws `NoSuchElementException`.
2. **Want to check:** `isPresent()`; on Java 11+ also `isEmpty()`.
3. **Want to run an action:** `ifPresent(action)`; with both branches on Java 9+, `ifPresentOrElse(action, emptyAction)`.
4. **Want a value with a default:** `orElse(value)` for an already available value; `orElseGet(supplier)` for a fallback computed when empty.
5. **Want to require a result:** `orElseThrow(supplier)` since Java 8, or `orElseThrow()` since Java 10; pick the exception by business logic.
6. **Want to transform a property:** `map`; if the mapper already returns Optional, `flatMap`; for conditional filtering, `filter`.
7. **Potentially null source:** `ofNullable(value)`; use `of(value)` when the value is guaranteed non-null.
8. **Avoid Optional being null itself:** always return `Optional.empty()` if missing.
9. **Do not mix up API versions:** `isEmpty`, `ifPresentOrElse`, zero-arg `orElseThrow()`, and `stream()` were not in original Java 8.
10. **Choose by meaning:** not every absent value is an error, and an arbitrary default can lose business information.

**Key takeaway:** `isPresent()` is a **check**, `ifPresent(...)` is **action execution**, and `get()` is **direct retrieval that throws when empty**. When you need a final value, prefer `map`/`flatMap` followed by `orElse`, `orElseGet`, or `orElseThrow` for clear intent. These principles remain valid in modern Java and do not require any deprecated APIs.

## Official Documentation

- [Oracle Java SE 25 — Optional<T>: isPresent, ifPresent, get, orElse, orElseGet, and orElseThrow](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Optional.html)
- [Oracle Java SE 25 — OptionalInt](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/OptionalInt.html)
- [Oracle Java SE 25 — OptionalLong](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/OptionalLong.html)
- [Oracle Java SE 25 — OptionalDouble](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/OptionalDouble.html)
- [Oracle Java SE 25 — Stream: findFirst, findAny](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html)
