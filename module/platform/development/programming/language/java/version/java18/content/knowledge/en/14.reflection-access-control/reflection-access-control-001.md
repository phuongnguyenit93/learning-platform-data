# AccessibleObject and When Access Checks Occur When Using Method, Constructor, or Field

> **Chapter:** Reflection Access Control  
> **Module Context:** `JAVA_VERSION_JAVA18` — learn the reflection contract supported on modern JDKs, especially how access is checked when using a member. This content applies to JDK 18 and later and does not rely on deprecated mechanisms for opening access.

## Objectives

After completing this lesson, you will be able to:

- Explain why **finding** a `Method`, `Constructor`, or `Field` via reflection **does not mean you are permitted to use** that member.
- Identify when access checks occur for `Method.invoke()`, `Constructor.newInstance()`, `Field.get()`, and `Field.set()`.
- Use `AccessibleObject.canAccess()` to observe current accessibility, and understand the conditions for `trySetAccessible()` / `setAccessible(true)`.
- Distinguish between errors related to **member lookup**, **access permissions**, **target code execution**, and **data types**.
- Understand the role of `exports` and `opens` in Java's module system.

## 1. Where Does AccessibleObject Sit in the Reflection API?

`java.lang.reflect.AccessibleObject` is the superclass of `Field` and `Executable`; both `Method` and `Constructor` extend `Executable`. These three member types all involve operations related to access control:

| Component | Represented Member | Member Usage Call |
| --- | --- | --- |
| `Method` | Method declared on a type | `method.invoke(receiver, arguments...)` |
| `Constructor` | Constructor of a class | `constructor.newInstance(arguments...)` |
| `Field` | Field of a type | `field.get(receiver)`, `field.set(receiver, value)`, and typed variants |
| `AccessibleObject` | Common base for managing the **suppression of Java language access checks** when permitted | `canAccess(receiver)`, `trySetAccessible()`, `setAccessible(true/false)` |

Normally, Java enforces `public`, `protected`, package-private, `private` access rules, and module boundaries. Reflection still obeys these rules when invoking or accessing a member. `AccessibleObject` provides a mechanism to request **suppression of Java language access checks** for a specific reflected object, but whether that request succeeds depends on JDK and module conditions.

**Key point:** Member lookup APIs and member usage APIs are two separate steps. `getDeclaredMethod("secret")` or `getDeclaredField("token")` can return a reflection object describing a `private` member, while `invoke()` or `get()` still throws `IllegalAccessException`.

## 2. When Access Is Checked: From Lookup to Execution

Consider the typical flow:

```mermaid
flowchart TD
    A["Member lookup: getDeclaredMethod / getDeclaredConstructor / getDeclaredField"] --> B{"Matching declaration exists?"}
    B -- "No" --> C["NoSuchMethodException / NoSuchFieldException"]
    B -- "Yes" --> D["Receive Method / Constructor / Field"]
    D --> E["Optionally call canAccess(receiver) to check"]
    E --> F["Optionally request trySetAccessible() if needed"]
    F --> G["Use: invoke / newInstance / get / set"]
    G --> H{"Language access satisfied or suppression permitted?"}
    H -- "No" --> I["IllegalAccessException"]
    H -- "Yes" --> J["Execute / read / write and check other conditions"]
```

It is important to distinguish:

1. **At lookup time:** `Class.getDeclaredMethod()`, `getDeclaredConstructor()`, and `getDeclaredField()` return metadata for directly declared members, including `private` ones. The fact that a member is `private` does not by itself cause this lookup call to fail.
2. **At explicit check time:** `canAccess(receiver)` returns a `boolean` indicating whether the current caller can access that reflected member. This method **does not grant access**.
3. **At suppression request time:** `trySetAccessible()` attempts to enable suppression of Java language access checks for the reflected object and returns `true` when permitted. `setAccessible(true)` is the corresponding alternative, which can throw `InaccessibleObjectException` if module boundaries do not permit it.
4. **At usage time:** `invoke()`, `newInstance()`, `get()`, or `set()` actually performs the operation targeting the member. If the caller does not have access and suppression has not been permitted, the operation can throw `IllegalAccessException`.

Having previously obtained a `Method`, `Constructor`, or `Field` does not guarantee that a subsequent usage is valid. Access is evaluated based on the caller, member, receiver, and the reflection object's access-suppression state at the time of use.

### Two Tables to Remember

| Question | API | Meaning |
| --- | --- | --- |
| Does the member exist according to lookup criteria? | `getMethod()`, `getDeclaredMethod()`, `getDeclaredConstructor()`, `getDeclaredField()` | Finds the **member**, does not grant permission to invoke |
| Can the current caller access this member? | `canAccess(receiver)` | Observes current accessibility, does not change permissions |
| Can suppression of language access checks be requested? | `trySetAccessible()` / `setAccessible(true)` | Depends on module boundaries and permission conditions |
| Can the member actually be used? | `invoke()`, `newInstance()`, `get()`, `set()` | Checks access at usage time, along with other operation conditions |

## 3. Runnable Example: Same Member, Two Different Moments

The example below compiles and runs on the classpath with two different packages. `Vault` is a `public` class, but it has a `private` method, constructor, and field. The program calls them from a different package to clearly show the first usage being denied.

Structure:

```text
reflection-access-demo/
└── src/
    └── demo/
        ├── model/
        │   └── Vault.java
        └── app/
            └── AccessDemo.java
```

**`src/demo/model/Vault.java`**

```java
package demo.model;

public final class Vault {
    private String token;

    public Vault(String token) {
        this.token = token;
    }

    private Vault() {
        this("from-private-constructor");
    }

    public String preview() {
        return "preview:" + token;
    }

    private String reveal() {
        return "secret:" + token;
    }
}
```

**`src/demo/app/AccessDemo.java`**

```java
package demo.app;

import demo.model.Vault;
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.Method;

public final class AccessDemo {
    public static void main(String[] args) throws ReflectiveOperationException {
        Vault vault = new Vault("A1");

        // Step 1: Member lookup. getDeclared* methods find private members too.
        Method preview = Vault.class.getMethod("preview");
        Method reveal = Vault.class.getDeclaredMethod("reveal");
        Constructor<Vault> privateCtor = Vault.class.getDeclaredConstructor();
        Field token = Vault.class.getDeclaredField("token");

        // Step 2: Query access without changing state.
        System.out.println("public.canAccess=" + preview.canAccess(vault));
        System.out.println("method.canAccess=" + reveal.canAccess(vault));
        System.out.println("ctor.canAccess=" + privateCtor.canAccess(null));
        System.out.println("field.canAccess=" + token.canAccess(vault));
        System.out.println("public.invoke=" + preview.invoke(vault));

        // Step 3: Use private members before suppression is permitted.
        try {
            reveal.invoke(vault);
        } catch (IllegalAccessException expected) {
            System.out.println("method.invoke=IllegalAccessException");
        }

        try {
            privateCtor.newInstance();
        } catch (IllegalAccessException expected) {
            System.out.println("ctor.newInstance=IllegalAccessException");
        }

        try {
            token.get(vault);
        } catch (IllegalAccessException expected) {
            System.out.println("field.get=IllegalAccessException");
        }

        try {
            token.set(vault, "B2");
        } catch (IllegalAccessException expected) {
            System.out.println("field.set=IllegalAccessException");
        }

        // Step 4: In this classpath/unnamed module example, this request is permitted.
        boolean methodOpened = reveal.trySetAccessible();
        boolean ctorOpened = privateCtor.trySetAccessible();
        boolean fieldOpened = token.trySetAccessible();

        System.out.println("method.trySetAccessible=" + methodOpened);
        System.out.println("ctor.trySetAccessible=" + ctorOpened);
        System.out.println("field.trySetAccessible=" + fieldOpened);

        if (methodOpened && ctorOpened && fieldOpened) {
            System.out.println("field.get=" + token.get(vault));
            System.out.println("method.invoke=" + reveal.invoke(vault));
            System.out.println(
                    "ctor.newInstance=" + privateCtor.newInstance().preview());

            token.set(vault, "B2");
            System.out.println("after-field-set=" + preview.invoke(vault));
        }
    }
}
```

In the `reflection-access-demo` directory, using JDK 18 or later:

```sh
javac -encoding UTF-8 -d out src/demo/model/Vault.java src/demo/app/AccessDemo.java
java -cp out demo.app.AccessDemo
```

Expected output on a standard classpath:

```text
public.canAccess=true
method.canAccess=false
ctor.canAccess=false
field.canAccess=false
public.invoke=preview:A1
method.invoke=IllegalAccessException
ctor.newInstance=IllegalAccessException
field.get=IllegalAccessException
field.set=IllegalAccessException
method.trySetAccessible=true
ctor.trySetAccessible=true
field.trySetAccessible=true
field.get=A1
method.invoke=secret:A1
ctor.newInstance=preview:from-private-constructor
after-field-set=preview:B2
```

### Exact Explanation of the Output

- `getDeclaredMethod("reveal")`, `getDeclaredConstructor()`, and `getDeclaredField("token")` **succeed immediately** because the members exist directly in `Vault`. They do not require the caller to be allowed to invoke or access the member.
- `canAccess` for the three `private` members returns `false` for a caller in package `demo.app`, because normal access control still applies.
- When calling `reveal.invoke(vault)`, `privateCtor.newInstance()`, `token.get(vault)`, or `token.set(vault, ...)`, the access check blocks the operation and results in `IllegalAccessException`.
- In this **classpath** example, the classes belong to the unnamed module, whose packages are open for reflective access. Therefore `trySetAccessible()` can enable suppression of Java language access checks on each obtained `Method`, `Constructor`, and `Field` object.
- After enabling access, `Field.get()`, `Field.set()`, `Method.invoke()`, and `Constructor.newInstance()` succeed. The `token` field is not `final`, so in this example setting it via reflection is valid.

**Do not generalize this output to all named modules.** The fact that the classpath allows `trySetAccessible()` does not mean a library can open every `private` member in the JDK or another module.

## 4. Correct Receiver for canAccess, invoke, get, and set

`canAccess(Object obj)` requires an argument matching the member kind:

| Reflection Object | Argument for `canAccess` | Argument When Executing |
| --- | --- | --- |
| Instance `Method` | Instance of the declaring class or a compatible subtype | `method.invoke(instance, ...)` |
| `static` `Method` | `null` | `method.invoke(null, ...)` |
| `Constructor` | `null` | `ctor.newInstance(...)` |
| Instance `Field` | Instance holding that field | `field.get(instance)`, `field.set(instance, value)` |
| `static` `Field` | `null` | `field.get(null)`, `field.set(null, value)` if the field is writable |

Passing `null` for an instance member or passing a receiver of an incompatible type to `canAccess` throws `IllegalArgumentException`, because that is an argument error on the check operation, not a `false` answer about access rights. For a constructor, always pass `null` when checking access because a constructor is not invoked on an existing instance.

`canAccess` is a **check at the time of invocation**, not an unlock command. Similarly, `getModifiers()` showing a member is `public` only describes the modifier; calling the member still requires its enclosing class/package to be accessible under the module contract.

### Access State Belongs to Each Individual Reflection Object

For example:

```java
Method first = Vault.class.getDeclaredMethod("reveal");
Method second = Vault.class.getDeclaredMethod("reveal");

first.trySetAccessible(); // Requested on first
// Do not rely on first to assume second has suppression enabled.
```

`AccessibleObject` suppression applies to the specific reflection object being used; request it directly on the `Method`, `Field`, or `Constructor` that the code will actually use. `setAccessible(false)` disables suppression of Java language access checks on that object, so subsequent uses are subject to normal checks.

## 5. The Nature of trySetAccessible() and setAccessible(true)

Both APIs aim to **enable suppression of Java language access checks** for an `AccessibleObject`:

```java
Method method = Vault.class.getDeclaredMethod("reveal");

if (method.trySetAccessible()) {
    // Only call after the system confirms suppression is permitted.
} else {
    // Redesign the integration point or add appropriate opens.
}
```

- `trySetAccessible()` **returns `true`** if suppression could be enabled; **returns `false`** if it could not be enabled due to module encapsulation rules. It avoids using exceptions as a routine check.
- `setAccessible(true)` attempts to enable the equivalent mode, but can throw `InaccessibleObjectException` when it cannot be enabled.
- `setAccessible(false)` disables suppression. It does not alter the `private`/`public` modifier declared in bytecode.
- Even when suppression is enabled, the member must still satisfy **other conditions** of the operation: valid receiver, argument count/types, class initialization capability, and write rules for `final` fields.

Do not explain `trySetAccessible()` as "changing the member to public". It only changes language access checking on **the reflection object**, within what the module allows.

### Named Module Boundaries: exports vs opens

Suppose `Vault` code belongs to module `vault.module` and the reflection application belongs to module `inspector.module`. When `vault.module` only declares:

```java
module vault.module {
    exports demo.model;
}
```

`exports` allows other modules to access `public` classes and `public` members of the exported package. However, `exports` **does not by itself allow** `inspector.module` to gain access to invoke `private Vault.reveal()` via reflection. `getDeclaredMethod("reveal")` can still find the declaration, while `trySetAccessible()` on that method returns `false` for a caller in another module when the package has not been opened accordingly.

When the module provider intentionally allows deep reflection from `inspector.module`, it can declare:

```java
module vault.module {
    exports demo.model;
    opens demo.model to inspector.module;
}
```

Now package `demo.model` is selectively opened to `inspector.module`, and under normal conditions, `trySetAccessible()` on `private` members in that package can succeed.

How to understand this:

| Module Configuration Providing Member | Access to `public` API from Another Module | Suppress Access Checks for `private` from Another Module |
| --- | --- | --- |
| Only `exports pkg;` | Yes, if the calling module reads the providing module | No, not from `exports` alone |
| `exports pkg; opens pkg to caller.module;` | Yes, if the calling module reads the providing module | Possible, for the specified module |
| `opens pkg to caller.module;` (without `exports`) | Does not allow using `public` types via normal language access solely from `opens` | Allows deep reflective access under corresponding conditions |
| Classes in the same module | Declared Java access rules still apply | `setAccessible` can suppress checks within the same module |

In modular Java applications, prefer explicit public APIs. If a framework needs to read/write private members, configure `opens` for the exact package and recipient module according to the application's contract. Do not assume internal JDK packages are open by default.

## 6. Which Exceptions Appear at Which Stage?

| Situation | Stage | Result to Distinguish |
| --- | --- | --- |
| `getDeclaredMethod("missing")` finds no matching method | Lookup | `NoSuchMethodException` |
| `getDeclaredField("missing")` finds no matching field | Lookup | `NoSuchFieldException` |
| `getDeclaredConstructor(...)` finds no matching constructor | Lookup | `NoSuchMethodException` |
| `trySetAccessible()` is restricted by module | Suppression request | Returns `false` |
| `setAccessible(true)` is restricted by module | Suppression request | `InaccessibleObjectException` |
| `Method.invoke()` on a private method without access permission | Usage | `IllegalAccessException` |
| `Constructor.newInstance()` on a private constructor without access permission | Usage | `IllegalAccessException` |
| `Field.get()/set()` on a private field without access permission | Usage | `IllegalAccessException` |
| Call is permitted, but **inner method/constructor** throws an exception | Target execution | `InvocationTargetException` wrapping the target's cause |
| Receiver, parameter type, or assigned value is incompatible | Usage | May be `IllegalArgumentException` |
| Attempt to write a non-modifiable `final` field | Field write | May be `IllegalAccessException` even when access suppression is enabled |

`InvocationTargetException` and `IllegalAccessException` are especially easy to confuse when testing `Method.invoke()`. The first indicates that the target code was invoked and then threw an error, whereas the second indicates that reflection did not have permission to perform the call.

Classification example:

```java
try {
    method.invoke(receiver);
} catch (IllegalAccessException accessProblem) {
    // Caller is not permitted to access the method during this invoke.
} catch (java.lang.reflect.InvocationTargetException targetProblem) {
    // Method was invoked and the target code itself threw an exception.
    Throwable cause = targetProblem.getCause();
    System.err.println("Target failed: " + cause);
}
```

**Note on `final` fields:** Suppressing access checks does not mean having permission to write every `final` field. `static final` fields and certain other `final` groups (such as fields of a record or hidden class) belong to the group **that cannot be modified via reflection**. Enabling access, when allowed, is primarily for reading these fields. Use constructors or intentional immutable APIs instead of trying to update `final` state via reflection.

## 7. Verification in a Real System

When you see reflection finding a member but failing at usage time, proceed in order:

1. **Identify the member:** record `getDeclaringClass()`, `getName()`, `getModifiers()`, and the `Method`/`Constructor`/`Field` type. Do not confuse signature mismatch errors with access errors.
2. **Identify caller and receiver:** which package/module is the caller in? Does the receiver have the required type? `canAccess(null)` is for `static` members and constructors; instance members require an appropriate receiver.
3. **Check accessibility:** call `canAccess(receiver)` on the reflection object used at the actual `invoke`/`get`/`set` site, and record the result.
4. **If deep reflection is needed, check module policy:** has the providing module opened the package to the calling module via `opens`? This permission needs to be designed at the module boundary.
5. **Only request suppression with good reason:** use `trySetAccessible()` and handle the `false` branch instead of assuming all private members can be opened.
6. **Classify exceptions at the operation:** `IllegalAccessException` is an access issue; `InvocationTargetException` is an error from target code; `IllegalArgumentException` usually involves receiver/arguments; writing `final` fields has additional rules.

### Practical Scenario

A data mapping library uses `getDeclaredField("id")` to find an entity's `private` field. The field exists and lookup succeeds, but `field.set(entity, value)` throws `IllegalAccessException`. The developer needs to ask: is the library allowed to access the `private` field; which named module does the entity belong to; does the package have `opens` for the mapping module; and is the field writable (especially if `final`). If access cannot be opened, switch to a constructor, factory, or appropriate public API.

With the same access checks, handling differs depending on the application's purpose: a metadata inspector may only need to read `Method`/`Field` without invoking; an execution framework needs proper access permissions and must be able to justify why those permissions are granted.

## 8. Self-Check

**Question 1.** `getDeclaredMethod("secret")` returns a `Method` with the `private` modifier. Does finding the method confirm that `invoke()` can be called?

> Not yet. Lookup determines that the member exists; access is checked separately at usage time. `invoke()` may throw `IllegalAccessException`.

**Question 2.** `field.canAccess(entity)` returns `false`. Does that mean the field does not exist or has been removed?

> No. The field has already been found; `false` only indicates that the current caller cannot access the field via that reflection object with the provided receiver.

**Question 3.** Why is `constructor.canAccess(null)` valid syntax, whereas `field.canAccess(null)` can be wrong?

> A constructor has no receiver instance, so `null` is passed. For an instance field, you must pass an object holding the field; only a static field uses `null`.

**Question 4.** A package has `exports` for the calling module; is that enough for `trySetAccessible()` to open a `private` field?

> No. `exports` serves the public API. To allow another module deep access via reflection, the package must be appropriately `opens` or fall under another case allowed by the API contract.

**Question 5.** A method is validly accessible, but its body throws `IllegalStateException`. When called via `Method.invoke()`, what is the outer exception typically thrown?

> `InvocationTargetException`; use `getCause()` to inspect the error thrown by the code inside the method.

**Question 6.** `trySetAccessible()` returns `true` for a `static final` field. Can you assume a new value can be written using `Field.set()`?

> No. Being able to suppress access checks does not remove the rules restricting writes to `final` fields; `static final` belongs to the group that cannot be modified via reflection under the modern contract.

## Reference Documentation (Java SE API)

- [AccessibleObject — `canAccess()`, `trySetAccessible()`, `setAccessible()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AccessibleObject.html): conditions for suppressing access checks, including module rules.
- [Method — `invoke()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html): access checks and handling exceptions from the target call.
- [Constructor — `newInstance()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Constructor.html): creating instances via a reflected constructor.
- [Field — `get()` / `set()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Field.html): reading/writing fields, type conversions, and `final` field restrictions.
- [InaccessibleObjectException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/InaccessibleObjectException.html): error when access-check suppression cannot be enabled.

**Remember:** **Lookup** returns metadata; **`canAccess()`** observes accessibility; **`trySetAccessible()`** requests permission to suppress checks within module limits; and **`invoke()` / `newInstance()` / `get()` / `set()`** perform the actual operation subject to access permissions and validity conditions at usage time.
