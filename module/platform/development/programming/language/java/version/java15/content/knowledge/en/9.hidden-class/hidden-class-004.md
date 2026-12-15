# Hidden Classes: Restrictions on Referencing by Name from Other Classes' Bytecode

> **Java 15 Context:** JEP 371 introduced **hidden classes** in JDK 15. This is a stable, public JVM/API feature that remains present in modern JDKs. This lesson focuses on the core rule: **a hidden class cannot be referenced by name via another class's constant pool**, yet it can still be used **indirectly** through instances, interfaces, `Class<?>`, reflection, and method handles.

## 1. The Problem: Why Does Bytecode Normally Need Class Names?

In ordinary Java, you can write:

~~~java
Worker worker = new Worker();
worker.run();
~~~

This is **illustrative code**, assuming an accessible `Worker` class exists. When compiled, the bytecode uses **symbolic references** to the required types and members. For example:

- The `new` instruction needs a class type reference that can be resolved.
- `checkcast` and `instanceof` check types encoded in the constant pool.
- `getfield`, `putfield`, `invokevirtual`, `invokestatic`, and similar instructions resolve member references using symbolic information.
- Field, parameter, return type, or superclass/superinterface descriptors in a class file can also mention type names.

These references rely on the **internal form of a binary name** — for example, binary name `com.example.Worker` is written internally as `com/example/Worker`. The JVM uses that name and the class loader context to resolve the reference to the target class.

A **named class** is identified by a valid binary name. Thus, bytecode in other classes can contain symbolic references to it, provided visibility, access, module, loader, and linking rules are satisfied.

**A hidden class differs fundamentally:** its runtime name is **not a binary name**, so it cannot be used to form a valid symbolic reference from another class's constant pool.

## 2. Defining a Hidden Class Under the Current API

A hidden class is a class or interface defined via the API:

~~~java
MethodHandles.Lookup.defineHiddenClass(
        byte[] bytes,
        boolean initialize,
        MethodHandles.Lookup.ClassOption... options
)
~~~

This method belongs to `java.lang.invoke.MethodHandles.Lookup` and has been available since Java 15. It accepts the **bytes of a valid class file**, creates a new class at runtime, and returns a **`MethodHandles.Lookup` pointing to the newly created class**.

Unlike the traditional `ClassLoader.defineClass` approach for creating named classes, `defineHiddenClass` creates a runtime class that can exist and execute without **being registered for other classes to find by binary name**.

Properties to remember:

1. A hidden class has a **real class identity** in the JVM and can have fields, methods, constructors, and instances.
2. The class has a **`Class<?>` object**, and reflection APIs can inspect it.
3. `Class.isHidden()` returns `true`.
4. `Class.getName()` returns a special name string containing a forward slash `/` and a runtime suffix; that string is **not a binary name**.
5. You cannot look up a hidden class using `Class.forName(...)`, `ClassLoader.loadClass(...)`, or `Lookup.findClass(String)` solely from its name string.
6. **Another class cannot mention the hidden class via a constant pool entry**, regardless of whether the hidden class has `public` methods or was created from bytes of an originally `public` class.

This is a **restriction on nominal/symbolic referencing by name**; it should not be misread as "a hidden class has no display name," "has no `Class` object," "cannot have instances," or "its methods cannot be called at all."

## 3. Why Can It Not Be Referenced from Another Class's Constant Pool?

### 3.1. Binary Name and Runtime Name Are Not the Same

Suppose an initial template class has the binary name:

~~~text
sample.TaskTemplate
~~~

When defined as a hidden class, the runtime may assign a name similar to:

~~~text
sample.TaskTemplate/0x...
~~~

The `0x...` part is a **runtime-dependent suffix** shown only for illustration; never hardcode or predict its exact value.

Rules:

- An ordinary class's binary name uses a qualified form, such as `sample.TaskTemplate`.
- Constant pools and class descriptors use the internal form of valid binary names.
- The name returned by `Class.getName()` for a hidden class contains a suffix separated by `/` and **is not a valid binary name**.
- Because a hidden class has no binary name, there is no valid internal class name that **another class** can place in a `CONSTANT_Class_info` entry to resolve to that specific hidden class.

Consequence: **you cannot take `getName()` of a hidden class and embed it in another class's constant pool for the JVM to resolve as a named class.** The runtime name is for observation and debugging; it is not a "public address" to the class.

### 3.2. Forms of Name-Based References That Are Restricted

Another class **cannot use a hidden class as a symbolically named target** in:

| Location in Another Class's Source/Bytecode | Why a Hidden Class Cannot Be Placed Here |
| --- | --- |
| `new HiddenType` | `new` uses a symbolic class reference; a hidden class has no binary name to resolve |
| `checkcast HiddenType` / `instanceof HiddenType` | The target type must be represented as a symbolic reference in the calling class |
| `HiddenType.class` | A class literal requires a symbolic class entry |
| Declaration `HiddenType field;` | A field descriptor cannot identify a hidden class by binary name |
| Parameter `m(HiddenType value)` | Another class's method descriptor cannot validly encode a hidden class name |
| Return type `HiddenType m()` | Same restriction on method descriptors |
| `extends HiddenType` / `implements HiddenInterface` | Another class's supertype/superinterface must be recorded using a symbolic name |
| Direct member invocation with declaring type `HiddenType` | Symbolic owner references in bytecode cannot be a hidden class |

This is a **class-file/JVM-level rule**, not merely a missing `import`, missing `public`, or Java source visibility error. Even if you hold the hidden class's `Class<?>` object, that still does not create a **binary name** for the compiler or JVM to resolve the items above.

### 3.3. "Another Class" and the Hidden Class Itself Are Different Contexts

The JVM still loads, links, and executes bytecode **inside the hidden class itself**. `defineHiddenClass` follows a class-creation pipeline that resolves the hidden class's own valid references; do not conclude that a hidden class cannot execute a `new` instruction, call its own methods, or implement an interface.

The rule being studied is: **another class/interface cannot identify a hidden class via that other class's constant pool**. This is the exact boundary to state clearly.

## 4. Not Discoverable by Name Does Not Mean Unusable

Hidden classes are typically used **indirectly**. A framework can:

1. Generate or obtain bytes describing the class to define dynamically.
2. Call `lookup.defineHiddenClass(...)` and retain the returned `Lookup` or `Class<?>`.
3. Use `Lookup.findConstructor`, `findStatic`, `findVirtual`, method handles, or reflection with appropriate access rights to instantiate it and invoke its behavior.
4. Expose the instance as `Object` or through an **ordinary interface/superclass** known to the calling class.
5. Invoke methods through that ordinary interface.

For example, a hidden class implements `Runnable`. The caller's bytecode can contain the type `java.lang.Runnable` and execute `Runnable.run()` on the hidden class instance. That is **not** a symbolic name reference to the hidden class; the JVM performs a virtual dispatch through the known interface.

Model:

~~~text
Host.class (named class)
    |
    | reads bytes of a template class
    v
Lookup.defineHiddenClass(bytes, ...)
    |
    v
Lookup + Class<?> of the hidden class
    |
    | findConstructor(...) -> MethodHandle -> instance
    v
Runnable task = (Runnable) instance
    |
    | invokeinterface Runnable.run
    v
run() method on the hidden class instance
~~~

In `Host`'s class file, the type used for invocation is **`java/lang/Runnable`**, not the hidden class's special name.

## 5. Runnable Example: Defining a Hidden Class and Calling It Indirectly via Runnable

The example uses **two standalone source files** in the **same directory and default package**, avoiding external bytecode-generation libraries. Name the files exactly as shown below.

### File 1: `TaskTemplate.java`

~~~java
public class TaskTemplate implements Runnable {
    public TaskTemplate() {
    }

    @Override
    public void run() {
        System.out.println("Hidden task ran");
    }
}
~~~

This is an **ordinary template class** compiled into `TaskTemplate.class`. The goal is to use **the bytes of that class file** to define **a second, hidden class** with equivalent behavior. The two runtime classes have **distinct identities**, even though they share the same source bytes.

### File 2: `HiddenClassBoundaryDemo.java`

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.nio.file.Files;
import java.nio.file.Path;

public class HiddenClassBoundaryDemo {
    public static void main(String[] args) throws Throwable {
        byte[] classBytes =
                Files.readAllBytes(Path.of("TaskTemplate.class"));

        MethodHandles.Lookup hiddenLookup =
                MethodHandles.lookup()
                        .defineHiddenClass(classBytes, true);

        Class<?> hiddenType = hiddenLookup.lookupClass();

        System.out.println("isHidden: " + hiddenType.isHidden());
        System.out.println("nameHasSlash: "
                + hiddenType.getName().contains("/"));
        System.out.println("canonicalNameNull: "
                + (hiddenType.getCanonicalName() == null));

        try {
            Class.forName(hiddenType.getName());
            System.out.println("byName: found");
        } catch (ClassNotFoundException expected) {
            System.out.println("byName: not-found");
        }

        MethodHandle constructor = hiddenLookup.findConstructor(
                hiddenType, MethodType.methodType(void.class));

        Runnable task = (Runnable) constructor.invoke();
        System.out.println("instanceHidden: "
                + task.getClass().isHidden());
        task.run();

        Class<?> ordinaryType = Class.forName("TaskTemplate");
        System.out.println("ordinaryClassHidden: "
                + ordinaryType.isHidden());
        System.out.println("distinctClass: "
                + (hiddenType != ordinaryType));
    }
}
~~~

This is a **complete Java program** using public APIs. `main` declares `throws Throwable` because the method handle call `invoke()` can throw `Throwable`.

### Compile and Run

Open a terminal in the exact directory containing both files:

~~~bash
javac TaskTemplate.java HiddenClassBoundaryDemo.java
java HiddenClassBoundaryDemo
~~~

**Exact stdout on a supported JDK 17+:**

~~~text
isHidden: true
nameHasSlash: true
canonicalNameNull: true
byName: not-found
instanceHidden: true
Hidden task ran
ordinaryClassHidden: false
distinctClass: true
~~~

Analyzing each output line:

1. `isHidden: true` confirms the class created by `defineHiddenClass` is hidden.
2. `nameHasSlash: true` shows the runtime name has a form that is not a binary name; the program does not rely on the dynamic suffix so stdout remains deterministic.
3. `canonicalNameNull: true` reflects that hidden classes have no canonical name in the Java source naming model.
4. `byName: not-found`: passing the **hidden class's own runtime name** to `Class.forName` cannot look it up.
5. `findConstructor` creates a method handle using **`Class<?> hiddenType`**; the method handle allows instantiating the class even though it cannot be identified via the caller's constant pool.
6. The instance is cast to `Runnable` (an interface with a normal binary name), because the template implements that interface. `task.run()` executes the hidden instance's code.
7. `Class.forName("TaskTemplate")` finds the **ordinary named class** from `TaskTemplate.class` on the classpath. That is **not** the hidden class created by `defineHiddenClass`, hence `ordinaryClassHidden: false` and `distinctClass: true`.

**Key takeaway:** having `TaskTemplate.class` on disk keeps the demo simple, yet the newly created hidden class built from its bytes is **not** the ordinary `TaskTemplate` class that the class loader finds by name. Having a similarly named template **does not expose** the hidden class's identity.

### Execution Prerequisites and Environment Errors

- Run both `javac` and `java` in the same directory so `Path.of("TaskTemplate.class")` finds the file. Running from another directory may cause `NoSuchFileException`; that is a demo path error, not a limitation of hidden classes.
- `Lookup.defineHiddenClass` requires a lookup with appropriate **full privilege access**, and the bytes must describe a class in the **same runtime package** as the lookup class. Both classes in the example are in the **unnamed package**, satisfying that condition. In packaged projects, place the host and template in the same package and read bytes from the appropriate path.
- Use a supported JDK 17+ with security updates. The API was introduced in Java 15 and does not require `--enable-preview`.
- Use only **trusted, validated bytes**; runtime class creation is a powerful capability, and arbitrary user-submitted bytes should not be fed into the application.

You can check Java 15 source/API compatibility on a newer JDK that still supports that target:

~~~bash
javac --release 15 TaskTemplate.java HiddenClassBoundaryDemo.java
~~~

This checks source and API compatibility with Java 15. Execution still depends on the actual runtime JDK and configuration.

## 6. At the Bytecode Level: What Appears and What Does Not?

The JDK's `javap` tool lets you inspect bytecode:

~~~bash
javap -c HiddenClassBoundaryDemo
javap -v HiddenClassBoundaryDemo
~~~

Exact output may vary by compiler version; **do not hardcode constant pool indices or exact instruction encodings**. What you can verify conceptually:

- Calls to `MethodHandles.Lookup.defineHiddenClass`: a standard public API call with a normal class and descriptor.
- Calls to `MethodHandle.invoke`/`Lookup.findConstructor`: the runtime path operating through `Class<?>`, `Lookup`, and `MethodHandle` objects.
- Cast to `Runnable` and call to `Runnable.run`: the encoded type is **`java/lang/Runnable`**.
- String literals `"TaskTemplate.class"` and `"TaskTemplate"` in source are **the path/name of the ordinary template class**. They are not the JVM-generated name of the hidden instance.
- The hidden class name with its runtime suffix only exists **after** `defineHiddenClass` runs; the caller cannot compile a symbolic `CONSTANT_Class` entry identifying that hidden type.

You can imagine the following Java snippet, though it is **not compilable source code**:

~~~text
// Pseudocode: HiddenRuntimeType is not a valid type name.
HiddenRuntimeType object = new HiddenRuntimeType();
~~~

Even if you substituted the string returned by `hiddenType.getName()`, it would not become a Java binary name, and **another class's** class file has no valid symbolic reference to this hidden class.

## 7. Deeper Explanation: Same Bytecode, Different Runtime Identity

From the example, there are two classes:

~~~text
TaskTemplate (named class)
TaskTemplate/0x... (hidden class, illustrative name only)
~~~

Do not assume "same class file bytes must mean the same runtime class." To the JVM, **the identity and how the class is defined** are what matter. `defineHiddenClass` creates a new definition even when input bytes come from a template.

Comparison:

| Property | Named `TaskTemplate` | Hidden Version Created from `TaskTemplate.class` |
| --- | --- | --- |
| Has `Class<?>` object | Yes | Yes |
| `Class.isHidden()` | `false` | `true` |
| Has binary name for referencing from other classes | Yes | **No** |
| Found by `Class.forName("TaskTemplate")` | Yes, if classpath/loader match | **No**, that finds the named class if present |
| Found by `Class.forName(hiddenType.getName())` | Not applicable as a named-template lookup | **No** |
| Can implement `Runnable` | Yes | Yes |
| Instance can be cast to `Runnable` | Yes | Yes |
| Uses `hiddenLookup.findConstructor(hiddenType, ...)` | Not needed for the named example | Yes, given sufficient lookup privileges |
| Target of constant pool reference in another class | Possible | **Impossible by name** |

Why is `Runnable` a sensible bridge? The hidden class can implement a **pre-known interface**. Other classes reference that interface by its binary name `java.lang.Runnable`, emit standard interface bytecode instructions, and the JVM dispatches to the actual object's method.

Therefore, the statement "a hidden class cannot be used directly by another class's bytecode" must be understood as **cannot be identified directly by symbolic reference**. It does **not** forbid another class's bytecode from invoking `Runnable.run()` on a hidden class instance.

## 8. Reflection, Method Handles, and Access Control Limits

### 8.1. Method Handles

The `Lookup.defineHiddenClass` API returns a `Lookup` whose lookup class is the **newly created hidden class**. This gives a framework the natural **capability** to find constructors, methods, or fields via the `Class<?>` object:

~~~java
// Illustrative snippet; assumes hiddenLookup and hiddenType already exist:
java.lang.invoke.MethodHandle runHandle =
        hiddenLookup.findVirtual(
                hiddenType,
                "run",
                java.lang.invoke.MethodType.methodType(void.class));
~~~

The statement above **creates a method handle at runtime**. No `HiddenType` appears in Java source; `hiddenType` is a variable holding `Class<?>`. Handle lookup still undergoes `Lookup` access checks and signature matching; "hidden" does not mean all members are automatically callable from any context.

### 8.2. Reflection

Given the hidden class's `Class<?>`, code can query eligible metadata/methods via reflection, for example:

~~~java
// Illustrative snippet inside a method:
java.lang.reflect.Method method =
        hiddenType.getDeclaredMethod("run");
~~~

Invoking a method reflectively still has to pass **access checks** and relevant module restrictions. `Class.forName` **cannot** be used to obtain a hidden class's `Class<?>` from a name string; the `Class<?>` object must come from `Lookup`, an existing instance, or an API that already holds the reference.

### 8.3. Special Name Is Not a System Identifier Key

Do not use `hiddenType.getName()` as a name to:

- Reload the class in another execution session.
- Register the class in dependency injection configuration under the assumption it is a stable binary name.
- Generate another class file that `extends`/`implements` or directly uses the hidden type in a field or return type.
- Construct `ClassDesc.of(name)` assuming a hidden class can be described by a standard nominal descriptor.

Retain **runtime handles** or well-designed interfaces instead of relying on runtime suffixes.

## 9. `NESTMATE` and `STRONG` Do Not Lift Name Restrictions

`defineHiddenClass` supports options via `MethodHandles.Lookup.ClassOption`:

- **`NESTMATE`:** makes the hidden class a nestmate of the original lookup class under JVM rules, permitting private access via nestmate rules when conditions are met.
- **`STRONG`:** establishes a strong relationship with the defining loader, affecting when the hidden class can be unloaded.

These options address **access rights** and **lifecycle**, and do not turn a hidden class into a named class. Regardless of whether `NESTMATE` or `STRONG` is specified, another class's constant pool still **cannot record a symbolic reference by name** to that hidden class.

Do not assume "hidden always unloads immediately": reclamation still depends on whether any instances, `Class<?>`, method handles, lookups, or other references remain reachable, as well as GC decisions. `STRONG` changes lifecycle binding; it is not a switch allowing a hidden class to be used as a type in source code.

## 10. Suitable Practical Applications

**Dynamic code generation for frameworks/runtimes:** hidden classes are useful when a tool needs to generate classes to execute internal behavior without **creating a type that other classes reference by a stable name**. Frameworks can retain method handles or return instances implementing a known interface.

**Supporting temporary behavioral objects:** hiding the name prevents dynamically generated classes from becoming part of a nominal API; unloading can also be more favorable in suitable scenarios. Hidden classes should not be treated as a general-purpose API for ordinary applications.

**Limiting implementation detail leakage:** code using hidden classes typically exposes only interfaces or public methods at the product-design level. However, the restriction **disallowing symbolic references** is not a sandbox, encryption, or complete security mechanism. Anyone holding `Class<?>` or a reference can still inspect and interact with it within allowed permissions.

**Lambdas and runtimes:** some JDK implementations use hidden classes to back lambda class-generation mechanisms. This is an implementation detail subject to change; in application code, program against the language contracts of lambdas and functional interfaces rather than the name or structure of generated classes.

## 11. Distinguishing Hidden Classes from Similar-Sounding Concepts

| Concept | Can Other Classes Symbolically Reference It by Name? | Key Difference |
| --- | --- | --- |
| `public` named class | Yes, if access/module/loader allow | Has a stable binary name |
| Package-private named class | Possible within valid access scope | Still has a binary name; restriction is access control |
| Compiled nested/private class | Has a binary name in the class file; usage depends on access rights | `private` is not equivalent to `hidden` |
| Anonymous/local class from Java code | Compiler still emits runtime/class-file class representations via standard mechanisms; not automatically hidden | "No name written in source" does not mean "no binary name" |
| **Hidden class** via `defineHiddenClass` | **No, from other classes' constant pools** | Runtime name is not a binary name; used indirectly |
| Class loaded via custom `ClassLoader` | Possible if it is a named class with binary name and matching loader | A custom loader alone does not make a class hidden |

An important confusion: a **private class** may fail access checks, yet its type can still be expressed by a binary name in valid bytecode. A hidden class imposes a stronger, fundamentally different constraint: **there is no binary name for other classes to use as a symbolic reference**.

## 12. Common Mistakes and Fixes

| Wrong Assumption or Action | Consequence | Fix |
| --- | --- | --- |
| "A hidden class has no `Class<?>` object" | Misunderstands how the API returns a reference | Use `hiddenLookup.lookupClass()` |
| Calling `Class.forName(hiddenType.getName())` expecting to find it | `ClassNotFoundException` | Keep `Class<?>`/`Lookup` or an interface |
| Treating `getName()` as a binary name to write into another class file | Cannot resolve the hidden type via constant pool | Never use the runtime name as a symbolic type name |
| "Cannot reference by name means cannot instantiate" | Overlooks method handles and reflection | Use `Lookup.findConstructor` with valid privileges |
| Thinking `Runnable.run()` on a hidden instance is "directly referencing the hidden class" | Confuses symbolic reference with runtime dispatch | Bytecode invokes the `Runnable` interface |
| Assuming `public` or `NESTMATE` makes the class named | Confuses access control with identity/naming | Separate symbolic naming, privileges, and lifetime |
| Using `new TaskTemplate()` thinking it creates a hidden instance | Creates a **named instance**, not the hidden class defined from bytes | Obtain instances via the hidden class's `Lookup`/method handle |
| Reading `TaskTemplate.class` from the wrong directory | `NoSuchFileException` | Use the right working directory or resource path |
| Defining a hidden class from bytes in a different package than the lookup | Violates API constraints | Use a valid lookup and template in the same runtime package |
| Relying on a specific hidden class name/suffix in tests | Brittle, runtime-dependent tests | Assert `isHidden` and specified properties |
| Treating hidden classes as a sandbox for untrusted code | Dynamic code risks remain | Vet code/bytes and runtime privileges; use real security boundaries |

## 13. Exercises and Answers

**Exercise 1.** Why can't another class's bytecode use `new` with a hidden class, even if it holds the string from `getName()`?

**Answer:** `new` uses a symbolic class reference in the constant pool. A hidden class has no valid binary name for that reference; the `getName()` string carries a runtime suffix and does not become a resolvable class name just by copying it into another class file.

**Exercise 2.** A hidden class instance implements `Runnable`. Can it be cast to `Runnable` and have `run()` invoked?

**Answer:** Yes, if the object actually implements `Runnable`. The bytecode references the name **`java.lang.Runnable`**, and the JVM dispatches to the object's implementation at runtime.

**Exercise 3.** `Class.forName("TaskTemplate")` finds a class and `isHidden()` is `false`. Does this prove `defineHiddenClass` failed?

**Answer:** No. It only proves that the **named class** `TaskTemplate` was found by the classpath/loader. The hidden class created from the same bytes is **a different class**; inspect the `Class<?>` object provided by the returned `Lookup`.

**Exercise 4.** Does passing the `NESTMATE` option to `defineHiddenClass` allow another class's code to declare a field directly typed as the hidden class?

**Answer:** No. `NESTMATE` pertains to private access among nestmates, and does not provide a binary name for writing a field descriptor.

**Exercise 5.** Can `MethodType`/`MethodHandle` use a hidden class's `Class<?>` at runtime?

**Answer:** Yes, with appropriate privileges and matching signatures. `MethodType`/method handles can hold runtime type objects directly without requiring another class to have a symbolic entry identifying the hidden class by binary name.

**Exercise 6.** What does a hidden class offer a framework that a dynamically created named class does not fully satisfy?

**Answer:** It allows a framework to create executable classes without supplying a binary name for other classes to reference symbolically, while also offering API-controlled lifecycle and access options. This is an architectural choice; do not apply it merely to "hide" code.

## 14. Checklist When Reading Code/Bytecode

When encountering an example or tool using hidden classes, ask in sequence:

1. **Which API created the class?** `Lookup.defineHiddenClass` creates a hidden class; `ClassLoader.defineClass` and `Lookup.defineClass` typically create named classes under their own contracts.
2. **What is being held?** A byte array, `Lookup`, `Class<?>`, `MethodHandle`, instance, or only a name string? A name string alone is not enough to look up a hidden class.
3. **What kind of call path is used?** Direct call against a symbolic owner/type in the constant pool, or via method handles/reflection/ordinary interfaces?
4. **At which layer does a limitation occur?** Missing binary name, insufficient lookup privileges, package mismatch in class bytes, or wrong file path?
5. **Why is hidden needed?** Generating dynamic behavior behind a framework contract, avoiding exposing a nominal API, managing lifecycle; if an application only needs an ordinary class, this technique is unnecessary.
6. **Is there any dependency on implementation details?** Never hardcode runtime suffixes or assume fixed name formats or immediate GC unloading.

This helps separate **symbolic naming errors** from **access-privilege errors** and **runtime execution errors**, which are often mistakenly lumped together.

## 15. Still-Applicable Official Documentation

- **JEP 371 — Hidden Classes (Java 15):** https://openjdk.org/jeps/371
- **Java SE 21 — `java.lang.Class`, Hidden Classes section:** https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Class.html
- **Java SE 21 — `MethodHandles.Lookup.defineHiddenClass`:** https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html#defineHiddenClass(byte%5B%5D,boolean,java.lang.invoke.MethodHandles.Lookup.ClassOption...)
- **Java Virtual Machine Specification — Constant Pool, Class and Interface Resolution:** https://docs.oracle.com/javase/specs/jvms/se21/html/jvms-5.html
- **JDK 15 Release Notes — JEP 371 Hidden Classes:** https://www.oracle.com/java/technologies/javase/15-relnote-issues.html

**Core takeaway:** a hidden class **cannot be named as a target in another class's constant pool** because it **has no binary name**. It remains a real JVM class with a `Class<?>`, instances, and members; other code can use it **indirectly** through references, interfaces, reflection, and method handles under valid permissions. Distinguishing these two ideas clearly is the right way to understand JEP 371 in Java 15 and modern JDKs.
