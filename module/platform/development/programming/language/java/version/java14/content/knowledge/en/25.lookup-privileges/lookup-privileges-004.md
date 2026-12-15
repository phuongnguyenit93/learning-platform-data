# Checking `Lookup` Privileges Based on Current and Previous Lookup Classes

## 1. The problem: a single `Lookup` object can carry two class contexts

`java.lang.invoke.MethodHandles.Lookup` is the **lookup capability** object of Java Method Handles. A `Lookup` can create a `MethodHandle` to a constructor, method, or field that the lookup context is permitted to access. This is an essential mechanism for high-performance reflection, frameworks, serialization libraries, dynamic language runtimes, and applications using JPMS modules.

When creating a method handle, Java **checks privileges at lookup time**. A successfully created method handle does not repeatedly re-check every caller's privileges on each `invoke`. Therefore, a `Lookup` with strong privileges is a capability worth protecting: careless sharing can grant receiving code the power to create handles to members it could not access on its own.

Since **Java 14**, the API includes `Lookup.previousLookupClass()` to reflect cases where a `Lookup` has **transferred context between modules** (*teleportation*). When this happens, access to **public types and members** may need to be evaluated with respect to **both classes**:

- `lookup.lookupClass()`: the **current lookup class** — the class the `Lookup` currently represents.
- `lookup.previousLookupClass()`: the **previous lookup class** — the class in another module from which the `Lookup` transferred; returns `null` if none exists.
- `lookup.lookupModes()`: the **privilege-limiting bitmask** of the `Lookup`, such as `PUBLIC`, `PRIVATE`, `PACKAGE`, `MODULE`.
- **JPMS module graph**: which module reads which (`requires`), which package is `exports`-ed to which module, or `opens`-ed for deep access.

**Key takeaway:** `lookupClass()` and `previousLookupClass()` **are not merely two names for logging**. When a previous lookup class is present, access checks across module boundaries must consider **both contexts**. A `Lookup` cannot gain greater privileges merely because it has been moved to another class.

**Version and currency:** `previousLookupClass()` was introduced in Java 14 and remains documented on Java 17/21/25. The examples below use **Java 17+**, without preview APIs, `setAccessible(true)`, or obsolete module-encapsulation-breaking techniques.

## 2. Distinguishing `lookupClass()`, `previousLookupClass()`, and actual privileges

Basic example before crossing modules:

```java
import java.lang.invoke.MethodHandles;

MethodHandles.Lookup lookup = MethodHandles.lookup();
System.out.println(lookup.lookupClass().getName());
System.out.println(lookup.previousLookupClass()); // null
```

This is an **illustrative code snippet** and needs to be placed inside an appropriate method/class. `MethodHandles.lookup()` returns a `Lookup` representing the **actual calling class**; it is a *caller-sensitive* factory. Hence `lookupClass()` is the name of the class where `MethodHandles.lookup()` was called, not automatically `MethodHandles` or `Object`.

A `Lookup` newly created via `MethodHandles.lookup()` has `previousLookupClass() == null`. When the `Lookup` is transferred to another class **within the same module**, the current class can change while the previous class stays as before (typically `null`). When crossing from module `M0` to module `M1`, the old lookup class is recorded as `previousLookupClass()`.

### Comparison table

| Aspect | `lookupClass()` | `previousLookupClass()` |
| --- | --- | --- |
| Meaning | The class that the `Lookup` currently represents | The old class at the most recent **cross-module** context switch |
| Can be `null`? | No for a valid `Lookup` | Yes; typically `null` when newly created |
| Impact on access checks | Primary context for access checks | Additional context when checking cross-module public access |
| Changes after `Lookup.in(...)`? | Changes to the target class | Updates only per cross-module transition rules |
| Can grant additional privileges on its own? | No | No; only adds restrictions or records origin |

**Do not confuse "previous" with the preceding line of calling code.** `previousLookupClass` is **not the previous stack frame**, not a superclass, not "an object previously invoked via reflection," and not a complete history of every `Lookup.in(...)` ever executed. It holds only **one prior class context** per the Lookup API rules.

## 3. `lookupModes()` bits restrict the access scope

`lookup.lookupModes()` returns an integer bitmask. In Java 17+, the important modes include:

| Mode | Typical capability | Note |
| --- | --- | --- |
| `PUBLIC` | Look up public members of public types permitted by module context | Still depends on readability/exports and previous class |
| `PRIVATE` | Access private members per nest/lookup conditions | Does not imply access across all modules |
| `PROTECTED` | Protected access privileges within matching context | Subject to inheritance/package restrictions |
| `PACKAGE` | Package-level privileges | Dropped when switching to a different package |
| `MODULE` | Privilege representing a module's context | Dropped when crossing between modules |
| `UNCONDITIONAL` | Public access to **unconditionally exported** packages, assuming readability | Characteristic of `publicLookup()`, previous class always `null` |
| `ORIGINAL` | Lookup created directly by the original class, used for certain sensitive operations | Present in Java 16+; lost when `lookupClass` changes |

**Note:** Having the `PUBLIC` bit **is not enough** to guarantee access to any arbitrary public type. JPMS still evaluates whether modules can read one another, to whom the package is exported, and the **previous class** if present.

Checking a bit properly:

```java
boolean hasModule = (lookup.lookupModes()
        & MethodHandles.Lookup.MODULE) != 0;
boolean hasPrivate = (lookup.lookupModes()
        & MethodHandles.Lookup.PRIVATE) != 0;
```

This snippet illustrates using an existing `lookup` variable. Do not compare `lookupModes() == MethodHandles.Lookup.PUBLIC` to ask whether public access exists, because the bitmask can hold **multiple bits simultaneously**.

### Full privilege

`lookup.hasFullPrivilegeAccess()` is the current API in Java 17+, returning `true` when the `Lookup` has both **`MODULE` and `PRIVATE`**. This privilege is required in many `MethodHandles.privateLookupIn` scenarios.

```java
boolean full = lookup.hasFullPrivilegeAccess();
```

**Having `PRIVATE` while losing `MODULE` is still not full privilege.** This is especially important after cross-module `privateLookupIn`.

## 4. What happens on `Lookup.in(Target.class)`?

`lookup.in(Target.class)` creates a `Lookup` representing `Target`, **without increasing privileges**. Modes may drop.

### 4.1. Switching classes within the same module

Suppose `Main` and `Helper` both belong to module `m.origin`. Calling:

```java
MethodHandles.Lookup next = original.in(Helper.class);
```

- `next.lookupClass() == Helper.class`.
- If `original.previousLookupClass() == null`, `next.previousLookupClass()` remains `null`.
- `MODULE` can be **retained** because no module boundary was crossed.
- `ORIGINAL` is lost when the lookup class changes.
- `PRIVATE` and `PACKAGE` are kept or dropped depending on the nest/package relationship between the two classes, **not** freely retained in all cases.

### 4.2. Crossing from `M0` to `M1`

Suppose `Main` belongs to module `m.origin` and `Target` belongs to `m.target`:

```java
MethodHandles.Lookup across = original.in(Target.class);
```

Once `Target` is verified as accessible:

- `across.lookupClass() == Target.class`.
- `across.previousLookupClass() == Main.class`.
- `across` **loses `MODULE`, `PRIVATE`, `PACKAGE`, and modes inappropriate** for crossing modules.
- In the case of a public class validly exported, `across` retains `PUBLIC`.
- Creating a handle to a public type/member in another module may require **both `m.origin` and `m.target` to have visibility**.

Calling `in` with a target class **is not an API for requesting privileges**. If privileges were absent initially, switching context does not "launder" the old lack of privilege.

### 4.3. Continuing to a third module

Suppose `across` already holds:

```text
lookupClass         = Target      (module m.target)
previousLookupClass = Main        (module m.origin)
```

If you continue by calling `across.in(SharedApi.class)`, where `SharedApi` is in a third module `m.shared`, all privileges of the `Lookup` are **stripped completely** under the rule for teleportation across three distinct modules. `previousLookupClass` becomes `Target`, yet `lookupModes()` has no remaining modes permitting member lookup.

**Do not infer privileges from `lookupClass()` matching the target class:** the represented class name can change even when all privileges have been lost. Always inspect both the mode bits and the access check of the actual operation.

## 5. Checking public access across two classes: taking the intersection

The `MethodHandles.Lookup` documentation specifies: when a lookup has the `PUBLIC` mode and a non-`null` `previousLookupClass()` in a **different module**, public type accessibility is determined by the **intersection** of types accessible by:

1. **The module containing `lookupClass()`**.
2. **The module containing `previousLookupClass()`**.

A public type is considered available only if **both contexts** have the corresponding access. When evaluating a type in a **third module**, typical conditions include:

- Both modules **can read** the target module.
- The package containing the target type is **exported broadly enough to reach both** (or exported unconditionally).
- The type/member being accessed is `public` and the `Lookup` still holds `PUBLIC`.

If the type resides inside `lookupClass`'s own module, that module naturally has internal access, yet the **previous module** still needs access to the exported package. For a type in the previous module, symmetric conditions apply.

**Easy-to-remember example:**

```text
m.origin (Main) --requires--> m.target (Target)
     |
     +--------------requires--> m.shared (SharedApi)

m.target does NOT require m.shared

Original lookup:          Main / previous=null
Lookup after .in(Target): Target / previous=Main
```

`Main` originally reads both `m.target` and `m.shared`. However, `Target` belongs to `m.target`, and `m.target` **does not read `m.shared`**. Therefore:

- `original.findStatic(SharedApi.class, ...)` can succeed.
- `across.findStatic(Target.class, ...)` can succeed.
- `across.findStatic(SharedApi.class, ...)` **is denied** even though `SharedApi` and its method are `public`.

This is a direct example of **access checking against both the current lookup class and the previous lookup class**. You must not observe `SharedApi` being visible from `Main` and assume a `Lookup` moved to `Target` retains that access.

### Qualified `exports` also matters

In JPMS, a module can declare:

```java
exports com.example.api to m.origin;
```

This is an **illustrative directive in `module-info.java`**, not a complete program. It grants `m.origin` visibility to the package's public types, **not necessarily** to `m.target`. When a `Lookup` carries both modules as its context, a qualified export to only **one** of them may be insufficient.

Similarly, `Module.canRead(...)` or `Module.isExported(...)` are useful for diagnostics yet **do not replace** `Lookup`'s access check. You must consider modes, member modifiers, exported packages, and both classes when previous is present.

## 6. Complete Java 17+ JPMS program: three modules, verifiable privilege changes

This example intentionally uses three modules so that differences in privilege are **observable**, rather than merely printing `lookupClass()` and `previousLookupClass()`.

### 6.1. Source code structure

Create the following files in the project:

```text
src/
├── m.origin/
│   ├── module-info.java
│   └── origin/
│       └── Main.java
├── m.target/
│   ├── module-info.java
│   └── target/
│       └── Target.java
└── m.shared/
    ├── module-info.java
    └── shared/
        └── SharedApi.java
```

This is the structure for `javac --module-source-path src`. Directory names directly under `src` match the module names.

### 6.2. Origin module `m.origin`

File **`src/m.origin/module-info.java`**:

```java
module m.origin {
    requires m.target;
    requires m.shared;
}
```

`m.origin` is where `Main` runs and creates `MethodHandles.lookup()`. It reads **both `m.target` and `m.shared`**.

File **`src/m.origin/origin/Main.java`**:

```java
package origin;

import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import shared.SharedApi;
import target.Target;

public class Main {
    static String name(Class<?> type) {
        return type == null ? "null" : type.getSimpleName();
    }
    static boolean has(MethodHandles.Lookup lookup, int mode) {
        return (lookup.lookupModes() & mode) != 0;
    }
    static String call(MethodHandles.Lookup lookup, Class<?> type, String method)
            throws Throwable {
        MethodHandle handle = lookup.findStatic(
                type, method, MethodType.methodType(String.class));
        return (String) handle.invokeExact();
    }
    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup original = MethodHandles.lookup();
        MethodHandles.Lookup sameModule = original.in(Helper.class);
        MethodHandles.Lookup across = original.in(Target.class);
        System.out.println("originalLookup=" + name(original.lookupClass()));
        System.out.println("originalPrevious=" +
                name(original.previousLookupClass()));
        System.out.println("originalFull=" +
                original.hasFullPrivilegeAccess());
        System.out.println("sameModulePrevious=" +
                name(sameModule.previousLookupClass()));
        System.out.println("sameModuleHasModule=" +
                has(sameModule, MethodHandles.Lookup.MODULE));

        System.out.println("acrossLookup=" + name(across.lookupClass()));
        System.out.println("acrossPrevious=" +
                name(across.previousLookupClass()));
        System.out.println("acrossPublic=" +
                has(across, MethodHandles.Lookup.PUBLIC));
        System.out.println("acrossModule=" +
                has(across, MethodHandles.Lookup.MODULE));
        System.out.println("acrossPrivate=" +
                has(across, MethodHandles.Lookup.PRIVATE));
        System.out.println("targetHello=" +
                call(across, Target.class, "hello"));
        System.out.println("originalShared=" +
                call(original, SharedApi.class, "hello"));
        try {
            call(across, SharedApi.class, "hello");
            System.out.println("acrossShared=ALLOWED");
        } catch (IllegalAccessException expected) {
            System.out.println("acrossShared=DENIED");
        }

        MethodHandles.Lookup third = across.in(SharedApi.class);
        System.out.println("thirdLookup=" + name(third.lookupClass()));
        System.out.println("thirdPrevious=" +
                name(third.previousLookupClass()));
        System.out.println("thirdPublic=" +
                has(third, MethodHandles.Lookup.PUBLIC));

        MethodHandles.Lookup privateTarget =
                MethodHandles.privateLookupIn(Target.class, original);
        System.out.println("deepLookup=" +
                name(privateTarget.lookupClass()));
        System.out.println("deepPrevious=" +
                name(privateTarget.previousLookupClass()));
        System.out.println("deepPrivate=" +
                has(privateTarget, MethodHandles.Lookup.PRIVATE));
        System.out.println("deepModule=" +
                has(privateTarget, MethodHandles.Lookup.MODULE));
        System.out.println("deepSecret=" +
                call(privateTarget, Target.class, "secret"));
        try {
            MethodHandles.privateLookupIn(
                    SharedApi.class, privateTarget);
            System.out.println("secondPrivate=ALLOWED");
        } catch (IllegalAccessException expected) {
            System.out.println("secondPrivate=DENIED");
        }
    }
}
class Helper {}
```

**Characteristics of the example:**

- `call(...)` uses `Lookup.findStatic` with exact signatures `String hello()` or `String secret()`, returning a `MethodHandle` and calling `invokeExact()`.
- `name(...)` uses simple class names solely for readable output; in real applications, check **module + fully qualified class name** to avoid collisions across packages.
- `has(...)` tests individual mode bits rather than comparing the entire mask against a constant.
- `IllegalAccessException` is caught **only around lookups intentionally expected to be denied**. A method missing by name or signature normally throws `NoSuchMethodException`, so do not treat every error as "lacking privilege."
- `main throws Throwable` keeps the example compact so it can invoke `MethodHandle.invokeExact()`; real applications should handle exceptions per business requirements.

### 6.3. Target module `m.target`

File **`src/m.target/module-info.java`**:

```java
module m.target {
    exports target;
    opens target to m.origin;
}
```

- `exports target;` permits access to public types in package `target`.
- `opens target to m.origin;` permits `m.origin` deep access to package `target` via controlled reflection, demonstrating `privateLookupIn`.
- `m.target` **does not** declare `requires m.shared;` — this is **intentional** to create the "origin module reads it, current module does not" scenario in section 6.5.
- Do not use `open module m.target` just to simplify a demo: opening an entire module is usually **far broader** than the privilege actually needed.

File **`src/m.target/target/Target.java`**:

```java
package target;

public class Target {
    public static String hello() { return "TARGET"; }
    private static String secret() { return "SECRET"; }
}
```

There are two members for comparison: `hello()` is `public`, and `secret()` is `private`.

### 6.4. Third module `m.shared`

File **`src/m.shared/module-info.java`**:

```java
module m.shared {
    exports shared;
}
```

File **`src/m.shared/shared/SharedApi.java`**:

```java
package shared;

public class SharedApi {
    public static String hello() { return "SHARED"; }
}
```

Module `m.shared` exports its public package. `m.origin` can read it because of `requires m.shared;`, whereas `m.target` **has no** readability edge to this module. Exporting a package **does not automatically create `requires`** in external modules.

### 6.5. Compile and run

From the directory containing `src`, using JDK 17 or newer:

```bash
javac --release 17 -d out --module-source-path src -m m.origin
java --module-path out --module m.origin/origin.Main
```

**Verified stdout on a JDK supporting Java 17:**

```text
originalLookup=Main
originalPrevious=null
originalFull=true
sameModulePrevious=null
sameModuleHasModule=true
acrossLookup=Target
acrossPrevious=Main
acrossPublic=true
acrossModule=false
acrossPrivate=false
targetHello=TARGET
originalShared=SHARED
acrossShared=DENIED
thirdLookup=SharedApi
thirdPrevious=Target
thirdPublic=false
deepLookup=Target
deepPrevious=Main
deepPrivate=true
deepModule=false
deepSecret=SECRET
secondPrivate=DENIED
```

The output comes from **a real running modular application**, not theoretical guesswork. Examine each group:

| Output line | What is proven |
| --- | --- |
| `originalLookup=Main`, `originalPrevious=null` | `MethodHandles.lookup()` creates the initial `Lookup` with the current class and no previous |
| `originalFull=true` | The class creating the `Lookup` has both `MODULE` and `PRIVATE` |
| `sameModulePrevious=null`, `sameModuleHasModule=true` | Changing class within the same module does not create a previous and preserves `MODULE` |
| `acrossLookup=Target`, `acrossPrevious=Main` | Crossing from `m.origin` to `m.target` sets previous to `Main` |
| `acrossPublic=true`, `acrossModule=false`, `acrossPrivate=false` | Teleportation normally keeps only appropriate public access; old privileges cannot be restored |
| `targetHello=TARGET` | Public member in the target module is accessible by both contexts |
| `originalShared=SHARED` | Original `Main` is permitted to call the public method of module `m.shared` |
| `acrossShared=DENIED` | After moving to `Target`, current module `m.target` does not read `m.shared`, so the lookup is denied |
| `thirdLookup=SharedApi`, `thirdPrevious=Target`, `thirdPublic=false` | Continuing to a third module strips all lookup modes |
| `deepLookup=Target`, `deepPrevious=Main` | Cross-module `privateLookupIn` also records the previous class |
| `deepPrivate=true`, `deepModule=false` | Has private privilege on target, yet lacks module/full privilege |
| `deepSecret=SECRET` | `opens target to m.origin` allows creating a handle to the private method in the target module |
| `secondPrivate=DENIED` | Cannot use a lookup that has lost `MODULE` to call `privateLookupIn` across yet another module |

**Distinctive point:** The `acrossShared=DENIED` result is **not because `SharedApi.hello()` is private**. That method is `public` and the package is unconditionally `exports`-ed, yet **the `Lookup`'s current module cannot read `m.shared`**. It is precisely the rule checking **both the lookup class and the previous lookup class** that produces this difference.

### 6.6. Why doesn't the result need `--add-opens`?

Module `m.target` explicitly declared:

```java
opens target to m.origin;
```

This grants the required permission for `privateLookupIn` in the example. No launcher flag is needed to open the package. In production applications, use `opens` or `--add-opens` only when justified and approved by the module owner; **do not treat `--add-opens` as an automatic fix for every privilege error**.

## 7. `privateLookupIn`: private privilege remains under module control

In addition to `Lookup.in(...)`, Java provides:

```java
MethodHandles.Lookup deep =
        MethodHandles.privateLookupIn(Target.class, callerLookup);
```

This is a **different API**, not merely switching the lookup class like `in`. It can produce a `Lookup` with `PRIVATE` on target **if deep-reflection conditions are met**.

### Conditions across two distinct modules

Given a calling class in module `M0` and a target in module `M1`, official documentation requires:

1. `callerLookup` has both `MODULE` and `PRIVATE` — that is, full privilege.
2. `M0` **reads `M1`**.
3. `M1` **opens the package containing target** to at least `M0`.
4. `Target` is a valid class for the request, not a primitive, void, or array class.

If satisfied, `privateLookupIn` creates a `Lookup` with:

- `lookupClass() == Target.class`.
- `previousLookupClass()` set to the calling class in `M0`.
- `PRIVATE` retained under the corresponding deep-reflection privilege.
- **`MODULE` dropped**, so the result does **not** have full privilege.
- That result cannot be used to continue calling `privateLookupIn` on another class to "escalate" privileges.

**Distinguishing `exports` and `opens`:**

| Directive | Role |
| --- | --- |
| `exports target;` | Allows other modules reading this module to access the **public API** in `target` |
| `exports target to m.origin;` | Exports the public API solely to `m.origin` |
| `opens target to m.origin;` | Opens the package for **deep reflection** by `m.origin` (when conditions hold); does not replace `requires` |
| `open module m.target` | Opens reflection capabilities for the entire module; usually too broad when only one package is needed |

**Not recommended:** opening an entire module to an untrusted library. A `Lookup` with private privileges is a sensitive capability: grant it only to necessary and trusted code.

### If `privateLookupIn` fails

Usually `IllegalAccessException` occurs when lacking full privilege, the module cannot read target, or the package is not `opens` to the calling module. `IllegalArgumentException` can appear for an invalid target class. Some lookup methods can fail because a member does not exist or has the wrong signature; distinguish **access errors** from **API name/signature errors**.

## 8. `publicLookup()` and `dropLookupMode(...)` do not alter the previous class's privileges

When only public API lookups are needed, `MethodHandles.publicLookup()` creates a least-privilege `Lookup` with the `UNCONDITIONAL` mode. It has `previousLookupClass() == null` and grants access to public types in **unconditionally exported** packages, with `UNCONDITIONAL`-specific readability rules.

```java
MethodHandles.Lookup publicOnly = MethodHandles.publicLookup();
System.out.println(publicOnly.previousLookupClass()); // null
```

**`publicLookup()` has no permission to invoke private members** and must not be used to bypass a conditionally exported or unexported package. It also never automatically carries `PRIVATE` or `MODULE`.

To reduce the privileges of an existing `Lookup`, use `dropLookupMode(...)`:

```java
MethodHandles.Lookup reduced =
        original.dropLookupMode(MethodHandles.Lookup.PRIVATE);
```

This is an illustrative snippet requiring a valid `original`. `dropLookupMode` produces a lookup with **fewer or equal privileges to the original**; it never restores lost modes. Dropping `MODULE` can cascade to losing `PACKAGE`/`PRIVATE`; dropping `PUBLIC` removes the lookup's ability to access members under that mode.

**Do not abuse `publicLookup()` to mask module configuration errors.** If a library is supposed to access a public API via `requires` and `exports` yet the `Lookup` in use lacks privilege, review the **origin and transfer path of the lookup**, rather than arbitrarily swapping in `publicLookup()`.

## 9. How to check privileges safely in real code

When a call to `findVirtual`, `findStatic`, `findGetter`, or `privateLookupIn` unexpectedly fails, diagnose in order:

1. **Inspect `lookup.lookupClass()`** and its module: `lookup.lookupClass().getModule().getName()`.
2. **Inspect `lookup.previousLookupClass()`**; if non-`null`, obtain the previous class's module.
3. **Inspect `lookup.lookupModes()`** using bitmasking; check whether `PUBLIC`, `PRIVATE`, and `MODULE` match requirements.
4. **Check the module graph:** do both modules read the module containing the target type? Is `requires` present in the appropriate descriptor?
5. **Check export/open:** is the target package `exports`-ed to the right module? If private reflection is needed, is the package `opens` to the origin module?
6. **Check modifiers and signature:** does the member exist, with the exact name, `static` vs. instance, and matching parameter/return types in `MethodType`?
7. **Test the actual lookup** and handle `IllegalAccessException` and `NoSuchMethodException` as appropriate; **do not merely guess** from module-level permissions.
8. **Trace `Lookup.in(...)` and `privateLookupIn(...)`** along the lookup-passing flow; reduced privileges do not recover on subsequent transfers.
9. **Avoid logging sensitive `Lookup` details or passing them to untrusted code** when possible; pass only the needed handle or a narrower API.

A diagnostic function only reports information and **does not decide in place of an access check**:

```java
static void inspect(MethodHandles.Lookup lookup) {
    Class<?> current = lookup.lookupClass();
    Class<?> previous = lookup.previousLookupClass();

    System.out.println("current=" + current.getName());
    System.out.println("currentModule=" +
            current.getModule().getName());
    System.out.println("previous=" +
            (previous == null ? "null" : previous.getName()));
    System.out.println("modes=" + lookup.lookupModes());
}
```

This snippet must be placed inside a class with `import java.lang.invoke.MethodHandles`. In an **unnamed module**, `getModule().getName()` can be `null`; if needed, print a placeholder label for the unnamed module rather than assuming metadata is corrupted.

Some method-handle factories accept a known `Class<?>`. A class can exist and have a `public` modifier yet still be **inaccessible** from a lookup due to package/module restrictions. Conversely, given the exact same target and signature, using two different lookups can yield different outcomes.

### Access checks happen when creating the handle

```java
MethodHandle handle = lookup.findStatic(
        SomeType.class, "action", MethodType.methodType(void.class));
```

If `lookup` lacks sufficient privileges, handle creation fails before `invokeExact()` is ever reached. **Do not conclude that the method does not exist merely because the access check from this lookup failed.** Once a handle is created and passed elsewhere, invoking the handle does not ordinarily re-check member access against the recipient's lookup class. This is why **privileged handles must not be shared outside trusted boundaries**.

## 10. Common mistakes and fixes

| Mistake | Why is it wrong? | How to handle |
| --- | --- | --- |
| Checking only `lookupClass()` and concluding access exists | `previousLookupClass()` may exist and modes may be reduced | Check both classes, modules, and mask |
| Assuming `previousLookupClass()` is a Java superclass | It is the lookup's prior module context, not inheritance | Understand teleportation per JPMS |
| Assuming `previousLookupClass() != null` is only for logging | It adds cross-module access-check constraints | Check the intersection of public access across both modules |
| Assuming `PUBLIC` allows calling any `public` method | `requires` or `exports` for the target may be missing | Verify graph and previous class as well |
| Assuming `Lookup.in` elevates privileges for the target class | `in` only preserves or reduces privileges | Do not use `in` as a module bypass |
| Forwarding across three modules and expecting `PUBLIC` to remain | Privileges are stripped when teleporting to a third module | Create a valid lookup from an adequately privileged origin module |
| Checking only `hasFullPrivilegeAccess()` and ignoring the target package | Full privilege at the source is not enough to open deep reflection | Appropriate `reads` and `opens` are required |
| Having `PRIVATE` without `MODULE` and calling `privateLookupIn` again | No longer has full privilege | Do not chain deep lookups across modules |
| Confusing `exports` with `opens` | Exporting public API differs from deep reflection | Use the minimal directive matching the purpose |
| Using `--add-opens` as the default fix for every error | Can open packages too broadly and does not fix missing modes | Fix capability flow/configuration; open intentionally |
| Comparing `lookupModes() == PUBLIC` | Multiple bits may be set simultaneously | Use `(lookupModes() & PUBLIC) != 0` |
| Calling `NoSuchMethodException` an access error | Name, static/instance, or `MethodType` may be wrong | Verify the member signature separately |
| Sharing an original lookup with `PRIVATE` to arbitrary plugins | Grants sensitive access capability | Restrict scope, drop modes, or pass only needed handles |
| Assuming `publicLookup()` accesses every public class | Still constrained by unconditional exports and public members | Understand `UNCONDITIONAL` and JPMS |
| Writing `opens` for an entire module just to read one package | Broadens deep-reflection surface beyond need | Use selective `opens package to module` |

## 11. Practice questions with answers

**Question 1.** How do `lookupClass()` and `previousLookupClass()` differ?  
**Answer:** One is the current class representing the lookup; the other is the original class in another module recorded when the lookup switched contexts. Previous can be `null`.

**Question 2.** Which Java version introduced `previousLookupClass()` and is it still used in Java 17+?  
**Answer:** Since Java 14; the API remains current in Java 17/21/25.

**Question 3.** Why can `original.in(Target.class)` retain `PUBLIC` yet lose `MODULE`?  
**Answer:** `in` transfers the lookup to another module, dropping privileges tied to the old module. Public access remains if conditions are met, yet is bounded by both modules.

**Question 4.** In the three-module example, why is `originalShared=SHARED` while `acrossShared=DENIED`?  
**Answer:** `m.origin` reads `m.shared`, whereas `m.target` does not read it. After switching to `Target`, access must be valid from both the current module and the previous module.

**Question 5.** What does `across.in(SharedApi.class)` crossing into a third module result in?  
**Answer:** All lookup modes are stripped; the new `lookupClass` is `SharedApi`, previous is `Target`, and `PUBLIC` is gone.

**Question 6.** Is having `PRIVATE` enough to continue calling `privateLookupIn` in another module?  
**Answer:** Not yet. Both `MODULE` and `PRIVATE` (full privilege) are needed, along with appropriate `reads` and `opens`.

**Question 7.** How does `opens target to m.origin;` differ from `exports target;`?  
**Answer:** `opens` grants deep reflection to the specified module; `exports` allows access to the public API from modules that read it.

**Question 8.** Does `publicLookup()` have a previous lookup class?  
**Answer:** No; `previousLookupClass()` returns `null`. This lookup has `UNCONDITIONAL` yet only accesses public APIs in unconditionally exported packages.

**Question 9.** Why shouldn't you store and share a full-privilege `MethodHandles.lookup()` in a shared singleton for arbitrary plugins?  
**Answer:** It is a capability permitted to create handles to sensitive members of the original context; careless privilege transfer can break encapsulation safety.

**Question 10.** Does Java check method handle access at creation time or on every `invoke`?  
**Answer:** Primarily when creating the method handle via a `Lookup` factory; an already-created handle does not automatically re-check member access against the caller on each invoke.

## 12. Summary and official documentation

**Quick recall rule:**

```text
A Lookup during lookup:
    lookupClass()
  + previousLookupClass() (if present)
  + lookupModes()
  + module readability / package exports / opens
  + member modifiers and signature
  => ability to create a method handle
```

- `previousLookupClass()` is the trace of **transferring a lookup across JPMS module boundaries**.
- When a previous class exists, cross-module public access is the **intersection** of what the two contexts can access.
- `Lookup.in(...)` **does not elevate privileges**, and crossing into a third module can strip all modes.
- `privateLookupIn(...)` has its own **full privilege + reads + opens** rules; a cross-module result has `PRIVATE` without `MODULE`.
- The most reliable evidence is **testing the actual `find...` / `accessClass` call under real module configuration**, not merely checking class names.

**Official references, applicable to Java 17+:**

- [Oracle Java SE 17 — `MethodHandles.Lookup`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): `lookupClass`, `previousLookupClass`, `lookupModes`, `in`, and cross-module rules.
- [Oracle Java SE 25 — `MethodHandles.Lookup`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): lookup/access rules in modern Java.
- [Oracle Java SE 17 — `MethodHandles`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandles.html): `lookup`, `publicLookup`, `privateLookupIn`, and full-privilege conditions.
- [Oracle Java SE 17 — JPMS module descriptors](https://docs.oracle.com/javase/specs/jls/se17/html/jls-7.html#jls-7.7): `requires`, `exports`, `opens`, and module declarations.
- [Oracle Java SE 17 — Java access control](https://docs.oracle.com/javase/specs/jls/se17/html/jls-6.html#jls-6.6): `public`/`private`/`protected`/package privileges.