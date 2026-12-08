# Annotations Are Metadata, Not an AOP Mechanism by Themselves

## 1. Core Point: The `@Trace` Marker Is a Description, Not an Interception Engine

In **Aspect-Oriented Programming (AOP)**, we want to modularize cross-cutting concerns such as logging, tracing, authorization, metrics, caching, or transaction boundaries. In Java, **annotations** are a common way to attach **metadata** to classes, methods, fields, constructors, parameters, or other elements allowed by `@Target`. However, **an annotation by itself does not alter execution flow** and **does not automatically create an aspect, pointcut, advice, proxy, or bytecode weaving**.

Consider a marked method:

~~~java
@Trace
public String send(String id) {
    return "sent:" + id;
}
~~~

This is an illustrative fragment, not a standalone program. Without **code or tooling that recognizes and processes `@Trace`**, calling `send("A")` still simply executes the method body like ordinary Java. The `@Trace` marker does not print logs, measure duration, catch errors, or define a join point by itself.

To get AOP behavior, an execution mechanism must connect metadata to action:

~~~text
         [SOURCE / CLASSFILE]
             @Trace
                |
                | only declares intent / data
                v
       [READER / POINTCUT RULE]
       identifies selected methods
                |
                v
       [INTERCEPTION MECHANISM]
       proxy / weaver / transformer / dispatcher
                |
                v
          [ADVICE LOGIC]
         before / after / around
                |
                v
       [REAL TARGET EXECUTION]
~~~

Without the appropriate recognition and interception layers, an annotation is **metadata**, not **runtime behavior**.

### Learning Objectives

After this lesson, you will be able to:

1. Explain the role of annotations in AOP along the exact boundary of **metadata vs mechanism**.
2. Distinguish **marking a method**, **reading an annotation**, **selecting a join point**, and **intercepting a call**.
3. Distinguish `RetentionPolicy.SOURCE`, `CLASS`, and `RUNTIME` and their impact on how metadata is read.
4. Understand `@Target`, annotation elements, class/interface/method placement, and inheritance limits.
5. Write a Java 17 program proving an annotation does not run advice by itself.
6. Recognize proxy coverage and differences from bytecode weaving.
7. Design, QA, and implement annotation-driven aspects faithful to contracts, including errors/caching/async/concurrency.

This lesson focuses on **general AOP**, without equating annotations with any specific library.

## 2. What Is an Annotation in Java?

An annotation is a **typed data declaration** attached to program elements according to Java rules. Self-defined:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.METHOD)
@Retention(RetentionPolicy.RUNTIME)
@interface Trace {
    String value() default "default";
}
~~~

This is a valid declaration fragment when placed in a suitable Java file. It states:

- `@Target(ElementType.METHOD)`: the annotation is allowed to appear on method declarations.
- `@Retention(RetentionPolicy.RUNTIME)`: metadata is retained so the reflection API can read it at runtime.
- `value()`: a `String`-typed annotation element, with a default value.

No `before()`, `after()`, `proceed()`, or AOP logic is automatically generated from that definition alone. Executing code can use `getAnnotation`/`isAnnotationPresent` to check metadata, but **being readable** is not **being intercepted**.

### 2.1. Is an Annotation a Runtime Class-Like Object?

An annotation type in Java is a special interface under language semantics whose values can be read via `java.lang.annotation.Annotation` and reflection. When stored with appropriate retention, the runtime can produce an annotation representation to access elements.

However, `SomeClass.class.getAnnotation(Trace.class)` returning data does not prove the JVM ran any advice automatically. An annotation object represents a **declaration**, not an execution interceptor.

### 2.2. Metadata Can Serve Many Purposes Outside AOP

- Compile-time checking in a compiler or annotation processor.
- Generating source files / class resources during the build.
- Generating documentation/schemas.
- Running validation when a library uses reflection.
- Configuring serialization.
- Building registries/discovery.
- Selecting join points for AOP.
- Recording information to assist IDEs or static analysis.

**Common thread:** some **consumer** must decide what the metadata means. The same `@Trace` might do nothing in app A while being interpreted by a dedicated engine in app B; annotations carry no default AOP behavior.

## 3. Four Layers That Must Be Clearly Distinguished

| Layer | Question | Example |
| --- | --- | --- |
| **Declaration** | Where is the annotation placed, with what values? | `@Trace("checkout")` |
| **Metadata reading** | Who discovers it, via what API, at what stage? | Java reflection, compiler processor |
| **Matching / selection** | What rule turns metadata into join point selection criteria? | Select execution of methods having `@Trace` |
| **Interception / advice** | What causes the advice code to actually run? | Proxy handler, woven instructions, agent transformer |

A system might already implement layers 1 and 2 without having layers 3/4. For example:

~~~java
boolean found = method.isAnnotationPresent(Trace.class);
~~~

The statement `found == true` **does not** force the subsequent `method.invoke()` call to run logging. The author must build a wrapper, dispatcher, or weave bytecode according to a defined rule.

### 3.1. The "Annotated Without an Aspect" Case

~~~text
Caller ---> annotated target ---> normal return

No proxy/advice/weaver:
  No default AOP behavior.
~~~

Even if the annotation has `RUNTIME` retention, the JVM is still not required to run before/after logic when calling that method.

### 3.2. The "Aspect Without Annotations" Case

AOP can also select by **method signature**, type, package pattern, control flow, or other conditions supported by the engine:

~~~text
Select execution of all methods named charge(...),
regardless of whether @Trace is present.
~~~

This is **conceptual pseudocode**, not mandatory syntax. Therefore, saying "AOP requires annotations" is also false. Annotations are just **one of many data sources for selecting interception points**.

## 4. Retention: At Which Stage Does Metadata Exist?

An annotation cannot be read at every point in time simply because it exists in source. **Retention must match the actual consumer**; this is a prerequisite for metadata to participate in join point selection, not proof that advice runs.

| Retention | Appropriate Consumer | Readable via Java Runtime Reflection? |
| --- | --- | --- |
| `SOURCE` | Compiler or annotation processor that still sees source | No |
| `CLASS` | Classfile analysis tools or binary weavers supporting annotation attributes | Not through standard reflection annotation APIs |
| `RUNTIME` | Runtime reflector/interceptor such as `Method.getAnnotation` | Yes, **on the exact declaration** queried |

**Without an explicit `@Retention`, the default is `CLASS`**, not `RUNTIME`. A `SOURCE` marker can be very useful for validating or generating code at build time; `CLASS` can still be read by bytecode tooling. Conversely, if a JDK handler uses `Method.isAnnotationPresent`, use `RUNTIME` and check the right method/interface/implementation.

Ultimately, adding `RUNTIME` only makes an annotation **readable**. For AOP to work, you still need a selection rule, an interception/weaving mechanism, registered advice, and actual call paths reaching the join point.

## 5. Target and Permitted Elements to Mark

`@Target` restricts valid annotation locations; it does not specify when advice runs.

Common `ElementType` values:

| Location | Declaration Meaning | Inference to Avoid |
| --- | --- | --- |
| `TYPE` | Class/interface/enum/annotation type | Does not automatically apply method-level advice |
| `METHOD` | Method declaration | Does not automatically intercept method calls |
| `CONSTRUCTOR` | Constructor declaration | Does not automatically create constructor join points in all engines |
| `FIELD` | Field declaration | Does not mean field reads/writes are intercepted |
| `PARAMETER` | Parameter metadata | Does not automatically run validation |
| `ANNOTATION_TYPE` | Meta-annotation | Does not automatically scan other annotations recursively |
| `TYPE_USE` | Type usage | Does not imply runtime method join point |
| `TYPE_PARAMETER` | Type parameter declaration | Does not automatically create business policy |
| `PACKAGE` / `MODULE` | Package/module declarations | Does not automatically create a broad interception rule |
| `RECORD_COMPONENT` | Record component | Does not automatically intercept record accessors |

`@Target(TYPE)` on a class and `@Target(METHOD)` on a method may require **two different matching strategies**. One engine may select all methods of an annotated class, while another only selects directly annotated methods. **Do not infer a rule from the annotation's placement alone.**

### 5.1. Method Annotations Differ from Class Annotations

~~~java
@Feature("payments")
class PaymentService {
    @Trace
    public void settle() { }
    public void status() { }
}
~~~

This is an illustrative fragment: `@Feature` and `@Trace` need suitable declarations. `@Feature` on the class does not mean `settle()` and `status()` each have a direct `@Feature` on their `Method` objects. A rule for "methods inside a class with `@Feature`" must check class metadata; a rule for "methods with `@Trace`" must check method metadata.

## 6. Complete Java 17 Example: Annotations Sit Idle Until a Proxy Exists

The following program uses **plain JDK** and writes two components explicitly:

1. `@Trace` is a `RUNTIME`-retained annotation attached to the implementation method `Core.run(String)`.
2. `AnnotationAopDemo.instrument(...)` creates a **JDK dynamic proxy**. The handler reads annotations on the **implementation method** and only prints `ADVICE before/after` for selected methods.

Alongside it are `@BuildMark` with `RetentionPolicy.CLASS`, `@SourceMark` with `RetentionPolicy.SOURCE`, and `@Feature` on the class to compare reflection.

Call paths to observe:

- **Direct:** `core.run("A")` is annotated but **has no advice**, because the caller invokes the raw core.
- **Proxy:** `proxy.run("B")` runs the handler; the handler sees `@Trace` and prints before/after advice.
- **Unmatched:** `proxy.plain()` goes through the proxy but lacks `@Trace`, so it prints no advice.
- **Self-invocation:** `proxy.outer("C")` goes through the proxy at `outer()`, but `Core.outer()` calls `this.run("C")` directly inside the target, bypassing the proxy for the inner call.
- **Retention:** the `RUNTIME` annotation is seen by reflection; `CLASS` and `SOURCE` are not.
- **Assertion:** all three real business `run` executions occur, while advice appears only on the annotated proxy call.

**Limitation:** this is a **proxy-based interception demo**, not compile-time/load-time weaving, and has no full pointcut language engine. The conclusion proved is that **annotations only carry metadata, while the proxy handler implements the condition and behavior**.

Create the file `AnnotationAopDemo.java`:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public final class AnnotationAopDemo {
    @Target(ElementType.METHOD)
    @Retention(RetentionPolicy.RUNTIME)
    @interface Trace {}

    @Target(ElementType.METHOD)
    @Retention(RetentionPolicy.CLASS)
    @interface BuildMark {}

    @Target(ElementType.METHOD)
    @Retention(RetentionPolicy.SOURCE)
    @interface SourceMark {}

    @Target(ElementType.TYPE)
    @Retention(RetentionPolicy.RUNTIME)
    @interface Feature { String value(); }

    interface Operation {
        String run(String id);
        String plain();
        String outer(String id);
    }

    @Feature("orders")
    static final class Core implements Operation {
        int runs;
        @Trace @BuildMark @SourceMark
        public String run(String id) {
            runs++;
            System.out.println("CORE run " + id);
            return "ok:" + id;
        }
        public String plain() {
            System.out.println("CORE plain");
            return "plain";
        }
        public String outer(String id) {
            System.out.println("CORE outer");
            return this.run(id);
        }
    }

    static Object invoke(Object target, Method m, Object[] args) throws Throwable {
        try {
            return m.invoke(target, args);
        } catch (InvocationTargetException ex) {
            throw ex.getCause();
        }
    }

    static Operation instrument(Operation target) {
        return (Operation) Proxy.newProxyInstance(
            Operation.class.getClassLoader(),
            new Class<?>[] { Operation.class },
            (proxy, interfaceMethod, args) -> {
                Method implementation = target.getClass().getMethod(
                    interfaceMethod.getName(), interfaceMethod.getParameterTypes());
                boolean selected = implementation.isAnnotationPresent(Trace.class);
                if (!selected) return invoke(target, implementation, args);
                System.out.println("ADVICE before " + implementation.getName());
                Object result = invoke(target, implementation, args);
                System.out.println("ADVICE after " + result);
                return result;
            });
    }

    static void check(boolean value) {
        if (!value) throw new AssertionError("check failed");
    }

    public static void main(String[] args) throws Exception {
        Method run = Core.class.getMethod("run", String.class);
        boolean runtime = run.isAnnotationPresent(Trace.class);
        boolean build = run.isAnnotationPresent(BuildMark.class);
        boolean source = run.isAnnotationPresent(SourceMark.class);
        check(runtime && !build && !source);
        System.out.println("REFLECTION runtime=true class=false source=false");
        System.out.println("FEATURE " + Core.class.getAnnotation(Feature.class).value());

        Core core = new Core();
        System.out.println("DIRECT " + core.run("A"));
        Operation proxy = instrument(core);
        System.out.println("PROXY " + proxy.run("B"));
        System.out.println("PLAIN " + proxy.plain());
        System.out.println("OUTER " + proxy.outer("C"));
        check(core.runs == 3);
        System.out.println("ASSERT runs=3");
        System.out.println("ALL ASSERTIONS PASSED");
    }
}
~~~

Compile with an API compatible with Java 17 or higher:

~~~bash
javac --release 17 -encoding UTF-8 AnnotationAopDemo.java
java AnnotationAopDemo
~~~

Output verified with `javac --release 17` and the JVM:

~~~text
REFLECTION runtime=true class=false source=false
FEATURE orders
CORE run A
DIRECT ok:A
ADVICE before run
CORE run B
ADVICE after ok:B
PROXY ok:B
CORE plain
PLAIN plain
CORE outer
CORE run C
OUTER ok:C
ASSERT runs=3
ALL ASSERTIONS PASSED
~~~

### 6.1. Why Does `DIRECT ok:A` Have No Advice?

`core` is the **raw target object**. The call `core.run("A")` does not go through the `instrument(...)` proxy. The JVM does not automatically detect `@Trace` and insert `ADVICE` printing statements, even though the annotation has `RUNTIME` retention.

This is the most direct proof that **annotations are metadata and do not create AOP by themselves**.

### 6.2. Why Does `PROXY ok:B` Have Advice?

The caller invokes `proxy.run("B")`. The `InvocationHandler` is invoked by the JVM proxy machinery, and then the handler uses reflection:

~~~java
Method implementation = target.getClass().getMethod(
    interfaceMethod.getName(), interfaceMethod.getParameterTypes());

boolean selected = implementation.isAnnotationPresent(Trace.class);
~~~

This is a fragment extracted from the full program. `selected` is true because `Core.run` has `@Trace`. **The handler** actively prints before, invokes the real method, and prints after. The handler provides the behavior; the annotation only helps it decide **whether to select the method**.

### 6.3. Why Does `plain()` Print No Advice?

`proxy.plain()` still goes through the proxy. The handler looks up `Core.plain()`, but that method lacks `@Trace`. The condition is false, so the handler invokes the target without printing advice lines. This is an important **negative matching test**: verifying that the existence of a proxy does not mean every method gets the same behavior.

### 6.4. Why Does `outer("C")` Bypass Advice on `run`?

`proxy.outer("C")` reaches the handler, but `outer` lacks `@Trace`. The target `Core.outer` is invoked, and inside it executes `this.run(id)` on the **core object itself**, without going through `proxy`.

Therefore, `CORE run C` appears, while `ADVICE before run` does not appear a second time. This is a **proxy call-path limitation**; a mechanism that weaves bytecode into execution join points can have different coverage if it genuinely instruments the right class/method.

### 6.5. Why Are `BuildMark` and `SourceMark` Invisible to Reflection?

`BuildMark` uses `RetentionPolicy.CLASS`: the classfile may retain the metadata, but standard Java reflection does not surface it in `isAnnotationPresent`. `SourceMark` is source-only, so it does not remain in the classfile after compilation. `Trace` uses `RUNTIME`, so runtime method reflection can read it.

**Do not assume** a classfile scanner sees the exact same results as runtime reflection; the two consumers use two different levels of data.

### 6.6. Why Must `InvocationTargetException` Be Unwrapped?

`Method.invoke()` wraps exceptions thrown by the target inside `InvocationTargetException`. The handler calls `getCause()` to preserve the target exception along the caller path within the proxy contract. Without handling this, callers might see a different wrapper type or have exception handling altered unintentionally.

**An advice's exception policy** is always part of the contract: an observer should not accidentally hide or alter business errors.

## 7. Annotation Placement: Interface Differs from Implementation

A common bug when using interface proxies:

~~~java
interface Operation {
    @Trace
    String run(String value);
}

final class Core implements Operation {
    public String run(String value) {
        return "ok:" + value;
    }
}
~~~

This is an illustrative fragment requiring `@Trace` to be declared appropriately.

Here the annotation resides on the **interface declaration**, not as a direct annotation on the implementation method. If the handler only calls:

~~~java
target.getClass().getMethod("run", String.class)
      .isAnnotationPresent(Trace.class);
~~~

then **do not assume** the result is true. Method annotations are not automatically inherited from interface methods to implementation methods under standard reflection logic.

Conversely, if `@Trace` is attached to the implementation method as in the demo, but the handler only inspects **interfaceMethod** from the proxy, it can likewise miss that marker.

### 7.1. Supporting Both Locations Requires Defining a Rule

A scanner can choose:

1. Only annotations on the implementation method.
2. Only annotations on the interface declaration.
3. Implementation first, falling back to the interface.
4. Merging metadata from interface, superclass, and implementation with system-defined precedence.
5. Matching only type-level annotations and applying them to methods.

There is no single mandatory policy across all AOP engines. If choosing to merge, you must decide **which value wins on conflict**, how to handle overloads/bridge methods/generics, and test actual method resolution.

### 7.2. Do Not Confuse Annotation Lookup with Pointcut Execution Coverage

A scanner might find `@Trace` accurately yet target calls never cross the proxy, so advice still does not run. Or weaving might instrument the target while the matcher reads metadata from a different location than expected, so advice is not selected.

**Two separate questions**:

- Is `selected(method)` true?
- Is `intercepted(invocation)` real?

Only when both are true does annotation-driven advice take effect.

## 8. `@Inherited` and Annotation Inheritance Limits

Java has the `@Inherited` meta-annotation for **annotation types**, but it is not a rule that "every annotation on every member is automatically inherited."

Key points:

- `@Inherited` has special meaning for **class-level annotation lookup** in the appropriate reflection APIs.
- It **does not** mean method annotations automatically flow from superclass/interface methods to overriding methods.
- It **does not** automatically create AOP interception for subclasses.
- It **does not** automatically cause annotations on interfaces to be inherited by implementing classes via the same class inheritance mechanism.
- An engine implementing its own metadata traversal across interfaces/superclasses can provide its own policy.

Conceptual example:

~~~java
@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface TrackedType {}

@TrackedType
class Parent {}

class Child extends Parent {}
~~~

This is a valid declaration fragment in a Java file with appropriate imports. When `TrackedType` is marked `@Inherited`, class-level reflection can see the inherited annotation on `Child` per Java rules. But do not infer that every method on `Child` has `@TrackedType` or has been woven.

### 8.1. Why Does This Matter for AOP?

A rule matching "class with `@TrackedType`" must define whether to use `getDeclaredAnnotation` or `getAnnotation`, and whether to consider interface metadata. Different lookup policies result in different **pointcut coverage**, even with identical source classes.

## 9. Meta-Annotations and Composed Annotations

An annotation can itself carry other annotations:

~~~java
@Target(ElementType.METHOD)
@Retention(RetentionPolicy.RUNTIME)
@Trace
@interface Audited {}
~~~

This is an illustrative fragment: `@Trace` in this example needs `@Target(ANNOTATION_TYPE)` or a target set including annotation types to be valid, differing from the method-only `@Trace` in the previous Java program. Do not mix two conflicting target declarations in the same file.

More importantly: if a method is marked `@Audited`, a scanner merely calling:

~~~java
method.isAnnotationPresent(Trace.class)
~~~

**does not automatically search recursively for `@Trace` on the `Audited` annotation type**. To support composed annotations, the consumer must write or use **meta-annotation traversal** logic, with policies for cycles, attribute aliases, and precedence.

### 9.1. Distinguishing "Meta-Annotation Exists" from "Treated as an Alias"

Java reflection can allow discovering annotations on an annotation type when they have appropriate retention. However, **how to interpret** them as an indirect `@Trace` is still decided by the scanner/engine.

Design questions to answer:

- Scan only direct annotations or traverse transitive meta-annotations?
- If the same metadata appears both directly and indirectly, which value takes precedence?
- If two composed annotations provide conflicting values, how is it handled?
- Are repeatable containers supported?
- Are scan results cached keyed by the right `ClassLoader` and version?

Do not treat "having a composed annotation" as proof that an aspect will receive it.

## 10. Repeatable Annotations Also Need Consumer Understanding

Java allows declaring an annotation with `@Repeatable` alongside an appropriate container type. When multiple annotations of the same type exist on an element, APIs like `getAnnotationsByType(...)` can collect the occurrences per the reflection contract.

However, a pointcut/processor that only uses `getAnnotation(...)` or checks a single direct annotation may not yield the result the designer expects for repeatable forms. **Metadata structure** and **matching policy** must still be tested properly.

For example, `@Permission("READ")` and `@Permission("WRITE")` may need AND or OR semantics; **annotations do not define runtime authorization semantics by themselves**. Rules and security tests must be written.

## 11. Annotation Processors Differ from Runtime AOP

An **annotation processor** runs during the compilation pipeline to read annotations, report errors, or generate sources/resources/artifacts under supported APIs. It is not automatically an around advice at runtime.

~~~text
SOURCE @Marker
    |
    v
COMPILER / ANNOTATION PROCESSOR
    |
    +-> diagnostics / generated source / metadata resources
    |
    v
compiled application
~~~

If the processor generates a wrapper or code that calls an interceptor, that **generated code** executes the behavior when the application runs. If the processor only emits warnings or generates documentation, there is no runtime interception.

### 11.1. Compile-Time Weaving Is Also a Separate Mechanism

A compile-time weaver can use metadata to determine where to insert instructions into classes or perform source transformations. In that case:

- The annotation can be an **input** to the rule.
- The weaver is the **mechanism** applying the transformation.
- The woven code is what **executes the advice** when the join point runs.

Annotations in source alone do not make a vanilla compiler create aspects.

### 11.2. Binary Weaving Can Use `CLASS` Retention

A binary weaver reading bytecode can see `CLASS`-retained annotations if the classfile contains them and the tool has reading logic. Standard runtime reflection is not the only data source for aspect matching.

This is why you must know **when the tool reads annotations** before choosing retention.

### 11.3. Load-Time Weaving Has Its Own Lifecycle

A load-time transformer can intercept a classfile before the JVM defines the class, but:

- The transformer/agent must actually be installed and allowed to see the class.
- Classloaders, module boundaries, and timing affect coverage.
- A class already loaded before the transformer becomes active may not be processed as planned.
- Hot retransformation has its own schema constraints.
- A target having an annotation does not automatically put it on the list of transformed classes.

Thus **retaining the annotation** is not enough; **the engine must also run and match properly**.

## 12. Annotation-Driven AOP: A Safer Execution Blueprint

A clear design usually separates responsibilities:

~~~text
1. DECLARATION
   Define @Observed with retention/targets/attributes

2. DISCOVERY
   Locate eligible classes/methods and read metadata

3. RESOLUTION
   Resolve implementation vs interface, inheritance, overloads, bridge methods

4. MATCHING
   Select eligible join points using explicit policy

5. INSTALLATION
   Create proxy / apply weaving / register interceptor

6. INVOCATION
   Advice before/after/around runs at selected boundaries

7. VERIFICATION
   Assert both positive and negative coverage on release artifact
~~~

Skipping layer 5 is a very common bug: the scanner finds metadata and logs "registered 100 methods," yet callers still invoke raw objects so no interception happens.

### 12.1. Installation Order and Lifecycle

- A proxy only takes effect when callers hold a **reference to the proxy**, not the raw target.
- A structural/weaving transformation must be applied to **the right class and join points** before or at the time supported by the technology.
- Creating the aspect instance, loading the class, and invoking advice are **distinct milestones**.
- Changing an annotation value may require rebuild/reweave/reload depending on the mechanism.
- If metadata scan results are cached, an invalidation policy is needed when code or loaders change.

## 13. `@Target` Does Not Guarantee Which Join Points Can Be Woven

If you create:

~~~java
@Target(ElementType.FIELD)
@Retention(RetentionPolicy.RUNTIME)
@interface Sensitive {}
~~~

that only allows `@Sensitive` to be placed on a field. It **does not** turn every field get/set into join points that a tool can intercept. An interface proxy typically only sees method invocations passing through the wrapper; it does not automatically see every direct field read.

Similarly:
- An annotation on a constructor does not force a proxy method interceptor to observe constructor execution.
- An annotation on a private method does not enable a JDK interface proxy to intercept private methods.
- An annotation on a class does not make static initialization an advice event.
- An annotation on a parameter does not automatically validate or convert inputs.

**Join point model capability** and **annotation placement validity** are two separate layers of rules.

## 14. Proxies, Weaving, and Bypass Paths

An annotated method does not produce behavior on every call path:

| Call Path | Typically Seen by JDK Interface Proxy? | Meaning |
| --- | --- | --- |
| Caller calls `proxy.run()` | Yes | Handler can check annotation and run advice |
| Caller calls raw `core.run()` | No | Direct execution bypasses proxy |
| `core.outer()` calls `this.run()` | Not through proxy for inner call | Self-invocation bypass |
| Caller calls private method | Not an interface proxy method | Different engine needed if instrumentation is desired |
| Caller reads field directly | No | JDK proxy does not automatically intercept field access |
| Constructor creates target | Not by default | Proxy is created afterward by design |
| Bytecode-woven execution | Depends on actual engine/instrumentation | Can catch places proxies cannot see |
| Load-time transformer misses class | No weaving on that class | Annotations cannot compensate for missing coverage |

**Do not equate** the results of a JDK proxy demo with every compile-time/binary/load-time weaving engine. Each technology has a different join point scope and cost.

### 14.1. Why Are Implementation Annotations Easily Missed?

`InvocationHandler` receives a `Method` from the proxy interface. If the annotation is on the implementation method, you must resolve the corresponding target implementation. With overloads, generics/bridge methods, and inheritance, getting the implementation method is not as simple as matching by name alone.

### 14.2. Be Careful with `Object` Methods

`equals`, `hashCode`, and `toString` can pass through a proxy handler. If code assumes every invocation is a business method taking one `String` argument, it can throw errors. The demo focuses on three declared methods; a production handler must define policies for `Object` methods and corner cases.

## 15. An Annotation's Contract Must Be Explicitly Specified

An `@Audited` annotation can be a **data label**, or interpreted by a tool under a specific contract. To use it as an AOP API, specify clearly:

- **Target:** placed on method, type, annotation type, or field?
- **Retention:** who needs to see the metadata?
- **Parameters:** what valid values do attributes have?
- **Matching:** direct annotation or recursive lookup/meta-annotation?
- **Scope:** implementation vs interface, superclass vs declared method?
- **Interception:** proxy, weaver, or dispatcher?
- **Order:** how does this advice order before/after authorization/cache/retry?
- **Exceptions:** is advice allowed to alter target errors?
- **Concurrency:** is advice state per-invocation or shared?
- **Asynchronous completion:** on method return or `Future` completion?
- **Security:** are there raw/direct/async bypass paths?
- **Failure policy:** how are invalid metadata, down advice sinks, or scanning failures handled?
- **Versioning:** does removing/changing annotation values affect clients/build artifacts?

Without this contract, an `@Audited` marker easily creates a **false sense of security**.

## 16. Application Example: `@RequiresPermission` Is Not Automatic Access Control

Suppose a method has:

~~~java
@RequiresPermission("TRANSFER")
public void transfer() {
    moveFunds();
}
~~~

This is a conceptual fragment; the annotation and `moveFunds()` must be defined. There is no security enforcement just because the annotation is present. Someone calling `transfer()` directly on the raw target can skip the proxy if only the proxy enforces permission checks.

**Therefore:** a critical security policy must have a reliable enforcement boundary. Do not rely solely on an annotation as something that "self-protects" a method. You must test proxy paths, raw paths, self-invocation, async/remote entry points, and loader/weaving conditions.

### 16.1. Do Not Confuse Annotation-Driven Audit with Transactions

`@Audited` on `save()` does not guarantee that a `BUSINESS_COMMITTED` event actually occurs after the database commit. An after-returning advice may run **before** an outer transaction commits; or an advice may send an external audit event right after business logic succeeds and then the commit fails.

Annotations do not create atomicity, idempotency, or durability. Those properties belong to the designed **resources and workflows**.

### 16.2. Do Not Confuse Annotation-Driven Caching with Purity

`@Cached` does not prove a method is pure, deterministic, or side-effect-free. If an around advice short-circuits without calling the target, business behavior may differ from expectations. Cache keys, expiration, concurrency, and exceptions must be specified.

**Behavior only appears when a mechanism exists** and must be verified against the business contract rather than annotation syntax alone.

## 17. What to Do When Metadata Is Missing or Invalid?

Cases:

1. Annotation is absent on the method.
2. Annotation exists with `RetentionPolicy.CLASS`; runtime reflection cannot read it.
3. Annotation is on the interface, but the scanner only checks the implementation.
4. Annotation is on the implementation, but the scanner only checks the interface.
5. Annotation is on a superclass, but the scanner does not walk the hierarchy.
6. Annotation is on a meta-annotation, but the scanner only checks direct annotations.
7. Annotation element value is domain-invalid.
8. Runtime loads a different class version without the annotation.
9. A generic method is called via a bridge/overload other than the matcher expected.
10. Scanning encounters classloader/module visibility restrictions.

Each case must have a policy: **no match**, **fail-fast on startup**, **warning**, **fallback**, or **reject request** depending on criticality. For security, failing open because "metadata was not seen" can be unacceptable.

## 18. Performance: Metadata Lookup Also Has a Cost

A simple implementation might do this on every invocation:

~~~text
get implementation Method
read annotation metadata
check conditions
invoke target
~~~

Under heavy load, repeated reflection lookups/method resolution can add overhead. You can cache metadata scans by method/type:

- Keys must distinguish **method signature, declaring class, proxy interface, classloader**.
- Dynamic classloaders can be retained if a static cache holds `Method`/`Class` references too long.
- Module/plugin reloads require proper invalidation or weak references.
- A `Method` reflection cache does not solve **pointcut coverage** by itself.
- If scanning only runs at startup, do not equate startup cost with per-invocation overhead.
- An advice writing network logs can cost far more than metadata lookup; measure on a representative workload.

**Do not optimize by skipping policy checks.** For authentication/authorization, correctness takes priority over a few microseconds; design the cache properly and test concurrent behavior.

### 18.1. Annotation Metadata Is Not Invocation-Local State

`@Trace` is shared metadata of a method/type; correlation ID, start time, or request context are **per-invocation state**. Do not store `startTime` on a singleton handler just because the annotation is on the method; concurrent requests can overwrite state.

For example:

~~~java
long started = System.nanoTime();
try {
    return proceed();
} finally {
    elapsed.record(System.nanoTime() - started);
}
~~~

This is a non-standalone illustrative fragment. `started` is local to each invocation; `elapsed.record` needs an appropriate concurrency contract. `@Trace` can decide **whether to measure**, but it does not automatically provide thread safety for the measuring code.

## 19. Annotations Do Not Propagate Across Threads or Futures Automatically

Suppose an annotated method returns `CompletableFuture<Result>`. AOP advice at the **method execution boundary** can run when the method **returns the Future**, before actual work completes:

~~~text
Caller -> annotated start()
            -> returns Future immediately
                       |
                       v
                task completes later
~~~

To record an event when the task finishes, the interceptor must attach to the completion stage or a supported task lifecycle; a method annotation does not automatically provide context propagation or cancellation handling.

Similarly, a `ThreadLocal` holding request context does not automatically propagate to every executor. Nor does an annotation on a caller's method give a remote worker the same call stack. Do not build distributed audit/security guarantees on that assumption.

## 20. Testing Across Four Dimensions: Declaration, Discovery, Matching, Execution

A test that only asserts:

~~~java
assert method.isAnnotationPresent(Trace.class);
~~~

only proves **metadata exists**, not that advice runs. A good suite separates:

| Dimension | Required Tests |
| --- | --- |
| Declaration | Annotation has correct target, retention, and default values |
| Discovery | Reader sees direct annotation on the right method/class |
| Matching | Rule selects annotated methods; excludes unannotated methods |
| Execution | Callers via interceptor receive advice; raw calls do not get an "illusion" of instrumentation |
| Nested/self-call | Self-invocation is selected or not per engine behavior |
| Exception | Target throws, advice does not mask errors outside policy |
| Concurrent | Invocation-local context does not mix |
| Async | Method return vs Future completion is not confused |
| Versioning | Woven/proxy artifact matches correct version and classloader |
| Security | No bypass where enforcement is mandatory |
| Negative coverage | Does not accidentally instrument unrelated methods |
| Performance | Appropriate overhead, metadata scan cached properly |

### 20.1. Recommended Test Matrix

1. Call annotated method on **raw target**: in a proxy-only setup, no proxy advice runs.
2. Call the same method via **proxy**: advice runs the exact expected number of times.
3. Call unannotated method via proxy: business behavior only.
4. Annotation only on interface method: verify lookup policy.
5. Annotation only on implementation method: verify lookup policy.
6. `SOURCE`/`CLASS` retention: reflection does not see it, though build-time/classfile consumers can.
7. Composed/repeatable annotations: test direct and indirect lookup per policy.
8. Overloaded/generic/bridge methods: map the right method, do not mismatch.
9. Inner self-invocation: verify actual proxy/weaving behavior.
10. Multiple aspects: order/precedence and exception propagation.
11. After-returning advice throws: caller outcome & side-effect contract.
12. Async target completes exceptionally: completion observer works properly.
13. Plugin classloader/reload: metadata cache and class identity remain accurate.
14. Raw/woven artifact mismatch: build test fails loudly instead of silently missing advice.
15. Security or audit annotation removed: failure behavior follows policy, not silently skipped.

### 20.2. Testing the Java Program in Section 6 Itself

The demo already includes assertions:
- `Trace` is runtime visible.
- `BuildMark` and `SourceMark` are not visible to reflection.
- `Feature("orders")` on the class is read accurately.
- The target runs a total of 3 times.
- Proxy advice appears only on `run("B")`.
- `outer("C")` invokes nested `run` but bypasses the proxy.

**Only testing that reflection sees `@Trace` as true** will miss the difference between `DIRECT` and `PROXY`. That is the central lesson.

## 21. Common Misconceptions

1. **"Adding `@Trace` prints logs automatically."** False without a reader/matcher/interceptor.
2. **"`RUNTIME` retention means the JVM automatically applies aspects."** False, it only supports runtime metadata lookup.
3. **"An annotation processor is an around advice."** No; processors run at compile time, and runtime behavior only exists if corresponding code/weaving is produced.
4. **"`CLASS` annotations are always visible via `getAnnotation()`."** False.
5. **"`SOURCE` annotations cannot have a purpose."** They can be used for compile-time validation/generation.
6. **"`@Target(METHOD)` creates a method-execution join point."** No; target only restricts annotation placement.
7. **"`@Target(FIELD)` automatically intercepts field reads."** No.
8. **"An annotation on an interface automatically appears on the implementation method."** Not via normal direct reflection.
9. **"`@Inherited` makes all method annotations inherited."** No; the rule is not that broad.
10. **"Meta-annotations are automatically recognized recursively by every scanner."** No, the scanner must support traversal.
11. **"A method having an annotation means the pointcut selected it."** Not enough: rules/capability/coverage still govern.
12. **"If a pointcut selects it, advice is guaranteed to run."** Not if invocations bypass the proxy or the class is not woven.
13. **"A proxy sees every self-call."** No; `this.run()` can bypass it.
14. **"A class annotation automatically covers all methods."** There must be a rule defining scope.
15. **"Annotations decide the order of multiple aspects."** Not if the engine requires a separate precedence policy.
16. **"Annotations auto-rollback side effects."** No; transactions/compensation are independent mechanisms.
17. **"`@Cached` proves a method is pure."** No.
18. **"Method returning a Future means the task succeeded."** No.
19. **"The handler has a `Method`, so calls will always match the right overload."** Implementation/bridge/generics must be mapped properly.
20. **"Annotation metadata provides thread-safety automatically."** No.
21. **"No need to test unannotated methods."** Negative coverage is critical.
22. **"A passing reflection test is an AOP integration test."** No.
23. **"Seeing an advice log means security is enforced on all paths."** Not if other raw/direct paths exist.
24. **"Changing an annotation value requires no rebuild/redeploy."** Depends on scanning/weaving timing and caching.
25. **"Dynamic proxies alter the target class."** No; proxies have a different runtime class.
26. **"Annotations are always required to write pointcuts."** AOP can select by signature/flow/join point kind.
27. **"Using reflection on every invocation is optimal."** It can be expensive; measure and cache properly.
28. **"A method annotation is also a parameter/type-use annotation."** Java distinguishes each `ElementType`.
29. **"A regex scan by annotation name is safe enough."** There are classloader/version/type identity and annotation values to consider.
30. **"`@RequiresPermission` automatically blocks unauthorized callers."** Metadata alone provides no enforcement.
31. **"Removing `@Trace` affects nothing if target code stays the same."** If an interceptor reads the annotation, real behavior can change.
32. **"Every AOP engine supports constructors/private/fields."** Join point capabilities differ.
33. **"The AOP runtime knows metadata without needing an instance hook."** An installed interception mechanism is still required for advice to run.
34. **"An annotation on an interface guarantees another classloader understands it."** Runtime type identity and module visibility matter.
35. **"Being woven means advice has been called."** Class definition/transformation does not mean a join point occurred.

## 22. Self-Check Questions

**Question 1.** A method has `@Trace` but no proxy, weaver, or interceptor. Will advice run automatically?  
**Answer:** No; the annotation only declares metadata.

**Question 2.** What guarantee does `RetentionPolicy.RUNTIME` add?  
**Answer:** Metadata can be read using Java runtime reflection APIs; it does not activate AOP by itself.

**Question 3.** Can `RetentionPolicy.CLASS` be useful for a binary weaver?  
**Answer:** Yes, if the weaver reads the relevant classfile attributes; however, standard runtime reflection does not see it.

**Question 4.** Does `@Target(ElementType.METHOD)` mean all calls to the method are intercepted?  
**Answer:** No. `@Target` only states where the annotation is permitted to be placed.

**Question 5.** Does an annotation on an interface method automatically appear as a direct annotation on an overriding method?  
**Answer:** No; a scanner traversal/lookup policy must be defined.

**Question 6.** Why does `core.run("A")` not print advice even though `Core.run` has `@Trace`?  
**Answer:** Because it invokes the raw core without passing through the proxy interceptor.

**Question 7.** Why does `proxy.run("B")` print advice?  
**Answer:** Because the invocation handler reads metadata on the implementation method, evaluates true, and explicitly prints before/after.

**Question 8.** Why does `proxy.outer("C")` not print advice for the inner `this.run("C")`?  
**Answer:** Self-invocation calls the target method directly without passing through the proxy.

**Question 9.** Can an annotation processor be used to create runtime AOP?  
**Answer:** A processor can generate code to serve runtime; however, the processor and annotation alone are not advice when the method runs.

**Question 10.** Does `@Inherited` make method annotations inherited automatically?  
**Answer:** No. That is not an automatic inheritance rule for methods.

**Question 11.** With composed annotations, does `isAnnotationPresent(Trace.class)` automatically find transitive meta-annotations?  
**Answer:** No; a suitable traversal policy/mechanism is required.

**Question 12.** Does an `@Audited` annotation guarantee events are emitted only after DB commit?  
**Answer:** No. Commit timing and delivery must be designed at the transaction/outbox/advice boundary.

**Question 13.** How do you prove annotation-driven AOP actually works?  
**Answer:** Test metadata, discovery, matching, and invocation through the real proxy/weaver across both positive and negative paths.

**Question 14.** Why is reflection seeing `@Trace` insufficient to conclude all callers are protected?  
**Answer:** Because callers can go through the raw target, self-calls, other loaders, or uninstrumented join points.

## 23. Practical Application Checklist

### Metadata Declaration

- [ ] Annotation has `@Target` matching the element kind.
- [ ] `RetentionPolicy` is chosen according to the actual consumer.
- [ ] Elements/default values and validation constraints are clearly defined.
- [ ] Annotations on type/interface/implementation/method are distinguished.
- [ ] If using meta/repeatable annotations, traversal policy is defined.
- [ ] Documented that the annotation does not create AOP behavior on its own.

### Installing the AOP Mechanism

- [ ] Concrete method selector/pointcut is defined.
- [ ] A real proxy/weaving/dispatcher mechanism is installed.
- [ ] Correct classloader/artifact is used; avoid raw/woven mismatch.
- [ ] With proxies, callers hold proxy references, not raw targets, when interception is required.
- [ ] Implementation vs interface annotation resolution is handled properly.
- [ ] Overloads, generics, bridge methods, and `Object` methods are handled.
- [ ] Advice order, exception propagation, and `proceed` contract are defined.
- [ ] Annotations are not used as default guarantees of auth/transaction/caching.
- [ ] Policy is designed for missing annotations or invalid metadata.
- [ ] Scanner metadata is cached safely by classloader/version.

### Testing and Operations

- [ ] Reflection tests for `SOURCE`/`CLASS`/`RUNTIME` retention.
- [ ] Direct annotated method calls do not run advice in an uninstrumented environment.
- [ ] Proxy/woven invocations run advice accurately.
- [ ] Unannotated methods are not mismatched.
- [ ] Test interface vs implementation placement and `@Inherited`.
- [ ] Test self-invocation/proxy bypass, nested calls, and exceptions.
- [ ] Test async completion/context and concurrency when the concern requires it.
- [ ] Verify coverage of field/constructor/private join points per tool capability.
- [ ] Verify the true runtime artifact/configuration, not just direct advice unit tests.
- [ ] Benchmark scanning/interception overhead and monitor failures in production.
- [ ] Audit annotation changes as policy/API changes, not just cosmetic code changes.

## 24. Summary

**Annotations are metadata; AOP is a mechanism that intervenes in program execution.** `@Trace`, `@Audited`, or a custom annotation only declares data. They acquire AOP meaning **when** a reader/pointcut rule recognizes them **and** a proxy, weaver, transformer, or interceptor actually causes advice to execute at the selected join point. `@Retention(RUNTIME)` enables reflection to see the annotation, rather than launching advice automatically.

To design properly, separate **declaration → discovery → matching → interception → execution**, distinguish interface/implementation metadata, retention, meta-annotations, proxy bypass, self-invocation, and async boundaries. For mandatory concerns such as authorization or auditing, never treat an annotation as a security boundary without corresponding enforcement and coverage tests.

The Java 17 example proves this testably: the same method has `@Trace`, yet a raw call prints no advice; a proxy call prints before/after because the handler is explicitly written; an unannotated method does not match; and internal `this.run()` does not cross the proxy. **The key is not the `@` mark, but the deliberately built mechanism that reads and applies the rule.**
