# Managing Versions with Spring AI BOM in Maven or Gradle

When building a Retrieval-Augmented Generation application with Spring AI, an application typically uses multiple libraries from the same ecosystem: model providers, embeddings, vector stores, document readers, and Spring Boot components. If each dependency declares its own version, the project can easily end up with Spring AI modules from mismatched releases, or a dependency pulling in an incompatible library version.

Spring AI provides a **Bill of Materials (BOM)** to manage versions of artifacts belonging to the same release train. You declare the BOM once, then add Spring AI dependencies without repeating the version on every line. Both Maven and Gradle support this management approach.

This lesson belongs to the **Environment Setup** chapter of the **SPRING_AI_RAG** module. The module teaches how to build Retrieval-Augmented Generation applications with Spring AI, covering document loading and splitting, embeddings, vector stores, retrieval, context augmentation, answer quality evaluation, source citation, data protection, pipeline observability, and cost optimization.

After this lesson, learners can:

- Explain how a BOM manages dependency versions and why Spring AI should be managed along a single release train.
- Configure the Spring AI BOM in Maven and Gradle.
- Distinguish the role of the Spring AI BOM from the Spring Boot parent or Spring Boot BOM.
- Inspect the actual versions resolved by Maven or Gradle and resolve common conflicts.
- Perform controlled Spring AI upgrades in single-module or multi-module projects.

## 1. Why Is Centralized Version Management Needed?

A RAG application may use multiple Spring AI components. For example, the application uses an OpenAI model to generate answers, an embedding model to represent content, and PostgreSQL with pgvector to store vectors. These components must be compatible with each other and with the Spring Boot platform the project uses.

If you declare separate versions for each dependency, the configuration might look like this:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
        <version>1.0.0</version>
    </dependency>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-vector-store-pgvector</artifactId>
        <version>1.0.1</version>
    </dependency>
</dependencies>
```

The example above intentionally illustrates a situation where two starters use two different versions. When artifacts are released and tested along a single release train, mixing versions can lead to compilation errors, runtime errors, or inconsistent behavior. Even when dependencies currently share the same version, repeating the version in multiple places increases maintenance effort.

A BOM solves this by centralizing version rules in one place. The project picks an appropriate Spring AI BOM version, then lets Maven or Gradle apply the BOM-managed versions to the corresponding dependencies.

## 2. What Is a BOM?

BOM stands for **Bill of Materials**. In Maven, a BOM is typically an artifact with `pom` packaging containing declarations inside `dependencyManagement`. It specifies the recommended versions for a set of related dependencies.

The Spring AI BOM has the Maven coordinates:

```text
groupId:    org.springframework.ai
artifactId: spring-ai-bom
version:    the Spring AI release train version chosen by the project
```

When importing the BOM, the application can declare Spring AI dependencies without specifying a version on each dependency. The build tool looks up the managed version from the BOM.

Conceptual example:

```text
Spring AI BOM:  <a release version>
    ├── Spring AI model starter
    ├── Spring AI embedding integration
    ├── Spring AI vector store integration
    └── Related Spring AI artifacts
```

A BOM has several important characteristics:

- A BOM manages versions; importing the BOM itself **does not automatically add all dependencies** to the application.
- The application must still declare the starters or libraries that the source code actually uses.
- Dependencies without a version receive the BOM-managed version if the artifact is listed in the BOM.
- A dependency that declares its own version can override the managed selection. Therefore, you should not arbitrarily add versions to individual Spring AI dependencies.
- A BOM does not replace selecting Java, Spring Boot, Maven plugin, or Gradle versions. Those components have their own management rules.

## 3. Choosing Compatible Versions Before Configuring

Before adding the BOM, you need to determine the Spring AI release that matches your project's Spring Boot and Java versions. Do not pick a Spring AI version simply because it is the latest number appearing in an online example.

Follow these steps in order:

1. Identify the Java version supported by your build and runtime environments.
2. Identify the current Spring Boot version or the version the project plans to use.
3. Consult the Spring AI release documentation and compatibility matrix for the corresponding release train.
4. Choose an appropriate stable Spring AI version, then use that exact version for the BOM.
5. Only add milestone or snapshot repositories if you are intentionally using a pre-release build and the documentation for that release requires it.

In the examples that follow, `SPRING_AI_VERSION` or `springAiVersion` are placeholders for the chosen version. Strings like `1.x.y` in the examples are only placeholders; fill in an actual release version number compatible with your project rather than copying these placeholders literally into your build file.

Spring Boot and the Spring AI BOM have related but distinct management scopes:

| Component | Role |
|---|---|
| Spring Boot parent or Spring Boot BOM | Manages dependencies and build configuration within the Spring Boot ecosystem, including foundational libraries matching the Boot release |
| Spring AI BOM | Manages versions of Spring AI artifacts belonging to the selected release train |
| Maven or Gradle plugin | Provides build, packaging, testing tasks, and build tool capabilities |
| Java toolchain or compiler configuration | Specifies the JDK and language level used for compilation |

When a project uses the Spring Boot parent, you can continue using that parent and additionally import the Spring AI BOM. Do not replace the Spring Boot version with the Spring AI version; the two values belong to two different release schemes.

## 4. Configuring the Spring AI BOM in Maven

In Maven, import the BOM inside `dependencyManagement`, with `type` set to `pom` and `scope` set to `import`. Then declare Spring AI dependencies in `dependencies` without specifying a version if the BOM manages them.

### 4.1. Projects Using the Spring Boot Parent

This is the common approach in a Spring Boot application. The Spring Boot parent continues managing Spring Boot's configuration and dependencies; the Spring AI BOM manages Spring AI artifacts.

```xml
<project>
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.x.y</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>rag-demo</artifactId>
    <version>0.0.1-SNAPSHOT</version>

    <properties>
        <java.version>17</java.version>
        <spring-ai.version>1.x.y</spring-ai.version>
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
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-starter-model-openai</artifactId>
        </dependency>

        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-starter-vector-store-pgvector</artifactId>
        </dependency>
    </dependencies>
</project>
```

In a real project, replace `3.x.y` with the selected Spring Boot version. Maven does not resolve properties declared inside the child POM itself to determine the parent's version, so the parent version is written directly in the `<parent>` section. `3.x.y` and `1.x.y` in the example are placeholders, not valid values for building.

The key section for using the Spring AI BOM is:

```xml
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
```

And the Spring AI dependency is declared without a `<version>` tag:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-openai</artifactId>
</dependency>
```

### 4.2. Projects Not Using the Spring Boot Parent

A project may inherit from an internal parent POM or need to manage dependency management itself. In that case, you can import the Spring Boot BOM and the Spring AI BOM inside `dependencyManagement`, following the compatibility guidelines of the two chosen releases.

Abbreviated structural example:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>${spring-boot.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>

        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>${spring-ai.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

When importing multiple BOMs, inspect overlapping managed dependencies and Maven's precedence rules. Do not add a separate version to mask a conflict without checking the effective POM and compatibility matrix first. If the project already has a parent POM managing Spring Boot, clarify which dependency management rules that parent provides before importing additional BOMs.

### 4.3. Declaring a Shared Property

It is good practice to put the Spring AI version in a single property:

```xml
<properties>
    <spring-ai.version>1.x.y</spring-ai.version>
</properties>
```

When upgrading the release train, update this property and re-check the resolved dependencies. This practice avoids having each starter use a separate version number.

## 5. Configuring the Spring AI BOM in Gradle

Gradle supports Maven BOMs through the `platform(...)` dependency notation. Declare the BOM inside the `dependencies` block, then declare Spring AI dependencies without specifying versions.

It is good practice to put the version in `gradle.properties` so modules can share it:

```properties
springAiVersion=1.x.y
```

### 5.1. Gradle Groovy DSL

In `build.gradle`:

```groovy
def springAiVersion = providers.gradleProperty('springAiVersion').get()

dependencies {
    implementation platform("org.springframework.ai:spring-ai-bom:${springAiVersion}")

    implementation 'org.springframework.ai:spring-ai-starter-model-openai'
    implementation 'org.springframework.ai:spring-ai-starter-vector-store-pgvector'
}
```

`platform(...)` brings the dependency constraints declared in the BOM into the configuration's dependency resolution process. When a starter belonging to the BOM is declared without a version, Gradle uses the corresponding constraint to choose the version.

### 5.2. Gradle Kotlin DSL

In `build.gradle.kts`:

```kotlin
val springAiVersion: String by project

dependencies {
    implementation(platform("org.springframework.ai:spring-ai-bom:$springAiVersion"))

    implementation("org.springframework.ai:spring-ai-starter-model-openai")
    implementation("org.springframework.ai:spring-ai-starter-vector-store-pgvector")
}
```

Kotlin DSL reads the `springAiVersion` property from `gradle.properties` via a delegated property. The property name must match exactly.

### 5.3. `platform` and `enforcedPlatform`

Gradle has two commonly mentioned ways to import a BOM:

| Declaration | Behavior | When to Use |
|---|---|---|
| `platform(...)` | Applies dependency constraints from the BOM; resolution still considers other version requests according to Gradle's rules | Default choice for most applications |
| `enforcedPlatform(...)` | Forces the versions specified by the platform and can propagate forced version effects to consuming dependencies | Only use when intentionally enforcing strict versions and understanding transitive impact |

Example:

```kotlin
dependencies {
    implementation(platform("org.springframework.ai:spring-ai-bom:$springAiVersion"))
}
```

Do not switch to `enforcedPlatform` merely to make a conflict error disappear. First find out which dependency is requesting a different version, determine the cause, and verify compatibility. Forcing a version can make the build succeed while causing runtime failures if a library genuinely requires another version's API.

## 6. Choosing the Necessary Spring AI Starters and Libraries

A BOM only manages versions. The application must declare the exact artifacts for the capabilities it needs. A basic RAG application may need the following groups:

| Need | Example Component |
|---|---|
| Calling a model to generate answers | Starter for the model provider chosen by the application |
| Generating embeddings | Starter or integration for the corresponding embedding model; can share the provider if supported |
| Storing and retrieving vectors | Starter for a vector store such as pgvector, if PostgreSQL is chosen |
| Reading documents | Document reader or integration library matching the source format |
| Spring Boot integration | Required Spring Boot starters and application configuration |

Examples in this lesson use `spring-ai-starter-model-openai` and `spring-ai-starter-vector-store-pgvector` to demonstrate declaration syntax. Artifact names can change across Spring AI generations; verify against the documentation of the release train in use before adding dependencies.

Only add the starters you need. If the application does not use pgvector, there is no need to include the pgvector starter just because an example has it. When switching model providers or vector stores, replace the corresponding artifact and check connection settings, credentials, embedding dimensions, and infrastructure requirements.

## 7. Managing the BOM in Multi-Module Projects

A RAG project may be split into modules such as `rag-api`, `rag-ingestion`, `rag-retrieval`, and `rag-storage`. If each module declares its own Spring AI version, they can drift out of sync after a few upgrades.

### 7.1. Maven Multi-Module

Place the Spring AI BOM inside `dependencyManagement` of the shared parent POM. Child modules inheriting from the parent will use that version management when declaring Spring AI dependencies.

```text
rag-parent (packaging: pom)
├── dependencyManagement
│   └── Spring AI BOM: spring-ai.version
├── rag-api
├── rag-ingestion
├── rag-retrieval
└── rag-storage
```

The parent POM centralizes version management; each child module only declares the starters or libraries that module actually needs. If a child module does not inherit from this parent POM, it will not automatically receive dependency management just by residing in the same directory or repository.

### 7.2. Gradle Multi-Project

With Gradle, you can put `springAiVersion` in `gradle.properties` at the root project. Each module using Spring AI adds the same BOM to that module's configuration, or the project can encapsulate the shared convention in a convention plugin.

Example in one module:

```kotlin
dependencies {
    implementation(platform("org.springframework.ai:spring-ai-bom:$springAiVersion"))
    implementation("org.springframework.ai:spring-ai-starter-model-openai")
}
```

Declaring the property at the root lets modules share a single version number, but does not automatically add the BOM to every configuration of every module. Ensure every module requiring Spring AI applies the corresponding dependency management rule.

## 8. Repositories and Dependency Sources

For stable releases published on Maven Central, typical Maven or Gradle projects can use the default repository configuration of the Spring Boot ecosystem or existing Maven Central configuration.

Only configure additional repositories when the chosen version requires it, such as when trying a milestone or snapshot. In that case:

- Use the exact repository instructed by that release's documentation.
- Do not mix snapshots and stable releases in production without a controlled process.
- Document the reason for using a pre-release build and the plan to move back to a stable release.
- Check caches and repository metadata when encountering artifact-not-found errors; do not rush to change versions just to work around a download failure.

A `Could not find artifact` error can result from wrong artifact coordinates, wrong version, unconfigured repository, or unsynchronized repository. Determine the root cause before modifying configuration.

## 9. Checking the Actual Versions Used by Maven

Declaring the BOM properly is not enough; you must inspect the dependency tree and effective POM to see which management rules Maven actually applied.

Useful commands:

```bash
# View the dependency tree, including transitive dependencies
mvn dependency:tree

# Filter Spring AI dependencies if the environment supports filter syntax
mvn dependency:tree -Dincludes=org.springframework.ai

# View the POM after inheriting parent and importing BOMs
mvn help:effective-pom
```

When reading the output, pay attention to:

- Whether Spring AI artifacts all share the expected release version.
- Whether any dependency declares a version directly and overrides the managed version.
- Whether multiple versions of the same library appear in the dependency tree.
- Whether a transitive dependency requests a version different from the BOM.
- Whether another parent POM or BOM manages the same artifact and produces an unexpected result.

`dependency:tree` shows the dependency path and resolved versions. `effective-pom` shows the combined result of parents, properties, profiles, and dependency management. Use both when tracing the origin of a version.

## 10. Checking the Actual Versions Used by Gradle

Gradle provides per-configuration dependency reports and the `dependencyInsight` command to explain why a version was selected.

```bash
# View dependencies of the runtime classpath
./gradlew dependencies --configuration runtimeClasspath

# Find why a version was selected for a Spring AI dependency
./gradlew dependencyInsight \
    --dependency spring-ai-starter-model-openai \
    --configuration runtimeClasspath
```

On Windows, you can run `gradlew.bat` instead of `./gradlew`.

In the report, check the following information:

- Whether the dependency is requested directly or pulled in transitively.
- Whether constraints from the Spring AI BOM participated in resolution.
- Whether another dependency requested a different version and caused Gradle to pick a different version.
- Whether any resolution strategy rules or other platforms affected the outcome.

If using `enforcedPlatform`, also inspect the effect on transitive dependencies and downstream modules consuming the library. Do not judge the outcome solely by whether the build command finishes successfully.

## 11. Controlled Spring AI BOM Upgrades

Upgrading a BOM can bring API, configuration, starter, or integration behavior changes. Therefore, treat the upgrade as a clearly scoped change.

Suggested procedure:

1. Record the current Spring AI version, Spring Boot version, Java version, and list of integrations in use.
2. Read the release notes and migration guide for the target version; confirm compatibility with Spring Boot and Java.
3. Update only the property or BOM declaration managing Spring AI.
4. Inspect the dependency tree or dependency insight to detect unexpected versions.
5. Build and run tests covering application startup, model providers, embeddings, vector stores, document ingestion, and retrieval.
6. Verify connection settings and retrieval results on a representative test dataset.
7. Record the new version and upgrade rationale in the project's changelog.

Avoid upgrading multiple unrelated platform components simultaneously without a corresponding test plan. When errors occur after an upgrade, the dependency tree identifies version resolution issues, while release notes and migration guides identify API or configuration changes.

## 12. BOM and Build Reproducibility

A BOM establishes a consistent set of version management rules, but it does not mean the entire dependency resolution result is immutably locked in every situation.

With Gradle, a project can enable dependency locking to record the actual resolved versions and reuse them in subsequent builds. With Maven, you can improve control by centralizing dependency management, checking dependency convergence, and keeping build configurations in source control. Whichever tool you use, update locks or control configurations intentionally during upgrades.

Distinguish three concepts:

| Concept | Meaning |
|---|---|
| BOM | Declares recommended or managed versions for a group of dependencies |
| Dependency resolution | The build tool selects final versions based on the BOM, other dependencies' requests, and resolution rules |
| Dependency locking | Records resolved versions so future builds can reuse the same selections |

A build can import the right BOM yet still pick a different version if there is a version override or another resolution rule. Therefore, verify the actual resolved output and record important dependency changes.

## 13. Common Errors and Troubleshooting

| Symptom | Possible Cause | How to Check and Resolve |
|---|---|---|
| Maven reports missing version for dependency | BOM was not imported properly or the artifact is not managed by the BOM | Check `dependencyManagement`, BOM coordinates, version, and `effective-pom` |
| Maven cannot find Spring AI BOM | Wrong version, coordinates, or repository | Check groupId, artifactId, version, and release repository source |
| Gradle reports no matching version found | BOM is not in the active configuration or artifact/version is incorrect | Check `dependencies` and `dependencyInsight` on the exact configuration |
| Spring AI modules have different versions | Version declared directly or another platform is involved | Find which dependency requests the different version; remove unnecessary overrides and re-verify |
| Build succeeds but `NoSuchMethodError` occurs at runtime | Incompatible libraries or transitive version changed | Inspect the runtime dependency tree, release notes, and version resolution |
| Cannot download milestone or snapshot | Missing pre-release repository or stale metadata cache | Use the official repository for that release; only refresh caches with good reason |
| Upgrading BOM prevents application from starting | API, auto-configuration, or compatibility condition changes | Check the migration guide, inspect stack traces, and test integrations individually |
| Multiple versions appear due to `enforcedPlatform` | Multiple platforms forcing versions or inconsistent setup | Check all platforms and scopes; only keep forced versions when technically justified |

Several troubleshooting principles:

- Check artifact coordinates before changing versions.
- Inspect the resolved versions instead of only looking at the build file.
- Do not add individual versions to dependencies to hide a BOM error.
- Do not delete dependencies or repositories arbitrarily without understanding where they come from.
- After fixing, re-run dependency verification and build on the exact module and configuration.

## 14. Practical Example: Configuring Dependencies for a RAG Application

Suppose a Spring Boot application has the following capabilities:

- Uses a model provider to generate answers.
- Generates embeddings for document chunks.
- Stores vectors in PostgreSQL with pgvector.
- Retrieves relevant chunks before calling the LLM.

The development team agrees on a Spring AI version compatible with the project's Spring Boot and Java versions. The version is stored in one property, and then the BOM is imported.

In Maven, the team declares the Spring AI BOM in `dependencyManagement`, then adds the required starters without repeating versions. In Gradle, the team declares `springAiVersion` in `gradle.properties`, adds `platform(...)`, and adds the corresponding starters. Both tools use the same release train for Spring AI modules.

After configuring, the team inspects the dependency tree or dependency insight to confirm Spring AI artifacts resolve to the right version. Next, the team builds the application and runs integration tests: connecting to the model provider, generating embeddings, storing, and retrieving vectors. If a module resolves to an unexpected version, the team traces back the dependency requesting that version before proceeding.

## 15. Checklist Before Finalizing Configuration

- [ ] Identified the project's Java and Spring Boot versions.
- [ ] Checked Spring AI's compatibility matrix and release notes.
- [ ] Selected an appropriate stable Spring AI BOM version.
- [ ] Maven imports the BOM in `dependencyManagement`, or Gradle applies `platform(...)` to the required configurations.
- [ ] Spring AI dependencies do not declare separate versions if the BOM manages those artifacts.
- [ ] Each module declares only the starters or integrations it actually uses.
- [ ] Additional repositories are configured only when required by the chosen version.
- [ ] Checked the dependency tree or dependency insight.
- [ ] Built and tested the key integrations of the RAG application.
- [ ] Documented dependency changes for review and reproducibility.

Managing versions with the Spring AI BOM keeps Spring AI artifacts in the project aligned on a single release train and reduces repetitive version declarations. Maven imports the BOM in `dependencyManagement`; Gradle applies the BOM using `platform(...)`. Configuration quality still depends on picking the right compatible release, verifying the actual resolved versions, and performing controlled upgrades.
