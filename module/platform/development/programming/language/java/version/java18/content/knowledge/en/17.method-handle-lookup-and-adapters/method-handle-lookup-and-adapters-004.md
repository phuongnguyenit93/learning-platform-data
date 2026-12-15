# `privateLookupIn()`: Readability, `opens`, and Source `Lookup` Privileges Across Modules

## 1. The Existence of a Private Member Does Not Guarantee Creating a `MethodHandle`

When building a serializer, dependency injection container, ORM, or metadata tool, you may need to create a `MethodHandle` to read a non-public field or invoke a non-public method:

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodHandle;

MethodHandles.Lookup caller = MethodHandles.lookup();
MethodHandles.Lookup targetLookup =
        MethodHandles.privateLookupIn(Target.class, caller);
```

Calling `privateLookupIn` does not simply "turn on private access." It must check **the privileges attached to the source `Lookup` object**, as well as **module readability** and **opened packages (`opens`)** when crossing into another module.

When it fails, the API throws `IllegalAccessException`. The mere existence of the class or private field is not enough to receive access. Adding `exports` without `opens` will not fix the error either.

This lesson belongs to the **Lookup and Adapters** chapter in module `JAVA_VERSION_JAVA18`. The `MethodHandles.privateLookupIn` API has existed since Java 9 and remains applicable on modern JDKs; Java 18 introduced JEP 416 concerning the implementation of **core reflection**, yet that does not remove any of `privateLookupIn`'s JPMS conditions. The material below focuses on the currently effective Java SE contract, without legacy internal workarounds.

## 2. The Model: Who Requests Access and Who Owns the Class?

Consider three entities:

- `M1`: the module of the **lookup class** in `caller`, i.e., the module representing the requester.
- `M2`: the module owning `targetClass`, where the member to access resides.
- `P`: the package declaring `targetClass`.

For example:

```text
M1 = demo.probe           (module running inspection code)
M2 = demo.vault           (module owning the data)
P  = demo.vault.api       (package containing SecretBox)
```

If `M1 != M2`, `privateLookupIn(targetClass, caller)` succeeds **only when all of the following hold**:

1. `caller` has full privileges: both the `Lookup.PRIVATE` bit and the `Lookup.MODULE` bit.
2. `targetClass` is a valid class for lookup—not a primitive type, `void`, or an array.
3. `M1` **reads** `M2`: `M1.canRead(M2) == true`.
4. `M2` **opens** package `P` at least to `M1`: `M2.isOpen(P, M1) == true`.

If `M1 == M2`, neither cross-module readability nor opening the package externally is needed; `caller` must still hold both `PRIVATE` and `MODULE`. This is a controlled deep-access mechanism, not a blanket bypass for all code in the JVM.

```mermaid
flowchart TD
    A["privateLookupIn(targetClass, caller)"] --> B{"Is targetClass a valid class?"}
    B -- "No" --> X["IllegalArgumentException"]
    B -- "Yes" --> C{"Does caller have PRIVATE and MODULE?"}
    C -- "No" --> Y["IllegalAccessException"]
    C -- "Yes" --> D{"Are M1 and M2 the same module?"}
    D -- "Yes" --> E["New Lookup: PRIVATE + MODULE, no ORIGINAL"]
    D -- "No" --> F{"Does M1 read M2?"}
    F -- "No" --> Y
    F -- "Yes" --> G{"Does M2 open P to M1?"}
    G -- "No" --> Y
    G -- "Yes" --> H["New Lookup: PRIVATE, no MODULE/ORIGINAL; sets previousLookupClass"]
```

The diagram focuses on the access contract. Passing `null` arguments throws `NullPointerException`; when these conditions are satisfied yet the member name or `MethodType` is wrong, subsequent `findGetter`/`findVirtual` calls can still report their own errors.

## 3. The Source `Lookup` Must Have Both `PRIVATE` **and** `MODULE`

`MethodHandles.Lookup` is a **capability object**. It records the class representing lookup authority and the mode bits indicating which handles it is allowed to create.

### 3.1. A Fully Privileged Lookup

Calling `MethodHandles.lookup()` in ordinary code inside the calling class yields a lookup with full privilege access for that class:

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodHandles.Lookup;

Lookup caller = MethodHandles.lookup();

System.out.println(caller.lookupClass());
System.out.println(caller.hasFullPrivilegeAccess());

boolean hasPrivate = (caller.lookupModes()
        & Lookup.PRIVATE) != 0;
boolean hasModule = (caller.lookupModes()
        & Lookup.MODULE) != 0;

System.out.println("PRIVATE: " + hasPrivate);
System.out.println("MODULE: " + hasModule);
```

`hasFullPrivilegeAccess()` returns `true` when **both `PRIVATE` and `MODULE`** are present. It is better suited for checking the input requirement of `privateLookupIn` than `hasPrivateAccess()`, as the older API was deprecated in Java 14.

`MethodHandles.lookup()` is **caller-sensitive**: the lookup class is determined by the class actually invoking the method. If code inside a helper library calls `lookup()`, the lookup object represents **the helper**, not automatically the module or class that called the helper.

### 3.2. `publicLookup()` Cannot Create a Private Lookup

`MethodHandles.publicLookup()` provides only minimal public access, typically `UNCONDITIONAL` for public members in unconditionally exported packages.

```java
Lookup publicOnly = MethodHandles.publicLookup();

System.out.println(publicOnly.hasFullPrivilegeAccess()); // false

try {
    MethodHandles.privateLookupIn(Target.class, publicOnly);
    throw new AssertionError("Private lookup must not be granted");
} catch (IllegalAccessException expected) {
    System.out.println("Missing PRIVATE and MODULE");
}
```

`publicLookup()` is never upgraded merely by passing it to `privateLookupIn`. Even if the target module has `opens`, that **does not compensate** for missing `PRIVATE` or `MODULE` on the source lookup.

### 3.3. `dropLookupMode` Only Lowers Privileges, Never Raises Them

`Lookup.dropLookupMode(int)` creates a lookup with fewer privileges. Lost privileges cannot be restored by `privateLookupIn` from a downgraded lookup.

```java
Lookup full = MethodHandles.lookup();

Lookup withoutPrivate =
        full.dropLookupMode(Lookup.PRIVATE);

Lookup withoutModule =
        full.dropLookupMode(Lookup.MODULE);

System.out.println(withoutPrivate.hasFullPrivilegeAccess()); // false
System.out.println(withoutModule.hasFullPrivilegeAccess());  // false
```

Dropping `MODULE` also strips related bits such as `PACKAGE` and `PRIVATE` under `dropLookupMode` rules. Dropping `PRIVATE` removes full privilege access even though `MODULE` may remain. Do not check only a single bit.

**Note:** `Lookup.ORIGINAL` provides additional capability for an original lookup created directly by `lookup()` or the VM; `privateLookupIn` requires `PRIVATE + MODULE`, and **does not require** `ORIGINAL`.

## 4. Distinguishing `requires`, `exports`, and `opens`

JPMS has three distinct concepts:

| Mechanism | Primary Effect | Sufficient for Cross-Module Private Lookup? |
| --- | --- | --- |
| `requires M2;` in `M1` | Creates read edge `M1 → M2` | Not enough alone; `opens` is needed |
| `exports P;` in `M2` | Lets other modules use public types/APIs of `P` | Does not open private members |
| `exports P to M1;` | Qualified public export | Does not grant deep reflection |
| `opens P to M1;` | Grants `M1` deep reflection into package `P` | Also requires read edge and full caller lookup |
| `opens P;` | Opens package to other modules | Still requires read edge and lookup privileges |
| `open module M2 { ... }` | Opens all packages of the module | Broad scope; still requires read edge |
| `--add-reads M1=M2` | Adds a runtime read edge | Does not open packages |
| `--add-opens M2/P=M1` | Opens package at runtime to module M1 | Does not create a read edge |

**`exports` is not synonymous with `opens`.** A public class in an exported package can be imported and its public API called normally, while `privateLookupIn` is still denied because the package is not open.

Conversely, `opens` for runtime deep reflection **does not make that package importable from another module's source code**. When consumers need to reference the class directly in source code, the package must also be appropriately exported.

## 5. Runnable Example: Two Named Modules

The example below has:

- `demo.vault`: module owning `SecretBox`.
- `demo.probe`: client module wanting to create a method handle to read a `private` field of `SecretBox`.

Self-contained project structure for learners:

```text
src/
  demo.vault/
    module-info.java
    demo/vault/api/SecretBox.java
  demo.probe/
    module-info.java
    demo/probe/Main.java
```

### 5.1. Data-Owning Module: `exports` Only

File `src/demo.vault/module-info.java`:

```java
module demo.vault {
    exports demo.vault.api;
}
```

File `src/demo.vault/demo/vault/api/SecretBox.java`:

```java
package demo.vault.api;

public final class SecretBox {
    private final String secret;

    public SecretBox(String secret) {
        this.secret = secret;
    }

    public String publicSummary() {
        return "SecretBox[hidden]";
    }
}
```

`SecretBox` is a public class in an exported package, so clients can instantiate it and call `publicSummary()`. The `secret` field remains private; `exports` does not grant permission to read this field via `MethodHandles.privateLookupIn`.

### 5.2. Client With a Read Edge From `requires`

File `src/demo.probe/module-info.java`:

```java
module demo.probe {
    requires demo.vault;
}
```

File `src/demo.probe/demo/probe/Main.java`:

```java
package demo.probe;

import demo.vault.api.SecretBox;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodHandles.Lookup;

public final class Main {

    public static void main(String[] args) throws Throwable {
        SecretBox box = new SecretBox("Sample secret");
        Lookup caller = MethodHandles.lookup();

        Module m1 = caller.lookupClass().getModule();
        Module m2 = SecretBox.class.getModule();
        String pkg = SecretBox.class.getPackageName();

        System.out.println("public API: " + box.publicSummary());
        System.out.println("caller full: "
                + caller.hasFullPrivilegeAccess());
        System.out.println("M1 reads M2: " + m1.canRead(m2));
        System.out.println("M2 opens P to M1: "
                + m2.isOpen(pkg, m1));

        try {
            Lookup deep = MethodHandles.privateLookupIn(
                    SecretBox.class, caller);

            MethodHandle getter = deep.findGetter(
                    SecretBox.class, "secret", String.class);

            String secret = (String) getter.invokeExact(box);
            System.out.println("private getter: " + secret);

            boolean hasPrivate = (deep.lookupModes()
                    & Lookup.PRIVATE) != 0;
            boolean hasModule = (deep.lookupModes()
                    & Lookup.MODULE) != 0;
            boolean hasOriginal = (deep.lookupModes()
                    & Lookup.ORIGINAL) != 0;

            System.out.println("deep PRIVATE: " + hasPrivate);
            System.out.println("deep MODULE: " + hasModule);
            System.out.println("deep ORIGINAL: " + hasOriginal);
            System.out.println("deep full: "
                    + deep.hasFullPrivilegeAccess());
            System.out.println("previous lookup class: "
                    + deep.previousLookupClass().getName());

            // Cannot use this cross-module lookup
            // to request another private lookup.
            try {
                MethodHandles.privateLookupIn(SecretBox.class, deep);
                throw new AssertionError(
                        "Lookup without MODULE must not be allowed");
            } catch (IllegalAccessException expected) {
                System.out.println("second privateLookupIn: denied");
            }
        } catch (IllegalAccessException denied) {
            System.out.println("first privateLookupIn: denied");
        }
    }
}
```

The program intentionally separates `IllegalAccessException` caused by **access permissions** from other errors like `NoSuchFieldException` when a field name or type mismatches. Catch permission exceptions only around the block being demonstrated, rather than swallowing every `Throwable`.

### 5.3. Compile and Run Without `opens`

From the directory containing `src`:

```bash
javac --module-source-path src -d mods -m demo.vault,demo.probe

java --module-path mods -m demo.probe/demo.probe.Main
```

Key output:

```text
public API: SecretBox[hidden]
caller full: true
M1 reads M2: true
M2 opens P to M1: false
first privateLookupIn: denied
```

**Explanation:** the client has `requires demo.vault;`, so the read edge exists. The public API works via `exports`. However, `demo.vault.api` has not been opened with `opens` to `demo.probe`, so `privateLookupIn` throws `IllegalAccessException`.

Adding `--add-exports` does not solve this private-access failure because the package already exports its public API and what is missing is **`opens`**.

### 5.4. Open With a Qualified Target and Re-Run

Update `src/demo.vault/module-info.java` to:

```java
module demo.vault {
    exports demo.vault.api;
    opens demo.vault.api to demo.probe;
}
```

Recompile:

```bash
javac --module-source-path src -d mods -m demo.vault,demo.probe
java --module-path mods -m demo.probe/demo.probe.Main
```

Key output lines:

```text
caller full: true
M1 reads M2: true
M2 opens P to M1: true
private getter: Sample secret
deep PRIVATE: true
deep MODULE: false
deep ORIGINAL: false
deep full: false
previous lookup class: demo.probe.Main
second privateLookupIn: denied
```

Here, a `MethodHandle` was created with `deep.findGetter` and successfully read the `private` field. Even so, **the returned lookup no longer has full privilege access** because it crossed a module boundary: it keeps `PRIVATE` yet drops `MODULE`. This is **specified** behavior, not a bug or a limitation of a particular JVM vendor.

### 5.5. Using `--add-opens` When You Cannot Modify the Target Module

If `demo.vault`'s `module-info` is kept as `exports` only, you can open the package selectively at runtime:

```bash
java --module-path mods --add-opens demo.vault/demo.vault.api=demo.probe -m demo.probe/demo.probe.Main
```

This option applies only to that launched process; it does not modify bytecode or `module-info.java`. It changes runtime package openness; the requirements that `caller` has `PRIVATE/MODULE` and `M1 reads M2` must still hold.

Prefer having the owning module declare `opens ... to ...` if you control its source code. For third-party libraries, use `--add-opens` only when deep access is genuinely needed, scoped strictly to the exact package and trusted consumer.

## 6. Reading the Target Module Is an **Independent** Condition

The earlier example had a read edge via `requires demo.vault;`. Yet opening a package alone is insufficient if the calling module **cannot read the target module**.

With named modules, `Module.canRead(Module)` lets you verify the effective read relationship. `requires` (or an appropriate transitive dependency) is the standard declaration; `--add-reads` adds a read edge at runtime.

### 6.1. Experiment: Opened Package Without a Read Edge

You can add an independent module `demo.noread` that **does not declare `requires demo.vault;`**. It loads the class by name rather than importing it at compile time.

Additional layout:

```text
src/
  demo.noread/
    module-info.java
    demo/noread/NoReadMain.java
```

File `src/demo.noread/module-info.java`:

```java
module demo.noread {
}
```

File `src/demo.noread/demo/noread/NoReadMain.java`:

```java
package demo.noread;

import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodHandles.Lookup;

public final class NoReadMain {
    public static void main(String[] args) throws Exception {
        // Class.forName loads the class; it does not automatically add a read edge.
        Class<?> target = Class.forName(
                "demo.vault.api.SecretBox");

        Lookup caller = MethodHandles.lookup();
        Module m1 = caller.lookupClass().getModule();
        Module m2 = target.getModule();

        System.out.println("M1 reads M2: "
                + m1.canRead(m2));
        System.out.println("M2 opens P to M1: "
                + m2.isOpen(target.getPackageName(), m1));

        try {
            MethodHandles.privateLookupIn(target, caller);
            System.out.println("privateLookupIn: granted");
        } catch (IllegalAccessException denied) {
            System.out.println("privateLookupIn: denied");
        }
    }
}
```

To isolate the readability test, ensure `demo.vault` opens the package to both `demo.noread` **and** `demo.probe`:

```java
module demo.vault {
    exports demo.vault.api;
    opens demo.vault.api to demo.probe, demo.noread;
}
```

Compile all three modules:

```bash
javac --module-source-path src -d mods -m demo.vault,demo.probe,demo.noread
```

Because `demo.noread` does not `requires demo.vault`, at runtime you must ensure `demo.vault` is resolved into the boot module layer:

```bash
java --module-path mods --add-modules demo.vault -m demo.noread/demo.noread.NoReadMain
```

Expected output:

```text
M1 reads M2: false
M2 opens P to M1: true
privateLookupIn: denied
```

Even though the package is open, the caller has no read edge and is therefore denied.

### 6.2. Adding the Read Edge and Re-Testing

```bash
java --module-path mods --add-modules demo.vault --add-reads demo.noread=demo.vault -m demo.noread/demo.noread.NoReadMain
```

Expected output:

```text
M1 reads M2: true
M2 opens P to M1: true
privateLookupIn: granted
```

`--add-reads` adds only the read relationship; if `demo.vault` does not open `demo.vault.api` to `demo.noread`, the lookup still fails. In long-lived applications, express dependencies via `requires` and open the specific packages in module descriptors rather than turning every dependency into launcher flags.

**Distinction:** `Class.forName` can load a resolved class without proving that the class is accessible to the caller. Class loading, module readability, and private lookup permissions are three separate checks.

## 7. What Privileges Does Cross-Module Lookup "Teleport" Drop?

An important property of `privateLookupIn` is that it **changes the lookup class** while still respecting module boundaries.

Suppose:

```text
caller lookup:
  lookupClass          = demo.probe.Main
  previousLookupClass  = null
  PRIVATE              = true
  MODULE               = true
  ORIGINAL             = true

privateLookupIn(SecretBox.class, caller) succeeds across modules:

result lookup:
  lookupClass          = demo.vault.api.SecretBox
  previousLookupClass  = demo.probe.Main
  PRIVATE              = true
  MODULE               = false
  ORIGINAL             = false
```

The new lookup can create handles for eligible private members of `SecretBox`, yet **lacks** `MODULE`. It **cannot** serve as the `caller` for another `privateLookupIn`, even when retried on `SecretBox.class` itself.

### 7.1. Why Does `PRIVATE` Remain While `hasFullPrivilegeAccess()` Is False?

`PRIVATE` and `MODULE` are two **independent** bits. `hasFullPrivilegeAccess()` checks for **both**. Across modules:

```java
Lookup deep = MethodHandles.privateLookupIn(
        SecretBox.class, MethodHandles.lookup());

boolean canPrivate = (deep.lookupModes()
        & Lookup.PRIVATE) != 0;    // true

boolean canModule = (deep.lookupModes()
        & Lookup.MODULE) != 0;     // false

boolean isFull = deep.hasFullPrivilegeAccess(); // false
```

Do not use `hasPrivateAccess()` to infer privileges because that method is deprecated and its name is misleading. Read `lookupModes()` or `hasFullPrivilegeAccess()` depending on the exact question.

### 7.2. How Does the Same-Module Case Differ?

If `M1 == M2` and the original caller holds both `PRIVATE` and `MODULE`, `privateLookupIn` returns a lookup on the target class with **full privilege access** and `previousLookupClass() == null`.

However, the new lookup **does not have `ORIGINAL`**. The `ORIGINAL` mode is attached to lookups created directly by caller `MethodHandles.lookup()` or by the VM under special conditions. **Full privilege** does not mean holding `ORIGINAL`.

| Case | `PRIVATE` | `MODULE` | `ORIGINAL` | `previousLookupClass()` |
| --- | --- | --- | --- | --- |
| `MethodHandles.lookup()` at normal caller | Yes | Yes | Yes | `null` |
| `privateLookupIn` within same module | Yes | Yes | No | `null` |
| `privateLookupIn` across modules with reads/opens | Yes | No | No | Original caller's lookup class |
| `MethodHandles.publicLookup()` | No | No | No | `null` |

These are representative cases under current Javadoc, not guaranteed privileges of every `Lookup` after adapters or `dropLookupMode`.

### 7.3. `Lookup.in(...)` Does Not Restore Lost Privileges

`lookup.in(Other.class)` can switch the lookup class and **drop** modes across package/module boundaries. It **does not promote** `PRIVATE/MODULE`, nor does it replace the `reads` and `opens` requirements of `privateLookupIn`.

When teleporting into a third module, the lookup's accessibility can be narrowed even further, potentially losing all privileges under cross-module lookup rules.

Therefore, do not chain calls like:

```java
Lookup fromM2 = MethodHandles.privateLookupIn(
        SecretBox.class, MethodHandles.lookup());

// Not a valid way to request private access into M3.
Lookup fromM3 = MethodHandles.privateLookupIn(
        ThirdType.class, fromM2);
```

Lookup `fromM2` lost `MODULE` when crossing modules; the second call throws `IllegalAccessException`. If private access is needed for two target modules, you must use a **sufficiently privileged caller lookup** and perform each `privateLookupIn` according to its read/open contract, rather than chaining a downgraded lookup.

## 8. `privateLookupIn` Produces a `Lookup`; Handles Are Created Next

`privateLookupIn` **does not itself create a `MethodHandle`** to any field or method. It returns a `Lookup` capable of looking up members on the target class.

Afterward, you invoke:

| Factory on `Lookup` | Used For |
| --- | --- |
| `findGetter(refc, name, type)` | Creating a handle to read an instance field |
| `findSetter(refc, name, type)` | Creating a handle to write an instance field under Java rules |
| `findVirtual(refc, name, methodType)` | Creating a handle to invoke an instance method |
| `findStatic(refc, name, methodType)` | Creating a handle to invoke a static method |
| `findConstructor(refc, methodType)` | Creating a constructor handle |
| `findVarHandle(refc, name, type)` | Creating a `VarHandle` for field access |
| `unreflectGetter(field)` | Converting a `Field` into a getter handle when permitted |

The `findGetter` example in section 5 returns a handle of type:

```text
(SecretBox)String
```

Hence invocation with `invokeExact` must match that descriptor:

```java
String value = (String) getter.invokeExact(box);
```

If you change the receiver type or the expression's return type to something not matching the method handle, you can hit `WrongMethodTypeException`. If the field name is wrong, you can hit `NoSuchFieldException`. Those are **distinct** from `IllegalAccessException` when requesting the private lookup.

### 8.1. Adapters Do Not Elevate Privileges

`MethodHandle.asType(...)` and `bindTo(...)` can adjust the invocation type or bind a leading receiver, but **do not grant additional module access rights**. Permissions to create the handle were checked when `findGetter`/`findVirtual` ran.

For instance, once `getter` has been validly created:

```java
import java.lang.invoke.MethodType;

MethodHandle bound = getter.bindTo(box);
String value = (String) bound.invokeExact();

MethodHandle widened = bound.asType(
        MethodType.methodType(Object.class));
Object result = (Object) widened.invokeExact();
```

`bound` no longer takes a receiver parameter; `widened` has return type `Object`. These are **method type** adapters, not `Lookup` privilege transfers or package openings. Without a valid private lookup to create `getter` in the first place, `bindTo` or `asType` cannot overcome the denial.

## 9. Error Types to Keep Distinct

| Operation | Situation | Typical Outcome |
| --- | --- | --- |
| `privateLookupIn(Target.class, caller)` | `caller` lacks `PRIVATE` or `MODULE` | `IllegalAccessException` |
| `privateLookupIn(Target.class, caller)` | Cross-module, `M1` does not read `M2` | `IllegalAccessException` |
| `privateLookupIn(Target.class, caller)` | Cross-module, `M2` does not open package to `M1` | `IllegalAccessException` |
| `privateLookupIn(int.class, caller)` | Target is primitive/array/void | `IllegalArgumentException` |
| `privateLookupIn(null, caller)` | Null argument | `NullPointerException` |
| `deep.findGetter(...)` | Field name/type does not exist | `NoSuchFieldException` |
| `deep.findGetter(...)` | Lookup lacks permission for the field | `IllegalAccessException` |
| `getter.invokeExact(receiver)` | Method type at call site mismatches | `WrongMethodTypeException` |
| `Field.setAccessible(true)` | Package does not permit deep reflection | `InaccessibleObjectException` |

`InaccessibleObjectException` belongs to the Core Reflection `setAccessible` API. `MethodHandles.privateLookupIn` specifies `IllegalAccessException` when access checks fail. Do not lump every error into "need to add --add-opens," since a missing read edge or caller lookup mode could also be the cause.

### 9.1. Checking Read/Open Before Requesting a Private Lookup

```java
Lookup caller = MethodHandles.lookup();

Module m1 = caller.lookupClass().getModule();
Module m2 = targetClass.getModule();
String pkg = targetClass.getPackageName();

System.out.println("full lookup: "
        + caller.hasFullPrivilegeAccess());
System.out.println("read edge: " + m1.canRead(m2));
System.out.println("package opens: " + m2.isOpen(pkg, m1));
```

This is useful diagnostic information. Do not mistake these three lines for granting access; creating the `Lookup` must still succeed via `privateLookupIn` itself.

When reading logs, record **the module of `caller.lookupClass()`**—do not assume it is the module of the class holding the `caller` variable or of the executing thread. A lookup can be passed across classes; caller identity is fixed when the lookup is created.

## 10. Differences From `setAccessible(true)`

Both `AccessibleObject` and `MethodHandles` respect JPMS, though they do not share identical detailed contracts.

| Aspect | `Field.setAccessible(true)` | `MethodHandles.privateLookupIn` |
| --- | --- | --- |
| Result | Sets flag to suppress access checks on the reflected object | Creates a `Lookup` for the target class |
| When blocked by module boundary | `InaccessibleObjectException` | `IllegalAccessException` |
| Cross-module read edge | Core Reflection assumes readability in access checks | Explicitly requires `M1 reads M2` |
| Opened package | Package-opening conditions per API | Mandatory when `M1 != M2` |
| Initial caller privileges | Caller checked per `AccessibleObject` | Caller `Lookup` must hold `PRIVATE` and `MODULE` |
| Check timing | When setting accessible and when using the member per Reflection rules | When creating the lookup/handle |
| Result after crossing modules | Reflected object and access flag | Lookup with `PRIVATE` but without `MODULE` |

The `MethodHandles.Lookup` documentation notes that handle-creation access checks occur at **handle factory time**, not on each invocation of the handle. That explains why a `Lookup` is a sensitive capability: if an already-created handle is shared with other code, that code can invoke the handle under its type contract without calling `privateLookupIn` again.

Likewise, `exports` is meant only for public API access and is not enough to read another module's private fields via deep reflection.

## 11. Security: Opening Packages and Sharing `Lookup` Are Privilege-Granting Decisions

`privateLookupIn` is not an unrestricted API for arbitrary external modules. A lookup with private access on a target class can create handles to eligible private members, so treat it as a **privileged capability**.

Beyond invoking methods and reading fields, Javadoc also warns that a lookup returned by `privateLookupIn` may allow `Lookup.defineClass(byte[])` to define a class in **the target class's runtime package** under API conditions. Opening a package to another module can grant broader power than just reading a single field.

Design principles:

1. Prefer exported public APIs, accessors, or service interfaces whenever possible.
2. If a framework genuinely needs deep reflection, open **only the specific package** to **the specific named module**.
3. Do not `opens` every domain-model package by default.
4. Avoid `ALL-UNNAMED` unless you understand the scope of opening to all classpath code.
5. Never return `MethodHandles.lookup()` or a private lookup to untrusted code.
6. Restrict and guard `MethodHandle` instances capable of reading sensitive data.
7. Log module/lookup modes during diagnostics, but never log users' private data.
8. Re-test after changing module descriptors, the module path, class loaders, or build plugins.

In long-running applications, caching handles whose permissions were checked at startup is typically preferable to repeatedly requesting lookups on a hot path. However, cache design and actual performance still require benchmarking under your workload; do not claim every handle is faster than every Reflection call.

## 12. Checklist for Reproducing Cross-Module Failures

If `privateLookupIn` fails, check in order:

1. **JDK and module graph:** verify you are running on the intended JDK.
2. **Target class:** not a primitive, `void`, or an array.
3. **Caller identity:** what is `caller.lookupClass()`? Who created the lookup?
4. **Full privilege:** is `caller.hasFullPrivilegeAccess()` `true`?
5. **Lookup modes:** are both `PRIVATE` and `MODULE` bits present?
6. **Module relationship:** are `caller.lookupClass().getModule()` and `targetClass.getModule()` the same module?
7. **Readability:** if different modules, is `M1.canRead(M2)` `true`?
8. **Openness:** is `M2.isOpen(targetPackage, M1)` `true`?
9. **Do not confuse `exports`:** a working public API does not prove private lookup is permitted.
10. **Do not reuse a teleported lookup:** a cross-module result lookup no longer has `MODULE`.
11. **Member errors:** if the lookup succeeds yet `findGetter` fails, check the member name/type and factory permissions.
12. **Runtime options:** use `--add-opens` and `--add-reads` only when necessary, documenting their exact scope.
13. **Tests:** test cases missing reads, missing opens, missing full lookup, and having all three.

### Outcome Prediction Table

| Caller Has `PRIVATE + MODULE`? | `M1 == M2`? | `M1 reads M2` | `M2 opens P to M1` | Outcome |
| --- | --- | --- | --- | --- |
| No | Any | Any | Any | Denied |
| Yes | Yes | No cross-check needed | No external opens needed | Granted; full lookup, no ORIGINAL |
| Yes | No | No | Yes | Denied |
| Yes | No | Yes | No | Denied |
| Yes | No | Yes | Yes | Granted; PRIVATE lookup, no MODULE |

This table applies to a valid target class and non-null arguments. Obtaining a specific `MethodHandle` still requires `find...` to succeed with the right signature.

## 13. Self-Check Exercises

**Exercise 1.** Can `MethodHandles.publicLookup()` serve as `caller` to `privateLookupIn` if the target module has `opens`?

*Answer:* No. `publicLookup()` lacks both `PRIVATE` and `MODULE`; `opens` does not substitute for the caller lookup's privileges.

**Exercise 2.** Module `M1` `requires M2`, and `M2` `exports P` to `M1`. Is `privateLookupIn` for a private member in `P` guaranteed to succeed?

*Answer:* No. `requires` establishes a read edge, whereas `exports` only covers public APIs. `M2` must `opens P` to `M1` and the caller lookup must have full privileges.

**Exercise 3.** If `M2` has `opens P to M1`, yet `M1.canRead(M2) == false`, what happens?

*Answer:* `privateLookupIn` fails with `IllegalAccessException`. Across modules, both readability and openness are mandatory.

**Exercise 4.** Why can `MethodHandles.privateLookupIn(T.class, deep)` fail even though `deep` was just validly created for `T` in another module?

*Answer:* The `deep` lookup resulting from a cross-module private lookup has lost `MODULE`. It retains `PRIVATE` yet no longer has full privilege access to request a subsequent private lookup.

**Exercise 5.** When target and caller are in the same module, must you declare `opens` externally to request a private lookup?

*Answer:* No. If the caller lookup has both `PRIVATE` and `MODULE`, same-module `privateLookupIn` can succeed without opening the package to external modules.

**Exercise 6.** Can `lookup.in(Target.class)` promote `publicLookup()` into a private lookup?

*Answer:* No. `Lookup.in` changes the lookup class and may drop additional privileges, never elevating missing privileges.

**Exercise 7.** Lookup with `deep.findGetter` succeeds; does using `getter.asType` require another `--add-opens`?

*Answer:* No, `asType` only creates a method-type adapter. Member access permissions were checked when creating the handle. However, the method type and conversions must still be valid.

**Exercise 8.** With which exception type does `privateLookupIn(int.class, caller)` fail?

*Answer:* `IllegalArgumentException`, because the target is a primitive rather than a proper class.

**Exercise 9.** Why should you not pass a full-privilege `Lookup` or a private lookup to an untrusted plugin?

*Answer:* A lookup is a capability allowing creation of handles to authorized members, and may even allow `defineClass` in the target runtime package. Sharing a lookup can grant far more power than a single specific operation.

**Exercise 10.** What should a quick check for a cross-module `privateLookupIn` failure include?

*Answer:* Read `lookupClass()`, `hasFullPrivilegeAccess()`, `Module.canRead()`, and `Module.isOpen()`; inspect the target class and member names/types. Do not assume every failure is fixed by `--add-opens`.

## 14. Key Takeaways

`MethodHandles.privateLookupIn(targetClass, caller)` is the way to request a `Lookup` capable of accessing private members **under the JPMS permission contract**, not an API for bypassing module boundaries. The caller must have **both `PRIVATE` and `MODULE`**. For two distinct named modules, the caller module must **read** the target module and the target module must **open** the package containing the target class to the caller.

When it succeeds across modules, the resulting lookup retains `PRIVATE` yet **drops `MODULE` and `ORIGINAL`**, while recording `previousLookupClass()`. Consequently, it cannot be used to request another private lookup. Within the same module, the resulting lookup has full privileges, though it also lacks `ORIGINAL`.

Verify **lookup modes**, the **read edge**, and **`opens`** independently, using `Module.canRead`, `Module.isOpen`, `Lookup.hasFullPrivilegeAccess`, and `lookupModes` to diagnose issues. Prefer qualified package opens, avoid broadly sharing privileged capabilities, and distinguish `IllegalAccessException` during privilege requests from `find...` or method-type errors when creating or invoking handles. These principles remain essential on modern JDKs.

### Official Reference Materials

- [Oracle Java SE 26 — MethodHandles.privateLookupIn](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.html#privateLookupIn(java.lang.Class,java.lang.invoke.MethodHandles.Lookup)).
- [Oracle Java SE 26 — MethodHandles.Lookup: PRIVATE, MODULE, and cross-module lookups](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html).
- [Oracle Java SE 26 — Module: canRead, isOpen, isExported](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Module.html).
- [Oracle JDK 26 — java command: --add-opens, --add-reads, --add-exports](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html).
- [Oracle Java SE 26 — MethodHandle: invokeExact, asType, and bindTo](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandle.html).
- [Oracle Java SE 26 — AccessibleObject: setAccessible and module boundaries](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/AccessibleObject.html).
- [OpenJDK — JEP 416: Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416).
