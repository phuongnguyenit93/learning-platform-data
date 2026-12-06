# Correlating startup steps with slow beans and external calls

A Spring Boot application takes 45 seconds to become ready to serve, yet the log only reports total startup time. That single number does not answer which bean took time, whether the bean itself was slow or waiting on a dependency, and whether the delay occurred before or after the application context finished creating.

The Spring Boot Actuator `startup` endpoint lets you observe startup steps recorded by instrumentation. Combining the timeline with bean names, parent-child relationships, timestamped logs, and external dependency data helps narrow down the cause instead of tuning timeouts or enabling lazy initialization by guesswork.

This lesson uses Spring Boot 3.5 configuration as its baseline. Startup step names are instrumentation details that can change across versions; always inspect actual data and check against the Spring Boot and Spring Framework versions in use.

## 1. Define what “startup finished” actually means

In operations, there are several different completion milestones:

```text
JVM process starts
        |
        v
Prepare environment and application context
        |
        v
Create beans, configure infrastructure, refresh context
        |
        v
Run ApplicationRunner / CommandLineRunner
        |
        v
Emit application readiness signal
        |
        v
Platform receives successful probe and routes traffic
```

A port being open does not prove all startup tasks have finished. The time it takes the platform to put an instance into traffic rotation can also be affected by probe schedules, discovery, and load balancers.

Spring Boot publishes `ApplicationStartedEvent` after refreshing the context and before runners; `ApplicationReadyEvent` arrives after the runners. This provides the basis for distinguishing context creation time from subsequent startup work. [Spring Boot: Application Events](https://docs.spring.io/spring-boot/3.5/reference/features/spring-application.html#features.spring-application.application-events-and-listeners).

When starting an investigation, set a specific target, such as: “From process start until the instance receives traffic takes 45 seconds; how much is spent in runners?” Do not blend image pull time, resource scheduling, and JVM time into one number and blame everything on bean initialization.

## 2. Enable startup step collection at the right time

### 2.1. Configure BufferingApplicationStartup

If you want to use the `startup` endpoint, you must set `BufferingApplicationStartup` on `SpringApplication` before calling `run`:

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.metrics.buffering.BufferingApplicationStartup;

@SpringBootApplication
public class OrdersApplication {

    public static void main(String[] args) {
        SpringApplication application =
                new SpringApplication(OrdersApplication.class);

        application.setApplicationStartup(
                new BufferingApplicationStartup(4096));

        application.run(args);
    }
}
```

`4096` is the capacity limit of buffered steps, not milliseconds or a timeout duration. If the number of steps to record exceeds buffer capacity, data may be incomplete. Choose capacity deliberately instead of assuming a finite buffer can capture every activity.

Spring Boot provides the buffering variant to retain startup steps, while Spring Framework offers `FlightRecorderApplicationStartup` to correlate startup events with Java Flight Recorder. These two serve different perspectives; the example here chooses buffering to read JSON via Actuator. [Spring Boot: Application Startup](https://docs.spring.io/spring-boot/3.5/reference/features/spring-application.html#features.spring-application.application-startup).

### 2.2. Expose the endpoint in a controlled way

The application needs the Actuator dependency and appropriate exposure configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,startup
```

The exposure list does not replace authentication, authorization, port management, or network policy. Startup data can reveal bean names, classes, or infrastructure structure. Grant read access only to necessary administrative sources.

Simply adding `startup` to YAML configuration will not retroactively record earlier steps. The recorder must be attached when initializing `SpringApplication`. When an application crashes before the endpoint can serve requests, a subsequent HTTP call cannot retrieve data from the lost process.

## 3. Capture a snapshot and preserve evidence from the exact run

To retrieve current data, use:

```http
GET /actuator/startup
```

The API also supports `POST` to return and drain data from the buffer. When multiple tools read together, a drain call can prevent a later reader from seeing earlier steps. Therefore, clearly designate who owns draining; use snapshots when reviewing while keeping the buffer intact. [Spring Boot Actuator: Startup API](https://docs.spring.io/spring-boot/3.5/api/rest/actuator/startup.html).

An investigation record should accompany:

- Application version and dependency set.
- Profile, configuration specifics, and relevant lazy initialization flags.
- Instance, run timestamp, and deployment environment.
- CPU, memory limits, and notable resource constraints.
- External dependency state and cache conditions during the run.
- Application ready timestamp and platform traffic-admission timestamp.

Step IDs only have meaning within that specific capture. Do not join `parentId` from one run with a step table from another run, even if bean names match.

Startup data does not itself act as a multi-deploy historical store. If comparisons across releases are needed, establish an appropriate evidence-retention workflow while protecting application structural information inside that data.

## 4. Reading an event on the timeline

The example below omits fields unnecessary for the explanation; timestamps and bean names are illustrative:

```json
{
  "timeline": {
    "events": [
      {
        "startTime": "2026-12-01T03:00:10Z",
        "endTime": "2026-12-01T03:00:14.200Z",
        "duration": "PT4.2S",
        "startupStep": {
          "id": 40,
          "parentId": 12,
          "name": "spring.beans.instantiate",
          "tags": [
            { "key": "beanName", "value": "checkoutService" }
          ]
        }
      },
      {
        "startTime": "2026-12-01T03:00:10.100Z",
        "endTime": "2026-12-01T03:00:13.900Z",
        "duration": "PT3.8S",
        "startupStep": {
          "id": 41,
          "parentId": 40,
          "name": "spring.beans.instantiate",
          "tags": [
            { "key": "beanName", "value": "catalogClient" }
          ]
        }
      }
    ]
  }
}
```

How to read:

| Field | Role in investigation |
|---|---|
| `name` | Category of step recorded by instrumentation. |
| `id` | Step identifier within this run's data. |
| `parentId` | Links to the parent step when present. |
| `tags` | Context such as bean name; not every step has the same set of tags. |
| `startTime`, `endTime` | Execution interval for placing the step on the timeline. |
| `duration` | ISO-8601 duration, e.g., `PT3.8S` is 3.8 seconds. |

In Spring Framework, `spring.beans.instantiate` encompasses creating the bean and its required dependencies. The list of steps and tags is not an immutable contract across versions. [Spring Framework: Application Startup Steps](https://docs.spring.io/spring-framework/reference/core/appendix/application-startup-steps.html).

Consequently, seeing `checkoutService` next to 4.2 seconds is not enough to conclude that this class's own constructor consumed 4.2 seconds of CPU.

## 5. Parent-child durations and double-counting errors

In the example:

```text
checkoutService: 4.2 seconds
    |
    +--> catalogClient: 3.8 seconds
```

Adding 4.2 and 3.8 yields 8 seconds, whereas the entire parent interval only lasted 4.2 seconds. The child time is already contained inside the parent time.

Ranking by duration is useful for locating areas worth investigating, but it is not a table of independent intervals that can be summed into total startup time. Nor can you assume all steps with the same name run sequentially.

You can estimate the direct time of a step by taking the parent interval minus the union of child intervals fully recorded within it. However:

- Do not subtract the sum of child intervals if they might overlap.
- Do not treat the remainder as CPU time.
- Do not assume the remainder belongs solely to the constructor; there could be callbacks, locks, I/O, or uninstrumented work.
- Do not assert that the step tree represents the entire bean dependency graph.

A `parentId` reflects nesting of recorded steps. A dependency created earlier may not appear as a new child step every time another bean uses it.

For startups with parallel work, examine both start/end timestamps and dependency paths before estimating impact on total time. The longest step in a list is not necessarily the sole factor determining the ready timestamp.

## 6. Correlating slow beans with external dependencies

A bean taking several seconds to create can stem from many kinds of work:

| Time source | Example | Additional evidence to look for |
|---|---|---|
| In-JVM processing | Reading and parsing large data, class scanning, creating proxies | CPU profile, class loading, allocations. |
| Local resources | Reading files, decompressing, lock contention | File I/O, thread stacks, phased logs. |
| Database | Opening initial connection, authentication, migration | Pool/driver logs, migration logs, DB-side timing. |
| HTTP or RPC | Loading config, fetching reference data | Client timing, traces, status, retries. |
| DNS or TLS | Name resolution, handshake, certificates | Corresponding client/network diagnostics. |
| Retries and backoff | Dependency not yet ready | Attempt count, wait intervals, and time budget. |
| Platform resources | CPU throttling, memory pressure | Throttling, GC, container limits. |

A startup step narrows the scope; it is not itself a network trace. A step named `catalogClient` lasting 3.8 seconds does not prove the catalog server took 3.8 seconds to process.

Place milestones on the same timeline:

```text
10.100 s  start creating catalogClient
10.150 s  start opening connection
10.900 s  connection or authentication completed
11.000 s  start loading catalog
13.700 s  load finished
13.900 s  finish creating catalogClient
```

If timestamps come from multiple machines, account for clock synchronization. Durations measured within the same process are usually more reliable than subtracting two timestamps from two hosts with unverified clocks.

Do not turn on full request/response payload logging just to investigate startup. Log controlled milestones, statuses, and dependency names; avoid tokens, passwords, connection strings with credentials, and sensitive business data.

## 7. Locating where the dependency is called in the lifecycle

An external operation may live in:

- A bean constructor or `@Bean` method.
- A `@PostConstruct` callback or an init method.
- Infrastructure initialization phases provided by a library.
- `ApplicationRunner` or `CommandLineRunner`.
- An event listener.
- A background task started and returning control early.
- First use of a lazy bean after the application reports ready.

These locations do not have the same effect on lifecycle milestones. Moving a call from a constructor to a runner may shorten bean creation time while keeping total time-to-ready nearly identical if the runner continues waiting synchronously.

Moving it into a background task can make the ready milestone arrive earlier, yet required work may not be done. If the application lacks mandatory data to serve while readiness already admits traffic, users may hit initial errors right after deployment.

Answer clearly: is this dependency mandatory for serving every request, needed only for one feature, or merely a cache optimization? Its placement in the lifecycle should be based on that answer.

## 8. Adding a startup step for a business phase that needs isolation

If a runner performs multiple external operations and the timeline lacks detail, you can record custom steps with `ApplicationStartup`. The following helper wraps a synchronous operation:

```java
import org.springframework.core.metrics.ApplicationStartup;
import org.springframework.core.metrics.StartupStep;

public final class StartupWork {

    private final ApplicationStartup applicationStartup;

    public StartupWork(ApplicationStartup applicationStartup) {
        this.applicationStartup = applicationStartup;
    }

    public void loadCatalog(Runnable loader) {
        StartupStep step = applicationStartup
                .start("app.catalog.initial-load")
                .tag("dependency", "catalog-api");

        try {
            loader.run();
        } finally {
            step.end();
        }
    }
}
```

The helper must receive the same `ApplicationStartup` instance the application uses; do not create a separate buffer inside the helper and expect the application's endpoint to read it automatically. Call the helper during the startup phase you actually intend to measure, not around every request while treating the startup endpoint as a trace store.

`finally` ensures the step ends even when the operation throws an exception. This step records the duration of the enclosing scope; it does not automatically capture failure causes, retry counts, or DNS/TLS/HTTP breakdowns. Those details require appropriate instrumentation elsewhere.

If `loader.run()` merely dispatches asynchronous work and returns, the duration here only measures dispatch time. To measure through completion, place `end()` at the exact completion boundary with a clear context and lifecycle design. Do not leave a step open indefinitely because the callback completion point is unknown.

Keep step names and tags bounded; do not embed full URLs with query strings, secrets, or per-call IDs. The goal is to distinguish key phases within startup.

## 9. Readiness, dependencies, and startup budgets

A mandatory dependency may require the application to wait in order to serve properly. An optional dependency may allow degraded mode. This decision should rest on the service contract, not solely on shrinking a startup metric.

For an external-call phase, describe the budget:

```text
Startup phase budget
  includes connection and exchange time
  + permitted retry attempts
  + backoff between retries
  + related local work
```

Do not infer the total budget by looking only at a single timeout. A connect timeout setting may not bound total read time, cumulative retries, or resource wait time.

When running on a platform with probes, coordinate valid startup time with probe policy. If the platform terminates the process before an allowed phase finishes, it can cause a restart loop; if delayed too long without progress signals, real failures can also be masked.

Readiness should reflect current ability to receive traffic. Liveness should not arbitrarily depend on an external shared service, because an external outage could restart many instances simultaneously. Spring Boot distinguishes availability states and health groups for these purposes. [Spring Boot: Availability Probes](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes).

The timeline shows initialization time that occurred; health and readiness show part of current state. A fast startup yesterday does not guarantee the dependency is healthy right now, and a green health check today does not explain why an earlier startup was slow.

## 10. Evaluating common fixes

### Reducing actual work required

If the same file is read and parsed repeatedly while creating multiple beans, look for ways to share the result with an appropriate lifecycle. If external connections are opened repeatedly due to fragmented client design, review reuse mechanisms without breaking thread safety or library contracts.

A good change should reduce real work or wait time rather than merely moving which bean label accounts for the time.

### Tuning external calls

If evidence shows retries or backoff dominate, investigate the cause of retries and their budget. If database migration is waiting on a lock, tweaking an HTTP client timeout is irrelevant. If DNS or TLS is the slow area, optimizing a processing loop inside a bean may have no noticeable impact.

Keep timeouts and retries finite and aligned with service goals. Do not lower every timeout to the point where the application fails during normal system fluctuations.

### Deferring work based on criticality

Optional cache warm-up can run after initialization if the cache-miss path can still serve within acceptable limits. Conversely, mandatory configuration data requires a clear readiness or fail-fast policy before accepting traffic.

A background task needs bounds, error observability, and shutdown management. Skipping the wait does not make that task succeed on its own.

### Considering lazy initialization

Lazy initialization can defer bean creation until first use and reduce startup time. It can also shift configuration errors and initialization cost onto the first request. Spring Boot does not enable this mechanism by default. [Spring Boot: Lazy Initialization](https://docs.spring.io/spring-boot/3.5/reference/features/spring-application.html#features.spring-application.lazy-initialization).

Therefore, after enabling lazy initialization, evaluate the first access, memory after features are used, and delayed error detection. A shorter startup timeline alone does not prove a better operational experience.

### Considering bounded parallelism

Only parallelize genuinely independent work when the framework, libraries, and resource lifecycles permit it. Two operations calling the same dependency may contend on a connection pool or create burst load. Do not turn an easy-to-explain wait chain into multiple background tasks lacking clear completion points.

## 11. A repeatable investigation workflow

1. **Pin down the milestone to optimize:** from JVM start to ready, to runner completion, or to first traffic.
2. **Collect data from the exact run:** startup snapshot, timestamped logs, configuration, and needed resource info.
3. **Identify major regions:** context refresh, bean creation, runners, or intervals outside recorded scope.
4. **Walk top-down from parent to child:** find deeper beans or steps instead of blaming all time on the outer bean.
5. **Form hypotheses:** e.g., catalog client waiting on reference data load, or pool opening the first connection.
6. **Gather corroborating evidence:** client timing, migration logs, thread dumps while waiting, JFR, or appropriate backend data.
7. **Change one related group of factors:** avoid altering lazy init, timeouts, pools, and resources simultaneously so improvement causes remain clear.
8. **Compare across multiple runs:** same deployment conditions and known cache states.
9. **Check serving consequences:** readiness, first request, errors, dependency load, and shutdown.

This is a recommended operational workflow, not a promise that the startup endpoint alone supplies every piece of evidence at each step.

A conclusion should clearly distinguish:

```text
Observation: step catalogClient lasted about 3.8 seconds.
Additional evidence: reference data loading phase took about 2.7 seconds.
Inference: the data-loading call contributed significantly to this bean step.
Still to confirm: server processing time and cache effects.
```

Do not write “network slow for 3.8 seconds” just because the bean name contains the word client.

## 12. Example of interpreting before and after changes

Suppose a run yields these illustrative numbers:

| Time region | Before change | After change |
|---|---:|---:|
| From JVM to application ready | 18.0 seconds | 13.1 seconds |
| Bean `checkoutService` | 7.0 seconds | 2.2 seconds |
| Child step `catalogClient` | 6.5 seconds | 1.8 seconds |
| Dedicated data-loading phase | 5.2 seconds | 0.6 seconds |

Log analysis showed the application previously loaded the same catalog dataset multiple times. The change eliminated duplicate loading during initialization while ensuring mandatory data is present before ready.

A well-grounded interpretation is: “Under these measurement conditions, reducing duplicate data loading accompanied a reduction in loading-phase duration and total time-to-ready.” Do not add the three reductions of parent bean, child bean, and business phase because they may represent nested scopes.

Nor should you promise every deploy will be faster by exactly 4.9 seconds. More measurements are needed, including cold caches, varying dependency latencies, and appropriate production resource conditions.

If total time-to-ready drops after a change while the first request increases by five seconds, the cost may have moved rather than disappeared. Report both outcomes.

## 13. When startup data is not enough

| Situation | Next observation direction |
|---|---|
| No expected timeline | Confirm buffering was set before `run`, endpoint, access rights, and exact process. |
| Unusually few steps | Capacity, filters, whether drained, and snapshot timing. |
| Total operational time exceeds timeline scope | Pre-JVM milestones, uninstrumented parts, runners/background tasks, or platform routing time. |
| Bean takes long without knowing where it waits | Thread dumps while slow, JFR, and dependency timing. |
| App crashes before opening endpoint | Startup logs and out-of-band collection; endpoint cannot read a dead process. |
| Same build runs fast once, slow another time | Cache, DNS, TLS, backend, retries, CPU throttling, and shared resources. |
| Fast startup but slow first request | Lazy beans, initial connections, caches, or work deferred past ready. |

For an ongoing hang, thread dumps showing current wait stacks can be more useful than a snapshot containing only finished steps. Startup data and runtime diagnostics complement each other.

## 14. Check your understanding

**Bean A takes 5 seconds and child step B takes 4 seconds. Can you conclude they slow startup down by 9 seconds?**

No. Time B may already be included inside A. Examine intervals and nesting relationships rather than summing durations row by row.

**Does a step named `catalogClient` with a large duration prove the catalog server is slow?**

Not yet. The time could be in DNS, TLS, retries, local data, or creating another dependency. Additional timing and evidence are needed.

**Does moving warm-up to ApplicationRunner automatically reduce total time-to-ready?**

Not automatically. Synchronous runners still execute before `ApplicationReadyEvent`; work may merely change phases.

**Enabling lazy makes startup faster, so can you conclude optimization is complete?**

Not yet. You must check the first request, delayed error detection, and memory when lazy beans are actually created.

**If calling POST startup and then GET returns less data, is that necessarily a recording bug?**

No. POST may have drained the buffer. Check the schedule and ownership of collection tools.

**Does startup data replace readiness?**

No. The timeline explains part of initialization; readiness reflects ability to receive traffic under the current contract. The two sources play different operational roles.

Correlating startup data with beans and external dependencies requires a chain of evidence: define the milestone, read the step tree properly, locate child scopes, and cross-check actual wait times. Keeping this chain clear allows startup changes to be evaluated by their impact on serving capability rather than just a smaller startup number.