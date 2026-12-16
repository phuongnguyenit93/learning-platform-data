# Limitations of Reflection, Dynamic Class Loading, and Native Calls

## 1. Why Can Interprocedural Analysis Lose Track of a Call?

In Java, a method rarely operates in isolation: data travels through parameters, return values, object fields, and chains of invocations. **Interprocedural analysis** connects facts across methods to detect bugs or security risks that do not lie within a single method body. It typically relies on a **call graph**, type resolution, control- and data-flow analysis, or **method summaries**.

For direct calls, building call relationships is relatively straightforward:

```java
class Processor {
    static String normalize(String value) {
        return value.trim();
    }

    static int length(String input) {
        return normalize(input).length();
    }
}
```

In `length`, the tool sees the call `normalize(input)` and can follow `input` into `normalize`'s body. If `input == null`, `trim()` can throw `NullPointerException`. However, Java programs can also select methods **from strings at runtime**, load code **absent from the initial class set**, or cross into **native libraries** whose bodies a Java analyzer cannot inspect.

Example:

```java
Class<?> type = Class.forName(className);
Object handler = type.getDeclaredConstructor().newInstance();
type.getMethod("handle", String.class).invoke(handler, input);
```

If `className` is known only at runtime, reading this source code alone cannot determine which class will be instantiated and which `handle` body will execute. **`invoke` is a reflection API call**, not the ultimate business target.

The lesson **Limitations of Reflection, Dynamic Class Loading, and Native Calls** belongs to the **Interprocedural Analysis** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. It explains why Java static analyzers need specialized models for reflection, class loading, and JNI/native code; where **false negatives** (missed bugs) or **false positives** (false alarms) arise; and how to read warnings when using tools in IDE, build, or CI.

**Objectives:** after this lesson, you can distinguish direct calls from hard-to-resolve calls, describe how class loaders and native methods impact the call graph, identify *closed-world/open-world* assumptions, and follow a process to investigate interprocedural warnings lacking full evidence.

## 2. Reviewing Call Graphs and Program-Scope Assumptions

### 2.1. Vertices and Edges of a Call Graph

In a **call graph**, vertices are typically methods (or *method–context* pairs in context-sensitive analysis), and edges indicate which target methods a call site may transfer control to. With virtual calls, one call site can have **multiple possible targets**.

```java
interface Filter {
    String apply(String value);
}

class TrimFilter implements Filter {
    public String apply(String value) { return value.trim(); }
}

class UpperFilter implements Filter {
    public String apply(String value) { return value.toUpperCase(); }
}

static String run(Filter filter, String input) {
    return filter.apply(input);
}
```

Even without reflection, `filter.apply(input)` can reach `TrimFilter.apply` or `UpperFilter.apply`, depending on the actual object. An analyzer may use **Class Hierarchy Analysis (CHA)**, **Rapid Type Analysis (RTA)**, or **points-to/alias analysis** to build target sets. Overly broad sets add impossible paths; overly narrow sets miss real paths.

```mermaid
flowchart TD
    A["run(Filter, String)"] --> B["filter.apply(input)"]
    B -. "possible target" .-> C["TrimFilter.apply"]
    B -. "possible target" .-> D["UpperFilter.apply"]
```

Reflection, dynamic class loading, and native code complicate the problem because the target list **cannot always be determined completely from known declarations and bytecode**.

### 2.2. Closed-World vs. Open-World

| Assumption | Practical meaning | Consequence for analysis |
| --- | --- | --- |
| **Closed-world** | The relevant set of classes, methods, and object-creation mechanisms is treated as completely known. | Easier to bound the call graph and prove properties, **when the assumption holds**. |
| **Open-world** | New code can appear at runtime via plugins, loaders, reflection, configuration, or the environment. | Must allow for unseen targets; difficult to assert no other call targets exist. |

A project with full application source is **not automatically closed-world**: there may be bytecode-only library JARs, plugins discovered via `ServiceLoader`, DI configs, classes loaded by name, or native libraries. Conversely, a system with plugin discovery whose deployment is constrained by closed configuration and whose full artifacts are supplied to the analyzer **can** be analyzed more precisely.

**Key point:** *may call* differs from *definitely called*. When an edge is merely an approximation, never treat it as a proved-feasible execution path. Likewise, a claim of "no path to sink" requires checking whether the analyzer ignored unknown targets.

## 3. Reflection: Method Names Are No Longer Direct Static Calls

**Reflection** provides APIs such as `Class`, `Method`, `Constructor`, and `Field` in `java.lang.reflect`. A program can look up a class, obtain a method, and invoke it via a `Method` object at runtime.

```java
import java.lang.reflect.Method;

class Commands {
    public void ping(String message) {
        System.out.println(message);
    }
}

class ReflectionDemo {
    static void invokePing() throws ReflectiveOperationException {
        Class<?> clazz = Commands.class;
        Object instance = clazz.getDeclaredConstructor().newInstance();
        Method method = clazz.getMethod("ping", String.class);
        method.invoke(instance, "hello");
    }
}
```

In this example, the class, method name, and parameter types are all **explicit constants**, so an analyzer with appropriate reflection support can connect the `Method.invoke` call site to `Commands.ping(String)`. However, Java **does not guarantee** every analyzer performs this resolution. A call finder looking solely for direct `invokevirtual` opcodes to `Commands.ping` will miss it.

### 3.1. Class and Method Names Can Come from Inputs

```java
import java.lang.reflect.Method;

static Object invokeConfigured(String className, String methodName, String argument)
        throws ReflectiveOperationException {
    Class<?> clazz = Class.forName(className);
    Object target = clazz.getDeclaredConstructor().newInstance();
    Method method = clazz.getMethod(methodName, String.class);
    return method.invoke(target, argument);
}
```

When `className` and `methodName` are unconstrained parameters, the **target method set** can be huge or depend on classes loaded at runtime. *String analysis* can sometimes recover a finite set:

```java
String name = enabled ? "example.SafeHandler" : "example.FastHandler";
Class<?> type = Class.forName(name);
```

If the analyzer knows both names, has the matching classpath, and models `Class.forName` semantics, it can attempt to link to those two classes. If `name` is read from a config file, network, or environment variable, valid values cannot be inferred without corresponding models/configs.

### 3.2. Why Detecting `Method.invoke` Alone Is Insufficient

Each step of reflection has specific conditions:

1. **Class lookup:** the class name must exist in an appropriate loader; loading/initialization can have side effects.
2. **Constructor selection:** parameter types, accessibility, and initialization rules must match.
3. **Method selection:** `getMethod` searches `public` methods matching the name and parameter types across public inheritance; `getDeclaredMethod` searches the specified class directly rather than walking the full hierarchy the same way.
4. **Method invocation:** `Method.invoke` executes the method reflectively; for instance methods, the receiver must be compatible, and execution obeys virtual dispatch rules.
5. **Error handling:** lookup or invocation can throw exceptions; exceptions thrown by the target method are typically wrapped in `InvocationTargetException` when passing through `Method.invoke`.

Looking only at `methodName` without parameter types can resolve the wrong **overload**. Matching a class by name without knowing its **class loader** can also confuse two distinct class definitions.

### 3.3. `setAccessible` Does Not Bypass All Module Restrictions

Code may use `getDeclaredMethod` and `setAccessible(true)` or `trySetAccessible()` to attempt accessing non-`public` members. However, **strong encapsulation** in the Java module system and access-control checks can block this operation, throwing an exception or returning failure. Therefore, an analyzer must not assume every reflective access succeeds simply because the program calls `setAccessible`.

Reflection also has **failure paths**: `ClassNotFoundException`, `NoSuchMethodException`, `IllegalAccessException`, `InvocationTargetException`, class initialization errors, and related failures. An interprocedural CFG aiming for complete reasoning must account for both normal returns and appropriate exceptional edges.

## 4. Dynamic Class Loading: When Is Code Visible?

Java supports multiple ways to obtain a `Class` and load code. Several APIs are easily confused:

| Mechanism | What it typically does | Analysis considerations |
| --- | --- | --- |
| `Class.forName("pkg.Type")` | Locates and by default initializes the named class per one-arg overload semantics. | Can trigger **class initializer** (`<clinit>`); name may be a runtime-computed string. |
| `Class.forName(name, initialize, loader)` | Specifies loader and whether to initialize immediately. | `initialize = false` does not mean the class will never be initialized later. |
| `ClassLoader.loadClass(name)` | Asks a loader to load/return a class; initialization differs from default `Class.forName(String)`. | Loader can be application-supplied with custom lookup rules. |
| `ServiceLoader.load(Service.class)` | Discovers providers via Java's service mechanism. | Provider set can depend on module path, classpath, configuration, and runtime. |
| Custom loader / plugin JARs | Defines classes from runtime-configured sources. | Actual artifacts may be absent when the analyzer runs. |

Knowing only a binary name such as `org.example.Plugin` **does not necessarily uniquely identify a runtime class**. In the JVM, class identity depends on **both class name and defining class loader**. Two different class loaders can define two classes with the same name that are distinct runtime types.

### 4.1. Side Effects Immediately from Class Initialization

```java
class InitExample {
    static {
        System.out.println("InitExample initialized");
    }

    public static void run() {
        System.out.println("run");
    }
}

static void loadAndRun() throws ReflectiveOperationException {
    Class<?> clazz = Class.forName("InitExample");
    clazz.getMethod("run").invoke(null);
}
```

Here `Class.forName(String)` by default triggers class initialization, running the `static` block **before** `run()` is called. A tool connecting only to `run` while ignoring `<clinit>` can miss side effects, I/O operations, or errors during class initialization.

**Note on illustrative code:** `loadAndRun` must reside inside a valid class; standalone snippets in this lesson may need combining into an appropriate file or class to run. In packaged programs, the string passed to `Class.forName` must be the proper fully qualified binary name.

### 4.2. `ServiceLoader` and Plugins

```java
import java.util.ServiceLoader;

interface Exporter {
    void export(String text);
}

class ExportRunner {
    static void run(String text) {
        ServiceLoader<Exporter> providers = ServiceLoader.load(Exporter.class);
        for (Exporter exporter : providers) {
            exporter.export(text);
        }
    }
}
```

At `Exporter.export(text)`, the analyzer sees the interface declaration, which is **not enough** to know which providers will be discovered. The actual provider set depends on service descriptors, JARs/modules present at runtime, and class loaders. An application may also allow installing plugins after the initial build, so assuming only classes in the source tree exist easily misses real execution paths.

A strong tool can read providers declared in delivered artifacts, apply points-to to the receiver, and link to matching `export` bodies. Yet if a plugin is loaded only in deployment, analyzing a single repository cannot determine what it does.

### 4.3. Do Not Equate Missing Classes with Impossible Paths

Suppose an analyzer cannot find `example.SafeExporter` because the provider JAR is missing from the analysis classpath. This can mean any of the following:

- The class truly does not exist in deployment and the call will fail.
- The class **exists at runtime** yet is absent from the analyzer's environment.
- The class is loaded through another loader or configuration.
- The class-name string can resolve to different classes depending on input data.

Therefore, an *unresolved class* or *unresolved reflective target* message is not proof that the application path cannot execute. Before labeling a finding **false positive** or **unreachable**, verify classpath, module path, runtime plugins, and analyzer assumptions.

## 5. Dynamic Proxies, Method Handles, and Callbacks Also Complicate Call Graphs

Reflection is not the only mechanism routing a Java call to an implementation unspecified in source code.

### 5.1. Dynamic Proxies Route Calls Through `InvocationHandler`

```java
import java.lang.reflect.Proxy;

interface Greeter {
    String greet(String name);
}

class ProxyExample {
    static Greeter create() {
        return (Greeter) Proxy.newProxyInstance(
            Greeter.class.getClassLoader(),
            new Class<?>[] { Greeter.class },
            (proxy, method, args) -> "Hello, " + args[0]
        );
    }

    static String run() {
        return create().greet("Lan");
    }
}
```

From source, `create().greet("Lan")` targets interface `Greeter`, yet the receiver is a **runtime-generated proxy**. Actual call behavior goes through the proxy's `InvocationHandler.invoke(...)`. If the analyzer does not model proxy creation, the call graph may **miss edges to the handler**, where critical logic lives.

Never assume a handler always forwards to a concrete `Greeter`: here it **computes the result string directly**; in other apps it may perform RPC, authorization checks, logging, data access, or delegation. AOP/DI frameworks also generate proxy classes using various mechanisms.

### 5.2. Method Handles and `invokedynamic`

Java also provides `java.lang.invoke.MethodHandle` and `invokedynamic` linkage sites in bytecode. They appear in implementations of lambdas, method references, dynamic linkage mechanisms, and runtime libraries.

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

class HandleExample {
    public static String echo(String value) {
        return value;
    }

    static String run(String input) throws Throwable {
        MethodHandle handle = MethodHandles.lookup().findStatic(
            HandleExample.class,
            "echo",
            MethodType.methodType(String.class, String.class)
        );
        return (String) handle.invokeExact(input);
    }
}
```

Here the handle's target can be resolved from constant `HandleExample.class`, name `echo`, and `MethodType`. Yet if a handle passes through multiple methods, is stored in a field, or is chosen by configuration, target resolution becomes a **data-flow/points-to** problem. An analyzer looking only for direct calls named `echo` will miss the full flow.

**Do not equate `invokedynamic` with reflection or JNI.** Each mechanism has distinct linkage rules. `invokedynamic` binds via a bootstrap method and a `CallSite` object; accurate analysis must model the linkage mechanism used. Many simple lambda calls are handled well by modern tools, yet not all dynamic bootstraps are guaranteed to be fully resolved.

### 5.3. Callbacks "Invert" Call Direction

```java
import java.util.function.Consumer;

class CallbackExample {
    static void withValue(Consumer<String> action) {
        action.accept("data");
    }

    static void run() {
        withValue(value -> System.out.println(value.length()));
    }
}
```

The target of `action.accept` depends on the callback passed in. If a callback is registered with a framework, events can fire later from code outside project scope. When analysis starts only from `main` or a narrow entry-point set, framework-registered callbacks become **additional entry points** that must be configured or modeled.

## 6. Native Calls: Java Knows the Signature, Not Necessarily the Effects

A **native method** is a Java method implemented outside Java bytecode, typically via the **Java Native Interface (JNI)** or another foreign-function mechanism. In source, we see only a declaration:

```java
class NativeBridge {
    static {
        System.loadLibrary("samplebridge");
    }

    static native int compute(int value);

    static int run(int value) {
        return compute(value);
    }
}
```

`native` declares the method **without a Java body**. `System.loadLibrary("samplebridge")` asks the runtime to load the native library per platform rules; this snippet is illustrative and cannot run without the properly named native library and JNI setup. In the classfile, a native method carries the `ACC_NATIVE` flag; there is no Java bytecode sequence implementing its body for a pure-Java tool to inspect.

At call site `compute(value)`, an analyzer can know:

- Parameter and return types from the JVM descriptor (both `int` here).
- The call edge from `run` to declaration `NativeBridge.compute`.
- Exceptions or behaviors declared/expressed through provided contracts.

Yet **from the signature alone**, it cannot accurately deduce which fields the native library reads/writes, whether it allocates memory, accesses files, or returns values in a specific range. Many bugs inside JNI or C/C++ libraries fall outside the checking scope of Java-bytecode-only analyzers.

### 6.1. Native Code Can Mutate Java State

```java
class Session {
    String token = "ready";
}

class NativeMutator {
    static native void change(Session session);

    static int check(Session session) {
        if (session == null || session.token == null) {
            return 0;
        }
        change(session);
        return session.token.length();
    }
}
```

If the native implementation sets `session.token` to `null` (for example via JNI), `session.token.length()` can throw NPE. Arguing "we checked `token != null` before the call" **is insufficient** when the call can modify that field.

For a call lacking both a body and a summary, an analyzer has several options:

- **Assume no side effects:** fast and often accurate for truly pure functions, yet **unsound** if native code mutates the heap.
- **Assume reachable heap regions may change:** more conservative, prone to warnings from spurious states.
- **Apply verified summaries/contracts:** balances better, depending on summary accuracy and scope.

There is no single default policy shared by all tools. For JNI-heavy code, check the analyzer's documentation on *unknown calls*, *side effects*, and *native modeling*.

### 6.2. Native Code Can Call Back Into Java

JNI provides APIs to look up Java classes/methods and invoke them from native code, such as `Call<type>Method`. This creates **call edges from native back into Java**, even though Java source contains no direct call from the native method to the callback.

```text
Java entry()
  -> NativeBridge.start()          // Java -> native
      -> native code
          -> JavaCallback.onData() // native -> Java
              -> anotherMethod()
```

If the call graph connects only calls present in Java bytecode, it may see `start()` yet **miss `onData()`**. That can drop warnings inside callbacks or break data flow before a sink even when runtime reaches it.

Beyond callbacks, native code can hold global references, spawn threads, touch files/networks, corrupt non-Java memory, or raise errors across the JNI boundary. Pure Java analyzers do not understand such behaviors automatically.

### 6.3. Native Does Not Always Mean "Completely Unknown"

Some native APIs in the JDK or common libraries are **manually modeled** by analyzers: for example, summaries of return values, exceptions, heap mutations, or untrusted data sources. If a summary states "normal return always returns a non-null reference" and the contract holds, nullness precision improves without inspecting C/C++ code.

However, summaries must match **library versions and execution environments**. A wrong summary can hide dangerous paths or cause false alarms. Without a summary, concluding "native functions are safe because there is no Java code" is **baseless**.

### 6.4. Not Only JNI

Java methods can interact with foreign code through JNI, wrapper libraries such as JNA, or foreign-function APIs on supporting JDK versions. Detailed mechanisms differ, yet the common analysis challenge is that **side-effect and data-flow information crosses outside the known set of Java method bodies**. Do not assume every foreign call site bears the `native` modifier in application classes; a Java wrapper may invoke external code via other mechanisms.

## 7. Reflection, Class Loading, and Native Code in the Interprocedural Graph

A conceptual graph clarifies the different edge kinds:

```mermaid
flowchart TD
    A["Java entry"] --> B["Direct call"]
    A --> C["Reflection: Method.invoke"]
    A --> D["ServiceLoader / ClassLoader"]
    A --> E["Native method"]
    B --> F["Resolved Java target"]
    C -. "needs name, type analysis" .-> G["Possible reflective target"]
    D -. "needs artifacts + runtime config" .-> H["Possible provider/plugin"]
    E -. "no Java body; needs summary" .-> I["Unknown native effects"]
    I -. "possible JNI callback" .-> J["Java callback"]
```

**Not every dashed edge is automatically created by a tool.** They represent relationships *that must be recovered or modeled*. When unable to resolve them, many analyzers leave an **unknown call**. If a tool assumes every method with the same name is callable, the call graph can bloat and create many hard-to-verify paths.

### 7.1. Mitigations by Obstacle

| Obstacle | What is missing | How to improve analysis capability |
| --- | --- | --- |
| `Class.forName(variable)` | Possible string values of class name | Constant/string tracking, reflection configs, allowlisted names. |
| `Method.invoke` | Reflective target and exact overload | Resolve `Class`, `Method`, parameter types, receiver object. |
| `ServiceLoader` | Provider list and matching artifacts | Supply JAR/module path, service descriptors, and deployment config. |
| Custom `ClassLoader` | Classes loadable per runtime config | Model or constrain valid classes/plugins; state open-world assumptions. |
| Dynamic proxies | Handler and possible delegate objects | Track `InvocationHandler`, points-to, framework summaries. |
| `MethodHandle`/`invokedynamic` | Linkage to target or bootstrap | Model handles/call sites and supported bootstrap forms. |
| `native`/JNI | Foreign body, callbacks, side effects | Native summaries/contracts, foreign-code analysis, or supplemental testing. |

## 8. Interprocedural Example: Data Flowing Through Reflection

Suppose an application selects a handler by class name and passes user-supplied data. Below is a compact example **intentionally containing an unsafe query pattern** to observe analysis capabilities:

```java
import java.lang.reflect.Method;
import java.sql.SQLException;
import java.sql.Statement;

class ReflectiveDispatcher {
    static void dispatch(String className, String userInput, Statement statement)
            throws ReflectiveOperationException {
        Class<?> type = Class.forName(className);
        Object handler = type.getConstructor(Statement.class).newInstance(statement);
        Method method = type.getMethod("handle", String.class);
        method.invoke(handler, userInput);
    }
}

public class JdbcHandler {
    private final Statement statement;

    public JdbcHandler(Statement statement) {
        this.statement = statement;
    }

    public void handle(String name) throws SQLException {
        // Unsafe pattern; do not use in production.
        statement.executeQuery(
            "SELECT id FROM users WHERE name = '" + name + "'");
    }
}
```

Suppose the program calls `dispatch("JdbcHandler", input, statement)` in an environment containing that class. If `input` is untrusted, actual taint flows along:

```text
userInput (source, untrusted)
  -> dispatch(className, userInput, statement)
  -> Method.invoke(handler, userInput)
  -> JdbcHandler.handle(name)
  -> concatenate name into SQL string
  -> Statement.executeQuery(sql) (sink)
```

Interprocedural analysis must **recover the edge from reflective invocation to `JdbcHandler.handle`** and propagate taint from `userInput` to `name`. If it sees only the call to `java.lang.reflect.Method.invoke`, the sink in `JdbcHandler.handle` can be missed.

**Key condition:** with `Method.invoke`, exceptions thrown by `handle` typically emerge wrapped as `InvocationTargetException`. If a tool does not model exceptional paths, it can also miss `catch` control paths in the caller. Even with a reflection edge, analysis must continue to `Statement.executeQuery` to confirm SQL injection risk; not every reflection call is a vulnerability.

### 8.1. How Does Constraining Class Names Help?

If `className` is always the constant `"JdbcHandler"`, the analyzer has a chance to resolve a fairly precise target. If it is chosen from a finite **allowlist**:

```java
String handlerName = strictMode ? "SafeHandler" : "JdbcHandler";
ReflectiveDispatcher.dispatch(handlerName, userInput, statement);
```

string and branch analysis can narrow candidates to those two classes. Still, to know what `SafeHandler` does, the tool needs its code or summary. If class names come from plugin configs absent at analysis time, some targets remain undetermined.

**Separate design warning:** letting untrusted input freely choose class names introduces additional risks around arbitrary code loading/instantiation, independent of SQL injection. Never rely on "no reflection edge resolved" to treat dynamic class selection as safe.

### 8.2. Source-Level Improvement: Prefer Explicit Call Targets When Feasible

When the handler set is truly small and fixed, instead of taking class names from input, use an interface with controlled config mapping:

```java
interface Handler {
    void handle(String text);
}

class PrintHandler implements Handler {
    public void handle(String text) {
        System.out.println(text);
    }
}

class Dispatcher {
    static void run(Handler handler, String input) {
        handler.handle(input);
    }
}
```

Calling through an interface is still polymorphic, yet CHA/RTA/points-to techniques handle it far better than completely dynamic class-name strings. If the application **requires** plugins, you can still restrict accepted providers, supply configuration for them, and analyze plugin artifacts at appropriate verification stages.

### 8.3. Fix SQL Injection via Parameterization, Not Only Call Graph Fixes

Recovering reflection targets helps tools **detect** taint paths; remediation at the sink remains proper SQL parameterization. With JDBC, pass **values** using `PreparedStatement` with placeholders:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

static void safeLookup(Connection connection, String userInput)
        throws SQLException {
    String sql = "SELECT id FROM users WHERE name = ?";
    try (PreparedStatement query = connection.prepareStatement(sql)) {
        query.setString(1, userInput);
        try (ResultSet rows = query.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getLong("id"));
            }
        }
    }
}
```

Never treat short length, `NonNull` status, or `Method.invoke` succeeding as proof that a string is protected against injection.

## 9. When Method Bodies Are Invisible, What Can an Analyzer Do?

At an unresolved call or one without a body, an analyzer must choose how to represent **unknown effects**. This choice directly affects **soundness** and warning volume.

### 9.1. Three Basic Strategies

| Strategy | Typical assumption | Benefit | Risk |
| --- | --- | --- | --- |
| **Ignore body or treat as no-op** | Call has no significant effect on the checked property. | Fast, few warnings. | **False negative** if call mutates variables, invokes sinks, or throws. |
| **Havoc / assign unknown state** | State regions reachable by the call are raised to unknown (`⊤`) or wide possibility sets. | Avoids unwarranted strong claims when facts are missing. | Can raise **false positives** and prevent proving safe accesses. |
| **Summary or special model** | Applies contracts for parameters, outcomes, heap, exceptions, callbacks, taint. | Balances performance and precision when accurate. | Wrong/incomplete summaries still miss or over-warn. |

When using **havoc**, an analyzer need not forget every variable in the whole program. *Points-to/mod-ref* analysis can identify state regions **potentially modified**, curbing precision loss. Yet without alias info or native access bounds, the potentially modified set can still be broad.

### 9.2. What Should a Method Summary Describe?

A summary supporting interprocedural analysis can include:

```text
Method: NativeCodec.decode(byte[] input)
Preconditions: can input be null?
Normal return: can result be null or always NonNull?
Exceptions: which types can be thrown?
Heap effects: which input arrays, fields, or global state are read/written?
Taint effects: does input data flow to return or sinks?
Callbacks: which Java methods can be called back?
```

This is a **field checklist**, not a standard summary format. Individual tools have their own modeling languages. If a user-supplied summary omits write effects on an input array, the analyzer may retain stale state already overwritten by native code.

### 9.3. Taint and External Data Sources from Native Code

```java
class NativeInput {
    static native String readExternalValue();

    static String getName() {
        return readExternalValue();
    }
}
```

If `readExternalValue()` reads network or untrusted sources, a security rule should treat its return as a **tainted source** under the application model. Without a Java body, a tool cannot see what the method reads; assuming "clean result" can miss flows to SQL/command sinks elsewhere.

Conversely, not every value returned from native code is dangerous. If native code returns a proved constant or bounded enum, an overly conservative summary generates unnecessary warnings. Conclusions must rest on **evidenced contracts**, not solely on the `native` keyword.

## 10. Where Do False Negatives and False Positives Typically Arise?

### 10.1. Missed Bugs from Missing Call Graph Edges

```text
Java main -> Method.invoke -> Plugin.process -> dangerousSink
              ^ analyzer sees only up to here
```

If the analyzer does not link `Method.invoke` to `Plugin.process`, the input-to-sink path **is absent from the analysis call graph**. Zero warnings here can be a **false negative**, even though the deployed program with real plugins contains a dangerous path.

The same happens with `ServiceLoader` missing providers, dynamic proxies missing handlers, or unmodeled JNI callbacks.

### 10.2. False Warnings from Overly Broad Target Approximations

```java
interface Formatter {
    String format(String input);
}

class SafeFormatter implements Formatter {
    public String format(String input) { return input == null ? "" : input; }
}

class NullableFormatter implements Formatter {
    public String format(String input) { return null; }
}

static int size(Formatter formatter, String text) {
    return formatter.format(text).length();
}
```

If runtime **guarantees** `formatter` at the call site is only `SafeFormatter` and `input` is handled as shown, calling `length()` on the result is null-safe. Yet an open-world analyzer may retain `NullableFormatter.format`, making the abstract result `MaybeNull` and warning of NPE. In a specific environment having only `SafeFormatter`, that may be a false positive; if `NullableFormatter` can actually arrive at runtime, the warning is justified.

The issue is not **whether `NullableFormatter` exists in source**, but evidence about **which receiver objects can flow to the call site**. Verification requires inspecting instantiation, aliasing, dependency injection, and real configuration.

### 10.3. Missed Bugs from Assuming No Side Effects

```java
class MutableState {
    String value = "ok";
}

class NativeExample {
    static native void mutate(MutableState state);

    static int length(MutableState state) {
        if (state == null || state.value == null) return 0;
        mutate(state);
        return state.value.length();
    }
}
```

If native `mutate` can set `state.value = null`, the final dereference can throw NPE. An analyzer assuming `mutate` modifies no state will miss the bug. A conservative analyzer may warn here **even when** the actual native library leaves `state.value` untouched; in that case inspect summaries and native code to verify the warning.

### 10.4. Failing to Find a Target Does Not Mean No Target Exists

Outcomes must be distinguished clearly:

| Observation | What can be concluded? |
| --- | --- |
| **Target resolved:** a call target was found | That target may be relevant; still check paths and other targets. |
| **May-call targets:** set of possible targets | May include spurious targets depending on the model. |
| **Unknown target:** invoked body could not be determined | Cannot claim the call has no effect or contains no sinks. |
| **Missing class/JAR/native binary:** analysis artifact absent | Must verify runtime environment before concluding no path exists. |
| **Unreachable/UNSAT:** path proved infeasible in the model | Stronger than "not found"; depends on soundness of models and assumptions. |

One consistent rule: **a path not built due to missing information** differs from **a path built and proved infeasible**. Confusing these two states causes learners to misjudge static analysis output quality.

## 11. Why Bytecode Analysis Still Does Not Solve Everything

A JVM bytecode analyzer sees **JVM invocation instructions** and method descriptors more directly in some respects, yet still does not know all code executed at runtime.

| Java code or behavior | Bytecode indicator | Limitation if looking only at opcodes |
| --- | --- | --- |
| `target.work()` on instance | Usually `invokevirtual` or `invokeinterface` | Must still resolve possible overrides that can run. |
| `Class.forName(name)` | `invokestatic java/lang/Class.forName` or equivalent | Instruction points to **reflection API**, not actual class names if `name` is dynamic. |
| `method.invoke(target, args)` | Call to `java/lang/reflect/Method.invoke` | Does not directly name the reflected business method. |
| `loader.loadClass(name)` | `invokevirtual ClassLoader.loadClass` or override | Does not tell which classes the loader defines. |
| `ServiceLoader.load(...)` | Service API call and provider iteration | Providers depend on artifacts, configuration, and runtime. |
| `native` declaration | `ACC_NATIVE` method flag, no Java `Code` attribute for native body | No Java instructions describe actual native effects. |
| JNI calling back into Java | Usually **no corresponding Java call site inside C/C++** | Must be identified via native/callback models or foreign-code analysis. |
| Lambda/method reference | May use `invokedynamic` and appropriate bootstrap | Requires understanding call-site linkage/initialization. |

For example, you can inspect declarations and call instructions in a standalone Java experiment with:

```bash
javac ReflectionDemo.java
javap -c -p ReflectionDemo
```

This is an **illustrative command for self-study**, not a step run during authoring. File names and classes must match how you organize the code; examples in this lesson may need combining into a proper Java file before execution.

### 11.1. What Can Different Tools See?

- **Source** analyzers can read ASTs, annotations, constant string expressions, and build configs. Yet they still need classpath resolution to know actual classes and overloads.
- **Bytecode** analyzers can read classfiles and JVM opcodes of supplied classes even without source. Yet reflection and native code still leave call sites **without an explicit opcode target**.
- Dedicated **native-code** analysis can uncover more effects and callbacks, yet must understand ABI, JNI, memory management, and target-platform build conditions.
- **Dynamic testing** can confirm an execution path for concrete inputs. It does not prove unexecuted paths are safe.

Never assume a Java checker analyzed all C/C++ code just because it saw `System.loadLibrary` in bytecode; likewise, never assume a source checker cannot handle constant-string reflection well. **Supported rules and models** matter more than labels like "source analyzer" or "bytecode analyzer."

## 12. Practical Remedies to Improve Analysis Quality

### 12.1. Supply Accurate Dependency Scope and Deployment Configuration

For Java, call graph construction depends on the classes and methods the analyzer recognizes. Verify:

1. **Target JDK**, language level, and `--release`/source settings matching deployment.
2. Complete **classpath and module path** for libraries under analysis.
3. **Provider JARs, module descriptors, and service metadata** used by `ServiceLoader`.
4. **DI configurations, class names, and plugin lists** loadable at runtime.
5. **Native library names/contracts** if checked properties cross JNI or foreign code.
6. **Entry points and callback registrations** when frameworks invoke app code outside `main`.

A build missing dependencies may still let some rules run, yet **interprocedural conclusions** can weaken or diverge from production runtime. Do not fix `unresolved target` warnings by suppressing whole files when the real cause is a missing classpath.

### 12.2. Constrain Reflection When the Application Permits

Instead of accepting arbitrary class/method names from input, consider:

- Using an **allowlist** of vetted handlers, or an enum/key mapping to approved classes.
- Preferring **interfaces, factories, and dependency injection** with explicit configs when architecture allows.
- Supplying **reflection hints/configs** or framework models when supported by the analyzer.
- Using explicit parameter types and stable reflective lookup APIs to cut ambiguity.
- When loading plugins, analyzing **the plugins too** or building trustworthy summaries for plugin interfaces.

Reducing dynamism aids analysis, though it is not the only goal: a plugin system may genuinely require independent runtime code loading. In that case, document the **assurance scope** explicitly: e.g., "analyzed providers present in the build at check time," rather than "checked every possible provider."

### 12.3. Accurately Model Effects of Native and Unknown Calls

For a native call involved in a specific warning, ask the API owner to supply a contract covering:

```text
API: NativeBridge.normalize(String input)
Input: may null be passed? If null, what happens?
Return: may it be null? Does it preserve input taint?
Heap/global: does it mutate other objects or global state?
Exceptions/errors: which failure outcomes can occur?
Callbacks: can it call back into Java?
Version/platform: for which native library version does this contract hold?
```

If the analyzer supports modeling, encode the contract via the tool's mechanism; otherwise **record the limitation** and use tests or supplemental analysis. Never author summaries like "always non-null" or "no side effects" solely to silence warnings without evidence.

### 12.4. Combine Analyses When Gaps Are Unavoidable

| Supporting technique | What it adds | What it does **not** replace |
| --- | --- | --- |
| **String/constant analysis** | Narrows possible reflective class/method names. | Cannot invent environment-supplied strings without data. |
| **Points-to / CHA / RTA** | Approximates receivers and overrides. | Cannot recover classes missing artifacts or unmodeled loaders. |
| **Framework-aware modeling** | Links handlers, DI, and callbacks per framework rules. | Does not guarantee arbitrary plugins obey contracts. |
| **Method/native summaries** | Propagates nullness, heap effects, taint across call boundaries. | Cannot ensure accuracy if summary fails to reflect real library. |
| **Dynamic testing / instrumentation** | Observes execution paths for concrete configs and inputs. | Does not prove all unexecuted paths safe. |
| **Native library code review** | Finds effects/bugs outside the JVM. | Does not automatically reconstruct full Java state and call graphs. |

## 13. Workflow for Reading Warnings in IDE, Build, and CI

When encountering a warning near `Class.forName`, `Method.invoke`, `ServiceLoader`, or `native`, avoid rushing to label it a bug or a false positive. A repeatable investigation workflow:

| Step | Question to answer | Appropriate evidence |
| --- | --- | --- |
| 1. Read the rule | What is the tool flagging: NPE, taint flow, class loading, unchecked reflection, or something else? | Rule ID, source location, severity, reported path. |
| 2. Identify the call site | Ordinary call, `Method.invoke`, handle, proxy, provider, or native? | AST, bytecode, receiver type, and invoked API. |
| 3. Inspect target set | Which target methods were resolved? Are there **unknown targets**? | Call graph, logs, analyzer diagnostics. |
| 4. Check environment | Which JARs/modules/providers/native libraries exist at runtime? | Build, deployment, and plugin/DI configurations. |
| 5. Trace data | Which methods do inputs/values enter? Are they mutated across calls? | Data-flow path, alias info, method summaries. |
| 6. Assess feasibility | Can branch conditions and exceptions along the path hold together? | CFG, path conditions, example inputs. |
| 7. Check confidence | Did analysis finish cleanly, or were there unresolved targets, timeouts, depth limits? | Logs and analysis scope statistics. |
| 8. Take action | Fix real bug, add model/classpath, or justify false positive. | Reproducer/infeasibility proof, review notes. |

### 13.1. Example: NPE Warning After a Native Call

If an analyzer warns at `session.token.length()` after `NativeMutator.change(session)`, ask:

- Can native code modify `token` or an alias pointing to `session`?
- Is there a "does not modify heap" summary? Has it been verified for the current binary version?
- Could `session` be modified by a callback or another thread during the call?
- Did the warning arise from **conservative havoc** or a real path with `token == null`?

If the native library is proved not to touch `token`, the warning may be a false positive from conservatism. If the library can modify `token`, fix the code, update contracts, or add checks **after the call**. Never suppress based on unverified assumptions.

### 13.2. Example: Missing Taint Sink Through Reflection

If a tool reports only up to `java.lang.reflect.Method.invoke` without continuing into a plugin:

1. Check where the class/method name string actually comes from.
2. Confirm plugin artifacts are within analysis scope.
3. Check whether the analyzer supports reflection resolution for that `Class.forName`/`getMethod` pattern.
4. Try supplying supported target configs, **without** altering plugin code just to appease the rule.
5. If the tool lacks support, document the gap and analyze plugins separately or add appropriate testing.

**No warning** at the sink here might simply mean the tool could not see the path to it. Keep safety evaluation separate from whether a given tool managed to construct the call graph.

### 13.3. Reproducibility Across Environments

Two scans of the same commit can differ if **classpath, JDK, plugins, native libraries, entry-point configs, or analyzer versions** differ. To compare IDE/build/CI results, record those parameters along with rule sets and artifact build timestamps.

For runtime plugin systems, CI scanning may inspect only providers packaged into the build image; production may deploy different providers. Before declaring "fully checked," specify precisely **which artifacts and classes were assumed runnable**.

## 14. Self-Check Exercises

Work through explanations using call graphs and concrete data before revealing answers. Examples are standalone and may need placing into matching files when experimenting with a JDK.

### Exercise 1 — Reflection with Constant Names

```java
class Tools {
    public static String clean(String s) { return s.trim(); }
}

Class<?> type = Tools.class;
var method = type.getMethod("clean", String.class);
String output = (String) method.invoke(null, input);
```

Which target can an analyzer infer? If `input == null`, what error can the call cause, and how is that exception typically surfaced through `Method.invoke`?

### Exercise 2 — Dynamic Class Names

```java
Class<?> target = Class.forName(configuredClassName);
Object service = target.getDeclaredConstructor().newInstance();
```

If `configuredClassName` is read from a config file at runtime, why can we not assume the class set includes only classes seen in the source tree? What info helps narrow the class set?

### Exercise 3 — Providers from `ServiceLoader`

```java
ServiceLoader<Formatter> loader = ServiceLoader.load(Formatter.class);
for (Formatter f : loader) {
    f.format(input);
}
```

The analyzer has source only for interface `Formatter`, with no provider artifacts. Can it conclude no implementations are called? What else is needed for trustworthy analysis?

### Exercise 4 — Native Code Breaks an Invariant

```java
class Box { String text = "ok"; }
static native void modify(Box box);

static int length(Box box) {
    if (box == null || box.text == null) return 0;
    modify(box);
    return box.text.length();
}
```

Why is checking `box.text != null` before `modify` insufficient to prove the final call safe? What summary helps the analyzer reason?

### Exercise 5 — Two Classes with the Same Name

Two different class loaders define classes sharing binary name `example.Plugin`. Are those two runtime classes guaranteed to be the same type? Why can matching class names as strings be insufficient when building a call graph?

### Exercise 6 — Proxies and Handlers

```java
Greeter g = (Greeter) Proxy.newProxyInstance(
    Greeter.class.getClassLoader(),
    new Class<?>[] { Greeter.class },
    (proxy, method, args) -> "hello"
);
g.greet("A");
```

Why can a call graph showing only the interface call `Greeter.greet` without modeling `InvocationHandler` miss executed logic?

### Exercise 7 — Taint to Sink Through Reflection

Untrusted `userInput` is passed via `Method.invoke` to a `handle(String)` method that can invoke `Statement.executeQuery` with concatenated SQL. If an analyzer reports no SQL injection, does that prove the code safe? List two other causes to check.

### Exercise 8 — Unknown Target vs. UNSAT

One tool reports `target unresolved` at `Class.forName(name)`. Another proves the path condition reaching the call is `x > 10 && x < 0`. Do these two situations mean the same thing? Which provides proof of an infeasible path under the model?

### Exercise 9 — Choosing a Summary Policy

A JNI function is verified to compute purely on input data and return an `int`, without reading/writing Java objects or global state. Compare `no side effects`, `havoc entire heap`, and an accurate summary here. If the library is upgraded, what must happen?

<details>
<summary>Answers and Explanations</summary>

1. If constant reflection is supported, the tool can link to `Tools.clean(String)`. `input == null` can cause NPE at `trim()`; when invoked via `Method.invoke`, an exception thrown by the target is typically wrapped in `InvocationTargetException`. This differs from lookup errors.
2. Class names may be known only from runtime configs, and loaders/plugins can load classes outside the source tree. Needed: allowlisted names, actual config files, classpath/module path, loader info, and deployment artifacts.
3. No. Providers can come from JARs/modules present only at runtime. Needed: service metadata, module/classpath, and matching provider classes, or trusted plugin contracts.
4. Native code can mutate `text` via JNI; checking before the call does not guarantee the field stays unchanged afterward. An accurate **read/write effects** summary—specifically "does not modify `box.text`" if true—can help.
5. Not necessarily; runtime class identity binds to the defining loader, not just the name. Matching by name alone can link to the wrong declaration or apply wrong type assumptions.
6. Dynamic proxies route calls through the handler. The handler can have side effects, call sinks, or delegate elsewhere; failing to model it omits edges and data flow.
7. No. The analyzer might not resolve the reflective target, might lack artifacts/classpath, might not track taint through `invoke`, or might lack JDBC summaries. Verify actual paths and analysis rules before concluding safety.
8. Different. `unresolved target` means missing resolution info, not proof a path cannot run. PC `x > 10 && x < 0` is a contradiction for the same `int` variable assuming no state change between conditions, proving `UNSAT` in the model.
9. Once the contract is verified, `no side effects` for the **Java heap** fits, whereas `havoc entire heap` loses precision needlessly. An accurate summary should still record return values, exceptions, callbacks, and effect scope. Upon upgrading the binary/native library, re-verify assumptions and update the summary if needed.

</details>

## 15. Conclusion: Limits Must Be Stated Clearly, Never Inferred as Safety

**Reflection** can select classes/methods from strings at runtime; **dynamic class loading** ties implementations to loaders, plugins, and deployment configs; **native/JNI** moves effects and callbacks outside Java bytecode bodies. All three can cause **missing call graph edges**, hiding taint paths to sinks or making nullness/heap models inaccurate. Conversely, overly conservative assumptions about all unknown targets and effects can generate **false positives**.

In Java interprocedural analysis, distinguish **resolved targets, possible targets, unknown targets**, and **the artifact scope assumed complete**. Supply classpaths/module paths, plugin/framework configurations, trustworthy native summaries, and check data paths on CFGs when needed. A "no warnings found" result is no substitute for evidence of path feasibility, call graph completeness, and model accuracy. Understanding these limits leads to sharper warning triage and prevents flawed conclusions when integrating analysis tools into IDE, build, and CI.
