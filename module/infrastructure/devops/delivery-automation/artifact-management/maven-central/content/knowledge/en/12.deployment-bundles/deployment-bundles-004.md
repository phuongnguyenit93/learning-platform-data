# Distinguishing Requirements for JAR Components vs. pom-Packaged Components

In Maven, the `<packaging>` field determines the main artifact type a project produces and the default goals bound to the build lifecycle. Two common types when preparing a release to Maven Central are **`jar`** and **`pom`**. Projects with `jar` packaging produce bytecode libraries for other applications to use; projects with `pom` packaging publish the POM file itself, typically to share configuration, coordinate multiple modules, or manage dependency versions.

Both project types have GAV coordinates and can be installed or deployed as Maven artifacts, yet their output sets and required checks differ. Applying JAR requirements to a POM-only artifact can cause a team to try building a meaningless empty JAR. Conversely, treating a JAR library like a POM-only artifact leaves consumers with no bytecode to compile and run.

This lesson belongs to the **Deployment Bundles** section of the JVM library consumption and publishing workflow. After this lesson, you will be able to:

- Identify the main artifact and lifecycle corresponding to `jar` or `pom`.
- Determine when the main JAR, sources JAR, and Javadoc JAR are needed vs. when only the POM is needed.
- Prepare metadata, dependencies, signatures, and checksums appropriate to each publication type.
- Distinguish parent POM, BOM, and aggregator POM when deciding whether to publish a POM-only artifact.
- Inspect the file set before feeding it into the Maven Central release pipeline.

## 1. What Does `packaging` Indicate?

A Maven project is identified by coordinates:

```text
groupId:artifactId:version
```

Example:

```text
com.acme.platform:date-utils:1.2.0
```

In the POM:

```xml
<groupId>com.acme.platform</groupId>
<artifactId>date-utils</artifactId>
<version>1.2.0</version>
<packaging>jar</packaging>
```

`groupId`, `artifactId`, and `version` identify the project; `packaging` specifies the main artifact type. If `<packaging>` is omitted, Maven defaults to `jar` for regular projects.

The two values examined here:

- `jar`: the main artifact is a JAR file, usually containing compiled Java classes and resources.
- `pom`: the main artifact is a POM file, producing no bytecode JAR in the default lifecycle.

**A POM is metadata for every Maven artifact**, even when packaging is `jar`. The difference lies in the main artifact produced and default build goals, not in whether a JAR project has a POM.

## 2. `jar` Packaging: Publishing Bytecode Libraries

For a Java library, the POM can declare:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.acme.platform</groupId>
    <artifactId>date-utils</artifactId>
    <version>1.2.0</version>
    <packaging>jar</packaging>

    <name>Acme Date Utilities</name>
    <description>Utilities for date and time processing on the JVM.</description>
    <url>https://example.org/projects/date-utils</url>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.14.0</version>
        </dependency>
    </dependencies>
</project>
```

URLs and namespaces in the example only illustrate structure; real release projects must use verified organization details and namespaces.

With `jar` packaging, the default lifecycle includes steps for compiling, testing, packaging the JAR, and installing/deploying artifacts. When running:

```sh
mvn clean package
```

Maven typically generates:

```text
target/
├── classes/
├── date-utils-1.2.0.jar
└── ...
```

The main JAR holds bytecode and runtime resources. The corresponding POM describes GAV, metadata, and dependencies for consumers to resolve. On deploy, the main JAR and its POM form the core artifact set of the library.

### Common Attached Artifacts

Besides the main JAR, a library project can also publish:

| Artifact | Example filename | Role |
|---|---|---|
Main JAR | `date-utils-1.2.0.jar` | Bytecode and runtime resources |
Sources JAR | `date-utils-1.2.0-sources.jar` | Source code for IDEs and debugging |
Javadoc JAR | `date-utils-1.2.0-javadoc.jar` | HTML API documentation |
POM | `date-utils-1.2.0.pom` | Metadata and dependencies |

Sources and Javadoc JARs are usually generated via plugins or separate configuration; do not assume they appear automatically merely because packaging is `jar`. Example common Maven goals:

```sh
mvn source:jar
mvn javadoc:jar
```

In an actual release workflow, plugins are configured with explicit versions and can bind goals to the `package` or `verify` lifecycle phases. If publishing rules require sources/Javadoc, confirm they are generated cleanly and attached to the exact publication before signing.

### Checking JAR Contents

```sh
jar tf target/date-utils-1.2.0.jar
jar tf target/date-utils-1.2.0-sources.jar
jar tf target/date-utils-1.2.0-javadoc.jar
```

The main JAR must contain required `.class` files; the sources JAR must contain corresponding source files; the Javadoc JAR must contain HTML and API lookup pages. Having filenames with matching classifiers yet empty contents or wrong versions still results in an invalid release package.

## 3. `pom` Packaging: Publishing Metadata, Not Bytecode

A POM-only artifact has GAV coordinates like any other artifact:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.acme.platform</groupId>
    <artifactId>platform-bom</artifactId>
    <version>2.0.0</version>
    <packaging>pom</packaging>

    <name>Acme Platform BOM</name>
    <description>Managed dependency versions for Acme JVM libraries.</description>
    <url>https://example.org/platform</url>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.apache.commons</groupId>
                <artifactId>commons-lang3</artifactId>
                <version>3.14.0</version>
            </dependency>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>5.10.2</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
```

The main artifact of this project is:

```text
platform-bom-2.0.0.pom
```

No `platform-bom-2.0.0.jar` is produced by the default lifecycle. This is the right outcome: a BOM supplies a list of managed versions, not a bytecode library for the JVM to load.

When a consumer imports the BOM:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.acme.platform</groupId>
            <artifactId>platform-bom</artifactId>
            <version>2.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

the consumer can use managed versions without repeating them on every dependency. A BOM **does not automatically add** Commons Lang or JUnit to the classpath; the consumer must still declare needed libraries in `<dependencies>`.

### Lifecycle of `pom` Packaging

`pom` packaging does not have the same default compile/test/package JAR goals as `jar` packaging. Key default lifecycle goals for `pom` packaging focus on installing and deploying the POM. Therefore:

- `mvn package` does not produce a bytecode JAR for a POM-only project.
- `mvn install` can install the POM into the local Maven repository.
- `mvn deploy` can deploy the POM-only artifact to a configured repository.
- If separate checks are desired, configure plugin executions or validate the POM with appropriate goals; do not expect JAR compile/test phases to appear automatically.

Example:

```sh
mvn clean install
```

After installation, the POM artifact can be referenced by other projects via GAV and the local repository.

## 4. Parent POM, BOM, and Aggregator: Which Ones Need Publishing?

Not every POM with `packaging=pom` needs to go to Maven Central. The decision depends on the POM's role and whether external consumers need to resolve that artifact.

### Parent POM

A parent POM provides inherited configuration such as properties, `dependencyManagement`, `pluginManagement`, and project metadata. If a published child library's POM still retains the reference:

```xml
<parent>
    <groupId>com.acme.build</groupId>
    <artifactId>platform-parent</artifactId>
    <version>1.0.0</version>
</parent>
```

external consumers need to download the parent POM to construct the effective model. Therefore, the parent POM must be installed or published to a repository accessible by consumers under the exact GAV, unless the published POM is processed to remove that external parent reference.

A parent POM is a POM-only artifact. It does not need a main JAR, sources JAR, or Javadoc JAR merely to fulfill its configuration-inheritance role.

### BOM

A BOM is published for consumers to import into `dependencyManagement`. Therefore, a BOM needs a valid POM, stable version, and tested list of dependency versions. It does not need a bytecode JAR or Javadoc JAR because the BOM itself exposes no Java API.

### Aggregator POM

An aggregator POM uses `<modules>` to coordinate a Maven reactor:

```xml
<packaging>pom</packaging>

<modules>
    <module>date-utils</module>
    <module>json-utils</module>
</modules>
```

If an aggregator serves only internal builds and is not referenced by consumers as a parent/BOM, it usually does not need to be published as a public dependency. However, if the root POM also acts as a parent referenced by child modules or is intended by the organization as a public artifact, it may need to be published.

When running `mvn deploy` from an aggregator, the aggregator project is a project in the reactor and its POM-only artifact may be deployed per configuration. Therefore, explicitly define which artifacts in the reactor are permitted to publish; do not let an internal POM appear on a public repository simply because `deploy` was invoked at the root.

## 5. Comparing Requirements for `jar` and `pom`

| Item | `jar` project | `pom` project |
|---|---|---|
Main artifact | JAR containing bytecode/resources | POM XML |
POM metadata | Yes | Yes |
GAV | Yes | Yes |
Default JAR compile/test/package | Has Java/JAR lifecycle goals | No default JAR lifecycle |
Sources JAR | Usually generated for public libraries when workflow requires | Not required for POM-only artifacts |
Javadoc JAR | Usually generated for libraries with Java APIs when workflow requires | Not required for POM-only artifacts |
Dependencies in POM | Describes libraries needed by consumers to compile/runtime/test per scope | Can contain `dependencyManagement`; parent POMs can also have inherited dependencies |
Signatures | Sign JAR, POM, and attached artifacts per release policy | Sign the POM artifact per applicable workflow |
Checksums | Verify against JAR and related published files | Verify against POM and related published files |
Consumer usage | Adds bytecode to classpath | Inherits configuration or imports dependency versions, depending on POM role |

From the table above, we can conclude:

- Do not create an empty JAR just to make a POM-only publication look like a JAR library.
- Do not skip POM metadata or signatures merely because the project has no bytecode.
- Do not generate fake sources/Javadoc JARs for a POM-only artifact.
- If a POM-only artifact is published, verify consumers genuinely need it and the POM has appropriate public content.

## 6. Metadata, Signatures, and Checksums by Artifact Type

### POM Metadata

Every Maven publication needs a POM describing coordinates and metadata. For both `jar` and `pom` packaging, check fields required by publishing rules such as:

- `name`, `description`, `url`.
- `licenses` and `developers` details.
- `scm` pointing to the appropriate source repository.
- Accurate dependencies and scopes.
- Resolvable parent/BOM references.

A `jar` project's POM typically describes dependencies consumers need to use the library. A BOM's POM focuses on `dependencyManagement`. An aggregator's POM may mainly describe `modules` for the reactor, yet the `modules` section does not automatically become consumer dependencies.

### Signatures and Checksums

If the release workflow requires OpenPGP signatures, you must sign the exact artifacts belonging to the publication. For a JAR project, that set typically includes the main JAR, POM, and attached artifacts such as sources/Javadoc if present. For a POM-only project, the main artifact is the POM, so the signing set has no main JAR.

Example:

```text
date-utils-1.2.0.jar
date-utils-1.2.0.jar.asc
date-utils-1.2.0.pom
date-utils-1.2.0.pom.asc

platform-bom-2.0.0.pom
platform-bom-2.0.0.pom.asc
```

The list above is a minimal example. Publishing tools may require also signing sources/Javadoc, Gradle Module Metadata, or other components. Follow the inventory and rules of your current publishing portal.

Checksums detect byte differences between copies; signatures bind contents to a signing key. Never modify a POM or JAR after signing while keeping the old signature. If changes are made, regenerate the signature for the new file and re-verify.

## 7. Pre-Deploy Checks

### For a JAR Project

```sh
mvn clean verify
mvn package
jar tf target/date-utils-1.2.0.jar
```

Check:

1. Build and tests pass.
2. Main JAR has accurate bytecode/resources.
3. Sources/Javadoc JARs were generated if required by the workflow.
4. Final POM has accurate dependencies, scopes, and metadata.
5. Signatures and checksums correspond to the final files.

### For a POM Project

```sh
mvn help:effective-pom
mvn clean install
```

Check:

1. `packaging` is `pom` matching its purpose.
2. If a parent, children can resolve the parent and inherit expected configuration.
3. If a BOM, consumers can import the BOM and versions are managed accurately.
4. If an aggregator, module paths are valid and the reactor runs cleanly.
5. The POM-only artifact has metadata and signatures per release workflow.

For a parent POM or BOM used by consumers, create a sample consumer and verify Maven resolves the POM from a test repository or local repository. Do not rely solely on the parent project building cleanly by itself.

### Checking the Deployed File Structure

A Maven repository directory for a JAR artifact can contain:

```text
com/acme/platform/date-utils/1.2.0/
├── date-utils-1.2.0.pom
├── date-utils-1.2.0.pom.asc
├── date-utils-1.2.0.jar
├── date-utils-1.2.0.jar.asc
├── date-utils-1.2.0-sources.jar
├── date-utils-1.2.0-sources.jar.asc
├── date-utils-1.2.0-javadoc.jar
└── date-utils-1.2.0-javadoc.jar.asc
```

A POM-only BOM can contain:

```text
com/acme/platform/platform-bom/2.0.0/
├── platform-bom-2.0.0.pom
└── platform-bom-2.0.0.pom.asc
```

Additional checksum or metadata files may be generated or required by the repository/tooling per workflow. Both directory trees are illustrative examples, not rigid lists for every publication.

## 8. Common Mistakes

| Symptom | Possible cause | Remedy |
|---|---|---|
Project needs a runnable library yet publishes only a POM | Mistakenly set `packaging=pom` | Use `jar` for modules providing bytecode |
No JAR after `mvn package` | Project uses `pom` packaging | Check purpose; if it is a BOM/parent, this is normal |
Consumer cannot resolve parent | Parent POM not yet published or wrong GAV | Publish parent POM or verify published POM was flattened properly |
BOM imported yet dependencies do not appear | BOM only manages versions, does not auto-add dependencies | Declare needed libraries inside `<dependencies>` |
Aggregator POM appears unexpectedly in repository | `mvn deploy` deployed the root project in the reactor | Identify which projects to deploy; use intentional deploy profiles/configuration |
Library missing sources/Javadoc JARs | Attached-artifact plugins not configured | Add and verify source/Javadoc plugins before release |
POM-only artifact asked for Javadoc | Applied JAR checklist to a POM | Identify main artifact as POM; generate docs only if separate API docs need publishing |
Invalid signature after editing POM | POM modified after signing | Re-sign the final POM and verify |
Published POM missing metadata | Checked only source POM or checked only JAR | Inspect the exact deployed POM and public metadata fields |

## 9. Self-Check Exercises

**Exercise 1.** A project has `<packaging>pom</packaging>` and `<dependencyManagement>` managing Jackson versions. Why is there no JAR after `mvn package`?

**Answer:** Because the project's main artifact is the POM; the default lifecycle does not generate a bytecode JAR for `pom` packaging. This is expected behavior for a BOM.

**Exercise 2.** A Java library exposes public classes and methods for other applications to call. Which packaging should be used?

**Answer:** `jar`, because the project must produce a JAR containing compiled classes. The accompanying POM describes dependencies and metadata.

**Exercise 3.** A parent POM contains only properties and `pluginManagement`. Are a sources JAR and Javadoc JAR needed?

**Answer:** Not just to fulfill the parent POM role. You must publish the parent POM if consumer/child POMs reference it and consumers must resolve the parent.

**Exercise 4.** A root aggregator has `pom` packaging and lists three modules. Should the root POM be published?

**Answer:** It depends on its role. If the root only coordinates internal builds, it usually does not need publishing. If it also serves as a parent or BOM used by consumers, or is a public artifact with its own purpose, it must be published with matching metadata and checks.

**Exercise 5.** Does a POM-only BOM need a signature?

**Answer:** If the release process requires artifact signing, the published POM file itself must be signed. Lacking a JAR does not remove the requirement to protect the integrity of the POM artifact.

## 10. Deployment Package Selection Checklist

Before packaging and deploying, answer:

- [ ] Does the project provide bytecode for consumers to call? If yes, packaging is usually `jar`.
- [ ] Does the project provide only inherited configuration, a version set, or reactor coordination? If yes, consider `pom`.
- [ ] Does the final POM have accurate GAV and public metadata?
- [ ] Are dependencies, scopes, and parent/BOM references resolvable?
- [ ] For `jar`, have sources/Javadoc JARs been generated if required by the workflow?
- [ ] For POM-only, have you avoided creating dummy JARs and verified the exact POM artifact?
- [ ] Have publication artifacts been signed and checksummed per requirements?
- [ ] Is the publisher deploying only the projects/modules intended for release?
- [ ] Have you tested consuming the artifact from a test repository or Maven local?

Properly distinguishing `jar` and `pom` helps choose the right deployment package for a project's role. **`jar` packaging** provides bytecode and can carry sources/Javadoc; **`pom` packaging** publishes metadata for inheriting configuration, managing versions, or coordinating modules. Both require valid GAVs, valid POMs, and appropriate integrity verification before releasing to Maven Central.
