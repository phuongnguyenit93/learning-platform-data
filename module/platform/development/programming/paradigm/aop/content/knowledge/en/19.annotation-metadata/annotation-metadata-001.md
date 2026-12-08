# Using Annotations to Express Intent for Applying Behavior in AOP

In **Aspect-Oriented Programming (AOP)**, a key question is: **how can we mark places that need a cross-cutting behavior without mixing all the logging, timing, auditing, permission checking, or retry logic into business code?** A common solution in Java is to use **annotations** to express **intent** on the appropriate type, method, or program element, and then let a **pointcut + advice + weaving/interception** mechanism interpret that intent and apply the behavior.

For example:

~~~java
@Observed(operation = "submit")
String submit(String orderId);
~~~

The **@Observed** annotation states that this invocation *is designated to be observed* with the operation label `submit`. However, the annotation **does not execute logging on its own, does not create a proxy, does not check permissions, and does not turn into advice**. Real behavior only appears when another component **recognizes the metadata, selects the right join point, and intercepts the call** according to an explicit contract.

This article belongs to the **Annotations and Metadata** topic. It covers:
- **What** an annotation expresses, who is responsible for **enforcing it**, and where the boundary between the two lies.
- How to create an annotation in Java, using **@Target**, **@Retention**, attributes, and default values.
- How AOP selects join points based on metadata on methods/types/interfaces, along with pitfalls when an annotation is on an interface but not on the implementation.
- Distinguishing marker annotations, configured annotations, repeatable annotations, meta-annotations, and inheritance rules.
- A complete, compilable, and runnable Java 17 example illustrating **annotation → interception → advice → business** and the cases where it is not applied.
- Safe design: ordering multiple aspects, runtime proxy vs weaving, privacy, security, validation, concurrency, and testing.

**The scope is general basic and advanced AOP.** The example uses a **JDK dynamic proxy** as an illustrative mechanism. Another weaver may choose **method call**, **method execution**, or another construct, and there is no guarantee that all platforms use the same pointcut syntax or annotation lookup strategy.

## 1. Putting Annotations in Their Right Role

Concepts:
- **Join point:** a point in the program where interception can occur, such as a method call or method execution if supported by the model.
- **Pointcut:** a condition selecting join points; it can be based on name, type, signature, annotation, target object, or runtime conditions.
- **Advice:** behavior added at a matching join point, such as before, after-returning, after-throwing, or around.
- **Aspect:** a grouping of pointcuts/advice for a cross-cutting concern.
- **Weaving/interception:** inserting advice into the execution flow via compilation, bytecode, load-time transformation, or proxy/wrapper.
- **Annotation:** metadata describing intent or configuration; it does not change how a method executes on its own without a component that interprets it.
- **Annotation-driven pointcut:** a rule selecting join points based on annotations present on well-defined elements.

Diagram:

~~~text
Developer marks method with @Observed
                 |
                 v
       Annotation stored as metadata
                 |
                 v
       Pointcut / metadata resolver
                 |
                 v
     Matching join point occurs?
           /           \
         No             Yes
         |               |
         v               v
   Business only     Advice wraps/calls business
                         |
                         v
                 Result / exception to caller
~~~

This separates two responsibilities:
1. **Business code** declares which operations need a concern.
2. **Aspect infrastructure** enforces the corresponding concern at observable join points.

### 1.1 Annotations Describe Intent, Not Guaranteed Enforcement

A developer can place **@Audited**, **@Timed**, **@Validated**, or **@RequiresPermission** on a method. If the runtime lacks a matching pointcut/advice, lacks bytecode weaving, or the call **bypasses the proxy**, the metadata still exists while the behavior may **not occur**.

For logging/metrics, missing advice may be an observability bug. For **authorization**, assuming that "having the annotation means access is blocked" is a **security vulnerability**. Mandatory invariants must be protected at a boundary that all protected paths cross, and there must be **tests for bypass paths**.

### 1.2 Separating Declarative Metadata from Execution Metadata

~~~text
Intent (declaration):
    @Observed(operation="submit")
    @Timed(metric="order.submit")

Policy/implementation:
    Observe advice
    Timing advice
    Metadata lookup and precedence rules

Invocation:
    Caller -> interception boundary -> applicable advice -> target
~~~

An annotation can declare "measure timing for this operation," but **from when to when to measure** is the contract of the advice: call entry, target execution, all retries, or completion of an asynchronous stage? An annotation alone does not answer those questions.

## 2. Creating a Purpose-Built Annotation in Java

Java uses **@interface** to define an annotation. Minimal example:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface Observed {
    String operation();
    boolean logResult() default false;
}
~~~

This is a **standalone annotation syntax definition snippet**, not a runnable program with `main`. Two meaningful attributes:
- **operation()** is a required attribute; usage sites must provide an operation name.
- **logResult()** defaults to false, reflecting a conservative choice: do not log business results indiscriminately, avoiding data leaks.

Usage:

~~~java
@Observed(operation = "submit")
String submit(String orderId);

@Observed(operation = "lookup", logResult = false)
String lookup(String orderId);
~~~

These are **illustrative signatures**, placed inside a valid interface or type, not standalone top-level Java methods.

### 2.1 @Target: Where Can an Annotation Be Used?

Commonly relevant target elements:
- **ElementType.TYPE:** class, interface, enum, and appropriate type declarations.
- **ElementType.METHOD:** method declaration.
- **ElementType.FIELD:** field declaration.
- **ElementType.PARAMETER:** method parameter.
- **ElementType.CONSTRUCTOR:** constructor.
- **ElementType.ANNOTATION_TYPE:** another annotation type.
- **ElementType.TYPE_USE:** type usage locations, often requiring tools that understand type annotations.

Choose **@Target(METHOD)** when the intent applies to an operation; **@Target(TYPE)** when you want to mark a type scope or a class policy. An annotation can accept **multiple targets**, but over-broadening targets does not automatically make a pointcut understand more join point kinds.

**Point to make explicit:** an annotation on a **field** or **parameter** does not automatically become an annotation on the method. If an aspect needs to inspect parameter annotations, it must specify which resolver reads the right parameter metadata at the right join point.

### 2.2 @Retention: Until What Stage Does an Annotation Persist?

| Retention Policy | Main Meaning | Suitable Choice |
| --- | --- | --- |
| **SOURCE** | Only in source; not kept in the class file | Compiler/source checker |
| **CLASS** | Written to the class file, but not exposed by Java runtime reflection by contract | Bytecode/static analysis and build tools |
| **RUNTIME** | Present in the class file and queryable via reflection at runtime | Proxy/interceptor using reflection |

If a **JDK dynamic proxy** needs to read an annotation using **Method.getAnnotation**, the annotation must have **RUNTIME retention**. If the rule is only checked at compile time by a processor, a retention matching the tool and goal can be used.

**Do not assume a CLASS-retained annotation is present via runtime reflection.** Conversely, RUNTIME retention **does not** activate advice by itself: it only makes the metadata readable.

### 2.3 Annotation Elements Are Not Arbitrary Configuration Objects

Allowed Java annotation element types are restricted: primitives, String, Class, enum, annotation, and one-dimensional arrays of eligible types. Do not declare an arbitrary service object or mutable Map as an annotation value.

Some principles:
- Use an **enum** for a finite set of values that need checking.
- Avoid magic strings if the same operation name is used widely.
- Keep configuration data **short, stable, and non-sensitive**.
- Do not put tokens, passwords, keys, or request data into annotation values.
- Define clear defaults; for example **logResult=false** helps reduce the risk of accidentally logging sensitive content.

Annotations typically describe **static policy metadata**. Current user context, trace ID, or authenticated tenant are **runtime invocation data**, and should not be packaged as fixed annotation attributes in source.

## 3. Marker Annotations and Configured Annotations

A **marker annotation** has no elements:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface IdempotentOperation {}
~~~

The purpose is to mark a property, for example that an operation *is designed* under an idempotency contract. However, this marker **does not automatically make every task idempotent**; side effects, deduplication, and request keys must actually be handled.

**Configured annotation**:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface Measured {
    String metric();
    boolean includeFailure() default true;
}
~~~

It allows the same advice to receive different configuration per operation. In return, you need to:
- Validate that the metric name is non-empty.
- Define whether the metric measures invocation or attempt.
- Define what counts as a "failure": synchronous throw, returned failure object, or exceptional async completion.
- Not attach runtime parameters containing identity/secrets to metric names, causing cardinality explosion or data leaks.

**Do not turn annotations into an overly complex configuration language** with dozens of interacting flags. If behavior depends on many conditions, an explicit policy component can be easier to test and maintain.

## 4. Resolver: Annotations on Interfaces vs Implementation Classes

This is an important Java/AOP pitfall.

~~~text
interface Orders {
    @Observed(operation="submit")
    String submit(String id);
}

class OrdersImpl implements Orders {
    public String submit(String id) { ... }
}
~~~

The annotation is on the **method declared in the interface**. It **is not automatically visible to reflection on the implementation method** as a direct annotation on the implementation method.

In an interface-based proxy, the **Method** received in **InvocationHandler** can represent the interface method. If you read **method.getAnnotation(Observed.class)** there, you see the annotation. But if you switch to **OrdersImpl.class.getMethod(...)** and read the annotation directly, the result can be null.

Another AOP model might select join points based on the **implementation method** or have a metadata resolver that searches the interface/hierarchy automatically. Therefore, you must clearly define the **canonical metadata source**:
- Are annotations on interface methods recognized?
- Do annotations on implementation methods take precedence?
- If both interface and implementation are annotated with different configs, how is it resolved?
- Are overrides and overloads matched by exact signature?
- Are bridge/synthetic methods from generics normalized back to the original method?
- Does a class-level annotation apply to all methods, or only when a specific rule states so?

Do not assume that a method annotation on an interface **"is inherited"** under Java reflection. A platform can **implement its own metadata lookup rules**, but that is a resolver choice, not Java automatically copying annotations onto every overriding method.

### 4.1 Does @Inherited Solve Method Annotations?

**@Inherited** in Java takes effect for looking up **class-level annotations along the superclass chain** when the annotation type is appropriately marked. It **does not automatically make method annotations inherited** onto overriding methods and **does not cause an implementing class to automatically inherit annotations on an interface**.

For example:

~~~java
@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Category {
    String value();
}
~~~

This is a valid declaration when adding the import **java.lang.annotation.Inherited** and the other imports as in the previous snippets. A subclass can be considered to have **Category** from its superclass when using a lookup API with inherited semantics, but that inference must not be extended to method-level or interface ancestry.

### 4.2 Do Not Arbitrarily Merge Type Annotations with Method Annotations

A class has **@Area("sales")**, and a method has **@Observed(operation="submit")**. You can define a rule:
- **@Observed** selects the observed method.
- **@Area** provides a supplementary label from the implementation type.
- If **@Area** is missing, use a safe label **unknown** or report a configuration error according to policy.

However, merely having **@Area** does not automatically mean **every method of the class must have Observed**. For type-wide effect, specific pointcuts and precedence must be defined.

## 5. Complete Java 17 Example: Annotation → Proxy → Advice

This example uses a **JDK dynamic proxy** as an illustrative interceptor:
- The **Orders** interface declares **@Observed** on **submit** and **cancel**.
- The **status** method has no annotation, so it goes straight to business logic.
- The **OrdersImpl** class has **@Area("sales")** to add a non-sensitive label.
- The handler looks up **@Observed** on the interface `Method` passed in by the proxy.
- The handler does not print the return value if **logResult=false**.
- When the target throws **IllegalArgumentException**, the handler unwraps **InvocationTargetException** and **preserves the original cause** for the caller.
- Calling **OrdersImpl** directly **bypasses the proxy**, so the annotation is not applied through the handler.

Save the entire code as a single file **AnnotationIntentDemo.java**:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public class AnnotationIntentDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    @interface Observed {
        String operation();
        boolean logResult() default false;
    }

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE)
    @interface Area {
        String value();
    }

    interface Orders {
        @Observed(operation = "submit")
        String submit(String id);

        String status();

        @Observed(operation = "cancel")
        String cancel(String id);
    }

    @Area("sales")
    static final class OrdersImpl implements Orders {
        public String submit(String id) {
            System.out.println("BUSINESS submit " + id);
            return "submitted:" + id;
        }

        public String status() {
            System.out.println("BUSINESS status");
            return "ready";
        }

        public String cancel(String id) {
            System.out.println("BUSINESS cancel " + id);
            if ("blocked".equals(id)) {
                throw new IllegalArgumentException("cannot cancel");
            }
            return "cancelled:" + id;
        }
    }

    static Object invokeTarget(Orders target, Method method, Object[] args)
            throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException error) {
            throw error.getCause();
        }
    }

    static Orders wrap(Orders target) {
        return (Orders) Proxy.newProxyInstance(
                Orders.class.getClassLoader(),
                new Class<?>[] { Orders.class },
                (proxy, method, args) -> {
                    Observed intent = method.getAnnotation(Observed.class);
                    if (intent == null) {
                        return invokeTarget(target, method, args);
                    }

                    if (intent.operation().isBlank()) {
                        throw new IllegalArgumentException("empty operation");
                    }
                    Area area = target.getClass().getAnnotation(Area.class);
                    String areaName = area == null ? "unknown" : area.value();
                    System.out.println("ADVICE enter " + intent.operation()
                            + " area=" + areaName);
                    try {
                        Object result = invokeTarget(target, method, args);
                        System.out.println("ADVICE success "
                                + intent.operation()
                                + (intent.logResult()
                                        ? " result=" + result : ""));
                        return result;
                    } catch (RuntimeException error) {
                        System.out.println("ADVICE error " + intent.operation()
                                + " " + error.getClass().getSimpleName());
                        throw error;
                    } finally {
                        System.out.println("ADVICE finally "
                                + intent.operation());
                    }
                });
    }

    public static void main(String[] args) throws Exception {
        System.out.println("INTERFACE annotated=" +
                Orders.class.getMethod("submit", String.class)
                        .isAnnotationPresent(Observed.class));
        System.out.println("IMPLEMENTATION annotated=" +
                OrdersImpl.class.getMethod("submit", String.class)
                        .isAnnotationPresent(Observed.class));

        OrdersImpl raw = new OrdersImpl();
        Orders observed = wrap(raw);

        System.out.println("CASE annotated");
        System.out.println("RESULT " + observed.submit("A1"));

        System.out.println("CASE unannotated");
        System.out.println("RESULT " + observed.status());

        System.out.println("CASE exception");
        try {
            observed.cancel("blocked");
        } catch (IllegalArgumentException error) {
            System.out.println("CALLER " + error.getMessage());
        }

        System.out.println("CASE direct");
        System.out.println("RESULT " + raw.submit("B2"));
    }
}
~~~

Compile and run with **JDK 17+**:

~~~bash
javac --release 17 AnnotationIntentDemo.java
java AnnotationIntentDemo
~~~

Stdout **verified when compiling and running on Java 17**:

~~~text
INTERFACE annotated=true
IMPLEMENTATION annotated=false
CASE annotated
ADVICE enter submit area=sales
BUSINESS submit A1
ADVICE success submit
ADVICE finally submit
RESULT submitted:A1
CASE unannotated
BUSINESS status
RESULT ready
CASE exception
ADVICE enter cancel area=sales
BUSINESS cancel blocked
ADVICE error cancel IllegalArgumentException
ADVICE finally cancel
CALLER cannot cancel
CASE direct
BUSINESS submit B2
RESULT submitted:B2
~~~

### 5.1 Where Does the Metadata Live?

The first two lines are the reflection oracle:
- **INTERFACE annotated=true**: the **Observed** annotation is present on the interface method.
- **IMPLEMENTATION annotated=false**: the implementation method on **OrdersImpl** does not carry that direct annotation.

The handler intentionally reads metadata from the **Method of the proxy interface**. If you switch the resolver to the implementation method without an interface lookup policy, the advice may **stop running** even though the annotation is still in source.

### 5.2 Why Is `submit` Observed?

The call goes through **observed.submit("A1")**, i.e. through the proxy. The handler reads **@Observed(operation="submit")**, prints entry, invokes the target, and prints success/finally. The caller receives the result **submitted:A1**.

Because **logResult=false**, the advice does not print the return value. The caller still receives the result; not logging the result does not mean the advice lost the result.

### 5.3 Why Does `status` Have No Advice?

The **status()** method is not annotated with **@Observed**, so the handler invokes the target without printing **ADVICE**. This is an essential negative test: **having a proxy does not mean every method must be selected by an annotation-driven pointcut**.

### 5.4 Why Does the Caller Still Receive the Error?

The **cancel("blocked")** method is annotated and throws **IllegalArgumentException**. Java reflection wraps errors from the target in **InvocationTargetException**, so the **invokeTarget** helper calls **getCause()** to forward the business exception.

The advice sees **RuntimeException**, prints the error/finally lines, and then **rethrows the exact error**. The caller prints **CALLER cannot cancel**. Avoid swallowing exceptions in logging advice or automatically turning every failure into success, as that can break transactions and business contracts.

### 5.5 Why Does a Direct Call Have No Advice?

The call **raw.submit("B2")** invokes the implementation object directly, without going through the proxy, so there is no **ADVICE** line. The annotation is still present on the interface, but there is no handler on this call path.

The example only demonstrates **delegation via a JDK proxy**; a bytecode weaving mechanism operating directly at method execution might intercept a different set of calls. **Marking intent with an annotation does not mean every call path is instrumented.**

## 6. Annotation-Driven Pointcut: Matching Must Be Explicitly Designed

A rule might say:

~~~text
If method invocation has effective @Observed metadata:
    run observation advice
Else:
    do not run that advice
~~~

However, the phrase **effective metadata** needs definition. A system might choose:
- Annotation on the interface method.
- Annotation on the implementation method.
- Annotation from a superclass method when custom inheritance/override rules apply.
- Class/type-level annotation as a default rule.
- Meta-annotation or composed annotation.
- A combined result of type-level and method-level annotations.

There is no single fallback algorithm that applies to all AOP. For large systems, you should have a **centralized metadata resolver** and test fixtures for each scenario, rather than having each aspect read reflection with different rules.

### 6.1 Define Resolution Order Before Writing Advice

An illustrative policy:

~~~text
1. Method-level annotation on implementation method
2. Method-level annotation on declared interface method
3. Type-level annotation on implementation type
4. No annotation -> no advice

Conflict if multiple explicit method annotations differ:
    report configuration error, or use a documented priority
~~~

This is **not an automatic Java reflection rule**, nor is it the default rule of every AOP compiler. It is a **suggested policy** that an application can choose if its interceptor mechanism allows it.

If two interfaces declare the same signature with different annotations, write **specific tests**. A JDK proxy may supply a `Method` corresponding to one interface under certain conditions; relying solely on the received `Method` without a conflict rule can create ambiguity. Avoid having conflicting security annotations on competing declarations.

### 6.2 An Annotation on a Type Does Not Automatically Mean an Annotation on Every Method

If a class has **@Area("sales")**, that is type-level metadata. In the demo, the class label is only read **when the method already has @Observed**. It does not automatically apply `Observed` to **status()**.

To enable class-level opt-in for all methods, you must specify:
- Which methods are selected: public only, declared/inherited, constructors?
- Is method-level **opt-out** allowed?
- When a method overrides another class policy, what takes precedence?
- If the target type is not available at runtime due to proxy/interface dispatch, which type is used?
- Which advice must be applied and in what order?

## 7. Repeatable Annotations and Meta-Annotations

### 7.1 @Repeatable: Multiple Declarations on One Element

A method may need multiple independent labels or rules. Java supports **repeatable annotations** if the annotation type is declared properly:

~~~java
import java.lang.annotation.*;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@Repeatable(Tags.class)
@interface Tag {
    String value();
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface Tags {
    Tag[] value();
}
~~~

The snippet above illustrates the declaration mechanism. When used:

~~~java
@Tag("external")
@Tag("financial")
void transfer() {}
~~~

This is a method declaration **placed inside a valid type**. A metadata resolver that wants to retrieve **all tags** should consider **getAnnotationsByType(Tag.class)** instead of just **getAnnotation(Tag.class)**, because the compiler may use the container annotation for multiple `Tag` instances.

Repeatable **does not mean running the advice twice**. Two tags may be **additional configuration** for a single advice; whether it runs multiple times is a rule of the pointcut/resolver. Test duplicates and ordering if order matters.

### 7.2 Meta-Annotation: An Annotation Describing Another Annotation

You can create a group of specialized annotations marked by a meta-annotation. However, Java does not by default make **getAnnotation(Observed.class)** search through all custom annotation types and treat them as `Observed`.

To support **composed semantics**, the resolver must:
1. Find direct annotations.
2. Inspect meta-annotations according to a policy.
3. Resolve alias/attribute conflicts if the mechanism supports them.
4. Handle recursion/cycles and duplicates when traversing the annotation graph.
5. Cache results in a controlled manner.

A custom annotation placed on a method whose type is itself marked with another marker is **not enough** for Java reflection to automatically attach that marker to the method.

## 8. Multiple Aspects Based on Annotations

A method can be marked with:

~~~java
@Observed(operation = "submit")
@Measured(metric = "order.submit")
String submit(String id);
~~~

This is an **illustrative signature** with annotations defined in the corresponding scope; it is not a complete program.

Suppose two aspects both match:
- **Observation** records the outcome.
- **Timing** measures duration.

If they are nested around advice, the result:

~~~text
Timing(Observe(Business))
~~~

differs from:

~~~text
Observe(Timing(Business))
~~~

in log placement and measurement scope when an advice short-circuits, retries, or catches exceptions. Annotation metadata **does not determine precedence by itself**.

A policy must clarify:
- Which aspect is outermost?
- If a cache hit returns early, do inner concerns still see the call?
- If authorization denies before proceed, which audit must still be recorded?
- Does timing measure per attempt or request-level duration?
- If two aspects both log the result, is there data leakage or double counting?

### 8.1 Security Cannot Be an Optional Concern Accidentally Dropped

If you use **@RequiresPermission** as an intent annotation, do not rely on it alone to assume access control is enforced. A mandatory rule needs to:
- Check the right principal from a trusted source, along with resource and action.
- Guard every boundary that needs protection, including direct-call/self-invocation if applicable.
- Test success, deny, exception, and short-circuit paths.
- Never place a cache that can return private data in front of a mandatory permission check.
- Never disable security advice via an unapproved guard/feature flag.
- Detect missing interceptor configuration or broken annotation resolution in CI/runtime startup when policy requires it.

**Metadata is a signal to be checked; permission is a decision that must be enforced.**

### 8.2 Stateless Aspects and Concurrency

Annotations on a method usually do not change across invocations, but a shared aspect can run concurrently. Do not store **currentAnnotation, currentUser, startTime, or lastArgs** in shared mutable fields.

If annotation configuration is needed, you can cache **immutable resolved metadata** keyed by `Method`/type identity, with proper synchronization and class-loader lifecycle. Invocation-specific data such as trace ID, arguments, and timing start must live in local variables or that invocation's context.

## 9. Distinguishing Compile-Time and Runtime Metadata

Another implementation approach is using annotations **only at build time**:
- An annotation processor analyzes declarations, emits errors/warnings, or generates metadata/code.
- A static analyzer or compiler checks architectural rules.
- A compile-time weaver selects join points and weaves advice if the syntax/representation supports it.

With **runtime reflection**, the annotation must have the appropriate retention, and the handler/resolver must actually be invoked at the interception boundary.

### 9.1 An Annotation Processor Is Not AOP Runtime Weaving by Itself

An annotation processor can find **@Observed** and emit:
- ERROR if **operation** is empty or duplicated contrary to policy.
- WARNING if the annotation is applied to a method that cannot be instrumented by the chosen mechanism.
- A generated metadata registry for the build if the design allows it.

However, a normal processor **does not automatically transform every method body into an advice call**. If the problem requires runtime interception, you need weaving/proxy/instrumentation or an equivalent wiring mechanism.

### 9.2 Retention and Tooling Must Be Compatible

| Goal | Typical Retention Needed | What Must Be Verified |
| --- | --- | --- |
| Source-only compiler checker | SOURCE may suffice | Checker reads source/annotations in the right phase |
| Bytecode rule/checker | CLASS or RUNTIME | Classfile contains metadata readable by the tool |
| Reflection interceptor | RUNTIME | `getAnnotation`/`isAnnotationPresent` sees the right element |
| Post-weave structural verifier | Depends on representation | Introduction has been applied before the verifier runs |
| Runtime advice catching all executions | Not determined by retention alone | Weaving coverage/pointcut and actual call paths |

If an annotation is on an interface method but a bytecode weaver only matches implementation method annotations, setting **RUNTIME** still will not fix the metadata source mismatch on its own.

## 10. Explaining Why Annotation-Driven AOP Differs from Self-Invoked Decorators

Using an annotation on a method and having an execution wrapper are **two different things**:
1. The annotation holds metadata in source/classfile.
2. The wrapper or weaver decides when to use that metadata.

You can avoid annotations and declare pointcuts by package/signature. Conversely, you can have annotations without using AOP: a compiler checker or serializer can still read them.

Benefits of annotations when appropriate:
- Intent sits close to the API declaration.
- Reviews easily see which operations carry which concerns.
- Avoids scattering logging code inside business logic.
- Easy to extract metadata for build-time rule checks.
- Can define behavior under a unified policy.

Drawbacks:
- **Hidden control flow** if readers do not know external advice exists around the method.
- Metadata and interceptors can drift during refactoring.
- Multiple overlapping annotations cause precedence/conflict issues.
- Runtime reflection or weaving complicates debugging.
- Can create an **illusion of safety** with security annotations if call paths do not cross interception.

Therefore, you need documentation mapping **"which annotation → which aspect → applied at which boundary → under what conditions"** and concrete tests.

## 11. Design Choice: Placing Annotations on the Interface or the Implementation?

| Location | Benefits | Risks/Questions |
| --- | --- | --- |
| Interface method | Expresses API contract, visible to callers | Does an implementation-side resolver search the interface automatically? |
| Implementation method | Close to execution code, per-implementation policy | Can a proxy `Method` from the interface read it? |
| Interface type | Metadata for the entire contract | Java `@Inherited` does not apply automatically from interface to class |
| Concrete class | Fits type-level category/policy | Does it match individual methods? |
| Superclass method/type | Reuses metadata in hierarchy | Override/inheritance lookup varies by element kind |
| Parameter | Fits single-parameter validation/binding | Needs resolver by parameter index; not method advice by itself |
| Annotation type (meta) | Groups policy/intent | Requires an explicit composed-annotation resolver |

**There is no single universally optimal location.** For interface-proxy-based AOP, interface methods may be natural. For execution weaving of implementation methods, implementation annotations may fit better. What matters most is **consistent, tested rules**.

### 11.1 Overrides and Overloads

If **submit(String)** has an annotation but **submit(long)** does not, a matcher based on **method name** instead of signature can select the wrong one. If a subclass overrides a method, method annotations are not automatically copied to the overriding method; the resolver needs an explicit inheritance policy.

With generics, bridge/synthetic methods can appear; a bytecode interceptor needs to know whether to inspect annotations on the bridge or the source method. **Do not infer matches from simple names alone.**

### 11.2 TYPE_USE Annotations

Java can attach annotations to **type usage positions**. However, a type-use annotation on a generic type argument does not automatically mean an annotation on the method declaration. An aspect selecting method-level annotations should not silently read every type-use annotation as a method marker.

## 12. Testing Annotation-Driven AOP

A useful test suite must separate **metadata resolution** from **interception behavior**.

| Test Case | Expected Oracle |
| --- | --- |
| Annotated interface method via proxy | Advice is invoked exactly once |
| Unannotated method via proxy | No advice for that concern |
| Annotated method called on raw target | No proxy advice in the delegation model |
| Unannotated implementation method | Direct reflection on implementation method does not see interface annotation |
| Method annotated on both interface and impl | Documented conflict/precedence policy applies |
| Type-level annotation, unannotated method | Selected or not per type-wide rule, not arbitrary inference |
| SOURCE annotation + runtime reflection | No runtime reflective metadata |
| RUNTIME annotation | Resolver sees the right element when queried |
| Repeatable annotation | Counts and processes all elements via `getAnnotationsByType` |
| Override/overload | Correct signature and hierarchy policy |
| Success path | Advice preserves return value per contract |
| Exception path | Advice sees error; does not swallow/lose exception |
| Around short-circuit | Inner advice/target may not run |
| Two annotated aspects | Correct precedence/metric scope/cleanup |
| Self-invocation | Known whether call goes through proxy or bypasses |
| Concurrency | No context/metadata mixing between two invocations |
| Async completion | Distinguishes returning stage from task completion |
| Missing interceptor | Security/required concern is detected and build/startup does not silently PASS |
| Logging data | Does not log tokens/PII due to wrong `logResult` flag |
| Clean vs incremental build | Metadata/registry and artifact match latest source |

### 12.1 Test Both Positive and Negative Cases

A test that only verifies **annotated `submit` is logged** is not enough. You must also verify:
- **`status` is not logged**, because it has no annotation.
- **direct raw call is not logged**, because it does not go through the proxy.
- **`cancel` failure still runs `finally` and throws the error**.
- **implementation method does not automatically carry the interface annotation**.
- **no return value is logged** when `logResult=false`.

Negative controls prove that the matcher **does not overmatch** and show the exact instrumentation boundaries.

### 12.2 Separating Metadata Bugs from Coverage Bugs

When advice does not appear, check in order:

~~~text
Was the join point actually executed?
    |
    +-- No -> no advice event expected.
    |
    +-- Yes -> did the call cross the interception boundary?
                    |
                    +-- No -> coverage/bypass issue.
                    |
                    +-- Yes -> is annotation visible to resolver?
                                   |
                                   +-- No -> placement/retention/inheritance issue.
                                   |
                                   +-- Yes -> did pointcut select it?
                                                  |
                                                  +-- No -> matching rule issue.
                                                  +-- Yes -> advice order,
                                                             exception, short-circuit
                                                             or logging issue.
~~~

**Do not immediately change annotations or precedence** when a log line is missing. Missing logs can be caused by a broken exporter, log filter, proxy bypass, or an outer around advice returning early.

## 13. Annotation Design Rules for Long-Lived APIs

1. **One annotation, one primary semantics.** Avoid vague generic names like `@Magic`.
2. **Names reflect intent**, not internal mechanisms that may change.
3. **Minimal attributes**; safe defaults for sensitive data.
4. **Precise target**, disallowing use in places the resolver does not support.
5. **Appropriate retention** for the metadata-reading tool.
6. **Early validation** for empty operations, conflicting configurations, and illegal combinations.
7. **Clear ordering/precedence** when multiple annotations apply.
8. **Refactor-friendly**: renaming a method/type does not silently drop pointcut coverage.
9. **Do not hide side effects**: annotations carrying retry/transaction/security consequences need docs and tests.
10. **Do not treat markers as proof of enforcement**: always verify the real execution path.
11. **Limit logging**: do not log args/results indiscriminately.
12. **Version metadata** when annotations are used across modules/artifacts.
13. **Do not store invocation context in annotation values**: identity, trace, and deadline belong at runtime.
14. **Control performance** if reflection lookup happens on a hot path; cache immutable metadata with proper scoping.
15. **Check generated/bridge methods and introductions** when tools transform structure.
16. **Test advice under exceptions and async**, not just the happy path.

## 14. Common Misconceptions

1. **"Adding an annotation makes behavior run automatically."** No, annotations are metadata.
2. **"RUNTIME retention means every method is intercepted."** No, it only makes the annotation readable via reflection.
3. **"A JDK proxy intercepts raw target calls."** No, not in the demo's delegation model.
4. **"A method annotation on an interface automatically exists on the implementation method."** No.
5. **"@Inherited applies to all overrides and interfaces."** No, Java's mechanism is limited to class-level superclass inheritance.
6. **"A type-level annotation naturally applies to every method."** Only if the pointcut/resolver specifies it.
7. **"An @Idempotent marker makes side effects idempotent automatically."** No.
8. **"@RequiresPermission is enough to replace real authorization."** No.
9. **"Using @Observed means you cannot accidentally log sensitive data."** Advice must still obey privacy rules.
10. **"Logging results is always helpful."** It can expose secrets or PII.
11. **"An annotation processor is a runtime aspect."** No, it primarily runs at compile time.
12. **"Having two repeatable annotations means advice runs twice."** Depends on the resolver and contract.
13. **"getAnnotation automatically reads through all meta-annotations."** No.
14. **"Same method name means same annotation intent."** Overloads require distinguishing signatures.
15. **"Every weaver handles call/execution like a JDK proxy."** They differ in join point models.
16. **"A class annotation replaces precise method-level annotations."** Depends on goals and rules.
17. **"One passing test proves security on every path."** Negative/bypass paths are needed.
18. **"Static annotations can hold live request context."** Annotation values are not designed for such dynamic data.
19. **"A shared aspect can hold currentMethod/currentUser in fields."** Prone to data races between invocations.
20. **"Renaming an annotation does not affect the build."** Metadata resolvers, generated registries, and binary consumers may depend on the API.

## 15. Self-Check Exercises

**Exercise 1.** A method has `@Observed`, but the caller invokes the target directly instead of going through the proxy. Is the advice guaranteed to run?

**Answer:** No, not in the proxy delegation model. The annotation still exists, but the handler is never entered. Direct weaving might have different coverage; check the specific tool.

**Exercise 2.** Why is `RUNTIME` retention needed for `getAnnotation` in a proxy?

**Answer:** Metadata is stored and readable via reflection while the JVM runs. `SOURCE`/`CLASS` do not provide an equivalent runtime reflection contract.

**Exercise 3.** A method annotation is on an interface. Does direct Java reflection on the implementation method automatically see it?

**Answer:** No. The resolver must read the right interface declaration or apply explicit hierarchy lookup rules.

**Exercise 4.** Does `@Inherited` automatically propagate an annotation on an interface method down to an override?

**Answer:** No. It does not resolve methods/interfaces that way.

**Exercise 5.** If `@Area` is on the class and `@Observed` is on one method, must the unannotated `status()` be observed?

**Answer:** Under the demo policy, no. `Area` only adds a label to methods already selected by `Observed`.

**Exercise 6.** In the demo, why does the exception from `cancel` not arrive at the caller as `InvocationTargetException`?

**Answer:** `invokeTarget` unwraps the cause using `getCause()` and forwards it; the proxy handler does not accidentally leave the reflection wrapper around it.

**Exercise 7.** If multiple labels are needed on the same method, how should metadata be retrieved?

**Answer:** With Java repeatable annotations, consider `getAnnotationsByType` of the appropriate type, not just `getAnnotation` and assuming a single count.

**Exercise 8.** If a method is marked `@RequiresPermission` but has no interceptor, what must be checked?

**Answer:** Check coverage and mandatory policy at build/startup or runtime, along with direct/proxy/self-invocation tests. Never trust an annotation alone for protection.

**Exercise 9.** Why is `logResult=false` a useful default?

**Answer:** Results can contain sensitive information; not logging by default helps reduce the risk of accidental data exposure.

**Exercise 10.** A method returns a `CompletionStage` and advice logs success as soon as the stage is returned. Is the async operation guaranteed to have succeeded?

**Answer:** Not yet. You need to observe completion and asynchronous errors using an appropriate mechanism.

## 16. Conclusion

**Using annotations to express intent for applying behavior** is a useful AOP technique when you want to mark concerns right at the API/method while keeping execution logic in a separate aspect. To do it right:

1. **Define annotations with appropriate Target/Retention/attributes.**
2. **Specify the metadata resolver** for whether it looks up annotations on interfaces, implementations, types, or hierarchies.
3. **Attach pointcuts/advice to join points that can actually be instrumented**, instead of assuming metadata runs on its own.
4. **Preserve contracts** for return values, exceptions, ordering of multiple aspects, and request-local state.
5. **Test negative paths too**: unannotated methods, direct target calls, proxy bypasses, runtime retention, and exceptions.
6. **For mandatory concerns like security/audit, prove enforcement on every path requiring protection**, not just by seeing an annotation in source.

Remember: **annotations declare what should apply; pointcuts and weaving/interception decide where it can apply; advice and policy decide the real behavior.** All three layers must be consistent for annotation-driven AOP to be trustworthy.
