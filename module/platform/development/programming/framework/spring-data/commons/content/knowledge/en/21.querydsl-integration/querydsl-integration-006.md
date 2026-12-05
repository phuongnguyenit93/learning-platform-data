# Managing Dependencies, Annotation Processors, and Auto-Generated Q-types

Integrating Querydsl with Spring Data goes beyond adding `QuerydslPredicateExecutor` to a repository. A working setup must connect the runtime application libraries, the compile-time annotation processor, and the Q-types generated from the domain model.

If these three parts are mixed up, a project might work in the IDE yet fail in CI, see the entity without generating `QProduct`, or compile predicates only to miss Q-types during packaging. This lesson explains the responsibility of each piece, illustrates configuration for JPA, and covers managing generated code in single- and multi-module projects.

## 1. Distinguishing Three Dependency Groups

| Group | When Used? | Role |
| --- | --- | --- |
| Application dependencies | Compiling and running business code | Provides the Querydsl API, backend integration, and classes used directly by application code |
| Annotation processor dependencies | During compilation | Reads model metadata and generates Q-types |
| Store dependencies | Configuring repositories and accessing data | Provides mapping, repository factory, and predicate execution implementation |

For example, with JPA:

- `QuerydslPredicateExecutor` belongs to Spring Data Commons.
- The Querydsl JPA library provides APIs suitable for the JPA backend.
- Querydsl APT provides the annotation processor to generate Q-types.
- Spring Data JPA provides the implementation integrating the executor with JPA metadata and `EntityManager`.

Adding Commons does not generate Q-types on its own. Adding Querydsl APT does not provide a repository implementation on its own. Adding runtime libraries alone is also not enough to conclude that annotation processing is enabled.

### Three Classpaths Can Differ

Distinguish between the application's compile classpath, the processor path, and the runtime classpath. A library present on the application classpath is not necessarily present on a separately declared processor path.

Conversely, a dependency placed only on the processor path does not automatically become a runtime library. If application code uses `Predicate`, `StringPath`, or Q-types extending Querydsl classes, the runtime and compile classpaths still need the corresponding APIs according to the project's dependency design.

Do not dump the entire annotation processor into runtime dependencies just to fix a missing class during annotation processing. Add the missing class to the specific path where it is actually used.

## 2. What Is a Q-type and When Is It Generated?

A Q-type is a typed path model for building Querydsl expressions. For an entity `Product`, the default Q-type is typically named `QProduct`.

```text
Domain model source code
        |
        v
javac and suitable annotation processor
        |
        +--> Generated Java Q-type source
        |
        v
Compile source and generated source
        |
        v
Product.class, QProduct.class, and consumer classes
        |
        v
Package artifact and run application
```

Annotation processing runs in processing rounds during compilation; the diagram shows responsibilities and does not always require a standalone code generator running before the compiler.

A Q-type is not a database table, not a migration, and does not execute queries on its own. It enables Java code to reference property paths in a typed manner.

Example:

```java
QProduct product = QProduct.product;

Predicate predicate = product.name.containsIgnoreCase("keyboard")
    .and(product.price.goe(new BigDecimal("500000")));
```

`Predicate` here is `com.querydsl.core.types.Predicate`, not `java.util.function.Predicate`. The code builds a condition tree; the repository implementation and compatible backend are what execute it.

If a property is renamed or changes type in the entity, the Q-type must be regenerated. Stale generated code can make the IDE show a model that has drifted from current source code.

## 3. Choosing a Compatible Dependency Set

Before configuring the processor, determine:

1. Which store and Spring Data module are in use.
2. The project's Java, Spring Data, and persistence API version line.
3. The Querydsl runtime and processor artifacts compatible with that stack.
4. Which processor recognizes the domain model's metadata.
5. Which module owns the entity sources and is responsible for generating Q-types.

### Do Not Mix JPA Namespaces Arbitrarily

A model using:

```java
import jakarta.persistence.Entity;
```

differs from a model using:

```java
import javax.persistence.Entity;
```

The processor must recognize the right namespace and have the required APIs on the processor path. The Querydsl runtime, code generator, and persistence stack must also be compatible.

Adding both API sets "just to have all classes" can mask inconsistencies instead of fixing them. Identify which stack the project actually uses and align the entire dependency set accordingly.

### Keep Runtime and Processor on the Same Line

Within a Querydsl artifact set, keep runtime and APT versions consistent with a supported combination. Do not upgrade the processor alone while leaving runtime on another line merely because both still share the `com.querydsl` package.

A Java package name does not fully identify the dependency coordinates, classifier, or distribution line chosen by a project. If using a different coordinate set than the examples here, cross-check the runtime, code generation, and processor of that set together.

Dependency management may govern some versions, but do not assume every processor or API on a processor path is already managed. Understand how your build tool resolves those dependencies.

## 4. Sample JPA Model

The configuration examples below assume a JPA module using Jakarta with the following entity:

```java
package example.catalog;

import java.math.BigDecimal;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;

@Entity
public class Product {

    @Id
    private Long id;

    private String code;
    private String name;
    private BigDecimal price;

    protected Product() {
    }

    public Long getId() { return id; }
    public String getCode() { return code; }
    public String getName() { return name; }
    public BigDecimal getPrice() { return price; }
}
```

This snippet illustrates mapping for reading data; it does not describe full creation rules or ID generation. `@Id` is on the field, so the model uses JPA field access.

With corresponding default Q-type generation, you get paths such as:

| Entity Property | Path on Q-type | Typical Path Type |
| --- | --- | --- |
| `id` | `QProduct.product.id` | `NumberPath<Long>` |
| `code` | `QProduct.product.code` | `StringPath` |
| `name` | `QProduct.product.name` | `StringPath` |
| `price` | `QProduct.product.price` | `NumberPath<BigDecimal>` |

Package location, prefix, and default variable name may be affected by code generation settings. When customizing them, ensure the repository module's entity path resolution mechanism is compatible with the generated output.

Do not hand-write `QProduct` to work around a processor configuration error. Hand-written files easily drift from metadata or conflict with generated files once the build is fixed.

## 5. Maven Configuration Illustration

The XML snippets below are fragments to merge into a suitable Maven configuration for a JPA module that already has Spring Data JPA and persistence stack dependencies. This is not a standalone `pom.xml`.

The example chooses the `com.querydsl` coordinate set with the Jakarta variant. The following properties must be defined by the project with concrete, compatible values:

- `${querydsl.version}`
- `${jakarta.persistence.version}`
- `${jakarta.annotation.version}`
- `${maven.compiler.plugin.version}`

Do not use variable names as literal artifact versions or assume they are always present in every parent POM.

### 5.1. Querydsl JPA Runtime

```xml
<dependencies>
    <dependency>
        <groupId>com.querydsl</groupId>
        <artifactId>querydsl-jpa</artifactId>
        <version>${querydsl.version}</version>
        <classifier>jakarta</classifier>
    </dependency>
</dependencies>
```

A classifier is part of artifact selection. It does not replace a version and does not guarantee every version or distribution line ships the same variants. The example only applies when the chosen artifact set actually provides these variants.

### 5.2. Separate Processor Path

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>${maven.compiler.plugin.version}</version>
            <configuration>
                <annotationProcessorPaths>
                    <path>
                        <groupId>com.querydsl</groupId>
                        <artifactId>querydsl-apt</artifactId>
                        <version>${querydsl.version}</version>
                        <classifier>jakarta</classifier>
                    </path>
                    <path>
                        <groupId>jakarta.persistence</groupId>
                        <artifactId>jakarta.persistence-api</artifactId>
                        <version>${jakarta.persistence.version}</version>
                    </path>
                    <path>
                        <groupId>jakarta.annotation</groupId>
                        <artifactId>jakarta.annotation-api</artifactId>
                        <version>${jakarta.annotation.version}</version>
                    </path>
                </annotationProcessorPaths>
                <annotationProcessors>
                    <annotationProcessor>
                        com.querydsl.apt.jpa.JPAAnnotationProcessor
                    </annotationProcessor>
                </annotationProcessors>
            </configuration>
        </plugin>
    </plugins>
</build>
```

The JPA processor is selected explicitly. APIs appear on the processor path so annotation processing can see the classes it needs rather than relying solely on the application classpath.

`jakarta.annotation-api` is shown as a supporting dependency for the selected processor combination; not every code generation combination uses the exact same API set. What matters is that the processor path is complete for the actual toolchain.

If the module uses other processors—such as for mapping or code generation from other annotations—integrate them into the configuration. An explicit `annotationProcessors` list should not leave only Querydsl and inadvertently omit processors the project needs.

Do not add a legacy APT plugin alongside a new compiler configuration to generate the same Q-type set without an explicit reason. Two mechanisms processing the same domain model can cause duplicate generation or make it unclear which configuration is active.

## 6. Gradle Configuration Illustration

The Groovy DSL example below also assumes the module already has the Java plugin and suitable JPA dependencies. Version properties must be defined by the project; the snippet does not choose versions on the project's behalf.

```groovy
def querydslVersion = providers.gradleProperty("querydslVersion").get()
def jakartaPersistenceVersion = providers.gradleProperty(
    "jakartaPersistenceVersion"
).get()
def jakartaAnnotationVersion = providers.gradleProperty(
    "jakartaAnnotationVersion"
).get()

dependencies {
    implementation("com.querydsl:querydsl-jpa:${querydslVersion}:jakarta")

    annotationProcessor(
        "com.querydsl:querydsl-apt:${querydslVersion}:jakarta"
    )
    annotationProcessor(
        "jakarta.persistence:jakarta.persistence-api:${jakartaPersistenceVersion}"
    )
    annotationProcessor(
        "jakarta.annotation:jakarta.annotation-api:${jakartaAnnotationVersion}"
    )
}
```

`implementation` serves application code and runtime under Gradle's dependency model. `annotationProcessor` serves code generation for the main source set.

When you need to specify the processor explicitly for a minimal module that only uses this processor, you can configure the main compile task:

```groovy
tasks.named("compileJava", JavaCompile) {
    options.compilerArgs += [
        "-processor",
        "com.querydsl.apt.jpa.JPAAnnotationProcessor"
    ]
}
```

If multiple processors exist, the explicit list must include every processor that needs to run. Do not copy the snippet above to replace shared configuration without accounting for other code generation tools.

Do not rely on the assumption that every JDK and every build tool will always auto-discover processors just because their JARs are on the classpath. Processor path configuration and activation must be managed by the build.

### Main and Test Are Two Different Scopes

Having a processor for the main source set does not automatically mean entities declared in tests get Q-types generated. If tests genuinely own additional domain types that need processing, configure the processor for tests accordingly.

Conversely, tests that merely use `QProduct` from main code typically need access to main's compiled classes and do not need to regenerate the same Q-type for the same entity in test sources.

This is also why the example targets `compileJava` instead of applying a single processor list across every compile task without examining each task's source set and processor path.

## 7. Managing the Generated Sources Directory

With standard configuration, build tools may place generated code in locations such as:

```text
Maven:
  target/generated-sources/annotations/example/catalog/QProduct.java

Gradle Java plugin:
  build/generated/sources/annotationProcessor/java/main/example/catalog/QProduct.java
```

These are illustrative paths following tool conventions, not fixed requirements. Builds may customize the output directory.

Distinguish two kinds of output:

| Output | Role |
| --- | --- |
| `QProduct.java` | Source code generated by the processor for the compiler to compile |
| `QProduct.class` | Compiled class used when constructing expressions or resolved by Q-type infrastructure |

Do not directly edit Java files in the generated sources directory. Changes must start from the domain model, annotations, or generation settings, and then be regenerated.

### Avoid Registering Generated Code Multiple Times

Modern compiler integrations already compile sources generated by annotation processors. Before manually adding the generated directory to a source set or installing an extra plugin, verify whether your current toolchain already handles it.

Registering the same sources through multiple mechanisms, or keeping an extra copy of a Q-type in `src/main/java`, can cause duplicate-class errors and make annotation processing unpredictable.

### Should Q-types Be Committed?

With a reproducible generation workflow in the build, the generally appropriate choice is to manage domain sources and build configuration while generated sources are recreated. Build-managed output directories should be excluded from version control per repository policy.

If a repository deliberately commits generated code, there must be a single generation source and clear synchronization rules. Never treat a committed file as the primary source while letting the processor generate a duplicate copy during the same compilation.

Even if `QProduct.java` is not committed, the application's packaged artifact may still need to include `QProduct.class`. Do not confuse "not storing generated source in Git" with "not packaging generated classes."

## 8. From Q-type to Executable Repository

Once code generation and dependencies are complete, the JPA repository can declare:

```java
package example.catalog;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.querydsl.QuerydslPredicateExecutor;

public interface ProductRepository
        extends JpaRepository<Product, Long>,
                QuerydslPredicateExecutor<Product> {
}
```

A service using the Q-type in the same model:

```java
import java.math.BigDecimal;

import com.querydsl.core.types.Predicate;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

QProduct product = QProduct.product;

Predicate predicate = product.name.containsIgnoreCase("keyboard")
    .and(product.price.goe(new BigDecimal("500000")));

Page<Product> page = repository.findAll(
    predicate,
    PageRequest.of(
        0,
        20,
        Sort.by(Sort.Order.asc("price"), Sort.Order.asc("id"))
    )
);
```

This snippet assumes a `ProductRepository repository` is available and classes in package `example.catalog` are accessible. Q-types support building typed conditions; the Spring Data JPA module remains responsible for integrating the executor with the backend.

The presence of a Q-type does not guarantee correct entity mapping, working connections, or database support for every expression. Successful compilation is one verification layer; correct store execution is another.

When moving to MongoDB or another store, re-evaluate the Q-type generation mechanism appropriate for that store's metadata and the corresponding executor implementation. Do not run a JPA processor on a class that only has document annotations and expect it to be recognized as a JPA entity.

## 9. Multi-Module Project Organization

A possible layout is:

```text
catalog-model
  - owns Product.java
  - generates and compiles QProduct
  - exports artifact containing the required classes

catalog-data
  - depends on catalog-model
  - configures repository and JPA backend
  - uses QProduct to build predicates

catalog-app
  - configures the application
  - invokes appropriate services and repositories
```

Clearly designate which module is responsible for generating Q-types. Annotation processors normally process elements during the compilation of the module containing those sources; merely adding a dependency containing already-compiled entities to another module does not mean the downstream module's processor will regenerate all Q-types for those classes.

If `catalog-model` owns code generation, the artifact consumed by downstream modules must contain `QProduct.class`. Leaving `.java` files only in temporary output on a developer's machine without compiling or packaging them properly makes them unusable to other modules.

### API or Implementation Dependency?

If a module exposes Q-types or Querydsl types in its public API, consuming modules need the relevant types on their compile classpath. With Gradle's `java-library` model, carefully weigh the `api` vs. `implementation` boundary, or declare dependencies directly in consuming modules per your design.

Do not assume processor dependencies are transitively passed to other modules. A processor is a build tool for the module owning code generation, not a capability automatically inherited just by depending on that module.

Nor should you generate Q-types for the same entity independently across multiple modules and bundle duplicate copies into one application. Packaging requires a single clear owner for each generated class.

## 10. IDE, Clean Build, and CI Must Follow the Same Process

An IDE may retain stale Q-types, auto-enable annotation processing, or mark generated source roots using its own settings. Therefore, the IDE showing no red errors is not enough to prove a reproducible build.

A reliable pipeline must meet these criteria:

- From a clean checkout with no prior build output, the build generates and compiles all required Q-types.
- Processor configuration lives in the build definition, not solely in personal IDE settings.
- JDK and build tool versions in CI align with project configuration.
- Output artifacts contain the classes needed by downstream modules or runtime.
- When an entity changes, generated code is updated from the primary source rather than edited manually.

Do not rely on stale caches as a required part of the workflow. Caching can speed things up, but a valid build must never depend on Q-types that only exist from an earlier run on a specific machine.

If the IDE uses a different JDK from the build or CI, verify which compiler actually runs the processor. Having environments display the same language level in the editor does not guarantee annotation processing behaves identically.

## 11. Stage-by-Stage Troubleshooting

| Symptom | Layer to Inspect | Possible Causes |
| --- | --- | --- |
| `cannot find symbol QProduct` | Generation and compilation | Processor did not run, entity not recognized, or generated sources not compiled |
| `JPAAnnotationProcessor` not found | Processor path | APT artifact missing or coordinates, classifier, or processor config incompatible |
| Processor missing persistence API classes | Processor path and namespace | API missing from processor path or wrong Jakarta/Javax line used |
| Q-file not updated after editing entity | Generation and output | Looking at stale generated code, task not processing expected sources, or config only in IDE |
| `Attempt to recreate a file for type` | Annotation processing | Duplicate generation mechanism, overlapping processors, or generated code re-processed |
| `duplicate class` for Q-type | Source roots and packaging | Multiple sources or classes with same name, including generated and manually managed copies |
| Another module cannot resolve Q-type | Module boundaries | Artifact lacks Q-class or compile dependencies do not expose required types |
| Q-type missing at runtime | Packaging and runtime classpath | Generated source existed but class was not packaged or its dependency is missing at runtime |
| Works in IDE, fails in CI | Build reproducibility | IDE has separate processor config, different JDK, or relies on stale output |
| Q-type exists but repository fails to initialize | Store integration | Missing executor implementation, backend library, or valid mapping |

Exact error messages depend on tools and versions. The table categorizes causes to locate the right configuration layer; it does not claim a message always has only one cause.

### Avoid Fixing the Wrong Layer

If the processor is missing `jakarta.persistence.Entity`, adding a runtime dependency may not fix a separate processor path. If a repository lacks a Querydsl implementation for the store, running Q-type generation repeatedly will not supply that implementation either.

Similarly, a multiple-results error on `findOne` is a query-semantics or data issue, not evidence that the annotation processor malfunctioned.

## 12. Checklist When Upgrading Dependencies or Changing Models

A change to Querydsl, the persistence API, JDK, or build tools can impact both runtime and code generation at once. When making such a change, verify:

1. Do the coordinates, versions, and classifiers of runtime and APT still form a compatible combination?
2. Does the processor path still have all required APIs?
3. Is processor activation still declared clearly by the build?
4. Are Q-types regenerated from the new sources?
5. Do consuming modules and packaged artifacts use the new classes?
6. Does the store's Spring Data module still support the way the executor is used?

Do not bump a single version number while keeping stale generated code just to let compilation pass temporarily. The goal is a repeatable build chain from domain source to runnable artifact.

## 13. Self-Practice Scenarios

Use a sample module to verify each scenario in turn:

| Scenario | What to Verify |
| --- | --- |
| Generate from initial Product entity | Q-type appears in the right package with properly typed paths |
| Rename `name` to another property name | Newly generated code reflects the change; stale references fail at compile time |
| No output from previous build remains | Build still generates and compiles Q-types automatically |
| Move entity into a separate module | Repository module receives the Q-class from the right artifact |
| Tests only use main entities | No duplicate generation of the same Q-type in test sources |
| Add another annotation processor | Explicit configuration does not accidentally exclude that processor |
| Inspect packaged artifact instead of only source folders | Required classes are present, not just temporary generated Java files |
| Switch to a document model | Processor and executor implementation are re-evaluated for the store |

Managing Querydsl effectively requires a clear owner for domain sources and Q-types, a compatible dependency set, and a build that runs annotation processing automatically. Commons provides the repository abstraction; Q-types and code generation tools support typed expressions; the store module completes execution. Keeping these boundaries clear lets you fix errors at the right stage instead of depending on stale generated code or IDE-specific settings.