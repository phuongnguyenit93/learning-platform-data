# Using Filters, Predicates, or Handlers with Micrometer

> **Chapter:** Custom Observability
>
> **Module:** SPRING_AI_EVALUATION_OBSERVABILITY — evaluate Spring AI application quality using datasets, relevance criteria, fact checking, and testing RAG or tool-calling flows. Also measure metrics, traces, cost, and latency to identify causes of quality degradation across prompt, model, and pipeline versions.
>
> **Technical context:** Java 21, Spring Boot 4.2.x, and Spring AI 2.1.x. Examples use the Micrometer Observation API; verify extension points and dependency versions against your application's actual BOM.

## 1. Why Do We Need Filters, Predicates, and Handlers?

A Spring AI application can emit multiple Observations for a single request:
- a business task wrapping the whole workflow;
- retrieval, prompt preparation, and answer validation;
- ChatClient/ChatModel, EmbeddingModel, and VectorStore;
- tool execution and retry attempts.

Once instrumentation is running, development teams typically need to address three distinct needs:

1. **Should this observation be recorded at all?** For example, skipping internal debug observations or overly noisy operations.
2. **What metadata needs to be added or standardized?** For example, adding an outcome after the workflow completes or normalizing a shared key.
3. **What should happen when the observation starts, errors, or stops?** For example, recording a business counter or integrating with an internal system.

Micrometer Observation provides three corresponding extension points:

| Extension point | Core question | Role |
|---|---|---|
| ObservationPredicate | Should this observation be recorded? | Accept or drop an observation before instrumentation runs |
| ObservationFilter | How should the context be enriched or transformed? | Standardize metadata during the lifecycle |
| ObservationHandler | How should we react to lifecycle events? | Record, create meters/spans, or run custom observation logic |

These three components are not interchangeable. Using the wrong extension point can drop metrics, produce wrong tags, increase latency, or inadvertently discard both traces and meters.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish Predicate, Filter, and Handler.
2. Choose the right extension point for an observability requirement.
3. Register them with the Spring Boot-managed ObservationRegistry.
4. Filter observations by name and context in a controlled way.
5. Enrich metadata with ObservationFilter at the right stage.
6. Record the final outcome without mislabeling at request start.
7. Write an ObservationHandler scoped strictly to its target context type.
8. Avoid duplicate metrics/traces and blocking handlers.
9. Distinguish predicate filtering from trace sampling.
10. Test each extension point and lifecycle interaction.
11. Apply them to business tasks, RAG, tool calling, and evaluation.
12. Design security, cardinality, and operational policies for telemetry.

## 2. Where the Three Extension Points Fit in the Observation Lifecycle

Micrometer Observation follows a typical lifecycle:

~~~text
Application creates Observation
        |
        v
ObservationPredicate
  | false -> NOOP observation
  | true
  v
ObservationConvention / Context
        |
        v
start()
  ├── ObservationHandler.onStart()
  └── open scope
        |
        v
business operation executes
  ├── ObservationHandler.onEvent()
  ├── ObservationHandler.onError() if an exception occurs
  └── scope open/close callbacks
        |
        v
stop()
  ├── ObservationFilter.map(context)
  └── ObservationHandler.onStop()
        |
        v
meters / spans / custom counters
~~~

This is a conceptual lifecycle model. Exact callback timing and when the exporter reads the context depend on your Micrometer version and registered handlers.

Key points to remember:
- Predicate decides whether an observation is created/recorded.
- Filter transforms the context as the observation completes.
- Handler receives lifecycle callbacks and performs the observation work.
- Convention is responsible for names and key-values by context type; that topic was covered in the convention registration lesson.

## 3. ObservationPredicate: Deciding Whether to Record an Observation

ObservationPredicate receives the observation name and context, then returns a boolean.

- true: allows the observation to proceed through its normal lifecycle.
- false: turns the observation into a NOOP; handlers do not record that operation.

For example, an application can exclude a group of internal debug observations:

~~~java
registry.observationConfig().observationPredicate(
        (name, context) -> !name.startsWith("app.ai.internal.debug."));
~~~

The predicate does not cancel the business operation. Code inside observe(...) still runs; only the observation instrumentation is skipped.

### When Is a Predicate Appropriate?

- Dropping debug/test observations that should not emit telemetry.
- Dropping high-volume internal operations with no operational value.
- Blocking a group of observations under an agreed instrumentation policy.
- Toggling a group of custom observations in a specific environment.

### When Is a Predicate Not Appropriate?

- Adding tags: use a Filter or Convention.
- Counting outcomes: use a Handler or dedicated metric.
- Reducing trace volume: use a tracing sampler.
- Blocking users or preventing tool execution: use authorization/business policies.
- Masking sensitive data: never put sensitive data into the context in the first place; a predicate is not a redaction mechanism.

A predicate can suppress both meters and spans for that observation. Therefore, do not drop an important observation just to reduce dashboard noise.

## 4. Designing Predicates by Name and Context

A predicate takes two inputs:
- name: the resolved observation name;
- context: the data attached to the operation.

Prefer stable names and structured context types.

Examples:
- Skip app.ai.internal.debug.*;
- Keep app.ai.business.task.
- Keep spring.ai.* or the framework convention names in use.
- Do not make decisions by parsing raw prompts or exception messages.

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationPredicate;

public final class AiObservationPredicate implements ObservationPredicate {

    @Override
    public boolean test(String name, Observation.Context context) {
        if (name == null) {
            return false;
        }

        if (name.startsWith("app.ai.internal.debug.")) {
            return false;
        }

        return true;
    }
}
~~~

The example above drops only the debug namespace. A production policy should define explicit allow/deny rules aligned with your actual taxonomy, backed by tests verifying that important business observations and Spring AI component observations remain enabled.

### Do Not Rely on Accidental Registration Order

If multiple predicates exist, determine how they combine in your API/version. Centralize policy in one place or write tests for overlapping cases. Do not let multiple independent beans silently drop an observation.

## 5. A Predicate Is Not a Tracing Sampler

This is an important distinction:

| Mechanism | Scope | Effect |
|---|---|---|
| ObservationPredicate | Observation | Whether the observation is created/recorded |
| Tracing sampler | Span/trace | Which traces/spans are sampled and exported |
| Meter filter | Meter registration | Which meters are registered or configured |
| Logging level/filter | Log event | Which logs are written |

If a Predicate returns false, neither the meter handler nor the tracing handler receives the normal lifecycle. If a tracing sampler drops a trace, metrics from the meter handler can still be recorded.

For example, if you want metrics for every request but only export 10% of traces, configure tracing sampling on the tracing bridge. Do not use an ObservationPredicate as a substitute for a sampler, because doing so can drop metrics as well.

## 6. ObservationFilter: Enriching or Normalizing Context

ObservationFilter receives an Observation.Context, can add to or transform it, and returns the context.

A filter is suited for cross-cutting metadata changes:
- adding a configured environment classification;
- normalizing a common key;
- adding an outcome known at completion time;
- applying a shared metadata rule to a context type.

Example filter that adds the outcome when a business task completes:

~~~java
import io.micrometer.common.KeyValue;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationFilter;

public final class BusinessOutcomeObservationFilter
        implements ObservationFilter {

    @Override
    public Observation.Context map(Observation.Context context) {
        if (context instanceof BusinessTaskContext task) {
            context.addLowCardinalityKeyValue(
                    KeyValue.of("outcome", task.outcome().tagValue()));
        }
        return context;
    }
}
~~~

In this example, BusinessTaskContext is a domain context whose outcome field is updated before the observation stops. The outcome key must use a closed vocabulary such as success, rejected, abstained, error, timeout.

### Why Add Outcome via a Filter?

When a business task starts, you cannot yet know whether it will succeed, time out, or be rejected by policy. Attaching outcome=success at start time can leave metrics and spans mislabeled.

A filter runs as the Observation completes, so it can read the terminal outcome updated prior to stop and attach the tag for handlers executing at completion. Verify the exact callback order on your application's Micrometer version with an integration test.

Do not add the same key in the factory, convention, and filter. Assign a single owner for the outcome key.

## 7. ObservationFilter Is Not a Security Filter

A filter can transform context, but it must never be treated as the sole safeguard for sensitive data.

Do not put the following into an Observation in the first place:
- raw prompts or conversation history;
- emails, phone numbers, account IDs;
- API keys, access tokens, cookies;
- raw tool arguments;
- full document contents;
- payment details or personal information.

If a handler or exporter already received sensitive data before the filter runs, removing the key in a filter may be too late.

A safe design follows these rules:
1. Put only necessary metadata into context.
2. Use enums and policy-governed opaque references.
3. Choose high-cardinality attributes with retention and access controls.
4. Inspect actual payloads in staging.
5. Never rely on a filter to scrub raw content.

## 8. When to Use Convention vs. When to Use Filter

These two extension points are easy to confuse.

| Need | Suitable extension |
|---|---|
| Set observation name by context type | ObservationConvention |
| Choose contextual name | ObservationConvention |
| Standardize low/high-cardinality keys for an observation type | ObservationConvention |
| Add outcome after the business operation finishes | ObservationFilter |
| Add shared metadata across multiple observation types | ObservationFilter |
| Turn context into meters/spans | ObservationHandler |
| Drop observations by policy | ObservationPredicate |

A Convention expresses the taxonomy of an operation type. A Filter performs additive or cross-cutting context transformations. If a key is a core part of a context type's schema, prefer Convention; if a key is only known at completion or applies broadly across types, consider Filter.

## 9. ObservationHandler: Reacting to Lifecycle Callbacks

ObservationHandler receives callbacks as an observation transitions through states.

| Callback | Timing / purpose |
|---|---|
| supportsContext | Determines whether the handler processes this context |
| onStart | Observation starts |
| onError | Operation records an exception |
| onEvent | Observation emits an event |
| onScopeOpened | Context is opened in an execution scope |
| onScopeClosed | Scope is closed |
| onScopeReset | Scope is reset |
| onStop | Observation completes |

Handlers are how integrations turn Observations into meters or spans. Spring Boot/Micrometer may already register default handlers. When adding a custom handler, preserve the existing active handlers.

### When to Write a Custom Handler

- Recording a business completion counter with a custom vocabulary.
- Forwarding a lifecycle event to an internal in-memory queue.
- Integrating with a telemetry system that has no ready-made exporter.
- Testing callbacks and metadata.
- Adding domain-specific observation logic not provided by default meter/tracing handlers.

Do not write a custom handler just to recreate timers or spans that already exist. Doing so can double-count or clutter the trace tree.

## 10. Handlers Must Scope Strictly to Their Context Type

Handlers are usually registered at the registry level and can encounter many Observation.Context types. Therefore, supportsContext must check for the context type the handler understands.

Example:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;

public final class BusinessTaskLifecycleHandler
        implements ObservationHandler<Observation.Context> {

    @Override
    public boolean supportsContext(Observation.Context context) {
        return context instanceof BusinessTaskContext;
    }

    @Override
    public void onStart(Observation.Context context) {
        BusinessTaskContext task = (BusinessTaskContext) context;
        // Record low-cardinality start information.
    }

    @Override
    public void onStop(Observation.Context context) {
        BusinessTaskContext task = (BusinessTaskContext) context;
        // Handle completion after the task finishes.
    }
}
~~~

Using generic Observation.Context with an instanceof check prevents the handler from being invoked on Spring MVC, database, or other Spring AI component contexts.

Never write supportsContext returning true unconditionally and then cast inside callbacks. If a handler does not understand a context, it must return false.

## 11. Example Custom Context with a Terminal Outcome

A context can carry the data needed by handlers and filters:

~~~java
package com.example.ai.observability;

import io.micrometer.observation.Observation;
import java.util.Objects;

public final class BusinessTaskContext extends Observation.Context {

    public enum Workflow {
        SUPPORT_ANSWER,
        ORDER_LOOKUP,
        POLICY_SUMMARY
    }

    public enum Outcome {
        UNKNOWN,
        SUCCESS,
        ABSTAINED,
        REJECTED,
        NOT_FOUND,
        ERROR,
        TIMEOUT;

        public String tagValue() {
            return name().toLowerCase(java.util.Locale.ROOT);
        }
    }

    private final Workflow workflow;
    private Outcome outcome = Outcome.UNKNOWN;

    public BusinessTaskContext(Workflow workflow) {
        this.workflow = Objects.requireNonNull(workflow, "workflow");
    }

    public Workflow workflow() {
        return workflow;
    }

    public Outcome outcome() {
        return outcome;
    }

    public void markOutcome(Outcome outcome) {
        if (this.outcome != Outcome.UNKNOWN) {
            throw new IllegalStateException("Outcome was already assigned");
        }
        this.outcome = Objects.requireNonNull(outcome, "outcome");
    }
}
~~~

Outcome should be assigned only once, at the point where the workflow knows the terminal result. If retries occur inside the task, the retry outcome belongs to the individual attempt's metadata; do not overwrite the business task's terminal outcome repeatedly.

Do not use arbitrary outcome strings taken from user input or exception messages. Enums keep metric series bounded.

## 12. Combining Filter and Handler for Business Completion

Example filter adding the outcome to context before handlers finish the observation:

~~~java
registry.observationConfig().observationFilter(context -> {
    if (context instanceof BusinessTaskContext task) {
        context.addLowCardinalityKeyValue(
                KeyValue.of("outcome", task.outcome().tagValue()));
    }
    return context;
});
~~~

A handler can count completed business tasks:

~~~java
package com.example.ai.observability;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;

public final class BusinessTaskCompletionHandler
        implements ObservationHandler<Observation.Context> {

    private final MeterRegistry meterRegistry;

    public BusinessTaskCompletionHandler(MeterRegistry meterRegistry) {
        this.meterRegistry = meterRegistry;
    }

    @Override
    public boolean supportsContext(Observation.Context context) {
        return context instanceof BusinessTaskContext;
    }

    @Override
    public void onError(Observation.Context context) {
        BusinessTaskContext task = (BusinessTaskContext) context;
        if (task.outcome() == BusinessTaskContext.Outcome.UNKNOWN) {
            task.markOutcome(BusinessTaskContext.Outcome.ERROR);
        }
    }

    @Override
    public void onStop(Observation.Context context) {
        BusinessTaskContext task = (BusinessTaskContext) context;

        Counter.builder("app.ai.business.task.completed")
                .description("Completed AI business tasks by workflow and outcome")
                .tag("workflow", task.workflow().name().toLowerCase(
                        java.util.Locale.ROOT))
                .tag("outcome", task.outcome().tagValue())
                .register(meterRegistry)
                .increment();
    }
}
~~~

The handler above only increments a counter in MeterRegistry. Do not make HTTP calls or synchronous database writes inside callbacks. Metric names and tag values must stay within the agreed schema.

Spring Boot may already export duration/count for Observations via the default meter handler. A custom completion counter is a domain-specific metric; confirm your dashboards do not count the same concept twice.

## 13. Setting Outcome at the Right Time in the Application Service

The workflow must update the outcome before the Observation stops:

~~~java
package com.example.ai.observability;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import java.util.function.Supplier;

public final class SupportTaskRunner {

    private final ObservationRegistry registry;

    public SupportTaskRunner(ObservationRegistry registry) {
        this.registry = registry;
    }

    public <T> T run(Supplier<T> work) {
        BusinessTaskContext context = new BusinessTaskContext(
                BusinessTaskContext.Workflow.SUPPORT_ANSWER);

        Observation observation = Observation.createNotStarted(
                "app.ai.business.task",
                () -> context,
                registry);

        return observation.observe(() -> {
            try {
                T result = work.get();
                context.markOutcome(BusinessTaskContext.Outcome.SUCCESS);
                return result;
            } catch (PolicyRejectedException ex) {
                context.markOutcome(BusinessTaskContext.Outcome.REJECTED);
                throw ex;
            } catch (RuntimeException ex) {
                context.markOutcome(BusinessTaskContext.Outcome.ERROR);
                throw ex;
            }
        });
    }
}
~~~

This example uses PolicyRejectedException as an application-specific business exception. If rejection is a normal result returned as a value, assign REJECTED before returning instead of throwing an exception.

For deadline timeouts, assign TIMEOUT where the timeout is detected. If an exception is thrown before application code can classify it, onError can use ERROR as a fallback.

Do not catch Throwable and swallow errors just so the observation stops; observe(...) already manages lifecycle completion and exception propagation.

## 14. Registering Predicate, Filter, and Handler in Spring Boot

Spring Boot provides a container-managed ObservationRegistry. You can register extension points via ObservationRegistryCustomizer.

~~~java
package com.example.ai.observability;

import io.micrometer.common.KeyValue;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.boot.actuate.autoconfigure.observation.ObservationRegistryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import io.micrometer.core.instrument.MeterRegistry;

@Configuration
public class AiObservationConfiguration {

    @Bean
    ObservationRegistryCustomizer<ObservationRegistry> aiObservationCustomizer(
            MeterRegistry meterRegistry) {

        return registry -> {
            var config = registry.observationConfig();

            config.observationPredicate((name, context) ->
                    !name.startsWith("app.ai.internal.debug."));

            config.observationFilter(context -> {
                if (context instanceof BusinessTaskContext task) {
                    context.addLowCardinalityKeyValue(
                            KeyValue.of("outcome", task.outcome().tagValue()));
                }
                return context;
            });

            config.observationHandler(
                    new BusinessTaskCompletionHandler(meterRegistry));
        };
    }
}
~~~

This is an illustrative registration path. Check the ObservationRegistryCustomizer package/API in your application's Spring Boot BOM. Never create a separate ObservationRegistry per request or replace the auto-configured registry, as that can drop default tracing and meter handlers.

If multiple customizers already exist, review them together to catch:
- overlapping predicates;
- filters adding duplicate keys;
- handlers accepting unintended contexts;
- duplicate handler registrations;
- changes to metric series semantics.

## 15. Ordering and Interaction Between Filters and Handlers

Filters typically run when the Observation stops so handlers can read the enriched context. Therefore:
- the outcome must be assigned before stop;
- filters should perform only fast, deterministic transformations;
- handler onStop reads the context after filters per your Micrometer version's lifecycle;
- integration tests must verify that the low-cardinality key is visible to the meter handler.

Do not rely on the ordering of multiple filters if they mutate the same key. Assign one owner per metadata key or consolidate related logic into a single clear filter.

Do not re-add a key already provided by a convention. If both a convention and a filter own outcome, metrics may emit duplicate values or show implementation-dependent behavior.

## 16. Handlers Are Not the Place for Heavy Work

Lifecycle callbacks generally execute on the operation's critical path. If a handler does slow work, it can slow down the request itself.

Avoid:
- making HTTP calls to a telemetry server inside onStop;
- synchronous database writes;
- calling an LLM to classify exceptions;
- serializing the entire context;
- reading files or querying repositories;
- performing retries or network backoff inside callbacks.

Prefer:
- using MeterRegistry to update in-memory counters and timers;
- using the configured tracing bridge/exporter;
- if custom processing is needed, pushing a small event onto a bounded, non-blocking queue;
- defining a policy for when the queue is full;
- avoiding holding large request or document objects in events.

Do not create an unbounded executor just to offload heavy work from a handler. Any queue must have bounded capacity, a backpressure/drop policy, and its own metrics.

## 17. When to Use ObservationHandler vs. ObservationFilter

| Need | Filter | Handler |
|---|---|---|
| Normalize context | Appropriate | Not primary purpose |
| Add terminal outcome tag before stop | Appropriate | Can read/record event |
| Record completion counter | No | Appropriate |
| Create spans/timers | No | Usually handled by default handlers |
| Send business completion event to queue | No | Appropriate |
| Remove already-recorded sensitive data | Should not rely on it | Should not rely on it |
| Perform authorization | No | No |
| Change observation name by context type | Convention | No |

A handy rule of thumb:
- Predicate: keep or drop the observation?
- Convention: how is the operation named and tagged initially?
- Filter: how should context be enriched/normalized upon completion?
- Handler: as the lifecycle runs, what should be recorded or exported?

## 18. Do Not Let Custom Handlers Duplicate Built-In Instrumentation

Spring Boot/Micrometer may automatically register:
- a meter observation handler;
- a tracing observation handler;
- logging/correlation integration depending on configuration.

A custom handler should not recreate spans or timers for operations that already have built-in instrumentation.

For example, when Spring AI already instruments ChatModel calls:
- keep the ChatModel observation;
- create a business parent wrapping the whole request;
- add a filter for business outcome if needed;
- add a handler for a domain-specific completion counter;
- do not create another custom ChatModel span on the same boundary just to measure duration.

When testing the registry, do not strip out default handlers just to simplify tests and then assume production behaves identically.

## 19. Applying Predicates to Spring AI RAG and Tool Calling

A Predicate should drop only truly unnecessary observations, such as custom debug spans emitted in dev environments. Do not drop all tool or model observations simply because they have high volume; those are often the most critical signals for explaining latency and cost.

Example policy:

| Observation group | Predicate policy |
|---|---|
| app.ai.business.task | Keep |
| app.ai.rag.retrieve | Keep |
| spring.ai.chat.* | Keep per actual version naming |
| app.ai.internal.debug.* | Drop |
| synthetic probes outside production SLO | Can drop if policy explicitly documents it |

Spring AI observation names can vary across versions and integrations. Inspect the actual registry/traces before writing name-based predicates.

Do not use predicates to drop difficult evaluation cases or failed requests. Doing so introduces measurement bias and makes metrics look artificially better.

## 20. Filters and Handlers for Evaluation Pipelines

Offline evaluation often requires metadata such as:
- suite;
- dataset revision;
- evaluator role;
- outcome;
- severity;
- run reference.

Use low-cardinality tags for suite/metric/outcome if the value set is bounded. Dataset/run/case references generally fit better in a report store or trace attributes with retention policies.

A filter can attach evaluation.outcome to the context when a case finishes. A handler can increment counters by suite, metric, and outcome. Never add raw questions, expected answers, or model responses to metrics or traces.

If the judge fails, distinguish evaluation_error from case_fail. A scoring failure does not mean the model's answer was wrong.

## 21. Testing Predicates

A Predicate can be tested using a registry and a handler counting onStart invocations.

~~~java
package com.example.ai.observability;

import static org.junit.jupiter.api.Assertions.assertEquals;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;
import io.micrometer.observation.ObservationRegistry;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class AiObservationPredicateTest {

    @Test
    void skipsOnlyInternalDebugObservations() {
        ObservationRegistry registry = ObservationRegistry.create();
        AtomicInteger starts = new AtomicInteger();

        registry.observationConfig().observationPredicate(
                (name, context) ->
                        !name.startsWith("app.ai.internal.debug."));

        registry.observationConfig().observationHandler(
                new ObservationHandler<Observation.Context>() {
                    @Override
                    public boolean supportsContext(Observation.Context context) {
                        return true;
                    }

                    @Override
                    public void onStart(Observation.Context context) {
                        starts.incrementAndGet();
                    }
                });

        Observation.createNotStarted(
                "app.ai.internal.debug.probe", registry)
                .observe(() -> "debug");

        Observation.createNotStarted(
                "app.ai.business.task", registry)
                .observe(() -> "business");

        assertEquals(1, starts.get());
    }
}
~~~

This test proves that the Predicate skips lifecycle instrumentation for the debug observation while still recording the business observation. The business supplier runs in both cases.

## 22. Testing Filters and Handlers

Filter tests should confirm that the expected key is added to context upon observation completion. Handler tests should verify that callbacks run only for supported contexts.

~~~java
package com.example.ai.observability;

import static org.junit.jupiter.api.Assertions.*;

import io.micrometer.common.KeyValue;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;
import io.micrometer.observation.ObservationRegistry;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class AiObservationFilterHandlerTest {

    @Test
    void filterAddsTerminalOutcomeBeforeStopHandlerReadsContext() {
        ObservationRegistry registry = ObservationRegistry.create();
        BusinessTaskContext task = new BusinessTaskContext(
                BusinessTaskContext.Workflow.SUPPORT_ANSWER);

        registry.observationConfig().observationFilter(context -> {
            if (context instanceof BusinessTaskContext businessTask) {
                context.addLowCardinalityKeyValue(
                        KeyValue.of("outcome",
                                businessTask.outcome().tagValue()));
            }
            return context;
        });

        List<KeyValue> stoppedValues = new ArrayList<>();
        registry.observationConfig().observationHandler(
                new ObservationHandler<Observation.Context>() {
                    @Override
                    public boolean supportsContext(Observation.Context context) {
                        return context instanceof BusinessTaskContext;
                    }

                    @Override
                    public void onStop(Observation.Context context) {
                        context.getLowCardinalityKeyValues()
                                .forEach(stoppedValues::add);
                    }
                });

        Observation.createNotStarted(
                "app.ai.business.task",
                () -> task,
                registry)
                .observe(() -> {
                    task.markOutcome(BusinessTaskContext.Outcome.SUCCESS);
                    return "done";
                });

        assertTrue(stoppedValues.contains(KeyValue.of("outcome", "success")));
    }

    @Test
    void handlerIgnoresUnrelatedObservationContexts() {
        ObservationHandler<Observation.Context> handler =
                new ObservationHandler<>() {
                    @Override
                    public boolean supportsContext(Observation.Context context) {
                        return context instanceof BusinessTaskContext;
                    }
                };

        assertFalse(handler.supportsContext(new Observation.Context()));
        assertTrue(handler.supportsContext(
                new BusinessTaskContext(
                        BusinessTaskContext.Workflow.ORDER_LOOKUP)));
    }
}
~~~

These are unit tests for extension points. With your actual Micrometer version, verify callback order and filter semantics using integration tests running against your project's BOM. Do not rely solely on standalone registry tests to conclude that production exporters receive the attributes.

## 23. Common Operational Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using Predicate instead of tracing sampler | Drops both metrics and traces | Configure sampling at the tracing bridge |
| Predicate drops business task | Loses overall workflow visibility | Allowlist business observations |
| Filter performs network I/O | Increases latency | Filter maps context in memory only |
| Handler writes DB synchronously | Blocks requests | Bounded queue or proper exporter |
| Handler supportsContext always returns true | Unsafe cast on wrong contexts | Check context type explicitly |
| Filter adds duplicate keys | Inconsistent tags | One owner per key |
| Outcome set after stop | Metrics get unknown/wrong outcome | Set outcome inside supplier before completion |
| Setting success at start | Wrong on timeout/rejection | Add outcome in Filter on stop |
| Using exception message as tag | High cardinality and data leaks | Error category enum |
| Removing default handlers | Missing meters/spans | Add custom handler, keep auto-config |
| Handler recreates timers/spans | Double-counting | Keep default handlers |
| Using Predicate to skip failed cases | Measurement bias | Filter only by instrumentation policy |
| Treating Filter as redaction layer | Data may leak before filter runs | Never put raw data into context |
| Not testing callback order | Missing outcome tag | Integration tests matching BOM |

## 24. Hands-On Exercise: Policy for Business Task Observations

Create a policy for the `support_answer` workflow:

1. Keep business task, RAG retrieval, model, and tool observations.
2. Drop the `app.ai.internal.debug.*` namespace.
3. When the task stops, a Filter adds `outcome` to low-cardinality values.
4. A Handler increments the `app.ai.business.task.completed` counter by `workflow`/`outcome`.
5. The Handler performs no synchronous network or database calls.
6. Raw prompts and tool arguments never appear in the context.
7. Exceptions are classified as `error`/`timeout`.
8. `rejected` and `abstained` are distinct business outcomes.
9. Unit tests verify Predicate, Filter, and Handler.
10. Integration tests verify the meter handler receives `outcome` after the filter runs.

### Expected Trace/Meter Output

~~~text
Observation: app.ai.business.task
  workflow=support_answer
  outcome=success
  duration=1.8s

Counter: app.ai.business.task.completed
  workflow=support_answer
  outcome=success
  value=1
~~~

If the Predicate drops an observation, the supplier still executes, but the completion counter from that observation's handler will not be incremented. That is why observation-dropping policies must be considered carefully.

## 25. Production Readiness Checklist for Extension Points

- [ ] Predicate drops observations only for clear, documented reasons.
- [ ] Important business task and Spring AI component observations are kept.
- [ ] Predicate is never used as a substitute for a tracing sampler.
- [ ] Filter performs only fast, deterministic context transformations.
- [ ] Terminal outcome is assigned before the Observation stops.
- [ ] Filter is not relied upon as a sensitive-data redaction layer.
- [ ] Handler has a narrow, safe supportsContext check.
- [ ] Handler performs no synchronous network or database I/O.
- [ ] Default meter and tracing handlers are preserved.
- [ ] Custom handlers do not create duplicate timers or spans.
- [ ] Key-values have controlled cardinality.
- [ ] Exception messages and raw user data do not become tags.
- [ ] Registration goes through the Spring Boot-managed registry.
- [ ] No duplicate predicate/filter/handler registrations exist.
- [ ] Unit tests check predicate accept/reject behavior.
- [ ] Unit tests check filter output and handler callbacks.
- [ ] Integration tests verify callback order against the BOM.
- [ ] Dashboards separate business outcomes from execution errors.
- [ ] Sampling and retention policies are documented.
- [ ] Extension point policy changes have an assigned owner.

## References

1. [Micrometer Observation](https://docs.micrometer.io/micrometer/reference/observation.html): Observation lifecycle, registry, and extension points.
2. [Micrometer Observation API](https://docs.micrometer.io/micrometer/reference/observation/instrumenting.html): instrumenting operations and configuring Observations.
3. [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): ObservationRegistry, customizers, metrics, and tracing.
4. [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): observations for ChatClient, models, vector stores, and tools.
5. [Micrometer Context Propagation](https://docs.micrometer.io/context-propagation/reference/): propagating context across threads and reactive executions.
6. [OpenTelemetry — Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/): span lifecycle and sampling context.
7. [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): protecting sensitive data in telemetry and logging.

> **Key Takeaway:** Predicate decides whether an observation is recorded; Filter normalizes context; Handler reacts to the lifecycle. Use selective Predicates, lightweight deterministic Filters, and non-blocking Handlers while keeping default handlers intact so Spring AI metrics and traces continue working smoothly.
