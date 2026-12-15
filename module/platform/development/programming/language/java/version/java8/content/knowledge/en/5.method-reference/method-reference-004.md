# Unbound Instance Method References via Type Name in Java (`TypeName::instanceMethod`)

In Java, a **method reference** lets you use a method name as a concise shorthand for a lambda when an existing method matches the target functional interface. An important form is the **instance method reference via a type name**: `TypeName::instanceMethod` (also called an *unbound instance method reference*).

Unlike `someObject::method`, the form `String::length` **does not fix a `String` object when the method reference is created**. Instead, the object is supplied **when the functional interface is invoked**. When the selected method is an instance method, **the first parameter of the single abstract method (SAM)** acts as the *receiver*; subsequent SAM parameters become the actual arguments of the instance method.

Core example:

```java
Function<String, Integer> length = String::length;
int result = length.apply("Java"); // 4
```

The call `length.apply("Java")` is equivalent in meaning to `"Java".length()`. This syntax has existed since Java 8 and remains valid in modern Java.

> **Quick note:** For a zero-parameter instance method `T::m`, the functional interface needs a first parameter compatible with receiver `T`. For an instance method with `k` parameters, the functional interface typically needs **`k + 1` parameters**: one receiver and `k` arguments. This rule applies when resolution actually selects an instance method; the `TypeName::method` syntax can also reference a `static` method if the context fits.

## 1. Syntax Structure and Receiver Role

Consider class `String` with instance method `int length()`. When writing:

```java
Function<String, Integer> length = String::length;
```

The compiler examines the **target type** `Function<String,Integer>`, whose SAM is `Integer apply(String value)`, and sees that this `String` parameter can serve as the receiver for `String.length()`. Because `length()` returns `int`, Java can automatically box the result into `Integer` to match `Function`.

Semantically equivalent lambda form:

```java
Function<String, Integer> length = value -> value.length();
```

Both produce a callback taking **one `String`**, rather than creating a callback returning an integer immediately. The body only runs when `apply` is invoked.

### 1.1. General Formula

If an instance method has the illustrative form:

```java
R method(A arg1, B arg2)
```

This is only a **descriptive signature**, not a method you can place standalone in a Java file; `R`, `A`, and `B` are hypothetical types.

For an unbound method reference `T::method`, a compatible SAM has parameters in order:

```text
SAM:    (T receiver, A arg1, B arg2) -> R
Call:   receiver.method(arg1, arg2)
```

Therefore:

- An instance method **with no arguments** typically maps to `Function<T,R>` (or `ToIntFunction<T>` if the result is `int`).
- An instance method **with one argument** typically maps to `BiFunction<T,A,R>` or `BiPredicate<T,A>` if returning `boolean`.
- An instance method **with two arguments** requires a functional interface with three compatible parameters; `java.util.function` does not include a general `TriFunction`.
- If the instance method **returns `void`**, the SAM can be chosen from types like `Consumer<T>` (no arguments beyond receiver) or `BiConsumer<T,A>` (one argument beyond receiver).

Choosing an interface must be based on **actual parameter types and counts**, rather than counting only the arguments inside the instance method's parentheses and forgetting the receiver.

### 1.2. Distinguishing Three Common Forms

| Syntax | Where does the receiver object come from? | Example with target type |
| --- | --- | --- |
| `TypeName::instanceMethod` | First parameter of SAM at invocation time | `Function<String,Integer> f = String::length` |
| `expression::instanceMethod` | Value of `expression` determined when creating the reference | `Supplier<Integer> f = text::length` |
| `TypeName::staticMethod` | No receiver instance; SAM supplies static method arguments | `Function<String,Integer> f = Integer::parseInt` |

These forms all use `::` yet operate via different mechanisms. This lesson focuses specifically on the **first case**, avoiding conflating it with static method references.

## 2. Basic Examples: The Receiver Appears at Invocation Time

### 2.1. No Arguments Beyond Receiver: `String::trim`

```java
Function<String, String> trim = String::trim;

System.out.println(trim.apply("  Java  "));   // Java
System.out.println(trim.apply("  Lambda "));  // Lambda
```

This illustrative snippet requires `import java.util.function.Function;`. On each call to `apply`, the passed string becomes the receiver for `trim()`. Thus, **the exact same** `trim` variable can be used with different strings.

Equivalent lambda:

```java
Function<String, String> trim = text -> text.trim();
```

API note: `String.trim()` is still supported, though it uses historical whitespace rules for characters at or below U+0020. When you want to remove whitespace as defined by `Character.isWhitespace`, consider `String.strip()` (Java 11+) depending on business requirements. The corresponding unbound form is `String::strip` with `Function<String,String>`. Do not equate `trim` and `strip` across all Unicode data.

### 2.2. One Argument Beyond Receiver: `String::startsWith`

`String.startsWith(String prefix)` is an instance method taking one `String` and returning `boolean`. The unbound reference requires **two arguments in the SAM**:

```java
BiPredicate<String, String> startsWith = String::startsWith;

boolean ok = startsWith.test("Java Lambda", "Java"); // true
```

Equivalent:

```java
BiPredicate<String, String> startsWith =
        (text, prefix) -> text.startsWith(prefix);
```

Breakdown: the first parameter `"Java Lambda"` is the receiver; the second parameter `"Java"` is the prefix passed to `startsWith(prefix)`. `BiPredicate` has SAM `boolean test(T first, U second)`, so the primitive `boolean` return type matches.

### 2.3. One Argument Beyond Receiver, Different Result Type: `String::substring`

`String.substring(int beginIndex)` takes a start index and returns a `String`:

```java
BiFunction<String, Integer, String> suffix = String::substring;

String value = suffix.apply("lambda", 2); // mbda
```

Equivalent:

```java
BiFunction<String, Integer, String> suffix =
        (text, beginIndex) -> text.substring(beginIndex);
```

Here `Integer` in `BiFunction` is unboxed to `int` for `substring(int)`. If the index is invalid, `StringIndexOutOfBoundsException` may be thrown when `apply` is called.

You cannot simply assign `String::substring` to `Function<String,String>` expecting the compiler to invent a start index; `String.substring` has no zero-argument version. If you always want to slice from index 2, a lambda `text -> text.substring(2)` expresses that intent better.

### 2.4. Two Objects of the Same Type: `String::compareToIgnoreCase`

`String.compareToIgnoreCase(String anotherString)` returns an `int` per the API's comparison rules. It can be assigned to `Comparator<String>` because SAM `compare(a,b)` takes two strings:

```java
Comparator<String> ignoreCase = String::compareToIgnoreCase;

int result = ignoreCase.compare("java", "JAVA"); // 0
```

Equivalent to `(a,b) -> a.compareToIgnoreCase(b)`. `a` serves as the receiver, and `b` is the passed parameter. For simple case-insensitive comparison, `String.CASE_INSENSITIVE_ORDER` is also a built-in comparator; choose the tool that is readable and matches your application's sorting contract.

Do not assume string comparisons of this kind satisfy every natural-language sorting or specific collation requirement. When linguistic rules are needed, design and verify an appropriate locale policy.

## 3. Interfaces and Collections Can Also Provide Unbound Method References

The type name in `TypeName::instanceMethod` does not have to be a concrete class. It can be an **interface** declaring an instance method.

### 3.1. `List::size`

`List` declares `int size()`. You can write:

```java
ToIntFunction<List<String>> count = List::size;

int n = count.applyAsInt(Arrays.asList("a", "b", "c")); // 3
```

This snippet requires importing `List`, `Arrays`, and `ToIntFunction`. `List::size` takes the passed `List<String>` as receiver. `ToIntFunction<T>` has SAM `int applyAsInt(T value)`, avoiding boxing the result to `Integer` compared to `Function<List<String>, Integer>`.

Using `List` on the left of `::` allows the callback to work with any `List` implementation meeting this contract. There is no need to know whether the concrete receiver is `ArrayList` or another implementation.

### 3.2. `CharSequence::length`

`CharSequence` is an interface with instance method `int length()`. You can use:

```java
ToIntFunction<CharSequence> length = CharSequence::length;

int n = length.applyAsInt(new StringBuilder("abcd")); // 4
```

This is an important example: **the receiver does not have to match a single concrete class mentioned in a narrow type**; it only needs to be an object compatible with the interface type whose method is referenced. `StringBuilder` implements `CharSequence`, so it works normally.

### 3.3. `StringBuilder::append`: Mutated Receiver

`StringBuilder.append(String value)` returns `StringBuilder`, while also mutating the receiver object's contents. For example:

```java
BiConsumer<StringBuilder, String> append = StringBuilder::append;

StringBuilder builder = new StringBuilder("A");
append.accept(builder, "B");
// builder.toString() is "AB".
```

`BiConsumer.accept` has a `void` result; in this case the return value of `append` is ignored, while the side effect on `builder` still occurs. **A method reference does not turn a side-effectful method into a pure function**, does not automatically copy the receiver, and does not automatically synchronize it for thread-safe use.

Note that `StringBuilder` has many `append` overloads; the compiler selects a compatible method based on the SAM `(StringBuilder, String) -> void`. In other cases, overloads can make code hard to read or ambiguous, so an explicit lambda is sometimes easier to maintain.

## 4. Mapping Diagram Between SAM and Instance Method

To avoid mixing up order, write out the two signatures:

```text
Instance method:  R T.method(A value)
Compatible SAM:   R apply(T receiver, A value)

Calling SAM:
  callback.apply(object, arg)

Effective equivalent:
  object.method(arg)
```

Quick comparison:

| Method reference | Valid target interface | Receiver | Method arguments | Result |
| --- | --- | --- | --- | --- |
| `String::length` | `Function<String,Integer>` | `String` param 1 | None | `Integer` (boxed from `int`) |
| `String::isEmpty` | `Predicate<String>` | `String` param 1 | None | `boolean` |
| `String::trim` | `UnaryOperator<String>` | `String` param 1 | None | `String` |
| `String::startsWith` | `BiPredicate<String,String>` | `String` param 1 | Prefix param 2 | `boolean` |
| `String::substring` | `BiFunction<String,Integer,String>` | `String` param 1 | Index param 2 | `String` |
| `List::size` | `ToIntFunction<List<String>>` | `List<String>` param 1 | None | `int` |
| `String::compareToIgnoreCase` | `Comparator<String>` | `String` param 1 | String param 2 | `int` |

An instance method can sometimes fit a `void`-returning SAM even when the actual method returns a value, **if the result is discarded** and context permits, like `StringBuilder::append` with `BiConsumer`. This does not apply mechanically to every data type or overload.

## 5. Unbound Differs from Bound Reference in Receiver Binding Time

Consider two callbacks:

```java
String text = "Java";

Supplier<Integer> bound = text::length;
Function<String, Integer> unbound = String::length;

int a = bound.get();          // 4
int b = unbound.apply("ABC"); // 3
```

**Bound reference `text::length`:**

- The receiver is the object `text` references **at callback creation time**.
- SAM `Supplier.get()` requires no receiver parameter.
- Subsequent calls continue using the retained receiver; for mutable objects, the object's contents may change, yet it remains the same retained object.

**Unbound reference `String::length`:**

- Does not fix a specific string inside the callback.
- SAM `Function.apply(String text)` provides the receiver **on every invocation**.
- One callback can be used with many different strings.

### 5.1. Comparing Null Scenarios

An important difference is **when an error occurs if the receiver is null**.

```java
Function<String, Integer> unbound = String::length;

try {
    unbound.apply(null); // Null receiver at invocation time.
} catch (NullPointerException ex) {
    System.out.println("NPE on invocation");
}
```

With a bound reference:

```java
String missing = null;

// Evaluating this method reference expression itself throws NPE.
// Supplier<Integer> invalid = missing::length;
```

**A bound method reference checks the receiver expression immediately when creating the reference.** Meanwhile, `TypeName::instanceMethod` has no receiver expression to check at creation time; a null receiver is detected when the callback attempts to invoke the instance method. Neither provides automatic null handling.

Do not confuse this with `Function<String,String> f = s -> s == null ? "" : s.trim();`: that lambda contains null-handling logic explicitly written by the programmer, not a built-in feature of method references.

## 6. The Target Type Determines Whether It Compiles

A method reference is a **poly expression**: it requires a context defining the target functional interface, such as an assignment or method parameter. `String::length` on its own does not carry a single callback type.

Valid examples:

```java
Function<String, Integer> length = String::length;
ToIntFunction<String> primitiveLength = String::length;
Predicate<String> empty = String::isEmpty;
BiPredicate<String, String> startsWith = String::startsWith;
```

The same instance method can match different SAMs if return types/boxing are compatible.

### 6.1. Missing Receiver Parameter Error

```java
// DOES NOT COMPILE:
// Supplier<Integer> invalid = String::length;
```

`Supplier.get()` takes no parameters, yet the instance reference `String::length` needs a receiver. The fix is to use `Function<String,Integer>` to supply the receiver, or pre-bind a receiver with `someText::length` if you already have a concrete object.

### 6.2. Missing Actual Method Parameter Error

```java
// DOES NOT COMPILE:
// Function<String, Boolean> invalid = String::startsWith;
```

`startsWith(prefix)` needs a receiver and a prefix, whereas `Function.apply` has only one parameter. Fix:

```java
BiPredicate<String, String> check = String::startsWith;
```

Or if you want to check a fixed prefix:

```java
Predicate<String> startsWithJava =
        text -> text.startsWith("Java");
```

A lambda lets you bind a constant argument; an unbound method reference does not automatically supply the `"Java"` constant.

### 6.3. Incompatible Return Type Error

```java
// DOES NOT COMPILE:
// Function<String, String> invalid = String::length;
```

`String.length()` returns `int`; Java can box it to `Integer`, yet **does not automatically convert `int` to `String`**. If you want a numeric string:

```java
Function<String, String> sizeText =
        text -> Integer.toString(text.length());
```

Do not pick a target type purely from the method name while forgetting to verify the output and the conversions Java actually permits.

### 6.4. Type Inference Error with `var`

`var` for local variables has existed since Java 10, yet it does not provide an explicit target type for a bare method reference:

```java
// DOES NOT COMPILE:
// var length = String::length;
```

Correct form:

```java
Function<String, Integer> length = String::length;
```

Do not confuse this with `(var x) -> ...` syntax for lambda parameters introduced in Java 11; the two belong to different concepts and do not remove the target-type requirement for method references.

## 7. Overloads: The Compiler Selects a Signature Based on Target Type

When a method name has multiple overloads, the compiler uses the target SAM's parameters and result to pick the matching method.

For example, `String.substring` has at least two forms:

```java
String substring(int beginIndex)
String substring(int beginIndex, int endIndex)
```

Because `BiFunction<String,Integer,String>` has **two SAM parameters** (receiver + one argument), the matching form is `substring(int)`:

```java
BiFunction<String, Integer, String> suffix = String::substring;
String result = suffix.apply("Lambda", 2); // mbda
```

If you want to use the **two-argument** overload `substring(int,int)`, you need a SAM accepting **three parameters**. The JDK has no general `TriFunction<T,U,V,R>`, though you can define a meaningful interface or provide a lambda pre-binding one index if business logic allows.

Example interface with all three parameters:

```java
@FunctionalInterface
interface SubstringRange {
    String take(String receiver, int begin, int end);
}

SubstringRange slice = String::substring;
String text = slice.take("Lambda", 1, 4); // amb
```

This is an **illustrative snippet placed in a valid class/context**; the interface and call are shown separately and are not a self-compiling program if two top-level items are pasted together without an enclosing class.

### 7.1. Not Every `TypeName::method` Is Unbound

The `TypeName::method` expression is used in Java for both `static` methods and instance methods. For example:

```java
Function<String, Integer> parse = Integer::parseInt;
Function<String, Integer> size = String::length;
```

- `Integer::parseInt` references the `static` method `parseInt(String)`: the SAM argument is the static method's parameter, **with no receiver**.
- `String::length` references the instance method `length()`: the SAM argument is the receiver.

In types that have both static and instance overloads with the same name, resolution can be intricate or ambiguous. The Java Language Specification (§15.13) describes how to resolve `ReferenceType::method` based on SAM parameter count, including matching a static method with `n` parameters or an instance method with `n - 1` arguments besides the receiver. **Do not apply a mechanical rule of "whenever you see `Type::m`, add a receiver" if the selected method is static.**

If overloads are hard to read, pick a more specific method or write an explicit lambda so the compiler and teammates clearly see the receiver and arguments.

## 8. Polymorphism: Method References Do Not Lock the Runtime Implementation

An unbound method reference can target a method declared on an **interface or superclass**, yet the instance implementation invoked follows Java's dispatch rules.

Example:

```java
interface Label {
    String label();
}

class SimpleLabel implements Label {
    @Override
    public String label() {
        return "simple";
    }
}

class LoudLabel implements Label {
    @Override
    public String label() {
        return "LOUD";
    }
}

Function<Label, String> labeler = Label::label;

String a = labeler.apply(new SimpleLabel()); // simple
String b = labeler.apply(new LoudLabel());   // LOUD
```

These illustrative declarations require importing `Function` and placing them in a valid Java context, such as a class with an executable method. `Label::label` has a receiver of type `Label` in the SAM, yet when invoked with `SimpleLabel` or `LoudLabel`, Java executes the concrete object's implementation.

This is ordinary polymorphism, not the method reference copying a method or always invoking an interface implementation. When overloaded, **signature** selection happens based on static types and compiler rules; runtime dispatch of an overridden instance method happens at runtime according to Java rules.

## 9. Complete Java Program: Verifying All Key Cases

Create **`UnboundMethodReferenceDemo.java`**. The program uses Java 8-compatible syntax/APIs, runs on JDK 17+, and preserves compatibility with Java 8 without external library dependencies.

```java
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.function.BiConsumer;
import java.util.function.BiFunction;
import java.util.function.BiPredicate;
import java.util.function.Function;
import java.util.function.Predicate;
import java.util.function.Supplier;
import java.util.function.ToIntFunction;

public class UnboundMethodReferenceDemo {

    interface Label {
        String label();
    }

    static class SimpleLabel implements Label {
        @Override
        public String label() {
            return "simple";
        }
    }

    static class LoudLabel implements Label {
        @Override
        public String label() {
            return "LOUD";
        }
    }

    public static void main(String[] args) {
        Function<String, Integer> length = String::length;
        Function<String, String> trim = String::trim;
        Predicate<String> empty = String::isEmpty;

        System.out.println("length: " + length.apply("Java"));
        System.out.println("trim: " + trim.apply("  Lambda  "));
        System.out.println("empty: " + empty.test(""));

        BiPredicate<String, String> starts = String::startsWith;
        System.out.println("startsWith: "
                + starts.test("Java Lambda", "Java"));

        BiFunction<String, Integer, String> suffix =
                String::substring;
        System.out.println("substring: "
                + suffix.apply("lambda", 2));

        Comparator<String> ignoreCase =
                String::compareToIgnoreCase;
        System.out.println("compare: "
                + ignoreCase.compare("java", "JAVA"));

        ToIntFunction<List<String>> listSize = List::size;
        System.out.println("listSize: "
                + listSize.applyAsInt(
                        Arrays.asList("a", "b", "c")));

        BiConsumer<StringBuilder, String> append =
                StringBuilder::append;
        StringBuilder builder = new StringBuilder("A");
        append.accept(builder, "B");
        System.out.println("append: " + builder);

        Function<Label, String> getLabel = Label::label;
        System.out.println("simple: "
                + getLabel.apply(new SimpleLabel()));
        System.out.println("loud: "
                + getLabel.apply(new LoudLabel()));

        String fixedText = "Hello";
        Supplier<Integer> bound = fixedText::length;
        System.out.println("bound: " + bound.get());
        System.out.println("unbound: " + length.apply("ABC"));

        try {
            length.apply(null);
        } catch (NullPointerException ex) {
            System.out.println("null receiver: NPE");
        }
    }
}
```

Compile and run:

```bash
javac UnboundMethodReferenceDemo.java
java UnboundMethodReferenceDemo
```

**Exact program stdout:**

```text
length: 4
trim: Lambda
empty: true
startsWith: true
substring: mbda
compare: 0
listSize: 3
append: AB
simple: simple
loud: LOUD
bound: 5
unbound: 3
null receiver: NPE
```

**Step-by-step explanation:**

1. `String::length` takes `"Java"` as its receiver and returns 4. `String::trim` strips outer whitespace from `"  Lambda  "`, while `String::isEmpty` returns `true` for the empty string.
2. `String::startsWith` uses receiver `"Java Lambda"` and prefix `"Java"`; `String::substring` uses receiver `"lambda"` and index 2, yielding `"mbda"`.
3. `String::compareToIgnoreCase` returns 0 for `"java"` and `"JAVA"`.
4. `List::size` is applied to a three-element list, yielding 3. `StringBuilder::append` mutates its receiver from `"A"` to `"AB"`.
5. `Label::label` invokes the proper implementation for each object: `simple` or `LOUD`.
6. `fixedText::length` has a pre-bound receiver, so `Supplier.get()` returns 5; unbound `String::length` accepts a new receiver `"ABC"` in `Function.apply`, returning 3.
7. `length.apply(null)` throws `NullPointerException` while invoking the instance method; the `catch` block prints a deterministic line without relying on JDK-version-dependent exception messages.

None of the code performs I/O or external connections, so the stdout above is stable for the fixed inputs.

## 10. Using Unbound References with Streams and Collections

The `TypeName::instanceMethod` form is especially useful when operating on each element of a collection. For example:

```java
List<String> source = Arrays.asList("Java", "Lambda", "API");

List<Integer> lengths = source.stream()
        .map(String::length)
        .collect(Collectors.toList());
```

Assume `List`, `Arrays`, and `Collectors` are imported. Stream `map` expects `Function<? super String, ? extends Integer>`. For each element, `String::length` takes **that element itself as its receiver**. `lengths` holds `[4, 6, 3]`.

An example without assigning `Function` to a variable:

```java
List<String> nonEmpty = source.stream()
        .filter(((Predicate<String>) String::isEmpty).negate())
        .collect(Collectors.toList());
```

Here `String::isEmpty` is an unbound method reference compatible with `Predicate<String>`. Casting solely to call `negate()` directly on the callback can be written more readably as:

```java
Predicate<String> empty = String::isEmpty;
List<String> nonEmpty = source.stream()
        .filter(empty.negate())
        .collect(Collectors.toList());
```

`filter` accepts a predicate, so when filtering for "non-empty," you can write `s -> !s.isEmpty()` instead of casting if used only once.

### 10.1. Method References Do Not Change Stream Semantics

Intermediate operations like `map` and `filter` are typically lazy. `String::length` does not execute on elements simply when you configure `map(String::length)`; it is called when the pipeline executes, usually triggered by a terminal operation such as `collect`.

In parallel Streams or pipelines with side effects, Stream rules on ordering and synchronization still must be respected. An unbound reference only defines **how to call a method on a receiver**; it does not provide thread safety on its own.

## 11. Checked Exceptions and SAM Contracts

A method reference does not bypass checked exception checking. Suppose you have a class with an instance method declaring:

```java
import java.io.IOException;

class FileLoader {
    String load() throws IOException {
        throw new IOException("Example I/O error");
    }
}
```

This is a standalone illustrative class regarding signatures, not required to be run to understand the rule.

A custom interface can allow checked exceptions:

```java
@FunctionalInterface
interface IOOperation<T, R> {
    R run(T receiver) throws IOException;
}
```

The following reference is valid if the types are placed in an appropriate access context:

```java
IOOperation<FileLoader, String> operation = FileLoader::load;
```

However, `Function<FileLoader,String>` **does not have `throws IOException` on `apply`**, so the following line **will not compile**:

```java
// DOES NOT COMPILE:
// Function<FileLoader, String> wrong = FileLoader::load;
```

The reason is checked exception checking on the target SAM; referencing via a type name does not alter the `throws` contract. If an API requires `Function`, you need a lambda that handles the exception or an adapter converting the error meaningfully while preserving the cause (such as `UncheckedIOException` for `IOException`), rather than treating method references as a way to "evade" the compiler.

## 12. Common Design Mistakes and Misconceptions

| Misconception / error | Why it is wrong | Fix |
| --- | --- | --- |
| `String::length` calls a static method | `length()` is an instance method; the receiver comes from the SAM | Think of it as equivalent to `s -> s.length()` |
| `Supplier<Integer> f = String::length` | The SAM has no receiver parameter | Use `Function<String,Integer>` or an instance `text::length` |
| `Function<String,Boolean> f = String::startsWith` | Missing prefix after the receiver | Use `BiPredicate<String,String>` or a lambda binding the prefix |
| `Function<String,String> f = String::length` | Incompatible return type | Choose `Function<String,Integer>` or explicitly convert number to string |
| Thinking `Type::method` always adds a receiver | If the selected method is static, there is no receiver | Check the signature and SAM context |
| Thinking a method reference runs immediately at declaration | It creates a callback, not an immediate method call | The method runs only when the SAM is executed |
| Thinking `String::length` fixes a specific string | An unbound reference binds no pre-existing object | Pass a new receiver on every `apply` call |
| Passing null as receiver expecting automatic handling | Instance invocation on null throws `NPE` | Define a clear null policy or use a lambda with a check |
| Forgetting method overloads | The compiler must select a SAM-compatible signature | Specify the target type clearly; use a lambda when needed |
| Overlooking side effects | An instance method can mutate receiver state | Control state, concurrency, and contracts |
| Using a method reference with an incompatible checked exception | Method references obey the SAM's `throws` clause | Catch errors or design a callback with a matching contract |
| Trying `var f = String::length` | A bare method reference lacks a target type for inference | Declare an explicit functional interface |

### Why Is a Lambda Sometimes Better Than a Method Reference?

A method reference is not an end in itself. If a callback needs **input validation**, **binding a fixed value**, **further transforming the result**, **catching exceptions**, or simply making clear which parameter is the receiver, a lambda is often easier to read:

```java
Predicate<String> startsWithJava =
        text -> text != null && text.startsWith("Java");
```

`String::startsWith` cannot fully replace this lambda because the predicate takes only one parameter and needs both a null check and a fixed prefix.

Use `TypeName::instanceMethod` when it reflects a direct, clear instance call that is fully compatible with the target functional interface.

## 13. Checklist Before Applying

1. Is the method after `::` **actually an instance method** in the selected overload?
2. Does the SAM type have a **first parameter** compatible to serve as the receiver?
3. Do the remaining SAM parameters match the count, order, and types of the instance method's arguments?
4. Is the return type compatible with the SAM, including boxing/unboxing or discarding the result for a `void` SAM?
5. Could the receiver be `null`, and where should the error be handled?
6. Does the method have overloads or generics that make target method selection hard to understand?
7. Can the callback throw a checked exception that the SAM does not permit?
8. Are there side effects or mutable data to consider when running concurrently?
9. If used with Streams, do you understand lazy evaluation and invocation timing?
10. If an explicit lambda makes the intent easier to read, should you choose a lambda over a method reference?

**Conclusion:** `TypeName::instanceMethod` is a concise syntax for a callback whose **receiver is supplied at invocation time**, typically as the first parameter of the SAM. It differs from `object::instanceMethod` (pre-bound receiver) and `TypeName::staticMethod` (no receiver). This form remains widely used with `Function`, `Predicate`, `BiFunction`, `BiPredicate`, `Comparator`, primitive interfaces, and Streams on modern JDKs.

## References

- Java Language Specification, **§15.13 — Method Reference Expressions** (Java SE 25): https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.13
- Java Language Specification, **§15.13.3 — Run-Time Evaluation of Method References**: https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.13.3
- Java SE API, **`java.util.function`**: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/package-summary.html
- Java SE API, **`java.lang.String`**: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html