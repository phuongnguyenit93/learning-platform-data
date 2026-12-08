# Attaching and Publishing Complete Sources, Javadoc, and Classifiers in Maven

A well-behaved Java library does not publish only a JAR containing bytecode. Developers need sources for debugging and reading code in an IDE, Javadoc for API lookup, and occasionally a variant such as compiled tests or an API-only JAR. Maven supports **attached artifacts** with **classifiers**, yet merely creating a file in `target/` is not enough for `install` or `deploy` to automatically put that file into a repository.

**Core principle:** Maven Install Plugin and Deploy Plugin process the main artifact, the POM, and **artifacts that have been attached** to the Maven project by plugins during the lifecycle. Filenames like `-sources.jar` or `-javadoc.jar` are only conventions; a manually copied file will not automatically have classifier/attachment metadata.

This lesson is part of the **Install and Deploy** group. We build a **Maven 3.9.x, Java 17** project producing five JARs: main, `sources`, `javadoc`, `tests`, and `api`; inspect the contents of each archive, install into the Maven local repo, test deploying into a secret-free file repository, and distinguish Nexus/Artifactory requirements from the Maven Central Publisher Portal. Plugin versions are pinned for the lab, with no claim that they are the latest versions.

## 1. GAV, main artifact, and classifier

The example project uses `groupId=vn.example`, `artifactId=publication-demo`, `version=1.0.0`, and `packaging=jar`. After running the right lifecycle, we will have:

| Artifact | Classifier | Main contents |
| --- | --- | --- |
| `publication-demo-1.0.0.jar` | Empty | Main Java classes |
| `publication-demo-1.0.0-sources.jar` | `sources` | Java source files |
| `publication-demo-1.0.0-javadoc.jar` | `javadoc` | HTML documentation |
| `publication-demo-1.0.0-tests.jar` | `tests` | Compiled test classes |
| `publication-demo-1.0.0-api.jar` | `api` | A selected set of Java API classes |

`groupId:artifactId:version` remains identical across all variants; the classifier distinguishes files of the same version. `type`/extension defines the artifact kind, e.g., `jar` or `zip`. A classifier **does not create independent POM metadata**, so if a variant needs its own complex dependency graph, using a separate module/`artifactId` may be better.

### 1.1. Consumer selecting a variant by classifier

```xml
<dependency>
    <groupId>vn.example</groupId>
    <artifactId>publication-demo</artifactId>
    <version>1.0.0</version>
    <type>jar</type>
    <classifier>api</classifier>
</dependency>
```

A dependency without a `classifier` downloads the main JAR; above, Maven downloads the `api` JAR. `sources`/`javadoc` are usually fetched automatically by IDEs by convention; do not declare source/docs JARs as compile dependencies because they provide no compiled classes.

## 2. Relevant Maven phases

```text
compile -> test -> package -> verify -> install -> deploy
                    |          |         |           |
              main/tests/api  source +    local       remote
                              Javadoc     repo        repo
```

In the sample POM, JAR Plugin creates main, `tests`, and `api` at `package`. Source Plugin `jar-no-fork` and Javadoc Plugin `jar` are bound to `verify`, meaning all attachments already exist before `install` and `deploy`. These goals can be bound to `package`, but do not expect `mvn package` to run executions attached only to `verify`.

| Command | Result under this lesson's POM |
| --- | --- |
| `mvn clean package` | Main JAR, `tests.jar`, `api.jar` |
| `mvn clean verify` | All five JARs; not yet installed |
| `mvn clean install` | Runs through `verify`, then installs POM/main/attachments to local repository |
| `mvn clean deploy` | Runs through `install` and deploys POM/main/attachments if a target is set |
| `mvn source:jar-no-fork` | Runs Source Plugin goal directly; does not replace the full lifecycle |
| `mvn javadoc:jar` | Generates Javadoc JAR by goal; does not auto-publish after `install` has finished |

**The Deploy Plugin does not scan every file in `target/`.** It looks at the project artifact and attached artifacts registered by other plugins. If a release profile omits Source/Javadoc executions, the main JAR may be published alone.

## 3. Complete runnable Java 17 project

File structure to create:

```text
publication-demo/
├── pom.xml
└── src/
    ├── main/java/vn/example/publishing/
    │   ├── Greeting.java
    │   └── Demo.java
    └── test/java/vn/example/publishing/
        └── GreetingTest.java
```

`Greeting` is the public API and goes into `api.jar`, while `Demo` is an illustrative CLI entry. `GreetingTest` is run by Surefire and `maven-jar-plugin:test-jar` packages compiled test classes. Sources and Javadoc are generated from the main source set.

### 3.1. Complete POM

File `publication-demo/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example</groupId>
    <artifactId>publication-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>
    <name>Publication Demo</name>
    <description>Java 17 Maven publication example</description>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <project.reporting.outputEncoding>UTF-8</project.reporting.outputEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.0</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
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
                <configuration>
                    <release>${maven.compiler.release}</release>
                </configuration>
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
                <executions>
                    <execution>
                        <id>attach-tests</id>
                        <phase>package</phase>
                        <goals><goal>test-jar</goal></goals>
                    </execution>
                    <execution>
                        <id>attach-api</id>
                        <phase>package</phase>
                        <goals><goal>jar</goal></goals>
                        <configuration>
                            <classifier>api</classifier>
                            <includes>
                                <include>vn/example/publishing/Greeting.class</include>
                            </includes>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-source-plugin</artifactId>
                <version>3.4.0</version>
                <executions>
                    <execution>
                        <id>attach-sources</id>
                        <phase>verify</phase>
                        <goals><goal>jar-no-fork</goal></goals>
                    </execution>
                </executions>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-javadoc-plugin</artifactId>
                <version>3.12.0</version>
                <configuration>
                    <encoding>UTF-8</encoding>
                    <docencoding>UTF-8</docencoding>
                    <charset>UTF-8</charset>
                    <failOnError>true</failOnError>
                </configuration>
                <executions>
                    <execution>
                        <id>attach-javadoc</id>
                        <phase>verify</phase>
                        <goals><goal>jar</goal></goals>
                    </execution>
                </executions>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-install-plugin</artifactId>
                <version>3.2.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-deploy-plugin</artifactId>
                <version>3.2.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

This is a standalone POM sufficient to run `verify` and `install` in an appropriate Maven/JDK environment. There is no `distributionManagement` to avoid accidental uploads: the `deploy` exercise uses a file-based repository specified on the CLI.

**Plugin executions explained:** `packaging=jar` already creates the main JAR via the default lifecycle. `jar:test-jar` creates the `tests` classifier. A second `jar:jar` with `classifier=api` creates a supplemental JAR; without a classifier, it could try to produce the main JAR a second time or fail. Source Plugin `jar-no-fork` has default classifier `sources` and typically `attach=true`. Javadoc Plugin `jar` attaches default classifier `javadoc`. Install/Deploy Plugin does not need to list all five filenames once those goals have attached properly.

### 3.2. `Greeting.java`: API with Javadoc

File `src/main/java/vn/example/publishing/Greeting.java`:

```java
package vn.example.publishing;

/**
 * A small, deterministic greeting API for Java 17.
 *
 * <p>No external runtime dependencies are required.
 *
 * @since 1.0.0
 */
public final class Greeting {
    private Greeting() {
    }

    /**
     * Creates a greeting for a nonblank name.
     *
     * @param name a non-null, nonblank input name
     * @return a normalized greeting ending with an exclamation mark
     * @throws IllegalArgumentException if name is null or blank
     */
    public static String hello(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name must not be blank");
        }
        return "Hello, " + name.strip() + "!";
    }
}
```

`String.isBlank` and `String.strip` are in Java 17. Class/method Javadoc uses explicit tags so the generated HTML is helpful. `Greeting.class` is the only file selected in the `api` classifier.

### 3.3. `Demo.java`: IDE-independent Java command

File `src/main/java/vn/example/publishing/Demo.java`:

```java
package vn.example.publishing;

/**
 * Demonstrates the published API.
 *
 * @since 1.0.0
 */
public final class Demo {
    private Demo() {
    }

    /**
     * Prints a single greeting.
     *
     * @param args unused command-line arguments
     */
    public static void main(String[] args) {
        System.out.println(Greeting.hello("Maven"));
    }
}
```

Build and run from the project root:

```bash
java -cp target/publication-demo-1.0.0.jar vn.example.publishing.Demo
```

Exact stdout:

```text
Hello, Maven!
```

The POM does not declare `Main-Class` in the manifest; this is a plain library JAR. The exact run syntax is `java -cp ... FQCN`; do not assume `java -jar` has an entry point.

### 3.4. `GreetingTest.java`: two unit tests

File `src/test/java/vn/example/publishing/GreetingTest.java`:

```java
package vn.example.publishing;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class GreetingTest {
    @Test
    void greetsTrimmedName() {
        assertEquals("Hello, Maven!", Greeting.hello(" Maven "));
    }

    @Test
    void rejectsBlankName() {
        assertThrows(IllegalArgumentException.class,
            () -> Greeting.hello("   "));
    }
}
```

Surefire matches the `*Test` pattern and runs two test methods. Maven JAR Plugin's `test-jar` goal packages `GreetingTest.class` into `publication-demo-1.0.0-tests.jar`. The test JAR does not automatically carry test-scoped JUnit dependencies to consumers.

## 4. Verifying all five JARs after `verify`

From the `publication-demo` directory:

```bash
java -version
mvn --version
mvn -B clean verify
```

The JDK must be 17+ and include the Javadoc tool; Maven must resolve plugins/JUnit from a repository. Main artifacts:

```text
target/
├── publication-demo-1.0.0.jar
├── publication-demo-1.0.0-sources.jar
├── publication-demo-1.0.0-javadoc.jar
├── publication-demo-1.0.0-tests.jar
└── publication-demo-1.0.0-api.jar
```

Use the JDK `jar` tool to inspect contents:

```bash
jar tf target/publication-demo-1.0.0.jar
jar tf target/publication-demo-1.0.0-sources.jar
jar tf target/publication-demo-1.0.0-javadoc.jar
jar tf target/publication-demo-1.0.0-tests.jar
jar tf target/publication-demo-1.0.0-api.jar
```

| JAR | Expected entries |
| --- | --- |
| Main | `vn/example/publishing/Greeting.class`, `Demo.class` |
| Sources | `vn/example/publishing/Greeting.java`, `Demo.java` |
| Javadoc | `index.html`, `vn/example/publishing/Greeting.html` |
| Tests | `vn/example/publishing/GreetingTest.class` |
| API | `vn/example/publishing/Greeting.class`, should not require `Demo.class` |

A JAR with the right name can still be empty or contain the wrong classes and get deployed, so inspect archive contents and fail the build when required entries are missing.

### 4.1. Windows PowerShell verification

```powershell
$names = @("publication-demo-1.0.0.jar",
           "publication-demo-1.0.0-sources.jar",
           "publication-demo-1.0.0-javadoc.jar",
           "publication-demo-1.0.0-tests.jar",
           "publication-demo-1.0.0-api.jar")
foreach ($name in $names) {
    $file = Join-Path "target" $name
    if (-not (Test-Path -LiteralPath $file -PathType Leaf)) {
        throw "Missing artifact: $file"
    }
    if ((Get-Item -LiteralPath $file).Length -eq 0) {
        throw "Empty artifact: $file"
    }
}
Write-Output "All expected JARs exist."
```

Stdout on a successful check is `All expected JARs exist.`. File presence only proves packaging, not attachment; inspect the repository after install/deploy.

## 5. Source JAR and test-sources JAR

Maven Source Plugin's `jar-no-fork` goal packages main source roots, defaulting to classifier `sources` and `attach=true`, and is suitable for binding into the lifecycle without forking extra phases. The sample project binds this goal at `verify`. If the source JAR appears in `target` yet is missing from the local repo, check the `attach` flag, effective POM, execution phase, and plugin logs.

To publish **test sources** rather than a compiled test JAR, you can add a separate execution to the Source Plugin:

```xml
<execution>
    <id>attach-test-sources</id>
    <phase>verify</phase>
    <goals><goal>test-jar-no-fork</goal></goals>
</execution>
```

This goal produces a test-sources JAR (default classifier `test-sources`), distinct from `jar:test-jar` with classifier `tests`. `test-sources.jar` holds `.java` files; `tests.jar` holds compiled `.class` files. Do not publish every variant automatically without a use case; extra attachments increase release/signing overhead.

## 6. Javadoc JAR and Maven Site

Maven Javadoc Plugin's `jar` goal invokes the JDK `javadoc` tool, generates HTML, and attaches an archive with classifier `javadoc`. If you only run `javadoc:javadoc` or configure the plugin under `reporting`/Maven Site, the project may produce an HTML site without **a Javadoc JAR attachment**.

Common Javadoc errors: missing JDK tool, invalid Javadoc tags (`@param`, `@return`, `@throws`), malformed HTML comments, or wrong classpath/doclink/encoding. Fix the public API docs and build config; do not use `-Dmaven.javadoc.skip=true` as a standard release shortcut when the repository requires documentation.

Main Javadoc normally renders all public main source APIs. In this lesson, `api.jar` contains only `Greeting.class`, yet `javadoc.jar` may still include docs for `Demo`. To produce dedicated docs for an API-only variant, configure a separate source set/execution or create a separate module; do not arbitrarily rename the `javadoc` classifier such that IDEs fail to recognize it.

## 7. Local `install`: checking what Maven actually attaches

Run:

```bash
mvn -B clean install
```

Maven Install Plugin 3.2.0 installs the main artifact/POM and attached artifacts into the local repository. With the default local repo, the key directory is:

```text
~/.m2/repository/vn/example/publication-demo/1.0.0/
├── publication-demo-1.0.0.pom
├── publication-demo-1.0.0.jar
├── publication-demo-1.0.0-sources.jar
├── publication-demo-1.0.0-javadoc.jar
├── publication-demo-1.0.0-tests.jar
└── publication-demo-1.0.0-api.jar
```

Other metadata/resolver marker files may exist; if using `-Dmaven.repo.local` or `settings.xml/localRepository`, check the actual path instead of the default.

Check on Linux/macOS:

```bash
repo="$HOME/.m2/repository/vn/example/publication-demo/1.0.0"
for suffix in "" "-sources" "-javadoc" "-tests" "-api"; do
    test -s "$repo/publication-demo-1.0.0$suffix.jar"
done
test -s "$repo/publication-demo-1.0.0.pom"
```

`test -s` returns exit code 0 when a file is non-empty, printing no stdout. Checking the local repo for the full set of files is **stronger** than checking `target`; an unattached file will not be installed by the lifecycle.

Local install does not deliver artifacts to other developers' machines; sharing requires a remote repository or an authorized publishing workflow.

## 8. Test deploying into an isolated file repository

The demo POM omits `distributionManagement` to avoid accidentally publishing to a real repository. Deploy Plugin 3.x allows an alternative target via `-DaltDeploymentRepository=id::url`. The `id::layout::url` syntax is an old Plugin 2.x format and is not used here.

Linux/macOS example, deploying only to a study directory:

```bash
mkdir -p /tmp/publication-demo-maven-repo
mvn -B clean deploy \
  -DaltDeploymentRepository=demo-file::file:///tmp/publication-demo-maven-repo
ls -la /tmp/publication-demo-maven-repo/vn/example/publication-demo/1.0.0
```

On success, the directory in Maven repository layout contains the POM, main, `sources`, `javadoc`, `tests`, and `api` artifacts along with metadata/checksum files. A file repo is only illustrative and lacks authentication or Nexus/Artifactory staging/immutability features.

Windows PowerShell can use a writable directory, for example:

```powershell
$repo = "C:\temp\publication-demo-maven-repo"
New-Item -ItemType Directory -Path $repo -Force | Out-Null
mvn.cmd -B clean deploy `
  "-DaltDeploymentRepository=demo-file::file:///C:/temp/publication-demo-maven-repo"
Get-ChildItem "$repo\vn\example\publication-demo\1.0.0"
```

Adjust the path/drive to suit your environment; file repository URLs use forward slashes `/`. Never substitute a production repository without authorization/approval.

### 8.1. `distributionManagement`, `repositories`, and `settings`

In a real POM, `distributionManagement` specifies where to **write** artifacts, whereas `repositories` specifies where to **read** dependencies:

```xml
<distributionManagement>
    <repository>
        <id>company-releases</id>
        <url>https://repo.example.org/repository/maven-releases/</url>
    </repository>
    <snapshotRepository>
        <id>company-snapshots</id>
        <url>https://repo.example.org/repository/maven-snapshots/</url>
    </snapshotRepository>
</distributionManagement>
```

The URLs here are examples, not real servers. Publisher credentials reside in `settings.xml/servers/server` with `id` matching `company-releases`/`company-snapshots`; CI should pull tokens from a secret store. Never commit passwords/tokens into the POM or share logs containing secrets.

Release `1.0.0` is normally immutable; the repository may reject redeploys to the same GAV. For `-SNAPSHOT`, remote filenames may be timestamped with metadata, so do not look only for a literal `-SNAPSHOT` filename and conclude a variant is missing.

### 8.2. `deploy-file` differs from lifecycle `deploy`

`mvn deploy` processes the artifact family attached by the project lifecycle. `deploy:deploy-file` is normally for a single file outside a project lifecycle with explicit metadata; if you only upload the main JAR via `deploy-file`, `sources`/`javadoc`/`api` will not appear automatically. Avoid publishing variants piecemeal when the same POM/lifecycle can handle them together.

Deploy Plugin has `deployAtEnd` for multi-module builds, yet per Apache Maven documentation it **does not turn multiple uploads into an atomic transaction** or automatically roll everything back when one module fails partway through.

## 9. Maven Central Publisher Portal

The Central Publisher Portal follows a bundle/upload/validate/publish workflow; it is not simply swapping a file URL for an endpoint and running the Deploy Plugin directly. Sonatype guides users to `org.sonatype.central:central-publishing-maven-plugin` with valid metadata/publisher credentials.

Under current Central requirements, many Java artifacts require source and Javadoc JARs, POM metadata such as license/SCM/developer, and signatures per policy. The Central Publishing Plugin can generate checksums, yet it does not generate missing sources/Javadoc JARs on its own.

Reference fragment, not part of the runnable POM:

```xml
<plugin>
    <groupId>org.sonatype.central</groupId>
    <artifactId>central-publishing-maven-plugin</artifactId>
    <version>0.12.0</version>
    <extensions>true</extensions>
    <configuration>
        <publishingServerId>central</publishingServerId>
        <autoPublish>false</autoPublish>
    </configuration>
</plugin>
```

You must verify group namespace ownership, credentials, POM metadata, GPG signing, and Portal state. `autoPublish=false` may require a manual publish step. A successful upload does not mean the release is already public/searchable. `tests`/`api` classifiers are optional, not a universal Central requirement.

## 10. Custom classifiers, test fixtures, and multi-module builds

### 10.1. Consumer of the `tests` classifier

```xml
<dependency>
    <groupId>vn.example</groupId>
    <artifactId>publication-demo</artifactId>
    <version>1.0.0</version>
    <type>test-jar</type>
    <classifier>tests</classifier>
    <scope>test</scope>
</dependency>
```

`tests.jar` does not automatically carry the producer's test-scoped dependencies to the consumer; the consumer needs JUnit and its own test dependencies. Nor does Surefire necessarily scan test classes inside a dependency JAR automatically, sometimes requiring `dependenciesToScan`. For complex test fixtures, a separate module with accurate POM metadata is often better.

### 10.2. Attaching a ZIP or other variant

Maven Build Helper Plugin provides the `attach-artifact` goal for a pre-created file, such as a `docs.zip` archive. The fragment below is **not standalone runnable**; it must be placed inside a version-pinned Build Helper Plugin and the ZIP must be created before execution:

```xml
<execution>
    <id>attach-docs-zip</id>
    <phase>package</phase>
    <goals><goal>attach-artifact</goal></goals>
    <configuration>
        <artifacts>
            <artifact>
                <file>${project.build.directory}/docs.zip</file>
                <type>zip</type>
                <classifier>docs</classifier>
            </artifact>
        </artifacts>
    </configuration>
</execution>
```

The `attach` goal does not create the ZIP itself. If you want an `all` artifact containing all dependencies, use the Shade Plugin and check services/resources/transitive runtime; do not use Source/Javadoc Plugin to build an uber JAR.

### 10.3. Reactor and release profiles

Root `modules` is aggregation; child `parent` is inheritance. Source/Javadoc executions in a parent apply to children only when POM inheritance/config allows. POM-only modules with no compiled Java code do not necessarily need dummy Javadoc/source archives. `javadoc:aggregate-jar` differs from per-module `javadoc:jar`, and you must avoid two goals attaching the same classifier/extension.

If plugin executions live only in a `release` profile, the command must include `-Prelease`:

```bash
mvn -B -Prelease clean deploy
```

Forgetting the profile can deploy the main JAR without sources/docs. With `-pl`/`-am`, verify the selected reactor modules—do not claim a full repository release when building only a subset.

## 11. Release quality gate: complete, accurate, and same version

A release pipeline should pass through these steps:

```text
checkout immutable commit
  -> mvn -B clean verify (compile + tests + artifacts)
  -> verify file inventory + jar contents
  -> signatures, hashes, provenance if needed
  -> install/deploy via approved publishing workflow
  -> verify local/remote repository files
  -> consumer smoke test from repository, not relying on target/classes
  -> approve/release only when all conditions pass
```

Do not publish sources/Javadoc from a different commit than the main binary, and do not let the source JAR include internal credentials or private config files. Record SHA-256 of **every variant** after packaging completes:

```bash
sha256sum target/publication-demo-1.0.0*.jar
```

In PowerShell:

```powershell
Get-ChildItem "target\publication-demo-1.0.0*.jar" |
    Get-FileHash -Algorithm SHA256
```

There is no fixed checksum output: hashes depend on actual bytes and build metadata. When reproducible releases are required, look into `project.build.outputTimestamp` and plugin support, pin JDK/dependencies/plugins, and compare each JAR's hash.

### 11.1. POSIX script to verify the bundle before deploy

```bash
#!/usr/bin/env sh
set -eu
base="target/publication-demo-1.0.0"
for suffix in "" "-sources" "-javadoc" "-tests" "-api"; do
    test -s "${base}${suffix}.jar"
done
jar tf "${base}-sources.jar" | grep -q "vn/example/publishing/Greeting.java"
jar tf "${base}-javadoc.jar" | grep -q "vn/example/publishing/Greeting.html"
jar tf "${base}-tests.jar" | grep -q "vn/example/publishing/GreetingTest.class"
jar tf "${base}-api.jar" | grep -q "vn/example/publishing/Greeting.class"
printf "Artifact bundle verified.\n"
```

Stdout when all checks pass:

```text
Artifact bundle verified.
```

The script verifies file presence and key entries, not that attachments were installed. Inspect the local/remote repository after the lifecycle. For a strict quality gate, also assert which classes **must not** appear in `api.jar`.

## 12. Troubleshooting

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Main JAR exists, `sources` missing | Source Plugin not bound or didn't reach `verify` | Configure `jar-no-fork`, run `verify` or later |
| Source JAR in `target`, missing from repo | `attach=false` or `install` ran before attach | Check plugin logs, phase, and `attach` flag |
| HTML docs exist, Javadoc JAR missing | Ran `site` or a non-attaching javadoc goal | Bind `javadoc:jar` to the lifecycle |
| Javadoc build fails | Missing JDK tool, tag/HTML/encoding errors | Fix docs and toolchain |
| API JAR overwrites main | Second `jar` goal lacks a classifier | Separate execution + classifier |
| Tests JAR lacks JUnit in consumer | Test dependencies do not propagate transitively | Declare test deps in the consumer |
| `mvn package` lacks docs | Source/Javadoc executions are on `verify` | Run `verify`/`install`/`deploy` |
| Deploy missing repository | No `distributionManagement`/`altDeploymentRepository` | Configure valid ID/URL |
| Deploy 401/403 | Wrong credentials or server ID | Check settings and permissions |
| Deploy 409 release | Repository forbids overwriting immutable version | Increment version per policy |
| Remote SNAPSHOT has different name | Timestamped snapshot metadata | Inspect `maven-metadata.xml` |
| Central upload finished yet unsearchable | Not validated/published yet | Check Portal state |
| Multi-module missing variant | Plugin not inherited / profile not enabled | Inspect effective POM of each module |
| Docs ZIP not deployed | File in `target` not attached | Use `attach-artifact` with right type/classifier |

### 12.1. Investigation order

1. Identify Maven/JDK: `mvn --version` and `java -version`.
2. Run `mvn -B clean verify`; check that Source/Javadoc/JAR goals ran and `jar tf` matches.
3. Run `mvn -B clean install`; verify all files are present in the local repo.
4. Run deploy **only to an authorized repository**; check remote file inventory.
5. Check `distributionManagement`, server IDs, credentials, and release/SNAPSHOT policy.
6. If publishing via Central Portal, distinguish uploaded, validated, and published.
7. An independent consumer tests resolving the right GAV/classifier/type; do not rely on the producer workspace.

## 13. Self-practice questions and answers

**Question 1.** Why does `target/*-sources.jar` not prove it was published? **Answer:** the file may not be attached; inspect the repository after `install`/`deploy`.

**Question 2.** Which Source Plugin goal is suitable for lifecycle binding? **Answer:** `jar-no-fork`, which does not fork an extra lifecycle.

**Question 3.** In the lesson's POM, does `mvn package` already create sources/Javadoc? **Answer:** no; those goals are bound at `verify`.

**Question 4.** Why does a Javadoc HTML site differ from a `javadoc` classifier? **Answer:** site/reports do not equal a Javadoc JAR attachment; `javadoc:jar` is required.

**Question 5.** Does a tests JAR carry JUnit from the producer project? **Answer:** no; consumers declare their own test libraries and configure scanning if needed.

**Question 6.** How does a consumer fetch `api.jar`? **Answer:** a dependency with the same GAV plus `classifier=api`, `type=jar`.

**Question 7.** How does `mvn install` differ from `mvn deploy`? **Answer:** `install` goes to the build machine's local repository; `deploy` goes to a shared target repository.

**Question 8.** What is the alternative repository syntax in Deploy Plugin 3.x? **Answer:** `-DaltDeploymentRepository=id::url`.

**Question 9.** If the root POM has `<modules>`, do children automatically attach Javadoc? **Answer:** no; proper inheritance or plugin execution declarations are required.

**Question 10.** Does the Central Publishing Plugin automatically generate sources/Javadoc? **Answer:** no; the publisher must create the artifacts and satisfy metadata/signatures.

## 14. Handoff checklist and official sources

- [ ] Maven/JDK/versions are pinned and tests actually run.
- [ ] Source Plugin `jar-no-fork` and Javadoc Plugin `jar` attach before `install`.
- [ ] Custom JAR has its own execution, proper classifier, and verified contents.
- [ ] `mvn clean verify` builds all five artifacts from the same commit.
- [ ] `jar tf` verifies main/sources/javadoc/tests/api contents.
- [ ] `mvn clean install` places complete POM/main/attachments in the local repo.
- [ ] Deploy target/credentials are valid and remote receives the complete artifact family.
- [ ] Release immutability, provenance, signatures, and checksums meet policy.
- [ ] CI does not leak secrets inside source/Javadoc/test classifiers.
- [ ] A consumer from a separate repo resolves the exact GAV/classifier/type.

References:

- [Maven Source Plugin — Usage](https://maven.apache.org/plugins/maven-source-plugin/usage.html)
- [Source Plugin — jar-no-fork](https://maven.apache.org/plugins/maven-source-plugin/jar-no-fork-mojo.html)
- [Maven Javadoc Plugin — Usage](https://maven.apache.org/plugins/maven-javadoc-plugin/usage.html)
- [Javadoc Plugin — jar goal](https://maven.apache.org/plugins/maven-javadoc-plugin/jar-mojo.html)
- [Maven JAR Plugin — Attached JAR](https://maven.apache.org/plugins/maven-jar-plugin/examples/attached-jar.html)
- [Maven JAR Plugin — Test JAR](https://maven.apache.org/plugins/maven-jar-plugin/examples/create-test-jar.html)
- [Maven Guide — Attached Tests](https://maven.apache.org/guides/mini/guide-attached-tests.html)
- [Maven Install Plugin — install](https://maven.apache.org/plugins/maven-install-plugin/install-mojo.html)
- [Maven Deploy Plugin — deploy](https://maven.apache.org/plugins/maven-deploy-plugin/deploy-mojo.html)
- [Sonatype Central — Requirements](https://central.sonatype.org/publish/requirements/)
- [Sonatype Central — Publishing With Maven](https://central.sonatype.org/publish/publish-portal-maven/)
