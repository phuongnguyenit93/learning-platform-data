# Distinguishing Directly Bound Data from Reflection Lookups in AOP

## 1. Core Question: Where Does Advice Get Its Data?

In **Aspect-Oriented Programming (AOP)**, an **advice** needs data about the intercepted event to decide how to log, validate, measure, modify arguments, or process results. Two approaches to obtaining information are very easily conflated:

1. **Direct binding:** through the **pointcut** and the advice's parameter list, the AOP tool passes selected context values directly into variables with declared types—for example, binding a `String` argument, the `target` object, or a thrown exception.
2. **Metadata or reflection lookup (introspection):** the advice or interceptor holds a join point descriptor, signature, or `Method`/`Class`/`Annotation`, and actively inspects information about the program element—such as method name, parameter types, annotations, declaration site, or class structure.

The two approaches are **not mutually exclusive**. An advice can directly bind argument values while also reading method metadata via reflection. An AOP mechanism may also **use reflection internally to implement binding**; what matters is the **contract between the advice code and its data**, rather than guessing which instructions the tool generated.

Three layers of data must be distinguished:

- **Runtime values:** which object is receiving the call, what the current `String` is, which exception just occurred, which return value was just returned.
- **Join point metadata:** whether the point is `call` or `execution`, the signature described by the AOP system, source location, or provided execution context.
- **Java reflection metadata:** `Method`, `Constructor`, `Field`, `Class`, parameter types, annotations with appropriate retention, access modifiers, and so forth.

A **`Method`** object describes a method declaration; it **does not contain** the argument values of a specific invocation. Conversely, a `String` bound from **`args`** is the parameter value of the **current call**, and does not by itself tell you which annotations the method carries.

## 2. Foundations: Join Point, Pointcut, Advice, Binding

| Component | Role |
|---|---|
| **Join point** | An execution point that the AOP model supports identifying, such as method call, method execution, constructor, or field access. |
| **Pointcut** | Rules for selecting join points by signature, type, location, annotation, runtime context, or combinations thereof. |
| **Advice** | Behavior applied at matching join points, able to run before, after, or around. |
| **Binding** | Passing values associated with a join point into parameters declared on the advice. |
| **Join point descriptor** | Object/API describing the join point, potentially providing signature, `args`, `this`, `target`, or source location. |
| **Reflection** | API for querying or interacting with class/method/field/constructor declarations and runtime metadata. |

In an AOP model with data binding, a pointcut both **selects points** and can **provide references** or **values** to the advice. For example, a selector matches method execution having a **`String orderId`** argument, and then binds the exact **`orderId` of the current execution**.

Model:

~~~text
Caller -> join point matches pointcut
                  |
                  +-- Runtime value: orderId = "A42"
                  |         |
                  |         v
                  |   Direct binding:
                  |   advice(String orderId)
                  |
                  +-- Metadata: signature and declaration site
                            |
                            v
                      Join point descriptor
                            |
                            v
                       Class / Method
                       reflection lookup
~~~

Do not equate "having a join point object" with "using Java reflection". For example, an API like **`getArgs()`** provided by a join point descriptor retrieves **runtime values**; whereas **`Method.getParameterTypes()`** retrieves **declared types**. They answer two different questions.

## 3. How Does Direct Binding Work?

### 3.1. Binding Argument Values

An AOP model with a pointcut designator like **`args(...)`** can let advice receive arguments directly via **formal variable names** and **declared types**.

Illustrative syntax in the style of the AspectJ language, not a standalone Java file for `javac`:

~~~java
before(String orderId, int quantity):
        execution(* example.OrderService.submit(String, int))
        && args(orderId, quantity) {
    System.out.println("orderId=" + orderId + ", quantity=" + quantity);
}
~~~

In this model:

- The pointcut selects the **execution** of the method matching the signature.
- **`args(orderId, quantity)`** binds the two arguments at the join point into the formal parameters.
- The advice body uses named, explicitly typed variables: **`orderId`** is `String`, **`quantity`** is `int`.
- There is no need to call **`getMethod(...)`**, iterate a parameter array, cast manually, or deduce the type of the second argument.

Exact binding syntax, primitive boxing, join point scope, and type compatibility rules must follow the rules of the specific AOP language. This example merely illustrates binding capability in a language that supports it.

### 3.2. Binding the Executing Object and Target

In models with **`this(Type)`** and **`target(Type)`** designators, references to the corresponding objects can be bound:

~~~text
pointcut selected(current, receiver):
    method-call of Service.execute(...)
    AND this(current)
    AND target(receiver)
~~~

This is pseudocode, not a universal syntax across all compilers.

- At a **method call**, the object executing code at the call site and the target object receiving the call can be different.
- At a **method execution** of an instance method, both roles normally refer to the receiver under the AspectJ model.
- In a static context, you must not assume there is a `this`/`target` instance as in an instance method call.

If an advice receives a bound object, it can use that object's public API without reflection. However, binding a reference **does not make an object whose initialization is incomplete safe to use**.

### 3.3. Binding Return Values and Exceptions

Some advice kinds support binding values from the completion phase:

~~~text
after-returning(result):
    examine return value of the selected join point

after-throwing(error):
    examine exception raised by the selected join point
~~~

This is tool-neutral pseudocode. A return value exists only after the join point completes normally; the corresponding `Throwable` exists only on the exception path. **Before advice** cannot pre-bind a future return value as if the target had already run.

This is a major difference from `Method` reflection: **`Method.getReturnType()`** can tell you the declared return type whenever metadata is accessible; it **does not know the return value of a specific invocation**. To obtain the concrete value, you need the join point context at the appropriate moment.

### 3.4. Binding Annotations

Some pointcuts allow binding an **annotation instance** attached to the selected program element, such as an annotation at method execution. Advice can read annotation attributes directly through the bound reference.

However, distinguish between:

- Annotation on the **method declared in an interface**.
- Annotation on the **implementation method**.
- Annotation on an **overriding method**.
- Annotation on the **class** or target object.
- Annotation visible via **`RetentionPolicy.RUNTIME`** when using Java reflection at runtime.

Method annotations in Java **are not automatically inherited through overriding**. An engine may proactively look up declarations on superclasses/interfaces according to its own policy, but you must not assume that is the behavior of Java reflection on the overriding `Method` itself.

## 4. Reflection: Looking Up Declaration Information

**Java reflection** provides classes such as:

- **`Class<?>`:** runtime type, superclass, interfaces, fields, methods, annotations, and other members.
- **`java.lang.reflect.Method`:** name, declaring class, parameter types, return type, modifiers, annotations; can invoke the method via **`invoke`**.
- **`Constructor<?>`:** information about a constructor and the ability to instantiate objects via reflection.
- **`Field`:** information about a field and the ability to read/write subject to access rules.
- **`java.lang.reflect.Parameter`:** formal parameter metadata, including names when suitable metadata is stored.

Example:

~~~java
Method method = SomeService.class.getMethod("process", String.class, int.class);
System.out.println(method.getName());
System.out.println(method.getReturnType());
~~~

This is a Java illustrative snippet; it requires importing **`java.lang.reflect.Method`** and defining `SomeService` with `process` to run. It looks up the **method declaration** by name and **exact parameter `Class` objects**, not the `String`/`int` values of any invocation.

**Reflection alone does not tell you what content the caller passed in a real invocation.** Obtaining invocation values requires code that already holds the argument values, an interceptor API providing them, or the corresponding join point context. A `Method` object does not store a history of invocations.

### 4.1. `getMethod` and `getDeclaredMethod` Differ

- **`getMethod(name, parameterTypes...)`** searches for **public** methods according to API rules, potentially including inherited public methods.
- **`getDeclaredMethod(name, parameterTypes...)`** searches for a method **declared directly in the `Class`** being queried; it does not search inherited methods and does not require the method to be public.
- With overloads, you must pass the exact **`parameterTypes`**, not just the method name.
- With compiler-generated bridge/synthetic methods, some reflection results may require careful method selection handling.

If a subclass does not override a public method of `Base`, **`Child.class.getMethod(...)`** may return a `Method` whose **`getDeclaringClass()`** is `Base`. If `Child` overrides that method, the `Method` declared on `Child` may have different metadata from the `Method` on `Base`.

### 4.2. Finding a Method via Reflection Does Not Mean Permission to Invoke It

Java enforces access-control rules; modules in modern Java systems also enforce **module boundaries**. You may be able to retrieve metadata of a member yet still lack permission to access it arbitrarily. Calling **`setAccessible(true)`** is not guaranteed to succeed across every module; it can encounter **`InaccessibleObjectException`** or access errors.

An advice that only needs metadata of a public API should generally avoid breaking encapsulation with deep reflection. If a feature requires accessing non-public members, review official APIs, module openness, and explicitly managed boundaries.

### 4.3. Reflection Requires Metadata to Exist at Runtime

Annotations meant to be retrieved with **`Method.getAnnotation(...)`** normally need to be retained at runtime via **`RetentionPolicy.RUNTIME`**. Not every annotation appearing in source code is readable by Java reflection.

Source parameter names of a `Method` are not always preserved by default in class files in a way reflection can read as the original names. When parameter names are needed, one relevant factor is compilation options, such as the **`-parameters`** flag. In AOP, there are sometimes binding systems based on formal parameter names or requiring separate metadata; distinguish those from types known via bytecode signatures.

## 5. Comparison Table: Direct Binding vs. Reflection

| Criterion | Direct Binding into Advice | Lookup via Reflection/Metadata |
|---|---|---|
| **Primary data subject** | Values or objects of a running join point | Information about method/class/field/annotation; can combine with runtime args |
| **Access form** | Named and typed formal parameters | `Method`, `Class`, `Annotation`, `Signature`, `Object[]`, and lookup APIs |
| **Distinguishing invocations** | Values are bound per invocation | `Method` metadata is usually reused across invocations; runtime args must be fetched per call |
| **Type safety** | May be checked at AOP-language/compile level, depending on binder | Often requires casts, type checks, and runtime error handling |
| **Best suited for** | When exact values needed are already known | General-purpose logging, metadata inspection, dynamic dispatch across many signatures |
| **Cost** | Can be optimized by weaving | Lookup/annotation traversal/`invoke` have their own overhead; must be measured |
| **Scope of applicability** | Depends on pointcut and compatible formal types | Depends on available metadata objects, access rights, and engine |
| **Flexibility** | Good for fixed, explicit requirements | Good when discovering structure of many different methods |
| **Refactoring impact** | Changing types/signatures may cause compile errors or pointcut mismatches | String method names, lookups, and casts may fail at runtime or return different metadata |
| **Method result** | Can be bound in suitable after-returning/around advice | A `Method` object only knows return type; actual value must come from the invocation |
| **Target exception** | Can be bound in suitable after-throwing advice | `Method.invoke` can wrap exceptions in `InvocationTargetException` |
| **Security** | Does not automatically grant access to every object field | Reflection is constrained by access control and module boundaries |

**Do not conclude that binding is always faster than reflection by some fixed factor.** Different programs have different weaving strategies, dispatch costs, caching, hot paths, and workloads. The safest design distinction is **data model and explicitness of contract**, followed by performance benchmarking.

## 6. Runnable Java 17 Example: Typed Data vs. Metadata via `Method`

The following example simulates two ways of handling a call boundary:

1. **`TypedBoundary`:** the method has a known signature; it directly receives **`String text`**, **`int count`**, and **`target`** via typed Java parameters.
2. **`ReflectiveBoundary`:** uses a **JDK dynamic proxy**; the handler receives **`Method`** and **`Object[] args`**, looks up the implementation method and annotation via reflection, and invokes the target.

This is a **standalone Java program to understand data differences**, not an aspect woven by an AOP compiler. The `TypedBoundary` path resembles direct binding in its **explicit data interface**, though it is a hand-written Java decorator; the proxy path represents runtime introspection.

Create file **`AdviceDataDemo.java`**:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public class AdviceDataDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    @interface Tracked {
        String value();
    }

    interface Formatter {
        String format(String text, int count);
    }

    static final class FormatterImpl implements Formatter {
        @Override
        @Tracked("format-impl")
        public String format(String text, int count) {
            System.out.println("core: format");
            return text.repeat(count);
        }
    }

    static final class TypedBoundary implements Formatter {
        private final Formatter target;

        TypedBoundary(Formatter target) {
            this.target = target;
        }

        @Override
        public String format(String text, int count) {
            System.out.println("bound: text=" + text + ", count=" + count
                    + ", target=" + target.getClass().getSimpleName());
            return target.format(text, count);
        }
    }

    static Formatter reflectiveBoundary(Formatter target) {
        return (Formatter) Proxy.newProxyInstance(
                Formatter.class.getClassLoader(),
                new Class<?>[]{Formatter.class},
                (proxy, method, args) -> {
                    System.out.println("reflect: declaring="
                            + method.getDeclaringClass().getSimpleName()
                            + ", args=" + args.length);

                    Method implementationMethod = target.getClass()
                            .getMethod(method.getName(), method.getParameterTypes());
                    Tracked marker = implementationMethod.getAnnotation(Tracked.class);
                    System.out.println("reflect: marker="
                            + (marker == null ? "none" : marker.value()));

                    try {
                        return method.invoke(target, args);
                    } catch (InvocationTargetException exception) {
                        throw exception.getCause();
                    }
                });
    }

    public static void main(String[] args) {
        Formatter core = new FormatterImpl();
        Formatter typed = new TypedBoundary(core);
        Formatter reflected = reflectiveBoundary(core);

        System.out.println("typed result=" + typed.format("ha", 2));
        System.out.println("reflect result=" + reflected.format("go", 3));
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 AdviceDataDemo.java
java AdviceDataDemo
~~~

**Exact stdout:**

~~~text
bound: text=ha, count=2, target=FormatterImpl
core: format
typed result=haha
reflect: declaring=Formatter, args=2
reflect: marker=format-impl
core: format
reflect result=gogogo
~~~

### 6.1. What Data Is the Typed Branch Receiving?

- Parameter **`text`** is a `String` right in the signature of method **`format`**.
- Parameter **`count`** is an `int`, without needing a cast from **`Object[]`**.
- **`target`** is a `Formatter`-typed reference passed into the `TypedBoundary` constructor.
- After logging, the code calls **`target.format(text, count)`** through the typed interface.

In a real AOP advice, code can achieve similar clarity via bound **`args(text,count)`** and **`target(...)`** pointcuts. However, the example uses a **hand-written decorator** to run with only the JDK, and does not claim to be direct binding generated automatically by a weaver.

### 6.2. Which Objects Does the Reflection Branch See?

The `InvocationHandler` receives **`Method method`**, which is the `Formatter` interface method the proxy is executing. Hence:

~~~text
reflect: declaring=Formatter
~~~

It does not automatically state that the method is declared directly on the implementation, even though the runtime target is `FormatterImpl`. To read the annotation placed on the implementation method, the handler deliberately looks up:

~~~java
Method implementationMethod = target.getClass()
        .getMethod(method.getName(), method.getParameterTypes());
~~~

Then it retrieves the **`Tracked`** annotation with runtime retention. Because the implementation method has **`@Tracked("format-impl")`**, the log prints:

~~~text
reflect: marker=format-impl
~~~

If you only searched for the annotation on the `Method` representing the interface, you might not see an annotation placed **only on the implementation**. This illustrates the difference between a **`Method` at the proxy boundary** and the **`Method` holding business metadata**.

### 6.3. How Does the Reflective Branch Invoke the Target?

The handler uses **`method.invoke(target,args)`** and passes the runtime arguments received by the proxy. If the original method throws an exception, Java reflection wraps it in **`InvocationTargetException`**; the code catches it and rethrows **`getCause()`** to avoid turning a wrapped exception into an unintended new error.

In this example both succeed, so both the typed and reflective branches return the `String` from `core`. They do not prove that every AOP tool uses reflection invocation; bytecode weaving can generate different execution code while still supplying equivalent metadata to advice.

### 6.4. The Two Paths Are Not Equivalent in Coverage

`TypedBoundary` and `ReflectiveBoundary` are assigned to variables **`typed`** and **`reflected`**. If a caller holds a reference to **`core`** and calls it directly, both wrappers are bypassed. A bytecode weaver attaching advice directly to the implementation's execution may observe different paths, depending on weaving scope and join point kinds.

Do not use the fact that an example handler receives `Method` to conclude that AOP is "automatic Java reflection". AOP describes **pointcuts and advice at join points**; reflection is merely one metadata-retrieval or dispatch technique among several possible techniques.

## 7. When Should You Read Information from a Join Point Descriptor?

Some AOP models provide an object describing the join point. Conceptually common APIs include:

~~~text
joinPoint.getKind()           -> join point kind
joinPoint.getSignature()      -> signature description
joinPoint.getArgs()           -> Object[] runtime arguments if supported
joinPoint.getThis()           -> executing object if available
joinPoint.getTarget()         -> target object if available
joinPoint.getSourceLocation() -> source location if metadata is available
~~~

This is an **API-style illustration**, not a standalone Java interface declared in this lesson. Method names in a concrete tool may differ, and metadata may be missing for some join point kinds.

With an API such as AspectJ's **`thisJoinPoint`**, the provided information is not identical to Java reflection:

- **`getArgs()`** returns the **runtime argument values** of the described join point. This is invocation information.
- **`getSignature()`** returns the **join point signature descriptor**, not always a reflection `Method` object.
- A mechanism to obtain a **`Method`** from a signature may work only for the right join point kind and supported signature type.
- **`getThis()`** and **`getTarget()`** represent runtime roles at the join point; they are not queries over all instances of a class.

Only need the method name and argument count for general logging? A descriptor may be sufficient without performing Java reflection to look up the `Method` again. Need to read an annotation on an implementation method? You may need to combine engine-provided metadata with Java reflection or a corresponding annotation-binding API.

### 7.1. Static Information vs. Dynamic Information

| Data | Can Usually Be Separated from Each Invocation? |
|---|---|
| Method name, declared parameter types | Can be stable across multiple runs of the same point |
| Declaring class / join point signature | Usually stable per woven point kind |
| String/number value in an argument | No; changes per invocation |
| Target runtime subtype | May change per invocation |
| Return value | Available only on the appropriate completion path |
| Exception object | Available only when the join point fails |
| Annotation on selected `Method` | Relatively stable metadata by declaration, but the selected method must be accurate |

Many AOP APIs allow obtaining a **static part** of the join point to reuse unchanging information across invocations. This is useful for lightweight tracing or metadata caching. However, you must never cache **runtime `args`** as if they were static metadata.

## 8. Choosing Binding or Reflection Based on Need

### 8.1. Choose Binding When Needed Values Are Already Known

For example, an advice only needs **`orderId`** and **`quantity`** of one specific method or a family of methods with a matching contract.

Advantages:

- Variables have clear names, types, and purposes.
- Fewer `Object[]` accesses, casts, and dynamic lookups inside the advice body.
- Easy to unit test because required data consists of explicit inputs.
- Compilers or AOP compilers can catch certain signature and binding mismatches.

Disadvantages:

- Advice is relatively tightly coupled to a specific signature or pointcut.
- Refactoring that changes parameter lists/orders may require updating pointcuts.
- An advice that must support many disparate signatures becomes difficult to declare with shared formal parameters.

### 8.2. Choose Metadata/Reflection When General-Purpose Discovery Is Needed

For example, a generic logging aspect across hundreds of methods with different signatures wants to record:

- Method name and declaring type.
- Annotations attached to the implementation method.
- Declared parameter types.
- An operation-group identifier based on metadata.
- Information about certain arguments according to policy without knowing the signature beforehand.

Advantages:

- A single general mechanism can apply to many methods with different signatures.
- Fits infrastructure for logging, tracing, metrics, configuration checks, or metadata auditing.
- Enables annotation-driven behavior when a single common formal type cannot be bound across all methods.

Disadvantages:

- May require casts and runtime type error handling.
- String-based lookups easily misidentify overloads, declaring classes, or bridge/synthetic methods.
- Reflection has access-permission and module-boundary issues.
- If using `Method.invoke`, exception wrappers, return types, and primitive boxing must be handled.
- Being too broad easily collects sensitive data beyond the intended scope.

### 8.3. Combining Both When Both Needs Exist

A balanced design:

~~~text
Pointcut selects exact methods carrying @Tracked
     |
     +--> Bind target and key typed arguments
     |
     +--> Read annotation/metadata only when needed
     |
     +--> Advice performs data-restricted logging
~~~

You can leverage annotation binding if the tool supports it to avoid looking up `Method` every time. Conversely, for a truly generic handler without a stable formal signature, receiving `Method` and `Object[]` is a reasonable choice provided the code checks types strictly and truly needs it.

## 9. Risk: Interface `Method` Differs from Implementation `Method`

Suppose we have:

~~~java
interface Operation {
    void execute();
}

class OperationImpl implements Operation {
    @Override
    @Audited
    public void execute() {
        // Business logic
    }
}
~~~

This is **illustrative code**; the `Audited` annotation must be defined to compile. A proxy intercepting through the interface may receive the `Method` of **`Operation`**, while the annotation is attached only to **`OperationImpl.execute()`**. If you call **`method.getAnnotation(Audited.class)`** on the interface `Method`, the result may be `null`.

How to handle this depends on policy:

1. If the interface annotation is the **contract**, look on the interface.
2. If the implementation annotation is the **contract**, look up the corresponding implementation method.
3. If searching both interfaces and superclasses is needed, specify the **precedence order when metadata conflicts**.
4. If a subclass overrides a method, method annotations are not automatically attached to the override; does the policy want to inherit annotations from the superclass?
5. If a method is a compiler-generated bridge, consider how the engine/lookup links the bridge to the implementation.

There is no general rule that "annotations are automatically inherited" when simply calling Java's `Method.getAnnotation`. Manual hierarchy traversal or custom metadata resolvers are **supplementary mechanisms**, not defaults of Java reflection.

## 10. Bridge Methods, Overloads, and Generic Type Erasure

### 10.1. Overloads with the Same Name

~~~java
void save(String value);
void save(String value, int version);
~~~

These are illustrative declarations. **`getMethod("save", String.class)`** selects the first overload, while **`getMethod("save", String.class, int.class)`** selects the second. Logging only the method name and looking up by name is insufficient to distinguish them.

When binding arguments for advice, the pointcut must also know which overload it selects if they have different semantics. A rule logging every method named `save` may match both, yet not all methods share the same formal parameter list for binding.

### 10.2. Generics and Bridges

Java generics use **type erasure** in bytecode. When implementing or overriding a generic method, the compiler may generate a **bridge method** (synthetic) to preserve dispatch and compatibility. Reflection provides APIs such as **`isBridge()`** and **`isSynthetic()`** to identify some of these methods.

A high-level AOP tool may avoid duplicate events in its own way; a low-level bytecode instrumentation tool may see multiple methods where Java source shows only one. When pointcuts and reflection work together, test:

- Does the advice run exactly once for one business operation?
- Which `Method` object is used to look up annotations?
- Is metadata being read from the bridge or the implementation method?
- Are generic signatures interpreted by source type or erased type?

If a reflection lookup returns a `Method` from the wrong declaration, you may read the wrong annotation or check the wrong type. Do not rely on method name and parameter count as a unique key when overloads or bridges exist.

## 11. Nulls, Primitives, and Argument Arrays

Direct binding to **`int count`** differs from reading **`args[1]`** as an `Object` and casting it to `int`:

~~~java
int count = (int) args[1];
~~~

The illustrative Java snippet above works only if the element is a compatible wrapper for unboxing—such as `Integer`—and is not `null`. If `null`, you can hit a `NullPointerException`; wrong type causes `ClassCastException`.

Several points to verify:

- **`Object[]`** in an `InvocationHandler` can be **`null`** if the method takes no arguments; never assume **`args.length`** is always valid.
- For methods with primitive parameters, reflection/proxies use boxed values according to API rules.
- With varargs, the last parameter may be an array in runtime representation, not automatically multiple separate slots.
- Object values in the array may be subtypes of the declared type.
- If the array is only for observation, modifying an array element does not automatically mean the tool changes the argument forwarded to the target; argument replacement capability depends on the `proceed`/`invoke` API.

Typed binding reduces manual casting, yet **does not replace null checks and domain invariants**. A bound `String` can still be `null` if the method contract allows it.

## 12. Performance: Avoid Absolute Assumptions

Common advice claims "binding is always fast, reflection is always slow." This oversimplifies:

- **Direct binding** may be woven into short access paths to arguments/objects.
- **Join point introspection** may allocate an `Object[]` or descriptor object, though some data may be optimized or reused.
- **Reflection lookup** can be costly if repeatedly searching for `Method`/annotations, yet cached lookups can reduce overhead.
- **`Method.invoke`** has different costs and semantics from direct calls; the JVM and runtime versions optimize it to varying degrees.
- **Advice performing network I/O or synchronous logging** can completely dominate any difference between binding and reflection.

Design guidelines:

1. When only a few known arguments are needed, prefer **typed binding** if the engine supports it.
2. When only the method name is needed, use existing **join point metadata** instead of looking up the `Method` again by name if the info suffices.
3. Use Java reflection only when you need metadata or invocation capabilities not supplied by binding or descriptors.
4. If metadata is immutable per method, consider a lifecycle-appropriate cache. Never cache an argument value from a previous invocation and reuse it in a subsequent call.
5. Benchmark on realistic workloads and weaving/proxy configurations; inspect allocation, lock contention, GC, I/O, and p95/p99 latency.

Do not cache `Method`/metadata in an unbounded static map in a system where class loaders are dynamically created and destroyed without evaluating the risk of retaining references that prevent loaders from being reclaimed.

## 13. Security and Metadata Access Permissions

Reflection can expose many internal details of a class. Binding can also give advice references to sensitive objects and arguments. Neither mechanism grants license to collect all data.

Risks:

- Logging **`toString()`** of an object can leak tokens, passwords, keys, or personal data.
- Using reflection to read all fields can exceed auditing purposes.
- Attempting to access non-public members can be blocked by Java encapsulation rules and the module system.
- Annotations containing configuration may themselves be sensitive information needing protection.
- Advice retaining targets in long-lived collections can create memory leaks and hold sensitive data beyond its intended lifetime.

Good practice is **data minimization**: bind or look up only the exact values required by policy, redact sensitive fields, specify where and how long data is retained, and test on both success and error paths.

## 14. Type Conditions and Binding Timing

### 14.1. Type Patterns Are Not Runtime Object Checks

An expression selecting **execution** by signature may match based on declared type; whereas a condition like **`target(Type)`** in a supporting model may depend on the **runtime receiver**. The two conditions are not always equivalent when inheritance and overriding exist.

Example:

~~~java
Formatter service = new FormatterImpl();
service.format("x", 2);
~~~

The static type of the variable is `Formatter`; the runtime target is `FormatterImpl`. An advice binding the target object may use the `Formatter` interface or a broader type; a reflection snippet finding the implementation method via `target.getClass()` may return metadata belonging to `FormatterImpl`. However, at a call join point, the signature described by the engine may reflect the caller/interface view.

Do not guess the declaring class solely from runtime `getClass()`, or vice versa. Identify the **join point kind** and the **metadata object** supplied by the engine.

### 14.2. Binding Occurs per Invocation

Values bound from `args`/`this`/`target` correspond to a **specific execution occurrence**. If the same method is called twice with different arguments, binding receives different values.

Conversely, a `Method` reflection object can be used across many calls to the same method with different arguments. It does not contain "the previous argument" or "the last result." Trying to use `Method` metadata to infer runtime values is a broken mental model.

### 14.3. Target Does Not Exist at Every Join Point Kind

Static method execution, static initialization, and specialized points may have no receiver instance. An advice binding `target` for such join points may fail to match or be invalid depending on the language.

Similarly, constructor or initialization join points may have an object under construction whose state is incomplete; using reflection to read all fields at that moment is especially dangerous. Always evaluate the existence of `this`/`target` and invariants before dereferencing.

## 15. Exceptions: Binding the Original Error vs. `InvocationTargetException`

Suppose the target throws **`IllegalArgumentException`**. If using an **after-throwing advice** and the engine supports **`throwing(exception)`** binding, the advice can receive the `Throwable` reported by the join point per engine semantics.

If using Java's `Method.invoke`:

~~~java
try {
    return method.invoke(target, args);
} catch (java.lang.reflect.InvocationTargetException exception) {
    throw exception.getCause();
}
~~~

This illustrative snippet belongs inside a method body with a compatible return type, not a standalone program. Reflection wraps errors thrown by the target in `InvocationTargetException`; without unwrapping the cause, the exception seen by the interceptor/caller can differ from the original business error.

The two mechanisms have different **exception boundaries**. Do not compare solely by `Throwable` name without determining whether the exception came from the advice, target, reflection invocation, or proxy wrapping.

With JDK dynamic proxies, if a handler throws a checked exception incompatible with the exception types declared on the interface method, the caller may receive a wrapper such as **`UndeclaredThrowableException`**. Testing the exception contract is just as important as testing return values.

## 16. Annotation Binding vs. Reflection: Choosing the Right Source of Truth

Suppose there is an observation policy using annotations:

~~~text
@Tracked(level = "INFO")
public void execute()
~~~

This is only a metadata example and does not define a complete Java program.

You have two perspectives:

**Approach A — Bind annotation directly from the pointcut:** if the engine has suitable designators and bindings, use the annotation attached to the **selected join point**. Prefer this approach when the engine's annotation semantics match the desired policy exactly.

**Approach B — Find annotations via Java reflection:** obtain the appropriate `Method` and call `getAnnotation` or related APIs. You must answer whether that `Method` belongs to an interface, implementation, superclass, or bridge. If multi-level lookup is required, proactively design a resolver with clear precedence.

Do not mix the two approaches without verifying equivalence. An engine might define annotation pointcuts by execution declaration, while reflection code reads the interface `Method`; differing results are predictable, not necessarily a bug in either side.

When policy requires reading annotations on implementations, test at least these cases:

| Case | What to Verify |
|---|---|
| Annotation only on interface | Does reflection on implementation `Method` see it? |
| Annotation only on implementation | Which kind of `Method` does the proxy handler receive? |
| Subclass overrides without repeating annotation | Should policy apply metadata from base? |
| Subclass inherits method without overriding | Who is `getDeclaringClass()`? |
| Bridge method from generics | Which `Method` actually carries the annotation? |
| Annotation with `SOURCE`/`CLASS` retention | Can Java runtime reflection read it? |

## 17. Interaction with Around Advice

Around advice may need both **argument values** and the **return value**. In an engine supporting argument replacement on `proceed`:

~~~text
around join point:
    boundInput = arguments at this invocation
    revisedInput = normalize(boundInput)
    raw = proceed(revisedInput)
    return transformResult(raw)
~~~

This is pseudocode. If the `proceed` API requires passing new arguments, merely reassigning a local variable in the advice does not change the target's input. If code mutates an object passed by reference, the target may see side effects, yet that still differs from "replacing the argument reference".

A reflection-based interceptor can perform something similar via `Method.invoke(target, newArgs)`, as the Java example in Section 6 uses `method.invoke(target,args)`. However, the meaning of **`proceed`** at a woven join point is not always identical to **`Method.invoke`**, especially when multiple advice surround it with precedence ordering.

With plain before advice, there is no target return value yet to bind; with after-returning, there is a return value without permission to replay the target; with around, proceeding and replacing output depend on the specific contract.

## 18. Common Mistakes

**Mistake 1 — Thinking a `Method` object holds invocation values.** `Method` describes the declaration; runtime arguments must be obtained from the join point/interceptor handling the call.

**Mistake 2 — Thinking all introspection is Java reflection.** A join point descriptor can provide signature and `args`; `Method` reflection is not needed for every question.

**Mistake 3 — Overusing `Object[]` when formal binding suffices.** Manual casts, indexing, and lookups make advice harder to read and brittle when signatures change.

**Mistake 4 — Assuming typed binding automatically modifies target parameters.** Binding gives the advice values; changing forwarded arguments requires an appropriate API and contract.

**Mistake 5 — Using an interface `Method` to search for annotations attached only to the implementation.** You may get `null` even though the implementation is annotated.

**Mistake 6 — Assuming method annotations automatically propagate to overrides.** Java does not apply `@Inherited` to method overriding that way; you must define a hierarchy lookup policy if needed.

**Mistake 7 — Looking up `Method` solely by name.** Overloads, primitive types, arrays, bridges, and generics can make the lookup wrong.

**Mistake 8 — Failing to unwrap `InvocationTargetException`.** Callers receive the wrapper instead of the original error, breaking exception handling.

**Mistake 9 — Using deep reflection indiscriminately.** JPMS/access control can block it, while exceeding security requirements.

**Mistake 10 — Caching an invocation's `Object[] args`.** Runtime values change per call; accidental caching can leak request data or report wrong info.

**Mistake 11 — Thinking `getArgs()` provides source parameter names.** It provides values; source names depend on metadata, compiler flags, and engine support.

**Mistake 12 — Benchmarking while ignoring I/O.** Comparing only lookup cost when real advice performs network/log operations can lead to meaningless performance conclusions.

**Mistake 13 — Thinking a dynamic proxy covers every method.** Callers hitting the target directly, self-invocations, or static/private/constructor points may bypass the interceptor; capabilities differ with bytecode weaving.

## 19. Selection and Verification Workflow

### Step 1 — Classify the Data Needed

Write down the fields actually required:

- **Value of a specific argument:** prefer direct binding if the signature is known.
- **Target or `this` object:** use engine-supported binding or context.
- **Method name / signature:** try metadata from the join point descriptor.
- **Annotation on implementation:** check if the engine has suitable binding; otherwise use reflection with a well-defined resolver.
- **Return value / `Throwable`:** use the appropriate advice kind; do not inspect `Method` for invocation values.

### Step 2 — Identify the Join Point Kind

`call` and `execution` can provide signatures from different perspectives. With polymorphism, the call site holds the static type while execution selects the real implementation; proxy reflection may receive the interface `Method`. This is the premise for picking the right declaring class.

### Step 3 — Check Types and Nulls

With direct binding, verify formal type compatibility; with `Object[]` and reflection, check array null/length, indices, primitive wrappers, varargs, and nullable references.

### Step 4 — Verify Metadata Sources

Declared on interface or implementation? Annotation retention? Superclass or override? Bridge method? Are module access permissions sufficient?

### Step 5 — Verify Application Mechanism

Is the target code within weaving scope? Do callers go through the proxy? Is an `execution` pointcut supported by the engine? Binding only exists if the join point is actually selected.

### Step 6 — Test Success and Failure Paths

Test valid-type inputs, invalid-type inputs (if the API permits), `null`, zero-argument methods, overloads, target throws, missing annotations, unresolvable `Method`, and access errors.

### Step 7 — Verify Non-Functional Properties

Measure allocations, lookup cost, advice activation counts, memory retention, data-leak potential, and concurrency impact. Optimize after knowing real workload behavior.

## 20. Short Test Matrix

| Case | Expected Verification |
|---|---|
| Advice binds `String` and `int` | Receives exact values per invocation, no index skew |
| Method with 0 parameters in proxy | Handler does not dereference null `Object[]` |
| Overloaded methods with same name | Lookup selects exact parameter `Class[]` |
| Annotation only on implementation | Resolver reads exact `Method` carrying annotation |
| Overridden method | Does not assume method annotations are inherited |
| Inherited method | Declaring class may be superclass |
| Generics creating bridge | No duplicate events or wrong annotation reads |
| Target throws | Original error observed and propagated properly |
| Primitive argument/result | Valid boxing/unboxing |
| Call bypassing proxy | Proxy handler not expected to run |
| Static call or constructor | Does not bind `this`/`target` when unsupported by model |
| Concurrent invocations | Does not cross-contaminate cached `args`/results across threads |
| Hot path with reflection | Measured with appropriate benchmarks and workload |
| Sensitive data | Logs only approved fields |

## 21. Self-Check Questions

**Question 1.** An advice already binds `String orderId` from `args`. Do you need `Method.getParameterTypes` to know the content of `String orderId`?

**Answer:** No. The value is directly bound; parameter types only describe the declared types.

**Question 2.** `Method.getReturnType` returns `int`. Does it know that the previous call returned 42?

**Answer:** No. Return type is static metadata; the invocation's value is dynamic data that must be captured at the return boundary.

**Question 3.** A JDK proxy handler receives the `Method` of the `Formatter` interface while the annotation is only on `FormatterImpl.format`. Why might the handler miss the annotation if it reads `Method` directly?

**Answer:** Because those are two distinct method declarations; annotations on the implementation do not automatically appear on the interface `Method`.

**Question 4.** If you only need the method name and kind for tracing, must you use Java reflection?

**Answer:** No. Join point descriptors in some AOP models already provide the required information.

**Question 5.** Can you use `Object[] args` from call A as the information for call B on the same `Method` object?

**Answer:** No. `args` belong to each invocation, can vary per call, and must be handled/stored safely.

**Question 6.** Does direct binding guarantee the target always receives a new parameter if the advice reassigns the bound variable?

**Answer:** No. Binding shows the value to the advice; changing arguments upon proceeding requires a corresponding mechanism and may not be supported.

**Question 7.** Can a reflection method be found yet fail to invoke?

**Answer:** Yes. Access control, module boundaries, incompatible target/arguments, or errors inside the target can all cause invocation failure.

**Question 8.** An advice only needs the annotation of the selected join point. Should annotation binding be preferred?

**Answer:** Yes, if the engine supports it and the annotation pointcut semantics match the policy. If lookup across interface, implementation, or override hierarchies differs from the engine, an explicit resolver is needed.

## 22. Data Model Summary

~~~text
                  EXECUTION JOIN POINT
                          │
            ┌─────────────┴──────────────┐
            │                            │
            ▼                            ▼
      RUNTIME DATA                POINT METADATA
    args / this / target           signature / kind / class
    return / exception            annotation / declaring method
            │                            │
            ▼                            ▼
     DIRECT BINDING                INTROSPECTION API
     formal parameters             join point descriptor
     with declared types           or Java reflection
            │                            │
            └─────────────┬──────────────┘
                          │
                          ▼
                       ADVICE
                          │
                          ▼
             CONTROLLED CROSS-CUTTING BEHAVIOR
~~~

**Takeaways:**

1. Direct binding uses the **actual values of the current join point execution** via formal parameters supported by pointcut/advice; prefer it when you know exactly which data is needed.
2. Reflection explores **program structure and metadata**, and can invoke methods, but does not automatically know argument/return values of an execution without invocation context.
3. A join point descriptor API sits **between the two concepts**: it can provide both metadata and invocation data, and is not synonymous with Java reflection.
4. Selecting the right declaring `Method`, join point kind, exception ordering, access permissions, and weaving/proxy scope matters far more than declaring one tool "absolutely better."

## Reference Materials

- [AspectJ Programming Guide](https://eclipse.dev/aspectj/doc/latest/progguide/progguide.html): pointcuts, advice binding, `this`/`target`/`args`, annotation pointcuts, and join point context in a concrete AOP language.
- [Java SE 17 — java.lang.reflect.Method](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/Method.html): method introspection, `getParameterTypes`, `getAnnotation`, `invoke`, and exception wrappers.
- [Java SE 17 — java.lang.reflect.InvocationHandler](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/InvocationHandler.html): `Method` and `Object[] args` passed into a JDK dynamic proxy handler.
- [Java Language Specification, Java SE 17 — Annotations](https://docs.oracle.com/en/java/specs/jls/se17/html/jls-9.html): annotation metadata, retention, and inheritance limits under Java semantics.
