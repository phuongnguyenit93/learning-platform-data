# Distinguishing Language-Specified Behavior from Framework Assumptions

In Java static analysis, reasoning about "what is guaranteed to happen?" must start from **program semantics**. An `int` addition has overflow behavior defined by the language; calling a method on a `null` reference can throw `NullPointerException`. Conversely, a method annotated with `@Transactional` gets transaction management only via the framework's mechanisms, configuration, and call paths; the annotation name alone does not make the JVM open a transaction.

That is the core focus of **"Distinguishing Language-Specified Behavior from Framework Assumptions"** in the **Types and Semantics** chapter of module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Separating semantic layers lets source or bytecode tools build CFGs, run dataflow analysis, apply abstract interpretation, and enforce bug rules with transparent assumptions. This also lays the groundwork for accurate warning triage, avoiding false positives, and integrating Java analysis into IDEs, builds, and CI.

After this lesson, you will be able to:
- Identify which conclusions come from Java/JVM rules and which depend on the standard library, frameworks, and runtime configuration.
- Conditionally analyze scenarios involving `null`, integers, types, exceptions, threads, and annotations.
- Explain why the same Spring or Jakarta Validation code can behave differently when invoked via a container versus called directly.
- Formulate and verify analyzer assumptions about frameworks before relying on them to suppress warnings.
- Read a warning following the structure: **language fact → environment assumptions → data path → conclusion and confidence**.

## 1. Semantic Layers Must Not Be Conflated

When saying "Java guarantees this," identify **which layer** provides the guarantee:

| Layer | Source of behavior | Examples | Implication for static analysis |
| --- | --- | --- | --- |
| **Java language** | Syntax, types, expressions, statements, exceptions, and the Java Memory Model (JLS) | `int` has fixed bit width; operand evaluation order; references can be `null` | Rules apply reliably to valid Java code under the matching language version/semantics |
| **JVM / bytecode** | JVM specification, verification, and bytecode execution | `invokevirtual`, `checkcast`, `monitorenter`, class initialization | Bytecode analysis must accurately model stack, opcodes, linkage, and exceptions |
| **Standard library API** | JDK API contracts | `Objects.requireNonNull`, `Math.addExact`, `List.get` | Must use the exact API contract rather than guessing from method names |
| **Frameworks / external libraries** | Framework contracts and releases, integration mechanics, application config | Spring `@Transactional`, `@Async`, Jakarta Bean Validation, dependency injection | Conclusions hold **only if** framework conditions are verified |
| **Application and environment** | Business constraints, invariants, data, config, container, proxies, external systems | "Every request goes through a controller", "every repository runs in a transaction" | **Assumptions requiring evidence**, not automatic consequences of Java syntax |

These layers interact. Java specifies how a method is invoked; yet **which method actually executes** can depend on dynamic dispatch, proxies, reflection, or dependency injection config. Framework specifications cannot replace language semantics either: a framework-read annotation remains plain metadata under Java rules unless a code generator, compiler plugin, agent, or runtime processes it.

Notably, "specified by the language" does not mean "every run is identical": the Java Memory Model allows multiple valid observable orders in multithreaded programs, and libraries can return different outputs depending on inputs or environments. A **guarantee** here is the set of rules and permitted behaviors under the model, not a single fixed output in all circumstances.

## 2. Examples of Behavior Defined by Java Itself

### 2.1. `null` Values and Dereferences

~~~java
static int countLetters(String text) {
    return text.length();
}
~~~

Parameter `text` has reference type `String`; that type declaration **does not guarantee non-`null`**. If `text == null` and execution reaches `text.length()`, the dereference throws `NullPointerException`. A nullness analyzer can warn purely on language grounds, needing no framework knowledge.

Key distinctions:

- **Maybe null:** no evidence yet rules out null.
- **Definitely null:** path condition establishes null, e.g., inside `if (text == null)`, assuming no relevant mutation.
- **Definitely non-null:** a reliable check, assignment, or constraint rules out null along that path.

~~~java
static int safeCount(String text) {
    if (text == null) {
        return 0;
    }
    return text.length(); // text is non-null on paths reaching here
}
~~~

Here, the conclusion after `return 0` rests on **control flow and Java conditional semantics**, not framework annotations. With aliasing, mutable fields, or concurrency, deeper analysis must also consider state changes between reads.

### 2.2. Signed Integers and Overflow

~~~java
static int increment(int value) {
    return value + 1;
}

int result = increment(Integer.MAX_VALUE);
// result == Integer.MIN_VALUE
~~~

For ordinary `int` addition, Java uses 32-bit signed integers and computes results within 32 bits; **it does not automatically throw an exception on overflow**. This is a language rule analyzers use to flag integer overflow risks.

If overflow must be rejected, use an API with a different contract:

~~~java
static int checkedIncrement(int value) {
    return Math.addExact(value, 1);
}
// Math.addExact(Integer.MAX_VALUE, 1) throws ArithmeticException.
~~~

`Math.addExact` is a **standard library API contract**, not a change to `+` operator semantics. When analyzing, never treat every addition like `addExact`, nor assume every method named "add" checks overflow.

### 2.3. Evaluation Order and Short-Circuit Expressions

~~~java
static boolean valid(String input) {
    return input != null && !input.isBlank();
}
~~~

Java evaluates the left operand of `&&` first; if it is `false`, the right operand **is not evaluated**. Thus `input.isBlank()` never runs when `input == null`. This is a classic case where a naive rule scanning for "method calls on nullable variables" while ignoring **short-circuit control flow** generates false positives.

Replacing `&&` with `&` on two `boolean` operands evaluates both sides; `input == null` then calls `isBlank()` and fails. Changing a single token alters the path's semantics.

### 2.4. Types, Casts, and Limits of Generics

~~~java
Object value = "hello";
String text = (String) value;    // Succeeds in this execution.
Integer number = (Integer) value; // ClassCastException.
~~~

Java checks reference casts at runtime when needed; a syntactically valid cast **does not guarantee success**. Meanwhile, Java's generics check types mostly at compile time and apply **type erasure**. Do not infer that the JVM checks every element against `List<String>` on all data paths: raw types, reflection, or unsafe code can cause *heap pollution*.

Type-based conclusions hold only when the analyzer knows **precise types**, subtype relations, and where code might break invariants. With bytecode from libraries compiled differently, checks must rely strictly on information actually present.

### 2.5. Synchronization Does Not Make Every Operation Atomic

~~~java
class Counter {
    volatile int value;

    void increment() {
        value++; // Read, add, write: not a single atomic update.
    }
}
~~~

`volatile` provides visibility and ordering guarantees under the Java Memory Model, yet **does not turn `value++` into an atomic increment**. Multiple threads can still lose updates. To ensure atomic increments, use `AtomicInteger.incrementAndGet()` or proper locking.

When an analyzer claims code is "thread-safe," it must account for both language/JMM rules and application synchronization; never infer field safety merely because a class is registered as a framework singleton.

## 3. Annotations Can Be Metadata, Not Self-Enforcing Java Rules

Java annotations can be processed by the compiler, annotation processors, analysis tools, libraries, or frameworks. An annotation's presence **does not mean** the JVM automatically enforces the policy suggested by its name.

| Annotation / contract | What Java directly guarantees | What may happen if a tool/framework supports it |
| --- | --- | --- |
| `@Override` | Compiler verifies the declaration actually overrides/implements validly | No runtime container needed for this check |
| `@Deprecated` | Metadata and compiler/tool warning mechanisms | Tools may warn at API call sites |
| `@Nullable` / `@NonNull` (various libraries) | Does not turn a reference type into a non-null type in Java's standard type system | Analyzers/IDEs may treat it as a nullness contract; some processors generate runtime checks |
| `@NotNull` / `@NotBlank` from Jakarta Validation | Java does not automatically scan and validate objects upon creation | A validation provider can check constraints **when invoked** per integration wiring |
| Spring `@Transactional` | Annotation alone does not force the JVM to open/commit/rollback transactions | A transaction interceptor can wrap calls via configured proxies or weaving |
| Spring `@Async` | Java does not automatically dispatch the call to another thread | Framework may route eligible calls to a configured executor |

An important nuance: some annotations **genuinely trigger compile-time checks or code generation**, such as `@Override` understood by the compiler or annotations handled by annotation processors. The right rule is therefore not "every annotation is merely documentation," but **identify who consumes the annotation, in which phase, and with what exact guarantees**.

### Example: Jakarta Bean Validation Takes Effect Only When Triggered

~~~java
import jakarta.validation.constraints.NotBlank;

class CreateUserInput {
    @NotBlank
    public String username;
}

static int usernameLength(CreateUserInput input) {
    return input.username.length();
}
~~~

`@NotBlank` describes a constraint for a Bean Validation–compliant validator. Java **does not automatically invoke the validator** whenever a `CreateUserInput` is instantiated or passed to a method. After `new CreateUserInput()`, field `username` defaults to `null`; calling `usernameLength` right away throws `NullPointerException`.

A Spring MVC application might write:

~~~java
@PostMapping("/users")
void create(@Valid @RequestBody CreateUserInput input) {
    service.create(input.username);
}
~~~

If the endpoint actually enters a properly configured request-processing pipeline and validation executes successfully, the constraint on `username` may be verified **before** the handler body runs. Yet that is a **conditional** conclusion: it requires a validation provider, Spring MVC integration, invoking the handler through the framework, and compatible configuration/versions. Calling `create(input)` directly from Java code bypasses HTTP binding and validation.

Moreover, **"validated" does not equal "sanitized for every sink"**: `@NotBlank` checks only non-empty/non-whitespace content, providing no protection against SQL injection, XSS, or arbitrary business rules.

## 4. Classic Case: `@Transactional` and Call Paths Through Spring Proxies

In a Spring application using **proxy-based** transaction management, the annotation is typically read and applied by an interceptor **when the call passes through an appropriate proxy**. Consider this illustrative example:

~~~java
@Service
class OrderService {
    private final OrderRepository repository;

    OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void saveOne(Order order) {
        repository.save(order);
    }

    public void saveTwo(Order first, Order second) {
        this.saveOne(first);
        this.saveOne(second);
    }
}
~~~

If another component calls `orderService.saveOne(order)` through the Spring-managed proxy and transaction conditions are met, the interceptor can start or join a transaction per configured attributes. However, `this.saveOne(...)` inside `saveTwo` **does not pass through the outer proxy**; in standard proxy mode, `@Transactional` on `saveOne` **does not trigger interception on that self-invocation**.

State the conclusion precisely: "The annotation on `saveOne` does not create **a new interception step** on self-invocation" **does not mean** "the code definitely runs with no transaction." An outer caller or other infrastructure might already have started a transaction; repository or alternative transaction mechanisms could also apply. With AspectJ weaving or different setups, interception paths differ from default proxying.

Factors to verify before treating a call as transactional:
- Is the bean actually Spring-managed and invoked through a suitable proxy?
- Is transaction management enabled with an appropriate transaction manager?
- Is the annotation placed on a location/method where the proxy/interceptor applies?
- What propagation, isolation, read-only, rollback rules, or pre-existing transactions exist?
- Are there differences due to versions, configuration, self-invocation, threads, or executors?

Under Spring's common defaults, `RuntimeException` and `Error` trigger rollback while checked exceptions do not roll back unless configured otherwise. That is a **Spring contract dependent on mode and configuration**, not a property of Java's `throw` or `try/catch`.

### Why Does This Matter to Analyzers?

A simple AST rule might see `@Transactional` and label the entire method "transaction-protected." If it uses that label to **suppress warnings** (e.g., "these two writes are guaranteed atomic"), it can produce false negatives. Conversely, if an analyzer ignores containers and flags every repository operation as "lacking transactions," many alerts may be false positives.

Reliable conclusions require modeling:
1. **Entry points:** actual callers and whether calls traverse a proxy.
2. **Configuration:** transaction manager, propagation, interception mechanisms.
3. **Call paths:** dispatch, self-invocation, cross-bean calls, thread/executor hops.
4. **Effects:** which exact transaction properties the checked rule depends on.

Do not try to infer full runtime behavior from a single AST annotation alone.

## 5. Dependency Injection, Lifecycle, and Multithreading: Easily Hidden Assumptions

### 5.1. Injection Is Not a Java Variable Initialization Rule

~~~java
class NotificationService {
    @Autowired
    MailSender sender;

    void notifyUser(String address) {
        sender.send(address);
    }
}
~~~

If instantiated by the container with valid injection, `sender` holds the configured dependency. In plain Java code, however:

~~~java
NotificationService service = new NotificationService();
service.notifyUser("a@example.com"); // sender remains null if unassigned.
~~~

An object constructed with `new` does not automatically undergo Spring field injection. Nullness analysis must inspect **actual instantiation paths**, bean lifecycles, and whether objects can exist outside the container. If a project strictly uses Spring-managed beans, that is an *architectural invariant* to prove or document as a model assumption—not a language guarantee.

To reduce reliance on hidden injection state, code can prefer constructor injection and argument checks:

~~~java
class NotificationService {
    private final MailSender sender;

    NotificationService(MailSender sender) {
        this.sender = java.util.Objects.requireNonNull(sender);
    }
}
~~~

Here, `Objects.requireNonNull` combined with assignment to a `final` field gives a stronger basis for reasoning. Assuming the constructor completes normally without reflection/unsafe manipulation or deserialization bypasses, `sender` is non-null after construction. Still, it does not guarantee `MailSender`'s internals are properly configured or that sending succeeds.

### 5.2. Singletons Do Not Guarantee Thread Safety

A default singleton bean in certain Spring scopes can be accessed concurrently by many requests. "Only one instance exists" differs from "all accesses are synchronized." When inspecting mutable fields on a service:

~~~java
@Service
class RequestCounter {
    private int hits;

    public void record() {
        hits++; // Unsafe under concurrent updates.
    }
}
~~~

An analyzer must not turn "singleton bean" into "no data race." Consider the Java Memory Model, concurrent callers, and synchronization mechanisms. If a service holds per-request state, how state is stored and bean scope are environmental facts that must enter the model.

### 5.3. Context Does Not Necessarily Propagate Across New Threads

Transaction, request, security, or logging contexts often bind to execution threads via framework mechanisms. `@Async` takes effect only under matching configuration and interception; self-invocation may fail to offload to an executor in proxy mode. Conversely, when execution genuinely switches threads, never assume all caller-thread contexts are inherited automatically. Check the executor contract and any context-propagation utilities in use.

## 6. One Snippet: Facts, Assumptions, and Confidence

Consider:

~~~java
static String formatUsername(String input) {
    return input.trim().toLowerCase();
}
~~~

A nullness rule can operate at varying levels of knowledge:

| Available information | Reasonable conclusion | Limitations |
| --- | --- | --- |
| Only AST / method signature | `input` is a `String` reference, may be `null`; dereference occurs at `trim()` | Unknown callers and input contracts |
| A caller `formatUsername(null)` definitely runs | A path causes `trim()` to throw `NullPointerException` | Still needs reachability proof for the caller if analyzing reachability |
| Inside-method guard `if (input == null) return ...;` | Along remaining paths, `input` is non-null | Requires CFG and post-condition state analysis |
| Parameter annotated `@NotNull` by validation framework | An external-to-Java contract declaration exists | Does not prove validation ran on all call paths |
| HTTP handler with `@Valid` and configured validation | Framework may block invalid requests before entering handler | Other callers may call directly; depends on config/version |
| Input passed through `Objects.requireNonNull(input)` before call | That caller supplies non-null if filtering completed normally | No guarantee for other callers |

There are two opposing modeling errors:

**Overly pessimistic (over-approximation):** treating a parameter as always nullable even though verified paths rule out null. The warning may be a **false positive** needing triage.

**Overly optimistic (unsound assumption):** trusting that an annotation is always enforced by the framework and treating the parameter as non-null even when callers can bypass the container. This causes **false negatives**, dangerous because the tool stays silent when real bugs exist.

Theoretically, abstract interpretation places values into a domain such as `NULL`, `NON_NULL`, `MAYBE_NULL`. For unverified framework contracts, keep state **unknown** or surface assumptions explicitly. Never silently promote `MAYBE_NULL` to `NON_NULL` just because an annotation name inspires confidence.

## 7. Designing Analysis Models: Assumptions Must Have Provenance

When building or configuring Java SAST rules, separate **certain language laws**, **library contracts**, and **application assumptions**.

~~~text
RULE JavaNullDereference
  language_fact:
    dereference(null) can throw NullPointerException

  standard_library_models:
    Objects.requireNonNull(x) either throws or returns non-null x

  framework_models:
    @Valid may cause validation when an applicable framework
    invocation and validator integration are verified

  app_assumptions:
    entrypoints, DI bindings, proxy routes, configuration

  decision:
    report a path and its assumptions;
    do not silently mark an unknown framework path as safe
~~~

The block above is **illustrative model pseudocode**, not syntax for any specific SAST engine. When using SpotBugs, PMD, Error Prone, or a deeper dataflow SAST tool, extension mechanisms, modeling depth, and rulesets vary. Not every tool can verify all of these assumptions.

A solid framework model requires:
1. **Reliable source:** grounded in contracts/bytecode/config of the framework in use, with version scope.
2. **Activation conditions:** which component processes the annotation, and when (compile time, startup, or runtime)?
3. **Entry points and call routes:** does execution actually traverse an interceptor, proxy, or validator?
4. **Alternative paths:** direct calls, reflective calls, tests constructing objects manually, asynchronous calls, integration routes.
5. **Exceptional conditions:** rollback rules, validation errors, null returns, binding, propagation, data transformations.
6. **Handling unknowns:** preserve unknown status and display assumptions instead of claiming certainty.
7. **Model testing:** minimal cases demonstrating behavior with/without the framework and differences across call paths.

Good models make warnings more meaningful; wrong or overly broad models hide defects.

## 8. Distinguishing Framework Effects on Control Flow and Data Flow

### 8.1. How Do Frameworks Alter What Analyzers See?

Java source may look like direct calls while runtime uses proxies, dependency injection, callbacks, or generated classes. Typical situations:

- **Framework calls your code (callbacks):** controller handlers, listeners, scheduled methods, lifecycle hooks. If an analyzer traces only explicit source calls, handlers can look like "dead code with no callers."
- **Framework supplies input values:** request binding, injected dependencies, resolved config. Framework-populated parameters must be modeled as data sources—usually untrusted if originating from requests.
- **Framework wraps calls:** AOP proxies, transaction interceptors, security interceptors. Pre/post logic is invisible inside the annotated method's body.
- **Framework transforms termination outcomes:** exceptions may map to HTTP responses, transaction rollbacks, or retries depending on policy. Java still governs how exceptions are thrown inside the method; boundary interpretation belongs to the framework.
- **Framework reads external configuration:** route mappings, bean profiles, property sources, validation providers. One source file rarely holds all runtime evidence.

### 8.2. Example with HTTP Data and a Database Sink

~~~java
@GetMapping("/lookup")
String lookup(@RequestParam String username) throws SQLException {
    String sql = "SELECT name FROM users WHERE username = '" + username + "'";
    try (Statement statement = connection.createStatement();
         ResultSet rows = statement.executeQuery(sql)) {
        return rows.next() ? rows.getString(1) : "missing";
    }
}
~~~

This snippet intentionally demonstrates unsafe SQL concatenation. A static analyzer must combine:
- **Java semantics:** string concatenation builds SQL using `username`; `Statement.executeQuery` is called with that string along the path.
- **Framework model:** `@RequestParam` on an HTTP endpoint typically receives client input when requests go through binding; this is a low-trust **source**.
- **Library model:** `Statement.executeQuery(sql)` is a security-sensitive **sink** for SQL strings.
- **Data flow:** the value flows from source through concatenation to sink without parameterization.

From a security standpoint, this pattern risks **SQL injection**. Yet spotting the name `username` or `@GetMapping` alone is insufficient; the tool needs the connecting path, context, and sink model. The fix is `PreparedStatement` with value placeholders:

~~~java
String sql = "SELECT name FROM users WHERE username = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, username);
    try (ResultSet rows = statement.executeQuery()) {
        return rows.next() ? rows.getString(1) : "missing";
    }
}
~~~

Placeholders separate **values** from **SQL structure** in parameter positions. That is a JDBC/driver API contract when used properly—not "Spring automatically sanitizes inputs." For dynamic table or column names, `?` placeholders cannot substitute directly via the same mechanism; an allowlist and separate handling are required.

## 9. Reading Warnings to Uncover Hidden Assumptions

A static analysis warning can be summarized in four parts:

> **Conclusion:** what risk? **Path:** which statements, branches, source–sink? **Basis:** which Java rule, API contract, or framework model? **Assumptions:** which beans, proxies, entry points, configs, and environment facts must hold?

The triage table below helps avoid mechanical handling:

| Warning or claim | What must be checked | What to document |
| --- | --- | --- |
| "Possible null dereference despite `@NotNull`" | Which tool/runtime enforces the annotation? Which callers call directly? | Cite concrete call path and validation/constructor conditions |
| "`@Transactional` ensures two writes are atomic" | Does the call pass through a proxy? Is there an outer transaction? What are propagation and manager? | Record proven transaction scope; do not assert if unknown |
| "Singleton bean, so no race condition" | Are fields mutable? How many threads access them? What synchronization is used? | Check against the Java Memory Model and actual concurrency |
| "All HTTP inputs are validated, so safe" | Which property does the annotation check? Did the validator run? Is sink-appropriate sanitization/encoding used? | Separate business validation from SQL/XSS protection |
| "No caller found for handler, so unreachable" | Can the framework invoke via reflection, routing, events, or lifecycle hooks? | Add entry-point model or prove unregistered |
| "No bug because unit tests pass" | Do tests cover both container-routed and direct calls? | Document environment, coverage, and test inputs |

**False positives** can arise when a tool lacks knowledge of a verified framework contract. **False negatives** can arise when a tool trusts an overly broad contract or misses non-framework instantiation paths. When suppressing a warning, record the provenance of the guaranteeing condition and scope the suppression narrowly; never disable an entire rule over a few valid exceptions.

### Short Review Checklist

1. **Detection site:** which statement/expression triggered the warning?
2. **Java certainties:** what does the language or JVM guarantee on that path?
3. **Library/framework contract:** who enforces extra conditions, and when?
4. **Call route:** does execution pass through a proxy/container/validator, or are direct calls possible?
5. **Configuration and versions:** does the conclusion depend on configuration?
6. **Data origins:** can inputs arrive from requests, DB, files, reflection, annotation processors, or other threads?
7. **Verification evidence:** do integration tests, traces, config, tool models, or counterexamples confirm the conclusion?
8. **Decision:** fix code, add models/tests, document an evidenced false positive, or leave as indeterminate?

## 10. Bringing These Lessons into IDEs, Builds, and CI

A sensible approach in a Java project does not require enabling every complex rule at once:

- **IDE:** enable type checks, nullness, dereference warnings, and control-flow constraints. Treat nullability annotations as ecosystem contracts rather than assuming runtime enforcement.
- **Build:** compile with the intended Java version and annotation processing; run source or bytecode tools like PMD, Error Prone, and SpotBugs per their capabilities and configs. Note that bytecode after code generation can differ from original source.
- **CI for pull requests:** run unit tests for Java logic and integration tests for container-dependent parts: validation, proxy transactions, security filters, callbacks, and injection. Compare Spring bean calls against `new`-constructed calls where appropriate.
- **Analyzer configuration:** review enabled framework models, library summaries, and entry points; pin their versions and assumptions alongside run config for reproducibility.
- **Focused triage:** distinguish language-guaranteed defects, plausible risks from unknown data paths, and warnings needing framework config verification. Prioritize new, high-impact findings before blocking merges.

**An integration test does not turn a framework assumption into a language rule.** It only provides empirical evidence for the tested build, configuration, and call paths. Combining tests with static analysis models validates or refines critical assumptions and reduces false noise without masking real bugs.

## 11. Self-Check

**Scenario A.** A Java method takes `String name` without a null check and calls `name.length()`. A controller passes an HTTP parameter annotated `@NotBlank`. Can we conclude the call is always safe because Java already checked the annotation?

**Scenario B.** A Spring class puts `@Transactional` on method `write()`. Method `run()` in the same class calls `this.write()`. In standard proxy mode, does `write()`'s interception occur at that call? Can we conclude for certain that no transaction is active?

**Scenario C.** An analyzer sees `int x = Integer.MAX_VALUE; int y = x + 1;`. Is this behavior defined by a framework or by the language? What is `y`?

**Scenario D.** A singleton bean has `volatile int count` and executes `count++` from two threads. Why do singleton scope and `volatile` fail to guarantee an accurate count?

**Scenario E.** A SAST tool marks `@RequestParam` data as an untrusted source and traces it to `Statement.executeQuery`. Which layers of information does the tool's conclusion combine? What happens if the Spring model is missing?

**Suggested answers:**

1. **No.** Java allows `String` references to be null. `@NotBlank` is enforced only when appropriate Bean Validation runs; direct calls can bypass validation.
2. In standard Spring proxy mode, `this.write()` does not go through the proxy, so there is **no new interception for that call**. Yet an outer caller transaction or another mechanism may still exist; context must be checked.
3. Defined by the **Java language**. Overflowing `int` addition yields `Integer.MIN_VALUE`, without automatically throwing an exception.
4. Singleton describes instance count within a scope; `volatile` guarantees certain visibility/ordering properties, yet `count++` remains a non-atomic read–modify–write; synchronization or atomic operations are needed.
5. The conclusion combines a **framework source model**, **Java data flow**, and a **JDBC sink contract**. Without a Spring model, the analyzer may miss request entry points/sources and produce false negatives; over-approximating can also cause false positives.

**Takeaway:** To reason accurately about Java code, first identify what is **guaranteed by the language/JVM**, next identify **API contracts**, and only then apply **verified framework and configuration conditions**. Static analysis is trustworthy when every conclusion on nullness, transactions, injection, or security states its semantic layers and assumptions explicitly.
