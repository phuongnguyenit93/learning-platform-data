# unreflectGetter() and unreflectSetter(): Verifying Permissions and Final Field Limits

## 1. Goal and Context

Reflection lets you look up a `Field` from a class name and field name. The Method Handle API also lets you turn that `Field` into a strongly typed invocable object: `MethodHandles.Lookup.unreflectGetter(Field)` creates a handle that reads the value, while `unreflectSetter(Field)` creates a handle that writes the value. Both are very useful in mappers, serializers, metadata-processing frameworks, and data converters.

However, there are two boundaries you must check carefully:

1. **Access permissions:** finding a `Field` does not mean you are permitted to create a getter or setter handle, especially when the field is `private` or the class lives in a package of another named module.
2. **Immutability:** permission to read a `final` field does not imply permission to mutate that field. Restrictions on final instance fields were further tightened starting in JDK 26 via JEP 500.

This lesson belongs to the **Lookup and Adapters** chapter of module `JAVA_VERSION_JAVA18`. The material focuses on `MethodHandle`, `Lookup`, Reflection, and module contracts that still apply on modern JDKs, aligning with the goal of verifying APIs directly on the JDK currently in use. Do not treat mutating `final` fields via deep reflection as an ordinary programming technique.

After this lesson, you will be able to:

- Predict the `MethodType` of getters and setters for instance and static fields.
- Use `unreflectGetter()`, `unreflectSetter()`, and `invokeExact()` for validly accessible fields.
- Distinguish permission to create a handle from invoking the handle and from the `accessible` state of the `Field` object.
- Verify `private` restrictions and `opens`/`exports` behavior across named modules.
- Distinguish limits for `final` instance fields, `static final` fields, record fields, and hidden-class fields.
- Understand the JDK 26+ policy on final-field mutation and avoid relying on behavior that is being restricted.
- Choose `findGetter`/`findSetter`, `unreflectVarHandle`, or public accessors when appropriate.
- Write tests that clearly record `IllegalAccessException` and `WrongMethodTypeException`.

## 2. What Do unreflectGetter() and unreflectSetter() Do?

Both methods belong to `java.lang.invoke.MethodHandles.Lookup`:

~~~java
MethodHandle getter = lookup.unreflectGetter(field);
MethodHandle setter = lookup.unreflectSetter(field);
~~~

Where:

- `field` is an already-obtained `java.lang.reflect.Field`.
- `lookup` is a `MethodHandles.Lookup` representing the lookup class's access privileges.
- `getter` and `setter` are `MethodHandle` instances with fixed signatures described by `MethodType`.
- Both methods can throw `IllegalAccessException` right at **handle creation time** if access permissions do not satisfy the contract.
- If the field is `final`, creating a setter is also subject to the specific restrictions of `Field.set(...)` and modern final-field mutation policy.

A difference from `Field.get`/`Field.set`: a `MethodHandle` is a **capability** created after checking permissions. Once the caller holds a reference to the handle, invocations through the handle do not repeat `Lookup` access checks on each `invokeExact`. Therefore, **do not leak handles to untrusted code** if a handle grants access to a non-public member.

### Getters and Setters Are Not Java Methods Declared in Source Code

`unreflectGetter`/`unreflectSetter` do not require the class to declare methods named `getX()` or `setX()`. They refer directly to the underlying field identified by `Field`.

For example, if a class has an `int counter` field, you can create a getter handle even if the class **does not declare** a `getCounter()` method. This is direct field access, not a JavaBeans property accessor.

## 3. MethodHandle Types: Instance and Static

Suppose class `C` contains a field of type `T`. The `MethodType` depends on whether the field is static or instance.

| Field | Getter Handle | Setter Handle |
| --- | --- | --- |
| `T C.field` (instance) | `(C)T` | `(C,T)void` |
| `static T C.field` | `()T` | `(T)void` |

For an instance field, the getter takes a **receiver** of the field's declaring class (or an appropriate subtype); the setter takes the receiver and the value to write. For a static field, neither handle **takes a receiver**.

Expected signature examples:

~~~text
Sample.count    : int      -> getter (Sample)int, setter (Sample,int)void
Sample.global   : int      -> getter ()int,       setter (int)void
Sample.memo     : String   -> getter (Sample)String, setter (Sample,String)void
~~~

You can verify these with `MethodHandle.type()`, or compare against `MethodType.methodType(...)`.

### invokeExact Has a Strict Type Contract

For a handle of type `(Sample)int`, a valid invocation is:

~~~java
int count = (int) getter.invokeExact(sample);
~~~

The following call is not equivalent:

~~~java
// Example of an incorrect call-site signature:
Object count = getter.invokeExact(sample);
~~~

`invokeExact` requires the call-site descriptor to match `handle.type()` **exactly**. Calling with return type `Object` instead of `int` results in `WrongMethodTypeException`; `invoke` allows permitted conversions following `asType` rules. Do not assume all conversions happen automatically as in `Field.get(...)` or `Field.set(...)`.

## 4. Runnable Example: Accessible Instance and Static Fields

Create file `FieldHandleLab.java`:

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.reflect.Field;

public class FieldHandleLab {
    public static final class Sample {
        public int count = 7;
        public static int global = 2;

        private String memo = "demo";

        // Final fields are solely for demonstrating read access and setter restrictions.
        public final long id = 123L;
        public static final int VERSION = 3;
    }

    public record Receipt(int code) {
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup ownLookup = MethodHandles.lookup();
        Sample sample = new Sample();

        // Instance field: (Sample)int and (Sample,int)void
        Field countField = Sample.class.getDeclaredField("count");
        MethodHandle getCount = ownLookup.unreflectGetter(countField);
        MethodHandle setCount = ownLookup.unreflectSetter(countField);

        assertType(getCount, MethodType.methodType(int.class, Sample.class));
        assertType(setCount,
                MethodType.methodType(void.class, Sample.class, int.class));

        int before = (int) getCount.invokeExact(sample);
        setCount.invokeExact(sample, 11);
        int after = (int) getCount.invokeExact(sample);

        System.out.println("count: " + before + " -> " + after);

        // Static field: ()int and (int)void
        Field globalField = Sample.class.getDeclaredField("global");
        MethodHandle getGlobal = ownLookup.unreflectGetter(globalField);
        MethodHandle setGlobal = ownLookup.unreflectSetter(globalField);

        assertType(getGlobal, MethodType.methodType(int.class));
        assertType(setGlobal, MethodType.methodType(void.class, int.class));

        int oldGlobal = (int) getGlobal.invokeExact();
        setGlobal.invokeExact(9);
        int newGlobal = (int) getGlobal.invokeExact();

        System.out.println("global: " + oldGlobal + " -> " + newGlobal);

        // Both classes are nestmates: lookup from the outer class can see
        // the nested class's private field.
        Field memoField = Sample.class.getDeclaredField("memo");

        try {
            MethodHandles.publicLookup().unreflectGetter(memoField);
            throw new AssertionError("Expected a private access failure");
        } catch (IllegalAccessException expected) {
            System.out.println("publicLookup cannot read private memo");
        }

        MethodHandle getMemo = ownLookup.unreflectGetter(memoField);
        MethodHandle setMemo = ownLookup.unreflectSetter(memoField);

        String oldMemo = (String) getMemo.invokeExact(sample);
        setMemo.invokeExact(sample, "updated");
        String newMemo = (String) getMemo.invokeExact(sample);

        System.out.println("memo: " + oldMemo + " -> " + newMemo);

        // Reading a final field succeeds when appropriate access rights exist.
        Field idField = Sample.class.getDeclaredField("id");
        MethodHandle getId = ownLookup.unreflectGetter(idField);
        long id = (long) getId.invokeExact(sample);
        System.out.println("id (read-only): " + id);

        // Do not enable accessible or request permission to mutate final fields.
        // An ordinary setter for a final field is not granted.
        expectSetterRejected(ownLookup, idField);

        // Static final cannot have a setter via unreflectSetter.
        Field versionField = Sample.class.getDeclaredField("VERSION");
        expectSetterRejected(ownLookup, versionField);

        // A record component field is private final: cannot be written.
        Field recordField = Receipt.class.getDeclaredField("code");
        MethodHandle getCode = ownLookup.unreflectGetter(recordField);
        Receipt receipt = new Receipt(55);
        int code = (int) getCode.invokeExact(receipt);
        System.out.println("record code: " + code);
        expectSetterRejected(ownLookup, recordField);
    }

    private static void assertType(MethodHandle handle, MethodType expected) {
        if (!handle.type().equals(expected)) {
            throw new AssertionError(
                    "Expected " + expected + ", got " + handle.type());
        }
    }

    private static void expectSetterRejected(
            MethodHandles.Lookup lookup,
            Field field) throws Exception {

        try {
            lookup.unreflectSetter(field);
            throw new AssertionError(
                    "Unexpected writable final field: " + field);
        } catch (IllegalAccessException expected) {
            System.out.println(
                    "Setter rejected: "
                            + field.getDeclaringClass().getSimpleName()
                            + "." + field.getName());
        }
    }
}
~~~

Run on the target JDK:

~~~sh
javac FieldHandleLab.java
java FieldHandleLab
~~~

Typical output:

~~~text
count: 7 -> 11
global: 2 -> 9
publicLookup cannot read private memo
memo: demo -> updated
id (read-only): 123
Setter rejected: Sample.id
Setter rejected: Sample.VERSION
record code: 55
Setter rejected: Receipt.code
~~~

Points to note:

1. `Sample` is declared `public static` inside a public outer class, so `publicLookup()` can use eligible public members. However, `memo` is private, so creating a getter via public lookup is rejected.
2. `MethodHandles.lookup()` called from `FieldHandleLab` has private access to its nestmate `Sample`; this **does not mean** every lookup has access to private fields in other classes.
3. `id`, `VERSION`, and `Receipt.code` are read successfully when permitted, yet the code **does not attempt to call `setAccessible(true)` on final fields**. Setters are rejected by default.
4. In a compiled program, optimizations may apply to `static final` constants; reading a field via a handle does not imply permission to mutate constants.
5. Specific outcomes depend on the exact source, compiler, and runtime version; if access conditions or mutation mechanisms change, analyze against the API contract rather than looking solely at messages.

## 5. Discovering a Field Differs From Permission to Create a Handle

Code can locate a private field:

~~~java
Field secret = SomeType.class.getDeclaredField("secret");
~~~

Yet this statement is **only discovery**, not granting permission. When calling:

~~~java
MethodHandle getter = MethodHandles.lookup().unreflectGetter(secret);
~~~

if `secret` is not accessible to the lookup class under Java/JPMS rules, `unreflect` can throw `IllegalAccessException`.

### When Permissions Are Checked

The `Lookup.unreflectGetter(Field)` and `Lookup.unreflectSetter(Field)` contract specifies:

- If the `Field` does **not** have its accessible flag enabled, permissions are checked **at handle creation time**, on behalf of the lookup class.
- If the `Field` **has** validly enabled its accessible flag, the `Field` object's suppression of Java language access checks is honored during unreflection.
- Enabling the accessible flag **does not allow** bypassing every `final` restriction; final writability is a separate condition.
- Once validly created, the handle carries the capability to use that member. Do not share private getters/setters with untrusted code.

Example of explicitly testing permission:

~~~java
Field field = Account.class.getDeclaredField("memo");

boolean enabled = field.trySetAccessible();
if (!enabled) {
    throw new IllegalStateException(
            "Package containing Account is not open to this caller");
}

MethodHandle getter =
        MethodHandles.lookup().unreflectGetter(field);
~~~

The snippet above is valid only if the caller **is actually permitted** to enable the accessible flag. Across distinct named modules, a library needs `opens` on the corresponding package for the calling module; `exports` for the public API is normally **not enough** for deep access to private members.

### trySetAccessible Does Not Promise a Setter for Final Fields

`field.trySetAccessible() == true` means only that Java language access checks can be suppressed under permitted conditions. For `final` fields, you must **additionally** consider the `Field.set` contract and final-field-mutation policy. Never write code assuming "if accessible succeeded, `unreflectSetter` will definitely succeed."

## 6. `exports`, `opens`, and `Lookup` in Named Modules

Suppose there are two named modules:

~~~text
src/
├── demo.model/
│   ├── module-info.java
│   └── demo/model/Account.java
└── demo.consumer/
    ├── module-info.java
    └── demo/consumer/Main.java
~~~

### Module Providing the Class

`src/demo.model/module-info.java`:

~~~java
module demo.model {
    exports demo.model;
    opens demo.model to demo.consumer;
}
~~~

`src/demo.model/demo/model/Account.java`:

~~~java
package demo.model;

public final class Account {
    public int count = 1;
    private String memo = "sample";

    public String memo() {
        return memo;
    }
}
~~~

`exports demo.model;` exposes the public API to consumers. `opens demo.model to demo.consumer;` permits the consumer to use **deep reflection** on private members in this package.

### Consumer Module

`src/demo.consumer/module-info.java`:

~~~java
module demo.consumer {
    requires demo.model;
}
~~~

`src/demo.consumer/demo/consumer/Main.java`:

~~~java
package demo.consumer;

import demo.model.Account;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.reflect.Field;

public final class Main {
    public static void main(String[] args) throws Throwable {
        Account account = new Account();
        MethodHandles.Lookup caller = MethodHandles.lookup();

        // Public field in an exported package.
        Field countField = Account.class.getDeclaredField("count");
        MethodHandle countGet = caller.unreflectGetter(countField);
        int count = (int) countGet.invokeExact(account);
        System.out.println("public count = " + count);

        // Discovery finds the private field, but a normal lookup from the
        // consumer module does not automatically have PRIVATE access to Account.
        Field memo = Account.class.getDeclaredField("memo");
        try {
            caller.unreflectGetter(memo);
            throw new AssertionError("Expected IllegalAccessException");
        } catch (IllegalAccessException expected) {
            System.out.println("Direct private getter lookup rejected");
        }

        // Approach 1: Field is legally made accessible thanks to opens.
        if (!memo.trySetAccessible()) {
            throw new IllegalStateException("Package not opened");
        }
        MethodHandle getMemo = caller.unreflectGetter(memo);
        System.out.println((String) getMemo.invokeExact(account));

        // Approach 2: create a Lookup with private access to the target class.
        MethodHandles.Lookup privateLookup =
                MethodHandles.privateLookupIn(Account.class, caller);

        Field fresh = Account.class.getDeclaredField("memo");
        MethodHandle getWithPrivateLookup =
                privateLookup.unreflectGetter(fresh);
        MethodHandle setWithPrivateLookup =
                privateLookup.unreflectSetter(fresh);

        System.out.println((String) getWithPrivateLookup.invokeExact(account));
        setWithPrivateLookup.invokeExact(account, "updated by consumer");
        System.out.println(account.memo());
    }
}
~~~

Run from the project root directory:

~~~sh
javac -d mods --module-source-path src -m demo.model,demo.consumer
java --module-path mods -m demo.consumer/demo.consumer.Main
~~~

Typical output:

~~~text
public count = 1
Direct private getter lookup rejected
sample
sample
updated by consumer
~~~

### Try Removing `opens`

Change the library module descriptor to:

~~~java
module demo.model {
    exports demo.model;
}
~~~

Recompile both modules and re-run:

- Reading `count` with the public getter handle still succeeds.
- `caller.unreflectGetter(memo)` is still denied.
- `memo.trySetAccessible()` will not grant deep reflection access to the consumer.
- `privateLookupIn(Account.class, caller)` also fails because the package is not opened to the caller.

Depending on test structure, failure occurs at `trySetAccessible` or `privateLookupIn`; do not interpret `Class.getDeclaredField` succeeding as proof that reading the field is permitted.

## 7. When to Use findGetter/findSetter Instead of unreflect?

`Lookup` provides two API groups:

| Group | Input | Best Suited When |
| --- | --- | --- |
| `unreflectGetter(Field)`, `unreflectSetter(Field)` | Already have a `Field` from Reflection | A framework is scanning annotations, iterating fields, or receiving `Field` objects |
| `findGetter(Class, String, Class)`, `findSetter(Class, String, Class)` | Know class, field name, and field type | Creating a handle directly without calling `getDeclaredField` first |
| `findStaticGetter(...)`, `findStaticSetter(...)` | Class, name, and type of a static field | Targeting a specific static field |

Example of a public instance field:

~~~java
MethodHandles.Lookup lookup = MethodHandles.lookup();

MethodHandle byName = lookup.findGetter(
        FieldHandleLab.Sample.class, "count", int.class);

MethodHandle byField = lookup.unreflectGetter(
        FieldHandleLab.Sample.class.getDeclaredField("count"));

System.out.println(byName.type());  // (Sample)int
System.out.println(byField.type()); // (Sample)int
~~~

Both approaches require valid access permissions. `findSetter` is not a way around `final` field restrictions: looking up a normal setter does not grant permission to write a final field.

When a framework already holds a `Field`, `unreflectGetter`/`unreflectSetter` avoids repeating a field lookup by name. When code knows the class and name upfront, `findGetter`/`findSetter` can express intent more directly. There is no guarantee one side is always faster; compare only with benchmarks matching your workload.

## 8. Final Fields: Being Readable Does Not Mean Writable

`final` indicates that a field has special initialization and immutability semantics. The Java compiler and JVM can rely on final-field semantics assumptions. Mutating a final field after an object has been published can make program behavior unpredictable, including different read sites observing different values.

Let us classify them:

| Field Kind | Getter With Valid Permissions | Setter via `unreflectSetter` |
| --- | --- | --- |
| Non-final instance `int count` | Yes | Yes, when corresponding write access is granted |
| Non-final static `static int global` | Yes | Yes, when corresponding write access is granted |
| Instance `final` in an ordinary class | Yes | No by default; only under **very narrow** conditions permitted by `Field.set` and final-field mutation policy |
| `static final` | Yes | **No**, even if `setAccessible(true)` is called |
| Record `final` field | Yes if read access exists | **No** |
| Hidden-class `final` field | Yes if read access exists | **No** |

### `static final`: No Write Exception via `unreflectSetter`

Given:

~~~java
public static final String PROTOCOL = "v1";
~~~

`unreflectGetter` can read it when the caller has access. However, `unreflectSetter` is not permitted to create a writable handle for a field that is both `static` and `final`. Calling `setAccessible(true)` does not make this field writable.

### Record and Hidden-Class Final Fields

Record components are represented by final instance fields inside the record. These final fields belong to the category that forbids writing via deep reflection, even though you can access them for reading when validly authorized.

Likewise, final fields declared in a hidden class are not eligible for the write exception applicable to ordinary final instance fields. Do not use bytecode tricks or unpublished APIs to circumvent that boundary.

### Why Are Ordinary Instance Finals Still Mentioned as Having an Exception?

The `Lookup.unreflectSetter` documentation notes that setters for final fields are blocked **except in certain narrow situations** matching `Field.set`. Historically, this mechanism primarily served deserialization/reconstruction. However, **it is not a general contract allowing `final` mutation after initialization**.

Even when a JDK allows creating a setter handle in a special circumstance, changing a final value after an object is in use can violate optimization assumptions and invariants. Application design should supply data via constructors, factories, builders, or new objects, not via final-field mutation.

## 9. JDK 26+ and JEP 500: Final-Field Mutation Is Being Tightened

**JEP 500 – Prepare to Make Final Mean Final**, introduced in JDK 26, adds warnings and runtime options to restrict mutating final instance fields via deep reflection. `MethodHandles.Lookup.unreflectSetter(Field)` is among the *mutation methods* subject to this policy.

Key points:

- Final-field mutation depends on more than `setAccessible(true)`. It also involves the permissions of the **module performing the mutation**, openness of the target package, and the kind of field.
- On JDK 26, the default mode issues a warning for ungranted mutations (`warn`). A future JDK release may switch the default to `deny`. **Always check the documentation and options of your actual JDK** rather than assuming the default mode will not change.
- For `unreflectSetter`, the event/warning can occur at the step of **creating a writable handle** for the final field, not only when invoking the handle.
- `--enable-final-field-mutation=...` is the permission mechanism for genuinely unavoidable cases and must satisfy additional access conditions. It **does not** allow mutating `static final`, record finals, or hidden-class finals.
- `--illegal-final-field-mutation=deny` is useful for testing whether an application relies on mutation behavior that is being restricted, on JDKs supporting the option.

### Compatibility Testing, Not a Default Coding Style

On JDK 26 or a JDK supporting the corresponding options, you can run your application's test suite with:

~~~sh
java --illegal-final-field-mutation=deny -jar app.jar
~~~

This detects dependencies that still attempt to create writable setters for ordinary final instance fields without explicit authorization. If a program only **reads** final fields or uses public accessors, it needs no final-field mutation permission.

If a library genuinely relies on deserialization/reconstruction via final-field mutation, read JEP 500 and the migration guide for your exact JDK, and consider replacing the library or changing the design first. Do not add `--enable-final-field-mutation=ALL-UNNAMED` broadly just to silence warnings.

### Two Separate Barriers: Module `opens` and Mutation Permission

A package declaration `opens p to m` permits module `m` to **attempt deep reflection** on non-public members. However, `opens` **does not automatically grant permission to mutate final fields** under JEP 500. Conversely, enabling final-field mutation for a module **does not automatically open packages** encapsulated by JPMS.

Thus, for an ordinary final instance field on JDK 26+, you must consider simultaneously:

1. Can the `Field`'s accessible flag be legally enabled?
2. Does the field belong to the group eligible for the mutation exception (non-static, ordinary class, not record/hidden)?
3. Is the mutating module granted the necessary permission, or is the runtime currently in a temporary warning policy?
4. Does the package declaring the field have the required module relationship?
5. Is the mutation genuinely within the narrow reconstruction scenario before the object is published?

In ordinary applications, the answer should be: **do not create setter handles for final fields**.

## 10. `unreflectVarHandle` Is Not the Same as `unreflectSetter`

`MethodHandles.Lookup.unreflectVarHandle(Field)` creates a `VarHandle` rather than a `MethodHandle`. It differs from `unreflectGetter`/`unreflectSetter` in two easily confused ways:

- `unreflectVarHandle` performs access checks against the **lookup class**, **regardless of the Field's accessible flag**. Do not assume `field.setAccessible(true)` makes `unreflectVarHandle` bypass those checks.
- `VarHandle` exposes **access modes** such as `get`, `set`, volatile, and compare-and-set depending on the field kind. For final fields, write modes such as `SET` are unsupported; reading can still be valid when the caller has permission.

Illustrative example:

~~~java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;
import java.lang.reflect.Field;

Field count = FieldHandleLab.Sample.class.getDeclaredField("count");

VarHandle variable =
        MethodHandles.lookup().unreflectVarHandle(count);

FieldHandleLab.Sample sample = new FieldHandleLab.Sample();
int current = (int) variable.get(sample);
variable.set(sample, current + 1);
~~~

`VarHandle` suits problems requiring variable access control and memory ordering; it is not a shortcut for writing to final fields. Do not take a `MethodHandle` benchmark and extrapolate `VarHandle` performance, as the two APIs have different invocation shapes and semantics.

## 11. Matrix-Based Testing of Permissions and Final Limits

Build tests around both **field kinds** and **access contexts**, rather than testing only a single "setter creation works" case.

| Test Case | Setup | Expectation |
| --- | --- | --- |
| Public non-final instance | Public type in exported package | Getter/setter handles succeed with sufficient lookup |
| Public non-final static | Public type in exported package | Getter has no receiver; setter takes one value |
| Private non-final instance, same nest | Lookup from nestmate with private access | Getter/setter created and invoked |
| Private non-final instance, other module without `opens` | Under-privileged caller lookup | Unreflection fails with `IllegalAccessException` |
| Private non-final instance, opened package and `Field.trySetAccessible()` succeeds | Authorized module | Handles can be created from reflected `Field` |
| Ordinary final instance field, accessible not enabled | No mutation privilege | Getter can succeed; setter is rejected |
| `static final` | Even when `Field` accessible is legally enabled | Setter is always rejected |
| Record `final` | Even with deep read access | Setter is rejected |
| Hidden-class `final` | Even with deep read access | Setter is rejected |
| Ordinary `final` under `deny` policy | No extra mutation privilege | Mutation/setter is not granted |

Some tests are meaningful only on JDKs supporting JEP 500 policies. Do not mistake behavior on an older JDK for mandatory behavior on newer releases.

### Example Check to Avoid Accidentally Creating a Final Setter

~~~java
import java.lang.reflect.Field;
import java.lang.reflect.Modifier;

static MethodHandle writableHandle(
        MethodHandles.Lookup lookup,
        Field field) throws IllegalAccessException {

    if (Modifier.isFinal(field.getModifiers())) {
        throw new IllegalArgumentException(
                "Refuse to create setter for final field: " + field);
    }
    return lookup.unreflectSetter(field);
}
~~~

This is an **application safety policy**: reject every final field before calling `unreflectSetter`. It does not try to replicate all historical exceptions or runtime policies, yet it is easy to understand, stable, and suitable for programs with no special reconstruction requirements.

## 12. Common Errors and Exceptions

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `NoSuchFieldException` | Wrong field name or confusing declared vs. inherited fields | Check `getDeclaredField`, `getField`, and declaring class |
| `IllegalAccessException` when creating getter | Lookup lacks permission on field or class/package | Check visibility, module, `exports`/`opens`, and accessible flag |
| `trySetAccessible() == false` | Package in another module is not opened to caller | Update module descriptor or provide public accessor |
| `IllegalAccessException` when creating final setter | Field is not writable under `Field.set`/JDK policy | Do not mutate final; use constructor, factory, or new record |
| `WrongMethodTypeException` at `invokeExact` | Call-site descriptor differs from `MethodHandle.type()` | Print `handle.type()` and fix receiver/return/argument types |
| `ClassCastException` or `NullPointerException` when invoking handle | Invalid receiver/value or null receiver | Validate input data and types |
| Static getter invoked with a receiver | Confusing static getter `()T` with instance `(C)T` | Check `Modifier.isStatic` and `handle.type()` |
| `static final` setter rejected | `static final` is not writable via `unreflectSetter` | Do not use `setAccessible` to bypass |
| JDK 26+ warning when creating writable final handle | JEP 500 final-field mutation policy | Remove final mutation or check dependency/JDK migration |
| `unreflectVarHandle` still denied even though `Field` is accessible | VarHandle lookup always checks privileges independently of accessible flag | Create a valid `Lookup`; do not treat `setAccessible` as VarHandle permission |

### Ordered Permission Checks

When troubleshooting errors, check in this order:

1. Does the field exist on the right declaring class?
2. Is the field instance or static? Does the field type match `MethodType`?
3. Is the field `final`? If so, consider dropping the setter path first.
4. From which class/module was the `Lookup` created? Does it have appropriate access rights?
5. If crossing named module boundaries, is the package exported for public access or opened for deep reflection?
6. Has the `Field`'s accessible flag been validly enabled?
7. For a final instance field, does a final-field mutation policy apply on that JDK?
8. Is any private-privileged handle being exposed to untrusted code?

## 13. Practical Design: Prefer Accessors and Immutability

In ordinary business applications, prefer in this order:

1. **Well-designed public or package APIs:** getters, constructors, factories, builders, and invariant-checked update methods.
2. **`MethodHandle` getters/setters for non-final fields when framework access is genuinely needed:** narrow lookup and permissions, prepare handles once, and cache appropriately.
3. **`VarHandle` when memory-ordering semantics are required:** only on supported fields and access modes.
4. **Read-only reflection on final fields when authorized:** do not turn read access into implicit write permission.
5. **Do not mutate final fields to "optimize" or patch published objects:** doing so can break invariants, security, and JIT assumptions.

For example, with a record:

~~~java
record User(int id, String name) {
}

User original = new User(7, "An");
User renamed = new User(original.id(), "Binh");
~~~

Creating a new object expresses intent much more clearly than locating a private final field and trying to obtain a writable handle.

With an ordinary immutable class:

~~~java
final class Config {
    private final int timeoutSeconds;

    Config(int timeoutSeconds) {
        this.timeoutSeconds = timeoutSeconds;
    }

    Config withTimeoutSeconds(int next) {
        return new Config(next);
    }
}
~~~

This yields a contract that is easier to maintain and less coupled to JDK internals than final-field mutation via Reflection.

## 14. Practice Exercises

### Exercise 1: Predict `MethodType`

Given the following fields:

~~~java
class Types {
    String name;
    static long counter;
    boolean active;
}
~~~

Write down the getter and setter `MethodType` signatures for each field. Then use `unreflectGetter`/`unreflectSetter` to verify with `handle.type()`.

### Exercise 2: Compare Two Lookups

Run `FieldHandleLab`. Use `MethodHandles.publicLookup()` to look up a getter for `Sample.memo`, then use `MethodHandles.lookup()` from the nestmate. Explain why one fails and the other succeeds.

### Exercise 3: Verify JPMS

Compile the two-module example. First keep `opens demo.model to demo.consumer;`, then remove that directive. Observe `trySetAccessible()`, `unreflectGetter()`, and `privateLookupIn()`. Explain the difference between public export and deep reflection.

### Exercise 4: Final-Field Matrix

Write tests for an ordinary final instance field, a static final field, and a record component field. First create only getters, then verify that your application policy rejects setters. Do not mutate these fields.

### Exercise 5: Test JDK 26+ Migration

If your JDK supports it, run your test suite with `--illegal-final-field-mutation=deny`. Identify any dependencies that still attempt to create writable setters for final fields. Write an alternative that does not rely on final-field mutation.

### Exercise 6: `unreflectVarHandle`

From the same mutable `Field`, create `MethodHandle` getter/setter and a `VarHandle`; compare access checks, invocation syntax, and access modes. Try with a final field and identify which modes are unsupported.

### Exercise 7: Design a Safe Mapper

A mapper uses Reflection to scan `Field` objects and build an accessor cache. Design a policy:

- Non-final fields: can create setters when permitted.
- Final fields: read-only or initialized via constructor/factory.
- Private fields from other modules: require a public API or qualified `opens`.
- Never return private handles to untrusted plugins.
- Cache keyed distinctly by class loader, field name, field type, and accessor kind.

Explain why this policy is more stable than calling `setAccessible(true)` on every field.

## 15. Key Takeaways

- **`unreflectGetter(Field)` creates a read `MethodHandle`; `unreflectSetter(Field)` creates a write `MethodHandle`.** Handle signatures depend on instance vs. static and field type.
- **Finding a `Field` is not access permission.** If the accessible flag is not enabled, `Lookup` checks permissions right at handle creation time.
- **`invokeExact` requires exact types.** Instance fields take a receiver; static fields take no receiver.
- **The accessible flag and final-field write permission are distinct conditions.** `trySetAccessible()` succeeding does not guarantee `unreflectSetter` for `final` fields.
- **`static final`, record finals, and hidden-class finals cannot have valid setters via `unreflectSetter`.**
- **Ordinary final instance fields have only very narrow mutation exceptions that are being tightened.** Starting in JDK 26, JEP 500 adds warnings/policies; do not rely on mutation as an application design pattern.
- **`opens` permits deep reflection but does not automatically grant final-field mutation.** Nor does `exports` permit reading private fields in another module solely via public API access.
- **`unreflectVarHandle` checks `Lookup` permissions independently of the accessible flag.** `VarHandle` is not a workaround for final fields either.
- **Prefer constructors, factories, builders, and public APIs** to preserve invariants and access boundaries on modern JDKs.

## Official Documentation

- [Oracle Java SE 26 — MethodHandles.Lookup: unreflectGetter, unreflectSetter, unreflectVarHandle](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html).
- [Oracle Java SE 26 — Field: setAccessible, Field.set, and final-field limitations](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/Field.html).
- [Oracle Java SE 26 — AccessibleObject: trySetAccessible and canAccess](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/AccessibleObject.html).
- [Oracle Java SE 26 — Mutation methods](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/doc-files/MutationMethods.html).
- [OpenJDK — JEP 500: Prepare to Make Final Mean Final](https://openjdk.org/jeps/500).
- [Oracle JDK 26 Migration Guide — Preparing for Final Field Mutation Restrictions](https://docs.oracle.com/en/java/javase/26/migrate/preparing-final-field-mutation-restrictions.html).
- [Oracle Java SE 26 — MethodHandle.invokeExact](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandle.html).
- [Oracle Java SE 26 — VarHandle API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/VarHandle.html).
