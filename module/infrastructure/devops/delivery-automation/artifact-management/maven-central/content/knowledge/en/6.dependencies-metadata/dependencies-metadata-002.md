# Role of Scope, Optional, and Exclusions in POM

When a JVM project uses Maven, the `pom.xml` file does more than just tell Maven **which libraries to download**. The POM also describes **at which stage a library is needed**, **which dependencies are allowed to propagate to consuming projects**, and **which dependency branches are excluded during resolution**. Three commonly used mechanisms are `<scope>`, `<optional>`, and `<exclusions>`.

This is part of the *distribution contract* when publishing a library to Maven Central. If a library is released with an incorrect POM, users may receive too many JARs, lack required runtime libraries, encounter version conflicts, or struggle to audit the provenance of pulled artifacts. Therefore, metadata must be designed alongside the API and the build, signing, publishing, and release verification workflow.

This lesson belongs to the **Dependencies and Metadata** chapter, progressing from the transitive dependency model to Maven's execution rules, then applying them to a multi-feature JVM library and an application consuming that library.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish direct dependencies, transitive dependencies, and effective scopes in a project.
2. Determine when to choose `compile`, `runtime`, `provided`, `test`, `system`, and `import`.
3. Use the transitivity rules table to predict which dependencies will appear on the consumer's classpath.
4. Understand why `optional=true` still allows the publishing project to use the library, yet does not automatically pass that library to consumers.
5. Write `<exclusions>` on the exact dependency bringing in an unwanted artifact and recognize other remaining paths.
6. Distinguish `scope`, `optional`, and `exclusions` from `dependencyManagement` and version selection rules.
7. Verify POM changes using `mvn dependency:tree`, the effective POM, builds, and tests.
8. Evaluate metadata before publishing a library to Maven Central so that users receive the intended dependency graph.

## 2. A Dependency in a POM Is a Relationship with Metadata

Consider a hypothetical library `dev.example:report-sdk:1.0.0`. It uses a logging API in its core, optionally supports JSON, has a Servlet adapter, and uses a test framework for testing.

```mermaid
flowchart TD
    SDK["report-sdk (publisher)"]
    LOG["logging-api<br/>used in main code"]
    JSON["json-parser<br/>only for JSON feature"]
    SERVLET["servlet-api<br/>provided by container"]
    TEST["test-framework<br/>only used during testing"]
    APP["reporting-app (consumer)"]
    SDK -->|"compile"| LOG
    SDK -->|"compile, optional=true"| JSON
    SDK -->|"provided"| SERVLET
    SDK -->|"test"| TEST
    APP -->|"depends on report-sdk"| SDK
```

The author of `report-sdk` needs to ask: When the `reporting-app` application adds a dependency on the SDK, what should it receive **automatically**, and what must the application **declare itself**?

- `logging-api` is a necessary part of the SDK core, so it is usually propagated to consumers.
- `json-parser` is only needed when the consumer enables the JSON feature; it can be declared optional so consumers can choose.
- `servlet-api` is already provided by the servlet container; the SDK needs it at compile time, but should not force every consumer to automatically download it at runtime.
- `test-framework` only serves the SDK's own tests, not the consumer's runtime components.

All of these relationships reside inside `<dependencies>` in the POM, but Maven interprets them differently based on the metadata fields.

A typical dependency:

```xml
<dependency>
  <groupId>org.slf4j</groupId>
  <artifactId>slf4j-api</artifactId>
  <version>2.0.13</version>
  <scope>compile</scope>
  <optional>false</optional>
</dependency>
```

Here, `groupId`, `artifactId`, and `version` identify the artifact; `scope` and `optional` govern the classpath and transitivity. `<exclusions>`, if present, sit inside this dependency to adjust the **dependency subtree beneath the declared artifact**.

## 3. Scope: At Which Stage Is the Library Needed?

**Scope** helps Maven decide when to place an artifact on the classpath and how to propagate its transitive dependencies. The default scope when `<scope>` is omitted is `compile`.

| Scope | Within the Declaring Project | Propagated to Other Projects? | Typical Scenario |
| --- | --- | --- | --- |
| `compile` | Present on compile, runtime, and test classpaths | Yes; scope may still be adjusted across dependency branches | API or library needed by main code |
| `runtime` | Present at runtime and test; not on the regular compile classpath | Yes, according to transitivity rules | JDBC driver, implementation loaded at runtime |
| `provided` | Present during compile and test; not placed on the runtime classpath by Maven | Not propagated as a direct dependency of the publishing library | Servlet API, API provided by the container or environment |
| `test` | Only for compiling/running tests | Not propagated to consumers | JUnit, AssertJ, test data generation libraries |
| `system` | Uses a file at `systemPath` on the machine, not resolved by Maven from a repository | Unsuitable for sharing libraries via repositories | Historical/special cases; should be avoided |
| `import` | Valid only with `<type>pom</type>` dependencies inside `<dependencyManagement>` | Imports version lists/constraints from a BOM; produces no runtime JAR | Managing a synchronized set of versions |

Three concepts must be distinguished: **used for compilation**, **present at runtime**, and **propagated to library users**. A dependency can participate in the publisher's compile step without automatically appearing on the consumer's runtime classpath.

### 3.1. Compile

`compile` is the default choice. Main source code (`src/main/java`) uses the library to compile and/or run the application.

```xml
<dependency>
  <groupId>org.slf4j</groupId>
  <artifactId>slf4j-api</artifactId>
  <version>2.0.13</version>
</dependency>
```

Omitting the scope is equivalent to `<scope>compile</scope>`. If the `report-sdk` library publishes this dependency in its POM with `compile`, Maven consumers typically receive it transitively. This is a reasonable choice for APIs that the SDK uses regularly, though each added dependency also increases the surface area that must be managed for compatibility, licensing, and security.

### 3.2. Runtime

`runtime` is used when a project does not need the dependency to compile main source code, but needs it while the application runs. For example, a JDBC driver loaded via `DriverManager` or the SPI mechanism.

```xml
<dependency>
  <groupId>org.postgresql</groupId>
  <artifactId>postgresql</artifactId>
  <version>42.7.3</version>
  <scope>runtime</scope>
</dependency>
```

In an application using the standard JDBC API, code can compile without importing driver-specific classes, yet when connecting to the database an appropriate driver is needed. Conversely, if source code **directly imports** a class that only exists in that library, `runtime` should not be used by default: Maven may report missing classes during compilation.

For **general-purpose libraries** published to Central, one should not force every consumer to receive a driver for an optional feature; in such cases, choose a separate module or `optional`. Scope decisions must reflect actual requirements, not merely the library category name.

### 3.3. Provided

`provided` is similar to `compile` in the current project during compile and test stages, but assumes the dependency will be supplied by the runtime environment.

```xml
<dependency>
  <groupId>jakarta.servlet</groupId>
  <artifactId>jakarta.servlet-api</artifactId>
  <version>6.0.0</version>
  <scope>provided</scope>
</dependency>
```

A suitable servlet container can provide the Servlet API at runtime. If running the SDK in a regular Java application without a servlet container, `provided` **does not conjure up the missing library**; the application may have to declare or provide the corresponding library.

A common mistake is setting `provided` just to shrink the release package size when the actual application has no source supplying the dependency. The typical result is a `ClassNotFoundException` or `NoClassDefFoundError` at runtime.

### 3.4. Test

`test` serves unit tests, integration tests, or code under `src/test`:

```xml
<dependency>
  <groupId>org.junit.jupiter</groupId>
  <artifactId>junit-jupiter</artifactId>
  <version>5.10.2</version>
  <scope>test</scope>
</dependency>
```

Consumers of `report-sdk` do not need to automatically download JUnit just because the SDK uses JUnit for testing. However, if a consumer application's tests directly use an API from JUnit, the application must declare JUnit in its own POM.

### 3.5. System and Import

`system` points to a JAR at a local path via `<systemPath>`. Maven does not download that JAR from Maven Central, making the build dependent on the developer's machine and hard to reproduce on CI. Libraries that need to be shared should be placed in an appropriate/internal repository and use standard scopes. Avoid using `system` in POMs prepared for public release.

`import` is a special case:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>dev.example</groupId>
      <artifactId>company-bom</artifactId>
      <version>3.0.0</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
```

`company-bom` in the example is a hypothetical coordinate. A BOM brings dependency management rules into the POM, not a direct JAR onto the runtime classpath. `import` is only applicable in the exact `dependencyManagement` position with `type=pom`.

## 4. How Is the Scope of a Transitive Dependency Calculated?

Suppose application A declares library B, and B in turn declares library C. The final scope of C in A is calculated from the scope A uses for B and the scope B uses for C.

The table below summarizes Maven's standard rules for common scopes. The **row** is the scope of dependency B directly declared by project A; the **column** is the scope of C in B's POM. A dash means C is not included along that path.

| B in A \ C in B | `compile` | `provided` | `runtime` | `test` |
| --- | --- | --- | --- | --- |
| `compile` | `compile` | — | `runtime` | — |
| `provided` | `provided` | — | `provided` | — |
| `runtime` | `runtime` | — | `runtime` | — |
| `test` | `test` | — | `test` | — |

Reading examples:

- **A → B (compile), B → C (compile):** A receives C with scope `compile`.
- **A → B (compile), B → C (runtime):** A receives C with scope `runtime`.
- **A → B (compile), B → C (provided):** A does not receive C via branch B.
- **A → B (runtime), B → C (compile):** A receives C with scope `runtime`.
- **A → B (test), B → C (compile):** A receives C with scope `test`.

```mermaid
flowchart LR
    A["Application A"] -->|"B: compile"| B["Library B"]
    B -->|"C: runtime"| C["Library C"]
    C --> R["In A: runtime"]
    B -.->|"D: provided — not propagated"| D["Library D"]
```

**Subtle point:** "Provided does not propagate" describes a dependency marked `provided` by the publisher and how consumers receive the publisher. In the table, if **A proactively declares B with scope provided**, B's `compile` and `runtime` dependencies can still appear in A with scope `provided`. The two statements refer to two different positions along the path, so there is no contradiction.

The table allows predictions before running Maven. However, the actual dependency graph is also affected by `optional`, `exclusions`, mediation when multiple versions appear together, BOMs, profiles, and the final selected version. Verify with the project's actual dependency tree.

## 5. Optional: Features Only Needed by Some Consumers

`<optional>true</optional>` is declared **in the POM of the library needing the dependency**, meaning: the library uses that dependency in certain cases, but Maven does not automatically propagate that dependency to projects depending on the library.

Suppose `report-sdk` has two report export paths:

- Plain text export: no JSON library needed.
- JSON export: requires `jackson-databind`.

Instead of forcing every application to download Jackson, the SDK can declare:

```xml
<!-- In report-sdk's POM -->
<dependency>
  <groupId>com.fasterxml.jackson.core</groupId>
  <artifactId>jackson-databind</artifactId>
  <version>2.17.2</version>
  <optional>true</optional>
</dependency>
```

When **building `report-sdk` itself**, this dependency remains available under the default `compile` scope. `optional=true` does not make Jackson disappear from the SDK's own compile, test, or runtime. It adjusts the **propagation of the dependency to consumers**.

A consumer application using only the plain text feature:

```xml
<dependency>
  <groupId>dev.example</groupId>
  <artifactId>report-sdk</artifactId>
  <version>1.0.0</version>
</dependency>
```

Here `dev.example:report-sdk:1.0.0` is a hypothetical artifact used for analysis. Because Jackson is optional in the SDK POM, it is not automatically pulled into the consumer via the `report-sdk` branch alone.

An application that **needs** the JSON feature declares it explicitly:

```xml
<dependencies>
  <dependency>
    <groupId>dev.example</groupId>
    <artifactId>report-sdk</artifactId>
    <version>1.0.0</version>
  </dependency>

  <dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
    <version>2.17.2</version>
  </dependency>
</dependencies>
```

```mermaid
flowchart TD
    A["consumer application"] --> S["report-sdk"]
    S -. "jackson-databind: optional=true<br/>not auto-propagated" .-> J["jackson-databind"]
    A -->|"explicitly added when JSON is needed"| J
```

### 5.1. Three Things Not to Infer from Optional

1. **Optional does not create an on-demand download mechanism.** Maven does not wait until the JSON method is called to download the library. If the consumer needs that feature, it must supply the dependency.
2. **Optional does not guarantee the artifact is completely absent.** If the consumer or another library declares Jackson via another path, Jackson can still appear on the classpath.
3. **Optional does not guarantee API compatibility when the library is missing.** If a public class unconditionally references Jackson types, users can encounter compile, linkage, or class-loading errors without Jackson, even if they do not use the JSON functionality. The API design must clearly separate the optional part and documentation must guide consumers.

A better long-term design solution than `optional` is sometimes splitting into `report-core`, `report-json`, and `report-servlet`. Then each artifact has a POM accurately reflecting the module's responsibility. Use optional when splitting modules is not yet suitable and clear feature boundaries can be defined.

### 5.2. Multi-Level Optional Propagation

Suppose:

```text
app
  -> report-sdk
       -> jackson-databind (optional=true)
```

The application does not receive Jackson from this branch. If `app` also depends on `other-sdk` and `other-sdk` brings Jackson with `compile`, Jackson still appears:

```text
app
  +- report-sdk
  |    \- jackson-databind (optional; does not propagate automatically)
  \- other-sdk
       \- jackson-databind (compile; can propagate)
```

Thus "optional" is information about a **specific relationship** in the publisher's POM; it is not a project-wide ban on the artifact.

## 6. Exclusions: Removing an Artifact on a Specific Dependency Branch

`<exclusions>` is written **inside a `<dependency>`** to remove an unwanted artifact from the entire transitive subtree beneath that dependency.

Suppose the `billing-app` application needs `legacy-client`. The POM of `legacy-client` declares `transport-core`, and `transport-core` in turn requires `obsolete-logging`. The development team confirms that current functionality does not use `obsolete-logging` and has a suitable alternative.

```text
billing-app
  \- legacy-client
       \- transport-core
            \- obsolete-logging   <-- needs to be excluded from the legacy-client branch
```

In the POM of **billing-app**:

```xml
<dependency>
  <groupId>dev.example</groupId>
  <artifactId>legacy-client</artifactId>
  <version>1.0.0</version>
  <exclusions>
    <exclusion>
      <groupId>dev.example</groupId>
      <artifactId>obsolete-logging</artifactId>
    </exclusion>
  </exclusions>
</dependency>
```

All `dev.example` GAVs in this scenario are hypothetical. Even though `obsolete-logging` sits deep under `transport-core`, the exclusion is attached to the **`legacy-client` dependency that billing-app directly declares**. There is no need to modify `transport-core`'s POM or ask the publisher of `legacy-client` to release a new version just to perform a local exclusion.

### 6.1. Why Is an Exclusion Not "Project-Wide Removal"?

Suppose the application has another dependency `audit-client` and this branch also requires `obsolete-logging`:

```mermaid
flowchart TD
    A["billing-app"]
    B["legacy-client"]
    C["transport-core"]
    D["audit-client"]
    E["obsolete-logging"]
    A -->|"exclusion: obsolete-logging"| B
    B --> C
    C -. "blocked branch" .-> E
    A --> D
    D -->|"another path still exists"| E
```

An exclusion on `legacy-client` does not block the path through `audit-client`. Because Maven designs exclusions per dependency, removing an artifact completely requires finding and handling **every branch that brings it in**. If a policy requirement is "this artifact must not be on the classpath," the Maven Enforcer Plugin with the `bannedDependencies` rule can be used to fail the pipeline when the banned dependency appears.

### 6.2. When Should and Shouldn't Exclusions Be Used?

Exclusions are useful when:

- A library brings in a dependency unused in the application's scenario.
- A branch pulls in an artifact prohibited by project policy.
- A legacy library brings a conflicting dependency and the application already has a compatible replacement.
- There is a need to trim unnecessary dependency surface and it has been confirmed via testing.

Do not exclude simply to make the tree shorter, or when you have not verified whether the SDK uses classes from the removed artifact. If runtime still needs it, errors may surface only on a rarely tested code path.

**Exclusion does not select an alternative version.** If the goal is to use `common-lib:2.0` instead of `common-lib:1.0`, inspect mediation or version management. After excluding a branch, it may be necessary to declare the replacement dependency explicitly and run compatibility tests. Simply removing an artifact does not create equivalent functionality.

### 6.3. Syntax Limitations

Typically, an exclusion specifies `groupId` and `artifactId`:

```xml
<exclusion>
  <groupId>dev.example</groupId>
  <artifactId>obsolete-logging</artifactId>
</exclusion>
```

Do not treat `<exclusions>` as a tool to pick a specific **version**. Exclusions target an artifact by `groupId:artifactId` within a branch; versions should be managed by Maven's other version selection mechanisms.

## 7. Comparing Scope, Optional, and Exclusions

| Mechanism | Who Declares It | Main Purpose | Scope of Impact | Question to Answer |
| --- | --- | --- | --- | --- |
| `scope` | Project with the dependency | Governs classpath and transitivity by build stage | Dependency relationship; propagates through the graph | "Is the library used at compile, runtime, or test time?" |
| `optional` | POM owner of the library with optional features | Does not automatically pass that dependency to consumers | Relationship from publisher to optional dependency | "Does every SDK user need this library?" |
| `exclusions` | Project declaring the dependency carrying the unwanted branch | Blocks an artifact in a specific transitive branch | Subtree beneath the edge declaring the exclusion | "Who pulls this artifact in and can that branch be cut?" |
| `dependencyManagement` | Project/parent/BOM | Manages versions and certain metadata when a dependency appears | Active management rules in the project | "When this dependency is used, which configuration should be chosen?" |

A situational mnemonic: `scope` is the stage/moment of use; `optional` is a choice left by the publisher for the consumer; `exclusions` is a consumer's decision to block a branch. They can appear together but do not replace one another.

## 8. Combining Mechanisms in One POM

The following example is the `<dependencies>` section of the hypothetical library `dev.example:report-sdk:1.0.0`. Artifacts under group `dev.example` are hypothetical; other GAVs serve as examples, not recommendations of the latest versions.

```xml
<dependencies>
  <!-- Required for library core, propagated to consumers -->
  <dependency>
    <groupId>org.slf4j</groupId>
    <artifactId>slf4j-api</artifactId>
    <version>2.0.13</version>
    <scope>compile</scope>
  </dependency>

  <!-- Only needed for JSON export feature -->
  <dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
    <version>2.17.2</version>
    <optional>true</optional>
  </dependency>

  <!-- Container provides Servlet API -->
  <dependency>
    <groupId>jakarta.servlet</groupId>
    <artifactId>jakarta.servlet-api</artifactId>
    <version>6.0.0</version>
    <scope>provided</scope>
  </dependency>

  <!-- Only used for unit tests -->
  <dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.10.2</version>
    <scope>test</scope>
  </dependency>

  <!-- External adapter; exclude an unused branch -->
  <dependency>
    <groupId>dev.example</groupId>
    <artifactId>old-transport</artifactId>
    <version>1.2.0</version>
    <exclusions>
      <exclusion>
        <groupId>dev.example</groupId>
        <artifactId>obsolete-logging</artifactId>
      </exclusion>
    </exclusions>
  </dependency>
</dependencies>
```

This is a **metadata illustration template**, not a complete immediately buildable POM, as it contains hypothetical artifacts. Scope/optional choices in real projects must be grounded in the library's actual API and code.

Predicting the case where a consumer declares `report-sdk` with the default scope:

| Artifact in Publisher POM | Available for Publisher Compile/Test? | Consumer Automatically Receives via `report-sdk`? |
| --- | --- | --- |
| `slf4j-api` — `compile` | Yes | Normally yes |
| `jackson-databind` — `compile`, `optional=true` | Yes | Not from this branch |
| `jakarta.servlet-api` — `provided` | Yes at compile/test | Not from this branch |
| `junit-jupiter` — `test` | Yes at test | Not from this branch |
| `old-transport` — `compile` | Yes | Normally yes, along with valid transitive dependencies |
| `obsolete-logging` — excluded under `old-transport` | Not via the excluded `old-transport` branch | Not via that branch; may still appear from another branch |

Do not conclude the consumer **only** has the artifacts above: the consumer may declare additional dependencies itself or receive the same artifact from another library. This predicts the effect of **one POM branch**, while the final outcome requires running Maven resolution.

## 9. How Do Scope and Optional Differ from dependencyManagement?

`<dependencyManagement>` is typically used to unify versions across multiple modules or define default choices for dependencies. An entry here **does not itself add the artifact to the dependency set**.

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.slf4j</groupId>
      <artifactId>slf4j-api</artifactId>
      <version>2.0.13</version>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>org.slf4j</groupId>
    <artifactId>slf4j-api</artifactId>
  </dependency>
</dependencies>
```

It is the `<dependencies>` section that creates the direct dependency relationship; the version is taken from the active dependency management.

If two SDKs require the same artifact with different versions, Maven also has the **nearest definition** rule to pick the version along the shortest path; if depths are equal, the earlier-declared branch typically wins. Dependency management can apply managed configuration to dependencies that already appear in the graph. Distinguish:

- **Version resolution**: choosing which version of an artifact when a conflict occurs.
- **Limiting classpath/transitivity**: scope.
- **Letting consumers choose features**: optional.
- **Cutting an unwanted artifact branch**: exclusions.

Even after selecting a version via dependency management, binary compatibility must still be tested. Metadata does not prove that libraries actually work compatibly together.

## 10. Verifying Changes with Maven

Before changing the POM, run commands in the project directory containing `pom.xml` and record the initial state:

```bash
mvn -B dependency:tree
mvn -B help:effective-pom -Doutput=target/effective-pom.xml
```

The first command displays the artifact tree resolved by Maven; the latter displays the POM after combining parent, profiles, and management rules. When changing `scope`, `optional`, or `exclusions`, these two outputs complement each other.

### 10.1. Inspecting the Exact Branch

For example, finding what pulls in Jackson:

```bash
mvn dependency:tree -Dincludes=com.fasterxml.jackson.core:jackson-databind
```

If the library does not appear, do not conclude it is unused in any environment. The dependency may have been made optional/excluded, invalid in the scope being resolved, located in another module, or downloaded separately by another plugin/build tool.

### 10.2. Comparing Classpaths by Scope

```bash
mvn dependency:tree -Dscope=compile
mvn dependency:tree -Dscope=runtime
mvn dependency:tree -Dscope=test
```

This is a scope filter requested by the goal/plugin, not a guarantee that every line in the output literally says `compile`, `runtime`, or `test`. In particular, the runtime classpath can include applicable compile dependencies.

### 10.3. Checking Direct and Transitive Dependencies

```bash
mvn dependency:analyze
```

`dependency:analyze` can warn about dependencies used by code but not directly declared, or dependencies declared yet not seen used in bytecode by the tool. However, reflection, SPI, annotation processing, and certain dynamic loading mechanisms can make analysis incomplete. Do not automatically delete dependencies based solely on "unused declared" results.

### 10.4. Testing After Editing Metadata

```bash
mvn -B clean verify
```

After editing a library's POM, create a clean consumer project, declare the exact GAV of the test release, and run at least one test that actually exercises functionality related to the dependency. A successful build by the publisher alone does not prove the consumer receives all required dependencies.

When testing an unreleased build, you can install it into local Maven via `mvn install` and point the consumer test to the appropriate snapshot/internal version. When verifying a build **published to Central**, test in an environment that does not accidentally reuse the artifact you just installed locally.

## 11. Real-World Scenarios: Missing Libraries at Deployment

**Scenario A — SDK runs on author's machine, but consumer fails on JSON**

On the author's machine, the SDK has Jackson because the POM declares `optional=true`. An application using the SDK adds only `report-sdk`, then calls the JSON export feature and fails when loading Jackson classes.

Analysis: optional does not propagate Jackson to consumers. A consumer wanting the JSON feature needs to declare Jackson or use a `report-json` artifact if the SDK is split into modules. The publisher must document the required dependency and compatible versions in the feature documentation.

**Scenario B — Web app passes tests, but deployment fails on Servlet API**

The SDK uses the Servlet API with `provided` scope. Tests on the developer machine have the dependency, yet the new runtime environment lacks a suitable servlet container/API.

Analysis: Maven did exactly what the POM requested; the assumption "the environment supplies the dependency" did not match actual deployment. The right API must be supplied at runtime or the scope/module must be redesigned appropriately. Do not fix it by switching all dependencies to `compile` if doing so causes API conflicts for servlet container users.

**Scenario C — Exclusion causes missing class at runtime**

Applying an `obsolete-logging` exclusion from `legacy-client` makes the tree shorter and compilation still passes, but a client code path calls a class in the removed artifact.

Analysis: the developer cut a dependency that the code actually needs. Remove the exclusion, upgrade the client, or add a replacement component with appropriate API/compatibility, then run integration tests.

**Scenario D — Exclusion declared, yet artifact remains**

The tree also has branch `audit-client → obsolete-logging`. The exclusion only applies to the `legacy-client` branch.

Analysis: trace every path from the root; if policy requires the artifact to be absent, handle all related branches and use CI checks to detect reappearance.

## 12. Relationship to the POM Published to Maven Central

When uploading a JVM library to Maven Central, the POM is published alongside the JAR. Consumers typically fetch the **published POM** to learn transitive dependencies. Maven Central is an artifact and metadata distribution repository; it does not automatically infer which library should be `optional` or which dependency should be excluded.

Before releasing a version:

1. **Check GAV and version.** The POM accompanying the artifact must describe the exact version being released.
2. **Review public dependencies.** Do the libraries the publisher needs at compile/runtime have appropriate scopes? Does any dependency accidentally propagate too many SDKs/drivers/frameworks to consumers?
3. **Verify optional features.** If a dependency is marked optional, can consumers without it still use the core functionality? Does documentation clearly explain how to enable the feature?
4. **Audit provided/test.** Are there false assumptions about containers, or are test frameworks leaking into users' runtimes?
5. **Evaluate exclusions.** Is there sufficient runtime evidence for removing the artifact? Are there other paths still pulling that artifact in?
6. **Check other metadata.** A POM ready for publishing also needs project info, license, developers, and SCM per Maven Central requirements; these fields serve provenance traceability and publisher accountability.
7. **Consumer testing.** Build another project using only the packaged artifact + POM, exercising core and optional features.
8. **Verify the live release.** After signing, uploading, and publishing via the Central Publisher Portal, re-download the POM/JAR for that exact GAV from the public repository and run `dependency:tree` in a clean consumer.

For example, a small change from `compile` to `optional=true` can be a **compatibility-breaking behavior change**, even if the SDK's Java API does not change: consumers that previously relied on the transitive dependency can stop building or running. Versioning policy, change announcements, and testing must be considered before release.

Do not silently edit the POM of an already published release version. If scope/optional/exclusions must be changed after discovering an error, fix it and release a **new version** per Maven Central's immutability rules.

## 13. Workflow for Choosing the Right Mechanism for a Dependency

```mermaid
flowchart TD
    S["Evaluate a dependency in the POM"] --> Q1{"Main code needs it directly?"}
    Q1 -->|"Only for tests"| T["test"]
    Q1 -->|"Needed at compile time"| Q2{"Runtime already provided by container?"}
    Q1 -->|"Only needed at runtime"| R["runtime"]
    Q2 -->|"Yes, guaranteed"| P["provided"]
    Q2 -->|"No"| C["compile"]
    C --> Q3{"Do all consumers need this feature?"}
    R --> Q3
    Q3 -->|"No"| O["optional=true or split module"]
    Q3 -->|"Yes"| N["Keep normal transitivity"]
    N --> Q4{"Transitive branch brings unwanted artifact?"}
    O --> Q4
    Q4 -->|"Yes, verified safe"| E["exclusions on the dependency carrying the branch"]
    Q4 -->|"No"| V["Check tree, consumer, tests"]
    E --> V
    T --> V
    P --> V
```

This diagram is only a decision guide. Combined cases exist—for instance, a `runtime` dependency can also be `optional=true`, or a `compile` dependency can carry `exclusions`. The ultimate rule remains accurately reflecting how the code behaves and what consumers expect.

## 14. Practice Exercise: Predicting the Dependency Tree Before Running Maven

The `warehouse-app` project declares the hypothetical SDK `dev.example:shipment-sdk:2.0.0` with `compile` scope. The SDK's POM describes:

| Dependency in SDK | Scope | Optional | Notes |
| --- | --- | --- | --- |
| `common-model:1.4.0` | `compile` | false | API used for core |
| `postgresql-driver:1.0.0` | `runtime` | false | Driver in simulated exercise |
| `json-codec:2.0.0` | `compile` | true | Only for JSON export |
| `servlet-api:6.0.0` | `provided` | false | Container-supplied |
| `test-helpers:1.0.0` | `test` | false | SDK tests |
| `legacy-bridge:3.0.0` | `compile` | false | Pulls in `old-parser:0.9.0` |

`warehouse-app` adds an `old-parser` exclusion to the `shipment-sdk` dependency and has not declared the JSON codec directly. All GAVs in this exercise are hypothetical.

**Questions:**

1. Which dependencies can be propagated from `shipment-sdk` to `warehouse-app` without considering other paths?
2. Is `json-codec` automatically added to the app by Maven via this branch? If the app needs JSON export, what must be done?
3. What scope will `postgresql-driver` have in `warehouse-app`?
4. Why are `servlet-api` and `test-helpers` not propagated along this branch?
5. Does excluding `old-parser` remove `legacy-bridge`, or only block `old-parser`?
6. If another `audit-sdk` also requires `old-parser`, has the exclusion on `shipment-sdk` completely eliminated `old-parser`?
7. If `warehouse-app` directly uses `common-model` types, should it declare a direct dependency?
8. Propose two Maven commands and a testing approach to confirm your hypothesis.

**Reference Answers:**

| Question | Analysis |
| --- | --- |
| 1 | Along this branch, `common-model` and `legacy-bridge` with `compile`, `postgresql-driver` with `runtime`; `old-parser` is blocked by the exclusion. |
| 2 | No. The app must explicitly declare `json-codec` (or the appropriate feature module) when using JSON functionality. |
| 3 | `runtime`, because `shipment-sdk` in the app is `compile` and the driver in the SDK is `runtime`. |
| 4 | The SDK's `provided` and `test` dependencies do not auto-propagate when the app depends on the SDK with `compile`. |
| 5 | The exclusion targets only the `old-parser` artifact across the entire subtree beneath the declaring dependency; it does not remove `legacy-bridge`. |
| 6 | Not yet. If the `audit-sdk` branch still brings `old-parser`, the artifact can still be resolved. |
| 7 | Declare it directly if the app's source imports classes from `common-model`, so the POM accurately expresses requirements and reduces accidental reliance on the SDK's branch. |
| 8 | Use `mvn dependency:tree`, `mvn help:effective-pom`, then run integration tests on features using the model, driver, and related adapters. |

**Extended Practice:** Create two small Maven modules, `feature-lib` and `consumer-app`. Give `feature-lib` an optional dependency serving a secondary feature. Run `mvn dependency:tree` with `optional=false` and `optional=true` in turn, then explicitly add the dependency in the consumer. Observe the changes in the consumer tree and try invoking the feature when the artifact is missing. If using internal modules, install the test build into the local repository before running the consumer; there is no need to publish publicly just to demonstrate the mechanism.

## 15. Checklist When Reviewing a POM

- [ ] Each dependency has a clear purpose, accurate GAV, and needed version.
- [ ] Scope accurately reflects compile/runtime/test usage and the deployment environment.
- [ ] Non-mandatory SDKs/drivers are not pushed onto every consumer's classpath.
- [ ] Optional dependencies have documentation guiding consumers on how to enable the feature.
- [ ] No public API unintentionally requires classes from an optional dependency without being documented.
- [ ] Every exclusion identifies the path bringing the artifact in and has been tested.
- [ ] Checked for other paths still pulling the excluded artifact.
- [ ] Compared the resolved tree, effective POM, and ran tests after editing metadata.
- [ ] Tested an independent consumer before accepting the release.
- [ ] The POM published to Maven Central reflects the intended behavior and has complete project provenance information.

## 16. References

Official sources to check mechanisms and syntax when applying in Maven:

- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): scope, transitivity table, mediation, dependency management, optional, and excluded dependencies.
- [Apache Maven — Optional Dependencies and Dependency Exclusions](https://maven.apache.org/guides/introduction/introduction-to-optional-and-excludes-dependencies.html): how to mark optional, branch-based exclusions, and why they do not exclude across the entire POM.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html): syntax for declaring `<dependencies>`, `<dependencyManagement>`, `<scope>`, `<optional>`, and `<exclusions>`.
- [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): how to view Maven's resolved output and filter dependencies.
- [Apache Maven Enforcer — Banned Dependencies](https://maven.apache.org/enforcer/enforcer-rules/bannedDependencies.html): configuring policies to block dependencies.
- [Sonatype — Requirements for Publishing](https://central.sonatype.org/publish/requirements/): POM and artifact requirements before publishing to Maven Central.

Examples bearing the `dev.example` namespace were constructed to analyze Maven behavior; they are not actually published libraries. Versions of public libraries are used solely for POM illustration and must be re-verified against the requirements of the target deployment project.
