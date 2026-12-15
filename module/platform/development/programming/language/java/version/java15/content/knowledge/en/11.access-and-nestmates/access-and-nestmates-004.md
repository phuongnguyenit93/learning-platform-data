# Distinguishing Lookup Privileges from Generated Code Permissions (Java 15+)

## Objectives

In Java, **MethodHandles.Lookup** is an object carrying access capabilities when looking up methods, fields, or **defining hidden classes**. By contrast, **the bytecode of a generated class** is access-checked by the JVM according to **the executing class's identity, package, module, and nest relationship**, rather than automatically inheriting every privilege from the Lookup object that created the class. This lesson helps you:

- Distinguish **the privilege to define a class** from **the permissions of bytecode instructions when the class runs**.
- Understand the **full privilege access** requirement of **Lookup.defineHiddenClass(...)**.
- Understand **ClassOption.NESTMATE** and why it changes **private** access within the same nest.
- Distinguish an **IllegalAccessException** from a Lookup operation from an **IllegalAccessError** in bytecode at link/execution time.
- Verify the behavior with a standalone compilable and runnable Java 17+ program.

The APIs in this lesson have been official since Java 15 or earlier and remain supported in Java 17 and later.

## 1. Two different layers of privileges

Let's split the problem into **two points in time**, with **two subjects**:

**Point A — the framework defines a class:**

~~~java
MethodHandles.Lookup ownerLookup = MethodHandles.lookup();
MethodHandles.Lookup hiddenLookup =
        ownerLookup.defineHiddenClass(classBytes, true);
Class<?> hiddenClass = hiddenLookup.lookupClass();
~~~

This is an **illustrative snippet**, not a standalone Java file. The `classBytes` variable must hold valid class bytecode in the same package as the lookup class; the call may need to handle IllegalAccessException and format/linkage errors. At this point, the JVM checks **the privileges of ownerLookup** to decide whether the hidden-class definition API may be used.

**Point B — code inside the hidden class accesses a member:**

~~~java
// Contents of a template class used as bytecode for the hidden class.
public static int readSecret() {
    return HiddenAccessDemo.secret;
}
~~~

The instruction accessing **HiddenAccessDemo.secret** is checked by the JVM according to **the access relationship between the executing class** (the hidden class) and the class declaring the field. The fact that ownerLookup can access secret **does not mean** the hidden class's code is allowed to access that field.

**Core principle:** A Lookup is **the capability of a privileged object**; bytecode access permission is **a JVM rule applied to the executing class**. They relate when you configure class definition, yet **they are not the same kind of permission**.

## 2. What privileges does a Lookup carry?

A **MethodHandles.Lookup** object has a **lookup class** and a set of **lookup modes** governing its ability to find and create method handles. Current APIs define modes such as **PUBLIC, PRIVATE, PROTECTED, PACKAGE, MODULE, ORIGINAL**, and **UNCONDITIONAL**. The exact set of modes depends on how the Lookup was created and transferred.

Common ways to obtain a Lookup:

~~~java
MethodHandles.Lookup caller = MethodHandles.lookup();
MethodHandles.Lookup publicOnly = MethodHandles.publicLookup();
MethodHandles.Lookup weaker = caller.dropLookupMode(MethodHandles.Lookup.PRIVATE);
~~~

This is an **illustrative snippet inside a Java method** where MethodHandles is imported. The three objects do not hold the same privileges:

- **MethodHandles.lookup()** creates a Lookup in the context of the class performing the call. When called directly from the owning class, the Lookup holds appropriate privileges to create method handles to members the owning class can access, including its own private members; it usually has **full privilege access**.
- **MethodHandles.publicLookup()** has restricted public capabilities and lacks the private/package/module access of the owning class described above.
- **dropLookupMode(...)** explicitly removes privileges; this privilege-reduction step cannot restore dropped modes merely by reusing the weaker Lookup object.
- **lookup.in(SomeClass.class)** can change the lookup class but never elevates privileges. Privileges can be lost when crossing classes, packages, or modules.
- **MethodHandles.privateLookupIn(...)** is an API to request a Lookup in the context of a target class subject to appropriate privilege/module conditions; it is not a way to automatically bypass every module's access checks.

**A Lookup is a capability:** if you hand a highly privileged Lookup to an untrusted component, that component can exercise whatever APIs the Lookup permits. Never pass a full-privilege Lookup out externally merely because the receiving class is a hidden class.

### Full privilege access when defining a hidden class

To call **Lookup.defineHiddenClass(byte[], boolean, ClassOption...)**, the Lookup must have **full privilege access** per the API contract; this can be checked with **hasFullPrivilegeAccess()**. If privileges are lacking, the API can throw **IllegalAccessException**.

This condition only allows **defining a class according to the API rules**. It **does not automatically grant special privileges to all bytecode inside the new class**.

In addition to full privilege, the class-file bytes must be valid and declare a class in **the same package** as the lookup class. The package condition governs where the JVM defines the class; it does not by itself prove the bytecode is allowed to read another class's private fields.

## 3. How are bytecode access permissions determined?

When bytecode performs an access such as **getstatic, putfield, invokevirtual, invokestatic**, the JVM checks the access rules corresponding to **the class declaring the member** and **the class making the reference**.

Key factors:

| Accessed member | General condition |
| --- | --- |
| **public** | Must satisfy access rules to the target class/type, including applicable module rules. |
| **package-private** (no modifier) | Must belong to **the same runtime package** as the declaring class. |
| **protected** | Follows Java and JVM package or inheritance/protected rules. |
| **private** | Only the declaring class or **valid classes in the same nest** may access it directly. |

A **runtime package** is not just an identical package name string: it is also tied to the class being defined by the appropriate **class loader**. Therefore, two classes that look like they are in the same package in source code do not necessarily share package-private access if they belong to different runtime packages.

Specifically, private access relies on the **nest**: classes in the same nest can access each other's private members under nestmate rules. This is **a property of the classes**, not an automatic entitlement of any bytecode produced by a high-privilege Lookup.

If the JVM rejects member access when linking or executing generated code, **IllegalAccessError** may be thrown. It is a kind of **LinkageError**, distinct from **IllegalAccessException**, which a Lookup API throws when its own authorization call fails.

## 4. A hidden class does NOT automatically join the lookup class's nest by default

Suppose we have a host class **HiddenAccessDemo** with the field:

~~~java
private static int secret = 42;
~~~

A nested class in Java source can access the host class's private field because they are compiled with the appropriate nestmate relationship:

~~~java
public static class Template {
    public static int readSecret() {
        return HiddenAccessDemo.secret;
    }
}
~~~

However, when taking the bytecode of **Template.class** as input to **defineHiddenClass(bytes, true)**, the JVM defines **a new hidden class** rather than reusing Template's Class object.

**By default, a hidden class has its own nest consisting only of itself**, even if the template class file contains compiler-generated NestHost information. The hidden class's nest relationship is determined by the JVM from **ClassOption.NESTMATE** at definition time; **it does not automatically adopt the nest relationship from the NestHost attribute in the file bytes**.

Important consequences:

- The host class's Lookup **is allowed** to define the hidden class.
- The new hidden class **is created successfully** and has a valid Class object.
- However, if that bytecode directly accesses a private member of the host class, the JVM can throw **IllegalAccessError** because the hidden class **is not a nestmate** of the host class.

This is a classic illustration of the difference between **"having permission to create"** and **"the created code having permission to access"**.

## 5. NESTMATE changes class-level access, not a transfer of all Lookup privileges

To make the hidden class join the nest of the class performing the Lookup, use:

~~~java
MethodHandles.Lookup hiddenLookup = ownerLookup.defineHiddenClass(
        classBytes,
        true,
        MethodHandles.Lookup.ClassOption.NESTMATE);
~~~

This is also an **illustrative code snippet**, assuming `ownerLookup`/`classBytes` are defined and exceptions are handled appropriately.

**NESTMATE** instructs the JVM to add the hidden class to **the nest of the lookup class**. When that happens, the hidden class can directly access **private** members of classes in the same nest under JVM rules.

Do not treat NESTMATE as an instruction to "disable all access checks":

- It does **not** let the hidden class read private members of **arbitrary** classes in the program.
- Restrictions on **modules, runtime packages, member kinds, and valid bytecode** still apply.
- It does **not** alter the privileges of an already restricted Lookup.
- It does **not** grant permissions to bytecode outside the nest merely because a framework generated it.
- The **initialize** parameter controls class initialization; it is **not** an on/off switch for access checking.

### Why is NESTMATE different from passing a MethodHandle?

Suppose a framework has already looked up a MethodHandle to a private method using a valid Lookup. The framework can **intentionally pass** that MethodHandle to a trusted component so that component invokes it using the capability granted. That is **handing over a capability-bearing object**, which differs from allowing a class to emit bytecode instructions that directly access private members.

Similarly, if a framework hands an entire **highly privileged Lookup** to generated code, that code can exercise whatever privileges the passed object allows. However, **merely using** a Lookup to call `defineHiddenClass` **does not transfer** all of that Lookup's privileges into the body of the bytecode.

## 6. What does the Lookup returned for the hidden class mean?

**defineHiddenClass** returns a **new MethodHandles.Lookup on the hidden class itself**. In current APIs, the returned Lookup has **full privilege access** in the context of the newly created hidden class. This helps the framework look up methods/fields/constructors of the new class or create MethodHandles under the corresponding access rules.

~~~java
MethodHandles.Lookup newLookup =
        ownerLookup.defineHiddenClass(classBytes, true);
Class<?> generatedClass = newLookup.lookupClass();
~~~

These two illustrative statements show that **newLookup.lookupClass() is the hidden class**. It does **not** mean the hidden class's bytecode is automatically considered a member of the host class's nest.

Distinguish three things:

1. **ownerLookup:** the object holding the host class's privileges, used to define the hidden class.
2. **newLookup:** the new object used to create method handles in the context of **the hidden class**.
3. **bytecode inside the hidden class:** executes according to the permissions of **the executing class and its actual nest** when the JVM checks the code's references.

Without NESTMATE, `newLookup` still has full privileges **on the hidden class**, yet bytecode instructions accessing the host class's private members **can still fail**.

## 7. Complete Java 17+ example: sufficient creation privilege, insufficient execution permission

The following program intentionally uses a private field **that is not a compile-time constant**, preventing the compiler from inlining the value directly into bytecode. The template class `Template` is compiled by `javac` as a nested class of the host class, containing a method that accesses the private field. The example reads valid class-file bytes from the classpath and defines a hidden class **without NESTMATE** and then **with NESTMATE**.

Save all of the following code into the file **HiddenAccessDemo.java**:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.reflect.InvocationTargetException;

public class HiddenAccessDemo {
    private static int secret = 42;

    private static int secretFromHost() {
        return secret;
    }

    public static class Template {
        public static int readSecret() {
            return HiddenAccessDemo.secret;
        }
    }

    private static byte[] templateBytes() throws IOException {
        try (InputStream in = HiddenAccessDemo.class
                .getResourceAsStream("HiddenAccessDemo$Template.class")) {
            if (in == null) {
                throw new IOException("Missing Template.class");
            }
            return in.readAllBytes();
        }
    }

    private static int invokeReadSecret(Class<?> type) throws Exception {
        try {
            return (int) type.getMethod("readSecret").invoke(null);
        } catch (InvocationTargetException e) {
            if (e.getCause() instanceof IllegalAccessError) {
                System.out.println("Generated code not in nest: IllegalAccessError");
                return -1;
            }
            throw e;
        }
    }

    public static void main(String[] args) throws Throwable {
        byte[] bytes = templateBytes();
        MethodHandles.Lookup owner = MethodHandles.lookup();
        System.out.println("Original lookup has full privilege: "
                + owner.hasFullPrivilegeAccess());
        System.out.println("Lookup accesses private: "
                + (int) owner.findStatic(HiddenAccessDemo.class, "secretFromHost",
                        MethodType.methodType(int.class)).invokeExact());

        try {
            MethodHandles.publicLookup().defineHiddenClass(bytes, false);
        } catch (IllegalAccessException e) {
            System.out.println("publicLookup defines hidden: IllegalAccessException");
        }

        Class<?> ordinaryHidden =
                owner.defineHiddenClass(bytes, true).lookupClass();
        System.out.println("Default hidden in same nest: "
                + ordinaryHidden.isNestmateOf(HiddenAccessDemo.class));
        invokeReadSecret(ordinaryHidden);

        MethodHandles.Lookup nestmateLookup = owner.defineHiddenClass(
                bytes, true, MethodHandles.Lookup.ClassOption.NESTMATE);
        Class<?> nestmate = nestmateLookup.lookupClass();
        System.out.println("NESTMATE hidden in same nest: "
                + nestmate.isNestmateOf(HiddenAccessDemo.class));
        System.out.println("Nestmate generated code reads private: "
                + invokeReadSecret(nestmate));
        System.out.println("Returned lookup belongs to hidden: "
                + (nestmateLookup.lookupClass() == nestmate));
    }
}
~~~

Compile and run in the directory containing the file with JDK 17 or later:

~~~bash
javac --release 17 -encoding UTF-8 HiddenAccessDemo.java
java HiddenAccessDemo
~~~

**Exact stdout**, compiled with --release 17 and executed successfully on JDK 24:

~~~text
Original lookup has full privilege: true
Lookup accesses private: 42
publicLookup defines hidden: IllegalAccessException
Default hidden in same nest: false
Generated code not in nest: IllegalAccessError
NESTMATE hidden in same nest: true
Nestmate generated code reads private: 42
Returned lookup belongs to hidden: true
~~~

**Step-by-step explanation:**

1. **Original Lookup:** created directly from HiddenAccessDemo, so it has full privilege access. The MethodHandle to the private **secretFromHost()** works and returns 42. That reflects the privileges of the Lookup used to find/invoke the method handle.
2. **publicLookup:** lacks full privilege access, so **defineHiddenClass(...)** fails with **IllegalAccessException**. The error occurs at the **definition** step; no hidden class code has run yet.
3. **Default hidden:** the owner Lookup has sufficient privilege to define it; **ordinaryHidden** is created successfully, yet **does not share a nest** with HiddenAccessDemo. When **readSecret()** tries to access the host's private member, the JVM throws **IllegalAccessError**.
4. **Reflection call:** Method.invoke(...) wraps the underlying error inside **InvocationTargetException**; the example calls **getCause()** to identify the actual **IllegalAccessError** from the bytecode. Do not confuse the reflection wrapper with the underlying error type.
5. **NESTMATE hidden:** the second definition differs only by **ClassOption.NESTMATE**. The JVM places the hidden class into the host class's nest, so the exact same **readSecret()** bytecode now validly accesses the private member and returns **42**.
6. **Returned Lookup:** **nestmateLookup.lookupClass()** is the newly created hidden class itself, not the host class and not Template.class.

The two hidden classes in the program are defined from **the same byte array** yet are **two distinct runtime classes** with **different nest relationships** and therefore **different execution permissions**. The bytecode itself did not change.

To avoid confusion, in **invokeReadSecret(...)**, the value **-1** is only a **sentinel value returned inside the example after printing the error**, not a Math result or a value returned by the JVM from a rejected private field read.

## 8. Distinguishing access failure types

| Scenario | Typical result | Where to fix? |
| --- | --- | --- |
| Calling **defineHiddenClass** with a Lookup lacking full privilege | **IllegalAccessException** | How the Lookup is obtained and privileged |
| Class-file bytes declare a package not matching the lookup class | **IllegalArgumentException** | Source and package of the bytecode or the corresponding Lookup |
| Hidden class is not a nestmate, yet bytecode directly accesses host's private member | **IllegalAccessError** | Nest relationship or access design in the bytecode |
| Reflection **Method.invoke** calls a method that throws an error at runtime | **InvocationTargetException** wrapping the cause | Inspect **getCause()**; do not conclude from the wrapper alone |
| Weak Lookup tries to create a MethodHandle to a member it cannot access | Usually **IllegalAccessException** from the member-lookup API | Lookup class, lookup modes, module, and member visibility |
| Generated class references a missing or incompatible class/member | Other linkage errors such as **NoClassDefFoundError**, **NoSuchMethodError**, **IncompatibleClassChangeError** | Dependencies and classpath/module path, generated bytecode |

**IllegalAccessException** is a checked exception of many access APIs; **IllegalAccessError** is a linkage error belonging to the **Error** family. You should not lump them together into one generic "no Lookup permission" message because their technical causes differ.

In production code, if bytecode is invalid or lacks access permission, fix the bytecode generation and the Lookup/NESTMATE choice. **Do not catch and ignore LinkageError** as a workaround for access failures.

## 9. When to use NESTMATE vs. public APIs?

**Use NESTMATE** when a framework intentionally generates a helper class that needs access to private members of the host class or other members in the same nest, can control the bytecode, and has the privileges to define a hidden class under JVM rules.

**You do not need NESTMATE** when the generated class only uses **public APIs**, or when data can be supplied via constructor parameters, a public interface, or an intentionally granted method handle. Designs built on explicit APIs are easier to audit for permissions in many cases.

**Do not use NESTMATE to cross arbitrary modules.** This option applies to **the lookup class's nest**; it does not let generated classes join an unrelated class's nest merely by naming that class in bytecode.

**Do not pass sensitive Lookups to untrusted code.** A full-privilege Lookup and method handles derived from it are capabilities whose origin, transfer, and recipient must be tightly governed. **Hidden classes are not a security sandbox**; the JVM checks access rules, yet untrusted bytecode can still cause unintended effects using whatever permissions it holds.

## 10. Common misconceptions

1. **"The Lookup can read private members, so any hidden class it creates can also read private members."** False. By default, a hidden class is not in the host class's nest. Its bytecode must pass separate access checks.
2. **"NESTMATE means keeping the original NestHost in the template bytecode file."** False. A hidden class's nest is determined by **ClassOption.NESTMATE** and the lookup class per the API, not automatically from the template file's original NestHost attribute.
3. **"The returned hiddenLookup grants full privileges over the host class."** False. The returned Lookup is scoped to **the hidden class**. It has full privileges in that context, not automatic private privileges over classes outside its nest.
4. **"publicLookup() is enough to define a hidden class if the bytecode is public."** False. defineHiddenClass requires **full privilege access** on the Lookup, regardless of whether the template class or its methods are declared public.
5. **"IllegalAccessException and IllegalAccessError are the same."** False. One comes from an access API, the other from bytecode linkage/access checking.
6. **"A private static final field is always a good example for testing access."** If it is a compile-time constant, javac may inline its value and emit no runtime field read. Test with a private field **that is not a compile-time constant**, such as **private static int secret = 42** in the example.
7. **"Setting initialize=false bypasses private permissions."** False. `initialize` controls class initialization; it grants no permissions and does not skip access checks when bytecode actually references a member.
8. **"Just obtaining a Class object lets you call private members of any class."** False. Having a Class object does not bypass reflection, MethodHandles, or JVM access checks.
9. **"Lookup.in(...) or dropLookupMode(...) can restore missing privileges."** False. These operations can restrict privileges; they do not restore dropped modes.
10. **"Passing a MethodHandle or Lookup is just like passing a method name."** False. It can be **an already-authenticated capability object**; protect it and pass it only to trusted components.

## 11. Self-check

**Q1.** Why can ownerLookup find a private method, while the bytecode of a hidden class it creates throws IllegalAccessError?  
**Answer:** ownerLookup's privileges govern Lookup operations; the hidden class's bytecode is checked by the JVM according to its actual class and nest. By default, a hidden class is not a nestmate of the host class.

**Q2.** What option should be added if the hidden class needs direct access to private members of the lookup class and classes in the same nest?  
**Answer:** **MethodHandles.Lookup.ClassOption.NESTMATE** when calling defineHiddenClass, provided Lookup/bytecode conditions are met.

**Q3.** What type of error does publicLookup().defineHiddenClass(...) fail with?  
**Answer:** **IllegalAccessException** because publicLookup lacks full privilege access.

**Q4.** Which class is the Lookup returned by defineHiddenClass bound to?  
**Answer:** **The new hidden class**, whose `Class<?>` can be obtained with **lookupClass()**.

**Q5.** How do you distinguish a JVM error inside code invoked via Method.invoke(...) from the reflection wrapper?  
**Answer:** Catch **InvocationTargetException** and inspect **getCause()** to identify the underlying cause such as **IllegalAccessError**.

## 12. Key takeaways

**Lookup privileges determine what a Lookup is allowed to do; bytecode permissions determine which members a generated class can access when its code runs.** Having the privilege to define a hidden class **does not mean** the hidden class automatically inherits the host class's private permissions. When shared nest membership is genuinely needed, pass **ClassOption.NESTMATE** intentionally, verify with **Class.isNestmateOf()** and actual runtime behavior, and avoid transferring sensitive capabilities without control.

## Official references

- Oracle, **MethodHandles.Lookup**, Java SE 25: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html
- Oracle, **MethodHandles.Lookup.ClassOption.NESTMATE**, Java SE 25: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.ClassOption.html
- Oracle, **MethodHandles.lookup()**, Java SE 25: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.html
- OpenJDK, **JEP 371 — Hidden Classes**: https://openjdk.org/jeps/371