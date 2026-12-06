# Building Option Flag Sets with EnumSet

## 1. Comprehensive Practical Problem

Suppose a Java system runs background tasks (*job runner*) and allows feature configuration at startup. Each task can enable or disable logging, audit, metrics, retry, and certain diagnostic modes. We want to build an option flag set that is easy to validate and avoids typos from entering feature names as free-form strings.

Objectives of this lab:

1. Model a finite set of options using an `enum`.
2. Use `EnumSet` to store, inspect, add, remove, and combine options.
3. Parse CSV configuration into a typed set of options.
4. Validate dependency and conflict rules between options.
5. Create unmodifiable snapshots through the public API to prevent unintended configuration changes.
6. Build a complete Java program that tests both valid and invalid cases.

`EnumSet` belongs to `java.util`, has existed since Java 5, and remains suitable in modern Java. The lesson uses Java 5 syntax for the core implementation, avoiding obsolete APIs or designs no longer recommended.

## 2. Why Use EnumSet Instead of Strings or Multiple Booleans?

A free-form string design can suffer from errors:

~~~java
Set<String> flags = new HashSet<String>();
flags.add("metric");
flags.add("metrics");
flags.add("audti");
~~~

All the strings above are accepted even though they may just be typos. A structure with many `boolean` fields is also hard to extend when set operations are needed.

With `EnumSet<Feature>`, elements always belong to one enum and cannot accidentally store undeclared values:

~~~java
enum Feature {
    LOGGING, AUDIT, METRICS, RETRY, DEBUG, STRICT_PRIVACY
}

EnumSet<Feature> enabled =
        EnumSet.of(Feature.LOGGING, Feature.METRICS);
~~~

`EnumSet` is optimized for enum sets, typically using a bit representation internally; membership and set operations are generally very efficient. This is an implementation detail that business code should not depend on. Do not assume bit positions via `ordinal()` for long-term data storage.

## 3. Business Requirements and Configuration Rules

We use six options:

| Option | Meaning in the Example |
| --- | --- |
| `LOGGING` | Write operational logs |
| `AUDIT` | Record audit events per the system mechanism |
| `METRICS` | Collect job metrics |
| `RETRY` | Allow retrying failed tasks per policy |
| `DEBUG` | Enable detailed diagnostics in permitted environments |
| `STRICT_PRIVACY` | Apply configuration restricting observable data |

In this **sample application**, the development team defines:

- Enabling `AUDIT` requires enabling `LOGGING`.
- Enabling `RETRY` requires enabling `METRICS`, to track retries.
- `DEBUG` and `STRICT_PRIVACY` must not be enabled together.
- An empty set is valid: all optional features are disabled.

These are **problem-defined rules**, not built-in constraints of `EnumSet`. Another application may have different requirements.

## 4. Important Factory Methods

`EnumSet` provides static factory methods:

| Method | Example | Meaning |
| --- | --- | --- |
| `noneOf(Class<E>)` | `EnumSet.noneOf(Feature.class)` | Create an empty set while preserving the enum type |
| `allOf(Class<E>)` | `EnumSet.allOf(Feature.class)` | Contain all existing enum constants |
| `of(E, ...)` | `EnumSet.of(LOGGING, METRICS)` | Contain specific elements |
| `range(E, E)` | `EnumSet.range(LOGGING, RETRY)` | Contain constants in declaration order, inclusive of both ends |
| `complementOf(EnumSet<E>)` | `EnumSet.complementOf(selected)` | Take the complement relative to all enum constants |
| `copyOf(...)` | `EnumSet.copyOf(selected)` | Create an independent copy |

Example:

~~~java
EnumSet<Feature> none = EnumSet.noneOf(Feature.class);
EnumSet<Feature> common =
        EnumSet.of(Feature.LOGGING, Feature.METRICS);
EnumSet<Feature> everyFeature = EnumSet.allOf(Feature.class);
EnumSet<Feature> missing = EnumSet.complementOf(common);
EnumSet<Feature> snapshot = EnumSet.copyOf(common);
~~~

`range()` is based on **enum declaration order**, not business relationships. `complementOf()` includes every constant not in the input set, including constants added when the software is upgraded. Do not automatically use the complement as the list of features allowed in production.

## 5. Watch Out for copyOf on Empty Sets

A common pitfall:

~~~java
Set<Feature> empty = Collections.emptySet();
// Không dùng cho Collection rỗng không mang metadata loại enum:
// EnumSet<Feature> result = EnumSet.copyOf(empty);
~~~

The overload `EnumSet.copyOf(Collection<E>)` needs to infer the enum type from the first element. If the `Collection` is empty and **not an EnumSet**, it throws `IllegalArgumentException`.

Two correct approaches:

~~~java
EnumSet<Feature> fromNothing =
        EnumSet.noneOf(Feature.class);

EnumSet<Feature> typedEmpty =
        EnumSet.noneOf(Feature.class);
EnumSet<Feature> clonedEmpty =
        EnumSet.copyOf(typedEmpty);
~~~

`copyOf(EnumSet<E>)` can copy an empty `EnumSet` because the element type is already stored in the source object. For an arbitrary `Collection<Feature>` input, the safest approach is creating `noneOf(Feature.class)` and adding the elements.

## 6. Basic Set Operations

Operations on `EnumSet` correspond to `Set`:

~~~java
EnumSet<Feature> flags =
        EnumSet.of(Feature.LOGGING, Feature.METRICS);

flags.add(Feature.AUDIT);                     // Bật AUDIT.
flags.remove(Feature.METRICS);               // Tắt METRICS.
boolean hasAudit = flags.contains(Feature.AUDIT);

EnumSet<Feature> extra =
        EnumSet.of(Feature.METRICS, Feature.RETRY);
flags.addAll(extra);                          // Hợp.
flags.retainAll(extra);                       // Giao.
flags.removeAll(EnumSet.of(Feature.RETRY));   // Hiệu.
~~~

These are operations that **mutate the original set**. If storing shared configuration, do not directly modify a set that other components are using. The examples in this lesson create a copy and re-validate before publishing the new configuration.

## 7. Designing the Configuration API

We build an `Options` class with these properties:

- Configuration is created from a `Collection<Feature>` or a CSV string.
- After creation, the internal set does not change.
- Only valid states according to business rules can be constructed.
- The `with()` and `without()` methods return a **new** configuration object.
- Default layers, extra enabled options, and disabled options can be merged.
- The set returned from `asSet()` cannot be mutated by callers.

Because `EnumSet` itself is mutable and not thread-safe, the wrapper class must ensure it does not leak mutable references. The simple way is creating an internal copy and using `Collections.unmodifiableSet()` to expose only an unmodifiable view.

## 8. Complete Program: FeatureOptionsDemo

Create the file `FeatureOptionsDemo.java`. The code below uses Java 5-compatible syntax: enums, generics, for-each, and `EnumSet`; no lambdas, streams, records, diamond syntax, or `Set.of()` required.

~~~java
import java.util.Collection;
import java.util.Collections;
import java.util.EnumSet;
import java.util.Locale;
import java.util.Set;

public final class FeatureOptionsDemo {

    public enum Feature {
        LOGGING,
        AUDIT,
        METRICS,
        RETRY,
        DEBUG,
        STRICT_PRIVACY
    }

    public static final class Options {
        private final Set<Feature> enabled;

        public Options(Collection<Feature> source) {
            if (source == null) {
                throw new IllegalArgumentException(
                        "Options source must not be null");
            }

            // Không dùng copyOf(Collection) để hỗ trợ cả tập rỗng.
            EnumSet<Feature> copy =
                    EnumSet.noneOf(Feature.class);
            for (Feature feature : source) {
                if (feature == null) {
                    throw new IllegalArgumentException(
                            "Null feature is not allowed");
                }
                copy.add(feature);
            }

            validate(copy);
            // copy không bị lộ ra ngoài constructor.
            this.enabled = Collections.unmodifiableSet(copy);
        }

        public boolean isEnabled(Feature feature) {
            if (feature == null) {
                throw new IllegalArgumentException(
                        "Feature must not be null");
            }
            return enabled.contains(feature);
        }

        public Set<Feature> asSet() {
            return enabled;
        }

        public Options with(Feature feature) {
            EnumSet<Feature> changed = mutableCopy();
            changed.add(requireFeature(feature));
            return new Options(changed);
        }

        public Options without(Feature feature) {
            EnumSet<Feature> changed = mutableCopy();
            changed.remove(requireFeature(feature));
            return new Options(changed);
        }

        private EnumSet<Feature> mutableCopy() {
            EnumSet<Feature> copy =
                    EnumSet.noneOf(Feature.class);
            copy.addAll(enabled);
            return copy;
        }

        private static Feature requireFeature(Feature feature) {
            if (feature == null) {
                throw new IllegalArgumentException(
                        "Feature must not be null");
            }
            return feature;
        }

        private static void validate(Set<Feature> values) {
            if (values.contains(Feature.AUDIT)
                    && !values.contains(Feature.LOGGING)) {
                throw new IllegalArgumentException(
                        "AUDIT requires LOGGING");
            }
            if (values.contains(Feature.RETRY)
                    && !values.contains(Feature.METRICS)) {
                throw new IllegalArgumentException(
                        "RETRY requires METRICS");
            }
            if (values.contains(Feature.DEBUG)
                    && values.contains(Feature.STRICT_PRIVACY)) {
                throw new IllegalArgumentException(
                        "DEBUG conflicts with STRICT_PRIVACY");
            }
        }

        public static Options parseCsv(String csv) {
            if (csv == null) {
                throw new IllegalArgumentException(
                        "CSV must not be null");
            }
            EnumSet<Feature> parsed =
                    EnumSet.noneOf(Feature.class);
            if (csv.trim().length() == 0) {
                return new Options(parsed);
            }

            String[] tokens = csv.split(",", -1);
            for (String token : tokens) {
                String name = token.trim()
                        .toUpperCase(Locale.ENGLISH)
                        .replace('-', '_');
                if (name.length() == 0) {
                    throw new IllegalArgumentException(
                            "Empty feature token");
                }

                Feature feature;
                try {
                    feature = Feature.valueOf(name);
                } catch (IllegalArgumentException ex) {
                    throw new IllegalArgumentException(
                            "Unknown feature: " + token, ex);
                }

                if (!parsed.add(feature)) {
                    throw new IllegalArgumentException(
                            "Duplicate feature: " + token);
                }
            }
            return new Options(parsed);
        }

        public static Options resolve(
                Collection<Feature> defaults,
                Collection<Feature> enable,
                Collection<Feature> disable) {
            if (defaults == null || enable == null
                    || disable == null) {
                throw new IllegalArgumentException(
                        "Configuration layers must not be null");
            }
            EnumSet<Feature> result =
                    EnumSet.noneOf(Feature.class);
            result.addAll(defaults);
            result.addAll(enable);
            result.removeAll(disable);
            // Lớp disable ưu tiên hơn lớp enable.
            return new Options(result);
        }

        public String toString() {
            return enabled.toString();
        }
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static void expectInvalid(String csv) {
        try {
            Options.parseCsv(csv);
        } catch (IllegalArgumentException expected) {
            return;
        }
        throw new AssertionError(
                "Expected invalid configuration: " + csv);
    }

    public static void main(String[] args) {
        EnumSet<Feature> input = EnumSet.of(
                Feature.LOGGING, Feature.AUDIT,
                Feature.METRICS, Feature.RETRY);
        Options initial = new Options(input);

        input.clear();
        check(initial.isEnabled(Feature.AUDIT),
                "Constructor must copy input");

        Options withDebug = initial.with(Feature.DEBUG);
        check(!initial.isEnabled(Feature.DEBUG),
                "with() must not change initial options");
        check(withDebug.isEnabled(Feature.DEBUG),
                "DEBUG should be enabled in new options");

        Options fromCsv = Options.parseCsv(
                "logging, audit, metrics, retry");
        check(fromCsv.isEnabled(Feature.RETRY),
                "CSV parsing failed");

        Options empty = Options.parseCsv("   ");
        check(empty.asSet().isEmpty(),
                "Empty CSV should mean no optional features");

        EnumSet<Feature> defaults =
                EnumSet.of(Feature.LOGGING, Feature.METRICS);
        EnumSet<Feature> enable =
                EnumSet.of(Feature.AUDIT, Feature.RETRY);
        EnumSet<Feature> disable =
                EnumSet.of(Feature.RETRY);
        Options resolved = Options.resolve(
                defaults, enable, disable);
        check(resolved.isEnabled(Feature.AUDIT)
                && !resolved.isEnabled(Feature.RETRY),
                "Configuration merge failed");

        expectInvalid("audit");
        expectInvalid("retry");
        expectInvalid("debug,strict_privacy");
        expectInvalid("logging,logging");
        expectInvalid("logging,unknown");
        expectInvalid("logging,");

        try {
            initial.asSet().add(Feature.DEBUG);
            throw new AssertionError("Set must be unmodifiable");
        } catch (UnsupportedOperationException expected) {
            // Caller cannot modify the published configuration.
        }

        System.out.println("Initial: " + initial);
        System.out.println("With DEBUG: " + withDebug);
        System.out.println("Resolved: " + resolved);
        System.out.println("All checks passed");
    }
}
~~~

The program focuses on the option flag set and validation rules; it does not create an executor, perform real retries, or write real audit logs. Those behaviors belong to the services consuming the configuration.

## 9. Reading the Data Flow in the Program

Processing flow:

~~~text
CSV / tập Feature / các lớp cấu hình
                   |
                   v
          EnumSet<Feature> bản sao
                   |
                   v
       Kiểm tra phụ thuộc và xung đột
                   |
                   v
     Options chứa Set không sửa được
                   |
          +--------+---------+
          |                  |
      isEnabled()        with()/without()
          |                  |
     Quyết định bật       Tạo bản sao mới
     chức năng                 |
                              v
                        Validate lần nữa
~~~

`Options` has a single validation point in its constructor. Because every way of creating configuration ultimately calls the constructor, no public path can accidentally bypass validation.

`with()` and `without()` are methods returning new values, not state-mutating operations on the old `Options`. This ensures configuration passed into one task cannot be changed mid-flight by another task.

## 10. Controlled CSV Parsing

Example input:

~~~text
logging, audit, metrics, retry
~~~

The parser performs:

1. Reject `null` instead of silently treating it as empty configuration.
2. Allow an empty or whitespace-only string to represent an empty set.
3. Use `split(",", -1)` to detect empty tokens at the end, beginning, or middle.
4. `trim()` to strip extra whitespace.
5. Normalize to uppercase using `Locale.ENGLISH` for ASCII option codes and replace `-` with `_`.
6. Use `Feature.valueOf()` to map to the enum.
7. Reject unknown or duplicate tokens.
8. Validate cross-feature constraints after parsing.

Example behavior:

| String | Result |
| --- | --- |
| `logging,metrics` | Valid |
| `logging, audit` | Valid |
| `logging,audit,metrics,retry` | Valid |
| Empty string | Valid, empty set |
| `audit` | Invalid because LOGGING is missing |
| `retry` | Invalid because METRICS is missing |
| `debug,strict-privacy` | Invalid due to conflict |
| `logging,logging` | Invalid due to duplicate token |
| `logging,` | Invalid because trailing token is empty |
| `metric` | Invalid because no such enum constant exists |

Explicitly rejecting malformed configuration is better than trying to "guess" operator intent or silently ignoring unrecognized options.

## 11. Merging Configuration Layers: defaults, enable, disable

Many systems load configuration from multiple layers: product defaults, environment policies, and per-job overrides.

In this lesson, the merge rule is:

~~~text
effective = (defaults ∪ enable) \ disable
~~~

Correspondingly:

~~~java
EnumSet<Feature> result =
        EnumSet.noneOf(Feature.class);
result.addAll(defaults);
result.addAll(enable);
result.removeAll(disable);
~~~

`disable` takes precedence when an option appears in both `enable` and `disable`. This is the chosen merge policy, not an inherent default priority of `EnumSet`.

You must **validate after merging**. For example, defaults enable AUDIT and LOGGING, while the disable layer turns off LOGGING: the result lacks a dependency and is rejected. You must not validate each layer individually and assume their combination is always valid.

In systems with security policies, the disabled configuration layer must be applied at a trust boundary. Do not allow options from a request to bypass system authorization policies.

## 12. Defensive Copies and Immutable Snapshots

`EnumSet` is mutable:

~~~java
EnumSet<Feature> input =
        EnumSet.of(Feature.LOGGING, Feature.METRICS);
Options config = new Options(input);
input.clear();
~~~

If the constructor merely stored a reference to the input, calling `clear()` could silently alter the internal configuration. Our constructor creates a new `EnumSet`, avoiding this issue.

Another mistake:

~~~java
EnumSet<Feature> mutable =
        EnumSet.of(Feature.LOGGING);
Set<Feature> view =
        Collections.unmodifiableSet(mutable);
mutable.clear(); // view cũng phản ánh thay đổi này!
~~~

`Collections.unmodifiableSet()` creates a view that forbids mutation through the **view**, but does not freeze the underlying collection. In `Options`, the internal copy is never exposed externally and never mutated after construction, so the published view has stable contents.

For APIs accepting external data, keep the rule: **copy first, validate, then publish**.

## 13. Thread Safety and Configuration Lifecycle

`EnumSet` does not synchronize reads and writes across threads. Do not share a single mutable set and concurrently add/remove and read without proper synchronization.

`Options` in the example has:

- A `final` field.
- An internal copy that cannot be mutated by callers.
- No internal mutating methods after initialization.
- Update methods that return a new value.

Consequently, a properly constructed `Options` instance can be **shared for reading** across threads, provided the reference is safely published under the Java Memory Model. If the application swaps configuration at runtime, use an appropriate publication mechanism such as a `volatile` reference or `AtomicReference<Options>`.

Example:

~~~java
private volatile FeatureOptionsDemo.Options current;

public FeatureOptionsDemo.Options currentOptions() {
    return current;
}

public void updateOptions(FeatureOptionsDemo.Options next) {
    if (next == null) {
        throw new IllegalArgumentException("next must not be null");
    }
    current = next;
}
~~~

This example only illustrates reference publication; authorization checks, auditing configuration changes, and version management must be implemented in the business layer.

## 14. Is EnumSet Always Faster Than HashSet?

`EnumSet` is a specialized structure for enums, typically very compact with efficient set operations. However, performance depends on enum size, operation types, and workload.

Do not draw performance conclusions solely from an un-warmed microbenchmark or a loop without controlling JIT optimizations. For configuration problems, **correctness and a clear API** matter more than shaving a few nanoseconds.

Choose `EnumSet` when elements belong to a concrete enum, values are finite, and you need membership or set operations. Choose another structure when data consists of dynamic feature strings/names fetched from an external configuration service without a stable enum domain.

## 15. Element Ordering and Storage Considerations

When iterating an `EnumSet`, elements follow **enum declaration order**, not `add()` order or CSV order.

~~~java
EnumSet<Feature> flags = EnumSet.of(
        Feature.RETRY, Feature.LOGGING);
for (Feature feature : flags) {
    System.out.println(feature.name());
}
~~~

Output follows declaration order: LOGGING before RETRY.

Do not use `ordinal()` as an external storage code or data interchange protocol. Inserting a constant in the middle of the enum shifts ordinals of subsequent constants. If stable codes are required, declare an explicit `code` field in the enum and manage its backward compatibility.

`name()` may be used for controlled internal configuration, though renaming constants breaks compatibility with old configs. For long-lived data, select and document a clear serialization convention. Java object serialization is not recommended for configuration data from untrusted sources.

## 16. Limitations and Common Mistakes

| Mistake | Why It Is Problematic | Fix |
| --- | --- | --- |
| Using `Set<String>` for a fixed feature set | Prone to typos, hard to control | Use enum and EnumSet |
| Calling `EnumSet.copyOf(emptyCollection)` | Cannot infer enum type | Use `noneOf(Feature.class)` or copy an EnumSet |
| Adding `null` to EnumSet | Not a valid enum value | Reject null at the API boundary |
| Ignoring unrecognized tokens | Masks configuration errors | Fail fast with a clear message |
| Not checking conflicts after merge | Can produce invalid state | Validate the final effective configuration |
| Exposing mutable EnumSet | Callers can alter config | Defensive copy and unmodifiable view |
| Only using unmodifiable view on caller-held set | Caller can still mutate original set | Copy before creating view |
| Sharing mutable EnumSet across threads | Race conditions or inconsistent reads | Use immutable snapshots or synchronization |
| Using `complementOf` to turn on everything unlisted | New constants could accidentally turn on after upgrades | Enable only via explicit allowlist |
| Using `ordinal()` as storage code | Reordering enum corrupts data | Use explicit versioned codes |
| Treating debug flag as a security boundary | Feature flags do not replace authorization | Enforce policy at the access-control layer |
| Assuming add order is iteration order | EnumSet follows declaration order | Do not rely on insertion order |

`EnumSet` also has specific iterator behavior: its iterator is weakly consistent, does not guarantee reflecting all concurrent modifications accurately, and must not be used as a synchronization mechanism. This does not make concurrent writes safe.

## 17. Additional Testing with a Case Matrix

Beyond the checks in `main()`, add test cases:

| Group | Input / Operation | Expected |
| --- | --- | --- |
| Empty set | `new Options(Collections.<Feature>emptyList())` | Valid |
| Valid dependency | LOGGING + AUDIT | Valid |
| Missing dependency | AUDIT | Error |
| Missing dependency | RETRY | Error |
| Conflict | DEBUG + STRICT_PRIVACY | Error |
| Case-insensitive CSV | `LoGgInG, MeTrIcS` | Valid |
| Hyphenated CSV | `strict-privacy` | Maps to STRICT_PRIVACY |
| Duplicate CSV | `logging,logging` | Error |
| Empty token CSV | `logging,,metrics` | Error |
| Input config mutated | Clear EnumSet after passing to Options | Options unchanged |
| Returned view | Call add on `asSet()` | `UnsupportedOperationException` |
| Remove dependency | Disable LOGGING while AUDIT remains on | Error |
| Merge layers | Disable LOGGING while AUDIT stays on | Error |
| Immutability | Call `with(DEBUG)` | Old Options unchanged |

Tests can be adapted to the project's JUnit version, though the lesson does not depend on a specific JUnit version.

## 18. Advanced Exercises

### Exercise 1: Extending Constraints

Add a `COMPRESSION` option and a rule forbidding COMPRESSION alongside a special streaming mode of the application. Update the enum, validation, and tests. Clearly state that this is a business policy, not a built-in EnumSet constraint.

### Exercise 2: Printing Configuration in Stable Form

Write a method converting an option set into a CSV string in enum declaration order. Explain why this order is stable within one enum version, yet ordinal must not be treated as a public ID.

### Exercise 3: Swapping Configuration Atomically

Design a class holding `AtomicReference<Options>` to replace the entire snapshot in a single operation. Explain why updating an immutable reference differs from mutating an `EnumSet` read concurrently by multiple threads.

### Exercise 4: Validating the Final Layer

Defaults include LOGGING and AUDIT; the disable layer disables LOGGING. Predict the result of `resolve()` and explain why post-merge validation is mandatory.

### Exercise 5: Version Control

Suppose `METRICS` is renamed to `TELEMETRY`. Design a migration layer converting old configurations to the new name without relying on `ordinal()`.

## 19. Capstone Completion Criteria

A submission meets requirements when it:

- Has an enum properly representing valid options.
- Uses `EnumSet` instead of unchecked strings.
- Parses CSV input, clearly reporting unknown, duplicate, and empty token errors.
- Supports empty configurations without hitting the `copyOf(emptyCollection)` error.
- Enforces dependency/conflict constraints and validates after merging.
- Uses defensive copies and prevents callers from mutating published snapshots.
- Makes add/remove operations return new values or uses deliberate synchronization.
- Has tests for valid cases, invalid cases, aliasing, and multi-layer configurations.
- Does not rely on `ordinal()`, and does not treat feature flags as authorization controls.
- Keeps code and explanations free of legacy or removed Java features.

## 20. Reference Documentation

- [Java SE 25 API — EnumSet](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumSet.html): factory methods, iterators, and usage efficiency.
- [Java SE 25 API — Enum](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Enum.html): `name()`, `valueOf()`, and enum characteristics.
- [Java SE 25 API — Collections](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html): unmodifiable wrappers.
- [Java SE 25 API — Set](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Set.html): Set contract, membership, and set operations.
- [Java Language Specification — Enum Classes](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.9): definition and properties of enum classes.

**Takeaway:** `EnumSet` is a strong choice when options belong to a finite enum. Create typed sets via `noneOf`/`of`, parse inputs cleanly, validate business rules, produce defensive snapshots, and never expose mutable sets. When combining configuration layers, validate the final state; do not use ordinal as a durable code and do not treat feature flags as a security boundary.
