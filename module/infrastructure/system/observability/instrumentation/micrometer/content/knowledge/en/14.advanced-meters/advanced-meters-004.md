# MeterProvider for Reusing Common Configuration When Tags Are Determined Dynamically

In many situations, a meter has a fixed portion of configuration and a few tags that are only known when an operation completes. For example, every run of a job uses the same Timer name, the same description, and the same job name tag, while the outcome tag is only determined after the job succeeds, fails, or is rejected.

You could create a new builder on each recording, add the dynamic tags, and register the meter. That approach is functionally correct, but it repeats configuration and allocates extra builder objects. Micrometer's **MeterProvider** solves this case with a shared configuration template: create the provider once from a builder and registry, then call **withTag** or **withTags** to supply the varying tags at each usage site.

MeterProvider is appropriate when you need to reuse common configuration while selecting tags at runtime. It is not a new registry, does not store business state, and does not limit tag cardinality by itself. Each dynamic tag combination can still create a separate meter in the registry.

## 1. The problem with repeatedly creating builders

Suppose the application measures the execution time of a job. The meter name, description, and job name are all fixed; only the final status changes:

~~~java
Timer.Sample sample = Timer.start(registry);
String status = "failure";

try {
    Result result = job.execute();
    status = result.status();
} finally {
    Timer timer = Timer.builder("job.execution")
        .description("Job execution duration")
        .tag("job.name", "invoice-export")
        .tag("status", status)
        .register(registry);

    sample.stop(timer);
}
~~~

This approach creates the right Timer with the status tag determined after the job runs. However, each execution creates a new Timer.Builder and repeats the name, description, and fixed tags. When instrumentation sits on a high-throughput path, repeated builder objects create extra work for the garbage collector and make the code more verbose.

For simple meters, you can use registry shortcut methods such as **registry.timer(name, tags)** or **registry.counter(name, tags)**. That works well when configuration consists only of a name and a few tags. When you need to reuse multiple builder attributes such as description, base unit, or distribution configuration, MeterProvider consolidates the fixed configuration in one place.

## 2. What is MeterProvider?

MeterProvider is a convenience interface nested inside Micrometer's **Meter**. The typical type looks like **Meter.MeterProvider<T>**, where T is a specific meter type such as Timer or Counter.

A provider is created from a builder via **withRegistry(registry)**. The builder holds the fixed properties such as meter name, description, base unit, common tags, and statistics configuration. The provider then accepts dynamic tags via **withTag(key, value)** or **withTags(...)** and returns the meter registered in the registry.

~~~java
Meter.MeterProvider<Timer> timerProvider =
    Timer.builder("job.execution")
        .description("Job execution duration")
        .tag("job.name", "invoice-export")
        .withRegistry(registry);
~~~

Here, the shared configuration is defined once:

- The meter name is **job.execution**.
- The description describes execution duration.
- The tag **job.name=invoice-export** has a fixed value.
- The registry receives and manages the Timers created from the provider.

When the result is known, the code only supplies the dynamic tag:

~~~java
Timer timer = timerProvider.withTag("status", "success");
~~~

The returned Timer has both the fixed **job.name** tag and the dynamic **status** tag. When called again with the same tag combination, the registry returns the corresponding already-registered meter rather than creating a different meter ID.

MeterProvider has been supported in Micrometer since version 1.12.0. This API is not available for every meter type; common builders supporting provider include Counter, Timer, LongTaskTimer, and DistributionSummary. Check the Micrometer version your application uses before adopting it.

## 3. Distinguishing fixed configuration from dynamic tags

Designing a provider starts by separating properties into two groups:

| Group | Where to place? | Examples |
|---|---|---|
| Fixed properties | Builder before calling withRegistry | Meter name, description, base unit, job name, operation type |
| Dynamic tags | withTag or withTags at the call site | Outcome, processing channel, response category |

Example with Timer:

~~~java
Meter.MeterProvider<Timer> jobTimer = Timer.builder("job.execution")
    .description("Background job execution duration")
    .tag("job.name", "invoice-export")
    .tag("operation", "export")
    .withRegistry(registry);
~~~

The two tags **job.name** and **operation** are always the same, so they belong on the builder. The **status** tag varies by outcome and is added when stopping the sample.

Do not place a value that can vary per request onto the shared builder. The builder creating the provider is a long-lived configuration template; if a tag needs to be dynamic, pass it on the corresponding provider call. Likewise, do not create a new provider for every request, because doing so eliminates the reuse benefit.

## 4. Complete example: timing a job and selecting tags after completion

Timer.Sample lets you start measuring before knowing the final status. When the job finishes, the provider selects the Timer by the status tag:

~~~java
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class JobMetrics {

    private final MeterRegistry registry;
    private final Meter.MeterProvider<Timer> executionTimer;

    public JobMetrics(MeterRegistry registry) {
        this.registry = registry;
        this.executionTimer = Timer.builder("job.execution")
            .description("Background job execution duration")
            .tag("job.name", "invoice-export")
            .withRegistry(registry);
    }

    public void execute(Runnable job) {
        Timer.Sample sample = Timer.start(registry);
        String status = "failure";

        try {
            job.run();
            status = "success";
        } catch (JobRejectedException exception) {
            status = "rejected";
            throw exception;
        } finally {
            Timer timer = executionTimer.withTag("status", status);
            sample.stop(timer);
        }
    }
}
~~~

The result is the same meter name with separate series per status:

- **job.execution{job.name="invoice-export", status="success"}**
- **job.execution{job.name="invoice-export", status="failure"}**
- **job.execution{job.name="invoice-export", status="rejected"}**

Each run records duration only to the Timer corresponding to the final outcome. The finally block ensures the sample is stopped even if the job throws an exception. The status value is initialized to **failure** so uncaught errors are still classified. In real applications, exception types and classification rules should follow the job's contract.

This example assumes **JobRejectedException** is a type of RuntimeException. If the job's API uses a result object instead of exceptions, set status from the return value and stop the sample at the single exit point.

## 5. Using withTags to add multiple dynamic tags

When multiple dimensions are only determined at recording time, use **withTags** with key-value pairs:

~~~java
Meter.MeterProvider<Counter> processedJobs =
    Counter.builder("jobs.processed")
        .description("Number of processed jobs")
        .tag("service", "billing")
        .withRegistry(registry);

// At processing time:
processedJobs.withTags(
    "status", "success",
    "queue", "priority"
).increment();
~~~

The Counter is created with the fixed tag **service=billing** and the two dynamic tags **status** and **queue**. The withTags method takes alternating key and value arguments; the number of elements must be even.

If there is only one dynamic tag, **withTag(key, value)** keeps the code shorter. If tags are already prepared as an Iterable<Tag>, you can pass them directly to the corresponding overload.

Do not pass the same key in both fixed configuration and dynamic tags. Define clearly which keys belong to the builder and which belong to the call site so the schema remains readable and does not depend on duplicate-key override behavior.

## 6. Reusing a provider for Counter

Counter is suitable when counting events and classifying them with dynamic tags. For example, job completion counts can be grouped by outcome:

~~~java
public final class JobOutcomeMetrics {

    private final Meter.MeterProvider<Counter> outcomes;

    public JobOutcomeMetrics(MeterRegistry registry) {
        this.outcomes = Counter.builder("jobs.outcomes")
            .description("Number of job processing outcomes")
            .tag("job.name", "invoice-export")
            .withRegistry(registry);
    }

    public void record(String status) {
        outcomes.withTag("status", normalizeStatus(status))
            .increment();
    }

    private String normalizeStatus(String status) {
        if ("success".equals(status)
                || "failure".equals(status)
                || "rejected".equals(status)) {
            return status;
        }
        return "unknown";
    }
}
~~~

The provider reuses the meter name, description, and job tag. The record method simply determines the status and increments the corresponding Counter. Values are normalized to a finite set to prevent arbitrary tags.

You can read each Counter in the registry by tag combination:

~~~java
double successes = registry.get("jobs.outcomes")
    .tag("job.name", "invoice-export")
    .tag("status", "success")
    .counter()
    .count();
~~~

The provider helps reuse configuration and the meter registration API. It does not turn Counter into a single total counter regardless of tags; each tag combination is a separate meter ID.

## 7. Providers for LongTaskTimer and DistributionSummary

MeterProvider can also be used with LongTaskTimer and DistributionSummary.

With LongTaskTimer, the provider can hold task type configuration while dynamic tags identify the work group at start time:

~~~java
Meter.MeterProvider<LongTaskTimer> activeJobs =
    LongTaskTimer.builder("jobs.active")
        .description("Count and duration of active jobs")
        .tag("service", "billing")
        .withRegistry(registry);

LongTaskTimer.Sample sample =
    activeJobs.withTag("queue", "priority").start();

try {
    job.run();
} finally {
    sample.stop();
}
~~~

Each run needs its own Sample and must stop it in finally. The queue tag should come from a bounded set of values, such as **priority**, **standard**, or **bulk**.

With DistributionSummary, a provider is appropriate when recording numeric values and classifying them along a dimension known at recording time:

~~~java
Meter.MeterProvider<DistributionSummary> payloadSizes =
    DistributionSummary.builder("message.payload.size")
        .description("Processed payload size")
        .baseUnit("bytes")
        .withRegistry(registry);

payloadSizes.withTag("format", "json").record(payloadBytes);
payloadSizes.withTag("format", "binary").record(payloadBytes);
~~~

The two recordings share the same meter configuration and differ in the format tag value. DistributionSummary records the distribution of payloadBytes within each format group.

## 8. How is a provider reused in Spring Boot?

In a Spring Boot application, MeterRegistry is typically auto-configured and managed according to the ApplicationContext lifecycle. An instrumentation component can receive the registry via constructor injection, create a MeterProvider once, and keep the provider in a field:

~~~java
@Component
public class ApiMetrics {

    private final Meter.MeterProvider<Counter> responses;

    public ApiMetrics(MeterRegistry registry) {
        this.responses = Counter.builder("api.responses")
            .description("API responses by outcome")
            .tag("component", "orders")
            .withRegistry(registry);
    }

    public void record(String status) {
        responses.withTag("status", normalizeStatus(status)).increment();
    }

    private String normalizeStatus(String status) {
        if ("success".equals(status)
                || "failure".equals(status)
                || "rejected".equals(status)) {
            return status;
        }
        return "unknown";
    }
}
~~~

The singleton bean retains the provider for the application's lifetime. Each processing call simply invokes withTag to retrieve the corresponding Counter and update it. The component does not need to create or close the Spring-managed registry itself.

Do not create a provider inside a controller method or per incoming request. Doing so increases object allocation and repeats configuration. Also do not close the MeterRegistry from a consuming component; registry lifecycle belongs to the container or owner that created it.

## 9. MeterProvider does not replace cardinality control

Dynamic tags are the main reason to use MeterProvider, but dynamic does not mean unbounded. Every new tag value can create an additional meter ID and time series. If status has only three values, the number of meters is predictable. If a tag is a request ID, user ID, or arbitrary filename, the meter count can grow with traffic.

Choose values from a finite set:

| Dynamic tag | Suitable values | Values to avoid |
|---|---|---|
| status | success, failure, rejected | Exception messages |
| queue | priority, standard, bulk | Per-job generated queue IDs |
| region | ap-southeast, eu-west | Client IPs or coordinates |
| format | json, xml, binary | Filenames or object IDs |
| method | GET, POST, PUT, DELETE | Arbitrary method strings from requests |

If data may be missing, normalize to a value like **unknown** or **not_applicable** instead of omitting the tag in some branches. Meters with the same name should have the same set of tag keys.

MeterProvider does not restrict the number of values by itself. You can combine input normalization, enums, shared instrumentation APIs, and MeterFilter as a safeguard. MeterFilter helps limit or adjust meters via registry configuration, but it does not replace sound tag design at the point where data originates.

## 10. When to use MeterProvider and when not to?

| Situation | Appropriate approach | Reason |
|---|---|---|
| Name, tags, and configuration are all fixed | Register the meter once and keep the meter | No provider needed without dynamic tags |
| Only a name and a few simple tags | Use MeterRegistry shortcut methods | Shorter code with minimal configuration |
| Many fixed builder properties, tags vary by outcome | MeterProvider | Reuses configuration and supplies tags at call sites |
| Need to choose Timer after operation completes | Timer.Sample combined with MeterProvider | Selects outcome tag at stop time |
| Unbounded tag values | Redesign tags before using a provider | Provider does not prevent cardinality growth |
| Need a meter that does not support MeterProvider | Use the corresponding builder or registry API | Provider is available only for certain meter types |

MeterProvider is most helpful when the shared configuration is substantial enough and the dynamic tags have a controlled value set. For a meter that uses only one fixed tag combination, holding the meter directly in a field is simpler.

## 11. Testing the provider and tag combinations

You can use SimpleMeterRegistry to verify that the provider creates or retrieves meters by tag combination:

~~~java
@Test
void providerReusesMeterForTheSameTagCombination() {
    try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
        Meter.MeterProvider<Counter> provider =
            Counter.builder("jobs.outcomes")
                .tag("job.name", "invoice-export")
                .withRegistry(registry);

        provider.withTag("status", "success").increment();
        provider.withTag("status", "success").increment();
        provider.withTag("status", "failure").increment();

        assertEquals(
            2.0,
            registry.get("jobs.outcomes")
                .tag("job.name", "invoice-export")
                .tag("status", "success")
                .counter()
                .count()
        );

        assertEquals(
            1.0,
            registry.get("jobs.outcomes")
                .tag("job.name", "invoice-export")
                .tag("status", "failure")
                .counter()
                .count()
        );

        assertEquals(2, registry.getMeters().size());
    }
}
~~~

The test verifies that two recordings with status success update the same Counter, while status failure creates a different meter ID. The total number of meters in the registry is two because there are two status combinations.

In real tests, also check:

- Meters with the same name share the same set of tag keys.
- Dynamic values always stay within the allowed set.
- The builder is created only once during the component lifecycle.
- Timer.Sample is stopped exactly once in both success and exception branches.
- The number of created tag combinations does not exceed the expected limit.
- MeterFilter and the target registry handle the meter as configured.

SimpleMeterRegistry tests registration and update logic in memory. When you need to verify metric names, formatting, or series counts at the backend, write integration tests with the target registry/exporter.

## 12. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Creating a provider per request | Loses reuse benefit, increases object allocation | Create the provider once in the component |
| Putting varying tags on the shared builder | Configuration does not reflect each run accurately | Pass dynamic tags via withTag/withTags |
| Using request ID or user ID as a tag | Unbounded cardinality growth | Use a finite set of values |
| Omitting a tag when data is absent | Inconsistent schema for the same meter name | Use a fallback such as unknown |
| Using provider with an unsupported meter | No corresponding withRegistry API | Check the meter type and builder |
| Confusing Micrometer MeterProvider with OpenTelemetry | Wrong API and dependency | Use Meter.MeterProvider in Micrometer |
| Thinking provider creates its own registry | Incorrect lifecycle management | Provider uses the passed-in registry |
| Assuming provider caps the number of meters | High cardinality can still occur | Normalize tags and use MeterFilter when needed |

## 13. Implementation checklist

- [ ] Confirm the Micrometer version supports MeterProvider.
- [ ] Choose meter name, description, base unit, and fixed tags on the builder.
- [ ] Call withRegistry(registry) once when initializing the component.
- [ ] Store MeterProvider in a field for reuse.
- [ ] Supply dynamic tags using withTag or withTags at call sites.
- [ ] Keep the tag key set consistent for the same meter name.
- [ ] Normalize tag values to a finite set.
- [ ] Do not put private identifiers or free-form text into tags.
- [ ] Use Timer.Sample if the outcome is only known after the operation finishes.
- [ ] Test tag combinations and actual meter counts.
- [ ] Verify output on the backend if time series cost needs control.

MeterProvider separates shared meter configuration from tags known only at runtime. The builder holds the name, description, unit, and fixed tags; the provider accepts dynamic tags and returns the corresponding meter in the registry. Create the provider once, reuse it in the instrumentation component, and constrain the dynamic tag value set to reduce boilerplate while keeping cardinality within bounds.

## References

- [Meter Provider — Micrometer Reference](https://docs.micrometer.io/micrometer/reference/concepts/meter-provider.html)
- [Meter.MeterProvider API — Micrometer Core](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/Meter.MeterProvider.html)
