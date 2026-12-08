# finalName and How It Differs from Maven Artifact Coordinates

## 1. Why Can the JAR Name in target/ Differ from the Artifact Name?

When working with Maven, you may see two paths referring to **the same build** with different filenames:

~~~text
In the project after mvn package:
target/inventory-cli.jar

In the local Maven repository after mvn install:
~/.m2/repository/org/example/build/cli-tool/2.4.0/cli-tool-2.4.0.jar
~~~

This is **not a Maven bug**. The two names have two distinct responsibilities:

- `<build><finalName>inventory-cli</finalName>` controls **the base name of the packaged file in the build directory**, normally `target/inventory-cli.jar` with the Maven JAR Plugin.
- The coordinates `groupId:artifactId:version`, combined with type/extension and classifier when needed, identify **the artifact in a Maven repository**. In this example, that is `org.example.build:cli-tool:2.4.0`.

**Core principle:**

> **`finalName` is the build output filename, not part of Maven coordinates. Changing `finalName` does not change `groupId`, `artifactId`, `version`, or the coordinates another project declares in `<dependency>`.**

This is essential knowledge when writing CI/CD pipelines, creating JARs runnable via `java -jar`, configuring artifact uploads, releasing libraries, or managing multi-module Maven builds.

This lesson focuses on Maven 3.9.x and Java 17, with a runnable JAR example and a consumer project verifying that a `finalName` different from `artifactId` still resolves dependencies normally by coordinates.

## 2. Three Naming Groups to Keep Separate

### 2.1. Maven Coordinates: Artifact Identity

The POM has:

~~~xml
<groupId>org.example.build</groupId>
<artifactId>cli-tool</artifactId>
<version>2.4.0</version>
<packaging>jar</packaging>
~~~

The three primary fields `groupId`, `artifactId`, and `version` are commonly called **GAV**. When describing a specific artifact file precisely, **classifier** (if any) and **type/extension** also apply. Maven can identify both a main JAR and `-sources.jar` under the same GAV with different classifiers.

These values answer:

- **Who/what scope?** `org.example.build`
- **Which artifact/module?** `cli-tool`
- **Which version?** `2.4.0`
- **What primary output type?** `jar`

Consumers declare dependencies based on these coordinates, not on `inventory-cli.jar`.

### 2.2. Build Output Filename: The File in target/

The POM adds:

~~~xml
<build>
    <finalName>inventory-cli</finalName>
</build>
~~~

Per the Maven POM Reference, `finalName` is **the base name, excluding extension**, of the packaged artifact. With the Maven JAR Plugin in a standard setup, the output is:

~~~text
target/inventory-cli.jar
~~~

If `finalName` is omitted, the default value is normally:

~~~text
${project.artifactId}-${project.version}
~~~

so the same project would produce:

~~~text
target/cli-tool-2.4.0.jar
~~~

`finalName` is not where you put a `target/...` path or a `.jar` extension; it is a **base name**. To change the output directory, use the separate build directory or plugin `outputDirectory` mechanism, checking the specific plugin's behavior.

### 2.3. Repository Artifact Filename: Normalized by Coordinates

When running `mvn install` or `mvn deploy`, Maven places the artifact and POM into the repository according to the coordinates/layout model:

~~~text
org/example/build/cli-tool/2.4.0/
    cli-tool-2.4.0.jar
    cli-tool-2.4.0.pom
~~~

For a normal release version and standard Maven repository layout, the name is normalized from **artifactId-version**, rather than literally keeping `finalName`. That is why a binary created as `inventory-cli.jar` still appears as `cli-tool-2.4.0.jar` when installed or published in a Maven repository.

Do not confuse **renaming a physical file** with **changing an artifact's identity**.

## 3. Comparison Table: What Changes and What Does Not?

Assume the coordinates are always `org.example.build:cli-tool:2.4.0` and the standard Maven JAR Plugin is used.

| `finalName` Configuration | JAR After `package` | Main Artifact After `install` | Coordinates Used by Consumer |
| --- | --- | --- | --- |
| Not specified | `target/cli-tool-2.4.0.jar` | `cli-tool-2.4.0.jar` | `org.example.build:cli-tool:2.4.0` |
| `inventory-cli` | `target/inventory-cli.jar` | `cli-tool-2.4.0.jar` | Unchanged |
| `stable-cli` | `target/stable-cli.jar` | `cli-tool-2.4.0.jar` | Unchanged |
| `release-2_4` | `target/release-2_4.jar` | `cli-tool-2.4.0.jar` | Unchanged |

If you change **`artifactId`** to `inventory-cli` while keeping `finalName` as `stable-cli`, the repository path/name changes to match the new `artifactId`, while the output file remains `target/stable-cli.jar`. If you bump **`version`** to `2.5.0` without changing `finalName`, the repository path changes to `.../2.5.0/cli-tool-2.5.0.jar`, yet local build output may still be `stable-cli.jar`.

These are two independent axes of change, even though `finalName`'s default uses `artifactId` and `version` and thus makes them look coupled.

**Scope note:** other Maven plugins can compute filenames independently, add classifiers, prefixes/suffixes, or produce multiple outputs. This table covers **ordinary main JARs** under the JAR Plugin; it does not promise every ZIP/WAR/uber-JAR or custom build plugin behaves identically.

## 4. From Source to JAR to Maven Repository

Picture the flow of a single build:

~~~text
pom.xml
  groupId    = org.example.build
  artifactId = cli-tool
  version    = 2.4.0
  packaging  = jar
  finalName  = inventory-cli
            |
            v
mvn package
            |
            v
target/inventory-cli.jar   <-- name affected by finalName
            |
            v
mvn install                <-- installs main artifact per POM coordinates
            |
            v
~/.m2/repository/org/example/build/cli-tool/2.4.0/
  cli-tool-2.4.0.jar        <-- name by coordinates
  cli-tool-2.4.0.pom
            |
            v
Maven consumer dependency:
  org.example.build:cli-tool:2.4.0
~~~

`mvn package` creates the physical file for you to run directly or distribute via CI. `mvn install` is a later lifecycle phase: it installs the artifact and POM into the **local repository** so other Maven projects on the same machine can resolve it. `mvn deploy` goes further to publish the artifact to a configured remote repository when permitted.

**A Maven repository is a coordinate-addressed store**, not a folder where consumers arbitrarily look up files by whatever name `finalName` produced.

This also explains why changing `finalName` **does not change the module name** displayed in `mvn dependency:tree` or where artifacts are fetched from a repository.

## 5. Complete Java 17 Hands-On Example: A JAR Named inventory-cli.jar

Create an **independent** project:

~~~text
jar-finalname-demo/
├── pom.xml
└── src/main/java/org/example/buildtool/
    ├── Greeter.java
    └── Main.java
~~~

Objectives:

1. `pom.xml` has artifact coordinates `org.example.build:cli-tool:2.4.0`.
2. `<finalName>inventory-cli</finalName>` sets the build output filename to `target/inventory-cli.jar`.
3. Maven JAR Plugin writes `Main-Class` into the manifest so `java -jar` works.
4. Maven Install Plugin installs the same artifact into the repository under coordinates `cli-tool:2.4.0`.
5. An independent Maven consumer declares `<artifactId>cli-tool</artifactId>`, not `inventory-cli`.

There are no external Java runtime libraries beyond the JDK in the producer, so `java -jar` runs directly without needing a fat JAR or sidecar libraries. This condition is **intentional** to isolate filename/manifest concepts from classpath complexity.

### 5.1. Complete pom.xml

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <!-- Maven coordinates: the stable identity in repositories -->
    <groupId>org.example.build</groupId>
    <artifactId>cli-tool</artifactId>
    <version>2.4.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <build>
        <!-- Only the local package's base filename, without .jar -->
        <finalName>inventory-cli</finalName>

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
                            <mainClass>org.example.buildtool.Main</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-install-plugin</artifactId>
                <version>3.1.3</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**This is a complete POM**, not a configuration fragment. Note:

- `groupId/artifactId/version` identifies artifact `org.example.build:cli-tool:2.4.0`.
- `packaging=jar` uses the normal JAR lifecycle; goal `jar:jar` packages at the `package` phase.
- `finalName=inventory-cli` specifies the **base filename in `target/`** for the JAR Plugin when default naming is used.
- `maven-jar-plugin` has `archive/manifest/mainClass` to add `Main-Class`, which is **completely distinct from `finalName`**.
- The `maven-install-plugin` version is pinned for a consistent install phase, without needing to explicitly bind the `install` goal because the `jar` packaging lifecycle handles that by standard rules.
- `maven.compiler.release=17` requests Java 17 bytecode/APIs when using a compatible compiler; the machine still needs an appropriate JDK, as this does not install one.
- `project.build.sourceEncoding=UTF-8` controls source encoding for supporting plugins.

Coordinates `org.example.build:cli-tool:2.4.0` are self-authored examples. Do not assume they exist on Maven Central.

### 5.2. Greeter.java

File `src/main/java/org/example/buildtool/Greeter.java`:

~~~java
package org.example.buildtool;

public final class Greeter {
    private Greeter() {
    }

    public static String greet(String rawName) {
        String name = rawName.strip();
        if (name.isEmpty()) {
            name = "guest";
        }
        return "Hello, " + name + "!";
    }
}
~~~

`Greeter` provides a standalone public API for the **Maven consumer** in a later section. The code uses JDK 17's `String.strip()`, with no third-party libraries. `rawName` in the demo is non-null; passing `null` triggers a `NullPointerException`, which is not handled here.

Method results:

~~~text
Greeter.greet(" Maven ") -> "Hello, Maven!"
Greeter.greet("   ")     -> "Hello, guest!"
~~~

The snippet above **illustrates return values**, not stdout of the Java source file. Only classes with `main` can be executed directly.

### 5.3. Main.java

File `src/main/java/org/example/buildtool/Main.java`:

~~~java
package org.example.buildtool;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(Greeter.greet(" Maven "));
        System.out.println("args=" + args.length);
    }
}
~~~

This is the entry point for `java -jar`. It has the exact method `public static void main(String[] args)`, and the fully qualified class is `org.example.buildtool.Main`—matching `mainClass` in the POM. **This class name does not depend on `finalName`.**

In this example, passing two arbitrary arguments to `java -jar` yields `args=2`. They are not used as names, only to check argument handling.

## 6. Build, Run the JAR, and Exact Stdout

In the `jar-finalname-demo/` directory:

~~~bash
mvn -B -ntp clean package
~~~

When compile/package succeeds, the central files will resemble:

~~~text
target/
├── classes/
│   └── org/example/buildtool/
│       ├── Greeter.class
│       └── Main.class
└── inventory-cli.jar
~~~

Maven may emit additional metadata, compiler status directories, and other resource/plugin outputs. The tree above is **abbreviated**, yet the main JAR file to look for is **`target/inventory-cli.jar`**.

Run from the project directory:

~~~bash
java -jar target/inventory-cli.jar one two
~~~

**Exact stdout of the Java command alone:**

~~~text
Hello, Maven!
args=2
~~~

`mvn package` has its own log (INFO, downloads, compile, jar creation...). Do not present these two lines as Maven's full stdout.

If you change `<finalName>inventory-cli</finalName>` to `<finalName>stable-cli</finalName>` and **run `mvn clean package`**, the new matching command is:

~~~bash
java -jar target/stable-cli.jar one two
~~~

**Java output remains the exact same two lines.** The filename changes, while the main class, logic, and Maven coordinates remain unchanged. In practice, run `clean` when comparing two names so stale JARs left in `target/` do not cause confusion.

### 6.1. Can It Run via Classpath?

Yes. `java -jar` is the JAR-manifest mode, whereas the command below invokes the compiled class directly:

~~~bash
java -cp target/classes org.example.buildtool.Main one two
~~~

The output is still:

~~~text
Hello, Maven!
args=2
~~~

In the second command, `inventory-cli.jar` **does not appear**, because the JVM runs from `target/classes`. This helps separate the **runtime class entry point** from the **product JAR file path**. For apps using third-party JARs, `-cp` must include appropriate runtime dependencies, not just `target/classes`.

## 7. Manifest: Main-Class Is a Different Concept from finalName

A JAR file is a ZIP archive that can contain `META-INF/MANIFEST.MF`. When running:

~~~bash
java -jar target/inventory-cli.jar
~~~

the Java launcher looks up `Main-Class` in the JAR's manifest to know which class to run. It **does not** infer the main class name from the filename `inventory-cli.jar`, `artifactId`, or `groupId`.

The POM used:

~~~xml
<configuration>
    <archive>
        <manifest>
            <mainClass>org.example.buildtool.Main</mainClass>
        </manifest>
    </archive>
</configuration>
~~~

This is a **Maven JAR Plugin configuration snippet**, not an element placed at the root `<project>`. It creates a manifest whose main entries look like:

~~~text
Manifest-Version: 1.0
Main-Class: org.example.buildtool.Main
~~~

**The actual manifest may contain other entries, versioned metadata, or different ordering/line endings.** The snippet above illustrates only two key entries, not the entire manifest byte-for-byte.

Four values not to conflate:

| Value | Example | What Is It Used For? |
| --- | --- | --- |
| `finalName` | `inventory-cli` | Output filename in `target`, excluding `.jar`. |
| `artifactId` | `cli-tool` | Artifact name in Maven coordinates/repository. |
| `version` | `2.4.0` | Artifact version, affecting repository path and dependency resolution. |
| `Main-Class` | `org.example.buildtool.Main` | Entry class launched by `java -jar`. |

If a JAR lacks `Main-Class` and you invoke `java -jar`, Java may report an error like `no main manifest attribute`, **even if the JAR filename is completely valid**. In that case, configure the manifest rather than changing `finalName`.

## 8. Inspecting JAR Contents with JDK Tools

The command:

~~~bash
jar --list --file target/inventory-cli.jar
~~~

typically lists at least:

~~~text
META-INF/
META-INF/MANIFEST.MF
org/example/buildtool/Greeter.class
org/example/buildtool/Main.class
~~~

This is an **abbreviated list** of entries to verify, not a guarantee of every entry, metadata item, or exact order from `jar --list` across different JDKs/plugins.

You can inspect by extracting into **a separate temporary directory** instead of cluttering the source root, or by using your IDE's ZIP/JAR viewer. For this lesson, `java -jar` succeeding is practical proof that **`Main-Class`** is configured properly and the class exists.

To inspect the JAR at the bytecode level (when debugging), you can use:

~~~bash
javap -classpath target/inventory-cli.jar org.example.buildtool.Main
~~~

You will see the `main(java.lang.String[])` declaration in `javap`'s output. This is a JDK tool reading classes from the JAR without needing a Maven repository. It **does not** indicate whether the project has been deployed to a remote repository.

With Java 17, check tool versions in the terminal:

~~~bash
java --version
javac --version
mvn --version
~~~

Maven may be running on a different JDK than the `java` command on `PATH` if the environment has toolchains/`JAVA_HOME`. Check that if the JAR throws `UnsupportedClassVersionError`.

## 9. install: Same Artifact, Named by Coordinates in the Local Repository

Once `package` works properly, from the producer project:

~~~bash
mvn -B -ntp clean install
~~~

The lifecycle runs up to `install` and installs the main JAR/POM into the local Maven repository. With the example's coordinates and default repository, the expected location is:

~~~text
~/.m2/repository/
└── org/example/build/cli-tool/2.4.0/
    ├── cli-tool-2.4.0.jar
    └── cli-tool-2.4.0.pom
~~~

**Important:** Maven Install Plugin uses the project's `groupId/artifactId/version` to determine the repository path. It does not take `finalName=inventory-cli` to create `.../inventory-cli/2.4.0/inventory-cli.jar`.

This means:

- Inside `target/`: it remains `inventory-cli.jar`.
- Inside the local repository: the main artifact uses the standard name `cli-tool-2.4.0.jar`.
- Consumers use `org.example.build:cli-tool:2.4.0`.
- The installed JAR contains the exact compiled classes and manifest created during `package` (assuming no plugin modifies the artifact between phases). Maven copies/places the file into the local repository per its rules.
- Consumers do not need to know `inventory-cli.jar` when resolving via Maven.

The default local repository path can be overridden via `~/.m2/settings.xml` or `-Dmaven.repo.local=...`. **Never hardcode `~/.m2/repository` as an invariable rule** in production scripts.

Another way to verify:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.1:evaluate -Dexpression=project.artifactId -q -DforceStdout
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.1:evaluate -Dexpression=project.build.finalName -q -DforceStdout
~~~

With the sample project and a supported Help Plugin goal, the respective evaluated expressions are:

~~~text
cli-tool
inventory-cli
~~~

These are **two separate outputs corresponding to the two commands**, not a guarantee of verbatim log output, since `-q`, plugin resolution, and environment can affect printed messages. They demonstrate that the Maven model treats the two fields as distinct.

## 10. Consumer Project: Do Not Use finalName to Declare Dependencies

This is the most important practical test: a second project still resolves the artifact by **coordinates**, regardless of what the file in the producer's `target/` is named.

After running `mvn install` in the producer, create an **independent** project alongside it:

~~~text
finalname-workshop/
├── jar-finalname-demo/          # producer, already installed
│   └── ...
└── cli-consumer/
    ├── pom.xml
    └── src/main/java/org/example/consumer/ConsumerMain.java
~~~

You do not need to put both into a Maven aggregator for the consumer to find the installed artifact; the shared local repository suffices for this example. In practice, you can use a multi-module reactor if you want to build them together, yet Maven dependencies must still be declared by coordinates.

### 10.1. Complete Consumer pom.xml

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example.consumer</groupId>
    <artifactId>cli-consumer</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.example.build</groupId>
            <artifactId>cli-tool</artifactId>
            <version>2.4.0</version>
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
            </plugin>
        </plugins>
    </build>
</project>
~~~

**This is the complete consumer POM.** Pay attention to:

- The dependency has `artifactId=cli-tool`, because the producer's coordinate is `cli-tool`.
- There is no `<artifactId>inventory-cli</artifactId>`.
- There is no dependency `<finalName>`, because `finalName` **is not a dependency coordinate field**.
- The consumer has its own `artifactId` (`cli-consumer`) and uses the default build filename `cli-consumer-1.0.0.jar`, since **the consumer POM does not configure `finalName`**.

If mistakenly written as:

~~~xml
<dependency>
    <groupId>org.example.build</groupId>
    <artifactId>inventory-cli</artifactId>
    <version>2.4.0</version>
</dependency>
~~~

then those are **different coordinates**, which normally fail to resolve the artifact the producer installed. **This snippet only illustrates an incorrect configuration** and must not be used in the runnable consumer POM.

### 10.2. ConsumerMain.java

File `cli-consumer/src/main/java/org/example/consumer/ConsumerMain.java`:

~~~java
package org.example.consumer;

import org.example.buildtool.Greeter;

public final class ConsumerMain {
    private ConsumerMain() {
    }

    public static void main(String[] args) {
        System.out.println("consumer=" + Greeter.greet(" Maven "));
    }
}
~~~

This code imports `Greeter` from the producer JAR. It neither knows nor needs to know about `target/inventory-cli.jar` in the producer project.

### 10.3. Building the Consumer

From `cli-consumer/`, with producer `cli-tool:2.4.0` already installed in the same Maven local repository:

~~~bash
mvn -B -ntp clean package
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
~~~

`dependency:tree` shows the artifact identified by coordinates such as:

~~~text
org.example.build:cli-tool:jar:2.4.0:compile
~~~

This is **an illustrative single line from the dependency graph**, not the entire Maven output. You will not see `inventory-cli` as the producer's `artifactId`.

Create a runtime dependency directory for running Java outside Maven:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:copy-dependencies -DincludeScope=runtime -DoutputDirectory=target/dependency
~~~

Since the producer has no third-party runtime dependencies, the primary file expected in this directory is:

~~~text
target/dependency/cli-tool-2.4.0.jar
~~~

The JAR name **is copied by the plugin from the resolved repository artifact** by convention, not `inventory-cli.jar` from the producer's build output. This illustrates behavior under default `copy-dependencies` configuration/parameters; options like `stripVersion` or `prependGroupId` can alter copied names.

On Linux/macOS:

~~~bash
java -cp "target/classes:target/dependency/*" org.example.consumer.ConsumerMain
~~~

On Windows PowerShell/CMD:

~~~text
java -cp "target\classes;target\dependency\*" org.example.consumer.ConsumerMain
~~~

**Exact stdout of the Java command alone** in the demo:

~~~text
consumer=Hello, Maven!
~~~

The consumer compiled and ran successfully **without knowing `finalName`**. This is hands-on proof of the independence between build filenames and Maven artifact coordinates.

## 11. deploy: Remote Repositories Also Receive Artifacts by Coordinates

With the Maven Deploy Plugin, if the producer POM configures `distributionManagement` and has write permissions to the remote repository, running:

~~~bash
mvn -B -ntp clean deploy
~~~

builds, installs, and deploys the main artifact and POM by coordinates. For a `2.4.0` release artifact in a standard repository layout, the path is typically:

~~~text
<repository-base-url>/
  org/example/build/cli-tool/2.4.0/
    cli-tool-2.4.0.jar
    cli-tool-2.4.0.pom
~~~

`<repository-base-url>` above **is documentation notation**, not a directly usable address. A repository manager may expose API/UI paths differing from the physical layout, yet Maven coordinates remain the identifier used for resolution.

Do not run `mvn deploy` against a real repository just to test filename changes without publish authorization. You can learn everything about `finalName` vs. coordinates using `package`/`install` locally.

**You cannot change an artifact's identity on Maven Central merely by setting `finalName`.** If you want consumers to use a new artifact name, you must change **`artifactId`** in the POM, release new coordinates, and update consumers; that is a dependency compatibility and release governance change, not a simple packaging tweak.

## 12. finalName Does Not Change version, and Vice Versa

Suppose a producer has:

~~~xml
<artifactId>cli-tool</artifactId>
<version>2.4.0</version>
<build>
    <finalName>inventory-cli</finalName>
</build>
~~~

On a version bump:

~~~xml
<artifactId>cli-tool</artifactId>
<version>2.5.0</version>
<build>
    <finalName>inventory-cli</finalName>
</build>
~~~

The output in `target/` may still be:

~~~text
target/inventory-cli.jar
~~~

yet the installed artifact changes to:

~~~text
org/example/build/cli-tool/2.5.0/cli-tool-2.5.0.jar
~~~

and new consumers must use `<version>2.5.0</version>` to obtain that newer release.

**Practical consequences:**

- A fixed name `inventory-cli.jar` keeps deployment scripts simple since filenames do not change per version.
- Yet it also makes it easy to **overwrite build output artifacts of different versions** when copying into a shared directory.
- In CI, alongside the filename, record **GAV, Git commit SHA, build job ID, and checksum** in release records/provenance.
- When uploading to file storage or a Docker build context, never treat `inventory-cli.jar` as proof of which version the file belongs to. The same filename can hold bytecode from many different builds.
- If you want the version visible in the filename for easy comparison, keep the default `artifactId-version` or use an appropriate convention rather than forcing a fixed name.

Conversely, if you remove `finalName` from the POM after a version bump, the default becomes `cli-tool-2.5.0` and the target JAR becomes `target/cli-tool-2.5.0.jar`. Maven coordinates still come from the POM fields, not from that filename.

## 13. finalName, directory, outputDirectory, and Actual Filenames

Maven has several path-related build settings:

| Setting | Typical Role |
| --- | --- |
| `<build><directory>...` | Maven build output directory, defaults to `target`. |
| `<build><finalName>...` | Base name of the packaged artifact, defaults to `artifactId-version`. |
| Maven JAR Plugin `<outputDirectory>...` | Directory where the JAR Plugin writes the JAR file, defaults to `${project.build.directory}`. |
| Maven JAR Plugin `<classifier>...` | Distinguishes supplemental artifacts when configured to create/attach them. |
| `groupId/artifactId/version` | Maven coordinates in repositories. |

In most JAR projects:

~~~text
build.directory = target
build.finalName = inventory-cli
result          = target/inventory-cli.jar
~~~

If a plugin picks another output directory or ignores `project.build.finalName`, the result may differ. **Do not infer every plugin's filenames and paths solely from `finalName`**; consult the documentation for the exact goal/plugin version in use.

Be careful with relative paths:

- `finalName` is a **filename base**; do not put `/` or `\` inside it to simulate subdirectories.
- In CI, `target/inventory-cli.jar` is **relative to the module's working directory**.
- Multi-module Maven projects have multiple `target/` directories: `module-a/target/...` and `module-b/target/...`.
- For builds on Windows, shell paths differ from Linux; Maven properties `project.build.directory`/`project.build.finalName` are appropriate for plugins, while OS-level commands must match the operating system.

## 14. Distinguishing finalName from Plugin-Specific JAR Configuration

The Maven JAR Plugin can accept its own configuration for an output archive, for example:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-jar-plugin</artifactId>
    <version>3.4.2</version>
    <configuration>
        <finalName>special-jar-name</finalName>
    </configuration>
</plugin>
~~~

This is an **illustrative plugin config snippet**, not the main runnable POM in Section 5. With a Maven JAR Plugin version supporting the `finalName` parameter, plugin-level config may **affect only that plugin's output**. Depending on plugin version and setup, setting a plugin-level `finalName` different from `project.build.finalName` can leave other goals reading the original `project.build.finalName`.

Therefore, to rename **a module's main product** while keeping common behavior predictable, `<build><finalName>...` is usually clearer. Override `<plugin><configuration><finalName>...` only when you understand the goals, archive attachments, and cross-plugin interactions involved.

**Do not automatically assume `-DfinalName=...` or `-Dproject.build.finalName=...` is a reliable way to rename output in every project.** A user property might not map to changing the Maven model field; a plugin may expose its own property or the POM may lock configuration. If a profile needs to change the name, write `<build><finalName>...` explicitly as supported by the Maven model, or reference an intermediate property you define.

## 15. Using an Intermediate Property If You Want a Configurable Filename

A clean pattern is defining your own property and **referencing it from `finalName`**:

~~~xml
<properties>
    <distribution.file.basename>inventory-cli</distribution.file.basename>
</properties>

<build>
    <finalName>${distribution.file.basename}</finalName>
</build>
~~~

This is a **POM fragment**, not a full POM. Now the build field `finalName` references a project-owned property.

You can design per-environment profiles:

~~~xml
<profiles>
    <profile>
        <id>portable</id>
        <properties>
            <distribution.file.basename>inventory-cli</distribution.file.basename>
        </properties>
    </profile>
    <profile>
        <id>descriptive</id>
        <properties>
            <distribution.file.basename>cli-tool-2.4.0</distribution.file.basename>
        </properties>
    </profile>
</profiles>
~~~

**This snippet illustrates profiles** and must be properly integrated into a POM with a default property. The goal is keeping all settings easy to control. In production, avoid manually duplicating the `2.4.0` version string when `${project.version}` can be used, so you do not accidentally emit files named with a stale version.

More stable profile example:

~~~xml
<properties>
    <distribution.file.basename>${project.artifactId}-${project.version}</distribution.file.basename>
</properties>
~~~

However, **do not assume a renaming profile changes GAV**. Even if the output file is called `inventory-cli.jar` in the `portable` profile, repository identity remains `cli-tool:2.4.0`.

A good convention: allow profiles to alter only the **packaging artifact filename**, never unexpectedly changing `groupId/artifactId/version` per environment. If versions are computed dynamically via CI-friendly versions, examine the Maven model, flatten plugin, and release policy separately; `finalName` does not solve publishing version management.

## 16. finalName Is Not a Classifier

Classifier is an optional coordinate component used to distinguish multiple artifacts **sharing the same `groupId/artifactId/version/extension`**.

Example of a project with a main artifact and a source archive:

~~~text
org.example.build:cli-tool:2.4.0:jar           # main jar
org.example.build:cli-tool:2.4.0:jar:sources   # sources jar (descriptive notation)
~~~

In Maven dependency XML, the classifier is declared separately:

~~~xml
<dependency>
    <groupId>org.example.build</groupId>
    <artifactId>cli-tool</artifactId>
    <version>2.4.0</version>
    <classifier>sources</classifier>
    <type>jar</type>
</dependency>
~~~

This is an **illustrative fragment**; a `sources` JAR holds sources and is normally **unsuitable as a dependency for compiling classes**, so use it only when you genuinely need the source artifact. The sample project does not generate `-sources.jar` because the Maven Source Plugin is not configured.

If the Source Plugin attaches the archive, release filenames in a Maven repository are normally:

~~~text
cli-tool-2.4.0.jar
cli-tool-2.4.0-sources.jar
~~~

Both share the same GAV, yet have different classifiers. **`finalName` does not add a classifier to the main artifact's coordinates.** The physical output filename of a classifier archive in `target` may follow `finalName` or plugin-specific rules; do not infer repository artifact names solely from target filenames.

Avoid a common mistake: setting `finalName` to `cli-tool-2.4.0-sources` and thinking you published a proper sources artifact. If the plugin still attaches it as the main JAR, no classifier has actually been **assigned**. Coordinates needing classifiers must be declared via an appropriate plugin/attachment mechanism.

## 17. finalName and Packaging: JAR, WAR, EAR, ZIP

`finalName` is a field in Maven `build`, not exclusive to JARs. Still, the final filename also depends on **packaging and the executing plugin**:

| Packaging / Tool | Common Output | Things to Watch |
| --- | --- | --- |
| `jar` + Maven JAR Plugin | `target/${finalName}.jar` | Can add classifiers, attach artifacts. |
| `war` + Maven WAR Plugin | `target/${finalName}.war` | WAR filename and server deployment context path are two separate concepts depending on container/config. |
| `ear` + Maven EAR Plugin | `target/${finalName}.ear` | EAR packaging has its own configuration and module descriptors. |
| `pom` parent/aggregator | Does not create a JAR/WAR of the same name by default | Do not use `finalName` expecting a binary output from a parent `pom` project. |
| Maven Assembly Plugin | May create `${finalName}-<descriptorId>.zip` or other names | Final naming depends on plugin, descriptor, `appendAssemblyId`. |
| Maven Shade Plugin | Can replace the main JAR or attach a shaded classifier | Behavior depends on `shadedArtifactAttached`, `shadedClassifierName`, and config. |

**Do not treat this table as a guarantee across all plugin versions/configs.** For projects with custom packaging, check which goal actually creates which artifact and under what coordinates it gets **attached**.

For example, a WAR named `inventory-web.war` does not change `artifactId` to `inventory-web`. Maven dependencies and repositories still follow the WAR artifact's `groupId:artifactId:version`.

## 18. A Runnable JAR Does Not Mean “Fat JAR”

The example POM configured:

~~~xml
<archive>
    <manifest>
        <mainClass>org.example.buildtool.Main</mainClass>
    </manifest>
</archive>
~~~

and `finalName=inventory-cli`. The result is a JAR **with `Main-Class`**, yet **nothing in these two settings guarantees all third-party runtime dependencies are packaged into a single file**.

In the demo, `java -jar target/inventory-cli.jar` works because the code uses only the JDK. If `Main` later imports an external library:

~~~java
import org.apache.commons.lang3.StringUtils;
~~~

adding a `compile` dependency in the Maven POM alone is not enough for `java -jar inventory-cli.jar` to run standalone on a machine lacking those libraries on the runtime classpath. The plain JAR Plugin **does not turn the main JAR into an uber-JAR**.

Options when external dependencies exist:

- Distribute sidecar JARs alongside a launcher with an appropriate classpath.
- Create a manifest `Class-Path` matching the distribution layout, provided the app and JDK launcher can access libraries at the needed relative paths.
- Use Maven Shade Plugin or Assembly Plugin with suitable configuration to create a bundled/fat JAR, potentially merging services/signatures/resources.
- Use packaging/container launchers suited to server applications instead of forcing everything into an executable JAR.

**Maven `finalName` does not configure manifest `Class-Path` or `Main-Class`.** Those belong to the archive plugin and launcher. Renaming a JAR when the runtime lacks dependencies leaves it missing dependencies.

When Shade/Assembly replaces the main artifact or attaches a classifier, **check the final coordinates installed/deployed**. Never assume a fat JAR shares the same binary role and classifier as the main JAR before verifying plugin configuration.

## 19. SNAPSHOT and Timestamped Artifacts: A Special Case

With:

~~~xml
<groupId>org.example.build</groupId>
<artifactId>cli-tool</artifactId>
<version>2.5-SNAPSHOT</version>
<build>
    <finalName>inventory-cli</finalName>
</build>
~~~

`mvn package` can still produce:

~~~text
target/inventory-cli.jar
~~~

`mvn install` normally installs the snapshot in the local repository under `baseVersion` `2.5-SNAPSHOT`, for example:

~~~text
.../cli-tool/2.5-SNAPSHOT/cli-tool-2.5-SNAPSHOT.jar
~~~

When running `mvn deploy` to a snapshot remote repository supporting unique timestamped snapshots, the server may store:

~~~text
.../cli-tool/2.5-SNAPSHOT/
    cli-tool-2.5-20261110.120000-1.jar
    cli-tool-2.5-20261110.120000-1.pom
    maven-metadata.xml
~~~

**The timestamp and buildNumber in this example are illustrative**, not a prediction of actual repository output. Maven metadata lets consumers resolve baseVersion `2.5-SNAPSHOT` to the matching timestamped file.

Even with snapshots, `finalName` is not the source of `groupId/artifactId/version`. The remote name is computed from Maven repository layout and resolved snapshot version, not copied literally from `inventory-cli.jar`.

If you need to lock down a reproducible binary, manage versions, repository immutability, build provenance, and checksums; pinning `finalName` alone does not make a snapshot an immutable artifact.

## 20. Multi-Module and Parent POM: Each Module Has Its Own Coordinates

An aggregator can declare:

~~~xml
<modules>
    <module>core</module>
    <module>cli</module>
</modules>
~~~

Each Maven child has its own `pom.xml` and `artifactId`. If the parent defines:

~~~xml
<build>
    <finalName>shared-name</finalName>
</build>
~~~

and children inherit this setting, **multiple modules can produce files with the exact same name `shared-name.jar` in different `target/` directories**. They will not collide during the reactor build because each child has its own `target/`, yet **they can easily overwrite one another if CI gathers all JARs into a single shared deployment directory**.

Therefore:

1. If you want default filenames unique per module, it is usually better to use `${project.artifactId}-${project.version}` or a convention including `artifactId`.
2. If only the CLI application needs a fixed name, place `finalName` in the **CLI module's** POM rather than the shared parent, unless organization-wide behavior is intended.
3. Do not use `<modules>` to assume children inherit `finalName`; **parent inheritance** and **reactor aggregation** are different. A child must declare `<parent>` appropriately to inherit settings.
4. With `packaging=pom` on the parent, there is normally no main archive matching `finalName`.
5. A Maven dependency between child modules still requires `groupId/artifactId/version` coordinates; matching `finalName` does not create a dependency.
6. In CI, store artifacts with module-specific paths, or include coordinates/versions to distinguish them rather than uploading all `target/*.jar` into one folder.

A safe way to inspect output is using the Maven Help Plugin **per module**; never guess from filenames:

~~~bash
mvn -pl :cli help:evaluate -Dexpression=project.build.finalName -q -DforceStdout
mvn -pl :cli help:evaluate -Dexpression=project.artifactId -q -DforceStdout
~~~

These commands only serve as samples for a reactor actually containing an `artifactId` named `cli`. In the single-module example in Section 5, `-pl :cli` does not apply.

## 21. CI/CD: Picking the Right Local File While Publishing by Coordinates

In a pipeline, you may need to copy the JAR to a Docker build context or upload it to release storage. When a POM has `finalName=inventory-cli`:

~~~bash
mvn -B -ntp clean package
java -jar target/inventory-cli.jar one two
~~~

CI can upload **`target/inventory-cli.jar`**, since that is the generated build output file. However, if the pipeline publishes to a Maven repository, use `mvn deploy` or official repository tooling to publish **by coordinates**.

**Avoid misconfigurations such as:**

- CI expects `target/cli-tool-2.4.0.jar` while the POM changed `finalName` to `inventory-cli` → file not found.
- CI uses `inventory-cli.jar` as the `artifactId` for a custom `install:install-file` → artifact published under unintended coordinates.
- CI copies `target/*.jar` without distinguishing main, sources, javadoc, shaded, or tests JARs → may pick the wrong artifact.
- CI builds multiple modules with the same `finalName` and flattens all outputs into one folder → files overwrite each other.
- CI infers version from `finalName`, when the value was fixed and does not track version bumps → poor traceability.
- CI sets `Main-Class` yet omits runtime dependencies → artifact uploads fine yet `java -jar` fails at runtime.

The safe practice is to **verify both layers**: `target/` has the right file to run/package, while `groupId:artifactId:version` is right for installing/resolving/releasing.

A simple GitHub Actions example for a project with a committed Maven Wrapper:

~~~yaml
name: Build executable JAR
on:
  push:
  pull_request:

jobs:
  package:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
      - name: Build JAR
        run: ./mvnw -B -ntp clean package
      - name: Smoke test executable JAR
        run: java -jar target/inventory-cli.jar one two
      - uses: actions/upload-artifact@v4
        with:
          name: inventory-cli-build
          path: target/inventory-cli.jar
~~~

**This workflow example assumes the repository has Maven Wrapper `mvnw`**; the demo in Section 5 does not create a wrapper itself. If no wrapper exists, configure the matching Maven version in the runner and run `mvn`. It is a packaging/smoke-test example, **not** deploying to a Maven repository or publishing artifacts externally.

If reproducibility is needed, add checksum verification and record the commit/CI run/version in artifact provenance; `finalName` alone cannot prove provenance.

## 22. What Happens If You Simply Rename a JAR via a Shell Command?

Suppose you build with defaults:

~~~text
target/cli-tool-2.4.0.jar
~~~

and then run an external copy/rename outside Maven to:

~~~text
target/inventory-cli.jar
~~~

That is **a filesystem operation**, not equivalent to modifying the Maven POM.

Points to keep in mind:

- Maven coordinates `org.example.build:cli-tool:2.4.0` **do not change** just because the file was copied/renamed.
- `Main-Class` in the manifest **does not appear** if the original JAR lacked it.
- If you still run `mvn install` through the lifecycle, the Install Plugin uses **the main artifact attached/packaged by the project**, with no guarantee it will pick up a file you manually copied/renamed outside Maven.
- An arbitrary file named `inventory-cli.jar` **is not a trustworthy Maven artifact** without coordinates/POM or proper attachment/installation.
- If you must publish a file produced outside Maven, goals `install:install-file`/`deploy:deploy-file` exist with explicit metadata/coordinates. That is a separate workflow requiring careful alignment of the POM and repository policies.

In particular, never run `install-file` with coordinates **guessed from the filename** when the file has a custom name; supply the exact `groupId/artifactId/version/type` matching the dependency contract consumers will use.

## 23. Common Errors and How to Fix Them

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| After `mvn package`, `target/cli-tool-2.4.0.jar` is missing. | `finalName=inventory-cli` changed the output filename. | Check `project.build.finalName` and `target/inventory-cli.jar`. |
| After `mvn install`, repository lacks `inventory-cli.jar`. | Repository filenames follow coordinates. | Look for `cli-tool-2.4.0.jar` under `org/example/build/cli-tool/2.4.0`. |
| Consumer declares `inventory-cli:2.4.0` and fails to resolve. | Confused `finalName` with `artifactId`. | Use `org.example.build:cli-tool:2.4.0`. |
| `java -jar target/inventory-cli.jar` reports missing `Main-Class`. | Manifest lacks entry point configuration. | Add appropriate JAR Plugin `archive/manifest/mainClass`. |
| `java -jar` has `Main-Class` yet throws `NoClassDefFoundError`. | Plain JAR does not bundle runtime dependencies. | Check project runtime graph, launcher/manifest `Class-Path`, or Shade/Assembly. |
| `java -cp target/classes ...` works, `java -jar` fails. | Two different launcher modes; manifest/path/dependencies incorrect. | Inspect manifest and check packaging. |
| CI uploads `target/*.jar` yet grabs the wrong sources/shaded JAR. | Multiple JAR outputs or classifiers. | Use explicit paths, inspect attached artifacts/classifiers. |
| Version changed yet `target/inventory-cli.jar` kept the same name. | `finalName` is fixed. | Expected behavior; track version/provenance separately or use default naming. |
| Two Maven children output the same `shared-name.jar`. | Parent `finalName` inherited or module settings collide. | Keep module paths, include `artifactId` in name, or override per module. |
| Set `<finalName>target/myapp.jar</finalName>`. | Confused base filename with path/extension. | Set `finalName=myapp`; configure a separate output directory if truly needed. |
| `-DfinalName=xyz` does not change the file. | Property might not map to the Maven model field. | Use `build/finalName` or an explicitly referenced intermediate property. |
| Repository holds `cli-tool-2.4.0.jar` with unexpected bytes. | Artifact modified between phases, mutable repo, wrong project/version selected. | Check checksums, build logs, main artifact attachments, and release immutability. |
| Running `mvn install` in consumer cannot find producer artifact. | Producer not installed/deployed or different local repos used. | Install producer with proper coordinates or build via reactor/remote repo. |
| SNAPSHOT remote file has a timestamped name. | Snapshot repository uses timestamped naming/metadata. | Consumers still resolve baseVersion `-SNAPSHOT` via metadata; do not use `finalName` to guess filenames. |
| Production build fails on JDK version. | `maven.compiler.release` does not install a JDK. | Check `mvn --version` and toolchains/`JAVA_HOME`; select a valid JDK. |
| WAR sets `finalName` yet server deploy context is wrong. | WAR filename and runtime context config can differ. | Check container/WAR plugin/server deployment settings. |

A concise debugging workflow:

~~~text
1. Confirm POM: groupId/artifactId/version/packaging
2. Confirm build.finalName and jar/war/shade plugin config
3. Run mvn clean package
4. Inspect the exact output file in target
5. Inspect JAR manifest / Main-Class / runtime dependencies
6. Run mvn install if consumers need to resolve by coordinates
7. Inspect normalized repository path and dependency:tree
8. Check release/CI artifact upload path, classifier, checksum
~~~

## 24. Checklist Before Releasing a JAR

- [ ] `groupId/artifactId/version` reflects the artifact's true public **identity**.
- [ ] `packaging` and the main artifact's extension/classifier match the binary type.
- [ ] `finalName` is used only to name local build output; do not expect it to alter GAV.
- [ ] Clear reason exists if overriding the default `artifactId-version`, e.g., a CLI launcher expecting a fixed name.
- [ ] Main class `<mainClass>...` matches a fully qualified class with `public static void main`.
- [ ] `java -jar` smoke test passes on the target JDK runtime with dependencies properly distributed.
- [ ] Checked `jar --list` and the manifest if archive plugins changed.
- [ ] `mvn install` creates the artifact under the right Maven coordinates; consumers declare `artifactId`, not `finalName`.
- [ ] In multi-module builds, `target/*.jar` files are not flattened into colliding names.
- [ ] Version/provenance tracking is preserved when `finalName` remains constant across releases.
- [ ] Attached artifacts (sources, tests, javadoc, shaded) have clear classifiers, not relying on ad-hoc filenames.
- [ ] Did not misuse `finalName` to configure output directories, repository IDs, or `Main-Class`.
- [ ] CI does not select JARs with overly broad wildcards; knows the exact file being uploaded/run.
- [ ] On deploy, repository policies/credentials and coordinates are valid; never test casually on a production repository.
- [ ] POM and plugins have sensibly pinned versions; check output naming/attachment behavior on plugin updates.
- [ ] If using `-SNAPSHOT`, understand the difference between local filenames and timestamped remote snapshots.

## 25. Self-Check Questions

1. **POM has `artifactId=cli-tool`, `version=2.4.0`, `finalName=inventory-cli`. Where is the JAR after `package`?**  
   With the default layout and JAR Plugin as in the example: `target/inventory-cli.jar`.

2. **After `install`, which artifact does a consumer look up in the local Maven repository?**  
   `org.example.build:cli-tool:2.4.0`, normally stored as `cli-tool-2.4.0.jar` under `org/example/build/cli-tool/2.4.0/`.

3. **Does changing `finalName` to `stable-cli` force consumers to change `artifactId`?**  
   No. Coordinates do not change; consumers continue declaring `cli-tool`.

4. **What happens if you change `artifactId` to `stable-cli` while keeping `finalName=inventory-cli`?**  
   The target output can still be `inventory-cli.jar`, yet GAV and repository paths change to reflect the new `artifactId`.

5. **What does `java -jar inventory-cli.jar` need to know the main class?**  
   `Main-Class` in `META-INF/MANIFEST.MF`; the filename provides no such information.

6. **Does installing an artifact via `mvn install` alter compiled class contents?**  
   That is not the purpose of `install`; it uses the artifact already produced and attached during the lifecycle, unless another plugin explicitly modifies the file.

7. **Does a JAR with `Main-Class` and a neat `finalName` automatically bundle runtime dependencies?**  
   No. To make it executable standalone with third-party libraries, design an appropriate runtime classpath/bundle.

8. **Does `finalName` automatically add a `sources` classifier?**  
   No. Classifier is a separate coordinate component requiring an appropriate attachment plugin.

9. **Does bumping version from `2.4.0` to `2.5.0` with a fixed `finalName` change the target filename?**  
   Not necessarily; in the demo it stays `inventory-cli.jar`, while repository path and dependency version change.

10. **Why do CI uploads with fixed filenames require provenance?**  
    Because multiple builds/versions can produce the exact same filename, so external metadata must attach Git SHA, GAV, timestamp/checksum for traceability.

11. **In multi-module builds, do two JARs with the same `finalName` automatically collide during build?**  
    Usually not if each module has its own build output directory; they can collide if gathered into one shared deployment folder.

12. **Can a Maven consumer resolve directly via a local path `target/inventory-cli.jar` without dependency coordinates?**  
    Standard Maven uses coordinates/repositories; mechanisms exist to load external files, though those are special workflows rather than normal `<dependency>` resolution.

13. **Does a remote snapshot with a timestamped filename use `finalName`?**  
    No. Versioned filenames in a repository are governed by Maven snapshot resolution/metadata.

14. **If the output filename is `my-tool.jar`, must the main class be named `my.tool.Main`?**  
    No. The main class is declared independently in the manifest and Java source.

## 26. Official References

- [Apache Maven — POM Reference](https://maven.apache.org/pom.html): `build.directory`, `build.finalName`, default `artifactId-version`, and plugin exceptions.
- [Apache Maven — Maven Artifacts](https://maven.apache.org/repositories/artifacts.html): `groupId/artifactId/version` coordinates, classifier, extension, repository identity.
- [Apache Maven — Naming Conventions](https://maven.apache.org/guides/mini/guide-naming-conventions.html): `groupId`, `artifactId`, `version`, and naming principles.
- [Apache Maven JAR Plugin — jar:jar](https://maven.apache.org/plugins/maven-jar-plugin/jar-mojo.html): packaging goal, output directory, classifier, and archiver options.
- [Apache Maven JAR Plugin — Make the JAR Executable](https://maven.apache.org/plugins/maven-jar-plugin/examples/executable-jar.html): manifest `Main-Class` and runtime classpath considerations.
- [Apache Maven Install Plugin — Introduction](https://maven.apache.org/plugins/maven-install-plugin/): installing artifacts by coordinates into the local repository.
- [Apache Maven Install Plugin — install:install](https://maven.apache.org/plugins/maven-install-plugin/install-mojo.html): installed main artifact, POM, and attachments.
- [Apache Maven Deploy Plugin — Introduction](https://maven.apache.org/plugins/maven-deploy-plugin/): publishing artifacts/POMs to remote repositories per the Maven lifecycle.
- [Apache Maven Help Plugin — help:evaluate](https://maven.apache.org/plugins/maven-help-plugin/evaluate-mojo.html): evaluating Maven model expressions `project.artifactId` and `project.build.finalName`.
- [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): observing dependency coordinates when a project consumes an artifact.
- [Apache Maven Dependency Plugin — dependency:copy-dependencies](https://maven.apache.org/plugins/maven-dependency-plugin/copy-dependencies-mojo.html): creating a runtime dependency directory from Maven resolution.

**Conclusion:** `<build><finalName>` determines **the base filename of the packaged file in `target/`** (when honored by the plugin); Maven coordinates determine **the artifact's identity and path in repositories**, and manifest `Main-Class` determines **which class the Java launcher executes**. These three concepts are independent. You can build `target/inventory-cli.jar`, install it as `cli-tool-2.4.0.jar`, and let consumers depend on `org.example.build:cli-tool:2.4.0` without any contradiction. Verify both the filename in `target/` and the dependency graph/repository layout to avoid confusing packaging convenience with the release contract.
