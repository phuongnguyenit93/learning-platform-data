# Inspecting the POM and Dependency List Before Use

Finding an artifact on Maven Central is only the first step when bringing a JVM library into an application. Before adding `groupId:artifactId:version` to a project, developers must read the **published POM** to learn what the library is, who maintains it, which license applies, and which dependencies it declares. Next, you must inspect the **resolved dependency graph** inside your own application, because the list in the POM and the JARs actually appearing on the compile/runtime classpath can differ.

This lesson belongs to the **Artifact Lookup** section of consuming and publishing JVM libraries on Maven Central. Inspecting the POM and dependencies helps choose the right GAV, evaluate provenance, and spot API changes or compatibility risks before integrating Maven, Gradle, and CI/CD.

After this lesson, you will be able to:

- Locate the exact artifact version on Central Search, open, and read the release's POM.
- Distinguish direct dependencies, transitive dependencies, `dependencyManagement`, `parent`, BOM, `scope`, `optional`, and `exclusions`.
- Use Maven or Gradle to determine which dependencies are actually selected and explain why versions were chosen.
- Make library adoption decisions based on coordinates, license, source project, compatibility, and inspected dependency tree.

## 1. What Does the POM Tell You, and What Needs Further Verification?

The **POM (Project Object Model)** is an XML file describing a Maven artifact. For a JVM library published on Central, the POM is metadata build tools use to understand coordinates and process dependencies.

| Information source | Questions it answers | Limitations |
| --- | --- | --- |
| Artifact page on [Central Search](https://central.sonatype.com) | Does the artifact exist, which versions, coordinates, and links are published? | The UI may abbreviate POM content or not reflect every build-time choice. |
| `*.pom` file of the exact version | What did the publisher declare: coordinates, parent POM, metadata, dependencies, scope, optional, exclusions? | Does not directly show full inheritance, BOMs, or resolution outcomes in a consuming project. |
| Effective POM of the **project being built** | After inheritance, profiles, and version management config, what is the application's effective POM? | Does not replace checking the library's own original published POM separately. |
| Application's Maven/Gradle dependency tree | Which artifacts and versions are actually selected for each configuration/classpath? | Insufficient on its own to conclude the library is safe or compatible at runtime. |
| Evidence on release, license, source code, and security checks | Is there sufficient basis to trust provenance and accept risks? | Self-published metadata must be cross-checked against trustworthy sources. |

Therefore, **“the POM declares X”** and **“the application actually loads X at runtime”** are two distinct conclusions requiring two different checks.

## 2. Finding the Exact POM of an Artifact on Maven Central

A Maven dependency typically has **GAV** coordinates:

```text
groupId:artifactId:version
org.slf4j:jul-to-slf4j:2.0.16
```

This is a real artifact used as an example in this lesson: [`org.slf4j:jul-to-slf4j:2.0.16` on Central](https://central.sonatype.com/artifact/org.slf4j/jul-to-slf4j/2.0.16). The example pins version `2.0.16` so steps are repeatable; when adopting in a real project, evaluate an appropriate version yourself.

Steps on Central Search:

1. Open `https://central.sonatype.com`; search for `org.slf4j:jul-to-slf4j`.
2. Select the exact `groupId`, `artifactId`, and **version**; do not take details from a different version.
3. Review the overview, license, links to project/SCM, and **Maven POM File**.
4. Cross-check the POM content against the exact version's file stored in the repository.

Under Maven repository layout, the path is constructed by replacing dots in `groupId` with `/`:

```text
Repository:
https://repo.maven.apache.org/maven2/

GAV:
org.slf4j:jul-to-slf4j:2.0.16

POM:
org/slf4j/jul-to-slf4j/2.0.16/jul-to-slf4j-2.0.16.pom

JAR:
org/slf4j/jul-to-slf4j/2.0.16/jul-to-slf4j-2.0.16.jar
```

You can download the POM file from the command line in a dedicated working directory:

```bash
curl -fL -o jul-to-slf4j-2.0.16.pom \
  https://repo.maven.apache.org/maven2/org/slf4j/jul-to-slf4j/2.0.16/jul-to-slf4j-2.0.16.pom
```

The `-f` flag makes `curl` fail when the server returns HTTP 4xx/5xx; `-L` follows redirects. On Windows PowerShell, you can use `Invoke-WebRequest -Uri "https://repo.maven.apache.org/maven2/org/slf4j/jul-to-slf4j/2.0.16/jul-to-slf4j-2.0.16.pom" -OutFile "jul-to-slf4j-2.0.16.pom"`.

**Note:** artifact names on search pages or third-party sites are hints for lookup; the POM file corresponding to the GAV in the repository your project actually uses is the source to verify. If a company uses a repository mirror, confirm the mirror serves the exact release.

## 3. How to Read a POM Before Deciding to Use It

The following POM example is **simplified and uses fictional names** to illustrate key fields:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.client</groupId>
    <artifactId>payment-client</artifactId>
    <version>1.4.0</version>
    <packaging>jar</packaging>

    <name>Payment Client</name>
    <description>Illustrative JVM client</description>
    <url>https://example.com/payment-client</url>

    <licenses>
        <license>
            <name>Apache License, Version 2.0</name>
            <url>https://www.apache.org/licenses/LICENSE-2.0</url>
        </license>
    </licenses>
    <scm>
        <url>https://example.com/payment-client/source</url>
    </scm>

    <dependencies>
        <dependency>
            <groupId>org.slf4j</groupId>
            <artifactId>slf4j-api</artifactId>
            <version>2.0.16</version>
            <scope>compile</scope>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.0</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

From this, appropriately scoped conclusions can be drawn:

- The simulated coordinate is `com.example.client:payment-client:1.4.0`; `packaging=jar` indicates the default artifact type.
- The POM declares name, description, project URL, source control link, and license. **Do not infer** the project is definitely trustworthy solely because fields are populated.
- `slf4j-api` is declared in `compile` scope; `junit-jupiter` is in `test` scope, used for the library's own tests and normally does not propagate to applications depending on that library.
- Before using, still verify the library actually exists, the license in the release matches the project, and the application's dependency tree has no conflicts.

When reading a POM, inspect in sequence:

| POM field / structure | Must verify |
| --- | --- |
| `groupId`, `artifactId`, `version` | Match the expected artifact, version, and namespace? Any discrepancy between displayed info and dependency coordinates? |
| `packaging` | `jar`, `pom`, or another type? A BOM usually has `packaging=pom` and is not a code-bearing library to import directly. |
| `name`, `description`, `url` | Do functionality and homepage suit your needs? |
| `licenses`, `developers`, `scm` | How are license terms, maintainers, and source code declared? Can they be cross-checked against the official repository? |
| `parent` and `properties` | Are values inherited or substituted by variables when constructing the effective POM? |
| `dependencies` | What are the declared direct dependencies, versions, types, scopes, classifiers, optional flags, and exclusions? |
| `dependencyManagement` | Versions and management rules are defined, yet may **not yet create an actual dependency**. |
| `profiles`, `repositories`, `distributionManagement`, `relocation` | Are there activation conditions, extra repository sources, publish targets, or coordinate relocation notices? |

`distributionManagement` describes where an artifact is deployed; it is **not synonymous** with a dependency an application downloads. Similarly, `build/plugins` describes tools for the build process and does not automatically become runtime dependencies of the consuming application.

## 4. Do Not Misread Because of Parent, Property, and BOM

A POM on Maven Central sometimes specifies only `artifactId`, while `groupId` or `version` is inherited from a parent POM. Dependencies may also **omit a direct version** because the version lives in the parent's `dependencyManagement` or is managed by a BOM.

Real example: the POM of `org.slf4j:jul-to-slf4j:2.0.16` has parent `org.slf4j:slf4j-parent:2.0.16`. In the dependency list, `slf4j-api` is declared without writing the version inline on the dependency line; check the related POM's version management mechanism before concluding the final version. This does not mean the dependency is broken or lacks a version.

A BOM (Bill of Materials) can be imported in Maven as follows. The `com.example.platform` coordinates below are illustrative only:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example.platform</groupId>
            <artifactId>example-bom</artifactId>
            <version>3.2.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

When the BOM declares a managed version for `com.example:helper`, a project dependency can use:

```xml
<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>helper</artifactId>
    </dependency>
</dependencies>
```

**Do not assume importing a BOM automatically downloads every library listed in the BOM.** A BOM primarily supplies version management rules; only declared dependencies or those pulled in along a valid transitive chain participate in dependency resolution. When multiple parents, BOMs, profiles, and overrides exist, check the actual selected version.

For the Maven project you are working in, you can inspect the effective POM of **that project itself**:

```bash
mvn help:effective-pom -Doutput=target/effective-pom.xml
```

That command does not automatically output a “standalone effective POM” for a third-party library on Central. To inspect your application's usage of that library, also inspect the dependency tree after Maven resolves it.

## 5. Understanding Scope, Optional, and Exclusion

### 5.1. Common Maven Scopes

| Scope | Main effect when the project declares the dependency | What to watch when consuming a library |
| --- | --- | --- |
| `compile` (default) | Available during compile, test, and run; propagates transitively | May introduce additional libraries into your application. |
| `runtime` | Needed at runtime and test, usually not needed at compile | May appear on the runtime classpath even if absent from the compile classpath. |
| `provided` | Available during compile/test; runtime expected to be supplied by JDK or deployment environment | Normally does not propagate transitively to consuming projects; verify the actual runtime environment. |
| `test` | Used for compile/test of the declaring project itself | Does not propagate transitively as a regular dependency to consuming applications. |
| `system` | References a JAR at a local path, not resolved via repository | Should be avoided because builds become hard to reproduce and machine-dependent. |
| `import` | Used only with `type=pom` in `dependencyManagement` | Imports management rules; not like an application dependency. |

These are Maven rules. Gradle has its own **configuration** system (`api`, `implementation`, `compileOnly`, `runtimeOnly`, `testImplementation`...) and variant selection rules; do not apply Maven scopes mechanically to every Gradle build.

### 5.2. Optional and Exclusions

**`optional=true`** means the dependency is used directly by the library, yet under the Maven model, another project depending on that library **does not automatically receive the optional dependency transitively**. If using the related feature, the application may need to declare the missing dependency itself.

**`exclusions`** remove a transitive dependency along **a single dependency path**. For instance, an application adds `payment-client` yet does not want `legacy-logger` via that branch:

```xml
<dependency>
    <groupId>com.example.client</groupId>
    <artifactId>payment-client</artifactId>
    <version>1.4.0</version>
    <exclusions>
        <exclusion>
            <groupId>com.example.legacy</groupId>
            <artifactId>legacy-logger</artifactId>
        </exclusion>
    </exclusions>
</dependency>
```

This exclusion **does not guarantee** `legacy-logger` disappears completely: it may still be pulled in via another dependency branch. Before excluding a dependency, check whether the library actually needs it when running the features you use.

## 6. Reading the Dependency Tree: Direct and Transitive

Suppose an application declares two direct dependencies, `service-a` and `service-b`:

```text
app
├── com.example:service-a:1.0
│   └── com.example:codec:2.0
└── com.example:service-b:1.0
    └── com.example:codec:1.5
```

`codec` is a **transitive dependency** because the application did not declare it directly, yet other libraries require it. The two branches request **two different versions**. You cannot conclude from the POM lists alone that the application will load both versions.

In Maven, a key mediation rule is **nearest definition**: the declaration closer to the root of the dependency tree generally wins; at equal depth, declaration order can decide. A direct dependency or `dependencyManagement` in the application can also alter the chosen version. Gradle uses different conflict resolution and constraint rules, so results can differ from Maven.

Processing flow from finding an artifact to selecting a version:

```mermaid
flowchart TD
    S["Find GAV on Central"] --> P["Open POM for exact version"]
    P --> D["Read dependencies + parent/BOM"]
    D --> A["Declare dependency in application"]
    A --> R["Maven/Gradle resolves graph"]
    R --> C{"Conflicts, missing artifact, or unexpected scope?"}
    C -->|Yes| I["Find offending branch and adjust declaration"]
    I --> R
    C -->|No| T["Verify compile, runtime, license, and security"]
```

The **resolved dependency tree** is the right evidence when answering “which version is this application selecting and which branch brought it in?”. A single POM alone is only part of the answer.

## 7. Inspecting with Maven

From the **Maven project directory containing `pom.xml`**, add the dependency under evaluation and run:

```bash
mvn dependency:tree
```

The command prints the resolved dependency hierarchy. Output typically displays artifact type (`jar`, `pom`...), version, and scope. To inspect runtime dependencies or focus on one artifact:

```bash
mvn dependency:tree -Dscope=runtime

mvn dependency:tree -Dincludes=org.slf4j:slf4j-api
```

The `-Dincludes` filter syntax lets you specify `groupId:artifactId` and other optional components. When a library brings an unwanted dependency, trace the parent branch from the root to the dependency under investigation; do not look only at the artifact name at the leaf.

The following tree example **illustrates how to read**, not actual command output:

```text
[INFO] com.example:my-app:jar:1.0.0
[INFO] \- com.example.client:payment-client:jar:1.4.0:compile
[INFO]    \- org.slf4j:slf4j-api:jar:2.0.16:compile
```

How to read it: `my-app` declares `payment-client`; that library pulls in `slf4j-api` transitively. If the application hits a conflict with `slf4j-api`, inspect every branch and the chosen version rather than tweaking a random POM.

To export data as CI evidence, the Maven Dependency Plugin supports JSON output in supported plugin versions:

```bash
mvn dependency:tree -DoutputType=json -DoutputFile=target/dependency-tree.json
```

Note: JSON output requires an appropriate Maven Dependency Plugin version; if a project uses an older plugin, check documentation or upgrade the plugin before relying on this parameter.

## 8. Inspecting with Gradle

In a Gradle project with a JVM plugin and `runtimeClasspath` configuration, use the Gradle Wrapper:

```bash
./gradlew dependencies --configuration runtimeClasspath

./gradlew dependencyInsight --dependency slf4j-api --configuration runtimeClasspath
```

On Windows, run `gradlew.bat` instead of `./gradlew`.

- `dependencies` shows the configuration's dependency graph and selected versions.
- `dependencyInsight` focuses on a single dependency: which version was chosen, which branches requested it, and the resolution reason.
- When evaluating compile APIs, replace `runtimeClasspath` with `compileClasspath`; the two results can differ.
- For multi-module projects, select the right project, e.g., `./gradlew :app:dependencies --configuration runtimeClasspath`.

Gradle may also use **Gradle Module Metadata** (`.module`) and library variant/constraint info when published. Therefore, reading only the POM does not guarantee predicting the exact dependencies Gradle picks. Generate reports from the configuration actually used by the application.

## 9. Decision Checklist Before Adopting an Artifact

| Check question | Evidence to collect | If an issue is found |
| --- | --- | --- |
| Did we pick the right artifact and version? | Central Search and POM URL by GAV | Re-check namespace, spelling, repository mirror, and version. |
| Is the metadata trustworthy? | POM, SCM, project page, release history, license | Cross-check official sources; do not trust self-declared claims alone. |
| Are dependency versions explainable? | POM, parent, BOM, application effective POM | Trace managed or inherited versions; avoid guessing when version is omitted. |
| Are there unnecessary dependencies? | Compile/runtime/test tree, scope, optional, exclusions | Confirm feature need, propose alternatives, or adjust on the right branch. |
| Are there version or API conflicts? | `dependency:tree` or `dependencyInsight`, compile and test runs | Adjust versions/constraints sensibly and test compatibility. |
| Are there license, vulnerability, or provenance issues? | License, advisories/CVEs, source code, appropriate signatures/checksums, org policy | Assess impact, update version, or pick another library. |
| Is the build reproducible in CI? | Fixed GAV version, repository, lockfile/BOM where appropriate, build output | Avoid dynamic versions; check cache policy and artifact availability. |

Reading a POM **is not** a vulnerability scan. Also check advisories and software composition analysis (SCA) tools, license reviews, signatures, or provenance info if required by your workflow. Checksums detect data tampering against a reference value; if checksums come from the same compromised source, they do not authenticate the publisher on their own. Signatures likewise require verifying that the signing key belongs to a trusted publisher.

Using fixed versions makes application results easier to reproduce than dynamic versions like `latest.release` or `1.+`. However, pinning a chosen version does not mean that version is bug-free: maintain periodic update and security review processes.

## 10. Common Misconceptions

**Misconception 1 — “The `dependencies` list in the POM is the application's runtime classpath.”** False because `scope`, `optional`, `exclusions`, parent/BOM, and conflict resolution algorithms can change the outcome. Always inspect the application's dependency tree.

**Misconception 2 — “Omitting `version` on `<dependency>` means the POM is missing info.”** Version may be supplied via `dependencyManagement` in the POM itself, a parent, or a BOM; trace it before concluding an error.

**Misconception 3 — “If `dependencyManagement` lists a library, the library will definitely be downloaded.”** That is a management mechanism, not a directive to automatically add all dependencies.

**Misconception 4 — “An artifact showing a license or security score on a search site is definitely safe to use.”** A single indicator is insufficient to assess vulnerabilities, license terms, signing key ownership, and system compatibility.

**Misconception 5 — “Excluding an artifact with `exclusions` guarantees it cannot appear on any branch.”** Exclusions act only on the declared branch; re-check the dependency tree after editing.

## 11. Self-Check Exercise

Select `org.slf4j:jul-to-slf4j:2.0.16` and perform these steps:

1. Open the [artifact page on Maven Central](https://central.sonatype.com/artifact/org.slf4j/jul-to-slf4j/2.0.16) and confirm all three parts of GAV.
2. View the `Maven POM File` section, locate `parent`, and read declared dependencies. Observe why a dependency omits `version`.
3. Locate the dependency with `scope=test`. Explain why you should not assume that dependency will automatically enter another application's runtime classpath.
4. Create or open a test Maven/Gradle application, declare `jul-to-slf4j:2.0.16`, and run the command showing the runtime tree.
5. Record **two separate findings**: “What does the POM declare?” and “What did the application resolve?”. If they differ, locate the cause in scope, parent/BOM, dependency conflicts, or Gradle metadata.

Comparison hint: the POM declares parent `org.slf4j:slf4j-parent:2.0.16`, dependency `org.slf4j:slf4j-api`, and a test dependency `org.slf4j:slf4j-reload4j`. The POM is only the starting point; the final truth comes from the dependency tree of your practice application itself.

## Official References

- [Sonatype Central — Central Search](https://central.sonatype.org/search/): official artifact lookup tool.
- [Sonatype Central — `jul-to-slf4j:2.0.16`](https://central.sonatype.com/artifact/org.slf4j/jul-to-slf4j/2.0.16): published POM example with parent, dependencies, and scopes.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html): meanings of POM fields and structure.
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): transitive dependencies, mediation, scopes, management, and BOMs.
- [Apache Maven — Optional Dependencies and Dependency Exclusions](https://maven.apache.org/guides/introduction/introduction-to-optional-and-excludes-dependencies.html): how optional and exclusions work.
- [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): parameters for inspecting the dependency tree.
- [Gradle — Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): `dependencies` and `dependencyInsight` reports.
