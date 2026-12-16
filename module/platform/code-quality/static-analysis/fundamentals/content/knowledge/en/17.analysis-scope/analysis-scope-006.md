# Entry Points and Callability Assumptions

A Java static analysis tool can spot `userInput.length()`, division by a potentially zero denominator, or HTTP data concatenated into SQL. However, to tell whether a **warning matters to the running application**, the tool must also answer an essential question: **where can program execution start, and which components can be called from those points?**

This is the topic **“Entry Points and Callability Assumptions”** in the **Analysis Scope** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. This knowledge connects source/bytecode static analysis concepts, call graphs, control flow and data flow, abstract interpretation, security analysis, warning triage, and Java tool configuration across IDEs, builds, and CI.

Keep one core point in mind from the start: **not finding a call path from a set of entry points does not mean a method cannot be called in any situation**. A Java application can receive calls from an HTTP framework, message broker, scheduler, dependency injection, reflection, plugins, native code, a test harness, or an external application consuming a library. If the analyzer treats only `main` as an entry point, it can miss a large share of real behavior.

After this lesson, you can:

- Define **entry point**, **root**, **reachability**, **call graph**, and **analysis scope**.
- Distinguish **closed-world** and **open-world** scopes, along with their callability assumptions.
- Identify direct entry points, framework-triggered entry points, callbacks, asynchronous tasks, and public library APIs.
- Understand how entry-point selection alters the call graph, interprocedural analysis, SAST outcomes, and the likelihood of **false positives/false negatives**.
- Evaluate a warning based on **callability**, **path conditions**, **inputs**, and **environment models**, rather than merely checking whether a method appears in source.
- Design a scope configuration and verification checklist for IDEs, builds, and CI.

## 1. What Is an Entry Point?

An **analysis entry point** (sometimes called a *root* or *entry method*) is a location that the tool treats as **capable of being started from outside the analyzed graph**, thus not requiring an in-scope caller to begin tracing.

In a Java command-line application, `public static void main(String[] args)` is typically the direct starting point selected by the launcher:

```java
public final class App {
    public static void main(String[] args) {
        OrderService service = new OrderService();
        service.process(args);
    }
}

final class OrderService {
    void process(String[] input) {
        System.out.println(input.length);
    }
}
```

When analyzing a CLI app starting from `App.main`, we obtain the call path:

```text
App.main(String[])
    └── OrderService.process(String[])
          └── System.out.println(int)
```

A **top-down analysis** can use `App.main` as its root, traverse reachable calls, and compute interprocedural states along those edges.

However, an entry point here is a **choice of the analysis problem**, not a single fixed attribute of all Java code. If `OrderService` is exposed as a library and external clients may invoke another public method, the root set must change. If the app runs in an HTTP container, the JVM may start via a launcher/framework while application handlers are called by the framework with no explicit call from `App.main` in the project's source.

### Three Different Concepts That Must Not Be Equated

| Concept | Question | Example |
| --- | --- | --- |
| **Entry point** | Where does analysis begin considering calls? | `main`, HTTP handler, message listener, public API |
| **Call graph reachability** | From the chosen roots, is there a **graph-possible** call path to the method? | `main → service → repository` |
| **Path feasibility** | Do real **inputs and states** exist making all branches/conditions along that path occur? | Needs `id == null`, yet a guard already rejected `null`, making the path unfeasible |

A method **being present in the call graph** does not prove an actual execution reaches it. Conversely, a method **being absent from the call graph** is reliable only if the entry points and callable edges are modeled completely enough for the stated scope.

## 2. Modeling with a Call Graph

Let:

\[
G=(V,E)
\]

where `V` is the set of methods or calling-context nodes, and `E` is the set of possible call edges. An edge `(m,n)` means that in the model, when at `m`, the program **may** call `n`. An edge does not mean the call occurs on every run.

Let `R` be the set of roots. The set of **graph-reachable** methods is computed by starting from `R` and iterating along edges:

\[
Reach_G(R)=\mu X.\;(R\cup Succ_G(X))
\]

The notation `\mu` denotes the **least fixed point**: the smallest set containing the roots and all methods reachable through graph edges. For a finite call graph, this can be computed via DFS/BFS/worklist.

```mermaid
flowchart TD
    A["main() — root"] --> B["OrderService.handle()"]
    B --> C["Repository.save()"]
    D["WebhookController.receive() — HTTP root"] --> E["WebhookService.verify()"]
    E --> C
    X["DebugHelper.unsafe()"]:::extra
    classDef extra fill:#eee,stroke:#999,color:#222
```

In this diagram:
- If only `main()` is chosen as root, nodes along the `WebhookController` branch may remain unexplored.
- Adding `WebhookController.receive()` as a root covers the HTTP path to `Repository.save()`.
- `DebugHelper.unsafe()` has no incoming edge in the **current** graph, yet we cannot yet claim it is uncallable in any environment, configuration, or client.

**Important warning:** `Reach_G(R)` is the set **reachable in the constructed call graph**, not automatically the set of methods actually runnable. Reliability depends on root and edge completeness, especially with virtual dispatch, reflection, libraries, and native code.

### Two Analysis Directions

- **Reachability-driven / top-down:** starts from roots along the call graph. Usually focuses effort on code likely participating in the target app, yet easily misses code when roots or edges are incomplete.
- **Whole-module / bottom-up or per-method:** analyzes every method in the artifact under broad input assumptions. Can find issues in APIs not yet called internally, yet sometimes emits warnings irrelevant to a specific workload.

Both can be combined: run local checks on all methods and use reachability from roots to **rank/prioritize** rather than dropping all out-of-graph warnings.

## 3. A Java Application Has Many Kinds of Entry Points

There is no rule saying only methods named `main` can be entry points.

| Execution context | Potential root location | Who actually calls it? | Conditions to verify |
| --- | --- | --- | --- |
| **CLI application** | `public static void main(String[])` of the chosen launch class | Java launcher or bootstrap | Main class, args, launcher, classpath/module path |
| **HTTP application** | Controller/servlet handlers or route callbacks | Web server/framework | Route mapping, HTTP method, filters/security, binding |
| **Message consumer** | Message-receiving listener/handler | Broker client/framework | Subscription/topic, deserializer, retries, consumer config |
| **Scheduler** | Scheduled tasks/callbacks | Scheduler/executor/framework | Is job registered, trigger, instance, concurrency |
| **Event system** | Listeners/callbacks | Event dispatcher | Is listener registered, which events can fire |
| **Tests** | Test methods and lifecycle hooks | JUnit/TestNG/test runner | Engine, discovery, test profile/fixtures |
| **Library/JAR** | Public/exported API or SPI callbacks | Consuming application | Contracts, classpath, package/module exports, API clients |
| **Plugins** | Extension interfaces, `ServiceLoader` providers | Host/plugin framework | Provider discovery/enablement, service descriptors |
| **Native/JNI** | Callbacks from native into Java or native calls | Native runtime/host | Signatures, registration, native summaries |
| **Async** | `Runnable.run`, `Callable.call`, continuation callbacks | Executor/completion framework | Task submission, future completion, lifecycle |

There are **indirect entry points**: a method serves as a root in the model of the application component, even though a framework outside the repository is the actual caller. This is a decision to **open the analysis boundary**: external code is represented by assuming it can trigger callbacks.

## 4. Example: Looking Only at `main` Misses HTTP Handlers

Consider an illustrative Spring Web class:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
final class ReportController {
    @GetMapping("/reports/length")
    int length(@RequestParam(required = false) String text) {
        return text.length();
    }
}
```

This is an **example requiring Spring and matching web configuration**, not standalone Java SE code. On a request path where framework binding allows `text == null`, `text.length()` will throw a `NullPointerException`. Having `required = false` makes nullability critical, though final conclusions depend on the binding version/configuration and any defaults.

If the analyzer looks only for calls from `main` in **application code** without modeling how Spring registers routes, it may **fail to add** `ReportController.length` to the reachable set. Then:
- A **reachable-methods-only** scan can miss the real bug in the handler.
- A **per-method standalone** scan may still report the NPE even though the call graph from `main` lacks the handler.
- A **framework-aware** analyzer can treat the controller method as a root and attach matching precondition/binding models.

Thus the triage question is not merely “did the tool find the NPE?” but **“did it know this HTTP entry point and its parameter model?”**

### Do Not Unconditionally Infer Roots from Annotations Alone

Having `@GetMapping` does not guarantee a route **is registered** in a specific deployment. It may live in an unloaded module, an unscanned controller package, a conditionally disabled route, or an inactive profile. Conversely, routes can be registered **programmatically in code** without annotations. A conservatively sound model sometimes treats all candidate controllers as callable; results will then be broader than the actual workload.

To draw conclusions about a specific deployment, record **Spring config, component scan, dependencies, profiles, security filters, route registry, and deployed artifact** whenever they affect reachability.

## 5. Callbacks, Listeners, and Code Invoked Back from Frameworks

Consider pure Java code:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

final class EventBus {
    private final List<Consumer<String>> listeners = new ArrayList<>();

    void register(Consumer<String> listener) {
        listeners.add(listener);
    }

    void emit(String event) {
        for (Consumer<String> listener : listeners) {
            listener.accept(event);
        }
    }
}
```

The application may do:

```java
EventBus bus = new EventBus();
bus.register(value -> System.out.println(value.length()));
bus.emit("hello");
```

Here, the direct call is `bus.emit(...)`; the actual callback lies inside the lambda passed to `register`. To build the call graph, the tool must know the callback was stored in a collection, retrieved, and invoked via `Consumer.accept`.

If `EventBus` is an out-of-scope framework/library and the analyzer sees only `register`/`emit` signatures, it may **fail to see** the call edge from dispatcher to callback. A **library summary** or an assumption that any registered callback may run may be needed.

This also affects data flow: the callback receives `event` from the dispatcher, so analyzing nullness/taint inside the lambda requires knowing **conditions on `event` data**. Marking the lambda as a root with “unconstrained” arguments can be conservatively sound in some models, yet easily causes false positives if the event framework always guarantees non-null.

### “Can Be Registered” Differs from “Was Registered”

A method implementing `Listener` does not run unless an instance is registered along an actual path. On the other hand, a public library API may allow external clients to register listeners at runtime. **A conclusion true for a closed-world app may be false for an open-world library.**

## 6. Asynchronous Tasks, Schedulers, and Execution Threads

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

ExecutorService executor = Executors.newSingleThreadExecutor();
try {
    executor.submit(() -> {
        System.out.println("Run from worker");
    });
} finally {
    executor.shutdown();
}
```

The snippet submits a `Runnable` to an executor. In source, the caller directly invokes `submit`; the **lambda body** runs later via the thread/executor mechanism. A call graph that does not model `ExecutorService.submit` can miss the edge triggering `Runnable.run`.

Also distinguish:
- **Task created:** lambda or `Runnable` object exists.
- **Task registered/submitted:** the system received the execution request.
- **Task actually runs:** depends on lifecycle, executor state, cancellation, and scheduler.
- **Task completes:** also depends on exceptions, blocking, and termination conditions.

An analyzer prioritizing **safe coverage** typically assumes submitted callbacks can run; it does not necessarily prove the scheduler runs them on every execution. Also examine **happens-before, concurrency, and shared state** when warnings involve races or execution ordering.

With framework schedulers, a method carrying a schedule annotation may need to be treated as a root if the scheduler is enabled. Do not conclude “a method has no callers in application code, so it is dead code” if a framework can invoke it on a schedule.

## 7. Library APIs and the Open-World Assumption

For a **specific application**, the analyzer may see all deployed code and a defined set of entry points: this is a conditional **closed-world** model.

For a **public library**, clients outside the repository can call methods exposed by the API. Seeding roots solely from internal calls will miss issues in methods that library consumers can invoke.

```java
package example.library;

public final class TextUtilities {
    public static int length(String input) {
        return input.length();
    }

    public static String fixedName() {
        return "sample";
    }
}
```

Library analysis should treat `TextUtilities.length` as an entry point **callable from outside** depending on actual accessibility. If the contract does not forbid `null`, `length(null)` can throw an NPE; if the contract requires non-null, the analyzer can flag **violating callers** when analyzing clients.

**Do not assume every `public` method is called in every application.** Yet when providing **library-level assurances**, you cannot drop public methods just because “no callers exist in the library's own source.”

### Closed-World vs. Open-World by Assurance Scope

| | **Closed-world assumption** | **Open-world assumption** |
| --- | --- | --- |
| **Assumption** | The set of classes, entry points, and call mechanisms to consider is closed/complete in the model | External clients, subclasses, plugins, or outside calls may exist |
| **Reachability** | Can prune methods unreachable from defined roots | Must be conservative for public/exported APIs, overrides, and callbacks |
| **Advantage** | Narrows scope, lowers cost, fewer workload-irrelevant warnings | Suits library analysis / future extensibility |
| **Risk** | Missing roots/framework/native code causes false negatives | Too many roots/targets can cause false positives and higher cost |
| **Appropriate conclusion** | “In this deployment and entry points A, no path to B was found” | “External callers invoking B cannot be ruled out if the API permits it” |

Closed-world **does not mean code is proven incapable of plugins/reflection**. It is a **modeling choice**: all activation paths within the scoped domain are assumed known. If that assumption fails, reachability conclusions resting on it are no longer trustworthy.

### Public APIs Also Depend on Modules and Environment

Java has `public`, `protected`, package-private, `private`; JPMS adds `exports`, `opens`; reflection and method handles have their own access rules. A `public` method in an unexported package is not the same as a public API reachable from every module. Conversely, do not assume a private method **cannot run**: it can be called by same-class code, authorized reflective access, or appropriate generated code.

When setting roots for a library, use the **actual API surface** and declared **extension points**, rather than merely filtering on the `public` keyword or counting internal callers.

## 8. Virtual Dispatch: One Call Can Reach Multiple Implementations

Consider this Java code:

```java
interface Notifier {
    void send(String message);
}

final class EmailNotifier implements Notifier {
    public void send(String message) {
        System.out.println("email: " + message);
    }
}

final class LogNotifier implements Notifier {
    public void send(String message) {
        System.out.println("log: " + message);
    }
}

static void notifyOnce(Notifier notifier) {
    notifier.send("ready");
}
```

In source, `notifyOnce` calls `Notifier.send`. At runtime, dispatch may reach `EmailNotifier.send`, `LogNotifier.send`, or another valid implementation. The **call graph** needs a set of possible call targets; algorithms differ in how they approximate it.

| Conceptual approach | How candidate targets are chosen | Trade-offs |
| --- | --- | --- |
| **CHA — Class Hierarchy Analysis** | Based on inheritance/`implements` relations and known classes | May include implementations never instantiated; if classpath is incomplete or open-world unhandled, risks missing targets |
| **RTA — Rapid Type Analysis** | Typically filters to types seen instantiated within the analyzed scope | Fewer spurious edges, yet depends on roots and allocation modeling; unseen reflection/DI may be missed |
| **Points-to analysis** | Uses receiver abstract object/type sets at the call site | Can be more precise, higher cost, still relies on heap modeling |
| **Context-sensitive analysis** | Distinguishes caller/receiver contexts | Reduces call-path merging, costs more time/memory |

If the analyzer sees no `new EmailNotifier()` in source because the **framework instantiates it via reflection**, a call graph relying purely on explicit allocations can miss `EmailNotifier.send`.

Conversely, an analysis keeping every implementation on the classpath may warn on a branch never chosen in this deployment, producing a **potential warning** that requires checking configuration.

### A Call Graph Edge Does Not Prove Branch Feasibility

Suppose a method can call `dangerous()` type-wise, yet a guard always rules out a certain state. The call graph typically retains the edge because it approximates **possible** calls without solving all path constraints. Proving reachability to the exact buggy statement may require **path-sensitive data-flow**, SMT solving, or concrete tests.

## 9. Reflection, ServiceLoader, and Plugins

### Reflection

```java
Class<?> type = Class.forName(className);
Object instance = type.getDeclaredConstructor().newInstance();
type.getMethod(methodName).invoke(instance);
```

`className` and `methodName` are resolved at runtime. If the tool does not know the possible values of those strings, it may fail to determine exactly which method is called.

Analysis strategies include:
- **String/constant propagation:** when class/method names are constants or derived from bounded data.
- **Reflection modeling:** summarizing reflection APIs and object-creation paths.
- **Conservative fallback:** assuming broader candidate targets when information is unclear.
- **Configuration hints:** letting users declare entry points, classes, fields, or callbacks accessed at runtime.

**Trade-off:** expanding targets too broadly increases false positives; ignoring reflection causes false negatives.

### ServiceLoader

```java
import java.util.ServiceLoader;

for (PaymentProvider provider : ServiceLoader.load(PaymentProvider.class)) {
    provider.pay();
}
```

`PaymentProvider` here is a hypothetical interface. Providers may be declared through service metadata inside JARs or modules. Searching only for `new ProviderImpl()` in source can miss implementations created by `ServiceLoader`.

Knowing which providers are actually available depends on **packaged artifacts, module/service descriptors, class loaders, and deploy configuration**. In plugin systems, the implementation set can even change without editing main source.

Neither treat an `implements PaymentProvider` class as guaranteed to run, nor prune it merely for lacking an internal `new`.

## 10. Initialization, Constructors, and Lifecycle Also Belong to Scope

A tool can analyze a `run` method while ignoring **state established before `run`**.

```java
final class Settings {
    private static final String DEFAULT_REGION = chooseRegion();

    private static String chooseRegion() {
        return System.getProperty("region", "ap-southeast");
    }

    static String region() {
        return DEFAULT_REGION;
    }
}
```

Java specifies **class initialization** rules: `<clinit>` runs at class initialization points per JVM semantics, not necessarily merely because a class was loaded or referenced in source. Calling `Settings.region()` can trigger class initialization before returning, depending on environment properties.

To model `region()` accurately, an analyzer must account for:
- What state constructors and instance initializers establish.
- Static initialization and class initialization order.
- Lazy initialization or singletons wired by frameworks.
- Configuration state and environment inputs read during initialization.

**An entry point is not just a method name**: it also includes the **initial state** assumed when the method is called. A helper that looks safe on a fully initialized object may be unsafe if invoked inside a constructor before all fields are valid.

## 11. Standalone Method Analysis vs. Entry-Point Analysis Yields Different Results

Consider a helper:

```java
final class ArrayAccess {
    static int at(int[] values, int index) {
        return values[index];
    }
}
```

When analyzing the **method in isolation**, parameters may be treated as **unconstrained inputs** such that:
- `values` can be `null`;
- `index` can be negative or ≥ array length;
- leading to NPE or `ArrayIndexOutOfBoundsException`.

Considering only one caller:

```java
static int fromValidatedRequest(int[] values, int index) {
    if (values == null || index < 0 || index >= values.length) {
        return -1;
    }
    return ArrayAccess.at(values, index);
}
```

On the caller's path actually calling `ArrayAccess.at`, the guard ensures the array is non-null and the index is in bounds. **Interprocedural analysis tracking conditions from the caller** can prove no NPE/index exception occurs at that helper call.

**Do not rush to suppress** the finding in `ArrayAccess.at` just because this caller is safe: if `at` is also called from a public API, other tests, framework callbacks, or library clients, unconstrained arguments can still be passed directly.

### Two Valid Scopes Answering Two Different Questions

1. **Method-local safety:** is the helper safe for **all inputs permitted by its contract**?
2. **Application-entrypoint safety:** from the defined roots and callers in a specific deployment, is there a valid path to the bug?

To design a robust library, focus on question (1). To prioritize warnings for a specific workload, question (2) can help—provided its bounds are stated clearly.

### Do Not Conflate Warning Categories

In this example, an analyzer might:
- Report **possible NPE** because there is no non-null contract.
- Report **possible out-of-bounds** due to missing range constraints.
- Report nothing if supplied accurate preconditions.
- Report “method unreachable from current roots” if there is one root and the call graph lacks callers.

These four results do not contradict if produced under **different sets of assumptions**.

## 12. Test Entry Points Are Not Automatically Production Entry Points

JUnit can instantiate classes, run lifecycle hooks, and invoke test methods without a developer-written `main`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class CalculatorTest {
    @Test
    void verifiesAddition() {
        assertEquals(5, Calculator.add(2, 3));
    }
}
```

When a tool also analyzes test sources, distinguish:
- **Production application roots:** from deployed launchers/HTTP/messages/schedulers.
- **Test roots:** methods discovered and invoked by the test engine along with fixtures/hooks.
- **Build-time roots:** annotation processors, code generators, build plugins; not necessarily present in product runtime.

A method called only in tests **does not become a production execution path**. However, production code may be exercised by tests with broader inputs than usual workloads; this helps test API boundaries and catch bugs before new callers arrive.

Some tests rely on reflection or framework lifecycles, so an analyzer inferring call graphs solely from explicit calls in test source can still miss actually executed test methods.

## 13. Entry Points and Source–Sink Security Analysis

In **taint analysis**, the question is not just “does a sink appear?” but:
1. At which entry points can untrusted data **sources** enter?
2. Which calls, fields, and assignments does the data pass through?
3. Are there **guards/sanitization/parameterization** changing safety conditions?
4. Can the **sink** be invoked along that path?
5. Which environment/objects make the path truly feasible?

Controller example:

```java
// Example requiring Spring Web and JDBC configured.
@GetMapping("/find")
List<String> find(@RequestParam String q) throws SQLException {
    String sql = "SELECT name FROM users WHERE name = '" + q + "'";
    try (Statement s = connection.createStatement();
         ResultSet rows = s.executeQuery(sql)) {
        // Convert ResultSet to List<String>...
    }
    return List.of();
}
```

This is an **abbreviated illustrative snippet**: `connection` is assumed provided, and result conversion is unimplemented, returning an empty list. The analytical meaning is that **HTTP data `q` flows into the SQL string before `executeQuery`**; string concatenation creates SQL injection risk if the route/call path is active.

If the engine knows only `main`, it may miss both the **HTTP source** and the **path to the sink**. If it treats every method as a root without marking parameter `q` as HTTP data, it can still **miss the taint** even while seeing the sink.

A sound framework model needs **a pair of facts**:
- **Root/callability:** the controller method can be invoked by the framework.
- **Input/source semantics:** the `@RequestParam` parameter comes from the request and is typically untrusted data.

Hence, **adding entry points alone is not enough** for security SAST. Data-source models and safety conditions on sensitive APIs are also required.

## 14. Security Filters, Routes, and Access Control: Reachability ≠ Exploitability

A route can exist and be callable yet be blocked by **authentication/authorization middleware** before reaching the handler, or restricted to a specific role.

Distinguish:

| Level | Meaning | What is not yet proven? |
| --- | --- | --- |
| **Method declared** | Method declaration exists in artifact | Whether method is registered/has callers |
| **Reachable in call graph** | Edge path exists from chosen roots in the graph | Whether real requests pass guards/filters |
| **Route registered** | Framework maps to the method | Whether every request/role has permission |
| **Path feasible** | States/inputs exist passing guards in the model | Whether path actually triggers and fails at runtime |
| **Concrete replay** | A test environment observed the behavior | Whether production impact or exploitability matches |

**Example:** a controller accepts arbitrary input while a security filter permits only admins. A SAST report can still be right that **admin input** can reach the sink; yet claiming “unauthenticated users can definitely exploit this” overreaches unless a filter-bypass path is proven.

Conversely, do not mark a sink safe just because a security annotation exists when the analyzer **has not confirmed** it is enforced on that exact call path, proxy/filter, and configuration. Framework contracts must be checked alongside deployment and analysis assumptions.

## 15. When Is an Entry-Point Set Too Narrow or Too Broad?

### Entry-Point Set Too Narrow

```text
Roots = {App.main}
Omitted:
  - Spring controllers
  - scheduled jobs
  - Kafka listeners
  - public library APIs used by external clients
```

**Possible impact:** missing call-graph edges, severed data flow, vulnerabilities in callbacks unscanned in reachable-only mode. This is a risk of **false negatives due to missing scope**.

### Entry-Point Set Too Broad

```text
Roots = every method in all dependency JARs
Input = any type-compatible value
Every virtual target = runnable
```

**Possible impact:** huge path/state explosion, warnings in undeployed/never-called code, false positives due to missing preconditions and environment constraints. This is the classic trade-off of **conservative open-world** assumptions.

### Balancing by Objective

- **Specific backend application:** seed from routes, listeners, schedulers, startup hooks, and public interfaces invoked by external systems.
- **Shared library:** seed from public/exported APIs, SPIs, and extension points; do not drop methods merely for lacking internal callers.
- **Security analysis:** prioritize entry points carrying untrusted input and paths to critical sinks, without omitting callbacks outside HTTP requests.
- **Style or local AST patterns:** can scan whole modules without a call graph; missing roots therefore do not affect all rules equally.
- **Code review of a change:** focus on changed methods and related callers/callees while noting uncovered assumptions.

A decision “not to scan tests” differs from “tests are not production roots”; both can make sense, yet you must distinguish **excluding files from scanning** from **excluding methods from reachable paths**.

## 16. Limits of “Unreachable” Conclusions

Some tools report **dead code/unreachable methods**. Distinguish:

1. **Unreachable statements in a method's CFG:** e.g., after an unconditional `return` (where the language allows expressing/compiling it). This is intraprocedural control-flow analysis.
2. **Methods unreachable from a root set:** methods lacking a path in the **constructed call graph**.
3. **Never executed in tests:** not observed in a specific test suite.
4. **Cannot be called by any client:** a strong claim about the entire environment/application, requiring complete scope proof.

These concepts are not equivalent. A method with zero test coverage can still run in production; a method absent from a `main`-rooted graph can still be invoked by a framework; a method present in the graph can still sit on an unfeasible path.

**Especially before deleting code:** delete a method labeled dead only after checking:
- Calls via reflection/JNI, serialization, plugins, or configuration.
- Public APIs and backward compatibility.
- Test/runtime discovery and framework conventions.
- Whether the module/JAR is consumed by other clients.
- Environment configurations, feature flags, and scheduled jobs.

An “unreachable from configured roots” report is useful evidence for **one scope**, not automatic permission to delete APIs.

## 17. Scope Errors Causing False Positives and False Negatives

| Assumption or omission | Example | Potential impact |
| --- | --- | --- |
| **Missing real entry point** | `@RestController` not seeded | Misses real bug path → false negative in reachable-only analysis |
| **Missing callback edges** | `Executor.submit` not linked to `Runnable.run` | Misses data/exception flow in tasks |
| **Ignoring reflection** | `Class.forName` instantiates handler from config | Fails to see executed implementation |
| **Assuming every public method receives arbitrary inputs** | Helper only called after guards in a closed app | May report paths unfeasible in that app |
| **Overly broad CHA** | Includes implementations never instantiated in this deploy | Can create false positives and extra cost |
| **Overly narrow RTA from missing dynamic allocations** | Bean created via DI/reflection lacks `new` | Can miss real targets |
| **Missing environment preconditions** | Assumes unauthenticated user reaches admin-only route | Overstates exploitability |
| **Blindly trusting annotations** | Assumes validation/transactions always run | May miss bugs or misjudge paths |
| **Inspecting bytecode in stale artifacts** | CI scans version lacking recent code | Analyzed code scope diverges |
| **Classpath missing dependencies** | Method resolution incomplete | Both false warnings and missed edges, depending on engine |

**Not every bug outside roots is a false positive.** If a library exposes APIs to external clients, a warning in such a method can be critical even with no internal callers. Before classifying, determine whether the **protected target is a specific deployment or a library API**.

A useful triage technique is attaching **scope tags** to each warning:
- `REACHABLE_FROM_CONFIGURED_ENTRYPOINT`;
- `LOCAL_ISSUE_IN_METHOD`;
- `PUBLIC_API_POTENTIAL`;
- `UNREACHABLE_IN_CURRENT_MODEL`;
- `FRAMEWORK_OR_REFLECTION_UNKNOWN`.

These tags are **report design examples**, not a universal standard used by every tool. They help readers understand **why** a finding has or lacks a call path.

## 18. Analysis Scope Is Multi-Dimensional, Not Just a List of Roots

A Java analysis configuration involves many interrelated choices:

| Scope dimension | Question |
| --- | --- |
| **Artifacts/source sets** | Scanning `src/main/java`, build bytecode, generated code, tests, or which dependencies? |
| **Entrypoints** | Are roots CLI, HTTP, scheduled jobs, message listeners, public APIs, tests, or plugin callbacks? |
| **Call graph model** | Includes virtual dispatch, reflection, dynamic loading, native callbacks, and framework edges? |
| **Input assumptions** | Can parameters be null? Is data from HTTP/DB/broker treated as untrusted? |
| **Environment assumptions** | Which profile, route registration, roles, config, DB state, and Java version? |
| **Analysis sensitivity** | What level of flow/path/context/field/object sensitivity? |
| **Library summaries** | Which APIs have non-null contracts, taint sources/sinks, or resource effects? |
| **Resources** | Timeouts, recursion depth, loop unrolling, solver budget, memory limits? |
| **Properties** | Checking nullness, resources, security, taint, or only style/metrics? |

Changing roots can heavily impact interprocedural rules while **leaving variable-naming rules unchanged**. Likewise, adding a dependency JAR can supply a virtual call target without altering the AST source code of the method under review.

When comparing two CI runs, preserve/record these dimensions. If warning count drops from 300 to 50 after changing call-graph configuration, you cannot conclude the code improved: the engine may have **lost entry points or skipped modules**.

## 19. Workflow for Identifying Entry Points in a Java Application

A repeatable approach:

1. **Define the goal:** checking a backend deployment, an API library, a CLI app, or a test artifact?
2. **Inventory in-scope artifacts:** built modules, generated bytecode, dependencies requiring models, and runtime profiles.
3. **Inventory external triggers:** HTTP routes, broker topics, schedulers, servlet lifecycles, plugin loaders, test runners, and public APIs.
4. **Define roots or harnesses:** add matching framework callbacks; if unsupported directly, create tool-supported summaries/harnesses rather than treating all methods as roots without explanation.
5. **Specify inputs and initial state:** parameter binding, nullability, authentication, lifecycle, class initialization, object construction.
6. **Build/inspect the call graph:** check callbacks, virtual targets, and critical reflection/service-provider/native edges.
7. **Trace sample paths:** pick a route and trace down to business services, repositories, and sinks; cross-check with runtime flows/tests if feasible.
8. **Record exclusions/limits:** unknown dynamic plugins, libraries lacking source, environments differing from production.
9. **Run analysis and classify findings:** separate local warnings, reachable warnings, public API concerns, and unknowns.
10. **Save configuration in CI:** bind analyzer version, commit, artifact, source set, and assumptions to the report.

### Two Checks to Combine

- **Static sanity check:** verify key handlers appear in the root list and core services are reachable.
- **Dynamic smoke/integration check:** invoke a few routes/jobs/listeners in a test environment to verify key paths actually execute, then compare against the model.

Tests do not prove every path is covered; yet they can catch a **serious configuration error** when a framework executes a handler the analyzer thought unreachable.

## 20. Scope Configuration Examples for Three Objectives

### 20.1. CLI Batch Application

```text
Artifact: batch.jar
Roots: BatchMain.main(String[])
Input model: command-line args, environment variables
Callbacks: Executor/Runnable if batch uses worker threads
External effects: file, database, network
Goal: NPE, resource leaks, argument validation
```

Common mistake: seeding only `main` while missing jobs invoked via a framework scheduler instead of CLI in another deployment.

### 20.2. Spring Web Service

```text
Artifact: service classes and selected dependencies
Roots: registered HTTP handlers, scheduled jobs, message listeners
Input model: request params/body, headers, broker messages
Framework model: binding, validation, filters, DI, proxies
Dynamic calls: reflection and generated/proxy components
Goal: nullness, taint source-to-sink, resource/contract checks
```

Common mistake: recognizing controller methods without marking request values as **tainted**, or missing handlers registered via dynamic routing.

### 20.3. Public Java Library

```text
Artifact: library classes/API surface
Roots: exported public APIs, extension points, and SPI callbacks
Input model: callers may supply any value allowed by declared contracts
World assumption: open to unknown client implementations
Goal: API pre/postconditions, nullness, resource safety
```

Common mistake: dropping all methods not called inside library source; this eliminates defect detection for future clients.

These three configurations are **mental models**, not valid config syntax for any specific tool. Each engine has its own syntax for declaring roots, library models, or custom sources/sinks.

## 21. Reading Warnings Across IDEs, Builds, and CI

A warning may state:

```text
Potential null dereference
Location: ReportController.length(String)
Receiver: text
Reachability: unknown from configured main()
Framework route: GET /reports/length (not modeled)
```

Do not immediately conclude “unreachable, no need to fix.” Answer:

1. Is `ReportController` **registered** in the relevant deployment?
2. Can requests supply or omit `text` under current binding/config?
3. Is there validation/a guard running before `length()`?
4. Does the tool seed HTTP handlers and parameter nullness models?
5. Is there an integration test for missing parameters on this route?
6. Does the warning target a **production workload**, public library, or method-local contract?
7. If information is insufficient, status should be **needs verification** rather than false positive.

**In the IDE**, local analysis still finds nullness patterns even without a complete application call graph. **In the build**, analyzing accurate bytecode/dependencies improves call resolution. **In CI**, monitor changes to roots/models to prevent warning counts from dropping due to accidentally omitted endpoint groups.

Java tools such as Error Prone, PMD, SpotBugs, and deep SAST engines have **different support levels for call graphs, framework entry points, and data sources**. Some rules do not use reachability; interprocedural rules depend heavily on it. When setting policy, consult the **actual capabilities of each rule and tool version**, without assuming every analyzer behaves like a whole-program verifier.

## 22. Common Misconceptions

| Misconception | More accurate interpretation |
| --- | --- |
| “Java has only one entry point: `main`.” | CLIs usually use `main`; frameworks, test runners, hosts, and library clients trigger other methods. |
| “No callers in source means the method is dead.” | Callbacks, reflection, generated code, and external clients can call it. |
| “A public method is guaranteed to be called.” | `public` is an access modifier, not proof of an execution path. |
| “Having `@GetMapping` means the route is open in production.” | Depends on registration, profiles, security, and deployed artifacts. |
| “A path in the call graph means the bug will occur.” | The call graph approximates calls; path constraints and contracts must be checked. |
| “Absence from the call graph means uncallable.” | Reliable only with complete roots/call targets in scope. |
| “RTA is always more accurate than CHA.” | RTA can be tighter in a closed world, yet easily misses targets from unmodeled dynamic allocations/reflection. |
| “Making every method a root prevents missed bugs.” | Broad roots cannot compensate for wrong semantics, missing sources/sinks, heap models, or search limits. |
| “Tests don't run the method, so production doesn't either.” | Test coverage measures the test suite, not the whole production workload. |
| “The route has a filter, so all internal security warnings are wrong.” | Determine who can access it, concrete paths, and impact; admins or authorized actors can still trigger bugs. |
| “Adding roots is enough for taint analysis.” | Input models, sources, propagation, sinks, and path semantics are also needed. |
| “Fewer warnings after changing scope means better code.” | The engine may have lost artifacts, entry points, or call-graph targets. |

## 23. Self-Check Exercises

**Exercise 1 — Choosing CLI roots.** An application has `BatchMain.main` calling `JobService.run`. A method `DebugTools.reset` is defined with no callers in the artifact set. Can we conclude `DebugTools.reset` can absolutely never execute? Why?

**Exercise 2 — Spring handler.** A controller has `@PostMapping("/orders")`, yet source has no direct call to the handler method. The analyzer starts only from `main` and marks the handler unreachable. Give two reasons to re-check that conclusion.

**Exercise 3 — Closed-world vs. open-world.** A public library utility can throw an NPE on null input, yet has no internal callers. What root set is appropriate when assuring **library** safety?

**Exercise 4 — Callbacks.** A program calls `executor.submit(task)`, yet the tool does not model `Runnable.run`. Which warnings can omitting this call edge affect? Can we assert the task definitely runs immediately after submission?

**Exercise 5 — CHA vs. RTA.** An interface has three implementations, yet application code has only one explicit `new`. How many targets can CHA include compared to RTA? Why can RTA be unsound if DI instantiates another implementation via reflection?

**Exercise 6 — Method-local vs. application-level.**

```java
static int at(int[] a, int i) {
    return a[i];
}

static int checked(int[] a, int i) {
    if (a == null || i < 0 || i >= a.length) {
        return -1;
    }
    return at(a, i);
}
```

If `checked` is the only caller in a closed-world application, is a “possible out-of-bounds” report in `at` necessarily a reachable bug? What if `at` is a public API with external clients?

**Exercise 7 — Sources and entry points.** A tool includes HTTP controllers as roots yet does not treat `@RequestParam` as untrusted data. Why can it still miss SQL injection paths?

**Exercise 8 — Unreachable.** A method is called only via `ServiceLoader`. The tool ignores service metadata and flags the method as dead. Which components should you inspect before agreeing to delete the code?

**Exercise 9 — Classifying conclusions.** Distinguish “method is in the call graph,” “path is conditionally feasible,” “tests executed the method,” and “business defect is confirmed.”

**Exercise 10 — Scope in CI.** After upgrading analyzer configuration, warnings drop sharply. Propose a short checklist to determine whether this is improved precision or dropped roots/artifacts.

### Suggested Answers

1. No. You can only say the method is unreachable from the modeled roots/edges. Clients, plugins, reflection, or another profile may invoke it.
2. The framework can **register and invoke** the method from HTTP without direct calls; check route registration, dependencies, profiles, framework callers, and input binding.
3. Treat **public/exported APIs and extension points** as potential roots per contract, not just internal library callers.
4. It can miss NPEs, resource leaks, taint, or exceptions inside `task.run`. Submitting does not guarantee the task runs immediately or completes on every execution.
5. CHA can include multiple hierarchy-compatible implementations, whereas RTA filters to types seen allocated. DI/reflection can instantiate implementations absent from explicit `new` calls, causing RTA to miss targets.
6. With caller `checked`, the guard rules out null and out-of-bounds indices before the call; the method-local finding is not automatically an application-reachable bug from that caller. If `at` is called directly by library clients, bad inputs remain a concern requiring a contract or guard.
7. A root answers only **where calls can start**; it does not mark request values tainted or track them to sinks. Missing source models cause false negatives despite a call path.
8. Inspect service descriptors, module declarations, class loaders, registered/enabled providers, host clients, and runtime/tests using plugins before deleting.
9. A call graph holds **model edges**; a feasible path requires satisfiable constraints; test execution is dynamic evidence for specific inputs; confirmed defects also require checking contracts/safety properties.
10. Compare artifacts/source sets, roots, classpaths/dependencies, framework models, reflection/virtual edges, rule config, budgets, tool version, sample routes, and test coverage. Never conclude quality improved solely from a drop in total warnings.

**Key Takeaway:** **Entry points** are where analysis assumes a program can begin receiving control from outside its scope; the **call graph** helps deduce which methods can be invoked; **path feasibility** and contracts decide which paths can actually lead to bugs. Too narrow a root set or missing callback/reflection models can cause **false negatives**, while too broad a scope and unconstrained input assumptions can increase **false positives**. When using Java static analysis in IDEs, builds, and CI, state **which application or library, which entry points, which environment, and what assurance level** before interpreting a method as reachable, unreachable, or safe.
