# Creating a Pair of Named Module Fixtures to Compare Reflection Permissions and `privateLookupIn()`

> **Scope:** **Integrated Practice** chapter of module `JAVA_VERSION_JAVA18`. Java 18 introduces JEP 416 (reimplementing core reflection with method handles), yet the public contracts of `java.lang.reflect`, `java.lang.invoke.MethodHandles`, and the Java Platform Module System (JPMS) continue to govern access control on modern JDKs. This exercise builds **two runnable named modules** to compare public reflection, deep reflection, and `MethodHandles.privateLookupIn()`. Only current APIs are used; it does not rely on JDK internal classes or broad encapsulation-breaking flags.

## 1. Exercise Objectives

After this exercise, learners will be able to:

1. Create a **target module** `lab.vault` and a **verification module** `lab.probe`.
2. Distinguish `requires`, `exports`, and `opens` in JPMS access checks.
3. Use reflection to locate public/private methods and distinguish **retrieving metadata** from **permission to invoke a method**.
4. Observe `IllegalAccessException`, `InaccessibleObjectException`, and the return value of `trySetAccessible()` when a package is not opened.
5. Verify that `MethodHandles.privateLookupIn()` succeeds only when the caller lookup has sufficient privileges, the caller module reads the target module, and the target package is opened to the caller.
6. Run **two configurations** on JDK 18+: Fixture A with `exports` only, and Fixture B adding qualified `opens` to module `lab.probe`.
7. Recognize that access checks occur at **different stages** for reflection versus method handles.

Outputs to verify include: module names, module readability, `exports/opens` status, public method invocation, `trySetAccessible` result, and ability to obtain a private method handle.

## 2. Two-Named-Module Model

We use exactly **two named modules**:

| Module | Role | Required Configuration |
|---|---|---|
| `lab.vault` | Contains `lab.vault.api.Vault` with a public method and a private method. | `exports lab.vault.api`; Fixture B adds `opens lab.vault.api to lab.probe`. |
| `lab.probe` | Contains `lab.probe.Main` to test reflection and method handles. | `requires lab.vault` to read the target module and use its public API. |

Dependency diagram:

~~~text
                      requires lab.vault
       ┌─────────────────────────────────────┐
       │                                     ▼
┌──────────────┐                     ┌──────────────┐
│  lab.probe   │                     │  lab.vault   │
│ Main.java    │                     │ Vault.java   │
│              │                     │              │
│ Reflection   │── public API ──────▶│ label()      │
│ MethodHandles│                     │              │
│              │── deep reflection ─▶│ reveal()     │
└──────────────┘    requires opens   │ private      │
                                     └──────────────┘
~~~

These are two **true named modules in `module-info.java`**, not two packages in the same unnamed module. This distinction matters because JPMS enforces encapsulation boundaries per module.

### Why Are Both `exports` and `opens` Needed?

- `exports lab.vault.api` makes **public types and public members** of the package accessible to modules reading `lab.vault`.
- `opens lab.vault.api to lab.probe` grants **deep reflection** access to that package specifically from module `lab.probe`, subject to API rules.
- `exports` does **not** automatically allow invoking private methods via reflection.
- `opens` does **not** turn private methods into public methods or automatically bypass access checks on every operation.
- `requires lab.vault` makes `lab.probe` **read** the target module; this is also a prerequisite for `privateLookupIn` across two named modules.

This fixture intentionally keeps `exports` in both configurations so **public access always succeeds**. When comparing, we toggle only whether the **package is opened for deep reflection**, without changing class names, Java code, or the tested methods.

## 3. Preparing the Project Structure

Create the files under an isolated practice directory, such as `named-module-access-lab`:

~~~text
named-module-access-lab/
├── src/
│   ├── lab.vault/
│   │   ├── module-info.java
│   │   └── lab/
│   │       └── vault/
│   │           └── api/
│   │               └── Vault.java
│   └── lab.probe/
│       ├── module-info.java
│       └── lab/
│           └── probe/
│               └── Main.java
└── mods/                       # build directory, created during compilation
    ├── closed/
    └── opened/
~~~

Separating `src/lab.vault` and `src/lab.probe` by module name lets `javac --module-source-path src` recognize which module owns each source file.

**Requirement:** Use JDK **18 or later** with `java` and `javac` supporting JPMS. No Gradle, Maven, third-party libraries, or preview flags are needed. Do not run on the classpath to verify module permissions: moving to the unnamed module changes deep-reflection rules and invalidates the test objective.

## 4. Fixture A: Target Module with `exports` Only, No `opens`

File `src/lab.vault/module-info.java`:

~~~java
module lab.vault {
    exports lab.vault.api;
}
~~~

This module allows external applications to import public classes from `lab.vault.api`. It does **not** open the package to module `lab.probe` for deep reflection.

File `src/lab.vault/lab/vault/api/Vault.java`:

~~~java
package lab.vault.api;

public final class Vault {

    private final String secret = "fixture-only";

    public String label() {
        return "public:ok";
    }

    private String reveal() {
        return "private:" + secret;
    }
}
~~~

The class is intentionally minimal:

- `Vault` is public and resides in an `exported` package.
- `label()` is a public instance method: callers in other modules can invoke it directly, via reflection, or via a public method handle.
- `reveal()` is a private instance method: callers in other modules **cannot** invoke it without deep-reflection access.
- `secret` is a private field, allowing the test to extend to `Field`.
- The string `fixture-only` is test data, **not** a real secret. Never store real tokens or passwords in fixtures.

File `src/lab.probe/module-info.java`:

~~~java
module lab.probe {
    requires lab.vault;
}
~~~

Do not declare `opens` in module `lab.probe`. That module is the **caller**; the package that must be opened belongs to **the target module `lab.vault`**. Placing `opens` in the wrong module is a very common mistake.

## 5. Shared Verification Program for Both Configurations

File `src/lab.probe/lab/probe/Main.java`:

~~~java
package lab.probe;

import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.reflect.Field;
import java.lang.reflect.InaccessibleObjectException;
import java.lang.reflect.Method;
import lab.vault.api.Vault;

public final class Main {

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) throws Throwable {
        Vault target = new Vault();

        Module targetModule = Vault.class.getModule();
        Module callerModule = Main.class.getModule();

        boolean readable = callerModule.canRead(targetModule);
        boolean exported = targetModule.isExported(
                "lab.vault.api", callerModule);
        boolean opened = targetModule.isOpen(
                "lab.vault.api", callerModule);

        System.out.println("TARGET_MODULE=" + targetModule.getName());
        System.out.println("CALLER_MODULE=" + callerModule.getName());
        System.out.println("READS_TARGET=" + readable);
        System.out.println("EXPORTED_TO_CALLER=" + exported);
        System.out.println("OPEN_TO_CALLER=" + opened);

        check(readable, "lab.probe must read lab.vault");
        check(exported, "The target public package must be exported");

        // 1. Public reflection always succeeds in both fixtures.
        Method publicMethod = Vault.class.getMethod("label");
        String publicResult = (String) publicMethod.invoke(target);
        System.out.println("PUBLIC_REFLECTION=" + publicResult);
        check("public:ok".equals(publicResult),
                "Unexpected public reflection result");

        // 2. Public MethodHandle also succeeds.
        MethodHandle publicHandle = MethodHandles.lookup().findVirtual(
                Vault.class, "label",
                MethodType.methodType(String.class));

        String publicHandleResult =
                (String) publicHandle.invokeExact(target);
        System.out.println("PUBLIC_HANDLE=" + publicHandleResult);
        check("public:ok".equals(publicHandleResult),
                "Unexpected public handle result");

        // 3. Discovering private metadata does NOT imply permission to invoke.
        Method privateMethod = Vault.class.getDeclaredMethod("reveal");
        System.out.println("PRIVATE_METADATA=" + privateMethod.getName());

        try {
            privateMethod.invoke(target);
            throw new AssertionError(
                    "Private invoke should fail before suppressing access");
        } catch (IllegalAccessException expected) {
            System.out.println(
                    "PRIVATE_WITHOUT_OVERRIDE=IllegalAccessException");
        }

        // 4. trySetAccessible: false without opens; true with opens.
        Method soft = Vault.class.getDeclaredMethod("reveal");
        boolean accessible = soft.trySetAccessible();
        System.out.println("TRY_SET_ACCESSIBLE=" + accessible);
        check(accessible == opened,
                "Reflection access does not match opens fixture");

        if (accessible) {
            String privateValue = (String) soft.invoke(target);
            System.out.println("PRIVATE_REFLECTION=" + privateValue);
            check("private:fixture-only".equals(privateValue),
                    "Unexpected private reflection result");
        } else {
            System.out.println("PRIVATE_REFLECTION=DENIED");
        }

        // 5. setAccessible(true) throws InaccessibleObjectException when blocked.
        Method strict = Vault.class.getDeclaredMethod("reveal");
        boolean inaccessible = false;
        try {
            strict.setAccessible(true);
            System.out.println("SET_ACCESSIBLE=SUCCESS");
        } catch (InaccessibleObjectException expected) {
            inaccessible = true;
            System.out.println(
                    "SET_ACCESSIBLE=InaccessibleObjectException");
        }
        check(inaccessible != opened,
                "Unexpected setAccessible result");

        // 6. Private fields follow the same opens rule.
        Field secretField = Vault.class.getDeclaredField("secret");
        boolean fieldAccessible = secretField.trySetAccessible();
        System.out.println("PRIVATE_FIELD_ACCESS=" + fieldAccessible);
        check(fieldAccessible == opened,
                "Field access does not match opens fixture");

        if (fieldAccessible) {
            System.out.println(
                    "PRIVATE_FIELD_VALUE=" + secretField.get(target));
        }

        // 7. publicLookup lacks MODULE+PRIVATE, even when the package is opened.
        try {
            MethodHandles.privateLookupIn(
                    Vault.class, MethodHandles.publicLookup());
            throw new AssertionError(
                    "publicLookup must not gain private privileges");
        } catch (IllegalAccessException expected) {
            System.out.println(
                    "PUBLIC_LOOKUP_FOR_PRIVATE=IllegalAccessException");
        }

        // 8. Lookup created in Main has full initial privileges.
        try {
            MethodHandles.Lookup privateLookup =
                    MethodHandles.privateLookupIn(
                            Vault.class, MethodHandles.lookup());

            check(opened,
                    "privateLookupIn should not succeed without opens");

            System.out.println("PRIVATE_LOOKUP=SUCCESS");

            // Across modules, the resulting lookup drops MODULE mode.
            boolean hasModuleMode =
                    (privateLookup.lookupModes()
                            & MethodHandles.Lookup.MODULE) != 0;
            System.out.println("RESULT_LOOKUP_HAS_MODULE=" + hasModuleMode);
            check(!hasModuleMode,
                    "Cross-module private lookup should lose MODULE mode");

            MethodHandle privateHandle = privateLookup.findVirtual(
                    Vault.class, "reveal",
                    MethodType.methodType(String.class));

            String result = (String) privateHandle.invokeExact(target);
            System.out.println("PRIVATE_HANDLE=" + result);
            check("private:fixture-only".equals(result),
                    "Unexpected private handle result");

        } catch (IllegalAccessException expected) {
            check(!opened,
                    "privateLookupIn failed even though package is open");
            System.out.println("PRIVATE_LOOKUP=IllegalAccessException");
        }
    }
}
~~~

**Test design notes:**

- `Module.canRead`, `Module.isExported`, and `Module.isOpen` report the exact JPMS relationships of the **two running modules**, rather than guessing from folder names.
- `getDeclaredMethod("reveal")` retrieves private metadata even when the package is closed; the initial `invoke` call still lacks permission.
- `trySetAccessible()` and `setAccessible(true)` are called on **two separate `Method` instances**, preventing an earlier access override from skewing the subsequent test case.
- `privateLookupIn` receives `MethodHandles.lookup()` created inside `Main`, which initially holds `MODULE` and `PRIVATE` modes; by contrast, `publicLookup()` lacks these modes.
- `privateLookupIn` throws `IllegalAccessException` when the package is not `opened`, even though public methods of the class remain accessible.
- When a private lookup succeeds across two named modules, the resulting lookup retains private access on the target yet **loses `MODULE` mode**, per the cross-module contract.
- `invokeExact(target)` succeeds because the private handle created via `findVirtual` has exact type `(Vault)String` and the call site returns `String`.
- The `check` assertions prevent false positives if module packaging or JVM settings differ from the expected fixture.

## 6. Compiling and Running Fixture A: `exports`-Only

From `named-module-access-lab`, on **Windows PowerShell**:

~~~powershell
New-Item -ItemType Directory -Force -Path mods/closed | Out-Null

javac --module-source-path src --module lab.vault,lab.probe -d mods/closed

java --module-path mods/closed --module lab.probe/lab.probe.Main
~~~

On Linux/macOS, replace the directory-creation line with:

~~~shell
mkdir -p mods/closed
~~~

The `javac` and `java` commands are identical across all three OSes because `--module-path` points to **a single** directory.

Expected output:

~~~text
TARGET_MODULE=lab.vault
CALLER_MODULE=lab.probe
READS_TARGET=true
EXPORTED_TO_CALLER=true
OPEN_TO_CALLER=false
PUBLIC_REFLECTION=public:ok
PUBLIC_HANDLE=public:ok
PRIVATE_METADATA=reveal
PRIVATE_WITHOUT_OVERRIDE=IllegalAccessException
TRY_SET_ACCESSIBLE=false
PRIVATE_REFLECTION=DENIED
SET_ACCESSIBLE=InaccessibleObjectException
PRIVATE_FIELD_ACCESS=false
PUBLIC_LOOKUP_FOR_PRIVATE=IllegalAccessException
PRIVATE_LOOKUP=IllegalAccessException
~~~

### How to Read the Results

- `READS_TARGET=true`: `requires lab.vault` is in effect.
- `EXPORTED_TO_CALLER=true`: the caller module can use the package's public API.
- `OPEN_TO_CALLER=false`: the package does not allow deep reflection by the caller module.
- Public reflection and public method handles **succeed**.
- `getDeclaredMethod` still locates the private method.
- Private invocation without access override **fails**.
- `trySetAccessible` returns `false`; `setAccessible(true)` throws `InaccessibleObjectException`.
- `privateLookupIn` throws `IllegalAccessException`. This is an **access error**, not `NoSuchMethodException`, because `reveal()` exists.

In this fixture, **`exports` is not enough to open private members**.

## 7. Fixture B: Opening the Right Package to the Right Module

We want to compare against **the same two modules and the same `Vault`/`Main` code**, changing only one factor: package `lab.vault.api` is opened to `lab.probe`.

There are two ways to do this, serving different purposes.

### Option B1 — Quick Check via Runtime Flag `--add-opens`

Keep the files and `mods/closed` output from Fixture A untouched and launch a **new JVM**:

~~~powershell
java --module-path mods/closed --add-opens lab.vault/lab.vault.api=lab.probe --module lab.probe/lab.probe.Main
~~~

This flag means **open package `lab.vault.api` of module `lab.vault` to module `lab.probe` for this process**. It is a diagnostic and testing mechanism supported on modern JDKs; it does not imply opening packages arbitrarily in production is recommended.

### Option B2 — Explicit `opens` Declaration in `module-info.java`

In the test project, update `src/lab.vault/module-info.java` to:

~~~java
module lab.vault {
    exports lab.vault.api;
    opens lab.vault.api to lab.probe;
}
~~~

Keep `src/lab.probe/module-info.java` unchanged:

~~~java
module lab.probe {
    requires lab.vault;
}
~~~

Compile into a **separate** `mods/opened` directory so the closed build is not overwritten:

~~~powershell
New-Item -ItemType Directory -Force -Path mods/opened | Out-Null

javac --module-source-path src --module lab.vault,lab.probe -d mods/opened

java --module-path mods/opened --module lab.probe/lab.probe.Main
~~~

The run command no longer needs `--add-opens`; package-open access is declared in the target module's descriptor.

Both B1 and B2 yield the expected output:

~~~text
TARGET_MODULE=lab.vault
CALLER_MODULE=lab.probe
READS_TARGET=true
EXPORTED_TO_CALLER=true
OPEN_TO_CALLER=true
PUBLIC_REFLECTION=public:ok
PUBLIC_HANDLE=public:ok
PRIVATE_METADATA=reveal
PRIVATE_WITHOUT_OVERRIDE=IllegalAccessException
TRY_SET_ACCESSIBLE=true
PRIVATE_REFLECTION=private:fixture-only
SET_ACCESSIBLE=SUCCESS
PRIVATE_FIELD_ACCESS=true
PRIVATE_FIELD_VALUE=fixture-only
PUBLIC_LOOKUP_FOR_PRIVATE=IllegalAccessException
PRIVATE_LOOKUP=SUCCESS
RESULT_LOOKUP_HAS_MODULE=false
PRIVATE_HANDLE=private:fixture-only
~~~

**Key observations:**

1. `PRIVATE_WITHOUT_OVERRIDE` is still `IllegalAccessException`: `opens` does not make a private method public; reflection can invoke it only after **enabling** access suppression via `trySetAccessible` or `setAccessible(true)`.
2. `PUBLIC_LOOKUP_FOR_PRIVATE` is still denied: opening a package does not elevate the privileges of `MethodHandles.publicLookup()`.
3. `PRIVATE_LOOKUP=SUCCESS` proves the caller holds a full-privilege initial lookup, reads the target module, and the target module opened the package to the caller.
4. `RESULT_LOOKUP_HAS_MODULE=false`: the lookup "teleported" from `lab.probe` into `lab.vault` via `privateLookupIn` drops `MODULE` mode; it cannot continue hopping indefinitely to obtain private lookups in a third module.

**Design recommendation:** When you control the module source, use `opens package.name to trusted.consumer` rather than relying long-term on runtime flags. Avoid unrestricted `open module` declarations when an application only needs to open one package to one specific consumer.

## 8. Comparison Matrix Between the Two Fixtures

| Operation | A: `exports` Only | B: `exports` + `opens` to `lab.probe` |
|---|---|---|
| `requires lab.vault` / `canRead` | Reads target module. | Reads target module. |
| Public `Vault` and `label()` | Accessible. | Accessible. |
| `Class.getDeclaredMethod("reveal")` | Finds metadata. | Finds metadata. |
| Private `Method.invoke` before enabling accessible | `IllegalAccessException`. | `IllegalAccessException`. |
| `Method.trySetAccessible()` | `false`. | `true`. |
| `Method.setAccessible(true)` | `InaccessibleObjectException`. | Succeeds. |
| `Field.trySetAccessible()` on private field | `false`. | `true`. |
| `privateLookupIn(Vault.class, publicLookup())` | `IllegalAccessException`. | `IllegalAccessException`. |
| `privateLookupIn(Vault.class, lookup())` from `Main` | `IllegalAccessException`. | Succeeds. |
| `privateLookup.findVirtual(... "reveal")` | Cannot obtain private lookup. | Returns private method handle. |
| `privateHandle.invokeExact(target)` | No handle to invoke. | Returns `private:fixture-only`. |

This matrix lets learners **formulate a hypothesis and verify it with both reflection and method handles**, instead of looking at a single isolated exception.

## 9. Distinguishing Failures by Stage and API

A key takeaway from this exercise is that **the same permission root cause** manifests differently across the two APIs.

| Stage | API | Behavior When Permission Is Missing |
|---|---|---|
| Retrieve metadata | `Class.getDeclaredMethod("reveal")` | Can still obtain `Method`; does not execute the private method. |
| Reflective call without suppression | `Method.invoke(target)` | `IllegalAccessException`. |
| Attempt to enable accessible without throwing standard access error | `Method.trySetAccessible()` | Returns `false`. |
| Request accessible directly | `Method.setAccessible(true)` | `InaccessibleObjectException` when access cannot be opened. |
| Cross-module private lookup | `MethodHandles.privateLookupIn(...)` | `IllegalAccessException` if access conditions are not met. |
| Create handle for private member | `privateLookup.findVirtual(...)` | Only possible once a sufficiently privileged lookup exists. |
| Invoke obtained handle | `MethodHandle.invokeExact(...)` | Checks `MethodType` at the call site; does not repeat standard access checks. |

### Distinguishing Non-Module-Permission Errors

- `NoSuchMethodException`: member name or signature does not exist for the lookup query. In this fixture, `reveal()` **does exist**, so the root cause is not a missing method.
- `WrongMethodTypeException`: the method handle exists, yet the `invokeExact` call-site descriptor mismatches—for instance casting the return type to `Object` when the handle returns `String`.
- `InvocationTargetException`: reflection successfully invoked the method, but **the method body** threw a throwable; not an `opens` failure.
- `ClassCastException` or `NullPointerException` from an adapter: argument/casting issue during invocation, not a `privateLookupIn` failure.

When debugging, ask: "Did we obtain the `Method` or `MethodHandle` yet? At which step was access denied?" Avoid changing method names when the module descriptor is the issue, and avoid adding `opens` when the issue is a mismatched `MethodType`.

## 10. Common Fixture Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Omitting `module-info.java` | Runs on classpath; does not properly test JPMS named modules. | Create both module descriptors. |
| Putting `opens` in `lab.probe` instead of `lab.vault` | Fails to open the package holding the private member. | Declare it in the module **that owns the package**. |
| Using only `exports` and expecting private member access | `trySetAccessible` returns `false`, `privateLookupIn` fails. | Add `opens ... to lab.probe` if genuinely required. |
| Omitting `requires lab.vault` in caller | Caller does not read target module and direct imports fail to compile. | Declare `requires lab.vault`. |
| Omitting `exports lab.vault.api` while importing `Vault` | Compile-time or public API access failure. | Keep exports to isolate deep-reflection testing. |
| Passing `publicLookup()` to `privateLookupIn` | Lacks `MODULE` and `PRIVATE` modes. | Use `MethodHandles.lookup()` created in an adequately privileged caller. |
| Trying `lookup.in(Vault.class)` to escalate privileges | `Lookup.in` does not grant private privileges. | Use `privateLookupIn` when opens/reads and caller privileges hold. |
| Calling `Method.invoke` before enabling accessible and expecting success after `opens` | `opens` does not remove the `private` modifier. | Enable accessible on the reflected `Method` when policy permits. |
| Accidentally launching Fixture A with `--add-opens` | Fixture A becomes "opened", no longer serving as baseline. | Run A with an isolated command lacking extra flags. |
| Recompiling target without separating output directories | Old classes or module descriptors mix together. | Use separate `mods/closed` and `mods/opened`. |
| Changing return type in `invokeExact` | `WrongMethodTypeException`, unrelated to JPMS. | Match receiver, parameter types, and return type. |
| Opening entire modules or packages unnecessarily | Widens deep-reflection access and weakens encapsulation. | Scope `opens` to the specific package and trusted module. |

One security boundary to remember: `privateLookupIn` produces a lookup capable of accessing private members within the permitted scope; **never hand that lookup or private method handle to untrusted code**. Once a capability has been created, `asType`/`bindTo` does not strip its underlying access rights to the target member from a security standpoint.

## 11. Advanced: Separating "Opening a Package" from "Unlocking a Member"

In Fixture B, two decision layers exist:

1. **Module policy:** `lab.vault` opens the package to `lab.probe` (via module descriptor or a scoped runtime option).
2. **Per-API action:** reflection must enable `accessible` on the `Method` or `Field`; method handles require `privateLookupIn` to acquire a privileged lookup.

This explains why even after `opens`:

~~~java
Method m = Vault.class.getDeclaredMethod("reveal");
m.invoke(new Vault()); // Can still throw IllegalAccessException.
~~~

does not succeed by itself, whereas:

~~~java
Method m = Vault.class.getDeclaredMethod("reveal");
if (m.trySetAccessible()) {
    String value = (String) m.invoke(new Vault());
}
~~~

can succeed.

For `MethodHandle`:

~~~java
MethodHandles.Lookup privateLookup =
        MethodHandles.privateLookupIn(
                Vault.class, MethodHandles.lookup());

MethodHandle h = privateLookup.findVirtual(
        Vault.class, "reveal",
        MethodType.methodType(String.class));

String value = (String) h.invokeExact(new Vault());
~~~

`privateLookupIn` is the step that **obtains access privileges to members in the target class**, and `findVirtual` creates the corresponding handle. You cannot replace that entire sequence with `MethodHandles.publicLookup().findVirtual(...)` for a private method.

One detail specific to named modules: the `Lookup` returned by `privateLookupIn` when crossing a module boundary drops `MODULE` mode. This is an intentional safeguard preventing full privileges from being chained across additional modules outside the permitted boundary.

## 12. Practice Checklist and Results Report

### Build Checklist

- [ ] Both `src/lab.vault/module-info.java` and `src/lab.probe/module-info.java` exist.
- [ ] Module `lab.probe` declares `requires lab.vault`.
- [ ] Module `lab.vault` declares `exports lab.vault.api` in both fixtures.
- [ ] `Vault` is public, `label()` is public, and `reveal()` and `secret` are private.
- [ ] `Main` checks `Module.canRead`, `isExported`, and `isOpen`.
- [ ] Fixture A runs **without** `opens` and **without** `--add-opens`.
- [ ] Fixture B runs with **qualified opens** or a scoped `--add-opens` test flag.
- [ ] Classpath/unnamed module is not substituted for named modules.
- [ ] Both configurations run in fresh JVMs.

### Results Checklist

- [ ] Both A and B invoke public `label()` via reflection and `MethodHandle`.
- [ ] Both A and B retrieve metadata for private `reveal()`.
- [ ] A: `trySetAccessible=false`; `setAccessible` throws `InaccessibleObjectException`.
- [ ] A: `privateLookupIn` throws `IllegalAccessException`.
- [ ] B: `trySetAccessible=true` and private `Method.invoke` succeeds **after** enabling suppression.
- [ ] B: `privateLookupIn` succeeds with `MethodHandles.lookup()` from `Main`.
- [ ] B: private method handle returns `private:fixture-only`.
- [ ] B: resulting lookup loses `MODULE` mode when crossing two named modules.
- [ ] Both A and B: `publicLookup()` never acquires private access.
- [ ] Includes an explanation of why `exports` and `opens` are distinct permissions.

### Report Table Template

| Check | Fixture A | Fixture B | Takeaway |
|---|---|---|---|
| `Module.isOpen` | false | true | Only B opens deep reflection. |
| Public reflection | OK | OK | `exports` suffices for public API. |
| Private reflection without override | IAE | IAE | Private remains private. |
| `trySetAccessible` | false | true | Enabling suppression requires `opens`. |
| `setAccessible(true)` | InaccessibleObjectException | OK | Distinguishes exception vs. boolean return. |
| `privateLookupIn` | IllegalAccessException | OK | Requires `opens` and privileged caller lookup. |
| Private method handle | Cannot create | OK | Capability created after access is granted. |

**Conclusion:** Two named modules provide a deterministic verification fixture. `requires` establishes readability; `exports` exposes public API; `opens` grants deep reflection to specified consumer modules. `Method.trySetAccessible()`/`setAccessible(true)` and `MethodHandles.privateLookupIn()` enforce access at different stages, producing different error forms that both reflect JPMS policy. Use narrowly scoped `opens ... to ...` and run both configurations separately to verify the contract on modern JDKs.

## 13. Self-Assessment Questions

1. Why must `lab.probe` declare `requires lab.vault`?
2. Why does `exports lab.vault.api` suffice for public `label()` but not for private `reveal()`?
3. Does `getDeclaredMethod("reveal")` fail solely because the package is not opened?
4. Why does private `Method.invoke` still throw `IllegalAccessException` in Fixture B before enabling accessible?
5. How do `trySetAccessible()` and `setAccessible(true)` differ in how they report failure?
6. Can `privateLookupIn` succeed when passed `publicLookup()` as the caller? Why or why not?
7. What three conditions are required when `privateLookupIn` targets a class in **another module**?
8. Why does the lookup returned when crossing module boundaries lose `MODULE` mode?
9. What is the difference between opening a package in `module-info.java` versus using `--add-opens` for a single launch?
10. Once a private method handle is obtained, can `invokeExact` throw `WrongMethodTypeException`? Is that a module permission error?
11. Why must this experiment use two **named** modules instead of the classpath?
12. How would you design `opens` so a framework requiring deep reflection can access a package without opening it to every module?

## Official References

- [Java SE 26: `AccessibleObject` – `trySetAccessible()`, `setAccessible(true)`, module opens](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/AccessibleObject.html).
- [Java SE 26: `MethodHandles.privateLookupIn` – MODULE, PRIVATE, readability, and opens](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.html).
- [Java SE 26: `MethodHandles.Lookup` – privileges and cross-module lookup](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html).
- [Java SE 26: `java.lang.Module` – `canRead`, `isExported`, and `isOpen`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Module.html).
- [Java SE 26: `Method` – invoke and access checks](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/Method.html).
- [OpenJDK JEP 416 – Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416).
- [Java SE 26: `java` command – `--module-path`, `--module`, `--add-opens`](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html).
- [Java SE 26: `javac` command – compiling multiple named modules with `--module-source-path` and `--module`](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html).
