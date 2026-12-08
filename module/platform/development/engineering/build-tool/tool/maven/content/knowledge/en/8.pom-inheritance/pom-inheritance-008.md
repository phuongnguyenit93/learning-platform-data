# Organization-Wide Shared Parent POMs and the Cost of Changes to Child Projects

When an organization maintains dozens of Java services, repeating the same plugin versions, compilation rules, test configuration, and library version lists in every `pom.xml` makes configuration hard to keep in sync. Maven allows creating a **shared parent POM**: each child project declares `<parent>` to inherit centrally managed build policies.

The benefit is reduced duplication and standardized builds; in return, **each parent update can affect many child projects**, increasing the need for compatibility testing, coordinated upgrades, releases, and rollback capability. Organizations must understand exactly what is inherited, what is merely version-managed, and **when a parent change actually takes effect in each project**.

## 1. What Is a Parent POM and When Should It Be Used at the Organization Level?

A parent POM is a Maven project with `<packaging>pom</packaging>`, providing declarations and configuration that are **inherited** through the `<parent>` relationship. It has its own Maven coordinates, for example:

```text
vn.example.build:organization-parent:pom:1.2.0
```

A child project declares the parent coordinates so Maven locates that POM and merges the parent model with the child project's own model before executing a build. A child project can receive `properties`, dependency/plugin management, plugin configuration, repository definitions, and other POM elements from the parent according to Maven inheritance rules.

Use an organization-wide parent when projects genuinely share **common build policies**, such as:

- Standardized JDK/compiler release versions and character encoding.
- Tested sets of Maven plugins, plugin versions, and plugin configurations.
- Rules for unit tests, quality checks, packaging, and reporting.
- Versions of commonly used dependencies, via `dependencyManagement`.
- Metadata conventions or settings applicable across many projects.

Do not force every project onto the same parent if they differ markedly in ecosystem, upgrade cadence, runtime, or security requirements. An oversized parent can turn every minor upgrade into an organization-wide testing campaign.

## 2. Distinguishing Parent, Aggregator, and BOM

Three Maven organization mechanisms are frequently confused:

| Mechanism | Primary Declaration | Purpose | Automatically Creates Inheritance? |
| --- | --- | --- | --- |
| **Parent POM** | Child project declares `<parent>` | Inherits POM configuration and build rules | **Yes** |
| **Aggregator POM** | Aggregator POM declares `<modules>` | Groups multiple modules into one Maven reactor to build together | **No** |
| **BOM** (*Bill of Materials*) | Project imports a POM inside `<dependencyManagement>` with `type=pom`, `scope=import` | Supplies a platform-aligned set of dependency versions | **No**; imports dependency management only |

Example of an **aggregator**:

```xml
<modules>
    <module>service-a</module>
    <module>service-b</module>
</modules>
```

This is an XML snippet placed inside a POM with `pom` packaging. It tells Maven which modules to build together, yet adding `<modules>` alone **does not make** those modules inherit configuration. Conversely, a parent POM published to a repository can be referenced by hundreds of independent repositories without containing any `<modules>` at all.

Example of importing a **BOM**, also just an XML snippet inside `<dependencyManagement>`:

```xml
<dependency>
    <groupId>vn.example.build</groupId>
    <artifactId>organization-bom</artifactId>
    <version>2.0.0</version>
    <type>pom</type>
    <scope>import</scope>
</dependency>
```

A BOM lets you share library versions **without requiring** services to receive all plugins, profiles, properties, parent coordinates, or other build executions from a parent. A flexible architecture uses a **thin parent** for build policies and a **separate BOM** for application library versions.

**Design principle:** when a requirement is solely synchronizing library versions, consider a BOM; when standardizing Maven plugins/builds, consider a parent; when running multiple modules together, use an aggregator. One POM can combine roles, provided its purpose and blast radius remain clear.

## 3. What Does a Parent Share with Child Projects?

Maven computes the **effective POM** by combining the Super POM, parent POM, child project, and activated profiles according to specific merge/override rules.

### 3.1. `properties` and Compiler Policy

A parent can define:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
```

If the child does not override them, these properties apply to the child's build. When a child redefines `maven.compiler.release`, the post-merge value may differ from the parent's policy; add verification tests or plugins if the organization wants to forbid overrides. `maven.compiler.release=17` does not download JDK 17 itself; the CI environment must provide a compatible compiler/runtime.

### 3.2. `dependencyManagement`: Manages Versions Without Adding Dependencies Automatically

A parent can manage the JUnit version:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

A child **only actually depends on JUnit** when it declares it in `<dependencies>` (or inherits a dependency from a `<dependencies>` declaration on the parent):

```xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Because the parent manages it, the child does not repeat `<version>5.11.0</version>`. Scope `test` is chosen by the child. If the parent only lists JUnit in `dependencyManagement` and the child does not declare it, JUnit **does not automatically appear** as a direct dependency of the child. Conversely, adding an actual dependency in the parent's `<dependencies>` pushes that dependency onto every child, expanding the change surface and conflict risk.

### 3.3. `pluginManagement` and `plugins`

The two build sections serve different purposes:

- `<build><pluginManagement>` defines default versions and configurations for plugins used by child projects or lifecycles; **it does not mean every goal of every managed plugin runs automatically**.
- `<build><plugins>` lists plugins declared for active use. Plugin executions in the parent can be inherited (subject to the `inherited` flag and merge rules), causing goals to execute in children when phases are invoked.

For example, putting `maven-compiler-plugin` version `3.13.0` in `pluginManagement` makes the compile lifecycle use that managed version. If the parent adds a formatter execution bound to `validate` inside `<plugins>`, every child inheriting that execution can have its build behavior altered.

Maven offers `<inherited>false</inherited>` for certain plugin/execution settings to restrict inheritance. Do not use it indiscriminately without testing, because merge rules between parent and child depend on placement and execution IDs.

### 3.4. What Should Not Go into a Parent

- Secrets: repository passwords, tokens, internal keys; use Maven `settings.xml`/CI secret stores.
- Dependencies specific to a single application, unless this is an intentionally opinionated platform parent.
- Absolute paths or commands that only work on an administrator's workstation.
- Expensive tool executions that not every child project needs.
- Unstable repository configurations or internal network dependencies unreachable by all teams.

A parent POM does not replace environment configuration (JDK, credentials, Maven Wrapper, CI runners). It is a **versioned build contract**, not a full workstation provisioning system.

## 4. Complete Java 17 Example: One Parent and One Child Service

Create two sibling projects in the same workspace to practice parent inheritance without needing to publish the parent immediately. Directory layout:

```text
workspace/
├── build-parent/
│   └── pom.xml
└── order-service/
    ├── pom.xml
    └── src/
        ├── main/java/vn/example/orders/App.java
        └── test/java/vn/example/orders/AppTest.java
```

### 4.1. File `build-parent/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example.build</groupId>
    <artifactId>organization-parent</artifactId>
    <version>1.2.0</version>
    <packaging>pom</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>5.11.0</version>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <build>
        <pluginManagement>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-clean-plugin</artifactId>
                    <version>3.3.2</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-resources-plugin</artifactId>
                    <version>3.3.1</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-compiler-plugin</artifactId>
                    <version>3.13.0</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-surefire-plugin</artifactId>
                    <version>3.5.2</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-jar-plugin</artifactId>
                    <version>3.4.2</version>
                </plugin>
            </plugins>
        </pluginManagement>
    </build>
</project>
```

The parent declares `packaging=pom`, Java 17/UTF-8 standards, managed JUnit version, and several Maven plugins. It **does not declare `<modules>`**, so this is a configuration-sharing parent, **not automatically an aggregator** for `order-service`.

### 4.2. File `order-service/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>vn.example.build</groupId>
        <artifactId>organization-parent</artifactId>
        <version>1.2.0</version>
        <relativePath>../build-parent/pom.xml</relativePath>
    </parent>

    <artifactId>order-service</artifactId>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

The child does not declare `groupId`, `version`, or `maven.compiler.release`, so it inherits them from the parent. The child's coordinates are **`vn.example.build:order-service:1.2.0`**; with default `jar` packaging, the output file will typically be `target/order-service-1.2.0.jar`. Note that the child **does not inherit the parent's `packaging=pom`** as its own packaging; it uses the default `jar` packaging when omitted.

`<relativePath>../build-parent/pom.xml</relativePath>` is evaluated relative to the directory containing the child POM. It lets Maven find the parent in the local directory tree when coordinates match, without needing the parent published/installed for this example. In standalone projects pulling the parent from a repository, `<relativePath/>` can skip looking at the default `../pom.xml` path.

### 4.3. File `order-service/src/main/java/vn/example/orders/App.java`

```java
package vn.example.orders;

public final class App {
    private App() {
    }

    public static String message() {
        return "Order service ready";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

### 4.4. File `order-service/src/test/java/vn/example/orders/AppTest.java`

```java
package vn.example.orders;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class AppTest {
    @Test
    void returnsExpectedMessage() {
        assertEquals("Order service ready", App.message());
    }
}
```

The test uses JUnit Jupiter. Version `5.11.0` is absent from the child's `pom.xml` and is supplied via the parent's `dependencyManagement`. Maven Surefire (version-managed) runs the unit test in the JAR lifecycle.

### 4.5. Run and Verify What Was Inherited

From `workspace/order-service`, with JDK 17+, a compatible Maven 3.9.x, and network access for initial plugin/dependency downloads:

```bash
java -version
mvn --version
mvn -B clean verify
java -cp target/order-service-1.2.0.jar vn.example.orders.App
```

If `clean verify` succeeds, the final `java` command prints **exactly**:

```text
Order service ready
```

This is the stdout of `App`, **not** the full Maven log. The unit test does not print this line to stdout: it asserts the return value and reports PASS when the assertion succeeds.

You can inspect the effective POM and dependency graph:

```bash
mvn help:effective-pom -Doutput=target/effective-pom.xml
mvn dependency:tree -Dscope=test
```

The goals `help:effective-pom` and `dependency:tree` require Maven Help/Dependency Plugins downloadable from repositories; if running offline without cached plugins, they can fail independently of application code. In the effective POM, verify `groupId=vn.example.build`, `version=1.2.0`, `maven.compiler.release=17`, managed JUnit Jupiter version, and plugin versions. `dependency:tree` displays JUnit and its transitive dependencies in test scope.

**Do not run `mvn package` inside `build-parent` expecting it to automatically build `order-service`**: the parent has no `<modules>`. Run goals in the child project, or create a separate aggregator if a combined reactor is needed.

## 5. How Are Parents Located and Published?

In real repositories, a parent is typically built and **published as a `pom`-typed artifact**, e.g., `vn.example.build:organization-parent:pom:1.2.0`, to an approved enterprise Maven repository manager. Child projects put the parent's coordinates in `<parent>` and use valid repository/settings to resolve it.

Maven can locate the parent via a local `<relativePath>` if appropriate; otherwise it resolves from the local repository or configured remote repositories. Default `relativePath` is `../pom.xml`. When only using a published parent in an independent repository, teams normally write:

```xml
<parent>
    <groupId>vn.example.build</groupId>
    <artifactId>organization-parent</artifactId>
    <version>1.2.0</version>
    <relativePath/>
</parent>
```

This is an **XML snippet** placed inside `<project>`. `<relativePath/>` instructs Maven **not to look for the parent via the default local file path**; the parent must be available in an appropriate local/remote repository. For projects spread across multiple Git repositories, this prevents accidentally picking up an unrelated POM in a parent folder.

To publish a parent, an organization needs a POM release pipeline, independent version management, and repository permissions. `mvn install` only places it in the **local repository on that machine**; `mvn deploy` publishes it to a remote repository according to `distributionManagement` and appropriate credentials. Never commit credentials into a parent POM; configure them in settings or a CI secret store.

## 6. Fixed Parent Versions: Changes Do Not Automatically Propagate to Every Child

This is the most critical point when assessing the cost of change.

Suppose the organization has published two parent versions:

```text
vn.example.build:organization-parent:pom:1.2.0
vn.example.build:organization-parent:pom:1.3.0
```

A child still declaring:

```xml
<parent>
    <groupId>vn.example.build</groupId>
    <artifactId>organization-parent</artifactId>
    <version>1.2.0</version>
    <relativePath/>
</parent>
```

**does not automatically receive the 1.3.0 parent configuration** merely because the organization released a new version. To adopt the new policy, the child must **update its parent version**, then rebuild and re-test:

```xml
<parent>
    <groupId>vn.example.build</groupId>
    <artifactId>organization-parent</artifactId>
    <version>1.3.0</version>
    <relativePath/>
</parent>
```

Released parent versions should be treated as **immutable**. Modifying contents and re-publishing under the same release coordinates causes mismatched caches across machines and breaks build reproducibility. If using a `-SNAPSHOT` parent, Maven may fetch updated snapshots per repository policy, introducing changes without Git commits in the child; control this carefully before ever letting it near production environments.

**Warning about the child's own version:** the example in section 4 inherits the parent's `<version>1.2.0</version>` directly. If you only change `<parent><version>` to `1.3.0` without declaring a separate `<project><version>`, **the child's artifact coordinates also change from `...:order-service:1.2.0` to `...:order-service:1.3.0`**. That can break downstream dependencies, artifact names, container image tags, release pipelines, and product release schedules.

If the organization wants service versions independent of the build parent version, the child should explicitly declare:

```xml
<parent>
    <groupId>vn.example.build</groupId>
    <artifactId>organization-parent</artifactId>
    <version>1.3.0</version>
    <relativePath/>
</parent>
<groupId>vn.example.services</groupId>
<artifactId>order-service</artifactId>
<version>2.7.0</version>
```

This is an illustrative POM snippet: parent version `1.3.0` governs **build policy**, while project version `2.7.0` governs the **business artifact**. The two version lifecycles can operate independently.

## 7. How Does the Cost of a Parent Change Ripple Across Multiple Projects?

The main cost is not "editing one line of XML" in the parent, but **validating all affected projects when upgrading the parent version**.

| Type of Parent Change | Potential Impact on Children | What Must Be Checked |
| --- | --- | --- |
| Changing `maven.compiler.release` from 17 to 21 | Runners on JDK 17 fail to compile target 21; runtime libraries may be incompatible | CI/local JDKs, deployment runtimes, toolchains, tests on target JDK |
| Upgrading `maven-compiler-plugin` | Changes compiler behavior, annotation processing, or error diagnostics | Builds across all module types, source/target, generated code |
| Upgrading `maven-surefire-plugin` or test settings | Changes unit test discovery/execution, test providers | JUnit/TestNG, CI reports, test pass/fail, execution time |
| Upgrading managed dependency/BOM versions | Changes API or transitive dependency graph of children **that use that dependency** | Dependency tree, unit/integration tests, binary/runtime compatibility |
| Moving check goals into `<plugins>` bound to `verify` | Many child builds slow down or fail under new rules | Actual plugin execution, CI duration, rule exceptions |
| Adding a dependency in parent `<dependencies>` | Every child may receive the direct dependency, altering classpaths | Conflicts/exclusions, licenses, CVEs, classpath |
| Changing `repositories`/`pluginRepositories` | Parent/dependencies/plugins may fail to resolve on CI | Repositories/mirrors, permissions, network policies |
| Changing metadata/encoding/packaging config | Output artifacts, file encoding, manifests, or published POMs differ | Compare artifacts, checksums, manifests, consumers |
| Changing `<parent><version>` in a child inheriting project version | **Child's artifact version changes** unintentionally | Release tagging, downstream compatibility, deploy paths |

Particularly risky are **plugin execution changes**: a new goal bound to `validate` or `verify` can slow down or break dozens of projects even though none of their source code changed. Costs include compatibility analysis, CI/JDK updates, local code or config fixes, test runs, reviews, and supporting teams.

You can model the effort of a migration wave as:

```text
Approximate total effort:
  building + QA of the new parent
+ testing representative projects
+ sum of effort to upgrade parent in each child
+ sum of effort to fix compatibility issues
+ release/deployment/cross-team coordination
+ monitoring and rollback plan
```

You cannot simply multiply project count by a fixed duration: impact depends on differences across projects, whether they actually use the changed dependency/plugin, test coverage, runtime diversity, and team autonomy. Useful practical metrics are **percentage of children upgraded**, **builds/tests broken by the new parent**, **CI time delta**, and **time to complete an upgrade wave**.

## 8. Designing a Parent to Minimize "Blast Radius"

A well-designed shared parent separates **truly universal policies** from **project-optional choices**:

1. **Prefer management over imposition:** keep shared versions in `dependencyManagement` and `pluginManagement`; only add dependencies or plugin executions applied to every child deliberately.
2. **Keep parents thin with clear compatibility:** split into parents for libraries, services, or application platforms when policies genuinely diverge. Avoid one parent packing every tool from every team.
3. **Use an independent BOM when only versions are needed:** consumers can import a BOM without altering build configuration or parent relationships.
4. **Use independent project versions if releasing independently:** prevent services from accidentally changing artifact coordinates when bumping the build parent.
5. **Pin Maven plugin/dependency versions:** do not rely on whatever latest version happens to sit in a repository.
6. **Protect extension points:** define which properties/executions children may override and which mandatory rules should be enforced via CI or verification tools, rather than assuming everything in the parent is immutable.
7. **Keep environment details out of the model:** keep secrets, proxies, and credentials out of the parent; use Maven settings, CI variables, and secret stores.
8. **Document the parent:** provide a compatibility matrix (Maven, JDK, framework), changelog, upgrade examples, owning team, and issue-reporting process.

Some projects already inherit another parent, such as a framework parent. Maven allows only **one direct `<parent>`**; to combine both a framework parent and an organization parent, decide on an inheritance chain (organization parent inherits framework parent, or vice versa), or **use a BOM and explicit plugin management**. You cannot declare two independent `<parent>` tags and expect Maven to merge them automatically.

## 9. Controlled Process for Changing a Parent

### 9.1. Before Publishing

- **Specify exact changes:** POM elements, plugins, managed dependencies, inherited executions, profiles, and JDK policy versions.
- **Classify impact:** potential build breakages, API/runtime changes, artifact output changes, stricter environment requirements, or metadata-only edits.
- **Pick representative children:** pure Java library, web service, batch job, multi-module repo, annotation-processor projects, integration tests, different OS/JDKs.
- **Establish a baseline:** build the old parent version cleanly across representative projects; record Maven Wrapper/JDK/runner versions.
- **Create a new parent release:** do not mutate an existing release version in use. Write a changelog and migration guide.

### 9.2. Release and Phased Rollout

1. Publish `organization-parent:1.3.0` as a POM artifact to the official Maven repository manager.
2. Upgrade one or a few **pilot** children from 1.2.0 to 1.3.0; do not auto-update every repository at once.
3. Run compile, unit tests, integration tests, quality gates, and packaging matching production environments.
4. Inspect the Maven effective POM and dependency graph to verify **what actually changed** after merging.
5. Compare output artifacts, manifests, Java bytecode targets, CI durations, and new warnings.
6. If the pilot passes, upgrade groups of children via PRs with owners, reviewers, and test evidence.
7. Monitor adoption rate, new compatibility issues, and feedback; keep older parents available long enough so projects that have not upgraded can still build.

This is a **versioned opt-in rollout**. When every child pins parent `1.2.0`, publishing `1.3.0` does not immediately impact them. This reduces fleet-wide outages, at the cost of maintaining multiple parent policy branches in parallel.

### 9.3. When Rollback Is Needed

If a child upgrades its parent version and builds/tests fail, you can revert the `<parent><version>` change back to the previous release and re-run the pipeline with the old configuration, provided the repository still retains that version and related edits are reverted too.

**Do not equate rolling back a parent with rolling back a deployed application.** If the project inherited its artifact version from the parent, upgrading the parent may have built/published an artifact with different coordinates; reverting source POMs does not delete or unpublish released artifacts, nor does it roll back runtime environments. Maintain separate release and deployment rollback policies.

## 10. Verifying Impact Yourself with Maven Commands

Inside a **child directory** with accessible settings and repositories:

```bash
mvn --version
mvn help:effective-pom -Doutput=target/effective-pom.xml
mvn dependency:tree
mvn -B clean verify
```

These commands verify:

- Whether the local Maven/JDK supports the new policy.
- What the **effective POM** contains for project version, compiler release, and plugin management/active plugin configuration after inheritance.
- Whether the **dependency tree** shows direct/transitive shifts or version conflicts.
- Whether build/tests pass actual goals; for critical projects, still run integration, end-to-end, and security tests as appropriate.

To compare before and after, save both effective POM and dependency tree outputs in **two separate build states/files** before and after the change; avoid overwriting the same file. Do not judge risk merely by the line count of effective POM diffs; evaluate which plugins, dependencies, and properties actually changed.

If you encounter parent errors:

| Symptom | Reasonable Diagnosis |
| --- | --- |
| `Non-resolvable parent POM` | Parent missing from local/remote repository, wrong credentials/mirror, network issue, or wrong coordinates |
| `parent.relativePath points at wrong local POM` | Local file found does not match the declared parent's `groupId:artifactId:version` |
| Child uses an unexpected Java version | Effective POM/properties were overridden or CI JDK is wrong |
| Plugin version differs from parent management | Child or intermediate parent overrode it, or a different plugin execution applies |
| Unexpected new dependency/library appears | Parent may have used `<dependencies>` instead of `<dependencyManagement>` only |
| Upgrading parent changes JAR name/version | Child may inherit parent's `<version>` or changed `finalName` |

**Read logs and the effective POM before editing.** Changing `relativePath` only makes sense when you know whether the parent should come from a local file or a repository. Never copy the parent POM into every repository: that defeats centralized governance and increases divergence.

## 11. Practice Questions and Answers

**Scenario 1:** The parent declares `junit-jupiter:5.11.0` in `dependencyManagement`, but the child does not add JUnit to `<dependencies>`. Will the child automatically run JUnit tests?

**Answer:** No. Management only supplies version/configuration details when the dependency is used. To use JUnit, the child must declare the dependency (or inherit it from an inherited `<dependencies>` block) along with tests and an appropriate test plugin.

**Scenario 2:** The organization parent releases `1.3.0`. A child pins `1.2.0`. The next day, child CI runs a build without code changes. Does it automatically receive `1.3.0` plugin versions?

**Answer:** No, assuming the release parent is pinned by exact coordinates and has not been mutated. The child still resolves parent `1.2.0`. Adopting `1.3.0` requires updating the parent reference and re-verifying.

**Scenario 3:** Child `order-service` omits project `version` and currently inherits `1.2.0`. The team changes `<parent><version>` to `1.3.0`. What can happen to the child's coordinates?

**Answer:** The child's artifact version will also become `1.3.0`, unless another override/versioning mechanism applies; check the effective POM. This is a release impact to catch prior to migration.

**Scenario 4:** One team only wants to synchronize versions of 20 libraries across services that already have a framework parent. Must every service be forced onto a new organization parent?

**Answer:** Not necessarily. Consider importing a **BOM** into `dependencyManagement` to standardize versions without altering parent relationships or plugin executions. Conflicts and version precedence should still be checked in the effective POM and dependency tree.

## Official Documentation

- [Apache Maven — Introduction to the POM: project inheritance, aggregation, and variables](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
- [Apache Maven — POM Reference: dependencyManagement, pluginManagement, inheritance](https://maven.apache.org/pom.html)
- [Apache Maven — Introduction to the Dependency Mechanism: dependencyManagement and BOM](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
- [Apache Maven — Guide to Configuring Plug-ins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html)
- [Apache Maven Help Plugin — effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html)
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html)
