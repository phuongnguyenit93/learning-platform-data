# ClassOption.NESTMATE When Defining Hidden Classes in Java 15+

## 1. The problem: can a hidden class access `private` members of its host class?

Starting in Java 15, `MethodHandles.Lookup.defineHiddenClass(...)` lets the JVM define a **hidden class** from a class file's byte array. Hidden classes typically serve runtime code-generation mechanisms such as dynamic language runtimes, proxies, or frameworks; they cannot be looked up again by normal names such as `Class.forName(...)`.

However, a hidden class may need to call a `private` method or access a `private` field of the class that created it. Java uses the **nestmate** mechanism to allow classes in the same **nest** to access each other's `private` members. For a hidden class, you must explicitly specify the option:

~~~java
MethodHandles.Lookup.ClassOption.NESTMATE
~~~

This option belongs to the enum `MethodHandles.Lookup.ClassOption`, available since Java 15 and still a supported API in current Java. It specifies: **add the newly created hidden class to the lookup class's nest, so the hidden class is a nestmate of the classes in that nest.**

Syntax example (illustrative snippet; `classBytes` must contain a valid class file):

~~~java
MethodHandles.Lookup lookup = MethodHandles.lookup();

MethodHandles.Lookup hiddenLookup = lookup.defineHiddenClass(
        classBytes,
        true,
        MethodHandles.Lookup.ClassOption.NESTMATE);

Class<?> hiddenClass = hiddenLookup.lookupClass();
~~~

Without `NESTMATE`, the call can still create the hidden class successfully, but the hidden class **is not added to the lookup class's nest**. Its ability to access `private` members of other classes will differ, even when using the exact same bytecode array.

## 2. Recap: nests and nest hosts

A **nest** is a group of classes/interfaces treated by the JVM as belonging to the same group for checking access to `private` members. Each nest has one **nest host** and can have multiple **nest members**.

Standard Java example:

~~~java
class Outer {
    private static String secret() {
        return "hello";
    }

    static class Inner {
        static String readSecret() {
            return secret();
        }
    }
}
~~~

`Outer` and `Outer.Inner` are nestmates. Therefore, `Inner` can call `Outer.secret()` even though the method is `private`. In modern Java, the compiler records nest information in the class file (the nestmate mechanism has existed since Java 11), and the JVM enforces access checks based on the nest relationship.

Inspection APIs:

~~~java
boolean sameNest = Outer.Inner.class.isNestmateOf(Outer.class);
Class<?> host = Outer.Inner.class.getNestHost();
~~~

In this example, `sameNest` is `true` and `host == Outer.class` is `true`.

**What is special about a hidden class:** it is defined **dynamically** and is not pre-listed in `NestMembers` of the nest host's class file. `ClassOption.NESTMATE` is how you inform the JVM of this dynamically added member.

## 3. What does `NESTMATE` change at definition time?

Suppose `lookup` is created via `MethodHandles.lookup()` inside class `Outer`, and `bytes` is the bytecode of a class in the same runtime package.

| API call | Does the hidden class share a nest with `Outer`? | Does it have `private` access to `Outer` via nestmate? |
| --- | --- | --- |
| `lookup.defineHiddenClass(bytes, true)` | **No**; the hidden class has its own separate nest | **No**, not merely by being created by `Outer` |
| `lookup.defineHiddenClass(bytes, true, NESTMATE)` | **Yes**; belongs to the lookup class's nest | **Yes**, according to JVM nestmate access checks |

`NESTMATE` attaches the hidden class to **the nest of the lookup class**. If the lookup class is a member class of a larger nest, the hidden class shares **the lookup class's nest host**, rather than necessarily using the lookup class itself as the nest host.

For instance, if `lookup.lookupClass() == Outer.Inner.class` and `Outer.Inner` belongs to `Outer`'s nest, a hidden class created with `NESTMATE` also has `Outer` as its nest host.

Adding `NESTMATE` does **not** turn a hidden class into an ordinary class:

- `hiddenClass.isHidden()` still returns `true`.
- The hidden class's runtime name includes a JVM-generated suffix; do not treat it as a stable binary name.
- You cannot find the hidden class via `Class.forName(hiddenClass.getName())`.
- `Class.getNestMembers()` on the nest host **does not list** hidden classes dynamically added via `defineHiddenClass`, even though `hiddenClass.isNestmateOf(Outer.class)` returns `true`.

Therefore, to check the nest relationship of a hidden class whose `Class<?>` object you already hold, prefer `getNestHost()` and `isNestmateOf()`, and do **not** infer membership from whether it appears in `getNestMembers()`.

## 4. Requirements to use `NESTMATE` successfully

`ClassOption.NESTMATE` **is not a switch that bypasses all permission checks**. The requirements of `defineHiddenClass(...)` still apply.

### 4.1. `Lookup` must have full privilege access

~~~java
MethodHandles.Lookup lookup = MethodHandles.lookup();

if (!lookup.hasFullPrivilegeAccess()) {
    throw new IllegalStateException("Lookup lacks sufficient privileges");
}
~~~

A `Lookup` has *full privilege access* when it has **both** `PRIVATE` and `MODULE` modes. `MethodHandles.lookup()` called directly in trusted code generally satisfies this condition; `MethodHandles.publicLookup()` does not.

Without full privilege access, `defineHiddenClass(bytes, true, NESTMATE)` throws `IllegalAccessException`. **Enabling `NESTMATE` does not turn a weak `Lookup` into a strong `Lookup`.**

### 4.2. Bytecode must be valid and in the same runtime package

The bytecode must represent a valid class file. The package name of the class recorded in the class file must match the **runtime package of the lookup class**. You cannot pass bytecode from an arbitrary package to another `Lookup` simply by specifying `NESTMATE`.

Examples:

- If the `Lookup` is created in `com.example.Host`, the class file used to define the hidden class must have a class name in `com.example`.
- Malformed bytecode, a class file version unsupported by the current JVM, or linkage errors can produce exceptions other than `IllegalAccessException`.
- `NESTMATE` affects only the **nest relationship**; it does not move the hidden class into an arbitrary module or automatically open unauthorized packages.

Do not assume every exception when creating a hidden class is caused by missing `NESTMATE`: distinguish among `Lookup`, package, class file format, verification, and linkage errors.

### 4.3. The `initialize` option and `NESTMATE` are separate concepts

In:

~~~java
lookup.defineHiddenClass(bytes, true, NESTMATE);
~~~

- `true` is the `initialize` parameter: it requests initializing the hidden class during the call.
- `NESTMATE` determines **the nest relationship and corresponding private access rights**.

Changing `true` to `false` does not grant or revoke nestmate privileges. Likewise, specifying `NESTMATE` does not mean the JVM will run static initializers when `initialize` is `false`.

## 5. Why does one approach allow calling `private` while the other fails on the same bytecode?

When the compiler compiles a nested class `Template` containing a `private` call to its enclosing class, the class file typically contains nest metadata. For normal classes, the JVM uses that metadata to recognize the nest relationship.

However, when that same class file is passed to `defineHiddenClass(...)`, the JVM determines the nest of **the new hidden class** based on the call's options:

1. **With `NESTMATE`:** the hidden class is added to the lookup class's nest; the `private` call to the host can pass access checks based on the nest relationship.
2. **Without `NESTMATE`:** the new hidden class **does not automatically preserve the nest relationship from the template class file**; if the bytecode tries to call a `private` member of the host, the JVM will reject it, typically with `IllegalAccessError` when linking/executing that access instruction.

This does not mean a hidden class without `NESTMATE` will always fail: if it only uses accessible APIs (`public` or other valid accesses), it can still work normally.

**Two different kinds of failures:**

- `IllegalAccessException` when calling `defineHiddenClass` with a `Lookup` that **lacks full privilege**: a failure at the **class definition** step.
- `IllegalAccessError` when the hidden class **is already defined** but its bytecode attempts to access a `private` member of a non-nestmate class: a **JVM-level access failure** when the relevant method is linked/executed.

Do not write code that catches only one kind of error and assumes it explains every situation.

## 6. Complete Java example — with and without `NESTMATE`

The following example uses a nested class `Template` as the **source of class bytes**. `Template` calls the enclosing class's `private static secret()` method. The program defines two hidden classes from **the same bytecode**: one with `NESTMATE` and one without.

Save the file with the exact name **`HiddenNestmateDemo.java`**:

~~~java
import java.io.InputStream;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.util.Arrays;

public class HiddenNestmateDemo {
    private static String secret() {
        return "access-granted";
    }

    static class Template {
        public static String readSecret() {
            return secret();
        }

        public static String ping() {
            return "ready";
        }
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();
        byte[] bytes;
        try (InputStream in = HiddenNestmateDemo.class.getResourceAsStream(
                "HiddenNestmateDemo$Template.class")) {
            if (in == null) throw new IllegalStateException("Template class file missing");
            bytes = in.readAllBytes();
        }

        MethodHandles.Lookup nestLookup = lookup.defineHiddenClass(
                bytes, true, MethodHandles.Lookup.ClassOption.NESTMATE);
        Class<?> mate = nestLookup.lookupClass();
        System.out.println("lookupFull=" + lookup.hasFullPrivilegeAccess());
        System.out.println("mateHidden=" + mate.isHidden());
        System.out.println("mateNestHostOuter=" + (mate.getNestHost() == HiddenNestmateDemo.class));
        System.out.println("mateOfOuter=" + mate.isNestmateOf(HiddenNestmateDemo.class));

        String allowed = (String) nestLookup.findStatic(
                mate, "readSecret", MethodType.methodType(String.class)).invokeExact();
        System.out.println("mateAccess=" + allowed);

        MethodHandles.Lookup plainLookup = lookup.defineHiddenClass(bytes, true);
        Class<?> plain = plainLookup.lookupClass();
        System.out.println("plainHidden=" + plain.isHidden());
        System.out.println("plainNestHostSelf=" + (plain.getNestHost() == plain));
        System.out.println("plainNestmateOfOuter=" + plain.isNestmateOf(HiddenNestmateDemo.class));
        String ping = (String) plainLookup.findStatic(
                plain, "ping", MethodType.methodType(String.class)).invokeExact();
        System.out.println("plainPing=" + ping);

        try {
            String denied = (String) plainLookup.findStatic(
                    plain, "readSecret", MethodType.methodType(String.class)).invokeExact();
            System.out.println("plainPrivateAccess=" + denied);
        } catch (IllegalAccessError expected) {
            System.out.println("plainPrivateAccess=IllegalAccessError");
        }

        System.out.println("listedAsNestMember=" +
                Arrays.asList(HiddenNestmateDemo.class.getNestMembers()).contains(mate));

        try {
            MethodHandles.publicLookup().defineHiddenClass(
                    bytes, true, MethodHandles.Lookup.ClassOption.NESTMATE);
            System.out.println("publicDefine=unexpected");
        } catch (IllegalAccessException expected) {
            System.out.println("publicDefine=IllegalAccessException");
        }
    }
}
~~~

### Compile and run

~~~bash
javac --release 17 -encoding UTF-8 HiddenNestmateDemo.java
java HiddenNestmateDemo
~~~

The `NESTMATE` API has existed since Java 15; the code above also compiles with `--release 15`. The example has been verified with `javac --release 15`, `javac --release 17`, and executed on JDK 24. **Exact stdout:**

~~~text
lookupFull=true
mateHidden=true
mateNestHostOuter=true
mateOfOuter=true
mateAccess=access-granted
plainHidden=true
plainNestHostSelf=true
plainNestmateOfOuter=false
plainPing=ready
plainPrivateAccess=IllegalAccessError
listedAsNestMember=false
publicDefine=IllegalAccessException
~~~

### How to read the output

- `lookupFull=true`: the privileges of the `Lookup` created in the host class satisfy the condition to define a hidden class.
- `mateHidden=true`: adding `NESTMATE` still creates a **hidden class**, not an ordinary class.
- `mateNestHostOuter=true` and `mateOfOuter=true`: the new class shares a nest with `HiddenNestmateDemo`.
- `mateAccess=access-granted`: the hidden nestmate's bytecode successfully calls the host's `private static secret()`.
- `plainHidden=true`: without `NESTMATE`, a hidden class can still be created successfully from that bytecode.
- `plainNestHostSelf=true` and `plainNestmateOfOuter=false`: the plain hidden class has its own nest in this example and does **not** inherit the host's nest.
- `plainPing=ready`: methods that do not require private access still run.
- `plainPrivateAccess=IllegalAccessError`: when actually executing the instruction accessing the host's private member, the JVM detects that the class does not belong to the host's nest.
- `listedAsNestMember=false`: `getNestMembers()` does not reflect dynamically added hidden nestmates, which does **not** contradict `mateOfOuter=true`.
- `publicDefine=IllegalAccessException`: `publicLookup()` lacks full privilege access, so it cannot be used to define a hidden class even when `NESTMATE` is specified.

**Note on the source class file:** `javac` produces `HiddenNestmateDemo.class` and `HiddenNestmateDemo$Template.class` from the same Java file. The `getResourceAsStream(...)` call reads the second class file for demonstration. The example does not download bytecode from the Internet and needs no external libraries.

## 7. How does `NESTMATE` differ from `STRONG`?

The enum `MethodHandles.Lookup.ClassOption` has both `NESTMATE` and `STRONG`, but the two options are **independent**:

| Option | Controls | Does not determine on its own |
| --- | --- | --- |
| `NESTMATE` | Adds the hidden class to the lookup class's nest, enabling `private` access with nestmates | Does not create a strong relationship with the class loader |
| `STRONG` | Gives the hidden class a strong relationship with its defining class loader, affecting unloading conditions | Does not add the hidden class to the lookup class's nest |

Both options can be combined when an architecture genuinely needs both:

~~~java
MethodHandles.Lookup hiddenLookup = lookup.defineHiddenClass(
        classBytes,
        true,
        MethodHandles.Lookup.ClassOption.NESTMATE,
        MethodHandles.Lookup.ClassOption.STRONG);
~~~

This is illustrative code, with `lookup` and `classBytes` supplied under the conditions in Section 4. **Do not choose `STRONG` just to fix a private access error** — that error relates to nest membership. Conversely, do not choose `NESTMATE` merely because you want a class to stay alive longer.

Whether a hidden class can be unloaded is not simply a single Java statement controlling it directly; the garbage collector and remaining live references determine when the class is actually reclaimed. Do not use `NESTMATE` as a guarantee about memory reclamation timing.

## 8. Testing and diagnosing issues in a project

When a hidden class needs to access `private` members within a nest:

1. **Identify the desired nest:** inspect `lookup.lookupClass()` and `lookup.lookupClass().getNestHost()`. The hidden class will be added to **that nest** when `NESTMATE` is chosen.
2. **Verify `Lookup` privileges:** `lookup.hasFullPrivilegeAccess()` must be `true` before calling `defineHiddenClass`.
3. **Check the class file:** the bytecode must have the right package, supported version and format, and no verification or linkage errors.
4. **Pass `ClassOption.NESTMATE` directly at the `defineHiddenClass` call** if the generated code needs to access private members of nestmates.
5. **Verify at runtime using `hiddenClass.isHidden()`, `getNestHost()`, and `isNestmateOf()`**. Do not rely solely on `getNestMembers()` because hidden nestmates are omitted from the returned array.
6. **Distinguish errors:** `IllegalAccessException` during definition usually relates to `Lookup` privileges; `IllegalAccessError` during bytecode execution may stem from invalid class access permissions.
7. **Keep a reference to the hidden class:** use the returned `Class<?>`, `MethodHandles.Lookup`, or `MethodHandle`, rather than relying on the JVM's dynamically generated name.

### Common misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "A hidden class is automatically a nestmate of the class that defines it" | **No**; you must specify `ClassOption.NESTMATE` if you want to add it to the nest |
| "`NESTMATE` creates a normal class" | **No**; the class is still a hidden class |
| "With `NESTMATE`, any `Lookup` is allowed to define the class" | **No**; the `Lookup` still needs full privilege access |
| "Two classes in the same package can access each other's private members" | **No**; private access here depends on nest membership, not just the package |
| "`getNestMembers()` doesn't show the hidden class, so it isn't a nestmate" | **False**; dynamically added hidden nestmates are not included in this array |
| "With `NESTMATE`, bytecode from another package will still work" | **No**; runtime package and class file rules still apply |
| "`STRONG` grants private access" | **No**; `STRONG` relates to lifecycle/relationship with the class loader |
| "`IllegalAccessException` and `IllegalAccessError` are the same error" | **No**; one occurs at the API permission check, the other at JVM bytecode access |

### Security note

A hidden class with `NESTMATE` **genuinely has `private` access** to its nestmates. This is a powerful capability, not a form of sandbox. Only define bytecode generated from **trusted sources**, do not pass a full-privilege `Lookup` to untrusted plugins, and do not run arbitrary user-supplied class bytes inside a nest containing sensitive data. Input validation, bytecode verification, module boundaries, and access control remain the application architecture's responsibility.

## 9. Quick self-check

**Q1.** `lookup.lookupClass()` creates a class with `lookup.defineHiddenClass(bytes, true)` successfully. Is that class guaranteed to be able to call `private` members of the lookup class? **No**. Without `NESTMATE`, it is not automatically added to the lookup class's nest.

**Q2.** `mate.isNestmateOf(Host.class)` returns `true` while `Host.class.getNestMembers()` does not contain `mate`. Is there a bug? **No**. `getNestMembers()` does not list dynamically added hidden classes.

**Q3.** Will a `Lookup` created by `publicLookup()` calling `defineHiddenClass(bytes, true, NESTMATE)` be granted permission? **No**. It lacks full privilege access; the call throws `IllegalAccessException`.

**Q4.** A hidden class fails with `IllegalAccessError` when accessing a private member of the host, even though the class was created successfully. What should be checked first? **The hidden class's nest relationship**, whether `NESTMATE` was used, and which member the bytecode is accessing.

## Official documentation

- Oracle Java SE 26 API, **`MethodHandles.Lookup.ClassOption`**, `NESTMATE` and `STRONG` docs: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.ClassOption.html
- Oracle Java SE 26 API, **`MethodHandles.Lookup#defineHiddenClass`**: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html
- Oracle Java SE 26 API, **`Class#getNestHost` / `isNestmateOf` / `getNestMembers`**: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Class.html
- OpenJDK, **JEP 371: Hidden Classes** (official feature since Java 15): https://openjdk.org/jeps/371