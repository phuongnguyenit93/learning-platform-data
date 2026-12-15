# Designing Libraries to Prefer Public APIs First and Clearly Report Access-Denying Members and Modules

## 1. The Problem: Reflection Works in the IDE Yet Fails When Modularized

A data-mapping library may need to read an `id` property of an application-supplied object. The obvious approach that comes to mind is finding the `private` field and enabling access:

~~~java
Field field = object.getClass().getDeclaredField("id");
field.setAccessible(true);
Object id = field.get(object);
~~~

This technique creates many unnecessary dependencies: field names are implementation details; packages may be closed in the Java Platform Module System (JPMS); and an API accessible for reading is not guaranteed to be writable. A project that runs on the class path can report `InaccessibleObjectException` when switched to named modules, even though the data-processing logic has not changed.

In the **Reflection Access Control** chapter of the Java 18 module, the goal is to build a library usable on current JDKs: **prefer public contracts provided by the object**, and only consider reflection for integration cases that genuinely need it; if access is denied, the error must name **the specific member, declaring class, package, owning module, and calling module** so users can fix the exact spot.

### Sample Scenario

Suppose the application has a class:

~~~java
package com.example.model.api;

public final class Order {
    private final String id;

    public Order(String id) {
        this.id = id;
    }

    public String id() {
        return id;
    }
}
~~~

The library can read `id` via `order.id()`, or accept an `Order::id` function from the application. There is no need to grab the `private` field named `id`. If the class changes its internal storage while preserving the `id()` method, calls through the public contract continue to work.

## 2. Priority Order When Designing a Library API

| Option | When Appropriate | Access Permission Dependency |
| --- | --- | --- |
| **Public** interface, getter, constructor, or factory | Can define or require a data contract from the application | Normal Java access rules and appropriate `exports` when using named modules. |
| User-supplied callback / accessor (`Function`, method reference) | Library cannot know the data type in advance; application knows how to extract properties | Application decides how to read data; library does not need private members opened. |
| Record component accessor | Reading record data via standard API | Uses the record's public accessor and access scope to the record. |
| Reflection on a **public method** | Plugin/mapper receives types at runtime with no common interface | Class, member, and module must be accessible at the call site. |
| Deep reflection on `private` / package-private members | Intentional compatibility with legacy formats or libraries without alternative APIs | May require `opens`, still subject to JDK and member contract limits. |
| Internal APIs or mechanisms bypassing access checks | Should not be used as a library design strategy | Does not form a stable contract on modern JDKs. |

If the library only needs data, a callback often reduces coupling:

~~~java
import java.util.function.Function;

public final class IdReader {
    public static <T> String readId(
            T value, Function<? super T, String> accessor) {
        return accessor.apply(value);
    }
}

// On the application side:
String id = IdReader.readId(order, Order::id);
~~~

This avoids the library needing to know which field `Order` stores `id` in, or whether the application's module opens internal packages. In addition, the library can offer an overload accepting an interface such as `HasId` if a shared contract is desired.

**Compatibility principle:** An internal implementation change in a class should not break the library if its public API remains intact. Depending directly on `private` field names makes libraries fragile under refactoring.

## 3. Two Layers of Control: Member Access and Module Boundaries

In modern Java, a member declared `public` is not enough for code in another module to invoke it. First evaluate **whether the member's declaring class is accessible**, then evaluate the member and module scope.

| Case | Java Code / Reflection from Another Module |
| --- | --- |
| `public` class, `public` method in a package `exports`ed to the caller module | Accessible via public API, provided other Java conditions are met. |
| `public` class and `public` method yet named module's package is **not exported** to caller module | Reflective lookup can locate `Method` yet is not permitted to invoke under normal permissions. |
| `private` field in a package `exports`ed yet **not opens**ed to caller module | `exports` does not automatically grant deep reflection into `private` fields. |
| Package `opens`ed to library module | `trySetAccessible()` may allow suppressing access checks, depending on member kind and other conditions. |
| Both classes in the same module | Cross-module package-opening conditions are no longer the same barrier; Java access rules and member write rules still exist. |

With a named module, you can declare:

~~~java
module com.example.model {
    exports com.example.model.api;
}
~~~

Package `com.example.model.api` provides public APIs to other modules. Typical libraries only need APIs in this package; there is no need to require users to open `com.example.model.internal`.

When deep reflection **genuinely** must be supported in a separate package, the module owner can proactively grant bounded permission:

~~~java
module com.example.model {
    exports com.example.model.api;
    opens com.example.model.internal to com.example.mapper;
}
~~~

`opens ... to ...` permits deep reflection from module `com.example.mapper` to the specified package. That is the module owner's decision and should not become a default requirement merely because a library is installed.

Also distinguish:

- `exports` serves normal API access (and reflection on eligible public members).
- `opens` serves deep reflection access within the granted scope.
- `requires` expresses compile/runtime module dependency; it **does not automatically open** private members of the required module.
- `--add-opens` can be useful in explicitly decided operational/compatibility situations, yet does not replace public API design.
- `canAccess(...)` and `trySetAccessible()` answer different questions: checking current accessibility vs. attempting to bypass access checks. `trySetAccessible() == true` does not promise writes to every `final` field will be allowed.

Therefore, libraries must report grounded errors rather than printing a generic message like "Reflection failed, please add --add-opens".

## 4. Do Not Confuse Finding a Member with Having Permission to Use It

These two lines serve different functions:

~~~java
Method method = type.getMethod("id");          // Find public method.
Object value = method.invoke(target);          // Invoke through access checks.
~~~

`getMethod("id")` finds a `public` method with that name and no parameters on the class and eligible supertypes. `getDeclaredMethod("id")` only looks up methods declared directly in the class; it can return non-public members, yet the returned object **does not grant invocation permission**.

After obtaining `Method`, `invoke` can still throw `IllegalAccessException` if access rights are insufficient. If the method actually runs yet itself throws an exception, `invoke` wraps the cause in `InvocationTargetException`. These two situations must be reported differently: one is an *access configuration* error, the other is an *error in application logic*.

For fields, `getDeclaredField` likewise only returns a member descriptor; `get` and `set` remain subject to separate checks. For example, a `static final` field can be read with proper permissions, yet opening access does not make it a writable field.

## 5. Java Pattern: Reading via a Public Accessor and Diagnosing Exact Module Errors

The following example runs standalone on modern JDKs. It prefers a `public` accessor named `id()`, using reflection only to find the method when the object's type is known at runtime. When an access error occurs, the message reports the member signature, declaring class, package, and both modules.

File `PublicAccessorReader.java`:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.util.Objects;

public final class PublicAccessorReader {

    public static final class Order {
        private final String id;

        public Order(String id) {
            this.id = id;
        }

        public String id() {
            return id;
        }
    }

    public static String readId(Object target) {
        Objects.requireNonNull(target, "target");

        Class<?> actualType = target.getClass();
        Method method;

        try {
            method = actualType.getMethod("id");
        } catch (NoSuchMethodException e) {
            throw new IllegalArgumentException(
                    "Missing public accessor id() on "
                            + actualType.getName(), e);
        }

        if (method.getReturnType() != String.class) {
            throw new IllegalArgumentException(
                    "Expected String return type for "
                            + method.toGenericString());
        }

        try {
            return (String) method.invoke(target);
        } catch (IllegalAccessException e) {
            throw new IllegalStateException(accessDiagnostic(method), e);
        } catch (InvocationTargetException e) {
            throw new IllegalStateException(
                    "Accessor executed but threw: "
                            + method.toGenericString(),
                    e.getCause());
        }
    }

    private static String accessDiagnostic(Method method) {
        // Declaring class may be a superclass or interface, not
        // necessarily identical to target.getClass().
        Class<?> owner = method.getDeclaringClass();
        Module ownerModule = owner.getModule();
        Module libraryModule = PublicAccessorReader.class.getModule();
        String packageName = owner.getPackageName();

        return "Cannot invoke member " + method.toGenericString()
                + "; declaringClass=" + owner.getName()
                + "; package=" + packageName
                + "; ownerModule=" + moduleName(ownerModule)
                + "; callerModule=" + moduleName(libraryModule)
                + "; sameModule=" + (ownerModule == libraryModule)
                + "; ownerClassPublic="
                        + Modifier.isPublic(owner.getModifiers())
                + "; memberPublic="
                        + Modifier.isPublic(method.getModifiers())
                + "; exportedToCaller="
                        + ownerModule.isExported(packageName, libraryModule)
                + "; openedToCaller="
                        + ownerModule.isOpen(packageName, libraryModule);
    }

    private static String moduleName(Module module) {
        return module.isNamed()
                ? module.getName()
                : "<unnamed module>";
    }

    public static void main(String[] args) {
        System.out.println(readId(new Order("ORD-42")));
    }
}
~~~

Compile and run:

~~~bash
javac PublicAccessorReader.java
java PublicAccessorReader
~~~

When `Order` is a `public` nested class in the same environment as the example, the result is:

~~~text
ORD-42
~~~

When packaged into two named modules, a `public` method can still be uncallable if the package containing the declaring class is not exported to the library module. In that case, the message can show:

~~~text
Cannot invoke member public java.lang.String com.example.model.internal.Order.id();
declaringClass=com.example.model.internal.Order;
package=com.example.model.internal;
ownerModule=com.example.model;
callerModule=com.example.mapper;
sameModule=false;
ownerClassPublic=true;
memberPublic=true;
exportedToCaller=false;
openedToCaller=false
~~~

The block above is **an illustrative example of error message structure**, not literal program output from a run. With different packaging and module names, the values will differ. When a real application needs to pass `Order` across module boundaries, discovering and passing the object must also obey the application's own rules.

### Why Obtain the Module from the Declaring Class?

`method.getDeclaringClass()` is the class/interface **declaring the member**. If an object has type `CustomerOrder` inheriting a method from `BaseOrder`, the package and module containing `BaseOrder` are the key facts for access to that method. Printing only `target.getClass().getModule()` can point to the wrong place to fix.

For `NoSuchMethodException`, there is no `Method` yet to query for declaring class; report the queried type name, method name, and expected signature. For `IllegalAccessException`, the actual member exists, so report both `declaringClass` and its containing module.

### Meaning of the Diagnostic Flags

`isExported(packageName, callerModule)` and `isOpen(packageName, callerModule)` help explain the current module configuration; they are **not** a complete formula for concluding every member is callable. For example, a non-public declaring class, non-public member, or calling code in the same module all affect accessibility. Hence the message also includes `sameModule`, `ownerClassPublic`, and `memberPublic`.

The library can also check `method.canAccess(target)` when it needs to observe accessibility at that moment. The argument passed must match: for an instance method, a valid receiver; for a static method, `null`. `canAccess` checks current accessibility, not a new grant of permission.

## 6. Classifying Errors Properly for Actionable Guidance

A library should turn errors into sufficiently specific messages while preserving root causes and distinguishing incident types.

| Signal | What Actually Happened | Message / Resolution |
| --- | --- | --- |
| `NoSuchMethodException` | No public method found with the requested name and parameters | Report type, method name, expected signature; check API/version rather than opening modules. |
| `NoSuchFieldException` | Field is not declared on the queried class via `getDeclaredField` | Report field name and inspected class; consider an accessor instead of internal fields. |
| `IllegalAccessException` during `Method.invoke` | Found the method yet lacked permission to call it | Report exact member, declaring module, caller module, package, `exports` status. |
| `InaccessibleObjectException` during `setAccessible(true)` | Cannot open deep access across module boundary or access rules | Report member, module, package; if deep reflection is genuinely needed, module owner considers `opens ... to ...`. |
| `trySetAccessible() == false` | Cannot suppress access checks under current permissions | Report member/module similarly; do not retry repeatedly on every request. |
| `InvocationTargetException` | Member was invoked yet internal code threw an exception | Preserve `getCause()`; do not advise `--add-opens`. |
| `IllegalArgumentException` during invoke / set | Incompatible receiver, parameters, or value type | Print expected API signature and value/receiver types; avoid printing sensitive data. |

A `ClassCastException` after invocation may result from the actual return value not matching the type contract expected by the library. That case requires fixing the mapper contract or type checks, not granting broader reflection permissions.

**Do not collapse every `ReflectiveOperationException` into "Access denied".** `NoSuchMethodException` and `InvocationTargetException` do not share the same cause as `IllegalAccessException`.

## 7. Error Message Template for Library Consumers

A good message contains enough context to locate where configuration belongs:

~~~text
Cannot access member:
  member           = com.example.model.internal.Order#id()
  declaring class  = com.example.model.internal.Order
  declaring module = com.example.model
  caller module    = com.example.mapper
  package          = com.example.model.internal
  operation        = invoke public accessor
  exported         = false
  opened           = false
  cause            = java.lang.IllegalAccessException

Suggested action:
  Prefer a public accessor in an exported API package.
  If deep reflection is explicitly required, the module owner
  can open the specific package to the specific library module.
~~~

Essential components:

1. **Failed operation:** lookup, invoke, read, write, or try-open. A message stating only "reflection error" is insufficient.
2. **Exact member:** declaring class, member name, parameter/return types if needed. `Method.toGenericString()` or `Field.toGenericString()` can be used.
3. **Both modules:** the module owning the declaring class and the module containing the code performing reflection. Unnamed modules should clearly display as `<unnamed module>`.
4. **Relevant package and permissions:** whether the member is public, and whether the package is `exports`ed or `opens`ed to the calling module.
5. **Root cause:** exception class, cause chain; do not swallow `InvocationTargetException.getCause()`.
6. **An appropriate fix for the case:** public API if available; only suggest `opens` when deep reflection is genuinely used and the module owner approves.

There is no need to log field values, token contents, passwords, personal data, or entire objects. Access errors can usually be diagnosed purely from **type and module metadata**.

## 8. Using getMethod, getDeclaredMethod, and trySetAccessible for Their Intended Purposes

Suppose `Account` has `public String id()` and field `private String id`. The library wants to read the ID.

Appropriate approach:

~~~java
Method accessor = account.getClass().getMethod("id");
String id = (String) accessor.invoke(account);
~~~

Approach requiring caution:

~~~java
Field field = account.getClass().getDeclaredField("id");
if (!field.trySetAccessible()) {
    throw new IllegalStateException(
            "Cannot open field " + field.toGenericString()
                    + " in module "
                    + field.getDeclaringClass().getModule().getName());
}
String id = (String) field.get(account);
~~~

The second example illustrates failing transparently when checks fail; **it is not a recommendation to use this by default**. Inspect the member, calling module, and package to report accurately; `getName()` on an unnamed module can be `null`, so production libraries should format module names cleanly.

`getDeclaredField("id")` does not find inherited fields. `getDeclaredMethod(...)` likewise only finds directly declared members, whereas `getMethod(...)` performs public method lookup. Do not use `getDeclaredMethod` merely to call a public accessor; that change easily breaks inheritance support.

If deep reflection is needed under a legacy compatibility contract, put it behind a dedicated **opt-in** feature with messages stating the specific module requirements, rather than operating silently. Any failure to open access should report the reason instead of attempting tricks to bypass JDK limits.

## 9. Two-Module Example and the Right Fix Path

The application has a data module:

~~~java
// com.example.model/module-info.java
module com.example.model {
    exports com.example.model.api;
}
~~~

The integration library has a module:

~~~java
// com.example.mapper/module-info.java
module com.example.mapper {
    requires com.example.model;
}
~~~

The library can use `public` classes and `public` methods in `com.example.model.api` under the exported contract. It should not try by default to read `private` fields in `com.example.model.internal`.

If an internal class's property needs to be exposed to the mapper, there are two suitable options:

**Option A — Adjust the application's API:** move the required contract to an interface, public DTO/record, or accessor in an exported package. This is usually the most sustainable solution when the user controls both sides' source code.

**Option B — Allow an application-side adapter:** the application passes a callback/method reference, or creates an adapter reading members that the application itself has access to. The library receives results through a public contract without needing permission to view private fields.

If neither A nor B can be applied and a compatibility feature based on deep reflection is required, the module owner can grant permission:

~~~java
module com.example.model {
    exports com.example.model.api;
    opens com.example.model.internal to com.example.mapper;
}
~~~

Even then, the library must check `trySetAccessible()` and handle corresponding operation errors. `opens` does not allow writing `static final` fields or `final` fields of records. Do not advise opening an entire module or opening all packages when only one package needs access.

### Distinguish the Origin of the Error

If a public API sits in an unexported package, the module maintainer must decide whether that package is designed to be an API. Automatically recommending `opens` for every invocation error leads users to accidentally expose internal details. If the intent is only to call a public API, **a properly scoped `exports`** reflects the library contract.

## 10. Role of MethodHandle and Other Runtime Choices

When integration code needs to invoke a method repeatedly, `MethodHandle` can be a suitable tool once an accessible member has been identified. However, `MethodHandles.publicLookup()` or `MethodHandles.lookup()` still abide by corresponding access checks, modules, and lookup modes; they are not automatic ways around unexported packages.

`MethodHandles.privateLookupIn(...)` has its own access conditions, including the package/module permitting private lookup across module boundaries. Replacing `Method.invoke` with `MethodHandle` does not turn a private member into a public API.

For high-performance libraries, method lookup results can be cached by class and signature rather than re-looking them up on every request. Design caches to avoid retaining plugin class loaders too long, and do not cache a permission-denied result as if access rights can never change in any context. Caching should be based on actual use cases and class-loading models rather than complicating basic examples.

When typed interfaces/callbacks exist and calls can be compiled directly, prefer them because they are simple, easy to test, and avoid many runtime errors.

## 11. Verification on Current JDKs

A useful test suite should describe the **access contract** promised by the library:

| Case | Setup | Expectation |
| --- | --- | --- |
| Valid public accessor | Public class, public method, exported package | Reads data successfully. |
| Method does not exist | Configured name `id()` yet type lacks matching method | `NoSuchMethodException` is converted into a configuration error clearly naming type and method. |
| Public member yet unexported package | Model named module contains public method in package not exported to caller | Reports member, declaring module, caller module, and export state; does not recommend unconditional `opens`. |
| Unopened private member | Opt-in deep reflection into private field in named module without opening package | `trySetAccessible()` fails or `setAccessible(true)` throws `InaccessibleObjectException` depending on API path; reports package/module. |
| Purposefully opened private member | Model appropriately `opens package to module` | Deep reflection can access if all other conditions are met. |
| Getter throws exception | Public accessor intentionally throws `IllegalStateException` | Library preserves cause from `InvocationTargetException`, does not label it a JPMS error. |
| Mutable / final field | Reading and writing fields with different modifiers | Does not infer write permission solely from `trySetAccessible()` result. |

To evaluate migrating from class path to module path, run at least two independent configurations and record:

- Actual JDK version (`java -version`).
- Module names of the declaring class and the library.
- `exports`/`opens` status for the package requiring access.
- Member signature and failed operation kind.
- Exception type and root cause.

There is no need to repeat too many identical tests once conditions are verified. What matters is having a positive test for the public API and negative tests for insufficient permission configs; those tests catch regressions when changing JPMS configuration or upgrading JDKs.

## 12. Anti-Patterns to Avoid

**Automatically calling `setAccessible(true)` on every member.** The library easily throws `InaccessibleObjectException` on named modules and forces unnecessary opening of private packages. Only open when a specific compatibility contract exists.

**Catching every exception and recommending `--add-opens`.** `NoSuchMethodException` can come from API versioning, `InvocationTargetException` from user logic; neither is a module issue.

**Logging only "class X inaccessible".** When a method is inherited from a supertype, report `method.getDeclaringClass()`; otherwise users will fix the wrong module or package.

**Using private field names as the library interface.** Refactoring an internal field can break the library even when the public accessor remains intact.

**Skipping access checks after seeing `Modifier.PUBLIC`.** Module exports, declaring class, and caller context can still block invoking the member.

**Fixing errors with internal APIs or bypassing Java restrictions.** This creates dependencies on unstable behavior and complicates JDK upgrades.

## 13. Library Review Checklist

- [ ] Public interface, accessor, constructor, factory, adapter, or callback considered before choosing deep reflection.
- [ ] Uses of reflection explicitly documented: public lookup vs. deep reflection, read vs. write operation.
- [ ] Data module `exports` the exact public API packages the library needs.
- [ ] If deep reflection is needed, the package is purposefully opened to the specific module, with a handling path when unopened.
- [ ] Error messages state member + declaring class + package + owner module + caller module + operation.
- [ ] Missing member errors, access errors, and getter-body errors are handled along three separate paths.
- [ ] Logs record only metadata needed for diagnostics, without outputting sensitive field/object values.
- [ ] Does not assume `trySetAccessible() == true` means every `set` operation is valid.
- [ ] Tested running with named modules and the target JDK, not just the class path in an IDE.

## 14. Self-Check Questions

1. A library only needs to read an object's ID. Why does the `Order::id` callback reduce coupling compared to `getDeclaredField("id")`?
2. Under what scenario can a `public` method in a `public` class be denied when invoked from another named module?
3. What is the difference between `exports` and `opens`? Why should `opens` not be recommended for every error?
4. Why is `method.getDeclaringClass()` needed when reporting access errors instead of only `target.getClass()`?
5. When does `InvocationTargetException` appear, and does it indicate a module error?
6. Does `trySetAccessible()` returning `true` guarantee a `static final` field or a record's `final` field can be written?
7. When reporting the cause of an error, what metadata is sufficient without logging object data values?
8. Why does replacing `Method.invoke` with `MethodHandle` not automatically solve missing access permissions?

## 15. Remember

Sustainable Java library design begins with **public contracts**, receiving data via accessors, interfaces, or callbacks supplied by the application. Use reflection only when genuinely required and clearly identify whether **public lookup** or **deep reflection** is needed. When errors occur, report accurately **which member**, **which declaring class and package**, **which owning module**, **which calling module**, and which operation was denied. This approach helps users fix the right API or JPMS permission while keeping the library aligned with the reflection limits enforced on modern JDKs.
