# `this`, `target`, `args`, and Annotation-Based Pointcuts in AspectJ

## 1. Goal: Selecting the Right Join Point and Capturing the Right Context

In Aspect-Oriented Programming (AOP), a **pointcut** determines which join points an aspect will intercept. In AspectJ, beyond choosing the join point kind via `execution()` or `call()`, we often want to constrain **who is executing**, **which object is being called**, **which arguments are passed**, and **which annotations mark the behavior**.

Four related but distinct questions:

- **this(...):** at the join point, which object is currently executing?
- **target(...):** which object is receiving the operation or is the target of the join point?
- **args(...):** what types/values do the arguments passed into the join point have?
- **@annotation(...), @this(...), @target(...), @args(...):** where does annotation metadata reside and how can it be used for matching/binding?

For example, when an `OrderScreen` object calls `service.submit("A-01")`, at the **method call join point**, `this` can be `OrderScreen` (the caller) and `target` is the `service` object (the receiver). At the **method execution join point** of `service.submit()`, `this` and `target` are normally the same `service` object. Confusing these two boundaries leads to non-matching pointcuts or logging the wrong object.

The expressions here use **AspectJ pointcut language syntax**, illustrated with code-style aspects. The content applies to AOP in general and AspectJ semantics, independent of any application framework's interception mechanism.

## 2. Reviewing Join Points, Pointcuts, and Advice

- **Join point:** a point in program flow recognized by AspectJ, such as a method call, method execution, field access, or exception handling.
- **Pointcut designator (PCD):** a building block of an expression selecting join points, e.g., `call(...)`, `execution(...)`, `this(...)`, `target(...)`, `args(...)`.
- **Pointcut:** an expression combining PCDs and logical operators `&&` (AND), `||` (OR), `!` (NOT).
- **Advice:** code running before, after, or around join points selected by a pointcut.
- **Weaving:** integrating advice into corresponding code; AspectJ supports modes such as compile-time, post-compile, or load-time weaving.

Example:

~~~aspectj
pointcut pricedCall():
    call(* PriceService.calculate(..))
    && within(shop.ui..*);
~~~

This is an **illustrative snippet**, assuming type `PriceService` and package `shop.ui` already exist; it is not yet a standalone program. `call(...)` selects calls matching the signature, while `within(...)` restricts **the code location containing the call**. Combining kinded PCDs (`call`/`execution`), scoping PCDs (`within`/`withincode`), and contextual PCDs (`this`/`target`/`args`/annotation) usually makes pointcuts easier to understand, easier to test, and narrows what must be considered during weaving.

### `call(...)` vs. `execution(...)`

| Feature | `call(MethodPattern)` | `execution(MethodPattern)` |
| --- | --- | --- |
| Selected point | Location of the method call instruction | When the method body starts executing |
| Code involved | Caller side | Receiver/implementation side |
| `this()` | Object executing code at the call site; absent in static context | Object executing the instance method body |
| `target()` | Target object of an instance call | Object executing the instance method |
| `args()` | Arguments at the call | Arguments at execution time |
| `@annotation()` | Annotation on the **subject** of the call join point | Annotation on the selected executing method |

At a call join point, `this != target` is possible. At an instance-method execution join point, `this` and `target` are the same object. For join points in a **static context** or static calls with no receiver instance, PCDs requiring a `this`/`target` object may not match; do not use them as a condition intended to cover all static calls.

Distinguish AspectJ's `this(...)` from `this` inside an advice body: in code-style aspects, `this` refers to the aspect instance executing the advice, whereas the `this(...)` PCD constrains the object of the **join point being observed**.

## 3. `this(Type)` and `this(variable)`

**`this(Type)`** selects join points where the currently executing object has a runtime type compatible with `Type`. **`this(variable)`** simultaneously selects by the formal variable's type and **binds the current object** for the advice to use.

~~~aspectj
pointcut uiCalling():
    call(* *(..))
    && within(shop.ui..*)
    && this(shop.ui.OrderScreen);
~~~

This selects calls inside code belonging to `shop.ui..*` when the current object is `OrderScreen`; the example applies only if the corresponding types and package exist.

Binding in a parameterized pointcut:

~~~aspectj
pointcut fromScreen(shop.ui.OrderScreen screen):
    call(* *(..))
    && this(screen);
~~~

When advice receives `screen`, that is the **caller object at the call join point**. It does not automatically mean the receiver of the method being invoked.

Example using execution:

~~~aspectj
pointcut executingOnService(ServiceImpl current):
    execution(* ServiceImpl.*(..))
    && this(current);
~~~

This is an illustrative syntax snippet, which must sit inside an aspect with class `ServiceImpl` present. For an instance method of `ServiceImpl`, `current` is the object running the method. Not every join point has a `this`; placing `this(...)` on a call from `static main()` results in **no match**, even if the call's receiver is an object.

## 4. `target(Type)` and `target(variable)`

**`target(Type)`** selects join points by the runtime type of the target object; **`target(variable)`** passes the target object into the advice.

~~~aspectj
pointcut invokingService(ServiceImpl service):
    call(* Service.send(..))
    && target(service);
~~~

If the caller's variable is declared with type `Service` while the actual object is `ServiceImpl`, `target(service)` can still match and bind the `ServiceImpl` object. Because `target()` is a PCD based on runtime type, do not confuse it with the signature pattern inside `call(...)`.

In the following example:

~~~text
class Ui {
    void render() {
        Service service = new ServiceImpl();
        service.send("hello");
    }
}
~~~

At the **call** of `service.send` in `Ui.render`:
- `this` is a `Ui` instance;
- `target` is a `ServiceImpl` instance;
- `args` is one `String` argument with value `"hello"`.

At the **execution** of `ServiceImpl.send`:
- `this` and `target` are both `ServiceImpl`;
- `args` is still the argument of the execution.

**Note:** the snippet in the text block is only a conceptual model; classes `Service` and `ServiceImpl` will be defined in the complete program below.

### When Are `this` and `target` Not Equal?

They commonly differ on instance method calls issued from **another object**. For calls from a method on the same object, `this` and `target` may coincide. At an instance method's execution join point, they coincide per join point semantics. The difference comes from the **join point kind**, not from a "proxy object" in a particular framework.

## 5. `args(TypePattern...)` and `args(variable...)`

**`args(...)`** inspects argument types/values at a join point. There are two main uses:

1. **Filtering by type:** `args(String)`, `args(int, ..)`, `args(String, *, long)`, etc.
2. **Binding values:** `args(message)`, `args(amount, ..)` when `message`/`amount` is declared with matching types in the pointcut or advice.

~~~aspectj
pointcut oneString(String text):
    execution(* Service.send(String))
    && args(text);
~~~

Here `text` receives the actual `String` argument when advice runs. `args(text)` itself does **not** mean the string must equal the literal `"text"`; that is the formal parameter name. To check specific values, do so inside advice or use a properly designed dynamic condition.

Special wildcards:

| Syntax | Meaning |
| --- | --- |
| `args(String)` | One argument compatible with `String` |
| `args(int, ..)` | First argument compatible with `int`; additional arguments may follow |
| `args(.., String)` | Last argument compatible with `String`; any number of arguments may precede |
| `args(*, String)` | Exactly two arguments; first is anything, second compatible with `String` |
| `args(..)` | No constraint on the argument list |

**`args(...)` is not the same as declared parameters in `execution(...)`.** `execution(void Service.handle(Object))` filters by declared signature, whereas `args(String)` can filter join points where the actual runtime argument is `String` even if the declared parameter is `Object`. For `null`, AspectJ has matching rules based on static types because a `null` value has no runtime class; avoid assuming `null` always matches or never matches every type pattern.

### Binding and Parameter Positions

~~~aspectj
pointcut requestAmount(String orderId, int amount):
    execution(* OrderService.reserve(String, int))
    && args(orderId, amount);
~~~

This is an illustrative code snippet requiring the corresponding types and an enclosing aspect. Binding order must match. If a method takes many arguments, avoid relying on arbitrarily reading `Object[]` and casting by unchecked indices.

When a pointcut uses `||` to combine two branches with bindings, variables must be validly bound across every branch that can match; ambiguous binding expressions may be rejected by the compiler.

## 6. Annotation-Based Pointcuts: Where Does the Annotation Reside?

In AspectJ, the family of PCDs starting with `@` uses metadata declared on methods, types, or the runtime classes of objects/arguments.

| PCD | Inspected Subject |
| --- | --- |
| `@annotation(Trace)` | Annotation on the **subject** of the selected join point, e.g., the method corresponding to `execution(...)` |
| `@within(Trace)` | Code containing the join point is defined inside a type annotated with `Trace` |
| `@withincode(Trace)` | Code containing the join point lies inside a method/constructor marked with `Trace` |
| `@this(Trace)` | Runtime type of the object bound to `this` has annotation `Trace` |
| `@target(Trace)` | Runtime type of the target object has annotation `Trace` |
| `@args(Trace, ..)` | Runtime type of the first argument has annotation `Trace`; more arguments may follow |

`Trace` is merely an illustrative annotation name; each PCD requires an annotation type valid for its target context—for instance, an annotation restricted to `METHOD` cannot annotate a `TYPE`.

**`@annotation`** does not mean "any method called inside an annotated method." That case corresponds to `@withincode`. **`@within`** is also not a substitute for `@target`: one examines where code is defined, while the other examines annotations on the runtime target type. When combined with `call` or `execution`, the difference in the join point's subject location is critical.

### Which `@Retention` Is Needed?

A Java annotation can use `@Retention(SOURCE)`, `@Retention(CLASS)`, or `@Retention(RUNTIME)`:

- If you want to **bind the annotation object** to a variable in advice, `RUNTIME` must be used.
- For `@this`, `@target`, and `@args`, which rely on annotations of runtime types, AspectJ requires `RUNTIME` retention.
- `@annotation`, `@within`, and `@withincode` can match annotations with at least `CLASS` retention in non-binding cases; when binding the annotation value, `RUNTIME` is also needed.
- Annotations are not automatically inherited across overridden methods simply by having the same name. For annotations on types, Java inheritance rules and how pointcuts inspect runtime types must be understood separately.

For clarity and ease of execution, this lesson uses `@Retention(RetentionPolicy.RUNTIME)` for method annotations.

## 7. `@annotation(annotationVariable)`: Filtering and Retrieving Metadata Together

Suppose an annotation has a `value()` attribute:

~~~java
import java.lang.annotation.*;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface TraceOperation {
    String value();
}
~~~

An aspect can obtain the annotation instance itself:

~~~aspectj
pointcut annotatedWork(TraceOperation operation):
    execution(@TraceOperation * *.*(..))
    && @annotation(operation);

before(TraceOperation operation): annotatedWork(operation) {
    System.out.println(operation.value());
}
~~~

The two snippets above are illustrative fragments; they must be placed in appropriate files/blocks and woven with AspectJ to operate. In `execution(...)`, `@TraceOperation` in the method pattern filters methods bearing that annotation; `@annotation(operation)` binds the metadata so advice can read `value()`. You can use `execution(* *.*(..)) && @annotation(operation)` when you want a single annotation filter without repeating the annotation in the signature.

Advantage: annotations express intent at method boundaries, while aspects enforce cross-cutting behavior. However, an annotation is only metadata; it produces no advice by itself without an actually applied pointcut/weaving step.

### Distinguishing Argument Runtime Type from Annotations on Declared Parameters

`@args(TrustedRequest)` states that the **runtime class of the argument object** carries `@TrustedRequest`. It does not mean the **parameter in the method declaration** is annotated with `@TrustedRequest`. This is a fairly common pointcut reading error.

Example:

~~~java
@TrustedRequest
class RequestData {}

void process(RequestData data) {}
~~~

If `@TrustedRequest` is defined with `@Target(TYPE)` and `@Retention(RUNTIME)`, `@args(TrustedRequest)` can match when the runtime argument is `RequestData`. Conversely, placing the annotation on the parameter such as `void process(@TrustedRequest RequestData data)` is metadata **on the formal parameter**; that is not what `@args` inspects. These two illustrative snippets are not standalone compilable.

## 8. Complete Example: `this`, `target`, `args`, and `@annotation` in One Run

The following example uses **code-style AspectJ** (a `.aj` file), selecting a **method call** from a `Demo` object to a `ServiceImpl` object, and then selecting a **method execution** annotated with `@Trace`. Both advice run before the original method, illustrating how `this`/`target` differ on `call` and both receive the service object on `execution`.

### File 1: `Demo.java`

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface Trace {
    String value();
}

interface Service {
    void send(String message);
}

class ServiceImpl implements Service {
    @Trace("dispatch")
    public void send(String message) {
        System.out.println("body:" + message);
    }
}

public class Demo {
    public void run() {
        Service service = new ServiceImpl();
        service.send("hello");
    }

    public static void main(String[] args) {
        new Demo().run();
    }
}
~~~

### File 2: `TracingAspect.aj`

~~~aspectj
public aspect TracingAspect {
    pointcut sendCall(Demo caller, ServiceImpl receiver, String message):
        call(void Service.send(String))
        && within(Demo)
        && this(caller)
        && target(receiver)
        && args(message);

    before(Demo caller, ServiceImpl receiver, String message):
            sendCall(caller, receiver, message) {
        System.out.println(
            "call:this=" + caller.getClass().getSimpleName()
            + ",target=" + receiver.getClass().getSimpleName()
            + ",arg=" + message
        );
    }

    pointcut tracedExecution(
            ServiceImpl receiver, String message, Trace trace):
        execution(void ServiceImpl.send(String))
        && this(receiver)
        && args(message)
        && @annotation(trace);

    before(ServiceImpl receiver, String message, Trace trace):
            tracedExecution(receiver, message, trace) {
        System.out.println(
            "execution:annotation=" + trace.value()
            + ",this=" + receiver.getClass().getSimpleName()
            + ",arg=" + message
        );
    }
}
~~~

### Compile and Run

You need **JDK 17+** and the AspectJ toolset providing **`ajc`** with Java 17 support, along with `aspectjrt.jar` from the same distribution. Place `Demo.java`, `TracingAspect.aj`, and `aspectjrt.jar` in the same working directory to run:

~~~bash
mkdir -p out
ajc -17 -classpath aspectjrt.jar -d out Demo.java TracingAspect.aj
java -cp out:aspectjrt.jar Demo
~~~

The commands above use Linux/macOS syntax. On Windows PowerShell, create the directory with `mkdir out` and use a semicolon in the classpath:

~~~powershell
mkdir out
ajc -17 -classpath aspectjrt.jar -d out Demo.java TracingAspect.aj
java -cp "out;aspectjrt.jar" Demo
~~~

Plain `javac` does **not** compile `aspect` syntax in `.aj` files; `ajc` must see both the Java file containing the selected join points and the aspect during compile-time weaving. `aspectjrt.jar` is also needed at runtime. Do not run plain Java commands without the woven output, as advice will not execute.

**Expected output after successful weaving** (showing only program stdout, excluding compiler messages):

~~~text
call:this=Demo,target=ServiceImpl,arg=hello
execution:annotation=dispatch,this=ServiceImpl,arg=hello
body:hello
~~~

Explanation:

1. `Demo.run()` is an instance method, so the call join point has **this=Demo**. Although the `service` variable is declared as interface `Service`, the real receiver is `ServiceImpl`, so **target(receiver)** matches the runtime type.
2. `args(message)` binds the `"hello"` value at the single argument position.
3. When `ServiceImpl.send()` executes, **this(receiver)** of the execution join point is `ServiceImpl`.
4. `@annotation(trace)` binds the `@Trace("dispatch")` annotation declared on `ServiceImpl.send()`; advice reads `trace.value() = "dispatch"`.
5. Both advice are `before`: the advice at `call` runs before entering `execution`, followed by the body of `send()`.

**Verification limitation:** the code is presented in standard AspectJ syntax and the output is deduced from join point sequencing; the authoring environment lacks the `ajc` command to test-run weaving locally. When practicing, use an AspectJ version compatible with your JDK, verify `ajc -version`, and cross-check actual stdout. In other weaving setups or pointcut styles, join point counts and advice order may vary if the selection set differs.

## 9. Why Is Each Condition in the Example Necessary?

Call pointcut:

~~~aspectj
call(void Service.send(String))
&& within(Demo)
&& this(caller)
&& target(receiver)
&& args(message)
~~~

- `call(...)` selects the call by the **signature at the call site**. In `Demo.run()`, the variable `service` has interface type `Service`, so the `Service.send` pattern fits.
- `within(Demo)` restricts call sites to code defined in `Demo`.
- `this(caller)` binds the object executing the code containing the call.
- `target(receiver)` binds the object actually receiving the call.
- `args(message)` captures the actual argument.

Execution pointcut:

~~~aspectj
execution(void ServiceImpl.send(String))
&& this(receiver)
&& args(message)
&& @annotation(trace)
~~~

- `execution(...)` selects the `ServiceImpl.send` method body.
- `this(receiver)` captures the object running the method body.
- `args(message)` captures the execution's argument.
- `@annotation(trace)` matches only if the subject carries an annotation of the formal variable type `Trace` and binds the annotation instance.

If `Demo.run()` is changed to a static method while keeping `this(caller)`, the call pointcut stops matching because there is no caller object. If the annotation is changed to `SOURCE` retention only, `@annotation(trace)` cannot bind a runtime instance. If the call pattern is changed to another signature, the pointcut may fail to match even though the runtime receiver is still `ServiceImpl`.

## 10. Common Annotation Pointcuts and Suitable Scenarios

### `@this` and `@target`

~~~aspectj
call(* *.*(..)) && @this(ObservedType)
call(* *.*(..)) && @target(ObservedType)
~~~

These illustrative expressions assume `@ObservedType` is an annotation with `@Target(TYPE)` and `@Retention(RUNTIME)`. The first inspects the **runtime class of the party executing the calling code**, while the second inspects the **runtime class of the target object**. At a call join point where caller and receiver objects differ, they can yield different results.

### `@within` and `@withincode`

~~~aspectj
execution(* *(..)) && @within(ObservedType)
call(* *.*(..)) && @withincode(ObservedMethod)
~~~

`@within` inspects annotations on the type **defining the code associated with the join point**; `@withincode` inspects annotations on the **method or constructor enclosing the code location**. For example, use `@withincode` to measure only calls issued from annotated methods, rather than calls targeting annotated methods.

### `@args`

~~~aspectj
execution(* Service.consume(..)) && @args(ObservedPayload, ..)
~~~

If `@ObservedPayload` has `@Target(TYPE)` and `@Retention(RUNTIME)`, the expression above requires the first argument to be an object whose **runtime class** carries that annotation. It does not check annotations on the formal parameter declared in `consume`. With a `null` argument, there is no runtime type from which to read annotations, so `null` is not treated as an annotated object.

### `@annotation`

~~~aspectj
execution(* ServiceImpl.*(..)) && @annotation(Trace)
~~~

Filters method executions in `ServiceImpl` whose subject carries `@Trace`. The form `@annotation(trace)` with a formal variable `Trace trace` is used when advice needs to read attributes. Its strength is clearly expressing intent via annotations. Its weakness is potentially missing unannotated methods and confusing annotation placement on interfaces versus implementations; test against actual join points.

## 11. Combining Pointcuts with Logic and Correct Binding

**AND:** all conditions must hold together.

~~~aspectj
execution(* ServiceImpl.send(..))
&& args(String)
&& @annotation(Trace)
~~~

**OR:** allowed for selecting two groups of join points, but watch binding. In expressions with formal variables, every matchable branch must bind them validly and unambiguously.

**NOT:** excludes unwanted targets, such as preventing an aspect from attaching to logging/aspect classes themselves or internal operations.

~~~aspectj
execution(* shop..*(..)) && !within(shop.instrumentation..*)
~~~

This is an illustrative expression requiring real packages. Do not write overly broad pointcuts like `execution(* *(..))` and rely purely on dynamic type checks across millions of join points; restrict by join point kind, package/type scope, and context whenever possible. This reduces weaving cost and keeps aspect impact easy to trace.

### Pointcuts Are Not Business Data Queries

`args(orderId)` binds the actual ID, yet does not verify access permission for that order. `@annotation(RequiresRole)` can help select methods subject to a policy, yet an annotation or role name alone does not prove the caller has permission for a **specific resource**. Advice must invoke trusted authorization logic with appropriate data if its responsibility is access control.

Similarly, `target(ServiceImpl)` does not confirm "this is the right tenant." Receiver type is only a join point selection criterion, not a replacement for domain invariants.

## 12. Common Errors and How to Diagnose Them

| Error | Symptom | Cause and Fix |
| --- | --- | --- |
| Using `this(ServiceImpl)` at a call from `Demo` | Advice does not run | `this` at call is **Demo**; need `target(ServiceImpl)` for the receiver |
| Using `target(Demo)` on a call to `ServiceImpl` | Does not match | `target` is the destination object |
| Using `this(...)` inside `static main` | Does not match | No `this` instance exists in a static context |
| Using `call(ServiceImpl.send)` when call site declares interface `Service` | May not match | Call site signature is usually `Service.send`; inspect actual signature and use `target(...)` if runtime type is needed |
| Confusing `args(String)` with `execution(...(String))` | Selects wrong join points | `args` inspects runtime argument types/values; `execution` inspects declared signature |
| Using `@args` to find annotations on parameters | Does not match as expected | `@args` checks the runtime type of the **argument** |
| Using `@annotation` to find class annotations | Does not match as expected | Use `@within`, `@this`, or `@target` per intended meaning |
| Annotation has only `SOURCE`/`CLASS` retention while trying to bind at runtime | Does not compile or fails to bind as desired | Use `RUNTIME` for annotations requiring binding |
| Match set too broad | Slow weaving, unexpected advice execution | Add kinded/scoping PCDs and restrict to proper join point kinds |
| Advice missing despite valid code | Running unwoven program or omitted source files | Ensure proper files are compiled/woven and use the right runtime classpath |
| Formal variable declared with wrong type/position | Compile error or wrong filtering | Match types/arguments against `args(...)` and advice signature |
| Logging `args(...)` data indiscriminately | Leaks tokens, personal data | Read/extract only vetted parameters |

To diagnose, check in order: whether the join point is `call` or `execution`; the signature at that point; actual `this`/`target`/`args`; which member or type holds the annotation and with what retention; whether the pointcut was woven into the right code; and whether the advice genuinely applies along the call flow being tested.

## 13. Exercises to Verify Understanding

1. Inside an instance method of `Caller`, there is `api.send("hi")`, where `api` is declared as `Interface` while the actual object is `Impl`: at the call join point, what are `this` and `target` respectively? Write a pointcut selecting only target `Impl`.
2. If that call is moved into a static method, does `this(Caller)` still match? Can `target(Impl)` still match?
3. A method `process(Object x)` receives a runtime `String` object: how does `execution(* process(Object)) && args(String)` differ from `execution(* process(String))`?
4. A method annotated `@Trace` on the implementation but not on the interface: compare `call` and `execution` join points; how can an `@annotation` pointcut be affected?
5. Class `RequestPayload` has `@Sensitive` on the type; the method parameter itself has no annotation. What is the expression `@args(Sensitive, ..)` inspecting?
6. To measure only calls **issued from** methods annotated with `@Audited`, should you consider `@withincode(Audited)` or `@annotation(Audited)`? Explain why.

**Guided answers:** (1) `this=Caller`, `target=Impl`; combine `call(...) && target(Impl)`. (2) `this(Caller)` does not match in a static context; `target(Impl)` can still match an instance call. (3) The signature still takes `Object`, yet `args(String)` can match when the runtime argument is `String`; an execution pattern taking `String` is not equivalent. (4) Annotations sit on the selected member, so you must verify the subject of `call` vs. `execution` rather than assuming they are identical. (5) It checks annotations on the runtime class of the passed value. (6) `@withincode` selects join points located inside the code of an annotated method, whereas `@annotation` selects join points whose subject is annotated.

## 14. Summary of Design Principles

- Start by deciding **`call`** versus **`execution`**, then choose `this`/`target`.
- Use **`this`** for the current executing object, **`target`** for the object receiving the operation, and **`args`** for actual arguments.
- Use **`@annotation`** for annotations on the subject, **`@within`/`@withincode`** for code context, and **`@this`/`@target`/`@args`** for annotations on the runtime type of the corresponding object.
- When values/metadata are needed inside advice, declare **formal variables** with exact types and bind explicitly; for annotation binding, ensure `RUNTIME` retention.
- Include kinded/scoping PCDs to constrain the join point set and avoid overly broad pointcuts.
- Always confirm that join points are genuinely woven and match the scenarios needing measurement/protection.
- Do not use PCDs as replacements for business logic or authorization; runtime information captured is only context for advice to carry out its proper responsibility.

**Conclusion:** `this`, `target`, and `args` describe the **dynamic context of a join point**; annotation-based pointcuts allow selecting and binding metadata according to **where the annotation actually exists**. Understanding the distinction between `call`/`execution` and member/type/argument helps write aspects that are accurate, easy to test, and free from unintended interference.
