# Managing Versions with `dependencyManagement` and BOMs in Maven

In a JVM application, libraries often depend on one another. If each module independently chooses versions for the same library, the build can end up with inconsistent versions, causing API conflicts or making upgrades labor-intensive. Maven provides two closely related mechanisms: **`dependencyManagement`** to centralize dependency management rules and **BOM (Bill of Materials)** to package version rules into a shareable POM.

When consuming libraries from Maven Central, mastering these two mechanisms helps a team control GAV coordinates, distribute tested version sets, and verify the exact dependency set a build uses. This is also the foundation for creating your own BOM and publishing it alongside JVM libraries via Maven and CI/CD.

## 1. Why Is Centralized Version Management Needed?

Suppose a system has three Maven modules: `order-api`, `order-worker`, and `order-admin`. All three use the `com.example.tools:json-core` library, yet over time this can happen:

```text
order-api    -> com.example.tools:json-core:1.6.0
order-worker -> com.example.tools:json-core:1.5.2
order-admin  -> com.example.tools:json-core:1.6.0
```

The coordinates above are **hypothetical examples only**, not claimed to exist on Maven Central. Modules built separately may still run, yet inconsistent versions make upgrades, integration, and bug investigations harder.

The team can decide to use `json-core:1.6.0` and record that version in one place. Instead of editing many `<version>` tags, the project uses `<dependencyManagement>` to define the default version for matching dependencies. If multiple distinct projects need the same version set, the team can publish a **BOM POM** for those projects to import together.

Core points:

- `<dependencies>`: declares **which libraries the project actually depends on**.
- `<dependencyManagement>`: specifies **values to apply to matching dependencies**, such as version, scope, exclusions, when Maven resolves them.
- BOM: a POM containing `dependencyManagement` so **multiple projects share one version catalog**. Importing a BOM itself does not automatically add every library in the catalog to the classpath.

## 2. The `dependencyManagement` Mechanism in Maven

Consider an application's `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.app</groupId>
    <artifactId>order-api</artifactId>
    <version>1.0.0</version>

    <properties>
        <json-core.version>1.6.0</json-core.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.example.tools</groupId>
                <artifactId>json-core</artifactId>
                <version>${json-core.version}</version>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>com.example.tools</groupId>
            <artifactId>json-core</artifactId>
        </dependency>
    </dependencies>
</project>
```

Maven takes version `1.6.0` from `dependencyManagement` for the `com.example.tools:json-core` dependency in `dependencies`. At the point of use, `<version>` does not need to be declared again.

If the `<dependencies>` block is removed entirely from the example, the `json-core` entry **does not automatically become a direct dependency** merely by appearing in `dependencyManagement`. A catalog can manage dozens of libraries while an actual module uses only a few of them.

### What Can `dependencyManagement` Manage?

Management entries usually supply `version`; additionally, Maven can apply information such as `scope`, `optional`, and `exclusions` where applicable. In version management practice, state goals clearly and avoid putting unnecessary settings into a shared BOM, as they can affect consuming projects.

Dependency matching rules look at more than just names: Maven distinguishes `groupId`, `artifactId`, `type`, and `classifier` (with `type=jar` and no `classifier` being the common case). Therefore, a regular JAR management entry does not necessarily apply to an artifact with a different `type` or `classifier`.

### Do Not Confuse with `pluginManagement`

`dependencyManagement` manages **project dependencies**; `pluginManagement` manages configurations and versions of **Maven build plugins**. Declaring a plugin in `dependencyManagement` does not mean you have managed the plugin version used under `<build><plugins>`.

## 3. What Is a BOM and Why Does It Work via Maven Central?

A **BOM (Bill of Materials)** in Maven is typically an artifact with `packaging=pom`. It lists library versions recommended or tested to work together inside `dependencyManagement`. For example, a team publishes three modules:

```text
com.example.platform:platform-bom:1.8.0
com.example.tools:json-core:1.6.0
com.example.tools:http-core:2.3.1
com.example.tools:auth-core:3.1.0
```

The BOM has its own GAV coordinate `com.example.platform:platform-bom:1.8.0`. **The BOM version `1.8.0` does not have to match the versions of the libraries it manages**. The publisher decides the BOM versioning policy, such as incrementing the BOM version when the version catalog changes.

A minimal BOM POM:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.platform</groupId>
    <artifactId>platform-bom</artifactId>
    <version>1.8.0</version>
    <packaging>pom</packaging>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.example.tools</groupId>
                <artifactId>json-core</artifactId>
                <version>1.6.0</version>
            </dependency>
            <dependency>
                <groupId>com.example.tools</groupId>
                <artifactId>http-core</artifactId>
                <version>2.3.1</version>
            </dependency>
            <dependency>
                <groupId>com.example.tools</groupId>
                <artifactId>auth-core</artifactId>
                <version>3.1.0</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
```

This is only an illustrative structure. To publish a real BOM to Maven Central, the POM also needs mandatory metadata, license info, developers, SCM, and release/signing conditions per current workflow.

Because a BOM has `packaging=pom`, when looking it up on Maven Central, you normally need to inspect its `.pom` file. **Having no `platform-bom-1.8.0.jar` is normal** and does not indicate the BOM was published incorrectly.

## 4. How to Import a BOM into a Consuming Project

A Maven application can import a BOM by placing a dependency with **`type=pom`** and **`scope=import`** inside `dependencyManagement`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.app</groupId>
    <artifactId>order-service</artifactId>
    <version>1.0.0</version>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.example.platform</groupId>
                <artifactId>platform-bom</artifactId>
                <version>1.8.0</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>com.example.tools</groupId>
            <artifactId>json-core</artifactId>
        </dependency>
        <dependency>
            <groupId>com.example.tools</groupId>
            <artifactId>http-core</artifactId>
        </dependency>
    </dependencies>
</project>
```

After a successful import, the dependencies in the example are managed as follows:

| Direct Dependency | Version Taken from BOM | Participates in Dependency Graph? |
| --- | --- | --- |
| `com.example.tools:json-core` | `1.6.0` | Yes, because it is declared in `dependencies`. |
| `com.example.tools:http-core` | `2.3.1` | Yes, because it is declared in `dependencies`. |
| `com.example.tools:auth-core` | `3.1.0` | Not added automatically, even though managed by the BOM. |

Notes:

1. `import` is a special scope for POM-type dependencies **inside `dependencyManagement`**. Placing a BOM as a regular application dependency does not perform the version catalog import operation.
2. The consuming project must be able to access the repository containing the BOM POM, as well as repositories containing the managed libraries. BOMs on Maven Central can be fetched via the default Maven Central configuration or a mirror allowed by the project.
3. A BOM only supplies versions for coordinates with matching management entries. Unmanaged dependencies still need a direct version or another management source.
4. A BOM provides a list of versions that coordinate together; the BOM itself cannot guarantee every API combination is compatible. Publishers and consuming teams must test that version set.

### Path from BOM to JARs

```mermaid
flowchart TD
    A["Application POM"] --> B["Import platform-bom:1.8.0"]
    B --> C["BOM's dependencyManagement"]
    A --> D["dependencies: json-core, http-core"]
    C --> E["Apply managed versions"]
    D --> E
    E --> F["Resolve dependency graph and download POMs/JARs"]
```

The diagram shows that the BOM defines version selection rules, while `dependencies` defines which libraries the application wants to use.

## 5. BOM and Parent POM: Two Ways to Share Configuration

Maven has two mechanisms for reusing dependency management configuration:

| Criterion | Parent POM | Imported BOM |
| --- | --- | --- |
| Relationship | Child POM declares `<parent>` to inherit configuration. | Project imports BOM inside `dependencyManagement`. |
| Shared content | Can include properties, repositories, plugins, pluginManagement, dependencyManagement, and many other settings. | Primarily shares **a `dependencyManagement` catalog**. |
| Cardinality | Each module has only **one direct parent**. | Can import multiple BOMs. |
| Build-structure coupling | Creates POM inheritance between projects. | Does not require the same parent or module tree. |
| Best suited when | A team wants to standardize the entire build workflow of related modules. | Wanting to publish a set of library versions for many independent projects. |

For example, a parent POM has:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.example.libs</groupId>
            <artifactId>shared-api</artifactId>
            <version>4.2.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

A child POM inheriting the parent can declare `org.example.libs:shared-api` without a version; Maven takes the inherited version. However, an external library wanting to use the same version set without **inheriting all build rules** can choose a BOM imported via `scope=import`.

In a multi-module project, parent and BOM can be combined: the parent manages plugins and build config while importing a BOM to apply the library version set.

## 6. Version Selection Rules and Precedence Order

This is an easy area to confuse because Maven has both version management and transitive dependency conflict mediation.

### 6.1. Directly Declared Version vs. Managed Version

Suppose the BOM manages `com.example.tools:json-core:1.6.0`.

```xml
<dependencies>
    <dependency>
        <groupId>com.example.tools</groupId>
        <artifactId>json-core</artifactId>
        <version>1.5.0</version>
    </dependency>
</dependencies>
```

The direct dependency here **already declared version `1.5.0`**, so Maven does not replace it with `1.6.0` from the BOM simply because the BOM was imported. To use the managed version, omit `<version>` on the direct declaration.

Conversely:

```xml
<dependencies>
    <dependency>
        <groupId>com.example.tools</groupId>
        <artifactId>json-core</artifactId>
    </dependency>
</dependencies>
```

This declaration can pull `1.6.0` from the BOM, provided the BOM is imported successfully and the management entry matches the coordinate.

### 6.2. `dependencyManagement` Affects Transitive Dependencies

Suppose the application depends on `feature-client`, and that library pulls in `json-core:1.5.0`:

```text
order-service
└── feature-client:2.0.0
    └── json-core:1.5.0
```

When `order-service`'s POM manages `json-core:1.6.0`, Maven can use the managed version `1.6.0` for eligible transitive dependencies. Thus, **the consuming project's `dependencyManagement` has priority in version management for transitive dependencies within its scope**.

If no management rule applies, Maven uses *dependency mediation* to resolve conflicts, usually **nearest definition**: the version closest to the root project in the dependency tree is chosen. When two versions sit at equal depth, declaration order can decide the winning version. Do not rely on these rules to automatically get the newest version.

Version management rules do not guarantee a transitive library will be compatible with the applied version. For instance, `feature-client:2.0.0` might use an API present only in `json-core:1.5.0` or be incompatible with `1.6.0`; real testing is required.

### 6.3. Ordering When Multiple BOMs Exist

For example, `base-bom` and `team-bom` both manage `json-core` with two different versions:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example.platform</groupId>
            <artifactId>base-bom</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
        <dependency>
            <groupId>com.example.platform</groupId>
            <artifactId>team-bom</artifactId>
            <version>2.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

For duplicate entries imported from multiple BOMs, Maven prefers **the entry from the BOM imported first**. To intentionally override a version, the clear approach is declaring an explicit `dependencyManagement` entry in the consuming project's POM rather than hoping a later-imported BOM wins.

Example of an explicit override:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example.tools</groupId>
            <artifactId>json-core</artifactId>
            <version>1.7.0</version>
        </dependency>
        <dependency>
            <groupId>com.example.platform</groupId>
            <artifactId>base-bom</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

In this example, the direct management entry for `json-core` in the consumer POM can take precedence with `1.7.0`, even when `base-bom` manages another version. With configurations involving parent POMs, multiple BOMs, and profiles, inspect the **effective POM** to confirm results instead of guessing from a single XML fragment.

### Behavior Summary Table

| Scenario | Version Typically Applied |
| --- | --- |
| Direct dependency explicitly specifies `<version>1.5.0</version>`; BOM manages `1.6.0`. | `1.5.0` for that direct declaration. |
| Direct dependency omits `<version>`; BOM manages `1.6.0`. | `1.6.0`. |
| Transitive dependency `1.5.0`; consuming POM manages `1.6.0`. | `1.6.0` if the management rule applies to that dependency. |
| Two imported BOMs manage the same coordinate, no direct override declared. | The management entry from the BOM imported first usually wins. |
| No BOM, parent, or matching version management entry for a direct dependency missing a version. | Build has no valid version to resolve and Maven errors while processing the POM. |

## 7. Verifying Version Management Results in a Project

Always verify which version Maven actually uses, because beyond the currently open POM there may be parents, profiles, other BOMs, mirror settings, and transitive dependencies.

### 7.1. Viewing the Effective POM

Run in the directory with `pom.xml`:

```bash
mvn help:effective-pom
```

The output represents the POM model after Maven processes inheritance and related configuration elements. Check the `dependencyManagement` entry for `json-core`, along with BOM import positions and any parent/profile settings that may take effect.

To save to a file while practicing:

```bash
mvn help:effective-pom -Doutput=effective-pom.xml
```

`effective-pom.xml` is a verification output in a practice environment, not a file to publish to Maven Central. In a multi-module reactor project, the effective POM is per module; be sure to inspect the right target module.

### 7.2. Viewing the Resolved Dependency Tree

```bash
mvn dependency:tree
```

Simplified example output:

```text
com.example.app:order-service:jar:1.0.0
├── com.example.tools:json-core:jar:1.6.0:compile
└── com.example.tools:http-core:jar:2.3.1:compile
```

This is an **illustrative output**, not actual Maven execution output. It helps clearly distinguish two things: the BOM determines certain versions, while the dependency tree shows resolved libraries and used scopes.

You can filter the tree by library:

```bash
mvn dependency:tree -Dincludes=com.example.tools:json-core
```

If using PowerShell or environments with special character escaping rules, adjust quoting syntax as needed. The commands require a working Maven and build environment; dependency resolution can fail due to network, repository, credentials, or mirrors even when GAVs are right.

### 7.3. Distinguishing Three Inspection Sources

| Source | Which Question Does It Answer? |
| --- | --- |
| Source POM (`pom.xml`) | Which parent, BOMs, management entries, and dependencies did the team **declare**? |
| Effective POM | Which **management configuration** is Maven receiving after processing the POM model? |
| Dependency tree | Which **dependencies and versions** is the module actually resolving? |

For artifact traceability requirements, also inspect the BOM's POM and corresponding JARs in the repository to know the exact published versions. Do not treat library name search results on Central as sufficient evidence for the entire resolution process.

## 8. Publishing a BOM for Shared Use Across Projects via Maven Central

A team developing multiple JVM libraries can publish a BOM as an independent artifact. Recommended workflow:

1. **Choose a stable BOM coordinate.** For instance `com.example.platform:platform-bom:1.8.0`; `groupId` must belong to a namespace the team is authorized to publish.
2. **Select a tested set of versions.** List the GAVs of shared modules; verify these versions can actually be downloaded from the target repository and work together.
3. **Create the BOM POM with `packaging=pom`.** Place management entries inside `dependencyManagement`, ensuring they are not accidentally added as dependencies of the BOM itself.
4. **Complete release metadata.** Add name/description, project URL, license, developers, SCM, and elements per current Maven Central publishing requirements; prepare signatures and credentials for the publishing channel.
5. **Publish a new BOM version** when changing the version set. Do not overwrite contents of an already published release at the same GAV.
6. **Verify the repository.** For example, the BOM above has expected POM path `com/example/platform/platform-bom/1.8.0/platform-bom-1.8.0.pom`. Do not expect to see a JAR because `packaging=pom`.
7. **Test independent consumption.** Create a small Maven app importing the BOM, declare at least one dependency omitting `<version>`, run `mvn help:effective-pom`, `mvn dependency:tree`, and relevant tests.
8. **Publish upgrade notes.** Document the BOM version, list of changed libraries, and potential incompatibilities when applications upgrade.

In CI/CD, a BOM release can be checked by creating a test Maven project and resolving dependencies by declared GAVs. This helps detect a BOM with wrong coordinates, managing an unreleased version, or lacking a required repository.

### When Releasing a BOM and Libraries in the Same Batch

If a BOM manages libraries newly built by the team, ensure **the versions referenced by the BOM are already available in the repository consumers will access** before announcing the complete version set. The release process may include building, signing, uploading to the repository, verifying, and consumer smoke testing; do not treat a successful POM upload alone as sufficient to claim the entire BOM suite is usable.

## 9. Common Errors and How to Fix Them

| Symptom | Typical Cause | Remediation |
| --- | --- | --- |
| Imported BOM yet dependency still reports missing version. | BOM does not manage the exact GAV, `type`/`classifier` mismatch, or imported in the wrong place. | Check coordinates, `type=pom`, `scope=import` in `dependencyManagement`, and effective POM. |
| Library missing from dependency tree despite being listed in BOM. | `dependencyManagement` only manages, does not add dependencies itself. | Add the needed library to `dependencies`. |
| BOM manages new version yet dependency tree still has old version. | Direct dependency specifies old version, parent/profile, or other management rules interfere. | Check direct `<version>`, effective POM, and dependency tree. |
| A later-imported BOM does not override an earlier BOM. | BOMs both manage the same coordinate; import order matters. | Write an explicit management entry in the consuming POM to intentionally override. |
| Maven reports unable to download BOM POM. | Wrong GAV, unpublished, missing repository/mirror, or access permission error. | Cross-check POM URL, repository configuration, and `settings.xml`. |
| Looked up BOM on Central yet there is no `.jar`. | BOM has type POM. | Check `.pom` by GAV and release metadata. |
| Upgrading BOM version breaks build/runtime. | New BOM changed multiple versions, potentially causing API/binary conflicts. | Inspect version changes, run tests, and check dependency tree before merging/releasing. |
| Added BOM yet plugin version did not change. | `dependencyManagement` does not manage Maven build plugins. | Use `pluginManagement` or appropriate plugin configuration. |

When debugging, follow the sequence **GAV and import location → effective POM → dependency tree → repository → compatibility testing**. This sequence helps separate version management configuration issues from artifact download issues and runtime failures.

## 10. Practice Exercises

### Exercise 1: Does a BOM Automatically Download Every Library?

A BOM manages `json-core:1.6.0`, `http-core:2.3.1`, and `auth-core:3.1.0`. The project imports the BOM yet `dependencies` declares only `json-core` without a version.

**Question:** Which entries in the list above definitely become **direct** dependencies due to the current declarations?

**Answer:** Only `json-core`. The other two modules have their versions managed yet do not automatically become direct dependencies. They can still appear in the actual tree if pulled in transitively by declared dependencies, so inspect `dependency:tree` to know the final dependency set.

### Exercise 2: Direct Version or BOM?

The BOM manages `json-core:1.6.0`, yet the application's `dependencies` declares:

```xml
<dependency>
    <groupId>com.example.tools</groupId>
    <artifactId>json-core</artifactId>
    <version>1.5.0</version>
</dependency>
```

**Question:** Which direct version does Maven use and how do you fix it to use the version from the BOM?

**Answer:** The direct declaration uses `1.5.0`. To make Maven use `1.6.0` per the BOM, remove `<version>1.5.0</version>` from the direct dependency, provided no other management rule overrides it.

### Exercise 3: Two BOMs Managing the Same Library

`base-bom` manages `http-core:2.1.0`, `team-bom` manages `http-core:2.3.1`. The project imports `base-bom` first and then `team-bom`, with no direct management entry for `http-core`.

**Question:** Which version takes precedence between the two BOMs? What should be done if the team explicitly wants `2.3.1`?

**Answer:** For duplicate entries from two BOMs, the entry from `base-bom` takes precedence by import order, i.e., `2.1.0` in the example. To explicitly manage `2.3.1`, add an `http-core:2.3.1` entry directly in the project's `dependencyManagement`; then confirm via effective POM and dependency tree.

### Exercise 4: Verifying a Newly Published BOM

Suppose the team publishes `com.example.platform:platform-bom:1.8.0` to Maven Central.

**Question:** State two verification levels to perform before announcing to consuming teams.

**Answer:** (1) Inspect the BOM's POM along the repository path of the exact GAV and verify the managed versions; (2) in an independent Maven project, import the BOM, declare libraries omitting versions, run `mvn help:effective-pom` and `mvn dependency:tree`, and then execute tests to confirm the library suite works.

Version management is effective when teams **distinguish version selection from adding dependencies**, verify results with build tools, and publish a stable BOM for projects to share. Then both each library's GAV and the BOM's GAV can be traced, verified, and upgraded in a controlled manner within the JVM release chain to Maven Central.
