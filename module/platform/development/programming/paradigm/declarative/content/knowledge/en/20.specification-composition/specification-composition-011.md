# Designing Contract-Based Extension Points Instead of Injecting Arbitrary Executable Code

A system often needs to allow each project or customer to customize part of its behavior: fee calculation, classification rules, shipping policies, validation logic, or data transformations. If every change requires modifying core code, the system is hard to reuse. Conversely, if users are allowed to inject arbitrary code snippets into configuration, it becomes hard to control data types, errors, side effects, security, and compatibility.

A balanced design approach is creating **contract-based extension points**. The core system publishes an explicit interface or schema: what input types the extension receives, what result types it must return, what side effects it is permitted to perform, how it reports errors, and what operational limits it must obey. Declarative configuration selects a registered extension and supplies valid parameters for it.

In this way, configuration expresses **which policy to use and with which parameters**; typed implementations execute the policy under contract. The engine or framework connects the two, validates configuration, and manages the lifecycle. This is declarative extensibility: altering behavior within designed boundaries without turning configuration files into arbitrary programs.

## 1. An Extension Point Is the Boundary Between Core and Replaceable Behavior

Suppose an e-commerce application has a pricing flow. Core code knows how to load the cart, compute totals, save orders, and emit events. Each store may apply a different discount policy.

A hardcoded design might inline every policy into one method:

```java
Money calculateDiscount(Cart cart, Store store) {
    if (store.isPremium()) {
        // premium calculation
    } else if (store.isSeasonalCampaign()) {
        // seasonal calculation
    } else {
        // default calculation
    }
}
```

Whenever a new policy arrives, the central method keeps growing and core must be re-released.

An extension point separates the varying part behind a contract:

```text
Core application
      |
      | provides PricingContext
      v
DiscountPolicy contract
      |
      +---- VolumeDiscountPolicy
      |
      +---- SeasonalDiscountPolicy
      |
      +---- NoDiscountPolicy
```

Core depends only on `DiscountPolicy`. Each implementation handles one specific policy. Configuration chooses which policy to use.

### 1.1. An Extension Point Is Not a Place to Run Arbitrary Code

A good extension point limits what extensions can do and clarifies how the system evaluates results. For example, a discount policy might receive a cart snapshot and return a discount decision. It does not need permission to write directly to the database, read arbitrary files, or call every external service.

If an extension needs to perform an action, provide a specific capability or service interface for that action. Granting permissions strictly on a need-to-have basis is easier to control and test than handing over an all-powerful object with access to the entire application.

### 1.2. A Contract Has Multiple Parts

An extension contract is more than a method signature. It typically includes:

- Input types and meanings.
- Output types, invariants, and meanings.
- Preconditions and postconditions.
- Possible errors and how errors are classified.
- Permitted side effects.
- Ordering, repeatability, and idempotency rules, if applicable.
- Lifecycle, concurrency, and time/resource limits.
- API version, configuration schema, and compatibility rules.
- How logging, metrics, tracing, and extension unavailability are handled.

If these parts are left unstated, two implementations can compile cleanly yet exhibit vastly different behaviors.

## 2. Start from a Strongly Typed Contract

Example of a discount calculation extension:

```java
public interface DiscountPolicy {
    DiscountDecision evaluate(PricingContext context);
}
```

Inputs and outputs can be modeled as immutable records:

```java
public record PricingContext(
    String storeId,
    CustomerTier customerTier,
    List<PricingLine> lines,
    Money subtotal,
    Instant evaluatedAt
) {}

public record DiscountDecision(
    Money discount,
    String reasonCode
) {}
```

The method signature states that the extension takes `PricingContext` and returns `DiscountDecision`. Records clarify data shapes. However, invariants must also be specified, such as:

- `subtotal` and `discount` must use the same currency.
- Discount is non-negative.
- Discount does not exceed `subtotal`.
- `reasonCode` belongs to a published set of codes.
- `evaluatedAt` is the timestamp at which the system determines applicable policies.

If the extension cannot reach a decision, the contract must explicitly specify whether to return a zero-discount decision, a rejection outcome, or an error. Never let each implementation pick an incompatible convention.

### 2.1. Avoid `Object` or `Map<String, Object>` as the Primary Contract

An interface like the following is flexible yet hard to verify:

```java
public interface Extension {
    Object execute(Map<String, Object> input);
}
```

Callers do not know which keys are required, which types are allowed, what shape the result takes, or which errors can occur. Many bugs surface only at runtime.

Use concrete types or an intentional hierarchy. If an extension genuinely needs extensible data, add a schema-validated metadata field, rather than turning the whole contract into an untyped bag of values.

### 2.2. Inputs Should Be Meaningful Snapshots

Avoid passing mutable entities or persistence sessions directly to extensions. An extension could mutate the entity or retain references and alter data after the method returns.

Immutable snapshots define clearly what data an extension may observe during one evaluation. If state needs to be updated, return a decision/command for core to verify and execute at a separate boundary.

## 3. Separate the Extension API Contract from Extension Selection Config

The API contract specifies what implementations must obey. The configuration contract specifies which extensions operators or applications can select and which parameters they can pass.

Configuration example:

```yaml
pricing:
  discount-policy: volume-v1
  settings:
    minimum-items: 5
    rate: 0.05
```

`discount-policy` is the stable identifier of a registered implementation. `settings` holds parameters with explicit schema and bounds.

The system initializes a registry:

```java
Map<String, DiscountPolicyFactory> policies = Map.of(
    "volume-v1", new VolumeDiscountPolicyFactory(),
    "seasonal-v2", new SeasonalDiscountPolicyFactory(),
    "none", new NoDiscountPolicyFactory()
);
```

When reading configuration, the application looks up the identifier in the registry, validates `settings` against the corresponding schema, and constructs the implementation. If the key does not exist, the application should emit a clear configuration error or use a policy-approved fallback.

### 3.1. Configuration Selects Policies; It Does Not Embed Source Code

Do not allow user-supplied configuration to embed Java expressions, JavaScript, arbitrary class names, or shell commands and execute them directly. Doing so turns configuration into code running inside the application process.

Instead, configuration should:

- Select an implementation from an allowlisted set.
- Supply pure data conforming to a schema.
- Enable only granted capabilities.
- Enforce bounds on size, depth, rule count, and processing time.
- Be validated before application.

If the product genuinely needs users to write code, treat that as a distinct code-execution boundary with a trust model, authorization, process isolation, and resource governance—not as an ordinary configuration option.

### 3.2. Do Not Use Class Names as Default Public Identifiers

Allowing configuration of a fully qualified class name instantiated via reflection creates coupling to internal package layouts and class names. It also widens the range of classes that can be instantiated if no allowlist exists.

An ID such as `volume-v1` or `seasonal-v2` is far more stable. The registry maps that ID to a factory registered by the trusted application. Packages or implementations can be refactored without forcing operators to edit configs.

## 4. Factories and Registries Manage Extension Creation

A factory separates choosing an implementation from constructing it.

```java
public interface DiscountPolicyFactory {
    DiscountPolicy create(DiscountSettings settings);
}
```

Implementation example:

```java
public record VolumeDiscountSettings(
    int minimumItems,
    BigDecimal rate
) {}

public final class VolumeDiscountPolicy implements DiscountPolicy {
    private final VolumeDiscountSettings settings;

    public VolumeDiscountPolicy(VolumeDiscountSettings settings) {
        this.settings = settings;
    }

    @Override
    public DiscountDecision evaluate(PricingContext context) {
        int itemCount = context.lines().stream()
            .mapToInt(PricingLine::quantity)
            .sum();

        if (itemCount < settings.minimumItems()) {
            return new DiscountDecision(
                Money.zero(context.subtotal().currency()),
                "VOLUME_THRESHOLD_NOT_MET"
            );
        }

        Money discount = context.subtotal().multiply(settings.rate());
        return new DiscountDecision(discount, "VOLUME_DISCOUNT");
    }
}
```

This is an illustrative example; in a real application, constructors/value objects must validate positive `minimumItems`, `rate` within allowed bounds, and money arithmetic with explicit rounding policies.

The factory can validate and create implementations once at startup, or per tenant/request depending on the designed lifecycle. Avoid creating new instances arbitrarily on every call if implementations hold expensive resources or managed state.

### 4.1. The Registry Is an Allowlist

The registry serves both as a lookup table and as the definition of which extensions are permitted. Registration should happen at startup or through a protected administrative workflow.

Never let untrusted requests register classes into the registry. If dynamic extension updates are required, enforce artifact verification, version checks, deployment authorization, and rollback mechanisms.

### 4.2. Separate Shared Configuration from Extension-Specific Configuration

Some properties may be shared, such as timeouts or enable/disable flags. Specialized parameters should belong to each extension's own schema.

Example:

```yaml
extension:
  id: volume-v1
  enabled: true
  timeout: 100ms
  config:
    minimum-items: 5
    rate: 0.05
```

`volume-v1`'s schema defines `minimum-items` and `rate`. If `seasonal-v2` is chosen, config may have different fields. Never silently ignore unknown keys because typos become hard to catch.

## 5. Input Contracts Must Define Scope and Consistency

Extensions must know which data is provided and what point in time that data represents.

For `PricingContext`, specify:

- Whether `subtotal` already includes tax.
- Whether `lines` have already normalized quantities and prices.
- Whether non-discountable items are included.
- At which moment `customerTier` is determined.
- Which timezone/clock `evaluatedAt` uses.
- Whether data is a consistent snapshot or can change while the extension runs.

If implementations interpret these differently, they can accept the exact same type yet calculate incompatible results.

### 5.1. Inputs Should Be Validated Before Invocation

Core should validate baseline data before passing it to an extension. If the extension also checks specific conditions, the contract must clarify which checks belong to core and which belong to the implementation.

Do not rely on every extension guessing whether fields can be null. Express nullability/optionality in types and documentation.

### 5.2. Avoid Extensions Querying Arbitrary Data Directly

If an extension queries the database or calls external services on its own, two evaluations of the same context can observe different state. That hurts reproducibility and cacheability.

Prefer passing snapshots prepared by core. If an extension needs extra data, provide a dedicated port/interface with explicit limits and semantics, such as `InventorySnapshotProvider` or `TaxRateLookup`.

## 6. Output Contracts Must Have Invariants and Stable Meanings

A result typed as `DiscountDecision` is insufficient without defining validity rules.

Example postconditions:

- Discount must share the same currency as `subtotal`.
- Discount must be non-negative.
- Discount must not exceed `subtotal`.
- Reason code must belong to the published list.
- No discount must be represented as zero or a `NoDiscount` result under a unified contract.

Core should re-check critical invariants before applying the result. Validating outputs isolates implementation bugs and prevents anomalous results from corrupting business data.

### 6.1. Business Outcomes Differ from Execution Errors

A policy may decide "no discount applies". That is a valid business outcome, not an exception.

Conversely, failing to read configuration, dependency timeouts, or bugs inside an implementation are execution issues. Contracts should distinguish:

| Situation | Suggested Representation |
| --- | --- |
| Policy does not apply | `NoDiscount` or zero discount under unified schema |
| Invalid input data | Validation error |
| Policy rejects for business condition | Decision/rejection with reason code |
| Dependency temporarily unavailable | Transient error eligible for retry per policy |
| Misconfiguration or incompatible extension | Startup/configuration error |
| Programming bug inside extension | Internal error, log/trace, and handle per isolation policy |

Do not collapse every error into a default result. If the system falls back to `NoDiscount` when a policy fails, that must be an approved business decision with observability and alerts.

## 7. Side-Effect Contracts and Determinism

Extensions can be pure or side-effecting. Classify them clearly.

### 7.1. Pure Extensions

Pure extensions compute results solely from context and config:

```text
PricingContext + DiscountSettings -> DiscountDecision
```

No database writes, no sending emails, no arbitrary reading of system clocks, and no shared state mutations. Given identical inputs and policy version, results are deterministic.

This form is easiest to test, cache, and run in parallel.

### 7.2. Side-Effecting Extensions

If an extension needs to call external services or write data, state clearly:

- Which actions are permitted.
- Which data is sent externally.
- Timeout and retry policies.
- Idempotency keys if operations can be retried.
- How partial failures are handled.
- Who owns transactions and compensation.
- How auditing and observability work.

Never let a method named `evaluate` silently charge money or send notifications. Separate query/policy decisions from action-executing commands.

### 7.3. Determinism and Caching

If results depend on `Instant.now()`, randomness, database state, or external services, the same context can produce different outputs. To cache or reproduce results, include every influencing factor in the context, such as `evaluatedAt` and policy version.

Never cache a result keyed only by `cartId` if the policy also depends on tenant, currency, customer tier, or timestamp.

## 8. Extension Lifecycle Must Be Specified

An extension may be instantiated at application startup, per tenant, per request, or per call. Each choice has resource and state consequences.

The lifecycle contract must answer:

- Who creates and owns the instance?
- Can the same instance be shared across threads?
- Are there initialize/start/close methods?
- Are there resources that must be released?
- When configuration changes, is a new instance created or an existing instance updated?
- If reload fails, does the system keep the old version or halt the service?

### 8.1. Stateless and Thread-Safe

If the registry retains a singleton instance, multiple requests may call it concurrently. Implementations must be stateless or properly synchronize shared state.

Never store request-specific data in mutable fields of a singleton extension. Keep per-invocation data in local variables or immutable contexts.

### 8.2. Resource Initialization and Shutdown

Extensions with connections or dedicated threads need explicit lifecycles. Core or the dependency injection container must know when to initialize and close resources.

If an extension fails to initialize, startup should fail clearly or enter a policy-defined degraded state. Never let errors surface only on the first request without warning.

### 8.3. Timeouts and Resource Limits

An extension must not hang requests indefinitely. Operational contracts should define timeouts, input size limits, rule counts, nesting depths, and maximum concurrency where appropriate.

Caller-side timeouts do not necessarily stop running computation. For extensions running in the same JVM, design cancellation and resource management; for untrusted code, process isolation is far more reliable than trying to interrupt arbitrary threads.

## 9. Composing Multiple Extensions Under Control

An extension point might select a single policy or allow composing multiple policies. How they compose must be part of the contract.

### 9.1. Chain of Responsibility

A sequence of rules can evaluate context until one makes a decision:

```text
Context
   |
   v
Rule A -- no decision --> Rule B
   |                         |
   | decision                | decision
   v                         v
 Result                    Result
```

The contract must specify:

- By what priority rules are ordered.
- Whether "not applicable" lets the next rule run.
- Which result wins if multiple rules return decisions.
- Whether to stop at the first match or aggregate all matches.
- Whether a failing rule halts the chain or is skipped.

Never rely on unstable `Map` iteration order or classpath scan order to decide business behavior.

### 9.2. Decorator

Decorators wrap an implementation to add logging, metrics, caching, or validation while preserving the external contract:

```text
Core -> MetricsDecorator -> ValidationDecorator -> DiscountPolicy
```

Decorator ordering affects observable outcomes. For example, a cache placed outside validation can return cached results before the validator runs. Define assembly order in the composition root and test it.

### 9.3. Typed Pipelines

When each stage transforms types, pipelines should state signatures clearly:

```text
RawRequest
   -> ParsedRequest
   -> ValidatedRequest
   -> PricingDecision
   -> PersistedOrder
```

Each stage accepts only the input type produced by the preceding stage. This avoids passing ambiguous objects around and clarifies where validation has completed.

### 9.4. Do Not Add Policies Together Without Defined Semantics

Two discount policies might return 10% and 5%. Adding them to 15%, applying them sequentially, or picking the maximum are three distinct rules. The system must define composition semantics—including rounding, caps, and ordering—before permitting multiple policies to operate together.

## 10. Separating Configuration, Schema, and Implementation

An extension design usually involves three artifacts:

1. **Extension API/SPI:** interfaces and data types implementations must obey.
2. **Configuration schema:** defines IDs, parameters, default values, and valid bounds.
3. **Implementation:** code executing the policy under contract.

```text
             Configuration
             - extension id
             - typed settings
                    |
                    v
             Schema validation
                    |
                    v
               Registry lookup
                    |
                    v
                 Factory
                    |
                    v
            Extension instance
                    |
                    v
             Contract invocation
                    |
                    v
               Result validation
```

Schema validation checks configuration before creating the extension. The factory builds the implementation. On invocation, core passes context and checks the result against the contract.

### 10.1. Configuration Schema Is Not Implementation

A schema might state that `rate` is a number from 0 to 0.5. It does not perform the discount calculation. The implementation executes the calculation under contract.

### 10.2. Implementations Should Not Interpret Arbitrary Keys

If an implementation receives an unvalidated map and reads keys manually, misspelled config keys can be silently ignored. Deserialize into typed settings or validate with an explicit schema before instantiation.

### 10.3. Defaults Must Have One Clear Owner

Default values can come from schemas, factories, or application config. Pick a single authoritative source and document when defaults apply. Two places setting different defaults creates unpredictable behavior.

## 11. Service Provider Interface and Plugin Discovery

Java can use Service Provider Interfaces (SPI) to discover packaged and registered implementations.

Interface example:

```java
public interface DiscountPolicyProvider {
    String id();
    int apiVersion();
    DiscountPolicy create(DiscountSettings settings);
}
```

The application can discover providers via `ServiceLoader`:

```java
ServiceLoader<DiscountPolicyProvider> providers =
    ServiceLoader.load(DiscountPolicyProvider.class);

Map<String, DiscountPolicyProvider> registry = new HashMap<>();
for (DiscountPolicyProvider provider : providers) {
    if (registry.putIfAbsent(provider.id(), provider) != null) {
        throw new IllegalStateException("Duplicate extension id: " + provider.id());
    }
}
```

Providers must be registered via the SPI mechanism appropriate for the classpath or module system. The snippet omits packaging metadata declarations.

SPI is solely a discovery and instantiation mechanism. It does not guarantee implementations are safe, compatible, stateless, or business-correct. Those remain the responsibility of contracts, artifact verification, testing, and deployment policies.

### 11.1. Detecting Duplicate IDs

Two providers sharing an ID make implementation selection non-deterministic if the registry arbitrarily keeps the first provider. Fail fast on duplicate identifiers or define a strictly managed override rule.

### 11.2. API Versioning and Compatibility

Providers can advertise which API version they support. Core checks before instantiating. Never rely solely on class loading succeeding; identical method signatures do not prove semantic compatibility.

## 12. Versioning Contracts and Configuration

Both extension APIs and configuration schemas evolve. Manage compatibility like a public API.

### 12.1. Common Breaking Changes

Examples:

- Changing parameter types from `Money` to `BigDecimal`.
- Changing `subtotal` meaning from pre-tax to post-tax.
- Changing the unit of `timeout`.
- Changing "no decision" semantics from continuing the chain to halting it.
- Changing rule evaluation order or discount stacking rules.
- Removing a configuration field required by older implementations.

Some changes leave Java signatures untouched yet still break semantic contracts.

### 12.2. Schema Versioning

Configuration can declare a version:

```yaml
extension:
  id: volume-v1
  schema-version: 1
  config:
    minimum-items: 5
    rate: 0.05
```

When a new schema is incompatible, provide explicit migrations or keep providers compatible with old schemas during a transition window.

### 12.3. SemVer Does Not Replace Contract Tests

Semantic Versioning helps communicate API change severity, yet has value only when teams apply rules consistently. Contract tests remain necessary to verify behavioral semantics that version numbers cannot express.

### 12.4. Planned Deprecation

When changing extension IDs or configuration fields, announce ahead of time, emit warning logs, provide migration guides, and specify the removal version. Never silently alter the meaning of old configuration.

## 13. Security and Trust Boundaries

Extensions usually run in the same process as the application, meaning extension code can wield that process's permissions. A narrow Java interface is not a security sandbox for arbitrary Java code.

Measures to consider:

- Load artifacts only from verified trusted sources.
- Allowlist permitted extension IDs and versions.
- Verify artifact checksums/signatures and provenance per policy.
- Keep unnecessary secrets and credentials out of context objects.
- Grant minimal capabilities instead of passing a global service locator.
- Validate configuration and bound input sizes.
- Monitor timeouts, memory, CPU, and invocation counts.
- Isolate processes or use authenticated RPC protocols when running untrusted code.

### 13.1. Reflection and Script Execution

Reflection can be useful in internal frameworks, yet letting untrusted input pick any class expands the object instantiation attack surface unexpectedly.

Script engines or expression evaluators can execute arbitrary code depending on language and granted permissions. Never treat user expressions as plain data. If a rule language is needed, design a constrained grammar, parser, type checker, allowlisted interpreter, and resource limits.

### 13.2. Capability-Based Design

Instead of passing the entire application context, pass only specific capabilities:

```java
public interface ExchangeRateLookup {
    ExchangeRate rate(Currency from, Currency to, Instant at);
}
```

An extension needing exchange rates receives only the lookup capability. It gains no automatic permission to access accounts, send emails, or read other secrets.

### 13.3. Isolating Untrusted Code

There is no general safe way to forcefully stop an arbitrary Java thread or restrict all behavior of arbitrary code inside the same JVM. If users can upload untrusted extensions, consider separate processes/containers, dedicated service identities, restricted OS privileges, network policies, and schema-enforced protocols.

## 14. Contract Testing

A contract test is a shared test suite every implementation of an extension point must pass. It ensures different providers adhere to the same semantics.

Abstract test suite example:

```java
abstract class DiscountPolicyContractTest {

    protected abstract DiscountPolicy createPolicy();

    @Test
    void discountMustNotBeNegative() {
        DiscountDecision decision = createPolicy().evaluate(validContext());
        assertTrue(decision.discount().amount().signum() >= 0);
    }

    @Test
    void discountMustNotExceedSubtotal() {
        PricingContext context = validContext();
        DiscountDecision decision = createPolicy().evaluate(context);

        assertEquals(context.subtotal().currency(), decision.discount().currency());
        assertTrue(
            decision.discount().amount().compareTo(context.subtotal().amount()) <= 0
        );
    }
}
```

Each implementation supplies `createPolicy()` and runs the same contract suite. Tests need fixtures and assertions reflecting the API's true semantics.

### 14.1. Testing Configuration Schemas

- Valid configuration deserializes cleanly.
- Missing required fields are rejected.
- Out-of-range values are rejected.
- Unknown keys follow explicit policy.
- Incompatible schema versions are detected.
- Unregistered IDs are never instantiated.

### 14.2. Testing Errors and Fallbacks

- Extension returns a valid decision.
- Extension returns a "not applicable" business outcome.
- Extension throws classified errors.
- Timeouts are handled per policy.
- Fallbacks occur only when configured.
- Extension errors are observable without leaking sensitive information.

### 14.3. Testing Concurrency and Lifecycle

- Concurrent calls on the same instance.
- No data leaks across requests or tenants.
- Proper initialization and resource cleanup across lifecycles.
- Configuration reload never exposes half-initialized instances.
- Timeouts/cancellations leave no leaked resources or unexpected side effects.

### 14.4. Compatibility Tests

When upgrading core or providers, run the contract suite against supported implementations. Verify both binary compatibility and input/output semantics. If extensions are built by external teams, publish a test kit and corresponding API versions.

## 15. Observing and Operating Extensions

When extensions are part of production paths, you need to know which implementation ran and what outcome it produced.

Record:

- Extension ID and version.
- API/schema version.
- Execution duration and timeouts.
- Invocation counts, errors by category, and fallback rates.
- Business outcomes by standardized reason code.
- Trace/correlation IDs linking back to requests.
- Lifecycle events: initialization, reload, disable, and shutdown.

Do not log full contexts if they contain personal data, tokens, or payment details. Use reason codes and minimal metadata for observability.

### 15.1. Health and Readiness

Extensions with external dependencies may need health checks. Distinguish:

- **Liveness:** the process or component is still running.
- **Readiness:** the extension can accept requests given current dependencies.
- **Business availability:** the policy can reach decisions for specific request types.

An extension may be live yet not ready due to an unavailable dependency. Health contracts should prevent a transient failure in an optional extension from knocking the entire application out of readiness when architecture allows safe degraded mode.

### 15.2. Disabling and Rollback

Operations should be able to disable an extension or roll back to a prior version. Define whether in-flight requests finish on the old instance and when the old instance is closed.

## 16. Common Design Patterns

| Pattern | Role | When Appropriate |
| --- | --- | --- |
| Strategy | Multiple implementations behind one interface, selecting one | Choosing pricing, validation, or classification policies. |
| Plugin/SPI | Discovering and registering implementations from modules/artifacts | Enabling independent provider deployment. |
| Factory | Constructing implementations from typed settings | Separating instantiation from callers. |
| Registry | Mapping stable IDs to providers/factories | Allowlisting and looking up implementations. |
| Chain of Responsibility | Processing multiple rules sequentially | Rules may decide or pass along. |
| Decorator | Wrapping implementations to add behavior | Metrics, logging, caching, validation. |
| Adapter | Translating between two different contracts | Integrating legacy providers or API versions. |
| Template Method | Base class defining algorithm skeleton with limited hooks | Only when inheritance and lifecycle fit the abstraction. |

There is no need to use every pattern at once. Start from the contract and choose the simplest mechanism that meets extensibility needs.

## 17. Anti-Patterns to Avoid

### 17.1. One Generic Hook for Every Behavior

A single `execute(Map<String, Object>)` handling fee calculation, email sending, permission checks, and database writes blurs contracts. Split extension points by capability and responsibility.

### 17.2. Embedding Arbitrary Expressions in YAML

For example, configuration containing `script: "..."` executed in-process turns config into code. If a rule language is needed, design a bounded DSL and controlled interpreter.

### 17.3. Using Plugin Discovery Order as Business Order

Classpath or filesystem order is not a contract. If rule order matters, use explicit priorities/sequences, check for duplicates, and test ordering.

### 17.4. Not Validating Extension Results

Core should never blindly trust that every provider returns valid results. Check critical output invariants before persisting or acting.

### 17.5. Confusing Errors with Business Decisions

No discount, discount rejected, and failure to load policy are three distinct situations. Result models must distinguish them.

### 17.6. Evolving APIs Without Versioning

Adding required fields, changing units, or shifting semantics without migrations breaks deployed extensions. Version APIs and schemas, and provide compatibility tests.

### 17.7. Overly Broad Extension Permissions

Passing entire containers, database connections, or credentials to extensions makes controlling side effects difficult. Grant minimal capabilities and isolate processes when needed.

## 18. Complete Example: Extension Point for Shipping Policies

Suppose core needs to determine transit duration and shipping fees.

Contract:

```java
public interface ShippingPolicy {
    ShippingQuote quote(ShippingContext context);
}

public record ShippingContext(
    Address destination,
    List<PackageLine> packages,
    Instant requestedAt,
    String serviceLevel
) {}

public record ShippingQuote(
    Duration estimatedTransit,
    Money fee,
    String serviceCode,
    List<String> conditions
) {}
```

Semantic contract rules may stipulate:

- `estimatedTransit` is non-negative.
- `fee` matches the store's configured currency.
- `serviceCode` belongs to registered service codes.
- `conditions` contains only published condition codes.
- Policy does not create shipments or collect payment; it only returns quotes.
- If the destination is unsupported, return a typed `Unavailable` result or standardized business error.

Policy selection configuration:

```yaml
shipping:
  policy: regional-standard-v2
  settings:
    default-service-level: STANDARD
    remote-area-surcharge: 15000
```

Core validates configuration, queries the registry, constructs the policy, and invokes `quote(context)`. After receiving the result, core checks invariants before allowing the use case to proceed with creating shipments or computing order totals.

If real-time carrier rates are needed, supply `CarrierRateLookup` as a dedicated capability. Its contract must then define timeouts, transient errors, caching, and retries. The policy still must not gain permission to call arbitrary endpoints.

### 18.1. Swapping Policies Without Changing Core Flow

One store can choose `regional-standard-v2` while another chooses `flat-rate-v1`. Core calls the same interface and handles the same `ShippingQuote` type.

This substitutability is trustworthy only when both providers honor identical semantics: currency, duration units, unavailable outcomes, timeouts, and output conditions. Identical method signatures are insufficient if one provider returns transit time in business hours while another returns continuous hours.

## 19. Workflow for Designing an Extension Point

When part of behavior needs extensibility, follow these steps:

1. **Identify variation:** which policies or transformations truly need to be replaceable?
2. **Protect core responsibilities:** which parts always belong to core and must never be decided by extensions?
3. **Design input/output types:** use snapshots/value objects and meaningful result types.
4. **Write semantics:** preconditions, postconditions, invariants, errors, and effects.
5. **Define capabilities:** what must the extension read or perform?
6. **Design registry/factory:** stable IDs, allowlists, and instantiation rules.
7. **Design configuration schema:** fields, types, bounds, defaults, versions, and unknown-key handling.
8. **Specify lifecycle/concurrency:** singleton vs. per-call, thread safety, timeouts, and shutdown.
9. **Define composition:** single policy vs. multiple policies; priority and conflict resolution.
10. **Design security:** artifact provenance, permissions, secrets, process boundaries, and resource limits.
11. **Publish a contract test kit:** every implementation runs the same test suite.
12. **Observe production:** IDs/versions, latency, errors, fallbacks, and traces.
13. **Plan versioning:** compatibility, deprecation, migrations, and rollbacks.

## 20. Connection to Declarative Programming

Contract-based extension points allow declaring behavioral choices through configuration data while implementations execute calculations or actions behind published APIs.

Example:

```yaml
pricing:
  policy: volume-v1
  settings:
    minimum-items: 5
    rate: 0.05
```

This configuration states that the system intends to use policy `volume-v1` with the declared parameters. It contains no commands to instantiate arbitrary objects, query databases, or run scripts. Registries and factories bind configuration to permitted implementations.

This model supports:

- Swapping policies without modifying core flows.
- Validating configuration before execution.
- Checking types and invariants on exchanged data.
- Constraining capabilities and side effects.
- Testing all implementations against the same contract suite.
- Versioning and deploying providers independently.
- Observing clearly which implementation handled each request.

## Conclusion

A reliable extension point needs explicit contracts covering input/output types, semantics, errors, side effects, lifecycles, concurrency, and versioning. Configuration should select implementations from an allowlisted registry and pass schema-validated parameters; extension code implements behavior within contract boundaries.

Strategy, SPI, factory, registry, decorator, and pipeline are ways to realize extension points. They work effectively only when core defines responsibility boundaries, validates configuration and outputs, grants minimal capabilities, enforces contract tests, and manages compatibility. Such design lets systems vary behavior under strict control without executing arbitrary code from configuration.
