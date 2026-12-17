# Thread context class loader and extension library integration

In a Java application with plugins, frameworks, or extension libraries, executing code may be loaded by one class loader yet need to find classes and resources managed by another class loader. A classic case is a framework loaded in a parent loader while the application or plugin is loaded in a child loader. Under parent delegation, a parent loader cannot automatically see classes that exist only in a child loader.

The **thread context class loader (TCCL)** provides a way for running code to request class or resource lookups through the class loader attached to the current thread. This mechanism is especially useful for Service Provider Interfaces (SPI), `ServiceLoader`, frameworks, and extension libraries that need to discover application-supplied implementations.

TCCL is a per-thread property, mutable at runtime, and inherited when creating a new thread according to Java rules. Consequently, using it requires explicit scoping, restoring the previous value after invoking plugins, and carefully managing thread pools. If a long-lived thread keeps its TCCL pointing to the class loader of an undeployed application, that class loader may fail to be reclaimed.

This lesson explains how TCCL works, how it connects frameworks with SPIs and plugins, how to choose between TCCL and explicit loaders, and how to avoid namespace errors, class loader leaks, and context contamination across tasks.

## Learning objectives

After this lesson, you will be able to:

1. Explain what TCCL is and distinguish it from the defining class loader and system class loader.
2. Describe how new threads inherit the context class loader and the consequences for executors/thread pools.
3. Explain why frameworks loaded in a parent loader need TCCL to discover providers in child loaders.
4. Use `ServiceLoader` with TCCL, explicit loaders, and module layers.
5. Look up resources using the context class loader and analyze results when multiple resources share the same name.
6. Design safe TCCL change scopes using `try/finally` or `AutoCloseable`.
7. Organize APIs and plugin class loaders to avoid type errors caused by duplicate interface loading.
8. Prevent class loader leaks when stopping plugins or undeploying applications.
9. Diagnose SPI failures, missing providers, wrong loaders, and stale TCCL values retained on threads.

## 1. Why is a Thread Context Class Loader needed?

### 1.1. Parent delegation creates class visibility boundaries

In a standard hierarchical class loader model, a child loader can ask its parent loader before searching for classes itself. The parent loader generally cannot see classes that exist only in the child loader.

For example, in an application server:

~~~text
Bootstrap / Platform loaders
          |
          v
Application server loader
          |
          +--------------------+
          |                    |
          v                    v
      Web app A             Web app B
      app classes           app classes
      libraries A           libraries B
~~~

The server framework may be loaded in the application server loader. Business classes and private libraries of each application are loaded by their respective child loaders.

When the framework needs to invoke an API implemented by an application, it faces a problem: framework code in the parent loader cannot find implementations residing only in the child loader using the framework's own defining loader.

TCCL solves this need by letting the framework query the loader attached to the current thread. In server environments, the container can set a request thread's TCCL to the class loader of the application handling the request.

### 1.2. What is TCCL?

Every Java `Thread` has a context class loader. It can be read or changed via:

~~~java
Thread thread = Thread.currentThread();

ClassLoader loader = thread.getContextClassLoader();
thread.setContextClassLoader(loader);
~~~

Two key methods:

- **getContextClassLoader():** returns the context class loader of the current thread.
- **setContextClassLoader(loader):** changes the context class loader of the current thread.

TCCL is a class loader reference attached to a thread. It does not change the class loader that defined the currently running class, nor does it alter the identity of already-loaded classes.

TCCL is typically used by APIs or libraries intentionally designed to look up resources or classes via the context loader. Some APIs provide overloads accepting a loader directly; when an explicit loader can be passed, that approach is usually easier to control.

### 1.3. TCCL differs from defining loader and system loader

| Concept | Meaning | Scope |
|---|---|---|
| Defining class loader | The loader that defined a specific class | Bound to each class definition |
| Context class loader | The loader provided by the current thread for code needing context-based lookups | Bound to each thread, mutable |
| System class loader | The system loader used to load application classes per launch configuration | One loader JVM-wide |
| Bootstrap loader | Special loader defining core platform classes | Not a normal Java `ClassLoader` object |

For example, `FrameworkEngine` may be defined by the server loader while executing on a thread whose TCCL is the web-app loader. When the framework calls `ServiceLoader.load(Extension.class)`, `ServiceLoader` can use the TCCL to locate providers belonging to the application.

This does not mean `FrameworkEngine` was redefined by the web-app loader. The defining loader of `FrameworkEngine` remains the server loader.

### 1.4. TCCL is not a new tier in the class loader tree

TCCL does not create a new class loader itself, nor does it alter parent–child relationships between loaders. It only provides a reference so APIs can choose which loader to use for a lookup operation.

~~~mermaid
flowchart TD
    A["Framework class defined in parent loader"] --> B["Framework needs to locate extension"]
    B --> C["Read current thread's TCCL"]
    C --> D["TCCL points to application/plugin loader"]
    D --> E["Look up provider or resource"]
    E --> F["Return implementation supplied by application"]
~~~

TCCL is a coordination mechanism between components with different class loaders. It does not override the visibility rules of individual loaders and does not guarantee every class can be loaded from everywhere.

## 2. Lifecycle and thread inheritance of TCCL

### 2.1. New threads inherit the context loader

When a new thread is created, its default context class loader is initialized to the context class loader of the thread that created it. This value can be changed after thread creation via `setContextClassLoader()`.

Example:

~~~java
ClassLoader applicationLoader =
        Thread.currentThread().getContextClassLoader();

Thread worker = new Thread(() -> {
    ClassLoader current =
            Thread.currentThread().getContextClassLoader();

    System.out.println(current);
}, "extension-worker");

worker.start();
~~~

If the thread creating `worker` has `applicationLoader` as its TCCL at the time of creation, `worker` generally inherits that value.

Importantly, TCCL is inherited when the thread is created—not automatically updated to match the TCCL of threads submitting tasks later.

### 2.2. Thread pools can retain the TCCL from worker creation time

Executors typically create workers on demand, either eagerly at initialization or lazily when the first task is submitted. A worker's default TCCL depends on the thread that created the worker at that moment.

~~~java
ExecutorService executor = Executors.newFixedThreadPool(4);
~~~

If the executor creates workers while the creating thread carries application A's TCCL, workers can inherit A's loader. If the executor is reused to run tasks from application B, TCCL does not automatically switch to loader B simply because the task came from B.

Conversely, if one task alters TCCL and fails to restore it, the next task running on that same worker may pick up the wrong context loader.

With thread pools, manage TCCL at each task's execution boundary or configure an explicit `ThreadFactory`. Do not assume a worker's TCCL always reflects the most recent task-submitting application.

### 2.3. A thread's TCCL is not a property of a task

A task in an executor does not own the thread running it. Many tasks may sequentially reuse the same worker thread. Because TCCL lives on the thread, changing TCCL inside a task persists on the worker after the task finishes unless restored.

~~~text
Worker thread:
    TCCL = loader A

    Task A starts
    Task A changes TCCL to loader B
    Task A finishes but forgets to restore

    Task B starts
    Task B sees TCCL is still loader B
    Task B looks up wrong resource/provider
~~~

This is a context contamination bug. It can cause wrong providers, misread configurations, `ClassCastException`, or class loader leaks.

### 2.4. Setting TCCL via ThreadFactory

If an executor serves only a single application or plugin group, TCCL can be set when creating workers:

~~~java
ClassLoader applicationLoader = MyApplication.class.getClassLoader();

ThreadFactory factory = runnable -> {
    Thread thread = new Thread(runnable, "application-worker");
    thread.setContextClassLoader(applicationLoader);
    return thread;
};

ExecutorService executor =
        Executors.newFixedThreadPool(4, factory);
~~~

This approach fits when the executor's lifecycle matches the lifecycle of the chosen loader. When the application or plugin stops, shut down the executor and release references to the loader.

For executors shared across multiple applications, a single fixed TCCL cannot represent every task's context. In that case, pass the loader explicitly to APIs or set TCCL temporarily around each task and restore it afterward.

## 3. TCCL and Service Provider Interface (SPI)

### 3.1. SPI separates API from implementation

Service Provider Interface is an integration pattern in which a library publishes an interface or abstract service while applications or plugins provide implementations.

For example, a framework defines an API:

~~~java
package com.example.spi;

public interface Formatter {
    String format(String input);
}
~~~

A plugin supplies an implementation:

~~~java
package com.example.plugin;

import com.example.spi.Formatter;

public class JsonFormatter implements Formatter {
    @Override
    public String format(String input) {
        return "{\"value\":\"" + input + "\"}";
    }
}
~~~

The framework may be loaded by a parent loader; `JsonFormatter` is loaded by the application or plugin loader.

For successful integration, the `Formatter` interface must be shared through a common loader visible to both framework and provider. Typically the API sits in the parent loader and implementations reside in child loaders.

### 3.2. ServiceLoader.load uses TCCL

For the classpath, `ServiceLoader` has an overload:

~~~java
ServiceLoader<Formatter> services =
        ServiceLoader.load(Formatter.class);
~~~

This overload uses the current thread's context class loader to locate providers. This is one of the most important use cases for TCCL in Java.

To specify a loader explicitly, use:

~~~java
ServiceLoader<Formatter> services =
        ServiceLoader.load(Formatter.class, pluginLoader);
~~~

The second approach decouples the lookup from the current thread's TCCL. When code runs in a shared thread pool or multi-application environment, passing an explicit loader is generally easier to reason about and control.

### 3.3. Configuring providers on the classpath

For classpath-based providers, the plugin JAR can include the file:

~~~text
META-INF/services/com.example.spi.Formatter
~~~

The file lists binary names of providers, one per line:

~~~text
com.example.plugin.JsonFormatter
com.example.plugin.XmlFormatter
~~~

`ServiceLoader` locates provider configurations through the chosen loader, loads provider classes, and instantiates them as the provider list is iterated.

Example:

~~~java
ServiceLoader<Formatter> services =
        ServiceLoader.load(Formatter.class, pluginLoader);

for (Formatter formatter : services) {
    System.out.println(formatter.format("hello"));
}
~~~

For traditional classpath providers, the provider class must satisfy `ServiceLoader`'s public no-argument constructor rule. Misconfiguration, missing providers, or incompatible providers can lead to `ServiceConfigurationError`.

Iterating a `ServiceLoader` can trigger class loading and provider instantiation. Do not assume creating the `ServiceLoader` object eagerly instantiates all implementations.

### 3.4. ServiceLoader in the Java Platform Module System

With named modules, SPIs can be declared in module descriptors.

Module providing the API:

~~~java
module com.example.api {
    exports com.example.spi;
}
~~~

Application module declaring service usage:

~~~java
module com.example.application {
    requires com.example.api;
    uses com.example.spi.Formatter;
}
~~~

Plugin module declaring a provider:

~~~java
module com.example.formatter.json {
    requires com.example.api;
    provides com.example.spi.Formatter
        with com.example.plugin.JsonFormatter;
}
~~~

When an application uses a specific module layer, providers in that layer can be located with:

~~~java
ServiceLoader<Formatter> services =
        ServiceLoader.load(pluginLayer, Formatter.class);
~~~

Module layers add module and provider management mechanisms for modular environments. When integrating modular plugins, identify the module layer containing the provider and the appropriate module readability relationships.

Do not equate classpath provider discovery with module layer discovery. Choose the `ServiceLoader` overload matching how the application organizes modules.

### 3.5. TCCL lets a framework in a parent loader locate providers in a child loader

Typical layout:

~~~text
Parent / Server loader
    |
    +-- Framework
    +-- com.example.spi.Formatter
    |
    +-- Child / Application loader
          |
          +-- com.example.plugin.JsonFormatter
          +-- META-INF/services/...
~~~

The framework calls `ServiceLoader.load(Formatter.class)`. If the current thread has its TCCL pointing to the application loader, `ServiceLoader` can find providers inside the application.

If the framework used its own defining loader to search for providers, the parent loader would not see configurations and implementations located in the child loader. TCCL allows the application or container to supply the loader appropriate for the current processing context.

### 3.6. Verifying service type consistency

TCCL does not solve the problem if the API interface is loaded separately by two loaders.

Suppose:

- The framework uses `Formatter` defined by the parent loader.
- The plugin packages another copy of `Formatter` and the child loader defines that copy.
- `JsonFormatter` implements the child loader's copy of `Formatter`.

Although both interfaces share the same binary name, they are two different types. The provider may be rejected because it is not assignable to the `Formatter` expected by the framework.

Plugin design should:

1. Place shared APIs in a common loader, usually the parent.
2. Let the plugin loader delegate loading of that API to the parent.
3. Load only implementations and private dependencies in the child loader.
4. Avoid packaging duplicate copies of APIs inside each plugin unless intentionally isolating namespaces.
5. Inspect the defining loaders of both the interface and provider when `ServiceConfigurationError` or `ClassCastException` occurs.

## 4. TCCL and resource lookup

### 4.1. Locating resources via the context loader

A library may need to read configuration files or metadata supplied by the application. TCCL can be used:

~~~java
ClassLoader loader =
        Thread.currentThread().getContextClassLoader();

if (loader == null) {
    loader = MyLibrary.class.getClassLoader();
}

URL resource = loader != null
        ? loader.getResource("config/extension.properties")
        : ClassLoader.getSystemResource("config/extension.properties");

if (resource == null) {
    throw new IllegalStateException("Resource not found");
}
~~~

This is useful when a library is loaded in a parent loader while the resource resides in an application or plugin in a child loader.

Handle the case where TCCL is `null` if the API or environment permits it. When that happens, choose a fallback loader according to application design, such as the defining loader of the current class or a caller-supplied loader. Do not silently assume the system loader always sees application resources.

### 4.2. getResource and getResources

- `getResource(name)` returns the first matching resource according to the loader's rules.
- `getResources(name)` returns an enumeration of all identically named resources found by the loader.

Example:

~~~java
Enumeration<URL> resources =
        loader.getResources("META-INF/services/com.example.spi.Formatter");

while (resources.hasMoreElements()) {
    URL url = resources.nextElement();
    System.out.println(url);
}
~~~

`getResources` is useful when multiple JARs contribute providers or resources with the same name. When configurations need to be merged, use an API that understands the format rather than taking only the first resource.

Resource ordering depends on the class loader and implementation. Do not rely on incidental JAR ordering as a configuration precedence rule.

### 4.3. Distinguishing Class.getResource and ClassLoader.getResource

The two lookup methods have different naming rules:

~~~java
URL a = MyPlugin.class.getResource("settings.properties");
URL b = MyPlugin.class.getResource("/config/settings.properties");

ClassLoader loader = MyPlugin.class.getClassLoader();
URL c = loader.getResource("config/settings.properties");
~~~

`Class.getResource` accepts names relative to the class's package or names starting with `/` to indicate an absolute path from the resource root. `ClassLoader.getResource` normally expects a name without a leading `/` and looks up via that loader.

`Class.getResource` uses the loader context bound to that class; it does not automatically switch to TCCL. When the goal is to locate resources belonging to the application calling a framework, explicitly choose an API with the appropriate loader.

## 5. Managing TCCL with safe scoping

### 5.1. Always restore the previous loader in finally

If TCCL must be set temporarily to invoke a framework or plugin, save the previous value and restore it in `finally`:

~~~java
Thread thread = Thread.currentThread();
ClassLoader previous = thread.getContextClassLoader();

try {
    thread.setContextClassLoader(pluginLoader);
    plugin.execute();
} finally {
    thread.setContextClassLoader(previous);
}
~~~

`finally` guarantees restoration whether the plugin returns normally or throws an exception. Do not place the restoration statement only at the end of `try`, because an exception would bypass it.

This rule is especially critical when running on reused worker threads.

### 5.2. Encapsulating with AutoCloseable

A scope helper can avoid repeating the save/restore pattern:

~~~java
public final class ContextClassLoaderScope implements AutoCloseable {
    private final Thread thread;
    private final ClassLoader previous;

    private ContextClassLoaderScope(ClassLoader next) {
        this.thread = Thread.currentThread();
        this.previous = thread.getContextClassLoader();
        thread.setContextClassLoader(next);
    }

    public static ContextClassLoaderScope open(ClassLoader next) {
        return new ContextClassLoaderScope(next);
    }

    @Override
    public void close() {
        thread.setContextClassLoader(previous);
    }
}
~~~

Usage:

~~~java
try (ContextClassLoaderScope ignored =
        ContextClassLoaderScope.open(pluginLoader)) {
    framework.discoverExtensions();
}
~~~

Upon exiting `try`-with-resources, `close()` restores the previous TCCL. The scope must be opened and closed on the same thread; do not pass the scope to another thread to close because TCCL belongs to the thread that opened the scope.

### 5.3. Do not change TCCL wider than necessary

Avoid setting the TCCL of a server thread or shared worker to a plugin loader for the entire thread lifetime if that thread may serve multiple applications.

Change TCCL only around the code block that genuinely requires context-based lookup. If an API supports passing an explicit class loader, prefer passing that loader to reduce hidden state.

### 5.4. Running asynchronous tasks

When submitting tasks to an executor, determine which loader should be active when the task executes. You can wrap the task to set and restore TCCL on the worker:

~~~java
static Runnable withContextClassLoader(
        ClassLoader loader,
        Runnable task) {

    return () -> {
        Thread thread = Thread.currentThread();
        ClassLoader previous = thread.getContextClassLoader();

        try {
            thread.setContextClassLoader(loader);
            task.run();
        } finally {
            thread.setContextClassLoader(previous);
        }
    };
}
~~~

Usage:

~~~java
executor.submit(
    withContextClassLoader(pluginLoader, plugin::run)
);
~~~

This scopes TCCL per task even when worker threads are reused. If the task throws an exception, `finally` still restores the previous context.

With `CompletableFuture`, reactive frameworks, or callbacks running on other executors, identify the exact thread executing each stage. The TCCL of the thread building the pipeline does not automatically carry over to stages executing on another executor. When possible, pass the loader directly or wrap each execution boundary.

## 6. Integrating extension libraries and plugin class loaders

### 6.1. Separating API and implementation

A typical plugin structure looks like:

~~~text
Common parent loader
    |
    +-- Plugin API
    +-- Framework / Extension manager
    |
    +-- Plugin loader A
    |     +-- Plugin A implementation
    |     +-- Dependencies A
    |
    +-- Plugin loader B
          +-- Plugin B implementation
          +-- Dependencies B
~~~

APIs must be shared between the framework and plugins. Implementations along with private dependencies can reside in child loaders to isolate library versions.

TCCL can be set to the plugin loader when the framework invokes an extension that needs to discover additional resources or providers within the plugin's context.

### 6.2. Example using URLClassLoader

Simple example for a classpath-based plugin:

~~~java
URL[] pluginJars = {
    pluginJarUrl
};

ClassLoader apiLoader = Formatter.class.getClassLoader();

try (URLClassLoader pluginLoader =
        new URLClassLoader(pluginJars, apiLoader)) {

    ServiceLoader<Formatter> providers =
            ServiceLoader.load(Formatter.class, pluginLoader);

    for (Formatter formatter : providers) {
        System.out.println(formatter.format("hello"));
    }
}
~~~

The parent of `pluginLoader` is the loader that defined the `Formatter` API. Therefore, when the plugin loader needs to load `Formatter`, it can delegate to the parent and receive the shared interface definition. `JsonFormatter` is found in the plugin JAR.

`URLClassLoader` implements `Closeable`. Closing the loader closes the JAR/file resources opened by the loader. However, `close()` does not force the JVM to unload loaded classes. Class unloading can only occur when the loader and the classes it defined are no longer reachable and the JVM performs appropriate reclamation.

In real applications, ensure `ServiceLoader`, provider instances, threads, callbacks, caches, and TCCL no longer retain references to the plugin loader before expecting class unloading.

### 6.3. Do not let providers outlive the plugin lifecycle

`ServiceLoader` can look up and cache instantiated providers inside the `ServiceLoader` instance. If a `ServiceLoader` or provider instance is retained in a singleton belonging to a parent loader, that singleton can keep the plugin's class loader alive longer than intended.

When stopping a plugin:

1. Stop accepting new calls into the plugin.
2. Wait for running tasks and callbacks to complete.
3. Close resources owned by the plugin.
4. Clear references to provider instances and `ServiceLoader`.
5. Restore TCCL on involved threads.
6. Stop threads created by the plugin and shut down executors.
7. Close the `URLClassLoader` if using one.
8. Ensure parent registries/caches no longer hold references to plugin classes or objects.

Closing `URLClassLoader` is a resource-release step, not an unload-class command.

### 6.4. Avoid APIs returning types known only to the plugin loader

If the framework needs to retain objects after a plugin finishes, the API should use types shared in the parent loader or transfer data through neutral representations such as DTOs, byte arrays, `String`, or messages.

If the parent directly holds instances of classes defined by the plugin loader, those references can keep the plugin loader alive. Likewise, callbacks, proxies, lambdas, or exception objects from the plugin can also hold references to the plugin's class loader.

## 7. Class loader leaks related to TCCL

### 7.1. Long-lived threads can keep loaders alive

A thread holds a reference to its context class loader. If TCCL points to a web application loader or plugin loader, a living thread can keep that loader reachable.

~~~text
Long-lived worker thread
        |
        v
Thread.contextClassLoader
        |
        v
Web application class loader
        |
        +--> Application classes
        +--> Static fields
        +--> Loaded resources
        +--> Plugin objects
~~~

When undeploying an application, the container may clear its primary registries, yet a worker thread still retains the old TCCL. The class loader cannot be garbage-collected because a reference path remains from the thread.

Other loader-retaining sources can include:

- Threads created by the application that were never stopped.
- Executors or schedulers that remain active.
- `ThreadLocal` variables holding application objects.
- Static caches in parent-loader libraries holding `Class` or provider instances.
- Callbacks/listeners registered in global registries without being unregistered.
- Retained `ServiceLoader` instances or resource caches.

TCCL is a common source, though not the only cause, of class loader leaks.

### 7.2. Symptoms of a class loader leak

Some warning signs:

- On each redeploy, the number of class loaders increases.
- Metaspace grows steadily across repeated deploy/undeploy cycles.
- Heap dumps contain multiple instances of old `WebAppClassLoader` or `URLClassLoader`.
- Thread dumps show worker or timer threads from old applications still alive.
- Heap dominator trees show a reference path from `Thread` to `contextClassLoader`.
- Container logs warn about unstopped threads when an application undeploys.

Not every Metaspace increase is a class loader leak. Identify which loaders remain reachable and what is retaining them.

### 7.3. Restoring TCCL when stopping workers

If an application manages its own worker threads, stop the workers and clear contexts bound to the application before releasing the loader. For container-owned threads, do not arbitrarily modify a thread's TCCL outside a request/task scope; the container is responsible for setting context for the next use. The application must restore any changes it made itself.

A thread created by a plugin can have its TCCL set appropriately while running, but at the end of its lifecycle the thread must be stopped. Simply switching TCCL back to the system loader while leaving the thread running plugin code will still fail to release all references to the plugin loader.

## 8. Security boundaries and correctness

### 8.1. TCCL is not a sandbox

TCCL only selects which class loader is used for certain lookup operations. It is not a trustworthy security boundary for running untrusted code.

A plugin can execute Java code with the process's privileges once loaded and running in the same JVM. Omitting a class from TCCL does not guarantee a plugin cannot access other resources via loaders, reflection, APIs, or existing reference paths.

If you need to isolate untrusted code, use process boundaries, containers, or an appropriate isolation mechanism. Do not rely on class loaders or TCCL as a security sandbox.

### 8.2. Prefer explicit loaders when possible

TCCL is hidden per-thread state. APIs that accept an explicit loader make dependencies easier to read and test:

~~~java
ServiceLoader<Formatter> providers =
        ServiceLoader.load(Formatter.class, pluginLoader);
~~~

This approach is helpful when:

- Running in shared executors.
- Managing multiple plugin loaders.
- Executing asynchronous tasks.
- Needing reproducible test results.
- Wanting to avoid relying on container- or framework-set TCCL.

Use TCCL when integrating with APIs or frameworks designed to perform lookups via thread context. Whenever modifying TCCL, strictly limit the scope and restore the previous value.

### 8.3. Inspecting loaders and class sources

When a provider or resource is incorrect, log useful diagnostic details:

~~~java
Thread thread = Thread.currentThread();

System.out.println("thread = " + thread.getName());
System.out.println("tccl = " + thread.getContextClassLoader());
System.out.println("service loader = " + Formatter.class.getClassLoader());
System.out.println("provider loader = " + provider.getClass().getClassLoader());
~~~

Do not log only the class name. Two classes with the same name can come from different loaders. When needed, log the corresponding code source or resource URL to determine the actual JAR in use.

## 9. Diagnosing SPI and TCCL integration errors

| Symptom | Possible cause | What to check |
|---|---|---|
| `ServiceLoader` does not find provider | TCCL points to the wrong loader or provider descriptor is missing | Check TCCL, `META-INF/services`, and plugin JARs. |
| `ServiceConfigurationError` | Invalid provider, unloadable class, or not assignable | Check constructor/provider method, service type, and defining loaders. |
| `ClassCastException` despite identical class names | API loaded separately by multiple loaders | Compare defining loaders of the service interface and provider. |
| Resource returns `null` | Loader used does not see the resource | Compare TCCL with defining loader; check path and module/resource packaging. |
| Wrong config file read | Multiple resources with the same name or TCCL contaminated by previous task | Use `getResources`, log URLs, and restore TCCL in `finally`. |
| Plugin does not unload after undeploy | Threads, `ServiceLoader`, caches, or callbacks retain the loader | Heap dump, thread dump, and GC root analysis. |
| Error appears only in executor | Worker retains TCCL from creation time or task fails to restore | Check `ThreadFactory` and wrap each task in a context scope. |
| Provider works on classpath but not with modules | Module lacks `uses`/`provides` or uses wrong module layer | Check `module-info` and `ServiceLoader.load(layer, service)`. |

### 9.1. Inspecting ServiceLoader directly

When providers do not show up, check sequentially:

1. Is the service interface loaded by a common loader visible to both providers and framework?
2. Is the TCCL of the thread calling `ServiceLoader.load(service)` the loader containing the provider?
3. Does the `META-INF/services` file have the exact service interface name and provider name?
4. Is the provider JAR within the scope of the loader in use?
5. Does the provider have a public no-arg constructor as required by the classpath mechanism?
6. For named modules, do the modules declare appropriate `uses` and `provides`?
7. Is a faulty provider or missing provider dependency causing a failure?

You can inspect descriptor resources with:

~~~java
String serviceFile =
        "META-INF/services/" + Formatter.class.getName();

ClassLoader loader = Thread.currentThread().getContextClassLoader();
if (loader == null) {
    loader = Formatter.class.getClassLoader();
}

Enumeration<URL> urls =
        loader != null
                ? loader.getResources(serviceFile)
                : ClassLoader.getSystemResources(serviceFile);

while (urls.hasMoreElements()) {
    System.out.println(urls.nextElement());
}
~~~

If there are no URLs, the issue may lie in resource visibility or the loader. If descriptors exist yet `ServiceLoader` throws an error, check the provider contents and ability to load the implementation.
Once you know the specific plugin loader, use that loader directly instead of TCCL so diagnostics do not depend on thread context.

### 9.2. Investigating class loader leaks

When suspecting a leak:

- Capture a heap dump after several deploy/undeploy cycles.
- Locate old class loaders that remain reachable.
- Trace reference paths from threads, `ThreadLocal`, `ServiceLoader`, registries, or caches.
- Capture a thread dump to determine which application owns each thread and whether it is still alive.
- Inspect the TCCL of long-lived threads.
- Verify executors, schedulers, and listeners are stopped or unregistered on undeploy.

JFR can help observe class loading/unloading, threads, and allocations over time. A heap dump is usually required to pinpoint the exact objects retaining a loader.

## 10. Recommended integration pattern

A safe plugin integration workflow can include:

~~~mermaid
flowchart TD
    A["Initialize plugin loader"] --> B["Load shared API from parent"]
    B --> C["Load implementation from plugin loader"]
    C --> D["Discover providers via explicit loader or scoped TCCL"]
    D --> E["Instantiate and register providers"]
    E --> F["Run plugin in task with appropriate context"]
    F --> G["Stop accepting new tasks"]
    G --> H["Drain running tasks and callbacks"]
    H --> I["Close resources, unregister providers"]
    I --> J["Restore TCCL and stop threads"]
    J --> K["Clear references and close loader"]
~~~

Principles to maintain:

1. Shared APIs are defined by a common loader.
2. Implementations and private dependencies belong to the plugin loader.
3. Choose explicit loaders for `ServiceLoader` and resource lookups.
4. When TCCL is necessary, change it in a short scope and restore in `finally`.
5. For shared executors, set context per task rather than trusting worker TCCL.
6. Do not retain `ServiceLoader`/providers in parent singletons if they retain the plugin loader.
7. On undeploy, stop threads and tasks before closing the loader.
8. Verify class loader leaks via heap dumps and thread dumps across multiple lifecycle cycles.

## 11. Misconceptions to avoid

1. **Assuming TCCL is the defining class loader of the executing class.** TCCL is the loader provided by the thread for certain lookup operations; the class's defining loader does not change.
2. **Assuming TCCL is a new tier in the class loader tree.** It is a per-thread reference, not a new parent–child relationship.
3. **Assuming every class loading API automatically uses TCCL.** Only APIs designed to use the context loader do so; other APIs use the defining loader or an explicitly passed loader.
4. **Assuming the system class loader and TCCL are always identical.** TCCL can vary per thread and change at runtime.
5. **Assuming tasks submitted to an executor inherit the submitting thread's TCCL.** Workers normally inherit TCCL when created; tasks do not automatically update the worker's context.
6. **Assuming setting TCCL to the plugin loader fixes all `ClassCastException` errors.** If an interface is defined twice by two loaders, type identities still differ.
7. **Assuming `ServiceLoader` always searches the entire JVM classpath for providers.** It searches according to the loader or module layer chosen by the API.
8. **Assuming closing `URLClassLoader` immediately unloads classes.** `close()` releases open resources; class unloading requires the loader to become unreachable.
9. **Assuming switching TCCL back to the system loader is enough to stop a plugin.** Threads can still hold plugin objects, callbacks, or stack frames; threads must be stopped and all references released.
10. **Assuming TCCL is a security mechanism.** TCCL does not isolate untrusted code from the Java process.
11. **Assuming a resource name yields only one result.** Multiple JARs can provide identically named resources; use `getResources` when listing and merging is required.
12. **Assuming a shared static `ServiceLoader` is always safe for plugin lifecycles.** Cached instances and providers can keep a plugin's class loader alive after the plugin stops.

## Conclusion

The thread context class loader allows running code to request class and resource lookups using a loader attached to the current thread. It solves an important need in environments where a framework lives in a parent loader and applications or plugins live in child loaders, particularly with `ServiceLoader` and SPIs.

TCCL is per-thread state, inherited at thread creation, and can persist on worker threads after a task completes. Therefore, prefer explicit loaders when APIs support them; when TCCL must be changed, save the old value and restore it in `finally`. When stopping a plugin or undeploying an application, stop threads, release `ServiceLoader`/providers/caches, restore context, and clear all references to the loader. TCCL helps integrate class loader namespaces, but does not replace shared API design, lifecycle management, or security boundaries.
