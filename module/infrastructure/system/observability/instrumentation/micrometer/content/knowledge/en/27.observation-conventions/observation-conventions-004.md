# ObservationConvention to Separate Conventions from Operation Execution Code

Micrometer Observation provides a unified lifecycle for applications to observe operations: create an Observation, start it, open a scope, record errors or events, and stop it. Business code needs to know which operation is running and which contextual data is relevant. However, business code should not have to decide metric names, span names, or how every tag is formatted for each backend.

`ObservationConvention` handles that configuration concern. It accepts an `Observation.Context` and translates contextual data into an Observation name along with low- and high-cardinality key-values. As a result, instrumentation only describes the operation lifecycle and supplies context; naming and metadata conventions can be changed independently without modifying execution logic.

## 1. The Problem with Placing Names and Tags Inside Execution Code

Suppose an application has an order confirmation operation. Execution code might create an Observation directly like this:

~~~java
Observation.createNotStarted("orders.confirm", registry)
        .lowCardinalityKeyValue("order.channel", order.getChannel())
        .lowCardinalityKeyValue("order.type", "standard")
        .highCardinalityKeyValue("order.id", String.valueOf(order.getId()))
        .observe(() -> orderService.confirm(order));
~~~

This snippet works, but it mixes two responsibilities:

- Orchestrating the operation lifecycle: starting observation, running business logic, and stopping.
- Defining the observation contract: Observation name, key names, tag values, and cardinality classification.

When operations teams want to rename `orders.confirm` to `order.confirmation`, change key `channel` to `order.channel`, or add a `source` tag, every Observation creation site may need editing. If multiple services build tags in their own way, dashboards and traces become inconsistent.

`ObservationConvention` moves the metadata contract into a dedicated component. Execution code simply constructs a context containing the needed data and uses a convention to create the Observation.

## 2. What Is ObservationConvention Responsible For?

`ObservationConvention` is an interface parameterized by a context type:

~~~java
public interface ObservationConvention<T extends Observation.Context>
        extends KeyValuesConvention {

    String getName();

    boolean supportsContext(Observation.Context context);
}
~~~

In addition to its primary methods, the interface provides default methods to retrieve the contextual name and key-values:

| Method | Responsibility |
| --- | --- |
| `getName()` | Returns the stable technical name of the Observation. |
| `getContextualName(context)` | Returns a context-friendly name, often useful for spans or display. |
| `getLowCardinalityKeyValues(context)` | Returns key-values with a bounded set of values for metric tags and trace metadata. |
| `getHighCardinalityKeyValues(context)` | Returns metadata that may have many distinct values, typically for traces or systems supporting high cardinality. |
| `supportsContext(context)` | Determines whether the convention applies to the passed context type. |

A convention does not execute business logic and does not control when the Observation starts or stops. It only describes how to name the Observation and extract metadata from the context.

## 3. Distinguishing the Technical Name and the Contextual Name

An Observation can have two names for different purposes:

- **Technical name** identifies the operation type and typically becomes the meter name. It should remain stable across deployments.
- **Contextual name** describes the specific operation in more readable language, typically used by tracing handlers as the span name.

Example:

| Attribute | Value |
| --- | --- |
| Observation name | `orders.confirm` |
| Contextual name | `confirm order` |
| Low-cardinality tag | `order.channel=web` |
| Low-cardinality tag | `order.type=standard` |
| High-cardinality key | `order.id=ORD-84921` |

Do not include the order ID in the Observation name or contextual name. If every order produces a different name, the system loses the ability to aggregate by operation and can generate excessive series or inconsistent span names.

## 4. Designing a Dedicated Context for the Operation

The context holds the data that conventions and handlers need to read. For an order confirmation operation, you can create a dedicated context:

~~~java
import io.micrometer.observation.Observation;

public final class OrderConfirmationContext extends Observation.Context {

    private final String channel;
    private final String orderId;
    private final String orderType;

    public OrderConfirmationContext(
            String channel,
            String orderId,
            String orderType) {
        this.channel = channel;
        this.orderId = orderId;
        this.orderType = orderType;
    }

    public String getChannel() {
        return channel;
    }

    public String getOrderId() {
        return orderId;
    }

    public String getOrderType() {
        return orderType;
    }
}
~~~

The context should contain the data necessary to interpret the Observation. Keep it small, clear, and typed. Do not use the context to store entire entities, request bodies, or large objects when handlers only need a few properties.

The fields in this example are passed at context creation time and describe data known before the operation starts. If an outcome such as `confirmed` or `rejected` is only known after the operation finishes, do not attach it as if it were known upfront. You can update the context or add a low-cardinality key-value before stopping the Observation if that outcome is needed on the Timer; `LongTaskTimer`, however, only receives tags available at start time.

## 5. Creating a Default Convention

The default convention defines the fallback rules when no custom convention or matching global convention applies:

~~~java
import io.micrometer.common.KeyValue;
import io.micrometer.common.KeyValues;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationConvention;

public class DefaultOrderConfirmationConvention
        implements ObservationConvention<OrderConfirmationContext> {

    @Override
    public boolean supportsContext(Observation.Context context) {
        return context instanceof OrderConfirmationContext;
    }

    @Override
    public String getName() {
        return "orders.confirm";
    }

    @Override
    public String getContextualName(OrderConfirmationContext context) {
        return "confirm order";
    }

    @Override
    public KeyValues getLowCardinalityKeyValues(
            OrderConfirmationContext context) {
        return KeyValues.of(
                KeyValue.of("order.channel", context.getChannel()),
                KeyValue.of("order.type", context.getOrderType()));
    }

    @Override
    public KeyValues getHighCardinalityKeyValues(
            OrderConfirmationContext context) {
        return KeyValues.of(
                KeyValue.of("order.id", context.getOrderId()));
    }
}
~~~

Here the default convention configures:

- Technical name `orders.confirm`.
- Contextual name `confirm order`.
- Channel and order type as low-cardinality key-values.
- Order ID as a high-cardinality key-value.

`supportsContext` must check the exact context type. If it returns `true` for every context, the convention could mistakenly apply to HTTP client, database, or other module Observations.

## 6. Separating Execution Code from Conventions

Execution code creates the context and invokes the Observation. It does not need to know metric names or tag names:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

public final class OrderConfirmationInstrumentation {

    private final ObservationRegistry observationRegistry;
    private final DefaultOrderConfirmationConvention defaultConvention;

    public OrderConfirmationInstrumentation(
            ObservationRegistry observationRegistry,
            DefaultOrderConfirmationConvention defaultConvention) {
        this.observationRegistry = observationRegistry;
        this.defaultConvention = defaultConvention;
    }

    public void observeConfirmation(
            String channel,
            String orderId,
            String orderType,
            Runnable operation) {

        OrderConfirmationContext context =
                new OrderConfirmationContext(channel, orderId, orderType);

        Observation.createNotStarted(
                null,
                defaultConvention,
                () -> context,
                observationRegistry)
                .observe(operation);
    }
}
~~~

The `createNotStarted` overload above accepts four parameters:

1. Optional custom convention. `null` means no custom convention is supplied for this call.
2. Required default convention to use when the registry finds no matching global convention.
3. Context supplier.
4. `ObservationRegistry` managing handlers, predicates, filters, and global conventions.

Using a supplier lets Micrometer avoid creating the context when `ObservationRegistry` is a no-op or the Observation is rejected by a predicate. This is a useful optimization when instrumentation is invoked frequently.

The `observe` method orchestrates the lifecycle: starts the Observation, opens the scope, executes the operation, records any error, closes the scope, and stops the Observation. If you manage the lifecycle manually via `start`/`openScope`/`stop`, make sure `stop` is always called in a `finally` block.

## 7. Precedence Order When Selecting a Convention

Micrometer chooses a convention in this order:

1. **Directly passed custom convention:** if a non-`null` custom convention is passed when creating the Observation, that convention is used.
2. **Matching `GlobalObservationConvention`:** if no custom convention is passed, the registry looks for a global convention whose `supportsContext(context)` returns `true`.
3. **Default convention:** if there is neither a custom convention nor a matching global convention, the default convention is used.

This ordering allows libraries to provide sensible defaults, applications to apply shared rules through the registry, and specific call sites to intentionally override behavior with a custom convention.

Do not confuse `GlobalObservationConvention` with a regular `ObservationConvention`. The registry registers global conventions through the API specific to `GlobalObservationConvention`.

## 8. Using GlobalObservationConvention for Application-Wide Rules

If you want all order confirmation operations across an application to follow one unified rule, you can create a global convention:

~~~java
import io.micrometer.common.KeyValue;
import io.micrometer.common.KeyValues;
import io.micrometer.observation.GlobalObservationConvention;
import io.micrometer.observation.Observation;

public class GlobalOrderConvention
        implements GlobalObservationConvention<OrderConfirmationContext> {

    @Override
    public boolean supportsContext(Observation.Context context) {
        return context instanceof OrderConfirmationContext;
    }

    @Override
    public String getName() {
        return "order.confirmation";
    }

    @Override
    public String getContextualName(OrderConfirmationContext context) {
        return "confirm order";
    }

    @Override
    public KeyValues getLowCardinalityKeyValues(
            OrderConfirmationContext context) {
        return KeyValues.of(
                KeyValue.of("order.channel", context.getChannel()),
                KeyValue.of("order.type", context.getOrderType()));
    }

    @Override
    public KeyValues getHighCardinalityKeyValues(
            OrderConfirmationContext context) {
        return KeyValues.of(
                KeyValue.of("order.id", context.getOrderId()));
    }
}
~~~

A global convention can be registered directly with the registry:

~~~java
observationRegistry.observationConfig()
        .observationConvention(new GlobalOrderConvention());
~~~

In Spring Boot, beans implementing `GlobalObservationConvention` are automatically registered on the Boot-configured `ObservationRegistry`. You can declare one with `@Bean`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderObservationConfiguration {

    @Bean
    GlobalOrderConvention globalOrderConvention() {
        return new GlobalOrderConvention();
    }
}
~~~

Only contexts accepted by `supportsContext` use this convention. Other Observations continue using their own respective conventions.

If instrumentation passes a custom convention directly, that custom convention wins over the global convention. This is how a library or integration point lets an application perform an intentional override.

## 9. Custom Convention for a Special Case

Sometimes an application wants to change naming or metadata only for a specific flow. In that case, pass a custom convention directly:

~~~java
import io.micrometer.common.KeyValue;
import io.micrometer.common.KeyValues;

public final class PartnerOrderConvention
        extends DefaultOrderConfirmationConvention {

    @Override
    public String getName() {
        return "partner.orders.confirm";
    }

    @Override
    public String getContextualName(OrderConfirmationContext context) {
        return "confirm partner order";
    }

    @Override
    public KeyValues getLowCardinalityKeyValues(
            OrderConfirmationContext context) {
        return super.getLowCardinalityKeyValues(context)
                .and(KeyValue.of("integration", "partner"));
    }
}
~~~

Create the Observation with this convention:

~~~java
Observation.createNotStarted(
        new PartnerOrderConvention(),
        defaultConvention,
        () -> context,
        observationRegistry)
        .observe(operation);
~~~

The custom convention is chosen directly and takes precedence over `GlobalOrderConvention` registered on the registry. Use this when the difference is intentional and specific to a single integration or operation.

Do not instantiate a new custom convention per request. A convention is a long-lived configuration object, whereas the context holds per-execution data.

## 10. Classifying Low and High Cardinality in a Convention

Conventions are an important place to control what data enters metrics and tracing.

| Key-Value Type | Characteristics | Examples |
| --- | --- | --- |
| Low cardinality | Bounded and predictable number of values. | `order.channel=web, mobile, partner`. |
| High cardinality | Potentially very many distinct values. | `order.id`, `user.id`, `trace.id`. |

`DefaultMeterObservationHandler` adds only low-cardinality key-values to meter tags. High-cardinality key-values are excluded from metrics because they can cause severe cardinality growth. Tracing handlers can use high-cardinality values in span attributes.

Appropriate examples:

- Low: `order.channel = web` or `mobile`.
- Low: `order.type = standard`, `subscription`, or `digital`.
- Low: `payment.provider = primary` or `backup`.
- High: `order.id = ORD-84921`.
- High: `customer.id = CUST-29173`.

High cardinality does not mean data is always safe to export. Customer IDs, email addresses, tokens, phone numbers, and personal data can still be sensitive. Only include them in traces if security policies, access controls, and retention limits permit.

Do not turn an unbounded value into low cardinality merely by renaming the key. If a URL contains dynamic IDs, normalize it into a route template. If tenants can grow without bound, group by tier or tenant class instead of tagging individual tenants.

## 11. Why Should Conventions Return Stable KeyValues?

`KeyValues` from a convention serve as input metadata for handlers. When a metrics handler creates a meter, low-cardinality values typically become meter tags. If the same Observation name returns different tag schemas depending on code branches, backends may struggle to query or even reject the data.

Keep the following stable:

- Key names.
- Semantic types of values.
- Value domains for low-cardinality keys.
- Observation name for the same operation type.
- High-cardinality policy for each backend.

If a new key is needed, evaluate its impact on dashboards, alerts, recording rules, and series counts. Do not add arbitrary tags in a convention simply because the context happens to hold the data.

## 12. Distinguishing ObservationConvention from ObservationFilter

Both components can modify metadata in the context, but their purposes differ:

| Component | Scope | Appropriate Responsibility |
| --- | --- | --- |
| `ObservationConvention` | A supported context type or Observation group. | Sets the name, contextual name, and key-values based on operation semantics. |
| `ObservationFilter` | Applied right before the Observation stops. | Adds or normalizes shared metadata regardless of which convention was chosen. |

For example, the order convention determines `order.channel` and `order.type`. A shared filter can add `cloud.zone` or `deployment.environment` to all Observations.

~~~java
import io.micrometer.common.KeyValue;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationFilter;

public class EnvironmentObservationFilter implements ObservationFilter {

    private final String environment;

    public EnvironmentObservationFilter(String environment) {
        this.environment = environment;
    }

    @Override
    public Observation.Context map(Observation.Context context) {
        return context.addLowCardinalityKeyValue(
                KeyValue.of("deployment.environment", environment));
    }
}
~~~

Registering the filter:

~~~java
observationRegistry.observationConfig()
        .observationFilter(new EnvironmentObservationFilter("production"));
~~~

Filters run before `onStop` handlers. Therefore, metadata added by a filter can appear on a Timer recorded when the Observation stops. However, a `LongTaskTimer` is created immediately when the Observation starts and only receives low-cardinality values present at start time. Do not rely on an end-of-lifecycle filter to supply tags needed by meters tracking active tasks.

If you need to attach common metadata to all Observations, a filter is usually cleaner than duplicating the same logic across every convention. If metadata describes a specific operation, put it in that operation's convention.

## 13. Distinguishing Conventions from ObservationPredicate and ObservationHandler

Components in Observation have distinct responsibilities:

| Component | Question It Answers |
| --- | --- |
| `ObservationConvention` | What is this Observation named and what metadata does it have? |
| `ObservationPredicate` | Should this Observation be created or become a no-op? |
| `ObservationHandler` | What should happen when the Observation starts, errors, emits an event, or stops? |
| `ObservationFilter` | How should the context be transformed before stopping? |
| `Observation.Context` | What data needs to be shared between instrumentation and handlers? |

A convention does not decide whether an Observation is enabled. A predicate makes that decision. A convention also does not emit metrics or traces itself; handlers perform those actions.

For instance, `DefaultMeterObservationHandler` converts an Observation into Timers and Counters. A tracing handler can create spans. Both read the same context but use metadata according to their respective backend capabilities.

## 14. Integration with Spring Boot

Spring Boot configures `ObservationRegistry` and automatically registers beans of certain extension types:

- `GlobalObservationConvention`.
- `ObservationFilter`.
- `ObservationPredicate`.
- `ObservationHandler`.

An application can declare a global convention bean without manually retrieving the registry and calling `observationConfig`.

Example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

@Configuration
public class ObservationConfiguration {

    @Bean
    GlobalOrderConvention orderConvention() {
        return new GlobalOrderConvention();
    }

    @Bean
    EnvironmentObservationFilter environmentFilter(
            Environment environment) {
        return new EnvironmentObservationFilter(
                environment.getActiveProfiles().length == 0
                        ? "default"
                        : environment.getActiveProfiles()[0]);
    }
}
~~~

This example uses Spring `Environment` to illustrate retrieving a profile. In production, if an application has multiple active profiles, choose an explicit deployment property such as `deployment.environment` rather than arbitrarily picking the first element.

When using Spring Boot, inject `ObservationRegistry` from the container. Do not call `ObservationRegistry.create()` individually in each service, because a standalone registry will lack the meter handlers, tracing handlers, global conventions, or filters configured by Boot.

## 15. ObservationConvention and ObservationDocumentation

`ObservationDocumentation` is a structured way to declare an Observation schema. It can describe prefixes, contextual names, default conventions, and lists of low- and high-cardinality key names.

When a module has many Observations, a centralized schema helps:

- Enumerate instrumented operations.
- Standardize key names.
- Generate Observation documentation with supporting tools.
- Help reviewers spot new tags or semantic changes.

`ObservationConvention` remains the component that supplies names and `KeyValues` from a context. `ObservationDocumentation` adds a documentation contract for an Observation type. Using `ObservationDocumentation` is not mandatory for a simple convention, though it is valuable when a module manages many conventions as a stable observability API.

## 16. Testing a Convention with SimpleMeterRegistry

You can verify that a convention produces the expected name and low-cardinality tags using `DefaultMeterObservationHandler`:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.observation.DefaultMeterObservationHandler;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.junit.jupiter.api.Test;

class OrderConventionTest {

    @Test
    void appliesConventionNameAndLowCardinalityTags() {
        SimpleMeterRegistry meters = new SimpleMeterRegistry();
        ObservationRegistry observations = ObservationRegistry.create();
        observations.observationConfig().observationHandler(
                new DefaultMeterObservationHandler(meters));

        DefaultOrderConfirmationConvention convention =
                new DefaultOrderConfirmationConvention();

        Observation.createNotStarted(
                convention,
                convention,
                () -> new OrderConfirmationContext(
                        "web", "ORD-84921", "standard"),
                observations)
                .observe(() -> {
                    // Execute the operation under observation.
                });

        assertThat(meters.get("orders.confirm")
                .tag("order.channel", "web")
                .tag("order.type", "standard")
                .timer()
                .count()).isEqualTo(1);

        assertThat(meters.get("orders.confirm")
                .tag("order.channel", "web")
                .tag("order.type", "standard")
                .tag("error", "none")
                .timer()
                .getId()
                .getTag("order.id")).isNull();
    }
}
~~~

This test verifies:

- The convention sets the name `orders.confirm`.
- Low-cardinality tags are added to the Timer.
- The order ID does not become a meter tag.
- The Observation stops after the operation finishes.

In real tests, you can check the contextual name using `TestObservationRegistry` or a custom handler. `SimpleMeterRegistry` is well suited for verifying metrics, though not for verifying span names.

## 17. Testing Convention Precedence

You should write separate tests for all three convention levels:

1. Pass a custom convention directly and verify the custom name is used.
2. Omit the custom convention, register a matching `GlobalObservationConvention`, and verify the global name is used.
3. Have no matching global convention and verify the default convention is used.

A global convention must implement `supportsContext` to check the exact context. If it returns `false`, the registry skips it and falls through to the next convention.

For Spring Boot applications, you can use an `ApplicationContext` test to verify that `GlobalObservationConvention` beans are auto-registered. In pure Micrometer unit tests, call `observationConfig().observationConvention(...)` directly.

## 18. Common Mistakes

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Putting names and tags inline in business code | Conventions are duplicated and hard to change uniformly. | Move metadata logic into `ObservationConvention`. |
| `supportsContext` always returns `true` | Convention may accidentally apply to unrelated contexts. | Check the specific context type. |
| Passing a custom convention while expecting a global convention to override it | Custom conventions have higher precedence. | Pass `null` as custom if you want the registry to pick a global convention. |
| Declaring a plain `ObservationConvention` as a global bean | The registry only auto-registers `GlobalObservationConvention`. | Implement `GlobalObservationConvention` or register via the proper API. |
| Putting IDs into low-cardinality tags | Causes cardinality explosion in the metrics backend. | Move unbounded data to high cardinality if needed for traces and permitted. |
| Assuming high-cardinality is always safe | Traces may expose sensitive data and incur high storage costs. | Enforce data policies, access controls, and retention. |
| Using a filter to name individual operations | Filters are not the place for convention name selection. | Use a convention for per-operation names and metadata. |
| Adding a tag after start while expecting `LongTaskTimer` to have it | `LongTaskTimer` is already created when the Observation starts. | Put required low-cardinality values in the context/convention before start. |
| Creating a new `ObservationRegistry` in each service | Skips handlers, filters, and conventions configured by the framework. | Inject the Spring Boot–managed registry. |
| Returning varying tag schemas across branches | Dashboards and backends struggle to aggregate series of the same meter. | Standardize key names and value domains. |

## 19. ObservationConvention Design Checklist

- [ ] Identify the operation type and dedicated context.
- [ ] Keep the context limited to data needed by conventions and handlers.
- [ ] Have `getName` return a stable technical name.
- [ ] Make `getContextualName` meaningful without dynamic IDs.
- [ ] Have `supportsContext` accept only the intended context type.
- [ ] Ensure low-cardinality key-values have a bounded value domain.
- [ ] Ensure high-cardinality key-values do not contain unapproved sensitive data.
- [ ] Provide a default convention for instrumentation.
- [ ] Decide whether an application-wide `GlobalObservationConvention` is needed.
- [ ] Understand that directly passed custom conventions have the highest precedence.
- [ ] Use `ObservationFilter` for shared metadata needed across multiple conventions.
- [ ] Use `ObservationPredicate` to exclude Observations when needed.
- [ ] Confirm appropriate handlers are configured to generate metrics or traces.
- [ ] Test names, tags, cardinality, and precedence order.
- [ ] Verify dashboards and tracing after changing conventions.

`ObservationConvention` separates the metadata contract from execution lifecycle and business logic. The context carries operation data; the convention converts that data into consistent names and key-values; handlers turn the Observation into metrics, traces, or other actions. Keeping these roles distinct allows applications to adjust naming and tagging without editing execution code, while maintaining control over cardinality and telemetry consistency.

## References

- [Micrometer Observation - Introduction](https://docs.micrometer.io/micrometer/reference/observation/introduction.html)
- [Micrometer Observation - Components and ObservationConvention](https://docs.micrometer.io/micrometer/reference/observation/components.html)
- [ObservationConvention API](https://javadoc.io/static/io.micrometer/micrometer-observation/1.15.0/io/micrometer/observation/ObservationConvention.html)
- [GlobalObservationConvention API](https://javadoc.io/static/io.micrometer/micrometer-observation/1.15.0/io/micrometer/observation/GlobalObservationConvention.html)
- [Spring Boot Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html)
