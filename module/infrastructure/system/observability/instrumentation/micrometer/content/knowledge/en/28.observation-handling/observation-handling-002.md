# Registering Handlers and Checking Supported Context Types

Micrometer Observation separates generating observation signals from processing those signals. Business code creates an `Observation` and emits lifecycle signals such as start, event, error, scope opened, or stop. One or more `ObservationHandler` instances registered on `ObservationRegistry` receive matching signals to create metrics, spans, logs, or other observation actions.

Each handler can restrict the type of `Observation.Context` it handles using `supportsContext(...)`. This is a critical check when using a handler with a specific generic type, such as `ObservationHandler<PaymentObservationContext>`. A handler should return `true` only when the context is genuinely of a type its callbacks can handle safely.

## How Does ObservationHandler Participate in the Lifecycle?

`ObservationHandler` is the component that reacts to an Observation's lifecycle. Commonly used callbacks include:

| Callback | When called | Typical purpose |
|---|---|---|
| onStart(context) | Observation starts | Initialize auxiliary state or start a span |
| onError(context) | Observation.error(...) is called | Record an exception or mark a span as errored |
| onEvent(event, context) | Observation.event(...) is called | Handle a milestone in the operation |
| onScopeOpened(context) | Observation Scope is opened | Put context into execution context or ThreadLocal |
| onScopeClosed(context) | Scope is closed | Restore or clean up execution context |
| onStop(context) | Observation stops | Record final metrics or release state |
| supportsContext(context) | Registry checks handling capability | Select handlers matching the Context type |

Not every handler needs to override all callbacks. A handler that only records start and end times can implement `onStart` and `onStop`. A handler that needs to handle errors or events additionally overrides `onError` or `onEvent`.

## Registering Handlers on ObservationRegistry

In a standalone Java application, create a registry and register handlers via `observationConfig()`:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;
import io.micrometer.observation.ObservationRegistry;

public class OperationLoggingHandler
        implements ObservationHandler<Observation.Context> {

    @Override
    public void onStart(Observation.Context context) {
        System.out.println("START " + context.getName());
    }

    @Override
    public void onStop(Observation.Context context) {
        System.out.println("STOP " + context.getName());
    }

    @Override
    public boolean supportsContext(Observation.Context context) {
        return true;
    }
}
~~~

Registering the handler:

~~~java
ObservationRegistry registry = ObservationRegistry.create();
registry.observationConfig()
        .observationHandler(new OperationLoggingHandler());
~~~

The handler above uses `Observation.Context`, so it can receive many default and subtype contexts. `supportsContext` returns `true` because its callbacks only read the Observation name, a property available on the base context. If callbacks need to call APIs specific to a specialized context, use a concrete generic type and an `instanceof` check instead of returning `true` for every context.

Handlers must be registered before the Observations to be observed start. If registered after an Observation has already started, the new handler will not retroactively receive callbacks that already occurred.

## Understanding Observation.Context and Specialized Contexts

`Observation.Context` is a mutable data container attached to an Observation. It holds information shared between instrumentation code and handlers, as well as across callbacks such as `onStart` and `onStop`. The base context can store key/value data; specialized context types usually extend `Observation.Context` and add strongly-typed APIs.

For example, the context of a payment operation might hold the provider and payment method:

~~~java
import io.micrometer.observation.Observation;

public class PaymentObservationContext extends Observation.Context {
    private String provider;
    private String paymentMethod;

    public String getProvider() {
        return provider;
    }

    public void setProvider(String provider) {
        this.provider = provider;
    }

    public String getPaymentMethod() {
        return paymentMethod;
    }

    public void setPaymentMethod(String paymentMethod) {
        this.paymentMethod = paymentMethod;
    }
}
~~~

A dedicated context allows handlers to read the right data without casting from `Object` or scattering string keys. Put only data truly needed for instrumentation into the context. Do not store passwords, tokens, card numbers, or sensitive personal data in a telemetry context.

## Creating Observations with Application-Provided Contexts

`Observation.createNotStarted(...)` has an overload accepting a context `Supplier`. The supplier returns a concrete context and is passed alongside the registry:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

Observation observation = Observation.createNotStarted(
        "payment.authorize",
        () -> {
            PaymentObservationContext context =
                    new PaymentObservationContext();
            context.setProvider("bank-a");
            context.setPaymentMethod("card");
            return context;
        },
        observationRegistry);

observation.observe(() -> paymentGateway.authorize(command));
~~~

The supplier lets Observation defer creating the context until needed. If the registry is no-op or the Observation is dropped by a predicate, Micrometer can avoid allocating unnecessary contexts. Each Observation creation must provide a new context; never reuse the same mutable context across concurrent operations.

In the example, the handler receives `PaymentObservationContext` because the supplier returns that exact type. No class name or tag needs to be registered to pick the handler; `supportsContext` makes that decision.

## Writing a Handler with a Concrete Generic Type

When a handler processes only `PaymentObservationContext`, declare that generic type:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;

public class PaymentAuditHandler
        implements ObservationHandler<PaymentObservationContext> {

    @Override
    public void onStart(PaymentObservationContext context) {
        System.out.println(
                "Payment started with provider " + context.getProvider());
    }

    @Override
    public void onStop(PaymentObservationContext context) {
        System.out.println(
                "Payment finished with method " + context.getPaymentMethod());
    }

    @Override
    public void onError(PaymentObservationContext context) {
        Throwable error = context.getError();
        if (error != null) {
            System.out.println(
                    "Payment failed: " + error.getClass().getSimpleName());
        }
    }

    @Override
    public boolean supportsContext(Observation.Context context) {
        return context instanceof PaymentObservationContext;
    }
}
~~~

The `supportsContext` method accepts the base `Observation.Context`, even though the handler's callbacks accept `PaymentObservationContext`. The `instanceof` expression checks the runtime type before the framework invokes generic callbacks. This is the safe and standard way to write a handler serving a single context type.

Do not write `supportsContext` as follows if the handler is declared as `ObservationHandler<PaymentObservationContext>`:

~~~java
@Override
public boolean supportsContext(Observation.Context context) {
    return true;
}
~~~

Other base contexts could be passed to the callbacks, causing a cast exception at runtime when invoking `onStart` or other callbacks. Returning `true` is only appropriate when the handler genuinely handles any context the registry might dispatch to it.

## Registering and Running a Specialized Handler

Complete example using a standalone registry:

~~~java
ObservationRegistry registry = ObservationRegistry.create();
registry.observationConfig()
        .observationHandler(new PaymentAuditHandler());

Observation observation = Observation.createNotStarted(
        "payment.authorize",
        () -> {
            PaymentObservationContext context =
                    new PaymentObservationContext();
            context.setProvider("bank-a");
            context.setPaymentMethod("card");
            return context;
        },
        registry);

observation.observe(() -> paymentGateway.authorize(command));
~~~

When the Observation starts, `PaymentAuditHandler` receives `onStart`. When the operation finishes, the handler receives `onStop`. If the lambda throws an exception, the Observation records the error in the context and the handler can receive `onError` before `onStop`. The context persists throughout the lifecycle, so data set before start can still be read in the stop callback.

## An Observation Can Have Multiple Handlers

A registry often needs multiple behaviors for the same Observation: a metrics handler creating a Timer, a tracing handler creating a span, and a custom handler writing audits or adding data. Handlers can be registered separately:

~~~java
registry.observationConfig()
        .observationHandler(new PaymentAuditHandler())
        .observationHandler(
                DefaultMeterObservationHandler.builder(meterRegistry).build());
~~~

The snippet requires importing `DefaultMeterObservationHandler` from package `io.micrometer.core.instrument.observation` and using a configured `MeterRegistry`. In Spring Boot, the registry and meter handler are usually auto-configured; only add the custom handlers your application needs.

Each handler has `supportsContext` checked. Handlers supporting the context receive the corresponding callbacks. Thus, a single context can be processed by multiple handlers simultaneously. The audit handler does not replace the metrics handler; they provide independent, complementary behaviors.

If the same handler is registered twice, or both registered individually and placed inside a composite, callbacks may run multiple times. Register each handling role only once.

## Choosing the Appropriate Composite Handler

Micrometer provides two composite handlers useful when grouping multiple handlers with selection rules:

| Composite | Behavior | Use case |
|---|---|---|
| FirstMatchingCompositeObservationHandler | Forwards callbacks to the first handler supporting the context | Selecting exactly one handler from a group, such as the right tracing handler for sender, receiver, or default context |
| AllMatchingCompositeObservationHandler | Forwards callbacks to all handlers supporting the context | Grouping multiple behaviors that should all run for that context |

Example using `FirstMatchingCompositeObservationHandler`:

~~~java
import java.util.List;

import io.micrometer.observation.ObservationHandler;

ObservationHandler<?> tracingHandlers =
        new ObservationHandler.FirstMatchingCompositeObservationHandler(
                List.of(senderTracingHandler,
                        receiverTracingHandler,
                        defaultTracingHandler));

registry.observationConfig().observationHandler(tracingHandlers);
~~~

In the example, the list is evaluated in order. The first handler whose `supportsContext` returns `true` is selected within the composite. This fits when handlers are alternatives for the same role; for example, sender contexts use the sender trace header propagation handler, receiver contexts use the receiver handler, and normal contexts use the default handler.

To have multiple handlers receive callbacks together, use `AllMatchingCompositeObservationHandler`:

~~~java
ObservationHandler<?> paymentHandlers =
        new ObservationHandler.AllMatchingCompositeObservationHandler(
                List.of(paymentAuditHandler, paymentMetricsHandler));

registry.observationConfig().observationHandler(paymentHandlers);
~~~

Composites only group dispatching. Each child handler must still have a correct `supportsContext`. Do not use `FirstMatching` for a group consisting of audit and metrics if both must run; the composite will only invoke one handler and drop the other behavior.

## Context Type and Context Name Are Different Criteria

`supportsContext` should primarily check the context type or ability to process data the callbacks need. The Observation name describes the operation; the context type describes the data structure the handler receives. Two Observations with different names can share the same context type and be handled by the same handler.

If a handler only wants to handle a specific group of Observation names, it can additionally check `context.getName()` after confirming the type:

~~~java
@Override
public boolean supportsContext(Observation.Context context) {
    return context instanceof PaymentObservationContext
            && context.getName() != null
            && context.getName().startsWith("payment.");
}
~~~

Do not use the name as a substitute for type checking when callbacks require a specific subclass. An Observation named `payment.authorize` could still be created with the default `Observation.Context`; casting based solely on the name is unsafe.

## Generic Handlers vs. Specialized Handlers

Handlers can be implemented at two scopes:

| Handler kind | Generic type | Typical supportsContext |
|---|---|---|
| Handler for all Observations | Observation.Context | `true` if callbacks use only base APIs |
| Handler for a dedicated context | PaymentObservationContext | `context instanceof PaymentObservationContext` |
| Handler for transport contexts | `SenderContext<?>` or `RequestReplyReceiverContext<?, ?>` | Check the matching sender/receiver context type |
| Handler for a family of subcontexts | Common parent context | Check `context instanceof` the appropriate parent type |

Example of a generic handler that only logs names and errors:

~~~java
public class ErrorLoggingHandler
        implements ObservationHandler<Observation.Context> {

    @Override
    public void onError(Observation.Context context) {
        Throwable error = context.getError();
        if (error != null) {
            System.err.println(
                    context.getName() + " failed: "
                            + error.getClass().getSimpleName());
        }
    }

    @Override
    public boolean supportsContext(Observation.Context context) {
        return true;
    }
}
~~~

Generic handlers fit functionality that truly works with any context. If logic needs to access setters, carriers, responses, or fields specific to a transport context, use the concrete generic type and the corresponding `instanceof` check.

## Registering Handlers with Spring Boot

Spring Boot automatically registers beans of type `ObservationHandler` onto the Boot-managed `ObservationRegistry`. Therefore, in a Spring Boot application, you can declare specialized handlers as beans:

~~~java
import io.micrometer.observation.ObservationHandler;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ObservationHandlerConfiguration {
    @Bean
    ObservationHandler<PaymentObservationContext> paymentAuditHandler() {
        return new PaymentAuditHandler();
    }
}
~~~

Services inject the Spring Boot-managed `ObservationRegistry` and create Observations with a context supplier as in the earlier example. There is no need to call `observationConfig().observationHandler(...)` again for the same bean, because Boot auto-registers handler beans. Registering both ways can cause callbacks to run repeatedly.

If you manually create a separate `ObservationRegistry` instead of using the Boot-managed registry, handler beans are not automatically attached to that separate registry. In that case, you must register handlers directly on the separate registry or configure them via `ObservationRegistryCustomizer` for the registry the application actually uses.

## Using ObservationRegistryCustomizer When Additional Configuration Is Needed

Spring Boot also supports `ObservationRegistryCustomizer` to supplement registry configuration. For example, you can add a handler directly via a customizer:

~~~java
import io.micrometer.observation.ObservationRegistry;
import org.springframework.boot.actuate.autoconfigure.observation.ObservationRegistryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RegistryCustomization {
    @Bean
    ObservationRegistryCustomizer<ObservationRegistry> observationHandlerCustomizer() {
        return registry -> registry.observationConfig()
                .observationHandler(new OperationLoggingHandler());
    }
}
~~~

Choose only one registration mechanism for the same handler: declare the handler as a bean for Boot auto-detection, or add it via a customizer. Do not use both simultaneously for the same instance/logic unless you want duplicate callbacks. The package name of `ObservationRegistryCustomizer` may depend on the Spring Boot version; check your project's dependency and API version before applying.

## supportsContext Must Be Pure, Fast, and Safe

`supportsContext` may be called during lifecycle dispatching. Keep this method simple:

- Only check types or lightweight conditions on the context.
- Do not perform I/O, query databases, or call external services.
- Do not mutate the context or record metrics during the check.
- Do not rely on mutable state in the handler to determine the type.
- Do not cast before verifying `instanceof`.

Handlers are usually shared across the application. Avoid storing single-operation data in mutable handler fields, as multiple Observations can run concurrently. Put per-operation data in `Observation.Context`; the handler reads it in the corresponding callbacks.

If a handler must create state in `onStart` and reuse it in `onStop`, store the state in the context or a structure keyed to the context. Do not use a single instance variable such as `currentPayment` across concurrent operations.

## Distinguishing supportsContext from Predicate and Filter

These three mechanisms act at different stages:

| Component | Question it answers | Result |
|---|---|---|
| ObservationPredicate | Should an Observation be created for this operation? | Creates a real Observation or a no-op Observation |
| ObservationHandler.supportsContext | Can this handler process the current context type? | Invokes or skips the handler |
| ObservationFilter | How should the context be adjusted before handlers run at stop? | Returns the transformed context |

If a predicate drops the Observation, handlers receive no lifecycle callbacks for that operation. If the predicate allows it but no handler supports the context, the Observation still runs but without the corresponding handler behavior. If a handler supports the context, filters can still adjust the context before the `onStop` callback.

Do not use `supportsContext` to replace a predicate when the goal is to disable the entire Observation. Conversely, do not use a predicate to select a specialized handler; that is the responsibility of `supportsContext`.

## Testing That a Handler Receives Only the Right Context

The test below registers a handler for `PaymentObservationContext`, then runs an Observation with a payment context and an Observation using the default context:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.atomic.AtomicInteger;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;
import io.micrometer.observation.ObservationRegistry;
import org.junit.jupiter.api.Test;

class PaymentObservationHandlerTest {
    @Test
    void handlesOnlyPaymentContext() {
        ObservationRegistry registry = ObservationRegistry.create();
        AtomicInteger starts = new AtomicInteger();
        AtomicInteger stops = new AtomicInteger();

        ObservationHandler<PaymentObservationContext> handler =
                new ObservationHandler<>() {
                    @Override
                    public void onStart(PaymentObservationContext context) {
                        starts.incrementAndGet();
                    }

                    @Override
                    public void onStop(PaymentObservationContext context) {
                        stops.incrementAndGet();
                    }

                    @Override
                    public boolean supportsContext(Observation.Context context) {
                        return context instanceof PaymentObservationContext;
                    }
                };

        registry.observationConfig().observationHandler(handler);

        Observation payment = Observation.createNotStarted(
                "payment.authorize",
                PaymentObservationContext::new,
                registry);
        payment.observe(() -> {
            // Simulate payment operation.
        });

        Observation generic = Observation.createNotStarted(
                "generic.operation", registry);
        generic.observe(() -> {
            // Operation using default Observation.Context.
        });

        assertThat(starts).hasValue(1);
        assertThat(stops).hasValue(1);
    }
}
~~~

The test proves the handler only receives the specialized context. The default Observation can still be created and completed, while the payment handler receives no callbacks because `supportsContext` returns `false`. No log inspection is needed; counters in the test verify the exact callback count.

Additional test cases can cover:

1. Payment context completes successfully: `onStart` and `onStop` are each called once.
2. Payment context encounters an error: `onError` and `onStop` are called.
3. Generic context: the payment handler receives no callbacks.
4. Two handlers supporting `PaymentObservationContext`: both are called when registered separately or using an `AllMatching` composite.
5. `FirstMatching` composite: only the first handler supporting the context is called.

## Common Mistakes

| Symptom | Common cause | How to handle |
|---|---|---|
| ClassCastException in callback | supportsContext returns true for a context not matching the generic type | Use instanceof to verify context before returning true |
| Handler does not run | Handler not registered, Observation is no-op, or supportsContext returns false | Check registry, predicate, and actual context |
| Generic handler runs for every operation | Generic type is Observation.Context and supportsContext is always true | Restrict by context type or lightweight condition |
| Two handlers record the same metric | Duplicate registration or both composite and individual registration at the same time | Choose a single registration path |
| Audit runs but metrics do not | FirstMatching composite picks only one handler or meter handler is not registered | Use separate registration or all-matching per intent |
| Context in onStop lacks data | Instrumentation did not put data in context or filter modified context | Check supplier, update order, and ObservationFilter |
| Handler works on one registry but not another | Handler was attached to only one ObservationRegistry | Verify which registry instrumentation actually uses |
| Operation data overwritten across requests | Handler stores per-operation state in shared field | Store state in Observation.Context |
| Handler does not receive expected child context | supportsContext checks wrong class or uses equals/name instead of type | Check inheritance and use instanceof with the right type |

## Implementation Checklist

- [ ] Handler is registered on the exact ObservationRegistry used by instrumentation.
- [ ] Handler generic type reflects the Context type needed by callbacks.
- [ ] `supportsContext` checks `instanceof` or an equivalently safe condition.
- [ ] Generic handlers return `true` only when callbacks can handle the base context.
- [ ] Specialized contexts are created via a fresh `Supplier` per Observation.
- [ ] Multiple handlers are composed per intent: run all vs. pick one.
- [ ] Same handler is not registered twice via bean, customizer, and manual configuration.
- [ ] `supportsContext` does not perform I/O or mutate context.
- [ ] Per-operation state is kept in Context, not in shared fields.
- [ ] Tests confirm supported contexts receive callbacks and other contexts are skipped.
- [ ] Necessary start, error, event, scope, and stop branches are tested.

## References

- [Micrometer Observation - Components](https://docs.micrometer.io/micrometer/reference/observation/components.html)
- [Micrometer Observation - Introduction](https://docs.micrometer.io/micrometer/reference/observation/introduction.html)
- [Micrometer Observation - Instrumentation](https://docs.micrometer.io/micrometer/reference/observation/instrumenting.html)
- [Spring Boot - Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html)

Registering `ObservationHandler` instances adds metrics, tracing, logging, or custom processing to the same instrumentation. `supportsContext` determines which handlers can process the current Context and protects callbacks with specialized generic types. Create the right context type, register handlers on the right registry, choose composites according to the desired semantics, and test both supported and ignored contexts to prevent cast errors or duplicate callbacks.
