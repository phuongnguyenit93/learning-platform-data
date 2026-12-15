# Class.isHidden and Identifying Hidden Classes in Java

> **Context:** This lesson covers Java **hidden classes**, standardized in **Java 15** and still part of the official API in modern JDKs (such as Java 17, 21, and 25). It focuses on `Class.isHidden()`, how to accurately identify a hidden class, and why traits such as "anonymous," "nested," "synthetic," or special characters in the name cannot substitute for this check. Examples target JDK 17 or later without preview features or deprecated class-definition mechanisms.

## 1. What Is a Hidden Class?

A **hidden class** is a class or interface created by the JVM through the `MethodHandles.Lookup.defineHiddenClass(...)` API. It serves cases where classes must be generated and used at **runtime** without publishing them for other components to look up and link against using a conventional **binary name**.

Key foundational properties:

1. A hidden class is still a **real JVM class**. It has a corresponding `Class<?>`, can have fields, methods, constructors, and can extend classes or implement interfaces according to applicable JVM rules.
2. A hidden class is defined from **bytecode in class-file format**, typically generated or supplied by a framework/tool. Java has no source syntax like `hidden class Something` to declare one directly.
3. A hidden class **has no conventional binary name** for class-name linking from other classes' constant pools. It cannot be found using `Class.forName(...)` or `ClassLoader.loadClass(...)`.
4. The creator receives a `MethodHandles.Lookup` pointing to the hidden class; from it, `lookupClass()` retrieves the `Class<?>` for manipulation through permitted APIs.
5. The "hidden" attribute concerns **nominal discoverability and linking in the JVM**; it does **not** mean the class is encrypted, secure, invisible to debuggers, or exempt from access checks.

Hidden classes are useful for runtime code-generation tools such as certain lambda implementations, JVM languages, runtime frameworks, or systems needing many internal-only classes. Whether a given platform uses hidden classes is an implementation detail of that platform; **never assume every lambda or proxy is a hidden class**.

## 2. Official API: `Class.isHidden()`

In `java.lang.Class`, the method signature is:

```java
public boolean isHidden()
```

`isHidden()` returns `true` **if and only if** the `Class<?>` object represents a hidden class. This API has existed since Java 15 and remains supported in current JDKs.

Example:

```java
Class<?> type = String.class;
boolean hidden = type.isHidden(); // false
```

Here `String.class` is an ordinary class, so the result is `false`.

If you already hold an arbitrary object, you can inspect its `Class<?>`:

```java
static boolean hasHiddenRuntimeClass(Object value) {
    return value != null && value.getClass().isHidden();
}
```

The snippet above is an **illustrative method** meant to live inside a class. It checks the object's **direct runtime type**, not the static type declared for the variable. You cannot call `getClass()` on `null`; the example explicitly returns `false` for null inputs.

### What Do You Need to Identify?

| Question | Appropriate API | Meaning |
| --- | --- | --- |
| Is this class actually a hidden class? | `clazz.isHidden()` | Direct, official criterion |
| Is this an anonymous class declared in Java code? | `clazz.isAnonymousClass()` | Classifies **anonymous classes**, not hidden classes |
| Is this a class nested inside another class? | `clazz.isMemberClass()` | Classifies **member classes**, not hidden classes |
| Is this a local class inside a block/method? | `clazz.isLocalClass()` | Classifies **local classes**, not hidden classes |
| Does the class have the synthetic flag? | `clazz.isSynthetic()` | Reflects the synthetic flag; not synonymous with hidden |
| Is this an array class? | `clazz.isArray()` | Distinguishes arrays from ordinary classes/interfaces |
| Can the class be retrieved by a standard binary name? | `Class.forName(name)` | Performs name lookup; **cannot look up hidden classes** |

**Do not build hidden-class detection heuristics around guesses** like `getName().contains("$")`, `isSynthetic()`, or `isAnonymousClass()`. Those are distinct properties that can appear on ordinary classes.

## 3. How Does Hidden Differ from Anonymous, Local, Nested, and Private?

Commonly confused terms:

- **Member/nested class:** a class declared inside another class or interface, such as `Outer.Inner`. It can be `private` or `public`, and does not become hidden merely by being nested.
- **Local class:** a class declared inside a method or block. It may lack a canonical name, which does **not** make `isHidden()` return `true`.
- **Anonymous class:** a class created by an expression like `new Runnable() { ... }`. This is a Java language construct; the class file emitted by `javac` for an ordinary anonymous class is still **not hidden**.
- **Private/package-private class or member:** describes **access scope**, not hidden status.
- **Synthetic:** describes a class-file/reflection attribute, not the criterion for identifying a hidden class.
- **Hidden class:** a JVM mechanism for defining a class from bytecode via `Lookup.defineHiddenClass`, with corresponding name-linking restrictions.

Example of a member class:

```java
public class Outer {
    private static class Inner {
    }

    public static void main(String[] args) {
        System.out.println(Inner.class.isMemberClass());
        System.out.println(Inner.class.isHidden());
    }
}
```

Save to `Outer.java`, run `javac Outer.java`, then `java Outer`. Stdout:

```text
true
false
```

`Inner` is a **member class** of `Outer` with the `private` modifier; it is **not** a hidden class. Similarly, an anonymous class in standard Java syntax can satisfy `isAnonymousClass()==true` while `isHidden()==false`.

### Do Not Infer from `getCanonicalName() == null`

A hidden class has no **canonical name**, so `getCanonicalName()` returns `null`. However, **local classes** and **anonymous classes** also have no canonical name. Therefore:

```java
boolean notReliable = clazz.getCanonicalName() == null;
boolean correctCheck = clazz.isHidden();
```

This is a snippet assuming a declared `clazz` variable. `notReliable` is not a valid hidden-class check; `correctCheck` is what answers this lesson's question.

## 4. How Is a Hidden Class Created and Obtained?

The key API lives on `java.lang.invoke.MethodHandles.Lookup`:

```java
MethodHandles.Lookup defineHiddenClass(
        byte[] bytes,
        boolean initialize,
        MethodHandles.Lookup.ClassOption... options)
        throws IllegalAccessException
```

Core meaning:

- `bytes`: valid class-file data containing a class/interface definition. **Not** `.java` source code or a character array.
- `initialize`: whether the JVM should initialize the class immediately upon definition, per the API contract.
- `options`: options such as `NESTMATE` and `STRONG`. If no options are needed, call `defineHiddenClass(bytes, true)`.
- The result is a **new `Lookup` whose lookup class is the newly created hidden class**. Call `lookupClass()` to obtain the corresponding `Class<?>` object.
- `Lookup` enforces privilege checks; the method requires a lookup context with suitable privileges, and the class file must satisfy the lookup's package/runtime requirements. You cannot arbitrarily feed bytecode from any package into just any lookup.

Processing flow:

```text
class file bytes
      |
      v
MethodHandles.lookup()
      |
      v
lookup.defineHiddenClass(bytes, initialize, options...)
      |
      v
Lookup of the hidden class
      |
      +--> lookupClass() --> Class<?> --> isHidden() == true
      |
      +--> findStatic / findConstructor / ... to use permitted members
```

**Note:** Creating a hidden class from bytecode does not mean the original source class file also becomes hidden. If an ordinary class was already loaded from that same bytecode, defining a hidden class creates a **distinct class identity**. The JVM distinguishes them by class identity and how each class was defined.

### When Do `NESTMATE` and `STRONG` Matter?

Two official options:

| `Lookup.ClassOption` | Effect | Accurate Understanding |
| --- | --- | --- |
| `NESTMATE` | Creates the hidden class as a nestmate of the lookup class under JVM nest rules | Enables `private` access among nestmates when other conditions are met; **does not turn the hidden class into a source member class** |
| `STRONG` | Binds lifecycle strongly to the defining class loader like an ordinary class | When **omitted**, the hidden class can be unloaded independently when no live references remain; exact GC timing cannot be predicted |

These are details for code generators or frameworks. When you only want to **identify a hidden class**, you do not need to inspect these options; `Class.isHidden()` remains the right check.

## 5. Complete Java Example: Creating a Real Hidden Class

The following example uses **one source file** containing **two top-level classes**: the main runner class and a package-private template class. `javac` generates at least `HiddenClassDemo.class` and `ClassTemplate.class`. The program reads `ClassTemplate.class` into a `byte[]` and calls `Lookup.defineHiddenClass` to create **a new, genuinely hidden class**.

Put all of the following code into **`HiddenClassDemo.java`**. Keep both classes **in the same file** and run in the directory containing the compiled class files.

```java
import java.io.InputStream;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.reflect.Array;

public class HiddenClassDemo {
    static class MemberExample {
    }

    public static void main(String[] args) throws Throwable {
        // ClassTemplate.class is in the same package as HiddenClassDemo.
        byte[] classBytes;
        try (InputStream in = HiddenClassDemo.class
                .getResourceAsStream("ClassTemplate.class")) {
            if (in == null) {
                throw new IllegalStateException(
                        "Cannot find ClassTemplate.class");
            }
            classBytes = in.readAllBytes();
        }

        Class<?> ordinary = ClassTemplate.class;
        Class<?> member = MemberExample.class;

        Runnable anonymousObject = new Runnable() {
            @Override
            public void run() {
            }
        };
        Class<?> anonymous = anonymousObject.getClass();

        MethodHandles.Lookup hiddenLookup =
                MethodHandles.lookup().defineHiddenClass(
                        classBytes, true);
        Class<?> hidden = hiddenLookup.lookupClass();

        System.out.println("ordinary.hidden=" + ordinary.isHidden());
        System.out.println("member.hidden=" + member.isHidden());
        System.out.println("member.member=" + member.isMemberClass());
        System.out.println("anonymous.hidden="
                + anonymous.isHidden());
        System.out.println("anonymous.anonymous="
                + anonymous.isAnonymousClass());

        System.out.println("hidden.hidden=" + hidden.isHidden());
        System.out.println("hidden.sameAsOrdinary="
                + (hidden == ordinary));
        System.out.println("hidden.hasSlash="
                + hidden.getName().contains("/"));
        System.out.println("hidden.canonicalNull="
                + (hidden.getCanonicalName() == null));
        System.out.println("hidden.hasNominalDescriptor="
                + hidden.describeConstable().isPresent());

        boolean foundByName;
        try {
            Class.forName(hidden.getName());
            foundByName = true;
        } catch (ClassNotFoundException e) {
            foundByName = false;
        }
        System.out.println("hidden.foundByName=" + foundByName);

        MethodHandle answerMethod = hiddenLookup.findStatic(
                hidden, "answer", MethodType.methodType(int.class));
        int answer = (int) answerMethod.invokeExact();
        System.out.println("hidden.answer=" + answer);

        Class<?> arrayOfHidden =
                Array.newInstance(hidden, 0).getClass();
        System.out.println("array.hidden="
                + arrayOfHidden.isHidden());
        System.out.println("array.component.hidden="
                + arrayOfHidden.getComponentType().isHidden());
        System.out.println("primitive.hidden=" + int.class.isHidden());
    }
}

// Ordinary top-level template class providing bytecode to define a hidden class.
class ClassTemplate {
    static int answer() {
        return 42;
    }
}
```

### Compile and Run

The example uses `InputStream.readAllBytes()` (available in modern Java) and the hidden-class APIs standardized in Java 15. Use **JDK 17 or later**, such as JDK 21 or 25:

```bash
javac -encoding UTF-8 HiddenClassDemo.java
java HiddenClassDemo
```

**Exact stdout:**

```text
ordinary.hidden=false
member.hidden=false
member.member=true
anonymous.hidden=false
anonymous.anonymous=true
hidden.hidden=true
hidden.sameAsOrdinary=false
hidden.hasSlash=true
hidden.canonicalNull=true
hidden.hasNominalDescriptor=false
hidden.foundByName=false
hidden.answer=42
array.hidden=false
array.component.hidden=true
primitive.hidden=false
```

### Explanation of Output Lines

1. `ordinary.hidden=false`: `ClassTemplate.class` generated by `javac` and loaded normally by the runtime is **not hidden**.
2. `member.hidden=false` and `member.member=true`: a class declared **inside** another class is a member class, not a hidden class merely by nesting.
3. `anonymous.hidden=false` yet `anonymous.anonymous=true`: an anonymous class in source code has its own classification.
4. `hidden.hidden=true`: the class created via `defineHiddenClass` is genuinely a hidden class.
5. `hidden.sameAsOrdinary=false`: even though the hidden class was created from `ClassTemplate`'s bytecode, they are two classes with **different identities** in the JVM.
6. `hidden.hasSlash=true`: `Class.getName()` on a hidden class contains a `/` separating the class-file name and the JVM-assigned suffix. **Never hardcode the suffix** or assert against the full dynamic name in tests.
7. `hidden.canonicalNull=true`: a hidden class has no canonical name.
8. `hidden.hasNominalDescriptor=false`: `Class.describeConstable()` cannot create a nominal descriptor for a hidden class.
9. `hidden.foundByName=false`: `Class.forName(hidden.getName())` cannot find the hidden class. To work with it, retain the `Lookup`/`Class<?>` returned at definition time.
10. `hidden.answer=42`: a hidden class still has executable methods. The `MethodHandle` created via the hidden class's lookup invokes the `answer` method in the example.
11. `array.hidden=false` yet `array.component.hidden=true`: an **array class** whose element type is hidden does not itself become a hidden class; inspect `getComponentType()` when you need to check the element type.
12. `primitive.hidden=false`: `int.class` does not represent a hidden class.

**Important note:** The program intentionally **does not** print the full hidden class name because the runtime-generated suffix varies across runs and environments. Printing deterministic boolean properties keeps stdout reliably verifiable.

### If Reading the Class File Fails

The message `Cannot find ClassTemplate.class` indicates the program could not find the **resource** it needs. Ensure:

- You ran `javac HiddenClassDemo.java` to produce both `HiddenClassDemo.class` and `ClassTemplate.class`.
- You run with the directory containing `.class` files on the classpath, e.g., open a terminal in that directory and run `java HiddenClassDemo`.
- `HiddenClassDemo` and `ClassTemplate` stay in the same package. The example uses the **unnamed package** for learning simplicity, avoiding complex package directory layouts.
- If moving this into a packaged project, maintain the corresponding resource path and place the template class in the same runtime package as the lookup class. When packaging a JAR, make sure the template class file is included in the artifact.

This example uses bytecode from the template class file you just compiled, requiring no external bytecode-generation library.

## 6. Why Not Use `Class.forName` to Identify a Hidden Class?

`Class.forName(String)` is designed to **look up a class by binary name** using a class loader. Hidden classes are explicitly defined **not to participate in that nominal lookup mechanism**.

For an ordinary class:

```java
Class<?> ordinary = Class.forName("java.lang.String");
System.out.println(ordinary == String.class); // true
```

For the hidden class created in the program above:

```java
// hidden is the Class<?> obtained from hiddenLookup.lookupClass().
Class.forName(hidden.getName()); // cannot find the hidden class
```

The second line is an **illustration that intentionally causes `ClassNotFoundException`**; it is not code to call bare without exception handling.

Differences to remember:

| Target | Has `Class<?>`? | `isHidden()` | `Class.forName(getName())` |
| --- | --- | --- | --- |
| `String.class` | Yes | `false` | Found |
| Ordinary member class | Yes | `false` | Can be found by matching binary name |
| Anonymous class emitted by `javac` from Java syntax | Yes | `false` | Do not use it as a criterion for hidden |
| Hidden class via `defineHiddenClass` | Yes | `true` | **Cannot be found** |
| Array of a hidden class | Yes | `false` | Cannot be found by that array name; element type remains hidden |
| Primitive type like `int.class` | Yes | `false` | Primitive name `"int"` is not used as a binary name |

**Do not reason backward:** failure of `Class.forName(...)` **does not prove** a class is hidden; it also fails when the name is wrong, the class is missing from the classpath, the class loader does not see it, etc. Only `Class.isHidden()` on an existing `Class<?>` object directly answers the question.

## 7. Class-Name APIs: What Information Can Be Trusted?

`Class<?>` has several methods returning name information, but hidden classes follow special rules.

### `getName()`

Per the `Class.getName()` specification, for a hidden class the result has the form:

```text
N + "/" + suffix
```

where `N` is the binary name indicated by the source bytecode and `suffix` is assigned by the JVM. For instance, in one run it might look like:

```text
ClassTemplate/0x0000000800c00400
```

That is **only an illustrative example**, not a string guaranteed to appear verbatim in every run or every JVM. The suffix is unstable and **is not a name `Class.forName` can use**.

### `getCanonicalName()`

`hidden.getCanonicalName()` returns `null`. However, `getCanonicalName()==null` is **insufficient** to identify a hidden class, because local and anonymous classes also have no canonical name.

### `describeConstable()` and `descriptorString()`

- A hidden class has no **nominal descriptor**; therefore, `hidden.describeConstable()` returns `Optional.empty()`.
- `Class.descriptorString()` on a hidden class may return an informational string containing the special name and suffix, but the specification notes that the string is **not a normal field descriptor** usable to describe the class name nominally.
- Do not attempt to reconstruct a `ClassDesc` from a hidden class's name to retrieve the class by name; that goes against the design purpose of hidden classes.

| API | What Is It For? | Should It Be Used to Decide Hidden Status? |
| --- | --- | --- |
| `isHidden()` | Identify a genuine hidden class | **Yes, the official choice** |
| `getName()` | Provide runtime name information | No; contains a dynamic suffix |
| `getCanonicalName()` | Provide canonical name if one exists | No; many other class kinds also return `null` |
| `describeConstable()` | Attempt to produce a nominal descriptor | Semantically related, but does not replace `isHidden()` for classification |
| `isSynthetic()` | Check the class's synthetic flag | No; it is a different attribute |

## 8. Arrays with a Hidden Element Type: An Easily Missed Case

Per Java documentation, a **hidden class is not an array class**, yet it **can be the element type of an array**.

```java
Class<?> hiddenType = hiddenLookup.lookupClass();
Class<?> oneDimension =
        java.lang.reflect.Array.newInstance(hiddenType, 0).getClass();
```

This snippet assumes `hiddenLookup` has already been obtained from `defineHiddenClass` as in the complete program.

Results:

- `hiddenType.isHidden()` -> `true`.
- `oneDimension.isHidden()` -> `false`.
- `oneDimension.isArray()` -> `true`.
- `oneDimension.getComponentType().isHidden()` -> `true`.

If a task asks "is this type **or the innermost element type** of an array hidden?", walk the component types:

```java
static boolean hasHiddenElementType(Class<?> type) {
    while (type.isArray()) {
        type = type.getComponentType();
    }
    return type.isHidden();
}
```

This is an **illustrative method** placed inside a class, assuming `type` is non-`null`.

The method name is deliberate: it checks whether the **final element type** is hidden, without claiming the array class itself is hidden. For `String[]` or `int[][]`, it returns `false`; for `hiddenType[]`, it returns `true`.

Note that having a hidden element type also means the array does not have an ordinary binary name loadable via `Class.forName`.

## 9. Hidden Class Lifecycle and the `STRONG` Option

Hidden classes were created to support dynamic class-generation models where **many** temporary classes may exist.

- For a **default** hidden class (without `STRONG`), the JVM can unload the class when no references keep it alive, **even if its defining class loader remains alive**.
- When `ClassOption.STRONG` is chosen, the hidden class's lifecycle is strongly bound to its defining class loader like an ordinary class. As long as the loader stays alive, the hidden class will not unload weakly on its own.
- That is a lifecycle policy; it **does not** cause `isHidden()` to change from `true` to `false`.
- Garbage collection and class unloading are runtime-dependent behaviors; **never write tests** expecting a hidden class to be unloaded immediately after a specific operation.

Conceptual snippet for framework authors:

```java
MethodHandles.Lookup strongHidden =
        lookup.defineHiddenClass(
                classBytes,
                true,
                MethodHandles.Lookup.ClassOption.STRONG);
```

This **snippet requires valid `lookup` and `classBytes` variables** and is not a standalone program. Use `STRONG` when the architecture genuinely requires a strong lifecycle; do not enable it merely to test hidden status.

Similarly, `NESTMATE` does not change a hidden class's lookup-by-name behavior. It only establishes nest relationships and access privileges under JVM rules.

## 10. When Is `isHidden()` Useful in Applications?

### Runtime Analysis and Diagnostic Tools

When receiving a `Class<?>` object from a framework, you can classify it before logging or using reflection:

```java
static String classify(Class<?> type) {
    if (type.isHidden()) {
        return "hidden";
    }
    if (type.isArray()) {
        return "array";
    }
    if (type.isAnonymousClass()) {
        return "anonymous";
    }
    if (type.isLocalClass()) {
        return "local";
    }
    if (type.isMemberClass()) {
        return "member";
    }
    return "ordinary-or-other";
}
```

This is an **illustrative method**, not an exhaustive taxonomy of every Java class kind. The branch order reflects reporting priority rather than implying these properties form a mutually exclusive mathematical partition. Never try to force a runtime class into a category by parsing its name string.

### Dynamic Code-Generation Tools

A system generating method handles or bytecode can keep a `Lookup` on the defined class and use `isHidden()` as a post-definition check. Keeping the proper `Class<?>`/`Lookup` allows direct manipulation without looking up the class by name.

### Testing Internal Behavior

For a framework whose **public contract** specifies that it creates a hidden class, tests can assert `generatedClass.isHidden()`. However, never hardcode tests asserting that **every lambda expression** or **every proxy** is implemented as a hidden class: that may be an implementation detail that varies across runtimes, versions, or compilation strategies.

### Do Not Use as a Security Mechanism

A hidden class is **not a sandbox**. With an appropriate `Class<?>` or `Lookup`, code can still inspect or use metadata and methods under granted privileges. Control bytecode inputs, `Lookup` capabilities, access permissions, and module/class-loader boundaries as independent design concerns.

## 11. Common Mistakes and Misconceptions

| Mistake | Why It Is Wrong | How to Handle |
| --- | --- | --- |
| `isAnonymousClass()==true` means hidden | Anonymous is a Java declaration concept; hidden is a JVM class-creation mechanism | Use `isHidden()` |
| A `private static class` is hidden | `private` and nested relate only to access scope/source structure | Check `isHidden()` separately |
| Having `$` in `getName()` means hidden | Ordinary nested/anonymous names can contain `$` | Do not guess from the name |
| `getCanonicalName()==null` proves hidden | Anonymous and local classes also often return `null` | Use `isHidden()` |
| `Class.forName(...)` failing proves it is hidden | Many other reasons cause name lookups to fail | Hold the real `Class<?>` and call `isHidden()` |
| Thinking `Class.forName(hidden.getName())` works | Hidden names are not binary names for normal lookup | Use `Lookup.lookupClass()` and retain references |
| An array of a hidden class is also hidden | `isHidden()` on an array class returns `false` | Check `getComponentType()` if needed |
| Saving the hidden name as a persistent identifier | Name suffixes are runtime-assigned and unstable for name lookup | Store application-level IDs instead of runtime names |
| Thinking calling `defineHiddenClass` grants access to any package | Lookup has privilege scope; bytecode must match the runtime package and class-file rules | Use an appropriately privileged lookup and valid bytecode |
| Thinking a hidden class must live as long as its class loader | By default it can unload independently; `STRONG` changes the lifecycle link | Choose lifecycle by design and avoid asserting GC timing |
| Thinking `isHidden()` prevents code from being seen | Hidden only governs name-based linking and lookup | Apply standard security mechanisms separately |
| Printing the dynamic name and asserting a 100% exact string match | Suffixes can change on each run | Assert booleans and specified properties instead of hardcoding suffixes |

### Common Errors When Using `defineHiddenClass`

- **Missing template class file:** `getResourceAsStream(...)` returns `null`. Check resources and classpath.
- **Invalid bytecode:** malformed class file or fails JVM verification rules; inspect the actual runtime error message.
- **Insufficient lookup privileges:** may throw `IllegalAccessException`; supply the proper lookup under your access design.
- **Package mismatch:** class file's package does not match the lookup; align the source package and bytecode generation rather than trying to bypass checks with unrelated privileges.
- **Accidentally creating an ordinary class:** calling `ClassLoader.defineClass` or loading a class file from the classpath does not create a hidden class. When you want a hidden class, use `Lookup.defineHiddenClass`.
- **Assumptions about class identity:** identical bytecode does not guarantee the same `Class<?>`; each hidden-class definition call can create a distinct class identity.

## 12. Self-Check Exercises with Answers

**Exercise 1.** Given `String.class`, `int.class`, and `String[].class`, does `isHidden()` return `true` for any of them?

**Answer:** None of them. All three calls return `false`.

**Exercise 2.** Does a class declared `private static class Helper` inside another class have `isHidden()==true`?

**Answer:** Not merely from `private static`. It is a member class; `isHidden()` is only `true` if the specific runtime class was actually defined as a hidden class.

**Exercise 3.** Why is `hidden.getCanonicalName()==null` insufficient as an identification check?

**Answer:** Because local and anonymous classes can also lack canonical names. You must use `hidden.isHidden()`.

**Exercise 4.** What return type does `Lookup.defineHiddenClass(bytes, true)` produce, and how do you get the class object?

**Answer:** It returns `MethodHandles.Lookup`; call `lookupClass()` on that lookup to obtain the `Class<?>` representing the hidden class.

**Exercise 5.** Is a hidden class created from `ClassTemplate.class` bytecode equal to `ClassTemplate.class` when comparing identity with `==`?

**Answer:** No. They are two distinct class identities, even though their bytecode may originate from the same class file.

**Exercise 6.** Can `Class.forName(hidden.getName())` retrieve a hidden class?

**Answer:** No. Hidden classes are not looked up by binary name through `Class.forName` or `ClassLoader.loadClass`; retain the `Class<?>` and `Lookup` from definition time.

**Exercise 7.** An array has a hidden element type. What are `arrayClass.isHidden()` and `arrayClass.getComponentType().isHidden()`?

**Answer:** `false` and `true`. The array class itself is not a hidden class, yet its component type can be hidden.

**Exercise 8.** Does `ClassOption.STRONG` cause `isHidden()` to return `false`?

**Answer:** No. It only changes lifecycle/unloading binding with the class loader and does not alter the hidden nature of the class.

### Checklist

- [ ] I understand a hidden class is a JVM class defined via `Lookup.defineHiddenClass(...)`.
- [ ] I use `Class.isHidden()` for **direct identification**, without guessing from names or other properties.
- [ ] I distinguish hidden classes from anonymous, member, local, private, and synthetic classes.
- [ ] I know how to obtain a hidden class's `Class<?>` via `Lookup.lookupClass()`.
- [ ] I understand why `Class.forName(hidden.getName())` cannot find a hidden class.
- [ ] I understand the name has a dynamic suffix and should not be stored or hardcoded as an identifier.
- [ ] I know a hidden class can be an array's element type while the array class itself is not hidden.
- [ ] I understand `NESTMATE` and `STRONG` at a practical level and do not confuse them with `isHidden()`.
- [ ] I can compile, run the example, and explain every line of stdout.

## Official Sources

1. [Oracle Java SE 25 — `Class` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html): `isHidden()`, **Hidden Classes** section, `getName()`, `getCanonicalName()`, `describeConstable()`, array classes.
2. [Oracle Java SE 25 — `MethodHandles.Lookup`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): `defineHiddenClass(byte[], boolean, ClassOption...)`, returned `Lookup`, and access requirements.
3. [Oracle Java SE 25 — `MethodHandles.Lookup.ClassOption`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.ClassOption.html): meaning of `NESTMATE` and `STRONG`.
4. [OpenJDK JEP 371 — Hidden Classes](https://openjdk.org/jeps/371): design officially implemented since Java 15, motivation, and naming/loading rules.
5. [Java Virtual Machine Specification 25](https://docs.oracle.com/javase/specs/jvms/se25/html/index.html): class files, type identity, and JVM linking rules.

**Remember:** `Class.isHidden()` is the definitive check for a **genuinely hidden runtime class**. Dynamic names, `private`, anonymous/local/member, or synthetic flags are not equivalent indicators. To test it in practice, define a hidden class via `MethodHandles.Lookup.defineHiddenClass`, keep its `Lookup`, and check `lookupClass().isHidden()`.
