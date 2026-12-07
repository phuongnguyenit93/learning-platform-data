# ObservationPredicate to Decide Which Operations Are Observed

`ObservationPredicate` lets you decide whether an observation is created and passed to observation handlers. A predicate receives the observation name along with `Observation.Context`, then returns `true` to allow or `false` to skip that observation. This provides a centralized policy mechanism when an application combines instrumentations from Spring Boot, Micrometer, and custom code.

In module `OBSERVABILITY_INSTRUMENTATION_MICROMETER`, observations can be bridged to metrics such as `Counter`, `Gauge`, `Timer`, and `DistributionSummary`, while also providing context for tracing. `ObservationPredicate` decides which operations enter the observation pipeline before handlers process them; therefore, the policy should align with the application's monitoring goals.

For instance, an application might skip high-frequency internal operations with little operational value while keeping observations for core business flows. When a predicate rejects an observation, Micrometer uses a no-op observation; handlers do not process a rejected observation, while application code runs as normal. Because predicates operate at the Observation layer, keep in mind that they can simultaneously affect multiple handlers such as metrics and tracing.

## 1. What Problem Does ObservationPredicate Solve?

In a Java application using Micrometer, many components can create observations:

- Spring's HTTP server and HTTP client instrumentations.
- Instrumented database, messaging, or client operations.
- Manually created application observations.
- Business operations wrapped with the Observation API.

Not every observation carries equal value. Some internal operations occur at very high frequency—such as polling, cache refreshes, or housekeeping. If metrics or tracing are unnecessary for these operations, `ObservationPredicate` can reject them based on name or information available in the context.

A predicate centralizes the policy deciding which observations are recorded. Instead of scattering conditionals across every service, you configure it once on `ObservationRegistry`.

## 2. The ObservationPredicate Contract

`ObservationPredicate` is a Micrometer Observation functional interface. Its `test` method takes two arguments:

```java
boolean test(String name, Observation.Context context);
```

| Argument | Meaning | Usage |
| --- | --- | --- |
| `name` | Name of the observation being created | Match exactly or by a stable prefix. |
| `context` | Context attached to the observation | Inspect context type or attributes already present at evaluation time. |

Return value:

- `true`: allows the observation to continue its normal lifecycle and be processed by handlers.
- `false`: rejects the observation; Micrometer returns a no-op observation so subsequent API calls produce no actual observation activity.

Simple predicate example:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationPredicate;

public final class InternalOperationPredicate implements ObservationPredicate {
    @Override
    public boolean test(String name, Observation.Context context) {
        return !name.startsWith("internal.housekeeping.");
    }
}
```

This predicate rejects observations whose names start with `internal.housekeeping.` and allows all others. Observation names should be stable and follow clear conventions so policies do not accidentally exclude monitored flows.

## 3. Registering a Predicate Directly on ObservationRegistry

In a standalone Java application, you can configure a predicate on the registry before creating observations:

```java
import io.micrometer.observation.ObservationRegistry;

ObservationRegistry registry = ObservationRegistry.create();

registry.observationConfig().observationPredicate(
        (name, context) -> !name.startsWith("internal.poller."));
```

Once configured, every observation created through this registry passes through the registered predicate policy.

Quick verification example:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

ObservationRegistry registry = ObservationRegistry.create();
registry.observationConfig().observationPredicate(
        (name, context) -> !name.equals("internal.poller.refresh"));

Observation allowed = Observation.createNotStarted("shop.order.process", registry);
Observation ignored = Observation.createNotStarted("internal.poller.refresh", registry);

allowed.start().stop();
ignored.start().stop();
```

The calls above still execute safely with a no-op observation. Business code does not need `if` guards wrapped around every `start()` or `stop()` call.

Configure predicates early during registry initialization. An observation that has already been created and processed by handlers cannot be retroactively revoked by a predicate registered later.

## 4. Configuring ObservationPredicate in Spring Boot

In Spring Boot, you can register an `ObservationRegistryCustomizer` bean to customize the Boot-managed `ObservationRegistry`:

```java
import io.micrometer.observation.ObservationRegistry;
import java.util.Set;
import org.springframework.boot.actuate.autoconfigure.observation.ObservationRegistryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ObservationPolicyConfiguration {
    private static final Set<String> EXCLUDED_OBSERVATIONS = Set.of(
            "internal.cache.refresh",
            "internal.scheduler.heartbeat"
    );

    @Bean
    ObservationRegistryCustomizer<ObservationRegistry> observationPolicy() {
        return registry -> registry.observationConfig()
                .observationPredicate((name, context) ->
                        !EXCLUDED_OBSERVATIONS.contains(name));
    }
}
```

Spring Boot applies the customizer to the `ObservationRegistry` configured in the application context. Observations whose names appear in `EXCLUDED_OBSERVATIONS` are rejected; other names proceed normally.

The example uses `Set.of`, available since Java 9. If your project targets Java 8, replace it with an equivalent unmodifiable set created via `Collections.unmodifiableSet(...)`.

API packages and auto-configuration mechanisms must match your Spring Boot version. Use your project's dependency management to keep Spring Boot and Micrometer versions aligned.

## 5. Using Both Name and Context to Make Decisions

Predicates receive both name and context to support more flexible policies. The name is typically the most stable and controllable signal. The context can supply additional details about the observation type or data that instrumentation prepared by the time the predicate is evaluated.

Example extending a name-based policy:

```java
registry.observationConfig().observationPredicate((name, context) -> {
    if (name.startsWith("internal.housekeeping.")) {
        return false;
    }

    if (name.startsWith("shop.order.")) {
        return true;
    }

    return true;
});
```

This snippet illustrates branching by name; it can be extended to check context types when an application defines custom context classes. Do not assume every field in the context has already been populated when the predicate runs. Check the lifecycle of the specific instrumentation before relying on a context attribute.

### 5.1. Context Must Provide Existing Data, Not Run Business Logic

Predicates can be called frequently and sit on the observation creation path. Therefore, avoid:

- Querying a database to decide whether to record an observation.
- Calling HTTP services or caches from inside a predicate.
- Reading request bodies or parsing large payloads.
- Performing CPU-intensive computations.
- Relying on uncontrolled mutable state that makes policies unpredictable.

If a decision depends on a business attribute, prepare that attribute where the observation is created and read only the existing value. Prefer observation names and stable context types or fields.

## 6. Allowlists and Denylists for Observations

There are two common approaches to defining a policy:

| Approach | Idea | Best Suited When |
| --- | --- | --- |
| Denylist | Allow by default, exclude specific names | The application needs to keep most instrumentations and drop only a few noisy operations. |
| Allowlist | Reject by default, allow only selected names | An environment or pipeline requires only a very small set of observations. |

Denylist example:

```java
Set<String> excluded = Set.of(
        "internal.cache.refresh",
        "internal.scheduler.heartbeat"
);

registry.observationConfig().observationPredicate(
        (name, context) -> !excluded.contains(name));
```

Allowlist example:

```java
Set<String> included = Set.of(
        "shop.order.process",
        "shop.payment.authorize",
        "http.server.requests"
);

registry.observationConfig().observationPredicate(
        (name, context) -> included.contains(name));
```

Allowlists require careful maintenance. When new instrumentation is added, its observations will be dropped until added to the list. This can silently cause missing telemetry without triggering business errors.

## 7. Distinguishing ObservationPredicate, ObservationFilter, and MeterFilter

These three extension points sit at different layers:

| Mechanism | Question It Answers | Effect |
| --- | --- | --- |
| `ObservationPredicate` | Should this observation be created? | Allows or skips the entire observation before handlers process it. |
| `ObservationFilter` | How should an observation's context be normalized or enriched? | Transforms the context of an accepted observation. |
| `MeterFilter` | Which meters are registered or how are they adjusted? | Filters, rewrites IDs, or configures meters within a `MeterRegistry`. |

Examples:

- To completely drop the `internal.poller.refresh` observation from all handlers: use `ObservationPredicate`.
- To normalize or add information to an observation's context: use `ObservationFilter`.
- To drop only an unwanted meter name from a Prometheus registry while keeping the observation for tracing: consider `MeterFilter`.

`ObservationPredicate` operates at the Observation layer, so it can prevent both metrics handlers and tracing handlers from receiving the observation. `MeterFilter` affects only its target meter registry; it does not prevent a tracing handler from creating spans.

Do not use predicates to solve every cardinality issue. If an observation is still needed for traces while metrics should omit certain series, control low-cardinality key-values or use an appropriate `MeterFilter`.

## 8. Impact on Metrics and Tracing

A single observation can be handled by multiple handlers. For example, one HTTP observation can create a timer in Micrometer and a span in a tracing bridge. If a predicate returns `false`, the observation is skipped at the shared layer; consequently, neither metrics nor traces attached to that observation are produced.

This distinction matters when designing policies:

- If an operation needs no telemetry at all, a predicate is the right choice.
- If traces are still needed without meters, keep the observation and filter at the metrics layer.
- If you only want trace sampling, use the tracing exporter/SDK sampling mechanism instead of dropping the observation globally.
- If you only want to drop a meter due to cardinality or naming, use meter filters and proper tag conventions.

Additionally, meters created directly via `Counter`, `Timer`, or `@Timed` aspects may bypass the Observation API altogether. `ObservationPredicate` is not a global filter for every meter in an application; it governs only observations created through the corresponding registry.

## 9. Predicates Are Not a Tool to Fix Tags or Reduce Cardinality After Meter Creation

A predicate decides whether an observation is accepted. It does not rename observations, normalize tags, or remove previously registered meters.

If the issue is a tag with too many values, review:

- Low-cardinality key-values used to generate metrics.
- The observation convention producing names and tags.
- `ObservationFilter` if context normalization is needed.
- `MeterFilter` if meters need to be blocked or reshaped at the registry.

For example, do not drop the entire `http.server.requests` observation just because a `route` tag contains dynamic IDs. Fix the URI template or convention so routes normalize to `/orders/{id}`. That preserves useful request metrics without creating a series per order ID.

## 10. Observation Names Must Be Stable

Predicates typically match on observation names. If names are built dynamically from user IDs, order IDs, or full URLs, policies become hard to maintain and can introduce unnecessary overhead.

Use names representing the operation type:

- `shop.order.process`
- `shop.payment.authorize`
- `shop.inventory.reserve`
- `internal.cache.refresh`

Avoid:

- `shop.order.123456.process`
- `shop.user.alice@example.com.lookup`
- `http://host/orders/123456`

Stable names keep predicates readable, testable, and independent of per-request data.

## 11. Testing Predicates in Isolation

You can test policies using an `ObservationRegistry` and a handler counting received events:

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;
import io.micrometer.observation.ObservationRegistry;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class ObservationPredicateTest {
    @Test
    void rejectsInternalObservationAndKeepsBusinessObservation() {
        AtomicInteger started = new AtomicInteger();
        AtomicInteger stopped = new AtomicInteger();

        ObservationRegistry registry = ObservationRegistry.create();
        registry.observationConfig()
                .observationPredicate((name, context) ->
                        !name.startsWith("internal."))
                .observationHandler(new ObservationHandler<Observation.Context>() {
                    @Override
                    public boolean supportsContext(Observation.Context context) {
                        return true;
                    }

                    @Override
                    public void onStart(Observation.Context context) {
                        started.incrementAndGet();
                    }

                    @Override
                    public void onStop(Observation.Context context) {
                        stopped.incrementAndGet();
                    }
                });

        Observation.createNotStarted("shop.order.process", registry)
                .start().stop();
        Observation.createNotStarted("internal.cache.refresh", registry)
                .start().stop();

        assertThat(started).hasValue(1);
        assertThat(stopped).hasValue(1);
    }
}
```

This test verifies that the business observation is processed by the handler while the `internal.` observation is skipped. You can add assertions for `onError` if you want to verify error handling on accepted observations.

### 11.1. Testing Predicates with Context

If a predicate inspects context types or custom attributes, construct a context matching what real instrumentation supplies. Tests should verify:

- The context is present when the predicate is invoked.
- Null values or missing fields are handled safely.
- The predicate does not depend on handler ordering or unstable mutable state.
- Observations outside the policy scope remain accepted.

Do not test only the rejection case. A faulty predicate can drop all observations and cause widespread telemetry loss.

## 12. Configuring Multiple Policies While Keeping Them Manageable

When you have multiple rules, group them into a clearly named predicate or small helper methods:

```java
private boolean isAllowedObservation(String name) {
    return !name.startsWith("internal.housekeeping.")
            && !name.equals("internal.scheduler.heartbeat");
}

@Bean
ObservationRegistryCustomizer<ObservationRegistry> observationPolicy() {
    return registry -> registry.observationConfig()
            .observationPredicate((name, context) ->
                    isAllowedObservation(name));
}
```

If registering multiple separate predicates, verify the combination semantics of your Micrometer version. To avoid surprises, consolidate policies into a single function and write tests for edge cases.

Do not store exclusion lists in mutable configurations modified concurrently while requests are running unless dynamic policies are genuinely required. Immutable policies initialized at startup are more predictable and avoid race conditions.

## 13. Common Mistakes

- **Confusing predicates with meter filters:** predicates drop observations at the shared layer; meter filters affect only the metrics registry.
- **Rejecting observations too broadly:** an overly broad prefix or incorrect allowlist can drop both metrics and tracing.
- **Using dynamic names:** policies become unstable and difficult to manage.
- **Reading uninitialized context fields:** predicates run before instrumentation finishes adding later attributes.
- **Performing I/O inside a predicate:** adds latency and introduces unnecessary external dependencies.
- **Assuming predicates delete existing meters:** predicates affect only observations created after the policy takes effect.
- **Using predicates to fix tag cardinality:** fix conventions/tags or use `MeterFilter` at the registry layer instead.
- **Assuming every meter is governed by predicates:** meters registered directly outside the Observation API remain unaffected.
- **Testing only rejected cases:** misses bugs where a predicate accidentally blocks valid observations.
- **Using a predicate when trying to drop only traces:** predicates can suppress metrics handlers too; use sampling at the tracing layer if that is the goal.

## 14. ObservationPredicate Implementation Checklist

- [ ] Clearly identify the groups of observations to allow or reject.
- [ ] Use stable, convention-compliant observation names.
- [ ] Configure the predicate on the intended `ObservationRegistry`.
- [ ] In Spring Boot, register an `ObservationRegistryCustomizer` matching your version.
- [ ] Read only context fields already populated when the predicate executes.
- [ ] Keep predicates pure, fast, I/O-free, and side-effect-free.
- [ ] Assess impacts on metrics, tracing, and other handlers.
- [ ] Use `ObservationFilter` to transform contexts and `MeterFilter` to filter meters.
- [ ] Do not use predicates as a substitute for tag/cardinality normalization.
- [ ] Test both accepted and rejected observations.
- [ ] Verify direct non-Observation instrumentations continue behaving as intended.
- [ ] Register policies before the application starts creating observations.

`ObservationPredicate` is the decision gate at the Observation layer: it either lets an operation enter the telemetry pipeline or turns it into a no-op. Use predicates for intentional include/exclude policies with stable names and fast checks; use filters at the appropriate layer when the goal is simply modifying context or controlling meters. Always test both allowed and excluded branches, since an overly broad predicate can silently wipe out both metrics and traces for critical operations.
