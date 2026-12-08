# When to Split a Project into Multiple Build Modules

A Java project can start with a single module: source code, resources, tests, and build configuration all live in one project. As the project grows, different parts of the system may take on different responsibilities, dependencies, rates of change, and testing approaches. At that point, splitting the project into multiple build modules can help control dependencies, reuse components, and organize the development workflow more effectively.

However, more modules do not automatically make a project better. Every new module adds configuration, dependency boundaries, versioning rules, build steps, and coordination overhead. If you split purely by package count or based on a vague feeling that the project has become large, the system can become harder to understand without delivering real benefits.

The decision should be based on concrete problems caused by the current structure: whether parts need to be built and tested independently, whether they have clear responsibility boundaries, whether they can be reused or released separately, and whether coordination overhead between parts is significant. This lesson covers the signs, benefits, trade-offs, and how to transition from a single module to multiple modules with Maven or Gradle.

## 1. What Is a Build Module?

A build module is a unit recognized and managed separately by the build tool. Depending on the tool, it can have:

- Its own source code and resources.
- Its own direct and transitive dependencies.
- Its own compiler, test, and packaging configuration.
- Its own set of build tasks.
- Its own output artifact, such as a JAR.
- Other modules depending on it.

For example, an application can be split into:

    product-system/
      domain/
      application/
      web/
      infrastructure/

Each directory can be a build module. The `domain` module contains core business rules; `application` orchestrates use cases; `web` provides the HTTP API; `infrastructure` implements database or external service access.

A build module has explicit boundaries for source code and dependencies. It is not merely a subdirectory or a Java package.

### Distinguishing Packages, Build Modules, and Java Modules

Three concepts are often confused:

| Concept | Role |
| --- | --- |
| Java package | Groups classes and types by namespace, e.g., `com.example.domain`. |
| Build module | A Maven/Gradle unit with its own configuration, dependencies, and build outputs. |
| Java Platform Module System (JPMS) | A language/runtime-level module system, typically declared using `module-info.java`. |

A Maven or Gradle module does not have to be a JPMS module. You can split a build into multiple modules while still packaging classes in traditional packages on the classpath. Conversely, a single build module can contain many Java packages.

Splitting build modules is a decision about development and build structure. Using JPMS is an additional decision about the module system, readability, exports, and encapsulation at runtime/compile time.

## 2. When a Single Module Is Still a Good Choice

A single module is usually the right choice when:

- The project is still small or consists of a tightly coupled set of features.
- The parts are always changed, built, and released together.
- Dependencies between parts are simple and easy to understand.
- Build time still meets the team's needs.
- A single shared test suite is sufficient to verify behavior.
- There is no need yet to reuse part of the project in another application.

For example, an internal application with a few screens, one service layer, one repository layer, and one database can be well organized using packages:

    src/main/java/
      com/example/controller/
      com/example/service/
      com/example/repository/
      com/example/model/

Splitting into four build modules just so each package gets its own directory can increase configuration without creating meaningful boundaries. The parts still need to change together, depend on one another, and be deployed as a single application.

There is no need to aim for having many modules. The build structure should reflect the actual needs of the project.

## 3. Signs That You Should Consider Splitting Modules

There is no fixed threshold for lines of code, number of classes, or build duration to make the decision. You should look at multiple signs together.

### Parts Have Different Responsibilities and Stable Boundaries

A part may represent a business capability or an architectural layer with a relatively clear API. For example:

- Domain model and business rules;
- Application or use cases;
- HTTP adapter or user interface;
- Database adapter;
- A library shared across multiple applications.

If the parts can be described by a clear dependency contract, they are strong candidates to become modules.

### Multiple Components Need to Share an Internal Library

Suppose two applications both use pricing rules. If the rule code lives inside one application, the other application may have to duplicate the code or depend on an inappropriate structure. Extracting the rules into a separate library allows both to depend on the same artifact.

This is only beneficial when the library has a stable API and is genuinely reused. Do not create a module just to hold a few utility functions that lack a clear boundary.

### Building or Testing the Entire Project Takes Too Long

In a large project, a small change can trigger compilation and testing of many unrelated parts. Modules with accurately modeled dependencies can help the build execute only the necessary tasks.

Splitting modules does not automatically guarantee faster builds. If every module depends on every other module, a small change still propagates across nearly the entire graph. The benefit appears when dependency boundaries allow work to be isolated.

### Parts Have Different Rates of Change or Owners

One team may own the domain library, while another owns integration adapters. If the parts have clear APIs and few cross-cutting changes, separate modules can help with review, testing, and change control.

Differences in ownership are only one signal. If two teams still have to edit the same set of classes for every change, splitting the build may not solve the organizational coupling.

### Need to Release or Deploy a Part Separately

A library may have its own version and release lifecycle separate from the application that uses it. A separate module helps produce an independent artifact, declare dependencies, and publish to a repository.

If the entire system is always deployed together, does not need independent releases, and has no reuse requirements, an internal multi-module build may be sufficient; it is not necessarily required to split into multiple repositories or multiple pipelines.

### Need to Isolate Dependencies or Environments

An adapter may require a JDBC library, cloud client, or specialized SDK. Domain code does not need those libraries. Splitting modules helps keep dependencies in their proper area and reduces the risk of infrastructure libraries leaking into the business logic classpath.

This is a significant benefit when you want to keep the core API small, reduce coupling, and make classes easier to test.

## 4. Practical Benefits of Multiple Modules

### Clearer Dependency Boundaries

When a module declares only the dependencies it needs, the build can express which part is allowed to use which other part. For example:

    web
      |
      v
    application
      |
      v
    domain

    infrastructure
      |
      v
    application / domain API

Dependency direction should be designed according to the architecture. If `domain` does not need to know about the web framework or database driver, `domain` should not depend on the `web` or `infrastructure` modules.

### Artifact Reuse

A library module can be used by multiple applications in the same build or published for other projects to consume. Applications use the same artifact instead of copying source code.

### Scoped Testing and Building

You can run tests for a single module or build a module along with its required dependencies. This is useful when developing a part independently.

### Separating Configuration and Dependencies

The `web` module can declare the HTTP framework; the `infrastructure` module declares the database driver; the `domain` module depends only on the libraries it actually needs. This keeps the classpath lean and clarifies which dependency belongs to which responsibility.

### Release Organization

A library can have its own version, changelog, and artifact. Applications can upgrade the library on an appropriate schedule instead of having to pull the entire repository.

## 5. Costs and Risks of Splitting Modules

Every new module creates a boundary that must be maintained. Common costs include:

- More Maven POM or Gradle build script configuration.
- Managing shared plugin, compiler, and dependency versions.
- Designing public APIs between modules.
- Organizing integration tests across module boundaries.
- Managing artifacts, repositories, and publishing workflows if released separately.
- Investigating dependency errors and more complex build ordering.
- Coordinating changes when APIs between modules change.
- Configuring IDEs, CI, and analysis tools for multiple projects.

If modules are too small, developers have to jump back and forth across many build files without achieving real isolation. If modules are too large, boundaries remain blurry and the benefits of separation are unclear.

A sign of poor design is modules having circular dependencies, accessing each other's internal classes, or frequently requiring simultaneous edits across many modules just to complete a small change.

## 6. Choosing Module Boundaries by Responsibility and Dependencies

Good boundaries usually come from a clearly describable responsibility or capability, rather than a rule about dividing the number of classes evenly.

### Splitting by Architectural Layer

For example:

    shop/
      domain/
      application/
      infrastructure/
      web/

- `domain` contains entities, value objects, and business rules.
- `application` contains use cases and business orchestration.
- `infrastructure` implements persistence, messaging, and external system connections.
- `web` contains controllers, request/response models, and HTTP configuration.

This structure can work well when architectural layers have distinct dependencies and tests. However, if each layer has only a few thin classes and always changes together, splitting into separate modules may not be necessary yet.

### Splitting by Business Capability

For large systems, you can split by business capability:

    commerce/
      catalog/
      ordering/
      payment/
      shipping/

Each capability can contain packages or submodules as needed. This approach helps boundaries reflect business language and rules.

Do not split prematurely into dozens of modules just because an architecture diagram has many boxes. Start with boundaries that have clear APIs and a need for independent building, reuse, or testing.

### Splitting Shared Libraries

An internal library can be split out when:

- It has multiple real consumers.
- Its API is stable and can be versioned.
- It can be tested independently.
- It does not depend on a specific application using it.

Avoid creating a `common` or `utils` module that holds everything you do not know where else to put. An overly broad shared module often becomes a dependency bottleneck for the entire system and is hard to change.

## 7. Designing Dependency Direction and Avoiding Cycles

A multi-module build should form a directed acyclic dependency graph. If A depends on B, B should not depend back on A.

A sensible example:

    web -----> application -----> domain
                  ^
                  |
    infrastructure

Example with a cycle:

    module-a -----> module-b
       ^               |
       |_______________|

Cycles make it impossible to determine build order in the normal way and usually indicate that responsibilities or APIs have not been partitioned properly.

When two modules need to share a data type, you can:

- Move the stable contract into a smaller API module.
- Move the data type to the appropriate domain module.
- Invert the dependency direction through an interface.
- Merge the two modules if they truly cannot change independently.

Do not create an API module just to break a cycle if it merely forwards every internal class. That module needs to represent a meaningful contract.

## 8. When Do You Need an Independent Build Module vs. Just a Package?

Several questions help distinguish them:

| Need | Is a package enough? | Does a build module have clear benefits? |
| --- | --- | --- |
| Only want to group classes by feature | Yes | Usually not needed yet |
| Want to hide packages and organize namespaces | Yes | Possible, but not required |
| Need separate dependencies and a separate classpath | Not enough | Yes |
| Need to build/test one part with its dependencies | Not enough | Yes |
| Need to produce a separate JAR for multiple applications | Not enough | Yes |
| Need independent versioning and publishing | Not enough | Yes |
| Parts always change and release together | Usually enough | Only if there is another reason |

A package is a tool for organizing source code inside a module. A build module creates boundaries for configuration and dependencies. You can use both at the same time.

## 9. Multi-Module Structure with Maven

Maven supports multi-module builds using a parent POM with `pom` packaging and a `modules` section.

For example:

    shop/
      pom.xml
      domain/
        pom.xml
        src/main/java/
      application/
        pom.xml
        src/main/java/
      web/
        pom.xml
        src/main/java/

Root POM:

    <project>
        <modelVersion>4.0.0</modelVersion>
        <groupId>com.example.shop</groupId>
        <artifactId>shop-parent</artifactId>
        <version>1.0.0-SNAPSHOT</version>
        <packaging>pom</packaging>

        <modules>
            <module>domain</module>
            <module>application</module>
            <module>web</module>
        </modules>
    </project>

Each child module has its own POM and can inherit from the parent:

    <parent>
        <groupId>com.example.shop</groupId>
        <artifactId>shop-parent</artifactId>
        <version>1.0.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>application</artifactId>

If `application` depends on `domain`:

    <dependencies>
        <dependency>
            <groupId>com.example.shop</groupId>
            <artifactId>domain</artifactId>
            <version>${project.version}</version>
        </dependency>
    </dependencies>

In the Maven reactor, modules are built in dependency order. When invoking a build at the root, Maven can determine the appropriate order rather than just following directory order.

Some useful commands:

    mvn clean verify
    mvn -pl application -am test
    mvn -pl web -am package

- **-pl** selects one or more projects.
- **-am** also builds the projects that the selected project depends on.
- **clean verify** runs the appropriate lifecycle for the entire reactor.

A parent POM and an aggregator POM can be the same file, but these two roles are different: an aggregator groups modules to build together; a parent provides inherited configuration. A project can use the same POM for both or separate the roles when the structure becomes complex.

## 10. Multi-Module Structure with Gradle

A Gradle multi-project build defines projects in `settings.gradle` or `settings.gradle.kts`.

Example structure:

    shop/
      settings.gradle
      build.gradle
      domain/
        build.gradle
        src/main/java/
      application/
        build.gradle
        src/main/java/
      web/
        build.gradle
        src/main/java/

The `settings.gradle` file:

    rootProject.name = 'shop'
    include 'domain', 'application', 'web'

The root `build.gradle` file can declare shared plugins or configuration:

    plugins {
        id 'base'
    }

    subprojects {
        repositories {
            mavenCentral()
        }
    }

The `application` module declares a dependency on `domain`:

    plugins {
        id 'java-library'
    }

    dependencies {
        implementation project(':domain')
    }

The `web` module can depend on `application`:

    plugins {
        id 'application'
    }

    dependencies {
        implementation project(':application')
    }

Gradle creates the corresponding project dependencies and task graph. When running:

    ./gradlew :application:test

Gradle can build the necessary project dependencies before running the tests for `application`.

Some useful commands:

    ./gradlew projects
    ./gradlew :domain:build
    ./gradlew :web:build
    ./gradlew build

Full task paths help specify an exact project. On Windows, you can use `gradlew.bat`.

## 11. Using java-library or application for a Module?

In Gradle, the **java-library** plugin is suited for modules that produce a Java library. This plugin provides `api` and `implementation` configurations to express whether a dependency is exposed to consumers or used only internally.

The **application** plugin is suited for an application module that has an entry point and can be run with the `run` task. It applies the capabilities of the Java plugin and adds application configuration.

For example:

    plugins {
        id 'java-library'
    }

    dependencies {
        api 'com.example:public-api:1.0'
        implementation 'com.example:internal-helper:2.0'
    }

An **api** dependency can be placed on the consumer's compile classpath through the public API; **implementation** is kept more internal and does not propagate onto the consumer's compile classpath in the same way. Choosing the right configuration helps reduce exposed dependencies and avoid unnecessary recompilation in consumers.

With Maven, dependency scopes and POM structure determine how dependencies are propagated transitively. You need to identify which libraries are part of the public API and which are merely implementation details.

## 12. Splitting Modules to Speed Up Builds: Necessary Conditions

Multiple modules can support incremental builds and parallel execution, but splitting smaller does not always make builds faster.

Benefits can appear when:

- Changes in one module do not alter an API used by many other modules.
- The dependency graph is accurate, without unnecessary dependencies.
- Modules have well-declared inputs and outputs.
- Independent tasks can run in parallel.
- Heavy tests are isolated to appropriate scopes.
- The build cache can reuse results from unchanged modules.

Conversely, if a `common` module changes constantly and every module depends on it, each change can cause most of the build to re-run. If modules cross-depend on each other, parallelism decreases and the graph becomes harder to understand.

Measure build times before and after splitting. Compare scenarios:

- Full clean build.
- Incremental build after a small change.
- Running tests only for the module under development.
- CI build on a clean machine.
- Build with cache vs. without cache.

These metrics show whether splitting modules actually addresses the bottleneck.

## 13. Does Splitting Modules Enable Independent Deployment?

A separate build module does not automatically mean an independently deployable service.

For example, `domain`, `application`, `web`, and `infrastructure` can be packaged into the same web application. They are separate build modules but are released as a single artifact or container.

Conversely, if a component is deployed as a separate service, it may need:

- Its own artifact and version.
- A clear communication API.
- Its own runtime configuration.
- Its own testing and release pipeline.
- Compatibility management between consumer and provider.

Splitting build modules can be a supporting step, but it does not by itself create service boundaries. A modular monolith application can have multiple modules while still deploying as a single process. This is a sensible choice when you want to keep source code boundaries clear without needing to distribute the system yet.

## 14. Managing Module Versions and Releases

In a multi-module build, there are two common models:

### Shared Version

Internal modules share a single version. For example:

    domain:1.4.0
    application:1.4.0
    web:1.4.0

This model is simple when modules are typically changed and released together.

### Independent Versions

Libraries can have their own versions:

    domain-model:2.3.0
    payment-client:1.8.2
    web-app:5.1.0

This model fits when modules have different consumers and release lifecycles. However, it requires stricter compatibility management, dependency constraints, changelogs, and publishing processes.

Do not choose independent versioning just because the tool allows it. If all modules are always released together, a shared version is usually easier to operate.

## 15. Module-Level Testing and Integration Testing

Each module should have tests that verify its responsibilities. For example:

- `domain` tests business rules without needing a real database.
- `application` tests use case flows with substituted or mocked dependencies.
- `infrastructure` tests database or message broker access.
- `web` tests controllers, routing, and serialization.

Module tests do not replace integration tests. When modules are wired together, you still need to verify:

- APIs between modules are compatible.
- Runtime dependencies are complete.
- Application configuration works.
- Resources and service providers are packaged properly.
- Communication with the database or external systems works.

A good multi-module structure typically has both narrow-scoped tests and application-level integration verification tests.

## 16. When Not to Split Modules

Keeping a single module can be a better choice in the following situations:

- The project is still small, and the package structure is already clear enough.
- Parts change together and have no stable API between them.
- Dependencies between parts are still fluctuating, and boundaries are not yet clear.
- The build is not yet a bottleneck; splitting modules does not solve a measurable problem.
- There is no need for reuse, independent release, or independent testing.
- The team does not yet have the capacity to maintain extra configuration and processes.

Do not split modules just because:

- You want every package to have its own `build.gradle` or `pom.xml`.
- You want the architecture diagram to have more blocks.
- You want to avoid a few lines of dependencies.
- You want to divide source code into equal-sized directories.
- You assume more modules are always faster.

If boundaries are not yet clear, organize packages, interfaces, and dependencies within one module first. Once responsibilities and dependency directions stabilize, splitting the build will be easier.

## 17. Signs That Module Boundaries Are Wrong

After splitting, observe whether the structure is actually helping. Warning signs include:

- Circular dependencies between modules.
- A module containing only one or two classes with no meaningful API.
- Multiple modules having to be edited simultaneously for almost every change.
- A `common` module containing too many unrelated responsibilities.
- Consumers having to access internal implementation classes of another module.
- A module unnecessarily depending on frameworks from another layer.
- Build configuration being copied and drifting out of sync across modules.
- The overall build still having to re-run nearly every task after each change.

When encountering these signs, review the boundaries and dependency graph. You may need to merge modules, extract an API, move responsibilities, or remove unnecessary dependencies. Not every module has to exist forever.

## 18. Process for Transitioning from One Module to Multiple Modules

You do not need to split the entire project at once. You can transition step by step:

1. **Measure the current state:** record build times, test scope, dependencies, and pain points.
2. **Identify one valuable boundary:** pick a shared library or a part with clear responsibilities and few reverse dependencies.
3. **Define the API:** decide which classes, interfaces, and data types are allowed to be public.
4. **Move source code and resources:** keep packages sensible, update paths and source sets.
5. **Declare dependencies:** have the consumer module depend on the provider module in one direction.
6. **Update the build:** add the module to the Maven reactor or Gradle settings.
7. **Run isolated tests and the full build:** verify that both the module and the integrated application work.
8. **Remove duplicate configuration:** move shared versions/plugins to a centralized place where appropriate.
9. **Re-measure:** compare clean builds, incremental builds, and test scopes.
10. **Iterate if there is clear benefit:** only split further when a new boundary solves a real need.

### Example: Extracting the Domain Library

Initially:

    src/main/java/com/example/domain/
    src/main/java/com/example/web/
    src/main/java/com/example/persistence/

After splitting:

    shop/
      domain/
        src/main/java/com/example/domain/
      app/
        src/main/java/com/example/web/
        src/main/java/com/example/persistence/

The `app` module declares a dependency on `domain`. The `domain` module does not depend back on `app`. Domain tests move with the domain source code and run in that module's test task.

When moving code, look for classes in `domain` that import web or persistence frameworks. If any exist, that may indicate the responsibility boundary is not right yet; decide to extract an interface or change the dependency direction before splitting.

## 19. Organizing Shared Configuration

As the number of modules grows, duplicating plugin, compiler, test framework, and repository configuration can cause version drift.

With Maven, a parent POM can manage:

- `dependencyManagement`.
- `pluginManagement`.
- Shared properties.
- Compiler and encoding configuration.
- Quality check rules.

With Gradle, a root build or convention plugins can manage:

- Plugin versions.
- Java toolchain.
- Compiler options.
- Test framework.
- Repository policies.
- Configuration conventions for each module type.

Do not put all configuration for every module into one oversized root block. Convention plugins or parent POMs can help divide configuration by project type, such as library, service, or application.

## 20. Multi-Module Projects vs. Multi-Module Repositories

A multi-module build can reside in a single source repository (monorepo). Modules are built with one configuration and can use internal project dependencies.

A module can also be split into its own repository if it needs an independent development lifecycle, access permissions, or release cadence. However, multiple repositories add work for managing versions, CI, API changes, and dependency synchronization.

These two decisions are independent:

| Decision | Question |
| --- | --- |
| Splitting build modules | Do the parts need separate dependencies, builds, and tests? |
| Splitting Git repositories | Do the parts need independent access permissions, release cadences, and change workflows? |

You can start with a multi-module monorepo. This is often a simple way to establish build boundaries while keeping cross-module API changes within a single pull request.

## 21. Decision Example for a Specific Project

Suppose a team is developing a sales system consisting of a web API, order rules, and database access. Currently, all source code resides in one module.

The issues:

- Domain tests have to pull in many web and database dependencies.
- Two other applications also need to use the pricing rules.
- Domain code is frequently edited alongside controller code.
- The build is still fast, and the entire system is always released together.

The team can extract `domain` into a library module if the pricing rules API is already stable and there is a second consumer. Splitting can reduce unnecessary dependencies and allow domain tests to run independently.

However, it may not be necessary to split `web` and `infrastructure` into two modules right away. If they are always deployed together, change together, and have no need for independent testing/building, they can stay in the application module until a clearer need arises.

A sensible decision might be:

    shop/
      domain/
      application/

Where `application` still contains `web` and `infrastructure`. After measuring effectiveness and stabilizing the API, the team can consider splitting further.

## 22. Quick Decision Table

| Question | If Yes | Consideration |
| --- | --- | --- |
| Is a part shared by multiple applications? | There are independent consumers. | Extract into a library module. |
| Does the part have a stable API and responsibility? | There is a clear boundary. | A separate module may fit. |
| Need to build/test that part independently? | There is a frequent need. | Split into a build module. |
| Need separate versioning/publishing? | There is a separate artifact lifecycle. | Split into a module with its own artifact. |
| Do dependencies between two parts have a clear direction? | Can form a DAG. | There is a basis for splitting. |
| Do two parts always change and release together? | Little benefit from independence. | Can keep them together. |
| Are there circular dependencies or cross-internal access? | Boundaries are not yet stable. | Redesign before splitting. |
| Is the build slow while everything depends on everything? | Mere splitting may not help. | Measure and fix the dependency graph first. |

## 23. Practical Principles

- Start from responsibilities and dependencies, not from directory count.
- Split modules when there are measurable benefits for builds, tests, reuse, dependencies, or releases.
- Keep dependency direction clear and avoid cycles.
- Expose a minimal API; keep implementation details inside the module.
- Do not turn a `common` module into a dumping ground for uncategorized classes.
- Manage shared plugin and dependency versions centrally.
- Maintain both module-level tests and application-level integration tests.
- Measure build times before and after splitting.
- Distinguish build modules from Java packages, JPMS modules, and deployment services.
- Do not split Git repositories unless access control or release lifecycle demands it.

Splitting a project into multiple build modules is a way to create boundaries that the build tool can enforce: which dependencies are allowed, which tasks need to run, which tests belong to which part, and which artifacts are produced. The decision is valuable when those boundaries reflect stable responsibilities and solve a real need. Without clear benefits, a single module with well-organized packages remains a simple and effective structure.
