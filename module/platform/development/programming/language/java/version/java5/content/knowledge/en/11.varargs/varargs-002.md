# Trailing Position Requirement for Varargs Parameters

## 1. Goal and context

In Java, **varargs** (*variable-length arguments*) allows a method to accept a variable number of arguments at the end of a call. This feature appeared in Java 5 and is still used in modern Java, for example when logging, creating lists, formatting strings, or passing a set of keys to process.

However, the varargs syntax has a mandatory rule:

> **The varargs parameter must be the last parameter in the formal parameter list of a method or constructor. Each declaration may have at most one varargs parameter.**

Valid example:

```java
static void publish(String topic, int priority, String... subscribers) {
    System.out.println("Topic: " + topic);
    System.out.println("Priority: " + priority);
    System.out.println("Subscribers: " + subscribers.length);
}
```

Invalid examples:

```java
// KHÔNG BIÊN DỊCH: sau varargs vẫn còn tham số khác.
static void publish(String... subscribers, String topic) {
}

// KHÔNG BIÊN DỊCH: có hai tham số varargs.
static void publish(String... subscribers, int... priorities) {
}
```

This lesson explains **why it must be placed last**, how it coordinates with fixed parameters, situations that cause confusion when calling methods, and how to design easy-to-use APIs. The scope covers only varargs knowledge that remains useful in Java today.

## 2. Declaration syntax: trailing position is a language constraint

General syntax:

```java
returnType methodName(
        Type1 fixed1,
        Type2 fixed2,
        ElementType... remainingValues) {
    // Xử lý remainingValues.
}
```

Where:

- `fixed1` and `fixed2` are fixed-count parameters, if any.
- `ElementType... remainingValues` is **one** varargs parameter.
- The ellipsis `...` is part of the parameter declaration syntax; written after the element type, before the variable name.
- If there is a varargs parameter, **no other parameter can appear after it**.
- Fixed parameters before varargs are not required. A method with only one varargs parameter is completely valid.

```java
static int sum(int... numbers) {
    int total = 0;
    for (int number : numbers) {
        total += number;
    }
    return total;
}

static String join(String separator, String... parts) {
    return String.join(separator, parts);
}
```

Below is a comparison of method signatures:

| Signature | Valid? | Reason |
|---|---|---|
| `void f(String... values)` | Yes | Varargs is the only and last parameter |
| `void f(int id, String... values)` | Yes | Fixed parameter comes first |
| `void f(int id, boolean active, String... values)` | Yes | Varargs is still last |
| `void f(String... values, int id)` | No | There is a parameter after varargs |
| `void f(int... ids, String... values)` | No | There are two varargs |
| `void f(String[] values, int id)` | Yes | `String[]` is a normal array parameter, not varargs |

**Distinction:** an array `String[]` can be placed at any position in the parameter list. The "must be last" rule applies to **parameters declared with `...`**.

## 3. Why does Java require varargs to be last?

Consider the call:

```java
publish("news", 2, "alice", "bob", "charlie");
```

With the signature:

```java
static void publish(String topic, int priority, String... subscribers)
```

Java immediately determines:

1. The first argument `"news"` belongs to the fixed parameter `topic`.
2. The second argument `2` belongs to the fixed parameter `priority`.
3. **All remaining arguments** belong to the varargs `subscribers`.

Argument mapping can be illustrated:

```text
publish("news", 2, "alice", "bob", "charlie")
         |    |      \       |       /
         |    |       \      |      /
         |    |        subscribers
         |    +-------- priority
         +------------- topic

Bên trong phương thức:
topic       = "news"
priority    = 2
subscribers = String[] {"alice", "bob", "charlie"}
```

If varargs were in the middle, there would no longer be a simple "all remaining arguments" rule to determine which part belongs to the array and which belongs to subsequent parameters. Java chose a consistent, readable, and easy-to-resolve call syntax: **fixed parameters come first, the variable part comes last**.

This is a **compile-time syntax and call-resolution rule**, not a limitation of the JVM being unable to handle arrays. In bytecode, a varargs parameter is represented through an array parameter along with metadata indicating its varargs property.

## 4. Calling a varargs method: 0, 1, multiple elements, or an array

With the same definition:

```java
static void printTags(String label, String... tags) {
    System.out.println(label + ": " + tags.length);
    for (String tag : tags) {
        System.out.println(" - " + tag);
    }
}
```

The following calls are all valid:

```java
printTags("No tags");                         // 0 phần tử
printTags("One tag", "java");                  // 1 phần tử
printTags("Two tags", "java", "generics");     // 2 phần tử

String[] existing = {"enum", "varargs"};
printTags("From array", existing);            // Truyền sẵn một mảng
```

When called with 0 elements, Java provides an empty array for the varargs parameter. When passing multiple separate elements, the compiler translates the call to a form corresponding to an array argument. When passing a compatible `String[]` directly, that array itself can be used as the argument, without needing an outer wrapper array.

Example of how to understand it semantically:

```java
printTags("Two tags", "java", "generics");

// Tương đương về ý nghĩa truyền đối số:
printTags("Two tags", new String[] {"java", "generics"});
```

**Important:** "Semantically equivalent" does not mean every varargs call creates a new array in all situations. When a compatible array already exists, the method can receive the exact array reference provided by the caller.

### 4.1. Inside the method, varargs is an array

```java
static void inspect(String... values) {
    System.out.println(values.length);
    System.out.println(values.getClass().isArray()); // true

    for (int index = 0; index < values.length; index++) {
        System.out.println(values[index]);
    }
}
```

We can use `length`, index access, `for-each` loops, and array operations. The parameter `String... values` **is not** a self-expanding collection or a sequence of independent variables.

When sequential access or a variable number of elements is required, thinking of varargs as an **array supplied by the caller or prepared by the compiler** helps avoid many design bugs.

## 5. Fixed parameters before varargs: argument-counting rules

A signature with `k` fixed parameters and a trailing varargs parameter is normally called with at least `k` arguments when the call is resolved in varargs mode. The trailing part can have **0 or more** elements.

```java
static void send(String channel, int retryLimit, String... recipients) {
    System.out.println("channel = " + channel);
    System.out.println("retryLimit = " + retryLimit);
    System.out.println("recipients = " + recipients.length);
}
```

```java
send("email", 3);                       // Hợp lệ: 0 recipient
send("email", 3, "a@example.test");     // Hợp lệ: 1 recipient
send("email", 3, "a", "b", "c");         // Hợp lệ: 3 recipient
send("email", 3, new String[]{"a", "b"}); // Hợp lệ: truyền mảng
```

The following calls have wrong types or missing parameters:

```java
// KHÔNG BIÊN DỊCH:
send();                  // Thiếu channel và retryLimit
send("email");           // Thiếu retryLimit
send("email", "alice");  // "alice" không thể làm int retryLimit
```

The trailing position itself makes parameter matching clear: `channel` and `retryLimit` are always the first two arguments, while `recipients` receives the rest.

For an API used in many places, you should put **single, mandatory** information at the front and the **variable-length** list at the end. Choosing a meaningful order helps IDE signature hints and helps code readers understand faster.

## 6. What if business requirements want a parameter after the list?

Suppose an API must accept multiple file paths along with an `overwrite` option. The following signature is **invalid**:

```java
// KHÔNG BIÊN DỊCH:
static void upload(String... paths, boolean overwrite) {
}
```

There are three common design approaches.

### 6.1. Move the fixed option to the front

```java
static void upload(boolean overwrite, String... paths) {
    for (String path : paths) {
        System.out.println(overwrite + " -> " + path);
    }
}

upload(true, "a.txt", "b.txt");
```

This is a concise option when the number of fixed options is small, easy to understand, and the list remains the last component.

### 6.2. Use a regular array or collection

If the method contract **genuinely needs** to receive the list first and then the option, declare the list as a regular array or collection:

```java
import java.util.List;

static void upload(List<String> paths, boolean overwrite) {
    for (String path : paths) {
        System.out.println(overwrite + " -> " + path);
    }
}

upload(List.of("a.txt", "b.txt"), true); // List.of có từ Java 9.
```

`List<String>` can be placed before `boolean` without violating the rule, because it is not varargs. It also lets the API directly accept a list already created or filtered elsewhere.

### 6.3. Bundle options into an object

When the number of options grows, you can use a configuration class/record to keep the signature clear:

```java
record UploadOptions(boolean overwrite, int maxRetries) {
}

// Trong một lớp dịch vụ:
static void upload(UploadOptions options, String... paths) {
    System.out.println("Retries: " + options.maxRetries());
    for (String path : paths) {
        System.out.println(path);
    }
}

upload(new UploadOptions(true, 3), "a.txt", "b.txt");
```

`record` is a modern Java feature (official since Java 16); used here to illustrate a **way to organize parameters**. For code that must run on Java 5, use a regular class to model `UploadOptions`, while the rule of placing varargs last remains identical.

When you need named options, default options, and multiple validation conditions, an API based on a configuration object or builder is usually easier to maintain than a long list of `boolean`, `int`, and `String` parameters.

## 7. Constructors must also follow this rule

Varargs is not only for static or instance methods. A constructor can accept varargs, and it **must still be the last parameter**.

```java
import java.util.ArrayList;
import java.util.List;

public final class Batch {
    private final String name;
    private final List<String> tasks;

    public Batch(String name, String... tasks) {
        this.name = name;
        this.tasks = new ArrayList<>(List.of(tasks));
    }

    public String name() {
        return name;
    }

    public List<String> tasks() {
        return List.copyOf(tasks);
    }
}
```

```java
Batch empty = new Batch("daily");
Batch withTasks = new Batch("daily", "import", "validate", "report");
```

Because the constructor has signature `Batch(String, String...)`, the `name` argument comes first and the variable-count part comes last. `List.of` and `List.copyOf` are Java 9 and Java 10 APIs; in Java 5 you can use `Arrays.asList` with a defensive copy if backward compatibility is needed. The example illustrates modern Java thinking, without requiring outdated APIs.

**Note on null values:** The `List.of` and `List.copyOf` factories do not accept null elements. If business logic allows null, you need to define an appropriate validation and copying policy yourself.

## 8. Why can't two varargs be declared?

Imagine a method wanting to accept product codes and quantities:

```java
// KHÔNG BIÊN DỊCH:
static void reserve(String... productCodes, int... quantities) {
}
```

If calling `reserve("A", "B", 1, 2)`, the compiler has no independent varargs mechanism for two lists. Syntactically, Java allows only **one** varargs parameter and places it last.

A controllable alternative is to bundle related data into a single element:

```java
record ItemRequest(String productCode, int quantity) {
}

static void reserve(ItemRequest... items) {
    for (ItemRequest item : items) {
        System.out.println(item.productCode() + " x " + item.quantity());
    }
}

reserve(new ItemRequest("A", 1), new ItemRequest("B", 2));
```

This approach also avoids desynchronization between two parallel arrays: each product code is always paired with exactly one quantity. `record` is modern Java syntax; on Java 5 it can be replaced with a class containing two immutable fields.

If the two groups are genuinely independent, pass two regular collections/arrays with clear names:

```java
static void processAll(List<String> productCodes, int[] quantities) {
    // Xác thực kích thước và mối liên hệ nếu nghiệp vụ yêu cầu.
}
```

## 9. Varargs and array types: same internal parameter, different calling styles

The following two declarations **cannot coexist under the same name and the same remaining parameter types**:

```java
// KHÔNG ĐƯỢC KHAI BÁO CÙNG LÚC TRONG MỘT LỚP:
static void audit(String... events) { }
static void audit(String[] events) { }
```

Reason: to the type system and method signature, the parameter `String...` has the array type `String[]`. The two declarations will have duplicate signatures.

The difference lies mainly at the **source call site**:

```java
static void auditVarargs(String... events) {
    System.out.println(events.length);
}

static void auditArray(String[] events) {
    System.out.println(events.length);
}

auditVarargs("login", "logout");         // Hợp lệ
auditVarargs(new String[]{"login"});      // Hợp lệ

auditArray(new String[]{"login"});        // Hợp lệ
// auditArray("login", "logout");          // KHÔNG BIÊN DỊCH
```

Do not expect changing `String[]` to `String...` to create another overload. It changes the calling syntax accepted in source code while still relying on an array parameter type.

## 10. Null is not "passing no arguments"

A very important point when calling varargs is distinguishing **0 arguments**, **one null element**, and **a null array**.

```java
static void inspectNames(String... names) {
    if (names == null) {
        System.out.println("null array");
        return;
    }

    System.out.println("count=" + names.length);
    for (String name : names) {
        System.out.println(name);
    }
}
```

```java
inspectNames();                    // count=0: mảng rỗng
inspectNames((String) null);       // count=1, một phần tử null
inspectNames((String[]) null);     // null array
```

With `inspectNames(null)`, the compiler may warn because the call easily causes confusion between a single null element and the whole array being null. In the case of the `String...` parameter above, `inspectNames(null)` resolves to a call passing a **null array** (equivalent to `inspectNames((String[]) null)`), whereas `inspectNames((String) null)` passes a **null element**. Explicit casting makes the **caller's intent clear**.

When implementing an API, decide decisively:

- **Allow empty list:** `inspectNames()` is a normal case.
- **Allow null elements or not:** if not, use `Objects.requireNonNull` when iterating or validating input.
- **Allow a null array or not:** it is usually better to reject it explicitly, for example `Objects.requireNonNull(names, "names")`.

Do not assume "no varargs arguments" means `null`. In practice, when calling `method()` validly, the parameter normally receives an **empty array**, not null.

## 11. Combining varargs with overloads: preferring fixed-argument calls

Java has staged overload selection rules. When there is an overload matching a fixed-argument call, Java considers those candidates before using varargs expansion.

```java
static void log(String message) {
    System.out.println("single: " + message);
}

static void log(String message, Object... details) {
    System.out.println("varargs: " + message
            + " (" + details.length + " details)");
}
```

```java
log("started");               // Gọi log(String)
log("user", 42, true);         // Gọi log(String, Object...)
```

Beware of competing varargs overloads:

```java
static void collect(String... texts) { }
static void collect(Integer... numbers) { }

// KHÔNG BIÊN DỊCH: lời gọi không có đối số là mơ hồ.
// collect();
```

In this example, when calling `collect()`, both overloads can accept 0 elements and `String[]` is not a subtype of `Integer[]` (nor vice versa), so the compiler cannot choose a most specific method.

That is not an error caused by a misplaced varargs parameter: **both declarations are valid**. The error appears at the call site because an overload cannot be selected.

**Design tip:** avoid varargs overloads where callers have to guess types, especially when `null` or zero arguments are involved. Use distinct method names, overloads accepting specific types, or configuration objects to clarify intent.

## 12. Generic varargs and type safety warnings

A `T...` declaration must also be last:

```java
static <T> void showAll(String label, T... values) {
    System.out.println(label + ": " + values.length);
}
```

The signature above is valid, but note that **generic varargs involves arrays**, and creating an array containing a non-*reifiable* generic type can cause unchecked warnings or risk *heap pollution*.

Example:

```java
import java.util.List;

static void printGroups(List<String>... groups) {
    for (List<String> group : groups) {
        System.out.println(group.size());
    }
}
```

Methods like this may receive compiler warnings because arrays of generic types have type-safety limitations. **Do not suppress warnings by arbitrarily adding `@SafeVarargs`.** Only use the annotation when you have proven the code is safe, does not write into the varargs array in a type-polluting way, does not let the array escape to untrusted code, and the method is of a form permitted to carry the annotation (such as `static` or `final`, plus cases supported by the specification).

A safer pattern when you only need a list is to use a regular collection parameter:

```java
static void printGroups(List<List<String>> groups) {
    for (List<String> group : groups) {
        System.out.println(group.size());
    }
}
```

Generic warnings are an additional consideration. **They do not change the core rule:** if using varargs, that parameter must still be placed last.

## 13. Performance, aliasing, and operations on input arrays

Varargs makes calling code more concise, but at execution time it still relies on arrays. On frequently called execution paths, creating new arrays and boxing primitives when using `Object...` can incur overhead.

```java
static long sum(long... values) {
    long total = 0;
    for (long value : values) {
        total = Math.addExact(total, value);
    }
    return total;
}
```

```java
long a = sum(1L, 2L, 3L);
long[] values = {1L, 2L, 3L};
long b = sum(values);
```

In the example, `sum(values)` directly receives an existing array. In performance-sensitive code, measure in practice before changing the API; the JVM can optimize some calls, so you should not assert that every varargs call definitely performs heap allocation.

Also avoid mutating the input array if the method only intends to read:

```java
static void normalize(String... labels) {
    for (int i = 0; i < labels.length; i++) {
        labels[i] = labels[i].trim();
    }
}

String[] original = {" java "};
normalize(original);
System.out.println(original[0]); // "java" — mảng gốc đã bị sửa.
```

When passing an existing array, the varargs method can see **that exact same array**. If side effects must be avoided, copy the array before modifying or transform into a new array. This limitation relates to array mutability, not the trailing position of varargs, yet it is well worth remembering when designing public methods.

## 14. Practical API design rules

| Need | Recommended design | Reason |
|---|---|---|
| One fixed option, followed by multiple elements | `search(int limit, String... keywords)` | The variable-length part is always last |
| An existing set of elements, followed by an option | `search(List<String> keywords, int limit)` | Collections are not constrained to the trailing position |
| Multiple configuration parameters that may grow over time | `search(SearchOptions options, String... keywords)` | Avoids long signatures and many boolean flags |
| Two sequences of elements with a one-to-one relationship | `reserve(ItemRequest... items)` | Bundles related data into the same object |
| Multiple nested generic elements | `process(List<List<T>> groups)` | Avoids unsafe generic array creation |
| At least one mandatory element followed by optional ones | `accept(String first, String... rest)` | Prevents accidentally accepting a 0-element call |

You can use the syntax `accept(String first, String... rest)` to express the requirement of **at least one element**. Unlike `accept(String... all)`, a call to `accept()` will not compile because `first` is missing:

```java
static void accept(String first, String... rest) {
    System.out.println(first);
    for (String value : rest) {
        System.out.println(value);
    }
}

accept("one");
accept("one", "two", "three");
// accept(); // KHÔNG BIÊN DỊCH
```

This rule also clarifies the API's intent when the valid number of elements starts at 1 instead of 0.

## 15. Practice exercises

**Context:** A report export service takes an output format, a compression setting, and a list of report names to export. The number of report names can vary from one to many values.

1. Write the method `export(String format, boolean compress, String firstReport, String... otherReports)`. Iterate through all report names and ensure a call with no report names is rejected by the compiler.
2. Try writing `export(String... reports, String format, boolean compress)` and record the compiler error message. Explain why fixed arguments must come first.
3. Write the constructor `ExportJob(String destination, String... reportNames)`; create instances with no report names, with one name, and with an existing `String[]` array. State how to validate and report an error if business rules require at least one name.
4. Create two overloads `filter(String... names)` and `filter(Integer... codes)`. Observe the error when calling `filter()`; then redesign the API so it is unambiguous.
5. Call `inspectNames()`, `inspectNames((String) null)`, `inspectNames((String[]) null)` and record the results; determine an appropriate null-handling policy.
6. Give a case where you should switch from varargs to `List<T>` and explain why.

**Verification hints:** No parameter after `...`; each declaration has only one varargs; include calls illustrating 0/1/many arguments; intentional errors are not mistaken for runnable code; when a list is needed before a trailing option, switch to a regular array or collection.

## 16. Key takeaways

- From Java 5 to modern Java, `Type... args` **is only valid in the last parameter position** of a method or constructor; **each declaration has at most one varargs**.
- Fixed arguments always appear first, and the variable part is passed in an array at the end. A call providing no varargs elements is still valid once the fixed parameters are satisfied.
- `String...` is essentially a `String[]` parameter inside the method, but allows a more flexible calling syntax. You cannot overload solely by changing `[]` to `...`.
- When you want an option after the list, **reorder the parameters**, switch to a **regular array/collection**, or **encapsulate configuration into an object**.
- Distinguish an empty array, a single null element, and a null array; watch out for ambiguous overloads, generic varargs warnings, and side effects on existing arrays.
- Choose varargs only when it makes the API contract clearer. Structured data or independent groups of values are often better suited to dedicated objects or collections.

### References

- [Java Language Specification, §8.4.1 — Formal Parameters](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.1)
- [Java Language Specification, §15.12.2 — Compile-Time Step 2: Determine Method Signature](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12.2)
- [Java Language Specification, §9.6.4.7 — @SafeVarargs](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.6.4.7)
