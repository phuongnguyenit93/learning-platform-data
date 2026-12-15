# Relationship Between Lookup.in(), MethodHandles.privateLookupIn(), and Lookup.dropLookupMode()

## 1. Objective: moving context, requesting valid privileges, and intentionally narrowing privileges

In Java, `java.lang.invoke.MethodHandle` represents a bound invocation or member access operation. To look up a method handle for a method, constructor, or field, you typically start with a **`MethodHandles.Lookup`** object.

A `Lookup` is **not** a tool for bypassing Java access control. It carries an **access context (lookup class)** and a **set of access privileges (lookup modes)**; when creating a handle via `findVirtual`, `findStatic`, `findGetter`, `findConstructor`, etc., Java checks whether the member is accessible from this context. Once a handle has been validly created, each invocation of the handle does not repeat the access check performed on every reflective `Method.invoke` call.

Three core operations serve different purposes:

1. **`lookup.in(Target.class)`**: switches the lookup class to `Target`, yet **grants no additional privileges**; privileges may be stripped across nest, package, and module boundaries.
2. **`MethodHandles.privateLookupIn(Target.class, callerLookup)`**: requests a lookup with **private** access in the target class, **only when** the caller already has sufficient privileges and module/`opens` conditions permit it. This is an explicit access check, not a "private-bypass hack."
3. **`lookup.dropLookupMode(mode)`**: creates a lookup with the same lookup class while **intentionally removing a subset of capabilities**, typically to hand a restricted capability to other code.

**Right mindset:** `in` = change viewpoint **without increasing privileges**; `privateLookupIn` = **switch context with private-privilege verification**; `dropLookupMode` = **intentional privilege reduction**. You cannot call `in` after downgrading privileges to regain lost modes.

These APIs continue to be documented in **Java SE 17/21/25/26**. The main example in this lesson compiles with **Java 17+**. In particular, the `ORIGINAL` bit is an API detail added in **Java 16**; this lesson uses modern semantics rather than copying JDK 14's incomplete mode model.

## 2. Lookup is a capability and privileges are checked at handle creation

Obtaining a lookup from the calling class:

~~~java
import java.lang.invoke.MethodHandles;

MethodHandles.Lookup lookup = MethodHandles.lookup();
~~~

The snippet above is **illustrative code inside a class/method**, not a standalone runnable file. `MethodHandles.lookup()` is **caller-sensitive**: the lookup class binds to the class that actually calls the method, not a class the code happens to mention in an expression.

For example, in `com.acme.Service`, a lookup obtained via `MethodHandles.lookup()` can have access to private members of that class itself (and nestmates under Java rules). However, when transferring it to an unrelated class, Java privileges and module limits must be respected.

Key components:

| API / property | Meaning |
| --- | --- |
| `lookup.lookupClass()` | The class used as the primary context when checking accessibility |
| `lookup.previousLookupClass()` | The prior source class when a lookup **was transferred across modules**, or `null` if there is no prior module source |
| `lookup.lookupModes()` | Bitmask describing the currently held modes |
| `lookup.hasFullPrivilegeAccess()` | Indicates whether the lookup has **both `PRIVATE` and `MODULE`**, commonly called full privilege access |
| `MethodHandles.lookup()` | Lookup originating from the calling class with privileges matching the caller |
| `MethodHandles.publicLookup()` | Minimal lookup for public types/members eligible for unconditional export; has mode `UNCONDITIONAL` |

**Do not use `hasPrivateAccess()` in new code:** that method is **deprecated** because checking the `PRIVATE` bit alone does not mean the lookup simultaneously retains the `MODULE` privilege required to be considered full-privilege. Use `hasFullPrivilegeAccess()` and `lookupModes()` when needed.

Common modes:

| Mode | General role |
| --- | --- |
| `PUBLIC` | Access public members/types within module readability/export rules |
| `MODULE` | Access privileges tied to the **same module** as the lookup class |
| `PACKAGE` | Access privileges within the **same runtime package** |
| `PRIVATE` | Private access capability on the lookup class / nestmates within valid scope |
| `PROTECTED` | Privileges for protected members, subject to class/package/receiver constraints |
| `UNCONDITIONAL` | Public lookup: public types in **unconditionally exported** packages |
| `ORIGINAL` | Lookup from original class/VM bootstrap, adding special capabilities related to caller-sensitive methods; **Java 16+** |

Each mode is a **bit**, inspected via:

~~~java
boolean hasPrivate =
        (lookup.lookupModes() & MethodHandles.Lookup.PRIVATE) != 0;
~~~

Having a mode in the bitmask **does not replace** checks for class visibility, nestmates, package, module `exports/opens`, or member kind. Do not read a single bit and conclude the lookup can access "any private member anywhere."

## 3. `Lookup.in(Target.class)`: changing lookup class without elevating privileges

Syntax:

~~~java
MethodHandles.Lookup moved = lookup.in(Target.class);
~~~

The result (ordinarily) is a lookup using `Target.class` as its **new lookup class**, yet **never having more privileges than** the initial lookup. Crossing boundaries toward the target can lose privileges:

| Relationship between source class and target class | Privileges that may be lost |
| --- | --- |
| **Same exact lookup class** | No change; may return the original lookup itself |
| Different class yet **same nest** | Loses `ORIGINAL`; `PRIVATE` may be kept via nestmate relationship |
| Different class, **different nest**, yet same runtime package | Loses `PRIVATE` (and special privileges like `ORIGINAL`); may retain `PACKAGE`/`MODULE` |
| **Different runtime package**, same module | Loses `PACKAGE` and private access due to leaving nest/package; `MODULE` may be kept |
| **Different module** | Loses `MODULE`; usually keeps only general public capabilities within cross-module access scope |
| Target inaccessible from original lookup | Resulting lookup may **retain no modes at all**, including public |

Note: when switching classes, `PROTECTED` is also governed by specific inheritance/package rules; do not assume it is preserved merely because a member is named `protected`.

### Same nest and same package are not the same

Java **nestmates** allow classes in the same nest to access each other's private members per language/JVM rules. Two classes in the **same package** yet in **different nests** cannot automatically read each other's private members.

Therefore:

~~~java
MethodHandles.Lookup nest =
        MethodHandles.lookup().in(Outer.Nested.class);
~~~

can retain `PRIVATE` when `Nested` is a nestmate of the calling class and the original lookup holds full privileges. Conversely, moving to **another top-level class** even in the same package will not automatically carry private access.

**Important:** `in` is not an API to "get a private lookup of any class." When valid private access on a target class outside your nest is required, use **`MethodHandles.privateLookupIn`** and accept its security checks.

### Crossing modules with `in` and `previousLookupClass()`

When `lookup.in(Target.class)` transitions from class C in module M1 to class T in module M2 distinct from M1:

- The new lookup records **T as lookup class** and **C as previous lookup class**.
- The `MODULE` privilege is dropped, and non-public access privileges may be sharply narrowed.
- Accessible public types/members must satisfy conditions **for both the lookup class and the previous lookup class** when previous is present.
- Moving into a **third module** distinct from both the current and previous modules can strip **all** privileges.

This rule prevents code handed a cross-module public lookup from using `in(A).in(B).in(C)` to bypass module readability or export requirements. In particular, **moving back to the original class does not restore lost private privileges**.

## 4. `privateLookupIn(Target.class, caller)`: granting private lookup with condition checks

Full syntax:

~~~java
import java.lang.invoke.MethodHandles;

MethodHandles.Lookup privateOnTarget =
        MethodHandles.privateLookupIn(Target.class, callerLookup);
~~~

This is a **static method on `MethodHandles`**, not an instance method `callerLookup.privateLookupIn(...)`. `Target.class` must be a valid class/interface, not a primitive, void, or array class.

### Mandatory conditions on the source lookup

`callerLookup` must have **both modes**:

- `PRIVATE`, and
- `MODULE`.

That is precisely the concept of **full privilege access**, enabling proof of lookup origin and module checks. A lookup with only `MODULE` without `PRIVATE`, or only `PRIVATE` without `MODULE`, is **not enough** for `privateLookupIn` to succeed.

Practical consequence:

~~~java
MethodHandles.Lookup base = MethodHandles.lookup();
MethodHandles.Lookup limited =
        base.dropLookupMode(MethodHandles.Lookup.PRIVATE);

// Lacks PRIVATE to request another private lookup:
MethodHandles.privateLookupIn(Target.class, limited); // IllegalAccessException
~~~

This snippet is an **intentional error illustration**, not a standalone file. The runnable example below catches `IllegalAccessException` properly.

### Case where target class is in the **same module**

If the caller has `PRIVATE` + `MODULE` and the target belongs to the **same module**, `privateLookupIn` can create a lookup with `PRIVATE` on the target. The result has full privilege access on the target class, yet **lacks `ORIGINAL`**.

This can be valid even when the target is in a different package within the same module: cross-module `opens` conditions **do not arise** when not crossing a module boundary. Still, source privileges must be valid.

### Case where target class belongs to **another module**

Suppose caller is in module **M1** and target is in module **M2**. All of the following are simultaneously required:

1. Source lookup has **`PRIVATE` and `MODULE`**.
2. Module M1 **`reads` M2** (typically via `requires m2;` or a validly established readability edge).
3. Module M2 **`opens` the package containing target** to M1 (`opens p;` or `opens p to m1;` / valid package-opening mechanism).

`exports` **does not substitute for** `opens` when **deep private access** is requested. A public class in a package exported to M1 can still **deny** M1 a private lookup if that package is not opened.

When succeeding **across modules**:

- The result's `lookupClass()` is target.
- `previousLookupClass()` records the caller class prior to the transition.
- The result has `PRIVATE` on target, yet **loses `MODULE`**.
- Because it lacks `MODULE`, the result **does not have full privilege access** and **cannot be reused as the source for a second `privateLookupIn`**.

This is an easily missed distinction: a *private lookup* differs from a *full privilege lookup*. **Having PRIVATE privilege in the target module** does not automatically grant MODULE privilege to issue another private lookup.

### `module-info` setup (architectural example)

Suppose a modular application has two modules:

~~~java
// module-info.java of module m.vault:
module m.vault {
    exports vault.api;
    opens vault.api to m.client;
}
~~~

~~~java
// module-info.java of module m.client:
module m.client {
    requires m.vault;
}
~~~

The blocks above are **two separate module-info files in two modules**, not a single Java file. Module `m.vault` lets the client read the public API via `exports` and permits deep reflection on the specific package via `opens ... to m.client`. This setup illustrates **scoping package opening to the exact module that needs it**, rather than defaulting to `open module m.vault` and exposing every package.

In a class inside `m.client`:

~~~java
MethodHandles.Lookup caller = MethodHandles.lookup();
MethodHandles.Lookup deep =
        MethodHandles.privateLookupIn(SecretBox.class, caller);

boolean hasPrivate =
        (deep.lookupModes() & MethodHandles.Lookup.PRIVATE) != 0;
boolean hasModule =
        (deep.lookupModes() & MethodHandles.Lookup.MODULE) != 0;

// After a successful cross-module transfer:
// hasPrivate == true, hasModule == false.
~~~

This is **illustrative code inside a class** with a valid `SecretBox` class in package `vault.api`. The privilege conclusions are based on the **Java 17/25 Javadoc**, not measurements from a modular file executed in this article.

**Authorization warning:** `opens`-ing a package to another module grants very strong privileges. The Javadoc notes that this lookup can also define classes in the target runtime package under corresponding conditions. Open packages only to trusted and necessary modules, and do not mechanically add `--add-opens ...=ALL-UNNAMED` to "fix" every access error.

## 5. `dropLookupMode(mode)`: intentional privilege removal that can cascade across modes

Syntax:

~~~java
MethodHandles.Lookup restricted =
        lookup.dropLookupMode(MethodHandles.Lookup.PRIVATE);
~~~

The method creates a lookup with the same lookup class as the input, yet **without** the requested mode. Crucially, some modes have dependency relationships, so **additional modes may also be lost**. The Java 17+ specification states:

| Call on an ordinary lookup | Effect |
| --- | --- |
| `dropLookupMode(PRIVATE)` | Drops `PRIVATE`; **`PROTECTED` and `ORIGINAL` are always dropped too** |
| `dropLookupMode(PACKAGE)` | Drops `PACKAGE` **and `PRIVATE`**; also drops `PROTECTED` and `ORIGINAL` |
| `dropLookupMode(MODULE)` | Drops `MODULE`, `PACKAGE`, and `PRIVATE`; also drops `PROTECTED` and `ORIGINAL` |
| `dropLookupMode(PUBLIC)` | On an ordinary lookup, **retains no access privileges** |
| `dropLookupMode(PROTECTED)` | Drops `PROTECTED` and `ORIGINAL`; can keep `PRIVATE` and `MODULE` |
| `dropLookupMode(ORIGINAL)` | Drops `ORIGINAL` (and `PROTECTED` by general rule), keeping other modes if eligible |
| `dropLookupMode(UNCONDITIONAL)` | On `publicLookup()` (which only has `UNCONDITIONAL`), result **retains no privileges** |

For non-public lookups, **`PROTECTED` and `ORIGINAL` are always cleared** when calling `dropLookupMode`, regardless of which mode is requested. This is an **API rule**, not a random JVM side effect.

**Important:** you may pass only **one of the valid mode constants**. Passing an invalid value to `dropLookupMode` throws `IllegalArgumentException`; do not bitwise-OR multiple modes assuming it will "drop all ORed modes."

### Why isn't `dropLookupMode(PRIVATE)` the same as `dropLookupMode(MODULE)`?

A lookup restricted via:

~~~java
MethodHandles.Lookup packageScoped =
        MethodHandles.lookup().dropLookupMode(MethodHandles.Lookup.PRIVATE);
~~~

can still keep `PACKAGE` and `MODULE`. Code handed `packageScoped` can receive valid package-level access **without** accessing private members. Conversely:

~~~java
MethodHandles.Lookup publicOnly =
        MethodHandles.lookup().dropLookupMode(MethodHandles.Lookup.MODULE);
~~~

loses both `PRIVATE` and `PACKAGE`; it no longer has internal module/package access like the previous lookup.

The Javadoc explicitly describes this delegation pattern: a lookup **with `PACKAGE` but without `PRIVATE`** is an appropriate capability for delegating **package access** without granting private access. A lookup **with `MODULE` but without `PACKAGE`** can serve **module-internal public access** without granting package privileges.

This is why plugin systems, frameworks, serializers, or dependency injection containers sometimes need to share a **downgraded lookup**, rather than handing out the full-privilege `MethodHandles.lookup()`.

## 6. Comparing the three operations: outcomes and subsequent calls

| Criterion | `in(Target.class)` | `privateLookupIn(Target.class, caller)` | `dropLookupMode(mode)` |
| --- | --- | --- | --- |
| Method kind | Instance on `Lookup` | Static on `MethodHandles` | Instance on `Lookup` |
| Changes lookup class? | **Yes** (unless target matches current) | **Yes**, to target | **No** |
| Can gain `PRIVATE` on target? | **Never self-grants** | **Yes, if conditions are met** | **No** |
| Checks module `opens`? | Transfers public rights, does not grant deep private | **Yes** when crossing modules | Does not cross modules |
| Can reduce modes? | **Yes**, due to class/package/module boundaries | **Yes or alters privilege set**, notably loses `MODULE` cross-module | **Always intentionally reduces** per rules |
| Retains `previousLookupClass`? | Depends on whether a module boundary is crossed | Cross-module target records prior source | Retains prior context if present |
| Can regain privileges after losing modes? | No | Only via an **independent, adequately privileged source lookup** and valid access conditions | No |
| Typical purpose | Context switch without privilege elevation | Adapter/framework legitimately needing private members | Delegation under the principle of least privilege |

Easy-to-remember relationship diagram:

~~~text
MethodHandles.lookup() in C
              |
              +-- .in(D.class)
              |       -> context D, privileges do not increase
              |
              +-- MethodHandles.privateLookupIn(D.class, original)
              |       -> context D, PRIVATE privilege if conditions met
              |       -> across modules: loses MODULE
              |
              +-- .dropLookupMode(PRIVATE)
                      -> context C, privileges narrowed
                      -> cannot use .in(C.class) to regain PRIVATE
~~~

Avoid a false inference: `privateLookupIn` does not mean "anyone can elevate privileges," because **the source lookup and module declarations are security preconditions**. It creates a capability under authorized delegation, not an opening to break Java access checks.

## 7. Complete Java 17+ program: verifying all three methods

The example is structured to include:

- `LookupRelationshipsDemo` and nested class `NestVault` in the **same nest**.
- `PackageSibling` as a **top-level class in a different nest** yet in the same unnamed package.
- A private lookup on `PackageSibling` created via `privateLookupIn` under valid conditions.
- Lookups modified by `dropLookupMode` to observe lost privileges.
- Transitioning to `java.lang.String` in module `java.base` to observe cross-module boundaries.

Create the file **`LookupRelationshipsDemo.java`**:

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public class LookupRelationshipsDemo {
    static class NestVault {
        private String secret() { return "nested-secret"; }
    }

    static boolean has(MethodHandles.Lookup lookup, int mode) {
        return (lookup.lookupModes() & mode) != 0;
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup base = MethodHandles.lookup();
        MethodHandles.Lookup nest = base.in(NestVault.class);
        MethodHandles.Lookup sibling = base.in(PackageSibling.class);
        MethodHandles.Lookup privileged = MethodHandles.privateLookupIn(
                PackageSibling.class, base);

        System.out.println("baseFull=" + base.hasFullPrivilegeAccess());
        System.out.println("nestPrivate=" + has(nest, MethodHandles.Lookup.PRIVATE));
        System.out.println("nestOriginal=" + has(nest, MethodHandles.Lookup.ORIGINAL));
        System.out.println("siblingPackage=" + has(sibling, MethodHandles.Lookup.PACKAGE));
        System.out.println("siblingPrivate=" + has(sibling, MethodHandles.Lookup.PRIVATE));
        System.out.println("privilegedPrivate="
                + has(privileged, MethodHandles.Lookup.PRIVATE));

        MethodHandle nestedRead = nest.findVirtual(NestVault.class,
                "secret", MethodType.methodType(String.class));
        System.out.println("nestSecret=" + (String) nestedRead.invoke(new NestVault()));

        MethodHandle siblingRead = privileged.findVirtual(PackageSibling.class,
                "secret", MethodType.methodType(String.class));
        System.out.println("siblingSecret="
                + (String) siblingRead.invoke(new PackageSibling()));

        try {
            sibling.findVirtual(PackageSibling.class,
                    "secret", MethodType.methodType(String.class));
            throw new AssertionError("sibling.in() unexpectedly got private access");
        } catch (IllegalAccessException expected) {
            System.out.println("inDidNotElevate=true");
        }

        MethodHandles.Lookup noPrivate =
                base.dropLookupMode(MethodHandles.Lookup.PRIVATE);
        MethodHandles.Lookup noPackage =
                base.dropLookupMode(MethodHandles.Lookup.PACKAGE);
        MethodHandles.Lookup noModule =
                base.dropLookupMode(MethodHandles.Lookup.MODULE);

        System.out.println("dropPrivateHasModule="
                + has(noPrivate, MethodHandles.Lookup.MODULE));
        System.out.println("dropPrivateHasPrivate="
                + has(noPrivate, MethodHandles.Lookup.PRIVATE));
        System.out.println("dropPackageHasPrivate="
                + has(noPackage, MethodHandles.Lookup.PRIVATE));
        System.out.println("dropPackageHasModule="
                + has(noPackage, MethodHandles.Lookup.MODULE));
        System.out.println("dropModuleHasPackage="
                + has(noModule, MethodHandles.Lookup.PACKAGE));
        System.out.println("dropModuleHasPrivate="
                + has(noModule, MethodHandles.Lookup.PRIVATE));
        System.out.println("dropModuleHasPublic="
                + has(noModule, MethodHandles.Lookup.PUBLIC));

        try {
            MethodHandles.privateLookupIn(PackageSibling.class, noPrivate);
            throw new AssertionError("privateLookupIn should fail without PRIVATE");
        } catch (IllegalAccessException expected) {
            System.out.println("privateLookupNeedsPrivateAndModule=true");
        }

        MethodHandles.Lookup roundTrip =
                sibling.in(LookupRelationshipsDemo.class);
        System.out.println("roundTripRestoresPrivate="
                + has(roundTrip, MethodHandles.Lookup.PRIVATE));

        MethodHandles.Lookup inJavaBase = base.in(String.class);
        System.out.println("jdkPublic="
                + has(inJavaBase, MethodHandles.Lookup.PUBLIC));
        System.out.println("jdkModule="
                + has(inJavaBase, MethodHandles.Lookup.MODULE));
        System.out.println("jdkPreviousClassIsOriginal="
                + (inJavaBase.previousLookupClass() == LookupRelationshipsDemo.class));

        try {
            MethodHandles.privateLookupIn(String.class, base);
            throw new AssertionError("java.base/java.lang should not be open");
        } catch (IllegalAccessException expected) {
            System.out.println("javaLangNotOpenByDefault=true");
        }
    }
}

class PackageSibling {
    private String secret() { return "sibling-secret"; }
}
~~~

Compile and run commands:

~~~bash
javac --release 17 -encoding UTF-8 LookupRelationshipsDemo.java
java LookupRelationshipsDemo
~~~

**Verified stdout on OpenJDK with `javac --release 17`:**

~~~text
baseFull=true
nestPrivate=true
nestOriginal=false
siblingPackage=true
siblingPrivate=false
privilegedPrivate=true
nestSecret=nested-secret
siblingSecret=sibling-secret
inDidNotElevate=true
dropPrivateHasModule=true
dropPrivateHasPrivate=false
dropPackageHasPrivate=false
dropPackageHasModule=true
dropModuleHasPackage=false
dropModuleHasPrivate=false
dropModuleHasPublic=true
privateLookupNeedsPrivateAndModule=true
roundTripRestoresPrivate=false
jdkPublic=true
jdkModule=false
jdkPreviousClassIsOriginal=true
javaLangNotOpenByDefault=true
~~~

### What is proven?

1. **`baseFull=true`:** a lookup obtained directly in the calling class has `PRIVATE` + `MODULE`.
2. **`nestPrivate=true`, `nestOriginal=false`:** when moving to another nestmate, it can **retain private** yet **loses `ORIGINAL`**; changing the lookup class means it is no longer the original lookup.
3. **`siblingPackage=true`, `siblingPrivate=false`:** classes in the same package yet different nests can share package privileges, without gaining private access merely via `in`.
4. **`privilegedPrivate=true`:** `privateLookupIn(PackageSibling.class, base)` succeeds in the same module because the source has adequate privileges; the handle reads the private method returning `sibling-secret`.
5. **`inDidNotElevate=true`:** attempting to create a handle to a private method from `sibling` after calling `in` fails with `IllegalAccessException`, upholding member-protection rules.
6. **The `drop...` lines:** dropping `PRIVATE` does not automatically drop `MODULE`; dropping `PACKAGE` cascades to losing `PRIVATE`; dropping `MODULE` cascades to losing both `PACKAGE`/`PRIVATE`, yet can retain `PUBLIC`.
7. **`privateLookupNeedsPrivateAndModule=true`:** `privateLookupIn` from a source that has lost `PRIVATE` is not granted privilege.
8. **`roundTripRestoresPrivate=false`:** returning to the old class via `in` does not restore lost privileges.
9. **`jdkPublic=true`, `jdkModule=false`, `jdkPreviousClassIsOriginal=true`:** moving to `String.class` in `java.base` records the previous class context and loses `MODULE`.
10. **`javaLangNotOpenByDefault=true`:** by default `java.base` does not open `java.lang` for deep reflection from an unnamed-module application, so `privateLookupIn(String.class, base)` is denied. This is not an error about the private method not existing, but a **module access boundary**.

The example runs in the unnamed module with classes placed in a single file to illustrate nest/package behavior. In a named-module project, the additional `reads`/`opens` rules from section 4 still apply.

## 8. Rules for checking errors when linking a MethodHandle

When calling:

~~~java
MethodHandle handle =
        lookup.findVirtual(Target.class, "work", MethodType.methodType(void.class));
~~~

several distinct error categories can occur:

| Error / symptom | Likely cause |
| --- | --- |
| `IllegalAccessException` on `findVirtual/findGetter` | Member or class is not accessible under lookup class/modes/module |
| `NoSuchMethodException` | Method name or `MethodType` does not match the expected signature |
| `NoSuchFieldException` | Field name or field type is incorrect |
| `IllegalAccessException` from `privateLookupIn` | Source lacks `PRIVATE+MODULE`, or module `reads/opens` does not permit it |
| `IllegalArgumentException` when using `in` with array/primitive/void | Invalid class as a new lookup class |
| `IllegalArgumentException` when `dropLookupMode` receives invalid mode | Must pass a single API-defined mode |
| `WrongMethodTypeException` at invoke time | Invocation style does not match the handle's type |
| `NullPointerException` when passing null target/lookup | Validate arguments before creating lookup |

In the section 7 example, `IllegalAccessException` is the **expected outcome** in the steps testing private and JPMS protection. In production code, never catch `IllegalAccessException` and automatically turn on a flag opening an entire module or marking every package `open`.

### Step-by-step debugging order

1. Print **`lookup.lookupClass()`** and **`lookup.previousLookupClass()`** (if needed).
2. Read **`lookup.lookupModes()`** using bitwise AND with mode constants rather than inferring from the lookup's `toString()`.
3. Verify whether the **target class is accessible** from the lookup context.
4. If in the same package yet different nest, do not confuse `PACKAGE` with `PRIVATE`.
5. If crossing modules, verify **module reads**, **exports** for public access, and **opens** for deep private access.
6. If `dropLookupMode` was called, verify modes lost **by cascading rules**, not just the passed mode.
7. Verify the exact **`MethodType`** signature and return/parameter types before concluding the error is an access issue.
8. Write tests wrapping only the operation expected to throw, preventing unexpected setup exceptions from causing false-positive passes.

## 9. Safe privilege patterns for libraries and frameworks

### Pattern A: only public API needed

If a framework only needs to call public methods on classes in properly exported packages, use `MethodHandles.publicLookup()` or a mode-restricted lookup, avoiding requests for private access.

~~~java
MethodHandles.Lookup publicOnly = MethodHandles.publicLookup();
MethodHandle trim = publicOnly.findVirtual(
        String.class, "trim", MethodType.methodType(String.class));
~~~

This is an illustrative snippet inside a method requiring imports for `MethodHandle` and `MethodType`. Do not use `privateLookupIn` to do a job that `publicLookup` already satisfies.

### Pattern B: delegating only package access

Instead of handing the entire lookup from `MethodHandles.lookup()` to code that does not need private access, you can **reduce privileges**:

~~~java
MethodHandles.Lookup caller = MethodHandles.lookup();
MethodHandles.Lookup packageCapability =
        caller.dropLookupMode(MethodHandles.Lookup.PRIVATE);
~~~

`packageCapability` can still perform valid package/module operations yet no longer holds `PRIVATE`. Do not call it a "public-only lookup" because `PACKAGE`/`MODULE` may still remain.

### Pattern C: private access strictly within authorized boundaries

If a framework legitimately needs to read private members of a target class, use a source lookup provided by a component **that genuinely holds the privilege**, and call:

~~~java
MethodHandles.Lookup privateTarget =
        MethodHandles.privateLookupIn(Target.class, trustedCallerLookup);
~~~

Here `trustedCallerLookup` must have `PRIVATE` + `MODULE`, target must be valid, and across modules `reads/opens` configuration must allow it. This is a **strong capability**. Do not forward it to an untrusted plugin if the plugin only needs to read public methods.

**Do not abuse `--add-opens`:** when a package is opened to another module, the receiving module can use deep reflection on the package internals. Configuration should be narrow, controlled, and agreed upon with the module owner.

### Pattern D: understand that once a MethodHandle is created, privileges are not re-checked on every call

A crucial security point: **privileges are checked when creating the handle**, whereas subsequent calls to the handle do not automatically re-check all `Lookup` privileges. Therefore:

- Do not hand a handle accessing private members to code that should not have that capability.
- `dropLookupMode(...)` creates **another lookup**; it does not strip privileges from the original lookup or automatically revoke previously issued method handles.
- If you need to revoke or restrict a plugin's actions, manage authorization and lifecycle in your own API/framework; do not view `dropLookupMode` as a way to "revoke all issued handles."

## 10. Common misconceptions

**Mistake 1 — "`lookup.in(Target.class)` is equivalent to `privateLookupIn(Target.class, lookup)`."**  
False. `in` does not grant additional privileges; `privateLookupIn` can grant private privileges in another context, yet only when conditions are met.

**Mistake 2 — "Same package means seeing each other's private members."**  
False. Private rules bind to class/nestmates, distinct from package access.

**Mistake 3 — "Moving to another module via `in` retains the `MODULE` privilege."**  
False. Crossing modules drops `MODULE` and adjusts public access according to both lookup and previous lookup.

**Mistake 4 — "A lookup with `PRIVATE` can call `privateLookupIn` anywhere."**  
False. **Both `PRIVATE` and `MODULE`** are required. A private lookup from **another module** has normally already lost `MODULE`.

**Mistake 5 — "`exports` on the package is enough for private privilege."**  
False. Cross-module private lookup requires **`opens`** on the target package to the source module, in addition to readability.

**Mistake 6 — "Calling `dropLookupMode(PACKAGE)` only removes PACKAGE."**  
False. It also removes `PRIVATE`, along with `PROTECTED/ORIGINAL` per the rules.

**Mistake 7 — "Calling `dropLookupMode(MODULE)` only removes MODULE."**  
False. It also removes `PACKAGE` and `PRIVATE` (along with `PROTECTED/ORIGINAL`).

**Mistake 8 — "You can call `in(Original.class)` to get `PRIVATE` back."**  
False. Dropped bits are never automatically restored from a downgraded lookup.

**Mistake 9 — "`dropLookupMode` revokes previously created MethodHandles."**  
False. It creates a restricted lookup; handles validly created beforehand are not automatically revoked.

**Mistake 10 — "Use `hasPrivateAccess()` to confirm full privilege."**  
Not recommended. That API is deprecated; use `hasFullPrivilegeAccess()` and check `lookupModes()`.

**Mistake 11 — "`ORIGINAL` is mandatory to call `privateLookupIn`."**  
False. The direct requirement is `PRIVATE` and `MODULE`. `ORIGINAL` provides other capabilities and applies only in the Java 16+ model.

**Mistake 12 — "`publicLookup()` and a lookup retaining only `PUBLIC` are identical."**  
Not quite. `publicLookup()` has `UNCONDITIONAL`, whereas a lookup with `PUBLIC` is subject to module readability/export rules, especially when a previous lookup class is present.

**Mistake 13 — "A failed method lookup always means an access privilege error."**  
No. It can also be a wrong `MethodType` signature, name, or member kind.

**Mistake 14 — "`--add-opens ALL-UNNAMED` is the default fix for any private lookup."**  
Not recommended. Opening a package is a deep authorization decision. Configure the exact target module, narrow the scope, and maintain a clear security rationale.

## 11. Quick practical workflow

Before using `Lookup` on a target class, answer in order:

1. Does the goal need only **public** access or must it have private access?
2. **In which class** was the original lookup created? Does it have `PRIVATE`, `MODULE`, and the privileges the caller truly owns?
3. Is the target in the **same class, nestmate, same package, same module, or another module**?
4. If merely switching context, is `in(Target.class)` sufficient? Does it drop a mode that is still needed?
5. If private access on a target **outside the nest** is needed, are privileges sufficient to use `privateLookupIn`?
6. If in another module, does M1 **read M2** and does M2 **open the target's package to M1**?
7. If sharing a lookup with another component, can `dropLookupMode` restrict it to the exact capabilities they need?
8. After downgrading privileges, **do not rely on `in` to restore them**; if higher privileges are needed, only an **independent component with appropriate privileges** can grant a new lookup through a valid path.
9. Inspect `lookupClass()`, `previousLookupClass()`, and `lookupModes()`, then test creating an **actual handle**.
10. Protect powerful capabilities: do not leak private lookups or handles accessing private members to untrusted code.

## 12. Self-check questions

**Question 1.** Does `Lookup.in(Target.class)` automatically grant private access to Target?  
**Answer:** No. It switches context without increasing privileges.

**Question 2.** For two classes in the same package yet different nests, does calling `lookup.in(Other.class)` keep `PRIVATE`?  
**Answer:** Normally no. `PACKAGE` can be kept, while `PRIVATE` is lost.

**Question 3.** Which two modes does `privateLookupIn` require on the source lookup?  
**Answer:** `PRIVATE` and `MODULE`.

**Question 4.** Across modules, is `exports package` alone enough for private access?  
**Answer:** No. The source must `reads` the target module and the target module must `opens` the package to the source module.

**Question 5.** Will a successful cross-module `privateLookupIn(Target, caller)` retain `MODULE` on the resulting lookup?  
**Answer:** No. The lookup may have `PRIVATE` yet loses `MODULE`, so it does not have full privilege.

**Question 6.** Can `dropLookupMode(PACKAGE)` cause PRIVATE to be lost?  
**Answer:** Yes. `PACKAGE`, `PRIVATE`, and the two modes `PROTECTED/ORIGINAL` are dropped per the general rule.

**Question 7.** If `base.dropLookupMode(MODULE)` is called, will the result retain PACKAGE or PRIVATE?  
**Answer:** No, both are dropped in cascade.

**Question 8.** Does `lookup.in(Other.class).in(Original.class)` automatically restore private access once lost?  
**Answer:** No.

**Question 9.** Does a validly created private handle automatically lose privileges after calling `dropLookupMode` on another lookup?  
**Answer:** No. Access is checked when the handle is created; there is no automatic handle revocation caused by dropping modes.

**Question 10.** Which API should be used instead of `hasPrivateAccess()` to check if a lookup has full privilege?  
**Answer:** `hasFullPrivilegeAccess()`.

**Question 11.** When moving from an unnamed-module class to `String.class` in `java.base`, what does `previousLookupClass()` signify?  
**Answer:** It records the source class before the module transition; public access after the transition is evaluated against the contexts of the involved modules.

**Question 12.** If `privateLookupIn(String.class, caller)` from a regular application throws `IllegalAccessException`, should you open all of `java.base` by default?  
**Answer:** No. Use `String`'s public API if possible; only open a package when justified and permitted by the platform owner after a security review.

## 13. Official Java sources

- **Oracle Java SE 17 — `MethodHandles.Lookup`:** describes `in`, `dropLookupMode`, bitmasks, `previousLookupClass`, cross-module access, and privileges at MethodHandle creation. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html
- **Oracle Java SE 25 — `MethodHandles.Lookup`:** rules still applicable in modern JDKs, notably cascading mode drops and cross-module transitions. https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html
- **Oracle Java SE 17 — `MethodHandles.privateLookupIn`:** `PRIVATE` + `MODULE` requirement, `reads/opens` cross-module rules, result keeping private yet losing module. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandles.html#privateLookupIn(java.lang.Class,java.lang.invoke.MethodHandles.Lookup)
- **Oracle Java SE 25 — `MethodHandles.privateLookupIn`:** updated documentation on deep reflection conditions and module restriction capabilities. https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.html#privateLookupIn(java.lang.Class,java.lang.invoke.MethodHandles.Lookup)
- **Oracle Java SE 17 — `Module`:** distinguishes readability, exported packages, and opened packages. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Module.html
- **JLS 17 §6.6 Access Control:** private/package/protected and Java access rules. https://docs.oracle.com/javase/specs/jls/se17/html/jls-6.html#jls-6.6