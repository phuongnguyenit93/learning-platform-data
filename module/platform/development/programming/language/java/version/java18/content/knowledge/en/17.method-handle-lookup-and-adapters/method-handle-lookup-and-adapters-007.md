# `findSpecial()` and `unreflectSpecial()`: Special Invocation vs. Virtual Dispatch

## 1. Problem: Same Receiver, Two Possible Implementations

Java normally selects the implementation of an **overridable instance method** based on the runtime type of the receiving object (*receiver*). For instance, if `Child` overrides `greet()` from `Parent`, `parentReference.greet()` still executes `Child.greet()` when the actual receiver is a `Child`. That is **virtual dispatch**.

Inside the body of `Child`, however, the expression `super.greet()` has a different meaning: it does not ask the JVM to find the most specific override on the receiver, but instead performs a special invocation in the context of the calling class. JVM bytecode uses `invokespecial` for cases such as invoking a superclass implementation, certain private invocations, and object initialization.

The public `java.lang.invoke.MethodHandles.Lookup` API provides two factories for creating handles with these special semantics:

- `findSpecial(refc, name, type, specialCaller)`: looks up a member by name and `MethodType`, creating a handle behaving like `invokespecial` from class `specialCaller`.
- `unreflectSpecial(method, specialCaller)`: accepts an already-obtained `java.lang.reflect.Method` and creates a handle with the same special invocation semantics.

These two APIs **are not simply faster versions of `findVirtual()`**. They change how the implementation is selected while enforcing strict access checks when creating the handle.

This lesson belongs to the **Lookup and Adapters** chapter of module **JAVA_VERSION_JAVA18**. The module covers Java 18 concepts that remain useful on modern JDKs, especially verifying Reflection and MethodHandle contracts. The APIs and rules in this lesson remain supported on current JDKs; it does not rely on legacy access tricks or old JVM implementation details.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish `findVirtual`/`unreflect` from `findSpecial`/`unreflectSpecial` via actual runtime dispatch.
2. Understand the distinct roles of `refc`, `type`, and `specialCaller`.
3. Explain why a special handle typically has receiver type `specialCaller` rather than `refc`.
4. Construct an invocation equivalent to `super.method(...)` from a validly privileged lookup.
5. Perform a special invocation of an interface default method when an implementing class overrides it.
6. Use `MethodType` and `invokeExact` accurately, separating access errors from call-site type errors.
7. Evaluate when to use special invocation and when to prefer ordinary APIs.

## 2. Five Easily Confused Invocation Forms

Suppose `Base` declares `label(String)` and `Child` overrides that method.

| How the Handle/Call Is Obtained | Implementation Selection Mechanism | Typical Use Case |
| --- | --- | --- |
| `receiver.label("x")` | Virtual dispatch by runtime type of receiver | Regular Java code |
| `lookup.findVirtual(Base.class, "label", mt)` | Virtual dispatch: overrides on receiver are still honored | Dynamic instance method invokers |
| `lookup.unreflect(baseMethod)` | For virtual methods, overrides are still honored | Converting a `Method` into a normal handle |
| `lookup.findSpecial(Base.class, "label", mt, Child.class)` | Emulates `invokespecial` from `Child`; does not dispatch to subclass overrides just because receiver is a subclass | Equivalent to `super.label(...)` semantics in a valid context |
| `lookup.unreflectSpecial(baseMethod, Child.class)` | Same special dispatch direction, starting from an existing `Method` | Reflection → MethodHandle integration needing super/default invocation |

The term "early-bound" in the `findSpecial` documentation refers to implementation selection not depending on receiver overrides the way virtual dispatch does. It **does not mean** skipping type checks, bypassing access rules, or jumping freely to arbitrary private methods.

```mermaid
flowchart TD
    A["Runtime receiver: GrandChild"] --> B{"Invocation kind"}
    B --> C["findVirtual / unreflect"]
    B --> D["findSpecial / unreflectSpecial"]
    C --> E["Find override by receiver"]
    E --> F["GrandChild.label(...)"]
    D --> G["invokespecial semantics from Child"]
    G --> H["Base.label(...)"]
```

The diagram assumes `Child extends Base` directly and both `Child` and `GrandChild` override `label`. In deeper inheritance hierarchies, the JVM also applies `invokespecial`'s method selection rules; do not treat `refc` as a switch that always invokes the exact method declared on any distant ancestor.

## 3. Dissecting the Signatures of `findSpecial` and `unreflectSpecial`

### 3.1. `findSpecial`

```java
MethodHandle findSpecial(
        Class<?> refc,
        String name,
        MethodType type,
        Class<?> specialCaller
) throws NoSuchMethodException, IllegalAccessException;
```

Parameter meanings:

- `refc`: class or interface used as the reference point to resolve the method.
- `name`: name of the instance method to invoke, e.g. `"label"`.
- `type`: return type and **declared parameters of the method**, **excluding the receiver**.
- `specialCaller`: class presumed to contain the `invokespecial` bytecode instruction, determining the special invocation context and access checks.

Example where `Base.label(String)` returns `String`:

```java
MethodType declared = MethodType.methodType(String.class, String.class);
// (String)String: includes only the String parameter and String result.

MethodHandle special = lookup.findSpecial(
        Base.class,
        "label",
        declared,
        Child.class
);
// Handle type is typically (Child,String)String.
```

This differs from `findVirtual(Base.class, ...)`, where the handle typically has type `(Base,String)String`.

**Do not** include the receiver in the `MethodType` passed to `findSpecial`; the lookup adds the constrained receiver itself when constructing the handle. When calling `invokeExact`, however, the receiver becomes the **first argument** and must have the exact static type matching `handle.type()`.

### 3.2. `unreflectSpecial`

```java
MethodHandle unreflectSpecial(
        Method method,
        Class<?> specialCaller
) throws IllegalAccessException;
```

This API directly accepts a Core Reflection `Method` instead of looking it up again by name and type. It likewise emulates `invokespecial` from `specialCaller` and produces a handle with the corresponding constrained receiver.

```java
Method reflected = Base.class.getMethod("label", String.class);
MethodHandle special = lookup.unreflectSpecial(reflected, Child.class);
```

Note: `Method.invoke(receiver, args)` and `Lookup.unreflect(reflected)` on a virtual method **still perform virtual dispatch**. Simply holding a `Method` declared on `Base` does not cause a normal Reflection call to skip overrides in `GrandChild`.

### 3.3. Handle-Creation Privileges Do Not Grant Arbitrary Invocation

Under the current specification, both special factories require `specialCaller` to **match the lookup class** and the lookup to hold the required **`PRIVATE` privilege**. The JVM then checks class/interface relationships, method accessibility, and validity of the special invocation.

Therefore:

- `MethodHandles.lookup()` created **inside `Child`** has lookup class `Child` and normally has full private privileges for that class.
- `MethodHandles.lookup()` created **in another class** cannot simply claim `specialCaller = Child.class` to impersonate `Child`.
- `MethodHandles.publicLookup()` lacks the private privileges required to create such special handles.
- If a library genuinely needs a lookup on another class, `privateLookupIn` is the valid API when module and access rules allow it, though it is not a shortcut past strong encapsulation.

A handle that has been successfully created can be passed elsewhere for invocation. **Member access checks occur primarily at handle creation time**; therefore do not distribute special handles accessing sensitive members to untrusted code.

## 4. Runnable Example: Base → Child → GrandChild

Create a file `SpecialDispatchDemo.java`. All helper classes in the example are nested so you only need to compile one file.

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;
import java.lang.reflect.Method;

public final class SpecialDispatchDemo {
    private SpecialDispatchDemo() {
    }

    public static class Base {
        public String label(String value) {
            return "Base:" + value;
        }
    }

    public static class Child extends Base {
        @Override
        public String label(String value) {
            return "Child:" + value;
        }

        // Lookup is created inside Child, so specialCaller = Child is valid.
        public static MethodHandle superLabel() throws ReflectiveOperationException {
            return MethodHandles.lookup().findSpecial(
                    Base.class,
                    "label",
                    MethodType.methodType(String.class, String.class),
                    Child.class
            );
        }

        public static MethodHandle reflectedSuperLabel(Method method)
                throws IllegalAccessException {
            return MethodHandles.lookup().unreflectSpecial(method, Child.class);
        }
    }

    public static final class GrandChild extends Child {
        @Override
        public String label(String value) {
            return "GrandChild:" + value;
        }
    }

    public interface Tagger {
        default String tag(String value) {
            return "Tagger:" + value;
        }
    }

    public static final class TagChild implements Tagger {
        @Override
        public String tag(String value) {
            return "TagChild:" + value;
        }

        public static MethodHandle defaultTag()
                throws ReflectiveOperationException {
            return MethodHandles.lookup().findSpecial(
                    Tagger.class,
                    "tag",
                    MethodType.methodType(String.class, String.class),
                    TagChild.class
            );
        }
    }

    @FunctionalInterface
    private interface CheckedAction {
        void run() throws Throwable;
    }

    private static void check(boolean condition, String description) {
        if (!condition) {
            throw new AssertionError(description);
        }
    }

    private static void expectWrongType(CheckedAction action) throws Throwable {
        try {
            action.run();
            throw new AssertionError("Expected WrongMethodTypeException");
        } catch (WrongMethodTypeException expected) {
            // Expected: receiver at call site has a type not matching MethodType.
        }
    }

    public static void main(String[] args) throws Throwable {
        MethodType declared = MethodType.methodType(
                String.class, String.class
        );
        Method method = Base.class.getMethod("label", String.class);

        Base asBase = new GrandChild();
        Child asChild = (Child) asBase;

        // Virtual: handle type is (Base,String)String.
        MethodHandle virtual = MethodHandles.lookup().findVirtual(
                Base.class, "label", declared
        );

        // Ordinary unreflect still follows virtual dispatch.
        MethodHandle unreflected = MethodHandles.lookup().unreflect(method);

        // Two special handles created via Child's lookup.
        MethodHandle special = Child.superLabel();
        MethodHandle specialFromMethod = Child.reflectedSuperLabel(method);

        check(virtual.type().equals(MethodType.methodType(
                String.class, Base.class, String.class)),
                "Wrong virtual handle type");
        check(special.type().equals(MethodType.methodType(
                String.class, Child.class, String.class)),
                "Wrong special handle type");
        check(specialFromMethod.type().equals(special.type()),
                "Both special handles must share the same MethodType");

        String normal = asBase.label("Ada");
        String fromVirtual = (String) virtual.invokeExact(asBase, "Ada");
        String fromMethod = (String) method.invoke(asBase, "Ada");
        String fromUnreflect = (String) unreflected.invokeExact(asBase, "Ada");

        String fromSpecial = (String) special.invokeExact(asChild, "Ada");
        String fromUnreflectSpecial =
                (String) specialFromMethod.invokeExact(asChild, "Ada");

        check("GrandChild:Ada".equals(normal), "Wrong normal dispatch");
        check("GrandChild:Ada".equals(fromVirtual), "Wrong virtual dispatch");
        check("GrandChild:Ada".equals(fromMethod), "Wrong Method.invoke");
        check("GrandChild:Ada".equals(fromUnreflect), "Wrong unreflect");
        check("Base:Ada".equals(fromSpecial), "Wrong findSpecial");
        check("Base:Ada".equals(fromUnreflectSpecial),
                "Wrong unreflectSpecial");

        System.out.println("normal=" + normal);
        System.out.println("findVirtual=" + fromVirtual);
        System.out.println("Method.invoke=" + fromMethod);
        System.out.println("unreflect=" + fromUnreflect);
        System.out.println("findSpecial=" + fromSpecial);
        System.out.println("unreflectSpecial=" + fromUnreflectSpecial);

        // Bind receiver: new type is (String)String.
        MethodHandle bound = special.bindTo(asChild);
        check(bound.type().equals(declared), "Wrong bound handle type");
        String fromBound = (String) bound.invokeExact("Ada");
        check("Base:Ada".equals(fromBound), "bindTo must not change dispatch");
        System.out.println("boundSpecial=" + fromBound);

        // Wrong static type: Base is not Child at the invokeExact call site.
        expectWrongType(() -> {
            String ignored = (String) special.invokeExact(asBase, "Ada");
            System.out.println(ignored);
        });
        System.out.println("wrongReceiver=WrongMethodTypeException");

        // Lookup from enclosing class cannot claim specialCaller=Child.
        try {
            MethodHandles.lookup().findSpecial(
                    Base.class, "label", declared, Child.class
            );
            throw new AssertionError("Expected IllegalAccessException");
        } catch (IllegalAccessException expected) {
            System.out.println("wrongLookup=IllegalAccessException");
        }

        // Interface default methods also support special invocation.
        TagChild tagged = new TagChild();
        MethodHandle defaultTag = TagChild.defaultTag();
        check(defaultTag.type().equals(MethodType.methodType(
                String.class, TagChild.class, String.class)),
                "Wrong interface default handle type");

        String virtualTag = tagged.tag("Ada");
        String specialTag = (String) defaultTag.invokeExact(tagged, "Ada");
        check("TagChild:Ada".equals(virtualTag), "Wrong interface override");
        check("Tagger:Ada".equals(specialTag), "Wrong interface default");
        System.out.println("interfaceVirtual=" + virtualTag);
        System.out.println("interfaceSpecial=" + specialTag);
    }
}
```

Run on a modern JDK (no preview flags needed):

```bash
javac --release 18 -encoding UTF-8 SpecialDispatchDemo.java
java SpecialDispatchDemo
```

Expected output:

```text
normal=GrandChild:Ada
findVirtual=GrandChild:Ada
Method.invoke=GrandChild:Ada
unreflect=GrandChild:Ada
findSpecial=Base:Ada
unreflectSpecial=Base:Ada
boundSpecial=Base:Ada
wrongReceiver=WrongMethodTypeException
wrongLookup=IllegalAccessException
interfaceVirtual=TagChild:Ada
interfaceSpecial=Tagger:Ada
```

All assertions throw `AssertionError`, so running the tests does not depend on the `-ea` flag. If output differs from expectations, check your JDK version, source file, and `MethodType` before speculating about JIT optimizations.

## 5. Interpreting Each Result

### 5.1. Virtual Dispatch Selects `GrandChild.label`

Even though `asBase` has static type `Base`, the runtime object was created with `new GrandChild()`. Therefore:

```java
Base asBase = new GrandChild();
String value = asBase.label("Ada");
// GrandChild:Ada
```

`MethodHandles.lookup().findVirtual(Base.class, "label", declared)` produces a handle whose receiver type is `Base`, yet when invoked with a `GrandChild`, it still selects `GrandChild`'s override. `Method.invoke` and `Lookup.unreflect` on `Base`'s virtual method also honor overriding.

### 5.2. Special Invocation Bypasses Overrides on the Receiver

`Child.superLabel()` creates a handle from `Child`'s lookup, with `refc=Base.class` and `specialCaller=Child.class`. Using runtime receiver `GrandChild` still yields `Base:Ada`:

```java
Child asChild = new GrandChild();
MethodHandle special = Child.superLabel();
String value = (String) special.invokeExact(asChild, "Ada");
// Base:Ada
```

The semantics mirror writing `super.label("Ada")` in code **inside `Child`**: skipping `Child.label` and subclass overrides on the receiver to invoke the superclass implementation under `invokespecial` rules.

Important: the special handle does not remove `GrandChild`'s method, alter the receiver's runtime type, or permanently interfere with virtual dispatch. It merely specifies a **separate invocation path** for calls through that handle.

### 5.3. `unreflectSpecial` Is Not `Method.invoke`

Starting from the same `Method` pointing to `Base.label`:

```java
Method m = Base.class.getMethod("label", String.class);

MethodHandle virtual = MethodHandles.lookup().unreflect(m);
MethodHandle special = Child.reflectedSuperLabel(m);
```

- `virtual` calls the override on the actual receiver: `GrandChild:Ada`.
- `special` emulates `invokespecial` from `Child`: `Base:Ada`.

Passing `m` to `unreflectSpecial` **does not turn all Reflection method calls into special calls**. Choosing which factory to use is a deliberate choice of the integration code.

### 5.4. `bindTo` Changes the Signature, Not the Implementation

With `special.type() == (Child,String)String`, `special.bindTo(asChild)` returns a new handle of type `(String)String`. The receiver is bound into the handle; invoking the target method still uses special invocation. If you want virtual dispatch, you must create a **virtual handle** from the start.

## 6. Role of `specialCaller` and `Lookup` Privileges

This is the most easily misunderstood detail of both APIs. `specialCaller` **is not** a parameter allowing you to pick any arbitrary class. It represents the class assumed to contain the `invokespecial` call site. The JVM verifies that the lookup actually has authority to act on behalf of that class.

```java
// Valid when executed from code INSIDE Child:
MethodHandles.lookup().findSpecial(
        Base.class,
        "label",
        MethodType.methodType(String.class, String.class),
        Child.class
);
```

In the program, `Child.superLabel()` is a static factory inside `Child` itself. When `MethodHandles.lookup()` runs there, the lookup class is `Child`.

If the same call were executed in `SpecialDispatchDemo.main`, the lookup class would be `SpecialDispatchDemo`, **not `Child`**. Because `specialCaller` differs from the lookup class, it can throw `IllegalAccessException` right at handle creation time, even though `Base.label` is public.

### 6.1. Identifying the Lookup Class and Privileges

```java
MethodHandles.Lookup lookup = MethodHandles.lookup();
System.out.println(lookup.lookupClass().getName());
System.out.println(lookup.hasFullPrivilegeAccess());
System.out.println(lookup.lookupModes());
```

`lookupClass()` identifies the class against which lookup privileges are evaluated. `hasFullPrivilegeAccess()` and `lookupModes()` assist diagnostics, yet **are not a guarantee** that every method of every module can be called via `findSpecial`.

`publicLookup()` has only appropriate public access; it cannot create special handles for arbitrary superclasses. Nor does `lookup.in(OtherClass.class)` simply rename the lookup while preserving all private privileges.

### 6.2. `privateLookupIn` and Named Modules

Where legally authorized, you can obtain a lookup bearing the target class's identity:

```java
MethodHandles.Lookup childLookup =
        MethodHandles.privateLookupIn(
                SpecialDispatchDemo.Child.class,
                MethodHandles.lookup()
        );
```

Because the classes in this example share the same nest/module, this works within appropriate privilege bounds. For classes in **another module**, `privateLookupIn` must also obey module readability and require the package to be opened to the calling module. Do not add broad `--add-opens` flags and treat them as a standard privilege-bypass mechanism.

Only after obtaining a `childLookup` that genuinely holds `PRIVATE` access and lookup class `Child` should you consider calling `childLookup.findSpecial(...)` with `specialCaller=Child.class`. For a public method, a public/virtual factory is normally simpler and safer.

### 6.3. Handing Out a Special Handle Grants a Capability

Member access checks are performed when creating the handle. A `MethodHandle` object passed to another module can let that module invoke behavior it could not look up on its own. Therefore, restrict where handles created with private-access lookups are stored or passed.

This is not a vulnerability in Java: it is an intentional *capability* model. Applications must maintain trust boundaries around exposing handles.

## 7. Interface Default Methods: When an Override Hides the Default Implementation

An interface can provide a `default` method. An implementing class can override it. A normal invocation:

```java
TagChild tagged = new TagChild();
String a = tagged.tag("Ada");  // TagChild:Ada
```

selects the class's override. However, if the special caller is permitted to invoke a direct superinterface's default method, `findSpecial` can represent the call equivalent to `Tagger.super.tag("Ada")`:

```java
// Inside TagChild:
MethodHandle handle = MethodHandles.lookup().findSpecial(
        Tagger.class,
        "tag",
        MethodType.methodType(String.class, String.class),
        TagChild.class
);

// Handle places the TagChild receiver before the String parameter.
String value = (String) handle.invokeExact(new TagChild(), "Ada");
// Tagger:Ada
```

In practice, proxies, dispatch frameworks, or behavior combinators may need to invoke the exact default implementation rather than the current override. Still, special dispatch remains bound by JVM `invokespecial` rules, including valid class/interface relationships and accessibility. You cannot arbitrarily choose an interface that is not in a valid relationship.

If multiple interfaces supply conflicting default methods, normal Java code forces the implementing class to resolve the conflict under language rules. Do not use special handles as an arbitrary way to bypass those rules.

## 8. Beware Distant Superclasses and `invokespecial` Semantics

A false intuition is: "whichever class I pass as `refc`, the implementation declared directly in that class will definitely run." The `findSpecial` specification states that the handle behaves like an `invokespecial` bytecode instruction from `specialCaller`; JVM rules may select an implementation in a **direct superclass** in cases governed by `ACC_SUPER`.

Consider the picture:

```text
Root
  ^
Middle (overrides method)
  ^
Leaf (specialCaller = Leaf)
```

If `Leaf` references a method of `Root` via special invocation, do not assume `Middle` will be skipped and `Root` will definitely be called. Depending on structure and `invokespecial` resolution rules, the chosen implementation may be `Middle`. That is why the `findSpecial` Javadoc describes behavior in terms of the `specialCaller` context rather than promising to invoke a specific "declaring method" regardless of inheritance relationships.

For normal use cases, explicitly express `super.method(...)` from a direct subclass or a validly related default method; write tests verifying results whenever the inheritance hierarchy changes.

## 9. `invokeExact` and the Receiver Type Must Still Match

Once you have created a special handle, invoking it still follows `MethodHandle.type()`. For our example:

```java
MethodHandle special = Child.superLabel();
// special.type() == (Child,String)String
```

Valid call:

```java
Child receiver = new GrandChild();
String result = (String) special.invokeExact(receiver, "Ada");
```

Invalid call, even though the runtime receiver is still `GrandChild`:

```java
Base receiver = new GrandChild();
String result = (String) special.invokeExact(receiver, "Ada");
// Call site: (Base,String)String, which differs from handle.type().
```

The result is `WrongMethodTypeException`, not `IllegalAccessException`. The first occurs at invocation time due to a `MethodType` mismatch, whereas access errors occur primarily when creating the special handle.

If you need to accept a receiver with static type `Base` while keeping special behavior, you must apply a valid adaptation and check the runtime receiver:

```java
MethodHandle adapted = special.asType(MethodType.methodType(
        String.class, Base.class, String.class
));

Base receiver = new GrandChild(); // Runtime type is still Child.
String value = (String) adapted.invokeExact(receiver, "Ada");
// Base:Ada
```

The adapter may perform a runtime cast to ensure an appropriate receiver. If it receives a `Base` that is not a `Child`, it can throw `ClassCastException`. `asType` adjusts the invocation type; it **does not** change the method implementation chosen by special invocation.

## 10. Common Errors and How to Distinguish Them

| Symptom | Where It Occurs | Cause / Solution |
| --- | --- | --- |
| `NoSuchMethodException` on `findSpecial` | Handle creation | Wrong name/signature or no matching method; check that `MethodType` excludes receiver |
| `IllegalAccessException` on `findSpecial` | Handle creation | `specialCaller` does not match lookup class, lacks `PRIVATE` access, or invalid relation/access |
| `IllegalAccessException` on `unreflectSpecial` | Handle creation | Lookup lacks special-invocation privileges for the `Method` or `specialCaller` |
| `WrongMethodTypeException` on `invokeExact` | Handle invocation | Static receiver, parameter, or return type at call site differs from `handle.type()` |
| `ClassCastException` when using `asType` adapter | Handle invocation | Runtime object cannot be cast to target receiver/parameter type |
| Result is still the subclass override | Factory choice | Likely used `findVirtual`, `unreflect`, or `Method.invoke` instead of special |
| Result is a direct superclass method rather than distant ancestor in `refc` | `invokespecial` resolution | Check implementation selection rules and inheritance hierarchy |
| Calling `"<init>"` with `findSpecial` fails | Handle creation | Use `findConstructor` to create constructor handles |
| Module permissions block creating private lookup | Lookup creation | Check `privateLookupIn`, module readability, and `opens`; prefer public APIs |

### 10.1. `findSpecial` Is Not How You Invoke Constructors

Although the `invokespecial` bytecode is also used for constructors, `findSpecial` **does not accept the JVM name `"<init>"` to create constructor handles**. The right API for instantiation is `findConstructor(refc, methodType(void.class, ...))`. Keep the two purposes distinct.

### 10.2. Do Not Call `setAccessible(true)` Blindly

A `Method` obtained via Core Reflection does not automatically allow special invocation. `unreflectSpecial` remains subject to lookup privileges and special-caller rules. `setAccessible(true)` can fail under JPMS strong encapsulation and never turns an invalid caller into a valid `super` caller.

### 10.3. Do Not Confuse Target Errors With Lookup Errors

Successfully creating a handle does not mean the target method will always succeed. If the body of `Base.label` throws `IllegalStateException` or another exception, invoking the `MethodHandle` propagates the cause under the target's contract, without wrapping it in `InvocationTargetException` like `Method.invoke`.

## 11. Testing With JUnit Jupiter

In a project using JUnit Jupiter, besides verifying virtual vs. special output, also assert `type()` metadata. For example:

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;
import java.lang.reflect.Method;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class SpecialDispatchDemoTest {
    @Test
    void virtualAndSpecialChooseDifferentImplementations() throws Throwable {
        SpecialDispatchDemo.Base base = new SpecialDispatchDemo.GrandChild();
        SpecialDispatchDemo.Child child = (SpecialDispatchDemo.Child) base;

        MethodHandle virtual = MethodHandles.lookup().findVirtual(
                SpecialDispatchDemo.Base.class,
                "label",
                MethodType.methodType(String.class, String.class)
        );
        MethodHandle special = SpecialDispatchDemo.Child.superLabel();

        assertEquals(
                MethodType.methodType(
                        String.class, SpecialDispatchDemo.Child.class, String.class
                ),
                special.type()
        );
        assertEquals("GrandChild:Ada",
                (String) virtual.invokeExact(base, "Ada"));
        assertEquals("Base:Ada",
                (String) special.invokeExact(child, "Ada"));
    }

    @Test
    void unreflectSpecialIsNotUnreflect() throws Throwable {
        Method method = SpecialDispatchDemo.Base.class
                .getMethod("label", String.class);
        SpecialDispatchDemo.Base base = new SpecialDispatchDemo.GrandChild();
        SpecialDispatchDemo.Child child = (SpecialDispatchDemo.Child) base;

        MethodHandle normal = MethodHandles.lookup().unreflect(method);
        MethodHandle special =
                SpecialDispatchDemo.Child.reflectedSuperLabel(method);

        assertEquals("GrandChild:Ada",
                (String) normal.invokeExact(base, "Ada"));
        assertEquals("Base:Ada",
                (String) special.invokeExact(child, "Ada"));
    }

    @Test
    void wrongReceiverStaticTypeFails() throws Throwable {
        MethodHandle special = SpecialDispatchDemo.Child.superLabel();
        SpecialDispatchDemo.Base base = new SpecialDispatchDemo.GrandChild();

        assertThrows(WrongMethodTypeException.class, () -> {
            String ignored = (String) special.invokeExact(base, "Ada");
            System.out.println(ignored);
        });
    }

    @Test
    void cannotInventSpecialCallerFromOtherLookup()
            throws ReflectiveOperationException {
        assertThrows(IllegalAccessException.class, () ->
                MethodHandles.lookup().findSpecial(
                        SpecialDispatchDemo.Base.class,
                        "label",
                        MethodType.methodType(String.class, String.class),
                        SpecialDispatchDemo.Child.class
                )
        );
    }
}
```

The tests above assume `SpecialDispatchDemo` from section 4 is on the test classpath and that the JUnit Jupiter API and engine dependencies are configured in Maven/Gradle. For public library code, add tests for default methods, bound/adapted handles, and actual module-access configurations if applicable.

## 12. Diagnostic Workflow During Implementation

When creating or using special handles in dynamic code:

1. **Confirm the goal.** Do you genuinely need `super`/default-method semantics, or just a normal method call? For normal calls, use `findVirtual`.
2. **Identify the member.** Print the class name, method name, and declared `MethodType` (excluding receiver).
3. **Identify the caller.** Inspect `lookup.lookupClass()` and the access modes of `Lookup`.
4. **Verify `specialCaller`.** Does it match the lookup class and satisfy valid class/interface relationships?
5. **Create the handle.** Distinguish `NoSuchMethodException` from `IllegalAccessException`.
6. **Inspect `handle.type()`.** Note the actual receiver type; do not guess based on `refc`.
7. **Test with `invokeExact`.** Match receiver, parameters, and return type at the call site.
8. **Compare with virtual.** Run `findVirtual` and `Method.invoke` side by side on the same receiver.
9. **Check inheritance.** If intermediate classes are added or default methods change, re-run tests rather than assuming resolution stays fixed.
10. **Review permissions.** Expose handles only to trusted code, and prefer public APIs when special invocation is not strictly needed.

### Practice Exercises

1. Change `GrandChild.label` to return `"NewGrandChild"`. Observe `findVirtual` changing while the special handle from `Child` still returns `Base`.
2. Remove the override in `GrandChild` and re-run. Which implementation will virtual dispatch select?
3. Change `Child.superLabel()` to call `findVirtual`; compare the receiver type and result.
4. Use `Base.class.getMethod("label", String.class)` to create both `unreflect` and `unreflectSpecial`; record a table of results.
5. Invoke the special handle with a receiver variable declared as `Base`; fix it with a deliberate cast before calling.
6. Replace `specialCaller` with an unrelated class; explain the access/relationship error.
7. Use `TagChild.defaultTag()` and try adding a subclass of `TagChild` (remove `final` first). Check whether special invocation honors the override.
8. Insert a class between `Base` and `Child` that overrides `label`; revisit how `invokespecial` selects the implementation.
9. Write a JUnit test verifying the exception thrown when `Lookup` lacks `PRIVATE` access.

## 13. Official References

- [MethodHandles.Lookup — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): specification of `findVirtual`, `findSpecial`, `unreflect`, `unreflectSpecial`, `privateLookupIn`, and `specialCaller` requirements.
- [MethodHandle — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandle.html): `invokeExact`/`invoke`, receiver `MethodType`, and differences between virtual and non-virtual handles.
- [MethodType — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodType.html): creating and reading handle signatures.
- [Method — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html): `Method.invoke` contract, virtual dispatch, and exceptions.
- [JVMS 25 — `invokespecial`](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-6.html#jvms-6.5.invokespecial): semantics and implementation selection rules.
- [JLS 25 — Method Invocation](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12.4.4): how runtime target methods are determined, vs. `super` invocation.
- [JEP 416 — Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416): Java 18 context; does not alter the public contracts of `findSpecial` and `unreflectSpecial`.

**Key Takeaways:** `findVirtual`/`unreflect` obey overrides on the runtime receiver; `findSpecial`/`unreflectSpecial` emulate `invokespecial` from a valid `specialCaller` and bypass overrides per special-invocation rules. `specialCaller` must align with a lookup class holding `PRIVATE` access; the special handle's receiver type may be `specialCaller` rather than `refc`. Verify `handle.type()`, select the factory matching your intended semantics, and never use special lookup as a tool to bypass access restrictions.
