# Distinguishing Version Management from Declaring an Actual Dependency

## 1. A Library Is "in the POM" Yet Not on the Classpath

Suppose a development team has a Java application `report-service`. The team lead adds Apache Commons Lang to the `<dependencyManagement>` section of `pom.xml` to standardize its version. Then a developer writes:

```java
import org.apache.commons.lang3.StringUtils;

public class ReportName {
    public static String normalize(String name) {
        return StringUtils.trimToEmpty(name);
    }
}
```

When compiling, Maven reports errors like `package org.apache.commons.lang3 does not exist` or `cannot find symbol`. Why is the library written in the POM yet Java still cannot see it?

**Because version management and dependency declaration are two different operations.** `<dependencyManagement>` describes rules that apply to a dependency **if** that dependency is used in an applicable graph. It **does not itself add the dependency's JAR to the classpath**. For a module's code to use the library directly, a `<dependency>` entry in that module's `<dependencies>` is normally required.

In the **Dependencies and Metadata** chapter of module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, this distinction is crucial when consuming or publishing JVM libraries via Maven Central. The GAV identifies the artifact; the POM describes dependencies and version rules; Maven, Gradle, and CI/CD rely on that metadata to resolve the dependency graph. Confusing rules with actual dependencies can cause applications to miss JARs, use the wrong version, or publish a POM that causes consumers to fail.

After this lesson, you will be able to:

- Explain accurately the roles of `<dependencies>` and `<dependencyManagement>` in Maven.
- Identify when a version is **managed**, when a module **actually depends** on an artifact, and when an artifact appears in the **resolved graph**.
- Use a parent POM and BOM to align versions across modules without automatically pulling every library into the build.
- Understand the correspondence between Maven and Gradle: dependency declaration, version constraints, platforms/BOM, and version catalogs.
- Verify results using the effective POM, dependency tree, and compilation behavior, while checking the POM published on Maven Central.

## 2. Three Layers to Distinguish in Dependency Management

Let us separate three concepts that are often conflated:

| Layer | Question | Maven Example | Result |
| --- | --- | --- | --- |
| **Version selection rule** | *If this component appears, what information is used to manage it?* | `<dependencyManagement>` | Rule exists; not necessarily present in the dependency graph |
| **Dependency relationship declaration** | *Which components does my module need?* | `<dependencies><dependency>...` | Creates a direct dependency edge from the module to the artifact |
| **Resolved dependency graph** | *After considering relationships, scopes, versions, and other rules, which artifacts does the build use?* | Output of `mvn dependency:tree` | Includes direct dependencies and potentially transitive dependencies |

```mermaid
flowchart TD
    M["dependencyManagement: version rules"] -.->|"manages if a matching dependency exists"| R["Dependency resolution"]
    D["dependencies: declares module needs library"] -->|"creates dependency edge"| R
    T["POM of direct dependency"] -->|"declares transitive dependencies"| R
    R --> C["Resolved graph: GAV, scope, conflicts"]
    C --> P["Appropriate compile/runtime/test classpath"]
```

For a hypothetical example, a parent POM manages `com.example:logging-api:2.4.0`, yet a module uses only `com.example:json-core:1.5.0`. If no direct or transitive dependency leads to `logging-api`, the `logging-api` JAR will not appear on the classpath merely due to the version management declaration.

Conversely, a **transitive dependency** can appear even if not written directly in the application's `<dependencies>`: library A used by the application may in turn declare library B in A's POM. An artifact being in the resolved graph due to a transitive relationship is different from it merely being listed in `dependencyManagement`.

## 3. `<dependencies>`: Declaring What the Module Actually Needs

Suppose an application needs Apache Commons Lang version `3.17.0`. Declare it in `pom.xml`:

```xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
        <version>3.17.0</version>
    </dependency>
</dependencies>
```

This is a **direct dependency**. Maven attempts to resolve the artifact by GAV `org.apache.commons:commons-lang3:3.17.0` from the active repositories, such as Maven Central or an internal mirror; it then uses the artifact on the classpaths matching the scope. If the artifact is already in a valid local cache, Maven may not need to re-download it during that build.

A dependency declaration can also include these fields:

| Field | Purpose | Notes |
| --- | --- | --- |
| `groupId`, `artifactId` | Component identification | Must carefully distinguish namespaces from similarly named artifacts |
| `version` | Requested version | Can be obtained from `dependencyManagement` when not declared directly |
| `scope` | Affects classpath and transitivity | Common values: `compile`, `provided`, `runtime`, `test` |
| `type`, `classifier` | Selects a specific artifact type or classifier | For example, `jar` by default; `tests` classifier if the project publishes it |
| `optional` | Adjusts transitivity toward consumers | `optional=true` does not mean the current module does not use the dependency |
| `exclusions` | Removes specified transitive dependency paths | Does not remove a dependency if it is still pulled in via another path |

**Scope matters:** adding an actual dependency does not mean the JAR will be present in every context. For example, `test` serves only testing; `provided` allows compilation but expects the environment to supply it at runtime in the corresponding context. Therefore, when encountering runtime errors, inspect both the scope and the resolution result.

### Example: Direct Dependency with Version

```xml
<project>
    <!-- Other parts of the POM are omitted -->
    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.17.0</version>
            <scope>compile</scope>
        </dependency>
    </dependencies>
</project>
```

If `scope` is not specified, the common default for a JAR dependency is `compile`. There is no need to write `<scope>compile</scope>` explicitly unless clarifying something. The comment "Other parts of the POM are omitted" means the illustrative XML snippet is only part of a POM, not a complete standalone configuration file.

## 4. `<dependencyManagement>`: Managing Rules When a Dependency Appears

The following section **specifies the managed version** without yet creating a direct dependency:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.17.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

If that is the only section mentioning Commons Lang in the module's effective POM, adding it does not make `StringUtils` available to import in Java. When the module needs to use the library, add:

```xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
    </dependency>
</dependencies>
```

Maven uses version `3.17.0` from `dependencyManagement` when the corresponding dependency does not specify a version itself. The benefit is that the version is declared in one place, while each module decides whether to use the library.

| State in Effective POM | Directly Declares Commons Lang? | Expected Version | Has Direct Dependency? |
| --- | --- | --- | --- |
| Only `dependencyManagement` managing `3.17.0` | No | Rule `3.17.0` exists | **No** |
| Managed `3.17.0` and `dependencies` declares G/A without version | Yes | `3.17.0` per management | **Yes** |
| Not managed, but `dependencies` directly declares `3.17.0` | Yes | `3.17.0` | **Yes** |
| Managed `3.17.0`, but direct dependency specifies `3.18.0` | Yes | Normally uses the explicitly declared version `3.18.0` for the direct dependency | **Yes** |
| Managed `3.17.0`, another library transitively depends on Commons Lang | No | Management rule can affect the transitive version | No direct dependency, but may have a transitive dependency |

The `3.18.0` example in the table only illustrates how a directly declared version can override a managed version; the table does not claim that version has been published. In real analysis, inspect the effective POM and the resolved graph to determine the exact version.

### Why Do People Use dependencyManagement?

A multi-module system may use the same libraries in different ways: module A needs JSON, module B needs Commons Lang, module C needs both. Using `dependencyManagement` in a parent POM helps:

1. Centralize versions in one place, reducing version repetition across modules.
2. Keep modules that need them using the same agreed-upon version.
3. Establish rules managing certain transitive versions when multiple dependencies request different versions.
4. Enable controlled upgrades: change one managed version and then test the affected modules.

**Do not assume that updating dependencyManagement automatically forces every module to use all libraries in the list.** A module without a matching dependency relationship will still not add a new edge just because the parent changed.

## 5. Multi-Module Maven Example: Parent Manages, Child Modules Choose

Suppose a repository has the structure:

```text
invoice-platform/
├── pom.xml                 # parent/aggregator
├── invoice-domain/
│   └── pom.xml
└── invoice-api/
    └── pom.xml
```

The parent POM has `packaging=pom`, declaring modules and dependency management:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.billing</groupId>
    <artifactId>invoice-platform</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>invoice-domain</module>
        <module>invoice-api</module>
    </modules>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.apache.commons</groupId>
                <artifactId>commons-lang3</artifactId>
                <version>3.17.0</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
```

Module `invoice-domain/pom.xml` inherits the parent yet **does not declare Commons Lang**:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>com.example.billing</groupId>
        <artifactId>invoice-platform</artifactId>
        <version>1.0.0</version>
    </parent>
    <artifactId>invoice-domain</artifactId>
</project>
```

Module `invoice-api/pom.xml` also inherits the parent, while **declaring usage of Commons Lang**:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>com.example.billing</groupId>
        <artifactId>invoice-platform</artifactId>
        <version>1.0.0</version>
    </parent>
    <artifactId>invoice-api</artifactId>
    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
        </dependency>
    </dependencies>
</project>
```

Expected outcome:

- `invoice-domain` knows the version management rule provided by the parent, yet **has no direct dependency** on Commons Lang.
- `invoice-api` creates a direct dependency on Commons Lang and uses version `3.17.0` from the parent.
- If neither module has other transitive dependencies leading to Commons Lang, only `invoice-api` needs that JAR on its corresponding classpath.

**An important difference:** the `<modules>` section tells Maven which modules are built together in the reactor (*aggregation*). It **does not itself create POM inheritance**. Modules need to declare `<parent>` pointing to the right parent (or use an imported management mechanism) to receive `dependencyManagement`. In the example above, both aggregator and parent roles reside in one POM, yet in essence they are separate.

## 6. BOM: Importing a Version Table, Not Yet Adding Libraries

A **BOM** (*Bill of Materials*) in the Maven context is a POM with `packaging=pom`, typically publishing a set of dependency management rules tested to work together. A BOM is useful when a suite of libraries has multiple modules whose versions must be synchronized.

A **hypothetical** BOM at coordinate `com.example.platform:service-bom:2.4.0` has main content:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example.platform</groupId>
    <artifactId>service-bom</artifactId>
    <version>2.4.0</version>
    <packaging>pom</packaging>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.example.platform</groupId>
                <artifactId>json-helper</artifactId>
                <version>2.4.0</version>
            </dependency>
            <dependency>
                <groupId>com.example.platform</groupId>
                <artifactId>http-client</artifactId>
                <version>2.4.0</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
```

The `com.example.platform:*` coordinates are used to explain the model; there is no claim that they exist on Maven Central.

The consuming application **imports the BOM** into `dependencyManagement`:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example.platform</groupId>
            <artifactId>service-bom</artifactId>
            <version>2.4.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

From this, Maven has version rules for `json-helper` and `http-client`. Yet **no JAR of either library has been directly added to the module**. A module needing only `json-helper` declares:

```xml
<dependencies>
    <dependency>
        <groupId>com.example.platform</groupId>
        <artifactId>json-helper</artifactId>
    </dependency>
</dependencies>
```

Then `json-helper` gets its managed version from the BOM. `http-client` still does not automatically become a dependency of the module, unless it appears through another declaration or an actual transitive relationship.

### Understanding `type=pom` and `scope=import`

- `<type>pom</type>` indicates the imported item is a POM/BOM instead of a regular JAR.
- `<scope>import</scope>` is a special case, meaningful only for POM-type dependencies inside the `dependencyManagement` section; Maven uses it to pull dependency management entries from the BOM.
- Importing a BOM **is not** a command to "import all Java packages" and is not equivalent to `implementation(...)` in Gradle.
- Maven may have to download the BOM's POM and related parent POMs to compute the build model. That **does not mean Maven has added all JARs managed by the BOM to the application**.

For example, if `service-bom` cannot be downloaded from the repository, POM processing can fail even when the application does not yet use `json-helper`. Because Maven must know the contents of the management rules, it needs to resolve the **BOM POM**; whereas the JARs in the managed list are needed only when there is an actual dependency relationship and resolution policy requires them.

## 7. BOM Differs from Parent POM and Regular Dependency

| Aspect | Parent POM | Imported BOM POM | Dependency JAR |
| --- | --- | --- | --- |
| Main goal | Inherit project config, plugins, properties, dependency management | Reuse a version/dependency management table | Add an actual library to the graph |
| Reference location | `<parent>` | `<dependencyManagement>` with `type=pom`, `scope=import` | `<dependencies>` |
| Can manage versions? | Yes | Yes | Version is specified or inherited |
| Automatically adds managed JARs? | No | No | Can bring the declared JAR and eligible transitive dependencies into the graph |
| Must be a local child module source? | No; parent can be downloaded via repository | No; BOM can be downloaded via repository | No; artifact is usually resolved from repository |

A parent POM can itself have direct dependencies in `<dependencies>`. When a child module **inherits** those dependencies, they can enter the child module's effective POM. This is completely different from the parent merely listing entries in `<dependencyManagement>`.

Therefore, the general rule is **read the right section of the POM and inheritance mechanism**, rather than drawing conclusions from seeing any coordinate anywhere in the file.

## 8. Transitive Dependency Versions, Conflicts, and dependencyManagement

An application can receive libraries indirectly. Suppose:

```text
order-service
├── library-a:1.0 ──> com.example:common-utils:1.4
└── library-b:1.0 ──> com.example:common-utils:2.0
```

This is a **hypothetical** graph. In Maven, when multiple paths bring in the same artifact with different versions, the default *dependency mediation* mechanism typically prefers the path with the **shorter distance** to the project. At equal depth, declaration order can determine the selected version. Inspect `mvn dependency:tree` because the actual graph is also affected by scope, exclusions, optional, and dependency management.

If the project declares:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>common-utils</artifactId>
            <version>2.2.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

This management entry can affect the `common-utils` version chosen for **transitive relationships** in the project, depending on configuration and dependency characteristics. However, it does not create `common-utils` out of thin air: there must still be at least one dependency branch capable of bringing that component into the graph.

Specifically, avoid two wrong conclusions:

1. "Having `dependencyManagement` means having a direct dependency." False: a management table does not create a direct dependency relationship.
2. "`dependencyManagement` only applies to direct dependencies." False: it can also manage metadata and versions of transitive dependencies in applicable cases.

If a module **directly** needs to use `common-utils`'s API, the clearest expression is to declare a direct dependency so Maven selects the version according to defined rules. Relying on a dependency accidentally appearing transitively via another library makes the module fragile when the intermediate library changes its POM.

### `optional` and `exclusions` Are Not Version Management Tables

Declaring `<optional>true</optional>` on a library's dependency means that dependency does not automatically propagate to consumers as a regular transitive dependency; the publishing module itself can still use it. `<exclusions>` on a dependency relationship blocks certain transitive branches. Both adjust **relationships or dependency transitivity**, unlike the version management mechanism of `dependencyManagement`.

In a POM with many entries, checking the four elements **GAV, declaration location, scope, and transitive path** helps avoid confusion.

## 9. Difference Between dependencyManagement and pluginManagement

Maven also has `<pluginManagement>`, easily confused because of its similar name to `<dependencyManagement>`:

| Configuration | What Information Does It Manage? | Corresponding Usage Declaration |
| --- | --- | --- |
| `<dependencyManagement>` | Version/scope/type/exclusions of managed project dependencies | `<dependencies>` |
| `<pluginManagement>` | Version and configuration of build plugins when the plugin is used | `<build><plugins>` or plugins bound to lifecycle per Maven mechanism |

An entry in `pluginManagement` does not itself guarantee the plugin will run in every build. However, default plugins bound to a `packaging`'s lifecycle can be activated by Maven without every plugin being explicitly written in `<plugins>`. Thus, when diagnosing plugins, inspect lifecycle bindings, the effective POM, and plugin configuration.

**Do not use `dependencyManagement` to manage Maven build plugin versions**, as these are two different mechanisms. Conversely, plugin dependencies are not necessarily governed by the project's `dependencyManagement` like application dependencies.

## 10. Gradle: Similar Ideas, Different Mechanisms

Gradle has its own version management and dependency declaration mechanisms. The keywords differ, yet the fundamental question is the same: **"version rule" or "does the module actually need the library?"**

### 10.1. `implementation` Creates an Actual Dependency

In a Java module's `build.gradle.kts`:

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.17.0")
}
```

`implementation(...)` declares a dependency used in the configuration managed by the Java plugin. Gradle configuration names do not map one-to-one with Maven's `scope`: `implementation`, `api`, `runtimeOnly`, and `testImplementation` carry meanings tied to Gradle plugins and its classpath model.

### 10.2. Version Constraints Set Rules, Do Not Create JARs Themselves

Gradle Kotlin DSL example in a Java project:

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    constraints {
        implementation("org.apache.commons:commons-lang3:3.17.0") {
            because("Align Commons Lang version if used")
        }
    }
}
```

Declarations inside `constraints` are **version constraints**. They influence version selection **if the Commons Lang module is requested** via an active dependency; the constraint itself does not add Commons Lang to the classpath.

When the module actually uses Commons Lang, declare additionally:

```kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3")
}
```

In a real project, both parts must reside inside a valid configuration. Gradle constraints have levels like `strictly`, `require`, and `prefer` with different behaviors; they should not be treated as completely equivalent to Maven's version selection rules.

### 10.3. Gradle Platform and Maven BOM

Gradle can consume a Maven BOM:

```kotlin
dependencies {
    implementation(platform("com.example.platform:service-bom:2.4.0"))
    implementation("com.example.platform:json-helper")
}
```

The coordinates are hypothetical examples. `platform(...)` creates a dependency on the platform component to bring version constraints into resolution; it **does not automatically add the JARs listed by the BOM**. It is the `implementation("...:json-helper")` line that requests the module to require the `json-helper` library.

Gradle also supports the Java Platform plugin to publish constraints/BOMs and the `enforcedPlatform` variant to apply stronger constraints; `enforcedPlatform` should not be used arbitrarily because enforced constraints can affect consumers.

### 10.4. Version Catalog Only Helps Name and Share Coordinates

A Gradle project with `gradle/libs.versions.toml`:

```toml
[versions]
commonsLang = "3.17.0"

[libraries]
commons-lang3 = { module = "org.apache.commons:commons-lang3", version.ref = "commonsLang" }
```

This catalog **defines an alias and intended version**; it does not yet add Commons Lang to any module. When a module actually uses the library, it needs:

```kotlin
dependencies {
    implementation(libs.commons.lang3)
}
```

A version catalog does not automatically force all consumers or all transitive dependencies to use the same version as a resolution constraint mechanism. If selected versions must be controlled, use dependency constraints, platforms, and/or appropriate resolution strategies, then inspect the dependency graph.

### Comparison Table of Maven and Gradle Mindset

| Question | Maven | Gradle |
| --- | --- | --- |
| Does the module directly request a library? | `<dependencies>` | `implementation(...)`, `api(...)`, `runtimeOnly(...)`, ... |
| Manage versions without adding dependencies? | `<dependencyManagement>` | Version constraints, conventions; version catalog supplies aliases/versions without adding dependencies |
| Share a version table across modules? | Parent POM or BOM import | Platform/Java Platform/BOM and centralized management mechanisms |
| Read the actual graph? | `mvn dependency:tree` | `gradlew dependencies`, `dependencyInsight` |
| Where are artifacts fetched from? | Repositories in POM/settings/Super POM and mirrors | Repositories declared in Gradle settings/build per project configuration |

## 11. How to Prove It with Maven Instead of Just Looking at the POM

This is a hands-on exercise runnable on a machine with Maven, JDK, and connectivity to Maven Central or a valid mirror.

### Step 1. Create a POM with a Managed Version

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>management-demo</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.apache.commons</groupId>
                <artifactId>commons-lang3</artifactId>
                <version>3.17.0</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
```

If no Java source uses Commons Lang, the compile command can succeed: the build does not require the module to have that library. Yet when adding `src/main/java/demo/Example.java`:

```java
package demo;

import org.apache.commons.lang3.StringUtils;

public class Example {
    public static boolean isBlank(String text) {
        return StringUtils.isBlank(text);
    }
}
```

Then `mvn compile` will not have Commons Lang on the compile classpath merely because of the `dependencyManagement` entry. A compilation error in this case is the proper sign of a missing actual dependency, assuming a JDK and compiler plugin compatible with the Java 17 configuration are provided.

### Step 2. Check the Dependency Tree Before Adding the Dependency

```bash
mvn dependency:tree
```

You **should not see Commons Lang as a direct dependency** of `management-demo` solely from the `dependencyManagement` entry. If it appears due to another dependency, read the tree and scope to see the path; do not confuse that with the management entry itself creating an edge.

### Step 3. Add the Actual Dependency

Add alongside `<dependencyManagement>`, at the project level:

```xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
    </dependency>
</dependencies>
```

There is no need to repeat `<version>3.17.0</version>` because Maven already has the management information. Run:

```bash
mvn compile
mvn dependency:tree
```

When the environment has a suitable compiler plugin and the repository supplies the artifact, compilation will find `StringUtils`. In the dependency tree, Commons Lang appears as a direct dependency; the version is taken from the management entry.

### Step 4. Compare the Effective POM with the Dependency Tree

```bash
mvn help:effective-pom
mvn dependency:tree -Dincludes=org.apache.commons:commons-lang3
```

The **Effective POM** helps you see sections inherited/imported from a parent or BOM. It can show Commons Lang in `dependencyManagement` even when there is no actual dependency yet. The **Dependency tree** shows the actual edges Maven resolves for the project, with scope and version information per the plugin's mechanism. Use both views together.

If resolver logs are needed, `mvn -X dependency:tree` can be used. Note that Maven commands sometimes need to download the diagnostic plugin itself, and CI builds may go through a mirror/proxy in `settings.xml`; network errors are not evidence that the `dependencyManagement` model is wrong.

## 12. Practical Rules When Publishing Libraries to Maven Central

This distinction is also critical **for publishers**. When a JVM library is published, the released POM provides metadata so consumers' Maven/Gradle builds know which artifacts, versions, and scopes the library depends on.

### 12.1. The Publisher's POM Must Describe Real Relationships

Suppose `com.example:reporting-core:1.0.0` directly uses `commons-lang3` in runtime code. If the POM only has:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.17.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

then consumers **do not automatically receive Commons Lang as a transitive dependency of reporting-core** solely because of that management entry. If reporting-core truly needs Commons Lang at runtime yet the published POM fails to describe the dependency relationship, consumers can download `reporting-core.jar` and hit `NoClassDefFoundError` at runtime.

The publisher needs to declare the dependency in `<dependencies>` with an appropriate scope, in addition to managing versions. For example:

```xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
    </dependency>
</dependencies>
```

With this model, the version can be inherited from a parent or BOM when Maven builds the effective POM. However, it is necessary to **check the POM actually uploaded to Maven Central** to confirm consumers receive appropriate dependencies/metadata, especially when builds use Gradle, flatten plugins, or publishing plugins that generate POMs.

### 12.2. Verifying a Release from the Consumer's Perspective

A useful verification workflow:

1. Confirm the release's GAV on Central and download the exact `groupId/artifactId/version` POM from Maven Central or an authorized mirror.
2. Read the published `<dependencies>`, checking scope, optional, exclusions, and related version management sections.
3. Check whether the POM declares any parent/BOM that must be downloaded to understand effective versions.
4. Create a clean consumer project, add an **actual dependency** on the newly released artifact, then run `mvn dependency:tree` and integration tests for the main API.
5. Compare results against the expected graph, checking for missing dependencies and unintended transitive versions.
6. If provenance assurance is needed, continue checking namespace, POM, SCM, verified checksums/signatures, and CI/CD provenance; version management itself is not an author authentication mechanism.

### 12.3. Why Is a BOM Published to Central Without Accompanying JARs?

A BOM is a POM artifact containing version coordination rules; users download/import the BOM to receive management metadata. Each library mentioned by the BOM still has its own GAV coordinate and separate release artifacts. That explains why:

- `com.example.platform:service-bom:2.4.0` can be a complete POM artifact even without containing code JARs.
- Consumers importing the BOM without adding libraries can still resolve the BOM POM.
- Consumers can use just one module in the library suite; there is no need to pull in every module managed by the BOM.
- When publishing a BOM, the publisher must ensure the versions/coordinates it manages match real releases and are compatibility-tested.

## 13. Common Misconceptions

| Statement | True or False? | Explanation |
| --- | --- | --- |
| "Adding a library to dependencyManagement automatically downloads the JAR for compilation." | **False** | A management entry does not create a direct dependency |
| "A child module declaring a dependency without writing a version can still build." | **Conditionally true** | Needs an appropriately managed version via parent/imported BOM/effective POM |
| "Importing a BOM means using every module in the BOM." | **False** | A BOM provides version management entries |
| "If a library appears in the dependency tree, there must be a direct declaration line." | **False** | It can come from a transitive dependency |
| "A dependencyManagement entry never affects transitive dependencies." | **False** | Management rules can control transitive versions |
| "Listing modules under `<modules>` is enough for all modules to inherit the parent." | **False** | Aggregation differs from inheritance |
| "Gradle's version catalog automatically adds dependencies to every module." | **False** | The catalog provides aliases and versions; modules still must declare dependencies |
| "A POM published on Central must be checked from the consumer's perspective." | **True** | Consumers use the published artifact's metadata, which can differ from files in the working tree |

### A Memory Diagram

```mermaid
flowchart LR
    A["Version management"] -->|"creates no edge"| B["List of rules"]
    C["Dependency declaration"] --> D["Direct edge"]
    D --> E["Resolve with rules + metadata"]
    B --> E
    E --> F["Actual graph"]
    F --> G["Classpath by scope/configuration"]
```

## 14. Exercises and Suggested Answers

### Exercise 1. Checking the POM Before Compiling

A POM has:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.17.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

A Java author uses `StringUtils.isBlank(...)` and hits a class-not-found error. Write the minimal XML snippet to add, keeping the version managed.

**Hint:** add `<dependencies><dependency>...` with the corresponding G/A, without needing to declare the version if dependency management remains active. Then inspect `mvn dependency:tree` and run `mvn compile`.

### Exercise 2. Three Modules Sharing One Parent

The parent manages `json-helper:1.0`, `http-client:2.0`, and `metrics-core:3.0`. Module A directly declares `json-helper`, module B declares `http-client`, and module C declares none of the three libraries. Which JARs are **directly** added to the three modules? If there are transitive dependencies, does that change the reasoning?

**Hint:** A has `json-helper` directly, B has `http-client` directly, and C has no direct dependency among the three libraries. Any module can also receive **transitive** components when another dependency pulls them in; one cannot conclude the full graph without inspecting the related POMs and resolution results.

### Exercise 3. BOM and JARs

An application imports the BOM `com.example.platform:service-bom:2.4.0` yet does not declare `json-helper` or `http-client` in `<dependencies>`. Is it certain that those two JARs are added to the classpath? What might Maven need to download to understand the BOM?

**Hint:** the two JARs are not automatically added to the classpath. Maven may need to download the BOM's POM and related POMs to process the management rules.

### Exercise 4. Transitive Dependency Version Changed

Two direct libraries both depend on `common-utils` yet request different versions. The project adds `dependencyManagement` for `common-utils:2.2.0`. Can the management section change the selected version? Does it create an additional direct dependency?

**Hint:** it can affect the transitive version in Maven's graph according to management rules; it does not itself create a direct dependency relationship. Check `mvn dependency:tree`, and test API and runtime compatibility.

### Exercise 5. Gradle Version Catalog

`libs.versions.toml` defines the alias `commons-lang3`; a Gradle module needs to use `StringUtils`. Is declaring only the alias sufficient? What must be added?

**Hint:** not sufficient; the module declares `implementation(libs.commons.lang3)` or the corresponding dependency under the required configuration. Check `gradlew dependencies` or `dependencyInsight` in the appropriate configuration.

### Exercise 6. Library POM on Maven Central

You publish `reporting-core.jar`, and the code uses `commons-lang3` at runtime. The uploaded POM only has Commons Lang in `dependencyManagement`. Users report `NoClassDefFoundError`. Where must the fix be made and how should it be verified?

**Hint:** the relationship must be declared in `<dependencies>` with an appropriate scope, a new version must be released per the immutable release principle, and then tested using a clean consumer project and dependency tree. The published POM must be checked, not just the POM file in the Git repository.

## 15. References

- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): dependency management, dependency mediation, scope, optional, and exclusions.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html): `dependencies`, `dependencyManagement`, parent POM, and project structure.
- [Apache Maven — Maven Dependency Plugin: dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): how to view the resolved dependency graph.
- [Apache Maven — Maven Help Plugin: effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html): viewing the effective POM model after inheritance/configuration.
- [Gradle — Declaring Dependency Constraints](https://docs.gradle.org/current/userguide/dependency_constraints.html): version constraints and how they do not automatically add dependencies.
- [Gradle — Platforms](https://docs.gradle.org/current/userguide/platforms.html): Java platform, BOM, and version constraints.
- [Gradle — Version Catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html): aliases and mechanisms for sharing version information.
- [Sonatype Central — Publishing Requirements](https://central.sonatype.org/publish/requirements/): POM and artifact requirements when publishing libraries to Maven Central.

**Key takeaway:** `dependencyManagement` and BOMs determine the **rules** when a dependency appears; `dependencies` and the corresponding declarations in Gradle express the **need to use** a library. The final graph also depends on transitive relationships, scopes, and resolution rules. When publishing or consuming libraries on Maven Central, verify both the **published POM** and the **actual dependency graph** to ensure required artifacts are placed in the right location at the right version.
