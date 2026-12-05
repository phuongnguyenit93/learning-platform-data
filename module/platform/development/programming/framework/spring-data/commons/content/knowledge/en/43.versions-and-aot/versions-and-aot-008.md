# AOT Repositories, Generated Accessors, and Store Support Scope

## 1. Objectives and Scope of the Lesson

In the `SPRING_DATA_COMMONS` module, we study shared Spring Data abstractions such as Repository, CRUD, derived queries, pagination, sorting, projection, and auditing. This lesson belongs to the **Versions and AOT** chapter, focusing on how those abstractions are prepared when an application uses ahead-of-time processing.

After this lesson, you should be able to distinguish three issues often lumped together as "Spring Data supports AOT":

1. Repository infrastructure being analyzed and prepared before the application runs.
2. Code or metadata for repositories, queries, and property access being generated at a particular point in time.
3. Which capabilities a specific store and version actually support when running on the JVM or in a native image.

These three issues are related yet not synonymous. Having a generated accessor class is insufficient to conclude a repository is optimized by AOT; successfully running a native image also does not prove every query was generated as code at build time.

This lesson presents principles and how to evaluate support capabilities. Release-dependent details—such as the list of stores offering AOT repository generators or option names enabling optimizations—must be checked against the exact version used in your project. Do not apply conclusions from one release by default across all of Spring Data.

## 2. What Is AOT in the Context of Spring Data?

**Ahead-of-time processing** shifts part of the work normally done at startup or runtime into the build phase. Spring AOT analyzes application configuration and produces artifacts for runtime use. Native-image compilation is a separate step, even though it commonly consumes Spring AOT outputs.

In a Spring Data application, startup work may include:

- Discovering repository interfaces and determining domain types and ID types.
- Analyzing method signatures and classifying CRUD methods, query methods, or custom fragment methods.
- Preparing metadata for mapping, projections, and required reflective access paths.
- Preparing bean configuration and appropriate runtime hints.
- For stores and releases with dedicated support, generating additional code or query representations from information known at build time.

AOT can only shift work that has sufficient static inputs. It does not query user data during the build and does not turn every runtime decision into a constant.

| Input or Task | Can It Be Prepared Ahead of Time? | What Remains at Runtime |
| --- | --- | --- |
| Registered `ProductRepository` interface | Types and methods can be analyzed | Obtaining the bean and invoking methods |
| Fixed derived query name | Can be analyzed, depending on processor and store | Binding parameter values and executing the query |
| Projection known from signature | Type information and appropriate hints can be prepared | Constructing results from real data |
| Request `Pageable` and `Sort` | Parameter types can be known | Page number, page size, and sort direction values |
| Logged-in user for auditing | Auditing infrastructure can be prepared | Determining the auditor at operation time |
| Data in the database | Not static AOT data | Reading, writing, constraint checking, and transactions |

A potential benefit is reduced startup work or giving runtime enough information when dynamic discovery is constrained. Actual improvements depend on the application; measure rather than inferring from the mere presence of a generated sources directory.

## 3. Three Mechanisms That Must Be Separated

### 3.1. Preparing Spring Infrastructure via AOT

This is the layer that prepares beans, metadata, and hints for the analyzed application configuration. Runtime hints describe needs such as reflection, resources, or proxies so the relevant tooling can handle them properly.

A runtime hint is not a business algorithm implementation. A hint permitting constructor invocation does not mean that constructor has been replaced by a direct call on every execution path.

### 3.2. Build-Time Repository or Query Optimization

At this layer, a store's processor can use repository metadata to generate artifacts for initialization or execution. The extent of code generation, supported query kinds, and fallback mechanisms depend on the store and release.

Do not assume "AOT repository" always means:

- Every interface is completely replaced by a pre-written Java class.
- All repository proxies disappear.
- Every `@Query`, expression, or custom fragment is fully translated at build time.
- The database uses an execution plan packaged inside the application.

Application-side AOT and database query planning are two different tasks. Drivers, the database, and actual parameters still participate when queries run.

### 3.3. Generated Accessors in Mapping

Spring Data Commons provides abstractions to describe persistent entities and persistent properties. Some mapping paths use generated accessors or entity instantiators to reduce repeated reflection access overhead on the JVM.

Ask immediately: **when is the code generated?**

- Generating or defining classes while the application runs is runtime code generation.
- Generating artifacts during the AOT build process is build-time code generation.
- Having metadata or hints to use reflection is yet another possibility.

The word "generated" by itself does not specify generation timing, nor does it guarantee native image compatibility.

## 4. Visualizing the Lifecycle from Repository to Database

```text
Repository interface + domain type + application configuration
                         |
                         v
               AOT build phase
       Analyze known beans/repositories and metadata
       Prepare hints, code, or query artifacts if supported
                         |
                         v
                Application artifact
         Runs on JVM or compiled natively
                         |
                         v
                      Runtime
       Call repository -> bind parameters -> query store
       -> mapping/projection -> return results to application
```

Not every box in the diagram is handled by Spring Data Commons. Commons supplies shared contracts and infrastructure; the store module, Spring Framework, drivers, and build tools handle their respective parts.

Information present at build time must also match deployment configuration. A repository registered only by a configuration absent during AOT processing may not be included in the prepared artifacts. Do not treat an analyzed bean configuration as arbitrarily dynamic after the build.

## 5. Repository Example: What Is Static, What Is Dynamic?

Suppose domain `Product` has properties `id`, `name`, `status`, and `createdAt`. The repository uses Commons contracts:

```java
import java.util.List;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, Long> {

    Page<Product> findByStatus(ProductStatus status, Pageable pageable);

    List<Product> findByNameStartingWith(String prefix, Sort sort);
}
```

The example assumes the store in use supports the corresponding keywords, return types, and special parameters. Having the same abstraction in Commons does not create an identical feature set across all stores. Mapping annotations on `Product` are chosen per store and cannot be inferred solely from the interface above.

Static information includes:

- Domain type `Product` and ID type `Long`.
- Property names `status`, `name`, and method name structure.
- Return types `Page<Product>` or `List<Product>`.
- Presence of `Pageable` and `Sort` in signatures.

Dynamic information includes:

- The `status` chosen in a specific request.
- The `prefix` value the user searches for.
- The current page, page size, and requested sort properties.
- Data, transactions, and database responses.

If the store's AOT processor supports this derived query, it can leverage the static parts. That does not eliminate input validation and parameter binding when invoking the repository.

Invocation example:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

Page<Product> page = repository.findByStatus(
        ProductStatus.ACTIVE,
        PageRequest.of(0, 20, Sort.by("createdAt").descending()));
```

Points to keep accurate when explaining the result:

- Page indices in `PageRequest` start at `0`.
- Returning `Page` requires total element count information; depending on the execution path, the store may need an extra count query. Do not claim there are always exactly two queries in every scenario.
- AOT does not automatically create indexes on `status` or `createdAt`.
- Permitted sort properties should be controlled at the application boundary; AOT does not replace request validation rules.

## 6. Generated Accessors: Property Access Is Not Querying

### 6.1. What Do Accessors Solve?

Suppose the mapping layer needs to set `id` after saving or read a property when converting an object into the store's representation. It needs a mechanism to access entity properties.

Conceptually, Spring Data Commons provides types such as:

- `PersistentEntity`: metadata describing a persistent entity.
- `PersistentProperty`: metadata of a property.
- `PersistentPropertyAccessor`: contract to read or update properties via metadata.
- `EntityInstantiator`: mechanism to instantiate entity objects from supplied data.

These contracts serve mapping. They are not responsible for generating the query statement for `findByStatus`.

```text
Repository query
    -> fetch data from store
    -> map data into entity
       -> select constructor / instantiator
       -> access properties when needed
    -> return entity or projection
```

This chain is only a conceptual model. A JPA provider, for instance, has its own materialization mechanism, so do not apply every Commons mapping optimization verbatim to JPA entities.

### 6.2. Generated Instantiators vs. Generated Property Accessors Differ

| Mechanism | Primary Job | Example |
| --- | --- | --- |
| Entity instantiator | Construct an entity from input values | Call constructor taking `id`, `name`, `status` |
| Property accessor | Read or update properties on an entity | Set store-generated ID if mapping requires it |
| Repository/query artifact | Prepare repository method execution | Prepare static parts of a supported derived query |

An entity created entirely via constructor may need fewer post-instantiation population operations. Therefore, accessor optimization is not automatically the decisive factor in every data model.

### 6.3. Access Constraints Affecting Code Generation

The ability to use generated-code optimizations can be affected by:

- Visibility of classes, constructors, properties, and methods.
- Nested classes, inner classes, and how enclosing instance references work.
- Ability to define classes in the corresponding class loader.
- Package or Java module access rules.
- Immutable models and update mechanisms recognized by the mapping layer.
- Runtime environment limitations.

Do not turn these factors into an absolute rule like "every field must be public." A private field does not automatically disable every optimization; exact access depends on the implementation and environment. Check conditions for the exact mechanism and version.

If a generated-code path cannot be used, some mapping paths on the JVM may fall back to reflection. That fallback capability does not guarantee a native image will run: required reflective members must still be retained and described appropriately.

## 7. Immutable Entities and What Property Updates Mean

Consider an illustrative immutable type:

```java
public final class Product {

    private final Long id;
    private final String name;

    public Product(Long id, String name) {
        this.id = id;
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public Product withId(Long id) {
        return new Product(id, this.name);
    }
}
```

This illustrates object shape, not a complete mapping configuration for a specific store. Constructors, annotations, and conventions must meet the requirements of the module in use.

When a mapping path supports updating immutable entities via `with…` methods, "setting the ID" can create a new instance. The accessor in that mechanism may need to track the replacement bean reference.

Practical consequence: when saving an entity, use the instance returned by the repository for subsequent work:

```java
Product saved = repository.save(new Product(null, "Keyboard"));
Long generatedId = saved.getId();
```

This example assumes a corresponding `ProductRepository` and a store configured to generate IDs. It does not mean every store generates IDs the same way or supports the illustrative class above as-is.

AOT does not make an immutable object mutable. Nor does it automatically add an instantiation path that the data model has not provided.

## 8. Support Scope Must Be Separated Layer by Layer

A useful question is not merely "does this store have AOT?", but "for this version combination, which features are supported at which layer?".

| Layer to Evaluate | Question to Answer | Cannot Be Inferred from This Layer Alone |
| --- | --- | --- |
| Spring Framework AOT | Which beans and configurations are pre-analyzed? | All store queries were pre-generated |
| Spring Data Commons | How do shared repository infrastructure and metadata participate? | All modules inherit the same query generator |
| Store module | Which queries, projections, fragments, and mappings are supported? | Driver or provider also satisfies native |
| Mapping/provider | How are entities instantiated, accessed, and tracked? | Repository completely replaced proxies |
| Drivers and related libraries | Do they operate in the target environment? | Application business flows have been verified |
| Application | Do custom code and deployment config provide complete info? | A successful build guarantees every request succeeds |

### 8.1. Store Groups Should Be Evaluated Individually

| Module Group | Specific Points to Examine |
| --- | --- |
| Spring Data JPA | Repository/query optimization capability of the exact release; query limits; JPA provider entity and native handling |
| Spring Data JDBC | Aggregate mapping path, object instantiation, dialects, and JDBC driver capabilities |
| Spring Data MongoDB | Document mapping, custom converters, projections, queries, and corresponding driver |
| Spring Data R2DBC | Reactive queries and mapping, R2DBC driver, actual execution chain upon subscription |
| Other modules | AOT/native documentation of that module itself and libraries the module depends on |

This table is a responsibility map, not a support certification list. Do not read the JPA row as "all JPA queries are AOT-generated," or the R2DBC row as "all reactive drivers run natively."

One store may support native applications via hints and metadata without having the same repository/query generation capability as another store. Conversely, a build-time optimization usable on the JVM does not mean every library bundled with the application works in a native image.

### 8.2. Version Matrices Should Record Combinations

When evaluating a specific application, record at least:

| Component | Information to Lock Down |
| --- | --- |
| Java | JDK version and runtime environment |
| Spring Boot if applicable | Version and managed dependency set |
| Spring Framework | Actual resolved version |
| Spring Data | Release train, Commons, and actual resolved store module |
| Store libraries | Providers, drivers, and key extensions |
| AOT/native toolchain | Tools and versions performing processing/build |
| Verification mode | Standard JVM, JVM with AOT artifacts, or native executable |

Use dependency combinations supported by the ecosystem. Forcing a newer Commons version onto an older store module does not yield a guaranteed compatible AOT environment.

## 9. How Are Shared Abstractions Affected?

### 9.1. CRUD

`CrudRepository` defines the basic operation contract. Rules such as new vs. existing entity detection, transactions, and optimistic locking still depend on mapping and store.

AOT does not turn `save` into an operation that skips validation, nor does it alter the business semantics of `deleteById` just because generated classes exist.

### 9.2. Derived Queries and Declared Queries

For derived queries, method name structure is static input suited for analysis. However, supported keywords and translation to the query language remain governed by the store module.

For declared queries, distinguish the fixed query portion from expressions, parameters, and runtime-dependent choices. Depending on the release, the processor may partially support them, fall back, or reject specific cases. Do not assume a mechanism without checking documentation for the combination in use.

### 9.3. Pagination and Sorting

`Pageable` and `Sort` are shared contracts; implementing limit, offset, count, or sort belongs to the store. Preparing metadata ahead of time does not eliminate large-offset cost, expensive counts, or missing indexes.

If dynamic sorting exists, test the exact properties the application permits. One default query succeeding does not represent every sort combination.

### 9.4. Projections

Interface projections, DTO projections, and dynamic projections do not follow the same execution path. They may require different proxies, constructors, or reflection metadata.

Dynamic projection example:

```java
<T> List<T> findByStatus(ProductStatus status, Class<T> type);
```

Because the result type is selected at runtime, check whether the processor can recognize the result type set and how far the store supports this path. Do not allow arbitrary class names from requests expecting AOT to discover every possible class automatically.

### 9.5. Auditing

Auditing infrastructure can be prepared ahead of time, yet the auditor and recorded timestamps remain runtime data. For reactive auditing, the context resolving the auditor must also align with the reactive model in use.

A generated accessor can only be one piece of updating auditing properties. It does not replace enabling auditing configuration, the auditor provider, or store-required callbacks/listeners.

### 9.6. Custom Repository Fragments and Converters

AOT does not automatically understand every dynamic behavior inside custom fragments or converters. If code selects classes by string name, reads resources dynamically, or uses custom reflection, the application must ensure build tools know about those needs.

A more controllable approach is to explicitly represent supported implementations and data types in configuration and verify those execution paths in the target environment.

## 10. Where Do JVM with AOT and Native Image Differ?

| Aspect | Standard JVM | JVM Using AOT Artifacts | Native Image |
| --- | --- | --- | --- |
| Preparation timing | Much work at startup/runtime | Partially shifted to build | Uses build-time analysis and artifacts to build executable |
| Runtime class generation | Usually feasible within JVM limits | Still depends on actual mechanism | Cannot rely by default on arbitrary bytecode generation as on JVM |
| Reflection/proxies/resources | Dynamically discoverable in many cases | Inspect execution path and AOT config | Must satisfy corresponding analysis and registration requirements |
| Database connections | Runtime | Runtime | Runtime |
| Data and transactions | Runtime | Runtime | Runtime |
| Business testing needed | Yes | Yes | Yes |

Native image generally assumes the program set can be analyzed at build time. Hence, behaviors appearing only after deployment must be modeled or registered properly; you cannot rely solely on a class happening to sit on the classpath.

This also explains why a reflection fallback succeeding on the JVM is insufficient proof for native. Verify the exact artifact that will be deployed.

## 11. Evaluation Process for a Real Application

The following process is a guide to apply after this lesson; it does not assume build or execution steps have already been run for a current project.

### Step 1: Fix the Version Combination

Record components in the version matrix. Use documentation for the exact release and module to determine published capabilities, activation conditions, and limits.

Avoid relying on an article from another release or inferring capabilities solely from class names suffixed with `Aot`.

### Step 2: List Critical Repository Paths

A concise list might include:

- CRUD and store-generated IDs.
- Parameterized derived queries.
- `Page` with filters and sorts used by the application.
- Interface or DTO projections appearing in the API.
- Dynamic projections if any.
- Custom fragments, converters, and auditing.
- For reactive repositories, flows must have subscriptions to execute.

The goal is to follow real application features rather than building an infinite test matrix.

### Step 3: Verify the AOT Artifacts Actually Used

Inspect build output and tool configuration to confirm AOT processing ran and artifacts were integrated into the deployment output. Merely seeing generated sources exist does not prove runtime uses them.

Do not edit generated code directly to patch bugs. Changes belong in the source code, configuration, or dependencies producing that artifact, followed by regeneration via the build workflow.

### Step 4: Run Data Flows in the Target Environment

A meaningful verification must pass through real repository operations: save, read, query, and inspect results. For `Page`, inspect total element counts too when business logic uses them. For auditing, check auditor and timestamp values.

A test that merely boots the application context does not touch rarely used converters, dynamic projections, or query branches triggered only by specific parameters.

### Step 5: Measure the Exact Target Benefit

If the goal is startup or memory, measure those quantities under identical conditions and data. If the goal is query speed, analyze round trips, indexes, execution plans, and mapping as well.

Accessor optimization does not fix loading too much data. Nor does AOT automatically solve N+1 queries or an expensive count query.

## 12. Symptom-Based Diagnosis

| Symptom | First Direction to Check | What Not to Conclude Yet |
| --- | --- | --- |
| AOT build cannot analyze a query method | Keywords, domain properties, return types, and store processor limits | The entire store module does not support AOT |
| Works on JVM, native misses constructor or type | Reflection/instantiation path, hints, and dynamically selected types | Making every field public will solve it |
| Projection proxy error | Actual projection type, store support, and target environment config | All projections are unsupported |
| Generated accessor not used | Class visibility, constructors, class loader, and actual mapping path | Repository AOT is definitely disabled |
| JPA entity does not follow expected accessor mechanism | JPA provider responsibility and provider mapping | Commons must perform every entity read/write operation |
| Query returns wrong data despite successful build | Query conditions, parameter binding, mapping, sorting, and transactions | AOT build already verified business logic |
| Native boots yet fails when calling a fragment | Reflection, resources, or libraries used by custom code | Startup check already covered the fragment |
| Startup improved yet queries remain slow | Database, network, indexes, data volume, and mapping | AOT must make every repository operation faster |

Prioritize identifying the layer where the failure occurs. A driver or provider failure may surface when calling a repository without thereby becoming a Commons query-generation error.

## 13. Applied Scenario: Product Catalog API

An API has these requirements:

1. Read active products, returning `Page`.
2. Allow sorting only by `name` and `createdAt`.
3. Return a DTO containing ID and name.
4. Record the last modifier when editing a product.
5. Deploy the same logic as a native executable.

A sound evaluation approach:

- Lock down the store and dependency combination before choosing repository AOT capabilities.
- Check queries, pagination, and DTO projections against that module's documentation.
- Confirm DTO construction, immutable entity updates if applicable, and auditing work in the target artifact.
- Constrain permitted sort properties at the request boundary, then convert to a valid `Sort`.
- Check that update requests record the right auditor and list requests report accurate total element counts.
- Measure startup separately from query response time; use database observation to detect count queries or index issues.

Suppose the API starts natively yet DTO projection fails on the first request. The valid conclusion is that the projection flow is not yet satisfied in the actual configuration. There is insufficient evidence to claim CRUD, all repository AOT, or the entire store is unsupported.

Suppose the API runs properly without using a Commons generated accessor. Determine whether the store and mapping layer pass through that mechanism. For data paths managed by a separate provider, searching for a specific Commons accessor may not be the right evaluation method.

## 14. Self-Check Questions

1. Is an accessor class generated at runtime proof that build-time AOT is enabled?
2. Why does accepting `Pageable` not mean queries and result pages were computed during the build?
3. Does a store running natively mean that store has every repository AOT optimization?
4. Why distinguish an entity instantiator from a property accessor?
5. Why does a reflection fallback path on the JVM still require verification in a native image?
6. When using JPA, why can you not assume all mapping goes through Commons accessors?
7. When a dynamic projection fails, what should you isolate before drawing conclusions about AOT support?

### Suggested Answers

1. No. You must verify generation timing and how runtime uses the artifact.
2. Build time can know signatures and structure; pagination parameters, data, and results belong to runtime.
3. No. Native support, hints, repository generation, and query generation are distinct capabilities to verify separately.
4. An instantiator creates objects; an accessor reads or updates properties, potentially on a replacement instance when mapping supports immutable entities.
5. Native environments require build-time knowledge of dynamic needs; JVM dynamic discovery does not guarantee those conditions exist.
6. The JPA provider carries major responsibility for entity materialization and state access via its own mechanism.
7. The selected projection type, method signature, store/release limits, and metadata or hints for that specific execution path.

## 15. Principles to Remember

- Ask clearly **what is prepared**, **when**, and **by which component** whenever you hear the term AOT.
- Commons provides shared contracts; specific optimization scope depends on store modules and releases.
- Generated accessors serve property access in mapping, which differs from generating artifacts for repositories or queries.
- Native support must be evaluated across the application, providers, drivers, and custom code.
- Support conclusions must be tied to verified version combinations and tested repository flows.
