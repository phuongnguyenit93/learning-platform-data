# previousLookupClass When Transferring Lookup Across Modules in Java

> **Scope:** Lesson in **Java 14 → Lookup Privileges**, focusing on `java.lang.invoke.MethodHandles.Lookup.previousLookupClass()` when a `Lookup` is transferred (*teleported*) between Java modules. The `previousLookupClass()` method has existed since **Java 14** and remains supported in Java SE 17/21/25. Examples use **Java 17+**, the Java Platform Module System (JPMS), and official `MethodHandles` APIs, without preview features or outdated encapsulation-bypass techniques.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the difference between `lookupClass()` and `previousLookupClass()`; understand why `null` is a normal result.
2. Determine the effect of `Lookup.in(Class<?>)` and `MethodHandles.privateLookupIn(Class<?>, Lookup)` on **lookup class**, **previous lookup class**, and **lookup modes**.
3. Distinguish teleportation **within the same module**, **to a second module**, **within the second module**, **back to the old module**, and **to a third module**.
4. State accurately that the `MODULE` privilege is lost when teleporting across module boundaries; `Lookup.in` cannot increase privileges.
5. Understand why `PUBLIC` on a teleported lookup must check **readability and exports from both the current module and the previous module**.
6. Distinguish `exports` from `opens`, explain the conditions for calling `privateLookupIn` across modules, and explain why a lookup with `PRIVATE` that has lost `MODULE` cannot subsequently request another private lookup.
7. Recognize the special case of `MethodHandles.publicLookup()` and the `UNCONDITIONAL` mode: `previousLookupClass()` remains `null`.
8. Write a Java 17+ program to inspect `lookupModes()`, public/private access privileges, and privilege loss when traversing to a third module.
9. Use this mechanism to design frameworks, runtime libraries, or plugins following the **principle of least privilege**, avoiding accidental sharing of a privileged lookup.

**Keep in mind first:** `previousLookupClass()` is **not** a complete history of all traversed classes, nor is it a previous class loader. It records the **lookup class in a different module from which the current Lookup just teleported**, per JDK rules. It can be `null` even when a `Lookup` was created or moved to another class.

## 2. Lookup is a "member-lookup capability," not merely a Class

`MethodHandles.Lookup` is used to create a `MethodHandle` or `VarHandle` when member access checks are required. A lookup carries at least three pieces of information:

- **`lookupClass()`:** the class serving as the current lookup context.
- **`previousLookupClass()`:** the class in a **different module** from the prior teleport step, or `null` when no such context exists.
- **`lookupModes()`:** a bitmask representing the remaining permitted access levels, such as `PUBLIC`, `PRIVATE`, `PACKAGE`, `MODULE`, `UNCONDITIONAL`.

A lookup is also subject to JPMS and Java visibility conditions: whether the current class/module reads the other module, whether the package has `exports` or `opens` to the right target, and whether the member is public/private.

Example creating a lookup in a class:

```java
import java.lang.invoke.MethodHandles;

class Example {
    static void inspect() {
        MethodHandles.Lookup lookup = MethodHandles.lookup();
        System.out.println(lookup.lookupClass() == Example.class);
        System.out.println(lookup.previousLookupClass() == null);
    }
}
```

This is an **illustrative class** without `main`, so it is not a standalone runnable program. When `MethodHandles.lookup()` is called directly inside `Example.inspect()`, it creates a lookup for `Example.class`; `previousLookupClass()` is `null` at this point.

**Unlike ordinary reflection:** `Class.getDeclaredMethods()` returns metadata about methods, whereas `Lookup.findStatic`/`findVirtual` creates method handles **after checking the lookup's privileges**. A validly created method handle can be shared for later invocation; creating a new handle and invoking an already-created handle are two distinct steps.

### 2.1. Do not confuse three concepts

| Property | Question it answers | Example |
| --- | --- | --- |
| `lookup.lookupClass()` | "Which class is the Lookup currently representing?" | `target.api.Target.class` |
| `lookup.previousLookupClass()` | "Before the transition into the current module, which class in another module did the lookup represent?" | `origin.app.Main.class` |
| `lookup.lookupModes()` | "Which privilege layers does the Lookup still have?" | `PUBLIC` present, `MODULE` lost |
| `lookup.lookupClass().getModule()` | "Which module does the current lookup class belong to?" | `m.target` |
| `lookup.previousLookupClass().getModule()` when non-null | "Which module did the previous class belong to?" | `m.origin` |

A `Class<?>` **does not grant privileges on its own**. Two `Lookup` objects returning the same `lookupClass() == Target.class` can still differ markedly in `lookupModes()` and `previousLookupClass()`, resulting in different sets of accessible members.

## 3. Why does Java need `previousLookupClass`?

In Java prior to the module system, access checks were primarily based on class/package and class loader. **JPMS** adds the rules:

- Module **M0** uses `requires M1` to read M1.
- Module **M1** uses `exports p` or `exports p to M0` to allow public types in package `p` to be seen.
- Module **M1** uses `opens p to M0` to allow deep reflection into package `p` when other conditions are met.
- A method handle created using a lookup from M0 cannot implicitly become a privileged lookup of M1.

A lookup can "teleport" from class `C` of M0 to class `D` of M1. In that case:

```text
Before:
Lookup { lookupClass=C in M0,
         previousLookupClass=null,
         modes=privileges of C }

            |
            | lookup.in(D.class) -- cross into another module
            v

After:
Lookup { lookupClass=D in M1,
         previousLookupClass=C in M0,
         modes=narrowed (MODULE lost, usually PUBLIC remains) }
```

If only `D.class` were stored and the origin `C.class` discarded, the transferred lookup could check public access purely from M1's perspective while forgetting constraints from M0. `previousLookupClass` enables the JDK to enforce a **both-sides read/visible** rule on cross-module lookups holding `PUBLIC`.

**Short definition:** `previousLookupClass()` is access-control context metadata of a teleported lookup, not a tracing tool or call stack.

## 4. Lookup creation sources: initial previous values

| Creation method | `lookupClass()` | `previousLookupClass()` | Characteristics |
| --- | --- | --- | --- |
| `MethodHandles.lookup()` | Class of the direct **caller** | `null` | Holds privileges matching the caller, typically full privilege on the original lookup. |
| `MethodHandles.publicLookup()` | Lookup class of the public lookup | `null` | Has `UNCONDITIONAL` mode; serves public types in unconditionally exported packages. |
| `lookup.in(T.class)` in the **same module** | `T.class` | Keeps old previous (may be `null`) | Privileges may drop by class/nest/package, yet never increase. |
| `lookup.in(T.class)` to **another module** | `T.class` | Old lookup class (except in the `UNCONDITIONAL` case) | Loses `MODULE`; applies cross-module access checks. |
| `privateLookupIn(T.class, caller)` in the **same module** | `T.class` | `null` | Can grant private access per contract and caller conditions. |
| `privateLookupIn(T.class, caller)` to **another module** | `T.class` | Caller's lookup class | Requires `PRIVATE + MODULE`, readability, and `opens`; result loses `MODULE`. |

**Subtle point:** `MethodHandles.lookup()` does not take a `Class<?>` to claim privileges of an arbitrary class. It is **caller-sensitive**: the original lookup's privileges are bound to the actual caller. Never write a public helper `return MethodHandles.lookup()` assuming the helper can produce a full-privilege lookup for any passed class.

### 4.1. "Previous" does not mean "preceding method"

A codebase may call:

```java
Lookup l0 = MethodHandles.lookup();     // In class C
Lookup l1 = l0.in(D.class);             // D in the same module as C
Lookup l2 = l1.in(E.class);             // E in a different module
```

If `C` and `D` are in the same module, `l1.previousLookupClass()` remains `null`; after teleporting to `E`'s module, `l2.previousLookupClass()` is **`D.class`**, not `C.class`.

This clarifies that "previous" refers to the **lookup class immediately prior to the module change**, not the class that originally created the lookup. Transitions **within the same module** can change the current lookup class before a cross-module step occurs.

## 5. Rules for `Lookup.in(Class<?>)` within the same module

Suppose two classes `C` and `D` belong to module M1:

```java
Lookup changed = original.in(D.class);
```

Result:

- `changed.lookupClass() == D.class`.
- `changed.previousLookupClass() == original.previousLookupClass()`.
- If there was no prior previous class, the result remains `null`.
- `MODULE` can be retained **if the original lookup had this mode**; changing classes within the same module **does not strip `MODULE` on its own**.
- `ORIGINAL` is lost if the lookup class actually changes.
- `PRIVATE`, `PACKAGE`, and `PROTECTED` may be dropped when changing nest, package, or inheritance relationship; **do not infer that all privileges are preserved** solely because they share a module.
- Privileges never increase; a restricted lookup cannot call `in` to regain lost privileges.

**Example:** A lookup moving from `C` in package `a` to `D` in package `b` of the same module can retain `MODULE` while losing access to package-private members of `a`. `previousLookupClass` stays `null` (if initially null) because this change **did not cross a module boundary**.

## 6. Rules when crossing to another module via `Lookup.in`

Suppose:

```text
Module M0: class C  -- requires -->  Module M1: public class D
Module M1: exports package containing D to M0
```

With the original lookup `cLookup`:

```java
Lookup dLookup = cLookup.in(D.class);
```

If `D` is accessible under JPMS conditions, the typical result is:

1. `dLookup.lookupClass() == D.class`.
2. `dLookup.previousLookupClass() == C.class` when `cLookup.lookupClass() == C.class`.
3. `MODULE` **is dropped**.
4. `PRIVATE`/`PACKAGE`/`PROTECTED` are not carried across modules via ordinary `Lookup.in`.
5. `PUBLIC` may be retained, and public access is checked against **both modules**, not just the new module.
6. If the target class was inaccessible to the lookup, the resulting lookup may lose **all access modes** (value `0`).

**The `public` modifier on class D does not grant public access to everything in module M1.** The lookup must account for `readability`, `exports`, class name, and member visibility, together with the previous module if present.

### 6.1. Multi-step teleportation tracking table

Assume `C∈M0`, `D∈M1`, and `E∈M2`, three distinct modules, and the target classes are validly passed:

| Step | New lookup class | New previous lookup class | Key privileges |
| --- | --- | --- | --- |
| `MethodHandles.lookup()` in C | C (M0) | `null` | Original privileges of C |
| `l0.in(C2.class)`, C2 in M0 | C2 (M0) | `null` | Does not increase; `MODULE` can be kept |
| `l0.in(D.class)`, D in M1 | D (M1) | C (M0) | Loses `MODULE`, keeps only appropriate public level |
| `l1.in(D2.class)`, D2 in M1 | D2 (M1) | C (M0) | Previous **stays unchanged**, privileges do not increase |
| `l1.in(E.class)`, E in M2 | E (M2) | D (M1) | **Three distinct modules → loses all access modes** |
| `l1.in(C2.class)`, back to module M0 | C2 (M0) | D (M1) | May retain partial `PUBLIC` if target accessible; does not regain full privilege |

**Distinctive point:** "Losing all privileges upon reaching a third module" is the rule for **teleporting to a class in a third module** when the current lookup class, previous lookup class, and target class belong to three different modules. It does **not** mean a lookup in M1 with previous M0 can never **find a public method in M2**. The two operations `lookup.findStatic(M2Class...)` and `lookup.in(M2Class.class)` are different; section 9 clarifies this.

### 6.2. Exact `previousLookupClass` rules for `in`

Per the Java 17/25 Javadoc, the new previous value is selected in order:

1. If the resulting lookup has `UNCONDITIONAL` → previous = `null`.
2. If the new lookup class is in the **same module** as the old lookup class → keep the old lookup's previous.
3. If the new lookup class is in a **different module** from the old lookup class → previous = the old lookup class.

Access checks and `lookupModes` capabilities are then applied; merely having a previous class does not guarantee the lookup still retains any access privileges. **`previousLookupClass()!=null` and `lookupModes()==0` can certainly both be true.**

## 7. Special case: `publicLookup()` and `UNCONDITIONAL`

`MethodHandles.publicLookup()` creates a public lookup with the `UNCONDITIONAL` mode. This mode allows accessing public types in packages that are **unconditionally exported**, without requiring the same module-readability model as an ordinary `PUBLIC` lookup.

```java
var publicOnly = MethodHandles.publicLookup();
var moved = publicOnly.in(java.util.logging.Logger.class);

System.out.println(moved.previousLookupClass() == null);
```

This is a **snippet inside a method**, and the output is `true` when run on a supported JDK. Changing the lookup class of the public lookup does not turn it into a lookup owned by the `java.logging` module, nor does it set previous to an application class.

**Distinction:**

| Mode | General meaning |
| --- | --- |
| `PUBLIC` | Public access checked via readability/exports against the lookup class, and previous lookup class if present. |
| `UNCONDITIONAL` | Public access to public types in unconditionally exported packages; previous = `null` when the resulting lookup keeps this mode. |
| `MODULE` | Module-local privilege on the current lookup; dropped when teleporting across modules. |
| `PRIVATE` | Capability to access private members within valid scope; does not imply automatically having `MODULE`. |
| `ORIGINAL` | Lookup created in an original context with special privileges; cannot be restored via `in` once lost. |

**Do not describe `publicLookup()` as "a lookup having all public privileges of every permitted module."** It remains bounded by `exports`, member modifiers, and `UNCONDITIONAL` semantics. Packages with only `exports ... to ...` (qualified exports) do not become globally public to this lookup.

## 8. Standalone program 1: observing before/after teleport with JDK modules

The first example **does not require creating three separate modules**. We create a lookup in a class belonging to the **unnamed module** (run from the classpath) and transfer it to two public classes built into the JDK:

- `java.util.logging.Logger` in module `java.logging`;
- `java.sql.DriverManager` in module `java.sql`.

Together with the program's unnamed module, these form **three distinct modules**.

Save the file **`LookupHistoryDemo.java`**:

```java
import java.lang.invoke.MethodHandles;
import java.util.logging.Logger;
import java.sql.DriverManager;

public class LookupHistoryDemo {
    private static final class Local {}

    private static boolean has(MethodHandles.Lookup lookup, int flag) {
        return (lookup.lookupModes() & flag) != 0;
    }

    public static void main(String[] args) {
        MethodHandles.Lookup original = MethodHandles.lookup();

        // Still within the unnamed module of LookupHistoryDemo.
        MethodHandles.Lookup sameModule = original.in(Local.class);

        // Transfer from unnamed module to module java.logging.
        MethodHandles.Lookup inLogging =
                original.in(Logger.class);

        // From java.logging, continue to a third module: java.sql.
        MethodHandles.Lookup inSql =
                inLogging.in(DriverManager.class);

        MethodHandles.Lookup unconditional =
                MethodHandles.publicLookup().in(Logger.class);

        System.out.println("original-previous-null="
                + (original.previousLookupClass() == null));
        System.out.println("same-module-previous-null="
                + (sameModule.previousLookupClass() == null));
        System.out.println("same-module-has-MODULE="
                + has(sameModule, MethodHandles.Lookup.MODULE));

        System.out.println("logging-class="
                + inLogging.lookupClass().getName());
        System.out.println("logging-previous-is-original="
                + (inLogging.previousLookupClass()
                        == LookupHistoryDemo.class));
        System.out.println("logging-has-PUBLIC="
                + has(inLogging, MethodHandles.Lookup.PUBLIC));
        System.out.println("logging-has-MODULE="
                + has(inLogging, MethodHandles.Lookup.MODULE));

        System.out.println("sql-previous-is-logger="
                + (inSql.previousLookupClass() == Logger.class));
        System.out.println("sql-modes=" + inSql.lookupModes());

        System.out.println("unconditional-previous-null="
                + (unconditional.previousLookupClass() == null));
        System.out.println("unconditional-has-mode="
                + has(unconditional,
                        MethodHandles.Lookup.UNCONDITIONAL));
    }
}
```

Compile and run with **JDK 17+**:

```bash
javac --release 17 LookupHistoryDemo.java
java --add-modules java.logging,java.sql LookupHistoryDemo
```

`--add-modules` ensures both JDK modules are resolved when running on runtimes that include them; on a full JDK, they are normally already available. If running on a custom runtime that omits them, the modules must be included in the runtime image first.

**Exact expected stdout:**

```text
original-previous-null=true
same-module-previous-null=true
same-module-has-MODULE=true
logging-class=java.util.logging.Logger
logging-previous-is-original=true
logging-has-PUBLIC=true
logging-has-MODULE=false
sql-previous-is-logger=true
sql-modes=0
unconditional-previous-null=true
unconditional-has-mode=true
```

The conclusions regarding `previousLookupClass`, `PUBLIC`, `MODULE`, `UNCONDITIONAL`, and `sql-modes=0` were directly cross-checked on **JDK 24** using an equivalent experiment calling `MethodHandles.lookup()` from the unnamed module; these are the semantics documented in the Java 17/25 Javadoc.

**Explanation:**

1. `original` is created by `MethodHandles.lookup()` in `LookupHistoryDemo`, previous = `null`.
2. `sameModule` switches to nested class `Local` in the **same unnamed module**, so previous remains `null` and `MODULE` remains present.
3. `inLogging` switches the lookup class to `Logger` in `java.logging`: previous is now **`LookupHistoryDemo.class`**; `PUBLIC` is kept, `MODULE` is lost.
4. `inSql` moves to a **third module** (relative to the current and previous modules): previous is **`Logger.class`**, yet lookup modes become **`0`**.
5. `unconditional` starts from `publicLookup()`; after `in(Logger.class)` it still has no previous and still carries the `UNCONDITIONAL` mode.

**Do not confuse `sql-previous-is-logger=true` with permission to access private members of Logger.** Previous is only context metadata; `inSql.lookupModes()==0` indicates the lookup has lost all capability to create access-checked method handles.

## 9. Subtle problem: PUBLIC privilege across two modules is the intersection

If a `Lookup` from **M0** teleports to **M1**, it carries `lookupClass∈M1` and `previousLookupClass∈M0`. When creating a method handle to a public type/member, the access check evaluates **both M0 and M1**.

Imagine a module **M2** containing public class `E`:

- M0 **reads** M2.
- M1 **reads** M2.
- E's package in M2 **exports** to both M0 and M1.

Then a lookup currently in M1 with previous M0 can **find** a public method of E if all appropriate conditions are met.

However:

```java
Lookup asE = lookupFromM1WithPreviousM0.in(E.class);
```

is **another teleport** from M1 into the third module M2, so the result **loses all access modes**, even though `findStatic(E.class, ...)` from the prior lookup might still succeed. This is a protective boundary preventing multi-module hopping to widen privileges.

### 9.1. Comparison table

| Operation | What happens |
| --- | --- |
| `lookup.findStatic(E.class, "m", type)` | Creates a method handle after checking accessibility of **member E.m** for the current lookup; lookup class **does not change**. |
| `lookup.in(E.class)` | Creates a **new lookup** with lookup class E; updates previous per teleport rules; if E is in a third module, all privileges may be lost. |
| `lookup.findClass("p.E")` | Looks up a class using the lookup class, loader, and corresponding access privileges; not a way to "upgrade" a lookup. |
| `MethodHandles.privateLookupIn(E.class, lookup)` | Requests new private access with stricter conditions than `in`; requires `MODULE + PRIVATE` and JPMS `reads/opens`. |

**Practical rule:** Use `findStatic/findVirtual` from a lookup with suitable privileges if you only need a public method; do not call `in` into a third module "just to be sure" and unexpectedly lose all privileges.

## 10. `privateLookupIn`: teleporting across modules and keeping PRIVATE under strict conditions

`MethodHandles.privateLookupIn(Target.class, callerLookup)` can create a lookup with sufficient privilege to access private members of `Target`. It is **not** the same as `callerLookup.in(Target.class)`.

To request a private lookup into **module M1 from caller module M0**:

1. `callerLookup` has both `PRIVATE` and `MODULE`: that is, the **full privilege** required by this method.
2. M0 **reads** M1 in the module graph.
3. M1 **opens** the package containing Target to M0 (or opens it unconditionally).
4. Target is a valid class type; not a primitive, void, or array class.

If all conditions hold:

- `result.lookupClass() == Target.class`;
- `result.previousLookupClass() == callerLookup.lookupClass()`;
- `result` has **`PRIVATE`** per the contract;
- `result` **no longer has `MODULE`** because it teleported across modules;
- `result` also lacks `ORIGINAL`.

**Important consequence:** A private lookup obtained in the new module can access private members of the target, yet because it has **lost `MODULE`**, it **cannot be used to call `privateLookupIn` into a third module to continue escalating privileges**. With `privateLookupIn`, errors from lacking privilege/access are normally `IllegalAccessException`, not necessarily Core Reflection's `InaccessibleObjectException`.

### 10.1. `exports` is not enough to create a private lookup

If the target module only has:

```java
module m.target {
    exports target.api;
}
```

then public types are accessible under `exports` rules, yet that **does not open private members to other modules**. To allow `m.origin` deep reflection into that package, add:

```java
module m.target {
    exports target.api;
    opens target.api to m.origin;
}
```

The module snippets above **are illustrative** and depend on actual module/source directories. In the complete example in section 11, module `m.target` also has `requires m.third` to illustrate the readability intersection.

**Do not put `opens ... to ALL-UNNAMED` in `module-info.java` as if that were valid module-declaration syntax.** `--add-opens module/package=ALL-UNNAMED` is a launcher option with its own use cases; module descriptors use `opens package [to module,...]`. When the target module is known, prefer qualified opens declarations to avoid granting unnecessary privileges.

## 11. Complete modular example: three modules and differing privilege levels

This example uses **three named modules** to clearly observe:

- An original lookup in `m.origin`;
- Teleporting to `m.target` and keeping `previousLookupClass = Main.class`;
- A public method in the third module `m.third` that can be looked up by the pre-teleport-to-third lookup, because **both m.origin and m.target read m.third**;
- Teleporting all the way to a class in `m.third` losing all modes;
- `privateLookupIn` into `m.target` succeeding via qualified `opens`, yet that lookup losing `MODULE` so it cannot request a further private lookup.

Directory tree:

```text
src/
  m.third/
    module-info.java
    third/api/Third.java
  m.target/
    module-info.java
    target/api/Target.java
  m.origin/
    module-info.java
    origin/app/Main.java
```

### 11.1. Third module `m.third`

File **`src/m.third/module-info.java`**:

```java
module m.third {
    exports third.api;
}
```

File **`src/m.third/third/api/Third.java`**:

```java
package third.api;

public final class Third {
    public static String hello() {
        return "THIRD_OK";
    }
}
```

### 11.2. Target module `m.target`

File **`src/m.target/module-info.java`**:

```java
module m.target {
    requires m.third;
    exports target.api;
    opens target.api to m.origin;
}
```

File **`src/m.target/target/api/Target.java`**:

```java
package target.api;

public final class Target {
    public static String hello() {
        return "PUBLIC_OK";
    }

    private static String secret() {
        return "PRIVATE_OK";
    }

    public static final class Sibling {}
}
```

Descriptor explanation:

- `requires m.third` makes `m.target` read the third module.
- `exports target.api` allows modules reading `m.target` to use public `Target`.
- `opens target.api to m.origin` allows **m.origin** deep reflection into this package if the source lookup satisfies the conditions.
- `secret()` remains **private**: only a lookup with appropriate privileges can create a method handle calling it.
- `Sibling` is a public class in the same module to demonstrate that teleporting **within the current module** does not change previous.

### 11.3. Origin module `m.origin`

File **`src/m.origin/module-info.java`**:

```java
module m.origin {
    requires m.target;
    requires m.third;
}
```

Because both `m.origin` and `m.target` read `m.third`, a lookup positioned at `m.target` with previous in `m.origin` can create a handle to a public method in `m.third` when the package is exported unconditionally.

File **`src/m.origin/origin/app/Main.java`**:

```java
package origin.app;

import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

import target.api.Target;
import third.api.Third;

public class Main {
    private static final class Local {}

    private static boolean has(MethodHandles.Lookup l, int mode) {
        return (l.lookupModes() & mode) != 0;
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup root = MethodHandles.lookup();

        // Same module m.origin.
        MethodHandles.Lookup same = root.in(Local.class);

        // m.origin -> m.target: previous becomes Main.
        MethodHandles.Lookup cross = root.in(Target.class);

        // Still in m.target: previous remains Main.
        MethodHandles.Lookup crossSibling =
                cross.in(Target.Sibling.class);

        // m.target -> m.third: three distinct modules.
        MethodHandles.Lookup third = cross.in(Third.class);

        // Deep reflection target: m.target opens target.api to m.origin.
        MethodHandles.Lookup deep =
                MethodHandles.privateLookupIn(Target.class, root);

        MethodHandles.Lookup publicMove =
                MethodHandles.publicLookup().in(Target.class);

        System.out.println("origin-prev-null="
                + (root.previousLookupClass() == null));
        System.out.println("same-prev-null="
                + (same.previousLookupClass() == null));
        System.out.println("same-has-module="
                + has(same, MethodHandles.Lookup.MODULE));

        System.out.println("cross-prev-origin="
                + (cross.previousLookupClass() == Main.class));
        System.out.println("cross-has-public="
                + has(cross, MethodHandles.Lookup.PUBLIC));
        System.out.println("cross-has-module="
                + has(cross, MethodHandles.Lookup.MODULE));
        System.out.println("sibling-prev-origin="
                + (crossSibling.previousLookupClass() == Main.class));

        MethodHandle visible = cross.findStatic(
                Target.class, "hello",
                MethodType.methodType(String.class));
        System.out.println("public-call="
                + (String) visible.invokeExact());

        // findStatic in third module without changing lookupClass.
        MethodHandle other = cross.findStatic(
                Third.class, "hello",
                MethodType.methodType(String.class));
        System.out.println("third-public-call="
                + (String) other.invokeExact());

        System.out.println("third-prev-target="
                + (third.previousLookupClass() == Target.class));
        System.out.println("third-modes=" + third.lookupModes());

        System.out.println("deep-prev-origin="
                + (deep.previousLookupClass() == Main.class));
        System.out.println("deep-has-private="
                + has(deep, MethodHandles.Lookup.PRIVATE));
        System.out.println("deep-has-module="
                + has(deep, MethodHandles.Lookup.MODULE));

        MethodHandle hidden = deep.findStatic(
                Target.class, "secret",
                MethodType.methodType(String.class));
        System.out.println("private-call="
                + (String) hidden.invokeExact());

        boolean retryFailed = false;
        try {
            MethodHandles.privateLookupIn(Third.class, deep);
        } catch (IllegalAccessException expected) {
            retryFailed = true;
        }
        System.out.println("re-private-fails=" + retryFailed);

        System.out.println("public-prev-null="
                + (publicMove.previousLookupClass() == null));
        System.out.println("public-unconditional="
                + has(publicMove,
                        MethodHandles.Lookup.UNCONDITIONAL));
    }
}
```

### 11.4. Compile and run

Place the six files exactly according to the `src/` tree above. Open a terminal in the directory containing `src` and create the `mods` output folder.

On Linux/macOS:

```bash
mkdir -p mods

javac --release 17 --module-source-path src \
  -d mods -m m.origin,m.target,m.third

java --module-path mods \
  --module m.origin/origin.app.Main
```

On Windows PowerShell, create the folder:

```powershell
New-Item -ItemType Directory -Force -Path mods

javac --release 17 --module-source-path src -d mods -m m.origin,m.target,m.third

java --module-path mods --module m.origin/origin.app.Main
```

**Expected stdout on a compliant JDK 17+:**

```text
origin-prev-null=true
same-prev-null=true
same-has-module=true
cross-prev-origin=true
cross-has-public=true
cross-has-module=false
sibling-prev-origin=true
public-call=PUBLIC_OK
third-public-call=THIRD_OK
third-prev-target=true
third-modes=0
deep-prev-origin=true
deep-has-private=true
deep-has-module=false
private-call=PRIVATE_OK
re-private-fails=true
public-prev-null=true
public-unconditional=true
```

**Verification level note:** The results correspond to the public/private/cross-module rules of the Java 17/25 Javadoc. The initial rule, switching to a second module, a third module, and the `UNCONDITIONAL` exception were tested on JDK 24 with JDK modules. The three-**named-module** sample is a compilation example structured per JPMS as shown; run the exact commands above on your project's JDK to verify the actual packaging/module-path environment.

### 11.5. Explaining notable results

- `cross-prev-origin=true`: teleport `m.origin → m.target`; previous is `Main` in the origin module.
- `cross-has-module=false`: `MODULE` privilege is lost when crossing module boundaries.
- `sibling-prev-origin=true`: switching class `Target → Target.Sibling` within the same module `m.target` preserves previous `Main`.
- `public-call=PUBLIC_OK`: the teleported lookup retains sufficient public access for a public method in an exported package.
- `third-public-call=THIRD_OK`: the lookup **has not teleported into the third module**, only looked up a public method on a class there. Both `m.origin` and `m.target` read `m.third` and `third.api` is exported, so the access check can succeed.
- `third-modes=0`: when actually calling `cross.in(Third.class)`, the lookup class, previous, and target reside in three distinct modules, stripping all modes.
- `deep-has-private=true`, `private-call=PRIVATE_OK`: the caller has `MODULE + PRIVATE` and `m.target` opens the package to `m.origin`, so `privateLookupIn` is valid.
- `deep-has-module=false`, `re-private-fails=true`: although the private lookup can call secret, it **no longer has `MODULE`** to chain `privateLookupIn`.
- `public-prev-null=true`: a public lookup with `UNCONDITIONAL` still records no previous.

**Do not use the raw numeric `lookupModes()` value as a portable test across all lookups on all JDKs**; test each required bit using `&` with Javadoc constants. The intentional exception in this lesson is `third-modes=0`: teleporting across three distinct modules is specified by the Javadoc to drop all access modes.

## 12. A teleported private lookup cannot "recursively escalate" to another module

Suppose:

```text
M0: origin.app.Main
      |
      | privateLookupIn(Target, root)
      | requires M1 and opens package M1 to M0
      v
M1: target.api.Target
      |
      | deep.has(PRIVATE)  = true
      | deep.has(MODULE)   = false
      | deep.previous     = Main
      |
      +-- findStatic(Target.privateMethod)  -> succeeds if signature matches
      |
      +-- privateLookupIn(OtherClass, deep) -> lacks MODULE
```

Even if the next target module had public `opens`, the `deep` lookup still fails the `MODULE + PRIVATE` precondition. This is a boundary protecting cross-module privileges.

**A common pitfall:** "A lookup with `PRIVATE` must have full privilege." Incorrect: full privilege for `privateLookupIn` requires both `PRIVATE` **and** `MODULE`; a teleported lookup can retain `PRIVATE` while no longer holding `MODULE`.

### 12.1. When the target is in the same module

If the caller lookup is created in a module and `Target` is in the **same module**, `privateLookupIn(Target, caller)` can return a full-privilege lookup on `Target` with `null` previous. There is no cross-module step, so no "previous class in another module" is attached.

This differs from `Lookup.in(Target.class)` within the same module: `in` only **restricts or preserves** existing privileges and is not an API guaranteed to automatically elevate into private access for the new class. If code needs private access and the contract permits it, use `privateLookupIn` under the proper conditions.

## 13. Opening packages with `exports` and `opens` must be intentional

For named modules, do not conflate the following two conditions:

| Declaration | Meaning |
| --- | --- |
| `exports p;` | Public types in package `p` are accessible to modules reading this module. |
| `exports p to m.origin;` | Public types in `p` are accessible to module `m.origin` within a qualified export scope. |
| `opens p;` | Allows deep reflection into `p` from other modules per the JPMS contract. |
| `opens p to m.origin;` | Allows deep reflection into `p` specifically from module `m.origin`. |
| `requires m.target;` | The current module reads `m.target`. |

To create a **cross-module private lookup** with `privateLookupIn`, `exports` alone **is not enough**. Appropriate `opens`, a caller with `PRIVATE+MODULE`, and readability are required.

**Security:** Opening a package to a framework module grants that framework broader deep-reflection capabilities than public API access. Open only necessary packages and only to trusted modules; avoid unconditional `opens` unless required.

### 13.1. `Class.forName` and `Lookup.in` are not equivalent

`Class.forName("p.Target")` locates and may initialize a class by name, yet does not create a lookup with private privileges. Conversely, `lookup.in(Target.class)` creates a new lookup with restricted context and modes.

With method handles, the fact that a class **exists and can be loaded** does not imply the lookup has permission to create handles to private methods. If the class is not in a public/exported package accessible to the lookup, `Lookup.in(Target.class)` may produce a lookup **with no remaining modes**; it is not a privilege-escalation method.

## 14. Distinguishing `previousLookupClass` from class loader and JPMS layer

A `Class<?>` may belong to a **named module**, an **unnamed module**, or a module in a **custom ModuleLayer**. `previousLookupClass()` returns the **`Class` object** itself, so you can inspect it:

```java
Class<?> previous = lookup.previousLookupClass();
if (previous != null) {
    Module module = previous.getModule();
    System.out.println("previous-class=" + previous.getName());
    System.out.println("previous-module=" + module.getName());
}
```

This is an illustrative snippet inside a method that has `lookup`. For an **unnamed module**, `module.getName()` may be `null`. Do not treat `null` in the module name as a bug: it is distinct from `previousLookupClass()==null`.

- `Class.getClassLoader()` identifies the class's loader; **not** the previous lookup class.
- `Class.getModule()` identifies the module the class belongs to; **not** the privilege bitmask.
- `Class.getModule().getLayer()` can help identify the layer, though a class's module might not belong to a `ModuleLayer` managed the way you assume.
- `previousLookupClass` does not record every traversed hop, is not a stack trace, and does not indicate which thread created the lookup.

A class `T` in a custom ModuleLayer is only accessible with an appropriate module graph and loader; `Lookup.in(T.class)` does not automatically add `requires` to the module graph or load an unresolved module. Creating a module layer is a separate process involving `ModuleFinder`/`Configuration`/`ModuleLayer`.

## 15. How to inspect lookups in real code

You can write a helper solely for **observing metadata**, without logging sensitive private details:

```java
static void describe(String label, MethodHandles.Lookup lookup) {
    Class<?> current = lookup.lookupClass();
    Class<?> previous = lookup.previousLookupClass();
    int modes = lookup.lookupModes();

    System.out.println(label + ".lookupClass=" + current.getName());
    System.out.println(label + ".previousLookupClass="
            + (previous == null ? "<none>" : previous.getName()));
    System.out.println(label + ".MODULE="
            + ((modes & MethodHandles.Lookup.MODULE) != 0));
    System.out.println(label + ".PRIVATE="
            + ((modes & MethodHandles.Lookup.PRIVATE) != 0));
    System.out.println(label + ".PUBLIC="
            + ((modes & MethodHandles.Lookup.PUBLIC) != 0));
}
```

This is an **illustrative method** to add to a class that imports `java.lang.invoke.MethodHandles;`. It helps analyze three states:

1. Is the lookup positioned on the class you think?
2. Which class/module did it just teleport from?
3. Which modes does it still have, especially `MODULE` and `PRIVATE`?

**Do not treat `Lookup.toString()` as a log format with an immutable contract across versions**. The Javadoc describes its display format, yet when testing privileges you should compare `lookupClass()`, `previousLookupClass()`, and the bits of `lookupModes()` rather than parsing the `toString()` string.

### 15.1. Testing failure paths

Instead of catching any exception and assuming success, catch the expected error type and assert:

```java
boolean denied = false;
try {
    MethodHandles.privateLookupIn(Third.class, deep);
} catch (IllegalAccessException expected) {
    denied = true;
}
if (!denied) {
    throw new AssertionError("Expected private access to be denied");
}
```

This pattern is inside `Main` of the three-module example. `deep` is a lookup that teleported into M1 and no longer has `MODULE`; hence `privateLookupIn` cannot grant new privileges. A good test must verify both **granted access** and **denied access**.

### 15.2. What can you conclude if `previousLookupClass()==null`?

**Only conclude:** The current lookup **has no recorded previous lookup class** per the contract. It could be:

- Created directly by `MethodHandles.lookup()`;
- `publicLookup()` or a lookup with `UNCONDITIONAL`;
- Moved within the same module from a lookup whose previous was null;
- Created by `privateLookupIn` within the same module.

Do not infer that "the lookup certainly has full privilege" or "no creation/configuration operation ever occurred" solely from previous being null. To assess privileges, you must check modes and the JPMS graph.

## 16. Common mistakes and fixes

| Misconception/error | Reason | Fix |
| --- | --- | --- |
| "`previousLookupClass` is always the very first caller." | It updates to the lookup class immediately prior to the module change; it does not store full history. | Track each hop via `lookupClass`/`previousLookupClass`. |
| "Changing classes within the same module also updates previous." | Same-module `in` **keeps** the old previous. | Apply same-module vs. cross-module rules. |
| "Having previous grants private access to the previous class." | Previous only constrains cross-module public checks; it does not transfer private capability. | Inspect `lookupModes` and accessibility. |
| "`Lookup.in` into M1 grants all privileges as if calling `lookup()` in M1." | `in` does not elevate privileges and drops MODULE across modules. | Only request valid privileges via `privateLookupIn`. |
| "`PRIVATE` alone allows `privateLookupIn`." | The API requires both `PRIVATE` and `MODULE`. | Check both bits and module readability/opens. |
| "`exports` is enough for private methods." | Exports support public APIs; deep reflection requires opens. | Use qualified `opens p to m.origin` when validly needed. |
| "A lookup teleported to a third module keeps PUBLIC as before." | Three distinct modules in `in` strip all privileges. | Use the prior lookup to find accessible public members; avoid unnecessary teleports. |
| "Cannot find a public method in M2 if the lookup went M0→M1." | Two-module `PUBLIC` can access M2 if **both M0 and M1 read M2** and the package is exported appropriately. | Distinguish `findStatic(M2Class)` from `in(M2Class)`. |
| "`publicLookup` must also record previous when moved." | `UNCONDITIONAL` is an exception; previous is null. | Check the `UNCONDITIONAL` mode. |
| "`previousLookupClass()==null` means a full-privilege lookup." | Null does not determine modes. | Always check `lookupModes()` and the JPMS graph. |
| "`Class.forName` loaded the class so private lookup will succeed." | Class loading differs from method handle access checks. | Check `reads`, `opens`, `PRIVATE`, and `MODULE`. |
| "Catch `InaccessibleObjectException` when `privateLookupIn` fails." | This method declares `IllegalAccessException` for access failures. | Catch/assert the exact exception per the Javadoc. |
| "Use `dropLookupMode` then `in` to restore privileges." | Lookup modes do not automatically re-elevate. | Only a source lookup with adequate privileges can grant new capability. |
| "Sharing a full-privilege lookup with a plugin is harmless." | Lookup is a capability that can create handles to private members. | Hand out a least-privilege lookup; consider `publicLookup` or dropping modes. |
| "Previously created handles are revoked when creating a weaker lookup." | Creating a new lookup does not revoke privileges of existing method handles. | Control creation/sharing of handles and privileges up front. |

## 17. Safety when building libraries and frameworks

### 17.1. Lookup is a capability that must be protected

A `MethodHandles.Lookup` created in a privileged class can produce handles to non-public members. Passing that lookup to code outside the module can grant stronger privileges than you intended.

**Recommendations:**

1. Do not expose a full-privilege lookup in a public API when only public lookup is needed.
2. When only public exported members are needed, try `MethodHandles.publicLookup()`.
3. If internal access is needed, supply only pre-created method handles for specific methods instead of handing out a lookup that can look up other members.
4. Use `Lookup.dropLookupMode(int)` when you need to restrict a lookup before sharing, understanding that dropping one mode may drop additional dependent modes; verify `lookupModes` afterward.
5. Use qualified `opens` for truly trusted framework modules rather than opening all packages unconditionally.
6. Maintain module boundaries and test denied access, not only the success path.

**One caveat:** `MethodHandles.publicLookup()` with `UNCONDITIONAL` has its own public access policy. If a framework needs the strict constraint "both origin and target read the other module," do not blindly replace every lookup with `publicLookup` without checking security requirements.

### 17.2. How to share a method handle safely?

Given a created handle:

```java
MethodHandle handle = lookup.findStatic(
        Service.class, "run", MethodType.methodType(void.class));
```

This is an **illustrative snippet**; `Service` must exist and the method must be public/accessible per the lookup. Once a handle is created, Java does not re-check caller privileges on each `handle.invokeExact()` call as core reflection does per invocation. Therefore **handing out a handle** also hands out the capability to call that method; enforce sharing policies accordingly.

### 17.3. Do not use `--add-opens` indiscriminately to "make it run"

If you encounter `IllegalAccessException` from `privateLookupIn`, check:

- Is there a `requires` or equivalent readability edge?
- Does the target package have `opens` to the caller module?
- Does the caller lookup have both `PRIVATE` and `MODULE`?
- Is target a valid class?
- Did the lookup previously teleport across another module and lose `MODULE`?

Adding `--add-opens module/package=some.module` at the launcher can be useful in environments needing flexible configuration, yet it **does not** restore a lost `MODULE` bit on the current lookup. If privileges are missing due to teleportation, inspect **where the lookup was originally created** and its path, rather than using a flag as an uncontrolled privilege escalation.

## 18. Diagnostic checklist when lookup fails

1. **Record class:** `lookup.lookupClass().getName()`.
2. **Record previous:** Is `lookup.previousLookupClass()` `null`? If not, get its class/module.
3. **Check modes:** `PUBLIC`, `PRIVATE`, `MODULE`, `UNCONDITIONAL`; do not guess from variable names.
4. **Check module graph:** Does the source module read the target module? Are `exports` scoped properly?
5. **Check `opens`:** For deep reflection, is the target package opened to the caller module?
6. **Check teleport count:** Did you just go M0→M1 and then M1→M2, setting modes to `0`?
7. **Check operation kind:** Do you actually need `in(T.class)` or just `findStatic/findVirtual` on the current lookup?
8. **Check method signature:** Does `MethodType` have the right return/argument types? Avoid confusing `NoSuchMethodException` with an access error.
9. **Check module path/runtime image:** Is the target class resolved in the layer and accessible to the classloader?
10. **Check failure handling:** Catch `IllegalAccessException` from the lookup; do not mask the cause with an empty `catch (Exception)`.
11. **Check security:** Have you accidentally passed a full lookup or overly broad opens to a plugin?
12. **Check tests:** Write success/failure tests with real modules, not just running in an IDE's unnamed module.

### 18.1. Distinguishing common errors

| Error | Typical cause |
| --- | --- |
| `IllegalAccessException` on `Lookup.findStatic` | Class/member is inaccessible to the lookup or modes were reduced. |
| `NoSuchMethodException` | Name, static/virtual kind, or `MethodType` is wrong; do not jump to blaming modules. |
| `IllegalAccessException` from `privateLookupIn` | Missing `PRIVATE/MODULE`, readability, or opens, or privileges not satisfied. |
| `IllegalArgumentException` from `Lookup.in` | Target is primitive, void, or an array class per Javadoc. |
| `NullPointerException` from `Lookup.in` | Target class argument is `null`. |
| `WrongMethodTypeException` when invoking handle | Invocation type does not match handle signature; this is the **invocation** phase, not privilege creation. |
| `ClassNotFoundException` on `Lookup.findClass` | Class not found by lookup's classloader, or target requires an unavailable module. |
| `LinkageError` | Linkage/binary compatibility issue or dependency problem during linking/classloading. |

## 19. Exercises and answers

### Exercise 1 — Creating a new lookup

```java
Lookup l = MethodHandles.lookup();
System.out.println(l.previousLookupClass() == null);
```

**Answer:** `true`. An original lookup created by `MethodHandles.lookup()` has no previous lookup class.

### Exercise 2 — Two classes in the same module

`C` and `D` are in module M0. `l = MethodHandles.lookup()` is created in C, then `l2 = l.in(D.class)`. What is `l2.previousLookupClass()`?

**Answer:** `null`. `in` within the same module keeps the old previous; the original lookup has a null previous.

### Exercise 3 — Teleporting to a second module

`C∈M0`, `D∈M1`; `l` is created in C and D is accessible. `l2 = l.in(D.class)`. Two key properties?

**Answer:** `l2.lookupClass() == D.class` and `l2.previousLookupClass() == C.class`. `MODULE` is lost; public access may remain depending on access checks.

### Exercise 4 — Changing class in the second module

`l2` from exercise 3 moves to `D2` also in M1. Does previous become `D.class` or stay `C.class`?

**Answer:** Still `C.class`, because no module change occurred during step D→D2.

### Exercise 5 — To a third module

`l3 = l2.in(E.class)`, `E∈M2` distinct from M0/M1. What is l3's previous? What about its modes?

**Answer:** `l3.previousLookupClass() == D.class`; `l3.lookupModes()==0` under the 3-module teleport rule. Previous does not vanish just because modes dropped to 0.

### Exercise 6 — Public lookup

Is `MethodHandles.publicLookup().in(D.class).previousLookupClass()` equal to D?

**Answer:** No. For a lookup retaining `UNCONDITIONAL`, previous is `null`.

### Exercise 7 — PRIVATE without MODULE

A `Lookup` has `PRIVATE` but not `MODULE`. Can you call `privateLookupIn(T.class, lookup)`?

**Answer:** No. The API requires **both** modes. Without `MODULE`, a new private lookup cannot be granted this way.

### Exercise 8 — Exports and opens

Module M1 has `exports target.api` but not `opens target.api to M0`. Caller lookup in M0 has `PRIVATE + MODULE` and M0 reads M1. Will `privateLookupIn(Target.class, caller)` succeed?

**Answer:** No. Cross-module deep reflection requires the package to be **opens** to the caller module, not merely exported.

### Exercise 9 — Finding public in a third module

`l2` is in M1 with previous in M0. Both M0/M1 read M2, and public class E is in an M2 package exported to both. Can `l2.findStatic(E.class,...)` succeed? What about `l2.in(E.class)`?

**Answer:** Finding the public method can succeed if the member/signature is accessible. `in(E.class)` is a new teleport into the third module, causing modes to become 0.

### Exercise 10 — Returning to the old module

From M0→M1, then `lookup.in(C2.class)` with C2 in M0. Does it restore the initial full privilege?

**Answer:** No. A lookup that lost privileges when teleporting cannot self-elevate back via `in`. Previous now records the old lookup class in M1; partial public access may remain if appropriate conditions hold.

### Exercise 11 — Comparison with call stack

Is `previousLookupClass()` the class calling the current method or the previous stack frame?

**Answer:** No. It is `Lookup` metadata about a cross-module teleport, not a runtime call stack.

### Exercise 12 — Already-created method handle

If you create a private handle using a valid lookup, and then create a weaker lookup using `dropLookupMode`, does the old handle lose its ability to call the private method?

**Answer:** There is no such handle "revocation" mechanism. A created handle is a capability checked at lookup/creation time; handle-sharing policies must be controlled separately.

## 20. Current official sources

1. [Java SE 25 — `MethodHandles.Lookup`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): section **Cross-module lookups**, `lookupClass()`, `previousLookupClass()`, `lookupModes()`, `in(Class<?>)`, and access checking.
2. [Java SE 17 — `MethodHandles.Lookup.previousLookupClass()`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html#previousLookupClass()): records the previous lookup class in another module or `null`, API **Since 14**.
3. [Java SE 25 — `MethodHandles.privateLookupIn`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.html#privateLookupIn(java.lang.Class,java.lang.invoke.MethodHandles.Lookup)): `PRIVATE + MODULE` requirement, readability/opens, previous, and loss of `MODULE` when cross-module.
4. [Java SE 17 — `MethodHandles`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandles.html): API compatible with the `--release 17` commands in the examples.
5. [Java Language Specification SE 25 — `7.7 Module Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.7): `requires`, `exports`, `opens`, and module descriptor structure.
6. [Java Platform Module System — `Module` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Module.html): `canRead`, `isExported`, `isOpen` for diagnosing the module graph.
7. [Java SE 25 — `MethodHandle`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandle.html): `invokeExact()` and method handle invocation behavior after lookup access checks.
8. [Java SE 25 — `MethodType`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodType.html): method signatures when calling `findStatic` and `findVirtual`.
9. [Java SE 25 — `Lookup.dropLookupMode`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html#dropLookupMode(int)): restricting lookup privileges without increasing them.
10. [Java SE 25 — `ModuleLayer`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ModuleLayer.html): module layers, boot layer, and module graphs for runtime/plugin systems.

**Final summary:** `previousLookupClass()` is normally **`null` on an original lookup**, **remains unchanged when `in` switches classes within the same module**, and **records the old lookup class when crossing to another module**. Crossing modules via `Lookup.in` drops `MODULE`; moving to a third module when a previous class exists in another module drops all modes. `privateLookupIn` permits cross-module private access **only when** the caller has `PRIVATE+MODULE`, reads the target module, and the target package is opened appropriately; the result also loses `MODULE`. In all cases, **inspect `lookupModes`, module readability, and exports/opens**, rather than treating `previousLookupClass` as a sole measure of privilege.