# Relationship Between Lazy Constants, `final`, and JVM Optimizations

`final` and lazy constants both aim for a stable value, yet they solve two different problems. `final` specifies that a variable or field can only be assigned once. A lazy constant allows deferring value creation until first access, then preserving that value. When appropriate conditions are met, the JVM can treat the lazy constant's content as a constant to perform optimizations similar to those for `final` fields.

In Java 26, lazy constants are introduced via JEP 526 as a **second preview API**. Three layers should be kept distinct: Java language rules for `final`, the safe initialization mechanism of `LazyConstant`, and the optimizations the JIT can perform at runtime.

## 1. `final` Does Not Mean a Compile-Time Constant or Deep Immutability

A `final` variable can only be assigned once. Once assigned, the variable retains that value. If the variable holds a reference to an object, the reference cannot point to another object, though the internal state of the object can still change.

```java
static final int MAX_RETRIES = 3;
static final String REGION = "ap-southeast-1";

static final List<String> ALLOWED_REGIONS =
        new ArrayList<>(List.of("ap-southeast-1"));

// Valid: the ALLOWED_REGIONS reference does not change,
// but the contents of the list can still be modified.
static void addRegion(String region) {
    ALLOWED_REGIONS.add(region);
}
```

The Java Language Specification also defines the concept of a **constant variable**. A variable belongs to this category only when it simultaneously:

- Is declared `final`.
- Has a primitive type or `String`.
- Is initialized with a constant expression.

Thus, `MAX_RETRIES` and `REGION` are constant variables. A field like `static final Pattern EMAIL = Pattern.compile(...)` or `static final Parser PARSER = new Parser()` is not a constant variable, even with the `final` keyword.

This distinction matters because the Java compiler can inline the value of a constant variable into the bytecode of classes that use it. If a library changes a constant's value but dependent applications are not recompiled, those applications may continue using the old value embedded in bytecode. A `final` field referencing an object created at runtime does not follow this constant-inlining rule.

## 2. `final` Fields Are Usually Initialized Eagerly

An ordinary `final` field must receive its value during object construction or class initialization. This fits when the value is certain to be used, but can incur unnecessary overhead if the object is expensive to create and some execution paths never use it.

```java
public final class ParserProvider {
    // Parser is created when ParserProvider is initialized.
    private static final Parser PARSER = new Parser();

    public static Parser parser() {
        return PARSER;
    }
}
```

For an instance `final` field, initialization cost occurs every time an instance containing that field is created. For a `static final` field, the cost occurs when the class is initialized. The `final` keyword itself does not defer either of these moments.

You can write lazy initialization manually using a mutable field and synchronization, but then you must manually manage the uninitialized state, concurrent access, and safe publication. A mutable field also does not provide the JVM with the same stability guarantee as a value set at most once.

## 3. Lazy Constants Combine Lazy Initialization with Set-Once Values

Java 26 provides `java.lang.LazyConstant<T>`, a type holding content computed from a `Supplier`. Creating the holder does not run the computation. The first call to `get()` runs the computing function and sets the content; subsequent calls receive the already-set content.

```java
public final class ParserProvider {
    private static final LazyConstant<Parser> PARSER =
            LazyConstant.of(Parser::new);

    private ParserProvider() {
    }

    public static Parser parser() {
        return PARSER.get();
    }
}
```

`LazyConstant` resides in `java.lang`, so no separate import is needed. The example assumes the application has a `Parser` class with a no-arg constructor.

Here there are two layers of `final` and stability:

1. The `PARSER` field is `static final`, so the reference to the holder cannot be replaced after class initialization.
2. The content inside the holder is initially absent. Once `PARSER.get()` computes and successfully sets the content, that content cannot be replaced by another value.

This combination resolves the tension between **creation time** and **stability after creation**. Applications can defer an expensive parser without writing a mutable cache field to store the result.

### Thread Safety Under Concurrent Access

`LazyConstant` guarantees that initialization is atomic and the computing function runs at most once for a successful initialization. If multiple threads call `get()` simultaneously while the content is absent, one thread runs the computing function; the remaining threads wait until initialization completes and then receive the same content.

The computation and content initialization have a *happens-before* relationship with reads of the initialized content. Consequently, the created object and its `final` fields are safely published to other threads. The computing function runs on the thread calling `get()`. If the computing function blocks indefinitely, other threads waiting on the same holder may also wait indefinitely; the API does not provide a timeout or cancellation mechanism for the computation.

Do not create circular dependency graphs among lazy constants. If a holder's computing function calls back into that same holder directly or indirectly, recursive initialization will fail. `null` content is also invalid; if business logic needs to represent an optional value, hold an `Optional<T>` as the content.

## 4. How Does the JVM Optimize Lazy Constants?

**Constant folding** is an optimization that replaces a read or expression whose value is known with that value itself, potentially eliminating unnecessary memory reads. Two cases should be distinguished:

- **At Java compile time:** `javac` can embed constant variables into bytecode according to language rules.
- **At runtime:** the JIT can analyze execution paths and perform constant folding for certain `final` fields, lazy constants, and supported data structures. This is a runtime optimization, not `javac` turning every `final` field into a constant.

A lazy constant's content is only eligible for constant-folding optimizations when the JVM can trace a trusted reference path starting from a `static final` field to the lazy constant. This path can be a direct reference or traverse trusted fields such as `static final` fields, record fields, or `final` instance fields in hidden classes. Placing the holder in a `static final` field as in the example above is therefore meaningful for optimization eligibility.

Once a lazy constant has been initialized, the JVM can substitute the observed content for subsequent reads of the content. From there, the JIT can combine constant folding with other optimizations. However, the specification permits the JVM to perform this optimization; it does not guarantee that every JVM, every code path, or every call will be optimized. Do not infer that merely adding `LazyConstant` will definitely make an application faster.

A lazy constant also does not make the held object deeply immutable. The holder prevents replacing the content after initialization, yet the content itself can be a mutable object such as an `ArrayList`. If safe sharing in an immutable sense is required, the held object's type itself must be immutably designed or have controlled mutation. The holder maintains a strong reference to its content for as long as the holder is retained, making it unsuitable for large data that needs to be freed or refreshed periodically.

## 5. Choosing `final`, Lazy Constant, or Another Cache Mechanism?

| Need | Suitable Approach | Reason |
|---|---|---|
| Fixed primitive or `String` value expressible as a constant expression | Constant variable (`static final`) | Has constant semantics at the language level and can be embedded into bytecode |
| Object always needed immediately upon instance creation or class initialization | `final` field | Simple, with the value ready at initialization time |
| Shared object, expensive to create, and possibly never accessed | `LazyConstant<T>` | Defers computation, sets content at most once, and safely publishes across threads |
| Value needing expiration, refresh, replacement, or eviction | Cache with an explicit lifecycle policy | Lazy constant has no reset or clear operation |

If you need a lazily initialized singleton using a stable API without depending on a preview feature, you can use the initialization-on-demand holder idiom:

```java
public final class ParserProvider {
    private ParserProvider() {
    }

    private static class Holder {
        static final Parser INSTANCE = new Parser();
    }

    public static Parser parser() {
        return Holder.INSTANCE;
    }
}
```

The JVM only initializes the `Holder` class when `parser()` first references `Holder.INSTANCE`. Java's class initialization mechanism guarantees thread safety. This remains the right choice when a project needs a stable API; `LazyConstant` is useful when you want to directly model lazily initialized content and leverage optimizations tailored to lazy constants.

## 6. Java Versions and Preview Status to Verify

As of November 27, 2026, documentation must be read for the exact JDK being deployed:

- **JDK 26:** JEP 526 places Lazy Constants in second preview. The JDK 26 API includes `of()`, `get()`, `isInitialized()`, and `orElse()`.
- **JDK 27:** JEP 531 places the feature in third preview, and the API remains preview rather than stable. `of()` and `get()` continue to be supported, whereas `isInitialized()` and `orElse()` have been removed. The examples in this lesson use only this common API subset.
- **Error handling also changed between the two previews:** on JDK 26, if the computing function throws an exception, the exception is propagated to the caller and the holder remains uninitialized; a subsequent `get()` call may retry computation. On JDK 27, an unchecked error puts the holder into a failed state; subsequent `get()` calls throw `NoSuchElementException` without re-running the computing function. Do not rely on the error behavior of one preview version when upgrading to another JDK.

To test on JDK 26, enable preview at both compile time and runtime:

```bash
# Use JDK 26 to compile and run
javac --release 26 --enable-preview -d out src/ParserProvider.java
java --enable-preview -cp out com.example.Main
```

If moving to JDK 27, use the JDK 27 toolchain and release level 27:

```bash
# Use JDK 27 to compile and run
javac --release 27 --enable-preview -d out src/ParserProvider.java
java --enable-preview -cp out com.example.Main
```

Compiled classes depend on a specific Java version's preview features and cannot be used as preview-compatible classes across versions. Therefore, unify the compile JDK and runtime JDK; when changing versions, recompile and re-verify the API. For libraries or production systems requiring long-term compatibility commitments, do not expose the preview `LazyConstant` type in public API contracts before the feature is standardized. You can experiment behind an internal wrapper, measure startup time, first-access latency, and post-initialization performance, and decide based on actual measurements.

## 7. Key Takeaways

- `final` protects a variable or field from reassignment; it does not automatically make the referenced object deeply immutable.
- A constant variable is a narrow subset of `final` variables: only primitive types or `String`, initialized with a constant expression.
- A lazy constant decouples initialization time from holder declaration time; content is computed on the first `get()` and does not change after initialization.
- A `static final` field is an important anchor enabling the JVM to treat a lazy constant as a stable value eligible for constant folding.
- Constant folding is a JIT optimization capability, not a guaranteed speedup for every program.
- Both JDK 26 and JDK 27 mark Lazy Constants as preview. Verify the exact JDK version, API signatures, and error behavior before upgrading or deploying to production.

## References

- [JEP 526: Lazy Constants (Second Preview), JDK 26](https://openjdk.org/jeps/526)
- [Java SE 26 API: `LazyConstant`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/LazyConstant.html)
- [Java SE 26 Core Libraries: Lazy Constants](https://docs.oracle.com/en/java/javase/26/core/lazy-constants.html)
- [Java Language Specification, Java SE 26, section 4.12.4 — final Variables](https://docs.oracle.com/en/java/javase/26/docs/specs/jls26.pdf)
- [JDK 27 Release Notes: Lazy Constants (Third Preview)](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [Java SE 27 API: `LazyConstant`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/LazyConstant.html)
- [JEP 531: Lazy Constants (Third Preview), JDK 27](https://openjdk.org/jeps/531)
