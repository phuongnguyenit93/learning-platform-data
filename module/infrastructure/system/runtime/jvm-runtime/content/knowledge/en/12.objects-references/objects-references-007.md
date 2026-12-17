# String Pool, intern(), and Distinguishing It from the Class-File Constant Pool

## Lesson Objectives

Java frequently uses string literals such as `"hello"`, configuration names, keys, and messages. When the same string content appears in multiple places, the JVM can share a canonicalized `String` object. This mechanism is called **string interning**, and canonical objects are managed in the string intern pool.

The string pool is often confused with the class file's `constant_pool`. The two concepts are related yet distinct: each class file has its own constant table; the runtime constant pool is a runtime structure built from that table; and the intern pool is what provides a shared canonical `String` representation across the JVM. Distinguishing them helps you understand `ldc`, `String.intern()`, `==` comparisons, and string sharing across classes or class loaders.

After this lesson, you will be able to:

- Explain how string literals and string-valued constant expressions are interned.
- Distinguish the class-file constant pool, runtime constant pool, and string intern pool.
- Read `CONSTANT_String_info` and `ldc` instructions in `javap` output.
- Predict when two `String` variables may reference the same object.
- Use `String.intern()` and understand why its return value must be used.
- Distinguish content comparison via `equals()` from identity comparison via `==`.
- Recognize the costs and risks of interning high-cardinality strings.

## 1. What problem does the string pool solve?

`String` is an immutable type: once created, the object's content cannot change. Immutability allows a single string object to be safely referenced from many places. For repeated values such as status names, type codes, keywords, or literals in a program, the JVM can use one canonical object instead of creating a separate copy for every occurrence of the literal.

Example:

```java
String first = "jvm-runtime";
String second = "jvm-runtime";

System.out.println(first == second);       // true
System.out.println(first.equals(second));  // true
```

The two variables above reference the same canonical string object. This is guaranteed behavior in Java for string literals with identical content within the same JVM.

The string pool does not automatically turn every `String` object into a single shared object. You can still create multiple objects with equal content:

```java
String literal = "jvm-runtime";
String separate = new String("jvm-runtime");

System.out.println(literal == separate);       // false
System.out.println(literal.equals(separate));  // true
```

`literal` points to the canonical string used for the literal. `new String(...)` creates a new `String` object with the same content as the literal yet a different identity. This is why `==` should not be used to check whether two strings have the same content.

## 2. Three concepts to distinguish

### 2.1. Constant pool in a class file

Every class file has a binary structure called the **constant pool**. It contains constants and symbolic references needed by the class, such as:

- Numeric integer, floating-point, `long`, and `double` constants.
- Class names, field names, and method names.
- Field references, method references, and interface method references.
- Type names and descriptors.
- Strings represented by `CONSTANT_String_info` referencing a `CONSTANT_Utf8_info`.

The constant pool belongs to each individual class file. Two different class files can have identical string entries in their respective constant pools. Those entries are not two independent Java `String` objects directly embedded in the file; they are descriptive data for the JVM to process when loading and using the class.

In a class file, `CONSTANT_Utf8_info` stores byte sequences in the class file's Modified UTF-8 format. `CONSTANT_String_info` references a UTF-8 entry holding the string's content. When bytecode uses a string constant, the JVM resolves the constant pool entry to the corresponding `String` value.

### 2.2. Runtime constant pool

When the JVM creates the runtime representation of a class, it has a corresponding **runtime constant pool**. This structure is constructed from the constant pool in the class file and also participates in storing symbolic references, resolution results, and runtime data per the JVM specification.

The runtime constant pool is tied to a runtime class. It is not a global table holding every string from every class. One class may have multiple constant pool entries, yet equal string entries can still resolve to the same interned `String` object.

### 2.3. String intern pool

The **string intern pool** is the pool of canonical strings used by `String.intern()` and Java's string literal rules. Under the Java contract, string literals and string-valued constant expressions are interned; `String.intern()` returns the canonical representation of the string's content.

In HotSpot, this pool is implemented using a JVM-wide string lookup table commonly called `StringTable`. This is a HotSpot implementation detail; do not confuse this internal structure's name with the class file's `constant_pool`.

```mermaid
flowchart TD
    A["Class A.class"] --> B["Constant pool of A"]
    C["Class B.class"] --> D["Constant pool of B"]
    B --> E["Runtime constant pool of A"]
    D --> F["Runtime constant pool of B"]
    E --> G["String literal / intern request"]
    F --> G
    G --> H["JVM string intern pool"]
    H --> I["One canonical String"]
    I --> J["A and B can reference this same object"]
```

| Concept | Scope | Main contents |
|---|---|---|
| Class-file constant pool | Per class file | Constants and symbolic references encoded in the file |
| Runtime constant pool | Per runtime class | Constant pool data after class loading, including references and resolution info |
| String intern pool | JVM-wide per intern contract | Canonical representations for interned `String` contents |
| HotSpot `StringTable` | HotSpot implementation detail | Lookup structure for interned strings |

Key takeaway: a string literal can be referenced from the runtime constant pools of many classes, yet those references can point to the same canonical `String`. The constant pool is class data; the intern pool handles canonicalizing string objects.

## 3. How are string literals interned?

The JLS specifies that string literals and constant expressions of type `String` are interned. Consequently, literals with the same character sequence will reference the same `String` object within the same JVM.

Example:

```java
String a = "java";
String b = "java";
String c = "ja" + "va";

System.out.println(a == b); // true
System.out.println(a == c); // true
```

`"ja" + "va"` is a compile-time constant expression because both operands are constant expressions of type `String`. The compiler can fold the result into the literal `"java"`; the resulting string constant is interned.

### 3.1. Compile-time constant expressions

A `final String` variable initialized with a constant expression can be used in a constant expression:

```java
final String prefix = "ja";
String result = prefix + "va";

System.out.println(result == "java"); // true
```

In this example, `prefix` is a constant variable under Java language rules, so the concatenation can be evaluated at compile time.

Conversely, `final` by itself does not guarantee a variable is a compile-time constant:

```java
final String prefix = readPrefixFromConfiguration();
String result = prefix + "va";
```

The value of `prefix` is determined only at runtime. This concatenation is not a string-valued constant expression; under Java semantics, runtime concatenation creates a new `String` object and does not automatically intern it merely because its content matches a literal. If a canonical reference is needed, call `intern()` and use the returned reference.

### 3.2. Strings created at runtime

Example:

```java
String suffix = args.length == 0 ? "va" : args[0];
String runtimeValue = "ja" + suffix;
String canonical = runtimeValue.intern();

System.out.println(runtimeValue.equals("java"));
System.out.println(canonical == "java");
```

If `suffix` has the value `"va"`, `runtimeValue` has the content `"java"`. `intern()` returns the canonical reference for that content. If the pool already contains an equal string, it returns the existing object; otherwise, the current object can become canonical.

Do not rely on the identity of strings created via runtime concatenation. Use `equals()` to compare content, or use the result of `intern()` if canonical identity is genuinely needed.

## 4. How does String.intern() work?

The method:

```java
public native String intern();
```

returns the canonical representation of the string's content. It can be understood in two cases:

1. If the intern pool already contains a `String` equal to the current string by `String.equals()`, `intern()` returns the reference to that existing canonical string.
2. If the pool does not yet contain a string with that content, the current string is added to the pool as the canonical representation and that reference is returned.

Example:

```java
String literal = "runtime";
String created = new String("run" + "time");

String canonical = created.intern();

System.out.println(created == literal);     // false
System.out.println(canonical == literal);   // true
System.out.println(created.equals(literal)); // true
```

Here `created` is a separate object. Because the literal `"runtime"` is already interned, `created.intern()` returns the canonical object referenced by `literal`.

### 4.1. You must use the return value of intern()

`intern()` does not change the identity of the variable on which the method is called. It does not "turn" the current object into another object, nor does it update variables referencing that object.

```java
String value = new String("cache-key");
value.intern();

System.out.println(value == "cache-key"); // false
```

The call above discards the returned canonical reference. The right way if you need to keep the canonical reference:

```java
String value = new String("cache-key");
value = value.intern();

System.out.println(value == "cache-key"); // true
```

Or keep two separate variables to see the difference:

```java
String original = new String("cache-key");
String canonical = original.intern();

System.out.println(original == canonical); // false if the literal already existed
```

### 4.2. intern() compares content, not Unicode normalization

Canonicalization uses `String` equality rules, meaning the same sequence of UTF-16 code units by content. `intern()` does not perform Unicode normalization.

For example, the character `é` can be represented by a precomposed code point or by `e` plus a combining accent. Two strings may look identical yet have different code unit sequences, so `equals()` can return `false` and `intern()` will not unify them either. If business logic requires Unicode normalization, normalize explicitly using `java.text.Normalizer` before comparing or interning.

## 5. Comparing `==` and `equals()`

The two operators/methods answer different questions:

| Comparison | Meaning | When to use? |
|---|---|---|
| `a == b` | Do two references point to the same object? | Checking identity when that is genuinely the requirement |
| `a.equals(b)` | Do two strings have the same content? | Comparing string values in business logic |
| `a.intern() == b.intern()` | Do two strings have the same canonical reference? | When the system deliberately uses interning and needs canonical identity |

Example:

```java
String a = new String("order");
String b = new String("order");

System.out.println(a == b);       // false
System.out.println(a.equals(b));  // true
```

In regular applications, use `equals()` to compare content. Avoid writing:

```java
if (status == "READY") {
    // Do not use identity to compare content.
}
```

Instead write:

```java
if ("READY".equals(status)) {
    // Compares content, while remaining safe if status is null.
}
```

The pattern `"READY".equals(status)` does not throw `NullPointerException` when `status` is `null`. `String.equals()` checks content and does not require either string to be interned.

## 6. The constant pool and the ldc instruction in bytecode

When bytecode needs a string constant, the compiler typically emits an `ldc` instruction or appropriate variant to push the constant pool entry onto the operand stack.

Example:

```java
public class StringConstants {
    static String first() {
        return "jvm";
    }

    static String second() {
        return "j" + "vm";
    }
}
```

Compile and inspect bytecode:

```bash
javac StringConstants.java
javap -c -v StringConstants
```

In the output, you may see a constant pool section with entries such as:

```text
#7 = String             #8    // jvm
#8 = Utf8               jvm
```

Actual names and indices depend on the compiler. The `String` entry references the `Utf8` entry storing the content. In the bytecode section, the method may contain:

```text
ldc           #7    // String jvm
areturn
```

`ldc` does not mean every execution of the instruction creates a new `String` object. Once the string constant is resolved, the JVM provides the canonical `String` representation per string literal rules. Repeated executions of the same instruction and other classes with equal literals can receive the same canonical reference.

### 6.1. Each class file has its own constant pool

Consider two classes:

```java
class A {
    static String value() {
        return "shared";
    }
}

class B {
    static String value() {
        return "shared";
    }
}
```

`A.class` and `B.class` have separate constant pools. Both can contain a `"shared"` string entry. When the JVM resolves the literal, both classes can still receive the same canonical `String` object from the intern pool. A single global constant pool is not required to achieve this behavior.

### 6.2. Using javap to distinguish literals from runtime concatenation

To see both cases in the same file, use the following class version:

```java
public class StringConstants {
    static String literalConcat() {
        return "j" + "vm";
    }

    static String runtimeConcat(String suffix) {
        return "j" + suffix;
    }
}
```

For `literalConcat()`, the compiler typically folds the string into one constant pool entry and uses `ldc`. For `runtimeConcat(String)`, bytecode must perform concatenation at runtime. Depending on the Java version, the compiler may use `StringBuilder` or `invokedynamic` with the JDK's concat mechanism. Regardless of implementation, `runtimeConcat` is not a string-valued constant expression.

## 7. Where does the string pool live in memory?

The Java specification defines interning behavior without mandating a specific physical structure. In HotSpot, the string intern table is implemented by `StringTable`, while `String` objects are stored on the Java heap.

Important historical milestones:

- In older HotSpot releases prior to JDK 7, interned strings were stored in PermGen.
- Starting in HotSpot JDK 7, interned strings were moved to the Java heap.
- JDK 8 removed PermGen and introduced Metaspace for class metadata; String objects remain objects on the heap.

Therefore, you should not say the modern string pool lives in Metaspace. `StringTable` is HotSpot's lookup structure; the `String` objects it references live on the heap.

### 7.1. Do interned strings live forever?

You should not assume every string ever interned survives until the JVM exits. In modern HotSpot, StringTable uses weak reference mechanisms so interned strings that are no longer strongly reachable can be collected by appropriate GCs. Stale entries can be cleaned from the table.

However, a literal referenced by the runtime constant pool of a live class still has a strong reference path from that class. Thus, a literal used by a live class remains reachable. When an object that is no longer reachable gets collected depends on GC; calling `System.gc()` does not guarantee immediate reclamation of a specific string.

Weak handle details and StringTable cleanup are HotSpot implementation details that can change across versions. Java's portable contract is canonicalization behavior, not a specific reclamation schedule.

### 7.2. Distinguishing the String object and char/byte storage

`String` is a Java object on the heap. How it stores content internally has changed across JDK versions. For example, HotSpot/OpenJDK from JDK 9 uses Compact Strings: content can be stored in a `byte[]` alongside a coder to represent Latin-1 or UTF-16 where appropriate. This is an implementation optimization; it does not alter the rules of `equals()`, `intern()`, or the class-file constant pool.

## 8. When should and shouldn't intern() be used?

Interning can be useful when a system processes many duplicate strings from a bounded set of values and wants canonical identity. However, calling `intern()` on every input string is not automatically optimal.

### 8.1. Cases worth considering

- Keys or tokens with low cardinality that repeat many times.
- Parsers processing many duplicate symbols and needing canonical references.
- Systems with measurements showing duplicate `String` objects occupy significant heap.
- Canonicalizing a controlled set of strings, such as status codes or normalized type names.

### 8.2. Cases to avoid

- Interning arbitrary strings from requests, user input, or very high-cardinality data.
- Using `intern()` as an unbounded general-purpose cache without business limits.
- Using `==` instead of `equals()` simply because certain strings happen to be interned right now.
- Calling `intern()` repeatedly on a hot path without measuring CPU, allocation, and contention.
- Using interning to mask poor data design or an inappropriate cache.

`intern()` incurs lookup and canonicalization costs. A large, constantly changing string set can increase hashing cost, table contention, and GC work. Even if entries can be collected, interning still has processing overhead and is not a capacity-bounded cache governed by application eviction policies.

If you need to cache strings for business reasons, a size-bounded cache with an eviction policy and clear metrics is usually easier to control. Measure with a representative workload before choosing interning.

## 9. Hands-on lab: observing identity and intern()

Create `StringPoolDemo.java`:

```java
public class StringPoolDemo {
    public static void main(String[] args) {
        String literalA = "runtime";
        String literalB = "runtime";
        String compileTime = "run" + "time";

        String constructed = new String("runtime");
        String canonical = constructed.intern();

        String suffix = args.length == 0 ? "time" : args[0];
        String runtimeConcat = "run" + suffix;
        String runtimeCanonical = runtimeConcat.intern();

        System.out.println(literalA == literalB);       // true
        System.out.println(literalA == compileTime);    // true
        System.out.println(literalA == constructed);    // false
        System.out.println(literalA.equals(constructed)); // true
        System.out.println(literalA == canonical);      // true
        System.out.println(runtimeConcat.equals(literalA));
        System.out.println(runtimeCanonical == literalA);
    }
}
```

Compile and run:

```bash
javac StringPoolDemo.java
java StringPoolDemo
java StringPoolDemo time
```

Observations:

1. Two identical literals share the same reference.
2. Concatenating two literals creates a compile-time constant that is interned.
3. `new String(...)` creates an object distinct from the literal.
4. `equals()` returns true even when identity differs.
5. `intern()` returns the canonical reference; you must store the result to use it.
6. A runtime string can match a literal in content; `intern()` returns the canonical object for that content.

Next, inspect the bytecode:

```bash
javap -c -v StringPoolDemo
```

Locate `CONSTANT_String_info`, `CONSTANT_Utf8_info`, `ldc` instructions, and `String.intern()` calls. Compare `compileTime` against `runtimeConcat` to see how the compiler handles literal constants differently from runtime concatenation.

## 10. Extended lab: verifying sharing across two classes

Create two classes in the same package:

```java
public class StringSourceA {
    public static String value() {
        return "shared-key";
    }
}
```

```java
public class StringSourceB {
    public static String value() {
        return "shared-key";
    }
}
```

Create a verification class:

```java
public class CompareSources {
    public static void main(String[] args) {
        String a = StringSourceA.value();
        String b = StringSourceB.value();

        System.out.println(a == b);      // true
        System.out.println(a.equals(b)); // true
    }
}
```

Compile all three classes and run. Use `javap -v StringSourceA` and `javap -v StringSourceB` to confirm each class file has its own constant pool. Then explain why two separate constant pool entries can still resolve to the same interned object.

## 11. Misconceptions to avoid

- **"The string pool is the class file's constant pool."** Constant pools belong to each class file; the intern pool provides shared canonical Strings.
- **"Every `CONSTANT_String_info` entry contains a Java object."** It is a structural entry referencing UTF-8 data inside the class file.
- **"Every execution of `ldc` creates a new String."** String constants resolve to canonical representations.
- **"Every String is automatically interned."** String literals and string-valued constant expressions are interned; arbitrarily constructed objects are not automatically canonicalized just because their content matches.
- **"Calling `intern()` modifies the current object."** You must use the returned reference.
- **"`==` is a faster way to compare Strings."** Only valid if identity is the requirement; content comparison must use `equals()`.
- **"Interned Strings always live until JVM shutdown."** Reclamation depends on reachability and implementation; do not assume the pool retains every string forever.
- **"The string pool lives in Metaspace on modern JDKs."** On modern HotSpot, String objects live on the heap; Metaspace is for class metadata.
- **"Interning every string saves memory."** High cardinality and lookup overhead can degrade performance.

## Takeaways

The class-file constant pool is a per-class table of constants; the runtime constant pool is the runtime representation of that table. The string intern pool provides a canonical `String` for literals and strings passed to `intern()`. Two class files with separate constant pools can still obtain the same canonical string object. `intern()` returns the canonical reference and does not alter the identity of the target object. Use `equals()` for content comparison; use `==` only when checking for the exact same object. On modern HotSpot, String objects reside on the heap while `StringTable` is the lookup structure; interning arbitrary high-cardinality strings should be evaluated with real measurements.
