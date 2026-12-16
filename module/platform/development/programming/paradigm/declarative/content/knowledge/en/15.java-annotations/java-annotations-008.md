# Differences Between Annotations, Configuration Files, and Specification-Building APIs

In Java, the same intent can be described using annotations attached to source code, using data in a configuration file, or using an API that builds specification objects. All three approaches can be declarative: the author states metadata, policies, or desired structures for a framework or engine to interpret. However, they differ in where information is stored, when it is read, degree of type checking, ability to change while the program is running, and how configuration sources are controlled.

Annotations fit metadata tightly coupled to a program element such as a class, method, field, or parameter. Configuration files fit data that needs to vary by environment or deployment without modifying code. Specification-building APIs fit when structures must be constructed using Java logic, combined from multiple sources, or depend on data known only at runtime.

No single approach is always superior. A system commonly combines all three: annotations describe integration points and stable metadata; configuration files supply environment-specific values; APIs turn validated data into runtime specifications that an engine can execute.

## 1. Three Ways to Describe the Same Intent

Suppose a service needs a retry policy when calling a payment service: attempt at most three times, wait 200 milliseconds between attempts, and retry only certain transient errors.

### Using an Annotation

```java
@Retry(maxAttempts = 3, delayMillis = 200)
public Receipt charge(PaymentCommand command) {
    // Call payment service
    return paymentGateway.charge(command);
}
```

The annotation attaches the policy to a specific method. A framework can read this metadata via reflection, an interceptor, or another annotation processing mechanism and apply retries when the method is called.

### Using a Configuration File

```yaml
payment:
  retry:
    maxAttempts: 3
    delay: 200ms
    retryableErrors:
      - TEMPORARY_UNAVAILABLE
      - RATE_LIMITED
```

The file describes the policy as data. The application binds it into a typed configuration object; values can vary across dev, staging, and production without editing Java methods.

### Using a Specification-Building API

```java
RetryPolicy policy = RetryPolicy.builder()
    .maxAttempts(3)
    .delay(Duration.ofMillis(200))
    .retryOn(Set.of(
        PaymentError.TEMPORARY_UNAVAILABLE,
        PaymentError.RATE_LIMITED))
    .build();
```

The builder API constructs a specification object in Java. The application can create policies per tenant, per transaction type, or from values read from a configuration service. `RetryPolicy` and its builder in the example are illustrative APIs, not classes built into the JDK.

All three represent roughly the same policy, yet where the information lives and its lifecycle differ. The annotation binds to a method; the file is external data; the API creates a runtime object that can be passed to an engine.

## 2. Annotations Are Metadata Attached to Program Elements

An annotation in Java is a form of structured metadata. Annotations can be placed on declarations or type uses per `@Target`; how long metadata persists is governed by `@Retention`.

Example annotation definition:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.METHOD)
@Retention(RetentionPolicy.RUNTIME)
public @interface Retry {
    int maxAttempts() default 3;
    long delayMillis() default 200;
}
```

The annotation declares the names and types of metadata elements. Annotation values must obey Java annotation constraints: primitives, `String`, `Class`, enums, annotations, or arrays of permitted types; defaults must be valid constant expressions. You cannot pass a `Duration` object, a service, or an arbitrary lambda directly into an annotation.

### Annotations Describe Relationships to Source Code

Placement carries meaning: which method is retried, which field needs validation, which class is a controller, or which parameter is injected. This keeps metadata easy to locate right alongside the element it describes.

### Annotations Do Not Execute Themselves

Annotations do not invoke interceptors, open transactions, or validate objects on their own. Another component must read the metadata and define corresponding behavior: an annotation processor, framework scanner, reflection-based engine, proxy, or build-generated code.

If a method has `@Retry` while the application lacks a framework understanding that annotation, method calls run as ordinary Java. An annotation becomes an effective contract only when a supporting executor exists.

## 3. Retention Determines How Far Metadata Persists

`@Retention` determines annotation storage duration:

| Retention | Where metadata exists | Common use cases |
|---|---|---|
| `SOURCE` | Only in source code; not retained in class files | Annotations for the compiler or annotation processors |
| `CLASS` | Written into bytecode, not required to be available via runtime reflection | Metadata for tooling or bytecode processing |
| `RUNTIME` | Readable via reflection while the program runs | Frameworks scanning annotations at startup or runtime |

If a framework needs to call `method.getAnnotation(Retry.class)`, the annotation must have `RUNTIME` retention. If only an annotation processor processes it at compile time, `SOURCE` may suffice. Choosing a higher retention does not give an annotation extra behavior; it only changes metadata observability across stages.

`@Target` is also important: it limits where annotations can be placed, such as `TYPE`, `FIELD`, `METHOD`, `PARAMETER`, `CONSTRUCTOR`, `TYPE_USE`, or other positions. Designing a narrow target prevents using metadata in the wrong context.

## 4. Annotation Processors and Runtime Frameworks Are Different Executors

Annotations can be read at build time or runtime.

**Annotation processors** run during compilation. They read annotations and type information, and can validate rules, generate source code, or emit compile errors. For instance, a processor can detect a declaration missing required metadata and stop the build.

**Runtime frameworks** read annotations at application startup or when handling requests. They can register routes, build dependency graphs, create proxies, invoke validation, or apply interceptors.

These two differ in timing and capabilities. A processor does not need annotations to exist at runtime if its work finishes during the build. A runtime scanner requires metadata to remain present in bytecode. A framework can combine both, such as having a processor generate static metadata so runtime boots faster.

Do not confuse annotations with annotation processors. Annotations are data; processors are programs processing that data.

## 5. Configuration Files Are Data External to Source Code

Configuration files typically use YAML, JSON, properties, TOML, or custom formats. They store values that the application reads and converts into typed objects.

Example Java record for retry configuration:

```java
import java.time.Duration;
import java.util.Set;

public record RetryConfig(
    int maxAttempts,
    Duration delay,
    Set<String> retryableErrors
) {}
```

A configuration file can be parsed into a map or data tree, and a binder converts it into `RetryConfig`. The application should validate types and value ranges before using it, such as requiring `maxAttempts` >= 1 and non-negative `delay`.

### Advantages

- Values vary by environment without modifying source code.
- Operators can manage configuration via deployment or secret/config services.
- Can use profiles, environment variables, command-line arguments, and precedence.
- Configuration can be versioned, reviewed, and audited for changes.

### Limitations

- Files can have syntax errors, missing fields, or wrong value types.
- Data types are usually checked only at parse/bind or runtime validation, not during Java compilation.
- A file may not conveniently express complex configuration logic or runtime data dependencies.
- Requires managing schemas, versions, secrets, provenance, and edit permissions.

Configuration files are data. They should not become places to embed arbitrary Java code and execute it via `eval` or uncontrolled scripts.

## 6. Specification-Building APIs Construct Structures in Java

A programmatic specification API lets the application build objects representing desired intent. The API may use constructors, builders, fluent DSLs, factory methods, or an immutable object graph.

Query specification example:

```java
QuerySpec query = QuerySpec.from("orders")
    .where(allOf(
        equal("status", OrderStatus.PAID),
        greaterThan("total", Money.vnd(500_000))))
    .orderBy(desc("createdAt"))
    .limit(50)
    .build();
```

`QuerySpec`, `allOf`, `equal`, `greaterThan`, and the builders in the example are illustrative APIs. The `query` object describes the source table, conditions, ordering, and limit. A query engine can validate and compile the specification into SQL or another execution plan.

### Advantages

- Leverages Java types, generics, enums, and IDE completion.
- Can construct specifications using conditionals, loops, or runtime data.
- Easy to decompose, reuse, and compose specification fragments.
- Can provide immutable APIs to validate specifications before execution.
- Needs no separate parser for a file DSL if a Java API is expressive enough.

### Limitations

- Specifications can get mixed with construction logic, obscuring final intent.
- Structures built in Java require recompiling and redeploying when construction logic changes.
- Some builder APIs allow constructing invalid combinations, requiring validation in `build()` or a subsequent validation step.
- Environment-specific configuration can scatter across code if data is not externalized.

A specification-building API is not inherently imperative. If the API constructs an object describing "which conditions the query needs" and an engine executes it afterward, the specification remains declarative. If code sequentially opens connections, runs statements, and mutates state step by step, that is an imperative procedure.

## 7. Comparison by Storage Location and Reading Time

| Criterion | Annotation | Configuration file | Specification-building API |
|---|---|---|---|
| Storage location | On declarations/types in code or bytecode | File or config service | Java code constructing objects |
| Reading timing | Compile time or runtime depending on processor/retention | Startup or runtime/reload | When the construction code is called |
| Coupling to code elements | Very tight | Typically indirect via keys/paths | By objects and API calls |
| Changing per environment | Limited if hardcoded in annotation; can pair with config | Convenient | Possible if code reads environment data |
| Type checking | Annotation types checked by compiler; semantics depend on processor/framework | Typically checked at parse/bind/validate | Java compiler assists with types; semantics still need validation |
| Runtime conditional logic | Limited in annotation values | Depends on format and engine, mostly data-oriented | Strong; can use Java logic to construct |
| Tooling | IDE, compiler, reflection, annotation processor | Schema, editor, parser, config inspector | IDE, debugger, type checker, unit tests |
| Audit and edit permissions | Tied to code changes | Can be delegated to ops/config platform | Typically follows code change workflow |
| Reloadability | Code metadata is usually fixed per deployed version | Can support reload if designed by the app | Can instantiate new objects, though replacement mechanism needed |

Do not treat the table as an absolute ranking. Frameworks can cache annotation metadata, config engines can compile files into typed objects, and APIs can take file data and build specifications. What matters is knowing where data originates and who is responsible for checking and applying it.

## 8. Type Safety: How Far Does the Compiler Help?

Annotations have explicit element types. If `maxAttempts` is defined as `int`, writing `maxAttempts = "three"` is rejected by the compiler. However, the compiler does not automatically know `maxAttempts` must be greater than 0 unless a processor or extra check enforces it.

Configuration files typically start as strings or dynamic data trees. A parser may read `maxAttempts: three` as a string and the binder fails because it cannot convert to `int`. If the file has `maxAttempts: -3`, binding may succeed yet range validation must still reject it.

Specification-building APIs leverage the Java type system. Enums prevent typos in status names; generics constrain expression kinds; `Duration` clarifies units better than integers. Still, a `RetryPolicy` object could hold `maxAttempts = -3` if the constructor/builder allows it. Type safety does not replace semantic validation.

A good design uses types to eliminate errors catchable early and uses validation to check relationships or ranges the type system cannot express.

## 9. Example Combining Annotations and Configuration Files

Annotations can mark methods where a policy applies, while files provide environment-specific parameters.

```java
@RetryPolicyRef("payment-default")
public Receipt charge(PaymentCommand command) {
    return paymentGateway.charge(command);
}
```

```yaml
retryPolicies:
  payment-default:
    maxAttempts: 4
    delay: 250ms
    retryableErrors:
      - TEMPORARY_UNAVAILABLE
      - RATE_LIMITED
```

The framework reads `@RetryPolicyRef`, looks up the policy named `payment-default` in the effective configuration, validates the policy, and registers the interceptor. The annotation holds only a stable identifier; values can vary between staging and production.

This design avoids hardcoding all numbers in annotations, yet introduces a constraint: the policy name must exist and have valid types. If the policy is missing, the system should fail at startup or execution-plan creation rather than silently skipping retries.

`RetryPolicyRef` is an illustrative annotation. A real framework must define the annotation, reading mechanism, resolver, validator, and method invocation integration.

## 10. Example Combining Configuration Files and Specification-Building APIs

Configuration files fit storing policy data; APIs fit turning data into typed runtime structures.

```yaml
search:
  defaultLimit: 50
  maxLimit: 200
  allowedSortFields:
    - createdAt
    - total
```

The application reads configuration and creates a policy:

```java
SearchPolicy policy = SearchPolicy.builder()
    .defaultLimit(config.defaultLimit())
    .maxLimit(config.maxLimit())
    .allowedSortFields(Set.copyOf(config.allowedSortFields()))
    .build();
```

Then, each request builds a query spec from the validated policy:

```java
QuerySpec query = QuerySpec.from("orders")
    .where(buildFilters(request.filters()))
    .orderBy(validateSort(request.sort(), policy))
    .limit(clamp(request.limit(), policy.defaultLimit(), policy.maxLimit()))
    .build();
```

The file provides environment-varying values; the API constructs the policy object; request logic uses that policy to build specific specifications. Separating layers by responsibility makes testing and observability easier.

## 11. When Are Annotations Appropriate?

Annotations fit when metadata:

- Is tightly coupled to a class, method, field, parameter, or type.
- Is relatively stable across application versions.
- Has small structure, constrained value types, and compiler support.
- Needs automatic discovery by a framework or processor.
- Benefits from sitting right beside the described element.

Common examples:

- `@NotNull`, `@Size`, and validation constraints.
- `@Entity`, `@Column`, and persistence mapping metadata.
- `@Controller`, `@GetMapping`, and web routing metadata.
- `@Transactional` for frameworks to apply transaction boundaries.
- Custom annotations marking a method or component kind.

Do not use annotations for data that changes frequently per tenant or environment if every change forces recompiling and redeploying the application. Annotations also do not fit large structures, dynamic lists, or complex runtime objects.

## 12. When Are Configuration Files Appropriate?

Files or config services fit when data:

- Varies by deployment environment or tenant.
- Must be changed by operators or administrators without editing source code.
- Consists of values, lists, maps, or policy data with a clear schema.
- Needs versioning, review, audit, rollout, or rollback independent of binaries.
- Can be parsed, bound, and validated before the application uses it.

Examples:

- Endpoints, timeouts, connection pools, and retry limits.
- Feature flags and quota limits.
- Allowed file types or upload thresholds.
- Region code mappings, tax rates, or environment policies.
- Desired state or controller parameters.

Do not let configuration files hold arbitrary logic or plaintext secrets in repositories. For sensitive config, store references to a secret manager or use controlled secret injection.

## 13. When Are Specification-Building APIs Appropriate?

Specification-building APIs fit when:

- Specifications are constructed from runtime data or multiple sources.
- Composition, abstraction, reuse, and Java type checking are needed.
- Structures involve conditionals or loops awkward to express in pure data files.
- Many specification variants must be constructed per user, tenant, request, or capability.
- The engine accepts a stable object model and can validate it before execution.

Examples:

- Criteria APIs for building queries from user filters.
- Builders creating HTTP clients or retry policies.
- Specification patterns for combining domain predicates.
- APIs building constraint models for solvers.
- Fluent APIs creating routes, workflows, or processing plans.

Do not let specification-building APIs turn into order-dependent chains that are hard to observe. If a builder allows calling `execute()` mid-way or mutating objects after an engine uses them, specify a clear lifecycle. Specifications should typically be immutable after building to prevent silent result changes.

## 14. Declarative Specifications and Imperative Code Can Coexist in One API

A fluent API does not automatically make code declarative. Look at the object the API produces and how it is used.

This snippet is declarative:

```java
QuerySpec spec = query()
    .from("orders")
    .where(equal("status", PAID))
    .orderBy(desc("createdAt"))
    .build();

List<Order> result = queryEngine.execute(spec);
```

`spec` describes the query; the engine determines the execution plan.

This snippet is more imperative:

```java
Connection connection = dataSource.getConnection();
PreparedStatement statement = connection.prepareStatement(sql);
statement.setString(1, "PAID");
ResultSet rows = statement.executeQuery();
```

Code directly drives step-by-step JDBC operations. Both approaches are valid; they address different abstraction levels. An application can use a declarative API at the query layer while still using imperative calls inside the execution adapter.

## 15. Validation and Errors Must Be Detected at the Right Stage

The three description styles have different error classes:

| Style | Errors catchable early | Errors requiring runtime checks |
|---|---|---|
| Annotation | Wrong target, wrong value type, processor errors if any | Missing provider, metadata not read, invalid semantics |
| Configuration file | Schema linting or CI checks if any | Parse/bind errors, missing keys, out-of-range values, unreachable secrets |
| Specification-building API | Java syntax errors and many type errors | Invalid specification combinations, missing references, invalid runtime conditions |

Do not wait until the first request to notice a configuration file lacks an endpoint or an annotation references a nonexistent policy. Validate at build time, startup, or specification construction depending on lifecycle and reload needs.

For runtime specifications, provide a `validate()` or `build()` step checking invariants before the engine executes. For annotations, frameworks should report exact classes/methods and unsupported annotations clearly. For files, diagnostics should pinpoint path, source, and type-conversion failures.

## 16. Precedence Order and Source of Truth

When annotations, configuration files, and APIs describe the same property, specify which source is authoritative. For example, an annotation marks a method with policy `payment-default`, a config file defines retry counts, and an API creates a runtime policy after validation.

Avoid having three competing values for the same parameter:

- Annotation declares `maxAttempts = 3`.
- Config file declares `maxAttempts: 5`.
- Builder in code overrides to `maxAttempts(4)`.

Without precedence rules, operators cannot tell which value wins. Choose one of these designs:

1. Annotation only marks policy application; config file is the single source of value truth.
2. Annotation supplies defaults, config file overrides, and API builds the final effective policy.
3. Specification-building API is authoritative; annotation supplies only metadata to pick a factory.

Keep one source of truth per property. If overrides exist, record provenance to explain where the effective value came from.

## 17. Reload and Change Lifecycle

Annotations are tied to code or bytecode versions. Changing annotations generally requires rebuilding and redeploying, unless metadata is generated or transformed by a separate mechanism.

Configuration files can support hot reload. Yet re-reading the file is not enough: the application must build a new snapshot, parse, bind, validate, and publish the snapshot only when valid. If the new config is broken, keep the old snapshot and report an error. Components serving requests also need to know which snapshot they use.

Specification-building APIs can construct new objects whenever input data changes. However, an engine might cache or hold references to old objects; define replacement timing, immutability, and how in-flight requests continue using old or new policies.

| Change type | Annotation | Configuration file | Specification-building API |
|---|---|---|---|
| Edit static metadata | Usually requires build/deploy | Does not necessarily require build | Editing Java logic usually requires build/deploy |
| Change environment values | Inconvenient if hardcoded | Natural | Can read config and rebuild |
| Vary per request | Unsuitable for per-request values | Should not edit files per request | Well suited for creating per-request specs |
| Reload | Per code/framework version | Can support hot reload | Build and swap new objects per lifecycle |

## 18. Security and Modification Permissions

The three description sources carry different risks:

- Annotations are reviewed alongside code, yet a dangerous annotation can enable framework behavior across many methods.
- Configuration files are easier to change during operations, requiring source authentication, authorization, auditing, and secret protection.
- Specification-building APIs may accept untrusted input; do not turn input into arbitrary class names, method names, SQL, or expressions executed without control.

If end users can submit filters or rules, restrict the accepted language and node types. Query builders should use parameter binding; policy builders should validate value ranges; annotation processors or framework scanners should not grant access solely based on unvalidated metadata names.

## 19. Testing Each Source Individually and Combined Results

A solid test suite should verify both individual metadata and final effective specifications:

| Test layer | Contents |
|---|---|
| Annotation tests | Target, retention, default values, reflection metadata, or processor output |
| Config tests | Parsing, binding, defaults, precedence, nulls, profiles, and validation |
| Builder/API tests | Valid combinations, rejected combinations, immutability, and composition |
| Resolution tests | Annotation references map to right policies; override sources apply properly |
| Engine tests | Final specification produces right behavior on the engine |
| Reload tests | Invalid config does not replace healthy snapshots; valid config publishes consistently |
| Security tests | Unauthorized sources cannot override policies or execute arbitrary expressions |

For example, if an annotation selects `payment-default` and the config file declares four retry attempts, tests should confirm the effective policy has `maxAttempts = 4`. If the file lacks the referenced policy, startup tests must verify an error pinpointing the method and policy name.

## 20. Common Combination Patterns

### Annotation + Config

Use annotations to mark where behavior applies, and files to provide environment-specific parameters. Fits retries, transaction policies, routing metadata, or validation groups.

### Config + API

Read data from a file or config service, bind into typed structures, validate, and construct immutable specification objects. Fits query policies, feature rules, quota limits, or solver configurations.

### Annotation + API

Annotations mark component kinds or methods; the framework uses reflection/processors to find declarations and call factory APIs to instantiate runtime objects. Fits plugin registries, route registration, or dependency injection.

### All Three

Annotations supply metadata tied to code; files supply operational values; APIs combine them into specifications understood by an engine. This model is powerful yet requires defining precedence, validation, provenance, and lifecycle clearly.

## 21. Decision Table

| Question | Usually appropriate choice |
|---|---|
| Metadata tied to a specific method/class and rarely changes? | Annotation |
| Values need to vary by environment without rebuilding? | File/config service |
| Structure built from requests or runtime data? | Specification-building API |
| Need compiler to check metadata names and types? | Typed annotation or Java API |
| Operators need to manage independently from source code? | File/config service with schema and audit |
| Need combining multiple Java conditions or reusing objects? | Builder/DSL API |
| Need framework to auto-discover components or methods? | Annotation or build-time metadata |
| Need immutable specifications for engine optimization? | API producing typed specifications |

If answers span multiple rows, combine approaches rather than forcing one source to do everything. What matters is each source having a clear responsibility and final outputs being validated before execution.

## 22. Questions for Reading a Metadata-Driven Java System

When encountering annotations, configuration files, or builder APIs, ask:

1. Does the information live in source code, bytecode, a file, or a runtime object?
2. Which component reads and interprets that information: compiler, annotation processor, framework scanner, binder, or engine?
3. Is metadata read at compile time, startup, or on each request?
4. At which stage are types and value ranges checked?
5. Are there defaults, overrides, or precedence among sources?
6. Is the final specification object immutable and validated before use?
7. Do changes require build/deploy, reload, or merely instantiating new objects?
8. Can provenance be traced, and who is authorized to change values?
9. If metadata or config is invalid, where is the error reported and is context sufficient?
10. Does the engine receive declarative intent, or is the application manually driving step-by-step execution?

Annotations, configuration files, and specification-building APIs can all support declarative programming, yet they solve different parts of the problem. Annotations attach metadata to code, configuration files move data out of binaries, and specification-building APIs construct runtime objects using Java's type system and composability. By choosing the right storage place, executor, and validation timing, applications can keep declarative intent clear, manage environment changes safely, and let engines execute specifications consistently.
