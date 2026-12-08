# Deploying Load-Time Weaving in Multi-ClassLoader Environments

## 1. Objectives and Context

In **Aspect-Oriented Programming (AOP)**, *weaving* is the process of inserting aspect logic into matching **join points** in a program. With **load-time weaving (LTW)**, the weaver transforms bytecode **as a class loader loads and defines classes for the JVM**, instead of requiring all woven classes to be pre-generated at build time.

When a system has only one application class loader, setting up LTW can look straightforward: provide aspects, configure pointcuts, and enable the weaver from startup. However, plugin architectures, multi-tenant isolated apps, multi-module servers, test sandboxes, applications with custom loaders, or dynamic code-loading platforms often involve **multiple class loaders**. In those settings, the real questions are:

- Which loader **defines** the target class? Which loaders merely **delegate** load requests to another loader?
- Are the aspects, runtime libraries, and weaving configuration **visible** to the loader that will define the target class?
- Was the agent/weaver already active **before the target class was defined**?
- Are two classes with the same binary name defined by two different loaders woven, initialized, and state-managed as two distinct entities?
- When unloading or redeploying a plugin, which references prevent the old loader from being garbage collected?

This lesson uses **AspectJ** as a practical example for LTW and pointcut syntax; the principles of class identity, class loader delegation, and class definition timing apply broadly across Java. Other AOP tools may have their own join point sets and integration hooks. The goal is to understand the mechanics, deploy within clear boundaries, verify per loader, and diagnose issues accurately.

## 2. Three Weaving Modes and LTW Boundaries

| Mode | Timing | Typical inputs | Properties |
| --- | --- | --- | --- |
| Compile-time weaving (CTW) | When compiling sources | Java/AspectJ sources | Compiler emits woven bytecode. |
| Post-compile/binary weaving | After `.class`/JAR exists, before loading | Existing bytecode | Produces a new woven artifact. |
| Load-time weaving (LTW) | When a loader prepares to define a class | Bytecode passing through class loading/transformer | Transformed at load time, depending on the loader and configuration visible then. |

LTW does not mean "wait until a method runs and then inject advice." **Once a class has been defined by the JVM**, enabling an agent or adding an aspect afterward **does not automatically** reweave that class. Java Instrumentation provides APIs for retransformation/redefinition, but that is a separate mechanism with its own constraints; never treat standard AspectJ LTW as a solution that automatically reweaves already-loaded classes.

In the AspectJ model, load-time weaving can be triggered either by a weaving-capable class loader or by a Java instrumentation agent such as `-javaagent:/path/to/aspectjweaver.jar`. Both initialization styles differ in setup, yet both must respect class loader relationships and class definition timing.

## 3. Java Class Identity in Multi-Loader Systems

In the JVM, the runtime identity of a class is essentially determined by **its binary name paired with its defining class loader**. An identical `com.example.Plugin` name does not mean the same `Class<?>`.

```text
Bootstrap / Platform
          │
Application loader ──────── common API + shared aspect
          │
          ├── PluginLoader-A ─── com.acme.plugin.Worker
          │
          └── PluginLoader-B ─── com.acme.plugin.Worker
```

If both plugin loaders define `com.acme.plugin.Worker` bytecode themselves, you get two distinct runtime classes:

- `workerA.getName().equals(workerB.getName())` → `true`.
- `workerA == workerB` → `false`.
- Methods, static fields, static initializers, and class-level state of Worker belong to each separate definition.
- Casting an instance of Worker-A to Worker-B can throw `ClassCastException` or cause a `Class<?>` mismatch despite identical names.
- Each loader has its own visible classes/resources and delegation rules; hence the same pointcut name does not guarantee identical weaving across all loaders.

Distinguish three concepts:

**Initiating loader:** the loader that receives a class-load request; it may delegate to a parent loader.

**Defining loader:** the loader that actually invokes the JVM class-definition mechanism. This loader defines the class identity and the LTW boundary for that class.

**Thread context class loader (TCCL):** the loader held by a thread in `Thread.currentThread().getContextClassLoader()`. Some libraries use it to look up services/resources, but it **does not automatically become the defining loader** of a class, nor does it decide which classes LTW weaves. Inspect `SomeClass.class.getClassLoader()` directly.

### Parent-First Delegation and Custom Loaders

Many Java loaders follow **parent-first** delegation: ask the parent first, and only search locally if the parent cannot find it. If the parent already has `com.acme.plugin.Worker`, two child loaders may both receive the exact same class defined by the parent. In that case they **do not** create two independent class definitions even if both hold `Worker.class` in their own URLs.

Some plugin frameworks intentionally use child-first delegation for plugin namespaces. That alters where classes are defined, resource visibility, aspect availability, and type-conflict risks. Never alter delegation strategies just to "force an aspect to run" without evaluating compatibility, isolation, and safety.

## 4. Three Core Rules When LTW Meets Multiple Class Loaders

AspectJ documentation explicitly defines three principles:

1. **Aspects must be known to the weaver before target classes are loaded.** If a class is defined before the aspect/configuration is added, join points on that class can be missed.
2. **A weaver can see aspects visible from the weaving loader or its parent loaders.** An aspect residing solely inside child loader A is not visible by default to child loader B.
3. **A class loader can only weave classes that it defines itself.** A child loader cannot reach up to weave classes already defined by its parent or another delegated loader.

Illustrated by example:

| Target class | Defining loader | Aspect located in | Conclusion to verify |
| --- | --- | --- | --- |
| `PluginA.Worker` | PluginLoader-A | Application loader (parent of A) | Aspect is visible from A; A needs proper config/agent to weave. |
| `PluginB.Worker` | PluginLoader-B | PluginLoader-A | B does not see A's aspect under standard sibling isolation. |
| `SharedApi` | Application loader | PluginLoader-A | A cannot reweave `SharedApi` already defined by parent. |
| Same-named `Worker` in A and B | Each separate plugin loader | Shared parent | Two independent classes can be woven; verify both. |
| `Worker` defined before LTW enabled | Any loader | Late-declared aspect | Do not expect retroactive weaving. |

"Visible" is a **necessary condition**, not sufficient on its own. You still need an appropriate `META-INF/aop.xml`, the class inside the `include/exclude` scope, pointcuts that actually match join points, compatible aspect/runtime versions, and the agent enabled at the right time.

**Common mistake:** placing `aspectjweaver.jar` on the main application classpath, seeing the agent start, and concluding all classes in every plugin were woven. That fails if plugin loaders cannot see the aspect/config, bypass the transformer, loaded classes early, or are excluded by patterns.

## 5. Recommended Deployment Architecture

A viable layout when multiple plugins share a tracing policy:

```text
JVM startup
  └── -javaagent:.../aspectjweaver.jar
        └── Application loader
              ├── aspectjweaver/runtime
              ├── demo.TraceAspect
              ├── META-INF/aop.xml
              ├── HostMain
              │
              ├── PluginLoader-A
              │     └── demo.Plugin (defined by A)
              │
              └── PluginLoader-B
                    └── demo.Plugin (defined by B)
```

Deployment flow:

1. Start the JVM with the matching agent version.
2. Place shared aspects and `META-INF/aop.xml` where all target loaders can see them. With parent-first delegation, the shared parent is typically easiest to control.
3. Ensure plugin classes are defined only inside their respective plugin loaders, avoiding duplicate plugin copies on the parent classpath.
4. In XML, **explicitly declare aspects** and narrow target classes using type patterns.
5. Load each plugin, verify the defining loader of each class, and check advice execution counts.
6. On plugin unload/reload, clear all long-lived references to old classes/instances/loaders before evaluating GC eligibility.

This structure is not the only valid one. Some systems keep aspects **per plugin** to avoid shared state, or use weaving-aware custom class loaders. Every choice, however, must explicitly document aspect visibility, runtime dependencies, configuration discovery, class identity, and lifecycle boundaries.

### When Should Aspects Live in the Parent?

Placing aspects in a shared parent fits when one policy applies across plugins and you accept that **the aspect class itself may be shared**. That does not mean advice/state is automatically isolated per tenant. If a singleton aspect holds a `static Map` keyed by plugin objects or mutable instance fields, plugins can affect each other's state. If isolation is required, define explicit state keys and lifecycles, or place aspects in isolated child loaders as appropriate.

### When Should Aspects Live in the Child?

When each plugin owns a distinct policy or aspect code must not be shared across plugins. Ensure the plugin loader can see both that aspect and the runtime it depends on; plugin A's aspect is not automatically available to plugin B. If the same aspect name is defined in two child loaders, those are **two separate runtime classes** with independent state and lifecycles.

## 6. `META-INF/aop.xml` Configuration and Loader Scope

In AspectJ LTW, `META-INF/aop.xml` files **discoverable on a class loader's resource search path** configure the weaver. One loader may see multiple `aop.xml` files—for instance, one in the shared parent and another inside a plugin.

Sample configuration:

```xml
<aspectj>
    <aspects>
        <aspect name="demo.TraceAspect"/>
    </aspects>
    <weaver options="-showWeaveInfo">
        <include within="demo.Plugin"/>
    </weaver>
</aspectj>
```

Explanation:

- `<aspect name="demo.TraceAspect"/>` **declares the aspect** to the weaver; `include` alone does not auto-discover undeclared aspects.
- `<include within="demo.Plugin"/>` restricts target classes via type patterns. Use exact deployment namespaces; avoid expanding to `*..*` unnecessarily.
- `options="-showWeaveInfo"` enables helpful weave diagnostics during verification; in production, weigh logging verbosity to avoid overhead and noise.
- Configurations are read per **loader/resource visibility**; a file on the parent's resource path can be seen by children via delegation, though weaving in each child must still be verified individually.

Important details:

1. When **multiple `aop.xml` files are visible**, declarations, options, and filters can merge according to weaver rules. Never assume each file acts as an isolated "sandbox."
2. `<aspects><include .../></aspects>` and `<aspects><exclude .../></aspects>` filter **declared aspects**; `<weaver><include .../></weaver>` and `<weaver><exclude .../></weaver>` filter **types to weave**. Mixing up these two sections easily disables aspects or weaves wrong classes.
3. Omitting `weaver include` can widen scope dramatically (all non-excluded types), increasing load time and risking touching third-party library code.
4. Exposing multiple versions of the same aspect or defining conflicting same-named *concrete-aspects* across XML files can cause errors/conflicts. Audit resource enumeration and ownership.
5. When include/exclude matches zero classes, **the agent can still start normally** while advice never executes.

Type patterns in `within` are **patterns**, not filesystem paths or module names. For instance, `com.acme.plugin..*` matches types in that package and subpackages per AspectJ syntax, excluding namespaces outside that tree.

## 7. Runnable Example: Same Class Defined and Woven Independently by Two URLClassLoaders

This example proves three facts: the parent sees the aspect/config, two child loaders independently define the same binary class name, and advice runs when both class definitions load under LTW. It is a **complete program** for JDK 17+ and a compatible AspectJ compiler/weaver, requiring no application server.

### 7.1. File Layout

```text
project/
├── plugin-src/
│   └── demo/
│       └── Plugin.java
└── src-host/
    ├── HostMain.java
    ├── demo/
    │   └── TraceAspect.aj
    └── META-INF/
        └── aop.xml
```

**File `plugin-src/demo/Plugin.java`:**

```java
package demo;

public class Plugin {
    public void work() {
        System.out.println("[business] work");
    }
}
```

**File `src-host/demo/TraceAspect.aj`:**

```java
package demo;

public aspect TraceAspect {
    before(): execution(void demo.Plugin.work()) {
        System.out.println("[advice] work");
    }
}
```

**File `src-host/META-INF/aop.xml`:**

```xml
<aspectj>
    <aspects>
        <aspect name="demo.TraceAspect"/>
    </aspects>
    <weaver>
        <include within="demo.Plugin"/>
    </weaver>
</aspectj>
```

**File `src-host/HostMain.java`:**

```java
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Path;

public class HostMain {
    public static void main(String[] args) throws Exception {
        URL pluginUrl = Path.of("plugin-classes").toUri().toURL();
        URL[] pluginUrls = {pluginUrl};
        ClassLoader parent = HostMain.class.getClassLoader();

        try (URLClassLoader first =
                     new URLClassLoader("plugin-A", pluginUrls, parent);
             URLClassLoader second =
                     new URLClassLoader("plugin-B", pluginUrls, parent)) {

            Class<?> a = Class.forName("demo.Plugin", true, first);
            Class<?> b = Class.forName("demo.Plugin", true, second);

            Object objA = a.getDeclaredConstructor().newInstance();
            Object objB = b.getDeclaredConstructor().newInstance();

            a.getMethod("work").invoke(objA);
            b.getMethod("work").invoke(objB);

            System.out.println("same-name=" + a.getName().equals(b.getName()));
            System.out.println("same-class=" + (a == b));
            System.out.println("loader-A-owns=" + (a.getClassLoader() == first));
            System.out.println("loader-B-owns=" + (b.getClassLoader() == second));
        }
    }
}
```

**Intentional choices in the code:**

- The parent is `HostMain`'s application loader, holding the aspect and `aop.xml`.
- The parent does **not** have `demo.Plugin` on its classpath; that bytecode exists only in `plugin-classes` so each child defines its own copy.
- Both `URLClassLoader` instances have distinct names and identical bytecode source URLs, yet are separate loader objects.
- `getClassLoader()` checks the defining loader; TCCL is never used to infer class identity.
- Reflection invokes `work()` once on each class instance, enough to count advice executions without a framework.

### 7.2. Compiling and Running

Assume `ASPECTJ_HOME` points to an AspectJ release compatible with JDK 17 and `ajc` is on `PATH`. From `project/`, on Linux/macOS shells:

```bash
mkdir -p host-classes/META-INF plugin-classes
javac -d plugin-classes plugin-src/demo/Plugin.java
ajc -17 \
  -classpath "plugin-classes:$ASPECTJ_HOME/lib/aspectjrt.jar" \
  -d host-classes src-host/demo/TraceAspect.aj
javac -d host-classes src-host/HostMain.java
cp src-host/META-INF/aop.xml host-classes/META-INF/aop.xml

java \
  -javaagent:"$ASPECTJ_HOME/lib/aspectjweaver.jar" \
  -cp "host-classes:$ASPECTJ_HOME/lib/aspectjweaver.jar" \
  HostMain
```

If AspectJ is installed with a different layout, adjust JAR paths accordingly. `aspectjweaver.jar` is passed to the JVM agent; `ajc` needs the runtime JAR on the compile classpath. On Windows, the classpath separator is `;`; adapt copying and environment variables for PowerShell/cmd.

**Expected business stdout** (when weaving succeeds, ignoring separate diagnostics if verbose logging is enabled):

```text
[advice] work
[business] work
[advice] work
[business] work
same-name=true
same-class=false
loader-A-owns=true
loader-B-owns=true
```

Explanation:

- Two `[advice] work` lines prove advice executed across two invocations belonging to **two independent runtime classes**.
- `same-name=true` yet `same-class=false` reflects Java class identity.
- Both `loader-...-owns=true` checks confirm each child was the defining loader, enabling the agent to weave at each loader's boundary.
- If the last four identity lines remain true while `[advice]` lines are absent, class definition succeeded but **LTW or pointcut/aspect visibility** is unverified; check the diagnostic section.

**Crucial test rule:** do not put `plugin-classes` onto `-cp` when launching `HostMain`. Accidentally adding it to the parent classpath causes parent-first delegation to give both A and B *the same class defined by the parent*; the multi-loader experiment becomes invalid.

### 7.3. Counter-Experiments

1. **Remove `-javaagent`:** both children still define `demo.Plugin` and print business output, while advice never runs. This separates weaving configuration failures from class-loading failures.
2. **Add `plugin-classes` to the parent classpath:** depending on load order, the parent satisfies both requests; `same-class` becomes `true` and ownership checks become `false`. You are no longer testing "each child defines the class."
3. **Place the aspect only inside loader A:** B will not automatically see A's aspect. Revisit visibility, XML placement, and packaging rather than assuming adding an XML file in B alone fixes it.
4. **Load classes before configuring aspects:** do not expect standard LTW to weave retroactively; creating a fresh loader or loading classes after proper configuration is the valid test.

This example illustrates the architecture, not that every plugin system allows putting aspects in the parent. Real environments must obey delegation policies, module descriptors, security constraints, custom classloader implementations, and transformer ordering.

## 8. Designing Classpaths and Packaging for Multiple Plugins

### 8.1. Separating Shared APIs from Implementations

Common architecture:

```text
Shared parent loader
  ├── com.acme.api.PluginApi
  ├── com.acme.aspect.AuditAspect
  └── META-INF/aop.xml
        │
        ├── plugin-A loader → com.acme.pluginA.Worker
        └── plugin-B loader → com.acme.pluginB.Worker
```

Keeping the API contract in the shared parent gives `PluginApi` a single shared class identity. Implementations sit in child loaders to support replacement, reloading, and isolation. Aspects can live in the parent to observe both, using include patterns such as `com.acme.pluginA..*` and `com.acme.pluginB..*` or a shared parent namespace.

For plugins to implement the shared interface, never package a duplicate `PluginApi` class inside a child using child-first loading. Otherwise, the same source-level interface becomes two incompatible runtime types.

### 8.2. Avoiding Two Incompatible AspectJ Runtime Copies

When plugins bundle their own `aspectjrt.jar` or `aspectjweaver.jar`, loaders may resolve different versions of `org.aspectj.*` types. This introduces version mismatch, linkage errors, and aspects referencing runtime APIs differing from the host's. Clearly establish **who owns the weaver/runtime version**, which classes see that library, and whether runtime isolation is needed.

"Put every JAR on every classpath" may temporarily silence `ClassNotFoundException` while destroying isolation. Manage dependency visibility intentionally, especially when plugins evolve independently.

### 8.3. Classpath vs. JPMS Module Path

Java 9+ adds the Java Platform Module System (JPMS). *Class loader visibility* and *module readability/exports/opens* are distinct boundaries. A loader may see a class while linking or reflective access is blocked by module boundaries. With named modules, inspect the module graph and explicit export/open requirements rather than assuming LTW bypasses module encapsulation.

In environments using separate module layers per plugin, track the **layer**, **class loader**, **module readability**, and **instrumentation timing**. Never equate a module layer with a class loader or assume tossing in `--add-opens` solves every weaving failure.

## 9. Startup Sequence and Class Loader Lifecycle

Plan the initialization sequence ahead of time:

```text
(1) JVM startup + register Java agent
      ↓
(2) Shared aspect/runtime/config become visible
      ↓
(3) Initialize child loader or plugin container
      ↓
(4) Child loader reads/delegates config, prepares classes
      ↓
(5) Target class bytecode passes through transformer/weaver
      ↓
(6) JVM defineClass → Class<?> becomes a defined class
      ↓
(7) Invoke methods, verify advice
      ↓
(8) Close loader, clear references on unload/redeploy
```

**"Agent installed" does not guarantee subsequent steps occurred in order.** Classes can be loaded prematurely by static initializers, reflection, dependency injection, service discovery, bytecode scanning, or framework caches before plugin initialization finishes.

When reloading plugins:

- A new loader defines new classes, even if names and bytecode are unchanged.
- Classes and instances from the old loader cannot convert into classes/instances from the new loader.
- Aspects in the parent may hold references to old classes/instances/loaders inside static maps, listeners, threads, timers, or executors, preventing the old loader from unloading.
- `URLClassLoader.close()` releases open loader resources (such as JAR file handles), **not guaranteeing class unloading** if reachable objects/threads/references remain.
- Never store child `Class<?>` or `Method` objects in unbounded global caches; use lifecycle-scoped caches, appropriate weak references, and callback teardown.

Woven classes alone reveal nothing about memory leaks; inspect heap dumps, live classloader instances, ThreadLocals, and GC reference chains.

## 10. Observability, Logging, and Per-Loader Verification

To avoid guessing, combine evidence **from the JVM** and **from the weaver**.

### 10.1. Identifying the Loader of Classes and Resources

In Java 17, you can inspect:

```java
Class<?> type = object.getClass();
ClassLoader defining = type.getClassLoader();
System.out.println(type.getName());
System.out.println(defining);
System.out.println(type.getModule());
```

This snippet can run only where an `object` reference already exists. If `getClassLoader() == null`, the class belongs to the bootstrap loader—not an error in itself. Loader `toString()` output (often including a hash) is useful in diagnostic logs, but should not replace reference equality or lifecycle mapping for establishing unique identity.

When suspecting `aop.xml` issues, inspect resource enumeration on the specific loader:

```java
import java.net.URL;
import java.util.Enumeration;

public class ResourceProbe {
    public static void report(ClassLoader loader) throws Exception {
        Enumeration<URL> urls = loader.getResources("META-INF/aop.xml");
        while (urls.hasMoreElements()) {
            System.out.println(urls.nextElement());
        }
    }
}
```

This is a utility class, not a standalone program with `main()`. The output shows resource URLs **visible through that loader**; it does not prove all of them were used by the weaver as intended. Cross-check with agent logs. Under custom loaders, enumeration order and parent delegation may vary.

### 10.2. Enabling Targeted AspectJ Diagnostics

Temporary diagnostic configuration in `META-INF/aop.xml`:

```xml
<aspectj>
    <aspects>
        <aspect name="demo.TraceAspect"/>
    </aspects>
    <weaver options="-verbose -debug -showWeaveInfo">
        <include within="demo.Plugin"/>
    </weaver>
</aspectj>
```

Each flag serves a distinct purpose:

- `-verbose`: weaver bootstrap and configuration information.
- `-debug`: extra class-processing details, including weaving/exclusion/ignore notices depending on version.
- `-showWeaveInfo`: messages when classes/advice are woven.
- JVM `-Daj.weaving.verbose=true` can help surface early bootstrap messages before configuration parsing.

Watch two log tiers: **weaver reports** show which classes were transformed and which aspects/advice registered; **application events** verify actual runtime execution. A log saying the weaver initialized does not prove every Plugin was woven; one advice log line does not prove both loader A and loader B are covered.

### 10.3. Verification Matrix for Two Child Loaders

| Check | Loader A | Loader B | How to verify |
| --- | --- | --- | --- |
| Class binary name | `demo.Plugin` | `demo.Plugin` | `Class.getName()` |
| Defining loader | A | B | Reference-compare `getClassLoader()` with expected loader |
| `aop.xml` visible | Yes/no | Yes/no | `getResources("META-INF/aop.xml")` |
| Aspect visible | Yes/no | Yes/no | Class/resource visibility and weaver registration |
| Class matches include/exclude | Yes/no | Yes/no | Configuration + diagnostics |
| Advice woven and executed | Yes/no | Yes/no | Weave info + method invocation test |
| Class loaded early | Yes/no | Yes/no | Classloading/agent startup logs |
| Loader unloads after close | Measure separately | Measure separately | Heap analysis / lifecycle test |

Never report only "LTW is running" at the JVM level. In multi-loader systems, a meaningful statement is: *aspect X and configuration Y are visible to loaders A/B; class Z defined by that loader was woven; advice P ran N times under a fixed workload*.

## 11. Common Failure Matrix and Debugging Steps

| Symptom | Likely cause | Verification path |
| --- | --- | --- |
| Agent startup logged, no advice runs | `aop.xml` invisible, undeclared aspect, include mismatch, class pre-loaded | Check resources, aspect list, weave info, and timing. |
| Advice runs in plugin A, not in B | Aspect/config confined to A; B is a sibling loader | Check loader graph, `getResources`, and registered aspects in B. |
| Two children, only one class copy seen | Parent defined target via parent-first delegation | Check `a == b` and defining loader; remove target from parent path for child ownership. |
| `ClassNotFoundException` / `NoClassDefFoundError` | Missing aspect/runtime/API in loader visibility or class dependencies | Inspect binary name, dependency graph, classpath, and loader links. |
| `ClassCastException` between same-named classes | Different defining loaders | Share interfaces/APIs in parent or serialize/adapt across boundaries. |
| `LinkageError` / verifier error | Bytecode transform conflict, duplicate cross-loader types, runtime version mismatch | Capture exact exception, dump class, inspect version/transformer order. |
| Aspect skips core classes | Defined by parent/bootstrap loader, or excluded by weaver rules | Identify defining loader, verify supported scope/exclusions. |
| Weaving takes effect only after restart | Class was already defined before new config took effect | Ensure early agent/config; test fresh loader and controlled restart. |
| Plugin redeploy grows heap | Parent static caches/aspects retain old classes/instances/loaders | Heap dump, threads, listeners, ThreadLocals, teardown. |
| Slow startup/plugin loading | Overly broad `include`, debug logging, transforming too many classes | Narrow type patterns, measure class counts and load times. |

### Ordered Debugging Procedure

1. **Identify the target:** record binary class name, actual class loader, module, and JAR path of the target class.
2. **Inspect the loader graph:** who is the parent, is child-first active, has the parent already defined the class?
3. **Check resources:** which `META-INF/aop.xml` files are actually visible to the loader; are there duplicate copies?
4. **Check aspects:** is the aspect class in the loader or parent, is the runtime API compatible, and is it declared in XML?
5. **Check timing:** was the Java agent active from JVM startup before the target class was defined?
6. **Check class selection:** do include/exclude patterns actually cover the target class with exact namespaces?
7. **Check join points:** does the `execution/call` pointcut match the woven method body or call site?
8. **Temporarily enable weave info:** cross-check per loader/class rather than relying solely on business stdout.
9. **Run a minimal case:** one method in A, one in B; establish expected advice counts and compare.
10. **Evaluate lifecycle:** on plugin reload, do aspect/static caches/threads still retain old classes?

If multiple bytecode-transforming agents exist, document **transformer ordering**, class scopes, versions, and what transformations each performs. Bytecode emitted by an earlier transformer becomes input to the next; ordering can matter and trigger bugs absent in single-agent environments.

## 12. Technical Limitations to Respect

### 12.1. Not Every Class Can Be Woven with One Configuration

Per AspectJ LTW documentation, certain infrastructure namespaces such as `org.aspectj.*` and core platform classes like `java.*`, `javax.*` are not exposed to AspectJ's own LTW regardless of includes. Also distinguish: you can weave a **call join point** inside a woven application class when it calls a platform API, without modifying the bytecode of the platform class itself.

### 12.2. Custom Loaders Can Have Non-Standard Behavior

Custom loaders can customize `findClass`, parent delegation, URL/resource visibility, package sealing, dynamic bytecode generation, and JAR loading. Never assume `URLClassLoader` in the example covers every plugin framework. If a loader synthesizes classes or omits standard resource lookups, verify what bytecode the agent/weaver actually sees.

### 12.3. Class Initialization Differs from Class Definition

`Class.forName(name, true, loader)` requests loading/initializing per the API, yet what matters for LTW is **when the class is defined**. A class can be defined before its static initializer runs or before its first method call. Therefore, "never called a method yet" does not prove the class can still be woven by LTW.

### 12.4. Reloading and Reweaving Are Two Distinct Problems

A new class loader can define a class with the same name as a **new runtime identity**, giving LTW a fresh chance to transform bytecode on load. That is not reweaving an **existing `Class<?>`**. AspectJ also has reweavable bytecode concepts in certain pipelines; do not treat that as arbitrary real-time editing of already-defined JVM classes.

### 12.5. Resource Lookup and Security

An XML file visible to a loader does not guarantee aspect classes, package access, and transformation permissions are valid. Under module/security restrictions or mismatched classpaths, failures can occur during aspect resolution or class verification. Never "fix" this by pushing every plugin's classes onto the shared parent, as doing so destroys plugin isolation.

## 13. Performance, Isolation, and Long-Term Operations

LTW impacts not only advice latency but also **class-loading time** and resources:

- Each woven class incurs bytecode parsing/transformation cost at load time; starting many plugins shifts cost into loading phases.
- The weaver must discover/read configs and resolve aspects for relevant loaders; many visible `aop.xml` files or broad classpaths complicate diagnostics.
- Broad includes/excludes pull unnecessary library classes into processing; restrict patterns to verified packages/types.
- Advice on hot paths incurs CPU, allocation, and logging overhead; this issue is independent of when weaving occurred.
- When multiple loaders define duplicate class names, class counts and runtime metadata grow; caches/static references can block loader unloading.
- A shared aspect holding mutable state must guarantee thread safety and isolation; per-loader class identity **does not automatically isolate** a singleton aspect living in the parent.
- For zero-downtime redeploys, run repeated loader create/close tests while monitoring class counts, live loader counts, heap, threads, and callbacks.

### Production Readiness Acceptance Criteria

- [ ] Agent/weaver and exact version run properly from startup.
- [ ] Class loader identities for each module/plugin are documented.
- [ ] Aspect classes/runtime/`aop.xml` are visible at the intended loader scope.
- [ ] Include/exclude selects only intended classes; does not touch core dependencies unintentionally.
- [ ] Tests for every child loader prove advice matches and skips as expected.
- [ ] Class definition timing is verified; does not rely on late-added configuration.
- [ ] Tested nested calls, exceptions, concurrency, and classloader reloads where applicable.
- [ ] Startup time, class loading, heap, and advice latency metrics remain within targets.
- [ ] Plugin lifecycles do not retain stale resources via aspects/global caches/threads.
- [ ] Rollback plan exists to disable/enable LTW and reproduce issues using pinned configurations.

## 14. Exercises and Self-Check Questions

**Exercise 1 — class identity.** Loaders A and B share a URL containing `demo.Plugin.class`, while the parent does not contain this class. Both use parent-first delegation and call `Class.forName(..., true, loader)` separately. Are the two `Class<?>` objects guaranteed to be identical?

**Answer:** no. When each child defines the class itself, the two `Class<?>` objects are distinct despite identical names and bytecode. Always verify the actual defining loader.

**Exercise 2 — parent class.** Plugin A wants advice on `com.acme.SharedApi`, already defined by the Application loader. Is adding `SharedApi` to an `aop.xml` include inside plugin A enough?

**Answer:** no. Loader A cannot weave classes already defined by its parent. Design weaving at the right loader and before class definition; never duplicate the API class to bypass this constraint.

**Exercise 3 — sibling visibility.** An aspect is defined only in PluginLoader-A, while the target lives in PluginLoader-B. Under standard sibling loader isolation, does B automatically see A's aspect?

**Answer:** no. B typically sees only classes it defines or receives from its parent/delegates, not sibling A. To share aspects, structure your classloader graph and packaging intentionally.

**Exercise 4 — config visible yet advice absent.** `getResources("META-INF/aop.xml")` returns the expected URL, yet calling `work()` runs no advice. Name at least three causes.

**Answer:** aspect undeclared/unresolved; class excluded or pointcut does not match; class loaded before weaving; or agent did not transform the class defined by that loader. Additional evidence needed: weave info logs, class identity, and load ordering.

**Exercise 5 — reload.** `close()` was called on URLClassLoader, yet the heap still holds many classes from the old plugin. Can you conclude `close()` failed?

**Answer:** no. `close()` does not force immediate class unloading; inspect remaining references such as static caches in parent aspects, live threads, ThreadLocals, listeners, or plugin instances.

**Exercise 6 — aop.xml.** XML contains `<weaver><include within="com.acme..*"/></weaver>` without `<aspects><aspect name="..."/></aspects>`. Does `include` automatically discover and activate all aspects on the classpath?

**Answer:** no. `include` inside `weaver` constrains types to weave; aspects must be explicitly declared per the configuration mechanism.

## 15. Conclusion and References

Deploying LTW across multiple class loaders is more than adding `-javaagent`. Success depends on **which loader actually defines each class**, **whether aspects/configs are visible across the right boundaries**, and **whether the weaver is ready before class definition**. Combining these three conditions with precise pointcuts, independent per-loader verification, and disciplined lifecycle management allows flexible AOP deployment while preserving isolation.

Further reading:

- [AspectJ Development Guide — Load-Time Weaving](https://eclipse.dev/aspectj/doc/latest/devguide/ltw.html): concepts, three class loader rules, configuration, agent, and LTW limitations.
- [AspectJ — Load-Time Weaving Requirements](https://eclipse.dev/aspectj/doc/released/devguide/ltw-rules.html): aspect visibility and class loader boundaries.
- [AspectJ — Dumping classes during LTW](https://eclipse.dev/aspectj/doc/released/pdguide/ltwdump.html): capturing pre/post-weaving bytecode to diagnose tricky failures.
- [JDK 17 API — ClassLoader](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/ClassLoader.html): delegation, defining loader, and class-loading contract.
- [JDK 17 API — URLClassLoader](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/URLClassLoader.html): loader API used in the example and `close()` lifecycle.
