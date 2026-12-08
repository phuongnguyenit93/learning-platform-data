# Reproducing Classloader Conflicts and Leaks After Redeploy

A Tomcat application can run reliably for long periods yet steadily grow in memory after every redeploy. A frequent cause is resources created by the application surviving after the context stops: background threads never stopped, `ThreadLocal` values never removed, or a shared registry continuing to hold objects from the prior deployment. Those references keep the entire `WebappClassLoader` of the previous deployment alive.

This lab constructs a deliberate leak, observes stale classloaders after undeploy, distinguishes class-identity conflicts from classloader leaks, and then fixes resource lifecycle cleanup so repeated redeploys do not accumulate stale threads or classloaders.

## Objectives

After this lesson, you will be able to:

- Explain why two classes with the same name loaded by different classloaders are distinct class types.
- Create a thread retaining a reference to `WebappClassLoader` to reproduce a leak after undeploy.
- Recognize warning signs in Tomcat logs, classloader statistics, and heap dumps.
- Trace reference chains from GC Roots to a retained classloader.
- Shut down executors, clean `ThreadLocal` entries, and unregister callbacks at the proper point in the application lifecycle.
- Verify the fix across multiple consecutive deploy and undeploy cycles.

## 1. Understanding Classloaders in Tomcat

Tomcat creates a dedicated classloader for each web application. Typical hierarchy:

~~~text
Bootstrap ClassLoader
        |
Platform ClassLoader (JDK 9+)
        |
System ClassLoader
        |
Common ClassLoader
        |
        +---------------------------+
        |                           |
WebappClassLoader A           WebappClassLoader B
        |                           |
WEB-INF/classes              WEB-INF/classes
WEB-INF/lib/*.jar            WEB-INF/lib/*.jar
~~~

`Common ClassLoader` supplies libraries shared by Tomcat and web applications. Each web application receives its own `WebappClassLoader` to isolate classes and libraries inside the WAR. Tomcat configurations may also introduce Shared or Server classloaders, though the principle that each application owns an isolated classloader remains central.

On JDK 8, the `Platform ClassLoader` slot in the diagram corresponds to the Extension ClassLoader.

By default, `WebappClassLoader` generally checks the web application's classes before delegating to the parent, while certain core platform and container API packages follow protected delegation rules. The `delegate` attribute alters delegation order. When investigating a specific class, inspect both JAR locations and which classloader actually defined that class.

**A Java class's runtime identity consists of its binary name plus the classloader that defined it.** If two `WebappClassLoader` instances each load `com.example.dto.Customer`, the JVM treats them as two incompatible types despite identical package and class names. This leads to errors such as:

~~~text
ClassCastException: com.example.dto.Customer cannot be cast to
com.example.dto.Customer
~~~

On modern JDKs, the full exception message typically prints both distinct classloaders in the description. This occurs when a shared library retains or returns an instance created by an earlier deployment while new code casts it to the same class name defined by the new `WebappClassLoader`.

On redeploy, Tomcat stops the old context and creates a fresh classloading environment for the redeployed context. Old classes are garbage-collected only when the old classloader and every object it defined have zero strong reference paths from GC Roots. Stopping the context alone does not guarantee that cleanup.

### How Does a Classloader Leak Differ from an Ordinary Memory Leak?

A retained old classloader pins down:

- Object instances created from the previous deployment's classes.
- Loaded classes and their metadata in Metaspace.
- Threads, `Runnable`s, proxies, listeners, caches, or registries referencing the app's classes and instances.
- Off-heap resources such as sockets, file handles, timers, or connections left unclosed.

The heap holds Java objects. Metaspace stores class metadata in JVM native memory. If an old classloader cannot be collected, its class metadata cannot be freed either. Consequently, loaded class counts and Metaspace usage climb across repeated redeploys. Still, rising Metaspace alone does not confirm a classloader leak; you must trace the reference chain retaining the loader.

Reference cycles wholly internal to a single classloader do not automatically leak. For example, a static field inside an application class referencing another instance from the same app is collected alongside the classloader once external references disappear. Leaks arise when an object outliving the application holds a class, instance, or classloader from the application.

## 2. Preparing the Lab Environment

Use a dedicated Tomcat installation in a test environment along with a JDK containing `jcmd`. Never run deliberate leak reproductions in production.

Examples below target Tomcat 10.1 or later and Jakarta Servlet 6.0. For Tomcat 9, change `jakarta.servlet.*` imports to `javax.servlet.*` and pick the Servlet API matching that Tomcat release.

Minimal source layout:

~~~text
classloader-lab/
  pom.xml
  src/
    main/
      java/
        lab/
          LeakyLifecycleListener.java
      webapp/
        WEB-INF/
          web.xml
~~~

Declare the Servlet API as container-provided without packaging it inside the WAR:

~~~xml
<dependency>
    <groupId>jakarta.servlet</groupId>
    <artifactId>jakarta.servlet-api</artifactId>
    <version>6.0.0</version>
    <scope>provided</scope>
</dependency>
~~~

Use the Maven WAR Plugin per your project setup. The key element of this lab is a listener loaded by `WebappClassLoader` and invoked on context startup and shutdown.

## 3. Reproducing a Thread Retaining WebappClassLoader

Create the following listener. It intentionally spawns a background thread and fails to stop it when the context is undeployed.

~~~java
package lab;

import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;

public final class LeakyLifecycleListener
        implements ServletContextListener {

    private Thread worker;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        ClassLoader appLoader = getClass().getClassLoader();
        String contextPath = event.getServletContext().getContextPath();

        worker = new Thread(new Runnable() {
            @Override
            public void run() {
                while (!Thread.currentThread().isInterrupted()) {
                    try {
                        Thread.sleep(1000L);
                    } catch (InterruptedException ex) {
                        Thread.currentThread().interrupt();
                    }
                }
            }
        }, "lab-leak-" + contextPath);

        worker.setDaemon(true);

        // Intentionally retain the web application's classloader on the thread.
        worker.setContextClassLoader(appLoader);
        worker.start();

        System.out.println(
            "LAB_START context=" + contextPath
            + " loader=" + appLoader
            + " loaderId=" + System.identityHashCode(appLoader)
            + " thread=" + worker.getName()
        );
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        System.out.println(
            "LAB_STOP context="
            + event.getServletContext().getContextPath()
            + " - thread is intentionally left running"
        );

        // DELIBERATE BUG: fails to interrupt or wait for worker termination.
    }
}
~~~

Register the listener in `WEB-INF/web.xml`:

~~~xml
<listener>
    <listener-class>lab.LeakyLifecycleListener</listener-class>
</listener>
~~~

The running thread holds a reference to the `Runnable` defined by the application. Its `ContextClassLoader` is also set directly to `WebappClassLoader`. Live threads act as GC Roots in the JVM; both `contextClassLoader` and the `Runnable` retain the previous deployment's classloader.

Marking the thread as a daemon does not solve the leak. Daemon threads simply avoid blocking JVM exit, yet they remain alive past undeploy and retain the old classloader.

### Reproduction Steps

1. Build the WAR and deploy it to Tomcat at a context path such as `/classloader-lab`.
2. Inspect logs and record the `LAB_START` line, loader identity, and thread name.
3. Use Tomcat Manager to undeploy the context or perform your lab's deploy/undeploy step.
4. Read logs to verify `contextDestroyed` executed.
5. Redeploy the same WAR. Record the new loader identity and new thread name.
6. Repeat the undeploy/deploy cycle several times.

Tomcat normally logs a warning like this when detecting threads spawned by a web application still running after context stop:

~~~text
The web application [...] appears to have started a thread named
[...] but has failed to stop it. This is very likely to create a memory leak.
~~~

Exact wording and detection depth depend on the Tomcat version. Such warnings warrant investigation, though they do not map out every reference path holding the classloader. Repeating the lab leaves multiple threads sharing the same name prefix and multiple old `WebappClassLoader` instances alive simultaneously.

Do not draw conclusions from a single check immediately after undeploy. Some objects take time to become unreachable, and GC runs nondeterministically. Observe trends across multiple cycles and inspect heap dumps when pinpointing root causes.

## 4. Reproducing Same-Name Class Conflicts Across Classloaders

Classloader leaks and class identity conflicts are related but distinct issues:

- **Classloader leak:** an old classloader remains alive after its web application undeploys.
- **Class identity conflict:** the same class name is defined by two separate classloaders, causing casts or object handoffs to fail.

A classic trigger is placing an API JAR both in Tomcat's shared library directory and inside `WEB-INF/lib`. Shared library code instantiates or returns objects typed via `Common ClassLoader`, while web app code loads a duplicate definition from `WebappClassLoader`.

The snippet below illustrates comparing two class definitions. It shows divergence only when the two loaders actually define separate copies; if one delegates and both resolve from the parent loader, the references are equal.

~~~java
Class<?> fromLoaderA =
    Class.forName("com.example.dto.Customer", true, loaderA);

Class<?> fromLoaderB =
    Class.forName("com.example.dto.Customer", true, loaderB);

System.out.println(fromLoaderA == fromLoaderB);
System.out.println(fromLoaderA.getClassLoader());
System.out.println(fromLoaderB.getClassLoader());
~~~

If the two classloaders defined separate copies, equality evaluates to `false`. An instance of the first cannot be cast to the second.

### How to Fix

- Pick one authoritative location to define APIs or DTOs shared across components.
- If Tomcat shared libraries require that API, remove the duplicate JAR from `WEB-INF/lib` so all callers share the parent loader's definition.
- If web applications do not need to exchange instances, package libraries individually inside each WAR and never pass instances across classloader boundaries.
- Never retain application instances, `Class`, `Method`, proxies, or callbacks in static caches of shared libraries past context stop.
- Purge stale application entries from shared registries and caches when the context stops.

Never judge class compatibility solely by class name. Record both the object's classloader and the target type's classloader. Identical class names never prove identical runtime types.

## 5. Tracing References Retaining an Old Classloader

Start with Tomcat logs and JVM diagnostics. On HotSpot JVMs, find Tomcat's PID and run:

~~~bash
jcmd -l
jcmd <PID> VM.classloader_stats
jcmd <PID> GC.class_histogram
~~~

`VM.classloader_stats` lists active classloaders and loaded class counts per loader. `GC.class_histogram` shows live instance counts by class. Available commands and columns vary by JDK; run `jcmd <PID> help` if a command is unsupported.

To trace full reference chains, capture a heap dump in your lab environment:

~~~bash
jcmd <PID> GC.heap_dump /tmp/tomcat-classloader-lab.hprof
~~~

Heap dumps pause the JVM, consume substantial disk space, and impact running processes. Run them only with adequate disk space and acceptable lab impact.

Open the heap dump in Eclipse Memory Analyzer Tool (MAT), locate instances of `org.apache.catalina.loader.ParallelWebappClassLoader` or the base `WebappClassLoader` matching your Tomcat version, and run **Path to GC Roots** to see what keeps the loader alive. Common paths include:

| Heap Reference Path | Likely Cause | Resolution |
|---|---|---|
| Thread -> contextClassLoader -> WebappClassLoader | Unstopped background thread | Shut down executor or thread in `contextDestroyed` |
| Thread -> target/Runnable -> app class | Background task running or thread retained | Stop task and clear reference |
| Thread -> ThreadLocalMap -> Entry.value -> app object | `ThreadLocal` on long-lived thread never removed | Call `remove()` inside `finally` |
| Common-loaded singleton -> cache -> app object | Shared library holds WAR instance | Clear cache entries on context stop |
| DriverManager -> JDBC Driver -> app class | App-registered driver never deregistered | Close pool and deregister app-owned drivers |
| MBeanServer -> MBean or listener -> app class | MBean/listener never unregistered | Unregister on lifecycle shutdown |
| Runtime -> shutdown hook -> app class | Registered shutdown hook still active | Unregister hook when context stops |

For Metaspace tracking, inspect native memory statistics if the JVM started with Native Memory Tracking enabled:

~~~bash
jcmd <PID> VM.native_memory summary
~~~

This requires enabling Native Memory Tracking at JVM startup, e.g. `-XX:NativeMemoryTracking=summary`. It reveals native memory trends without replacing heap dumps for finding object retention paths.

You can also monitor JMX attributes on `java.lang:type=ClassLoading`, including loaded class count, total loaded classes, and unloaded classes. Distinguish active loaded classes from cumulative totals. Total loaded classes never drops on GC because it is a cumulative historical counter; watch currently loaded classes and unloaded class counts over time instead. Never diagnose a leak from a single isolated metric.

## 6. Common Sources That Retain Classloaders

### Threads and Executors

Application-spawned threads left running past context shutdown are the easiest leak to reproduce. Threads started by `Timer`, `ScheduledExecutorService`, `ExecutorService`, or background libraries must all be managed.

A thread can retain a classloader via its `ContextClassLoader`, `Runnable`, `Callable`, thread-local values, or stack frames of running tasks. Daemon status never substitutes for stopping threads. Interruption is also cooperative; tasks must handle `InterruptedException` and exit cleanly.

### ThreadLocal

`ThreadLocal` commonly holds request contexts, user contexts, or tracing metadata. Tomcat worker threads are reused across requests. Setting a `ThreadLocal` without removing it leaves stale objects attached to the thread beyond the request.

`ThreadLocalMap` uses weak references for keys, yet values remain strong references. Even after a key is collected, stale entries can retain values until the map expunges slots. If a value references a class defined by `WebappClassLoader`, that classloader stays pinned.

Use `try`/`finally` to guarantee removal:

~~~java
package lab;

import java.io.IOException;

import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.FilterConfig;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;

public final class RequestContextFilter implements Filter {

    private static final ThreadLocal<RequestContext> CURRENT =
        new ThreadLocal<>();

    private static final class RequestContext {
        private final String remoteAddress;

        private RequestContext(String remoteAddress) {
            this.remoteAddress = remoteAddress;
        }
    }

    @Override
    public void init(FilterConfig config) {
    }

    @Override
    public void doFilter(ServletRequest request, ServletResponse response,
                         FilterChain chain)
            throws IOException, ServletException {
        try {
            CURRENT.set(new RequestContext(request.getRemoteAddr()));
            chain.doFilter(request, response);
        } finally {
            CURRENT.remove();
        }
    }

    @Override
    public void destroy() {
    }
}
~~~

Here `RequestContext` is defined by `WebappClassLoader`. Leaving it in a Tomcat thread's `ThreadLocalMap` after request completion can pin the old classloader. Always call `remove()` inside `finally` so both normal returns and exceptions clean up.

### JDBC Drivers and Connection Pools

Drivers registered globally via `DriverManager` can retain the classloader that loaded the driver. If an application bundles its own JDBC driver, close application-owned connection pools and connections, then deregister drivers loaded by the application's own classloader.

Illustrative snippet inside a context listener:

~~~java
ClassLoader appLoader = getClass().getClassLoader();
Enumeration<Driver> drivers = DriverManager.getDrivers();

while (drivers.hasMoreElements()) {
    Driver driver = drivers.nextElement();

    if (driver.getClass().getClassLoader() == appLoader) {
        DriverManager.deregisterDriver(driver);
    }
}
~~~

This snippet illustrates filtering for drivers loaded by the app classloader. Run it during context shutdown with proper `SQLException` handling after closing the pool. Never deregister drivers managed by Tomcat or shared container components.

### Shared Registries, MBeans, and Caches

Libraries placed in `Common ClassLoader` outlive individual web applications. If a library singleton holds a listener, callback, `Class`, proxy, or instance from a WAR, that WAR's classloader stays alive.

Whenever registering MBeans, listeners, JDBC drivers, or callbacks with shared components, store registration handles so you can unregister exact entries in `contextDestroyed`. Shared caches need per-application/per-context clear or remove APIs; never wipe an entire shared cache still used by sibling apps.

### Timers and Shutdown Hooks

`Timer` spawns its own thread; call `cancel()` and `purge()` on shutdown. Shutdown hooks registered with `Runtime` live until JVM exit; a hook referencing app classes pins the classloader for Tomcat's entire lifetime. If a shutdown hook is truly needed, retain the `Thread` reference and remove it on context stop, handling the case where JVM shutdown has already begun.

## 7. Fixing the Lab with Executor Lifecycle Management

Replace the leaky listener with one managing an executor. The following example creates an application scheduler and shuts it down cleanly on context destruction.

~~~java
package lab;

import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;

import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.TimeUnit;

public final class ManagedLifecycleListener
        implements ServletContextListener {

    private ScheduledExecutorService scheduler;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        ThreadFactory factory = new ThreadFactory() {
            @Override
            public Thread newThread(Runnable task) {
                Thread thread = new Thread(task, "lab-managed-worker");
                thread.setDaemon(true);
                return thread;
            }
        };

        scheduler = Executors.newSingleThreadScheduledExecutor(factory);

        scheduler.scheduleWithFixedDelay(new Runnable() {
            @Override
            public void run() {
                try {
                    // Replace with actual periodic application work.
                    Thread.sleep(250L);
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            }
        }, 0L, 1L, TimeUnit.SECONDS);
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        if (scheduler == null) {
            return;
        }

        scheduler.shutdownNow();

        try {
            if (!scheduler.awaitTermination(5L, TimeUnit.SECONDS)) {
                System.err.println(
                    "Managed worker did not terminate within timeout"
                );
            }
        } catch (InterruptedException ex) {
            scheduler.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
~~~

In real apps, replace `sleep` with cooperatively cancelable work. If tasks block on I/O, close underlying streams/sockets or use timeouts so they exit. If a task ignores interrupts or hangs in non-cancelable calls, `shutdownNow` cannot guarantee termination; fix why the task fails to stop and log adequate diagnostics.

Notice `ThreadFactory` does not attempt to swap `ContextClassLoader` to a parent loader. Because the thread serves only this application, the real goal is terminating it on app stop. Swapping `ContextClassLoader` alone does not release `Runnable`, stack frames, or application objects referenced by the thread.

Apply the same discipline to every resource outliving a single request:

- Retain handles to every executor, scheduler, `Timer`, listener, and hook created by the app.
- Stop accepting new tasks as soon as context shutdown starts.
- Cancel or drain in-flight tasks and close external connections and resources.
- Clear `ThreadLocal` values in `finally` on every request or task.
- Unregister entries from shared registries and close app-owned pools.
- Await thread termination for a bounded duration and log clearly if any thread refuses to stop.

## 8. Verifying After the Fix

Build the fixed WAR and redeploy to the lab Tomcat instance. Perform multiple consecutive deploy/undeploy cycles while saving logs and metrics per cycle.

Healthy verification shows:

1. Each deployment creates a fresh classloader, identifiable via logged identity hash.
2. On undeploy, the listener stops the scheduler and app-created threads exit within timeout.
3. Tomcat no longer emits warnings about lingering lab background threads after context stop.
4. After GC with no valid references remaining, heap dumps contain no GC Root paths pinning old `WebappClassLoader` instances.
5. Old classloader counts and Metaspace usage stop climbing steadily across redeploys.

Do not expect loaded class counts to drop back to the exact initial count immediately. Tomcat, the JVM, and shared libraries load classes naturally during normal operation. What matters is verifying old app classloaders are no longer pinned by threads or registries once app resources have shut down.

If old loaders still appear in heap dumps, do not immediately insert `System.gc()` calls or raise heap limits. Run **Path to GC Roots**, trace the first strong reference outside `WebappClassLoader`, and fix the component owning that reference. Enlarging heap or Metaspace only delays symptoms while the underlying retention path remains.

## 9. Investigation Workflow in Real Environments

When operators report post-deploy errors or Metaspace climbing across releases, follow this sequence:

1. Record Tomcat version, JDK version, deployment mechanism, and how many reloads/undeploys occurred.
2. Read logs around context stop, checking warnings for lingering threads, JDBC drivers, `ThreadLocal` entries, and unclosed resources.
3. Compare `VM.classloader_stats` before and after one deploy cycle under comparable load.
4. If the upward trend persists, capture a heap dump during an appropriate maintenance window and trace GC Root paths.
5. Identify the owner creating the strong reference: thread, executor, `ThreadLocal`, registry, driver, MBean, or cache.
6. Fix lifecycle cleanup at the resource owner and redeploy.
7. Re-verify across multiple deploy cycles while tracking requests, thread counts, heap, and Metaspace.

Tomcat includes best-effort leak detection and cleanup mechanisms on web application stop. They help surface bugs and mitigate common cases, yet they cannot safely force-stop arbitrary threads or understand how to purge custom third-party registries. Applications remain responsible for cleaning up resources they allocate.

Never call `Thread.stop` to forcibly kill threads. Never rely on Tomcat automatically cleaning all `ThreadLocal` entries or deregistering arbitrary resources. Never treat enlarging heap, enlarging Metaspace, or calling `System.gc()` as root-cause fixes; locate and sever the reference retaining the old classloader.

## 10. Practice Exercises

**Exercise 1 — Identifying Class Identity**

Place the same DTO JAR inside two separate web applications. Log the DTO's classloader in each app. Explain why instances cannot be exchanged directly across an API expecting the DTO type defined by the sibling loader.

**Exercise 2 — Reproducing a ThreadLocal Leak**

Create a Filter storing an application-defined object in a `ThreadLocal` without calling `remove()`. Send multiple requests, undeploy the app, and inspect a heap dump. Then add `finally`/`remove()` and compare GC Root paths.

**Exercise 3 — Reproducing a Registry Leak**

Create a shared registry or simulate one using a singleton loaded from a parent loader. Register a web-app-defined callback, undeploy without unregistering, and inspect a heap dump. Add an unregister API and verify the old classloader is freed.

**Exercise 4 — Writing a Verification Report**

Execute at least five deploy/undeploy cycles for both the buggy and fixed builds. Record surviving lab threads, observed `WebappClassLoader` instances, loaded class counts, and Metaspace usage. Explain the limitations of each metric and base conclusions on heap dump reference paths.

## 11. Self-Check Questions

1. Why can two classes with identical fully qualified names still trigger `ClassCastException`?
2. Through which references can a running thread pin a `WebappClassLoader`?
3. Why can a daemon thread still cause a classloader leak?
4. Why can `ThreadLocalMap` values still retain a classloader despite weak keys?
5. When does a static cache actually pin a web application's classloader?
6. Why is the cumulative total loaded classes metric unsuitable for confirming old classes unloaded?
7. Which question do heap dumps and Path to GC Roots answer that Tomcat logs cannot?
8. Why should `shutdownNow` be paired with interrupt handling and `awaitTermination` checks?
9. Which resources must be closed or deregistered inside `contextDestroyed`?
10. Why does increasing Metaspace fail to fix the root cause of a classloader leak?

A Tomcat application redeploys safely when every thread, task, `ThreadLocal`, and shared registration created by the app terminates or unregisters alongside the context lifecycle. To prove it, combine Tomcat logs, classloader statistics, and GC Root reference paths from heap dumps.
