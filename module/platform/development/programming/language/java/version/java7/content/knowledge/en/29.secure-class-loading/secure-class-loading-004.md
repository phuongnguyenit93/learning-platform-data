# Secure Class Loading in Java: Designing Loader Ownership in Plugin Mechanisms

## 1. The Problem: Which Plugin Owns Classes, Loaders, and Resources?

A Java application can be extended with plugins: the host loads JAR files containing new features, finds classes implementing an interface, and invokes them. An initial design looks simple:

```text
Host.jar + api.jar + plugin-a.jar + plugin-b.jar
                  |
                  v
        Class.forName(...) / ServiceLoader
                  |
                  v
             Plugin runs
```

With only one plugin, everything may work. After a few upgrades or adding more plugins, the system encounters baffling errors:

- Plugins A and B need **two different versions of a library**, yet both are forced to use the same copy.
- `ClassCastException` appears even though logs print class names on both sides that look **identical**.
- The host reloads an updated JAR file yet still invokes old code or keeps the JAR file locked on Windows.
- After disabling a plugin, the old class loader is still not reclaimed by the garbage collector because a thread, `ThreadLocal`, or registry continues holding a reference.
- A library uses the **thread context class loader (TCCL)** to discover a service provider yet cannot see the newly installed plugin.
- A plugin closes a host-owned resource itself, causing other plugins to stop working.
- Operators assume a separate class loader equals a **security sandbox**, while the plugin still runs inside the same JVM with the corresponding privileges.

The root of these errors is **unclear ownership**: who owns the shared API, who owns the implementation, who creates and closes the loader, who manages the plugin's tasks/resources, and which objects are allowed to survive after the plugin stops?

**Core design rule:** **The host owns the shared contract and the lifecycle of plugin loaders; each version/active session of a plugin has its own loader owning its implementation and private dependencies; the plugin owns runtime resources it creates itself and must stop cleanly before the host closes the loader.**

This lesson belongs to the **Secure Class Loading** topic of the Java 7 module. `ClassLoader`, `URLClassLoader` with `close()`, `ServiceLoader`, and resource lifecycles are still used in modern Java; examples are tested with **JDK 17**. The lesson also mentions newer options like `ModuleLayer` (Java 9+) and emphasizes **not using SecurityManager as a sandbox**: it has been permanently disabled since JDK 24.

### What You Will Learn

1. Determine owners for **host API, plugin implementation, dependencies, resources, and loader**.
2. Explain **class identity = binary name + defining class loader**, not just the full class name.
3. Use parent-first delegation of `URLClassLoader` so host and plugin see the exact same interface.
4. Design one loader **per plugin or per plugin version**, avoiding class collisions and maintaining dependency scoping.
5. Use `ServiceLoader.load(service, loader)` explicitly; understand the effects of TCCL.
6. Understand `URLClassLoader.close()` closes file handles, **does not immediately destroy defined classes, and does not guarantee unloading**.
7. Define a start/stop/quiesce/reload lifecycle and prevent resource leaks.
8. Know security limits, artifact verification, and choosing process isolation for untrusted code.
9. Distinguish classpath plugins from **JPMS ModuleLayer** when strong encapsulation is needed.
10. Test loader isolation, service discovery, ownership, and cleanup with a runnable Java 17 program.

## 2. Concepts That Must Not Be Equated

| Concept | Meaning | Who Should Be Responsible |
| --- | --- | --- |
| **Host** | Application orchestrating plugins and managing lifecycle | Decides install, enable/disable, update, removal |
| **Plugin API/SPI** | Shared interfaces, DTOs, events, capability contracts | **Host or shared API module** governed by host |
| **Plugin implementation** | Code implementing a specific plugin | Defined by that plugin's loader |
| **Plugin private dependencies** | Libraries only the plugin needs | Plugin's loader if dependency structure allows |
| **Parent ClassLoader** | Loader seeing the API and shared parts | Determined by host; not closed by plugin |
| **Plugin ClassLoader** | Loader representing one plugin version/instance | **Created, held, and closed by host plugin manager** |
| **TCCL** | Context loader attached to a thread | Managed and restored by the caller of the temporary scope |
| **ServiceLoader** | Mechanism to locate interface providers | Created by host for a plugin scope, managing cache and lifetime |
| **Plugin instance** | Object implementing the API after loading | Host holds reference; plugin must provide stop/close per contract |
| **Plugin resources** | Threads, executors, scheduled tasks, file handles, sockets, listeners, caches | Owner that created the resource must stop, unregister, or close it |
| **Registry** | List of plugins, providers, callbacks | Owned by host; clear references when unloading |
| **ModuleLayer** | Runtime module container per JPMS | Managed by host if app chooses named-module plugins |

**Two distinct directions of ownership:** the plugin loader **defines** classes inside the plugin; however, the **host** is the component that **owns the lifecycle** and closes that loader. Do not grant direct permission to close the loader to a running plugin; a plugin must not close resources belonging to the host or other plugins.

### 2.1. Host API Is the Plugin Boundary

Place the contract interface in a shared JAR/module loaded beforehand by the host:

```java
package app.api;

public interface Plugin extends AutoCloseable {
    String id();
    void start(PluginContext context) throws Exception;
    @Override void close() throws Exception;
}
```

This is an **illustrative API design snippet, not a standalone file**: `PluginContext` must be defined in the shared API. In real systems, the contract should only contain types owned and versioned by the host.

Important: if a plugin packages **a copy** of `app.api.Plugin` in its JAR and a child-first loader defines that copy, `pluginInstance instanceof app.api.Plugin` on the host can be `false` despite **identical binary names**. The contract boundary must be established using **the same class identity**.

### 2.2. DTOs and Exceptions Are Also Part of the ABI

Not just interfaces: types appearing in **parameters, return types, generic APIs, annotations, exceptions, and callbacks** must also be shared and compatible.

For example, the host interface returns `app.api.JobResult`; if the plugin loads its own copy of `JobResult` with the same name, casting/serialization or method linkage can fail. Thus the host API should have a small, stable set of boundary types that do not directly reference internal plugin models.

Use stable data types such as immutable records/DTOs, Java primitives, `String`, and collections with clear schemas; avoid letting plugin-implementation instances live forever in host global caches.

## 3. Class Identity: Same Name Does Not Mean Same Class

In Java, a runtime type is identified by **binary name and defining class loader**.

```text
Loader A defines  plugins.GreeterPlugin  -> Class A
Loader B defines  plugins.GreeterPlugin  -> Class B

Class A.getName().equals(Class B.getName()) = true
Class A == Class B                           = false
Class A.isAssignableFrom(Class B)            = false
```

If two separate loaders define a class `plugins.GreeterPlugin` from the same `.class`, Java still creates **two distinct Class objects**. An instance of A is not an instance of B despite similar bytecode. `static fields` of the class are also tied to that class identity, rather than being a shared singleton across both loaders.

### 3.1. Why Does a “Same-Name” ClassCastException Occur?

When a plugin returns an object that the host attempts to cast to a class with the same name defined in another loader, the runtime type test fails to match. Logs printing only `getName()` hide the crucial part.

Diagnostic info should record:

```java
Class<?> actual = value.getClass();
System.out.println(actual.getName());
System.out.println(actual.getClassLoader());
System.out.println(expectedType.getClassLoader());
```

This is an illustrative snippet with `value` and `expectedType` already in scope. In production, log plugin ID, version, origin JAR, loader identity, and API version, not just the class name.

### 3.2. Do Not Confuse Requesting Loader and Defining Loader

Calling `child.loadClass("java.lang.String")` normally returns the Class defined by the bootstrap loader; **not** every class visible to the child is defined by the child.

With parent-first:

```text
PluginLoader.loadClass("app.api.Plugin")
      |
      v
  Parent finds app.api.Plugin
      |
      v
   Returns host-owned Class
```

This is the right model for shared contracts. For `PluginLoader.loadClass("plugins.GreeterPlugin")` absent from the parent, the child finds the class in the plugin JAR itself.

### 3.3. Sibling Loaders Do Not Automatically See Each Other's Classes

`pluginAClassLoader` and `pluginBClassLoader` both have the host loader as parent. They are **siblings**, not parent/child. One plugin must not by default see the implementation classes of another plugin.

If A needs to call B's service, the host should coordinate via **shared service interfaces, host registry, DTOs, and plugin ID** instead of letting A import B's private classes via reflection.

This reduces coupling, allowing version B to be reloaded without recompiling the whole system. It does not by itself guarantee runtime compatibility: the host must still version and validate contracts.

## 4. Parent-First Delegation: The Default Rule

`ClassLoader.loadClass` by default:

1. Checks whether the class has already been loaded by the current loader.
2. Asks the parent to find the class.
3. If the parent does not find it, the current loader searches itself (`findClass`).

`URLClassLoader(URL[], ClassLoader parent)` uses parent-first lookup for classes and resources. This is a simple, reliable starting point for **classpath-based plugins**.

```java
ClassLoader hostLoader = MyHost.class.getClassLoader();

try (java.net.URLClassLoader pluginLoader =
         new java.net.URLClassLoader(
                 new java.net.URL[]{pluginJar.toUri().toURL()},
                 hostLoader)) {
    Class<?> implementation =
            Class.forName("plugins.Example", true, pluginLoader);
    // Use implementation according to controlled contract.
}
```

**Illustrative snippet** placed inside a method with `MyHost`, `pluginJar` declared, and appropriate `throws Exception`. Do not copy raw into a file lacking classes/configuration.

### 4.1. When Is Parent-First Appropriate?

- The host API must be **unique**, with no duplicate in the plugin loader.
- Data crossing the boundary belongs to parent/host types.
- There is no requirement for plugins to override shared parent classes.
- A straightforward loader with low risk of shadowing internal implementations is needed.

**Drawback:** if the parent already has an older version of library `com.example.json`, and a plugin wants a different private dependency version with the **same binary name**, parent-first may prefer the parent's version. This is a **dependency namespace** problem to solve, not something to fix by randomly changing class lookup order.

### 4.2. Should Child-First Be Used?

A custom loader can prefer finding implementations/private dependencies from the plugin before the parent to isolate multiple versions. However, applying child-first **to all packages** causes the plugin to load its own copy of the host API or libraries expected to be shared — creating `ClassCastException`, `LinkageError`, or wrong class identity.

More cautious design:

- **Fixed parent-first** for `java.*` and host-owned API packages.
- Prefer only plugin-private packages identified in an explicit allowlist.
- Do not allow plugins to package and define copies of shared API packages.
- Check package sealing, signer consistency, dependencies, and split-package errors.
- Test with two plugins requiring different dependency versions.
- Do not write a custom child-first loader if classpath/module layer configuration or namespace relocation suffices.

**Important:** standard JDK `URLClassLoader` with default parent behavior is not a child-first loader. Custom child-first characteristics require dedicated code/runtime frameworks and cannot be inferred from the constructor.

### 4.3. Do Not Pick a Null Parent to “Sandbox”

`new URLClassLoader(urls, null)` does not mean a safely isolated environment. A `null` parent means delegating to bootstrap, which can even **lack Java platform APIs** outside `java.base` and cannot see shared host contracts.

If plugin code needs permitted APIs, choose the host API loader as parent. **Class loader isolation is not a security boundary**; security will be analyzed in a later section.

## 5. Concrete Ownership Rules

A plugin manager should have a clear ownership diagram:

```text
Process/JVM (HOST)
  |
  +-- Host API class loader (shared, long-lived)
  |     +-- app.api.Plugin
  |     +-- app.api.PluginContext
  |     +-- app.api.Result
  |
  +-- Plugin Manager (lifecycle owner)
        |
        +-- Plugin Session A@v1
        |     +-- URLClassLoader A1
        |     +-- A1's ServiceLoader/Providers
        |     +-- plugin instance A1
        |     +-- callback registrations / jobs / tasks / data
        |
        +-- Plugin Session B@v3
              +-- URLClassLoader B3
              +-- B3's ServiceLoader/Providers
              +-- plugin instance B3
              +-- callback registrations / jobs / tasks / data
```

**A session/generation**, not merely a plugin ID, is the unit to manage. When upgrading A from v1 to v2, the host can temporarily hold both **A@v1** and **A@v2** concurrently to shift traffic or quiesce A@v1 — but must terminate A@v1 and drop references after switching.

### 5.1. Ownership Table by Event

| Component | Created By | Used By | Stopped/Closed By |
| --- | --- | --- | --- |
| Shared `Plugin` API | Host build/deployment | Host + plugin | Follows host lifecycle, not stopping one plugin |
| A's `URLClassLoader` | Host plugin manager | Host discovery/A's threads | Host after A quiesces and no new loads occur |
| A's `ServiceLoader` | Host discovery | Host selects providers | Host stops using, clears caches/references |
| `Plugin` instance A | ServiceLoader or host factory | Host via API | Host calls A's `close/stop` per contract |
| Executor created by plugin A | Plugin A | A's tasks | Plugin A shuts down/awaits, host monitors |
| Shared host executor | Host | Multiple plugins | Host manages; plugin does not shut it down itself |
| Listener A registered on host event bus | Plugin A + host registry | Host events | A cancels registration before unload |
| `ThreadLocal` used by A | A or host thread | Threads handling A | Clean up on exact applied threads, considering pool boundaries |
| Files/sockets opened by A | A | A | A closes in right scope; host checks leaks |
| A's configuration | Host provides / A reads | A | Host manages persistence/version; A does not delete arbitrarily |
| Native library/JNI | Dedicated design | Plugin | Complex unload; needs process isolation when required |

If a callback of A is running on a host executor, merely calling `A.close()` is **insufficient**: new callbacks must be blocked, running callbacks awaited (or cancelled per contract), unregistered, and references dropped.

### 5.2. Do Not Let Plugins Own Hidden Loaders Unknown to the Host

If a plugin arbitrarily creates an internal `URLClassLoader` and holds its reference in a static field or thread, the host has difficulty detecting and closing it when disabling the plugin. If a plugin is genuinely permitted to manage child loaders, the contract must require the plugin to report/close child loaders and their resources. By default, let the **host lifecycle owner** control loaders belonging to the plugin session.

### 5.3. Plugins Must Not Manage Out-of-Scope Access Privileges Themselves

That a plugin **defines classes in its own loader** does not grant automatic permission to read host secrets or register arbitrary services. `PluginContext` should supply only necessary **capabilities**; the host must still enforce authorization and validate inputs.

**Do not confuse API visibility with authorization**: a plugin seeing the `SecretStore` interface does not mean every plugin should be handed an instance containing host credentials.

## 6. ServiceLoader: Discovery Boundary by Loader

`java.util.ServiceLoader<S>` is the standard facility for finding implementations of an interface/service. For a classpath-based plugin, a JAR might contain:

```text
plugin-a.jar
  plugins/GreeterPlugin.class
  plugins/Dependency.class
  META-INF/services/app.api.Greeting
  config/plugin.properties
```

File `META-INF/services/app.api.Greeting` contains the provider's binary name:

```text
plugins.GreeterPlugin
```

A provider on the classpath is typically a public class implementing the service with a public no-args constructor. The service-configuration file uses **UTF-8**, and the filename is the **binary name** of the service. For nested interfaces, the binary name has a `$` character; do not replace it with the dot of a canonical nested name.

### 6.1. Choosing the Loader Explicitly

```java
ServiceLoader<Greeting> providers =
        ServiceLoader.load(Greeting.class, pluginLoader);
```

**Illustrative snippet** assuming `Greeting` belongs to the host API and `pluginLoader` was created by the host. `ServiceLoader.load(Class, ClassLoader)` finds providers using the specified loader, avoiding reliance on the current thread's arbitrary TCCL.

If you use:

```java
ServiceLoader<Greeting> providers =
        ServiceLoader.load(Greeting.class);
```

that overload uses the **current thread's context class loader**. In a server thread pool or plugin invocation, the context loader might not be the loader you intended; the result can be missing providers, picking up an unwanted provider, or pinning an old loader.

### 6.2. ServiceLoader Also Has a Lifecycle and Cache

`ServiceLoader` loads providers **lazily** and caches discovered/instantiated providers. `reload()` clears the provider cache so a new iteration rediscovers providers, yet:

- `reload()` **is not** a plugin-closing operation.
- It does not automatically close `URLClassLoader`.
- It does not terminate executors/callbacks.
- It does not prove classes have been unloaded.
- It does not guarantee application code using old provider objects has dropped references.
- A `ServiceLoader` instance **is not thread-safe** for unsynchronized sharing among concurrent callers.

To upgrade a plugin, the usual design is **new session + new loader**, rather than just calling `reload` on the old ServiceLoader and hoping the JVM replaces already-loaded class definitions.

### 6.3. Discovery Errors Can Break Loading

If the `META-INF/services` file is misnamed, a provider does not implement the host-owned API, lacks a constructor, its constructor throws, or dependencies are incompatible, `ServiceLoader` can throw `ServiceConfigurationError` during iteration.

Therefore, discovery must sit inside the `LOADING` lifecycle with rollback/cleanup:

```text
CREATE_LOADER
    |
    v
DISCOVER_PROVIDER
    |
    +--- ServiceConfigurationError ---> FAIL_LOAD + cleanup
    |
    v
VALIDATE_METADATA + API_VERSION
    |
    v
START_PLUGIN
```

Do not catch all errors and proceed to treat the plugin as ready.

### 6.4. ServiceLoader Can Discover Providers from the Parent

`ServiceLoader.load(S, pluginLoader)` does not mean “only the plugin JAR and strictly no parent.” Resource/class lookup through the loader has delegation; if the host classpath also advertises the same service, a provider from the parent can be found. If required to select only providers belonging to A, check **plugin ID, artifact provenance, `provider.type().getClassLoader()`**, class name, metadata, and discovery policy; do not rely blindly on the loader argument.

## 7. Thread Context Class Loader (TCCL)

Some libraries use:

```java
Thread.currentThread().getContextClassLoader()
```

to find services, resources, or implementation classes. The host may need to **temporarily set TCCL** to the plugin loader during a plugin call scope so those libraries locate the right provider.

Safe pattern:

```java
Thread thread = Thread.currentThread();
ClassLoader old = thread.getContextClassLoader();
try {
    thread.setContextClassLoader(pluginLoader);
    // Call plugin code or library using TCCL.
    invokePlugin();
} finally {
    thread.setContextClassLoader(old);
}
```

This is a **non-standalone illustrative snippet**, with `pluginLoader` and `invokePlugin` defined by the application. What is essential is that `finally` restores **the exact previous value**, rather than defaulting to the system loader.

### 7.1. Why Is Forgetting to Restore TCCL Dangerous?

Thread pools reuse workers. If an invocation of A sets TCCL to loader A without restoring it, a subsequent task of B or the host can:

- Discover the wrong provider.
- Resolve resources from A.
- Accidentally retain a reference to loader A after A is disabled.
- Spawn new threads inheriting an incorrect context loader in cases where TCCL is inherited.
- Fail to unload A because the worker stays alive and holds A in its context loader.

**TCCL is thread state, not a global variable safe for every request.**

### 7.2. New Threads Created by the Plugin

If a plugin creates threads itself, it must manage their lifecycle. A new `Thread` can inherit the context class loader of the creating thread; hence that thread can retain the plugin loader even after plugin code has “stopped.”

A thread factory and executor policy are required, naming threads, tracking live tasks, blocking new task creation while stopping, and restoring/setting context properly. On shutdown, ensure threads actually terminate or cancellation is handled.

### 7.3. Async Invocation Needs Its Own Ownership

If the host submits a `Runnable` from plugin A into a shared executor, **restoring TCCL on the submitting thread does not change the worker's TCCL at execution time**. The host needs a wrapper running on the worker:

```java
Runnable wrapped = () -> {
    Thread t = Thread.currentThread();
    ClassLoader before = t.getContextClassLoader();
    try {
        t.setContextClassLoader(pluginLoader);
        pluginTask.run();
    } finally {
        t.setContextClassLoader(before);
    }
};
```

This is an illustrative snippet with `pluginLoader` and `pluginTask` already declared. The wrapper should combine an **in-flight counter/lease**, check that the session is still ACTIVE, and handle exceptions/cancellation. Merely changing TCCL without scope management still lets the host close the loader before the worker finishes.

## 8. ClassLoader.close(): Closing Resource Sources, Not Immediately Unloading Classes

`URLClassLoader` implements `Closeable` and has `close()` (API since Java 7).

When `close()` is called:

- The loader can no longer be used to find/define **new classes or resources** from sources owned by the loader.
- Files/JAR handles opened by the loader are closed per API rules.
- Classes/resources of the **parent** can still be found via delegation.
- **Already-loaded classes** can continue to be used normally.
- `close()` **does not stop threads**, nor call `Plugin.close()` on your behalf.
- `close()` **does not guarantee immediate class unloading/GC**.
- If another thread is loading a class **during close**, the result is not strictly defined; quiesce first.

Thus simply calling:

```java
pluginLoader.close();
```

**is insufficient** to unload a running plugin.

### 8.1. Conditions Giving the Loader a Chance to Be GC'd

For an old plugin loader to become **eligible for garbage collection**, strong references holding it or its Classes/instances must be removed. Very common holding sources:

- Host static registry keeping the old `Plugin` instance.
- Callback/listener on the host event bus referencing a plugin-owned lambda class.
- `ServiceLoader` cache retaining providers.
- `Thread`/executor/scheduled task still executing plugin code.
- Worker `Thread.contextClassLoader` still pointing to the plugin loader.
- Host worker `ThreadLocal` retaining a plugin object/class.
- Cached Java reflection `Method`, `Constructor`, `Class<?>`, or `MethodHandle` from the plugin.
- Global cache/logging/metrics/JDBC driver registry holding a reference to a plugin-specific object.
- Unclosed plugin resources, native libraries/JNI retaining state.
- Futures/completion callbacks, queues, timers, reactive subscriptions holding plugin closures.
- A `ModuleLayer`/service provider list held by the host.

Do not claim `System.gc()` guarantees unloading a plugin. GC and class unloading are runtime decisions; tests should observe **reduction in live sessions/resources** and use profiling/heap dumps when needed, instead of asserting immediate GC.

### 8.2. Why Can Using a Class Succeed After the Loader Closed?

A class defined before `close` remains a valid `Class<?>` and loaded methods can continue executing. Therefore, the complete example intentionally **invokes a live instance after both loaders have closed** and verifies it still returns a result.

This does not contradict the Javadoc: `close` stops looking up new classes/resources from the loader; it **does not revoke existing code**. It is the plugin lifecycle itself that must block new calls to a stopped instance.

### 8.3. Do Not Close Another Plugin's Loader

A host-owned `URLClassLoader` can be the class source for multiple providers within **the same plugin session**. Plugin instance A must not close the loader itself if provider A2 still uses it. The host manages the scope containing all providers.

Do not create one loader per provider if providers in **one plugin artifact** genuinely need to share static state and private types. The appropriate unit of separation is the **plugin session/generation**, not an arbitrary individual class.

## 9. Verifiable Plugin Lifecycle

A sample state machine:

```text
DISCOVERED
    |
    v
VALIDATED  -- manifest/checksum/API version/dependencies
    |
    v
LOADING    -- create loader, find providers, initialize state
    |
    v
ACTIVE     -- accept invocations / register callbacks
    |
    v
QUIESCING  -- block new work, signal cancellation, wait in-flight
    |
    v
STOPPED    -- plugin closes its resources, listeners unregistered
    |
    v
CLOSED     -- host closes loader, clears registries/caches
```

If a `VALIDATED` or `LOADING` phase fails, the host must move the session to `FAILED`, clean up created resources, and not publish the plugin as ACTIVE.

### 9.1. Distinguishing “Stop” and “Loader Close”

- **stop plugin:** notify the plugin not to accept new work, cancel listeners, stop threads, close its sockets/files, drain existing jobs per policy.
- **close loader:** host releases loader files/URLs once code needs no further loading.
- **unload classes:** JVM decides when the loader and all associated classes/instances are no longer reachable; not a method in the plugin manager.

Name states/metrics clearly so `loader.close()==success` is not mistaken for the plugin being completely clean.

### 9.2. Safe Stop Sequence

A reasonable procedure:

1. Atomically transition the session from `ACTIVE` to `QUIESCING`; block new calls/plugin tasks.
2. Remove the plugin from the registry serving new traffic; retain the session object long enough to clean up.
3. Stop timers/job schedulers; cancel registrations and callbacks on the host event bus.
4. Signal cancel/stop, await in-flight invocations and background tasks with a **deadline**.
5. Call `plugin.stop()/close()` per contract; the plugin releases resources it owns.
6. Deregister from libraries using the context loader, close remaining open streams and resources.
7. Restore TCCL on worker scopes orchestrated by the host; do not leave plugin TCCL permanently on the pool.
8. Close ServiceLoader scope, clear strong references/caches (ServiceLoader is not Closeable).
9. Close `URLClassLoader` via TWR or host-managed `close()`, recording IOException if any.
10. Remove the session from the active map/registry and publish the CLOSED state; monitor resources to detect leaks.

Not every system must have the exact steps in the exact order, yet the invariant to preserve is **no remaining activity needing the loader anew, no worker loading classes, and no unnecessary references retaining the plugin** before considering stopping complete.

### 9.3. Stop Should Not Hold a Global Lock While Running Plugin Code

Plugin `stop()` can be slow or call back into the host. If the host holds the lock of the **entire plugin registry** while calling `stop`, it easily causes deadlock or stalls all other plugins.

Transition states/gates thread-safely, then invoke lifecycle callbacks outside critical sections using timeouts/cancellation. If stop fails, report a clear state (e.g., `STOP_FAILED`/`LEAK_SUSPECTED`) rather than pretending it is safely CLOSED.

### 9.4. One Plugin Can Contain Multiple Providers

If A's artifact registers three service providers, the host must decide whether they share a lifecycle or have separate provider owners. With one loader belonging to one plugin generation, the host is usually responsible for stopping **all providers** before closing the loader. Do not use the success of one provider's close to conclude all providers have been cleaned up.

## 10. Java 17 Demo: Two Loaders, One API, Same Plugin Name

The complete program **`demo.host.PluginLoaderOwnershipDemo`** illustrates:

1. The host defines the `Greeting` interface **once** under the application loader.
2. The host uses `JavaCompiler` (standard JDK API) to compile plugin source **in a temporary directory passed by the runner**.
3. Plugin implementation `plugins.GreeterPlugin` implements **host-owned** `Greeting`.
4. The host creates **two different `URLClassLoader`s** (A and B), sharing the host loader as parent.
5. Both loaders return **the exact same `Greeting.class`**, while `plugins.GreeterPlugin` of A and B have **distinct Class identities**.
6. The host loader does not see the plugin implementation (because the implementation is not on the host classpath).
7. `ServiceLoader.load(Greeting.class, loaderA/loaderB)` finds the right provider per loader.
8. The host temporarily uses TCCL A to call the `ServiceLoader.load(Greeting.class)` overload, then restores TCCL.
9. Loader A reads a resource residing solely inside the plugin root.
10. The host calls `close()` on plugin instance A; the plugin rejects new `greet` calls.
11. Once the URLClassLoaders have closed, the already-loaded instance B can still run — proving **closing the loader does not automatically stop loaded code**.
12. Compiles both host and provider with `--release 17 -Xlint:all -Werror`, needing no external libraries or database.

### 10.1. Created Directory Structure

Host file belongs to package `demo.host`:

```text
temporary-directory/
  demo/host/PluginLoaderOwnershipDemo.java
  demo/host/PluginLoaderOwnershipDemo.class
  demo/host/PluginLoaderOwnershipDemo$Greeting.class
  ...
  plugin-content/
    plugins/GreeterPlugin.java
    plugins/GreeterPlugin.class
    META-INF/services/demo.host.PluginLoaderOwnershipDemo$Greeting
    config/plugin.txt
```

File `META-INF/services/...$Greeting` is generated from `Greeting.class.getName()`, so the binary name is exact. **This is a classpath-based example**, without `module-info.java`; JPMS will be explained separately.

### 10.2. Full Code: demo/host/PluginLoaderOwnershipDemo.java

```java
package demo.host;

import java.io.InputStream;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Locale;
import java.util.ServiceLoader;
import javax.tools.JavaCompiler;
import javax.tools.StandardJavaFileManager;
import javax.tools.ToolProvider;

public final class PluginLoaderOwnershipDemo {
    public interface Greeting extends AutoCloseable {
        String greet(String name);
        @Override void close();
    }

    private static void check(boolean ok, String reason) {
        if (!ok) throw new AssertionError(reason);
    }

    private static void compilePlugin(Path root) throws Exception {
        Path source = root.resolve("plugins/GreeterPlugin.java");
        Files.createDirectories(source.getParent());
        String body = """
                package plugins;
                public final class GreeterPlugin
                        implements demo.host.PluginLoaderOwnershipDemo.Greeting {
                    private boolean running = true;
                    public GreeterPlugin() {}
                    @Override public String greet(String name) {
                        if (!running) throw new IllegalStateException("stopped");
                        return "hi " + name;
                    }
                    @Override public void close() {
                        running = false;
                    }
                }
                """;
        Files.writeString(source, body, StandardCharsets.UTF_8);
        Path services = root.resolve("META-INF/services")
                .resolve(Greeting.class.getName());
        Files.createDirectories(services.getParent());
        Files.writeString(services, "plugins.GreeterPlugin\n",
                StandardCharsets.UTF_8);
        Path config = root.resolve("config/plugin.txt");
        Files.createDirectories(config.getParent());
        Files.writeString(config, "plugin-owned", StandardCharsets.UTF_8);

        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        check(compiler != null, "Requires full JDK");
        try (StandardJavaFileManager fm = compiler.getStandardFileManager(
                null, Locale.ROOT, StandardCharsets.UTF_8)) {
            var units = fm.getJavaFileObjects(source.toFile());
            var options = List.of("--release", "17", "-encoding", "UTF-8",
                    "-Xlint:all", "-Werror", "-classpath",
                    System.getProperty("java.class.path"),
                    "-d", root.toString());
            boolean compiled = Boolean.TRUE.equals(compiler.getTask(
                    null, fm, null, options, null, units).call());
            check(compiled, "Cannot compile plugin provider");
        }
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 1, "Pass a plugin output directory");
        Path pluginRoot = Path.of(args[0]);
        compilePlugin(pluginRoot);
        System.out.println("plugin compiled = true");

        ClassLoader host = PluginLoaderOwnershipDemo.class.getClassLoader();
        ClassLoader oldContext =
                Thread.currentThread().getContextClassLoader();
        URL url = pluginRoot.toUri().toURL();
        Greeting loadedBeforeClose;

        try (URLClassLoader a =
                     new URLClassLoader(new URL[] {url}, host);
             URLClassLoader b =
                     new URLClassLoader(new URL[] {url}, host)) {
            check(a.loadClass(Greeting.class.getName()) == Greeting.class
                    && b.loadClass(Greeting.class.getName()) == Greeting.class,
                    "API contract must be host-owned");
            System.out.println("shared host contract = true");

            Class<?> ca =
                    Class.forName("plugins.GreeterPlugin", true, a);
            Class<?> cb =
                    Class.forName("plugins.GreeterPlugin", true, b);
            check(ca != cb && ca.getName().equals(cb.getName())
                    && ca.getClassLoader() == a
                    && cb.getClassLoader() == b
                    && !ca.isAssignableFrom(cb), "loader identity");
            System.out.println(
                    "same plugin name has distinct classes = true");

            boolean parentCannotLoad = false;
            try {
                Class.forName("plugins.GreeterPlugin", false, host);
            } catch (ClassNotFoundException expected) {
                parentCannotLoad = true;
            }
            check(parentCannotLoad,
                    "host should not own implementation");
            System.out.println(
                    "parent cannot load implementation = true");

            Greeting ga = ServiceLoader.load(Greeting.class, a)
                    .findFirst().orElseThrow();
            Greeting gb = ServiceLoader.load(Greeting.class, b)
                    .findFirst().orElseThrow();
            check(ga.getClass() == ca && gb.getClass() == cb
                    && "hi Ada".equals(ga.greet("Ada"))
                    && "hi Bob".equals(gb.greet("Bob")),
                    "ServiceLoader provider discovery");
            System.out.println(
                    "ServiceLoader per-loader lookup = PASS");

            try {
                Thread.currentThread().setContextClassLoader(a);
                Greeting viaContext = ServiceLoader.load(Greeting.class)
                        .findFirst().orElseThrow();
                check(viaContext.getClass() == ca,
                        "context loader provider mismatch");
            } finally {
                Thread.currentThread().setContextClassLoader(oldContext);
            }
            check(Thread.currentThread().getContextClassLoader()
                            == oldContext, "TCCL was not restored");
            System.out.println("context loader restored = true");

            try (InputStream data =
                         a.getResourceAsStream("config/plugin.txt")) {
                check(data != null,
                        "plugin resource was not found");
                check("plugin-owned".equals(new String(
                        data.readAllBytes(), StandardCharsets.UTF_8)),
                        "plugin resource mismatch");
            }
            System.out.println("plugin resource read = true");

            ga.close();
            boolean rejected = false;
            try {
                ga.greet("Ada");
            } catch (IllegalStateException expected) {
                rejected = true;
            }
            check(rejected, "plugin stop contract not enforced");
            System.out.println("plugin stop enforced = true");

            loadedBeforeClose = gb;
        } finally {
            Thread.currentThread().setContextClassLoader(oldContext);
        }

        check("hi Bob".equals(loadedBeforeClose.greet("Bob")),
                "loaded class still callable after loader close");
        loadedBeforeClose.close();
        System.out.println(
                "closing loader does not stop loaded code = true");
        System.out.println("checks = PASS");
    }
}
```

### 10.3. Compile and Run Commands

The program requires **full JDK 17+** because it uses `ToolProvider.getSystemJavaCompiler()`. If only a runtime image missing the compiler is available, pre-compile plugins as a build/deployment step rather than dynamic compiling at runtime.

Example in a terminal inside a temporary directory dedicated to the demo:

```bash
javac --release 17 -Xlint:all -Werror -encoding UTF-8 -d . demo/host/PluginLoaderOwnershipDemo.java
java -cp . demo.host.PluginLoaderOwnershipDemo plugin-content
```

On Windows/PowerShell, the `javac` and `java` commands are similar; run inside a temporary directory without `plugin-content` on the **host classpath**. `-d .` creates the corresponding package directories, and the program compiles the plugin file into `plugin-content` itself.

**Exact stdout of an actual run with Java 17:**

```text
plugin compiled = true
shared host contract = true
same plugin name has distinct classes = true
parent cannot load implementation = true
ServiceLoader per-loader lookup = PASS
context loader restored = true
plugin resource read = true
plugin stop enforced = true
closing loader does not stop loaded code = true
checks = PASS
```

**Tested with** `javac --release 17 -Xlint:all -Werror` for both host and provider; zero warnings, all assertions PASS. The program writes plugin source and class inside the specified directory. To clean up the demo, exit the program and delete **only the temporary directory you created**; do not delete your project or directories holding real data.

### 10.4. Why Does the Service API Use a Nested Interface?

`Greeting` is a public nested interface of the host class. The host and both plugin loaders share the exact same `Greeting.class` via parent delegation.

`ServiceLoader` Javadoc requires the classpath configuration file to be named after the service's **binary name**. A nested interface has a binary name of the form:

```text
demo.host.PluginLoaderOwnershipDemo$Greeting
```

Using `Greeting.class.getName()` avoids confusing it with the canonical name that has a dot between outer and inner classes. Nothing special prevents a plugin implementation class from implementing a public nested interface.

In a larger product, extract `Greeting` into `app.api.Greeting` in an explicit API artifact rather than a nested interface inside the main class.

### 10.5. Why Do Two Loaders with the Same Classpath Have Different Class Identities?

They are **two URLClassLoader instances**. Each loader defines `plugins.GreeterPlugin` from `plugin-content` itself; `Class.forName(...,true,a)` and `Class.forName(...,true,b)` return two different `Class<?>` objects despite the identical binary name.

This directly demonstrates how the same plugin artifact can have **two independent generations**, while both still share the host API.

### 10.6. Why Can Plugin Instance B Still Be Called After loader.close?

Because closing a loader **does not unload classes already defined by the JVM**. This is important behavior to recognize for lifecycle design.

In the demo, B still has a reference in `loadedBeforeClose` so the class/instance stays alive; that is **intentional to prove the limitation**. Production needing to unload A/B must **stop accepting new calls, stop instances, and drop references**, not just close `URLClassLoader`.

### 10.7. Why Must the Plugin Provider Have a Public Constructor?

In classpath service configuration, a provider must have a public no-args constructor and implement the shared service. `GreeterPlugin` in the demo meets this requirement. `ServiceLoader` instantiates lazily and does not run the constructor when the host merely creates a `URLClassLoader`.

Do not assume every plugin JAR is safe just because ServiceLoader found a provider of the right type: constructors/static initializers are also **arbitrary executable code** and must fall within a proper trust model.

### 10.8. Why Is try-with-resources Only for URLClassLoader?

`URLClassLoader` has `close()`, so the host uses TWR. `ServiceLoader` **is not AutoCloseable**; it retains a provider cache and requires **dropping references**, not calling `close()` on ServiceLoader.

In the lesson, the provider has `Greeting extends AutoCloseable` and the host calls `ga.close()`/`loadedBeforeClose.close()` separately. These are two distinct lifecycles: the plugin instance stops first, and closing the loader releases JAR handles.

### 10.9. Reliability of Stdout

The program uses invariants independent of timing or scheduling:

- Same parent means same API class.
- Two separate defining loaders create distinct class identities.
- ServiceLoader is passed an explicit loader.
- TCCL is set and then restored in finally.
- Resources and plugin instances have clear lifecycles.
- Closing the loader does not automatically destroy already-loaded objects.

There is no assumption that class unloading completed or that `System.gc()` is synchronous with the code. The demo also **intentionally** avoids using legacy security management APIs.

## 11. Hot Reload and Upgrading a Plugin Without Affecting Other Plugins

To update plugin A from v1 to v2, each release must be treated as a **new generation/session**.

A safe strategy:

```text
ACTIVE(A@v1)
       |
       +-- load A@v2 with a new loader
       |     |
       |     +-- validate artifact, ABI, dependencies
       |     +-- create loader A2, discover, start
       |
       +-- atomic switch routing A -> A2
       |
       +-- A1 QUIESCING: stop accepting calls
       +-- await callbacks/tasks or cancel with deadline
       +-- A1.stop / close resources
       +-- remove A1 from registries / provider caches
       +-- URLClassLoader A1.close
       +-- drop strong references to A1
```

Do not overwrite `plugin-a.jar` currently used by loader A1 and expect the JVM to replace class definitions in that loader. Already-defined classes do not automatically turn into the new implementation when the source file changes.

### 11.1. Hot Reload Needs Atomic State Transition Management

If thread T1 just fetched provider A1 from the registry while host T2 already switched routing to A2 and began closing loader A1, T1 may still be about to call A1. Hence **merely swapping a map entry is not enough**.

Use a session **lease/in-flight counter**, reference-holding scope, or synchronized state gate:

- Caller acquires a **lease** while the session is ACTIVE.
- Switching routing ensures new callers only get A2.
- The host waits for A1 to reach **in-flight == 0** before closing.
- Timeout leads to an explicit cancel/force-stop policy, rather than silently continuing.

### 11.2. ABI Versioning

Questions to answer:

- Which host API version does the plugin declare it supports?
- How does the host preserve compatibility when adding methods to interfaces?
- Do DTOs/schemas preserve backward compatibility?
- What minimum Java version might the plugin require?
- Does the plugin's dependency graph overlap packages with the host API?
- Are metadata/plugin IDs and code signatures verified?

A `NoSuchMethodError` or `AbstractMethodError` when loading a plugin can indicate an ABI mismatch between plugin and host. Do not treat it as an ordinary business error that can be retried indefinitely.

### 11.3. Do Not Let a New Version Mutate Shared State Without a Protocol

A v2 plugin may need its own data migration. Loader ownership does not create transactions between v1/v2 plugin state. Version config/state storage, provide a migration step, and support deployment rollback if incompatible.

If unprocessed v1 jobs exist, policy must dictate whether to drain, cancel, requeue, or migrate state. Do not close the v1 loader while those jobs still carry references to v1 classes/private DTOs.

## 12. Class Loader Leaks: Points to Investigate

A plugin may have closed its URLClassLoader and still leak memory if references persist. Matrix:

| Reference-Holding Path | Why It Pins the Loader | Required Cleanup |
| --- | --- | --- |
| Host map `pluginId -> instance` | Instance class defined by plugin loader | Remove entry after quiesce |
| `ServiceLoader` cache | Caches provider instances | Drop old ServiceLoader and providers |
| Event bus listener | Plugin's listener lambda/class | Unregister listener |
| `ScheduledExecutorService` | Scheduled tasks hold plugin Runnable | Cancel futures, shutdown/await executor |
| Host worker TCCL | Thread retains ClassLoader reference | Restore after every plugin call |
| `ThreadLocal` | Long-lived worker retains plugin object | Remove on the exact execution context |
| Host static cache | Cached plugin Class/Method/MethodHandle/annotation | Clear cache per plugin generation |
| Plugin-created thread | Stack/execution object holds plugin classes | Signal stop, join with deadline |
| JDBC driver registry | Driver/plugin instance may be held by host/global registry | Deregister per provider contract/ownership |
| Logging/metrics registry | Appenders, gauges, filters, callbacks hold plugin class | Unregister/close |
| Java NIO WatchService / file channels | Open native/file resource | Close resources created by plugin |
| Native/JNI libraries | State may be process-scoped | Caution: may need process per plugin |
| Reactive subscription | Captured callback/observer | Cancel/unsubscribe |
| Loaded Class/Method reflection refs | Host retains `Class<?>`/`Method` | Do not cache beyond session lifetime |
| ModuleLayer/plugin provider registry | Layer/caches hold modules and classes | Clear session-specific refs |

### 12.1. How to Test Leaks Properly

A test should:

1. Load the plugin N times across N loaders/generations.
2. For each session, perform `start → stop → close`.
3. Assert no active jobs/listeners/registrations remain and no file handles are held.
4. Monitor heap/classloader statistics **after quiescence**, using a profiler or Java Flight Recorder/heap dump if needed.
5. Do not assert `System.gc()` definitely runs and unloads immediately.
6. Ensure the **test harness** itself does not hold strong references to plugin instances/Classes/ServiceLoaders too long.

`WeakReference<ClassLoader>` can serve as a **diagnostic aid**, but GC timing must not be turned into a deterministic production contract.

### 12.2. Memory Leaks Are Not Only Heap Size

A stuck plugin thread can also hold network sockets, file descriptors, or CPU; `URLClassLoader.close` releases some JAR file handles **and does not replace closing** every resource the plugin opened. Tests must monitor thread count, scheduled jobs, open files, registry size, and provider references.

## 13. JPMS ModuleLayer: A Modern Alternative to Classpath Loaders

Since **Java 9**, JPMS supports named modules and `ModuleLayer`. If plugins are deployed as **named modules**, the host can create a separate layer and discover service providers per module configuration.

Relevant APIs:

- `ModuleFinder.of(paths...)` locates module descriptors.
- `Configuration.resolve(...)` resolves the dependency graph.
- `ModuleLayer.defineModulesWithOneLoader(...)` creates a shared loader for modules in the layer.
- `ModuleLayer.defineModulesWithManyLoaders(...)` creates a separate loader per module in the layer.
- `ServiceLoader.load(layer, ServiceType.class)` discovers providers in a layer/ancestors.
- `module-info.java` uses `exports`, `requires`, `uses`, `provides ... with ...`.

Conceptual module diagram example:

```text
host.api module
    exports app.api

plugin.alpha module
    requires host.api
    provides app.api.Plugin with plugins.alpha.AlphaPlugin

host runtime
    uses app.api.Plugin
    discovers providers via ModuleLayer
```

This is a **diagram**, not a complete compilable `module-info.java` on its own.

### 13.1. Why Consider ModuleLayer?

- Dependency graphs are resolved by named modules.
- Exports/opens make module encapsulation explicit.
- `uses/provides` is the standard way to declare service providers in named modules.
- The host can construct layers and loader topologies around involved modules.
- Well-suited for plugin systems with clear graph/module boundaries needing multi-module support.

However, JPMS **does not become a sandbox for untrusted code**. Module boundaries are primarily about visibility/encapsulation, not replacing OS process isolation or authorization.

### 13.2. Do Not Mix Classpath and Module Path Recipes

For classpath plugins, `META-INF/services/<binaryName>` is standard. For named-module providers, the primary service declaration is in `module-info.java`; discovery follows `ServiceLoader.load(layer,service)` and the module graph.

Resources in named modules are also subject to `exports/opens` and resource lookup rules. Do not assume every `ClassLoader.getResource` in JPMS has the same visibility as a classpath JAR.

### 13.3. ModuleLayer Has No close() for the Entire Layer

`ModuleLayer` is not `AutoCloseable` in the way a classpath `URLClassLoader` is. If unloading/reloading is required, you must still manage sessions, strong references, tasks, and resource ownership. Separate **module graph lifetime**, loader instances, and plugin instances — do not look for a `layer.close()` call that handles everything automatically.

## 14. Security: A Separate Loader Is Not a Sandbox

This is a critical warning regarding **secure class loading**.

A separate `URLClassLoader` primarily separates **class namespaces and visibility via delegation**. It **does not by itself prevent** a plugin from performing filesystem I/O, network requests, permitted reflection, or spawning threads when running inside the host JVM.

In particular, **the Security Manager has been permanently disabled since JDK 24**; do not design new plugin sandboxes depending on `SecurityManager`, policy files, `System.setSecurityManager`, or `AccessController.doPrivileged` per legacy patterns. Do not promise a plugin will be restricted in privileges merely because it uses `URLClassLoader` or `ModuleLayer`.

### 14.1. For Trusted Plugins

If a plugin is published by the development team itself or a trusted vendor, running in-process can be reasonable:

- Accept only artifacts signed/verified against trusted checksums.
- Maintain an allowlist of publishers, plugin IDs, and API versions.
- Inspect dependency provenance, SBOMs, and vulnerability policies.
- Grant only necessary host capabilities.
- Manage lifecycles, timeouts, and resource budgets.
- Maintain plugin version rollback and audit trails.

These measures **reduce risk** rather than turning the plugin into a complete sandbox.

### 14.2. For Untrusted Plugins

If arbitrary users can upload JVM code and the host must prevent file/network access or memory/CPU abuse, **do not run directly inside the host JVM relying solely on ClassLoader**.

Instead consider:

- A **separate process** for the plugin with a least-privilege account/permissions.
- Container/OS sandboxing with proper filesystem/network/resource isolation.
- Explicit IPC/API contracts (gRPC/HTTP/queues), validating inputs and outputs.
- CPU/memory/time limits, cancellation, and process kill policies.
- Keeping secrets out of the plugin process when unnecessary.
- Crash isolation monitoring; a crashing plugin process should not bring down the host JVM.

A plugin can kill the JVM via `System.exit`/native code or exhaust resources; process separation is a stronger boundary than a child class loader.

### 14.3. Artifact Validation Happens Before Class Initialization

`Class.forName(name,true,loader)` can trigger class initialization. `ServiceLoader` can run provider constructors while iterating. Hence **validate artifact/trust/API metadata before activating code**; do not treat finding a class name as a completely side-effect-free step.

In the demo, `Class.forName(..., true, a)` intentionally initializes the provider, yet the demo only uses self-generated plugin sources and runs inside a host-controlled temporary directory. Do not turn this code directly into a loader for untrusted plugins.

## 15. Testing Plan for a Production Plugin Manager

| Test Group | Setup | Assertion |
| --- | --- | --- |
| API identity | One shared API, two plugin loaders | `child.loadClass(API)==API.class` |
| Implementation identity | Two loaders loading the same binary name | `ClassA != ClassB` |
| Sibling isolation | Plugin A/B classes in separate roots | B cannot resolve A's private classes directly |
| Provider discovery | Valid `META-INF/services` | `ServiceLoader.load(API,loaderA)` finds provider A |
| Malformed service file | Wrong provider name/constructor | `ServiceConfigurationError` and cleanup |
| Resource lookup | A's own resource | A reads right resource; B does not get it if policy needs isolation |
| TCCL restore | Scoped invocation fails or succeeds | Worker TCCL returns to previous value |
| Thread pool reuse | Run A then B on one worker | B no longer has loader A as context |
| Close lifecycle | Stop then loader close | Accepts no new work, files/streams released |
| Already-loaded code | Keep instance after loader close | Can run; do not treat close as stop |
| Hot reload | Load v1 and v2 with different loaders | Traffic switches, in-flight drained, version correct |
| Shared dependencies | Parent-owned API/DTO | No ClassCast/LinkageError from duplicate ABI |
| Conflicting private libs | A/B need different versions | Class lookup design does not accidentally use one version |
| Cache cleanup | Listener, service cache, method handle registry | No references remaining to old generation |
| Module compatibility | Named modules + ModuleLayer | Dependency graph exports/uses/provides correct |
| Trust boundary | Untrusted plugin artifact | Process isolation or proper policy, not ClassLoader sandbox |
| Java version mismatch | Plugin compiled for newer JDK than runtime | Clear `UnsupportedClassVersionError`, no retry |
| Permission/code errors | Plugin static initializer/constructor throws | Do not publish plugin as ACTIVE |
| Concurrent unload | Invocation running | Quiesce + lease/deadline before close |
| Runtime metrics | Load and stop multiple times | Thread/job/registration counts return to baseline |

### 15.1. Unit Tests and Integration Tests Differ

**Unit tests** can use a `URLClassLoader` containing small class files to test `Class` identity, SPI providers, TCCL, and the state machine.

**Integration tests** must use real plugin JARs in a production-like environment with:

- Real dependencies and `Class-Path` manifests.
- Opening/closing JAR files on Windows/Linux.
- Logging frameworks, scheduled jobs, and JDBC drivers if plugins use them.
- Runtime module access/JDK versions.
- Concurrency between load/unload and traffic.
- Memory profiling across multiple generations.
- Operational error classification: `ClassNotFoundException`, `NoClassDefFoundError`, `ServiceConfigurationError`, `LinkageError`, `UnsupportedClassVersionError`, `IllegalAccessError`, `ExceptionInInitializerError`.

Do not write a unit test that always PASSes and conclude every dependency version can be isolated properly; classpath/module graph integration bugs must be tested separately.

### 15.2. Assertions to Avoid

- “After `close()`, every already-loaded instance must throw.” **False.**
- “After `System.gc()`, the class loader definitely disappears immediately.” **False.**
- “Two classes with the same binary name can be cast.” **False if defining loaders differ.**
- “A `ServiceLoader.reload()` suffices to hot swap loaded code.” **False.**
- “A separate ClassLoader prevents a plugin from accessing sensitive data.” **Not a sandbox.**
- “TCCL is a request property so it auto-restores.” **False; it is thread state.**
- “`ClassLoader.close` is always called automatically upon provider.close.” **No such relationship exists.**
- “Parent-first guarantees all plugin private dependencies are independent.” **Not when the parent has already defined the same binary name.**
- “Named modules always unload alongside the ModuleLayer object.” **No such commitment exists.**

## 16. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Putting host API in both host and child-first plugin | Duplicate class identity, `ClassCastException` | Parent-owned shared API |
| One global loader loading all plugins | Dependency collisions, hard to unload individually | One loader/session or layer per need |
| One loader per provider when same plugin must share state | Unwanted split of class identity and static state | Use a sensible plugin generation loader |
| Treating `URLClassLoader.close` as instant unload | Threads/classes remain active | Lifecycle stop + drop refs |
| Letting plugin close parent loader | Breaks host and other plugins | Host owns loader lifetime |
| Not calling plugin.stop when closing loader | Tasks/callbacks keep running | Quiesce and stop before close |
| Forgetting to unregister event listener | Host registry pins plugin class | Unregister via token/handle |
| Forgetting to restore TCCL | Plugin loader retained by thread pool | try/finally around invocation |
| Calling `ServiceLoader.load(S)` on arbitrary worker | Discovery depends on random TCCL | `load(S,explicitLoader)` when loader is known |
| Using ServiceLoader as a thread-safe registry | Races/unexpected caches | Use per contract and guard concurrency |
| Thinking `ServiceLoader.reload` closes providers | Provider/loader refs stay alive | Stop/close/drop refs separately |
| Putting plugin types in host global cache | Class loader memory leak | Per-generation cache and cleanup |
| Keeping static singleton in parent pointing to plugin | Old loader not collectible | Release references |
| Choosing null parent for sandbox | Fails to guarantee API visibility/security | Choose API parent + process security |
| Unbounded child-first | Duplicate API/JDK libs, linkage errors | Parent-first with explicit allowlist |
| Not tracking plugin ID/version | Hot reload uses wrong generation | Session key tied to version/generation |
| Closing loader while another thread loads | Undefined load result | Quiesce + in-flight wait |
| Measuring only heap, not threads/files | Non-heap leaks | Track all resources |
| Requiring `System.gc` in tests | Flaky, non-contractual tests | Leak profiling, resource invariants |
| Running arbitrary plugin in JVM trusting loader isolation | Security exposure | Process/container sandbox |
| Using SecurityManager as a new sandbox | API disabled in JDK 24+ | OS/process isolation |
| Dropping loader while retaining ServiceLoader providers | Provider cache still holds refs | Clear registries/strong refs |
| Loading plugin from unchecked URL | Supply-chain/network risk | Validate artifact/signature/hash |
| Confusing module encapsulation with a sandbox | Does not restrict all I/O/process privileges | Authorization and OS isolation |
| Using plugin private classes in host DTOs | ABI coupling, hard to reload | Shared DTO or neutral serialization |
| Not testing two versions concurrently | Undetected version collisions | Multi-generation tests |
| Not rolling back on ServiceLoader error | Half-loaded session | Fail-load cleanup |
| Not cancelling futures on stop | Callbacks retain loader | Cancel/drain futures |
| Not bounding plugin constructor/start | Load hangs, startup blocked | Timeouts/policy; untrusted needs process isolation |

## 17. Self-Practice Exercises with Answers

### Exercise 1 — Who Owns the Plugin API?

A plugin implements `app.api.Plugin`. Should this interface be loaded by the host loader or each plugin's loader?

**Answer:** It should be the **host/shared API loader**. If each plugin defines its own copy of the API, host and plugin can end up with two different class identities.

### Exercise 2 — Class Identity

Two loaders A and B both load `plugins.X` from the same JAR file. Is `A.loadClass("plugins.X")==B.loadClass("plugins.X")` necessarily true?

**Answer:** No. If A and B both define that class themselves, they are distinct `Class<?>` objects despite having the same binary name.

### Exercise 3 — Same API

Why can instances from loaders A and B still be cast to the host's `app.api.Plugin`?

**Answer:** Because both loaders **delegate the host API** to the same parent `Class<?>`, so both implement the exact same runtime interface identity.

### Exercise 4 — Parent-First

With `new URLClassLoader(urls,hostLoader)`, when the parent already has the requested class, which class takes precedence?

**Answer:** Parent-first by default. The child only searches itself when the parent cannot resolve the request.

### Exercise 5 — Null Parent

Is `URLClassLoader(urls,null)` a safe I/O-restricting sandbox?

**Answer:** No. It changes the delegation topology and can lose visibility of platform/host APIs, without creating an OS security boundary.

### Exercise 6 — Private Dependencies

Plugins A and B need two different versions of the same dependency. Is sharing one loader for both a good idea?

**Answer:** Usually not. Use generation-scoped loaders and control dependency lookup, or an appropriate module/classpath design.

### Exercise 7 — Child-First

Why should you not use child-first for all packages?

**Answer:** A plugin can define duplicate shared APIs and host dependencies, causing incompatible class identities and linkage errors. Parent-first for host APIs, selective child-first only when genuinely needed.

### Exercise 8 — ServiceLoader

The host has plugin loader A. Should it use `ServiceLoader.load(Api.class,A)` or the no-loader overload if discovery specifically from A is desired?

**Answer:** Prefer the overload passing an **explicit loader**. The single-argument overload uses the running thread's TCCL.

### Exercise 9 — Service File

For nested interface `com.example.Host$Plugin`, should the SPI resource name on the classpath use the canonical name or the binary name?

**Answer:** Binary name: `META-INF/services/com.example.Host$Plugin`.

### Exercise 10 — reload

Does calling `ServiceLoader.reload()` unload classes or close old instances/`URLClassLoader`s?

**Answer:** No. It clears the ServiceLoader's provider cache; it does not perform lifecycle cleanup.

### Exercise 11 — TCCL

Why must TCCL be restored in `finally`?

**Answer:** Worker threads are reused; if not restored, another task could use the wrong provider/loader and keep the old plugin loader alive.

### Exercise 12 — Plugin Threads

A plugin creates an executor and does not shut it down on stop. What is the consequence?

**Answer:** Threads/tasks can continue running, holding references to plugin classes/loader and consuming resources. The plugin owner must shutdown/cancel/await with a deadline.

### Exercise 13 — Loader Close

Does `URLClassLoader.close()` automatically stop methods of already-loaded classes from continuing to run?

**Answer:** No. Already-loaded classes/instances can still be used.

### Exercise 14 — GC

The host closes the loader and calls `System.gc()`. Is the class guaranteed to be unloaded?

**Answer:** No. Reachable references must be gone and GC class unloading depends on the runtime; there is no synchronous guarantee.

### Exercise 15 — Resource Stream

A plugin loader opens a resource from a JAR. Who should ensure the read stream is closed?

**Answer:** The code opening the stream must use TWR/close in the right scope. The host must also close the loader when the plugin session ends.

### Exercise 16 — Event Bus

Plugin A registers a listener on the host bus; later the host closes loader A without unregistering the listener. What happens?

**Answer:** The registry still holds A's listener/class object, which can leak the loader and continue invoking the disabled plugin. It must be unregistered.

### Exercise 17 — MethodHandle Cache

The host caches a `MethodHandle` to a plugin method in a static field. Can it prevent the old loader from being collectible?

**Answer:** Yes. MethodHandles can retain target classes/objects. Cache per generation and clear when the session stops.

### Exercise 18 — Reload

The host just switched routing from A@v1 to A@v2. Can A@v1 be closed immediately while an invocation is still running?

**Answer:** Not safe. In-flight tracking/leases, quiesce, stop, then close per protocol are required.

### Exercise 19 — ServiceLoader Errors

A provider class does not implement the shared API or its constructor throws an error. What error can discovery throw?

**Answer:** `ServiceConfigurationError`. The loader session must be marked FAILED and cleaned up.

### Exercise 20 — Security

If a plugin is code uploaded by an arbitrary user, is using a separate loader enough to block file/network access?

**Answer:** No. Process/OS/container isolation and capability restrictions must be designed.

### Exercise 21 — Modern JDK

Should a new plugin sandbox be designed around `SecurityManager` for JDK 24+?

**Answer:** No. It has been permanently disabled. Isolation outside the JVM is needed.

### Exercise 22 — ModuleLayer

Since which Java version can `ModuleLayer` be used in plugin systems?

**Answer:** Java 9+; using module graphs, `ModuleFinder`, `Configuration`, and `ServiceLoader.load(layer,service)` depending on architecture.

### Exercise 23 — Named Module Provider

How should a service provider of a named module be declared?

**Answer:** `provides ... with ...` in `module-info.java`, and the consumer typically has `uses ...`. Classpath discovery cannot simply be applied directly in all scenarios.

### Exercise 24 — Connection Ownership

A plugin borrows a connection from a host-owned pool. Can the plugin shut down the whole pool on stop?

**Answer:** No. It must return/close **the logical connection it borrowed** per contract, not close shared resources owned by the host.

### Exercise 25 — API DTO

Why should `plugins.PrivateCustomer` not be returned directly across the host API?

**Answer:** The host becomes coupled to a type defined by the plugin loader, complicating reload/ABI and pinning the loader. Convert through a shared DTO/neutral representation.

### Exercise 26 — TCCL and Async

The host sets TCCL on the submitting thread and submits a runnable to a pool. Is the task on the worker guaranteed to have the right TCCL?

**Answer:** No. The worker has its own TCCL; if context must be set, wrap execution on the worker and restore in finally.

### Exercise 27 — ServiceLoader Cache

The host keeps a `ServiceLoader` instance in a static field after unloading a plugin. What is the impact?

**Answer:** The cache can retain providers and class loader references; the ServiceLoader's lifetime must be managed per session.

### Exercise 28 — Duplicate Dependency Class

The parent loader already has `lib.Json` v1, and the plugin has `lib.Json` v2. With parent-first, which copy does the plugin use if the parent can resolve `lib.Json`?

**Answer:** The parent's copy. If the plugin needs v2, topology/namespaces must be adjusted by design rather than assuming URLClassLoader isolates every dependency.

### Exercise 29 — Load Failure Cleanup

`ServiceLoader` throws during LOADING after a resource was successfully opened. Should the plugin be published ACTIVE hoping the error goes away?

**Answer:** No. Transition to FAILED, close created resources/loaders, and report the error clearly.

### Exercise 30 — Class Name for Debugging

Is logging only `type.getName()` enough to distinguish two classes with the same name under A and B?

**Answer:** No. Log defining `ClassLoader`, origin/generation/plugin ID, and class identity.

## 18. Implementation Checklist

- [ ] Identified the **host** as owner of the plugin manager and loader lifecycle.
- [ ] Clearly separated shared API/SPI into a host-governed artifact/module.
- [ ] Boundary DTOs/exceptions/events belong to the shared contract.
- [ ] Host API copies are not packaged inside plugin-private loaders.
- [ ] Established plugin ID, version, and generation/session identity.
- [ ] Decided on one loader/layer for the appropriate plugin unit.
- [ ] Defaulted to parent-first for host APIs, avoiding global child-first.
- [ ] Established a dependency version/collision policy and multi-plugin tests.
- [ ] Understood class identity consists of binary name **and defining loader**.
- [ ] Distinguished requesting loader from defining loader.
- [ ] Used `ServiceLoader.load(service, explicitLoader)` when scope is known.
- [ ] If using classpath SPI, created proper UTF-8 `META-INF/services/<binaryName>`.
- [ ] Did not rely on `ServiceLoader.reload` as lifecycle stop/unload.
- [ ] Did not use one ServiceLoader instance across multiple threads unsynchronized.
- [ ] Handled `ServiceConfigurationError` discovery errors and rolled back LOADING.
- [ ] TCCL is set per scope and **restored in finally**.
- [ ] Async callbacks/workers have context wrappers and leases if needed.
- [ ] Plugin stop blocks new jobs and drains/cancels in-flight work with a deadline.
- [ ] Called plugin `stop/close` before the host closes the loader.
- [ ] Unregistered listeners, callbacks, metrics, subscriptions, and caches.
- [ ] Shut down executors/threads per proper ownership.
- [ ] Cleaned up ThreadLocals and references retaining classes/plugin instances.
- [ ] Host closes `URLClassLoader` after quiescing.
- [ ] Did not treat `close` as guaranteed class unloading/GC.
- [ ] Did not wait on `System.gc()` as a synchronization mechanism.
- [ ] Published session CLOSED only once lifecycle/cleanup was verified.
- [ ] Designed hot reload via **new generation loader**, without overwriting loaded bytecode.
- [ ] Did not mix private plugin types into global host caches.
- [ ] Added API version compatibility checks and metadata/provenance verification.
- [ ] If using JPMS, distinguished classpath ServiceLoader from named-module providers.
- [ ] Did not treat ClassLoader/ModuleLayer as a security sandbox.
- [ ] Did not use SecurityManager as a JDK 24+ sandbox solution.
- [ ] For untrusted plugins, added OS/process/container isolation.
- [ ] Restricted privileges and capabilities the plugin receives from the host.
- [ ] Tested class identity, ServiceLoader, TCCL, stop, close, and reload.
- [ ] Tested leaks of resources, threads, file handles, and registry references.
- [ ] Used JDK 17+ to compile/test main examples without deprecated APIs.

## 19. Official References

- [Java SE 25 — ClassLoader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ClassLoader.html): parent delegation, class/resource resolution, `getParent()`, and custom loaders.
- [Java SE 25 — URLClassLoader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/URLClassLoader.html): parent-first constructor, `close()`, resources, behavior with already-loaded classes.
- [Java SE 25 — ServiceLoader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ServiceLoader.html): classpath `META-INF/services`, providers, TCCL overload, explicit loader, cache, `reload()`, and errors.
- [Java SE 25 — Thread](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html): `getContextClassLoader()`, `setContextClassLoader()`.
- [Java SE 25 — ModuleLayer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ModuleLayer.html): named modules, loader topology, and module layers.
- [Java SE 25 — ModuleFinder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/module/ModuleFinder.html): locating named module artifacts.
- [Oracle JDK 24 — Security Manager permanently disabled](https://docs.oracle.com/en/java/javase/24/security/security-manager-is-permanently-disabled.html): reasons not to rely on SecurityManager for new plugin architectures.
- [Java SE 17 — JavaCompiler](https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/tools/JavaCompiler.html): standard compiler API used in the demo.
- [Java SE 17 — Method Class](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Class.html): `getClassLoader()` and runtime class identity.

## 20. Conclusion

Loader ownership is central to a plugin architecture that can scale and upgrade safely.

**The host should own the shared API and decide loader lifecycles; each plugin generation has an explicit loader/layer owning its implementation and isolated dependencies; the plugin instance is responsible for releasing resources it creates.** Parent-first delegation preserves the class identity of the shared contract, while plugin implementations can remain separate even with identical binary names.

`ServiceLoader` and TCCL aid discovery, yet are also sources of references requiring cleanup after unloading. `URLClassLoader.close()` closes file sources and blocks new loads from the loader, **does not destroy loaded classes, does not stop threads, and does not guarantee class unloading**. To hot reload properly, create a new generation, quiesce the old generation, cancel registrations and tasks, close resources, close the loader, and drop strong references.

Finally, **namespace isolation is not a sandbox**. For untrusted plugins, process/OS isolation and an appropriate capability/security model are needed; do not use SecurityManager because it is disabled on modern Java. These principles keep Java plugin systems preserving **class identity, resource ownership, lifecycle, and maintainability**, from Java 7 to modern JDKs.
