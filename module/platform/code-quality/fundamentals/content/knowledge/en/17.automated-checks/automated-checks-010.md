# How API Models, Annotations, and Context Shape Check Results

## Learning objectives

After this lesson, you will be able to:

1. Explain why **automated check results** depend not only on the code snippet under inspection, but also on **API contracts, annotations, tool configurations, and execution context**.
2. Distinguish checks performed by the **compiler**, **static analysis tools**, **annotation processors**, **runtime frameworks**, and **integration tests**.
3. Identify what an annotation **asserts**, **hints**, or **actually enforces**, avoiding confusing metadata with behavioral guarantees.
4. Design API and domain data models so format, value, state, and permission constraints are checked at the right boundaries.
5. Write Java/JUnit tests covering both model contracts and framework execution paths, while spotting **false positives**, **false negatives**, and missing context.

In the **CODE_QUALITY_FUNDAMENTALS** module, the goal is understanding the properties that determine whether source code is **reliable, understandable, and easy to change**. In the **Automated Checks** chapter, we focus on how tools help detect deviations early and consistently.

A Java line may be accepted by the compiler, flagged by a static analyzer, pass unit tests, yet still make the API return wrong results when run with real configuration. That does not automatically mean a tool is "broken." Each tool may simply observe **a different model of the program** and check only the properties within its scope.

**Key takeaway:** Annotations and method names do not turn a promise into a guarantee by themselves. To trust check results, know **who reads the contract, when they read it, at which boundary, and what they verify**.

## 1. What does "API model" mean in automated checks?

An API is more than method names and parameter types. It also carries **semantics, preconditions, postconditions, error contracts, and side effects**.

Example product lookup call:

~~~java
interface ProductCatalog {
    java.util.Optional<Product> findBySku(String sku);
}
~~~

The signature states:
- Input is a **String**.
- Output is an **Optional<Product>**.
- Callers must handle the possibility of an absent result.

Yet the signature does not clarify:
- Is **sku = null** allowed?
- Are SKUs case-sensitive?
- What currency unit does the returned price use?
- Can the query call HTTP/DB and time out?
- Can data be stale due to caching?
- Is concurrent invocation allowed?
- When a dependent service fails, does the API return Optional.empty or throw an exception?

If code assumes **Optional.empty()** also represents a network outage, an infrastructure failure gets disguised as "product does not exist." An analyzer knowing only the Optional type cannot catch all these semantic mismatches on its own.

### Layers of the model

| Model layer | What it describes | Examples | Who can check it? |
| --- | --- | --- | --- |
| **Java types** | Parameter types, return types, callable methods | **String**, **Optional<Product>** | Compiler |
| **Null / domain-value contract** | Allowed values and invariants | Non-blank SKU, positive quantity | Configured static analyzer, validator, unit tests |
| **Protocol contract** | JSON fields, HTTP status, headers, schemas | **product_code**, HTTP 404, API version | Serializer, API contract/integration tests |
| **Behavioral contract** | Outcomes and side effects per scenario | Do not send payment command for failed order | Unit/integration tests and code review |
| **Operational contract** | Timeouts, retries, transactions, caching, concurrency | Run DB write inside transaction, 2-second deadline | Framework/runtime, integration tests, observability |
| **Security contract** | Which principal may perform what on which resource | Only order owner may cancel order | Authorization checks and API tests |

The same snippet can **pass** type checks while **failing** business contracts. This lesson does not push one tool to do everything; it helps design **multiple purposeful layers of verification**.

## 2. One annotation can carry different kinds of meaning

Java **annotations** attach metadata to classes, methods, fields, parameters, type uses, or other declared elements. Actual effect depends on the **annotation definition** and **whether a tool/framework reads it**.

Example:

~~~java
@Override
public String toString() {
    return "example";
}
~~~

**@Override** instructs the compiler to verify the method genuinely overrides or implements a matching supertype method. Yet **@Override says nothing about whether toString()'s return string describes the object accurately**.

Another example:

~~~java
@Deprecated
public void oldOperation() {
    // ...
}
~~~

**@Deprecated** enables tools and compilers to warn when the member is used under matching rules. It does not block calls, remove the method, or guarantee a replacement exists.

### Categorizing by who enforces them

| Annotation group | Examples | Typical processor | What not to infer |
| --- | --- | --- | --- |
| **Understood by compiler** | **@Override**, **@SuppressWarnings** | Java compiler and related tools | Does not check arbitrary business rules |
| **Lifecycle / retention metadata** | **@Retention**, **@Target** | Compiler and annotation/reflection machinery | Does not invoke any validator automatically |
| **Data constraint checks** | **@NotNull**, **@NotBlank**, **@Min**, **@Valid** | Jakarta Bean Validation when activated | Does not mean every object instance is always validated |
| **Protocol mapping** | Jackson's **@JsonProperty** | Configured ObjectMapper reading annotations | Does not ensure clients follow the schema |
| **Transactions / aspects** | Spring's **@Transactional** | Configured transaction proxy/infrastructure | Does not guarantee every call passes through the proxy |
| **Storage mapping** | JPA's **@Column(nullable = false)** | ORM/schema tooling per config | Does not prove the live database enforces that constraint |
| **Extended null/type analysis** | Library nullness annotations | Static analyzers supporting the same model | Not enforced by default by standard javac |
| **Code generation** | Annotations read by annotation processors | Build-time processors | Does not guarantee generated code behaves right at runtime |
| **Testing** | JUnit Jupiter's **@Test** | JUnit engine/discovery and runners | Does not ensure tests are discovered/run if runner config is broken |

**An annotation name is not an environment-independent contract.** For instance, **@NotNull** can come from multiple packages with different handlers and semantics. During review, check **which import**, **which tool**, and **which active scope**.

## 3. Retention, target, and how annotations travel

Java defines three standard **retention policies**:

- **SOURCE:** metadata for source/compile tooling; omitted from class files at runtime.
- **CLASS:** may be recorded in class files, yet not exposed by default via runtime reflection.
- **RUNTIME:** preserved so runtime reflection can inspect it.

**@Target** restricts where an annotation may appear—such as **TYPE**, **METHOD**, **FIELD**, **PARAMETER**, **RECORD_COMPONENT**, or **TYPE_USE**, per its declaration.

Custom example:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface RequiresAudit {
    String action();
}

final class AccountCommands {
    @RequiresAudit(action = "TRANSFER")
    void transfer() {
        // Method example; no audit logging code is wired here.
    }
}
~~~

At runtime, reflection can discover **@RequiresAudit** on the method. Yet **no code automatically writes an audit record merely because the annotation exists**. For the rule to take effect, an interceptor or executor must read the metadata and enforce/log behavior. Otherwise, the annotation is pure description.

### Annotation does not mean code was checked

A common flawed chain of reasoning:

1. "I added **@NotNull**."
2. "Therefore the program can never have null."
3. "If tests pass, every entry path is safe."

In steps 2 and 3, the author skipped **who checks** and **when it checks**. With Jakarta Bean Validation, objects are validated only when a **validator** is invoked or an integrated framework triggers it.

~~~mermaid
flowchart LR
    A[Annotation on code] --> B{Handler present?}
    B -- No --> C[Metadata or marker only]
    B -- Yes --> D{Handled at which stage?}
    D --> E[Compiler / static analysis]
    D --> F[Annotation processor]
    D --> G[Runtime framework / reflection]
    E --> H[Check result within tool scope]
    F --> H
    G --> H
~~~

Each branch has its own limits. The compiler does not know a price table at 2 p.m.; a validator does not prove a transaction committed; unit tests with stubs do not verify a real JSON serializer.

## 4. API boundary: DTOs and domain models have distinct jobs

In an ordering service, incoming data may flow through:

~~~mermaid
flowchart LR
    A[JSON request] --> B[Deserializer]
    B --> C[API DTO]
    C --> D[Boundary validation]
    D --> E[Application service]
    E --> F[Domain model / invariants]
    F --> G[Repository / external API]
    G --> H[Database / Service]
~~~

An **API DTO** describes data shape at the HTTP boundary: field names, types, and basic constraints. The **domain model** protects correctness invariants that must never be bypassed—whether the object comes from HTTP, a message broker, a background job, or internal code.

If invariants exist solely as controller annotations, a background job instantiating domain objects directly can bypass validation. Conversely, checking only inside domain constructors does not solve JSON mapping errors, API field names, HTTP status codes, or request size limits.

### Jakarta Bean Validation example for a DTO

Suppose an API requires a non-blank SKU and quantity from 1 to 100:

~~~java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

record CreateOrderRequest(
        @NotBlank String sku,
        @NotNull @Min(1) @Max(100) Integer quantity) {
}
~~~

Each constraint carries a distinct check:

| Annotation | Primary check | Watch out for |
| --- | --- | --- |
| **@NotNull** | Value must not be null | Allows empty or whitespace-only strings |
| **@NotBlank** | String contains at least one non-whitespace char per validator | For character sequences, not arbitrary types |
| **@NotEmpty** | Supported container/string is non-null and non-empty | Does not automatically forbid whitespace-only strings |
| **@Min(1)** | Number is not less than 1 | In Bean Validation, **null is valid** for this constraint; pair with **@NotNull** if required |
| **@Max(100)** | Number does not exceed 100 | Does not check actual warehouse stock limits |
| **@Size(...)** | Size of supported type within validator range | Not identical to byte limits or display-character width |
| **@Pattern(...)** | String matches a regex | Does not confirm the SKU exists in the catalog |
| **@Valid** | Cascades validation into nested objects | Validation itself must still be triggered |

Using **Integer** instead of **int** lets a missing **quantity** field map to null so **@NotNull** catches it after deserialization, depending on deserializer config. With primitive **int**, omitted fields may bind to default `0` or fail mapping depending on config; never assume behavior without testing on your actual setup.

**Note:** Jakarta Bean Validation provides the specification and API; a matching **provider** such as Hibernate Validator must be on the classpath, and code or frameworks must invoke the validator. This snippet **does not validate when simply calling its constructor**.

## 5. Invoking the validator: results depend on the call site

The following unit test runs constraints through a real validator instead of merely eyeing annotations:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import jakarta.validation.Validation;
import jakarta.validation.Validator;
import jakarta.validation.ValidatorFactory;
import org.junit.jupiter.api.Test;

class CreateOrderRequestValidationTest {

    @Test
    void rejectsMissingOrOutOfRangeFields() {
        try (ValidatorFactory factory =
                     Validation.buildDefaultValidatorFactory()) {

            Validator validator = factory.getValidator();
            CreateOrderRequest input =
                    new CreateOrderRequest(" ", 0);

            var violations = validator.validate(input);

            assertEquals(2, violations.size());
            assertTrue(violations.stream().anyMatch(v ->
                    v.getPropertyPath().toString().equals("sku")));
            assertTrue(violations.stream().anyMatch(v ->
                    v.getPropertyPath().toString().equals("quantity")));
        }
    }

    @Test
    void allowsValidShapeButDoesNotCheckBusinessCatalog() {
        try (ValidatorFactory factory =
                     Validation.buildDefaultValidatorFactory()) {

            Validator validator = factory.getValidator();
            CreateOrderRequest input =
                    new CreateOrderRequest("UNKNOWN-SKU", 2);

            assertTrue(validator.validate(input).isEmpty());
        }
    }
}
~~~

This test requires **JUnit Jupiter**, **Jakarta Validation API**, and a **supporting provider** in build config. This lesson runs no build and does not assume those libraries are already installed.

The first test verifies two DTO constraints. The second deliberately shows that **valid format validation does not verify SKU existence**; catalog checks belong in the appropriate business/integration layer.

A mistake to avoid is thinking:

~~~java
new CreateOrderRequest("", 0);
~~~

throws automatically just because the record components carry annotations. Without explicit constructor checks, Java constructs the record cleanly; errors appear only when a **validator is actually invoked** or a framework triggers validation at the boundary.

## 6. Domain invariants: protecting values even outside HTTP

Domain models can enforce essential invariants inside constructors or factories. That complements API validation without duplicating every rule everywhere.

~~~java
import java.util.Objects;

record OrderCommand(String sku, int quantity) {
    OrderCommand {
        Objects.requireNonNull(sku, "sku");
        if (sku.isBlank()) {
            throw new IllegalArgumentException("sku must not be blank");
        }
        if (quantity < 1 || quantity > 100) {
            throw new IllegalArgumentException(
                    "quantity must be from 1 to 100");
        }
    }
}

final class CreateOrderMapper {
    static OrderCommand toCommand(CreateOrderRequest request) {
        Objects.requireNonNull(request, "request");
        // Re-check so we do not rely solely on a framework
        // having run Bean Validation beforehand.
        if (request.quantity() == null) {
            throw new IllegalArgumentException("quantity is required");
        }
        return new OrderCommand(request.sku(), request.quantity());
    }
}
~~~

**OrderCommand** cannot be constructed with `quantity = 0` via this constructor. That guarantee holds at the Java level regardless of whether callers arrive via REST API, messages, or unit tests. Meanwhile, **CreateOrderRequest** continues serving deserialization and clear error reporting at the API edge.

This does not mean repeating every check in every class. Divide responsibilities:

- **Deserializer and DTO validation:** check structure, required fields, and format bounds to return clear input errors.
- **Domain model:** protect invariants that **must always hold** for an object.
- **Application service:** verify current state, permissions, inventory, and conditions tied to mutable system data.
- **Adapters and database:** parameterize queries, control transactions, and enforce storage constraints.

A **@Valid** annotation cannot replace transactions or atomic inventory updates. All these layers may need to coordinate to guarantee reliable outcomes.

## 7. When frameworks handle requests: same DTO, different execution path

Illustrative example with **Spring MVC** and Jakarta Bean Validation:

~~~java
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
final class OrderController {
    private final OrderApplicationService service;

    OrderController(OrderApplicationService service) {
        this.service = service;
    }

    @PostMapping("/orders")
    OrderResponse create(@Valid @RequestBody CreateOrderRequest request) {
        OrderCommand command = CreateOrderMapper.toCommand(request);
        return service.create(command);
    }
}
~~~

**OrderApplicationService** and **OrderResponse** are hypothetical application types omitted from the snippet. This code belongs in a project configured with Spring MVC and Bean Validation integration; it is not a JDK-only example.

On a properly configured HTTP path, the framework can:
1. Read the request body via an appropriate converter.
2. Map JSON into **CreateOrderRequest**.
3. Trigger Bean Validation via **@Valid**.
4. Return a validation error response via error handlers if violations occur.
5. Invoke controller/application logic only when input clears the boundary.

However, if internal code calls directly:

~~~java
controller.create(new CreateOrderRequest(" ", 0));
~~~

**never assume** a direct Java method call goes through the full MVC pipeline. Creating a DTO or invoking a method directly does not trigger framework validators.

### Factors that alter outcomes

| Context | What to check | Risk if overlooked |
| --- | --- | --- |
| **HTTP via Spring MVC** | Are converter, validation provider, **@Valid**, and error handler wired? | Data enters the API without running constraints |
| **Direct method call in unit test** | Does the test run a validator or domain constructor? | Test passes while live HTTP config is broken, or vice versa |
| **Message consumer** | Is validation triggered in the handler or mapper? | Async path bypasses controller checks |
| **Scheduled job** | Is legacy/DB data validated when needed? | Processes invalid states or old schemas |
| **Internal inter-module API** | Do modules share domain, error, and permission contracts? | Modules bypass invariants when constructing objects directly |
| **Legacy data migration** | Does old data violate current rules? | Batches fail or silently corrupt data |

**The exact same annotation on a DTO is visible everywhere yet active only where configured to execute.** Unit tests, API tests, and job tests can yield different results if execution paths are not equivalent.

## 8. JSON models and serializer config alter API contracts

Suppose Java uses **productCode**, while the public API uses JSON field **product_code**:

~~~java
import com.fasterxml.jackson.annotation.JsonProperty;

record ProductResponse(
        @JsonProperty("product_code") String productCode,
        @JsonProperty("unit_price_vnd") long unitPriceVnd) {
}
~~~

In a Jackson ObjectMapper configured to process annotations, this metadata maps field names to wire format.

Yet a unit test calling only:

~~~java
new ProductResponse("SP-01", 120000L);
~~~

does not prove the actual JSON output is:

~~~json
{
  "product_code": "SP-01",
  "unit_price_vnd": 120000
}
~~~

To protect JSON contracts, write **serialization tests** using an ObjectMapper configured like the application, or **API integration/contract tests** at the HTTP boundary.

### Configuration settings that shift behavior

- **Naming strategy:** snake_case vs. camelCase.
- **Null inclusion:** omitted or serialized explicitly.
- **Unknown properties:** rejected or ignored in incoming payloads.
- **Number coercion:** how stringified numbers or decimals are accepted/converted.
- **Date/time:** formats, timezones, and instant parsing.
- **Polymorphic typing:** reading/writing subtypes and permitted type ranges.
- **Modules/configuration:** support for records, Java time, custom serializers/deserializers.

Never rely on unverified defaults, especially on public APIs or outputs consumed by other systems.

### Tests must check the reverse direction too

A serialization test checking JSON output does not automatically prove **deserializing JSON into Java** works, especially with constrained constructors, null fields, or rejection policies. For input APIs, test the full **deserialize → validate → map to domain** chain and error responses per contract.

Renaming a public field can leave Java compiling and unit tests green while breaking existing clients. That is an **API compatibility bug**, not a Java syntax error.

## 9. Descriptive annotations differ from enforced annotations

### 9.1. OpenAPI and API documentation

Annotations used to generate API docs can describe required fields, examples, and response schemas. Yet **generated docs do not automatically make the server reject invalid requests**. Enforcement requires validators, application logic, or matching runtime checks.

If docs state **quantity >= 1** while code checks only **quantity != null**, the system carries two conflicting models. Test and cross-check documentation against actual behavior.

### 9.2. JPA mappings and database constraints

Example:

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;

@Entity
class CustomerEntity {
    @Id
    private Long id;

    @Column(nullable = false, length = 100)
    private String displayName;

    // Constructors/getters/setters omitted.
}
~~~

**@Column(nullable = false, length = 100)** declares mapping metadata. It may shape generated DDL depending on config and provider, yet **does not prove** the production database carries matching constraints, especially when schemas are managed via separate migrations.

If the real database lacks **NOT NULL** or holds legacy invalid rows, checks inspecting only the entity diverge from live database behavior. Conversely, the database may enforce stricter constraints than annotations and reject data that fake-repository unit tests accepted.

**Separate three questions:** What does the entity declare? What does the actual schema enforce? How do reads/writes behave in reality?

### 9.3. Nullness annotations

Libraries supply **@Nullable**, **@NonNull**, **@NullMarked**, or similar annotations. IDEs, static analyzers, and frameworks can interpret them under differing models.

Never assume every Java compiler rejects calls violating nullness annotations. Java 17 checks the standard type system and **has no universal built-in nullness enforcement across external annotation sets**. When adopting a nullness tool, check:
- Which annotation sets and versions are supported.
- Default scope: package, class, method, or type-use.
- How return values of third-party APIs are inferred.
- Which warnings are enabled and whether they block builds.
- Whether complementary runtime checks or constructor invariants exist.

Sometimes an analyzer sees an annotation yet cannot trace library behavior or reflection. That is a model limit that adding more annotations will not cure.

## 10. @Transactional and method invocation context

A classic example of **call-path-dependent annotation behavior** is Spring's **@Transactional**.

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class PaymentWorkflow {
    @Transactional
    public void recordPayment() {
        // Persist transaction state.
    }

    public void process() {
        recordPayment(); // Internal self-invocation.
    }
}
~~~

In standard **proxy-based Spring transaction management**, an external call passing through the proxy gets wrapped by transaction advice. However, calling **this.recordPayment()** or invoking **recordPayment()** directly from another method inside the same instance typically **bypasses the proxy**, so you cannot assume recordPayment's annotation opens its own transaction on that internal call.

Do not assume this example always runs without any transaction: if **process()** was already called inside an active transaction, recordPayment can participate in that outer transaction. Trace accurately **where transactions start and which execution paths they wrap**.

This illustrates:
- Static inspection seeing **@Transactional** is insufficient to conclude a transaction wraps every path.
- Unit tests invoking methods directly bypass proxy behavior.
- Integration tests with a Spring context and real transaction manager verify actual boundaries.

You can restructure so calls go through a Spring-managed bean boundary, or manage transactions explicitly. Avoid scattering annotations blindly without tracing call paths.

**Note:** Other frameworks or weaving modes behave differently. Inspect your active setup rather than applying a general rule out of context.

## 11. Annotation processors, code generation, and analysis models

Not all annotations are read at runtime. Some run **during the build** to generate Java source or assist compilation.

Common examples:
- Processors generating mapper implementations.
- Tools generating builders or metadata.
- DI annotations with compile-time code-gen processors.
- Frameworks or plugins altering AST/bytecode models during the build.

This raises critical questions:

1. **Is the processor configured and actually executing?**
2. **Does generated code uphold the expected API contract?**
3. **Does the static analyzer read original sources, generated sources, or bytecode?**
4. **Do IDEs and CI use the exact same processor/plugin versions?**
5. **Do incremental builds or caches differ from clean builds?**

When a tool misunderstands generated or transformed code, it can emit **false positives** ("method not found," "uninitialized field"), or **false negatives** by missing runtime logic added later.

Never hand-edit generated files to silence warnings: edits get overwritten on regeneration. Check processor configuration and enforce rules on the **source of generation or appropriate artifacts**.

## 12. False positives and false negatives: results require interpretation

An automated warning is not an absolute verdict; a "PASS" run does not mean zero bugs remain.

### False positives

The tool warns of an issue that, under **actual contracts and execution paths**, does not exist.

Examples:
- Analyzer doesn't realize a factory never returns null and flags a dereference.
- Analyzer misses a library guarantee that inputs are already validated.
- Mismatched Java/framework version config causes inaccurate modeling.

Do not immediately disable the whole rule. Instead:
1. Verify the warning in real context.
2. Express the contract more clearly in code so tools understand it.
3. Configure library/model annotations accurately if supported.
4. Suppress only at **smallest scope** with rationale and evidence.

### False negatives

The tool stays silent while real system risk exists.

Examples:
- DTO carries **@NotNull**, yet a message handler skips running validation.
- Static analyzer sees **@Transactional** yet misses proxy self-invocation.
- Unit tests instantiate DTOs directly without testing real JSON mapping.
- Fake repositories accept data that the real database rejects.
- Analyzer misses reflection or bytecode-weaving plugins.

To cut false negatives, **test real boundaries** and layer checks at other tiers.

### Comparison table

| Symptom | Likely hypothesis | What to verify |
| --- | --- | --- |
| Compiler PASSES yet requests fail | Violated runtime constraint or API contract | Test HTTP mapping, validation, business logic |
| Unit tests PASS yet integration tests FAIL | Fakes/mocks diverge from real dependencies | Adapters, schema, config, transactions |
| Static analyzer flags null though code works | Missing nullness model or guarantee path | Contract, annotation scope, tool config |
| API test PASSES on sample JSON yet clients break | Changed fields, versions, or coercion | Consumer contracts and live payloads |
| Annotation present yet inactive | Missing provider/hook/proxy or direct non-framework call | Check wiring and run runtime tests |
| CI FAILS while IDE is clean | Differing versions, rulesets, build profiles, or classpath | Align environments and configurations |
| CI PASSES yet background job corrupts data | Job follows an untested path | Check message/batch boundaries and invariants |

## 13. When to use @SuppressWarnings?

Java provides **@SuppressWarnings** to instruct supported tools to ignore specific warning categories. However, **it never makes risky code safe**. Dedicated analyzers often use suppression syntax independent of javac.

Example when temporarily using a deprecated API for backward compatibility:

~~~java
final class LegacyAdapter {

    @SuppressWarnings("deprecation")
    String readLegacyValue(LegacyClient client) {
        // Compatibility bridge during API migration.
        return client.oldRead();
    }
}
~~~

**LegacyClient** is a hypothetical type illustrating suppression usage. In real codebases, always:
- Document why the legacy API cannot be replaced yet.
- Keep suppression scope narrow rather than package-wide.
- Keep tests protecting compatibility behavior.
- Track removal conditions once migration finishes.

Never suppress warnings about **data leaks, authorization, unparameterized queries, or dangerous nulls** just to turn CI green without assessing risks and safeguards.

If a rule repeatedly produces valueless warnings, revisit **rule models and configuration** instead of suppressing everywhere.

## 14. Designing layered automated checks

A productive approach combines multiple checks while letting each answer **one concrete question**.

~~~mermaid
flowchart TB
    A[Java source + API contracts] --> B[Compile / annotation processing]
    B --> C[Static analysis / lint]
    C --> D[Unit tests / validator tests]
    D --> E[API contract / serialization tests]
    E --> F[Integration tests with framework and DB]
    F --> G[CI reports results and evidence]
~~~

This diagram illustrates verification layers, not a strict sequential mandate. Many steps can run in parallel; what matters is **knowing which risk each step covers**.

| Check layer | What to check | Insufficient to prove |
| --- | --- | --- |
| **javac** | Types, syntax, overrides, standard annotations | HTTP inputs are valid or transactions work |
| **Static analysis** | Data flows, risky patterns, configured nullness | Full behavior across reflection or networks |
| **Annotation processor** | Generated code or build metadata | Business contracts on live data |
| **Bean Validation test** | Constraints fire when validator runs | Whether real controllers trigger validation |
| **Domain unit test** | Pure invariants and calculations | JSON wire format, DB transactions |
| **Serialization/API test** | Request/response mapping and boundary error codes | Permissions/transactions on real data if mocked |
| **Integration test** | Framework wiring, transactions, ORM, DB, clients | All production loads and rare conditions |
| **Consumer/provider contract test** | Parties agree on schemas and published semantics | Does not replace E2E and operational checks |
| **Security/resilience test** | Context flaws, permissions, timeouts, retries | Does not guarantee zero other vulnerabilities |

### Configuration is part of the result

To interpret a check result, know:
- Which Java/JDK version ran.
- Compiler options, build profiles, and dependency versions.
- Which annotation processors ran and whether they succeeded.
- Ruleset/static analyzer version, severity, and suppressions.
- Test engine, test filters, and which tests were actually discovered.
- Which Bean Validation provider is present.
- Spring/application context, transaction, and serialization config.
- Database schema, migrations, and integration test environment.

A bare "PASS" without knowing **which checks actually executed** carries far less value than a report stating tools, configurations, executed test counts, and verified scope.

## 15. Comprehensive scenario: order API has annotations yet still accepts bad data

A team maintains an order creation API:

~~~java
record CreateOrderRequest(
        @NotNull String sku,
        @Min(1) Integer quantity) {
}
~~~

The controller calls the order service; a background job can also invoke that service directly. After a deployment, orders appear missing SKUs or having invalid quantities.

The team confirms:
- Code compiled cleanly.
- Controller has HTTP mapping annotations.
- Unit tests passing valid DTOs are all green.
- Some requests may bypass the MVC path.
- No tests exercise whitespace-only SKUs or null quantities.
- Some records originate from the background job.

### Analyzing likely causes

**Issue 1 — @NotNull is not @NotBlank.** The string **" "** is non-null, so if business rules forbid blank SKUs, **@NotNull** fails to express the contract.

**Issue 2 — @Min(1) permits null.** When **quantity** is Integer, **@NotNull** is also needed if required. When mappers/unboxing hit null later, unclear errors or behavior occur.

**Issue 3 — No proof validation ran.** DTO annotations mean nothing if the background job calls the service directly without running a validator; controller checks do not protect that path.

**Issue 4 — Missing domain invariants.** If the service lets orders be created without enforcing SKU, quantity, or product state, invalid data crosses the business boundary.

**Issue 5 — Tests cover only valid data.** Green happy-path unit tests prove nothing about error paths, validation pipelines, or database constraints.

### Evidence-based remediation

1. State the contract clearly: SKU required and non-blank; quantity 1–100 or per confirmed business limits.
2. Apply proper DTO constraints, and **ensure validators fire** on every ingestion path.
3. Enforce core invariants in domain constructors/factories rather than relying solely on Spring MVC.
4. Add unit tests for null, blank, zero, negative, and out-of-range inputs.
5. Add HTTP API tests covering mapping, validation, and error responses.
6. Add direct job/consumer tests ensuring they cannot bypass contract boundaries.
7. Check database constraints if storage must uphold invariants unconditionally.
8. Inspect existing corrupted records and plan cleanup if prior schemas/logic admitted bad rows.

Merely **adding an annotation and rerunning a happy-path test** invites recurrence. Quality here comes from **protecting all execution paths with explicit contracts**.

## 16. Short case study: transaction annotation creating false security

A developer writes:

~~~java
@Service
class InventoryService {
    public void confirm() {
        saveReservation();
        publishEvent();
    }

    @Transactional
    public void saveReservation() {
        // Write DB.
    }

    private void publishEvent() {
        // Send event outside DB.
    }
}
~~~

A reviewer sees **@Transactional** and concludes **saveReservation** and **publishEvent** will either both succeed or both roll back. That conclusion is unproven because:

- **confirm()** calls **saveReservation()** from within the same instance; in standard proxy mode, that internal call does not trigger dedicated transaction advice on saveReservation.
- Events sent to external brokers or HTTP APIs typically **do not join database transactions**, even inside transactional methods.
- If publishing fails after the DB commits, DB state and downstream consumers diverge.
- Unit tests mocking repository/publisher miss these boundary failures.

Solutions must start from the **event-delivery guarantee contract** and real boundaries: verify where transactions take effect, write integration tests, and consider **transactional outbox** or suitable patterns when reliable publication is required. Scattering annotations without understanding call paths never solves consistency.

## 17. Workflow to investigate an unexpected automated check result

When a tool reports falsely or misses a defect, resist quick hacks and follow these steps:

### Step 1 — Identify what the check claims

What is the tool asserting? "Possibly null," "wrong property name," "constraint violated," "transaction inactive," or "test failed"?

Never lump all alerts into "bad code."

### Step 2 — Read the underlying contract

What are the Java types? Which package owns the annotation? What are valid domain values? What are the API's null, error, and side-effect rules?

### Step 3 — Find who executes it

Is it javac, a static analyzer, an annotation processor, a Bean Validation provider, a Spring proxy, a Jackson ObjectMapper, or the JUnit engine? Does it run at **compile time**, **test time**, or **runtime**?

### Step 4 — Trace the call path

Does data come from HTTP, messages, or batch jobs? Is the method invoked through a proxy or directly? Are mapping and validation active along the real path?

### Step 5 — Check environment and configuration

Do dependency versions, Java version, build flags, providers, feature flags, and DB schemas match the environment where the bug surfaced?

### Step 6 — Reproduce with a test at the right layer

If JSON mapping failed, test serializer/controller. If transactions failed, test with real context and DB. If pure invariants failed, test constructors and domain methods. If integration contracts broke, use contract tests.

### Step 7 — Fix root cause, then verify effectiveness

Add boundary validation, refine nullness models, clarify contracts, adjust proxy call boundaries, update schemas, or narrow overly broad suppressions. Afterward, verify both success and failure paths.

## 18. Checklist for code review and CI

When a PR adds or edits APIs or annotations, ask:

1. **Which annotations were added, from which libraries and versions?**
2. **Who processes them**, at compile, test, or runtime? Is any wiring required?
3. **What do they actually check**, and what do they skip? (e.g., null vs. blank, format vs. existence.)
4. **Do all entry paths** (REST, messaging, batch, internal) enforce the same invariants?
5. **How do DTOs and domain divide roles**; is there any gap when domain objects are built directly?
6. **Are JSON field names, numeric types, dates, and nulls** backward-compatible with active clients?
7. **Do framework call paths** respect proxy, transaction, and serialization boundaries?
8. **Are there negative tests** for bad inputs and non-framework paths?
9. **Are there integration tests** for guarantees mocks/fakes cannot represent?
10. **Do suppressed warnings** carry rationale and narrow scope?
11. **Does CI run the exact rulesets, processors, and providers** expected in evaluation?
12. **Do PASS reports carry evidence** of executed check counts and covered scope?

If too many answers depend on "the framework usually handles it," that is a sign to test real boundaries rather than piling more annotations into source code.

## 19. Self-practice exercises

### Exercise 1 — Distinguishing annotations from enforcement

A record declares:

~~~java
record AccountInput(
        @NotNull String ownerName,
        @Min(0) Integer balance) {
}
~~~

Answer:
1. Does **@NotNull** forbid an empty string?
2. Does **@Min(0)** forbid **balance = null**?
3. Does instantiating **new AccountInput(...)** trigger Bean Validation?
4. If business rules require a non-blank name and mandatory balance, how would you fix the annotations?
5. If balance must come from the database rather than the client, is validation enough to protect correctness?

**Hint:** Note the differences between non-null, non-blank, and numeric bounds. DTO signatures and annotations do not settle authority over who supplies balance.

### Exercise 2 — API contracts and serializers

Java has field **createdAt** of type **Instant**; partner APIs require JSON field **created_at** formatted as ISO 8601 with an explicit offset.

Identify:
- Which check protects the JSON field name?
- Which check protects timestamp formatting?
- Can passing a unit test that constructs the record prove partners receive the right payload?
- When ObjectMapper configuration changes, which tests must rerun?

**Hint:** Serializer/API integration tests using real configuration are essential; do not test only getters or constructors.

### Exercise 3 — Self-invocation and transactions

A service has **@Transactional** on **save()**, while **execute()** in the same class calls save() directly. Explain why you cannot assume save() opens a transaction in proxy mode, and state which tests or structure protect the contract.

**Hint:** Trace proxy routing and whether an outer transaction already exists, instead of merely reading the annotation.

### Exercise 4 — Reading nullness warnings

A static analyzer reports "possibly null" on:

~~~java
Product product = catalog.findBySku(sku).orElse(null);
return product.price();
~~~

State:
- Why the warning is justified.
- Why adding **@NotNull** to parameter **sku** does not resolve it.
- How to rewrite using **orElseThrow(...)** or handle Optional cleanly.
- Which cases need tests?

**Hint:** Null can originate from the **lookup result**, not only from input parameters.

### Exercise 5 — Zero compile errors yet broken contract

An API renames response field **customerId** to **customerCode**. Java compiles and mocked controller unit tests pass, yet an older mobile app fails to parse responses.

Propose **consumer contract tests**, a compatibility plan, and versioning/aliasing if needed. Explain why formatters or static linters cannot catch this.

### Exercise 6 — Choosing check placement

A message consumer receives orders with non-blank SKU, positive quantity, and account ID. The HTTP API already uses **@Valid** on DTOs, yet the consumer calls the application service directly.

Design check boundaries:
- Schema and validation in the consumer.
- Domain invariants in constructors/factories.
- Account/authorization/state checks in the application service.
- Storage constraints and integration tests.

**Hint:** Never rely solely on annotations active only at the REST controller.

## 20. Self-check questions

**Question 1.** Does an annotation with **RetentionPolicy.RUNTIME** automatically enforce checks at runtime?

*Answer:* No. It only makes metadata visible to runtime reflection. Code or a framework must actively read and enforce the intended semantics.

**Question 2.** Can **@Min(1)** on **Integer quantity** replace **@NotNull**?

*Answer:* No. Under Jakarta Bean Validation, **@Min** allows null; if quantity is mandatory, include a non-null constraint alongside numeric bounds.

**Question 3.** Does a unit test calling a DTO constructor directly prove Spring MVC validation works?

*Answer:* No. You need validator tests or Spring MVC integration tests with the right provider, mapping, and error handling wired.

**Question 4.** If static analysis reports no errors, can we assume transaction annotations apply on every call path?

*Answer:* No. Proxy boundaries, transaction contexts, and runtime wiring may be invisible to the tool's model.

**Question 5.** Why can the same set of annotations behave differently between an IDE and CI?

*Answer:* Because of differences in JDK, plugins, processors, analyzer versions, rulesets, dependencies, classpath setups, or test runners.

**Question 6.** Does **@JsonProperty** make the database create a column with the same name?

*Answer:* No. It belongs to JSON library mapping, not database schema definitions.

**Question 7.** If a JPA entity has **@Column(nullable = false)**, is the production database guaranteed to reject nulls?

*Answer:* Not necessarily. Inspect actual schemas/migrations, database constraints, and write paths.

**Question 8.** Does a passing unit test using a mock repository replace transaction integration tests?

*Answer:* No. Mocks do not execute real transactions, locks, constraints, or SQL mappings.

**Question 9.** What should you do before suppressing a static analyzer warning?

*Answer:* Understand the warning, verify contracts and context, see whether code/config can clarify intent, and suppress only narrowly with rationale if genuinely needed.

**Question 10.** What makes an automated check result meaningful for code quality?

*Answer:* Results must tie to **a concrete contract**, **an identified enforcement mechanism**, **representative context**, and verification that out-of-scope risks are covered at appropriate layers.

## Key takeaways

**API models, annotations, and execution context together determine automated check results.** Java types let the compiler verify syntax and type compatibility; annotations act as metadata, analyzer hints, processor inputs, or framework-enforced constraints; serializer, validator, proxy, and database configurations dictate what happens on live paths. To keep code reliable, understandable, and easy to change, **state contracts clearly, protect invariants at the right boundaries, test both inputs and failure paths, and combine static analysis with unit, contract, and integration tests**. A **PASS** run has value only when you know **what it verified and what it left unverified**.
