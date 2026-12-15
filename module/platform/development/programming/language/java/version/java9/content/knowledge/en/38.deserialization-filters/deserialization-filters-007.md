# Filter Patterns for Class Names, Packages, Modules, and Resource Limits in Java Deserialization

## Objectives

In the **Deserialization Filtering** branch, Java 9 introduces **Serialization Filtering** through **ObjectInputFilter** to inspect data during deserialization. A filter can decide which classes are permitted, which classes are rejected, and cap the complexity of the object graph.

This lesson focuses on pattern syntax for class names, packages, modules, and the four resource limits: **maxdepth**, **maxrefs**, **maxbytes**, and **maxarray**. The emphasis is on writing properly ordered allowlists, understanding **ALLOWED / REJECTED / UNDECIDED** outcomes, applying filters per stream or JVM-wide, and avoiding mistaking pattern filters for a comprehensive security mechanism.

## 1. Where Does ObjectInputFilter Operate?

When reading objects with **ObjectInputStream**, serialized data is decoded into an object graph. If the data source is untrusted, the graph may contain unwanted classes, oversized arrays, or overly deep nested structures.

**ObjectInputFilter** lets you inspect information during this process. The filter can be invoked when the runtime processes classes, arrays, or graph metrics. Information is supplied via **ObjectInputFilter.FilterInfo**:

| Method | Meaning |
|---|---|
| **serialClass()** | The class being checked; may be **null** on checks that only supply graph metrics |
| **arrayLength()** | Array length; **-1** if the current check is not for an array |
| **depth()** | Current depth of the object graph |
| **references()** | Number of references counted in the graph |
| **streamBytes()** | Number of bytes read from the stream |

The filter returns one of three statuses:

- **ALLOWED**: the filter permits the object or state being checked.
- **REJECTED**: rejected; `ObjectInputStream` stops deserialization and throws **InvalidClassException**.
- **UNDECIDED**: the filter makes no decision for that check. This is not a rejection command.

Pattern filters are not enabled automatically just because an application uses `ObjectInputStream`. You must configure a filter via a system property, security property, JVM-wide API, or per-stream API.

## 2. Pattern String Structure

A filter pattern is a multi-part string separated by semicolons. Each part can be a class name pattern, package, module, or resource limit.

Example:

```text
maxdepth=20;maxrefs=500;maxbytes=100000;maxarray=1000;example.dto.**;java.base/java.util.*;!*
```

Syntax rules to remember:

1. Use a semicolon to separate each pattern.
2. Whitespace is part of a pattern and is significant. Avoid inserting extra spaces around class names or equals signs.
3. Limits are checked before class name rules, regardless of their position in the string. Placing limits at the beginning of the string helps readers recognize this order.
4. Class patterns are evaluated from left to right; the **first matching class pattern** decides **ALLOWED** or **REJECTED**.
5. If a limit appears multiple times, the last value is used.
6. Limit values must be non-negative integers parseable as **long**. Invalid limit names, negative values, or malformed patterns cause **createFilter()** to throw **IllegalArgumentException**.

Do not treat a pattern string like a regular expression. It is a dedicated syntax with defined wildcard rules and matching order.

## 3. Patterns for Class Names and Packages

Class names are matched against the name returned by **Class.getName()**.

| Pattern | Match Scope |
|---|---|
| `com.example.dto.Record` | Only the class with this exact name |
| `com.example.dto.*` | Classes directly in the `com.example.dto` package |
| `com.example.dto.**` | Classes in the `com.example.dto` package and all subpackages |
| `text*` | Class names starting with the prefix `text` |
| `*` | Every class name |

The distinction between `.*` and `.**` is crucial:

- `com.example.dto.*` matches `com.example.dto.Record`.
- `com.example.dto.*` does not match `com.example.dto.internal.Record`.
- `com.example.dto.**` matches both classes above.

A trailing `*` wildcard can also be used for class name prefixes, such as `com.example.dto.Dto*`. This pattern is based on class names, not file names or arbitrary package paths.

### The ! Prefix for Rejection

Place `!` at the start of a pattern to reject classes matching the remainder:

```text
!com.example.dto.internal.**
```

The pattern above rejects classes in the `com.example.dto.internal` package and its subpackages.

### Pattern Order Determines the Outcome

The first matching class pattern wins. Therefore, place rejection exceptions before broad allow patterns:

```text
!com.example.dto.internal.**;com.example.dto.**;!*
```

Result:

- Classes in `com.example.dto.internal` are rejected.
- Other classes in `com.example.dto` are allowed.
- Classes not matching earlier patterns are rejected by `!*`.

If you reverse the order to `com.example.dto.**;!com.example.dto.internal.**;!*`, the broad allow pattern matches first. The subsequent rejection exception never gets a chance to be evaluated.

## 4. Module Patterns

Patterns can be restricted by module name using the syntax:

```text
module-name/class-pattern
```

The part before the slash is the module name; the part after is the class name pattern. The module must match the class's **Class.getModule().getName()**, and then the class name part is matched.

Examples:

| Pattern | Meaning |
|---|---|
| `java.base/java.util.ArrayList` | Only `ArrayList` in the `java.base` module |
| `java.base/java.util.*` | Classes directly in the `java.util` package belonging to `java.base` |
| `java.base/java.util.**` | The `java.util` package and subpackages in `java.base` |
| `java.base/*` | All classes belonging to the `java.base` module |

Without a slash, the module name is not compared. Therefore, the pattern `java.util.*` inspects only the package/class name, regardless of which module contains the class.

A module name is not a package name. For instance, `java.base` is the platform module name; `java.util` is a package. The pattern `java.base/java.util.*` combines both conditions.

If a pattern contains a slash but is missing the module name or missing the trailing class name part, the pattern is invalid. Classes in an unnamed module have no module name to match against a specific module prefix.

## 5. Arrays Are Matched by Element Type

When **serialClass()** is an array type, class name patterns are matched against the **element type**, not the array type name. Multidimensional arrays are also evaluated against their innermost element type.

Examples:

- `com.example.dto.Record[]` is evaluated as class `com.example.dto.Record`.
- `com.example.dto.Record[][]` is also evaluated as class `com.example.dto.Record`.
- The pattern `com.example.dto.**` can match arrays containing element types from that package.

Array length is controlled separately via **maxarray**. Class name patterns and array length limits answer two different questions: whether the element type is allowed, and whether the array is too large.

## 6. The Four Resource Limits

Limits are patterns of the form `name=value`. Values are non-negative integers.

| Limit | Meaning |
|---|---|
| `maxdepth=20` | Maximum depth of the object graph |
| `maxrefs=500` | Maximum number of references counted in the graph |
| `maxbytes=100000` | Maximum number of bytes read from the stream |
| `maxarray=1000` | Maximum length of a single array |

Combined example:

```text
maxdepth=20;maxrefs=500;maxbytes=100000;maxarray=1000
```

If any limit is exceeded, the pattern filter returns **REJECTED**. Limits are checked before class patterns, so even a class on the allowlist is rejected if the graph exceeds a threshold.

### Meaning and Scope of Each Threshold

**maxdepth** helps restrict overly deep nested graphs. It is useful when data can create recursive structures or long reference chains.

**maxrefs** limits the number of references in the graph. It helps control graphs with too many links or too many referenced objects, even when depth is small.

**maxbytes** limits the amount of bytes read from the stream. It helps avoid processing an excessively large serialized stream.

**maxarray** limits the length of each individual array. It is not the combined total size of all arrays; many small arrays can still have a significant aggregate size.

The example values are illustrative thresholds only. Measure normal graph sizes in your application and pick limits with an appropriate safety margin. Thresholds that are too low may reject valid data; thresholds that are too high reduce protective value.

## 7. Combining Allowlist, Denylist, and Catch-All

For untrusted input data, prefer an **allowlist**: list only the classes that the use case genuinely requires.

Example:

```text
maxdepth=20;maxrefs=500;maxbytes=100000;maxarray=1000;!com.example.dto.internal.**;com.example.dto.**;java.base/java.lang.*;java.base/java.util.*;!*
```

Meaning:

1. Limit depth, reference count, bytes, and array length.
2. Reject the sensitive internal package before allowing the broader DTO package.
3. Allow DTO classes and certain core platform classes needed for the graph.
4. Reject all unmatched classes using `!*`.

`!*` is the key element of a strict allowlist. If you omit this pattern, classes not matching other patterns typically receive the **UNDECIDED** status, meaning the filter makes no decision to reject.

Do not use a sample allowlist without inspecting the actual graph. A DTO might contain `String`, wrappers, collections, or other supporting types; each required type must be explicitly considered.

### When to Use a Denylist?

A denylist is useful for blocking a specific class or package known not to belong. However, a standalone denylist does not guarantee safety: patterns match specific class names and do not automatically apply to every subclass or every implementation of an interface.

Whenever possible, determine the valid class set for each data-receiving point and use an allowlist. A denylist should serve as an extra protective layer for known cases.

## 8. Configuring a Filter for a Stream

Use **ObjectInputFilter.Config.createFilter(String)** to build a filter from a pattern. Then attach the filter to `ObjectInputStream` before reading objects:

```java
ObjectInputFilter filter = ObjectInputFilter.Config.createFilter(
        "maxdepth=20;maxrefs=500;maxbytes=100000;maxarray=1000;"
        + "!com.example.dto.internal.**;"
        + "com.example.dto.**;"
        + "java.base/java.lang.*;"
        + "java.base/java.util.*;"
        + "!*");

try (ObjectInputStream input = new ObjectInputStream(source)) {
    input.setObjectInputFilter(filter);
    Object value = input.readObject();
    return value;
}
```

The filter attaches to that stream. This is the right option when each data-receiving endpoint has its own class set and resource limits.

### JVM-Wide Configuration

A JVM-wide filter can be set using a system property:

```bash
java -Djdk.serialFilter="maxdepth=20;maxrefs=500;maxbytes=100000;maxarray=1000;com.example.dto.**;!*" com.example.Main
```

Or configured via **ObjectInputFilter.Config.setSerialFilter(filter)** before the application creates any `ObjectInputStream`. The JVM-wide filter affects deserialization streams in the process; inventory use cases to avoid a shared policy that is either too strict or too broad.

**jdk.serialFilter** can also be configured as a Security Property in the runtime's security configuration file. The System Property can override the Security Property value.

Do not wait until the application has already created `ObjectInputStream` instances before installing the JVM-wide filter. Configure it during startup.

## 9. Filter Factory and Context-Specific Filters Since Java 17

Starting in Java 17, **JEP 415** adds filter factories to select or combine context-specific filters for each deserialization operation.

This is useful when a single process has multiple data-receiving components with different requirements. For example, one endpoint accepts only simple DTOs, while an internal component needs richer collections and data types.

The filter factory can inspect available application context and then choose an appropriate filter for `ObjectInputStream`. The factory is configured via **ObjectInputFilter.Config.setSerialFilterFactory()** or the corresponding property.

Keep the distinction clear:

- **Java 9 / JEP 290** provides `ObjectInputFilter`, pattern filters, and filters attached to an `ObjectInputStream` or JVM-wide.
- **Java 17 / JEP 415** adds the filter factory mechanism to choose filters per context.

A filter factory does not make a pattern automatically safe. Each context's policy must still specify an appropriate allowlist and resource limits.

## 10. Custom Filters and the UNDECIDED Status

Pattern filters suit rules based on class names and numeric limits. When more complex logic checks are needed, implement **ObjectInputFilter** and read **FilterInfo**.

Skeleton check example:

```java
ObjectInputFilter filter = info -> {
    if (info.depth() > 20
            || info.references() > 500
            || info.streamBytes() > 100_000
            || info.arrayLength() > 1_000) {
        return ObjectInputFilter.Status.REJECTED;
    }

    Class<?> type = info.serialClass();
    if (type == null) {
        return ObjectInputFilter.Status.UNDECIDED;
    }

    if (type == TransferRecord.class
            || type == String.class) {
        return ObjectInputFilter.Status.ALLOWED;
    }

    return ObjectInputFilter.Status.REJECTED;
};
```

This is an illustrative skeleton; an application must replace **TransferRecord** with its actual type and handle additional types needed in the graph.

**serialClass()** can be **null**, because some filter calls only supply information about depth, references, or byte count. **arrayLength()** equals **-1** when not checking an array. Therefore, do not call methods on `serialClass` before checking for null.

When the filter lacks sufficient information to decide, **UNDECIDED** means deferring the decision to another filter mechanism or the next step. If the goal is a strict allowlist, unlisted classes must be rejected rather than left `UNDECIDED`.

## 11. Complete Java Example: Testing Patterns and Limits

The following program tests packages, modules, wildcards, pattern order, and the four limits. It creates sample **FilterInfo** instances to directly verify pattern filter results without reading external serialized data.

Create the file **FilterPatternDemo.java**:

```java
package example.dto;

import java.io.File;
import java.io.ObjectInputFilter;
import java.io.Serializable;
import java.util.ArrayList;
import java.util.concurrent.ConcurrentHashMap;

public class FilterPatternDemo {
    public static final class AllowedRecord implements Serializable {
        private static final long serialVersionUID = 1L;
        private final String value;

        public AllowedRecord(String value) {
            this.value = value;
        }

        public String value() {
            return value;
        }
    }

    private record Snapshot(
            Class<?> serialClass,
            long arrayLength,
            long depth,
            long references,
            long streamBytes) implements ObjectInputFilter.FilterInfo {}

    private static final String PATTERN =
            "maxdepth=20;maxrefs=500;maxbytes=100000;maxarray=1000;"
            + "!java.base/java.io.**;example.dto.**;"
            + "java.base/java.util.*;!*";

    private static ObjectInputFilter.Status check(
            ObjectInputFilter filter,
            Class<?> type,
            long arrayLength,
            long depth,
            long references,
            long streamBytes) {
        return filter.checkInput(
                new Snapshot(type, arrayLength, depth, references, streamBytes));
    }

    private static void expect(
            String label,
            ObjectInputFilter.Status actual,
            ObjectInputFilter.Status expected) {
        if (actual != expected) {
            throw new AssertionError(
                    label + ": expected " + expected + " but got " + actual);
        }
        System.out.println(label + ": " + actual);
    }

    public static void main(String[] args) {
        ObjectInputFilter filter =
                ObjectInputFilter.Config.createFilter(PATTERN);

        expect("DTO package",
                check(filter, AllowedRecord.class, -1, 1, 1, 128),
                ObjectInputFilter.Status.ALLOWED);
        expect("java.util package in java.base",
                check(filter, ArrayList.class, -1, 1, 2, 256),
                ObjectInputFilter.Status.ALLOWED);
        expect("java.util subpackage",
                check(filter, ConcurrentHashMap.class, -1, 1, 2, 256),
                ObjectInputFilter.Status.REJECTED);
        expect("explicit java.io rejection",
                check(filter, File.class, -1, 1, 2, 256),
                ObjectInputFilter.Status.REJECTED);
        expect("unlisted class",
                check(filter, String.class, -1, 1, 2, 256),
                ObjectInputFilter.Status.REJECTED);
        expect("array class uses element type",
                check(filter, ArrayList[].class, 5, 1, 3, 512),
                ObjectInputFilter.Status.ALLOWED);

        ObjectInputFilter allowFirst = ObjectInputFilter.Config.createFilter(
                "example.dto.**;!example.dto.**;!*");
        expect("first matching allow wins",
                check(allowFirst, AllowedRecord.class, -1, 1, 1, 128),
                ObjectInputFilter.Status.ALLOWED);

        ObjectInputFilter rejectFirst = ObjectInputFilter.Config.createFilter(
                "!example.dto.**;example.dto.**;!*");
        expect("first matching reject wins",
                check(rejectFirst, AllowedRecord.class, -1, 1, 1, 128),
                ObjectInputFilter.Status.REJECTED);

        ObjectInputFilter noCatchAll = ObjectInputFilter.Config.createFilter(
                "example.dto.**");
        expect("unmatched without catch-all",
                check(noCatchAll, String.class, -1, 1, 1, 128),
                ObjectInputFilter.Status.UNDECIDED);

        ObjectInputFilter limits = ObjectInputFilter.Config.createFilter(
                "maxdepth=20;maxrefs=500;maxbytes=100000;maxarray=1000;*");
        expect("depth limit",
                check(limits, AllowedRecord.class, -1, 21, 1, 128),
                ObjectInputFilter.Status.REJECTED);
        expect("reference limit",
                check(limits, AllowedRecord.class, -1, 1, 501, 128),
                ObjectInputFilter.Status.REJECTED);
        expect("stream byte limit",
                check(limits, AllowedRecord.class, -1, 1, 1, 100001),
                ObjectInputFilter.Status.REJECTED);
        expect("array length limit",
                check(limits, int[].class, 1001, 1, 1, 128),
                ObjectInputFilter.Status.REJECTED);
        expect("null class still checks limits",
                check(limits, null, -1, 1, 1, 100001),
                ObjectInputFilter.Status.REJECTED);
    }
}
```

Compile and run on Java 17+:

```bash
javac --release 17 -Xlint:all -d out FilterPatternDemo.java
java -cp out example.dto.FilterPatternDemo
```

Exact stdout:

```text
DTO package: ALLOWED
java.util package in java.base: ALLOWED
java.util subpackage: REJECTED
explicit java.io rejection: REJECTED
unlisted class: REJECTED
array class uses element type: ALLOWED
first matching allow wins: ALLOWED
first matching reject wins: REJECTED
unmatched without catch-all: UNDECIDED
depth limit: REJECTED
reference limit: REJECTED
stream byte limit: REJECTED
array length limit: REJECTED
null class still checks limits: REJECTED
```

The example confirms that patterns are applied in the exact order. **java.util.*** allows classes in the **java.util** package but does not allow classes belonging to **java.util.concurrent**; **!* ** rejects classes not on the allowlist. Resource checks are performed even when `serialClass` is `null`.

## 12. Protection Limits and Common Mistakes

Serialization filtering is an important defensive layer, but it does not replace data validation, business checks, or secure protocol design.

Limitations to understand:

- Class patterns match class names; they do not inspect supertypes or interfaces that a class implements.
- Rejecting a class does not automatically reject every subclass of that class.
- Pattern filters are stateless and cannot make decisions based on previously read objects.
- Pattern filters cannot set different array limits depending on class name; **maxarray** applies as a single common threshold.
- Filters do not inspect field values or the business validity of an object.
- An allowed class can still contain custom deserialization logic; allowing a class does not mean its data is validated.

Common mistakes:

1. **Using only a denylist**: dangerous unlisted classes can be missed. Prefer use-case-specific allowlists.
2. **Placing !* before the allowlist**: the first matching pattern wins, so every class is rejected before reaching allow rules.
3. **Placing a deny exception after a broad package allow**: classes already matching the allow rule will not proceed to the subsequent deny rule.
4. **Confusing .* with .****: one pattern matches only the direct package, while the other includes subpackages.
5. **Confusing packages with modules**: use `module/package-pattern` when you want to restrict both.
6. **Forgetting !* in a strict allowlist**: unmatched classes can return `UNDECIDED` instead of `REJECTED`.
7. **Assuming limits apply only to rejected classes**: resource limits are checked before class patterns and can reject even classes on the allowlist.
8. **Ignoring arrayLength**: a graph with few classes but huge arrays can still consume a lot of memory.
9. **Treating ALLOWED as confirmation that the entire object is valid**: the filter only decides according to its policy; the application must still check data and business rules.
10. **Assuming filters are enabled by default**: you must explicitly configure a filter on the JVM or `ObjectInputStream`.

For data coming from untrusted sources, deserialize only when compatibility with Java Serialization is genuinely required. Use narrow allowlists, set resource limits based on valid graphs, and consider lower-risk data interchange formats for new APIs.

## Conclusion

`ObjectInputFilter` pattern filters let you combine class names, packages, modules, and resource limits in a single string. Use **module/class-pattern** to constrain modules; use **.* ** for direct packages and **.**** for subpackages too; use **!** to reject; place exceptions before broad allow rules; and add **!* ** to create a strict allowlist.

The four limits **maxdepth**, **maxrefs**, **maxbytes**, and **maxarray** control depth, reference count, bytes read, and array length. They are checked before class rules. Configure filters for the appropriate stream or JVM-wide, understand the **UNDECIDED** status, and pair filtering with data validation and context-specific policies.