# Limitations of Dynamic Projections, Proxies, Querydsl, or Kotlin in AOT Environments

In Spring Data Commons, `Repository`, derived queries from method names, pagination, sorting, projections, and auditing allow applications to access data through shared abstractions. Many abstractions rely on type metadata, proxies, reflection, or store-specific integration components. When moving an application to AOT, those mechanisms must be evaluated in a model where many decisions must be determined at build time.

This lesson belongs to the **Versions and AOT** chapter and focuses on four areas where limitations commonly arise: dynamic projections, proxies, Querydsl, and Kotlin. The goal is to recognize what remains dynamic at runtime, what must be declared or generated ahead of time, and how to design repositories so behavior can be verified on the target artifact.

There is no blanket conclusion that all four areas fail under AOT. Support levels depend on the combination of Spring Framework, Spring Boot if used, Spring Data, the datastore module, integration libraries, and native build tools. Accordingly, the examples below illustrate design principles; they do not replace checking support for the specific version set in your project.

## 1. Distinguishing AOT Processing from Native Image

### 1.1. AOT Pre-Processes What Can Be Known from Application Configuration

Spring's AOT processing analyzes the application during the build phase to generate initialization code and required metadata. With Spring Data, information about repositories, domain types, query methods, and projections can feed into related processing steps, depending on the version and module.

The key point is the application structure observable by AOT: which beans exist, which repository types are declared, and which conditional configurations are active. If the application only decides to add an entirely new repository type or bean after the artifact has been built, that structure may not be included in the analysis output.

This does not mean every value must be fixed at build time. Query parameters, page numbers, page sizes, valid sort keys, or filter values can still vary at runtime. Separate **varying data** from **the type set and initialization mechanisms the program needs**.

### 1.2. Native Image Adds Constraints on Type Sets and Metadata

Native image builds the program from code and types reachable during analysis. Reflection, resources, and JDK dynamic proxies may require additional metadata when tooling cannot infer usage. You cannot assume arbitrary class loading or runtime class generation behaves like a standard JVM.

AOT processing and native compilation are related yet not synonymous. An application may run on a standard JVM, run with AOT-generated initialization code on the JVM, and still fail in the native executable due to an uncovered reflection path.

| Mode | Value of Testing | What Remains Unproven |
| --- | --- | --- |
| Standard JVM | Repository logic and mapping work in JVM config | AOT processing capability and native metadata |
| JVM using AOT output, if supported by tooling | Generated configuration and initialization code can run | Full constraints of the native runtime |
| Native executable | Real behavior of the native artifact on executed cases | Uninvoked projection, query, or configuration branches |

A single successful startup only shows the tested startup path worked. It does not prove that a rarely used projection, a specific Querydsl query, or a Kotlin constructor branch is valid.

## 2. Risk Map of the Four Feature Areas

| Group | What May Need to Be Known Upfront | Risk When Too Dynamic | Primary Mitigation |
| --- | --- | --- | --- |
| Dynamic projections | Target types and object construction | Type passed via `Class<T>` is unanalyzed or lacks required metadata | Bound target types and test each type |
| Proxies | Interfaces, interface combinations, callable methods | Runtime proxy differs from what was supported or declared | Use framework integration mechanisms and test real proxies |
| Querydsl | Q-types, integration libraries, query execution path | Q-type exists yet mapping or integration still needs dynamic mechanisms | Test the entire chain from code generation to query execution |
| Kotlin | Constructors, nullability, Kotlin metadata, proxy creation if any | Bytecode and language rule differences mishandled by mappers or tools | Use clear Kotlin models and verify mapping on the target artifact |

Spring Data Commons provides shared abstractions; modules such as JPA, MongoDB, or JDBC govern many execution details. Test results in one module do not automatically become guarantees for another.

## 3. Dynamic Projections: Generic Does Not Mean an Unbounded Type Set

### 3.1. Mechanism on Repositories

Example of a repository declaring a dynamic projection:

```java
import java.util.List;
import org.springframework.data.repository.Repository;

public interface PersonRepository extends Repository<Person, Long> {
    <T> List<T> findByLastName(String lastName, Class<T> projectionType);
}
```

Illustrative target types:

```java
public interface NamesOnly {
    String getFirstName();
    String getLastName();
}
```

```java
public record PersonSummary(String firstName, String lastName) {
}
```

The caller selects the result type:

```java
List<NamesOnly> names =
        repository.findByLastName("Nguyen", NamesOnly.class);

List<PersonSummary> summaries =
        repository.findByLastName("Nguyen", PersonSummary.class);
```

`Class<T>` lets Spring Data identify the projection type for the corresponding invocation when the signature meets dynamic projection detection rules. It does not by itself prove that every class potentially passed in is supported by the datastore module or already has appropriate metadata in a native image.

Also distinguish a projection-selector parameter from a parameter used inside the query itself. When Spring Data recognizes a `Class` parameter as a dynamic projection selector, that parameter is not treated as an ordinary query parameter. If you genuinely need to pass a `Class` value into a query, design the signature according to the module's rules and avoid conflating the two roles.

### 3.2. Three Questions to Answer for Each Target Type

1. **Does the framework recognize this type during processing?** Types appearing explicitly in repository signatures are generally easier to analyze than class names read from runtime configuration. Specific dynamic projection handling must still be checked against the version set in use.
2. **Is there an appropriate result-construction mechanism?** Interface projections typically need proxies; DTOs need suitable constructors or mapping paths. A class existing in the binary does not mean every constructor needed via reflection is ready.
3. **Does the datastore module build and map the result properly?** Field selection, query rewriting, constructor invocation, or tuple return behavior depends on the module and query type.

These are three separate layers of issues. Adding a reflection hint for a DTO does not fix a broken query or a projection form unsupported by the module.

### 3.3. A Finite Selection Set Is Easier to Control Than Arbitrary Class Names

An API accepting a class name from a request and using `Class.forName(...)` to pick a projection makes target types hard to determine. If a class is supplied only after build time, metadata cannot turn a native executable into an arbitrary JVM-like class-loading environment.

A more testable design maps a business selection to a predefined projection set:

```java
public enum PersonView {
    NAMES,
    SUMMARY
}
```

```java
public Object findPeople(String lastName, PersonView view) {
    return switch (view) {
        case NAMES -> repository.findByLastName(lastName, NamesOnly.class);
        case SUMMARY -> repository.findByLastName(lastName, PersonSummary.class);
    };
}
```

The `Object` return type here is only to keep the selector example concise. In real APIs, use clear return contracts per endpoint or a unified response model. Notably, grouping branches with `switch` tells you which types to test, yet by itself does not guarantee AOT automatically generates all metadata for every projection.

When an application only has a few stable needs, methods with concrete return types can be clearer:

```java
public interface PersonRepository extends Repository<Person, Long> {
    List<NamesOnly> findNamesByLastName(String lastName);
    List<PersonSummary> findSummaryByLastName(String lastName);
}
```

Descriptive words between `find` and `By` distinguish the two methods; the condition still filters on the `lastName` property. This naming does not guarantee every module supports the same projection mapping styles. Separately verify signatures and result types in the module in use.

### 3.4. Closed, Open, and Nested Projections Have Different Surfaces

For interface projections declaring only accessors matching properties, the framework has a relatively clear property set to analyze. Open projections using expressions, such as `@Value` with SpEL, may additionally depend on extra properties, beans, or method invocations. Nested projections can pull in additional interfaces and access paths.

Do not turn this observation into a rule that "closed projections always work natively and open projections never do." Outcomes depend on concrete support. What you need to do is test all accessors, expressions, and nested projections the application actually uses.

For DTOs, an explicit constructor is generally easier to analyze. Java records have canonical constructors suited to value models, yet records are not exempt from mapper, parameter name, or module query-rewriting requirements. DTOs with multiple constructors need unambiguous constructor selection according to Spring Data rules.

## 4. Proxies: Distinguish Repositories, Projections, and Domain Objects

### 4.1. Different Proxies Solve Different Jobs

In an application, the word "proxy" can refer to several objects:

- **Repository proxies** dispatch interface calls to query methods, repository fragments, or base implementations.
- **Projection proxies** supply interface projection accessors from an underlying data source.
- **Domain object or ORM proxies**, if used by the module and provider, serve specific features such as lazy loading.
- **Application- or library-added proxies**, such as a wrapper for logging or interception.

These groups do not share a single configuration. A hint for a projection does not resolve an ORM proxy. Changing how proxies are created in one infrastructure layer does not guarantee all repositories and projections switch mechanisms accordingly.

### 4.2. JDK Dynamic Proxies Need the Exact Interface Combination

JDK dynamic proxies operate on interfaces. For native image, proxy creation must be analyzed by tooling or backed by appropriate metadata. The framework may contribute information automatically for cases it supports.

An easily missed point is that the actual proxy may implement additional infrastructure interfaces. Seeing only the business interface and declaring a proxy hint for that interface alone may not match runtime requirements. If manual registration is required, determine the exact list and order of interfaces used by runtime rather than guessing from the repository name.

Do not register a huge set of all interfaces in the application just to make errors disappear. A mismatched registration does not substitute for the required registration; overly broad hint sets also make it harder to identify whether the framework or custom code lacks support.

### 4.3. Class-Based Proxies and Bytecode Generation Require Separate Inspection

Class-based proxies can involve subclass generation. A subclassing mechanism that works on the JVM may not be supported the same way in a native runtime. Some integrations may pre-generate or handle them specially; verify that capability with the exact framework and provider.

Two practical conclusions follow:

- Interface-based design usually clarifies repository contracts, yet does not automatically ensure all related proxies have metadata.
- Reflection hints do not grant arbitrary runtime bytecode generation. If a library needs that mechanism without a corresponding AOT path, change the integration or implementation approach.

### 4.4. When to Use Runtime Hints?

Prefer AOT mechanisms and hints provided by Spring Data, datastore modules, and compatible libraries. Only add application hints when a concrete need is identified—such as custom code reading a known DTO via reflection.

The example below illustrates registering constructors and public methods for a specific DTO. This is an example of Spring Framework's hints API, not a mandatory configuration for every Spring Data DTO:

```java
import org.springframework.aot.hint.MemberCategory;
import org.springframework.aot.hint.RuntimeHints;
import org.springframework.aot.hint.RuntimeHintsRegistrar;

public final class PersonReflectionHints implements RuntimeHintsRegistrar {
    @Override
    public void registerHints(RuntimeHints hints, ClassLoader classLoader) {
        hints.reflection().registerType(
                PersonSummary.class,
                MemberCategory.INVOKE_DECLARED_CONSTRUCTORS,
                MemberCategory.INVOKE_PUBLIC_METHODS);
    }
}
```

Register the registrar with an appropriate configuration, for example:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.ImportRuntimeHints;

@Configuration(proxyBeanMethods = false)
@ImportRuntimeHints(PersonReflectionHints.class)
class PersonNativeConfiguration {
}
```

If the framework already supplies enough metadata, this registration may be unnecessary. If the failure lies in proxies, resources, query rewriting, or class generation, adding a reflection hint for `PersonSummary` may also be irrelevant. Narrow registrations to the exact members required by the execution path.

Runtime hints have distinct scopes for reflection, proxies, resources, and other tool-supported metadata types. One kind of hint does not replace all the others.

## 5. Querydsl: Generating Q-Types Completes Only Part of the Processing Chain

### 5.1. Two Activities Often Confused

Querydsl generates metamodels such as `QPerson` during the build via appropriate annotation processing. The program then uses this metamodel to build typed query expressions.

Conceptual example when the module in use supports `QuerydslPredicateExecutor`:

```java
import org.springframework.data.querydsl.QuerydslPredicateExecutor;
import org.springframework.data.repository.Repository;

public interface PersonQueryRepository
        extends Repository<Person, Long>,
                QuerydslPredicateExecutor<Person> {
}
```

```java
QPerson person = QPerson.person;
Iterable<Person> result = repository.findAll(
        person.lastName.eq("Nguyen"));
```

`QPerson` is build-time generated code and must be present in the corresponding compilation. However, Q-type existence does not prove that obtaining the query executor, translating expressions to queries, mapping results, and integrating with the provider are all native-compatible.

### 5.2. The Entire Chain Must Be Verified

```text
Domain model
    -> annotation processing
    -> Q-types generated and compiled
    -> datastore module Querydsl integration
    -> query construction and execution
    -> result or projection mapping
    -> native artifact executes this call path
```

Points to distinguish:

| Symptom | Scope to Inspect |
| --- | --- |
| `QPerson` not found at compile time | Annotation processor, compilation order, generated sources, and dependencies |
| Cannot create repository or query executor | Module integration capability, bean configuration, and library versions |
| Entity query runs yet DTO projection fails | Projection mechanism, constructors, and result mapping |
| Runs on JVM yet fails natively on a query | Metadata, dynamic mechanisms, or limits of a specific integration path |

Do not lump all four situations into "missing reflection hint." Q-type generation failures occur before native runtime; a hint cannot recreate source code missing from the compilation step.

### 5.3. Expression Styles Affect Metadata Requirements

In the Querydsl ecosystem, projection styles may use constructors, setters, fields, or pre-generated constructor expression code. They have different reflection surfaces. You cannot conclude all Querydsl projection styles share identical requirements merely because they return the same DTO.

Generated code for constructor expressions can make constructor calls more explicit on some execution paths. Even so, it does not prove providers, serializers, request binding, or Spring Data integration have eliminated dynamic dependencies. Test the real execution path instead of inferring from one piece of generated code.

Similarly, building a predicate directly with Q-types and building a predicate from HTTP parameters via binding mechanisms are two different paths. The second path can introduce additional property access, conversion, and metadata. A passing hand-written predicate does not cover binding.

### 5.4. Alternatives When an Integration Path Does Not Fit

If the current Querydsl and module combination does not yet support a requirement on the target artifact, you can narrow down to:

- Derived queries for stable business criteria, such as filtering by last name and status.
- Explicitly declared queries in the datastore module in use.
- Repository fragments with implementations using query APIs supported by the module in the target environment.

Example of a simpler contract:

```java
List<PersonSummary> findSummaryByLastNameAndActive(
        String lastName, boolean active);
```

This choice reduces contract dynamism, though projection and mapping still need testing. If the system genuinely needs flexible filter combinations, define a filter model with supported fields and operators, then test translating that model into the module's query API. Filter values can remain dynamic without permitting arbitrary Java types.

## 6. Kotlin: Inspect Constructors, Nullability, and Proxies per Module

### 6.1. Kotlin Does Not Mean AOT Incompatibility

Spring Data supports Kotlin models within specific scopes. AOT does not make every `data class` unusable. Issues lie in the combination of Kotlin bytecode, language metadata, how Spring Data maps objects, and the specific provider.

Illustrative domain model for a module supporting constructor mapping:

```kotlin
data class Person(
    val id: Long?,
    val firstName: String,
    val lastName: String,
    val nickname: String? = null
)
```

This example illustrates a value model and nullability. It is not an entity template to copy verbatim across all modules; identifier, constructor, and annotation rules still depend on the datastore.

Questions to verify include:

- Which constructor is chosen to instantiate the object?
- Are parameter names and metadata needed for mapping available in the artifact?
- How are nullable and non-null parameters handled with real data?
- Are default parameter values used by the mapper in the case under test?
- Does part of the integration require Kotlin reflection or related Kotlin dependencies?

A dependency appearing on the classpath does not automatically guarantee every reflective call through it is supported in a native executable.

### 6.2. Default Values Are Not a Universal Data Fix

Suppose `nickname` has a default value. Whether the mapper omits a parameter to use the default value depends on the mapping mechanism and data provided by the module. Do not assume every `null` column or field will be replaced with Kotlin's default value.

In particular, `null` data for a non-nullable `String` property can be a mismatch between schema and domain model rather than an AOT failure. Compare identical data on JVM and native to establish the boundary. Do not add reflection hints to mask an incorrect nullability contract.

### 6.3. `final`, `open`, and No-Arg Solve Different Problems

Kotlin classes and methods are `final` by default. If an integration mechanism needs to generate subclasses, this characteristic can affect proxies. Interface projections and repository interfaces have different contracts from entities or beans requiring class-based proxies.

Compiler plugins such as `all-open` or `no-arg` should only be applied according to the requirements of the technology in use:

| Mechanism | Related Purpose | What It Does Not Solve Automatically |
| --- | --- | --- |
| `all-open` or selective class-opening mechanism | Permits inheritance per plugin and annotation rules | Reflection metadata or proxy generation in native runtime |
| `no-arg` or plugin for appropriate persistence models | Generates no-argument constructors per config rules | Constructor mapping across all Spring Data modules |
| Runtime hints | Declares specific dynamic access for known types | Language rules, entity contracts, or missing framework support |

You do not need to make every Kotlin class `open` or add no-arg constructors to every `data class`. For constructor-mapped models, an explicit primary constructor may be the right choice. For ORMs with specific entity and proxy requirements, satisfy those exact ORM requirements.

### 6.4. Kotlin Projections and Coroutines Are Separate Branches

A Kotlin DTO with a constructor used for mapping differs from an interface projection returning Kotlin nullable types. Both require mapping verification, while interface projections also have a corresponding proxy path.

If a repository uses `suspend` or `Flow`, verify coroutine support of the datastore module along the AOT/native execution path. Do not treat synchronous repository results as evidence for coroutine repositories. Likewise, switching to coroutines does not eliminate metadata requirements for domain types or projections.

## 7. How Do Pagination, Sorting, and Auditing Relate?

Shared abstractions must still pass through concrete execution paths:

- `Pageable` and `Sort` hold values that can vary at runtime. Page numbers or sort directions do not need to be fixed at build time. Sort property paths must still be valid and their interpretation by the module must be supported.
- `Page<Projection>` adds the projection mapping path; when count queries are needed, both the data query and the count query must work.
- Auditing can go through callbacks, listeners, property access, or time/user providers. Depending on the module, that path must be verified during writes.

For example, an application testing only `findById` has not covered populating `createdBy` on inserts or mapping a page of DTOs. Test scope should follow the features the application actually delivers to users.

Nor should you conclude all sorting mechanisms share the same AOT surface. `Sort.by("lastName")` and an API capturing property names via method references or proxies can take different mechanisms. If a project uses the latter, verify that exact API and version set in the target environment.

## 8. How to Test for Sufficient Evidence

### 8.1. Lock Down Configuration Before Comparing

Record versions of Spring, Spring Data, datastore modules, JDK, native tools, Querydsl, and Kotlin if present. Use the exact same schema, test data, and business conditions when comparing JVM against native.

Configurations affecting bean presence must be applied consistently during the AOT build. Connection values or environment settings can vary through supported mechanisms, yet do not assume a runtime profile can inject bean structures into an artifact that AOT never processed.

### 8.2. Build a Matrix by Feature Branch

| Test Case | Data or Operation | Evidence to Collect |
| --- | --- | --- |
| Derived query returning domain type | With results and with no results | Query conditions and basic mapping are correct |
| Each permitted dynamic projection | Invoke each `Class<T>` individually | Correct type, fields, and working accessors |
| Nested or open projection, if used | Traverse full nested path or expression | Proxies and related dependencies work |
| DTO with constructor | Populated fields, nullable fields | Constructor selection and mapping are correct |
| Querydsl | Real predicates, projections, and binding if used | Both query building and result mapping work |
| Kotlin | Nullability, default parameters, coroutines if used | Language behavior and mapping match contracts |
| Pagination and sorting | First page, empty page, supported keys | Data, ordering, and accurate totals if `Page` |
| Auditing | Insert and update if application uses them | Audit fields populated properly |

You do not need to build every mathematical combination across features. Prioritize distinct execution paths, especially paths with proxies, constructors, or separate binding.

### 8.3. Verify on the Final Artifact

A meaningful cycle includes:

1. Run corresponding business cases on the JVM as a baseline.
2. Produce AOT outputs with the target application configuration; inspect generated code and metadata when diagnosing.
3. Build the native artifact with the chosen toolchain.
4. Run key cases on the native executable, including calling accessors after the repository returns results.
5. Compare contents, result types, pagination, and errors against expected contracts.

Calling a repository and discarding the return value may fail to trigger projection access or lazy mapping. Test cases must read the fields the application actually uses.

JVM metadata collection tools can help discover dynamic accesses missed by static analysis. Collected data depends on executed paths, so it does not replace bounding the projection set and testing natively.

## 9. Symptom-Based Diagnosis

| Symptom | Hypothesis to Check First | Appropriate Action |
| --- | --- | --- |
| Native boots, second projection fails | Target type branch was not fully processed | Check the second type, proxy or constructor, and module support |
| Fails immediately when creating proxy | Interface combination or proxy mechanism unsupported | Identify whether proxy belongs to repository, projection, or provider before adding metadata |
| Q-type not found during build | Annotation processing or generated sources | Fix Q-type generation and compilation step |
| Q-type exists yet query fails natively | Integration, provider, or result mapping | Isolate returning entities vs. returning DTOs to pinpoint failing layer |
| Kotlin fails even on JVM | Constructors, nullability, or persistence contract | Fix model and data before investigating native |
| Works on JVM, Kotlin DTO fails natively | Metadata or object-construction path support | Identify constructor and actual invocation mechanism |
| Adding reflection hint does not change error | Missing another metadata kind or missing capability | Read root cause and minimize example to the failing path |

A useful sequence is to identify the execution path, locate the responsible component, and then verify that component's support and metadata. Avoid changing projection types, providers, and Kotlin configuration simultaneously, as it becomes hard to tell which change fixed the issue.

## 10. Example Design Decision for a List Screen

Suppose an HR administration screen needs two views of data: a list of names and summary info. Users can filter by last name, paginate, and choose from a few published sort keys.

A controllable design under AOT includes:

1. Explicitly declaring the two allowed projections and the datastore module responsible for executing them.
2. Using two repository methods with concrete return types, or a dynamic projection with a finite list of target types if the integration supports it.
3. Mapping UI choices to known types; never turning class names from requests into arbitrary Java types.
4. Testing data pages and reading every accessor of each projection on the native executable.
5. If Querydsl is needed, additionally testing the exact Querydsl path used in the screen, including binding or DTO projections if present.
6. For Kotlin DTOs, adding test cases for nullable data and constructors matching the model.

If the second projection fails only on native, you can investigate its proxy or constructor in isolation without revisiting all filter criteria. If the integration does not yet support dynamic projection selection, switching the two branches to concrete return contracts keeps business requirements clear while narrowing dynamic points.

Making choices explicit gives the build process more information and helps maintainers pinpoint the exact paths that must continue to be verified during upgrades.

## 11. Misconceptions to Avoid

- **"Having AOT means no more reflection."** Some paths still use reflection; what matters is having support mechanisms and appropriate metadata.
- **"Passing `SomeDto.class` is definitely enough."** A referenced type does not automatically prove every constructor, proxy, and mapping path is valid.
- **"Q-types are generated code, so Querydsl automatically runs natively."** Generated code is only one link in the query execution chain.
- **"Kotlin only needs all-open and no-arg."** Those two mechanisms do not replace constructor mapping, nullability, or library AOT support.
- **"Hints can fix every native limitation."** Hints describe supported dynamic access; they do not add a runtime capability that a library or environment lacks.
- **"A successful build means repositories are tested."** Only paths actually executed and checked against expected outputs provide behavioral evidence.
- **"If one module works, others will too."** Shared abstractions do not erase differences among mappers, query engines, and providers.

When working with Spring Data Commons in AOT, keep the required type set explicit, distinguish metadata from execution capability, and verify each critical repository path on the target artifact. Dynamic projections, proxies, Querydsl, and Kotlin must be evaluated against the exact mechanisms your application uses and the chosen version set.
