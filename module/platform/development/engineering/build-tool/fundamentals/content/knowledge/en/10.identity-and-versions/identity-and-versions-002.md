# Maven Coordinates: `groupId`, `artifactId`, and `version`

Maven needs a consistent way to identify projects and artifacts shared across multiple projects. Rather than relying on arbitrary filenames or paths on a developer's machine, Maven uses a set of coordinates to precisely identify the artifact to build, download, install, or use as a dependency.

The three core components of Maven coordinates are **`groupId`**, **`artifactId`**, and **`version`**. Together, they are commonly referred to as GAV. When reading a POM or declaring a dependency, you need to understand what each component represents, how they combine to form a unique identifier, and how Maven uses that identifier to locate artifacts in a repository.

## 1. What Are Maven Coordinates?

Basic Maven coordinates take the form:

```text
groupId:artifactId:version
```

For example:

```text
com.example.orders:order-service:1.4.0
```

You can read these coordinates as follows:

- `groupId = com.example.orders`: the group or namespace that owns the artifact.
- `artifactId = order-service`: the name of the artifact within that group.
- `version = 1.4.0`: the specific version of the artifact.

Each component answers part of the question: which group the artifact belongs to, what its name is, and which version it is. Using `artifactId` alone is usually insufficient to distinguish two libraries with the same name published by different organizations. Adding `groupId` establishes the namespace; adding `version` specifies the release to use.

In a POM, the three components are typically declared at the project level:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.orders</groupId>
    <artifactId>order-service</artifactId>
    <version>1.4.0</version>
    <packaging>jar</packaging>
</project>
```

The POM above describes a project with coordinates `com.example.orders:order-service:1.4.0`. When building and installing or deploying the artifact, Maven uses these coordinates to identify the product.

## 2. `groupId`: Namespace of an Organization or Project Group

`groupId` identifies the owning group or namespace to which the artifact belongs. The common convention is to use a reverse domain name, similar to Java package naming:

```text
com.example
com.example.platform
com.example.orders
org.apache.commons
org.springframework
```

Reverse domain names help reduce the risk of namespace collisions between organizations. For example, an organization owning `example.com` can use groups starting with `com.example` for artifacts it publishes.

### 2.1. Conventions for Naming `groupId`

A `groupId` should:

- Represent an organization, product, or project group with clear ownership.
- Have a namespace that remains stable over time.
- Use lowercase letters and dots for hierarchy according to common convention.
- Avoid overly generic names such as `utils`, `common`, or `library` without a surrounding namespace.

For example, an organization might partition its groups as:

```text
vn.acme.platform
vn.acme.platform.security
vn.acme.order
vn.acme.payment
```

`groupId` is not required to match Java package names. An artifact can contain multiple packages, and packages inside a JAR can follow a different structure. `groupId` is a Maven identifier, whereas a Java package is a class namespace at the source/bytecode level.

### 2.2. `groupId` Can Be Inherited

If a project declares a parent POM, the child project's `groupId` can be inherited from the parent when not redeclared. For example:

```xml
<!-- parent/pom.xml -->
<project>
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.acme.platform</groupId>
    <artifactId>platform-parent</artifactId>
    <version>2.0.0</version>
    <packaging>pom</packaging>
</project>
```

Child POM:

```xml
<project>
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>vn.acme.platform</groupId>
        <artifactId>platform-parent</artifactId>
        <version>2.0.0</version>
    </parent>

    <artifactId>order-service</artifactId>
</project>
```

The child project has a `groupId` of `vn.acme.platform` via parent inheritance. `artifactId` must still be specified for the child project. The module's effective coordinates are `vn.acme.platform:order-service:2.0.0` unless other configuration overrides the version.

Inheritance allows multiple modules to share a namespace and version without repeating the same values in every POM. When reading a child POM, if `groupId` or `version` is absent, check the `<parent>` section before concluding that coordinates are missing.

## 3. `artifactId`: Artifact Name Within a Group

`artifactId` is the name of a specific artifact within the namespace defined by `groupId`. It is typically concise and describes the role or function of the library or application:

```text
order-service
payment-api
platform-security
logging-starter
customer-domain
```

Combined with `groupId`, `artifactId` distinguishes products within the same namespace:

```text
vn.acme.platform:platform-security:2.0.0
vn.acme.platform:logging-starter:2.0.0
vn.acme.order:order-service:2.0.0
```

The three artifacts above may be published by the same organization while serving different roles.

### 3.1. Naming `artifactId` by Role

Choose names that reflect the content an artifact provides. For example:

| Name | Interpretation |
|---|---|
| `customer-api` | Shared API or contract for the customer domain |
| `customer-domain` | Models and business rules for the customer domain |
| `customer-service` | Application/service implementing customer functionality |
| `customer-test-fixtures` | Data and utilities used in testing |
| `platform-observability` | Shared system observability component |

A multi-module project typically uses the same `groupId` but assigns a distinct `artifactId` to each module. Naming should be consistent so users understand a dependency's role immediately upon reading the POM.

### 3.2. `artifactId` Is Not a Java Filename or Package

`artifactId` does not have to match the source directory name, main class name, or Java package. For example, artifact `vn.acme.order:order-service:1.0.0` can contain the class `vn.acme.orders.Application`, several other packages, and resources. The default JAR filename is usually derived from `artifactId` and `version`, though build configuration can change the output filename.

## 4. `version`: Version of the Artifact

`version` identifies a release or development build of the artifact. For example:

```text
1.0.0
1.2.0
2.0.0
2.0.0-SNAPSHOT
2.1.0-RC1
```

Maven does not force every project to follow Semantic Versioning, but many teams use the `MAJOR.MINOR.PATCH` convention because it clearly communicates the degree of change:

- **MAJOR**: changes that may break API or behavioral compatibility.
- **MINOR**: backward-compatible functionality additions.
- **PATCH**: backward-compatible bug fixes.

This is a team versioning convention. Maven treats the version string as part of the identifier and applies its own version comparison algorithm; it does not automatically verify whether a team incremented MAJOR, MINOR, or PATCH according to SemVer.

### 4.1. Release Versions

A release version usually represents a stable release, for example:

```text
1.0.0
1.3.2
2.0.0
```

According to good repository conventions, published release coordinates should be immutable: do not overwrite the artifact contents of `1.3.2` with a different binary. If you need to release a bug fix, create a new version such as `1.3.3`.

Immutability enables reproducible builds. When a POM requests `vn.acme:customer-api:1.3.2`, builders can trust that the repository returns the exact content published for that version.

### 4.2. Snapshot Versions

The `-SNAPSHOT` suffix indicates an in-development version that is not yet a fixed release:

```text
1.4.0-SNAPSHOT
```

During development, a team can publish an artifact multiple times under the same logical coordinates `1.4.0-SNAPSHOT`. The Maven repository manages snapshot metadata to determine the latest specific snapshot, typically storing the actual artifact with a timestamp and build number.

For example, the filename stored in a snapshot repository might look like:

```text
order-service-1.4.0-20261113.061500-3.jar
```

This timestamped name is an illustrative example. Dependencies still reference the logical version `1.4.0-SNAPSHOT`; Maven uses repository metadata to locate the corresponding snapshot.

Snapshots are suitable for integration during development, but they reduce reproducibility if the build does not control when updates occur. Two builds of the same POM may receive different snapshot contents if a new snapshot has been published to the repository and the update policy allows fetching the new build.

### 4.3. Pre-Release Versions

Some projects use suffixes to indicate a pre-release state:

```text
2.0.0-alpha1
2.0.0-beta2
2.0.0-M1
2.0.0-RC1
```

Suffixes such as `alpha`, `beta`, `M` (milestone), and `RC` (release candidate) are common naming conventions. Maven has a version comparison algorithm to order many version formats, though it does not enforce a specific release workflow on teams.

Do not assume ordering based solely on string comparison. For instance, `1.10.0` must be interpreted by version components, not treated as smaller than `1.9.0` simply because the first digit after the dot is `1`.

### 4.4. Version Ranges and Dynamic Versions

Maven supports version ranges in certain dependency declarations, for example:

```xml
<version>[1.2,2.0)</version>
```

This range denotes versions greater than or equal to `1.2` and less than `2.0` under Maven's version handling. However, version ranges or dynamic selections can cause resolution results to change depending on repository state. For highly reproducible builds, many projects prefer declaring exact versions or managing versions centrally using a BOM / `dependencyManagement`.

Do not use `LATEST` or `RELEASE` as a long-term dependency management strategy. These choices make the selected version depend on repository state and update mechanisms, making build results difficult to reproduce.

## 5. Where Is GAV Used in a POM?

GAV appears in several places in a POM. You need to distinguish the project's own coordinates from dependency coordinates and parent coordinates.

### 5.1. Current Project Coordinates

The top of the POM describes the artifact the project will produce:

```xml
<groupId>vn.acme.order</groupId>
<artifactId>order-service</artifactId>
<version>1.4.0</version>
```

These are the project's coordinates. When running `mvn install`, Maven installs the artifact into the local repository under this identifier. When deploying, Maven publishes the artifact and its POM to the configured remote repository.

### 5.2. Parent POM Coordinates

The `<parent>` section identifies the POM from which the project inherits:

```xml
<parent>
    <groupId>vn.acme.platform</groupId>
    <artifactId>platform-parent</artifactId>
    <version>2.0.0</version>
</parent>
```

The parent has its own GAV. This GAV is not the child module's GAV. The parent provides inheritable configuration such as properties, dependency management, plugin management, and certain build settings.

### 5.3. Dependency Coordinates

A typical dependency declares the GAV of the artifact to use:

```xml
<dependencies>
    <dependency>
        <groupId>vn.acme.platform</groupId>
        <artifactId>platform-security</artifactId>
        <version>2.0.0</version>
    </dependency>
</dependencies>
```

Maven uses these coordinates to locate the POM and artifact in repositories, then resolves transitive dependencies according to the dependency's metadata.

A dependency can also declare `scope`, `type`, `classifier`, `optional`, or `exclusions`. These attributes adjust how the dependency is used and resolved; they do not replace the three GAV components.

### 5.4. Omitting Version When Already Managed

If a version is already declared in `dependencyManagement`, a module can omit `<version>` on the dependency usage:

```xml
<!-- Parent POM -->
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>vn.acme.platform</groupId>
            <artifactId>platform-security</artifactId>
            <version>2.0.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Child module:

```xml
<dependencies>
    <dependency>
        <groupId>vn.acme.platform</groupId>
        <artifactId>platform-security</artifactId>
    </dependency>
</dependencies>
```

The dependency still has full effective coordinates because Maven retrieves the version from dependency management. `dependencyManagement` manages versions and certain default attributes; it does not automatically add dependencies to every module's classpath. A module must still declare the dependency in `<dependencies>` if it wants to use it.

## 6. Maven Coordinates and Repository Layout

GAV does not just appear in POMs. Maven uses coordinates to determine the storage path for artifacts in a repository.

For a release artifact:

```text
groupId:    vn.acme.platform
artifactId: platform-security
version:    2.0.0
```

The repository path typically takes the form:

```text
vn/acme/platform/platform-security/2.0.0/
    platform-security-2.0.0.pom
    platform-security-2.0.0.jar
```

General rule:

```text
<repository-root>/
  <groupId with dots converted to slashes>/
    <artifactId>/
      <version>/
        <artifactId>-<version>.<extension>
```

If the artifact has a classifier, the classifier is appended to the filename:

```text
platform-security-2.0.0-sources.jar
platform-security-2.0.0-javadoc.jar
```

In this example, `sources` and `javadoc` are classifiers. They distinguish auxiliary artifacts published under the same primary GAV.

Repositories also store metadata, especially for snapshot versions and version listings. Therefore, do not manually construct repository paths and guess filenames in all cases; let the Maven resolver use coordinates and repository metadata.

## 7. Extending Coordinates: `type`, `extension`, and `classifier`

GAV is the baseline identifier. In the Maven dependency model, artifacts can also be distinguished by `type` and `classifier`.

Example regular JAR dependency:

```xml
<dependency>
    <groupId>vn.acme.platform</groupId>
    <artifactId>platform-security</artifactId>
    <version>2.0.0</version>
</dependency>
```

Example requesting the artifact containing source code:

```xml
<dependency>
    <groupId>vn.acme.platform</groupId>
    <artifactId>platform-security</artifactId>
    <version>2.0.0</version>
    <classifier>sources</classifier>
</dependency>
```

Example requesting an artifact with type `test-jar` and classifier `tests`:

```xml
<dependency>
    <groupId>vn.acme.platform</groupId>
    <artifactId>platform-security</artifactId>
    <version>2.0.0</version>
    <type>test-jar</type>
    <classifier>tests</classifier>
</dependency>
```

`type` is how Maven identifies the artifact kind through an artifact handler; it usually corresponds to a default extension and classifier. `classifier` distinguishes a variant of the same artifact, such as `sources`, `javadoc`, `tests`, or a team-defined variant.

Thus, when referring to GAV, we refer to the three core components. When needing to precisely distinguish a dependency variant, inspect `type`/`classifier` and related attributes as well.

## 8. Coordinates in Multi-Module Maven Projects

A Maven reactor build typically has multiple modules. Each module can produce its own artifact with its own `artifactId`. Modules commonly share `groupId` and `version` through a parent POM.

Example root POM:

```xml
<project>
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.acme.order</groupId>
    <artifactId>order-platform</artifactId>
    <version>1.4.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>order-api</module>
        <module>order-domain</module>
        <module>order-service</module>
    </modules>
</project>
```

A child module can inherit the parent's coordinates and declare only its own `artifactId`:

```xml
<!-- order-domain/pom.xml -->
<project>
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>vn.acme.order</groupId>
        <artifactId>order-platform</artifactId>
        <version>1.4.0</version>
    </parent>

    <artifactId>order-domain</artifactId>
</project>
```

Then the module's coordinates are:

```text
vn.acme.order:order-domain:1.4.0
```

Other modules might have coordinates:

```text
vn.acme.order:order-api:1.4.0
vn.acme.order:order-service:1.4.0
```

The root aggregator has `packaging` set to `pom` to group modules in the reactor. One POM can act as both an aggregator and a parent for child modules to inherit from, though these two roles are conceptually distinct.

### 8.1. Dependencies Between Modules

If `order-service` uses `order-domain`, the dependency is declared using Maven coordinates:

```xml
<dependency>
    <groupId>vn.acme.order</groupId>
    <artifactId>order-domain</artifactId>
    <version>${project.version}</version>
</dependency>
```

Within the same reactor build, Maven can recognize the module providing the dependency and order the build sequence according to dependency relationships. If building a module individually outside the reactor, the artifact must be available in the local or remote repository.

`<modules>` in the root POM specifies which projects participate in the reactor; it does not automatically make all modules depend on each other. Dependency relationships must be declared explicitly in the consuming module.

## 9. `groupId`, `artifactId`, `version`, and Easily Confused POM Fields

A POM contains several similarly named fields. Some fields are not part of GAV:

| Field | Meaning | Part of GAV? |
|---|---|---|
| `groupId` | Artifact's namespace/group | Yes |
| `artifactId` | Artifact name within the group | Yes |
| `version` | Artifact version | Yes |
| `modelVersion` | Version of the POM model the file conforms to | No |
| `packaging` | Type of artifact the project produces, e.g., `jar`, `war`, `pom` | No |
| `name` | Human-friendly display name of the project | No |
| `description` | Project description | No |
| `url` | Project information page | No |

In particular, `<modelVersion>4.0.0</modelVersion>` does not mean the artifact is at version `4.0.0`. It simply indicates that the POM uses POM model version 4.0.0. The artifact version is declared via `<version>` at the project level or inherited from the parent.

`packaging` is also not part of GAV. It indicates what kind of product the project packages. If `packaging` is omitted in a standard Maven project, the default is typically `jar`; a parent/aggregator POM usually uses `pom`.

## 10. Coordinates and Dependency Conflicts

A project can depend directly on multiple artifacts, while those artifacts bring in transitive dependencies. When the same `groupId:artifactId` appears with multiple versions, Maven must select an appropriate version via dependency mediation.

For example:

```text
application
├── library-a
│   └── vn.acme:common-utils:1.2.0
└── library-b
    └── vn.acme:common-utils:1.5.0
```

Maven typically uses the nearest-definition rule: the dependency with the shortest path to the project takes precedence. If two versions are at the same depth, the declaration order in the POM can decide which version is chosen. This is one reason to inspect the dependency tree rather than reading only direct dependencies.

You can view the dependency tree with:

```bash
./mvnw dependency:tree
```

To find why a particular artifact/version was chosen, you can run:

```bash
./mvnw dependency:tree -Dincludes=vn.acme:common-utils
```

Or use `dependency:tree` with appropriate plugin filtering options. When needing to exclude unwanted transitive dependencies, Maven supports `<exclusions>` inside a dependency declaration. When needing to align versions across a group of dependencies, `dependencyManagement` or a BOM is the standard management mechanism.

### 10.1. BOMs and POM Coordinates

A Bill of Materials (BOM) is a POM used to manage versions of a set of dependencies. A BOM is typically imported in `dependencyManagement`:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>3.3.5</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Here, the BOM is also identified by GAV, while `type=pom` and `scope=import` indicate that the POM is used to import dependency management rules. Importing a BOM does not automatically add all of the BOM's dependencies to the project.

## 11. Maven Coordinates in Commands and Tools

Several tools accept Maven coordinates as a string:

```text
groupId:artifactId:version
```

For example:

```text
org.apache.commons:commons-lang3:3.17.0
```

These coordinates can appear in:

- Dependency declarations in POMs.
- Dependency reports and dependency trees.
- Plugin commands or artifact search parameters.
- Repository metadata and artifact paths.
- Dependency resolution logs.
- Version catalog configurations or other dependency management systems.

When reading Maven logs, verify all three components. If you see `Could not find artifact`, check the `groupId`, `artifactId`, `version`, configured repositories, `classifier`/`type` if applicable, and the repository's snapshot/release policy.

## 12. Version Conventions for Reproducible Builds

Maven coordinates are only useful when teams manage them consistently.

### 12.1. Do Not Reuse a Release Version for Different Content

If `vn.acme:order-api:1.4.0` has been published, do not upload a different binary under the same coordinates. Some users may have cached the old artifact while others download the new one; two environments then declare the exact same GAV yet receive different contents.

Create a new version whenever released content changes. This rule keeps dependency caches and repositories working reliably.

### 12.2. Use `SNAPSHOT` Deliberately

Snapshots are useful when multiple modules need to test unreleased changes. However, because snapshots can change, consider update policies and caching. For release builds, use fixed release dependencies so results are reproducible.

### 12.3. Centralized Version Management

In a multi-module project, shared versions can be placed in the parent POM:

```xml
<properties>
    <platform.version>2.0.0</platform.version>
</properties>
```

Then use the property in dependency management:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>vn.acme.platform</groupId>
            <artifactId>platform-security</artifactId>
            <version>${platform.version}</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

This allows changing the version in one place. For ecosystems or projects using a BOM, the BOM can serve as the shared version source. Whichever approach you choose, clearly define where version ownership lives so multiple modules do not declare out-of-sync values independently.

## 13. How to Read a Dependency Declaration

Consider this example:

```xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.17.0</version>
    <scope>compile</scope>
</dependency>
```

Each part can be interpreted as follows:

1. Maven looks for an artifact in the `org.apache.commons` namespace.
2. The required artifact is named `commons-lang3`.
3. The requested version is `3.17.0`.
4. The `compile` scope defines the dependency's visibility across relevant classpaths/lifecycles.
5. Maven looks for the POM/artifact in the local repository or configured remote repositories.
6. If the dependency's POM declares transitive dependencies, Maven resolves them further according to mediation and scope rules.

`scope` is not part of GAV. It determines where a dependency is used in the build lifecycle. Common scopes include `compile`, `provided`, `runtime`, `test`, `system`, and `import` (the `import` scope is used in dependency management for BOMs).

## 14. Common Errors Related to GAV

| Symptom | Possible Cause | How to Check |
|---|---|---|
| `Could not find artifact ...` | Wrong `groupId`/`artifactId`/`version`, or artifact not published to the active repository | Compare coordinates, repository URL, snapshot/release policy, and `classifier`/`type` |
| Dependency not found despite building the module | Module was not installed into the local repository or is not in the same reactor build | Run the build from the root reactor or `mvn install` per workflow |
| Child module missing `groupId`/`version` | Not declared directly and not inherited from parent as expected | Inspect `<parent>` and effective POM |
| Wrong version used | Parent, profile, or `dependencyManagement` supplies a different value | Check `help:effective-pom` and dependency tree |
| Local machine has dependency but CI does not | Artifact was only installed into the personal machine's local repository | Publish the artifact to a shared repository or build modules in the same reactor |
| Two machines receive different binaries for the same release GAV | Repository allows release overwrites or caches are inconsistent | Check repository policies and release immutability |
| JAR with classifier not found | Classifier was not published or classifier/type name was declared incorrectly | Check the actual list of artifacts in the repository |

Syntactically valid coordinates do not guarantee the artifact exists. GAV only identifies what to search for; the repository must actually contain the corresponding artifact and the builder must have access permissions.

## 15. Key Takeaways

- GAV stands for `groupId`, `artifactId`, and `version`.
- `groupId` identifies the owning namespace/group; `artifactId` identifies the artifact within the group; `version` identifies the release.
- A child module's `groupId` and `version` can be inherited from a parent POM; `artifactId` specifies the module's own name.
- GAV appears in project, parent, and dependency coordinates; distinguish each context carefully.
- Maven uses GAV to locate artifacts in repositories and structures paths by `groupId`, `artifactId`, and `version`.
- `SNAPSHOT` is an updatable development version; release versions should be immutable.
- `type` and `classifier` distinguish artifact variants; `scope` controls dependency usage scope and is not part of GAV.
- `modelVersion` in a POM is not the artifact's version.
- `dependencyManagement` manages default versions but does not automatically add dependencies to a project.
- The dependency tree and effective POM help determine the actual version selected by Maven.

When encountering a Maven dependency, read all three of `groupId`, `artifactId`, and `version` before searching for or modifying it. When publishing an artifact, choose a stable namespace, a meaningful name, and a version that accurately reflects the product's state. These three components form the foundation for Maven to distinguish, share, and reuse Java components across different projects.
