# MethodHandles.Lookup and the Access-Checking Context When Defining Hidden Classes (Java 15+)

## 1. The Core Problem

Since **Java 15**, Java officially supports **hidden classes** through `MethodHandles.Lookup.defineHiddenClass(...)`. This mechanism serves code-generation frameworks, language implementations, internal proxy generators, or systems that need to create classes for use in a narrow scope, **rather than ordinary classes that can be looked up by binary name**.

The method has the signature:

~~~java
MethodHandles.Lookup defineHiddenClass(
        byte[] bytes,
        boolean initialize,
        MethodHandles.Lookup.ClassOption... options)
        throws IllegalAccessException;
~~~

The `bytes` content must be a **valid class file**; the method defines a hidden class and returns a **new `Lookup` with the hidden class itself as `lookupClass()`**. The key point of this lesson is that **the permission to create a class and the permission to access members do not depend on where the byte array is held**, but on the **context and access capabilities of the `Lookup` object**.

This is the current API, which continues to be used on newer JDKs; no internal APIs or preview mechanisms are needed.

## 2. Lookup Is an Access Capability, Not Just a Method Finder

`java.lang.invoke.MethodHandles.Lookup` stores the **class identity used as the access-checking context** (*lookup class*) and the **access modes** granted to that object. When calling methods such as `findStatic`, `findVirtual`, `findGetter`, or `findConstructor`, Java checks the **target class, target member, module, and Lookup privileges** before creating the corresponding `MethodHandle`.

Example:

~~~java
MethodHandles.Lookup here = MethodHandles.lookup();
Class<?> callerClass = here.lookupClass();
boolean full = here.hasFullPrivilegeAccess();
~~~

`MethodHandles.lookup()` is a **caller-sensitive** method: the original context is established based on the **class that directly calls** it. Calling it from another helper and then passing the `Lookup` elsewhere does not automatically change the privileges to those of the recipient.

**Distinguishing two checking times:**

1. **Creating a MethodHandle:** `Lookup.findStatic(...)` and related factories perform access checks when creating the handle; a nonexistent member leads to an exception such as `NoSuchMethodException`, while insufficient privileges lead to `IllegalAccessException`.
2. **Invoking an existing MethodHandle:** the handle usually does not repeat `Lookup` access checks on every invocation. Therefore, sharing a privileged handle or a privileged `Lookup` means **delegating an actual capability**, not merely passing lookup information.

Accordingly, **do not provide a `Lookup` with private privileges to untrusted code**.

### Common Types of Lookup

| Creation method | Context and meaning |
| --- | --- |
| `MethodHandles.lookup()` | `Lookup` of the calling class, usually having **full privilege** for the original class; capable of private access within the corresponding class/nest and module. |
| `MethodHandles.publicLookup()` | Very limited public capability, able to use only public members belonging to types/packages publicly exported under the corresponding rules. Cannot be used to arbitrarily define a hidden class. |
| `lookup.in(Target.class)` | Switches the lookup class to another type without **elevating privileges**; modes may be lost during the transition. |
| `lookup.dropLookupMode(mode)` | Proactively reduces privileges; there is no symmetric operation to restore lost privileges on its own. |
| `MethodHandles.privateLookupIn(Target.class, callerLookup)` | Requests a `Lookup` with private access on `Target` **when access and module conditions permit**. Not a tool for arbitrarily bypassing module boundaries. |

Access modes are reflected through `lookupModes()`, including modes such as `PUBLIC`, `PRIVATE`, `PACKAGE`, `PROTECTED`, `MODULE`, and `ORIGINAL`. **Full privilege** here requires both `PRIVATE` **and** `MODULE` capabilities. One should not equate "public access" or "having private without module" with the ability to define a hidden class.

`ORIGINAL` is a distinct privilege of a lookup originating from an original context (or the special lookup returned when creating a hidden class), with other effects such as supporting certain caller-sensitive methods. **There is no need to infer `ORIGINAL` from a class name or from public access level**.

## 3. Access-Checking Rules of defineHiddenClass

`Lookup.defineHiddenClass(bytes, initialize, options)` does not accept an arbitrary `ClassLoader` to bypass controls. The essential constraints are:

1. **`Lookup` must have full privilege:** lacking `PRIVATE` or `MODULE` access results in `IllegalAccessException`.
2. **The byte array must contain a valid class file:** the JVM checks structure, class file version, linking, and bytecode verification. Malformed data can cause `ClassFormatError`, `UnsupportedClassVersionError`, `VerifyError`, or appropriate `LinkageError`s.
3. **The class name inside the class file must belong to the same package as `lookupClass()`.** You cannot use a `Lookup` from one package to define a hidden class from a class file declaring a different package; that situation is rejected with `IllegalArgumentException`.
4. **The hidden class is defined in the same runtime package, module, and protection domain as the lookup class**, using the class loader associated with the lookup class. This is an important condition for package/module access.
5. **`initialize` controls class initialization:** `true` causes the JVM to perform initialization of the new class; `false` does not proactively run the class initializer at the time of `defineHiddenClass` (initialization may occur later according to Java rules).
6. **`options`** includes `NESTMATE` and `STRONG`, controlling nest membership and lifetime coupling with the class loader, respectively.

Class file data can be compiled from a template class. In the standalone example in section 6, the program reads `HiddenLookupDemo$Template.class` and defines **a new hidden class**, rather than directly reusing the normally named `Class<?>` of `Template`.

### Why Are Only Same-Package Class Files Allowed?

`Lookup` is evidence of the access capability of trusted code within a package/module scope. If a hidden class could be defined in any package merely by supplying bytes, calling code would have the opportunity to place a new class alongside package-private members to which it originally had no access. The **same package** and **full privilege** constraints prevent that usage.

Remember that these two conditions are **independent**: a sufficiently privileged `Lookup` with bytecode in a different package still fails; bytecode in the right package with an under-privileged `Lookup` still fails.

## 4. A Hidden Class Is Not a Class with a Normal Binary Name

A class created by `defineHiddenClass` has the following characteristics:

- `hiddenLookup.lookupClass().isHidden()` returns `true`.
- `Class.getName()` of a hidden class has a form consisting of a base name and a **slash `/` plus a JVM-generated suffix**, which is **not a valid binary name**. Do not compare against a specific suffix because it is unstable.
- The hidden class cannot be looked up again via `Class.forName(String)`, `ClassLoader.loadClass(String)`, or `Lookup.findClass(String)` using that name.
- Instead of looking it up by name, frameworks retain the **`Class<?>`**, **`Lookup`**, or **`MethodHandle`** returned when defining the class.
- A hidden class does not become a type that can be used as a normal class name in another class's constant pool. It is especially suited for implementation classes whose lifecycle is tied to a framework.

**Two options worth distinguishing:**

| Option | Effect |
| --- | --- |
| Without `NESTMATE` | The hidden class defaults to residing in its own nest; same package/module **does not mean** it can read `private` members of the class that created it. |
| `ClassOption.NESTMATE` | Places the hidden class into the **same nest as the lookup class**, allowing members within the nest to apply private access under nestmate rules. |
| `ClassOption.STRONG` | Creates a strong lifetime relationship with the defining class loader like a normal class; without `STRONG`, the hidden class may be reclaimed even while the loader remains reachable if no other references keep it alive. |

`STRONG` does not grant additional permission to read private members; `NESTMATE` is not a "keep class forever" flag. While a hidden class is in use via a reachable `Class` or handle, the JVM must still retain the necessary objects. Do not infer exact GC or unloading timing from examples.

## 5. Why Does NESTMATE Change Private Access Permissions?

Suppose the host class `HiddenLookupDemo` has a method:

~~~java
private static String secret() {
    return "ACCESS_GRANTED";
}
~~~

If you only create a hidden class via `owner.defineHiddenClass(classBytes, true)`, you obtain a `Lookup` with full privilege **for the hidden class**. That **does not by default** grant access to private members of `HiddenLookupDemo` because the two classes are not yet in the same nest. A call of the form:

~~~java
isolated.findStatic(
        HiddenLookupDemo.class,
        "secret",
        MethodType.methodType(String.class));
~~~

will be rejected with `IllegalAccessException`.

Conversely, creating it with `ClassOption.NESTMATE` and using the returned `Lookup`:

~~~java
MethodHandles.Lookup nestmate = owner.defineHiddenClass(
        classBytes, true, MethodHandles.Lookup.ClassOption.NESTMATE);

MethodHandle readSecret = nestmate.findStatic(
        HiddenLookupDemo.class,
        "secret",
        MethodType.methodType(String.class));
~~~

will allow creating the handle in the example because the hidden class has become a **nestmate** of the host class, and the lookup has the necessary modes. This does not mean "a hidden class can freely access private members of every class in the module"; access permissions are constrained by the **nest**, class relationships, and `Lookup` context.

The snippets above are **excerpts**; the standalone program below demonstrates both the denied case and the permitted case.

## 6. Standalone Runnable Example on Java 17+

Create the file **`HiddenLookupDemo.java`** and save it with UTF-8 encoding. The file contains both the host class and a nested static template class; `javac` produces `HiddenLookupDemo.class` along with `HiddenLookupDemo$Template.class`. Run it from the directory containing the `.class` files.

~~~java
import java.io.InputStream;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.util.Objects;

public class HiddenLookupDemo {
    private static String secret() {
        return "ACCESS_GRANTED";
    }

    public static class Template {
        public static String greet(String person) {
            return "Hello " + person;
        }
    }

    public static void main(String[] args) throws Throwable {
        byte[] classBytes;
        try (InputStream in = Objects.requireNonNull(
                HiddenLookupDemo.class.getResourceAsStream("HiddenLookupDemo$Template.class"))) {
            classBytes = in.readAllBytes();
        }

        MethodHandles.Lookup owner = MethodHandles.lookup();
        MethodHandles.Lookup publicOnly = MethodHandles.publicLookup();
        MethodHandles.Lookup noPrivate = owner.dropLookupMode(MethodHandles.Lookup.PRIVATE);
        System.out.println("ownerFull=" + owner.hasFullPrivilegeAccess());
        System.out.println("publicFull=" + publicOnly.hasFullPrivilegeAccess());

        try {
            publicOnly.defineHiddenClass(classBytes, false);
            System.out.println("publicDefine=UNEXPECTED");
        } catch (IllegalAccessException expected) {
            System.out.println("publicDefine=DENIED");
        }

        try {
            noPrivate.defineHiddenClass(classBytes, false);
            System.out.println("reducedDefine=UNEXPECTED");
        } catch (IllegalAccessException expected) {
            System.out.println("reducedDefine=DENIED");
        }

        MethodHandles.Lookup isolated = owner.defineHiddenClass(classBytes, true);
        Class<?> isolatedType = isolated.lookupClass();
        System.out.println("hidden=" + isolatedType.isHidden());
        System.out.println("sameModule=" + (isolatedType.getModule() == HiddenLookupDemo.class.getModule()));
        System.out.println("samePackage=" + (isolatedType.getPackageName().equals(HiddenLookupDemo.class.getPackageName())));
        System.out.println("isolatedFull=" + isolated.hasFullPrivilegeAccess());
        System.out.println("selfNest=" + (isolatedType.getNestHost() == isolatedType));
        MethodHandle greet = isolated.findStatic(
                isolatedType, "greet", MethodType.methodType(String.class, String.class));
        System.out.println("greet=" + (String) greet.invokeExact("An"));

        try {
            isolated.findStatic(HiddenLookupDemo.class, "secret",
                    MethodType.methodType(String.class));
            System.out.println("isolatedSecret=UNEXPECTED");
        } catch (IllegalAccessException expected) {
            System.out.println("isolatedSecret=DENIED");
        }

        try {
            Class.forName(isolatedType.getName());
            System.out.println("classForName=UNEXPECTED");
        } catch (ClassNotFoundException expected) {
            System.out.println("classForName=NOT_FOUND");
        }

        MethodHandles.Lookup nestmate = owner.defineHiddenClass(
                classBytes, true, MethodHandles.Lookup.ClassOption.NESTMATE);
        System.out.println("nestHost=" + (nestmate.lookupClass().getNestHost() == HiddenLookupDemo.class));
        MethodHandle readSecret = nestmate.findStatic(
                HiddenLookupDemo.class, "secret", MethodType.methodType(String.class));
        System.out.println("nestSecret=" + (String) readSecret.invokeExact());

        MethodHandles.Lookup privateOnTemplate =
                MethodHandles.privateLookupIn(Template.class, owner);
        System.out.println("privateLookupFull=" + privateOnTemplate.hasFullPrivilegeAccess());
        try {
            MethodHandles.privateLookupIn(Template.class, publicOnly);
            System.out.println("publicPrivateLookup=UNEXPECTED");
        } catch (IllegalAccessException expected) {
            System.out.println("publicPrivateLookup=DENIED");
        }
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 -encoding UTF-8 HiddenLookupDemo.java
java HiddenLookupDemo
~~~

**Exact stdout** when running the program on a modern JDK (compiled with `--release 17` and verified in practice):

~~~text
ownerFull=true
publicFull=false
publicDefine=DENIED
reducedDefine=DENIED
hidden=true
sameModule=true
samePackage=true
isolatedFull=true
selfNest=true
greet=Hello An
isolatedSecret=DENIED
classForName=NOT_FOUND
nestHost=true
nestSecret=ACCESS_GRANTED
privateLookupFull=true
publicPrivateLookup=DENIED
~~~

Explanation by group:

- `ownerFull=true`: the `MethodHandles.lookup()` call occurs directly inside the host class, providing a lookup with full privileges.
- `publicDefine=DENIED` and `reducedDefine=DENIED`: using `publicLookup()` or dropping `PRIVATE` privilege is insufficient for `defineHiddenClass`.
- `hidden=true`, `sameModule=true`, `samePackage=true`: proves the generated class is a hidden class within the lookup's package/module context.
- `isolatedFull=true` does not contradict `isolatedSecret=DENIED`: **the hidden class's full privilege does not automatically make it a nestmate of the host class**.
- `greet=Hello An`: looks up and invokes the hidden class's own `public static` method using the returned `Lookup`.
- `classForName=NOT_FOUND`: a hidden class cannot be looked up again by an ordinary binary name.
- `nestHost=true` and `nestSecret=ACCESS_GRANTED`: `NESTMATE` properly establishes private access with the host class.
- `privateLookupFull=true`: `privateLookupIn(Template.class, owner)` is valid because the template class is in the same module and `owner` has the required privileges.
- `publicPrivateLookup=DENIED`: `publicLookup()` cannot elevate itself into a private lookup.

Do not print `hiddenClass.getName()` for exact comparison because the JVM generates an unstable identifier suffix. The sample uses **booleans and expected strings** for reproducible testing.

## 7. privateLookupIn and Cross-Module Access Checks

`MethodHandles.privateLookupIn(Target.class, callerLookup)` allows switching the private context to a target class **only when the following conditions are met**:

1. `callerLookup` has both `PRIVATE` and `MODULE` modes (full privilege).
2. `Target` is a valid class kind for this API (not a primitive or array).
3. If both classes are in the **same module**, a private lookup on `Target` can be obtained with an appropriate new context.
4. If the two classes belong to **different modules**, the caller's module must **read** the target module, and the target module must **`opens` the package containing the target class** to the caller's module. Ordinary `exports` for public access alone is insufficient for deep reflection/private lookup.

**Illustrative** example, not standalone runnable code because actual module configuration is required:

~~~java
MethodHandles.Lookup root = MethodHandles.lookup();
MethodHandles.Lookup target =
        MethodHandles.privateLookupIn(Target.class, root);
~~~

If privileges/modules are invalid, the call may throw `IllegalAccessException`. If it succeeds with a **cross-module target**, the returned lookup **no longer has `MODULE` access**. It may have appropriate private privileges to look up members of the target, but **lacks the full privilege needed to further call `defineHiddenClass`**. Always verify the full conditions rather than inferring from being able to access a private member.

**Do not confuse `Lookup.in(Target.class)` with `privateLookupIn(Target.class, root)`:** `in` only shifts context and can reduce privileges; it cannot be used to escalate private privileges. Even `privateLookupIn` is constrained by module readability/opens mechanisms.

In the example in section 6, all classes belong to the same unnamed module (*unnamed module*), so `privateLookupIn(Template.class, owner)` succeeds. That example **does not prove** that an arbitrary named module can open access to another module.

## 8. Where Are Access Checks Performed, and Which Errors Should Be Distinguished?

| Situation | Typical result | Resolution |
| --- | --- | --- |
| `publicLookup().defineHiddenClass(bytes, false)` | `IllegalAccessException` | Requires a valid lookup with full privilege from a trusted context. |
| `lookup.dropLookupMode(PRIVATE).defineHiddenClass(...)` | `IllegalAccessException` | Lacks sufficient private/module access. Cannot re-elevate privileges with `in(...)`. |
| Bytes are a class file in a different package from the lookup class | `IllegalArgumentException` | Generate/compile the class file in the proper package by design. |
| Bytes are not a valid class file | `ClassFormatError` or linking/verification error depending on cause | Check the byte generation source, class file version, and bytecode. |
| `isolated.findStatic(host, "secret", ...)` when not in the same nest | `IllegalAccessException` | Use `NESTMATE` if the security contract permits and the nest relationship is intentional. |
| `Class.forName(hiddenClass.getName())` | `ClassNotFoundException` | Retain the returned `Class<?>` or `Lookup` instead of looking up the hidden class by name. |
| `privateLookupIn(target, publicLookup())` | `IllegalAccessException` | Do not use a public lookup to request private access; valid privileges and module `opens` are required. |
| Creating a MethodHandle with wrong member name or signature | `NoSuchMethodException` (for a method), or corresponding exception | Specify the exact name, static/instance kind, and `MethodType`. |
| `initialize=true` and static initializer fails | May result in `ExceptionInInitializerError` | Do not run initialization on untrusted bytecode; test side effects. |

**Errors when creating a hidden class**, **errors when creating a MethodHandle**, and **errors when invoking a MethodHandle** are three distinct stages. For example, an `invokeExact` handle also requires matching parameter/return types; a `WrongMethodTypeException` is not a missing-`PRIVATE` error on `Lookup`.

## 9. Security and Practical Design

- **Treat `Lookup` as a capability:** `MethodHandles.lookup()` returns privileges bound to the original caller; do not hand it out as-is to untrusted libraries or plugins.
- **Do not arbitrarily grant `NESTMATE` to externally received class files:** a hidden class in the same nest can access private members under JVM rules. If bytecode comes from an untrusted source, it can exploit nest privileges when initialized or executed.
- **Do not expect hidden classes to be a sandbox:** the word "hidden" refers to discoverability by name/linkage and lifecycle, **not** a security isolation mechanism.
- **Verify package/module/byte source:** only a class file in the same package and a sufficiently privileged `Lookup` are valid for the intended use; missing either one is an error.
- **Choose `initialize` deliberately:** set `true` only when you want to proactively run the class initializer; consider side effects of `<clinit>`.
- **Hold references when long lifetime is needed:** if the application needs a hidden class to live as long as the loader's lifecycle, evaluate `STRONG` and memory costs; do not assume every hidden class is retained forever.
- **Prefer official APIs:** use `Lookup.defineHiddenClass` instead of legacy internal anonymous-class definition mechanisms. `Unsafe` is not needed for this on modern Java.

### Self-Review Checklist Before Writing a Framework

1. **Which class** did the `Lookup` come from and **which modes** does it still have? Check `lookupClass()`, `lookupModes()`, and `hasFullPrivilegeAccess()`.
2. Do the bytes describe a valid class file **in the same package** as the lookup class?
3. Does the framework genuinely need the hidden class to be **in the same nest** for private access, or just an isolated class?
4. When using `privateLookupIn` across modules, are **reads/opens** satisfied and does the returned lookup still retain `MODULE`?
5. Does the code retain the necessary `Class<?>`/`MethodHandle` objects without relying on `Class.forName` or a name with an unstable suffix?
6. Does the hidden class need immediate initialization, and may the input bytecode be considered trusted?

## 10. Authoritative Documentation Still Applicable

- [Java SE 26 — MethodHandles.Lookup](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): `defineHiddenClass`, contextual access, `lookupModes`, `hasFullPrivilegeAccess`, `ClassOption`, and module/package requirements.
- [Java SE 26 — MethodHandles](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.html): `lookup()`, `publicLookup()`, and `privateLookupIn(...)`.
- [Java SE 26 — Lookup.ClassOption](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.ClassOption.html): current definition of `NESTMATE` and `STRONG`.
- [JEP 371 — Hidden Classes](https://openjdk.org/jeps/371): design specification that introduced hidden classes as an official feature in Java 15.

Conclusion: **`defineHiddenClass` checks the capabilities of `Lookup`, not just bytecode validity**. The hidden class receives the proper module/package and its own `Lookup` context; permission to read private members of the host class only appears when proper access conditions and nest relationship are present. These Java 15+ rules remain in effect.