# Lookup as a Capability Object for Member Lookup

## 1. Why is Lookup considered a capability object?

In Java, `java.lang.invoke.MethodHandles.Lookup` is a **capability object** used to create `MethodHandle` and `VarHandle` instances for methods, constructors, or fields. A `Lookup` not only knows **which member to look up**, but also knows **which class/module context is permitted to perform the lookup**. That is the core of the **Lookup Privileges** topic.

Two typical ways to obtain one:

~~~java
import java.lang.invoke.MethodHandles;

MethodHandles.Lookup caller = MethodHandles.lookup();
MethodHandles.Lookup publicOnly = MethodHandles.publicLookup();
~~~

This is illustrative code placed inside a Java method. Although they have the same `Lookup` type, the two values do not have the same privileges:

- `MethodHandles.lookup()` returns a lookup with privileges corresponding to the **actual calling class**; this is a *caller-sensitive* method. It can access private members of the calling class and valid nestmates.
- `MethodHandles.publicLookup()` creates a lookup restricted to **public APIs**: public members of public types in packages exported unconditionally under JPMS rules. It does not grant private access on its own.
- `Lookup.in(Target.class)` switches the lookup context to another class without **increasing privileges**; crossing nest, package, or module boundaries may reduce privileges.
- `Lookup.dropLookupMode(...)` creates a lookup that has lost certain privileges.
- `MethodHandles.privateLookupIn(Target.class, callerLookup)` can grant a private lookup to the target **if the caller has sufficient privileges and module conditions permit it**, not as a way to bypass all `private` checks.

**Version note:** `MethodHandles.Lookup` is an active API in modern JDKs. This lesson uses Java 17+ and current module rules, without preview methods or legacy internal-access tricks.

### Objectives

After this lesson, you can explain why passing a `Lookup` delegates lookup privileges, inspect `lookupClass()`/`lookupModes()`, create/invoke handles, understand nestmates, distinguish `exports` from `opens`, handle access errors, and restrict privileges when designing frameworks or untrusted plugins.

## 2. What context does Lookup store?

| API | Meaning |
|---|---|
| `lookupClass()` | The class currently acting as the context used for access checks |
| `lookupModes()` | Bitmask of the access modes that the Lookup still holds |
| `previousLookupClass()` | The class recorded when a Lookup teleports between two modules; usually null for an initial lookup |
| `hasPrivateAccess()` | Has private-access mode per the contract |
| `hasFullPrivilegeAccess()` | Has both `PRIVATE` and `MODULE` access |
| `accessClass(Class<?>)` | Checks whether a class is accessible; does not imply all members are permitted |
| `findVirtual/findStatic/findConstructor` | Looks up and creates a method handle |
| `findGetter/findSetter/findVarHandle` | Creates a field-access handle |
| `in(Class<?>)` | Switches the lookup class without increasing privileges |
| `dropLookupMode(int)` | Drops an access mode and its dependent privileges |

**Key point:** `lookupClass()` is different from the class you want to access. If `Owner` calls `MethodHandles.lookup()` and then passes the Lookup to a framework `Formatter`, the lookup class remains `Owner`. A Lookup does not automatically change to `Formatter` merely because it is passed as a parameter.

A plain `Class<?>` only identifies a type; `Class.getDeclaredMethods()` can reflect that private methods exist, yet **does not carry permission to access them**. `Lookup` combines the class context and privileges to create valid handles.

### Before and after creating a MethodHandle

~~~text
MethodHandles.lookup() in class C
              |
              v
    Lookup { class=C, modes=... }
              |
              v
       findVirtual/findStatic
       findVarHandle/findGetter
              |
      +-------+-------+
      |               |
    Valid          Invalid
      |               |
      v               v
 MethodHandle       IllegalAccessException
 / VarHandle        or member/signature error
      |
      v
 invokeExact/invoke
 get/set/compareAndSet
~~~

`Lookup` normally performs **access checks when creating a direct handle**, unlike Core Reflection which performs checks at operation time. Once created, a handle is a **capability** that can be invoked by code receiving a handle compatible with its type; the receiving code does not have to perform a private lookup again. Therefore **not only the Lookup, but also any created private handle must be protected**.

## 3. Supported access modes

`lookup.lookupModes()` returns a bitmask containing these modes:

| Mode | General privilege |
|---|---|
| `PUBLIC` | Public members subject to module readability/exports conditions |
| `PRIVATE` | Private members of the lookup class and valid nestmates |
| `PROTECTED` | Protected members subject to inheritance and receiver conditions |
| `PACKAGE` | Package-private members belonging to the matching runtime package |
| `MODULE` | Access within the scope of the lookup class's module |
| `UNCONDITIONAL` | Public access to public types in unconditionally exported packages, without requiring readability |
| `ORIGINAL` | Lookup created by the original context, related to capabilities such as caller-sensitive methods |

Having a mode does not mean "accessible everywhere." A lookup with `PRIVATE` does **not** automatically access private fields of any class in the JVM. Nest/module/package rules still apply.

**Subtle point:** `publicLookup()` carries `UNCONDITIONAL`, which differs from the `PUBLIC` mode in lookups bound to a specific module. Avoid writing buggy checks that assume `publicLookup().lookupModes()` must contain the `PUBLIC` bit to be considered public access.

Checking privileges:

~~~java
MethodHandles.Lookup lookup = MethodHandles.lookup();
boolean hasPrivate =
        (lookup.lookupModes() & MethodHandles.Lookup.PRIVATE) != 0;
boolean full = lookup.hasFullPrivilegeAccess();
Class<?> source = lookup.lookupClass();
~~~

This snippet can be placed inside a method with appropriate `MethodHandles` imports. `hasFullPrivilegeAccess()` indicates that the lookup has private/module access for the **permitted context**; it is not "JVM-wide root."

## 4. Choosing a lookup API by member kind

| Method | Member | Lookup signature |
|---|---|---|
| `findStatic(owner,name,type)` | Static method | MethodType consisting of return + declared parameters |
| `findVirtual(owner,name,type)` | Instance method | MethodType excludes receiver; resulting handle includes receiver |
| `findConstructor(owner,type)` | Constructor | MethodType uses `void.class` as return |
| `findGetter/Setter(owner,name,fieldType)` | Instance field | Receiver and field type |
| `findStaticGetter/Setter` | Static field | No instance receiver |
| `findVarHandle` | Instance field | Read/write/atomic per VarHandle access modes |
| `findStaticVarHandle` | Static field | Static field |
| `findSpecial` | Invokespecial-like | Specific rules, not arbitrary bypass of virtual dispatch |
| `unreflect(Method)` | From reflection Method | Still performs access checks |
| `accessClass(Class)` | Class access | Does not create a handle |

Public virtual method example:

~~~java
MethodHandles.Lookup pub = MethodHandles.publicLookup();
MethodHandle upper = pub.findVirtual(
        String.class, "toUpperCase",
        MethodType.methodType(String.class));
String result = (String) upper.invokeExact("java");
~~~

This illustrative snippet sits inside a `throws Throwable` method with imports for `MethodHandle`, `MethodHandles`, and `MethodType`. `result` is `"JAVA"`.

**Do not include the receiver in the MethodType of `findVirtual`.** When looking up an instance method `String greet(String name)`, the lookup MethodType is `methodType(String.class, String.class)`. The resulting handle has the receiver in the first position when invoked:

~~~java
String hello = (String) mh.invokeExact(service, "Java");
~~~

Here `mh` is a handle to `Service.greet` and `service` has the exact type `Service`. `invokeExact` requires the argument/return types at the call site to match the handle type exactly. `invoke` and `asType` allow certain conversions under their own rules; do not use them to mask access errors.

Static example:

~~~java
MethodHandle max = MethodHandles.publicLookup().findStatic(
        Math.class, "max",
        MethodType.methodType(int.class, int.class, int.class));
int value = (int) max.invokeExact(4, 9);  // 9
~~~

Constructor example:

~~~java
MethodHandle ctor = MethodHandles.publicLookup().findConstructor(
        StringBuilder.class, MethodType.methodType(void.class));
StringBuilder sb = (StringBuilder) ctor.invokeExact();
~~~

Both snippets sit inside a `throws Throwable` method. `findConstructor` describes the constructor with a `void.class` return, while the created handle returns a new instance.

## 5. Complete Java 17+ program

The example below has been compiled with `javac --release 17` and tested in practice. It compares the original lookup, public lookup, `dropLookupMode`, `Lookup.in`, and `privateLookupIn`, while also testing private method and private field access via handles.

Save the file **`LookupCapabilityDemo.java`**:

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.VarHandle;

public class LookupCapabilityDemo {
    public static final class Service {
        public String greet(String name) { return "Hello, " + name; }
    }

    private static final class NestVault {
        private int pin = 7;
        private String secret() { return "nest-secret"; }
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup caller = MethodHandles.lookup();
        MethodHandles.Lookup publicOnly = MethodHandles.publicLookup();

        System.out.println("callerClass=" + caller.lookupClass().getSimpleName());
        System.out.println("fullAccess=" + caller.hasFullPrivilegeAccess());
        System.out.println("publicFullAccess=" + publicOnly.hasFullPrivilegeAccess());

        MethodHandle greeting = publicOnly.findVirtual(
                Service.class, "greet",
                MethodType.methodType(String.class, String.class));
        String hello = (String) greeting.invokeExact(new Service(), "Java");
        System.out.println("public=" + hello);

        NestVault vault = new NestVault();
        MethodHandle secret = caller.findVirtual(
                NestVault.class, "secret", MethodType.methodType(String.class));
        System.out.println("nestPrivate=" + (String) secret.invokeExact(vault));

        VarHandle pinHandle = caller.findVarHandle(NestVault.class, "pin", int.class);
        pinHandle.set(vault, 42);
        System.out.println("privateField=" + (int) pinHandle.get(vault));

        MethodHandles.Lookup weaker =
                caller.dropLookupMode(MethodHandles.Lookup.PRIVATE);
        try {
            weaker.findVirtual(NestVault.class, "secret",
                    MethodType.methodType(String.class));
            System.out.println("reduced=unexpected");
        } catch (IllegalAccessException expected) {
            System.out.println("reduced=denied");
        }

        try {
            caller.in(ExternalVault.class).findVirtual(
                    ExternalVault.class, "privateEcho",
                    MethodType.methodType(String.class));
            System.out.println("in=unexpected");
        } catch (IllegalAccessException expected) {
            System.out.println("in=denied");
        }

        MethodHandles.Lookup granted =
                MethodHandles.privateLookupIn(ExternalVault.class, caller);
        MethodHandle hidden = granted.findVirtual(
                ExternalVault.class, "privateEcho",
                MethodType.methodType(String.class));
        System.out.println("privateLookupIn=" +
                (String) hidden.invokeExact(new ExternalVault()));

        try {
            MethodHandles.privateLookupIn(ExternalVault.class, publicOnly);
            System.out.println("publicUpgrade=unexpected");
        } catch (IllegalAccessException expected) {
            System.out.println("publicUpgrade=denied");
        }

        MethodHandle max = publicOnly.findStatic(
                Math.class, "max",
                MethodType.methodType(int.class, int.class, int.class));
        System.out.println("publicStatic=" + (int) max.invokeExact(4, 9));
    }
}

class ExternalVault {
    private String privateEcho() {
        return "another-class-secret";
    }
}
~~~

Run with JDK 17 or later:

~~~bash
javac --release 17 LookupCapabilityDemo.java
java LookupCapabilityDemo
~~~

**Exact verified standard output:**

~~~text
callerClass=LookupCapabilityDemo
fullAccess=true
publicFullAccess=false
public=Hello, Java
nestPrivate=nest-secret
privateField=42
reduced=denied
in=denied
privateLookupIn=another-class-secret
publicUpgrade=denied
publicStatic=9
~~~

### Code and output analysis

1. `lookup()` in `main` returns lookup class `LookupCapabilityDemo`. It does not become `Service` or `ExternalVault`.
2. `fullAccess=true` indicates private/module privileges corresponding to the caller, not permission to access every class in the system.
3. `publicFullAccess=false` shows that the public lookup does not have full privilege.
4. `public=Hello, Java` shows that a public instance method can be called via `publicLookup`.
5. `NestVault` is a **nested class in the same nest** as the outer class, so the caller lookup can find its private `secret()`.
6. `findVarHandle` obtains a valid handle to the private field `pin`; `set` changes the value from 7 to 42.
7. `dropLookupMode(PRIVATE)` creates a lookup that no longer has the required privilege: `reduced=denied`.
8. `ExternalVault` is a **top-level class in a different nest**, even though it is in the same package/unnamed module. `caller.in(ExternalVault.class)` does not grant private access on its own: `in=denied`.
9. `MethodHandles.privateLookupIn(ExternalVault.class, caller)` is permitted within the same module when the caller has privileges, so `privateLookupIn=another-class-secret`.
10. `privateLookupIn(..., publicOnly)` fails because the source lacks `PRIVATE` and `MODULE`: `publicUpgrade=denied`.
11. `Math.max(int,int)` is public static, hence `publicStatic=9`.

The example uses `"nest-secret"` solely to verify privileges; do not place real passwords or sensitive data into this style of demonstration.

## 6. Nestmates and limitations of Lookup.in

Classes within the same **nest** can access each other's private members under JVM rules. Two arbitrary top-level classes in the same package are **not automatically nestmates**. Therefore, a Lookup with `PACKAGE` access does not automatically gain `PRIVATE` access to a class in another nest.

~~~java
MethodHandles.Lookup lookup = MethodHandles.lookup();
MethodHandles.Lookup moved = lookup.in(ExternalVault.class);
boolean privateMode =
        (moved.lookupModes() & MethodHandles.Lookup.PRIVATE) != 0;
~~~

This snippet placed inside `LookupCapabilityDemo` of the program above will have `privateMode == false`. **Do not conclude that every `in(...)` strips PRIVATE**: staying in the same nest under appropriate conditions can preserve private access.

Transformations:

| Operation | Main rule |
|---|---|
| `lookup.in(sameNestClass)` | Can preserve private access |
| `lookup.in(otherNestSamePackage)` | Loses private access |
| `lookup.in(otherPackageSameModule)` | Loses package/private access |
| `lookup.in(classInOtherModule)` | Loses module/package/private, retains public access depending on conditions |
| `lookup.dropLookupMode(PRIVATE)` | Drops private along with dependent modes per contract |
| `lookup.dropLookupMode(MODULE)` | Drops MODULE, PACKAGE, and PRIVATE |

**Lost privileges cannot be restored automatically** with `in(...)`. A downgraded lookup is also not necessarily equal to `publicLookup()` because it may still retain `MODULE`/`PACKAGE` modes, which differ from `UNCONDITIONAL`.

## 7. privateLookupIn and JPMS conditions

Signature:

~~~java
public static MethodHandles.Lookup privateLookupIn(
        Class<?> targetClass,
        MethodHandles.Lookup callerLookup
) throws IllegalAccessException
~~~

This is a reference API signature, **not a method you need to implement**.

To invoke validly:

1. `callerLookup` must have both **`PRIVATE` and `MODULE` access**.
2. If the target class is in the same module as the caller lookup class, a private lookup on the target can be created according to the applicable rules.
3. If the target is in **another module**, the caller module must **read** the target module and the target's package must be **`opens` to the caller module** by the target module (or opened unconditionally). **`exports` does not mean `opens`**.
4. When `privateLookupIn` teleports into another module, the resulting lookup loses `MODULE` and has a previous lookup class. You cannot use a lookup that has lost `MODULE` to subsequently obtain a private lookup into a third module.
5. Do not use `privateLookupIn` from `publicLookup()` to self-elevate privileges, as the example demonstrates.

### exports and opens

Suppose a named module owns the data:

~~~java
module owner.module {
    exports org.example.api;
    opens org.example.internal to framework.module;
}
~~~

And a trusted framework:

~~~java
module framework.module {
    requires owner.module;
}
~~~

These are **two illustrative module-info.java files**, not a standalone program (actual packages/classes and a module path are needed to run). `exports` allows the public API to be accessed subject to module readability conditions, whereas `opens ... to framework.module` allows deep reflection/private lookup on the selected package. Intentionally opening a package is a security decision made by the module owner.

**Do not scatter `--add-opens ...=ALL-UNNAMED` indiscriminately** just to avoid errors during development. This option can assist controlled deployments, yet it widens access; prefer public APIs or explicit module descriptors.

### previousLookupClass when teleporting

`previousLookupClass()` (available since Java 14) identifies the class/module from which the lookup was transferred when teleporting across modules. When the current lookup class and the previous lookup class are in different modules, public access may need to satisfy **both sides** regarding readability/exports. Traversing into an unrelated third module can lose all access modes. Therefore, do not use `Lookup.in` as a trick to "hop around modules" to gain privileges.

## 8. Why shouldn't you hand a full Lookup to a plugin?

The following snippet shows what to avoid when the recipient is untrusted:

~~~java
public static MethodHandles.Lookup expose() {
    return MethodHandles.lookup();
}
~~~

In a class with private members, such a public API can give external code the ability to create private handles with the class's privileges. Using Lookup instead of reflection **does not automatically make that behavior safer**.

Recommendations based on the **principle of least privilege**:

- If a plugin only needs to call public methods, use `publicLookup()` or a public interface.
- If only a specific operation is needed, provide a public method that checks inputs/business permissions.
- If you must hand out a private MethodHandle, **treat the handle as a capability**; do not put it in a public registry and do not pass it on to untrusted code.
- If you must hand out a Lookup, consider `dropLookupMode(...)` or a narrower API and test the actual access modes.
- If a trusted framework/serializer needs private access, the data-owning module can `opens` the exact package to the framework; the framework uses `privateLookupIn` to create targeted handles.

Example of a restricted public interface:

~~~java
interface TaskAction {
    void execute();
}
~~~

which is usually easier to control than an interface directly receiving privileges:

~~~java
interface Plugin {
    void initialize(MethodHandles.Lookup privilegedLookup);
}
~~~

The two interfaces above are **illustrative**, not a mandatory architecture for every application. A `Lookup` is an access-control capability **within the JVM**, not a sandbox sufficient to isolate arbitrary untrusted code; if you genuinely need to run untrusted code, use an appropriate OS/process boundary.

## 9. Distinguishing lookup errors from handle invocation errors

| Situation | Exception/consequence | How to check |
|---|---|---|
| No method with name/signature | `NoSuchMethodException` | Confirm name, return type, parameters |
| Field does not exist/wrong type | `NoSuchFieldException` | Confirm field and static/instance |
| Lookup lacks privilege | `IllegalAccessException` | Check lookupClass, modes, nest, exports/opens |
| `findVirtual` for a static method | Wrong lookup | Use `findStatic` |
| `invokeExact` differs from handle type | `WrongMethodTypeException` | Match receiver/arguments/return at the call site |
| Incompatible cast | `ClassCastException` | Check runtime type/`asType` |
| `VarHandle.set` on a final field | Write operation unsupported | Do not treat VarHandle as a way to bypass `final` |
| Private handle leaked | Recipient can perform the granted operation | Protect the handle and where it is stored |
| Module package not opened | `IllegalAccessException` | Verify `opens`, readability, and source privilege |

**Do not automatically catch every `Throwable` and call `privateLookupIn` as a "fallback."** `NoSuchMethodException` may indicate a wrong signature, while `IllegalAccessException` may reflect an intentional security boundary.

### unreflect and setAccessible

`Lookup.unreflect(Method)` can create a MethodHandle from a reflection Method, yet still performs the relevant access checks. Core Reflection's `setAccessible(true)` is **not guaranteed** to bypass strong encapsulation of named modules. Do not use them as a trick to break module protection.

## 10. Practical checklist

- [ ] Is a dynamic MethodHandle/VarHandle really needed instead of a normal Java call?
- [ ] Is `lookup()` called in the actual privilege-owning class?
- [ ] Have you avoided confusing the lookup class with the target class or the class receiving the Lookup?
- [ ] Do you know `lookupModes()` and distinguish `PUBLIC` from `UNCONDITIONAL`?
- [ ] Have you applied `findVirtual`/`findStatic` with the right method kind and MethodType?
- [ ] Did you omit the receiver from the MethodType when using `findVirtual`?
- [ ] Have you verified that the `invokeExact` call site has the exact type?
- [ ] Have you accounted for nestmates when looking up private members?
- [ ] Do you understand that `Lookup.in` does not increase privileges and `dropLookupMode` can remove multiple modes?
- [ ] If using `privateLookupIn`, does the source have `PRIVATE` + `MODULE`?
- [ ] Across modules, are `requires`/readability and `opens` for the caller properly configured?
- [ ] Have you avoided confusing public API `exports` with deep access `opens`?
- [ ] Have you avoided passing a private Lookup/handle to an untrusted plugin?
- [ ] Have you distinguished `NoSuchMethodException`, `IllegalAccessException`, and `WrongMethodTypeException`?
- [ ] Have you run tests with real named modules if the system uses JPMS?
- [ ] Have you avoided adding `--add-opens` wholesale to silence a design flaw?
- [ ] Do you re-test access rights when changing packages/modules or JDK versions?

## 11. Self-check questions

**Question 1.** Why is `Lookup` a capability object?

**Answer:** It carries a lookup class and access modes to create handles. Handing it to other code can delegate the ability to create handles for members within the lookup's scope.

**Question 2.** Does calling `MethodHandles.lookup()` in class A and sending it to class B automatically change the lookup class to B?

**Answer:** No. It remains bound to A unless the Lookup is transformed via the API.

**Question 3.** Does `publicLookup()` access private members of every public class?

**Answer:** No. It only accesses public members of public types exported unconditionally under JPMS rules.

**Question 4.** Does `lookup.in(Other.class)` automatically grant private privileges of Other?

**Answer:** No. It only switches the context and can reduce privileges, especially when crossing into a different nest.

**Question 5.** Why does `privateLookupIn(Target.class, publicLookup())` fail?

**Answer:** `publicLookup()` does not have both `PRIVATE` and `MODULE` access as required.

**Question 6.** For a target in another named module, is `exports` alone enough for a private lookup?

**Answer:** No. Module readability and `opens` on the target package for the caller are required, in addition to the caller lookup's privileges.

**Question 7.** If a private MethodHandle has already been created and handed to other code, does the recipient need a new private lookup on each invocation?

**Answer:** No. The access check during direct handle creation is already complete; that is why handles must be protected.

**Question 8.** Does `dropLookupMode(MODULE)` lose any other modes?

**Answer:** Yes. Per the Javadoc, it also drops `PACKAGE` and `PRIVATE`.

**Question 9.** When using `findVirtual`, does the passed MethodType include the receiver?

**Answer:** No. The receiver is added to the resulting method handle and passed as the first argument at invocation time.

**Question 10.** Does `WrongMethodTypeException` always mean insufficient private privileges?

**Answer:** No. It reflects a mismatch between the call site type and the handle; lookup privileges are normally checked during `find...`.

**Question 11.** Does `hasFullPrivilegeAccess()==true` mean you can read any private member in Java?

**Answer:** No. It only reflects private/module privileges within the lookup context. Module/nest/target rules still govern access.

**Question 12.** When a plugin only needs a single action, should you grant a full Lookup or a restricted API?

**Answer:** Prefer a public interface or a capability restricted to the permitted action; do not hand out a full Lookup for convenience.

## 12. Official references

- [Java SE 17 — MethodHandles.Lookup](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): access modes, private/public privileges, `in`, `dropLookupMode`, and cross-module lookup.
- [Java SE 17 — MethodHandles](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandles.html): caller-sensitive `lookup`, `publicLookup`, and `privateLookupIn`.
- [Java SE 17 — MethodHandle](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandle.html): `invokeExact`, `invoke`, `asType`.
- [Java SE 17 — VarHandle](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/VarHandle.html): field access and atomic operations.
- [JLS Java SE 17 `6.6 — Access Control](https://docs.oracle.com/javase/specs/jls/se17/html/jls-6.html#jls-6.6): public/protected/package/private.
- [JVMS Java SE 17 `5.4.4 — Access Control](https://docs.oracle.com/javase/specs/jvms/se17/html/jvms-5.html#jvms-5.4.4): JVM access checking.
- [Java SE 25 — MethodHandles.Lookup](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): reference showing the API remains maintained in recent JDKs.

**Conclusion:** `Lookup` is a **lookup capability object**. `lookup()` carries the caller's privileges, `publicLookup()` only grants exported public APIs, `in(...)`/`dropLookupMode(...)` do not increase privileges, and `privateLookupIn(...)` requires explicit authorization. Protect both `Lookup` and created handles, and apply proper module openness and the principle of **least required privilege**.