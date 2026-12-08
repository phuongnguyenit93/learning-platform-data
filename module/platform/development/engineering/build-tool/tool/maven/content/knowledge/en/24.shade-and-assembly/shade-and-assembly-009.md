# Distinguishing the Main Artifact from Attached Classified Artifacts in Maven Shade and Assembly

## 1. Objectives and Key Questions

A single Maven project can produce multiple JAR files for the same version:

~~~text
target/artifact-classifier-demo-1.0-SNAPSHOT.jar
target/artifact-classifier-demo-1.0-SNAPSHOT-all.jar
target/artifact-classifier-demo-1.0-SNAPSHOT-jar-with-dependencies.jar
~~~

Yet when another project adds dependency `com.example:artifact-classifier-demo:1.0-SNAPSHOT`, which file will Maven select? When running `mvn install`, which file is installed under coordinates **without a classifier**, and which ones are merely **attached**? Does a file sitting in `target` automatically become an artifact in the repository?

This is the focus of this **Shade and Assembly** Knowledge lesson: **main artifacts** and **attached artifacts with classifiers** represent different variants of the same Maven project, and distinguishing them directly impacts repositories, dependency resolution, and runtime deployment.

After this lesson, you will:

1. Understand Maven coordinates `groupId`, `artifactId`, `version`, `type/extension`, and `classifier`.
2. Distinguish main artifacts, attached artifacts, and unattached output files.
3. Explain `shadedArtifactAttached`, `shadedClassifierName`, and `createDependencyReducedPom` in Shade Plugin.
4. Explain `appendAssemblyId` and assembly descriptor IDs in Assembly Plugin.
5. Build a Java 17 project producing a thin JAR, an attached shaded JAR, and an attached assembly JAR simultaneously.
6. Inspect each JAR's contents, run both executable variants, and verify files installed in the local Maven repository.
7. Write POM dependencies selecting either the main or a classified variant properly.
8. Identify risks around POM metadata, transitive dependencies, `outputFile`, `finalName`, duplicate classes, and lifecycle executions.
9. Select an appropriate release strategy for libraries, standalone apps, or distribution bundles.

Examples use Maven 3.x, JDK 17, Maven Shade Plugin 3.6.2, and Maven Assembly Plugin 3.8.0. These explicit versions are pinned for lesson reproducibility, not claims of being the latest releases.

## 2. What Is the Main Artifact?

A project has POM:

~~~xml
<groupId>com.example</groupId>
<artifactId>artifact-classifier-demo</artifactId>
<version>1.0-SNAPSHOT</version>
<packaging>jar</packaging>
~~~

With `packaging=jar`, the default lifecycle creates the main JAR, typically:

~~~text
target/artifact-classifier-demo-1.0-SNAPSHOT.jar
~~~

The main artifact represents the project's default artifact with no classifier. When Maven `install`/`deploy` succeeds, the main JAR is published under the project's base coordinates.

A consumer using:

~~~xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>artifact-classifier-demo</artifactId>
    <version>1.0-SNAPSHOT</version>
</dependency>
~~~

will select the **main JAR without a classifier** (with default type `jar`). Maven **does not automatically pick the largest JAR**, the JAR labeled `all`, or the JAR suffixed `jar-with-dependencies`.

### Main Artifact Does Not Mean Thin JAR

In a library project, the main JAR is typically a **thin JAR**: containing only the project's own classes/resources while Maven manages external dependencies via the POM.

In an application project, however, Shade Plugin can be configured to **replace** the main artifact with an uber-JAR embedding dependencies. Thus "main" is a role in the project/repository, not a description of file size or composition.

## 3. Attached Artifacts and Classifiers

A Maven project can have **one main artifact** plus additional **attached artifacts**, such as a shaded JAR, assembly archive, sources JAR, Javadoc JAR, or tests JAR.

~~~text
com.example : artifact-classifier-demo : 1.0-SNAPSHOT
                  │
                  ├── Main:
                  │     empty classifier, extension jar
                  │     artifact-classifier-demo-1.0-SNAPSHOT.jar
                  │
                  ├── Attached Shade:
                  │     classifier all, extension jar
                  │     artifact-classifier-demo-1.0-SNAPSHOT-all.jar
                  │
                  └── Attached Assembly:
                        classifier jar-with-dependencies, extension jar
                        artifact-classifier-demo-1.0-SNAPSHOT-jar-with-dependencies.jar
~~~

Classifiers distinguish **variants of the same `groupId`, `artifactId`, and `version`**. They do not create a new project or bump the version. Filenames generally follow the pattern:

~~~text
artifactId-version[-classifier].extension
~~~

The brackets `[-classifier]` denote an optional segment, not literal characters to include.

### Type, Extension, and Classifier Differ

| Attribute | Example | Meaning |
| --- | --- | --- |
| `groupId` | `com.example` | Artifact namespace. |
| `artifactId` | `artifact-classifier-demo` | Artifact/project name. |
| `version` | `1.0-SNAPSHOT` | Version. |
| `type` | `jar` | Dependency type, normally mapped to an extension/artifact handler. |
| `extension` | `jar`, `zip` | File extension in the repository. |
| `classifier` | `all`, `tests`, `sources` | Name distinguishing a variant. |

Examples:

~~~text
app-2.0.jar               # main JAR
app-2.0-all.jar           # classifier=all, extension=jar
app-2.0-sources.jar       # classifier=sources, extension=jar
app-2.0-bin.zip           # classifier=bin, extension=zip
~~~

Do not think `classifier=all` is a Maven scope. Scopes like `compile`, `runtime`, or `test` govern dependency classpaths; classifiers pick a **specific file**.

A `type` can imply a default classifier: `test-jar` normally maps to the JAR with classifier `tests`. However, to select `-all.jar`, specify `classifier` `all`—**do not change `type` to `test-jar`**.

### A Filename Alone Does Not Prove Attachment

Three cases:

| Role | Can a file exist in `target`? | Does `mvn install` install it automatically? |
| --- | --- | --- |
| Main artifact | Yes | Yes, if lifecycle/`install` succeeds. |
| Attached artifact | Yes | Yes, if the plugin attached it to the Maven project and `install` succeeds. |
| Arbitrary unattached output file | Yes | **Not installed merely because the file exists**. |

Hence seeing `target/manual-fat.jar` does not prove Maven will publish it under classifier `fat`. Verify the attachment mechanism and check the repository after `install`.

## 4. Shade Plugin: Replacing Main or Attaching the Shaded JAR

Maven Shade Plugin builds an uber-JAR by merging the project and dependencies, supporting package relocation, resource transformers, and content filtering.

### 4.1. Shade Replaces the Main Artifact

Under standard settings, `shadedArtifactAttached=false` means the shaded JAR **replaces the main artifact**:

~~~xml
<shadedArtifactAttached>false</shadedArtifactAttached>
~~~

Flow:

~~~text
maven-jar-plugin builds thin JAR
          │
          ▼
maven-shade-plugin:shade builds uber-JAR
          │
          ▼
Project's main artifact is reassigned to the shaded JAR
          │
          ▼
mvn install/deploy publishes shaded JAR under coordinates WITHOUT classifier
~~~

Inside `target`, the original thin file may remain renamed as `original-...jar`. A file sitting on disk **does not mean it was attached**.

### 4.2. Shade Attaches a Separate Copy

When keeping the thin main and adding a fat variant:

~~~xml
<shadedArtifactAttached>true</shadedArtifactAttached>
<shadedClassifierName>all</shadedClassifierName>
~~~

Then Maven retains:

~~~text
main     → artifact-classifier-demo-1.0-SNAPSHOT.jar
attached → artifact-classifier-demo-1.0-SNAPSHOT-all.jar
~~~

`all` is a team-chosen classifier, not mandatory. Shade's default `shadedClassifierName` is typically `shaded`. `shadedClassifierName` only determines the classifier name **when attachment is enabled**.

If a producer needs a thin library as the default dependency and a fat variant for standalone execution, **attaching** is usually a clear choice.

### 4.3. `createDependencyReducedPom`: A Trap with a Thin Main

Shade can generate `dependency-reduced-pom.xml` and strip dependencies bundled into the shaded JAR from published `<dependencies>`.

In **replace-main** mode, the reduced POM accurately reflects that the main artifact already embeds dependencies.

In **thin-main + attached-fat** mode, if the shared POM metadata of the thin main drops dependencies, ordinary consumers may fail to receive libraries the thin JAR still requires. Therefore, the demo configures:

~~~xml
<createDependencyReducedPom>false</createDependencyReducedPom>
~~~

The goal is **keeping dependency metadata accurate for the thin main JAR**. There is no rule that every project must turn off the reduced POM; decide based on which artifact is main and your consumer contract.

### 4.4. `outputFile` Is Not an Attachment

Shade Plugin has parameter:

~~~xml
<outputFile>${project.build.directory}/manual-output.jar</outputFile>
~~~

Per `shade:shade` docs, if `outputFile` is specified, the created archive **neither replaces the main artifact nor gets attached**. Related settings such as `shadedArtifactAttached`, `shadedClassifierName`, and reduced POM are ignored in this mode.

Thus, if you use `outputFile` and see a JAR in `target`, do not assume `mvn install` will install that file with a classifier. This is only an **alternative configuration snippet**; do not add it to the runnable POM if you want an attached shaded JAR.

## 5. Assembly Plugin: Assembly ID Becomes the Classifier

Maven Assembly Plugin creates distributions or archives from an **assembly descriptor**. Example built-in descriptor:

~~~xml
<descriptorRefs>
    <descriptorRef>jar-with-dependencies</descriptorRef>
</descriptorRefs>
~~~

That assembly's ID is `jar-with-dependencies`.

With:

~~~xml
<appendAssemblyId>true</appendAssemblyId>
~~~

Assembly Plugin appends the assembly ID to the filename and uses it as the **classifier of the attached artifact**. In our demo:

~~~text
artifact-classifier-demo-1.0-SNAPSHOT-jar-with-dependencies.jar
~~~

Key takeaways:

- The project still uses `packaging=jar`.
- `jar-with-dependencies` is the classifier of the assembly output, not a new packaging type.
- The classifierless main JAR still exists separately.
- Using a `bin` descriptor producing a ZIP typically yields `artifactId-version-bin.zip` when attached.

### What If `appendAssemblyId=false`?

With:

~~~xml
<appendAssemblyId>false</appendAssemblyId>
~~~

Assembly Plugin omits the assembly ID from the filename and creates an artifact **without a classifier** under this mechanism. Plugin docs explicitly state: if the assembly output has the **same format** as current packaging, it can **replace the main artifact file**.

That is more than a filename tweak. If you need both the thin main and a fat assembly JAR, keep `appendAssemblyId=true`. Never configure two plugins both trying to replace the main artifact without clearly designing ordering and publication contracts.

### Comparing Both Plugins

| | Shade Plugin | Assembly Plugin |
| --- | --- | --- |
| Goal | `shade:shade` | `assembly:single` |
| Typical use | Uber-JAR, relocation, resource transformers. | JAR/ZIP/TAR distributions from descriptors. |
| Attach classifier | `shadedArtifactAttached=true` and `shadedClassifierName`. | `appendAssemblyId=true`, classifier from assembly ID. |
| Replace main | Typically when `shadedArtifactAttached=false`. | Possible when `appendAssemblyId=false` and archive shares format. |
| Bundle dependencies | Yes, with shading/relocation handling. | Yes, depending on descriptor such as `jar-with-dependencies`. |
| Metadata difference | Supports `createDependencyReducedPom`. | No equivalent to Shade dependency reducer. |

Do not treat Assembly's `jar-with-dependencies` as a full replacement for Shade. Especially with `META-INF/services`, Spring resources, JAR signatures, relocation, or colliding file paths, test the archive produced by the actual plugin.

## 6. Complete Java 17 Project Producing Three JARs

We build project `artifact-classifier-demo` using external library `commons-lang3`. Upon build:

- Main JAR holds project code, **without bundling `commons-lang3` classes**.
- Attached Shade JAR with classifier `all` bundles project code and `commons-lang3`.
- Attached Assembly JAR with classifier `jar-with-dependencies` also bundles dependencies per the assembly descriptor.

### 6.1. Directory Tree

~~~text
artifact-classifier-demo/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── demo/
                └── Main.java
~~~

No Spring or server is needed. The lesson uses Maven 3.x and JDK 17 with access to download plugins and `commons-lang3` from configured Maven repositories.

### 6.2. Complete `pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>artifact-classifier-demo</artifactId>
    <version>1.0-SNAPSHOT</version>
    <packaging>jar</packaging>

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

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>demo.Main</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-shade-plugin</artifactId>
                <version>3.6.2</version>
                <executions>
                    <execution>
                        <id>attach-shaded-jar</id>
                        <phase>package</phase>
                        <goals>
                            <goal>shade</goal>
                        </goals>
                        <configuration>
                            <shadedArtifactAttached>true</shadedArtifactAttached>
                            <shadedClassifierName>all</shadedClassifierName>
                            <createDependencyReducedPom>false</createDependencyReducedPom>
                            <transformers>
                                <transformer implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
                                    <mainClass>demo.Main</mainClass>
                                </transformer>
                            </transformers>
                        </configuration>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-assembly-plugin</artifactId>
                <version>3.8.0</version>
                <configuration>
                    <descriptorRefs>
                        <descriptorRef>jar-with-dependencies</descriptorRef>
                    </descriptorRefs>
                    <appendAssemblyId>true</appendAssemblyId>
                    <archive>
                        <manifest>
                            <mainClass>demo.Main</mainClass>
                        </manifest>
                    </archive>
                </configuration>
                <executions>
                    <execution>
                        <id>attach-assembly-jar</id>
                        <phase>package</phase>
                        <goals>
                            <goal>single</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Configuration explanation:**

- Compiler Plugin `3.13.0` and `maven.compiler.release=17` target Java 17.
- JAR Plugin `3.4.2` builds the thin main JAR with manifest `Main-Class: demo.Main`.
- Shade Plugin `3.6.2` runs in `package`, with `shadedArtifactAttached=true` and classifier `all`.
- `createDependencyReducedPom=false` keeps POM metadata declaring `commons-lang3` for the thin main JAR.
- `ManifestResourceTransformer` adds `Main-Class` to the shaded JAR.
- Assembly Plugin `3.8.0` uses descriptor `jar-with-dependencies`, `appendAssemblyId=true`, and manifest for the assembly JAR.
- Both Shade and Assembly bind `execution` to `package` so they run automatically during the Maven lifecycle, rather than requiring learners to run standalone goals when inputs aren't built yet.
- Each plugin creates a differently named variant so they do not compete to replace the main artifact.

### 6.3. Runnable Java Source

Create `src/main/java/demo/Main.java`:

~~~java
package demo;

import org.apache.commons.lang3.StringUtils;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        String name = StringUtils.capitalize("maven");
        System.out.println("Hello " + name + " from commons-lang3");
    }
}
~~~

`StringUtils.capitalize("maven")` returns `Maven`. The program uses a class from an external dependency outside the JDK; thus the thin JAR without `commons-lang3` on its runtime classpath will not run by itself, whereas both fat JARs are prepared to run standalone.

**Exact stdout on success:**

~~~text
Hello Maven from commons-lang3
~~~

### 6.4. Build

From inside the directory containing `pom.xml`:

~~~bash
mvn --version
java -version
mvn clean package
~~~

If Maven/JDK and repository access work, the project produces key files:

~~~text
target/
├── classes/
│   └── demo/Main.class
├── artifact-classifier-demo-1.0-SNAPSHOT.jar
├── artifact-classifier-demo-1.0-SNAPSHOT-all.jar
└── artifact-classifier-demo-1.0-SNAPSHOT-jar-with-dependencies.jar
~~~

This tree is **abbreviated**; Maven may create extra metadata, directories, and temp files.

## 7. Inspecting Each Artifact with JDK Tools

### 7.1. Main Thin JAR

~~~bash
jar tf target/artifact-classifier-demo-1.0-SNAPSHOT.jar
~~~

Must contain:

~~~text
META-INF/MANIFEST.MF
demo/Main.class
~~~

Yet should not contain:

~~~text
org/apache/commons/lang3/StringUtils.class
~~~

because the standard JAR Plugin packages the project's output without merging full dependency JARs.

Since the POM sets `Main-Class`, you can test:

~~~bash
java -jar target/artifact-classifier-demo-1.0-SNAPSHOT.jar
~~~

and expect it **not to reach successful stdout** because `commons-lang3` is missing from the runtime classpath. The JVM typically reports `NoClassDefFoundError` mentioning `org/apache/commons/lang3/StringUtils`. This is an illustrative test; never trigger errors intentionally in real deployments.

### 7.2. Attached Shade JAR

~~~bash
jar tf target/artifact-classifier-demo-1.0-SNAPSHOT-all.jar
~~~

Must show both:

~~~text
demo/Main.class
org/apache/commons/lang3/StringUtils.class
~~~

Run:

~~~bash
java -jar target/artifact-classifier-demo-1.0-SNAPSHOT-all.jar
~~~

**Exact stdout:**

~~~text
Hello Maven from commons-lang3
~~~

### 7.3. Attached Assembly JAR

~~~bash
jar tf target/artifact-classifier-demo-1.0-SNAPSHOT-jar-with-dependencies.jar
~~~

Must show:

~~~text
demo/Main.class
org/apache/commons/lang3/StringUtils.class
~~~

Run:

~~~bash
java -jar target/artifact-classifier-demo-1.0-SNAPSHOT-jar-with-dependencies.jar
~~~

**Exact stdout:**

~~~text
Hello Maven from commons-lang3
~~~

Both fat JARs yield the same output in this example, yet do not necessarily share identical binary bytes, manifests, resource merge behavior, or internal structure. Shade and Assembly should not be treated as equivalent plugins merely because both can build uber-JARs.

### Quick Verification Table

| File | Contains `demo.Main` | Contains `StringUtils.class` | Runs Standalone `java -jar` | Role |
| --- | :---: | :---: | :---: | --- |
| `...-1.0-SNAPSHOT.jar` | Yes | No | No, missing external dependency | Main thin |
| `...-1.0-SNAPSHOT-all.jar` | Yes | Yes | Yes | Attached Shade, classifier `all` |
| `...-1.0-SNAPSHOT-jar-with-dependencies.jar` | Yes | Yes | Yes | Attached Assembly, classifier `jar-with-dependencies` |

Conclusions in the table apply to the **demo with configured manifests and dependency**. In other projects, a fat JAR lacking `Main-Class` will not run via `java -jar` even when it contains all classes.

## 8. `mvn package` vs. `mvn install`

`mvn clean package` only builds artifacts in `target`. It **does not install** artifacts into the local Maven repository.

Run:

~~~bash
mvn clean install
~~~

Maven completes the lifecycle including `package` and `install`, placing the main artifact, registered attached artifacts, and POM into the repository.

With the demo, the default local repository typically looks like:

~~~text
~/.m2/repository/com/example/artifact-classifier-demo/1.0-SNAPSHOT/
├── artifact-classifier-demo-1.0-SNAPSHOT.pom
├── artifact-classifier-demo-1.0-SNAPSHOT.jar
├── artifact-classifier-demo-1.0-SNAPSHOT-all.jar
└── artifact-classifier-demo-1.0-SNAPSHOT-jar-with-dependencies.jar
~~~

Extra metadata and tracking files may also appear; on Windows, the local repository usually resides under the user directory's `.m2\\repository`. If `settings.xml` or `-Dmaven.repo.local` sets another path, inspect the actual local repository used.

**Why are all three JARs in the same directory?** They share:

~~~text
groupId   = com.example
artifactId= artifact-classifier-demo
version   = 1.0-SNAPSHOT
extension = jar
~~~

and are distinguished by classifier. There are not three projects or three separate POMs.

### Remote Repositories and Snapshots

`mvn deploy` can publish main and attached artifacts to a configured repository when authorized and the lifecycle succeeds. Do not attempt to deploy to real environments during this lesson.

In remote `SNAPSHOT` repositories, Maven may use timestamped filenames and metadata. Do not read a timestamped snapshot name and conclude the project changed `<version>1.0-SNAPSHOT</version>`. Distinguish the POM's base version from how the repository stores individual snapshot builds.

## 9. Which JAR Does a Consumer Pick via `<dependency>`?

Assume the producer was installed or deployed and the consumer has repository access.

### 9.1. No Classifier Declared: Picks Main

~~~xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>artifact-classifier-demo</artifactId>
    <version>1.0-SNAPSHOT</version>
</dependency>
~~~

Maven looks up the default JAR **without a classifier**. With our demo POM, that is the thin JAR.

### 9.2. Selecting the Attached Shade Variant

~~~xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>artifact-classifier-demo</artifactId>
    <version>1.0-SNAPSHOT</version>
    <classifier>all</classifier>
    <type>jar</type>
</dependency>
~~~

Maven picks:

~~~text
artifact-classifier-demo-1.0-SNAPSHOT-all.jar
~~~

`type=jar` is the artifact extension/type; `classifier=all` points to the attached fat copy.

### 9.3. Selecting the Attached Assembly Variant

~~~xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>artifact-classifier-demo</artifactId>
    <version>1.0-SNAPSHOT</version>
    <classifier>jar-with-dependencies</classifier>
    <type>jar</type>
</dependency>
~~~

Maven picks:

~~~text
artifact-classifier-demo-1.0-SNAPSHOT-jar-with-dependencies.jar
~~~

The three dependency snippets above are **three mutually exclusive alternatives**; do not declare all three in one consumer and pull duplicate copies of the same classes onto the classpath.

### Classifiers Do Not Create Separate POM Dependency Metadata

This is a major pitfall when consuming a shaded/assembly JAR as a Maven dependency:

- The thin main JAR needs `commons-lang3` to work.
- The producer POM declares `commons-lang3` to support thin JAR consumers.
- The shaded/assembly JAR already bundles `StringUtils.class` inside it.
- Yet when a consumer picks classifier `all`, Maven may still read **the same GAV's POM metadata** and pull `commons-lang3` transitively.

Resulting risks include **duplicate classes**, colliding resources, or classloader discrepancies. Thus, fat JARs usually fit **CLI/deployment distributions**, not default library dependencies inside another application.

If you need to distribute two products with markedly different dependency contracts, consider splitting into two Maven modules/`artifactId`s rather than stretching one POM across multiple classifiers.

## 10. `finalName` Is Not a Classifier

Maven supports:

~~~xml
<build>
    <finalName>demo-release</finalName>
</build>
~~~

It can change the local build filename to:

~~~text
target/demo-release.jar
~~~

Yet it **does not create a `release` classifier** and does not alter the project's GAV. Repository filenames are governed by coordinates and extension, not simply by the filename inside `target`.

Distinguish:

| Element | Meaning |
| --- | --- |
| `project.artifactId` | Maven project artifact name. |
| `project.version` | Version. |
| `project.packaging` | Packaging/lifecycle type, e.g., JAR. |
| `build.finalName` | Convention filename in the build directory. |
| `shadedClassifierName` | Shade's classifier **when** attached. |
| `appendAssemblyId` | Whether to use assembly ID as classifier when Assembly output is attached. |
| `outputFile` (Shade) | Separate output file; per docs, does not replace/attach automatically. |

If a CI script merely grabs `*-all.jar` by name without verifying publication/attachment, the script may fetch the right physical file while still leaving Maven consumers unable to resolve it by coordinates.

## 11. Alternative Configurations That Must Not Be Mixed Arbitrarily

### 11.1. Shade Replace-Main Instead of Attach

This is an **alternative configuration fragment** for Shade Plugin in an application project:

~~~xml
<configuration>
    <shadedArtifactAttached>false</shadedArtifactAttached>
    <transformers>
        <transformer implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
            <mainClass>demo.Main</mainClass>
        </transformer>
    </transformers>
</configuration>
~~~

Do not paste this simultaneously into the execution with `shadedArtifactAttached=true` in the runnable POM. Under replace-main strategy, the classifierless published artifact becomes the shaded JAR. The original thin copy may still exist on disk without automatically becoming an attached artifact.

### 11.2. Assembly Without Classifier

~~~xml
<configuration>
    <descriptorRefs>
        <descriptorRef>jar-with-dependencies</descriptorRef>
    </descriptorRefs>
    <appendAssemblyId>false</appendAssemblyId>
</configuration>
~~~

This is also only an **alternative fragment**. For an assembly JAR matching the main JAR's format, disabling `appendAssemblyId` can replace the main artifact. If Shade is also configured for replace-main at the same time, the two collide over the main artifact.

### 11.3. Shade `outputFile` Does Not Attach

~~~xml
<configuration>
    <outputFile>${project.build.directory}/private-copy.jar</outputFile>
</configuration>
~~~

This snippet writes a physical file without attaching it or replacing main. Do not combine `outputFile` with expectations that `shadedClassifierName` will control repository filenames.

### 11.4. Assembly Does Not Run Automatically Without Execution

An execution block:

~~~xml
<executions>
    <execution>
        <id>make-distribution</id>
        <phase>package</phase>
        <goals>
            <goal>single</goal>
        </goals>
    </execution>
</executions>
~~~

must live inside `maven-assembly-plugin`. In a Java JAR project, `package` fits because compiled classes and input JARs have already been produced by earlier goals. Running `mvn assembly:single` directly without prior build outputs can hit missing files or archives lacking classes.

## 12. Should You Choose Thin Main, Shaded Main, or Attached JAR?

### Java Library Used by Many Maven Projects

Prefer a **thin main JAR** with standard POM dependency metadata. If a shaded variant is genuinely needed, **attach** it with a classifier, documenting that it is intended primarily for distribution or special classpath cases. Let Maven Resolver and consumers manage dependencies when using main.

### CLI/Service App Needing Only One Executable

You can have Shade replace main so the classifierless primary dependency is an executable fat JAR, or keep a thin main and publish an attached executable `-all.jar`. Decide based on how deployment works and whether direct Maven consumers exist.

### Custom-Structured ZIP/TAR Distribution Bundle

Assembly Plugin is ideal for creating archives holding JARs, scripts, configs, documentation, and deployment files. If a ZIP has assembly ID `bin`, it attaches with classifier `bin` and extension `zip`. The classifier concept remains identical even when the output is not a JAR.

### Two Products with Distinct Release/Dependency Policies

If a thin library and a runnable server are truly two separate products, consider **two Maven modules/`artifactId`s**. Classifiers offer variants of a single artifact, not a substitute for module boundaries when dependency graphs and lifecycles diverge sharply.

## 13. Common Errors and How to Diagnose Them

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `target` has `-all.jar` yet local repo lacks it. | `install` not run, Shade uses `outputFile`, or not attached. | Check execution, `outputFile`, `shadedArtifactAttached`, and install log. |
| Main JAR contains unexpected dependencies. | Default Shade replace-main mode. | Enable attached mode if a thin main is desired. |
| No `-all.jar`, only `-shaded.jar`. | Using default classifier instead of `all`. | Configure `shadedClassifierName>all` properly in Shade. |
| Assembly fails to create `-jar-with-dependencies.jar`. | `single` goal unbound, hasn't reached `package`, or missing descriptor. | Inspect effective POM and lifecycle logs. |
| Main JAR overwritten by assembly. | `appendAssemblyId=false` with same archive format. | Keep `true` when both main and attached are wanted. |
| Consumer cannot resolve classifier. | File not attached/deployed, classifier typo, or wrong repo. | Inspect local/remote repo and dependency POM. |
| Consumer gets thin despite shaded existing. | Consumer omitted classifier. | Add `<classifier>all</classifier>` for the right variant. |
| Consumer using fat still pulls original deps. | Classifiers share POM metadata. | Inspect dependency graph; do not assume a fat JAR is a clean library dependency. |
| `java -jar` thin fails `NoClassDefFoundError`. | JAR does not contain runtime dependencies. | Supply classpath with dependencies or run fat variant. |
| Fat JAR lacks `Main-Class`. | Missing manifest transformer/archive config. | Inspect `META-INF/MANIFEST.MF` and plugin config. |
| Shaded JAR fails `ServiceLoader`. | Colliding resource/service descriptors not merged. | Use appropriate Shade transformers and write integration tests. |
| `build.finalName` changed yet repo coordinates stayed identical. | `finalName` is not a classifier/GAV. | Verify coordinates and repository files. |
| `original-...jar` published by mistake. | CI script picked files with broad wildcard. | Target exact artifact/classifier, inspect install/deploy logs. |
| Two plugins both try replacing main JAR. | Shade `false` and Assembly `appendAssemblyId` `false`. | Assign main to one publisher only; attach remaining variants. |
| Stale files seen in `target`. | Didn't run `clean` after changing config. | `mvn clean package`, check timestamps/contents. |
| Multi-module missing artifact. | Inspecting wrong module or different inherited plugin execution. | Check right POM/module, effective POM, output, and install. |
| Artifact exists yet lacks classes/resources. | Shade filtering/minimization/relocation or Assembly descriptor. | Compare `jar tf`, plugin logs, and runtime tests. |

## 14. Verification in CI and Multi-Module Builds

A reactor might contain:

~~~text
parent/
├── pom.xml            # packaging=pom
├── core/pom.xml       # thin library
└── cli/pom.xml        # Shade/Assembly
~~~

Not every module has a main JAR; the `pom`-packaged parent normally has a POM main artifact. Each module owns its own coordinates and build directory, so never inspect only `parent/target` and assume child modules failed to produce artifacts.

CI rules:

1. Lock down module, version, and target artifact role: main library, attached `all`, or distribution archive.
2. Never use wildcard `target/*.jar` to select production artifacts when multiple variants exist.
3. Verify exact filename and contents with `jar tf`.
4. If a Java executable is needed, test `java -jar` on the exact chosen variant.
5. When publishing via Maven, run a local `install` test or deploy to an appropriate staging repo and verify coordinates.
6. Read the published POM; a classifier does not get its own independent POM dependency graph.
7. Avoid bundling internal/secret files or dependencies with incompatible licenses in shaded/assembly archives.
8. Record build ID, commit, and checksums in the release process.
9. Never arbitrarily reuse a release version for different artifact contents.
10. If a snapshot repository uses timestamps, distinguish the repository filename from the POM's base version.

### Demo Verification Commands

~~~bash
mvn --batch-mode clean package
jar tf target/artifact-classifier-demo-1.0-SNAPSHOT.jar
jar tf target/artifact-classifier-demo-1.0-SNAPSHOT-all.jar
jar tf target/artifact-classifier-demo-1.0-SNAPSHOT-jar-with-dependencies.jar
java -jar target/artifact-classifier-demo-1.0-SNAPSHOT-all.jar
java -jar target/artifact-classifier-demo-1.0-SNAPSHOT-jar-with-dependencies.jar
~~~

**Each** of the last two Java commands must print:

~~~text
Hello Maven from commons-lang3
~~~

The batch also emits Maven logs and `jar tf` listings, so that stdout snippet is solely the application's stdout from `java -jar`, not the entire batch output.

## 15. Exercises and Answers

### Exercise A — Classifying Coordinates

Given files published by `org.example:demo-tool:2.1`:

~~~text
demo-tool-2.1.jar
demo-tool-2.1-all.jar
demo-tool-2.1-sources.jar
demo-tool-2.1-bin.zip
~~~

Questions:

1. Which file is the main JAR if packaging is `jar` and variants are attached?
2. Which files have classifiers `all`, `sources`, and `bin`?
3. What is the extension of `bin.zip`?
4. Which JAR will a dependency without a classifier retrieve?
5. If `-all.jar` exists in `target` without being attached, will `mvn install` install it automatically?

**Answer:** main is `demo-tool-2.1.jar`; the three variants carry classifiers matching their suffixes; the ZIP has extension `zip`; a classifierless dependency picks main; an unattached file is not automatically installed merely by existing in `target`.

### Exercise B — Java 17 Practice

1. Create full `pom.xml` and `Main.java` from section 6.
2. Run `mvn clean package`, verifying three JARs with expected names appear.
3. Run `jar tf`, verifying main JAR lacks `StringUtils.class`, while both fat JARs contain it.
4. Run both fat JARs with `java -jar` and check stdout.
5. Run `mvn clean install`, confirming local Maven repository holds main, `all`, `jar-with-dependencies`, and POM.
6. Write one dependency without a classifier and one with classifier `all`.
7. Explain why `type=test-jar` should not be used to pick `-all.jar`.
8. Explain setting `createDependencyReducedPom=false` when keeping a thin main.
9. Predict what happens if Shade changes to `shadedArtifactAttached=false`.
10. Predict what happens if Assembly changes to `appendAssemblyId=false` with the same JAR format.

### Exercise C — Release Scenario

A team publishes `org.example:core-lib:1.0.0` as a thin JAR. After adding Shade, consumers start hitting missing dependencies or duplicate classes. Verify:

- Did the plugin replace main or attach the shaded copy?
- Did a reduced POM remove dependency metadata needed by main?
- Did consumers declare the right classifier?
- Does the classifierless repository artifact hold thin or fat bytes?
- Did CI accidentally upload `original-...jar` or an unattached `outputFile`?
- Should a separate module/`artifactId` be split out for the application distribution instead of using a classifier?

## 16. Pre-Release Checklist

- [ ] Know `groupId`, `artifactId`, `version`, `packaging`, and module being built.
- [ ] Know definitively whether the main artifact is thin or fat after all plugin executions.
- [ ] Document classifier/type/extension for every attached artifact.
- [ ] Shade: checked `shadedArtifactAttached`, `shadedClassifierName`, and `outputFile`.
- [ ] Shade: decided `createDependencyReducedPom` per main artifact contract.
- [ ] Assembly: checked descriptor ID and `appendAssemblyId`.
- [ ] No two plugins both configured to replace the main JAR in the same format.
- [ ] Archive goals bound to appropriate lifecycle phases.
- [ ] Inspected every JAR with `jar tf` and verified manifest `Main-Class`.
- [ ] Executed attached executable JARs via `java -jar`.
- [ ] Ran `mvn install` and verified local repository holds all expected variants.
- [ ] Consumer dependencies explicitly select classifiers where needed.
- [ ] Evaluated duplicate classes/transitive dependencies when consuming fat JARs.
- [ ] CI avoids ambiguous wildcards and never publishes `original-` JARs by mistake.
- [ ] Audited security/licenses and checked for unexpected contents in shaded/assembly artifacts.

## 17. Conclusion

The **main artifact** is the file published by a Maven project under default coordinates **without a classifier**. An **attached artifact** is a variant with a classifier or different archive type registered by a plugin so Maven can `install`/`deploy` it under the same GAV.

With Shade:

- `shadedArtifactAttached=false`: shaded JAR can **replace the main artifact**.
- `shadedArtifactAttached=true`: shaded JAR **is attached**, taking its classifier from `shadedClassifierName`.
- `outputFile`: writes a standalone output file; **does not attach or replace main** per Shade behavior.

With Assembly:

- `appendAssemblyId=true`: assembly ID (such as `jar-with-dependencies`) becomes the attached archive's classifier.
- `appendAssemblyId=false`: omits classifier, potentially replacing main when archive format matches packaging.

When consumers declare a dependency without a classifier, Maven chooses main. With `<classifier>all</classifier>` or `<classifier>jar-with-dependencies</classifier>`, Maven fetches the corresponding variant. Proper verification must examine **POMs, plugin executions, JAR contents, the local repository, and consumer dependencies**, not just filenames inside `target`.

## Official Documentation

- Apache Maven — POM Reference: https://maven.apache.org/pom.html
- Apache Maven — Dependency Artifact Types: https://maven.apache.org/repositories/dependencies
- Maven Shade Plugin — Attaching the Shaded Artifact: https://maven.apache.org/plugins/maven-shade-plugin/examples/attached-artifact.html
- Maven Shade Plugin — `shade:shade`: https://maven.apache.org/plugins/maven-shade-plugin/shade-mojo.html
- Maven Shade Plugin — Manifest Resource Transformers: https://maven.apache.org/plugins/maven-shade-plugin/examples/resource-transformers.html
- Maven Assembly Plugin — Usage and Executable JAR: https://maven.apache.org/plugins/maven-assembly-plugin/usage.html
- Maven Assembly Plugin — `assembly:single`: https://maven.apache.org/plugins/maven-assembly-plugin/single-mojo.html
- Apache Maven — Introduction to the Build Lifecycle: https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html
- Apache Maven — Guide to Using Attached Tests: https://maven.apache.org/guides/mini/guide-attached-tests.html
