# Distinguishing Hidden Classes from Ordinary Classes and Anonymous Classes (Java 15+)

## Objectives

Accurately distinguish three concepts: **ordinary/named class**, **anonymous class (in Java syntax)**, and **hidden class (at the JVM level)**. Understand how they are created, identified, loaded, accessed, and used; know why the term "anonymous" does not mean "hidden"; and practice using the **MethodHandles.Lookup.defineHiddenClass(...)** API together with **Class.isHidden()** and **Class.isAnonymousClass()**.

Hidden classes were introduced in **Java 15** and remain a supported API in **Java 17+**. The examples use official Java APIs rather than internal mechanisms or deprecated APIs.

## 1. Three Concepts Viewed from Two Different Layers

An **ordinary class** has a named class declaration in Java source code. The compiler generates bytecode for the class; at runtime, the JVM can load it through standard class-loading mechanisms. The class has a **binary name** so other classes can reference it by name.

~~~java
class Greeter {
    void greet() {
        System.out.println("Hello!");
    }
}
~~~

This is an ordinary class declaration used for illustration. In valid calling code, you can write **new Greeter()** or access **Greeter.class**.

An **anonymous class** is declared with an **anonymous class expression** in Java. It has no programmer-specified declaration name and is commonly used to quickly instantiate a class extending a superclass or implementing an interface inline.

~~~java
Runnable task = new Runnable() {
    @Override
    public void run() {
        System.out.println("Running from anonymous class");
    }
};
~~~

An anonymous class **is still an ordinary class as far as JVM naming and class loading are concerned**. The compiler typically emits its bytecode into a separate class file with an auto-generated binary name, such as one with a **$1** suffix. The generated name is an implementation detail and should not be relied upon as a stable API. A key property is that **task.getClass().isAnonymousClass() returns true**, whereas **task.getClass().isHidden() returns false** for this ordinary anonymous class.

A **hidden class** is a class **defined at runtime** from bytecode using the **MethodHandles.Lookup.defineHiddenClass(...)** API. Its defining trait is not "lacking a name in Java source code," but that it **has no binary name for nominal lookup or reference** like an ordinary class.

Therefore, **Class.forName(...)** and **ClassLoader.loadClass(...)** cannot look up a hidden class by name. However, once an application holds its **Class<?>**, **MethodHandles.Lookup**, or an instance of it, the application can still interact with the hidden class under valid access rules. A hidden class is **not** a security tool for keeping logic secret.

## 2. Core Comparison Table

| Criterion | Ordinary Class | Anonymous Class in Java | Hidden Class |
| --- | --- | --- | --- |
| Typical creation | Declaration **class Greeter** | Expression **new Runnable() { ... }** | **Lookup.defineHiddenClass(byte[], ...)** at runtime |
| Source-level name | Has a declared name | Has no declared name of its own | Not declared with a special keyword in Java code |
| JVM-level name | Has a **binary name** | Has a compiler-generated binary name | **Has no binary name** for nominal lookup |
| Directly referenceable by class name in Java source | Yes, within access scope | No programmer-assigned name; usually used via supertype/interface | Cannot put a hidden class name directly in source code as a named type |
| **Class.isHidden()** | false | false for an ordinary anonymous class | true |
| **Class.isAnonymousClass()** | false for an ordinary named class | true | Do not use this method to identify hidden classes; use **isHidden()** |
| **Class.forName(...)** by the class's name | Possible if on the loading path with appropriate access | May have a compiler-generated binary name, though you should not rely on it | **Cannot be found by the hidden class's name** |
| Typical role | Long-lived application data types and logic | One-off behavior at the site of use | Runtime/framework creating internal helper classes |

**Two independent criteria:** "anonymous" describes **class-declaration syntax in Java**; "hidden" describes **how the JVM defines and permits lookup of a class**. An anonymous class in source code **does not automatically become a hidden class** merely because the author did not give it a name.

## 3. Why Does the JVM Have Hidden Classes?

Many libraries and runtimes need to create **large numbers of helper classes** at runtime—for instance, when generating adapters for dynamic calls, implementing runtime mechanisms, or generating code. Those helper classes usually do not need to be looked up again by other parts of the application via binary names. Putting every dynamically generated class into the standard class-loading mechanism can make name scoping and class lifecycles hard to manage.

Hidden classes solve this requirement: the runtime defines a class from **class-file bytes** and receives a **Lookup** on the newly created class, without publishing it as a named class discoverable via **Class.forName**.

Key points to understand:

1. **No nominal lookup:** the name from **Class.getName()** on a hidden class may contain a **/** and a JVM suffix, so it is not a valid binary name for calling Class.forName.
2. **Real Class object:** a hidden class has a **Class<?>** and members; you can create instances, invoke methods, and use reflection or method handles if you hold appropriate privileges.
3. **Can implement interfaces:** a hidden class can provide objects through a stable interface, such as **Runnable** in the program below.
4. **Lifecycle flexibility:** by default, a hidden class can be unloaded from the JVM even while its associated class loader is still alive, **if no relevant references continue to retain the class**. This is a JVM capability, not a promise that the Garbage Collector will unload it at a specific moment.
5. **Not every dynamically generated class is hidden:** libraries may still choose to define ordinary classes depending on their requirements and design.

**Do not equate hidden classes with lambdas.** A JVM or runtime may use hidden classes when implementing certain language mechanisms, but **how lambdas are implemented is a runtime detail**, not a rule that every lambda must be a hidden class. To inspect a specific Class, use **Class.isHidden()** rather than guessing from syntax.

## 4. Creating a Hidden Class with the Current API

The primary API is:

~~~java
MethodHandles.Lookup hiddenLookup =
        MethodHandles.lookup().defineHiddenClass(classBytes, true);
Class<?> hiddenClass = hiddenLookup.lookupClass();
~~~

The snippet above illustrates **two statements** inside a method with exception handling and a `byte[]` variable **classBytes** holding a valid class file. It is not yet a standalone program.

**Meaning of each component:**

- **MethodHandles.lookup()** obtains a Lookup bound to the calling class's access context. When defining a hidden class, the Lookup must have appropriate privileges, including full privilege access under the API contract; the bytecode must belong to the **same package** as the Lookup's class.
- **defineHiddenClass(classBytes, true)** defines a hidden class from `byte[]` at runtime. The **true** argument requests **initializing** the class; if false, initialization can be deferred according to JVM rules.
- **lookupClass()** returns the **Class<?>** of the newly created hidden class.
- **Class.isHidden()** confirms the hidden nature of that Class.

The method can throw **IllegalAccessException** if the Lookup lacks privileges; invalid bytecode or unmet conditions can raise errors such as **ClassFormatError**, **IllegalArgumentException**, **VerifyError**, or **LinkageError**. In real applications, bytecode must be generated and controlled by a trusted component; never pass arbitrary user-supplied bytecode into this mechanism.

**Current options:** When the hidden class needs to be a **nestmate** of the Lookup's class to support private access via the nest mechanism, the API provides **MethodHandles.Lookup.ClassOption.NESTMATE**. When the hidden class needs a strong relationship with its class loader regarding unloading, use **ClassOption.STRONG**. The basic example below **does not use these two options** because it neither needs private access nor lifecycle adjustments.

## 5. Complete Java 17+ Example

This example compares all three class kinds using reflection APIs. To avoid writing a separate bytecode generator, the program **reads the compiled bytecode** of the `Template` class and uses that bytecode to define **a new hidden class distinct from `Template.class`**. This is an illustrative technique; frameworks typically generate or transform bytecode with dedicated tools.

Save all of the following code to **`ClassKindsDemo.java`**:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.lang.invoke.MethodHandles;

public class ClassKindsDemo {
    static class Ordinary implements Runnable {
        public void run() {
            System.out.println("Ordinary running");
        }
    }

    public static class Template implements Runnable {
        public void run() {
            System.out.println("Hidden running");
        }
    }

    public static void main(String[] args) throws Exception {
        Runnable ordinary = new Ordinary();
        Runnable anonymous = new Runnable() {
            public void run() {
                System.out.println("Anonymous running");
            }
        };

        byte[] bytes;
        try (InputStream input = ClassKindsDemo.class
                .getResourceAsStream("ClassKindsDemo$Template.class")) {
            if (input == null) {
                throw new IOException("Template bytecode not found");
            }
            bytes = input.readAllBytes();
        }

        MethodHandles.Lookup lookup =
                MethodHandles.lookup().defineHiddenClass(bytes, true);
        Class<?> hiddenClass = lookup.lookupClass();
        Runnable hidden = (Runnable)
                hiddenClass.getDeclaredConstructor().newInstance();

        System.out.println("Ordinary: hidden=" + ordinary.getClass().isHidden()
                + ", anonymous=" + ordinary.getClass().isAnonymousClass());
        System.out.println("Anonymous: hidden=" + anonymous.getClass().isHidden()
                + ", anonymous=" + anonymous.getClass().isAnonymousClass());
        System.out.println("Hidden: hidden=" + hiddenClass.isHidden()
                + ", anonymous=" + hiddenClass.isAnonymousClass());
        System.out.println("Hidden has / in getName(): "
                + hiddenClass.getName().contains("/"));
        System.out.println("Distinct from Template.class: "
                + (hiddenClass != Template.class));

        try {
            Class.forName(hiddenClass.getName());
            System.out.println("Class.forName: found");
        } catch (ClassNotFoundException ex) {
            System.out.println("Class.forName: hidden class not found");
        }

        ordinary.run();
        anonymous.run();
        hidden.run();
    }
}
~~~

**Compile and run** in the directory containing the file, with JDK 17 or later:

~~~bash
javac --release 17 -encoding UTF-8 ClassKindsDemo.java
java ClassKindsDemo
~~~

The compiler creates class files for the main class and its nested classes, including **ClassKindsDemo$Template.class**. When running with the current directory on the classpath, **getResourceAsStream(...)** finds the Template class file. If running from a JAR or another build system, ensure the corresponding template bytecode is on the classpath.

**Exact stdout** (compiled targeting Java 17 and run on JDK 24):

~~~text
Ordinary: hidden=false, anonymous=false
Anonymous: hidden=false, anonymous=true
Hidden: hidden=true, anonymous=false
Hidden has / in getName(): true
Distinct from Template.class: true
Class.forName: hidden class not found
Ordinary running
Anonymous running
Hidden running
~~~

**Result analysis:**

- **Ordinary:** a named class; both checks are false because it is neither an anonymous class nor a hidden class.
- **Anonymous:** written with **new Runnable() { ... }**, so **isAnonymousClass()** is true; **isHidden()** is false.
- **Hidden:** defined using **defineHiddenClass**, so **isHidden()** is true. In this example **isAnonymousClass()** is false; the two checks inspect **two different aspects**.
- **Name containing /** is checked as a boolean to avoid depending on the JVM-generated suffix. Never hardcode a hidden class name into a program.
- **Distinct from Template.class:** they share the same source bytecode, yet **the two Class objects represent two distinct runtime classes**. Defining a hidden class is not "flipping a flag" on `Template`'s Class object.
- **Class.forName:** cannot find the hidden class by name; that **does not prevent** instantiating it and calling **hidden.run()** through the `Runnable` interface. All three objects run their `run` methods normally.

## 6. Closer Distinction Between Anonymous Classes and Hidden Classes

### Difference in Declaration

An anonymous class is created using familiar Java syntax:

~~~java
Runnable action = new Runnable() {
    @Override
    public void run() {
        System.out.println("Action");
    }
};
~~~

This is an **expression that creates an instance of an anonymous class**. The compiler chooses the name and corresponding class file. Programmers usually keep the reference typed as **Runnable** and do not need to care about the actual class name.

A hidden class **has no special declaration syntax with a `hidden class` keyword** in Java source. It is created through a runtime API that accepts bytecode. Therefore, if you only need to write a small callback in an application, there is no need to assemble bytecode and call `defineHiddenClass`.

### Difference in Class Name

For an anonymous class, calling **getClass().getName()** might show a compiler-generated name like **Outer$1**. That name is the class's binary name at runtime, though it is **not a named type you can write directly in source code**. An ordinary Java anonymous class can still be loaded via standard class-loading mechanisms.

For a hidden class, **getName() does not return a binary name** suitable for finding the class via `Class.forName`. This is an intentional constraint of hidden classes, not merely a "hard-to-read" name. Do not call `Class.forName(hidden.getName())` and mistake its failure for a classpath configuration error.

### Difference in Purpose

- **Anonymous class**: convenient when a programmer wants an inline behavioral variant, such as a handler or `Runnable`. For single-method interfaces, a lambda is often more concise; choose based on the exact requirements.
- **Hidden class**: convenient for frameworks/runtimes that need to generate many helper class definitions without publishing them for global lookup by name.
- **Ordinary class**: appropriate for named data types or application components referenced directly in many places that need a clear API.

## 7. Notes on Lifecycle, Access Control, and Tooling

**Lifecycle:** Unlike ordinary classes that hold a strong relationship with their class loader, a hidden class can by default be unloaded by the JVM while its class loader still exists, if no references retain it. The **STRONG** option changes this relationship. Class unloading depends on garbage collection and **its exact timing cannot be predicted**. Do not use hidden classes as a mechanism to force immediate memory reclamation.

**Access privileges:** Hiding the class name does not automatically allow bypassing Java permissions. Lookup, package, module, and access rules still matter. **NESTMATE** only grants access under nestmate rules when validly configured; it is not a blanket license for any class to access all private members of every other class.

**Reflection and troubleshooting:** Once holding the `Class` object, you can inspect metadata, methods, and constructors, and interact according to access permissions. Stack traces or runtime names may display the hidden class name with its special suffix. Do not assume a class name is always a binary name or always maps to a source file on disk.

**Implementation:** In the example, `Template`'s bytecode was pre-compiled by `javac`. In practice, bytecode may be generated at runtime; regardless of origin, **defineHiddenClass** must receive a `byte[]` representing a valid class and satisfying the Lookup's security and access conditions.

## 8. Common Misconceptions

1. **"An anonymous class is a hidden class."** False. An anonymous class is a Java syntactic construct; a hidden class is a JVM class-definition mechanism. Check using **isAnonymousClass()** and **isHidden()**.
2. **"A hidden class has no name at all."** It still has a name representation returned by **Class.getName()**; the point is that the name is **not a binary name usable for lookup via `Class.forName`**.
3. **"Class.forName not finding it means methods cannot be called."** False. Given the **Class object**, a `MethodHandle`, or an instance typed as an interface, the program can still interact with the hidden class under valid permissions.
4. **"Reading `Template`'s class bytes turns `Template` into a hidden class."** False. `defineHiddenClass` defines a **new class**. `Template.class` and `hiddenClass` are **two different Class objects**.
5. **"Every lambda must be a hidden class."** There is no such language guarantee; runtime class-generation strategies can vary. Do not depend on lambda implementation details.
6. **"Hidden classes hide code from all tools or provide a security sandbox."** False. Not being discoverable by binary name is not equivalent to code secrecy or access isolation.
7. **"A hidden class will be GC'd immediately after one call."** There is no guarantee on unloading timing. If references to the `Class`, instances, or related metadata remain, the class can stay alive.
8. **"You can create a hidden class from arbitrary bytecode without privileges or verification."** The API checks Lookup privileges, package, and bytecode structure. Never load untrusted bytecode as a convenient shortcut.
9. **"Class.isAnonymousClass() is how you detect a hidden class."** Wrong tool for the job. Use **Class.isHidden()** to identify a hidden class; being an anonymous class is a separate property.
10. **"An ordinary class must always be a top-level class."** Named classes can be nested classes; for example, **Ordinary** and **Template** are both named nested classes in `ClassKindsDemo`, not anonymous classes.

## 9. Self-Check Questions

**Question 1.** An object is created using **new Runnable() { ... }**, without `defineHiddenClass`. Which properties hold?  
**Answer:** It is an anonymous class; normally **isAnonymousClass() = true** and **isHidden() = false**.

**Question 2.** Can a hidden class implement `Runnable` and execute `run()`?  
**Answer:** Yes. A hidden class is a real runtime class; the example above uses the `Runnable` interface to call `run()` successfully.

**Question 3.** Why does `Class.forName(hiddenClass.getName())` fail?  
**Answer:** Because a hidden class has no binary name that can be looked up via `Class.forName`; holding the `Class` object still allows interaction under valid permissions.

**Question 4.** Which API should be used to check whether a `Class<?>` is a hidden class?  
**Answer:** **Class.isHidden()**.

**Question 5.** When writing a short handler in source code, should you manually generate a hidden class?  
**Answer:** Usually no. Use a named class, an anonymous class, or a lambda as appropriate; hidden classes serve more specialized runtime class-generation needs.

## 10. Takeaways

**An ordinary class has a name and can be referenced as a named type. An anonymous class has no declared name in Java source but is still an ordinary class at the JVM level, assigned a binary name by the compiler. A hidden class is defined via a runtime API and has no binary name discoverable through `Class.forName` or `ClassLoader.loadClass`.**

The two checks have distinct meanings: **Class.isAnonymousClass()** identifies an anonymous class; **Class.isHidden()** confirms a hidden class. For ordinary applications, use familiar Java constructs; only use **Lookup.defineHiddenClass** when you genuinely need to define a runtime class without publishing a named identity.

## Official References

- Oracle, **Class - Hidden Classes**, Java SE 25: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html
- Oracle, **MethodHandles.Lookup.defineHiddenClass(...)**, Java SE 25: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html
- Oracle, **MethodHandles.Lookup.ClassOption**, Java SE 25: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.ClassOption.html
- OpenJDK, **JEP 371: Hidden Classes**: https://openjdk.org/jeps/371
