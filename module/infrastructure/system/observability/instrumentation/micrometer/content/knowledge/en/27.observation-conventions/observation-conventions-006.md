# Precedence Order Between Custom, Global, and Default Conventions

Micrometer Observation lets instrumentation define how an Observation is named and how its associated key-values are generated via `ObservationConvention`. A library can provide a default convention out of the box; an application can also pass a custom convention for an individual Observation creation call or register a shared convention on `ObservationRegistry`.

When multiple conventions are applicable, Micrometer selects exactly one convention according to this precedence order:

1. **Custom convention** passed directly when creating the Observation.
2. **Global convention** registered on `ObservationRegistry` whose `supportsContext(context)` returns `true`.
3. **Default convention** provided by instrumentation, used when no matching custom or global convention exists.

These three levels are not merged automatically. The selected convention is responsible for supplying the Observation's name, contextual name, and key-values. If you need to add common key-values to every Observation regardless of which convention wins, use an `ObservationFilter`.

## 1. What Does ObservationConvention Define?

`ObservationConvention<T>` describes how to produce names and key-values based on a specific `Observation.Context`. Commonly implemented methods include:

| Method | Role |
|---|---|
| `getName()` | Stable Observation name, typically used as the metric or span name |
| `getContextualName(context)` | Name describing the specific operation in context, useful for tracing |
| `getLowCardinalityKeyValues(context)` | Key-values with a bounded number of values, suited for metric tags |
| `getHighCardinalityKeyValues(context)` | Key-values that may have many distinct values, typically useful for traces |
| `supportsContext(context)` | Determines whether the convention applies to this context type |

A convention can supply default names and tags for instrumentation. An application can change naming or classification rules without modifying business execution code.

For example, a tax library might provide an Observation named `tax.calculate`, a low-cardinality key `tax.type`, and a high-cardinality key `tax.user.id`. The application can keep the name while adding an environment tag or altering how tax types are represented.

## 2. Three Convention Levels and Selection Order

Micrometer selects a convention according to this rule:

| Order | Convention Type | Where Configured | Scope |
|---:|---|---|---|
| 1 | Custom `ObservationConvention` | Passed directly to the Observation creation call or instrumentation builder API | A specific instrumentation or creation call |
| 2 | `GlobalObservationConvention` | `ObservationRegistry.observationConfig().observationConvention(...)` | Every Observation with a matching context in the registry |
| 3 | Default `ObservationConvention` | Passed as a fallback by the library or instrumentation | Used only when the preceding two levels do not apply |

Decision flow:

~~~text
Was a custom convention passed directly?
    Yes -> Use custom convention
    No
      |
      v
Does a GlobalObservationConvention support the context?
    Yes -> Use the first matching global convention
    No
      |
      v
Use instrumentation's default convention
~~~

A custom convention beats a global convention even if the global convention was registered on the registry earlier. A global convention beats the default convention if `supportsContext(context)` returns `true`. The default convention serves strictly as a fallback.

## 3. Context Is the Basis for Convention Selection

A convention is not chosen solely by class name or metric name. Micrometer passes `Observation.Context` to `supportsContext` to determine whether the convention applies.

Create a dedicated context for a tax calculation operation:

~~~java
import io.micrometer.observation.Observation;

final class TaxContext extends Observation.Context {
    private final String taxType;
    private final String userId;

    TaxContext(String taxType, String userId) {
        this.taxType = taxType;
        this.userId = userId;
    }

    String getTaxType() {
        return taxType;
    }

    String getUserId() {
        return userId;
    }
}
~~~

The context carries the data that conventions need to generate key-values. For example, `taxType` has a bounded value set such as `income`, `vat`, `service`; `userId` can have a very large number of values.

When registering a global convention, `supportsContext` can check the context type:

~~~java
return context instanceof TaxContext;
~~~

This prevents the tax convention from mistakenly applying to HTTP, database, or other instrumentation contexts.

## 4. Default Convention Provided by Instrumentation

Instrumentation should provide a default convention so users do not have to configure every Observation manually. The default convention defines a stable name and basic key-values meaningful to the instrumentation.

~~~java
import io.micrometer.common.KeyValue;
import io.micrometer.common.KeyValues;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationConvention;

interface TaxObservationConvention
        extends ObservationConvention<TaxContext> {

    @Override
    default boolean supportsContext(Observation.Context context) {
        return context instanceof TaxContext;
    }
}

class DefaultTaxObservationConvention
        implements TaxObservationConvention {

    @Override
    public String getName() {
        return "tax.calculate";
    }

    @Override
    public String getContextualName(TaxContext context) {
        return "calculate tax";
    }

    @Override
    public KeyValues getLowCardinalityKeyValues(TaxContext context) {
        return KeyValues.of(
                KeyValue.of("tax.type", context.getTaxType())
        );
    }

    @Override
    public KeyValues getHighCardinalityKeyValues(TaxContext context) {
        return KeyValues.of(
                KeyValue.of("tax.user.id", context.getUserId())
        );
    }
}
~~~

The default convention is typically created by the instrumentation library and passed when starting the Observation. Applications can use it as-is or replace it with their own convention.

Maintaining a sensible default convention is important: if an application registers neither a custom nor a global convention, instrumentation still produces Observations with consistent names and key-values.

## 5. Registering a GlobalObservationConvention on ObservationRegistry

`GlobalObservationConvention<T>` is a shared convention. It is registered in the registry configuration and is selected only when `supportsContext` matches.

~~~java
import io.micrometer.common.KeyValue;
import io.micrometer.common.KeyValues;
import io.micrometer.observation.GlobalObservationConvention;
import io.micrometer.observation.Observation;

final class GlobalTaxObservationConvention
        implements GlobalObservationConvention<TaxContext> {

    @Override
    public boolean supportsContext(Observation.Context context) {
        return context instanceof TaxContext;
    }

    @Override
    public String getName() {
        return "tax.calculate.global";
    }

    @Override
    public KeyValues getLowCardinalityKeyValues(TaxContext context) {
        return KeyValues.of(
                KeyValue.of("tax.type", context.getTaxType()),
                KeyValue.of("application", "billing")
        );
    }
}
~~~

Registering the convention:

~~~java
ObservationRegistry observationRegistry = ObservationRegistry.create();

observationRegistry.observationConfig()
        .observationConvention(new GlobalTaxObservationConvention());
~~~

A global convention applies to every instrumentation using this registry that creates a context supported by the convention. It provides a way to share a naming/tagging policy across multiple components without passing the same convention object at every call site.

Do not register a global convention whose `supportsContext` returns `true` for every context if it was only designed for one type of Observation. An overly broad convention can override default conventions of unrelated instrumentations.

## 6. Directly Passed Custom Convention Has Highest Precedence

A custom convention is passed directly when creating an Observation:

~~~java
Observation.createNotStarted(
        customConvention,
        defaultConvention,
        () -> context,
        observationRegistry
).observe(this::calculateInterest);
~~~

If `customConvention` is non-null, Micrometer uses it immediately. The registry does not search for a global convention for this call, and the default convention is not chosen either.

Example of a custom convention extending the default to preserve standard tags while adding or adjusting values:

~~~java
final class CustomTaxObservationConvention
        extends DefaultTaxObservationConvention {

    @Override
    public String getName() {
        return "billing.tax.calculate";
    }

    @Override
    public KeyValues getLowCardinalityKeyValues(TaxContext context) {
        return super.getLowCardinalityKeyValues(context)
                .and(KeyValue.of("channel", "online"));
    }
}
~~~

Extending the default convention lets you reuse existing key-values. If a custom convention implements the interface directly and returns a fresh set of key-values, it is responsible for supplying all key-values expected by the instrumentation.

## 7. Demonstrating All Three Levels in One Flow

Create a registry with a global convention, then create Observations with different configurations:

~~~java
ObservationRegistry registry = ObservationRegistry.create();
registry.observationConfig()
        .observationConvention(new GlobalTaxObservationConvention());

TaxContext context = new TaxContext("income", "user-123");
DefaultTaxObservationConvention defaultConvention =
        new DefaultTaxObservationConvention();

// No custom passed: global convention is selected.
Observation.createNotStarted(
        null,
        defaultConvention,
        () -> context,
        registry
).observe(this::calculateInterest);

// Custom passed: custom convention beats global convention.
Observation.createNotStarted(
        new CustomTaxObservationConvention(),
        defaultConvention,
        () -> context,
        registry
).observe(this::calculateInterest);
~~~

If the registry has no matching global convention, the first call uses `DefaultTaxObservationConvention`. When a global convention is registered and supports `TaxContext`, the first call uses the global convention. The second call always uses the custom convention.

## 8. When Multiple GlobalObservationConventions Support the Same Context

A registry can hold multiple global conventions. When searching for a matching convention, Micrometer scans the registered list and selects the first convention whose `supportsContext(context)` returns `true`.

This means two conventions with overlapping support conditions can make the outcome depend on registration order:

~~~java
registry.observationConfig()
        .observationConvention(new SpecificTaxConvention())
        .observationConvention(new GeneralBusinessConvention());
~~~

If both support `TaxContext`, `SpecificTaxConvention` is chosen first because it was registered earlier. Design `supportsContext` specifically enough so conventions do not compete for the same context type.

A manageable strategy is:

- Specialized global conventions check a concrete context class or interface.
- Shared global conventions for a family of contexts check a marker interface.
- Do not register a broad convention ahead of specialized conventions if it would match all contexts.

A directly passed custom convention still beats every global convention, regardless of registration order.

## 9. Conventions Are Not Merged Automatically

Suppose:

- The default convention adds `tax.type`.
- The global convention adds `application`.
- The custom convention adds `channel`.

There is no rule that automatically produces a result containing all three key-values. Only one convention is selected, and that convention's key-value set is used for the Observation.

If the custom convention returns only `channel`, key-values from the global and default conventions are not automatically retained. To combine them, do so explicitly:

1. Extend the default convention and append key-values.
2. Delegate to another convention and merge `KeyValues`.
3. Use an `ObservationFilter` for key-values that must be added regardless of which convention is selected.

Choose the composition strategy according to purpose. Conventions govern the identity and key-value set of an Observation type; filters suit registry-wide shared data.

## 10. Using ObservationFilter for Shared Key-Values

`ObservationFilter` is invoked when the Observation stops, before handlers process the `onStop` event. A filter receives the current context, can add or remove key-values, and returns the context.

For example, adding `cloud.zone` to low cardinality and `cloud.instance.id` to high cardinality for every Observation:

~~~java
import io.micrometer.common.KeyValue;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationFilter;

final class CloudObservationFilter implements ObservationFilter {
    @Override
    public Observation.Context map(Observation.Context context) {
        context.addLowCardinalityKeyValue(
                KeyValue.of("cloud.zone", "ap-southeast-1a")
        );
        context.addHighCardinalityKeyValue(
                KeyValue.of("cloud.instance.id", "instance-42")
        );
        return context;
    }
}
~~~

Registration:

~~~java
registry.observationConfig()
        .observationFilter(new CloudObservationFilter());
~~~

The filter is applied regardless of whether a custom, global, or default convention was selected. This is the core distinction: conventions are chosen by precedence order, while filters are an additional transformation step on the context.

If you need to add a common tag to all Observations, a filter is usually more suitable than creating an overly broad `GlobalObservationConvention`.

## 11. Low Cardinality and High Cardinality Must Still Stay Separate

A convention can supply two groups of key-values:

| Group | Characteristics | Examples | Used in Metrics |
|---|---|---|---|
| Low cardinality | Bounded, limited set of values | `tax.type=income`, `channel=online`, `cloud.zone=ap-southeast-1a` | Yes |
| High cardinality | Potentially very many distinct values | `tax.user.id=user-123`, `request.id=...`, `cloud.instance.id=...` | Excluded from meter tags by `DefaultMeterObservationHandler` |

`DefaultMeterObservationHandler` uses low-cardinality key-values to create metric tags. High-cardinality key-values are omitted from metrics because they can cause time series counts to grow dramatically. Tracing handlers can use high-cardinality values for span attributes.

Do not move user IDs, order IDs, session IDs, or request IDs into low cardinality merely to see them in metrics. If lookup by identifier is needed, use traces or logs.

## 12. ObservationFilter and Conventions Have Different Roles

| Component | What It Decides | Timing |
|---|---|---|
| Custom convention | Name and key-values for a specific Observation creation | When creating the Observation |
| Global convention | Shared convention for matching contexts | When creating the Observation |
| Default convention | Fallback provided by instrumentation | When creating the Observation |
| `ObservationFilter` | Modifies context, adds/removes shared key-values | When Observation stops, before handler `onStop` |
| `ObservationPredicate` | Permits or skips the Observation | When creating the Observation |

Do not use `ObservationFilter` to replace convention selection when the goal is renaming an Observation for a specific instrumentation type. Renaming belongs in a convention. Do not use a global convention to add the same tag across every context type; a filter is more appropriate.

## 13. ObservationPredicate Is Not a Convention Level

`ObservationPredicate` decides whether a real Observation is created or turned into a no-op. A predicate can inspect the name or context:

~~~java
registry.observationConfig()
        .observationPredicate((name, context) ->
                !"internal.noisy.operation".equals(name)
        );
~~~

A predicate does not choose between custom, global, and default conventions. It is a control step determining whether the Observation is enabled. If the predicate rejects it, handlers will not record metrics or traces for that no-op Observation.

When debugging a missing metric, check all of the following:

- Which convention was selected and what final Observation name was produced.
- Whether a predicate rejected that name or context.
- Whether the required handler is registered on the registry.
- Whether the Observation started and stopped properly through its lifecycle.

## 14. Overall Processing Order

The flow of creating and completing an Observation can be understood as follows:

~~~text
Instrumentation creates Context
        |
        v
Select Convention
  1. Directly passed Custom
  2. First Global supporting Context
  3. Default fallback
        |
        v
Predicate checks whether Observation is enabled?
        |
        +---- No ----> No-op Observation
        |
        v
Observation start / scope / event / error
        |
        v
Observation stop
        |
        v
ObservationFilter transforms Context
        |
        v
ObservationHandler processes onStop
        |
        v
Metrics / Tracing / Logging
~~~

Conventions define the Observation's baseline metadata; predicates control enablement; filters enrich or adjust the context; handlers consume the context for their own outputs.

## 15. Integration with ObservationDocumentation

Instrumentation can use `ObservationDocumentation` to declare documented names and key-name lists. A documentation enum typically provides:

- The Observation prefix.
- The contextual name.
- Low-cardinality key names.
- High-cardinality key names.
- The default convention class.

When creating an Observation via documentation, instrumentation passes a custom convention if present along with the corresponding default convention. Micrometer still applies the same precedence order: custom, matching global, then default.

Documentation helps standardize key names and generate instrumentation docs. It does not alter convention precedence rules.

## 16. Testing Precedence Order with SimpleMeterRegistry

You can register `DefaultMeterObservationHandler` to observe the name and low-cardinality tags created as a Timer:

~~~java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import io.micrometer.observation.DefaultMeterObservationHandler;

SimpleMeterRegistry meters = new SimpleMeterRegistry();
ObservationRegistry observations = ObservationRegistry.create();
observations.observationConfig()
        .observationHandler(new DefaultMeterObservationHandler(meters));
~~~

Testing fallback:

~~~java
Observation.createNotStarted(
        null,
        new DefaultTaxObservationConvention(),
        () -> new TaxContext("income", "user-123"),
        observations
).observe(() -> {});

assertThat(meters.find("tax.calculate").timer()).isNotNull();
~~~

Testing global override:

~~~java
observations.observationConfig()
        .observationConvention(new GlobalTaxObservationConvention());

Observation.createNotStarted(
        null,
        new DefaultTaxObservationConvention(),
        () -> new TaxContext("income", "user-123"),
        observations
).observe(() -> {});

assertThat(meters.find("tax.calculate.global").timer()).isNotNull();
~~~

Testing custom override:

~~~java
Observation.createNotStarted(
        new CustomTaxObservationConvention(),
        new DefaultTaxObservationConvention(),
        () -> new TaxContext("income", "user-123"),
        observations
).observe(() -> {});

assertThat(meters.find("billing.tax.calculate").timer()).isNotNull();
~~~

In real tests, create a fresh `ObservationRegistry` and `MeterRegistry` per test case so meters registered by earlier runs do not skew results. Also verify that low-cardinality tags are chosen properly and high-cardinality key-values do not become metric tags.

## 17. Testing Multiple Global Conventions

If multiple global conventions can support the same context, test registration order:

~~~java
ObservationRegistry registry = ObservationRegistry.create();
SimpleMeterRegistry meters = new SimpleMeterRegistry();
registry.observationConfig()
        .observationHandler(new DefaultMeterObservationHandler(meters))
        .observationConvention(new SpecificTaxConvention())
        .observationConvention(new GeneralBusinessConvention());
~~~

Create an Observation with `TaxContext` and verify the name supplied by `SpecificTaxConvention`. Reverse the registration order in another test to confirm the first matching convention is chosen under the current setup.

This is why `supportsContext` should be designed without overlaps. If registration order is uncontrolled, a broad convention can accidentally shadow a specialized one.

## 18. Common Mistakes

**Assuming a global convention always beats a custom convention.** A directly passed custom convention has the highest precedence.

**Assuming the default convention is merged with the global convention.** When a global convention matches, it replaces the default for that creation. To keep default key-values, extend or delegate.

**Registering multiple global conventions with overly broad `supportsContext`.** The first matching convention wins. Narrow support conditions and control registration order.

**Using `GlobalObservationConvention` to add a tag to every Observation.** If you only need to append shared key-values, use an `ObservationFilter`.

**Putting user IDs in low-cardinality keys.** User IDs have high cardinality; keep them in high cardinality for tracing or use logs.

**Assuming high-cardinality key-values are always exported as metric tags.** `DefaultMeterObservationHandler` uses only low-cardinality values for meters.

**Using a Predicate to swap conventions.** A predicate only decides whether the Observation is enabled; it does not alter names or key-values.

**Omitting the context when the convention needs a contextual name.** The convention must receive the proper context type to generate contextual names and key-values.

**Renaming an Observation inside a filter.** Naming belongs in conventions; filters are for context and key-value transformations.

## 19. Checklist for Selecting and Configuring Conventions

Before introducing conventions into an application, verify:

- [ ] Instrumentation has a default convention with stable names and key-values.
- [ ] Custom conventions are passed only when a specific override is needed for that instrumentation.
- [ ] Global conventions are registered on the intended `ObservationRegistry`.
- [ ] `supportsContext` checks the exact target context type.
- [ ] Precedence order (custom > matching global > default) is clearly understood.
- [ ] Multiple global conventions do not have unintended overlapping support conditions.
- [ ] When a custom convention needs to preserve default tags, it extends or delegates properly.
- [ ] Shared key-values are added through `ObservationFilter`.
- [ ] Low-cardinality values have a bounded value set.
- [ ] High-cardinality values are excluded from metric tags.
- [ ] `ObservationPredicate` is used strictly to enable/disable Observations.
- [ ] Tests verify names, tags, and which convention was selected.

## 20. Conclusion

Micrometer selects exactly one `ObservationConvention` for each Observation. A directly passed custom convention has the highest precedence; otherwise, the registry selects the first `GlobalObservationConvention` supporting the context; if no matching global convention is found, instrumentation falls back to its default convention.

The three conventions do not merge automatically. To retain default key-values during a custom override, extend or delegate. To attach key-values to every Observation regardless of the chosen convention, use an `ObservationFilter`. Keeping low-cardinality values for metrics, high-cardinality values for tracing, and designing specific `supportsContext` checks makes conventions predictable, consistent, and free from uncontrolled cardinality growth.

## References

- [Micrometer – Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html)
- [Micrometer – ObservationConvention API](https://javadoc.io/doc/io.micrometer/micrometer-observation/latest/io/micrometer/observation/ObservationConvention.html)
- [Micrometer – GlobalObservationConvention API](https://javadoc.io/doc/io.micrometer/micrometer-observation/latest/io/micrometer/observation/GlobalObservationConvention.html)
- [Micrometer – ObservationRegistry API](https://javadoc.io/doc/io.micrometer/micrometer-observation/latest/io/micrometer/observation/ObservationRegistry.html)
