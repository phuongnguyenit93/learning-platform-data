# Limiting Sharing of Privileged Lookups in Java

In Java, `java.lang.invoke.MethodHandles.Lookup` is a **capability object**: it determines what permissions a piece of code has to create a `MethodHandle`, a `VarHandle`, or define a class. A `Lookup` obtained from `MethodHandles.lookup()` inside trusted code can carry access to **`private` members, nestmate relationships, packages, and modules** of the class that created it. If you hand that exact object to a plugin, callback, or framework without the same trust level, the recipient can exercise **the privileges of the class that created the lookup**, not merely its own privileges.

This topic is especially important in **Java 15 and modern Java versions**, where `Lookup.defineHiddenClass(...)` (Java 15) allows defining hidden classes with the `NESTMATE` option. The safe rule is to **grant only the exact privileges needed**: prefer interfaces, controlled APIs, or a `MethodHandle` for one specific operation; share a privileged `Lookup` only with genuinely trusted code.

## 1. A Lookup is an access capability, not merely a method-finder utility

Example in a trusted class:

```java
import java.lang.invoke.MethodHandles;

MethodHandles.Lookup ownerLookup = MethodHandles.lookup();
```

The `MethodHandles.lookup()` call is **caller-sensitive**: the JVM identifies the actual calling class and creates a `Lookup` object carrying that class's permission context. The object retains a **lookup class** and **lookup modes**, rather than changing privileges whenever it is passed to another caller.

Through a `Lookup`, code can request:

- `findStatic(...)`, `findVirtual(...)`, `findConstructor(...)`, `findGetter(...)`, `findSetter(...)`: create method/field handles with access checking.
- `unreflect(...)` and its variants: convert a suitable reflection object into a handle, still subject to applicable permission rules.
- `defineClass(byte[])`: define a named class in the appropriate package if the lookup has the required privileges.
- `defineHiddenClass(byte[], boolean, ...)`: define a hidden class when the lookup has **full privilege access** and the bytecode meets the requirements.
- `privateLookupIn(Target.class, callerLookup)`: static API on `MethodHandles` to request another lookup able to access `Target`'s private members, subject to privilege and module checks.

**Method handle access checks occur when creating the handle**, not on every `invokeExact(...)` call. Therefore, a `MethodHandle` created to invoke a private method is itself a capability. Giving that handle to another party intentionally grants **permission to invoke that exact method**; giving the entire `Lookup` can grant permission to **look up many other methods and fields on its own**.

## 2. Privilege levels and how to inspect them

A `Lookup` holds a bitmask of permission flags (*lookup modes*) inspectable via `lookupModes()`. Modern JDKs include modes such as:

| Mode | Scope of meaning |
| --- | --- |
| `PUBLIC` | Access to public members according to the lookup and module context |
| `PACKAGE` | Package-level access where the lookup is valid |
| `PRIVATE` | Private access appropriate to the class/nest and access rules |
| `PROTECTED` | Protected access under JVM rules, with receiver/subclass constraints |
| `MODULE` | Holds the lookup class's module context when performing certain module checks |
| `UNCONDITIONAL` | Mode characteristic of `publicLookup()`, used for public access in unconditionally exported packages |
| `ORIGINAL` | Marks a lookup obtained directly from a `MethodHandles.lookup()` call in modern JDKs; relevant to certain caller-sensitive APIs |

Modes are not a "password" to add or subtract arbitrarily. Actual access also depends on **the lookup class, nest relationships, class loader, module, `exports`/`opens`, and the target member**.

Two very useful inspection APIs:

```java
MethodHandles.Lookup lookup = MethodHandles.lookup();
boolean full = lookup.hasFullPrivilegeAccess();
int modes = lookup.lookupModes();
```

`hasFullPrivilegeAccess()` checks whether the lookup has both **`PRIVATE` and `MODULE`**. Returning `true` does not mean the lookup can bypass every module or access every private member across the entire JVM. It only means the lookup holds full privileges **within the context of the class that created it**, and APIs still enforce additional checks.

Do not write security logic based on **a specific integer mode mask** because flags and their representations can change across JDK releases. In code deciding how to share capabilities, design narrow capabilities first, and use `hasFullPrivilegeAccess()` and `lookupModes()` for verification or diagnostics where appropriate.

## 3. Why sharing the original lookup can be dangerous

Suppose a class contains private information or behavior:

```java
public class AccountCore {
    private static String internalToken() {
        return "private-value";
    }

    public static MethodHandles.Lookup privilegedLookup() {
        return MethodHandles.lookup(); // DO NOT hand out indiscriminately to plugins.
    }
}
```

This example **illustrates the risk** and omits `import java.lang.invoke.MethodHandles;`. If another party is given the lookup created by `AccountCore`, it can use that lookup to look up private members accessible to `AccountCore`'s context. This is **delegating authority**, not a class-renaming bypass.

The risk escalates when the recipient gains the ability to:

- Look up methods/fields beyond what the plugin's feature actually needs.
- Create handles to private constructors or private methods and store those handles for later use.
- Use package class-definition privileges when the right mode is present, or define hidden classes when holding full privilege access.
- Access a nest or package with sensitive internal boundaries when the lookup holds matching privileges.
- Forward the received `Lookup` or handles to a third party.

**`private` ceases to be a separate protective layer when the owning code itself hands out a capability permitted to access it.** What needs protection is not just the API name, but also **where the lookup is stored, the channel passing it, and who can receive it**.

Do not place an original lookup in a `public static` field, do not store it in a context/map readable by plugins, and do not let untrusted code arbitrarily request a privileged `Lookup`. If you genuinely must delegate to a trusted code generator, tightly constrain the package, module, bytecode, and lifecycle of that privilege.

## 4. Nestmate relationships make privacy even more notable

Since Java 11, the JVM supports **nests**: classes in the same nest can access each other's private members under JVM rules. An outer class and a `private static` nested class are normally in the same nest.

```java
public class Outer {
    private static class Inner {
        private static String secret() {
            return "private-value";
        }
    }
}
```

`MethodHandles.lookup()` inside `Outer` can create a handle to `Inner.secret()` because of **nestmate access**, provided the lookup call is made with valid privileges. However, a lookup from which the `PRIVATE` mode has been dropped no longer has permission to perform such private lookups.

With hidden classes:

```java
MethodHandles.Lookup hiddenLookup = ownerLookup.defineHiddenClass(
        trustedClassBytes,
        true,
        MethodHandles.Lookup.ClassOption.NESTMATE);
```

This is **illustrative code**, assuming `ownerLookup` comes from a trusted class and `trustedClassBytes` is a `byte[]` holding a valid class file in the right package. `defineHiddenClass(...)` requires a lookup with full privilege access, and `NESTMATE` can place the hidden class in the lookup class's nest. This **does not create a sandbox**, nor does it allow defining classes in arbitrary packages.

If you hand a full-privilege lookup to an untrusted bytecode generator, you are not merely letting it generate a simple "adapter"; you may be enabling it to generate **JVM code running in a highly sensitive access context**. Therefore, restrict the bytecode source, the framework's trust level, and the lookup privileges passed in.

## 5. Complete Java 17+ example: original lookup, narrowed lookup, and publicLookup

The following program creates a private nested class in the same nest, uses the owner's lookup to create a handle for one chosen operation, and then tests private access with a narrowed lookup. It is standalone and **requires no external libraries or special JVM flags**.

Create `LookupBoundaryDemo.java` in UTF-8:

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public class LookupBoundaryDemo {
    private static final class Vault {
        private static String secret() {
            return "private-value";
        }

        private static String greet(String name) {
            return "Hello, " + name;
        }
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup owner = MethodHandles.lookup();

        // Drop the PRIVATE privilege; other modes may still remain.
        MethodHandles.Lookup narrowed =
                owner.dropLookupMode(MethodHandles.Lookup.PRIVATE);

        MethodHandles.Lookup publicOnly = MethodHandles.publicLookup();

        System.out.println("ownerFull=" + owner.hasFullPrivilegeAccess());
        System.out.println("narrowedFull=" + narrowed.hasFullPrivilegeAccess());
        System.out.println("publicFull=" + publicOnly.hasFullPrivilegeAccess());

        // The owner intentionally creates a handle only to greet().
        MethodHandle allowed = owner.findStatic(
                Vault.class, "greet",
                MethodType.methodType(String.class, String.class));

        String greeting = (String) allowed.invokeExact("Lan");
        System.out.println("selectedHandle=" + greeting);

        // A lookup that lost PRIVATE no longer has this access.
        try {
            narrowed.findStatic(
                    Vault.class, "secret",
                    MethodType.methodType(String.class));
            System.out.println("narrowedPrivate=allowed");
        } catch (IllegalAccessException e) {
            System.out.println("narrowedPrivate=denied");
        }

        // Cannot regain private privilege from a downgraded lookup.
        try {
            MethodHandles.privateLookupIn(Vault.class, narrowed);
            System.out.println("upgrade=allowed");
        } catch (IllegalAccessException e) {
            System.out.println("upgrade=denied");
        }

        // Public lookup can use legitimately accessible public APIs.
        MethodHandle abs = publicOnly.findStatic(
                Math.class, "abs",
                MethodType.methodType(int.class, int.class));
        System.out.println("publicAbs=" + (int) abs.invokeExact(-7));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 LookupBoundaryDemo.java
java LookupBoundaryDemo
```

**Exact output**, verified on a modern JDK:

```text
ownerFull=true
narrowedFull=false
publicFull=false
selectedHandle=Hello, Lan
narrowedPrivate=denied
upgrade=denied
publicAbs=7
```

### Analyzing each result

- `ownerFull=true`: `MethodHandles.lookup()` directly inside `LookupBoundaryDemo` creates a lookup with that class's full privileges.
- `narrowedFull=false`: dropping `PRIVATE` means the lookup no longer has full privileges, even though it may **still retain other privileges**. Do not equate dropping only `PRIVATE` with creating a `publicLookup()`.
- `publicFull=false`: `publicLookup()` carries none of the program class's private privileges; it is used to look up public APIs satisfying access rules.
- `selectedHandle=Hello, Lan`: the privileged class itself selected one specific method and created a handle to it. **That handle still has the capability to call `Vault.greet`**, even though the method is private. Hence, do not hand handles to sensitive operations out to untrusted code.
- `narrowedPrivate=denied`: `PRIVATE` access was lost, so looking up `Vault.secret` is rejected.
- `upgrade=denied`: `MethodHandles.privateLookupIn(...)` cannot mint new private privileges when the caller lookup lacks full privilege access.
- `publicAbs=7`: `publicLookup()` can still use a regular public API like `Math.abs`.

This program **does not share the original lookup externally**. It keeps the privileged lookup inside trusted code and illustrates creating a handle to the exact operation chosen by the owner. In production, you can build an **interface or API wrapper** so business code never even needs a raw `MethodHandle`.

## 6. Ways to reduce privileges before handing off to other code

| Approach | When to use | What to watch out for |
| --- | --- | --- |
| **Do not pass a lookup**; invoke via a controlled interface/callback/service | Most extension APIs, plugins, adapters | Design behavior and input validation of the API clearly |
| Pass a single **`MethodHandle`** | Recipient only needs to invoke one selected operation | The handle is a capability to call that operation; do not accidentally pass or forward sensitive handles |
| Use `MethodHandles.publicLookup()` | Only need to look up public members in an appropriate public API scope | Does not automatically grant access to every class in every module |
| Use `lookup.dropLookupMode(mode)` | Want to strip a group of privileges from the current lookup | Does not necessarily become "public-only"; inspect **all** remaining modes |
| Use `lookup.in(Target.class)` | Want to move lookup context to another class with JVM-recomputed restrictions | Changing lookup class never elevates privileges and may drop modes |
| Use `privateLookupIn(Target.class, callerLookup)` **with a trusted partner** | Framework legitimately needs private access to target | Requires full privilege and module conditions; not a way to upgrade a weak lookup |

### Why isn't `dropLookupMode(PRIVATE)` alone enough?

`dropLookupMode(MethodHandles.Lookup.PRIVATE)` removes private access, yet the lookup may **still retain `PACKAGE`, `MODULE`, or other access capabilities**. If the recipient is untrusted and should only interact with public APIs, `publicLookup()` or **not passing a lookup at all** usually establishes a much easier-to-audit boundary.

`dropLookupMode` returns a **new** lookup object; it **does not downgrade the original lookup** and does not revoke method handles created earlier. Capabilities already granted via a handle remain with that handle for as long as it can be invoked.

Furthermore, there is no universal "revocation" mechanism for a `Lookup` to invalidate all copies/handles already held by another party. Privilege restriction must happen **before granting the capability**.

### `lookup.in(...)` is not a shortcut to private access

`lookup.in(Target.class)` recomputes the lookup context with restrictions based on the relationship between the old class and the target class. Privileges can only be restricted further or kept at a valid level, **never elevated**. It does not replace `privateLookupIn` and does not bypass module `exports`/`opens` requirements.

## 7. `privateLookupIn` and Java module boundaries

`MethodHandles.privateLookupIn(Target.class, callerLookup)` is an **access-checked mechanism**, not a "hack" to obtain private access to any arbitrary class.

The JDK documentation specifies key conditions:

1. `callerLookup` must have **full privilege access**, meaning both `PRIVATE` and `MODULE`.
2. `Target` must be a valid class (not a primitive or array).
3. If the calling class and target class are in **two different modules**, the caller's module must **read** the target module.
4. The target module must **open** (`opens`) the package containing `Target` at least to the caller module. Merely **exporting** (`exports`) a package for normal public access **does not equal** granting deep reflection access.
5. For a lookup returned across a module boundary, the JDK restricts its privileges; specifically, that lookup **no longer has `MODULE`**, preventing it from being used to "hop" privileges arbitrarily to yet another module.

If conditions are not met, the API may throw `IllegalAccessException`. Do not work around errors by arbitrarily opening entire modules or passing a full-privilege lookup application-wide.

For a code-generation framework running in its own module, decide explicitly **which packages need to be opened, to which modules, and why**. Example illustrative module configuration, **not a blanket recommendation to copy verbatim**:

```java
module app.core {
    opens internal.model to trusted.generator;
}
```

This `module-info.java` snippet makes sense only if a module named `trusted.generator` actually exists, the appropriate module-read relationship is in place, and the application needs deep reflection into `internal.model`. When opening a package so a partner can obtain a private lookup, treat it as **delegating deep access** and grant it only to trusted code.

## 8. Take extra care when defining classes or hidden classes

The following two APIs do more than "look up methods"—they can introduce **new classes** into the runtime:

```java
lookup.defineClass(classFileBytes);
lookup.defineHiddenClass(
        classFileBytes, true,
        MethodHandles.Lookup.ClassOption.NESTMATE);
```

This is **illustrative** code: `classFileBytes` must be valid class-file bytecode in the right package, and the lookup needs corresponding privileges. `defineHiddenClass(...)` requires full privilege; `defineClass(...)` has its own package access requirements. When `NESTMATE` is used, the hidden class can become a nestmate of the lookup class under JVM rules and thus perform valid private accesses within the nest.

A trusted adapter generator may legitimately need this capability. However, **never pass a privileged lookup together with arbitrary control over bytecode to untrusted code**. Hidden classes are not a security isolation layer. Apply these principles:

- The trusted owner controls **the structure of bytecode** to be defined.
- Grant only a lookup with the privileges and exact **runtime package/module** that the generator truly needs.
- Do not use `NESTMATE` merely to bypass internal access barriers; use it only when the implementation contract requires and permits it.
- Keep bytecode generators, class-file parsers, and dependencies maintained; validate inputs if they emit code from external data.
- If the requirement is to **execute completely untrusted code**, use a real isolation boundary at the process/OS or service level; hidden classes do not fulfill that goal.

When only a lambda or a simple adapter is needed, prefer regular classes/interfaces or lambdas rather than hand-crafting bytecode and requesting a powerful `Lookup`.

## 9. Designing a safe sharing API in plugins/frameworks

Example where an extension only needs to normalize labels:

```java
import java.util.Locale;
import java.util.function.UnaryOperator;

public final class LabelApi {
    private LabelApi() {}

    private static String normalize(String label) {
        return label.strip().toUpperCase(Locale.ROOT);
    }

    // API provided to the extension: one specific behavior, not the raw Lookup.
    public static UnaryOperator<String> normalizer() {
        return LabelApi::normalize;
    }
}
```

This snippet is a **standalone compilable class** if saved in `LabelApi.java`; it only demonstrates API design, so it has no `main` and publishes no fixed stdout. The consumer receives a `UnaryOperator<String>` and is permitted to invoke the exact behavior allowed by the API, without holding a `Lookup` object to discover all other members.

In real projects, add validation, data limits, runtime policies, and resource management appropriate to the extension's functionality. Returning a selected callback does not replace business-layer access control.

**Checklist when reviewing shared privileges:**

1. Does the recipient **genuinely require a `Lookup`**, or does it only need an interface, callback, or selected method handle?
2. Who created the lookup, from **which class/module**, and does the recipient share the same trust level?
3. Which modes remain on the Lookup after `dropLookupMode(...)`? Did it accidentally retain `PACKAGE`, `MODULE`, or broader privileges?
4. Can the recipient **retain or forward** the lookup/handle after the operation finishes?
5. Which packages has the module opened (`opens`), and to which modules? Is anything opened overly broadly?
6. Could the recipient use the lookup to call `defineClass`/`defineHiddenClass` or supply untrusted bytecode?
7. If a method handle grants access to a single operation, is that operation genuinely safe to expose to the recipient?
8. Are there tests for both **the permitted path** and **the denied path**, as in the Section 5 example?

## 10. Common mistakes

| Confusion | Consequence / correct understanding |
| --- | --- |
| `MethodHandles.lookup()` returns a harmless utility to share | It carries privileges for **the actual calling class** and must be treated as a capability |
| A lookup's recipient has only the recipient's own privileges | The Lookup retains the privilege context of **the lookup class** recorded when created |
| Dropping `PRIVATE` leaves only public access | `PACKAGE`/`MODULE` or other modes may still remain |
| `hasFullPrivilegeAccess() == true` allows accessing every private member in the JVM | Module, package, nest, lookup class, and target conditions still apply |
| `lookup.in(Target.class)` can elevate privileges | It **never** restores lost privileges |
| `privateLookupIn` can restore `PRIVATE` from a public lookup | Requires a caller lookup with `PRIVATE` and `MODULE` plus module conditions |
| Simply `exports`-ing a package is enough for private cross-module lookup | Usually requires **`opens`** on the target package for the caller module |
| Creating a handle to a private method and handing it out prevents anyone from calling it | The handle was already checked at **creation time** and can be invoked via that capability |
| Narrowing the original lookup revokes previously handed-out handles | `dropLookupMode` does not revoke already-issued capabilities |
| A hidden class with `NESTMATE` creates a sandbox | It is a JVM linkage and access mechanism, not a sandbox |
| `IllegalAccessException` should be fixed with `open module` everywhere | Restrict modules/packages by design instead of opening unconditionally |

## 11. Self-check exercises

**Scenario A.** A plugin only needs to call `calculateTax(amount)`, yet the owning code plans to pass back the lookup created with `MethodHandles.lookup()` so the plugin can look up the method itself. What is the risk? What design is better?

**Scenario B.** After calling `owner.dropLookupMode(PRIVATE)`, a developer passes the resulting lookup to a partner and claims it is identical to `publicLookup()`. Is that statement accurate?

**Scenario C.** A code generator outside module `app.core` wants `privateLookupIn(Model.class, callerLookup)`. Is adding only `exports internal.model` sufficient?

**Scenario D.** A `MethodHandle` to a private method has been validly created, and afterward the program downgrades another `Lookup`. Are the invocation privileges of the method handle automatically revoked?

**Answers:**

1. The plugin could use the lookup to find members beyond `calculateTax` that the lookup class can access. Hand out an interface or a handle **for that exact operation only**, after verifying that exposing that operation to the plugin is safe.
2. No. `dropLookupMode(PRIVATE)` is not guaranteed to remove `PACKAGE`/`MODULE`. For public-only access, consider `MethodHandles.publicLookup()` or not sharing a lookup at all.
3. No. For private access across a module boundary, the caller needs full privilege, appropriate module readability, and the target module must **open** (`opens`) the package to the caller module. `exports` serves only normal public access.
4. No. Handle creation checks happen at creation time; an already-issued handle remains a capability for the granted operation, as long as it stays usable and is not constrained by other business logic.

## Still-applicable references

- [Oracle Java SE 25 — MethodHandles](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.html): `lookup()`, `publicLookup()`, and `privateLookupIn(...)`.
- [Oracle Java SE 25 — MethodHandles.Lookup](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): access checking, `lookupModes()`, `hasFullPrivilegeAccess()`, `dropLookupMode(...)`, `in(...)`, `defineClass`, and `defineHiddenClass`.
- [Oracle Java SE 25 — MethodHandle](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandle.html): invocation permissions and method handle signatures.
- [OpenJDK — JEP 371: Hidden Classes](https://openjdk.org/jeps/371): goals and boundaries of using hidden classes introduced in Java 15.