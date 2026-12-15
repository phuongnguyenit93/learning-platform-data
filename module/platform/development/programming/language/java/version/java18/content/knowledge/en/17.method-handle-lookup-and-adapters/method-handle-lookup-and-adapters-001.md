# Lookup as an Access Capability: lookupClass(), lookupModes(), and When Permission Checks Occur

## Lesson Objectives

In the **Lookup and Adapters** chapter of the Java 18 module, `java.lang.invoke.MethodHandles.Lookup` is the key object for finding and creating a `MethodHandle`. A `Lookup` is not merely a utility for looking up methods by name: it represents the **access capability** of a specific Java context, governed by visibility rules and the Java Platform Module System (JPMS).

After this lesson, you will be able to:

- Explain that `lookup.lookupClass()` identifies the **class representing the lookup context** and why that class matters.
- Read `lookup.lookupModes()` by checking individual **permission bits**, rather than treating the return value as a single access level.
- Distinguish between `MethodHandles.lookup()`, `MethodHandles.publicLookup()`, `Lookup.in(...)`, and `MethodHandles.privateLookupIn(...)`.
- Identify **when Java checks permissions to find a member and create a handle**, along with the type checks and errors that can still occur later when invoking the handle.
- Run examples on the class path and across two named modules to observe the difference between `exports` and `opens`.
- Design how to pass a `Lookup` to a library or plugin with least privilege, avoiding accidental exposure of private access.

> **Current Scope:** `java.lang.invoke` is a standard API that remains supported on modern JDKs. Java 18 introduced JEP 416 using method handles as the underlying implementation of core reflection; this lesson focuses on **the contract of `MethodHandles.Lookup` itself**, without relying on JDK-internal classes, ungranted access, or deprecated mechanisms.

## 1. The Right Mental Model: `Lookup` Is an Access Capability

In regular Java code, the compiler checks whether code is allowed to invoke a method, access a field, or instantiate an object. With the Method Handle API, we typically **look up members at runtime**:

~~~java
MethodHandles.Lookup lookup = MethodHandles.lookup();

MethodHandle handle = lookup.findVirtual(
        Account.class,
        "displayName",
        MethodType.methodType(String.class));
~~~

The `findVirtual(...)` call does more than search for the name `displayName`. It also verifies the conditions matching the permissions of the `lookup` object: the target class, member, type, access relationship, and module boundaries.

If it succeeds, we receive a `MethodHandle` that can be used to invoke the corresponding member. **The handle is issued based on valid permissions at creation time**; subsequent invocations on that same handle normally do not require repeating the full Java access checks used to create the handle.

If the lookup is not permitted to access the member, the lookup operation may throw `IllegalAccessException`. A lookup with a wrong name or signature may throw `NoSuchMethodException` or `NoSuchFieldException` depending on the API. This differs from a type error at the call site or an exception thrown by the target method itself after the handle has been created.

### Why Call It a "Capability"?

Because a `Lookup` object carries an access context, **passing a privileged lookup to other code can transfer the ability to create handles that the receiving code could not create on its own**. For example, a library that receives a `Lookup` with appropriate private access can use it to look up private members within the permitted scope.

You should not design a plugin API that requires passing a full-privilege `MethodHandles.lookup()` just to look up public methods. Provide a lookup suited to the task, or better yet, pass only the specific, controlled `MethodHandle`.

### Two Different Things

| Operation | Question Java Must Resolve | Timing |
| --- | --- | --- |
| `lookup.findStatic(...)`, `findVirtual(...)`, `findGetter(...)`, `findConstructor(...)` | Can the right member be found and is creating a handle to this member permitted? | At member lookup / handle creation time |
| `handle.invokeExact(...)` or `handle.invoke(...)` | Does the call site have types matching the handle? Does the target method execute successfully? | At handle invocation time |
| `handle.asType(...)`, `bindTo(...)`, or other adapters | Can a new handle be built with a valid signature/adaptation? | At adapter creation time, and possibly value conversion at invocation time |
| `lookup.lookupClass()`, `lookup.lookupModes()` | Which class context and which permission bits does the lookup currently represent? | When querying the lookup object |

**Note:** "Permissions checked at handle creation" does not mean later invocations will always succeed. Call-site signatures, type conversions, class initialization, and exceptions thrown by the target method are still handled according to their respective contracts.

## 2. `lookupClass()`: Which Class Does the Lookup Represent?

Signature:

~~~java
public Class<?> lookupClass()
~~~

`lookup.lookupClass()` returns the class representing the **context of the lookup object**. This is one of the factors Java uses to determine access rights, especially for non-public members.

For example:

~~~java
MethodHandles.Lookup local = MethodHandles.lookup();

System.out.println(local.lookupClass().getName());
~~~

If the `MethodHandles.lookup()` line sits directly inside the class `demo.app.Main`, the result is `demo.app.Main`. `MethodHandles.lookup()` behaves according to the **actual calling class** (*caller-sensitive*); do not assume it always picks up the class of an object passed into a helper.

Suppose a library defines:

~~~java
final class LookupFactory {
    static MethodHandles.Lookup create() {
        return MethodHandles.lookup();
    }
}
~~~

When application code calls `LookupFactory.create()`, the `lookupClass()` of the returned object is `LookupFactory.class`, **not** the application class calling `create()`. Wrapping `MethodHandles.lookup()` inside a utility can change the permission context the application expects.

### `lookupClass()` Alone Is Not Enough to Conclude Member Access

Two `Lookup` objects can share the same `lookupClass()` while carrying **different lookup modes**. Printing only the class name and concluding "it has sufficient private access" is incorrect.

To evaluate a lookup, you must examine **both** `lookupClass()`, `lookupModes()`, and the **specific member, package, and module** being accessed.

## 3. `lookupModes()`: The Permission Set Represented as a Bitmask

Signature:

~~~java
public int lookupModes()
~~~

The `int` value is a **bitmask** of the access modes held by the lookup. Some common flags on modern JDKs include:

| Flag in `MethodHandles.Lookup` | General Role |
| --- | --- |
| `PUBLIC` | Public access rights according to the rules within the corresponding scope |
| `PRIVATE` | Private access capability within the permitted scope |
| `PROTECTED` | Protected access capability according to valid inheritance/package relationships |
| `PACKAGE` | Package-private access capability within the appropriate scope |
| `MODULE` | Module-related permission context, required for certain lookup expansion operations |
| `UNCONDITIONAL` | Unconditional public access rights of the public lookup |

JDK versions may define additional flags according to that version's API contract. **Do not treat this table as a list of all bits on every JDK.** More importantly, the flags do not form a numeric ordering like "public < protected < private" for arithmetic comparison.

Check a single bit using bitwise AND:

~~~java
import java.lang.invoke.MethodHandles;

static boolean hasPrivateMode(MethodHandles.Lookup lookup) {
    return (lookup.lookupModes() & MethodHandles.Lookup.PRIVATE) != 0;
}
~~~

This correctly accounts for `lookupModes()` being a bitmask. Do not check by comparing the entire value with `lookupModes() == MethodHandles.Lookup.PRIVATE`: a lookup can hold multiple bits simultaneously.

### Permission Bits Are Not a License for *Every* Member

Even if a lookup has `PRIVATE`, it **cannot automatically read private methods of every class in every module**. Java also evaluates the target class, module relationships, visibility, and member-specific conditions.

Similarly, a lookup without the `PRIVATE` bit can still find suitable **public methods**. On JDK versions supporting `UNCONDITIONAL`, how `publicLookup()`'s bits are represented has specific nuances: rely on the **documented access capabilities**, rather than inferring solely from a single `PUBLIC` bit.

If you need to know whether a lookup has full privileges corresponding to its own context, modern JDKs also provide `Lookup.hasFullPrivilegeAccess()`. Even this result does **not** grant free private access across all modules.

## 4. Ways to Obtain or Transform a `Lookup`

### `MethodHandles.lookup()`

~~~java
MethodHandles.Lookup local = MethodHandles.lookup();
~~~

Creates a lookup representing the class actually calling this method. When used directly in a normal application class, the lookup has full privileges appropriate for the calling class. It can be used to look up private members that code in that class is permitted to access, while still remaining subject to JPMS and Java access rules.

### `MethodHandles.publicLookup()`

~~~java
MethodHandles.Lookup publicOnly = MethodHandles.publicLookup();
~~~

Creates a lookup intended for public access. This is the right choice when a library only needs to look up public members of accessible public classes, such as in an unconditionally exported package.

`publicLookup()` does **not** grant permission to read private methods simply because the caller knows the method name.

### `lookup.in(Target.class)`

~~~java
MethodHandles.Lookup moved = local.in(Target.class);
~~~

Creates a lookup object with a **new lookup class**. Relationships among the original class, the target class, and modules may cause the new lookup to **lose certain permissions**. `in(...)` is not a way to arbitrarily gain private access to another class.

Therefore:

~~~java
System.out.println(local.lookupClass());
System.out.println(local.lookupModes());

System.out.println(moved.lookupClass());
System.out.println(moved.lookupModes());
~~~

Observe both pieces of information, especially before looking up non-public members. Do not assume `moved.lookupModes()` equals `local.lookupModes()`.

### `lookup.dropLookupMode(mode)`

This is the way to create a **less privileged** lookup according to API rules:

~~~java
MethodHandles.Lookup restricted =
        local.dropLookupMode(MethodHandles.Lookup.PRIVATE);
~~~

When dropping one mode, related modes may also be dropped according to JDK rules. Therefore, you must inspect `restricted.lookupModes()` after creation; do not assume it differs by only a single bit.

If you hand a lookup to a recipient that only needs public access, `publicLookup()` expresses intent more clearly than hand-crafting a bitmask formula.

### `MethodHandles.privateLookupIn(Target.class, callerLookup)`

~~~java
MethodHandles.Lookup deep =
        MethodHandles.privateLookupIn(Target.class, local);
~~~

This API can create a lookup capable of private access on the **target class** when the required conditions are satisfied.

Specifically:

- `callerLookup` must hold the required privileges; under the standard contract, it needs both the `PRIVATE` and `MODULE` modes.
- When crossing to **another module**, the package containing the target class must be **open to the calling lookup's module** under JPMS rules. `exports` alone is normally not enough for deep private access.
- If the conditions are not met, the operation may throw `IllegalAccessException`.
- When it succeeds, `deep.lookupClass()` is the target class. Its lookup modes reflect the permissions granted based on the class/module relationship; you should not assume it retains every privilege of `callerLookup`.

**Key takeaway:** `privateLookupIn` is not a mechanism to break encapsulation. It implements a **controlled lookup context transfer** when the module owner has granted appropriate permission.

## 5. Example 1: Checking the Class, Modes, and When Access Is Blocked

The first example runs on the **class path** to focus on how a lookup is obtained and when permission checks happen. Create the file `LookupCapabilityDemo.java`:

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public class LookupCapabilityDemo {
    public static final class Vault {
        private static String secret() {
            return "secret-42";
        }

        public static String greet(String name) {
            return "Hello " + name;
        }
    }

    private static final class Helper {
        static MethodHandles.Lookup createLookup() {
            return MethodHandles.lookup();
        }
    }

    static boolean hasPrivate(MethodHandles.Lookup lookup) {
        return (lookup.lookupModes() & MethodHandles.Lookup.PRIVATE) != 0;
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup local = MethodHandles.lookup();
        MethodHandles.Lookup publicOnly = MethodHandles.publicLookup();
        MethodHandles.Lookup fromHelper = Helper.createLookup();

        System.out.println("local class=" +
                local.lookupClass().getSimpleName());
        System.out.println("helper class=" +
                fromHelper.lookupClass().getSimpleName());

        System.out.println("local private=" + hasPrivate(local));
        System.out.println("public private=" + hasPrivate(publicOnly));

        MethodType oneString =
                MethodType.methodType(String.class, String.class);
        MethodType noArgs = MethodType.methodType(String.class);

        // Public API: lookup succeeds.
        MethodHandle greet =
                publicOnly.findStatic(Vault.class, "greet", oneString);

        System.out.println((String) greet.invokeExact("Lan"));

        // Private API: public lookup is denied when FINDING the handle.
        try {
            publicOnly.findStatic(Vault.class, "secret", noArgs);
            throw new AssertionError("Private access must not be granted");
        } catch (IllegalAccessException expected) {
            System.out.println("public cannot find private");
        }

        // Valid lookup transfer within the same module.
        MethodHandles.Lookup deep =
                MethodHandles.privateLookupIn(Vault.class, local);

        System.out.println("deep class=" +
                deep.lookupClass().getSimpleName());
        System.out.println("deep private=" + hasPrivate(deep));

        MethodHandle secret =
                deep.findStatic(Vault.class, "secret", noArgs);

        System.out.println((String) secret.invokeExact());
    }
}
~~~

Compile and run on JDK 18 or later:

~~~sh
javac LookupCapabilityDemo.java
java LookupCapabilityDemo
~~~

Expected output:

~~~text
local class=LookupCapabilityDemo
helper class=Helper
local private=true
public private=false
Hello Lan
public cannot find private
deep class=Vault
deep private=true
secret-42
~~~

### Why This Example Matters

1. `local.lookupClass()` is `LookupCapabilityDemo` because the call `MethodHandles.lookup()` appears in `main` of that class.
2. `fromHelper.lookupClass()` is `Helper`, demonstrating that a helper does not automatically inherit the external caller's identity.
3. `publicOnly.findStatic(Vault.class, "greet", ...)` succeeds because `Vault` and `greet` are public in this class-path example.
4. `publicOnly.findStatic(Vault.class, "secret", ...)` fails **immediately during handle lookup** because the public lookup lacks private access.
5. `privateLookupIn(Vault.class, local)` creates a suitable lookup within the same module (the application's unnamed module on the class path). Only then can `deep.findStatic` look up the private method.
6. Once `secret` has been validly created, `secret.invokeExact()` invokes the method; there is no separate re-request for private access on each invocation.

**Do not extrapolate directly from a class-path example to named modules.** When classes are placed in strongly encapsulated modules, module readability, `exports`, and `opens` rules must be verified separately.

## 6. Example 2: Two Named Modules — `exports` Is Not Enough for Private Lookup

This example clearly separates **valid public access** from **denied deep private access**.

### Directory Structure

~~~text
src/
  sample.library/
    module-info.java
    sample/api/TokenBox.java
  sample.client/
    module-info.java
    sample/client/Client.java
~~~

File `src/sample.library/module-info.java`:

~~~java
module sample.library {
    exports sample.api;
}
~~~

File `src/sample.library/sample/api/TokenBox.java`:

~~~java
package sample.api;

public final class TokenBox {
    public static String name() {
        return "public-info";
    }

    private static String token() {
        return "internal-token";
    }
}
~~~

File `src/sample.client/module-info.java`:

~~~java
module sample.client {
    requires sample.library;
}
~~~

File `src/sample.client/sample/client/Client.java`:

~~~java
package sample.client;

import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import sample.api.TokenBox;

public final class Client {
    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup caller = MethodHandles.lookup();
        MethodHandles.Lookup onlyPublic =
                MethodHandles.publicLookup();

        MethodType resultString =
                MethodType.methodType(String.class);

        MethodHandle name = onlyPublic.findStatic(
                TokenBox.class, "name", resultString);

        System.out.println((String) name.invokeExact());

        try {
            MethodHandles.Lookup deep =
                    MethodHandles.privateLookupIn(TokenBox.class, caller);

            MethodHandle token = deep.findStatic(
                    TokenBox.class, "token", resultString);

            System.out.println((String) token.invokeExact());
        } catch (IllegalAccessException denied) {
            System.out.println("private lookup denied");
        }
    }
}
~~~

Compile:

~~~sh
javac --module-source-path src -d out -m sample.library,sample.client
~~~

Run when the library **only exports** the package:

~~~sh
java --module-path out -m sample.client/sample.client.Client
~~~

Expected output:

~~~text
public-info
private lookup denied
~~~

The denial happens at `privateLookupIn(...)`: `sample.api` has been exported with `exports`, so the public API can be looked up and called; however, the package **has not been opened** for deep reflection from `sample.client`.

### Opening the Specific Package to the Module That Needs Access

In a test environment, you can run the same program with:

~~~sh
java --module-path out --add-opens sample.library/sample.api=sample.client -m sample.client/sample.client.Client
~~~

Expected output:

~~~text
public-info
internal-token
~~~

The `--add-opens` option is a way to demonstrate package opening at **JVM launch time**. If you maintain the library module's source and intentionally provide an extension mechanism, a clearer choice may be to declare it in `module-info.java`:

~~~java
module sample.library {
    exports sample.api;
    opens sample.api to sample.client;
}
~~~

Then recompile the modules. Prefer opening **only the exact package and exact module that needs access**; avoid granting broader deep reflection rights than the application requires.

### Where Are Permissions Checked in the Two-Module Example?

~~~text
Client has Lookup from MethodHandles.lookup()
       |
       +--> publicLookup.findStatic(TokenBox.name)
       |       |
       |       +--> Permitted: public class + public method + exports
       |                      --> creates MethodHandle
       |
       +--> privateLookupIn(TokenBox, caller)
               |
               +--> sample.api is not opened to sample.client
               |       --> IllegalAccessException at Lookup creation step
               |
               +--> sample.api is opened to sample.client
                       --> creates valid deep Lookup
                            |
                            +--> deep.findStatic(TokenBox.token)
                                   --> creates MethodHandle
                                        |
                                        +--> invokeExact()
                                             --> runs target method
~~~

Permission checking when creating a lookup/handle and errors when executing the method are two separate layers. Note that `privateLookupIn` can be denied **before** code ever reaches `findStatic`, while `findStatic` also performs its own check on the target member using the privileges of `deep`.

## 7. When Permissions Are Checked: At Handle Creation, Not Re-Asked on Every Call

This is the most important takeaway of the lesson.

In the typical usage flow:

1. **Obtain a lookup:** obtain `MethodHandles.lookup()`, `publicLookup()`, or transfer context via `privateLookupIn(...)`. The lookup's privileges are constrained by how it was created and the relationships among classes/modules.
2. **Find the member and create a handle:** `findVirtual`, `findStatic`, `findConstructor`, `findGetter`, or equivalent operations resolve the name/signature, evaluate permissions, and return a valid handle; otherwise they throw an error.
3. **Invoke the handle:** `invokeExact` or `invoke` validates the call-site type or applies conversions per the method handle contract, then executes the target member. Invoking the same handle again **does not re-run the `find*` step and does not require the original lookup to be present**.
4. **Create adapters:** `asType`, `bindTo`, `filterArguments`, etc., construct a composite handle based on an existing handle while applying the corresponding type/adaptation rules. They do not turn a previously denied member into an accessible one simply by changing its signature.

For example:

~~~java
MethodHandle direct = deep.findStatic(
        TokenBox.class, "token", MethodType.methodType(String.class));

MethodHandle adapted = direct.asType(
        MethodType.methodType(Object.class));

System.out.println((Object) adapted.invokeExact());
~~~

The snippet above sits in **a context where `deep` is already valid**. `adapted` is a new handle returning `Object` and adds no private permissions; the lookup of `TokenBox.token` was already checked before creating `direct`. Changing the return type with `asType` also does not alter the target method's body.

### Things That Can Still Cause an Invocation to Fail

- `WrongMethodTypeException`: the parameter types or return type at the `invokeExact` call site do not match `handle.type()`.
- `ClassCastException` or other conversion errors: an adapter or `invoke` must convert an incompatible runtime value.
- `NullPointerException` or errors caused by an invalid receiver or specific argument.
- Exceptions actively thrown by the target method: a `MethodHandle` normally propagates those exceptions directly according to its contract, without wrapping them like core reflection's `Method.invoke`.
- Class initialization errors or specific linkage/runtime failures: succeeding at handle creation does not prove all future executions will be error-free.

Therefore, **permission checks at lookup time** and **type/value checks at invocation time** must be designed and tested separately.

### What If You Modify the `Lookup` Object Later?

A `Lookup` is not a control switch for revoking previously issued handles in bulk. Creating another lookup with lower privileges (for example via `dropLookupMode`) **does not invalidate** valid `MethodHandle` instances created earlier.

To restrict what a recipient can invoke, control **which lookup or handle is granted from the start**. Do not hand out a sensitive handle and expect that lowering the lookup object's privileges afterward will disable the already-shared handle.

## 8. Design Rules When Writing Framework/Plugin APIs

A plugin system, serialization framework, or scripting engine may need dynamic invocation. These rules keep permissions explicit:

| Practical Need | Approach to Consider |
| --- | --- |
| Plugin only needs to call exported public APIs | Use `publicLookup()` or pass pre-created public handles that are needed |
| Code in the same module is permitted by the owner to use private members | Use a lookup with valid privileges, only inside trusted code |
| Another module needs deep reflection | The module owner declares `opens pkg to target.module` to the required scope, then uses `privateLookupIn` |
| A factory wants to reduce privileges before sharing | Share only a minimal lookup or selected handles; consider `dropLookupMode` per the contract |
| A recipient requests a member it is not allowed to access | Return an error identifying the target, module, and missing privilege; do not add global opening flags on your own |
| Argument/return type adaptation is needed | Build `asType` or corresponding adapters **after obtaining a valid handle** |
| Members need to be selected by name at runtime | Identify the module and lookup class, look up the exact signature, and handle "not found" separately from permission errors |

**Important reality:** a validly looked-up `MethodHandle` can be passed elsewhere to be invoked, even if the recipient does not itself possess a `Lookup` capable of finding that private member. That is precisely why both lookups and handles must be treated as capability-bearing objects in API design.

### Do Not Open a Library's Private Members Simply Because You "Use MethodHandle"

`MethodHandles.Lookup` still obeys module encapsulation. The fact that the JDK uses method handles internally for core reflection starting in Java 18 is not a reason to bypass `opens`/`exports` or call unpublished APIs.

If deep access is denied, review the **contract between modules** and pick one of these solutions: a public API, an extension point, an intentional accessor, or a package opened with an explicit scope.

## 9. Common Errors and How to Diagnose Them

| Symptom | Common Cause | What to Check |
| --- | --- | --- |
| `lookup.lookupClass()` is not the expected class | `MethodHandles.lookup()` was called inside a helper, factory, or adapter | Which line of code **actually** calls `lookup()`? |
| `lookupModes()` has a confusing value | Reading a bitmask as a single ordinal/priority level | Test bits with `&`; consult the API of the JDK in use |
| `findStatic` cannot find the method | Wrong name, wrong `MethodType`, or mixing up static vs. instance | `NoSuchMethodException` and the declared signature |
| `findVirtual` reports an access error | Target member/type is inaccessible in the lookup context | `lookupClass`, modes, target class, JPMS |
| `privateLookupIn` throws `IllegalAccessException` | Caller lookup lacks required modes, or target package is not open across modules | `PRIVATE`, `MODULE`, `opens` to the caller lookup's module |
| `publicLookup` can call public methods but cannot get private methods | Public lookup has no private capability | Change the design or request valid access from the owning module |
| `Lookup.in(...)` drops privileges | Changing lookup class/module can lower privileges | Compare `lookupClass()` and `lookupModes()` before and after |
| Handle was created, but `invokeExact` fails | Call-site types do not match `handle.type()` | Receiver type, parameter types, **return type** |
| Adapter was created, but invocation fails | Runtime value cannot be converted, or target method throws | `asType` conversion rules and actual runtime data |
| "Downgraded the lookup" yet old handle still runs | Dropping modes on a new lookup does not revoke already-created handles | Design handle issuance permissions upfront |

### Minimal Checklist

~~~text
[ ] IN WHICH CLASS was the Lookup created? (lookupClass)
[ ] Which MODES does the Lookup have? (lookupModes, check bits)
[ ] Which class/package/module owns the target member?
[ ] Is the member public, private, protected, or package-private?
[ ] Is the package exported (exports) or opened (opens), and to which module?
[ ] Was the member found and the handle created successfully?
[ ] If using an adapter, did you re-check handle.type()?
[ ] When invoking the handle, are type errors and target method exceptions handled?
[ ] Are lookups/handles shared only with the strictly necessary scope?
~~~

## 10. Self-Check Questions

**Question 1.** Why is a lookup having `lookupClass() == Account.class` not enough to guarantee it can invoke all private methods of `Account`?

**Answer:** Because you must also consider `lookupModes()`, how the lookup was created, and the access rules that still apply. The same lookup class can have different lookup modes; member kind and module boundaries still matter.

**Question 2.** `MethodHandles.lookup()` sits inside `Helper.create()`, while `App.main()` calls `Helper.create()`. Which class will `lookupClass()` represent?

**Answer:** `Helper`, because `MethodHandles.lookup()` captures the class containing the **actual call**.

**Question 3.** A module exports a package containing a public class, without opening that package. Another module has a sufficiently privileged `Lookup` in its own module. Can it automatically call `privateLookupIn` to access private members of that public class?

**Answer:** No. `exports` enables using the public API; cross-module deep reflection normally requires an appropriate `opens` to the calling module.

**Question 4.** `findStatic` fails to look up a private method with `IllegalAccessException`. Can you fix this by calling `asType` with signature `(Object)Object`?

**Answer:** No. `asType` is only an adapter **for an already existing handle** and grants no additional privileges. Access permissions must be resolved when creating the handle.

**Question 5.** A handle to a private method has been validly created and shared with another module. The receiving module does not have a corresponding private lookup. Can that module use the handle?

**Answer:** Yes, if the recipient has the handle and invokes it matching the type and value contract. Member access permissions were checked when the handle was created; that is why sharing a handle also means granting a capability that must be controlled.

**Question 6.** Can `lookupModes()` be compared as `lookupA.lookupModes() > lookupB.lookupModes()` to conclude that A has more privileges than B?

**Answer:** No. It is a bitmask where individual bits carry different meanings, and access also depends on the lookup class, module, and target member. You need to inspect each relevant mode and the actual permissions for the intended operation.

## Key Takeaways

- **`Lookup` is a contextual access capability**, not merely a utility for finding methods by name.
- `lookupClass()` tells you the class representing the context; `lookupModes()` is a **bitmask of access modes**, so check it bitwise and interpret it alongside JPMS rules.
- `MethodHandles.lookup()` depends on the **actual calling class**; `publicLookup()` provides only appropriate public access capability; `in(...)` can reduce privileges; `privateLookupIn(...)` requires valid privileges and package `opens` when deep access is needed.
- **Member access checks occur when looking up/creating the handle.** Subsequent handle invocations must still satisfy signature requirements, valid runtime data, and exception handling for the target operation.
- Adapters alter how a valid handle is called; **they do not grant permission to bypass module encapsulation**.
- Sharing a `Lookup` or a `MethodHandle` means sharing the ability to find or invoke members within its scope. Grant the minimum privilege required by your design.

**Reference Materials:** Javadoc for `java.lang.invoke.MethodHandles` and `MethodHandles.Lookup` (sections `lookup`, `publicLookup`, `lookupClass`, `lookupModes`, `in`, `privateLookupIn`, `findStatic`, `findVirtual`); Javadoc for `java.lang.invoke.MethodHandle`; module `exports` and `opens` rules on the JDK version in use. JEP 416: [Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416).
