# Configuring Enhancement During the Build and Verifying Enhanced Bytecode

Hibernate can use **bytecode enhancement** to add behavior to compiled entity classes. This process transforms bytecode so Hibernate can track attribute access, load lazy attributes on demand, detect changes via inline dirty tracking, and assist with bidirectional association synchronization.

With **build-time enhancement**, the transformation takes place during the build after Java/Kotlin source is compiled. Entity source files remain ordinary source code; the classes packaged into the application are the enhanced classes.

An enhancement configuration is only valuable when the build actually runs the enhancer on the right output classes and the application executes those transformed classes. Therefore, the work does not stop at adding a plugin to Gradle or Maven. You must know which features are enabled, when the plugin executes, where output classes reside, how to inspect bytecode, and how to verify runtime behavior.

This lesson focuses on three tasks:

1. Configuring Hibernate enhancement in Gradle or Maven builds.
2. Understanding lazy initialization, dirty tracking, and association management features.
3. Verifying that classes were enhanced and the application actually uses that bytecode.

## 1. What Is Bytecode Enhancement?

Java source is compiled into bytecode inside `.class` files. Hibernate can transform this bytecode to add hooks that the ORM uses when entities are read or modified.

General pipeline:

~~~mermaid
flowchart TD
    A["Entity source: .java / .kt"] --> B["Java/Kotlin compiler"]
    B --> C["Compiled entity .class"]
    C --> D["Hibernate bytecode enhancer"]
    D --> E["Enhanced entity .class"]
    E --> F["Packaged into JAR/WAR"]
    F --> G["Application runs with enhanced classes"]
~~~

Enhancement does not modify source code. The build tool processes compiled classes and writes enhanced bytecode back to the corresponding output or a configured output location.

For example, the entity can still be written normally:

~~~java
@Entity
public class Document {

    @Id
    private Long id;

    private String title;

    @Basic(fetch = FetchType.LAZY)
    private String content;
}
~~~

When the class is enhanced with lazy initialization, Hibernate can intercept accesses to the `content` attribute to load the value from the database on demand, rather than always loading large content immediately when hydrating the entity.

### 1.1. How Does Enhancement Differ from Proxies?

A **proxy** is typically a placeholder object representing an unloaded entity or association. When the application accesses needed data, the proxy can trigger a query to retrieve the real entity.

**Bytecode enhancement** transforms the entity class itself to add ORM support capabilities. Enhancement features can supplement or alter how Hibernate implements lazy loading and dirty tracking.

| Mechanism | Target of effect | Example |
| --- | --- | --- |
| Entity proxy | Placeholder object for an entity | Lazy reference to Customer |
| Bytecode enhancement | Bytecode of the entity class | Lazy basic attribute, inline dirty tracking |
| Fetch plan | How queries load associations | JOIN FETCH, EntityGraph, batch fetching |

Enhancement does not mean every association becomes automatically lazy or every query becomes fewer. Mappings, fetch plans, and access patterns still dictate which data must be loaded.

### 1.2. When Is Enhancement Typically Performed?

Hibernate supports enhancement in different ways depending on the environment. In applications built with Gradle/Maven, **build-time enhancement** is usually easy to control because bytecode is transformed before packaging and execution.

Common steps:

1. Compile source.
2. Run the enhancer on compiled entity classes.
3. Run tests or package from the enhanced output.
4. Deliver that artifact to runtime.

Ensure the enhancer runs after the compiler. If a plugin is merely declared without participating in the actual lifecycle/tasks, classes may remain untransformed original bytecode.

## 2. Core Features of Hibernate Enhancement

Hibernate offers common enhancement options:

- `enableLazyInitialization`
- `enableDirtyTracking`
- `enableAssociationManagement`

These options are independent in purpose. You do not necessarily have to enable all of them for every application.

### 2.1. Lazy Initialization

Lazy attribute loading allows Hibernate to defer loading certain persistent attributes until the application actually accesses them.

Example:

~~~java
@Entity
@Table(name = "documents")
public class Document {

    @Id
    @GeneratedValue
    private Long id;

    private String title;

    @Basic(fetch = FetchType.LAZY)
    @LazyGroup("document-content")
    @Column(columnDefinition = "text")
    private String content;

    @Basic(fetch = FetchType.LAZY)
    @LazyGroup("document-content")
    @Column(columnDefinition = "text")
    private String extractedText;
}
~~~

`@LazyGroup` is a Hibernate annotation. Two attributes in the same group can be loaded together when the group is initialized. Attributes without a declared group may belong to a default group per Hibernate rules.

When the application loads Document solely to display `title`, Hibernate does not yet need to load large `content`. When code calls `document.getContent()`, the enhancement-backed interceptor can ask the provider to load lazy state.

**Note:** `FetchType.LAZY` on a basic attribute is a laziness request that providers may treat as a hint under the JPA contract; Hibernate's lazy basic property support requires suitable bytecode enhancement. Without enhancement, the provider may load the field eagerly or fail to perform property-level lazy loading as desired.

### 2.2. Inline Dirty Tracking

Traditional dirty checking can compare an entity's current state against a snapshot saved by Hibernate when the entity was loaded or synchronized.

With **inline dirty tracking**, the enhancer adds a mechanism to mark an attribute as modified when code updates the field. Hibernate can use that information to identify dirty fields, reducing some snapshot comparison overhead.

Example:

~~~java
Document document = em.find(Document.class, id);

document.rename("New document");
// Enhanced class can mark title as dirty.

em.flush();
~~~

Dirty tracking does not run an UPDATE immediately when a setter is called. Hibernate still synchronizes changes according to flush mode and transaction. Enhancement helps the provider recognize changes; flush/commit decides when SQL executes and the transaction commits.

A note on mutable values: if an attribute holds a reference to a mutable object and that object is modified internally without a field write observable by the enhancer, inline tracking may not detect it as expected. Understand the data types, custom types, and dirty checking strategy in use; do not assume inline tracking always replaces all snapshot checks.

### 2.3. Bidirectional Association Management

With bidirectional relationships, application code usually has to keep both sides of the object graph in sync.

Example:

~~~java
@Entity
public class Department {

    @OneToMany(mappedBy = "department")
    private Set<Employee> employees = new HashSet<>();

    public void addEmployee(Employee employee) {
        employees.add(employee);
        employee.setDepartment(this);
    }
}
~~~

If you only add Employee to the collection without updating `Employee.department`, the two sides in memory can become inconsistent. Hibernate enhancement with association management can assist by automatically synchronizing both sides for properly mapped associations.

However, this feature does not replace designing the owning side, helper methods, and domain rules. Check clearly how the application modifies associations, avoiding unwanted side effects from both enhancer and business code.

### 2.4. Feature Comparison Table

| Feature | Purpose | When to consider enabling |
| --- | --- | --- |
| Lazy initialization | Defer loading lazy attributes | Entities have large basic fields or associations needing lazy state |
| Dirty tracking | Track modified fields inline | Workloads with many managed entities or wanting to reduce snapshot comparison cost |
| Association management | Assist bidirectional association synchronization | Bidirectional mappings are well-designed and provider help keeping the graph consistent is desired |

Do not enable a feature simply because the plugin provides it. Each feature should have a use case, tests, and an understanding of its impact on existing code.

## 3. Configuring Build-Time Enhancement with Gradle

Hibernate provides a Gradle plugin with plugin ID `org.hibernate.orm`. The plugin version should **match the Hibernate ORM runtime version** used by the application, so the enhancer and runtime share the same bytecode format/semantics.

Gradle Groovy DSL example:

~~~groovy
plugins {
    id 'java'
    id 'org.hibernate.orm' version 'YOUR_HIBERNATE_VERSION'
}

dependencies {
    implementation 'org.hibernate.orm:hibernate-core:YOUR_HIBERNATE_VERSION'
}

hibernate {
    enhancement {
        enableLazyInitialization = true
        enableDirtyTracking = true
        enableAssociationManagement = true
    }
}
~~~

Replace `YOUR_HIBERNATE_VERSION` with the project's Hibernate ORM version. The example shows structure; do not use a plugin version different from runtime without confirming compatibility.

### 3.1. Gradle Kotlin DSL

For `build.gradle.kts`:

~~~kotlin
plugins {
    java
    id("org.hibernate.orm") version "YOUR_HIBERNATE_VERSION"
}

dependencies {
    implementation("org.hibernate.orm:hibernate-core:YOUR_HIBERNATE_VERSION")
}

hibernate {
    enhancement {
        enableLazyInitialization = true
        enableDirtyTracking = true
        enableAssociationManagement = true
    }
}
~~~

Gradle Kotlin DSL uses Kotlin syntax, while the enhancement properties retain the same meaning.

### 3.2. Using Version Catalogs or Dependency Management

In projects using version catalogs, BOMs, or convention plugins, centralize the Hibernate version in a single managed source. The goal is to prevent scenarios where:

- The Gradle enhancement plugin is on version A.
- `hibernate-core` is on version B.
- A transitive dependency pulls in Hibernate version C.

If the project uses a Hibernate BOM or Spring Boot dependency management, verify the actual runtime version with dependency insight rather than looking only at direct declarations.

### 3.3. Enhancement in Multi-Module Gradle

In multi-module projects, the plugin must be applied to the module **that actually compiles the entity classes**. If entities reside in a `domain` module, configuring the plugin only in the `application` module may fail to transform classes in an already-built dependency.

Verify:

- Which module contains `@Entity`.
- Which module applies the Hibernate Gradle plugin.
- Which output classes get packaged.
- Whether test/application modules consume the enhanced artifact.

Do not assume a plugin in the root project automatically enhances all subprojects without configuring plugin application and tasks per module.

### 3.4. Inspecting Gradle Tasks and Lifecycle

Task names and wiring can vary across plugin versions. Use:

~~~bash
./gradlew tasks --all
~~~

to inspect related tasks, and:

~~~bash
./gradlew clean classes
~~~

to run a clean build and compile classes. The Hibernate Gradle plugin integrates enhancement into the compile/classes lifecycle in its own way; inspect your project's task graph rather than guessing from task names.

If using Kotlin, Scala, or custom source sets, confirm the corresponding compiled output falls within the enhancer's scope.

## 4. Configuring Enhancement with Maven

For Maven, Hibernate provides the plugin:

`org.hibernate.orm.tooling:hibernate-enhance-maven-plugin`

The plugin must run after sources are compiled, typically in the `process-classes` phase.

Example configuration in `pom.xml`:

~~~xml
<properties>
    <hibernate.version>YOUR_HIBERNATE_VERSION</hibernate.version>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.hibernate.orm.tooling</groupId>
            <artifactId>hibernate-enhance-maven-plugin</artifactId>
            <version>YOUR_HIBERNATE_VERSION</version>
            <executions>
                <execution>
                    <phase>process-classes</phase>
                    <goals>
                        <goal>enhance</goal>
                    </goals>
                </execution>
            </executions>
            <configuration>
                <enableLazyInitialization>true</enableLazyInitialization>
                <enableDirtyTracking>true</enableDirtyTracking>
                <enableAssociationManagement>true</enableAssociationManagement>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

Replace both placeholders with the matching Hibernate ORM version. In projects with property/version management, use the same managed value for dependencies and the enhancer plugin to prevent version drift.

### 4.1. Why Choose process-classes?

The Maven lifecycle runs `compile` before `process-classes`. The enhancer needs compiled classes to transform bytecode, making this phase an appropriate point.

You can run:

~~~bash
mvn clean process-classes
~~~

or:

~~~bash
mvn clean verify
~~~

`verify` traverses earlier phases, including `process-classes` and test/package depending on the lifecycle. Check Maven logs to confirm the `enhance` goal actually executed.

### 4.2. Entities in Test Sources

Normally production entities reside in `src/main/java` and are enhanced during `process-classes`. If a project has separate entity test fixtures in `src/test/java`, decide whether test classes need enhancement and configure phases/plugin executions accordingly. Do not assume main-class configuration automatically enhances all test fixtures.

### 4.3. Multi-Module Maven

If entities reside in a submodule, the plugin must be configured and executed in that module or inherited from a parent per the build structure. Merely declaring the plugin in a parent without matching execution/configuration may not produce enhancement where needed.

Inspect the artifact of the module holding entities, not just the final executable artifact.

## 5. Which Features Should You Enable?

A minimal configuration may enable only lazy initialization:

~~~groovy
hibernate {
    enhancement {
        enableLazyInitialization = true
    }
}
~~~

If the application wants inline dirty tracking:

~~~groovy
hibernate {
    enhancement {
        enableLazyInitialization = true
        enableDirtyTracking = true
    }
}
~~~

If association management is needed:

~~~groovy
hibernate {
    enhancement {
        enableLazyInitialization = true
        enableDirtyTracking = true
        enableAssociationManagement = true
    }
}
~~~

The configurations above are Gradle Groovy DSL examples. For Maven/Kotlin DSL, use the corresponding property names in the plugin configuration.

### 5.1. Lazy Initialization Still Needs Suitable Lazy Mappings

Enabling the enhancer does not automatically turn all fields lazy. Entities must still carry mappings indicating which attributes should load lazily, for example:

~~~java
@Basic(fetch = FetchType.LAZY)
private String largeText;
~~~

Or associations:

~~~java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;
~~~

Lazy loading is also governed by query fetch joins, EntityGraphs, fetch profiles, batch fetching, persistence context state, and when the application accesses the attribute.

### 5.2. Dirty Tracking Does Not Alter Transaction Semantics

Even when an entity is enhanced and Hibernate marks a field dirty immediately upon modification, SQL still depends on flush. Do not mistake dirty tracking for auto-save:

~~~java
document.setTitle("New version");
// SQL has not necessarily run yet.

em.flush();
// Synchronizes pending changes.

tx.commit();
// Commits the transaction.
~~~

### 5.3. Association Management Does Not Change Mapping Ownership

If an association's owning side is `Employee.department`, the enhancer does not turn the inverse side into the owning side at will. The database is still updated according to JPA owning-side rules. Keep mappings accurate and test adding/removing associations from each side.

## 6. Verifying That the Build Actually Ran Enhancement

This is a crucial step. A build file containing plugin configuration **is not enough to prove classes were enhanced**.

Verify at least at two levels:

1. **Bytecode/build output:** whether compiled classes show signs of enhancer transformation.
2. **Runtime behavior:** whether the application loads those enhanced classes and the enabled features work properly.

### 6.1. Locating the Output Directory

Typically:

| Build tool | Typical class output |
| --- | --- |
| Gradle Java | `build/classes/java/main` |
| Gradle Kotlin | `build/classes/kotlin/main` |
| Maven | `target/classes` |

Paths may vary if the project uses custom source sets, Kotlin plugins, custom module layouts, or custom output directories.

After building, locate the exact entity class in the output. Do not inspect the source folder or an old IDE directory and conclude enhancement succeeded.

### 6.2. Clean Build Before Verifying

Gradle:

~~~bash
./gradlew clean classes
~~~

Maven:

~~~bash
mvn clean process-classes
~~~

Cleaning removes old unenhanced class outputs. With only incremental builds, it can be hard to tell whether a class is fresh output or leftover bytecode from an earlier build.

If the build task fails to run the enhancer, a clean build will not fix the configuration itself; it just makes the output state clearer.

## 7. Using javap to Inspect Bytecode

The JDK provides the `javap` tool to inspect class structure and bytecode.

Gradle:

~~~bash
javap -p -classpath build/classes/java/main com.example.domain.Document
~~~

Maven:

~~~bash
javap -p -classpath target/classes com.example.domain.Document
~~~

Depending on the Hibernate version and enabled features, an enhanced class may implement related interfaces/hooks such as:

- `org.hibernate.engine.spi.Managed`
- `org.hibernate.engine.spi.PersistentAttributeInterceptable`
- `org.hibernate.engine.spi.SelfDirtinessTracker`

You may see synthetic methods generated by the enhancer, often prefixed with `$$_hibernate_`, such as interceptor, dirty attribute, or association management hooks. **Specific interface and method names are implementation details that can change across Hibernate versions and features.**

Do not write brittle scripts asserting a hard-coded list of internal methods as a stable API across versions. Use `javap` to observe class output for your project's exact version.

### 7.1. Viewing Detailed Bytecode

~~~bash
javap -p -c -classpath build/classes/java/main com.example.domain.Document
~~~

The `-c` option displays method bytecode. You can verify whether getters/setters or field accesses were transformed to invoke enhancement hooks.

This is stronger technical evidence than merely seeing the plugin in `build.gradle`. Still, bytecode output must be paired with runtime tests to ensure the application actually loads those classes.

### 7.2. If javap Cannot Find the Class

Check:

- Full package/class name.
- Current module and output directory.
- Whether the source set is Java or Kotlin.
- Whether the build has executed compile and enhancement.
- Whether the class is packaged from a different output location.

For example, `com.example.domain.Document` must be located in a classpath root matching the package path `com/example/domain/Document.class`.

## 8. Verifying via Reflection and Hibernate SPI

In tests or diagnostic code, you can check marker interfaces that Hibernate uses on enhanced entities.

Example:

~~~java
import org.hibernate.engine.spi.PersistentAttributeInterceptable;
import org.hibernate.engine.spi.SelfDirtinessTracker;

Document document = em.find(Document.class, id);

boolean supportsLazyInterception =
    document instanceof PersistentAttributeInterceptable;

boolean supportsInlineDirtyTracking =
    document instanceof SelfDirtinessTracker;

System.out.println(supportsLazyInterception);
System.out.println(supportsInlineDirtyTracking);
~~~

If the corresponding features are enabled and the class is enhanced, the appropriate interfaces may be present. However, this is a **Hibernate SPI**, not a domain API that business code should depend on for execution.

Use this check in diagnostic/integration tests tied to a specific Hibernate version. When upgrading ORM, update checks according to documentation and actual bytecode.

### 8.1. Using Reflection to Check Where a Class Was Loaded From

You can print the class origin:

~~~java
Class<?> type = Document.class;

System.out.println(
    type.getProtectionDomain()
        .getCodeSource()
        .getLocation()
);
~~~

This helps detect which JAR/module output the runtime is loading classes from. If the build enhanced `build/classes/...` yet the test runner or IDE loads a different class from an old output directory, behavior may not match expectations.

## 9. Verifying That Lazy Attributes Actually Work

A test should verify behavior, not just marker interfaces.

Entity:

~~~java
@Entity
@Table(name = "documents")
public class Document {

    @Id
    private Long id;

    private String title;

    @Basic(fetch = FetchType.LAZY)
    @LazyGroup("content")
    private String content;

    public String getTitle() {
        return title;
    }

    public String getContent() {
        return content;
    }
}
~~~

Test idea:

~~~java
Document document = em.find(Document.class, documentId);

boolean loadedBefore =
    em.getEntityManagerFactory()
      .getPersistenceUnitUtil()
      .isLoaded(document, "content");

String content = document.getContent();

boolean loadedAfter =
    em.getEntityManagerFactory()
      .getPersistenceUnitUtil()
      .isLoaded(document, "content");
~~~

In a mapping and provider supporting lazy basic attributes, the goal is for `content` to be unloaded after loading the root entity, and then initialized when accessing the getter within a valid persistence context.

You can use SQL logging or `StatementInspector` to confirm the secondary query actually executes when reading content. Results also depend on whether the initial query fetched this field, second-level cache, lazy groups, transactions, and provider.

### 9.1. Do Not Let the Initial Query Inadvertently Fetch the Attribute

If the query uses a fetch plan retrieving all fields/associations or a different projection, the field may already be loaded. In that case, the test does not prove lazy loading failed; the test requested the data from the start.

Design tests with explicit queries, data large enough to distinguish behavior, and SQL inspection.

### 9.2. The Persistence Context Must Still Be Usable

Lazy attributes need a valid persistence context/session to load state. If the entity is detached or the session has closed before the getter triggers lazy loading, out-of-session lazy initialization errors can occur.

Enhancement does not remove persistence context lifecycle requirements.

## 10. Verifying Inline Dirty Tracking

An integration test can:

1. Load a managed entity.
2. Modify one persistent field.
3. Flush.
4. Observe SQL UPDATE and parameters.
5. Check version if the entity has `@Version`.
6. Ensure unchanged fields are not written beyond the expected mapping/update strategy.

If marker inspection is needed, Hibernate has the `SelfDirtinessTracker` interface in its SPI; depending on version, dirty attribute names may be read via corresponding synthetic/interface methods. Because these methods are SPI details, do not use them in business logic.

### 10.1. Also Test Mutable Values

If an entity has mutable attributes, such as custom value objects or internally mutable structures, test whether mutating internally without calling a setter is detected. Inline tracking primarily tracks attribute changes observed by the enhancer; do not assume it detects every deep mutation on every object.

If a data type needs snapshot comparison or a custom mutability plan, configure and test accordingly.

## 11. Verifying Association Management

With bidirectional associations:

~~~java
Department department = em.find(Department.class, departmentId);
Employee employee = em.find(Employee.class, employeeId);

department.getEmployees().add(employee);
~~~

If association management enhancement is enabled and mappings match, Hibernate can help update the opposite side when one side is modified. Verify in tests:

- Department's collection contains Employee.
- `employee.getDepartment()` points to Department as expected.
- The owning side is actually synchronized.
- Flush writes the proper foreign key.
- Reloading in a fresh persistence context preserves the right relationship.

Still, domain code should provide explicit relationship-mutating APIs such as `department.addEmployee(employee)`. Do not rely on every direct collection edit automatically satisfying business invariants.

## 12. Inspecting the Final Artifact, Not Just Class Output

A build may produce enhanced classes while the packaging step pulls classes from a different output. Therefore, verify the final JAR/WAR.

Maven:

~~~bash
jar tf target/application.jar
~~~

With a Spring Boot executable JAR, entities may sit inside a dependency JAR in `BOOT-INF/lib` or as classes in `BOOT-INF/classes` depending on module/build. You can extract the artifact and run `javap` with the appropriate classpath to inspect.

Gradle:

~~~bash
jar tf build/libs/application.jar
~~~

File names and archive layouts depend on packaging plugins. What must be confirmed is that **deployed classes are the enhanced classes**, not pre-enhancer compiled versions.

### 12.1. Checking the Runtime Classpath

If entities reside in a separate domain module, the application may consume a cached/published artifact from an earlier build. Identify which JAR runtime loads via `CodeSource`, then inspect that exact artifact.

Tests run via Gradle/Maven are usually more trustworthy than running a main class from an IDE if the IDE does not invoke the enhancer.

## 13. Configuration in CI and Reproducible Builds

So enhancement does not depend on developer machines:

- Declare plugins and versions in build scripts.
- Bind enhancement into standard build lifecycles/tasks.
- Run clean builds in CI.
- Run integration tests after enhancement.
- Package from enhanced output.
- Never manually edit classes in build outputs.
- Never overwrite enhanced classes with unenhanced ones during packaging.
- Keep plugin and Hibernate runtime versions compatible.

An illustrative pipeline:

~~~text
Checkout source
    ↓
Resolve dependencies
    ↓
Compile entities
    ↓
Hibernate enhancement
    ↓
Unit / integration tests
    ↓
Package JAR/WAR
    ↓
Verify artifact
    ↓
Publish/deploy
~~~

If incremental builds succeed on a developer machine yet CI clean builds fail, inspect task dependencies and phase execution. Enhancement must be part of a reproducible build, not a personal IDE step.

## 14. Multi-Module Builds, Test Fixtures, and IDEs

### 14.1. Entities in a Separate Module

If `domain-model` contains entities while `web-app` merely depends on it, enhance classes inside `domain-model`. Configuring the enhancer solely in `web-app` may fail to transform classes in an already-compiled and packaged dependency.

### 14.2. Test Fixtures Can Also Contain Entities

If integration tests define entity classes inside `src/test/java`, the main-source enhancer does not automatically process test classes. Only add an execution for test output when genuinely needed; avoid re-enhancing classes that were already processed.

### 14.3. IDEs Can Run Unenhanced Classes

Some IDEs compile Java directly to a separate output directory without invoking Gradle/Maven enhancers. When testing from the IDE, classes may be unenhanced even when the command-line build is configured properly.

Solutions:

- Use Gradle/Maven run configurations for tests requiring enhancement.
- Or configure the IDE to delegate builds to the build tool.
- Verify the actual classpath in tests.
- Clean stale IDE outputs when needed.

Do not conclude a plugin is broken from a single IDE run if the IDE does not execute enhancement tasks.

## 15. Common Configuration Errors

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Plugin declared yet classes lack enhancement hooks | Enhancer task/phase did not run | Inspect Gradle task graph or Maven logs |
| Lazy basic attribute still loads eagerly | Missing enhancement, mapping/query already fetches field, or provider treats LAZY as hint | Inspect bytecode, SQL, and fetch plan |
| Dirty tracking marker absent | Feature disabled or class not enhanced | Inspect plugin config and `javap` |
| Marker absent at runtime despite build output having it | Runtime loads a different JAR/class | Print `CodeSource`, check classpath |
| Works locally, fails on CI | Build relies on IDE/incremental output | Run clean build and tests on CI |
| One module enhanced, another is not | Plugin applied only to a module without entities | Check which module holds `@Entity` |
| Test entities not enhanced | Enhancer processes only main classes | Check test output and execution phases |
| Build fails after Hibernate upgrade | Plugin/runtime version mismatch or bytecode compatibility | Align versions and read enhancer errors |
| Bidirectional associations inconsistent | Mapping/owning side or feature disabled/inapplicable | Test mutating both sides and reload |
| Build runs enhancer multiple times | Duplicate task/plugin execution configured | Check task graph and Maven executions |

## 16. When Should You Not Enable Every Feature Immediately?

Enhancement affects bytecode and how Hibernate observes entities. In older projects or complex domain models, enabling every feature simultaneously can make it hard to isolate behavioral changes.

A cautious rollout:

1. Identify the use case needing enhancement.
2. Enable one feature first—usually lazy property or dirty tracking that the app genuinely needs.
3. Run a clean build.
4. Inspect class bytecode.
5. Write integration tests proving the behavior.
6. Measure SQL, load counts, and performance.
7. Enable the next feature if there is clear benefit.
8. Re-run association/lifecycle tests.

Not every application needs association management enhancement or lazy basic attributes. A minimal configuration is easier to reason about and operate.

## 17. Enhancement Does Not Replace Fetch Planning

Even with lazy initialization enabled, a query can still load associations via:

- `JOIN FETCH`.
- `EntityGraph`.
- Fetch profiles.
- Batch fetching.
- Subselect fetching.
- EAGER mappings.

If a query already fetched an association, enhancement cannot make that data "unloaded" again. Enhancement adds capabilities to classes; the fetch plan determines which data a specific query retrieves.

Similarly, lazy loading does not guarantee avoiding N+1. If code loops over 100 entities and accesses a lazy association that is not batch-fetched, many queries can still be emitted. Combine enhancement with fetch plans and SQL measurement.

## 18. An End-to-End Verification Example

Suppose the project has an entity:

~~~java
@Entity
@Table(name = "articles")
public class Article {

    @Id
    @GeneratedValue
    private Long id;

    private String title;

    @Basic(fetch = FetchType.LAZY)
    @LazyGroup("article-body")
    @Column(columnDefinition = "text")
    private String body;

    @Version
    private Long version;

    public String getTitle() {
        return title;
    }

    public String getBody() {
        return body;
    }

    public void rename(String value) {
        title = value;
    }
}
~~~

The build configuration enables lazy initialization and dirty tracking. A test can execute:

~~~java
@Test
@Transactional
void enhancedArticleSupportsLazyStateAndDirtyTracking() {
    Article article = entityManager.find(Article.class, articleId);

    boolean bodyLoaded = entityManager
        .getEntityManagerFactory()
        .getPersistenceUnitUtil()
        .isLoaded(article, "body");

    String body = article.getBody();

    boolean bodyLoadedAfterAccess = entityManager
        .getEntityManagerFactory()
        .getPersistenceUnitUtil()
        .isLoaded(article, "body");

    article.rename("New title");
    entityManager.flush();

    assertThat(body).isNotNull();
    assertThat(bodyLoadedAfterAccess).isTrue();
}
~~~

The test illustrates how to observe a lazy attribute. Asserting that `bodyLoaded` must be false should only be added when the test query/fetch plan ensures the field was not pre-loaded and the environment genuinely supports property-level laziness. Do not force that assertion in a test whose query already fetched the full Article.

For dirty tracking, check SQL UPDATE/version or version-appropriate SPI markers; do not infer dirty tracking solely from a successful flush, since standard snapshot dirty checking can produce the same UPDATE.

### 18.1. Separate Bytecode Verification

After building, run `javap` on Article in the output directory and verify the class has suitable hooks/interceptors. Next, print `CodeSource` in tests to confirm runtime Article comes from the enhanced output.

Combining build evidence, bytecode evidence, and runtime behavior helps distinguish three separate failures: plugin did not run, enhancer processed the wrong classes, or runtime loaded the wrong artifact.

## 19. Implementation Checklist

### Build Configuration

- [ ] Choose Gradle or Maven plugin matching Hibernate ORM.
- [ ] Align enhancer and runtime versions.
- [ ] Enable features with concrete use cases.
- [ ] Place the enhancer after the compile step.
- [ ] Configure the exact module/source sets containing entities.
- [ ] Avoid enhancement being skipped or unintentionally duplicated.

### Class Verification

- [ ] Run a clean build.
- [ ] Locate the exact output directory.
- [ ] Use `javap -p` to inspect classes/interfaces.
- [ ] Use `javap -p -c` when needing to inspect bytecode.
- [ ] Verify marker interfaces/hooks appropriate for the version.
- [ ] Verify the runtime classpath and final artifact.

### Behavior Verification

- [ ] Test lazy attributes with a fetch plan that does not pre-load fields.
- [ ] Inspect SQL when lazy attributes are accessed.
- [ ] Test dirty tracking via field changes and flush.
- [ ] Test association management if enabled.
- [ ] Test lifecycle when entity is detached / session closed.
- [ ] Run tests through Gradle/Maven and CI clean builds.

## 20. Hands-On Exercises

### Exercise 1 — Identifying the Build Stage

Why does the Hibernate enhancer need to process classes after the Java/Kotlin compiler creates `.class` files? If the enhancer ran before the compiler, which entities could it transform?

### Exercise 2 — Gradle

Write a Gradle configuration using the `org.hibernate.orm` plugin, enabling lazy initialization and dirty tracking. Why should the plugin version match `hibernate-core`?

### Exercise 3 — Maven

Add `hibernate-enhance-maven-plugin` to the `process-classes` phase. Explain why configuring the plugin without an appropriate execution/goal can leave classes unenhanced.

### Exercise 4 — Bytecode

After building, use `javap -p` and `javap -p -c` to inspect an entity. Which interfaces or hook methods might appear? Why should synthetic method names not be treated as a stable API?

### Exercise 5 — Lazy Attributes

A `@Basic(fetch = LAZY)` field still loads immediately. State at least three possible causes: missing enhancement, query already fetched the field, or another fetch configuration. How do you use SQL logs and `PersistenceUnitUtil` to distinguish them?

### Exercise 6 — Dirty Tracking

An entity has inline dirty tracking, yet UPDATE still only runs at flush. Explain why enhancement does not turn setters into auto-commit.

### Exercise 7 — IDE and CI

A clean Gradle build performs enhancement, yet running tests from the IDE shows no marker interfaces. Which classpaths/build outputs should you check?

### Exercise 8 — Multi-Module

Entities reside in the `domain` module, while the enhancer is configured only in the `application` module. Why might the domain artifact still hold unenhanced classes? Where should the plugin be placed?

### Suggested Answers

- **Exercise 1:** The enhancer transforms compiled bytecode; before compilation, no entity `.class` files exist to process.
- **Exercise 2:** Use matching compatible plugin and runtime versions to prevent the enhancer from emitting bytecode incompatible with the provider.
- **Exercise 3:** The plugin needs a goal bound to a lifecycle phase after compilation.
- **Exercise 4:** You may see Hibernate interfaces/hooks such as `PersistentAttributeInterceptable`, `SelfDirtinessTracker`, and `$$_hibernate_...` methods; these are version-specific implementation details.
- **Exercise 5:** Check enhancer, query fetch plan, loaded state, and actual SQL.
- **Exercise 6:** Dirty tracking marks changes; flush synchronizes SQL and commit confirms the transaction.
- **Exercise 7:** The IDE may compile to a separate output directory and skip the enhancer; inspect `CodeSource`, classpath, and build delegation.
- **Exercise 8:** Enhance inside the module that actually compiles entity classes, then package and consume the enhanced artifact.

---

**Takeaway:** Build-time enhancement transforms entity bytecode after compilation. Gradle/Maven must run the right plugin, right version, and right module holding entities. Verify class output with `javap`, confirm which classes runtime actually loads, and write integration tests for lazy loading, dirty tracking, or association management used by the application. **Plugin configuration is only a declaration; bytecode and runtime behavior prove enhancement took effect.**
