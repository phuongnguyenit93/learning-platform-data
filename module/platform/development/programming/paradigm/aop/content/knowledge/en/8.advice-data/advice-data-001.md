# Accessing Signatures and Join Point Descriptions in AOP Advice

> **Learning Objective:** Understand the **join point** descriptive data that an advice can observe: join point kind, **declared signature**, declaring type, name, parameter types, return type, and model-specific metadata; distinguish them from **actual runtime arguments, objects, and execution context**. Know how to leverage this information for tracing, measurement, and diagnostics without confusing a call site with an execution, an interface method with an implementation method, or static descriptive data with per-invocation dynamic data.

## 1. Why Does an Advice Need to Know Where It Stands?

A system has many operations such as `submitOrder`, `refund`, and `cancelOrder`. If an advice only prints a message like "entered method", it is very hard to determine which operation is being observed, especially when there are **overloads** (multiple methods with the same name but different signatures) or groups of classes using identical method names.

Useful logging behavior typically requires structured information:

~~~text
Join point kind:  method execution
Method:           OrderService.submit(String, int)
Target object:    OrderServiceImpl
Arguments:        ["A-17", 2]
Result:           "receipt-A-17"
~~~

In this breakdown:

- **Join point kind, name, and signature** describe the **program element or boundary** that the tool is observing.
- **Target object and arguments** refer to **a specific execution**.
- **Result or exception** is only known after the relevant execution completes, according to the semantics of the advice.
- Other information such as **source location, annotations, caller, and control flow** is available only when the AOP model, runtime environment, and weaving mechanism actually provide it.

This lesson focuses on the question: **"From inside an advice, how do we know what this join point is, and how accurately can we describe it?"** This is foundational knowledge for logging, tracing, technical auditing, duration measurement, and pointcut diagnostics.

## 2. The Place of Join Point Data in AOP

Common components:

| Component | Responsibility | Related Information |
|---|---|---|
| **Join point** | A point/event in the program flow where the AOP model allows interception | Point kind, executing element, context |
| **Pointcut** | A condition that selects a set of join points | May use part of the signature and context for matching |
| **Advice** | Additional behavior executed at the selected join points | May be provided with point descriptive data and runtime data |
| **Aspect** | Organizes pointcuts and advice for a cross-cutting concern | Groups observation or control policies |
| **Weaving** | Combines advice with the program | Determines data accessibility at supported points |

**A signature is not an advice.** A signature describes a program element. **A join point is not a pointcut.** A pointcut is a condition that selects those points. An advice can read the data of a **selected join point**, but it must not be assumed that it automatically sees every activity existing in the system.

A tool that only supports intercepting **method calls through a proxy** does not automatically provide join points for field assignments or constructor calls. You cannot ask to "read the signature of a field-set join point" when the underlying mechanism does not have that join point kind.

## 3. What Is a Signature?

A **signature** is the structural identifying information of a program element at a suitable join point kind. For a Java method, a signature description may contain:

- Method name: `submitOrder`.
- Declaring type: `OrderService`.
- Parameter types: `String`, `int`.
- Return type: `Receipt` or `void`.
- Some declaration attributes such as modifiers, metadata, or type information, depending on the API.
- In some models, a signature object has a specialized type: method signature, constructor signature, field signature, and so on.

Example of a human-readable description:

~~~text
OrderService.submitOrder(String, int):Receipt
~~~

**This is a presentation notation**, not a standard Java expression or mandatory pointcut syntax. Different AOP tools may format signatures differently; a signature object may expose multiple fields instead of just a single string.

### 3.1. Name and Signature Are Not the Same

The two methods below have the **same name** but different parameter type lists:

~~~java
void submitOrder(String id);
void submitOrder(String id, int quantity);
~~~

*These are two illustrative declarations, not a standalone Java program.*

Logging only `submitOrder` will not tell you which overload was executed. When distinction is needed, you should display **declaring type + name + parameter type list**, and include the return type if helpful for readability.

### 3.2. "Java Signature" and "Full Descriptive String" Are Not Completely Equivalent

In Java's declaration/overloading rules, **you cannot overload solely by changing the return type**. A descriptive string for logging may include the return type, modifiers, and annotations, even though those fields **do not necessarily belong to the signature definition used for overloading** in the Java language.

For example:

~~~text
public String find(String id)
~~~

is a richer description than just `find(String)`. When presenting AOP data, distinguish between:

1. **Identity/characteristics of the declared element** according to the language model.
2. **Metadata object** provided by the API/tool.
3. **Descriptive string** constructed by the advice itself for human readability.

## 4. Signature Differs from Runtime Data of an Invocation

Consider the method:

~~~java
String submitOrder(String orderId, int quantity);
~~~

Two executions might be:

~~~text
Call 1: submitOrder("A-17", 2)
Call 2: submitOrder("B-28", 5)
~~~

For the same declared method, **the name and parameter types do not change**. However, the values of `orderId` and `quantity` differ.

| Question | Data Needed |
|---|---|
| What is the name of this method? | Signature/metadata |
| In which type is the method declared? | Declaring type of the signature |
| What type is the second parameter declared as? | Parameter type in the signature |
| What quantity was passed in this call? | **Runtime argument** |
| Which class does the actual implementation object belong to? | **Runtime target/receiver**, if provided by the tool |
| What result did the caller receive? | Return value in an advice with appropriate semantics |
| Which exception was just thrown out of this point? | Exception data in the corresponding advice |

An invocation can share the same signature while having **different arguments**, a **different target object**, **different state**, or being triggered from a **different caller**. You must not log a signature and treat it as a complete record of the runtime event.

### 4.1. Static Metadata and Dynamic Context

Declared signature information is typically **structural** and can be known before an invocation occurs. Runtime data such as actual arguments only exists at that specific occurrence.

However, "structural" does not mean a mechanism is forced to analyze it at compile time. Metadata may be read via reflection at runtime or pre-supplied to the advice during weaving.

## 5. Different Join Point Kinds Have Correspondingly Different Signatures

Not every join point is a method execution.

| Join Point Kind (if supported by model) | Typically Useful Descriptive Information | Example |
|---|---|---|
| **Method execution** | Executed method, name, declaring type, parameter/return types | `OrderService.submit(String)` |
| **Method call** | Call made at a call site, called member | `caller -> service.submit(...)` |
| **Constructor call** | Constructor requested at object creation site | `new Order(String)` |
| **Constructor execution** | Specific constructor currently executing | `Order(String)` |
| **Field get** | Field being read, declaring type, field data type | `Order.status:String` |
| **Field set** | Field being written, declaring type, field data type | `Order.status:String` |
| **Exception handler** | Exception-handling point kind, data may differ from method signature types | `catch` handling boundary if supported by the model |

An AOP model may provide a **field signature**, **constructor signature**, or other descriptor types. You should not force everything into a method signature API.

**Important limitation:** Those are **model-level capabilities**, not a promise that every AOP system supports all of the join point kinds above. When writing advice, first check which point kinds the tool can select, and which descriptor object type is provided at that exact point.

## 6. What Data Groups Does a Join Point Description Usually Contain?

They can be divided by role:

### 6.1. Kind — Join Point Kind

For example: method execution, method call, constructor execution, field get/set. The point kind determines which attributes are meaningful.

### 6.2. Signature — Observed Element

A method signature may contain name, declaring type, parameter types, return type, and modifiers. A constructor signature typically does not have a return type like a regular method. A field signature has the field name and field type.

### 6.3. Source Location — Source Code Position if Provided

Some mechanisms can return the source file and line number associated with the join point shadow or call site. However, this location is **not always available**, and line numbers may be missing or shifted due to builds, generated code, optimizations, or stripped debug metadata.

### 6.4. Target/this/receiver — Involved Objects

Depending on the model, a join point may provide the target object, the currently executing object, or a proxy/representative object. You must not assume those concepts always hold the same reference, especially when proxies or different join point kinds are involved.

### 6.5. Arguments — Arguments at the Occurrence

The argument list or corresponding bindings can reveal the data carried by the call. These values must be distinguished from **declared parameter types**.

### 6.6. Return Value and Exception — Post-Execution Data

Not every advice has access to observe the result. Advice running **before** the original body does not yet have a return value for that call. Advice after normal completion or after an exception can have different data. Around advice may receive a value or error when the continuation/proceed finishes.

**Do not assume a single join point API always contains all of the fields above.** Each point kind and each advice kind may have its own data contract.

## 7. Distinguishing Method Call from Method Execution When Reading Signatures

A line of code can make a call:

~~~java
service.submitOrder("A-17");
~~~

In a model that distinguishes point kinds:

- **Method call join point:** occurs at the **site where the caller invokes the call**.
- **Method execution join point:** occurs when the **target method actually executes**.

Both may describe `submitOrder`, yet the **boundaries** are different. If a tool supports both, advice at the call site and advice at execution may run at different times, with different scopes, and with different source location information.

For example, a method called from two places:

~~~text
CheckoutScreen.checkout()  ──┐
                             ├──> OrderService.submitOrder(...)
BatchImport.run()        ────┘
~~~

There are two different **call sites** that can both reach one method execution on the target side. The same method signature is not enough to tell which caller invoked it; you need the corresponding **call site or context**, if supported by the model.

Therefore, an advice needs to distinguish:

- **Signature of the called element.**
- **Location of the selected join point.**
- **Actual runtime context of the occurrence.**

### 7.1. Calling Through an Interface vs. Executing an Implementation Class

The variable `service` may be declared with type `OrderService`, while the actual object belongs to `OrderServiceImpl`.

A mechanism observing calls on an **interface** may provide the metadata of the interface method, not automatically the `Method` of the implementation class. A mechanism observing execution may define a different way to obtain the method.

That is not a metadata bug: **the two sources describe different boundaries**.

## 8. Complete Java 17 Example: Observing Signatures and Context via Proxy

This example uses Java Dynamic Proxy to demonstrate:

1. Obtaining the `Method` describing the method called through an interface.
2. Reading the name, declaring type, parameter types, and return type.
3. Reading annotations on the interface method.
4. Reading the arguments **of each individual call**.
5. Distinguishing the method's declaring type from the actual class of the target object.
6. Forwarding the call to the business logic and preserving the result.

**This is a standalone Java 17 program using a proxy to simulate an interception boundary; it is not a general-purpose AOP weaving system.** Java Dynamic Proxy does not automatically intercept constructors or field assignments, and does not observe calls that do not go through the proxy.

Save the file **`JoinPointSignatureDemo.java`**:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.Arrays;
import java.util.stream.Collectors;

public class JoinPointSignatureDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    public @interface Tracked {}

    public interface Operations {
        @Tracked
        String submit(String orderId, int quantity);
        String preview(String orderId);
    }

    public static final class OperationsImpl implements Operations {
        @Override
        public String submit(String orderId, int quantity) {
            System.out.println("[business] submit " + orderId
                    + " x" + quantity);
            return "receipt:" + orderId + ":" + quantity;
        }

        @Override
        public String preview(String orderId) {
            System.out.println("[business] preview " + orderId);
            return "preview:" + orderId;
        }
    }

    static String signature(Method method) {
        String parameterTypes = Arrays.stream(method.getParameterTypes())
                .map(Class::getSimpleName)
                .collect(Collectors.joining(","));
        return method.getDeclaringClass().getSimpleName()
                + "." + method.getName()
                + "(" + parameterTypes + "):"
                + method.getReturnType().getSimpleName();
    }

    static Object callTarget(Method method, Object target, Object[] values)
            throws Throwable {
        try {
            return method.invoke(target, values);
        } catch (InvocationTargetException error) {
            throw error.getCause();
        }
    }

    public static void main(String[] args) {
        Operations target = new OperationsImpl();

        Operations observed = (Operations) Proxy.newProxyInstance(
                Operations.class.getClassLoader(),
                new Class<?>[] {Operations.class},
                (proxy, method, values) -> {
                    System.out.println("[point] " + signature(method));
                    System.out.println("[metadata] declaring="
                            + method.getDeclaringClass().getSimpleName()
                            + ", target=" + target.getClass().getSimpleName()
                            + ", tagged="
                            + method.isAnnotationPresent(Tracked.class));
                    System.out.println("[runtime] args="
                            + Arrays.toString(values));

                    Object result = callTarget(method, target, values);
                    System.out.println("[return] " + result);
                    return result;
                }
        );

        System.out.println("[caller] " + observed.submit("A-7", 2));
        System.out.println("[caller] " + observed.preview("B-8"));
    }
}
~~~

Compile and run:

~~~bash
javac JoinPointSignatureDemo.java
java JoinPointSignatureDemo
~~~

**Exact stdout:**

~~~text
[point] Operations.submit(String,int):String
[metadata] declaring=Operations, target=OperationsImpl, tagged=true
[runtime] args=[A-7, 2]
[business] submit A-7 x2
[return] receipt:A-7:2
[caller] receipt:A-7:2
[point] Operations.preview(String):String
[metadata] declaring=Operations, target=OperationsImpl, tagged=false
[runtime] args=[B-8]
[business] preview B-8
[return] preview:B-8
[caller] preview:B-8
~~~

### 8.1. Why Does the Signature Have `Operations`, Not `OperationsImpl`?

The `Method` object in an interface proxy call describes the **method declared on the interface**. Therefore:

~~~text
method.getDeclaringClass().getSimpleName() → Operations
target.getClass().getSimpleName()          → OperationsImpl
~~~

Both results are correct, but they answer **two different questions**. That is why you should not default to using `method.getDeclaringClass()` to conclude the runtime target class.

### 8.2. Why Do the `tagged` Values Differ?

`submit` is marked with `@Tracked` on the interface, whereas `preview` does not have that marker. `@Retention(RUNTIME)` allows reflection to observe the annotation at runtime. If an annotation is placed **only on the implementation method** while the handler still receives the interface `Method`, `method.isAnnotationPresent(...)` may not return the same result.

Another AOP mechanism may define its own annotation lookup rules, so you must check **which element** is being used as the metadata source.

### 8.3. What Does `Arrays.toString(values)` Mean?

`values` holds the actual arguments at the **current invocation**; the `int` argument passes through the reflection mechanism as an appropriate boxed object, so it prints `2`. That is runtime data, not the `int` parameter type in the signature.

In real programs, **you should not blindly print all arguments**: they may contain passwords, tokens, personal data, large payloads, or objects whose `toString()` is expensive or causes side effects. Printing arguments in this example is solely to illustrate the structure.

### 8.4. How Is the Return Value Handled?

The handler invokes the target method and receives the value. `callTarget` unwraps `InvocationTargetException` to rethrow the cause thrown by the target method, if any. In both illustrative calls there are no errors, so the handler prints `[return]` and returns the result.

If the target method **throws an exception**, the `[return]` line in this version will not appear; to record the error path, an appropriate `catch` or `finally` is needed. **The ability to read a signature does not depend on whether the method succeeds**, but result data only exists if the execution boundary actually completes normally.

### 8.5. Scope Limitations of the Example

Java Dynamic Proxy intercepts calls **going through the `observed` object**; it does not automatically intercept all calls to `target` or internal calls on the target. The example therefore illustrates metadata APIs and runtime data, **not proof that any AOP tool can access every join point kind**.

## 9. Second Example: Methods, Constructors, and Fields Have Different Descriptive Forms

When an AOP model supports join point kinds other than methods, the concept of signature changes accordingly. Java Reflection has `Method`, `Constructor`, and `Field` elements; they are **Java metadata sources**, not automatically the join point objects of an AOP engine.

Save the file **`SignatureKindsDemo.java`**:

~~~java
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.Arrays;
import java.util.stream.Collectors;

public class SignatureKindsDemo {
    static final class Ledger {
        private final String code;

        Ledger(String code) {
            this.code = code;
        }

        public String code() {
            return code;
        }
    }

    static String parameters(Class<?>[] types) {
        return Arrays.stream(types)
                .map(Class::getSimpleName)
                .collect(Collectors.joining(","));
    }

    public static void main(String[] args) throws Exception {
        Constructor<Ledger> constructor =
                Ledger.class.getDeclaredConstructor(String.class);
        Method method = Ledger.class.getDeclaredMethod("code");
        Field field = Ledger.class.getDeclaredField("code");

        System.out.println("constructor="
                + constructor.getDeclaringClass().getSimpleName()
                + "(" + parameters(constructor.getParameterTypes()) + ")");

        System.out.println("method="
                + method.getDeclaringClass().getSimpleName()
                + "." + method.getName()
                + "(" + parameters(method.getParameterTypes()) + "):"
                + method.getReturnType().getSimpleName());

        System.out.println("field="
                + field.getDeclaringClass().getSimpleName()
                + "." + field.getName()
                + ":" + field.getType().getSimpleName());
    }
}
~~~

Compile and run:

~~~bash
javac SignatureKindsDemo.java
java SignatureKindsDemo
~~~

**Exact stdout:**

~~~text
constructor=Ledger(String)
method=Ledger.code():String
field=Ledger.code:String
~~~

Here, a constructor is described by class name and parameters, a method by name/parameters/return type, and a field by field name/type. The fact that Java Reflection can read metadata **does not mean** an AOP tool can attach advice to every constructor or field access.

To go from metadata to an AOP event, you need a **join point model supporting that point kind**, a selecting pointcut, and a weaving mechanism operating at the right location.

## 10. Levels of Detail When Printing Signatures

An advice might want to log:

~~~text
submit
submit(String,int)
Operations.submit(String,int)
Operations.submit(String,int):String
public abstract Operations.submit(String,int):String
~~~

Each line has a different level of specificity and length. Choose the level of detail according to the purpose:

- **Short logs:** only the name, or name + declaring type if there is no collision risk.
- **Overload diagnostics:** requires the **parameter types** list.
- **API/type analysis:** include return type, modifiers, or specialized metadata.
- **More stable identification:** may require fully qualified type names, along with module/class loader information when conflicts actually occur.
- **Performance measurement:** avoid building long strings, repeatedly reading annotations, or serializing all arguments on high-frequency execution paths.

A `toString()` string of a join point object may be human-readable, but it is **not necessarily a stable format for parsing**. If an automated tracking system is needed, extract the **individual structured fields** provided by the API and define a consistent schema yourself.

## 11. Simple Type Names vs. Fully Qualified Type Names

In Java:

- `Class.getSimpleName()` returns the short name, such as `String`.
- `Class.getName()` or `getTypeName()` usually contains a fuller description depending on the API, such as `java.lang.String`.
- Names of **arrays**, **nested types**, **anonymous types**, **generated types**, **generics**, and **erased types** have differences that need consideration.

For example, `String` and `java.lang.String` can be two ways of displaying the same type. However, two classes in different packages can both have the simple name `Service`, so a format using only simple names easily causes confusion.

**A human-readable identifier is not automatically a global identifier.** In large systems with multiple modules, class loaders, or generated code, you should design join point identification keys explicitly rather than using a short string as a unique key.

## 12. Declared Parameters, Parameter Names, and Argument Values

Three different kinds of data:

| Data | Example | Source |
|---|---|---|
| **Parameter types** | `String, int` | Declared signature |
| **Parameter names** | `orderId, quantity` | Declared metadata if retained and accessible |
| **Actual argument values** | `"A-7", 2` | Runtime context of the call |

In Java Reflection, `Method.getParameterTypes()` provides parameter types as `Class<?>[]`, while `Method.getParameters()` gives `Parameter` information. **Original parameter names** are not always stored in a readable form: for code compiled with `javac -parameters`, reflection can see the declared names; without that metadata, the API may show synthetic names such as `arg0`.

Therefore, do not build critical policies assuming parameter names are always automatically `orderId`. When data needs to be bound by parameter, check whether the AOP language/tool uses **position, name, type, or another binding mechanism**, and what compilation metadata is required.

### 12.1. Varargs and Arrays

A method declared as `log(String... tags)` is usually represented at the bytecode/reflection level by an array parameter `String[]`. When generating a human-readable description, decide whether to display `String...` or `String[]`, based on the varargs flag and available APIs.

You should not treat those two different display strings as proof of two independent declared methods.

## 13. Generics, Type Erasure, and Bridge Methods

A source-code signature may contain `List<String>`, `T`, or generic bounds; whereas parameter types in bytecode normally undergo **type erasure**.

Illustrative declaration:

~~~java
void send(java.util.List<String> items);
~~~

This is an illustrative declaration. If you only call `Method.getParameterTypes()`, the parameter type may be seen as `java.util.List`. To read declared generic metadata, reflection offers APIs like `getGenericParameterTypes()`, though not all generic information of runtime objects remains available.

**In Java, you cannot declare two overloads that differ only by `List<String>` vs. `List<Integer>`** on the same type in a way that gives two methods the same erasure. Therefore, an AOP identifier based on runtime signatures must not assume that parameterized type arguments always distinguish overloads.

When the Java compiler generates a **bridge method** to preserve polymorphic compatibility with generics/covariant returns, reflection may encounter methods with the `isBridge()` or `isSynthetic()` flag. If an AOP tool observes method-level join points at the bytecode level, check how it handles bridge/synthetic methods to avoid double-counting or misunderstanding the original point.

Do not rely solely on a simple method name as the only condition in systems with generics and complex implementation hierarchies.

## 14. Annotations Are Descriptive Data, but Declaration Location Matters Greatly

An annotation can appear on:

- A type/class.
- An interface method.
- An implementation method.
- A constructor.
- A field or parameter.
- Another element according to `@Target`.

From an advice perspective, the question is not just "is this annotation present?" but also:

> **On which exact element is the annotation being looked up?**

For example, an interface method has `@Tracked`, while the implementation method does not carry that annotation. Java Reflection on the implementation class's `Method` does not automatically yield the same result as on the interface method. An AOP mechanism may have its own metadata combination or lookup rules; these must be stated explicitly.

**Retention** also affects metadata readability. Compile-time annotations do not necessarily exist for `isAnnotationPresent` at runtime. A code/bytecode analyzer may have a different data source than runtime reflection.

### 14.1. Do Not Conflate Class Annotations with Method Annotations

An annotation on a class does not automatically mean every method directly carries that annotation. If a pointcut policy wants to select all methods belonging to an annotated class, it needs an expression matching **class metadata**, not just checking method annotations.

## 15. Modifiers and Accessibility

Metadata can describe `public`, `private`, `static`, `final`, `abstract`, or other attributes, but not every modifier has the same meaning for every element kind.

For example:

- A constructor is not overridden like an instance method.
- A static method is not polymorphically dispatched like an instance method.
- A field having the `final` modifier does not tell you whether a field-read point is woven.
- A `private` method might not be interceptable by a subclass-override proxy mechanism, whereas a direct code-weaving mechanism may have different capabilities.

**Being able to read a signature does not mean being able to intercept behavior.** Java Reflection can return a `Method` for a private method, but an AOP tool using interface proxies does not naturally intercept every private method execution.

Similarly, the ability to use reflection to **access/invoke** an element and the ability to only **read metadata** are different permissions, and may be subject to Java module/access restrictions.

## 16. Source Location: Useful, but Not Always Reliable as an Identity Key

Some join point models allow obtaining the source file, line, or position near the interception point. This is useful for diagnostics:

~~~text
point: method call
called member: OrderService.submit(String)
source: CheckoutScreen.java, line 87
~~~

This is only a **formatting example**, not an actual measurement from a program.

Note the following:

1. Not every point has file/line information.
2. Bytecode may be generated from multiple sources; debug metadata may be stripped.
3. Refactoring or inserting lines can change line numbers without changing business semantics.
4. The same method can be called at many call sites, yet an execution join point does not necessarily provide the caller's source location.
5. Class loaders, code generation, and optimizations can affect the data reported by tools.

Do not use **source code line numbers** as a unique key for long-term audit events. They are suitable for investigation, not as durable business identities.

## 17. Static Part and Dynamic Context of a Join Point

In some AOP models, a join point object may have a **static** descriptive part (*static part*) and a dynamic context for the **execution occurrence**.

Mental model:

~~~text
STATIC PART
    kind
    signature
    source location (if available)
    other structural information
          |
          | reused across many occurrences
          v
DYNAMIC JOIN POINT OCCURRENCE
    current object / target object
    concrete arguments
    invocation context
    result / exception if applicable to the advice kind
~~~

For example, a method execution with the same signature might occur 10,000 times. The engine can reuse the static metadata part and supply dynamic data for each occurrence. However, **do not assume every AOP API exposes a `StaticPart` type or uses the same caching strategy**.

### 17.1. A Static Condition Does Not Mean Runtime Needs No Handling

An engine may analyze signatures upfront and generate interception code. A simple proxy may inspect the method via reflection when invoked. Both approaches can use **structural information**.

Do not confuse the **kind of information** with **when the tool computes that information**.

## 18. A Join Point Name Does Not Equal Business Semantics

A method named `save()` might:

- Save a draft.
- Save a confirmed transaction.
- Save a diagnostic record.
- Send a request to an external system without guaranteeing the final outcome.

If an advice decides policy solely by the name `save`, it may match too broadly. **A signature describes structure**, not guaranteed business meaning or outcome state.

When you need to distinguish "saved successfully", the advice typically must rely on the return contract, exceptions, commit point, or a semantically appropriate event. Runtime data can carry that information, yet you still must choose the right observation boundary.

**Example:** `processAsync()` returns a `Future` normally. The signature has return type `Future`, while the actual work may fail seconds later. An advice reading the signature and seeing the method return does not mean "the work has completed".

## 19. Risks of Logging Raw Arguments and Return Values

Being able to retrieve join point data is a technical capability; **it does not mean you should always log it**.

Risks include:

- Sensitive data: customer information, tokens, secrets, accounts, health data.
- Large or recursive objects: printing an entire object graph consumes excessive resources or causes stack errors.
- `toString()` with side effects or high cost.
- Concurrently mutated data: the log string may not describe a consistent snapshot.
- Excessive log volume on hot paths.
- Internal type names or signatures that should not be exposed outside a trust boundary.

Appropriate practices:

1. Prioritize necessary **structural metadata** such as operation name and join point kind.
2. Define an allowlist of permissible values, masking/redaction, and size limits.
3. Log runtime data only for a clear purpose; avoid arbitrary serialization.
4. Separate technical logs from business decisions and access control checks.
5. Ensure logger failures do not accidentally alter the return value or mask the original exception when observation is expected to be best-effort.

## 20. Metadata, Performance, and Proper Caching

The signature of a `Method` does not change whether the argument is `"A-7"` or `"B-8"`. Therefore, you may consider **caching signature formatting** by an appropriate metadata key, within the proper lifecycle and class loader scope.

However, **arguments, receivers, and results** change per invocation and must not be stored in a cache keyed only by method name.

Example strategy:

~~~text
During preparation / upon first seeing a method:
    build the signature description string
    cache by an appropriate Method identifier

On each join point occurrence:
    retrieve the cached signature
    read the actual arguments for this call
    execute advice according to policy
~~~

This is pseudocode, not a mandatory algorithm. In programs with **multiple class loaders or hot reload**, a cache may need a lifecycle policy to avoid holding class references indefinitely.

**Avoid premature optimization:** caching should be measured; do not add complexity if the primary cost comes from logging I/O, serialization, or state lookups.

## 21. Distinguishing Available Information in Before, After, and Around Advice

| Advice Kind | What Information Can Be Expected? | What Should Not Be Assumed |
|---|---|---|
| **Before** | Join point metadata and input context if available | Already knowing the return value of an operation that has not run yet |
| **After-returning** | Metadata and normal completion result if provided by the mechanism | Every normal return is a business success |
| **After-throwing** | Metadata and exception exiting the boundary if provided by the mechanism | Every exception caught inside the method exits |
| **After/finally** | Metadata and termination information per the tool's semantics | Always having both a return value and an exception in a single exit |
| **Around** | Metadata, entry context, and result/exception from the continuation if invoked | `proceed` always calls the original directly or is only ever called once |

Some mechanisms grant access to a join point object inside advice via a bound parameter; others provide a context object or another API. You cannot deduce exact syntax purely from AOP concepts.

### 21.1. Proceed and Join Point Data

In around advice, `proceed` or an equivalent continuation represents the **next execution step in the chain**. It may pass through other advice before reaching the original target. If around advice does not proceed, the return/exception data seen by the caller may reflect a **substitute result**, not the original business result.

If the mechanism allows replacing arguments when continuing, you must distinguish **arguments at entry**, **arguments passed downward**, and **arguments seen by inner advice**. There is no universal contract across all tools.

## 22. Points of Caution with Multiple Aspects

If two aspects observe the same join point, they can both read the signature and arguments, yet:

- Execution order may differ.
- Outer around advice may short-circuit, preventing the original code or inner advice from running.
- Around advice may alter the return value or exception according to policy.
- Dynamic conditions may change the selected point set per invocation.
- Business code may complete normally while business state indicates failure.

**Identical signature metadata does not guarantee two advice see an event with the same final outcome.** You must explicitly state the boundaries and advice ordering when interpreting logs.

## 23. Common Mistakes When Accessing Signatures and Join Points

### 23.1. Printing Only the Name and Omitting Declaring Type and Parameters

Risk: logging `submit` does not distinguish two overloads or two different classes.

**Fix:** define a format containing enough fields to disambiguate.

### 23.2. Equating Declaring Type with Runtime Target

Risk: metadata comes from the `Operations` interface, yet the log claims "executing object is Operations".

**Fix:** read the **declaring type** field and the **runtime object** field separately, if the tool provides them.

### 23.3. Treating Argument Values as a Fixed Part of the Signature

Risk: using the same signature `pay(String,int)` to assume every call is VIP or has the same amount.

**Fix:** distinguish static metadata from per-execution context.

### 23.4. Treating Strings from `toString()` as an API Contract

Risk: formatting changes across versions or models; log parsers break.

**Fix:** access structured fields and define your own schema/log format.

### 23.5. Assuming an Interface `Method` Carries Every Annotation from the Implementation

Risk: reading annotations from the wrong source and mistakenly excluding join points.

**Fix:** clearly identify the metadata element and check the lookup rules of the mechanism in use.

### 23.6. Assuming Readable Reflection Metadata Means AOP Can Intercept It

Risk: reading a `Field` or constructor via Reflection and concluding the current proxy tool supports field/constructor join points.

**Fix:** check the join point model, pointcut, weaving scope, and runtime path.

### 23.7. Treating Source Location as a Stable Identifier

Risk: editing files, recompiling, or stripping debug info changes file/line numbers.

**Fix:** use source location for diagnostics, not as a unique business key.

### 23.8. Logging All Arguments or Return Values

Risk: leaking sensitive data, producing massive logs, `toString` side effects.

**Fix:** redaction, allowlists, length limits, and performance impact checks.

### 23.9. Treating Method Return Time as Completion Time of an Entire Async Task

Risk: advice logs `SUCCESS` when it has only received a handle to work still in progress.

**Fix:** observe the task's actual completion event if that is the true goal.

### 23.10. Using Metadata to Replace Authorization Checks

Risk: assuming a method named `authorized*` means the user has already been authorized.

**Fix:** security policies must rely on trusted boundaries and actual authorization data; signatures only help identify operations.

## 24. Practical Workflow When Designing Signature-Reading Advice

1. **Define the goal:** logging, audit, metrics, or pointcut diagnostics?
2. **Choose the join point kind:** method call, execution, constructor, field, etc.; verify whether the model supports it.
3. **List required metadata:** kind, declaring type, member name, parameter types, return type, annotations, location if available.
4. **List required dynamic context:** receiver/target, arguments, result/exception, correlation ID.
5. **Determine when data is available:** before, returning, throwing, finally, or around?
6. **Identify metadata source:** interface, implementation, call site, or specialized signature object?
7. **Design the format:** prefer structured, stable fields and avoid relying on default strings.
8. **Design sensitive-data handling:** do not print all raw arguments; enforce length limits and masking.
9. **Test overloads/generics/proxies:** are same-named points with different types distinguished?
10. **Test success/failure paths:** are returns/exceptions preserved and business logic left unchanged?
11. **Test interception scope:** is the method called through a proxy or directly, and is the point within weaving scope?
12. **Measure overhead:** cache structural metadata if needed; never cache runtime values as fixed data.
13. **Document limitations:** which data is supported, and which cannot be obtained in the current model.

A good advice does not just "print the method name"; it **knows which boundary that name reflects, how far it can be trusted, and which runtime data must never be inferred from the signature**.

## 25. Self-Check Exercises

### Exercise 1. Name and Signature

Two methods `send(String)` and `send(String,int)` share the same name. If a log only prints `send`, what data is missing to distinguish the overloads?

**Answer:** you need the list of **declared parameter types** (and usually the declaring type to distinguish classes). Return type can help when describing it, but overloading is not determined solely by return type.

### Exercise 2. Interface and Target Class

An advice using an interface proxy obtains `method.getDeclaringClass().getSimpleName()` as `Operations`; the target object is `OperationsImpl`. Do these two values contradict each other?

**Answer:** no. One value describes **where the reflected method is declared**, while the other is the **runtime object's class**.

### Exercise 3. Static vs. Dynamic

The same method `pay(String,int)` is called as `pay("VIP",120)` and then `pay("NORMAL",120)`. Which data can be reused between the two calls?

**Answer:** name, declaring type, parameter types, and return type can remain the same; the **tier value** differs and must be read on each invocation if policy depends on it.

### Exercise 4. Annotation Metadata

An annotation is placed on the implementation method, but the advice inspects the interface's `Method`. Can you conclude the annotation will definitely be present?

**Answer:** no. You must identify which element is queried and the metadata lookup rules; reflection on an interface method does not automatically inherit every annotation of the implementation method.

### Exercise 5. Generic Signatures

Does `getParameterTypes()` for a parameter declared as `List<String>` necessarily return an independent runtime type named `List<String>`?

**Answer:** no. Type erasure and reflection APIs affect representation; `getGenericParameterTypes()` can read declared generic metadata when retained, but does not turn type arguments into runtime types that distinguish overloads.

### Exercise 6. Constructors and Fields

Java Reflection can find `Constructor` and `Field`. Can you conclude that the current AOP tool intercepts all constructor executions and field sets?

**Answer:** no. The ability to read Java metadata differs from an AOP tool's supported **join point kinds** and **weaving scope**.

### Exercise 7. Source Location

An interception point is recorded at line 87 today, and tomorrow refactoring moves it to line 95. Does that necessarily mean two different business operations?

**Answer:** no. Source line numbers are helpful for diagnostics, not as stable semantic identifiers.

### Exercise 8. Exceptions

An advice runs before the `submit` method. Can it know in advance the actual exception the method will throw later solely by reading the `throws` signature?

**Answer:** no. The list of **declared** exception types (if any) is metadata; the **actual** exception occurring in an execution is only known when the error path arises and is observed.

### Exercise 9. Async Results

A method has a signature returning `CompletionStage<Result>`. An advice reads the signature and sees the method return normally. Can it log "the final work succeeded"?

**Answer:** no. Method return and asynchronous task completion are two different milestones; you need to observe the completion result at the proper boundary.

### Exercise 10. Logging Data

Why is printing `Arrays.toString(args)` in every advice not a safe production policy?

**Answer:** arguments can contain sensitive data, large payloads, or objects whose `toString()` causes side effects. You need an allowlist of permissible fields, masking, size limits, and cost measurement.

## 26. Summary

- **Signature** describes the **declared element or structural boundary** associated with a join point: name, declaring type, parameter types, return type, and other metadata when provided by the model.
- **Join point description** can be broader than signature, including point kind, source location, target/receiver, arguments, and relevant context.
- **Actual arguments, objects, results, and exceptions** belong to **a single execution**, not immutable traits of the signature.
- **Method call and method execution** can carry the same member name yet are **two different boundaries**; call site information cannot be automatically inferred from an execution signature.
- Java Reflection can read **`Method`/`Constructor`/`Field`**, but reading metadata **does not mean an AOP tool intercepts every join point kind**.
- Pay attention to interface vs. implementation, overloads, annotation retention, generic erasure, bridge methods, varargs, modifiers, and source location.
- When using metadata in advice, design a stable log format, control sensitive data and cost, and do not infer business status from a method name.
- **Pointcut, join point kind, weaving, and runtime path** still determine which data can actually be observed at a given point.

**Most important sanity check:** *"Does this information describe a program element, a join point location, or a value from the current execution — and does the AOP mechanism actually provide it at the boundary I chose?"*
