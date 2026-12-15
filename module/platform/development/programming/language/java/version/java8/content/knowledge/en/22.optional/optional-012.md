# Testing Transformation Chains With Absent Data Using Optional (Java 8)

In real-world applications, a transformation chain rarely has complete data at every step. A user might not exist, a user might have no profile, a profile might lack an address, an address might lack a city name, or the city name might contain only whitespace. When data is absent at any step, the program must return the **correct result per contract** instead of throwing an unintended `NullPointerException`.

Java 8's `Optional<T>` helps model a value that **may or may not exist** and composes `map`, `flatMap`, `filter`, `orElse`, `orElseGet`, and `orElseThrow` into readable pipelines. However, using Optional alone is not enough: you must **test every point where data can be absent, the full-data path, invalid values, fallbacks, and mapper behavior**. That is the main topic of this lesson.

The examples below use **Java 8 APIs that remain supported today**, compiling at `--release 8`; methods available only in newer Java releases are excluded from standalone runnable examples.

## 1. Testing Goal: Proving Both Present and Absent Data Paths

Suppose an application needs to display a city from the relationship:

```text
userId
  │
  ▼
find user (may not exist)
  │
  ▼
User.profile (may be null)
  │
  ▼
Profile.address (may be null)
  │
  ▼
Address.city (may be null or blank)
  │
  ▼
trim → drop empty string → uppercase
  │
  ▼
"DA NANG" or "UNKNOWN"
```

One successful run is insufficient to test this chain. A minimal test suite must answer:

- No user: are downstream mappers invoked by mistake?
- User exists but has no profile: does it return the fallback instead of NPE?
- Profile exists but has no address: does `flatMap` continue properly?
- Address exists but city is `null`: how does `map` handle it?
- City has only whitespace: does `filter` drop it?
- Valid city with whitespace: is it normalized properly?
- Normal valid city: is the present-data path preserved intact?
- Is the fallback invoked **at the right time**, especially when computing the fallback is expensive or has side effects?
- Are genuine errors mistakenly turned into "absent data"?

**Principle:** every point capable of producing `Optional.empty()` needs a corresponding test case, alongside a full success path to verify the chain does not always return empty.

## 2. Understanding Optional Precisely Before Writing Tests

`Optional<T>` represents **having exactly one non-null value or having no value**. It is neither a list nor a container for error messages.

| Java 8 API | When Optional holds a value | When Optional is empty |
| --- | --- | --- |
| `Optional.of(x)` | Creates Optional holding `x` if `x != null` | Passing null to `of` throws `NullPointerException` |
| `Optional.ofNullable(x)` | Holds `x` if non-null | Creates empty Optional when `x == null` |
| `Optional.empty()` | Not applicable | Creates empty Optional |
| `map(fn)` | Calls transformation function, wraps result via `ofNullable`-like rule | Does not call `fn`, preserves empty state |
| `flatMap(fn)` | Calls function returning **another Optional**, avoiding nested `Optional<Optional<U>>` | Does not call `fn`, preserves empty |
| `filter(predicate)` | Keeps value if condition is true, otherwise turns empty | Does not call predicate, preserves empty |
| `orElse(value)` | Returns current value | Returns argument `value` |
| `orElseGet(supplier)` | Returns current value, **does not call supplier** | Calls supplier to obtain fallback |
| `orElseThrow(supplier)` | Returns current value | Calls supplier to create exception, then throws it |
| `ifPresent(consumer)` | Invokes consumer | Does not invoke consumer |
| `isPresent()` | `true` | `false` |

From this arise several details that matter greatly when testing:

1. **`map` may return null:** `Optional.of("x").map(s -> null)` yields `Optional.empty()`, without throwing NPE itself due to a null mapper result.
2. **`flatMap` must not return null:** the mapper must return **a non-null Optional object**. `Optional.of("x").flatMap(s -> null)` throws `NullPointerException`.
3. **`orElse` evaluates its argument per Java method-call semantics:** writing `orElse(expensive())` means `expensive()` **still runs** before `orElse` is called, even if the Optional has a value.
4. **`orElseGet` invokes the supplier only when empty**, fitting expensive fallbacks or ones with side effects.
5. **Never call `get()` unconditionally:** `Optional.empty().get()` throws `NoSuchElementException`. Use `orElseThrow(supplier)` when "not found" is genuinely an error to report.
6. **Do not use reference equality `==` between Optionals** to check for empty; use `isPresent()`, `equals`, or the resulting value. `Optional` is a value-based class, so do not rely on object identity.

These rules still hold when Optional sits in the middle of a long transformation chain. Testing must verify the **specification of each step**, rather than assuming a lucky sample didn't throw an exception.

## 3. Designing the Pipeline So Every Absence Point Is Handled Explicitly

A sound implementation at the data-reading boundary starts with `Optional.ofNullable(...)` and has potentially absent getters return `Optional<...>`:

```java
// Illustrative, depending on User, Profile, Address classes in Section 4.
String label = Optional.ofNullable(USERS.get(id))
    .flatMap(User::getProfile)
    .flatMap(Profile::getAddress)
    .map(Address::getCity)
    .map(String::trim)
    .filter(city -> !city.isEmpty())
    .map(city -> city.toUpperCase(Locale.ROOT))
    .orElse("UNKNOWN");
```

Step-by-step reading in exact order:

- `USERS.get(id)` may return null, so `ofNullable` is used at the boundary.
- `User::getProfile` returns `Optional<Profile>`, so **`flatMap`** is used to avoid `Optional<Optional<Profile>>`.
- `Profile::getAddress` returns `Optional<Address>`, continuing with **`flatMap`**.
- `Address::getCity` returns `String` (possibly null), so **`map`** is used. If city is null, the result becomes an empty Optional.
- `String::trim` runs only when city is present; if absent, there is no NPE during trimming.
- `filter(city -> !city.isEmpty())` rejects empty strings after trimming. Unicode whitespace characters follow distinct rules; if all Unicode whitespace kinds must be detected, choose an appropriate normalization policy rather than treating `trim` as a complete Unicode analyzer.
- `toUpperCase(Locale.ROOT)` produces consistent casing independent of the OS default locale.
- `orElse("UNKNOWN")` is the final fallback; for a cheap string constant, `orElse` is appropriate.

**Do not confuse a pipeline that does not throw NPE with a business-correct pipeline:** if an address is missing and the user needs the message "no address yet" distinct from "user does not exist", a shared `"UNKNOWN"` fallback loses the reason for absence. In that case, use a more detailed result model rather than collapsing every branch into the same `Optional.empty`.

## 4. Runnable Example: Testing Absence at Every Step

The program below creates a small `User → Profile → Address → city` domain and runs a **seven-case test table**. Each data entry simulates a different missing-information scenario without requiring a database or libraries outside the JDK.

File **`OptionalChainTest.java`**:

```java
import java.util.*;
import java.util.concurrent.atomic.AtomicInteger;

public class OptionalChainTest {
    static final class Address {
        private final String city;

        Address(String city) { this.city = city; }

        String getCity() { return city; }
    }

    static final class Profile {
        private final Address address;

        Profile(Address address) { this.address = address; }

        Optional<Address> getAddress() {
            return Optional.ofNullable(address);
        }
    }

    static final class User {
        private final Profile profile;

        User(Profile profile) { this.profile = profile; }

        Optional<Profile> getProfile() {
            return Optional.ofNullable(profile);
        }
    }

    static final Map<String, User> USERS = new HashMap<>();

    static {
        USERS.put("no-profile", new User(null));
        USERS.put("no-address", new User(new Profile(null)));
        USERS.put("null-city",
            new User(new Profile(new Address(null))));
        USERS.put("blank-city",
            new User(new Profile(new Address("   "))));
        USERS.put("ok",
            new User(new Profile(new Address("  da nang  "))));
        USERS.put("exact",
            new User(new Profile(new Address("hanoi"))));
    }

    static String cityLabel(String id) {
        return Optional.ofNullable(USERS.get(id))
            .flatMap(User::getProfile)
            .flatMap(Profile::getAddress)
            .map(Address::getCity)
            .map(String::trim)
            .filter(city -> !city.isEmpty())
            .map(city -> city.toUpperCase(Locale.ROOT))
            .orElse("UNKNOWN");
    }

    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    public static void main(String[] args) {
        String[] cases = {
            "absent", "no-profile", "no-address",
            "null-city", "blank-city", "ok", "exact"
        };

        String[] expected = {
            "UNKNOWN", "UNKNOWN", "UNKNOWN",
            "UNKNOWN", "UNKNOWN", "DA NANG", "HANOI"
        };

        for (int i = 0; i < cases.length; i++) {
            String actual = cityLabel(cases[i]);
            check(expected[i].equals(actual), "case=" + cases[i]);
            System.out.println(cases[i] + " -> " + actual);
        }

        AtomicInteger calls = new AtomicInteger();
        String result = Optional.<User>empty()
            .flatMap(user -> {
                calls.incrementAndGet();
                return user.getProfile();
            })
            .map(profile -> "unreachable")
            .orElse("UNKNOWN");

        check("UNKNOWN".equals(result) && calls.get() == 0,
              "empty chain should skip mapper");

        System.out.println("emptyMapperCalls=" + calls.get());
        System.out.println("PASS");
    }
}
```

Compile/run on Java 8 or newer:

```bash
javac -encoding UTF-8 OptionalChainTest.java
java OptionalChainTest
```

Verified output:

```text
absent -> UNKNOWN
no-profile -> UNKNOWN
no-address -> UNKNOWN
null-city -> UNKNOWN
blank-city -> UNKNOWN
ok -> DA NANG
exact -> HANOI
emptyMapperCalls=0
PASS
```

### Reading Results as a Matrix

| Case | Step causing data absence | Expected result |
| --- | --- | --- |
| `absent` | `USERS.get(id) == null`, `ofNullable` yields empty | `UNKNOWN` |
| `no-profile` | `User::getProfile` returns empty | `UNKNOWN` |
| `no-address` | `Profile::getAddress` returns empty | `UNKNOWN` |
| `null-city` | `Address::getCity` returns null, `map` turns into empty | `UNKNOWN` |
| `blank-city` | `trim` yields `""`, `filter` removes | `UNKNOWN` |
| `ok` | All steps present, trimmed and uppercased | `DA NANG` |
| `exact` | Valid value without extra whitespace | `HANOI` |

The line `emptyMapperCalls=0` proves another property: when Optional is empty, the mapper **is not invoked**. That is intentional side-effect verification in a test. In production code, keep mappers pure and avoid relying on side effects for business logic.

### Why Assert Against Expected Instead of Just Printing Results?

A program containing only `System.out.println` does not automatically signal a failure when output changes. `check(...)` throws `AssertionError` immediately upon mismatch with expected. Printing `PASS` occurs only after **all cases** pass their conditions.

In real projects, use a test framework like JUnit to split cases into independent tests, report failing cases, and run automatically in CI. This program uses plain Java to **run with zero build/test library dependencies**.

## 5. Absent Data Propagates Through the Chain Without Calling Downstream Functions

Consider a chain consisting of:

```text
Optional<User>
   .flatMap(getProfile)
   .flatMap(getAddress)
   .map(getCity)
   .map(trim)
   .filter(notBlank)
   .map(upperCase)
```

When a step produces `Optional.empty()`, all downstream `map`, `flatMap`, and `filter` steps **do not call their corresponding mapper/predicate**. The entire chain keeps returning empty until a terminal step like `orElse`/`orElseGet`/`orElseThrow`.

Good testing approach:

1. Construct an empty Optional right before the step under test.
2. Pass a mapper with a test-only counter and run the pipeline.
3. Assert the counter equals 0.
4. Assert the final result matches the fallback or empty per contract.
5. With a present Optional, assert the mapper runs the expected number of times and the result is accurate.

Example from Section 4's program:

```java
// Excerpt from OptionalChainTest.java, not a standalone file.
AtomicInteger calls = new AtomicInteger();
String result = Optional.<User>empty()
    .flatMap(user -> {
        calls.incrementAndGet();
        return user.getProfile();
    })
    .map(profile -> "unreachable")
    .orElse("UNKNOWN");
```

We can verify `calls.get() == 0`. **There is no need to inject intentional `null` dereferences into production mappers** to test for NPE; a controlled counter in tests expresses it more clearly without adding unwanted behavior to the real system.

## 6. map or flatMap? Tests Must Distinguish Nested Optional Results

`map` takes a function `T → U` and returns `Optional<U>`. When the mapper already returns `Optional<U>`, using `map` creates the nested structure **`Optional<Optional<U>>`**.

`flatMap` takes a function `T → Optional<U>` and returns **`Optional<U>`**. It avoids nested Optionals.

```java
// Illustrative when parsePositive(String) already exists.
Optional<Optional<Integer>> nested =
    Optional.of("8").map(OptionalParsingMatrixDemo::parsePositive);

Optional<Integer> flat =
    Optional.of("8").flatMap(OptionalParsingMatrixDemo::parsePositive);
```

Illustrative values:

```text
nested=Optional[Optional[8]]
flat=Optional[8]
```

**Test cases needed:** valid data, invalid data returning empty, empty input ensuring mapper does not run, and a `flatMap` mapper returning an **invalid null**. Do not test only the happy path while skipping the mapper's contract.

### map May Return Null, flatMap Must Return a Non-Null Optional

Keep in mind two snippets with different behaviors:

```java
// map: null from mapper is converted into Optional.empty().
Optional<String> a =
    Optional.of("abc").map(s -> (String) null);

// flatMap: mapper returning null violates the contract.
Optional<String> b =
    Optional.of("abc")
        .flatMap(s -> (Optional<String>) null);
```

The second snippet throws `NullPointerException`; variable `b` receives no value. This **is not a valid way to represent missing data**. A mapper used with `flatMap` must return `Optional.empty()` when absent instead of returning null.

Do not write:

```java
// WRONG: getProfile already returns Optional<Profile>.
Optional<Optional<Profile>> nestedProfile =
    Optional.of(user).map(User::getProfile);
```

unless you genuinely want a nested Optional. In multi-layer transformation pipelines, `flatMap(User::getProfile)` is almost always what you want.

## 7. Runnable Example: Testing Conversions That May Fail

Another scenario is when input may be missing, blank, or hold no valid convertible value. From `String` to a positive integer, we define an illustrative policy:

- Input is null → empty Optional.
- Input parses as a positive integer → Optional holding the number.
- Input is 0, negative, blank, or non-numeric → empty Optional per the **example policy**.

**Semantic warning:** in real applications, "not submitted" and "malformed submission" may require two distinct error types. Here we **intentionally choose** a policy treating both as failing to obtain a valid number in order to demonstrate `flatMap`. Do not blindly apply this error-merging policy to APIs requiring specific validation errors.

File **`OptionalParsingMatrixDemo.java`**:

```java
import java.util.*;
import java.util.concurrent.atomic.AtomicInteger;

public class OptionalParsingMatrixDemo {
    static Optional<Integer> parsePositive(String raw) {
        try {
            int value = Integer.parseInt(raw.trim());
            return value > 0
                ? Optional.of(value) : Optional.empty();
        } catch (NumberFormatException ex) {
            return Optional.empty();
        }
    }

    static Optional<Integer> convert(String raw) {
        return Optional.ofNullable(raw)
            .flatMap(OptionalParsingMatrixDemo::parsePositive);
    }

    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    public static void main(String[] args) {
        String[] cases = {null, " 8 ", "0", "-4", "xyz", "  "};

        String[] expected = {
            "Optional.empty", "Optional[8]", "Optional.empty",
            "Optional.empty", "Optional.empty", "Optional.empty"
        };

        for (int i = 0; i < cases.length; i++) {
            Optional<Integer> actual = convert(cases[i]);
            check(expected[i].equals(actual.toString()),
                  "case=" + cases[i]);
            System.out.println("raw=" + cases[i] + " -> " + actual);
        }

        Optional<Optional<Integer>> nested =
            Optional.of("8")
                .map(OptionalParsingMatrixDemo::parsePositive);
        Optional<Integer> flat =
            Optional.of("8")
                .flatMap(OptionalParsingMatrixDemo::parsePositive);

        check("Optional[Optional[8]]".equals(nested.toString()),
              "nested");
        check(Optional.of(8).equals(flat), "flat");

        AtomicInteger parseCalls = new AtomicInteger();
        Optional<Integer> empty = Optional.<String>empty()
            .flatMap(s -> {
                parseCalls.incrementAndGet();
                return parsePositive(s);
            });

        check(!empty.isPresent() && parseCalls.get() == 0,
              "skip parser on absent source");

        System.out.println("nested=" + nested);
        System.out.println("flat=" + flat);
        System.out.println("emptyParseCalls=" + parseCalls.get());
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 OptionalParsingMatrixDemo.java
java OptionalParsingMatrixDemo
```

Verified output:

```text
raw=null -> Optional.empty
raw= 8  -> Optional[8]
raw=0 -> Optional.empty
raw=-4 -> Optional.empty
raw=xyz -> Optional.empty
raw=   -> Optional.empty
nested=Optional[Optional[8]]
flat=Optional[8]
emptyParseCalls=0
PASS
```

In this example, `Optional.toString()` is used for **display and illustration**. In regular tests, prefer `Optional.equals` or comparing unwrapped values with fallbacks rather than depending on string formatting. For example:

```java
// Excerpt assuming convert(String) is already defined.
if (!Optional.of(8).equals(convert(" 8 "))) {
    throw new AssertionError("positive parse failed");
}
if (convert("xyz").isPresent()) {
    throw new AssertionError("invalid number should be rejected");
}
```

This expresses the contract more clearly than "the printed string must match every bracket".

### Checking Overflow and Edge Cases

`Integer.parseInt` throws `NumberFormatException` when a string looks numeric yet exceeds the `int` range. Under the example policy, that exception becomes empty; if business logic needs to report **"out of range"**, return a more detailed result type.

Do not assume `trim()` handles every kind of Unicode whitespace. For internationalization requirements, test Unicode whitespace and select normalization APIs/strategies matching your target Java version. For currency, identifiers, and legally sensitive data, distinguishing **missing, invalid, and valid** usually outweighs Optional convenience.

## 8. Testing Fallbacks: orElse and orElseGet Do Not Share the Same Cost

This is a subtle bug because **return values can look identical**, while side effects or computation costs differ.

Compare:

```java
// In a context where present and generate(...) are defined.
String a = present.orElse(generate(counter));
String b = present.orElseGet(() -> generate(counter));
```

- In `orElse(generate(counter))`, Java evaluates the argument `generate(counter)` **before calling** `orElse`. The counter increments even when Optional is present.
- In `orElseGet(() -> generate(counter))`, we pass a **Supplier**, and the Supplier runs only if Optional is empty.
- For constant fallbacks like `orElse("UNKNOWN")`, there is no significant computation, so `orElse` remains accurate and readable.

A test asserting only `a.equals("READY")` and `b.equals("READY")` will **miss the difference above**. Therefore, test the fallback invocation count for both present and empty states.

## 9. Runnable Example: Fallback, Exception, and Null Mapper

File **`OptionalFallbackTest.java`**:

```java
import java.util.*;
import java.util.concurrent.atomic.AtomicInteger;

public class OptionalFallbackTest {
    static String generate(AtomicInteger counter) {
        counter.incrementAndGet();
        return "GENERATED";
    }

    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    public static void main(String[] args) {
        Optional<String> present = Optional.of("READY");
        AtomicInteger eagerCalls = new AtomicInteger();
        AtomicInteger lazyCalls = new AtomicInteger();

        String eager = present.orElse(generate(eagerCalls));
        String lazy = present.orElseGet(
            () -> generate(lazyCalls));

        check("READY".equals(eager) && eagerCalls.get() == 1,
              "orElse evaluates argument eagerly");
        check("READY".equals(lazy) && lazyCalls.get() == 0,
              "orElseGet supplier must be lazy");

        AtomicInteger emptyCalls = new AtomicInteger();
        String missing = Optional.<String>empty()
            .orElseGet(() -> generate(emptyCalls));

        check("GENERATED".equals(missing)
            && emptyCalls.get() == 1, "missing fallback");

        boolean exceptionCaught = false;
        try {
            Optional.<String>empty().orElseThrow(
                () -> new IllegalStateException("missing value"));
        } catch (IllegalStateException e) {
            exceptionCaught = "missing value".equals(e.getMessage());
        }
        check(exceptionCaught, "expected exception");

        boolean ofNullThrows = false;
        try {
            Optional.of((String) null);
        } catch (NullPointerException e) {
            ofNullThrows = true;
        }
        check(ofNullThrows, "of(null) must throw");

        check(!Optional.ofNullable((String) null).isPresent(),
              "ofNullable null should be empty");

        Optional<String> nullMapped =
            Optional.of("abc").map(s -> (String) null);
        check(!nullMapped.isPresent(),
              "map returning null produces empty");

        boolean flatMapNullThrows = false;
        try {
            Optional.of("abc")
                .flatMap(s -> (Optional<String>) null);
        } catch (NullPointerException e) {
            flatMapNullThrows = true;
        }
        check(flatMapNullThrows,
              "flatMap mapper must return non-null Optional");

        System.out.println("eager=" + eager +
                           ", calls=" + eagerCalls.get());
        System.out.println("lazy=" + lazy +
                           ", calls=" + lazyCalls.get());
        System.out.println("missing=" + missing +
                           ", calls=" + emptyCalls.get());
        System.out.println("orElseThrowCaught=" + exceptionCaught);
        System.out.println("ofNullThrows=" + ofNullThrows);
        System.out.println("nullMappedPresent=" + nullMapped.isPresent());
        System.out.println("flatMapNullThrows=" + flatMapNullThrows);
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 OptionalFallbackTest.java
java OptionalFallbackTest
```

Exact output:

```text
eager=READY, calls=1
lazy=READY, calls=0
missing=GENERATED, calls=1
orElseThrowCaught=true
ofNullThrows=true
nullMappedPresent=false
flatMapNullThrows=true
PASS
```

The assertions cover five groups of behaviors:

1. **Eager fallback:** `orElse(generate(...))` calls the method even when `"READY"` is present.
2. **Lazy fallback:** `orElseGet(...)` does not invoke the Supplier when present and invokes it once when empty.
3. **Reporting missing data by exception:** `orElseThrow(() -> new IllegalStateException(...))` throws an intentional exception when empty.
4. **Creating Optional from null:** `Optional.of(null)` throws NPE, `Optional.ofNullable(null)` returns empty.
5. **Mapper returning null:** `map` produces empty, whereas `flatMap` throws NPE per contract.

**Do not equate these exceptions with "absent data":** `flatMap` throwing NPE because a mapper returned null is an implementation bug, not a way to use Optional to indicate not found.

## 10. Designing a Test Matrix for Multi-Layer Pipelines

You do not need to hand-write hundreds of independent tests. Build a **state table** based on absence points and target outputs, then turn each row into a test case.

Example for Section 4's pipeline:

| Test group | Input/Fake to set up | Expected | Additional assertion |
| --- | --- | --- | --- |
| Empty source | No user for ID | `UNKNOWN` | Downstream getters never run |
| Missing layer 1 | User without profile | `UNKNOWN` | Address is not accessed |
| Missing layer 2 | Profile without address | `UNKNOWN` | City is not accessed |
| Missing final value | Address with city = null | `UNKNOWN` | `trim` is not called |
| Empty after normalization | City = whitespace-only string | `UNKNOWN` | `filter` discards value |
| Valid needing normalization | City with spaces, lowercase | `DA NANG` | Correct final value |
| Already valid data | City = `hanoi` | `HANOI` | Not turned into empty |
| `flatMap` mapper bug | Mapper returns null instead of Optional | NPE | Verify exact exception type |
| `map` mapper returns null | Mapper returns null | Empty | No NPE at map step |
| Fallback when present | Optional has value | Original value | `orElseGet` does not run |
| Fallback when empty | Optional is empty | Fallback value | Supplier is called |
| orElseThrow when empty | Optional is empty | Business exception | Exact type and message |
| Present in chain, filter fails | Present, predicate false | Empty/fallback | Downstream map after filter does not run |
| Present in chain, filter passes | Present, predicate true | Transformed result | Value preserved accurately |

**Note on fixture construction:** independent cases should have isolated data—avoid sharing mutable objects where one test mutates an object and accidentally breaks another test. With simulated `Map` data as in the example, pick immutable values per case, or reset fixtures before each test in your test framework.

### Do Not Use Only a Single Null Input to "Prove" the Entire Chain

`Optional.ofNullable(null)` turns empty right at the source. That case **does not test** whether `User::getProfile` or `Profile::getAddress` handles missing data properly, because those getters are never invoked. You must explicitly construct **a present user with a null profile**, and **a present profile with a null address**.

Conversely, a case with all fields present proves none of the absent branches. The two extremes "all present" and "empty source" are insufficient for deep chains.

## 11. Transformation Chains Must Separate "Not Found", "Invalid", and "System Error"

`Optional.empty()` usually fits the case of **a valid value that does not exist**. It does not carry information about reasons or exceptions on its own.

These three situations may require three distinct treatments:

| Situation | Meaning | Appropriate representation |
| --- | --- | --- |
| User not found by ID | Can be a valid "absent" result | `Optional<User>` |
| User entered malformed code | Validation error with specific message | Return a result type carrying errors or throw a layer-defined exception |
| Database lost connection | Infrastructure failure, not "user absent" | Propagate/wrap contextual exception, handle at proper layer |

If you write:

```java
// Anti-example code, avoid when exceptions signal system errors.
try {
    return Optional.ofNullable(repository.findById(id));
} catch (Exception ex) {
    return Optional.empty(); // Conflates DB error with not found!
}
```

then tests passing on "not found" fail to detect that the application is **hiding real errors**. Write tests for dependency exceptions and verify the handling layer responds properly—logging, propagating, or translating per contract—rather than returning a fake success fallback.

In Section 7's `parsePositive` example, converting `NumberFormatException` to empty is an **explicit illustrative decision**; if the application needs to tell users "invalid format", preserve informative validation results instead of using Optional for every state.

### A Generic Fallback Can Mask Bad Data

`orElse("UNKNOWN")` can work for a UI needing a generic label, yet should not be used as the answer for every business API if API consumers need to know **no user**, **missing address**, or **invalid address**. Testing fallbacks must start from the **business contract** first, and only then check whether the Optional chain runs.

## 12. Testing Strategies That Catch Subtle Bugs

### 12.1. Table-Driven Tests

The `cases[]` and `expected[]` arrays in `OptionalChainTest` demonstrate data-driven testing:

```java
// Illustrative based on OptionalChainTest.java in Section 4.
for (int i = 0; i < cases.length; i++) {
    String actual = cityLabel(cases[i]);
    check(expected[i].equals(actual), "case=" + cases[i]);
}
```

In JUnit, this becomes a parameterized test with clear case names. Always include the failing case in assertion messages so diagnostics do not depend on execution order.

### 12.2. Checking Callback Invocation Counts

To verify "skip downstream steps when missing", use a counter or test double:

```java
// Short example; uses a counter strictly to verify behavior.
AtomicInteger calls = new AtomicInteger();
Optional<String> result = Optional.<String>empty()
    .map(s -> {
        calls.incrementAndGet();
        return s.trim();
    });
if (calls.get() != 0 || result.isPresent()) {
    throw new AssertionError("mapper should be skipped");
}
```

For `orElseGet`, test that the callback runs 0 times when present and 1 time when empty. For `orElseThrow`, when Optional is present, the exception-creating Supplier is not invoked; when empty, it is evaluated.

### 12.3. Checking Exception Type and Error Details

If the contract requires throwing an exception when data is missing, do not assert only "some exception was thrown". Verify the type and required message/cause. For instance, `OptionalFallbackTest` explicitly checks for `IllegalStateException` containing `"missing value"`; if `NullPointerException` were thrown accidentally, the test must fail.

### 12.4. Testing Boundary Values

Depending on the conversion type, include:

- `null`, empty strings, whitespace-only strings, strings with leading/trailing whitespace.
- Valid min/max boundary values, out-of-range values, and negative signs.
- Letter casing and locale if the pipeline normalizes characters.
- Strings overflowing `Integer.parseInt`.
- Inputs with duplicate elements or multiple records sharing a key, if the pipeline also involves searching.

Define an expected outcome for each case. Never feed random inputs without an oracle and treat "didn't crash" as passing.

### 12.5. Testing Both Output and Behavior

With Optional, two implementations can return the same final String while incurring very different costs. For example, `orElse(expensive())` and `orElseGet(() -> expensive())` typically return the same string when present, yet differ in how many times `expensive` runs. Good tests check **both output content and whether callbacks ran**.

Conversely, do not over-specify internal implementation details outside the contract. If an implementation changes how internal methods are called while keeping outputs and promised side effects intact, tests should not break needlessly.

## 13. When to Use Optional Outside Transformation Chains?

### Optional at Value-Returning Boundaries

`Optional<T>` suits methods returning a single value that **may normally not exist**:

```java
// Illustrative signature styles; actual methods supplied by application.
Optional<User> findUserById(String id);
Optional<Address> findShippingAddress(User user);
```

Callers are forced to account for present/empty via transformations or fallbacks. Avoid **returning null instead of Optional.empty()** from a method with return type `Optional<T>`, since `flatMap` requires mappers to return non-null Optionals.

### Optional Is Not a Replacement for Every Nullable Type

Do not automatically turn every entity field, method parameter, network record, JSON field, or collection into `Optional` without examining serialization contracts, ORMs, and frameworks in use. Java `Optional` is primarily useful for **method return types that may have no result**; it does not mean everywhere in a data model must store Optionals.

When there are multiple failure reasons, use a result structure that explicitly represents those reasons. For collections with zero elements, an **empty collection** is usually clearer than `Optional<List<T>>` when "no list" and "empty list" do not need to be distinguished.

### Primitive Optionals

Java 8 includes `OptionalInt`, `OptionalLong`, and `OptionalDouble` to represent present/absent primitive numbers without boxing like `Optional<Integer>`. However, those types do not have the exact same suite of methods as generic `Optional<T>`, e.g., there is no generic `flatMap` on them in Java 8. When writing tests, do not assume every Optional shares the same API.

## 14. Anti-Patterns in Code and Tests

| Anti-pattern | Why it is dangerous | Alternative |
| --- | --- | --- |
| `Optional.of(nullable)` | NPE if nullable is null | `Optional.ofNullable(nullable)` or genuinely ensure non-null |
| Unchecked `optional.get()` in pipeline | `NoSuchElementException` when empty | `map/flatMap/orElseThrow(supplier)` per contract |
| `optional.isPresent() ? optional.get() : ...` at every step | Reverts to deep `if` trees, repetitive logic | Use `map/flatMap/filter` when expressive |
| Using `map` with a function returning Optional | Produces `Optional<Optional<U>>` | `flatMap` |
| Returning null from a `flatMap` mapper | Throws NPE | Return `Optional.empty()` |
| Assuming `map(fn)` with `fn` returning null stays present | Actually becomes empty | Write tests and define null policy |
| Using `orElse(expensive())` when frequently present | Method still executes, wasting resources/side effects | `orElseGet(() -> expensive())` |
| Testing only when all fields are present | Misses intermediate empty branches | Build cases missing each layer |
| Testing only a null source | Deep getters were never called | Test present upstream with missing downstream |
| Asserting only "no exception thrown" | Broken logic returning empty still passes | Assert expected value or specific exception |
| Catching every exception and returning Optional.empty() | Hides system errors as missing data | Separate not-found from exceptional outcomes |
| Comparing `Optional.empty() == other` | Value-based class makes no identity promise | `equals`, `isPresent`, final value |
| Reusing mutable fixtures across tests | One case affects another | Create isolated fixtures or reset cleanly |
| Using Optional APIs from newer Java versions in Java 8 code | Fails to compile on Java 8 | Use Java 8's `isPresent` and `orElseThrow(Supplier)` |

Specifically, methods such as `Optional.isEmpty()` or `Optional.stream()` are not Java 8 APIs. They exist in newer Java releases, yet **cannot be used when compiling with `--release 8`**. To keep this lesson consistent with the Java 8 scope, all standalone runnable programs use only methods available since Java 8—not because newer APIs are deprecated.

## 15. Checklist for Code Review or CI

Before considering an Optional pipeline sufficiently tested, verify:

- [ ] At least **one success case** with values present at all layers.
- [ ] An absent-source case.
- [ ] A case for **each potentially absent layer**, while prior layers hold data.
- [ ] A null final value case and an invalid post-normalization value case if business rules require.
- [ ] Explicit expected outcome per case; tests throw AssertionError/fail assertion when wrong.
- [ ] `flatMap` mappers always return non-null Optional; contract tests protect complex implementations.
- [ ] Tests cover the difference between `map` returning null and `flatMap` returning null.
- [ ] Tests confirm callbacks do not execute when Optional is empty.
- [ ] Tests verify present/empty fallbacks, including Supplier call counts where relevant.
- [ ] For `orElseThrow`, verify exception type and error details per API contract.
- [ ] Distinguish "not found" from "invalid input/infrastructure error"; do not silently swallow all exceptions.
- [ ] Test data does not depend on mutable state from other tests.
- [ ] No APIs newer than Java 8 are used in Java 8 build targets.
- [ ] Tests run in build/CI under the project's actual configuration.

This list does not require creating a separate test file for every checkbox. You can use parameterized tests, case tables, or fixture helpers; what matters is that **each branch has a clear expected outcome and failure signal**.

## 16. Practice Exercises

**Exercise 1 — Missing postal code.** Given `Customer → ShippingAddress → zipCode`, each layer may be absent. Write a pipeline returning `"N/A"` if any layer is missing. Normalize `zipCode` with `trim` before accepting. Write cases: missing Customer, missing ShippingAddress, null zipCode, blank zipCode after trim, and valid zipCode.

**Hint:** `Optional.ofNullable(customer).flatMap(Customer::getShippingAddress).map(ShippingAddress::getZipCode).map(String::trim).filter(s -> !s.isEmpty()).orElse("N/A")`, where `getShippingAddress` is defined to return `Optional<ShippingAddress>`.

**Exercise 2 — Expensive fallback.** Given `Optional<String> cachedName` and method `loadNameFromDatabase()`. Write code querying the database only when the cache is empty. Create a fake database counting calls; test present = 0 calls, empty = 1 call.

**Guided answer:** `cachedName.orElseGet(() -> loadNameFromDatabase())`. Avoid `orElse(loadNameFromDatabase())` to prevent eager invocation.

**Exercise 3 — Distinguishing "not found" from "error code".** A product-code lookup accepts a string. A null string means "not provided"; a malformed string is a validation error; a valid code with no matching product means "not found". Should you return `Optional<Product>` for **all three situations**?

**Answer:** not by default. Optional fits "not found", whereas validation errors should be represented or thrown under a separate contract. Tests must assert the exact error message.

**Exercise 4 — Mapper returning null.** Given:

```java
// Illustrative snippet.
Optional<String> a =
    Optional.of("x").map(s -> (String) null);
```

Question: Is `a` present? What happens if you replace `map` with `flatMap(s -> (Optional<String>) null)`?

**Answer:** `a` is empty; switching to `flatMap` returning null throws `NullPointerException` for violating the mapper contract.

**Exercise 5 — What is missing from the current tests?** An application tests only:

```text
findUser("valid-id") → has User, Profile, Address, valid city
findUser("absent")   → no User
```

**Answer:** it has not tested **User present yet Profile absent**, **Profile present yet Address absent**, **null or blank city**, and fallback/callback behavior. Those cases cannot be inferred from just the two inputs above.

## 17. Self-Check Questions

**1. Why does `.map(String::trim)` not throw NPE when Optional is empty even though there is no String?**  
Because the mapper is not invoked when the Optional is empty; the result stays `Optional.empty`.

**2. Can you return null from a function used in `flatMap` to indicate not found?**  
No. The function must return `Optional.empty()` when absent; returning null throws NPE.

**3. In `Optional.of("x").map(s -> null)`, what is the result?**  
`Optional.empty`, because `map` treats a null mapper result as an absent value.

**4. Why can `orElse(expensive())` cause unnecessary database access?**  
Because the `expensive()` argument is evaluated before calling `orElse`, regardless of whether Optional is present or empty. `orElseGet` takes a Supplier and invokes it only when empty.

**5. Why does testing only a non-existent user fail to prove a pipeline is safe when address is absent?**  
Because when the user is absent, `flatMap(User::getProfile)` does not execute; the branch where User and Profile exist yet Address is missing remains untested.

**6. Should `NumberFormatException` always be converted to `Optional.empty`?**  
No. Do so only if that is an intentional business contract. When validation errors must be reported, preserve error details.

**7. If an Optional has a value and `orElseThrow(supplier)` is called, does the exception-creating Supplier run?**  
No. It runs only when the Optional is empty.

**8. Is `Optional.equals` better than reference comparison `==`?**  
Yes. Optional is value-based; value/presence semantics equality is what should be checked.

## Official Documentation

- [Java SE 8 — Optional](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Optional.html): `of`, `ofNullable`, `empty`, `map`, `flatMap`, `filter`, `orElse`, `orElseGet`, `orElseThrow(Supplier)`, `ifPresent`, and `isPresent`.
- [Java SE 8 — java.util.function](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/package-summary.html): `Function`, `Predicate`, `Supplier`, `Consumer` used in transformation chains.
- [Java SE 8 — Objects](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Objects.html): non-null checking principles and helper methods.
- [Java SE 8 — Integer.parseInt](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Integer.html#parseInt-java.lang.String-): parsing strings to integers and `NumberFormatException`.

**Key takeaway:** good Optional testing tests **data flow and absence boundaries**. Construct missing data at each layer, assert downstream callbacks are skipped at the right time, distinguish `map` from `flatMap`, check eager/lazy fallbacks, and never use `Optional.empty()` to mask arbitrary errors. A transformation chain is trustworthy only when both the success path and every absent-data branch have clear expected outcomes.
