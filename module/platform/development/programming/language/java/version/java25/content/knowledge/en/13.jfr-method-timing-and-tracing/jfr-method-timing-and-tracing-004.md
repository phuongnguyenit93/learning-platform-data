# Configuring Filters, Thresholds, and Collection Scope to Control Event Volume

## 1. Problem Statement and Goal

When investigating performance in a Java application, turning on all JFR events at high detail can produce huge recordings and increase observation overhead. Conversely, capturing only generic events may not answer concrete questions: which method is slow, how many times is a method invoked, or are only long-running calls worth inspecting?

Java 25 adds **JFR Method Timing & Tracing (JEP 520)**. JFR can use bytecode instrumentation to time and record selected methods. You can narrow scope with filters by class, method, or annotation, then further bound volume using duration thresholds, stack trace settings, emission periods, and recording duration.

The lesson **Configuring Filters, Thresholds, and Collection Scope to Control Event Volume**, in the **JFR Method Timing and Tracing** chapter of the **JAVA_VERSION_JAVA25** track, covers:

1. Distinguishing stack sampling from per-invocation timing/tracing with JEP 520.
2. Choosing between the two new JFR events: **jdk.MethodTiming** and **jdk.MethodTrace**.
3. Writing filters by class, class-method, method name, or annotation.
4. Using enabled, filter, threshold, stackTrace, throttle, and period for their intended purposes.
5. Configuring directly via StartFlightRecording, JFC files, or the Java Recording API.
6. Limiting recording duration, method scope, and event volume to reduce overhead.
7. Reading results, validating filters, and distinguishing execution duration from CPU time.

**Version Scope:** JEP 520 was introduced in Java 25. Examples use JDK 25 and require no preview flags. You do not need an external agent or application source changes solely to enable MethodTiming/MethodTrace; JFR applies instrumentation according to recording settings.

## 2. Why Limit Collection Scope?

A commercial service can invoke millions of methods per minute. Recording every call across the whole application can cause event counts to skyrocket, produce massive JFR files, and make analysis difficult. Overly broad collection can also perturb the very workload being investigated.

~~~mermaid
flowchart TD
    A["Question to investigate"] --> B["Select class / method"]
    B --> C["Choose event: MethodTiming or MethodTrace"]
    C --> D["Set threshold / stackTrace / throttle"]
    D --> E["Bound recording duration"]
    E --> F["Write JFR file"]
    F --> G["Analyze results"]
    G --> H{"Enough evidence?"}
    H -->|No| B
    H -->|Yes| I["Conclude and fix root cause"]
~~~

Start from a testable hypothesis, such as:

- An order-processing method has unusually high wall-clock duration.
- A repository method is being called too many times.
- A method has many executions exceeding 20 ms.
- A constructor or static initializer slows down startup.
- Several methods in a business package have high average durations.

Once suspect classes/methods are identified, record only that scope for a short interval. If you do not yet know which methods are problematic, use **ExecutionSample** or the **profile.jfc** configuration to find hot stacks first; only then use Method Timing/Tracing to measure specific targets in detail.

## 3. The Two New JEP 520 Events

JEP 520 adds two events under **Java Virtual Machine / Method Tracing**:

| Event | Primary Data | Best Suited For |
| --- | --- | --- |
| **jdk.MethodTrace** | One event per invocation of a selected method, with timestamp, duration, method, thread, and stack trace. | Knowing when individual calls occurred, how long they took, and from which stack they were called. |
| **jdk.MethodTiming** | Per-method statistics such as invocation count, minimum, average, and maximum time. | Knowing which methods are invoked heavily and their aggregate time distribution. |

Both events use bytecode instrumentation. This differs from **jdk.ExecutionSample**, which samples stacks at intervals:

| Criterion | ExecutionSample | MethodTrace | MethodTiming |
| --- | --- | --- | --- |
| Collection mechanism | Periodic stack sampling. | Records each selected invocation meeting criteria. | Aggregates invocation metrics for selected methods. |
| Data | Stacks appearing in samples. | Timestamp, duration, method, and stack trace. | Call count, minimum, average, maximum time. |
| Specific method filter | Does not use JEP 520 method filters. | Yes. | Yes. |
| Duration threshold | Not the primary mechanism for filtering method samples. | Can set threshold to drop short calls. | Not an event using per-invocation thresholds. |
| Size | Depends on sampling period and recording duration. | Can grow rapidly if method is called frequently. | Typically more compact because aggregate stats are stored. |
| Typical question | Which stacks appear frequently while running? | Which specific call was slow and where was it called from? | How many calls does the method have and what are min/avg/max? |

**Note on time:** MethodTiming and MethodTrace measure elapsed wall-clock execution time, including wait time inside the method; this is not pure CPU time. If a method waits on a database or network, duration can be large even when CPU usage is low.

## 4. JEP 520 Method Filtering Mechanism

Both **jdk.MethodTrace** and **jdk.MethodTiming** have a setting named **filter**. A filter is a semicolon-separated list of targets. Java SE 25 supports four target forms:

| Filter Form | Example | Scope |
| --- | --- | --- |
| **class** | **com.example.OrderService** | Methods belonging to the named class. |
| **class-method** | **com.example.OrderService::place** | Method named place in class OrderService. |
| **method** | **::close** | Methods named close, without restricting class name in the filter. |
| **annotation** | **@com.example.Profiled** | Methods annotated with the specified annotation. |

Multiple targets can be combined using **;**:

~~~text
com.example.OrderService::place;com.example.PricingService::calculate
~~~

Filters use Java class and method name syntax; they are not regular expressions and have no wildcards. Filter grammar does not include method parameter signatures. If a class has multiple overloads with the same name, inspect recorded results to confirm exactly which methods were selected.

### 4.1. Selecting an Entire Class

If you need to observe every method in a small class, use its fully qualified name:

~~~text
com.example.checkout.OrderService
~~~

This is convenient when you do not yet know which method in the class is the hotspot. Do not use a very large class or a framework class with hundreds of methods if your goal is only to measure one operation.

### 4.2. Selecting One Method in a Class

~~~text
com.example.checkout.OrderService::place
~~~

This is typically the best choice for production investigations: clear scope, easy to explain, and emits fewer events than recording the whole class.

### 4.3. Selecting Methods by Name

~~~text
::close
~~~

This filter can match close methods across many classes. Use it only when you genuinely want to compare a method name across multiple classes. If the application has many resource types, prefer class-method to avoid out-of-scope collection.

### 4.4. Selecting Methods by Annotation

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface Profiled {
}
~~~

Mark the methods to observe:

~~~java
public class OrderService {
    @Profiled
    public Order place(OrderRequest request) {
        // Business logic
        return new Order();
    }
}
~~~

Filter:

~~~text
@com.example.Profiled
~~~

This is helpful when a team marks a set of methods by engineering convention. The annotation is only a target-selection criterion; it does not turn a method into a transaction, emit JFR events by itself, or replace authorization.

### 4.5. Constructors and Static Initializers

The filter grammar supports special names:

~~~text
com.example.OrderService::<init>
com.example.OrderService::<clinit>
~~~

**init** represents constructors, and **clinit** represents the static initializer. Use them when investigating object creation or class initialization time. Enable them only in a short recording restricted to specific classes because constructors or static initializers can run in many contexts.

## 5. Four Core Settings and Two Additional Control Settings

JFR provides common event settings. Not every event uses every setting in the same way; inspect the event descriptor or Java SE 25 documentation before applying them.

| Setting | Meaning | When to Use |
| --- | --- | --- |
| **enabled** | Turn event on or off. | Enable only events you need to observe. |
| **filter** | Select class/method/annotation for MethodTrace and MethodTiming. | Narrow instrumentation to the target. |
| **threshold** | Omit events shorter than duration threshold. | Skip very fast calls and focus on outliers. |
| **stackTrace** | Record stack trace at the event site. | Enable when call paths are needed; disable if only duration is needed to save space. |
| **period** | Periodic event emission interval. | Use only with periodic events; MethodTiming emits stats per chunk. |
| **throttle** | Limit event write rate per unit of time. | Curb event rate when the event supports this setting. |

### Threshold Is Not a Timeout

Setting threshold to **5 ms** tells JFR to drop events with duration shorter than 5 ms; it does not cancel a method running past 5 ms, interrupt threads, or cap execution time.

### Period Is Not a Threshold

**period** sets how often periodic events are emitted. **threshold** filters by event duration. Do not apply period arbitrarily to every event; for example, MethodTiming aggregates data and emits per chunk, while MethodTrace emits events per selected invocation.

### Throttle Does Not Replace a Filter

Throttle caps the rate at which events are written, whereas filter determines which methods are observed. Selecting too many methods and relying solely on throttle causes rate-limited data loss of invocations you actually needed to investigate. Filter the right targets first, then use throttle as an additional safety layer.

## 6. Setting Threshold and Stack Trace for MethodTrace

MethodTrace records every invocation matching the filter. If a method is called thousands of times per second, events can grow rapidly. A duration threshold helps focus on slow calls:

~~~text
jdk.MethodTrace#enabled=true
jdk.MethodTrace#filter=com.example.OrderService::place
jdk.MethodTrace#threshold=10ms
jdk.MethodTrace#stackTrace=true
~~~

In this example, only OrderService's place method is selected; calls shorter than 10 ms are skipped; remaining calls include stack traces to identify call paths.

| Goal | Suggested Starting Threshold | Stack Trace |
| --- | --- | --- |
| Find very slow invocations | 20–50 ms | Enabled |
| Find moderate latency in a key method | 5–10 ms | Enabled |
| Need event timing only, caller already known | As required, can be low | Disabled if stack is not needed |
| Inspect infrequently called methods | 0 ms in a short recording | Enabled |

These figures are starting points for experimentation, not universal system thresholds. Setting the threshold too high can miss frequent moderately slow invocations. Setting 0 ms on a very high-frequency method can cause the JFR file to grow rapidly.

**Do not treat threshold as a final SLA pass/fail criterion.** An 8 ms method can matter if it lies on the p99 request path, whereas a 50 ms method might run only in a non-critical background task. Set thresholds according to your observation goal and correlate against real request latency.

## 7. Choosing Filters for MethodTiming

MethodTiming fits when you need to know which methods have high invocation counts or notable minimum/average/maximum times. For example:

~~~text
jdk.MethodTiming#enabled=true
jdk.MethodTiming#filter=com.example.OrderService::place
~~~

MethodTiming aggregates statistics for selected methods and emits events on the recording chunk cycle. Data includes:

- **Invocations:** number of calls aggregated.
- **Minimum Time:** minimum observed time.
- **Average Time:** average time.
- **Maximum Time:** maximum time.

Times are approximations based on the JVM's clock/timing implementation. With coarse clock resolution or very few calls, some timing fields may lack reliable values. Do not over-interpret a small sample.

**MethodTiming does not provide per-invocation stack traces.** If average or maximum is high and you need the call path of specific calls, run a second recording with MethodTrace using a narrow filter and appropriate threshold.

## 8. Starting MethodTrace via the Command Line

Example recording invocations of a method for 30 seconds:

~~~bash
java -XX:StartFlightRecording:filename=method-trace.jfr,duration=30s,settings=profile,jdk.MethodTrace#enabled=true,jdk.MethodTrace#filter=com.example.OrderService::place,jdk.MethodTrace#threshold=5ms,jdk.MethodTrace#stackTrace=true -jar app.jar
~~~

In this command:

- **filename** sets the recording file name.
- **duration** bounds the recording window.
- **settings=profile** uses the built-in profiling configuration.
- **jdk.MethodTrace#filter** limits which method is tracked.
- **threshold** skips invocations shorter than 5 ms.
- **stackTrace=true** retains stack traces for recorded invocations.

After the recording completes:

~~~bash
jfr summary method-trace.jfr
jfr view jdk.MethodTrace method-trace.jfr
jfr print --events jdk.MethodTrace --stack-depth 20 method-trace.jfr
~~~

If running the application via classpath rather than a JAR:

~~~bash
java -XX:StartFlightRecording:filename=method-trace.jfr,duration=30s,settings=profile,jdk.MethodTrace#filter=com.example.OrderService::place,jdk.MethodTrace#threshold=5ms -cp app.jar com.example.Main
~~~

Substitute class names, JARs, filters, and payloads for your project. Never pass customer data or secrets on the command line.

## 9. Starting MethodTiming via the Command Line

To record statistics for the place method:

~~~bash
java -XX:StartFlightRecording:filename=method-timing.jfr,duration=60s,settings=profile,jdk.MethodTiming#enabled=true,jdk.MethodTiming#filter=com.example.OrderService::place -jar app.jar
~~~

Inspect aggregate results:

~~~bash
jfr summary method-timing.jfr
jfr view method-timing method-timing.jfr
jfr print --events jdk.MethodTiming method-timing.jfr
~~~

The results help answer:

- How many times was the method called during the recording window?
- Is the average time higher than expected?
- Did a few very slow calls push the maximum up sharply?
- Should you follow up by tracing this method with MethodTrace or investigating dependencies it calls?

**MethodTiming records statistics per chunk**, so an overly short recording window or a workload that rarely calls the method can yield insufficient numbers. Run enough representative requests and note the recording timestamps/periods when interpreting results.

## 10. Combining Multiple Methods and Multiple Events

You can put multiple targets into one filter using semicolons:

~~~bash
java -XX:StartFlightRecording:filename=checkout-trace.jfr,duration=45s,settings=profile,jdk.MethodTrace#enabled=true,jdk.MethodTrace#filter="com.example.OrderService::place;com.example.PricingService::calculate;com.example.InventoryService::reserve",jdk.MethodTrace#threshold=10ms,jdk.MethodTrace#stackTrace=true -jar app.jar
~~~

The filter selects three methods in the same recording. This is useful when tracking a business flow across service layers.

In shells, semicolons have special meaning; wrap the entire filter value in quotes so the shell passes it as one argument. Quoting syntax can differ across Bash, PowerShell, and CI YAML; verify the actual command if the filter gets split into separate commands.

You can record additional events to put method timing into context:

~~~bash
java -XX:StartFlightRecording:filename=checkout-investigation.jfr,duration=60s,settings=profile,jdk.MethodTiming#filter=com.example.OrderService::place,jdk.ExecutionSample#enabled=true,jdk.GarbageCollection#enabled=true,jdk.ThreadPark#enabled=true -jar app.jar
~~~

MethodTiming provides aggregate figures, ExecutionSample provides hot stacks, and GC plus ThreadPark help correlate method timing with JVM activity. Do not enable every event at once; add only events that answer the investigative question.

## 11. Creating Custom JFC Files to Reuse Filters

When a team frequently investigates the same set of methods, save the configuration in a **.jfc** file instead of repeating long command lines.

Create a MethodTrace configuration based on profile:

~~~bash
jfr configure --input profile.jfc --output checkout-trace.jfc jdk.MethodTrace#enabled=true jdk.MethodTrace#filter=com.example.OrderService::place jdk.MethodTrace#threshold=5ms jdk.MethodTrace#stackTrace=true
~~~

Create a MethodTiming configuration:

~~~bash
jfr configure --input profile.jfc --output checkout-timing.jfc jdk.MethodTiming#enabled=true jdk.MethodTiming#filter=com.example.OrderService::place
~~~

Then run:

~~~bash
java -XX:StartFlightRecording:filename=checkout-trace.jfr,duration=30s,settings=checkout-trace.jfc -jar app.jar
java -XX:StartFlightRecording:filename=checkout-timing.jfr,duration=60s,settings=checkout-timing.jfc -jar app.jar
~~~

Verify the configuration:

~~~bash
jfr configure --input checkout-trace.jfc --output checkout-trace-verified.jfc --verbose
jfr help configure
~~~

Do not edit default.jfc or profile.jfc directly inside the JDK directory. Create separate files, name them after their purpose, store them in version control, and document the owner, expected usage window, selected methods, and rationale for thresholds.

### 11.1. Multi-Target Filters in JFC

When multiple methods are needed, set the filter value to a semicolon-separated string:

~~~bash
jfr configure --input profile.jfc --output order-flow.jfc "jdk.MethodTrace#filter=com.example.OrderService::place;com.example.PricingService::calculate;com.example.InventoryService::reserve" jdk.MethodTrace#threshold=10ms
~~~

Keep quotes around the entire filter argument so the shell does not treat the semicolon as a command delimiter.

## 12. Configuring via the Java Recording API

When a test harness or internal tool needs to create recordings, configure events using the API:

~~~java
import java.nio.file.Path;
import java.time.Duration;
import jdk.jfr.Configuration;
import jdk.jfr.Recording;

public final class MethodTraceRecording {

    public static void main(String[] args) throws Exception {
        Configuration profile = Configuration.getConfiguration("profile");

        try (Recording recording = new Recording(profile)) {
            recording.setName("order-method-trace");
            recording.enable("jdk.MethodTrace")
                    .with("filter", "com.example.OrderService::place")
                    .withThreshold(Duration.ofMillis(5))
                    .with("stackTrace", "true");

            recording.start();
            runRepresentativeWorkload();
            recording.stop();
            recording.dump(Path.of("order-method-trace.jfr"));
        }
    }

    private static void runRepresentativeWorkload() {
        // Run the application's test workload.
    }
}
~~~

To use MethodTiming, change the enabled event:

~~~java
recording.enable("jdk.MethodTiming")
        .with("filter", "com.example.OrderService::place");
~~~

MethodTiming aggregates metrics per chunk, so it does not take an invocation threshold like MethodTrace. If you want both events configured together, enable each separately with its corresponding filter. Under the module system, the module containing the code must declare **requires jdk.jfr;**.

## 13. Distinguishing Recording-Time Filtering from Read-Time Filtering

This distinction is essential for controlling overhead:

| Stage | How Filtering Works | Effect |
| --- | --- | --- |
| **Before/during event recording** | JFC or event settings such as MethodTrace filter, threshold, throttle. | Reduces the number of instrumented methods or recorded events. |
| **After recording** | jfr print --events, --categories, --stack-depth; JMC filters. | Reduces displayed/analyzed data, without recovering overhead already incurred during recording. |
| **At application layer** | Custom events emitted only when business conditions hold. | Limits events from application code based on designed conditions. |

Example:

~~~bash
# Filter events after the recording file already exists
jfr print --events jdk.MethodTrace --stack-depth 15 method-trace.jfr
~~~

This command only chooses which events to print. If the initial recording already instrumented and recorded too many methods, filtering afterward does not eliminate the cost already paid. To reduce overhead, configure filters and scope before or when the recording starts.

## 14. Choosing Filters, Thresholds, and Durations

A practical workflow can proceed iteratively:

1. **Locate suspect areas:** use a profiling recording or metrics to identify classes/services likely causing slowness.
2. **Select a few methods:** prefer specific class-method targets; avoid filtering entire broad packages unless necessary.
3. **Choose the event:** MethodTiming for aggregate numbers; MethodTrace for individual invocations.
4. **Set threshold:** pick a cutoff lower than the latency under investigation, yet high enough to drop uninteresting calls.
5. **Decide on stack traces:** enable if callers are needed; disable once call paths are known and only durations are required.
6. **Bound the recording:** set duration, run a representative workload, and stop once data is captured.
7. **Inspect results:** review invocation count, min/avg/max, or individual traces; correlate with request latency and other JVM events.
8. **Narrow or expand with control:** if evidence is insufficient, add related methods or adjust threshold in the next recording.

### Quick Selection Matrix

| Question | Event and Starting Configuration |
| --- | --- |
| Which method in the service has high average time? | MethodTiming, filtered by class or method. |
| How many times is the method called? | MethodTiming. |
| Which specific calls exceed 20 ms? | MethodTrace, narrow filter, 20 ms threshold. |
| Who is calling the slow method? | MethodTrace with stackTrace=true. |
| Which constructor slows down startup? | MethodTiming or MethodTrace filtering constructors. |
| Which annotation-marked group of methods is slow? | Annotation filter, then inspect MethodTiming/MethodTrace. |
| App is slow but method is unknown? | ExecutionSample/profile recording first, then choose methods. |
| Is the method slow due to CPU or I/O wait? | Combine JFR method timing with ExecutionSample, socket/file events, and thread states. |

**Do not confuse method time with CPU time:** MethodTiming includes time spent blocked/waiting. If a method waits 200 ms on a database, MethodTiming can show a large duration without proving the CPU worked for 200 ms. Correlate with ExecutionSample or platform-appropriate CPU-time profiling.

## 15. Overhead and Limits to Know

JEP 520 uses bytecode instrumentation to time/trace selected methods. Cost therefore depends on:

- Number of methods in the filter.
- Call frequency of those methods.
- Number of events emitted by MethodTrace.
- Threshold and throttle.
- Stack trace capture.
- Recording duration and buffer/disk sizes.

### Principles for Reducing Overhead

- Start with MethodTiming if only aggregate figures are needed.
- Use MethodTrace for a few specific methods and a short window.
- Set thresholds matching the investigation goal; do not default to 0 ms on very high-frequency methods.
- Enable stackTrace only when call paths are needed.
- Do not instrument entire libraries/frameworks without justification.
- Use suitable duration and maxsize/maxage limits for recordings.
- Re-measure without method tracing enabled to estimate the configuration's overhead.

### Interpretation Limits

1. MethodTiming provides approximate times and chunk-based statistics, not exact microbenchmark measurements.
2. MethodTrace can generate large event volume if methods are invoked frequently.
3. Filtering by method name does not filter by full signature; overloads must be inspected.
4. MethodTiming does not provide per-invocation stack traces.
5. Wall-clock time does not equal CPU time.
6. Instrumentation can alter timing; do not treat JFR numbers as absolute benchmarks for comparing tiny changes.

When you need microsecond/nanosecond benchmarks with controlled warmup and forks, use **JMH** for dedicated benchmarking; use JFR to observe application behavior under near-real workloads. The two tools complement each other.

## 16. Security and Privacy

JFR recordings can contain class names, method names, stack traces, thread names, and custom event payloads. With MethodTrace, stack traces can expose internal structure or business component names.

- Do not record tokens, passwords, session IDs, sensitive request content, or personal data in custom events.
- Share recording files only with authorized personnel.
- Limit file retention periods and delete investigation files once no longer needed.
- When sharing is necessary, remove unneeded events with jfr scrub and verify the output file.
- Do not upload production files to public repositories or unprotected tickets.
- Do not use broad filters to collect third-party library methods unless specifically required for the investigation.

Example removing a sensitive application event before sharing a recording:

~~~bash
jfr scrub --exclude-events com.example.SensitivePayload recording.jfr recording-scrubbed.jfr
~~~

Scrub drops events by filter; it does not automatically mask sensitive data inside other events. Inspect the scrubbed recording before sharing.

## 17. Common Errors and Diagnostics

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| No jdk.MethodTrace in file | Filter mismatch, event not enabled, or recording not running when method was called. | Check fully qualified class/method name, enabled setting, and workload. |
| MethodTrace present but missing short invocations | Threshold higher than call durations. | Lower threshold in a test recording. |
| JFR file too large | Filter too broad, high-frequency method, low threshold, or stack traces enabled excessively. | Narrow filter, raise threshold, shorten duration, or disable stack traces. |
| No stack traces visible | stackTrace=false or event/recording does not store stacks. | Enable stackTrace for MethodTrace and check JFC config. |
| MethodTiming shows low invocation count | Workload did not call method enough or recording too short. | Run a representative workload longer. |
| MethodTiming lacks reliable min/avg/max | Few invocations or insufficient clock resolution. | Increase call count and treat missing values as insufficient data. |
| High MethodTiming yet low CPU | Method waiting on I/O, locks, or dependencies. | Correlate socket/file events, ThreadPark, monitor events, and CPU samples. |
| Multi-method filter records only one method | Semicolon split into separate commands by shell, or malformed filter string. | Quote the entire filter value and inspect generated JFC. |
| Annotation-filtered methods missing | Wrong annotation name or filter mismatch with annotation type. | Use fully qualified annotation class and inspect event metadata. |
| Wildcard filter does not work | Filter grammar does not support wildcards/regex. | Use valid class, class-method, method, or annotation syntax. |
| jfr view does not recognize view name | Syntax error or JDK/jfr tool version mismatch. | Use jfr help view and jfr view all-views. |
| Recording slows application down | Instrumentation too broad or duration too long. | Narrow scope, switch to MethodTiming, raise threshold, and measure overhead. |

### Pre-Conclusion Verification Checklist

1. Confirm java and jfr both belong to JDK 25.
2. Confirm the recording has the right duration and filename.
3. Check that filters use exact fully qualified names.
4. Check that events are enabled and thresholds do not filter out all invocations.
5. Verify the workload actually invoked the methods during capture.
6. Use jfr summary and jfr print to confirm events exist before opening JMC.
7. Correlate method duration with CPU, I/O, locks, and GC.
8. Document JDK build, filter, threshold, stackTrace, duration, and workload for reproducibility.

## 18. Practice Exercises

### Exercise A — MethodTiming for a Service

Create an OrderService class with a place method invoked repeatedly. Enable MethodTiming and filter by class-method. Run a workload with at least a few hundred requests, then inspect invocation count, minimum, average, and maximum.

**Pass:** able to explain which method was selected and why statistics are meaningful only under a representative workload.

### Exercise B — MethodTrace with Threshold

Enable MethodTrace for OrderService.place with a 10 ms threshold and stackTrace=true. Generate a workload with some intentionally slow requests, then inspect recorded invocations.

**Pass:** demonstrate that invocations shorter than the threshold do not appear; slow invocations include stack traces identifying callers.

### Exercise C — Comparing Class vs. Method Filters

Create two recordings: one filtered by class name OrderService, one filtered only by OrderService.place. Compare event counts and file sizes.

**Pass:** able to explain why a class filter can be broader than class-method.

### Exercise D — Filtering by Annotation

Annotate several methods with Profiled. Configure an annotation filter and confirm only matching methods are observed.

**Pass:** understand that annotations act as method-selection criteria, not as self-emitting event mechanisms.

### Exercise E — Combining Multiple Targets

Filter OrderService.place, PricingService.calculate, and InventoryService.reserve using semicolons. Observe ordering and durations in the same recording.

**Pass:** quote the filter properly in the shell and determine which method consumes more time.

### Exercise F — Slow Method Due to I/O or CPU?

Create one method with a simulated database wait and one method with a CPU loop. Compare MethodTiming against ExecutionSample and I/O events.

**Pass:** able to explain why high wall-clock method duration does not imply high CPU usage.

## 19. Self-Check Questions

1. Which two events does JEP 520 add to JFR in Java 25?
2. How does MethodTrace differ from MethodTiming in data format and level of detail?
3. Why cannot MethodTiming replace per-invocation stack traces?
4. How does a class-method filter differ from a method-name filter?
5. Which target forms are supported by Java 25's filter grammar?
6. Why should MethodTrace/MethodTiming filters be applied during recording rather than only via jfr print afterward?
7. What does threshold do, and why is it not a timeout?
8. How do stackTrace and throttle affect data volume?
9. Why can MethodTiming report large times while CPU usage is low?
10. When should you use ExecutionSample before MethodTrace?
11. Why should MethodTrace not be enabled for every framework method in long-running production?
12. What should you check if an annotation filter produces no events?

## 20. Official References

- [JEP 520 — JFR Method Timing & Tracing](https://openjdk.org/jeps/520): goals and method timing/tracing mechanics via bytecode instrumentation in Java 25.
- [Significant Changes in JDK 25 Release — Oracle](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html): confirms JFR Method Timing & Tracing as a JDK 25 change.
- [JFR Package Summary — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/package-summary.html): enabled, threshold, period, stackTrace, throttle settings, and MethodTrace/MethodTiming filter grammar.
- [EventSettings — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/EventSettings.html): configuring events via Java API.
- [Configure Events and Flight Recorder — Java SE 25](https://docs.oracle.com/en/java/javase/25/jfapi/configuration.html): JFC, event settings, and limiting data volume.
- [The java Command — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): StartFlightRecording and event-setting syntax.
- [The jfr Command — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html): viewing, printing, filtering, and scrubbing recordings.
- [What's New in Java 25 — Inside Java](https://inside.java/2025/10/17/new-in-jdk-25-2-mins/): command-line examples and output of MethodTrace/MethodTiming.

**Currentness Note:** JEP 520 is a JFR feature in Java 25, not a preview. Method filters, thresholds, and stack traces limit collection scope directly at recording time. MethodTiming numbers are approximate execution-time statistics, not CPU time; MethodTrace can generate many events, so use narrow filters and time-bounded recordings.

**Deliverable:** a JFC file with a clear filter, a MethodTiming or MethodTrace recording, start and analysis commands, a table explaining filter/threshold/stackTrace, event counts and file size, plus notes on overhead and metric limitations. The submission must demonstrate control over instrumentation scope and JFR data volume for your Java 25 observation objective.
