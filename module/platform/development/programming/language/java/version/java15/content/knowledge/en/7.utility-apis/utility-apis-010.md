# Constant Descriptions vs. Value Conversions in Java

> **Scope:** This lesson belongs to the **Utility APIs** group in the Java 15 module. It focuses on `describeConstable()`, `Constable`, `ConstantDesc`, and how they differ from **value conversion** APIs such as `String.valueOf(...)`, `Integer.valueOf(...)`, `Integer.parseInt(...)`, and `toString()`. All constant APIs presented are standardized and continue to be used on JDK 17, 21, 25, and modern JDKs. You do not need to run JDK 15 or enable preview features to study this lesson.

## 1. Distinguishing Two Different Questions

Ask two questions about a Java value, such as the integer 42:

1. **Constant description:** "Can this value be represented as a **nominal constant descriptor** used in the JVM constant pool model?"
2. **Value conversion:** "Which API do I use to convert the number 42 into the string `"42"`, or parse the string `"42"` into the number 42?"

These two questions have **different purposes and return types**.

```java
Integer number = 42;

// Ask how to describe the value as a loadable constant.
java.util.Optional<Integer> description = number.describeConstable();

// Convert the number to text.
String text = String.valueOf(number);

// Parse text to obtain a primitive integer.
int parsed = Integer.parseInt(text);
```

Here:

- `description` is an `Optional<Integer>`, belonging to the constant-description mechanism.
- `text` is a `String` containing `"42"`.
- `parsed` is a primitive `int` equal to 42.
- Even though several values look identical when printed, their API semantics are **not** the same.

In particular, **`describeConstable()` is not an alias for `toString()`, `String.valueOf()`, or `parseInt()`**. Its purpose is neither turning an arbitrary value into user-facing text nor parsing text into a data type.

## 2. What Are `Constable` and `ConstantDesc`?

The core types reside in Java's `java.lang.constant` package:

| Component | Role | Key note |
| --- | --- | --- |
| `Constable` | Interface for value types capable of **describing themselves with a nominal descriptor** | Declares `describeConstable()` |
| `ConstantDesc` | Interface representing a **nominal descriptor for a loadable constant** | Has `resolveConstantDesc(MethodHandles.Lookup)` |
| `ClassDesc` | Nominal descriptor for a `Class` type | Can hold descriptor forms like `Ljava/lang/String;` |
| `MethodTypeDesc`, `MethodHandleDesc` | Nominal descriptors for method types or method handles | Useful for bytecode processing and dynamic linking |
| `DynamicConstantDesc<T>` | Describes a dynamic constant via a bootstrap method and arguments | Used, for example, to represent certain enum or wrapper types |
| `Optional` | Wrapper holding the result if a descriptor exists | `Optional.empty()` means no description could be created per the API |

The `Constable` interface declares the general form:

```java
Optional<? extends ConstantDesc> describeConstable();
```

Some implementing classes have **more specific return types**. For example, `String` returns `Optional<String>`, while `Class<?>` returns `Optional<ClassDesc>`. They still satisfy `Constable`'s general contract.

### What Does "Nominal Description" Mean?

`ConstantDesc` represents **information sufficient to describe or, when appropriate, resolve a constant value in a class-loading context**. Think of it as a **recipe or symbolic link** for classfile/bytecode processing systems:

- `ClassDesc` can describe the class `java.lang.String` using the descriptor `Ljava/lang/String;`.
- When needed, a descriptor can be **resolved** in a `MethodHandles.Lookup` context to obtain the corresponding value.
- Resolution can depend on **class loaders, accessibility, class/method names, and the runtime environment**; it is not guaranteed to always succeed.
- A descriptor is **not inherently a display string**, nor does calling `describeConstable()` cause data to be written immediately into the constant pool.

This forms the foundation for tools that read/write bytecode, analyze programs, and work with `ldc` instructions, constant pools, and dynamic linking. For programs managing forms, processing numbers, or printing ordinary messages, value conversion APIs are usually what you actually need.

## 3. Why Does `describeConstable()` Return `Optional`?

A `Constable` type may be able to describe **some instances but not all instances**. Therefore:

```java
import java.lang.constant.Constable;
import java.lang.constant.ConstantDesc;
import java.util.Optional;

class DescriptorHelpers {
    static Optional<? extends ConstantDesc> describe(Constable value) {
        return value.describeConstable();
    }
}
```

This is a **standalone utility class without `main`**, solely demonstrating the return type when called through the interface. It does not decode, convert, or print values.

Meaning of the result:

- `Optional.of(descriptor)`: the current instance **can provide a description**.
- `Optional.empty()`: that instance **cannot provide a description** according to the type's rules. Do not automatically treat that as a programming bug.
- Calling `get()` on an empty `Optional` throws `NoSuchElementException`; use `isPresent()`, `ifPresent(...)`, or `orElseThrow()` when a descriptor is guaranteed to exist.
- `Optional` is not a type-conversion mechanism. The value inside remains a concrete `ConstantDesc`.

Real-world example: not every `MethodHandle` has a supported nominal descriptor; handles built via combinators may not be describable like a direct method handle.

**Do not confuse `Optional.empty()` with `null`**: it is a valid state explicitly represented by the API. You cannot call `null.describeConstable()`; calling it on `null` results in a `NullPointerException`.

## 4. Typical Descriptor Types Used Today

| Original value | Call | Result type | Notable point |
| --- | --- | --- | --- |
| `String`, e.g. `"Java"` | `"Java".describeConstable()` | `Optional<String>` | `String` itself is both the value and a `ConstantDesc` |
| `Integer`, e.g. `Integer.valueOf(42)` | `number.describeConstable()` | `Optional<Integer>` | `Integer` describes itself using the same instance |
| `Long`, `Float`, `Double` | `value.describeConstable()` | Corresponding `Optional<Long/Float/Double>` | These wrappers also implement `ConstantDesc` |
| `Class<?>`, e.g. `String.class` | `String.class.describeConstable()` | `Optional<ClassDesc>` | Symbolic descriptor for the **class**, not its display name |
| `Enum`, e.g. `Status.READY` | `Status.READY.describeConstable()` | `Optional<Enum.EnumDesc<Status>>` | Describes an enum constant via a specialized descriptor, if creatable |
| `Boolean`, `Byte`, `Short`, `Character` | `value.describeConstable()` | Corresponding `Optional<DynamicConstantDesc<...>>` | Uses dynamic descriptions per the API; do not force every descriptor into a `String` |

Note that `Optional<Long/Float/Double>` in the table is **shorthand notation for explanation**, not valid Java generic syntax. Each class has its own type, such as `Optional<Long>` and `Optional<Double>`.

**For `String` and `Integer`:** calling `describeConstable()` typically yields an `Optional` holding **the very instance you already have**. Thus, when printing the descriptor to the console, the output **may look identical to text produced by `valueOf`**, yet the API mechanism and return type remain different.

**For `Class` and `Enum`:** the descriptor is typically a specialized descriptor object. This is why you must never infer that `describeConstable()` always returns a "string representation" of the value.

## 5. Complete Program: Describing and Resolving Constants

Create the file **`ConstantDescriptionDemo.java`** with the following content. The example uses Java 17+, `java.base` classes, and values accessible within the program.

```java
import java.lang.constant.ClassDesc;
import java.lang.invoke.MethodHandles;
import java.util.Optional;

public class ConstantDescriptionDemo {
    enum Status { READY, DONE }

    public static void main(String[] args)
            throws ReflectiveOperationException {

        String text = "Java";
        Optional<String> textDesc = text.describeConstable();
        System.out.println("string.present=" + textDesc.isPresent());
        System.out.println("string.desc=" + textDesc.orElseThrow());

        Integer count = Integer.valueOf(42);
        Optional<Integer> intDesc = count.describeConstable();
        System.out.println("integer.present=" + intDesc.isPresent());
        System.out.println("integer.desc=" + intDesc.orElseThrow());

        ClassDesc classDesc =
                String.class.describeConstable().orElseThrow();
        System.out.println("class.desc="
                + classDesc.descriptorString());
        System.out.println("class.resolved="
                + (classDesc.resolveConstantDesc(MethodHandles.lookup())
                        == String.class));

        Optional<Enum.EnumDesc<Status>> statusDesc =
                Status.DONE.describeConstable();
        System.out.println("enum.present=" + statusDesc.isPresent());
        System.out.println("enum.name="
                + statusDesc.orElseThrow().constantName());
        System.out.println("enum.resolved="
                + (statusDesc.orElseThrow()
                        .resolveConstantDesc(MethodHandles.lookup())
                        == Status.DONE));
    }
}
```

Run on JDK 17 or newer:

```bash
javac -encoding UTF-8 ConstantDescriptionDemo.java
java ConstantDescriptionDemo
```

**Expected stdout on JDK 17+:**

```text
string.present=true
string.desc=Java
integer.present=true
integer.desc=42
class.desc=Ljava/lang/String;
class.resolved=true
enum.present=true
enum.name=DONE
enum.resolved=true
```

Analysis:

1. `text.describeConstable()` returns `Optional<String>` containing `"Java"`. Printing that `String` to the console displays `Java`, yet **no String-to-String conversion step occurs**.
2. `count.describeConstable()` returns `Optional<Integer>` containing the `Integer` value 42. `println` **automatically formats** the `Integer` when printing, so the screen also displays `42`; this is **not** a `String` value returned by `describeConstable`.
3. `String.class.describeConstable()` returns a `ClassDesc`, and `descriptorString()` returns the JVM descriptor string: `Ljava/lang/String;`. This form **differs** from the human-readable Java name `java.lang.String`.
4. `classDesc.resolveConstantDesc(MethodHandles.lookup())` resolves the descriptor using the current lookup; for the public `String.class`, the result is the `String` class itself.
5. `Status.DONE.describeConstable()` returns an `EnumDesc<Status>` in this example. `constantName()` is `DONE`; resolving with the lookup of the enclosing class returns the `Status.DONE` constant.

**Why `throws ReflectiveOperationException`?** Resolving a descriptor may require loading or accessing a type by name and can fail. The API signature allows throwing checked reflection exceptions. Do not casually call resolve on descriptors from untrusted sources just to "inspect what it is".

## 6. Value Conversion: The Job of `valueOf`, `parseInt`, and `toString`

The following table places these APIs side by side to avoid name confusion:

| API | Input | Output | Purpose |
| --- | --- | --- | --- |
| `someConstable.describeConstable()` | An instance supporting `Constable` | `Optional<? extends ConstantDesc>` or specialized `Optional` | Obtain a **nominal constant descriptor**, if available |
| `someDesc.resolveConstantDesc(lookup)` | Descriptor and lookup context | Described value, or resolution error | Resolve the description to a JVM entity |
| `String.valueOf(42)` | Numeric `int` value | `String` `"42"` | Convert a value to text |
| `String.valueOf((Object) item)` | Any object | `String` representation (uses the object's `toString` if non-null) | Display/write text |
| `Integer.toString(42)` | `int` | `String` `"42"` | Convert an integer to decimal digits |
| `Integer.parseInt("42")` | Valid `String` | primitive `int` 42 | Parse text into a number |
| `Integer.valueOf("42")` | Valid `String` | `Integer` 42 | Parse and obtain a wrapper object |
| `Integer.valueOf(42)` | primitive `int` | `Integer` 42 | Obtain a wrapper object, possibly using internal cache |
| `String.format("%04d", 7)` | Pattern and arguments | `String` `"0007"` | Format a string per `Formatter` rules |
| `Enum.valueOf(Status.class, "DONE")` | Enum class and exact name | `Status.DONE` | Look up an enum constant by name |

Remember that `valueOf` **does not have a single universal meaning** across all classes. `String.valueOf` targets a **`String`** result; `Integer.valueOf` targets an **`Integer`** result; `Enum.valueOf` looks up an enum value by name. Always read the **owning class and parameter types** to understand it accurately.

### Example of Losing Original Formatting During Conversion

Suppose external data has the value `"0042"`. Converting it to a number loses the **two leading zeros**, because the integer 42 retains no information about the original digit formatting.

Create **`ValueConversionDemo.java`**:

```java
public class ValueConversionDemo {
    public static void main(String[] args) {
        String raw = "0042";

        int parsed = Integer.parseInt(raw);
        Integer boxed = Integer.valueOf(raw);
        String reconstructed = String.valueOf(parsed);

        System.out.println("raw=" + raw);
        System.out.println("parsed=" + parsed);
        System.out.println("boxed=" + boxed);
        System.out.println("reconstructed=" + reconstructed);
        System.out.println("sameText=" + raw.equals(reconstructed));

        System.out.println("hasDescriptor="
                + raw.describeConstable().isPresent());
        System.out.println("describedText="
                + raw.describeConstable().orElseThrow());

        try {
            Integer.parseInt("four");
        } catch (NumberFormatException ex) {
            System.out.println("invalidNumber=true");
        }
    }
}
```

Run command:

```bash
javac -encoding UTF-8 ValueConversionDemo.java
java ValueConversionDemo
```

**Exact stdout:**

```text
raw=0042
parsed=42
boxed=42
reconstructed=42
sameText=false
hasDescriptor=true
describedText=0042
invalidNumber=true
```

Explanation:

- `parseInt("0042")` parses into `int` 42. `Integer.valueOf("0042")` parses and returns wrapper `Integer` 42.
- `String.valueOf(parsed)` constructs text from the **numeric value**, yielding `"42"`; it has no knowledge that the original string had two leading zeros.
- `raw.describeConstable()` describes **the `String` `"0042"` itself**; for `String`, the description is the string itself and still preserves the two leading zeros.
- `Integer.parseInt("four")` throws `NumberFormatException`; this is a **string-to-number conversion error**, unrelated to `Constable`'s `Optional.empty()`.

If you handle **student IDs, postal codes, or invoice numbers** where leading zeros carry meaning, keep them as `String` and **do not automatically call `parseInt`** merely because all characters are digits.

## 7. Is a `String` Serving as Its Own Descriptor a Type Conversion?

No. Under current APIs, `String` and `Integer` implement **both `Constable` and `ConstantDesc`**. That allows them to serve as both **the value** and **the nominal description of that value** within the JVM model.

```java
String s = "hello";
String desc = s.describeConstable().orElseThrow();
boolean sameText = s.equals(desc);
```

`sameText` is `true`. Yet the accurate statement is "`describeConstable` succeeded in providing a description; for `String`, the description is that string itself". Do not say "it converted the `String` to a new descriptor type with identical text".

Compare:

```java
String original = "0042";
String descriptor = original.describeConstable().orElseThrow();
int numeric = Integer.parseInt(original);
String converted = String.valueOf(numeric);
```

- `descriptor` remains `"0042"`, because this `String`'s constant description preserves the original value.
- `numeric` is `int` 42.
- `converted` is `"42"`, reflecting the parsed numeric value.

This is a direct way to see that **constant descriptions** and **value conversions** belong to two different categories of behavior.

### `ConstantDesc` and Resolving Descriptions

A `ConstantDesc` has the method:

```java
Object resolveConstantDesc(
        java.lang.invoke.MethodHandles.Lookup lookup)
        throws ReflectiveOperationException;
```

This is the **general interface signature**; subtypes may declare more specific return types.

- For `String`, `Integer`, and similar static values, resolving the descriptor essentially returns the described value.
- For `ClassDesc`, the result involves a `Class<?>` within the class-loading and access-control context.
- For `EnumDesc` or dynamic constants, resolution may rely on bootstrap methods and associated class information.
- Having a descriptor **does not guarantee** resolution will succeed in **every** class loader or environment.

Treat `resolveConstantDesc` as a **JVM model API** operation, not a user-data parsing method.

## 8. "Constant" Here Is Not Synonymous with the `final` Keyword

In Java, the word **constant** appears in multiple contexts:

- `final int count = 10;`: a variable that cannot be **reassigned** after initialization under language rules. Specific cases may qualify as a *constant variable* per the JLS if they satisfy type and constant-expression rules.
- `static final int LIMIT = 10;`: a familiar pattern for declaring numeric constants; cases that do not meet constant-expression rules must still be distinguished.
- `Constable` / `ConstantDesc`: an API for **describing JVM loadable constants**. Being able to produce a descriptor is not a way to declare `final` variables, does not make arbitrary instances immutable, and is not a long-term data storage mechanism.

```java
final String name = "Java";
String other = String.valueOf(123);
boolean canDescribe = name.describeConstable().isPresent();
```

`final` only expresses a **reassignment constraint** on the `name` variable. `name` can produce a descriptor because of the **`String` type and instance**, not because of the `final` keyword.

Conversely, a `String` instance **not stored in a `final` variable** still has `describeConstable()`:

```java
String current = "first";
current = "second";
boolean present = current.describeConstable().isPresent();
```

`present` is `true`, because the current `String` value can still describe itself.

## 9. When Should You Use Which API?

**Reading/writing classfiles or generating bytecode:** use `ClassDesc`, `MethodTypeDesc`, `ConstantDesc`, and related APIs when representing constant operands or type names per JVM standards. `describeConstable()` can help extract descriptors from existing instances.

**Displaying item counts or scores in a UI:** use `String.valueOf`, `String.format`, or locale-aware formatting APIs. Do not create descriptors just to obtain digits to print.

**Reading numbers from forms or CSV files:** use `Integer.parseInt` or `Integer.valueOf`, validate input format, and handle `NumberFormatException`. This is genuine data parsing.

**Looking up an enum value from trusted text:** use `Enum.valueOf(Status.class, "DONE")` or `Status.valueOf("DONE")` with the exact name, handling errors if it does not exist. `Enum.EnumDesc` is for nominal descriptions; it does not replace everyday name-to-enum lookup APIs.

**Checking whether an instance can be described:** call `describeConstable()` and inspect the `Optional`:

```java
import java.lang.constant.Constable;
import java.lang.constant.ConstantDesc;
import java.util.Optional;

class DescribeCheck {
    static boolean hasDescription(Constable value) {
        Optional<? extends ConstantDesc> result =
                value.describeConstable();
        return result.isPresent();
    }
}
```

This is an **illustrative class without `main`**. The method does not need to cast the result to `String` or `Integer`. When you actually need to use a descriptor, check its concrete type and purpose rather than calling `toString()` and guessing its contents.

## 10. Common Mistakes

| Mistake | Consequence | Proper understanding / fix |
| --- | --- | --- |
| Assuming `describeConstable()` returns a printable string | Return type is usually an `Optional` holding a descriptor | Use `String.valueOf`/`toString` when the goal is text representation |
| Assuming `describeConstable()` parses a `String` into a number | `"0042".describeConstable()` still describes **the `String` `"0042"`** | Use `Integer.parseInt`/`Integer.valueOf` to parse numbers |
| Claiming every `Constable` always has a descriptor | Some instances can return `Optional.empty()` | Check `isPresent` or handle the empty branch |
| Calling `optional.get()` without checking state | May throw `NoSuchElementException` | Use `ifPresent`, `map`, or `orElseThrow` appropriately |
| Casting every `ConstantDesc` to `String` | `ClassDesc`, `EnumDesc`, and many others are not `String` | Respect the specific descriptor type or use the general interface |
| Thinking `final` makes any object `Constable` | `final` governs reassignment, not JVM constant describability | Check whether the type implements `Constable` and the instance yields a descriptor |
| Using `==` to compare two wrappers with the same number | May depend on identity/caching instead of value equality | Use `equals` for objects or unbox intentionally |
| Using `Integer.parseInt` on codes with leading zeros | Loses original formatting of the code | Keep as `String` when leading zeros carry meaning |
| Calling resolve on arbitrary descriptors assuming it always succeeds | Can fail due to class name, class loader, or access permissions | Control descriptor sources, use an appropriate `Lookup`, and handle errors |
| Using descriptor `toString` as a durable storage format | Not every `toString` is a serialization contract | Use official structural APIs and defined storage protocols |

### Exceptions and Practical Handling

- `NumberFormatException`: text cannot be parsed into a valid number, e.g. `Integer.parseInt("abc")`.
- `IllegalArgumentException`: can occur with a non-existent enum name in `valueOf`, or invalid descriptor inputs when constructing descriptions.
- `ReflectiveOperationException`: can occur during `resolveConstantDesc` when part of a description cannot be resolved under the lookup context.
- `NoSuchElementException`: can occur if extracting from an empty `Optional` without checking its state.

Do not blindly catch every exception and print `null`: each case reflects a **different API contract** and should have appropriate error reporting or handling.

## 11. Practice Exercises with Answers

**Exercise 1.** Given `String raw = "0009";`, predict the output:

```java
String raw = "0009";
System.out.println(raw.describeConstable().orElseThrow());
System.out.println(String.valueOf(Integer.parseInt(raw)));
```

**Answer:**

```text
0009
9
```

The first line describes the `String` verbatim; the second parses it into a number and converts back to text, dropping the leading zeros.

**Exercise 2.** Does `String.class.describeConstable()` return `Optional<String>` or `Optional<ClassDesc>`?

**Answer:** `Optional<ClassDesc>`. The descriptor describes **the `String` class type**, not a `String` instance containing text.

**Exercise 3.** Why can you not assume `someConstable.describeConstable().get()` always succeeds?

**Answer:** `Constable` permits `Optional.empty()` when an instance cannot produce a nominal descriptor. Handle the missing-descriptor case.

**Exercise 4.** A form input is `"24"` and you need to add 1 to it. Which API fits best?

```java
int age = Integer.parseInt("24");
int next = age + 1; // 25
```

Use `parseInt` because the requirement is converting text to a number, not describing a constant pool entry.

**Exercise 5.** Do `Integer.valueOf("17")` and `String.valueOf(17)` return the same type?

**Answer:** No. The first returns `Integer` (a boxed numeric value), while the second returns `String` (the text `"17"`).

**Exercise 6.** What value does `String.class.describeConstable().orElseThrow().descriptorString()` produce?

**Answer:** `Ljava/lang/String;`, which is a **JVM field type descriptor**; `String.class.getName()` gives the class name `java.lang.String`.

**Exercise 7.** When should you call `resolveConstantDesc(MethodHandles.lookup())`?

**Answer:** When you genuinely need to **resolve a nominal descriptor into a JVM value or entity** within an appropriate class-loader and access context. Do not use it as a substitute for `valueOf`, `parseInt`, or `toString`.

### Checklist

- [ ] I can explain `Constable`, `ConstantDesc`, and `describeConstable()`.
- [ ] I know `describeConstable()` returns `Optional` and sometimes has no descriptor.
- [ ] I know why `String` and `Integer` can serve as descriptors of themselves.
- [ ] I can distinguish `ClassDesc`, `EnumDesc`, and specialized descriptors.
- [ ] I know when `resolveConstantDesc` is needed and the role of `MethodHandles.Lookup`.
- [ ] I use `String.valueOf`, `Integer.valueOf`, and `parseInt` for the exact output type desired.
- [ ] I understand the difference between JVM constant descriptions, type conversions, and the `final` keyword.
- [ ] I do not use `describeConstable()` as a display or data-parsing method.

## Official Documentation

1. [Java SE 25 — Package `java.lang.constant`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/constant/package-summary.html): purpose, nominal descriptors, and the `ConstantDesc` system.
2. [Java SE 25 — Interface `Constable`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/constant/Constable.html): `describeConstable()` and `Optional.empty()` cases.
3. [Java SE 25 — Interface `ConstantDesc`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/constant/ConstantDesc.html): loadable constant descriptions and `resolveConstantDesc`.
4. [Java SE 25 — `String` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html): `describeConstable`, `valueOf`, and string conversions.
5. [Java SE 25 — `Integer` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Integer.html): `describeConstable`, `parseInt`, and `valueOf`.
6. [Java SE 25 — `ClassDesc` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/constant/ClassDesc.html): descriptor types, `descriptorString`, and resolution.
7. [JVM Specification 25, `4.4`](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-4.html#jvms-4.4): constant pool structure in class files.

**Conclusion:** `describeConstable()` returns a **nominal constant descriptor** if one can be created; it belongs to the JVM value-representation and linking model. `valueOf(...)`, `parseInt(...)`, and `toString()` serve **value conversion or representation**. Choose the API based on input type, output type, and actual purpose rather than just looking at the words "constant" or "value".
