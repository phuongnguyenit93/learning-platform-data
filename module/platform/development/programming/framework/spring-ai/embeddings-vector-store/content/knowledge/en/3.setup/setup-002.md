# Manage Dependencies with the Spring AI BOM in Maven or Gradle

A Spring AI application typically requires multiple coordinating libraries: a starter for the embedding model, a starter for the vector store, Spring Boot integration libraries, and a database driver. Spring AI modules must be chosen in compatible versions. Declaring individual versions for each module makes a project prone to version mismatches, missing classes, auto-configuration errors, or runtime dependency conflicts.

**The Spring AI BOM (Bill of Materials)** helps centrally manage Spring AI module versions. A project declares the BOM once in Maven or Gradle, then adds the required starters without repeating versions on each dependency. This approach is especially useful when an application combines `EmbeddingModel` with `VectorStore`, such as storing embeddings in PostgreSQL via PGvector.

This guide covers how to import the BOM, declare starters, choose compatible versions, inspect the dependency tree, and resolve conflicts in both Maven and Gradle. The version `1.0.0` in the configuration snippets is purely for syntax illustration; when applying it, choose a Spring AI release compatible with your project's Spring Boot and Java versions.

## 1. Why Dependency Version Management Is Necessary

Suppose an application needs the following capabilities:

- Generate embeddings from text via EmbeddingModel.
- Store vectors, content, and metadata using VectorStore.
- Connect to PostgreSQL and use PGvector for similarity search.
- Use Spring Boot auto-configuration to create and wire the required beans.

Each capability may be provided by a separate starter or module. If you declare each library with an independent version, the project can accidentally combine modules released at different times.

For example, the model module gets upgraded while the vector store module stays on an older version. At compile time, the project may fail because APIs are no longer compatible. In some cases, the application still compiles, but errors appear at startup because classes or methods expected by auto-configuration are missing from the classpath.

A BOM solves version management at the library-group level. It publishes recommended versions for a set of related dependencies. When a project imports the BOM, the build system can apply those versions to the corresponding dependencies.

A BOM helps:

- Keep Spring AI modules on a compatible release train.
- Avoid repeating versions across multiple dependencies.
- Reduce errors caused by upgrading a single module in isolation.
- Centralize Spring AI upgrades to a single configuration point.
- Make dependency declarations shorter and easier to review.

A BOM does not add libraries to the application by itself. It only provides version rules. The project must still declare the starters or modules that the source code actually uses.

## 2. How Does a BOM Work?

A BOM is a POM with `pom` packaging that contains dependency management metadata. When a BOM is imported, Maven or Gradle can use the version constraints published by the BOM.

You can picture it like this:

~~~text
              Spring AI BOM
                   |
          Shared version management
                   |
       +-----------+-----------+
       |           |           |
       v           v           v
  Model starter  VectorStore  Other Spring
                 starter      AI modules
       |           |
       v           v
  EmbeddingModel  PGvector
       |           |
       +-----+-----+
             |
             v
       Spring Boot application
~~~

In an application using Spring AI, the BOM typically manages dependencies in the `org.springframework.ai` group. Libraries outside this group—such as the PostgreSQL JDBC driver, logging, or a third-party vendor library—may be managed by the Spring Boot BOM or that library's own BOM.

This leads to an important principle: the Spring AI BOM and the Spring Boot BOM have different management scopes. A Spring Boot project may need both.

### 2.1. Distinguishing a BOM from a Starter

| Component | Role |
|---|---|
| Spring AI BOM | Manages versions of Spring AI modules |
| Model starter | Brings an embedding/chat model integration onto the classpath and enables its auto-configuration |
| Vector store starter | Brings a vector database integration onto the classpath and configures VectorStore |
| JDBC driver | Provides connectivity to the database management system |
| Spring Boot BOM | Manages versions of libraries in the Spring Boot ecosystem |

For example, importing the Spring AI BOM does not mean the application already has `EmbeddingModel` or `VectorStore`. The application still has to declare the appropriate model starter and vector store starter.

### 2.2. A BOM Does Not Manage Every Dependency in the Project

The Spring AI BOM primarily manages artifacts published by Spring AI. It does not replace Spring Boot's entire dependency management mechanism, nor does it automatically manage build plugins.

You should distinguish between:

- Dependencies: libraries placed on the classpath when compiling or running the application.
- Maven or Gradle plugins: components that extend the build process.
- BOMs: manage dependency versions through dependency management or dependency constraints.

Therefore, versions for the Maven Compiler Plugin, Spring Boot Gradle Plugin, or code-quality plugins must be managed through the corresponding plugin mechanism.

## 3. Choose the Right Spring AI Version

Before importing the BOM, determine the Spring Boot, Java, and Spring AI versions you plan to use. Spring AI release trains are built to be compatible with a specific range of platform versions. Picking the latest Spring AI version without checking platform requirements can cause build or runtime failures.

Follow this order:

1. Identify the Java version the project uses.
2. Identify the Spring Boot version from the parent POM or Gradle plugin configuration.
3. Consult Spring AI release documentation to choose a release compatible with that Spring Boot version.
4. Check the requirements of the model provider and vector store the application intends to integrate.
5. Choose a single unified Spring AI version across all Spring AI modules.
6. Run the build and inspect the dependency tree after importing the BOM.

Do not mix Spring AI modules from different release trains. For example, do not pin one version for the model starter and manually set a different version for the PGvector starter when the BOM already manages both.

If the project uses an internal parent POM, place the BOM version in shared configuration so child modules can inherit it. For multi-module Gradle projects, you can declare a version catalog or convention plugin to centralize version management.

## 4. Import the Spring AI BOM in Maven

### 4.1. Declare the BOM in dependencyManagement

In Maven, the BOM is imported inside the `dependencyManagement` section. The dependency representing the BOM must have:

- groupId set to `org.springframework.ai`.
- artifactId set to `spring-ai-bom`.
- type set to `pom`.
- scope set to `import`.
- version set to the selected Spring AI version.

Minimal POM example:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">

    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>embedding-search</artifactId>
    <version>1.0.0</version>

    <properties>
        <java.version>17</java.version>
        <spring-ai.version>1.0.0</spring-ai.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.springframework.ai</groupId>
                <artifactId>spring-ai-bom</artifactId>
                <version>${spring-ai.version}</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <!-- Declare the required starters here -->
    </dependencies>
</project>
~~~

The snippet above illustrates the BOM import structure. In a real project, use a single version value for the BOM—for example, placing it in a property and referencing it in `version`. If a `spring-ai.version` property already exists in a parent POM, reuse that property so upgrades only require changing one place.

The `dependencyManagement` section does not place dependencies on the classpath. It only supplies default versions when the corresponding dependencies are declared in the `dependencies` section.

### 4.2. Declare the Model Starter and PGvector Starter

After importing the BOM, you can declare the Spring AI starters used by the application without specifying individual versions:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-vector-store-pgvector</artifactId>
    </dependency>

    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
~~~

In this example:

- The model starter provides the model integration so the application can use the corresponding EmbeddingModel.
- The PGvector starter provides VectorStore integration with PostgreSQL/PGvector.
- The PostgreSQL JDBC driver allows the application to connect to PostgreSQL. The driver version is typically managed by Spring Boot dependency management if the project uses the Spring Boot BOM.

Artifact names can change between release generations. Use the exact starter names from the documentation of the selected Spring AI release, and avoid mixing old-generation starter names with a new-generation BOM configuration.

### 4.3. Combine the Spring Boot BOM and Spring AI BOM

In many projects, the Spring Boot parent POM already provides dependency management for libraries in the Spring Boot ecosystem. The Spring AI BOM adds management for Spring AI modules.

Example using the Spring Boot parent:

~~~xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.x.y</version>
    <relativePath/>
</parent>
~~~

Then import the Spring AI BOM in the project's `dependencyManagement`. The value `3.x.y` merely indicates where to fill in the actual Spring Boot version; you must pick a version compatible with the Spring AI release in use.

If the project does not inherit from `spring-boot-starter-parent` and instead imports `spring-boot-dependencies` directly, you can keep the Spring Boot BOM and add the Spring AI BOM inside the same `dependencyManagement`. Review the ordering and any intentional overrides if multiple BOMs manage the same artifact.

Do not remove the Spring Boot BOM simply because you imported the Spring AI BOM. The two BOMs cover different dependency scopes.

### 4.4. Use a Property for Centralized Upgrades

You can define the Spring AI version in `properties`:

~~~xml
<properties>
    <spring-ai.version>1.0.0</spring-ai.version>
</properties>
~~~

Then reference the property in the BOM dependency:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-bom</artifactId>
    <version>${spring-ai.version}</version>
    <type>pom</type>
    <scope>import</scope>
</dependency>
~~~

When upgrading, you only need to adjust `spring-ai.version` after verifying the new release is compatible. There is no need to edit individual starters as long as they remain managed by the BOM.

## 5. Import the Spring AI BOM in Gradle

Gradle supports Maven BOMs through its `platform` mechanism. This is a direct declaration method and does not require installing an extra dependency management plugin.

### 5.1. Gradle Groovy DSL

In `build.gradle`:

~~~groovy
ext {
    springAiVersion = '1.0.0'
}

dependencies {
    implementation platform("org.springframework.ai:spring-ai-bom:$springAiVersion")

    implementation 'org.springframework.ai:spring-ai-starter-model-openai'
    implementation 'org.springframework.ai:spring-ai-starter-vector-store-pgvector'

    runtimeOnly 'org.postgresql:postgresql'
}
~~~

The `platform` line brings the dependency constraints from the Spring AI BOM into Gradle's dependency configuration. The Spring AI starters then do not need individual version declarations.

If the application uses multiple Gradle modules, you can place `springAiVersion` in the root `build.gradle` or inside a convention plugin so every module uses the same value.

### 5.2. Gradle Kotlin DSL

With `build.gradle.kts`, the equivalent declaration is:

~~~kotlin
val springAiVersion = "1.0.0"

dependencies {
    implementation(
        platform("org.springframework.ai:spring-ai-bom:$springAiVersion")
    )

    implementation("org.springframework.ai:spring-ai-starter-model-openai")
    implementation("org.springframework.ai:spring-ai-starter-vector-store-pgvector")

    runtimeOnly("org.postgresql:postgresql")
}
~~~

The main difference is the Kotlin DSL syntax. The version management principle does not change: import the BOM with `platform` and then declare the starters the application needs.

### 5.3. Using the Dependency Management Plugin

Some Gradle projects use the `io.spring.dependency-management` plugin to manage BOMs in a way closer to Maven. When this plugin is applied, you can import the BOM as follows:

~~~groovy
dependencyManagement {
    imports {
        mavenBom "org.springframework.ai:spring-ai-bom:1.0.0"
    }
}
~~~

Then declare the dependencies inside `dependencies` without specifying versions.

This is an alternative configuration style. In new projects, Gradle's native `platform` is usually the simpler choice because Gradle supports BOMs directly. If an existing project has already standardized on the dependency management plugin, you can continue following that convention to avoid running two parallel version management mechanisms.

Do not import the same BOM with both `platform` and the plugin without a clear reason. Duplicate configuration makes version resolution harder to read and diagnose.

## 6. How Does the BOM Fit into the Spring AI Build Flow?

When the application is built, Maven or Gradle reads the dependency configuration, applies version rules from the BOM, resolves transitive dependencies, and constructs the corresponding classpath.

For an application that generates embeddings and stores vectors, the overall flow looks like this:

~~~text
                 build.gradle / pom.xml
                           |
                           v
                    Import Spring AI BOM
                           |
                           v
                 Resolve dependency versions
                           |
             +-------------+-------------+
             |                           |
             v                           v
      Model starter              Vector store starter
             |                           |
             v                           v
       EmbeddingModel                 VectorStore
             |                           |
             +-------------+-------------+
                           |
                           v
                  Spring Boot application
                           |
                           v
                 Build classpath and run
~~~

The BOM ensures Spring AI modules are selected from a unified version set. Starters are responsible for putting the needed integrations on the classpath and activating auto-configuration according to Spring Boot conditions.

For example, when a suitable model starter is present and provider credentials are configured, Spring AI can create an `EmbeddingModel` bean. When the PGvector starter is present along with proper database connection settings, the application can use `VectorStore` to add and query documents.

The BOM does not configure API keys, endpoints, database URLs, the PGvector extension, vector dimensions, or search metrics. These runtime settings must still be provided separately.

## 7. Verify Dependencies After Importing the BOM

After declaring the BOM and starters, verify the versions the build tool actually selects. This helps catch dependencies overridden by a parent POM, another platform, or direct version declarations.

### 7.1. Checking with Maven

To view the dependency tree:

~~~bash
mvn dependency:tree
~~~

You can filter results to the Spring AI group:

~~~bash
mvn dependency:tree -Dincludes=org.springframework.ai
~~~

To view managed dependencies and effective versions, you can generate the effective POM:

~~~bash
mvn help:effective-pom
~~~

When inspecting, check that:

- Spring AI artifacts belong to the expected release train.
- Old and new starters do not unexpectedly appear together.
- There are no unnecessary version overrides.
- Provider and database dependencies resolve properly.
- There are no dependency convergence warnings or errors.

If a dependency has an unexpected version, inspect the dependency path and check the parent POM, Maven profiles, or `dependencyManagement` in parent modules.

### 7.2. Checking with Gradle

To view the dependency tree for the runtime configuration:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

On Windows, you can run:

~~~powershell
.\gradlew.bat dependencies --configuration runtimeClasspath
~~~

To inspect a specific dependency, use `dependencyInsight`:

~~~bash
./gradlew dependencyInsight \
  --dependency spring-ai \
  --configuration runtimeClasspath
~~~

The `dependencyInsight` command shows why a version was selected, which constraints influenced it, and which dependency brought the library onto the classpath.

When multiple BOMs or constraints exist, Gradle may choose a version according to conflict resolution rules. Therefore, do not look only at `build.gradle` and assume the runtime version is right; inspect the actual resolution result.

### 7.3. Build and Start the Application

Once the dependency tree looks right, run the build:

~~~bash
mvn clean verify
~~~

Or:

~~~bash
./gradlew clean build
~~~

Then start the application and verify whether the required beans are created. A correct dependency tree does not guarantee correct runtime configuration, because API keys, model access permissions, the database, the PGvector extension, and vector store settings could still be missing.

## 8. Managing the BOM in Multi-Module Projects

A project may be split into modules such as API, ingestion, retrieval, and persistence. If each module declares the Spring AI BOM with different versions, upgrades become difficult to control.

Version management should be centralized at the project level.

### 8.1. Maven Multi-Module

You can import the BOM in the parent POM so child modules inherit `dependencyManagement`:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>embedding-platform</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>ingestion</module>
        <module>retrieval</module>
        <module>api</module>
    </modules>

    <properties>
        <spring-ai.version>1.0.0</spring-ai.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.springframework.ai</groupId>
                <artifactId>spring-ai-bom</artifactId>
                <version>${spring-ai.version}</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
~~~

Child modules only need to declare the dependencies they use. For example, `ingestion` might need the model starter to generate embeddings; `retrieval` might need both the model starter and the vector store starter. The Spring AI version remains managed from the parent.

Note that `dependencyManagement` is inherited through the parent POM relationship. Simply declaring the BOM in an aggregator POM that is not the parent of the child modules does not automatically ensure the child modules inherit that configuration.

### 8.2. Gradle Multi-Project

With Gradle, you can centralize the version in the root build script or a version catalog. Example using a root variable:

~~~groovy
ext {
    springAiVersion = '1.0.0'
}

subprojects {
    dependencies {
        implementation platform(
            "org.springframework.ai:spring-ai-bom:$rootProject.springAiVersion"
        )
    }
}
~~~

The snippet above illustrates sharing the BOM across subprojects that have the Java plugin and the `implementation` configuration applied. If there are modules that are not Java applications or do not need Spring AI, apply `platform` only to the modules that need it instead of pushing dependency constraints onto every project.

For larger projects, a version catalog or convention plugin helps define rules more cleanly. Regardless of the approach, the goal remains a single, unified, and easy-to-inspect source of version management.

## 9. Troubleshooting Common Conflicts and Errors

### 9.1. Forgetting to Import the BOM While Omitting Starter Versions

If you declare a Spring AI starter without a direct version and without a managing BOM, Maven typically reports a missing version. Gradle may fail to resolve the dependency if no constraint or other version is provided.

How to resolve:

- Confirm the BOM is imported in the right place.
- Check the BOM's `groupId` and `artifactId`.
- Check whether the BOM is inherited in the module being built.
- Check whether the BOM version exists in the repository in use.

### 9.2. Specifying Individual Versions on Starters

If the BOM already manages versions but a starter still specifies a direct version, the direct declaration may override the BOM selection or produce unpredictable configuration.

Remove individual versions unless there is a special requirement. If an override is needed for a patch, verify whether the overridden module is compatible with the remaining modules and document the reason in the project.

### 9.3. Mixing Release Trains

Using a model starter from one release train and a vector store starter from a different release train can cause API or auto-configuration compatibility errors.

The fix is to let a single Spring AI BOM manage all Spring AI modules. If the dependency tree shows multiple Spring AI versions, trace the dependency path or override declaration that introduced the mismatch.

### 9.4. Confusing the Spring AI BOM with the Spring Boot BOM

The Spring AI BOM does not replace the Spring Boot BOM. If the project uses Spring Boot, you still need the corresponding Spring Boot dependency management mechanism.

Check the Spring AI compatibility matrix or release notes to choose the right version pair. Do not upgrade Spring Boot or Spring AI alone without checking the requirements of the other release.

### 9.5. Gradle Selects an Unexpected Version

Gradle can receive constraints from multiple platforms or dependencies. When conflicts occur, the final resolved version may differ from a value visible in a build file.

Use `dependencyInsight` to see why a version was chosen. Avoid jumping immediately to `enforcedPlatform` to force all dependencies, because doing so can force transitive dependencies and mask conflicts that should be resolved properly.

### 9.6. Dependencies Resolve, but the Application Fails to Create Beans

The BOM only resolves versions. It does not guarantee that all auto-configuration conditions are met.

If `EmbeddingModel` or `VectorStore` is missing, check:

- Whether the corresponding starter is declared.
- Whether the dependency is on the runtime classpath.
- Whether the provider has a valid API key and endpoint.
- Whether the database configuration is correct.
- Whether PostgreSQL has the PGvector extension installed and the account has required privileges.
- Whether the dimension count and metric configuration match the embedding model.
- Whether any auto-configuration exclusion or custom bean is interfering.

### 9.7. Artifact Names Differ Across Documentation Versions

Spring AI has changed starter naming conventions across release generations. When upgrading from an older version, do not copy artifact names from guides for another release without verifying them.

Cross-check dependency names against the documentation for the exact Spring AI version you are using. After changing artifacts, inspect the dependency tree to make sure old modules are not pulled in unintentionally.

## 10. Spring AI BOM Upgrade Workflow

When upgrading Spring AI, you can follow this workflow:

1. Identify the current Spring Boot and Java versions.
2. Read the release notes and compatibility requirements of the target Spring AI version.
3. Update the Spring AI BOM version at the single centralized management point.
4. Check for artifact name or API changes if the new release introduces adjustments.
5. Run `dependency:tree` or `dependencyInsight` to verify all Spring AI modules resolve cleanly.
6. Run the build and integration tests covering `EmbeddingModel`, `VectorStore`, and PGvector.
7. Re-verify runtime configuration, especially the model provider, PostgreSQL connection, vector dimensions, and search metrics.
8. Evaluate retrieval quality if you changed the model or embedding generation approach.

If you only upgrade library integration versions without changing the embedding model, existing vectors may remain usable depending on release changes. If you change the embedding model or settings that alter the vector space, plan to regenerate embeddings and rebuild indexes to avoid comparing incompatible vectors.

For systems with large datasets, estimate re-embedding time and cost before rolling out the upgrade. You may need to build a new index, test in parallel, and then switch query traffic to the new index after verifying results.

## 11. Configuration Checklist

Before finalizing dependency configuration for a Spring AI application, check:

- [ ] Java and Spring Boot versions have been identified.
- [ ] A compatible Spring AI release has been selected.
- [ ] The `spring-ai-bom` artifact is imported correctly.
- [ ] The BOM is declared in Maven `dependencyManagement` or Gradle `platform`.
- [ ] Spring AI starters do not specify individual versions when managed by the BOM.
- [ ] The model starter matching the embedding provider has been added.
- [ ] The appropriate vector store starter, such as PGvector, has been added.
- [ ] The database driver and required connection configuration are in place.
- [ ] The dependency tree contains no unexpected Spring AI versions.
- [ ] The application builds and starts with real runtime configuration.
- [ ] `EmbeddingModel` and `VectorStore` beans are created as designed.
- [ ] When upgrading models or embedding dimensions, compatibility with existing vector data has been evaluated.

## 12. Key Takeaways

- The Spring AI BOM centrally manages Spring AI module versions to reduce the risk of version mismatches.
- A BOM supplies dependency constraints; it does not add starters or configure runtime beans by itself.
- Maven imports the BOM via `dependencyManagement` with `type` `pom` and `scope` `import`.
- Gradle can use `platform` to apply the Spring AI BOM; the dependency management plugin is an alternative for projects already using it.
- The Spring AI BOM complements the Spring Boot BOM. Choose compatible version pairs.
- Model starters provide `EmbeddingModel` integration; vector store starters provide vector storage and retrieval integration such as PGvector.
- Inspect `dependency:tree` or `dependencyInsight` after configuration to see the actually resolved versions.
- When changing the embedding model or dimension settings, evaluate re-generating embeddings and re-indexing data.
