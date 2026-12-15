# **Full Privilege** Conditions of `MethodHandles.Lookup` When Defining Hidden Classes (Java 15+)

## 1. Goal and Concept

Since **Java 15**, Java provides *hidden classes* through `MethodHandles.Lookup.defineHiddenClass(...)` (JEP 371). This is a class defined by the JVM to serve code-generation mechanisms and internal implementations such as runtime frameworks; it **cannot be looked up again by an ordinary name** via `Class.forName(...)` or `ClassLoader.loadClass(...)`.

Not every `MethodHandles.Lookup` object is permitted to define a hidden class. The API requires the `Lookup` to have **full privilege access** — full access rights **within the context of the class and module that the `Lookup` represents**, not arbitrary omnipotent access across every module in the JVM.

Core condition:

> A `Lookup` has **full privilege access** when it has **both `PRIVATE` and `MODULE` modes simultaneously**.

~~~java
import java.lang.invoke.MethodHandles;

MethodHandles.Lookup lookup = MethodHandles.lookup();

boolean allowed = lookup.hasFullPrivilegeAccess();
int modes = lookup.lookupModes();
int required = MethodHandles.Lookup.PRIVATE | MethodHandles.Lookup.MODULE;
boolean hasRequiredModes = (modes & required) == required;
~~~

Both `allowed` and `hasRequiredModes` are `true` for a `lookup` created directly in the calling class as shown above.

`Lookup.hasFullPrivilegeAccess()` is a **more readable and purpose-built** way to check than manually parsing the bitmask. The method has existed since Java 15 and remains supported in current Java.

## 2. Why Are Both `PRIVATE` and `MODULE` Required?

`MethodHandles.Lookup` is a **capability object**: it carries the lookup class identity (`lookupClass()`) and the modes permitting access checks when finding method handles, accessing members, or defining classes.

| Mode | Role to understand |
| --- | --- |
| `PRIVATE` | Allows private access within the scope of applicable access rules (such as nestmates); proves lookup privileges are not limited to public members |
| `MODULE` | Demonstrates module-level access capability bound to the lookup class's module, so module checks are trustworthy |
| Both `PRIVATE` **and** `MODULE` | Satisfies the **full privilege** condition |
| Missing either one | **Does not** have full privilege; `defineHiddenClass(...)` is rejected with `IllegalAccessException` |

Important notes:

- **Having `PRIVATE` without `MODULE` is still insufficient**. This can happen when a `Lookup` is transferred across a module boundary.
- **Having `MODULE` without `PRIVATE` is also insufficient**. Module-level access rights do not implicitly permit defining a hidden class.
- Modes such as `PUBLIC`, `PACKAGE`, or `PROTECTED` **do not substitute for** the simultaneous requirement of `PRIVATE` and `MODULE`.
- `lookupModes()` is a bitmask. Do not test with `modes == PRIVATE | MODULE`: a full-privilege `Lookup` usually has other modes as well. Use `hasFullPrivilegeAccess()` or `(modes & required) == required`.

The `full privilege` concept is **not synonymous** with the `ORIGINAL` mode provided in newer Java versions: a `Lookup` created by `privateLookupIn` in the **same module** can have full privilege even though it is not an original `Lookup` from a `MethodHandles.lookup()` call. To call `defineHiddenClass`, the condition examined here is **full privilege**, not necessarily having `ORIGINAL`.

## 3. Common Sources of `Lookup`

### 3.1. `MethodHandles.lookup()` — Has Full Privileges of the Calling Class

~~~java
MethodHandles.Lookup full = MethodHandles.lookup();

System.out.println(full.hasFullPrivilegeAccess()); // true
~~~

`MethodHandles.lookup()` is a *caller-sensitive* method: the returned `Lookup` is bound to the **class directly calling** that method. It has full privilege for the calling class's context and module, and does not automatically open packages of other modules.

This is the usual choice when a trusted class defines a hidden class from bytecode in the **same runtime package**.

### 3.2. `MethodHandles.publicLookup()` — Insufficient Privileges

~~~java
MethodHandles.Lookup pub = MethodHandles.publicLookup();

System.out.println(pub.hasFullPrivilegeAccess()); // false
~~~

`publicLookup()` only has limited public access; because it lacks the `PRIVATE` and `MODULE` pair, it does not have enough privileges for `defineHiddenClass`.

### 3.3. `dropLookupMode(...)` — Lost Privileges Cannot Be Regained via This Call

~~~java
MethodHandles.Lookup full = MethodHandles.lookup();
MethodHandles.Lookup noPrivate =
        full.dropLookupMode(MethodHandles.Lookup.PRIVATE);
MethodHandles.Lookup noModule =
        full.dropLookupMode(MethodHandles.Lookup.MODULE);

System.out.println(noPrivate.hasFullPrivilegeAccess()); // false
System.out.println(noModule.hasFullPrivilegeAccess());  // false
~~~

`dropLookupMode` **reduces** the privileges of a `Lookup`. Removing `PRIVATE` or `MODULE` breaks the full-privilege condition, regardless of what other access bits remain. Do not rely on a restricted `Lookup` to continue defining hidden classes.

### 3.4. `privateLookupIn` — Must Consider **Same Module vs. Different Module**

~~~java
MethodHandles.Lookup local = MethodHandles.privateLookupIn(
        SomeClass.class, MethodHandles.lookup());
~~~

This is an **illustrative snippet**, assuming `SomeClass` is a valid class meeting access-checking conditions. If `SomeClass` resides in the **same module** and the input `Lookup` has full privilege, the resulting `Lookup` has full privilege for `SomeClass`.

If looking up **across another module**, even if conditions for deep reflection are met and `privateLookupIn` succeeds, the resulting `Lookup` **loses the `MODULE` mode**, so it **no longer has full privilege**. Details are explained in section 5.

## 4. How Does `defineHiddenClass` Check Full Privilege?

Core signature:

~~~java
MethodHandles.Lookup hiddenLookup = lookup.defineHiddenClass(
        classBytes,
        true,
        MethodHandles.Lookup.ClassOption.NESTMATE);
~~~

This is an **illustrative snippet**: `lookup` must be validly created, `classBytes` must contain a valid class file, and the `NESTMATE` option should only be used when a nestmate relationship with the lookup class is truly needed. Choosing `NESTMATE` is not mandatory to define a hidden class.

Parameters:

- `classBytes`: byte array of a compiled **class file**, not Java source code or a class name.
- `initialize`: boolean parameter; `true` requests initializing the new class; `false` does not require immediate initialization during the call.
- `options`: optional `ClassOption` values, such as `NESTMATE` if nestmate relationship and corresponding private access are needed.
- The return value is a **new `Lookup` placed on the hidden class**, rather than a `Class<?>` directly. Obtain the `Class<?>` via `hiddenLookup.lookupClass()`.

**Necessary condition:** `lookup.hasFullPrivilegeAccess() == true`. If the `Lookup` lacks privileges, `defineHiddenClass(...)` throws **`IllegalAccessException`**, without automatically requesting access elevation or finding another `Lookup`.

**However, full privilege is not sufficient for every bytecode**: the bytecode must still be a valid class file, have a class file version supported by the JVM, and the **package name declared in the bytecode must match the package of the lookup class**. If the class file belongs to another package, `IllegalArgumentException` may be thrown; an invalid class file may throw `ClassFormatError`, not to mention other linking/verification errors. Do not assume every `defineHiddenClass` error is caused by insufficient privileges.

The hidden class is defined in the **same runtime package** and in the module context of the lookup class. Because a hidden class has a name with a special JVM-generated suffix, **do not rely on the full name as a stable identifier**: keep the `Class<?>` or `MethodHandle` returned from the definition.

## 5. Module Boundaries: `privateLookupIn` Does Not Automatically Grant Full Privilege Cross-Module

Suppose:

~~~text
Module M1: class Factory creates MethodHandles.lookup()
Module M2: class Target resides in package p
~~~

For `MethodHandles.privateLookupIn(Target.class, lookupM1)` to be permitted private lookup across modules, it typically requires:

1. Input `lookupM1` has **both `MODULE` and `PRIVATE`** (full privilege).
2. M1 **reads** M2 (`requires` or an appropriate readability relationship).
3. M2 **opens** package `p` to M1 (`opens p to M1;` or equivalent opening mechanism).

If any of these conditions are missing, `privateLookupIn` may throw `IllegalAccessException`.

**Even when all three conditions are satisfied**, the `Lookup` returned for `Target` in M2 has `PRIVATE` but **lacks `MODULE`**, so `hasFullPrivilegeAccess()` returns `false`. Consequently, you cannot use that `Lookup` to call `defineHiddenClass(...)` — the full-privilege requirement still stands.

| Scenario | Resulting `Lookup` | Can `defineHiddenClass` be called based on full privilege alone? |
| --- | --- | --- |
| `MethodHandles.lookup()` in a trusted class | Full privilege | **Yes**, if bytecode and package are valid |
| `privateLookupIn` to another class in the **same module** | Full privilege (when preconditions pass) | **Yes**, if bytecode/package are valid |
| `privateLookupIn` to a class in a **different module**, with package opened | May have private, **loses MODULE** | **No** |
| `lookup.in(OtherModuleClass.class)` across another module | Modes reduced, **loses MODULE** | **No** |
| `publicLookup()` | Limited public access | **No** |

**`exports` differs from `opens`**: exporting a public API does not mean allowing deep reflection into private members; yet even an opened package does not turn a cross-module `Lookup` into a full-privileged `Lookup` for hidden classes.

To define a hidden class in the target package/module, design a **trusted factory located inside the target module itself**, so code in that module calls `MethodHandles.lookup()` in a full-privilege context and validates the bytecode. Do not treat `setAccessible(true)`, adding `--add-opens`, or passing a `Lookup` across modules as a substitute for the `PRIVATE + MODULE` condition.

## 6. Complete Example (Java 15+) Verifying Privileges and Creating a Hidden Class

The program below requires no external frameworks or libraries. It uses the class file of a `Template` class compiled from the same source as bytecode data. Both the program and `Template` reside in the **unnamed package** so the example focuses on privilege conditions; in projects with packages, maintain the **same package** rule between `Lookup` and bytecode.

Save with exact filename: **`HiddenClassPrivilegeDemo.java`**.

~~~java
import java.io.InputStream;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public class HiddenClassPrivilegeDemo {
    public static class Template {
        public static String message() {
            return "Hello from hidden class";
        }
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup full = MethodHandles.lookup();
        MethodHandles.Lookup pub = MethodHandles.publicLookup();
        MethodHandles.Lookup noPrivate =
                full.dropLookupMode(MethodHandles.Lookup.PRIVATE);
        MethodHandles.Lookup noModule =
                full.dropLookupMode(MethodHandles.Lookup.MODULE);
        MethodHandles.Lookup sameModule =
                MethodHandles.privateLookupIn(Template.class, full);
        MethodHandles.Lookup acrossModules = full.in(String.class);

        System.out.println("full=" + full.hasFullPrivilegeAccess());
        System.out.println("public=" + pub.hasFullPrivilegeAccess());
        System.out.println("noPrivate=" + noPrivate.hasFullPrivilegeAccess());
        System.out.println("noModule=" + noModule.hasFullPrivilegeAccess());
        System.out.println("sameModule=" + sameModule.hasFullPrivilegeAccess());
        System.out.println("acrossModules=" + acrossModules.hasFullPrivilegeAccess());
        System.out.println("fullHasPrivateModule=" + hasPrivateModule(full));
        System.out.println("noPrivateHasPrivateModule=" + hasPrivateModule(noPrivate));

        byte[] bytes;
        try (InputStream in = HiddenClassPrivilegeDemo.class.getResourceAsStream(
                "HiddenClassPrivilegeDemo$Template.class")) {
            if (in == null) {
                throw new IllegalStateException("Template class resource is missing");
            }
            bytes = in.readAllBytes();
        }

        try {
            pub.defineHiddenClass(bytes, true);
            System.out.println("publicDefine=unexpected");
        } catch (IllegalAccessException expected) {
            System.out.println("publicDefine=IllegalAccessException");
        }

        try {
            noPrivate.defineHiddenClass(bytes, true);
            System.out.println("noPrivateDefine=unexpected");
        } catch (IllegalAccessException expected) {
            System.out.println("noPrivateDefine=IllegalAccessException");
        }

        try {
            noModule.defineHiddenClass(bytes, true);
            System.out.println("noModuleDefine=unexpected");
        } catch (IllegalAccessException expected) {
            System.out.println("noModuleDefine=IllegalAccessException");
        }

        MethodHandles.Lookup hiddenLookup = full.defineHiddenClass(bytes, true);
        Class<?> hiddenClass = hiddenLookup.lookupClass();
        String result = (String) hiddenLookup.findStatic(
                hiddenClass, "message", MethodType.methodType(String.class))
                .invokeExact();

        System.out.println("hidden=" + hiddenClass.isHidden());
        System.out.println("hiddenLookupFull=" + hiddenLookup.hasFullPrivilegeAccess());
        System.out.println("hiddenNameHasSlash=" + hiddenClass.getName().contains("/"));
        System.out.println("message=" + result);

        try {
            Class.forName(hiddenClass.getName());
            System.out.println("classForName=found");
        } catch (ClassNotFoundException expected) {
            System.out.println("classForName=notFound");
        }
    }

    private static boolean hasPrivateModule(MethodHandles.Lookup lookup) {
        int modes = lookup.lookupModes();
        int required = MethodHandles.Lookup.PRIVATE | MethodHandles.Lookup.MODULE;
        return (modes & required) == required;
    }
}
~~~

### Compiling and Running

~~~bash
javac --release 17 -encoding UTF-8 HiddenClassPrivilegeDemo.java
java HiddenClassPrivilegeDemo
~~~

`--release 17` can be replaced with `--release 15`: every API in the program already existed in Java 15. This lesson was verified using `javac --release 15`, `javac --release 17`, and a JDK 24 JVM. Exact output:

~~~text
full=true
public=false
noPrivate=false
noModule=false
sameModule=true
acrossModules=false
fullHasPrivateModule=true
noPrivateHasPrivateModule=false
publicDefine=IllegalAccessException
noPrivateDefine=IllegalAccessException
noModuleDefine=IllegalAccessException
hidden=true
hiddenLookupFull=true
hiddenNameHasSlash=true
message=Hello from hidden class
classForName=notFound
~~~

### Explaining the Observed Results

- `full=true`: `MethodHandles.lookup()` from the running class itself has full privileges.
- `sameModule=true`: `privateLookupIn(Template.class, full)` obtains another `Lookup` that still has **full privilege**, because both classes are in the same module and input privileges qualify.
- `acrossModules=false`: `String` belongs to module `java.base`, whereas the example runs in the unnamed module. `full.in(String.class)` crosses to another module and loses `MODULE`. This is a privilege-check example, **not** calling `privateLookupIn(String.class, ...)`.
- The three `...Define=IllegalAccessException` lines: `publicLookup`, `noPrivate`, and `noModule` do not satisfy full privilege.
- `hidden=true` and `message=Hello from hidden class`: with a full-privilege `Lookup`, a valid hidden class can be defined and its `message` method invoked via `MethodHandle`.
- `hiddenLookupFull=true`: the returned `Lookup` on the hidden class has full privilege. However, that does not mean the hidden class has unlimited privileges across every module.
- `hiddenNameHasSlash=true`: the hidden class's runtime name carries a JVM-generated suffix; the program avoids printing the whole name because the suffix is not fixed.
- `classForName=notFound`: the hidden class cannot be retrieved by name through ordinary class lookup mechanisms.

**Why read `$Template.class`?** The `javac` command generates both `HiddenClassPrivilegeDemo.class` and `HiddenClassPrivilegeDemo$Template.class`. `getResourceAsStream(...)` reads the bytes of the template class to demonstrate `defineHiddenClass`. This is not hand-crafting bytecode and requires no files beyond the compiled `.java` file.

## 7. Diagnostics and Safe Practices

### 7.1. When Receiving `IllegalAccessException`

Check in order:

1. Is `lookup.hasFullPrivilegeAccess()` `true`?
2. If `false`, does `lookup.lookupModes()` contain both `PRIVATE` and `MODULE`?
3. Where did the `Lookup` originate: direct `MethodHandles.lookup()`, `publicLookup()`, `dropLookupMode`, `Lookup.in`, or `privateLookupIn`?
4. Did it cross a **module boundary** or have its privileges restricted earlier?
5. If a hidden class must be created in the target module, can the architecture move class creation responsibility to a **trusted factory inside the target module**?

If `hasFullPrivilegeAccess() == true` and it still fails, examine the **actual exception type and root cause**: invalid bytecode, wrong package, too new a class file version, or linking issues may be errors **other than `IllegalAccessException`**.

### 7.2. Distinguishing API Invocation Privilege from Hidden Class Privilege

- **Full privilege of `Lookup`** is the requirement for the *hidden class definition operation*.
- **`ClassOption.NESTMATE`** is an option adjusting the hidden class's nestmate relationship; it **does not automatically grant full privilege to the `Lookup` calling the API**.
- Private access between the hidden class and host class, callable methods, class data, or initialization behavior each have their own conditions. Do not infer that simply because defining a hidden class succeeded, all access to other modules is permitted.
- When defining classes from untrusted bytecode, review carefully: giving it the ability to run within the application's module/runtime package increases the security surface. **Do not give a full-privilege `Lookup` to untrusted third-party code**, and do not accept arbitrary bytecode from unvalidated inputs.

### 7.3. Common Misconceptions

| Misconception | What is true |
| --- | --- |
| "`publicLookup()` can also define a hidden class because the generated class is public" | **No**; hidden-class definition requires full privilege right at the API |
| "Only `PRIVATE` is enough" | **No**; `MODULE` is also required |
| "Only `MODULE` is enough" | **No**; `PRIVATE` is also required |
| "`privateLookupIn` always produces full privilege" | **No** when crossing modules: the result loses `MODULE` |
| "`exports`/`opens` to another module is enough to define a hidden class there" | **No**; opening a package serves access, not making a cross-module `Lookup` full-privileged |
| "`NESTMATE` bypasses privilege checks" | **No**; this option does not replace the `Lookup` requirement |
| "Having `full privilege` allows defining any bytecode" | **No**; it must also match the package, class file format, and linking constraints |
| "`Class.forName(hidden.getName())` will find the class again" | **No**; hidden classes cannot be looked up by ordinary names |

## 8. Key Takeaways to Remember

- **`full privilege = PRIVATE + MODULE`** on the same `MethodHandles.Lookup`.
- Check using **`lookup.hasFullPrivilegeAccess()`**.
- **`Lookup.defineHiddenClass(...)` requires full privilege**; lacking it throws **`IllegalAccessException`**.
- `MethodHandles.lookup()` in trusted code provides full privilege in the calling class's context.
- `publicLookup()` and privilege-reduced `Lookup` objects cannot be used.
- `privateLookupIn` to a class in the **same module** can retain full privilege; across **different modules** it loses `MODULE`, even if the package is opened for deep reflection.
- Full privilege is a **necessary condition, not a sufficient condition**: bytecode/package validity and security also matter.

## Official Documentation

- Oracle Java SE 25, **`MethodHandles.Lookup`** — access modes, `hasFullPrivilegeAccess`, `defineHiddenClass`, `dropLookupMode`, `lookupModes`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html
- Oracle Java SE 25, **`MethodHandles`** — `lookup`, `publicLookup`, `privateLookupIn`, and cross-module rules: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.html
- OpenJDK, **JEP 371: Hidden Classes** — official feature since Java 15: https://openjdk.org/jeps/371