# Load-Time Weaving and Its Relationship to Class Loading and Modules in AOP

**Load-time weaving (LTW)** is a technique for introducing **aspect/advice** processing into program code when classes are loaded/defined by the JVM, rather than requiring all target bytecode to have already been transformed during compilation. This approach is particularly useful when a cross-cutting concern must apply to many classes or libraries, yet it is tightly coupled to the **class-loading lifecycle, class loaders, Java modules, when transformers are attached, and which classes are actually processed**.

A common misconception is: "Simply declaring an aspect or enabling an agent means every method is woven." In practice, an advice only operates at a join point if **the code containing that point has been intercepted via a supported mechanism**, the woven result complies with the JVM, and runtime uses the processed version of the class.

For a class not yet loaded, a transformer can be invoked before the class is defined by the JVM. For an **already-defined** class, the story is different: normal loading mechanisms do not re-run just because configuration changed. If you want to intervene afterward, you must consider **retransformation/redefinition or another interception path**, each with its own constraints.

> **Focus:** Distinguish *load-time weaving* from *load-time class observation*, understand the loading–linking–initialization sequence of classes, determine how class loaders and Java modules affect weaving, and know how to verify that a class has genuinely been woven. This lesson presents general basic and advanced AOP without depending on a specific framework.

## 1. Reviewing the AOP Model: From Pointcut to Running Code

In AOP:

- **Join point:** a program location/event where a tool can intervene, such as a method call or method execution if supported by the AOP model.
- **Pointcut:** an expression/rule selecting the desired join points.
- **Advice:** behavior running before, after, on error, or around a join point.
- **Aspect:** a component encapsulating pointcuts and advice for a cross-cutting concern.
- **Weaving:** the process of combining aspect behavior with the program so that advice is actually applied.

```text
Aspect / advice / pointcut       Unwoven class bytecode
             |                          |
             +------------+-------------+
                          |
                       Weaver
                          |
                          v
               Woven class bytecode
                          |
                      JVM executes
                          |
                Advice + original behavior
```

A **correct** pointcut condition is not enough to prove advice will run. You must also answer: **is the join point kind supported, is the class containing that point within the transformation scope, has the bytecode actually been transformed, and is the JVM using the woven version of the class?**

Some AOP implementations work via **proxies/interceptors** at call boundaries rather than modifying the target class's bytecode. That is a valid interception approach at the AOP conceptual level, but **should not be casually called load-time weaving of the method body**. This lesson focuses on **transforming or preparing bytecode when a class is loaded**, and then compares it with proxies to avoid confusing their scope.

## 2. Weaving Times: Where Does LTW Sit?

| Timing | What Is Processed | Typical Advantages | Primary Constraints |
| --- | --- | --- | --- |
| **Compile-time weaving** | Source/classes during compilation | Can catch many errors at build time | Build requires the right compiler/toolchain and aspects |
| **Post-compile / binary weaving** | Already-compiled `.class` or JAR | Does not strictly require editing target source | Post-weave artifact must be packaged and actually run |
| **Load-time weaving** | Class bytes when runtime defines the class | Can intervene based on the set of loaded classes | Transformer must be installed in time; depends on loader/module/JVM |
| **Runtime proxy/interceptor** | Calls passing through a proxy/hook | Does not necessarily alter target bytecode | Direct calls, self-invocation, or methods outside the hook may bypass |

The table describes mechanism categories, **without guaranteeing every engine has identical capabilities**. For example, one LTW engine may support both call and execution join points, while another supports only a subset. Whether a method is `private`, `static`, `final`, synthetic, or resides in another library must also be checked against engine limits.

### Timing Diagram

```text
Source code
    |
    +-- compile-time weaving --> woven .class
    |
    +-- javac -----------------> original .class
                                  |
                                  +-- post-compile weaving --> woven .class
                                  |
                                  +-- JVM / loader -----------+
                                                              |
                                                         LTW transform
                                                              |
                                                         define class
                                                              |
                                                           execution

Proxy/interceptor: wraps the call path at runtime, does not automatically alter the original .class.
```

**Essential distinction of LTW:** combining advice happens along the path of preparing bytecode for the JVM to **define the class**. It does not mean that every time a method is called, bytecode is re-woven from scratch.

## 3. "Loading a Class" Is a Multi-Stage Process

In the JVM, the following concepts should be distinguished:

1. **Loading:** the JVM locates/acquires the binary representation and creates the corresponding class; a class loader participates in this process.
2. **Verification:** checks the constraints of the class file and bytecode.
3. **Preparation:** prepares static variables according to JVM rules.
4. **Resolution:** converts symbolic references into runtime references; exact resolution timing can vary by JVM and situation.
5. **Initialization:** executes static initializers/class initialization logic when initialization triggers occur.

The linking and initialization steps do not necessarily occur at the exact moment a `new` statement appears in source code. Java supports **on-demand loading and resolution**, and the JVM is permitted valid timing choices under the specification.

With a transformer like Java Instrumentation's `ClassFileTransformer`, interception happens on the class creation/definition path, **before the transformed bytecode is used as a runtime class**. Consequently, a transformer must return **valid** bytecode with proper structure and references so that subsequent verification and linking can succeed.

### Loading Differs from Initialization

Example:

```java
// Illustrative code, not a standalone program.
Class<?> type = Class.forName(
        "example.business.InvoiceService",
        false,
        loader
);
```

The `false` argument of the `Class.forName(name, initialize, loader)` overload requests **not initializing the class merely because of this call**, while still locating/loading the class per the API contract. This call is useful when inspecting "already loaded" without running static initializers.

Conversely, standard `Class.forName("...")` uses semantics that initialize the class if needed. Even so, **class definition time does not always coincide with initializer execution time**; an advice on a static initialization join point (if the engine has one) is not the same as a transformation callback when the class is defined.

### Transformer Is Not Advice Invocation

- **Transformer:** runs when a class is processed; can receive bytes and return new bytes.
- **Advice:** runs each time an incorporated join point occurs, according to the implemented mechanism.
- **Method invocation:** can occur very many times after the class has been loaded once.

A class transformed **once** can still execute a method **one million times**; advice injected into method execution can run one million times depending on pointcuts/control flow.

## 4. General LTW Architecture

An instrumentation-based LTW system usually has three component groups:

**(1) Runtime hook:** an agent or equivalent capability registering a transformer to receive class bytes on the class definition path.

**(2) Weaver:** analyzes class/method metadata, matches pointcuts, and modifies bytecode to invoke advice or create suitable intermediate structures.

**(3) Runtime support:** types and functions that the transformed bytecode needs to call at execution time, along with configuration, aspect initialization, context management, and class loader/module relationships.

```text
ClassLoader.loadClass(...)
          |
          v
   Locate class bytes
          |
          v
  Transformer is invoked
          |
          +-- Out of scope -> keep original bytes
          |
          +-- Valid join points present
                      |
                   Weaver
                      |
              Woven bytecode
                      |
                  defineClass
                      |
              JVM verify / link
                      |
              Class ready to run
                      |
          Advice invoked when join point occurs
```

This is a **conceptual diagram**. Detailed ordering, how multiple transformers are applied, and the ability to transform already-loaded classes depend on the JVM/instrumentation API and the specific weaving tool.

### Class Selection Scope and Pointcut Matching Scope

An LTW engine typically needs two distinct filtering layers:

- **Class filter:** which classes/packages/modules/loaders are allowed to incur the cost of analysis/weaving?
- **Join-point matcher:** within that class, which call sites or method executions satisfy the pointcut?

If a class is excluded at the filter layer, pointcuts inside it are not evaluated. Conversely, a transformer may inspect a class yet find no matching join points; that case **does not mean weaving failed**.

## 5. Java Instrumentation and `ClassFileTransformer`

Java SE provides the `java.lang.instrument` API to build agents and register transformers. This is the **foundational mechanism** for some instrumentation/LTW solutions on the JVM, not a complete AOP language.

An agent starting alongside the JVM can declare a `premain` method. When the JVM runs with `-javaagent:path/to/agent.jar`, the agent is initialized before calling the application's `main` according to the Java Instrumentation contract.

A transformer can receive:

- `ClassLoader loader`: the defining loader, which may be `null` for the bootstrap loader.
- `String className`: internal name like `com/example/Service`, with special cases per the API.
- `Class<?> classBeingRedefined`: typically `null` when the class **is loaded for the first time**; has a corresponding value during redefinition/retransformation.
- `ProtectionDomain protectionDomain`: runtime protection domain information.
- `byte[] classfileBuffer`: original class file representation or bytes already processed by prior transformers.
- On module-aware APIs: `Module module` provides module information associated with the class.

A transformer typically **returns `null` to leave bytes unchanged**, or returns a valid **new byte array** if it performs a transformation. Printing logs inside `transform` is **observing the loading process**, not weaving advice into methods.

### Conceptual Transformer Sketch

```java
// Pseudocode: weaveMethods is not a built-in Java SE API.
byte[] transformClass(
        ClassLoader loader,
        String internalClassName,
        byte[] originalBytes) {

    if (!isAllowedByWeavingScope(loader, internalClassName)) {
        return null; // No transformation.
    }

    return weaveMethods(originalBytes, configuredPointcuts);
}
```

This code describes responsibilities, **not a standalone runnable Java program**. To transform bytecode safely, an engine must resolve instruction offsets, stack map frames, the constant pool, exception tables, verifier constraints, and runtime references. You should never arbitrarily patch bytecode as raw byte sequences without understanding the class-file format.

## 6. Runnable Java 17+ Example: Observing a Class at Load Time

This example consists of an **agent** and an **application**. The agent registers a `ClassFileTransformer` to detect the exact moment class `demo.app.Worker` is defined. The transformer **does not modify bytecode**: it returns `null`.

**Why use an "observation" example instead of pretending advice has been woven?** Java SE provides the instrumentation hook, **not a built-in pointcut DSL or full method weaver**. The example focuses on verifying **the timing and scope of the LTW hook**. The next step in a real AOP engine is to use a valid bytecode weaver inside that hook to inject advice, as explained in subsequent sections.

### 6.1. Directory Structure

```text
demo/
  src/
    demo/
      agent/
        LoadProbeAgent.java
      app/
        Main.java
        Worker.java
  agent.mf
```

### 6.2. `src/demo/agent/LoadProbeAgent.java`

```java
package demo.agent;

import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.Instrumentation;
import java.security.ProtectionDomain;

public final class LoadProbeAgent {
    private LoadProbeAgent() { }

    public static void premain(String options, Instrumentation instrumentation) {
        System.out.println("agent.premain");
        instrumentation.addTransformer(new Probe(), false);
    }

    static final class Probe implements ClassFileTransformer {
        @Override
        public byte[] transform(ClassLoader loader, String internalName,
                                Class<?> classBeingRedefined,
                                ProtectionDomain protectionDomain,
                                byte[] classfileBuffer) {
            if ("demo/app/Worker".equals(internalName)) {
                System.out.println("agent.transform demo/app/Worker");
            }
            return null; // Observe only, do not modify bytecode.
        }
    }
}
```

`premain` runs when the agent is activated at JVM startup. `addTransformer(new Probe(), false)` registers the transformer with the intent to only observe the load path and **does not declare that this transformer supports retransformation**. The `false` parameter **does not mean** the whole JVM lacks retransformation support; it only indicates that this transformer was registered in a mode that does not support such callbacks per the API.

The matcher `"demo/app/Worker"` uses the **internal class name with `/`**, differing from the fully qualified name used in `Class.forName`, which is `"demo.app.Worker"`.

### 6.3. `src/demo/app/Main.java`

```java
package demo.app;

public final class Main {
    public static void main(String[] args) throws Exception {
        System.out.println("app.main");

        Class<?> workerType = Class.forName("demo.app.Worker");
        Object worker = workerType.getConstructor().newInstance();
        workerType.getMethod("execute").invoke(worker);

        System.out.println("app.done");
    }
}
```

The application deliberately uses `Class.forName` **after printing `app.main`** to force loading `Worker` at an explicit point, avoiding reliance on when the JVM eagerly resolves a class referenced directly in `Main`'s bytecode.

### 6.4. `src/demo/app/Worker.java`

```java
package demo.app;

public final class Worker {
    public Worker() { }

    public void execute() {
        System.out.println("worker.execute");
    }
}
```

### 6.5. `agent.mf`

```text
Premain-Class: demo.agent.LoadProbeAgent
```

The manifest file must have a valid trailing newline. The `jar` tool combines the supplied manifest content with required JAR metadata. `Premain-Class` is the entry point for an agent loaded at startup, **not the application's Main-Class**.

### 6.6. Compiling, Creating the Agent JAR, and Running

From the `demo` directory containing `src`, run the following commands (sequentially):

```bash
mkdir -p classes
javac --release 17 -d classes \
  src/demo/agent/LoadProbeAgent.java \
  src/demo/app/Main.java \
  src/demo/app/Worker.java

jar --create --file load-probe-agent.jar \
  --manifest agent.mf -C classes demo/agent

java -cp classes demo.app.Main

java -javaagent:load-probe-agent.jar -cp classes demo.app.Main
```

The command block above uses shell syntax with line continuation `\`, suitable for Unix-like shells. On Windows PowerShell, you can place each command on a single line to avoid line-continuation differences; the `javac`/`jar`/`java` flags remain the same.

**Output WITHOUT the agent:**

```text
app.main
worker.execute
app.done
```

**Output WITH the agent:**

```text
agent.premain
app.main
agent.transform demo/app/Worker
worker.execute
app.done
```

The example was compiled with `javac --release 17` and run on a compatible JDK to compare both outputs. The code requires no external AOP libraries.

### 6.7. Reading the Meaning of the Results Correctly

1. `agent.premain` appears before `app.main`: startup agent initialization was triggered.
2. `app.main` prints before `Class.forName("demo.app.Worker")` is called.
3. The transformer sees the bytes of `demo/app/Worker` on the load path and prints `agent.transform ...`.
4. The transformer returns `null`, so **the class still uses unmodified bytes**.
5. `worker.execute` runs and only prints `worker.execute`; no advice was injected.
6. When `-javaagent` is omitted, `premain` and the transformer are not registered, so no agent logs appear.

**Important:** The `agent.transform` line proves the transformer **was invoked**; it **does not prove weaving occurred**. A real weaving test must confirm that the code was transformed and advice actually runs at the desired join points.

### 6.8. Moving from "Observation" to Real "Weaving"

A weaver can replace the branch:

```java
return null;
```

with logic that produces **valid bytecode containing additional calls to advice**, and then returns the new `byte[]`. For example, conceptually, the body of `execute` could be transformed into:

```java
// Pseudocode of desired outcome, not code auto-generated by the demo agent.
void execute() {
    TraceAdvice.before("demo.app.Worker.execute");
    try {
        originalExecuteBody();
    } finally {
        TraceAdvice.after("demo.app.Worker.execute");
    }
}
```

A real bytecode weaver must preserve Java semantics, return values, exception flow, verifier rules, and advice call paths. It cannot simply call `originalExecuteBody()` if that method does not exist; the engine must create wrappers or relocate/rewrite the instruction flow validly. The snippet only illustrates the **desired effect**, not that the demo agent performs it.

## 7. Why Must the Transformer Be Attached Before the Target Class Is Defined?

Suppose:

```text
t0  JVM start
t1  Load class A
t2  Agent/transformer is registered
t3  Load class B
t4  A.execute()
t5  B.execute()
```

If A was already defined at `t1` while the transformer was only registered at `t2`, **normal load-time callbacks do not automatically re-run for A**. B, defined after `t2`, can pass through the transformer.

From this:

- A startup agent typically must be supplied via `-javaagent` so it initializes early enough for the application classes needing weaving.
- Weaving configuration can be loaded early, before many target classes are defined.
- Code that touches a target class during agent initialization can **accidentally load the target before the transformer is ready**.
- Classes are loaded on demand, so tests should cover both startup paths and late-loading paths.
- If a class is already loaded, replacing the JAR file or registering a new transformer **does not automatically transform the live Class object**.

### Premature Loading Inside the Agent Itself

Suppose the agent initializes a helper, the helper directly references a target business class, and the JVM must load the target to resolve the dependency. If this happens **before `addTransformer`**, the first-load weaving opportunity for that class may already be lost.

One design strategy is to keep `premain` logic minimal:

1. Read minimal configuration without eagerly touching targets.
2. Register the appropriate transformer.
3. Defer initializing helpers with broad dependencies if doing so risks loading targets.
4. Verify that target classes actually load after the transformer is ready.

Not every late load is a problem; the issue is **the relative ordering between when a class is defined and when the hook takes effect**.

## 8. Already Loaded: Retransformation Differs from Ordinary LTW

Java Instrumentation offers capabilities related to:

- `Instrumentation.isRetransformClassesSupported()`: whether the runtime supports the retransformation mechanism.
- `Instrumentation.addTransformer(transformer, true)`: registers a transformer capable of participating in retransformation when supported.
- `Instrumentation.retransformClasses(...)`: requests re-processing of certain already-loaded classes, if supported and the classes are eligible.
- `Instrumentation.isModifiableClass(...)`: checks whether a class can be modified via the corresponding API.
- `Instrumentation.redefineClasses(...)`: another redefinition mechanism with its own set of constraints.

**Retransformation is not "a new class load."** Existing `Class` objects and live instances are not simply replaced by a freshly defined class. The JVM imposes restrictions on structural changes during redefinition/retransformation; depending on the API/JVM, one cannot assume the freedom to add/remove methods, fields, change the class hierarchy, or alter signatures arbitrarily.

### Two Approaches to Distinguish

**Weaving at first load:** the transformer generates suitable bytes before `defineClass`, while the class has not yet been used as a runtime type. This is load-time weaving in the direct sense.

**Transforming already-loaded classes:** uses additional APIs if supported by the environment; requires checking modifiability and structural restrictions. It is not a reliable strategy if an application arbitrarily wants to alter every characteristic of a class mid-flight.

If the goal requires a bytecode structure that cannot be added post-load, design the agent and weaver to intervene **before class definition**, or use another supported interception boundary.

## 9. Class Loaders Determine Where Classes Are Defined

A **class loader** participates in locating and defining classes. In many JVM applications there are:

- **Bootstrap loader** for foundational platform classes.
- **Platform loader** for a set of platform modules.
- **Application/system loader** for normal application code.
- **Custom loaders** used in plugin architectures, containers, or when isolating library versions.

Do not assume every custom loader follows the exact same parent-first policy; what matters is **which loader defines the target class** and whether the transformer/runtime support can observe/access that loading path.

### Class Identity: Name Alone Is Not Enough

In the JVM, a class can be distinguished by its **binary name and defining class loader**. Two classes named `example.Service` defined by two different loaders can be **two distinct runtime types**.

```text
PluginLoader A --defines--> example.Service  [Type A]
PluginLoader B --defines--> example.Service  [Type B]

Same binary name, but type identity is not necessarily the same.
```

This affects:

- Pointcut type matching when classes of the same name appear in different loaders.
- Metadata caches keyed by `Class<?>` or class name.
- Casts/reflection callbacks between advice and target.
- Ability to load helper/advice classes referenced by the woven bytes.
- Plugin reload workflows: a new loader can create a new generation of classes.

### Class Loader Filters and Pointcut Filters

An engine may allow weaving only classes defined by specific loaders. That helps avoid accidentally weaving framework/runtime libraries or out-of-policy plugins. However, if the loader filter is too narrow, valid targets may miss instrumentation.

Filtering solely by **class name** may also be insufficient when multiple loaders host identically named classes; add loader/module/artifact criteria when supported by the tool and worthwhile for the requirement.

## 10. Why Woven Bytecode Must Be Able to Access the Advice Runtime

Suppose the weaver inserts an instruction into `app.Service` equivalent to:

```java
TraceRuntime.before("Service.run");
```

When the JVM verifies/links/executes the woven class, it must resolve the reference to `TraceRuntime` according to class-loading and access rules.

A transformer may **see the class bytes**, yet the bytecode it produces may **fail to load or invoke the advice runtime**. The result can be linkage errors, access errors, or unexpected behavior.

Therefore, you must ensure:

1. Helper/advice classes are on a loading path accessible to the target loader.
2. Types needed by the helper can be resolved along the module graph.
3. Woven code does not make illegal references to inaccessible packages/members.
4. Helper initialization does not trigger circular loading or recursion back into the same transformer.
5. If multiple class loaders are supported, each loader either has **its own helper version** or shares one carefully designed for that purpose.

### Bootstrap Classes Are a Special Case

Do not infer that an agent observing application classes will safely and automatically instrument core classes managed by the bootstrap loader. Weaving platform classes can create circular loading dependencies, degrade critical performance, or hit security/runtime boundaries. Agents may provide helpers via the bootstrap search path or special strategies, but that is an advanced problem requiring thorough testing.

**The default strategy should be a narrow scope tailored to real needs**, not transforming the entire JDK.

## 11. Class Loading and JPMS: Related but Distinct Concepts

The **Java Platform Module System (JPMS)** is a mechanism for organizing named modules. A module has a `module-info.java` declaring relationships such as:

```java
module com.example.business {
    exports com.example.business.api;
}
```

A module consuming it:

```java
module com.example.app {
    requires com.example.business;
}
```

Key concepts:

- **Readability:** which module is permitted to read which module.
- **Exports:** which public API packages are accessible at compile/runtime under JPMS rules.
- **Opens:** which packages permit deep reflective access at runtime to specified modules or more broadly.
- **Module layer:** a set of resolved modules in a runtime structure; multiple layers can exist.
- **Class loader:** the mechanism defining classes; multiple modules can be defined by one loader, and an application can use multiple loaders/layers.

**JPMS is not a weaver.** `requires` or `exports` does not attach advice to methods. They affect the ability of **woven code** or **reflective helpers** to access required types/members.

### `exports` and `opens` Are Not Equivalent

| JPMS Declaration | Primary Purpose | Does Not Guarantee |
| --- | --- | --- |
| `requires other.module;` | Declares dependency/readability | Access to every private package in the other module |
| `exports p;` | Exposes public API of package `p` to modules that read it | Arbitrary deep reflection on private members |
| `exports p to x;` | Exports public API only to named modules | Access for any other module |
| `opens p;` | Allows deep reflective access to package `p` at runtime | Compile-time access equivalent to `exports` |
| `opens p to x;` | Allows selective deep reflective access | Automatic code weaving in package `p` |

An agent or weaver that only needs to read class **bytes** may have different permission needs from runtime advice using **Reflection** to call private methods. Diagnose whether an error belongs to **bytecode transformation**, **module readability**, **Java access control**, or **Reflection access**, instead of blindly opening every package.

## 12. Java 9+ Provides Module Information to Transformers

Modern Java Instrumentation provides an overload of `transform` with an additional `Module` parameter. This is useful when multiple named modules contain classes with similar names/packages or when scoping by module.

Example of **an illustrative code snippet replacing the `transform` method in a transformer**, not a standalone Java file:

```java
@Override
public byte[] transform(
        Module module,
        ClassLoader loader,
        String internalName,
        Class<?> classBeingRedefined,
        java.security.ProtectionDomain protectionDomain,
        byte[] classfileBuffer) {

    if ("demo/app/Worker".equals(internalName)) {
        String moduleName = module != null && module.isNamed()
                ? module.getName()
                : "<unnamed>";
        System.out.println("module=" + moduleName);
    }

    return null;
}
```

In a concrete implementation, ensure the transformer is compatible with the target Java version and API override signature. `Module.getName()` returns `null` for unnamed modules; checking `isNamed()` helps produce meaningful labels.

### Module Name Alone Is Not a Sufficient Pointcut Condition

A class inside module `com.example.business` does not necessarily contain matching join points. You still need to combine:

- Module/loader/class filters.
- Type/method metadata.
- Join point kind (call vs. execution).
- Pointcut conditions.
- Runtime conditions, if any.

Logging `moduleName` in `transform` only tells you which module is having a class defined; **it does not tell you whether advice was woven into individual methods**.

## 13. `Instrumentation.redefineModule` and Access Permissions

Java Instrumentation provides an API to adjust certain module relationships for already-loaded modules, such as **adding read edges, exports, or opens** for legitimate runtime instrumentation needs.

However, proceed with caution:

- Do not treat this API as a universal fix for every weaving error.
- Add only the module relationships/access genuinely required by transformed code or helpers.
- Do not assume a module graph adjustment enables instrumenting previously loaded classes.
- Changing module access does not automatically turn a method into a woven join point.
- Tools may still need to reprocess classes or plan transformers separately.

For example, if woven bytecode in a business module references `TraceRuntime` in an agent module, ensure the JVM can resolve and access that reference under the module graph. If a reflective helper calls a private method, an additional `opens` need may arise. **Adding `reads` does not replace `opens`**, and `opens` does not automatically supply matching or weaving conditions.

## 14. Named Modules and Unnamed Modules

Classes running on the **classpath** typically belong to the **unnamed module** of the corresponding class loader. Classes running on the **module path** can belong to resolved **named modules**.

An agent supplied as a JAR without a module descriptor can run under Java agent module/classloader rules while its targets belong to named modules. This raises questions absent from a small classpath application:

- Can the target module read the module containing the advice helper?
- Does the helper package need to be exported to the target module?
- Can the target call the public/static entry point injected by the weaver?
- Does an annotation resolver perform deep reflection into target packages?
- Does the runtime agent have a proper mechanism to adjust the module graph if needed?
- Which module layer's loader loaded the class?

Do not move an application to the module path and assume **the agent will definitely stop working**; nor assume **the agent definitely has access for every woven reference**. Verify against the real runtime model.

### Module Layers and Dynamic Plugins

An application can create a dedicated module layer to load plugins after `main` has started. If the transformer remains registered and the corresponding class-definition path is observed by runtime instrumentation, subsequently defined classes **can** be processed. Keep in mind:

- The new layer's class loader may differ.
- Separate module graph/readability applies.
- Identical class names in different layers/loaders can be distinct types.
- Helpers called by woven classes must be available in the appropriate layer/loader.
- Matcher caches keyed by class name can break during plugin reloads.

**Do not equate a resolved module with all of its classes already being loaded.** JPMS module graph resolution and individual class loading are two distinct levels.

## 15. Distinguishing Java Module Relationships from Build Module Relationships

"Load-time weaving module B" can be misunderstood as the JVM defining all classes of B at once. With JPMS, a named module may be resolved upfront, yet **individual classes are still loaded on demand**. Transformers operate on **class bytes**; there is no default "transform the entire module at once" step simply because a module appears in the graph.

```text
Resolved module graph:
  app ---> business ---> storage

On-demand class loading:
  app.Main
  business.OrderService
  storage.ConnectionFactory
  business.Helper
  ...
```

An LTW engine can **filter by module** while still receiving callbacks for **each individual class** as it is defined. This differs from **post-compile weaving**, where a tool can inspect an entire JAR containing many classes before the program runs.

### If a Module Is Never Used

If classes in module B are never loaded, the transformer may never see them. That is not necessarily a bug: **without a class-definition event, there is no hook point for LTW to process that class**.

A test that only exercises the startup path can miss classes loaded only by rarely used features. Test late-loading paths as well when coverage matters.

## 16. Method Call vs. Method Execution: Which Side's Loader Matters?

Suppose module `checkout` calls `invoice.create()` in module `billing`:

```text
Module checkout                      Module billing
  Checkout.submit()
        |
        +----- call site -----------> InvoiceService.create()
                                            |
                                         execution
```

If the pointcut selects a **method call join point** originating from `Checkout.submit`, the bytecode needing weaving is usually **the caller class in checkout**, because that is where the call instruction lives.

If the pointcut selects a **method execution join point** on `InvoiceService.create`, the bytecode needing weaving is usually **the callee class in billing**, because that is where the method body lives.

With LTW:

- A transformer observing checkout classes as they load can instrument the checkout call site if the engine supports call join points.
- A transformer observing billing classes as they load can instrument billing method execution if the engine supports execution join points.
- Seeing classes on only one side **does not automatically instrument points belonging to the other side**.
- Defining the aspect in a third module `observability` **does not determine** where bytecode must be modified.

### Observing at the Caller Is Not Equivalent to Execution at the Callee

A call site may be invoked multiple times without reaching target execution because the call was blocked or argument evaluation threw an exception before entering the method body. Conversely, a target execution can be invoked from many callers as well as self-invocation. **The two point kinds can observe different sets of events**, so metrics and coverage must define boundaries from the outset.

## 17. How LTW Differs from Proxies for Self-Invocation

Consider:

```java
// Illustrative declaration snippet.
class PaymentService {
    void run() {
        validate(); // internal call on this
    }

    private void validate() { }
}
```

A **proxy outside the target** can intercept `proxy.run()`, but the internal `this.validate()` call inside the target does not go back out through the proxy. If `validate` is private, an override/interface-based proxy cannot directly intercept it like a public method either.

If **`PaymentService` bytecode is woven** at `validate` execution or the call site in `run` and the engine supports that point kind, it can apply advice to internal calls. However, that condition **does not hold automatically merely because an agent was enabled**:

1. The class must be within weaving scope.
2. The transformer must apply in time and emit valid bytes.
3. The pointcut must match the join point.
4. The engine must support intervening at that private method/call site.
5. The JVM must use the woven class version.

Hence **LTW can close proxy coverage gaps in certain models**, yet one should not claim "LTW always catches every self-invocation" without verifying the tool.

## 18. Multiple Transformers and Transformation Ordering

A JVM can have **multiple Java agents** or multiple registered `ClassFileTransformer` instances. Each transformer can observe class bytes at an appropriate stage of the transformation chain.

This raises several questions:

- Does Transformer A receive original bytes or bytes already processed by B?
- Do two transformers modify the same method?
- Could an earlier transformer strip information that a later transformer needs for pointcut matching?
- Does any transformer emit bytecode that fails JVM verification?
- If both inject advice into the same method, what is the actual advice order?
- Could a class be woven twice due to another agent or build step?

Java Instrumentation defines specific rules for transformer ordering based on registration and retransformation capability; consult the API contract and deployment configuration. Do not rely on an arbitrary ordering unless guaranteed by the runtime/tool.

### Double Weaving and Reentrancy

If method `save` is woven twice, an auditing advice may execute twice for a single execution. If advice calls code that also satisfies the pointcut, recursion can occur. Fixes typically involve **matching scope**, detecting already-woven bytecode, excluding runtime support classes, or designing proper idempotency—**not merely filtering out duplicate logs**.

Do not deploy a "catch-all" transformer without accounting for co-running observation transformers, profilers, and instrumentation tools.

## 19. Valid Bytecode: Limits of Class Transformation

Weaving advice is not just "inserting a Java line" into a class file. The engine must produce a valid class file structure:

- Valid constant pool entries and symbolic references.
- Proper method descriptors and access flags.
- Control-flow graph retains valid branches/returns/throws.
- Exception handlers and `finally` equivalents must preserve semantics.
- Stack map frames, operand stack, and local variables must be valid.
- Bytecode version matches the runtime JDK.
- Does not break constructor/class initialization invariants.
- Helper types resolve under class loader/module access rules.
- Does not corrupt synchronization, exception propagation, or return values.

A flaw in any of these can prevent class loading with `VerifyError`, `ClassFormatError`, `NoClassDefFoundError`, `IllegalAccessError`, or other linkage errors depending on the cause. **Not every error in this group stems from a bad pointcut**.

### Fix at the Layer Where the Error Occurs

| Symptom | Cause Categories to Check |
| --- | --- |
| `premain` prints nothing | Agent not loaded, wrong manifest/path, or startup error |
| `premain` runs, no target transform | Class not yet loaded, loaded too early, filtered out, different module/loader |
| Transform runs, no advice | Transformer only observes, pointcut doesn't match, returns `null`, or engine skips method |
| Class load fails after transform | Invalid bytecode, unresolvable helper, access permissions |
| Advice runs only on some call paths | Call vs. execution, proxy bypass, implementation/loader variants |
| Advice runs multiple times | Multi-pass weaving, multiple aspects, retry/proceed, or overly broad matcher |
| Advice sees wrong context on workers | Context propagation/scoping, not necessarily caused by LTW |

**First distinguish "transform callback invoked" from "bytes actually modified" and "advice executed at the join point."**

## 20. Class Initialization and Side Effects from Instrumentation

When transformers and helpers load, they can trigger loading of additional classes. If a helper references classes inside the weaving scope, complex loading chains, recursion, or unpredictable initialization order can occur.

Best practices:

- Keep agent bootstrap code minimal.
- Filter early in the transformer by class name/package/module.
- Separate weaver helpers cleanly from business objects.
- Keep transformer logging simple and avoid depending on code being woven.
- Avoid network I/O or heavy blocking on the class-loading path unless truly necessary.
- Account for multiple threads requesting class loads and callbacks firing on different threads.

A runtime aspect may require instance state, yet **aspect initialization** and **class transformation** are distinct lifecycles. Do not infer from a transformer having run that aspect instances are created and ready for all invocations.

## 21. Caching When Modules or Class Loaders Change

A weaver may cache analysis decisions:

```text
(classLoader, className, module, configVersion) -> weave decision
```

This is only a **conceptual key design**. Real cache keys also depend on bytecode digest, class version, pointcut set, and internal state.

If caching only by `className`, two plugin loaders both having `com.example.Service` with different bytes could receive the wrong decision. If the cache holds strong references to `ClassLoader` in a plugin system supporting unload/reload, it can cause memory leaks.

Consider:

- Loader identity, not just name.
- Module layer/version.
- Byte hash/fingerprint when multiple variants share a name.
- Pointcut and configuration versions.
- Invalidation policy on plugin unload/reload.
- Aligning cache lifetime with loader lifecycle.

**A class loader may fail to be garbage-collected if unnecessary strong references remain in a global cache.** Instrumentation tools may have their own caching strategies; not every application needs to implement one itself.

## 22. Can LTW Configuration Change After Startup?

A running engine's configuration can be changed, but distinguish:

**Rules for classes loaded later:** if the transformer reads new config when invoked, subsequently loaded classes can receive the new transformation.

**Already-defined classes:** do not automatically change just because a pointcut was updated. To affect them, the engine needs a suitable mechanism (retransformation/redefinition, proxy reconfiguration, or restart/redeploy).

**Advice runtime:** a woven class can call a helper that reads dynamic runtime configuration on each invocation. In that case, **advice behavior** can change while **bytecode stays unchanged**, yet adding a previously uninstrumented join point does not happen automatically.

Thus there are three distinct kinds of updates:

1. **Changing runtime conditions** that existing bytecode can already check.
2. **Changing weaving scope for soon-to-be-loaded classes**.
3. **Changing bytecode of already-loaded classes** via permitted dynamic mechanisms.

Do not lump all three into a blanket claim that "LTW supports hot reload."

## 23. Java Version, Module, and Agent Compatibility

An LTW engine might generate bytecode incompatible with the target JDK, or use APIs/features absent on an older runtime. With Java 17+:

- Class file version must be supported by the runtime.
- Agent JAR manifest and `premain` must be valid.
- `Instrumentation` APIs may have optional capabilities; check support rather than assuming.
- Runtime module graph must allow woven references/helpers.
- Class loaders may differ between unit tests and deployment.
- Build tools might run tests on a JVM with `-javaagent` while production omits it, or vice versa.

The demo example compiled with `--release 17` to avoid depending on APIs newer than 17. For a real bytecode weaver, also verify it **supports class files of the running JDK** and does not break classes with newer compiler features.

### Dynamic Agent Attachment Is Not Startup LTW

Some Java runtimes/tools allow attaching an agent to a running JVM and invoking an `agentmain` entry point if attach is supported/permitted. By then, many target classes may **already be defined**. Clarify retransform/redefine support boundaries; do not infer that dynamic attach possesses all the privileges of a pre-class-loading startup agent.

Attach policies and JVM warnings can vary across versions and environments. For workflows requiring reliable coverage, **test the exact way the agent is deployed in the runtime environment**.

## 24. Module-Based AOP: Choosing Where to Weave by Join Point

A multi-module application:

```text
module checkout
    CheckoutFlow.submit()  ---- call ---->
module billing
    InvoiceService.create() ---- execution
module tracing
    TraceAdvice
```

For an **execution pointcut** on `InvoiceService.create`, the transformer must process **the class defining execution in billing** if bytecode weaving on that method is desired.

For a **call pointcut** originating from `CheckoutFlow.submit`, the transformer must process **the caller class in checkout**.

With an API proxy in checkout, tracing code can intercept calls passing through the proxy without modifying billing bytecode; however, other call paths into billing may bypass it.

What matters is not which module holds the advice, but **where the join point sits in bytecode/call paths**, and whether the module containing that point is observed by runtime instrumentation.

### Module Resolved but Class Not Loaded

Module `billing` may be resolved on the module path while its `InvoiceService` has not yet been loaded. When the class is first used, the transformer gets an opportunity to process its bytes. **Module resolution and class definition are two separate events**.

### Advice Loader Differs from Target Loader

The weaver may run from the agent loader, whereas woven code in billing executes under the target loader/module. Therefore, verify **the woven class as caller of the helper**, not merely that the agent itself can access `TraceRuntime`. Not every setup letting the agent see `TraceRuntime` lets billing resolve references to it.

## 25. Security Boundaries: LTW Does Not Replace Mandatory Checks

An auditing aspect may be woven across many classes. Yet if the engine excludes a module/plugin or misses early-loaded classes, some execution paths may lack auditing.

For security policies:

- Do not treat the presence of an agent as proof that **every sensitive method** is intercepted.
- Establish trustworthy execution points with no bypass paths.
- Test early/late class loading, multi-loader, module path, and deployment setups.
- Verify exact policies and advice ordering when multiple aspects match.
- Never dump secrets, tokens, or personal data into transformer logs just for debugging.
- Do not open entire modules to reflection when a narrower access change suffices.

If a security check is an invariant that must always hold, designing the protective boundary should not rely on an assumption that "the weaver will surely run." AOP can be one implementation mechanism or an added layer, backed by proper coverage evidence.

## 26. Interaction with Asynchronous Tasks and Thread Context

LTW occurs when **classes are loaded**, whereas woven advice executes at **runtime join points**. If a method is called from a worker thread or callback:

- The class may have been woven long before the worker was created.
- Advice still runs on the worker if execution passes through the woven join point.
- The caller's `ThreadLocal` data does not automatically transfer to the worker.
- A pointcut relying on synchronous control-flow context does not automatically span across executors/tasks.
- A method returning a `CompletableFuture` may return before asynchronous work completes.

**Class-loading coverage limits** and **context propagation limits** are two separate concerns. Fully weaving a method body does not automatically make thread A's trace ID appear on thread B.

To measure end-to-end async execution, identify join points at submission, execution, and completion, and link them via appropriate context propagation.

## 27. Testing LTW: Observing Three Layers of Evidence

A sound QA process distinguishes:

### (1) Was the Agent/Transformer Activated?

- Did `premain` run?
- Was the transformer registered?
- Did runtime invoke the transformer for the specific class?
- Under which module/loader was the class loaded?

**Evidence:** callback logs, instrumentation diagnostics, count of classes passing the filter.

### (2) Was Target Class Bytecode Actually Transformed Properly?

- Did the transformer return new bytes instead of `null`?
- Did the pointcut locate join points?
- Can the transformed class verify and link?
- Do helper references resolve and remain accessible?

**Evidence:** weaver diagnostics, controlled byte snapshots, bytecode inspection, class-loading tests. Do not log sensitive data from classes/arguments.

### (3) Does Advice Execute Properly on Business Paths?

- Does the intended method execution or call site actually occur?
- How many times does advice run relative to the target?
- Do results/exceptions preserve contracts?
- Are there bypass paths or unwoven implementation variants?

**Evidence:** behavioral tests from caller/target, positive/negative tests, concurrency and failure paths.

These three layers **cannot substitute for one another**. The demo example above proves (1) and intentionally **does not perform** (2) or (3).

## 28. Class Loading and Module Test Matrix

| Case | What to Verify |
| --- | --- |
| Agent enabled via `-javaagent` | `premain` runs before the application |
| Agent disabled | No transformation callbacks occur |
| Target class loaded after registration | Transformer observes the target class |
| Target class loaded before registration | Does not automatically receive first-load callback afterward |
| Target class already loaded, retransform requested | Does runtime allow it; is the class modifiable |
| Class outside scope | Not unintentionally woven |
| Class in scope but pointcut doesn't match | No unintended advice injected |
| Class in a named JPMS module | Module identity and helper access are accurate |
| Class in an unnamed module | Unnamed module handled correctly |
| Custom class loader | Matching/caching respects loader appropriately |
| Two loaders load same class name | Types/bytecode/policies are not mixed up |
| Late-loaded plugin/module layer | Transformer covers classes in new layer if supported |
| Helper in another module | Woven class can resolve/access helper |
| Package not `opens` | Distinguish Reflection errors from weaving errors |
| JAR transformed, runtime uses original | Tests catch wrong artifact/loader |
| Two transformers applied together | Neither corrupted bytes nor duplicate advice |
| `private`/`static`/`final` method | Does engine actually support the targeted join point |
| Self-invocation | Test call site/execution per mechanism used |
| Caller in module A, callee in B | Distinguish where call vs. execution join points reside |
| Callback running on worker thread | Advice coverage and context propagation tested separately |
| Target throws exception | Advice preserves/alters outcome per contract |
| Config changed after load | Which behavior changes without retransform |

### Testing Against Production-Like Configuration

A test JVM with `-javaagent` does not guarantee production startup has that flag. An app run from an IDE/classpath can behave differently when deployed on module paths/containers. Check:

- Actual JVM startup arguments used.
- Path and manifest of the agent JAR.
- Actual module path/classpath, loaders/layers.
- JDK version, bytecode weaver, and class-file format.
- Which classes load early in production but late in tests.
- Enabled/disabled state of filters and weaving configs.

## 29. Diagnostic Procedure When Advice Does Not Run

**Step 1 — Check the agent.** Is `-javaagent` correct? Does the manifest have `Premain-Class`? Were there agent startup errors?

**Step 2 — Check the transformer.** Was it registered successfully? Did it see the target class? Are internal names using `/` rather than comparing `.`-separated strings?

**Step 3 — Check timing.** Was the class loaded before the transformer registered? Was dynamic attach used without retransformation?

**Step 4 — Check class loader/module.** Which loader and JPMS module does the target belong to? Are there plugin layers or duplicate class names?

**Step 5 — Check scope.** Did the transformer exclude the class via package/module/loader filters? Is the target point in caller or callee bytecode?

**Step 6 — Check pointcut.** Is the join point call, execution, or another kind? Do signatures, overriding, inherited methods, annotations/generic bridges match?

**Step 7 — Check bytes.** Did the weaver actually return modified bytes or `null`? Were there verification/linkage or helper access errors?

**Step 8 — Check ordering and other aspects.** Did an outer around advice skip `proceed`, preventing target/inner advice from running?

**Step 9 — Check business path.** Did the call occur, bypass a proxy, invoke via reflection, or run in another worker/process?

**Step 10 — Check observability.** Did advice run while logs/metrics were disabled or sampled? Separate "advice entered" from "stdout produced."

Do not add `opens` or wildcard-weave entire modules before classifying the failure.

## 30. Common Mistakes

1. **"Agent printing in `premain` means every class is woven."** It only means the agent got a chance to register a transformer.
2. **"Transformer printing the class name means advice ran."** A load callback differs from a runtime join point.
3. **"Returning `null` from a transformer means weaving succeeded."** `null` means bytes were left unchanged in that callback.
4. **"Already-loaded classes get woven when config changes."** Does not happen automatically without another dynamic mechanism.
5. **"Retransformation is like recompiling source."** The API has structural/class-modifiability limits.
6. **"Having a named module means every class is loaded."** Module resolution differs from class loading.
7. **"`requires`/`exports` makes AOP work by itself."** JPMS governs access, not weaving.
8. **"Adding `opens` fixes everything."** It only addresses Reflection/access issues.
9. **"Agent sees bytes, so target can definitely call the advice helper."** Class resolution and module access are still required.
10. **"Same class name means same runtime class."** The defining loader is part of class identity.
11. **"A transformer is always called exactly once per class."** Retransformation, loaders, and pipelines can produce multiple callbacks; check the contract.
12. **"LTW handles every method including private/final."** Check the engine and join point kind.
13. **"A call pointcut in module A sees every call site in B."** Not if B's bytecode was not instrumented.
14. **"An execution pointcut in B only needs to weave B's interface."** The implementation method body may reside in another class.
15. **"Weaving is synonymous with proxying."** Proxies have their own interception path and can be bypassed.
16. **"Full weaving automatically propagates ThreadLocal across executors."** Class transformation does not propagate context.
17. **"Two independent agents won't conflict."** Ordering, bytes, and helper dependencies can interact.
18. **"One startup test covers late-loaded plugins."** New loaders/module layers must be tested.
19. **"With advice in place, any result/argument can be changed."** Modification rights depend on advice, join point, and type contracts.
20. **"Missing logs equals missing weaving."** Advice may have run while the sink/metric was disabled; gather layered evidence.

## 31. Hands-On Exercises

1. Create the exact three Java files and manifest from the example, run without and with the agent, and explain both outputs.
2. Change the class name matcher to `"demo/app/Main"`. Could the transform log for `Main` appear before `app.main`? Why?
3. Add a `demo.app.Helper` class and call `Class.forName` for it before `Worker`; build a filter observing both classes and analyze log order.
4. Change `Class.forName` to the `initialize=false` overload. Distinguish loading from initialization; add a static initializer to `Worker` to verify.
5. Have the agent instantiate `new Worker()` **before `addTransformer`** (ensuring app classes are on the agent classpath appropriately). Predict how early class loading affects the hook and explain the risks of this design.
6. Modify the matcher to also print `loader == null`, or the class loader's class/name if non-null. Do not use that information as security data.
7. Add the Java 9+ `transform(Module, ...)` overload and print `module.isNamed()` and `getName()` for `Worker`.
8. Run the classpath application, then organize `Main`/`Worker` into a named JPMS module, adjust compilation, and observe the module name.
9. Design a two-module model `checkout` and `billing`; identify where bytecode needs weaving if selecting call sites in `checkout`.
10. With the same two modules, identify where to weave if selecting execution of `BillingService.create`, regardless of caller.
11. Draw a timeline: transformer registered at t2, class A loaded at t1, class B loaded at t3. Which classes can be intercepted in the first-load callback?
12. Look up the contract of `Instrumentation.isRetransformClassesSupported()` and `isModifiableClass` in your JDK; why must these results be checked before retransforming?
13. Write a test with two identically named classes across two custom loaders to illustrate class identity and the risk of name-only caches.
14. Create a helper class in another module; analyze which `read`/`export`/`open` edges are actually required when woven bytecode references the helper.
15. Simulate two transformers: one that only logs and one that hypothetically injects advice. Name at least three potential bugs if both edit the same method.
16. Design tests distinguishing "transform callback invoked" from "bytecode modified" and "advice executed."
17. A method is called from a worker in an executor: does LTW automatically propagate trace IDs from the caller's `ThreadLocal`? If not, what must be handled separately?
18. A plugin module is loaded after startup: list assumptions that must be verified about transformer registration, class loaders, module layers, and advice helpers.
19. Build a coverage matrix with at least five paths that **must run advice** and five paths that **must not run advice**, checking each via runtime tests.
20. Propose a release checklist ensuring production actually runs with the right agent JAR, config, module path, and JDK version.

**Self-Check:** When you see `agent.transform`, is that enough to conclude the code is woven? Why does `return null` leave bytecode unchanged? Does a resolved module mean all its classes are loaded? Why does class loader identity alter matching? If a pointcut selects calls from A and execution in B, what bytecode needs intervention? Why does retransformation differ from first-load weaving? Does `opens` create advice by itself?

## Conclusion

**Load-time weaving is AOP composition at the class-definition boundary, not per-method invocation or a global switch.** Understanding and implementing it properly requires grasping **loading–linking–initialization**, transformer registration timing, the difference between first-load and retransformation, class loader scope, Java module readability/exports/opens, and runtime helper resolution. A reliable LTW design separates **transform callback invoked**, **bytecode genuinely woven**, and **advice actually running at join points**, while testing modules/class loaders, caller/callee, early/late class loading, bypass paths, and deployment configurations. Once these boundaries are clear, AOP can be applied consistently without sacrificing program correctness just for the illusion of "weaving everywhere."
