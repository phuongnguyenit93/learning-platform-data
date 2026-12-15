# Least-Privilege Delegation to Trusted Code Using `MethodHandles.Lookup` (Java 14+)

> **Objective:** understand why `java.lang.invoke.MethodHandles.Lookup` is a **capability** (an object carrying the ability to access Java members), and how a privileged class can delegate **only the exact scope** that a trusted library, adapter, or framework needs. This lesson applies the stable APIs `publicLookup()`, `lookup()`, `dropLookupMode(int)`, `in(Class<?>)`, `lookupModes()`, `hasFullPrivilegeAccess()`, and `privateLookupIn(...)`; preferring to pass a specific `MethodHandle` rather than an entire `Lookup` when only a single invocation is needed. Adhering strictly to the **Special Note: current knowledge only**, without relying on `SecurityManager` or legacy internal bypasses. The program runs on **JDK 17+** and was tested on OpenJDK 21.

## 1. What are Lookup privileges and why do they relate to delegation?

`MethodHandles.Lookup` is a factory that creates a `MethodHandle`, `VarHandle`, or member reference when access checks are required. A `Lookup` carries a **lookup class** (the class context used for checks) and **lookup mode bits** restricting search privileges. It is not merely a harmless "utility object."

In ordinary Java code, a class can invoke its own private methods, whereas external classes cannot. When a trusted class calls:

```java
MethodHandles.Lookup lookup = MethodHandles.lookup();
```

the JVM creates a `Lookup` carrying access capabilities equivalent to the members that the **class directly calling `lookup()`** is permitted to access per bytecode, including the class's private members and appropriate nestmates. `MethodHandles.lookup()` is **caller-sensitive**: calling it from another helper class makes that helper the privilege context, not automatically the class you intended to represent.

**Passing a `lookup` object to another component means passing the ability to exercise the access privileges encapsulated in that object.** The receiving component can proceed to create new handles within the Lookup's limits. It is not elevated to the privileges of whatever code happens to call it: checks are governed by the lookup class and modes embedded in the capability.

**Crucial checkpoints:**

1. `Lookup.findVirtual`, `findGetter`, `findStatic`, `unreflect`, and similar factories check privileges **when creating the handle**.
2. A successfully created `MethodHandle` normally **does not re-run language access checks on every `invoke`/`invokeExact`**.
3. Therefore, **the created handle itself is also a capability**; passing it to someone can allow them to perform an operation for which they lack the privilege to create a handle themselves.
4. A broadly privileged `Lookup` can create **many kinds of handles**; a selected/bound handle usually has a narrower functional scope, yet is not automatically safe if the operation itself exposes sensitive data or mutates sensitive state.

**Mental example:** an adapter that only needs to call a getter to read a display label should not receive a `Lookup` capable of finding any private method/field in the module. You can give it only a public interface or an approved getter function/handle.

## 2. Choosing the lowest privilege level for the need

| Actual need | Preferred approach | What to avoid over-granting |
|---|---|---|
| Call normal public APIs | Statically typed interface/public method | No `Lookup` needed at all |
| Look up public methods dynamically by name | `MethodHandles.publicLookup()` if class/member is public and package unconditionally exported | Do not supply a full caller lookup |
| Trusted framework must handle some package-level members | `lookup().dropLookupMode(PRIVATE)` inside the privilege-owning class, after checking whether `MODULE`/`PACKAGE` still remain | Do not assume this is public-only |
| Only need to invoke **one** approved private method | Privilege-owning code creates **one `MethodHandle`**, considering `bindTo(receiver)`/wrapper | Do not pass a `Lookup` factory allowing discovery of other private members |
| Audited adapter genuinely needs private reflection on a target | `MethodHandles.privateLookupIn(target, callerLookup)` under proper module conditions, then **limit delegation scope** | Do not open the entire module unconditionally or distribute a full Lookup |
| Run untrusted/adversarial code | Isolate at process/OS/container level and design data/API boundaries | Do not treat a downgraded `Lookup` as a "Java sandbox" |

Two questions must be answered **before delegating**: **which class/member** does the partner need to access, and does it need **arbitrary lookup** or only **to perform one defined operation**? Least privilege is usually a controlled operation, not a lookup object.

### Why is `MethodHandles.lookup()` highly sensitive?

Oracle Javadoc describes a full lookup created by a caller as a capability that can be passed to **trusted agents**, yet must not be placed where untrusted code can obtain it. Beyond looking up private members, a sufficiently privileged lookup also has advanced APIs such as `defineClass`/`defineHiddenClass` within the runtime package/nest under API conditions. Consequently, leaking a full lookup can have an impact **far beyond reading a single field**.

Example to avoid in real applications:

```java
// RISKY PATTERN: public field carrying private access capability.
public static final MethodHandles.Lookup LOOKUP =
    MethodHandles.lookup();
```

The snippet above illustrates **what not to do**, without complete imports/class. `final` only prevents reassigning the field reference; it **does not reduce the privileges** of the `Lookup` object. Even if current partners are considered trusted, storing the capability in an unnecessary public API widens the set of code that could use it in the future.

## 3. Mode bits of `Lookup` and their meanings

`Lookup.lookupModes()` returns a bitmask describing access restrictions. In current Java SE:

| Mode | Primary role |
|---|---|
| `PUBLIC` | Allows looking up public members/classes under accessibility/module rules |
| `PRIVATE` | Allows appropriate private access within the lookup class and nest |
| `PROTECTED` | Allows protected access corresponding to the class context |
| `PACKAGE` | Allows package-private access within the relevant package |
| `MODULE` | Represents module binding, participating in member/type checks and full privilege |
| `UNCONDITIONAL` | Public privilege independent of a lookup class's read edges, yet only for **unconditionally exported** packages |
| `ORIGINAL` | Marks an original lookup created by caller/VM, carrying extra capabilities for caller-sensitive methods and class data; since Java 16 |

`PUBLIC` and `UNCONDITIONAL` are **not the same**: `publicLookup()` typically carries `UNCONDITIONAL`, accessing public members of public classes in packages that a module **exports without a target restriction**. A lookup with `PUBLIC` in a module context must still obey readability and qualified export rules depending on the lookup class and previous lookup class.

Multiple modes can coexist; inspect `lookupModes()` rather than inferring from class names alone. `ORIGINAL` matters when dealing with caller-sensitive methods or class data; if the partner does not need those capabilities, do not pass an object still carrying the original mode.

### `hasFullPrivilegeAccess()` instead of the old API

`Lookup.hasFullPrivilegeAccess()` (since Java 14) returns `true` **only when both `PRIVATE` and `MODULE` are present**. `hasPrivateAccess()` has been **deprecated since Java 14**; current code should use `hasFullPrivilegeAccess()` to verify full privilege, or inspect specific modes with bitmasking.

```java
boolean privateMode =
    (lookup.lookupModes() & MethodHandles.Lookup.PRIVATE) != 0;
boolean fullPrivilege = lookup.hasFullPrivilegeAccess();
```

**Do not confuse "mode present" with "allowed to look up any member in any module."** Access also depends on the class/member, module reads/exports/opens, lookup class, classloader/nest, and target signature. Boolean checks are only an initial audit step; the specific `find...` call proves whether a handle can be created.

## 4. Reducing privileges with `dropLookupMode(int)`

The method:

```java
MethodHandles.Lookup reduced =
    original.dropLookupMode(MethodHandles.Lookup.PRIVATE);
```

creates a **new Lookup** on the same lookup class with **reduced modes**. It **does not mutate `original`**; if a reference to the original is retained, the code holding it still retains the old privileges. Key rule: dropped modes **cannot be restored from the downgraded Lookup itself**.

The Javadoc specifies that mode reduction has cascading effects, not just clearing a single bit:

| Call on an initially full lookup | Remaining modes (overview) | Important note |
|---|---|---|
| `dropLookupMode(PRIVATE)` | `PUBLIC, PACKAGE, MODULE` | Drops `PRIVATE`, and also loses `PROTECTED` and `ORIGINAL`; **not** public-only |
| `dropLookupMode(PACKAGE)` | `PUBLIC, MODULE` | Loses `PACKAGE, PRIVATE, PROTECTED, ORIGINAL` |
| `dropLookupMode(MODULE)` | `PUBLIC` | Loses `MODULE` and `PACKAGE/PRIVATE`, and also does not retain `PROTECTED/ORIGINAL` |
| `dropLookupMode(PUBLIC)` | No access modes remain | No permission to create handles to ordinary members |
| `dropLookupMode(ORIGINAL)` | No longer `ORIGINAL, PROTECTED`; can still keep `PRIVATE, PACKAGE, MODULE, PUBLIC` | **Losing original** does not necessarily mean losing full privilege |
| `publicLookup().dropLookupMode(UNCONDITIONAL)` | No access modes remain | Case of downgrading a public lookup |

The table describes starting from a **full `MethodHandles.lookup()`**. For a lookup that has already lost certain bits or "teleported" across modules, the remaining bitset depends on current state; **do not hard-code the table above to assume every case**.

Example reducing just enough to withhold private access while letting an in-module adapter access package members if Java rules permit:

```java
MethodHandles.Lookup scoped = MethodHandles.lookup()
    .dropLookupMode(MethodHandles.Lookup.PRIVATE);
```

Important caveat: `scoped` still retains `PACKAGE` and `MODULE`, which can allow looking up non-public members in the matching package. If you only want a public lookup, **choose `publicLookup()`** or carefully evaluate `dropLookupMode(MODULE)`. Those two choices have **different** cross-module semantics; do not assume every lookup with public-like access has identical capabilities.

### Why not use `dropLookupMode(PRIVATE)` as "clearing all sensitive privileges"?

Because package-private members can contain internal business logic or APIs not meant for external adapters. Similarly, `MODULE` grants intra-module access that a partner needing only public APIs probably should not hold. **Privilege reduction must be goal-driven**, not based solely on the word "private."

## 5. `Lookup.in(Class<?>)`: changing context without elevating privileges

`Lookup.in(Target.class)` creates a lookup **for the target class** while guaranteeing the resulting lookup's capability is **no greater than the original lookup's**. Moving context can reduce privileges due to differing nest, package, module, or an inaccessible target.

```java
MethodHandles.Lookup full = MethodHandles.lookup();
MethodHandles.Lookup sameNest = full.in(Vault.class);
MethodHandles.Lookup javaBase = full.in(String.class);
```

This is a snippet assuming `Vault` is a nested class in the same nest and `full` was created in its owning class. Results can vary:

- When `in` moves to another class in the **same nest**, `PRIVATE` can remain, though `ORIGINAL` is always lost when the lookup class changes.
- When moving to **another module**, `MODULE` is lost; depending on package exports and readability, appropriate public scope usually remains.
- When moving to another package, `PACKAGE` and `PROTECTED` may be lost.
- If the target class is inaccessible, all privileges may be lost.
- **Never treat `in(Target.class)` as a way to gain private access to Target from a public lookup.**

Subtle point: `in` **does not mean public-only**. If the target is in the same nest, it may still keep `PRIVATE`; if explicit privilege reduction is required, call `dropLookupMode` and verify modes after the transition.

**Separate check on OpenJDK 21:** `full.in(Inner.class)` when `Inner` is a nested class in the same nest retains `PRIVATE=true` while losing `ORIGINAL`; `full.in(String.class)` from an application in the unnamed module to `java.base` loses `PRIVATE`/`MODULE` and retains `PUBLIC`. This is a **conditional observation** for that specific example, not a claim that every target produces identical bits.

## 6. `privateLookupIn` is only used when valid privileges already exist

Syntax:

```java
MethodHandles.Lookup targetLookup =
    MethodHandles.privateLookupIn(Target.class, callerLookup);
```

It is **not a backdoor opening every private field**. Current Javadoc requires `callerLookup` to have both `PRIVATE` and `MODULE` (full privilege), and target must be a valid class rather than a primitive or array. If in **another module**, additionally:

1. Caller's module (`M1`) **reads** target's module (`M2`).
2. Target module **opens** the package containing Target to at least `M1`.
3. The resulting `Lookup` switches to target, loses `MODULE` when the two modules differ, and lacks `ORIGINAL`.

Within the **same module**, `privateLookupIn` can produce a lookup on target with private access when the caller has adequate privileges. A lookup that has dropped `PRIVATE` **cannot be used to recreate a full lookup** via `privateLookupIn`; the same applies to a lookup that has dropped `MODULE`.

### `exports` differs from `opens`

In the Java Platform Module System (JPMS):

- `exports com.example.api;` places **public types/members** of the package into the module API for reading modules.
- `opens com.example.internal to com.example.adapter;` allows module `com.example.adapter` to perform deep reflection into that package, subject to API checks.
- `exports` is **not equivalent** to `opens` for accessing private members.
- **`opens ... to ...` is a broad package-level privilege to the named module**, not a grant for a single method.

An **architectural illustrative** `module-info.java` sample (not a standalone program):

```java
module com.example.domain {
    exports com.example.domain.api;
    opens com.example.domain.internal to com.example.adapter;
}
```

When a package must be opened, **prefer qualified `opens ... to trusted.module`** over `open module` or unconditional `opens`. Even with qualified opens, still ask whether the adapter can instead receive a **pre-created handle or public interface** rather than an entire private lookup.

**Module-level risk:** Javadoc warns that a lookup granted by `privateLookupIn` can be used to define classes in the target's runtime package when conditions are met. Thus opening a package for deep reflection can grant stronger capabilities than calling a private method, especially if the adapter is able to create classes/handles itself. Narrow both **the opened modules** and **the actual delegated capability**.

## 7. Complete Java 17+ example: reduce privileges then verify

This example separates two roles:

- Trusted class `LookupLeastPrivilegeDemo` contains nested class `Vault`. `Vault.reveal()` is private; the outer class in the same nest can look it up using a full lookup.
- A downgraded `Lookup` or public lookup attempts to create a handle. `findVirtual` succeeds/fails strictly according to the granted privileges.
- Finally, the trusted class creates **a single handle bound to a specific object**, illustrating a narrower privilege than handing out an entire lookup.

**Demo security note:** the string `"example-only"` is just a dummy value for the lesson. In real systems, **never pass a secret-exposing handle** to an unauthorized partner. Binding a handle to one receiver narrows the operation's scope, **not turning a sensitive operation into a safe one**.

Create the file **`LookupLeastPrivilegeDemo.java`**:

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public final class LookupLeastPrivilegeDemo {
    public static final class Vault {
        private final String demoValue;

        public Vault(String demoValue) {
            this.demoValue = demoValue;
        }

        public String label() {
            return "demo";
        }

        private String reveal() {
            return demoValue;
        }
    }

    static boolean has(MethodHandles.Lookup l, int mode) {
        return (l.lookupModes() & mode) != 0;
    }

    static boolean canFind(MethodHandles.Lookup l, String method) {
        try {
            l.findVirtual(Vault.class, method,
                MethodType.methodType(String.class));
            return true;
        } catch (NoSuchMethodException | IllegalAccessException expected) {
            return false;
        }
    }

    static boolean canCreatePrivateLookup(MethodHandles.Lookup l) {
        try {
            MethodHandles.privateLookupIn(Vault.class, l);
            return true;
        } catch (IllegalAccessException expected) {
            return false;
        }
    }

    public static void main(String[] args) throws Throwable {
        Vault vault = new Vault("example-only");
        MethodHandles.Lookup full = MethodHandles.lookup();
        MethodHandles.Lookup withoutPrivate =
            full.dropLookupMode(MethodHandles.Lookup.PRIVATE);
        MethodHandles.Lookup withoutModule =
            full.dropLookupMode(MethodHandles.Lookup.MODULE);
        MethodHandles.Lookup publicOnly = MethodHandles.publicLookup();

        System.out.println("fullPrivate=" +
            has(full, MethodHandles.Lookup.PRIVATE));
        System.out.println("fullModule=" +
            has(full, MethodHandles.Lookup.MODULE));
        System.out.println("fullOriginal=" +
            has(full, MethodHandles.Lookup.ORIGINAL));
        System.out.println("reducedPrivate=" +
            has(withoutPrivate, MethodHandles.Lookup.PRIVATE));
        System.out.println("reducedModule=" +
            has(withoutPrivate, MethodHandles.Lookup.MODULE));
        System.out.println("reducedOriginal=" +
            has(withoutPrivate, MethodHandles.Lookup.ORIGINAL));
        System.out.println("noModulePrivate=" +
            has(withoutModule, MethodHandles.Lookup.PRIVATE));
        System.out.println("noModuleModule=" +
            has(withoutModule, MethodHandles.Lookup.MODULE));

        System.out.println("fullFindPrivate=" +
            canFind(full, "reveal"));
        System.out.println("reducedFindPrivate=" +
            canFind(withoutPrivate, "reveal"));
        System.out.println("reducedFindPublic=" +
            canFind(withoutPrivate, "label"));
        System.out.println("publicFindPublic=" +
            canFind(publicOnly, "label"));
        System.out.println("publicFindPrivate=" +
            canFind(publicOnly, "reveal"));

        System.out.println("reducedCanPrivateLookup=" +
            canCreatePrivateLookup(withoutPrivate));
        System.out.println("fullCanPrivateLookup=" +
            canCreatePrivateLookup(full));

        MethodHandle oneOperation = full.findVirtual(
            Vault.class, "reveal", MethodType.methodType(String.class))
            .bindTo(vault);
        System.out.println("singleHandleResult=" +
            (String) oneOperation.invokeExact());
    }
}
```

Compile and run with JDK 17+:

```bash
javac -encoding UTF-8 LookupLeastPrivilegeDemo.java
java LookupLeastPrivilegeDemo
```

**Verified stdout on OpenJDK 21:**

```text
fullPrivate=true
fullModule=true
fullOriginal=true
reducedPrivate=false
reducedModule=true
reducedOriginal=false
noModulePrivate=false
noModuleModule=false
fullFindPrivate=true
reducedFindPrivate=false
reducedFindPublic=true
publicFindPublic=true
publicFindPrivate=false
reducedCanPrivateLookup=false
fullCanPrivateLookup=true
singleHandleResult=example-only
```

### Result analysis

- `fullPrivate=true`, `fullModule=true`, `fullOriginal=true`: `MethodHandles.lookup()` called directly inside the demo class supplies a full caller lookup.
- `reducedPrivate=false` yet `reducedModule=true`: `dropLookupMode(PRIVATE)` blocks private members without **automatically dropping all module-level privileges**.
- `reducedOriginal=false`: when reducing privileges, the new lookup no longer retains the caller's original capability.
- `noModulePrivate=false`, `noModuleModule=false`: `dropLookupMode(MODULE)` also drops `PRIVATE`; full privilege no longer holds.
- `fullFindPrivate=true` yet `reducedFindPrivate=false`: the full lookup in the same nest creates a handle to the private method, whereas the lookup with `PRIVATE` dropped does not.
- `reducedFindPublic=true` and `publicFindPublic=true`: the example declares `Vault` as `public` so both lookups can find the public `label()` method.
- `publicFindPrivate=false`: `publicLookup()` cannot obtain the private method.
- `reducedCanPrivateLookup=false`, `fullCanPrivateLookup=true`: `privateLookupIn` requires `PRIVATE + MODULE` and cannot "re-elevate" a reduced lookup.
- `singleHandleResult=example-only`: the handle was created by the privileged class, bound to `vault`, and invoked with `invokeExact()`. Success **does not mean** every component is allowed to create a similar handle itself; it demonstrates that the handle is a capability delegated after access checks at creation time.

**Why not test with `SecurityManager`?** `Lookup` behavior is enforced by the JVM and JPMS under API rules. `SecurityManager` has been permanently disabled since Java 24 and is no longer a modern plugin-protection solution; this is also why the lesson teaches only active APIs.

### Note on `invokeExact()`

`invokeExact()` requires an **exact call-site type**. In the example, `reveal()`'s handle has type `()String` after `bindTo(vault)`, so an explicit `(String)` cast in `(String) oneOperation.invokeExact()` is right. If invoked with a mismatched Java signature, `WrongMethodTypeException` occurs, **not** `IllegalAccessException`. Privileges are checked in `findVirtual`; type checking at invocation is a separate concern.

## 8. Controlled delegation patterns in library design

### 8.1. Prefer a narrow interface or wrapper

If a plugin needs an object's label:

```java
public interface LabelProvider {
    String label();
}
```

This is a **standalone interface example**. A statically typed API is usually easier to audit than handing out a reflection factory. Add business validation/authorization in the wrapper if data varies by user/tenant.

**Java privilege does not replace business authorization.** Even when a method is public, an adapter may still not be permitted to read another user's data; check tenant, ownership, role, or session scope in application code.

### 8.2. Hand out only a pre-created operation

Illustrative pattern (snippet inside a class privileged to access `Vault`'s private members):

```java
MethodHandle permitted = MethodHandles.lookup()
    .findVirtual(Vault.class, "reveal",
                 MethodType.methodType(String.class))
    .bindTo(approvedVault);
```

If you only want the partner to call **one operation on one specific instance**, a `bindTo` handle has a smaller scope than handing out a full `Lookup` capable of looking up many members. Even so, it can still be invoked **multiple times**, potentially causing side effects or data leaks. If you need to restrict duration, target, call count, or account, place verification logic inside a **wrapper/facade**, rather than assuming `bindTo` creates a revocation mechanism.

Note: the `approvedVault` variable and `MethodHandle/MethodType` imports are parts of the snippet's context, **not** a standalone Java file. Section 7 contains the complete runnable program.

### 8.3. If passing a `Lookup` is unavoidable

A short audit rule:

1. Create the lookup **in the class that actually owns the privileges** using `MethodHandles.lookup()`.
2. List the exact members the adapter needs to look up; if only public access is needed, use `publicLookup()`.
3. If package/module access is needed, drop `PRIVATE` or `MODULE` to match actual scope, and document **which privileges remain**.
4. Inspect `lookupModes()`, `lookupClass()`, `previousLookupClass()`, and the results of testing `find...` on valid/invalid cases.
5. Avoid placing full lookups in public static fields, global registries, serialized content, or uncontrolled extension APIs.
6. Across modules, do not add unconditional `opens` when a public API or pre-created operation suffices.
7. Treat granted `MethodHandle`/`VarHandle`/reflective `Method` objects as capabilities requiring management, not only `Lookup`.
8. Review and re-test whenever the module graph, package exports/opens, or JDK changes.

### 8.4. Do not treat a reduced lookup as a sandbox for adversarial code

A restricted `Lookup` only limits **the handles that object itself can create**. It **does not strip** APIs that receiving code can call on its own, does not block I/O, network, JNI, or reflection using other available privileges, and does not protect against a malicious dependency/plugin running in the **same process**. Because `SecurityManager` has been disabled since Java 24, running truly untrusted code requires evaluating **process isolation, OS/container sandboxing, permissions, and communication protocols**. Those are system-level protections, not a feature of `dropLookupMode`.

## 9. Common mistakes and how to avoid them

| Misconception | Why it is wrong | How to handle |
|---|---|---|
| `MethodHandles.lookup()` called in a helper returns the business class's privileges | Lookup records the **direct calling class** | Create in the privilege-owning class; delegate only needed capabilities |
| `Lookup` is just a utility object and can be exposed publicly | It can create handles to private members and sensitive operations | Do not expose full lookups without control |
| `dropLookupMode(PRIVATE)` means public-only | It can still retain `PACKAGE` and `MODULE` | Check modes and use `publicLookup` if only public is needed |
| `dropLookupMode(MODULE)` can still call `privateLookupIn` | Both `MODULE` and `PRIVATE` were lost | Call only from a lookup with full privilege and valid module access |
| `in(Target.class)` always elevates privileges to Target | `in` does not increase privileges; in the same nest it may keep private | Check class/modes after context switch |
| `publicLookup()` accesses every public class in every module | Still depends on **unconditionally exported** packages | Check JPMS exports and visibility |
| `exports` is enough for private deep reflection | `exports` does not mean opening private members | When deep reflection is truly needed, use qualified `opens`, `privateLookupIn`, and privilege review |
| Passing a single handle carries no security risk | The handle is permitted to invoke the granted operation, even if private/sensitive | Limit operations, receivers, data, use cases, and lifecycle |
| After creating a handle, reducing the original Lookup "revokes" the handle | Access was already checked at handle creation time | Design a wrapper that can revoke or check on every invocation |
| `hasPrivateAccess()` is the modern checking API to use | Deprecated since Java 14 | Use `hasFullPrivilegeAccess()` or `lookupModes()` |
| Seeing the `PRIVATE` bit means any private class can be accessed | Module reads/opens, lookup class, and target visibility still apply | Check access per target rather than inferring from a single bitmask |
| Using `SecurityManager` to isolate plugins in modern Java | This feature has been disabled since Java 24 | Use process/OS isolation and appropriate API boundaries |
| Forcing `setAccessible(true)` to bypass JPMS | Not a safe substitute; still governed by module encapsulation | Design proper `exports`/`opens` or avoid deep reflection |
| `WrongMethodTypeException` on `invokeExact` means the lookup lacks privilege | Call-site type error, not a factory access check | Check `MethodType`, argument types, and return type |

## 10. Least-privilege checklist

1. **Define trust boundaries:** which class/module owns the data, and which adapters are genuinely trusted.
2. **Choose typed APIs first:** would a public interface or callback suffice instead of reflection?
3. **If a Lookup is needed, enumerate permitted members**; do not hand out a full factory merely "for convenience."
4. **Create the lookup in the right class:** `MethodHandles.lookup()` is caller-sensitive.
5. **Downgrade privileges intentionally:** `publicLookup()` for public exported types, `dropLookupMode` if a specific reduced context is required.
6. **Audit modes:** check `lookupModes()` and `hasFullPrivilegeAccess()`, avoiding deprecated `hasPrivateAccess()`.
7. **Be careful with `in(Class)`:** in the same nest it may retain private; switching classes **does not guarantee** downgrading to public.
8. **`privateLookupIn` requires full privilege**, plus `reads`/`opens` rules across modules; do not open packages indiscriminately.
9. **Prefer a selected/bound method handle** when only one operation is needed; the handle must also be treated as a capability and protected properly.
10. **Test both allowed and denied privileges:** `findVirtual`/`findGetter` succeed on valid cases and throw `IllegalAccessException` on unprivileged cases.
11. **Do not rely on privilege reduction to sandbox adversarial code**; use process/OS isolation when needed.
12. **Re-review when upgrading the JDK or changing module topology**, especially hidden-class/class-data APIs, caller-sensitive methods, and `opens`.

## Official references

- Oracle Java SE 25, `MethodHandles.Lookup` — access modes, `dropLookupMode`, `in`, `privateLookupIn`, `hasFullPrivilegeAccess`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html
- Oracle Java SE 25, `MethodHandles` — `lookup`, `publicLookup`, `privateLookupIn`, and warnings against exposing full lookups: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.html
- Oracle Java SE 17, `MethodHandles.Lookup` — stable API on the LTS JDK release: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html
- Oracle Java SE 25, `MethodHandle` — `invokeExact` call-type checking and access checks at creation time: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandle.html
- Oracle, `Secure Coding Guidelines for Java SE` — protecting `MethodHandle`, `Lookup`, and boundaries with untrusted code; updated 2025: https://www.oracle.com/java/technologies/javase/seccodeguide.html