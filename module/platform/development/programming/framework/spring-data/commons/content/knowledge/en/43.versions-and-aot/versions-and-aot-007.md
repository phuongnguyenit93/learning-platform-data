# Managed Types, Reflection Hints, and Requirements for Native Image

## 1. Objectives and Scope

Spring Data Commons provides shared abstractions for the Spring Data family: Repository, CRUD, derived queries, pagination, sorting, projection, mapping, and auditing. When an application runs as a native image, these abstractions still need information about the domain model, repositories, and dynamic operations that occur at runtime.

This lesson explains three related yet distinct concerns:

- **Managed types**: the types that the data store's mapping infrastructure needs to know about and process.
- **Runtime hints**, including reflection hints: additional information for AOT processing and native image compilation about dynamic capabilities to retain.
- **Native deployment requirements**: dependencies, configuration, models, and execution paths must match the AOT capabilities of the version and data store in use.

Spring Data Commons is not a data store and does not provide full native support for every implementation on its own. Spring Data JPA, MongoDB, JDBC, or other modules also have their own mappings, drivers, converters, and requirements. Therefore, separate shared principles from module-specific configuration.

After this lesson, you should be able to answer:

1. Why can a class already present in source code still fail with a reflection error in a native image?
2. Why does registering a managed type not equate to registering all necessary runtime hints?
3. When should you rely on framework AOT, and when do you need to add hints for application code?
4. How do you verify that a repository, projection, or auditing flow actually works in a native executable?

## 2. From the JVM to AOT and Native Image

### 2.1. What a JVM Application Typically Does at Startup

A Spring Data application on the JVM can perform many dynamic tasks:

- Discover repository interfaces and inspect generic domain types and ID types.
- Read annotations, constructors, fields, properties, and method return types.
- Build mapping metadata for aggregates and related types.
- Create repository proxies or projection proxies.
- Invoke constructors, getters, setters, or access fields via reflection.
- Load configuration or resources from the classpath.

On the JVM, classes on the classpath can usually be loaded and inspected at runtime. That does not mean every class automatically becomes a managed type; infrastructure still must be configured for them or discover them according to the data store's rules.

### 2.2. Closed-World Constraints

Native image builds a program from the set of code, dependencies, resources, and metadata determined during the build. The compiler analyzes call paths to determine which components may be used.

A direct call such as:

```java
Customer customer = new Customer("C-101", "Lan");
```

makes the needed constructor fairly explicit. A call using a class name obtained from configuration is harder to determine:

```java
Class<?> rowType = Class.forName(configuredClassName);
Object row = rowType
        .getDeclaredConstructor(String.class, String.class)
        .newInstance(externalId, displayName);
```

In the second snippet, you must consider whether the type is retained, whether metadata exists to look up the constructor, and whether invoking the constructor via reflection is supported. The compiler can infer some reflection patterns, but do not assume it can infer every value arriving from configuration.

**Having a class in dependencies does not guarantee every member of that class is available for reflection.**

Closed-world also does not mean all behavior must be static. Query parameters, page numbers, sort orders, or the current user can still vary at runtime. What must be known early enough are the types and dynamic mechanisms needed to handle that data.

### 2.3. Spring AOT and Native Compilation Are Two Stages

Spring AOT processes the application model ahead of runtime to generate code and metadata supporting initialization, bean creation, and preserving needed dynamic capabilities. Next, the native image builder analyzes the application along with these outputs to produce an executable.

```mermaid
flowchart TD
    A["Application code, dependencies, and build configuration"] --> B["Spring AOT"]
    B --> C["Generated initialization code and runtime hints"]
    C --> D["Native image compilation"]
    D --> E["Native executable"]
    E --> F["Repositories, mapping, projections, and auditing at runtime"]
```

AOT does not mean the entire application stops using reflection or proxies. Part of the work shifts to build time; remaining dynamic operations must have the appropriate metadata.

## 3. Managed Types: The Set of Types Mapping Must Know

### 3.1. Understanding the Concept Properly

In Spring Data's context, managed types are types placed within the processing scope of mapping infrastructure. Spring Data Commons provides the `ManagedTypes` abstraction to represent this type set; how the set is collected, augmented, and consumed depends on the specific module.

Suppose a customer management application has:

```java
package com.example.customers;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.PersistenceCreator;

public class Customer {

    @Id
    private final String id;

    private final String displayName;

    @PersistenceCreator
    public Customer(String id, String displayName) {
        this.id = id;
        this.displayName = displayName;
    }

    public String getId() {
        return id;
    }

    public String getDisplayName() {
        return displayName;
    }
}
```

This is an example illustrating mapping with Spring Data Commons annotations. Persisting this class in a database also requires the module, mapping annotations, or configuration corresponding to the data store. In particular, do not use this example to conclude that a JPA entity only needs `org.springframework.data.annotation.Id`.

When `Customer` falls within mapping scope, infrastructure may need to know:

- Which property is the ID.
- Which constructor creates instances from read data.
- How constructor parameters bind to properties.
- Which types appear in properties or nested structures.
- Which converters or metadata participate in reading and writing.

In a native image, identifying relevant types upfront helps AOT prepare required information. It also clarifies which domain types actually belong to the application model.

### 3.2. Managed Type Is Not JPA's Managed Entity State

Two uses of the word "managed" are easy to confuse:

| Concept | Question It Answers |
|---|---|
| Managed types of mapping infrastructure | Which classes fall under mapping scope to be processed? |
| Entity instance in JPA managed state | Which concrete object is currently tracked by the persistence context? |

A class belonging to the mapping type set does not mean every instance of that class is attached to a persistence context. Conversely, an object being managed by JPA at runtime does not replace the need to prepare native metadata for its class.

### 3.3. Which Types Should Be Reviewed?

Do not inspect only aggregate roots and stop there. Depending on the model and module, the following groups may participate in the mapping path:

- Aggregate roots and related entities.
- Value objects or embedded types.
- Subtypes used in polymorphic models.
- Repository domain types outside the expected scan scope.
- Input or output types of custom converters.
- DTOs or projections constructed in query flows.

This list is a **review scope**, not an instruction to put every type into managed types. A DTO used for importing or HTTP may need reflection hints without being registered as a persistent entity. A value object handled by a converter as a single value may also be handled differently from a fully mapped entity.

Ask the right question: "Who processes this type, and by what mechanism?" If the mapping context processes it, check the mapping type set. If a library calls constructors via reflection, check reflection metadata. If a serializer handles it, check serializer integration.

### 3.4. Risks of Discovering Types Too Late

A design that discovers additional domain types only when encountering the first matching record can work on the JVM yet create issues for AOT. For example:

1. The repository for the aggregate root was discovered.
2. A subtype appears only in one tenant's data.
3. The application selects the subtype by a class name read from configuration.
4. Normal native flows never touch this subtype.

To support that model, the set of subtypes must be determined and configured through a mechanism supported by the module before the build. If a design expects loading an entirely new class after the executable is built, that is an architectural change; adding a reflection hint to an older build cannot inject new code into the executable.

## 4. Runtime Hints: Describing Dynamic Capabilities to Retain

### 4.1. Reflection Hints Are Only One Part

Spring runtime hints can describe several kinds of needs:

| Category | Example Needs |
|---|---|
| Reflection | Looking up or invoking constructors and methods; accessing fields |
| JDK proxies | Creating proxies for a specific combination of interfaces |
| Resources | Reading configuration files or template data from the classpath |
| Serialization | Using Java serialization for a type, if the flow genuinely requires it |

Serialization hints here relate to Java serialization; they are not identical to all needs for converting objects to JSON. JSON also depends on the library, model, and that library's AOT mechanism.

A derived query with a concrete return type, an interface projection, and a DTO constructed by an external library via reflection can traverse different mechanisms. Do not lump every native failure into "missing reflection."

### 4.2. Type Registration, Member Lookup, and Member Invocation

Levels of reflection support are not equivalent:

- Knowing a type exists.
- Being able to look up constructor or method metadata.
- Being able to invoke that constructor or method.
- Being able to read or write required fields.

If code calls `getDeclaredConstructor(...).newInstance(...)`, retaining only the class name or metadata to find the constructor may not be enough. Permission to invoke constructors via reflection is required according to the hints API and corresponding native tooling.

Similarly, a working constructor does not guarantee a private field can also be written via reflection. Examine the exact execution path used by the mapping engine or library.

Prefer sufficient and specific declarations. Registering all constructors, methods, and fields across an entire package broadens reflection scope beyond real needs, potentially increasing image size and masking missing metadata root causes.

## 5. Managed Types and Hints Complement Each Other

The two sets of information solve two different problems:

| Aspect | Managed Types | Runtime Hints |
|---|---|---|
| Primary role | Define type scope for mapping processing | Retain dynamic capabilities needed in native image |
| Relates to | Domain model and mapping context | Reflection, proxies, resources, and other native mechanisms |
| Turns a class into an entity? | Still depends on data store mapping | No |
| Guarantees all reflection for external libraries? | No | Only supports what is declared and understood by tooling |
| Can the framework handle it automatically? | Yes, depending on module and configuration | Yes, depending on integration and version |

For example, `Customer` may already be in the mapping context and the module may have contributed the metadata needed to materialize the object. That does not prove an external reporting library can invoke every getter on every DTO.

Conversely, registering reflection for `Customer` does not make repository scanning discover repository interfaces, does not create converters, and does not add the entity to a persistence provider's configuration.

A helpful sequence of reasoning is:

1. Is the type within the processing scope of the right component?
2. Does that component have AOT integration for the current use case?
3. What dynamic operations do application code or external libraries still perform themselves?
4. Which hint categories do those remaining operations require?

## 6. Example: Adding Hints for an Application Extension

### 6.1. Scenario

An application has a legacy importer. The importer selects a class from an allowlisted set of names, then invokes a constructor taking two `String` parameters via reflection. The target data type is:

```java
package com.example.customers.importing;

public record CustomerImportRow(
        String externalId,
        String displayName) {
}
```

This is an importer DTO, not a persistent entity. Suppose the importer also reads a template `imports/customer-template.csv` from the classpath. Where not already handled by another integration, the application can supply hints for these exact two needs.

### 6.2. Declaring the Registrar

```java
package com.example.customers.importing;

import org.springframework.aot.hint.MemberCategory;
import org.springframework.aot.hint.RuntimeHints;
import org.springframework.aot.hint.RuntimeHintsRegistrar;

public final class CustomerImportHints implements RuntimeHintsRegistrar {

    @Override
    public void registerHints(RuntimeHints hints, ClassLoader classLoader) {
        hints.reflection().registerType(
                CustomerImportRow.class,
                MemberCategory.INVOKE_DECLARED_CONSTRUCTORS);

        hints.resources().registerPattern(
                "imports/customer-template.csv");
    }
}
```

In this example:

- `INVOKE_DECLARED_CONSTRUCTORS` serves invoking the constructor via reflection.
- The resource pattern serves packaging the needed classpath resource.
- No fields are registered because the importer does not write fields via reflection.
- No methods are registered because the hypothetical handler does not invoke methods via reflection.
- The DTO is not registered into the persistent entity set.

Because the record has only a canonical constructor, the constructor registration scope is relatively narrow. If a real class has multiple constructors, consider the specific constructor registration API of your Spring Framework version to describe it more precisely.

A resource hint does not create the file. The resource must still exist in the build inputs at the corresponding location.

### 6.3. Wiring the Registrar Into Application Configuration

```java
package com.example.customers.importing;

import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.ImportRuntimeHints;

@Configuration(proxyBeanMethods = false)
@ImportRuntimeHints(CustomerImportHints.class)
public class CustomerImportConfiguration {
}
```

This configuration must be discovered or imported by the application during AOT processing. A registrar sitting in source code without being connected to AOT configuration has no effect.

The classes above illustrate Spring Framework's hint declaration mechanism. They do not replace repository, driver, or data store persistence configuration.

### 6.4. Keep the Dynamic Type Set Bounded

If class names come from configuration, maintain an explicit list of supported types. Adding a new option may require:

1. Adding the class or dependency to build inputs.
2. Updating mapping configuration or hints accordingly.
3. Rebuilding the native executable.
4. Testing the import path using the new option.

Before adding manual hints, also consider whether reflection can be replaced by a factory or constructor reference. For a small set of types, an explicit factory registry often makes code easier to control and easier for AOT to analyze.

You do not need to write a registrar for every domain class just because the application uses Spring Data. Check what modules and integrations already contribute, then supplement only your application's own extensions.

## 7. What Do Repositories, Projections, and Auditing Require?

### 7.1. Repositories and Derived Queries

Repository interfaces tell the framework the domain type, ID type, method names, and return types. Such explicit information helps AOT processing:

```java
package com.example.customers;

import java.util.List;
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, String> {

    List<Customer> findByDisplayName(String displayName);
}
```

This is the common declaration form; derived query execution and mapping still depend on the module in use.

You do not need to hardcode `displayName` values at build time. Query values are runtime data. What must be prepared are the repository, model, and query execution mechanism used by the module.

Dynamically registering repositories or building repository factories after application startup is a different scenario from repositories discovered by AOT from configuration. Evaluate it separately rather than extrapolating from a standard repository that succeeded.

### 7.2. Pagination and Sorting

Page numbers, page sizes, and sort property names can arrive from requests. Native image does not require those values to always be constants.

However, sort properties must still be valid for the domain and supported by the data store. Proxy-based or dynamic expression mechanisms for building sorts need separate verification per module and version; do not generalize from `Sort.by("displayName")` working to every other sort API.

### 7.3. Interface Projections and DTO Projections

For interface projections, consider proxy generation and property access:

```java
package com.example.customers;

public interface CustomerName {

    String getDisplayName();
}
```

For DTO projections, constructors and parameter metadata can matter. Projections with expressions or dynamic logic may require additional components compared to getter-only projections.

Points to check:

- Does the projection appear in the repository signature so infrastructure can recognize it?
- Does the DTO have an appropriate constructor and required parameter name metadata?
- Does the projection invoke beans, expressions, or classes outside mapping scope?
- Which classes can a dynamic projection select at runtime?

If the framework generates a JDK proxy, the interface list and combination must match the real proxy. Manually registering a single projection interface does not guarantee you have described the proxy created by Spring Data, because the proxy may include additional infrastructure interfaces. Prefer the framework's AOT integration for supported cases.

A `Class<T>` parameter for dynamic projections does not mean a native executable can handle arbitrary user-supplied classes. The set of projections actually used must be present in the image and prepared through the appropriate mechanism.

### 7.4. Auditing

Auditing may require:

- Identifying properties holding creator, modifier, and corresponding timestamps.
- Creating or updating objects using the module's mapping mechanism.
- Locating the bean providing the auditor.
- Executing entity callbacks or listeners used by the integration.

The current user or current timestamp is still computed at runtime. What must be handled at build time is the bean graph and model access mechanism, not freezing auditing data.

If the auditor depends on a security context or reactive context, native image does not fix broken context propagation. Distinguish missing auditor, wrong transaction, or lost reactive context errors from missing native metadata errors.

## 8. Requirements to Lock Down Before Building Native

### 8.1. Versions Must Form a Compatible Combination

Determine together:

- Spring Boot version, if the application uses Boot.
- Corresponding Spring Framework and Spring Data release train.
- Data store module and persistence provider or driver.
- JDK, native toolchain, and build/deployment platform.

When using Spring Boot dependency management, prefer the dependency combination managed by that Boot version. Upgrading Spring Data Commons alone to fix a native error can create a mismatch against store modules or Spring Framework.

No general claim that "Spring Data supports native" guarantees every library, mapping, and application feature is supported. Verify the exact combination and actual usage paths.

### 8.2. The Bean Graph Must Be Processed with Representative Configuration

Profiles, configuration conditions, or properties that alter bean creation can affect AOT output. Do not build under one bean model and expect runtime to discover a completely different model on its own.

Distinguish between:

- Properties that alter bean structure, repository scanning, or domain type sets.
- Properties that supply operational values, such as connection URLs and credentials.

Whether a property can change after build depends on how that property is used. Do not conclude that all properties are frozen, or that all properties can change freely.

### 8.3. Constructor Information and Parameter Names

When mapping relies on constructors, ensure:

- The constructor used to materialize objects is clearly identified.
- Multiple ambiguous constructors are not left without proper guidance.
- Parameter names needed for binding are preserved per language, compiler, and module requirements.
- Annotations such as `@PersistenceCreator`, if used, are placed in the right position.

For regular Java classes, depending on the binding mechanism, compiling with `-parameters` may be required. Records carry component metadata and a canonical constructor, though that does not automatically solve every mapping, converter, or external-library reflection issue.

### 8.4. Extension Types and Resources Must Be Present at Build Time

Check parts that are commonly overlooked:

- Custom repository implementations or repository fragments.
- Custom converters and related types.
- Callbacks, listeners, and auditor providers.
- Subtypes that actually appear in data.
- Template files, scripts, or configuration read from the classpath.
- Libraries looking up classes, constructors, or methods by name.

Resources read from an external filesystem are a deployment concern distinct from classpath resources. A classpath resource hint does not ensure a filesystem path exists on the machine running the executable.

## 9. Execution-Path Verification Workflow

### Step 1: Describe the Flows That Must Be Supported

List them in business terms, for example:

- Create a new customer and receive the generated ID.
- Read a customer from the database.
- Search by name via a derived query.
- Fetch a paginated and sorted list.
- Read an interface projection or DTO projection.
- Update an audited object.
- Import using a converter or custom library.

The aim is to observe mapping paths and dynamic operations, not merely check whether the application starts.

### Step 2: Confirm Behavior on the JVM

Run the flows against the right data store and representative data. If constructor binding or derived queries already fail on the JVM, fix those functional bugs before analyzing native metadata.

### Step 3: Run AOT Processing and Native Build

Use the pipeline supported by the framework version and project environment. Observe failures at the exact stage:

- Configuration and bean processing in AOT.
- Analysis or linking during native image generation.
- Starting the executable.
- Executing a specific query or data conversion.

An error during bean initialization does not automatically mean a missing reflection hint.

### Step 4: Run Native with Meaningful Data

Querying an empty table does not verify constructing an entity from a data row. Likewise, calling a repository and getting no results is insufficient to verify a DTO constructor or projection proxy.

You need data that actually triggers:

- Materialization of aggregates and value objects.
- Conversion via custom converters.
- Returning each supported projection type.
- Populating or updating auditing fields.
- Accessing subtypes and resources on less-frequent branches.

### Step 5: Add Evidence-Based Metadata and Rebuild

When an unsupported dynamic operation is identified:

1. Identify the exact class and member or resource type actually used.
2. Check whether this belongs to framework-supported code or a custom extension.
3. Add the narrowest configuration or hint satisfying the execution path.
4. Rebuild so the new metadata takes effect.
5. Re-run the failing case and affected flows.

Modifying a registrar cannot patch a previously built executable.

A tracing agent can help observe reflection, proxies, and resources on the JVM. Its output reflects only the branches executed; it is not proof that every branch was covered. Use its output as diagnostic data, then verify with the native executable.

## 10. Common Error Classification

| Symptom | Cause Categories to Check | Resolution |
|---|---|---|
| Domain class not recognized by mapping | Scan scope, managed types, or store configuration | Fix mapping configuration first |
| Cannot instantiate object from data | Constructor binding, converters, or reflection | Identify the constructor and actual invocation mechanism |
| Projection proxy cannot be created | AOT integration or proxy interface combination | Check support scope and proxy metadata |
| DTO referenced by class name fails only in native | Unanalyzed or undeclared dynamic usage path | Bound the DTO set and add evidence-based hints |
| Cannot read template file from classpath | Resource excluded from build or missing hint | Check resource location and resource pattern |
| Works under build profile but fails when switching profile | Runtime bean graph differs from AOT-processed model | Align build configuration and bean conditions |
| Auditor returns empty | Bean, context, or user-resolution logic | Check context propagation before adding hints |
| Native starts up yet fails when data exists | Materialization path was not exercised | Re-run with real entity, subtype, and projection data |

Exception names and error messages may vary across tools, versions, and modules. Diagnose by the specific failing operation rather than by a single message string alone.

## 11. Self-Check Questions

**1. Once a DTO is added to reflection hints, does it become an entity?**

No. Hints serve dynamic capabilities in a native image. Becoming a persistent entity still depends on data store mapping and configuration.

**2. If an entity can be read through a repository, can every external library use reflection on that entity too?**

You cannot conclude that. The repository path may use generated code or a different set of members than the external library. Inspect the exact constructors, methods, or fields the external library uses.

**3. Does a native executable allow changing page numbers and query values at runtime?**

Yes, those are normally operational data. AOT constraints focus on program structure and dynamic capabilities that must be prepared, not on fixing every query input.

**4. Do you need to manually register JDK proxies for every repository?**

No. For supported cases, the framework can contribute the required AOT configuration. Only add registrations when you have identified an unhandled integration need and know the exact interface combination.

**5. Is a successful native build sufficient to confirm mapping and auditing?**

No. You must run the executable through read, write, projection, and auditing flows with data that actually triggers those operations.

**6. What should you do if a new domain subtype or projection is added after building?**

Update code, dependencies, mapping configuration, or hints as needed, then rebuild and re-verify the executable. Do not assume changing a class name in configuration injects a new type into a native image.

Managed types define the model scope mapping infrastructure needs to know; runtime hints retain required dynamic capabilities; native testing confirms business flows actually execute. These three areas must be evaluated together when using Spring Data Commons abstractions in a native application.
