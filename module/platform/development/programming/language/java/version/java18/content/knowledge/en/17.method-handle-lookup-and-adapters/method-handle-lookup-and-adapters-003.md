# Lookup.in() and dropLookupMode(): Narrowing the Context or Access Privileges

> **Chapter:** Lookup and Adapters  
> **Module:** `JAVA_VERSION_JAVA18` — learning the `java.lang.invoke` contract supported on JDK 18 and modern JDK versions. This lesson focuses on restricting permissions when creating a `MethodHandle`, while relating it to reflection's access-checking mechanism.

## Learning Objectives

After this lesson, you will be able to:

1. Describe `MethodHandles.Lookup` as a **lookup context carrying specific access privileges**, rather than just a tool for finding methods by name.
2. Distinguish `lookup.in(Target.class)` — **changing the class used as the lookup context** — from `lookup.dropLookupMode(mode)` — **keeping the lookup class while lowering privileges**.
3. Explain why moving to a class in the same package, a different package, or a different module can drop different privileges.
4. Predict the cascading privilege losses when dropping `PRIVATE`, `PACKAGE`, `MODULE`, or `PUBLIC`.
5. Verify behavior using `lookupClass()`, `lookupModes()`, and `findStatic()` calls that either succeed or throw `IllegalAccessException`.
6. Distinguish **narrowing a lookup** from **revoking an already-created MethodHandle**, and know when `privateLookupIn()` is required.

## 1. A Lookup Carries the Privileges of the Context That Created It

`MethodHandles.Lookup` is used to obtain a `MethodHandle` or `VarHandle` for a method, constructor, or field. When creating a handle, `Lookup` checks access permissions based on the **lookup class**, **access modes**, and JDK module rules.

For example:

```java
MethodHandles.Lookup lookup = MethodHandles.lookup();
MethodHandle handle = lookup.findStatic(
        Example.class,
        "message",
        MethodType.methodType(String.class));
```

`MethodHandles.lookup()` returns a lookup bound to the class calling this method. When called from within `Example`, the lookup has `Example`'s privileges under the API rules and can access `private` members of that class itself. If a `Lookup` is obtained from `publicLookup()`, its privilege scope is smaller and targets accessible public members.

Key observation methods:

| API | Meaning |
| --- | --- |
| `lookup.lookupClass()` | Class currently used as the access-check context |
| `lookup.lookupModes()` | Bitmask representing the kinds of privileges the lookup currently holds |
| `lookup.previousLookupClass()` | Previous lookup class, additionally used when the lookup context has crossed a module boundary |
| `lookup.hasFullPrivilegeAccess()` | Indicates whether the lookup holds both `PRIVATE` and `MODULE` privileges as defined by the API |
| `lookup.findStatic()` / `lookup.findVirtual()` | Searches and checks permissions to create a handle; may throw `NoSuchMethodException` or `IllegalAccessException` |

`lookupModes()` is a bitmask, typically tested with `(modes & Lookup.PRIVATE) != 0`. Notable bits include `PUBLIC`, `PRIVATE`, `PROTECTED`, `PACKAGE`, `MODULE`, `ORIGINAL`, and `UNCONDITIONAL`.

**Do not interpret the `PUBLIC` bit as a license to access every `public` class in every module.** Module readability, package `exports`, the lookup class, and potentially the previous lookup class still participate in access checks.

## 2. Lookup.in(): Changing the Class Used as the Lookup Context

API form:

```java
MethodHandles.Lookup relocated = original.in(Target.class);
```

`in(Target.class)` creates a lookup whose `lookupClass()` is `Target.class`. However, **the result is never stronger than the original lookup**. Several privileges may be dropped when moving to the new class:

- Moving to **another class** drops `ORIGINAL`.
- Moving to **another nest** does not retain `PRIVATE` from the old lookup alone. Two separate top-level classes in the same package normally belong to different nests.
- Moving to **another package** drops `PACKAGE` and the ability to rely on package relationship for `protected` access. The rules may also strip additional related access modes.
- Moving to **another module** drops `MODULE`. `public` lookups also remain subject to cross-module restrictions.
- If the target class is **inaccessible** from the original lookup, the new lookup may lose **all** access modes, including `PUBLIC`.
- When a lookup has already crossed a module boundary and then moves to a third module, `previousLookupClass()` constraints may strip all remaining privileges.

These rules explain why `in()` is not a way to "borrow the target class's privileges" to read its `private` methods. For a lookup created with `MethodHandles.lookup()`, changing the lookup class generally narrows privileges.

### Example: Same Package, Different Nest

Suppose `Owner` and `Peer` are two separate top-level classes in package `demo`. `Owner` has a full lookup on itself:

```java
MethodHandles.Lookup ownerLookup = MethodHandles.lookup();
MethodHandles.Lookup peerLookup = ownerLookup.in(Peer.class);
```

`peerLookup.lookupClass()` is `Peer.class`. If both classes are in the same package and module yet in **different nests**, the new lookup can still access package-private members within permitted scope, while `PRIVATE` access on the target class is not automatically granted. The hands-on exercise in section 4 observes this exact behavior.

**Note on nestmates:** Classes that actually belong to the **same nest** have different private access relationships than two independent top-level classes. Therefore, do not state as a rule that "changing classes always drops PRIVATE"; the exact condition depends on nest/package membership under the API contract.

## 3. dropLookupMode(): Keeping the Lookup Class While Lowering Privileges

API form:

```java
MethodHandles.Lookup restricted =
        original.dropLookupMode(MethodHandles.Lookup.PRIVATE);
```

Unlike `in()`, this method **does not change `lookupClass()`**. It returns a lookup with fewer privileges, following the API's rules for dropping access modes.

Common pitfall: `dropLookupMode()` **does not simply clear one single bit**. On an ordinary lookup not created by `publicLookup()`, `PROTECTED` and `ORIGINAL` are always excluded from the result; dropping other modes also triggers cascading effects.

| Call on an Initial Full Lookup | Key Remaining Privileges in Result | Notable Privileges Dropped |
| --- | --- | --- |
| `dropLookupMode(PROTECTED)` | `PRIVATE`, `PACKAGE`, `MODULE`, `PUBLIC` | `PROTECTED`, `ORIGINAL` |
| `dropLookupMode(PRIVATE)` | `PACKAGE`, `MODULE`, `PUBLIC` | `PRIVATE`, `PROTECTED`, `ORIGINAL` |
| `dropLookupMode(PACKAGE)` | `MODULE`, `PUBLIC` | `PACKAGE`, `PRIVATE`, `PROTECTED`, `ORIGINAL` |
| `dropLookupMode(MODULE)` | `PUBLIC` | `MODULE`, `PACKAGE`, `PRIVATE`, `PROTECTED`, `ORIGINAL` |
| `dropLookupMode(PUBLIC)` | No access modes remaining | All access privileges |

The table assumes the original lookup initially has full relevant privileges in the calling context. If the initial lookup was already restricted, the result **cannot have more privileges** than shown in this table. For a lookup carrying the `UNCONDITIONAL` mode created by `publicLookup()`, a specific rule applies: dropping `UNCONDITIONAL` leaves that lookup with no access privileges.

Example starting from a full-privilege lookup:

```java
MethodHandles.Lookup original = MethodHandles.lookup();

MethodHandles.Lookup noPrivate =
        original.dropLookupMode(MethodHandles.Lookup.PRIVATE);

MethodHandles.Lookup publicOnly =
        original.dropLookupMode(MethodHandles.Lookup.MODULE);

System.out.println(noPrivate.lookupClass() == original.lookupClass()); // true
System.out.println(publicOnly.lookupClass() == original.lookupClass()); // true
```

`noPrivate` cannot be used to look up private methods of the original class, even though `lookupClass()` is unchanged. `publicOnly` also loses package-private access; it can still look up valid public methods under access rules.

### Decision Flow Diagram

```mermaid
flowchart TD
    A["Have an original Lookup"] --> B{"What needs to change?"}
    B -->|"Class used as context"| C["lookup.in(Target.class)"]
    B -->|"Keep class, reduce privileges"| D["lookup.dropLookupMode(mode)"]
    C --> E["lookupClass may change; privileges stay the same or decrease"]
    D --> F["lookupClass stays the same; privileges drop via cascade rules"]
    E --> G["Check lookupModes and actual find calls"]
    F --> G
```

## 4. Full Hands-On Example: Measuring Privileges Before and After Narrowing

The example below uses **two top-level classes in the same package but different nests**. `LookupScopeDemo` creates a full lookup on itself. `Peer` sits in the same `demo` package and is not nested inside `LookupScopeDemo`, so it is not a nestmate.

Create a file `src/demo/LookupScopeDemo.java`:

```java
package demo;

import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodHandles.Lookup;
import java.lang.invoke.MethodType;

public final class LookupScopeDemo {
    private static String secret() {
        return "owner-private";
    }

    static String packageMessage() {
        return "owner-package";
    }

    public static String publicMessage() {
        return "owner-public";
    }

    private static void printModes(String label, Lookup lookup) {
        int modes = lookup.lookupModes();
        System.out.printf(
                "%s: class=%s PRIVATE=%s PACKAGE=%s MODULE=%s%n",
                label,
                lookup.lookupClass().getSimpleName(),
                (modes & Lookup.PRIVATE) != 0,
                (modes & Lookup.PACKAGE) != 0,
                (modes & Lookup.MODULE) != 0);
    }

    private static void tryFind(
            String label, Lookup lookup, Class<?> owner, String name)
            throws Throwable {
        try {
            MethodHandle method = lookup.findStatic(
                    owner, name, MethodType.methodType(String.class));
            System.out.println(label + "=" + (String) method.invokeExact());
        } catch (IllegalAccessException e) {
            System.out.println(label + "=DENIED");
        } catch (NoSuchMethodException e) {
            System.out.println(label + "=MISSING");
        }
    }

    public static void main(String[] args) throws Throwable {
        Lookup original = MethodHandles.lookup();

        // in(): switches lookup class to another top-level class in the same package.
        Lookup inPeer = original.in(Peer.class);

        // dropLookupMode(): remains a lookup on LookupScopeDemo.
        Lookup noPrivate = original.dropLookupMode(Lookup.PRIVATE);
        Lookup publicOnly = original.dropLookupMode(Lookup.MODULE);
        Lookup noAccess = original.dropLookupMode(Lookup.PUBLIC);

        printModes("original", original);
        printModes("inPeer", inPeer);
        printModes("noPrivate", noPrivate);
        printModes("publicOnly", publicOnly);
        printModes("noAccess", noAccess);

        tryFind("original.secret",
                original, LookupScopeDemo.class, "secret");

        tryFind("inPeer.package",
                inPeer, Peer.class, "packageMessage");
        tryFind("inPeer.secret",
                inPeer, Peer.class, "secret");

        tryFind("noPrivate.secret",
                noPrivate, LookupScopeDemo.class, "secret");
        tryFind("noPrivate.package",
                noPrivate, LookupScopeDemo.class, "packageMessage");

        tryFind("publicOnly.package",
                publicOnly, LookupScopeDemo.class, "packageMessage");
        tryFind("publicOnly.public",
                publicOnly, LookupScopeDemo.class, "publicMessage");
        tryFind("noAccess.public",
                noAccess, LookupScopeDemo.class, "publicMessage");

        // PRIVATE cannot be regained just by moving the lookup class back.
        Lookup returned = inPeer.in(LookupScopeDemo.class);
        tryFind("returned.secret",
                returned, LookupScopeDemo.class, "secret");

        // Unlike in(): requires private lookup with explicit permission check.
        Lookup privatePeer = MethodHandles.privateLookupIn(Peer.class, original);
        tryFind("privateLookupIn.secret",
                privatePeer, Peer.class, "secret");

        // Narrowing a lookup does not revoke a previously created MethodHandle.
        MethodHandle existing = original.findStatic(
                LookupScopeDemo.class, "secret",
                MethodType.methodType(String.class));
        Lookup reducedLater = original.dropLookupMode(Lookup.PRIVATE);
        System.out.println("existingHandle=" + (String) existing.invokeExact());
        System.out.println("reduced.privateMode=" +
                ((reducedLater.lookupModes() & Lookup.PRIVATE) != 0));
    }
}

// Second top-level class, same package but not in the same nest as Demo.
final class Peer {
    private static String secret() {
        return "peer-private";
    }

    static String packageMessage() {
        return "peer-package";
    }
}
```

From the directory containing `src`, run on JDK 18 or later:

```sh
javac -encoding UTF-8 -d out src/demo/LookupScopeDemo.java
java -cp out demo.LookupScopeDemo
```

Expected output on a standard classpath run (both classes belong to the same unnamed module):

```text
original: class=LookupScopeDemo PRIVATE=true PACKAGE=true MODULE=true
inPeer: class=Peer PRIVATE=false PACKAGE=true MODULE=true
noPrivate: class=LookupScopeDemo PRIVATE=false PACKAGE=true MODULE=true
publicOnly: class=LookupScopeDemo PRIVATE=false PACKAGE=false MODULE=false
noAccess: class=LookupScopeDemo PRIVATE=false PACKAGE=false MODULE=false
original.secret=owner-private
inPeer.package=peer-package
inPeer.secret=DENIED
noPrivate.secret=DENIED
noPrivate.package=owner-package
publicOnly.package=DENIED
publicOnly.public=owner-public
noAccess.public=DENIED
returned.secret=DENIED
privateLookupIn.secret=peer-private
existingHandle=owner-private
reduced.privateMode=false
```

### Why These Results Make Sense

**A. `inPeer` loses `PRIVATE` but keeps `PACKAGE`.** `LookupScopeDemo` and `Peer` are in the same package and module, yet in two separate nests. Thus `in(Peer.class)` can create a lookup on `Peer` sufficient to find `Peer.packageMessage()`, while not automatically granting permission to find `Peer.secret()`.

**B. `noPrivate` keeps the old lookup class.** It can still find `LookupScopeDemo`'s `packageMessage()`, but cannot find `secret()` because `PRIVATE` was dropped.

**C. `publicOnly` has lost both `PACKAGE` and `MODULE`.** It can still look up `publicMessage()` on an accessible `public` class, but cannot find package-private members. Dropping `MODULE` cascades to strip related modes.

**D. `noAccess` cannot create a handle even for a public method.** Dropping `PUBLIC` on a standard lookup leaves the result with no access modes.

**E. `returned` does not regain old privileges.** Calling `inPeer.in(LookupScopeDemo.class)` moves the context back to the original class, yet does not restore the `PRIVATE` privilege lost upon crossing to another nest.

**F. `privateLookupIn()` is a conditional mechanism distinct from `in()`.** Because the original lookup in the example has full privileges and both classes are in the same module, `privateLookupIn(Peer.class, original)` can create a lookup with private access on `Peer`. Across named modules, caller privilege conditions and appropriate target package opening must be satisfied. `in()` cannot be used to achieve that automatically.

**G. `existing` still works after creating a downgraded lookup.** Narrowing a `Lookup` restricts only **future handle creations through the new lookup**. It does not invalidate handles already created with a stronger lookup, nor does it mutate the original lookup.

## 5. Privileges Decrease, With No Operation to "Upgrade Back"

Both APIs produce results under rules that only preserve or drop privileges:

```java
Lookup original = MethodHandles.lookup();

Lookup a = original.dropLookupMode(Lookup.PRIVATE);
Lookup b = a.in(SomeOtherClass.class);
```

Moving from `a` to `b` will never restore the dropped `PRIVATE` mode. Moving `lookupClass()` back to the original class does not increase privileges either.

Conversely, `original` remains the old object with its initial privileges. If an application wants to supply a restricted lookup to a library or plugin, pass **only the narrowed lookup** and avoid leaking `original` or sensitive handles created from it. `dropLookupMode()` is not a full security sandbox for plugin code: it restricts the lookup capability provided by that object, while the plugin can still use other APIs within its runtime privileges.

### A Note on MethodHandle Adapters

Adapters such as `asType()`, `bindTo()`, or `filterArguments()` transform an **already-existing handle**. They do not use `Lookup` to re-request method-lookup privileges on every invocation. Therefore:

- `dropLookupMode()` affects **subsequent `findStatic()`, `findVirtual()`, or similar lookup calls made through the restricted lookup**.
- It does not revoke the capability of a `MethodHandle` already created successfully from a sufficiently privileged lookup.
- Adapters alter how arguments or call types are accepted under the API contract, yet never turn an under-privileged lookup into one with private access.

This point is critical in framework design: permission to look up a member is decided when the handle is created, after which the handle can be cached and passed to other components.

## 6. Module Boundaries and previousLookupClass()

In named modules, `Lookup.in()` is also governed by which module **reads** which module and which packages are exported with `exports`.

Suppose the initial lookup belongs to `app.module`, while `Target` belongs to `library.module`. When transferring:

```java
Lookup fromApp = MethodHandles.lookup();
Lookup fromLibrary = fromApp.in(Target.class);
```

The JDK records that the context crossed a module boundary and drops `MODULE`. In some cases the new lookup has a non-null `previousLookupClass()` to check the relationship between the prior and current contexts. Even if `PUBLIC` remains present, it still must satisfy module readability and package export checks; you cannot simply look at the `PUBLIC` bit and conclude access is allowed.

Moving onward to a **third module** can strip all access modes. If the target class is inaccessible from the original lookup right away, `in()` can also return a lookup with no privileges. This is a major difference from thinking that calling `in(Target.class)` suffices to find every public method on `Target`.

For deep access to `private` members in another module, `MethodHandles.privateLookupIn()` has separate rules, including the caller lookup's privileges and `opens` from the target module. `exports` does not substitute for `opens` when private access across a module boundary is requested.

## 7. Distinguishing Errors by Phase

| Situation | Phase | What to Observe |
| --- | --- | --- |
| Calling `in(null)` | Context change | `NullPointerException` |
| Calling `in(int.class)` or `in(String[].class)` | Context change | `IllegalArgumentException` because the target is not a valid class/interface |
| Target class is inaccessible from initial lookup | Creating lookup via `in()` | May produce a lookup with **0 access modes**; do not assume full lookup |
| Calling `dropLookupMode(invalid_value)` | Dropping mode | `IllegalArgumentException` |
| Lookup with wrong name or `MethodType` | `findStatic()` / `findVirtual()` | `NoSuchMethodException` |
| Member exists, but new lookup lacks privileges | `find*()` | `IllegalAccessException` |
| Handle exists, but `invokeExact()` signature is wrong | Invocation | `WrongMethodTypeException`; call-site type error, not a lookup privilege error |
| Handle exists and target method throws an exception | Invocation | Target method's exception is propagated per the `MethodHandle` contract |

**Key distinction:** `dropLookupMode()` and `in()` do not execute business methods themselves. Missing permissions are typically caught **when the lookup runs `find*()` to create a handle**, whereas `invokeExact()` signature errors appear only when invoking an existing handle.

When diagnosing issues, print `lookupClass()`, `lookupModes()`, and (if cross-module) `previousLookupClass()`, then verify the actual `findStatic()` or `findVirtual()` call. Do not inspect the bitmask alone while ignoring module/package visibility.

## 8. Practical Scenario: Granting a Restricted Lookup to an Extension

Suppose a framework has a `Registry` class containing both `private` methods managing secret keys and `public` methods intended for plugins. The framework needs to let an extension create handles to permitted public methods.

A clear option is to provide a downgraded lookup:

```java
Lookup full = MethodHandles.lookup();
Lookup forPlugin = full.dropLookupMode(Lookup.MODULE);
```

`forPlugin` shares the same `lookupClass()` as `full` yet retains only `PUBLIC` access in the standard full-lookup case. The plugin can use it to look up eligible public members, but cannot use that same lookup to find private or package-private members.

If the plugin only needs a handle to **one specific method**, an even clearer least-privilege design is for the framework to **create the permitted handle itself and pass that handle**. That limits the API surface exposed to the plugin. In both cases, be careful not to leak the full lookup or sensitive handles to plugins.

The goal here is to **control the capability the framework intentionally shares**, not to build a comprehensive security isolation sandbox for untrusted code. Providing a downgraded lookup only governs lookup capabilities through that object.

## 9. Self-Check Questions

**Question 1.** What does `original.in(Peer.class)` change, and does it automatically grant `Peer`'s `private` access?

> It changes `lookupClass()` to `Peer.class`; the new lookup's privileges are never stronger than the original lookup's. If `Peer` is in a different nest, `PRIVATE` is lost, so private members of `Peer` cannot automatically be accessed.

**Question 2.** Does `original.dropLookupMode(Lookup.MODULE)` necessarily drop only the single `MODULE` bit?

> No. On a regular lookup, it also drops `PACKAGE`, `PRIVATE`, `PROTECTED`, and `ORIGINAL`. Starting from a full lookup, mainly `PUBLIC` remains.

**Question 3.** Does `dropLookupMode(Lookup.PRIVATE)` change `lookupClass()`?

> No. It lowers privileges on the same lookup class. By contrast, `in(Target.class)` changes the class used as the lookup context.

**Question 4.** After `in(Peer.class)` drops private access, does calling `in(Original.class)` restore the previous privileges?

> No. `in()` never restores lost privileges. Obtaining a new private lookup must go through `privateLookupIn()` when access conditions are met.

**Question 5.** Why is `existingHandle` still callable after creating `restricted = original.dropLookupMode(PRIVATE)`?

> Because `restricted` is a new, limited lookup. This call does not alter the already-created handle, nor does it modify `original`. Permissions for a valid handle were verified when the handle was created.

**Question 6.** Can a lookup holding only `PUBLIC` always find public members in every named module?

> No. It must still satisfy module readability, package exports, and—for a lookup that crossed modules—possibly the previous lookup class check.

**Question 7.** `findStatic()` throws `IllegalAccessException` after lowering privileges; should you fix `invokeExact()`?

> No. The error occurred at **the handle-creation step** due to insufficient privileges. `invokeExact()` was never reached; inspect the lookup context, privileges, and module/package visibility.

## API Reference on Modern JDKs

- [Java SE 25 — `MethodHandles.Lookup.in(Class)`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html#in(java.lang.Class)): changing the lookup class and privilege-reduction rules when shifting contexts.
- [Java SE 25 — `MethodHandles.Lookup.dropLookupMode(int)`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html#dropLookupMode(int)): dropping an access mode and the cascading privileges dropped alongside it.
- [Java SE 25 — `MethodHandles.Lookup`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): `lookupModes()`, `lookupClass()`, `previousLookupClass()`, and cross-module access rules.
- [Java SE 25 — `MethodHandles.privateLookupIn()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.html#privateLookupIn(java.lang.Class,java.lang.invoke.MethodHandles.Lookup)): mechanism for requesting a private lookup when conditions are satisfied.
- [Java SE 25 — `MethodHandle`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandle.html): validly created handles and adapters such as `bindTo()` or `asType()`.

**Key Takeaways:** `Lookup.in()` **changes the context class** and can lose privileges when moving across nests, packages, or modules; `dropLookupMode()` **keeps the context class while lowering privileges**, potentially dropping multiple modes via cascade rules. Neither restores lost privileges, and neither revokes `MethodHandle` instances already created successfully.
