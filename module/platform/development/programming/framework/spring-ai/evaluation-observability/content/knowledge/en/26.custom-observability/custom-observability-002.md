# Registering Conventions to Enrich Observations with Proper Attributes

> **Chapter:** Custom Observability
>
> **Module:** SPRING_AI_EVALUATION_OBSERVABILITY — evaluate Spring AI application quality using datasets, relevance criteria, fact checking, and testing RAG or tool-calling flows. Also measure metrics, traces, cost, and latency to identify causes of quality degradation across prompt, model, and pipeline versions.
>
> **Technical context:** Java 21, Spring Boot 4.2.x, and Spring AI 2.1.x. Examples use the Micrometer Observation API. Verify extension point APIs and dependency versions against your application's actual BOM before integrating.

## 1. Why Do We Need ObservationConvention?

A business Observation tells you that a business task is taking place. However, for metrics and traces to be useful, each observation needs a consistent set of attributes.

For example, Spring AI workflows may need attributes such as:

- which workflow is running;
- which operation is being performed;
- whether the scenario is RAG, tool calling, or no-context;
- whether the model is acting as generator, judge, or embedding;
- whether the final outcome is success, abstained, rejected, or error;
- which prompt revision was used;
- which evaluation run produced the trace.

If each service adds tags in its own way, the system quickly ends up with inconsistent key names and values: flow, workflow_name, task_type, scenario_type, modelRole, model_role... Dashboards become hard to aggregate and queries have to know every variant.

**ObservationConvention** is Micrometer Observation's extension point for standardizing the name and attributes of an Observation type based on its context. Conventions separate metadata policy from business code.

Instead of deciding tags everywhere in business logic, the application service provides a strongly typed context; the convention reads that context and returns low-cardinality and high-cardinality key-values according to shared rules.

### Learning Outcomes

After this lesson, you will be able to:

1. Explain the role of ObservationConvention in Micrometer.
2. Design a custom Observation.Context for a business task.
3. Write a convention to standardize observation names and contextual names.
4. Populate low-cardinality and high-cardinality key-values for their intended purpose.
5. Register a convention with ObservationRegistry or attach it directly to an observation.
6. Restrict a convention so it applies only to the intended context type.
7. Combine conventions with Spring Boot ObservationRegistryCustomizer.
8. Understand the boundary between business conventions and Spring AI built-in conventions.
9. Test key-values, lifecycle behavior, and convention selection.
10. Avoid duplicate keys, high-cardinality metrics, and sensitive data leaks.

## 2. What Does ObservationConvention Do in the Lifecycle?

Micrometer Observation splits instrumentation into two parts:

- **Context:** data about the operation being observed.
- **Convention:** rules that translate the context into names and key-values.

A convention typically provides:

| Method | Purpose |
|---|---|
| supportsContext(...) | Determines whether this convention applies to the context |
| getName() | Stable observation name |
| getContextualName(context) | Human-readable name for spans/operations if supported by the handler |
| getLowCardinalityKeyValues(context) | Tags with a finite set of values used for metrics |
| getHighCardinalityKeyValues(context) | Attributes with variable values, primarily used for traces |

A convention does not execute business logic, call models, query databases, or export telemetry directly. It only supplies metadata when the Observation lifecycle is created and processed by the registry and handlers.

### Flow of Execution

~~~text
Business application service
        |
        | creates BusinessTaskContext
        v
Observation factory / ObservationRegistry
        |
        | selects matching convention
        v
ObservationConvention
        |
        | name + contextual name + key-values
        v
Observation lifecycle
        |
        +--------------------+
        |                    |
        v                    v
Meter handler          Tracing handler
        |                    |
        v                    v
Timer/counter           Span/trace
~~~

The convention is selected based on the context and registration mechanism. A convention should only accept contexts it clearly understands.

## 3. Distinguishing Context, Convention, and Handler

These three components have distinct responsibilities:

| Component | Question it answers |
|---|---|
| Context | What data does this operation carry? |
| Convention | Which data should become names and attributes? |
| Handler | When the observation starts/errors/stops, what should be recorded or exported? |

For example, a business task context holds:
- workflow = support_answer;
- scenario = rag;
- model role = generator;
- prompt revision = support-v12.

The convention decides:
- observation name = app.ai.business.task;
- contextual name = support-answer;
- low-cardinality keys = workflow, scenario, model_role;
- high-cardinality keys = prompt revision or an opaque execution reference if policy permits.

The handler decides what timer, span, or telemetry output that information turns into.

Do not place business logic in a convention or export logic in a context.

## 4. Choosing a Dedicated Context Type for Business Observations

A convention can work with a specialized context type. This prevents the convention from accidentally applying to every Observation in the application.

For example, define a context for a business task:

~~~java
package com.example.ai.observability;

import io.micrometer.observation.Observation;

public final class BusinessTaskContext extends Observation.Context {

    public enum Workflow {
        SUPPORT_ANSWER,
        ORDER_LOOKUP,
        POLICY_SUMMARY
    }

    public enum Scenario {
        RAG,
        TOOL,
        RAG_TOOL,
        NO_CONTEXT
    }

    public enum ModelRole {
        GENERATOR,
        JUDGE,
        EMBEDDING
    }

    private final Workflow workflow;
    private final Scenario scenario;
    private final ModelRole modelRole;
    private final String promptRevision;
    private final String executionReference;

    public BusinessTaskContext(
            Workflow workflow,
            Scenario scenario,
            ModelRole modelRole,
            String promptRevision,
            String executionReference) {
        this.workflow = require(workflow, "workflow");
        this.scenario = require(scenario, "scenario");
        this.modelRole = require(modelRole, "modelRole");
        this.promptRevision = requireText(promptRevision, "promptRevision");
        this.executionReference =
                requireText(executionReference, "executionReference");
    }

    public Workflow workflow() {
        return workflow;
    }

    public Scenario scenario() {
        return scenario;
    }

    public ModelRole modelRole() {
        return modelRole;
    }

    public String promptRevision() {
        return promptRevision;
    }

    public String executionReference() {
        return executionReference;
    }

    private static <T> T require(T value, String field) {
        if (value == null) {
            throw new IllegalArgumentException(field + " is required");
        }
        return value;
    }

    private static String requireText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(field + " is required");
        }
        return value;
    }
}
~~~

Using enums for attributes intended as metric tags keeps the value set bounded. Prompt revision and run reference can change per run, so this example keeps them separate for the convention to emit as high-cardinality values when permitted.

Do not put raw prompts, user IDs, emails, order references, or document contents into the context just so the convention can export them to telemetry.

## 5. Writing BusinessTaskObservationConvention

A Micrometer convention uses the context to generate metadata. Example:

~~~java
package com.example.ai.observability;

import io.micrometer.common.KeyValue;
import io.micrometer.common.KeyValues;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationConvention;
import java.util.Locale;

public final class BusinessTaskObservationConvention
        implements ObservationConvention<BusinessTaskContext> {

    @Override
    public boolean supportsContext(Observation.Context context) {
        return context instanceof BusinessTaskContext;
    }

    @Override
    public String getName() {
        return "app.ai.business.task";
    }

    @Override
    public String getContextualName(BusinessTaskContext context) {
        return switch (context.workflow()) {
            case SUPPORT_ANSWER -> "support-answer";
            case ORDER_LOOKUP -> "order-lookup";
            case POLICY_SUMMARY -> "policy-summary";
        };
    }

    @Override
    public KeyValues getLowCardinalityKeyValues(
            BusinessTaskContext context) {
        return KeyValues.of(
            KeyValue.of("workflow", context.workflow().name().toLowerCase(Locale.ROOT)),
            KeyValue.of("scenario", context.scenario().name().toLowerCase(Locale.ROOT)),
            KeyValue.of("model_role", context.modelRole().name().toLowerCase(Locale.ROOT))
        );
    }

    @Override
    public KeyValues getHighCardinalityKeyValues(
            BusinessTaskContext context) {
        return KeyValues.of(
            KeyValue.of("prompt.revision", context.promptRevision()),
            KeyValue.of("execution.reference", context.executionReference())
        );
    }
}
~~~

### Why Are the Methods Designed This Way?

- supportsContext only accepts BusinessTaskContext, not arbitrary Observation.Context instances.
- getName returns one stable name for this business operation type.
- getContextualName uses a closed mapping and never concatenates user input into span names.
- getLowCardinalityKeyValues returns only finite enum values.
- getHighCardinalityKeyValues retains revision/reference for trace investigation, not as Prometheus labels.

If the context is not a BusinessTaskContext, the convention must not force a cast or guess attributes.

### Do Not Attach Terminal Outcome to the Convention Starting the Parent Span

When an Observation starts, the final outcome of the workflow usually does not exist yet. Creating the context with a default outcome of success can leave traces and timers mislabeled if the task later times out or gets rejected.

The parent task convention should carry attributes known at start time, such as workflow, scenario, model role, and prompt revision. Record the terminal outcome via a counter/event at the completion point, or use a dedicated short-lived completion record. Exceptions are still captured through the Observation error lifecycle.

Example outcome metric with a closed vocabulary:

~~~text
app.ai.business.task.completed
  workflow=support_answer
  outcome=success|abstained|rejected|not_found|error|timeout
~~~

Do not use raw exception messages as tags. If you need the outcome on a trace, update the context via the lifecycle API supported by your Micrometer version and verify when the handler/exporter reads the value; do not assume the convention will recompute tags after start.

## 6. Low-Cardinality and High-Cardinality: Decide Before Adding Keys

Do not choose cardinality based on field names. Look at how many distinct values can appear and how the backend will use the field.

| Attribute | Recommended classification | Reason |
|---|---|---|
| workflow | Low | Registered set of workflows |
| scenario | Low | RAG/tool/no-context |
| model_role | Low | generator/judge/embedding |
| outcome | Low | Result enum |
| environment | Low | dev/staging/prod |
| prompt revision | High or trace metadata | Can grow with releases |
| model deployment revision | High or trace metadata | Changes across rollouts |
| evaluation run reference | High | Almost every run has a unique value |
| case ID | High, if policy allows | Useful for trace drilldown but may be sensitive |
| raw prompt | Do not export | User content |
| user/account ID | Do not export directly | Sensitive PII/identifier |

High-cardinality does not mean everything is allowed. Trace storage also requires retention limits, access control, and redaction.

### A Useful Principle

- Metrics answer aggregate trends, so tags must have small value sets.
- Traces answer what happened in a specific execution and can carry select variable attributes.
- The business database stores full business data under its own access policy.

Do not turn your metrics backend into a per-request data store.

## 7. Registering a Convention Directly for an Observation

For custom business operations, you can create observations using a convention and a context supplier:

~~~java
package com.example.ai.observability;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import java.util.function.Supplier;

import org.springframework.stereotype.Component;

@Component
public class BusinessTaskObservationFactory {

    private final ObservationRegistry registry;
    private final BusinessTaskObservationConvention convention;

    public BusinessTaskObservationFactory(
            ObservationRegistry registry,
            BusinessTaskObservationConvention convention) {
        this.registry = registry;
        this.convention = convention;
    }

    public <T> T observe(
            BusinessTaskContext context,
            Supplier<T> work) {

        Observation observation = Observation.createNotStarted(
                convention,
                () -> context,
                registry);

        return observation.observe(work);
    }
}
~~~

This approach makes it explicit which convention applies to an observation: the caller supplies the typed context and the factory passes the convention explicitly.

Do not create a context that diverges from the actual operation. If the outcome is only known after processing completes, record the terminal outcome with a separate counter/event using a closed vocabulary.

Do not create a second Observation just to record the final result and double-count duration.

## 8. Registering a Convention with ObservationRegistry

When you want the registry to select a convention based on context, you can register the convention in ObservationConfig. In Spring Boot, use ObservationRegistryCustomizer to configure the Boot-managed registry.

~~~java
package com.example.ai.observability;

import io.micrometer.observation.ObservationRegistry;
import org.springframework.boot.actuate.autoconfigure.observation.ObservationRegistryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BusinessObservationConfiguration {

    @Bean
    ObservationRegistryCustomizer<ObservationRegistry>
    businessTaskConventionCustomizer(
            BusinessTaskObservationConvention convention) {

        return registry -> registry.observationConfig()
                .observationConvention(convention);
    }
}
~~~

Registry-level registration fits well when multiple call sites share the same context type and convention. The convention must implement `supportsContext` accurately so it does not affect Spring MVC, database, messaging, or other Spring AI component observations.

The customizer API and how the registry selects conventions can differ across Spring Boot/Micrometer versions. If your application's dependency version lacks the method/overload above, check the API in your BOM and use the explicit convention-passing factory from the previous section. Do not create a separate standalone registry just to bypass Spring Boot's configuration.

### Avoid Duplicate Registration

Choose one primary pattern:
- a factory that passes the convention directly; or
- registry-level convention selection for a custom context.

Do not add the same convention multiple times to the registry. Also avoid registering it globally and simultaneously re-supplying it on the same observation without a clear reason.

## 9. Convention Selection and Coexisting Conventions

An application may have multiple conventions:

- a business task convention;
- an evaluation case convention;
- a convention for an internal integration;
- a custom convention for an existing component.

Each convention needs a specific supportsContext check. Avoid a generic convention that always returns true, as it can hijack contexts outside its scope.

Example:

| Convention | Context type |
|---|---|
| BusinessTaskObservationConvention | BusinessTaskContext |
| EvaluationCaseObservationConvention | EvaluationCaseContext |
| InternalProviderObservationConvention | ProviderCallContext |

If two conventions both support the same context, selection depends on the ordering/selection semantics of your registry version. Avoid overlap or define precedence explicitly using supported configuration and integration tests. Do not rely on accidental registration order.

## 10. Standardizing Key Names and Value Vocabularies

A sound metadata schema requires:
- consistent key names;
- a documented vocabulary;
- stable value casing;
- mappings for legacy values;
- an owner for each key;
- revisions when semantics change.

Example schema:

| Key | Type | Allowed values / format | Cardinality |
|---|---|---|---|
| workflow | String | support_answer, order_lookup, policy_summary | Low |
| scenario | String | rag, tool, rag_tool, no_context | Low |
| model_role | String | generator, judge, embedding | Low |
| outcome | String | success, abstained, rejected, not_found, error, timeout | Low |
| prompt.revision | String | revision ID | High |
| evaluation.run.reference | String | opaque reference | High |

Do not reuse the same `model` key to store provider in one place, role in another, and model ID elsewhere. Separate them:
- model.provider;
- model.role;
- model.family;
- model.revision.

Only send necessary fields to telemetry; there is no need to export the entire manifest.

## 11. Avoiding Duplicate Attributes and Conflicting Ownership

When application code, conventions, ObservationFilters, and handlers all add key-values, a key may appear multiple times or get overwritten depending on the API/handler.

Define ownership clearly:

| Metadata | Owner |
|---|---|
| workflow/scenario | BusinessTaskContext + convention |
| prompt/model revision | Context + convention per trace policy |
| trace/span IDs | Tracing handler |
| service.name/environment | Resource/registry configuration |
| exception type | Observation error lifecycle/handler |
| terminal business outcome | Application outcome policy |
| exporter-specific labels | Exporter configuration |

Do not let every layer re-set the same key. If semantics must change, version the schema and update dashboards/alerts together.

### Does ObservationFilter Replace a Convention?

No. A convention defines metadata by context type and observation kind. A filter is suited for applying a shared transformation after an observation is created, such as adding a global key or normalizing context. Use conventions for operation-type taxonomy; use filters for narrowly scoped cross-cutting transformations.

## 12. What Should and Should Not Go into Context?

Context should hold only the data needed to describe the operation, not a copy of the entire request.

Should contain:
- workflow/scenario/role/outcome enums;
- revision IDs needed for traces;
- operation mode;
- retry classification;
- bounded numeric buckets;
- approved opaque correlation references.

Should not contain:
- raw prompts;
- full conversation history;
- document content;
- embedding vectors;
- credentials/secrets;
- full tool arguments;
- user profiles;
- payment/order details.

A small context is easier to test, carries lower risk, and remains more stable as schemas evolve.

## 13. Adding Attributes for RAG Workflows

A RAG business task may need the following attributes:

| Stage | Low-cardinality | Trace metadata |
|---|---|---|
| Retrieval | retriever_type, search_mode | index revision |
| Reranking | reranker_type | reranker revision |
| Context assembly | context_mode, truncation_outcome | context reference |
| Generation | model_role, response_mode | prompt revision |
| Validation | validator_type, validation_outcome | rubric revision |

For example, a convention might add:
- scenario=rag;
- retrieval.mode=hybrid;
- context.outcome=truncated.

retrieval.mode and context.outcome should only be low-cardinality if they come from a finite enum/configuration. If a value comes directly from a user query or filter expression, do not put it in metric tags.

Do not attach document IDs or raw search queries as low-cardinality keys.

## 14. Adding Attributes for Tool Workflows

Tool calling needs to distinguish:
- which tool was selected;
- whether tool execution succeeded;
- whether argument validation passed;
- whether the tool result was used in the answer;
- whether the workflow has side effects or is read-only.

Suggested schema:

| Key | Example | Cardinality |
|---|---|---|
| tool.name | order_status | Low if allowlisted |
| tool.mode | read_only / mutation | Low |
| tool.outcome | success / rejected / error | Low |
| tool.schema.revision | v4 | Trace metadata |
| tool.execution.reference | opaque reference | High |
| tool.argument.validation | valid / invalid | Low |

If you have hundreds of dynamic tool names created by plugins or users, do not assume tool.name is low-cardinality. Check the tool count and policy first.

Do not store raw arguments in attributes. For mutations, record an audit event in your business system per policy and keep only a protected reference in the trace.

## 15. Adding Attributes for Evaluation Observations

Evaluation cases typically need different metadata from serving requests:

- evaluation suite;
- dataset revision;
- metric name;
- evaluator role;
- judge revision;
- rubric revision;
- outcome;
- severity.

Example:

~~~text
app.ai.evaluation.case
  low-cardinality:
    suite=support_regression
    metric=fact_check
    evaluator_role=judge
    outcome=fail
  high-cardinality:
    dataset.revision=support-v6
    evaluation.run.reference=run-opaque-042
    case.reference=case-opaque-013
~~~

Dataset revision may have a relatively small value set that still grows over time. Deciding between low and high cardinality must follow your actual backend and cardinality budget. If dashboards need filtering by revision, consider a bounded release label or a report store rather than attaching every revision permanently to metric series.

## 16. Spring AI Built-In Observations Have Their Own Conventions

A custom business convention does not automatically modify metadata on every observation emitted by Spring AI.

Distinguish two scopes:

1. **Business Observation:** created by the application, describing the overall workflow.
2. **Spring AI component Observation:** created by the framework for ChatClient, ChatModel, EmbeddingModel, VectorStore, tools, or advisors depending on component/version.

If you want to customize metadata for a component observation:
- check the extension point/convention interface provided by your exact Spring AI version;
- use the corresponding component convention type;
- verify supportsContext and confirm the exporter receives the attributes;
- do not replace the default convention with an incompatible generic convention;
- verify whether auto-configuration still applies the expected convention.

Do not assume BusinessTaskObservationConvention can accept ChatModelObservationContext. It is designed for BusinessTaskContext; the two contexts have separate responsibilities.

## 17. Conventions and Spring Boot Configuration

Spring Boot can auto-configure ObservationRegistry, handlers, and tracing bridges when the right dependencies are present. Applications should use the container-managed registry.

A setup may include:
- ObservationRegistryCustomizer;
- convention beans;
- observation handlers;
- observation filters/predicates;
- MeterRegistry and tracing exporters.

A convention is a metadata policy, not an exporter. To send traces to a backend, you need a tracing bridge/exporter. To collect metrics, you need the corresponding meter registry/exporter.

### Configuration to Verify

- Actuator/Observation infrastructure is on the classpath.
- The convention bean is created and registered on the right registry.
- The custom context supplier is actually used.
- The convention supports the expected context type.
- Low/high-cardinality values appear in the expected backend.
- There are no duplicate keys or spans.
- Sampling and retention policies are appropriate.

Do not expose metrics/tracing configuration or actuator endpoints on a public network without authentication and network controls.

## 18. Conventions in Async and Reactive Workflows

A convention only produces metadata from context. It does not solve context propagation on its own.

When a task hops across an executor:
- context must be propagated via Micrometer Context Propagation;
- child observations must be created inside the propagated scope;
- do not use a convention to manually inject a parent span ID.

With CompletableFuture, use an executor configured with ContextPropagatingTaskDecorator or a compatible propagation mechanism.

With Reactor:
- keep observation/tracing context in Reactor Context;
- use reactive instrumentation that supports the subscription lifecycle;
- do not wrap a publisher in a synchronous Observation wrapper expecting the convention to fix the lifecycle.

A convention can attach workflow/scenario attributes to operations once context is restored; it cannot stitch together two traces that already lost their parent context.

## 19. Unit-Testing a Convention in Isolation

Because a convention is a plain Java class, you can test it directly:
- supported context types;
- stable observation name;
- accurate contextual name mapping;
- low-cardinality values contain only enum vocabulary;
- high-cardinality keys match the schema;
- no prompts, PII, or raw IDs;
- null/invalid contexts rejected by the constructor.

### File BusinessTaskObservationConventionTest.java

~~~java
package com.example.ai.observability;

import static org.junit.jupiter.api.Assertions.*;

import io.micrometer.common.KeyValue;
import io.micrometer.common.KeyValues;
import io.micrometer.observation.Observation;
import org.junit.jupiter.api.Test;

class BusinessTaskObservationConventionTest {

    private final BusinessTaskObservationConvention convention =
            new BusinessTaskObservationConvention();

    private BusinessTaskContext context() {
        return new BusinessTaskContext(
                BusinessTaskContext.Workflow.SUPPORT_ANSWER,
                BusinessTaskContext.Scenario.RAG,
                BusinessTaskContext.ModelRole.GENERATOR,
                "prompt-v12",
                "run-ref-042");
    }

    @Test
    void supportsOnlyBusinessTaskContext() {
        assertTrue(convention.supportsContext(context()));
        assertFalse(convention.supportsContext(new Observation.Context()));
    }

    @Test
    void providesStableNameAndContextualName() {
        assertEquals("app.ai.business.task", convention.getName());
        assertEquals("support-answer",
                convention.getContextualName(context()));
    }

    @Test
    void addsOnlyBoundedBusinessDimensionsToLowCardinalityValues() {
        KeyValues expected = KeyValues.of(
            KeyValue.of("workflow", "support_answer"),
            KeyValue.of("scenario", "rag"),
            KeyValue.of("model_role", "generator")
        );

        assertEquals(expected,
                convention.getLowCardinalityKeyValues(context()));
    }

    @Test
    void keepsRevisionAndExecutionReferenceInHighCardinalityValues() {
        KeyValues expected = KeyValues.of(
            KeyValue.of("prompt.revision", "prompt-v12"),
            KeyValue.of("execution.reference", "run-ref-042")
        );

        assertEquals(expected,
                convention.getHighCardinalityKeyValues(context()));
    }
}
~~~

The test above verifies convention output. It does not prove that the registry/tracing exporter actually applies the convention; that requires an integration test.

## 20. Testing Convention Selection via ObservationRegistry

An integration-style unit test can create a registry, register the convention, and inspect the observed context.

~~~java
package com.example.ai.observability;

import static org.junit.jupiter.api.Assertions.*;

import io.micrometer.common.KeyValue;
import io.micrometer.common.KeyValues;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;
import io.micrometer.observation.ObservationRegistry;

import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.Test;

class BusinessConventionRegistryTest {

    @Test
    void registeredConventionAppliesToMatchingContext() {
        ObservationRegistry registry = ObservationRegistry.create();
        BusinessTaskObservationConvention convention =
                new BusinessTaskObservationConvention();

        registry.observationConfig().observationConvention(convention);

        AtomicReference<Observation.Context> observedContext =
                new AtomicReference<>();
        registry.observationConfig().observationHandler(
            new ObservationHandler<Observation.Context>() {
                @Override
                public boolean supportsContext(Observation.Context context) {
                    return true;
                }

                @Override
                public void onStart(Observation.Context context) {
                    observedContext.set(context);
                }
            });

        BusinessTaskContext context = new BusinessTaskContext(
                BusinessTaskContext.Workflow.ORDER_LOOKUP,
                BusinessTaskContext.Scenario.TOOL,
                BusinessTaskContext.ModelRole.GENERATOR,
                "prompt-v5",
                "run-ref-043");

        Observation.createNotStarted(
                "app.ai.business.task",
                () -> context,
                registry)
            .observe(() -> "done");

        assertNotNull(observedContext.get());
        assertEquals("app.ai.business.task", observedContext.get().getName());
        assertEquals(
            KeyValues.of(
                KeyValue.of("workflow", "order_lookup"),
                KeyValue.of("scenario", "tool"),
                KeyValue.of("model_role", "generator")
            ),
            observedContext.get().getLowCardinalityKeyValues());
        assertEquals(
            KeyValues.of(
                KeyValue.of("prompt.revision", "prompt-v5"),
                KeyValue.of("execution.reference", "run-ref-043")
            ),
            observedContext.get().getHighCardinalityKeyValues());
    }
}
~~~

Registry-level convention selection APIs and overloads accepting a context supplier must be verified against the Micrometer version in your BOM. If your version lacks that overload, use `Observation.createNotStarted(convention, () -> context, registry)` to attach the convention explicitly, and adjust the selection test to match the actual API.

## 21. Convention Versioning and Migration

When adding, renaming, or removing a key, dashboards and alerts can break.

Example:
- v1 uses workflow=support;
- v2 changes to workflow=support_answer;
- v1 uses modelRole;
- v2 standardizes on model_role.

Do not change semantics silently. Follow these steps:
1. record the schema revision;
2. update the convention;
3. update dashboards/alerts;
4. define a dual-read/dual-write window if needed;
5. verify the new cardinality;
6. drop the old key after the migration window.

Do not create a new key for the exact same meaning simply because one team prefers a different naming style.

## 22. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Convention supportsContext always returns true | Applies to wrong observations | Check custom context type |
| Putting request ID in low-cardinality | Unbounded cardinality growth | Use controlled trace references only |
| Writing raw prompt to high-cardinality | Data leak and storage bloat | Never export prompts |
| Returning dynamic observation names | Fragmented metrics | Fixed name, enum-based contextual name |
| Reusing one key for multiple meanings | Inconsistent dashboards | Enforce schema ownership and distinct keys |
| Registering a convention multiple times | Duplicate metadata or unclear selection | One clear registration path |
| Convention calling an external provider | Latency spike, side effects | Conventions only map context |
| Confusing convention with handler | Telemetry is not exported | Configure handlers/exporters separately |
| Expecting business convention to edit Spring AI spans | Component metadata keeps its own convention | Use the component's own extension point |
| Putting prompt revision in unbounded metric labels | Time-series grow per release | Trace metadata or bounded release dimension |
| Changing keys without versioning | Broken alerts/dashboards | Convention/schema migration |
| Not testing context type checks | Convention applies unexpectedly | Unit + registry integration tests |

## 23. Hands-On Exercise: Conventions for Business Tasks and RAG Evaluation

Build two context/convention pairs:
1. BusinessTaskContext + BusinessTaskObservationConvention.
2. EvaluationCaseContext + EvaluationCaseObservationConvention.

### Requirements

- Each convention has a distinct observation name.
- supportsContext accepts only its matching context type.
- Workflow/scenario are low-cardinality enums on the business task; outcome is a low-cardinality value on the completion event once the result is known.
- Dataset revision, prompt revision, and run reference are classified intentionally.
- Never put raw prompts, case text, PII, or tool arguments into telemetry.
- Conventions are registered via a clear registry or factory mechanism.
- Unit tests verify key-values.
- Registry tests verify convention selection.
- Integration traces verify attributes appear on the right spans.
- Conduct a cardinality review before enabling on production traffic.

### Expected Output Example

~~~text
app.ai.business.task
  low-cardinality:
    workflow=support_answer
    scenario=rag_tool
    model_role=generator
  high-cardinality:
    prompt.revision=prompt-v12

app.ai.business.task.completed
  workflow=support_answer
  outcome=success

app.ai.evaluation.case
  low-cardinality:
    suite=support_regression
    metric=fact_check
    evaluator_role=judge
    outcome=fail
  high-cardinality:
    dataset.revision=support-v6
    evaluation.run.reference=run-opaque-042
    case.reference=case-opaque-013
~~~

The values above are illustrative. Terminal outcomes are recorded in the completion event after the task finishes; case.reference or run references are exported to traces only when permitted by policy and under appropriate retention rules.

## 24. Convention Review Workflow Before Merging

1. Identify the context type and owner.
2. List every key-value the convention returns.
3. Classify low vs. high cardinality.
4. Check the vocabulary and maximum distinct value count.
5. Check for sensitive data.
6. Confirm the convention supports only the expected context.
7. Verify registry/factory registration.
8. Run unit tests and integration trace tests.
9. Inspect metric series count and trace attributes in staging.
10. Review dashboard/alert impact.
11. Document the schema revision and migration plan.
12. Enable in production only after owner sign-off.

### Review Questions

- What operational question does each key answer?
- Who owns the key's semantics?
- Is any value taken directly from user input?
- What is the maximum number of series that can be generated?
- Does any key contain PII, secrets, or business data?
- Could the convention accidentally apply to component observations?
- When the value vocabulary changes, how do existing dashboards handle it?

## 25. Pre-Registration Checklist for Conventions

- [ ] Dedicated context type with constructor validation exists.
- [ ] supportsContext checks the exact context type.
- [ ] Observation name is stable.
- [ ] Contextual name uses a controlled mapping.
- [ ] Low-cardinality keys use only finite vocabularies.
- [ ] High-cardinality keys have clear trace use cases and retention policies.
- [ ] No raw prompts, PII, secrets, document text, or raw tool arguments are exported.
- [ ] Key names have a consistent schema and owner.
- [ ] No duplicate attributes across context, convention, and filters.
- [ ] Convention contains no business logic or network calls.
- [ ] Convention is registered once through a clear mechanism.
- [ ] Business conventions do not unintentionally override Spring AI built-in conventions.
- [ ] Async/reactive context propagation is verified separately.
- [ ] Unit tests check name, contextual name, and KeyValues.
- [ ] Registry/integration tests confirm convention selection.
- [ ] Cardinality has been reviewed in staging.
- [ ] Dashboards/alerts have a migration plan for schema changes.
- [ ] Observation handlers/exporters are configured separately and securely.
- [ ] Documentation describes the semantics of every key.

## References

1. [Micrometer Observation](https://docs.micrometer.io/micrometer/reference/observation.html): Observation lifecycle, contexts, conventions, and handlers.
2. [Micrometer Observation API](https://docs.micrometer.io/micrometer/reference/observation/instrumenting.html): creating Observations and using ObservationConvention.
3. [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): ObservationRegistry, customizers, metrics, and tracing.
4. [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): instrumentation and observations in Spring AI.
5. [Micrometer Context Propagation](https://docs.micrometer.io/context-propagation/reference/): propagating context across ThreadLocal and reactive contexts.
6. [OpenTelemetry — Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/): span context, attributes, and trace lifecycle.
7. [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): protecting sensitive data in telemetry and logging.

> **Key Takeaway:** Context holds data about the operation; ObservationConvention decides which data becomes names and attributes; handlers decide how to record and export it. Use strongly typed contexts, narrowly scoped conventions, low-cardinality tags with fixed vocabularies, and controlled trace attributes.
