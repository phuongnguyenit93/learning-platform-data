# Runtime Interception and Platform Limits in AOP

> **Learning Objective:** Understand that "runtime interception" in Aspect-Oriented Programming (AOP) may refer to **calls routed through a runtime interceptor/proxy**, **weaving when classes are loaded**, or **instrumentation/transformation of classes in a running JVM**. Distinguish these mechanisms from one another and from compile-time weaving; evaluate limits regarding join points, class loading, bytecode, modules, methods, constructors, native behavior, threads, and deployment. Know how to design test cases proving precisely **which paths are intercepted and which are not**.

## 1. "Runtime Interception" Is Not a Single Mechanism

A Java program can apply cross-cutting concerns—logging, timing, technical auditing, tracing, or boundary control—in multiple ways. Some people call all of them "runtime AOP," yet that label obscures crucial differences.

Three typical groups:

1. **Runtime interception via proxy/decorator/interceptor:** the caller invokes an intermediary object. That object executes additional logic and may forward to the target object. It does not necessarily modify the target class's bytecode.
2. **Load-time weaving (LTW):** a mechanism processing bytecode **before or during class definition/loading** into the JVM; advice is woven into appropriate class locations.
3. **Instrumentation for a running JVM:** an agent or equivalent mechanism can observe loaded classes, perform permitted bytecode transformations, and under certain conditions request **retransformation/redefinition** of already-loaded classes.

These three groups can work together, but they do not possess identical power. A proxy sees **calls passing through the proxy**; a bytecode weaver needs **visibility and permission to process the relevant classes/code**; instrumentation on already-loaded classes is subject to **VM, class file, and transformation API constraints**.

The first question is not "is runtime AOP enabled?", but rather:

> **Which mechanism actually receives control, at which boundary, and starting from what point in time?**

## 2. Reviewing Related AOP Concepts

| Concept | Question It Answers | Example |
|---|---|---|
| **Join point** | What kinds of program points/events can be intercepted? | Method execution, method call, field access, constructor execution if supported by the model |
| **Pointcut** | Which points belong to the target set? | Select order-processing methods, excluding internal operations |
| **Advice** | What behavior is combined and when does it run? | Run before, after, after throwing, around |
| **Aspect** | Where is the cross-cutting concern organized? | Processing-time observation module |
| **Weaving** | How is advice integrated at the corresponding points? | Code generation/transformation or other suitable mechanism |
| **Runtime path** | At actual runtime, does execution traverse the interception point? | Calling via proxy instead of calling target directly |

There is no single unified **join point model** across all AOP tools. A tool that only intercepts method calls through an interface differs from a tool capable of weaving into **method calls**, **method executions**, **field get/set**, or **constructors**.

Avoid two false inferences:

- **"Valid pointcut" does not mean "advice will run":** the class might not be woven, the call might not traverse a proxy, or the point might never occur.
- **"Advice did not run" does not mean "business logic did not run":** the caller may have invoked the target object directly.

## 3. Distinguishing Weaving Time from Advice Execution Time

In every AOP mechanism with advice, **advice can run at runtime** when a join point occurs. That does not mean **weaving necessarily occurs at runtime**.

~~~text
Compile-time weaving:
  source + aspects -> weaving / build -> woven class -> JVM runs advice

Binary/post-compile weaving:
  existing classes + aspects -> bytecode transformation -> JVM runs advice

Load-time weaving:
  JVM needs to define class -> transformer/weaver -> woven class
                                                   -> JVM runs advice

Runtime proxy/interceptor:
  create/select proxy -> caller traverses proxy -> handler runs
                                                -> may invoke target

Runtime retransform/redefine (when supported):
  JVM already has class -> request valid retransformation -> future calls
                           may run new bytecode per VM contract
~~~

This creates two independent axes:

- **When is the interception mechanism bound/finalized?** Compile time, post-compile, class loading, after class definition, or when creating/selecting an intermediary object.
- **When does advice execute?** When an actual join point is observed and its conditions match.

A woven method might never be called in a test case; no advice runs, yet it is not a weaving bug. A proxy can be created successfully while the caller still holds a direct target reference; the handler still does not run.

## 4. Comparing Runtime Interception Techniques

| Property | Proxy/Interceptor | Load-Time Bytecode Weaving | Retransform/Redefine Loaded Classes |
|---|---|---|---|
| **Primary boundary** | Calls passing through an intermediary | Points in class code processed before definition | Points in class version updatable within VM capabilities |
| **Requires modifying target bytecode?** | Not necessarily | Usually yes | Possibly, if actual transformation is requested |
| **Direct call on original object** | Typically bypasses proxy | Observable if corresponding code was woven | Depends on modified code and join point model |
| **Already-loaded classes** | New proxy can be created, but callers must use it | Usually does not auto-reweave loaded classes | Only when VM, agent, class, and transformation support it |
| **Private/static/constructor/field** | Depends on proxy type; many types not covered | Depends on join point model and weaving limits | Depends on join point model, bytecode, and VM limits |
| **Notable constraints** | Reference routing, dispatch, proxy type | Class loader, transformer, class format, modules | Instrumentation permissions, modifiability, class schema, live state |
| **Common failure modes** | Proxy bypass, self-invocation, wrong dispatch | Wrong class processed, class version, buggy transformer | Not retransformable, schema change rejected, linkage/verification |

This table is not the specification of a single framework. It helps choose **verification questions** before designing a solution.

## 5. Runtime Proxy: Where Interception Is the Call Path

A proxy is an object that receives calls in front of a target object. In Java, `java.lang.reflect.Proxy` provides a mechanism to create an object implementing specified **interfaces** and forward interface method calls to an `InvocationHandler`.

~~~text
client
  |
  | call service.execute()
  v
proxy implements Service
  |
  | InvocationHandler.invoke(...)
  v
target ServiceImpl.execute()
~~~

If the client holds the target directly:

~~~text
client ----------------------> target.execute()
                     (does not go through proxy handler)
~~~

Therefore, **reference routing** is part of the runtime interception contract. A `ServiceImpl` instance does not automatically route all calls against itself through a proxy merely because a proxy pointing to it was created.

### 5.1. Self-Invocation and Calls Inside the Target

A method on the target may call `this.internal()`, `internal()`, or another method on the same object. Those calls **do not automatically go back out to the proxy**.

A handler wrapping `execute()` can record an event for `execute()`, yet that does not mean every internal method call inside the target passes through the handler.

This is a limitation of **intermediary-object interception**. A mechanism weaving code directly at method execution or call sites can have different coverage. Do not say "AOP can never intercept self-invocation."

### 5.2. Static, Private, and Final Cannot Be Lumped Into One Rule

- **Static methods** are not dispatched as instance methods of a proxy interface.
- **Private methods** are not methods that a typical interface proxy represents.
- **Final methods** cannot be overridden by a subclass, yet that does not prevent an **interface proxy** from intercepting calls at the outer boundary before delegating to the implementation.
- **Final classes** cannot be subclassed; that constraint affects subclass-based proxies, not as an argument negating all forms of bytecode weaving.

Conclusions should always take the form **"mechanism X is constrained by Y,"** not "no AOP can ever intercept method kind Z."

## 6. Runnable Java 17 Example: What a Proxy Sees and What It Misses

The program below uses Java Dynamic Proxy to illustrate:

1. The target's constructor runs before the proxy is created.
2. Calls through the proxy trigger the handler.
3. Calling `this.finish()` internally within the target **does not create a new interception**.
4. Direct calls to the target bypass the handler.
5. Static methods do not go through the proxy's interface method path.

**This is a standard-Java runtime interception simulation, not a bytecode transformation program or a general AOP tool.**

Save as `RuntimeProxyDemo.java`:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;

public class RuntimeProxyDemo {
    interface Service {
        void execute(String job);
        void ping();
    }

    static final class ServiceImpl implements Service {
        private int completed;

        ServiceImpl() {
            System.out.println("target constructor");
        }

        @Override
        public void execute(String job) {
            System.out.println("target execute " + job);
            finish();
            completed++;
        }

        @Override
        public void ping() {
            System.out.println("target ping");
        }

        private void finish() {
            System.out.println("target internal finish");
        }

        static void staticCheck() {
            System.out.println("target static");
        }
    }

    public static void main(String[] args) {
        ServiceImpl target = new ServiceImpl();

        Service proxy = (Service) Proxy.newProxyInstance(
                Service.class.getClassLoader(),
                new Class<?>[] {Service.class},
                (proxyObject, method, values) -> {
                    System.out.println("intercept " + method.getName());
                    try {
                        return method.invoke(target, values);
                    } catch (InvocationTargetException wrapped) {
                        throw wrapped.getCause();
                    }
                }
        );

        System.out.println("-- via proxy --");
        proxy.execute("A");
        proxy.ping();

        System.out.println("-- direct --");
        target.execute("B");
        ServiceImpl.staticCheck();

        System.out.println("completed " + target.completed);
    }
}
~~~

Compile and run on JDK 17 or newer:

~~~bash
javac RuntimeProxyDemo.java
java RuntimeProxyDemo
~~~

**Exact stdout:**

~~~text
target constructor
-- via proxy --
intercept execute
target execute A
target internal finish
intercept ping
target ping
-- direct --
target execute B
target internal finish
target static
completed 2
~~~

### 6.1. Why Does Calling `execute("B")` Have No `intercept execute`?

Because the caller uses `target`, not `proxy`. This has nothing to do with complex pointcut conditions: the handler **is not on that call path**.

### 6.2. Why Does `finish()` Have No Separate Intercept Line?

`finish()` is a private method called inside the target. It is not an interface method call traversing the proxy object. The handler only observes the external `execute()` call, while internal code still runs.

### 6.3. Why Is the Business Count 2?

`completed` increments on **both** `execute` calls. Thus the program proves "no intercept log" differs from "business logic did not execute."

### 6.4. Exceptions via Reflection

`Method.invoke` can wrap exceptions thrown by the target method inside `InvocationTargetException`. The handler unwraps it and rethrows the original cause. This is a property of the reflection adapter used in the example, not a mandatory exception-handling mechanism of every weaver.

## 7. Load-Time Weaving: Intervening When a Class Is Defined

**Load-time weaving** processes class code while the JVM loads/defines the class via a suitable mechanism. A class transformer is invoked with class data before the class definition completes and can return transformed bytecode.

~~~text
Application/class loader
         |
         v
Request: define/load Class X
         |
         v
Transformer/weaver receives class bytes
         |
         +---- no change -> original class bytes
         |
         +---- transform -> validly modified class bytes
         |
         v
JVM defines/verifies/links class according to runtime rules
         |
         v
Execution of join points that were instrumented
~~~

A class **not loaded during the window when the mechanism has a chance to transform**, or excluded from scope, may not receive the advice expected by the author.

Questions to verify:

- Was the weaving mechanism activated **before or after** critical classes were defined?
- Which classes pass through which transformers?
- Which class loader defines that class?
- Does the pointcut select join points located in code that was actually transformed?
- Are there class file or access permission errors when the transformer runs?

### 7.1. Load-Time Does Not Mean "Every Method Evaluates Pointcuts on Every Call"

A weaver can decide structurally at class loading time and **inject the necessary code**. When the method runs, the transformed code performs any remaining checks, if applicable.

Conversely, a proxy may inspect names and arguments on every call. Both mechanisms result in advice running at runtime, but their analysis timing and costs differ.

### 7.2. When a Class Was Loaded Earlier

If a class was already defined by the JVM before the transformer was registered, registering the transformer **does not automatically re-weave the loaded class**. A separate retransformation/redefinition capability is needed if supported by the tool and JVM; "enabling AOP later" does not guarantee old classes will change.

## 8. What Is a Java Instrumentation Agent?

The JDK provides the `java.lang.instrument` API for Java agents to observe or transform classes at VM-permitted boundaries. Two frequently mentioned entry points:

- **`premain`**: the agent is initialized from the `-javaagent:...` option at JVM startup, before the application's main method runs under that mechanism.
- **`agentmain`**: the entry point of an agent loaded into an already-running JVM via the corresponding attach mechanism **if allowed by the environment/JVM**.

These are **instrumentation entry points**; they do not automatically provide full pointcuts/advice. To weave real AOP behavior, you must build or use a bytecode/pointcut processor with a proper model.

### 8.1. A Transformer Differs from a Complete Weaver

A `ClassFileTransformer` receives class bytecode and can return:

- A new byte array representing a valid transformed class.
- `null` to signal **no transformation** of the class.

Having the transformer invoked or printing a log **does not prove** methods have advice. If the transformer always returns `null`, it merely observes the class-loading path (in this example) without weaving method behavior.

## 9. Java 17 Example: A Java Agent Observing Class Loading Without Modifying Bytecode

This example demonstrates a genuine **runtime instrumentation** boundary using pure JDK. It **only prints the name of a loaded class**; it creates no method pointcuts and injects no before/after advice.

We need three files: `TraceAgent.java`, `RuntimeSample.java`, and `MANIFEST.MF`.

### 9.1. File `TraceAgent.java`

~~~java
import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.Instrumentation;
import java.security.ProtectionDomain;

public class TraceAgent implements ClassFileTransformer {
    public static void premain(String arguments, Instrumentation instrumentation) {
        System.out.println("[agent] ready");
        instrumentation.addTransformer(new TraceAgent());
    }

    @Override
    public byte[] transform(
            Module module,
            ClassLoader loader,
            String className,
            Class<?> classBeingRedefined,
            ProtectionDomain protectionDomain,
            byte[] classfileBuffer) {
        if ("RuntimeSample$Worker".equals(className)) {
            System.out.println("[agent] noticed RuntimeSample$Worker");
        }
        return null; // Do not transform bytecode.
    }
}
~~~

Java 17 provides a `transform` overload receiving `Module` and class metadata. `return null` here means leaving class code unchanged. The `$` symbol belongs to the binary name of nested classes, not an AOP mechanism.

### 9.2. File `RuntimeSample.java`

~~~java
public class RuntimeSample {
    static final class Worker {
        Worker() {
            System.out.println("[app] Worker constructed");
        }

        void work() {
            System.out.println("[app] hello");
        }
    }

    public static void main(String[] args) {
        System.out.println("[app] before new");
        Worker worker = new Worker();
        worker.work();
    }
}
~~~

### 9.3. File `MANIFEST.MF`

Save the **manifest as text with a trailing newline**:

~~~text
Manifest-Version: 1.0
Premain-Class: TraceAgent

~~~

A trailing blank line is a simple way to ensure the main section of the manifest terminates properly. When creating the file manually, avoid accidentally merging headers onto the same line.

### 9.4. Compiling, Packaging, and Running

Place all three files in the same directory and run:

~~~bash
javac TraceAgent.java RuntimeSample.java
jar cfm trace-agent.jar MANIFEST.MF TraceAgent.class
java -javaagent:trace-agent.jar RuntimeSample
~~~

Expected output in a standard JDK 17 environment:

~~~text
[agent] ready
[app] before new
[agent] noticed RuntimeSample$Worker
[app] Worker constructed
[app] hello
~~~

**Scope of stdout guarantee:** the example prints only `RuntimeSample$Worker`, avoiding noise from other classes. However, special JVM environments, launch tools, additional agents, or startup transformations can alter class-loading order or add separate messages. Thus this is the output of a standard run scenario, not a universal contract of every JVM.

### 9.5. Key Takeaways

- `[agent] ready` proves the agent's `premain` started.
- `[agent] noticed ...` proves the transformer was called when the target class was loaded/defined along an observed path.
- **No before/after advice was injected into `Worker.work()`.**
- `return null` proves the example **did not weave method bytecode**.

To move from here to AOP weaving, a **valid** bytecode transformation mechanism is needed to identify join points, inject corresponding code, and keep bytecode compliant with verification rules. Merely registering a transformer must not be treated as complete aspect weaving.

## 10. Differences Among `premain`, `agentmain`, and Attach Capabilities

Startup agents and agents loaded into an already-running JVM differ in **when they gain the right to intervene**.

| Aspect | Startup Agent | Agent Attached After Running |
|---|---|---|
| **Classes already loaded before agent?** | Fewer for application classes, though some system classes may still load early | Potentially very many |
| **Primary goal** | Register transformers before key classes load | Observe/transform after the JVM is already active, if supported |
| **Ability to affect loaded classes** | Not automatic just from registering a transformer | Also not automatic; requires retransform/redefine and matching conditions |
| **Deployment requirements** | Java agent JAR and startup flags | VM attach capability, permissions, operational policy, and agent |
| **Scope reliability** | Easier to control when configured pre-startup | Harder because many classes and call paths are already active |

Do not assume an application always allows **dynamic attach**. JVM versions, runtime configurations, security policies, and flags can restrict or disable this capability. In certain specialized packaging environments, attach APIs or instrumentation capabilities may not exist as in a full JDK.

From an operational perspective, an agent is code with direct power over the JVM. Load only trusted code, verify its origin/distribution, and apply proper governance policies.

## 11. Retransformation and Redefinition: Updating Loaded Classes with Limits

Two concepts frequently appear:

- **Retransformation:** asks the JVM to re-run the applicable transformer chain over already-loaded classes, if supported and the class is modifiable.
- **Redefinition:** supplies new class-file bytes for already-loaded classes, if supported by the JVM and configured for the agent.

Verify specific capabilities such as `Instrumentation.isRetransformClassesSupported()`, `Instrumentation.isRedefineClassesSupported()`, and `Instrumentation.isModifiableClass(...)` when applying real Java instrumentation.

**Not every class is modifiable.** Not every bytecode change is valid. VM support for a feature does not mean the agent declared permission to use it or that a target class satisfies the conditions.

### 11.1. Class Structural Change Limits

Under standard JVM class redefinition/retransformation in normal conditions, you cannot arbitrarily **add/remove methods**, **add/remove fields**, alter inheritance hierarchy structure, or change certain class schema characteristics. Such transformations may be rejected.

Even changing method bodies is subject to verification, linking, and JVM state constraints. Therefore, do not treat "re-weaving" as a promise to restructure live classes in any arbitrary way.

### 11.2. Active Stack Frames

An important limit: after a class is redefined, **calls already executing** can continue with the old code version per VM semantics, while subsequent entries use the new code.

That is why you cannot conclude "changing a class at 12:00 immediately subjects calls running since 11:59 to the new advice." Test long-running methods when transformation is requested.

### 11.3. Changing Bytecode Does Not Mean Changing Every Observed Point

A weaver may insert hooks at method **execution**, without inserting them at **every call site**. Retransforming the target method's class also does not automatically transform the bytecode of all callers.

Ask which site changed: method body, call site, constructor, or field access. **Weaving location** determines interception scope.

## 12. Class Loaders: Same Class Name Does Not Mean Same Class

In Java, a class's identity is not merely its binary name. The **defining class loader** also plays a critical role.

Two modules or plugin systems can load classes with identical names under different class loaders. A transformer configuration matching `com.example.Service` may encounter multiple classes without the same runtime identity.

Questions to verify:

- Which loader actually defines the target class?
- Is the transformer invoked for that loader?
- Does any loader exclude instrumentation?
- Which **version of the class** is application code calling?
- How many versions of the class are loaded in the same process?
- Does class loader isolation cause proxy/cast calls to fail?

An advice logging method name `Service.execute` is insufficient to prove it belongs to the exact module/runtime class instance the deployer cares about.

### 12.1. Bootstrap Classes and System Classes

Core JVM classes may be subject to special class loading and transformation policies. Instrumenting them requires weighing accessibility, dependency chains, and the risk of breaking mechanisms the agent itself relies upon.

A transformer logging via Java APIs on every class load can trigger additional class loading itself. If applied too broadly, there is a risk of **recursion, circular dependencies, or startup instability**.

Practical approach: keep target classes narrow and avoid intervening in core infrastructure classes without proper design and testing.

## 13. Module System and Access Permissions on Modern JVMs

Since Java 9, the **Java Platform Module System (JPMS)** governs readability and access to packages, methods, and fields across modules.

Distinguish:

- **Exports:** a module exposes a package for API usage per module rules.
- **Opens:** permits certain forms of deep reflective access to internals under module conditions.
- **Class loading:** defines which class comes from which module/loader.
- **Instrumentation:** ability to observe and transform classes per VM/agent contracts.

An agent capable of receiving bytecode **does not automatically gain unlimited reflective access** to every private member. Conversely, opening a package for reflection does not provide field-write join points unsupported by the AOP tool.

APIs/module configurations exist to adjust read/open relationships within permitted bounds, yet risks must be evaluated before broadening access.

### 13.1. Common Mistake

An advice tries to read a private field and hits an access error. The developer concludes "weaving is broken." Yet the cause may lie solely in **runtime reflection/module access** of the advice code itself; bytecode weaving may still have been applied correctly.

Determine whether the error occurs during **class transformation**, **class verification/linking**, or **advice reflective access**.

## 14. Bytecode Format, Verifier, and Version Compatibility

When weaving alters bytecode, the resulting code must satisfy JVM rules: valid class file structure, matching operand stack types, stack map frames where needed, legal access, constant pool references, and method constraints.

Symptoms you may encounter:

- `ClassFormatError`: the class file does not have an acceptable structure.
- `VerifyError`: bytecode violates verification rules.
- `UnsupportedClassVersionError`: the class file requires an incompatible JVM version.
- `NoSuchMethodError` or `IllegalAccessError`: linkage errors when executed code references mismatched members.

**Seeing these errors does not automatically mean weaving is the culprit.** Errors can stem from mismatched build/deploy artifacts, incompatible libraries, or code generated by other tools.

Good investigation method:

1. Identify the actual class file being loaded.
2. Compare artifacts **before and after** transformation if available.
3. Verify JDK, class file version, and classpath/module path.
4. Inspect the cause and stack trace/diagnostics of the transformer or verifier.
5. Build a minimal reproduction to isolate the failure.

Do not alter business logic when evidence points to a bytecode compatibility issue.

## 15. Limits on Join Point Kinds

A request to "log every operation" easily exceeds a tool's interception model.

| Operation | Interface-Method Proxy | Bytecode Weaving/Agent with Suitable Model |
|---|---|---|
| Interface method call via proxy | Can intercept | Possible if mechanism and scope support it |
| Direct call to target | Bypasses proxy handler | Possible at woven execution/call site |
| Private method inside target | No automatic separate interception | Possible if point kind and scope support it |
| Static method | Does not pass through instance interface proxy | Possible via suitable weaving mechanism |
| Constructor call/execution | Target proxy normally does not intercept | Some models have capability; check semantics |
| Direct field get/set | Not an interface method | Possible if model has field join points and weaves right code |
| Native method body | Not standard Java bytecode to inject into native body | Requires different mechanism or Java/platform boundary interception |
| Activity in another process | Outside this proxy | Not automatically inside the instrumented JVM |

The word "possible" is **not** a promise that every bytecode tool can do it. A tool must define the **join point kind**, an interceptable code location, weaving scope, and valid advice semantics.

### 15.1. Field Access via Reflection or Other Memory Mechanisms

A tool supporting field get/set on normal bytecode field access **does not automatically cover all** state mutations via reflection, method handles, native memory, or special mechanisms.

To observe all business invariant changes, policies usually belong at state-ownership boundaries rather than trusting a single group of instructions.

### 15.2. Constructors and the Initialization Process

"Having a constructor execution join point" does not mean "counting every object allocation." Different object creation paths, constructor delegation, and partially initialized object states must be considered.

Advice that leaks `this` inside a constructor, reads uninitialized state, or calls virtual methods too early can cause hard-to-diagnose bugs. Do not treat constructor advice like an ordinary method wrapper while ignoring Java initialization rules.

## 16. Dynamic Dispatch, Reflection, Method Handles, and Generated Code

Java has multiple ways to issue calls:

- Normal calls in source code.
- Calls via interface or virtual dispatch.
- Calls via `Method.invoke` (reflection).
- Calls via method handles and `invokedynamic` where applicable.
- Lambdas, dynamically generated classes, or runtime-created proxies.
- Calls to native methods via JNI or other boundaries.

Coverage depends on the **weaving point**:

- If weaving at **method execution**, the woven method body can be observed even if the caller uses reflection, provided runtime actually enters that body.
- If weaving at **static call sites**, calls issued via reflection or other generated code may not pass through call sites woven in the original source.
- If intercepting via **proxy**, only calls traversing the intermediary object are covered.
- If classes are generated/loaded after the weaver activates, verify those classes pass through the transformer and satisfy filters.

Do not treat "calling the same method name" as a guarantee of passing through the same join point kind.

## 17. Native Code and JVM Platform Limits

Bytecode weaving specializes in parts of a program expressed in corresponding bytecode. Native code lies outside the bytecode body of Java methods.

A Java call **crossing into a native boundary** can be observed by certain Java-side interception methods if supported by the model. However, a Java bytecode weaver does not automatically inject advice into every machine instruction inside a native library.

Cases requiring different solutions may include:

- Native memory operations.
- Driver or platform runtime interactions.
- OS or file-system events performed by other processes.
- Changes in external systems following a network call.
- Database operations after Java has sent a request.

**AOP inside one JVM is not a universe-wide observability system.** Advice wrapping `sendMessage()` only knows that the Java method returned per contract; it does not automatically confirm the message was processed by another process.

## 18. AOT, Native Image, and Restricted Environments

Some systems run under **ahead-of-time compilation (AOT)**, native image, or platforms with dynamic restrictions on class loading, reflection, attach, and instrumentation.

In those cases, evaluate separately:

- Does a JVM with `java.lang.instrument` exist as in standard deployments?
- Do runtime class loading/bytecode transformation mechanisms exist?
- To what extent can dynamic proxies/reflection be used?
- Which metadata remains preserved?
- Are ahead-of-time declarations or build-time configurations required?
- Does platform policy permit agent attachment?

Do not conclude "if Java 17 source compiles, every runtime allows running a Java agent that way." A standard JDK on the JVM and an AOT build can have vastly different capabilities.

## 19. Attach Restrictions and Operational Security

Intervening in a running JVM is a sensitive capability. A sufficiently privileged agent can observe or alter deep application behavior.

Operational questions:

- Who is permitted to launch the JVM with `-javaagent`?
- Who is permitted to attach an agent at runtime?
- Where is the agent JAR obtained, and how is it verified and updated?
- Does production disable dynamic attach or restrict this API?
- Is there an audit policy for instrumentation changes?
- Can it be rolled back without losing state or causing disruption?
- Are the agent's overhead and security impact measured?

**Never use an agent to bypass access controls.** Follow environmental policies and treat agents as high-trust code components.

### 19.1. Instrumentation Rights Are Not Rights to Read All Data

An agent may receive bytecode at an appropriate stage, yet that does not mean it can directly read all business data or private members via Java reflection without corresponding module/access rules.

Permitted bytecode transformation also does not mean a pointcut is allowed to **alter arguments or short-circuit** every join point kind. These are distinct privilege levels.

## 20. Transformer Ordering and Interactions Across Multiple Tools

A JVM can have multiple agents/transformers participating simultaneously. Final code can be affected by **transformation application order**, retransformation support, and change compatibility.

Risks:

- Two transformers both rely on original bytecode structure, yet the later transformer sees transformed code.
- One tool injects a helper call that another class loader cannot find.
- One transformer renames/alters method state, breaking another tool's recognition.
- Newly produced code no longer satisfies stack map frames/verification.
- During retransformation, rules may differ from first load.
- Two aspects intercept the same join point without properly understood advice ordering.

If a bug appears only when running multiple tools **together**, isolate tools individually and verify interactions. Do not blindly edit pointcuts when the real cause is bytecode already altered by another tool.

## 21. Class Initialization and Startup Ordering

Certain code runs very early in the JVM lifecycle: static initializers, class loader code, agent code, and essential logging or configuration components.

If advice or a transformer **uses the very classes currently being defined**, circular dependencies can arise:

~~~text
Transformer is loading helper A
        |
        v
Helper A depends on class B
        |
        v
Transformer intercepts class B next
        |
        v
B tries to use A before A finishes initializing
~~~

Not every class loaded by an agent hits this error; the diagram illustrates a risk scenario. Still, this is why transformer/agent bootstrap code should be kept **simple, filtered, with minimal dependencies**, avoiding complex logging on every class load.

### 21.1. Conditions for Breakpoints/Debugging

When instrumentation runs during class loading, errors can arise before the application logger is configured. Prepare diagnostic channels and ways to narrow target class scope.

Do not judge the entire outcome solely by a missing log line at a very early stage.

## 22. JIT and Changing Code After JVM Optimization

The JVM can optimize bytecode via Just-In-Time compilation while running. That does not turn bytecode weaving into "only woven while the interpreter runs."

If a class is successfully redefined/retransformed per VM contract, the JVM must manage correctness of running code and optimized versions per its own mechanisms. However:

- **There is no guarantee active frames immediately switch to the new version**.
- Overhead can increase from deoptimizing/recompiling optimizations.
- Do not make promises about throughput or latency without measuring.
- Profiler analysis must separate advice, dispatch, instrumentation, and business costs.

**The ability to hot-swap some code** is not a zero-disruption deployment mechanism for all changes, and certainly not a license to mutate any class schema.

## 23. Runtime AOP and Business Correctness

An aspect can execute in critical control paths, not just print logs. If an around advice decides whether to call the continuation, risks include:

- **Skipping the original body:** not calling `proceed` prevents business logic from running.
- **Calling multiple times:** uncontrolled retries cause duplicate operations.
- **Altering return values:** callers receive results violating contracts.
- **Masking original exceptions:** logger/cleanup code throws another error inside `finally`.
- **Invalid argument modifications:** breaks validation or invariants.
- **Multi-aspect interaction:** advice ordering alters the observed set of operations.

Timing advice usually wants to **leave business behavior unchanged**. Test this: same inputs, same results/exceptions, same execution count of the original body, aside from permitted overhead.

### 23.1. Calling `proceed` Once Does Not Guarantee Original Runs Once

In a chain of multiple around advice, `proceed` may pass control to the next advice rather than directly to the original body. An inner advice can short-circuit or, if permitted by the tool, invoke the continuation multiple times.

Do not infer business side-effect counts from the log count of an outer advice.

## 24. Concurrency, Context, and Private Data

An aspect can be triggered concurrently across multiple threads. If observed state is stored in a shared static variable, data from different calls can overwrite one another.

Key principles:

- Keep start timestamps, retry counts, and related context within **invocation scope**.
- When using thread-scoped context, save and restore properly for nested calls.
- Do not assume `ThreadLocal` propagates to async tasks or other threads.
- Do not pass raw join point objects and mutable argument arrays to async queues unless permitted by contract.
- Log minimal data; mask tokens, account IDs, and sensitive fields.
- Do not call `toString()` automatically on every argument.

Deep interception increases observability, but also expands **the data surface instrumentation touches**. Being able to access data is not a reason to record everything.

## 25. Performance: Overhead Is Not Only in the Handler

Depending on the mechanism, overhead can stem from:

1. Dispatch via proxy/interceptor.
2. Dynamic pointcut evaluation on each call.
3. Allocating objects/records holding join point context.
4. Boxing/unboxing, reflection, or argument conversion.
5. Logging, serialization, and remote event emission.
6. Injecting hooks into high-frequency methods.
7. Class loading and transformer costs.
8. Retransformation, verification, and disrupted JIT optimizations.
9. Synchronization/locks inside advice or global metrics.
10. Recursion loops or retries causing redundant executions.

An example:

~~~text
method A called 5 times/sec -> instrumentation may be acceptable
method B called 2 million times/sec -> same advice may be a hot-path bottleneck
~~~

These numbers **only illustrate frequency**, not measured benchmarks. Actual cost depends on workload/JVM/bytecode and observability policies.

### 25.1. Select Points Worth Observing, Not Every Possible Point

Pointcuts covering "every method" raise overhead, logging loops, and data overload risks. Prefer meaningful boundaries: key APIs, service operations, or a small verified set.

If a tool supports static matching, pruning impossible points early reduces dynamic checks. Actual optimization still depends on the engine.

## 26. Common Deployment Mistakes

### 26.1. "Enabling an agent intercepts every method"

**Wrong:** the transformer might only observe class loading, or transformation scope might cover only selected classes.

**Right:** verify which classes/points are actually transformed and run tests proving advice executes.

### 26.2. "Already-loaded classes re-weave automatically after enabling a transformer"

**Wrong:** registering a transformer after class loading does not alter already-defined classes.

**Right:** only retransform/redefine if supported by VM/tool/class, and verify the limits.

### 26.3. "Reading Method/Field via reflection means intercepting every access"

**Wrong:** metadata access and join point interception are two different capabilities.

**Right:** verify point kinds and weaving paths.

### 26.4. "Just add a wildcard to the pointcut to intercept constructors/fields"

**Wrong:** pointcuts only select within the existing join point model.

**Right:** new point kinds require supporting mechanisms.

### 26.5. "Once a proxy is created, every caller goes through it"

**Wrong:** callers can hold the target and call directly.

**Right:** ensure intended entry points use the right boundary.

### 26.6. "Static/final/private can never be intercepted by any AOP"

**Wrong:** those are limits tied to proxy/subclass types and weaving models.

**Right:** state concrete constraints rather than universal negations.

### 26.7. "Startup errors are always runtime logic bugs"

**Wrong:** load-time transformers or the JVM verifier can flag errors at startup.

**Right:** distinguish cause, detection phase, class loader, bytecode, and advice code.

### 26.8. "Advice logging RETURNED means business succeeded"

**Wrong:** the method might return a rejection status or an incomplete future.

**Right:** distinguish normal return from business outcome/async completion.

### 26.9. "Runtime instrumentation needs no production-like testing"

**Wrong:** class loaders, modules, JVM, and deployment profiles can differ from dev machines.

**Right:** test with the same JDK, launch options, classpath/module layout, and representative load.

### 26.10. "No exception means no weaving problem"

**Wrong:** a non-matching pointcut or out-of-scope class can let calls run normally without advice.

**Right:** test coverage with positive and negative cases.

## 27. Layered Diagnostic Procedure for Runtime Interception

When an operation is not observed, proceed in order:

1. **Identify behavior:** do you need method call, method execution, constructor, field access, exception handler, or an out-of-JVM event?
2. **Check model:** does the tool support that join point kind?
3. **Identify technique:** proxy, load-time transform, class redefinition, or another technique?
4. **Confirm class and loader:** exact name, where the class was loaded from, and by which loader?
5. **Check activation timing:** was the agent/transformer active before the class was defined?
6. **Check woven points:** is there actual bytecode/hook at the target method or call site?
7. **Check pointcut:** syntax, signatures, overloads, annotations, dynamic conditions, and exclusions.
8. **Check runtime path:** do calls go through proxy or target; do callers hit the point?
9. **Check advice:** did it run while logs were filtered or the logger itself failed?
10. **Check multiple aspects:** ordering, short-circuiting, recursion, and `proceed` counts.
11. **Check environment:** JPMS, permissions, class file version, agent attach, JDK/JVM.
12. **Minimal reproduction:** one class, one advice, one positive case, one negative case.

Do not simultaneously change pointcuts, class loading config, and advice logic; if multiple things change at once, root cause is hard to isolate.

## 28. Platform Limit Test Matrix

A test suite should define **committed scope** upfront rather than checking just whether one log line appears.

| Test Case | Verification Question |
|---|---|
| Call interface method **via proxy** | Does handler run and forward results properly? |
| Call **target** directly | Does it bypass as designed for proxies? |
| Self-invocation | Is it within the interception boundary or not? |
| Static/private/final method | Do the tool and technique in use support it? |
| Constructor and field access | Do those join point kinds exist in the model? |
| Class loaded **before agent** | Can it be validly retransformed or does it remain unchanged? |
| Class loaded **after agent** | Does transformer receive and process the class properly? |
| Two class loaders with same name | Is class/loader identity targeted accurately? |
| Java module restricting reflective access | Does advice handle missing permissions/access? |
| Runtime on different JDK version | Are class files and agent compatible? |
| Method returns/throws | Does advice preserve return values and errors per contract? |
| Method running during redefinition | Are new/old entries understood properly? |
| Asynchronous operations | Measuring method completion or actual task completion? |
| Agent disabled or unsupported | Does the application react per policy? |

A "not interceptable" outcome can be completely valid if it is a **documented limitation**. It is only a bug when the system requires/claims that boundary is covered yet lacks real evidence.

## 29. Deployment Lifecycle and Safe Observability

Three questions must be answered before putting runtime instrumentation into critical environments.

**Startup and scope:** when must the agent activate, which classes need transformation, and which modules/loaders are involved? If intervention before application classes load is required, proper startup planning is usually needed.

**Changes and rollback:** if a class is instrumented and needs changing/reverting, can it be retransformed/redefined within VM-supported limits? Active frames, class schemas, and multi-transformer chains can affect change correctness.

**Failures in the observability system itself:** if the agent, advice, or sink fails, should the application continue? For best-effort telemetry, business impact should usually be minimized; for mandatory controls, a carefully designed fail-open/fail-closed contract is needed.

A useful observation mechanism does not merely boast many join points; it must **explain when it does not observe, preserve original behavior, and operate safely**.

## 30. Self-Check Exercises

### Exercise 1 — Does Runtime AOP Always Mean Modifying Bytecode?

A team uses Java Dynamic Proxy to intercept calls through an interface. They claim "all runtime AOP transforms target bytecode."

**Answer:** false. A proxy/interceptor can sit in front of the target without modifying target bytecode. A bytecode weaver intervenes differently.

### Exercise 2 — Class Loaded Before Agent Starts

A transformer is registered after class `Ledger` was already defined. Can we conclude `Ledger`'s methods have been re-woven?

**Answer:** no. A retransformation/redefinition mechanism is required if supported and the class is modifiable. Registering a transformer alone does not alter old classes.

### Exercise 3 — Java Agent Prints Class Name

An agent prints "saw class X" and then returns `null` in `transform`. Has it woven before advice into every method of X?

**Answer:** no. `null` means the agent supplied no replacement bytecode; printing the class name only proves it observed the class-loading event.

### Exercise 4 — Proxy and Self-Invocation

`proxy.process()` logs interception, while `this.verify()` called from inside the target has no separate intercept. Is this a JVM bug?

**Answer:** no. That is an internal call path not traversing the proxy. An execution-weaving mechanism can have different coverage.

### Exercise 5 — Final Class

A subclass-proxy mechanism cannot extend a `final` class. Can we infer that all bytecode weaving is helpless?

**Answer:** no. Constraints of subclass proxies differ from bytecode transformation capabilities at points supported by the model.

### Exercise 6 — Module Access

Advice uses reflection to read a private field in another module and hits an access error. Can we conclude the pointcut is wrong?

**Answer:** no. The issue may belong to runtime reflective access/JPMS permissions rather than the pointcut expression.

### Exercise 7 — Constructor

A mechanism only intercepts interface methods via proxy. Can it automatically record every `new ServiceImpl()`?

**Answer:** no. Target constructor execution is not an interface method call through a proxy.

### Exercise 8 — Changing Bytecode While a Method Is Running

After a successful class redefinition, is every stack frame of an already-running method guaranteed to immediately use the new body?

**Answer:** no. VM semantics can keep the old version for active frames; subsequent invocations can use the new definition.

### Exercise 9 — Cross-Process Observability

Advice around `sendMessage()` runs after the method returns. Does that prove the receiver has finished processing the message?

**Answer:** no. A Java call returning and work completing in an external process are two separate events.

### Exercise 10 — Missing Advice Without Errors

An application runs `submit()` correctly yet emits no aspect events. Name at least four distinct causes.

**Suggested answer:** pointcut does not match; class is outside weaving scope; class was loaded before the transformer became active; caller invokes target directly; join point kind unsupported; advice runs while logger/sink filters it out; an outer advice short-circuits; test case never reaches the join point.

### Exercise 11 — Why Can Startup Instrumentation Be Harder Than Runtime Method Calls?

**Answer:** the transformer processes classes currently being defined; it may run before logging is configured, trigger loading of dependent classes, and run into class loader/module/bytecode version issues. Narrow filters and simple bootstrap code are required.

### Exercise 12 — Retry via Multiple `proceed` Calls

An around advice calls `proceed` twice "to be safer." If each run deducts money and sends a network request, what is the risk?

**Answer:** side effects may repeat; idempotency, transactions, transient errors, retry limits, and verifying the tool allows multiple `proceed` calls must be controlled. This is a business/architectural decision, not merely advice syntax.

## 31. Checklist Before Claiming "Runtime Interception Covers the System"

1. Have I named the mechanism accurately: **proxy, LTW, class instrumentation, retransform/redefine**, or another form?
2. Do I know **which points** the tool treats as valid join points?
3. Does the pointcut define exact scope, includes/excludes, and dynamic conditions?
4. With proxies, do all critical callers use the proxy object?
5. With LTW, is the transformer activated before target classes load?
6. With already-loaded classes, do the VM/agent/classes meet retransform/redefine conditions?
7. Have class loaders, modules, package access, and classpath been verified?
8. Have I distinguished method call, method execution, constructor, and field access?
9. Do I have tests for self-invocation, direct calls, and non-woven paths?
10. Do I have evidence that code **was actually transformed**, if claiming bytecode weaving?
11. Do I have tests verifying preservation of return values, exceptions, and business execution counts?
12. Do AOT/native/attach-restricted environments affect deployability?
13. Are sensitive data, CPU, allocations, logging, and reentrancy controlled?
14. Are rollback, toggle, and agent-failure handling procedures in place?
15. Have I explicitly documented **what is not covered** so others do not place mandatory policies on an unproven boundary?

## 32. Summary

**Runtime interception** is a family of techniques, not a promise that every Java statement becomes a join point. Proxies observe calls through intermediary objects; load-time weaving has an opportunity to transform code when classes are defined; Java instrumentation can observe class loading and, within JVM limits, transform or request retransformation of eligible classes.

**Platform limits** stem from the join point model, class loaders, class definition timing, bytecode/verifier constraints, modules/access permissions, attach capabilities, mutability of loaded classes, native/AOT runtimes, and the application's actual execution paths.

Proper evaluation relies not on the word "runtime" or a single log line, but on four questions: **(1) does the model support the target point kind? (2) does the pointcut select that point? (3) did code/call paths actually traverse the interception mechanism? (4) does the advice preserve business contracts and operate reliably on the target platform?**

A trustworthy AOP design declares both its **capabilities** and its **limits**, backed by reproducible positive/negative tests in the same deployment environment.
