# Artifact Types, Extensions, and Classifiers

During the build and distribution of a Java project, we often produce multiple files: a JAR containing bytecode, a WAR for a web application, a JAR containing source code, a JAR containing API documentation, a test package, a distribution ZIP file, or a POM describing dependencies. These files can all be called **artifacts**, yet they do not serve the same role.

For build tools and repositories to distinguish products accurately, you need to understand three concepts that frequently appear together: **artifact type**, **extension**, and **classifier**. They are related, but not synonymous:

- An artifact type describes the kind of product or how it is used within the build/dependency system.
- An extension describes the filename extension of the produced or distributed file, such as `.jar`, `.war`, or `.zip`.
- A classifier distinguishes a secondary artifact from the primary artifact sharing the same module coordinates and version, such as `sources`, `javadoc`, or `tests`.

For example, the same `order-service` module at version `2.4.0` might publish:

```text
order-service-2.4.0.jar             # Primary artifact
order-service-2.4.0-sources.jar     # Source code, classifier=sources
order-service-2.4.0-javadoc.jar     # API documentation, classifier=javadoc
order-service-2.4.0-tests.jar       # Test classes, classifier=tests
order-service-2.4.0.pom             # Maven metadata
```

Filenames help human readers recognize products, whereas build tool/repository metadata identifies which module and version an artifact belongs to, what classifier it carries, and how it is consumed.

## 1. What Is an Artifact?

An artifact is a product created or distributed by a build process. In a Java project, an artifact is typically a file that can be stored in a repository, downloaded, or used as an input to another build step.

Some common artifacts:

| Artifact | Content / Purpose |
|---|---|
| Application or library JAR | Bytecode, resources, and required metadata |
| WAR | Web application archive following the WAR structure |
| Sources JAR | Java source code corresponding to the primary artifact |
| Javadoc JAR | API documentation generated from source and Javadoc |
| Test JAR | Classes and resources shared for testing by other modules |
| ZIP/TAR | Distribution package, installer, source bundle, or documentation |
| POM | Maven metadata describing the module and dependencies |
| Gradle module metadata | Metadata describing module components, variants, and artifacts |

Not every artifact is a Java library that can be placed directly onto the compile classpath. For instance, a Javadoc JAR contains HTML and documentation assets; a distribution ZIP may contain scripts, configurations, and multiple JARs; a POM contains metadata rather than bytecode.

Build tools create artifacts via corresponding packaging tasks or plugins. Repositories store artifacts alongside metadata so consumers can locate and select the right product.

## 2. Distinguishing Artifact Type, Extension, and Classifier

### 2.1. Artifact Type

Artifact type describes the kind of product or how the build/dependency system interprets it. Its exact meaning depends on the ecosystem and metadata in use.

For example:

- `jar`: a library or application packaged in Java Archive format.
- `war`: a web application archive.
- `test-jar`: in Maven, a special-convention artifact type that typically maps to a JAR with classifier `tests`.
- `pom`: Maven metadata artifact.
- `zip`: a ZIP archive package.

Do not assume that a type is always a file extension. A type can map to an extension and classifier according to build tool rules. For example, Maven's `test-jar` typically corresponds to a `.jar` file with classifier `tests`, rather than creating a `.test-jar` file.

In modern Gradle, selecting a library variant also relies on variant attributes such as usage, category, library elements, bundling, and target JVM version. Therefore, the Maven ecosystem's `type` concept cannot be reduced to a single simple attribute in Gradle.

### 2.2. Extension

An extension is the suffix of a filename, typically following the last dot:

```text
application.jar
application.war
distribution.zip
documentation.tar
```

Extensions generally hint at the packaging format or file contents. They do not by themselves fully describe how an artifact is used. Two files with the `.jar` extension can serve very different purposes: a primary library JAR, a sources JAR, a Javadoc JAR, a test JAR, or an executable/fat JAR.

### 2.3. Classifier

A classifier is an additional label distinguishing a secondary artifact from the primary artifact of the same module and version. Familiar classifiers include:

| Classifier | Common Meaning |
|---|---|
| `sources` | Source code of the module |
| `javadoc` | API documentation |
| `tests` | Classes/resources for testing |
| `test-fixtures` | Shared fixtures for tests, depending on plugins and project conventions |
| `all` | An aggregated packaging variant, whose meaning depends on the project |
| `linux-x86_64` | Platform-specific artifact, if established by project convention |

A classifier is neither an extension nor a directory. It is part of the artifact's identity in metadata and typically appears in the filename.

For example:

```text
order-service-2.4.0-sources.jar
                  ^^^^^^^
                  classifier
```

The file has extension `jar` and classifier `sources`. If the classifier is empty, the artifact is typically the primary product of the module.

## 3. Artifact Coordinate Structure in Maven

Maven identifies a module using basic coordinates:

```text
groupId : artifactId : version
```

For example:

```text
com.example : order-service : 2.4.0
```

When a module has multiple artifacts, `classifier` and `extension` distinguish accompanying files. You can conceptualize the full identifier of an artifact as:

```text
groupId : artifactId : version : classifier @ extension
```

This is a conceptual notation to illustrate the components. Not every tool uses this exact syntax everywhere.

For the example module:

| groupId | artifactId | version | classifier | extension | Typical Filename |
|---|---|---|---|---|---|
| `com.example` | `order-service` | `2.4.0` | *(empty)* | `jar` | `order-service-2.4.0.jar` |
| `com.example` | `order-service` | `2.4.0` | `sources` | `jar` | `order-service-2.4.0-sources.jar` |
| `com.example` | `order-service` | `2.4.0` | `javadoc` | `jar` | `order-service-2.4.0-javadoc.jar` |
| `com.example` | `order-service` | `2.4.0` | `tests` | `jar` | `order-service-2.4.0-tests.jar` |
| `com.example` | `order-service` | `2.4.0` | *(empty)* | `pom` | `order-service-2.4.0.pom` |

These artifacts belong to the same module/version, but they are not the same file. A repository can store them side by side in a directory organized by group, artifact, and version.

### 3.1. Typical Maven Filenames

Maven artifact filenames are typically constructed as:

```text
<artifactId>-<version>[-<classifier>].<extension>
```

For example:

```text
order-service-2.4.0.jar
order-service-2.4.0-sources.jar
order-service-2.4.0-javadoc.jar
order-service-2.4.0-tests.jar
```

The classifier is appended when present. The extension determines the file's extension. Actual filenames can be affected by plugin configuration or the project's packaging setup.

### 3.2. Repository Path

In a standard Maven repository layout, `groupId` is converted into subdirectories using `/`, followed by `artifactId` and `version`:

```text
com/example/order-service/2.4.0/
├── order-service-2.4.0.jar
├── order-service-2.4.0.pom
├── order-service-2.4.0-sources.jar
├── order-service-2.4.0-javadoc.jar
└── order-service-2.4.0-tests.jar
```

This is the standard layout of a Maven-compatible repository. Accompanying metadata helps tools determine the module's artifacts and dependencies.

## 4. Distinguishing Maven `packaging`, `type`, `classifier`, and `extension`

In Maven, several closely related terms play distinct roles.

| Term | Location / Meaning | Examples |
|---|---|---|
| `packaging` | Declares the project's primary product type in the POM, affecting lifecycle/plugin mappings | `jar`, `war`, `pom` |
| `type` | The dependency type requested in a dependency declaration; Maven uses an artifact handler to map `type` to a default extension/classifier | `jar`, `test-jar` |
| `classifier` | Distinguishes a secondary artifact sharing the same module coordinates | `tests`, `sources` |
| `extension` | The actual file extension of the artifact file | `jar`, `pom`, `zip` |

For example, a project with:

```xml
<project>
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example</groupId>
  <artifactId>order-service</artifactId>
  <version>2.4.0</version>
  <packaging>jar</packaging>
</project>
```

has `packaging` set to `jar`, so the typical primary product is `order-service-2.4.0.jar`. This does not prevent the project from also publishing a sources JAR, Javadoc JAR, or test JAR.

### 4.1. `test-jar` Is an Easily Misunderstood Example

Maven has the `test-jar` artifact type. Under the default artifact handler, this type typically maps to extension `jar` and classifier `tests`.

Therefore, a dependency declared as:

```xml
<dependency>
  <groupId>com.example</groupId>
  <artifactId>order-service</artifactId>
  <version>2.4.0</version>
  <type>test-jar</type>
  <scope>test</scope>
</dependency>
```

typically requests the artifact corresponding to:

```text
order-service-2.4.0-tests.jar
```

Not a file with a `.test-jar` extension. `test-jar` is a type in the Maven model, whereas the downloaded file is a JAR with classifier `tests`.

When a project uses custom types, extension/classifier mappings can depend on artifact handlers or plugins. Check plugin documentation and repository metadata rather than assuming every type maps the same way as `test-jar`.

## 5. Producing Secondary Artifacts in Maven

Maven can attach multiple artifacts to the same project. Dedicated plugins typically generate sources JARs, Javadoc JARs, or test JARs.

Example plugin configuration to build a JAR containing test classes:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-jar-plugin</artifactId>
      <version>3.4.2</version>
      <executions>
        <execution>
          <goals>
            <goal>test-jar</goal>
          </goals>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
```

The plugin creates a test artifact attached with classifier `tests` by convention of the `test-jar` goal. The version in the example only illustrates plugin configuration; projects should choose a version matching their baseline and dependency rules.

After building, the secondary artifact can be installed into the local repository or published alongside the primary module. Another module can then request it in the `test` scope.

### 5.1. Declaring a Dependency on a Test JAR

```xml
<dependency>
  <groupId>com.example</groupId>
  <artifactId>order-service</artifactId>
  <version>2.4.0</version>
  <type>test-jar</type>
  <scope>test</scope>
</dependency>
```

This dependency requests the test JAR artifact of `order-service`. It is useful when another module needs to reuse shared test utilities or test fixtures.

Do not use test JARs as a way to share main business code. If a class is used by the production application, place it in the main source set or in a dedicated library module. Test JARs should generally contain only components meant for testing.

### 5.2. Sources and Javadoc Artifacts

Sources JARs and Javadoc JARs are typically created by their corresponding plugins. They help IDEs display source code, assist debugging, and provide documentation for library consumers.

These two artifacts are usually published under the same GAV with classifiers:

```text
order-service-2.4.0-sources.jar
order-service-2.4.0-javadoc.jar
```

They do not replace the main JAR. When a consumer declares a standard dependency, the build tool selects the primary artifact based on metadata; IDEs or documentation tools can fetch the matching classifier artifacts to display supplemental content.

## 6. Artifacts and Classifiers in Gradle

Gradle also creates archives such as JARs, WARs, and ZIPs. Archive tasks expose properties to configure the output filename.

For `AbstractArchiveTask`, key properties include:

| Property | Meaning |
|---|---|
| `archiveBaseName` | Base name portion |
| `archiveAppendix` | Optional appendix appended to the name, if any |
| `archiveVersion` | Version of the archive |
| `archiveClassifier` | Classifier of the archive |
| `archiveExtension` | Extension of the archive |
| `archiveFileName` | Complete filename, which can be configured directly |
| `archiveFile` | Provider pointing to the output archive file |
| `destinationDirectory` | Directory containing the archive |

An archive name is typically composed of base name, appendix, version, classifier, and extension. In the common configuration without an appendix:

```text
<baseName>-<version>[-<classifier>].<extension>
```

For example:

```groovy
tasks.named('jar') {
    archiveBaseName = 'order-service'
    archiveVersion = '2.4.0'
    archiveClassifier = ''
    archiveExtension = 'jar'
}
```

The resulting filename is `order-service-2.4.0.jar`. If a classifier is set:

```groovy
tasks.named('jar') {
    archiveClassifier = 'internal'
}
```

the filename will be `order-service-2.4.0-internal.jar` given the remaining values.

In modern build scripts, prefer the Property API and `set(...)` when passing Providers:

```groovy
tasks.named('jar') {
    archiveClassifier.set('internal')
}
```

## 7. Creating Secondary JARs in Gradle

Suppose a project uses the Java plugin and wants to create an additional JAR containing the `test` source set's outputs so other modules can reuse test utilities.

```groovy
plugins {
    id 'java'
}

tasks.register('testJar', Jar) {
    archiveClassifier.set('tests')
    from(sourceSets.test.output)
}
```

The `testJar` task produces a file named similarly to:

```text
<project-name>-<version>-tests.jar
```

`from(sourceSets.test.output)` collects classes and resources from the test source set. It does not automatically bundle all test runtime dependencies into the JAR. If a package containing dependencies is needed, that is a different form of distribution/fat JAR and must be designed separately.

If the task is invoked directly:

```bash
./gradlew testJar
```

Gradle runs the tasks required to produce `sourceSets.test` outputs according to the task dependency graph. If you want this artifact built during `assemble`, you can wire the task into the lifecycle:

```groovy
tasks.named('assemble') {
    dependsOn(tasks.named('testJar'))
}
```

Attach it to `assemble` only if the test JAR is an artifact that needs to be built during regular assembly workflows. If it only serves a specific publish operation, you can let it be triggered through the publication or a dedicated task.

### 7.1. Creating Sources JARs and Javadoc JARs

The Java plugin provides options to create sources and Javadoc archives:

```groovy
plugins {
    id 'java'
}

java {
    withSourcesJar()
    withJavadocJar()
}
```

The corresponding tasks create artifacts with classifiers `sources` and `javadoc` following Gradle's Java component conventions. Example filenames:

```text
order-service-2.4.0-sources.jar
order-service-2.4.0-javadoc.jar
```

These artifacts are usually wired into the Java component so they can be published alongside the primary artifact when using `maven-publish`.

## 8. Extensions of Archive Types in Gradle

Gradle provides distinct task types for different packaging formats:

| Task Type | Typical Extension | Purpose |
|---|---|---|
| `Jar` | `jar` | Package classes, resources, and metadata as a JAR |
| `War` | `war` | Package a web application as a WAR |
| `Zip` | `zip` | Package directories/files as a ZIP |
| `Tar` | `tar` | Package as a TAR |
| `Tar` with compression | `tar.gz`, `tgz`, or configured accordingly | Compressed TAR archive |

Example creating a distribution ZIP:

```groovy
tasks.register('distributionZip', Zip) {
    archiveBaseName.set('order-service-distribution')
    archiveVersion.set(project.version.toString())
    archiveClassifier.set('')
    from('scripts')
    from('config')
}
```

The task creates a ZIP archive from the contents of the `scripts` and `config` directories. The extension is determined by the `Zip` task type; do not change the extension to `jar` if the contents are not a JAR.

If a project applies the War plugin, the `war` task produces a WAR archive. A WAR is still an archive with a specific structure following web application conventions, not merely a JAR with a renamed file extension.

## 9. Publishing Artifacts with Gradle Maven Publish

When using `maven-publish`, Gradle creates publications to push components and artifacts to Maven-compatible repositories.

For example:

```groovy
plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'com.example'
version = '2.4.0'

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create('mavenJava', MavenPublication) {
            from components.java
        }
    }
}
```

`from components.java` publishes the Java component and secondary artifacts provided by that component, including sources/Javadoc if configured as above. Gradle can generate a POM and Gradle Module Metadata depending on publication/repository configuration.

### 9.1. Adding Custom Artifacts to a Publication

You can add another archive to a publication:

```groovy
tasks.register('testJar', Jar) {
    archiveClassifier.set('tests')
    from(sourceSets.test.output)
}

publishing {
    publications {
        create('mavenJava', MavenPublication) {
            from components.java
            artifact(tasks.named('testJar'))
        }
    }
}
```

The archive task sets classifier `tests`; the publication includes that artifact under the same module/version. When published successfully, the repository can contain both the primary JAR and the JAR with classifier `tests`.

When adding artifacts via the publication DSL, ensure the archive-producing task is wired into the publication. `artifact(TaskProvider)` is the way to reference task outputs so Gradle knows which task produces the artifact.

### 9.2. Artifacts and Publication Metadata

A Maven-compatible publication typically includes a POM describing GAV, packaging, dependencies, and other metadata. Gradle can supplement this with Gradle Module Metadata (`.module`) to describe variants and attributes more richly than a traditional POM.

Do not assume a single JAR file is sufficient to describe a module. Consumers need metadata to determine dependencies, versions, and artifact selection. When publishing, ensure artifacts and their corresponding metadata are uploaded consistently to the repository.

## 10. Selecting Artifact Classifiers When Declaring Dependencies

### 10.1. In Maven

Standard dependency:

```xml
<dependency>
  <groupId>com.example</groupId>
  <artifactId>order-service</artifactId>
  <version>2.4.0</version>
</dependency>
```

This declaration requests the primary artifact per metadata, usually a JAR in a project with `jar` packaging.

To request an artifact with a specific classifier, you can declare:

```xml
<dependency>
  <groupId>com.example</groupId>
  <artifactId>order-service</artifactId>
  <version>2.4.0</version>
  <classifier>tests</classifier>
  <type>jar</type>
  <scope>test</scope>
</dependency>
```

The declaration above selects the JAR with classifier `tests`. With type `test-jar`, Maven applies the default mapping rule described earlier; use one consistent declaration style to avoid requesting the wrong artifact.

### 10.2. In Gradle

Gradle can declare dependency artifacts with classifiers using map notation or artifact configuration. Example map notation:

```groovy
dependencies {
    testImplementation(
        group: 'com.example',
        name: 'order-service',
        version: '2.4.0',
        classifier: 'tests'
    )
}
```

This is a dependency on the JAR artifact with classifier `tests`. The `testImplementation` configuration is appropriate when the artifact is only needed for testing.

When needing to explicitly specify a different artifact filename, extension, or type, Gradle supports configuring dependency artifacts via the corresponding API. Exact syntax depends on the dependency notation and Gradle version; prefer declaring standard module dependencies and variant metadata rather than hard-coding repository paths.

### 10.3. Classifiers Do Not Replace Variant Selection

Gradle has a variant-aware dependency management mechanism. A module can publish multiple variants, such as API and runtime, or variants targeting different JVM versions. Consumers request an appropriate usage/attribute; Gradle selects the variant based on attributes and metadata.

A classifier is an artifact label attached to a module/version, commonly used for secondary artifacts or Maven-compatibility conventions. It does not replace the full variant system. For example, do not arbitrarily create classifiers like `java8`, `java17`, `api`, or `runtime` when Gradle's model can express those distinctions using attributes and variants.

## 11. File Dependencies and Module Artifacts

A project can directly reference a local JAR file:

```groovy
dependencies {
    implementation(files('libs/vendor-library.jar'))
}
```

This is a file dependency. Gradle knows the file path, but lacks full module metadata such as GAV, POM, or Gradle Module Metadata. Therefore, transitive dependencies of that JAR file are not automatically resolved from module metadata.

In contrast, a module dependency:

```groovy
dependencies {
    implementation('com.example:order-service:2.4.0')
}
```

is resolved from repositories and corresponding metadata. Metadata tells the build tool the module, version, dependencies, and selected artifact/variant.

If a classifier or secondary artifact is needed, publish and consume it through module metadata. Dropping a JAR into `libs/` via a file path does not carry over classifier rules or the original module's dependency graph.

## 12. Distinguishing Classifiers from Versions and Appendices

A classifier is not a version. For example:

```text
order-service-2.4.0-sources.jar
               ^^^^^ ^^^^^^^
               |     classifier
               version
```

`2.4.0` is the module version. `sources` is the artifact classifier. If the version changes to `2.5.0`, all artifacts of the module can be published with the new version:

```text
order-service-2.5.0.jar
order-service-2.5.0-sources.jar
order-service-2.5.0-javadoc.jar
```

A classifier is also not necessarily an appendix. In Gradle, `archiveAppendix` and `archiveClassifier` are two separate properties. Both can affect the filename, but `classifier` carries meaning in identifying published artifacts.

Do not stuff environment names, build dates, or commit hashes into a classifier when that is actually a versioning scheme. Choose clear version and classifier conventions so repositories can manage artifacts consistently.

## 13. Conventions for Naming Classifiers

Classifiers are typically short, readable strings that remain stable and meaningful to consumers. For example:

```text
sources
javadoc
tests
linux-x86_64
windows-x86_64
```

When defining a classifier, determine:

- What content does the artifact hold?
- Which consumers need it?
- Can it be regenerated from the primary artifact or source?
- Does it need to be distinguished by platform, architecture, purpose, or content set?
- Is the classifier stable across versions or just a temporary label?

Avoid using multiple spellings for the same concept, such as `source`, `sources`, and `src` across different modules without reason. Consistent conventions help consumers know the exact classifier to request.

## 14. Artifact Naming and Reproducibility

Artifact names are part of the distribution contract. If builds from the same source and version produce unstable filenames, publishing pipelines and consumers can run into trouble.

For example, do not arbitrarily use the current timestamp as a classifier:

```text
order-service-2.4.0-20261113-101500.jar
```

unless that is an intentional versioning convention. For regular release artifacts, version and classifier should remain stable; build metadata that varies per build should be managed separately if traceability is needed.

Gradle archive tasks support declaring filename components and allow setting the complete name via `archiveFileName`. When overriding `archiveFileName`, understand that it may cause the filename to no longer reflect the version/classifier by convention. If publication metadata still describes a classifier while the filename is arbitrarily overridden, verify that the publication still points to the right artifact.

With Maven, plugins may allow configuring the final name or classifier. Do not change the output name by renaming the file after the plugin has registered the artifact if publication metadata still references the old name.

## 15. Common Pitfalls

| Symptom | Common Cause | How to Check or Fix |
|---|---|---|
| Consumer cannot find `sources.jar` | Sources artifact was not built or not published | Check task/plugin generating sources and repository contents |
| Dependency downloads main JAR instead of test JAR | Missing classifier or wrong `type` declared | Check dependency metadata and `tests` classifier |
| Filename has `.jar` but consumer cannot use it | Archive contents do not match expected role or metadata is missing | Check archive entries, publication, and dependency graph |
| Maven creates `-tests.jar` file but POM dependency does not select it | Consumer did not declare `test-jar`/classifier properly | Check `<type>test-jar</type>` or `<classifier>tests</classifier>` |
| Gradle does not publish custom artifact | Archive task was not added to publication | Check `artifact(tasks.named(...))` and publication tasks |
| Secondary artifact overwrites primary artifact | Empty classifier or colliding output filenames | Set a distinct classifier and check archive filenames |
| Two artifacts have different contents under the same coordinates | Version/classifier/extension fails to distinguish them | Redesign stable coordinates and classifiers |
| Local file dependency lacks transitive dependencies | File dependencies have no module metadata | Use module publications or declare dependencies explicitly |
| Confusing `test-jar` with a file extension | Confusing Maven artifact type with filename extension | Understand mapping of `test-jar` type to JAR + `tests` classifier |
| Wrong variant selected for production artifact | Consumer and publication have mismatched attributes/metadata | Inspect Gradle variants, attributes, and module metadata |

## 16. Workflow for Tracing an Artifact

When you need to find out how a file is created and consumed, follow these steps:

1. **Identify module and version:** locate `group`, `artifactId`/module name, and `version`.
2. **Identify primary vs. secondary artifact:** check whether the classifier is empty or present.
3. **Identify file format:** check the extension and actual archive contents.
4. **Find the task creating the artifact:** e.g., `jar`, `sourcesJar`, `javadocJar`, `testJar`, `war`, or a custom ZIP task.
5. **Check the publication:** confirm the artifact is added to a Maven publication or repository metadata.
6. **Check consumers:** see which classifier/type or variant the dependency declaration requests.
7. **Check repository metadata:** confirm the artifact file and POM/module metadata exist together.

A correctly named file is not guaranteed to be published or selected by consumers. Inspect the generating task, the publication, and the metadata together.

## 17. Summary

An artifact is a product created or distributed by a build. Type describes the product kind within the build/dependency model; extension describes the file format; classifier distinguishes secondary artifacts from the primary artifact of the same module and version. A single module can publish multiple artifacts such as a primary JAR, sources JAR, Javadoc JAR, and test JAR.

In Maven, module coordinates consist of `groupId`, `artifactId`, and `version`; classifier and extension distinguish individual artifacts. Project `packaging`, dependency `type`, `classifier`, and `extension` each follow distinct rules. In particular, `test-jar` typically maps to a JAR with classifier `tests`.

In Gradle, archive tasks provide properties such as `archiveBaseName`, `archiveVersion`, `archiveClassifier`, `archiveExtension`, and `archiveFile`. Java components can produce sources/Javadoc JARs, and publications can attach custom artifacts. Gradle variants and attributes provide a richer selection mechanism than classifiers alone.

When designing artifacts, choose the extension matching the format, use stable and meaningful classifiers, declare publications and metadata consistently, and verify that consumers select the intended product. Doing so helps builds, repositories, and dependent modules understand exactly what every generated file is meant for.
