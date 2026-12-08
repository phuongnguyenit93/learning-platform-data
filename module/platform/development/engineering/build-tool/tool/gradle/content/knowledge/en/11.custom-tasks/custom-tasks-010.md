# Shared Build Services, Resource Lifecycles, and Concurrency Limits

## 1. Objectives and use cases

In a Gradle build with many projects and tasks, certain jobs need **the same expensive or limited resource**: a test server, an external service connection, an HTTP client, a computation cache, a port allocator, or a license permitting only a bounded number of concurrent sessions. If every task creates and closes its own resource, the build wastes startup time and risks conflicts. Storing connections in static variables or build script globals makes it difficult for Gradle to manage lifecycles, the task graph, the configuration cache, and parallel execution.

A **Shared Build Service** is a Gradle-managed object allowing multiple tasks within **the same build** to share state or resources. It provides three primary capabilities:

1. **Lazy registration:** registers the service without necessarily instantiating it during configuration.
2. **Managed lifecycle:** instantiates on demand; if the service implements **AutoCloseable**, Gradle calls **close()** when the instance is no longer needed.
3. **Concurrency coordination:** the **maxParallelUsages** property caps how many tasks Gradle allows to use the service concurrently, provided tasks declare usage properly.

By the end of this lesson, you will be able to write services with or without parameters, use **gradle.sharedServices.registerIfAbsent**, connect services to tasks via **usesService** or **@ServiceReference**, pick suitable limits, handle thread safety, verify with a Java 17 example, and diagnose CI issues.

## 2. Definition and scope of a Build Service

~~~text
                         ONE GRADLE BUILD
+---------------------------------------------------------+
| gradle.sharedServices (BuildServiceRegistry)            |
|                                                         |
|   registerIfAbsent("gate", GateService, spec)           |
|                      |                                  |
|                      v                                  |
|               Provider<GateService>                     |
|                      |                                  |
|            +---------+----------+                       |
|            |                    |                       |
|            v                    v                       |
|      :app:useGate           :lib:useGate                |
|       usesService             usesService               |
|            |                    |                       |
|            +---------+----------+                       |
|                      v                                  |
|               GateService instance                      |
|                  created on demand                      |
|                      |                                  |
|                AutoCloseable.close()                    |
|                  when no longer needed                  |
+---------------------------------------------------------+
~~~

A service's scope is **one Gradle build**, not individual Projects. Tasks from different subprojects can share one instance supplied by the build's registry. However, never stretch this concept into a system-wide singleton:

- Two separate **./gradlew** invocations do not necessarily share a service instance.
- Two Gradle daemons or two CI runners do not share a resource lock just because their services have the same name.
- A composite build contains independent builds; never assume all included builds share one single registry.
- With the configuration cache, live service instances are not persisted for reuse like an open socket/connection across separate builds.

**BuildService<T extends BuildServiceParameters>** is the service interface. Implementation classes are typically **abstract** so Gradle generates managed instances. If no parameters are needed, use **BuildServiceParameters.None**. With parameters, define a type implementing **BuildServiceParameters** with typed properties.

A Build Service does not automatically act as a **task input**, **task dependency**, file-sharing layer, or whole-build controller. Those responsibilities still belong to the task graph and input/output APIs.

## 3. Choosing appropriate use cases

| Need | Should use Build Service? | Notes |
| --- | --- | --- |
| Many tasks sharing one HTTP client | Yes | Client must be thread-safe or access coordinated |
| Many integration tests needing one temporary server | Yes | Start/stop within lifecycle, timeouts, and cleanup |
| License allowing only one task at a time in a build | Yes | `maxParallelUsages=1` and every task must declare usage |
| In-memory cache of computed results | Possibly | Cache must be thread-safe; must never cause wrong task outputs |
| Task A creates a file, Task B reads it | Do not replace input/output Providers | Use `RegularFileProperty`, `@OutputFile`, `@InputFile` |
| Task B must run after Task A | Do not replace `dependsOn` | Use dependencies or task output providers |
| Rate-limiting requests across an entire company | Insufficient alone | Needs server/database/shared quota or distributed locks |
| Writing production deployment results | Never do that in `close()` | Use a dedicated task with explicit status, outputs, and errors |

Key takeaway: **Services solve resource sharing and usage coordination**, whereas **Tasks** perform verifiable work and produce outputs. Never cause Gradle to bypass input/output tracking simply because two tasks share an object.

## 4. Defining a Build Service

### 4.1. Parameterless case

Illustrative Java class:

~~~java
import org.gradle.api.services.BuildService;
import org.gradle.api.services.BuildServiceParameters;

public abstract class LabelService
        implements BuildService<BuildServiceParameters.None>, AutoCloseable {

    public String decorate(String text) {
        return "SERVICE: " + text;
    }

    @Override
    public void close() {
        System.out.println("SERVICE CLOSED");
    }
}
~~~

This is an **illustrative class**, not a standalone runnable project file. To use it in a build, place it inside a plugin or **buildSrc**; if packaged, directory paths and imports must match. Never implement **getParameters()** yourself: Gradle supplies the proper implementation.

**AutoCloseable** is optional. If holding no resources needing cleanup, implementing `close` is not mandatory. For clients/servers/file handles, implement `close` to invoke the resource's shutdown API. Avoid generating artifacts or publishing inside **close()** because it is not a normal task with tracked outputs or failures.

### 4.2. Service with parameters

Often a host, port, environment name, or timeout is needed. Define a type with getters following JavaBeans conventions:

~~~java
package example.build;

import org.gradle.api.provider.Property;
import org.gradle.api.services.BuildService;
import org.gradle.api.services.BuildServiceParameters;

public abstract class PrefixService
        implements BuildService<PrefixService.Params> {

    public interface Params extends BuildServiceParameters {
        Property<String> getPrefix();
    }

    public String decorate(String text) {
        return getParameters().getPrefix().get() + text;
    }
}
~~~

In a build script with **PrefixService** on its classpath:

~~~groovy
import example.build.PrefixService

def serviceProvider = gradle.sharedServices.registerIfAbsent(
    'prefixService',
    PrefixService
) {
    parameters.prefix.set('Report: ')
}
~~~

Key points:

- **getPrefix()** is a Gradle-managed getter, corresponding to **parameters.prefix** in Groovy DSL. Do not invent custom methods like **prefix()** expecting Gradle to recognize them automatically.
- Values should be stable and typed. For URLs, ports, or paths, configure via appropriate Providers/Properties.
- **getParameters()** is implemented by Gradle; never implement it in the service.
- **maxParallelUsages** is not a business parameter on **Params**. It is a property on **BuildServiceSpec**.
- Secrets should not be hardcoded into committed scripts or printed to logs; use secure secret-provisioning mechanisms and restrict access.

## 5. registerIfAbsent and Providers

Groovy DSL syntax for registering a service:

~~~groovy
def gateProvider = gradle.sharedServices.registerIfAbsent(
    'sharedGate',
    GateService
) {
    maxParallelUsages.set(1)
}
~~~

**GateService** in this snippet is a class from your build logic, not a built-in class. **registerIfAbsent** uses the registration name to return the existing **Provider** if already registered, or registers a new one if absent. It does not instantiate the `GateService` object immediately when **build.gradle** is evaluated.

If a service already exists, subsequent registration calls may **not rerun their configuration actions**. Therefore, all callers sharing a name must agree on type, parameters, and limits; even better, centralize registration inside a shared plugin/convention.

**Do not eagerly call `gateProvider.get()` at the top level of `build.gradle`** just to check whether the service builds. Doing so initializes resources early, causes configuration-time side effects, and complicates the configuration cache. Keep the Provider and retrieve the instance only when a task actually uses it.

## 6. Two ways to connect tasks to services and concurrency limits

### 6.1. `@Internal` + `set(provider)` + `usesService`

On a custom task declaring the property:

~~~java
@Internal
public abstract Property<GateService> getGate();
~~~

When configuring the task:

~~~groovy
tasks.register('workWithGate', UseGateTask) {
    gate.set(gateProvider)
    usesService(gateProvider)
}
~~~

Both snippets above are **API illustrations**, assuming **GateService**, **UseGateTask**, **gateProvider**, and annotation imports exist. This pattern has **two mandatory steps**:

1. **gate.set(gateProvider)** wires the provider into the task's property so the task can access the service.
2. **usesService(gateProvider)** notifies the scheduler that the task occupies a slot on the service. Only then is **maxParallelUsages** enforced.

Mark with **@Internal** because the service instance is not a business input Gradle should hash as an input value. Real inputs must be declared separately via **@Input**, **@InputFile**, **@InputFiles**.

For default task types using `doLast` closures, you can use it directly:

~~~groovy
def shared = gradle.sharedServices.registerIfAbsent('gate', GateService) {
    maxParallelUsages.set(1)
}

tasks.register('myWork') {
    usesService(shared)
    doLast {
        shared.get().runWork('myWork')
    }
}
~~~

Also an **illustrative snippet**, assuming **GateService** defines **runWork(String)**. The rule is **declaring `usesService`**, not merely holding a provider variable.

### 6.2. `@ServiceReference`

A modern custom task can declare:

~~~java
@ServiceReference("sharedGate")
public abstract Property<GateService> getGate();
~~~

When a registration named **sharedGate** of matching type exists, Gradle can automatically inject the provider and recognize task usage. In this case, there is no need to separately call **usesService** just to inform Gradle the task uses the service. If multiple services of the same type exist under different names, specify the name or pass the provider explicitly to avoid ambiguity.

Do not combine **@Internal** and **@ServiceReference** on the same property. Do not annotate a service with another input annotation expecting Gradle to handle it: service properties are supported via **@ServiceReference** or **@Internal**.

### 6.3. Indirect usage is not automatically detected completely by Gradle

If a task declares only service A, yet service A calls service B internally, the scheduler may not know the task is also consuming service B. Whenever B has a concurrency limit, declare usage of B **directly** on the task via **usesService(B)** or an appropriate **@ServiceReference**.

This explains situations where **maxParallelUsages=1 yet tasks still contend over a resource**: merely having a property in registration does not ensure every downstream resource call is throttled.

## 7. Lifecycle: registration, instantiation, usage, and closing

~~~text
CONFIGURATION
  registerIfAbsent("gate", GateService)
       |
       v
  Provider<GateService> wired into tasks
       |
       v
EXECUTION
  A task actually requests the service
       |
       v
  Gradle instantiates on demand
       |
       v
  Task uses instance; other tasks can share same instance
       |
       v
  All tasks using the service have finished
       |
       v
  Gradle releases instance when no longer needed
       |
       v
  AutoCloseable.close() if implemented by service
~~~

**If no task needs the service, registration may never create an instance**, so neither constructor nor `close` runs. A task included in the graph that never actually accesses the instance also does not necessarily trigger resource initialization.

Gradle calls **close()** sometime between the last task using the service finishing and the build ending; never rely on an exact log position for `close`. Use **try/finally** to release resources per invocation and **close()** to shut down resources belonging to the service as a whole.

### 7.1. Cleanup on failure

If a task action throws an exception, the service must still be designed so locks or sessions are not left dangling. For builds ending normally at the Gradle level despite task failure, Gradle cleans up services it created. However, on JVM crashes, hard process kills, or power loss, `close` cannot be guaranteed to run. External resources like licenses or DB locks should have **leases, timeouts, and fallback cleanup**.

### 7.2. Configuration cache

With the configuration cache, Gradle stores required configuration/parameters, **without freezing a live socket, HTTP client, or service instance** across subsequent builds. Services are recreated on demand. If you call `provider.get()` during configuration, an instance might be created and disposed after configuration, then recreated at execution; avoid assuming constructors run only once in every scenario.

**Register during configuration, use inside task actions**, and check configuration cache documentation before putting complex state or callbacks into services.

## 8. `maxParallelUsages` coordinates tasks, not individual threads

When registering:

~~~groovy
maxParallelUsages.set(1)
~~~

Gradle allows **at most one task declaring service usage** to access it at a time. With **2**, at most two tasks. If unset, Gradle imposes no service-specific task concurrency cap. When set, the value must be a positive integer.

| Setting | Meaning |
| --- | --- |
| **maxParallelUsages=1** | No more than one task using the same service concurrently |
| **maxParallelUsages=2** | No more than two tasks using the same service concurrently |
| Unset | No per-service cap applied |
| **--max-workers=4** | Global Gradle worker limit, distinct from per-service limits |
| **--parallel** | Lets Gradle schedule eligible tasks in parallel without bypassing service limits |

This limit **does not** serialize all tasks in the build. Tasks not using the service can still run in parallel per the scheduler. Nor does it mean a task using the service spawns only one thread or one request: if a task launches 20 threads internally, you need internal synchronization to cap actual connections.

**A Build Service must be thread-safe** because it can be accessed by multiple tasks, the Worker API, threads inside a task, or its limit may be raised later. Thread safety should never rely solely on `maxParallelUsages`.

This limit is not organization-wide: two separate builds each configured with limit 1 can still hit a shared server concurrently. For system-wide limits, enforce locks/distributed semaphores/quotas on the shared service itself.

## 9. Runnable example: Java 17 and two subprojects sharing a Build Service

The example below runs with a JDK 17+-compatible Gradle version, featuring two modules **:app** and **:lib**, both registering a service named **sharedGate** within one build. The service class lives in **buildSrc** and uses an **AtomicInteger** to track active concurrent usages. Both tasks set **usesService(gate)** with limit 1. `Thread.sleep(250)` is used solely to observe overlap; never use sleep as synchronization in production.

### 9.1. Structure

~~~text
shared-service-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
├── buildSrc/
│   ├── build.gradle
│   └── src/main/java/demo/build/SharedGate.java
├── app/
│   ├── build.gradle
│   └── src/main/java/demo/App.java
└── lib/
    └── build.gradle
~~~

Wrapper files are generated via **gradle wrapper** on a machine with a trusted Gradle CLI, then executed using **./gradlew** or **.\gradlew.bat** in the repo. **buildSrc** is Gradle build logic, not an included application module.

### 9.2. settings.gradle

~~~groovy
rootProject.name = 'shared-service-lab'
include ':app', ':lib'
~~~

### 9.3. buildSrc/build.gradle

~~~groovy
plugins {
    id 'java'
}

dependencies {
    implementation gradleApi()
}
~~~

**gradleApi()** supplies Gradle APIs to compile the service class. **buildSrc** is compiled before main build scripts reference **SharedGate**. The JDK running Gradle must be compatible; the Java app uses toolchain 17.

### 9.4. buildSrc/src/main/java/demo/build/SharedGate.java

~~~java
package demo.build;

import java.util.concurrent.atomic.AtomicInteger;
import org.gradle.api.services.BuildService;
import org.gradle.api.services.BuildServiceParameters;

public abstract class SharedGate
        implements BuildService<BuildServiceParameters.None>, AutoCloseable {

    private final AtomicInteger active = new AtomicInteger();

    public void use(String label) {
        int now = active.incrementAndGet();
        try {
            System.out.println("START " + label + " active=" + now);
            Thread.sleep(250);
            System.out.println("END " + label);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted: " + label, ex);
        } finally {
            active.decrementAndGet();
        }
    }

    @Override
    public void close() {
        System.out.println("CLOSE sharedGate");
    }
}
~~~

**AtomicInteger** ensures increments/decrements on **active** are free of data races. **finally** decrements the counter even if the task is interrupted. **close()** is called by Gradle when the instance is no longer needed; in real projects it closes resources (database connections, servers, clients) rather than just printing. **Thread.sleep** simulates work rather than enforcing concurrency policy.

### 9.5. Root build.gradle

~~~groovy
plugins {
    id 'base'
}

tasks.register('runAll') {
    group = 'verification'
    description = 'Run two tasks using the shared service'
    dependsOn ':app:useGate', ':lib:useGate'
}
~~~

**runAll** only declares two dependencies. It does not use the service itself and needs no slot.

### 9.6. app/build.gradle

~~~groovy
import demo.build.SharedGate

plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'demo.App'
}

def gate = gradle.sharedServices.registerIfAbsent('sharedGate', SharedGate) {
    maxParallelUsages.set(1)
}

tasks.register('useGate') {
    group = 'verification'
    usesService(gate)

    doLast {
        gate.get().use('app')
    }
}
~~~

The Application plugin creates the **run** task. **useGate** is a separate task holding the provider, declaring **usesService(gate)**, and retrieving the instance inside `doLast` rather than configuration.

### 9.7. lib/build.gradle

~~~groovy
import demo.build.SharedGate

plugins {
    id 'base'
}

def gate = gradle.sharedServices.registerIfAbsent('sharedGate', SharedGate) {
    maxParallelUsages.set(1)
}

tasks.register('useGate') {
    group = 'verification'
    usesService(gate)

    doLast {
        gate.get().use('lib')
    }
}
~~~

Both scripts use **the exact same registration name and implementation class** within the same Gradle build. **registerIfAbsent** does not create separate services per project. To remain independent of evaluation order, both specify the same limit of 1. In production, register centrally in a convention plugin rather than duplicating this snippet.

### 9.8. app/src/main/java/demo/App.java

~~~java
package demo;

public final class App {
    private record Greeting(String name) {
    }

    private App() {
    }

    public static void main(String[] args) {
        System.out.println("Java 17 OK: " + new Greeting("Gradle").name());
    }
}
~~~

**record** is supported by Java 17. Directory path, package, and class name must match above. The program uses only the Java standard library.

### 9.9. Run commands

Linux/macOS:

~~~bash
./gradlew --version
./gradlew --parallel --max-workers=4 runAll
./gradlew :app:run
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat --version
.\gradlew.bat --parallel --max-workers=4 runAll
.\gradlew.bat :app:run
~~~

Lines printed by the service when running **runAll** may appear in order like:

~~~text
START app active=1
END app
START lib active=1
END lib
CLOSE sharedGate
~~~

The **app/lib ordering is not fixed**: the scheduler may run `lib` before `app`. What to verify is that **START–END** windows never overlap when `maxParallelUsages=1`, and **active=1** for each usage. Where **CLOSE** appears depends on when Gradle releases the service after the last task finishes.

**Exact stdout of the Java program** when calling **:app:run**:

~~~text
Java 17 OK: Gradle
~~~

Gradle may also print task logs and build status. Calling **:app:run** alone does not trigger the service, because the Java task is not configured to use `gate`.

### 9.10. Running Java with javac to verify sources independently

Linux/macOS:

~~~bash
mkdir -p out
javac --release 17 -d out app/src/main/java/demo/App.java
java -cp out demo.App
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out
javac --release 17 -d out app\src\main\java\demo\App.java
java -cp out demo.App
~~~

Result:

~~~text
Java 17 OK: Gradle
~~~

`javac` verifies the Java source; only the Gradle **runAll** commands test the Build Service, task scheduling, and concurrency limits.

## 10. Experimenting with changing limits and observing

**Case A — keep limit=1:** Run **runAll --parallel --max-workers=4**. Expect tasks declaring usage not to be scheduled concurrently beyond one task at a time.

**Case B — change limit=2:** Replace **maxParallelUsages.set(1)** with **maxParallelUsages.set(2)** in **both modules** and rerun. You may see **START app active=1** and **START lib active=2** before an END line if the scheduler runs both tasks concurrently. Still, seeing no overlap in one run does not prove Gradle broken: concurrency is an opportunity, not a guarantee.

**Case C — intentionally omit usesService:** Temporarily remove **usesService(gate)** in one module while keeping **gate.get()**. Service limits are no longer fully declared to the scheduler. Overlap may occur despite limit=1 depending on scheduling. Restore the usage declaration immediately after testing. Never ship that test setup to production.

**Case D — never trigger the service:** Run only **:app:run**. Since this task never fetches the service, the provider need not instantiate it, so **CLOSE sharedGate** never prints. That is not an error.

**Case E — task throws an error:** Inside `use`, intentionally throw `IllegalStateException` before returning, keeping `finally`. The task must become `FAILED`; the counter still returns cleanly to its previous state, and Gradle attempts to close the service if the process stays alive normally. Never push test failures to release CI.

## 11. Thread safety and resource modeling issues

### 11.1. Unprotected mutable state

Bad example in a shared service:

~~~java
private int count;

public void increment() {
    count++;
}
~~~

Two threads incrementing concurrently can lose updates. Replace with:

~~~java
private final java.util.concurrent.atomic.AtomicInteger count =
        new java.util.concurrent.atomic.AtomicInteger();

public int increment() {
    return count.incrementAndGet();
}
~~~

`AtomicInteger` only protects operations on that single variable. When an invariant spans multiple fields, a map, a connection pool, or a transaction, use synchronized locks, concurrent collections, immutable state, or an appropriate protocol. **`maxParallelUsages` does not automatically protect multiple threads inside one task**.

### 11.2. Task limits alone may not cap real resources

If a task uses a service and spawns 10 concurrent work actions, the scheduler counts that as **one task using the service**, not 10 slots automatically. Therefore design a **Semaphore**, connection pool, or rate limiter inside the service whenever real resources are bounded per thread/request.

For globally monitored resources, enforce limits at the shared server/client. Two separate Gradle builds can each have `maxParallelUsages=1` and still hit the same DB simultaneously.

### 11.3. Producer–consumer cannot be replaced by Shared Build Services

Suppose task A generates **build/generated/data.json** and task B needs that file. Use file output Providers and task inputs so Gradle knows B depends on A. Never stash file data in a service field hoping Gradle infers dependencies.

~~~text
Producer task
  |
  +-- @OutputFile / Provider<RegularFile>
                   |
                   v
Consumer task -- @InputFile
~~~

**dependsOn(taskProvider)** or wiring output Providers expresses business ordering, whereas **maxParallelUsages** only coordinates shared resource usage. These are independent concepts; you may need both.

### 11.4. Never treat service state as automatic task input

If a task's output varies with a mutable service field unknown to Gradle, up-to-date checks and the build cache can return stale results. Declare real inputs/outputs via **@Input**, **@InputFile**, **@OutputFile**, and suitable Properties/Providers. If a task cannot safely be cached, configure caching policy intentionally rather than letting Gradle guess from the service.

## 12. Errors, cleanup, and configuration cache

A task can throw `GradleException` when an external API fails. Never catch it and print a fake "SUCCESS". Use `try/finally` to release per-call sessions and **AutoCloseable.close()** to close long-lived resources tied to the service lifecycle.

**`close()` is not guaranteed on hard process kills.** For external database transactions or servers, design timeouts, leases, idempotency, and fallback cleanup.

When enabling the configuration cache:

~~~bash
./gradlew --configuration-cache runAll
./gradlew --configuration-cache runAll
~~~

Gradle can persist configuration metadata when compatible, yet **service instances do not survive across builds**; a fresh instance is created whenever genuinely needed. Never store `Project`/`Task` objects or mutable script state inside a service to bypass configuration cache checks.

With the Worker API, Build Services can be passed via Providers to work actions in supported isolation modes. Current Gradle docs note limitations for classloader/process isolation in certain service-usage scenarios; check the documentation for your actual Gradle version. Never assume a task launching multiple workers counts as multiple service usage slots to the scheduler.

For monitoring task events, a Build Service can implement **OperationCompletionListener** paired with **BuildEventsListenerRegistry.onTaskCompletion(provider)**. This serves a different role from license/client coordination services; avoid mixing unrelated responsibilities into one service when logic and limits differ.

## 13. Quick diagnostic table

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Registered yet no instance/close observed | No task actually fetched the service | Check task graph, `provider.get`, `@ServiceReference` |
| Service initializes even when running `help` | Provider read during top-level configuration | Keep Provider lazy, read in task action |
| Limit=1 yet tasks still contend | Missing `usesService`, `@ServiceReference`, or indirect usage | Declare usage directly to Gradle |
| Limit=2 yet tasks run sequentially | Scheduler/worker count/graph lacks parallelism | Test tasks in two subprojects with `--parallel --max-workers` |
| Different projects create separate instances | Registration name, type, or build registry differs | Standardize name/type, verify build scope |
| `registerIfAbsent` across modules has differing settings | First registration wins initial configuration | Centralize policy in a plugin, avoid conflicting configs |
| `close` did not run on hard kill | JVM terminated abnormally | External timeouts/leases/cleanup |
| Service recreated under configuration cache | Instances are not cached; or eager-get in configuration | Do not expect instances to persist across builds |
| `@ServiceReference` not injected | Name/type mismatch, missing registration | Check annotation, registry, and provider |
| Task B reads uncreated file from Task A | Missing input/output wiring or task dependency | Use `Provider<RegularFile>`, `dependsOn` if needed |
| Task `UP-TO-DATE` even though service data changed | Service state not declared as task input | Declare explicit business inputs |
| Race condition in map or counter | Non-thread-safe mutable state | Atomics/concurrent collections/locks |
| CI exhausts licenses despite limit=1 | Multiple independent builds/runners | Enforce coordination at server/license system |
| Build hangs | Connection/lock unreleased or missing request timeout | `try/finally`, timeouts, diagnostic logging |

## 14. Self-check and practice workflow

When suspecting a Build Service misbehaves, ask in order:

1. Are you using the right Gradle Wrapper and build root?
2. Does **registerIfAbsent** share the same name/type across projects?
3. Is the task under test actually in the task graph?
4. Does the task access the service during execution, or was it eagerly created during configuration?
5. Does the task use **@ServiceReference**, or **@Internal + set(provider) + usesService(provider)**?
6. Is **maxParallelUsages** a positive integer configured consistently?
7. Are there enough genuinely parallel tasks to test the limit?
8. Is internal service logic thread-safe with `try/finally`?
9. Under which conditions was `close` observed — configuration cache or hard kills?
10. Are task inputs/outputs explicit, without abusing the service to share files?

Useful commands:

~~~bash
./gradlew --version
./gradlew tasks --all
./gradlew --parallel --max-workers=4 runAll --info
./gradlew runAll --stacktrace
./gradlew --configuration-cache runAll
~~~

**runAll** is the example task name from section 9, not built into every Gradle build. `--info` logs help distinguish configuration, task execution, and service initialization errors; exact log order across modules is not fixed.

## 15. Review questions

1. Within what scope is a Build Service shared, and why can't it lock across two CI runners?
2. Why does `registerIfAbsent` return a Provider instead of immediately instantiating the service?
3. When a custom task marks a service property with **@Internal**, what complete steps are required?
4. When using **@ServiceReference("sharedGate")**, what does Gradle do automatically?
5. Does `maxParallelUsages=1` serialize every task in the build?
6. Why can one task spawning 20 threads still overload a server even with limit=1?
7. Why is `AutoCloseable.close()` not a publishing task or guaranteed end-of-build callback?
8. If a service is never used, must a close log appear?
9. Does a Build Service stay alive across two configuration cache hits?
10. Why are `AtomicInteger` or synchronization still needed despite `maxParallelUsages`?
11. If Task A produces a file for Task B, should you use input/output Providers or Build Service state?
12. If two modules call `registerIfAbsent` with the same name yet different limits, what is concerning?

**Answers:** (1) one Gradle build, cannot lock across processes/machines; (2) lazy registration; (3) wire provider to property and call `usesService`; (4) injects matching service by name/type and registers usage; (5) no, only tasks using the service; (6) cap counts tasks, not threads/requests; (7) depends on service instantiation and Gradle lifecycle, does not replace tasks with inputs/outputs; (8) no; (9) no, instances are created anew; (10) services can be used from multiple threads and limits may change; (11) input/output Providers and dependencies; (12) first registration dictates config, so keep consistent or centralize policy.

## 16. Adoption checklist and official documentation

Before merging code using Build Services:

- Identify the actual shared resource, real capacity limits, and **single-build** scope.
- Pick a stable service name with consistent class/parameters across modules.
- Register lazily via **gradle.sharedServices.registerIfAbsent**.
- Declare usage properly via **usesService** or **@ServiceReference**.
- Choose **maxParallelUsages** for task-level capacity, not confusing it with internal connection counts.
- Ensure thread safety, cleanup, and timeouts when managing external resources.
- Declare complete task inputs/outputs without replacing the dependency graph with services.
- Test with **--parallel** and **configuration cache**, including failure cases.
- Never put credentials into source code or logs; keep CI quality gates accurate.

References:

- [Gradle — Using Shared Build Services](https://docs.gradle.org/current/userguide/build_services.html)
- [Gradle — BuildService API](https://docs.gradle.org/current/javadoc/org/gradle/api/services/BuildService.html)
- [Gradle — BuildServiceSpec: maxParallelUsages](https://docs.gradle.org/current/javadoc/org/gradle/api/services/BuildServiceSpec.html)
- [Gradle — BuildServiceRegistry](https://docs.gradle.org/current/javadoc/org/gradle/api/services/BuildServiceRegistry.html)
- [Gradle — Configuration Cache Requirements](https://docs.gradle.org/current/userguide/configuration_cache_requirements.html)
- [Gradle — Sharing Build Logic with buildSrc](https://docs.gradle.org/current/userguide/sharing_build_logic_between_subprojects.html)
- [Gradle — Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html)

**Conclusion:** Build Services let Gradle share a resource with a managed lifecycle and coordinate concurrent task usage. Three keys determine correctness: **declaring usage to the scheduler**, **designing thread-safe/cleanable services**, and **keeping task inputs/outputs explicit**. Applied properly, multi-module builds can share servers, clients, or licenses in a controlled manner without sacrificing task graph correctness, caching, or CI reliability.