# Configuring BufferingApplicationStartup and buffer capacity

A Spring Boot application that starts slowly may be spending time creating beans, processing configuration, or loading business data. The total startup time in the log shows how slow it is, but not which phase needs investigation.

`BufferingApplicationStartup` records instrumented startup steps into an in-process buffer. Spring Boot Actuator can expose that timeline through the `startup` endpoint, helping you correlate step names, durations, parent-child relationships, and tags.

The buffer needs enough room for useful data while maintaining clear resource bounds. This lesson focuses on how to install the recorder before startup, choose capacity, filter steps, and read data without accidentally losing the timeline you need to investigate.

## 1. What does BufferingApplicationStartup record?

Spring provides the `ApplicationStartup` abstraction so instrumentation can start and end a `StartupStep`. Spring Boot and Spring Framework have instrumentation points during initialization; the application can also add custom steps.

`BufferingApplicationStartup` is an implementation that keeps steps along with timing information in memory. Its constructor takes a capacity and starts recording. Once the limit is reached, new steps are no longer stored in the buffer. This is a limit on the number of steps retained, not the number of milliseconds allowed for startup. [Spring Boot BufferingApplicationStartup API](https://docs.spring.io/spring-boot/3.4/api/java/org/springframework/boot/context/metrics/buffering/BufferingApplicationStartup.html)

| Information | What can it be used for? |
|---|---|
| Step name | Identify the group of measured operations |
| ID and parent ID | Relate nested steps |
| Start/end time | Place operations on the timeline |
| Duration | Find long-running operations |
| Tags | Add context, such as bean name or data type |

The recorder does not automatically turn every Java call, SQL query, or file open into a step. Uninstrumented code does not get a separate entry just because the recorder is enabled.

Nor is the timeline a complete CPU profile. A long step might be waiting on a database, reading from the network, contending on a lock, or performing computation. This data helps identify areas to investigate further using logs, profiling, or appropriate observability tools.

## 2. Installing before calling run

Set the recorder on `SpringApplication` before running the application:

```java
package com.example.checkout;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.metrics.buffering.BufferingApplicationStartup;

@SpringBootApplication
public class CheckoutApplication {
    public static void main(String[] args) {
        SpringApplication application =
                new SpringApplication(CheckoutApplication.class);

        application.setApplicationStartup(
                new BufferingApplicationStartup(2048));

        application.run(args);
    }
}
```

Here `2048` is the capacity choice of the sample application, not an optimal value for every project. Attaching the implementation before `run` allows initialization phases to use it. Spring Boot describes how to configure `ApplicationStartup` and expose data via Actuator in its application startup guide. [SpringApplication Guide](https://docs.spring.io/spring-boot/reference/features/spring-application.html)

If you create a new recorder after the context has already initialized and read it, that recorder cannot recover steps that happened earlier. Declaring a bean late is also not equivalent to installing the recorder into bootstrap from the start.

There is no need to call `startRecording()` explicitly in the example above. Do not use this method as a command to clear data or as a way to restart recording after each endpoint view.

## 3. Exposing the startup endpoint in a controlled way

The project needs Actuator, for example with Gradle:

```groovy
implementation 'org.springframework.boot:spring-boot-starter-actuator'
```

Configure exposure for the environment that needs diagnostics:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,startup"
```

The default path is typically `/actuator/startup`. Management port, base path, and security can change the actual URL or access permissions. Only add the needed endpoint name to existing configuration; if Prometheus is also used, keep that endpoint in the same appropriate list.

The endpoint requires data from the `BufferingApplicationStartup` attached to the application. Enabling exposure does not automatically replace the default recorder with the buffering implementation.

The timeline can contain bean names, class names, and internal context. Allow access according to diagnostic roles or an appropriate management network; do not put secrets, payload contents, or personal data into step tags.

When the application fails before the web server serves requests, the endpoint may be unreachable. In that case, rely on startup logs, error details, and appropriate profiling tools; do not treat the endpoint as the sole diagnostic source for every failed startup.

## 4. Distinguishing snapshot from drain

The two operations serve different purposes:

| HTTP operation | Purpose | Effect on retained data |
|---|---|---|
| `GET /actuator/startup` | Get the current snapshot | Keeps data intact in the buffer |
| `POST /actuator/startup` | Get and drain current steps | Removes steps from the buffer |

These operations are described in the Actuator REST API. On the Java side, the corresponding methods are `getBufferedTimeline()` and `drainBufferedTimeline()`. [Startup endpoint API](https://docs.spring.io/spring-boot/api/rest/actuator/startup.html), [Buffer API](https://docs.spring.io/spring-boot/3.4/api/java/org/springframework/boot/context/metrics/buffering/BufferingApplicationStartup.html)

PowerShell example to view a local snapshot over an authorized path:

```powershell
$snapshot = Invoke-RestMethod `
    -Method Get `
    -Uri 'http://localhost:8080/actuator/startup'

@($snapshot.timeline.events).Count
```

To demonstrate an intentional drain operation in a test environment:

```powershell
$drained = Invoke-RestMethod `
    -Method Post `
    -Uri 'http://localhost:8080/actuator/startup'
```

If the endpoint is protected, use the authentication mechanism permitted by the environment. A `403` error on a POST operation may relate to permissions or CSRF policy; check security configuration before concluding that startup data is broken.

After a drain, a subsequent read may be empty if no new steps have been recorded. If the application continues producing steps, it can return new data. Draining does not mean the application restarts or automatically replays the entire previous timeline.

Do not let multiple tools drain concurrently without clear data ownership. A tool that reads later may no longer see the steps that an earlier reader already removed.

## 5. Capacity is a step count, not a fixed byte budget

With the configuration:

```java
new BufferingApplicationStartup(2048)
```

Capacity limits the number of steps retained in the buffer. It does not mean:

- The buffer occupies exactly `2048 bytes` or `2048 KiB`.
- The application has exactly `2048 beans`.
- Startup is allowed to take `2048 ms`.
- When full, the oldest step is automatically replaced by the newest step like a ring buffer.
- Every JVM operation has been recorded.

A single bean can be involved in multiple steps. Application-specific steps, framework steps, and nested activities all affect the recorded count.

Memory usage also depends on event count, tag contents, strings, and implementation details. You can use a qualitative model:

```text
Cost of retaining timeline
≈ number of retained events × average cost per event
  + management structures and related context
```

Do not use this formula to derive an exact byte figure. To establish a memory budget, measure against the actual workload and configuration.

Holding snapshots and serializing JSON can also create temporary allocations. Setting a very large capacity and repeatedly calling the endpoint can increase observation overhead even after startup has finished.

## 6. What happens when the buffer is full?

Suppose capacity is `500`, but a startup produces more steps than can be held. The returned timeline is no longer guaranteed to contain the entire phase needing analysis.

This easily leads to a false conclusion: “the data-loading step is missing, so it definitely did not run.” In reality, that step may have been omitted from the recording due to the limit or a filter.

Especially with nested steps, start order and end order differ. A parent step starts early but finishes after many child steps. Therefore, do not describe a bounded timeline as a complete recording of an exact contiguous initial time window.

Signs to investigate:

- Observed event count hits the configured capacity.
- Expected late steps do not appear.
- Increasing capacity in a new run causes more events to appear.
- Results differ across runs despite similar business configuration.

Hitting capacity is a signal to investigate, not an exact counter of dropped events. If the endpoint does not provide a dropped-event counter in the version in use, do not infer that number from IDs or stored event counts.

Increasing capacity after data has already been missed does not recover old steps. A new startup with an appropriate policy is required to capture them.

## 7. Choosing capacity from real measurements

A pragmatic process:

1. Pick an initial configuration with a clear limit, such as `2048` for an exploratory run.
2. Start in a representative environment in terms of profile, configuration, and bean count.
3. Wait for the application to pass through the startup phases to analyze, then take a snapshot with GET.
4. Record the event count and whether key steps are present or absent.
5. If the limit is hit, increase capacity for the next startup or filter out groups that do not serve the goal.
6. Once the timeline is complete, leave headroom for growth and measure memory/response cost.
7. Re-check when adding modules, changing profiles, or upgrading the framework.

Hypothetical example, not a sizing recommendation:

| Capacity | Observed events | Observation | Decision |
|---:|---:|---|---|
| 512 | 512 | Missing expected late steps | Re-run with larger capacity |
| 2048 | 1,420 | All milestones needed are present | Evaluate size and headroom |
| 4096 | 1,420 | No additional useful information | No need to keep increasing just because you can |

There is no rule that “every bean needs exactly one slot.” The same codebase under different profiles can produce different step counts. Lazy initialization also shifts part of initialization work to another time, affecting how the timeline is read.

Do not rely on a tiny run on a developer machine to lock in capacity for a complex production profile.

## 8. Allowing capacity configuration from bootstrap parameters

If you need to change capacity across deployments without editing code, you can read a JVM system property yourself before `run`:

```java
package com.example.checkout;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.metrics.buffering.BufferingApplicationStartup;

@SpringBootApplication
public class CheckoutApplication {
    public static void main(String[] args) {
        int capacity = Integer.parseInt(System.getProperty(
                "app.startup.buffer-capacity", "2048"));

        if (capacity < 1) {
            throw new IllegalArgumentException(
                    "app.startup.buffer-capacity must be positive");
        }

        SpringApplication application =
                new SpringApplication(CheckoutApplication.class);
        application.setApplicationStartup(
                new BufferingApplicationStartup(capacity));
        application.run(args);
    }
}
```

Example invocation:

```text
java -Dapp.startup.buffer-capacity=4096 -jar checkout-service.jar
```

`app.startup.buffer-capacity` is a **custom property defined in the example**, read via `System.getProperty`. Putting the same name into `application.yml` will not make this snippet read it automatically. Nor should you change `-D` to a `--...` argument and expect the two parameter-passing mechanisms to be identical.

A system may choose an environment variable or another bootstrap mechanism. The requirements to uphold are that the value is present before the recorder is attached to the application, input is validated, and an appropriate place manages the bounds.

## 9. Filtering steps to reserve the buffer for the question to answer

If you are only investigating one group of operations, you can add a predicate before running:

```java
BufferingApplicationStartup startup =
        new BufferingApplicationStartup(2048);

startup.addFilter(step ->
        step.getName().startsWith("spring.beans.")
        || step.getName().startsWith("app."));

application.setApplicationStartup(startup);
application.run(args);
```

The names `spring.beans.` and `app.` illustrate two groups of interest. Check actual framework and custom step names before choosing prefixes.

When multiple filters exist, a step must satisfy all of them. If you want to accept group A **or** group B, express the OR condition within the same predicate as shown above. Two `addFilter` calls for mutually exclusive prefixes will not produce their union. [addFilter rules](https://docs.spring.io/spring-boot/3.4/api/java/org/springframework/boot/context/metrics/buffering/BufferingApplicationStartup.html)

Filters should be short, non-blocking, and perform no network calls or heavy I/O. Do not add a time-consuming task inside the very mechanism being used to observe startup.

Trade-offs when filtering:

- Reduces the amount of data retained.
- Can lose context from excluded groups.
- Remaining steps may reference a parent not present in the filtered timeline.
- A filtered timeline cannot be used to assert that the rest of startup has no other issues.

Adding a filter after steps have already been stored does not retroactively filter old events. To compare recording policies, apply before startup and run again.

## 10. Adding meaningful business steps

For example, a reference data loading operation in a runner can be measured separately:

```java
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.context.metrics.buffering.BufferingApplicationStartup;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.metrics.StartupStep;

@Configuration(proxyBeanMethods = false)
public class ReferenceDataStartupConfiguration {
    @Bean
    ApplicationRunner loadReferenceData(
            BufferingApplicationStartup startup,
            ReferenceDataLoader loader) {
        return args -> {
            StartupStep step = startup.start("app.reference-data.load");
            step.tag("dataset", "catalog");
            try {
                loader.load();
            }
            finally {
                step.end();
            }
        };
    }
}
```

`ReferenceDataLoader` is an application service and needs an implementation/bean performing the corresponding work. The example assumes the application has been configured with `BufferingApplicationStartup` at bootstrap.

`finally` ensures the step ends even when `loader.load()` throws an exception. It does not swallow errors or turn a failed startup into a successful one.

Choose stable step names and concise, meaningful tags. Do not create a step per data record if hundreds of thousands of records do not help answer the diagnostic question; you can measure phases such as loading, validation, and index building instead of individual items.

Startup steps do not replace a `Timer` for ongoing work after the application is ready. For runtime business operations, use metrics/tracing as needed rather than treating the startup buffer as a long-term event store.

## 11. Reading the timeline without double-counting time

A custom event may appear in an excerpted JSON form like this:

```json
{
  "timeline": {
    "events": [
      {
        "duration": "PT0.120S",
        "startupStep": {
          "name": "app.reference-data.load",
          "id": 42,
          "parentId": 12,
          "tags": [
            {"key": "dataset", "value": "catalog"}
          ]
        }
      }
    ]
  }
}
```

Actual JSON contains additional fields. An ISO-8601 duration such as `PT0.120S` means `120 ms`; do not sort duration strings alphabetically to find the longest step.

When analyzing:

1. Identify long steps and tag context.
2. Check parent/child to understand enclosed operations.
3. Correlate timestamps with logs or other diagnostic signals.
4. Only compare runs with equivalent conditions.

If a parent step takes `1 s` and child steps take `800 ms` within that interval, adding parent and children does not give a total startup of `1.8 s`. Nested or overlapping intervals must be interpreted on the timeline.

Nor does the sum of all event durations automatically equal the time from process creation until the application is ready to accept traffic. Part of JVM bootstrap, uninstrumented operations, or work after that milestone may fall outside the observed scope.

## 12. Distinguishing startup timeline, readiness, and profiling

| Tool/signal | Primary question |
|---|---|
| Startup timeline | How did instrumented steps spend time? |
| Readiness | Should the instance receive traffic under current policy? |
| Liveness | Is the instance in a state that needs restarting under policy? |
| Runtime metrics | How do traffic, errors, latency, and resources change over time? |
| JVM profiling/JFR | How are CPU, allocation, GC, class loading, or JVM activity involved? |

Increasing capacity does not make the application start faster and does not replace a readiness probe. The timeline is investigative data, not a traffic-routing mechanism.

When you need to correlate Spring steps with JVM events, you can evaluate `FlightRecorderApplicationStartup` alongside a JFR recording. That is a different implementation of `ApplicationStartup`; do not swap it in and expect the buffering endpoint to still have the same data. Choose the mechanism according to the collection goal. [Startup observation implementations](https://docs.spring.io/spring-boot/reference/features/spring-application.html)

## 13. Operational procedure for a capture run

1. Define the question, profile, and deployment build to investigate.
2. Choose capacity and filters; install the recorder before `run`.
3. Start under representative conditions, noting whether caches are cold or warm.
4. Wait for the milestone to examine, take a GET snapshot, and save the result according to the team's diagnostic procedure.
5. Compare event count against capacity; check key steps before drawing conclusions.
6. Analyze slow groups and select hypotheses to test next.
7. Change one factor intentionally at a time and re-measure under equivalent conditions.
8. Only drain when data collection ownership and data retention are established.
9. Narrow exposure or recording policy after the diagnostic phase if that matches environment design.

Data resides in process memory. A restart or lost process can lose uncollected timelines; the buffer is not durable storage.

## 14. Common mistakes

| Symptom | Cause to check | How to handle |
|---|---|---|
| Startup endpoint does not exist | Missing Actuator, exposure, or suitable recorder | Check configuration in the right environment and bootstrap lifecycle |
| Timeline is empty after a previous read | Another caller drained or filter excluded everything | Clarify GET/POST operations and filter policy |
| Event count always equals capacity | Timeline may have hit the limit | Re-run with suitable capacity or narrow recording scope |
| Data-loading step is missing | Uninstrumented, filtered, truncated, or did not run | Check each cause; do not conclude solely from absence |
| Increased capacity but old data is still missing | Previously dropped steps are not replayed | Restart to capture a new run |
| No group passes two filters | Two conditions are combined with AND | Combine with OR inside one predicate if both groups are needed |
| Sum of durations exceeds startup time | Added both parent and child steps | Read intervals alongside nesting relationships |
| GET works but POST is rejected | Permissions or security policy for write operations | Check authorization/CSRF per design |
| Set YAML property but capacity did not change | Bootstrap code does not read that source | Check config retrieval mechanism before `run` |
| Read a self-created recorder but no Spring steps appear | Not the instance attached to SpringApplication | Use the properly managed recorder |

## 15. Hands-on exercise

In a test application with Actuator:

1. Attach `BufferingApplicationStartup(128)` before `run`.
2. Expose the startup endpoint over an authorized management path and take a GET snapshot.
3. Record the event count, names of the first/last visible steps, and presence of key milestones.
4. Re-run with a larger capacity, such as `2048`, and compare the captured data.
5. Add an `app.reference-data.load` step with `finally` ending the step.
6. Try a filter accepting only names starting with `app.`; explain why framework steps are no longer in the result.
7. In a separate test run, call GET twice then POST drain; read GET again and explain the difference.
8. Compare the timeline with startup logs and readiness, showing the different questions these three signals answer.

Not every application is required to produce more than `128` steps. If the limit is not hit, that result is still meaningful; you can pick a smaller capacity in the test environment to observe the effect in a controlled way.

## 16. Completion criteria

After the lesson, you should be able to:

- Install the right recorder before SpringApplication runs.
- Explain capacity in terms of step count and the impact when reaching the limit.
- Choose capacity from a representative timeline with headroom and a resource budget.
- Distinguish snapshot from drain and manage data consumers.
- Use filters intentionally, understanding AND combination and context loss.
- Add business steps with a guaranteed end point.
- Read timelines without double-counting parent-child intervals or confusing them with readiness.

A well-configured buffer preserves enough evidence to form hypotheses about slow startup. Its value lies in an explainable, repeatable timeline rather than a huge capacity without knowing whether the data is complete.