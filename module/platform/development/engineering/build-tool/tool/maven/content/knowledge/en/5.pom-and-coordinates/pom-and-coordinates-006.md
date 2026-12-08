# Maven Artifacts: type, classifier, and File Extension

## 1. Goal and Mental Model

When declaring a dependency in `pom.xml`, many people only look at the three pieces `groupId`, `artifactId`, and `version` (commonly called **GAV**). Those three pieces identify a project or version line, but Maven still needs to know **which artifact variant** to retrieve: the main JAR, a JAR containing test classes, a sources JAR, a Javadoc JAR, a POM, or a WAR package. That is why the concepts of **`type`**, **`classifier`**, and **file extension** exist.

After this lesson, you will be able to:

1. Distinguish project `packaging`, dependency `type`, `classifier`, and the actual file extension of an artifact.
2. Explain how Maven maps a dependency to a file named `artifactId-version[-classifier].extension`.
3. Recognize why `<type>test-jar</type>` resolves `-tests.jar`, while `<type>pom</type>` resolves `.pom`.
4. Produce two artifacts with the same GAV: the main JAR and a JAR with classifier `tests`, and install them into the local Maven repository.
5. Declare a dependency retrieving the exact variant, verify the outcome, and troubleshoot "artifact not found" errors caused by type/classifier.

**Main idea:** An artifact is not uniquely identified solely by a `.jar` extension or project name. Maven uses its coordinates and maps `type` to `extension` along with `classifier` to locate the file in a repository. `type` and `extension` are closely related, yet **not always equal**.

## 2. Terms and Relationships

| Term | Meaning | Common Location |
| --- | --- | --- |
| `groupId` | Identifying namespace of the group/organization | `<project>` or `<dependency>` in `pom.xml` |
| `artifactId` | Technical name of the artifact/project | `<project>` or `<dependency>` |
| `version` | Version to build or download | `<project>` or `<dependency>` |
| `packaging` | Packaging type **of the project being built**, determining lifecycle/goals and main artifact | `<project><packaging>...` |
| `type` | Dependency type **requested by the consumer**; Maven uses an artifact handler to infer extension and sometimes classifier | `<dependency><type>...` |
| `classifier` | Label distinguishing a variant of an artifact with the same GAV, e.g., `tests`, `sources`, `javadoc` | `<dependency><classifier>...` or plugin creating attached artifacts |
| `extension` | Actual file suffix in the repository, e.g., `jar`, `pom`, `war`, or `zip` | Computed from `type`/artifact handler; there is no `<extension>` element in standard Maven dependencies |
| `scope` | Governs which classpath/phase the dependency participates in, such as `compile` or `test` | `<dependency><scope>...` |

**Distinguish two different directions:**

- **The producer** chooses `<packaging>jar</packaging>` so Maven runs the lifecycle to create the main JAR. Plugins can generate additional attached artifacts using other classifiers, such as `tests`.
- **The consumer** chooses `<type>` and `<classifier>` inside the dependency so Maven finds the exact file needed.

You can visualize this as:

~~~text
Producer POM
  groupId = dev.example
  artifactId = artifact-demo
  version = 1.0.0
  packaging = jar
       │
       ├── main artifact
       │     artifact-demo-1.0.0.jar
       │     extension=jar, classifier=(none)
       │
       └── attached artifact created by plugin
             artifact-demo-1.0.0-tests.jar
             extension=jar, classifier=tests
                               ▲
                               │
Consumer POM           <type>test-jar</type>
                       <scope>test</scope>
                       (Maven infers extension=jar, classifier=tests)
~~~

In typical cases, the corresponding local repository path is:

~~~text
~/.m2/repository/dev/example/artifact-demo/1.0.0/
    artifact-demo-1.0.0.pom
    artifact-demo-1.0.0.jar
    artifact-demo-1.0.0-tests.jar
~~~

Dots in `groupId` are converted into directories, e.g., `dev.example` → `dev/example`. The accompanying `.pom` file describes project metadata. Not every artifact has all three files: `-tests.jar` only appears if a plugin creates and installs/deploys it.

## 3. Artifact Identification and Naming Formula

For most standard published Maven artifacts, the filename rule is:

~~~text
artifactId-version.extension
artifactId-version-classifier.extension
~~~

For example, sharing `groupId=dev.example`, `artifactId=artifact-demo`, `version=1.0.0`:

| Variant | Extension | Classifier | Filename |
| --- | --- | --- | --- |
| Main JAR | `jar` | none | `artifact-demo-1.0.0.jar` |
| JAR containing test classes | `jar` | `tests` | `artifact-demo-1.0.0-tests.jar` |
| Source JAR | `jar` | `sources` | `artifact-demo-1.0.0-sources.jar` |
| Javadoc JAR | `jar` | `javadoc` | `artifact-demo-1.0.0-javadoc.jar` |
| POM file | `pom` | none | `artifact-demo-1.0.0.pom` |
| Custom variant | `zip` | `distribution` | `artifact-demo-1.0.0-distribution.zip` |

**Classifier sits before the extension**, rather than replacing it: `-tests.jar` is a JAR with classifier `tests`; the classifier itself is **not** `tests.jar`. Classifiers like `sources`, `javadoc`, and `tests` are common conventions, yet projects can define custom classifiers (e.g., `linux-x86_64` or `all`); a classifier name does not automatically make a JAR executable or non-executable.

**Note on SNAPSHOT:** With `1.0-SNAPSHOT`, the version stored in a remote repository can use a timestamped version and build number in the filename after deployment. Thus, the formula above is the basic model; do not assemble filenames manually to bypass the Maven resolver. Let Maven resolve metadata, snapshots, repositories, and checksums.

**Do not put `scope` into filenames:** `<scope>test</scope>` decides whether the dependency is used during testing, whereas classifier `tests` decides whether Maven selects `-tests.jar`. The two values are independent concepts.

## 4. `type` Is Not Identical to Extension

Inside `<dependency>`, if `<type>` is omitted, Maven defaults to `jar`. From the `type` value, Maven looks up the **artifact handler** to determine the actual extension and default classifier.

Some key mappings in Maven core:

| `<type>` | Artifact Extension | Default Classifier | Typical Result |
| --- | --- | --- | --- |
| `jar` | `jar` | none | Main JAR |
| `pom` | `pom` | none | POM or BOM |
| `war` | `war` | none | Web archive |
| `ear` | `ear` | none | Enterprise archive |
| `rar` | `rar` | none | Resource adapter |
| `maven-plugin` | `jar` | none | Maven plugin packaged as JAR |
| `ejb` | `jar` | none | EJB artifact |
| `test-jar` | `jar` | `tests` | JAR containing test classes |
| `java-source` | `jar` | `sources` | Source JAR |
| `javadoc` | `jar` | `javadoc` | Javadoc JAR |

For other types not recognized by an artifact handler (such as `zip` or `tar.gz`), Maven usually uses the `type` string itself as the extension, and takes the classifier if explicitly declared. Plugins/extensions can register additional handlers, so **check your actual environment's handlers** when a project uses custom packaging/types.

Some default handlers vary across Maven branches; the table focuses on mappings relevant in Maven 3.9/3.10. Do not assume the list is immutable across every Maven version and extension.

### 4.1. Two Ways to Write the Same Request for the `tests` JAR

**Approach A — declare classifier explicitly, default type `jar`:**

~~~xml
<dependency>
    <groupId>dev.example</groupId>
    <artifactId>artifact-demo</artifactId>
    <version>1.0.0</version>
    <classifier>tests</classifier>
    <scope>test</scope>
</dependency>
~~~

**Approach B — use the `test-jar` type handler:**

~~~xml
<dependency>
    <groupId>dev.example</groupId>
    <artifactId>artifact-demo</artifactId>
    <version>1.0.0</version>
    <type>test-jar</type>
    <scope>test</scope>
</dependency>
~~~

Under default mappings, **both request**:

~~~text
dev/example/artifact-demo/1.0.0/artifact-demo-1.0.0-tests.jar
~~~

`test-jar` is a type name, while the file still has extension `jar`. You may also encounter examples declaring **both** `<type>test-jar</type>` and `<classifier>tests</classifier>`; when the two values align, they both point to the variant above.

If an explicit classifier is declared that differs from the classifier implied by type, the explicit classifier takes precedence. Do not mix variants without knowing exactly which artifact was published.

### 4.2. Why Doesn't `type=java-source` Mean `.java`?

`java-source` is a **type handler**: Maven maps it to `-sources.jar`. That file is an archive containing `.java` files, not a single file with a `.java` extension and not the main JAR containing bytecode. The type name describes the **role** of the artifact, not necessarily its physical suffix.

Example:

~~~xml
<dependency>
    <groupId>dev.example</groupId>
    <artifactId>artifact-demo</artifactId>
    <version>1.0.0</version>
    <type>java-source</type>
</dependency>
~~~

Maven maps this to `artifact-demo-1.0.0-sources.jar` if the repository holds that artifact. However, source JARs usually serve IDEs or analysis tools; do not add a source JAR as a regular Java compile dependency. Maven typically looks up `sources` automatically when an IDE needs them.

## 5. Project `packaging` Differs from Dependency `type`

In the POM of **the project being built**:

~~~xml
<groupId>dev.example</groupId>
<artifactId>artifact-demo</artifactId>
<version>1.0.0</version>
<packaging>jar</packaging>
~~~

`packaging=jar` (also the default if omitted) selects the lifecycle and packaging goals for the main JAR. Changing it to `war` alters the lifecycle and packaging plugin to build a WAR (if the project has suitable structure/configuration). Using `packaging=pom` typically serves parent POMs, aggregators, and BOMs: the POM file is the main artifact.

Conversely, `<dependency><type>...` describes **the artifact requested by the consumer**, without changing the packaging of the project being built. For instance, a consumer has `<packaging>jar</packaging>` yet can still declare a dependency with `<type>pom</type>` when importing a BOM.

| Location | Example | Effect |
| --- | --- | --- |
| `<project><packaging>jar</packaging>` | Java library project | Produces main JAR during package phase |
| `<project><packaging>pom</packaging>` | Parent/BOM/aggregator | Uses POM as main artifact; does not build an app JAR by default |
| `<dependency><type>jar</type>` | Consumer takes library | Resolver looks for JAR file |
| `<dependency><type>pom</type>` | Import BOM | Resolver fetches POM, adds no bytecode to classpath |
| `<dependency><type>test-jar</type>` | Consumer takes test fixture | Resolver looks for JAR with classifier `tests` |

**Common mistake:** seeing a producer project with `packaging=jar` and concluding the producer cannot publish `-tests.jar`. In reality, Maven plugins can **attach multiple artifacts** to the same GAV with different classifiers/extensions, while the main packaging remains `jar`.

## 6. Hands-On from Scratch: Publishing Both Main JAR and `tests` JAR

The complete example below uses **Java 17+**, compatible Maven 3.x, and fixed plugin versions. The goal is to observe generated files, install them to the local repository, and consume the exact variant; no third-party frameworks are needed. The first run needs to download plugins from Maven repositories if not already cached.

Structure of two **independent** projects (no parent POM needed):

~~~text
artifact-lab/
├── producer/
│   ├── pom.xml
│   └── src/
│       ├── main/java/dev/example/Greeting.java
│       └── test/java/dev/example/SampleFixture.java
└── consumer/
    ├── pom.xml
    └── src/test/java/dev/consumer/FixtureUse.java
~~~

### 6.1. Producer POM

Complete content of `producer/pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.example</groupId>
    <artifactId>artifact-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.5.1</version>
                <executions>
                    <execution>
                        <id>attach-test-classes</id>
                        <goals>
                            <goal>test-jar</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

`maven-jar-plugin:test-jar` has default phase `package`. Because the goal is declared in `executions`, during `mvn package` Maven creates an attached JAR from `target/test-classes`. This is **not** a dependency declared in `<dependencies>`: the plugin is **producing an artifact**. If you invoke `mvn compile` alone, it has not reached the packaging phase, so do not expect `-tests.jar` yet.

### 6.2. Producer Java Code

Create `producer/src/main/java/dev/example/Greeting.java`:

~~~java
package dev.example;

public final class Greeting {
    private Greeting() {
    }

    public static String message() {
        return "Hello, artifact!";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
~~~

Create `producer/src/test/java/dev/example/SampleFixture.java`:

~~~java
package dev.example;

public final class SampleFixture {
    private SampleFixture() {
    }

    public static String sample() {
        return "sample-fixture";
    }
}
~~~

`SampleFixture` resides in the test source directory, yet **is not** a JUnit test; it is simply a class reused by the consumer to demonstrate that Maven can package and resolve the `tests` JAR. Since the example has no test framework, `mvn package` succeeding does not mean business tests ran.

### 6.3. Compiling, Packaging, Installing, and Observing

Open a terminal inside **`artifact-lab/producer`**:

~~~bash
java -version
mvn -version
mvn -B -ntp clean install
java -cp target/classes dev.example.Greeting
jar tf target/artifact-demo-1.0.0.jar
jar tf target/artifact-demo-1.0.0-tests.jar
~~~

The `install` command runs preceding phases, including `compile`, `test-compile`, and `package`, then installs the artifacts into `~/.m2/repository`. **Stdout of the `java` command** above is:

~~~text
Hello, artifact!
~~~

In the `jar tf` listing, the main JAR should contain the class path:

~~~text
dev/example/Greeting.class
~~~

And the `tests` JAR should contain:

~~~text
dev/example/SampleFixture.class
~~~

`jar tf` also prints entries like `META-INF/` and `META-INF/MANIFEST.MF`; do not treat those extra lines as errors. The two `jar tf` commands display **different archives**.

Expected files after building, keeping the default `finalName`:

~~~text
producer/target/artifact-demo-1.0.0.jar
producer/target/artifact-demo-1.0.0-tests.jar

~/.m2/repository/dev/example/artifact-demo/1.0.0/
    artifact-demo-1.0.0.pom
    artifact-demo-1.0.0.jar
    artifact-demo-1.0.0-tests.jar
~~~

The local repository path can differ from `~/.m2/repository` if the machine/CI uses `settings.xml` settings or the `-Dmaven.repo.local` option. On Windows, `~` usually corresponds to the user directory, such as `C:\Users\<username>\.m2\repository`.

Maven generates POM metadata for the artifact. **Do not manually edit** the contents of `.m2/repository` to fake classifiers: edit the producer's POM/plugins and rebuild.

## 7. Consumer Selects the Exact Artifact via `type` or `classifier`

On the consumer side, we want to compile a class in `src/test/java` using the packaged `SampleFixture`. The two declarations in section 4.1 achieve the same goal; below we use `type=test-jar` to observe the mechanism clearly.

Create the complete `consumer/pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.consumer</groupId>
    <artifactId>fixture-consumer</artifactId>
    <version>1.0.0</version>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencies>
        <dependency>
            <groupId>dev.example</groupId>
            <artifactId>artifact-demo</artifactId>
            <version>1.0.0</version>
            <type>test-jar</type>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.0</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Create `consumer/src/test/java/dev/consumer/FixtureUse.java`:

~~~java
package dev.consumer;

import dev.example.SampleFixture;

public final class FixtureUse {
    private FixtureUse() {
    }

    public static String example() {
        return SampleFixture.sample();
    }
}
~~~

After the producer has run **`install`**, enter `artifact-lab/consumer` and run:

~~~bash
mvn -B -ntp clean test-compile
~~~

When successful, Maven compiles `FixtureUse.class` into `target/test-classes`. The compiler finds `dev.example.SampleFixture` thanks to the dependency with `type=test-jar`, which is **`artifact-demo-1.0.0-tests.jar`** in the local repository. `scope=test` places it on the test classpath, not on the compile classpath of application code in `src/main/java`.

If you switch the dependency to:

~~~xml
<dependency>
    <groupId>dev.example</groupId>
    <artifactId>artifact-demo</artifactId>
    <version>1.0.0</version>
    <classifier>tests</classifier>
    <scope>test</scope>
</dependency>
~~~

the dependency still selects the exact `-tests.jar` variant (default type `jar`). **There is no need to declare both** when they are equivalent; explicitly setting `classifier=tests` often expresses intent more clearly when you simply want a normal JAR labeled `tests`.

**Controlled experiment:** remove both `<type>test-jar</type>` and `<classifier>tests</classifier>`; the dependency then selects the **main JAR** `artifact-demo-1.0.0.jar`, which only contains `Greeting.class` in our example. `FixtureUse.java` will fail to compile because `SampleFixture` is absent from the test classpath. This proves `type/classifier` affects **the actual file selected**.

### Limitations When Sharing Test JARs

A `tests` JAR **does not automatically carry** dependencies declared by the producer under `scope=test` such as JUnit or test data libraries. The consumer must declare the dependencies needed by its fixtures. If the fixture set is large and reused long-term, it is usually better to extract it into a separate `test-support` module/library with sources in `src/main/java` and clearly managed dependencies, rather than sharing another application's test-jar. This is an important caveat even when Maven resolves `-tests.jar` properly.

## 8. BOMs and the `type=pom` Case

A **BOM** (*Bill of Materials*) is a POM used to manage dependency versions, not a JAR providing Java classes. The producer POM typically has `<packaging>pom</packaging>`. The consumer imports the BOM inside `dependencyManagement` using **`type=pom`** and **`scope=import`**:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>dev.example</groupId>
            <artifactId>platform-bom</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

This is an **illustrative configuration snippet** and only works when the BOM artifact `dev.example:platform-bom:1.0.0` actually exists in a repository. When Maven processes the import, it reads the dependency management section from that POM; it adds no classes from the BOM to the runtime classpath.

Missing `<type>pom</type>`, Maven defaults to `jar` and may mistakenly look for `platform-bom-1.0.0.jar` even though the artifact only exists as `.pom`. Missing `<scope>import</scope>` will not achieve the desired dependency management import semantics.

**Difference between a parent POM and a BOM:** a parent is declared in `<parent>` and has model inheritance mechanics; a BOM is placed in `dependencyManagement` with `type=pom` and `scope=import` to adopt a set of versions. Both are POMs, yet Maven handles them differently.

## 9. Attached Artifacts: sources, javadoc, and Custom Variants

The same producer can publish a main artifact plus extra variants for other purposes:

| Purpose | Common Plugin/Goal | Classifier | Extension |
| --- | --- | --- | --- |
| Main bytecode | `maven-jar-plugin:jar` | none | `jar` |
| Bytecode compiled from `src/test/java` | `maven-jar-plugin:test-jar` | `tests` | `jar` |
| Packaged Java sources | `maven-source-plugin:jar-no-fork` | `sources` | `jar` |
| API documentation | `maven-javadoc-plugin:jar` | `javadoc` | `jar` |
| Custom distribution | Corresponding packaging plugin | Project-defined | E.g., `zip`, `tar.gz` |

An attached artifact uses the **same GAV**, but with a different classifier and/or extension so it does not collide with the main artifact. `-sources.jar` contains `.java` files and `-javadoc.jar` contains documentation; neither should be declared as a bytecode dependency just because both have the `.jar` extension.

Not every plugin automatically creates attached artifacts on every build: you must configure the appropriate goal/phase and confirm the file exists after `package`, `install`, or `deploy`. A JAR named `all`, `shaded`, or `exec` is merely a name until you inspect what the plugin actually packaged; a classifier does not guarantee the archive is a "fat JAR".

### `finalName` Does Not Change Coordinates

Declaring:

~~~xml
<build>
    <finalName>app</finalName>
</build>
~~~

can make the filename **inside `target/`** become `app.jar` (depending on plugin/packaging), yet GAV and the official stored filename in the Maven repository after `install/deploy` are still based on `groupId`, `artifactId`, and `version` plus classifier/extension. Do not change `artifactId` in the consumer just because you saw `target/app.jar`.

## 10. Relationship with dependencyManagement, scope, and Dependency Mediation

Beyond GAV, dependency type and classifier also matter when Maven manages dependencies:

- `<dependencyManagement>` can manage versions and properties of dependencies. When managing multiple variants with the same group/artifact, specify the **matching type/classifier** so the management entry matches the intended dependency.
- `<scope>` does not choose the `-tests.jar` artifact; it chooses the classpath and usage phase after the artifact is identified. `<scope>test</scope>` combined with `type=test-jar` is a common way to consume test fixtures.
- `<optional>` affects how a dependency is propagated transitively to consumers, **not** the file extension.
- Resolvers and the dependency plugin may display coordinates in varying orders in logs, such as `groupId:artifactId:type:version` or `groupId:artifactId:type:classifier:version`. Those are **coordinate representations per tool**, not literally the repository path format; do not swap classifier and version positions by guesswork.

Example of two dependencies with the same GAV coexisting in one POM when they are **different variants**:

~~~xml
<dependencies>
    <dependency>
        <groupId>dev.example</groupId>
        <artifactId>artifact-demo</artifactId>
        <version>1.0.0</version>
    </dependency>
    <dependency>
        <groupId>dev.example</groupId>
        <artifactId>artifact-demo</artifactId>
        <version>1.0.0</version>
        <classifier>tests</classifier>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

The first dependency places the main JAR onto the classpath matching default scope `compile`; the second places `-tests.jar` onto the test classpath. If you copy-paste two entries with **identical type and classifier**, Maven may warn about duplicate dependencies, and version/configuration selection becomes unpredictable. Never use duplicate dependencies to solve version problems.

## 11. How to Verify Which File Maven Actually Selects

Do not merely deduce from dependency names in `pom.xml`; use actual build results and metadata.

### 11.1. On the Producer

~~~bash
mvn -B -ntp clean install
jar tf target/artifact-demo-1.0.0.jar
jar tf target/artifact-demo-1.0.0-tests.jar
~~~

If only the main JAR exists without `-tests.jar`: check whether `maven-jar-plugin:test-jar` is inside `<executions>`, reached `package`, and whether classes actually exist in `target/test-classes`. If `target/...-tests.jar` exists yet the consumer still cannot find it, verify the attached artifact was run through `install` or `deploy`.

### 11.2. On the Consumer

~~~bash
mvn -B -ntp test-compile
mvn -B -ntp dependency:tree
~~~

`dependency:tree`, provided by the Maven Dependency Plugin, helps inspect artifacts and scopes resolved by Maven. How the plugin formats coordinates depends on its version; with `test-jar`, you may see type `test-jar` and classifier `tests` in the output. `test-compile` is stronger evidence for this example because the compiler must locate `SampleFixture.class`.

To see the POM after applying parent, profiles, and dependency management, use Maven Help Plugin:

~~~bash
mvn -B -ntp help:effective-pom
~~~

Effective POM output can be very long. Inspect only the dependency and plugin sections relevant to the target artifact; do not mistake `dependencyManagement` for a dependency already added to the classpath.

### 11.3. When Using a Remote Repository

An artifact with the right GAV but the wrong classifier is still a **different** artifact. If `artifact-demo-1.0.0.jar` was deployed while `artifact-demo-1.0.0-tests.jar` was not, a consumer requesting `tests` will still fail. Check the files/metadata on the repository server and the version CI actually published; do not tweak `scope` hoping Maven will pick another file.

## 12. Common Errors and Troubleshooting

### Error A — `Could not find artifact ...:jar:tests:1.0.0`

**Meaning:** Maven requested a variant with classifier `tests`, but could not find it in configured repositories. This does not mean the main JAR is absent.

**Check:** Was `target/artifact-demo-1.0.0-tests.jar` created? Did the producer run `install` or `deploy`? Does the consumer have the exact GAV and classifier? Are you using a different local repository or mirror/proxy? Maven may cache failed resolutions, so fix the root cause before attempting metadata refreshes per team policy.

### Error B — Changing `<type>test-jar</type>` to `<type>jar</type>` Makes Test Classes Disappear

**Cause:** Default `type=jar` does not imply classifier `tests`; Maven switches to the main JAR.

**Fix:** Declare `<classifier>tests</classifier>` or use `<type>test-jar</type>`. Choose one approach consistently with what the producer published.

### Error C — Writing `<type>tests</type>` to Find `-tests.jar`

**Cause:** `tests` is a **classifier**, not a standard type handler. When a type is unrecognized, Maven may treat it as the file extension `.tests`.

**Fix:** Use `<classifier>tests</classifier>` (with default type `jar`) or `<type>test-jar</type>`.

### Error D — Declaring `<classifier>jar</classifier>` to Fetch the Main JAR

**Cause:** `jar` is an extension and a type, **not** the classifier of the main JAR. Maven will look for a `-jar.jar` variant if classifier is set to `jar`.

**Fix:** Remove `<classifier>` and use `<type>jar</type>` or omit `<type>` to retrieve the main JAR.

### Error E — BOM Reports `.jar` Not Found

**Cause:** Declaring the BOM as a normal JAR dependency or forgetting `<type>pom</type>` inside `dependencyManagement`.

**Fix:** Use `<type>pom</type>` and `<scope>import</scope>` inside `dependencyManagement`; ensure the BOM POM is published with the exact coordinates.

### Error F — Seeing `artifactId-version.zip` Yet Setting `<type>jar</type>`

**Cause:** Maven looks for `.jar` because the default type knows nothing about ZIP.

**Fix:** Use `<type>zip</type>` if the repository stores the artifact with that extension and no custom handler overrides it. If the ZIP has a classifier, declare the matching classifier. ZIP dependencies are not automatically placed on the Java classpath like JARs; an appropriate plugin/goal is needed to unpack or process them.

### Error G — Consumer Uses `-tests.jar` but Lacks JUnit/Test Libraries

**Cause:** The test JAR contains test classes, but `scope=test` dependencies from the producer do not transitively propagate to the consumer.

**Fix:** The consumer must declare the needed test dependencies, or move shared fixtures into a separate test-support module with explicit dependencies.

### Error H — `finalName` Changed, Yet Dependencies Still Seek the Old Name

**Cause:** `finalName` primarily changes the output filename inside `target/`; repository artifacts are identified by GAV/classifier/extension coordinates.

**Fix:** Check the location under `~/.m2/repository` or remote; use project coordinates rather than local filenames.

### Error I — Declaring a Custom `packaging` Name Without Maven Knowing the Lifecycle

**Cause:** `packaging` requires an appropriate lifecycle mapping. Putting a new string in `<packaging>` does not automatically create packaging plugins and artifact handlers.

**Fix:** Use a packaging supported by Maven/plugins, or configure build extensions and plugins according to the documentation of the tool providing that packaging type. Do not treat the `type=extension` fallback rule as proof that custom packaging works.

## 13. Practice Exercises and Self-Check Questions

**Exercise 1 — deduce the downloaded file.** Assume GAV `dev.example:artifact-demo:1.0.0`. Fill in the expected filename for each dependency:

| Dependency Declaration | Expected File |
| --- | --- |
| No `type`, no `classifier` | `artifact-demo-1.0.0.jar` |
| `<classifier>tests</classifier>` | `artifact-demo-1.0.0-tests.jar` |
| `<type>test-jar</type>` | `artifact-demo-1.0.0-tests.jar` |
| `<type>java-source</type>` | `artifact-demo-1.0.0-sources.jar` |
| `<type>pom</type>` | `artifact-demo-1.0.0.pom` |
| `<type>zip</type><classifier>dist</classifier>` | `artifact-demo-1.0.0-dist.zip` |

**Exercise 2 — producer project.** Create the exact three files `pom.xml`, `Greeting.java`, and `SampleFixture.java` from section 6. Run `mvn clean install`, then compare `jar tf` outputs on the main JAR and `tests` JAR. Inspect the local repository. Answer: the two archives share the same GAV, but which coordinate component differs?

**Exercise 3 — consumer project.** Add `consumer/pom.xml` and `FixtureUse.java`. Run `mvn test-compile`. Next, try removing `type=test-jar` to use only the main JAR. Explain why `FixtureUse.java` no longer compiles.

**Exercise 4 — BOM.** Write the exact two elements `type` and `scope` to import a BOM via `dependencyManagement`. Answer why a BOM should not be added like a JAR onto the Java classpath.

**Exercise 5 — diagnosing coordinate errors.** A dependency has `<type>test-jar</type>`, yet the repository only shows `lib-2.0.jar`. Can you immediately conclude a network error? **Not yet**: first determine whether the producer published `lib-2.0-tests.jar`. If not, the error lies in the requested artifact/variant rather than automatically being a network issue.

**Foundational Questions:**

- Does `packaging=jar` in a producer forbid publishing a source JAR/test JAR? **No.** Plugins can produce attached artifacts.
- Does `scope=test` automatically look up `-tests.jar`? **No.** It controls classpath; `type/classifier` selects the variant.
- Does `type=test-jar` mean a `.test-jar` file? **No.** The handler selects `-tests.jar`.
- Do you need to manually add `<extension>jar</extension>` into `<dependency>`? **No.** Maven dependency POMs use `type`; extension is inferred.
- Can `<classifier>sources</classifier>` be used to download `-sources.jar`? **Yes**, though this is generally not a bytecode dependency needed by the application compiler.

## 14. Checklist When Declaring or Publishing Artifact Variants

- [ ] Identified the **GAV** of the needed artifact.
- [ ] Understood what `packaging` the producer uses and whether it publishes attached artifacts.
- [ ] `type` in the dependency matches the actual extension or artifact handler.
- [ ] `classifier` is explicitly declared or inferred by the handler.
- [ ] Clearly distinguished `scope` from classifier/extension selection.
- [ ] `package` produced the expected archives; `install` or `deploy` stored every needed variant.
- [ ] Consumer resolves artifacts from configured repositories, not relying on leftover files in the producer's `target/`.
- [ ] Dependencies used by test JARs are completely declared in the consumer.
- [ ] If using a BOM, placed `type=pom` and `scope=import` under `dependencyManagement`.
- [ ] On dependency resolution failures, checked **all of GAV + type + classifier + extension** before changing versions or clearing caches.

## 15. Official Documentation

1. [Apache Maven — Artifacts and coordinates](https://maven.apache.org/repositories/artifacts.html): mechanism for inferring extension/classifier from `type` and artifact handlers.
2. [Maven Core — Default Artifact Handlers](https://maven.apache.org/ref/3-LATEST/maven-core/artifact-handlers.html): table of default artifact types by Maven branch.
3. [Apache Maven — Dependencies](https://maven.apache.org/repositories/dependencies): dependency type, classifier, scope, and how the resolver selects artifacts.
4. [Apache Maven — POM Reference](https://maven.apache.org/pom.html): meanings of `packaging`, `type`, `classifier`, and `dependencyManagement`.
5. [Apache Maven — Guide to Using Attached Tests](https://maven.apache.org/guides/mini/guide-attached-tests.html): creating and consuming test JARs.
6. [Apache Maven JAR Plugin — Create a Test JAR](https://maven.apache.org/plugins/maven-jar-plugin/examples/create-test-jar.html): `test-jar` plugin example and limitations on propagating test dependencies.
7. [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): distinguishing `compile`, `package`, `install`, and `deploy`.
