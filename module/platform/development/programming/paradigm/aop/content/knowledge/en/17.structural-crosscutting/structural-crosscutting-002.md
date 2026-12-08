# Adding Methods, Properties, or Interfaces When Supported by Tools

## 1. From behavioral interception to structural change

In **Aspect-Oriented Programming (AOP)**, learners usually start with pointcuts and advice: selecting join points, then executing logic before, after, or around an existing operation. That is **intervening in execution behavior**. However, some AOP models/tools also support **structural additions** to a program: introducing new methods, new properties/state, or new interfaces/supertypes to selected types.

This group of capabilities is often called **introduction**, **inter-type declaration (ITD)**, **mixin**, **type/member introduction**, or **structural crosscutting** depending on the tool context. The terms are related but **not strictly synonymous**: an interface proxy can "introduce" an interface only on the proxy object; a code generator can produce a subclass with extra methods/fields; a source/bytecode weaver can genuinely alter a class definition if the engine and processing phase support it. These models must not be conflated into a single mechanism.

### Central question

> In what sense can an aspect make an object "gain additional capabilities": **the caller sees a new interface on a wrapper**, **the runtime generates a new subclass**, or **the target type genuinely gains declarations in the woven program**?

This is a question about **structural capability**, not just changing advice order. "When supported by tools" is a crucial condition: many AOP mechanisms only intercept existing methods and **provide no way** to add fields, methods, or interfaces to the original class.

### Lesson objectives

After this lesson, you can:

1. Distinguish **behavioral crosscutting** from **structural crosscutting**.
2. Explain interface introduction, mixin, inter-type method, inter-type field, and adding `implements`/`extends` relationships per engine capabilities.
3. Distinguish changes to the **original type**, **subclass**, **proxy**, **decorator**, **metadata registry**, and **generated code**.
4. Understand the impact on the Java type system, compile-time visibility, runtime casts, reflection, generics, serialization, and binary compatibility.
5. Evaluate constraints of final classes/methods, records, sealed hierarchies, constructors, visibility, and JVM class loading.
6. Design state/lifecycle for added properties, especially shared/per-object state and thread safety.
7. Resolve conflicts when multiple aspects declare methods or fields, signature/erasure collisions, and ordering issues.
8. Choose when to use introduction versus composition/decorator or extending the API in the standard way.
9. Run a complete **Java 17 example** proving that a JDK dynamic proxy implements extra interfaces and methods on the proxy **without modifying the target's bytecode or fields**.
10. Build a test matrix verifying both **type shape** and **behavioral contracts** after applying an aspect.

**Scope:** This is **general** basic and advanced Aspect/AOP knowledge. Do not generalize the behavior or syntax of one AOP engine into a universal rule for all tools.

## 2. What is structural crosscutting?

If an advice logs on every call to `save()`, it adds **observable behavior** without necessarily changing the class's public API. If a tool causes objects of type `Document` to gain `getVersion()`, `setTag(...)`, or implement `Auditable`, we are talking about a **structural change** at the appropriate level.

Desired example:

~~~text
Before:
    Document
       + title()
       + save()

After an appropriate introduction:
    Document or a tool-generated substitute type
       + title()
       + save()
       + tag()          <-- new member
       + setTag(value)  <-- new member
       + state tag      <-- state provided by intro
       implements Tagged
~~~

The diagram is a **conceptual goal**, not a claim that the `Document` class in every implementation actually receives fields or changes its `Class` object. To draw conclusions, you must inspect **the object the caller uses**, **the binary actually loaded**, and **the metadata visible to reflection**.

### 2.1. Common structural modifications

| Capability | Meaning | Important conditions |
| --- | --- | --- |
| **Introduce method** | Adds a callable operation to a selected type/object. | Visibility, name/signature, implementation, bytecode/API compatibility. |
| **Introduce field/property** | Adds state or an accessor associated with the object. | Owner, initialization, thread safety, lifecycle, reflection. |
| **Introduce interface** | Makes the object/type satisfy an additional protocol. | Must have implementations for required abstract methods. |
| **Introduce superclass/parent relation** | Changes type relationship per tool capabilities. | Java inheritance restrictions, constructors, verifier, conflicts. |
| **Introduce implementation/mixin** | Provides behavior and sometimes state from another component. | Delegation vs weaving, per-instance vs shared state. |
| **Introduce metadata/annotation** | Changes metadata readable by tools. | Retention, runtime visibility, compile/load time, lookup site. |

Not every tool supports every row. Some tools only support intercepting existing methods; some support only interface introductions; some support many forms of inter-type declarations.

### 2.2. Adding an interface differs from adding methods to the original target

A proxy can implement `Tagged` and provide `tag()` right inside the handler even though `Target.class` lacks that method. A caller casting the **proxy** to `Tagged` succeeds; casting the **original target** to `Tagged` still fails.

Conversely, if source/bytecode weaving actually puts the interface onto the target class and adds method implementations, callers using the woven class may see those members depending on compile/runtime visibility. These are two different semantics.

### 2.3. A real field differs from an external "property"

A `Map<Target,State>` or a field in a proxy handler can create the impression that "the target has a tag property." However, reflection on `Target.class.getDeclaredFields()` will **not** show a new field merely because the map/handler exists. Do not call a proxy-side association a **field injected into the target class**.

## 3. Mechanism 1 — Interface proxy and delegation

With JDK dynamic proxy, Java can create a runtime proxy class implementing **one or more interfaces** passed to `Proxy.newProxyInstance`. The `InvocationHandler` decides how each method invocation is handled.

~~~text
Caller holds Reader + Tagged
            |
            v
Proxy implements Reader, Tagged
            |
            +--> read(key)   -> delegates to Reader target
            |
            +--> tag()       -> reads handler state
            +--> setTag(...) -> writes handler state
            |
            v
Original Reader target
   + read(key)
   (does not automatically have Tagged, tag/setTag)
~~~

This capability is often used to illustrate **interface introduction via proxy**. However, it must be stated accurately:

- The proxy object gains **the interface and callable methods of the interface**.
- The original target object does not change its class and has no fields injected.
- The implementation for the new methods lives in the proxy's handler/delegate.
- Client source code wanting to call `tag()` must know the `Tagged` type or check/cast dynamically.
- Invocations going directly to the target, bypassing the proxy, do not see the wrapper's introduced behavior.
- Interface method selection and equality semantics must be tested.

### 3.1. What JDK dynamic proxy does not do

A JDK interface proxy **does not** create an arbitrary subclass of a concrete target class. It does not alter the class definition of an existing target, does not add a public method directly to `Target.class`, and does not always make `(ConcreteTarget)proxy` valid.

It also does not automatically expose **a new method not belonging to the declared interfaces** as a typed callable Java method for clients. To introduce an operation to a proxy this way, an interface carrying the corresponding method signature is required.

### 3.2. The handler must be able to execute both groups of methods

A handler that delegates every method to the target via `method.invoke(target,args)` will fail when a method belongs to the new interface that the target **does not implement**. You must branch:
- Methods belonging to the original interface -> invoke target.
- Methods belonging to the new interface -> invoke the appropriate implementation/mixin state.
- `equals/hashCode/toString` -> decide clear semantics.
- If signatures overlap between interfaces -> understand how the proxy chooses `Method` and dispatches; do not rely blindly on `getDeclaringClass()` when signatures overlap.

Otherwise, introducing an interface on paper whose methods do not run properly is a **contract bug**, not a successful introduction.

## 4. Mechanism 2 — Explicit decorator or adapter implementation

A normal class can implement multiple interfaces and forward operations:

~~~java
interface Reader {
    String read(String key);
}

interface Tagged {
    String tag();
}

final class TaggedReader implements Reader, Tagged {
    private final Reader target;
    private final String tag;

    TaggedReader(Reader target, String tag) {
        this.target = target;
        this.tag = tag;
    }

    public String read(String key) {
        return target.read(key);
    }

    public String tag() {
        return tag;
    }
}
~~~

This is an **illustrative snippet**, not a standalone program. It **does not require an AOP engine with an introduction primitive**. Strengths:
- Type relationships are clearly visible at compile time.
- The implementation is easy to test and debug.
- Per-instance state ownership is clear.
- Standard IDE/refactoring/linting tools work normally.
- No special runtime weaving/dependency.

Trade-offs:
- Must manually write/wire wrappers and forwarding logic.
- Callers must receive the decorator instead of the target.
- The original target class still lacks the new interface.
- Constructor/decorator chains and resource ownership require clear design.
- If the number of wrapper types is large, boilerplate can grow.

**When to prefer it?** When there are only a few types, API requirements are very clear, a broad crosscutting scope is unnecessary, and compile-time control outweighs automatic introduction.

## 5. Mechanism 3 — Subclass or generated subclass

A code generator/runtime library can generate a subclass:

~~~text
BaseTarget
    ^
    |
GeneratedTargetProxy
   + overridden/intercepted methods
   + new methods if the generator supports them
   + additional fields in the subclass
~~~

If the subclass is valid, the proxy can be assignable to the base class. However, distinguish:
- A **new field in the subclass** is not a field placed into the **base class** definition.
- A new method in the subclass may require callers to know the generated subtype or an interface.
- `private`, `final` methods, and constructors do not have override semantics like virtual methods.
- A `final` class cannot be subclassed.
- Existing object state and the constructor/delegation process can vary across generators.

### 5.1. `final`, records, and sealed hierarchies

- **Final class:** a valid Java subclass of a final class cannot be created. However, it can still be wrapped via an interface proxy/decorator if an abstraction allows.
- **Final method:** a subclass cannot override a final method. Adding a method with a **different name/signature** is a separate matter, though still subject to class constraints.
- **Record:** a record class is implicitly final; you cannot naturally subclass a record like an ordinary base class.
- **Sealed class/interface:** subtype/implementation relationships are controlled by permitted subtypes. A proxy cannot assume it is allowed to implement any sealed interface or subclass a sealed type outside the valid permitted list/rules.
- **Private members:** reflection may find declarations according to access permissions, but that does not turn a private method into a normal override point.

With source/bytecode weaving, the limits, tool handling, and transformation phases may differ; do not automatically infer that "final always forbids every form of AOP."

### 5.2. Constructors and object initialization

A generated subtype must have a valid strategy for initializing superclass state. You cannot assume the target's constructor always runs exactly once on the same object across all proxy types. Invariants established in constructors, side effects during object creation, and `this` escaping in constructors must be tested on the real engine.

Do not use introduction just to avoid designing a constructor/resource lifecycle with a clear contract.

## 6. Mechanism 4 — Structural source or bytecode weaving

Some AOP engines support **true structural introductions**: during source transformation, compile-time weaving, post-compile processing, or load-time weaving, they can modify the class artifact to have:
- Method implementations.
- New fields.
- Interface declarations.
- Certain other metadata/type relationships depending on tool capabilities.

This case differs from JDK interface proxy: the change can be reflected in the **loaded binary class definition**, not merely on a wrapper object.

### 6.1. The compile-time visibility problem

There are at least three perspectives to check:

1. **Original source:** does `Target.java` declare that member?
2. **Client's compiler:** does the compiler know about the introduced member/interface thanks to the toolchain?
3. **Runtime:** does the loaded class binary contain the introduced member?

A woven class artifact can contain a method absent from the initial source, yet a client file compiled with `javac` on a different classpath/compile pipeline might not see the member as intended. Conversely, a client compiled against a woven artifact whose runtime loads the **unwoven version** may hit linkage or cast errors.

Do not say "it was introduced at runtime, so all compiling sources automatically know the new method." Check build inputs, compile order, classpath/module path, and artifact deployment.

### 6.2. Class loading and class identity

A `Class` object reflects the **class defined by the JVM** via a loader. If transformation occurs before the class is defined, the new structure can become part of that definition. Once the class is loaded, structural modification capabilities via instrumentation/redefinition are restricted by the JVM and tools; do not assume fields/methods/interfaces can be arbitrarily added to an already-loaded class.

Classes with the same name loaded by two different classloaders are still **two distinct runtime types**. Classloader-scoped weaving/configuration can cause one module to see introduced members while another module does not.

### 6.3. Build consistency

Ensure:
- The right transformation tool runs in the build.
- Sources and generated artifacts match versions.
- Client compilers use the right binary/API view.
- Production loads the same artifact (or transforms equivalently at load time).
- Incremental build caches are properly invalidated when introductions change.
- Integration tests run against the final artifact, not just classes in the IDE.

### 6.4. Why does weaving not automatically make everything right?

Adding a member at the binary level is only a **type/structure capability**. It does not guarantee:
- Return values match the domain contract.
- Fields have the right owner/scope.
- Thread safety.
- Initialization happens at the right time.
- Serialization/binary compatibility.
- Absence of conflicts with other aspects.
- Security/lifecycle are not bypassed.

## 7. Interface introduction: "implements" alone is not enough

Suppose we want `Invoice` to gain a capability:

~~~java
interface Auditable {
    String auditId();
}
~~~

A tool that puts `implements Auditable` onto a type without providing an implementation for `auditId()` will have to resolve the missing abstract method. Depending on the tool, you must introduce an implementation, point to a delegate/mixin, or have a valid default implementation.

### 7.1. Interface default methods

Java interfaces can have `default` methods. However, they do not automatically resolve all conflicts:
- Two interfaces having `default` methods with the same signature may require explicit disambiguation.
- A valid class method can take precedence over a default implementation under Java rules.
- With JDK dynamic proxy, invoking a default method can still go through the handler; invoking the default implementation is an operation with its own API/semantics, not something that happens automatically if the handler just returns null.
- If the introduced method relies on a target field that the target lacks, appropriate state/bridging must be created.

### 7.2. Clients must have appropriate typing

If only a runtime proxy implements `Auditable`, the variable:

~~~java
Reader reader = ...;
~~~

does not automatically have the `auditId()` method in the compile-time type `Reader`. The client needs to:
- Receive a reference typed as `Auditable`.
- Check `instanceof Auditable` and use a pattern variable/cast.
- Or have an API/factory returning a type expressing both capabilities.

Some weaving toolchains can integrate with the type model so the compiler sees introduced declarations, but the right toolchain and artifacts must be used.

### 7.3. Does a new subtype have business meaning?

"The object supports `Auditable`" is a behavioral promise. If `auditId()` always returns null or an unstable ID when the contract promises a persistent ID, merely adding the interface does not achieve substitutability. An introduction must have **behavioral contract tests** just like a normal implementation.

## 8. Method introduction: name, signature, and overloading

An inter-type method can add operations such as `tag()`, `setTag()`, `validate()`, or `snapshot()` depending on the selected target type. Points to handle:

1. **Method name** may already exist on the target.
2. **Parameter signature** may collide with an existing method or a method from another aspect.
3. **Return type** may be incompatible when overriding/implementing.
4. **Generic erasure** can make two declarations that look distinct in source become a **name clash** in the JVM.
5. **Visibility** may prevent exposing a member as desired.
6. **Exception declarations** may not fit the interface contract.
7. **Bridge methods** and covariant returns can affect reflection/dispatch.
8. **Default methods** can conflict in multiple-interface composition.
9. **Varargs and overloaded methods** require accurate matching/call-site resolution.
10. **Domain-meaningful method names:** adding `validate()` should not accidentally alter how an existing API invokes validation.

### 8.1. Signature collisions must have a conflict policy

For example, the target already has:

~~~java
String tag();
~~~

An aspect also wants to introduce `String tag()`. You cannot simply say "the introduction beats the old method" for all engines. Check whether the tool:
- Rejects due to duplicate/conflict.
- Allows implementation override by precedence if a specific contract exists.
- Picks a different implementation per binding rules.
- Forces renaming/changing the interface or refactoring.

If two aspects introduce the same method, decide who owns it, who overrides, or fail fast. Do not rely on undocumented classpath scan/weaving order.

### 8.2. Do not rely on return type to distinguish overloads

In Java source, overloads cannot differ solely by return type. An introduction with `String status()` and an existing `int status()` are not two methods that can coexist as ordinary source overload choices. Complex JVM descriptor/bridge issues may arise, which the tool must resolve per verifier/compiler rules and API contract, rather than unconditionally "adding both."

### 8.3. Generics and erasure

Two declarations:

~~~java
void process(java.util.List<String> items);
void process(java.util.List<Integer> items);
~~~

This is **conflict-illustrating code**, not valid Java code in the same class: after type erasure, both share the erasure `process(List)`. Introductions must be checked after erasure, not just by comparing the text of generic arguments.

### 8.4. Introduced methods must be tested like real APIs

Calling `tag()` is not just checking "is it callable." Test:
- Valid initial values.
- Null/invalid inputs.
- Exception contracts.
- State isolation across objects.
- Thread safety under concurrent get/set.
- Visibility to clients compiled against the final artifact.
- Behavior after serialization/deserialization when supported.

## 9. Property or field introduction: who owns the state?

Adding a field woven into the target has different semantics from creating a field in a handler or registry.

### 9.1. State can be attached in three places

~~~text
(A) Woven target field
      Target+introducedField

(B) Proxy/decorator field
      Proxy(tag) -> Target(no field)

(C) External association
      Registry[Target identity] -> tagState
~~~

All three can support `tag()`/`setTag()` operations under an appropriate API, but they have different properties:

| Property | Field woven in target | Proxy state | State in registry |
| --- | --- | --- | --- |
| Direct owner | Woven target instance. | Proxy/handler instance. | Registry/association. |
| Two proxies, same target | Can share state when reading target field. | Can separate state per proxy. | Depends on keying by target or proxy. |
| Reflection on target class | Can see field if genuinely woven. | Does not see proxy's field. | Does not see registry state as a field. |
| Cleanup | Follows target + resource lifecycle. | Follows proxy lifetime. | Requires removal/eviction. |
| Risk | Initialization, binary/schema changes. | Multiple wrappers, ownership. | Retention, keys, concurrency. |

There is no universally best option. What matters is the **identity/lifetime unit of the introduced data**.

### 9.2. Per-instance or shared?

An **instance** introduced field typically isolates data across target instances under the right model; a **static** field is class/runtime-type level state, shareable across many objects. However, classloaders and weaving scopes can cause the same class name to produce multiple separate versions.

If each target must have an independent ID, a mutable static field `currentAuditId` is wrong. If a shared immutable policy is desired, repeating the policy on every target may be unnecessary.

### 9.3. New fields need initialization

A field of type `String tag` has a JVM default of null if not explicitly initialized; for primitive `int`, default is 0. However, the **JVM default is not necessarily the right business default**. If the interface promises `tag()` is always non-null, design an initializer/constructor hook/lazy-safe initialization or accessor logic with an appropriate contract.

### 9.4. Thread safety

If a singleton target is used by multiple threads, an introduced instance field is still shared across multiple calls. An `int updates++` is not atomic; a shared `StringBuilder` is not concurrency-safe; `volatile` provides visibility for a single field but does not automatically make compound operations atomic.

Use `AtomicInteger`, synchronization, immutable snapshots, or per-invocation state as required. Per-target does not mean per-thread.

### 9.5. Lifecycle/resources

If an introduced field holds an `InputStream`, listener, thread, cache, or lock, a clear owner/close/unregister mechanism is needed. When a real field is attached to the target, it can retain resources until the target is no longer reachable; GC is not a deterministic lifecycle hook for closing off-heap resources.

If a registry holds strong keys from target to state, the registry can keep targets alive indefinitely. If a proxy has a field holding the target, the proxy lifetime can extend the target lifetime. Do not treat introductions as free regarding memory.

## 10. Runnable Java 17 example: a proxy introducing the `Tagged` interface

The following example intentionally **uses no special weaver**, relying solely on Java 17 APIs. It illustrates **interface introduction on a proxy**:
- Target `BasicReader` implements only `Reader`.
- The created proxy implements both `Reader` and `Tagged`.
- `read` goes to the target; `tag`/`setTag` are handled in the invocation handler.
- Two proxies wrap the **same target**, but each handler has its own `tag` state.
- `Object` methods `equals`, `hashCode`, `toString` are handled with **proxy identity** semantics, without trying to give proxy and target the same identity.
- Errors from the target are unwrapped from `InvocationTargetException`, preserving the original exception for the caller.
- Reflection on `BasicReader` does not show a `tag` method; the introduction exists only on the proxy.

Create the file **`InterfaceIntroductionDemo.java`**:

~~~java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.Arrays;

public class InterfaceIntroductionDemo {
    interface Reader {
        String read(String key);
    }

    interface Tagged {
        String tag();
        void setTag(String value);
    }

    static final class BasicReader implements Reader {
        @Override
        public String read(String key) {
            System.out.println("TARGET read " + key);
            if ("BAD".equals(key)) {
                throw new IllegalArgumentException("bad key");
            }
            return "DATA:" + key;
        }
    }

    static final class IntroductionHandler implements InvocationHandler {
        private final Reader target;
        private String tag = "unset";

        IntroductionHandler(Reader target) {
            this.target = target;
        }

        @Override
        public Object invoke(Object proxy, Method method, Object[] args)
                throws Throwable {
            if (method.getDeclaringClass() == Object.class) {
                return switch (method.getName()) {
                    case "equals" -> proxy == args[0];
                    case "hashCode" -> System.identityHashCode(proxy);
                    case "toString" -> "TaggedReaderProxy";
                    default -> throw new UnsupportedOperationException(
                            method.getName());
                };
            }

            if (method.getDeclaringClass() == Tagged.class) {
                return switch (method.getName()) {
                    case "tag" -> tag;
                    case "setTag" -> {
                        tag = (String) args[0];
                        System.out.println("INTRO setTag " + tag);
                        yield null;
                    }
                    default -> throw new UnsupportedOperationException(
                            method.getName());
                };
            }

            try {
                return method.invoke(target, args);
            } catch (InvocationTargetException wrapped) {
                throw wrapped.getCause();
            }
        }
    }

    static Reader attachTag(Reader target) {
        return (Reader) Proxy.newProxyInstance(
                Reader.class.getClassLoader(),
                new Class<?>[] { Reader.class, Tagged.class },
                new IntroductionHandler(target)
        );
    }

    public static void main(String[] args) {
        Reader target = new BasicReader();
        Reader first = attachTag(target);
        Reader second = attachTag(target);

        System.out.println("FIRST Reader=" + (first instanceof Reader));
        System.out.println("FIRST Tagged=" + (first instanceof Tagged));
        System.out.println("TARGET Tagged=" + (target instanceof Tagged));
        System.out.println("SAME class="
                + (first.getClass() == target.getClass()));
        System.out.println("SAME object=" + (first == target));

        Tagged a = (Tagged) first;
        Tagged b = (Tagged) second;
        a.setTag("alpha");
        b.setTag("beta");
        System.out.println("TAGS first=" + a.tag()
                + " second=" + b.tag());

        System.out.println("CLIENT " + first.read("A"));
        System.out.println("CLIENT " + target.read("B"));

        System.out.println("PROXY self-equal=" + first.equals(first));
        System.out.println("PROXY target-equal=" + first.equals(target));
        System.out.println("PROXY text=" + first);

        boolean targetHasTagMethod = Arrays.stream(
                target.getClass().getDeclaredMethods()
        ).anyMatch(method -> method.getName().equals("tag"));
        System.out.println("TARGET method tag=" + targetHasTagMethod);

        try {
            first.read("BAD");
        } catch (IllegalArgumentException error) {
            System.out.println("CLIENT error=" + error.getMessage());
        }
    }
}
~~~

Compile and run with JDK 17 or higher:

~~~bash
javac InterfaceIntroductionDemo.java
java InterfaceIntroductionDemo
~~~

**Expected stdout, in exact order:**

~~~text
FIRST Reader=true
FIRST Tagged=true
TARGET Tagged=false
SAME class=false
SAME object=false
INTRO setTag alpha
INTRO setTag beta
TAGS first=alpha second=beta
TARGET read A
CLIENT DATA:A
TARGET read B
CLIENT DATA:B
PROXY self-equal=true
PROXY target-equal=false
PROXY text=TaggedReaderProxy
TARGET method tag=false
TARGET read BAD
CLIENT error=bad key
~~~

### 10.1. Why is `FIRST Tagged=true` while `TARGET Tagged=false`?

`Proxy.newProxyInstance` creates a proxy object implementing the two supplied interfaces. The original `BasicReader` only implements `Reader` and has not been structurally modified, so when `target` is a reference of type `Reader`, `target instanceof Tagged` returns false.

This is direct evidence of **interface introduction on a wrapper**, not an interface woven into the target class.

### 10.2. Why do the two proxies have different tags?

Each call to `attachTag(target)` creates **a new `IntroductionHandler`** with its own `tag` field. Even though both handlers hold the same target, `a.tag()` and `b.tag()` remain `alpha` and `beta`.

This is **per-proxy state**, not per-target state. If the requirement is "each `Reader` target has only one tag, seen by all wrappers," a different owner/map/field is needed along with tests for identity association.

### 10.3. Why does `read()` retain the original target behavior?

The handler forwards `Reader` methods via `method.invoke(target,args)`. `read("A")` prints `TARGET read A` and returns `DATA:A`. The error on `read("BAD")` is unwrapped from `InvocationTargetException`, so the caller still receives `IllegalArgumentException("bad key")`.

Introducing a new interface does not necessarily change the semantics of existing operations — but that must be **implemented and tested**, not assumed to happen automatically with every handler.

### 10.4. Why is `tag` absent from target reflection?

`Arrays.stream(target.getClass().getDeclaredMethods())` reflects methods declared in the loaded `BasicReader` class. They do not include `tag` because the handler only installs the method for the proxy. The tag data is also a field of `IntroductionHandler`, not a new field of `BasicReader`.

If a real weaving engine adds `tag` to the class artifact, reflection results may differ; you must test that artifact rather than inferring from this demo.

### 10.5. Identity and `equals` are a contract that must be chosen

`first != target` because they are two objects. The handler defines `equals` by comparing proxy identity, so `first.equals(first)` is true and `first.equals(target)` is false. `hashCode` matches that identity semantics. `toString` has the proxy's own value.

If an API previously promised the target's object identity, a new interface does not make the proxy "completely transparent." This is a difference that must be resolved at the abstraction boundary.

### 10.6. What does the demo intentionally not guarantee?

- Does not inject a new field into the target class.
- Does not add a new Java method declaration to `BasicReader`'s source/bytecode.
- Does not use the syntax of a specialized ITD/weaving engine.
- Does not create a subclass of `BasicReader` (the class is even declared `final`).
- Does not make the original `Reader` interface extend `Tagged`.
- Does not handle multiple interfaces with overlapping method signatures; `getDeclaringClass` branches correctly thanks to **non-overlapping** methods in the demo.
- The handler stores a mutable `String tag` and runs sequentially; if multiple threads set/read the same proxy, an appropriate memory-visibility/atomicity contract is needed.
- Does not handle serialization, complex module access, async streams, or production-grade resource lifecycles.

### 10.7. Practice extension

You can add a `clearTag()` method to `Tagged` and update the handler accordingly. To uphold the contract, verify:
- `clearTag()` returns to a defined state.
- Two proxies have independent state.
- Target reflection still does not see the added method.
- If sharing a single handler across two proxies, state **can** become shared and must be documented.
- If thread-safe semantics are desired, specify the linearization/visibility of get/set/clear.

This is an exercise in designing interface extension **via proxy**, still not field introduction via weaving.

## 11. When an introduced method calls back into the target

An introduced method can be implemented by:
- Reading handler state.
- Calling an existing method on the target.
- Delegating to a helper/mixin object.
- Executing completely new behavior.
- Combining multiple target operations.

For example, an introduced `snapshot()` could call `read()` multiple times. However, you should decide whether to **call through the proxy or the target**:
- Calling `target.read()` directly may bypass advice placed on the proxy's `read()`.
- Calling `proxy.read()` goes through advice, but can easily cause recursion if `read()` itself calls `snapshot()`.
- If the introduced method runs inside a woven class, self-invocation semantics depend on the join-point model.

This is an **interception path** issue, independent of whether the new field/method exists. Adding structure does not automatically fix self-invocation or recursive advice bugs.

### 11.1. Avoid unintended duplicate side effects

An introduced method `saveAndTag()` calls `save()` and then updates the tag. If an outer aspect retries and `save()` is not idempotent, repeating the entire operation can create duplicate changes. You must define atomicity, failure/rollback, and retry boundaries.

### 11.2. Watch transaction/resource scopes

If an introduced method opens a stream/lock or attaches state alongside a business operation, who closes them? A method returning a stream cannot have the wrapper's `finally` close the resource upon return if the caller still needs to read from it. With async, `CompletionStage` completion may happen after the method returns.

### 11.3. Executing field access vs accessor methods

One AOP tool may support field-get/set join points; another tool only sees method calls. If a policy relies on intercepting every read/write of an introduced field, verify whether it actually observes field accesses. A direct field access does not automatically become a method invocation on a proxy.

## 12. Conflicts when multiple aspects alter structure

A large program may have:
- Aspect A introducing `getTag()`.
- Aspect B also introducing `getTag()` with a different meaning.
- A base class already having `getTag()`.
- A mixin requiring a `tag` property while another mixin uses the same name.
- A new interface having a `default` method with the same signature.
- A generated bridge method matching the descriptor.

### 12.1. Resolution strategies

| Situation | Strategy to consider |
| --- | --- |
| Method already exists | Reject, rename/change API, or precedence if tool has clear semantics. |
| Two introductions collide on method | Fail fast or declare explicit override rule. |
| Field name collision | Assign clear owner/namespace or change state model. |
| Interface methods unimplemented | Provide valid delegate/default implementation. |
| Generic erasure name clash | Change signature/API; do not expect runtime to distinguish erased generics. |
| Two advices use state with different owners | Separate per-target/per-proxy/per-flow semantics. |
| Intertwined initialization | Pick lifecycle owner and verify state creation order. |
| Build artifact version mismatch | Rebuild/weave synchronously and test the binary. |

Do not treat source order, alphabetical class name, or registry insertion order as a **structural priority contract** unless the tool documents it.

### 12.2. Advice precedence differs from member conflict resolution

Advice order governs wrapper nesting for **an execution join point**. Member introduction conflicts concern **type shape** and implementation choice; they may be resolved in the compiler/weaver before runtime. Reversing advice order does not automatically eliminate duplicate methods.

### 12.3. An introduced interface can change method overload resolution

If the compile-time view of a type gains an overload, a client's compiler may pick a different method at ambiguous or overload-dependent call sites. This is a **source compatibility** consequence, not just runtime dispatch. It must be tested against consumer source code and the final build artifact.

## 13. Source compatibility, binary compatibility, and behavioral compatibility

These three axes do not substitute for one another:

### 13.1. Source compatibility

Does existing compiling client source still compile after introducing a method/interface?
- A new method can create overload ambiguity.
- A new interface can bring abstract methods that implementations must satisfy.
- An introduced type can affect generic bounds.
- Standard client `javac` may not yet know about the introduced member if the build pipeline does not bring the declaration into the compile-time view.

### 13.2. Binary compatibility

Can previously compiled class files continue to link/run with transformed artifacts?
- Do class/method/field descriptors match?
- Was an unwoven artifact accidentally loaded?
- Does runtime hit `NoSuchMethodError`, `NoSuchFieldError`, `AbstractMethodError`, or other linkage errors?
- Are classloader/module boundaries right?

Do not claim every introduction causes these errors; they are **failure modes to test** when build/runtime artifacts are out of sync.

### 13.3. Behavioral compatibility

Even if code compiles and links:
- Do return values match the contract?
- Are exception types/causes and nullability preserved?
- Do objects attached with new state have the right identity/lifetime?
- Did existing methods have their behavior altered unintentionally by advice or mixins?
- Are concurrency/serialization/lazy streams/async outcomes correct?
- Do clients relying on reflection/equality still work?

An introduction that succeeds at the structural level can still fail at the behavioral level.

### 13.4. Compatibility should be stated per client boundary

A JDK interface proxy implementing `Reader,Tagged` can substitute for the target well under the `Reader` contract, yet cannot replace the concrete target type regarding `getClass`, serialization, or casts. Do not promise complete transparency across all Java observations.

## 14. Reflection, annotations, and tooling after introduction

### 14.1. Which object does reflection inspect?

- `target.getClass()`: the original target's class.
- `proxy.getClass()`: the generated proxy class.
- `wovenTarget.getClass()`: the class definition actually loaded after transformation.

If the introduction lives only on the proxy, reflection on the target does not see the handler's fields. If bytecode was woven into the target, reflection may see members per visibility and the corresponding `getMethods`/`getDeclaredMethods` query.

### 14.2. Annotation lookup

An annotation can reside on:
- The new interface.
- The introduced method.
- The target implementation.
- The mixin/delegate implementation.
- The proxy-generated method.
- The woven bytecode artifact.

Java reflection does not automatically merge annotations from all locations into a single view. An advice matching metadata must specify lookup locations, retention, and inheritance semantics. If the matcher only reads methods of the original interface, annotations on the mixin may go unseen.

### 14.3. IDE, debugger, stack traces

Generated methods or woven code can cause:
- IDE navigation not to jump to source like a normal method.
- Stack traces to add frames from proxies/interceptors/bridges.
- Source-level breakpoints not to match transformed bytecode locations.
- Incremental compilation caches to go stale when structure changes while artifacts are not refreshed.

These limitations are **toolchain observability** issues; they do not prove an introduction is wrong, yet clear debugging/build instructions are needed.

## 15. Serialization, state migration, and versioning

If a woven class gains an instance field, the serialized form or reflection-based mappers can change — **depending on the serialization mechanism**. With Java native serialization, default field serialization and `serialVersionUID` require consideration; with JSON mappers, new getters/fields may appear in schemas when discovered by tools.

A proxy holding fields in a handler also has a different object graph/serializability from the target. Do not assume that a `Serializable` target means every handler/delegate and proxy setup will serialize/deserialize as expected.

### 15.1. Compatibility with old data

When a new structure is deployed:
- For data saved before the introduction, what default does the new field get?
- When deserializing an old object, what invariants must introduced members satisfy?
- Is migration/backfill needed?
- How will an unwoven target handle reading data that contains the new field?
- Will older client versions fail or safely ignore valid fields when calling the new API?

### 15.2. Object identity after deserialization

If introduced state lives in a proxy handler, deserializing or creating a new wrapper can create fresh state. If state lives in a woven target field, it may follow serialized fields depending on the mechanism. Identify the **source of truth** and persistence contract rather than conflating the two models.

### 15.3. Do not put every target into a registry to "hold properties"

If using an external association, a global strong-key map can retain all unused targets. If values hold back-references to keys, even weak-key mappings must be inspected for retained paths. Explicit removal, per-request/per-target owners, or business-bounded ID-based stores may be necessary.

## 16. Security and access permissions when adding APIs

Introduction can expand the **attack surface**. A method `resetAudit()` that did not exist on the old API and now becomes a public method on a wrapper or transformed class can be invoked by callers holding an appropriate reference.

Ask:
1. Should the new method be public?
2. Are proper authorization and validation in place?
3. If the mixin accesses target state, is that access permitted?
4. Could the new interface accidentally cause serializers/routers/discoverers to treat the object as having a sensitive capability?
5. Are there direct-target call paths bypassing proxy enforcement?
6. Do security pointcuts match the new methods?
7. Can an introduced method bypass invariants of the old domain API?
8. Are negative tests needed for untrusted callers?

### 16.1. "Implements interface" is not proof the caller has permission

A marker interface or `Auditable` only describes a capability/contract at the type level. It does not authenticate user identity. If there are sensitive methods, policies must be enforced at trusted boundaries and inside implementations when needed.

### 16.2. Reflection is not the sole security boundary

A public introduced method can be called via typed APIs or reflection. Relying on "users don't know the generated method name" is not a security policy. Design real access modifiers and enforcement.

### 16.3. Do not log all introduced state

A field like `tenantContext` can contain sensitive data. Advice that automatically logs every field via reflection for debugging can leak secrets or cause recursion. Only log allowlisted, sanitized, and size-bounded fields.

## 17. State initialization, lifecycle, and concurrency

### 17.1. One introduction can serve multiple objects

If the same aspect introduces an interface for multiple targets:
- One aspect instance can serve multiple targets.
- State can live inside each proxy/handler.
- State can live inside each woven target.
- State can live in a shared registry.
- A mixin object can be a singleton or created per target depending on configuration.

You must specify the association key and owner. Do not assume one aspect declaration spawns exactly one object per target.

### 17.2. Case of creating two proxies for the same target

In the Java demo, the tag is attached to the **handler**, so two wrappers have two separate tags. If the business logic requires a single unique tag on the target, that approach is insufficient. Choose:
- A single proxy with a stable owner.
- State attached to the target via appropriate weaving.
- A per-target identity registry with cleanup.
- An adapter managing canonical identity.

Each choice carries different risks for equality, references, and memory.

### 17.3. Concurrency

If `setTag()` is called on the same proxy from multiple threads, the mutable `String tag` field in the demo lacks explicit synchronization/`volatile`. Reference assignment is atomic per Java rules, but reading threads may see undesired visibility/ordering. Use `volatile`, `AtomicReference`, or locks when the contract requires; if an operation spans multiple fields, synchronize across the entire invariant.

### 17.4. Lazy initialization

An introduced member may initialize state on first call. With multiple threads, logic like `if (state==null) state = new State()` can race, creating multiple instances or unsafe publication. Choose a proven safe-publication/lazy-initialization strategy rather than hoping the first call will be sequential.

### 17.5. Cleanup

An introduced field holding a connection, stream, listener, or executor needs explicit close/unregister. A proxy wrapper does not automatically close the target in time just because the wrapper is GC'd. With hot reload/classloader unloading, registries must remove references to the old module's classes/methods/proxies.

## 18. When to use introduction, and when not to?

### 18.1. Valuable cases

- A small, independent capability applied consistently across many types outside a single hierarchy.
- Integrating interface protocols like `Tagged`, `Auditable`, `Identifiable` for many objects when tools support it and the contract is clear.
- Code generation or weaving that reduces repetitive structural boilerplate with genuine crosscutting meaning.
- A domain/legacy model with many targets where extending via existing composition is hard to keep clean.
- Test/debug tooling needing an auxiliary capability without changing core business logic.

### 18.2. Cases to consider composition first

- Extending only one or two classes.
- Source and API can be edited directly and clearly.
- The introduced field holds complex state or resources with critical lifecycles.
- The new method has substantial business logic needing its own dependencies/services.
- New security policies require a clear trusted boundary.
- The build/weaving toolchain is more complex than the benefit of avoiding boilerplate.
- The runtime has multiple classloaders/AOT/native constraints making generated structure hard to stabilize.
- Consumers need standard compile-time discoverability/refactoring.

### 18.3. A pragmatic decision

If the goal is "every object of these types gets a method to return a tag":
1. Can we define a `Tagged` interface and a decorator?
2. Do we need the **real target class** to implement `Tagged`, or is callers using a wrapper sufficient?
3. Are callers using concrete classes or interfaces?
4. Does state live on target/proxy/registry and for how long?
5. Do thousands of class artifacts need changing, or only a few object wrappers?
6. To what extent does the runtime/build tool actually support method/field/interface introduction?
7. Are tests for reflection, serialization, concurrency, and security sufficient?

Only when the answers show a clear benefit should you choose structural AOP introduction over ordinary API/composition.

## 19. Testing matrix after structural introduction

| Test case | What to verify |
| --- | --- |
| **Interface visibility** | `instanceof IntroducedInterface` is true on expected objects. |
| **Original target** | Original target does or does not change type per actual mechanism, no guessing. |
| **Callable methods** | All introduced abstract methods have valid implementations. |
| **Member reflection** | `getMethods/getDeclaredMethods/getDeclaredFields` match the binary artifact. |
| **Compile-time client** | Consumer code compiles with the right toolchain and type view. |
| **Runtime binary** | The right transformed/generated class is loaded; no linkage failure. |
| **Target methods** | Existing return/exception/side effects preserve contract. |
| **Introduced state** | Defaults, nullability, persistence, and mutations are correct. |
| **Two proxies one target** | Per-proxy vs per-target state is clear and tested. |
| **Multiple targets** | State does not leak between unrelated instances. |
| **Method collision** | Duplicate declarations are handled clearly or fail fast. |
| **Erasure** | No generic name clash; bridge/override are correct. |
| **Final/sealed/record** | No assumption of unsupported subtype generation. |
| **Object methods** | `equals`/`hashCode`/`toString` have valid semantics. |
| **Self-invocation** | Introduced behavior and interception coverage are not misinferred. |
| **Concurrency** | Safe initialization, reads/writes, per-target state. |
| **Error** | Exceptions are preserved; cleanup executes properly. |
| **Serialization** | Round-trip/schema/state migration per contract. |
| **Security** | New API does not bypass authorization or leak data. |
| **Hot reload** | Registry/classloader references are cleaned up. |
| **Version upgrade** | Source/binary/behavioral contracts continue to be tested. |

### 19.1. Compare reflection in the right place

Do not test only on the proxy and conclude the target class was woven. For JDK proxy, test:
- `proxy instanceof Tagged` -> true.
- `target instanceof Tagged` -> false.
- `target.getClass().getDeclaredMethods()` has no `tag`.
- `proxy.getClass()` differs from `target.getClass()`.

With a structural weaving engine, you must **test the real target binary after weaving** per that mechanism.

### 19.2. Important negative tests

Try calling the introduced method when:
- Not using the right wrapper.
- Mixin lacks initialization.
- Input is null/invalid.
- Two aspects have colliding signatures.
- Runtime loads the wrong artifact version.
- Caller casts an incompatible concrete subtype.
- Concurrent threads set state simultaneously.
- Another advice short-circuits or retries the introduced method.

These are more error-prone paths than the happy path "getter returns the right value."

### 19.3. Test by contract, not runtime tricks

If a tool promises interface introduction, assert the capability visible to published callers. Do not try to assert that the generated class name must be a specific string (proxy class names are not stable APIs). If binary weaving promises an introduced field, check the field/behavior on the final artifact rather than just inspecting the old source.

## 20. Common misconceptions

**"Any AOP can add fields/methods/interfaces."** No. Many engines only have interception; structural introduction depends on the tool.

**"A JDK proxy implementing a new interface means the target class changed its `implements`."** No. Only the proxy object has the new interface.

**"Having `tag()` via proxy means `Target.class` has a declared method `tag`."** Not if the method is provided by the handler.

**"A field in the handler is a field introduced into the target."** No. It belongs to the proxy handler.

**"Creating a new subclass means modifying fields of the base class."** No. New fields belong to the subclass, not changing the base class declaration.

**"A final class cannot participate in any AOP."** False. It can be wrapped via an interface or transformed per appropriate tool capabilities; it just cannot be subclassed in standard Java.

**"Records and sealed hierarchies have no restrictions when introducing interfaces."** False. Java type rules must still be respected.

**"Just adding `implements` automatically gives every abstract method logic."** No. A valid implementation/delegate/default method is needed.

**"Two generic methods differing by `List<String>` and `List<Integer>` definitely do not collide."** False due to erasure.

**"Placing aspect A before B in source is a conflict resolver."** There is no such general rule.

**"A source client always sees the introduced method if the runtime class was woven."** No. The compile-time view/toolchain must be compatible.

**"`equals` will automatically make proxy and target have the same identity."** No. The `==` operator only compares references; an equality policy must be designed.

**"Per-target state is inherently thread-safe."** No. The same target can receive multiple concurrent calls.

**"Introduction does not affect serialization."** Never assume that. New fields/getters and proxy graphs can alter schemas or serialization behavior.

**"Without new field reads/writes, privacy does not change."** False. Public introduced APIs can expose previously inaccessible capabilities or data.

**"Adding structure makes all self-calls go through advice."** No. Interception paths still depend on proxy/weaving semantics.

**"Tools transform already-loaded classes arbitrarily."** No. Class redefinition/structural changes are constrained by the JVM and tools.

**"One proxy demo test proves all weaving engines work the same way."** No. Conclude only within the tested model.

## 21. Practice exercises and answers

### Question 1 — Is the proxy or the target modified?

`Reader target` does not implement `Tagged`, `Reader proxy` is created with both `Reader` and `Tagged`. What does `proxy instanceof Tagged` returning true tell us?

**Answer:** The proxy object has the `Tagged` capability. You cannot conclude that the target class gained that interface.

### Question 2 — Two proxies, same target

P1 and P2 both delegate to T, each handler having its own `tag` field. P1 sets `"A"`, P2 sets `"B"`. Which tag belongs to T?

**Answer:** Under that model, there is no tag field on T; P1/P2 hold separate state. To have a per-target tag, change the owner/association.

### Question 3 — Final target

`final class ReadOnlyStore implements Store`. Can a JDK interface proxy implementing `Store` and `Tagged` be created?

**Answer:** Yes, if normal interfaces are valid for proxying and loader/visibility match. `final` prevents subclassing `ReadOnlyStore`, not creating a wrapper object implementing independent interfaces.

### Question 4 — Method conflict

The target already has `status()`; an aspect introduces a method with the same signature but different meaning. Can an implementation be chosen automatically in alphabetical order?

**Answer:** No. Tool-supported conflict rules are required, preferring fail-fast/API renaming when semantics cannot be determined.

### Question 5 — Field location

`target.getClass().getDeclaredFields()` does not see `tag`, yet `((Tagged)proxy).tag()` returns it. Is this a contradiction?

**Answer:** No. The handler/registry can hold the tag without the target class having a new field.

### Question 6 — Compile-time vs runtime

Client `new Target().tag()` fails to compile in standard `javac`, yet the runtime woven binary has `tag`. Why?

**Answer:** The compiler lacks the declaration in its compile-time type view. A compatible toolchain/compiled artifact is required if calling the method with static typing.

### Question 7 — Generic name clash

A class has two methods `process(List<String>)` and `process(List<Integer>)`. Why is that introduction invalid within the same Java class?

**Answer:** Both signatures have the same erasure `process(List)`, creating a name clash.

### Question 8 — State concurrency

An introduced field counts updates with `count++`, and the same target is called by 100 threads. Is the count guaranteed to reach 100?

**Answer:** No; appropriate atomics/synchronization are needed. Introduction does not automatically provide thread safety.

### Question 9 — Security

An aspect introduces a public `resetState()` method onto every domain object. What is the risk?

**Answer:** Increases attack surface; callers holding the capability could break invariants if the method lacks authorization/validation. Trusted boundaries must be defined.

### Question 10 — Binary mismatch

A client compiles against a woven class artifact having `tag`, while production loads the unwoven version. What can happen?

**Answer:** Depending on the call site, linkage errors such as `NoSuchMethodError` or other failures can occur. Compile/runtime artifacts must be synchronized.

### Question 11 — Serialization

After introducing the `lastAuditId` field into the binary target, what might old serialized data need?

**Answer:** Defaults/migration/schema/compatibility must be checked per the serialization mechanism; do not assume every round-trip preserves the contract.

### Question 12 — Mixin with async

An introduced method `fetchAsync()` uses a future, and advice around it closes the resource as soon as the method returns the handle. Is that right?

**Answer:** Not necessarily. The task may still be pending; resource lifecycle must follow the completion/ownership contract, not just method return.

### Question 13 — API vs introduction

Only one class needs a simple `tag()` method, and its source can be edited. Should structural AOP necessarily be used?

**Answer:** No. Extending the class directly or using a decorator can be simpler, clearer in typing, and carry fewer toolchain constraints.

### Question 14 — Reflection metadata

A proxy implements the `Tagged` interface which has an annotation on the `tag` method, but a matcher only reads annotations from the target implementation class. Is the matcher guaranteed to see it?

**Answer:** No. Metadata lookup sites and annotation retention/merging policies must be clearly defined.

## 22. Checklist before enabling a structural introduction

1. **Goal:** Adding behavior at join points, or genuinely needing to alter type shape?
2. **Where applied:** Proxy, generated subclass, decorator, source, or bytecode weaving?
3. **Tool capability:** Does it support adding methods, fields, interfaces, or parent relations as required?
4. **Target identity:** Which object has the capability, wrapper or original target?
5. **Compile view:** Does the client compiler see the introduced members?
6. **Runtime artifact:** Does production load the right transformed class?
7. **Type rules:** Final, record, sealed, visibility, constructors, generics/erasure?
8. **Conflicts:** Duplicate methods/fields, default methods, bridge/overload resolution?
9. **Implementation:** Are all abstract interface methods implemented/delegated properly?
10. **State owner:** Does the field/state live on target, proxy, mixin, or registry?
11. **Initialization:** Are default values/invariants valid before the first invocation?
12. **Thread safety:** Does per-target/per-proxy state have concurrent reads/writes?
13. **Lifecycle:** Who closes/unregisters/removes when target/proxy/module shuts down?
14. **Security:** Do new methods expose operations/data?
15. **Existing contract:** Are original return/error/side effects preserved?
16. **New contract:** Does the introduced API have documentation, nullability, failure semantics?
17. **Equality:** Is there a policy for identity, `equals`/`hashCode`/`toString`?
18. **Reflection:** Are annotations, declared methods/fields, and classloaders right?
19. **Serialization:** Schema, version, round-trip/migration?
20. **AOP coverage:** Are new methods observed by other advice if needed?
21. **Ordering:** Do structural conflicts and advice precedence have separate policies?
22. **Async:** Do introduced APIs returning futures/streams preserve lifecycles?
23. **Testing:** Are there build+runtime integration tests, positive and negative paths?
24. **Rollback:** Can the introduction be turned off without breaking client binaries that depend on the new member?
25. **Maintainability:** Does the crosscutting benefit outweigh toolchain/debugging complexity?

## Conclusion

**Adding methods, properties, or interfaces** is a form of **structural change** in AOP models that support introductions/inter-type declarations. However, "gaining capabilities" has multiple levels: **a proxy implementing a new interface**, **a subclass/generated wrapper with new members**, or **a class artifact genuinely transformed by weaving**. Those levels are not equivalent regarding `getClass()`, reflection, casts, binary compatibility, initialization, and ownership.

A good design clearly establishes **what kinds of changes the tool supports**, which object owns the new members/state, whether the compiler and runtime see the same type definition, how conflicts/erasure/inheritance are handled, and whether new methods preserve contracts, security, thread safety, and lifecycles. The Java 17 example shows that interface introduction via JDK proxy is very useful when only extending a wrapper's capability is needed, but **must not be mislabeled as a field/method injected into the original target**. When the need is only a small extension, a normal class/interface or composition can be simpler; when many types truly need a shared structural concern, introduction is a powerful tool if **supported, clearly declared, and tested on the final artifact**.