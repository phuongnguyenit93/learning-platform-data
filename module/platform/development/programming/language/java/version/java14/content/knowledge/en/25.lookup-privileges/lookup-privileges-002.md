# hasFullPrivilegeAccess: Combining PRIVATE and MODULE Privileges in MethodHandles.Lookup

## Learning Objectives

In Java, `java.lang.invoke.MethodHandles.Lookup` is an **access capability object** used to look up and create `MethodHandle`/`VarHandle` instances. Two lookups pointing to the same class can still have different access capabilities because they carry different **lookup modes**. An important API is:

```java
boolean full = lookup.hasFullPrivilegeAccess();
```

This method was introduced in **Java 14** and remains supported in current JDKs. It returns `true` only if the lookup has **both**:

- The `MethodHandles.Lookup.PRIVATE` privilege.
- The `MethodHandles.Lookup.MODULE` privilege.

Not just one of the two, not just `PUBLIC`, and **not** "JVM administrative privilege" or permission to access every field across the entire application.

After this lesson, you will understand:

1. The nature of `Lookup` and the `PRIVATE`, `MODULE`, and `ORIGINAL` modes.
2. How to check privileges using `hasFullPrivilegeAccess()` and `lookupModes()`.
3. Why `dropLookupMode(PROTECTED)` can **retain full privilege**, whereas dropping `PRIVATE` or `MODULE` loses full privilege.
4. Why `Lookup.in(...)`, `privateLookupIn(...)`, and `publicLookup()` produce different results.
5. Package-opening and module-readability conditions when obtaining a private lookup **across module boundaries**.
6. How to run a Java 17+ program that verifies actual privileges via `findStatic`, not just by comparing bitmasks.
7. How to avoid using the deprecated `hasPrivateAccess()` and avoid leaking powerful lookups to untrusted code.

**Current scope:** All examples use **JDK 17 or later** and official APIs in `java.base`, without requiring `--enable-preview`. Sections intended solely to illustrate the module model are clearly marked as illustrative examples rather than standalone compilable programs.

## 1. Lookup is not unchecked Java reflection

In `java.lang.invoke`, a lookup represents the **class on whose behalf member lookup is performed** along with the granted privileges. For example:

```java
import java.lang.invoke.MethodHandles;

MethodHandles.Lookup lookup = MethodHandles.lookup();
```

`MethodHandles.lookup()` is a **caller-sensitive** method: its privileges and `lookupClass()` are determined by the **calling class**, not a free "super privilege" used to open every other class.

A Lookup creates a `MethodHandle` such as:

```java
MethodHandle handle = lookup.findVirtual(
        String.class,
        "length",
        MethodType.methodType(int.class));
```

This is a snippet **inside a method** with imports for `java.lang.invoke.MethodHandle` and `java.lang.invoke.MethodType`. `findVirtual` checks privileges at handle creation time. Once the handle has been created successfully, each invocation of the handle does not repeat the full access check performed during initial creation.

This point is crucial: a `Lookup` object with private privileges must be treated as a **sensitive capability**. Passing it to an untrusted library or plugin can allow that code to create handles accessing members it could not look up on its own.

## 2. The formula for hasFullPrivilegeAccess()

Per the Javadoc, the method's definition is:

```java
boolean full = lookup.hasFullPrivilegeAccess();
```

It is logically equivalent to:

```java
int modes = lookup.lookupModes();

boolean hasPrivate =
        (modes & MethodHandles.Lookup.PRIVATE) != 0;
boolean hasModule =
        (modes & MethodHandles.Lookup.MODULE) != 0;

boolean fullByBits = hasPrivate && hasModule;
```

These two code blocks are **illustrative snippets inside a method**, assuming variables/imports are already set up; the complete runnable program is in section 7.

**Truth table:**

| Has `PRIVATE` | Has `MODULE` | `hasFullPrivilegeAccess()` | Meaning |
| --- | --- | --- | --- |
| `false` | `false` | `false` | Lacks both required privileges |
| `false` | `true` | `false` | Has module context but lacks private privilege |
| `true` | `false` | `false` | Has private privilege on the lookup class but lost module privilege |
| `true` | `true` | `true` | Satisfies *full privilege access* |

**Distinctive point:** The `PRIVATE` and `MODULE` modes are **conceptually independent**. They do not have an "having `PRIVATE` implies having `MODULE`" relationship in every lookup. A lookup transferred across another module via `privateLookupIn` can have `PRIVATE` **without** having `MODULE`.

**Do not misinfer:** `full == true` does **not** prove access to all private members across the entire JVM. Specific lookup steps remain constrained by `lookupClass`, nest, module readability, exports/opens, member name, and method/field signature.

## 3. What is the PRIVATE privilege?

`Lookup.PRIVATE` represents the ability to access `private` members **within the scope permitted to the lookup class by Java**, including private members of the lookup class and related **nestmates**.

Example with two classes in the same **nest**:

```java
public final class Outer {
    private static String token() {
        return "outer";
    }

    static final class Inner {
        private static String token() {
            return "inner";
        }
    }
}
```

This snippet only illustrates how nested classes in the same nest can undergo appropriate private access checks. It does **not** have a standalone `main`. A full lookup from `Outer` can find private members that Java allows within the nest; however, a lookup that has undergone `dropLookupMode(PRIVATE)` no longer has the corresponding private privilege.

**Do not confuse:** `Lookup.PRIVATE` is a **lookup privilege bit**, whereas the `private` modifier is the **declared visibility level of a member**. A private member does not become public just because some lookup in the application has the `PRIVATE` bit.

A lookup with `PRIVATE` but lacking `MODULE` can arise after valid cross-module deep reflection; it can look up private members of the **target lookup class**, yet it is still **not considered a full-privilege lookup** under the API's criteria.

## 4. What is the MODULE privilege?

`Lookup.MODULE` certifies a special relationship between the origin of access privileges and the **module of the current lookup class**. The Javadoc describes a lookup with this mode as one whose original creator can be verified to belong to the same module as the lookup class.

This is useful because the Java Platform Module System (JPMS) distinguishes:

- Which module **reads** which module.
- Which package is **exports**-ed for public API access elsewhere.
- Which package is **opens**-ed to allow *deep reflection* where needed.

Having `MODULE` **does not mean** having private access to every class in the same module. Conversely, a lookup with `MODULE` but lacking `PRIVATE` is insufficient to be used as the source for `MethodHandles.privateLookupIn(...)`.

Therefore, checking **both** modes is required to qualify as "full privilege." This rule protects the ability to prove the origin of privileges when a lookup crosses module boundaries.

### Example where MODULE remains while PRIVATE is lost

```java
MethodHandles.Lookup full = MethodHandles.lookup();
MethodHandles.Lookup moduleOnlyRelative =
        full.dropLookupMode(MethodHandles.Lookup.PRIVATE);
```

`moduleOnlyRelative` **does not necessarily contain only the single MODULE bit**: it usually still holds modes such as `PUBLIC` and `PACKAGE`. The variable name merely emphasizes that **MODULE remains while PRIVATE is lost**. Even so:

```java
moduleOnlyRelative.hasFullPrivilegeAccess(); // false
```

You cannot recreate the `PRIVATE` bit from a downgraded lookup merely via `in(...)`. To obtain a stronger lookup, you must go through a **valid privilege source**, such as calling `MethodHandles.lookup()` from the proper caller or `privateLookupIn` with a source lookup that retains sufficient privileges and satisfies module conditions.

## 5. Other modes do not replace the PRIVATE + MODULE pair

`Lookup.lookupModes()` returns a **bitmask**. The modes supported by JDK 17 include:

| Mode | Summary role | Required for `hasFullPrivilegeAccess()`? |
| --- | --- | --- |
| `PUBLIC` | Access public members/types per module checks | Not a condition checked directly |
| `PRIVATE` | Private access capability within the proper lookup context | **Yes** |
| `PROTECTED` | Privileges related to protected members conforming to Java access rules | No |
| `PACKAGE` | Package-private privileges within the runtime package | No |
| `MODULE` | Module verification privilege of the lookup class | **Yes** |
| `UNCONDITIONAL` | Access to public types in unconditionally exported packages, typically `publicLookup()` | No |
| `ORIGINAL` | Original lookup from caller/VM bootstrap; carries extra capability for caller-sensitive methods | No |

Because modes are represented as **bits** rather than a simple hierarchical order, do not use numeric comparisons such as `lookupModes() >= Lookup.PRIVATE` to infer privilege levels.

Also do not merely check `lookupModes() != 0`: having a `PUBLIC` mode does not by itself grant private and module privileges.

**When checking the full-privilege condition:** prefer calling `hasFullPrivilegeAccess()` directly. Bitmask inspection should be reserved for learning, diagnostics, or when you need to distinguish specifically which modes are present.

## 6. ORIGINAL differs from full privilege access

Starting in Java 16, the JDK includes the `Lookup.ORIGINAL` mode. This mode marks an original lookup created from a caller's `MethodHandles.lookup()` (or one created by the VM bootstrap) and enables certain additional capabilities, such as creating method handles for some **caller-sensitive methods**.

**Common point of confusion:** `hasFullPrivilegeAccess()` only requires `PRIVATE` + `MODULE`; it **does not require `ORIGINAL`**.

Example:

```java
MethodHandles.Lookup original = MethodHandles.lookup();
MethodHandles.Lookup withoutProtected =
        original.dropLookupMode(MethodHandles.Lookup.PROTECTED);
```

Per the Javadoc, `dropLookupMode(PROTECTED)` drops `PROTECTED` and `ORIGINAL`, yet can still **keep both PRIVATE and MODULE**, so:

```java
withoutProtected.hasFullPrivilegeAccess(); // true
```

Losing `ORIGINAL` can restrict behavior with caller-sensitive methods even though `hasFullPrivilegeAccess()` remains `true`. This demonstrates that "full privilege access" is a **term with an API-specific definition**, not a claim that the bitmask has every possible mode set.

In the program in section 7, you will see a line showing `ORIGINAL=false` yet `FULL=true`. That is not a JDK bug.

## 7. Standalone Java 17+ program with exact stdout

This example verifies both the **bitmask** and **private member lookup behavior**. We use two top-level classes in the **same default package and same unnamed module** yet in **different nests**; thus `Lookup.in(...)` loses `PRIVATE` when moving from one class to the other, while `privateLookupIn(...)` can create a new private lookup under valid conditions.

**Create a single file named `LookupPrivilegeDemo.java`**, containing both top-level classes as follows:

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodHandles.Lookup;
import java.lang.invoke.MethodType;

public final class LookupPrivilegeDemo {
    private LookupPrivilegeDemo() {
    }

    private static String secret() {
        return "main-secret";
    }

    private static void show(String name, Lookup lookup) {
        int modes = lookup.lookupModes();
        boolean privateMode = (modes & Lookup.PRIVATE) != 0;
        boolean moduleMode = (modes & Lookup.MODULE) != 0;
        boolean originalMode = (modes & Lookup.ORIGINAL) != 0;
        boolean full = lookup.hasFullPrivilegeAccess();

        if (full != (privateMode && moduleMode)) {
            throw new AssertionError("Invalid privilege calculation");
        }

        System.out.printf(
                "%s PRIVATE=%s MODULE=%s ORIGINAL=%s FULL=%s%n",
                name, privateMode, moduleMode, originalMode, full);
    }

    private static void expectDenied(
            String name, Lookup lookup, Class<?> target)
            throws NoSuchMethodException {

        try {
            lookup.findStatic(
                    target,
                    "secret",
                    MethodType.methodType(String.class));
            throw new AssertionError("Access unexpectedly granted");
        } catch (IllegalAccessException expected) {
            System.out.println(name + "=true");
        }
    }

    public static void main(String[] args) throws Throwable {
        Lookup original = MethodHandles.lookup();
        Lookup dropProtected =
                original.dropLookupMode(Lookup.PROTECTED);
        Lookup dropPrivate =
                original.dropLookupMode(Lookup.PRIVATE);
        Lookup dropModule =
                original.dropLookupMode(Lookup.MODULE);
        Lookup publicLookup = MethodHandles.publicLookup();

        Lookup inOtherNest = original.in(Vault.class);
        Lookup privateForVault =
                MethodHandles.privateLookupIn(Vault.class, original);

        show("original", original);
        show("drop-protected", dropProtected);
        show("drop-private", dropPrivate);
        show("drop-module", dropModule);
        show("public", publicLookup);
        show("in-other-nest", inOtherNest);
        show("private-lookup-in", privateForVault);

        MethodHandle own = original.findStatic(
                LookupPrivilegeDemo.class,
                "secret",
                MethodType.methodType(String.class));
        System.out.println("own-secret=" + (String) own.invokeExact());

        expectDenied(
                "drop-private-denied",
                dropPrivate,
                LookupPrivilegeDemo.class);

        expectDenied(
                "in-other-nest-denied",
                inOtherNest,
                Vault.class);

        MethodHandle target = privateForVault.findStatic(
                Vault.class,
                "secret",
                MethodType.methodType(String.class));
        System.out.println("vault-secret=" + (String) target.invokeExact());

        try {
            MethodHandles.privateLookupIn(Vault.class, dropModule);
            throw new AssertionError("Downgraded lookup accepted");
        } catch (IllegalAccessException expected) {
            System.out.println("drop-module-privateLookupIn-denied=true");
        }
    }
}

final class Vault {
    private Vault() {
    }

    private static String secret() {
        return "vault-secret";
    }
}
```

### Compile and run with JDK 17 or later

In the directory containing the file:

```bash
javac --release 17 LookupPrivilegeDemo.java
java LookupPrivilegeDemo
```

**Exact expected stdout** when running the program properly on JDK 17+:

```text
original PRIVATE=true MODULE=true ORIGINAL=true FULL=true
drop-protected PRIVATE=true MODULE=true ORIGINAL=false FULL=true
drop-private PRIVATE=false MODULE=true ORIGINAL=false FULL=false
drop-module PRIVATE=false MODULE=false ORIGINAL=false FULL=false
public PRIVATE=false MODULE=false ORIGINAL=false FULL=false
in-other-nest PRIVATE=false MODULE=true ORIGINAL=false FULL=false
private-lookup-in PRIVATE=true MODULE=true ORIGINAL=false FULL=true
own-secret=main-secret
drop-private-denied=true
in-other-nest-denied=true
vault-secret=vault-secret
drop-module-privateLookupIn-denied=true
```

### Why does each result occur?

1. **`original`:** `MethodHandles.lookup()` called directly in `LookupPrivilegeDemo` creates this class's original lookup, containing `PRIVATE`, `MODULE`, and `ORIGINAL`. It has permission to create a handle accessing its own private `secret()` method.
2. **`drop-protected`:** `dropLookupMode(PROTECTED)` removes `PROTECTED` and `ORIGINAL` without removing `PRIVATE` or `MODULE`. Thus `FULL=true` even though `ORIGINAL=false`.
3. **`drop-private`:** when `PRIVATE` is lost, `MODULE` remains, but the *two-bit* condition no longer holds. `FULL=false`. Looking up `LookupPrivilegeDemo`'s private method through this lookup throws `IllegalAccessException`.
4. **`drop-module`:** dropping `MODULE` also cascades to losing `PACKAGE` and `PRIVATE` per `dropLookupMode` rules. Thus both bits are false and this lookup **cannot** be used as a successful input to `privateLookupIn(Vault.class, ...)`.
5. **`public`:** `MethodHandles.publicLookup()` is a lookup with appropriate public/unconditional privileges and has neither `PRIVATE` nor `MODULE`. It is not an option for accessing private members.
6. **`in-other-nest`:** `Lookup.in(Vault.class)` moves the lookup class to `Vault` in the **same unnamed module and same package**, yet the two top-level classes are in **different nests**. Therefore `PRIVATE` is lost, `MODULE` remains, `FULL=false`; the private method `Vault.secret()` is still denied.
7. **`private-lookup-in`:** `MethodHandles.privateLookupIn(Vault.class, original)` is permitted because the caller lookup has sufficient privileges and `Vault` is in the same module. The result has `PRIVATE` + `MODULE`, so `FULL=true`; it **lacks** `ORIGINAL`, yet can still create a method handle for `Vault`'s private method.
8. `expectDenied` verifies actual privileges by attempting `findStatic` and only printing `...=true` when **`IllegalAccessException`** occurs. If access were unexpectedly granted, the program throws `AssertionError` instead of pretending QA passed.
9. `MethodHandle.invokeExact()` requires an exact signature; the `(String)` cast explicitly specifies the expected return type. If the method does not exist or has the wrong signature, the code does not misinterpret that as "lacking private access."

**This is a standalone runnable program**, independent of `module-info`, external JAR files, or system package-opening configuration. It uses **two top-level classes in the same file** according to Java rules (only `LookupPrivilegeDemo` is declared `public`).

## 8. Lookup.in() is not a way to elevate privileges

`lookup.in(Target.class)` switches the **lookup class context** to `Target`, yet per the documentation it **never increases privileges** relative to the old lookup.

Common scenarios:

| Moving the lookup class to... | Privileges that may be lost | Result for `hasFullPrivilegeAccess()` |
| --- | --- | --- |
| The current class itself | May remain unchanged | Usually `true` if source is full |
| A class in the **same nest**, with source still holding private | Can retain `PRIVATE` and `MODULE`; `ORIGINAL` is lost upon changing class | Can be `true` |
| A class in a **different nest, same package/module** | Loses `PRIVATE` and nest-dependent privileges | `false` |
| A class in a **different package, same module** | Loses `PRIVATE`/`PACKAGE` | `false` |
| A class in **another module** | Loses `MODULE` and internal privileges | `false` |
| An inaccessible class | All privileges may be stripped | `false` |

The table describes typical transformations starting from a **full source lookup**; exact outcomes also depend on `lookupClass`, nest, target accessibility, and source modes.

**A common misconception:** Placing the target in the same **package** does not automatically make two classes share the **same nest**. Two top-level classes like `LookupPrivilegeDemo` and `Vault` are in different nests even when in the same file and package, so `Lookup.in(Vault.class)` does not retain private access.

If you need to access private members of a class outside your nest, do **not** try to "work around" it with `in(...)`. Use the `privateLookupIn(...)` API when valid privileges exist and the target module permits it, or design an appropriate public API.

## 9. privateLookupIn() requires a full-privilege input

API signature:

```java
MethodHandles.Lookup targetLookup =
        MethodHandles.privateLookupIn(
                Target.class, callerLookup);
```

This is an illustrative snippet: `Target` and `callerLookup` must be defined in actual scope.

To perform deep reflection with `privateLookupIn(Target.class, caller)`, **the caller lookup must have both `PRIVATE` and `MODULE`**. In other words, `caller.hasFullPrivilegeAccess()` must be `true`. In addition, target must be a valid class, and module-graph readability/package-open requirements must be satisfied.

A defensive pattern:

```java
if (!callerLookup.hasFullPrivilegeAccess()) {
    throw new IllegalArgumentException(
            "Caller lookup must have PRIVATE and MODULE");
}

MethodHandles.Lookup access =
        MethodHandles.privateLookupIn(
                Target.class, callerLookup);
```

This is an **illustrative snippet inside a method** and does not by itself guarantee that `privateLookupIn` will succeed: target class conditions and module readability/opens must also be met, and the API can still throw `IllegalAccessException`. In a general-purpose library, avoid throwing arbitrary exceptions and instead choose error handling matching the application's contract.

### Target in the same module

Suppose caller and target are in the **same module**, and the caller lookup has full privilege. `privateLookupIn` can create a target lookup with:

- `PRIVATE=true`.
- `MODULE=true`.
- `hasFullPrivilegeAccess()=true`.
- `ORIGINAL=false`, because this is not the original lookup created by `MethodHandles.lookup()` in the target class.

The `LookupPrivilegeDemo` program demonstrates that exact scenario with `Vault`.

### Target in a different module

Suppose the caller is in named module `m.client` and the target is in `m.provider`. To obtain a private lookup on the target class, you need **at least**:

1. `m.client` **reads** `m.provider` (e.g., `requires m.provider;` in the client's module descriptor).
2. `m.provider` **opens** the target's package to `m.client`, via `opens pkg.name to m.client;` or an equivalent module configuration permitted by the system.
3. The caller's source lookup has `PRIVATE` and `MODULE`.

When deep reflection is permitted, `privateLookupIn` across module boundaries typically produces a lookup **with `PRIVATE` but without `MODULE`**. Hence:

```text
Cross-module private lookup:
PRIVATE=true
MODULE=false
hasFullPrivilegeAccess()=false
```

The lines above represent a **result model for a permitted cross-module case**, not stdout from the program in section 7. This is a concrete example of why `PRIVATE` and `MODULE` are **not identical**. The returned lookup can still access private members of the **target class**, yet because it lacks `MODULE`, it cannot be used as the source to create a further private lookup via `privateLookupIn` in a subsequent step.

**Important:** `exports` and `opens` are not interchangeable. `exports` typically provides access to public types/members; `opens` serves deep reflection under defined conditions. Do not open `java.base` or entire modules via launcher flags just to run a demo: the main example stays in the same module and therefore needs no such step.

## 10. dropLookupMode() and the non-restoration principle

`Lookup.dropLookupMode(int modeToDrop)` creates a **new, reduced-privilege lookup**. It does not mutate the source lookup. This is the basis for a library to hand a narrower lookup to a plugin or less-trusted component.

| Operation on a full lookup | Related state | Full privilege? |
| --- | --- | --- |
| Drop nothing | `PRIVATE` and `MODULE` remain | `true` |
| `dropLookupMode(PROTECTED)` | Drops `PROTECTED` and `ORIGINAL`, keeps `PRIVATE` + `MODULE` | `true` |
| `dropLookupMode(PRIVATE)` | Loses `PRIVATE`, retains `MODULE` | `false` |
| `dropLookupMode(PACKAGE)` | Loses `PACKAGE` and `PRIVATE`, retains `MODULE` | `false` |
| `dropLookupMode(MODULE)` | Loses `MODULE`, `PACKAGE`, and `PRIVATE` | `false` |
| `dropLookupMode(PUBLIC)` | Loses all normal lookup privileges | `false` |

Note mode dependencies: when dropping `MODULE`, the Javadoc specifies a cascading loss of `PACKAGE` and `PRIVATE`. Dropping `PACKAGE` also cascades to losing `PRIVATE`. Conversely, **dropping `PROTECTED` does not necessarily drop PRIVATE/MODULE**, so `hasFullPrivilegeAccess()` can remain true.

Dropped modes **cannot be re-elevated** by calling `in(...)` or dropping another mode on the downgraded lookup. However, if **trusted code still holds a reference to the strong source lookup**, that code can still use the source to create other lookups. Therefore, downgrading is only safe when you **do not simultaneously leak the strong source** to an untrusted component.

**Do not pass arbitrary bitmasks:** `dropLookupMode(mode)` accepts **a single valid mode** from the set defined by the API, not an arbitrary combination like `PRIVATE | MODULE` to clear multiple bits at once. To reduce multiple privileges, call the API according to its rules (and understand the cascading drops).

## 11. hasFullPrivilegeAccess differs from hasPrivateAccess

Java 14 added `hasFullPrivilegeAccess()` to clarify the meaning of **PRIVATE + MODULE**. In current JDKs, `Lookup.hasPrivateAccess()` is **`@Deprecated(since="14")`** and the documentation recommends using `hasFullPrivilegeAccess()` instead.

Reason: the name `hasPrivateAccess` easily misleads developers into thinking it only checks for the `PRIVATE` mode. Per the current Javadoc, this deprecated method historically/semantically checks both `PRIVATE` and `MODULE`, yet **should not be used when writing new code**.

Distinguish two questions:

- "Does this Lookup have the `PRIVATE` bit?" → `(lookup.lookupModes() & Lookup.PRIVATE) != 0`.
- "Does this Lookup have **full privilege access**?" → `lookup.hasFullPrivilegeAccess()`.

These two questions are **not equivalent** when a private lookup has teleported across modules: it may have `PRIVATE` while no longer having `MODULE`.

### Also do not use ORIGINAL as a substitute

`(lookup.lookupModes() & Lookup.ORIGINAL) != 0` checks a **different** privilege related to the lookup's origin. A target lookup created by `privateLookupIn` in the same module may **lack ORIGINAL yet still be full**. When writing code that requires `privateLookupIn`, check the criterion actually used by the API rather than requiring a stronger mode than necessary.

## 12. Interpreting security and module encapsulation

The name `hasFullPrivilegeAccess` sounds like a form of "root access," yet it is **privilege relative to the lookup class** under language and module rules.

Specifically:

1. A full lookup of `MyClass` **cannot** arbitrarily read every private field of `java.lang.String`. Package `java.lang` in `java.base` is encapsulated under module rules.
2. To perform deep reflection into another module, there must be **readability** and the package must be **opens** to the caller module, alongside other API conditions.
3. Even with full privilege, lookups via `findVirtual`, `findStatic`, `findGetter`, or `findVarHandle` still depend on **exact member kind, name, and signature**. A wrong name can throw `NoSuchMethodException`/`NoSuchFieldException`; insufficient privilege can throw `IllegalAccessException`.
4. `Lookup` is a **capability**: do not expose a full-privilege lookup unconditionally through a public API. A library can expose a specific operation API, or provide a downgraded lookup when needed.
5. In modular systems, **do not open all packages via `--add-opens`** as a default measure. That widens the deep-reflection surface and can mask module design flaws.
6. A lookup that has already succeeded in creating a `MethodHandle` has different security implications from sending a **lookup factory** outside: a factory can create many different handles within its privilege scope.
7. Do not rely on `Lookup.toString()` to make access decisions. That string is useful for debugging, yet does not replace `lookupModes()` and `hasFullPrivilegeAccess()`.

If a framework such as a serializer, DI container, bytecode enhancer, or runtime linker needs to access private members, clearly establish **why** that privilege is needed and from which module. Checking `hasFullPrivilegeAccess` alone is not enough to guarantee `privateLookupIn(Target, lookup)` will succeed: you must still handle `IllegalAccessException` according to system policy.

## 13. Common mistakes and fixes

### Mistake 1 — Checking only PRIVATE and concluding full

`(modes & Lookup.PRIVATE) != 0` checks only **one bit**. When a lookup has crossed into another module, `MODULE` may have been stripped. Use `hasFullPrivilegeAccess()` to determine the full criterion.

### Mistake 2 — Checking only MODULE and concluding private access

`MODULE` certifies the module context; it does **not** grant private member access on its own. For example, `dropLookupMode(PRIVATE)` retains `MODULE` yet cannot look up private methods.

### Mistake 3 — Assuming every bit must remain for full

`dropLookupMode(PROTECTED)` can drop `PROTECTED` and `ORIGINAL` while `hasFullPrivilegeAccess()` remains `true`. The condition is PRIVATE + MODULE, **not** "all bits enabled."

### Mistake 4 — Assuming same package always means same nest

Two top-level classes in the same package are normally in **different nests**. `Lookup.in(Target.class)` can lose PRIVATE even while MODULE remains.

### Mistake 5 — Using in(Target) as a way to obtain private access

`in(...)` **does not elevate privileges**. For a class in a different nest, use `privateLookupIn(...)` if privileges permit, or an appropriate public API.

### Mistake 6 — Passing a lookup missing PRIVATE/MODULE to privateLookupIn

`privateLookupIn(Target.class, downgradedLookup)` may be rejected before examining target details when the source is not full. Privileges cannot be recovered by switching the lookup class.

### Mistake 7 — Crossing modules and assuming MODULE remains intact

A lookup teleporting into another module has `MODULE` stripped. Even if `PRIVATE` on the target remains after a successful `privateLookupIn`, `FULL` is still false.

### Mistake 8 — Writing new code with hasPrivateAccess()

`hasPrivateAccess()` has been deprecated since Java 14. For checking **full privilege**, use `hasFullPrivilegeAccess()`; if only a single mode is needed, check the bit explicitly.

### Mistake 9 — Assuming full means bypassing all module opens

`hasFullPrivilegeAccess()==true` only describes the capability of the source lookup. Access to members in another module can still be validly denied due to missing `opens` or module readability.

### Mistake 10 — Comparing lookupModes() as raw numbers

`lookupModes() == 15` or `== 31` is error-prone because the mode set changes across JDKs, notably with `ORIGINAL`. Use bitmasking or semantic APIs rather than relying on magic numbers.

### Mistake 11 — Passing a full lookup to untrusted code

A Lookup is a powerful capability that can be used to create many handles. Intentionally downgrade privileges, and do not keep a strong source publicly accessible.

### Mistake 12 — Testing privileges with the wrong method signature

`NoSuchMethodException` caused by a mismatched name/signature does not prove missing permission. Read the actual exception type, identify the class/lookup class/modes, and test against a member known to exist.

## 14. QA table and practice exercises

### Privilege evaluation checklist

| Scenario | PRIVATE | MODULE | FULL | Result to explain |
| --- | --- | --- | --- | --- |
| `MethodHandles.lookup()` in a normal caller | Yes | Yes | True | Full relative to the caller class |
| `publicLookup()` | No | No | False | Appropriate public/unconditional only |
| `dropLookupMode(PROTECTED)` from full | Yes | Yes | True | Does not require ORIGINAL |
| `dropLookupMode(PRIVATE)` from full | No | Yes | False | No longer has private |
| `dropLookupMode(MODULE)` from full | No | No | False | Loses module and dependent privileges |
| `in(OtherTopLevel.class)` same package, different nest | No | Yes | False | Does not arbitrarily elevate/retain private |
| `privateLookupIn(OtherTopLevel.class, full)` same module | Yes | Yes | True | Valid deep access within module |
| `privateLookupIn(Target.class, full)` across modules if opens/reads valid | Yes | No | False | Private on target, yet no full privilege |

### Exercise 1 — Prove the formula

Run `LookupPrivilegeDemo.java` and verify that every line with `FULL` matches `PRIVATE && MODULE`. Explain why the `drop-protected` line prints `FULL=true` even though `ORIGINAL=false`.

### Exercise 2 — Test actual privileges

Replace `Vault.secret()` with another private method and fix the `MethodType` accordingly. Verify that `inOtherNest` cannot create the handle, while `privateForVault` can create and invoke it. Distinguish `IllegalAccessException` from `NoSuchMethodException`.

### Exercise 3 — Test dropLookupMode(PACKAGE)

Add a lookup `original.dropLookupMode(Lookup.PACKAGE)` and print PRIVATE/MODULE/FULL. Prediction: `PRIVATE=false`, `MODULE=true`, `FULL=false`. Compare with `dropLookupMode(PROTECTED)`.

### Exercise 4 — Compare in() with privateLookupIn()

Use two classes in different nests within the same module. Identify `lookupClass()` on both resulting lookups; record the `PRIVATE/MODULE` bitmask. Explain why `in(...)` cannot replace `privateLookupIn(...)`.

### Exercise 5 — Identify the cross-module case

Design a diagram of two modules `m.client` and `m.provider` where `m.client` reads `m.provider` and the target package is intentionally opened to `m.client`. Predict the modes of the lookup after `privateLookupIn`: `PRIVATE=true`, `MODULE=false`, `FULL=false`. Distinguish **the ability to read private members of target** from **the ability to create another private lookup elsewhere**.

### Exercise 6 — Least-privilege API design

You are writing a library that only needs to call one public static method. Should you pass `MethodHandles.publicLookup()`, a verified `MethodHandle`, or an entire full-privilege lookup out to a plugin? Analyze the principle of least privilege and the risk of exposing the original lookup.

**Completion criteria:** Learners accurately explain `hasFullPrivilegeAccess()` as **both PRIVATE and MODULE**; distinguish it from `ORIGINAL` and the deprecated `hasPrivateAccess()`; know that privileges are stripped via `dropLookupMode`, `in`, and `privateLookupIn`; and can verify private-access behavior with a current Java example.

## 15. Official documentation

- [Oracle Java SE 17 — MethodHandles.Lookup API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): `hasFullPrivilegeAccess`, `lookupModes`, `dropLookupMode`, `PRIVATE` and `MODULE` privileges, deprecated `hasPrivateAccess`.
- [Oracle Java SE 26 — MethodHandles.Lookup API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): confirms the rules remain current along with the lookup privilege table in recent JDKs.
- [Oracle Java SE 17 — MethodHandles API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandles.html): `lookup`, `publicLookup`, and `privateLookupIn`.
- [Oracle Java SE 17 — MethodHandle API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandle.html): `invokeExact` and notes on exact method types.
- [Java Platform Module System — JLS, Programs and Compilation Units](https://docs.oracle.com/javase/specs/jls/se17/html/jls-7.html): `requires`, `exports`, and `opens` declarations in named modules.

**Remember:** `lookup.hasFullPrivilegeAccess()` returns `true` **only when the lookup holds both `PRIVATE` and `MODULE` modes**. It does not require `ORIGINAL` and does not grant JVM-wide access. When working with method handles, understand the lookup's origin, the target's module/nest, restrictions after downgrading, and the principle of **granting only the exact privileges needed**.