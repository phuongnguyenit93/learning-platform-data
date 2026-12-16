# Byte Buddy, Instrumentation, and the Role of the Java Agent

In Java unit tests, a statement like `Mockito.mock(PaymentGateway.class)` looks very simple: we get a replacement object to configure outcomes with `when(...).thenReturn(...)` and verify interactions with `verify(...)`. Behind that API, the JVM has to create or adapt an object type so method calls can be controlled by Mockito. **Byte Buddy** is the bytecode generation and transformation library Mockito uses to do this low-level work. A **Java agent** and the **`java.lang.instrument`** API provide the ability to participate in class loading or class redefinition inside the JVM, which is especially useful for *inline mocking*.

This lesson belongs to the **Tools and Environment** chapter of the mocking module: the goal is to understand the relationship between Mockito, Byte Buddy, instrumentation, and JVM agents; recognize when an agent needs to be configured for tests; and distinguish technical limits from sustainable unit test design. Examples use Java 17+ and Mockito 5, with specific notes for JDK 21 and above.

## 1. The big picture: who does what?

~~~mermaid
flowchart TD
    T["JUnit Jupiter<br/>Run tests, assertions"] --> M["Mockito<br/>mock / stub / verify"]
    M --> K["Mock maker<br/>choose mock creation mechanism"]
    K --> B["Byte Buddy<br/>generate / transform bytecode"]
    B --> S["Create new class<br/>subclass-based"]
    B --> I["Instrumentation<br/>inline / class transformation"]
    I --> A["Java agent<br/>provides Instrumentation"]
    A --> J["JVM<br/>class loading / redefine / retransform"]
~~~

- **JUnit Jupiter** manages the test lifecycle, `@Test`, and assertions. JUnit does not create Mockito mocks itself.
- **Mockito** provides a test-intent-oriented API: creating doubles, stubbing outputs, matchers, `verify`, and `ArgumentCaptor`.
- **Mock maker** is the component behind Mockito that decides how mocks are created. Different mechanisms have different support scopes.
- **Byte Buddy** generates or alters JVM class bytecode. It knows nothing about business test scenarios.
- **`java.lang.instrument.Instrumentation`** is the interface the JVM hands to an agent to register a `ClassFileTransformer`, redefine, or retransform classes when the JVM supports it.
- **Java agent** is code running inside the same JVM process as the program or tests. It is a way to gain access to `Instrumentation` and install class transformers.

**Key takeaway:** Mockito is a high-level testing API; Byte Buddy and instrumentation are low-level mechanisms. Writing ordinary unit tests does not mean you have to write a Java agent yourself.

## 2. Bytecode, class loaders, and dynamic class generation

Java source code compiles to bytecode inside `.class` files. The JVM loads classes via class loaders, verifies them, and executes the bytecode. Byte Buddy lets you produce new bytecode at runtime without assembling individual opcodes by hand.

Three operations are commonly referenced:

| Operation | Meaning | Things to watch out for |
| --- | --- | --- |
| **Subclassing** | Creates a new subclass extending a class or implementing an interface. | Can override eligible methods; cannot extend `final` classes or override `final` methods. |
| **Redefinition** | Supplies new bytecode definitions replacing an existing class. | When modifying **already-loaded** classes, the JVM normally restricts structural changes like adding/removing fields or methods. |
| **Rebasing** | Transforms a class while preserving access to some original method implementations. | Do not assume rebasing can be applied arbitrarily to already-loaded classes due to JVM HotSwap constraints. |

For instance, Byte Buddy can generate a subclass for an ordinary Java class **without an agent**:

~~~java
// Greeting.java
public class Greeting {
    public String message() {
        return "Hello from original class";
    }
}
~~~

~~~java
// ByteBuddyDemo.java
import net.bytebuddy.ByteBuddy;
import net.bytebuddy.implementation.FixedValue;

import static net.bytebuddy.matcher.ElementMatchers.named;

public class ByteBuddyDemo {
    public static void main(String[] args) throws Exception {
        Class<? extends Greeting> generated = new ByteBuddy()
            .subclass(Greeting.class)
            .method(named("message"))
            .intercept(FixedValue.value("Hello from dynamically generated class"))
            .make()
            .load(Greeting.class.getClassLoader())
            .getLoaded();

        Greeting greeting = generated.getDeclaredConstructor().newInstance();

        System.out.println(greeting.message());
        // Hello from dynamically generated class
        System.out.println(new Greeting().message());
        // Hello from original class
    }
}
~~~

To run this standalone example, you need the `net.bytebuddy:byte-buddy` dependency at a version compatible with your project's JDK. The `Greeting` class must be subclassable and `message()` must be overridable. `.make()` generates bytecode; `.load(...)` loads the new type into the JVM through a class loader; `getLoaded()` retrieves the `Class` object. The original class remains intact, so `new Greeting()` does not become a mock object.

This is an example of **code generation**, not instrumentation of an already-loaded class. For `final` classes, pure subclassing cannot intercept method calls—this is why inline mocking and instrumentation matter.

## 3. What is instrumentation?

Java provides the standard `java.lang.instrument` package for tools that inspect or transform class definitions. An agent receives an `Instrumentation` instance from the JVM and can then do things such as:

1. Register a `ClassFileTransformer` via `addTransformer(...)` to intercept bytecode at class-load time.
2. Request `retransformClasses(...)` to re-transform already-loaded classes, if supported by the JVM and agent configuration.
3. Request `redefineClasses(...)` to replace bytecode of already-loaded classes, when permitted by the JVM.
4. Query environment capabilities using `isRetransformClassesSupported()`, `isRedefineClassesSupported()`, and `isModifiableClass(...)`.

~~~mermaid
sequenceDiagram
    participant VM as JVM
    participant AG as Java agent
    participant TR as ClassFileTransformer
    participant CL as Class loader
    VM->>AG: premain(..., Instrumentation)
    AG->>VM: addTransformer(...)
    CL->>VM: Request to load class
    VM->>TR: transform(bytecode)
    TR-->>VM: new bytecode or null
    VM-->>CL: Class is defined
~~~

If the transformer returns `null`, the JVM uses the unmodified bytecode from that transformer; if it returns a new byte array, the JVM runs its verification and class-loading steps according to its rules.

A **class being loaded** and an **already-loaded class** are not the same. A transformer registered right now typically affects future class loads. Modifying already-loaded classes can require retransformation/redefinition strategies, appropriate permissions, and JVM support. Certain structural changes (such as adding new fields to a live class) are disallowed by standard HotSwap. Never assume instrumentation can make arbitrary bytecode edits on every JVM.

## 4. Java agents: `premain`, `agentmain`, and manifests

A Java agent is typically packaged as a JAR whose manifest declares its entry points. There are two important startup paths:

| Startup path | Entry point | Timing | Relevance to tests |
| --- | --- | --- | --- |
| **Startup agent** via `-javaagent:path/to/agent.jar` | `premain(String, Instrumentation)` | Called by the JVM before application `main`. | Transparent startup mode; well-suited for configuring an agent on the test JVM. |
| **Dynamic attach** into a running JVM | `agentmain(String, Instrumentation)` | After the process has started, if attach is supported and permitted. | Convenient for tools, but depends on JVM policies, permissions, and version. |

Minimal agent example that only **reads** instrumentation capabilities without altering bytecode:

~~~java
// src/demo/ProbeAgent.java
package demo;

import java.lang.instrument.Instrumentation;

public final class ProbeAgent {
    private ProbeAgent() {}

    public static void premain(String agentArgs, Instrumentation inst) {
        inspect("premain", inst);
    }

    public static void agentmain(String agentArgs, Instrumentation inst) {
        inspect("agentmain", inst);
    }

    private static void inspect(String entryPoint, Instrumentation inst) {
        System.out.println("Agent entry: " + entryPoint);
        System.out.println("Can redefine: "
            + inst.isRedefineClassesSupported());
        System.out.println("Can retransform: "
            + inst.isRetransformClassesSupported());
    }
}
~~~

~~~java
// src/demo/Main.java
package demo;

public class Main {
    public static void main(String[] args) {
        System.out.println("Application main");
    }
}
~~~

Agent JAR manifest, for example `agent-manifest.mf` (keep a trailing newline at the end of the file):

~~~text
Manifest-Version: 1.0
Premain-Class: demo.ProbeAgent
Agent-Class: demo.ProbeAgent
~~~

You can build and run the demo from the folder containing `src/demo`:

~~~bash
javac -d out src/demo/ProbeAgent.java src/demo/Main.java
jar cfm probe-agent.jar agent-manifest.mf -C out .
java -javaagent:probe-agent.jar -cp out demo.Main
~~~

Expected output: info from `premain` prints before `Application main`; the `redefine/retransform` support booleans depend on the JVM. Both entries in the manifest are shown to **illustrate** both paths. The command above only uses `premain`; declaring `Agent-Class` does not automatically trigger dynamic attach or execute `agentmain`.

For an agent to actually support retransformation/redefinition, the corresponding capabilities must be declared in the manifest (e.g., `Can-Retransform-Classes` or `Can-Redefine-Classes`) and supported by the JVM. Do not enable those attributes if the agent does not use them.

### How does an agent transform bytecode when using Byte Buddy?

Instead of implementing `ClassFileTransformer` and manipulating raw bytecode manually, Byte Buddy offers `AgentBuilder`. The snippet below is an **illustrative excerpt** placed inside `premain` of an agent that depends on Byte Buddy:

~~~java
import net.bytebuddy.agent.builder.AgentBuilder;
import net.bytebuddy.implementation.FixedValue;

import static net.bytebuddy.matcher.ElementMatchers.named;

// Assumes a class demo.StatusService with String status()
new AgentBuilder.Default()
    .type(named("demo.StatusService"))
    .transform((builder, type, classLoader, module, protectionDomain) ->
        builder.method(named("status"))
               .intercept(FixedValue.value("testing"))
    )
    .installOn(inst);
~~~

This agent targets the class named `demo.StatusService` and transforms its matching `status()` method when the class is loaded. This is **not** a Mockito API; in real applications you must scope matchers carefully and handle method types, class loaders, compatibility, and agent ordering. This default `AgentBuilder` setup targets classes loaded after the transformer is installed; affecting already-loaded classes requires a specific strategy.

## 5. Where does Mockito use Byte Buddy and an agent?

Suppose there is a `final` collaborator:

~~~java
final class PricingGateway {
    String requestPrice(String sku) {
        throw new IllegalStateException(
            "Do not call the real system in unit tests"
        );
    }
}
~~~

A unit test using Mockito looks like:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class PricingServiceTest {
    @Test
    void stubsCallOnFinalClass() {
        PricingGateway gateway = mock(PricingGateway.class);
        when(gateway.requestPrice("SKU-7")).thenReturn("125000");

        assertEquals("125000", gateway.requestPrice("SKU-7"));
    }
}
~~~

With **Mockito 5 and its default inline mock maker**, this example can mock the `final` class in supported JVM environments. That differs from pure subclassing: Mockito can use instrumentation to handle classes that cannot be normally inherited. When using `when` solely to supply a return value, the mock acts as a **stub**; `verify` is only needed if the test genuinely must prove an interaction occurred.

Do not equate **Byte Buddy = Mockito**:

- Byte Buddy does not decide which call should return `"125000"`. Mockito manages stubbing, matchers, call history, and verification.
- Mockito usually uses Byte Buddy underneath, yet does not ask test authors to call `AgentBuilder` or edit bytecode directly.
- `mockito-core` and `byte-buddy-agent` are artifacts with distinct roles. Not every mock creation requires users to configure a dedicated Java agent.
- Capabilities such as static, constructor, or `final` class mocking require compatible mechanisms; actual support also depends on Mockito version, mock maker, JDK, and deployment runtime (for example, Android differs from a standard JVM).

When a program has good testability design, a small interface injected via constructor remains a clearer boundary than mocking every constructor or static method. Just because inline mocking is technically feasible does not make it the first choice for every test.

## 6. Why might JDK 21 and later warn about dynamic agents?

Starting with JDK 21, **JEP 451** emits a warning when an agent is **dynamically loaded** into a running JVM. The intent is to prepare for stricter JVM integrity policies. A Mockito version using the inline mock maker may need instrumentation and attempt to attach an agent during test execution; depending on configuration, this can trigger a warning or fail if the JVM disallows attaching.

Typical messages look like:

~~~text
WARNING: A Java agent has been loaded dynamically (...)
WARNING: Dynamic loading of agents will be disallowed by default in a future release
~~~

Distinguish accurately:

- **`-javaagent:...`:** lets the JVM start up with the agent right from launch. This is the proactive configuration documented by Mockito for test JVMs requiring inline instrumentation.
- **`-XX:+EnableDynamicAgentLoading`:** depending on the JVM, explicitly permits/acknowledges *dynamic agent loading* and may silence the related warning. This flag **does not replace** a startup agent path and does not solve every compatibility issue.
- **`-XX:-EnableDynamicAgentLoading`:** used to test environments where dynamic attach is disallowed (if the JVM supports this option).
- **`-Djdk.instrument.traceUsage`:** can help pinpoint where `Instrumentation` APIs are called during configuration investigations; it is not a way to create mocks.
- **A warning is not a failure:** if tests still pass, handle the configuration deliberately; if Mockito throws a mock maker or agent attach initialization error, inspect the specific root cause first.

JEP 451 does not state that all `-javaagent` usage is forbidden. The warning targets **dynamic loading**; startup agents are a separate case. Exact timelines and defaults can vary across JDK releases and vendors, so check your runtime's documentation.

### Example configuring Mockito as a startup agent in Gradle

When required by the JDK or CI policy, you can pass the **`mockito-core` JAR** as `-javaagent` to the **test JVM**. The Gradle Kotlin DSL example below illustrates the principle; replace the illustrative versions with versions managed by your project:

~~~kotlin
// build.gradle.kts
plugins {
    java
}

repositories {
    mavenCentral()
}

val mockitoVersion = "5.18.0" // Example, not necessarily the latest
val mockitoAgent = configurations.create("mockitoAgent")

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.12.2")
    testImplementation(
        "org.mockito:mockito-junit-jupiter:" + mockitoVersion
    )
    add(
        mockitoAgent.name,
        "org.mockito:mockito-core:" + mockitoVersion
    ) {
        isTransitive = false
    }
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
    jvmArgs("-javaagent:" + mockitoAgent.singleFile.absolutePath)
}
~~~

In projects using the Gradle Configuration Cache, passing paths via `CommandLineArgumentProvider` is usually better for tracking inputs and task reusability. The snippet above is simplified to highlight the **JAR provided to the test-executing JVM**; add it only when the environment requires it, and avoid accidentally applying the agent to the Gradle daemon process rather than the test worker.

With Maven, the same principle is configuring `-javaagent:/path/to/mockito-core.jar` in the `argLine` of Maven Surefire/Failsafe, ensuring you do not overwrite other JVM arguments such as a JaCoCo coverage agent. Do not hardcode a fixed local Maven cache path across machines.

## 7. Instrumentation and unit test quality are two separate issues

You can use Byte Buddy or the inline mock maker to control hard-to-replace constructs. However, if a service can only be tested by mocking static calls, internal constructors, and `final` classes across multiple layers, that can signal dependencies are being created in hard-to-isolate places.

Less flexible example:

~~~java
class OrderService {
    boolean submit(Order order) {
        PaymentApiClient client = new PaymentApiClient();
        return client.charge(order.amount());
    }
}
~~~

More testable example:

~~~java
interface PaymentPort {
    boolean charge(long amount);
}

class OrderService {
    private final PaymentPort payment;

    OrderService(PaymentPort payment) {
        this.payment = payment;
    }

    boolean submit(Order order) {
        return payment.charge(order.amount());
    }
}
~~~

With clear boundaries, Mockito only needs `mock(PaymentPort.class)`, a stub for the needed response, and an output assertion. The test avoids depending on how the service creates its HTTP client. Verifications like HTTP headers, timeouts, and response parsing belong in dedicated tests for the real adapter.

| Goal | Typical suitable approach | Need a dedicated agent in tests? |
| --- | --- | --- |
| Mock an interface to unit test a service | Mockito or a hand-written stub | Usually no manual agent setup needed; depends on mock maker/JDK. |
| Mock a `final` class with Mockito 5 | Inline mock maker | May need appropriate instrumentation/agent. |
| Dynamically subclass a non-`final` class with Byte Buddy | `new ByteBuddy().subclass(...)` | No Java agent needed just to generate a new class. |
| Intercept bytecode at class-load time across the JVM | `ClassFileTransformer` / Byte Buddy `AgentBuilder` | Needs an agent or `Instrumentation` source. |
| Transform an already-loaded class | Retransformation/redefinition | Needs `Instrumentation` and JVM support; constrained by HotSwap. |
| Verify real SQL or HTTP behavior | Integration test with database/test server | Java agent mocking does not replace integration testing. |

## 8. Common errors and diagnostic direction

| Symptom | What to examine | How to handle |
| --- | --- | --- |
| `MockitoInitializationException` or inline mock maker init failure | JVM disallows instrumentation, agent attach blocked, incompatible mock maker | Read the `Caused by` chain in the stack trace; check JDK, Mockito, Byte Buddy, and test JVM settings. |
| Warning `A Java agent has been loaded dynamically` | Agent was loaded after JVM startup | Prefer configuring startup `-javaagent` per Mockito/JDK version docs if needed. |
| `Could not modify all classes` when mocking final/static | Unmodifiable class or bytecode/JVM limit | Check class type, mock maker limits, and isolating behind an interface. |
| `UnsupportedOperationException` on retransformation | JVM or agent did not declare/support the capability | Check `isRetransformClassesSupported()` and agent manifest. |
| `VerifyError` or `LinkageError` after transformation | Invalid bytecode, class loader conflict, or incompatible transform | Narrow matchers, inspect transformer chain, class loaders, and Byte Buddy/JVM logs. |
| Tests fail after changing JVM settings though business code is unchanged | Mock maker depends on instrumentation and runtime policy | Pin/align compatible dependencies; record test JDK; verify startup agent when needed. |
| Tests break after refactoring despite correct outcomes | Mockito is calling `verify` on too many internal interactions | Verify only contract-level effects; use assertions for public results. |

When facing a mock maker error, do not rush to add `-XX:+EnableDynamicAgentLoading` everywhere. First identify **which JVM runs the tests**, where the agent starts, whether a warning or an exception occurred, and whether the version matrix is supported. A config tweak may mask a local error without addressing why the code needs instrumentation.

## 9. Self-check exercises

**Scenario A.** You need to stub an `InventoryGateway` interface in a unit test for `OrderService`. Do you have to write your own Java agent?

**Scenario B.** You run `new ByteBuddy().subclass(FinalGateway.class)` and hit an error. Why is that approach unsuitable? If you use Mockito instead, what technical condition may arise?

**Scenario C.** On JDK 21+, tests emit a dynamic agent warning yet still pass. Distinguish `-javaagent` from `-XX:+EnableDynamicAgentLoading` and explain why the configuration must attach to the test-executing JVM.

**Scenario D.** A class has already been loaded by the JVM. You install an `AgentBuilder` targeting only new loads and expect that class to change immediately. Which assumption is incorrect?

**Suggested answers:**

1. No. Mockito or a hand-written Java stub can replace an interface. Agent mechanics are an implementation/environment detail, not a requirement to build custom agents for every unit test.
2. A `final` class cannot be extended. Mockito 5 provides the inline mock maker for many `final` cases, but requires supported instrumentation; the project may need startup Java agent configuration.
3. `-javaagent` installs the agent right at JVM startup; `EnableDynamicAgentLoading` controls dynamic loading permission. Gradle/Maven may run multiple JVM processes, so flags given to the build tool do not automatically apply to the test worker.
4. A new transformer does not retroactively modify already-loaded classes. You need a retransformation/redefinition strategy where supported, obeying JVM restrictions and declared agent capabilities.

## 10. Authoritative references

- [Byte Buddy — introduction and guide to generating/transforming classes](https://bytebuddy.net/)
- [Byte Buddy tutorial — agents, redefinition, rebasing, and HotSwap limits](https://bytebuddy.net/partial/tutorial.partial.html)
- [Java SE 26 API — `java.lang.instrument`](https://docs.oracle.com/en/java/javase/26/docs/api/java.instrument/java/lang/instrument/package-summary.html)
- [Mockito API — inline mock maker and agent setup for Java 21+](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/Mockito.html)
- [OpenJDK JEP 451 — Prepare to Disallow the Dynamic Loading of Agents](https://openjdk.org/jeps/451)

**Conclusion:** Byte Buddy creates and transforms classes; Java agents and `Instrumentation` enable intervening in JVM class loading or bytecode redefinition; Mockito packages those mechanisms into an easy-to-use testing API. Understanding this technical layer helps diagnose mock maker and JDK failures while keeping unit tests focused on business behavior: **stub to control scenarios, verify selectively, and favor clear dependency boundaries so tests stay resilient during refactoring.**
