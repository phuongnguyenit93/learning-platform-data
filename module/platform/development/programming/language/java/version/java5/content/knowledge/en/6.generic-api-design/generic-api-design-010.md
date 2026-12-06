# Testing Generic Signatures with Valid and Invalid Compilation Cases

> **Chapter:** Designing Generic APIs  
> **Scope:** Generics and wildcards appeared in Java 5 and remain the foundation for designing APIs for collections, data structures, concurrent tasks, and modern Java libraries. This lesson teaches **verifying type contracts directly at compile time**: valid cases must compile, while invalid cases must be rejected by the compiler.  
> **Environment:** A vendor-supported JDK, such as JDK 21 or JDK 25. Illustrative code focuses on features/APIs that remain valuable today; installing JDK 5 is not required.

## 1. Why Must Generic API Design Test Both Valid and Invalid Cases?

A method with a good generic signature does not only handle "properly typed" inputs. It must also **reject calls that the method body cannot process safely**.

For example, you want to copy values from a list of integers to a list capable of holding any kind of number:

```java
List<Integer> source = new ArrayList<Integer>();
List<Number> destination = new ArrayList<Number>();
```

If written as:

```java
static <T> void copyExact(List<T> source, List<T> destination) {
    destination.addAll(source);
}
```

The call `copyExact(source, destination)` is **invalid**: both `List<T>` parameters require the same type parameter, whereas `List<Integer>` and `List<Number>` are not the same type. Java generics are **invariant**: `Integer extends Number` does not imply `List<Integer> extends List<Number>`.

A more flexible signature is:

```java
static <T> void appendAll(
        Collection<? extends T> source,
        Collection<? super T> destination) {

    for (T value : source) {
        destination.add(value);
    }
}
```

`appendAll(source, destination)` is accepted: the source supplies `Integer`, the destination can accept `Number`, and the compiler can infer a suitable type relationship. Meanwhile, `appendAll(List<Integer>, List<String>)` must be rejected because there is no suitable `T` for `Integer` source data to be safely written into a `String` destination.

**Two questions to check when reviewing a generic signature:**

1. **Positive case:** Does it accept every call that matches business requirements?
2. **Negative case:** Does it reject calls that could violate type safety?

A good test suite needs both groups, along with explaining *why* the compiler produces each outcome.

## 2. How to Read Type Contracts in Method Signatures

A generic signature can contain several kinds of constraints:

| Component | Example | Practical Meaning |
| --- | --- | --- |
| Named type parameter | `<T> T first(List<T> values)` | `T` is linked between parameter and return type. |
| Upper bound | `<T extends Number>` | `T` must be a subtype of `Number`. |
| Multiple upper bounds | `<T extends Identified & Comparable<? super T>>` | `T` must satisfy both requirements simultaneously; if a class bound exists, it precedes interfaces. |
| Source wildcard | `Collection<? extends T>` | Elements are safely read as `T`. |
| Destination wildcard | `Collection<? super T>` | An element of type `T` can be written into the collection. |
| Element type unconcerned | `Collection<?>` | Read as `Object`; cannot add non-`null` elements in the usual safe way. |
| Two type variables | `<K, V>` | Key and value are two independent type parameters, linkable across multiple method parameters. |

The **PECS** (*Producer Extends, Consumer Super*) rule is the starting point: sources being **read** typically use `? extends T`, while destinations being **written** typically use `? super T`. If the same kind of data must appear in multiple signature positions, use named type parameters `T`, `K`, `V`.

Read **the entire signature**. A named type parameter does not automatically force two objects to have the same runtime class. The compiler can infer a common supertype when method constraints allow; what must be checked are subtype relationships and actual bounds.

## 3. Setting Up a Compiler-Based Testing Workflow

Use `javac` from a supported JDK directly:

```sh
java -version
javac -version
javac --help
```

In this lesson, examples use syntax and APIs present since Java 5; you can compile targeting Java 8 compatibility on a modern JDK for practice:

```sh
javac -encoding UTF-8 --release 8 -Xlint:all GenericSignatureValid.java
java GenericSignatureValid
```

Meaning:

- `-encoding UTF-8` ensures source contents are read as UTF-8.
- `--release 8` checks syntax, platform APIs, and class format against Java 8, which includes generics features from Java 5; it **does not** test the application on a Java 8 JVM.
- `-Xlint:all` displays warnings such as `rawtypes`, `unchecked`, `varargs`, and other applicable lints.
- The **positive** file must compile successfully and run to produce expected output.
- The **negative** file must be rejected by the compiler with diagnostics matching the intended design cause; do not run the negative file.

Do not mix the **intentionally invalid** snippets below into the positive file. Exact error messages vary across `javac` versions; verify the violated rule rather than depending on a single exact message string.

## 4. Positive Program: Valid Signatures and Accepted Calls

Save the entire following example as **`GenericSignatureValid.java`**. This is a standalone program using collections and generic APIs still common today.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public final class GenericSignatureValid {

    private GenericSignatureValid() {
    }

    interface Identified {
        String id();
    }

    static final class Order implements Identified, Comparable<Order> {
        private final String code;

        Order(String code) {
            this.code = code;
        }

        @Override
        public String id() {
            return code;
        }

        @Override
        public int compareTo(Order other) {
            return code.compareTo(other.code);
        }
    }

    // Nguồn sản xuất T, đích tiêu thụ T.
    static <T> void appendAll(
            Collection<? extends T> source,
            Collection<? super T> destination) {

        for (T value : source) {
            destination.add(value);
        }
    }

    // Liên hệ hai kiểu K và V giữa hai Map.
    static <K, V> void copyEntries(
            Map<? extends K, ? extends V> source,
            Map<? super K, ? super V> destination) {

        for (Map.Entry<? extends K, ? extends V> entry
                : source.entrySet()) {
            destination.put(entry.getKey(), entry.getValue());
        }
    }

    // Chỉ đọc các phần tử Number.
    static double sum(Collection<? extends Number> values) {
        double result = 0.0;
        for (Number value : values) {
            result += value.doubleValue();
        }
        return result;
    }

    // T thỏa đồng thời hai hợp đồng.
    static <T extends Identified & Comparable<? super T>>
    T later(T left, T right) {
        return left.compareTo(right) >= 0 ? left : right;
    }

    // Trả về kiểu T được liên hệ với kiểu phần tử đầu vào.
    static <T> T first(List<? extends T> values) {
        if (values.isEmpty()) {
            throw new IllegalArgumentException("List must not be empty");
        }
        return values.get(0);
    }

    // Trường hợp không cần biết kiểu phần tử.
    static void describe(List<?> values) {
        System.out.println("Count: " + values.size());
    }

    public static void main(String[] args) {
        List<Integer> integers = Arrays.asList(2, 3);
        List<Number> numbers = new ArrayList<Number>();
        List<Object> objects = new ArrayList<Object>();

        appendAll(integers, numbers);
        appendAll(integers, objects);

        System.out.println("Numbers: " + numbers);
        System.out.println("Objects: " + objects);
        System.out.println("Sum: " + sum(integers));

        Map<Integer, String> names =
                new LinkedHashMap<Integer, String>();
        names.put(7, "seven");

        Map<Number, CharSequence> display =
                new LinkedHashMap<Number, CharSequence>();

        copyEntries(names, display);
        System.out.println("Copy: " + display);

        Order winner = later(new Order("A"), new Order("B"));
        System.out.println("Winner: " + winner.id());

        String firstWord = first(Arrays.asList("alpha", "beta"));
        System.out.println("First: " + firstWord);

        describe(integers);
    }
}
```

Compile and run commands:

```sh
javac -encoding UTF-8 --release 8 -Xlint:all GenericSignatureValid.java
java GenericSignatureValid
```

**Expected output:**

```text
Numbers: [2, 3]
Objects: [2, 3]
Sum: 5.0
Copy: {7=seven}
Winner: B
First: alpha
Count: 2
```

Why are those calls valid?

- `appendAll(integers, numbers)`: `Integer` is readable as `Number`, and `List<Number>` accepts `Integer`.
- `appendAll(integers, objects)`: `List<Object>` accepts any `Integer`.
- `sum(integers)`: `Integer` is a subtype of `Number`, so each element can be read as `Number`.
- `copyEntries(names, display)`: source key `Integer` fits destination `Number`, and value `String` fits destination `CharSequence`.
- `later(Order, Order)`: `Order` implements `Identified` and `Comparable<Order>`, satisfying both bounds.
- `first(List<String>)`: the compiler infers the appropriate return type `String`.
- `describe(integers)`: `List<?>` accepts a list with any type argument and reads only its size.

Notice `first` deliberately rejects empty lists. **Successful compilation only proves the type contract**; it does not prove business invariants such as "the list always has elements" or "keys are always non-null".

## 5. Building a Positive/Negative Test Matrix Before Modifying an API

Take the methods in Section 4 as the test contract. When reading the table, treat `List<Integer>` as an object already declared with that type, not a manual cast.

| Call or Assignment Case | Expected | Reason |
| --- | --- | --- |
| `appendAll(List<Integer>, List<Number>)` | **PASS** | Destination can accept `Integer`. |
| `appendAll(List<Integer>, List<Object>)` | **PASS** | `Object` destination can accept `Integer`. |
| `appendAll(List<Number>, List<Integer>)` | **FAIL** | Cannot guarantee writing an arbitrary `Number` into an `Integer` list. |
| `appendAll(List<Integer>, List<String>)` | **FAIL** | Two type families share no compatible write relationship. |
| `sum(List<Integer>)` | **PASS** | Elements are subtypes of `Number`. |
| `sum(List<Double>)` | **PASS** | `Double` is also a subtype of `Number`. |
| `sum(List<String>)` | **FAIL** | `String` does not extend `Number`. |
| `describe(List<Integer>)` | **PASS** | `List<?>` requires no specific element type. |
| `Map<Integer, String>` → `Map<Number, CharSequence>` via `copyEntries` | **PASS** | Both source/destination type pairs are compatible under PECS. |
| `Map<String, Integer>` → `Map<Number, CharSequence>` via `copyEntries` | **FAIL** | Source keys and values do not write safely into destination types. |
| `later(Order, Order)` | **PASS** | Satisfies `Identified` and `Comparable<? super Order>`. |
| `later(String, String)` | **FAIL** | `String` does not implement `Identified`. |
| `List<Number> numbers = new ArrayList<Integer>()` | **FAIL** | Generics are invariant; no subtype relationship exists between those two `List<...>` types. |
| `List<? extends Number> numbers = new ArrayList<Integer>()` | **PASS** | Wildcard allows element type to be a subtype of `Number`. |

**Note:** Each row represents a **test case**, not necessarily single-line copy-pasteable Java code: expressions like `List<Integer>` in parameters are shorthand for a variable of that type. To verify in practice, declare corresponding variables and calls in a test class.

The goal is not "make every case PASS". If a call that cannot be guaranteed safe still compiles, the API accepts a broader scope than intended and its type contract needs review.

## 6. Negative Case A: Generic Invariance and Wildcards

These are **intentionally invalid** snippets. Copy each snippet into a separate test class only when observing the compiler errors.

### 6.1. `List<Integer>` Is Not `List<Number>`

```java
List<Integer> integers = new ArrayList<Integer>();

// Lỗi biên dịch: hai tham số generic không tương thích.
// List<Number> numbers = integers;

// Hợp lệ khi chỉ cần đọc phần tử như Number:
List<? extends Number> reader = integers;
Number value = reader.get(0);
```

If `List<Integer>` were automatically a `List<Number>`, code receiving `List<Number>` could add a `Double` into a list supposed to contain only `Integer`. Wildcard `? extends Number` solves this by allowing **reading** as `Number` while restricting **writing**.

### 6.2. `? extends T` Is a Read Source, Not an Arbitrary Insertion Target

```java
List<Integer> integers = new ArrayList<Integer>();
List<? extends Number> reader = integers;

// Hợp lệ:
Number value = reader.isEmpty() ? 0 : reader.get(0);

// Lỗi biên dịch: kiểu phần tử chính xác chưa biết.
// reader.add(Integer.valueOf(5));
```

`reader` might point to a `List<Integer>`, `List<Double>`, or `List<BigDecimal>`. The compiler cannot permit adding an arbitrary `Integer` while guaranteeing safety across all those possibilities.

### 6.3. `? super T` Is a Write Target, Yet Offers No Type Guarantee on Read

```java
List<? super Integer> destination = new ArrayList<Number>();

destination.add(5);        // Hợp lệ.
Object saved = destination.get(0); // Hợp lệ.

// Lỗi biên dịch: giá trị đọc được chỉ chắc chắn là Object.
// Integer number = destination.get(0);
```

If a method needs to **read and write with the same concrete type**, consider `List<Integer>` or a named type parameter. Choose `? super Integer` only when the contract allows destinations to be `List<Integer>`, `List<Number>`, or `List<Object>`.

## 7. Negative Case B: Testing Type Parameter Inference Between Source and Destination

Method:

```java
static <T> void appendAll(
        Collection<? extends T> source,
        Collection<? super T> destination) {
    for (T value : source) {
        destination.add(value);
    }
}
```

The following calls are designed **not** to compile:

```java
List<Number> numbers = new ArrayList<Number>();
List<Integer> integers = new ArrayList<Integer>();
List<String> words = new ArrayList<String>();

// Sai: Number có thể chứa Double nên không ghi vào List<Integer>.
// appendAll(numbers, integers);

// Sai: Integer không thể được ghi an toàn vào List<String>.
// appendAll(integers, words);
```

Do not patch around them with raw types or unchecked casts:

```java
// Không nên dùng để "chữa" lỗi generic:
// appendAll((Collection) integers, (Collection) words);
```

That raw cast may reduce the compiler's response to an `unchecked` warning, while letting mismatched data flow into the collection. Later reading an element as `String` can throw `ClassCastException`.

### Why Doesn't `<T>` Always Force Both Arguments to Share the Same Class?

Consider:

```java
static <T> T chooseLeft(T left, T right) {
    return left;
}

Object chosen = chooseLeft(1, "one"); // Có thể hợp lệ.
```

The compiler can infer a suitable common type (`Object` or an appropriate supertype) accepting both `Integer` and `String`. Declaring `<T>` does not mean both arguments must have the **exact same runtime class**.

In `appendAll`, a stricter condition applies: `T` must simultaneously fit data **read from source** and data **writable to destination**. It is this directional constraint via the two wildcards that rejects unsafe calls.

## 8. Negative Case C: Bounds and Intersection Bounds

A signature requiring at least two capabilities:

```java
interface Identified {
    String id();
}

static <T extends Identified & Comparable<? super T>>
T later(T left, T right) {
    return left.compareTo(right) >= 0 ? left : right;
}
```

The signature demands that `T` must:

- Be a subtype of `Identified` so `id()` can be called.
- Be comparable to `T` or a supertype of `T` via `Comparable<? super T>`.

A type implementing only `Comparable` is insufficient.

```java
String a = "A";
String b = "B";

// Sai: String triển khai Comparable<String> nhưng không triển khai Identified.
// String laterWord = later(a, b);
```

A type implementing only `Identified` without implementing `Comparable` is also rejected.

### Class/Interface Order in Multiple Bounds

```java
// Hợp lệ: Number (lớp) đứng trước Comparable (giao diện).
static <T extends Number & Comparable<? super T>>
T maxNumber(T left, T right) {
    return left.compareTo(right) >= 0 ? left : right;
}

// Sai: không được đặt lớp Number sau giao diện Comparable.
// static <T extends Comparable<T> & Number> T broken(T value) {
//     return value;
// }
```

If there is a class bound, it must appear **first**, followed by interface bounds. Multiple bounds must also be genuinely compatible. With two interfaces, ordering can change the type variable's erasure; hence changing order in a **public API** can affect binary compatibility even if source calls still compile.

### Do Not Add Bounds Unused by the Method Body

If a method simply returns the first element of a list, then:

```java
static <T> T first(List<? extends T> values) {
    return values.get(0);
}
```

is enough; requiring `T extends Number` would **unnecessarily exclude** `List<String>`. Design the minimal bound set that keeps needed positive cases valid while ensuring every operation in the method body is legal.

## 9. Negative Case D: Multiple Type Parameters and Nested Collections

When an API works with `Map<K, V>` or nested generics, examine **each type parameter** and **each collection layer**.

Entry-copying method:

```java
static <K, V> void copyEntries(
        Map<? extends K, ? extends V> source,
        Map<? super K, ? super V> destination) {
    for (Map.Entry<? extends K, ? extends V> entry
            : source.entrySet()) {
        destination.put(entry.getKey(), entry.getValue());
    }
}
```

**Positive case:**

```java
Map<Integer, String> source = new HashMap<Integer, String>();
Map<Number, CharSequence> target =
        new HashMap<Number, CharSequence>();

copyEntries(source, target);
```

**Negative case:**

```java
Map<String, Integer> source = new HashMap<String, Integer>();
Map<Number, CharSequence> target =
        new HashMap<Number, CharSequence>();

// Sai: String không thể là khóa Number; Integer không là CharSequence.
// copyEntries(source, target);
```

Having `Object` as a common supertype is not enough: the declared destination has **explicit key/value type restrictions**, so writes must respect both.

### Testing Errors at the Outer `List` Layer

```java
List<List<Integer>> nested =
        new ArrayList<List<Integer>>();

// Sai: wildcard ở List bên trong không biến List bên ngoài thành hiệp biến.
// List<List<? extends Number>> wrong = nested;

// Hợp lệ khi chỉ đọc những List con:
List<? extends List<? extends Number>> reader = nested;
```

With nested generics, the compiler checks invariance and wildcards at each level in turn; a wildcard on an inner layer **does not automatically apply** to the outer layer. An API accepting nested collections must clearly define whether it only reads the outer structure, modifies sublists, or adds new sublists.

## 10. Negative Case E: Type Erasure and Clashing Signatures

Java generics use **type erasure**. After compilation, `List<String>` and `List<Integer>` both have raw type `List`, so two methods cannot be overloaded solely on these type arguments.

```java
// Hai khai báo đặt trong cùng một lớp: lỗi name clash.
static void inspect(List<String> words) {
    System.out.println(words.size());
}

static void inspect(List<Integer> ids) {
    System.out.println(ids.size());
}
```

Both erase to parameter `List` in the JVM signature, causing a clash. Compiler rejection here is necessary to avoid two methods indistinguishable after erasure.

**Proper design approach:**

```java
static void inspectWords(List<String> words) {
    System.out.println(words.size());
}

static void inspectIds(List<Integer> ids) {
    System.out.println(ids.size());
}
```

If handling is identical for every element type, use one general method:

```java
static void inspectAny(List<?> values) {
    System.out.println(values.size());
}
```

A related issue:

```java
Object object = new ArrayList<String>();

// Không hợp lệ: không thể kiểm tra tham số String của List tại runtime.
// boolean isStringList = object instanceof List<String>;

// Hợp lệ: kiểm tra được phần raw List, không biết kiểu phần tử.
boolean isList = object instanceof List<?>;
```

Do not use `instanceof List<String>` to resolve compile-time signature errors; runtime lacks the `String` type argument information on the list object in the way needed for that check.

### Unchecked Warnings Still Differ from Compile Errors

```java
List<String> words = new ArrayList<String>();
List raw = words;
raw.add(123); // Có thể biên dịch với cảnh báo unchecked.
```

With `-Xlint:rawtypes -Xlint:unchecked`, the compiler warns that the type contract has been weakened; it **does not necessarily reject** the source unless `-Werror` is enabled. Data inside `words` can suffer heap pollution and throw `ClassCastException` when reading an element as `String`.

When testing a **negative case that must fail**, do not rely on a raw-type warning. Choose an operation that genuinely violates a compiler-enforced generic relationship, or enable `-Werror` to treat warnings as errors once agreed upon by the team.

## 11. Negative Lab Exercise: Creating a File That Intentionally Fails Compilation

To observe the compiler rejecting an invariance violation, create a **separate** file named `GenericSignatureInvalid.java`:

```java
import java.util.ArrayList;
import java.util.List;

public final class GenericSignatureInvalid {

    private GenericSignatureInvalid() {
    }

    public static void main(String[] args) {
        List<Integer> integers = new ArrayList<Integer>();
        integers.add(10);

        // Cố ý sai: List<Integer> không phải List<Number>.
        List<Number> numbers = integers;

        System.out.println(numbers.size());
    }
}
```

Compile independently from the positive file:

```sh
javac -encoding UTF-8 --release 8 -Xlint:all GenericSignatureInvalid.java
```

**Expected:** `javac` exits with a **non-zero exit code** and reports an incompatible types error, because `List<Integer>` cannot be converted to `List<Number>`. No valid class file is produced to run from this failed compilation.

To test the fix, replace **only** the offending line with:

```java
List<? extends Number> numbers = integers;
```

Keep `System.out.println(numbers.size())` and recompile; the program is valid because it only reads the size. If you try adding `numbers.add(3)` to this fix, the compiler rejects it again because an `extends` wildcard disallows writing arbitrary concrete values.

### Adding Negative Cases Round by Round

After testing the first case, edit the **test file** so that only one intentional violation exists at a time:

1. Change to `List<? extends Number> numbers = integers; numbers.add(5);` and expect rejection.
2. Try assigning `List<? super Integer> destination = new ArrayList<Number>(); Integer x = destination.get(0);` and expect an error on the `Integer` assignment.
3. Add a `sum(Collection<? extends Number>)` method and pass `List<String>`, expecting a bound incompatibility error.
4. Add two overloads `inspect(List<String>)` and `inspect(List<Integer>)`, expecting a `name clash` due to erasure.
5. Replace an interface bound on `later` with a type failing the constraint, expecting a type inference error.

Do not bundle all violations into a single compilation when learning a rule: one error can cascade into multiple diagnostics, obscuring the primary cause.

## 12. Writing the Test Table as an API Contract

For each important generic method in a library, you can build a similar test table:

| ID | Input / Call | Expected | What Is Being Tested |
| --- | --- | --- | --- |
| P01 | `appendAll(List<Integer>, List<Number>)` | PASS | Source/destination PECS |
| P02 | `appendAll(List<Integer>, List<Object>)` | PASS | Consumer accepts subtype |
| N01 | `appendAll(List<Number>, List<Integer>)` | FAIL | Consumer does not accept wider supertype |
| N02 | `appendAll(List<Integer>, List<String>)` | FAIL | Unsafe type relationship |
| P03 | `sum(List<Double>)` | PASS | Upper bound `Number` |
| N03 | `sum(List<String>)` | FAIL | Violates upper bound |
| P04 | `later(Order, Order)` | PASS | Multiple bounds |
| N04 | `later(String, String)` | FAIL | Missing `Identified` |
| P05 | `copyEntries(Map<Integer,String>, Map<Number,CharSequence>)` | PASS | Two related type parameters |
| N05 | `copyEntries(Map<String,Integer>, Map<Number,CharSequence>)` | FAIL | Mismatch on both key and value |
| N06 | Two overloads differing by `List<String>` and `List<Integer>` | FAIL | Erasure and name clash |
| P06 | `describe(List<Integer>)` | PASS | Wildcard requires no element type knowledge |

In a build pipeline, the **positive** group must always compile cleanly; the **negative** group consists of test/fixture files separated from production sources and verified against **expected compiler failure**. If using a compilation-testing tool or a dedicated build script, verify both the exit code and the diagnostic cause.

Do not place negative fixtures inside production sources and suppress errors: that breaks ordinary build steps. These are independent **type-contract checks**, complementing runtime unit tests.

### When Should a Signature Be Changed?

A change from:

```java
static <T> void appendAll(Collection<T> source, Collection<T> destination)
```

to:

```java
static <T> void appendAll(
        Collection<? extends T> source,
        Collection<? super T> destination)
```

widens the set of valid calls. Yet before changing a published API, check:

- **Behavior inside the method body:** does the new signature still allow required operations?
- **Source compatibility:** do existing calls and surrounding overloads still infer unambiguously?
- **Erasure and binary compatibility:** do the JVM signature, erased return type, and bounds change?
- **Business contract:** could accepting wider source/destination types enable forbidden behavior, such as inadvertently overwriting existing data?

Not every wildcard change alters the post-erasure JVM signature; however, because generic APIs interact with overload resolution, type inference, reflection, and binary clients, evaluate both source compatibility and binary compatibility when releasing libraries.

## 13. Common Mistakes When Designing Test Cases

| Misconception | Why Wrong | Fix |
| --- | --- | --- |
| "If it runs, the signature is right." | Runtime tests do not cover calls that should be rejected before running. | Include both positive and negative compilation cases. |
| "`List<Integer>` is `List<Number>` because `Integer extends Number`." | Generics are invariant. | Use `? extends Number` for read sources. |
| "`? super Integer` reads safely as `Integer`." | Destination might be `List<Object>`. | Read as `Object` or use a concrete element type. |
| "`<T>` forces all arguments to share one runtime class." | Compiler can infer a common supertype. | Precisely define needed constraints across parameters/return type. |
| "Two overloads differ by `List<String>` and `List<Integer>`." | Erasure causes signature clash. | Rename or use one general generic method. |
| "Failed compile due to `-Xlint` counts as a negative test." | Warnings are not necessarily errors. | Distinguish compiler errors from warnings; use `-Werror` only under clear policy. |
| "Raw casts make APIs more flexible." | Can break type safety and cause heap pollution. | Use type parameters, wildcards, and boundary validation. |
| "Adding more bounds is always better." | Narrows valid calls and can affect erasure. | Declare only bounds the method body truly needs. |

## 14. Self-Practice Exercises

### Exercise 1 — Designing a Signature to Match Expected Matrix

Write a `moveValues` method so that:

- Accepting `List<Integer>` → `List<Number>`: **PASS**.
- Accepting `List<Integer>` → `List<Object>`: **PASS**.
- Accepting `List<String>` → `List<CharSequence>`: **PASS**.
- Accepting `List<Number>` → `List<Integer>`: **FAIL**.
- Accepting `List<String>` → `List<Integer>`: **FAIL**.

**Hint:** Use `<T>` with producer `Collection<? extends T>` and consumer `Collection<? super T>`. Then write separate positive and negative programs to observe the results.

### Exercise 2 — Fixing an Overly Broad Constraint

The snippet below does not guarantee elements are comparable:

```java
static <T> T larger(T left, T right) {
    // Không thể gọi left.compareTo(right) với T chưa bị ràng buộc.
    return left;
}
```

Fix it so `compareTo` can be called safely. Verify `String` and `Integer` in separate pairs; test a class that does not implement `Comparable`.

**Hint:** `<T extends Comparable<? super T>>` is a common bound.

### Exercise 3 — Checking Nested Generics

Create:

```java
List<List<Integer>> groups =
        new ArrayList<List<Integer>>();
```

Explain why assigning to `List<List<? extends Number>>` is rejected, whereas assigning to `List<? extends List<? extends Number>>` can be valid. Check whether a `List<Double>` can be added to the second variable, and why.

### Exercise 4 — Designing a `Map` Copy Method

Write `copyEntries` accepting `Map<Integer, String>` as source and `Map<Number, CharSequence>` as destination, while rejecting `Map<String, Integer>` written into `Map<Number, CharSequence>`. Do not use raw types or unchecked casts.

**Hint:** `<K, V>` with `extends` wildcards on source and `super` wildcards on destination.

### Exercise 5 — Classifying Warnings and Errors

Read the three cases:

```java
List<String> names = new ArrayList<String>();

// A: lỗi biên dịch nếu bỏ comment.
// names.add(99);

// B: cảnh báo khi bật -Xlint:rawtypes/-Xlint:unchecked.
List raw = names;
raw.add(99);

// C: lỗi ở runtime có thể xuất hiện khi đọc phần tử đã bị chèn sai.
// String second = names.get(0);
```

**Practice note:** in the snippet above, `names` is initially empty so consider the index of the element actually added. After `raw.add(99)`, the mistyped element is at index 0. Distinguish when the compiler emits a warning in B from when the read causes `ClassCastException` in C if uncommented.

### Exercise 6 — Evaluating a Library Change

A team proposes changing a library method from `Collection<T>` to `Collection<? extends T>` to accept more callers. List the newly enabled positive cases, `add` operations in the method body that may stop compiling, and overload/type-inference points to check before releasing the new version.

## 15. Checklist Before Approving a Generic Signature

Be able to answer these questions:

1. **Read or write?** Is each collection parameter in the method a producer, consumer, or both?
2. **Are there relationships between parameters?** If so, do `T`/`K`/`V` variables link those relationships?
3. **Which bounds are needed?** Do class/interface bounds reflect the exact methods used?
4. **Is the set of valid calls broad enough?** Do typical caller positive cases compile?
5. **Are forbidden calls actually rejected?** Do negative cases report compile errors for the right reason?
6. **Does it touch erasure?** Could overloads, bridge methods, raw types, and the first bound affect the API?
7. **Are there unchecked warnings?** If so, is it a legacy boundary needing validation, or an unsafe signature design?
8. **Does runtime code have conditions outside the type system?** Nulls, empty lists, duplicate keys, thread safety, and business rules still require separate testing.

## 16. Official References

- [Java Language Specification `4.4 — Type Variables](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.4): type parameters and bounds.
- [Java Language Specification `4.5 — Parameterized Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.5): parameterized types, wildcards, and type relationships.
- [Java Language Specification `4.6 — Type Erasure](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6): post-erasure signatures.
- [Java Language Specification `5.1.10 — Capture Conversion](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.10): how the compiler handles wildcards.
- [Java Language Specification `8.4.4 — Generic Methods](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.4): declaring method type parameters.
- [Java Language Specification `15.12 — Method Invocation Expressions](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12): method applicability and overload resolution.
- [`javac` Documentation — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): checking `--release`, `-Xlint`, and compiler options.
- [`Collection<E>` API — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collection.html): collection method model and current generic signatures.

**Expected outcome of a good generic API:** Calls conforming to the contract can be proven safe by the compiler, and calls breaking the contract are caught **before running**. Using a positive/negative compilation table alongside runtime examples is a direct way to verify this design in modern Java.
