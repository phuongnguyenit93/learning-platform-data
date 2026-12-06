# Heap Pollution and Unchecked Warnings

> **Chapter:** Type erasure  
> **Scope:** Java generics were introduced in Java 5 and continue to be used in collections, library APIs, and modern application code. This lesson explains why the compiler emits `unchecked` warnings, when data can suffer **heap pollution**, how errors surface at runtime, and mitigation techniques still relevant today.  
> **Practice environment:** A vendor-maintained JDK, such as JDK 21 or JDK 25. There is no need to use JDK 5 or obsolete APIs.

## 1. Learning objectives

After finishing this lesson, you will be able to:

1. Explain why **type erasure** prevents the JVM from fully checking `List<String>` vs. `List<Integer>` at runtime.
2. Distinguish **`unchecked` warning**, **heap pollution**, and **`ClassCastException`**: three related concepts that are not synonymous.
3. Recognize risks from **raw types**, unverified generic casts, generic arrays, and **generic varargs**.
4. Use `List<?>`, named type parameters, wildcards, element checks with `Class<T>`, and type-checked collections to build safe boundaries.
5. Apply `@SafeVarargs` and `@SuppressWarnings("unchecked")` in proper scope with technical justification.
6. Compile with `-Xlint:unchecked`, `-Xlint:rawtypes`, `-Xlint:varargs` and know when warnings must be fixed.

## 2. What actually is heap pollution?

In the context of Java generics, **heap pollution** occurs when a variable of a parameterized type points to an actual object **that does not match that parameterized type**. An obvious case is a `List<String>` receiving an `Integer` element through a reference using a **raw type**:

```java
import java.util.ArrayList;
import java.util.List;

List<String> names = new ArrayList<String>();
names.add("Lan");

List raw = names;   // Raw type; mất kiểm tra tham số <String>.
raw.add(123);       // Cảnh báo: unchecked call to add(E).

String first = names.get(0); // "Lan"
// String second = names.get(1); // ClassCastException khi chạy.
```

A single `ArrayList` object is viewed through two references `names` and `raw`. The path through `raw` allows adding an `Integer` without compiler checking of element types; when read back through `List<String>`, a compiler-inserted cast fails.

**Heap pollution does not mean a memory leak, garbage collector bug, or bit-level corruption of the JVM heap.** It is a **generic type-system consistency failure**: the variable's type contract and the referenced data no longer match.

### Three commonly confused concepts

| Concept | When does it occur? | Automatically synonymous with runtime error? |
| --- | --- | --- |
| **Unchecked warning** | The compiler cannot fully prove the type safety of an operation. | No. A warning may occur while the data is still valid. |
| **Heap pollution** | An object is accessed via a parameterized type incompatible with its actual content/type. | Does not necessarily throw an error immediately. |
| **`ClassCastException`** | A runtime cast fails, often when retrieving an element through a polluted generic reference. | A specific runtime error; can have many causes besides generics. |

For example, `(List<String>) someObject` can produce an `unchecked cast` warning at compile time. If the actual object is a list containing only strings, no error may occur. If it contains integers inside, the program might run through several steps before hitting `ClassCastException` when reading an element as `String`.

## 3. Why does type erasure create a type-checking gap?

Java generics are checked primarily at **compile time**. Under the *type erasure* mechanism, type arguments such as `String` or `Integer` are not maintained as arbitrarily checkable type parameters on an `ArrayList` object at runtime.

```java
List<String> text = new ArrayList<String>();
List<Integer> numbers = new ArrayList<Integer>();

System.out.println(text.getClass() == numbers.getClass()); // true
```

Both objects above have runtime class `java.util.ArrayList`. The compiler checks element insertions and retrievals based on type parameters in **source code**, while inserting appropriate casts where needed.

You can envision:

```java
List<String> words = new ArrayList<String>();
String item = words.get(0);
```

After erasure, the `get` call actually returns an `Object`; when used as `String`, bytecode performs a runtime `String` type check. If the list received an element of the wrong type through an unchecked path, that step usually throws the exception.

### What the JVM can and cannot check

| Expression / operation | Can fully check type arguments at runtime? | Explanation |
| --- | --- | --- |
| `value instanceof List<?>` | Can check class `List`, cannot check element types. | `List<?>` is a reifiable type in this context. |
| `value instanceof List<String>` when `value` is `Object` | Not permitted as an arbitrary generic type check. | The JVM lacks `<String>` argument info for an arbitrary list. |
| `(List<String>) value` when `value` is `Object` | No. | Typically reports `unchecked cast`; runtime only checks the `List` part. |
| `String text = words.get(0)` when `words` is `List<String>` | Can check `String` when reading the element. | Compiler inserts a cast for the retrieved value. |

Do not infer that "at runtime every generic type disappears completely". Generic declaration info can still be saved in class/method metadata for reflection to read (`getGenericReturnType()`, etc.). What is **not guaranteed** is being able to check concrete type parameters on every **object** at runtime.

## 4. Sources of unchecked warnings

### 4.1. Raw types and unchecked method invocations

A **raw type** is using a generic type name while omitting type arguments: `List`, `Map`, `Class`. Java still permits this form to maintain legacy code compatibility, yet it easily disables generic checking.

```java
List<String> names = new ArrayList<String>();
List raw = names;  // -Xlint:rawtypes.
raw.add(42);       // -Xlint:unchecked.
```

How to fix when you actually want a list of strings:

```java
List<String> names = new ArrayList<String>();
names.add("Java"); // Kiểm tra kiểu đầy đủ.
// names.add(42);  // Lỗi biên dịch, ngăn dữ liệu sai từ đầu.
```

If you only need to inspect elements of a list of **unknown type**, use `List<?>` instead of a raw type:

```java
static void printAll(List<?> values) {
    for (Object value : values) {
        System.out.println(value);
    }
}
```

`List<?>` is still a checked generic type; it allows **reading** every element as `Object` and forbids inserting any value other than `null` into an unknown-typed element slot.

### 4.2. Unchecked conversions and unchecked assignments

```java
List raw = new ArrayList();
List<String> labels = raw; // Cảnh báo unchecked conversion.
```

The compiler cannot verify that every element inside `raw` is `String`. A target declaration typed `List<String>` does not automatically validate or convert individual elements.

**Proper fix:** update the origin API to return `List<String>`, or keep the data as `List<?>` and check each element before creating a list of the target type.

### 4.3. Unchecked casts

```java
Object external = new ArrayList<Integer>();

// Chỉ kiểm tra được rằng external là một List.
// Không kiểm chứng được <String> trong runtime:
List<String> labels = (List<String>) external; // Unchecked cast.

// labels.get(0) sẽ thất bại nếu trong list có Integer.
```

This warning **does not disappear** just because you "know for sure" the data is right. If there truly is an external invariant guaranteeing the type, document and verify that invariant at the data boundary. In most cases, redesigning the signature or validating each element is safer.

### 4.4. Generic varargs and arrays with non-reifiable types

Types like `List<String>` are **non-reifiable**: the `String` parameter cannot be fully checked at runtime. Therefore, you cannot create arrays with:

```java
// Sai: generic array creation.
// List<String>[] groups = new List<String>[2];
```

A varargs parameter like `List<String>...` operationally uses an array (`List<String>[]` in source declaration, and an array whose component is erased to `List[]`). This can create a path to heap pollution if the method unsafely exposes or modifies the array.

## 5. Important example: heap pollution via generic varargs

Look at the following **intentionally unsafe** example. Lines involving `@SafeVarargs` will be explained in the next section.

```java
import java.util.Arrays;
import java.util.List;

public class UnsafeVarargsExample {

    static void breakTypeSafety(List<String>... lists) {
        Object[] array = lists;             // Mảng List[] cũng là Object[].
        array[0] = Arrays.asList(123);      // Được chấp nhận lúc chạy.
        String value = lists[0].get(0);    // ClassCastException.
        System.out.println(value);
    }

    public static void main(String[] args) {
        breakTypeSafety(Arrays.asList("Java"));
    }
}
```

Three steps need to be understood:

1. The compiler does not directly create an array with a fully verifiable `List<String>` element type; it uses an erased array and may emit a warning for declaring/calling generic varargs.
2. `Object[] array = lists` creates **another reference to the same array**. The runtime array element is a `List`; because `Arrays.asList(123)` is also a `List`, the assignment `array[0] = ...` is not blocked by array type checking.
3. `lists[0].get(0)` is seen by source code as returning `String`, yet is actually `Integer`, so the inserted cast fails.

This is an academic example to **prove the risk**, not a design pattern to put into production. The method does not even need execution to understand the bug: just seeing how aliasing the array as `Object[]` and writing another list type into it breaks the generic constraint is enough.

**Important distinction:** not every method using `List<T>...` causes heap pollution. The warning tells you the compiler **cannot guarantee absolute safety** for that varargs type. The risk turns into a bug when the method body writes inappropriate data, stores the array in an uncontrolled place, or allows the array to be mutated via an alias.

## 6. Using `@SafeVarargs` responsibly

`@SafeVarargs` is a standard annotation, introduced **after Java 5 (Java 7)** and still relevant in modern Java. It expresses the **method author's commitment** that using the non-reifiable varargs parameter is type-safe.

Safe example:

```java
import java.util.ArrayList;
import java.util.List;

public final class SafeConcat {

    private SafeConcat() {
    }

    @SafeVarargs
    public static <T> List<T> concat(List<? extends T>... sources) {
        List<T> result = new ArrayList<T>();

        for (List<? extends T> source : sources) {
            result.addAll(source);
        }

        return result;
    }
}
```

This method:

- Only **reads** each source list and iterates contents under type `T`.
- Does not assign new elements into the `sources` array.
- Does not cast the array to `Object[]` to alter element types.
- Does not return or store the `sources` array somewhere other code could mutate it.

This is the basis for using `@SafeVarargs`. The annotation helps suppress corresponding warnings at declarations and call sites, yet **does not ask the JVM to automatically prove the method body safe**. Putting it on `breakTypeSafety(...)` in the previous example would be a false commitment.

`@SafeVarargs` is valid on constructors, `static` and `final` methods; since Java 9, it can be used on non-overridable `private` instance methods. Do not apply it to overridable instance methods, because an overriding method could perform unsafe operations.

If you can design an API accepting `List<List<T>>` or `Collection<? extends List<? extends T>>` instead of varargs, generic handling can be easier to control. However, varargs remain useful when calling a method with a flexible number of arguments; use them when the syntactic benefit is clear and safety is thoroughly verified.

## 7. Complete example: seeing warnings, avoiding pollution, and catching mistyped data

Create file **`HeapPollutionDemo.java`** with the following content. The program includes both a part **deliberately causing heap pollution** to observe and parts showing **safe practices**.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

public final class HeapPollutionDemo {

    private HeapPollutionDemo() {
    }

    // Cố ý dùng raw type để quan sát cảnh báo và hậu quả.
    private static void demonstrateRawPollution() {
        List<String> words = new ArrayList<String>();
        words.add("Java");

        List raw = words;       // rawtypes warning
        raw.add(99);            // unchecked warning

        try {
            String word = words.get(1);
            System.out.println(word);
        } catch (ClassCastException expected) {
            System.out.println("Polluted read: ClassCastException");
        }
    }

    // Kiểm tra từng phần tử trước khi xây dựng List<T> mới.
    private static <T> List<T> validatedCopy(
            List<?> source, Class<T> elementType) {

        List<T> result = new ArrayList<T>();
        for (Object item : source) {
            result.add(elementType.cast(item));
        }
        return result;
    }

    // Dùng generic varargs an toàn: chỉ đọc, không rò rỉ mảng.
    @SafeVarargs
    private static <T> List<T> concatenate(
            List<? extends T>... sources) {

        List<T> result = new ArrayList<T>();
        for (List<? extends T> source : sources) {
            result.addAll(source);
        }
        return result;
    }

    // Wrapper kiểm tra kiểu khi ghi qua chính wrapper.
    private static void demonstrateCheckedList() {
        List<String> checked = Collections.checkedList(
                new ArrayList<String>(), String.class);
        checked.add("safe");

        List raw = checked;
        try {
            raw.add(123);
        } catch (ClassCastException expected) {
            System.out.println("Checked list rejected Integer");
        }
    }

    public static void main(String[] args) {
        List<String> first = Arrays.asList("A", "B");
        List<String> second = Arrays.asList("C");

        System.out.println("Concatenated: "
                + concatenate(first, second));

        List<?> external = Arrays.<Object>asList("X", "Y");
        List<String> validated = validatedCopy(external, String.class);
        System.out.println("Validated: " + validated);

        demonstrateRawPollution();
        demonstrateCheckedList();
    }
}
```

### Compile and run

Check tools on your machine:

```sh
java -version
javac -version
```

Then compile from the directory containing the file:

```sh
javac -encoding UTF-8 --release 8 -Xlint:unchecked -Xlint:rawtypes -Xlint:varargs HeapPollutionDemo.java
java HeapPollutionDemo
```

`--release 8` lets you compile the usable syntax and APIs of the lesson at Java 8 compatibility on modern JDKs. The demonstration uses `@SafeVarargs`, added in Java 7, because it is the tool for fixing varargs issues still used today. There is no need or reason to switch back to JDK 5. The set of versions supported by `javac --release` depends on the installed JDK; check `javac --help`.

**Expected run output:**

```text
Concatenated: [A, B, C]
Validated: [X, Y]
Polluted read: ClassCastException
Checked list rejected Integer
```

Two `rawtypes` warnings for `List raw` and two `unchecked` warnings for `raw.add(...)` are **intentional**: the goal of this part is seeing compiler output for code breaking generic safety. Detailed wording or related warning counts may vary across `javac` versions.

### Why is `validatedCopy` safer than an unchecked cast?

`validatedCopy` iterates each object in `List<?>` and uses `Class<T>.cast(item)` to check assignability of **each element** before adding to a new `List<T>`. If the data contains an element not of the target type, it throws `ClassCastException` **right at the validation boundary** and does not return a misidentified list.

Example:

```java
List<?> mixed = Arrays.<Object>asList("ok", 42);

// List<String> bad = (List<String>) mixed; // Unchecked cast.

// Kiểm tra từng phần tử; thất bại khi gặp 42:
List<String> checked = validatedCopy(mixed, String.class);
```

Note: `Class<T>` can check runtime types like `String`, `Integer`, or a concrete class. It **cannot directly represent** a nested parameterized kind like `List<String>` to also check inner elements; `List<String>.class` is invalid. For nested data (`List<List<String>>` or `Map<String, List<Integer>>`), you must check each level or use a decoder/schema verifying structure.

### Limitations of `Collections.checkedList`

`Collections.checkedList(list, String.class)` returns a wrapper performing **type checks when writing through the wrapper**. Thus, even if a caller uses a raw type to call `add(123)` on the wrapper, the invalid write is blocked immediately.

However, the wrapper does not automatically inspect and sanitize values already sitting in the backing list beforehand; moreover, a separate reference to the backing list can continue mutating data without going through the wrapper. Therefore, protecting a reliable data boundary requires managing access to the backing collection or creating a validated copy.

## 8. Reading and handling `javac` warning types

| Common warning | Symptom | Resolution |
| --- | --- | --- |
| `[rawtypes] found raw type: List` | Using `List` instead of `List<T>` or `List<?>`. | Declare full type arguments; if type is unknown, prefer `List<?>`. |
| `[unchecked] unchecked call to add(E)` | Calling a generic method through a raw receiver. | Fix the receiver to a proper parameterized type; avoid writing via raw aliases. |
| `[unchecked] unchecked conversion` | Assigning a raw collection to `List<String>`. | Fix the source signature or validate and copy each element. |
| `[unchecked] unchecked cast` | Casting `Object`, `List<?>`, or raw value to a parameterized type like `List<String>`. | Only cast if backed by a verified guarantee; usually use `<?>` data and validate. |
| `possible heap pollution from parameterized vararg type` | Varargs method has a non-reifiable element type. | Use a non-varargs API, or prove safety and consider `@SafeVarargs`. |
| `unchecked generic array creation for varargs parameter` | Compiler must create an array for generic varargs arguments. | Review the varargs design and the safety of the called method. |

Commonly used options:

```sh
# Quan sát warning liên quan generics và varargs.
javac -Xlint:unchecked -Xlint:rawtypes -Xlint:varargs Example.java

# Quan sát toàn bộ nhóm warning được bật bởi -Xlint:all.
javac -Xlint:all Example.java

# Khi đã loại trừ các ví dụ cố ý unsafe và muốn build thất bại vì warning:
javac -Xlint:all -Werror Example.java
```

`Example.java` in these commands is an **illustrative filename**, to be replaced with the source being built. Do not use `-Werror` with `HeapPollutionDemo.java` when intentionally observing raw/unchecked warnings: warnings will be promoted to compile errors, preventing the run step.

Warnings should be treated as **points to inspect and explain**, not automatically as proof that a heap pollution bug already occurred. Still, in new production code, try to eliminate generic warnings lacking a clear justification.

## 9. When to use `@SuppressWarnings("unchecked")`?

`@SuppressWarnings("unchecked")` **only silences compiler warnings** within the applied scope. It creates no new runtime checks and fixes no already-polluted data.

Avoid:

```java
@SuppressWarnings("unchecked")
static List<String> blindlyTrust(Object value) {
    return (List<String>) value;
}
```

The snippet above can return a `List<Integer>` treated as `List<String>`, and the error will surface at a different usage point. The method also makes it hard for readers to tell **why** the cast was considered valid.

If forced to interact with an external API that cannot be changed immediately, only consider suppression when:

1. There is a **specific invariant** guaranteeing data types that the compiler cannot express/verify.
2. That invariant is confirmed at an appropriate boundary, by runtime checks or a trustworthy contract.
3. The annotation is placed on the **smallest scope** (local variable, dedicated method), with a comment explaining why.
4. You do not simultaneously silence all warnings across an entire class or module just to make the build pass.

In most data flows from untrusted sources, **suppression can be avoided completely** by accepting `Object` or `List<?>`, checking each element's type, and creating a `List<T>` copy like `validatedCopy`.

### An example of API design preserving type safety from the start

```java
static <T> void appendAll(
        List<? extends T> source,
        List<? super T> destination) {

    for (T item : source) {
        destination.add(item);
    }
}
```

The method applies the **PECS** (*Producer Extends, Consumer Super*) principle to ensure every element read from source can be written to destination. It uses no raw types, unchecked casts, or suppressions. This is the preferred direction when designing generic APIs for modern collections.

## 10. Is heap pollution the same as multithreaded data sharing bugs?

No. Heap pollution describes a **violation of a generic type contract**, usually from erasure combined with unverified operations. A program running on just **one thread** can still exhibit it, as in `demonstrateRawPollution`.

Data race bugs under the Java Memory Model are a separate issue. You can have a data race without heap pollution, or heap pollution without a data race. If a collection is used by multiple threads, you must also apply synchronization policies, concurrent collections, or appropriate immutable designs; merely declaring `List<String>` or using wildcards does not automatically make a collection thread-safe.

Separating the two topics helps identify the true root cause: a `ClassCastException` from mistyped data may be a consequence of unchecked operations, not sufficient reason to conclude a bug involving threads, `volatile`, or the garbage collector.

## 11. Principles to apply in modern Java

When writing or reviewing maintained Java code:

- **Prefer full type parameters and wildcards.** Declare `List<String>`, `Map<String, Integer>` when types are known; use `List<?>` or `Map<?, ?>` when merely observing unknown-typed data.
- **Do not use raw types as a default solution.** Backward compatibility with old code is no reason to introduce raw collections into new APIs.
- **Prevent errors at the write source.** Letting the compiler block `names.add(123)` is more effective than waiting for an error at `names.get(...)`.
- **Validate data at boundaries.** For input from reflection, JSON, plugins, or APIs lacking precise generic types, apply appropriate validation before attaching concrete types.
- **Keep generic varargs safe.** Do not write into varargs arrays via aliases; only use `@SafeVarargs` when safe behavior is proven.
- **Keep warnings meaningful.** Use `-Xlint` when compiling and address each warning; suppressions must have justification and narrow scope.
- **Use standard APIs that remain relevant.** `List<?>`, `Collection<? extends T>`, `Collections.checkedList`, `Class<T>.cast`, and `@SafeVarargs` remain valuable. Choose a JDK version and patch level still supported by a vendor.

## 12. Practice exercises

### Exercise 1 — Analyze a path causing pollution

Given the following snippet:

```java
List<Integer> ids = new ArrayList<Integer>();
List raw = ids;
raw.add("wrong");

Integer id = ids.get(0);
```

Answer: where do warnings appear? When does the object begin holding incompatible data? When does the exception occur?

**Guided answer:** the raw type in the `raw` declaration emits a `rawtypes` warning when enabled; `raw.add("wrong")` emits `unchecked` and inserts a mistyped string into the list. The line `ids.get(0)` can throw `ClassCastException` when using the result as `Integer`. Warnings and the exception time are two different stages.

### Exercise 2 — Replace unchecked cast with actual checking

Rewrite:

```java
static List<String> parse(Object value) {
    return (List<String>) value;
}
```

Requirement: check that `value` is a `List<?>`, check that **every element is `String`**, then build a new `ArrayList<String>`. Define an explicit policy when input is `null` or contains `null` elements. Avoid using `@SuppressWarnings("unchecked")`.

**Hint:** use `instanceof List<?>`, iterate `Object` and `String.class.cast(item)`, and define a rule accepting/rejecting `null`.

### Exercise 3 — Evaluate `@SafeVarargs`

Given:

```java
@SafeVarargs
static <T> void bad(List<T>... lists) {
    Object[] alias = lists;
    alias[0] = Arrays.asList("unexpected");
}
```

Why is this annotation untrustworthy? Fix the method into a function that **only reads** the source lists and creates a new collection without leaking or mutating the varargs array.

**Guided answer:** the annotation is the author's promise, not automatic verification. Writing into the array via `Object[]` can break the list element type the caller expects.

### Exercise 4 — Contrast two non-reifiable data types

Analyze:

```java
Object input = new ArrayList<Integer>();

boolean isList = input instanceof List<?>; // Hợp lệ.
List<String> words = (List<String>) input;  // Unchecked cast.
```

Why is `isList` true while `words` is not guaranteed to contain only strings? What happens if integers are added to `ArrayList<Integer>` and elements are retrieved through `words`?

### Exercise 5 — Warnings in a real project

Suppose a pull request adds:

```java
@SuppressWarnings({"rawtypes", "unchecked"})
static void process(List values) {
    values.add(10);
}
```

Propose an appropriate generic signature if the goal is (a) only reading all elements, or (b) adding integers to the passed collection. Explain the difference between `List<?>` and `List<? super Integer>` and why raw types are unnecessary.

## 13. Self-assessment checklist

| Question | Knowledge to grasp |
| --- | --- |
| Is heap pollution a JVM memory management bug? | No; it is a state violating a parameterized type contract. |
| Does seeing `unchecked` guarantee the program will fail? | No; the warning means the compiler cannot fully prove type safety. |
| Why can a delayed error appear at `get()`? | Because erasure limits generic checks; runtime casts occur when retrieving and using elements. |
| Is `List<?>` the same as raw `List`? | No; the wildcard preserves safety checking and restricts write operations. |
| Does `@SafeVarargs` automatically fix an unsafe method? | No; the annotation is a commitment for which the method author is responsible. |
| Does `@SuppressWarnings("unchecked")` verify data at runtime? | No; it only hides compiler warnings. |
| How to handle untyped input data? | Accept `<?>` or `Object`, check structure and each element, then build an explicitly typed target. |

## 14. Standard reference documentation

- [Java Language Specification §4.12.2 — Variables of Reference Type](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.12.2): official description of *heap pollution*.
- [Java Language Specification §4.6 — Type Erasure](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6): how type parameters are erased.
- [Java Language Specification §4.7 — Reifiable Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.7): boundary between types fully checkable and non-checkable at runtime.
- [Java Language Specification §5.5.2 — Checked and Unchecked Narrowing Reference Conversions](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.5.2): conditions under which unchecked casts appear.
- [Java Language Specification §8.4.1 — Formal Parameters](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.1): varargs with non-reifiable types.
- [API `SafeVarargs` — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/SafeVarargs.html): responsibilities and conditions for applying the annotation.
- [API `Collections.checkedList` — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html#checkedList(java.util.List,java.lang.Class)): wrapper checking types on element insertion.
- [`javac` — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `-Xlint` and `-Werror` options.

**Remember:** Type erasure lets Java generics work alongside the JVM type system and existing libraries, yet places limits on runtime checking of type parameters. In modern code, **unchecked warnings are signals to review**, while the most effective prevention is keeping data explicitly typed from the source, using wildcards appropriately, and validating across untyped boundaries.
