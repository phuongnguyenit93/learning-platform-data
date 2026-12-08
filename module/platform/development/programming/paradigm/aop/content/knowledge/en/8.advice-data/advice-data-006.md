# Reading Annotations and Related Configuration Data in AOP Advice

In **Aspect-Oriented Programming (AOP)**, *advice* is additional behavior executed at **join points** selected by a *pointcut*. Beyond method names, arguments, target objects, and execution results, an advice may need to read **annotations** or **configuration data** to know *why a policy applies to that point* and *how that policy must be applied*.

For example, many business methods need auditing, yet each method requires a different event name or logging level. Instead of writing custom audit logic inside each method, annotations can be used to declare metadata:

```java
// Illustrates the idea; not a standalone Java file.
@AuditEvent(name = "document.published", includeResult = false)
String publish(String documentId);
```

An advice triggered at matching methods can read this metadata to determine the **event name** and **whether recording result details is allowed**. Meanwhile, a separate configuration source can enable/disable auditing for certain operations, set record size limits, or choose where events are emitted.

**Key takeaway:** An annotation is *metadata declared in code*, configuration is a *source of supplementary policies/values*, and advice is *where that data is used to carry out behavior*. The three are related but not synonymous. The presence of an annotation in code **does not automatically** cause an advice to run; the AOP mechanism still needs a matching pointcut, access to metadata, and actual application of the advice onto the execution path.

> This lesson covers **general AOP**, including foundational concepts and advanced Java limitations. Java Reflection is used to explain how annotations are read, while rules combining annotations with configuration are constructed explicitly. No single pointcut language, configuration precedence order, or automatic annotation-reading mechanism is mandatory across all AOP tools.

## 1. What Roles Do Annotations and Configuration Play in Advice?

An auditing aspect may need four groups of data:

| Data Group | Example | Role |
| --- | --- | --- |
| **Static join point metadata** | Method `publish(String)`, declaring type | Identifies the intercepted point |
| **Annotations on code** | `@AuditEvent(name="document.published")` | Describes the intent/policy of the API |
| **Related configuration** | `audit.enabled=true`, excluded operations list | Adjusts policy without modifying audit logic |
| **Invocation context** | `documentId`, result, exception, trace ID | Supplies dynamic data for the advice to process |

These sources have different lifecycles:

- Annotations normally belong to compiled classes/methods/parameters. Changing this metadata usually requires changing code and rebuilding/reloading the corresponding component.
- Configuration can be loaded from files, environment variables, config stores, or startup values; dynamic refresh capability is an implementation feature, not automatic.
- Arguments/results/exceptions are **per-invocation** data.
- Certain context data is tied to a thread/task and does not automatically propagate across asynchronous boundaries.

**Being able to read an annotation** does not guarantee the aspect is **activated**. **Being able to read configuration** does not guarantee the outcome is **business-safe**. Both still require selection rules, execution, and testing.

## 2. Distinguishing Annotation-Based Pointcuts from Advice Reading Annotations

Two tasks are very easily confused:

**A. Selecting join points using annotations.** A pointcut can express the idea "select only methods marked with annotation X", if the AOP mechanism supports annotation matching at that join point kind.

**B. Reading annotation values inside advice.** After the call is selected, the advice reads attributes such as `name`, `includeResult`, or `level` to know how to proceed.

```text
Source code
  @AuditEvent(name = "document.published")
  publish(String id)
       |
       +--> Pointcut: should this method be selected?
                    |
                    +--> Advice: read name, includeResult ...
                                  |
                                  +--> Audit sink / metric / tracing
```

A pointcut can select by **method name/signature** while the advice reads annotations as optional data. Conversely, an annotation-based pointcut can perform filtering before the advice runs. Which mechanism is more efficient and accurate depends on the engine.

If the pointcut is too broad and the advice checks the annotation itself and skips the operation, the advice **still gets invoked** on every broadly selected join point, incurring overhead and risk. If the pointcut matches by annotation while the advice looks up the annotation at a different metadata location, the pointcut can match while the advice reads `null`.

### Example of Metadata Lookup Location Mismatch

- The call point is written against an **interface method carrying an annotation**.
- The implementation overrides that method **without repeating the annotation**.
- The engine passes the implementation's `Method` to the advice.
- The advice calls only `implementationMethod.getDeclaredAnnotation(...)`.

In that case, the advice may receive `null` even though the annotation exists on the interface method. This is a **metadata resolution rule** issue, not proof that the annotation disappeared from source code.

## 3. What Actually Is a Java Annotation?

An annotation is metadata attached to program elements. You define an annotation type using `@interface`:

```java
// Illustrative declaration, placed in an appropriate type scope.
@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.TYPE, ElementType.METHOD})
@interface AuditEvent {
    String name();
    boolean includeResult() default false;
}
```

This is an illustrative declaration snippet; **it omits imports for annotation APIs and has no `main()`**.

Important details:

- `@Retention` decides how long the annotation is kept. `RUNTIME` lets Reflection read it while the program runs.
- `@Target` specifies where the annotation can be attached—such as class, method, parameter, field, or type-use depending on declaration.
- `name()` is a required element: usages of the annotation must supply a value.
- `includeResult() default false` has a default value when omitted explicitly.
- An annotation is **metadata**, not a function call, interceptor, or aspect registration.

Annotation elements can have Java-permitted types such as primitives, `String`, `Class`, enums, annotations, and arrays of valid types; an annotation element cannot be declared as an arbitrary business object. Annotation values are determined by Java declaration/compilation mechanisms, not arbitrary expressions evaluated per invocation.

### `SOURCE`, `CLASS`, and `RUNTIME`

| Retention | Main Characteristic | Readable by Normal Runtime Reflection? |
| --- | --- | --- |
| `SOURCE` | Metadata intended for source-level processing | No |
| `CLASS` | Written into class files, not required to be kept by the JVM for runtime Reflection | No, under standard runtime Reflection |
| `RUNTIME` | Retained so it can be retrieved via Reflection at runtime | Yes, at supported elements |

**Note:** An AOP tool applying compile-time weaving or bytecode analysis can use `CLASS` metadata differently from runtime Reflection. Therefore, the question "can the annotation be read?" must be paired with **"read by which mechanism, and at which stage?"**.

## 4. Reading Annotations from `Method` via Reflection

Java provides `java.lang.reflect.Method` and corresponding annotation APIs:

```java
// Illustrative snippet placed where a Method variable `method` exists.
AuditEvent direct = method.getDeclaredAnnotation(AuditEvent.class);
AuditEvent visible = method.getAnnotation(AuditEvent.class);
Annotation[] allDirect = method.getDeclaredAnnotations();
```

These APIs serve different goals:

- `getDeclaredAnnotation(AuditEvent.class)`: gets the annotation declared directly on this element, or `null`.
- `getAnnotation(AuditEvent.class)`: searches for the annotation under `AnnotatedElement` API semantics; note that inherited annotation rules apply only in cases specified by Java.
- `getDeclaredAnnotations()`: lists annotations declared directly.
- `getAnnotationsByType(...)`: useful when an annotation is declared as **repeatable**, with appropriate container/inheritance semantics.
- `getParameterAnnotations()`: reveals annotations attached to each formal parameter of the method.
- `getAnnotatedReturnType()`: API for **type-use** annotation metadata on the return type, different from annotations placed directly on the method.

Once you have an annotation instance:

```java
if (direct != null) {
    String eventName = direct.name();
    boolean includeResult = direct.includeResult();
}
```

That shows how to read **metadata**, saying nothing about which join points trigger advice. Production code must decide how to handle missing annotations or values incompatible with policy.

### Method Annotations Differ from Parameter Annotations

```java
// Conceptual example, not a standalone Java file.
@AuditEvent(name = "document.saved")
void save(@Sensitive String secret, String publicId);
```

`@AuditEvent` is on the **method**; `@Sensitive` is on a **parameter**. Calling `method.getAnnotation(AuditEvent.class)` will not automatically read `@Sensitive`. To see which parameter must be hidden, read `method.getParameterAnnotations()` or other metadata matching the exact `@Target` and `@Retention`.

Parameter variable names, parameter annotation metadata, and **runtime argument values** are also three distinct pieces of data. A parameter marked sensitive does not mean advice is allowed to print its value to logs.

## 5. Annotations on Interfaces vs. Implementations

In proxy-based AOP, calls typically pass through an interface. With Java Dynamic Proxy, the `InvocationHandler` receives a `Method` from the proxy interface. However, the executing logic lives in the **implementation object**, which may carry different annotations.

```java
// Illustrative code, missing annotation declaration.
interface DocumentApi {
    @AuditEvent(name = "api.publish")
    String publish(String id);
}

class DocumentService implements DocumentApi {
    @Override
    @AuditEvent(name = "service.publish")
    public String publish(String id) {
        return "done:" + id;
    }
}
```

Annotations in the two locations can carry different meanings:

1. **Interface method:** metadata of the API contract.
2. **Implementation method:** metadata of a concrete implementation.

An advice should adopt a clear rule, for example:

- Prefer the annotation directly on the **implementation method** if present.
- If absent, fall back to the annotation on the **interface method**.
- If absent on both, consider a **class** annotation or default configuration if that is the design contract.

This is an **application-defined rule**, not an "annotation precedence rule" built into Java or every AOP engine. Systems can choose the interface as the primary source to protect contracts rather than letting implementations override them.

### Getting the Implementation `Method` Properly

Given `Method interfaceMethod` and `Object target`, a simple approach for public methods:

```java
Method implementationMethod = target.getClass().getMethod(
        interfaceMethod.getName(),
        interfaceMethod.getParameterTypes());
```

`getMethod(...)` looks up a public method matching the name and parameter type list, including inherited public methods. This is convenient for interface proxies in simple examples. However, general-purpose code must account for non-public methods, hidden classes, bridges, generic erasure, covariant returns, module access, and the same signature appearing across multiple hierarchy levels.

**Not every implementation method can be retrieved with `getDeclaredMethod(...)` on the concrete class.** A method may be inherited from a superclass; `getDeclaredMethod` checks only methods declared directly on the queried class.

## 6. Are Method Annotations Automatically "Inherited" When Overridden?

**Do not assume annotations placed on a method in a superclass/interface automatically appear on the overriding method.**

In Java, `@Inherited` creates an inheritance lookup mechanism only for **class annotations**, according to rules applying to superclasses; it **does not cause annotations on methods or interfaces to be automatically inherited onto overriding methods**.

Example:

```java
// Illustrative example:
class Parent {
    @AuditEvent(name = "parent.work")
    public void work() { }
}

class Child extends Parent {
    @Override
    public void work() { }
}
```

Even though `Parent.work` is annotated, querying annotations directly on `Child.work` can return `null`. An AOP library can implement its own rule searching upward through superclass or interface methods; **that is resolver/tool behavior**, not Java copying annotations onto overrides.

### Rules for Class-Level Annotations

If an annotation type is itself marked with `@Inherited` and attached to a parent class, `Class.getAnnotation(...)` on a subclass can see that annotation when the subclass does not declare the same annotation, per Java rules. However:

- This does not apply in the same way to method annotations.
- It does not automatically propagate from an annotation on an interface to an implementing class via `@Inherited`.
- `getDeclaredAnnotation(...)` on the subclass still examines only annotations **declared directly**.
- A custom resolver can decide to behave differently and must have tests for that choice.

**Conclusion:** Always identify where metadata is attached and where the advice reads it. "An annotation exists somewhere in the hierarchy" does not mean "Reflection on the current method automatically returns the annotation."

## 7. Annotations on Classes, Methods, Parameters, and Return Types

In a large system, the same concern can exist at multiple levels:

| Declaration Site | Example Meaning | Notes |
| --- | --- | --- |
| **Class/type** | Default auditing for all operations of a service | Easily too broad; needs exclusion mechanisms |
| **Method** | Event name, log level, whether to record result | More specific, though can differ on overrides |
| **Parameter** | Which data is sensitive, role of each argument | Metadata differs from runtime values |
| **Return type-use** | Constraints on output data | Must use proper type-use reflection APIs |
| **Repeatable annotations** | Multiple policies on the same element | Requires `@Repeatable` and appropriate reading APIs |

Example of a class with a default and a method overriding metadata:

```java
// Conceptual code: assumes the annotation type permits @Target(TYPE, METHOD).
@AuditEvent(name = "default.operation")
class ReportService {
    @AuditEvent(name = "report.export", includeResult = false)
    public String export(String id) {
        return "exported:" + id;
    }

    public String status() {
        return "READY";
    }
}
```

A resolver may choose **method-level overrides class-level**. However, if the requirement is "operations without an annotation must not be audited", then **you should not automatically fall back to the class default**. Express the intended policy explicitly rather than inferring it from annotation placement.

### Missing Annotations Are a Normal Case

`getAnnotation(...)` can return `null`. Advice needs to decide:

- **Do not apply behavior** if the annotation is missing.
- **Use class default**.
- **Use configuration default**.
- **Report a configuration error** if metadata is mandatory yet absent.

Do not blindly call `tag.name()` when `tag == null`. A `NullPointerException` from advice can cause business operations to fail even when the target had no errors.

## 8. Reading Related Configuration Data: Where Should It Live?

Annotations are often convenient for expressing **stable API intent**, whereas configuration suits values that can change per environment or deployment, such as:

- Enabling/disabling an observability policy.
- Selecting the log/audit sink or emission scope.
- Thresholds on recorded event size.
- Lists of excluded operations.
- Metric/tracing sampling rules.
- Mapping event names to categories managed by operations teams.

However, "external configuration" does not mean reading a file inside every advice execution. You can **load a configuration snapshot into memory**, supply it via a configuration service, or read from the environment at a defined time.

### Sample Data Flow

```text
Annotation on method/class         External configuration
    |                                   |
    +------ metadata resolver           |
                    |                   |
                    +--- policy merger -+
                               |
                         ResolvedPolicy
                               |
                      Advice at join point
                               |
                        Audit/metric/tracing
```

The **annotation reader** should be responsible for locating metadata. The **configuration provider** supplies validated values. The **policy resolver** merges them and applies precedence rules. The **advice** uses the final policy to perform behavior with a clear contract. Separating responsibilities this way makes code testable and prevents a single interceptor from having to understand every configuration source type.

## 9. Defining Metadata and Configuration Precedence

There is no universal precedence order. A design policy might be:

1. **Global safety configuration:** disables a concern, restricts recordable data, or lists forbidden operations.
2. **Annotation on implementation method:** tailors behavior specific to the implementation.
3. **Annotation on interface method:** expresses the API contract.
4. **Annotation on class:** default for a group of methods.
5. **Internal default:** explicit behavior when no source provides a value.

In another system, the API contract might **forbid implementations from overriding** part of a security configuration. Precedence is therefore not purely technical; it expresses policy ownership.

### Conflict Example

```text
Interface method: @AuditEvent(name = "api.operation")
Implementation:   @AuditEvent(name = "impl.operation")
Class:            @AuditEvent(name = "class.default")
Config:           audit.enabled = false
```

If enable/disable config takes precedence, the advice **does not log an audit** regardless of what event name the annotations specify. If `enabled=true` and the implementation method has an annotation, the resolver can pick `impl.operation`. Yet this policy is a **published design choice**, not something deducible from Java annotations alone.

### Do Not Merge by Accident

Avoid constructs like:

```java
// Pseudocode illustrating an ambiguous choice.
String name = methodTag != null ? methodTag.name()
            : classTag != null ? classTag.name()
            : externalConfig.get("name");
```

You must answer: does `name=""` mean "use default value" or "an empty event name is valid"? Does `null` mean missing, read failure, or intentional disable? A configured Boolean `false` is a real `false`, not "no configuration". Precedence must be expressed as a tested rule, not based on undefined truthiness or empty strings.

## 10. Runnable Java 17+ Example: Advice Reading Annotations and Configuration

The example below uses **Java Dynamic Proxy** as a minimal interception mechanism. It combines:

- `@AuditTag` annotations on **interface methods**, **implementation methods**, and the **implementation class**.
- A `Map<String,Boolean>` configuration controlling enable/disable at the method boundary.
- A resolver with precedence: **implementation method → interface method → implementation class**.
- Advice reading `value()` and `includeResult()` to decide audit details.
- Success and failure paths, forwarding the original exception.

This is a **standalone Java SE exercise**, not an implementation of a full AOP pointcut language. The handler is invoked by the proxy for interface calls; policy selection happens inside the handler. Other AOP mechanisms can filter annotations right at the pointcut before advice runs.

Save the entire code as **`AnnotationAdviceDemo.java`** using UTF-8:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.Map;

public class AnnotationAdviceDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target({ ElementType.TYPE, ElementType.METHOD })
    @interface AuditTag {
        String value();
        boolean includeResult() default false;
    }

    interface Operations {
        @AuditTag("api-publish")
        String publish(String id);

        @AuditTag("api-execute")
        String execute(String id);

        String status();

        String ping();
    }

    @AuditTag("class-default")
    static final class OperationsImpl implements Operations {
        @Override
        @AuditTag(value = "impl-publish", includeResult = true)
        public String publish(String id) {
            System.out.println("target publish " + id);
            if ("bad".equals(id)) {
                throw new IllegalArgumentException("bad id");
            }
            return "PUB:" + id;
        }

        @Override
        public String execute(String id) {
            System.out.println("target execute " + id);
            return "EXEC:" + id;
        }

        @Override
        public String status() {
            System.out.println("target status");
            return "READY";
        }

        @Override
        public String ping() {
            System.out.println("target ping");
            return "PONG";
        }
    }

    static AuditTag resolveAnnotation(
            Method interfaceMethod, Object target) throws Exception {
        Method implementationMethod = target.getClass().getMethod(
                interfaceMethod.getName(),
                interfaceMethod.getParameterTypes()
        );

        AuditTag tag =
                implementationMethod.getDeclaredAnnotation(AuditTag.class);

        if (tag == null) {
            tag = interfaceMethod.getDeclaredAnnotation(AuditTag.class);
        }

        if (tag == null) {
            tag = target.getClass().getDeclaredAnnotation(AuditTag.class);
        }

        return tag;
    }

    static Object invoke(Method method, Object target, Object[] args)
            throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException wrapped) {
            throw wrapped.getCause();
        }
    }

    static Operations withAdvice(
            Operations target, Map<String, Boolean> enabledByMethod) {
        return (Operations) Proxy.newProxyInstance(
                Operations.class.getClassLoader(),
                new Class<?>[] { Operations.class },
                (proxy, method, args) -> {
                    AuditTag tag = resolveAnnotation(method, target);

                    boolean enabled = enabledByMethod.getOrDefault(
                            method.getName(), true
                    );

                    if (!enabled || tag == null) {
                        return invoke(method, target, args);
                    }

                    System.out.println("[audit:before] " + tag.value());

                    try {
                        Object result = invoke(method, target, args);

                        String line = "[audit:after] " + tag.value();
                        if (tag.includeResult()) {
                            line += " result=" + result;
                        }

                        System.out.println(line);
                        return result;
                    } catch (Throwable error) {
                        System.out.println(
                                "[audit:error] " + tag.value() + " "
                                + error.getClass().getSimpleName()
                                + ":" + error.getMessage()
                        );
                        throw error;
                    }
                }
        );
    }

    public static void main(String[] args) {
        Operations target = new OperationsImpl();

        // Configuration disables auditing for status while keeping business behavior active.
        Map<String, Boolean> config = Map.of("status", false);
        Operations service = withAdvice(target, config);

        System.out.println("caller " + service.publish("P-1"));
        System.out.println("caller " + service.execute("E-2"));
        System.out.println("caller " + service.status());
        System.out.println("caller " + service.ping());

        try {
            service.publish("bad");
        } catch (IllegalArgumentException error) {
            System.out.println("caller error " + error.getMessage());
        }
    }
}
```

Compile and run with **JDK 17 or higher**:

```bash
javac -encoding UTF-8 AnnotationAdviceDemo.java
java AnnotationAdviceDemo
```

**Exact standard output:**

```text
[audit:before] impl-publish
target publish P-1
[audit:after] impl-publish result=PUB:P-1
caller PUB:P-1
[audit:before] api-execute
target execute E-2
[audit:after] api-execute
caller EXEC:E-2
target status
caller READY
[audit:before] class-default
target ping
[audit:after] class-default
caller PONG
[audit:before] impl-publish
target publish bad
[audit:error] impl-publish IllegalArgumentException:bad id
caller error bad id
```

### 10.1. Why Does `publish` Pick the Implementation Metadata?

`publish(String)` is annotated both on the interface with `"api-publish"` and on the implementation with `"impl-publish"`. The resolver reads the annotation **directly on the implementation method first**, so it chooses `"impl-publish"`.

The implementation's `includeResult=true` causes the advice to print `result=PUB:P-1` on the success path. When `publish("bad")` throws an exception, the advice prints `[audit:error]` and propagates the original error; there is no fake success line.

### 10.2. Why Does `execute` Pick the Interface Annotation?

`OperationsImpl.execute` has no direct method annotation. The resolver falls back to `Operations.execute` and finds `@AuditTag("api-execute")`. Because `includeResult` is omitted on that annotation, it receives its **default value `false`** and the advice does not print the result.

This illustrates an important point: annotations on **interface methods** are not automatically "inherited" onto implementation methods; the resolver in the example **actively checks both places**.

### 10.3. Why Is `status` Not Audited Even Though the Class Has an Annotation?

`OperationsImpl` has the class-level annotation `@AuditTag("class-default")`. However, the configuration `Map.of("status", false)` sets `enabled=false`, so the handler **invokes the target without emitting audit output**.

A default-describing annotation must not "override" an explicit disable configuration in this example's policy. `status()` still runs and returns `READY`.

### 10.4. Why Does `ping` Use the Class-Level Default?

`ping` has no annotation on either the implementation method or interface method, so the resolver selects the annotation on the class. The configuration has no `"ping"` key, and `getOrDefault("ping", true)` allows auditing. The advice logs the `"class-default"` event.

**Note:** Applying a class annotation by default to unmarked methods is a **rule of the example resolver**, not Java automatically generating annotations on every method.

### 10.5. Why Unwrap `InvocationTargetException`?

`Method.invoke` wraps exceptions thrown by the target in `InvocationTargetException`. The `invoke` helper in the example extracts `getCause()` so both advice and caller receive the exact `IllegalArgumentException("bad id")` rather than misinterpreting the wrapper as a new business error.

### 10.6. Intentional Limitations of the Demo

- Configuration is keyed solely by **method name**: if overloads share the same name, they share one enable flag. Large applications need stable keys incorporating type/signature or policy identifiers.
- The resolver uses `getMethod(...)` for **public methods**; it does not fully resolve interface hierarchies, bridge methods, other visibilities, or generic specializations.
- Configuration is an immutable `Map` for illustration, with no dynamic reload mechanism.
- There is no annotation caching; the resolver uses Reflection on every invocation.
- There are no repeatable annotations, meta-annotations, or parameters marked sensitive.
- `includeResult=true` should only be used for data permitted to be logged; the example intentionally uses the secret-free string `PUB:P-1`.
- The handler intercepts calls **only through the proxy**, not direct calls to the target or internal self-invocations inside the target.
- Using the name "audit" in the demo does not turn `stdout` into an immutable, durable, or fault-tolerant audit system.

## 11. Annotation Defaults and External Configuration Are Two Different Default Levels

There are at least three kinds of defaults:

1. **Default of an annotation element**, such as `includeResult() default false`. Java uses this value when the annotation exists yet that element is omitted.
2. **Default when no annotation is present**, defined by the application's resolver.
3. **Default when a configuration key is missing**, such as `enabledByMethod.getOrDefault(name, true)`.

They are completely different. If a method **has no annotation**, you cannot call `tag.includeResult()` to get `false`; first the resolver must decide whether to synthesize a default policy at all. If configuration holds key `false`, that differs from the key being absent.

### Designing Explicit "Unset"

A policy model can distinguish:

```text
ENABLED
DISABLED
UNSPECIFIED
```

`UNSPECIFIED` means "fall through to the next default level", not `false`. For security-sensitive flags, merging should use **fail-closed semantics** where needed, rather than accidentally treating failed reads as permission flags.

If configuration requires an integer `maxRecordBytes`, validate `> 0`, reasonable bounds, and overflow handling. Annotations enforce certain compile-time types, yet do not prove a value is valid under business policy.

## 12. Repeatable Annotations and Indirect Annotations

Some problems allow multiple policies on the same method. Java supports **repeatable annotations** via `@Repeatable(Container.class)`. In that case, `getAnnotationsByType(...)` is usually the proper API to retrieve all instances of the type, rather than assuming `getAnnotation(...)` always reveals every element inside the container.

Conceptual example:

```java
// Notation illustrating intent; assumes @Tag definition
// supports @Repeatable and an appropriate target.
@Tag("metrics")
@Tag("audit")
void process();
```

If an advice needs both tags, the resolver must handle them according to explicit rules: **AND or OR**, precedence order, whether duplicates are allowed, and how conflicts are resolved. Do not silently pick the first element simply because the API happens to return it first.

### Meta-Annotations

One annotation may itself be annotated with another policy-bearing annotation. However, Java Reflection **does not recursively interpret every meta-annotation as a policy on the method by default**. If an AOP tool provides meta-annotation matching, check its exact semantics; if writing a custom resolver, traverse annotation types yourself while defining depth limits, cycle detection, and exception rules.

Do not assume annotations are "equivalent" just because their names resemble each other or they share a meta-annotation somewhere in a hierarchy.

## 13. Annotations on Constructors, Fields, and Parameters Differ from Method Annotations

AOP can support multiple join point kinds depending on the engine:

- Method call/execution.
- Constructor call/execution or initialization.
- Field read/write.
- Other points supported by the tool.

If an annotation is attached to a **field**, `method.getAnnotation(...)` will not find the field annotation. If attached to a **constructor**, you must use `Constructor` reflection. If attached to a **parameter**, you must read parameter annotations at the matching position.

```java
// Illustrates parameter annotation:
void publish(@Sensitive String token, String publicId);
```

An advice masking `token` needs the **parameter index**, type, and actual value; knowing only the method name is not enough. The presence of `@Sensitive` also does not mean the token should be read or written into audits; on the contrary, it may require **skipping/redacting the data**.

### Parameter Names Differ from Parameter Annotations

Java Reflection can read parameter names provided the class file contains appropriate metadata, such as when compiled with `-parameters`. Missing or mangled parameter names do not make parameter annotations vanish; they are separate kinds of metadata. A strict policy should prefer explicit index/type/annotations over inferring security sensitivity solely from names like `password` or `token`.

## 14. Generic Methods, Bridge Methods, and Overloads: Which `Method` to Read?

One of the advanced challenges with AOP annotations is that **runtime method metadata does not always match what a reader sees in source code**.

### 14.1. Overloads

```java
void save(String id);
void save(int id);
```

Two methods share a name yet have different signatures. If configuration uses only the key `"save"`, they cannot be distinguished. Per-method configuration should consider **declaring type + name + ordered parameter types**, or an explicitly declared stable identifier.

### 14.2. Generics and Type Erasure

```java
interface Consumer<T> {
    void accept(T value);
}

class StringConsumer implements Consumer<String> {
    public void accept(String value) { }
}
```

In bytecode, the compiler may generate a bridge method to preserve overriding after erasure. `getDeclaredMethods()` can reveal these compiler-generated methods. `Method.isBridge()` and `Method.isSynthetic()` aid analysis.

An AOP engine may map a bridge method to the user method or apply advice at multiple points; there is no universal rule. Custom resolvers must avoid accidentally reading annotations from a bridge method instead of the corresponding business method when doing so violates the contract.

### 14.3. Covariant Returns

An override can return a subtype of the superclass return type. Java Reflection may expose multiple descriptors/bridges in some cases. To resolve annotations on an implementation, understand the actual executing method and hierarchy rather than blindly taking the first method with a matching name.

### 14.4. ClassLoader and Module Boundaries

A class and annotation with identical names loaded by different class loaders are not necessarily the same `Class<?>`. Reflection, proxies, and non-public method access are also subject to module/access limits. If a resolver cannot access a required element, **do not treat the exception as "no annotation present"** and silently skip a mandatory policy.

## 15. Dynamic Configuration, Caching, and Policy Refresh

Reflection for reading annotations can often be optimized by caching per `Method`, target class, or exact identifying key. However, cached data must reflect **actual semantics**.

### 15.1. What Can Be Cached?

- **Static annotation metadata:** usually suitable to cache by `(targetClass, methodSignature)` within the lifecycle of the corresponding classes.
- **Policy merged with immutable configuration:** can be cached alongside the configuration version.
- **Current request values:** **must not** be cached by method alone if values vary per invocation.
- **Per-thread trace ID / identity:** must not be cached inside a shared interceptor object used across requests.

### 15.2. Invalidating Caches When Configuration Changes

If configuration supports reloading, an old `ResolvedPolicy` may become stale. One design can:

1. Load and validate an **immutable snapshot** of configuration.
2. Assign a version/generation number to the snapshot.
3. Compute policy from annotations and the **current snapshot**.
4. Cache results keyed by **method + target type + config version**, or omit merge caching and read prepared config.
5. When updating config, swap the snapshot atomically/consistently rather than mutating scattered fields mid-invocation.

An invocation can start while configuration version A is active and finish after B is published. The system must define whether to use the **snapshot at invocation entry** or re-read per step. For consistent auditing, using one policy snapshot for the entire invocation is usually easier to reason about.

### 15.3. Thread Safety of Caches

An aspect/interceptor can be used concurrently by many threads. An unsynchronized mutable map holding resolved results can cause races when updated unsafely. Use thread-safe caches or publish immutable snapshots; avoid storing `currentMethod`, `currentAnnotation`, or `currentRequestId` in shared instance fields to "save lookup cost".

### 15.4. High Overhead Does Not Come Only from Reflection

Even when metadata is cached, logging, serializing results, reading config over the network, or walking object graphs on every call can still be very expensive. Put only required information into audits; measure real overhead on high-frequency paths instead of guessing every reflection call is the bottleneck.

## 16. Security: Annotations Do Not Turn Policies into Access Control

An annotation can label a method as "audited" or "containing sensitive data". Yet if the AOP mechanism applies advice only on proxy call paths, **direct calls to the target or self-invocations can bypass** that logic.

This is especially dangerous if an annotation is misused as the **sole proof of authorization**. Principles:

- **Mandatory policies** must be enforced at an unbypassable boundary for all relevant execution paths.
- Annotations are metadata for **description**, not automatic identity or permission checks.
- External config is input data whose **integrity and trusted source must be validated**.
- Do not trust a config/annotation value simply because it has the right type. A misplaced `allowAll` flag is a security bug even when the Boolean type is valid.
- Do not treat metadata from an untrusted external source as if it were a trusted annotation on controlled code.

### Recording Results Can Expose Data

An annotation like `includeResult=true` only states intent. Before printing or saving a result, advice must check:

- Does the return value contain passwords, tokens, PII, or sensitive business data?
- Does it need redacting, truncation, or logging only a status code?
- Is the result a mutable object whose `toString()` contains unwanted details?
- Does calling `toString()` have side effects, high latency, or throw errors?
- Does the audit sink have specific durability, idempotency, or redaction rules?

**An annotation permitting logging does not prove the data is safe to publish.** Prefer explicitly approved fields and avoid logging full objects.

## 17. If Annotations or Configuration Cannot Be Read, What Should Advice Do?

The answer depends on the criticality of the concern.

**For auxiliary logging/metrics**, you can apply a predefined fallback, omit an optional field, or record an observation error in a controlled way so business logic proceeds. Also prevent infinite loops if the logging system itself fails.

**For mandatory policies**, "failing to read metadata" may be grounds to **reject the operation** on fail-closed principles, or fail application startup. Never silently fall back to permissive defaults if config is missing, malformed, or inaccessible.

States that must be distinguished:

| Situation | Meaning | Handling Approach |
| --- | --- | --- |
| Annotation absent | May be normal | Follow policy default |
| Annotation present with element using default | Valid metadata | Use declared default |
| Config key missing | Unspecified at this level | Use defined precedence/fallback |
| Config has `false` | Explicit value | Must not be treated as missing |
| Config has wrong type/out of range | Configuration error | Validate and report clearly |
| Reflection lacks access permission | Runtime/module restriction | Do not equate with missing annotation |
| Config source temporarily unavailable | Infrastructure failure | Apply published retry/fallback/fail-closed policy |
| Conflicting metadata | Ambiguous precedence | Resolve by rule or raise error |

### Advice Errors Can Mask Target Errors

If an advice handling a target exception throws another exception while reading config or serializing errors, the caller may see the advice's error instead of the business error. Design secondary error boundaries commensurate with criticality. For mandatory auditing, an audit failure may need to fail the operation; for auxiliary metrics, errors may need isolation. **The decision must be explicit**, not a blanket `catch (Exception)` swallowing everything.

## 18. When Can Annotations and Configuration Be Read?

In an AOP system, reading metadata/configuration can occur:

- **At aspect initialization:** reading a shared snapshot.
- **When a resolver is first requested:** resolving the method and caching the result.
- **On every invocation:** reading fresh metadata and context.
- **When configuration reloads:** recomputing policies.
- **When a class loads/weaves:** analyzing annotations in bytecode.
- **At build time:** selecting annotated points and compiling advice into artifacts.

Each timing carries trade-offs. **Static selection at build/load** can cut runtime lookup costs, yet cannot support changing annotations without rebuilding. **Dynamic selection at invocation** is flexible, yet requires managing performance and configuration consistency.

A `RUNTIME` annotation allows Reflection to read it at runtime; it **does not force the engine to re-read it on every invocation**. Similarly, external config can be a startup snapshot rather than instantly changing values.

## 19. Context Propagation and Async: Annotations Persist, Context Can Be Lost

Annotations on a method are code metadata; switching threads does not erase annotations. However, advice can also combine them with **per-request** data such as trace IDs or user context, which may be thread-bound.

If `publish` runs via an executor:

- Annotations on `publish` can still be resolved as before.
- Caller `ThreadLocal` values **do not automatically propagate** to workers.
- Config snapshots may be shared or change between submission and execution.
- If advice reads config/trace at **execution** instead of **submission**, it may see different data.
- A callback handling a future may run on yet another thread and require separate propagation.

This shows that **static metadata**, **runtime config snapshots**, and **per-invocation context** must be managed as three distinct layers. Do not cache all of them together as a single "policy" per method and reuse it indefinitely.

## 20. Multi-Aspect Composition and Precedence

Suppose you have `AuditAspect`, `TimingAspect`, and `AccessAspect`. Each aspect may read different annotations or share a metadata resolver. When matching the same join point, advice ordering can determine:

- Does Audit see the original input or input normalized by an around advice?
- Does Timing include time spent reading configuration and writing audits?
- Does `AccessAspect` block before `AuditAspect` starts, or does `AuditAspect` also record rejected requests?
- If an outer around recovers from an error, what outcome does an inner `AuditAspect` observe?

**Pointcuts** decide which points are selected; **precedence** decides advice ordering. An annotation containing `priority=...` can be a configuration source for ordering if the tool/application defines it that way, yet it **does not automatically establish an execution order** across all AOP engines.

### Avoiding Circular Dependencies in Resolvers

If reading config for `AuditAspect` triggers a method also selected by `AuditAspect`, recursive invocation can occur. Isolate metadata/config infrastructure from the aspect's own join point set when needed, or apply guards with sound semantics. Do not rely on an unsafe mutable global flag to "turn off recursion."

## 21. Designing a Testable Metadata Resolver

A well-designed resolver typically has a clear contract:

```text
Input:
    - join point kind / method metadata
    - target type
    - current config snapshot

Output:
    - resolved policy (or no-policy / validation error)
```

Items to document in the design specification:

1. Which join point kinds are supported: call, execution, proxy invocation?
2. Are annotations pulled from interface, implementation, superclass, or class defaults?
3. What is the precedence order across sources?
4. Are overrides, inherited methods, default methods, and bridge methods handled?
5. When an annotation is missing, is a fallback used or is it skipped?
6. Can configuration disable an annotation? Can it escalate privileges/policies?
7. Do config keys distinguish overloads?
8. When config reloads, how are caches invalidated?
9. Is request/thread data ever mistakenly cached alongside static metadata?
10. On metadata or config read failure, is each concern fail-open or fail-closed?
11. Do configuration and annotations contain sensitive information?
12. How can the resolved policy be observed **without logging secret data**?

Resolved output can be represented using an **immutable record** in Java to avoid half-updated states:

```java
// Java 17+, data-shape illustration, not a standalone runnable file.
record ResolvedAuditPolicy(
        boolean enabled,
        String eventName,
        boolean includeResult
) { }
```

Instead of having advice read three sources at different moments, the resolver produces one consistent policy for the invocation. This also makes unit testing easier: deterministic inputs yield deterministic outputs.

## 22. Required Test Matrix

| Case | Outcome / Property to Verify |
| --- | --- |
| Annotation on implementation method | Resolver selects exact value and precedence |
| Annotation only on interface method | Resolver does not drop valid metadata |
| Annotation only on class | Default applied or skipped per contract |
| Method annotation differs from class | Correct precedence level chosen |
| Method has no annotation anywhere | No NPE thrown; proper fallback |
| Annotation omits an element with default | Declared default value read properly |
| Configuration has `false` | Actually disabled, not treated as missing |
| Configuration key missing | Uses documented default |
| Config wrong type / out of range | Reports error or applies fallback per policy |
| Two overloads with same name | Config key carries enough info to distinguish |
| Inherited/overridden method | Reads exact method/interface/superclass |
| Repeatable annotations | Reads all values using proper API |
| Generic bridge method | Does not misread or apply advice twice unintentionally |
| Target throws | Advice logs error branch and propagates error per contract |
| Direct call to target | Verifies proxy/weaving limits |
| Config reload | Updates caches and policies consistently |
| Multiple threads | Does not mix contexts or policy snapshots |
| Async callback | Metadata intact; request context not assumed to propagate automatically |
| Annotation marking sensitive data | Prohibited contents not leaked in logs |
| Audit sink failure | Honors success/failure contract |

### Three Testing Levels

- **Resolver unit tests:** with mocked metadata and configuration, verify precedence, absence, errors, and defaults.
- **AOP integration tests:** invoke through the real interception/weaving mechanism, verifying advice runs on the expected paths with accurate data.
- **Business contract tests:** target return values/exceptions must be preserved or transformed strictly per policy, with no side effects caused by reading metadata.

Merely unit-testing `getAnnotation(...) != null` is **insufficient** to prove a pointcut matches properly or that advice intercepts every execution path.

## 23. Common Mistakes

1. **Thinking having an annotation makes advice run automatically.** You still need a pointcut and AOP mechanism applying to the right join points.
2. **Reading annotations on the implementation when the annotation exists only on the interface.** You can receive `null` even though metadata exists.
3. **Believing `@Inherited` automatically applies to methods/interfaces.** Java inheritance rules do not work that way.
4. **Omitting `@Retention(RUNTIME)` yet expecting runtime Reflection to read it.** The annotation may not appear at runtime.
5. **Reading method annotations instead of parameter annotations.** Metadata may reside on a different element.
6. **Treating annotation element defaults as defaults when the annotation is absent.** Those are two distinct cases.
7. **Failing to distinguish config `false` from a missing key.** Easily turns on unintended policies.
8. **Inconsistent annotation and config precedence.** Two implementations may resolve conflicts differently.
9. **Using method name alone as the config key.** Overloads can be conflated unintentionally.
10. **Ignoring bridges, generics, and inherited methods.** Reflection may reflect metadata differing from source code.
11. **Caching policies together with request context.** Data from prior requests can leak into new requests.
12. **Reading files/network inside every advice on hot paths.** Adds overhead, timeouts, or breaks business operations.
13. **Treating unreadable config as "allow all".** Extremely risky for mandatory policies.
14. **Logging entire results because `includeResult=true`.** Can leak sensitive information.
15. **Assuming proxies cover direct calls and self-invocations.** They can bypass advice.
16. **Assuming config changes immediately update caches.** Invalidation/snapshots must be designed.
17. **Confusing caller-side metadata with runtime target.** Interfaces, calls, and implementations can yield different `Method` objects.
18. **Attributing annotations as a feature exclusive to one tool.** Annotations are Java metadata; how AOP uses them depends on the engine.

## 24. Hands-On Exercises

1. Run `AnnotationAdviceDemo.java` and explain why `publish` picks `"impl-publish"`, `execute` picks `"api-execute"`, and `ping` picks `"class-default"`.
2. Remove the annotation from `OperationsImpl.publish`. Predict which audit name gets chosen and how `includeResult` changes.
3. Change configuration to `Map.of("status", true, "ping", false)`. Predict the exact audit lines that appear/disappear.
4. Remove annotations from both the implementation and interface of `execute`. Does the resolver find the class default? If the requirement is to audit only explicitly marked methods, how should the rule be changed?
5. Add two overloads `publish(String)` and `publish(int)`, then explain why configuration keyed solely by method name cannot distinguish them.
6. Move the class-level annotation from the implementation to the interface type. Does a resolver calling `target.getClass().getDeclaredAnnotation(...)` still see the annotation? What branch must be added to support interface-type annotations?
7. Add an annotation on a superclass method and override the method in a subclass without declaring the annotation. Use Reflection to observe `getDeclaredAnnotation` on both methods.
8. Use `@Inherited` on an annotation type with `@Target(TYPE)`; check `Class.getAnnotation` behavior on a subclass versus an interface implementation.
9. Add an element `String[] tags() default {};` to the annotation and read it in advice. Decide how to handle an empty array.
10. Design an immutable `ResolvedAuditPolicy` and unit-test precedence among config disable, implementation, interface, and class default.
11. Build a cache keyed by `Method` and target type, then design invalidation when the config version increments. Why should a trace ID never be cached by method?
12. Add a parameter annotation marking sensitive data; check parameter positions via `getParameterAnnotations()` and produce redacted logs.
13. Simulate malformed config type, missing key, and explicit `false`; distinguish the three policy outcomes.
14. Have the target throw an exception and verify the advice logs no fake success and does not lose the original `Throwable`.
15. Call `target.publish(...)` directly bypassing the proxy and explain why the handler logs nothing.
16. Create a test table with at least five cases where *metadata must apply* and five where *it should not*, covering interface, override, inherited, generic/bridge, and disabled config.

**Self-check:** Why is an annotation with `RUNTIME` retention still insufficient for advice to run? Do annotations on interface methods automatically appear on implementation methods? Does `@Inherited` cause method annotations to be inherited? When does `getDeclaredAnnotation` differ from `getAnnotation`? Why is configured `false` not "unconfigured"? When should policies be cached, and which cache key is safe when the same method handles many requests?

## Conclusion

**Advice can use annotations and configuration to make consistent policy decisions, provided it reads the right metadata source at the right time.** Annotations on interfaces, implementations, classes, parameters, or type-uses are distinct metadata; Java retention, inheritance, Reflection, and generic/bridge methods govern how they are retrieved. Configuration adds operational adjustability, yet requires explicit **precedence, defaults, validation, and lifecycle**. A robust design separates **metadata resolver**, **configuration provider**, **policy merging**, and **advice**, tests both metadata and real interception paths, manages caching/reloading, and protects sensitive data and mandatory policies at trustworthy boundaries.
