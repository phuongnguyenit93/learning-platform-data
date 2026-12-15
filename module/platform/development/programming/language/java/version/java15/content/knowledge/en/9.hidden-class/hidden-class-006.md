# Runtime Name, Binary Name, and Descriptor of a Hidden Class (Java 15+)

> **Parent Topic: Hidden Classes.** Java 15 introduced *hidden classes* through JEP 371. A hidden class has a `Class<?>` object and can be executed and inspected via reflection, yet it **has no valid binary name for other classes to reference by name**. Consequently, the strings returned by `Class.getName()` and `Class.descriptorString()` for a hidden class follow special rules. This mechanism continues to be supported in modern JDKs.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **source-code name**, **canonical name**, **binary name**, **internal name**, **runtime name**, and **type descriptor**.
2. Explain why a hidden class has a `getName()` value yet **has no valid binary name**.
3. Recognize the `N + "/" + suffix` format of `Class.getName()` for hidden classes and the `"L" + N_internal + "." + suffix + ";"` format of `descriptorString()`.
4. Understand why `Class.forName()`, `ClassLoader.loadClass()`, and `ClassDesc.ofDescriptor()` cannot look up or describe a hidden class using those strings.
5. Write a Java 17+ program using `MethodHandles.Lookup.defineHiddenClass()` and verify behavior with deterministic assertions without hardcoding JVM-generated suffixes.
6. Choose appropriate ways to identify, store references to, and log hidden classes in application or framework code.

## 1. Four Concepts That Are Easy to Confuse

### 1.1. Source Name and Canonical Name

In Java source code, you can write class names like `java.util.Map.Entry` or `edu.hidden.HiddenNamesDemo.Payload`. For a member class like `Payload`, dots separate names in canonical notation.

`Class.getCanonicalName()` returns the canonical name if that type has one. A **hidden class has no canonical name**, so `hidden.getCanonicalName() == null`.

Do not infer that every class with `getCanonicalName() == null` is a hidden class: local classes and anonymous classes can also lack canonical names. To detect hidden classes accurately, use `Class.isHidden()`.

### 1.2. Binary Name

A *binary name*, per the Java Language Specification, is an identifier usable in JVM *nominal references* for ordinary classes.

Examples:

| Ordinary Class Kind | Canonical Name | Binary Name from `getName()` |
| --- | --- | --- |
| Top-level `String` | `java.lang.String` | `java.lang.String` |
| Member class `Map.Entry` | `java.util.Map.Entry` | `java.util.Map$Entry` |
| Member class `HiddenNamesDemo.Payload` in package `edu.hidden` | `edu.hidden.HiddenNamesDemo.Payload` | `edu.hidden.HiddenNamesDemo$Payload` |

The `$` in a binary name usually denotes a compiler-generated nested class boundary. A `$` **does not prove** a class is hidden; ordinary nested classes still have valid binary names.

### 1.3. Internal Name (JVM Form in Class Files)

The JVM uses an *internal form* of binary names in many class-file structures: the dots separating **package** segments become forward slashes `/`.

Examples:

~~~text
Binary:    edu.hidden.HiddenNamesDemo$Payload
Internal:  edu/hidden/HiddenNamesDemo$Payload

Binary:    java.lang.String
Internal:  java/lang/String
~~~

The `/` in an **ordinary class's internal name** separates package components. This is **different** from the special `/` appearing at the **end of a hidden class's runtime name** after its original binary name.

### 1.4. Descriptor (JVM Type Descriptor)

The JVM uses descriptors to express field and method types. Examples:

| Type | Field/Type Descriptor |
| --- | --- |
| `int` | `I` |
| `long` | `J` |
| `boolean` | `Z` |
| `java.lang.String` | `Ljava/lang/String;` |
| `java.lang.String[]` | `[Ljava/lang/String;` |
| `int[][]` | `[[I` |
| `edu.hidden.HiddenNamesDemo.Payload` | `Ledu/hidden/HiddenNamesDemo$Payload;` |

A method descriptor places parameter descriptors inside `(...)`, followed by the return type. For example, a method taking `String` and `int` and returning `void` has the descriptor:

~~~text
(Ljava/lang/String;I)V
~~~

**Note:** `Class.getName()` for an **array class** has its own format (e.g., `[Ljava.lang.String;`), which is not identical to `Class.descriptorString()` for the array (`[Ljava/lang/String;`). Therefore, do not convert between names and descriptors by ad-hoc character replacement.

## 2. Hidden Classes Have a Runtime Name but No Valid Binary Name

### 2.1. What Is a Hidden Class in the Scope of This Lesson?

`MethodHandles.Lookup.defineHiddenClass(byte[] bytes, boolean initialize, ClassOption... options)` defines a hidden class from class-file bytes and returns a `Lookup` whose lookup class is the newly created hidden class. This API appeared in Java 15 and remains the current API.

Key characteristics directly related to naming:

- A hidden class has a `Class<?>` for programmatic use and reflection.
- It **cannot be referenced by a binary name** in another class's constant pool.
- `Class.forName()` and `ClassLoader.loadClass()` cannot find a hidden class from its runtime name string.
- `Class.isHidden()` returns `true` for a hidden class. This is a cleaner check than searching for `/0x` in the name.
- A hidden class is defined in the **runtime package**, module, and protection domain of the lookup class used to define it; it does not get placed into a special package merely because its name has a suffix.
- `defineHiddenClass()` requires a `Lookup` with full privilege access and class-file bytes matching the lookup class's package. You cannot grab an arbitrary `publicLookup()` and define a hidden class in any package you want.

Hidden classes serve scenarios where classes are implemented at runtime without wanting them discoverable through nominal name lookup, such as code generation and language runtimes. Being "hidden" **does not mean** the class is completely invisible to code that already holds its `Class<?>` or `Lookup`.

### 2.2. Runtime Name Format

Suppose the class-file bytes declare the internal name:

~~~text
edu/hidden/HiddenNamesDemo$Payload
~~~

Calling `defineHiddenClass()` causes the JVM to produce a **runtime name** of the form:

~~~text
N_binary + "/" + suffix

Illustrative example:
edu.hidden.HiddenNamesDemo$Payload/0x0000000800ABC000
~~~

`N_binary` is the **original** binary name represented by the supplied class file; `suffix` is an unqualified name appended by the VM. The exact name—especially the value after `/`—is **JVM-generated data**; never hardcode it in tests, protocols, or configuration.

`hidden.getName()` returns a runtime name in the format above. Because it contains a `/` in a position not permitted in a Java binary name, the entire string **is not a binary name**. This is the fundamental difference from an ordinary class whose `getName()` returns a binary name.

**Do not:**

~~~java
// Illustrates a design bug, not a standalone program.
String name = hiddenClass.getName();
Class<?> again = Class.forName(name); // ClassNotFoundException
~~~

**Do:** When you need to reference that hidden class, retain the `Class<?>` or an appropriate `Lookup` / `MethodHandle`. When logging, you may print `getName()` for diagnostics, but do not treat that string as an identity that can be reloaded in another run.

## 3. Hidden Class Descriptors: Looks Like a Descriptor, Yet Invalid Under JVMS

### 3.1. How Does `Class.descriptorString()` Work?

For an ordinary class:

~~~text
Binary:           edu.hidden.HiddenNamesDemo$Payload
Internal:         edu/hidden/HiddenNamesDemo$Payload
Field descriptor: Ledu/hidden/HiddenNamesDemo$Payload;
~~~

For a **hidden class** defined from those same class-file bytes, `Class.descriptorString()` returns a special string:

~~~text
"L" + N_internal + "." + suffix + ";"

Illustrative example:
Ledu/hidden/HiddenNamesDemo$Payload.0x0000000800ABC000;
~~~

**The dot `.` before `suffix` makes this string invalid as a field/type descriptor under JVMS `4.3.2`.** It is a **descriptive string for runtime/diagnostics**, not a type identity you can embed back into a constant pool to link a class.

Consequently:

- `hidden.descriptorString()` **still returns a `String`** and is useful for inspection/logging.
- `hidden.describeConstable()` returns `Optional.empty()` because a hidden class has no **nominal descriptor**.
- Do not pass `hidden.descriptorString()` to `ClassDesc.ofDescriptor()` expecting a valid `ClassDesc`; that format is rejected.
- Similarly, `MethodType.descriptorString()` can return a string that is **not a valid JVMS method descriptor** when the signature involves a hidden class. Do not assume every `descriptorString()` result can be resolved to a type by name.

A `ClassDesc` describes a type **nominally**: it must have a valid name/descriptor so it can be resolved in an appropriate context. Hidden classes intentionally do not satisfy that condition.

### 3.2. Comparison of API Behaviors

| API / Property | Ordinary Class | Hidden Class |
| --- | --- | --- |
| `Class.isHidden()` | `false` | `true` |
| `Class.getName()` | Valid binary name, e.g., `edu.hidden.Foo` | `N + "/" + suffix`, **not a binary name** |
| `Class.getCanonicalName()` | May have a canonical name | `null` |
| `Class.descriptorString()` | Valid JVM descriptor | String `L... .suffix;`, **not a valid JVM descriptor** |
| `Class.describeConstable()` | Usually has a `ClassDesc` for nominal types | `Optional.empty()` |
| `Class.forName(name)` | Can look up by binary name | Cannot look up a hidden class by its runtime name |
| `ClassLoader.loadClass(name)` | Can look up ordinary classes | Cannot look up a hidden class by its runtime name |
| `Class.getPackageName()` | Package of the class | Normal runtime package of the hidden class |
| Retaining `Class<?>` directly | Possible | **Possible**: this is how you work with the class once defined |

For ordinary classes, the fact that a `ClassDesc` can be constructed does not automatically guarantee every lookup has access permissions or will resolve successfully. For hidden classes, the constraint is more fundamental: **there is no nominal descriptor to resolve by name at all**.

## 4. Standalone Example: Observing a Hidden Class's Runtime Name

The example targets Java **17+** with no external libraries. To keep things simple while having real class-file bytes, the program declares a member class `Payload` and reads its `.class` file as a **byte template** for `defineHiddenClass()`. Both the host class and `Payload` belong to package `edu.hidden`, satisfying `MethodHandles.lookup()`'s package requirement.

### 4.1. Create the File and Compile

Create the file at:

~~~text
src/edu/hidden/HiddenNamesDemo.java
~~~

**Full contents:**

~~~java
package edu.hidden;

import java.io.InputStream;
import java.lang.constant.ClassDesc;
import java.lang.invoke.MethodHandles;

public class HiddenNamesDemo {
    static class Payload {}

    public static void main(String[] args) throws Exception {
        // Read .class bytes of a compiled member class.
        byte[] bytes;
        try (InputStream in = Payload.class.getResourceAsStream(
                "HiddenNamesDemo$Payload.class")) {
            if (in == null) {
                throw new IllegalStateException(
                    "Missing Payload.class resource");
            }
            bytes = in.readAllBytes();
        }

        MethodHandles.Lookup lookup = MethodHandles.lookup();
        Class<?> first = lookup.defineHiddenClass(
                bytes, false).lookupClass();
        Class<?> second = lookup.defineHiddenClass(
                bytes, false).lookupClass();

        // Stable information of the ordinary class.
        System.out.println("normalName="
                + Payload.class.getName());
        System.out.println("normalCanonical="
                + Payload.class.getCanonicalName());
        System.out.println("normalDescriptor="
                + Payload.class.descriptorString());
        System.out.println("normalNominal="
                + Payload.class.describeConstable().isPresent());

        // Do not print the raw suffix; check meaningful shape properties.
        System.out.println("hidden=" + first.isHidden());
        System.out.println("runtimeNamePrefix="
                + first.getName().startsWith(
                    Payload.class.getName() + "/"));
        System.out.println("descriptorPrefix="
                + first.descriptorString().startsWith(
                    "Ledu/hidden/HiddenNamesDemo$Payload."));
        System.out.println("descriptorSemicolon="
                + first.descriptorString().endsWith(";"));
        System.out.println("canonicalMissing="
                + (first.getCanonicalName() == null));
        System.out.println("nominalMissing="
                + first.describeConstable().isEmpty());
        System.out.println("package="
                + first.getPackageName());

        // Each defineHiddenClass call creates a distinct hidden class.
        System.out.println("differentRuntimeNames="
                + !first.getName().equals(second.getName()));
        System.out.println("differentClassObjects="
                + (first != second));
        System.out.println("sameLoader="
                + (first.getClassLoader() == second.getClassLoader()));
        System.out.println("hiddenNameContainsSlash="
                + first.getName().contains("/"));

        // Cannot find the hidden class via binary-name lookup.
        try {
            Class.forName(first.getName());
            System.out.println("lookupByName=found");
        } catch (ClassNotFoundException expected) {
            System.out.println("lookupByName=not-found");
        }

        // Hidden class descriptor string is invalid
        // for a nominal ClassDesc under JVMS.
        try {
            ClassDesc.ofDescriptor(first.descriptorString());
            System.out.println("nominalDescriptor=accepted");
        } catch (IllegalArgumentException expected) {
            System.out.println("nominalDescriptor=rejected");
        }

        // Array class is not hidden, even though its element is hidden.
        Class<?> array = first.arrayType();
        System.out.println("arrayHidden=" + array.isHidden());
        System.out.println("arrayComponentSame="
                + (array.getComponentType() == first));
        System.out.println("arrayNominalMissing="
                + array.describeConstable().isEmpty());
    }
}
~~~

Run from the directory containing `src`:

~~~bash
javac -encoding UTF-8 -d out src/edu/hidden/HiddenNamesDemo.java
java -cp out edu.hidden.HiddenNamesDemo
~~~

**Deterministic output** (verified when run on JDK 24):

~~~text
normalName=edu.hidden.HiddenNamesDemo$Payload
normalCanonical=edu.hidden.HiddenNamesDemo.Payload
normalDescriptor=Ledu/hidden/HiddenNamesDemo$Payload;
normalNominal=true
hidden=true
runtimeNamePrefix=true
descriptorPrefix=true
descriptorSemicolon=true
canonicalMissing=true
nominalMissing=true
package=edu.hidden
differentRuntimeNames=true
differentClassObjects=true
sameLoader=true
hiddenNameContainsSlash=true
lookupByName=not-found
nominalDescriptor=rejected
arrayHidden=false
arrayComponentSame=true
arrayNominalMissing=true
~~~

Execution note: `javac -d out` writes both `HiddenNamesDemo.class` and `HiddenNamesDemo$Payload.class` into `out/edu/hidden/`. Putting `out` on the classpath allows `getResourceAsStream("HiddenNamesDemo$Payload.class")` to locate the bytes file. If you copied only the main class file and omitted `Payload.class`, the program intentionally throws `IllegalStateException` with a clear message.

### 4.2. Explaining Each Group of Results

**Ordinary class names:** `Payload.class.getName()` is `edu.hidden.HiddenNamesDemo$Payload`. This is the valid binary name of the member class. The canonical name replaces `$` with a dot at the member-class boundary, and the descriptor uses `L...;` with `/` separating packages.

**Hidden names:** `first.isHidden()` is `true`. `first.getName()` starts with the byte template's binary name plus `/` and a VM-generated suffix. Checking only the prefix keeps the program stable even though the suffix differs between runs.

**Descriptors:** `first.descriptorString()` starts with `Ledu/hidden/HiddenNamesDemo$Payload.` and ends with `;`. Yet the `.suffix` portion makes the string **not** a valid type descriptor for `ClassDesc.ofDescriptor()`. Thus `nominalMissing=true` and `nominalDescriptor=rejected`.

**Two hidden classes:** Two calls to `defineHiddenClass(bytes, false)` produce **two different classes**, despite identical input byte arrays, lookup contexts, class loaders, and packages. Because the JVM assigns distinct suffixes, their `getName()` values differ. Never infer that "same original binary name" implies the same runtime class.

**Lookup by name:** `Class.forName(first.getName())` throws `ClassNotFoundException`. This is by design for hidden classes, not an indication that the class wasn't loaded or lacks a `Class<?>` object.

**Array of a hidden class:** `first.arrayType()` yields the `Class<?>` of the array type whose component type is the hidden class. **The array class itself is not hidden** (`isHidden() == false`), yet it lacks a valid nominal descriptor because its element type has no nominal descriptor. This is a reminder that you cannot detect an "array containing a hidden class" using `array.isHidden()` alone; check `array.getComponentType().isHidden()` if that matters to your logic.

### 4.3. Why Not Print the Suffix and Compare Verbatim?

The JVM chooses the suffix for each hidden class; the illustrative `/0x...` name **is not a fixed string in the Java contract**. Test code should verify:

- `Class.isHidden()` is `true`.
- `getName()` has the form `N_binary + "/" + suffix`.
- `descriptorString()` has the form `L + N_internal + "." + suffix + ";"`.
- `getCanonicalName() == null`.
- `describeConstable().isEmpty()`.
- `Class.forName(hidden.getName())` cannot find the hidden class.

Do not write tests that depend on the full runtime name containing a specific hex number; never store it as a key to reconstruct the hidden class object on a later run.

## 5. Reference Example: Valid Descriptors of Ordinary Classes

To make the contrast clearer, run a program that uses only **non-hidden** classes.

**File `OrdinaryDescriptorDemo.java` (Java 17+):**

~~~java
import java.lang.constant.ClassDesc;
import java.lang.invoke.MethodType;

public class OrdinaryDescriptorDemo {
    public static void main(String[] args) throws Exception {
        System.out.println(String.class.getName());
        System.out.println(String.class.descriptorString());
        System.out.println(String[].class.getName());
        System.out.println(String[].class.descriptorString());
        System.out.println(int.class.descriptorString());
        System.out.println(
            MethodType.methodType(
                void.class, String.class, int.class
            ).descriptorString()
        );
        System.out.println(
            ClassDesc.ofDescriptor(
                String.class.descriptorString()
            ).descriptorString()
        );
        System.out.println(
            Class.forName(String.class.getName())
                == String.class
        );
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 OrdinaryDescriptorDemo.java
java OrdinaryDescriptorDemo
~~~

Output:

~~~text
java.lang.String
Ljava/lang/String;
[Ljava.lang.String;
[Ljava/lang/String;
I
(Ljava/lang/String;I)V
Ljava/lang/String;
true
~~~

Explanation:
- `String.class.getName()` returns the binary name `java.lang.String`.
- `descriptorString()` returns the valid descriptor `Ljava/lang/String;`.
- Arrays have a `getName()` using `[L...;` with **package dots**, whereas `descriptorString()` has **package slashes**.
- `MethodType.descriptorString()` returns the method descriptor `(Ljava/lang/String;I)V` (`String` and `int` parameters; `void` return).
- `ClassDesc.ofDescriptor("Ljava/lang/String;")` creates a nominal descriptor for `String`.
- `Class.forName("java.lang.String")` looks up the ordinary class.

This comparison highlights that hidden classes are an **intentional exception** to the assumption that "every `getName()` is a binary name and every `descriptorString()` is a valid descriptor."

## 6. Relationship with Class Loaders, Modules, and Lookup

A hidden class is defined from a `Lookup` in the same runtime package as the lookup class. In the example, both the lookup class and the hidden class are in package `edu.hidden`. That is why `first.getPackageName()` still returns a normal package even though `first.getName()` contains a suffix.

**Distinguish three concepts:**

1. **Defining class loader:** the JVM records the class loader that defines the hidden class. However, the hidden class is not entered into the loader's standard binary-name lookup registry like a nominally named class.
2. **Returned `Lookup`:** `defineHiddenClass()` returns a `MethodHandles.Lookup` on the newly created hidden class itself. This serves as a capability to operate through method-handle APIs and hold a connection to the corresponding `Class<?>`.
3. **Runtime identity:** two hidden classes can share the same loader and byte template yet remain **two distinct runtime classes**. The suffix merely decorates the runtime name; class equality is determined by `Class<?>` and identity, not by a synthetic "source name."

Certain hidden-class creation options (such as `NESTMATE` and `STRONG`) affect nest/access relationships or lifecycle. They **do not turn a hidden class into a class with a binary name** discoverable by `Class.forName()`. Before using those options in a framework, read their API contracts; this lesson focuses on naming and descriptors.

### 6.1. Can a Hidden Class Be Used as a Variable or Method Type?

In **pre-compiled Java code**, another class cannot put a hidden class's binary name in its constant pool to reference it by name like an ordinary type. At runtime, however, code holding `Class<?>` or `MethodHandle` can interact with the hidden class and its members through supported mechanisms.

Likewise, `MethodType` can contain a hidden class's `Class<?>` in its runtime parameter or return type list. Yet `MethodType.descriptorString()` in that case may produce a **string invalid under JVMS** because it includes the hidden-class descriptor. Do not attempt to serialize that string as a type identifier into another class's bytecode.

### 6.2. Distinguishing "Not Discoverable by Name" from "Unusable"

Not being discoverable via `Class.forName()` **is not** an absolute security concealment mechanism. Code granted the `Class<?>`, `Lookup`, or a suitable `MethodHandle` can still interact with the class within its permitted scope. Never treat hidden status as an authorization boundary or standalone sandbox.

## 7. Designing Resilient APIs and Logging

### 7.1. When Receiving an Arbitrary `Class<?>`

Not every class is an ordinary named class. If code performs diagnostics, inspect the class kind before handling its name:

~~~java
// Illustrative snippet inside a Java method.
static String describeType(Class<?> type) {
    if (type.isHidden()) {
        return "hidden: " + type.getName();
    }
    return "ordinary/array/primitive: " + type.getTypeName();
}
~~~

The snippet above is **only an illustrative method**, not a standalone Java file. If you also need to distinguish arrays whose element type is a hidden class, loop through `getComponentType()` or use `componentType()` as needed. Checking `type.isHidden()` alone is not enough for array classes.

**Do not do this:** calling `Class.forName(clazz.getName())` as a way to "clone" or "restore" an arbitrary `Class<?>`. That fails for hidden classes (and arrays/primitives have their own rules too). Pass `Class<?>` or an appropriate capability directly within the same runtime.

### 7.2. Diagnostics Without Suffix Dependence

For logging or debugging:
- Record `isHidden()`, package, module (if needed), and `getName()` as **diagnostic** data.
- Avoid using full `getName()` values as stable identifiers across runs or VM versions.
- When you genuinely need to correlate multiple events within a session, assign your own application-level ID to the `Class<?>` or runtime structure you manage.
- In code processing type signatures, use `ClassDesc`/`MethodTypeDesc` for **nominal types**. If encountering a hidden class, handle it separately via `Class<?>`/`MethodType`; do not force it into a valid descriptor.
- When displaying class names to users, do not blindly convert `getName()` into a "canonical class name." `getCanonicalName()` may be `null`; `getName()` may contain a suffix or array encoding.

### 7.3. Which API Should Be Used for Each Goal?

| Need | API / Approach | Notes |
| --- | --- | --- |
| Check whether a class is hidden | `clazz.isHidden()` | Direct approach, no name parsing needed |
| Print name for logging | `clazz.getName()` | May include an unstable suffix |
| Get canonical name | `clazz.getCanonicalName()` | `null` for hidden classes |
| Get type representation | `clazz.descriptorString()` | Hidden class: string is **not** a valid JVMS descriptor |
| Get nominal descriptor | `clazz.describeConstable()` | `Optional.empty()` when hidden |
| Construct `ClassDesc` from valid descriptor | `ClassDesc.ofDescriptor(descriptor)` | Do not pass a hidden class's descriptor string |
| Load class by binary name | `Class.forName(name)` / loader APIs | Cannot locate hidden classes by runtime name |
| Interact with the created class | Retain `Class<?>` or `Lookup` | Use appropriate reflection/method handles |
| Get array element type | `arrayClass.getComponentType()` | Array is not hidden even when its element can be hidden |
| Inspect runtime package | `clazz.getPackageName()` | Suffix does not create a new package |
| Check whether two runtime classes are identical | `classA == classB` | Do not compare source names or original binary names |

## 8. Common Mistakes

**Mistake 1 — "Every `Class.getName()` result is a binary name."**  
False. For hidden classes, it has the form `N + "/" + suffix` and is not a binary name. Arrays also have their own `getName()` syntax.

**Mistake 2 — "If a class has a runtime name, `Class.forName(name)` must find it."**  
False. Hidden classes are intentionally not discoverable via normal name lookups. Retain `Class<?>` directly.

**Mistake 3 — "`descriptorString()` is always a valid JVM descriptor."**  
False for hidden classes or array types with hidden elements. It contains a dot-separated suffix and is not a nominal descriptor.

**Mistake 4 — "`ClassDesc.ofDescriptor(hidden.descriptorString())` should succeed."**  
False. `ClassDesc` models nominal types, and hidden classes have no valid nominal identity.

**Mistake 5 — "`getCanonicalName() == null` is enough to identify a hidden class."**  
False. Anonymous and local classes can also have no canonical name. Use `isHidden()`.

**Mistake 6 — "`$` in a name means hidden class."**  
False. Ordinary member classes have binary names containing `$`. Hidden classes are identified by `isHidden()`.

**Mistake 7 — "The `0x...` suffix is a persistent ID you can store long-term."**  
False. It is a runtime detail; do not hardcode it, infer stability guarantees, or attempt to reload the class across runs.

**Mistake 8 — "Defining the same bytes twice creates only one class."**  
False. Two `defineHiddenClass()` calls produce two distinct runtime classes with distinct `Class<?>` objects.

**Mistake 9 — "If an array has a hidden element, `array.isHidden()` must be true."**  
False. Array classes are not hidden classes, though their component type can be hidden and lack a nominal descriptor.

**Mistake 10 — "Hidden means nobody can access it."**  
False. Code holding `Class<?>`/`Lookup` can still interact within access rules. Hidden primarily removes nominal naming and discovery by name.

## 9. Self-Check

**Question 1.** A hidden class is created from a class file with internal name `demo/Task`. What forms do `getName()` and `descriptorString()` have?

**Answer:** `getName()` has the form `demo.Task/suffix`; `descriptorString()` has the form `Ldemo/Task.suffix;`. `suffix` is VM-generated. Neither is a nominal identity usable as a valid binary name or field descriptor.

**Question 2.** Why is `hidden.describeConstable()` empty even though `hidden.getName()` is non-empty?

**Answer:** `getName()` returns a runtime name string; `describeConstable()` requires a **nominal descriptor**. Hidden classes intentionally have no nominal descriptor.

**Question 3.** What binary name does a member class `demo.Outer.Inner` usually have? Is it hidden?

**Answer:** Usually `demo.Outer$Inner`. Never infer hidden status from `$`; check `isHidden()`.

**Question 4.** Can `Class.forName(hidden.getName())` retrieve a hidden class?

**Answer:** No. Hidden classes are not discoverable through binary-name lookup. You must retain the `Class<?>` or runtime capability you already have.

**Question 5.** What does `hidden.arrayType().isHidden()` return? Why should you still care about the component type?

**Answer:** `false`, because an array class is not hidden; `array.getComponentType().isHidden()` is `true` if the component is hidden. That array also lacks a valid nominal descriptor due to its hidden element type.

**Question 6.** Should you store the full `pkg.Name/0x...` name as a persistent ID for a generated class?

**Answer:** No. The suffix depends on the runtime-defined class; use an application-managed ID if stability is needed, and hold the `Class<?>` object directly within the same process.

## 10. Core Takeaways

- **Ordinary classes:** `getName()` can be a **binary name**, and `descriptorString()` returns a **valid descriptor**.
- **Hidden classes:** `getName() = N_binary + "/" + suffix` is a **runtime name invalid as a binary name**.
- **Hidden descriptors:** `"L" + N_internal + "." + suffix + ";"` is a descriptive string, **not a valid JVMS descriptor**.
- **No nominal identity:** `getCanonicalName() == null`, `describeConstable().isEmpty()`, and lookups via `Class.forName`/`ClassLoader.loadClass` using the runtime name fail.
- **Proper usage:** Retain `Class<?>` / `Lookup` / `MethodHandle`, check `isHidden()`, and avoid hardcoding JVM-generated suffixes.
- **For arrays:** `array.isHidden()` is `false` even when the element type is hidden; check the component type and note that no nominal descriptor exists.

## Official Documentation (Still Applicable)

- [Oracle JDK 26 — `Class`: Hidden Classes, `getName`, `descriptorString`, `describeConstable`, `isHidden`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Class.html)
- [Oracle JDK 24 — `MethodHandles.Lookup#defineHiddenClass`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html)
- [Oracle Java 15 Release Notes — JEP 371 Hidden Classes](https://www.oracle.com/java/technologies/javase/15-relnote-issues.html)
- [Java Virtual Machine Specification — `4.2 Binary Names`, `4.3 Descriptors`](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-4.html)
- [Java SE 26 — `ClassDesc` (nominal type descriptor)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/constant/ClassDesc.html)
