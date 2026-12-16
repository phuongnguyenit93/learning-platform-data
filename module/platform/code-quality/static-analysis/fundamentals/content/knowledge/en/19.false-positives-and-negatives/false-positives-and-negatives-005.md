# Impact of Reflection, Generated Code, and Framework Behavior

## 1. The Problem: Warnings Can Be Wrong Because the Tool Does Not See the Actual Program

A modern Java application rarely consists solely of calls written directly in `main`. Frameworks can instantiate objects, inject dependencies, invoke controllers per request, run validation, create proxies, and invoke callbacks. Some classes or methods are generated during the build or even at runtime. Furthermore, **reflection** enables selecting and invoking methods from class names, method names, or runtime metadata.

Those capabilities create an important gap:

- The **executed program** comprises handwritten code, generated code, libraries, frameworks, and dynamically linked behaviors.
- The **program in the analysis model** comprises only the classes, call-graph edges, side effects, entry points, and contracts that the analyzer knows or approximates.

If the two scopes mismatch, results can err in both directions: **false positives** (warning about an error path impossible within the actual scope under review) or **false negatives** (failing to report despite a real error path). A scan reporting nothing can also be **`UNKNOWN` or incomplete**, rather than meaning safety was proven.

This lesson, **Impact of Reflection, Generated Code, and Framework Behavior**, belongs to the **False Positives and Negatives** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. We will apply CFGs, data flow, symbolic execution/abstract interpretation, library models, and interprocedural analysis on Java source/bytecode to explain discrepancies, gather evidence, and handle warnings in IDEs, builds, and CI.

**After this lesson, you will be able to:**

1. Distinguish *code defects* from *model limitations* when encountering reflection, generated code, dependency injection, AOP, or callbacks.
2. Pinpoint call-graph edges and data flows that may be missing or over-approximated too broadly.
3. Distinguish code **generated at build time**, **generated at runtime**, and **automatically invoked by frameworks**.
4. Construct Java examples illustrating false nullness warnings, missed taint flows, and effects of validation/proxies.
5. Write triage notes clearly stating *execution paths, configurations, artifacts, assumptions, and confidence levels*, instead of suppressing by intuition.

## 2. Conditional Definitions of False Positive and False Negative

First determine the **property** a rule checks, e.g., "receiver may be `null` at `length()`" or "untrusted data can reach a SQL sink via a feasible path."

| Analysis Result | Defect of Checked Type Is Truly Feasible | Defect Is Infeasible |
| --- | --- | --- |
| **Tool reports risk/bug** | *True positive* if described accurately. | *False positive*. |
| **Tool reports no risk/bug** | *False negative* if the rule is expected to cover that case. | *True negative* within the checked scope. |

**This table applies only when the rule's scope and criteria are known.** A vulnerability of a kind the tool does not support is not proof that the tool "proved absence of bugs." If analysis stops on timeout, skips files, or encounters unresolved targets, the result must be recorded as **incomplete/inconclusive** for that region; never turn it into *true negative*.

### 2.1. Approximating the Call Graph and Program State

Let `CG_real` be the call relationships possible in a specific deployment/entry-point set, and `CG_model` the graph used by the analyzer. Two conceptual mismatches:

```text
CG_real has edge e, but CG_model lacks e:
    -> analyzer may miss methods, sanitizers, sources, or sinks at target e.

CG_model has edge f, but f cannot occur in actual runtime:
    -> analyzer may retain spurious states or sinks, causing extra warnings.
```

Do not conclude "missing edges always cause false negatives" or "extra edges always cause false positives." Depending on the **target and subsequent modeling**, missing an edge can make the analyzer skip a sanitizer and warn redundantly; adding a spurious edge can merge data into inaccurate states. You must **trace specifically** which data/conditions change.

### 2.2. The Same Warning Can Be Valid in One Deployment and False in Another

If an interface has two implementations—one returning `null` and one not—an NPE warning can be **true** when runtime permits both, yet a **false positive** in a configuration containing only the non-`null` implementation where the receiver cannot reach the other. Thus a note stating "this is an FP" should record **classpath, plugins, modules, configuration, entry points, and assumptions**, not just point to a Java line.

## 3. The Big Picture: Three Dynamic Sources That Distort the Call Graph

```mermaid
flowchart TD
    A["Handwritten Java source"] --> B["Compilation / generated source / bytecode"]
    B --> C["Artifacts: classes, JARs, modules"]
    C --> D["Analyzer: CFG, call graph, summaries"]
    C --> E["JVM runtime + frameworks + class loaders"]
    R["Reflection: dynamic class/method names"] --> E
    G["Runtime proxies, callbacks, DI"] --> E
    R -. "requires target modeling" .-> D
    G -. "requires entry points/framework summaries" .-> D
    E --> F["Actual feasible runtime paths"]
    D --> H["Paths inferred by analyzer"]
    F -. "compare per property" .-> H
```

Three diagnostic questions:

1. **Who creates the code?** Developers, annotation processors, generators, runtime proxies, dynamic compilers, or native components?
2. **Who calls the code?** Static Java calls, reflective invocations, framework dispatchers, schedulers, containers, event buses, or JNI callbacks?
3. **What does the analyzer know?** Post-generation sources, scanned classfiles, classpath/module path, framework configurations, entry points, summaries, and analysis budgets?

Without answering these three questions, a warning cannot reliably be classified as FP or FN.

## 4. Reflection Hides Call Targets from Syntax

### 4.1. Direct Calls vs. Reflective Calls

With a direct call:

```java
static String direct(String text) {
    return text.trim();
}
```

The analyzer can usually recognize the signature `String.trim()` from the AST or bytecode `invokevirtual`. With reflection:

```java
import java.lang.reflect.Method;

static Object reflect(Object receiver, String methodName, String argument)
        throws ReflectiveOperationException {
    Method method = receiver.getClass().getMethod(methodName, String.class);
    return method.invoke(receiver, argument);
}
```

`methodName` may be a variable loaded from configuration. In bytecode, the visible calls are `getMethod(...)` and `Method.invoke(...)`; the business target **does not appear as a direct callsite to `SomeService.handle`**. To link the target, the analyzer must track the `receiver` value, method name, overload, and parameter types, and model `invoke`.

### 4.2. When Target Names Are Constants or Finite Sets

```java
Method method = Handler.class.getMethod("handle", String.class);
method.invoke(handler, userInput);
```

When `Handler.class`, the name `handle`, and the descriptor are known, an analyzer supporting reflection/constant propagation can build an edge to the exact method or matching implementations. Conversely, if the class name comes from plugin configuration:

```java
Class<?> type = Class.forName(configuredClassName);
Object target = type.getDeclaredConstructor().newInstance();
type.getMethod("handle", String.class).invoke(target, userInput);
```

the candidate set depends on **configuration values and classes actually loadable**. If plugin artifacts are absent during scanning, the analyzer cannot by default know all targets. Some tools keep `unknown target` or assume any compatible class; some offer **reflection hints** or special models. There is no universal policy across all tools.

### 4.3. Reflection Also Creates Exceptional Edges

`Method.invoke` can throw lookup/access exceptions, or wrap exceptions thrown by the target inside `InvocationTargetException`. An analyzer looking only at normal return paths can miss paths through `catch`, cleanup, or rollback. When triaging a reflection-related warning, examine **targets, receivers, data flow, and the exceptional CFG**, not merely whether a class name string looks plausible.

### 4.4. Class-Loading Behavior Does Not Depend Solely on Binary Names

Two classes sharing the same binary name yet defined by **different class loaders** are not automatically the same runtime class. Loading and accessibility are also governed by module access, class-loader hierarchies, and deployment packaging. Matching every method solely by the string `com.example.Plugin.run` can link the **wrong implementation** or create spurious targets. A reflection model must account for actual loader and module boundaries within its stated scope.

## 5. Classic False Negative: Reflection Obscures a Taint Path to a SQL Sink

Suppose an HTTP handler receives an externally controlled string, selects a processing plugin, and invokes it via reflection. The plugin may build SQL by string concatenation:

```java
import java.lang.reflect.Method;

class ReflectiveRouter {
    static void dispatch(Object plugin, String userInput)
            throws ReflectiveOperationException {
        Method m = plugin.getClass().getMethod("handle", String.class);
        m.invoke(plugin, userInput);
    }
}
```

An illustrative plugin:

```java
import java.sql.SQLException;
import java.sql.Statement;

class UnsafePlugin {
    private final Statement statement;

    UnsafePlugin(Statement statement) {
        this.statement = statement;
    }

    public void handle(String input) throws SQLException {
        statement.executeQuery(
            "SELECT id FROM users WHERE name = '" + input + "'");
    }
}
```

If `userInput` is genuinely an untrusted source and runtime instantiates `UnsafePlugin`, the data path is:

```text
HTTP userInput [untrusted]
   -> ReflectiveRouter.dispatch(plugin, userInput)
   -> Method.invoke(plugin, userInput)
   -> UnsafePlugin.handle(input)
   -> String concatenation
   -> Statement.executeQuery(sql) [SQL sink]
```

If the call graph only has an edge to `java.lang.reflect.Method.invoke` and **stops**, the analyzer misses `UnsafePlugin.handle` and may fail to report **SQL injection**. For a taint rule expected to cover this plugin, that risks a **false negative due to missing reflective targets**.

**Critical condition:** the illustrative snippet is dangerous only if `handle` is actually invoked on a feasible path and the SQL argument receives untrusted data. If `plugin` can never be `UnsafePlugin` or the source was safely constrained for that sink beforehand, a warning on that target may not be true. Do not call something an "FN" merely because a dangerous method exists in an unused class.

### 5.1. What Information Improves Reflection Coverage?

| Piece of Information | Benefit to Analyzer | Remaining Limitation |
| --- | --- | --- |
| Constant or finite set of class/method names | Can resolve targets directly. | Still needs right overload, receiver, and feasible path. |
| Actual JAR/plugin artifacts | Sees `handle` body, method summaries, and sinks. | Plugins can vary per deployment. |
| Class loader and module path config | Properly bounds loadable/accessible classes. | Custom loaders and runtime conditions can be complex. |
| Reflection/framework models | Connects `Method.invoke` to likely targets. | Accurate only for supported APIs/patterns. |
| Taint propagation through invoke | Passes sources into target parameters. | Still needs heap effects, exceptions, and subsequent call edges. |

### 5.2. When Targets Cannot Be Resolved, What Is the Proper Response?

An analyzer may **record an unknown target**, apply conservative summaries, or emit a warning about unresolved reflection. Absence of a SQL injection warning **does not mean** the SQL path was proven safe. Conversely, picking too many targets for every `Method.invoke` does not guarantee accuracy either: it can generate **redundant warnings** from handlers that can never be loaded.

## 6. False Positive from Overly Broad Reflection Approximation

Consider an application with a handler interface and different implementations:

```java
enum Action { PRINT, COUNT }

interface Handler {
    String handle(String input);
}

class PrintHandler implements Handler {
    public String handle(String input) { return input == null ? "" : input; }
}

class NullHandler implements Handler {
    public String handle(String input) { return null; }
}

static Handler select(Action action) {
    if (action == Action.PRINT) return new PrintHandler();
    return new PrintHandler(); // Both branches pick the same implementation.
}

static int length(Action action, String input) {
    return select(action).handle(input).length();
}
```

In the shown code, for any enum value or `null` passed to `action`, `select` always constructs `PrintHandler`, and `handle` always returns a non-`null` string. Hence, `length` **does not encounter an NPE dereferencing `handle`'s result** in this sequential model.

However, an analyzer that treats **every `Handler` implementation on the classpath** as a target of `handle` may include `NullHandler.handle`, abstract the return to `MaybeNull`, and report an NPE. If it is proven the receiver on this path **cannot** be `NullHandler`, the warning is a **false positive from an overly broad call graph**.

**Do not** infer that a tool reporting all implementations is always wrong: when the app receives `Handler` from a container or loads plugins dynamically, the real target set can be broader. You must prove **receiver points-to** at the callsite, not just count classes implementing the interface.

### 6.1. When Multiple Paths Join, Correlation Can Be Lost

Another false positive example requiring no reflection:

```java
static int correlated(boolean enabled) {
    String value;
    int state;
    if (enabled) {
        value = "ok";
        state = 1;
    } else {
        value = null;
        state = 0;
    }
    return state == 1 ? value.length() : 0;
}
```

An independent join may keep `value = MaybeNull`, `state ∈ [0,1]` and construct the spurious combination `state == 1 && value == null`. This warning arises from **loss of correlation at branch join**, not reflection. When investigating, identify the exact source of approximation—*target set*, *heap*, *branch*, or *library summary*—avoiding blaming everything hastily on frameworks.

### 6.2. Why Is Maximum Sensitivity Not Always Best?

`points-to analysis`, path sensitivity, and context sensitivity can narrow target sets, yet cost time/memory and still depend on dynamic configuration. When the active class/plugin set varies by environment, a stronger measure is sometimes **declaring exact deployment scope** or scanning additional artifacts, rather than merely raising solver timeouts.

## 7. Generated Code: Identify **When and Where** It Originates

Generated code is not a single mechanism. In Java, three situations commonly arise:

| Kind | When Created? | Conceptual Example | Impact on Analysis |
| --- | --- | --- | --- |
| **Build-time generation** | Before or during the build. | DTOs, API clients, mappers, serializers, schema-derived code. | Initial source tree may lack it; post-build artifacts contain it. |
| **Compile-time transformation** | During compilation or compiler plugins. | Generating constructors/getters, mutating AST/bytecode. | Source analyzers running pre-transformation miss the final code. |
| **Runtime generation/proxy** | While the application runs. | Dynamic proxies, framework-generated subclasses, dynamic bytecode. | Artifacts at scan time may lack actual runtime classes. |

Additionally, code can be **automatically called by frameworks** without **generating new methods** (e.g., invoking a user-defined callback). That is **inversion of control**, which should not be confused with code generation.

### 7.1. Build-Generated Code Can Produce Key Implementations

Suppose the build generates `GeneratedUserMapper` from an interface, and app code calls:

```java
interface UserMapper {
    UserDto map(UserEntity source);
}

// UserMapper mapper is supplied by DI or a factory.
UserDto dto = mapper.map(entity);
```

`UserDto` and `UserEntity` are illustrative application types. If the analyzer scans **before generation completes**, it may see only the interface without **the body of implementation** `GeneratedUserMapper`. It then struggles to prove whether `map` can return `null`, assign fields unsafely, or copy tainted data into the DTO.

An "unresolved implementation" result should prompt inspecting **build ordering, generated source outputs, compiled classes, and analyzer inputs**, not editing the interface by guesswork.

## 8. Generated Code Can Cause Both FPs and FNs

### 8.1. False Negative When Data Flows Through a Generated Mapper

Suppose a mapper interface accepts a DTO with a field supplied by an HTTP client and returns an object passed onward to the database:

```java
class InputDto {
    String name;
}

class QueryDto {
    String searchName;
}

interface QueryMapper {
    QueryDto map(InputDto input);
}

static String buildQuery(QueryDto dto) {
    return "SELECT id FROM users WHERE name = '" + dto.searchName + "'";
}
```

Suppose the **build-generated implementation** executes `out.searchName = input.name`. If the analyzer only sees interface `QueryMapper` and lacks the field relationship `name → searchName`, it may fail to mark `dto.searchName` as tainted, and **miss** a path from external input to a SQL sink when the query is executed.

Actual path needing modeling:

```text
HTTP input.name [Untrusted]
   -> GeneratedQueryMapper.map(input)
   -> QueryDto.searchName [Untrusted]
   -> buildQuery(dto)
   -> Statement.executeQuery(sql) [SQL sink]
```

**Condition:** `buildQuery` only builds a SQL string; to become a runtime risk, that string must reach a SQL execution API such as `Statement.executeQuery` along a feasible path. Seeing a string-building helper alone is not yet a confirmed SQL injection vulnerability.

### 8.2. False Positive Because the Analyzer Misses a Generated Runtime Guard

Suppose a build tool is configured to **generate a non-`null` check** at the start of a method:

```java
// Pre-transformation source (illustrative):
@GeneratedNonNullCheck
static int length(String input) {
    return input.length();
}
```

After transformation, the equivalent bytecode:

```java
static int length(String input) {
    java.util.Objects.requireNonNull(input, "input");
    return input.length();
}
```

`@GeneratedNonNullCheck` is a **hypothetical project-defined annotation**; it is **not a standard JDK annotation** and generates no code without a matching plugin. A source analyzer inspecting the untransformed version may warn of an "unchecked dereference of input"; a post-build bytecode analyzer can recognize the `requireNonNull` branch and not report an **NPE at `input.length()` along the normal continuation path**.

However, **you must not conclude `length(null)` completes safely**: with `null` input, the runtime guard still throws NPE, simply **at a different location**. If a rule checks "can this API throw NPE on `null`?", the warning **can still be true**. FP classification must be tied to the **rule and error site**, not merely the presence of a guard.

### 8.3. Source Analyzers, Bytecode Analyzers, and Pipeline Order

| Scan Stage | What Can Be Observed | Issues to Consider |
| --- | --- | --- |
| Pre-generation source | Handwritten source, interfaces, annotations. | Missing generated implementations or generated guards. |
| Post-generation source | Includes sources generated during the build. | May still miss compiler/bytecode transformations. |
| Post-compile bytecode | Classfiles, bridge/synthetic methods, compiled generated classes. | Requires compatible classfile parser; runtime proxies may still not exist. |
| Runtime deployment | Framework can generate proxies, load plugins, invoke callbacks. | Actual state depends on config, class loaders, environment, and inputs. |

A practical triage step is confirming **which stage the analyzer scans**, instead of assuming "source scanning" and "bytecode scanning" always reflect the same program.

### 8.4. Annotation Processors Are Not Always Code Transformers

**Standard Java annotation processing** can generate new sources/classes or emit diagnostics, yet should not be equated with every **AST/bytecode modification mechanism**. A code-generation library might use a compiler plugin or custom build tool; another framework creates proxies at runtime. Verify **which exact tool generates code, which version, which artifacts, and at which stage**.

If an annotation is purely metadata for a static checker without runtime checking code, you cannot claim "a guard was generated" just because `@NonNull` appears in source.

## 9. Frameworks and Inversion of Control: Code Invoked Without Direct Calls in Source

With **inversion of control (IoC)**, the framework decides when to call application code. For instance, a registered callback may execute when a request, event, schedule, or message arrives.

```java
interface EventHandler {
    void onEvent(String payload);
}

class AuditHandler implements EventHandler {
    public void onEvent(String payload) {
        System.out.println(payload.length());
    }
}
```

This snippet contains no `main` calling `onEvent`. Yet a runtime framework can invoke it with `payload` from an event broker. An analyzer picking only the application's `main` as an **entry point** and lacking an event-dispatcher model may treat `onEvent` as unreachable, missing the NPE at `payload.length()` or taint flow inside the handler.

**Lack of an explicit call in source is not proof of absence of runtime calls.** A framework model can declare `onEvent` as an entry point and mark parameter `payload` as a source per the application's threat model.

### 9.1. Relationship Between Entry Point, Source, and Sink

```text
External event/message received
    -> framework dispatcher
    -> AuditHandler.onEvent(payload)     [application entry point]
    -> String.length() / data processing
```

For a security warning to be well-founded, the analyzer must identify **which parameters carry external data**, which methods data flows through, and where sinks lie. **Entry-point modeling** and **taint-source modeling** are related, yet **not the same operation**: allowing entry into a handler does not automatically mark every parameter dangerous for every rule.

### 9.2. Framework Lifecycles Can Provide Real Guarantees

A framework may initialize dependencies and populate fields before invoking lifecycle methods, or validate requests before handing off to business logic. If the analyzer lacks this knowledge, it may treat fields as **`MaybeNull`** or inputs as **unvalidated**, causing redundant warnings.

Conversely, if the framework does **not** guarantee that on every call path or runtime configuration disables validation, an optimistic model assuming fields are always `NonNull` or inputs are always valid can miss bugs. Never infer from **annotation names** or **sample configs online** that framework lifecycles are configured accurately in the current application.

## 10. Dependency Injection: False Positives and False Negatives by Container Config

A familiar case is dependencies not instantiated directly with `new` in a class, but supplied by a framework/container.

```java
interface MessageClient {
    String read();
}

class MessageService {
    private final MessageClient client;

    MessageService(MessageClient client) {
        this.client = java.util.Objects.requireNonNull(client);
    }

    int readLength() {
        return client.read().length();
    }
}
```

In this pure Java example, the constructor guard ensures **field `client` is non-`null` after the constructor returns normally**. However, it does **not** ensure `client.read()` returns a non-`null` string. A nullness analyzer distinguishing **receiver nullness** from **return nullness** may warn on `read()`'s result if a contract is missing.

### 10.1. Field Injection or Setter Injection Requires Lifecycle Models

The following example depicts a **framework-dependent** class; the annotation is purely illustrative:

```java
class FrameworkManagedService {
    @Injected // illustrative annotation, not JDK
    MessageClient client;

    int readLength() {
        return client.read().length();
    }
}
```

If the container **guarantees** assigning `client` before invoking `readLength()` and forbids instantiating the class outside the container, an NPE warning on **`client`** can be an FP because the analyzer lacks lifecycle awareness. Yet if code invokes `new FrameworkManagedService()` directly, the field can remain `null` and the warning is a **real bug**. You cannot classify solely from the presence of `@Injected`.

### 10.2. Different Implementations Under Different Profiles/Configs

Suppose a DI container has `SafeClient` returning `NonNull` and `NullableClient` possibly returning `null`. Environment A registers only `SafeClient`, while environment B registers `NullableClient`.

| Analyzer Assumption | Runtime A | Runtime B |
| --- | --- | --- |
| Considers only `SafeClient` | May suffice for A if other assumptions hold. | Risks **FN** by omitting `NullableClient`. |
| Considers both clients | May report **FP** for A if `NullableClient` truly cannot be created. | Well-founded warning for B. |
| Unaware which implementations exist | Depends on unknown-handling policy. | Needs config or conservative modeling. |

**Deployment scope** must state profiles, properties, bean definitions, and any registered plugins/providers. CI can only prove properties for the configuration set it actually analyzed or modeled.

### 10.3. Constructor Injection Often Yields Clearer Evidence

In the example, `MessageService(MessageClient client)` with `Objects.requireNonNull` makes the **runtime precondition** explicit at object creation. This often simplifies nullness reasoning compared to a field populated implicitly post-construction. Still, this is not a claim that **all field injection is wrong** or that constructor injection alone solves taint, concurrency, and return-nullness issues. Choose architecture for application requirements; analysis tools must accurately model the chosen architecture.

## 11. Dynamic Proxies and AOP: Calls Passing Through Logic Invisible at the Callsite

Java supports interface-based **dynamic proxies** via `java.lang.reflect.Proxy`. Many frameworks also use proxies or bytecode-generated subclasses to implement cross-cutting concerns such as transactions, logging, authorization, validation, or retries.

### 11.1. A Proxy Can Run Custom Logic Instead of Calling the Original Implementation

```java
import java.lang.reflect.Proxy;

interface Greeting {
    String say(String name);
}

static Greeting makeProxy() {
    return (Greeting) Proxy.newProxyInstance(
        Greeting.class.getClassLoader(),
        new Class<?>[] { Greeting.class },
        (proxy, method, args) -> "Hello " + args[0]
    );
}

static String call() {
    return makeProxy().say("An");
}
```

Runtime creates an object implementing `Greeting`; calls to `say` route to `InvocationHandler.invoke(...)`. Here, the handler **does not delegate to any `GreetingImpl` class**. If an analyzer adds a spurious edge to every `Greeting` implementation on the classpath, it can introduce impossible states or sinks. If it fails to connect the handler, it misses the logic inside the lambda.

### 11.2. A Proxy Can Guard, Mutate Data, or Add Side Effects

Suppose an application has a proxy configured to enforce authorization before calling an implementation. An analyzer expanding only the implementation body might warn "unvalidated input" even though on **paths reaching the implementation solely through the proxy**, the guard ran beforehand. That is an **FP candidate**, yet you must prove **no alternate path exists** bypassing the proxy.

Conversely, if the analyzer assumes the proxy protects **every call**, yet code can invoke the implementation directly, instantiate it manually, or make internal calls bypassing interception, it can **falsely drop dangerous paths** and create FNs.

What needs modeling is the **call boundary**:

```text
Caller -> Proxy -> Interceptor/Guard -> Target method
                         |
                         +-> May throw/return early without calling target

Caller -> Target directly (if this path exists)
```

### 11.3. Self-Invocation in Proxy-Based AOP

In some frameworks configured for **proxy-based interception** (such as typical Spring AOP proxy behavior), a call from one method of an object **to another method on `this`** does not pass through the outer proxy, so advice applied only at the proxy boundary **may not execute**.

```java
class OrderService {
    void outer() {
        inner(); // direct call within the same object
    }

    void inner() {
        // Suppose an interceptor is configured for proxied calls to inner.
    }
}
```

This snippet **does not contain a real interceptor itself**; it illustrates the call relationship. If an analyzer assumes calling `inner()` always passes through an authentication/transaction interceptor, it can infer a runtime guarantee **that does not actually hold** under self-invocation. With other mechanisms (e.g., bytecode weaving) or special proxy setups, behavior can differ; **do not generalize across all frameworks**.

### 11.4. Exceptions and Retries Multiply Paths

An interceptor may **retry** a target call after an exception, translate exception types, or roll back changes. An analyzer treating the target as called **exactly once** can miss side effects or state differences across attempts. Conversely, an analyzer assuming every call retries can report errors on nonexistent paths when retry is disabled.

Accurate analysis requires knowing **which interceptors are attached, advice ordering, which exceptions are caught, and what triggers retries**. That information typically depends on both annotations and build/deployment framework configs.

## 12. Framework Validation: Too Weak Assumptions Cause FPs, Too Strong Cause FNs

Input-constraint annotations are valuable information, yet **annotations do not equal runtime guards**. With validation libraries such as Jakarta Validation, an actual **provider and triggered invocation/interception** must run to evaluate constraints.

### 12.1. Two Entry Paths to the Same Service

Suppose a request DTO has field `name` marked `@NotNull` via Jakarta Validation:

```java
// Requires appropriate Jakarta Validation API/provider dependencies.
class CreateRequest {
    @jakarta.validation.constraints.NotNull
    public String name;
}

class CreateService {
    int size(CreateRequest request) {
        return request.name.length();
    }
}
```

A controller may invoke a validator before calling `CreateService.size()`, whereas a scheduled job may **construct `CreateRequest` directly** and call the service without running validation. Therefore:

| Call Path | Runtime Validation Present? | Consequence of `name == null` |
| --- | --- | --- |
| Controller calls `validator.validate(...)` and rejects violations | Yes, if on that path and rules are active. | Does not reach service with `name == null` on rejected paths. |
| Scheduled job creates DTO and calls service directly | No evidence validator ran. | Can NPE at `request.name.length()`. |
| Framework annotation present yet validator not activated | No corresponding runtime check. | Annotation alone does not block `null`. |

If the analyzer **does not model the validator** on the controller, it can over-warn for the **controller path alone**. If it treats `@NotNull` as an axiom at **all callsites**, it can miss the bug in the scheduled job. To conclude, you must **trace all entry points** and determine whether validation can be bypassed.

### 12.2. `@NotNull`, `@Size`, and Security Sanitizers Are Different Concepts

A `String` validated to be non-`null` and within length bounds can still contain data altering SQL syntax if concatenated directly into a query. In Jakarta Validation, `@Size` normally **treats `null` as valid**; forbidding `null` requires a corresponding constraint such as `@NotNull`.

Hence, never mark validation metadata as **"clean for SQL."** Nullness checkers, taint analyzers, and security sink models have distinct goals. Overly optimistic sanitizer models are a dangerous cause of **SQL injection false negatives**.

### 12.3. Boundary Annotations Differ from Proven Contracts

A static checker may treat `@NotNull` as an **assumption** (caller obeys), a **proof obligation** (verify caller obeys), or **runtime validation info** (if framework modeling supports it). These three interpretations **are not equivalent**. Before trusting a `SAFE` label, confirm **the strength of the claim and where checking occurs**.

## 13. Framework-Generated Entry Points and Security Taint

In a web framework, controller handlers can be invoked by a dispatcher based on annotations/route configuration. Actual sources can be query parameters, request bodies, headers, or DTO fields populated by binders.

Conceptual example, **not a standalone runnable Spring application**:

```java
// The following annotations and APIs belong to the corresponding framework.
@RestController
class SearchController {
    private final SearchService service;

    SearchController(SearchService service) {
        this.service = service;
    }

    @GetMapping("/search")
    String search(@RequestParam String name) {
        return service.find(name);
    }
}
```

A source analyzer seeing `search(name)` as a method sees **no explicit Java call** from a `main` into it. A framework route model must declare **`SearchController.search` as an entry point** and `name` as **potentially client-controlled data**, if the threat model treats HTTP requests as untrusted.

If the analyzer fails to mark `name` as a source, a path from `name` through `SearchService.find` to `Statement.executeQuery` can **go unrecognized**. That is a **false negative from missing source/entry-point modeling**, distinct from missing reflective targets in Section 5.

### 13.1. Data Binders Can Propagate Taint Through Fields Rather Than Direct Parameters

```text
HTTP JSON field "filter"
    -> framework body parser / data binder
    -> SearchRequest.filter
    -> service.search(request)
    -> request.filter
    -> SQL builder
    -> Statement.executeQuery(sql)
```

An analyzer marking only `request.getParameter()` calls as sources can miss data arriving via automatic **deserialization/binding**. Framework models must know **which fields are populated**, nested objects/collections, and actual validation or transformation paths.

### 13.2. Unregistered Routes: A False Positive Candidate

If an analyzer scans every annotated class yet a controller exists only in a **disabled module** or profile where the route is not registered, it can analyze an entry point **inactive** in that specific deployment. A source→sink warning relying solely on that route can be an FP in that deployment, **if it is proven no other entry point calls the method and the target cannot be registered**.

Conversely, if the route is enabled in production yet disabled in CI, an analyzer configuration relying solely on the CI profile can **miss** the production flow. Setting the right **deployment scope** and supported profiles is a security decision, not merely a noise-reduction tweak.

## 14. ServiceLoader, MethodHandle, and Framework Metadata Expand the Target Set

Reflection is not the only mechanism giving a Java call an unknown target at analysis time.

### 14.1. `ServiceLoader` Discovers Implementations via Provider Configuration

```java
import java.util.ServiceLoader;

interface Decoder {
    String decode(String text);
}

static String decodeFirst(String raw) {
    for (Decoder decoder : ServiceLoader.load(Decoder.class)) {
        return decoder.decode(raw);
    }
    return raw;
}
```

Providers may be packaged in separate JARs/modules; discovering providers depends on **service metadata**, module/classpath, and runtime configuration. An analyzer seeing only interface `Decoder` without provider artifacts can **miss** implementations that return `null`, propagate taint, or call sinks. Conversely, retaining every provider across the entire workspace when a deployment includes only a subset can create **spurious targets**.

In this example, if no providers exist, the method returns `raw`; if providers exist, the return depends on the **first implementation iterated**. Do not assume fixed provider ordering across environments or assume all providers run in one call—the loop **returns immediately on the first element**.

### 14.2. `MethodHandle` and `invokedynamic`

Java provides `java.lang.invoke.MethodHandle`; compilers can use `invokedynamic` and bootstrap methods for lambdas/method references or other dynamic linkage mechanisms. This places **linkage and data-resolution** demands on the call graph.

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

class HandleExample {
    public static String echo(String text) {
        return text;
    }

    static String call(String input) throws Throwable {
        MethodHandle h = MethodHandles.lookup().findStatic(
            HandleExample.class, "echo",
            MethodType.methodType(String.class, String.class)
        );
        return (String) h.invokeExact(input);
    }
}
```

In this constant example, the `echo` target can be recovered. If handles are passed across methods, stored in fields, or built dynamically by frameworks, precision depends on **data-flow and points-to analysis**. Do not equate `MethodHandle` with `Method.invoke`: linkage mechanisms differ and analyzers may support them to different degrees.

### 14.3. Declarative Metadata Alone May Not Suffice to Connect Call Paths

Annotations such as route mappings, event listeners, schedulers, dependency declarations, or provider metadata help analyzers identify **entry points/callbacks**. Yet an annotation name is only a **clue**: you must know whether the framework scans it, whether the package is scanned, whether the bean is instantiated, which profile is active, and whether runtime conditions prevent the method from running.

When metadata or framework versions change, an outdated model can both **miss new methods** and **over-warn on inactive methods**. Verify the exact **version and configuration** rather than reasoning from generic API names.

## 15. Source and Bytecode Analysis Can See Different Worlds

With code generation and frameworks, **when** you scan matters as much as **how** you scan.

| Issue | Pre-Build Source Scan | Post-Build Bytecode Scan |
| --- | --- | --- |
| Code produced by generators | May not exist yet. | Usually sees classes if generation/compilation succeeded. |
| AST/bytecode transformations | May not be applied yet. | Can see transformed bytecode depending on scan step. |
| Classes generated by **runtime** proxies | Usually absent. | May also be absent when artifacts are built. |
| Callbacks via frameworks | Needs route/lifecycle models. | Still needs entry-point/callback models. |
| Reflection with dynamic targets | Needs string/points-to/reflection models. | Still needs target resolution; opcodes show only reflection APIs. |
| Generics and annotations | Often has fuller source syntax/metadata. | Has type erasure and signature/annotation metadata per retention. |
| Source line mapping | Has direct source locations. | Requires debug info/source mapping. |

### 15.1. Compiler Scope Can Differ from Analyzer Scope

A project may output sources to `generated-sources`, compile with one JDK, and be scanned in an IDE before generators run. If the analyzer uses a different **classpath** or **JDK model** than the compiler, it may fail to read classes, recognize annotations, or resolve overloads. In such cases, **warnings from missing symbols** should usually be handled as **scope and environment** issues before judging whether security rules are right or wrong.

### 15.2. Bytecode Scanning Is Not Always Superior

Post-build bytecode may include generated implementations invisible to a source analyzer. However, a bytecode analyzer may lack **source variable names, source-retained annotation contracts, external framework metadata, or request-binding context**. Some tools read both source and bytecode; actual support depends on **tool version, rule, and configuration**.

Do not switch to a bytecode scanner **just to make a warning disappear** without checking why it appeared. The goal is analyzing the **exact artifact/runtime being protected**, not minimizing finding counts.

### 15.3. When Generated Methods Call Native or External Libraries

A generated method can invoke native code, C/C++ APIs via JNI, or external libraries lacking Java bodies. Seeing the bytecode of a **generated wrapper** does not guarantee visibility into calls **inside the wrapper**. Method summaries must describe returns, heap mutations, exceptions, callbacks, and taint propagation if rules rely on those effects.

## 16. Impact of Overly Optimistic vs. Overly Conservative Models

On an **unknown call**, an analyzer must choose an approximation. Both extremes carry risks:

| Policy for Unknown Calls | What the Analyzer Assumes | Risk |
| --- | --- | --- |
| **No-op / no side effects** | Relevant heap, data, and callbacks remain unchanged. | **FN** if the method mutates state, propagates taint, or calls sinks. |
| **Broad havoc / unknown effects** | Relevant state regions can change arbitrarily. | Can cause **FP** by retaining impossible states. |
| **Evidenced method summary** | Changes/propagates solely per modeled contract. | Better if accurate; wrong version causes FPs/FNs. |

A **may-analysis claiming soundness** typically ensures no real states are dropped within its assumptions. Yet guarantees vary by tool/rule, and practical tools impose depth limits, timeouts, or incomplete models. Do not infer from the word *static* that all of Java/bytecode/frameworks is proven miss-free.

### 16.1. False Positive When a Real Sanitizer/Guard Is Unmodeled

```java
static int safeAfterRequireNonNull(String text) {
    String checked = java.util.Objects.requireNonNull(text);
    return checked.length();
}
```

If an analyzer does not understand the postcondition **"normal return implies `checked != null`"** of `Objects.requireNonNull`, it can warn of an NPE at `checked.length()`. For the shown code, **no path reaches that specific dereference with `checked == null`**; the warning at that site is an FP. However, `safeAfterRequireNonNull(null)` still **throws NPE at `requireNonNull`**, so do not state "this method never throws NPE."

In frameworks, a validator/interceptor can play a similar guard role on configured paths. You must prove the **guard executes before the sink/dereference**, not merely see an annotation.

### 16.2. False Negative When a Sanitizer Is Mistakenly Trusted

```java
static void unsafeSql(java.sql.Statement statement, String input)
        throws java.sql.SQLException {
    String text = java.util.Objects.requireNonNull(input).trim();
    statement.executeQuery(
        "SELECT id FROM users WHERE name = '" + text + "'");
}
```

`Objects.requireNonNull` checks only nullness; `trim()` only partially normalizes a string. **Neither separates values from SQL syntax.** If a framework/library model treats them as universal taint sanitizers, the analyzer can miss SQL injection. For SQL values, use **`PreparedStatement` with placeholders and appropriate setters**, rather than string concatenation.

### 16.3. Feasibility Analysis Remains Necessary

```java
static void unreachableSink(java.sql.Statement statement, String input, int level)
        throws java.sql.SQLException {
    if (level <= 0) return;
    if (level < 0) {
        statement.executeQuery(
            "SELECT id FROM users WHERE name = '" + input + "'");
    }
}
```

The condition reaching the sink is `level > 0 ∧ level < 0`, **UNSAT** for the same unmodified `int`. An analyzer connecting source→sink strictly through the CFG without path conditions can over-warn. This is an **FP from lacking path sensitivity**, not necessarily reflection or frameworks. Identify the **exact mismatch mechanism** before editing models.

### 16.4. Unsolved `UNKNOWN` Differs from Proven `UNSAT`

If an analyzer times out resolving class loaders, cannot find generated classes, or the solver returns `UNKNOWN`, do not call the path **infeasible**. An `UNSAT` proof over path conditions matching Java semantics is far stronger than "insufficient information." In CI, separate **incomplete findings** from *verified safe* if workflow policies rely on assurance levels.

## 17. Triage Workflow for Warnings Involving Reflection, Generated Code, and Frameworks

A practical workflow should start **from the reported line** and trace back to the **suspected assumption**. Never start by suppressing or raising every limit simultaneously.

### 17.1. Nine Investigation Steps

| Step | Investigation Question | Evidence to Gather |
| --- | --- | --- |
| 1. Identify property | Does the rule check nullness, taint, bounds, exceptions, unreachable code, or something else? | Rule ID, sink, line, severity, description. |
| 2. Inspect reported path | Is there a source→sink chain or CFG/path condition? | Call chain, taint trace, witness, branch guards. |
| 3. Identify dynamic mechanisms | Are `Method.invoke`, proxies, `ServiceLoader`, callbacks, DI, or codegen involved? | Callsite, annotations, factories, service metadata. |
| 4. Identify artifacts | Were generated sources/classes, plugin JARs, and dependencies analyzed? | Build outputs, analyzer inputs, classpath/module path. |
| 5. Inspect lifecycle | Does the framework initialize/validate/intercept before the method? | Configuration, routes, profiles, entry points, proxy mode. |
| 6. Inspect models/summaries | Does the analyzer model returns, heap effects, taint kinds, and exceptions accurately? | API contracts, model versions, unresolved-call reports. |
| 7. Check feasibility | Can the receiver be that target? Do guards run? Is PC satisfiable? | Points-to, path conditions, concrete input cases. |
| 8. Check limits | Did timeouts, skipped code, or depth budgets leave parts unexamined? | Diagnostics, coverage/incomplete logs. |
| 9. Evidenced conclusion | TP, FP, FN, or `UNKNOWN`? What is the right action? | Reproducer code, proof, deployment config, review record. |

### 17.2. Example of a Verifiable False Positive Note

Suppose an analyzer warns of NPE at `PrintHandler.handle(input).length()` because it included `NullHandler` in the call graph:

```text
Rule: POSSIBLE_NULL_DEREFERENCE
Site: result.length() after Handler.handle()
Runtime receiver at site: always constructed via new PrintHandler() in select()
Spurious target: NullHandler.handle() exists on classpath only, no creation path
Conditions: no DI/plugin/reflection alters receiver within evaluated scope
Conclusion: false positive under verified deployment and call graph
Remediation: narrow points-to/call graph or factory model; document narrow suppression
```

Such a conclusion holds only if **all stated constraints were genuinely verified**. If runtime adds another factory or custom loader, the evidence must be revisited. Prefer narrowing suppressions to the **exact rule and location**, if supported, instead of disabling the entire nullness rule.

### 17.3. Example of an Actionable False Negative Note

```text
Rule: SQL_INJECTION
Observed: 0 findings in scan
Runtime path: HTTP parameter -> router.invoke -> plugin.handle -> SQL string
Analyzer: Method.invoke has unknown target; plugin JAR absent from inputs
Conclusion: scan results do not cover real path; risk of false negative
Action: add plugin artifact/reflection model; scan plugin and fix SQL via parameterization
```

**Do not** wait until the model emits a warning before fixing code if a real path is already confirmed dangerous. Replacing concatenated SQL with `PreparedStatement` placeholders can proceed independently of scan improvements, provided the fix has proper evidence and tests.

### 17.4. Where to Fix Warnings in Generated Code?

If a defect lies in **generated source**, do not patch the generated file directly and call it done: the next build can overwrite it. Locate the **generation source** (schema, template, interface, processor configuration), fix that source or report the bug upstream to the library/generator, then rebuild and re-scan the new artifacts.

Likewise, avoid suppressing everything inside generated directories: generated code can genuinely contain **security bugs** or propagate untrusted taint. Deprioritize findings only when proven infeasible or explicitly out of responsibility under clear policy.

## 18. Reducing Mismatches Without Blinding the Analyzer

### 18.1. Reconstruct the Actual Program Being Protected

1. Scan the **exact source revision**, JDK/release, and dependencies used by build/deploy.
2. Run **annotation processors/code generators** at the right stage and supply generated sources/classes to the analyzer.
3. Supply **plugin JARs, module paths, provider descriptors**, and known runtime artifacts.
4. Declare **entry points outside `main`**: HTTP handlers, event listeners, scheduled jobs, message consumers.
5. Use version-matched **framework models** for DI, proxies, request binding, validators, and interceptors.
6. Configure **reflection/dynamic target hints** if supported by the analyzer and backed by target-set evidence.

The goal is not adding every class from every imaginable deployment into the call graph, but constructing a **well-defined scope**: e.g., a product image, supported profiles, or an allowed plugin set. For systems truly open at runtime, explicitly document **what cannot be enumerated ahead of time**.

### 18.2. Model Effects at the Appropriate Level of Detail

| API/Behavior | Information the Analyzer May Need |
| --- | --- |
| `Method.invoke` | Targets, receiver, arguments, return, wrapped exceptions. |
| DI container | Bean definitions, scopes, lifecycles, initialization order. |
| Validation | Which constraints apply, on which call paths, how invalid inputs are rejected. |
| Proxy/AOP | Interceptors running before/after, guards, retries, exceptions, and self-invocation. |
| Generated mappers | Data copied from input fields to output fields, null handling. |
| Collection/DTO binding | Access paths through fields, map entries, list elements, and aliases. |
| Native/JNI | Heap mutations, callbacks, return nullness, taint propagation. |
| JDBC | `Statement.executeQuery(String)` takes SQL text; `PreparedStatement` parameterizes values. |

For tools supporting **custom models**, test each model with both **dangerous cases** and **safe cases**. A model that only adds findings without reducing false warnings may need narrowing; a model that wipes out findings without evidence of real behavior introduces false negative risk.

### 18.3. Use Control Test Cases to Guard Models Against Regressions

| Test Case | Rule Expectation | What Is Verified |
| --- | --- | --- |
| HTTP source → reflection → plugin concatenates SQL into `Statement` | Warning when path is feasible. | Reflection edges and taint propagation. |
| HTTP source → proxy → method using SQL placeholders properly | No SQL injection warning via that **bound value**. | Proxy flow and JDBC model. |
| Handler unregistered in a fixed deployment | No warning on paths solely through that handler, if scope proven. | Entry-point precision. |
| Scheduled job calls service bypassing controller validation | May warn on input/nullness violation. | Validator scope and multiple entry points. |
| Generated mapper copies untrusted field to output | Must preserve taint on corresponding output field. | Generated code or method summaries. |
| DI field guaranteed populated before lifecycle call | No spurious `null` field warning, when guarantee truly holds. | Framework initialization model. |
| Proxy self-invocation skipping advice in proxy mode | Must not assume guard/advice executed. | Accuracy of proxy boundary. |
| Reflection target unresolved because plugin is out of scope | Must report `UNKNOWN`/insufficient scope per policy. | Never conflate unresolved with proven safe. |

### 18.4. IDE, Build, and CI Can Have Different Scopes

| Environment | Typical Characteristics | What to Verify |
| --- | --- | --- |
| **IDE** | Incremental scans; may run before code generation completes. | Are generated sources loaded? Which profiles and rules are active? |
| **Build** | Compiles handwritten and generated code per project config. | Did processors and compiler options actually run? Right artifacts? |
| **CI** | May scan multiple modules/artifacts or changed code only. | Dependencies, runtime profiles, rule versions, timeouts, baselines? |
| **Production** | Loads plugins, wires DI, creates proxies, receives real data. | Which paths differ from scan environment? Dynamic loaders/configs? |

A "green" CI status may only mean **the executed rules** did not block the pipeline. It does not prove every runtime class, plugin, or framework path was checked. When a scan is incomplete, record **`INCOMPLETE`/`UNKNOWN`** in reports or quality policies as supported by the tool.

### 18.5. Increasing Solver Budgets Does Not Replace Missing Artifacts

If the root cause is **missing plugin JARs, generated classes, framework entry points, or reflection summaries**, raising `solver timeout` will not make unmodeled edges **magically appear**. Conversely, if all methods are resolved yet the analyzer fails to prove a path condition due to timing out, raising the budget or using trace partitioning can help.

The rule is to **diagnose the exact cause before choosing a remedy**. Change **one factor at a time**, inspect resolved states/targets, findings, coverage, and scan cost, avoiding using fewer warnings as the sole quality metric.

## 19. Standalone Java Experiment: When Reflection Selects Safe vs. Faulty Targets

The following snippet **uses only the JDK**, needing no Spring, Servlet, or database. It simulates an application selecting a plugin via **runtime configuration**, loading the class with `Class.forName`, instantiating it, and calling `handle` via reflection. It also demonstrates that a dereference is **safe in one specific configuration yet dangerous if another plugin is permitted**.

Save as `DynamicScopeDemo.java`:

```java
import java.lang.reflect.Method;

public class DynamicScopeDemo {
    public interface Handler {
        String handle(String input);
    }

    public static class SafePlugin implements Handler {
        public SafePlugin() {}

        @Override
        public String handle(String input) {
            return input == null ? "" : input.trim();
        }
    }

    public static class NullPlugin implements Handler {
        public NullPlugin() {}

        @Override
        public String handle(String input) {
            return null;
        }
    }

    static Handler loadPlugin(String className)
            throws ReflectiveOperationException {
        Class<?> type = Class.forName(className);
        Object created = type.getDeclaredConstructor().newInstance();
        return Handler.class.cast(created);
    }

    static String invokePlugin(Handler handler, String input)
            throws ReflectiveOperationException {
        Method method = handler.getClass().getMethod("handle", String.class);
        return (String) method.invoke(handler, input);
    }

    static int run(String className, String input)
            throws ReflectiveOperationException {
        Handler handler = loadPlugin(className);
        String output = invokePlugin(handler, input);
        return output.length();
    }

    public static void main(String[] args)
            throws ReflectiveOperationException {
        boolean chooseNullPlugin = args.length > 0
                && "null".equalsIgnoreCase(args[0]);

        String className = chooseNullPlugin
                ? NullPlugin.class.getName()
                : SafePlugin.class.getName();

        System.out.println("Plugin: " + className);
        try {
            System.out.println("Length: " + run(className, " demo "));
        } catch (NullPointerException ex) {
            System.out.println("Caught NPE from plugin return");
        }
    }
}
```

Compile and run in your practice directory:

```bash
javac DynamicScopeDemo.java

# Select SafePlugin:
java DynamicScopeDemo

# Select NullPlugin via argument:
java DynamicScopeDemo null
```

Expected output on the **default run**:

```text
Plugin: DynamicScopeDemo$SafePlugin
Length: 4
```

Expected output when **passing `null` as the plugin-selection argument** (this is the mode-name string, not Java's `null` literal):

```text
Plugin: DynamicScopeDemo$NullPlugin
Caught NPE from plugin return
```

### 19.1. Three Ways an Analyzer Can Handle This Program

| Call-Graph Construction | Conclusion at `output.length()` | Assessment |
| --- | --- | --- |
| Links both `SafePlugin` and `NullPlugin` when args can be arbitrary | NPE path exists via `NullPlugin`. | **Well-founded warning** since `java DynamicScopeDemo null` reproduces it. |
| Links only `SafePlugin` on an unverified assumption that args are always empty | No NPE reported. | Risks **FN** if runtime permits passing `null`. |
| Keeps both plugins in a deployment with a **verified contract** running strictly without arguments | Reports NPE due to `NullPlugin`. | **FP for that constrained deployment**, assuming no other path reaches `NullPlugin`. |

Key takeaway: **a warning can be true over an open input set yet false when inputs are formally constrained**. Never reclassify a tool solely by running one default case; prove that **configuration and all call sites** genuinely restrict inputs as expected.

### 19.2. Error Paths and Exception Paths Differ

The NPE in `run` occurs **after `invokePlugin` returns `null`**, at `output.length()`. It is not `InvocationTargetException`, because target `NullPlugin.handle` **returned `null` normally**. Had `handle` itself thrown an exception, `Method.invoke` could wrap it in `InvocationTargetException` per the reflection API contract. Only an analyzer accurately modeling exception flow classifies the error location correctly.

### 19.3. From Example to Real Plugin/Framework Systems

In production, class names may come from config files, databases, module providers, or containers. The analyzer then needs **loadable classes, artifact versions, module permissions, receiver types, and plugin activation paths**. This experiment simulates **one reflection mechanism**; it does not reproduce every aspect of Spring, Jakarta Validation, `ServiceLoader`, AOP, or dynamic bytecode generation.

## 20. Self-Check Exercises

For each case, determine **which paths can execute**, **what information the analyzer lacks or over-includes**, and **whether enough evidence exists to classify FP/FN or it remains `UNKNOWN`**. Examples are standalone; code may need wrapping in a class/imports to compile.

### Exercise 1 — Missing Reflection Target

```java
Class<?> type = Class.forName(pluginName);
Object plugin = type.getDeclaredConstructor().newInstance();
type.getMethod("process", String.class).invoke(plugin, userInput);
```

The analyzer sees only `Method.invoke`, cannot find `process`, and misses a path to a SQL sink inside a runtime plugin. What can be concluded? What information is needed?

### Exercise 2 — Multiple Implementations, Fixed Receiver

```java
Handler handler = new SafeHandler();
String output = handler.handle(input);
return output.length();
```

Suppose `SafeHandler.handle` always returns `NonNull`; another class `NullableHandler` also implements `Handler` on the classpath. The analyzer warns of NPE by merging both. Under what conditions is this an FP?

### Exercise 3 — Generated Mapper Drops Taint

`GeneratedMapper.map(request)` copies `request.userName` from an HTTP DTO into `query.name`. The analyzer sees only the mapper's signature, treats `query.name` as clean, and misses SQL injection when concatenating that field into SQL. What is the risk? What data-flow model is needed?

### Exercise 4 — Is the Generated Guard Real?

Source contains a hypothetical `@GenerateCheck` annotation on a method. The team believes a plugin inserts `Objects.requireNonNull`, yet CI does not run that plugin. Can the NPE warning be suppressed based on the annotation? What evidence must be checked?

### Exercise 5 — `@NotNull` and a Different Entry Point

A controller runs a validator before calling a service; a scheduled job calls the service directly with a DTO whose field is `null`. The analyzer trusts `@NotNull` as holding at every callsite and reports no NPE. Why can this be an FN?

### Exercise 6 — Framework Callback Missing Under `main`

An event listener receives strings from a message queue, with no direct calls from `main` to `onEvent`. The analyzer uses only `main` as an entry point and skips the listener. What is the risk? What information must be supplied?

### Exercise 7 — Self-Invocation with Proxy-Based AOP

```java
void outer() { inner(); }
void inner() { sensitiveOperation(); }
```

Suppose a security interceptor applies only to calls to `inner` **through a proxy**. Can you claim `outer()` is always protected by the interceptor when calling `inner()`? What architectural exceptions must be noted?

### Exercise 8 — Two Different DI Profiles

Profile `prod` registers an implementation returning `null` in one case; profile `test` registers only an always non-null implementation. CI runs the analyzer with profile `test` and reports no NPEs. Is there sufficient basis to declare `prod` safe? How should scope change?

### Exercise 9 — `ServiceLoader` and Provider JARs

A service interface has two providers, yet the second provider's JAR is present only at runtime. The analyzer cannot see that JAR, while the second provider can reach a sink. What does "no warnings" mean? What metadata must be recorded?

### Exercise 10 — Proxy Runs Handler Instead of Implementation

A dynamic proxy for interface `Greeting` returns a string crafted by `InvocationHandler`; the analyzer assumes every call routes to `GreetingImpl` on the classpath. In which directions can results go wrong?

### Exercise 11 — Reflection Exceptions vs. Null Returns

`Method.invoke` calls a target that **returns `null` normally**, and the caller executes `result.length()`; another target **throws NPE inside its body**. Do both reflection failures follow the same exception mechanism?

### Exercise 12 — Source→Sink Path with Contradictory Conditions

```java
if (access <= 0) return;
if (access < 0) statement.executeQuery(sqlFromUser);
```

If the analyzer warns of injection at this sink, what path condition should you check? Must this necessarily be caused by frameworks/reflection?

### Exercise 13 — Two Analyzers at Two Build Stages

Analyzer A scans source before annotation processing; analyzer B scans bytecode after generated code exists. Both scan the same project yet report differently. Give at least two reasons **not to decide which is right merely by finding counts**.

### Exercise 14 — Raising Solver Timeout Only

A rule fails to trace HTTP sources to a sink because the analyzer lacks a plugin JAR. The team plans to raise the timeout from 30 seconds to 10 minutes. Will this recover the missing call graph? What action makes more sense?

### Exercise 15 — CI Shows 0 Findings yet Incomplete

A report logs `0 findings`, `4 unresolved reflective targets`, `2 missing generated classes`, `12 truncated paths`. Can you state "proven bug-free"? How should you state it?

<details>
<summary>Answers and Explanations</summary>

1. You cannot declare the SQL path safe. It is an **unresolved target**, carrying FN risk if a real sink exists along a feasible path. Needed: plugin JARs/runtime config, class/method/overload names, loader/module scope, and reflection/taint modeling across `invoke`.
2. If the receiver is genuinely always `SafeHandler` at the callsite—with no DI, aliasing, callbacks, or mutations changing the target—and the method always returns `NonNull`, adding `NullableHandler` to the target set causes an **FP from an overly broad call graph**.
3. Risks an **FN from missing propagation through the generated mapper**. Taint must flow from `request.userName` to `query.name` via generated source/bytecode or a method summary with accurate field mapping.
4. No. A hypothetical annotation is not a runtime guard. Verify the plugin/processor **actually ran** and the artifact/bytecode contains `requireNonNull`, plus **which exact location** the rule checks.
5. Controller validation does not protect the scheduled job path. If the job can pass a `null` field, trusting `@NotNull` at every callsite **misses a real NPE**; enforce/verify contracts across all relevant call paths.
6. Possible **FN from missed entry points and sources**. Model event dispatchers/callback registrations, entry point `onEvent`, message-queue payload parameters, and flows to sinks if any.
7. No. Under typical **proxy-based interception**, calls via `this` can bypass the proxy and advice. Weaving mechanisms or special configs can differ; verify the exact framework/mode and call path.
8. No. `prod` has a different implementation that can return `null`. The analyzer must analyze the **production configuration** or a defined profile set including `prod`, along with provider artifacts and receiver mappings.
9. `0 findings` reflects only what was modeled; runtime providers absent from the scan can contain sinks. Needed: provider JARs, service descriptors/module metadata, classpath/module path, and supported deployments.
10. The model can **miss the handler** and side effects/sinks in `InvocationHandler` (**FN**), while creating spurious paths to inactive implementations (**FP**). Model `Proxy.newProxyInstance`, handlers, and actual delegation.
11. They differ. A target returning `null` normally causes the caller to NPE **at the dereference after `invoke`**. If the target throws NPE inside its body, `Method.invoke` typically wraps it in **`InvocationTargetException`**; callers must unwrap to handle the inner cause.
12. PC `access > 0 ∧ access < 0` is **UNSAT** on the same unmodified value. The warning may be an FP from **lacking path sensitivity**, requiring no frameworks or reflection at all.
13. A may lack generated implementations/guards; B may see post-transformation code yet lack source metadata or runtime proxies. Differences also stem from **rule versions, classpaths, entry points, and models**. Compare path evidence and environments.
14. No. Raising timeouts does not supply **JARs or target summaries**. Add plugin artifacts to scope, reflection models, and accurate class loader/configs first; adjust budgets only if solver limits remain an issue.
15. No. Record **`INCOMPLETE`/`UNKNOWN`** for unanalyzed parts: reflective targets, generated classes, and truncated paths. You may state **no findings in the executed portion**, not claim safety over the entire scope.

</details>

## 21. Summary: You Must See the Real Runtime Before Trusting Warnings

**Reflection** makes targets depend on data, class loaders, and environment; **generated code** creates implementations/guards invisible to pre-build source scans; **frameworks** introduce lifecycles, dependency injection, proxies, and callbacks outside direct call chains. If the call graph or data flow **misses** key edges, the tool can **miss** bugs; if the model includes targets/states that **cannot execute**, the tool can **over-warn**. Validation contracts or security advice also hold only when the **corresponding mechanism actually runs on that path**.

FP/FN classification must rest on **a specific property, feasible paths, target sets, artifacts, deployment configuration, and model evidence**, not merely whether a warning appears or disappears after changing tools. `UNKNOWN`, timeouts, or unscanned code **never equal** `SAFE`. Pre-generation source scans, post-build bytecode, and runtime with proxies/plugins are **different views** of the same system.

When bringing Java static analysis into **IDEs, builds, and CI**, keep builds and analyzers aligned on JDK, classpath, generated artifacts, entry points, framework models, and deployment scope. For evidenced false positives, prioritize fixing models or adding narrow documented suppressions; for missed real error paths, both **fix the dangerous code** and **add detection coverage** to prevent regressions. That is how static analysis works as a verification tool with explicit boundaries, rather than treating warning counts as an absolute measure of software quality.
