# Managing Plugin Lifecycles and Avoiding Unnecessary Reference Retention

## Objectives

Applications with a plugin architecture often have to load additional modules at runtime, instantiate providers, allow plugins to operate for a period, and then stop or replace them. With the Java Platform Module System (JPMS), you can create a dedicated `ModuleLayer` for plugins and use `ServiceLoader` to locate implementations. However, creating a new layer does not mean you can immediately delete the layer simply by calling an unload command.

This lesson focuses on the plugin lifecycle, how to close resources, and how to avoid retaining references that keep class loaders and plugin classes alive in memory.

After this lesson, you will be able to:

- Design states for loading, starting, stopping, and detaching plugins.
- Create a child `ModuleLayer` and locate providers with `ServiceLoader.load(layer, Service.class)`.
- Identify strong references that can keep a plugin alive after stopping.
- Release listeners, executors, threads, ThreadLocals, context class loaders, and caches.
- Design a plugin shutdown API using `AutoCloseable`.
- Understand the conditions for a class loader to become eligible for garbage collection.
- Distinguish closing a plugin, closing resources, and class unloading.

Examples use Java 17+ and current JPMS APIs. Empirical examples are compiled with `javac --release 17`.

## 1. The Plugin Lifecycle Is a Stateful Process

A plugin does not have just two states, loaded and unloaded. It has resources, callbacks, and asynchronous activities that must be managed in order.

A common lifecycle:

| State | Meaning |
|---|---|
| DISCOVERED | Module/provider has been located and validated |
| STARTED | Plugin has initialized and is allowed to accept work |
| QUIESCING | Stops accepting new work, waits for in-flight tasks to finish |
| STOPPED | Activity halted, tasks cancelled, and resources closed |
| DETACHED | Removed from registries, listeners, and host entry points |
| ELIGIBLE_FOR_GC | No strong references from GC roots; class loader can be reclaimed |

Overall flow:

~~~text
DISCOVERED
    |
    v
STARTED
    |
    v
QUIESCING  ---- block new requests, wait for in-flight requests
    |
    v
STOPPED    ---- cancel tasks, close resources, remove listeners
    |
    v
DETACHED   ---- clear host registries and caches
    |
    v
ELIGIBLE_FOR_GC
             GC can reclaim the plugin's class loader and classes
~~~

`close()` may bring the plugin to the STOPPED or DETACHED state depending on the API design. It does not guarantee the plugin has already been reclaimed by the garbage collector. Memory reclamation happens later if no strong reference paths remain from GC roots.

A plugin manager should clearly define who owns each resource and who is responsible for closing it. If the host registers listeners, executors, or callbacks on behalf of a plugin, the host must provide a corresponding way to unregister them.

## 2. Distinguishing ModuleLayer, ClassLoader, and ServiceLoader

These three objects have distinct roles:

- **ModuleLayer**: models a set of resolved modules linked to parent layers. The layer holds the relationships between modules and class loaders.
- **ClassLoader**: loads class definitions. Objects belonging to classes loaded by that loader are tied to the loader's lifecycle.
- **ServiceLoader**: finds and instantiates providers for a service type. A ServiceLoader instance can cache providers and retain references to the associated layer or loader.

When creating a plugin layer, the host usually follows this flow:

1. Locate plugin modules on the module path.
2. Resolve the configuration and bind providers.
3. Create a child ModuleLayer.
4. Create a ServiceLoader for that layer.
5. Obtain providers and start plugins.
6. Stop plugins, close resources, and drop references to loaders/layers.

Example layer-creation API:

~~~java
Configuration configuration = ModuleLayer.boot()
        .configuration()
        .resolveAndBind(
                ModuleFinder.of(),
                ModuleFinder.of(pluginPath),
                Set.of("com.example.plugin.hello"));

ModuleLayer pluginLayer = ModuleLayer.boot()
        .defineModulesWithOneLoader(configuration, null);
~~~

Here, `pluginPath` is the directory containing the plugin's modular JAR. The first finder is empty because platform modules and the host API are already in the boot layer's configuration; the second finder locates the plugin. `null` selects the bootstrap class loader as the parent loader for the loader created in the child layer.

This is how to create a layer for a plugin module that depends on an API module already present in a parent layer. If the application has a different loader structure or parent layer, select a parent loader matching that layer's loader hierarchy.

Do not cast a loader created by ModuleLayer to `URLClassLoader` or assume every loader has a `close()` method. JPMS does not guarantee a specific loader class for layers.

## 3. Designing a Plugin API with a Resource-Closing Contract

The host and plugins should communicate through a small, stable API module. The plugin interface can extend `AutoCloseable`:

~~~java
package com.example.plugin.api;

public interface Plugin extends AutoCloseable {
    String id();

    void start();

    @Override
    void close();
}
~~~

The API module exports the package containing the interface:

~~~java
module com.example.plugin.api {
    exports com.example.plugin.api;
}
~~~

Conventions should be clearly documented in the contract:

- `start()` is called only when the plugin is in the DISCOVERED state.
- `close()` stops the plugin, cancels background work, and closes resources owned by the plugin.
- `close()` should be idempotent: calling it multiple times remains safe.
- After `close()` completes, the plugin must not continue firing callbacks or submitting new work to the host.
- If a plugin cannot stop immediately, the host needs a clear waiting procedure or timeout.
- An exception when closing one plugin must not prevent the host from attempting to close the remaining plugins.

The contract can be extended to pass a context:

~~~java
public interface Plugin extends AutoCloseable {
    String id();

    void start(PluginContext context);

    @Override
    void close();
}
~~~

`PluginContext` should provide revocable APIs such as registering a listener returning a registration handle, registering a command returning a handle, or creating an executor owned by the plugin. Handles should implement `AutoCloseable` so the plugin can unregister them in `close()`.

## 4. Loading a Plugin in a Child ModuleLayer

The example has three modules:

- `com.example.plugin.api`: contains the Plugin interface.
- `com.example.plugin.host`: host application, declaring `uses Plugin`.
- `com.example.plugin.hello`: provider module, declaring `provides Plugin with HelloPlugin`.

Host module:

~~~java
module com.example.plugin.host {
    requires com.example.plugin.api;

    uses com.example.plugin.api.Plugin;
}
~~~

Plugin module:

~~~java
module com.example.plugin.hello {
    requires com.example.plugin.api;

    provides com.example.plugin.api.Plugin
        with com.example.plugin.hello.HelloPlugin;
}
~~~

Provider implementation:

~~~java
package com.example.plugin.hello;

import com.example.plugin.api.Plugin;

public final class HelloPlugin implements Plugin {
    private boolean started;

    public HelloPlugin() {
    }

    @Override
    public String id() {
        return "hello";
    }

    @Override
    public void start() {
        if (started) {
            throw new IllegalStateException("Already started");
        }
        started = true;
        System.out.println("Hello from JPMS plugin");
    }

    @Override
    public void close() {
        if (!started) {
            return;
        }
        started = false;
        System.out.println("closed=hello");
    }
}
~~~

The host looks up providers in the exact layer:

~~~java
ServiceLoader<Plugin> services =
        ServiceLoader.load(pluginLayer, Plugin.class);
~~~

Using the overload that takes a `ModuleLayer` specifies the exact layer to search for providers. This is important when an application has multiple plugin versions or multiple independent layers.

For plugins residing in a child layer, do not keep the ServiceLoader in a host singleton after the plugin has stopped. ServiceLoader can cache providers and retain references required for discovery.

## 5. Stopping Plugins in a Safe Order

An unload procedure should execute in order:

1. Block new requests to the plugin.
2. Mark the plugin as stopping so the host stops dispatching callbacks or tasks.
3. Wait for in-flight requests/callbacks to complete or time out.
4. Remove registered listeners, hooks, commands, routes, and callbacks.
5. Cancel scheduled tasks and shut down executors owned by the plugin.
6. Close sockets, files, watchers, connections, and external resources.
7. Remove plugin instances from host registries and caches.
8. Drop ServiceLoader, Provider, Stream, Class, Method, MethodHandle, ModuleLayer, and ClassLoader references pointing to the plugin.
9. Return control to the host; the class loader is eligible for GC only if no other strong references remain.

Do not close a plugin before the host has stopped sending new work. If a callback is still running while the plugin is being torn down, it may access closed resources or keep the class loader alive.

### 5.1. Closing Multiple Plugins While Still Attempting to Close All

When a manager oversees multiple plugins, close them in reverse startup order and continue closing remaining plugins if one fails:

~~~java
RuntimeException failure = null;

for (int i = activePlugins.size() - 1; i >= 0; i--) {
    try {
        activePlugins.get(i).close();
    } catch (RuntimeException ex) {
        if (failure == null) {
            failure = ex;
        } else {
            failure.addSuppressed(ex);
        }
    }
}

activePlugins.clear();

if (failure != null) {
    throw failure;
}
~~~

The example above demonstrates reverse-order closing and exception aggregation. In a real application, the manager must also remove plugins from registries, unregister listeners, and wait for background tasks before clearing the instance list.

## 6. References That Commonly Prevent Plugin Reclamation

The garbage collector only reclaims an object graph when no strong path remains from GC roots. Calling `close()` does not erase reference paths still held by the host or other threads.

### 6.1. Host Registries and Caches

For example, the host stores plugins in a map:

~~~java
Map<String, Plugin> plugins = new HashMap<>();
plugins.put(plugin.id(), plugin);
~~~

After stopping, if the entry is not removed, the map continues to hold the plugin instance. The instance holds the plugin's class, and the class is tied to the class loader that loaded it.

Remove the entry on unload:

~~~java
Plugin plugin = plugins.remove(pluginId);

if (plugin != null) {
    plugin.close();
}
~~~

In concurrent applications, coordinate registry removal with the QUIESCING state so another thread cannot retrieve the plugin while it is closing.

Other caches must also be checked: callback caches, command registries, dependency injection containers, routers, schedulers, event buses, and metadata maps.

### 6.2. Listeners, Callbacks, and Lambdas

A host event bus may retain a callback created from a plugin class:

~~~java
eventBus.register(plugin::onEvent);
~~~

A method reference retains a reference to its receiver. If the host does not unregister the callback, the receiver and class loader can stay alive.

Retain a registration handle:

~~~java
AutoCloseable registration = eventBus.register(plugin::onEvent);

try {
    // Plugin active.
} finally {
    registration.close();
}
~~~

If a plugin registers multiple listeners, store all handles and close all of them during lifecycle cleanup. Do not merely remove the plugin instance from the main list.

### 6.3. Threads and ExecutorService

A thread running plugin code can hold stack frames, Runnables, context class loaders, or ThreadLocal values belonging to the plugin. An unterminated thread can keep the class loader alive.

A plugin should own its executor and shut it down on close:

~~~java
private ScheduledExecutorService executor;

public void start() {
    executor = Executors.newSingleThreadScheduledExecutor();
    executor.scheduleAtFixedRate(
            this::refresh,
            0,
            30,
            TimeUnit.SECONDS);
}

@Override
public void close() {
    ScheduledExecutorService current = executor;
    executor = null;

    if (current == null) {
        return;
    }

    current.shutdownNow();

    try {
        if (!current.awaitTermination(5, TimeUnit.SECONDS)) {
            System.err.println("Plugin task did not terminate in time");
        }
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
    }
}
~~~

`shutdownNow()` sends an interrupt to running tasks; tasks must cooperate by checking for interruption or exiting blocking operations appropriately. A timeout does not make an uncooperative task disappear. If the thread keeps running, the plugin class loader can still be retained.

Do not use `Thread.stop()` to forcefully stop a plugin. That is unsafe for shared state and is not a valid lifecycle mechanism.

### 6.4. Thread Context Class Loader

Some libraries use the thread context class loader (TCCL) to locate resources or services. If a host thread pool sets the TCCL to the plugin's loader and fails to restore it, the thread pool can keep the plugin loader alive.

When temporarily changing the TCCL, save and restore the previous value:

~~~java
Thread thread = Thread.currentThread();
ClassLoader previous = thread.getContextClassLoader();

try {
    thread.setContextClassLoader(pluginLoader);
    invokePluginCallback();
} finally {
    thread.setContextClassLoader(previous);
}
~~~

If a plugin creates its own threads, set the TCCL deliberately and terminate those threads when the plugin stops. Do not leave long-lived host threads holding a TCCL pointing to an unloaded plugin.

### 6.5. ThreadLocal on Shared Threads

ThreadLocal values can retain plugin objects on thread pools that outlive the plugin:

~~~java
private static final ThreadLocal<Object> CONTEXT =
        new ThreadLocal<>();

void handle() {
    try {
        CONTEXT.set(pluginContext);
        doWork();
    } finally {
        CONTEXT.remove();
    }
}
~~~

`remove()` must be called on the exact thread that set the value. A plugin cannot directly remove a ThreadLocal value residing on another thread without coordinating with that thread. Therefore, prefer clear scoping and cleanup in `finally`.

### 6.6. Static Registries, MBeans, and Shutdown Hooks

Long-lived registries belonging to the host or JDK can retain plugin objects:

- Event buses or logging frameworks.
- MBean servers.
- Shutdown hooks.
- Globally registered JDBC drivers.
- Global timers, schedulers, or callbacks.
- Host static caches holding Class, Method, or plugin instances.

When a plugin registers a resource in a registry outside its own ownership, it must retain the information needed to deregister it in `close()`. Deregister only the exact registrations created by that plugin; do not remove resources belonging to other modules.

Static fields inside the plugin itself do not create a GC root on their own. The problem occurs when an object that outlives the plugin on the host/JDK/thread side holds a reference to a plugin object or class.

### 6.7. Reflection and Metadata Caches

The following objects can retain a plugin class or loader:

- `Class<?>`
- `Method`, `Constructor`, `Field`
- `MethodHandle`, `MethodType`, `MethodHandles.Lookup`
- Proxy classes or proxy instances
- `ServiceLoader.Provider`
- `Module`, `ModuleLayer`, `ClassLoader`

If the host caches reflection metadata per plugin, remove those entries when detaching the plugin. Do not delete only object instances while leaving Class or Method objects in a global cache.

## 7. Managing ServiceLoader and Provider References

ServiceLoader can cache instantiated providers. `ServiceLoader.Provider` objects, provider instances, and streams from `ServiceLoader.stream()` can also retain class/provider references.

When ending a plugin session:

- Do not keep ServiceLoader in a host singleton or long-lived cache.
- Close or finish processing streams if a stream is held.
- Clear lists of provider instances.
- Clear Provider objects or `Class<?>` objects saved for displaying metadata.
- Do not retain plugin instances in callbacks, tasks, or exception caches.
- Create a new ServiceLoader only when loading a new layer or plugin session.

`ServiceLoader.reload()` clears that ServiceLoader's own provider cache, but does not remove listeners, stop threads, clear provider instances copied out by the application, or drop references to the ModuleLayer. Do not use `reload()` as an unload command.

For a plugin layer, use the layer-accepting API:

~~~java
ServiceLoader<Plugin> services =
        ServiceLoader.load(pluginLayer, Plugin.class);
~~~

Once plugins have stopped, drop both the ServiceLoader and provider objects. If other plugins must continue running, manage ServiceLoader instances per layer or per plugin session.

## 8. Complete Example: Loading, Running, and Closing a Plugin Module

This example compiles the API and host into modular JARs placed in `host-mods`, while the plugin sits separately in `plugin-mods`. The host creates a child layer from the plugin path, locates providers, runs, and then closes the plugin. Ending the method scope releases local strong references to the layer and ServiceLoader.

### 8.1. Project Structure

~~~text
plugin-demo/
└── src/
    ├── com.example.plugin.api/
    │   ├── module-info.java
    │   └── com/example/plugin/api/Plugin.java
    ├── com.example.plugin.host/
    │   ├── module-info.java
    │   └── com/example/plugin/host/Main.java
    └── com.example.plugin.hello/
        ├── module-info.java
        └── com/example/plugin/hello/HelloPlugin.java
~~~

### 8.2. API Module

File `src/com.example.plugin.api/module-info.java`:

~~~java
module com.example.plugin.api {
    exports com.example.plugin.api;
}
~~~

File `src/com.example.plugin.api/com/example/plugin/api/Plugin.java`:

~~~java
package com.example.plugin.api;

public interface Plugin extends AutoCloseable {
    String id();
    void start();
    @Override void close();
}
~~~

### 8.3. Host Module

File `src/com.example.plugin.host/module-info.java`:

~~~java
module com.example.plugin.host {
    requires com.example.plugin.api;
    uses com.example.plugin.api.Plugin;
}
~~~

File `src/com.example.plugin.host/com/example/plugin/host/Main.java`:

~~~java
package com.example.plugin.host;

import com.example.plugin.api.Plugin;
import java.lang.module.Configuration;
import java.lang.module.ModuleFinder;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.ServiceLoader;
import java.util.Set;

public final class Main {
    public static void main(String[] args) throws Exception {
        runPlugins(Path.of(args[0]));
    }

    private static void runPlugins(Path pluginPath) throws Exception {
        Configuration configuration = ModuleLayer.boot()
                .configuration()
                .resolveAndBind(
                        ModuleFinder.of(),
                        ModuleFinder.of(pluginPath),
                        Set.of("com.example.plugin.hello"));

        ModuleLayer pluginLayer = ModuleLayer.boot()
                .defineModulesWithOneLoader(configuration, null);

        ServiceLoader<Plugin> services =
                ServiceLoader.load(pluginLayer, Plugin.class);

        List<Plugin> active = new ArrayList<>();

        try {
            services.forEach(active::add);

            for (Plugin plugin : active) {
                plugin.start();
                System.out.println("started=" + plugin.id());
            }
        } finally {
            RuntimeException failure = null;

            for (int i = active.size() - 1; i >= 0; i--) {
                try {
                    active.get(i).close();
                } catch (RuntimeException ex) {
                    if (failure == null) {
                        failure = ex;
                    } else {
                        failure.addSuppressed(ex);
                    }
                }
            }

            active.clear();
            services = null;
            pluginLayer = null;

            if (failure != null) {
                throw failure;
            }
        }
    }
}
~~~

`ModuleFinder.of()` is an empty finder placed before the parent configuration. The plugin is found in `ModuleFinder.of(pluginPath)`. The boot layer already contains the API module needed by the plugin. `resolveAndBind` resolves the plugin module and related providers; `defineModulesWithOneLoader` creates a child layer with a loader aligned with the boot layer.

The `runPlugins` method limits reference scope: after closing plugins, the provider list is cleared, and ServiceLoader and ModuleLayer are not returned outside. When the method finishes, these local references are no longer held by host code.

### 8.4. Plugin Module

File `src/com.example.plugin.hello/module-info.java`:

~~~java
module com.example.plugin.hello {
    requires com.example.plugin.api;

    provides com.example.plugin.api.Plugin
        with com.example.plugin.hello.HelloPlugin;
}
~~~

File `src/com.example.plugin.hello/com/example/plugin/hello/HelloPlugin.java`:

~~~java
package com.example.plugin.hello;

import com.example.plugin.api.Plugin;

public final class HelloPlugin implements Plugin {
    private boolean started;

    public HelloPlugin() {
    }

    @Override
    public String id() {
        return "hello";
    }

    @Override
    public void start() {
        if (started) {
            throw new IllegalStateException("Already started");
        }
        started = true;
        System.out.println("Hello from JPMS plugin");
    }

    @Override
    public void close() {
        if (!started) {
            return;
        }
        started = false;
        System.out.println("closed=hello");
    }
}
~~~

### 8.5. Compiling and Packaging

Run in the `plugin-demo` directory:

~~~bash
javac --release 17 -d out --module-source-path src -m com.example.plugin.api,com.example.plugin.host,com.example.plugin.hello

mkdir host-mods
mkdir plugin-mods

jar --create --file host-mods/com.example.plugin.api.jar -C out/com.example.plugin.api .
jar --create --file host-mods/com.example.plugin.host.jar -C out/com.example.plugin.host .
jar --create --file plugin-mods/com.example.plugin.hello.jar -C out/com.example.plugin.hello .
~~~

Run the host and pass the plugin directory:

~~~bash
java --module-path host-mods --module com.example.plugin.host/com.example.plugin.host.Main plugin-mods
~~~

Exact stdout:

~~~text
Hello from JPMS plugin
started=hello
closed=hello
~~~

The example confirms that the plugin is loaded from a separate module path, discovered with ServiceLoader in a child layer, started, and receives the close call. It does not prove the class loader was garbage collected immediately after the method finished; that depends on all remaining references and garbage collection timing.

## 9. Why Does ModuleLayer Have No Unload Command?

`ModuleLayer` does not implement `AutoCloseable` and has no `unload()` API. The module system allows creating layers and accessing modules, but does not provide a command to forcefully delete classes or stop all threads belonging to a layer.

Class unloading is tied to class loaders. A class loader can become eligible for reclamation when:

- No objects can reach the class loader via strong references.
- No object instances, Class objects, reflection metadata, or long-lived callbacks retain plugin classes.
- No threads are running plugin code or holding a TCCL pointing to the loader.
- No host or external library registries/caches retain objects belonging to the plugin.
- No ModuleLayer, ServiceLoader, or provider references are held from long-lived regions.

Even when these conditions are satisfied, the garbage collector still decides when reclamation happens. `System.gc()` is only a hint; it does not guarantee class unloading happens immediately or within a deterministic timeframe.

Do not use `WeakReference.get() == null` in a single unit test as a mandatory correctness criterion. WeakReference can be used in diagnostic or stress tests to observe trends, but GC can delay reclamation.

### 9.1. Closing a URLClassLoader Does Not Mean Unloading

For legacy classpath plugins, `URLClassLoader.close()` closes open resources for reading JARs and prevents the loader from opening new resources from closed URLs. It does not force class unloading, stop threads, or clear references held by the application.

For plugins using JPMS ModuleLayer, use the plugin lifecycle and drop references to layers/loaders; do not assume internal loaders are URLClassLoaders in order to call `close()`.

### 9.2. Parent Class Loaders and Plugin Class Loaders

A plugin's class loader typically keeps a parent link to see shared APIs. A parent loader does not automatically retain all child loaders. However, if the host stores a plugin instance or plugin Class in a registry belonging to the parent loader, the object graph from the host will keep the plugin alive.

API design should place stable interfaces in a parent layer; implementations live in child layers. When unloading, the host retains only plain data such as plugin ID, status, or configuration that do not reference plugin classes.

## 10. Designing a PluginManager That Avoids Retaining References

A PluginManager can hold a handle while a plugin is active:

~~~java
final class PluginHandle {
    private final String id;
    private final Plugin plugin;

    PluginHandle(String id, Plugin plugin) {
        this.id = id;
        this.plugin = plugin;
    }

    String id() {
        return id;
    }

    void stop() {
        plugin.close();
    }
}
~~~

When detaching a plugin, the manager must remove the handle from the registry:

~~~java
PluginHandle handle = registry.remove(pluginId);

if (handle != null) {
    handle.stop();
}
~~~

The example above illustrates basic ownership only. A real manager also holds the layer and ServiceLoader in a plugin session object; when closing the session, it must:

- Stop dispatching new requests.
- Wait for in-flight calls.
- Call close on providers.
- Cancel registration handles.
- Stop executors and threads.
- Clear provider lists and ServiceLoader.
- Remove PluginHandle from the registry.
- Clear references to ModuleLayer and ClassLoader.
- Avoid leaking plugin objects or Class objects into host caches.

If an API hands a plugin object out to multiple consumers, make it clear that consumers must stop using that object before unloading. A plugin cannot be safely detached while another thread is still calling its methods.

## 11. Safe Hot Reloading

Hot reloading should generally create a new plugin session first, shift traffic to the new session, and then stop the old session:

1. Load modules and create a new layer.
2. Instantiate new providers and perform health checks.
3. Switch registries/routes to the new plugin.
4. Block new requests to the old plugin.
5. Wait for old requests to complete.
6. Close the old plugin and its resources.
7. Remove old listeners, tasks, caches, and handles.
8. Drop the old ServiceLoader, providers, layer, and loader.

During transition, two plugin versions may coexist. Enforce limits on version count, shutdown timeouts, and rollback policies if the new plugin fails to start.

Do not replace a class loader currently serving requests by immediately mutating a registry and assuming old threads stop on their own. Requests that already acquired a reference to the old plugin can still continue running.

## 12. Checklist for Finding Memory Leaks After Unloading

When a plugin has closed yet memory does not drop or the class loader remains alive, check in order:

- [ ] Has the plugin stopped receiving new requests and callbacks?
- [ ] Have in-flight requests/callbacks completed?
- [ ] Have plugin instances been removed from all host registries and caches?
- [ ] Have listeners, event handlers, commands, routes, and callbacks been unregistered?
- [ ] Have executors been shut down and have threads terminated?
- [ ] Has the thread context class loader on shared threads been restored?
- [ ] Have ThreadLocal values been removed on the exact threads?
- [ ] Have timers, schedulers, watchers, sockets, and resources been closed?
- [ ] Have MBeans, logging handlers, shutdown hooks, or JDBC drivers been deregistered?
- [ ] Have ServiceLoader, Provider, Stream, and provider lists been dropped?
- [ ] Have caches of plugin Class, Method, MethodHandle, Proxy, or Module objects been cleared?
- [ ] Has PluginManager dropped ModuleLayer and ClassLoader references?
- [ ] Are any exceptions, futures, or task queues retaining plugin stack frames or objects?

Heap dumps and heap analysis tools can help trace reference paths from GC roots to the class loader. Inspect retained paths rather than merely counting instances. A surviving plugin object is a symptom; the retained path points to what is holding it.

## 13. Common Design Mistakes

### Calling close Only While Keeping the Plugin in a Map

The plugin stops operating, yet the map still holds the instance and loader. Remove registry entries after stopping new requests and completing cleanup.

### Keeping ServiceLoader in a Singleton

ServiceLoader retains a provider cache and references to the discovery scope. Scope ServiceLoader to the layer session and drop it when unloading.

### Using a Shared Executor Without Removing Plugin Tasks

The host executor stays alive and its queue may hold plugin Runnables/lambdas. Cancel registered tasks and remove callbacks from the queue when the plugin stops.

### Thread Pool Retaining the Plugin's TCCL

A host thread can retain the plugin class loader via its context class loader. Restore the TCCL after each task.

### Using ThreadLocal Without Calling remove

Thread pools reuse threads; stale values stay on the thread and retain plugin objects. Put `remove()` inside `finally`.

### Assuming ModuleLayer Has an Unload API

ModuleLayer has no `close()` or `unload()`. Design cleanup and release references so the class loader becomes eligible for GC.

### Forcing GC in Production to Unload

`System.gc()` does not guarantee reclamation timing and can hurt performance. Fix retained references and let GC manage memory.

### Using WeakHashMap as a Cure-All for Memory Leaks

Weak keys do not help if values reference keys back or reference another object in the same graph. Define clear ownership and reference paths.

## Summary

A plugin lifecycle must be managed from discovery through shutdown and detachment from the host. When using JPMS, `ModuleLayer` creates an isolated module and loader scope; `ServiceLoader.load(layer, service)` locates providers in that layer. To make a plugin eligible for reclamation, stop work, close resources, remove listeners, stop threads/executors, restore TCCL, remove ThreadLocals, and drop references to registries/caches, ServiceLoader, providers, Class, ModuleLayer, and ClassLoader. JPMS has no forced unload command; class unloading is performed by GC when no strong references remain.

## Official References

- [Java SE 26 API — ModuleLayer](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ModuleLayer.html)
- [Java SE 26 API — ServiceLoader](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.html)
- [Java SE 26 API — ClassLoader](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ClassLoader.html)
- [Java SE 26 API — Configuration.resolveAndBind](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/module/Configuration.html)
- [Java SE 26 API — ExecutorService](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [Java SE 26 API — WeakReference](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ref/WeakReference.html)
- [Java SE 26 API — ThreadLocal](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ThreadLocal.html)
- [Java Language Specification 26 — §7.7 Module Declarations](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-7.html)
- [JEP 261 — Module System](https://openjdk.org/jeps/261)