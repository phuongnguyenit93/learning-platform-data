# Extension Points in DSL Architecture

A Domain-Specific Language (DSL) typically begins with a set of syntax and rules sufficient to solve a specific group of problems. As the system sees broader use, new needs emerge: the domain requires new terms, users want to define custom functions, applications need to run the DSL on another platform, or another team wants to integrate their own data.

If every change forces the development team to modify the language core directly, re-test the entire system, and release a new version, the cost of evolving the DSL rises rapidly. DSL architecture must therefore identify places where behavior can be added in a controlled manner. Those designated places or contracts built to accept extensions are called **extension points**.

Extension points help a DSL adapt to varied needs while keeping core syntax and semantics stable. However, the more arbitrary extension is allowed, the harder the language becomes to predict, test, and secure. Good design clearly specifies what may change, who can extend it, how extensions are registered and executed, and how compatibility across versions is managed.

## 1. What Is an Extension Point?

### 1.1. Concept

An extension point is a location in the architecture or a published interface where other components can add functionality without directly altering the core orchestrating components.

For example, a pricing DSL might provide built-in functions such as **min**, **max**, and **round**. When a domain needs to add a **customerDiscount** function, the architecture can allow registering the new function through an API. The parser and execution engine retain their roles; the new function is invoked through the contract defined by the DSL.

An extension point typically has:

- **Contract:** describes what the extending component must provide.
- **Integration point:** specifies at which stage of the DSL lifecycle the component is called.
- **Registration mechanism:** defines how the system discovers and activates the extension.
- **Execution rules:** define ordering, scope, permissions, and error handling.
- **Compatibility rules:** describe how the extension behaves across versions.

An extension point can be an API, an interface, a registry, a pipeline hook, a set of registerable functions, or a plugin format. Not every extension point needs a dynamic plugin mechanism.

### 1.2. Distinguishing Extension Point, Extension, and Extension Mechanism

These three concepts are related but distinct:

| Concept | Meaning | Example |
|---|---|---|
| Extension point | Location or contract where the architecture allows adding behavior | `FunctionProvider` interface |
| Extension | Concrete component implementing that contract | `customerDiscount` function supplied by the sales module |
| Extension mechanism | How extensions are registered, loaded, authorized, and invoked | Registry, dependency injection, or plugin loader |

For instance, a system may expose the `FunctionProvider` interface as an extension point. A module implements this interface to supply new functions. A registry is the mechanism that finds and registers modules. The three work together, but the terms should not be used interchangeably.

### 1.3. Why Design Extension Points?

Extension points are useful when:

- Multiple teams need to add functionality to the same DSL.
- Different applications need to share the language core while having their own sets of functions or data.
- A DSL needs to support multiple backends or execution environments.
- Domain rules change frequently and must be decoupled from the core.
- An organization wants to develop modules independently without editing central source code.

If a DSL has only one user, a small scope, and infrequent changes, a fixed set of capabilities may be simpler. Extension points are worth the investment only when diverse needs or development lifecycles create real value.

## 2. DSL Architecture and Extensible Locations

A typical DSL architecture can be divided into stages:

1. Ingest DSL text or definitions.
2. Perform lexical and syntactic analysis.
3. Build an Abstract Syntax Tree (AST).
4. Check semantics, types, and references.
5. Lower to an Intermediate Representation (IR), if any.
6. Optimize or transform the model.
7. Generate code or execute.
8. Collect results, diagnostics, and telemetry.

These stages create multiple spots capable of accepting extensions. Not all spots need to be opened up. Each extension point should address a concrete need and maintain clear responsibility boundaries.

~~~mermaid
flowchart TD
    A["DSL Source"] --> B["Lexer and Parser"]
    B --> C["AST"]
    C --> D["Semantic and Type Checking"]
    D --> E["Intermediate Representation (IR)"]
    E --> F["Optimization and Transformation"]
    F --> G["Backend or Runtime"]
    G --> H["Results"]
    X1["Syntax additions"] -.-> B
    X2["Domain types and functions"] -.-> D
    X3["Transformation passes"] -.-> F
    X4["Backend / Adapter"] -.-> G
    X5["Tooling and diagnostics"] -.-> C
    X5 -.-> H
~~~

The diagram shows that extension points can exist across multiple stages. Each point should affect only the stage it is responsible for, preventing plugins from arbitrarily mutating internal state across the entire pipeline.

## 3. Common Categories of Extension Points

### 3.1. Lexical and Syntactic Extensions

Syntax extension points allow a DSL to accept additional keywords, statement constructs, or expression forms.

For example, a rule DSL initially supports only:

~~~text
rule HighValueOrder {
    when order.total > 1000000
    then order.markForReview()
}
~~~

Later, users want a **within** construct to express temporal conditions:

~~~text
rule RecentCustomer {
    when customer.lastOrderDate within last 30 days
    then customer.applyLoyaltyBenefit()
}
~~~

To support new syntax, the architecture can provide grammar modules, parser extensions, or a macro mechanism. It is necessary to define clearly:

- Which keywords can the new syntax use?
- Can it collide with existing keywords or identifiers?
- Do operator precedence rules and parsing strategies change?
- Can the new syntax nest inside existing constructs?
- How are syntax error positions identified and explained?

Grammar extension is powerful yet carries high risk. Two plugins adding a construct or claiming the same keyword can leave the parser unable to disambiguate. Consequently, many DSLs keep a stable core grammar and allow extensions via registered functions, operators, or data structures rather than letting plugins arbitrarily modify the grammar.

Another option is macros or extension syntax declared within a namespace. Macros typically transform syntax before semantic checking; thus, transformation capabilities must be bounded and source locations preserved so error messages still point to what the user wrote.

### 3.2. Extending Built-in Functions and Operators

This is a popular extension point because the DSL keeps its grammar unchanged while expanding expressive power.

For example, a pricing DSL might allow registering:

- Domain functions: **customerTier(customer)**.
- String functions: **normalizeCode(value)**.
- Date/time functions: **businessDaysBetween(start, end)**.
- Specialized math functions: **taxAmount(netPrice, region)**.

An extension function must declare its name, parameter count and types, return type, null-handling rules, side effects if any, and permission requirements.

A function descriptor might look like:

~~~text
function taxAmount(
    netPrice: Money,
    region: Region
): Money
~~~

During semantic checking, the DSL can verify argument counts and types before execution. If functions are only registered at runtime without type signatures, many bugs will surface only when expressions execute.

New operators can also be registered, provided precedence, associativity, operand types, and AST representation are defined. Avoid allowing multiple plugins to redefine the same symbol with conflicting semantics.

### 3.3. Extending Data Types and the Domain Model

A DSL can allow applications to provide new domain types, such as:

- Money for monetary values.
- Distance for distances.
- Customer for customers.
- GeoPoint for coordinates.
- BusinessCalendar for working calendars.

A new data type must specify how values are constructed, compared, converted, validated, and displayed in error messages. If the DSL supports operators, specify which operations are valid for that type.

For example, adding two Money values must check for matching currencies. Comparing Distance values may require unit normalization. If a type is registered only by name without clear semantics, the DSL might accept expressions that make no sense in the domain.

Type extension points can also allow registering schemas or object types accessible to the DSL. This limits the data surface: expressions only see published properties instead of accessing arbitrary internal fields of the application.

### 3.4. Extending Semantic Checks and Validation Rules

After the parser builds an AST, a DSL often needs checks that syntax alone cannot express:

- Does the variable or property name exist?
- Is the function called with the right parameter types?
- Is an operation valid in the current context?
- Does the user have permission to reference that data?
- Do two rules conflict under a known set of conditions?

The architecture can expose a validator API allowing modules to register extra checks. For example, a finance module can verify that expressions do not compare differing currencies; an order management module can forbid calling a shipping action when order status is invalid.

A validator should receive a parsed model and return a list of diagnostics. It needs explicit read access and should mutate the model only if the contract permits it. Validators arbitrarily mutating the AST can cause outcomes to depend on execution order.

### 3.5. Extending the Pipeline with Transformation Passes

Some DSLs lower the AST to an Intermediate Representation (IR) before codegen or execution. The IR provides a stable boundary for adding analysis and transformation steps.

A pass can:

- Normalize expressions.
- Replace domain function calls with canonical operations.
- Optimize constant conditions.
- Attach metadata for tracing.
- Lower a high-level model into one suited for a backend.

For example, the expression:

~~~text
order.total > 1000000 && order.status == PAID
~~~

can be normalized into a strongly typed expression tree before a backend converts it into a query or executable code.

Passes must declare inputs, outputs, preconditions, and ordering compatibility. If two passes modify the same node or depend on each other's outputs, the pipeline must enforce an explicit order. Never let arbitrary plugin load order determine program semantics.

### 3.6. Extending Backends and Codegen Targets

A DSL may need to run on multiple platforms:

- Generating Java source code.
- Generating SQL for multiple database management systems.
- Generating configuration for a workflow system.
- Compiling into bytecode or an intermediate format.
- Executing directly with an interpreter.

The backend is a natural extension point if the DSL has a sufficiently stable IR. A backend takes a validated model and produces output for a concrete environment.

For example, the same customer-filtering expression can be compiled into SQL when running against a database or into a Java predicate when processing in memory.

~~~text
DSL source
    |
    v
AST -> Semantic Analysis -> IR
                         /    \
                        v      v
                 SQL Backend  JVM Backend
                        |      |
                        v      v
                    SQL Query Java Code
~~~

Backends must preserve semantics. If a comparison in the DSL handles null values by a specific rule, every backend must implement equivalent behavior or publish limitations. Otherwise, the same DSL can yield different outcomes depending on where it runs.

### 3.7. Extending the Runtime and Adapters

For interpreted DSLs, the runtime can expose extension points for:

- Resolvers to look up data or variables.
- Function dispatchers to invoke domain functions.
- Adapters accessing external systems.
- Swappable clocks or time sources for testing.
- Logging, tracing, and metrics hooks.
- Limiters for execution time, memory, or step counts.

Adapters decouple the DSL from details of specific services. For example, the DSL may request **customer.creditScore()** via an interface; the application supplies an adapter fetching data from the active credit system.

The runtime should control when and with what permissions adapters are called. An expression must not automatically gain network access, file reads, or data writes merely because a plugin was registered.

### 3.8. Extending Developer Tooling

A DSL can publish metadata so IDEs or external tools can provide:

- Syntax highlighting.
- Auto-completion for keywords, functions, and properties.
- Navigation to definitions.
- Live error checking while authoring.
- Auto-formatting.
- Generating documentation and diagrams.
- Debugging or inspecting expression values.

A function registry can serve as a single source of truth for the parser, validator, runtime, and IDE. When **taxAmount** is registered, the authoring tool can display its signature and description.

If tooling metadata diverges from the runtime contract, users may see completion suggestions for a function that fails at runtime as nonexistent. Therefore, metadata should be generated from or read from the same definition source.

### 3.9. Extending Data and Service Integrations

Many DSLs need to work with data residing in external systems. Extension points can allow registering:

- Data sources.
- Schemas or catalogs.
- Name resolvers.
- Protocol adapters.
- Format converters.
- Authentication or authorization mechanisms.

For example, a query DSL can support adding a **warehouse** data source via an adapter. Expression authors see only the published source name and schema, while the adapter handles connecting to the real system.

Integrations must define timeouts, connection errors, query limits, pagination, data types, and access permissions. Never let the DSL hide operational constraints that can heavily impact the system.

## 4. Designing Contracts for Extension Points

### 4.1. Contracts Should Be Small and Focused

An extension interface should describe only the exact responsibility being added. For example, a function provider does not need access to the parser, backend, or security configuration.

Small contracts ensure:

- Extensions are easy to implement.
- The DSL core depends minimally on module internals.
- Independent testing is easier.
- Modules can be replaced or upgraded without affecting unrelated parts.

Avoid creating a bloated general-purpose interface with dozens of methods that every plugin must implement even when needing only a small subset.

### 4.2. Declare Inputs and Outputs Explicitly

Every extension point must define:

- Input data types.
- Output data types.
- Whether data is mutable or read-only.
- Whether multiple outputs can be returned.
- How errors and warnings are represented.
- Rules for null, time, and resources.

For example, a validator should accept a typed AST or node and return diagnostics with error code, severity, source location, and message. If a validator merely throws a generic exception, upstream tools struggle to aggregate and display errors consistently.

### 4.3. Avoid Depending on Internal Classes

If plugins directly access internal parser classes or unpublished AST structures, any refactoring of the DSL core can break plugins.

Expose stable APIs at the boundary:

- Public interfaces or data types.
- Factories to construct extension objects.
- Registries or contexts providing only required permissions.
- API versions with which plugins must be compatible.

Internal classes remain free to evolve as long as they are outside the public contract.

### 4.4. Define Ownership and Lifecycle

The contract must state who creates, who closes, and who owns the resources of an extension.

For example, a plugin may open a connection to an external system upon initialization. The architecture must specify when `initialize` is called, when new requests stop arriving, and when `close` is called.

Avoid letting multiple components close the same resource without clear ownership rules. For shared objects, clearly specify lifecycle scope: per application, per DSL session, or per single execution.

### 4.5. Identifiers and Namespaces

Function names, data types, operators, and plugins can collide. Use namespaces or qualified identifiers:

~~~text
sales.customerDiscount(customer)
finance.taxAmount(amount, region)
shipping.estimatedDays(destination)
~~~

Namespaces prevent collisions and clarify functional origin. Define rules for imports, aliases, precedence on name clashes, and error reporting for ambiguous references.

## 5. Mechanisms for Registering and Loading Extensions

### 5.1. Static Registration

For small applications, extensions can be registered directly when initializing the DSL:

~~~java
DslEngine engine = DslEngine.builder()
    .registerFunction(new TaxAmountFunction())
    .registerType(new MoneyTypeProvider())
    .registerValidator(new OrderRuleValidator())
    .build();
~~~

Advantages:

- Explicit configuration at compile or startup time.
- Easy to locate where extensions are registered.
- Easy to control which capabilities are enabled.
- No complex plugin loader needed.

The limitation is that the application must know about and link directly to the required modules. With many products or optional modules, registration lists can grow long.

### 5.2. Dependency Injection

In applications using dependency injection, extension providers can be registered as beans or services. The DSL core receives the list of providers via constructor or registry.

This leverages framework lifecycle and configuration. However, avoid coupling the DSL core directly to a specific DI container. Keep the core API independent, and let a framework adapter translate beans into extension providers.

### 5.3. Plugin Discovery

For systems needing to load independent modules, plugin discovery can be done via metadata, service loaders, or module directories.

A plugin manifest might describe:

~~~yaml
id: sales-functions
version: 2.1.0
extensionApi: 1
provides:
  - functions
  - types
requires:
  - dsl-core: ">=3.0 <4.0"
~~~

This is an illustrative format. A production system must specify schema, signatures or trust sources for the manifest, dependency resolution, and policies for incompatible plugins.

Plugin discovery must answer:

- Where are plugins located?
- Who is authorized to install or enable plugins?
- Are signatures or publisher origins verified?
- How are duplicate plugin IDs handled?
- If a plugin fails to initialize, does the application continue running?
- Can plugins be unloaded or replaced while the system is live?

### 5.4. Registries and Lookup

A registry manages registered extensions. For example, `FunctionRegistry` maps function names and signatures to their providers.

A registry should support:

- Registration and conflict checking.
- Lookup by name and signature/types.
- Listing metadata for tooling.
- Identifying the source providing a capability.
- Freezing configuration after engine startup if runtime stability is required.

If the registry allows runtime mutations, specify synchronization rules and the impact on already-compiled DSL programs. In many systems, creating an immutable registry per engine instance is far more predictable.

## 6. Example: Building an Extension Point for DSL Functions in Java

Suppose a DSL can call domain functions. We want applications to register different functions without modifying the interpreter.

### 6.1. Declaring the Contract

An interface can be defined:

~~~java
public interface DslFunction {
    String name();

    List<ValueType> parameterTypes();

    ValueType returnType();

    DslValue invoke(List<DslValue> arguments, EvaluationContext context);
}
~~~

`DslFunction` describes the function name, parameter types, return type, and execution behavior. `EvaluationContext` provides data or permissions granted for the current evaluation.

In a real system, the contract may need descriptions, versions, side-effect policies, timeouts, or cancellation hooks. Add only what is necessary and has clear semantics.

### 6.2. Implementing a Function

Illustrative tax calculation function:

~~~java
public final class TaxAmountFunction implements DslFunction {
    @Override
    public String name() {
        return "taxAmount";
    }

    @Override
    public List<ValueType> parameterTypes() {
        return List.of(ValueType.MONEY, ValueType.DECIMAL);
    }

    @Override
    public ValueType returnType() {
        return ValueType.MONEY;
    }

    @Override
    public DslValue invoke(
            List<DslValue> arguments,
            EvaluationContext context) {
        Money netPrice = arguments.get(0).asMoney();
        BigDecimal rate = arguments.get(1).asDecimal();
        return DslValue.money(netPrice.multiply(rate));
    }
}
~~~

This is an interface illustration. A complete implementation must validate argument counts, currency units, precision, rounding, and value bounds per domain rules.

### 6.3. Registering and Calling the Function

The application registers the provider:

~~~java
FunctionRegistry functions = new FunctionRegistry();
functions.register(new TaxAmountFunction());

DslEngine engine = DslEngine.builder()
    .functionRegistry(functions)
    .build();
~~~

DSL authors can write:

~~~text
let tax = taxAmount(order.netPrice, 0.10)
~~~

During semantic checking, the engine looks up the `taxAmount` signature and validates argument and return types. At runtime, the runtime dispatches the call to the registered provider with the appropriate context.

Crucially, the parser does not need to know how tax is calculated. The parser merely parses the call into an AST node; the semantic analyzer checks the signature; the runtime dispatches the call through the registry.

### 6.4. Separating Metadata from Behavior

IDEs or documentation may need to describe functions without executing them. Therefore, in larger designs, metadata can be separated into a descriptor:

~~~java
public record FunctionDescriptor(
    String qualifiedName,
    List<ValueType> parameterTypes,
    ValueType returnType,
    String description
) {}
~~~

A provider supplies both a descriptor and an implementation. Editor tooling reads the descriptor to show suggestions; the runtime uses the implementation to evaluate.

This separation keeps tooling from having to instantiate business behavior just to inspect function signatures.

## 7. Managing Ordering and Conflicts Across Extensions

### 7.1. Name Collisions

Two plugins may both register a `discount` function. If the registry silently picks the last loaded plugin, outcomes can change depending on startup order.

Common resolutions:

- Reject duplicate name registrations.
- Require namespaces.
- Allow explicit aliases in configuration.
- Explicitly designate the preferred provider.

For functionality affecting business outcomes, rejecting conflicts and requiring qualified names is usually safer.

### 7.2. Pipeline Ordering

Transformation passes may depend on one another. For instance, pass A attaches metadata that pass B must read. The pipeline must declare dependency relationships or a fixed order.

Never rely on directory listing order or OS enumeration order as execution order. Ordering must be an explicit part of configuration or contracts.

If a dependency cycle exists among passes, the engine should report a configuration error before processing DSL programs.

### 7.3. Policy When a Plugin Fails

A plugin may fail during initialization, validation, or execution. Classify failures into:

- Configuration errors preventing the engine from starting.
- Errors within a specific DSL program.
- Transient failures of a service called by the plugin.
- Internal bugs in the plugin.

The system should record plugin ID, stage, source location if applicable, and error code. Never let an internal exception leak sensitive information or crash the entire process unexpectedly.

Depending on criticality, the application can refuse to start, disable optional modules, or fail the current execution. This policy must be published so operators know what happens during incidents.

## 8. Compatibility and Version Management

### 8.1. Extension API Versioning

When extension contracts change, already-compiled plugins may become incompatible. API versions can be published independently of product versions:

- DSL version: syntax and semantics written by users.
- Extension API version: contract for extension modules.
- Plugin version: concrete implementation release.
- Runtime version: execution environment for plugins.

These versions are related but do not have to increment together.

### 8.2. Compatible vs. Breaking Changes

Examples of usually compatible changes:

- Adding an optional default method to an interface if supported appropriately by the platform.
- Adding optional metadata.
- Adding a new non-colliding function.

Examples of potentially breaking changes:

- Changing the signature of a required method.
- Changing the meaning of a data type.
- Changing null-handling rules.
- Changing pass ordering in a way that alters transformation outputs.
- Changing exception-handling or permission rules.

Do not judge compatibility solely by whether code compiles. A plugin may still compile while producing different outputs because semantics changed.

### 8.3. Deprecation Rules

When replacing an extension point, provide a transition period:

1. Publish the new API.
2. Mark the old API as deprecated.
3. Provide migration guides and examples.
4. Emit warnings when legacy plugins are loaded.
5. Remove the old API only after the announced version milestone.

For DSLs with long-lived stored content, also consider compatibility with older programs. A compatibility parser or migration tool may be needed to upgrade content to new syntax.

### 8.4. Checking Compatibility on Plugin Load

Plugin manifests should declare supported API version ranges. The loader must verify compatibility before initializing the plugin.

If a plugin requires an incompatible API, the engine should report which plugin failed, which version it requires, and the current version. Never silently skip the plugin, because the DSL could run with missing functionality that users assumed was enabled.

## 9. Security and Reliability of Extension Points

Extensions may execute code inside the application process or access data processed by the DSL. Therefore, plugins represent an important trust boundary.

### 9.1. Do Not Trust Plugins by Default

Third-party plugins or modules from other teams may contain bugs, unexpected behavior, or malicious code. Load modules only from sources approved by the organization.

Safeguards can include:

- Verifying publisher origins and artifact signatures.
- Controlling permissions to install and enable plugins.
- Recording module versions and checksums.
- Scanning dependencies and known vulnerabilities.
- Isolating plugins in separate processes if high isolation is needed.

### 9.2. Grant Permissions by Least Privilege

Do not pass the entire application context to every plugin. A function that only reads tax rates should not receive permission to send emails, read files, or write to databases.

Specific capabilities can be granted:

- Read access to a specific dataset.
- Permission to invoke a configured adapter.
- Permission to emit a specific event type.
- Quotas on call counts or execution time.

The runtime passes only the capabilities the extension genuinely needs.

### 9.3. Resource Limits

An extension function may run slowly, allocate excessive memory, or call services in a loop. The runtime needs appropriate limits such as:

- Timeouts.
- Memory or evaluation step budgets.
- Maximum function call counts.
- Maximum return payload size.
- Cancellation when the session or request ends.

A caller-side timeout does not necessarily stop running plugin code. For untrusted plugins, consider process isolation or an execution environment capable of enforcing hard limits.

### 9.4. Controlling Side Effects

DSL functions can be designed as pure, meaning identical inputs yield identical outputs without mutating external state. Pure functions are easier to optimize, test, and evaluate.

If side effects such as issuing payments or updating data are required, declare them explicitly and define error handling, retries, idempotency, and transaction behavior.

Never let an expression look like a simple calculation while silently triggering external actions. Function names, metadata, and permissions should make behavior transparent to users.

### 9.5. Isolating Errors and Sensitive Data

Error messages from plugins may contain internal paths, connection details, or user data. The runtime layer must sanitize diagnostics before exposing them externally.

Logs should capture enough detail for troubleshooting while obeying data protection policies. Do not log full input payloads or secrets just for debugging convenience.

## 10. Testing and Observing Extensions

### 10.1. Contract Tests

Each extension point should have a contract test suite verifying:

- Providers implement all required methods.
- Metadata is valid.
- Input and output types are consistent.
- Errors are returned in the specified format.
- Initialization and resource cleanup lifecycles behave properly.

Contract tests enable independent plugins to verify compatibility before integrating with the application.

### 10.2. Integration Tests

Integration tests verify that extensions work correctly with the real parser, semantic analyzer, runtime, or backend.

For example, for `taxAmount`, verify:

- The function appears in engine metadata.
- The parser recognizes the function call.
- The semantic analyzer checks the signature accurately.
- The runtime invokes the right provider.
- Return values and rounding error cases behave properly.

### 10.3. Conflict and Ordering Tests

Include tests for two plugins registering the same name, a plugin depending on another plugin, and two ordered passes.

Results must be deterministic across restarts, independent of filesystem or environment ordering.

### 10.4. Security and Limit Tests

Test scenarios such as:

- A plugin calling an ungranted capability.
- A plugin exceeding allowed execution time.
- A plugin returning a wrong type or oversized payload.
- A plugin throwing an unexpected exception.
- A plugin accessing a closed resource.
- A plugin leaking sensitive data into diagnostics or logs.

### 10.5. Operational Observability

The engine should expose information so operators know:

- Which plugins are loaded.
- API versions and plugin versions.
- Which extension points are registered.
- Execution latency and invocation frequency.
- Errors or timeouts broken down by plugin.
- Provenance of functions or types currently in use.

This metadata aids incident investigation without turning on overly verbose logging for entire DSL programs.

## 11. Choosing an Appropriate Level of Extensibility

Not every DSL needs a full plugin system. You can adopt extensibility incrementally:

| Level | Mechanism | Best suited when |
|---|---|---|
| 1 | Fixed set of functions and types | Small DSL, single app, infrequent changes |
| 2 | API to register providers at startup | App has optional modules sharing the same release lifecycle |
| 3 | Dependency injection or service discovery | Multiple internal modules contribute capabilities |
| 4 | Plugins with manifests and API versions | Modules developed and released relatively independently |
| 5 | Out-of-process or sandboxed plugins | Untrusted code isolation or strict resource bounds required |

Each higher level increases flexibility alongside implementation, testing, operational, and security costs. Start with the simplest mechanism that meets current needs while keeping contracts clear enough to evolve later.

### 11.1. Questions Before Creating an Extension Point

Before publishing an extension point, clarify:

1. Which need is recurring or likely to arise across multiple modules?
2. Which part of the architecture actually needs to change or be supplemented?
3. Can it be met with existing configuration or APIs?
4. What are the input, output, and permission contracts?
5. Must extensions be loaded dynamically, or can they register at startup?
6. Are there ordering or conflict-resolution requirements?
7. Who owns compatibility and plugin support?
8. How does the system handle faulty or incompatible plugins?
9. Are isolation and resource limits needed?
10. What tooling supports testing, observability, and debugging?

If you cannot answer these questions yet, the extension point may be premature or lack clear responsibility boundaries.

## 12. Principles for Sustainable Extension Point Design

### 12.1. Open the Right Places, Not Everything

A DSL core stays more stable when grammar, AST, and core semantics are tightly controlled while domain functions, adapters, and backends extend via APIs. Exposing all internal structures turns every refactor into a compatibility risk.

### 12.2. Favor Explicit Contracts

Method names and data types should clearly express responsibility. Avoid generic interfaces like `execute(Object input)` when concrete input and output types can be used.

### 12.3. Preserve Consistent Semantics

Extensions must not make the same expression mean different things depending on module load order or environment, unless differences are explicitly configured and documented.

### 12.4. Make Errors Diagnosable

Diagnostics should include stable error codes, severity, source location, extension ID, and enough context for users to fix issues. Never rely on internal exception messages as a public contract.

### 12.5. Manage Lifecycles and Resources

Define initialization, active usage, draining, and shutdown clearly. Resources like connections, threads, or file handles must have an explicit owner.

### 12.6. Maintain a Compatibility Policy

API versions, support windows, and deprecation processes must be published. Semantic changes require regression tests and migration documentation.

### 12.7. Secure by Least Privilege

Provide only needed data and capabilities. Bound resources and isolate extensions when trust boundaries demand it.

### 12.8. Document with Runnable Examples

Each extension point should have a minimal implementation example, registration guide, test approach, and error examples. Examples should be automatically tested to prevent staleness.

## 13. Design Scenario: Shared Rule DSL Across Departments

Suppose an organization uses a DSL to express rules across sales, finance, and shipping domains. All applications share a common parser, AST, and core runtime.

Each domain needs its own capabilities:

- Sales needs functions to determine customer tiers and promotions.
- Finance needs a `Money` type, tax rules, and rounding.
- Shipping needs a `Region` type, business-day calculators, and route lookup adapters.

A possible design is:

~~~text
                    DSL Core
        Parser - AST - Type Checker - Runtime
                       |
                 Extension Registry
             /            |             \
            v             v              v
       Sales Module  Finance Module  Shipping Module
       - Functions   - Money Type   - Region Type
       - Validators  - Tax Rules    - Route Adapter
~~~

Modules share contracts yet can be released independently within API version constraints. An application enables only the domain modules it needs.

When a module loads, the engine checks ID, API version, duplicate names, and dependencies. The registry exposes metadata to the semantic analyzer and IDE. The runtime grants only the capabilities matching the current application.

For example, the sales application can call `sales.customerDiscount`, yet does not automatically gain access to `shipping.routeLookup` unless the shipping module is enabled and permission is granted.

This design keeps the DSL core free of department-specific business details. However, it introduces responsibility for managing contracts, versions, permissions, and cross-module conflicts. If the organization only has one small application, the overhead of a modular architecture like this may be unnecessary.

## 14. Self-Assessment Questions

1. How does an extension point differ from an extension and an extension mechanism?
2. Why is extending functions usually less risky than letting plugins modify the grammar directly?
3. Which stages in a DSL pipeline can provide extension points?
4. Why is an IR a useful boundary for building multiple backends?
5. Which issues must a registry resolve when multiple plugins register capabilities?
6. Distinguish static registration, dependency injection, and plugin discovery.
7. Why should a plugin declare its extension API version?
8. How can least privilege be applied to a DSL function?
9. What tests are needed for an extension point?
10. When does a DSL need only a provider registration API, and when does it need a plugin loader or sandbox?

## Conclusion

Extension points are contracts or designated locations designed to add capabilities to a DSL. They can reside in syntax, functions, data types, semantic checks, transformation pipelines, backends, runtimes, developer tooling, or integration layers.

A good extensibility architecture clearly defines responsibilities, inputs and outputs, registration, lifecycle, execution ordering, permissions, and compatibility policies. The level of extensibility should match actual needs: a simple provider API may suffice for a single application, while independent plugins and sandboxes are warranted only when corresponding requirements exist. By keeping contracts small, semantics stable, and security boundaries explicit, a DSL can grow across domains without letting the language core become unmanageable.
