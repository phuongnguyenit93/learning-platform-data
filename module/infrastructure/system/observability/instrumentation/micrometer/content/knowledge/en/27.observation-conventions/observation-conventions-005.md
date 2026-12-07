# Specialized Contexts and supportsContext When Customizing an Observation Type

Micrometer Observation separates measurement lifecycles from how a type of operation is named and tagged. When instrumentation needs to pass strongly typed business data, you can create a class extending `Observation.Context`. An `ObservationConvention<T>` reads that context to determine the appropriate name, contextual name, and key-values.

The `supportsContext(Observation.Context)` method answers the question: does this convention apply to the current context? For a specialized context, the typical implementation uses an `instanceof` check for that specific context type. This helps the registry select the right convention and prevents rules meant for one observation type from being applied to others.

Distinguish this from the identically named method on `ObservationHandler`: a convention uses `supportsContext` to choose naming and metadata rules, while a handler uses it to decide whether to receive lifecycle callbacks such as `onStart`, `onError`, and `onStop`.

## 1. Why Do We Need a Specialized Context?

An Observation usually carries information like operation name, error state, and key-values. For business operations, structured data is often needed as well:

- Payment type and intake channel.
- Batch job type and data group.
- Query type and data source.
- Command type sent to an external system.

You could store these values in a generic context using arbitrary keys, but any code reading them would have to remember both the key strings and their data types. As the number of fields grows, casting and string-based key lookups become error-prone.

A specialized context class declares data right in its constructor, provides typed getters, and clearly conveys the Observation type being created by instrumentation. Conventions and handlers can then read these fields without looking up scattered keys.

For example, a payment operation needs to know the payment method, sales channel, and transaction reference. We create `PaymentObservationContext` to hold those values.

## 2. Creating a Subclass of Observation.Context

`Observation.Context` is a mutable, Map-like container passed between instrumentation and `ObservationHandler` instances throughout the Observation lifecycle. You can subclass it to add typed fields:

~~~java
import io.micrometer.observation.Observation;

public final class PaymentObservationContext extends Observation.Context {

    private final String paymentMethod;
    private final String channel;
    private final String transactionReference;

    public PaymentObservationContext(
            String paymentMethod,
            String channel,
            String transactionReference) {
        this.paymentMethod = paymentMethod;
        this.channel = channel;
        this.transactionReference = transactionReference;
    }

    public String paymentMethod() {
        return paymentMethod;
    }

    public String channel() {
        return channel;
    }

    public String transactionReference() {
        return transactionReference;
    }
}
~~~

The fields remain immutable after the context is created. This works well when the values needed by the convention are already known at the start of the operation.

Additional information can still be attached to the context during execution if business logic requires it. However, store only data needed by conventions and handlers. Avoid holding entire entities, large request bodies, credentials, or objects with complex lifecycles inside the context.

A context is not a place for long-lived business state. It exists solely to carry information for an Observation and the components processing that Observation.

## 3. A Typed ObservationConvention

`ObservationConvention<T>` defines how metadata is generated from a context of type `T`. Commonly customized methods include:

| Method | Role |
|---|---|
| `supportsContext(context)` | Determines whether the convention applies to this context |
| `getName()` | Returns the stable technical name of the Observation |
| `getContextualName(context)` | Returns a readable name, usable as the span name |
| `getLowCardinalityKeyValues(context)` | Returns attributes with a bounded number of values |
| `getHighCardinalityKeyValues(context)` | Returns attributes that may have many distinct values |

A dedicated interface can establish the default context-matching rule for all conventions of the payment type:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationConvention;

public interface PaymentObservationConvention
        extends ObservationConvention<PaymentObservationContext> {

    @Override
    default boolean supportsContext(Observation.Context context) {
        return context instanceof PaymentObservationContext;
    }
}
~~~

When the context is a `PaymentObservationContext`, the payment convention is considered compatible. For a generic context or a context from another business domain, the method returns `false`.

If you need to match one exact class and exclude subclasses, you can check `context.getClass() == PaymentObservationContext.class`. Usually `instanceof` is preferable because it still allows extending the context via subclasses.

## 4. Default Convention for Payment Operations

The default convention defines the name and how context fields map to key-values:

~~~java
import io.micrometer.common.KeyValue;
import io.micrometer.common.KeyValues;

public class DefaultPaymentObservationConvention
        implements PaymentObservationConvention {

    @Override
    public String getName() {
        return "payment.process";
    }

    @Override
    public String getContextualName(PaymentObservationContext context) {
        return "process payment";
    }

    @Override
    public KeyValues getLowCardinalityKeyValues(
            PaymentObservationContext context) {
        return KeyValues.of(
            KeyValue.of("payment.method", context.paymentMethod()),
            KeyValue.of("payment.channel", context.channel())
        );
    }

    @Override
    public KeyValues getHighCardinalityKeyValues(
            PaymentObservationContext context) {
        return KeyValues.of(
            KeyValue.of(
                "payment.transaction.reference",
                context.transactionReference()
            )
        );
    }
}
~~~

The name `payment.process` is the technical name and should remain stable across invocations. The contextual name `process payment` describes the operation in a more readable way.

The two attributes `payment.method` and `payment.channel` have bounded value sets, so they are classified as low cardinality. The transaction reference can vary per payment, so it is classified as high cardinality.

With `DefaultMeterObservationHandler`, low-cardinality key-values become meter tags. High-cardinality key-values are excluded from meters to avoid creating excessive time series; they can be preserved in tracing data. Do not place sensitive data such as card numbers, tokens, or personal information into high-cardinality key-values simply because they do not become metric tags.

## 5. Where Is supportsContext Used?

When an Observation is created, Micrometer must choose a convention to supply names and key-values. If instrumentation provides a custom convention, that convention takes precedence. Otherwise, the registry looks for a `GlobalObservationConvention` whose `supportsContext(context)` returns `true`. If no matching global convention is found, the default convention provided by instrumentation is used.

Convention selection flow:

~~~mermaid
flowchart TD
    A["Create Observation and context"] --> B{"Custom convention provided?"}
    B -->|Yes| C["Use custom convention"]
    B -->|No| D{"GlobalObservationConvention supports context?"}
    D -->|Yes| E["Use matching global convention"]
    D -->|No| F["Use default convention"]
    C --> G["Retrieve name and key-values"]
    E --> G
    F --> G
~~~

Precedence order:

| Order | Convention | When Selected |
|---|---|---|
| 1 | Custom convention | Passed directly by instrumentation when creating the Observation |
| 2 | `GlobalObservationConvention` | No custom convention provided, and the registry contains a convention supporting the context |
| 3 | Default convention | Neither a custom convention nor a matching global convention exists |

Within the registry, global conventions are checked in registration order; the first match wins. Therefore, avoid registering multiple global conventions with overlapping `supportsContext` conditions. Keep matching conditions as specific as possible.

`supportsContext` only selects the convention. It does not start the Observation, does not decide whether the Observation is disabled, and does not invoke handlers.

## 6. Creating an Observation with a Default Convention

When instrumentation wants to provide a default convention while allowing global configuration to override it, use the overload accepting a custom convention, default convention, context supplier, and registry:

~~~java
Observation observation = Observation.createNotStarted(
    null,
    new DefaultPaymentObservationConvention(),
    () -> new PaymentObservationContext("card", "web", "tx-93821"),
    observationRegistry
);

observation.observe(() -> paymentService.processPayment());
~~~

The first parameter is `null`, meaning instrumentation does not force a specific custom convention. Micrometer searches the registry for a matching global convention; if none exists, it uses `DefaultPaymentObservationConvention`.

Using a context supplier rather than passing the context directly lets Micrometer defer context instantiation until it knows the Observation is not a no-op. This also aligns with Micrometer's supplier-based API.

If you want to specify a custom convention for a single call, pass it as the first parameter:

~~~java
Observation observation = Observation.createNotStarted(
    new PartnerPaymentObservationConvention(),
    new DefaultPaymentObservationConvention(),
    () -> new PaymentObservationContext("card", "web", "tx-93821"),
    observationRegistry
);

observation.observe(() -> paymentService.processPayment());
~~~

In this case, the custom convention overrides both the global convention and the default convention. This fits scenarios where a specific integration requires custom rules without changing behavior for all payment operations.

When passing a custom convention directly, instrumentation is responsible for ensuring that the convention is compatible with the context type. Do not rely on `supportsContext` as a validation step to reject an incompatible custom convention; the custom convention takes effect based on the caller's explicit selection.

## 7. Registering a GlobalObservationConvention

`GlobalObservationConvention<T>` is a convention registered with `ObservationRegistry`. It extends `ObservationConvention<T>` and is inspected by the registry when selecting a convention for a matching context.

For example, a global convention that renames and adds tags for every `PaymentObservationContext`:

~~~java
import io.micrometer.observation.GlobalObservationConvention;

public final class GlobalPaymentObservationConvention
        extends DefaultPaymentObservationConvention
        implements GlobalObservationConvention<PaymentObservationContext> {

    @Override
    public String getName() {
        return "commerce.payment.process";
    }
}
~~~

Registering with a plain Micrometer registry:

~~~java
ObservationRegistry registry = ObservationRegistry.create();

registry.observationConfig()
    .observationConvention(new GlobalPaymentObservationConvention());
~~~

Because the class extends the default convention, it preserves the low/high-cardinality classification and only overrides the technical name. You can also override the contextual name or key-values if needed.

If the registry has multiple global conventions, ensure each matches only its intended context type. For example, a convention for `PaymentObservationContext` must not return `true` for every `Observation.Context`, as that could hijack selection from other conventions.

## 8. Integration in Spring Boot

Spring Boot automatically registers beans of types `GlobalObservationConvention`, `ObservationHandler`, `ObservationFilter`, and `ObservationPredicate` on the managed `ObservationRegistry`. Thus, you can declare a global convention as a bean:

~~~java
import io.micrometer.observation.GlobalObservationConvention;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class PaymentObservationConfiguration {

    @Bean
    GlobalObservationConvention<PaymentObservationContext>
            paymentObservationConvention() {
        return new GlobalPaymentObservationConvention();
    }
}
~~~

Instrumentation simply injects `ObservationRegistry` and creates Observations with the specialized context and default convention. When no custom convention is passed, the Spring Boot registry finds the matching global convention.

If you want a convention to apply to only one call site, pass a custom convention directly when creating the Observation. There is no need to register a global convention for that case.

Note: Spring Boot auto-registers beans implementing `GlobalObservationConvention`. A bean implementing only the plain `ObservationConvention` interface will not automatically become a global convention. Use the right interface if you want the registry to pick it up globally.

## 9. Distinguishing supportsContext on Conventions vs. Handlers

Micrometer has two interfaces that both define `supportsContext(Observation.Context)`, with different responsibilities:

| Where Declared | Question the Method Answers | Effect |
|---|---|---|
| `ObservationConvention` | Does this convention accurately describe this context type? | Selects names and key-values for the Observation |
| `ObservationHandler` | Can this handler process this context type? | Selects handlers receiving lifecycle callbacks |

Example of a handler that processes only payment contexts:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;

public final class PaymentAuditHandler
        implements ObservationHandler<PaymentObservationContext> {

    @Override
    public void onStart(PaymentObservationContext context) {
        auditLog.started(context.paymentMethod(), context.channel());
    }

    @Override
    public void onStop(PaymentObservationContext context) {
        auditLog.finished(context.transactionReference());
    }

    @Override
    public boolean supportsContext(Observation.Context context) {
        return context instanceof PaymentObservationContext;
    }
}
~~~

Registering the handler:

~~~java
registry.observationConfig()
    .observationHandler(new PaymentAuditHandler());
~~~

The convention determines the Observation's metadata; the handler decides what action to take when the Observation starts, finishes, or encounters an error. Multiple handlers can support the same context—for instance, one creating metrics and another recording audit events. Each handler is selected based on its own support check.

Do not use `ObservationHandler.supportsContext` to change metric names or key-values. That is the convention's job. Conversely, do not use `ObservationConvention.supportsContext` to decide whether to write audit logs or create spans.

## 10. Distinguishing Conventions, Predicates, and Filters

These three components are often configured on the same registry but serve different purposes:

| Component | Responsibility | Example |
|---|---|---|
| `ObservationConvention` | Sets names and builds key-values by context type | Payment method, channel, transaction reference |
| `ObservationPredicate` | Decides whether an Observation is created or becomes a no-op | Skips test operations or a group of requests |
| `ObservationFilter` | Modifies the context before handlers process the stop phase | Adds shared environment details |

If you need to add a key-value to every Observation, consider `ObservationFilter` or Spring Boot's common observation key-values configuration. Avoid duplicating global logic inside individual conventions.

One timing detail: `ObservationFilter` runs when the Observation stops, before handlers execute `onStop`. If a value must be available at `onStart`—such as a tag on a `LongTaskTimer` tracking active tasks—add it to the context before calling `start()`, via the context or appropriate convention.

## 11. Designing Low-Cardinality and High-Cardinality Attributes

A convention is a good place to centralize your key-value classification policy. For each field in the context, determine whether its value set is bounded or can grow per invocation.

| Data | Typical Classification | Reason |
|---|---|---|
| `payment.method` | Low cardinality | Bounded set such as `card`, `bank`, `wallet` |
| `payment.channel` | Low cardinality | Bounded set such as `web`, `mobile`, `store` |
| `transaction.reference` | High cardinality | Can differ for every transaction |
| Customer identifier | High cardinality or omit | Easily produces many values and may be sensitive |
| Exception message | Do not use as a metric tag | Free-form text, high cardinality, and may contain sensitive data |

For metrics, `DefaultMeterObservationHandler` uses only low-cardinality key-values as meter tags. High-cardinality key-values are intended for tracing and are omitted from metrics to prevent time-series explosion.

Not all high-cardinality data should be sent to traces. Follow your application's data and privacy policies; strip secrets, tokens, payment details, and unnecessary personal data.

## 12. Testing supportsContext and Convention Selection

Test both context matching conditions and resulting metadata. Unit test for `supportsContext`:

~~~java
@Test
void paymentConventionSupportsOnlyPaymentContext() {
    PaymentObservationConvention convention =
        new DefaultPaymentObservationConvention();

    assertTrue(convention.supportsContext(
        new PaymentObservationContext("card", "web", "tx-1")
    ));

    assertFalse(convention.supportsContext(new Observation.Context()));
}
~~~

Testing metadata:

~~~java
@Test
void defaultConventionCreatesExpectedNamesAndKeyValues() {
    PaymentObservationContext context =
        new PaymentObservationContext("card", "web", "tx-1");

    PaymentObservationConvention convention =
        new DefaultPaymentObservationConvention();

    assertEquals("payment.process", convention.getName());
    assertEquals("process payment", convention.getContextualName(context));

    assertEquals(
        KeyValues.of(
            KeyValue.of("payment.method", "card"),
            KeyValue.of("payment.channel", "web")
        ),
        convention.getLowCardinalityKeyValues(context)
    );

    assertEquals(
        KeyValues.of(KeyValue.of("payment.transaction.reference", "tx-1")),
        convention.getHighCardinalityKeyValues(context)
    );
}
~~~

You can use `SimpleMeterRegistry` and `DefaultMeterObservationHandler` to verify that low-cardinality key-values become meter tags:

~~~java
@Test
void observationUsesConventionAndCreatesTimer() {
    SimpleMeterRegistry meterRegistry = new SimpleMeterRegistry();
    ObservationRegistry observationRegistry = ObservationRegistry.create();

    observationRegistry.observationConfig()
        .observationHandler(
            DefaultMeterObservationHandler.builder(meterRegistry).build()
        );

    PaymentObservationContext context =
        new PaymentObservationContext("card", "web", "tx-1");

    Observation.createNotStarted(
        null,
        new DefaultPaymentObservationConvention(),
        () -> context,
        observationRegistry
    ).observe(() -> paymentService.processPayment());

    assertEquals(
        1,
        meterRegistry.get("payment.process")
            .tag("payment.method", "card")
            .tag("payment.channel", "web")
            .timer()
            .count()
    );
}
~~~

Integration tests should additionally cover these cases:

- Payment contexts are supported by the payment convention.
- Contexts of other types are not matched by the payment convention.
- The global convention is chosen when no custom convention is supplied.
- A directly passed custom convention overrides the global convention.
- The default convention is used when no matching global convention exists.
- Handlers receive only contexts of the expected type.
- High-cardinality key-values do not appear as meter tags.
- The Observation still stops and records errors properly when business code throws an exception.

When testing with a registry, ensure a metrics-producing handler is registered. Creating an Observation and convention alone does not generate Timers if the registry lacks an appropriate handler.

## 13. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Using a generic `Observation.Context` for every domain | Conventions must look up string keys and cast types | Create a specialized context with typed getters |
| `supportsContext` always returns `true` | Convention may mistakenly match unrelated contexts | Check the exact type or a marker interface |
| Confusing convention and handler `supportsContext` | Places naming/metadata or lifecycle logic in the wrong place | Distinguish conventions (names/tags) from handlers (lifecycle) |
| Registering multiple global conventions with overlapping conditions | The earlier-registered convention can hijack selection | Design non-overlapping matching conditions |
| Passing a custom convention when expecting a global convention to apply | Custom conventions always beat global ones | Pass `null` as custom and supply the default convention |
| Using `ObservationConvention` instead of `GlobalObservationConvention` for global registration | Registry does not treat the bean as a global convention | Implement `GlobalObservationConvention` |
| Putting transaction IDs in low-cardinality key-values | Cardinality grows with every transaction | Move to high cardinality or exclude from metrics |
| Adding key-values after start while expecting `LongTaskTimer` to include them | Active meter is created before the value is set | Put key-values in the context before start |
| Using `ObservationFilter` to select conventions | Filters run at a different stage and do not select conventions | Use `supportsContext` and conventions |
| Assuming conventions create metrics automatically | No meters exist without a handler | Register `DefaultMeterObservationHandler` or a suitable handler |

## 14. Implementation Checklist

- [ ] Identify the Observation type and business data to carry.
- [ ] Create a specialized context extending `Observation.Context`.
- [ ] Keep the context lean; avoid storing large entities or sensitive data.
- [ ] Create an `ObservationConvention` typed to the context.
- [ ] Implement `supportsContext` with a clear matching condition.
- [ ] Choose stable technical and contextual names.
- [ ] Classify low-cardinality and high-cardinality key-values.
- [ ] Use `GlobalObservationConvention` for registry-wide configuration.
- [ ] Use a custom convention when a specific instrumentation call requires its own override.
- [ ] Understand the precedence order of custom, global, and default conventions.
- [ ] Distinguish `supportsContext` on conventions vs. handlers.
- [ ] Use predicates to control Observation creation and filters to modify context.
- [ ] Ensure appropriate handlers are registered to emit metrics or traces.
- [ ] Test context matching, convention selection, and meter tags.
- [ ] Set key-values required for active observations before start.

A specialized context supplies typed data for an Observation type; a convention translates that data into consistent names and key-values. `supportsContext` helps the registry recognize the right context to select an appropriate global convention. Keep matching conditions clear, separate conventions from handlers, follow custom/global/default precedence, and control cardinality where contexts are turned into metadata.

## References

- [Micrometer Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html)
- [Micrometer Observation Instrumentation](https://docs.micrometer.io/micrometer/reference/observation/instrumenting.html)
- [ObservationConvention API](https://javadoc.io/doc/io.micrometer/micrometer-observation/latest/io/micrometer/observation/ObservationConvention.html)
- [Observation.Context API](https://javadoc.io/doc/io.micrometer/micrometer-observation/latest/io/micrometer/observation/Observation.Context.html)
- [Spring Boot Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html)
