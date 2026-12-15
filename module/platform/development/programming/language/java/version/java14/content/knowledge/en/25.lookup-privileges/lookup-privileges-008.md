# Testing `MethodHandles.Lookup` Privileges Within the Same Module and Across Modules

> **Context:** Java 14 → **Lookup Privileges** → *Testing privileges within the same module and across modules*. This lesson explains the access-checking mechanism of `java.lang.invoke.MethodHandles.Lookup` in the **Java Platform Module System (JPMS)**, using APIs and rules **still active in JDK 17+**. JPMS and `privateLookupIn` were not new features of Java 14; they have existed since Java 9 and continue as the foundation of modern Java. Since Java 17, *strong encapsulation* makes distinguishing `exports` from `opens` even more critical. Do not rely on `--illegal-access`, `sun.misc.Unsafe`, or legacy mechanisms to bypass access controls.

## 1. The practical problem

A library has two packages inside a single **named module**:

- `demo.api`: public API declared with `exports` for consuming modules.
- `demo.internal`: internal implementation containing a `private` method, not exported.

We need to test three **distinct** questions:

1. Can a class in `demo.internal` create a `Lookup` to access a `private` member of another class in the **same module**?
2. Can a module `client.check` reading module `library.core` call an **exported public API**?
3. Can module `client.check` use `privateLookupIn` to access a `private` member in `demo.internal`, and when is that permitted?

Key takeaway: **Within the same module**, a separate lookup with appropriate privileges can be created to access a target's private members even if the target is in another package, whereas **across modules** it also requires a `reads` relationship and the target module **`opens`-ing the package containing the target** to the caller module. `exports` alone is not enough for **private access**.

~~~text
                   MODULE library.core
            +-------------------------------+
            |  demo.api                     |
            |    LibraryApi                 |
            |     public visible()          |
            |                               |
            |  demo.internal                |
            |    Secret                     |
            |     private answer()          |
            |    SameModuleProbe            |
            |     privateLookupIn(Secret)   |
            +---------------+---------------+
                            |
                    requires / reads
                            |
                   MODULE client.check
            +---------------+---------------+
            | CrossModuleProbe              |
            | - call LibraryApi.visible()   |
            | - try privateLookupIn(Secret) |
            +-------------------------------+

Before opens demo.internal to client.check:
    exported public API:       ALLOWED
    private in same module:    ALLOWED (with privateLookupIn)
    private from other module: DENIED
~~~

This is **testing privilege boundaries**, not a recommendation for production code to deliberately read a library's secret data. In real products, prefer APIs **explicitly exposed** by the library, using deep reflection only when genuinely needed and under a clear contract.

## 2. `Lookup` is a capability, not "unrestricted reflection"

`MethodHandles.Lookup` is an object used to create a **`MethodHandle` or `VarHandle`** with access checks at **handle creation time**. Once a valid handle is obtained, invoking the handle **does not re-run full member access checks** on every invocation; therefore, never carelessly pass a high-privilege lookup or a private handle to untrusted code.

~~~java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.MethodHandle;

// Snippet inside a method, assuming Target is an accessible class.
MethodHandles.Lookup lookup = MethodHandles.lookup();

MethodHandle handle = lookup.findStatic(
        Target.class, "hello", MethodType.methodType(String.class));
~~~

This is a **non-standalone illustrative snippet** (requiring `Target`) introducing three APIs:

- `MethodHandles.lookup()`: creates a `Lookup` with privileges matching the **class actually calling `lookup()`**; it is *caller-sensitive* and does not acquire the privileges of wherever the `Lookup` object is later passed.
- `lookup.findStatic(refc, name, methodType)`: looks up a `static` method with **matching name, return type, parameters, and access rights**.
- `MethodHandles.privateLookupIn(targetClass, callerLookup)`: when privilege conditions are met, creates a `Lookup` with **private access in the target class's context**. This does **not** automatically open packages or bypass JPMS.

### 2.1. Privilege levels of `Lookup`

| Privilege/mode | General meaning |
| --- | --- |
| `PUBLIC` | Access public members/types permitted by the lookup and module context |
| `MODULE` | Access public types within the **same module**, including non-exported packages, with other conditions still applying |
| `PACKAGE` | Access members at the package level of the matching **runtime package** |
| `PRIVATE` | Private access within the lookup class/nest's allowed scope; required when requesting a private lookup |
| `PROTECTED` | Privileges for protected members per applicable Java rules |
| `ORIGINAL` | Mode indicating a lookup originating directly from a privileged original call (modern JDK) |
| `UNCONDITIONAL` | Mode of `publicLookup()`, granting only **minimal** public privilege on unconditionally exported packages |

**Do not infer "having the PRIVATE bit means private access to every class."** A Lookup is bound to a **lookup class**, may have a **previous lookup class**, and access still depends on the target class/package/module, module readability, and export/open policy. Modes can be inspected via `lookup.lookupModes()`, yet a **bitmask is not the complete answer** regarding access to another class.

### 2.2. Why is `privateLookupIn` needed even within the same module?

Two **different** classes in the same module remain subject to `private` rules: normally one class cannot read private members of another class, absent a nestmate relationship or applicable Java condition. Sharing the same **package** does not grant private access either.

Within a module, a lookup holding both `MODULE` and `PRIVATE` can call:

~~~java
var privileged = MethodHandles.privateLookupIn(
        Secret.class, MethodHandles.lookup());

var handle = privileged.findStatic(
        Secret.class,
        "answer",
        MethodType.methodType(String.class));
~~~

This snippet is placed **inside a class with suitable privileges**, not as a standalone file. `privateLookupIn` checks the caller's capability, then creates a lookup capable of finding `Secret`'s private members. Its success **does not mean** an ordinary `MethodHandles.lookup().findStatic(Secret.class,"answer",...)` call from another class would also succeed.

## 3. JPMS: `requires`, `exports`, and `opens` are three separate questions

Keywords in `module-info.java` address three distinct aspects:

| Declaration | Effect | Does not automatically grant |
| --- | --- | --- |
| `requires library.core;` in `client.check` | `client.check` **reads** `library.core` | Does not grant access to unexported/unopened packages or private members |
| `exports demo.api;` in `library.core` | Allows reading modules to access the **public API** of package `demo.api` | Does not grant private access to `demo.api` |
| `exports demo.internal to client.check;` | **Restricted** export of public types/members of the package to `client.check` | Does not grant deep private lookup |
| `opens demo.internal to client.check;` | Enables **runtime deep reflection** from `client.check` into the internal package | Does not turn the package into a compile-time public import API |
| `opens demo.internal;` | Opens the package to all modules at runtime | Does not restrict recipients; usually broader than needed |
| `open module library.core { ... }` | Opens all packages of the module for deep reflection | Broad; weakens encapsulation boundaries without a clear need |

**Exact rule of `MethodHandles.privateLookupIn(target, caller)` across modules:** assuming caller is in `M1` and target is in `M2`, all of the following are required **simultaneously**:

1. `caller` has **`MODULE` and `PRIVATE` access** (full privilege per API requirements).
2. `M1` **reads** `M2`.
3. `M2` **opens the package containing the target class** to `M1`, via `opens ... to M1`, unconditional `opens`, or an explicit override.
4. Target is a valid class; do not use primitive, void, or array as `targetClass`.

If any single condition is missing, the private lookup request is **denied**. Within the same module, the cross-module `opens` requirement does not apply; the caller still needs full capability.

### `exports` differs from `opens` in practice

`exports` is a **public API access contract**, meaningful at both compile time and runtime. `opens` enables **runtime deep reflection**, and does not make an `import demo.internal.Secret;` statement legal in another module. In this lesson, the client program intentionally uses `Class.forName` to obtain the `Class<?>` of the hidden target when it cannot import it directly.

**Important:** `Class.forName("demo.internal.Secret")` can return a `Class<?>` even if the package is not exported. Being able to **load/see the class** does not imply having **permission to create a private method handle**. The subsequent `privateLookupIn` step still checks all conditions.

## 4. Complete hands-on exercise: two named modules

Below is a small project runnable with **JDK 17+**, without needing Maven/Gradle/JUnit, to observe privilege boundaries. Pick a clean working directory and create the **exact structure**:

~~~text
lookup-lab/
  src/
    library.core/
      module-info.java
      demo/
        api/
          LibraryApi.java
        internal/
          Secret.java
          SameModuleProbe.java
    client.check/
      module-info.java
      demo/
        client/
          CrossModuleProbe.java
~~~

**Two modules with fixed names** `library.core` and `client.check`; module names do not have to match package names. To run the commands below, stand inside the `lookup-lab` directory.

### 4.1. `src/library.core/module-info.java`

~~~java
module library.core {
    exports demo.api;
    // demo.internal is not yet opened to client.check.
}
~~~

Only `demo.api` is `library.core`'s public API package. The module neither exports nor opens `demo.internal` externally in the first test.

### 4.2. `src/library.core/demo/internal/Secret.java`

~~~java
package demo.internal;

public final class Secret {
    private static String answer() {
        return "secret-ok";
    }
}
~~~

Class `Secret` is declared `public`, yet **its package is not exported** to other modules. Method `answer()` is `private static`; `private` does not become public just because the class name is loaded via `Class.forName`. The string `secret-ok` is an **illustrative** value, not real secret data.

### 4.3. `src/library.core/demo/internal/SameModuleProbe.java`

~~~java
package demo.internal;

import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodType;

public final class SameModuleProbe {
    public static String read() throws Throwable {
        var privileged = MethodHandles.privateLookupIn(
                Secret.class, MethodHandles.lookup());

        MethodHandle mh = privileged.findStatic(
                Secret.class,
                "answer",
                MethodType.methodType(String.class));

        return (String) mh.invokeExact();
    }
}
~~~

- Both `SameModuleProbe` and `Secret` reside **in the same module `library.core`**.
- `MethodHandles.lookup()` is called **inside class `SameModuleProbe`**, so the caller lookup holds original privileges in `library.core`.
- `privateLookupIn(Secret.class, caller)` is permitted to create a private lookup on `Secret`.
- `mh.invokeExact()` returns `String` with the **exact signature** `()String`. Casting `(String)` at the call site ensures `invokeExact` has the matching return type.
- The sample method declares `throws Throwable` because `MethodHandle.invokeExact` can throw `Throwable`. In real applications, handle exceptions according to contract rather than assuming every exception is an access error.

Although the two classes share a package in the example, **the same-module mechanism also applies when two classes reside in different packages of the same module**, provided the caller holds both `MODULE` and `PRIVATE`. Keep private access centralized in controlled locations rather than scattering `privateLookupIn` arbitrarily.

### 4.4. `src/library.core/demo/api/LibraryApi.java`

~~~java
package demo.api;

public final class LibraryApi {
    public static String visible() {
        return "public-ok";
    }

    public static String sameModule() throws Throwable {
        return demo.internal.SameModuleProbe.read();
    }
}
~~~

`LibraryApi.visible()` represents the public API that clients can call. `sameModule()` is **solely a bridge for this test** to observe the private lookup occurring inside `library.core`. It **intentionally returns** an illustrative value; in real systems, never use this design to expose secrets or internals merely because a private lookup can be created.

### 4.5. `src/client.check/module-info.java`

~~~java
module client.check {
    requires library.core;
}
~~~

`requires` allows `client.check` to read module `library.core`. This is an important condition for both public API calls and cross-module `privateLookupIn`. It **does not open** package `demo.internal` on its own.

### 4.6. `src/client.check/demo/client/CrossModuleProbe.java`

~~~java
package demo.client;

import demo.api.LibraryApi;

import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodType;

public final class CrossModuleProbe {
    public static void main(String[] args) throws Throwable {
        // (1) Public API in exported package.
        System.out.println("public=" + LibraryApi.visible());

        // (2) Private lookup performed INSIDE library.core.
        System.out.println(
                "sameModule=" + LibraryApi.sameModule());

        // (3) Client uses name to find class in non-exported package.
        Class<?> target = Class.forName(
                "demo.internal.Secret");

        try {
            // Caller in client.check, target in library.core.
            var privileged = MethodHandles.privateLookupIn(
                    target, MethodHandles.lookup());

            MethodHandle mh = privileged.findStatic(
                    target,
                    "answer",
                    MethodType.methodType(String.class));

            System.out.println(
                    "crossModule=" + (String) mh.invokeExact());

        } catch (IllegalAccessException ex) {
            // Catch only the expected access error; do not mask other errors.
            System.out.println("crossModule=DENIED");
        }
    }
}
~~~

Because the target package is not yet `opens`, `privateLookupIn` from `client.check` throws **`IllegalAccessException`** in the first run. The program **does not guess or print the full exception message** since messages can vary across JDK versions; it asserts only the expected outcome kind.

## 5. Compiling and running the negative test: package not opened

From the `lookup-lab` directory, run the following commands with **JDK 17+**. The single-line commands work in both **Bash and PowerShell** when `java`/`javac` are on `PATH`:

~~~bash
javac --release 17 --module-source-path src -d mods -m library.core,client.check

java --module-path mods -m client.check/demo.client.CrossModuleProbe
~~~

**Exact stdout verified on JDK 21:**

~~~text
public=public-ok
sameModule=secret-ok
crossModule=DENIED
~~~

Line-by-line explanation:

| Line | Call path | Conclusion |
| --- | --- | --- |
| `public=public-ok` | `client.check` calls `LibraryApi.visible()` in `exports`-ed package `demo.api` | Public contract works |
| `sameModule=secret-ok` | `LibraryApi` calls `SameModuleProbe.read()`; private lookup is created **inside `library.core`** | Same-module private lookup succeeds |
| `crossModule=DENIED` | `client.check` calls `privateLookupIn` for `Secret` in un-`opens`-ed `demo.internal` | Cross-module private lookup is blocked |

This is a **successful negative test**, not a build failure. The error is **intentionally caught and accurately asserted**; the JDK is enforcing encapsulation as expected.

### Why don't same-module and cross-module contradict each other?

In `SameModuleProbe`, the `Lookup` is created by a **class belonging to `library.core`**, and the target is also in that module. In `CrossModuleProbe`, the `Lookup` is created by a **class belonging to `client.check`**, while the target is in another module. Privileges **do not follow the thread** nor arbitrarily follow "who called the last method": a lookup's identity binds to the **class identified by the JVM when creating the capability**.

If you pass a full `Lookup` from the library to the client and let the client use it, **that can become dangerous capability delegation**. Never expose a public factory returning `MethodHandles.lookup()` or private lookups/handles unless the API design explicitly intends to authorize that behavior.

## 6. Positive test: opening the exact package to the exact module

### 6.1. Preferred approach when you control the library source

Replace the contents of `src/library.core/module-info.java` with:

~~~java
module library.core {
    exports demo.api;
    opens demo.internal to client.check;
}
~~~

`opens demo.internal to client.check;` is a **qualified open**: opening the exact internal package to **one specified module**, rather than opening every package or to every module.

Recompile the modules and run:

~~~bash
javac --release 17 --module-source-path src -d mods -m library.core,client.check
java --module-path mods -m client.check/demo.client.CrossModuleProbe
~~~

**Stdout:**

~~~text
public=public-ok
sameModule=secret-ok
crossModule=secret-ok
~~~

The only difference in the privilege mechanism: `library.core` has explicitly permitted `client.check` **deep reflection** into `demo.internal`. `requires library.core;` is still needed in the consuming module; `opens` alone does not replace module readability.

### 6.2. Testing via launcher override without modifying the descriptor

Keep the original `module-info.java` **without `opens`** (or recompile from the original descriptor), then run:

~~~bash
java --add-opens library.core/demo.internal=client.check --module-path mods -m client.check/demo.client.CrossModuleProbe
~~~

**Expected and verified stdout:**

~~~text
public=public-ok
sameModule=secret-ok
crossModule=secret-ok
~~~

`--add-opens library.core/demo.internal=client.check` opens the **exact package** to the **exact module** at runtime for that launch. It is an intentional diagnostic/deployment tool, not an automatic "grant all privileges" switch. In integration tests, it can be used to prove that the **cause of denial was module openness**.

**Recommendation:** when you own the library source and have a legitimate deep-access requirement, configuring `opens package to trusted.module` in the descriptor is usually easier to govern than setting `--add-opens` broadly across all environments. If the need is calling ordinary functionality, prefer adding or using a **stable public API** rather than opening internals.

### 6.3. Why is `exports` alone not enough?

If you change the descriptor to:

~~~java
module library.core {
    exports demo.api;
    exports demo.internal to client.check;
}
~~~

then `client.check` gains access to **public classes/public members** in `demo.internal`, yet **`privateLookupIn` on `Secret.answer()` is still denied** because the package is not `opens`. On JDK 21, this `exports`-only variant still prints:

~~~text
public=public-ok
sameModule=secret-ok
crossModule=DENIED
~~~

**Do not equate** "exported" with "opened for deep reflection." Similarly, `opens`-only **does not make `import demo.internal.Secret;` compile in client source code** when the package is not exported. The two keywords govern **two different access surfaces**.

## 7. Minimal privilege test matrix

With the source files above, keep `requires library.core` unchanged in `client.check` and vary **only the descriptor of `library.core`**.

| Configuration of `library.core` for `demo.internal` | Public API `demo.api` from client | `privateLookupIn` in same module | `privateLookupIn` from `client.check` |
| --- | --- | --- | --- |
| Neither `exports` nor `opens` on internal package | PASS | PASS | **DENIED** |
| `exports demo.internal to client.check;` | PASS | PASS | **DENIED** |
| `opens demo.internal to client.check;` | PASS | PASS | **PASS** |
| Both `exports` and `opens` internal to client | PASS | PASS | **PASS** |

Separate the test types:

- **Compile-time public API:** can import and call `demo.api.LibraryApi` thanks to `exports demo.api;`.
- **Runtime same-module private:** `SameModuleProbe` creates a private lookup; no need for the library to open the package to other modules.
- **Runtime cross-module private:** also tests `reads` and `opens`, covering positive/negative cases.
- **Negative compile test:** try importing `demo.internal.Secret` when the package has only `opens` and no `exports`; disallowing the import proves `opens` does not become a compile-time public API.
- **Negative runtime test:** keep internal `exports` while removing `opens`; public access and private access must stay distinct.

**Tests do not need to read actual confidential data.** Replace the private member with a harmless static marker like `"secret-ok"`, ensuring tests never leak secrets.

## 8. Deliberate verification using `Module` and `Lookup` APIs

When real-world tests encounter `IllegalAccessException`, before adding any privilege-opening option, **read the current state**.

### 8.1. From inside `CrossModuleProbe.main`

~~~java
// Illustrative snippet placed after obtaining Class<?> target.
Module callerModule = CrossModuleProbe.class.getModule();
Module targetModule = target.getModule();

System.out.println(
        "reads=" + callerModule.canRead(targetModule));
System.out.println(
        "opens=" + targetModule.isOpen(
                "demo.internal", callerModule));
System.out.println(
        "exports=" + targetModule.isExported(
                "demo.internal", callerModule));
~~~

With the initial descriptor, the expected output is:

~~~text
reads=true
opens=false
exports=false
~~~

When adding only `opens demo.internal to client.check;`, both `opens=true` **and** `exports=true` at runtime per the `Module.isExported(String, Module)` overload: a package opened to a caller is also considered exported to that caller in this runtime check. However, `opens` **does not replace** an `exports` declaration in `module-info.java`, so other modules still **cannot** `import demo.internal.*` at compile time with `opens` alone. Therefore, distinguish compile-time visibility from runtime package export/open status. When adding only `exports demo.internal to client.check;`, `exports=true` while `opens=false`. These values pinpoint **missing reads** versus **missing opens** instead of randomly trying JVM flags.

In real workflows, `Module.isOpen` and `isExported` reflect runtime state, including deliberate changes made via launcher/module APIs. They **do not replace** testing the actual `privateLookupIn`.

### 8.2. Inspecting lookup privileges

~~~java
MethodHandles.Lookup caller = MethodHandles.lookup();

boolean hasPrivate =
        (caller.lookupModes()
                & MethodHandles.Lookup.PRIVATE) != 0;
boolean hasModule =
        (caller.lookupModes()
                & MethodHandles.Lookup.MODULE) != 0;

System.out.println("privateMode=" + hasPrivate);
System.out.println("moduleMode=" + hasModule);
~~~

This snippet sits inside a method. `lookupModes()` returns mode bits; on a normal original lookup in an application class calling `MethodHandles.lookup()`, both conditions are true. **Those two bits alone are not enough** to access private members of another module: `reads` and `opens` are still required.

Modern JDKs also provide `hasFullPrivilegeAccess()`. Use this method to check capability where appropriate, yet do not equate "current full-privilege lookup" with "automatic private access to any target."

### 8.3. Do not use `publicLookup()` to request private privileges

~~~java
// Snippet inside a method; target is an already-located Class<?>.
try {
    MethodHandles.privateLookupIn(
            target, MethodHandles.publicLookup());
} catch (IllegalAccessException expected) {
    System.out.println("publicLookup=DENIED");
}
~~~

`publicLookup()` carries only restricted public privilege (with `UNCONDITIONAL`), lacking `MODULE` and `PRIVATE`. It cannot act as a sufficiently privileged caller for `privateLookupIn`, **even when the package is already opened**. Thus you cannot swap `MethodHandles.lookup()` for `publicLookup()` merely to "fix" an access error.

### 8.4. `Lookup.in(...)` and `dropLookupMode(...)` do not elevate privileges

- `lookup.in(Target.class)` switches the *lookup class* per rules and can **lose** `PRIVATE`/`PACKAGE`/`MODULE` privileges, especially when crossing into a different package or module. It **never** self-elevates to private target access.
- `lookup.dropLookupMode(MethodHandles.Lookup.PRIVATE)` intentionally reduces privileges; afterward it is no longer a caller with full `PRIVATE` to use in `privateLookupIn`.
- `lookup.dropLookupMode(MethodHandles.Lookup.MODULE)` strips multiple module-dependent capabilities, not just a single independent bit.
- `privateLookupIn` from module `M1` to `M2` returns a lookup with `PRIVATE` for the target **yet without `MODULE`**; that object cannot be reused to request another private lookup via `privateLookupIn` as if it were a fresh full-privilege lookup.

**Capability principle:** Java provides operations to *reduce* privileges and conditionally delegate, never allowing a weak lookup to turn itself into a strong lookup merely by renaming the lookup class.

## 9. Diagnosing errors: privilege error or name/method error?

Not every error in the `findStatic → invokeExact` chain is a module error.

| Error/symptom | Common cause | Check |
| --- | --- | --- |
| `IllegalAccessException` at `privateLookupIn` | Caller lacks `MODULE`/`PRIVATE`, M1 does not read M2, or target package not `opens` | `lookupModes`, `Module.canRead`, `Module.isOpen` |
| `IllegalAccessException` at `findStatic` | Lookup not permitted to access class/member in context | Check class/public/private/package and the lookup privileges in use |
| `NoSuchMethodException` | Wrong name, `static`/instance, parameter types, or return type in `MethodType` | Compare exact signature; do not arbitrarily change module opens |
| `ClassNotFoundException` at `Class.forName` | Wrong class name, module/path/loader lacks target | Check module path, module graph, and class name |
| `WrongMethodTypeException` at `invokeExact` | Call-site type does not **exactly** match `MethodHandle.type()` | Use exact cast/`MethodType` or `invoke` with permitted conversions |
| `IllegalArgumentException` at `privateLookupIn` | `targetClass` is primitive/void/array, or argument invalid per API | Choose the proper target class kind |
| Compile `package ... is not visible` | Target package not exported to compiling module | Use public/exported API or stop importing internal package |
| Test differs between classpath and module-path runs | One run in unnamed module, another in named modules | Use `--module-path` and `-m` consistently |

**In the sample program, catch only `IllegalAccessException`** on the cross-module private lookup. Writing `catch (Exception ignored) { System.out.println("DENIED"); }` could falsely mark a missing file/module, mismatched signature, or business error as PASS. A good negative test must **accept only the exact expected error type**, letting any other error fail the test.

### Separate test within the same module

If you try to use:

~~~java
// Snippet in SameModuleProbe, not part of the runnable file.
MethodHandles.lookup().findStatic(
        Secret.class, "answer",
        MethodType.methodType(String.class));
~~~

then you are requesting a private method of **another** class using `SameModuleProbe`'s own lookup. Do not assume this call is allowed merely because the two classes are in the same package/module. Use `privateLookupIn(Secret.class, ...)` as in the complete program to express the private-access boundary clearly.

### Case of "different package yet same module"

In JPMS, **module boundaries and package boundaries are independent**. Classes in different packages within `library.core` are still permitted to access **public types of the same module** under the `MODULE` mode, without internal `exports`. When a **private member** of another class is needed, use `privateLookupIn` from a full lookup; do not confuse it with direct private access to every class in the module.

## 10. Strong encapsulation in modern JDKs

Since **JDK 17**, JDK internals have been strongly encapsulated under **JEP 403**. Attempting to access JDK internal packages via reflection/MethodHandles is **not permitted by default** merely because an application used to run on older JDKs.

- `--illegal-access` is an **obsolete option**: Java 17+ does not use it to open access. Do not include it in modern test workflows.
- `--add-exports module/package=target` grants access to **public types/members** within the specified scope; it is **not** a substitute for `opens` when the goal is deep reflection into private members.
- `--add-opens module/package=target` opens **runtime reflective access** for target. Use minimal scope and document it; do not open `java.base/*` wholesale to mask design flaws.
- `setAccessible(true)` from the reflection API also cannot bypass module boundaries on its own; when blocked, it can throw `InaccessibleObjectException`. With `MethodHandles.privateLookupIn`, insufficient privilege is reported via **`IllegalAccessException`**.
- If a framework/library needs access to private fields of a module you own, consider providing **qualified opens** specifically for that framework; if the need can be met via a public API, do not open internal packages.

**Security clause:** Granting a private lookup to another module is **deep delegation**. The Javadoc notes that such a lookup can define classes in the target's runtime package under certain mechanisms, so `opens`-ing a package to another module must be weighed as a privilege-granting decision, not merely a trick to make tests pass.

## 11. Automated test plan for CI

To avoid manual testing that only eyes the console, structure tests into **two controlled configurations**:

**Case A — DENY by default**

- `library.core`'s descriptor has only `exports demo.api;`.
- Compile both modules on `--module-source-path`.
- Run `client.check/demo.client.CrossModuleProbe` **without** `--add-opens`.
- Assert exit code 0 **and** exact three-line stdout:
  `public=public-ok`, `sameModule=secret-ok`, `crossModule=DENIED`.
- Do not catch broad exceptions that cause tests to pass falsely.

**Case B — intentional ALLOW**

- Keep application source unchanged; add `opens demo.internal to client.check;` in the descriptor **or** pass the exact `--add-opens` at launch.
- Recompile if changing the descriptor; with the launcher override, source edits are unnecessary.
- Assert exit code 0 **and** `crossModule=secret-ok`.
- If still DENIED, use `Module.canRead`/`isOpen` and the original exception to diagnose rather than immediately adding a broader `opens ...`.

**Case C — EXPORT only, no OPEN**

- Try `exports demo.internal to client.check;` **without** `opens`.
- Assert the client still **cannot** create a private lookup to call `Secret.answer()`.
- Use this case to prevent regressions when someone confuses exports with opens.

**Case D — degraded caller capability**

- Call `privateLookupIn(target, MethodHandles.publicLookup())` or pass a lookup after `dropLookupMode(PRIVATE)`.
- Even with the target package opened, the API still denies private lookup because the caller lacks capability.
- Catch the exact `IllegalAccessException` and verify no unintended private privilege was granted.

### Principles for stable tests

1. **Do not assert exact exception message text**: access messages can change between JDK 17/21/25; assert the exception type and privilege outcome.
2. **Do not accidentally run on the classpath**: named-module boundaries require `module-info.java`, `--module-path`, and `-m`.
3. **Do not place this test in the same module as the target** when testing cross-module DENY; otherwise it may PASS due to being same-module without you realizing.
4. **Do not put overly broad `opens` in the baseline configuration**: there must be a genuine negative case.
5. **Do not inadvertently share a privileged lookup** from the library into the test client: doing so measures delegated privilege rather than the client's native privilege.
6. **Each case needs an isolated environment**: if adding `--add-opens` via launcher in one case, do not let that flag leak into the DENY case through `JAVA_TOOL_OPTIONS` or CI config.
7. **Record JDK version, module descriptors, and launcher args** alongside test results for reproducibility.

### Suggested Bash test harness

~~~bash
# Case A, descriptor without opens:
javac --release 17 --module-source-path src -d mods -m library.core,client.check
java --module-path mods -m client.check/demo.client.CrossModuleProbe

# Case B, same compiled modules with runtime override:
java --add-opens library.core/demo.internal=client.check \
  --module-path mods -m client.check/demo.client.CrossModuleProbe
~~~

These commands represent **integration test behavior**; to assert automatically, a JUnit/Gradle/Maven test task can launch a fresh JVM process for each case and compare stdout and exit code. Avoid reusing a JVM that already opened a module via runtime APIs for the DENY case.

## 12. Lookup privilege review checklist

- [ ] Identify the **lookup class** actually calling `MethodHandles.lookup()` and its module.
- [ ] Identify the **target class/package/module** and Java visibility of the member.
- [ ] Confirm tests run as **named modules on the module path**, not all on the classpath.
- [ ] Check `requires` / `canRead` between caller module and target module.
- [ ] Distinguish `exports` for public API from `opens` for deep reflection.
- [ ] Same module: caller has sufficient `MODULE` + `PRIVATE` capability if calling `privateLookupIn`.
- [ ] Cross-module: requires **`reads` + `opens package to caller`**, not just `exports`.
- [ ] DENY and ALLOW tests are configured as **two distinct setups**, without accidentally inherited launcher flags.
- [ ] Know that `publicLookup()` and `Lookup.in()` are not shortcuts to elevate private access.
- [ ] Catch only `IllegalAccessException` for negative permission tests; let other errors fail the test.
- [ ] Test exact `findStatic`/`MethodType` signature and `invokeExact` typing.
- [ ] Do not use `--illegal-access` or legacy JDK internals.
- [ ] Do not open internal packages unconditionally in production just because a test failed.
- [ ] Do not leak full-power lookups or private method handles to untrusted code.
- [ ] Record JDK version, module descriptors, JVM args, and test results.

## 13. Self-practice exercises

1. Keep the initial descriptor (no opens) and predict the three lines of stdout. Explain why `sameModule=secret-ok` while `crossModule=DENIED`.
2. Add `opens demo.internal to client.check;` and recompile. Why does only the `crossModule` line change?
3. Keep `exports demo.api;` yet **remove `requires library.core;`** from the client. Does `import demo.api.LibraryApi;` still compile? Why?
4. Add only `exports demo.internal to client.check;`. Predict the private lookup outcome. Verify whether exports enables deep reflection.
5. Try changing `MethodType.methodType(String.class)` to `MethodType.methodType(int.class)`. Distinguish failure to find a matching method from missing privilege.
6. Replace `MethodHandles.lookup()` in the cross-module probe with `publicLookup()`. Once `opens` is present, does `privateLookupIn` succeed?
7. Create `Lookup weak = MethodHandles.lookup().dropLookupMode(MethodHandles.Lookup.PRIVATE);`. Try `privateLookupIn(target, weak)` and explain why it fails.
8. Add prints for `Module.canRead`, `isOpen`, and `isExported` on caller/target; compare baseline, qualified opens, and qualified exports configurations.
9. Change `module library.core { exports demo.api; opens demo.internal to client.check; }` to `open module library.core { exports demo.api; }`, and explain why the second form has broader privilege scope and higher risk.
10. Write an integration test launching **two fresh Java processes**: one without `--add-opens` and one with the exact override; assert outputs, exit codes, and absence of unexpected errors.
11. Move `SameModuleProbe` to **another package in the same module** and update necessary imports. Does `privateLookupIn` still succeed with adequate privileges?
12. Explain why loading `Class.forName("demo.internal.Secret")` does not mean the program has permission to read `Secret.answer()`.

## 14. Current standard documentation

- [Oracle Java SE 25 – MethodHandles.Lookup](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): access modes, cross-module lookup, `Lookup.in`, `dropLookupMode`, and `hasFullPrivilegeAccess`.
- [Oracle Java SE 25 – MethodHandles.privateLookupIn](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.html#privateLookupIn(java.lang.Class,java.lang.invoke.MethodHandles.Lookup)): requirement for caller `MODULE` + `PRIVATE`, module readability rules, and package opens.
- [Oracle Java SE 25 – Module](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Module.html): `canRead`, `isExported`, `isOpen`.
- [Oracle Java SE 17 – MethodHandles.Lookup](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): reference for API present in the Java 17 baseline.
- [OpenJDK JEP 403 – Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403): changes strengthening protection of JDK internals since Java 17.
- [Dev.java – Strong Encapsulation](https://dev.java/learn/modules/strong-encapsulation/): distinguishing exports/opens, significance of named modules, and launcher overrides.

**Remember:** `MethodHandles.Lookup` is a **privilege granted by the JVM per caller class**, not a command to bypass access control. **Within the same module**, a full lookup can use `privateLookupIn` to obtain private access to a target; **across modules**, you must have **module readability + opening the exact package**. `exports` serves public APIs, while `opens` serves runtime deep reflection. Reliable testing requires both **DENY before opening** and **PASS after opening**, run via the module path and asserting the exact error type — never "fixing" it with obsolete Java mechanisms.