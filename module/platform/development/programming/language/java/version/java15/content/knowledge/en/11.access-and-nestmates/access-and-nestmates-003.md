# Relationship Between the Lookup Class's Nest and a New Hidden Class in Java 15+

## 1. Objective

In Java, a **nest** is a group of classes/interfaces recognized by the JVM as able to access each other's `private` members. A nest has one **nest host** and its **nestmates**. When a library generates a **hidden class** at runtime using `MethodHandles.Lookup.defineHiddenClass(...)` (an official API since Java 15), a key question is: **which nest does that hidden class belong to?**

The answer depends on the `MethodHandles.Lookup.ClassOption.NESTMATE` option:

- **Without `NESTMATE`:** the new hidden class has a nest consisting only of itself, regardless of any initial `NestHost` metadata in the `.class` file.
- **With `NESTMATE`:** the JVM adds the hidden class to **the nest of the lookup class**. The new class's nest host is **the nest host of `lookup.lookupClass()`**, not necessarily the lookup class itself.
- This relationship determines whether the hidden class's bytecode has permission to access `private` members of other classes in the same nest.

This lesson helps you determine the nest host, predict private access permissions, use `Class.getNestHost()` / `isNestmateOf()`, understand why `getNestMembers()` does not list hidden nestmates, and verify everything with a runnable Java 15 program.

**Scope constraint:** This lesson uses only APIs that remain applicable in modern Java and does not introduce obsolete dynamic class-definition mechanisms. `NESTMATE` is an active option for hidden classes, not a legacy technique awaiting replacement.

## 2. Background: nest, nest host, and lookup class

### 2.1. A nest is a JVM-verified relationship

In ordinary Java code, classes that are syntactically nested are placed into a single nest by the compiler. For example:

```java
public class Host {
    private static String secret() {
        return "hello";
    }

    static class Worker {
        static String read() {
            return Host.secret();
        }
    }
}
```

This is a **structural snippet**, not a program with `main`. `Host.Worker` can call the private method `Host.secret()` because the compiler and JVM know the two classes are **nestmates**. For this code, `Host.class` is normally the nest host for both `Host` and `Host.Worker`. A nest relationship is not an inheritance relationship; one class does not need to `extends` another to be a nestmate.

Current `Class` APIs:

```java
Host.class.getNestHost();           // Host.class
Host.Worker.class.getNestHost();    // Host.class
Host.class.isNestmateOf(Host.Worker.class); // true
```

These examples are in the context of the `Host` class above. `Class.getNestHost()` and `Class.isNestmateOf(...)` have existed since Java 11 and remain supported.

### 2.2. What is the lookup class?

A `MethodHandles.Lookup` object has a **lookup class** and a set of permitted access modes. If `MethodHandles.lookup()` is called **inside a method of `Host.Worker`**, the lookup class is `Host.Worker.class`:

```java
// Written inside a method of Host.Worker:
MethodHandles.Lookup lookup = MethodHandles.lookup();
Class<?> lookupType = lookup.lookupClass(); // Host.Worker.class
Class<?> lookupHost = lookupType.getNestHost(); // Host.class
```

`lookup.lookupClass()` and `lookup.lookupClass().getNestHost()` return **two different pieces of information** when the lookup class is a member class nested inside a host. This is the key to understanding the `NESTMATE` option.

Do not assume the lookup class is always the class with `main`, a class calling indirectly through a library, the class used as a bytecode template, or a class with the same name as the generated class. The lookup class is the actual identity recorded in the `Lookup` object being used. When a lookup's privileges are restricted by lookup creation/transformation operations, the ability to define a hidden class also depends on the actual privileges held; matching package names alone is not enough.

## 3. Rules for determining the nest of a new hidden class

The API `MethodHandles.Lookup.defineHiddenClass(byte[] bytes, boolean initialize, ClassOption... options)` accepts valid bytecode, an initialization flag, and a list of options; it returns a **Lookup whose lookup class is the newly defined hidden class**.

First, a valid `Lookup` must have sufficient privileges (full privilege access per the API contract) and the bytecode must describe a class/interface in the same runtime package as the lookup class. Providing invalid bytecode or a lookup lacking privileges can fail before you ever inspect the new class's nest.

### 3.1. Without passing `NESTMATE`

```java
MethodHandles.Lookup result = lookup.defineHiddenClass(bytes, false);
Class<?> hiddenType = result.lookupClass();
```

This code assumes a valid `Lookup lookup` and `byte[] bytes` are already in scope. The hidden class is created in **its own** nest:

```java
hiddenType.isHidden();                 // true
hiddenType.getNestHost() == hiddenType; // true
hiddenType.isNestmateOf(lookup.lookupClass()); // false
```

This default rule **does not take the nest host from the `NestHost` attribute of the source classfile**, even if the bytecode came from a compiled nested/inner class. Thus, although a normal template class could read private members of its enclosing class, a default hidden copy is not automatically granted that permission.

### 3.2. Passing `ClassOption.NESTMATE`

```java
MethodHandles.Lookup result = lookup.defineHiddenClass(
        bytes, false, MethodHandles.Lookup.ClassOption.NESTMATE);
Class<?> hiddenType = result.lookupClass();
```

When `NESTMATE` is present, the JVM determines the nest host `H` of the **lookup class** and assigns `H` as the nest host of the new hidden class:

```java
Class<?> host = lookup.lookupClass().getNestHost();
boolean sameHost = hiddenType.getNestHost() == host; // true
boolean sameNest = hiddenType.isNestmateOf(lookup.lookupClass()); // true
```

If `lookup.lookupClass() == Host.Worker.class`, the new hidden class has **`Host.class`** as its nest host, not `Host.Worker.class`. Members already belonging to that nest (for example `Host`, `Host.Worker`, and other JVM-verified nested classes) and the new hidden class are mutually nestmates.

The Javadoc for `ClassOption.NESTMATE` explicitly states that a hidden nestmate has access to private members of classes/interfaces in the same nest. **This permission is checked by the JVM**, not an effect of `setAccessible(true)`.

### 3.3. Brief comparison table

| Property | Hidden class without `NESTMATE` | Hidden class with `NESTMATE` |
| --- | --- | --- |
| `isHidden()` | `true` | `true` |
| Nest host | The hidden class itself | The nest host of the lookup class |
| `isNestmateOf(lookup.lookupClass())` | `false` | `true` |
| Reading host's private members directly via bytecode | Not allowed merely by sharing a package | Allowed under nestmate rules, if the call is valid |
| Findable via `Class.forName(hidden.getName())` | No | No |
| Appears in `host.getNestMembers()` | Not applicable, since it has its own nest | **No**: the list does not include dynamically added hidden classes |

**Note:** `NESTMATE` changes the nest relationship; it does **not** give the hidden class a public binary name, does not make `Class.forName` able to find it, and does not turn an API call anywhere into a system-wide privilege.

## 4. Visualizing when the lookup class is a nested class

Suppose the compile-time structure is:

```text
Nest host: Host
  ├─ Host
  ├─ Host.Bridge      <- lookup class of the Lookup
  └─ Host.Payload     <- template class providing bytes

Host.Bridge's Lookup calls defineHiddenClass(bytes, ..., NESTMATE)

Nest host after definition: Host
  ├─ Host
  ├─ Host.Bridge
  ├─ Host.Payload
  └─ Hidden Payload (dynamically added, not listed by NestMembers)
```

Even though `Bridge` is the lookup class, the JVM **does not create a new nest hosted by Bridge**. Since `Bridge.getNestHost() == Host.class`, the new class is attached to the nest whose host is `Host.class`. The template class `Payload` only supplies the bytecode; the new class's nest relationship is determined by **the lookup class and option**, not by whichever nest the compiler previously placed the template classfile into.

Without `NESTMATE`, the new hidden class becomes its own host and cannot rely on `Payload`'s nest relationship to read `Host`'s private members.

## 5. Complete program: demonstrating relationships and access rights

This example has **a private method on the host**, **a `Bridge` class containing `MethodHandles.lookup()`**, and **a `Payload` class directly calling the private method**. We define **two hidden classes from the same bytecode**:

- The first time **without** passing `NESTMATE`.
- The second time passing **`ClassOption.NESTMATE`**.

Then we print the nest host, check the nest relationships, and invoke each hidden class's `Payload.call()` method.

Save with the exact filename **`HiddenNestDemo.java`**:

```java
import java.io.InputStream;
import java.lang.invoke.MethodHandles;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.util.Arrays;

public final class HiddenNestDemo {
    private static String secret() {
        return "private-ok";
    }

    private static final class Bridge {
        static MethodHandles.Lookup define(byte[] bytes, boolean nestmate)
                throws IllegalAccessException {
            MethodHandles.Lookup lookup = MethodHandles.lookup();
            return nestmate
                    ? lookup.defineHiddenClass(bytes, true,
                            MethodHandles.Lookup.ClassOption.NESTMATE)
                    : lookup.defineHiddenClass(bytes, true);
        }
    }

    public static final class Payload {
        public static String call() {
            return secret();
        }
    }

    public static void main(String[] args) throws Exception {
        byte[] bytes;
        try (InputStream in = HiddenNestDemo.class.getResourceAsStream(
                "HiddenNestDemo$Payload.class")) {
            if (in == null) {
                throw new IllegalStateException("Payload bytecode missing");
            }
            bytes = in.readAllBytes();
        }

        Class<?> defaultHidden = Bridge.define(bytes, false).lookupClass();
        Class<?> nestmateHidden = Bridge.define(bytes, true).lookupClass();

        System.out.println("lookupClass: " + Bridge.class.getSimpleName());
        System.out.println("lookupNestHost: " +
                Bridge.class.getNestHost().getSimpleName());
        System.out.println("defaultIsHidden: " + defaultHidden.isHidden());
        System.out.println("defaultSelfHost: " +
                (defaultHidden.getNestHost() == defaultHidden));
        System.out.println("defaultIsNestmate: " +
                defaultHidden.isNestmateOf(Bridge.class));
        System.out.println("newIsHidden: " + nestmateHidden.isHidden());
        System.out.println("newHostMatchesOuter: " +
                (nestmateHidden.getNestHost() == HiddenNestDemo.class));
        System.out.println("newIsNestmateOfBridge: " +
                nestmateHidden.isNestmateOf(Bridge.class));
        System.out.println("newIsNestmateOfPayload: " +
                nestmateHidden.isNestmateOf(Payload.class));
        System.out.println("inGetNestMembers: " +
                Arrays.asList(HiddenNestDemo.class.getNestMembers())
                        .contains(nestmateHidden));

        Method callJoined = nestmateHidden.getDeclaredMethod("call");
        System.out.println("joinedCall: " + callJoined.invoke(null));

        Method callDefault = defaultHidden.getDeclaredMethod("call");
        try {
            callDefault.invoke(null);
            System.out.println("defaultCall: unexpected-success");
        } catch (InvocationTargetException e) {
            System.out.println("defaultCause: " +
                    e.getCause().getClass().getSimpleName());
        }
    }
}
```

### 5.1. Compile and run

Use a modern JDK **that supports Java 15 target**:

```bash
javac --release 15 HiddenNestDemo.java
java HiddenNestDemo
```

**Exact stdout verified by actual execution** with `javac --release 15`:

```text
lookupClass: Bridge
lookupNestHost: HiddenNestDemo
defaultIsHidden: true
defaultSelfHost: true
defaultIsNestmate: false
newIsHidden: true
newHostMatchesOuter: true
newIsNestmateOfBridge: true
newIsNestmateOfPayload: true
inGetNestMembers: false
joinedCall: private-ok
defaultCause: IllegalAccessError
```

When compiling the file, `javac` produces at least `HiddenNestDemo.class`, `HiddenNestDemo$Bridge.class`, and `HiddenNestDemo$Payload.class`. **You must keep the generated `Payload.class` file with the `$` character in its name as expected by the program** on the classpath; `getResourceAsStream(...)` reads its bytecode. If you rename the class file or package only the outer class, reading the resource will fail.

This example runs with **trusted bytecode compiled by the program itself**; in real applications, accepting third-party bytecode is a separate design and access-control decision.

### 5.2. Analyzing the output by group

**Lookup identity and host.** `Bridge.define` calls `MethodHandles.lookup()` directly inside `Bridge`'s body, so the actual lookup class is `Bridge.class`. However, `Bridge.class.getNestHost()` is `HiddenNestDemo.class`. Thus, the hidden class with `NESTMATE` receives `HiddenNestDemo.class` as its host.

**Class without NESTMATE.** `defaultHidden.isHidden() == true` and `defaultHidden.getNestHost() == defaultHidden`, so `isNestmateOf(Bridge.class)` returns `false`. Even though the original bytecode came from `Payload`, the template's `NestHost` attribute does not grant the default hidden class permission to read `HiddenNestDemo`'s private method.

**Class with NESTMATE.** `nestmateHidden.getNestHost() == HiddenNestDemo.class` and `isNestmateOf(Bridge.class) == true`. That relationship also holds with `Payload.class` because `Payload` is a regular member of the same nest. Calling `call()` returns `"private-ok"`: the hidden class accessed the host's private method `secret()` under nestmate rules.

**Failure in the default class.** `defaultHidden.getDeclaredMethod("call")` still returns the metadata of the public method. However, when executing the bytecode inside `call()` to invoke `HiddenNestDemo.secret()`, the JVM checks private access and throws **`IllegalAccessError`**. Because we invoked the method via reflection, `Method.invoke` wraps the underlying error in an `InvocationTargetException`; the program prints the class name of `e.getCause()`, which is `IllegalAccessError`. This is a difference in **the permissions of the executing bytecode**, not a failure of `getDeclaredMethod` to find the method.

**Listing nest members.** `inGetNestMembers: false` **does not contradict** `newIsNestmateOfBridge: true`. `Class.getNestMembers()` lists only the members recorded in the host's `NestMembers` metadata (and successfully verified); it **does not list hidden classes added dynamically** via `defineHiddenClass(..., NESTMATE)`.

## 6. APIs for checking the relationship accurately

| API | Question answered | Important notes |
| --- | --- | --- |
| `lookup.lookupClass()` | Which class is the lookup class of this Lookup? | This is the anchor for determining the nest with NESTMATE |
| `lookup.lookupClass().getNestHost()` | Who is the nest host of the lookup class? | Can be an outer class, not the lookup class itself |
| `hidden.getNestHost()` | Who is the nest host of the new hidden class? | With NESTMATE, matches the lookup class's host |
| `hidden.isNestmateOf(lookup.lookupClass())` | Do the two classes share a nest? | Direct verification method, more accurate than inferring from names |
| `hidden.isHidden()` | Is this a hidden class? | No need to infer from `/` in the name |
| `host.getNestMembers()` | Which static nest members does the host record? | **Does not list dynamically added hidden nestmates** |
| `hidden.getName()` | What is the runtime name of the hidden class? | Has a JVM-generated suffix; not a binary name for lookup |
| `lookup.defineHiddenClass(bytes, initialize, NESTMATE)` | Creates a hidden class belonging to the lookup class's nest | Requires lookup privileges and valid bytes |

A concise verification suitable for a program that already has `Lookup sourceLookup` and `Class<?> generated`:

```java
boolean joinsLookupNest = generated.isNestmateOf(sourceLookup.lookupClass());
boolean sameHost = generated.getNestHost()
        == sourceLookup.lookupClass().getNestHost();
```

Both checks apply when defining a class with `NESTMATE`, but **you should not use the result of `host.getNestMembers()` to decide whether a hidden class is a nestmate**. That API returns a list that excludes newly dynamically added hidden members.

## 7. What actually grants private read permission?

In Java, private access among nestmates is established by the JVM according to the verified nest relationship. Therefore:

1. `NESTMATE` places the new class into the same nest as the lookup class (by nest host), thereby allowing access to private members of classes/interfaces in that nest.
2. Without `NESTMATE`, the new hidden class serves as its own nest host; sharing the same **package**, the same **template bytecode**, or the same **class loader** is not enough to read another class's private members.
3. `getDeclaredMethod(...)` can inspect method metadata regardless of whether invoking it will succeed. The JVM performs the access check when bytecode or reflection/method handles access the member.
4. For reflection from an external caller, granting a hidden class access to private members of the nest **does not automatically grant external callers equivalent permissions**. For example, `Class.getDeclaredField("secret")` can look up metadata, but `Field.get(...)` is still subject to the caller's access checks.
5. `ClassOption.NESTMATE` is not a way to bypass permissions arbitrarily. Creating a hidden class still requires a sufficiently privileged Lookup and bytecode in an allowed runtime package.

For example, if a framework creates a hidden class in a nest hosted by `Host`, the hidden class's bytecode can call `Host.privateMethod()` under nestmate rules. That **does not mean** any class outside the nest can call `Host`'s private methods via reflection regardless of module/access policies.

### Obtaining a private member with MethodHandles

A `Lookup` with sufficient privileges on the appropriate class can create a MethodHandle to accessible members. In current JDKs, method handle access checks happen **when creating the handle** according to the Lookup's privileges, unlike `Method.invoke`, which uses reflection's access-checking model.

This is another option for frameworks that need dynamic invocation and hold a valid privileged lookup; the core topic of this lesson remains **the nest host of the lookup class**. Do not pass a highly privileged lookup across a public API when the recipient is not authorized to use those privileges.

## 8. Distinguishing NESTMATE from STRONG and initialize

`Lookup.defineHiddenClass(bytes, initialize, options...)` has independent components:

- **`ClassOption.NESTMATE`:** determines **whether the new hidden class joins the lookup class's nest**.
- **`ClassOption.STRONG`:** determines a strong relationship with the defining class loader and unloading behavior; it does not choose the nest host and does not grant private access.
- **`initialize`:** chooses whether to initialize the class upon definition; it does not determine the nest relationship.

Example of three calls (assuming `lookup` has sufficient privileges and `bytes` is valid):

```java
// Default hidden class: separate nest, no immediate initialization requested.
lookup.defineHiddenClass(bytes, false);

// Join the lookup class's nest, no immediate initialization requested.
lookup.defineHiddenClass(bytes, false,
        MethodHandles.Lookup.ClassOption.NESTMATE);

// Join the lookup class's nest and establish a strong relationship with the loader.
lookup.defineHiddenClass(bytes, false,
        MethodHandles.Lookup.ClassOption.NESTMATE,
        MethodHandles.Lookup.ClassOption.STRONG);
```

These three snippets illustrate **API usage**, not standalone Java programs. They should not be interpreted as meaning any bytecode will define successfully: a valid classfile, supported version, matching package, Lookup privileges, and linkage constraints are still required.

Under the current contract, default hidden classes can be unloaded by the JVM independently of the defining class loader when no live references remain; `STRONG` makes the lifecycle relationship resemble that of a regular class. **Do not choose `STRONG` just to fix a private access error.** If your design requires private interaction within a nest, the decisive components are `NESTMATE` and appropriate lookup privileges.

## 9. Common pitfalls

### Pitfall 1: Mistaking the lookup class for the nest host

If `lookup.lookupClass() == Host.Worker.class`, do not conclude that a hidden class with NESTMATE will have `Host.Worker.class` as its host. You must check `Host.Worker.class.getNestHost()`. In the runnable example, the actual host is `HiddenNestDemo.class`.

### Pitfall 2: Trusting the template bytecode's NestHost

A `Payload.class` file compiled as a nested member may contain nest metadata. When defining a hidden class, **the hidden class's nest is determined by the options**. Without NESTMATE, it defaults to a nest containing only itself; with NESTMATE, the host is the lookup class's host.

### Pitfall 3: Using getNestMembers to deny nestmate membership

`host.getNestMembers()` can omit `hidden` even when `hidden.isNestmateOf(host)` returns `true`. This is **the API contract**, not a sign that the JVM added the new class to the nest incorrectly.

### Pitfall 4: Thinking same package is enough to read private members

Package-private access and private nestmate access are two different scopes. `NESTMATE` establishes a nestmate relationship; it is not a way to turn `private` into package-private or public.

### Pitfall 5: Assuming all IllegalAccessException and IllegalAccessError are identical

`defineHiddenClass` can throw **`IllegalAccessException`** when the Lookup lacks full privilege access; `Method.invoke` can throw `IllegalAccessException` when the caller lacks reflection access. However, when *the hidden class's bytecode* attempts an illegal private member access, the JVM may report **`IllegalAccessError`**. In the example, `Method.invoke` wraps this error in `InvocationTargetException`, and `getCause()` is `IllegalAccessError`.

### Pitfall 6: Using the hidden class's name to look it up again

A hidden class cannot be discovered via `Class.forName(hidden.getName())` because it has no normal binary name. Retain the `Class<?>`, `Lookup`, instance, or MethodHandle returned when the class was created.

### Pitfall 7: Testing private access with reflection from another class

If a class outside the nest tries to read `Host`'s private member via reflection, an error may arise from **the caller's access**, even when the hidden class is genuinely a nestmate of `Host`. To test nest access, use **code executing inside the hidden class**, such as `Payload.call()` in this lesson, rather than confusing it with the reflection caller's permissions.

### Pitfall 8: Treating a hidden class as a sandbox boundary

Hidden classes restrict discovery and referencing by name, but they do not by themselves grant or isolate all privileges. Lookup privileges, private access, module boundaries, input bytecode, and the privileges of code-generating components still require proper design and control.

## 10. Testing edge cases across both modes

When writing tests for a hidden-class generation mechanism, verify at least:

| Test | Without NESTMATE | With NESTMATE |
| --- | --- | --- |
| `hidden.isHidden()` | `true` | `true` |
| `hidden.getNestHost() == hidden` | `true` | `false` if the lookup class belongs to another nest |
| `hidden.getNestHost() == lookup.lookupClass().getNestHost()` | Usually `false` | `true` |
| `hidden.isNestmateOf(lookup.lookupClass())` | `false` | `true` |
| Hidden code calls host's private method | Denied unless another permission applies | Allowed under the nestmate relationship |
| `host.getNestMembers().contains(hidden)` | Not applicable as a test of its own nest | Unreliable for checking hidden nestmates; the list excludes dynamically added hidden classes |

The second row is conditional: if by coincidence the lookup class's host were the hidden class itself, the expression could differ, though in a `defineHiddenClass` call from a distinct existing lookup class as in the example, the two `Class` objects differ. In practice, **prefer checking `isNestmateOf` and comparing actual nest hosts**.

Safe test suites should also verify:
- **Nested lookup class**: ensure the nest host comes from `getNestHost()` rather than assuming the lookup class itself.
- **Classfile with NestHost attribute**: verify it is not implicitly inherited when `NESTMATE` is omitted.
- **Private access**: invoke the member directly from inside hidden code; inspect the exact cause when a reflection call wraps an exception.
- **Class identity**: compare `Class<?>` objects and avoid hard-coding hidden class name suffixes.
- **Lifecycle**: if a system caches dynamically generated `Class`/`Lookup`/`MethodHandle` instances, define clearly when references are released.

## 11. Review questions with answers

**Q1.** `lookup.lookupClass()` is `Host.Helper.class`, and `Host.Helper.class.getNestHost()` is `Host.class`. When calling `defineHiddenClass(bytes, false, NESTMATE)`, who is the nest host of the new class?

**Answer:** **`Host.class`**, because the JVM takes the lookup class's nest host rather than making the lookup class a new host by default.

**Q2.** Bytecode is taken from a nested class that has the host's NestHost metadata. If a hidden class is defined **without** NESTMATE, can it automatically read the host's private members?

**Answer:** **No**. By default, a hidden class has a nest containing only itself; the template bytecode's NestHost metadata does not determine the hidden class's nest.

**Q3.** `newHidden.isNestmateOf(Host.class)` is true while `Arrays.asList(Host.class.getNestMembers()).contains(newHidden)` is false. Is that a contradiction?

**Answer:** **No**. Dynamically added hidden classes are excluded from `getNestMembers()` per the API contract.

**Q4.** In the demo, why does `callDefault.invoke(null)` fail while `getDeclaredMethod("call")` succeeds?

**Answer:** Inspecting method metadata is separate from permission to execute bytecode. When a method in a hidden class outside the nest attempts to call the private `HiddenNestDemo.secret()`, the JVM reports `IllegalAccessError`, and reflection wraps it in `InvocationTargetException`.

**Q5.** Does passing `STRONG` replace `NESTMATE` when private access is needed?

**Answer:** **No.** `STRONG` relates to lifecycle/unloading with the class loader; `NESTMATE` determines whether the new class joins the lookup class's nest.

**Q6.** Should you rely on the string `hidden.getName()` to restore a hidden class after a restart?

**Answer:** **No.** A hidden class name is not a binary name usable by `Class.forName`. Retain the `Class`/`Lookup`/handle provided by the class-generation mechanism if you need to operate on it during the runtime lifecycle.

**Completion criteria:** You accurately distinguish the three concepts **lookup class**, **nest host of the lookup class**, and **new hidden class**, explain what changes with NESTMATE, predict private access behavior, and write tests using `getNestHost()` + `isNestmateOf()` without relying on `getNestMembers()`.

## 12. Standard and still-applicable documentation

- [Java SE 15 API – `MethodHandles.Lookup#defineHiddenClass`](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): rules for creating hidden classes, lookup privilege requirements, package, NESTMATE option, and lifecycle.
- [Java SE 15 API – `Lookup.ClassOption`](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.ClassOption.html): `NESTMATE` and `STRONG`, two distinct meanings.
- [Java SE 15 API – `Class`](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/lang/Class.html): `getNestHost()`, `isNestmateOf()`, `getNestMembers()`, and `isHidden()`.
- [Java SE 26 API – `MethodHandles.Lookup`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): cross-check of the API and contract still in effect on modern JDKs.
- [Java SE 26 API – `Class`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Class.html): `getNestMembers` contract excluding dynamically added hidden classes.
- [OpenJDK JEP 371 – Hidden Classes](https://openjdk.org/jeps/371): design goals for hidden classes, ability to join a nest, and relationship with class loading.
- [JVMS §5.4.4 – Access Control](https://docs.oracle.com/javase/specs/jvms/se15/html/jvms-5.html#jvms-5.4.4): nest relationship and private access checks in the JVM.

**Key takeaway:** With `defineHiddenClass(bytes, ..., NESTMATE)`, **the nest host of the new class = the nest host of the lookup class**. Without `NESTMATE`, the hidden class serves as its own host; `getNestMembers()` is not an enumeration of all dynamically added hidden nestmates.