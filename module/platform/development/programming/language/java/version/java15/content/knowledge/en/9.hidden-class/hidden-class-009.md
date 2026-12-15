# Limitations on Nominal Description via describeConstable for Hidden Classes (Java 15+)

## Lesson Objectives

A **hidden class** is a class created by the JVM from bytecode via the `MethodHandles.Lookup.defineHiddenClass(...)` API, standardized in **Java 15 (JEP 371)**. It has a real `Class<?>` object and can be used at runtime, yet it has no *binary name* for other classes to reference in the usual way.

Important consequence: for a `Class<?>` representing a hidden class, calling **`describeConstable()` returns `Optional.empty()`**, because Java cannot construct a **nominal descriptor** for this kind of class. This lesson focuses on that exact limitation and contrasts it with the fact that the class still exists and operates at runtime.

After this lesson, you will be able to:

1. Explain `Class.describeConstable()`, `ClassDesc`, `Optional<ClassDesc>`, and the concept of a nominal descriptor.
2. Predict results for ordinary classes, hidden classes, and **arrays whose element type is a hidden class**.
3. Distinguish `Class.descriptorString()` from a valid *field descriptor* accepted by `ClassDesc.ofDescriptor(...)`.
4. Create an actual hidden class using `Lookup.defineHiddenClass`, proving it cannot be looked up by name while still invoking its method with a `MethodHandle`.
5. Design code that handles `Optional.empty()` without assuming every `Class<?>` has a nominal descriptor.

**Versions:** `Class.describeConstable()` was introduced in Java 12; `Class.isHidden()` and `Lookup.defineHiddenClass` were introduced in Java 15. The core behaviors presented here remain valid in modern JDKs. The program is written to **compile with `--release 17`**, without preview features or legacy APIs.

## 1. What Is a Nominal Descriptor?

There are two different ways to talk about a class:

- **Runtime class object:** `Class<?>` is the object held by the JVM representing a loaded or defined type. It can be passed to reflection or method handles.
- **Nominal descriptor:** `ClassDesc` in `java.lang.constant` describes a type using **name/symbolic information**, so it can be resolved later within an appropriate lookup context. This descriptor is not itself a `Class<?>` object belonging to a specific class loader.

Ordinary class example:

```java
import java.lang.constant.ClassDesc;
import java.util.Optional;

Optional<ClassDesc> descriptor = String.class.describeConstable();

System.out.println(descriptor.isPresent());                // true
System.out.println(descriptor.orElseThrow().descriptorString()
        .equals("Ljava/lang/String;"));                    // true
```

In this example, `Ljava/lang/String;` is a valid **field type descriptor** in JVM notation. `ClassDesc` can describe the symbol `java.lang.String`; given appropriate access rights and a class loader, that symbol can be resolved to a `Class<?>`.

A `ClassDesc` **does not itself retain a reference to a specific `Class<?>` instance**. Two class loaders can define different classes with the same binary name; thus a nominal descriptor does not replace all runtime class-identity information.

### 1.1. Contract of `Class.describeConstable()`

Signature:

```java
public Optional<ClassDesc> describeConstable()
```

- When a nominal descriptor **can be formed**, the `Optional` contains a `ClassDesc`.
- When it **cannot be formed**, the result is `Optional.empty()`.
- The API **does not guarantee that every `Class<?>` returns a present value**. Therefore, never blindly call `.get()` or `.orElseThrow()`.
- Receiving `Optional.empty()` **does not mean the `Class<?>` object is null, unloaded, or nonexistent**.

This last point is especially important for hidden classes: the class exists and can execute code; only creating a **nominal representation** for it is impossible.

## 2. Why Can a Hidden Class Not Be Described Nominally?

For an ordinary class like `java.lang.String`, Java has a well-defined binary name representable as `Ljava/lang/String;`. A hidden class, by contrast, is defined by the JVM with a **name that is not a binary name**. Its runtime name typically carries a unique JVM-appended suffix, for example resembling:

```text
HiddenTemplate/0x0000000000000000
```

The line above **only illustrates the name shape**, not an actual name or a suffix guaranteed to appear verbatim; each definition may differ. Never store, parse the suffix of, or compare a hidden class's name against a fixed string.

Consequences under the `java.lang.Class` specification:

- A hidden class **cannot be referenced nominally** from another class's constant pool the way a class with a binary name can.
- `Class.forName(hidden.getName())` cannot find the hidden class from that name string alone.
- `ClassDesc.of(...)` or `ClassDesc.ofDescriptor(...)` **cannot build a nominal descriptor pointing to the hidden class**.
- `hidden.describeConstable()` must return `Optional.empty()`.

This is a **limitation of naming and symbolic description**, not a claim that hidden classes are a security mechanism preventing other objects from interacting with them. Code already holding `Class<?>` or an appropriate `Lookup`/`MethodHandle` can still work with the class.

## 3. Comparison Table: Class Kinds and `describeConstable`

| `Class<?>` Object | `isHidden()` | `describeConstable().isPresent()` | Meaning |
| --- | --- | --- | --- |
| `String.class` | `false` | `true` | Has a binary name, nominally describable |
| `int.class` | `false` | `true` | Primitive type with a JVM descriptor |
| `String[].class` | `false` | `true` | Array whose element type is nominally describable |
| `HiddenTemplate.class` (ordinary class prior to defining hidden class) | `false` | `true` | Class with an ordinary binary name |
| `hidden` created by `defineHiddenClass` | `true` | `false` | Has no nominal descriptor |
| `hidden.arrayType()` | `false` | `false` | **Array is not a hidden class**, yet its hidden element makes the entire array type non-describable nominally |

The last row is a critical trap. Java can construct an **array class whose element type is a hidden class**, even though the array class itself does not report `isHidden() == true`. Because there is no nominal descriptor for the hidden element, Java also cannot produce a nominal descriptor for that array type.

Therefore, **do not use `!clazz.isHidden()` as proof that `clazz.describeConstable()` is present**. The returned `Optional` itself is the API's authoritative answer.

## 4. Do Not Confuse `descriptorString()` with a Valid Nominal Descriptor

`Class<?>` has a `descriptorString()` method. For an ordinary class:

```java
String descriptor = String.class.descriptorString();
// "Ljava/lang/String;"
```

That string is accepted by `ClassDesc.ofDescriptor(descriptor)`. However, for a hidden class, `hidden.descriptorString()` **still returns a string**, yet per the `Class` documentation, that string **is not a valid field type descriptor** and cannot be turned into a nominal `ClassDesc`.

The following example illustrates what happens once you hold a `hidden` variable:

```java
String text = hidden.descriptorString(); // Returns a String value.
ClassDesc.ofDescriptor(text);            // IllegalArgumentException
```

The second line **is expected to throw an exception**, not a valid way to build a descriptor. The full program below catches the exception cleanly and continues running.

The same applies to `hidden.arrayType().descriptorString()`: a string is returned, yet because the element type is a hidden class, it **cannot construct a nominal `ClassDesc` for that array**.

### 4.1. Why Not Patch the Name String or Manually Construct `ClassDesc.of(...)`?

`ClassDesc.of("HiddenTemplate")` represents the **ordinary class** with binary name `HiddenTemplate`, not the hidden class the JVM defined from the same bytecode. It cannot be "upgraded" by appending `/0x...` or swapping characters in `descriptorString()`.

A `ClassDesc` can be constructed from any syntactically valid name **even if no class with that name exists** in the later resolution environment. Merely constructing a descriptor successfully does not prove it points to the intended runtime class, much less recover a previously JVM-defined hidden class.

## 5. Hands-On Experiment: `defineHiddenClass` Followed by `describeConstable`

To demonstrate Java 15+ cleanly without hand-crafting bytecode or installing external libraries, we place **two classes in the same source file**:

- `HiddenConstableDemo` is the class with `main`.
- `HiddenTemplate` is an ordinary, package-private class with a static method `answer()` returning `42`.

After compilation, `javac` creates `HiddenTemplate.class` alongside the main class file. The program reads those bytes and calls:

```java
MethodHandles.lookup().defineHiddenClass(bytes, true)
```

The `true` argument requests initializing the hidden class. The API returns a `Lookup` whose lookup class is the new hidden class; from there, `lookupClass()` retrieves its `Class<?>`. The input class file must satisfy the `Lookup`'s package and access requirements. In the example, both classes reside in the **unnamed package**, allowing use of the main program's lookup; packaged projects should organize the classes in matching packages.

### 5.1. Complete Program

Save the following contents to **`HiddenConstableDemo.java`** encoded as UTF-8:

```java
import java.io.InputStream;
import java.lang.constant.ClassDesc;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public class HiddenConstableDemo {
    public static void main(String[] args) throws Throwable {
        byte[] bytes;
        try (InputStream stream =
                     HiddenTemplate.class.getResourceAsStream("HiddenTemplate.class")) {
            if (stream == null) {
                throw new IllegalStateException("Missing HiddenTemplate.class");
            }
            bytes = stream.readAllBytes();
        }

        MethodHandles.Lookup hiddenLookup =
                MethodHandles.lookup().defineHiddenClass(bytes, true);
        Class<?> hidden = hiddenLookup.lookupClass();
        Class<?> hiddenArray = hidden.arrayType();

        System.out.println("ordinaryNominal="
                + HiddenTemplate.class.describeConstable().isPresent());
        System.out.println("stringNominal="
                + String.class.describeConstable().isPresent());
        System.out.println("primitiveNominal="
                + int.class.describeConstable().isPresent());
        System.out.println("ordinaryArrayNominal="
                + String[].class.describeConstable().isPresent());
        System.out.println("isHidden=" + hidden.isHidden());
        System.out.println("hiddenNominal="
                + hidden.describeConstable().isPresent());
        System.out.println("arrayIsHidden=" + hiddenArray.isHidden());
        System.out.println("hiddenArrayNominal="
                + hiddenArray.describeConstable().isPresent());
        System.out.println("nameHasSlash=" + hidden.getName().contains("/"));

        boolean invalidDescriptor = false;
        try {
            ClassDesc.ofDescriptor(hidden.descriptorString());
        } catch (IllegalArgumentException expected) {
            invalidDescriptor = true;
        }
        System.out.println("hiddenDescriptorRejected=" + invalidDescriptor);

        boolean notLoadableByName = false;
        try {
            Class.forName(hidden.getName());
        } catch (ClassNotFoundException expected) {
            notLoadableByName = true;
        }
        System.out.println("notFoundByName=" + notLoadableByName);
        System.out.println("ordinaryStillNamed="
                + (Class.forName("HiddenTemplate") == HiddenTemplate.class));

        int result = (int) hiddenLookup.findStatic(
                hidden, "answer", MethodType.methodType(int.class)).invokeExact();
        System.out.println("invocable=" + (result == 42));
    }
}

class HiddenTemplate {
    public static int answer() {
        return 42;
    }
}
```

Run from the directory containing `HiddenConstableDemo.java`, using **JDK 17 or later**:

```bash
javac --release 17 -encoding UTF-8 HiddenConstableDemo.java
java HiddenConstableDemo
```

Keep `HiddenTemplate.class` after compilation because the program reads its bytecode as input to `defineHiddenClass`. In packaged environments, resource loading must match how the class file is placed on the actual classpath or module path.

**Exact stdout of the program:**

```text
ordinaryNominal=true
stringNominal=true
primitiveNominal=true
ordinaryArrayNominal=true
isHidden=true
hiddenNominal=false
arrayIsHidden=false
hiddenArrayNominal=false
nameHasSlash=true
hiddenDescriptorRejected=true
notFoundByName=true
ordinaryStillNamed=true
invocable=true
```

Interpretation by group:

- The first four lines confirm nominal descriptors can be created for an ordinary class, `String`, `int`, and an ordinary-class array.
- `isHidden=true` and `hiddenNominal=false` confirm the hidden class exists yet `describeConstable()` cannot describe it.
- `arrayIsHidden=false` paired with `hiddenArrayNominal=false` shows that "non-describability" propagates to an **array type** with a hidden element, even though the array itself is not a hidden class.
- `nameHasSlash=true` shows the JVM-assigned hidden class name is not a conventional binary name. This check **assumes no specific suffix**.
- `hiddenDescriptorRejected=true` confirms you cannot take `descriptorString()` of a hidden class and treat it as a valid descriptor to construct `ClassDesc`.
- `notFoundByName=true` and `ordinaryStillNamed=true` distinguish the hidden class from the ordinary class providing the initial bytecode: the ordinary class remains findable by binary name, whereas the hidden class does not.
- `invocable=true` proves you can still invoke `answer()` via `MethodHandle` through the returned `Lookup`; lacking a nominal descriptor **does not render the class unusable**.

Do not print the hidden class name directly in expected stdout: it carries a runtime-generated suffix unsuitable for fixed string-matching assertions.

## 6. `Optional.empty()` Must Be Handled as a Valid Case

A common mistake is thinking any `Class<?>` can always be turned into a `ClassDesc`:

```java
// Error-prone if type is a hidden class or non-nominally-describable type.
ClassDesc desc = type.describeConstable().orElseThrow();
```

The syntax above is valid when `type` is `Class<?>` and has a descriptor; for a hidden class, it throws `NoSuchElementException`. If your task **strictly requires a nominal descriptor**, rejecting non-describable inputs is right, yet you should report a clear error:

```java
ClassDesc desc = type.describeConstable().orElseThrow(
        () -> new IllegalArgumentException(
                "Type has no nominal descriptor: " + type.getTypeName()));
```

If the descriptor is only for logging, reporting, or optimization and is **optional**, keep a fallback branch:

```java
String description = type.describeConstable()
        .map(ClassDesc::descriptorString)
        .orElse("<runtime-only / no nominal descriptor>");
```

Both snippets above are **illustrative code inside a method** where `Class<?> type` and `import java.lang.constant.ClassDesc` are already present, not two standalone programs.

In framework design, choose handling according to your goal:

- Need a **long-term symbolic identifier for storage**: require a type with a descriptor, or store an application-managed identifier, never assuming a hidden class's runtime name can reload the same class.
- Need **runtime method invocation**: continue passing `Class<?>`, `Lookup`, or an appropriate `MethodHandle` within the active runtime context.
- Need **schema or metadata generation**: distinguish "nominally describable" from "usable only via runtime objects/handles"; fail with a reason or use an internal representation that does not claim name-based resolvability.

### 6.1. Contract-Based Testing Instead of Matching Exception Messages

A stable test should use:

```java
boolean cannotDescribe = hidden.describeConstable().isEmpty();
boolean canDescribeOrdinary = String.class.describeConstable().isPresent();
```

For `ClassDesc.ofDescriptor(hidden.descriptorString())`, assert that it throws `IllegalArgumentException`, without matching the exception **message**, which can vary across JDK versions.

When testing names, assert **properties** rather than the entire randomly generated name—for example, `hidden.isHidden()` or that `Class.forName` fails to find the hidden class.

## 7. Distinguishing Four Easily Confused Operations

| API | What Does It Do? | Result for a Hidden Class |
| --- | --- | --- |
| `hidden.isHidden()` | Asks whether the represented class is a hidden class | `true` |
| `hidden.getName()` | Returns runtime class name as `String` | Returns a name string that is not a binary name |
| `hidden.descriptorString()` | Returns descriptor string per `Class` rules | Returns a string, **but not a valid field descriptor** |
| `hidden.describeConstable()` | Attempts to build a nominal `ClassDesc` | `Optional.empty()` |
| `Class.forName(hidden.getName())` | Attempts to locate the class by binary name | `ClassNotFoundException` |
| `ClassDesc.ofDescriptor(hidden.descriptorString())` | Attempts to parse the string into a nominal descriptor | `IllegalArgumentException` |
| `hiddenLookup.findStatic(...)` | Creates a method handle with suitable lookup privileges | Can succeed and invoke the method |

There is no contradiction between `descriptorString()` **returning a `String`** and `describeConstable()` **returning empty**. The two APIs serve different contracts; the existence of a string does not prove it is a valid nominal descriptor.

### 7.1. Easily Confusing Hidden Classes with Access-Restricted Classes

An ordinary `private` or `package-private` class still has a binary name and can have a nominal `ClassDesc`, even though not every caller can access or resolve it. **Access restriction** differs from a hidden class's **absence of a binary name**.

Similarly, having a `ClassDesc` does not mean every `Lookup` can resolve it: resolution also depends on class loaders, modules, and access permissions. Conversely, lacking a `ClassDesc` does not invalidate a working `MethodHandle` merely because the target class is hidden.

## 8. Practical Design Choices

### 8.1. Code Generators or Runtime Frameworks

When a framework creates helper classes at runtime, distinguish:

- **Goal requires a class re-referenced by name**: hidden classes do not meet that contract. If another component must locate the class by binary name, choose a **suitable named-class** design.
- **Goal is only invoking behavior within the same runtime**: retain the appropriate lookup/handle or class object, rather than serializing a hidden class name to call `Class.forName` on a later run.
- **Goal is emitting descriptors into metadata**: call `describeConstable()` and treat `Optional.empty()` as a normal design branch, not a JVM bug.

Do not assume every dynamically generated library class is a hidden class. Use `clazz.isHidden()` when you need to check in practice; library implementation details can change across versions.

### 8.2. Storage, Caching, and Cross-Run Compatibility

The value of `hidden.getName()` is not a **persistent identifier for reconstructing a class**. If an application must persist domain information, store a **business identifier** or configuration capable of regenerating the logic, rather than using the hidden class name string as a key to reload the exact `Class<?>` after a restart.

Even a `ClassDesc` of an ordinary class does not capture full class-loader identity. Thus, even when a nominal descriptor exists, you must still consider the resolution context. This is not an exception specific to hidden classes, but a general limitation of name-based descriptions.

### 8.3. Do Not Use Hidden Classes to Obscure Security Flaws

Hidden classes help design runtime components without public binary names; they are not a *sandbox* or access barrier replacing security, module, and capability rules. The sample program deliberately used `Lookup` to successfully invoke a method on the hidden class.

## 9. Common Errors and Fixes

| Error | Why It Is Wrong | How to Handle |
| --- | --- | --- |
| Calling `hidden.describeConstable().get()` | The `Optional` is empty for hidden classes | Use `isPresent`/`isEmpty`, `orElse`, or an explicit error branch |
| Thinking `Class<?>` existing means a descriptor must exist | Runtime object differs from nominal descriptor | Rely on the result of `describeConstable()` |
| Using `!clazz.isHidden()` to infer `describeConstable().isPresent()` | Arrays of hidden classes have `isHidden=false` yet empty descriptors | Inspect the actual `Optional` |
| Calling `ClassDesc.ofDescriptor(hidden.descriptorString())` | Hidden class descriptor string is not a valid field descriptor | Do not force it; use runtime `Class<?>`/`Lookup` if needed |
| Calling `Class.forName(hidden.getName())` to look up the created class | Hidden class name is not a binary name | Keep runtime references or design a named-class mechanism |
| Saving the `/0x...` suffix expecting to reload in another run | Name is generated at runtime, not a durable identifier | Store business IDs or class-generation config |
| Thinking missing `ClassDesc` means methods cannot be called | `MethodHandle` and `Lookup` work with the real `Class<?>` | Separate "nominal description" from "execution" |
| Hardcoding full `getName()` in unit tests | Generated suffix may vary | Assert `isHidden`, `Optional.empty`, or stable properties |
| Confusing `HiddenTemplate` with the hidden class defined from its bytecode | Two distinct `Class<?>` objects despite bytecode coming from one file | Check the `Class<?>` returned by `hiddenLookup.lookupClass()` |
| Defining a hidden class from the wrong package or with insufficient lookup rights | `defineHiddenClass` checks package and access privileges | Place bytecode in the same runtime package, use a valid lookup, handle real exceptions |

## 10. Self-Check Exercises

**Exercise 1.** `Class<?> hidden` is created via `Lookup.defineHiddenClass`. `hidden.isHidden()` is `true`. What is the value of `hidden.describeConstable().isPresent()`?

**Answer:** `false`. It returns `Optional.empty()` because there is no nominal descriptor for a hidden class.

**Exercise 2.** Given `Class<?> arrayType = hidden.arrayType();`, predict both expressions:

```java
arrayType.isHidden();
arrayType.describeConstable().isPresent();
```

**Answer:** Both are `false`. An array class is **not a hidden class**, yet an array type with a hidden element also cannot be described nominally.

**Exercise 3.** `hidden.descriptorString()` returns a non-empty string. Can you take that string and construct a corresponding `ClassDesc` via `ClassDesc.ofDescriptor(...)`?

**Answer:** No. For a hidden class, that is not a valid descriptor under the JVM field type descriptor grammar; the test example confirms `IllegalArgumentException`.

**Exercise 4.** Why can the program call `hiddenLookup.findStatic(hidden, ...)` while it cannot call `Class.forName(hidden.getName())`?

**Answer:** `Lookup` holds privileges/context and a reference to the real runtime `Class<?>`; `Class.forName` relies on a binary name to find the class, which hidden classes do not provide.

**Exercise 5.** A type-analysis function must handle both ordinary classes and hidden classes. Which is more reliable: checking `!clazz.isHidden()` and then calling `describeConstable().get()`, or inspecting the `Optional` directly?

**Answer:** Inspect the `Optional` directly, because `isHidden() == false` does not guarantee nominal describability—for instance, an array of a hidden class.

## Remember

**A hidden class can exist and execute at runtime without being nominally describable.** For a `Class<?>` representing a hidden class, `describeConstable()` returns `Optional.empty()`; the same applies to arrays whose element type is a hidden class. `getName()` and `descriptorString()` do not yield a valid binary name or `ClassDesc` to look up the hidden class again. When designing APIs and frameworks, handle the absence of a nominal descriptor as a normal case and clearly distinguish **symbolic description**, **runtime identity**, and **execution via Lookup/MethodHandle**.

### Official Java Documentation (Still Applicable)

- [OpenJDK JEP 371 — Hidden Classes (Java 15)](https://openjdk.org/jeps/371)
- [Java SE 17 — Class: Hidden Classes, describeConstable, descriptorString, isHidden](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Class.html)
- [Java SE 17 — MethodHandles.Lookup: defineHiddenClass](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html)
- [Java SE 17 — ClassDesc: nominal description and ofDescriptor](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/constant/ClassDesc.html)
- [Java SE 17 — Constable: Optional of nominal descriptor](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/constant/Constable.html)
