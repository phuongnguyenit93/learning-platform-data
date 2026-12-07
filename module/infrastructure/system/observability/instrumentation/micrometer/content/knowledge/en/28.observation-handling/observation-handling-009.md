# ObservationDocumentation to Catalog Observations and Data Keys

In a library or application with many instrumentation points, Observation names and data keys easily end up scattered across services, conventions, and handlers. When one team renames a tag or adds an attribute, documentation can drift away from the running code.

Micrometer provides **ObservationDocumentation** to describe instrumentation directly in source code. Typically, this interface is implemented as an **enum**: each enum constant represents one Observation type; enum methods describe the technical name, human-readable contextual name, default convention, tag prefix, lists of low/high-cardinality keys, and possible emitted events.

This catalog serves two roles: it provides structured metadata for readers and documentation generators, and offers convenience factory methods to create or start Observations following the declared conventions. It does not create metrics or spans by itself; conventions and `ObservationHandler`s remain responsible for producing metadata and handling the lifecycle.

## 1. What Problem Does ObservationDocumentation Solve?

An instrumentation can be invoked in many places. If every call site writes string names and tags manually, common mistakes include:

- The same operation uses different observation names in different places.
- A tag is renamed in a convention, yet tests or docs still reference the old name.
- A bounded-value key is accidentally classified as high cardinality, or vice versa.
- Multiple Observation types share a name while having different tag sets, causing conflicts in the metrics backend.
- Library consumers do not know which Observations exist, which tags they carry, or which events can appear.

`ObservationDocumentation` centralizes these contracts in one place. The Micrometer Docs Generator tool can scan enums implementing `ObservationDocumentation` and generate Asciidoctor documentation, keeping instrumentation docs aligned with code.

A catalog typically contains:

| Component | Described content |
|---|---|
| Enum constant | One Observation type, e.g. `PROCESS_CHECKOUT` or `REFUND` |
| Observation name | Stable technical name used for metrics/tracing |
| Contextual name | More readable name for spans or observation context |
| Prefix | Required prefix for tag keys in this Observation type |
| Default convention | Default convention class providing name and key-values |
| Low-cardinality keys | Keys with finite value sets usable as meter tags |
| High-cardinality keys | Keys with unbounded value sets, typically for tracing |
| Events | `Observation.Event` values the instrumentation can emit |

## 2. Organizing the Catalog as an Enum

`ObservationDocumentation` is usually implemented as an enum. Each enum constant represents an observation type with its own lifecycle.

For example, an e-commerce system can describe two operations:

- `PROCESS_CHECKOUT`: processing a checkout attempt.
- `REFUND_PAYMENT`: refunding a transaction.

~~~java
import io.micrometer.observation.docs.ObservationDocumentation;

public enum CommerceObservationDocumentation
        implements ObservationDocumentation {

    /**
     * Observation wrapping the checkout processing of an order.
     */
    PROCESS_CHECKOUT {
        // Metadata is declared in the following sections.
    },

    /**
     * Observation wrapping the refund process of a transaction.
     */
    REFUND_PAYMENT {
        // Metadata specific to the refund operation.
    }
}
~~~

Each enum constant can supply a distinct set of metadata. This helps when two operations have different low-cardinality or high-cardinality tags. Separate them into distinct enum constants if they are two semantically different operations, even if they belong to the same service.

Do not create an enum constant per request or per tag value. The catalog describes stable instrumentation types, while concrete values are supplied via the context at Observation runtime.

## 3. Important Methods of ObservationDocumentation

The interface methods describe metadata and provide Observation factories:

| Method | Role |
|---|---|
| `getName()` | Default technical name, e.g. metric name |
| `getContextualName()` | More readable name, often used as span name |
| `getPrefix()` | Required prefix for tag keys of this Observation type |
| `getDefaultConvention()` | Default convention class providing name and key-values |
| `getLowCardinalityKeyNames()` | Array of low-cardinality `KeyName`s |
| `getHighCardinalityKeyNames()` | Array of high-cardinality `KeyName`s |
| `getEvents()` | Array of `Observation.Event` values the Observation may emit |
| `observation(...)` | Creates a not-started Observation |
| `start(...)` | Creates and starts an Observation |

Key and event arrays can be left empty if the Observation type does not need them. The interface provides shared empty constants such as `EMPTY` and `EMPTY_EVENT_NAMES` for default implementations.

### Technical name and contextual name

The technical name is the stable identifier backends use to recognize the Observation type. The contextual name is a more human-readable name for a specific context.

Example:

- Technical name: `commerce.checkout`
- Contextual name: `checkout order`

Either place can define the names: the `ObservationDocumentation` enum or the default `ObservationConvention`. If the default convention already provides `getName()` and `getContextualName()`, do not duplicate or override those same values in the enum. Pick one canonical source to avoid conflicting configurations.

### Prefix

`getPrefix()` declares the required prefix for tag keys of this Observation type. For example, prefix `commerce.checkout` indicates related keys use forms like `commerce.checkout.payment.method` or `commerce.checkout.channel`.

Prefix is descriptive convention metadata. It does not automatically prepend strings to tag keys at runtime. Conventions must still emit `KeyValue`s with keys carrying the proper prefix.

## 4. Declaring KeyName for Low and High Cardinality

`KeyName` resides in package `io.micrometer.common.docs`. Each key should be an enum constant implementing `KeyName`, rather than scattering raw strings in multiple places. With Micrometer Docs Generator, `KeyName` enums should be declared nested inside the enum implementing `ObservationDocumentation`; `getLowCardinalityKeyNames()` and `getHighCardinalityKeyNames()` return `values()` from those nested enums.

`KeyName` provides useful methods:

- `asString()`: the actual key name.
- `isRequired()`: indicates whether the key must appear in instrumentation.
- `withValue(value)`: creates a `KeyValue` with the defined key name.
- `withValue(value, validator)`: creates a `KeyValue` and checks the value against a validator.

Example nested enum declaration inside `CheckoutObservationDocumentation`:

~~~java
import io.micrometer.common.docs.KeyName;

enum LowCardinalityKeyNames implements KeyName {

    /**
     * Payment method: card, bank, or wallet.
     */
    PAYMENT_METHOD {
        @Override
        public String asString() {
            return "commerce.checkout.payment.method";
        }

        @Override
        public boolean isRequired() {
            return true;
        }
    },

    /**
     * Channel starting the checkout: web, mobile, or store.
     */
    CHANNEL {
        @Override
        public String asString() {
            return "commerce.checkout.channel";
        }
    }
}
~~~

Payment method and channel have controlled value sets, fitting low cardinality. With `DefaultMeterObservationHandler`, low-cardinality key-values become meter tags.

Example high-cardinality key:

~~~java
enum HighCardinalityKeyNames implements KeyName {

    /**
     * Order ID currently being checked out.
     */
    ORDER_ID {
        @Override
        public String asString() {
            return "commerce.checkout.order.id";
        }
    }
}
~~~

Order ID changes with every order, so it can produce a huge number of values. It can be useful as a span attribute to look up a specific transaction; it should not become a meter tag. High-cardinality key-values do not automatically become log fields. Never put tokens, payment credentials, or personal data into traces merely because they are categorized as high cardinality.

## 5. Defining Event Names

An Observation can emit events to represent notable lifecycle milestones, such as retry, cache miss, or fallback. Unlike tag keys, `getEvents()` returns `Observation.Event[]` values; therefore, the event enum implements `Observation.Event` and provides `getName()`:

~~~java
import io.micrometer.observation.Observation;

enum Events implements Observation.Event {

    /**
     * Checkout had to retry a processing step.
     */
    RETRY {
        @Override
        public String getName() {
            return "commerce.checkout.retry";
        }
    },

    /**
     * Checkout used a fallback payment option.
     */
    PAYMENT_FALLBACK {
        @Override
        public String getName() {
            return "commerce.checkout.payment.fallback";
        }
    }
}
~~~

The `Events` enum is also declared nested inside `CheckoutObservationDocumentation` so the catalog and event names stay in one place. Event names should be stable and low cardinality. If an event needs variable data, place that into contextual names or event metadata per your Micrometer version's API instead of creating a new event name per value.

When emitting an event, use the declared constant:

~~~java
observation.event(
    CheckoutObservationDocumentation.Events.RETRY
);
~~~

The catalog documents valid event names, while calling `event()` actually emits the signal to `ObservationHandler`s.

## 6. Combining the Catalog and Default Convention

Conventions translate contexts into technical names, contextual names, and key-values. `ObservationDocumentation` can point to the default convention class via `getDefaultConvention()`.

Example context:

~~~java
import io.micrometer.observation.Observation;

public final class CheckoutContext extends Observation.Context {

    private final String paymentMethod;
    private final String channel;
    private final String orderId;

    public CheckoutContext(
            String paymentMethod,
            String channel,
            String orderId) {
        this.paymentMethod = paymentMethod;
        this.channel = channel;
        this.orderId = orderId;
    }

    public String paymentMethod() {
        return paymentMethod;
    }

    public String channel() {
        return channel;
    }

    public String orderId() {
        return orderId;
    }
}
~~~

Default convention:

~~~java
import io.micrometer.common.KeyValues;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationConvention;

public final class DefaultCheckoutObservationConvention
        implements ObservationConvention<CheckoutContext> {

    @Override
    public boolean supportsContext(Observation.Context context) {
        return context instanceof CheckoutContext;
    }

    @Override
    public String getName() {
        return "commerce.checkout";
    }

    @Override
    public String getContextualName(CheckoutContext context) {
        return "checkout order";
    }

    @Override
    public KeyValues getLowCardinalityKeyValues(CheckoutContext context) {
        return KeyValues.of(
            CheckoutObservationDocumentation.LowCardinalityKeyNames.PAYMENT_METHOD
                .withValue(context.paymentMethod()),
            CheckoutObservationDocumentation.LowCardinalityKeyNames.CHANNEL
                .withValue(context.channel())
        );
    }

    @Override
    public KeyValues getHighCardinalityKeyValues(CheckoutContext context) {
        return KeyValues.of(
            CheckoutObservationDocumentation.HighCardinalityKeyNames.ORDER_ID
                .withValue(context.orderId())
        );
    }
}
~~~

The convention uses `KeyName.withValue()` instead of repeating key strings. As a result, key names in the catalog and key names emitted at runtime share a single source of declaration.

Complete `ObservationDocumentation` enum:

~~~java
import io.micrometer.common.docs.KeyName;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationConvention;
import io.micrometer.observation.docs.ObservationDocumentation;

public enum CheckoutObservationDocumentation
        implements ObservationDocumentation {

    /**
     * Observation wrapping a checkout execution.
     */
    PROCESS_CHECKOUT {
        @Override
        public Class<? extends ObservationConvention<? extends Observation.Context>>
                getDefaultConvention() {
            return DefaultCheckoutObservationConvention.class;
        }

        @Override
        public String getPrefix() {
            return "commerce.checkout";
        }

        @Override
        public KeyName[] getLowCardinalityKeyNames() {
            return LowCardinalityKeyNames.values();
        }

        @Override
        public KeyName[] getHighCardinalityKeyNames() {
            return HighCardinalityKeyNames.values();
        }

        @Override
        public Observation.Event[] getEvents() {
            return Events.values();
        }
    };

    enum LowCardinalityKeyNames implements KeyName {
        /** Payment method: card, bank, or wallet. */
        PAYMENT_METHOD {
            @Override
            public String asString() {
                return "commerce.checkout.payment.method";
            }

            @Override
            public boolean isRequired() {
                return true;
            }
        },
        /** Channel starting checkout: web, mobile, or store. */
        CHANNEL {
            @Override
            public String asString() {
                return "commerce.checkout.channel";
            }
        }
    }

    enum HighCardinalityKeyNames implements KeyName {
        /** Order ID currently being checked out. */
        ORDER_ID {
            @Override
            public String asString() {
                return "commerce.checkout.order.id";
            }
        }
    }

    enum Events implements Observation.Event {
        /** Checkout had to retry a processing step. */
        RETRY {
            @Override
            public String getName() {
                return "commerce.checkout.retry";
            }
        },
        /** Checkout used a fallback payment option. */
        PAYMENT_FALLBACK {
            @Override
            public String getName() {
                return "commerce.checkout.payment.fallback";
            }
        }
    }
}
~~~

Here, the technical name and contextual name are provided by `DefaultCheckoutObservationConvention`. The enum describes only the prefix, key lists, and events. This keeps catalog metadata concise and avoids defining names twice.

## 7. Creating Observations from the Documentation Enum

`ObservationDocumentation` offers factories to create Observations using the declared default convention. The context is passed as a supplier:

~~~java
import io.micrometer.observation.ObservationRegistry;

public final class CheckoutService {

    private final ObservationRegistry observationRegistry;

    public CheckoutService(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    public void checkout(
            String paymentMethod,
            String channel,
            String orderId) {

        CheckoutObservationDocumentation.PROCESS_CHECKOUT
            .observation(
                observationRegistry,
                () -> new CheckoutContext(
                    paymentMethod,
                    channel,
                    orderId
                )
            )
            .observe(this::performCheckout);
    }

    private void performCheckout() {
        // Validate order, process payment, and update status.
    }
}
~~~

The supplier defers creating the context until Micrometer determines whether the Observation is enabled. If the registry is no-op or an `ObservationPredicate` drops the Observation, Micrometer skips allocating the context.

You can call `start()` if managing the lifecycle manually:

~~~java
import io.micrometer.observation.Observation;

Observation observation =
    CheckoutObservationDocumentation.PROCESS_CHECKOUT.start(
        observationRegistry,
        () -> new CheckoutContext("card", "web", "order-42")
    );

try (Observation.Scope scope = observation.openScope()) {
    performCheckout();
}
catch (RuntimeException error) {
    observation.error(error);
    throw error;
}
finally {
    observation.stop();
}
~~~

Use `observation()` when calling `observe()` so the framework automatically starts, opens the scope, records errors, and stops. Use `start()` when manual lifecycle control is needed; in that case, ensure every exit path stops the Observation.

## 8. Overriding the Convention for an Instrumentation Call

Applications using a library may want to customize naming or add key-values without modifying the library's default convention.

A custom convention can be passed alongside the default convention:

~~~java
Observation observation =
    CheckoutObservationDocumentation.PROCESS_CHECKOUT.observation(
        customCheckoutConvention,
        new DefaultCheckoutObservationConvention(),
        () -> new CheckoutContext("card", "web", "order-42"),
        observationRegistry
    );

observation.observe(this::performCheckout);
~~~

Micrometer's convention selection precedence:

1. Custom convention passed directly when creating the Observation.
2. If no custom convention is given, a matching `GlobalObservationConvention` registered in `ObservationRegistry` is chosen.
3. If no global convention matches, the default convention is used.

`ObservationDocumentation` serves to supply the default convention and key name catalog. It does not prevent users from overriding conventions; extensibility is part of the Observation design.

If a custom convention alters the emitted key set, update your custom catalog or documentation accordingly. Otherwise, generated docs may not reflect runtime metadata.

## 9. Distinguishing KeyName Catalogs from Runtime KeyValues

Keep in mind: `getLowCardinalityKeyNames()` and `getHighCardinalityKeyNames()` only document allowed or expected keys for the Observation type. They do not automatically insert those keys into the context.

Conventions still must return `KeyValues` via `getLowCardinalityKeyValues()` and `getHighCardinalityKeyValues()`, or instrumentation must add them directly to the Observation.

| Catalog | Runtime |
|---|---|
| `KeyName.asString()` | `KeyValue` holding key and value |
| `getLowCardinalityKeyNames()` | `getLowCardinalityKeyValues(context)` |
| `getHighCardinalityKeyNames()` | `getHighCardinalityKeyValues(context)` |
| `getEvents(): Observation.Event[]` | `observation.event(...)` |
| `getDefaultConvention()` | Actual convention producing names and key-values |

Therefore, declaring `ORDER_ID` in high-cardinality key names does not generate an order ID by itself. Instrumentation must read the order ID from the context and the convention must add it to `KeyValues`.

With `DefaultMeterObservationHandler`, only low-cardinality key-values are used as meter tags. High-cardinality key-values are omitted from meters to prevent cardinality explosion. Tracing handlers can include them as span attributes according to their configuration.

## 10. Naming and Prefix Design Rules

A catalog is valuable when names are stable and easy to search.

- Choose technical names based on the operation, e.g. `commerce.checkout`.
- Contextual names should describe the action, e.g. `checkout order`.
- Pick one consistent prefix for each group of tag keys.
- Use the same hierarchical naming scheme for both low- and high-cardinality keys.
- Avoid cryptic abbreviations and avoid tying key names to Java variable names.
- Never use runtime values to build technical names or event names.
- Never reuse one technical name for Observation types with different key schemas.

For example, `PROCESS_CHECKOUT` and `REFUND_PAYMENT` should have separate technical names, prefixes, and key lists. This helps metrics backends preserve stable tag schemas.

Prefixes do not automatically normalize key names. If the prefix is `commerce.checkout`, the convention must emit keys starting with `commerce.checkout` per the documented convention.

## 11. Using isRequired to Validate Instrumentation

`KeyName.isRequired()` marks a key as mandatory in instrumentation. The default is optional; set `true` for keys that every execution of that Observation type must provide.

For example, `payment.method` may be required, whereas `channel` might be absent in certain specialized flows.

Required keys can be verified in tests:

~~~java
@Test
void requiredCheckoutKeysArePresent() {
    CheckoutContext context =
        new CheckoutContext("card", "web", "order-42");

    DefaultCheckoutObservationConvention convention =
        new DefaultCheckoutObservationConvention();

    Set<String> emittedKeys = convention
        .getLowCardinalityKeyValues(context)
        .stream()
        .map(KeyValue::getKey)
        .collect(Collectors.toSet());

    for (KeyName keyName :
            CheckoutObservationDocumentation.PROCESS_CHECKOUT
                .getLowCardinalityKeyNames()) {
        if (keyName.isRequired()) {
            assertTrue(emittedKeys.contains(keyName.asString()));
        }
    }
}
~~~

This check catches regressions when a convention forgets to include a required key. The same approach works for high-cardinality keys when instrumentation requires them.

Do not mark every key as required out of habit. If a field may legitimately be absent in a valid business path, keep it optional and document the conditions under which it appears.

## 12. Testing Catalog and Convention Consistency

Beyond checking required keys, verify that the key list in the catalog matches the keys emitted by the convention.

~~~java
@Test
void documentedLowCardinalityKeysMatchConvention() {
    CheckoutContext context =
        new CheckoutContext("card", "web", "order-42");

    Set<String> documented = Arrays.stream(
            CheckoutObservationDocumentation.PROCESS_CHECKOUT
                .getLowCardinalityKeyNames()
        )
        .map(KeyName::asString)
        .collect(Collectors.toSet());

    Set<String> emitted = new DefaultCheckoutObservationConvention()
        .getLowCardinalityKeyValues(context)
        .stream()
        .map(KeyValue::getKey)
        .collect(Collectors.toSet());

    assertEquals(documented, emitted);
}
~~~

If a convention can emit optional keys, instead of requiring strict equality, assert that emitted keys are a subset of the catalog and all required keys are present.

A test with `SimpleMeterRegistry` can confirm the Observation actually creates a Timer with the expected low-cardinality tags:

~~~java
@Test
void documentationCreatesExpectedTimerAndTags() {
    SimpleMeterRegistry meterRegistry = new SimpleMeterRegistry();
    ObservationRegistry observationRegistry = ObservationRegistry.create();

    observationRegistry.observationConfig()
        .observationHandler(
            DefaultMeterObservationHandler.builder(meterRegistry).build()
        );

    CheckoutObservationDocumentation.PROCESS_CHECKOUT
        .observation(
            observationRegistry,
            () -> new CheckoutContext("card", "web", "order-42")
        )
        .observe(() -> { });

    assertEquals(
        1,
        meterRegistry.get("commerce.checkout")
            .tag("commerce.checkout.payment.method", "card")
            .tag("commerce.checkout.channel", "web")
            .timer()
            .count()
    );
}
~~~

The test must register `DefaultMeterObservationHandler`; declaring `ObservationDocumentation` alone does not create meters. When using another convention or registry exporter, metric names and tag formatting depend on the respective convention and `NamingConvention`.

## 13. Generating Asciidoctor Docs with Micrometer Docs Generator

Micrometer Docs Generator scans source code implementing `ObservationDocumentation`, `SpanDocumentation`, or `MeterDocumentation` and produces Asciidoctor files. When instrumentation uses that same enum to create Observations, documentation is generated from the exact metadata used at runtime.

`ObservationDocumentation` lives in `micrometer-observation` and `KeyName` in `micrometer-commons`. Micrometer Docs Generator is a build-time documentation dependency; it does not belong on the application's runtime classpath.

Minimal Groovy Gradle configuration:

~~~groovy
ext {
    micrometerDocsGeneratorVersion = "1.0.2"
}

configurations {
    micrometerDocsGenerator
}

dependencies {
    micrometerDocsGenerator(
        "io.micrometer:micrometer-docs-generator:$micrometerDocsGeneratorVersion"
    )
}

tasks.register("generateObservabilityDocs", JavaExec) {
    mainClass = "io.micrometer.docs.DocsGeneratorCommand"
    classpath = configurations.micrometerDocsGenerator

    args(
        project.rootDir.absolutePath,
        ".*",
        layout.buildDirectory.dir("generated-observability-docs")
            .get().asFile.absolutePath,
        "--conventions"
    )
}
~~~

Main arguments:

| Argument | Meaning |
|---|---|
| Input path | Source directory to scan |
| Inclusion pattern | Regex selecting source files |
| Output path | Directory for generated docs |
| `--conventions` | Generates Observation conventions documentation |

Docs Generator also has options `--metrics` and `--spans` to generate metrics and spans documentation. The output option lets you specify the target filename; by default, convention docs are written to `_conventions.adoc`.

Generated docs can list each Observation, operation description, metric/span name, convention, low-cardinality keys, and high-cardinality keys. Javadoc comments on enum constants and `KeyName` constants give generated docs human-readable descriptions rather than bare technical identifiers.

Align the Docs Generator version with your Micrometer line per release documentation. Do not use a snapshot version in release pipelines unless the project explicitly opts into snapshot dependencies.

## 14. Organizing Source Code So Docs Stay in Sync with Runtime

A package structure can separate catalog, context, and conventions:

~~~text
commerce/
  observation/
    CheckoutContext.java
    CheckoutObservationDocumentation.java
    DefaultCheckoutObservationConvention.java
    CustomCheckoutObservationConvention.java
~~~

Keep `KeyName` and event enums nested inside `CheckoutObservationDocumentation` so Docs Generator recognizes the catalog properly. Context and conventions can live in separate files to keep instrumentation code readable.

Principles to maintain:

- Update documentation enums and conventions in the same change when schemas change.
- Keep technical names and tag keys stable across versions if backend dashboards depend on them.
- Write Javadoc on enum constants describing when the Observation is created.
- Write Javadoc on `KeyName` constants describing meaning, source, and value bounds.
- Tests must verify required keys and runtime key consistency.
- Run doc generation in CI to catch unparseable sources or broken doc generation.

Never build a catalog solely for doc generation while instrumentation uses raw strings elsewhere. Invoke factories on the enum and use `KeyName` in conventions so code and catalog share one source of truth.

## 15. Common Mistakes

| Mistake | Consequence | How to handle |
|---|---|---|
| Using one enum constant for multiple Observation types with different schemas | Names and tag sets become inconsistent | Split each operation type into its own enum constant |
| Assuming `KeyName` automatically attaches tags to Observations | Catalog lists keys but runtime omits them | Use `KeyName.withValue()` in conventions |
| Misclassifying low/high keys | Cardinality and backend costs increase | Evaluate value sets before classifying |
| Defining names in both enum and default convention | Technical/contextual names may conflict | Choose one canonical source |
| Omitting prefix or not following prefix in tag keys | Docs and tag schemas diverge | Define a prefix and apply it consistently across all keys |
| Using dynamic values in event names | Event cardinality grows uncontrolled | Use fixed event names and put variable data into appropriate metadata |
| Omitting Javadoc on enum/key constants | Generated docs lack useful descriptions | Add descriptions right on each constant |
| Assuming `ObservationDocumentation` creates metrics by itself | No meters appear without a handler | Register the right handler, e.g. `DefaultMeterObservationHandler` |
| Testing only the catalog without testing conventions | Declared keys and emitted keys drift | Test the keys actually emitted by conventions |
| Not running Docs Generator in CI | Docs become broken or stale | Add the doc generation task to the pipeline |

## 16. Implementation Checklist

- [ ] Each Observation type has its own enum constant.
- [ ] Enum implements `ObservationDocumentation`.
- [ ] Technical name and contextual name have a single clear source of truth.
- [ ] Tag prefix is declared and applied consistently.
- [ ] Low-cardinality and high-cardinality keys are classified accurately.
- [ ] Key names are declared via enums implementing `KeyName`.
- [ ] Mandatory keys are marked with `isRequired()`.
- [ ] Event values are declared via `Observation.Event` if instrumentation emits events.
- [ ] Default convention is declared via `getDefaultConvention()`.
- [ ] Instrumentation creates Observations through the documentation enum.
- [ ] Conventions use `KeyName.withValue()` instead of repeated strings.
- [ ] Handlers creating metrics or tracing are registered.
- [ ] Tests verify required keys and catalog/runtime consistency.
- [ ] Docs Generator is configured to generate Asciidoctor docs.
- [ ] CI verifies docs generate cleanly.

`ObservationDocumentation` turns instrumentation metadata into a structured catalog: enum constants describe each observation type, `KeyName` describes tags and events, and conventions supply runtime values from contexts. Use the enum's factories to create Observations, verify the catalog against emitted key-values, and generate docs from source with Micrometer Docs Generator. Maintaining these pieces together keeps instrumentation names, tag schemas, and documentation consistent across changes.

## References

- [Micrometer Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html)
- [Micrometer Docs Generator](https://docs.micrometer.io/micrometer-docs-generator/reference/)
- [ObservationDocumentation API](https://javadoc.io/doc/io.micrometer/micrometer-observation/latest/io/micrometer/observation/docs/ObservationDocumentation.html)
- [KeyName API](https://javadoc.io/doc/io.micrometer/micrometer-commons/latest/io/micrometer/common/docs/KeyName.html)
- [ObservationConvention API](https://javadoc.io/doc/io.micrometer/micrometer-observation/latest/io/micrometer/observation/ObservationConvention.html)
