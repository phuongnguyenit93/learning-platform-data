# Role of Packaging, File Extension, and Classifier

In the Maven ecosystem, a JVM library is identified first by its **GAV** coordinates: `groupId`, `artifactId`, and `version`. However, a single library version can be published as multiple files: an executable/code JAR, a sources JAR, a Javadoc JAR, a POM, or a platform-specific file. To read files properly in a Maven repository and avoid errors when integrating Maven, Gradle, and CI/CD, you must distinguish **`packaging`**, **file extension**, and **`classifier`**.

This lesson belongs to the **Artifact Identification** chapter of the **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL** module, focusing on distributing JVM libraries to Maven Central with clear coordinates, proper POMs, accompanying files, signatures, and post-publish verifiability.

## 1. From GAV Coordinates to a Specific Artifact File

Suppose an illustrative library uses:

| Component | Example value | Meaning |
| --- | --- | --- |
| `groupId` | `org.acme.libs` | Group/namespace owning the library |
| `artifactId` | `vector-core` | Module/library name within the group |
| `version` | `1.2.0` | Published version |

The GAV is `org.acme.libs:vector-core:1.2.0`. In a Maven 2 layout-compatible repository, files for this version are arranged as:

~~~text
<repository-root>/
  org/acme/libs/vector-core/1.2.0/
    vector-core-1.2.0.pom
    vector-core-1.2.0.jar
    vector-core-1.2.0-sources.jar
    vector-core-1.2.0-javadoc.jar
~~~

Here, dots in `groupId` become directories; `artifactId` and `version` form the rest of the path. This is an illustrative example: when actually publishing to Maven Central, the namespace must be under the publisher's verified control.

**GAV identifies the module and version; classifier together with extension pinpoint the exact file belonging to that version.** Files `-sources.jar` and `-javadoc.jar` still belong to the same GAV, not two different versions or two different `artifactId`s.

## 2. `packaging`: Project Type and Packaging Lifecycle

`packaging` is a property of a **Maven project**, declared via the `<packaging>` element in `pom.xml`. Maven uses it to select default lifecycle steps and the primary artifact type produced. If omitted, Maven defaults to `jar`.

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>org.acme.libs</groupId>
  <artifactId>vector-core</artifactId>
  <version>1.2.0</version>
  <packaging>jar</packaging>
</project>
~~~

Common packaging types:

| `packaging` | Typical primary artifact | Use case |
| --- | --- | --- |
| `jar` | `.jar` | Standard Java/Kotlin library; Maven default |
| `pom` | `.pom` file | Parent POM, multi-module aggregator project, or version-managing BOM |
| `war` | `.war` | Web application packaged as WAR |
| `maven-plugin` | `.jar` | Plugin running in Maven; contains plugin metadata/descriptors |
| `ear` | `.ear` | Jakarta/Java EE application deployment package |

The `maven-plugin` example shows **you cannot deduce file extension merely by prepending a dot to the packaging value**: a `maven-plugin` project normally publishes a primary artifact as a JAR. Plugin-contributed packaging types (such as `bundle`) can also produce `.jar` files.

With `packaging=pom`, do not expect a JAR containing module classes. A Maven BOM typically uses `pom` packaging and supplies dependency versions via `<dependencyManagement>`; to import a BOM, projects use a dependency declaration with `<type>pom</type>` and `<scope>import</scope>`.

**Note:** Every standard JAR-publishing module still needs a POM file describing metadata for consumers. A `.pom` accompanying a JAR does not mean the project uses `packaging=pom`.

## 3. Extension: Actual File Format in the Repository

**Extension** is the suffix at the end of a filename, such as `.jar`, `.pom`, `.war`, `.aar`, or `.zip`. Dependency resolution tools rely on the requested file info to locate the right URL in the repository.

Examples:

- `vector-core-1.2.0.jar`: primary artifact with extension `jar`.
- `vector-core-1.2.0-sources.jar`: auxiliary artifact with extension `jar`.
- `vector-core-1.2.0.pom`: POM metadata with extension `pom`.
- `vector-core-1.2.0-docs.zip`: hypothetical auxiliary artifact with extension `zip`.

In Maven, a **dependency's** `<type>` element is not synonymous with a **project's** `<packaging>` tag. `type` describes the artifact kind the dependency wants to retrieve; Maven maps it to an extension and, for some types, a default classifier. For example, `<type>test-jar</type>` maps to extension `jar` and classifier `tests`.

When `<type>` is omitted, a typical Maven dependency defaults to `jar`. Thus, to consume an auxiliary ZIP file, specify the appropriate type and classifier if that artifact exists:

~~~xml
<dependency>
  <groupId>org.acme.libs</groupId>
  <artifactId>vector-core</artifactId>
  <version>1.2.0</version>
  <classifier>docs</classifier>
  <type>zip</type>
</dependency>
~~~

This declaration looks up `vector-core-1.2.0-docs.zip`; it does **not** create the ZIP file itself and will fail if the publisher did not publish that file.

## 4. Classifier: Distinguishing Variants Under the Same GAV

**Classifier** is a string appended to an artifact's filename to distinguish it from the primary artifact at the same `groupId`, `artifactId`, `version`. Standard filename convention:

~~~text
Primary artifact:   artifactId-version.extension
Auxiliary artifact: artifactId-version-classifier.extension
~~~

The classifier sits **before the extension**, separated by a hyphen. Without a classifier, tools typically select the primary artifact for default JAR dependency declarations.

| Filename | Classifier | Extension | Role |
| --- | --- | --- | --- |
| `vector-core-1.2.0.jar` | None | `jar` | Primary binary for library users |
| `vector-core-1.2.0-sources.jar` | `sources` | `jar` | Source code for reading/debugging in IDEs |
| `vector-core-1.2.0-javadoc.jar` | `javadoc` | `jar` | API documentation |
| `vector-core-1.2.0-tests.jar` | `tests` | `jar` | Packaged test classes/helpers, if published by the project |
| `vector-core-1.2.0-linux-x86_64.jar` | `linux-x86_64` | `jar` | Platform-specific variant, if applicable |

Classifier is an **auxiliary artifact naming convention**, not automatic proof of variant compatibility. For example, `linux-x86_64` is just a label; authors must still ensure contents genuinely match that OS and architecture.

A `classifier + extension` pair must uniquely identify a file at a GAV in a release. Two files with the same GAV, classifier, and extension collide in Maven layout, even if their contents differ.

### 4.1. Consuming the Primary Artifact

Standard Maven dependency:

~~~xml
<dependency>
  <groupId>org.acme.libs</groupId>
  <artifactId>vector-core</artifactId>
  <version>1.2.0</version>
</dependency>
~~~

Maven fetches the POM to read metadata and resolve transitive dependencies, then retrieves the primary binary `vector-core-1.2.0.jar` (assuming the module publishes that binary JAR).

### 4.2. Consuming a Classified Artifact

To select a `-tests.jar` artifact if the publisher actually provides one:

~~~xml
<dependency>
  <groupId>org.acme.libs</groupId>
  <artifactId>vector-core</artifactId>
  <version>1.2.0</version>
  <type>test-jar</type>
  <scope>test</scope>
</dependency>
~~~

With Maven's standard artifact type `test-jar`, Maven uses classifier `tests` and extension `jar`. You can express the same file request with `<classifier>tests</classifier>` and `<type>jar</type>`, though `type=test-jar` already carries this mapping. Having a `-tests.jar` present does not cause Maven to automatically add it to the classpath of ordinary dependencies.

`sources` and `javadoc` JARs are primarily for developer tools/IDEs. Library users do not need to declare them as runtime dependencies to compile and run applications.

## 5. Example: Producing Artifacts With Maven

In a Maven project with `jar` packaging, `mvn package` builds the primary JAR (assuming valid source and config). To also package source code and Javadoc, bind plugins to the lifecycle:

~~~xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-source-plugin</artifactId>
      <version>3.3.1</version>
      <executions>
        <execution>
          <id>attach-sources</id>
          <goals><goal>jar-no-fork</goal></goals>
        </execution>
      </executions>
    </plugin>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-javadoc-plugin</artifactId>
      <version>3.11.2</version>
      <executions>
        <execution>
          <id>attach-javadocs</id>
          <goals><goal>jar</goal></goals>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
~~~

This snippet sits inside `<project>` of `pom.xml`. When the plugins run cleanly, three JARs with distinct roles are created/attached to the project: primary JAR, `-sources.jar`, and `-javadoc.jar`. Plugin versions are concrete config examples; verify compatibility with your project's JDK and build setup.

To publish a test JAR, Maven provides the `maven-jar-plugin:test-jar` goal; configuring that goal is a separate decision because it exposes extra test code or helpers to users. Do not treat `tests` as a mandatory Maven Central artifact.

**Distinguishing steps:** `package` creates files; `install` puts artifacts into the machine's local repository; and `deploy` sends attached artifacts to the configured repository. A Maven Central release pipeline must also handle namespace rights, POM metadata, signatures, and submission/approval workflows.

## 6. Example: Producing Artifacts With Gradle

In Gradle, when using `java-library` together with `maven-publish`, the **publication** determines published artifacts and metadata. Projects do not need a Maven `<packaging>` property in the build script to produce an ordinary JAR. Example `build.gradle.kts`:

~~~kotlin
plugins {
    `java-library`
    `maven-publish`
    signing
}

group = "org.acme.libs"
version = "1.2.0"

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "vector-core"
        }
    }
}
~~~

The `mavenJava` publication takes the Java component and can publish the primary JAR, sources JAR, Javadoc JAR, and generated POM. Normally `withSourcesJar()` and `withJavadocJar()` create artifacts tagged with classifiers `sources` and `javadoc` respectively.

The `signing` plugin is only applied in this example; to sign a real release, configure keys and select which publication to sign, e.g., via `signing { sign(publishing.publications["mavenJava"]) }` with a CI-protected key provisioning method. This example illustrates artifact, extension, and classifier relationships rather than a complete Maven Central publishing config.

If attaching an extra custom ZIP artifact to a publication, users need to know its exact classifier and extension to fetch it. Publishing extra files without clear consumption docs easily causes confusion and resolution errors.

## 7. Impact When Publishing and Verifying on Maven Central

Maven Central stores multiple artifacts under a single GAV; what must be verified is consistency across the **POM and every actual file**. For instance, after publishing the illustrative version, someone can verify:

1. **Coordinates and path:** `org.acme.libs:vector-core:1.2.0` maps cleanly to `org/acme/libs/vector-core/1.2.0/`. The namespace is verified by its owner.
2. **Primary artifact:** `vector-core-1.2.0.jar` opens, contains expected classes, and ordinary Maven/Gradle dependencies resolve cleanly.
3. **Auxiliary artifacts:** `-sources.jar` holds matching source code for the same version; `-javadoc.jar` holds API documentation; classifier names are exact.
4. **POM:** `vector-core-1.2.0.pom` accurately describes GAV, dependencies, project info, licenses, developers, and SCM per applicable Maven Central requirements.
5. **Signatures and integrity:** files requiring signing have valid `.asc` signatures; checksums can be cross-checked if provided. The `.asc` suffix denotes a signature file for an artifact, **not a classifier**.
6. **Resolution from public repository:** try fetching the exact GAV with Maven/Gradle from Maven Central; check any required classifier variants before announcing the release.

For the files above, these names carry different meanings:

~~~text
vector-core-1.2.0.jar             <- primary binary
vector-core-1.2.0.jar.asc         <- signature of primary binary
vector-core-1.2.0-sources.jar     <- artifact with classifier=sources
vector-core-1.2.0-sources.jar.asc <- signature of sources JAR
vector-core-1.2.0.pom             <- module metadata
~~~

Do not treat `.asc` as a packaging type or `sources.jar.asc` as a Maven extension declared for a dependency. Signatures accompany files needing verification; dependency resolvers still fetch `.jar`, `.pom`, etc. based on requested coordinates.

A common CI/CD mistake is uploading only `vector-core-1.2.0.jar` and assuming publishing is done. Maven Central requires metadata and release files fitting the project type; for typical Java libraries, sources/Javadoc and signatures are essential parts of the published artifact set. Specific requirements must be checked against Maven Central rules at release time.

## 8. Common Confusions and Remediation

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| `<packaging>jar</packaging>` declared yet `-sources.jar` missing | Packaging does not generate sources JAR automatically | Check source plugin or `withSourcesJar()`, and published file list |
| Dependency has `<classifier>sources</classifier>` yet app fails at runtime | Sources JAR holds source code, not compiled classes | Point runtime dependency to primary artifact; let IDE fetch sources separately |
| Project uses `<packaging>pom</packaging>` with no JAR | POM packaging mainly publishes metadata | Check whether this is a BOM/parent/aggregator or a code module |
| `<type>test-jar</type>` gives artifact-not-found error | Test JAR was not published | Verify `-tests.jar` exists and test-JAR goal ran |
| Need a ZIP yet used default dependency declaration | Resolver looks for JAR by default | Declare `<type>zip</type>` with classifier if ZIP was published |
| Changing classifier or extension after release | Physical artifact path changes | Treat as a distribution interface change; adjust consumer configs and versioning |

### Rules to Remember

- **`packaging`**: Maven project type and primary artifact build lifecycle.
- **Extension**: actual file format/suffix stored and downloaded.
- **Classifier**: label distinguishing auxiliary artifacts at the same GAV, placed before the extension in filenames.
- **`type` in dependency**: requested artifact kind; Maven can map `type` to extension and classifier.

## 9. Self-Check

**Question 1.** In `vector-core-1.2.0-javadoc.jar`, what are the GAV, classifier, and extension?

**Answer:** `org.acme.libs:vector-core:1.2.0` (per the example GAV), classifier `javadoc`, extension `jar`.

**Question 2.** A `maven-plugin` project produces a `.jar`. Is this a packaging misconfiguration?

**Answer:** No. `maven-plugin` determines project type and build steps; the primary artifact of a Maven plugin normally has extension `.jar`.

**Question 3.** If a repository holds only `vector-core-1.2.0.jar` and `vector-core-1.2.0.pom`, will a dependency with `<type>test-jar</type>` work?

**Answer:** No, unless the publisher also added `vector-core-1.2.0-tests.jar` to that version. `type=test-jar` only requests that file; it does not create it.

**Question 4.** Why is `vector-core-1.2.0.jar.asc` not considered an artifact with classifier `asc`?

**Answer:** Because `.asc` is the file extension of the signature for `vector-core-1.2.0.jar`; auxiliary artifact classifier naming follows `artifactId-version-classifier.extension`. Signatures are verification evidence for released files, not library variants for dependency declarations.
