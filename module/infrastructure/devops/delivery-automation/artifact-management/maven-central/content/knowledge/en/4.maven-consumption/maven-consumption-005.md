# Reading the Dependency Tree to Identify Pulled-In Libraries

In a Java project using Maven, adding one library to `pom.xml` often causes several other libraries to appear on the classpath. This is the **transitive dependencies** mechanism: Maven reads the declared library's POM, continues reading the POMs of dependencies that library needs, and computes the set of artifacts and versions appropriate for each build stage.

Therefore, to evaluate a dependency downloaded from Maven Central, one cannot simply look at the handwritten `<dependency>` list. You must read the **actual dependency tree resolved by Maven**, trace which library pulled in which library, distinguish scopes, identify version conflicts, and assess consequences for the application or JVM library being prepared for distribution.

This lesson belongs to the **Consuming with Maven** chapter, focusing on the `mvn dependency:tree` command and investigation workflow. This topic is also important when publishing a library to Maven Central: the published POM determines part of the dependency graph your library's users will receive.

## 1. Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish direct dependencies from transitive dependencies; explain how Maven collects dependencies from POMs.
2. Run `mvn dependency:tree`, and read line syntax, indentation levels, and scopes.
3. Answer the question "which library pulled artifact X in?" using the path from root to X.
4. Recognize a version selected by Maven after conflict resolution.
5. Explain the effects of `dependencyManagement`, BOMs, `optional`, and `exclusions` on the dependency tree.
6. Export, filter, and compare trees when analyzing runtime errors, upgrading versions, or auditing dependency provenance.

## 2. From Direct Dependencies to Transitive Dependencies

Suppose the `checkout-app` application declares `jackson-databind` for JSON conversion. This artifact itself needs `jackson-core` and `jackson-annotations`. The application declares only one Jackson line directly, yet Maven can bring all three libraries into the resolved dependency set.

```mermaid
flowchart TD
    A["checkout-app<br/>Current project"]
    B["jackson-databind<br/>Declared directly"]
    C["jackson-core<br/>Transitive"]
    D["jackson-annotations<br/>Transitive"]
    E["slf4j-api<br/>Declared directly"]
    A -->|"direct"| B
    A -->|"direct"| E
    B -->|"transitive"| C
    B -->|"transitive"| D
```

| Term | How to Identify | Impact |
| --- | --- | --- |
| **Direct dependency** | Declared in `<dependencies>` of the current project's POM, directly under the root node when printing the tree | The project proactively requests the library |
| **Transitive dependency** | A deeper node, declared by the POM of another dependency | Can affect the classpath, security, licensing, and compatibility |
| **Resolved dependency** | The artifact and version Maven actually selected after evaluating scope, mediation, dependency management, and other rules | This is what the build will use in the corresponding scope |
| **Dependency path** | Chain of edges from the project to an artifact | Explains "who pulled this library in?" |
| **Dependency graph** | Complete relationship structure; the same artifact can have multiple paths | When printing as a tree, Maven may collapse or omit duplicate/conflicting nodes |

The dependency tree is not merely a list of downloaded JAR files. It is the result of Maven **resolving the dependency model** according to metadata from POMs, parent POMs, BOMs, versions, profiles, and active Maven configuration.

## 3. A Runnable Example for Practice

Consider a Maven project with GAV `dev.example:checkout-app:1.0.0` and the following `dependencies` section in `pom.xml`:

```xml
<dependencies>
  <dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
    <version>2.17.2</version>
  </dependency>

  <dependency>
    <groupId>org.slf4j</groupId>
    <artifactId>slf4j-api</artifactId>
    <version>2.0.13</version>
  </dependency>

  <dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.10.2</version>
    <scope>test</scope>
  </dependency>
</dependencies>
```

The coordinates above illustrate specific versions for learning how to read output; they do not imply these are the versions recommended for a new project. On a real project, re-verify versions, Java requirements, known vulnerabilities, and compatibility.

Run in the directory containing `pom.xml`:

```bash
mvn dependency:tree
```

The simplified output below is an **illustration following the typical structure**, with JUnit sub-branches omitted to focus on reading; actual output may differ by plugin, POM, and environment:

```text
[INFO] dev.example:checkout-app:jar:1.0.0
[INFO] +- com.fasterxml.jackson.core:jackson-databind:jar:2.17.2:compile
[INFO] |  +- com.fasterxml.jackson.core:jackson-annotations:jar:2.17.2:compile
[INFO] |  \- com.fasterxml.jackson.core:jackson-core:jar:2.17.2:compile
[INFO] +- org.slf4j:slf4j-api:jar:2.0.13:compile
[INFO] \- org.junit.jupiter:junit-jupiter:jar:5.10.2:test
[INFO]    +- org.junit.jupiter:junit-jupiter-api:jar:5.10.2:test
[INFO]    \- ... (other JUnit branches omitted)
```

**Direct conclusion from the example:** `jackson-core` and `jackson-annotations` do not appear in the list of three dependencies declared by the application, yet appear in the tree because `jackson-databind` requires them. If they have a vulnerability or conflict, the application can still be affected even though the developer did not write them in their POM.

## 4. Reading a Tree Line Accurately

Consider the line:

```text
[INFO] |  \- com.fasterxml.jackson.core:jackson-core:jar:2.17.2:compile
```

It can be broken down as follows:

| Part | Value | Meaning |
| --- | --- | --- |
| Prefix | `[INFO]` | Maven log level; not part of the artifact coordinate |
| Tree characters | `&#124;  \-` | Last child node on this branch; indentation indicates the parent |
| `groupId` | `com.fasterxml.jackson.core` | Namespace of the artifact |
| `artifactId` | `jackson-core` | Artifact name |
| `type` | `jar` | Artifact type |
| `version` | `2.17.2` | Version selected in this result |
| `scope` | `compile` | Effective scope in the analyzed project |

The common format is `groupId:artifactId:type:version:scope`. For artifacts with a classifier, some outputs can include an extra classifier component before the version, such as `groupId:artifactId:jar:tests:version:test`. Do not count colons assuming every artifact always has exactly five fields.

The characters at the start of the line indicate hierarchical relationships:

- `+-`: a child node, followed by at least one sibling at the same level.
- `\-`: the last child node of its parent in the printed tree section.
- `|`: continues drawing the branch of a parent or ancestor level.
- Spaces and indentation: identify the nearest parent node, not based on library names.

For example, `jackson-core` sits one level deeper after `jackson-databind`, so the path is:

```text
checkout-app
  -> jackson-databind
      -> jackson-core
```

Meanwhile, `slf4j-api` starts at the same level as `jackson-databind`, so it is a **direct** dependency of the application.

**Tip when reading long trees:** start from the target artifact name and trace indentation levels upward until reaching the root. Record the entire path. If you copy only the artifact name and version while dropping the path, you will not know who brought it into the project.

## 5. Key Commands When Investigating

`dependency:tree` is a goal of the **Apache Maven Dependency Plugin**. It can be invoked by shorthand name or using the plugin coordinate with a specific version when consistent output across environments is desired.

| Goal | Command |
| --- | --- |
| Print tree for the whole project | `mvn dependency:tree` |
| View only one group/library | `mvn dependency:tree -Dincludes=com.fasterxml.jackson.core:jackson-core` |
| View branches related to a namespace | `mvn dependency:tree -Dincludes=com.fasterxml.jackson.core` |
| Filter by runtime scope | `mvn dependency:tree -Dscope=runtime` |
| Write text output to a file | `mvn dependency:tree -DoutputFile=target/dependency-tree.txt` |
| Export JSON via supporting plugin | `mvn org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree -DoutputType=json -DoutputFile=target/dependency-tree.json` |

Use `-Dincludes` to answer "where did library X come from?" faster in a project with hundreds of artifacts. The filter syntax is `groupId:artifactId:type:version`; trailing components can be omitted, and the filter supports `*` in components. Examples:

```bash
# Find every artifact whose groupId starts with com.fasterxml.jackson
mvn dependency:tree -Dincludes=com.fasterxml.jackson.*

# Focus on Jackson Core: preserves the relevant path
mvn dependency:tree -Dincludes=com.fasterxml.jackson.core:jackson-core

# Cross-check dependencies on the runtime classpath
mvn dependency:tree -Dscope=runtime

# Produce JSON output for another analysis tool
mvn org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree \
  -DoutputType=json \
  -DoutputFile=target/dependency-tree.json
```

The command block above uses Bash-style line continuation syntax; on PowerShell, the JSON command can be written on a single line to avoid line-continuation differences.

**Limitations of filters:** `-Dincludes` lets you view matching branches in the **resolved output**, rather than proving no other version request was dropped during mediation. `-Dscope` filters by the scope Maven resolved in the inspected project; it is not a scan across all repository contents.

With a multi-module project (*multi-module reactor*), you can select a specific module:

```bash
mvn -pl :checkout-app dependency:tree
```

Depending on project structure, dependent modules may need to be built/installed first for full resolution. The `-am` option adds modules required by the selected module, yet at the same time the command may print multiple trees; make sure to identify the exact section rooted at `checkout-app`.

### What About `-Dverbose`?

Some documentation uses `mvn dependency:tree -Dverbose` to also display branches omitted due to duplicates or conflicts. This display capability **depends on the plugin version**: there have been 3.x versions that did not implement verbose mode like the 2.x plugin, even though the parameter appeared in docs for certain versions. Do not treat `-Dverbose` as always complete evidence. To diagnose version selection, rely on the resolved tree, related POMs, `dependencyManagement`, and convergence checking tools; when needing to inspect omitted branches, verify the exact capabilities of the plugin version in use.

## 6. Scope Determines Where a Library Appears

Each dependency has a scope governing the classpath used at compile, runtime, or test time. The scopes appearing in the tree are **scopes after Maven computes transitivity**, which can differ from the scope declared by intermediate libraries.

| Scope | Where Used in the Current Project? | Meaning When Reading the Tree |
| --- | --- | --- |
| `compile` | Compile, runtime, test; default if unspecified | Library typically needed for both building and running the application |
| `runtime` | Runtime and test, not needed directly for compilation | Such as a JDBC driver loaded only at runtime |
| `test` | Compiling and running tests | Usually not distributed as a required dependency of consumers |
| `provided` | Compile and test; runtime environment expected to supply it | Not placed on the Maven-supplied runtime classpath; not propagated like a normal dependency to consumers |
| `system` | Points to a local machine file, not resolved from repository | Requires special care regarding reproducibility; rarely recommended |
| `import` | Only in `dependencyManagement` with POM type | Imports version constraints from a BOM, not a runtime JAR |

Read scope together with **the path**. For instance, if the application depends on `A` with `compile` scope, and `A` depends on `B` with `runtime` scope, then `B` typically appears with `runtime` scope in the application. `test` or `provided` dependencies of `A` do not automatically become runtime dependencies of the application.

```mermaid
flowchart LR
    P["Application P"] -->|"compile"| A["Library A"]
    A -->|"runtime"| B["Driver B"]
    A -. "A's test: not pulled into P" .-> T["Test framework T"]
```

For example, JUnit in `checkout-app` is a direct dependency with `test` scope. It can appear in the default tree for Maven to run tests, yet does not mean consumers of `checkout-app` also need JUnit at runtime.

Not seeing a library when filtering `runtime` can be due to scope, optional, exclusions, or dependency mediation. Check the cause before assuming the library "does not exist."

## 7. Why Can Multiple Branches Request the Same Artifact?

An application may depend on `service-client` and `reporting-adapter`. Both libraries need `common-util` yet ask for different versions. Maven does not simply keep two independent versions for the same artifact on a resolved classpath; it applies **dependency mediation** rules to choose a version matching Maven's policy.

Simulated example:

```text
dev.example:checkout-app:jar:1.0.0
+- dev.example:service-client:jar:1.0.0:compile
|  \- dev.example:common-util:jar:1.0.0:compile
\- dev.example:reporting-adapter:jar:1.0.0:compile
   \- dev.example:connector-core:jar:1.0.0:compile
      \- dev.example:common-util:jar:2.0.0:compile
```

The structure above depicts **two request paths before mediation**. The resulting tree usually shows only the selected version, or annotates omitted branches if the mode/plugin supports it.

- Path 1: `checkout-app → service-client → common-util:1.0.0` has depth 2.
- Path 2: `checkout-app → reporting-adapter → connector-core → common-util:2.0.0` has depth 3.
- Under the **nearest definition** rule, Maven selects `common-util:1.0.0` because it lies closer to the project.
- If two request paths have equal depth, **the path appearing first in dependency declaration order** usually wins.

```mermaid
flowchart TD
    P["checkout-app (root)"]
    A["service-client"]
    B["reporting-adapter"]
    C["connector-core"]
    D1["common-util 1.0<br/>depth 2 — selected"]
    D2["common-util 2.0<br/>depth 3 — omitted by mediation"]
    P --> A
    P --> B
    A --> D1
    B --> C
    C --> D2
```

Pitfall to avoid: a library at a newer version **does not automatically win**; Maven does not "pick the highest version." If `reporting-adapter` calls an API present only in `common-util:2.0.0`, at runtime `NoSuchMethodError` or `NoClassDefFoundError` can occur even though the project still partially compiles.

### Proactively Controlling Versions

If the project needs to select `common-util:2.0.0` after confirming compatibility, it can manage the version in the POM:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>dev.example</groupId>
      <artifactId>common-util</artifactId>
      <version>2.0.0</version>
    </dependency>
  </dependencies>
</dependencyManagement>
```

`dependencyManagement` **manages the version when the artifact is referenced**; it does not itself add a dependency if no branch needs that artifact. An active version management rule in the project's POM can take precedence over mediation of transitive dependencies.

If `checkout-app`'s source code **directly imports classes** from `common-util`, declare it in `<dependencies>`, as this is already a genuine direct dependency. A dependency accidentally pulled through another library can vanish when upgrading the intermediate library.

**Do not force a version just to make the tree look pretty.** After re-selecting a version, run unit/integration tests and check binary compatibility with every library sharing that artifact.

## 8. Role of BOMs and Effective POM

Many projects do not declare versions on individual dependencies because a parent POM or BOM already manages them.

Descriptive example:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>dev.example</groupId>
      <artifactId>platform-bom</artifactId>
      <version>2.1.0</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
```

If the BOM manages `common-util`, Maven consults the managed version when resolving related dependencies. **A BOM import does not appear as a runtime JAR**: it is a source of configuration rules for version selection.

To find which rules are active, you can generate the effective POM:

```bash
mvn help:effective-pom -Doutput=target/effective-pom.xml
```

Read the `<dependencyManagement>` and `<dependencies>` sections in this file to identify versions supplied by the current POM, parent, or BOM. Remember that the effective POM is the **configuration model**; `dependency:tree` is what describes the **resolved dependency set**. Cross-checking both helps explain why Maven picked a different version from what individual intermediate libraries declared.

If the project has multiple profiles, results can vary by active profile. Record the Maven command, module, profile, related `settings.xml`, and Maven/plugin versions when comparing between development and CI environments.

## 9. How Do Optional and Exclusions Change Dependency Propagation?

Not every dependency declared in a library's POM automatically flows onward to applications using that library.

### `optional` Dependencies

Suppose `adapter-api` supports a database through an optional driver. If `adapter-api`'s POM marks the driver with `<optional>true</optional>`, an application using `adapter-api` does not automatically receive that driver.

```xml
<!-- Example inside the adapter-api library's POM -->
<dependency>
  <groupId>dev.example</groupId>
  <artifactId>optional-driver</artifactId>
  <version>1.0.0</version>
  <optional>true</optional>
</dependency>
```

If the application actually needs the driver, it must declare the driver directly. `optional` does not mean the driver "auto-detects when needed"; it is a rule restricting **dependency propagation** to consumers.

### Dependency `exclusions`

Suppose the application uses `legacy-adapter` yet needs to drop the `legacy-logger` library that the adapter pulls in, having confirmed the adapter does not need that branch in current usage:

```xml
<dependency>
  <groupId>dev.example</groupId>
  <artifactId>legacy-adapter</artifactId>
  <version>1.0.0</version>
  <exclusions>
    <exclusion>
      <groupId>dev.example</groupId>
      <artifactId>legacy-logger</artifactId>
    </exclusion>
  </exclusions>
</dependency>
```

The exclusion sits **on the edge** from the application to `legacy-adapter`; it prevents `legacy-logger` from entering along this branch. If another dependency still pulls `legacy-logger` in, that artifact can continue to appear in the tree.

After applying an exclusion, re-run:

```bash
mvn dependency:tree -Dincludes=dev.example:legacy-logger
mvn test
```

If losing the library leaves runtime missing classes, an exclusion can cause errors. Understand the responsibility of the removed library before using exclusion as a quick fix for conflicts.

## 10. Workflow to Trace Back an Unexpectedly Appearing Library

**Scenario:** a pipeline scanner reports artifact `org.example:legacy-codec` requiring inspection. The team does not see that GAV in the application's `pom.xml`. Avoid immediately concluding it is a "spontaneous" artifact or added by Maven Central on its own.

Perform these steps:

1. **Choose the right module and build config.** Run the tree with the same Maven, profiles, JDK, and POMs as CI.
2. **Filter the exact GAV.** Use `mvn dependency:tree -Dincludes=org.example:legacy-codec` to locate branches containing the artifact.
3. **Trace the parents.** Read indentation levels upward from `legacy-codec` to root; record who declared the dependency and at what depth.
4. **Check scope and version.** Distinguish `compile`, `runtime`, `test`; verify whether the resolved version matches the reported version.
5. **Find the version-controlling source.** Cross-check POMs of intermediate libraries, effective POM, BOMs, and dependency management.
6. **Decide on action.** Upgrade the direct dependency, swap the intermediate library, manage a compatible version, or exclude the unneeded branch if there is safety evidence.
7. **Re-run the tree and tests.** Confirm the desired GAV, binary/runtime compatibility, and zero errors.

Simulated output example:

```text
[INFO] dev.example:checkout-app:jar:1.0.0
[INFO] \- dev.example:payment-sdk:jar:4.0.0:compile
[INFO]    \- dev.example:protocol-adapter:jar:2.1.0:compile
[INFO]       \- org.example:legacy-codec:jar:0.9.0:runtime
```

An accurate investigation report can be written:

> `legacy-codec:0.9.0` is pulled in along the path `checkout-app → payment-sdk:4.0.0 → protocol-adapter:2.1.0 → legacy-codec:0.9.0`, with runtime scope in the application. A compatible `payment-sdk`/`protocol-adapter` version must be checked to remove or update this dependency.

Such a report is actionable; writing only the artifact name without the path does not identify the root cause.

## 11. When the Dependency Tree Does Not Explain Everything

`mvn dependency:tree` is very useful yet is not a tool aggregating every library source on the classpath and does not itself verify artifact provenance:

| Symptom | What Needs to Be Added |
| --- | --- |
| Artifact does not show in the tree | Check scope, optional, exclusions, profiles, modules, artifact type, and resolution workflow |
| JAR is inside the application bundle yet not shown as a project dependency | Check packaging plugins, shading, manual copying, or plugin dependencies |
| The same class exists in multiple JARs | Analyze JAR contents, shading, and duplicate-class warnings; a single GAV does not rule out duplicate classes |
| Local machine works yet CI fails | Compare effective POM, settings, mirrors, profiles, snapshots, JDK, and cache |
| One artifact has multiple version request paths | Analyze mediation, dependency management, and run convergence checks |
| Have GAV yet don't know which repository it downloaded from | Check repositories/mirrors in POM/settings and resolution logs; the tree does not print full download source URLs |
| Want to conclude an artifact is safe | Also need CVE data, licenses, provenance, signatures/checksums, and organizational policies |

Two tools can supplement in certain cases:

```bash
# Warns about dependencies used without being directly declared
# or declared yet not detected as used by the tool:
mvn dependency:analyze

# Inspect build rules assembled after inheritance and profiles:
mvn help:effective-pom -Doutput=target/effective-pom.xml
```

`dependency:analyze` relies on bytecode usage analysis and therefore has limitations with reflection, ServiceLoader, annotation processing, or dynamic class loading. Do not delete a dependency solely because the command reports "unused declared" when there is evidence it is needed at runtime.

For complex conflicts, projects can use the **Dependency Convergence** rule of the Maven Enforcer Plugin to detect multiple branches requesting inconsistent versions. This rule provides an extra quality signal and does not replace confirming API/binary compatibility.

## 12. Reading the Tree Before Publishing a Library to Maven Central

If `checkout-app` becomes a reusable library, the published POM will be the input for **consumers'** Maven builds to compute transitive dependencies. Therefore, publishers must evaluate the dependency tree from the perspective of "what extra libraries will users download?":

- Use `compile` for APIs or libraries genuinely needing propagation to consumers, avoiding pointless expansion of dependency surface.
- Choose `provided` if the consuming environment genuinely has the obligation to provide an API/JAR; documentation must state this expectation clearly.
- Only set `optional` when a feature is genuinely optional and consumers can choose not to receive that dependency.
- Check version alignment/BOMs to reduce the risk of multiple branches bringing different versions.
- Avoid putting test-only dependencies into the library's runtime dependencies.
- Archive the resolved tree or JSON in the release CI as reference data when changing versions.

Maven Central stores and distributes artifacts/POMs published by publishers; POM info determines the dependency edges consumers' tools will use. However, the resolved tree also depends on the consumer's root POM, BOM, profiles, and rules. Therefore, **one cannot guarantee every consumer will use the exact same versions as in the author project's tree**.

To verify a release, create a small consumer, declare the published GAV, run `mvn dependency:tree`, and then test critical features. That confirms both artifact downloadability from the repository and the actual dependency graph users receive.

## 13. Practice Exercise: Identifying Who Pulls a Library into the Project

**Prompt:** A simulated project `inventory-service` has direct dependencies `catalog-sdk:2.0.0` and `report-sdk:3.0.0`. The output below is a diagram of **request paths** before Maven picks the final version:

```text
dev.example:inventory-service:jar:1.0.0
+- dev.example:catalog-sdk:jar:2.0.0:compile
|  \- dev.example:common-model:jar:1.4.0:compile
\- dev.example:report-sdk:jar:3.0.0:compile
   \- dev.example:common-model:jar:2.0.0:compile
```

Answer the following:

1. How many direct dependencies are there? Which library is a transitive dependency?
2. How many paths go from root to `common-model`? What is the depth of each path?
3. Without dependency management or a direct declaration for `common-model`, which version is selected under Maven's rules? Why?
4. If the declaration order of `catalog-sdk` and `report-sdk` in the POM is swapped, could the result change?
5. If `inventory-service` source code imports classes from `common-model`, what should change in the POM to accurately express the dependency relationship?
6. After managing `common-model:2.0.0`, what must be checked before accepting the release?

**Reference Answers:**

| Question | Expected Answer |
| --- | --- |
| 1 | Two direct dependencies: `catalog-sdk` and `report-sdk`. `common-model` is transitive. |
| 2 | Two paths; each path has depth 2, passing through one SDK. |
| 3 | `common-model:1.4.0` is selected because both paths have equal depth and `catalog-sdk` is declared first. |
| 4 | Possibly: when paths have equal depth and no higher-priority rule applies, the path declared first wins. |
| 5 | Declare `common-model` as a direct dependency with a compatibility-verified version, or use the version from an appropriate `dependencyManagement`. |
| 6 | Test thoroughly to ensure both SDKs work with `common-model:2.0.0`; evaluate API/binary compatibility. |

**Extended Exercise:** Create a real Maven project with Jackson Databind, print the full tree, and answer: which Jackson artifacts are added transitively; what scope do they have; are their versions consistent? Then export JSON, compare with text, and write a short investigation report containing GAVs, dependency paths, and test results.

## 14. Checklist for Reading the Dependency Tree Before Merging or Releasing

- [ ] Run on the exact module, profile, and Maven/plugin versions used by CI.
- [ ] Identify direct dependencies, transitive dependencies, and paths to critical libraries.
- [ ] Check resolved versions and potentially conflicting libraries.
- [ ] Distinguish `compile`, `runtime`, `test`, and `provided` before evaluating the classpath.
- [ ] Cross-check BOMs, parents, and `dependencyManagement` if a version differs from expectations.
- [ ] Explain every significant exclusion/optional setting and re-check after changes.
- [ ] Test the application in an appropriate environment, especially after upgrading versions.
- [ ] Archive GAV evidence, dependency paths, and CI results for the release.

## 15. Official References

- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism): transitive dependencies, mediation, scope, dependency management, optional, exclusions.
- [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): `includes`, `excludes`, `scope`, `outputFile`, `outputType` parameters.
- [Apache Maven Dependency Plugin — Tree Output Formats](https://maven.apache.org/plugins/maven-dependency-plugin/examples/tree-mojo.html): how to export DOT, GraphML, TGF, and JSON.
- [Apache Maven Dependency Plugin — Usage](https://maven.apache.org/plugins/maven-dependency-plugin/usage.html): how to run goals and read the resolved dependency tree.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html): how to declare dependencies, dependency management, and POM structure.
- [Apache Maven Enforcer Plugin — Dependency Convergence](https://maven.apache.org/enforcer/enforcer-rules/dependencyConvergence.html): detecting non-convergent version requests.

GAV examples under `dev.example`, `org.example` and simulated trees serve solely to explain dependency relationships. When applying to a real project, substitute real coordinates and read the Maven output generated by your own project.
