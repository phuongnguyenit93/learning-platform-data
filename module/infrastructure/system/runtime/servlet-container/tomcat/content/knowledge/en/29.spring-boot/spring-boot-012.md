# Managing Tomcat Versions via Dependency Management

In a **Spring Boot** application running **embedded Apache Tomcat**, developers typically declare only a starter such as Spring MVC and run the app. Tomcat appears inside the runtime dependency graph even though the source never lists individual Tomcat JARs. While convenient, this raises practical operational questions:

- Where does the actual Tomcat version come from?
- Why does changing a single version line in Maven/Gradle sometimes **fail** to change the packaged JAR version?
- How do you apply a Tomcat security patch without skewing related embedded modules?
- When should you upgrade **Spring Boot** rather than overriding **Tomcat** separately?
- How can you prove a release is running the exact tested Tomcat suite?

This lesson belongs to the **Spring Boot** chapter of module **RUNTIME_SERVLET_CONTAINER_TOMCAT**, focusing on the architecture and operations of Tomcat as a servlet container for Java apps: Connectors, Servlet lifecycles, classloaders, WARs, sessions, JNDI, TLS, logging, monitoring, performance, and production troubleshooting. Its sole focus here is **managing Tomcat versions through Spring Boot dependency management** and the operational consequences at deployment.

> Versions are cited by *product branch* to explain mechanisms. Actual deployable patch versions must come from your release train, security advisories, and project dependency graph at build time. Never treat any illustrative version string as a default production patch.

## 1. How Does Tomcat Enter a Spring Boot Application?

In Spring Boot Servlet web application architecture, a web starter pulls in the embedded Tomcat starter and Tomcat runtime modules.

~~~mermaid
flowchart TD
    App["Spring Boot Application"]
    Starter["Spring web starter"]
    TomcatStarter["Tomcat embedded starter"]
    Core["tomcat-embed-core"]
    Websocket["tomcat-embed-websocket"]
    Other["Other Tomcat modules as needed"]
    BootBOM["Spring Boot dependency management / BOM"]
    Runtime["Executable JAR / runtime classpath"]

    App --> Starter
    Starter --> TomcatStarter
    TomcatStarter --> Core
    TomcatStarter --> Websocket
    App --> Other
    BootBOM -. "Selects compatible versions" .-> Core
    BootBOM -. "Manages versions" .-> Websocket
    Core --> Runtime
    Websocket --> Runtime
    Other --> Runtime
~~~

The diagram illustrates typical relationships, not a promise that every Spring Boot version shares the exact same starter/artifact set. Spring Boot can change starter layouts and dependency sets across major branches.

### 1.1. Starters, Dependencies, and the BOM Serve Different Roles

| Component | Role | Common Misconception to Avoid |
|---|---|---|
| Spring Boot starter | Bundles libraries for a capability | Not necessarily a JAR holding every implementation |
| Embedded Tomcat modules | Actual container code: Connector, Servlet, WebSocket... | Does not resolve version conflicts on its own |
| Spring Boot dependency management | Selects versions coordinated and tested by Spring Boot | Does not add undeclared dependencies automatically |
| Spring Boot plugin | Provides build/run/package tasks | Does not replace dependency management in all setups |
| Maven/Gradle resolver | Computes final graph per tool rules | Can be altered by overrides, constraints, or plugins |

**Starters select dependencies; dependency management selects versions; the build resolver decides the final graph; packaging decides which JARs are actually deployed.**

### 1.2. Why Should Apps Avoid Picking Individual Tomcat JARs Upfront?

Embedded Tomcat comprises multiple modules coupled via internal APIs across releases. If `core` sits on a different version from `websocket` or Jasper/EL modules, the app may start yet crash later when hitting WebSocket or JSP endpoints.

Spring Boot dependency management maintains a coordinated combination of versions curated by the framework. This provides a **more trustworthy baseline** than pinning isolated patch versions by hand.

## 2. Four Version Layers to Distinguish

A single release involves **four distinct version layers** that are not synonymous:

1. **Spring Boot release version:** version of the parent/BOM/plugin/starter depending on setup.
2. **Managed Tomcat version:** version proposed by Spring Boot dependency management.
3. **Resolved Tomcat version:** version Maven or Gradle actually selects during resolution.
4. **Packaged/running Tomcat version:** version of the Tomcat classes and JARs loaded by the JVM.

~~~text
Spring Boot release
     |
     v
Spring Boot BOM / dependency management
     |
     v
Maven / Gradle resolution  <--- overrides, exclusions, constraints
     |
     v
Executable archive / WAR / container image
     |
     v
JVM runtime classpath / loaded Tomcat classes
~~~

When signing off on a security fix, verify at least **resolved**, **packaged**, and where appropriate **running** versions—never rely solely on a property line in `pom.xml`.

### 2.1. A Version Declaration Is Not Proof of the Running Version

Suppose a project writes:

~~~xml
<properties>
    <tomcat.version>TOMCAT_PATCH_VERSION_REQUESTED</tomcat.version>
</properties>
~~~

Yet a profile, another BOM, a direct dependency pinning a version, or a cached artifact can alter the outcome. A project not inheriting the Spring Boot parent properly may also fail to apply that property.

Inspect effective configuration and the dependency graph instead of merely grepping source POMs.

### 2.2. Tomcat Version Does Not Equal Servlet API Version

Each Spring Boot major version targets a Tomcat line implementing a specific Servlet specification. Pinning a Tomcat from another branch does not automatically upgrade Spring Framework and app libraries to newer namespaces/APIs.

High-level overview:

| Application Branch | Common Container | Servlet Namespace |
|---|---|---|
| Spring Boot 2.x | Tomcat 9.x in common setups | `javax.servlet` |
| Spring Boot 3.x | Tomcat 10.1.x in common setups | `jakarta.servlet` |
| Spring Boot 4.x | Tomcat 11.x in common setups | `jakarta.servlet` |

This is a **branch-level compatibility guide**, not an exact BOM across every minor/patch release or a green light to swap containers blindly. Always consult the support matrix and dependency graph of your exact Spring Boot release.

## 3. What Is a BOM and How Does It Help?

A **BOM** (*Bill of Materials*) in Maven is a POM containing `dependencyManagement`, aligning versions, scopes, and sometimes exclusions across a cohesive dependency set.

Spring Boot's published BOM is typically called **`spring-boot-dependencies`**.

Conceptual model:

~~~text
spring-boot-dependencies (version B)
   |- Tomcat embedded core: version T
   |- Tomcat embedded websocket: version T
   |- Spring Framework modules: versions S
   |- Logging libraries: versions L
   |- JSON/database/validation libraries: compatible versions
~~~

Versions **B, T, S, L** are conceptual placeholders. Key point: a BOM defines *coordination*, not identical version numbers across unrelated libraries.

### 3.1. A BOM Does Not Pull Libraries Into the Project by Itself

Importing the BOM without declaring an embedded Tomcat dependency will not add Tomcat to the project.

Conversely, declaring a BOM-managed dependency lets Maven/Gradle resolve its version from the BOM unless a higher-priority rule overrides it.

### 3.2. Managed Does Not Mean Permanently Locked

Dependency management provides **controlled defaults**, yet projects can still alter resolution via:

- Direct dependency versions.
- Explicit `dependencyManagement` entries.
- Other imported BOMs.
- Maven profiles.
- Gradle constraints, `resolutionStrategy`, or platforms.
- Plugin/framework overrides.

Security audits must therefore inspect the **resolved graph**, not just the BOM version.

## 4. Spring Boot Maven Parent

A common way to inherit Spring Boot dependency management in Maven is inheriting **`spring-boot-starter-parent`**.

Illustrative **Maven Spring Boot 3.x** example for a Servlet MVC project:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>APPROVED_SPRING_BOOT_3_PATCH</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>orders-api</artifactId>
    <version>1.0.0</version>

    <properties>
        <java.version>17</java.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-web</artifactId>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**`APPROVED_SPRING_BOOT_3_PATCH`** is a placeholder: substitute the specific patch approved by your organization. Examples intentionally avoid assuming any fixed patch is latest at reading time.

### 4.1. What the Parent Provides

Spring Boot's parent typically includes:

- Dependency management (via the Spring Boot BOM).
- Plugin management and sensible plugin defaults.
- Version/build configuration properties.
- Build conventions aligned with the release train.

Do not confuse the parent with the Spring Boot Maven plugin: **both play distinct roles**, and the plugin does not replace parent functionality across all setups.

### 4.2. Why Dependencies Omit Explicit Versions

In the example above, `spring-boot-starter-web` omits a version; Maven pulls the parent-managed version.

The starter pulls `tomcat-embed-core` and related embedded modules, whose versions follow dependency management unless overridden by a higher-precedence source.

### 4.3. Using a Corporate Parent?

Many enterprises mandate an internal corporate parent POM, preventing direct inheritance from the Spring Boot parent. In that case, **import the Spring Boot BOM** inside `dependencyManagement` and configure build plugins explicitly.

## 5. Importing the Maven BOM Without Inheriting the Boot Parent

A project with a corporate parent can import `spring-boot-dependencies`:

~~~xml
<properties>
    <spring-boot.version>APPROVED_SPRING_BOOT_RELEASE</spring-boot.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>${spring-boot.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
</dependencies>
~~~

This is a Maven fragment; to build an executable JAR, configure the Spring Boot Maven plugin version and `repackage` goal explicitly because **BOM imports do not supply full plugin configurations like the Boot parent**.

### 5.1. Crucial Warning on Property Overrides

In projects **inheriting `spring-boot-starter-parent`**, Spring Boot supports property overrides for many managed dependency versions (such as `tomcat.version` per release docs).

With an **imported BOM** in Maven, however, defining a matching property **in the consumer POM** does not necessarily alter values already interpolated inside the imported BOM. This distinction is a very frequent source of confusion.

To override Tomcat versions in a BOM-import-only project, use **explicit local `dependencyManagement` entries** for the affected Tomcat artifacts or another Maven-supported override mechanism, verified via the effective graph.

### 5.2. Multiple Imported BOMs: Understanding Precedence

If a project imports multiple BOMs, Maven's `dependencyManagement` precedence rules decide the winning version. Direct managed declarations in the project override imported entries; import order between BOMs also matters when both manage the same coordinate.

Never stack overlapping BOMs assuming the later one always wins. Check the **effective POM** and resolved dependency tree.

## 6. Why Never Hardcode Tomcat Versions Per Dependency?

A configuration risking version skew:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.apache.tomcat.embed</groupId>
        <artifactId>tomcat-embed-core</artifactId>
        <version>PATCH_A</version>
    </dependency>
    <dependency>
        <groupId>org.apache.tomcat.embed</groupId>
        <artifactId>tomcat-embed-websocket</artifactId>
        <version>PATCH_B</version>
    </dependency>
</dependencies>
~~~

This is an **anti-pattern illustration**, not a buildable POM since `PATCH_A`/`PATCH_B` are placeholders.

Embedded Tomcat modules share internal APIs within each release. Mixing mismatched versions can cause:

- `NoSuchMethodError` or `NoSuchFieldError`.
- `LinkageError`.
- `ClassNotFoundException`.
- Unexpected initialization failures.
- WebSocket/JSP crashes surfacing only when those endpoints are called.
- Hard-to-support, hard-to-verify incident states.

### 6.1. Embedded Modules to Watch

Depending on application and Boot/Tomcat branch:

| Module / Artifact | Capability |
|---|---|
| `tomcat-embed-core` | Core Servlet container, Connector, branch Servlet APIs |
| `tomcat-embed-websocket` | WebSocket support |
| `tomcat-embed-jasper` | JSP compilation/runtime when using JSP |
| `tomcat-embed-el` | Expression Language implementation, depending on dependency set |
| Other Tomcat libraries | Added only when genuinely needed by features or packaging |

Never enforce a rigid artifact list across every project. Inspect **`resolved runtimeClasspath`**; modules may come from starters or feature dependencies, while unused ones may be absent.

### 6.2. "All on One Patch" Must Be Verified

When overriding Tomcat, keep all active **`org.apache.tomcat.embed`** modules on compatible versions—normally the exact same Tomcat release unless official framework/Tomcat docs state otherwise.

Never update `core` alone to pass a security scan while leaving `websocket`/Jasper on an older patch unverified.

## 7. Differences Between `compileClasspath`, `runtimeClasspath`, and Packaged Artifacts

A dependency can exist at compile time without reaching deployment.

| Stage | Question |
|---|---|
| Source/IDE | Which libraries does the IDE resolve? |
| Compile | Which classes and API versions does `javac` see? |
| Test | Do tests add extra dependencies or mocks? |
| Runtime | Which dependencies does the Spring Boot JVM actually load? |
| Packaging | Which JARs live inside the executable JAR/WAR? |
| Deployment | Which artifact runs in the container image/server? |

A passing CI unit test does not prove an executable WAR runs a compatible Tomcat suite, especially when tests use a different classpath or local run profile.

### 7.1. Example Classpath Skew Scenario

- IDE tests use Tomcat 10.1 on the classpath.
- WAR deploys to external Tomcat 9.
- App compiled against **`jakarta.servlet`**.
- External Tomcat 9 expects **`javax.servlet`**.

This is an **API branch incompatibility**—unfixable by bumping random patch numbers or tossing `jakarta.servlet-api` into `WEB-INF/lib`.

### 7.2. Why Verify at Runtime?

Docker images can be built by CI jobs differing from local machines, or deployments may reference mutable image tags.

Security audits must therefore record **artifact digests/checksums**, BOM resolution, and runtime evidence rather than trusting whatever a developer sees in their IDE.

## 8. The Spring Boot Plugin and Dependency Management Are Not the Same Thing

In Maven, **`spring-boot-maven-plugin`** handles packaging/repackaging or running the app; Maven `dependencyManagement` is governed by POM/parent/BOM.

In Gradle, the **`org.springframework.boot`** plugin provides build tasks, whereas dependency versions are managed via the **Spring dependency-management plugin** or **Gradle `platform`/BOM** per project configuration.

### 8.1. Valid Combinations

~~~text
Maven:
    spring-boot-starter-parent
        -> dependency management + plugin defaults
    spring-boot-maven-plugin
        -> packaging/run goals

Maven:
    corporate-parent + import spring-boot-dependencies
        -> dependency management
    configure spring-boot-maven-plugin explicitly
        -> packaging/run goals

Gradle:
    org.springframework.boot plugin
        -> Boot build tasks
    io.spring.dependency-management + Boot BOM
        -> managed dependency versions

Gradle:
    org.springframework.boot plugin
    implementation(platform("org.springframework.boot:spring-boot-dependencies:..."))
        -> Gradle-native BOM version alignment
~~~

Do not rely on the Spring Boot plugin version alone as proof of the running version; a project may import a different BOM version or apply resolution overrides.

### 8.2. Aligning Plugin, BOM, and Starter Release Trains

Avoid mixing Boot plugin version X, Boot BOM version Y, and starter version Z from different branches without explicit design and testing.

The cleanest approach is picking **one supported Spring Boot release train**, letting dependency management manage Tomcat, and upgrading the entire train on schedule.

## 9. Gradle: Spring Boot Plugin and `dependency-management` Plugin

In Gradle, a common setup pairs the **Spring Boot plugin** with **`io.spring.dependency-management`**. Applied together per Boot support, dependency management automatically imports the BOM matching the Spring Boot plugin version.

Groovy DSL illustration for a Boot 3.x Servlet MVC app:

~~~groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version 'APPROVED_SPRING_BOOT_3_PATCH'
    id 'io.spring.dependency-management' version 'APPROVED_DEPENDENCY_MANAGEMENT_PLUGIN'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
~~~

**`APPROVED_...`** strings are placeholders requiring approved real versions. Do not paste this verbatim if your team uses convention plugins, version catalogs, or corporate platforms.

### 9.1. Which Piece Manages Versions?

- **`org.springframework.boot`**: supplies Spring Boot-specific tasks/features.
- **`io.spring.dependency-management`**: enables Maven-BOM-style dependency management and property overrides.
- **Spring Boot BOM**: declares versions for managed dependencies.
- **Gradle dependency resolution**: picks final versions from constraints, dependencies, and active plugins.

No explicit version is needed on `starter-web` in the example because management supplies it.

### 9.2. Assumptions to Verify

Not every project using the Spring Boot plugin applies the same BOM mechanism. Inspect `build.gradle`/`settings.gradle` and convention plugins to see whether the team uses:

- `io.spring.dependency-management`.
- Gradle-native `platform`.
- Version catalogs.
- A corporate platform.
- Explicit constraints and `resolutionStrategy`.

Each option follows different override rules.

## 10. Gradle-Native BOM via `platform`

Gradle can import a Maven BOM via **`platform`** without using the `io.spring.dependency-management` plugin.

Groovy DSL example:

~~~groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version 'APPROVED_SPRING_BOOT_RELEASE'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation platform(
        'org.springframework.boot:spring-boot-dependencies:APPROVED_SPRING_BOOT_RELEASE'
    )

    implementation 'org.springframework.boot:spring-boot-starter-web'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
~~~

**`platform` import** feeds dependency constraints from the BOM into Gradle resolution. Yet constraint semantics, conflict resolution, and BOM property overrides do not work identically to `io.spring.dependency-management`.

### 10.1. Version Catalogs Do Not Replace a BOM

Version catalogs (e.g., team-managed aliases) centralize coordinate/version declarations. They do not automatically align all transitive Tomcat JARs if overrides or conflicts occur.

You can pair a version catalog with `platform`; establish a single **source of truth** for Spring Boot/Tomcat versions so two layers do not compete.

### 10.2. Dependency Constraints Can Compete Over Versions

In Gradle, selected versions can be shaped by:

- Direct dependency requested versions.
- BOM/platform constraints.
- Transitive dependency versions.
- `strictly`/`prefer`/`reject` constraints.
- `resolutionStrategy` `force`.
- Dependency substitutions.
- Component metadata rules.

Do not assume Gradle always picks the newest version or that a BOM beats every constraint. Run **`dependencyInsight`** on `runtimeClasspath` to verify the exact selection decision.

### 10.3. Caution with `enforcedPlatform` or `force`

An **`enforcedPlatform`** or `force` pushes a version aggressively onto many dependencies, sometimes breaking intended compatibility and propagating rigid constraints. Use only when tradeoffs are understood, intentional, and tested across all impacted modules.

## 11. Overriding Tomcat Version in the Maven Parent

When inheriting **`spring-boot-starter-parent`**, in many Boot branches the **`tomcat.version`** property governs BOM-managed Tomcat artifacts.

Example:

~~~xml
<properties>
    <java.version>17</java.version>
    <tomcat.version>APPROVED_COMPATIBLE_TOMCAT_PATCH</tomcat.version>
</properties>
~~~

Use inside a project inheriting the matching Spring Boot parent. Not every patch is supported: stay **within the compatible Tomcat branch** for your Spring Boot release and Servlet API.

### 11.1. Priority Order

**Priority 1:** upgrade Spring Boot to a supported patch release bundling the desired Tomcat security fix.

**Priority 2:** only during an urgent window before a compatible Boot patch is usable, evaluate a same-branch property override and verify all resolved modules.

**Discouraged:** jumping Tomcat major/minor versions beyond the support matrix via a property override.

### 11.2. Even a Correctly Named Property Needs Verification

Having `tomcat.version` present does not guarantee:

- It inherited properly from the right parent.
- Every module dependency remains in the managed set.
- A project profile did not override the property.
- Another build plugin or BOM did not alter the version.
- The runtime image carries the updated artifact.

Check the Maven effective POM and dependency tree.

### 11.3. Never Mix Two Versions Across Artifacts

If you override the property to a newer patch while the project pins an explicit old version on `tomcat-embed-websocket`, Maven will resolve skewed versions.

During audits, inventory **every Tomcat artifact**, not just `tomcat-embed-core`.

## 12. Overriding When Maven Only Imports the Spring Boot BOM

For projects without the Boot parent, a controllable approach is declaring **explicit `dependencyManagement` entries** for the relevant Tomcat artifacts.

Illustrative Maven fragment (assuming a corporate parent/BOM setup):

~~~xml
<properties>
    <tomcat.override.version>APPROVED_COMPATIBLE_TOMCAT_PATCH</tomcat.override.version>
</properties>

<dependencyManagement>
    <dependencies>
        <!-- Local managed entries, higher precedence than imported BOM entries -->
        <dependency>
            <groupId>org.apache.tomcat.embed</groupId>
            <artifactId>tomcat-embed-core</artifactId>
            <version>${tomcat.override.version}</version>
        </dependency>
        <dependency>
            <groupId>org.apache.tomcat.embed</groupId>
            <artifactId>tomcat-embed-websocket</artifactId>
            <version>${tomcat.override.version}</version>
        </dependency>
        <dependency>
            <groupId>org.apache.tomcat.embed</groupId>
            <artifactId>tomcat-embed-jasper</artifactId>
            <version>${tomcat.override.version}</version>
        </dependency>

        <!-- Boot BOM import can be managed in the same block -->
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>APPROVED_SPRING_BOOT_RELEASE</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

This is an **illustration**, not an exhaustive list of every artifact every project must override. Projects may also use **`tomcat-embed-el`** or other modules, plus transitive dependencies outside this `groupId`.

### 12.1. Why Not Pin Only `core`?

If a Spring Boot starter pulls `websocket` and the app uses Jasper, both stay on the older managed version. Patching `core` while leaving sibling modules behind risks internal API breakages.

### 12.2. Keep BOM Imports and Local Management Unambiguous

If a corporate parent already imports the BOM, understand where `dependencyManagement` overrides apply and inspect the **effective POM**. Avoid duplicating declarations unnecessarily if your internal platform supplies a clean override hook.

### 12.3. Never "Fix" Resolution with Duplicate Direct Dependencies

Workarounds like listing explicit Tomcat JARs directly inside `<dependencies>` (instead of `dependencyManagement`) alter the classpath, pull unneeded modules, and complicate upgrades.

`dependencyManagement` should control versions; `<dependencies>` should declare only **artifacts the project actually needs**.

## 13. Overriding in Gradle with `io.spring.dependency-management`

When using **`io.spring.dependency-management`** alongside Spring Boot dependency management, one plugin-supported way to override managed version properties in Groovy DSL is via an extra property:

~~~groovy
ext['tomcat.version'] = 'APPROVED_COMPATIBLE_TOMCAT_PATCH'
~~~

Place in a properly configured project before dependency resolution executes. Verify property naming and support for your exact Spring Boot BOM version.

### 13.1. Do Not Apply Blindly to Gradle `platform`

The Spring dependency-management plugin's BOM property override **does not apply equivalently** to Gradle-native `platform`. Under native `platform`, setting an `ext` property named `tomcat.version` may leave managed versions unchanged.

Instead, use Gradle dependency constraints/version alignment and verify with `dependencyInsight`. Conceptual example:

~~~groovy
dependencies {
    constraints {
        implementation(
            'org.apache.tomcat.embed:tomcat-embed-core:APPROVED_TOMCAT_PATCH'
        )
        implementation(
            'org.apache.tomcat.embed:tomcat-embed-websocket:APPROVED_TOMCAT_PATCH'
        )
    }
}
~~~

These constraints illustrate syntax; if the app uses Jasper/EL or faces conflicting constraints, include them in the alignment plan and check resolved versions.

### 13.2. A Version Constraint Is Not Always a Hard Pin

A constraint without **`strictly`** participates in resolution yet can still yield to stronger version requests elsewhere. If a project requires an "exact Tomcat patch," verify the resolved graph or use `strictly`/dependency locking with appropriate tests and upgrade policies.

Never slap group-wide `force` blindly onto dependencies just to silence an uninvestigated conflict.

## 14. Maven Commands to Verify the Tomcat Version

On a valid Maven project, inspect the dependency tree:

~~~bash
mvn dependency:tree -Dincludes=org.apache.tomcat.embed
~~~

Print the effective POM:

~~~bash
mvn help:effective-pom -Doutput=target/effective-pom.xml
~~~

For projects inheriting the Spring Boot parent and defining `tomcat.version`:

~~~bash
mvn help:evaluate -Dexpression=tomcat.version -q -DforceStdout
~~~

Commands illustrate standard Maven usage; adjust shell quoting if arguments contain special characters. Never pass passwords or secrets on command lines or in logs.

### 14.1. Reading `dependency:tree`

An ideal illustrative output:

~~~text
com.example:orders-api
 \- org.springframework.boot:spring-boot-starter-web
    \- org.springframework.boot:spring-boot-starter-tomcat
       +- org.apache.tomcat.embed:tomcat-embed-core:T
       \- org.apache.tomcat.embed:tomcat-embed-websocket:T
~~~

Here `T` is **an approved Tomcat version**. Real trees may include many more dependencies and different starter names/edges depending on the Spring Boot release.

### 14.2. Dig Deeper When Conflicts Appear

- Where was a direct dependency version declared?
- Which BOM/parent/profile supplied the version?
- Was a required artifact accidentally excluded?
- Did a transitive dependency pull a mismatched Tomcat API version?
- Does a packaging plugin place JARs in an unexpected layout?
- Does the Maven effective POM reflect the active CI profile?

### 14.3. Effective POM Does Not Equal Runtime JAR Inventory

The effective POM shows Maven's resolved model after inheritance/interpolation; `dependency:tree` shows the resolved graph. You still must inspect the final artifact to verify packaged modules.

## 15. Gradle Commands to Inspect the Selected Version

In Gradle, inspect **`runtimeClasspath`**:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

To see why a specific module version won:

~~~bash
./gradlew dependencyInsight \
  --dependency tomcat-embed-core \
  --configuration runtimeClasspath
~~~

On Windows, use the matching Gradle wrapper—typically **`gradlew.bat`**—instead of Unix `./gradlew`.

### 15.1. What `dependencyInsight` Reveals

It shows:

- Requested vs. selected versions.
- Contributing constraints/platforms.
- Conflict resolution upgrades/downgrades.
- Reasons behind dependency substitutions or forces.
- Dependency paths from parent modules to Tomcat.

Do not declare "the BOM is broken" before inspecting the selector/constraint graph.

### 15.2. Inspect All Relevant Configurations

- **`compileClasspath`**: APIs visible during source compilation.
- **`runtimeClasspath`**: libraries shipped to the application JVM.
- **`testRuntimeClasspath`**: test libraries that may differ from production runtime.
- **`developmentOnly`** or custom build configurations: do not equate with production artifacts.

If using code generators, annotation processors, or Gradle plugins, the build tool's classpath **differs** from the application classpath.

## 16. Inspecting the Final Packaged Artifact

A typical Spring Boot executable JAR contains:

~~~text
orders-api.jar
  BOOT-INF/classes/
  BOOT-INF/lib/
    tomcat-embed-core-T.jar
    tomcat-embed-websocket-T.jar
    ...
  META-INF/
  org/springframework/boot/loader/...
~~~

This layout is common across many Spring Boot releases, though launcher/layout details can change. Never guess real artifacts from sample filenames.

List entries using the JDK `jar` tool:

~~~bash
jar --list --file target/orders-api.jar
~~~

With Gradle, artifact paths vary by build output plugin/task; inspect the exact file generated by the pipeline.

### 16.1. If Deployment Is a WAR

A Spring Boot WAR may package for external Tomcat or as an executable WAR depending on project config. Traditional WAR structure:

~~~text
orders.war
  WEB-INF/classes/
  WEB-INF/lib/
  WEB-INF/lib-provided/    (may exist in an executable WAR)
~~~

Do not assume JARs inside `WEB-INF/lib-provided` are loaded by **external Tomcat**. Understand the target runtime and how the container supplies dependencies.

### 16.2. A Present JAR Is Not Guaranteed to Be Loaded

With multiple classloaders, a class may load from the parent/container rather than an artifact's JAR. This matters most when deploying an external WAR onto a standalone Tomcat install.

Therefore, release evidence should combine:

1. Dependency graph.
2. Archive contents.
3. Runtime class origin / Tomcat server version.
4. Artifact checksum and image digest.

## 17. Checking Tomcat and Boot Versions at Runtime

At runtime, you can log minimal version metadata at startup:

~~~java
package com.example.orders.diagnostics;

import org.apache.catalina.util.ServerInfo;
import org.springframework.boot.SpringBootVersion;

public final class RuntimeVersions {
    private RuntimeVersions() { }

    public static void logSummary() {
        System.out.println(
            "Spring Boot version: " + SpringBootVersion.getVersion()
        );
        System.out.println(
            "Tomcat server info: " + ServerInfo.getServerInfo()
        );
    }
}
~~~

Invoke from an appropriate startup hook; `System.out` keeps the example simple, whereas production should use structured logging and release metadata.

### 17.1. What Does `ServerInfo` Answer?

It identifies the version of the loaded Tomcat core classes. Yet it **does not prove all Tomcat modules share that version**, nor guarantee the deployed artifact wasn't altered elsewhere.

Audit dependency trees and packaged archives to verify every module.

### 17.2. Class Origin When Suspecting Another JAR Took Precedence

~~~java
import java.security.CodeSource;
import org.apache.catalina.util.ServerInfo;

Class<?> type = ServerInfo.class;
CodeSource source = type.getProtectionDomain().getCodeSource();

System.out.println("Loader: " + type.getClassLoader());
System.out.println("CodeSource: " +
        (source == null ? "<none>" : source.getLocation()));
~~~

`CodeSource` may be null or a nested-JAR URL. Never blindly convert every URL to `java.io.File`, especially under the Spring Boot launcher.

### 17.3. Never Expose Unprotected Version Diagnostics Publicly

Framework/container version strings help attackers fingerprint targets. Keep version details in internal startup logs, release inventories, or authenticated/network-restricted admin endpoints; avoid returning exact Tomcat patches in public HTTP responses.

## 18. Handling a Tomcat CVE in a Spring Boot App

When a Tomcat security advisory drops, never bump a random version line in the POM. Clarify:

1. Which module/feature is affected: HTTP parsing, WebSocket, JSP, TLS, request handling...?
2. Which versions are vulnerable and which patch fixes it per official advisory?
3. Does the system actually use or expose that attack vector?
4. Does a newer supported Spring Boot patch on your branch already bundle the fixed Tomcat?
5. If not, does a **compatible same-branch Tomcat patch** exist for a temporary override?
6. Are resolved, packaged, and running Tomcat versions verified after the change?
7. Do regression tests, rollback plans, and an owner exist?

**A scanner flagging a vulnerable dependency does not prove exploitability**, nor is it an excuse to ignore the CVE. Evaluate reachability, configuration, and official advisories together.

### 18.1. Priority Order

~~~mermaid
flowchart TD
    Alert["Tomcat CVE/advisory"]
    Impact{"Is the system impacted?"}
    BootPatch{"Does a supported Boot patch include the fix?"}
    Upgrade["Upgrade Spring Boot patch"]
    TomcatPatch{"Does a compatible Tomcat patch exist?"}
    Override["Controlled override"]
    Mitigate["Mitigation per advisory"]
    Validate["Dependency graph + artifact + regression"]
    Release["Deploy and monitor"]

    Alert --> Impact
    Impact -->|"No, with evidence"| Release
    Impact -->|"Yes or unclear"| BootPatch
    BootPatch -->|"Yes"| Upgrade
    BootPatch -->|"No"| TomcatPatch
    TomcatPatch -->|"Yes"| Override
    TomcatPatch -->|"No"| Mitigate
    Upgrade --> Validate
    Override --> Validate
    Mitigate --> Validate
    Validate --> Release
~~~

Prefer upgrading to a **supported Spring Boot patch** over swapping individual Tomcat JARs, because the Boot BOM represents an ecosystem-tested library combination.

### 18.2. Overrides Should Be Strictly Bounded

When an override is unavoidable, record:

- Reason, advisory ID, and target patch.
- Current Spring Boot release and why full Boot upgrade waits.
- List of impacted Tomcat modules.
- Compatibility boundaries and tests run.
- Owner, review date, and plan to drop the override.
- Rollback target and trigger conditions.

A temporary override must never turn into a forgotten multi-year version pin.

### 18.3. Mitigation Does Not Replace a Patch

If an advisory offers a mitigation like disabling a feature or blocking a request pattern, apply it for emergency relief where viable. Still, document it clearly as a mitigation and track the patched upgrade rather than marking the binary patched.

## 19. Why Not Bump `tomcat-embed-core` Alone?

A security scanner may report only **`tomcat-embed-core`**, yet the application carries sibling embedded Tomcat modules:

~~~text
tomcat-embed-core       -> PATCH_FIXED
tomcat-embed-websocket  -> PATCH_OLD
tomcat-embed-jasper     -> PATCH_OLD
tomcat-embed-el         -> PATCH_OLD
~~~

Labels are illustrative. Updating `core` while leaving sibling modules behind can cause **`NoSuchMethodError`**, startup failures, WebSocket/JSP errors, or internal API clashes when those features run.

### 19.1. Aligning Versions

1. List all resolved Tomcat artifacts.
2. Cross-check modules packaged in the runtime archive.
3. Identify which dependency management source governs each version.
4. Move all needed modules to the compatible patch per policy.
5. Test HTTP, WebSocket, JSP/EL if used.
6. Test sessions, TLS, JNDI, startup/shutdown, logging, and monitoring.
7. Re-scan the actual runtime artifact for the CVE.

Because Tomcat shares internal classes across modules of a release, patching `core` alone **never proves** the stack stays compatible.

### 19.2. Do Not Pull Unused Modules Just to Align Versions

If the app never uses JSP, do not add Jasper just to make every Tomcat module share a version number. Alignment means **all present and required modules** stay compatible—not installing every Tomcat artifact on Earth.

## 20. Compatibility Across Spring Boot, Tomcat, and Servlet API

| Common Branch Combination | Boundary to Understand |
|---|---|
| Spring Boot 2.x + Tomcat 9.x | Servlet types use `javax.servlet` |
| Spring Boot 3.x + Tomcat 10.1.x | Jakarta Servlet types use `jakarta.servlet` |
| Spring Boot 4.x + Tomcat 11.x | Jakarta Servlet continues with newer Servlet spec/APIs |
| Spring MVC/Security | `DispatcherServlet`, filters, and API versions must align |
| JSP/WebSocket | Jasper, EL, and WebSocket modules must follow the same release strategy |

This is a **major-release overview**, not a detailed minor-version support matrix. Pick target patches from your current Spring Boot release docs.

### 20.1. Bumping Tomcat Major Alone Does Not Migrate the App

Example Boot 2.x code:

~~~java
import javax.servlet.http.HttpServletRequest;
~~~

You cannot simply swap Tomcat to 10.1 expecting the framework, Servlet filters, web fragments, and third-party libraries to adopt `jakarta.servlet` automatically.

Plan a coordinated upgrade of Spring Boot/Spring Framework, source code, JSP/EL, metadata, and supporting libraries.

### 20.2. Java SE `javax` Does Not Automatically Change

`javax.sql.DataSource`, `javax.naming.InitialContext`, and `javax.net.ssl` are Java SE APIs; never mechanically rename them to `jakarta` during a Servlet stack migration.

## 21. Embedded JAR vs. External Tomcat WAR: Who Manages the Version?

This distinction demands total clarity.

**Executable JAR with embedded Tomcat:** Tomcat modules sit in the application's runtime dependency graph and executable archive; the app's Spring Boot dependency management controls the version.

**WAR deployed on external Tomcat:** the Tomcat server is pre-installed in the target environment. The Tomcat version serving requests comes from the **external Tomcat installation/base image**, not necessarily from any `TOMCAT_VERSION` dependency inside the WAR.

### 21.1. Maven WARs Typically Mark Tomcat `provided`

~~~xml
<packaging>war</packaging>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-tomcat</artifactId>
        <scope>provided</scope>
    </dependency>
</dependencies>
~~~

Illustrative fragment for a Servlet app targeting an external container. Scope and starter layout must fit your actual Spring Boot release and packaging.

### 21.2. `SpringBootServletInitializer` Entry Point

~~~java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.web.servlet.support.SpringBootServletInitializer;

@SpringBootApplication
public class OrdersApplication extends SpringBootServletInitializer {

    @Override
    protected SpringApplicationBuilder configure(
            SpringApplicationBuilder application) {
        return application.sources(OrdersApplication.class);
    }

    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
~~~

This standard pattern lets a WAR bootstrap Spring Boot inside a compatible Servlet container. It does not guarantee any arbitrary external Tomcat runs the WAR; **Servlet/JDK/Boot versions** must still match.

### 21.3. Overriding the BOM Does Not Patch External Servers

If Tomcat runs from `/opt/tomcat` or a standalone Tomcat image, changing `tomcat.version` in the WAR's `pom.xml` **does not reinstall the external Tomcat binary**.

To patch external Tomcat, upgrade the external container installation/image and verify live `ServerInfo`/runtime.

### 21.4. Executable WARs Have Another Nuance

A Spring Boot executable WAR can store provided libraries in a separate packaged folder to self-execute when needed. Yet when deploying that WAR onto external Tomcat, the external server supplies Tomcat APIs.

Audits must record **which run mode the WAR uses** before attributing version ownership.

## 22. Docker Images and Version Drift

~~~mermaid
flowchart LR
    Git["Git commit"] --> Build["CI build + dependency resolution"]
    Build --> JAR["Executable JAR/WAR"]
    JAR --> Image["Container image + digest"]
    Image --> Registry["Registry"]
    Registry --> Runtime["Deployed process"]
    Build --> SBOM["SBOM/dependency inventory"]
    Runtime --> Evidence["Running version evidence"]
    SBOM --> Evidence
~~~

If a Dockerfile runs **`java -jar app.jar`**, embedded Tomcat comes from the executable artifact. The base image mainly supplies JDK/OS and lacks an external Tomcat.

If a Dockerfile starts from a **Tomcat server image** and `COPY`s a WAR into `webapps`, the Tomcat version comes from that external base image.

### 22.1. Sources of Drift

- CI deploys a stale artifact after source edits.
- Mutable image tags.
- Deploy job points to a prior digest.
- One node skipped rollout.
- CI build profile differs from local.
- WAR deployed onto a Tomcat server differing from the tested environment.
- Registry artifact checksum differs from the freshly built file.

### 22.2. Recording Release Metadata for Audits

~~~text
service: orders
git_commit: <git-sha>
spring_boot_version: <resolved-version>
tomcat_modules: <resolved-manifest>
artifact_sha256: <checksum>
container_image_digest: <digest>
runtime_mode: embedded-jar | executable-war | external-tomcat-war
deployed_at: <timestamp-with-timezone>
~~~

This is an inventory template, not a built-in Spring Boot/Tomcat endpoint. Restrict access and avoid exposing sensitive metadata unnecessarily.

## 23. Reproducible Builds and Dependency Locking

Version management has two goals: an **accurate** policy-compliant dependency graph and **reproducible** tested artifacts.

### 23.1. Avoid Uncontrolled Dynamic Versions

Selectors unsuitable for strict release audits:

~~~text
LATEST
RELEASE
10.1.+
arbitrary version ranges without locks/policies
~~~

Building the exact same commit at two different times can resolve different versions.

### 23.2. Sources to Pin

- Spring Boot parent/BOM/plugin versions.
- Any Tomcat override version.
- Gradle plugins/version catalogs/lockfiles where appropriate.
- Maven/Gradle build tool/JDK versions.
- Container image digests.
- Artifact checksums and dependency inventories.

### 23.3. SBOMs and Runtime Verification Complement Each Other

An SBOM records what was packaged; runtime verification confirms what the **live process** loads. For external Tomcat, security inventories must cover the container/server installation as well as WAR dependencies.

## 24. Features Requiring Regression Testing After Changing a Tomcat Patch

A newer Tomcat patch can change input parsing, security defaults, or framework interactions. Pick tests matching features your app actually uses:

| Component | Critical Checks |
|---|---|
| HTTP Connector | URL/header/cookie parsing, keep-alive, timeouts |
| HTTP/2 | TLS/ALPN, request streams, proxy interoperability |
| TLS | Certificate chains, security config |
| Servlet | Mapping, filters, async, multipart uploads |
| Spring Security | Auth/session/cookie flows, roles |
| `HttpSession` | Timeout, expiration, serialization if needed |
| JSP/EL | JSP compilation, taglibs, expression evaluation |
| WebSocket | Handshake, close/reconnect, idle timeouts |
| JNDI/JDBC | DataSource lookup, pool borrow/return, transactions |
| Reverse proxy | Forwarded scheme/host, redirect URLs |
| Logging/JMX | Access logs, MBeans, startup errors |
| Lifecycle | Startup, readiness, graceful shutdown |

Skip JSP tests if the app uses no JSP, yet clearly know which paths are **truly in scope**.

### 24.1. Health `UP` Does Not Guarantee Every Feature Works

A health endpoint can return 200 even when:

- WebSocket upgrades are broken.
- JSP taglibs fail lookup.
- Spring Security Filters are misregistered.
- Session failover breaks on node failure.
- A customizer calls an incompatible internal Tomcat API.

Run smoke/integration tests across real workflows.

### 24.2. Embedded Config Differs from External `server.xml`

Spring Boot configures embedded Tomcat via properties/customizers. Dropping an external `server.xml` into a Boot project has no automatic effect. On version upgrades, verify any internal APIs touched by customizers.

### 24.3. Measuring Performance Impact

Compare new vs. old under identical workloads: HTTP RPS, p95/p99, 4xx/5xx, JVM CPU/GC, Connector threads, and JDBC pool metrics. Even a CVE patch must prove it introduces no major performance regression.

## 25. Safe Spring Boot Patch Upgrade Process

1. Record current Spring Boot release, Tomcat core, and resolved modules.
2. Read release notes and advisories for the target Boot patch.
3. Verify JDK/Maven/Gradle/plugin compatibility.
4. Update parent/BOM/plugin per project conventions.
5. Evaluate removing old Tomcat overrides once the new BOM bundles the fix.
6. Re-resolve the graph and diff against baseline.
7. Build the executable artifact/WAR via standard pipeline.
8. Inspect Tomcat JARs inside the artifact and runtime metadata.
9. Test HTTP, authentication, sessions, JNDI/JDBC.
10. Test JSP/WebSocket/TLS/HTTP2 if used.
11. Deploy to staging matching production topology.
12. Compare latency, error rates, resource usage, and startup.
13. Roll out in node batches behind health gates.
14. Record image digest/sha256, version inventory, and sign-off.

### 25.1. Minimize Simultaneous Changes

When patching Tomcat for security, avoid bundling JDK major bumps, database schema changes, session store swaps, or auth changes unless mandatory. If changes must ship together, widen regression testing and document scope explicitly.

### 25.2. Session Compatibility During Rolling Deployments

Two concurrent Spring Boot releases may exchange `HttpSession` objects via replication/shared stores. The BOM aligns library versions, yet **cannot guarantee application objects deserialize cleanly across two WAR/JAR versions**. Use versioned DTOs, migrations, or drain plans.

## 26. Emergency Tomcat Patch Overrides

When a team decides to override before upgrading Boot:

### 26.1. Record Decision and Expiry

~~~text
Current Boot release:
Current Tomcat modules/versions:
Affected CVE/advisory:
Fixed Tomcat version in compatible branch:
Reason Boot upgrade is deferred:
Testing plan:
Override owner and review date:
Rollback artifact:
~~~

### 26.2. Pick the Right Mechanism for Your Build Tool

- Maven Boot parent: managed `tomcat.version` property where supported.
- Maven BOM import: explicit local `dependencyManagement` entries.
- Gradle with `dependency-management` plugin: plugin-supported property override.
- Gradle-native BOM: Gradle `constraints`/platform alignment.

Never assume a Maven-style property override works across every Gradle platform setup.

### 26.3. Verification Steps

~~~text
1. Effective POM / Gradle dependencyInsight
2. Resolved core/websocket/jasper/el versions
3. Packaged artifact entries
4. Running ServerInfo / class origins
5. Servlet/auth/session functional tests
6. JSP/WebSocket if used
7. Load and operational tests
8. Security scanner confirms exact artifact
~~~

### 26.4. Remove the Override on Time

Once a newer Boot patch bundles the fix, revert to BOM-managed defaults to minimize divergence. Never let temporary overrides linger across release trains forgotten.

## 27. Rollbacks Have Limits

Rolling back a Tomcat bump typically redeploys the prior artifact/image, yet still requires checking:

- Are database schemas and migrations backward-compatible?
- Is session serialization compatible between newer and older builds?
- Do LBs/proxies drain and shift traffic cleanly?
- Did the JDK runtime change in the same release?
- Is the old artifact/image still retained immutably?
- Are readiness and business flows retested post-rollback?

### 27.1. Rollout Stop Conditions

~~~text
IF readiness FAIL:
    halt

IF p95 / 5xx exceed approved quality gates:
    halt, investigate, rollback if needed

IF session continuity or critical WebSocket/JSP workflows FAIL:
    halt even if basic health returns 200

IF all gates PASS over sufficient observation window:
    continue rollout
~~~

Thresholds must follow product SLOs rather than a single global constant.

### 27.2. Not All State Is Reversible

A newer version may write session objects or database records under schemas unreadable by the older version. Reverting binaries does not restore incompatible data; plan migrations and compatibility windows upfront.

## 28. Multi-Module Maven and Where to Place Dependency Management

A repository might contain:

~~~text
company-parent/
  pom.xml
  orders-api/
    pom.xml
  orders-domain/
    pom.xml
  orders-integration/
    pom.xml
~~~

An **Aggregator POM** listing modules is not automatically the **parent POM** those modules inherit from. Properties placed in an aggregator do not appear in the effective model of modules lacking a parent relationship.

### 28.1. Centralize Policy

- Declare Spring Boot parent/BOM version in one place.
- Maintain one explicit policy for Tomcat overrides.
- Prevent child modules from independently pinning differing embedded Tomcat versions.
- Treat the runtime graph of the module producing the executable artifact as primary proof.

### 28.2. Domain Modules Should Not Carry Tomcat

A pure business library like `orders-domain` has no need to depend on `tomcat-embed-core`. Embedded servers belong in the web/application module, minimizing transitive conflicts.

### 28.3. Corporate Parents Must Manage Build Plugins Separately

Importing a BOM does not inherit Maven plugin defaults from the Boot parent. Pin and manage `spring-boot-maven-plugin` and compiler/build plugins explicitly per project conventions.

## 29. Case Study: Scanner Still Flags Old Tomcat

Suppose a project set the desired `tomcat.version` property yet the scanner continues reporting vulnerable Tomcat.

### 29.1. Common Causes

1. Maven consumer **only imports the BOM**, so a consumer property fails to override imported managed versions.
2. A submodule declares an explicit Tomcat version.
3. Corporate parent or Gradle constraints take higher precedence.
4. CI reused a cached old artifact.
5. Image tag/digest still points to an older release.
6. WAR runs inside an unpatched external Tomcat.
7. Scanner flagged test-scoped artifacts excluded from deployed runtime.
8. Another dependency JAR sits in a secondary packaging path.

### 29.2. Diagnostic Sequence

~~~text
Source declarations
    -> Effective dependency management
    -> Resolved runtime tree
    -> Packaged artifact entries
    -> Container image digest
    -> Running Tomcat ServerInfo / CodeSource
~~~

Never dismiss a finding just because a source POM changed; pinpoint the exact component/version used by **actual runtime**.

### 29.3. Completion Evidence

Resolved versions, archive checksum, runtime confirmation, clean scan on the exact artifact, and regression tests provide far stronger engineering proof than a screenshot of a property line.

## 30. Case Study: WebSocket Breaks After Upgrading Core

An app uses Spring WebSocket on embedded Tomcat. The team bumped `tomcat-embed-core` to a new patch while leaving `tomcat-embed-websocket` on the old version.

### 30.1. Symptoms

- Spring Boot starts normally.
- HTTP REST tests pass.
- WebSocket handshake/upgrade fails or throws errors when sending messages.
- Stack traces show method/class/linkage errors.

### 30.2. Investigation

1. Inspect all embedded Tomcat modules on `runtimeClasspath`.
2. Compare `core`, `websocket`, Jasper/EL versions where present.
3. Inspect which JARs live in the archive.
4. Inspect stack traces, `CodeSource`, and Tomcat `ServerInfo`.
5. Align all modules to a supported compatible version.
6. Test WebSocket handshake, messaging, timeouts, and reconnects.
7. Test HTTP auth/session and startup.
8. Watch for a newer Spring Boot patch so the override can be removed.

### 30.3. Takeaway

Dependency management works only when overrides preserve compatible combinations. Never treat passing REST endpoints as proof that every Tomcat library shares the right version.

## 31. Practice A — Finding the Tomcat Version Managed by the Spring Boot Parent

**Goal:** distinguish managed version from resolved version in a Maven Spring Boot app using embedded Tomcat.

### 31.1. Preparation

An authorized test Maven Spring Boot Servlet web project inheriting a supported Spring Boot parent with the web starter and building on a matching JDK.

### 31.2. Steps

1. Record the Spring Boot parent version from `pom.xml`.
2. Inspect effective POM to view `dependencyManagement` and properties.
3. Use `mvn dependency:tree` to locate all `org.apache.tomcat.embed` artifacts.
4. Record resolved versions of `core`/`websocket` and any present modules.
5. Build the app's executable artifact.
6. Use the JDK `jar` tool to inspect Tomcat JAR entries inside the archive.
7. Start the staging app and inspect `ServerInfo`.
8. Compare the three sources: **managed**, **resolved**, **packaged/running**.
9. Document results and analyze any discrepancy.

Reference commands:

~~~bash
mvn help:effective-pom -Doutput=target/effective-pom.xml
mvn dependency:tree -Dincludes=org.apache.tomcat.embed
mvn package
jar --list --file target/orders-api.jar
~~~

`orders-api.jar` is an example filename; real outputs may carry versions/classifiers or plugin-configured names.

### 31.3. Results Table

| Source | Tomcat Core Version | WebSocket | Jasper/EL if Present | Notes |
|---|---|---|---|---|
| Boot BOM/parent | Fill actual | Fill actual | Fill actual | Managed |
| Maven resolved graph | Fill actual | Fill actual | Fill actual | Selected |
| Executable artifact | Fill actual | Fill actual | Fill actual | Packaged |
| Running JVM | Fill actual | Via code origin | Via code origin | Actual |

### 31.4. Bonus Exercise: Property Override

In staging, choose an **approved, compatible, same-branch** patch. Under a matching Boot parent, set the managed Tomcat version property and re-resolve.

Verify:

- Did the property actually alter the effective graph?
- Did all Tomcat modules update together?
- Does the archive contain the new JAR versions?
- Does the app start and pass HTTP tests?
- Do WebSocket/JSP features still run if used?

**Never deploy this experimental override to production without going through security/support review.**

## 32. Practice B — Comparing Maven Parent and Imported BOM

**Goal:** observe how property overrides behave differently across the two Maven approaches.

### 32.1. Project A: Inheriting the Boot Parent

~~~text
pom.xml
  parent = spring-boot-starter-parent
  dependencies = spring-boot-starter-web
  optional tomcat.version override
~~~

Run `dependency:tree` before and after changing the property in a project verified to support property overrides.

### 32.2. Project B: Corporate Parent + Imported Boot BOM

~~~text
pom.xml
  parent = company-parent
  dependencyManagement import = spring-boot-dependencies
  dependencies = spring-boot-starter-web
  local property tomcat.version
~~~

In Project B, setting a property in the consumer POM does not necessarily override versions managed by the imported BOM. Inspect effective POM and `dependency:tree`.

Then add **explicit local `dependencyManagement`** entries for the Tomcat artifacts to align and observe the graph change.

### 32.3. Questions to Explain

- Why can both projects behave differently despite identical property names?
- How do `dependencyManagement` and direct dependency versions differ in scope?
- When importing two BOMs, how do you verify which version wins?
- Is separate build plugin configuration needed when using an imported BOM?
- When should you upgrade Boot rather than overriding Tomcat?

### 32.4. PASS Criteria

Explain the **version source**, identify the selected artifacts, and stop treating an unverified property declaration as CVE remediation evidence.

## 33. Practice C — Gradle `dependencyInsight` and Constraints

**Goal:** examine Gradle dependency resolution under both BOM approaches.

### 33.1. Project Using the `dependency-management` Plugin

1. Record Boot plugin version.
2. Confirm `io.spring.dependency-management` is applied.
3. Record the imported BOM version.
4. Run `dependencyInsight` for `tomcat-embed-core`.
5. In staging, test the plugin-supported managed property override.
6. Re-run `dependencyInsight` and compare resolved versions.

### 33.2. Project Using Native `platform`

1. Confirm the `dependencies` block imports the Spring Boot BOM via `platform`.
2. Run `dependencyInsight` to inspect the selected version's source.
3. Test a **controlled constraint** for a compatible Tomcat patch.
4. Confirm whether it wins or yields to another constraint.
5. Do not assume Spring `dependency-management` extra properties work under native `platform`.

~~~bash
./gradlew dependencies --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency tomcat-embed-core \
  --configuration runtimeClasspath
~~~

Unix shell shown; on Windows use the Gradle wrapper batch script and matching syntax.

### 33.3. What to Record in Your Report

- Requested version.
- Selected version.
- Selection reason/constraint.
- Final core/websocket/Jasper/EL versions.
- Post-build archive contents.
- Integration tests covering container features in use.

## 34. Practice D — Proving a CVE Patch on the Exact Runtime

Hypothetical scenario: the team receives an advisory affecting an embedded Tomcat version inside a Spring Boot app.

### 34.1. Procedure

1. Verify the original advisory and fixed patch.
2. Inspect the current dependency graph and determine embedded vs. external Tomcat.
3. Check whether a newer Boot patch includes the fixed Tomcat.
4. Choose Boot upgrade or compatible patch override per policy.
5. Rebuild and record the artifact checksum.
6. Generate SBOM/dependency inventory if supported by the pipeline.
7. Read `ServerInfo`/runtime class origin.
8. Run tests: startup, HTTP, auth/session, JSP/WebSocket if used.
9. Compare baseline vs. post-change errors, latency, and resources.
10. Deploy staging/canary, archive evidence, and close the ticket per workflow.

### 34.2. Control Case: External WAR

If an app builds a WAR with Tomcat `provided` and runs inside an unpatched external Tomcat server, bumping the WAR's Spring Boot BOM does not update the Tomcat server binary.

**The lab passes only** when the true runtime owner is identified and the component actually executing is updated.

### 34.3. Do Not Treat Scanners as Infallible Oracles

Scanners can produce false positives or flag dependencies absent from the runtime path. Conversely, a scanner pointed only at a WAR misses an unpatched external Tomcat installation.

Base conclusions on advisory + software inventory + actual runtime evidence + regression tests, never a single scanner job badge alone.

## 35. Version Management Troubleshooting Matrix

| Symptom | Possible Causes | First Check |
|---|---|---|
| `pom.xml` has new `tomcat.version` yet resolved stays old | BOM import only, or another management source | Effective POM, `dependency:tree` |
| Gradle `ext` property fails to change Tomcat | Using native `platform` instead of `dependency-management` plugin | `dependencyInsight`, `platform`/constraints |
| Core updated, WebSocket fails | Skewed Tomcat module versions | Resolved graph, archive, stack trace |
| JSP compilation fails after update | Incompatible Jasper/EL/JSP versions | Runtime modules, taglibs, JSP tests |
| `javax.servlet`/`jakarta.servlet` errors | Boot/Tomcat major mismatch or legacy library | Servlet namespace, support matrix |
| Scanner still flags CVE | Stale artifact/image, wrong runtime, transitive JAR | Image digest, SBOM, `ServerInfo` |
| WAR on external Tomcat remains vulnerable | External container unpatched | External Tomcat installation version |
| CI and IDE resolve different versions | Profiles/convention plugins/lockfiles | CI effective graph |
| Health passes yet logins fail | Session/Auth behavior regression | Cookies, filters, session metrics |
| Only production fails | JDK/OS/image/proxy/features differ from staging | Environment inventory |
| `NoSuchMethodError` after override | Library binary mismatch | `CodeSource`, all Tomcat modules |
| Boot major bump breaks app startup | Incomplete Java/Servlet/Jakarta migration | Boot migration guide, imports, filters |
| One node runs an old Tomcat patch | Incomplete rollout/wrong image pin | Per-node version inventory |
| Rollback fails to restore sessions | Incompatible session schema/data | Serialization/persistence plan |

### 35.1. Short Investigation Sequence

1. Classify whether the fault lies in **dependency resolution**, **packaging**, or **runtime compatibility**.
2. Confirm embedded vs. external mode.
3. Print all Tomcat module versions and their version sources.
4. Compare archive/image against running runtime.
5. Run integration tests for the failing feature.
6. Fix at the proper version-control point.
7. Re-run the pipeline and archive evidence.

Never scatter Tomcat JARs directly across multiple folders "to be safe," as that creates classloader conflicts.

## 36. Production Checklist for Spring Boot/Tomcat Dependency Management

- [ ] Clearly identified runtime: embedded executable JAR, executable WAR, or external Tomcat WAR.
- [ ] Standardized on a supported Spring Boot release train as baseline.
- [ ] Spring Boot parent/BOM/plugin versions pinned cleanly.
- [ ] Embedded Tomcat modules cannot drift across mismatched versions unintentionally.
- [ ] Never pinning `core` alone while leaving active WebSocket/Jasper/EL behind.
- [ ] Distinguished Maven parent property overrides vs. Maven imported BOM overrides.
- [ ] Distinguished Gradle `dependency-management` properties vs. Gradle-native `platform`.
- [ ] No unpinned dynamic versions without locking policies.
- [ ] Maven effective POM or Gradle `dependencyInsight` archived as evidence.
- [ ] Runtime dependency graph verified inside official CI builds.
- [ ] Built JAR/WAR archive holds expected modules and versions.
- [ ] Runtime `ServerInfo` and class origins verified where needed.
- [ ] Artifact checksums and container image digests are immutable.
- [ ] External Tomcat/base images audited separately for WAR deployments.
- [ ] Security advisories evaluated against real components and affected versions.
- [ ] Spring Boot patch upgrades preferred over manual Tomcat overrides where feasible.
- [ ] Any overrides record owner, rationale, expiry/review date, and removal plan.
- [ ] Boot/Tomcat/JDK/Servlet support matrix respected.
- [ ] Never mixing incompatible `javax.servlet` and `jakarta.servlet`.
- [ ] Spring Security, JSP/EL, WebSocket, and Connectors tested if used.
- [ ] Sessions/JNDI/TLS/proxies/logging/monitoring tested proportional to impact.
- [ ] Staging mirrors production topology and configuration.
- [ ] Captured pre-upgrade baseline of p95/p99/5xx/resources.
- [ ] Canary/rolling rollouts use readiness and functional gates.
- [ ] Session continuity tested across mixed-version rolling windows.
- [ ] Rollback artifacts/images and data compatibility plans exist.
- [ ] Never closing security tickets solely on a source property edit.
- [ ] SBOM/dependency inventory and final runtime evidence archived.
- [ ] No out-of-scope build/QA/publish actions executed outside workflow boundaries.

## 37. Summary

Managing **Tomcat versions via Spring Boot dependency management** goes far beyond editing a version string in a POM or `build.gradle`. You must understand four sequential layers:

~~~text
Spring Boot release / BOM
          |
          v
Maven/Gradle resolved dependency graph
          |
          v
Executable JAR/WAR or external Tomcat installation
          |
          v
JVM runtime loading actual Tomcat modules
~~~

Key principles to remember:

1. **Prefer Spring Boot-managed Tomcat** because the BOM/parent curates a compatible library set; avoid pinning `core`, `websocket`, Jasper, and EL on divergent patches.
2. **Maven parent and imported BOMs handle property overrides differently.** Specifically, consumer POM properties do not automatically override imported BOM versions.
3. **Gradle's `dependency-management` plugin and native `platform` resolve differently.** Inspect `runtimeClasspath`/`dependencyInsight` instead of guessing.
4. **Upgrading Spring Boot patches is usually the safest update path** when the desired Tomcat security fix is included. Emergency overrides must stay within the compatible branch, be tested, and carry an expiry date.
5. **Embedded Tomcat and external Tomcat have different runtime owners.** Changing a WAR's BOM cannot patch an external Tomcat server.
6. **Declared source versions differ from running versions.** Cross-check effective graphs, archive contents, image digests, and runtime `ServerInfo`.
7. **Regression tests prove upgrade safety**, especially across Servlets, security/sessions, WebSockets, JSP/EL, JNDI, TLS, logging, and HTTP Connectors.

A Spring Boot/Tomcat release has sound version management only when operations can **trace the Tomcat version source, prove which modules are packaged and loaded, and present test evidence that the new version both resolves risk and preserves production service quality**.
